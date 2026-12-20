# Netmaker

**[Netmaker](https://netmaker.io)** is an open-source WireGuard virtual networking and mesh VPN platform that automates peer-to-peer networks, remote access, site-to-site tunnels, and private DNS from a web dashboard.

## Features

- **Unified Single-Port Gateway:** Bundles the official Netmaker server, dashboard UI, authenticated Mosquitto MQTT WebSocket broker, and Caddy reverse proxy behind host port `8087` (no host port `80`/`443` conflicts).
- **Zero-Config Startup:** Automatically generates `MASTER_KEY` and `MQ_PASSWORD`, writes authenticated Mosquitto and Caddy configs on boot, derives internal/public URLs from `NETMAKER_PUBLIC_URL`, and waits on container health checks to prevent startup races.
- **SQLite Persistence:** Stores networks, nodes, users, keys, and CoreDNS configuration in local host volumes without requiring an external PostgreSQL database.
- **Privacy-Friendly Defaults:** Disables anonymous telemetry (`TELEMETRY=off`) and remote public-IP lookup (`DISABLE_REMOTE_IP_CHECK=on`) out of the box so local LAN deployments boot cleanly.

## Quick Start

Set `NETMAKER_PUBLIC_URL` to the exact URL you will open in your browser (for example `http://192.168.1.10:8087` on a LAN or `https://netmaker.yourdomain.com` behind a reverse proxy with WebSocket upgrades enabled). Open that URL after installation to create your initial admin account.

Use the auto-generated `MASTER_KEY` when connecting `nmctl` or calling the REST API directly. If you expose MQTT on a separate subdomain (such as `wss://broker.yourdomain.com`), set `BROKER_ENDPOINT` to that address so `netclient` nodes advertise it.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `MASTER_KEY` | Global master key for Netmaker REST API and `nmctl` access | *(auto-generated)* |
| `MQ_USERNAME` | Username for the bundled Mosquitto MQTT broker | `netmaker` |
| `MQ_PASSWORD` | Password for the bundled Mosquitto MQTT broker | *(auto-generated)* |
| `NETMAKER_PUBLIC_URL` | Base URL (`http://` or `https://`) used for the UI, API, and default WebSocket broker | `http://127.0.0.1:8087` |
| `SERVER_HOST` | Public IP or hostname advertised for CoreDNS | *(derived from URL)* |
| `BROKER_ENDPOINT` | Custom public MQTT WebSocket URL advertised to `netclient` nodes | *(derived from URL)* |
| `CORS_ALLOWED_ORIGIN` | Comma-separated origins permitted to call the API | `*` |
| `DNS_MODE` | Enable private DNS host management (`on` or `off`) | `on` |
| `DISPLAY_KEYS` | Keep enrollment keys visible in the dashboard until deleted (`on` or `off`) | `on` |
| `TELEMETRY` | Send anonymous usage telemetry (`off` or `on`) | `off` |
| `VERBOSITY` | Server log verbosity (`0` to `4`) | `1` |
| `CONTAINER_NAME` | Custom Docker container name for Netmaker server | `netmaker` |
| `UI_CONTAINER_NAME` | Custom Docker container name for Netmaker UI | `netmaker-ui` |
| `MQ_CONTAINER_NAME` | Custom Docker container name for Mosquitto broker | `netmaker-mq` |
| `CADDY_CONTAINER_NAME` | Custom Docker container name for Caddy gateway | `netmaker-caddy` |

## Persistent Data

Netmaker persists its SQLite database and logs in `${APP_DATA_DIR}/data/sqldata`, CoreDNS files in `${APP_DATA_DIR}/data/dnsconfig`, and Mosquitto broker state and logs in `${APP_DATA_DIR}/data/mosquitto` across restarts.

## Links

- [Official Website](https://netmaker.io)
- [Source Code (GitHub)](https://github.com/gravitl/netmaker)
- [Documentation](https://docs.netmaker.io)
