import re
import yaml
from PIL import Image


def _extract_heredoc(script: str, target_path: str, tag: str) -> str:
    pattern = rf"cat > {re.escape(target_path)} <<{tag}\n(.*?)\n{tag}"
    match = re.search(pattern, script, re.DOTALL)
    assert match, f"Missing heredoc <<{tag} generating {target_path}"
    return match.group(1)


def _expand_shell_vars(template: str, env: dict[str, str]) -> str:
    rendered = template
    for key in sorted(env.keys(), key=len, reverse=True):
        rendered = rendered.replace(f"${key}", env[key])
    return rendered


def test_zrok_config_fields_and_metadata(get_app_config):
    config = get_app_config("zrok")
    assert config["id"] == "zrok"
    assert config["name"] == "zrok"
    assert config["port"] == 18080
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "2.0.12"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 2
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/openziti/zrok"
    assert config["website"] == "https://zrok.io"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "ZROK2_DNS_ZONE",
        "ZROK2_ADMIN_TOKEN",
        "ZITI_PWD",
        "ZROK2_DB_PASSWORD",
        "RABBITMQ_PASSWORD",
        "ZROK2_FRONTEND_PORT",
        "ZITI_CTRL_PORT",
        "ZITI_ROUTER_PORT",
        "ZROK2_NAMESPACE_TOKEN",
        "CONTAINER_NAME",
        "FRONTEND_CONTAINER_NAME",
        "ZROK_INIT_CONTAINER_NAME",
        "ZITI_CONTROLLER_CONTAINER_NAME",
        "ZITI_ROUTER_INIT_CONTAINER_NAME",
        "ZITI_ROUTER_CONTAINER_NAME",
        "POSTGRES_CONTAINER_NAME",
        "RABBITMQ_CONTAINER_NAME",
    }

    assert fields["ZROK2_DNS_ZONE"]["required"] is True
    assert "default" not in fields["ZROK2_DNS_ZONE"]
    zone_re = re.compile(fields["ZROK2_DNS_ZONE"]["regex"])
    assert zone_re.match("zrok.example.com")
    assert zone_re.match("share.sub.example.org")
    assert not zone_re.match("https://zrok.example.com")
    assert not zone_re.match("*.zrok.example.com")
    assert not zone_re.match("zrok.example.com.")

    for secret_var, min_len in (
        ("ZROK2_ADMIN_TOKEN", 32),
        ("ZITI_PWD", 24),
        ("ZROK2_DB_PASSWORD", 24),
        ("RABBITMQ_PASSWORD", 24),
    ):
        assert fields[secret_var]["type"] == "random"
        assert fields[secret_var]["min"] >= min_len
        assert fields[secret_var]["required"] is True

    assert fields["ZROK2_FRONTEND_PORT"]["type"] == "number"
    assert fields["ZROK2_FRONTEND_PORT"]["default"] == 8088
    assert fields["ZITI_CTRL_PORT"]["default"] == 1280
    assert fields["ZITI_ROUTER_PORT"]["default"] == 3022
    assert fields["ZROK2_NAMESPACE_TOKEN"]["default"] == "public"


