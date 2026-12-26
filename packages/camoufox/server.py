"""Supervisor running the official Camoufox Playwright server and WS/HTTP proxy."""

from __future__ import annotations

import base64
import contextlib
import importlib.metadata
import json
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

import orjson
from camoufox.exceptions import CamoufoxNotInstalled
from camoufox.fpgen_model import ensure_fpgen_model
from camoufox.geolocation import download_mmdb, get_mmdb_path, needs_update
from camoufox.pkgman import CamoufoxFetcher, camoufox_path
from camoufox.server import LAUNCH_SCRIPT, get_nodejs, to_camel_case_dict
from camoufox.utils import launch_options, start_virtual_display

from config_builder import (
    build_camoufox_kwargs,
    parse_bool_env,
    parse_slim_fonts,
    resolve_uid_gid,
)

DEFAULT_NONROOT_UID = 65532
DEFAULT_NONROOT_GID = 65532

_STOPPING = False
_IN_BOOTSTRAP_DOWNLOAD = False
_STOP_EVENT = threading.Event()
_BOOTSTRAP_STATUS_FILE = Path(os.environ.get("BOOTSTRAP_STATUS_FILE") or "/tmp/camoufox-bootstrap.json")
_SLIM_FONT_MAX_BYTES = 5 * 1024 * 1024
_FONT_SUFFIXES = {".ttf", ".ttc", ".otf", ".woff", ".woff2"}


class ZombieReaper:
    """Starvation-free, race-free PID 1 orphan reaper using /proc/<pid>/stat + waitpid(pid).

    Only reaps exited zombie children whose PPID equals my_pid and that are NOT in
    the tracked direct-child set, after a grace period while no spawn is active.
    """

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


def _extract_display_pid(virtual_display: Any) -> Optional[int]:
    if virtual_display is None:
        return None
    for attr in ("pid",):
        val = getattr(virtual_display, attr, None)
        if isinstance(val, int) and val > 0:
            return val
    proc = getattr(virtual_display, "proc", None)
    val = getattr(proc, "pid", None)
    return val if isinstance(val, int) and val > 0 else None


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
    """Drop root privileges via setpriv to UID/GID 65532 (or PUID/PGID) after fixing /config ownership."""
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return
    if os.environ.get("_CAMOUFOX_PRIV_DROPPED") == "1":
        return

    ids = resolve_uid_gid()
    uid, gid = (DEFAULT_NONROOT_UID, DEFAULT_NONROOT_GID) if ids is None else ids
    if uid == 0 and gid == 0:
        return

    config_dir = Path("/config")
    (config_dir / ".cache").mkdir(parents=True, exist_ok=True)
    _chown_tree(config_dir, uid, gid)

    for stale in (_BOOTSTRAP_STATUS_FILE, _BOOTSTRAP_STATUS_FILE.with_suffix(".tmp")):
        try:
            stale.unlink(missing_ok=True)
        except OSError:
            pass

    setpriv_bin = shutil.which("setpriv") or "/usr/bin/setpriv"
    os.environ["_CAMOUFOX_PRIV_DROPPED"] = "1"
    os.environ.setdefault("HOME", "/config")
    os.environ.setdefault("XDG_CACHE_HOME", "/config/.cache")
    print(f"[camoufox-supervisor] Dropping root privileges to uid={uid} gid={gid}", flush=True)
    os.execv(
        setpriv_bin,
        [
            setpriv_bin,
            f"--reuid={uid}",
            f"--regid={gid}",
            "--clear-groups",
            sys.executable,
            "-u",
            __file__,
            *sys.argv[1:],
        ],
    )


def _stop_process(
    proc: Optional[subprocess.Popen],
    close_stdin: bool = False,
    graceful_timeout: float = 5.0,
) -> None:
    if proc is None:
        return
    if close_stdin and proc.stdin and not proc.stdin.closed:
        try:
            proc.stdin.close()
        except OSError:
            pass
    if proc.poll() is not None:
        _REAPER.untrack(getattr(proc, "pid", None))
        return
    if close_stdin:
        try:
            proc.wait(timeout=graceful_timeout)
            _REAPER.untrack(getattr(proc, "pid", None))
            return
        except subprocess.TimeoutExpired:
            pass
    try:
        proc.terminate()
    except OSError:
        _REAPER.untrack(getattr(proc, "pid", None))
        return
    try:
        proc.wait(timeout=graceful_timeout)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
            proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
    finally:
        _REAPER.untrack(getattr(proc, "pid", None))


