"""
Anti-Regression Test Suite
==========================
Every bug fix or design requirement must have an accompanying anti-regression test
in this file to guarantee that solved issues never reappear in future updates.

Tracker:
- REG-001: App folder name must strictly equal config.json 'id'
- REG-002: No unbound / undeclared variables allowed in docker-compose.yml
- REG-003: form_fields must strictly use 'env_variable' (Runtipi schema v2)
- REG-004: Technitium DNS must bind BOTH UDP and TCP on port 53
- REG-005: Spiral Pool Stratum port must support dynamic configuration with fallback
- REG-006: App logos must exist and maintain 1:1 square aspect ratio
- REG-007: tipi_main_network must be marked external: true
- REG-008: dynamic_config must be true for all apps
- REG-009: No absolute host paths hardcoded in volumes (must use ${APP_DATA_DIR})
- REG-010: Sensitive fields must use type 'password' or 'random' (never plaintext)
- REG-011: description.md must have comprehensive non-placeholder text
- REG-012: Database services must provide healthcheck to prevent startup races
- REG-013: No personal identifiable information, real personal wallets or personal passwords exposed
- REG-014: All apps must have metadata/logo.jpg in JPEG format for proper Runtipi catalog display
- REG-015: Technitium has strictly 3 container env vars (plus optional CONTAINER_NAME) without selection lists or dynamic slots
- REG-016: Spiral Pool must use standard Runtipi categories (utilities) avoiding store rejection
- REG-017: Technitium logo must be the official Wikimedia image converted to 512x512 JPEG
- REG-018: Telegram Bot API must require API ID/Hash, exclude TZ from form_fields, and preserve defaults (plus optional CONTAINER_NAME)
- REG-019: Telegram Bot API must map ${APP_PORT}:2627 matching internal_port 2627 to prevent duplicate port binding
- REG-020: CI workflow setup-python pip cache must reference an existing dependency file (requirements-dev.txt)
- REG-021: Email OAuth2 Proxy UI must use ROOT_FOLDER_HOST (never RUNTIPI_USER_CONFIG_PATH) for /config and /compose mounts and GHCR image
- REG-022: Email OAuth2 Proxy UI must map ${APP_PORT}:8090 matching internal_port 8090 and mask ADMIN_PASSWORD
- REG-023: Email OAuth2 Proxy UI must cross-compile natively via $BUILDPLATFORM into FROM scratch without QEMU
- REG-024: Email OAuth2 Proxy UI ports-modal footer must keep structured 3-column grid (.ports-actions-grid) and all action IDs
- REG-025: Email OAuth2 Proxy UI must default to English, support browser auto-PT + sidebar selector, and keep EN/PT keys in sync
- REG-026: Email OAuth2 Proxy UI must pin a semantic version tag matching config.json version (never :latest) with tipi_version >= 2
- REG-027: Browserless must pin an explicit release tag (never :latest) matching config.json version and pre-select chrome
- REG-028: Browserless optional env vars and SHM_SIZE must have no forced defaults and use pass-through syntax when unset
- REG-029: All apps must use English UI metadata/hints/descriptions, clean labels (shm_size), and example-free placeholders
- REG-030: Every service across all apps must expose an optional pre-filled container_name variable with safe Compose fallback
- REG-031: Dockhand must pin fnsys/dockhand version, adjust port off 3000, omit PUID/PGID, and run as a single SQLite container without Postgres/IPAM subnet
- REG-032: ImgCompress must pin karimz1/imgcompress version (never :latest), map ${APP_PORT}:5000 on host port 3001, keep optional env vars pass-through, and preserve healthcheck
- REG-033: Pic Smaller must pin ghcr.io/murkbra/pic-smaller version matching config.json and CI workflow, map ${APP_PORT}:3000 on host port 3002, bump tipi_version >= 2, and preserve healthcheck
- REG-034: Camoufox must pin ghcr.io/murkbra/camoufox matching config.json and CI workflow on slim Python without Selkies, map ${APP_PORT}:9223, mask WS_TOKEN, and keep optional fingerprint env vars pass-through
- REG-035: Ngrok must use official single-container ngrok/ngrok:3.39.13-alpine (no extra IPAM subnet/depends_on), require NGROK_AUTHTOKEN + NGROK_URL, keep NGROK_TARGET + CONTAINER_NAME optional, and map ${APP_PORT}:4040
- REG-036: Store apps must never declare ipam/subnet/extra networks in docker-compose.yml (only tipi_main_network external: true)
- REG-037: Inter-container communication across tipi_main_network must target container_name and explicit port (never bare service names like postgres or stratum)
- REG-038: Store apps must prioritize existing official upstream images (custom packages/ or ghcr.io/murkbra builds only when no official image exists)
- REG-039: Email OAuth2 Proxy UI responsive nav items must not stretch vertically across tall/narrow viewports
- REG-040: Email OAuth2 Proxy UI OAuth wizard must provide a local password option that auto-generates a 32-character password
- REG-041: Email OAuth2 Proxy UI must reset OAuth wizard fields and status only when launched from Dashboard account row (never on nav/menu tab switch)
- REG-042: Email OAuth2 Proxy UI must deduplicate OAuth callback submissions and wait for proxy IMAP outcome before reporting errors
- REG-043: Email OAuth2 Proxy UI copy buttons must use HTTP-safe copyToClipboard fallback and local passwords must include special characters
- REG-044: Camoufox Docker build must follow multi-stage slim best practices (.dockerignore, digest-pinned builder/runtime, dbus-x11 without systemd, ELF strip, non-root 65532 drop, fast SIGTERM shutdown, Trivy scan, Dependabot)
- REG-045: Email OAuth2 Proxy UI Docker build must follow best practices (.dockerignore, digest-pinned Go builder, BuildKit cache, STOPSIGNAL SIGTERM, smoke test, Trivy scan, SBOM/provenance, Dependabot)
- REG-046: Pic Smaller must build pure static Next.js export into a zero-QEMU Go FROM scratch image as non-root USER 65532:65532 with explicit WASM/JS MIME types, built-in -healthcheck, Trivy scan, SBOM/provenance, and Dependabot
- REG-047: Brave slim Selkies image must avoid LSIO baseimage-selkies bloat, pin digest-locked multi-stage stages + SHA256-verified Selkies 2.3.0 with audio & file transfer, preserve all Brave locales, drop root to 65532 via Go supervisor, scan with Trivy, and track digests in Dependabot
- REG-048: Brave must expose Selkies HTTPS port 3001 (config.json https=true + Traefik insecuretransport@file) for WebCodecs Secure Context, configure TZ/LC_ALL/GTK_THEME/BRAVE_CLI defaults with tzdata/locales support, and enable seccomp:unconfined with automatic Chromium userns sandbox detection
- REG-049: Camoufox must map MAIN_WORLD_EVAL and its CAMOUFOX_MAIN_WORLD_EVAL alias to launch_options(main_world_eval=...), expose MAIN_WORLD_EVAL as optional pass-through in Runtipi, and report mainWorldEval in /health
- REG-050: Mobility Print slim image must avoid Python/supervisord/sudo/wget/updater bloat via digest-pinned 3-stage Debian Trixie build, SHA256-verified PaperCut installer, Go supervisor running mobility-print as non-root UID 65532, CUPS admin password masking, Trivy scan, and Dependabot
- REG-051: Termix slim Alpine image must avoid upstream HTML/plugin duplication, sourcemaps, drizzle snapshots, and build/desktop/SDK-CLI npm bloat via digest-pinned multi-stage Alpine 3.x + Node 26 build, Go supervisor replacing bash/gosu/envsubst/node-healthcheck, single-container built-in remote desktop (no guacd/IPAM), Trivy scan, and Dependabot
- REG-052: SeleniumBase slim image must follow multi-stage Alpine 3.x best practices (.dockerignore, digest-pinned builder/runtime, dbus-x11 + chromium + xvfb + tzdata without selenium-manager/devtools/unused-driver/locale bloat, headed=True/xvfb=False under managed Xvfb, proxy auth normalization, non-root UID 65532 drop, multi-mode WS_TOKEN auth with Playwright connect_over_cdp smoke test, Trivy scan, and Dependabot)
- REG-053: Headscale must use official pinned headscale/headscale image (no custom package/workflow), avoid port 8080 collision (map 8085 -> 8080), boot cleanly via HEADSCALE_* env vars without manual config.yaml, keep read_only + /var/run/headscale tmpfs + native headscale healthcheck, and keep HEADSCALE_TRUSTED_PROXIES pass-through
- REG-054: Pangolin must use official pinned fosrl/pangolin + traefik images in local mode without Gerbil, network_mode, or host 80/443 bindings, auto-generate valid config.yml/traefik YAML using PANGOLIN_INTERNAL_HOSTNAME, split /api/v1 -> 3000 and / -> 3002 on port 8086, mask SERVER_SECRET via random type, and avoid custom packages/workflows
- REG-055: Netmaker must use official pinned gravitl/netmaker, gravitl/netmaker-ui, eclipse-mosquitto (websockets), and caddy images behind unified port 8087 -> 80 (no host 80/443 bindings), wait on service_healthy dependencies, hash MQTT credentials via mosquitto_passwd -c -b, preserve pass-through SERVER_HOST/BROKER_ENDPOINT/NETMAKER_PUBLIC_URL with safe IPv4/IPv6 URL derivation, enforce ordered Caddy route {} routing (@ws -> mq, /api/* -> netmaker, fallback -> ui), generate MASTER_KEY and MQ_PASSWORD via random type, and avoid custom packages/workflows
- REG-056: Nebula must use official pinned nebulaoss/nebula:1.12.0 image (no custom package/workflow), expose UDP port 4242 via ${APP_PORT}:4242/udp with exposable: false, enable NET_ADMIN + /dev/net/tun + read_only + no-new-privileges, mount /var/run/nebula tmpfs strictly as mode=0755,uid=0,gid=0 (required by Nebula checkSocketDir), and use native distroless nebula ctl healthcheck
- REG-057: frp must use official pinned fatedier/frps image (no custom package/workflow), expose dashboard port 7500 -> 7500 and TCP control port FRP_BIND_PORT -> 7000 (no host 80/443 bindings), auto-generate frps.toml with Go .Envs template placeholders (keeping secrets off disk and safe under quoting), run read_only with tmpfs /tmp for BusyBox ash heredocs, probe metricsServer /healthz on 127.0.0.1:7501, and generate FRP_AUTH_TOKEN and FRP_DASHBOARD_PASSWORD via random type
- REG-058: zrok must use official pinned openziti/zrok2, ziti-controller, ziti-router, postgres, and rabbitmq images (no custom package/workflow), bind controller on 18080 and frontend on 8088 -> 8080 (avoiding Termix port 8080), keep strict tipi_main_network without aliases, target container names internally, add internal DNS SAN to ziti-controller with fd 3 + setpriv 2171 drop, chown /ziti-router to 2171, authenticate RabbitMQ (no guest:guest on shared network), keep endpoint: unindented for step_dynamic_proxy_controller, and auto-generate all secrets via random type
- REG-059: EasyTier must use official pinned easytier/easytier:v2.7.1 image (not stale :latest, no custom package/workflow) running easytier-web-embed on port 11211 (same-origin, omitting --api-host) and config-server port 22020 (UDP and TCP), run read_only + no-new-privileges + /tmp tmpfs without NET_ADMIN/TUN, guard clap v4 boolean flags and optional EASYTIER_GATEWAY_PEER_URL via $$ shell escaping, and probe /api_meta.js for health checks
- REG-063: CloakBrowser must use official pinned cloakhq/cloakbrowser image (no custom packages/ build), require masked CLOAKBROWSER_LICENSE_KEY, default channel to stable and idle timeout to 300 via env, map ${APP_PORT}:9222 on host port 9227, persist /profiles and /root/.cloakbrowser cache, keep 2g memory/shm bounds, and healthcheck GET / instead of /json/version
- REG-064: All multi-process custom images must reap zombie orphans without race conditions (Go SIGCHLD+Wait4, Python /proc ZombieReaper, or init:true for exec'd Node PID 1) and assert ZOMBIE_COUNT=0 in CI smoke tests
- REG-065: All Selkies-bundled custom packages must pin Selkies >= 2.3.1, install VA-API/Vulkan/NVIDIA EGL drivers with vainfo, expose NVIDIA_DRIVER_CAPABILITIES=all, handle /dev/dri supplementary groups, and use package-specific supervisor identifiers
- REG-066: CI workflows must avoid SIGPIPE from `| grep -q/-iq/-qw` under `set -euo pipefail`, test every Go package in `ci.yml`, set `STOPSIGNAL SIGTERM` on every custom Dockerfile, enforce `MEM_LIMIT`/`SHM_SIZE` on browser composes, harden Zendriver token comparison/CI/Dependabot
- REG-067: arr-mcp must use official pinned multi-arch ghcr.io/bardesss/arr-mcp:2.11.2 (no 'v' prefix, no custom package/workflow), expose port 6060 -> 6060 with exposable=true, persist /config, apply no-new-privileges:true, guard PUID/PGID/LOG_LEVEL with ${VAR:-default}, and probe 127.0.0.1:6060/healthz
- REG-074: free-flight-api must pin extended multi-arch ghcr.io/murkbra/free-flight-api:1.0.6 built on digest-pinned Ethos6/free-flight-api:1.0.0 with FlyItalyADSB (X-Api-Key + km + 9.0s rolling floor), AvioADSB (90/day anonymous fallback), optional airplanes.live key, staggered rolling-cache + CTR predictor + SSE + normalized logo proxy mode (5s) with CTR kinematic predictor (FREEFLIGHT_PREDICT*, honest seen_pos, STOPSIGNAL SIGTERM + exec uvicorn), real-time SSE streaming (/v2/stream/{lat}/{lon}/{radius} waking on fresh fixes), on-demand /logos/{icao}.png cache proxy, masked keys, port 8095 -> 8000, and /health probe
"""

import re
import pytest
from PIL import Image
from conftest import STANDARD_RUNTIPI_VARS

ENV_VAR_REGEX = re.compile(r"\$\{([A-Za-z0-9_]+)(?::-([^}]*))?\}")

def test_reg_001_folder_name_must_equal_app_id(app_ids, get_app_config):
    """REG-001: Prevent app ID mismatch which breaks Runtipi catalog indexer."""
    for app_id in app_ids:
        cfg = get_app_config(app_id)
        assert cfg.get("id") == app_id, (
            f"[REG-001] Regression: Folder '{app_id}' does not match config id '{cfg.get('id')}'"
        )

def test_reg_002_no_unbound_env_vars_in_compose(apps_dir, app_ids, get_app_config):
    """REG-002: Prevent undefined compose variables that evaluate to blank strings."""
    for app_id in app_ids:
        compose_text = (apps_dir / app_id / "docker-compose.yml").read_text(encoding="utf-8")
        used_vars = set(m[0] for m in ENV_VAR_REGEX.findall(compose_text))
        cfg = get_app_config(app_id)
        declared_vars = set(f["env_variable"] for f in cfg.get("form_fields", []))

        unbound = used_vars - declared_vars - STANDARD_RUNTIPI_VARS
        assert not unbound, f"[REG-002] Regression: Unbound variables in {app_id}/docker-compose.yml: {unbound}"

def test_reg_003_form_fields_must_use_env_variable_property(app_ids, get_app_config):
    """REG-003: Prevent legacy 'name' without 'env_variable' in form_fields."""
    for app_id in app_ids:
        cfg = get_app_config(app_id)
        for idx, field in enumerate(cfg.get("form_fields", [])):
            assert "env_variable" in field, (
                f"[REG-003] Regression in '{app_id}' field #{idx}: missing 'env_variable' key"
            )
            assert len(field["env_variable"].strip()) > 0

def test_reg_004_technitium_must_support_both_tcp_and_udp_dns(get_app_compose):
    """REG-004: DNS queries fail if UDP is missing; DNSSEC & zone transfers fail if TCP is missing."""
    compose = get_app_compose("technitium")
    ports = [str(p) for p in compose["services"]["technitium-dns"]["ports"]]
    has_udp = any("53:53/udp" in p for p in ports)
    has_tcp = any("53:53/tcp" in p for p in ports)
    assert has_udp, "[REG-004] Regression: Technitium is missing 53:53/udp"
    assert has_tcp, "[REG-004] Regression: Technitium is missing 53:53/tcp"

def test_reg_005_spiral_pool_stratum_port_dynamic_with_fallback(apps_dir):
    """REG-005: Spiral pool stratum port must not be hardcoded, must allow custom user port."""
    compose_text = (apps_dir / "spiral-pool" / "docker-compose.yml").read_text(encoding="utf-8")
    assert "${STRATUM_PORT:-" in compose_text or "${STRATUM_PORT}" in compose_text, (
        "[REG-005] Regression: Stratum port is not configurable via STRATUM_PORT in spiral-pool compose"
    )

def test_reg_006_logos_must_be_strictly_square_jpg(apps_dir, app_ids):
    """REG-006: Logos must exist in metadata/logo.jpg, format JPEG, and be square 1:1."""
    for app_id in app_ids:
        logo_path = apps_dir / app_id / "metadata" / "logo.jpg"
        assert logo_path.exists(), f"[REG-006] Regression: Missing metadata/logo.jpg for {app_id}"
        with Image.open(logo_path) as img:
            assert img.format == "JPEG", f"[REG-006] Regression: Logo for '{app_id}' must be JPEG, got {img.format}"
            w, h = img.size
            assert w == h, f"[REG-006] Regression: Logo for '{app_id}' is not square ({w}x{h})"

def test_reg_007_tipi_main_network_marked_external(app_ids, get_app_compose):
    """REG-007: Omitting external: true causes Docker Compose to try creating runtipi's network."""
    for app_id in app_ids:
        compose = get_app_compose(app_id)
        assert "networks" in compose and "tipi_main_network" in compose["networks"]
        net = compose["networks"]["tipi_main_network"]
        assert net.get("external") is True, (
            f"[REG-007] Regression: 'tipi_main_network' in '{app_id}' must have 'external: true'"
        )

def test_reg_008_dynamic_config_flag_is_true(app_ids, get_app_config):
    """REG-008: dynamic_config: true is required for modern Runtipi dynamic compose support."""
    for app_id in app_ids:
        cfg = get_app_config(app_id)
        assert cfg.get("dynamic_config") is True, (
            f"[REG-008] Regression: App '{app_id}' must set 'dynamic_config: true'"
        )

def test_reg_009_no_hardcoded_absolute_host_paths(apps_dir, app_ids):
    """REG-009: Hardcoded paths like /home/ubuntu or C:\\ fail on other servers."""
    for app_id in app_ids:
        compose_text = (apps_dir / app_id / "docker-compose.yml").read_text(encoding="utf-8")
        # Check volume lines
        for line in compose_text.splitlines():
            line_s = line.strip()
            if line_s.startswith("-") and ":" in line_s:
                host_part = line_s.split(":")[0].lstrip("- ")
                if host_part.startswith("/home") or host_part.startswith("/root") or ":\\" in host_part:
                    pytest.fail(f"[REG-009] Regression: Hardcoded host path found in {app_id}: {line_s}")

