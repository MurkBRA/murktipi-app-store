import json
import re
import tomllib
from PIL import Image


def _render_frps_toml(template: str, envs: dict[str, str]) -> str:
    def _replace_with(match: re.Match[str]) -> str:
        key, fallback = match.group(1), match.group(2)
        val = envs.get(key, "")
        if val:
            return json.dumps(val)
        return fallback

    def _replace_bool(match: re.Match[str]) -> str:
        key = match.group(1)
        return "true" if envs.get(key) == "true" else "false"

    rendered = re.sub(
        r'\{\{\s*with \.Envs\.([A-Z0-9_]+)\s*\}\}\{\{\s*printf "%q" \.\s*\}\}\{\{\s*else\s*\}\}(.*?)\{\{\s*end\s*\}\}',
        _replace_with,
        template,
    )
    rendered = re.sub(
        r'\{\{\s*if eq \.Envs\.([A-Z0-9_]+) "true"\s*\}\}true\{\{\s*else\s*\}\}false\{\{\s*end\s*\}\}',
        _replace_bool,
        rendered,
    )
    return rendered


def test_frp_config_fields_and_metadata(get_app_config):
    config = get_app_config("frp")
    assert config["id"] == "frp"
    assert config["name"] == "frp"
    assert config["port"] == 7500
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "v0.72.1"
    assert re.match(r"^v\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/fatedier/frp"
    assert config["website"] == "https://gofrp.org"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "FRP_AUTH_TOKEN",
        "FRP_DASHBOARD_USER",
        "FRP_DASHBOARD_PASSWORD",
        "FRP_BIND_PORT",
        "FRP_SUBDOMAIN_HOST",
        "FRP_TLS_FORCE",
        "FRP_LOG_LEVEL",
        "CONTAINER_NAME",
    }

    assert fields["FRP_AUTH_TOKEN"]["type"] == "random"
    assert fields["FRP_AUTH_TOKEN"]["min"] >= 32
    assert fields["FRP_AUTH_TOKEN"]["required"] is True

    assert fields["FRP_DASHBOARD_USER"]["default"] == "admin"
    assert fields["FRP_DASHBOARD_USER"]["required"] is False

    assert fields["FRP_DASHBOARD_PASSWORD"]["type"] == "random"
    assert fields["FRP_DASHBOARD_PASSWORD"]["min"] >= 32
    assert fields["FRP_DASHBOARD_PASSWORD"]["required"] is True

    assert fields["FRP_BIND_PORT"]["type"] == "number"
    assert fields["FRP_BIND_PORT"]["default"] == 7000
    assert fields["FRP_BIND_PORT"]["required"] is False

    assert fields["FRP_SUBDOMAIN_HOST"]["required"] is False
    assert "default" not in fields["FRP_SUBDOMAIN_HOST"]

    assert fields["FRP_TLS_FORCE"]["type"] == "boolean"
    assert fields["FRP_TLS_FORCE"]["default"] is False
    assert fields["FRP_TLS_FORCE"]["required"] is False

    assert fields["FRP_LOG_LEVEL"]["default"] == "info"
    assert [opt["value"] for opt in fields["FRP_LOG_LEVEL"]["options"]] == [
        "info",
        "debug",
        "warn",
        "error",
        "trace",
    ]

    assert fields["CONTAINER_NAME"]["required"] is False
    assert fields["CONTAINER_NAME"]["default"] == "frp"


def test_frp_compose_official_hardened_single_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("frp")
    compose = get_app_compose("frp")
    services = compose["services"]

    assert list(services.keys()) == ["frp"]
    svc = services["frp"]
    assert svc.get("image") == f"fatedier/frps:{config['version']}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-frp}"
    assert svc.get("restart") == "unless-stopped"
    assert svc.get("read_only") is True
    assert svc.get("tmpfs") == ["/tmp"]
    assert "depends_on" not in svc
    assert "network_mode" not in svc

    ports = [str(p) for p in svc.get("ports", [])]
    assert ports == ["${APP_PORT}:7500", "${FRP_BIND_PORT:-7000}:7000/tcp"]
    assert svc.get("x-runtipi") == {"is_main": True, "internal_port": 7500}

    volumes = [str(v) for v in svc.get("volumes", [])]
    assert volumes == ["${APP_DATA_DIR}/data/config:/etc/frp"]

    env = [str(e) for e in svc.get("environment", [])]
    for expected in (
        "TZ=${TZ}",
        "FRP_AUTH_TOKEN=${FRP_AUTH_TOKEN}",
        "FRP_DASHBOARD_USER=${FRP_DASHBOARD_USER:-admin}",
        "FRP_DASHBOARD_PASSWORD=${FRP_DASHBOARD_PASSWORD}",
        "FRP_SUBDOMAIN_HOST",
        "FRP_TLS_FORCE=${FRP_TLS_FORCE:-false}",
        "FRP_LOG_LEVEL=${FRP_LOG_LEVEL:-info}",
    ):
        assert expected in env, f"Missing expected environment entry: {expected}"

    assert svc.get("healthcheck", {}).get("test") == [
        "CMD",
        "wget",
        "-q",
        "-O",
        "/dev/null",
        "http://127.0.0.1:7501/healthz",
    ]
    assert svc.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "frp").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-frp.yml").exists()


