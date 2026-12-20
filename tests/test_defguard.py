import re
from PIL import Image


def test_defguard_config_fields_and_metadata(get_app_config):
    config = get_app_config("defguard")
    assert config["id"] == "defguard"
    assert config["name"] == "Defguard"
    assert config["port"] == 8000
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "2.2.1"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/defguard/defguard"
    assert config["website"] == "https://defguard.net"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "DEFGUARD_DB_PASSWORD",
        "DEFGUARD_EDGE_PORT",
        "DEFGUARD_WG_PORT",
        "DEFGUARD_MASQUERADE",
        "DEFGUARD_COOKIE_INSECURE",
        "DEFGUARD_LOG_LEVEL",
        "CONTAINER_NAME",
        "EDGE_CONTAINER_NAME",
        "GATEWAY_CONTAINER_NAME",
        "DB_CONTAINER_NAME",
    }

    pw_field = fields["DEFGUARD_DB_PASSWORD"]
    assert pw_field["type"] == "random"
    assert pw_field["min"] >= 24
    assert pw_field["required"] is True

    assert fields["DEFGUARD_EDGE_PORT"]["type"] == "number"
    assert fields["DEFGUARD_EDGE_PORT"]["default"] == 8089
    assert fields["DEFGUARD_EDGE_PORT"]["default"] != get_app_config("termix")["port"]
    assert fields["DEFGUARD_WG_PORT"]["type"] == "number"
    assert fields["DEFGUARD_WG_PORT"]["default"] == 51820

    assert fields["DEFGUARD_MASQUERADE"]["type"] == "boolean"
    assert fields["DEFGUARD_MASQUERADE"]["default"] is True
    assert fields["DEFGUARD_COOKIE_INSECURE"]["type"] == "boolean"
    assert fields["DEFGUARD_COOKIE_INSECURE"]["default"] is False

    log_field = fields["DEFGUARD_LOG_LEVEL"]
    assert log_field["default"] == "info"
    assert {opt["value"] for opt in log_field["options"]} == {
        "info",
        "debug",
        "warn",
        "error",
        "trace",
    }

    for cn_var, expected_default in (
        ("CONTAINER_NAME", "defguard"),
        ("EDGE_CONTAINER_NAME", "defguard-edge"),
        ("GATEWAY_CONTAINER_NAME", "defguard-gateway"),
        ("DB_CONTAINER_NAME", "defguard-db"),
    ):
        assert fields[cn_var]["default"] == expected_default
        assert fields[cn_var]["required"] is False
        cn_re = re.compile(fields[cn_var]["regex"])
        assert cn_re.match(expected_default)
        assert not cn_re.match("-invalid")