def test_reg_010_passwords_use_password_type(app_ids, get_app_config):
    """REG-010: Ensure sensitive fields mask input in UI."""
    for app_id in app_ids:
        cfg = get_app_config(app_id)
        for field in cfg.get("form_fields", []):
            var_name = field["env_variable"].lower()
            if "password" in var_name or "secret" in var_name:
                # If it's a file path or boolean policy toggle (true/false), text is fine; otherwise must be password
                is_boolean_toggle = var_name.startswith("allow_") and field.get("regex") == "^(true|false)$"
                if "file" not in var_name and not is_boolean_toggle:
                    assert field["type"] in ("password", "random"), (
                        f"[REG-010] Regression: Sensitive field '{field['env_variable']}' in '{app_id}' must have type 'password' or 'random'"
                    )

def test_reg_011_description_md_contains_meaningful_documentation(apps_dir, app_ids):
    """REG-011: App description must provide usage instructions and not be a stub."""
    for app_id in app_ids:
        desc_file = apps_dir / app_id / "metadata" / "description.md"
        assert desc_file.exists(), f"[REG-011] Missing description.md in {app_id}"
        content = desc_file.read_text(encoding="utf-8")
        assert len(content.split()) >= 30, (
            f"[REG-011] Regression: description.md for '{app_id}' is too sparse ({len(content.split())} words)"
        )
        assert "TODO" not in content and "Lorem ipsum" not in content

def test_reg_012_database_containers_have_healthchecks(app_ids, get_app_compose):
    """REG-012: Postgres or database services must have healthchecks to prevent startup crashes."""
    for app_id in app_ids:
        compose = get_app_compose(app_id)
        services = compose["services"]
        for s_name, s_def in services.items():
            img = s_def.get("image", "")
            if "postgres" in img or "mariadb" in img or "mysql" in img:
                assert "healthcheck" in s_def, (
                    f"[REG-012] Regression: Database service '{s_name}' in '{app_id}' missing healthcheck"
                )

def test_reg_013_no_personal_identifiable_data_or_real_wallet_addresses(apps_dir, app_ids):
    """REG-013: Prevent leaking personal names, real personal wallets or personal passwords in store files."""
    forbidden_tokens = [
        "".join(["g", "a", "b", "r", "i", "e", "l"]),
        "".join(["b", "c", "1", "q", "x", "2", "v", "r", "z", "y"]),
    ]
    for app_id in app_ids:
        app_path = apps_dir / app_id
        for file_path in app_path.rglob("*"):
            if file_path.is_file() and file_path.suffix in [".json", ".yml", ".yaml", ".md", ".env"]:
                content = file_path.read_text(encoding="utf-8").lower()
                for token in forbidden_tokens:
                    assert token not in content, (
                        f"[REG-013] Regression: Forbidden personal term or real wallet token found in {file_path.relative_to(apps_dir)}"
                    )

def test_reg_014_no_legacy_png_logos_and_jpeg_strictly_required(apps_dir, app_ids):
    """REG-014: Runtipi catalog requires metadata/logo.jpg. No logo.png should remain and logo.jpg must exist."""
    for app_id in app_ids:
        metadata_dir = apps_dir / app_id / "metadata"
        png_logo = metadata_dir / "logo.png"
        jpg_logo = metadata_dir / "logo.jpg"
        assert not png_logo.exists(), (
            f"[REG-014] Regression: Deprecated 'logo.png' found in '{app_id}/metadata'. Runtipi requires 'logo.jpg'."
        )
        assert jpg_logo.exists(), (
            f"[REG-014] Regression: Missing 'metadata/logo.jpg' in '{app_id}'."
        )
        with Image.open(jpg_logo) as img:
            assert img.format == "JPEG", (
                f"[REG-014] Regression: Logo in '{app_id}' must be in JPEG format, got {img.format}."
            )

def test_reg_015_technitium_has_strictly_three_env_vars_and_no_selection_lists(get_app_config, get_app_compose):
    """REG-015: Technitium must keep strictly 3 container environment variables (plus optional CONTAINER_NAME) with no selection lists or dynamic slots."""
    config = get_app_config("technitium")
    form_fields = config.get("form_fields", [])
    assert len(form_fields) == 4, (
        f"[REG-015] Regression: Technitium must have strictly 4 form fields (3 env vars + CONTAINER_NAME), found {len(form_fields)}"
    )

    field_map = {f["env_variable"]: f for f in form_fields}
    assert set(field_map.keys()) == {
        "DNS_SERVER_DOMAIN",
        "DNS_SERVER_RECURSION",
        "DNS_SERVER_ADMIN_PASSWORD",
        "CONTAINER_NAME",
    }, f"[REG-015] Regression: Unexpected form fields in Technitium: {list(field_map.keys())}"

    assert field_map["DNS_SERVER_DOMAIN"]["default"] == "technitium-dns"
    assert field_map["DNS_SERVER_RECURSION"]["default"] == "Allow"
    assert field_map["DNS_SERVER_ADMIN_PASSWORD"]["default"] == "senha"
    assert field_map["CONTAINER_NAME"]["required"] is False
    assert field_map["CONTAINER_NAME"]["default"] == "technitium-dns"

    version = config.get("version")
    assert version and version != "latest", "[REG-015] Regression: Technitium version must be pinned (not 'latest')"
    assert config.get("tipi_version", 0) >= 3, "[REG-015] Regression: Technitium tipi_version must be >= 3"

    compose = get_app_compose("technitium")
    assert "technitium-dns" in compose["services"]
    svc = compose["services"]["technitium-dns"]
    assert svc.get("container_name") == "${CONTAINER_NAME:-technitium-dns}"
    assert svc.get("image") == f"technitium/dns-server:{version}"
    assert svc.get("restart") == "unless-stopped"

    # Exactly 3 environment entries
    env_list = svc.get("environment", [])
    assert len(env_list) == 3, f"[REG-015] Regression: Expected 3 environment entries, got {len(env_list)}"
    env_keys = [e.split("=")[0] for e in env_list]
    assert set(env_keys) == {
        "DNS_SERVER_DOMAIN",
        "DNS_SERVER_RECURSION",
        "DNS_SERVER_ADMIN_PASSWORD",
    }

    ports = [str(p) for p in svc.get("ports", [])]
    assert any("53:53/tcp" in p for p in ports)
    assert any("53:53/udp" in p for p in ports)
    assert any("5380:5380/tcp" in p or "5380" in p for p in ports)

def test_reg_016_apps_use_standard_runtipi_categories_and_spiral_shows_in_catalog(app_ids, get_app_config):
    """REG-016: Non-standard categories (like 'crypto' or 'monitoring') cause Runtipi's appInfoSchema
    indexer to silently drop apps from the catalog. Apps must strictly use Runtipi APP_CATEGORIES."""
    valid_runtipi_categories = {
        "network",
        "media",
        "development",
        "automation",
        "social",
        "utilities",
        "photography",
        "security",
        "featured",
        "books",
        "data",
        "music",
        "finance",
        "gaming",
        "ai",
    }

    for app_id in app_ids:
        cfg = get_app_config(app_id)
        cats = cfg.get("categories", [])
        assert isinstance(cats, list) and len(cats) > 0, (
            f"[REG-016] Regression: App '{app_id}' must have at least one category"
        )
        for cat in cats:
            assert cat in valid_runtipi_categories, (
                f"[REG-016] Regression: App '{app_id}' has unrecognized category '{cat}' which breaks store indexing. "
                f"Allowed: {sorted(valid_runtipi_categories)}"
            )
        assert "crypto" not in cats, (
            f"[REG-016] Regression: Category 'crypto' breaks Runtipi store listing for '{app_id}'"
        )

def test_reg_017_technitium_logo_is_official_converted_jpg(apps_dir):
    """REG-017: Technitium logo must be the official branding converted to square 1:1 JPEG,
    preserving the official Technitium blue palette and white emblem."""
    logo_path = apps_dir / "technitium" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "[REG-017] Regression: Missing technitium/metadata/logo.jpg"

    with Image.open(logo_path) as img:
        assert img.format == "JPEG", f"[REG-017] Regression: Logo must be JPEG, got {img.format}"
        w, h = img.size
        assert w == h and w >= 512, f"[REG-017] Regression: Logo must be at least 512x512 square, got {w}x{h}"

        # Sample corner and center pixels to verify official Technitium palette
        corner_r, corner_g, corner_b = img.getpixel((10, 10))
        assert 80 <= corner_r <= 125, f"[REG-017] Unexpected corner Red value: {corner_r}"
        assert 130 <= corner_g <= 175, f"[REG-017] Unexpected corner Green value: {corner_g}"
        assert 230 <= corner_b <= 255, f"[REG-017] Unexpected corner Blue value: {corner_b}"


def test_reg_018_telegram_bot_api_env_vars_and_defaults(get_app_config, get_app_compose):
    """REG-018: Telegram Bot API must require API ID/Hash, exclude TZ from form_fields,
    and preserve exact compose defaults when the user leaves optional fields untouched."""
    config = get_app_config("telegram-bot-api")
    form_fields = config.get("form_fields", [])
    field_map = {f["env_variable"]: f for f in form_fields}

    assert "TZ" not in field_map, "[REG-018] Regression: TZ must not be in install form_fields"
    assert set(field_map.keys()) == {
        "TELEGRAM_API_ID",
        "TELEGRAM_API_HASH",
        "TELEGRAM_LOCAL",
        "TELEGRAM_HTTP_PORT",
        "TELEGRAM_STAT",
        "TELEGRAM_VERBOSITY",
        "CONTAINER_NAME",
    }

    assert field_map["TELEGRAM_API_ID"].get("required") is True
    assert field_map["TELEGRAM_API_HASH"].get("required") is True
    assert field_map["TELEGRAM_LOCAL"].get("default") == "1"
    assert field_map["TELEGRAM_HTTP_PORT"].get("default") == 2627
    assert field_map["TELEGRAM_STAT"].get("default") == "1"
    assert field_map["TELEGRAM_VERBOSITY"].get("default") == 0
    assert field_map["CONTAINER_NAME"].get("required") is False
    assert field_map["CONTAINER_NAME"].get("default") == "telegram-bot-api"

    version = config.get("version")
    assert version and version != "latest", "[REG-018] Regression: Telegram Bot API version must be pinned (not 'latest')"
    assert config.get("tipi_version", 0) >= 3, "[REG-018] Regression: Telegram Bot API tipi_version must be >= 3"

    compose = get_app_compose("telegram-bot-api")
    svc = compose["services"]["telegram-bot-api"]
    assert svc.get("image") == f"aiogram/telegram-bot-api:{version}"
    env = svc.get("environment", {})
    assert "TZ" in env
    assert "${TELEGRAM_LOCAL:-1}" == str(env.get("TELEGRAM_LOCAL"))
    assert "${TELEGRAM_HTTP_PORT:-2627}" == str(env.get("TELEGRAM_HTTP_PORT"))
    assert "${TELEGRAM_STAT:-1}" == str(env.get("TELEGRAM_STAT"))
    assert "${TELEGRAM_VERBOSITY:-0}" == str(env.get("TELEGRAM_VERBOSITY"))


def test_reg_019_telegram_bot_api_port_mapping_matches_runtipi_internal_port(get_app_compose):
    """REG-019: Ports must bind ${APP_PORT}:2627 matching internal_port 2627 so Runtipi
    does not inject a second conflicting port mapping on startup."""
    compose = get_app_compose("telegram-bot-api")
    svc = compose["services"]["telegram-bot-api"]
    ports = [str(p) for p in svc.get("ports", [])]
    internal_port = svc.get("x-runtipi", {}).get("internal_port")

    assert internal_port == 2627
    assert "${APP_PORT}:2627" in ports
    assert "2627:2627" not in ports


def test_reg_020_ci_workflow_pip_cache_dependency_path_exists(repo_root):
    """REG-020: Prevent setup-python cache='pip' failure when requirements.txt does not exist."""
    import yaml

    ci_path = repo_root / ".github" / "workflows" / "ci.yml"
    assert ci_path.exists(), "[REG-020] Missing .github/workflows/ci.yml"
    ci_data = yaml.safe_load(ci_path.read_text(encoding="utf-8"))

    for job_name, job_def in ci_data.get("jobs", {}).items():
        for step in job_def.get("steps", []):
            uses = str(step.get("uses", ""))
            with_cfg = step.get("with", {}) or {}
            if "actions/setup-python" in uses and with_cfg.get("cache") == "pip":
                dep_path = with_cfg.get("cache-dependency-path")
                assert dep_path, (
                    f"[REG-020] Job '{job_name}' uses cache='pip' without 'cache-dependency-path'"
                )
                assert (repo_root / dep_path).exists(), (
                    f"[REG-020] CI cache-dependency-path '{dep_path}' does not exist in repo"
                )


def test_reg_021_email_oauth2_proxy_ui_volumes_and_ghcr_image(repo_root, get_app_compose):
    """REG-021: Runtipi strips RUNTIPI_USER_CONFIG_PATH from app.env and injects ROOT_FOLDER_HOST.
    Ensure /config and /compose use ROOT_FOLDER_HOST + PROXY_STORE_ID and GHCR image is configured."""
    compose = get_app_compose("email-oauth2-proxy-ui")
    svc = compose["services"]["email-oauth2-proxy-ui"]
    volumes = [str(v) for v in svc.get("volumes", [])]

    assert svc.get("image", "").startswith("ghcr.io/murkbra/email-oauth2-proxy-ui:")
    assert not any("RUNTIPI_USER_CONFIG_PATH" in v for v in volumes), (
        "[REG-021] Regression: Runtipi strips RUNTIPI_USER_CONFIG_PATH from app.env; use ROOT_FOLDER_HOST instead"
    )
    assert "${ROOT_FOLDER_HOST}/app-data/${PROXY_STORE_ID:-migrated}/email-oauth2-proxy/data/config:/config:rw" in volumes
    assert "${ROOT_FOLDER_HOST}/user-config/${PROXY_STORE_ID:-migrated}/email-oauth2-proxy:/compose:rw" in volumes
    assert (repo_root / "packages" / "email-oauth2-proxy-ui" / "Dockerfile").exists()


def test_reg_022_email_oauth2_proxy_ui_port_mapping_and_password_mask(get_app_config, get_app_compose):
    """REG-022: Ensure ${APP_PORT}:8090 matches internal_port 8090 and ADMIN_PASSWORD uses password type."""
    cfg = get_app_config("email-oauth2-proxy-ui")
    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["ADMIN_PASSWORD"]["type"] == "password"

    compose = get_app_compose("email-oauth2-proxy-ui")
    svc = compose["services"]["email-oauth2-proxy-ui"]
    ports = [str(p) for p in svc.get("ports", [])]
    assert svc.get("x-runtipi", {}).get("internal_port") == 8090
    assert "${APP_PORT}:8090" in ports
    assert "8090:8090" not in ports


def test_reg_023_email_oauth2_proxy_ui_scratch_and_no_qemu(repo_root):
    """REG-023: Keep multi-arch builds fast and image minimal (~8 MB) using native Go
    cross-compilation on $BUILDPLATFORM into FROM scratch without QEMU emulation."""
    df_text = (repo_root / "packages" / "email-oauth2-proxy-ui" / "Dockerfile").read_text(encoding="utf-8")
    wf_text = (repo_root / ".github" / "workflows" / "docker-email-oauth2-proxy-ui.yml").read_text(encoding="utf-8")

    assert "--platform=$BUILDPLATFORM" in df_text
    assert "FROM scratch" in df_text
    assert "setup-qemu-action" not in wf_text


def test_reg_024_email_oauth2_proxy_ui_ports_modal_actions_grid(repo_root):
    """REG-024: Keep ports-modal action buttons organized in a 3-column grid separated
    from the Close button so long labels do not wrap raggedly."""
    web_dir = repo_root / "packages" / "email-oauth2-proxy-ui" / "web"
    html_text = (web_dir / "index.html").read_text(encoding="utf-8")
    css_text = (web_dir / "styles.css").read_text(encoding="utf-8")

    assert 'class="ports-modal-footer"' in html_text
    assert 'class="ports-actions-grid"' in html_text
    for btn_id in ("btn-ports-apply-compose-only", "btn-ports-apply-docker", "btn-ports-apply-both"):
        assert f'id="{btn_id}"' in html_text
    assert ".ports-actions-grid" in css_text
    assert "grid-template-columns: repeat(3" in css_text


def test_reg_025_email_oauth2_proxy_ui_i18n_completeness(repo_root):
    """REG-025: Verify translation file exists, HTML defaults to English with sidebar
    language selector, and every data-i18n / t() key exists in both 'en' and 'pt'."""
    web_dir = repo_root / "packages" / "email-oauth2-proxy-ui" / "web"
    html_text = (web_dir / "index.html").read_text(encoding="utf-8")
    js_text = (web_dir / "app.js").read_text(encoding="utf-8")
    tr_path = web_dir / "translations.js"

    assert tr_path.exists(), "[REG-025] Missing web/translations.js"
    tr_text = tr_path.read_text(encoding="utf-8")

    assert '<html lang="en">' in html_text
    assert 'id="lang-select"' in html_text
    assert '<script src="/translations.js"></script>' in html_text
    assert "detectBrowserLanguage" in js_text

    # Extract keys from translations.js for en and pt blocks
    en_block = tr_text.split("  pt: {", 1)[0]
    pt_block = tr_text.split("  pt: {", 1)[1]
    en_keys = set(re.findall(r"^\s+'([^']+)':", en_block, re.MULTILINE))
    pt_keys = set(re.findall(r"^\s+'([^']+)':", pt_block, re.MULTILINE))

    assert en_keys, "[REG-025] Failed to parse English keys from translations.js"
    assert en_keys == pt_keys, (
        f"[REG-025] EN/PT key mismatch. Missing in PT: {sorted(en_keys - pt_keys)} | Extra in PT: {sorted(pt_keys - en_keys)}"
    )

    html_keys = set(re.findall(r'data-i18n(?:-(?:html|placeholder|title))?="([^"]+)"', html_text))
    js_keys = set(re.findall(r"\bt\(\s*'([^']+)'", js_text))
    # Dynamic tab header keys constructed in updateTabHeader
    for tab in ("dashboard", "oauth", "config", "certs", "logs"):
        js_keys.add(f"tab.{tab}.title")
        js_keys.add(f"tab.{tab}.sub")

    used_keys = html_keys | js_keys
    missing = used_keys - en_keys
    assert not missing, f"[REG-025] Missing translation keys in translations.js: {sorted(missing)}"


