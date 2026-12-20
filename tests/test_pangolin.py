import re
import yaml
from PIL import Image


def _extract_heredoc(script: str, target_path: str) -> str:
    pattern = rf"cat <<EOF > {re.escape(target_path)}\n(.*?)\nEOF"
    match = re.search(pattern, script, re.DOTALL)
    assert match, f"Missing heredoc generating {target_path}"
    return match.group(1)


def _simulate_posix_heredoc(template: str, env: dict[str, str]) -> str:
    rendered = template.replace("\\`", "`")
    for key, value in env.items():
        rendered = rendered.replace(f"${key}", value)
    return rendered


def test_pangolin_config_fields_and_metadata(get_app_config):
    config = get_app_config("pangolin")
    assert config["id"] == "pangolin"
    assert config["name"] == "Pangolin"
    assert config["port"] == 8086
    assert config["port"] not in (80, 443, 3000, 8080, 8085)
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "1.28.3"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/fosrl/pangolin"
    assert config["website"] == "https://pangolin.net"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "SERVER_SECRET",
        "PANGOLIN_DASHBOARD_URL",
        "PANGOLIN_BASE_DOMAIN",
        "PANGOLIN_LOG_LEVEL",
        "PANGOLIN_DISABLE_SIGNUP_WITHOUT_INVITE",
        "PANGOLIN_ALLOW_RAW_RESOURCES",
        "CONTAINER_NAME",
        "TRAEFIK_CONTAINER_NAME",
    }

    assert fields["SERVER_SECRET"]["type"] == "random"
    assert fields["SERVER_SECRET"]["min"] >= 32
    assert fields["SERVER_SECRET"]["required"] is True

    assert fields["PANGOLIN_DASHBOARD_URL"]["required"] is True
    assert fields["PANGOLIN_DASHBOARD_URL"]["default"] == "http://127.0.0.1:8086"

    assert fields["PANGOLIN_BASE_DOMAIN"]["required"] is False
    assert fields["PANGOLIN_BASE_DOMAIN"]["default"] == "pangolin.internal"

    assert fields["PANGOLIN_LOG_LEVEL"]["default"] == "info"
    assert [opt["value"] for opt in fields["PANGOLIN_LOG_LEVEL"]["options"]] == [
        "info",
        "debug",
        "warn",
        "error",
    ]

    assert fields["PANGOLIN_DISABLE_SIGNUP_WITHOUT_INVITE"]["type"] == "boolean"
    assert fields["PANGOLIN_DISABLE_SIGNUP_WITHOUT_INVITE"]["default"] is True

    assert fields["PANGOLIN_ALLOW_RAW_RESOURCES"]["type"] == "boolean"
    assert fields["PANGOLIN_ALLOW_RAW_RESOURCES"]["default"] is True

    assert fields["CONTAINER_NAME"]["required"] is False
    assert fields["CONTAINER_NAME"]["default"] == "pangolin"
    assert fields["TRAEFIK_CONTAINER_NAME"]["required"] is False
    assert fields["TRAEFIK_CONTAINER_NAME"]["default"] == "pangolin-traefik"


