# SeleniumBase

**[SeleniumBase](https://seleniumbase.io)** provides **CDP Mode** for stealthy, anti-detect Chromium automation without standard `chromedriver` or WebDriver detection flags. Packaged as a slim HTTP/WebSocket CDP server on `alpine:3.23`, it allows external **[Playwright](https://playwright.dev/)**, **[Node-RED](https://nodered.org/)**, **[n8n](https://n8n.io/)**, and **SeleniumBase** clients to connect remotely just like Camoufox, Zendriver, CloakBrowser, and Browserless.

## Features

- **Stealthy Playwright Mode:** Launches Chromium through SeleniumBase's Pure CDP Mode (`cdp_driver`) with stealth defaults and exposes `connect_over_cdp` on port `9225`.
- **Virtual Display (Xvfb) or Native Headless:** Runs a real headed browser inside `Xvfb` by default (`HEADLESS=virtual`) or native headless Chromium (`HEADLESS=true`) with `Headless` User-Agent cleanup.
- **Flexible Authentication & Discovery:** Supports optional `WS_TOKEN` via `Authorization: Bearer <token>`, `?token=<token>`, or `/<token>` path prefix, plus `/health`, `/json/version`, `/json/list`, direct `/` WebSocket upgrade, and an interactive status page on `/`.
- **Built-in Controls:** Supports persistent browser profiles (`/config/profile`), authenticated HTTP/HTTPS proxies, `LOCALE`, `USER_AGENT`, `AD_BLOCK`, `BLOCK_IMAGES`, and `DISABLE_CSP`.
- **Auto-Recovery & Non-Root Runtime:** Drops root privileges to UID/GID `65532` after fixing `/config` permissions and automatically restarts Chromium if the browser process exits unexpectedly.

## Quick Start

### Python Playwright

```python
from playwright.async_api import async_playwright

async with async_playwright() as p:
    browser = await p.chromium.connect_over_cdp("http://<server-ip>:9225")
    page = browser.contexts[0].pages[0]
    await page.goto("https://example.com")
    await browser.close()
```

### Node.js Playwright / Browserless-style WebSocket

```js
const browser = await chromium.connectOverCDP("ws://<server-ip>:9225");
const page = browser.contexts()[0].pages()[0];
await page.goto("https://example.com");
await browser.close();
```

If `WS_TOKEN` is set, pass `headers: { Authorization: "Bearer <WS_TOKEN>" }`, query `?token=<WS_TOKEN>`, or path `/<WS_TOKEN>`.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `seleniumbase` |
| `WS_TOKEN` | Optional auth token for CDP HTTP/WebSocket access | *(empty)* |
| `HEADLESS` | `virtual` (Xvfb display) or `true` (native headless) | `virtual` |
| `LOCALE` | Browser locale(s), e.g. `pt-BR,en-US` | *(empty)* |
| `PROXY_SERVER` | Optional proxy URL (supports `http://user:pass@host:port`) | *(empty)* |
| `USER_AGENT` | Optional custom User-Agent override | *(empty)* |
| `AD_BLOCK` | Enable SeleniumBase CDP ad/tracker blocker (`true`/`false`) | *(empty)* |
| `BLOCK_IMAGES` | Disable image loading (`true`/`false`) | *(empty)* |
| `DISABLE_CSP` | Bypass Content-Security-Policy headers (`true`/`false`) | *(empty)* |
| `SHM_SIZE` | Shared memory (`/dev/shm`) size | `1gb` |
| `MEM_LIMIT` | Container memory limit (prevents host RAM exhaustion) | `2g` |

## Persistent Data

Browser profiles, cookies, downloads, and session state persist across restarts in `${APP_DATA_DIR}/data/config` (`/config/profile` and `/config/downloads`).

## Links

- [Official Website](https://seleniumbase.io)
- [Source Code (GitHub)](https://github.com/seleniumbase/SeleniumBase)
- [PyPI Package](https://pypi.org/project/seleniumbase/)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/seleniumbase)