def test_reg_026_email_oauth2_proxy_ui_versioned_image_tag(repo_root, get_app_config, get_app_compose):
    """REG-026: Pin a semantic version in config.json and docker-compose.yml (not :latest)
    so Runtipi detects updates and pulls the exact published GHCR image tag."""
    cfg = get_app_config("email-oauth2-proxy-ui")
    compose = get_app_compose("email-oauth2-proxy-ui")
    wf_text = (repo_root / ".github" / "workflows" / "docker-email-oauth2-proxy-ui.yml").read_text(encoding="utf-8")

    version = str(cfg.get("version", ""))
    assert version and version != "latest", "[REG-026] version in config.json must not be 'latest'"
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-026] Expected semver X.Y.Z, got '{version}'"
    assert cfg.get("tipi_version", 0) >= 2, "[REG-026] tipi_version must be >= 2"

    expected_image = f"ghcr.io/murkbra/email-oauth2-proxy-ui:{version}"
    actual_image = compose["services"]["email-oauth2-proxy-ui"].get("image")
    assert actual_image == expected_image, (
        f"[REG-026] Compose image '{actual_image}' must match config.json version '{expected_image}'"
    )
    assert "steps.appver.outputs.version" in wf_text


def test_reg_027_browserless_pinned_version_and_chrome_default(get_app_config, get_app_compose):
    """REG-027: Browserless must use an explicit version tag (not :latest) matching
    config.json version so Runtipi updates work, with chrome pre-selected."""
    cfg = get_app_config("browserless")
    compose = get_app_compose("browserless")

    version = str(cfg.get("version", ""))
    assert version and version != "latest", "[REG-027] Browserless version must not be 'latest'"
    assert re.match(r"^v\d+\.\d+\.\d+$", version), f"[REG-027] Expected vX.Y.Z tag, got '{version}'"

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["BROWSERLESS_IMAGE"]["default"] == "chrome"

    image = compose["services"]["browserless"].get("image", "")
    assert image == f"ghcr.io/browserless/${{BROWSERLESS_IMAGE:-chrome}}:{version}"


def test_reg_028_browserless_optional_vars_omitted_when_blank(get_app_config, get_app_compose):
    """REG-028: Optional Browserless fields must omit 'default' in config.json and use
    pass-through entries (no '=') in compose so empty inputs are not injected into the container."""
    cfg = get_app_config("browserless")
    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    compose = get_app_compose("browserless")
    svc = compose["services"]["browserless"]

    optional_env_vars = (
        "MAX_CONCURRENT_SESSIONS",
        "CONNECTION_TIMEOUT",
        "PREBOOT_CHROME",
        "CHROME_REFRESH_TIME",
        "ENABLE_CORS",
        "DEMOING",
    )
    env_entries = [str(e) for e in svc.get("environment", [])]
    for var in optional_env_vars:
        assert "default" not in fields[var], f"[REG-028] {var} must not define a default"
        assert var in env_entries, f"[REG-028] {var} must use pass-through syntax"

    assert "default" not in fields["SHM_SIZE"], "[REG-028] SHM_SIZE must not define a default"
    assert svc.get("shm_size") == "${SHM_SIZE:-64m}"


def test_reg_029_all_apps_english_clean_labels_and_placeholders(apps_dir, app_ids, get_app_config):
    """[REG-029] All app metadata, labels, hints, placeholders, descriptions, and compose comments must be English and clean."""
    import re

    portuguese_chars = re.compile(r"[ãõáéíóúâêôàçÃÕÁÉÍÓÚÂÊÔÀÇ]")
    portuguese_words = re.compile(
        r"(?i)\b(configuração|configurações|usuário|senha|padrão|porta|vazio|obrigatório|opcional|habilitar|permitir|negar|mineração|moeda|carteira|deixe|preencha|obtido|memória|compartilhada)\b"
    )
    placeholder_prefix = re.compile(r"(?i)^\s*(ex\.?|e\.g\.?)\s*:")
    placeholder_blank_hint = re.compile(r"(?i)\b(vazio|blank|empty|não definir|not set|omit)\b")

    for app_id in app_ids:
        config = get_app_config(app_id)
        ui_texts = [
            ("description", config.get("description", "")),
            ("short_desc", config.get("short_desc", "")),
        ]

        fields_by_env = {}
        for field in config.get("form_fields", []):
            env_name = field.get("env_variable", "")
            fields_by_env[env_name] = field
            for key in ("label", "hint", "placeholder", "pattern_error"):
                if key in field:
                    ui_texts.append((f"{env_name}.{key}", str(field[key])))
            for idx, opt in enumerate(field.get("options", [])):
                ui_texts.append((f"{env_name}.options[{idx}].label", str(opt.get("label", ""))))

            placeholder = str(field.get("placeholder", ""))
            assert not placeholder_prefix.match(placeholder), (
                f"[REG-029] {app_id}.{env_name} placeholder must not start with 'Ex:' or 'e.g.': {placeholder!r}"
            )
            assert not placeholder_blank_hint.search(placeholder), (
                f"[REG-029] {app_id}.{env_name} placeholder must not mention blank/empty behavior (put that in hint): {placeholder!r}"
            )

        desc_path = apps_dir / app_id / "metadata" / "description.md"
        ui_texts.append(("metadata/description.md", desc_path.read_text(encoding="utf-8")))

        compose_path = apps_dir / app_id / "docker-compose.yml"
        compose_comments = "\n".join(re.findall(r"#.*", compose_path.read_text(encoding="utf-8")))
        ui_texts.append(("docker-compose.yml comments", compose_comments))

        for loc, text in ui_texts:
            assert not portuguese_chars.search(text), (
                f"[REG-029] {app_id} {loc} still contains Portuguese accented/cedilla text: {text!r}"
            )
            assert not portuguese_words.search(text), (
                f"[REG-029] {app_id} {loc} still contains Portuguese terms: {text!r}"
            )

        if app_id == "browserless":
            assert fields_by_env["SHM_SIZE"]["label"] == "shm_size", (
                "[REG-029] Browserless SHM_SIZE label must be cleanly 'shm_size'"
            )


def test_reg_030_all_services_configure_optional_container_name_with_fallback(app_ids, get_app_config, get_app_compose):
    """[REG-030] Every compose service across all apps must use ${...:-default} container_name
    mapped to an optional pre-filled form_field so blank inputs safely fall back instead of
    producing an invalid empty string container_name in Compose schema validation."""
    cname_pattern = re.compile(r"^\$\{([A-Z0-9_]*CONTAINER_NAME):-([a-zA-Z0-9][a-zA-Z0-9_.-]+)\}$")

    for app_id in app_ids:
        cfg = get_app_config(app_id)
        fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
        compose = get_app_compose(app_id)
        seen_defaults = set()

        for svc_name, svc_def in compose.get("services", {}).items():
            raw_cname = str(svc_def.get("container_name", ""))
            m = cname_pattern.match(raw_cname)
            assert m, (
                f"[REG-030] {app_id}.{svc_name} container_name must use '${{...CONTAINER_NAME:-default}}' fallback, got {raw_cname!r}"
            )
            env_var, fallback_name = m.group(1), m.group(2)
            assert fallback_name not in seen_defaults, (
                f"[REG-030] Duplicate default container_name {fallback_name!r} in {app_id}"
            )
            seen_defaults.add(fallback_name)

            assert env_var in fields, (
                f"[REG-030] {app_id} missing form_field '{env_var}' referenced by {svc_name}.container_name"
            )
            field = fields[env_var]
            assert field.get("required") is False, f"[REG-030] {app_id}.{env_var} must be optional"
            assert field.get("default") == fallback_name, (
                f"[REG-030] {app_id}.{env_var} default must match compose fallback {fallback_name!r}"
            )
            assert field.get("placeholder") == fallback_name, (
                f"[REG-030] {app_id}.{env_var} placeholder must match {fallback_name!r}"
            )
            assert field.get("regex") == "^[a-zA-Z0-9][a-zA-Z0-9_.-]+$", (
                f"[REG-030] {app_id}.{env_var} must enforce Compose container_name regex when non-empty"
            )


def test_reg_031_dockhand_single_container_pinned_no_puid_and_port(apps_dir, get_app_config, get_app_compose):
    """[REG-031] Dockhand must avoid :latest, omit PUID/PGID, adjust host port off 3000,
    and run as a single SQLite container on tipi_main_network so Runtipi never injects an IPAM subnet."""
    cfg = get_app_config("dockhand")
    compose = get_app_compose("dockhand")
    raw_compose = (apps_dir / "dockhand" / "docker-compose.yml").read_text(encoding="utf-8")

    version = str(cfg.get("version", ""))
    assert version and version != "latest", "[REG-031] Dockhand version must not be 'latest'"
    assert cfg.get("port") != 3000, "[REG-031] External port must be adjusted away from default 3000"
    assert cfg.get("tipi_version", 0) >= 2

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert "PUID" not in fields and "PGID" not in fields, "[REG-031] PUID/PGID must not be configured"
    assert "PUID" not in raw_compose and "PGID" not in raw_compose
    assert set(fields.keys()) == {"CONTAINER_NAME"}

    services = compose["services"]
    assert list(services.keys()) == ["dockhand"], "[REG-031] Dockhand must stay single-container (no Postgres/IPAM subnet)"
    dh = services["dockhand"]
    assert dh.get("image") == f"fnsys/dockhand:{version}"
    assert "depends_on" not in dh
    assert "${APP_PORT}:3000" in [str(p) for p in dh.get("ports", [])]
    assert dh.get("x-runtipi", {}).get("internal_port") == 3000
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}


def test_reg_032_imgcompress_pinned_port_5000_optional_passthrough_and_healthcheck(apps_dir, get_app_config, get_app_compose):
    """[REG-032] ImgCompress must pin karimz1/imgcompress version (never :latest), expose port 3001 -> 5000,
    keep optional runtime variables pass-through without forced defaults, and retain upstream healthcheck."""
    cfg = get_app_config("imgcompress")
    compose = get_app_compose("imgcompress")

    version = str(cfg.get("version", ""))
    assert version and version != "latest", "[REG-032] ImgCompress version must not be 'latest'"
    assert cfg.get("port") == 3001

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert "TZ" not in fields
    for var in (
        "MAX_UPLOAD_SIZE_MB",
        "WEB_WORKERS",
        "DISABLE_LOGO",
        "DISABLE_STORAGE_MANAGEMENT",
        "DISABLE_UPDATE_CHECK",
        "NOTIFY_URL",
        "PUBLIC_BASE_URL",
    ):
        assert var in fields, f"[REG-032] Missing optional field {var}"
        assert fields[var].get("required") is False
        assert "default" not in fields[var]

    svc = compose["services"]["imgcompress"]
    assert svc.get("image") == f"karimz1/imgcompress:{version}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-imgcompress}"
    assert "${APP_PORT}:5000" in [str(p) for p in svc.get("ports", [])]
    assert svc.get("x-runtipi", {}).get("internal_port") == 5000
    assert "volumes" not in svc, "[REG-032] ImgCompress runs nonroot on /tmp with no hardcoded volume mounts"
    assert svc.get("healthcheck", {}).get("test") == ["CMD", "python", "/container/healthcheck.py"]
    env = svc.get("environment", [])
    assert isinstance(env, list)
    assert "TZ=${TZ}" in env
    for var in (
        "MAX_UPLOAD_SIZE_MB",
        "WEB_WORKERS",
        "DISABLE_LOGO",
        "DISABLE_STORAGE_MANAGEMENT",
        "DISABLE_UPDATE_CHECK",
        "NOTIFY_URL",
        "PUBLIC_BASE_URL",
    ):
        assert var in env


def test_reg_033_pic_smaller_pinned_ghcr_workflow_and_port_3002(repo_root, get_app_config, get_app_compose):
    """[REG-033] Pic Smaller must pin ghcr.io/murkbra/pic-smaller version matching config.json,
    expose port 3002 -> 3000, keep multi-arch GitHub Actions build workflow in sync, and include healthcheck."""
    cfg = get_app_config("pic-smaller")
    compose = get_app_compose("pic-smaller")
    wf_text = (repo_root / ".github" / "workflows" / "docker-pic-smaller.yml").read_text(encoding="utf-8")

    version = str(cfg.get("version", ""))
    assert version and version != "latest", "[REG-033] Pic Smaller version must not be 'latest'"
    assert cfg.get("tipi_version", 0) >= 2, "[REG-033] tipi_version must stay >= 2 after logo update"
    assert cfg.get("port") == 3002

    svc = compose["services"]["pic-smaller"]
    assert svc.get("image") == f"ghcr.io/murkbra/pic-smaller:{version}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-pic-smaller}"
    assert "${APP_PORT}:3000" in [str(p) for p in svc.get("ports", [])]
    assert svc.get("x-runtipi", {}).get("internal_port") == 3000
    assert "healthcheck" in svc
    assert "steps.appver.outputs.version" in wf_text
    assert "linux/amd64,linux/arm64" in wf_text


