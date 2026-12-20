# Pangolin

**[Pangolin](https://pangolin.net)** is a self-hosted identity-aware reverse proxy and access control platform powered by Traefik. It lets you manage users, organizations, roles, SSO authentication, and protected resources from a unified web dashboard.

## Features

- **Unified Dashboard & API Gateway:** Bundles official `fosrl/pangolin` with `traefik:v3.7.23` on port `8086`, automatically routing `/api/v1` (and WebSockets) to port `3000` and the Next.js UI to port `3002`.
- **Runtipi-Safe Local Mode:** Runs without Gerbil (`disable_basic_wireguard_sites: true`), without `network_mode`, and without binding host ports `80` or `443`, so Runtipi's built-in reverse proxy keeps running conflict-free.
- **First-Boot Auto-Configuration:** Generates `/app/config/config.yml`, `/etc/traefik/traefik_config.yml`, and `/etc/traefik/dynamic_config.yml` on first start only if missing, preserving custom edits on future restarts.
- **Badger Plugin Integration:** Polls Pangolin's internal HTTP provider (`http://<container_name>:3001/api/v1/traefik-config`) with `github.com/fosrl/badger` `v1.7.0` enabled for protected local site resources.

> **Note:** Because Runtipi forbids `network_mode: service:gerbil` and occupies host ports `80`/`443`, this package runs Pangolin in **local site mode** (without Gerbil/Newt WireGuard tunnels).

## Quick Start

Set `PANGOLIN_DASHBOARD_URL` to the exact URL you will open in your browser (for example `https://pangolin.yourdomain.com` or `http://<server-ip>:8086`), install the app, and check the initial setup token in the container logs:

```sh
docker logs pangolin
```

Open the dashboard URL and enter the generated setup token to create your administrator account. To regenerate `config.yml` after changing first-boot form fields, remove `${APP_DATA_DIR}/data/config/config.yml` and restart the app.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `SERVER_SECRET` | Cryptographic secret for signing sessions and tokens | *(auto-generated)* |
| `PANGOLIN_DASHBOARD_URL` | Full dashboard URL used for CORS and redirects | `http://127.0.0.1:8086` |
| `PANGOLIN_BASE_DOMAIN` | Default base domain managed for local site resources | `pangolin.internal` |
| `PANGOLIN_LOG_LEVEL` | Server logging verbosity (`info`, `debug`, `warn`, `error`) | `info` |
| `PANGOLIN_DISABLE_SIGNUP_WITHOUT_INVITE` | Block account signups without an invite link | `true` |
| `PANGOLIN_ALLOW_RAW_RESOURCES` | Allow creating raw TCP/UDP resources | `true` |
| `CONTAINER_NAME` | Custom Docker container name for Pangolin | `pangolin` |
| `TRAEFIK_CONTAINER_NAME` | Custom Docker container name for bundled Traefik | `pangolin-traefik` |

## Persistent Data

Pangolin stores its SQLite database (`db/db.sqlite`), `config.yml`, and logs in `${APP_DATA_DIR}/data/config`. The bundled Traefik gateway stores `traefik_config.yml` and `dynamic_config.yml` in `${APP_DATA_DIR}/data/traefik`.

## Links

- [Official Website](https://pangolin.net)
- [Source Code (GitHub)](https://github.com/fosrl/pangolin)
- [Documentation](https://docs.pangolin.net)
