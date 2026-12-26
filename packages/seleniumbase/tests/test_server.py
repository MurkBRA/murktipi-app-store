"""Unit and proxy integration tests for packages/seleniumbase."""

from __future__ import annotations

import asyncio
import importlib
import json
import os
import sys
from pathlib import Path

import aiohttp
from aiohttp import web
import pytest

PKG_DIR = Path(__file__).resolve().parents[1]
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

from config_builder import (  # noqa: E402
    build_browser_args,
    build_seleniumbase_kwargs,
    normalize_proxy_for_seleniumbase,
    parse_bool_env,
    parse_headless_env,
    resolve_uid_gid,
)


def _reload_server(monkeypatch, env_overrides: dict[str, str] | None = None):
    for key in (
        "WS_TOKEN",
        "HEADLESS",
        "LOCALE",
        "PROXY_SERVER",
        "USER_AGENT",
        "AD_BLOCK",
        "BLOCK_IMAGES",
        "DISABLE_CSP",
        "BROWSER_ARGS",
        "PORT",
    ):
        monkeypatch.delenv(key, raising=False)
    if env_overrides:
        for k, v in env_overrides.items():
            monkeypatch.setenv(k, v)
    monkeypatch.delitem(sys.modules, "server", raising=False)
    return importlib.import_module("server")


def test_build_browser_args_defaults():
    args = build_browser_args({})
    assert "--disable-dev-shm-usage" in args
    assert "--disable-gpu-sandbox" in args
    assert not any(a.startswith("--lang=") for a in args)
    assert "--blink-settings=imagesEnabled=false" not in args


def test_build_browser_args_locale_images_and_extra():
    args = build_browser_args(
        {
            "LOCALE": "pt-BR,en-US",
            "BLOCK_IMAGES": "true",
            "BROWSER_ARGS": '--window-size=1280,720 --user-agent="Custom Agent"',
        }
    )
    assert "--lang=pt-BR" in args
    assert "--blink-settings=imagesEnabled=false" in args
    assert "--window-size=1280,720" in args
    assert "--user-agent=Custom Agent" in args


def test_normalize_proxy_for_seleniumbase():
    assert normalize_proxy_for_seleniumbase(None) is None
    assert normalize_proxy_for_seleniumbase("  ") is None
    assert normalize_proxy_for_seleniumbase("http://127.0.0.1:8080") == "http://127.0.0.1:8080"
    assert normalize_proxy_for_seleniumbase("socks5://127.0.0.1:1080") == "socks5://127.0.0.1:1080"
    assert normalize_proxy_for_seleniumbase("http://alice:secret@proxy.local:8080") == "alice:secret@proxy.local:8080"
    assert normalize_proxy_for_seleniumbase("https://alice:secret@proxy.local:8443") == "alice:secret@https://proxy.local:8443"
    assert normalize_proxy_for_seleniumbase("alice:secret@proxy.local:8080") == "alice:secret@proxy.local:8080"


def test_build_seleniumbase_kwargs_omits_host_and_port():
    kwargs = build_seleniumbase_kwargs(
        {
            "HEADLESS": "virtual",
            "LOCALE": "pt-BR,en-US",
            "PROXY_SERVER": "http://user:pass@127.0.0.1:8080",
            "USER_AGENT": "Mozilla/5.0 Test",
            "AD_BLOCK": "true",
            "DISABLE_CSP": "true",
        },
        browser_executable_path="/usr/bin/chromium",
    )
    assert "host" not in kwargs
    assert "port" not in kwargs
    assert kwargs["headless"] is False
    assert kwargs["headed"] is True
    assert kwargs["xvfb"] is False
    assert kwargs["sandbox"] is False
    assert kwargs["user_data_dir"] == "/config/profile"
    assert kwargs["downloads_path"] == "/config/downloads"
    assert kwargs["browser_executable_path"] == "/usr/bin/chromium"
    assert kwargs["lang"] == "pt-BR,en-US"
    assert kwargs["proxy"] == "user:pass@127.0.0.1:8080"
    assert kwargs["agent"] == "Mozilla/5.0 Test"
    assert kwargs["ad_block"] is True
    assert kwargs["disable_csp"] is True


def test_build_seleniumbase_kwargs_native_headless_and_validation():
    kwargs = build_seleniumbase_kwargs({"HEADLESS": "true"})
    assert kwargs["headless"] is True
    assert kwargs["headed"] is False
    assert kwargs["xvfb"] is False

    with pytest.raises(ValueError):
        parse_bool_env("maybe")
    with pytest.raises(ValueError):
        parse_headless_env("desktop")
    with pytest.raises(ValueError):
        resolve_uid_gid({"PUID": "-1"})


