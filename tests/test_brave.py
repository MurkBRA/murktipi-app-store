from PIL import Image


def test_brave_config_fields_and_secrets(get_app_config):
    config = get_app_config("brave")
    assert config["id"] == "brave"
    assert config["name"] == "Brave"
    assert config["port"] == 3003
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "1.100.62"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"utilities", "network"}
    assert config["supported_architectures"] == ["amd64", "arm64"]

    fields_by_var = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert "TZ" not in fields_by_var
    assert set(fields_by_var.keys()) == {
        "CONTAINER_NAME",
        "CUSTOM_USER",
        "PASSWORD",
        "BRAVE_START_URL",
        "PIXELFLUX_WAYLAND",
        "SHM_SIZE",
    }
    assert fields_by_var["PASSWORD"]["type"] == "password"
    assert fields_by_var["PASSWORD"]["required"] is False
    assert "default" not in fields_by_var["PASSWORD"]
    assert fields_by_var["SHM_SIZE"]["label"] == "shm_size"
    assert fields_by_var["PIXELFLUX_WAYLAND"]["default"] == "true"


def test_brave_compose_dockerfile_and_workflow(repo_root, get_app_config, get_app_compose):
    config = get_app_config("brave")
    compose = get_app_compose("brave")
    svc = compose["services"]["brave"]

    assert svc["image"] == f"ghcr.io/murkbra/brave:{config['version']}"
    assert svc["container_name"] == "${CONTAINER_NAME:-brave}"
    assert svc["restart"] == "unless-stopped"
    assert svc["shm_size"] == "${SHM_SIZE:-1gb}"
    assert [str(p) for p in svc["ports"]] == ["${APP_PORT}:3000"]
    assert "${APP_DATA_DIR}/data/config:/config" in [str(v) for v in svc["volumes"]]
    assert svc["healthcheck"]["test"] == ["CMD", "/usr/local/bin/brave-supervisor", "-healthcheck"]
    assert svc["x-runtipi"]["is_main"] is True
    assert svc["x-runtipi"]["internal_port"] == 3000

    pkg_dir = repo_root / "packages" / "brave"
    for fname in (".dockerignore", "Dockerfile", "go.mod", "main.go", "priv_linux.go", "priv_other.go", "main_test.go", "icon.png"):
        assert (pkg_dir / fname).exists(), f"Missing packages/brave/{fname}"

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert f"ARG BRAVE_VERSION={config['version']}" in df_text
    assert "baseimage-selkies" not in df_text
    assert "dbus-x11" in df_text
    assert "SELKIES_AUDIO_ENABLED=true" in df_text
    assert "SELKIES_FILE_TRANSFERS=upload,download" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text

    wf_text = (repo_root / ".github" / "workflows" / "docker-brave.yml").read_text(encoding="utf-8")
    assert "ghcr.io" in wf_text
    assert "murkbra/brave" in wf_text
    assert "linux/amd64,linux/arm64" in wf_text
    assert "aquasecurity/trivy-action@" in wf_text
    assert "sbom: true" in wf_text
    assert "provenance: mode=max" in wf_text


def test_brave_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "brave" / "metadata" / "logo.jpg"
    assert logo_path.exists()
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h and w == 1024
