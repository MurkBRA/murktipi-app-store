"""Lightweight Zendriver CDP server with Xvfb virtual display and optional token auth."""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import logging
import os
import select
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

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


class ZombieReaper:
    """Starvation-free, race-free PID 1 orphan reaper using /proc/<pid>/stat + waitpid(pid)."""

    def __init__(
        self,
        grace_seconds: float = 2.0,
        poll_interval: float = 1.0,
        proc_root: Path = Path("/proc"),
        my_pid: Optional[int] = None,
        waitpid_fn: Optional[Callable[[int, int], tuple[int, int]]] = None,
    ) -> None:
        self._grace = grace_seconds
        self._poll_interval = poll_interval
        self._proc_root = proc_root
        self._my_pid = os.getpid() if my_pid is None else my_pid
        self._waitpid = getattr(os, "waitpid", None) if waitpid_fn is None else waitpid_fn
        self._lock = threading.Lock()
        self._tracked: set[int] = set()
        self._first_seen: dict[int, float] = {}
        self._spawn_depth = 0
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._wake_r: Optional[int] = None
        self._wake_w: Optional[int] = None
        self._prev_sigchld: Any = None
        self._sigchld_installed = False

    def track(self, pid: Optional[int]) -> None:
        if pid is None or pid <= 0:
            return
        with self._lock:
            self._tracked.add(pid)
            self._first_seen.pop(pid, None)

    def untrack(self, pid: Optional[int]) -> None:
        if pid is None or pid <= 0:
            return
        with self._lock:
            self._tracked.discard(pid)

    @contextlib.contextmanager
    def spawning(self):
        with self._lock:
            self._spawn_depth += 1
        try:
            yield
        finally:
            with self._lock:
                self._spawn_depth = max(0, self._spawn_depth - 1)
            self._notify()

    def _find_untracked_zombies(self) -> set[int]:
        if not self._proc_root.is_dir():
            return set()
        zombies: set[int] = set()
        with self._lock:
            tracked = set(self._tracked)
        try:
            entries = os.listdir(self._proc_root)
        except OSError:
            return set()
        for entry in entries:
            if not entry.isdigit():
                continue
            pid = int(entry)
            if pid in tracked or pid == self._my_pid:
                continue
            try:
                raw = (self._proc_root / entry / "stat").read_text(encoding="ascii", errors="ignore")
            except OSError:
                continue
            rparen = raw.rfind(")")
            if rparen == -1:
                continue
            fields = raw[rparen + 2 :].split()
            if len(fields) < 2 or fields[0] != "Z":
                continue
            try:
                ppid = int(fields[1])
            except ValueError:
                continue
            if ppid == self._my_pid:
                zombies.add(pid)
        return zombies

    def reap_once(self, now: Optional[float] = None) -> list[int]:
        if self._waitpid is None:
            return []
        ts = time.monotonic() if now is None else now
        zombies = self._find_untracked_zombies()
        reaped: list[int] = []
        to_reap: list[int] = []
        with self._lock:
            for stale in list(self._first_seen):
                if stale not in zombies or stale in self._tracked:
                    self._first_seen.pop(stale, None)
            if self._spawn_depth > 0:
                for pid in zombies:
                    self._first_seen.setdefault(pid, ts)
                return []
            for pid in zombies:
                seen_at = self._first_seen.setdefault(pid, ts)
                if ts - seen_at >= self._grace and pid not in self._tracked:
                    to_reap.append(pid)
        for pid in to_reap:
            with self._lock:
                if pid in self._tracked or self._spawn_depth > 0:
                    continue
                self._first_seen.pop(pid, None)
            try:
                self._waitpid(pid, getattr(os, "WNOHANG", 0))
                reaped.append(pid)
            except (ChildProcessError, OSError):
                pass
        return reaped

    def _notify(self) -> None:
        fd = self._wake_w
        if fd is not None:
            try:
                os.write(fd, b"\x01")
            except OSError:
                pass
        self._wake.set()

    def _on_sigchld(self, _signum: int, _frame: Any) -> None:
        # Async-signal-safe wakeup: never acquire threading locks (Event.set) inside a signal handler.
        fd = self._wake_w
        if fd is None:
            return
        try:
            os.write(fd, b"\x01")
        except OSError:
            pass

    def _wait_for_wake(self, timeout: float) -> None:
        wake_r = self._wake_r
        if wake_r is not None:
            try:
                select.select([wake_r], [], [], timeout)
                while True:
                    if not os.read(wake_r, 1024):
                        break
            except (BlockingIOError, InterruptedError):
                pass
            except OSError:
                self._wake.wait(timeout=min(timeout, 0.5))
        else:
            self._wake.wait(timeout=timeout)
        self._wake.clear()

    def _run(self) -> None:
        while not self._stop.is_set():
            with self._lock:
                timeout = 0.5 if self._first_seen else max(self._poll_interval, 5.0)
            self._wait_for_wake(timeout)
            if self._stop.is_set():
                break
            self.reap_once()

    def start(self) -> None:
        if self._thread is not None or self._waitpid is None or not self._proc_root.is_dir():
            return
        if hasattr(signal, "SIGCHLD"):
            if os.name == "posix":
                r_fd: Optional[int] = None
                w_fd: Optional[int] = None
                try:
                    r_fd, w_fd = os.pipe()
                    os.set_blocking(r_fd, False)
                    os.set_blocking(w_fd, False)
                    self._wake_r, self._wake_w = r_fd, w_fd
                except OSError:
                    for fd in (r_fd, w_fd):
                        if fd is not None:
                            try:
                                os.close(fd)
                            except OSError:
                                pass
                    self._wake_r = None
                    self._wake_w = None
            self._prev_sigchld = signal.getsignal(signal.SIGCHLD)
            signal.signal(signal.SIGCHLD, self._on_sigchld)
            self._sigchld_installed = True
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="zombie-reaper", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._sigchld_installed and hasattr(signal, "SIGCHLD"):
            try:
                signal.signal(signal.SIGCHLD, self._prev_sigchld)
            except (OSError, ValueError):
                pass
            self._sigchld_installed = False
            self._prev_sigchld = None
        self._notify()
        thread = self._thread
        self._thread = None
        if thread is not None:
            thread.join(timeout=1.0)
        if thread is None or not thread.is_alive():
            for fd in (self._wake_r, self._wake_w):
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
            self._wake_r = None
            self._wake_w = None