def test_defguard_compose_stack_and_adoption(repo_root, get_app_config, get_app_compose):
    config = get_app_config("defguard")
    compose = get_app_compose("defguard")
    services = compose["services"]

    assert set(services.keys()) == {"db", "edge", "defguard-gateway", "core"}
    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    for svc_name, svc in services.items():
        assert svc["networks"] == ["tipi_main_network"], f"{svc_name} must attach strictly to tipi_main_network"
        assert "network_mode" not in svc
        assert svc["restart"] == "unless-stopped"

    # Official pinned multi-arch images (no 'v' prefix on GHCR tags)
    assert services["db"]["image"] == "postgres:18.7-alpine"
    assert services["edge"]["image"] == f"ghcr.io/defguard/defguard-proxy:{config['version']}"
    assert services["defguard-gateway"]["image"] == "ghcr.io/defguard/gateway:2.2.0"
    assert services["core"]["image"] == f"ghcr.io/defguard/defguard:{config['version']}"

    # PostgreSQL 18 mounts /var/lib/postgresql (not legacy /var/lib/postgresql/data)
    db = services["db"]
    assert db["volumes"] == ["${APP_DATA_DIR}/data/db:/var/lib/postgresql"]
    assert db["environment"]["POSTGRES_DB"] == "defguard"
    assert db["environment"]["POSTGRES_USER"] == "defguard"
    assert db["environment"]["POSTGRES_PASSWORD"] == "${DEFGUARD_DB_PASSWORD}"
    assert db["healthcheck"]["test"] == ["CMD-SHELL", "pg_isready -U defguard -d defguard"]

    # Edge/Proxy avoids host ports 80/443/8080 and probes gRPC port 50051 via bash /dev/tcp (no curl in debian:13-slim)
    edge = services["edge"]
    assert [str(p) for p in edge["ports"]] == ["${DEFGUARD_EDGE_PORT:-8089}:8080"]
    assert edge["volumes"] == ["${APP_DATA_DIR}/data/certs/edge:/etc/defguard/certs"]
    assert edge["environment"]["DEFGUARD_PROXY_LOG_LEVEL"] == "${DEFGUARD_LOG_LEVEL:-info}"
    edge_hc = " ".join(edge["healthcheck"]["test"])
    assert "/dev/tcp/127.0.0.1/50051" in edge_hc
    assert "curl" not in edge_hc and "wget" not in edge_hc

    # Gateway requires NET_ADMIN, exposes WireGuard UDP 51820, and probes gRPC 50066 (NOT /health 55003 which returns 503 pre-adoption)
    gw = services["defguard-gateway"]
    assert gw["cap_add"] == ["NET_ADMIN"]
    assert not gw.get("privileged")
    assert [str(p) for p in gw["ports"]] == ["${DEFGUARD_WG_PORT:-51820}:51820/udp"]
    assert gw["volumes"] == ["${APP_DATA_DIR}/data/certs/gateway:/etc/defguard/certs"]
    assert gw["environment"]["DEFGUARD_MASQUERADE"] == "${DEFGUARD_MASQUERADE:-true}"
    assert gw["environment"]["DEFGUARD_STATS_PERIOD"] == "10"
    assert gw["environment"]["HEALTH_PORT"] == "55003"
    gw_hc = " ".join(gw["healthcheck"]["test"])
    assert "/dev/tcp/127.0.0.1/50066" in gw_hc
    assert "55003" not in gw_hc
    assert "curl" not in gw_hc and "wget" not in gw_hc

    # Core auto-adopts dynamic Edge/Gateway container names and probes /api/v1/health via bash /dev/tcp
    core = services["core"]
    assert core["x-runtipi"] == {"is_main": True, "internal_port": 8000}
    assert [str(p) for p in core["ports"]] == ["${APP_PORT}:8000"]
    assert core["depends_on"] == {
        "db": {"condition": "service_healthy"},
        "edge": {"condition": "service_healthy"},
        "defguard-gateway": {"condition": "service_healthy"},
    }
    env = core["environment"]
    assert env["DEFGUARD_DB_HOST"] == "${DB_CONTAINER_NAME:-defguard-db}"
    assert env["DEFGUARD_DB_PORT"] == "5432"
    assert env["DEFGUARD_DB_NAME"] == "defguard"
    assert env["DEFGUARD_DB_USER"] == "defguard"
    assert env["DEFGUARD_DB_PASSWORD"] == "${DEFGUARD_DB_PASSWORD}"
    assert env["DEFGUARD_HTTP_PORT"] == "8000"
    assert env["DEFGUARD_GRPC_PORT"] == "50055"
    assert env["DEFGUARD_ADOPT_EDGE"] == "${EDGE_CONTAINER_NAME:-defguard-edge}:50051"
    assert env["DEFGUARD_ADOPT_GATEWAY"] == "${GATEWAY_CONTAINER_NAME:-defguard-gateway}:50066"
    assert env["DEFGUARD_COOKIE_INSECURE"] == "${DEFGUARD_COOKIE_INSECURE:-false}"
    assert env["DEFGUARD_LOG_LEVEL"] == "${DEFGUARD_LOG_LEVEL:-info}"
    core_hc = core["healthcheck"]["test"]
    assert core_hc[0] == "CMD-SHELL"
    assert "/dev/tcp/127.0.0.1/8000" in core_hc[1]
    assert "/api/v1/health" in core_hc[1]
    assert "$$status" in core_hc[1]
    assert "curl" not in core_hc[1] and "wget" not in core_hc[1]

    # Upstream official images only (no custom packages/workflows)
    assert not (repo_root / "packages" / "defguard").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-defguard.yml").exists()


def test_defguard_description_matches_standard(apps_dir, get_app_config):
    desc = (apps_dir / "defguard" / "metadata" / "description.md").read_text(encoding="utf-8")
    for heading in ("# Defguard", "## Features", "## Quick Start", "## Configuration", "## Persistent Data", "## Links"):
        assert heading in desc
    for field in get_app_config("defguard")["form_fields"]:
        assert f"`{field['env_variable']}`" in desc
    assert "https://defguard.net" in desc
    assert "https://github.com/defguard/defguard" in desc
    assert "https://docs.defguard.net" in desc


def test_defguard_logo_is_official_square_jpg(apps_dir):
    logo_path = apps_dir / "defguard" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "defguard logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        # Verify white background corners and Defguard blue emblem pixels near top stroke
        r, g, b = img.getpixel((10, 10))
        assert r > 245 and g > 245 and b > 245
        has_blue = any(
            px[2] > 180 and px[1] > 100 and px[0] < 60
            for x in range(120, 392, 4)
            for y in range(100, 412, 4)
            for px in (img.getpixel((x, y)),)
        )
        assert has_blue, "defguard logo.jpg should contain the official blue Defguard emblem"
