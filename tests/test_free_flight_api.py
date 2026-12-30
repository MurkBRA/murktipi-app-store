import py_compile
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
    assert config["version"] == "1.0.1"
    assert config["version"] != "latest"
    assert re.match(r"^\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 2
    assert set(config["categories"]) == {"utilities", "network", "automation", "ai"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/Ethos6/free-flight-api"
    assert config["website"] == "https://github.com/Ethos6/free-flight-api"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "FREEFLIGHT_QUERY_MODE",
        "FREEFLIGHT_PROVIDERS",
        "FLYITALYADSB_API_KEY",
        "AVIOADSB_API_KEY",
        "AIRPLANES_LIVE_API_KEY",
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

    assert fields["FREEFLIGHT_QUERY_MODE"]["default"] == "round_robin"
    assert [opt["value"] for opt in fields["FREEFLIGHT_QUERY_MODE"]["options"]] == [
        "round_robin",
        "merge",
        "fast",
    ]
    assert fields["FREEFLIGHT_PROVIDERS"]["default"] == "adsb.fi,flyitalyadsb,adsb.lol,avioadsb,airplanes.live"
    for key_var in (
        "FLYITALYADSB_API_KEY",
        "AVIOADSB_API_KEY",
        "AIRPLANES_LIVE_API_KEY",
        "FREEFLIGHT_OPENSKY_CLIENT_SECRET",
        "FREEFLIGHT_API_KEYS",
    ):
        assert fields[key_var]["type"] == "password"
        assert fields[key_var]["required"] is False

    assert fields["FREEFLIGHT_OPENSKY"]["default"] == "true"
    assert [opt["value"] for opt in fields["FREEFLIGHT_OPENSKY"]["options"]] == ["true", "false"]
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


def test_free_flight_api_compose_extended_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("free-flight-api")
    compose = get_app_compose("free-flight-api")
    services = compose["services"]

    assert list(services.keys()) == ["free-flight-api"]
    svc = services["free-flight-api"]
    assert svc.get("image") == f"ghcr.io/murkbra/free-flight-api:{config['version']}"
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
        "FREEFLIGHT_QUERY_MODE=${FREEFLIGHT_QUERY_MODE:-round_robin}",
        "FREEFLIGHT_PROVIDERS=${FREEFLIGHT_PROVIDERS:-adsb.fi,flyitalyadsb,adsb.lol,avioadsb,airplanes.live}",
        "FLYITALYADSB_API_KEY=${FLYITALYADSB_API_KEY:-}",
        "AVIOADSB_API_KEY=${AVIOADSB_API_KEY:-}",
        "AIRPLANES_LIVE_API_KEY=${AIRPLANES_LIVE_API_KEY:-}",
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

    pkg_dir = repo_root / "packages" / "free-flight-api"
    wf_file = repo_root / ".github" / "workflows" / "docker-free-flight-api.yml"
    assert pkg_dir.exists()
    assert wf_file.exists()
    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert "ghcr.io/ethos6/free-flight-api:1.0.0@sha256:" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert "exec uvicorn" in df_text
    assert "USER app" in df_text

    # Verify all patched Python modules compile cleanly
    for py_name in ("config.py", "core.py", "providers_init.py", "providers_readsb.py"):
        py_compile.compile(str(pkg_dir / py_name), doraise=True)

    readsb_text = (pkg_dir / "providers_readsb.py").read_text(encoding="utf-8")
    assert "class FlyItalyAdsb" in readsb_text
    assert "1.852" in readsb_text
    assert '"X-Api-Key"' in readsb_text
    assert "class AvioAdsb" in readsb_text
    assert "anon_daily_cap = 90" in readsb_text
    assert "fallback_only = not self.authenticated" in readsb_text
    assert "fia_" not in readsb_text


def test_free_flight_api_description_documents_usage_and_vars(apps_dir, get_app_config):
    config = get_app_config("free-flight-api")
    desc_text = (apps_dir / "free-flight-api" / "metadata" / "description.md").read_text(encoding="utf-8")

    assert f"ghcr.io/murkbra/free-flight-api:{config['version']}" in desc_text
    assert "/v2/point/{lat}/{lon}/{nm}" in desc_text
    assert "/health" in desc_text
    assert "RadarMASH" in desc_text
    assert "FlyItalyADSB" in desc_text
    assert "AvioADSB" in desc_text
    assert "round_robin" in desc_text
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
        navy_pixels = sum(
            1
            for px in img.getdata()
            if px[0] <= 30 and 15 <= px[1] <= 55 and 35 <= px[2] <= 80
        )
        assert navy_pixels > 50000, f"Expected official FreeFlight navy mark pixels, got {navy_pixels}"