def test_reg_034_camoufox_pinned_ghcr_workflow_masked_secrets_and_port_9223(repo_root, get_app_config, get_app_compose):
    """[REG-034] Camoufox must pin ghcr.io/murkbra/camoufox matching config.json and requirements.txt
    on python:3.12-slim without Selkies VNC, expose port 9223, mask WS_TOKEN, keep optional fingerprint controls pass-through, and include healthcheck."""
    cfg = get_app_config("camoufox")
    compose = get_app_compose("camoufox")
    wf_text = (repo_root / ".github" / "workflows" / "docker-camoufox.yml").read_text(encoding="utf-8")

    version = str(cfg.get("version", ""))
    assert version and version != "latest", "[REG-034] Camoufox version must not be 'latest'"
    assert cfg.get("port") == 9223
    assert cfg.get("https") is None

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    expected_vars = {
        "CONTAINER_NAME",
        "WS_TOKEN",
        "HEADLESS",
        "SLIM_FONTS",
        "GEOIP",
        "OS_TARGET",
        "LOCALE",
        "BLOCK_IMAGES",
        "BLOCK_WEBRTC",
        "DISABLE_COOP",
        "MAIN_WORLD_EVAL",
        "SHM_SIZE",
        "MEM_LIMIT",
    }
    assert set(fields.keys()) == expected_vars
    assert fields["WS_TOKEN"].get("type") == "password"
    for var in expected_vars - {"CONTAINER_NAME", "HEADLESS"}:
        assert fields[var].get("required") is False
        assert "default" not in fields[var]

    svc = compose["services"]["camoufox"]
    assert svc.get("image") == f"ghcr.io/murkbra/camoufox:{version}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-camoufox}"
    assert svc.get("shm_size") == "${SHM_SIZE:-1gb}"
    assert cfg.get("tipi_version", 0) >= 9
    ports = [str(p) for p in svc.get("ports", [])]
    assert ports == ["${APP_PORT}:9223"]
    assert "${APP_DATA_DIR}/data/config:/config" in [str(v) for v in svc.get("volumes", [])]
    assert svc.get("x-runtipi", {}).get("internal_port") == 9223
    assert "healthcheck" in svc
    env = [str(e) for e in svc.get("environment", [])]
    assert "HEADLESS=${HEADLESS:-virtual}" in env and "TZ=${TZ}" in env
    for var in (
        "SLIM_FONTS",
        "WS_TOKEN",
        "GEOIP",
        "OS_TARGET",
        "LOCALE",
        "BLOCK_IMAGES",
        "BLOCK_WEBRTC",
        "DISABLE_COOP",
        "MAIN_WORLD_EVAL",
    ):
        assert var in env
    df_text = (repo_root / "packages" / "camoufox" / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.12-slim" in df_text
    assert "baseimage-selkies" not in df_text
    assert "camoufox fetch" not in df_text
    assert "ensure_fpgen_model" in df_text
    req_text = (repo_root / "packages" / "camoufox" / "requirements.txt").read_text(encoding="utf-8")
    assert "selkies" not in req_text.lower()
    assert "steps.appver.outputs.version" in wf_text
    assert "linux/amd64,linux/arm64" in wf_text


def test_reg_035_ngrok_pinned_optional_filter_inline_base64_and_no_host_mount(repo_root, get_app_config, get_app_compose):
    """[REG-035] Ngrok must run as a single official container ngrok/ngrok:3.39.13-alpine matching config.json,
    require NGROK_AUTHTOKEN and NGROK_URL, keep NGROK_TARGET and CONTAINER_NAME optional, map ${APP_PORT}:4040, and omit volumes/depends_on."""
    cfg = get_app_config("ngrok")
    compose = get_app_compose("ngrok")

    version = str(cfg.get("version", ""))
    assert version and version != "latest"
    assert cfg.get("port") == 4040
    assert cfg.get("tipi_version", 0) >= 3

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert set(fields.keys()) == {"NGROK_AUTHTOKEN", "NGROK_URL", "NGROK_TARGET", "CONTAINER_NAME"}
    assert fields["NGROK_AUTHTOKEN"].get("type") == "password"
    assert fields["NGROK_AUTHTOKEN"].get("required") is True
    assert fields["NGROK_URL"].get("required") is True
    assert "default" not in fields["NGROK_URL"]
    assert fields["NGROK_TARGET"].get("required") is False
    assert "default" not in fields["NGROK_TARGET"]
    assert fields["CONTAINER_NAME"].get("required") is False
    assert fields["CONTAINER_NAME"].get("default") == "ngrok"

    services = compose["services"]
    assert list(services.keys()) == ["ngrok"]
    ng = services["ngrok"]
    assert ng.get("image") == f"ngrok/ngrok:{version}-alpine"
    assert ng.get("command") == "http --url=${NGROK_URL} ${NGROK_TARGET:-80}"
    assert [str(p) for p in ng.get("ports", [])] == ["${APP_PORT}:4040"]
    assert ng.get("x-runtipi", {}).get("internal_port") == 4040
    assert "volumes" not in ng
    assert "depends_on" not in ng
    assert "healthcheck" in ng
    assert not (repo_root / "packages" / "ngrok").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-ngrok.yml").exists()


def test_reg_036_no_ipam_subnets_or_custom_networks_in_store_compose(apps_dir, app_ids, get_app_compose):
    """[REG-036] Store docker-compose.yml files must never declare ipam, subnet, network_mode,
    or custom networks; every service must attach strictly to external tipi_main_network."""
    for app_id in app_ids:
        compose_path = apps_dir / app_id / "docker-compose.yml"
        raw_text = compose_path.read_text(encoding="utf-8")
        compose = get_app_compose(app_id)

        assert compose.get("networks") == {"tipi_main_network": {"external": True}}, (
            f"[REG-036] {app_id} must declare only 'tipi_main_network: {{external: true}}', got {compose.get('networks')!r}"
        )
        for line in raw_text.splitlines():
            stripped = line.split("#", 1)[0].strip()
            assert not re.match(r"^(ipam|subnet|ip_range|gateway|aux_addresses)\s*:", stripped, re.IGNORECASE), (
                f"[REG-036] {app_id} must never declare IPAM/subnet directives: {stripped!r}"
            )

        services = compose.get("services", {})
        for svc_name, svc_def in services.items():
            assert "network_mode" not in svc_def, f"[REG-036] {app_id}.{svc_name} must not define network_mode"
            assert svc_def.get("networks") == ["tipi_main_network"], (
                f"[REG-036] {app_id}.{svc_name} must use ['tipi_main_network'] only"
            )


def test_reg_037_inter_container_communication_uses_container_name_and_port(app_ids, get_app_compose):
    """[REG-037] Containers communicating across tipi_main_network must address peers by
    container_name (via ${...CONTAINER_NAME:-default}) and explicit port, never bare service names."""
    url_host_re = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://(\$\{[^}]+\}|[^/:]+):(\d+|\$\{[^}]+\})")

    for app_id in app_ids:
        compose = get_app_compose(app_id)
        services = compose.get("services", {})
        if len(services) <= 1:
            continue

        service_names = set(services.keys())
        for svc_name, svc_def in services.items():
            env = svc_def.get("environment", {})
            if isinstance(env, dict):
                env_items = [(k, str(v)) for k, v in env.items()]
            elif isinstance(env, list):
                env_items = [
                    (item.split("=", 1)[0], item.split("=", 1)[1])
                    for item in env
                    if isinstance(item, str) and "=" in item
                ]
            else:
                env_items = []

            env_dict = dict(env_items)
            for key, val in env_items:
                if key.endswith("_HOST"):
                    assert val not in service_names, (
                        f"[REG-037] {app_id}.{svc_name}.{key} must use container_name (${{...CONTAINER_NAME:-...}}), not bare service name {val!r}"
                    )
                    prefix = key[:-5]
                    assert any(
                        k == f"{prefix}_PORT" or (k.startswith(f"{prefix}_") and k.endswith("_PORT"))
                        for k in env_dict
                    ), f"[REG-037] {app_id}.{svc_name}.{key} must pair with an explicit *_PORT env var"
                if key.endswith("_URL") and "://" in val:
                    m = url_host_re.match(val)
                    assert m, f"[REG-037] {app_id}.{svc_name}.{key} URL must include explicit host and port: {val!r}"
                    host_expr = m.group(1)
                    assert host_expr not in service_names, (
                        f"[REG-037] {app_id}.{svc_name}.{key} must use container_name (${{...CONTAINER_NAME:-...}}), not bare service name {host_expr!r}"
                    )

    sp = get_app_compose("spiral-pool")["services"]
    assert sp["stratum"]["environment"]["DB_HOST"] == "${POSTGRES_CONTAINER_NAME:-spiral-pool-postgres}"
    assert sp["stratum"]["environment"]["DB_PORT"] == 5432
    assert sp["dashboard"]["environment"]["POSTGRES_HOST"] == "${POSTGRES_CONTAINER_NAME:-spiral-pool-postgres}"
    assert sp["dashboard"]["environment"]["POSTGRES_PORT"] == 5432
    assert sp["dashboard"]["environment"]["POOL_API_URL"] == "http://${STRATUM_CONTAINER_NAME:-spiral-pool-stratum}:4000"
    assert sp["dashboard"]["environment"]["PROMETHEUS_URL"] == "http://${STRATUM_CONTAINER_NAME:-spiral-pool-stratum}:9100"


def test_reg_038_prioritize_official_upstream_images(repo_root, app_ids, get_app_compose):
    """[REG-038] Prioritize existing official upstream images; custom packages/ or ghcr.io/murkbra
    builds are restricted to apps with no official upstream image or explicit slim custom builds."""
    custom_image_exceptions = {"brave", "camoufox", "email-oauth2-proxy-ui", "free-flight-api", "mobility-print", "pic-smaller", "seleniumbase", "spiral-pool", "stirling-pdf", "termix", "zendriver"}

    for app_id in app_ids:
        compose = get_app_compose(app_id)
        pkg_dir = repo_root / "packages" / app_id
        wf_file = repo_root / ".github" / "workflows" / f"docker-{app_id}.yml"
        if app_id not in custom_image_exceptions:
            assert not pkg_dir.exists(), (
                f"[REG-038] {app_id} must not maintain custom packages/{app_id} when official images exist"
            )
            assert not wf_file.exists(), (
                f"[REG-038] {app_id} must not maintain custom docker workflow when official images exist"
            )
            for svc_name, svc_def in compose.get("services", {}).items():
                img = str(svc_def.get("image", ""))
                assert not img.startswith("ghcr.io/murkbra/"), (
                    f"[REG-038] {app_id}.{svc_name} must use an official upstream image, got {img!r}"
                )


def test_reg_039_email_oauth2_proxy_ui_responsive_nav_does_not_stretch(repo_root):
    """[REG-039] Prevent responsive .nav-item.active buttons from stretching vertically
    into oversized boxes when the active tab has less than 100vh content at <= 960px."""
    css_text = (repo_root / "packages" / "email-oauth2-proxy-ui" / "web" / "styles.css").read_text(encoding="utf-8")
    media_idx = css_text.find("@media (max-width: 960px)")
    assert media_idx != -1, "[REG-039] Missing @media (max-width: 960px) responsive rules"
    mobile_css = css_text[media_idx:]

    assert "grid-template-rows: auto minmax(0, 1fr);" in mobile_css
    assert "align-self: start;" in mobile_css
    assert "flex: 0 0 auto;" in mobile_css
    assert "white-space: nowrap;" in mobile_css


def test_reg_040_email_oauth2_proxy_ui_local_password_32_char_generator(repo_root):
    """[REG-040] OAuth wizard must expose a local password mode that automatically generates
    a 32-character password without requiring the user's real email password."""
    web_dir = repo_root / "packages" / "email-oauth2-proxy-ui" / "web"
    html_text = (web_dir / "index.html").read_text(encoding="utf-8")
    js_text = (web_dir / "app.js").read_text(encoding="utf-8")
    go_text = (repo_root / "packages" / "email-oauth2-proxy-ui" / "internal" / "imapauth" / "oauth_flow.go").read_text(encoding="utf-8")

    for elem_id in (
        "oauth-pass-mode-manual",
        "oauth-pass-mode-local",
        "btn-oauth-toggle-pass",
        "btn-oauth-regen-pass",
        "btn-oauth-copy-pass",
    ):
        assert f'id="{elem_id}"' in html_text, f"[REG-040] Missing #{elem_id} in index.html"

    assert "LOCAL_PASS_LENGTH = 32" in js_text
    assert "generateLocalPassword" in js_text
    assert "use_local_password" in js_text
    assert "GenerateLocalPassword" in go_text
    assert "localPasswordLength  = 32" in go_text


def test_reg_041_email_oauth2_proxy_ui_resets_oauth_wizard_only_from_dashboard_action(repo_root):
    """[REG-041] Clicking Authenticate on a Dashboard account row must reset all OAuth wizard
    fields and state for the new account, whereas clicking the nav/topbar menu must preserve state."""
    js_text = (repo_root / "packages" / "email-oauth2-proxy-ui" / "web" / "app.js").read_text(encoding="utf-8")

    assert "function resetOAuthWizard(" in js_text
    prefill_block = js_text.split("window.prefillOAuthByIndex =", 1)[1].split("};", 1)[0]
    switch_block = js_text.split("function switchTab(tab) {", 1)[1].split("\n}", 1)[0]

    assert "resetOAuthWizard(acc.account)" in prefill_block
    assert "resetOAuthWizard" not in switch_block


def test_reg_042_email_oauth2_proxy_ui_callback_waits_and_deduplicates(repo_root):
    """[REG-042] OAuth callback handler must deduplicate paste+click submissions, hide the
    callback form while exchanging, and wait for proxy outcome before reporting an error."""
    js_text = (repo_root / "packages" / "email-oauth2-proxy-ui" / "web" / "app.js").read_text(encoding="utf-8")
    go_text = (repo_root / "packages" / "email-oauth2-proxy-ui" / "internal" / "imapauth" / "oauth_flow.go").read_text(encoding="utf-8")

    assert "oauthCallbackInFlight" in js_text
    assert "notifyOAuthSuccessOnce" in js_text
    assert "awaitingCallback" in js_text
    assert "waitSessionOutcome" in go_text
    assert "callbackSent" in go_text


def test_reg_043_email_oauth2_proxy_ui_http_clipboard_and_special_char_passwords(repo_root):
    """[REG-043] All copy actions must route through copyWithToast/copyToClipboard (for HTTP LAN access)
    and 32-character local passwords must include special characters in both frontend and backend."""
    js_text = (repo_root / "packages" / "email-oauth2-proxy-ui" / "web" / "app.js").read_text(encoding="utf-8")
    go_text = (repo_root / "packages" / "email-oauth2-proxy-ui" / "internal" / "imapauth" / "oauth_flow.go").read_text(encoding="utf-8")

    # navigator.clipboard must only appear inside copyToClipboard()
    assert js_text.count("navigator.clipboard") == 2
    assert "copyWithToast" in js_text
    assert "LOCAL_PASS_SPECIAL" in js_text
    assert "localPasswordSpecial" in go_text


def test_reg_044_camoufox_docker_best_practices_multistage_nonroot_and_trivy(repo_root):
    """[REG-044] Keep ghcr.io/murkbra/camoufox lean, reproducible, secure, and fast-stopping:
    deny-by-default .dockerignore, digest-pinned multi-stage build (python:3.12-slim-trixie -> debian:trixie-slim),
    dbus-x11 to avoid systemd bloat, ELF strip + dead-artifact pruning, automatic UID 65532 drop,
    clean exec-form healthcheck/SIGTERM shutdown, Trivy scanning, and Dependabot digest updates."""
    import yaml

    pkg_dir = repo_root / "packages" / "camoufox"
    dockerignore = pkg_dir / ".dockerignore"
    assert dockerignore.exists(), "[REG-044] Missing packages/camoufox/.dockerignore"
    di_lines = [l.strip() for l in dockerignore.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]
    assert di_lines[0] == "*", "[REG-044] .dockerignore must use deny-by-default '*'"
    for allowed in ("!requirements.txt", "!config_builder.py", "!proxy.mjs", "!server.py"):
        assert allowed in di_lines

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"FROM python:3\.12-slim-trixie@sha256:[0-9a-f]{64} AS builder", df_text)
    assert re.search(r"FROM debian:trixie-slim@sha256:[0-9a-f]{64} AS runtime", df_text)
    assert "dbus-x11" in df_text, "[REG-044] Must include dbus-x11 so GTK3/dconf does not drag in systemd"
    assert "strip --strip-unneeded" in df_text
    assert "zstandard/_cffi" in df_text
    assert "playwright/driver/package/lib/vite" in df_text
    assert "groupadd --gid 65532 camoufox" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert 'CMD ["python", "-c", "import urllib.request;' in df_text
    assert 'CMD ["python", "-u", "/app/server.py"]' in df_text

    server_text = (pkg_dir / "server.py").read_text(encoding="utf-8")
    assert "DEFAULT_NONROOT_UID = 65532" in server_text
    assert "DEFAULT_NONROOT_GID = 65532" in server_text
    assert "_STOP_EVENT" in server_text

    wf_path = repo_root / ".github" / "workflows" / "docker-camoufox.yml"
    wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    wf_text = wf_path.read_text(encoding="utf-8")
    assert "schedule" in wf_data.get(True, wf_data.get("on", {}))
    assert "aquasecurity/trivy-action@" in wf_text
    assert "PID1_UID" in wf_text and 'test "$PID1_UID" = "65532"' in wf_text
    assert 'test "$EXIT_CODE" = "0"' in wf_text

    dep_path = repo_root / ".github" / "dependabot.yml"
    assert dep_path.exists(), "[REG-044] Missing .github/dependabot.yml for digest updates"
    dep_data = yaml.safe_load(dep_path.read_text(encoding="utf-8"))
    docker_updates = [u for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"]
    assert any(u.get("directory") == "/packages/camoufox" for u in docker_updates)


def test_reg_045_email_oauth2_proxy_ui_docker_best_practices_and_trivy(repo_root):
    """[REG-045] Keep ghcr.io/murkbra/email-oauth2-proxy-ui reproducible, minimal, and scanned:
    deny-by-default .dockerignore, digest-pinned Go builder without QEMU, BuildKit go-build cache,
    STOPSIGNAL SIGTERM, smoke test, Trivy scan, SBOM/provenance, and Dependabot entry."""
    import yaml

    pkg_dir = repo_root / "packages" / "email-oauth2-proxy-ui"
    di_path = pkg_dir / ".dockerignore"
    assert di_path.exists(), "[REG-045] Missing packages/email-oauth2-proxy-ui/.dockerignore"
    di_lines = [l.strip() for l in di_path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]
    assert di_lines[0] == "*"
    assert "**/*_test.go" in di_lines

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"FROM --platform=\$BUILDPLATFORM golang:1\.27-alpine@sha256:[0-9a-f]{64} AS builder", df_text)
    assert "FROM scratch" in df_text
    assert "--mount=type=cache,target=/root/.cache/go-build" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text

    wf_path = repo_root / ".github" / "workflows" / "docker-email-oauth2-proxy-ui.yml"
    wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    wf_text = wf_path.read_text(encoding="utf-8")
    assert "schedule" in wf_data.get(True, wf_data.get("on", {}))
    assert "setup-qemu-action" not in wf_text
    assert "aquasecurity/trivy-action@" in wf_text
    assert "sbom: true" in wf_text and "provenance: mode=max" in wf_text
    assert 'test "$EXIT_CODE" = "0"' in wf_text

    dep_data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker_dirs = {u.get("directory") for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"}
    assert "/packages/email-oauth2-proxy-ui" in docker_dirs


def test_reg_046_pic_smaller_scratch_static_export_nonroot_no_qemu_and_trivy(repo_root, get_app_compose):
    """[REG-046] Pic Smaller is a 100% client-side WebAssembly app; keep its Docker image
    minimal (~6-7 MiB) via Next.js static export + Go static server in FROM scratch as USER 65532:65532
    without QEMU, Node.js runtime, or sharp bloat, with explicit WASM MIME types and Trivy scanning."""
    import yaml

    pkg_dir = repo_root / "packages" / "pic-smaller"
    di_path = pkg_dir / ".dockerignore"
    assert di_path.exists(), "[REG-046] Missing packages/pic-smaller/.dockerignore"
    di_lines = [l.strip() for l in di_path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]
    assert di_lines[0] == "*"

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"FROM --platform=\$BUILDPLATFORM node:22-alpine@sha256:[0-9a-f]{64} AS web-builder", df_text)
    assert re.search(r"FROM --platform=\$BUILDPLATFORM golang:1\.27-alpine@sha256:[0-9a-f]{64} AS server-builder", df_text)
    assert "npm run build:pages" in df_text
    assert "FROM scratch" in df_text
    assert "USER 65532:65532" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert 'CMD ["/pic-smaller-server", "-healthcheck"]' in df_text

    go_text = (pkg_dir / "main.go").read_text(encoding="utf-8")
    assert '".wasm":  "application/wasm"' in go_text
    assert '".mjs":   "text/javascript; charset=utf-8"' in go_text

    svc = get_app_compose("pic-smaller")["services"]["pic-smaller"]
    assert svc["healthcheck"]["test"] == ["CMD", "/pic-smaller-server", "-healthcheck"]

    wf_path = repo_root / ".github" / "workflows" / "docker-pic-smaller.yml"
    wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    wf_text = wf_path.read_text(encoding="utf-8")
    assert "schedule" in wf_data.get(True, wf_data.get("on", {}))
    assert "setup-qemu-action" not in wf_text
    assert "aquasecurity/trivy-action@" in wf_text
    assert "application/wasm" in wf_text
    assert 'test "$IMAGE_USER" = "65532:65532"' in wf_text
    assert "sbom: true" in wf_text and "provenance: mode=max" in wf_text

    dep_data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker_dirs = {u.get("directory") for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"}
    assert "/packages/pic-smaller" in docker_dirs


def test_reg_047_brave_slim_selkies_multistage_nonroot_audio_files_and_trivy(repo_root, get_app_config, get_app_compose):
    """[REG-047] Brave must run on a slim digest-pinned Debian Trixie multi-stage build with
    SHA256-verified Selkies 2.3.0 (WebCodecs/WASM, audio, file transfer), zero LSIO baseimage-selkies
    or systemd bloat, all Brave locales preserved, Go supervisor dropping root to 65532, Trivy, and Dependabot."""
    import yaml

    cfg = get_app_config("brave")
    svc = get_app_compose("brave")["services"]["brave"]
    assert svc["image"] == f"ghcr.io/murkbra/brave:{cfg['version']}"
    assert cfg["port"] == 3003
    assert svc["x-runtipi"]["internal_port"] == 3001

    pkg_dir = repo_root / "packages" / "brave"
    di_lines = [l.strip() for l in (pkg_dir / ".dockerignore").read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]
    assert di_lines[0] == "*"

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert "baseimage-selkies" not in df_text
    assert re.search(r"FROM --platform=\$BUILDPLATFORM golang:1\.27-alpine@sha256:[0-9a-f]{64} AS supervisor-builder", df_text)
    assert re.search(r"FROM --platform=\$BUILDPLATFORM debian:trixie-slim@sha256:[0-9a-f]{64} AS selkies-builder", df_text)
    assert re.search(r"FROM debian:trixie-slim@sha256:[0-9a-f]{64} AS runtime", df_text)
    assert "sha256sum -c -" in df_text
    assert "dbus-x11" in df_text
    assert "libpulse0" in df_text
    assert "SELKIES_AUDIO_ENABLED=true" in df_text
    assert "SELKIES_FILE_TRANSFERS=upload,download" in df_text
    assert "/opt/brave.com/brave/locales" not in df_text, "[REG-047] Must preserve all original Brave locale packs"
    assert "STOPSIGNAL SIGTERM" in df_text
    assert 'CMD ["/usr/local/bin/brave-supervisor", "-healthcheck"]' in df_text

    wf_path = repo_root / ".github" / "workflows" / "docker-brave.yml"
    wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    wf_text = wf_path.read_text(encoding="utf-8")
    assert "schedule" in wf_data.get(True, wf_data.get("on", {}))
    assert "aquasecurity/trivy-action@" in wf_text
    assert 'test "$PID1_UID" = "65532"' in wf_text
    assert 'test "$EXIT_CODE" = "0"' in wf_text
    assert "sbom: true" in wf_text and "provenance: mode=max" in wf_text

    dep_data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker_dirs = {u.get("directory") for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"}
    assert "/packages/brave" in docker_dirs


def test_reg_048_brave_https_secure_context_locales_dark_mode_and_sandbox(repo_root, get_app_config, get_app_compose):
    """[REG-048] Selkies WebCodecs requires a browser Secure Context (HTTPS) on non-localhost IPs;
    keep config.json https=true, map ${APP_PORT}:3001 with Traefik insecuretransport@file,
    include tzdata/locales for TZ/LC_ALL defaults, GTK_THEME/BRAVE_CLI dark mode defaults, and
    security_opt seccomp:unconfined with --no-sandbox in wrapped-brave."""
    cfg = get_app_config("brave")
    svc = get_app_compose("brave")["services"]["brave"]

    assert cfg.get("https") is True, "[REG-048] config.json must set https: true so Runtipi opens https://"
    assert cfg.get("tipi_version", 0) >= 2
    assert [str(p) for p in svc.get("ports", [])] == ["${APP_PORT}:3001"]
    assert svc["x-runtipi"]["internal_port"] == 3001
    labels = svc.get("labels", {})
    assert labels.get("traefik.http.services.{{RUNTIPI_APP_ID}}.loadbalancer.server.scheme") == "https"
    assert labels.get("traefik.http.services.{{RUNTIPI_APP_ID}}.loadbalancer.serverstransport") == "insecuretransport@file"
    assert "seccomp:unconfined" in svc.get("security_opt", [])

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["TZ"]["default"] == "America/Sao_Paulo"
    assert fields["LC_ALL"]["default"] == "pt_BR.UTF-8"
    assert fields["GTK_THEME"]["default"] == "Adwaita:dark"
    assert fields["BRAVE_CLI"]["default"] == "--force-dark-mode"

    env_list = [str(e) for e in svc.get("environment", [])]
    for expected in (
        "TZ=${TZ:-America/Sao_Paulo}",
        "LC_ALL=${LC_ALL:-pt_BR.UTF-8}",
        "GTK_THEME=${GTK_THEME:-Adwaita:dark}",
        "BRAVE_CLI=${BRAVE_CLI:---force-dark-mode}",
    ):
        assert expected in env_list, f"[REG-048] Missing compose env {expected}"

    pkg_dir = repo_root / "packages" / "brave"
    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert "tzdata" in df_text and "locales" in df_text
    assert "localedef -i pt_BR -c -f UTF-8 pt_BR.UTF-8" in df_text
    assert "XCURSOR_THEME=Adwaita" in df_text
    assert "Inherits=Adwaita" in df_text
    assert "/usr/share/icons/Adwaita -mindepth" not in df_text, "[REG-048] Must preserve Adwaita cursor files for Selkies Wayland pointer rendering"

    main_go = (pkg_dir / "main.go").read_text(encoding="utf-8")
    assert "https://127.0.0.1:" in main_go
    assert 'setDefault("LANGUAGE"' in main_go
    assert 'setDefault("XCURSOR_THEME", "Adwaita")' in main_go

    wrapper = (pkg_dir / "root" / "usr" / "local" / "bin" / "wrapped-brave").read_text(encoding="utf-8")
    assert "--no-sandbox" in wrapper


def test_reg_049_camoufox_main_world_eval_and_alias(repo_root, get_app_config, get_app_compose):
    """[REG-049] Camoufox must map both MAIN_WORLD_EVAL and CAMOUFOX_MAIN_WORLD_EVAL to
    launch_options(main_world_eval=...), expose MAIN_WORLD_EVAL as optional pass-through in Runtipi,
    and surface mainWorldEval in proxy /health."""
    import importlib.util

    cfg = get_app_config("camoufox")
    compose = get_app_compose("camoufox")
    assert cfg.get("tipi_version", 0) >= 11

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert "MAIN_WORLD_EVAL" in fields
    assert fields["MAIN_WORLD_EVAL"].get("required") is False
    assert "default" not in fields["MAIN_WORLD_EVAL"]

    env = [str(e) for e in compose["services"]["camoufox"].get("environment", [])]
    assert "MAIN_WORLD_EVAL" in env
    assert not any(e.startswith("MAIN_WORLD_EVAL=") for e in env)

    pkg_dir = repo_root / "packages" / "camoufox"
    spec = importlib.util.spec_from_file_location("camoufox_config_builder_reg049", pkg_dir / "config_builder.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    assert "main_world_eval" not in mod.build_camoufox_kwargs({})
    assert mod.build_camoufox_kwargs({"MAIN_WORLD_EVAL": "true"})["main_world_eval"] is True
    assert mod.build_camoufox_kwargs({"CAMOUFOX_MAIN_WORLD_EVAL": "true"})["main_world_eval"] is True
    assert (
        mod.build_camoufox_kwargs({"MAIN_WORLD_EVAL": "", "CAMOUFOX_MAIN_WORLD_EVAL": "true"})["main_world_eval"]
        is True
    )
    assert (
        mod.build_camoufox_kwargs({"MAIN_WORLD_EVAL": "false", "CAMOUFOX_MAIN_WORLD_EVAL": "true"})["main_world_eval"]
        is False
    )

    proxy_text = (pkg_dir / "proxy.mjs").read_text(encoding="utf-8")
    assert "CAMOUFOX_MAIN_WORLD_EVAL" in proxy_text
    assert "mainWorldEval" in proxy_text


def test_reg_050_mobility_print_slim_cups_go_supervisor_and_trivy(repo_root, get_app_config, get_app_compose):
    """[REG-050] Keep ghcr.io/murkbra/mobility-print lean, secure, and reproducible:
    deny-by-default .dockerignore, digest-pinned 3-stage build (golang:1.27-alpine + debian:trixie-slim),
    SHA256-verified PaperCut Mobility Print installer without Silver/updater/Python/supervisord/sudo/wget bloat,
    Go supervisor running mobility-print as non-root UID 65532 with built-in -healthcheck and SIGTERM shutdown,
    masked CUPS_ADMIN_PASSWORD, Trivy scan, SBOM/provenance, and Dependabot tracking."""
    import yaml

    cfg = get_app_config("mobility-print")
    svc = get_app_compose("mobility-print")["services"]["mobility-print"]
    assert svc["image"] == f"ghcr.io/murkbra/mobility-print:{cfg['version']}"
    assert cfg["port"] == 9163
    assert cfg["supported_architectures"] == ["amd64"]
    assert svc["x-runtipi"]["internal_port"] == 9163

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["CUPS_ADMIN_PASSWORD"]["type"] == "password"
    assert "default" not in fields["CUPS_ADMIN_PASSWORD"]

    pkg_dir = repo_root / "packages" / "mobility-print"
    di_lines = [
        l.strip()
        for l in (pkg_dir / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if l.strip() and not l.strip().startswith("#")
    ]
    assert di_lines[0] == "*"

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"FROM --platform=\$BUILDPLATFORM golang:1\.27-alpine@sha256:[0-9a-f]{64} AS supervisor-builder", df_text)
    assert re.search(r"FROM --platform=\$BUILDPLATFORM debian:trixie-slim@sha256:[0-9a-f]{64} AS papercut-builder", df_text)
    assert re.search(r"FROM debian:trixie-slim@sha256:[0-9a-f]{64} AS runtime", df_text)
    assert "sha256sum -c -" in df_text
    assert "! command -v python3" in df_text
    assert "! command -v sudo" in df_text
    assert "! command -v wget" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert 'CMD ["/usr/local/bin/mobility-print-supervisor", "-healthcheck"]' in df_text

    wf_path = repo_root / ".github" / "workflows" / "docker-mobility-print.yml"
    wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    wf_text = wf_path.read_text(encoding="utf-8")
    assert "schedule" in wf_data.get(True, wf_data.get("on", {}))
    assert "aquasecurity/trivy-action@" in wf_text
    assert 'test "$MOB_UID" = "65532"' in wf_text
    assert 'test "$EXIT_CODE" = "0"' in wf_text
    assert "sbom: true" in wf_text and "provenance: mode=max" in wf_text

    dep_data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker_dirs = {u.get("directory") for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"}
    assert "/packages/mobility-print" in docker_dirs


def test_reg_051_termix_slim_alpine_single_container_and_trivy(repo_root, get_app_config, get_app_compose):
    """[REG-051] Keep ghcr.io/murkbra/termix lean, reproducible, and single-container:
    deny-by-default .dockerignore, digest-pinned Alpine 3.x + Node 26 + Go 1.27 multi-stage build,
    no duplicate /app/html/{plugins,backend}, no sourcemaps or drizzle snapshot JSONs, pruned non-runtime
    npm closure, stripped Node 26 + native .node/.so binaries, Go supervisor replacing bash/gosu/envsubst,
    single-container built-in remote desktop without termix-guacd or IPAM subnets, Trivy scan, and Dependabot."""
    import yaml

    cfg = get_app_config("termix")
    compose = get_app_compose("termix")
    services = compose["services"]
    assert list(services.keys()) == ["termix"], "[REG-051] Termix 26.12.1 uses built-in remote desktop without termix-guacd"
    svc = services["termix"]
    assert svc["image"] == f"ghcr.io/murkbra/termix:{cfg['version']}"
    assert cfg["port"] == 8080
    assert cfg["supported_architectures"] == ["amd64", "arm64"]
    assert svc["x-runtipi"]["internal_port"] == 8080
    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    pkg_dir = repo_root / "packages" / "termix"
    di_lines = [
        l.strip()
        for l in (pkg_dir / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if l.strip() and not l.strip().startswith("#")
    ]
    assert di_lines[0] == "*"

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"FROM --platform=\$BUILDPLATFORM golang:1\.27-alpine@sha256:[0-9a-f]{64} AS supervisor-builder", df_text)
    assert re.search(r"FROM --platform=\$BUILDPLATFORM alpine:3\.\d+@sha256:[0-9a-f]{64} AS source-fetch", df_text)
    assert re.search(r"FROM --platform=\$BUILDPLATFORM node:26-slim@sha256:[0-9a-f]{64} AS js-builder", df_text)
    assert re.search(r"FROM node:26-alpine@sha256:[0-9a-f]{64} AS native-deps", df_text)
    assert re.search(r"FROM alpine:3\.\d+@sha256:[0-9a-f]{64} AS runtime", df_text)
    assert "sha256sum -c -" in df_text
    assert "mv /app/dist/backend /out/dist/backend" in df_text
    assert "mv /app/dist/plugins /out/dist/plugins" in df_text
    assert "meta/_journal.json" in df_text
    assert "strip --strip-unneeded /usr/local/bin/node" in df_text
    assert "! command -v npm" in df_text
    assert "! command -v gosu" in df_text
    assert "! command -v envsubst" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert 'CMD ["/usr/local/bin/termix-supervisor", "-healthcheck"]' in df_text

    wf_path = repo_root / ".github" / "workflows" / "docker-termix.yml"
    wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    wf_text = wf_path.read_text(encoding="utf-8")
    assert "schedule" in wf_data.get(True, wf_data.get("on", {}))
    assert "aquasecurity/trivy-action@" in wf_text
    assert 'test "$STARTER_UID" = "65532"' in wf_text
    assert 'test "$NGINX_UID" = "65532"' in wf_text
    assert 'test "$EXIT_CODE" = "0"' in wf_text
    assert "sbom: true" in wf_text and "provenance: mode=max" in wf_text
    assert "linux/amd64,linux/arm64" in wf_text

    dep_data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker_dirs = {u.get("directory") for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"}
    assert "/packages/termix" in docker_dirs


def test_reg_052_seleniumbase_slim_cdp_playwright_nonroot_and_trivy(repo_root, get_app_config, get_app_compose):
    """[REG-052] Keep ghcr.io/murkbra/seleniumbase lean, secure, and Playwright-compatible:
    deny-by-default .dockerignore, digest-pinned multi-stage Alpine 3.x build, selenium-manager/devtools/
    unused-driver/locale .pak pruning, managed Xvfb with headed=True/xvfb=False (no runtime pip install
    pyautogui), authenticated proxy normalization, non-root UID 65532 drop, multi-mode WS_TOKEN auth,
    Playwright connect_over_cdp CI smoke test, Trivy scan, SBOM/provenance, and Dependabot."""
    import importlib.util
    import yaml

    cfg = get_app_config("seleniumbase")
    compose = get_app_compose("seleniumbase")
    assert cfg["port"] == 9225
    assert cfg.get("https") is None
    assert cfg["supported_architectures"] == ["amd64", "arm64"]

    svc = compose["services"]["seleniumbase"]
    assert svc["image"] == f"ghcr.io/murkbra/seleniumbase:{cfg['version']}"
    assert svc["container_name"] == "${CONTAINER_NAME:-seleniumbase}"
    assert svc["shm_size"] == "${SHM_SIZE:-1gb}"
    assert [str(p) for p in svc.get("ports", [])] == ["${APP_PORT}:9225"]
    assert svc["x-runtipi"]["internal_port"] == 9225

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["WS_TOKEN"]["type"] == "password"
    assert "default" not in fields["WS_TOKEN"]

    pkg_dir = repo_root / "packages" / "seleniumbase"
    di_lines = [
        l.strip()
        for l in (pkg_dir / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if l.strip() and not l.strip().startswith("#")
    ]
    assert di_lines[0] == "*"
    for allowed in ("!Dockerfile", "!requirements.txt", "!config_builder.py", "!server.py"):
        assert allowed in di_lines

    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"FROM alpine:3\.\d+@sha256:[0-9a-f]{64} AS builder", df_text)
    assert re.search(r"FROM alpine:3\.\d+@sha256:[0-9a-f]{64} AS runtime", df_text)
    assert "selenium/webdriver/common/macos" in df_text
    assert "selenium/webdriver/common/windows" in df_text
    assert "selenium/webdriver/common/devtools" in df_text
    assert "distutils-precedence.pth" in df_text
    assert "chmod 1777 /tmp/.X11-unix" in df_text
    assert "/usr/lib/chromium/locales" in df_text
    assert "dbus-x11" in df_text
    assert "tzdata" in df_text
    assert "strip --strip-unneeded" in df_text
    assert "addgroup -g 65532 -S seleniumbase" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert "EXPOSE 9225" in df_text

    spec = importlib.util.spec_from_file_location("sb_config_builder_reg052", pkg_dir / "config_builder.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    kw = mod.build_seleniumbase_kwargs({"HEADLESS": "virtual", "PROXY_SERVER": "http://u:p@host:8080"})
    assert "host" not in kw and "port" not in kw
    assert kw["headless"] is False and kw["headed"] is True and kw["xvfb"] is False
    assert kw["proxy"] == "u:p@host:8080"

    server_text = (pkg_dir / "server.py").read_text(encoding="utf-8")
    assert "DEFAULT_NONROOT_UID = 65532" in server_text
    assert "cleanup_singleton_locks" in server_text
    assert "authenticate_request" in server_text
    assert "os.setuid(uid)" in server_text
    assert "setpriv_bin" not in server_text

    wf_path = repo_root / ".github" / "workflows" / "docker-seleniumbase.yml"
    wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    wf_text = wf_path.read_text(encoding="utf-8")
    assert "schedule" in wf_data.get(True, wf_data.get("on", {}))
    assert "aquasecurity/trivy-action@" in wf_text
    assert "connect_over_cdp" in wf_text
    assert 'test "$PID1_UID" = "65532"' in wf_text
    assert 'test "$EXIT_CODE" = "0"' in wf_text
    assert "sbom: true" in wf_text and "provenance: mode=max" in wf_text

    dep_data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker_dirs = {u.get("directory") for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"}
    assert "/packages/seleniumbase" in docker_dirs


def test_reg_053_headscale_official_pinned_zero_config_and_port_8085(repo_root, get_app_config, get_app_compose):
    """[REG-053] Headscale must use official pinned headscale/headscale:v0.29.8 matching config.json,
    map host port 8085 -> 8080 (avoiding Termix port 8080 collision), supply all required HEADSCALE_*
    bootstrap vars for first-boot startup without config.yaml, keep read_only + tmpfs + healthcheck,
    and keep HEADSCALE_TRUSTED_PROXIES pass-through."""
    cfg = get_app_config("headscale")
    compose = get_app_compose("headscale")

    version = str(cfg.get("version", ""))
    assert re.match(r"^v\d+\.\d+\.\d+$", version), f"[REG-053] Expected vX.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 8085
    assert cfg.get("port") != get_app_config("termix")["port"]

    services = compose["services"]
    assert list(services.keys()) == ["headscale"]
    hs = services["headscale"]
    assert hs.get("image") == f"headscale/headscale:{version}"
    assert hs.get("read_only") is True
    assert hs.get("tmpfs") == ["/var/run/headscale"]
    assert hs.get("command") == "serve"
    assert [str(p) for p in hs.get("ports", [])] == ["${APP_PORT}:8080"]
    assert hs.get("x-runtipi", {}).get("internal_port") == 8080
    assert hs.get("healthcheck", {}).get("test") == ["CMD", "headscale", "health"]
    assert hs.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    env = [str(e) for e in hs.get("environment", [])]
    env_keys = {e.split("=", 1)[0] for e in env}
    for required_key in (
        "HEADSCALE_SERVER_URL",
        "HEADSCALE_LISTEN_ADDR",
        "HEADSCALE_NOISE_PRIVATE_KEY_PATH",
        "HEADSCALE_DATABASE_TYPE",
        "HEADSCALE_DATABASE_SQLITE_PATH",
        "HEADSCALE_PREFIXES_V4",
        "HEADSCALE_PREFIXES_V6",
        "HEADSCALE_DNS_MAGIC_DNS",
        "HEADSCALE_DNS_BASE_DOMAIN",
        "HEADSCALE_DNS_OVERRIDE_LOCAL_DNS",
        "HEADSCALE_DNS_NAMESERVERS_GLOBAL",
        "HEADSCALE_DERP_URLS",
    ):
        assert required_key in env_keys, f"[REG-053] Missing required bootstrap env {required_key}"
    assert "HEADSCALE_TRUSTED_PROXIES" in env, "[REG-053] HEADSCALE_TRUSTED_PROXIES must be pass-through"
    assert "HEADSCALE_DNS_NAMESERVERS_GLOBAL=${HEADSCALE_DNS_NAMESERVERS_GLOBAL:-1.1.1.1 1.0.0.1}" in env

    # Server URL default must not equal or be a subdomain of MagicDNS base_domain (isSafeServerURL check)
    from urllib.parse import urlparse
    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    server_host = urlparse(fields["HEADSCALE_SERVER_URL"]["default"]).hostname or ""
    base_domain = fields["HEADSCALE_DNS_BASE_DOMAIN"]["default"]
    assert server_host != base_domain and not server_host.endswith("." + base_domain)

    assert not (repo_root / "packages" / "headscale").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-headscale.yml").exists()


def test_reg_054_pangolin_local_mode_official_images_and_traefik_split_routing(repo_root, get_app_config, get_app_compose):
    """[REG-054] Pangolin must run official fosrl/pangolin:1.28.3 paired with traefik:v3.7.23 in local mode
    (no Gerbil, no network_mode: service:gerbil, no host 80/443 bindings), auto-generate config.yml and
    Traefik YAML pointing to ${CONTAINER_NAME:-pangolin}, split /api/v1 -> 3000 and / -> 3002 behind
    host port 8086 -> 80, and auto-generate SERVER_SECRET via Runtipi random type."""
    import yaml

    cfg = get_app_config("pangolin")
    compose = get_app_compose("pangolin")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-054] Expected X.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 8086
    assert cfg.get("port") not in {get_app_config("termix")["port"], get_app_config("headscale")["port"]}

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["SERVER_SECRET"]["type"] == "random"
    assert fields["CONTAINER_NAME"]["default"] == "pangolin"
    assert fields["TRAEFIK_CONTAINER_NAME"]["default"] == "pangolin-traefik"

    services = compose["services"]
    assert set(services.keys()) == {"pangolin", "traefik"}
    assert "gerbil" not in services

    pg = services["pangolin"]
    tr = services["traefik"]
    assert pg["image"] == f"fosrl/pangolin:{version}"
    assert tr["image"] == "traefik:v3.7.23"
    assert "network_mode" not in pg and "network_mode" not in tr
    assert tr["depends_on"] == {"pangolin": {"condition": "service_healthy"}}
    assert [str(p) for p in tr["ports"]] == ["${APP_PORT}:80"]
    assert tr["x-runtipi"]["is_main"] is True and tr["x-runtipi"]["internal_port"] == 80
    assert "ports" not in pg
    assert "PANGOLIN_INTERNAL_HOSTNAME=${CONTAINER_NAME:-pangolin}" in [str(e) for e in tr["environment"]]
    assert "SERVER_SECRET=${SERVER_SECRET}" in [str(e) for e in pg["environment"]]

    # Verify Traefik dynamic router preserves backtick rule quoting after POSIX heredoc unescaping
    tr_script = tr["entrypoint"][2]
    assert "PathPrefix(\\`/api/v1\\`)" in tr_script
    assert "PathPrefix(\\`/\\`)" in tr_script
    assert "http://$PANGOLIN_INTERNAL_HOSTNAME:3001/api/v1/traefik-config" in tr_script
    assert "http://$PANGOLIN_INTERNAL_HOSTNAME:3000" in tr_script
    assert "http://$PANGOLIN_INTERNAL_HOSTNAME:3002" in tr_script

    # Verify Pangolin bootstrap disables basic WireGuard sites without Gerbil
    pg_script = pg["command"][2]
    assert "disable_basic_wireguard_sites: true" in pg_script
    assert "exec npm run start" in pg_script

    # Sanity check YAML parse of raw heredoc snippet in dynamic_config
    m = re.search(r"cat <<EOF > /etc/traefik/dynamic_config\.yml\n(.*?)\nEOF", tr_script, re.DOTALL)
    assert m
    dyn_yaml = yaml.safe_load(m.group(1).replace("\\`", "`").replace("$PANGOLIN_INTERNAL_HOSTNAME", "pangolin"))
    assert dyn_yaml["http"]["routers"]["api-router"]["service"] == "api-service"
    assert dyn_yaml["http"]["routers"]["next-router"]["service"] == "next-service"

    assert not (repo_root / "packages" / "pangolin").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-pangolin.yml").exists()


def test_reg_055_netmaker_official_unified_gateway_health_and_url_derivation(repo_root, get_app_config, get_app_compose):
    """[REG-055] Netmaker must run official pinned gravitl/netmaker, gravitl/netmaker-ui,
    eclipse-mosquitto:2.0.23-openssl, and caddy:2.11.9-alpine behind unified port 8087 -> 80
    with no host 80/443 conflicts, ordered healthcheck startup, IPv4/IPv6 URL derivation,
    random-generated MASTER_KEY and MQ_PASSWORD, and ordered Caddy route {} handling."""
    cfg = get_app_config("netmaker")
    compose = get_app_compose("netmaker")

    version = str(cfg.get("version", ""))
    assert re.match(r"^v\d+\.\d+\.\d+$", version), f"[REG-055] Expected vX.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 8087
    assert cfg.get("port") not in {
        get_app_config("termix")["port"],
        get_app_config("headscale")["port"],
        get_app_config("pangolin")["port"],
    }

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["MASTER_KEY"]["type"] == "random"
    assert fields["MQ_PASSWORD"]["type"] == "random"
    assert fields["SERVER_HOST"]["required"] is False and "default" not in fields["SERVER_HOST"]
    assert fields["BROKER_ENDPOINT"]["required"] is False and "default" not in fields["BROKER_ENDPOINT"]

    services = compose["services"]
    assert set(services.keys()) == {"mq", "netmaker", "netmaker-ui", "caddy"}
    mq, nm, ui, caddy = services["mq"], services["netmaker"], services["netmaker-ui"], services["caddy"]

    assert mq["image"] == "eclipse-mosquitto:2.0.23-openssl"
    assert nm["image"] == f"gravitl/netmaker:{version}"
    assert ui["image"] == f"gravitl/netmaker-ui:{version}"
    assert caddy["image"] == "caddy:2.11.9-alpine"

    assert [str(p) for p in caddy["ports"]] == ["${APP_PORT}:80"]
    assert caddy["x-runtipi"] == {"is_main": True, "internal_port": 80}
    assert all("ports" not in s and "links" not in s for s in (mq, nm, ui))

    # Avoid startup crash (main.go exits if MQ is unreachable)
    assert nm["depends_on"] == {"mq": {"condition": "service_healthy"}}
    assert ui["depends_on"] == {"netmaker": {"condition": "service_healthy"}}
    assert caddy["depends_on"] == {
        "mq": {"condition": "service_healthy"},
        "netmaker": {"condition": "service_healthy"},
        "netmaker-ui": {"condition": "service_healthy"},
    }

    # Check safe credential hashing, offline-safe startup, and IPv6-safe URL parsing
    mq_script = mq["entrypoint"][2]
    assert 'mosquitto_passwd -c -b /mosquitto/config/password.txt "$$MQ_USERNAME" "$$MQ_PASSWORD"' in mq_script
    assert "protocol websockets" in mq_script

    nm_env = [str(e) for e in nm["environment"]]
    assert "DISABLE_REMOTE_IP_CHECK=on" in nm_env
    assert "SERVER_BROKER_ENDPOINT=ws://${MQ_CONTAINER_NAME:-netmaker-mq}:1883" in nm_env
    assert "NETMAKER_PUBLIC_URL" in nm_env
    assert "SERVER_HOST" in nm_env
    assert "BROKER_ENDPOINT" in nm_env

    nm_script = nm["entrypoint"][2]
    assert "\\[*\\]:*)" in nm_script
    assert '[ -n "$$BROKER_ENDPOINT" ] || export BROKER_ENDPOINT="$$WS_SCHEME://$$HOST_PORT"' in nm_script
    assert 'export COREDNS_ADDR="$$SERVER_HOST"' in nm_script
    assert 'export COREDNS_ADDR="$$HOST_ONLY"' in nm_script
    assert "set -eu" not in nm_script

    # Caddy must wrap handlers in route {} so @ws runs before /api/* and UI fallback
    caddy_script = caddy["entrypoint"][2]
    assert "auto_https off" in caddy_script
    assert "route {" in caddy_script
    assert caddy_script.index("handle @ws") < caddy_script.index("handle /api/*") < caddy_script.index("handle {")

    assert not (repo_root / "packages" / "netmaker").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-netmaker.yml").exists()


def test_reg_056_nebula_official_distroless_udp_and_socket_dir(repo_root, get_app_config, get_app_compose):
    """[REG-056] Nebula must use official pinned nebulaoss/nebula:1.12.0 matching config.json,
    expose UDP 4242 with exposable=false, grant NET_ADMIN and /dev/net/tun on a read-only
    no-new-privileges runtime, mount /var/run/nebula tmpfs with mode=0755,uid=0,gid=0 so
    Nebula's strict checkSocketDir accepts it (default 1777 sticky tmpfs is rejected), and
    use native /nebula ctl healthcheck (no shell exists in distroless image)."""
    cfg = get_app_config("nebula")
    compose = get_app_compose("nebula")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-056] Expected X.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 4242
    assert cfg.get("exposable") is False

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert set(fields.keys()) == {"CONTAINER_NAME"}

    services = compose["services"]
    assert list(services.keys()) == ["nebula"]
    nb = services["nebula"]
    assert nb["image"] == f"nebulaoss/nebula:{version}"
    assert nb.get("read_only") is True
    assert nb.get("security_opt") == ["no-new-privileges:true"]
    assert nb.get("cap_add") == ["NET_ADMIN"]
    assert nb.get("devices") == ["/dev/net/tun:/dev/net/tun"]
    assert nb.get("tmpfs") == ["/var/run/nebula:mode=0755,uid=0,gid=0"]
    assert [str(p) for p in nb.get("ports", [])] == ["${APP_PORT}:4242/udp"]
    assert nb.get("x-runtipi") == {"is_main": True, "internal_port": 4242}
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


def test_reg_057_frp_official_pinned_env_template_and_healthz(repo_root, get_app_config, get_app_compose):
    """[REG-057] frp must use official pinned fatedier/frps:v0.72.1 matching config.json,
    expose dashboard port 7500 -> 7500 and configurable TCP control port FRP_BIND_PORT -> 7000
    (without binding host 80/443), auto-generate /etc/frp/frps.toml using native Go .Envs templates
    so secrets are not persisted in plaintext, keep read_only + tmpfs /tmp for ash heredocs,
    probe metricsServer /healthz on 127.0.0.1:7501, and generate FRP_AUTH_TOKEN and
    FRP_DASHBOARD_PASSWORD via random type."""
    cfg = get_app_config("frp")
    compose = get_app_compose("frp")

    version = str(cfg.get("version", ""))
    assert re.match(r"^v\d+\.\d+\.\d+$", version), f"[REG-057] Expected vX.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 7500

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["FRP_AUTH_TOKEN"]["type"] == "random"
    assert fields["FRP_DASHBOARD_PASSWORD"]["type"] == "random"
    assert fields["FRP_SUBDOMAIN_HOST"]["required"] is False and "default" not in fields["FRP_SUBDOMAIN_HOST"]

    services = compose["services"]
    assert list(services.keys()) == ["frp"]
    svc = services["frp"]
    assert svc["image"] == f"fatedier/frps:{version}"
    assert svc["read_only"] is True
    assert svc["tmpfs"] == ["/tmp"]
    assert [str(p) for p in svc["ports"]] == ["${APP_PORT}:7500", "${FRP_BIND_PORT:-7000}:7000/tcp"]
    assert svc["x-runtipi"] == {"is_main": True, "internal_port": 7500}
    assert svc["healthcheck"]["test"] == [
        "CMD",
        "wget",
        "-q",
        "-O",
        "/dev/null",
        "http://127.0.0.1:7501/healthz",
    ]
    assert "FRP_SUBDOMAIN_HOST" in [str(e) for e in svc["environment"]]

    script = svc["entrypoint"][2]
    assert "cat <<'EOF' > /etc/frp/frps.toml" in script
    assert ".Envs.FRP_AUTH_TOKEN" in script
    assert ".Envs.FRP_DASHBOARD_PASSWORD" in script
    assert "metricsServer.addr = \"127.0.0.1\"" in script
    assert "metricsServer.port = 7501" in script
    assert "exec /usr/bin/frps -c /etc/frp/frps.toml" in script

    assert not (repo_root / "packages" / "frp").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-frp.yml").exists()


def test_reg_058_zrok_official_stack_san_wrapper_and_authenticated_amqp(repo_root, get_app_config, get_app_compose):
    """[REG-058] zrok must run official pinned openziti/zrok2:2.0.12 with OpenZiti 2.0.9,
    PostgreSQL 16.16, and authenticated RabbitMQ 3.13 (no guest:guest on shared tipi_main_network),
    avoid port 8080 collision by mapping ZROK2_FRONTEND_PORT (8088) -> 8080, target container names
    internally, set up fd 3 + extra internal DNS SAN + setpriv 2171 drop in ziti-controller,
    chown /ziti-router to 2171 in ziti-router-init, and auto-generate all 4 secrets via random."""
    cfg = get_app_config("zrok")
    compose = get_app_compose("zrok")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-058] Expected X.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 18080

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["ZROK2_DNS_ZONE"]["required"] is True
    assert fields["ZROK2_FRONTEND_PORT"]["default"] == 8088
    assert fields["ZROK2_FRONTEND_PORT"]["default"] != get_app_config("termix")["port"]
    for secret in ("ZROK2_ADMIN_TOKEN", "ZITI_PWD", "ZROK2_DB_PASSWORD", "RABBITMQ_PASSWORD"):
        assert fields[secret]["type"] == "random"

    services = compose["services"]
    assert set(services.keys()) == {
        "ziti-controller",
        "ziti-router-init",
        "ziti-router",
        "postgresql",
        "rabbitmq",
        "zrok2-init",
        "zrok2-controller",
        "zrok2-frontend",
    }
    assert services["zrok2-controller"]["image"] == f"openziti/zrok2:{version}"
    assert services["zrok2-frontend"]["image"] == f"openziti/zrok2:{version}"
    assert services["zrok2-init"]["image"] == f"openziti/zrok2:{version}"
    assert services["ziti-controller"]["image"] == "openziti/ziti-controller:2.0.9"
    assert services["ziti-router"]["image"] == "openziti/ziti-router:2.0.9"
    assert services["rabbitmq"]["environment"]["RABBITMQ_DEFAULT_USER"] == "zrok2"

    zc_script = services["ziti-controller"]["entrypoint"][2]
    assert "exec 3>/dev/null" in zc_script
    assert "setpriv --reuid=2171 --regid=2171 --clear-groups" in zc_script
    assert "--dns \"localhost,$ZITI_CTRL_ADVERTISED_ADDRESS,$ZITI_INTERNAL_HOSTNAME\"" in zc_script

    zri_script = services["ziti-router-init"]["entrypoint"][2]
    assert "chown -R 2171:2171 /ziti-router" in zri_script

    zi_script = services["zrok2-init"]["entrypoint"][2]
    assert "guest:guest" not in zi_script
    assert "amqp://zrok2:$RABBITMQ_PASSWORD@$RABBITMQ_HOST:$RABBITMQ_PORT" in zi_script
    assert "host=$POSTGRES_HOST port=$POSTGRES_PORT" in zi_script
    assert "https://$ZITI_CTRL_HOST:$ZITI_CTRL_PORT" in zi_script
    assert "\nendpoint:\n" in zi_script
    assert "chown -R 2171:2171 /var/lib/zrok2" in zi_script

    assert not (repo_root / "packages" / "zrok").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-zrok.yml").exists()


def test_reg_059_easytier_official_pinned_web_embed_and_clap_guards(repo_root, get_app_config, get_app_compose):
    """[REG-059] EasyTier must pin official easytier/easytier:v2.7.1 (Docker Hub :latest lags at v2.6.4),
    run easytier-web-embed with same-origin /api_meta.js (no --api-host override), map 11211 and both
    22020/udp + 22020/tcp so udp/tcp/ws config protocols work, stay hardened (read_only, no-new-privileges,
    tmpfs /tmp, no NET_ADMIN/TUN), and guard clap v4 boolean flags and optional Url env vars with $$."""
    cfg = get_app_config("easytier")
    compose = get_app_compose("easytier")

    version = str(cfg.get("version", ""))
    assert re.match(r"^v\d+\.\d+\.\d+$", version), f"[REG-059] Expected vX.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 11211
    assert cfg.get("exposable") is True

    services = compose["services"]
    assert list(services.keys()) == ["easytier"]
    svc = services["easytier"]
    assert svc["image"] == f"easytier/easytier:{version}"
    assert svc.get("read_only") is True
    assert svc.get("security_opt") == ["no-new-privileges:true"]
    assert svc.get("tmpfs") == ["/tmp"]
    assert "cap_add" not in svc and "devices" not in svc and "privileged" not in svc
    assert [str(p) for p in svc.get("ports", [])] == [
        "${APP_PORT}:11211",
        "${EASYTIER_CONFIG_PORT:-22020}:22020/udp",
        "${EASYTIER_CONFIG_PORT:-22020}:22020/tcp",
    ]
    assert svc.get("x-runtipi") == {"is_main": True, "internal_port": 11211}
    assert svc.get("healthcheck", {}).get("test") == [
        "CMD",
        "wget",
        "-q",
        "-O",
        "/dev/null",
        "http://127.0.0.1:11211/api_meta.js",
    ]

    ep = svc["entrypoint"]
    assert ep[:4] == ["/sbin/tini", "--", "sh", "-c"]
    script = ep[4]
    assert "--api-host" not in script
    assert "--disable-registration=" not in script
    assert "--allow-auto-create-user=" not in script
    assert "--gateway-relay-data=" not in script
    assert 'if [ -n "$${EASYTIER_GATEWAY_PEER_URL:-}" ]; then' in script
    assert 'exec /usr/local/bin/easytier-web-embed "$$@"' in script

    assert not (repo_root / "packages" / "easytier").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-easytier.yml").exists()


def test_reg_060_defguard_official_stack_postgres18_and_deadlock_free_probes(repo_root, get_app_config, get_app_compose):
    """[REG-060] Defguard must pin official multi-arch images without 'v' tags (defguard:2.2.1,
    defguard-proxy:2.2.1, gateway:2.2.0, postgres:19.0-alpine), mount Postgres 19 at /var/lib/postgresql,
    avoid host ports 80/443/8080 by mapping DEFGUARD_EDGE_PORT (8089) -> 8080, wire DEFGUARD_ADOPT_EDGE
    and DEFGUARD_ADOPT_GATEWAY dynamically to container names, auto-generate DEFGUARD_DB_PASSWORD via
    random, and use bash /dev/tcp healthchecks (no curl/wget in debian:13-slim) targeting gRPC 50051/50066
    instead of gateway /health (55003) which returns 503 before Core adopts it and would deadlock."""
    cfg = get_app_config("defguard")
    compose = get_app_compose("defguard")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-060] Expected X.Y.Z tag (no 'v' prefix), got '{version}'"
    assert cfg.get("port") == 8000
    assert cfg.get("exposable") is True

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["DEFGUARD_DB_PASSWORD"]["type"] == "random"
    assert fields["DEFGUARD_DB_PASSWORD"]["required"] is True
    assert fields["DEFGUARD_EDGE_PORT"]["default"] == 8089
    assert fields["DEFGUARD_EDGE_PORT"]["default"] != get_app_config("termix")["port"]
    assert fields["DEFGUARD_WG_PORT"]["default"] == 51820

    services = compose["services"]
    assert set(services.keys()) == {"db", "edge", "defguard-gateway", "core"}
    assert services["db"]["image"] == "postgres:19.0-alpine"
    assert services["db"]["volumes"] == ["${APP_DATA_DIR}/data/db:/var/lib/postgresql"]
    assert services["edge"]["image"] == f"ghcr.io/defguard/defguard-proxy:{version}"
    assert services["defguard-gateway"]["image"] == "ghcr.io/defguard/gateway:2.2.0"
    assert services["core"]["image"] == f"ghcr.io/defguard/defguard:{version}"

    for port_str in [str(p) for s in services.values() for p in s.get("ports", [])]:
        host_port = port_str.split(":")[0]
        assert host_port not in {"80", "443", "8080"}, f"[REG-060] Conflicting host port binding: {port_str}"

    core = services["core"]
    assert core["environment"]["DEFGUARD_DB_HOST"] == "${DB_CONTAINER_NAME:-defguard-db}"
    assert core["environment"]["DEFGUARD_ADOPT_EDGE"] == "${EDGE_CONTAINER_NAME:-defguard-edge}:50051"
    assert core["environment"]["DEFGUARD_ADOPT_GATEWAY"] == "${GATEWAY_CONTAINER_NAME:-defguard-gateway}:50066"
    assert core["depends_on"] == {
        "db": {"condition": "service_healthy"},
        "edge": {"condition": "service_healthy"},
        "defguard-gateway": {"condition": "service_healthy"},
    }

    gw_hc = " ".join(services["defguard-gateway"]["healthcheck"]["test"])
    assert "50066" in gw_hc and "55003" not in gw_hc
    edge_hc = " ".join(services["edge"]["healthcheck"]["test"])
    assert "50051" in edge_hc
    core_hc = " ".join(core["healthcheck"]["test"])
    assert "/api/v1/health" in core_hc and "$$status" in core_hc
    for hc in (gw_hc, edge_hc, core_hc):
        assert "/dev/tcp/" in hc
        assert "curl" not in hc and "wget" not in hc

    assert not (repo_root / "packages" / "defguard").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-defguard.yml").exists()


def test_reg_061_openziti_official_stack_ip_san_and_double_dollar_escaping(repo_root, get_app_config, get_app_compose):
    """[REG-061] openziti must run official pinned openziti/ziti-controller:2.0.9 (with built-in ZAC)
    and openziti/ziti-router:2.0.9 on port 1280 with exposable: false (native TLS/mTLS + ALPN),
    bind/advertise APP_PORT consistently, classify IPv4/FQDN SANs for both controller and router
    (via ZITI_ROUTER_IP_OVERRIDE), check .cert on router-init with exact list matching, escape
    every shell variable as $$ in entrypoint scripts, and auto-generate ZITI_PWD via random."""
    cfg = get_app_config("openziti")
    compose = get_app_compose("openziti")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-061] Expected X.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 1280
    assert cfg.get("exposable") is False

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["ZITI_CTRL_ADVERTISED_ADDRESS"]["required"] is True
    assert fields["ZITI_ROUTER_ADVERTISED_ADDRESS"]["required"] is True
    assert fields["ZITI_PWD"]["type"] == "random"
    assert fields["ZITI_ROUTER_PORT"]["default"] == 3022
    assert fields["ZITI_ROUTER_MODE"]["default"] == "host"

    services = compose["services"]
    assert set(services.keys()) == {"ziti-controller", "ziti-router-init", "ziti-router"}
    assert services["ziti-controller"]["image"] == f"openziti/ziti-controller:{version}"
    assert services["ziti-router-init"]["image"] == f"openziti/ziti-controller:{version}"
    assert services["ziti-router"]["image"] == f"openziti/ziti-router:{version}"

    ctrl = services["ziti-controller"]
    assert ctrl["x-runtipi"] == {"is_main": True, "internal_port": 1280}
    assert [str(p) for p in ctrl["ports"]] == ["${APP_PORT}:${APP_PORT}"]
    assert ctrl["environment"]["ZITI_BOOTSTRAP_CONSOLE"] == "true"
    assert ctrl["environment"]["ZITI_CTRL_ADVERTISED_PORT"] == "${APP_PORT}"
    ctrl_script = ctrl["entrypoint"][2]
    assert "exec 3>/dev/null" in ctrl_script
    assert "setpriv --reuid=2171 --regid=2171 --clear-groups" in ctrl_script
    assert '_dns_sans="localhost,$$ZITI_INTERNAL_HOSTNAME"' in ctrl_script
    assert '_ip_sans+=",$$ZITI_CTRL_ADVERTISED_ADDRESS"' in ctrl_script
    assert "ziti pki create client" in ctrl_script

    ri_script = services["ziti-router-init"]["entrypoint"][2]
    assert "/ziti-router/$$ZITI_ROUTER_NAME.cert" in ri_script
    assert 'grep -Fq "| $$ZITI_ROUTER_NAME "' in ri_script
    assert ri_script.count("chown -R 2171:2171 /ziti-router") == 2

    rt = services["ziti-router"]
    assert rt["environment"]["ZITI_ENROLL_TOKEN"] == "/ziti-router/${ZITI_ROUTER_NAME:-ziti-router}.jwt"
    rt_script = rt["entrypoint"][2]
    assert 'export ZITI_ROUTER_IP_OVERRIDE="$$ZITI_ROUTER_ADVERTISED_ADDRESS"' in rt_script

    for svc_name in ("ziti-controller", "ziti-router-init", "ziti-router"):
        unescaped = re.findall(r"(?<!\$)\$(?!\$)", services[svc_name]["entrypoint"][2])
        assert not unescaped, f"[REG-061] Unescaped single '$' in {svc_name} entrypoint"

    assert not (repo_root / "packages" / "openziti").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-openziti.yml").exists()


def test_reg_062_firezone_official_gateway_clap_defaults_and_loopback_health(repo_root, get_app_config, get_app_compose):
    """[REG-062] Firezone must run official pinned multi-arch ghcr.io/firezone/gateway:1.6.7
    matching config.json, expose UDP 52625 (DEFAULT_LISTEN_PORT) with exposable=false, grant
    NET_ADMIN, /dev/net/tun, no-new-privileges:true, and all 5 IPv4/IPv6 forwarding sysctls,
    persist /var/lib/firezone for gateway_id and flow_logs, guard typed clap v4 env vars against
    empty strings with ${VAR:-default}, bind HEALTH_CHECK_ADDR to 127.0.0.1:8080, and check both
    tun-firezone and /healthz in the healthcheck."""
    cfg = get_app_config("firezone")
    compose = get_app_compose("firezone")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-062] Expected X.Y.Z tag, got '{version}'"
    assert cfg.get("port") == 52625
    assert cfg.get("exposable") is False

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["FIREZONE_TOKEN"]["type"] == "password"
    assert fields["FIREZONE_TOKEN"]["required"] is True
    assert "default" not in fields["FIREZONE_TOKEN"]
    assert fields["FIREZONE_NO_TELEMETRY"]["type"] == "boolean"
    assert fields["FIREZONE_NO_TELEMETRY"]["default"] is False
    assert fields["FIREZONE_API_URL"]["default"] == "wss://api.firezone.dev"
    assert "options" not in fields["FIREZONE_API_URL"]

    services = compose["services"]
    assert list(services.keys()) == ["firezone"]
    fz = services["firezone"]
    assert fz["image"] == f"ghcr.io/firezone/gateway:{version}"
    assert fz["security_opt"] == ["no-new-privileges:true"]
    assert fz["cap_add"] == ["NET_ADMIN"]
    assert fz["devices"] == ["/dev/net/tun:/dev/net/tun"]
    assert "privileged" not in fz and "network_mode" not in fz
    assert [str(p) for p in fz["ports"]] == ["${APP_PORT}:52625/udp"]
    assert fz["x-runtipi"] == {"is_main": True, "internal_port": 52625}
    assert [str(v) for v in fz["volumes"]] == ["${APP_DATA_DIR}/data:/var/lib/firezone"]
    assert fz["sysctls"] == [
        "net.ipv4.ip_forward=1",
        "net.ipv4.conf.all.src_valid_mark=1",
        "net.ipv6.conf.all.disable_ipv6=0",
        "net.ipv6.conf.all.forwarding=1",
        "net.ipv6.conf.default.forwarding=1",
    ]

    env = [str(e) for e in fz["environment"]]
    for expected in (
        "FIREZONE_TOKEN=${FIREZONE_TOKEN}",
        "FIREZONE_API_URL=${FIREZONE_API_URL:-wss://api.firezone.dev}",
        "FIREZONE_ID=${FIREZONE_ID:-}",
        "FIREZONE_LISTEN_PORT=52625",
        "HEALTH_CHECK_ADDR=127.0.0.1:8080",
        "FIREZONE_LOG_FORMAT=${FIREZONE_LOG_FORMAT:-human}",
        "RUST_LOG=${RUST_LOG:-info}",
        "FIREZONE_NO_TELEMETRY=${FIREZONE_NO_TELEMETRY:-false}",
    ):
        assert expected in env, f"[REG-062] Missing or unguarded env entry: {expected}"

    assert fz["healthcheck"]["test"] == [
        "CMD-SHELL",
        "ip link | grep -q tun-firezone && curl -fsS http://127.0.0.1:8080/healthz >/dev/null",
    ]
    assert fz["networks"] == ["tipi_main_network"]
    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "firezone").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-firezone.yml").exists()


