# Dockhand

**[Dockhand](https://dockhand.pro)** is a modern, fast, and lightweight web interface for managing Docker hosts, containers, images, volumes, networks, and Compose stacks. Designed as a clean, self-hosted Docker control plane with real-time resource monitoring.

## Features

- **Full Docker Management:** Inspect, start, stop, restart, and remove containers, images, volumes, and networks from a single dashboard.
- **Live Logs & Terminal:** Stream container logs in real time and open interactive shell sessions in your browser.
- **Compose & Stack Control:** Manage Docker Compose deployments and view stack topology clearly.
- **Lightweight Footprint:** Fast startup and minimal memory usage with direct Docker socket integration.

## Quick Start

Open `http://<server-ip>:3180` in your browser after installation to access the Dockhand dashboard and configure your initial administrator account.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `dockhand` |

## Persistent Data

Dockhand settings, user accounts, and environment configurations are persisted in `${APP_DATA_DIR}/data/dockhand` (`/app/data`).

## Links

- [Official Website](https://dockhand.pro)
- [Source Code (GitHub)](https://github.com/Finsys/dockhand)