def _stop_virtual_display(virtual_display: Any) -> None:
    if virtual_display is None:
        return
    disp_pid = _extract_display_pid(virtual_display)
    try:
        virtual_display.kill()
    except Exception:
        pass
    finally:
        _REAPER.untrack(disp_pid)


def _write_bootstrap_status(phase: str, message: str) -> None:
    try:
        _BOOTSTRAP_STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _BOOTSTRAP_STATUS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"phase": phase, "message": message}), encoding="utf-8")
        tmp.replace(_BOOTSTRAP_STATUS_FILE)
    except OSError:
        pass


def _prune_large_fonts(browser_dir: Path, max_bytes: int = _SLIM_FONT_MAX_BYTES) -> None:
    fonts_dir = browser_dir / "fonts"
    if not fonts_dir.is_dir():
        return
    removed = 0
    freed_bytes = 0
    for font_file in fonts_dir.rglob("*"):
        if not font_file.is_file() or font_file.suffix.lower() not in _FONT_SUFFIXES:
            continue
        try:
            sz = font_file.stat().st_size
            if sz > max_bytes:
                font_file.unlink()
                removed += 1
                freed_bytes += sz
        except OSError:
            pass
    if removed:
        print(
            f"[camoufox-supervisor] SLIM_FONTS pruned {removed} font file(s) > {max_bytes // (1024 * 1024)} MiB "
            f"(freed {freed_bytes / (1024 * 1024):.1f} MiB in {fonts_dir})",
            flush=True,
        )


def _ensure_camoufox_runtime() -> bool:
    """Ensure the pinned Camoufox browser (and optional GeoIP DB) exists in /config/.cache."""
    try:
        browser_dir = Path(camoufox_path(download_if_missing=False))
        print(f"[camoufox-supervisor] Using cached Camoufox browser at {browser_dir}", flush=True)
    except CamoufoxNotInstalled:
        delays = (5, 15, 30, 60)
        browser_dir = None
        for attempt in range(len(delays) + 1):
            if _STOPPING:
                return False
            _write_bootstrap_status(
                "downloading",
                "First-run setup: downloading Camoufox browser (~1.2 GB) into persistent cache (/config/.cache)...",
            )
            print(
                f"[camoufox-supervisor] Camoufox browser not cached; downloading pinned build (attempt {attempt + 1})...",
                flush=True,
            )
            try:
                _set_bootstrap_download(True)
                CamoufoxFetcher().install()
                _set_bootstrap_download(False)
                browser_dir = Path(camoufox_path(download_if_missing=False))
                break
            except Exception as exc:
                _set_bootstrap_download(False)
                if _STOPPING or attempt >= len(delays):
                    _write_bootstrap_status("error", f"Failed to download Camoufox browser: {exc}")
                    raise
                wait_s = delays[attempt]
                print(
                    f"[camoufox-supervisor] Download failed ({exc}); retrying in {wait_s}s...",
                    flush=True,
                )
                if _STOP_EVENT.wait(wait_s):
                    return False
        assert browser_dir is not None

    if parse_slim_fonts():
        _prune_large_fonts(browser_dir)

    ensure_fpgen_model()

    if parse_bool_env(os.environ.get("GEOIP")):
        mmdb_path = get_mmdb_path()
        if not mmdb_path.exists() or needs_update():
            _write_bootstrap_status("downloading", "Downloading GeoIP database into /config/.cache...")
            print("[camoufox-supervisor] Fetching GeoIP database on demand...", flush=True)
            _set_bootstrap_download(True)
            try:
                download_mmdb()
            finally:
                _set_bootstrap_download(False)

    return True


def _set_bootstrap_download(active: bool) -> None:
    global _IN_BOOTSTRAP_DOWNLOAD
    _IN_BOOTSTRAP_DOWNLOAD = active


def _launch_camoufox_once() -> tuple[subprocess.Popen, Any]:
    kwargs = build_camoufox_kwargs()
    if kwargs.get("main_world_eval"):
        print(
            "[camoufox-supervisor] Main world evaluation enabled (main_world_eval=True; prefix scripts with 'mw:')",
            flush=True,
        )
    with _REAPER.spawning():
        virtual_display, resolved_headless = start_virtual_display(kwargs.get("headless"), False, kwargs)
        _REAPER.track(_extract_display_pid(virtual_display))
    kwargs["headless"] = resolved_headless
    try:
        config = launch_options(**kwargs)
        nodejs = get_nodejs()
        driver_package = Path(nodejs).parent / "package"
        payload = base64.b64encode(orjson.dumps(to_camel_case_dict(config))).decode() + "\n"

        with _REAPER.spawning():
            proc = subprocess.Popen(
                [nodejs, str(LAUNCH_SCRIPT), str(driver_package)],
                cwd=driver_package,
                stdin=subprocess.PIPE,
                stdout=sys.stdout,
                stderr=sys.stderr,
                text=True,
            )
            _REAPER.track(getattr(proc, "pid", None))
        assert proc.stdin is not None
        proc.stdin.write(payload)
        proc.stdin.flush()
        return proc, virtual_display
    except Exception:
        _stop_virtual_display(virtual_display)
        raise


