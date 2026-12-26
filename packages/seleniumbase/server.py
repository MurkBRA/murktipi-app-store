"""Lightweight SeleniumBase CDP/Playwright server with Xvfb, WS_TOKEN auth, and auto-recovery."""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import html
import json
import logging
import os
import select
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

import aiohttp
from aiohttp import web

from config_builder import (
    build_seleniumbase_kwargs,
    parse_bool_env,
    resolve_uid_gid,
)

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("seleniumbase-server")

DEFAULT_NONROOT_UID = 65532
DEFAULT_NONROOT_GID = 65532

LISTEN_HOST = os.environ.get("LISTEN_HOST", "0.0.0.0")
LISTEN_PORT = int(os.environ.get("PORT", "9225"))
USER_DATA_DIR = os.environ.get("USER_DATA_DIR", "/config/profile")
DOWNLOADS_DIR = os.environ.get("DOWNLOADS_DIR", "/config/downloads")
WS_TOKEN = os.environ.get("WS_TOKEN", "").strip()
HEADLESS_MODE = os.environ.get("HEADLESS", "virtual").strip().lower()
LOCALE = os.environ.get("LOCALE", "").strip()
STARTED_AT = time.monotonic()

_CHROMIUM_CANDIDATES = (
    "chromium",
    "chromium-browser",
    "google-chrome",
    "google-chrome-stable",
)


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


def _chown_if_needed(path: Path, uid: int, gid: int) -> None:
    try:
        st = os.lstat(path)
    except OSError:
        return
    if st.st_uid != uid or st.st_gid != gid:
        os.chown(path, uid, gid, follow_symlinks=False)


def _chown_tree(root: Path, uid: int, gid: int) -> None:
    root.mkdir(parents=True, exist_ok=True)
    _chown_if_needed(root, uid, gid)
    for dirpath, dirnames, filenames in os.walk(root):
        base = Path(dirpath)
        for name in dirnames:
            _chown_if_needed(base / name, uid, gid)
        for name in filenames:
            _chown_if_needed(base / name, uid, gid)


def _maybe_drop_privileges() -> None:
    """Drop root privileges to UID/GID 65532 (or PUID/PGID) after fixing /config ownership."""
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return
    if os.environ.get("_SELENIUMBASE_PRIV_DROPPED") == "1":
        return

    ids = resolve_uid_gid()
    uid, gid = (DEFAULT_NONROOT_UID, DEFAULT_NONROOT_GID) if ids is None else ids
    if uid == 0 and gid == 0:
        return

    config_dir = Path("/config")
    (config_dir / "profile").mkdir(parents=True, exist_ok=True)
    (config_dir / "downloads").mkdir(parents=True, exist_ok=True)
    (config_dir / ".cache").mkdir(parents=True, exist_ok=True)
    _chown_tree(config_dir, uid, gid)

    os.environ["_SELENIUMBASE_PRIV_DROPPED"] = "1"
    os.environ.setdefault("HOME", "/config")
    os.environ.setdefault("XDG_CACHE_HOME", "/config/.cache")
    logger.info("Dropping root privileges to uid=%d gid=%d", uid, gid)

    # Drop UID/GID directly in Python instead of calling `setpriv`: Alpine's
    # BusyBox setpriv lacks --reuid/--regid/--clear-groups.
    argv = [sys.executable, "-u", __file__, *sys.argv[1:]]
    if hasattr(os, "setgroups"):
        os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    os.execv(sys.executable, argv)


def cleanup_singleton_locks(user_data_dir: str) -> None:
    """Remove stale Chromium Singleton* lock symlinks/files left by previous containers."""
    for name in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
        lock_path = os.path.join(user_data_dir, name)
        if os.path.lexists(lock_path):
            try:
                os.unlink(lock_path)
                logger.info("Removed stale lock file: %s", lock_path)
            except OSError as exc:
                logger.warning("Failed to remove lock file %s: %s", lock_path, exc)


def detect_browser_executable() -> Optional[str]:
    """Return the first available Chromium/Chrome executable path, if present."""
    for candidate in _CHROMIUM_CANDIDATES:
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    return None


