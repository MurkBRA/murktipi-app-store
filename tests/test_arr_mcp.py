import re
from PIL import Image


def test_arr_mcp_config_fields_and_metadata(get_app_config):
    config = get_app_config("arr-mcp")
    assert config["id"] == "arr-mcp"
    assert config["name"] == "arr-mcp"
    assert config["port"] == 6060
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "2.11.2"
    assert config["version"] != "latest"
    assert re.match(r"^\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"media", "ai", "automation", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/bardesss/arr-mcp"
    assert config["website"] == "https://github.com/bardesss/arr-mcp"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "LOG_LEVEL",
        "PUID",
        "PGID",
        "CONTAINER_NAME",
    }

    log_level = fields["LOG_LEVEL"]
    assert log_level["type"] == "text"
    assert log_level["default"] == "info"
    assert log_level["required"] is False
    assert [opt["value"] for opt in log_level["options"]] == [
        "info",
        "debug",
        "warn",
        "error",
        "trace",
        "fatal",
        "silent",
    ]

    for uid_var in ("PUID", "PGID"):
        assert fields[uid_var]["type"] == "number"
        assert fields[uid_var]["default"] == 1000
        assert fields[uid_var]["placeholder"] == "1000"
        assert fields[uid_var]["required"] is False

    assert fields["CONTAINER_NAME"]["default"] == "arr-mcp"
    assert fields["CONTAINER_NAME"]["placeholder"] == "arr-mcp"
    assert fields["CONTAINER_NAME"]["required"] is False


def test_arr_mcp_compose_official_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("arr-mcp")
    compose = get_app_compose("arr-mcp")
    services = compose["services"]

    assert list(services.keys()) == ["arr-mcp"]
    svc = services["arr-mcp"]
    assert svc.get("image") == f"ghcr.io/bardesss/arr-mcp:{config['version']}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-arr-mcp}"
    assert svc.get("restart") == "unless-stopped"
    assert svc.get("security_opt") == ["no-new-privileges:true"]
    assert "privileged" not in svc
    assert "network_mode" not in svc
    assert "depends_on" not in svc

    assert [str(p) for p in svc.get("ports", [])] == ["${APP_PORT}:6060"]
    assert svc.get("x-runtipi") == {"is_main": True, "internal_port": 6060}

    volumes = [str(v) for v in svc.get("volumes", [])]
    assert volumes == ["${APP_DATA_DIR}/data:/config"]

    env = [str(e) for e in svc.get("environment", [])]
    assert env == [
        "TZ=${TZ}",
        "ARR_MCP_CONFIG_DIR=/config",
        "ARR_MCP_PORT=6060",
        "PUID=${PUID:-1000}",
        "PGID=${PGID:-1000}",
        "LOG_LEVEL=${LOG_LEVEL:-info}",
    ]

    hc = svc.get("healthcheck", {})
    assert hc.get("test") == [
        "CMD-SHELL",
        "wget -qO- http://127.0.0.1:6060/healthz >/dev/null || exit 1",
    ]
    assert hc.get("interval") == "30s"
    assert hc.get("timeout") == "5s"
    assert hc.get("retries") == 3
    assert hc.get("start_period") == "10s"

    assert svc.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "arr-mcp").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-arr-mcp.yml").exists()


def test_arr_mcp_description_documents_usage_and_vars(apps_dir, get_app_config):
    config = get_app_config("arr-mcp")
    desc_text = (apps_dir / "arr-mcp" / "metadata" / "description.md").read_text(encoding="utf-8")

    assert f"ghcr.io/bardesss/arr-mcp:{config['version']}" in desc_text
    assert "/mcp" in desc_text
    assert "/healthz" in desc_text
    assert "/config" in desc_text
    assert "allowed_hosts" in desc_text
    assert "Claim the instance before exposing it" in desc_text
    for field in config["form_fields"]:
        assert f"`{field['env_variable']}`" in desc_text


def test_arr_mcp_logo_is_square_official_blue_jpg(apps_dir):
    logo_path = apps_dir / "arr-mcp" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "arr-mcp logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
        # Verify official arr-mcp blue (#4c8dff) mark pixels exist
        blue_pixels = sum(
            1
            for px in img.getdata()
            if 55 <= px[0] <= 105 and 115 <= px[1] <= 165 and px[2] >= 225
        )
        assert blue_pixels > 20000, f"Expected official arr-mcp blue mark pixels, got {blue_pixels}"
