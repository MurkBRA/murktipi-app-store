# EasyTier

**[EasyTier](https://github.com/EasyTier/EasyTier)** is a simple, secure, decentralized mesh VPN powered by Rust and Tokio. This app runs the self-hosted **EasyTier Web Console & Config Server** (`easytier-web-embed`) to manage devices, generate configurations, and coordinate mesh networks from a single browser interface.

## Features

- **Integrated Web Console & API:** Serves the embedded dashboard and REST API on port `11211` with same-origin requests (`/api_meta.js`), so it works out of the box on LAN IPs and behind HTTPS reverse proxies.
- **Multi-Protocol Config Server:** Accepts `easytier-core` node connections on port `22020` over `udp` *(default)*, `tcp`, or `ws`.
- **Optional Built-In Gateway Mode:** Enables central-network Gateway mode via `EASYTIER_GATEWAY_PEER_URL` (with optional traffic relaying) without requiring `NET_ADMIN` or `/dev/net/tun`.
- **Hardened Read-Only Runtime:** Runs the official `easytier/easytier` image with a read-only root filesystem, `no-new-privileges`, `/tmp` tmpfs, restricted SQLite database permissions, and an HTTP health check.

## Quick Start

1. Install the app and open the web console at `http://<your-server-ip>:11211` (or through your Runtipi domain).
2. Click **Register** to create your account (you can set `EASYTIER_DISABLE_REGISTRATION=true` in app settings afterward to lock down signups).
3. Connect any `easytier-core` client node to your config server using your EasyTier username:

```sh
easytier-core -w udp://<your-server-ip>:22020/<username>
```

If you switched `EASYTIER_CONFIG_PROTOCOL` to `tcp` or `ws`, replace `udp://` in the client URL with the matching protocol (and replace `22020` if you customized `EASYTIER_CONFIG_PORT`).

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `EASYTIER_CONFIG_PORT` | Host port mapped to container port `22020` (UDP and TCP) for `easytier-core` connections | `22020` |
| `EASYTIER_CONFIG_PROTOCOL` | Config delivery server protocol (`udp`, `tcp`, `ws`) | `udp` |
| `EASYTIER_DISABLE_REGISTRATION` | Disable new user registration in the web UI | `false` |
| `EASYTIER_ALLOW_AUTO_CREATE_USER` | Auto-create local users when an `easytier-core` client connects with an unknown username | `false` |
| `EASYTIER_GATEWAY_PEER_URL` | Optional public peer URL (matching `EASYTIER_CONFIG_PROTOCOL`) to enable built-in Gateway mode | *(empty)* |
| `EASYTIER_GATEWAY_RELAY_DATA` | Allow the built-in Gateway to relay mesh traffic when `EASYTIER_GATEWAY_PEER_URL` is set | `false` |
| `EASYTIER_LOG_LEVEL` | Console logging verbosity (`info`, `debug`, `warn`, `error`, `trace`) | `info` |
| `CONTAINER_NAME` | Custom Docker container name | `easytier` |

## Persistent Data

EasyTier stores its SQLite database (`et.db`), user accounts, device registry, managed network definitions, and session records in `${APP_DATA_DIR}/data` across restarts.

## Links

- [Official Website](https://easytier.cn/en/)
- [Source Code (GitHub)](https://github.com/EasyTier/EasyTier)
- [Documentation](https://easytier.cn/en/guide/introduction.html)
