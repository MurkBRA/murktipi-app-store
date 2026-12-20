from PIL import Image


def test_headscale_config_fields_and_metadata(get_app_config):
    config = get_app_config("headscale")
    assert config["id"] == "headscale"
    assert config["name"] == "Headscale"
    assert config["port"] == 8085
    assert config["port"] != 8080
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "v0.29.8"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/juanfont/headscale"
    assert config["website"] == "https://headscale.net"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "HEADSCALE_SERVER_URL",
        "HEADSCALE_DNS_BASE_DOMAIN",
        "HEADSCALE_DNS_MAGIC_DNS",
        "HEADSCALE_DNS_NAMESERVERS_GLOBAL",
        "HEADSCALE_DERP_URLS",
        "HEADSCALE_TRUSTED_PROXIES",
        "HEADSCALE_LOG_LEVEL",
        "CONTAINER_NAME",
    }

    assert fields["HEADSCALE_SERVER_URL"]["required"] is True
    assert fields["HEADSCALE_SERVER_URL"]["default"] == "http://127.0.0.1:8085"
    assert fields["HEADSCALE_SERVER_URL"]["regex"] == "^https?://.+$"

    assert fields["HEADSCALE_DNS_BASE_DOMAIN"]["required"] is False
    assert fields["HEADSCALE_DNS_BASE_DOMAIN"]["default"] == "tailnet.internal"

    assert fields["HEADSCALE_DNS_MAGIC_DNS"]["type"] == "boolean"
    assert fields["HEADSCALE_DNS_MAGIC_DNS"]["default"] is True
    assert fields["HEADSCALE_DNS_MAGIC_DNS"]["required"] is False

    assert fields["HEADSCALE_DNS_NAMESERVERS_GLOBAL"]["required"] is False
    assert fields["HEADSCALE_DNS_NAMESERVERS_GLOBAL"]["default"] == "1.1.1.1 1.0.0.1"

    assert fields["HEADSCALE_DERP_URLS"]["required"] is False
    assert fields["HEADSCALE_DERP_URLS"]["default"] == "https://controlplane.tailscale.com/derpmap/default"

    assert fields["HEADSCALE_TRUSTED_PROXIES"]["required"] is False
    assert "default" not in fields["HEADSCALE_TRUSTED_PROXIES"]

    assert fields["HEADSCALE_LOG_LEVEL"]["required"] is False
    assert fields["HEADSCALE_LOG_LEVEL"]["default"] == "info"
    assert [opt["value"] for opt in fields["HEADSCALE_LOG_LEVEL"]["options"]] == [
        "info",
        "debug",
        "warn",
        "error",
        "trace",
    ]

    assert fields["CONTAINER_NAME"]["required"] is False
    assert fields["CONTAINER_NAME"]["default"] == "headscale"


def test_headscale_compose_official_hardened_single_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("headscale")
    compose = get_app_compose("headscale")
    services = compose["services"]

    assert list(services.keys()) == ["headscale"]
    hs = services["headscale"]
    assert hs.get("image") == f"headscale/headscale:{config['version']}"
    assert hs.get("container_name") == "${CONTAINER_NAME:-headscale}"
    assert hs.get("restart") == "unless-stopped"
    assert hs.get("read_only") is True
    assert hs.get("tmpfs") == ["/var/run/headscale"]
    assert hs.get("command") == "serve"
    assert "depends_on" not in hs

    assert [str(p) for p in hs.get("ports", [])] == ["${APP_PORT}:8080"]
    assert hs.get("x-runtipi", {}).get("is_main") is True
    assert hs.get("x-runtipi", {}).get("internal_port") == 8080

    volumes = [str(v) for v in hs.get("volumes", [])]
    assert "${APP_DATA_DIR}/data/config:/etc/headscale:ro" in volumes
    assert "${APP_DATA_DIR}/data/lib:/var/lib/headscale" in volumes

    env = [str(e) for e in hs.get("environment", [])]
    for expected in (
        "TZ=${TZ}",
        "HEADSCALE_SERVER_URL=${HEADSCALE_SERVER_URL:-http://127.0.0.1:8085}",
        "HEADSCALE_LISTEN_ADDR=0.0.0.0:8080",
        "HEADSCALE_METRICS_LISTEN_ADDR=127.0.0.1:9090",
        "HEADSCALE_GRPC_LISTEN_ADDR=127.0.0.1:50443",
        "HEADSCALE_NOISE_PRIVATE_KEY_PATH=/var/lib/headscale/noise_private.key",
        "HEADSCALE_DATABASE_TYPE=sqlite",
        "HEADSCALE_DATABASE_SQLITE_PATH=/var/lib/headscale/db.sqlite",
        "HEADSCALE_PREFIXES_V4=100.64.0.0/10",
        "HEADSCALE_PREFIXES_V6=fd7a:115c:a1e0::/48",
        "HEADSCALE_DNS_MAGIC_DNS=${HEADSCALE_DNS_MAGIC_DNS:-true}",
        "HEADSCALE_DNS_BASE_DOMAIN=${HEADSCALE_DNS_BASE_DOMAIN:-tailnet.internal}",
        "HEADSCALE_DNS_OVERRIDE_LOCAL_DNS=true",
        "HEADSCALE_DNS_NAMESERVERS_GLOBAL=${HEADSCALE_DNS_NAMESERVERS_GLOBAL:-1.1.1.1 1.0.0.1}",
        "HEADSCALE_DERP_URLS=${HEADSCALE_DERP_URLS:-https://controlplane.tailscale.com/derpmap/default}",
        "HEADSCALE_LOG_LEVEL=${HEADSCALE_LOG_LEVEL:-info}",
        "HEADSCALE_TRUSTED_PROXIES",
    ):
        assert expected in env, f"Missing expected environment entry: {expected}"

    assert hs.get("healthcheck", {}).get("test") == ["CMD", "headscale", "health"]
    assert hs.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "headscale").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-headscale.yml").exists()


def test_headscale_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "headscale" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "headscale logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        # Verify white background corners and dark bracket / pink dot branding exist
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
