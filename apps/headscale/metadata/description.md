# Headscale

**[Headscale](https://headscale.net)** is an open-source, self-hosted implementation of the Tailscale control server. It lets you connect your devices into a private encrypted WireGuard mesh network under your own domain and infrastructure.

## Features

- **Zero-Config Startup:** Boots with SQLite storage, automatic Noise key generation, CGNAT/ULA prefixes, MagicDNS, and Tailscale's public DERP relay map without requiring a manual config file first.
- **Hardened Read-Only Runtime:** Runs the official `headscale/headscale` image with a read-only root filesystem, tmpfs Unix socket, and native `headscale health` check.
- **Custom Policy & Config Support:** Mounts `${APP_DATA_DIR}/data/config` at `/etc/headscale:ro` for optional `policy.hujson` ACL files, OIDC settings, or advanced `config.yaml` options (note that environment variables set in the install form override matching keys in `config.yaml`).
- **Reverse Proxy Ready:** Exposes HTTP port `8085` (mapped to container port `8080`) with configurable `HEADSCALE_TRUSTED_PROXIES` for accurate client IP logging behind Traefik or another proxy.

## Quick Start

Set `HEADSCALE_SERVER_URL` to the public URL clients will connect to (for example `https://headscale.yourdomain.com`) and install the app. Then manage users and keys via the container CLI:

```sh
docker exec headscale headscale users create myuser
docker exec headscale headscale preauthkeys create --user myuser
tailscale up --login-server https://headscale.yourdomain.com --authkey <KEY>
```

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `HEADSCALE_SERVER_URL` | Public URL (`http://` or `https://`) Tailscale clients connect to | `http://127.0.0.1:8085` |
| `HEADSCALE_DNS_BASE_DOMAIN` | MagicDNS base domain assigned to tailnet hostnames | `tailnet.internal` |
| `HEADSCALE_DNS_MAGIC_DNS` | Enable MagicDNS hostname resolution across the tailnet | `true` |
| `HEADSCALE_DNS_NAMESERVERS_GLOBAL` | Space-separated DNS resolver IPs or DoH URLs for clients | `1.1.1.1 1.0.0.1` |
| `HEADSCALE_DERP_URLS` | Space-separated DERP map JSON URLs for relay fallback | `https://controlplane.tailscale.com/derpmap/default` |
| `HEADSCALE_TRUSTED_PROXIES` | Space-separated reverse proxy CIDRs for forwarded IP headers | *(empty)* |
| `HEADSCALE_LOG_LEVEL` | Server logging verbosity (`info`, `debug`, `warn`, `error`, `trace`) | `info` |
| `CONTAINER_NAME` | Custom Docker container name | `headscale` |

## Persistent Data

Headscale stores its SQLite database (`db.sqlite`) and Noise protocol private key (`noise_private.key`) in `${APP_DATA_DIR}/data/lib`, and reads optional configuration or policy files from `${APP_DATA_DIR}/data/config` across restarts.

## Links

- [Official Website](https://headscale.net)
- [Source Code (GitHub)](https://github.com/juanfont/headscale)
- [Documentation](https://headscale.net/stable/)
