import importlib.util
import json
import py_compile
import re
import sys
import types
from PIL import Image


def _load_module(module_name: str, file_path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _import_server_with_aiohttp_stub(monkeypatch, pkg_dir, ws_token=""):
    """Import packages/seleniumbase/server.py without requiring aiohttp on CI test host."""
    aiohttp_mod = types.ModuleType("aiohttp")
    aiohttp_mod.WSMsgType = types.SimpleNamespace(TEXT=1, BINARY=2, CLOSE=8)
    aiohttp_mod.ClientSession = object
    aiohttp_mod.ClientTimeout = lambda **kw: kw

    web_mod = types.ModuleType("aiohttp.web")
    web_mod.Request = object
    web_mod.Response = object
    web_mod.StreamResponse = object
    web_mod.WebSocketResponse = object
    web_mod.Application = object
    web_mod.AppRunner = object
    web_mod.TCPSite = object
    web_mod.json_response = lambda data, status=200: (status, data)
    aiohttp_mod.web = web_mod

    cb_mod = _load_module("sb_config_builder_test", pkg_dir / "config_builder.py")
    monkeypatch.setitem(sys.modules, "config_builder", cb_mod)
    monkeypatch.setitem(sys.modules, "aiohttp", aiohttp_mod)
    monkeypatch.setitem(sys.modules, "aiohttp.web", web_mod)
    if ws_token:
        monkeypatch.setenv("WS_TOKEN", ws_token)
    else:
        monkeypatch.delenv("WS_TOKEN", raising=False)
    return _load_module("sb_server_test", pkg_dir / "server.py")


def test_seleniumbase_config_fields_and_secrets(get_app_config):
    config = get_app_config("seleniumbase")
    assert config["id"] == "seleniumbase"
    assert config["name"] == "SeleniumBase"
    assert config["port"] == 9225
    assert config.get("https") is None
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "4.60.3"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 3
    assert set(config["categories"]) == {"development", "automation", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]

    fields_by_var = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert "TZ" not in fields_by_var

    expected_vars = {
        "CONTAINER_NAME",
        "WS_TOKEN",
        "HEADLESS",
        "LOCALE",
        "PROXY_SERVER",
        "USER_AGENT",
        "AD_BLOCK",
        "BLOCK_IMAGES",
        "DISABLE_CSP",
        "SHM_SIZE",
        "MEM_LIMIT",
    }
    assert set(fields_by_var.keys()) == expected_vars

    assert fields_by_var["CONTAINER_NAME"]["required"] is False
    assert fields_by_var["CONTAINER_NAME"]["default"] == "seleniumbase"
    assert fields_by_var["SHM_SIZE"]["label"] == "shm_size"

    headless = fields_by_var["HEADLESS"]
    assert headless["required"] is True
    assert headless["default"] == "virtual"
    assert [o["value"] for o in headless["options"]] == ["virtual", "true"]

    assert fields_by_var["WS_TOKEN"]["type"] == "password"
    assert fields_by_var["WS_TOKEN"]["required"] is False
    assert "default" not in fields_by_var["WS_TOKEN"]

    for opt_var in expected_vars - {"CONTAINER_NAME", "HEADLESS"}:
        assert fields_by_var[opt_var]["required"] is False
        assert "default" not in fields_by_var[opt_var]


def test_seleniumbase_compose_structure_and_passthrough(get_app_config, get_app_compose):
    config = get_app_config("seleniumbase")
    compose = get_app_compose("seleniumbase")
    services = compose["services"]

    assert list(services.keys()) == ["seleniumbase"]
    svc = services["seleniumbase"]
    assert svc.get("image") == f"ghcr.io/murkbra/seleniumbase:{config['version']}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-seleniumbase}"
    assert svc.get("restart") == "unless-stopped"
    assert svc.get("shm_size") == "${SHM_SIZE:-1gb}"
    assert svc.get("mem_limit") == "${MEM_LIMIT:-2g}"
    assert svc.get("memswap_limit") == "${MEM_LIMIT:-2g}"
    assert [str(p) for p in svc.get("ports", [])] == ["${APP_PORT}:9225"]
    assert "${APP_DATA_DIR}/data/config:/config" in [str(v) for v in svc.get("volumes", [])]

    env = svc.get("environment", [])
    assert isinstance(env, list)
    assert "HEADLESS=${HEADLESS:-virtual}" in env
    assert "TZ=${TZ}" in env
    for var in ("WS_TOKEN", "LOCALE", "PROXY_SERVER", "USER_AGENT", "AD_BLOCK", "BLOCK_IMAGES", "DISABLE_CSP"):
        assert var in env
        assert not any(str(e).startswith(f"{var}=") for e in env)

    hc = svc.get("healthcheck", {})
    assert "127.0.0.1:9225/health" in " ".join(str(x) for x in hc.get("test", []))
    runtipi_cfg = svc.get("x-runtipi", {})
    assert runtipi_cfg.get("is_main") is True
    assert runtipi_cfg.get("internal_port") == 9225


def test_seleniumbase_package_dockerfile_workflow_and_builder(repo_root, get_app_config):
    config = get_app_config("seleniumbase")
    pkg_dir = repo_root / "packages" / "seleniumbase"
    for filename in (".dockerignore", "Dockerfile", "requirements.txt", "config_builder.py", "server.py"):
        assert (pkg_dir / filename).exists(), f"Missing packages/seleniumbase/{filename}"

    req_text = (pkg_dir / "requirements.txt").read_text(encoding="utf-8")
    assert f"seleniumbase=={config['version']}" in req_text

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"FROM alpine:3\.\d+@sha256:[0-9a-f]{64}", df_text)
    assert "AS builder" in df_text and "AS runtime" in df_text
    assert "chromium" in df_text
    assert "dbus-x11" in df_text
    assert "xvfb" in df_text
    assert "selenium/webdriver/common/devtools" in df_text
    assert "/usr/lib/chromium/locales" in df_text
    assert "strip --strip-unneeded" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert "EXPOSE 9225" in df_text

    workflow = repo_root / ".github" / "workflows" / "docker-seleniumbase.yml"
    assert workflow.exists()
    wf_text = workflow.read_text(encoding="utf-8")
    assert "ghcr.io" in wf_text
    assert "murkbra/seleniumbase" in wf_text
    assert "linux/amd64,linux/arm64" in wf_text
    assert "steps.appver.outputs.version" in wf_text
    assert "aquasecurity/trivy-action@" in wf_text
    assert "sbom: true" in wf_text
    assert "provenance: mode=max" in wf_text
    assert "connect_over_cdp" in wf_text

    config_builder = _load_module("sb_config_builder_pkg_test", pkg_dir / "config_builder.py")
    assert config_builder.normalize_proxy_for_seleniumbase("http://u:p@1.2.3.4:8080") == "u:p@1.2.3.4:8080"
    kwargs = config_builder.build_seleniumbase_kwargs(
        {
            "HEADLESS": "virtual",
            "LOCALE": "pt-BR,en-US",
            "PROXY_SERVER": "http://user:pass@proxy.local:8080",
            "AD_BLOCK": "true",
            "BLOCK_IMAGES": "true",
            "DISABLE_CSP": "true",
        }
    )
    assert "host" not in kwargs and "port" not in kwargs
    assert kwargs["headless"] is False
    assert kwargs["headed"] is True
    assert kwargs["xvfb"] is False
    assert kwargs["proxy"] == "user:pass@proxy.local:8080"
    assert "--lang=pt-BR" in kwargs["browser_args"]
    assert "--blink-settings=imagesEnabled=false" in kwargs["browser_args"]
    assert kwargs["ad_block"] is True
    assert kwargs["disable_csp"] is True