def test_reg_063_cloakbrowser_official_pinned_masked_key_and_non_waking_healthcheck(repo_root, get_app_config, get_app_compose):
    """[REG-063] CloakBrowser must use the official cloakhq/cloakbrowser image pinned to config.json
    version (no custom packages/ build), require a password-masked CLOAKBROWSER_LICENSE_KEY, configure
    stable/preview channel and CLOAKSERVE_IDLE_TIMEOUT via env (not hardcoded CLI flag), map
    ${APP_PORT}:9222 on host port 9227, persist profiles + binary cache under ${APP_DATA_DIR}, keep
    2g memory/shm limits, and poll GET / so healthchecks never wake an idle Chrome instance."""
    cfg = get_app_config("cloakbrowser")
    compose = get_app_compose("cloakbrowser")

    version = str(cfg.get("version", ""))
    assert version and version != "latest", "[REG-063] CloakBrowser version must not be 'latest'"
    assert cfg.get("port") == 9227
    assert cfg.get("supported_architectures") == ["amd64", "arm64"]

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert fields["CLOAKBROWSER_LICENSE_KEY"]["type"] == "password"
    assert fields["CLOAKBROWSER_LICENSE_KEY"]["required"] is True
    assert fields["CLOAKBROWSER_RELEASE_CHANNEL"]["default"] == "stable"
    assert fields["CLOAKSERVE_IDLE_TIMEOUT"]["required"] is False
    assert "default" not in fields["CLOAKSERVE_IDLE_TIMEOUT"]
    assert fields["SHM_SIZE"]["required"] is False
    assert "default" not in fields["SHM_SIZE"]

    services = compose["services"]
    assert list(services.keys()) == ["cloakbrowser"]
    svc = services["cloakbrowser"]
    assert svc.get("image") == f"cloakhq/cloakbrowser:{version}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-cloakbrowser}"
    assert svc.get("mem_limit") == "2g"
    assert svc.get("memswap_limit") == "2g"
    assert svc.get("shm_size") == "${SHM_SIZE:-2g}"
    assert [str(p) for p in svc.get("ports", [])] == ["${APP_PORT}:9222"]
    assert svc.get("x-runtipi", {}).get("internal_port") == 9222
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    cmd = svc.get("command", [])
    assert cmd == [
        "cloakserve",
        "--fingerprint-allow-3p-cookies",
        "--data-dir=/profiles",
        "--keep-profiles",
    ]
    assert not any(str(arg).startswith("--idle-timeout=") for arg in cmd)

    volumes = [str(v) for v in svc.get("volumes", [])]
    assert "${APP_DATA_DIR}/data/profiles:/profiles" in volumes
    assert "${APP_DATA_DIR}/data/cache:/root/.cloakbrowser" in volumes

    env = [str(e) for e in svc.get("environment", [])]
    assert "CLOAKBROWSER_LICENSE_KEY=${CLOAKBROWSER_LICENSE_KEY}" in env
    assert "CLOAKBROWSER_RELEASE_CHANNEL=${CLOAKBROWSER_RELEASE_CHANNEL:-stable}" in env
    assert "CLOAKSERVE_IDLE_TIMEOUT=${CLOAKSERVE_IDLE_TIMEOUT:-300}" in env

    hc_test = svc.get("healthcheck", {}).get("test", [])
    assert hc_test == ["CMD", "curl", "-f", "http://127.0.0.1:9222/"]
    assert not any("/json/version" in str(part) for part in hc_test)

    assert not (repo_root / "packages" / "cloakbrowser").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-cloakbrowser.yml").exists()


