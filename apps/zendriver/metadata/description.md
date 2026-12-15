# Zendriver

**Zendriver** is an undetectable, async-first Chromium automation server powered by the Chrome DevTools Protocol (CDP). Designed for reliable web scraping and browser automation without Selenium or WebDriver detection flags.

## ✨ Key Features

- **Stealth Chromium:** Runs unmodified Chromium via CDP (`cdpdriver/zendriver`), avoiding standard WebDriver fingerprints.
- **Virtual Display (Xvfb):** Launches a real, non-headless browser inside a virtual display by default for maximum anti-bot compatibility.
- **CDP HTTP & WebSocket Proxy:** Exposes the Chrome DevTools Protocol on port `9224` with optional `WS_TOKEN` authentication.
- **Lightweight Image:** Multi-stage `debian:trixie-slim` build with stripped binaries and minimal runtime dependencies.

## 🔌 Quick Start

Connect any CDP client (Zendriver, Playwright `connect_over_cdp`, Puppeteer, or Node-RED) to port **`9224`**:

```python
import zendriver as zd

browser = await zd.start(host="<server-ip>", port=9224)
```

If `WS_TOKEN` is set, pass `?token=<WS_TOKEN>` in the URL or `Authorization: Bearer <WS_TOKEN>` in the request headers.

## ⚙️ Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `zendriver` |
| `WS_TOKEN` | Optional auth token for CDP HTTP/WebSocket access | *(empty)* |
| `HEADLESS` | `virtual` (Xvfb display) or `true` (native headless) | `virtual` |
| `LOCALE` | Browser language/locale (e.g. `pt-BR,en-US`) | *(empty)* |
| `PROXY_SERVER` | Optional HTTP/SOCKS5 proxy URL | *(empty)* |

## 💾 Persistent Data

Browser profiles, cookies, and session data are persisted across restarts in `${APP_DATA_DIR}/data/config/profile` (`/config/profile`).
