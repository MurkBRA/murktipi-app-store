# FreeFlight API

**[FreeFlight API](https://github.com/Ethos6/free-flight-api)** is a free, self-hosted live flight tracking API and local ADS-B aggregator. It runs the official multi-arch `ghcr.io/ethos6/free-flight-api:1.0.0` image (`amd64`/`arm64`) as a single stateless container on port `8095` (`${APP_PORT}:8000`).

## Features

- **Multi-Network Merging & Failover:** Queries volunteer ADS-B networks (`adsb.lol`, `airplanes.live`, and `adsb.fi`), deduplicates aircraft by ICAO hex, keeps the freshest position, and applies per-provider pacing plus circuit breakers on HTTP `429`/`5xx` errors.
- **Grid Cache & Request Coalescing:** Snaps nearby requests onto a shared cache grid (default `5s` TTL) so multiple local clients share upstream queries instead of flooding a single API.
- **Drop-In Compatibility:** Exposes OpenSky-compatible (`/api/states/all`) and ADSBExchange v2-compatible (`/v2/point/{lat}/{lon}/{nm}`, `/v2/hex/`, `/v2/callsign/`, `/v2/reg/`, `/v2/type/`, `/v2/mil`, `/v2/sqk/`) endpoints returning `ac[]` records.
- **Live Map, Enrichment & Streaming:** Serves a built-in Leaflet live map at `/`, Server-Sent Events at `/v1/stream/nearby`, route/photo enrichment via adsbdb and planespotters.net, and an optional OpenSky global snapshot at `/v1/flights/world`.
- **Single-Worker Design:** Keeps one Uvicorn worker on purpose so pacing, caching, and request coalescing live in-process and stay within upstream limits.
- **Health Check & Hardening:** Uses `no-new-privileges:true`, runs as non-root UID `10001` inside the official image, and probes `http://127.0.0.1:8000/health`.

## Quick Start

1. Start the app and open `http://<host>:8095` for the live map and API documentation (`/docs`).
2. Test a local query:
   ```text
   http://<host>:8095/v1/flights/nearby?lat=-16.62&lon=-49.24&radius_nm=50
   ```
3. Point **RadarMASH** (or other ADSBx v2 / `adsb.lol`-compatible clients) at the drop-in endpoint:
   ```text
   http://<host>:8095/v2/point/{lat}/{lon}/{nm}
   ```
4. If you expose this service outside your LAN, set `FREEFLIGHT_API_KEYS` and optionally `FREEFLIGHT_RATE_LIMIT`.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `FREEFLIGHT_PROVIDERS` | Comma-separated ADS-B networks to merge in priority order | `adsb.lol,airplanes.live,adsb.fi` |
| `FREEFLIGHT_OPENSKY` | Enable OpenSky global snapshot (`true` or `false`) | `true` |
| `FREEFLIGHT_OPENSKY_CLIENT_ID` | Optional OpenSky API client ID (enables 90s world refresh) | *(unset)* |
| `FREEFLIGHT_OPENSKY_CLIENT_SECRET` | Optional OpenSky API client secret | *(unset)* |
| `FREEFLIGHT_CACHE_TTL` | Shared area cache duration in seconds | `5` |
| `FREEFLIGHT_WORLD_TTL` | Optional OpenSky world snapshot refresh interval in seconds | *(auto: 900s / 90s)* |
| `FREEFLIGHT_TIMEOUT` | Upstream request timeout in seconds | `6` |
| `FREEFLIGHT_PHOTOS` | Fetch aircraft photos from planespotters.net (`true` or `false`) | `true` |
| `FREEFLIGHT_API_KEYS` | Optional comma-separated API keys protecting endpoints | *(unset)* |
| `FREEFLIGHT_RATE_LIMIT` | Requests per minute per key or IP (`0` = unlimited) | `0` |
| `FREEFLIGHT_CORS_ORIGINS` | Allowed CORS origins | `*` |
| `CONTAINER_NAME` | Custom Docker container name | `free-flight-api` |

## Upstream Terms

FreeFlight aggregates public community feeds with their own terms (`adsb.lol`: ODbL 1.0; `airplanes.live`, `adsb.fi`, and OpenSky: non-commercial use / attribution). For commercial use, obtain appropriate licenses or disable specific providers via `FREEFLIGHT_PROVIDERS` and `FREEFLIGHT_OPENSKY=false`.

## Links

- [Source Code (GitHub)](https://github.com/Ethos6/free-flight-api)
- [Container Image (GHCR)](https://ghcr.io/ethos6/free-flight-api)
- [Release v1.0.0](https://github.com/Ethos6/free-flight-api/releases/tag/v1.0.0)
