import re
from PIL import Image


def test_netmaker_config_fields_and_metadata(get_app_config):
    config = get_app_config("netmaker")
    assert config["id"] == "netmaker"
    assert config["name"] == "Netmaker"
    assert config["port"] == 8087
    assert config["port"] not in {8080, 8085, 8086}
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "v1.8.0"
    assert re.match(r"^v\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/gravitl/netmaker"
    assert config["website"] == "https://netmaker.io"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "MASTER_KEY",
        "MQ_USERNAME",
        "MQ_PASSWORD",
        "NETMAKER_PUBLIC_URL",
        "SERVER_HOST",
        "BROKER_ENDPOINT",
        "CORS_ALLOWED_ORIGIN",
        "DNS_MODE",
        "DISPLAY_KEYS",
        "TELEMETRY",
        "VERBOSITY",
        "CONTAINER_NAME",
        "UI_CONTAINER_NAME",
        "MQ_CONTAINER_NAME",
        "CADDY_CONTAINER_NAME",
    }

    assert fields["MASTER_KEY"]["type"] == "random"
    assert fields["MASTER_KEY"]["min"] >= 32
    assert fields["MASTER_KEY"]["required"] is True

    assert fields["MQ_USERNAME"]["default"] == "netmaker"
    assert fields["MQ_USERNAME"]["required"] is False

    assert fields["MQ_PASSWORD"]["type"] == "random"
    assert fields["MQ_PASSWORD"]["min"] >= 32
    assert fields["MQ_PASSWORD"]["required"] is True

    assert fields["NETMAKER_PUBLIC_URL"]["required"] is True
    assert fields["NETMAKER_PUBLIC_URL"]["default"] == "http://127.0.0.1:8087"
    url_re = re.compile(fields["NETMAKER_PUBLIC_URL"]["regex"])
    assert url_re.match("http://127.0.0.1:8087")
    assert url_re.match("https://netmaker.yourdomain.com")
    assert url_re.match("http://[::1]:8087")
    assert not url_re.match("netmaker.yourdomain.com")

    assert fields["SERVER_HOST"]["required"] is False
    assert "default" not in fields["SERVER_HOST"]

    assert fields["BROKER_ENDPOINT"]["required"] is False
    assert "default" not in fields["BROKER_ENDPOINT"]

    assert fields["CORS_ALLOWED_ORIGIN"]["default"] == "*"
    assert fields["DNS_MODE"]["default"] == "on"
    assert fields["DISPLAY_KEYS"]["default"] == "on"
    assert fields["TELEMETRY"]["default"] == "off"
    assert fields["VERBOSITY"]["default"] == "1"
    assert [opt["value"] for opt in fields["VERBOSITY"]["options"]] == ["0", "1", "2", "3", "4"]

    assert fields["CONTAINER_NAME"]["default"] == "netmaker"
    assert fields["UI_CONTAINER_NAME"]["default"] == "netmaker-ui"
    assert fields["MQ_CONTAINER_NAME"]["default"] == "netmaker-mq"
    assert fields["CADDY_CONTAINER_NAME"]["default"] == "netmaker-caddy"


