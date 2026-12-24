# Brave Browser

**[Brave](https://brave.com)** is a fast, privacy-focused Chromium browser with built-in ad and tracker blocking. This containerized edition pairs Brave Browser with [Selkies](https://github.com/selkies-project/selkies) remote streaming so you can access a full desktop browser session directly from any web browser.

## Features

- **Built-in Ad and Tracker Blocking:** Blocks ads, third-party trackers, and fingerprinting by default.
- **HTML5 Remote Streaming (Selkies 2.3.1):** Smooth WebCodecs and WebAssembly browser streaming with WebSocket congestion-control pacing, Opus audio, dynamic viewport resizing, and bidirectional clipboard sync.
- **Hardware Acceleration Ready:** Includes VA-API (`mesa-va-drivers`, plus Intel `iHD`/`i965` on `amd64`), Vulkan (`mesa-vulkan-drivers`), and NVIDIA EGL libraries with automatic `/dev/dri/*` supplementary group setup when a GPU is passed through.
- **Compatibility & Fonts:** Runs Chromium with `--no-sandbox` for broad container compatibility and bundles Noto core, mono, and color emoji fonts.
- **HTTPS Out of the Box:** Generates a persistent self-signed TLS certificate on port `3003` so WebCodecs, audio, and clipboard features work over LAN or reverse proxy.
- **File Transfers:** Upload and download files directly through `/config/Downloads` using the Selkies sidebar.

## Quick Start

Open `https://<server-ip>:3003` in your browser. If `PASSWORD` is set, sign in with `CUSTOM_USER` (default `brave`) and your configured password.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `brave` |
| `TZ` | Container and browser timezone | `America/Sao_Paulo` |
| `LC_ALL` | System and browser UTF-8 locale | `pt_BR.UTF-8` |
| `GTK_THEME` | GTK3 theme applied to browser windows | `Adwaita:dark` |
| `BRAVE_CLI` | Extra command-line flags passed to Brave | `--force-dark-mode` |
| `CUSTOM_USER` | HTTP Basic Auth username (when `PASSWORD` is set) | `brave` |
| `PASSWORD` | Optional password for HTTP Basic Authentication | *(empty)* |
| `BRAVE_START_URL` | Optional URL opened automatically on startup | *(empty)* |
| `PIXELFLUX_WAYLAND` | Display backend (`true` for Wayland, `false` for X11) | `true` |
| `SHM_SIZE` | Shared memory (`/dev/shm`) size for browser tabs | `1gb` |
| `MEM_LIMIT` | Container memory (and swap) limit | `2g` |

## Optional GPU Acceleration

To enable hardware-accelerated video encoding/decoding when your host provides a GPU, pass `/dev/dri:/dev/dri` (Intel/AMD) or configure the NVIDIA Container Toolkit (`NVIDIA_DRIVER_CAPABILITIES=all` is already set). The container automatically grants UID `65532` supplementary access to the device's `video`/`render` group and configures `DRI_NODE`/`DRINODE` (plus `LIBVA_DRIVER_NAME=i965` fallback on older Intel GPUs).

## Persistent Data

Bookmarks, extensions, TLS certificates, sessions, and downloads are stored across restarts in `${APP_DATA_DIR}/data/config` (`/config`).

## Links

- [Official Website](https://brave.com)
- [Selkies Project](https://github.com/selkies-project/selkies)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/brave)
