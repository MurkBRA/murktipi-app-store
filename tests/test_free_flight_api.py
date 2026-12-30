import re
from PIL import Image


def test_free_flight_api_config_fields_and_metadata(get_app_config):
    config = get_app_config("free-flight-api")
    assert config["id"] == "free-flight-api"
    assert config["name"] == "FreeFlight API"
    assert config["port"] == 8095
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "1.0.0"
    assert config["version"] != "latest"
    assert re.match(r"^\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"utilities", "network", "automation", "ai"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/Ethos6/free-flight-api"
    assert config["website"] == "https://github.com/Ethos6/free-flight-api"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "FREEFLIGHT_PROVIDERS",
        "FREEFLIGHT_OPENSKY",
        "FREEFLIGHT_OPENSKY_CLIENT_ID",
        "FREEFLIGHT_OPENSKY_CLIENT_SECRET",
        "FREEFLIGHT_CACHE_TTL",
        "FREEFLIGHT_WORLD_TTL",
        "FREEFLIGHT_TIMEOUT",
        "FREEFLIGHT_PHOTOS",
        "FREEFLIGHT_API_KEYS",
        "FREEFLIGHT_RATE_LIMIT",
        "FREEFLIGHT_CORS_ORIGINS",
        "CONTAINER_NAME",
    }

    assert fields["FREEFLIGHT_PROVIDERS"]["default"] == "adsb.lol,airplanes.live,adsb.fi"
    assert fields["FREEFLIGHT_OPENSKY"]["default"] == "true"
    assert [opt["value"] for opt in fields["FREEFLIGHT_OPENSKY"]["options"]] == ["true", "false"]
    assert fields["FREEFLIGHT_OPENSKY_CLIENT_SECRET"]["type"] == "password"
    assert fields["FREEFLIGHT_API_KEYS"]["type"] == "password"
    assert fields["FREEFLIGHT_CACHE_TTL"]["type"] == "number"
    assert fields["FREEFLIGHT_CACHE_TTL"]["default"] == 5
    assert fields["FREEFLIGHT_TIMEOUT"]["type"] == "number"
    assert fields["FREEFLIGHT_TIMEOUT"]["default"] == 6
    assert fields["FREEFLIGHT_PHOTOS"]["default"] == "true"
    assert [opt["value"] for opt in fields["FREEFLIGHT_PHOTOS"]["options"]] == ["true", "false"]
    assert fields["FREEFLIGHT_RATE_LIMIT"]["type"] == "number"
    assert fields["FREEFLIGHT_RATE_LIMIT"]["default"] == 0
    assert fields["FREEFLIGHT_CORS_ORIGINS"]["default"] == "*"
    assert fields["CONTAINER_NAME"]["default"] == "free-flight-api"
    assert fields["CONTAINER_NAME"]["required"] is False


def test_free_flight_api_compose_official_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("free-flight-api")
    compose = get_app_compose("free-flight-api")
    services = compose["services"]

    assert list(services.keys()) == ["free-flight-api"]
    svc = services["free-flight-api"]
    assert svc.get("image") == f"ghcr.io/ethos6/free-flight-api:{config['version']}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-free-flight-api}"
    assert svc.get("restart") == "unless-stopped"
    assert svc.get("security_opt") == ["no-new-privileges:true"]
    assert "privileged" not in svc
    assert "network_mode" not in svc
    assert "depends_on" not in svc

    assert [str(p) for p in svc.get("ports", [])] == ["${APP_PORT}:8000"]
    assert svc.get("x-runtipi") == {"is_main": True, "internal_port": 8000}

    env = [str(e) for e in svc.get("environment", [])]
    assert env == [
        "TZ=${TZ}",
        "PORT=8000",
        "FREEFLIGHT_PROVIDERS=${FREEFLIGHT_PROVIDERS:-adsb.lol,airplanes.live,adsb.fi}",
        "FREEFLIGHT_OPENSKY=${FREEFLIGHT_OPENSKY:-true}",
        "FREEFLIGHT_OPENSKY_CLIENT_ID=${FREEFLIGHT_OPENSKY_CLIENT_ID:-}",
        "FREEFLIGHT_OPENSKY_CLIENT_SECRET=${FREEFLIGHT_OPENSKY_CLIENT_SECRET:-}",
        "FREEFLIGHT_CACHE_TTL=${FREEFLIGHT_CACHE_TTL:-5}",
        "FREEFLIGHT_WORLD_TTL=${FREEFLIGHT_WORLD_TTL:-}",
        "FREEFLIGHT_TIMEOUT=${FREEFLIGHT_TIMEOUT:-6}",
        "FREEFLIGHT_PHOTOS=${FREEFLIGHT_PHOTOS:-true}",
        "FREEFLIGHT_API_KEYS=${FREEFLIGHT_API_KEYS:-}",
        "FREEFLIGHT_RATE_LIMIT=${FREEFLIGHT_RATE_LIMIT:-0}",
        "FREEFLIGHT_CORS_ORIGINS=${FREEFLIGHT_CORS_ORIGINS:-*}",
    ]

    hc = svc.get("healthcheck", {})
    assert "/health" in " ".join(hc.get("test", []))
    assert hc.get("interval") == "30s"
    assert hc.get("timeout") == "5s"
    assert hc.get("retries") == 3
    assert hc.get("start_period") == "10s"

    assert svc.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "free-flight-api").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-free-flight-api.yml").exists()


def test_free_flight_api_description_documents_usage_and_vars(apps_dir, get_app_config):
    config = get_app_config("free-flight-api")
    desc_text = (apps_dir / "free-flight-api" / "metadata" / "description.md").read_text(encoding="utf-8")

    assert f"ghcr.io/ethos6/free-flight-api:{config['version']}" in desc_text
    assert "/v2/point/{lat}/{lon}/{nm}" in desc_text
    assert "/health" in desc_text
    assert "RadarMASH" in desc_text
    for field in config["form_fields"]:
        assert f"`{field['env_variable']}`" in desc_text


def test_free_flight_api_logo_is_square_official_navy_jpg(apps_dir):
    logo_path = apps_dir / "free-flight-api" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "free-flight-api logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
        # Verify official FreeFlight dark navy (#0c2037) mark background pixels exist
        navy_pixels = sum(
            1
            for px in img.getdata()
            if px[0] <= 30 and 15 <= px[1] <= 55 and 35 <= px[2] <= 80
        )
        assert navy_pixels > 50000, f"Expected official FreeFlight navy mark pixels, got {navy_pixels}"