def test_netmaker_compose_official_unified_gateway(repo_root, get_app_config, get_app_compose):
    config = get_app_config("netmaker")
    compose = get_app_compose("netmaker")
    version = config["version"]
    services = compose["services"]

    assert set(services.keys()) == {"mq", "netmaker", "netmaker-ui", "caddy"}
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    mq = services["mq"]
    nm = services["netmaker"]
    ui = services["netmaker-ui"]
    caddy = services["caddy"]

    assert mq["image"] == "eclipse-mosquitto:2.0.23-openssl"
    assert nm["image"] == f"gravitl/netmaker:{version}"
    assert ui["image"] == f"gravitl/netmaker-ui:{version}"
    assert caddy["image"] == "caddy:2.11.9-alpine"

    assert mq["container_name"] == "${MQ_CONTAINER_NAME:-netmaker-mq}"
    assert nm["container_name"] == "${CONTAINER_NAME:-netmaker}"
    assert ui["container_name"] == "${UI_CONTAINER_NAME:-netmaker-ui}"
    assert caddy["container_name"] == "${CADDY_CONTAINER_NAME:-netmaker-caddy}"

    # Only Caddy exposes a host port (avoiding host 80/443 conflicts)
    assert [str(p) for p in caddy.get("ports", [])] == ["${APP_PORT}:80"]
    assert caddy["x-runtipi"] == {"is_main": True, "internal_port": 80}
    for internal_svc in (mq, nm, ui):
        assert "ports" not in internal_svc
        assert "links" not in internal_svc
        assert "network_mode" not in internal_svc

    # Startup ordering waits for healthy dependencies
    assert nm["depends_on"] == {"mq": {"condition": "service_healthy"}}
    assert ui["depends_on"] == {"netmaker": {"condition": "service_healthy"}}
    assert caddy["depends_on"] == {
        "mq": {"condition": "service_healthy"},
        "netmaker": {"condition": "service_healthy"},
        "netmaker-ui": {"condition": "service_healthy"},
    }

    # Healthchecks
    assert mq["healthcheck"]["test"] == ["CMD-SHELL", "nc -z 127.0.0.1 1883"]
    assert nm["healthcheck"]["test"] == [
        "CMD",
        "wget",
        "-q",
        "-O",
        "/dev/null",
        "http://127.0.0.1:8081/api/server/health",
    ]
    assert ui["healthcheck"]["test"] == ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:80/"]
    assert caddy["healthcheck"]["test"] == [
        "CMD",
        "wget",
        "-q",
        "-O",
        "/dev/null",
        "http://127.0.0.1:80/caddy-ping",
    ]

    # Persistent volumes
    assert "${APP_DATA_DIR}/data/mosquitto/data:/mosquitto/data" in mq["volumes"]
    assert "${APP_DATA_DIR}/data/mosquitto/log:/mosquitto/log" in mq["volumes"]
    assert "${APP_DATA_DIR}/data/sqldata:/root/data" in nm["volumes"]
    assert "${APP_DATA_DIR}/data/dnsconfig:/root/config/dnsconfig" in nm["volumes"]

    # Mosquitto entrypoint writes websockets config and hashes credentials safely
    mq_script = mq["entrypoint"][2]
    assert "protocol websockets" in mq_script
    assert "allow_anonymous false" in mq_script
    assert 'mosquitto_passwd -c -b /mosquitto/config/password.txt "$$MQ_USERNAME" "$$MQ_PASSWORD"' in mq_script
    assert "exec /docker-entrypoint.sh /usr/sbin/mosquitto -c /mosquitto/config/mosquitto.conf" in mq_script

    # Netmaker env and pass-through vars
    nm_env = [str(e) for e in nm["environment"]]
    for expected in (
        "MASTER_KEY=${MASTER_KEY}",
        "MQ_USERNAME=${MQ_USERNAME:-netmaker}",
        "MQ_PASSWORD=${MQ_PASSWORD}",
        "DATABASE=sqlite",
        "API_PORT=8081",
        "REST_BACKEND=on",
        "DISABLE_REMOTE_IP_CHECK=on",
        "BROKER_TYPE=mosquitto",
        "SERVER_BROKER_ENDPOINT=ws://${MQ_CONTAINER_NAME:-netmaker-mq}:1883",
        "NETMAKER_PUBLIC_URL",
        "SERVER_HOST",
        "BROKER_ENDPOINT",
        "CORS_ALLOWED_ORIGIN=${CORS_ALLOWED_ORIGIN:-*}",
        "DNS_MODE=${DNS_MODE:-on}",
        "DISPLAY_KEYS=${DISPLAY_KEYS:-on}",
        "TELEMETRY=${TELEMETRY:-off}",
        "VERBOSITY=${VERBOSITY:-1}",
    ):
        assert expected in nm_env, f"Missing Netmaker env: {expected}"

    # UI derives BACKEND_URL cleanly from NETMAKER_PUBLIC_URL
    ui_script = ui["entrypoint"][2]
    assert 'export BACKEND_URL="$${PUB_URL%/}"' in ui_script
    assert "exec /docker-entrypoint.sh" in ui_script

    # Caddy routes WS -> mq, /api/* -> netmaker, /caddy-ping -> ok, fallback -> netmaker-ui inside ordered route {}
    caddy_env = [str(e) for e in caddy["environment"]]
    for expected in (
        "NETMAKER_INTERNAL_HOST=${CONTAINER_NAME:-netmaker}",
        "NETMAKER_INTERNAL_PORT=8081",
        "UI_INTERNAL_HOST=${UI_CONTAINER_NAME:-netmaker-ui}",
        "UI_INTERNAL_PORT=80",
        "MQ_INTERNAL_HOST=${MQ_CONTAINER_NAME:-netmaker-mq}",
        "MQ_INTERNAL_PORT=1883",
    ):
        assert expected in caddy_env, f"Missing Caddy env: {expected}"

    caddy_script = caddy["entrypoint"][2]
    assert "auto_https off" in caddy_script
    assert "route {" in caddy_script
    assert caddy_script.index("handle @ws") < caddy_script.index("handle /api/*") < caddy_script.index("handle {")
    assert "reverse_proxy http://{$MQ_INTERNAL_HOST}:{$MQ_INTERNAL_PORT}" in caddy_script
    assert "reverse_proxy http://{$NETMAKER_INTERNAL_HOST}:{$NETMAKER_INTERNAL_PORT}" in caddy_script
    assert "reverse_proxy http://{$UI_INTERNAL_HOST}:{$UI_INTERNAL_PORT}" in caddy_script

    # Must use official upstream images only (REG-038)
    assert not (repo_root / "packages" / "netmaker").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-netmaker.yml").exists()


def test_netmaker_logo_is_square_512_jpg(apps_dir):
    logo_path = apps_dir / "netmaker" / "metadata" / "logo.jpg"
    assert logo_path.exists()
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        assert img.size == (512, 512)
