# Zendriver

Optimized undetectable Chromium CDP server powered by [cdpdriver/zendriver](https://github.com/cdpdriver/zendriver).

## Features

- **Multi-stage minimal image**: Built on `debian:trixie-slim` + Python 3.12 with stripped ELF binaries and pruned stdlib/site-packages.
- **Virtual Display (Xvfb) or Native Headless**: Runs real non-headless Chromium inside Xvfb by default to avoid headless detection.
- **CDP HTTP & WebSocket Proxy**: Exposes Chrome DevTools Protocol on port `9222` (mapped to `9224` on host) with optional `WS_TOKEN` authentication (`Authorization: Bearer <token>` or `?token=<token>`).
- **Persistent Profile**: Stores browser profile data in `/config/profile`.
