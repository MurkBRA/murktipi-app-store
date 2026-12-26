# arr-mcp

**[arr-mcp](https://github.com/bardesss/arr-mcp)** is a unified Model Context Protocol (MCP) server for your self-hosted media stack. It correlates 24 services behind one `/mcp` endpoint and a built-in web configuration UI so AI assistants can inspect queues, media servers, download clients, and cross-service status without holding your raw API keys.

## Features

- **Unified Stack Coverage:** Supports Radarr, Sonarr, Whisparr, Lidarr, Prowlarr, Bazarr, Jellyfin, Emby, Plex, Seerr, SABnzbd, NZBGet, Transmission, qBittorrent, Deluge, Profilarr, Cleanuparr, Reclaimerr, Maintainerr, Dispatcharr, Shelfmark, Grimmory, SuggestArr, and Tracearr (including multiple instances).
- **Web Config UI & Diagnostics:** Add services, run connection diagnostics, inspect logs, review the write audit trail, and issue scoped MCP tokens from `http://<host>:6060` without editing YAML by hand.
- **Safety Brakes:** Keeps writes disabled until explicitly enabled per service, previews write operations before confirmation, stores API keys on the server, and records every attempt in an audit log.
- **Official Multi-Arch Image:** Runs `ghcr.io/bardesss/arr-mcp:2.11.2` (`amd64`/`arm64`) with `no-new-privileges:true`, `gosu` UID/GID privilege dropping, and a native `/healthz` health check.
- **Shared Network Ready:** Attaches to `tipi_main_network` so it can reach sibling Runtipi media containers directly by container name and port.

## Quick Start

1. Start the app and immediately open `http://<host>:6060` in your browser.
2. **Claim the instance before exposing it:** the first visitor to the setup page sets the admin username and password and owns the instance.
3. Add your media services from the **Configuration** page (changes apply immediately without a restart).
4. Create a scoped MCP token in the UI and connect your MCP client to `http://<host>:6060/mcp` with `Authorization: Bearer <token>`.
5. If you expose this app behind a reverse proxy with TLS, configure `allowed_hosts` (and `trusted_proxies` if needed) in **Settings** or `/config/config.yaml`.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `LOG_LEVEL` | Pino log level (`info`, `debug`, `warn`, `error`, `trace`, `fatal`, `silent`) | `info` |
| `PUID` | User ID owning files in `/config` (via `gosu`) | `1000` |
| `PGID` | Group ID owning files in `/config` (via `gosu`) | `1000` |
| `CONTAINER_NAME` | Custom Docker container name | `arr-mcp` |

## Persistent Data

arr-mcp stores `config.yaml`, the SQLite write audit log, session data, webhook events, play history, log ring buffer, and optional IMDb dataset in `${APP_DATA_DIR}/data` mounted at `/config`.

## Links

- [Source Code (GitHub)](https://github.com/bardesss/arr-mcp)
- [Configuration Guide](https://github.com/bardesss/arr-mcp/blob/main/docs/configuration.md)
- [Security Guide](https://github.com/bardesss/arr-mcp/blob/main/docs/security.md)
- [Config UI Guide](https://github.com/bardesss/arr-mcp/blob/main/docs/config-ui.md)
