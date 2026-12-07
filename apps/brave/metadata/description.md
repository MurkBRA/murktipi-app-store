# Brave Browser (Slim Selkies Edition)

**Brave** is a fast, privacy-focused Chromium browser with built-in ad and tracker blocking. This custom slim image (`ghcr.io/murkbra/brave`) pairs the official **Brave Browser (`1.100.62`)** (with all original languages preserved) with the self-contained **Selkies 2.3.0** streaming engine on a minimal **`debian:trixie-slim`** base—eliminating over 1 GB of unneeded desktop bloat (`firmware-nonfree`, Qt5/Qt6, KDE/Breeze themes, compilers, Node.js, Python, and `s6-overlay`) compared to generic desktop images.

## Features Included

- **WebCodecs / WebAssembly Streaming:** Smooth HTML5 remote browser session over WebSockets (port `3000`) with automatic dynamic viewport resizing.
- **Real-Time Audio (Opus):** Built-in Selkies PulseAudio server and Opus audio stream directly to your browser tab.
- **File Transfer (Upload & Download):** Transfer files seamlessly to and from `/config/Downloads` using the Selkies sidebar.
- **Clipboard Sync:** Bidirectional copy/paste across Wayland (`wl-clipboard`) and X11 (`xclip`).
- **Persistent Profile (`/config`):** Bookmarks, extensions, sessions, and downloads persist across restarts under `${APP_DATA_DIR}/data/config`.
- **Non-Root Security & Fast Shutdown:** A minimal Go supervisor adjusts `/config` ownership, automatically drops root privileges to UID/GID `65532` via `setpriv` (`PUID`/`PGID` overrides supported via `user-config`), and forwards `SIGTERM` cleanly.

## Configuration

- **Authentication (`CUSTOM_USER` / `PASSWORD`):** Set `PASSWORD` to enable HTTP Basic Authentication (`CUSTOM_USER` defaults to `brave`). Leave `PASSWORD` blank for open local network access.
- **Display Backend (`PIXELFLUX_WAYLAND`):** Defaults to `true` (Wayland via `selkies-desktop`); switch to `false` for X11 (`Xvfb`).
- **Startup URL (`BRAVE_START_URL`):** Optional URL opened automatically when Brave starts.
- **Shared Memory (`shm_size`):** Defaults to `1gb` for stable multi-tab rendering.
