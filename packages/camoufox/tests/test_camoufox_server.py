import importlib
import os
import subprocess
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from config_builder import (
    build_camoufox_kwargs,
    parse_bool_env,
    parse_headless_env,
    parse_slim_fonts,
    resolve_uid_gid,
)


def _import_server_with_stubs(monkeypatch):
    """Import server.py without requiring camoufox/orjson wheels on the test host."""
    stub_modules = {}

    orjson_mod = types.ModuleType("orjson")
    orjson_mod.dumps = lambda obj: b"{}"
    stub_modules["orjson"] = orjson_mod

    camoufox_pkg = types.ModuleType("camoufox")
    exc_mod = types.ModuleType("camoufox.exceptions")
    exc_mod.CamoufoxNotInstalled = type("CamoufoxNotInstalled", (Exception,), {})
    fpgen_mod = types.ModuleType("camoufox.fpgen_model")
    fpgen_mod.ensure_fpgen_model = lambda: None
    geo_mod = types.ModuleType("camoufox.geolocation")
    geo_mod.download_mmdb = lambda: None
    geo_mod.get_mmdb_path = lambda: Path("/tmp/mmdb")
    geo_mod.needs_update = lambda: False
    pkgman_mod = types.ModuleType("camoufox.pkgman")
    pkgman_mod.CamoufoxFetcher = object
    pkgman_mod.camoufox_path = lambda download_if_missing=False: "/tmp/camoufox"
    srv_mod = types.ModuleType("camoufox.server")
    srv_mod.LAUNCH_SCRIPT = Path("/tmp/launchServer.js")
    srv_mod.get_nodejs = lambda: "node"
    srv_mod.to_camel_case_dict = lambda d: d
    utils_mod = types.ModuleType("camoufox.utils")
    utils_mod.launch_options = lambda **kw: kw
    utils_mod.start_virtual_display = lambda headless, *_a: (None, headless)

    stub_modules.update(
        {
            "camoufox": camoufox_pkg,
            "camoufox.exceptions": exc_mod,
            "camoufox.fpgen_model": fpgen_mod,
            "camoufox.geolocation": geo_mod,
            "camoufox.pkgman": pkgman_mod,
            "camoufox.server": srv_mod,
            "camoufox.utils": utils_mod,
        }
    )

    for name, mod in stub_modules.items():
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.delitem(sys.modules, "server", raising=False)
    return importlib.import_module("server")


def test_default_camoufox_kwargs():
    kwargs = build_camoufox_kwargs({})
    assert kwargs == {
        "host": "127.0.0.1",
        "port": 9224,
        "ws_path": "/camoufox",
        "headless": "virtual",
    }


def test_optional_flags_and_proxy_mapping():
    kwargs = build_camoufox_kwargs({
        "HEADLESS": "true",
        "GEOIP": "true",
        "OS_TARGET": "windows",
        "LOCALE": "pt-BR,en-US",
        "BLOCK_IMAGES": "true",
        "BLOCK_WEBRTC": "false",
        "DISABLE_COOP": "true",
        "MAIN_WORLD_EVAL": "true",
        "PROXY_SERVER": "http://proxy:8080",
        "PROXY_USERNAME": "alice",
        "PROXY_PASSWORD": "secret",
    })
    assert kwargs["headless"] is True
    assert kwargs["geoip"] is True
    assert kwargs["os"] == "windows"
    assert kwargs["locale"] == ["pt-BR", "en-US"]
    assert kwargs["block_images"] is True
    assert kwargs["block_webrtc"] is False
    assert kwargs["disable_coop"] is True
    assert kwargs["main_world_eval"] is True
    assert kwargs["proxy"] == {
        "server": "http://proxy:8080",
        "username": "alice",
        "password": "secret",
    }


def test_main_world_eval_primary_and_alias_precedence():
    assert "main_world_eval" not in build_camoufox_kwargs({})
    assert build_camoufox_kwargs({"CAMOUFOX_MAIN_WORLD_EVAL": "true"})["main_world_eval"] is True
    assert build_camoufox_kwargs({"CAMOUFOX_MAIN_WORLD_EVAL": "false"})["main_world_eval"] is False
    assert (
        build_camoufox_kwargs({"MAIN_WORLD_EVAL": "", "CAMOUFOX_MAIN_WORLD_EVAL": "true"})["main_world_eval"]
        is True
    )
    assert (
        build_camoufox_kwargs({"MAIN_WORLD_EVAL": "false", "CAMOUFOX_MAIN_WORLD_EVAL": "true"})["main_world_eval"]
        is False
    )
    assert (
        build_camoufox_kwargs({"MAIN_WORLD_EVAL": "true", "CAMOUFOX_MAIN_WORLD_EVAL": "false"})["main_world_eval"]
        is True
    )


