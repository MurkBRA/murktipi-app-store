# Zendriver

**[Zendriver](https://github.com/cdpdriver/zendriver)** is an undetectable, async-first Chromium automation server powered by the Chrome DevTools Protocol (CDP). Built as the modern successor to [nodriver](https://github.com/ultrafunkamsterdam/nodriver), it enables reliable web scraping and browser automation without Selenium or WebDriver detection flags.

## Features

- **Stealth Chromium:** Runs unmodified Chromium directly over CDP, avoiding standard WebDriver fingerprints.
- **Virtual Display (Xvfb):** Launches a real, non-headless browser inside a virtual display by default for maximum anti-bot compatibility.
- **CDP HTTP & WebSocket Proxy:** Exposes the Chrome DevTools Protocol on port `9224` with optional `WS_TOKEN` authentication.
- **Lightweight Image:** Minimal `debian:trixie-slim` multi-stage build with persistent browser profile storage.

## Quick Start

Connect any CDP client ([Zendriver](https://cdpdriver.github.io/zendriver/), [Playwright `connect_over_cdp`](https://playwright.dev/docs/api/class-browsertype#browser-type-connect-over-cdp), [Puppeteer](https://pptr.dev/), or Node-RED) to port **`9224`**:

```python
import zendriver as zd

browser = await zd.start(host="<server-ip>", port=9224)
```

If `WS_TOKEN` is set, pass `?token=<WS_TOKEN>` in the URL or `Authorization: Bearer <WS_TOKEN>` in the request headers.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `zendriver` |
| `WS_TOKEN` | Optional auth token for CDP HTTP/WebSocket access | *(empty)* |
| `HEADLESS` | `virtual` (Xvfb display) or `true` (native headless) | `virtual` |
| `LOCALE` | Browser language/locale (e.g. `pt-BR,en-US`) | *(empty)* |
| `PROXY_SERVER` | Optional HTTP/SOCKS5 proxy URL | *(empty)* |
| `SHM_SIZE` | Shared memory (`/dev/shm`) size | `1gb` |
| `MEM_LIMIT` | Container memory limit (prevents host RAM exhaustion) | `2g` |

## Persistent Data

Browser profiles, cookies, and session data are persisted across restarts in `${APP_DATA_DIR}/data/config/profile` (`/config/profile`).

## Links

- [Zendriver Documentation](https://cdpdriver.github.io/zendriver/)
- [Source Code (GitHub)](https://github.com/cdpdriver/zendriver)
- [PyPI Package](https://pypi.org/project/zendriver/)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/zendriver)
