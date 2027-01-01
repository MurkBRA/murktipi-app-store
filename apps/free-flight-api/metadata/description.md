# FreeFlight API

**[FreeFlight API](https://github.com/Ethos6/free-flight-api)** is a free, self-hosted live flight tracking API and local ADS-B aggregator. This store ships the extended multi-arch `ghcr.io/murkbra/free-flight-api:1.0.5` image (`amd64`/`arm64`), built directly on top of the digest-pinned upstream `ghcr.io/ethos6/free-flight-api:1.0.0` release on port `8095` (`${APP_PORT}:8000`).

## Features

- **Extended Provider Coverage:**
  - **adsb.fi** — Free community feed (no key required).
  - **FlyItalyADSB** — Enabled when `FLYITALYADSB_API_KEY` is provided (`X-Api-Key` header, automatic `nm -> km` radius conversion capped at `500 km`, `2.1s` pacing plus `9.0s` rolling floor protecting the free `30 req/min` / `300k/month` tier).
  - **adsb.lol** — Free community feed with automatic backoff/cooldown on HTTP `429`.
  - **AvioADSB** — Automatic last-resort fallback in anonymous mode (`10.5s` pacing and hard `90 req/24h` sliding cap under the `100/day` anonymous limit); joins primary rotation when `AVIOADSB_API_KEY` is set.
  - **airplanes.live** — Enabled when `AIRPLANES_LIVE_API_KEY` is set (remains disabled otherwise to avoid constant HTTP `403`).
  - **OpenSky Network** — Optional global snapshot (`/v1/flights/world`) and large-area fallback.
- **Staggered Rolling Cache & Failover Modes (`FREEFLIGHT_QUERY_MODE`):**
  - `rolling` *(default)*: A single global background harvester polls **one** healthy primary provider every `FREEFLIGHT_ROLLING_INTERVAL` seconds (default `5s`), stores each provider's snapshot in its own slice, merges fresh slices by ICAO hex with aged `seen_pos_s`, and serves clients instantly from memory regardless of client polling rate (zero flicker, quota-safe, idle eviction after `FREEFLIGHT_ROLLING_IDLE_TTL`).
  - `round_robin`: Queries **one** healthy primary provider per cache refresh, rotating evenly across providers and failing over immediately on errors.
  - `merge`: Queries all healthy primary providers in parallel and merges records by ICAO hex.
  - `fast`: Queries primary providers sequentially in priority order, stopping at the first valid response.
- **Real-Time CTR Kinematic Prediction (`FREEFLIGHT_PREDICT`):** Smoothly advances aircraft along straight or curved paths between staggered `5s` rolling polls using per-class speed/turn/bank/acceleration envelopes, `nav_heading` and `nav_altitude_mcp` target capture for airport approaches, out-of-order and MLAT outlier rejection, a hard `FREEFLIGHT_PREDICT_MAX_S` horizon cap, and exponential residual reconciliation when real fixes confirm or correct tracks (keeping `seen_pos` honest).
- **Grid Cache & Drop-In Compatibility:** Snaps nearby requests onto a shared cache grid (`FREEFLIGHT_CACHE_TTL`, default `5s`), serving OpenSky (`/api/states/all`) and ADSBExchange v2 (`/v2/point/{lat}/{lon}/{nm}`, `/v2/hex/`, `/v2/callsign/`, `/v2/reg/`, `/v2/type/`, `/v2/mil`, `/v2/sqk/`) endpoints ready for **RadarMASH** and `tar1090`-style clients.
- **Live Map, Real-Time SSE & Graceful Shutdown:** Built-in Leaflet map at `/`, low-latency SSE streaming at `/v2/stream/{lat}/{lon}/{nm}?interval=1` (ADSBx v2 format) and `/v1/stream/nearby` (waking instantly on fresh rolling fixes plus predicted ticks in between), `exec uvicorn` PID 1 with `STOPSIGNAL SIGTERM`, non-root `USER app`, `no-new-privileges:true`, and health check at `http://127.0.0.1:8000/health`.

## Quick Start

1. Start the app and open `http://<host>:8095` for the live map, or inspect provider health at `http://<host>:8095/v1/providers`.
2. Point **RadarMASH** (or other ADSBx v2 / `adsb.lol`-compatible clients) at:
   ```text
   http://<host>:8095/v2/point/{lat}/{lon}/{nm}
   ```
3. Disable `alerts` in RadarMASH if you want to avoid concurrent direct polling against the same public IP.
4. Set `FREEFLIGHT_API_KEYS` before exposing the service outside your LAN.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `FREEFLIGHT_QUERY_MODE` | Provider strategy (`rolling`, `round_robin`, `merge`, `fast`) | `rolling` |
| `FREEFLIGHT_PROVIDERS` | Comma-separated ADS-B networks in priority order | `adsb.fi,flyitalyadsb,adsb.lol,avioadsb,airplanes.live` |
| `FLYITALYADSB_API_KEY` | Optional FlyItalyADSB API key (`X-Api-Key`) | *(disabled)* |
| `AVIOADSB_API_KEY` | Optional AvioADSB contributor API key | *(fallback 90/24h)* |
| `AIRPLANES_LIVE_API_KEY` | Optional airplanes.live API key | *(disabled)* |
| `FREEFLIGHT_OPENSKY` | Enable OpenSky global snapshot (`true` or `false`) | `true` |
| `FREEFLIGHT_OPENSKY_CLIENT_ID` | Optional OpenSky API client ID (enables 90s refresh) | *(unset)* |
| `FREEFLIGHT_OPENSKY_CLIENT_SECRET` | Optional OpenSky API client secret | *(unset)* |
| `FREEFLIGHT_CACHE_TTL` | Shared area cache duration in seconds (`round_robin`/`merge`/`fast`/lookups) | `5` |
| `FREEFLIGHT_ROLLING_INTERVAL` | Global interval in seconds between staggered provider requests (`rolling`) | `5` |
| `FREEFLIGHT_ROLLING_STALE_TTL` | Optional max age in seconds for a provider slice in `rolling` mode | *(auto: 45–180s)* |
| `FREEFLIGHT_ROLLING_IDLE_TTL` | Seconds without client polls before pausing a region in `rolling` mode | `60` |
| `FREEFLIGHT_PREDICT` | Enable real-time CTR trajectory prediction in `rolling` mode (`true` or `false`) | `true` |
| `FREEFLIGHT_PREDICT_MAX_S` | Maximum prediction horizon in seconds without a real fix | `20` |
| `FREEFLIGHT_PREDICT_BLEND_S` | Smooth residual reconciliation duration in seconds | `2.0` |
| `FREEFLIGHT_PREDICT_TURN_DECAY_S` | Exponential turn-rate decay constant in seconds | `12` |
| `FREEFLIGHT_WORLD_TTL` | Optional OpenSky world snapshot refresh interval in seconds | *(auto: 900s / 90s)* |
| `FREEFLIGHT_TIMEOUT` | Upstream request timeout in seconds | `6` |
| `FREEFLIGHT_PHOTOS` | Fetch aircraft photos from planespotters.net (`true` or `false`) | `true` |
| `FREEFLIGHT_LOGO_URL` | Upstream PNG template for on-demand `/logos/{icao}.png` cache proxy (no bundled trademarks) | `sexym0nk3y/airline-logos` |
| `FREEFLIGHT_API_KEYS` | Optional comma-separated API keys protecting endpoints | *(unset)* |
| `FREEFLIGHT_RATE_LIMIT` | Requests per minute per key or IP (`0` = unlimited) | `0` |
| `FREEFLIGHT_CORS_ORIGINS` | Allowed CORS origins | `*` |
| `CONTAINER_NAME` | Custom Docker container name | `free-flight-api` |

## Links

- [Upstream Source Code (GitHub)](https://github.com/Ethos6/free-flight-api)
- [Upstream Image (GHCR)](https://ghcr.io/ethos6/free-flight-api)
- [Extended Image (GHCR)](https://ghcr.io/murkbra/free-flight-api)