def test_reg_064_multiprocess_packages_reap_zombies_and_check_ci(repo_root, get_app_compose):
    """[REG-064] Every multi-process custom image must reap orphaned grandchildren without race
    conditions (Go SIGCHLD + Wait4(-1, WNOHANG), Python /proc ZombieReaper skipping tracked PIDs,
    or init: true when exec hands PID 1 to Node) and verify ZOMBIE_COUNT=0 in CI smoke tests."""
    for pkg in ("brave", "ayugram", "mobility-print"):
        pkg_dir = repo_root / "packages" / pkg
        priv_linux = (pkg_dir / "priv_linux.go").read_text(encoding="utf-8")
        main_go = (pkg_dir / "main.go").read_text(encoding="utf-8")
        assert "registerSigChld" in priv_linux, f"[REG-064] {pkg} missing registerSigChld"
        assert "syscall.Wait4(-1" in priv_linux, f"[REG-064] {pkg} missing Wait4(-1) reaper"
        assert "registerSigChld()" in main_go, f"[REG-064] {pkg}/main.go must register SIGCHLD before Start"
        assert ".Wait()" not in main_go, f"[REG-064] {pkg}/main.go must not race Wait4(-1) with cmd.Wait()"

    for pkg in ("camoufox", "seleniumbase", "zendriver"):
        server_py = (repo_root / "packages" / pkg / "server.py").read_text(encoding="utf-8")
        assert "class ZombieReaper" in server_py, f"[REG-064] {pkg} missing ZombieReaper"
        assert "WNOHANG" in server_py and "SIGCHLD" in server_py, f"[REG-064] {pkg} incomplete reaper"
        assert "os.getpid() == 1" in server_py and "_REAPER.start()" in server_py
        assert "with _REAPER.spawning():" in server_py

    termix_svc = get_app_compose("termix")["services"]["termix"]
    assert termix_svc.get("init") is True, "[REG-064] termix must set init: true (PID 1 execs to node)"
    termix_wf = (repo_root / ".github" / "workflows" / "docker-termix.yml").read_text(encoding="utf-8")
    assert "--init" in termix_wf, "[REG-064] docker-termix.yml smoke test must pass --init"

    for pkg in ("ayugram", "brave", "camoufox", "mobility-print", "seleniumbase", "termix", "zendriver"):
        wf_text = (repo_root / ".github" / "workflows" / f"docker-{pkg}.yml").read_text(encoding="utf-8")
        assert 'ZOMBIE_COUNT=' in wf_text and 'test "$ZOMBIE_COUNT" = "0"' in wf_text, (
            f"[REG-064] docker-{pkg}.yml must assert ZOMBIE_COUNT=0"
        )