def test_zrok_compose_stack_networking_and_generated_yaml(repo_root, get_app_config, get_app_compose):
    config = get_app_config("zrok")
    compose = get_app_compose("zrok")
    services = compose["services"]

    expected_services = {
        "ziti-controller",
        "ziti-router-init",
        "ziti-router",
        "postgresql",
        "rabbitmq",
        "zrok2-init",
        "zrok2-controller",
        "zrok2-frontend",
    }
    assert set(services.keys()) == expected_services
    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    for svc_name, svc in services.items():
        assert svc["networks"] == ["tipi_main_network"], f"{svc_name} must attach strictly to tipi_main_network"
        assert "network_mode" not in svc

    # Official pinned multi-arch images matching config.json
    assert services["ziti-controller"]["image"] == "openziti/ziti-controller:2.0.9"
    assert services["ziti-router-init"]["image"] == "openziti/ziti-controller:2.0.9"
    assert services["ziti-router"]["image"] == "openziti/ziti-router:2.0.9"
    assert services["postgresql"]["image"] == "postgres:19.0-alpine"
    assert services["postgresql"]["volumes"] == ["${APP_DATA_DIR}/data/postgres:/var/lib/postgresql"]
    assert services["rabbitmq"]["image"] == "rabbitmq:3.13-management-alpine"
    assert services["zrok2-init"]["image"] == f"openziti/zrok2:{config['version']}"
    assert services["zrok2-controller"]["image"] == f"openziti/zrok2:{config['version']}"
    assert services["zrok2-frontend"]["image"] == f"openziti/zrok2:{config['version']}"

    # Main service & host port bindings (no collision with termix:8080)
    ctrl = services["zrok2-controller"]
    assert ctrl["x-runtipi"] == {"is_main": True, "internal_port": 18080}
    assert [str(p) for p in ctrl["ports"]] == ["${APP_PORT}:18080"]
    assert ctrl["depends_on"] == {"zrok2-init": {"condition": "service_completed_successfully"}}
    assert ctrl["healthcheck"]["test"] == ["CMD", "curl", "-sf", "http://127.0.0.1:18080/api/v1/version"]

    fe = services["zrok2-frontend"]
    assert [str(p) for p in fe["ports"]] == ["${ZROK2_FRONTEND_PORT:-8088}:8080"]
    assert fe["depends_on"] == {
        "zrok2-controller": {"condition": "service_healthy"},
        "ziti-router": {"condition": "service_healthy"},
    }
    assert fe["environment"]["ZROK2_API_ENDPOINT"] == "http://${CONTAINER_NAME:-zrok-controller}:18080"
    assert "${APP_DATA_DIR}/data/zrok2:/var/lib/zrok2:ro" in [str(v) for v in fe["volumes"]]

    # OpenZiti controller permission fix, fd 3 setup, dual DNS SANs, and non-root drop to ziggy (2171)
    zc = services["ziti-controller"]
    zc_script = zc["entrypoint"][2]
    assert "chown -R 2171:2171 /ziti-controller" in zc_script
    assert "setpriv --reuid=2171 --regid=2171 --clear-groups" in zc_script
    assert "exec 3>/dev/null" in zc_script
    assert "source /bootstrap.bash" in zc_script
    assert '--dns "localhost,$ZITI_CTRL_ADVERTISED_ADDRESS,$ZITI_INTERNAL_HOSTNAME"' in zc_script
    assert "export ZITI_AUTO_RENEW_CERTS=false" in zc_script
    assert "exec /entrypoint.bash run config.yml" in zc_script
    assert zc["environment"]["ZITI_CTRL_ADVERTISED_ADDRESS"] == "ziti.${ZROK2_DNS_ZONE}"
    assert zc["environment"]["ZITI_INTERNAL_HOSTNAME"] == "${ZITI_CONTROLLER_CONTAINER_NAME:-zrok-ziti-controller}"
    assert [str(p) for p in zc["ports"]] == ["${ZITI_CTRL_PORT:-1280}:${ZITI_CTRL_PORT:-1280}"]

    # Router init connects by internal container name and fixes ownership for ziggy (2171)
    zri = services["ziti-router-init"]
    assert zri["restart"] == "no"
    assert zri["depends_on"] == {"ziti-controller": {"condition": "service_healthy"}}
    assert zri["environment"]["ZITI_CTRL_HOST"] == "${ZITI_CONTROLLER_CONTAINER_NAME:-zrok-ziti-controller}"
    zri_script = zri["entrypoint"][2]
    assert "chown -R 2171:2171 /ziti-router" in zri_script
    assert zri_script.count("chown -R 2171:2171 /ziti-router") == 2

    # Router waits for enrollment init and exposes port 3022
    zr = services["ziti-router"]
    assert zr["depends_on"] == {"ziti-router-init": {"condition": "service_completed_successfully"}}
    assert zr["environment"]["ZITI_ROUTER_ADVERTISED_ADDRESS"] == "router.${ZROK2_DNS_ZONE}"
    assert [str(p) for p in zr["ports"]] == ["${ZITI_ROUTER_PORT:-3022}:${ZITI_ROUTER_PORT:-3022}"]

    # Authenticated RabbitMQ (no guest:guest on shared tipi_main_network)
    rmq = services["rabbitmq"]
    assert rmq["environment"]["RABBITMQ_DEFAULT_USER"] == "zrok2"
    assert rmq["environment"]["RABBITMQ_DEFAULT_PASS"] == "${RABBITMQ_PASSWORD}"
    assert rmq["healthcheck"]["test"] == ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
    assert "ports" not in rmq

    # PostgreSQL healthcheck & no host port exposure
    pg = services["postgresql"]
    assert pg["healthcheck"]["test"] == ["CMD-SHELL", "pg_isready -U zrok2 -d zrok2"]
    assert "ports" not in pg

    # zrok2-init targets container names, keeps endpoint: unindented for sed, and emits valid YAML
    zi = services["zrok2-init"]
    assert zi["restart"] == "no"
    assert zi["user"] == "0:0"
    assert zi["depends_on"] == {
        "ziti-controller": {"condition": "service_healthy"},
        "postgresql": {"condition": "service_healthy"},
        "rabbitmq": {"condition": "service_healthy"},
    }
    assert zi["environment"]["POSTGRES_HOST"] == "${POSTGRES_CONTAINER_NAME:-zrok-postgres}"
    assert zi["environment"]["POSTGRES_PORT"] == "5432"
    assert zi["environment"]["RABBITMQ_HOST"] == "${RABBITMQ_CONTAINER_NAME:-zrok-rabbitmq}"
    assert zi["environment"]["RABBITMQ_PORT"] == "5672"
    assert zi["environment"]["ZITI_CTRL_HOST"] == "${ZITI_CONTROLLER_CONTAINER_NAME:-zrok-ziti-controller}"

    zi_script = zi["entrypoint"][2]
    assert "source /usr/local/bin/zrok2-bootstrap" in zi_script
    assert 'export ZROK2_AMQP_URL="amqp://zrok2:$RABBITMQ_PASSWORD@$RABBITMQ_HOST:$RABBITMQ_PORT"' in zi_script
    assert 'STORE_PATH="host=$POSTGRES_HOST port=$POSTGRES_PORT user=zrok2 password=$ZROK2_DB_PASSWORD dbname=zrok2 sslmode=disable"' in zi_script
    assert 'export ZITI_API_ENDPOINT="https://$ZITI_CTRL_HOST:$ZITI_CTRL_PORT"' in zi_script
    assert "guest:guest" not in zi_script
    assert "chown -R 2171:2171 /var/lib/zrok2" in zi_script

    sample_env = {
        "ZROK2_ADMIN_TOKEN": "admin-secret-token",
        "ZROK2_PORT": "18080",
        "STORE_PATH": "host=my-zrok-pg port=5432 user=zrok2 password=dbpass dbname=zrok2 sslmode=disable",
        "ZITI_API_ENDPOINT": "https://my-ziti-ctrl:1280",
        "ZITI_ADMIN_USER": "admin",
        "ZITI_ADMIN_PASSWORD": "zitipassword",
        "ZROK2_DNS_ZONE": "zrok.example.com",
        "FRONTEND_TOKEN": "fe-token-123",
        "ZROK2_AMQP_URL": "amqp://zrok2:rmqpass@my-zrok-rmq:5672",
        "CONFIG_DIR": "/var/lib/zrok2/config",
    }

    ctrl_tpl = _extract_heredoc(zi_script, '"$CTRL_CONFIG"', "CTRLEOF")
    assert "\nendpoint:\n" in ctrl_tpl
    ctrl_cfg = yaml.safe_load(_expand_shell_vars(ctrl_tpl, sample_env))
    assert ctrl_cfg["v"] == 4
    assert ctrl_cfg["endpoint"] == {"host": "0.0.0.0", "port": 18080}
    assert ctrl_cfg["store"]["type"] == "postgres"
    assert "host=my-zrok-pg " in ctrl_cfg["store"]["path"]
    assert ctrl_cfg["ziti"]["api_endpoint"] == "https://my-ziti-ctrl:1280"

    fe_matches = re.findall(r'cat > "\$FRONTEND_CONFIG" <<FEEOF\n(.*?)\nFEEOF', zi_script, re.DOTALL)
    assert len(fe_matches) == 2
    fe_init_cfg = yaml.safe_load(_expand_shell_vars(fe_matches[0], sample_env))
    assert fe_init_cfg == {"v": 4, "host_match": "zrok.example.com", "address": "0.0.0.0:8080"}
    fe_full_cfg = yaml.safe_load(_expand_shell_vars(fe_matches[1], sample_env))
    assert fe_full_cfg["v"] == 1
    assert fe_full_cfg["frontend_token"] == "fe-token-123"
    assert fe_full_cfg["bind_address"] == "0.0.0.0:8080"
    assert fe_full_cfg["host_match"] == "zrok.example.com"
    assert fe_full_cfg["amqp_subscriber"]["url"] == "amqp://zrok2:rmqpass@my-zrok-rmq:5672"
    assert fe_full_cfg["controller"] == {
        "identity_path": "/var/lib/zrok2/config/public.json",
        "service_name": "dynamicProxyController",
    }

    assert not (repo_root / "packages" / "zrok").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-zrok.yml").exists()


def test_zrok_logo_is_official_square_jpg(apps_dir):
    logo_path = apps_dir / "zrok" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "zrok logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        # Verify deep indigo background and neon lime Z emblem
        r, g, b = img.getpixel((10, 10))
        assert r < 40 and g < 30 and b > 30
        er, eg, eb = img.getpixel((256, 150))
        assert er > 100 and eg > 200 and eb < 40
