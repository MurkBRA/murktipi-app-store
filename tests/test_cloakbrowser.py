from PIL import Image


def test_cloakbrowser_config_fields_and_secrets(get_app_config):
    config = get_app_config("cloakbrowser")
    assert config["id"] == "cloakbrowser"
    assert config["name"] == "CloakBrowser"
    assert config["port"] == 9227
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "0.8.1"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"development", "automation", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert "TZ" not in fields
    assert set(fields.keys()) == {
        "CONTAINER_NAME",
        "CLOAKBROWSER_LICENSE_KEY",
        "CLOAKBROWSER_RELEASE_CHANNEL",
        "CLOAKSERVE_IDLE_TIMEOUT",
        "SHM_SIZE",
    }

    assert fields["CONTAINER_NAME"]["required"] is False
    assert fields["CONTAINER_NAME"]["default"] == "cloakbrowser"

    assert fields["CLOAKBROWSER_LICENSE_KEY"]["type"] == "password"
    assert fields["CLOAKBROWSER_LICENSE_KEY"]["required"] is True
    assert "default" not in fields["CLOAKBROWSER_LICENSE_KEY"]

    channel = fields["CLOAKBROWSER_RELEASE_CHANNEL"]
    assert channel["required"] is True
    assert channel["default"] == "stable"
    assert [o["value"] for o in channel["options"]] == ["stable", "preview"]

    assert fields["CLOAKSERVE_IDLE_TIMEOUT"]["required"] is False
    assert "default" not in fields["CLOAKSERVE_IDLE_TIMEOUT"]
    assert fields["CLOAKSERVE_IDLE_TIMEOUT"]["type"] == "number"

    assert fields["SHM_SIZE"]["required"] is False
    assert fields["SHM_SIZE"]["label"] == "shm_size"
    assert "default" not in fields["SHM_SIZE"]


def test_cloakbrowser_compose_official_single_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("cloakbrowser")
    compose = get_app_compose("cloakbrowser")
    services = compose["services"]

    assert list(services.keys()) == ["cloakbrowser"]
    svc = services["cloakbrowser"]
    assert svc.get("image") == f"cloakhq/cloakbrowser:{config['version']}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-cloakbrowser}"
    assert svc.get("restart") == "unless-stopped"
    assert svc.get("mem_limit") == "2g"
    assert svc.get("memswap_limit") == "2g"
    assert svc.get("shm_size") == "${SHM_SIZE:-2g}"

    assert svc.get("command") == [
        "cloakserve",
        "--fingerprint-allow-3p-cookies",
        "--data-dir=/profiles",
        "--keep-profiles",
    ]
    assert [str(p) for p in svc.get("ports", [])] == ["${APP_PORT}:9222"]
    assert svc.get("x-runtipi", {}).get("is_main") is True
    assert svc.get("x-runtipi", {}).get("internal_port") == 9222
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    volumes = [str(v) for v in svc.get("volumes", [])]
    assert "${APP_DATA_DIR}/data/profiles:/profiles" in volumes
    assert "${APP_DATA_DIR}/data/cache:/root/.cloakbrowser" in volumes

    env = [str(e) for e in svc.get("environment", [])]
    assert "TZ=${TZ}" in env
    assert "CLOAKBROWSER_LICENSE_KEY=${CLOAKBROWSER_LICENSE_KEY}" in env
    assert "CLOAKBROWSER_RELEASE_CHANNEL=${CLOAKBROWSER_RELEASE_CHANNEL:-stable}" in env
    assert "CLOAKSERVE_IDLE_TIMEOUT=${CLOAKSERVE_IDLE_TIMEOUT:-300}" in env

    # Healthcheck must hit GET / rather than /json/version so it does not wake idle Chrome processes.
    hc = svc.get("healthcheck", {})
    assert hc.get("test") == ["CMD", "curl", "-f", "http://127.0.0.1:9222/"]

    assert not (repo_root / "packages" / "cloakbrowser").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-cloakbrowser.yml").exists()


def test_cloakbrowser_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "cloakbrowser" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "cloakbrowser logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h and w == 512
