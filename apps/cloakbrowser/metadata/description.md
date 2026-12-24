# CloakBrowser

**[CloakBrowser](https://cloakbrowser.dev)** is a stealth Chromium browser with source-level fingerprint patches for web automation, scraping, and AI agents. Running the official `cloakhq/cloakbrowser` image in `cloakserve` mode exposes a Chrome DevTools Protocol (CDP) multiplexer compatible with **[Playwright](https://playwright.dev/)**, **[Puppeteer](https://pptr.dev/)**, **[Node-RED](https://nodered.org/)**, and **[n8n](https://n8n.io/)**.

## Features

- **Source-Level Stealth Chromium:** Passes modern bot-detection checks using a patched Chromium binary downloaded on first launch with your license key.
- **Persistent Per-Seed Profiles:** Runs `cloakserve` with `--data-dir=/profiles` and `--keep-profiles` so cookies, logins, history, and paired fingerprint seeds persist across restarts.
- **Automatic Idle Cleanup:** Closes idle browser processes after `300` seconds by default via `CLOAKSERVE_IDLE_TIMEOUT` to free memory while keeping saved profiles intact.
- **Third-Party Cookie Compatibility:** Enables `--fingerprint-allow-3p-cookies` for cross-site flows such as SSO, payments, and embedded widgets.
- **Built-in Status Healthcheck:** Polls `GET /` on port `9222` so Docker healthchecks verify `cloakserve` without waking an idle Chromium process.
- **Memory Bounds:** Configures `mem_limit: 2g`, `memswap_limit: 2g`, and `shm_size: 2g` by default.

## Quick Start

From another container on `tipi_main_network` (such as Node-RED or n8n), connect directly to port `9222`:

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp("http://cloakbrowser:9222?fingerprint=12345")
    page = browser.new_page()
    page.goto("https://example.com")
    print(page.title())
    browser.close()
```

From the host machine or local network, use the mapped host port (`9227` by default):

```text
http://<server-ip>:9227?fingerprint=12345
```

You can also pass per-connection options as query parameters (`fingerprint`, `timezone`, `locale`, `proxy`, and `geoip=true`), or call `POST http://cloakbrowser:9222/fingerprint/<seed>/close` to stop a seed's browser immediately.

To override global flags (`--proxy-server`, `--headless=false`, or `--fingerprint`) or mount custom Windows fonts read-only at `/usr/share/fonts/truetype/windows:ro`, customize the app's `docker-compose.yml` in Runtipi `user-config`.

> **Security Note:** CDP grants full remote control over the browser and its saved sessions. Never expose port `9222` or `9227` publicly to the internet.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `cloakbrowser` |
| `CLOAKBROWSER_LICENSE_KEY` | Required CloakBrowser license key for downloading the Chromium binary | *(required)* |
| `CLOAKBROWSER_RELEASE_CHANNEL` | Binary release channel (`stable` or `preview`) | `stable` |
| `CLOAKSERVE_IDLE_TIMEOUT` | Idle timeout in seconds before closing disconnected browser processes (`0` disables) | `300` |
| `SHM_SIZE` | Shared memory (`/dev/shm`) size for Chromium | `2g` |

## Persistent Data

Browser profiles, cookies, and paired fingerprint seeds persist in `${APP_DATA_DIR}/data/profiles` (`/profiles`). The downloaded Chromium binary cache persists in `${APP_DATA_DIR}/data/cache` (`/root/.cloakbrowser`) so container recreations and updates do not re-download it.

## Links

- [Official Website](https://cloakbrowser.dev)
- [Source Code (GitHub)](https://github.com/CloakHQ/CloakBrowser)
- [Docker Hub (cloakhq/cloakbrowser)](https://hub.docker.com/r/cloakhq/cloakbrowser)
