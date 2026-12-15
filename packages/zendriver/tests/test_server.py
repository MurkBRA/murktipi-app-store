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
    assert "--no-sandbox" in args
    assert "--disable-dev-shm-usage" in args
    assert "--remote-debugging-port=9223" in args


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
