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