def main() -> int:
    global _STOPPING

    _maybe_drop_privileges()

    _STOPPING = False
    _set_bootstrap_download(False)
    _STOP_EVENT.clear()

    def handle_signal(signum, _frame):
        global _STOPPING, _IN_BOOTSTRAP_DOWNLOAD
        print(f"[camoufox-supervisor] Received signal {signum}, shutting down...", flush=True)
        _STOPPING = True
        _STOP_EVENT.set()
        if _IN_BOOTSTRAP_DOWNLOAD:
            _IN_BOOTSTRAP_DOWNLOAD = False
            raise SystemExit(0)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    if os.getpid() == 1:
        _REAPER.start()

    if hasattr(os, "geteuid"):
        print(
            f"[camoufox-supervisor] Running as uid={os.geteuid()} gid={os.getegid()}",
            flush=True,
        )

    os.environ.setdefault("HOME", "/config")
    os.environ.setdefault("XDG_CACHE_HOME", "/config/.cache")
    Path(os.environ["XDG_CACHE_HOME"]).mkdir(parents=True, exist_ok=True)
    os.environ["GDK_BACKEND"] = "x11"
    os.environ["MOZ_ENABLE_WAYLAND"] = "0"

    _write_bootstrap_status("starting", "Initializing Camoufox proxy...")

    node_bin = shutil.which("node") or get_nodejs()
    proxy_script = Path(__file__).resolve().with_name("proxy.mjs")
    proxy_env = os.environ.copy()
    proxy_env["BOOTSTRAP_STATUS_FILE"] = str(_BOOTSTRAP_STATUS_FILE)
    try:
        proxy_env.setdefault("CAMOUFOX_LIB_VERSION", importlib.metadata.version("camoufox"))
    except importlib.metadata.PackageNotFoundError:
        pass

    with _REAPER.spawning():
        proxy_proc = subprocess.Popen(
            [node_bin, str(proxy_script)],
            env=proxy_env,
            stdout=sys.stdout,
            stderr=sys.stderr,
        )
        _REAPER.track(getattr(proxy_proc, "pid", None))

    camoufox_proc: Optional[subprocess.Popen] = None
    virtual_display: Any = None
    try:
        if not _ensure_camoufox_runtime() or _STOPPING:
            return 0
        _write_bootstrap_status("starting", "Starting Camoufox Playwright server...")

        while not _STOPPING:
            if proxy_proc.poll() is not None:
                _REAPER.untrack(getattr(proxy_proc, "pid", None))
                print(
                    f"[camoufox-supervisor] Proxy exited unexpectedly ({proxy_proc.returncode}), restarting...",
                    flush=True,
                )
                with _REAPER.spawning():
                    proxy_proc = subprocess.Popen(
                        [node_bin, str(proxy_script)],
                        env=proxy_env,
                        stdout=sys.stdout,
                        stderr=sys.stderr,
                    )
                    _REAPER.track(getattr(proxy_proc, "pid", None))

            if camoufox_proc is None or camoufox_proc.poll() is not None:
                if camoufox_proc is not None:
                    _REAPER.untrack(getattr(camoufox_proc, "pid", None))
                    _stop_virtual_display(virtual_display)
                    virtual_display = None
                    print(
                        f"[camoufox-supervisor] Camoufox server exited ({camoufox_proc.returncode}), restarting in 2s...",
                        flush=True,
                    )
                    if _STOP_EVENT.wait(2) or _STOPPING:
                        break
                print("[camoufox-supervisor] Launching Camoufox Playwright server...", flush=True)
                camoufox_proc, virtual_display = _launch_camoufox_once()
                _write_bootstrap_status("ready", "Ready")

            _STOP_EVENT.wait(0.5)
    finally:
        _stop_process(camoufox_proc, close_stdin=True, graceful_timeout=5.0)
        _stop_virtual_display(virtual_display)
        _stop_process(proxy_proc, close_stdin=False, graceful_timeout=3.0)
        _REAPER.stop()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
