# frp

**[frp](https://github.com/fatedier/frp)** (Fast Reverse Proxy) is a high-performance reverse proxy that exposes local services behind a NAT or firewall to the internet. This app runs the official `frps` server with an authenticated web dashboard, auto-generated credentials, and an editable `frps.toml` configuration.

## Features

- **Ready-to-Run Server (`frps`):** Starts immediately on port `7000` (TCP control port) and port `7500` (web dashboard) with no manual config setup required.
- **Auto-Generated Credentials & Secret-Free Config:** Uses Runtipi `random` fields for `FRP_AUTH_TOKEN` and `FRP_DASHBOARD_PASSWORD`, injected at runtime through frp's native `{{ .Envs.* }}` TOML template support so secrets are never written in plain text to disk.
- **Editable Advanced Configuration:** Preserves `${APP_DATA_DIR}/data/config/frps.toml` across restarts so you can enable KCP/QUIC, `vhostHTTPPort`, `allowPorts`, custom TLS certificates, OIDC authentication, or HTTP plugins.
- **Hardened Health Monitoring:** Runs with a read-only root filesystem and probes the anonymous local `/healthz` endpoint on `metricsServer` (`127.0.0.1:7501`) without deprecation warnings.

## Quick Start

1. Open the app settings in Runtipi to copy your auto-generated `FRP_DASHBOARD_PASSWORD` and `FRP_AUTH_TOKEN`.
2. Access the web dashboard at `http://<your-server-ip>:7500` and sign in with `FRP_DASHBOARD_USER` (default `admin`) and `FRP_DASHBOARD_PASSWORD`.
3. Configure an `frpc` client on a remote host using your server IP/domain and `FRP_AUTH_TOKEN`:

```toml
serverAddr = "your-server-ip-or-domain"
serverPort = 7000

auth.method = "token"
auth.token = "<FRP_AUTH_TOKEN>"

[[proxies]]
name = "ssh"
type = "tcp"
localIP = "127.0.0.1"
localPort = 22
remotePort = 6000
```

To expose tunnel ports such as `remotePort` (for example `6000`), `kcpBindPort`, `quicBindPort`, or `vhostHTTPPort`, publish those ports via your Runtipi user-config compose override (leaving host ports `80` and `443` free for Runtipi's reverse proxy).

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `FRP_AUTH_TOKEN` | Shared token required for `frpc` clients to authenticate | *(auto-generated)* |
| `FRP_DASHBOARD_USER` | Username for the `frps` web dashboard | `admin` |
| `FRP_DASHBOARD_PASSWORD` | Password for the `frps` web dashboard | *(auto-generated)* |
| `FRP_BIND_PORT` | Host TCP port mapped to container port `7000` for `frpc` connections | `7000` |
| `FRP_SUBDOMAIN_HOST` | Base domain for HTTP/HTTPS subdomain routing | *(empty)* |
| `FRP_TLS_FORCE` | Require TLS-encrypted control connections from `frpc` clients | `false` |
| `FRP_LOG_LEVEL` | Server logging verbosity (`info`, `debug`, `warn`, `error`, `trace`) | `info` |
| `CONTAINER_NAME` | Custom Docker container name | `frp` |

## Persistent Data

frp stores its generated and customizable `frps.toml` configuration file (along with any optional TLS certificates or additional config files you add) in `${APP_DATA_DIR}/data/config` across restarts. Keep `metricsServer.port = 7501` bound to `127.0.0.1` if you customize `frps.toml` so the built-in health check keeps passing.

## Links

- [Official Website](https://gofrp.org)
- [Source Code (GitHub)](https://github.com/fatedier/frp)
- [Documentation](https://gofrp.org/en/docs/)
