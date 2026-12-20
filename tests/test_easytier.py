import re
from PIL import Image


def test_easytier_config_fields_and_metadata(get_app_config):
    config = get_app_config("easytier")
    assert config["id"] == "easytier"
    assert config["name"] == "EasyTier"
    assert config["port"] == 11211
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "v2.7.1"
    assert re.match(r"^v\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/EasyTier/EasyTier"
    assert config["website"] == "https://easytier.cn/en/"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "EASYTIER_CONFIG_PORT",
        "EASYTIER_CONFIG_PROTOCOL",
        "EASYTIER_DISABLE_REGISTRATION",
        "EASYTIER_ALLOW_AUTO_CREATE_USER",
        "EASYTIER_GATEWAY_PEER_URL",
        "EASYTIER_GATEWAY_RELAY_DATA",
        "EASYTIER_LOG_LEVEL",
        "CONTAINER_NAME",
    }

    assert fields["EASYTIER_CONFIG_PORT"]["type"] == "number"
    assert fields["EASYTIER_CONFIG_PORT"]["default"] == 22020
    assert fields["EASYTIER_CONFIG_PORT"]["required"] is False

    assert fields["EASYTIER_CONFIG_PROTOCOL"]["default"] == "udp"
    assert fields["EASYTIER_CONFIG_PROTOCOL"]["required"] is False
    assert [opt["value"] for opt in fields["EASYTIER_CONFIG_PROTOCOL"]["options"]] == [
        "udp",
        "tcp",
        "ws",
    ]

    assert fields["EASYTIER_DISABLE_REGISTRATION"]["type"] == "boolean"
    assert fields["EASYTIER_DISABLE_REGISTRATION"]["default"] is False
    assert fields["EASYTIER_DISABLE_REGISTRATION"]["required"] is False

    assert fields["EASYTIER_ALLOW_AUTO_CREATE_USER"]["type"] == "boolean"
    assert fields["EASYTIER_ALLOW_AUTO_CREATE_USER"]["default"] is False
    assert fields["EASYTIER_ALLOW_AUTO_CREATE_USER"]["required"] is False

    assert fields["EASYTIER_GATEWAY_PEER_URL"]["type"] == "text"
    assert fields["EASYTIER_GATEWAY_PEER_URL"]["required"] is False
    assert "default" not in fields["EASYTIER_GATEWAY_PEER_URL"]

    assert fields["EASYTIER_GATEWAY_RELAY_DATA"]["type"] == "boolean"
    assert fields["EASYTIER_GATEWAY_RELAY_DATA"]["default"] is False
    assert fields["EASYTIER_GATEWAY_RELAY_DATA"]["required"] is False

    assert fields["EASYTIER_LOG_LEVEL"]["default"] == "info"
    assert [opt["value"] for opt in fields["EASYTIER_LOG_LEVEL"]["options"]] == [
        "info",
        "debug",
        "warn",
        "error",
        "trace",
    ]

    assert fields["CONTAINER_NAME"]["required"] is False
    assert fields["CONTAINER_NAME"]["default"] == "easytier"
    assert fields["CONTAINER_NAME"]["placeholder"] == "easytier"