def test_seleniumbase_server_helpers_compile_and_rewrite(repo_root, monkeypatch):
    pkg_dir = repo_root / "packages" / "seleniumbase"
    py_compile.compile(str(pkg_dir / "config_builder.py"), doraise=True)
    py_compile.compile(str(pkg_dir / "server.py"), doraise=True)

    srv = _import_server_with_aiohttp_stub(monkeypatch, pkg_dir, ws_token="tok-123")
    assert srv.authenticate_request("/tok-123", "", "", "tok-123") == (True, "/", "path")
    assert srv.authenticate_request("/json/version", "tok-123", "", "tok-123") == (True, "/json/version", "query")
    assert srv.authenticate_request("/json/version", "", "Bearer tok-123", "tok-123") == (
        True,
        "/json/version",
        "bearer",
    )
    assert srv.authenticate_request("/json/version", "", "", "tok-123") == (False, "/json/version", "none")

    raw = json.dumps(
        {
            "Browser": "Chrome/134.0",
            "webSocketDebuggerUrl": "ws://127.0.0.1:41234/devtools/browser/id-1",
        }
    ).encode("utf-8")
    rewritten = json.loads(
        srv.rewrite_cdp_json(
            raw,
            cdp_port=41234,
            request_host="browser.example:9225",
            ws_scheme="wss",
            token_prefix="/tok-123",
        ).decode("utf-8")
    )
    assert rewritten["webSocketDebuggerUrl"] == "wss://browser.example:9225/tok-123/devtools/browser/id-1"

    html_out = srv.render_status_html(
        host_header="localhost:9225",
        ws_scheme="ws",
        http_scheme="http",
        ready=True,
        sb_version="4.60.3",
        browser_label="Chrome/134.0",
        headless_mode="virtual",
        locale="pt-BR",
        active_connections=1,
        token_required=True,
        uptime_sec=42,
    )
    assert "SeleniumBase Playwright Server" in html_out
    assert "connect_over_cdp" in html_out
    assert "tok-123" not in html_out


def test_seleniumbase_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "seleniumbase" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "seleniumbase logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h and w >= 512
