import re
import pytest

from PIL import Image

def test_spiral_pool_config_structure(get_app_config):
    config = get_app_config("spiral-pool")
    assert config["name"] == "Spiral Mining Pool"
    assert config["port"] == 1618
    assert config["tipi_version"] >= 5
    assert config["version"] != "latest"
    assert "utilities" in config["categories"]
    assert "crypto" not in config["categories"], "Unrecognized category 'crypto' breaks Runtipi catalog listing"

    fields_by_var = {f["env_variable"]: f for f in config["form_fields"]}

    # Verify POOL_MODE field
    assert "POOL_MODE" in fields_by_var
    pool_mode_opts = [o["value"] for o in fields_by_var["POOL_MODE"]["options"]]
    assert "single" in pool_mode_opts
    assert "multi" in pool_mode_opts

    # Verify POOL_COIN field
    assert "POOL_COIN" in fields_by_var
    coin_opts = [o["value"] for o in fields_by_var["POOL_COIN"]["options"]]
    assert "bitcoin" in coin_opts
    assert "digibyte" in coin_opts
    assert "litecoin" in coin_opts
    assert "dogecoin" in coin_opts
    assert "bitcoincash" in coin_opts

    # Verify multi-coin flags
    assert "ENABLE_BTC" in fields_by_var
    assert "ENABLE_DGB" in fields_by_var
    assert "ENABLE_LTC" in fields_by_var
    assert "ENABLE_DOGE" in fields_by_var
    assert "MERGE_MINING_ENABLED" in fields_by_var

    # Verify credentials
    assert fields_by_var["DASHBOARD_ADMIN_PASSWORD"]["type"] == "password"
    assert fields_by_var["DB_PASSWORD"]["type"] == "password"

    # Verify optional per-service container_name fields
    assert fields_by_var["DASHBOARD_CONTAINER_NAME"]["default"] == "spiral-pool-dashboard"
    assert fields_by_var["STRATUM_CONTAINER_NAME"]["default"] == "spiral-pool-stratum"
    assert fields_by_var["POSTGRES_CONTAINER_NAME"]["default"] == "spiral-pool-postgres"

def test_spiral_pool_compose_services(get_app_config, get_app_compose):
    config = get_app_config("spiral-pool")
    version = config["version"]
    compose = get_app_compose("spiral-pool")
    services = compose["services"]

    assert "postgres" in services
    assert "stratum" in services
    assert "dashboard" in services

    # Postgres checks (PG 18+/19 mounts /var/lib/postgresql, not legacy /var/lib/postgresql/data)
    pg = services["postgres"]
    assert pg["image"] == "postgres:19.0-alpine"
    assert pg["volumes"] == ["${APP_DATA_DIR}/data/postgres:/var/lib/postgresql"]
    assert pg.get("container_name") == "${POSTGRES_CONTAINER_NAME:-spiral-pool-postgres}"
    assert "healthcheck" in pg
    assert pg["environment"]["POSTGRES_USER"] == "spiralstratum"

    # Stratum checks
    stratum = services["stratum"]
    assert stratum["image"] == f"ghcr.io/murkbra/spiral-pool-stratum:{version}"
    assert not stratum["image"].endswith(":latest")
    assert stratum.get("container_name") == "${STRATUM_CONTAINER_NAME:-spiral-pool-stratum}"
    assert "postgres" in stratum["depends_on"]
    assert stratum["depends_on"]["postgres"]["condition"] == "service_healthy"
    assert stratum["environment"]["DB_HOST"] == "${POSTGRES_CONTAINER_NAME:-spiral-pool-postgres}"
    assert stratum["environment"]["DB_PORT"] == 5432

    # Dashboard checks
    dash = services["dashboard"]
    assert dash["image"] == f"ghcr.io/murkbra/spiral-pool-dashboard:{version}"
    assert not dash["image"].endswith(":latest")
    assert dash.get("container_name") == "${DASHBOARD_CONTAINER_NAME:-spiral-pool-dashboard}"
    assert dash["environment"]["POOL_API_URL"] == "http://${STRATUM_CONTAINER_NAME:-spiral-pool-stratum}:4000"
    assert dash["environment"]["PROMETHEUS_URL"] == "http://${STRATUM_CONTAINER_NAME:-spiral-pool-stratum}:9100"
    assert dash["environment"]["POSTGRES_HOST"] == "${POSTGRES_CONTAINER_NAME:-spiral-pool-postgres}"
    assert dash["environment"]["POSTGRES_PORT"] == 5432
    assert dash["x-runtipi"]["is_main"] is True
    assert dash["x-runtipi"]["internal_port"] == 1618
    assert any("1618" in str(p) for p in dash.get("ports", []))

def test_spiral_pool_logo_is_jpg(apps_dir):
    logo = apps_dir / "spiral-pool" / "metadata" / "logo.jpg"
    assert logo.exists()
    with Image.open(logo) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h


def test_spiral_pool_dockerfiles_and_workflow(repo_root, get_app_config):
    version = get_app_config("spiral-pool")["version"]
    stratum_df = (repo_root / "packages" / "spiral-pool" / "stratum" / "Dockerfile").read_text(encoding="utf-8")
    dash_df = (repo_root / "packages" / "spiral-pool" / "dashboard" / "Dockerfile").read_text(encoding="utf-8")
    wrapper = (repo_root / "packages" / "spiral-pool" / "stratum" / "stratum-wrapper.sh").read_text(encoding="utf-8")
    workflow = (repo_root / ".github" / "workflows" / "docker-spiral-pool.yml").read_text(encoding="utf-8")

    assert f"ARG SPIRAL_POOL_VERSION={version}" in stratum_df
    assert f"ARG SPIRAL_POOL_VERSION={version}" in dash_df
    assert "debian:trixie-slim@sha256:" in stratum_df
    assert "debian:trixie-slim@sha256:" in dash_df
    assert re.search(r"python:3\.\d+-slim-trixie@sha256:[0-9a-f]{64}", dash_df)
    assert re.search(r"golang:1\.\d+(?:\.\d+)?-trixie@sha256:[0-9a-f]{64}", stratum_df)
    assert "AS pg-tools" in stratum_df
    assert "libperl.so*" in stratum_df
    assert "STOPSIGNAL SIGTERM" in stratum_df
    assert "STOPSIGNAL SIGTERM" in dash_df
    assert "ENV DEBIAN_FRONTEND=" not in stratum_df
    assert "INSTALL_DIR=/spiralpool" in stratum_df
    assert "${INSTALL_DIR}/defaults/config.docker.template" in stratum_df
    assert "/spiralpool/defaults/config.docker.template" in wrapper
    assert "murkbra/spiral-pool-stratum" in workflow
    assert "murkbra/spiral-pool-dashboard" in workflow
    assert "linux/amd64" in workflow
    assert "linux/arm64" in workflow