def test_easytier_compose_official_hardened_web_embed(repo_root, get_app_config, get_app_compose):
    config = get_app_config("easytier")
    compose = get_app_compose("easytier")
    services = compose["services"]

    assert list(services.keys()) == ["easytier"]
    svc = services["easytier"]
    assert svc.get("image") == f"easytier/easytier:{config['version']}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-easytier}"
    assert svc.get("restart") == "unless-stopped"
    assert svc.get("read_only") is True
    assert svc.get("security_opt") == ["no-new-privileges:true"]
    assert svc.get("tmpfs") == ["/tmp"]
    assert "privileged" not in svc
    assert "cap_add" not in svc
    assert "devices" not in svc
    assert "depends_on" not in svc
    assert "network_mode" not in svc

    ports = [str(p) for p in svc.get("ports", [])]
    assert ports == [
        "${APP_PORT}:11211",
        "${EASYTIER_CONFIG_PORT:-22020}:22020/udp",
        "${EASYTIER_CONFIG_PORT:-22020}:22020/tcp",
    ]
    assert svc.get("x-runtipi") == {"is_main": True, "internal_port": 11211}

    volumes = [str(v) for v in svc.get("volumes", [])]
    assert volumes == ["${APP_DATA_DIR}/data:/data"]

    env = [str(e) for e in svc.get("environment", [])]
    for expected in (
        "TZ=${TZ}",
        "EASYTIER_CONFIG_PROTOCOL=${EASYTIER_CONFIG_PROTOCOL:-udp}",
        "EASYTIER_DISABLE_REGISTRATION=${EASYTIER_DISABLE_REGISTRATION:-false}",
        "EASYTIER_ALLOW_AUTO_CREATE_USER=${EASYTIER_ALLOW_AUTO_CREATE_USER:-false}",
        "EASYTIER_GATEWAY_PEER_URL",
        "EASYTIER_GATEWAY_RELAY_DATA=${EASYTIER_GATEWAY_RELAY_DATA:-false}",
        "EASYTIER_LOG_LEVEL=${EASYTIER_LOG_LEVEL:-info}",
    ):
        assert expected in env, f"Missing expected environment entry: {expected}"

    assert svc.get("healthcheck", {}).get("test") == [
        "CMD",
        "wget",
        "-q",
        "-O",
        "/dev/null",
        "http://127.0.0.1:11211/api_meta.js",
    ]
    assert svc.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "easytier").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-easytier.yml").exists()


def test_easytier_entrypoint_guards_clap_flags_and_gateway_url(get_app_compose):
    compose = get_app_compose("easytier")
    ep = compose["services"]["easytier"]["entrypoint"]
    assert ep[:4] == ["/sbin/tini", "--", "sh", "-c"]
    script = ep[4]

    # Ensure Compose $$ escaping is used for container-runtime shell expansion
    assert "--db /data/et.db" in script
    assert "--api-server-addr 0.0.0.0" in script
    assert "--api-server-port 11211" in script
    assert "--config-server-port 22020" in script
    assert '--config-server-protocol "$${EASYTIER_CONFIG_PROTOCOL:-udp}"' in script
    assert '--console-log-level "$${EASYTIER_LOG_LEVEL:-info}"' in script

    # Boolean flags in clap v4 take no value and must only be appended when "true"
    assert "--disable-registration=" not in script
    assert "--allow-auto-create-user=" not in script
    assert "--gateway-relay-data=" not in script
    assert 'if [ "$${EASYTIER_DISABLE_REGISTRATION:-false}" = "true" ]; then' in script
    assert 'set -- "$$@" --disable-registration' in script
    assert 'if [ "$${EASYTIER_ALLOW_AUTO_CREATE_USER:-false}" = "true" ]; then' in script
    assert 'set -- "$$@" --allow-auto-create-user' in script

    # Optional gateway URL must only be passed when non-empty (prevents clap Url parse error)
    assert 'if [ -n "$${EASYTIER_GATEWAY_PEER_URL:-}" ]; then' in script
    assert 'set -- "$$@" --gateway-peer-url "$${EASYTIER_GATEWAY_PEER_URL}"' in script
    assert 'if [ "$${EASYTIER_GATEWAY_RELAY_DATA:-false}" = "true" ]; then' in script
    assert 'set -- "$$@" --gateway-relay-data' in script
    assert "--api-host" not in script
    assert 'exec /usr/local/bin/easytier-web-embed "$$@"' in script


def test_easytier_description_documents_all_form_fields(apps_dir, get_app_config):
    desc = (apps_dir / "easytier" / "metadata" / "description.md").read_text(encoding="utf-8")
    config = get_app_config("easytier")
    for field in config["form_fields"]:
        assert f"`{field['env_variable']}`" in desc, (
            f"Form field {field['env_variable']} not documented in easytier/metadata/description.md"
        )
    assert "https://github.com/EasyTier/EasyTier" in desc
    assert "https://easytier.cn/en/" in desc
    assert "easytier-core -w udp://<your-server-ip>:22020/<username>" in desc


def test_easytier_logo_is_square_official_blue_jpg(apps_dir):
    logo_path = apps_dir / "easytier" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "easytier logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        # Verify white background corners
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
        # Verify official EasyTier blue icon pixels exist
        blue_pixels = sum(
            1
            for px in img.getdata()
            if px[2] >= 200 and px[2] > px[0] + 60 and px[1] >= 120
        )
        assert blue_pixels > 5000, f"Expected official EasyTier blue icon pixels, got {blue_pixels}"