def test_invalid_inputs_raise_value_error():
    with pytest.raises(ValueError):
        parse_bool_env("maybe")
    with pytest.raises(ValueError):
        parse_headless_env("desktop")
    with pytest.raises(ValueError):
        build_camoufox_kwargs({"OS_TARGET": "freebsd"})
    with pytest.raises(ValueError):
        build_camoufox_kwargs({"MAIN_WORLD_EVAL": "maybe"})
    with pytest.raises(ValueError):
        build_camoufox_kwargs({"CAMOUFOX_MAIN_WORLD_EVAL": "maybe"})
    with pytest.raises(ValueError):
        resolve_uid_gid({"PUID": "-1"})


def test_slim_fonts_and_uid_gid_resolution():
    assert parse_slim_fonts({}) is False
    assert parse_slim_fonts({"SLIM_FONTS": "true"}) is True
    assert parse_slim_fonts({"SLIM_FONTS": "false"}) is False

    assert resolve_uid_gid({}) is None
    assert resolve_uid_gid({"PUID": "1000", "PGID": "1000"}) == (1000, 1000)
    assert resolve_uid_gid({"PUID": "1000"}) == (1000, 1000)
    assert resolve_uid_gid({"PGID": "911"}) == (911, 911)


def test_stop_process_terminates_immediately_without_stdin_wait(monkeypatch):
    server = _import_server_with_stubs(monkeypatch)
    events = []

    class FakeProc:
        stdin = None

        def poll(self):
            return None

        def terminate(self):
            events.append("terminate")

        def wait(self, timeout=None):
            events.append(("wait", timeout))
            return 0

        def kill(self):
            events.append("kill")

    server._stop_process(FakeProc(), close_stdin=False, graceful_timeout=3.0)
    assert events == ["terminate", ("wait", 3.0)]


def test_stop_process_closes_stdin_gracefully_before_terminate(monkeypatch):
    server = _import_server_with_stubs(monkeypatch)
    events = []

    class FakeStdin:
        closed = False

        def close(self):
            self.closed = True
            events.append("stdin.close")

    class FakeProc:
        def __init__(self):
            self.stdin = FakeStdin()

        def poll(self):
            return None

        def terminate(self):
            events.append("terminate")

        def wait(self, timeout=None):
            events.append(("wait", timeout))
            return 0

        def kill(self):
            events.append("kill")

    server._stop_process(FakeProc(), close_stdin=True, graceful_timeout=5.0)
    assert events == ["stdin.close", ("wait", 5.0)]


def test_stop_process_falls_back_to_kill_on_timeout(monkeypatch):
    server = _import_server_with_stubs(monkeypatch)
    events = []

    class StuckProc:
        stdin = None

        def poll(self):
            return None

        def terminate(self):
            events.append("terminate")

        def wait(self, timeout=None):
            events.append(("wait", timeout))
            if "kill" not in events:
                raise subprocess.TimeoutExpired(cmd="fake", timeout=timeout)
            return -9

        def kill(self):
            events.append("kill")

    server._stop_process(StuckProc(), close_stdin=False, graceful_timeout=2.0)
    assert events == ["terminate", ("wait", 2.0), "kill", ("wait", 5)]


def test_maybe_drop_privileges_defaults_to_65532(monkeypatch, tmp_path):
    server = _import_server_with_stubs(monkeypatch)
    exec_calls = []
    chown_calls = []

    monkeypatch.setattr(os, "geteuid", lambda: 0, raising=False)
    monkeypatch.delenv("_CAMOUFOX_PRIV_DROPPED", raising=False)
    monkeypatch.delenv("PUID", raising=False)
    monkeypatch.delenv("PGID", raising=False)
    monkeypatch.setattr(server, "_chown_tree", lambda root, uid, gid: chown_calls.append((root, uid, gid)))
    monkeypatch.setattr(server, "_BOOTSTRAP_STATUS_FILE", tmp_path / "status.json")
    monkeypatch.setattr(server.shutil, "which", lambda _name: "/usr/bin/setpriv")
    monkeypatch.setattr(server.os, "execv", lambda path, argv: exec_calls.append((path, argv)))

    # Avoid creating /config on Windows hosts by patching Path.mkdir
    monkeypatch.setattr(Path, "mkdir", lambda self, *a, **kw: None)

    server._maybe_drop_privileges()

    assert chown_calls == [(Path("/config"), 65532, 65532)]
    assert len(exec_calls) == 1
    bin_path, argv = exec_calls[0]
    assert bin_path == "/usr/bin/setpriv"
    assert "--reuid=65532" in argv
    assert "--regid=65532" in argv
    assert "--clear-groups" in argv


