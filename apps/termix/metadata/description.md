# Termix

**[Termix](https://github.com/Termix-SSH/Termix)** is a self-hosted, plugin-based server management platform offering an SSH terminal, SFTP file manager, SSH tunnel manager, and built-in remote desktop client in a unified web interface.

## Features

- **SSH Terminal & Tunnels:** Tabbed and split-pane SSH console with command snippets, port forwarding, and real-time host metrics.
- **Built-In Remote Desktop:** Native RDP, VNC, Apple Remote Desktop, RustDesk, and Telnet sessions directly in the browser without requiring a separate `guacd` container.
- **SFTP & Docker Management:** Browse and transfer files over SFTP and monitor Docker containers through Termix's modular plugin system.
- **Sandboxed Plugin Runtime:** Runs core services as non-root UID `65532` with per-plugin Linux UID isolation and Node.js permission boundaries.

## Quick Start

Open `http://<server-ip>:8080` (or your configured Runtipi reverse proxy URL) in your browser and create the initial administrator account during first-run setup.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `termix` |
| `LOG_LEVEL` | Server logging verbosity (`info`, `debug`, `warn`, `error`) | `info` |
| `ALLOW_REGISTRATION` | Override new account registration (`true` or `false`) | *(admin UI setting)* |
| `ALLOW_PASSWORD_LOGIN` | Override password authentication (`true` or `false`) | *(admin UI setting)* |
| `BASE_PATH` | Optional URL subpath prefix for reverse proxies | *(root `/`)* |
| `TRUSTED_PROXIES` | Comma-separated proxy IPs or CIDRs for `X-Forwarded-For` | *(private ranges)* |
| `REMOTE_DESKTOP_ENGINE` | Remote desktop backend (`builtin` or `guacd`) | `builtin` |
| `GUACD_URL` | External `guacd` `host:port` when using `guacd` mode | *(empty)* |

## Persistent Data

Encrypted SQLite databases, encryption keys, uploaded files, and installed plugins are persisted in `${APP_DATA_DIR}/data` across container restarts.

## Links

- [Official Website](https://termix.site)
- [Source Code (GitHub)](https://github.com/Termix-SSH/Termix)
- [Documentation](https://docs.termix.site)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/termix)
