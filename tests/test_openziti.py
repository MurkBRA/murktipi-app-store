import re
from PIL import Image


def test_openziti_config_fields_and_metadata(get_app_config):
    config = get_app_config("openziti")
    assert config["id"] == "openziti"
    assert config["name"] == "OpenZiti"
    assert config["port"] == 1280
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is False
    assert config["version"] == "2.0.9"
    assert re.match(r"^\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/openziti/ziti"
    assert config["website"] == "https://openziti.io"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "ZITI_CTRL_ADVERTISED_ADDRESS",
        "ZITI_ROUTER_ADVERTISED_ADDRESS",
        "ZITI_PWD",
        "ZITI_ROUTER_PORT",
        "ZITI_ROUTER_NAME",
        "ZITI_ROUTER_MODE",
        "ZITI_CLUSTER_TRUST_DOMAIN",
        "ZITI_CLUSTER_NODE_NAME",
        "CONTAINER_NAME",
        "ROUTER_INIT_CONTAINER_NAME",
        "ROUTER_CONTAINER_NAME",
    }

    for addr_var in ("ZITI_CTRL_ADVERTISED_ADDRESS", "ZITI_ROUTER_ADVERTISED_ADDRESS"):
        field = fields[addr_var]
        assert field["required"] is True
        assert "default" not in field
        addr_re = re.compile(field["regex"])
        assert addr_re.match("ziti.example.com")
        assert addr_re.match("ctrl.127.21.71.0.sslip.io")
        assert addr_re.match("192.168.1.50")
        assert addr_re.match("203.0.113.10")
        assert not addr_re.match("https://ziti.example.com")
        assert not addr_re.match("ziti.example.com:1280")
        assert not addr_re.match("*.ziti.example.com")
        assert not addr_re.match("ziti.example.com.")
        assert not addr_re.match("999.999.999.999")
        assert not addr_re.match("localhost")

    assert fields["ZITI_PWD"]["type"] == "random"
    assert fields["ZITI_PWD"]["min"] >= 24
    assert fields["ZITI_PWD"]["required"] is True

    assert fields["ZITI_ROUTER_PORT"]["type"] == "number"
    assert fields["ZITI_ROUTER_PORT"]["default"] == 3022
    assert fields["ZITI_ROUTER_NAME"]["default"] == "ziti-router"
    assert fields["ZITI_CLUSTER_TRUST_DOMAIN"]["default"] == "ziti"
    assert fields["ZITI_CLUSTER_NODE_NAME"]["default"] == "ziti-ctrl"

    mode_field = fields["ZITI_ROUTER_MODE"]
    assert mode_field["default"] == "host"
    assert [opt["value"] for opt in mode_field["options"]] == ["host", "none"]