def test_maybe_drop_privileges_skips_when_explicitly_zero(monkeypatch):
    server = _import_server_with_stubs(monkeypatch)
    exec_calls = []

    monkeypatch.setattr(os, "geteuid", lambda: 0, raising=False)
    monkeypatch.delenv("_CAMOUFOX_PRIV_DROPPED", raising=False)
    monkeypatch.setenv("PUID", "0")
    monkeypatch.setenv("PGID", "0")
    monkeypatch.setattr(server.os, "execv", lambda path, argv: exec_calls.append((path, argv)))

    server._maybe_drop_privileges()
    assert exec_calls == []


def test_launch_camoufox_once_forwards_main_world_eval(monkeypatch):
    server = _import_server_with_stubs(monkeypatch)
    captured_launch_kwargs = {}

    def fake_launch_options(**kw):
        captured_launch_kwargs.update(kw)
        return kw

    class FakeStdin:
        def __init__(self):
            self.written = []

        def write(self, data):
            self.written.append(data)

        def flush(self):
            pass

    class FakePopen:
        def __init__(self, *_args, **_kwargs):
            self.stdin = FakeStdin()

    monkeypatch.delenv("MAIN_WORLD_EVAL", raising=False)
    monkeypatch.setenv("CAMOUFOX_MAIN_WORLD_EVAL", "true")
    monkeypatch.setattr(server, "launch_options", fake_launch_options)
    monkeypatch.setattr(server.subprocess, "Popen", FakePopen)

    proc, _vdisp = server._launch_camoufox_once()
    assert captured_launch_kwargs["main_world_eval"] is True
    assert len(proc.stdin.written) == 1


def test_zombie_reaper_skips_tracked_respects_grace_and_spawning(monkeypatch, tmp_path):
    server = _import_server_with_stubs(monkeypatch)
    for pid, comm, state, ppid in (
        (100, "firefox (main)", "Z", 1),
        (101, "orphan crash", "Z", 1),
        (102, "running", "S", 1),
        (103, "foreign", "Z", 42),
    ):
        p = tmp_path / str(pid)
        p.mkdir()
        (p / "stat").write_text(f"{pid} ({comm}) {state} {ppid} 1 1 0\n", encoding="ascii")

    reaped = []
    reaper = server.ZombieReaper(
        grace_seconds=2.0,
        proc_root=tmp_path,
        my_pid=1,
        waitpid_fn=lambda pid, flags: reaped.append((pid, flags)) or (pid, 0),
    )
    reaper.track(100)

    assert reaper.reap_once(now=10.0) == []
    with reaper.spawning():
        assert reaper.reap_once(now=15.0) == []
    assert reaper.reap_once(now=12.5) == [101]
    assert reaped == [(101, getattr(os, "WNOHANG", 0))]


def test_zombie_reaper_sigchld_handler_is_lock_free(monkeypatch, tmp_path):
    server = _import_server_with_stubs(monkeypatch)
    reaper = server.ZombieReaper(
        proc_root=tmp_path,
        my_pid=1,
        waitpid_fn=lambda pid, flags: (pid, 0),
    )

    def fail_set():
        raise AssertionError("SIGCHLD handler must not call Event.set()")

    monkeypatch.setattr(reaper._wake, "set", fail_set)

    writes = []
    monkeypatch.setattr(server.os, "write", lambda fd, data: writes.append((fd, data)) or len(data))

    reaper._on_sigchld(17, None)
    assert writes == []

    reaper._wake_w = 99
    reaper._on_sigchld(17, None)
    assert writes == [(99, b"\x01")]

    def raise_oserror(_fd, _data):
        raise OSError("pipe full")

    monkeypatch.setattr(server.os, "write", raise_oserror)
    reaper._on_sigchld(17, None)


def test_zombie_reaper_start_stop_restores_sigchld_and_closes_pipe(monkeypatch, tmp_path):
    import signal

    if os.name != "posix" or not hasattr(signal, "SIGCHLD"):
        return

    server = _import_server_with_stubs(monkeypatch)
    prev = signal.getsignal(signal.SIGCHLD)
    reaper = server.ZombieReaper(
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