def _constant_time_eq(a: str, b: str) -> bool:
    return bool(a) and hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def authenticate_request(
    path: str,
    query_token: str,
    auth_header: str,
    ws_token: str,
) -> tuple[bool, str, str]:
    """Validate optional WS_TOKEN via Bearer header, ?token= query, or /<token> path prefix.

    Returns (authorized, stripped_path, auth_mode) where auth_mode is one of
    'none', 'bearer', 'query', or 'path'.
    """
    stripped = path or "/"
    has_path_token = False
    if ws_token:
        if stripped == f"/{ws_token}" or stripped == f"/{ws_token}/":
            stripped = "/"
            has_path_token = True
        elif stripped.startswith(f"/{ws_token}/"):
            stripped = stripped[len(ws_token) + 1 :]
            has_path_token = True

    if not ws_token:
        return True, stripped, "none"

    if auth_header.lower().startswith("bearer "):
        bearer = auth_header[7:].strip()
        if _constant_time_eq(bearer, ws_token):
            return True, stripped, "bearer"

    if query_token and _constant_time_eq(query_token, ws_token):
        return True, stripped, "query"

    if has_path_token:
        return True, stripped, "path"

    return False, path, "none"


def is_secure_transport(request: web.Request) -> bool:
    """Detect whether the external client reached this server over TLS/HTTPS."""
    if request.secure:
        return True
    fwd_proto = request.headers.get("X-Forwarded-Proto", "").lower().split(",")[0].strip()
    if fwd_proto == "https":
        return True
    return request.headers.get("X-Forwarded-Ssl", "").lower().strip() == "on"


def _strip_query_param(query_string: str, key_to_remove: str) -> str:
    if not query_string:
        return ""
    pairs = [(k, v) for k, v in parse_qsl(query_string, keep_blank_values=True) if k != key_to_remove]
    return urlencode(pairs)


def _rewrite_ws_url(
    raw_url: str,
    cdp_port: int,
    request_host: str,
    ws_scheme: str,
    token_prefix: str = "",
    query_token: str = "",
) -> str:
    rewritten = raw_url
    for local_prefix in (f"ws://127.0.0.1:{cdp_port}", f"ws://localhost:{cdp_port}"):
        if rewritten.startswith(local_prefix):
            suffix = rewritten[len(local_prefix) :]
            rewritten = f"{ws_scheme}://{request_host}{token_prefix}{suffix}"
            break
    if query_token and "token=" not in rewritten:
        sep = "&" if "?" in rewritten else "?"
        rewritten = f"{rewritten}{sep}token={quote(query_token, safe='')}"
    return rewritten


def rewrite_cdp_json(
    body: bytes,
    cdp_port: int,
    request_host: str,
    ws_scheme: str,
    token_prefix: str = "",
    query_token: str = "",
) -> bytes:
    """Rewrite loopback CDP addresses inside /json* responses for external Playwright clients."""
    text = body.decode("utf-8", errors="replace")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        text = text.replace(f"ws://127.0.0.1:{cdp_port}", f"{ws_scheme}://{request_host}{token_prefix}")
        text = text.replace(f"ws://localhost:{cdp_port}", f"{ws_scheme}://{request_host}{token_prefix}")
        text = text.replace(f"127.0.0.1:{cdp_port}", request_host)
        text = text.replace(f"localhost:{cdp_port}", request_host)
        return text.encode("utf-8")

    def _patch_entry(entry: Any) -> Any:
        if not isinstance(entry, dict):
            return entry
        updated = dict(entry)
        ws_val = updated.get("webSocketDebuggerUrl")
        if isinstance(ws_val, str):
            updated["webSocketDebuggerUrl"] = _rewrite_ws_url(
                ws_val,
                cdp_port=cdp_port,
                request_host=request_host,
                ws_scheme=ws_scheme,
                token_prefix=token_prefix,
                query_token=query_token,
            )
        fe_val = updated.get("devtoolsFrontendUrl")
        if isinstance(fe_val, str):
            fe_val = fe_val.replace(f"127.0.0.1:{cdp_port}", f"{request_host}{token_prefix}")
            fe_val = fe_val.replace(f"localhost:{cdp_port}", f"{request_host}{token_prefix}")
            updated["devtoolsFrontendUrl"] = fe_val
        return updated

    if isinstance(parsed, list):
        patched = [_patch_entry(item) for item in parsed]
    elif isinstance(parsed, dict):
        patched = _patch_entry(parsed)
    else:
        patched = parsed

    return json.dumps(patched).encode("utf-8")


def _get_seleniumbase_version() -> str:
    try:
        from seleniumbase.__version__ import __version__
        return str(__version__)
    except Exception:
        return "4.60.3"


