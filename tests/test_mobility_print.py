from PIL import Image


def test_mobility_print_config_fields_and_secrets(get_app_config):
    config = get_app_config("mobility-print")
    assert config["id"] == "mobility-print"
    assert config["name"] == "Mobility Print"
    assert config["port"] == 9163
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "1.0.4309"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"utilities", "network"}
    assert config["supported_architectures"] == ["amd64"]

    fields_by_var = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields_by_var.keys()) == {
        "CONTAINER_NAME",
        "CUPS_ADMIN_USER",
        "CUPS_ADMIN_PASSWORD",
        "HTTPS_PORT",
        "CUPS_PORT",
    }
    assert fields_by_var["CUPS_ADMIN_PASSWORD"]["type"] == "password"
    assert fields_by_var["CUPS_ADMIN_PASSWORD"]["required"] is False
    assert "default" not in fields_by_var["CUPS_ADMIN_PASSWORD"]
    assert fields_by_var["CUPS_ADMIN_USER"]["default"] == "admin"
    assert fields_by_var["HTTPS_PORT"]["default"] == 9164
    assert fields_by_var["CUPS_PORT"]["default"] == 631


def test_mobility_print_compose_dockerfile_and_workflow(repo_root, get_app_config, get_app_compose):
    config = get_app_config("mobility-print")
    compose = get_app_compose("mobility-print")
    svc = compose["services"]["mobility-print"]

    assert svc["image"] == f"ghcr.io/murkbra/mobility-print:{config['version']}"
    assert svc["container_name"] == "${CONTAINER_NAME:-mobility-print}"
    assert svc["restart"] == "unless-stopped"
    ports = [str(p) for p in svc["ports"]]
    assert "${APP_PORT}:9163" in ports
    assert "${HTTPS_PORT:-9164}:9164" in ports
    assert "${CUPS_PORT:-631}:631" in ports
    volumes = [str(v) for v in svc["volumes"]]
    for expected_vol in (
        "${APP_DATA_DIR}/data/papercut:/home/papercut/pc-mobility-print/data",
        "${APP_DATA_DIR}/data/cups-config:/etc/cups",
        "${APP_DATA_DIR}/data/cups-spool:/var/spool/cups",
        "${APP_DATA_DIR}/data/cups-cache:/var/cache/cups",
        "${APP_DATA_DIR}/data/cups-pdf:/var/spool/cups-pdf/ANONYMOUS",
    ):
        assert expected_vol in volumes
    assert svc["healthcheck"]["test"] == ["CMD", "/usr/local/bin/mobility-print-supervisor", "-healthcheck"]
    assert svc["x-runtipi"]["is_main"] is True
    assert svc["x-runtipi"]["internal_port"] == 9163

    pkg_dir = repo_root / "packages" / "mobility-print"
    for fname in (".dockerignore", "Dockerfile", "go.mod", "main.go", "priv_linux.go", "priv_other.go", "main_test.go"):
        assert (pkg_dir / fname).exists(), f"Missing packages/mobility-print/{fname}"

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert f"ARG MOBILITY_PRINT_VERSION={config['version']}" in df_text
    assert "sha256sum -c -" in df_text
    assert "supervisord" not in df_text.lower() or "! command -v supervisord" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text

    wf_text = (repo_root / ".github" / "workflows" / "docker-mobility-print.yml").read_text(encoding="utf-8")
    assert "ghcr.io" in wf_text
    assert "murkbra/mobility-print" in wf_text
    assert "aquasecurity/trivy-action@" in wf_text
    assert "sbom: true" in wf_text
    assert "provenance: mode=max" in wf_text


def test_mobility_print_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "mobility-print" / "metadata" / "logo.jpg"
    assert logo_path.exists()
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h and w == 512