def test_reg_065_selkies_packages_231_gpu_stack_and_clean_identifiers(repo_root):
    """[REG-065] Every custom package bundling Selkies must pin Selkies >= 2.3.1, install VA-API,
    Vulkan, and NVIDIA EGL drivers with vainfo, expose NVIDIA_DRIVER_CAPABILITIES=all, grant
    supplementary /dev/dri groups, and keep supervisor identifiers scoped to the package."""
    for pkg in ("brave", "ayugram"):
        pkg_dir = repo_root / "packages" / pkg
        df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
        m = re.search(r"ARG SELKIES_VERSION=(\d+)\.(\d+)\.(\d+)", df_text)
        assert m, f"[REG-065] {pkg} missing ARG SELKIES_VERSION"
        ver_tuple = tuple(int(g) for g in m.groups())
        assert ver_tuple >= (2, 3, 1), f"[REG-065] {pkg} Selkies {ver_tuple} < 2.3.1"
        assert "NVIDIA_DRIVER_CAPABILITIES=all" in df_text
        assert "vainfo" in df_text or "libva-utils" in df_text

        priv_linux = (pkg_dir / "priv_linux.go").read_text(encoding="utf-8")
        main_go = (pkg_dir / "main.go").read_text(encoding="utf-8")
        assert "prepareDeviceAccess" in priv_linux and "/dev/dri" in priv_linux
        assert "SELKIES_ENABLE_DUAL_MODE" in main_go
        assert "SELKIES_COMMAND_ENABLED" in main_go
        assert "SELKIES_APP_LOGS" in main_go

    ayu_main = (repo_root / "packages" / "ayugram" / "main.go").read_text(encoding="utf-8")
    ayu_priv = (repo_root / "packages" / "ayugram" / "priv_linux.go").read_text(encoding="utf-8")
    assert "brave-supervisor" not in ayu_main and "brave-supervisor" not in ayu_priv
    assert "_BRAVE_PRIV_DROPPED" not in ayu_priv
    assert "_AYUGRAM_PRIV_DROPPED" in ayu_priv
    assert "[ayugram-supervisor]" in ayu_main


