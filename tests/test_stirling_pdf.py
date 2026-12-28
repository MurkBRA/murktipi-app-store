import re
from PIL import Image


def test_stirling_pdf_config_fields_and_defaults(get_app_config):
    config = get_app_config("stirling-pdf")
    assert config["id"] == "stirling-pdf"
    assert config["name"] == "Stirling-PDF"
    assert config["port"] == 8082
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "3.6.3"
    assert config["version"] != "latest"
    assert re.match(r"^\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"utilities", "books", "automation"}
    assert config["supported_architectures"] == ["amd64", "arm64"]

    fields_by_var = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert "TZ" not in fields_by_var
    assert set(fields_by_var.keys()) == {
        "CONTAINER_NAME",
        "SECURITY_ENABLELOGIN",
        "PUID",
        "PGID",
        "SYSTEM_DEFAULTLOCALE",
        "SYSTEM_ROOTURIPATH",
        "MEM_LIMIT",
        "JAVA_CUSTOM_OPTS",
    }
    assert fields_by_var["CONTAINER_NAME"]["default"] == "stirling-pdf"
    assert fields_by_var["CONTAINER_NAME"]["required"] is False
    assert fields_by_var["SECURITY_ENABLELOGIN"]["default"] == "false"
    assert fields_by_var["PUID"]["type"] == "number" and fields_by_var["PUID"]["default"] == 1000
    assert fields_by_var["PGID"]["type"] == "number" and fields_by_var["PGID"]["default"] == 1000
    assert fields_by_var["MEM_LIMIT"]["default"] == "4g"
    for pass_through in ("SYSTEM_DEFAULTLOCALE", "SYSTEM_ROOTURIPATH", "JAVA_CUSTOM_OPTS"):
        assert fields_by_var[pass_through]["required"] is False
        assert "default" not in fields_by_var[pass_through]


def test_stirling_pdf_compose_dockerfile_and_workflow(repo_root, get_app_config, get_app_compose):
    config = get_app_config("stirling-pdf")
    compose = get_app_compose("stirling-pdf")
    services = compose["services"]

    assert list(services.keys()) == ["stirling-pdf"]
    svc = services["stirling-pdf"]
    assert svc["image"] == f"ghcr.io/murkbra/stirling-pdf:{config['version']}"
    assert svc["container_name"] == "${CONTAINER_NAME:-stirling-pdf}"
    assert svc["restart"] == "unless-stopped"
    assert svc["mem_limit"] == "${MEM_LIMIT:-4g}"
    assert svc["memswap_limit"] == "${MEM_LIMIT:-4g}"
    assert [str(p) for p in svc["ports"]] == ["${APP_PORT}:8080"]
    assert svc["x-runtipi"] == {"is_main": True, "internal_port": 8080}
    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    expected_volumes = {
        "${APP_DATA_DIR}/data/configs:/configs",
        "${APP_DATA_DIR}/data/logs:/logs",
        "${APP_DATA_DIR}/data/customFiles:/customFiles",
        "${APP_DATA_DIR}/data/pipeline:/pipeline",
        "${APP_DATA_DIR}/data/storage:/storage",
        "${APP_DATA_DIR}/data/tessdata:/usr/share/tessdata",
    }
    assert set(str(v) for v in svc["volumes"]) == expected_volumes

    env = [str(e) for e in svc["environment"]]
    for expected in (
        "TZ=${TZ}",
        "PUID=${PUID:-1000}",
        "PGID=${PGID:-1000}",
        "SECURITY_ENABLELOGIN=${SECURITY_ENABLELOGIN:-false}",
        "SYSTEM_DEFAULTLOCALE",
        "SYSTEM_ROOTURIPATH",
        "JAVA_CUSTOM_OPTS",
    ):
        assert expected in env

    hc = svc["healthcheck"]["test"]
    assert hc[0] == "CMD" and hc[1] == "python3"
    assert "/api/v1/info/status" in hc[3]

    pkg_dir = repo_root / "packages" / "stirling-pdf"
    assert (pkg_dir / ".dockerignore").exists()
    assert (pkg_dir / "Dockerfile").exists()

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert f"ARG STIRLING_VERSION={config['version']}" in df_text
    assert "debian:trixie-slim@sha256:" in df_text
    assert "jlink" in df_text
    assert "DISABLE_ADDITIONAL_FEATURES=false" in df_text
    assert "-PbuildWithPortal=\"${BUILD_PORTAL}\"" in df_text
    assert "-PtesseractPlatforms=none" in df_text
    assert "-PbundleOnnxRuntime=true" in df_text
    assert "slim-onnxruntime.sh" in df_text
    assert "ln -s /app/classes/static/fonts /usr/share/fonts/truetype/stirling" in df_text
    assert "LD_LIBRARY_PATH=/opt/jre/lib:/opt/jre/lib/server ldd" in df_text
    assert "-name '*.gz' -o -name '*.br' \\) -delete" not in df_text
    assert "-name '*.gz' -delete" in df_text
    assert "AS unpaper-build" in df_text
    assert "libavcodec.so*" in df_text
    assert "text/javascript" in df_text
    assert "! command -v curl" in df_text
    assert "ffdetr.onnx" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text

    wf_text = (repo_root / ".github" / "workflows" / "docker-stirling-pdf.yml").read_text(encoding="utf-8")
    assert "ghcr.io" in wf_text
    assert "murkbra/stirling-pdf" in wf_text
    assert "ubuntu-latest" in wf_text
    assert "ubuntu-24.04-arm" in wf_text
    assert "setup-qemu-action" not in wf_text
    assert "imagetools create" in wf_text
    assert "aquasecurity/trivy-action@" in wf_text
    assert "sbom: true" in wf_text
    assert "provenance: mode=max" in wf_text
    assert "api/v1/misc/ocr-pdf" in wf_text
    assert "br, gzip:br" in wf_text
    assert "gzip:gzip" in wf_text
    assert "ocrmypdf --clean --deskew" in wf_text


def test_stirling_pdf_logo_is_square_jpg(apps_dir):
    logo_path = apps_dir / "stirling-pdf" / "metadata" / "logo.jpg"
    assert logo_path.exists()
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h and w == 512
