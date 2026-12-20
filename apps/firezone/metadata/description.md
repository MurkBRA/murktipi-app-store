# Firezone

**[Firezone](https://github.com/firezone/firezone)** is an open-source, zero-trust access platform built on WireGuard. This app deploys the official **Firezone Gateway** (`ghcr.io/firezone/gateway:1.6.7`), which runs inside your network to route authorized client traffic to private Resources.

> **Architecture Note:** Firezone 1.x splits the platform into a managed control plane (`app.firezone.dev` / Firezone Cloud EU) and self-hosted data-plane Gateways. Self-hosting the 1.x control plane is not officially supported for production, and legacy Firezone `0.7.x` is end-of-life. This app runs the actively maintained, officially supported Gateway container.

## Features

- **Official Multi-Arch Image:** Runs `ghcr.io/firezone/gateway:1.6.7` (`amd64`/`arm64`) with no third-party wrappers or sidecar containers.
- **WireGuard Tunnel & NAT Masquerading:** Grants `NET_ADMIN`, mounts `/dev/net/tun`, and applies Firezone's required IPv4/IPv6 forwarding sysctls so the entrypoint (`docker-init.sh`) sets up `tun-firezone` masquerading rules for `100.64.0.0/11` and `fd00:2021:1111::/107`.
- **Loopback-Only Health Checks:** Binds the internal health HTTP server to `127.0.0.1:8080` (`HEALTH_CHECK_ADDR`) instead of exposing it on `tipi_main_network`, and checks both the `tun-firezone` interface and `/healthz`.
- **Persistent Device Identity & Flow-Log Spool:** Persists the auto-generated `gateway_id` and pending `flow_logs` spool in `${APP_DATA_DIR}/data:/var/lib/firezone`.
- **Clap-Safe Environment Defaults:** Uses `${VAR:-default}` fallbacks for typed environment variables (`FIREZONE_API_URL`, `FIREZONE_LOG_FORMAT`, `RUST_LOG`, `FIREZONE_NO_TELEMETRY`) so blank installer fields never crash startup.
- **No Reverse-Proxy Exposure:** Disables HTTP reverse-proxy exposure (`exposable: false`) because the Gateway has no web UI and listens on UDP port `52625`.

## Quick Start

1. Sign in to your Firezone Admin Portal ([app.firezone.dev](https://app.firezone.dev) or your EU Cloud portal).
2. Go to **Sites** → **`<your Site>`** → **Deploy a Gateway**, and select the **Docker** tab.
3. Copy the generated `FIREZONE_TOKEN` and paste it into the Runtipi installer.
4. If your account is hosted on **Firezone Cloud EU**, change `FIREZONE_API_URL` to `wss://eu.api.firezone.dev`.
5. Leave `FIREZONE_ID` blank to let the Gateway generate and persist a unique ID at `/var/lib/firezone/gateway_id` (or supply your own unique ID).
6. Start the app and confirm the Gateway appears as **Online** under your Site in the Firezone Admin Portal.

## Networking & Requirements

- **Outbound & NAT Traversal:** The Gateway connects outbound over WSS (`443/tcp`) to the control plane and uses STUN/TURN relays for NAT traversal. Forwarding UDP port `52625` (or your configured `APP_PORT`) is optional, though it helps establish direct peer-to-peer tunnels.
- **Container & Subnet Access:** The container attaches to `tipi_main_network` without `network_mode: host`, allowing access to sibling containers on `tipi_main_network` and to LAN/routed subnets reachable through the Docker host.
- **IPv6 Sysctls:** The container enables IPv6 inside its own network namespace for Firezone's tunnel subnet (`fd00:2021:1111::/107`). Host kernels booted with `ipv6.disable=1` do not expose `/proc/sys/net/ipv6/*` sysctls.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `FIREZONE_TOKEN` | Required Gateway token (or mounted token file path) | *(required)* |
| `FIREZONE_API_URL` | Control plane WebSocket URL (`wss://api.firezone.dev` or `wss://eu.api.firezone.dev`) | `wss://api.firezone.dev` |
| `FIREZONE_ID` | Optional unique Gateway ID (auto-generated if blank) | *(auto)* |
| `FIREZONE_LOG_FORMAT` | Log format (`human` or `json`) | `human` |
| `RUST_LOG` | Rust tracing filter directive | `info` |
| `FIREZONE_NO_TELEMETRY` | Disable Sentry crash reporting | `false` |
| `CONTAINER_NAME` | Custom Docker container name | `firezone` |

## Persistent Data

Firezone stores its auto-generated `gateway_id` and pending `flow_logs` spool in `${APP_DATA_DIR}/data` mounted at `/var/lib/firezone`.

## Links

- [Official Website](https://www.firezone.dev)
- [Source Code (GitHub)](https://github.com/firezone/firezone)
- [Gateway Deployment Docs](https://www.firezone.dev/docs/deploy/gateways)
