from PIL import Image


def test_brave_config_fields_and_secrets(get_app_config):
    config = get_app_config("brave")
    assert config["id"] == "brave"
    assert config["name"] == "Brave"
    assert config["port"] == 3003
    assert config["https"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "1.101.68"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 6
    assert set(config["categories"]) == {"utilities", "network"}
    assert config["supported_architectures"] == ["amd64", "arm64"]

    fields_by_var = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields_by_var.keys()) == {
        "CONTAINER_NAME",
        "TZ",
        "LC_ALL",
        "GTK_THEME",
        "BRAVE_CLI",
        "CUSTOM_USER",
        "PASSWORD",
        "BRAVE_START_URL",
        "PIXELFLUX_WAYLAND",
        "SHM_SIZE",
        "MEM_LIMIT",
    }
    assert fields_by_var["TZ"]["default"] == "America/Sao_Paulo"
    assert fields_by_var["LC_ALL"]["default"] == "pt_BR.UTF-8"
    assert fields_by_var["GTK_THEME"]["default"] == "Adwaita:dark"
    assert fields_by_var["BRAVE_CLI"]["default"] == "--force-dark-mode"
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
    assert svc["mem_limit"] == "${MEM_LIMIT:-2g}"
    assert svc["memswap_limit"] == "${MEM_LIMIT:-2g}"
    assert "seccomp:unconfined" in svc.get("security_opt", [])
    assert [str(p) for p in svc["ports"]] == ["${APP_PORT}:3001"]
    assert "${APP_DATA_DIR}/data/config:/config" in [str(v) for v in svc["volumes"]]
    env_entries = [str(e) for e in svc.get("environment", [])]
    assert "TZ=${TZ:-America/Sao_Paulo}" in env_entries
    assert "LC_ALL=${LC_ALL:-pt_BR.UTF-8}" in env_entries
    assert "GTK_THEME=${GTK_THEME:-Adwaita:dark}" in env_entries
    assert "BRAVE_CLI=${BRAVE_CLI:---force-dark-mode}" in env_entries
    labels = svc.get("labels", {})
    assert labels["traefik.http.services.{{RUNTIPI_APP_ID}}.loadbalancer.server.scheme"] == "https"
    assert labels["traefik.http.services.{{RUNTIPI_APP_ID}}.loadbalancer.serverstransport"] == "insecuretransport@file"
    assert svc["healthcheck"]["test"] == ["CMD", "/usr/local/bin/brave-supervisor", "-healthcheck"]
    assert svc["x-runtipi"]["is_main"] is True
    assert svc["x-runtipi"]["internal_port"] == 3001

    pkg_dir = repo_root / "packages" / "brave"
    for fname in (".dockerignore", "Dockerfile", "go.mod", "main.go", "priv_linux.go", "priv_other.go", "main_test.go", "icon.png"):
        assert (pkg_dir / fname).exists(), f"Missing packages/brave/{fname}"

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert f"ARG BRAVE_VERSION={config['version']}" in df_text
    assert "ARG SELKIES_VERSION=2.3.1" in df_text
    assert "baseimage-selkies" not in df_text
    assert "dbus-x11" in df_text
    assert "locales" in df_text
    assert "tzdata" in df_text
    assert "pt_BR.UTF-8" in df_text
    assert "XCURSOR_THEME=Adwaita" in df_text
    assert "Inherits=Adwaita" in df_text
    assert "/usr/share/icons/Adwaita -mindepth" not in df_text
    assert "NVIDIA_DRIVER_CAPABILITIES=all" in df_text
    assert "mesa-va-drivers" in df_text
    assert "mesa-vulkan-drivers" in df_text
    assert "intel-media-va-driver-non-free" in df_text
    assert "i965-va-driver-shaders" in df_text
    assert "libnvidia-egl-gbm1" in df_text
    assert "libnvidia-egl-wayland1" in df_text
    assert "fonts-noto-core" in df_text
    assert "fonts-noto-color-emoji" in df_text
    assert "vainfo" in df_text
    assert "SELKIES_AUDIO_ENABLED=true" in df_text
    assert "SELKIES_FILE_TRANSFERS=upload,download" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text

    priv_text = (pkg_dir / "priv_linux.go").read_text(encoding="utf-8")
    assert "/dev/dri" in priv_text
    assert "prepareDeviceAccess" in priv_text
    assert "waitAndReapChildren" in priv_text
    assert "SIGCHLD" in priv_text

    wrapper_text = (pkg_dir / "root" / "usr" / "local" / "bin" / "wrapped-brave").read_text(encoding="utf-8")
    assert "--no-sandbox" in wrapper_text
    assert "unshare " not in wrapper_text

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