_REAPER = ZombieReaper()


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


def _constant_time_eq(a: str, b: str) -> bool:
    return bool(a) and hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def is_authorized(request: web.Request) -> bool:
    """Validate optional WS_TOKEN via Bearer header or ?token= query parameter."""
    if not WS_TOKEN:
        return True
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        if _constant_time_eq(auth_header[7:].strip(), WS_TOKEN):
            return True
    return _constant_time_eq(request.query.get("token", ""), WS_TOKEN)


def is_secure_transport(request: web.Request) -> bool:
    if request.secure:
        return True
    fwd_proto = request.headers.get("X-Forwarded-Proto", "").lower().split(",")[0].strip()
    if fwd_proto == "https":
        return True
    return request.headers.get("X-Forwarded-Ssl", "").lower().strip() == "on"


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
            with _REAPER.spawning():
                self.xvfb_proc = subprocess.Popen(
                    ["Xvfb", display, "-screen", "0", "1920x1080x24", "-nolisten", "tcp"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                _REAPER.track(self.xvfb_proc.pid)
            await asyncio.sleep(0.5)

        browser_args = build_browser_args()
        logger.info("Launching Zendriver (headless=%s, user_data_dir=%s)", headless, USER_DATA_DIR)
        # Do not pass host/port to zd.start(); zendriver treats (host, port) as connect_existing=True
        # and skips spawning the Chromium process.
        with _REAPER.spawning():
            self.browser = await zd.start(
                headless=headless,
                user_data_dir=USER_DATA_DIR,
                browser_args=browser_args,
                sandbox=False,
            )
            proc = getattr(self.browser, "_process", None)
            _REAPER.track(getattr(proc, "pid", None))
        self.cdp_port = self.browser.config.port
        self.http_client = aiohttp.ClientSession()
        logger.info("Zendriver ready; proxying CDP 127.0.0.1:%d -> %s:%d", self.cdp_port, LISTEN_HOST, LISTEN_PORT)

    async def stop(self) -> None:
        """Gracefully shut down HTTP client, browser, and Xvfb with bounded timeouts."""
        if self.http_client:
            try:
                await asyncio.wait_for(self.http_client.close(), timeout=1.5)
            except asyncio.TimeoutError:
                logger.warning("Timed out closing aiohttp client session")
            self.http_client = None
            logger.info("HTTP client closed")
        if self.browser:
            proc = getattr(self.browser, "_process", None)
            proc_pid = getattr(proc, "pid", None)
            try:
                await asyncio.wait_for(self.browser.stop(timeout=2.5), timeout=3.5)
            except asyncio.TimeoutError:
                logger.warning("Timed out stopping browser; forcing kill")
                if proc is not None and proc.poll() is None:
                    try:
                        proc.kill()
                        await asyncio.to_thread(proc.wait, 1.5)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
            except Exception as exc:
                logger.warning("Error stopping browser: %s", exc)
            finally:
                _REAPER.untrack(proc_pid)
            self.browser = None
            logger.info("Browser stopped")
        if self.xvfb_proc:
            pid = self.xvfb_proc.pid
            try:
                self.xvfb_proc.terminate()
                await asyncio.to_thread(self.xvfb_proc.wait, 2.0)
            except subprocess.TimeoutExpired:
                self.xvfb_proc.kill()
                try:
                    await asyncio.to_thread(self.xvfb_proc.wait, 1.5)
                except subprocess.TimeoutExpired:
                    pass
            except OSError:
                pass
            finally:
                _REAPER.untrack(pid)
            self.xvfb_proc = None
            logger.info("Xvfb stopped")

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
            headers={
                k: v
                for k, v in request.headers.items()
                if k.lower() not in ("host", "authorization", "content-length", "connection", "upgrade")
            },
            data=await request.read(),
        ) as resp:
            body = await resp.read()
            if request.path.startswith("/json") and body:
                ws_scheme = "wss" if is_secure_transport(request) else "ws"
                text = body.decode("utf-8", errors="replace")
                text = text.replace(f"ws://127.0.0.1:{self.cdp_port}", f"{ws_scheme}://{request.host}")
                text = text.replace(f"ws://localhost:{self.cdp_port}", f"{ws_scheme}://{request.host}")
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
    if os.getpid() == 1:
        _REAPER.start()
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

    try:
        await stop_event.wait()
        logger.info("Shutdown signal received; stopping Zendriver server")
    finally:
        try:
            await asyncio.wait_for(runner.cleanup(), timeout=2.0)
        except asyncio.TimeoutError:
            logger.warning("Timed out cleaning up HTTP runner")
        logger.info("HTTP runner cleaned up")
        await server.stop()
        _REAPER.stop()
        logger.info("Shutdown complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
