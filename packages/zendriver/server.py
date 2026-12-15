"""Lightweight Zendriver CDP server with Xvfb virtual display and optional token auth."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import subprocess
import sys
from typing import Any

import aiohttp
from aiohttp import web
import zendriver as zd

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("zendriver-server")

LISTEN_HOST = os.environ.get("LISTEN_HOST", "0.0.0.0")
LISTEN_PORT = int(os.environ.get("PORT", "9222"))
USER_DATA_DIR = os.environ.get("USER_DATA_DIR", "/config/profile")
WS_TOKEN = os.environ.get("WS_TOKEN", "").strip()
HEADLESS_MODE = os.environ.get("HEADLESS", "virtual").strip().lower()
LOCALE = os.environ.get("LOCALE", "").strip()
PROXY_SERVER = os.environ.get("PROXY_SERVER", "").strip()
BROWSER_ARGS_EXTRA = os.environ.get("BROWSER_ARGS", "").strip()


def cleanup_singleton_locks(user_data_dir: str) -> None:
    """Remove stale Chromium Singleton* lock symlinks left by previous containers."""
    for name in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
        lock_path = os.path.join(user_data_dir, name)
        if os.path.lexists(lock_path):
            try:
                os.unlink(lock_path)
                logger.info("Removed stale lock file: %s", lock_path)
            except OSError as exc:
                logger.warning("Failed to remove lock file %s: %s", lock_path, exc)


def build_browser_args() -> list[str]:
    """Build Chromium launch arguments from environment configuration."""
    args = [
        "--disable-dev-shm-usage",
        "--disable-gpu-sandbox",
    ]
    if LOCALE:
        args.append(f"--lang={LOCALE.split(',')[0].strip()}")
    if PROXY_SERVER:
        args.append(f"--proxy-server={PROXY_SERVER}")
    if BROWSER_ARGS_EXTRA:
        args.extend(arg for arg in BROWSER_ARGS_EXTRA.split() if arg)
    return args


def is_authorized(request: web.Request) -> bool:
    """Validate optional WS_TOKEN via Bearer header or ?token= query parameter."""
    if not WS_TOKEN:
        return True
    auth_header = request.headers.get("Authorization", "")
    if auth_header == f"Bearer {WS_TOKEN}":
        return True
    return request.query.get("token", "") == WS_TOKEN


class ZendriverServer:
    """Manages Xvfb, Zendriver Chromium instance, and HTTP/WebSocket CDP proxy."""

    def __init__(self) -> None:
        self.browser: zd.Browser | None = None
        self.xvfb_proc: subprocess.Popen[bytes] | None = None
        self.http_client: aiohttp.ClientSession | None = None
        self.cdp_port: int | None = None

    async def start_browser(self) -> None:
        """Start optional Xvfb virtual display and launch Zendriver browser."""
        os.makedirs(USER_DATA_DIR, exist_ok=True)
        cleanup_singleton_locks(USER_DATA_DIR)
        headless = HEADLESS_MODE == "true"

        if not headless:
            display = os.environ.get("DISPLAY", ":99")
            os.environ["DISPLAY"] = display
            display_num = display.lstrip(":").split(".")[0]
            for x_path in (f"/tmp/.X{display_num}-lock", f"/tmp/.X11-unix/X{display_num}"):
                if os.path.lexists(x_path):
                    try:
                        os.unlink(x_path)
                    except OSError:
                        pass
            logger.info("Starting Xvfb on %s", display)
            self.xvfb_proc = subprocess.Popen(
                ["Xvfb", display, "-screen", "0", "1920x1080x24", "-nolisten", "tcp"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            await asyncio.sleep(0.5)

        browser_args = build_browser_args()
        logger.info("Launching Zendriver (headless=%s, user_data_dir=%s)", headless, USER_DATA_DIR)
        # Do not pass host/port to zd.start(); zendriver treats (host, port) as connect_existing=True
        # and skips spawning the Chromium process.
        self.browser = await zd.start(
            headless=headless,
            user_data_dir=USER_DATA_DIR,
            browser_args=browser_args,
            sandbox=False,
        )
        self.cdp_port = self.browser.config.port
        self.http_client = aiohttp.ClientSession()
        logger.info("Zendriver ready; proxying CDP 127.0.0.1:%d -> %s:%d", self.cdp_port, LISTEN_HOST, LISTEN_PORT)

    async def stop(self) -> None:
        """Gracefully shut down HTTP client, browser, and Xvfb."""
        if self.http_client:
            await self.http_client.close()
            self.http_client = None
        if self.browser:
            try:
                await self.browser.stop()
            except Exception as exc:
                logger.warning("Error stopping browser: %s", exc)
            self.browser = None
        if self.xvfb_proc:
            self.xvfb_proc.terminate()
            try:
                self.xvfb_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.xvfb_proc.kill()
            self.xvfb_proc = None

    async def handle_health(self, _request: web.Request) -> web.Response:
        """Healthcheck endpoint verifying internal CDP responsiveness."""
        if not self.http_client or not self.cdp_port:
            return web.json_response({"status": "starting"}, status=503)
        try:
            async with self.http_client.get(
                f"http://127.0.0.1:{self.cdp_port}/json/version",
                timeout=aiohttp.ClientTimeout(total=3),
            ) as resp:
                if resp.status == 200:
                    return web.json_response({"status": "ok"})
        except Exception:
            pass
        return web.json_response({"status": "unhealthy"}, status=503)

    async def handle_proxy(self, request: web.Request) -> web.StreamResponse:
        """Proxy HTTP and WebSocket CDP requests to the internal Chromium instance."""
        if not is_authorized(request):
            return web.json_response({"error": "Unauthorized"}, status=401)
        if not self.http_client or not self.cdp_port:
            return web.json_response({"error": "Browser not ready"}, status=503)

        is_ws = request.headers.get("Upgrade", "").lower() == "websocket"
        if request.path == "/" and not is_ws:
            return web.json_response({
                "status": "ok",
                "cdp_version": f"http://{request.host}/json/version",
                "cdp_list": f"http://{request.host}/json/list",
            })

        target_url = f"http://127.0.0.1:{self.cdp_port}{request.path_qs}"

        if is_ws:
            ws_server = web.WebSocketResponse()
            await ws_server.prepare(request)
            ws_target_url = f"ws://127.0.0.1:{self.cdp_port}{request.path_qs}"
            async with self.http_client.ws_connect(ws_target_url) as ws_client:
                async def forward(src: Any, dst: Any) -> None:
                    async for msg in src:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            await dst.send_str(msg.data)
                        elif msg.type == aiohttp.WSMsgType.BINARY:
                            await dst.send_bytes(msg.data)
                        elif msg.type == aiohttp.WSMsgType.CLOSE:
                            await dst.close()

                await asyncio.gather(
                    forward(ws_server, ws_client),
                    forward(ws_client, ws_server),
                    return_exceptions=True,
                )
            return ws_server

        async with self.http_client.request(
            request.method,
            target_url,
            headers={k: v for k, v in request.headers.items() if k.lower() != "host"},
            data=await request.read(),
        ) as resp:
            body = await resp.read()
            if request.path.startswith("/json") and body:
                text = body.decode("utf-8", errors="replace")
                text = text.replace(f"127.0.0.1:{self.cdp_port}", request.host)
                text = text.replace(f"localhost:{self.cdp_port}", request.host)
                body = text.encode("utf-8")
            headers = {
                k: v
                for k, v in resp.headers.items()
                if k.lower() not in ("content-encoding", "transfer-encoding", "content-length")
            }
            return web.Response(status=resp.status, headers=headers, body=body)


async def main() -> None:
    server = ZendriverServer()
    await server.start_browser()

    app = web.Application()
    app.router.add_get("/health", server.handle_health)
    app.router.add_route("*", "/{tail:.*}", server.handle_proxy)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, LISTEN_HOST, LISTEN_PORT)
    await site.start()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    await stop_event.wait()
    await runner.cleanup()
    await server.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
