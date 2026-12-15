# Browserless

**[Browserless](https://www.browserless.io)** is a headless browser automation server that lets you run Chrome, Chromium, or Firefox remotely over WebSockets and REST APIs. Built for [Playwright](https://playwright.dev/), [Puppeteer](https://pptr.dev/), web scraping, PDF generation, and automated testing.

## Features

- **Multi-Browser Support:** Choose between Chrome, Chromium, or Firefox official Browserless v2 images.
- **Session Management:** Controls maximum concurrent sessions, idle browser restarts, and session timeouts.
- **Playwright & Puppeteer Ready:** Exposes a single WebSocket and HTTP endpoint on port `9222`.
- **Preboot & CORS Controls:** Optional prebooted browser instances and CORS support for external integrations.

## Quick Start

Connect your automation client to `http://<server-ip>:9222` or `ws://<server-ip>:9222`:

```js
// Puppeteer / Playwright
const browser = await puppeteer.connect({
  browserWSEndpoint: "ws://<server-ip>:9222",
});
```

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `BROWSERLESS_IMAGE` | Browserless v2 image variant (`chrome`, `chromium`, `firefox`) | `chrome` |
| `CONTAINER_NAME` | Custom Docker container name | `browserless` |
| `SHM_SIZE` | Shared memory (`/dev/shm`) size | *(empty)* |
| `MAX_CONCURRENT_SESSIONS` | Maximum concurrent browser sessions | *(empty)* |
| `CONNECTION_TIMEOUT` | Maximum session timeout in milliseconds | *(empty)* |
| `PREBOOT_CHROME` | Keep prebooted browser instances ready (`true`/`false`) | *(empty)* |
| `CHROME_REFRESH_TIME` | Interval in ms to restart idle browser processes | *(empty)* |
| `ENABLE_CORS` | Enable CORS headers on HTTP responses (`true`/`false`) | *(empty)* |
| `DEMOING` | Enable or disable demo mode (`false`/`true`) | *(empty)* |

## Persistent Data

Browserless runs statelessly without persistent host data volumes.

## Links

- [Official Website](https://www.browserless.io)
- [Documentation](https://docs.browserless.io)
- [Source Code (GitHub)](https://github.com/browserless/browserless)
