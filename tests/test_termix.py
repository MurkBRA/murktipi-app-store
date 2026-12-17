from PIL import Image


def test_termix_config_fields_and_defaults(get_app_config):
    config = get_app_config("termix")
    assert config["id"] == "termix"
    assert config["name"] == "Termix"
    assert config["port"] == 8080
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "26.12.1"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"utilities", "development", "network"}
    assert config["supported_architectures"] == ["amd64", "arm64"]

    fields_by_var = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert "TZ" not in fields_by_var
    assert set(fields_by_var.keys()) == {
        "CONTAINER_NAME",
        "LOG_LEVEL",
        "ALLOW_REGISTRATION",
        "ALLOW_PASSWORD_LOGIN",
        "BASE_PATH",
        "TRUSTED_PROXIES",
        "REMOTE_DESKTOP_ENGINE",
        "GUACD_URL",
    }
    assert fields_by_var["CONTAINER_NAME"]["default"] == "termix"
    assert fields_by_var["CONTAINER_NAME"]["required"] is False
    assert fields_by_var["LOG_LEVEL"]["default"] == "info"
    assert fields_by_var["LOG_LEVEL"]["required"] is False
    for pass_through_var in (
        "ALLOW_REGISTRATION",
        "ALLOW_PASSWORD_LOGIN",
        "BASE_PATH",
        "TRUSTED_PROXIES",
        "REMOTE_DESKTOP_ENGINE",
        "GUACD_URL",
    ):
        assert fields_by_var[pass_through_var]["required"] is False
        assert "default" not in fields_by_var[pass_through_var]


def test_termix_compose_dockerfile_and_workflow(repo_root, get_app_config, get_app_compose):
    config = get_app_config("termix")
    compose = get_app_compose("termix")
    services = compose["services"]

    # Built-in Remote Desktop engine eliminates the legacy termix-guacd sidecar
    assert list(services.keys()) == ["termix"]
    svc = services["termix"]
    assert svc["image"] == f"ghcr.io/murkbra/termix:{config['version']}"
    assert svc["container_name"] == "${CONTAINER_NAME:-termix}"
    assert svc["restart"] == "unless-stopped"
    assert [str(p) for p in svc["ports"]] == ["${APP_PORT}:8080"]
    assert svc["volumes"] == ["${APP_DATA_DIR}/data:/app/data"]
    assert svc["cap_drop"] == ["ALL"]
    assert set(svc["cap_add"]) == {"CHOWN", "DAC_OVERRIDE", "FOWNER", "SETUID", "SETGID", "KILL"}
    assert "no-new-privileges:true" in svc["security_opt"]
    assert svc["healthcheck"]["test"] == ["CMD", "/usr/local/bin/termix-supervisor", "-healthcheck"]
    assert svc["x-runtipi"]["is_main"] is True
    assert svc["x-runtipi"]["internal_port"] == 8080
    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    env = [str(e) for e in svc["environment"]]
    assert "TZ=${TZ}" in env
    assert "LOG_LEVEL=${LOG_LEVEL:-info}" in env
    for var in (
        "ALLOW_REGISTRATION",
        "ALLOW_PASSWORD_LOGIN",
        "BASE_PATH",
        "TRUSTED_PROXIES",
        "REMOTE_DESKTOP_ENGINE",
        "GUACD_URL",
    ):
        assert var in env

    pkg_dir = repo_root / "packages" / "termix"
    for fname in (".dockerignore", "Dockerfile", "go.mod", "main.go", "priv_linux.go", "priv_other.go", "main_test.go"):
        assert (pkg_dir / fname).exists(), f"Missing packages/termix/{fname}"

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert f"ARG TERMIX_VERSION={config['version']}" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert "strip --strip-unneeded /usr/local/bin/node" in df_text

    wf_text = (repo_root / ".github" / "workflows" / "docker-termix.yml").read_text(encoding="utf-8")
    assert "ghcr.io" in wf_text
    assert "murkbra/termix" in wf_text
    assert "linux/amd64,linux/arm64" in wf_text
    assert "aquasecurity/trivy-action@" in wf_text
    assert "sbom: true" in wf_text
    assert "provenance: mode=max" in wf_text


def test_termix_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "termix" / "metadata" / "logo.jpg"
    assert logo_path.exists()
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h and w == 512