def test_authenticate_request_modes(monkeypatch):
    srv = _reload_server(monkeypatch, {"WS_TOKEN": "secret-123"})

    assert srv.authenticate_request("/json/version", "", "Bearer secret-123", "secret-123") == (
        True,
        "/json/version",
        "bearer",
    )
    assert srv.authenticate_request("/json/version", "secret-123", "", "secret-123") == (
        True,
        "/json/version",
        "query",
    )
    assert srv.authenticate_request("/secret-123", "", "", "secret-123") == (
        True,
        "/",
        "path",
    )
    assert srv.authenticate_request("/secret-123/json/version", "", "", "secret-123") == (
        True,
        "/json/version",
        "path",
    )
    assert srv.authenticate_request("/json/version", "wrong", "", "secret-123") == (
        False,
        "/json/version",
        "none",
    )


def test_cleanup_singleton_locks(tmp_path, monkeypatch):
    srv = _reload_server(monkeypatch)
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


def test_zombie_reaper_skips_tracked_respects_grace_and_spawning(tmp_path, monkeypatch):
    srv = _reload_server(monkeypatch)
    for pid, comm, state, ppid in (
        (100, "chromium (main)", "Z", 1),
        (101, "crashpad", "Z", 1),
        (102, "running-helper", "S", 1),
        (103, "other-parent", "Z", 50),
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
    reaper.track(100)

    # First sight records timestamps; nothing reaped yet
    assert reaper.reap_once(now=10.0) == []
    assert reaped == []

    # Active spawn defers reaping even past grace period
    with reaper.spawning():
        assert reaper.reap_once(now=15.0) == []
    assert reaped == []

    # Once idle and past grace, only untracked zombie with ppid==1 (101) is reaped
    assert reaper.reap_once(now=12.5) == [101]
    assert reaped == [(101, getattr(srv.os, "WNOHANG", 0))]


def test_zombie_reaper_sigchld_handler_is_lock_free(monkeypatch, tmp_path):
    srv = _reload_server(monkeypatch)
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

    reaper._on_sigchld(17, None)
    assert writes == []

    reaper._wake_w = 99
    reaper._on_sigchld(17, None)
    assert writes == [(99, b"\x01")]

    def raise_oserror(_fd, _data):
        raise OSError("pipe full")

    monkeypatch.setattr(srv.os, "write", raise_oserror)
    reaper._on_sigchld(17, None)


def test_zombie_reaper_start_stop_restores_sigchld_and_closes_pipe(monkeypatch, tmp_path):
    import signal

    if os.name != "posix" or not hasattr(signal, "SIGCHLD"):
        return

    srv = _reload_server(monkeypatch)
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



def test_maybe_drop_privileges_drops_ids_and_reexecs_directly(monkeypatch, tmp_path):
    srv = _reload_server(monkeypatch)
    monkeypatch.delenv("_SELENIUMBASE_PRIV_DROPPED", raising=False)
    events = []

    monkeypatch.setattr(srv.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(srv, "_chown_tree", lambda root, uid, gid: events.append(("chown", str(root), uid, gid)))
    monkeypatch.setattr(srv.os, "setgroups", lambda groups: events.append(("setgroups", list(groups))), raising=False)
    monkeypatch.setattr(srv.os, "setgid", lambda gid: events.append(("setgid", gid)), raising=False)
    monkeypatch.setattr(srv.os, "setuid", lambda uid: events.append(("setuid", uid)), raising=False)
    monkeypatch.setattr(srv.os, "execv", lambda exe, argv: events.append(("execv", exe, list(argv))))

    # Redirect Path("/config") creation to tmp_path by monkeypatching Path in server module
    orig_path = srv.Path
    monkeypatch.setattr(srv, "Path", lambda p: tmp_path if p == "/config" else orig_path(p))

    srv._maybe_drop_privileges()

    assert ("chown", str(tmp_path), 65532, 65532) in events
    assert ("setgroups", []) in events
    assert ("setgid", 65532) in events
    assert ("setuid", 65532) in events
    assert any(ev[0] == "execv" and ev[1] == sys.executable for ev in events)
    assert not any("setpriv" in str(ev) for ev in events)


def test_proxy_http_json_and_ws_multimode(monkeypatch):
    async def _run():
        srv = _reload_server(monkeypatch, {"WS_TOKEN": "secret-xyz"})

        cdp_port_holder = {"port": 0}

        # Mock upstream Chromium CDP server
        async def handle_version(_request):
            port = cdp_port_holder["port"]
            return web.json_response(
                {
                    "Browser": "Chrome/134.0.0.0",
                    "Protocol-Version": "1.3",
                    "webSocketDebuggerUrl": f"ws://127.0.0.1:{port}/devtools/browser/test-id",
                }
            )

        async def handle_list(_request):
            port = cdp_port_holder["port"]
            return web.json_response(
                [
                    {
                        "id": "page-1",
                        "type": "page",
                        "webSocketDebuggerUrl": f"ws://127.0.0.1:{port}/devtools/page/page-1",
                    }
                ]
            )

        async def handle_ws(request):
            ws = web.WebSocketResponse()
            await ws.prepare(request)
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    payload = json.loads(msg.data)
                    await ws.send_json({"id": payload.get("id"), "result": {"path": request.path, "qs": request.query_string}})
            return ws

        upstream = web.Application()
        upstream.router.add_get("/json/version", handle_version)
        upstream.router.add_get("/json/list", handle_list)
        upstream.router.add_get("/json", handle_list)
        upstream.router.add_get("/devtools/{tail:.*}", handle_ws)
        upstream_runner = web.AppRunner(upstream)
        await upstream_runner.setup()
        upstream_site = web.TCPSite(upstream_runner, "127.0.0.1", 0)
        await upstream_site.start()
        cdp_port = upstream_site._server.sockets[0].getsockname()[1]
        cdp_port_holder["port"] = cdp_port

        server = srv.SeleniumBaseServer()
        server.cdp_port = cdp_port
        server.http_client = aiohttp.ClientSession()

        proxy_app = web.Application()
        proxy_app.router.add_get("/health", server.handle_health)
        proxy_app.router.add_route("*", "/{tail:.*}", server.handle_proxy)
        proxy_runner = web.AppRunner(proxy_app)
        await proxy_runner.setup()
        proxy_site = web.TCPSite(proxy_runner, "127.0.0.1", 0)
        await proxy_site.start()
        proxy_port = proxy_site._server.sockets[0].getsockname()[1]
        base = f"http://127.0.0.1:{proxy_port}"

        try:
            async with aiohttp.ClientSession() as client:
                # 1. /health unauthenticated
                async with client.get(f"{base}/health") as r:
                    assert r.status == 200
                    data = await r.json()
                    assert data["ready"] is True and data["engine"] == "seleniumbase"

                # 2. / renders HTML dashboard without leaking WS_TOKEN
                async with client.get(f"{base}/") as r:
                    assert r.status == 200
                    body = await r.text()
                    assert "SeleniumBase Playwright Server" in body
                    assert "secret-xyz" not in body

                # 3. /json/version requires WS_TOKEN
                async with client.get(f"{base}/json/version") as r:
                    assert r.status == 401

                # 4. /json/version/ (trailing slash) with Bearer token rewrites host
                async with client.get(
                    f"{base}/json/version/",
                    headers={"Authorization": "Bearer secret-xyz"},
                ) as r:
                    assert r.status == 200
                    info = await r.json()
                    assert info["webSocketDebuggerUrl"] == f"ws://127.0.0.1:{proxy_port}/devtools/browser/test-id"

                # 5. /json/version?token=... preserves ?token= in rewritten webSocketDebuggerUrl
                async with client.get(f"{base}/json/version?token=secret-xyz") as r:
                    assert r.status == 200
                    info = await r.json()
                    assert info["webSocketDebuggerUrl"] == (
                        f"ws://127.0.0.1:{proxy_port}/devtools/browser/test-id?token=secret-xyz"
                    )

                # 6. /<token>/json/version rewrites with /<token> prefix and wss via X-Forwarded-Proto
                async with client.get(
                    f"{base}/secret-xyz/json/version",
                    headers={"X-Forwarded-Proto": "https"},
                ) as r:
                    assert r.status == 200
                    info = await r.json()
                    assert info["webSocketDebuggerUrl"] == (
                        f"wss://127.0.0.1:{proxy_port}/secret-xyz/devtools/browser/test-id"
                    )

                # 7. Direct Browserless/Camoufox-style WebSocket on /<token> resolves /devtools/browser/test-id
                async with client.ws_connect(f"ws://127.0.0.1:{proxy_port}/secret-xyz") as ws:
                    await ws.send_json({"id": 1, "method": "Browser.getVersion"})
                    reply = await ws.receive_json()
                    assert reply["id"] == 1
                    assert reply["result"]["path"] == "/devtools/browser/test-id"

                # 8. Standard /devtools/browser/test-id?token=... strips token before upstream
                async with client.ws_connect(
                    f"ws://127.0.0.1:{proxy_port}/devtools/browser/test-id?token=secret-xyz"
                ) as ws:
                    await ws.send_json({"id": 2, "method": "Target.getTargets"})
                    reply = await ws.receive_json()
                    assert reply["id"] == 2
                    assert reply["result"]["path"] == "/devtools/browser/test-id"
                    assert reply["result"]["qs"] == ""
        finally:
            await server.http_client.close()
            await proxy_runner.cleanup()
            await upstream_runner.cleanup()

    asyncio.run(_run())
