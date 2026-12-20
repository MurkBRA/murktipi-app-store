import re
import yaml
from PIL import Image


def test_nebula_config_fields_and_metadata(get_app_config):
    config = get_app_config("nebula")
    assert config["id"] == "nebula"
    assert config["name"] == "Nebula"
    assert config["port"] == 4242
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is False
    assert config["version"] == "1.12.0"
    assert config["version"] != "latest"
    assert config["tipi_version"] >= 1
    assert set(config["categories"]) == {"network", "security", "utilities"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/slackhq/nebula"
    assert config["website"] == "https://nebula.defined.net"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {"CONTAINER_NAME"}
    assert fields["CONTAINER_NAME"]["required"] is False
    assert fields["CONTAINER_NAME"]["default"] == "nebula"
    assert fields["CONTAINER_NAME"]["placeholder"] == "nebula"


def test_nebula_compose_official_hardened_udp_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("nebula")
    compose = get_app_compose("nebula")
    services = compose["services"]

    assert list(services.keys()) == ["nebula"]
    nb = services["nebula"]
    assert nb.get("image") == f"nebulaoss/nebula:{config['version']}"
    assert nb.get("container_name") == "${CONTAINER_NAME:-nebula}"
    assert nb.get("restart") == "unless-stopped"
    assert nb.get("read_only") is True
    assert nb.get("security_opt") == ["no-new-privileges:true"]
    assert nb.get("cap_add") == ["NET_ADMIN"]
    assert nb.get("devices") == ["/dev/net/tun:/dev/net/tun"]
    assert nb.get("tmpfs") == ["/var/run/nebula:mode=0755,uid=0,gid=0"]
    assert nb.get("command") == ["-config", "/config/config.yml"]
    assert "depends_on" not in nb

    assert [str(p) for p in nb.get("ports", [])] == ["${APP_PORT}:4242/udp"]
    assert nb.get("x-runtipi", {}).get("is_main") is True
    assert nb.get("x-runtipi", {}).get("internal_port") == 4242

    volumes = [str(v) for v in nb.get("volumes", [])]
    assert volumes == ["${APP_DATA_DIR}/data/config:/config"]

    env = [str(e) for e in nb.get("environment", [])]
    assert env == ["TZ=${TZ}"]

    assert nb.get("healthcheck", {}).get("test") == [
        "CMD",
        "/nebula",
        "ctl",
        "-config",
        "/config/config.yml",
        "version",
    ]
    assert nb.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "nebula").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-nebula.yml").exists()


def test_nebula_description_yaml_example_is_valid(apps_dir):
    desc_text = (apps_dir / "nebula" / "metadata" / "description.md").read_text(encoding="utf-8")
    m = re.search(r"```yaml\n(.*?)\n```", desc_text, re.DOTALL)
    assert m, "Missing YAML config example in nebula/metadata/description.md"
    cfg = yaml.safe_load(m.group(1))
    assert cfg["pki"] == {
        "ca": "/config/ca.crt",
        "cert": "/config/host.crt",
        "key": "/config/host.key",
    }
    assert cfg["lighthouse"]["am_lighthouse"] is True
    assert cfg["lighthouse"]["hosts"] == []
    assert cfg["listen"]["host"] == "0.0.0.0"
    assert cfg["listen"]["port"] == 4242
    assert cfg["tun"]["dev"] == "nebula1"
    assert "outbound" in cfg["firewall"] and "inbound" in cfg["firewall"]
    assert "-networks" in desc_text
    assert "nebula ctl -config /config/config.yml list-hostmap" in desc_text


def test_nebula_logo_is_square_official_purple_jpg(apps_dir):
    logo_path = apps_dir / "nebula" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "nebula logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        # Verify white background corners
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
        # Verify official Nebula purple (#5E22DD) pixels exist
        purple_pixels = sum(
            1
            for px in img.getdata()
            if 75 <= px[0] <= 115 and 15 <= px[1] <= 55 and 200 <= px[2] <= 240
        )
        assert purple_pixels > 5000, f"Expected official Nebula purple mark pixels, got {purple_pixels}"
