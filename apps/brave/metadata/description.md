# Brave Browser (Slim Selkies Edition)

**Brave** is a fast, privacy-focused Chromium browser with built-in ad and tracker blocking. This custom slim image (`ghcr.io/murkbra/brave`) pairs the official **Brave Browser (`1.100.62`)** (with all original languages preserved) with the self-contained **Selkies 2.3.0** streaming engine on a minimal **`debian:trixie-slim`** base—eliminating over 1 GB of unneeded desktop bloat (`firmware-nonfree`, Qt5/Qt6, KDE/Breeze themes, compilers, Node.js, Python, and `s6-overlay`) compared to generic desktop images.

## Features Included

- **HTTPS Secure Context (Port `3001`):** Serves HTTPS out of the box with a persistent auto-generated self-signed TLS certificate (`/config/ssl/cert.pem`) so WebCodecs, Opus audio, clipboard sync, and file transfer work cleanly over LAN IP (`https://<server-ip>:3003`) or through Runtipi's Traefik reverse proxy.
- **WebCodecs / WebAssembly Streaming:** Smooth HTML5 remote browser session over secure WebSockets with automatic dynamic viewport resizing.
- **Real-Time Audio (Opus):** Built-in Selkies PulseAudio server and Opus audio stream directly to your browser tab.
- **File Transfer (Upload & Download):** Transfer files seamlessly to and from `/config/Downloads` using the Selkies sidebar.
- **Clipboard Sync:** Bidirectional copy/paste across Wayland (`wl-clipboard`) and X11 (`xclip`).
- **Native Chromium Sandbox & Non-Root Security:** Runs with `seccomp:unconfined` and a minimal Go supervisor that drops root privileges to UID/GID `65532` via `setpriv`, enabling Brave's built-in user-namespace sandbox automatically (with safe fallback to `--no-sandbox` if the host kernel restricts unprivileged user namespaces) and forwarding `SIGTERM` cleanly.
- **Persistent Profile (`/config`):** Bookmarks, extensions, TLS certificates, sessions, and downloads persist across restarts under `${APP_DATA_DIR}/data/config`.

## Configuration

- **Timezone (`TZ`):** Defaults to `America/Sao_Paulo` (full `tzdata` included).
- **Locale (`LC_ALL`):** Defaults to `pt_BR.UTF-8` (`pt_BR.UTF-8` and `en_US.UTF-8` are pre-generated; other UTF-8 locales are generated automatically on startup).
- **Dark Mode (`GTK_THEME` / `BRAVE_CLI`):** Defaults to `GTK_THEME=Adwaita:dark` and `BRAVE_CLI=--force-dark-mode`.
- **Authentication (`CUSTOM_USER` / `PASSWORD`):** Set `PASSWORD` to enable HTTP Basic Authentication (`CUSTOM_USER` defaults to `brave`). Leave `PASSWORD` blank for open local network access.
- **Display Backend (`PIXELFLUX_WAYLAND`):** Defaults to `true` (Wayland via `selkies-desktop`); switch to `false` for X11 (`Xvfb`).
- **Startup URL (`BRAVE_START_URL`):** Optional URL opened automatically when Brave starts.
- **Shared Memory (`shm_size`):** Defaults to `1gb` for stable multi-tab rendering.
