import re
from PIL import Image


def test_firezone_config_fields_and_metadata(get_app_config):
    config = get_app_config("firezone")
    assert config["id"] == "firezone"
    assert config["name"] == "Firezone"
    assert config["port"] == 52625
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is False
    assert config["version"] == "1.6.7"
    assert config["version"] != "latest"
    assert re.match(r"^\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/firezone/firezone"
    assert config["website"] == "https://www.firezone.dev"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "FIREZONE_TOKEN",
        "FIREZONE_API_URL",
        "FIREZONE_ID",
        "FIREZONE_LOG_FORMAT",
        "RUST_LOG",
        "FIREZONE_NO_TELEMETRY",
        "CONTAINER_NAME",
    }

    assert fields["FIREZONE_TOKEN"]["type"] == "password"
    assert fields["FIREZONE_TOKEN"]["required"] is True
    assert "default" not in fields["FIREZONE_TOKEN"]

    api_url = fields["FIREZONE_API_URL"]
    assert api_url["required"] is False
    assert api_url["default"] == "wss://api.firezone.dev"
    assert "options" not in api_url
    api_re = re.compile(api_url["regex"])
    assert api_re.match("wss://api.firezone.dev")
    assert api_re.match("wss://eu.api.firezone.dev")
    assert api_re.match("ws://portal.local:8081")
    assert not api_re.match("https://api.firezone.dev")
    assert not api_re.match("wss://bad url")

    assert fields["FIREZONE_ID"]["required"] is False
    assert "default" not in fields["FIREZONE_ID"]

    log_fmt = fields["FIREZONE_LOG_FORMAT"]
    assert log_fmt["default"] == "human"
    assert log_fmt["required"] is False
    assert [opt["value"] for opt in log_fmt["options"]] == ["human", "json"]

    assert fields["RUST_LOG"]["default"] == "info"
    assert fields["RUST_LOG"]["required"] is False

    assert fields["FIREZONE_NO_TELEMETRY"]["type"] == "boolean"
    assert fields["FIREZONE_NO_TELEMETRY"]["default"] is False
    assert fields["FIREZONE_NO_TELEMETRY"]["required"] is False

    assert fields["CONTAINER_NAME"]["default"] == "firezone"
    assert fields["CONTAINER_NAME"]["placeholder"] == "firezone"
    assert fields["CONTAINER_NAME"]["required"] is False


def test_firezone_compose_official_gateway_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("firezone")
    compose = get_app_compose("firezone")
    services = compose["services"]

    assert list(services.keys()) == ["firezone"]
    fz = services["firezone"]
    assert fz.get("image") == f"ghcr.io/firezone/gateway:{config['version']}"
    assert fz.get("container_name") == "${CONTAINER_NAME:-firezone}"
    assert fz.get("restart") == "unless-stopped"
    assert fz.get("security_opt") == ["no-new-privileges:true"]
    assert fz.get("cap_add") == ["NET_ADMIN"]
    assert fz.get("devices") == ["/dev/net/tun:/dev/net/tun"]
    assert "privileged" not in fz
    assert "network_mode" not in fz
    assert "depends_on" not in fz

    assert fz.get("sysctls") == [
        "net.ipv4.ip_forward=1",
        "net.ipv4.conf.all.src_valid_mark=1",
        "net.ipv6.conf.all.disable_ipv6=0",
        "net.ipv6.conf.all.forwarding=1",
        "net.ipv6.conf.default.forwarding=1",
    ]

    assert [str(p) for p in fz.get("ports", [])] == ["${APP_PORT}:52625/udp"]
    assert fz.get("x-runtipi") == {"is_main": True, "internal_port": 52625}

    volumes = [str(v) for v in fz.get("volumes", [])]
    assert volumes == ["${APP_DATA_DIR}/data:/var/lib/firezone"]

    env = [str(e) for e in fz.get("environment", [])]
    assert env == [
        "TZ=${TZ}",
        "FIREZONE_TOKEN=${FIREZONE_TOKEN}",
        "FIREZONE_API_URL=${FIREZONE_API_URL:-wss://api.firezone.dev}",
        "FIREZONE_ID=${FIREZONE_ID:-}",
        "FIREZONE_LISTEN_PORT=52625",
        "HEALTH_CHECK_ADDR=127.0.0.1:8080",
        "FIREZONE_LOG_FORMAT=${FIREZONE_LOG_FORMAT:-human}",
        "RUST_LOG=${RUST_LOG:-info}",
        "FIREZONE_NO_TELEMETRY=${FIREZONE_NO_TELEMETRY:-false}",
    ]

    hc = fz.get("healthcheck", {})
    assert hc.get("test") == [
        "CMD-SHELL",
        "ip link | grep -q tun-firezone && curl -fsS http://127.0.0.1:8080/healthz >/dev/null",
    ]

    assert fz.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "firezone").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-firezone.yml").exists()


def test_firezone_description_documents_architecture_and_vars(apps_dir, get_app_config):
    config = get_app_config("firezone")
    desc_text = (apps_dir / "firezone" / "metadata" / "description.md").read_text(encoding="utf-8")

    assert f"ghcr.io/firezone/gateway:{config['version']}" in desc_text
    assert "wss://eu.api.firezone.dev" in desc_text
    assert "/var/lib/firezone" in desc_text
    assert "tun-firezone" in desc_text
    assert "exposable: false" in desc_text
    assert "ipv6.disable=1" in desc_text
    for field in config["form_fields"]:
        assert f"`{field['env_variable']}`" in desc_text


def test_firezone_logo_is_square_official_orange_jpg(apps_dir):
    logo_path = apps_dir / "firezone" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "firezone logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
        # Verify official Firezone orange (#FF7300) mark pixels exist
        orange_pixels = sum(
            1
            for px in img.getdata()
            if px[0] >= 230 and 95 <= px[1] <= 135 and px[2] <= 30
        )
        assert orange_pixels > 15000, f"Expected official Firezone orange mark pixels, got {orange_pixels}"
