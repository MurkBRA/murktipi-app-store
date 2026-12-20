# Defguard

**[Defguard](https://defguard.net)** is an open-source Zero-Trust access management and WireGuard VPN platform with built-in multi-factor authentication (TOTP and FIDO2/WebAuthn), SSO/OIDC identity management, and device posture verification.

## Features

- **Complete Defguard 2.x Stack:** Runs official `ghcr.io/defguard/defguard` (`2.2.1`), `ghcr.io/defguard/defguard-proxy` (`2.2.1`), `ghcr.io/defguard/gateway` (`2.2.0`), and `postgres:18.7-alpine` on `amd64` and `arm64`.
- **Automatic First-Boot Adoption:** Configures `DEFGUARD_ADOPT_EDGE` and `DEFGUARD_ADOPT_GATEWAY` automatically so Core discovers and adopts the bundled Edge proxy and WireGuard Gateway during the initial setup wizard.
- **Auto-Generated Database Secret:** Generates a strong random password for `DEFGUARD_DB_PASSWORD` on install instead of using a static default.
- **Runtipi Port Compatibility:** Serves the Defguard Core web UI on port `8000`, maps the Edge/Proxy enrollment server to host port `8089` (avoiding Termix on `8080` and Runtipi's reverse proxy on `80`/`443`), and exposes WireGuard on UDP port `51820`.
- **Containerized Gateway Healthchecks:** Uses `/dev/tcp` readiness probes for Edge (`50051`) and Gateway (`50066`) to avoid adoption deadlocks on Gateway's `/health` endpoint (`55003`), plus `/api/v1/health` verification on Core (`8000`).

> **TLS & Reverse Proxy Note:** Host ports `80` and `443` are intentionally not bound so Defguard does not conflict with Runtipi's reverse proxy. For production access, terminate TLS at your reverse proxy and forward Core traffic to port `8000` and Edge/Proxy traffic to port `8089`. Ensure UDP port `51820` (or your custom `DEFGUARD_WG_PORT`) is open in your firewall and router for WireGuard clients.

## Quick Start

1. Open the Defguard Core web interface on `http://<your-server-ip>:8000` (or your HTTPS reverse proxy URL).
2. If you access the setup wizard over plain HTTP on a LAN IP (not `localhost` or HTTPS), enable `DEFGUARD_COOKIE_INSECURE` in the app settings so browsers accept session cookies; keep it `false` when using HTTPS.
3. Follow the browser setup wizard to create the administrator account, configure the public Core and Edge URLs, and complete automatic adoption of the Edge proxy and WireGuard Gateway.
4. Connect desktop or mobile clients using the official [Defguard Client](https://github.com/defguard/client) once your VPN location and users are configured.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `DEFGUARD_DB_PASSWORD` | Password for the bundled PostgreSQL 18 database (`defguard`) | *(auto-generated)* |
| `DEFGUARD_EDGE_PORT` | Host TCP port mapped to Edge/Proxy HTTP (`8080` in container) | `8089` |
| `DEFGUARD_WG_PORT` | Host UDP port mapped to the WireGuard VPN gateway (`51820/udp`) | `51820` |
| `DEFGUARD_MASQUERADE` | Enable automatic IP masquerading inside the gateway container | `true` |
| `DEFGUARD_COOKIE_INSECURE` | Allow session cookies over plain HTTP (keep `false` behind HTTPS) | `false` |
| `DEFGUARD_LOG_LEVEL` | Logging verbosity for Core, Edge, and Gateway (`info`, `debug`, `warn`, `error`, `trace`) | `info` |
| `CONTAINER_NAME` | Custom Docker container name for Defguard Core | `defguard` |
| `EDGE_CONTAINER_NAME` | Custom Docker container name for Defguard Edge/Proxy | `defguard-edge` |
| `GATEWAY_CONTAINER_NAME` | Custom Docker container name for Defguard VPN Gateway | `defguard-gateway` |
| `DB_CONTAINER_NAME` | Custom Docker container name for PostgreSQL 18 | `defguard-db` |

## Persistent Data

All state persists under `${APP_DATA_DIR}/data/`: `db` stores the PostgreSQL 18 data directory (mounted at `/var/lib/postgresql`), `certs/edge` stores Edge/Proxy mTLS certificates, and `certs/gateway` stores Gateway mTLS certificates.

## Links

- [Official Website](https://defguard.net)
- [Source Code (GitHub)](https://github.com/defguard/defguard)
- [Deployment Repository](https://github.com/defguard/deployment)
- [Documentation](https://docs.defguard.net)
