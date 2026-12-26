"""Unit tests for packages/zendriver/server.py."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace


def _load_server_module():
    server_path = Path(__file__).resolve().parents[1] / "server.py"
    spec = importlib.util.spec_from_file_location("zendriver_server", server_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_build_browser_args_defaults(monkeypatch):
    monkeypatch.delenv("LOCALE", raising=False)
    monkeypatch.delenv("PROXY_SERVER", raising=False)
    monkeypatch.delenv("BROWSER_ARGS", raising=False)
    srv = _load_server_module()
    args = srv.build_browser_args()
    assert "--disable-dev-shm-usage" in args
    assert "--disable-gpu-sandbox" in args


def test_build_browser_args_locale_and_proxy(monkeypatch):
    monkeypatch.setenv("LOCALE", "pt-BR,en-US")
    monkeypatch.setenv("PROXY_SERVER", "http://127.0.0.1:8080")
    srv = _load_server_module()
    args = srv.build_browser_args()
    assert "--lang=pt-BR" in args
    assert "--proxy-server=http://127.0.0.1:8080" in args


def test_is_authorized_with_token(monkeypatch):
    monkeypatch.setenv("WS_TOKEN", "secret-123")
    srv = _load_server_module()

    req_ok_header = SimpleNamespace(headers={"Authorization": "Bearer secret-123"}, query={})
    req_ok_query = SimpleNamespace(headers={}, query={"token": "secret-123"})
    req_bad = SimpleNamespace(headers={"Authorization": "Bearer wrong"}, query={})

    assert srv.is_authorized(req_ok_header) is True
    assert srv.is_authorized(req_ok_query) is True
    assert srv.is_authorized(req_bad) is False


def test_cleanup_singleton_locks(tmp_path):
    import os
    srv = _load_server_module()
    for name in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
        p = tmp_path / name
        try:
            os.symlink("oldhost-123", p)
        except OSError:
            p.write_text("lock")
    keep = tmp_path / "Preferences"
    keep.write_text("{}")

    srv.cleanup_singleton_locks(str(tmp_path))

    for name in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
        assert not os.path.lexists(tmp_path / name)
    assert keep.exists()


def test_zombie_reaper_skips_tracked_respects_grace_and_spawning(tmp_path):
    srv = _load_server_module()
    for pid, comm, state, ppid in (
        (200, "chrome (gpu)", "Z", 1),
        (201, "orphan cat", "Z", 1),
        (202, "alive", "S", 1),
        (203, "foreign", "Z", 99),
    ):
        p = tmp_path / str(pid)
        p.mkdir()
        (p / "stat").write_text(f"{pid} ({comm}) {state} {ppid} 1 1 0\n", encoding="ascii")

    reaped = []
    reaper = srv.ZombieReaper(
        grace_seconds=2.0,
        proc_root=tmp_path,
        my_pid=1,
        waitpid_fn=lambda pid, flags: reaped.append((pid, flags)) or (pid, 0),
    )
    reaper.track(200)

    assert reaper.reap_once(now=10.0) == []
    with reaper.spawning():
        assert reaper.reap_once(now=15.0) == []
    assert reaper.reap_once(now=12.5) == [201]
    assert reaped == [(201, getattr(srv.os, "WNOHANG", 0))]


def test_server_stop_kills_browser_when_stop_hangs(monkeypatch):
    import asyncio

    srv = _load_server_module()
    killed = []
    waited = []
    untracked = []

    class FakeProc:
        pid = 4321

        def poll(self):
            return None

        def kill(self):
            killed.append(self.pid)

        def wait(self, timeout=None):
            waited.append(timeout)
            return -9

    class HangingBrowser:
        _process = FakeProc()

        async def stop(self, timeout=3.0):
            await asyncio.sleep(10.0)

    class FakeXvfb:
        pid = 5432

        def __init__(self):
            self.terminated = False

        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            return 0

    real_wait_for = asyncio.wait_for

    async def fast_wait_for(coro, timeout=None):
        return await real_wait_for(coro, timeout=0.05)

    monkeypatch.setattr(srv.asyncio, "wait_for", fast_wait_for)
    monkeypatch.setattr(srv._REAPER, "untrack", lambda pid: untracked.append(pid))

    instance = srv.ZendriverServer()
    instance.browser = HangingBrowser()
    xvfb = FakeXvfb()
    instance.xvfb_proc = xvfb

    asyncio.run(instance.stop())

    assert killed == [4321]
    assert waited == [1.5]
    assert xvfb.terminated is True
    assert untracked == [4321, 5432]
    assert instance.browser is None
    assert instance.xvfb_proc is None


def test_zombie_reaper_sigchld_handler_is_lock_free(monkeypatch, tmp_path):
    srv = _load_server_module()
    reaper = srv.ZombieReaper(
        proc_root=tmp_path,
        my_pid=1,
        waitpid_fn=lambda pid, flags: (pid, 0),
    )

    def fail_set():
        raise AssertionError("SIGCHLD handler must not call Event.set()")

    monkeypatch.setattr(reaper._wake, "set", fail_set)

    writes = []
    monkeypatch.setattr(srv.os, "write", lambda fd, data: writes.append((fd, data)) or len(data))

    # No pipe configured: should be a safe no-op.
    reaper._on_sigchld(17, None)
    assert writes == []

    # Pipe configured: should write a single byte without touching Event locks.
    reaper._wake_w = 99
    reaper._on_sigchld(17, None)
    assert writes == [(99, b"\x01")]

    # OSError (e.g. EAGAIN/EBADF) must be swallowed safely inside signal context.
    def raise_oserror(_fd, _data):
        raise OSError("pipe full")

    monkeypatch.setattr(srv.os, "write", raise_oserror)
    reaper._on_sigchld(17, None)


def test_zombie_reaper_start_stop_restores_sigchld_and_closes_pipe(tmp_path):
    import os
    import signal

    if os.name != "posix" or not hasattr(signal, "SIGCHLD"):
        return

    srv = _load_server_module()
    prev = signal.getsignal(signal.SIGCHLD)
    reaper = srv.ZombieReaper(
        poll_interval=0.2,
        proc_root=tmp_path,
        my_pid=1,
        waitpid_fn=lambda pid, flags: (pid, 0),
    )
    reaper.start()
    try:
        assert reaper._wake_r is not None and reaper._wake_w is not None
        assert signal.getsignal(signal.SIGCHLD) == reaper._on_sigchld
        reaper._on_sigchld(signal.SIGCHLD, None)
    finally:
        reaper.stop()

    assert signal.getsignal(signal.SIGCHLD) == prev
    assert reaper._wake_r is None and reaper._wake_w is None