def test_frp_generated_toml_template_parses_cleanly(get_app_compose):
    compose = get_app_compose("frp")
    script = compose["services"]["frp"]["entrypoint"][2]
    assert "if [ ! -f /etc/frp/frps.toml ]; then" in script
    assert "cat <<'EOF' > /etc/frp/frps.toml" in script
    assert "exec /usr/bin/frps -c /etc/frp/frps.toml" in script

    m = re.search(r"cat <<'EOF' > /etc/frp/frps\.toml\n(.*?)\nEOF", script, re.DOTALL)
    assert m, "Missing frps.toml heredoc in frp entrypoint"
    raw_template = m.group(1)
    assert "{{" in raw_template

    # Case 1: Defaults with optional FRP_SUBDOMAIN_HOST unset
    default_toml = tomllib.loads(
        _render_frps_toml(
            raw_template,
            {
                "FRP_AUTH_TOKEN": "tok_example_1234567890",
                "FRP_DASHBOARD_USER": "admin",
                "FRP_DASHBOARD_PASSWORD": "pwd_example_1234567890",
                "FRP_TLS_FORCE": "false",
                "FRP_LOG_LEVEL": "info",
            },
        )
    )
    assert default_toml["bindAddr"] == "0.0.0.0"
    assert default_toml["bindPort"] == 7000
    assert default_toml["auth"] == {"method": "token", "token": "tok_example_1234567890"}
    assert default_toml["subDomainHost"] == ""
    assert default_toml["transport"]["tls"]["force"] is False
    assert default_toml["webServer"] == {
        "addr": "0.0.0.0",
        "port": 7500,
        "user": "admin",
        "password": "pwd_example_1234567890",
    }
    assert default_toml["metricsServer"] == {"addr": "127.0.0.1", "port": 7501}
    assert default_toml["log"] == {"to": "console", "level": "info", "maxDays": 3}

    # Case 2: Special characters in secrets, custom subdomain host, TLS enabled
    special_toml = tomllib.loads(
        _render_frps_toml(
            raw_template,
            {
                "FRP_AUTH_TOKEN": 'tok"with\\chars',
                "FRP_DASHBOARD_USER": "ops-admin",
                "FRP_DASHBOARD_PASSWORD": 'p@ss"word\\!',
                "FRP_SUBDOMAIN_HOST": "frp.example.org",
                "FRP_TLS_FORCE": "true",
                "FRP_LOG_LEVEL": "debug",
            },
        )
    )
    assert special_toml["auth"]["token"] == 'tok"with\\chars'
    assert special_toml["webServer"]["password"] == 'p@ss"word\\!'
    assert special_toml["webServer"]["user"] == "ops-admin"
    assert special_toml["subDomainHost"] == "frp.example.org"
    assert special_toml["transport"]["tls"]["force"] is True
    assert special_toml["log"]["level"] == "debug"

    # Case 3: Completely empty env falls back cleanly without invalid TOML
    empty_toml = tomllib.loads(_render_frps_toml(raw_template, {}))
    assert empty_toml["auth"]["token"] == ""
    assert empty_toml["subDomainHost"] == ""
    assert empty_toml["transport"]["tls"]["force"] is False
    assert empty_toml["webServer"]["user"] == "admin"
    assert empty_toml["webServer"]["password"] == ""
    assert empty_toml["log"]["level"] == "info"


def test_frp_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "frp" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "frp logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        # Verify white background corners and blue circle branding
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
        cr, cg, cb = img.getpixel((80, 256))
        assert cb > 200 and cb > cr