def test_openziti_compose_stack_networking_and_san_scripts(repo_root, get_app_config, get_app_compose):
    config = get_app_config("openziti")
    compose = get_app_compose("openziti")
    services = compose["services"]
    version = config["version"]

    assert set(services.keys()) == {"ziti-controller", "ziti-router-init", "ziti-router"}
    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    for svc_name, svc in services.items():
        assert svc["networks"] == ["tipi_main_network"], f"{svc_name} must attach strictly to tipi_main_network"
        assert "network_mode" not in svc

    assert services["ziti-controller"]["image"] == f"openziti/ziti-controller:{version}"
    assert services["ziti-router-init"]["image"] == f"openziti/ziti-controller:{version}"
    assert services["ziti-router"]["image"] == f"openziti/ziti-router:{version}"

    # Main controller service: embedded ZAC enabled, matching APP_PORT bind/advertise, non-root drop to 2171
    ctrl = services["ziti-controller"]
    assert ctrl["x-runtipi"] == {"is_main": True, "internal_port": 1280}
    assert [str(p) for p in ctrl["ports"]] == ["${APP_PORT}:${APP_PORT}"]
    assert ctrl["environment"]["ZITI_BOOTSTRAP_CONSOLE"] == "true"
    assert ctrl["environment"]["ZITI_BOOTSTRAP_CLUSTER"] == "true"
    assert ctrl["environment"]["ZITI_CTRL_ADVERTISED_PORT"] == "${APP_PORT}"
    assert ctrl["environment"]["ZITI_CTRL_ADVERTISED_ADDRESS"] == "${ZITI_CTRL_ADVERTISED_ADDRESS}"
    assert ctrl["environment"]["ZITI_INTERNAL_HOSTNAME"] == "${CONTAINER_NAME:-openziti-controller}"
    assert ctrl["environment"]["ZITI_CLUSTER_TRUST_DOMAIN"] == "${ZITI_CLUSTER_TRUST_DOMAIN:-ziti}"
    assert ctrl["environment"]["ZITI_CLUSTER_NODE_NAME"] == "${ZITI_CLUSTER_NODE_NAME:-ziti-ctrl}"
    assert ctrl["healthcheck"]["test"] == ["CMD", "ziti", "agent", "stats"]
    assert "${APP_DATA_DIR}/data/ziti-controller:/ziti-controller" in [str(v) for v in ctrl["volumes"]]

    ctrl_script = ctrl["entrypoint"][2]
    assert "chown -R 2171:2171 /ziti-controller" in ctrl_script
    assert "setpriv --reuid=2171 --regid=2171 --clear-groups" in ctrl_script
    assert "exec 3>/dev/null" in ctrl_script
    assert "source /bootstrap.bash" in ctrl_script
    assert '_dns_sans="localhost,$$ZITI_INTERNAL_HOSTNAME"' in ctrl_script
    assert '_ip_sans="127.0.0.1,::1"' in ctrl_script
    assert '_ip_sans+=",$$ZITI_CTRL_ADVERTISED_ADDRESS"' in ctrl_script
    assert '_dns_sans+=",$$ZITI_CTRL_ADVERTISED_ADDRESS"' in ctrl_script
    assert "ziti pki create server" in ctrl_script
    assert "ziti pki create client" in ctrl_script
    assert "export ZITI_AUTO_RENEW_CERTS=false" in ctrl_script
    assert "exec /entrypoint.bash run config.yml" in ctrl_script

    # Router init: internal container name endpoint, exact match check, .cert detection, chown 2171
    ri = services["ziti-router-init"]
    assert ri["restart"] == "no"
    assert ri["depends_on"] == {"ziti-controller": {"condition": "service_healthy"}}
    assert ri["environment"]["ZITI_CTRL_HOST"] == "${CONTAINER_NAME:-openziti-controller}"
    assert ri["environment"]["ZITI_CTRL_PORT"] == "${APP_PORT}"
    assert ri["environment"]["ZITI_ROUTER_NAME"] == "${ZITI_ROUTER_NAME:-ziti-router}"
    ri_script = ri["entrypoint"][2]
    assert "/ziti-router/$$ZITI_ROUTER_NAME.cert" in ri_script
    assert 'grep -Fq "| $$ZITI_ROUTER_NAME "' in ri_script
    assert ri_script.count("chown -R 2171:2171 /ziti-router") == 2
    assert "--tunneler-enabled" in ri_script

    # Edge router: IPv4 IP SAN override, dynamic enroll JWT matching ZITI_ROUTER_NAME, host/none mode
    rt = services["ziti-router"]
    assert rt["depends_on"] == {"ziti-router-init": {"condition": "service_completed_successfully"}}
    assert [str(p) for p in rt["ports"]] == ["${ZITI_ROUTER_PORT:-3022}:${ZITI_ROUTER_PORT:-3022}"]
    assert rt["environment"]["ZITI_CTRL_ADVERTISED_PORT"] == "${APP_PORT}"
    assert rt["environment"]["ZITI_ROUTER_NAME"] == "${ZITI_ROUTER_NAME:-ziti-router}"
    assert rt["environment"]["ZITI_ROUTER_MODE"] == "${ZITI_ROUTER_MODE:-host}"
    assert rt["environment"]["ZITI_ENROLL_TOKEN"] == "/ziti-router/${ZITI_ROUTER_NAME:-ziti-router}.jwt"
    assert rt["healthcheck"]["test"] == ["CMD", "ziti", "agent", "stats"]
    rt_script = rt["entrypoint"][2]
    assert 'export ZITI_ROUTER_IP_OVERRIDE="$$ZITI_ROUTER_ADVERTISED_ADDRESS"' in rt_script
    assert "exec /entrypoint.bash run config.yml" in rt_script

    # Ensure no unescaped single-$ shell variable remains in any entrypoint script
    for svc_name, script in (("ziti-controller", ctrl_script), ("ziti-router-init", ri_script), ("ziti-router", rt_script)):
        unescaped = re.findall(r"(?<!\$)\$(?!\$)", script)
        assert not unescaped, f"Service '{svc_name}' entrypoint contains unescaped single '$' characters"

    assert not (repo_root / "packages" / "openziti").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-openziti.yml").exists()


def test_openziti_logo_is_official_square_jpg(apps_dir):
    logo_path = apps_dir / "openziti" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "openziti logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        # Verify clean white corners around the official circular emblem
        r, g, b = img.getpixel((10, 10))
        assert r > 245 and g > 245 and b > 245
        # Verify top-left ring accent (pink/magenta-red #fc0147) and bottom-right ring accent (blue #0068f9)
        pixels = list(img.getdata())
        has_red_accent = any(pr > 200 and pg < 80 and pb > 40 and pb < 150 for pr, pg, pb in pixels)
        has_blue_accent = any(pr < 80 and pg > 60 and pg < 160 and pb > 200 for pr, pg, pb in pixels)
        assert has_red_accent and has_blue_accent