def test_pangolin_compose_structure_and_generated_yaml(repo_root, get_app_config, get_app_compose):
    config = get_app_config("pangolin")
    compose = get_app_compose("pangolin")
    services = compose["services"]

    assert set(services.keys()) == {"pangolin", "traefik"}

    pg = services["pangolin"]
    assert pg["image"] == f"fosrl/pangolin:{config['version']}"
    assert pg["container_name"] == "${CONTAINER_NAME:-pangolin}"
    assert "network_mode" not in pg
    assert pg["networks"] == ["tipi_main_network"]
    assert "${APP_DATA_DIR}/data/config:/app/config" in [str(v) for v in pg["volumes"]]
    assert pg["healthcheck"]["test"] == ["CMD", "curl", "-f", "http://localhost:3001/api/v1/"]
    assert "ports" not in pg

    pg_env = [str(e) for e in pg["environment"]]
    for expected in (
        "TZ=${TZ}",
        "SERVER_SECRET=${SERVER_SECRET}",
        "PANGOLIN_INTERNAL_HOSTNAME=${CONTAINER_NAME:-pangolin}",
        "PANGOLIN_DASHBOARD_URL",
        "PANGOLIN_BASE_DOMAIN=${PANGOLIN_BASE_DOMAIN:-pangolin.internal}",
        "PANGOLIN_LOG_LEVEL=${PANGOLIN_LOG_LEVEL:-info}",
        "PANGOLIN_DISABLE_SIGNUP_WITHOUT_INVITE=${PANGOLIN_DISABLE_SIGNUP_WITHOUT_INVITE:-true}",
        "PANGOLIN_ALLOW_RAW_RESOURCES=${PANGOLIN_ALLOW_RAW_RESOURCES:-true}",
    ):
        assert expected in pg_env

    tr = services["traefik"]
    assert tr["image"] == "traefik:v3.7.23"
    assert tr["container_name"] == "${TRAEFIK_CONTAINER_NAME:-pangolin-traefik}"
    assert "network_mode" not in tr
    assert tr["depends_on"] == {"pangolin": {"condition": "service_healthy"}}
    assert [str(p) for p in tr["ports"]] == ["${APP_PORT}:80"]
    assert "${APP_DATA_DIR}/data/traefik:/etc/traefik" in [str(v) for v in tr["volumes"]]
    assert tr["x-runtipi"]["is_main"] is True
    assert tr["x-runtipi"]["internal_port"] == 80
    assert tr["healthcheck"]["test"] == ["CMD", "wget", "-q", "--spider", "http://127.0.0.1:80/ping"]
    assert tr["networks"] == ["tipi_main_network"]
    assert "PANGOLIN_INTERNAL_HOSTNAME=${CONTAINER_NAME:-pangolin}" in [str(e) for e in tr["environment"]]

    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    # Parse generated YAML heredocs to verify valid syntax after POSIX shell expansion
    pg_script = pg["command"][2]
    assert 'DASH_URL="http://127.0.0.1:8086"' in pg_script
    pg_yaml_raw = _simulate_posix_heredoc(
        _extract_heredoc(pg_script, "/app/config/config.yml"),
        {
            "PANGOLIN_BASE_DOMAIN": "pangolin.internal",
            "DASH_URL": "http://127.0.0.1:8086",
            "PANGOLIN_LOG_LEVEL": "info",
            "PANGOLIN_INTERNAL_HOSTNAME": "my-pangolin",
            "PANGOLIN_DISABLE_SIGNUP_WITHOUT_INVITE": "true",
            "PANGOLIN_ALLOW_RAW_RESOURCES": "true",
        },
    )
    pg_cfg = yaml.safe_load(pg_yaml_raw)
    assert pg_cfg["app"]["dashboard_url"] == "http://127.0.0.1:8086"
    assert pg_cfg["domains"]["domain1"]["base_domain"] == "pangolin.internal"
    assert pg_cfg["server"]["internal_hostname"] == "my-pangolin"
    assert pg_cfg["flags"]["disable_basic_wireguard_sites"] is True
    assert pg_cfg["flags"]["disable_signup_without_invite"] is True
    assert pg_cfg["flags"]["allow_raw_resources"] is True

    tr_script = tr["entrypoint"][2]
    tr_static_raw = _simulate_posix_heredoc(
        _extract_heredoc(tr_script, "/etc/traefik/traefik_config.yml"),
        {"PANGOLIN_INTERNAL_HOSTNAME": "my-pangolin"},
    )
    tr_static = yaml.safe_load(tr_static_raw)
    assert tr_static["providers"]["http"]["endpoint"] == "http://my-pangolin:3001/api/v1/traefik-config"
    assert tr_static["experimental"]["plugins"]["badger"]["moduleName"] == "github.com/fosrl/badger"
    assert tr_static["experimental"]["plugins"]["badger"]["version"] == "v1.7.0"
    assert tr_static["entryPoints"]["web"]["address"] == ":80"
    assert tr_static["ping"]["entryPoint"] == "web"

    tr_dyn_raw = _simulate_posix_heredoc(
        _extract_heredoc(tr_script, "/etc/traefik/dynamic_config.yml"),
        {"PANGOLIN_INTERNAL_HOSTNAME": "my-pangolin"},
    )
    tr_dyn = yaml.safe_load(tr_dyn_raw)
    assert tr_dyn["http"]["routers"]["api-router"]["rule"] == "PathPrefix(`/api/v1`)"
    assert tr_dyn["http"]["routers"]["next-router"]["rule"] == "PathPrefix(`/`)"
    assert tr_dyn["http"]["services"]["api-service"]["loadBalancer"]["servers"][0]["url"] == "http://my-pangolin:3000"
    assert tr_dyn["http"]["services"]["next-service"]["loadBalancer"]["servers"][0]["url"] == "http://my-pangolin:3002"
    assert "redirect-to-https" not in tr_dyn_raw

    assert not (repo_root / "packages" / "pangolin").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-pangolin.yml").exists()


def test_pangolin_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "pangolin" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "pangolin logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        # Verify white background corner and orange emblem pixels
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
        er, eg, eb = img.getpixel((256, 120))
        assert er > 200 and 50 <= eg <= 140 and eb < 60
