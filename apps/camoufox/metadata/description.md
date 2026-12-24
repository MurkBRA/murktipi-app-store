# Camoufox

**[Camoufox](https://camoufox.com)** is a stealth, anti-detect Firefox browser fork with engine-level C++ fingerprint spoofing. Wrapped in a lightweight [Playwright](https://playwright.dev/) WebSocket server, it enables undetectable browser automation for Playwright, [Node-RED](https://nodered.org/), and [n8n](https://n8n.io/).

## Features

- **Engine-Level Anti-Detect:** Spoofs navigator, screen, WebGL, fonts, and OS fingerprints inside Firefox itself.
- **Virtual Display (Xvfb) or Native Headless:** Runs inside an Xvfb virtual display by default or in native headless mode.
- **GeoIP & Fingerprint Controls:** Optional automatic geolocation/timezone/locale matching via `GEOIP`, plus `OS_TARGET`, `LOCALE`, `BLOCK_IMAGES`, `BLOCK_WEBRTC`, and `MAIN_WORLD_EVAL`.
- **Disk Space Optimization:** Optional `SLIM_FONTS` flag prunes large (>5 MB) CJK and emoji font files to save ~1.6 GB.

## Quick Start

Connect via Playwright `firefox.connect` on port **`9223`**:

```js
const browser = await playwright.firefox.connect("ws://<server-ip>:9223/");
const page = await browser.newPage();
await page.goto("https://example.com");
await browser.close();
```

If `WS_TOKEN` is set, pass it via `?token=<WS_TOKEN>`, path `/<WS_TOKEN>`, or `Authorization: Bearer <WS_TOKEN>`.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `camoufox` |
| `WS_TOKEN` | Optional token for WebSocket and `/json` authentication | *(empty)* |
| `HEADLESS` | `virtual` (Xvfb display) or `true` (native headless) | `virtual` |
| `SLIM_FONTS` | Prune large CJK/emoji fonts after download (`true`/`false`) | *(empty)* |
| `GEOIP` | Derive geolocation, timezone, and locale from IP (`true`/`false`) | *(empty)* |
| `OS_TARGET` | Target OS fingerprint (`windows`, `macos`, or `linux`) | *(empty)* |
| `LOCALE` | Browser locale(s), e.g. `pt-BR,en-US` | *(empty)* |
| `BLOCK_IMAGES` | Block image loading (`true`/`false`) | *(empty)* |
| `BLOCK_WEBRTC` | Disable WebRTC completely (`true`/`false`) | *(empty)* |
| `DISABLE_COOP` | Disable Cross-Origin-Opener-Policy (`true`/`false`) | *(empty)* |
| `MAIN_WORLD_EVAL` | Allow `mw:` main-world evaluation (`true`/`false`) | *(empty)* |
| `SHM_SIZE` | Shared memory (`/dev/shm`) size | `1gb` |
| `MEM_LIMIT` | Container memory limit (prevents host RAM exhaustion) | `2g` |

## Persistent Data

Downloaded browser binaries and GeoIP databases are cached across restarts in `${APP_DATA_DIR}/data/config` (`/config`).

## Links

- [Official Website](https://camoufox.com)
- [Source Code (GitHub)](https://github.com/daijro/camoufox)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/camoufox)
