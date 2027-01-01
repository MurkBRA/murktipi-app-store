"""HTTP API: live flights, lookups, routes, world snapshot, SSE streams, OpenSky- and ADSBx-v2-compatible endpoints."""

import asyncio
import json
import re
import struct
import time
import zlib
from collections import OrderedDict, defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response, StreamingResponse

from . import __version__
from .config import Settings
from .core import FreeFlight, NoData
from .models import FT_PER_M, KT_PER_MS, Aircraft, FlightsResponse

STATIC = Path(__file__).with_name("static")
SSE_HEADERS = {"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"}


class RateLimiter:
    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, list] = defaultdict(lambda: [0.0, 0])

    def allow(self, key: str) -> bool:
        if self.per_minute <= 0:
            return True
        now = time.monotonic()
        w = self.hits[key]
        if now - w[0] >= 60:
            w[0], w[1] = now, 0
        w[1] += 1
        if len(self.hits) > 50000:
            self.hits.clear()
        return w[1] <= self.per_minute


_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _unfilter_rows(raw: bytes, offset: int, w: int, h: int, bpp_bits: int) -> tuple[list[bytes], int]:
    stride = (w * bpp_bits + 7) // 8
    bpp = max(1, (bpp_bits + 7) // 8)
    rows: list[bytes] = []
    prev = bytes(stride)
    for _ in range(h):
        ftype = raw[offset]
        offset += 1
        src = raw[offset : offset + stride]
        if len(src) != stride:
            raise ValueError("truncated scanline")
        offset += stride
        if ftype == 0:
            row = bytearray(src)
        elif ftype == 1:
            row = bytearray(src)
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            row = bytearray((src[i] + prev[i]) & 0xFF for i in range(stride))
        elif ftype == 3:
            row = bytearray(stride)
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (src[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            row = bytearray(stride)
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up_left = prev[i - bpp] if i >= bpp else 0
                row[i] = (src[i] + _paeth(left, prev[i], up_left)) & 0xFF
        else:
            raise ValueError(f"unsupported PNG filter {ftype}")
        rows.append(bytes(row))
        prev = rows[-1]
    return rows, offset


def _png_chunk(ctype: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)


def normalize_logo_png(data: bytes) -> bytes:
    """Convert indexed/tRNS/grayscale/16-bit/Adam7 PNGs into plain non-interlaced 8-bit RGBA for embedded PNGdec."""
    if len(data) < 33 or data[:8] != _PNG_SIG:
        return data
    pos = 8
    ihdr: tuple[int, int, int, int, int, int, int] | None = None
    plte = b""
    trns = b""
    idat = bytearray()
    while pos + 8 <= len(data):
        ln, typ = struct.unpack(">I4s", data[pos : pos + 8])
        end = pos + 8 + ln
        if end + 4 > len(data):
            return data
        payload = data[pos + 8 : end]
        pos = end + 4
        if typ == b"IHDR" and ln == 13:
            ihdr = struct.unpack(">IIBBBBB", payload)
            if ihdr[3] == 6 and ihdr[2] == 8 and ihdr[6] == 0:
                return data
        elif typ == b"PLTE":
            plte = payload
        elif typ == b"tRNS":
            trns = payload
        elif typ == b"IDAT":
            idat.extend(payload)
        elif typ == b"IEND":
            break
    if ihdr is None:
        return data
    w, h, bit_depth, color_type, comp, flt, interlace = ihdr
    if not (1 <= w <= 512 and 1 <= h <= 512 and comp == 0 and flt == 0 and interlace in (0, 1)):
        return data
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if channels is None or bit_depth not in (1, 2, 4, 8, 16):
        return data
    try:
        dec = zlib.decompressobj()
        max_raw = w * h * 8 + h * 16 + 4096
        raw = dec.decompress(bytes(idat), max_raw)
        if dec.unconsumed_tail:
            return data
        bpp_bits = channels * bit_depth
        out = bytearray(w * h * 4)
        scale_max = (1 << bit_depth) - 1

        def sample_to_8(row: bytes, x: int, ch_off: int, nch: int) -> int:
            if bit_depth == 8:
                return row[x * nch + ch_off]
            if bit_depth == 16:
                return row[(x * nch + ch_off) * 2]
            per = 8 // bit_depth
            idx = x * nch + ch_off
            shift = 8 - bit_depth * (idx % per + 1)
            val = (row[idx // per] >> shift) & scale_max
            return val if color_type == 3 else (val * 255 + scale_max // 2) // scale_max

        def write_px(px_x: int, px_y: int, row: bytes, src_x: int) -> None:
            o = (px_y * w + px_x) * 4
            if color_type == 3:
                pi = sample_to_8(row, src_x, 0, 1)
                if pi * 3 + 3 > len(plte):
                    raise ValueError("palette index out of range")
                out[o] = plte[pi * 3]
                out[o + 1] = plte[pi * 3 + 1]
                out[o + 2] = plte[pi * 3 + 2]
                out[o + 3] = trns[pi] if pi < len(trns) else 255
            elif color_type == 0:
                gv = sample_to_8(row, src_x, 0, 1)
                out[o] = out[o + 1] = out[o + 2] = gv
                if len(trns) >= 2:
                    raw_g = struct.unpack(">H", trns[:2])[0]
                    if bit_depth == 16:
                        cur = struct.unpack(">H", row[src_x * 2 : src_x * 2 + 2])[0]
                    else:
                        per = 8 // bit_depth
                        cur = ((row[src_x // per] >> (8 - bit_depth * (src_x % per + 1))) & scale_max) if bit_depth < 8 else row[src_x]
                    out[o + 3] = 0 if cur == raw_g else 255
                else:
                    out[o + 3] = 255
            elif color_type == 2:
                out[o] = sample_to_8(row, src_x, 0, 3)
                out[o + 1] = sample_to_8(row, src_x, 1, 3)
                out[o + 2] = sample_to_8(row, src_x, 2, 3)
                if len(trns) >= 6:
                    rr, rg, rb = struct.unpack(">HHH", trns[:6])
                    if bit_depth == 16:
                        c0, c1, c2 = struct.unpack(">HHH", row[src_x * 6 : src_x * 6 + 6])
                    else:
                        c0, c1, c2 = row[src_x * 3], row[src_x * 3 + 1], row[src_x * 3 + 2]
                    out[o + 3] = 0 if (c0, c1, c2) == (rr, rg, rb) else 255
                else:
                    out[o + 3] = 255
            elif color_type == 4:
                gv = sample_to_8(row, src_x, 0, 2)
                out[o] = out[o + 1] = out[o + 2] = gv
                out[o + 3] = sample_to_8(row, src_x, 1, 2)
            else:
                out[o] = sample_to_8(row, src_x, 0, 4)
                out[o + 1] = sample_to_8(row, src_x, 1, 4)
                out[o + 2] = sample_to_8(row, src_x, 2, 4)
                out[o + 3] = sample_to_8(row, src_x, 3, 4)

        off = 0
        if interlace == 0:
            rows, off = _unfilter_rows(raw, off, w, h, bpp_bits)
            for y, row in enumerate(rows):
                for x in range(w):
                    write_px(x, y, row, x)
        else:
            for x0, y0, dx, dy in _ADAM7:
                pw = (w - x0 + dx - 1) // dx if x0 < w else 0
                ph = (h - y0 + dy - 1) // dy if y0 < h else 0
                if pw <= 0 or ph <= 0:
                    continue
                rows, off = _unfilter_rows(raw, off, pw, ph, bpp_bits)
                for py, row in enumerate(rows):
                    dst_y = y0 + py * dy
                    for px_i in range(pw):
                        write_px(x0 + px_i * dx, dst_y, row, px_i)
        scan = bytearray()
        row_len = w * 4
        for y in range(h):
            scan.append(0)
            scan.extend(out[y * row_len : (y + 1) * row_len])
        ihdr_out = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
        return _PNG_SIG + _png_chunk(b"IHDR", ihdr_out) + _png_chunk(b"IDAT", zlib.compress(bytes(scan), 6)) + _png_chunk(b"IEND", b"")
    except Exception:  # noqa: BLE001 - keep original bytes if PNG normalization fails unexpectedly
        return data


def apply_filters(
    res: FlightsResponse,
    *,
    min_alt: int | None = None,
    max_alt: int | None = None,
    on_ground: bool | None = None,
    military: bool | None = None,
    type: str | None = None,  # noqa: A002
    limit: int | None = None,
) -> FlightsResponse:
    ac = res.aircraft
    if min_alt is not None:
        ac = [a for a in ac if (a.altitude_ft or 0) >= min_alt]
    if max_alt is not None:
        ac = [a for a in ac if (a.altitude_ft or 0) <= max_alt]
    if on_ground is not None:
        ac = [a for a in ac if a.on_ground == on_ground]
    if military is not None:
        ac = [a for a in ac if a.military == military]
    if type:
        types = {t.strip().upper() for t in type.split(",")}
        ac = [a for a in ac if (a.type or "").upper() in types]
    total = len(ac)
    if limit:
        ac = ac[:limit]
    return res.model_copy(update={"aircraft": ac, "count": total})


def to_v2(a: Aircraft) -> dict[str, Any]:
    """ADSBExchange v2 / readsb record."""
    d: dict[str, Any] = {
        "hex": a.hex,
        "type": {"adsb": "adsb_icao", "mlat": "mlat", "tisb": "tisb_icao", "adsc": "adsc"}.get(a.position_source or "", "other"),
        "flight": (a.callsign or "").ljust(8) if a.callsign else None,
        "r": a.registration,
        "t": a.type,
        "desc": a.description,
        "alt_baro": "ground" if a.on_ground else a.altitude_ft,
        "alt_geom": a.geo_altitude_ft,
        "gs": a.ground_speed_kt,
        "track": a.track,
        "baro_rate": a.vertical_rate_fpm,
        "squawk": a.squawk,
        "emergency": a.emergency or "none",
        "category": a.category,
        "lat": a.lat,
        "lon": a.lon,
        "seen_pos": a.seen_pos_s,
        "dbFlags": 1 if a.military else 0,
        "dst": a.distance_nm,
    }
    return {k: v for k, v in d.items() if v is not None}


def to_opensky_state(a: Aircraft, now: float) -> list[Any]:
    """OpenSky state vector (17 fields + category)."""
    t = int(now - (a.seen_pos_s or 0))
    src = {"adsb": 0, "mlat": 2, "flarm": 3}.get(a.position_source or "", 1)
    return [
        a.hex,
        (a.callsign or "").ljust(8) if a.callsign else None,
        a.origin_country or "",
        t,
        t,
        a.lon,
        a.lat,
        round(a.altitude_ft / FT_PER_M, 2) if a.altitude_ft is not None else None,
        a.on_ground,
        round(a.ground_speed_kt / KT_PER_MS, 2) if a.ground_speed_kt is not None else None,
        a.track,
        round(a.vertical_rate_fpm / FT_PER_M / 60, 2) if a.vertical_rate_fpm is not None else None,
        None,
        round(a.geo_altitude_ft / FT_PER_M, 2) if a.geo_altitude_ft is not None else None,
        a.squawk,
        False,
        src,
        0,
    ]


def create_app(settings: Settings | None = None, ff: FreeFlight | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    limiter = RateLimiter(settings.rate_limit)
    logo_cache: OrderedDict[str, tuple[float, bytes | None]] = OrderedDict()
    logo_inflight: dict[str, asyncio.Task[bytes | None]] = {}
    logo_re = re.compile(r"^[A-Z0-9]{2,4}$")
    logo_pos_ttl = 7 * 86400.0
    logo_neg_ttl = 6 * 3600.0
    logo_max_items = 256
    logo_max_bytes = 262144

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.ff = ff or FreeFlight(settings)
        yield
        await app.state.ff.aclose()

    app = FastAPI(
        title="FreeFlight API",
        version=__version__,
        description=(
            "Free, self-hosted live flight tracking API. Merges adsb.fi, FlyItalyADSB, adsb.lol, AvioADSB and "
            "airplanes.live community ADS-B networks plus the OpenSky Network global snapshot. Includes rolling CTR "
            "prediction, routes, aircraft details, photos, SSE streams (/v1/stream/nearby and /v2/stream) and "
            "OpenSky / ADSBExchange-v2 compatible endpoints."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])

    async def auth(request: Request) -> None:
        h = request.headers
        token = None
        authz = h.get("authorization", "")
        if authz.lower().startswith("bearer "):
            token = authz[7:].strip()
        token = token or h.get("x-api-key") or request.query_params.get("api_key")
        if settings.api_keys and token not in settings.api_keys:
            raise HTTPException(401, "invalid or missing API key")
        if not limiter.allow(token or (request.client.host if request.client else "anon")):
            raise HTTPException(429, "rate limit exceeded", headers={"Retry-After": "60"})

    def get_ff(request: Request) -> FreeFlight:
        return request.app.state.ff

    Auth = Depends(auth)
    FF = Annotated[FreeFlight, Depends(get_ff)]
    Lat = Annotated[float, Query(ge=-90, le=90)]
    Lon = Annotated[float, Query(ge=-180, le=180)]

    class Filters:
        def __init__(
            self,
            min_alt: Annotated[int | None, Query(description="Minimum altitude, feet")] = None,
            max_alt: Annotated[int | None, Query(description="Maximum altitude, feet")] = None,
            on_ground: bool | None = None,
            military: bool | None = None,
            type: Annotated[str | None, Query(description="ICAO type codes, comma-separated (A320,B738)")] = None,  # noqa: A002
            limit: Annotated[int | None, Query(ge=1, le=20000)] = None,
        ) -> None:
            self.kw = {"min_alt": min_alt, "max_alt": max_alt, "on_ground": on_ground, "military": military, "type": type, "limit": limit}

    F = Annotated[Filters, Depends()]

    async def guard(coro):
        try:
            return await coro
        except NoData as exc:
            raise HTTPException(503, str(exc)) from exc

    # ------------------------------------------------------------- meta
    @app.get("/", include_in_schema=False)
    async def index() -> HTMLResponse:
        return HTMLResponse((STATIC / "index.html").read_text(encoding="utf-8"))

    @app.get("/health", tags=["meta"])
    async def health() -> dict[str, Any]:
        return {"status": "ok", "version": __version__}

    @app.get("/v1/providers", tags=["meta"], dependencies=[Auth])
    async def providers(ff_: FF) -> dict[str, Any]:
        return ff_.status()

    # ------------------------------------------------------------- live flights
    @app.get("/v1/flights/nearby", response_model=FlightsResponse, tags=["flights"], dependencies=[Auth])
    async def nearby(ff_: FF, f: F, lat: Lat, lon: Lon, radius_nm: Annotated[float, Query(gt=0, le=250)] = 50) -> FlightsResponse:
        return apply_filters(await guard(ff_.nearby(lat, lon, radius_nm)), **f.kw)

    @app.get("/v1/flights/bbox", response_model=FlightsResponse, tags=["flights"], dependencies=[Auth])
    async def bbox(ff_: FF, f: F, lamin: Lat, lomin: Lon, lamax: Lat, lomax: Lon) -> FlightsResponse:
        return apply_filters(await guard(ff_.bbox(lamin, lomin, lamax, lomax)), **f.kw)

    @app.get("/v1/flights/world", response_model=FlightsResponse, tags=["flights"], dependencies=[Auth])
    async def world(ff_: FF, f: F) -> FlightsResponse:
        return apply_filters(await guard(ff_.world()), **f.kw)

    @app.get("/v1/flights/military", response_model=FlightsResponse, tags=["flights"], dependencies=[Auth])
    async def military(ff_: FF, f: F) -> FlightsResponse:
        return apply_filters(await guard(ff_.military()), **f.kw)

    @app.get("/v1/flights/emergencies", response_model=FlightsResponse, tags=["flights"], dependencies=[Auth])
    async def emergencies(ff_: FF) -> FlightsResponse:
        return await guard(ff_.emergencies())

    @app.get("/v1/flights/squawk/{code}", response_model=FlightsResponse, tags=["flights"], dependencies=[Auth])
    async def squawk(ff_: FF, code: str) -> FlightsResponse:
        if not (len(code) == 4 and code.isdigit()):
            raise HTTPException(400, "squawk must be 4 digits")
        return await guard(ff_.squawk(code))

    @app.get("/v1/flights/type/{icao_type}", response_model=FlightsResponse, tags=["flights"], dependencies=[Auth])
    async def by_type(ff_: FF, f: F, icao_type: str) -> FlightsResponse:
        return apply_filters(await guard(ff_.lookup("type", icao_type)), **f.kw)

    # ------------------------------------------------------------- one aircraft / flight
    @app.get("/v1/aircraft/{hex}", response_model=FlightsResponse, tags=["lookup"], dependencies=[Auth])
    async def aircraft(ff_: FF, hex: str) -> FlightsResponse:  # noqa: A002
        return await guard(ff_.lookup("hex", hex))

    @app.get("/v1/callsign/{callsign}", response_model=FlightsResponse, tags=["lookup"], dependencies=[Auth])
    async def callsign(ff_: FF, callsign: str) -> FlightsResponse:
        return await guard(ff_.lookup("callsign", callsign))

    @app.get("/v1/registration/{reg}", response_model=FlightsResponse, tags=["lookup"], dependencies=[Auth])
    async def registration(ff_: FF, reg: str) -> FlightsResponse:
        return await guard(ff_.lookup("registration", reg))

    @app.get("/v1/track/{ident}", tags=["lookup"], dependencies=[Auth])
    async def track(ff_: FF, ident: str) -> dict[str, Any]:
        """Callsign (BAW117) or ICAO hex (4ca7b5): live position + route + aircraft details + photo."""
        return await ff_.track(ident)

    @app.get("/v1/route/{callsign}", tags=["lookup"], dependencies=[Auth])
    async def route(ff_: FF, callsign: str) -> dict[str, Any]:
        r = await ff_.enricher.route(ff_.client, callsign)
        if not r:
            raise HTTPException(404, "route not found")
        return r.model_dump()

    @app.get("/v1/aircraft/{hex}/info", tags=["lookup"], dependencies=[Auth])
    async def aircraft_info(ff_: FF, hex: str) -> dict[str, Any]:  # noqa: A002
        info = await ff_.enricher.aircraft(ff_.client, hex)
        if not info:
            raise HTTPException(404, "aircraft not found")
        return info.model_dump()

    # ------------------------------------------------------------- airline logo proxy (on-demand cache, no bundled trademarks)
    async def fetch_logo_png(ff_: FreeFlight, code: str) -> bytes | None:
        now = time.monotonic()
        hit = logo_cache.get(code)
        if hit and hit[0] > now:
            logo_cache.move_to_end(code)
            return hit[1]
        if not settings.logo_url or "{icao}" not in settings.logo_url:
            return None
        task = logo_inflight.get(code)
        if task is None:
            async def run() -> bytes | None:
                url = settings.logo_url.replace("{icao}", code)
                data: bytes | None = None
                try:
                    resp = await ff_.client.get(url, timeout=6.0)
                    if resp.status_code == 200 and len(resp.content) <= logo_max_bytes and resp.content[:8] == _PNG_SIG:
                        data = normalize_logo_png(resp.content)
                except Exception:  # noqa: BLE001 - cache short negative entry only on clean miss below
                    logo_inflight.pop(code, None)
                    return None
                ttl = logo_pos_ttl if data is not None else logo_neg_ttl
                logo_cache[code] = (time.monotonic() + ttl, data)
                logo_cache.move_to_end(code)
                while len(logo_cache) > logo_max_items:
                    logo_cache.popitem(last=False)
                logo_inflight.pop(code, None)
                return data
            task = asyncio.create_task(run())
            logo_inflight[code] = task
        return await asyncio.shield(task)

    @app.get("/logos/{icao}.png", tags=["assets"])
    @app.get("/v1/logos/{icao}.png", include_in_schema=False)
    async def airline_logo(ff_: FF, icao: str) -> Response:
        code = icao.strip().upper()
        if not logo_re.match(code):
            raise HTTPException(400, "invalid ICAO code")
        data = await fetch_logo_png(ff_, code)
        if not data:
            raise HTTPException(404, "logo not found")
        return Response(content=data, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

    # ------------------------------------------------------------- OpenSky-compatible
    @app.get("/api/states/all", tags=["compat: OpenSky"], dependencies=[Auth])
    async def opensky_states(
        ff_: FF,
        lamin: float | None = None,
        lomin: float | None = None,
        lamax: float | None = None,
        lomax: float | None = None,
        icao24: str | None = None,
    ) -> dict[str, Any]:
        if icao24:
            res = await guard(ff_.lookup("hex", icao24))
        elif None not in (lamin, lomin, lamax, lomax):
            res = await guard(ff_.bbox(lamin, lomin, lamax, lomax))  # type: ignore[arg-type]
        else:
            res = await guard(ff_.world())
        now = time.time()
        return {"time": int(now), "states": [to_opensky_state(a, now) for a in res.aircraft]}

    # ------------------------------------------------------------- ADSBExchange v2 / adsb.lol-compatible
    def v2(res: FlightsResponse) -> dict[str, Any]:
        now = int(time.time() * 1000)
        return {"ac": [to_v2(a) for a in res.aircraft], "msg": "No error", "now": now, "total": res.count, "ctime": now, "ptime": 0}

    # ------------------------------------------------------------- streaming
    @app.get("/v1/stream/nearby", tags=["stream"], dependencies=[Auth])
    async def stream(
        request: Request,
        ff_: FF,
        lat: Lat,
        lon: Lon,
        radius_nm: Annotated[float, Query(gt=0, le=250)] = 50,
        interval: Annotated[float, Query(ge=0.5, le=60)] = 5,
    ) -> StreamingResponse:
        """Server-Sent Events: immediate push on real fixes in rolling mode, plus predicted ticks every `interval`s."""
        key = ff_.region_key(lat, lon, radius_nm)

        async def events():
            seen_ver = 0
            while not ff_._closing and not await request.is_disconnected():
                try:
                    res = await ff_.nearby(lat, lon, radius_nm)
                    reg = ff_._rolling_regions.get(key)
                    if reg is not None:
                        seen_ver = reg.version
                    yield f"data: {res.model_dump_json()}\n\n"
                except NoData as exc:
                    yield f"event: error\ndata: {json.dumps({'error': str(exc)})}\n\n"
                    await asyncio.sleep(min(interval, 2.0))
                    continue
                seen_ver = await ff_.wait_region_update(key, seen_ver, interval)

        return StreamingResponse(events(), media_type="text/event-stream", headers=SSE_HEADERS)

    @app.get("/v2/stream/{lat}/{lon}/{radius}", tags=["stream"], dependencies=[Auth])
    async def v2_stream(
        request: Request,
        ff_: FF,
        lat: float,
        lon: float,
        radius: float,
        interval: Annotated[float, Query(ge=0.25, le=30)] = 1.0,
    ) -> StreamingResponse:
        """ADSBx v2 SSE stream: pushes real rolling fixes immediately and CTR-predicted ticks every `interval`s."""
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise HTTPException(400, "coordinates out of range")
        r_nm = max(1.0, min(float(radius), 250.0))
        key = ff_.region_key(lat, lon, r_nm)

        async def events():
            seen_ver = 0
            while not ff_._closing and not await request.is_disconnected():
                try:
                    res = await ff_.nearby(lat, lon, r_nm)
                    reg = ff_._rolling_regions.get(key)
                    if reg is not None:
                        seen_ver = reg.version
                    payload = v2(res)
                    payload["rev"] = seen_ver
                    yield f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"
                except NoData as exc:
                    yield f"event: error\ndata: {json.dumps({'error': str(exc)}, separators=(',', ':'))}\n\n"
                    await asyncio.sleep(min(interval, 2.0))
                    continue
                seen_ver = await ff_.wait_region_update(key, seen_ver, interval)

        return StreamingResponse(events(), media_type="text/event-stream", headers=SSE_HEADERS)

    @app.get("/v2/point/{lat}/{lon}/{radius}", tags=["compat: ADSBx v2"], dependencies=[Auth])
    async def v2_point(ff_: FF, lat: float, lon: float, radius: float) -> dict[str, Any]:
        return v2(await guard(ff_.nearby(lat, lon, min(radius, 250))))

    @app.get("/v2/hex/{value}", tags=["compat: ADSBx v2"], dependencies=[Auth])
    @app.get("/v2/icao/{value}", include_in_schema=False, dependencies=[Auth])
    async def v2_hex(ff_: FF, value: str) -> dict[str, Any]:
        return v2(await guard(ff_.lookup("hex", value)))

    @app.get("/v2/callsign/{value}", tags=["compat: ADSBx v2"], dependencies=[Auth])
    async def v2_callsign(ff_: FF, value: str) -> dict[str, Any]:
        return v2(await guard(ff_.lookup("callsign", value)))

    @app.get("/v2/reg/{value}", tags=["compat: ADSBx v2"], dependencies=[Auth])
    @app.get("/v2/registration/{value}", include_in_schema=False, dependencies=[Auth])
    async def v2_reg(ff_: FF, value: str) -> dict[str, Any]:
        return v2(await guard(ff_.lookup("registration", value)))

    @app.get("/v2/type/{value}", tags=["compat: ADSBx v2"], dependencies=[Auth])
    async def v2_type(ff_: FF, value: str) -> dict[str, Any]:
        return v2(await guard(ff_.lookup("type", value)))

    @app.get("/v2/mil", tags=["compat: ADSBx v2"], dependencies=[Auth])
    async def v2_mil(ff_: FF) -> dict[str, Any]:
        return v2(await guard(ff_.military()))

    @app.get("/v2/sqk/{code}", tags=["compat: ADSBx v2"], dependencies=[Auth])
    @app.get("/v2/squawk/{code}", include_in_schema=False, dependencies=[Auth])
    async def v2_sqk(ff_: FF, code: str) -> dict[str, Any]:
        return v2(await guard(ff_.squawk(code)))

    return app


app = create_app()