def render_status_html(
    *,
    host_header: str,
    ws_scheme: str,
    http_scheme: str,
    ready: bool,
    sb_version: str,
    browser_label: str,
    headless_mode: str,
    locale: str,
    active_connections: int,
    token_required: bool,
    uptime_sec: int,
) -> str:
    """Render a dark HTML dashboard with ready-to-use Playwright connection examples."""
    safe_host = html.escape(host_header)
    badge_color = "#10b981" if ready else "#f59e0b"
    badge_label = "CDP Ready" if ready else "Starting"
    auth_label = "Token Required (WS_TOKEN)" if token_required else "Open (No WS_TOKEN)"
    ws_example = f"{ws_scheme}://{safe_host}{'/&lt;YOUR_WS_TOKEN&gt;' if token_required else ''}"
    http_example = f"{http_scheme}://{safe_host}"
    headers_py = (
        '\n        headers={"Authorization": "Bearer <YOUR_WS_TOKEN>"},'
        if token_required
        else ""
    )
    headers_js = (
        "\n  headers: { Authorization: 'Bearer <YOUR_WS_TOKEN>' },"
        if token_required
        else ""
    )
    connect_opts_js = f", {{{headers_js}\n}}" if token_required else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  {'' if ready else '<meta http-equiv="refresh" content="5" />'}
  <title>SeleniumBase Playwright Server</title>
  <style>
    :root {{ color-scheme: dark; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #0b1120; color: #e2e8f0; padding: 1.5rem; }}
    .wrap {{ max-width: 960px; margin: 0 auto; }}
    .card {{ background: #111827; border: 1px solid #1e293b; border-radius: 14px; padding: 1.4rem; margin-bottom: 1.15rem; }}
    .row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 1rem; }}
    .badge {{ display: inline-flex; align-items: center; gap: .45rem; padding: .35rem .8rem; border-radius: 999px; font-weight: 600; font-size: .85rem; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: .75rem; margin-top: 1rem; }}
    .stat {{ background: #0f172a; border: 1px solid #1e293b; border-radius: 10px; padding: .8rem; }}
    .label {{ font-size: .72rem; color: #94a3b8; text-transform: uppercase; letter-spacing: .04em; }}
    .val {{ font-size: .95rem; font-weight: 600; margin-top: .25rem; word-break: break-all; }}
    pre {{ background: #020617; border: 1px solid #1e293b; border-radius: 10px; padding: 1rem; overflow-x: auto; font-size: .85rem; line-height: 1.45; }}
    h1 {{ margin: 0; font-size: 1.45rem; }}
    h2 {{ margin: 0 0 .6rem; font-size: 1.05rem; color: #f8fafc; }}
    p {{ color: #94a3b8; margin: .4rem 0 0; font-size: .92rem; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="row">
        <div>
          <h1>SeleniumBase Playwright Server</h1>
          <p>Stealth Chromium CDP server powered by SeleniumBase for Playwright, Node-RED, and n8n</p>
        </div>
        <span class="badge" style="background:{badge_color}22;color:{badge_color};border:1px solid {badge_color}55;">{badge_label}</span>
      </div>
      <div class="grid">
        <div class="stat"><div class="label">SeleniumBase</div><div class="val">v{html.escape(sb_version)}</div></div>
        <div class="stat"><div class="label">Browser</div><div class="val">{html.escape(browser_label)}</div></div>
        <div class="stat"><div class="label">Headless Mode</div><div class="val">{html.escape(headless_mode)}</div></div>
        <div class="stat"><div class="label">Locale</div><div class="val">{html.escape(locale or 'default')}</div></div>
        <div class="stat"><div class="label">Active WS Clients</div><div class="val">{active_connections}</div></div>
        <div class="stat"><div class="label">Authentication</div><div class="val">{html.escape(auth_label)}</div></div>
        <div class="stat"><div class="label">Uptime</div><div class="val">{uptime_sec}s</div></div>
      </div>
    </div>
    <div class="card">
      <h2>Python Playwright (connect_over_cdp)</h2>
      <p>Connect via HTTP CDP discovery (<code>/json/version</code>) or directly via WebSocket (<code>{ws_example}</code>):</p>
      <pre>async with async_playwright() as p:
    browser = await p.chromium.connect_over_cdp(
        "{http_example}",{headers_py}
    )
    page = browser.contexts[0].pages[0]
    await page.goto("https://example.com")
    await browser.close()</pre>
    </div>
    <div class="card">
      <h2>Node.js Playwright / n8n / Node-RED</h2>
      <pre>const browser = await chromium.connectOverCDP('{http_example}'{connect_opts_js});
const page = browser.contexts()[0].pages()[0];
await page.goto('https://example.com');
await browser.close();</pre>
    </div>
  </div>
</body>
</html>"""


class SeleniumBaseServer:
    """Manages Xvfb, SeleniumBase CDP Chromium instance, and HTTP/WebSocket CDP proxy."""

    def __init__(self) -> None:
        self.browser: Any = None
        self.xvfb_proc: subprocess.Popen[bytes] | None = None
        self.http_client: aiohttp.ClientSession | None = None
        self.cdp_port: int | None = None
        self.browser_version: str = "Chromium"
        self.active_connections: int = 0
        self._browser_lock = asyncio.Lock()

    async def _ensure_xvfb(self) -> None:
        display = os.environ.get("DISPLAY", ":99")
        os.environ["DISPLAY"] = display
        display_num = display.lstrip(":").split(".")[0] or "99"

        if self.xvfb_proc is not None and self.xvfb_proc.poll() is None:
            return

        for x_path in (f"/tmp/.X{display_num}-lock", f"/tmp/.X11-unix/X{display_num}"):
            if os.path.lexists(x_path):
                try:
                    os.unlink(x_path)
                except OSError:
                    pass

        xvfb_log_path = "/tmp/xvfb.log"
        logger.info("Starting Xvfb on %s", display)
        with open(xvfb_log_path, "wb") as xvfb_log:
            with _REAPER.spawning():
                self.xvfb_proc = subprocess.Popen(
                    ["Xvfb", display, "-screen", "0", "1920x1080x24", "-nolisten", "tcp"],
                    stdout=subprocess.DEVNULL,
                    stderr=xvfb_log,
                )
                _REAPER.track(self.xvfb_proc.pid)
        x_socket = f"/tmp/.X11-unix/X{display_num}"
        for _ in range(50):
            if os.path.exists(x_socket) or self.xvfb_proc.poll() is not None:
                break
            await asyncio.sleep(0.1)
        if self.xvfb_proc.poll() is not None:
            try:
                details = Path(xvfb_log_path).read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                details = ""
            raise RuntimeError(
                f"Xvfb exited early with code {self.xvfb_proc.returncode}"
                + (f": {details}" if details else "")
            )

    def _stop_xvfb(self) -> None:
        if self.xvfb_proc is None:
            return
        pid = self.xvfb_proc.pid
        if self.xvfb_proc.poll() is None:
            self.xvfb_proc.terminate()
            try:
                self.xvfb_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.xvfb_proc.kill()
                try:
                    self.xvfb_proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
        _REAPER.untrack(pid)
        self.xvfb_proc = None

    async def start_browser(self) -> None:
        """Start optional Xvfb display and launch SeleniumBase CDP Chromium."""
        async with self._browser_lock:
            from seleniumbase.undetected.cdp_driver import cdp_util

            os.makedirs(USER_DATA_DIR, exist_ok=True)
            os.makedirs(DOWNLOADS_DIR, exist_ok=True)
            cleanup_singleton_locks(USER_DATA_DIR)

            kwargs = build_seleniumbase_kwargs(
                user_data_dir=USER_DATA_DIR,
                downloads_path=DOWNLOADS_DIR,
                browser_executable_path=detect_browser_executable(),
            )

            if not kwargs["headless"]:
                await self._ensure_xvfb()

            logger.info(
                "Launching SeleniumBase CDP browser (headless=%s, user_data_dir=%s)",
                kwargs["headless"],
                USER_DATA_DIR,
            )
            with _REAPER.spawning():
                self.browser = await cdp_util.start_async(**kwargs)
                proc = getattr(self.browser, "_process", None)
                _REAPER.track(getattr(proc, "pid", None))
            self.cdp_port = self.browser.get_rd_port()
            if getattr(self.browser, "info", None) and self.browser.info.get("Browser"):
                self.browser_version = str(self.browser.info["Browser"])

            # Ensure initial tab applies SeleniumBase CDP defaults (downloads, ad_block, disable_csp, UA).
            try:
                await self.browser.get("about:blank")
            except Exception as exc:
                logger.warning("Initial tab preparation warning: %s", exc)

            if self.http_client is None or self.http_client.closed:
                self.http_client = aiohttp.ClientSession()

            logger.info(
                "SeleniumBase ready (%s); proxying CDP 127.0.0.1:%d -> %s:%d",
                self.browser_version,
                self.cdp_port,
                LISTEN_HOST,
                LISTEN_PORT,
            )

    def _stop_browser_only(self) -> None:
        if self.browser is not None:
            proc = getattr(self.browser, "_process", None)
            proc_pid = getattr(proc, "pid", None)
            try:
                self.browser.stop()
            except Exception as exc:
                logger.warning("Error stopping SeleniumBase browser: %s", exc)
            finally:
                _REAPER.untrack(proc_pid)
            self.browser = None
        self.cdp_port = None

    async def stop(self) -> None:
        """Gracefully shut down HTTP client, SeleniumBase browser, and Xvfb."""
        if self.browser is not None and getattr(self.browser, "connection", None) is not None:
            try:
                await self.browser.connection.aclose()
            except Exception:
                pass
        self._stop_browser_only()
        if self.http_client is not None:
            await self.http_client.close()
            self.http_client = None
        self._stop_xvfb()

    def _is_browser_alive(self) -> bool:
        if self.browser is None:
            return False
        proc = getattr(self.browser, "_process", None)
        if proc is not None and getattr(proc, "returncode", None) is not None:
            return False
        return self.browser.is_running() is not False

    async def supervise_browser(self, stop_event: asyncio.Event) -> None:
        """Restart the browser automatically if Chromium terminates unexpectedly."""
        while not stop_event.is_set():
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=2.0)
                return
            except asyncio.TimeoutError:
                pass

            if not self._is_browser_alive():
                logger.warning("SeleniumBase browser exited unexpectedly; restarting in 2s...")
                self._stop_browser_only()
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=2.0)
                    return
                except asyncio.TimeoutError:
                    pass
                try:
                    await self.start_browser()
                except Exception as exc:
                    logger.error("Failed to restart SeleniumBase browser: %s", exc)

    async def _fetch_browser_ws_path(self) -> Optional[str]:
        if not self.http_client or not self.cdp_port:
            return None
        try:
            async with self.http_client.get(
                f"http://127.0.0.1:{self.cdp_port}/json/version",
                timeout=aiohttp.ClientTimeout(total=3),
            ) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json(content_type=None)
                if isinstance(data, dict) and data.get("Browser"):
                    self.browser_version = str(data["Browser"])
                ws_url = data.get("webSocketDebuggerUrl", "") if isinstance(data, dict) else ""
                if ws_url:
                    return urlsplit(ws_url).path
        except Exception:
            return None
        return None

    async def handle_health(self, _request: web.Request) -> web.Response:
        """Healthcheck endpoint verifying internal CDP responsiveness."""
        sb_version = _get_seleniumbase_version()
        ad_block = bool(parse_bool_env(os.environ.get("AD_BLOCK")))
        block_images = bool(parse_bool_env(os.environ.get("BLOCK_IMAGES")))
        disable_csp = bool(parse_bool_env(os.environ.get("DISABLE_CSP")))

        if not self.http_client or not self.cdp_port:
            return web.json_response(
                {
                    "status": "starting",
                    "ready": False,
                    "engine": "seleniumbase",
                    "version": sb_version,
                },
                status=503,
            )

        ws_path = await self._fetch_browser_ws_path()
        if ws_path:
            return web.json_response(
                {
                    "status": "ok",
                    "ready": True,
                    "engine": "seleniumbase",
                    "version": sb_version,
                    "browser": self.browser_version,
                    "headless": HEADLESS_MODE,
                    "locale": LOCALE,
                    "adBlock": ad_block,
                    "blockImages": block_images,
                    "disableCsp": disable_csp,
                    "activeConnections": self.active_connections,
                }
            )
        return web.json_response(
            {
                "status": "unhealthy",
                "ready": False,
                "engine": "seleniumbase",
                "version": sb_version,
            },
            status=503,
        )

    async def _serve_root_status(
        self,
        request: web.Request,
        host_header: str,
        http_scheme: str,
        ws_scheme: str,
    ) -> web.Response:
        accept = request.headers.get("Accept", "")
        ready = bool(await self._fetch_browser_ws_path())
        if "application/json" in accept and "text/html" not in accept:
            return web.json_response(
                {
                    "status": "ok" if ready else "starting",
                    "ready": ready,
                    "engine": "seleniumbase",
                    "version": _get_seleniumbase_version(),
                    "browser": self.browser_version,
                    "cdp_version": f"{http_scheme}://{host_header}/json/version",
                    "cdp_list": f"{http_scheme}://{host_header}/json/list",
                },
                status=200 if ready else 503,
            )
        page_html = render_status_html(
            host_header=host_header,
            ws_scheme=ws_scheme,
            http_scheme=http_scheme,
            ready=ready,
            sb_version=_get_seleniumbase_version(),
            browser_label=self.browser_version,
            headless_mode=HEADLESS_MODE,
            locale=LOCALE,
            active_connections=self.active_connections,
            token_required=bool(WS_TOKEN),
            uptime_sec=int(time.monotonic() - STARTED_AT),
        )
        return web.Response(
            text=page_html,
            content_type="text/html",
            charset="utf-8",
            headers={"Cache-Control": "no-store"},
        )

    async def handle_proxy(self, request: web.Request) -> web.StreamResponse:
        """Serve status page, /json* CDP discovery, and HTTP/WebSocket CDP proxy."""
        is_ws = request.headers.get("Upgrade", "").lower() == "websocket"
        secure = is_secure_transport(request)
        ws_scheme = "wss" if secure else "ws"
        http_scheme = "https" if secure else "http"
        host_header = request.host or f"localhost:{LISTEN_PORT}"

        # Allow unauthenticated HTML dashboard on GET / (without leaking WS_TOKEN)
        if request.path == "/" and not is_ws:
            return await self._serve_root_status(request, host_header, http_scheme, ws_scheme)

        authorized, stripped_path, auth_mode = authenticate_request(
            request.path,
            request.query.get("token", ""),
            request.headers.get("Authorization", ""),
            WS_TOKEN,
        )
        if not authorized:
            return web.json_response({"error": "Unauthorized"}, status=401)

        if stripped_path == "/" and not is_ws:
            return await self._serve_root_status(request, host_header, http_scheme, ws_scheme)

        if not self.http_client or not self.cdp_port:
            return web.json_response({"error": "Browser not ready"}, status=503)

        clean_qs = _strip_query_param(request.query_string, "token")

        if is_ws:
            if stripped_path == "/":
                target_ws_path = await self._fetch_browser_ws_path()
                if not target_ws_path:
                    return web.json_response({"error": "Browser CDP endpoint unavailable"}, status=503)
            else:
                target_ws_path = stripped_path

            ws_target_url = urlunsplit(("ws", f"127.0.0.1:{self.cdp_port}", target_ws_path, clean_qs, ""))
            ws_server = web.WebSocketResponse(max_msg_size=0)
            await ws_server.prepare(request)
            self.active_connections += 1
            try:
                async with self.http_client.ws_connect(ws_target_url, max_msg_size=0) as ws_client:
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
            finally:
                self.active_connections = max(0, self.active_connections - 1)
            return ws_server

        upstream_path = stripped_path
        if upstream_path == "/json/version/":
            upstream_path = "/json/version"
        elif upstream_path == "/json/list/":
            upstream_path = "/json/list"
        elif upstream_path == "/json/":
            upstream_path = "/json"

        target_url = urlunsplit(("http", f"127.0.0.1:{self.cdp_port}", upstream_path, clean_qs, ""))
        forward_headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in ("host", "content-length", "connection", "upgrade", "authorization")
        }

        async with self.http_client.request(
            request.method,
            target_url,
            headers=forward_headers,
            data=await request.read(),
        ) as resp:
            body = await resp.read()
            if upstream_path.startswith("/json") and body:
                token_prefix = f"/{WS_TOKEN}" if (WS_TOKEN and auth_mode == "path") else ""
                query_token = WS_TOKEN if (WS_TOKEN and auth_mode == "query") else ""
                body = rewrite_cdp_json(
                    body,
                    cdp_port=self.cdp_port,
                    request_host=host_header,
                    ws_scheme=ws_scheme,
                    token_prefix=token_prefix,
                    query_token=query_token,
                )
            resp_headers = {
                k: v
                for k, v in resp.headers.items()
                if k.lower() not in ("content-encoding", "transfer-encoding", "content-length")
            }
            return web.Response(status=resp.status, headers=resp_headers, body=body)


async def main() -> None:
    if os.getpid() == 1:
        _REAPER.start()
    os.makedirs(USER_DATA_DIR, exist_ok=True)
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)
    os.chdir("/config" if os.path.isdir("/config") and os.access("/config", os.W_OK) else os.getcwd())

    server = SeleniumBaseServer()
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

    supervisor_task = asyncio.create_task(server.supervise_browser(stop_event))
    try:
        await stop_event.wait()
    finally:
        supervisor_task.cancel()
        try:
            await supervisor_task
        except asyncio.CancelledError:
            pass
        await runner.cleanup()
        await server.stop()
        _REAPER.stop()


if __name__ == "__main__":
    try:
        _maybe_drop_privileges()
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