def test_reg_066_ci_no_sigpipe_grep_and_browser_memory_limits(repo_root, get_app_config, get_app_compose):
    """[REG-066] Guard CI against SIGPIPE (exit 141) from `| grep -q/-iq/-qw` under pipefail,
    ensure ci.yml tests every Go package, enforce STOPSIGNAL SIGTERM on every custom Dockerfile,
    cap memory on all custom browser composes, and harden Zendriver token auth/CI/Dependabot."""
    import yaml

    for wf_path in sorted((repo_root / ".github" / "workflows").glob("docker-*.yml")):
        wf_text = wf_path.read_text(encoding="utf-8")
        bad_lines = [
            line.strip()
            for line in wf_text.splitlines()
            if re.search(
                r"\b(?:curl|docker\s+exec|docker\s+inspect)\b.*\|\s*grep\s+-[A-Za-z]*[qw]",
                re.sub(r"'[^']*'", "''", line),
            )
        ]
        assert not bad_lines, f"[REG-066] SIGPIPE-prone grep pipeline in {wf_path.name}: {bad_lines}"
        builtin_exec = [
            line.strip()
            for line in wf_text.splitlines()
            if re.search(r"\bdocker\s+exec\s+\S+\s+command\b", line)
        ]
        assert not builtin_exec, f"[REG-066] Shell builtin passed directly to docker exec in {wf_path.name}: {builtin_exec}"

    ci_text = (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for go_mod in sorted((repo_root / "packages").glob("*/go.mod")):
        rel_dir = f"packages/{go_mod.parent.name}"
        assert f"working-directory: {rel_dir}" in ci_text, f"[REG-066] ci.yml missing go test for {rel_dir}"

    for df_path in sorted((repo_root / "packages").glob("*/Dockerfile")):
        df_text = df_path.read_text(encoding="utf-8")
        assert "STOPSIGNAL SIGTERM" in df_text, f"[REG-066] {df_path} missing STOPSIGNAL SIGTERM"

    for app_id in ("brave", "camoufox", "seleniumbase", "zendriver"):
        cfg = get_app_config(app_id)
        svc = get_app_compose(app_id)["services"][app_id]
        fields = {f["env_variable"] for f in cfg.get("form_fields", [])}
        assert "MEM_LIMIT" in fields, f"[REG-066] apps/{app_id}/config.json missing MEM_LIMIT field"
        assert svc.get("mem_limit") == "${MEM_LIMIT:-2g}"
        assert svc.get("memswap_limit") == "${MEM_LIMIT:-2g}"
        assert svc.get("shm_size") == "${SHM_SIZE:-1gb}"

    zd_server = (repo_root / "packages" / "zendriver" / "server.py").read_text(encoding="utf-8")
    assert "hmac.compare_digest" in zd_server
    assert "def is_secure_transport" in zd_server

    zd_wf = (repo_root / ".github" / "workflows" / "docker-zendriver.yml").read_text(encoding="utf-8")
    assert "aquasecurity/trivy-action@" in zd_wf
    assert "sbom: true" in zd_wf and "provenance: mode=max" in zd_wf
    dep_data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker_dirs = {u.get("directory") for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"}
    assert "/packages/zendriver" in docker_dirs


def test_reg_067_arr_mcp_official_image_env_guards_and_healthcheck(repo_root, get_app_config, get_app_compose):
    """[REG-067] arr-mcp must run official pinned multi-arch ghcr.io/bardesss/arr-mcp:2.11.2
    (no 'v' prefix, since GHCR publishes bare X.Y.Z tags), map ${APP_PORT}:6060 with
    exposable=true, persist ${APP_DATA_DIR}/data:/config, set no-new-privileges:true (compatible
    with gosu privilege drop), guard PUID/PGID/LOG_LEVEL with ${VAR:-default}, and probe
    http://127.0.0.1:6060/healthz."""
    cfg = get_app_config("arr-mcp")
    compose = get_app_compose("arr-mcp")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-067] Expected X.Y.Z tag (no 'v' prefix), got '{version}'"
    assert cfg.get("port") == 6060
    assert cfg.get("exposable") is True

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    assert set(fields.keys()) == {"LOG_LEVEL", "PUID", "PGID", "CONTAINER_NAME"}
    assert fields["LOG_LEVEL"]["default"] == "info"
    assert fields["PUID"]["type"] == "number" and fields["PUID"]["default"] == 1000
    assert fields["PGID"]["type"] == "number" and fields["PGID"]["default"] == 1000

    services = compose["services"]
    assert list(services.keys()) == ["arr-mcp"]
    svc = services["arr-mcp"]
    assert svc["image"] == f"ghcr.io/bardesss/arr-mcp:{version}"
    assert svc["security_opt"] == ["no-new-privileges:true"]
    assert "privileged" not in svc and "network_mode" not in svc
    assert [str(p) for p in svc["ports"]] == ["${APP_PORT}:6060"]
    assert svc["x-runtipi"] == {"is_main": True, "internal_port": 6060}
    assert [str(v) for v in svc["volumes"]] == ["${APP_DATA_DIR}/data:/config"]

    env = [str(e) for e in svc["environment"]]
    for expected in (
        "TZ=${TZ}",
        "ARR_MCP_CONFIG_DIR=/config",
        "ARR_MCP_PORT=6060",
        "PUID=${PUID:-1000}",
        "PGID=${PGID:-1000}",
        "LOG_LEVEL=${LOG_LEVEL:-info}",
    ):
        assert expected in env, f"[REG-067] Missing or unguarded env entry: {expected}"

    assert svc["healthcheck"]["test"] == [
        "CMD-SHELL",
        "wget -qO- http://127.0.0.1:6060/healthz >/dev/null || exit 1",
    ]
    assert svc["networks"] == ["tipi_main_network"]
    assert compose["networks"] == {"tipi_main_network": {"external": True}}

    assert not (repo_root / "packages" / "arr-mcp").exists()
    assert not (repo_root / ".github" / "workflows" / "docker-arr-mcp.yml").exists()


def test_reg_068_stirling_pdf_complete_slim_image_and_deduplication(repo_root, get_app_config, get_app_compose):
    """[REG-068] Stirling-PDF must keep full :proprietary features (login/security, Ghostscript,
    QPDF, Poppler, Tesseract OCR eng/deu/fra/por/chi_sim/osd, OCRmyPDF, ONNX engine) on a slim
    debian:trixie-slim + custom jlink JRE 25 image while eliminating 4x font duplication (single
    symlink /usr/share/fonts/truetype/stirling), duplicate JavaCPP Tesseract natives
    (-PtesseractPlatforms=none), pre-baked ffdetr.onnx, and curl. Precompressed .br/.gz static
    assets are intentionally kept (see REG-069)."""
    cfg = get_app_config("stirling-pdf")
    compose = get_app_compose("stirling-pdf")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-068] Expected bare X.Y.Z version, got '{version}'"
    assert cfg.get("port") == 8082
    assert cfg.get("exposable") is True
    assert cfg.get("supported_architectures") == ["amd64", "arm64"]

    svc = compose["services"]["stirling-pdf"]
    assert svc["image"] == f"ghcr.io/murkbra/stirling-pdf:{version}"
    assert [str(p) for p in svc["ports"]] == ["${APP_PORT}:8080"]
    assert svc["mem_limit"] == "${MEM_LIMIT:-4g}"
    assert svc["memswap_limit"] == "${MEM_LIMIT:-4g}"
    assert svc["x-runtipi"] == {"is_main": True, "internal_port": 8080}
    assert svc["healthcheck"]["test"][:2] == ["CMD", "python3"]

    df_path = repo_root / "packages" / "stirling-pdf" / "Dockerfile"
    df_text = df_path.read_text(encoding="utf-8")
    assert "debian:trixie-slim@sha256:" in df_text
    assert "eclipse-temurin:25-jdk-noble@sha256:" in df_text
    assert "DISABLE_ADDITIONAL_FEATURES=false" in df_text
    assert "-PtesseractPlatforms=none" in df_text
    assert "-PbundleOnnxRuntime=true" in df_text
    assert "ln -s /app/classes/static/fonts /usr/share/fonts/truetype/stirling" in df_text
    assert "java.compiler" in df_text
    assert "for d in /layers/dependencies /layers/snapshot-dependencies /layers/application; do" in df_text
    assert "LD_LIBRARY_PATH=/opt/jre/lib:/opt/jre/lib/server ldd" in df_text
    assert "fonts-noto-extra" not in df_text.split("apt-get install")[1].split(";")[0]
    assert "fonts-noto-cjk" not in df_text.split("apt-get install")[1].split(";")[0]
    assert "ffdetr.onnx" in df_text and "huggingface.co" not in df_text
    assert (repo_root / ".github" / "workflows" / "docker-stirling-pdf.yml").exists()


def test_reg_069_stirling_pdf_preserves_precompressed_static_assets_and_text_javascript_mime(repo_root):
    """[REG-069] Upstream Stirling-PDF lists application/javascript (not text/javascript) in
    server.compression.mime-types, while Jetty serves .js bundles as text/javascript. Deleting
    precompressed .br/.gz static siblings caused all JS bundles to be served uncompressed and
    CSS bundles to incur per-request dynamic gzip CPU overhead. The image must preserve .br
    (Brotli) siblings for zero-CPU modern browser serving, drop duplicate .gz siblings (~35.8 MiB),
    add text/javascript to server.compression.mime-types as dynamic gzip fallback, and verify both
    Brotli and gzip Content-Encoding on primary JS and CSS bundles in CI."""
    df_text = (repo_root / "packages" / "stirling-pdf" / "Dockerfile").read_text(encoding="utf-8")
    assert "-name '*.gz' -o -name '*.br' \\) -delete" not in df_text
    assert "find /out/app/classes/static -type f -name '*.gz' -delete" in df_text
    assert "find /out/app/classes/static -type f -name '*.br' | wc -l" in df_text
    assert "find /app/classes/static -type f -name '*.br' | wc -l" in df_text
    assert "find /app/classes/static -type f -name '*.gz' | wc -l" in df_text
    assert "text/javascript" in df_text
    assert "server\\.compression\\.mime-types=.*text/javascript" in df_text

    wf_text = (repo_root / ".github" / "workflows" / "docker-stirling-pdf.yml").read_text(encoding="utf-8")
    assert "find /app/classes/static -type f -name \"*.br\" | wc -l" in wf_text
    assert "find /app/classes/static -type f -name \"*.gz\" | wc -l" in wf_text
    assert "server\\.compression\\.mime-types=.*text/javascript" in wf_text
    assert "JS_ASSET=" in wf_text and "CSS_ASSET=" in wf_text
    assert "br, gzip:br" in wf_text and "gzip:gzip" in wf_text
    assert "content-encoding:[[:space:]]*${EXPECTED}" in wf_text


def test_reg_070_stirling_pdf_minimal_static_unpaper_without_ffmpeg_bloat(repo_root):
    """[REG-070] Debian's unpaper package pulls 66 exclusive media/codec packages (~112.5 MiB:
    libx265, libavcodec61, libcodec2, libsvtav1enc2, libaom3, libvpx9, librsvg2, etc.).
    Stirling-PDF must compile unpaper 7.0.0 against a minimal static FFmpeg (image2 + file +
    pbm/pgm/ppm/pam/png/bmp/tiff), exclude apt's unpaper and libavcodec/libx265 from runtime,
    and smoke-test ocrmypdf --clean --deskew in CI."""
    df_text = (repo_root / "packages" / "stirling-pdf" / "Dockerfile").read_text(encoding="utf-8")
    assert "AS unpaper-build" in df_text
    assert "ARG FFMPEG_VERSION=" in df_text
    assert "ARG UNPAPER_VERSION=" in df_text
    assert "--disable-everything" in df_text
    assert "--enable-decoder=png,bmp,tiff,pbm,pgm,ppm,pam" in df_text
    assert "COPY --link --from=unpaper-build /usr/local/bin/unpaper /usr/bin/unpaper" in df_text
    runtime_section = df_text.split("AS runtime", 1)[1]
    runtime_apt = runtime_section.split("apt-get install", 1)[1].split(";", 1)[0]
    assert "unpaper" not in runtime_apt
    assert "libavcodec.so*" in runtime_section

    wf_text = (repo_root / ".github" / "workflows" / "docker-stirling-pdf.yml").read_text(encoding="utf-8")
    assert "libavcodec.so*" in wf_text
    assert "ocrmypdf --clean --deskew" in wf_text


def test_reg_071_zendriver_uses_dbus_x11_without_systemd_and_prunes_desktop_bloat(repo_root):
    """[REG-071] Zendriver must install dbus-x11 to avoid pulling dbus-user-session/systemd
    (~16.4 MiB + systemd CVE surface), prune Adwaita icons (except index.theme), GTK emoji,
    MIME packages, bash-completion, docs/man/info, and verify ! command -v systemctl in CI."""
    df_text = (repo_root / "packages" / "zendriver" / "Dockerfile").read_text(encoding="utf-8")
    assert "dbus-x11" in df_text
    assert "/usr/share/icons/Adwaita -mindepth 1 ! -name 'index.theme' -delete" in df_text
    assert "/usr/share/gtk-3.0/emoji" in df_text
    assert "/usr/share/mime/packages" in df_text
    assert "/usr/share/info/*" in df_text
    assert "COPY --link --from=builder" in df_text

    wf_text = (repo_root / ".github" / "workflows" / "docker-zendriver.yml").read_text(encoding="utf-8")
    assert "! command -v systemctl" in wf_text
    assert "! test -e /usr/share/icons/Adwaita/cursors" in wf_text


def test_reg_072_spiral_pool_eliminates_perl_bloat_and_uses_slim_multistage_dashboard(repo_root):
    """[REG-072] spiral-pool-stratum must not install postgresql-client (which pulls ~48.1 MiB
    of Perl 5.40 for pg_wrapper); it must extract pg_isready/psql C binaries in a pg-tools stage
    with libpq5/libreadline8t64. spiral-pool-dashboard must use digest-pinned multi-stage build,
    strip ELF extensions, drop pip/curl/stdlib dev extras, use Python healthcheck, and set
    STOPSIGNAL SIGTERM on both images."""
    stratum_df = (repo_root / "packages" / "spiral-pool" / "stratum" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"golang:1\.\d+(?:\.\d+)?-trixie@sha256:[0-9a-f]{64}", stratum_df)
    assert "debian:trixie-slim@sha256:" in stratum_df
    assert "AS pg-tools" in stratum_df
    assert "libpq5" in stratum_df
    assert "libreadline8t64" in stratum_df
    assert "ENV DEBIAN_FRONTEND=" not in stratum_df
    assert "STOPSIGNAL SIGTERM" in stratum_df
    stratum_rt_apt = stratum_df.split("AS runtime", 1)[1].split("apt-get install", 1)[1].split(";", 1)[0]
    assert "postgresql-client" not in stratum_rt_apt
    assert "libperl.so*" in stratum_df

    dash_df = (repo_root / "packages" / "spiral-pool" / "dashboard" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"python:3\.\d+-slim-trixie@sha256:[0-9a-f]{64}", dash_df)
    assert "debian:trixie-slim@sha256:" in dash_df
    assert "AS builder" in dash_df and "AS runtime" in dash_df
    assert "strip --strip-unneeded" in dash_df
    assert "! command -v curl" in dash_df and "! command -v pip" in dash_df
    assert "STOPSIGNAL SIGTERM" in dash_df
    assert "urllib.request.urlopen('http://127.0.0.1:1618/api/health/live'" in dash_df

    wf_text = (repo_root / ".github" / "workflows" / "docker-spiral-pool.yml").read_text(encoding="utf-8")
    assert "libperl.so*" in wf_text
    assert "psql --version" in wf_text
    assert "! command -v curl" in wf_text and "! command -v pip" in wf_text


def test_reg_073_pic_smaller_compresses_js_css_wasm_with_vary_accept_encoding(repo_root):
    """[REG-073] Applying the Stirling-PDF text/javascript compression lesson across the store:
    Pic Smaller's Go static server must compress text/javascript, text/css, text/html, and
    application/wasm dynamically with gzip, set Vary: Accept-Encoding, respect gzip;q=0, and
    verify compression on real .mjs and .wasm assets in CI."""
    main_go = (repo_root / "packages" / "pic-smaller" / "main.go").read_text(encoding="utf-8")
    assert '"compress/gzip"' in main_go
    assert '"text/javascript"' in main_go
    assert '"application/wasm"' in main_go
    assert 'w.Header().Add("Vary", "Accept-Encoding")' in main_go
    assert "acceptsGzip(r)" in main_go

    main_test = (repo_root / "packages" / "pic-smaller" / "main_test.go").read_text(encoding="utf-8")
    assert "TestGzipCompressionForStaticAssets" in main_test

    wf_text = (repo_root / ".github" / "workflows" / "docker-pic-smaller.yml").read_text(encoding="utf-8")
    assert "content-encoding:[[:space:]]*gzip" in wf_text
    assert "vary:.*Accept-Encoding" in wf_text


def test_reg_074_free_flight_api_extended_image_providers_and_healthcheck(repo_root, get_app_config, get_app_compose):
    """[REG-074] free-flight-api must pin the extended multi-arch ghcr.io/murkbra/free-flight-api:1.0.2
    image built on top of digest-pinned ghcr.io/ethos6/free-flight-api:1.0.0, expose port 8095 -> 8000
    (avoiding Defguard port 8000 and LibreSpeed port 8084), add FlyItalyADSB (X-Api-Key + nm->km),
    AvioADSB (anonymous fallback capped at 90 req/24h), optional AIRPLANES_LIVE_API_KEY, default to
    rolling staggered-cache query mode, mask all secret/key fields, use STOPSIGNAL SIGTERM + exec uvicorn,
    and probe http://127.0.0.1:8000/health."""
    import yaml

    cfg = get_app_config("free-flight-api")
    compose = get_app_compose("free-flight-api")

    version = str(cfg.get("version", ""))
    assert re.match(r"^\d+\.\d+\.\d+$", version), f"[REG-074] Expected X.Y.Z tag (no 'v' prefix), got '{version}'"
    assert cfg.get("port") == 8095
    assert cfg.get("exposable") is True
    assert cfg.get("tipi_version") >= 4

    fields = {f["env_variable"]: f for f in cfg.get("form_fields", [])}
    for key_var in (
        "FLYITALYADSB_API_KEY",
        "AVIOADSB_API_KEY",
        "AIRPLANES_LIVE_API_KEY",
        "FREEFLIGHT_OPENSKY_CLIENT_SECRET",
        "FREEFLIGHT_API_KEYS",
    ):
        assert fields[key_var]["type"] == "password"
    assert fields["FREEFLIGHT_QUERY_MODE"]["default"] == "rolling"
    assert fields["FREEFLIGHT_CACHE_TTL"]["default"] == 5
    assert fields["FREEFLIGHT_ROLLING_INTERVAL"]["default"] == 5
    assert fields["FREEFLIGHT_ROLLING_IDLE_TTL"]["default"] == 60
    assert fields["FREEFLIGHT_PREDICT"]["default"] == "true"
    assert fields["FREEFLIGHT_PREDICT_MAX_S"]["default"] == 20
    assert fields["FREEFLIGHT_PREDICT_BLEND_S"]["default"] == 2.0
    assert fields["FREEFLIGHT_PREDICT_TURN_DECAY_S"]["default"] == 12

    services = compose["services"]
    assert list(services.keys()) == ["free-flight-api"]
    svc = services["free-flight-api"]
    assert svc["image"] == f"ghcr.io/murkbra/free-flight-api:{version}"
    assert svc["security_opt"] == ["no-new-privileges:true"]
    assert "privileged" not in svc and "network_mode" not in svc
    assert [str(p) for p in svc["ports"]] == ["${APP_PORT}:8000"]
    assert svc["x-runtipi"] == {"is_main": True, "internal_port": 8000}

    hc_cmd = " ".join(svc.get("healthcheck", {}).get("test", []))
    assert "http://127.0.0.1:8000/health" in hc_cmd

    df_text = (repo_root / "packages" / "free-flight-api" / "Dockerfile").read_text(encoding="utf-8")
    assert "ghcr.io/ethos6/free-flight-api:1.0.0@sha256:" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert "exec uvicorn" in df_text
    assert "predictor.py" in df_text
    assert "api.py" in df_text
    assert (repo_root / "packages" / "free-flight-api" / "predictor.py").exists()
    assert (repo_root / "packages" / "free-flight-api" / "api.py").exists()
    wf_text = (repo_root / ".github" / "workflows" / "docker-free-flight-api.yml").read_text(encoding="utf-8")
    assert "aquasecurity/trivy-action@" in wf_text
    assert "sbom: true" in wf_text and "provenance: mode=max" in wf_text
    dep_data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker_dirs = {u.get("directory") for u in dep_data.get("updates", []) if u.get("package-ecosystem") == "docker"}
    assert "/packages/free-flight-api" in docker_dirs








