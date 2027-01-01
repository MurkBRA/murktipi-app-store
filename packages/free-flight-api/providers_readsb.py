"""Community ADS-B networks that speak the readsb / ADSBExchange v2 JSON schema:
adsb.fi, adsb.lol, airplanes.live, FlyItalyADSB, and AvioADSB."""

from __future__ import annotations

import time
from collections import deque
from typing import Any, ClassVar

import httpx

from ..models import Aircraft
from ..predictor import MotionHint
from .base import EMERGENCY_SQUAWKS, Provider, ProviderBusy, ProviderError, Unsupported, clean_callsign


def _int(v: Any) -> int | None:
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return None


def _float(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _source(t: str | None) -> str | None:
    if not t:
        return None
    for key in ("adsb", "mlat", "tisb", "adsc", "adsr"):
        if t.startswith(key):
            return "adsb" if key == "adsr" else key
    return "other"


def parse_readsb_with_hints(data: dict[str, Any], provider: str) -> tuple[list[Aircraft], dict[str, MotionHint]]:
    """Parse a readsb/ADSBx-v2 response and extract optional kinematic hints without altering Aircraft."""
    records = data.get("ac")
    if records is None:
        records = data.get("aircraft")
    if records is None:
        raise ProviderError("unexpected response shape")
    out: list[Aircraft] = []
    hints: dict[str, MotionHint] = {}
    for r in records or []:
        if not isinstance(r, dict):
            continue
        hex_ = str(r.get("hex", "")).lower().lstrip("~")
        lat, lon = _float(r.get("lat")), _float(r.get("lon"))
        if not hex_ or lat is None or lon is None:
            continue  # no current position
        alt = r.get("alt_baro")
        on_ground = alt == "ground"
        squawk = r.get("squawk")
        emergency = r.get("emergency")
        if emergency in (None, "none", ""):
            emergency = EMERGENCY_SQUAWKS.get(squawk or "")
        out.append(
            Aircraft(
                hex=hex_,
                callsign=clean_callsign(r.get("flight")),
                registration=r.get("r") or None,
                type=r.get("t") or None,
                description=r.get("desc") or None,
                lat=round(lat, 6),
                lon=round(lon, 6),
                altitude_ft=0 if on_ground else _int(alt),
                geo_altitude_ft=_int(r.get("alt_geom")),
                on_ground=on_ground,
                ground_speed_kt=_float(r.get("gs")),
                track=_float(
                    r.get("track")
                    if r.get("track") is not None
                    else (r.get("true_heading") if r.get("true_heading") is not None else r.get("calc_track"))
                ),
                vertical_rate_fpm=_int(r.get("baro_rate") if r.get("baro_rate") is not None else r.get("geom_rate")),
                squawk=squawk,
                emergency=emergency,
                category=r.get("category"),
                military=bool((_int(r.get("dbFlags")) or 0) & 1),
                position_source=_source(r.get("type")),
                seen_pos_s=_float(r.get("seen_pos")),
                distance_nm=_float(r.get("dst")),
                provider=provider,
                providers=[provider],
            ).fill_units()
        )
        hint = MotionHint.from_raw(r)
        if hint is not None:
            hints[hex_] = hint
    return out, hints


def parse_readsb(data: dict[str, Any], provider: str) -> list[Aircraft]:
    """Parse a readsb/ADSBx-v2 response ({"ac": [...]} or {"aircraft": [...]})."""
    aircraft, _hints = parse_readsb_with_hints(data, provider)
    return aircraft


class ReadsbProvider(Provider):
    base: ClassVar[str]
    paths: ClassVar[dict[str, str]]
    fallback_only: bool = False
    configured: bool = True

    @property
    def kinds(self) -> set[str]:  # type: ignore[override]
        return set(self.paths)

    def _headers(self) -> dict[str, str]:
        return {}

    def available(self) -> bool:
        return self.configured and super().available()

    def status(self) -> dict[str, Any]:
        info = super().status()
        info["configured"] = self.configured
        if self.fallback_only:
            info["fallback_only"] = True
        return info

    async def query(self, client: httpx.AsyncClient, kind: str, **p: Any) -> list[Aircraft]:
        if not self.configured:
            raise Unsupported(f"{self.name} is not configured")
        tmpl = self.paths.get(kind)
        if tmpl is None:
            raise Unsupported(f"{self.name} does not support {kind}")
        if kind == "point":
            p = {**p, "radius": min(int(round(p["radius"])), 250), "lat": round(p["lat"], 4), "lon": round(p["lon"], 4)}
        url = self.base + tmpl.format(**p)
        headers = self._headers()
        data = await self.get_json(client, url, headers=headers) if headers else await self.get_json(client, url)
        aircraft, hints = parse_readsb_with_hints(data, self.name)
        self.last_motion_hints = hints
        return aircraft


class AdsbLol(ReadsbProvider):
    name = "adsb.lol"
    url = "https://adsb.lol"
    license = "ODbL 1.0"
    base = "https://api.adsb.lol/v2"
    min_interval = 1.0
    paths: ClassVar[dict[str, str]] = {
        "point": "/point/{lat}/{lon}/{radius}",
        "hex": "/hex/{hex}",
        "callsign": "/callsign/{callsign}",
        "registration": "/reg/{registration}",
        "type": "/type/{type}",
        "military": "/mil",
        "squawk": "/sqk/{squawk}",
    }


class AirplanesLive(ReadsbProvider):
    name = "airplanes.live"
    url = "https://airplanes.live"
    license = "API key required (feeder or paid plan)"
    base = "https://api.airplanes.live/v2"
    min_interval = 1.1
    paths: ClassVar[dict[str, str]] = {
        "point": "/point/{lat}/{lon}/{radius}",
        "hex": "/hex/{hex}",
        "callsign": "/callsign/{callsign}",
        "registration": "/reg/{registration}",
        "type": "/type/{type}",
        "military": "/mil",
        "squawk": "/squawk/{squawk}",
    }

    def __init__(self, api_key: str | None = None, max_wait: float = 2.5) -> None:
        super().__init__(max_wait=max_wait)
        self.api_key = (api_key or "").strip() or None
        self.configured = self.api_key is not None
        if not self.configured:
            self.last_error = "disabled: set AIRPLANES_LIVE_API_KEY"

    def _headers(self) -> dict[str, str]:
        return {"X-API-Key": self.api_key} if self.api_key else {}


class AdsbFi(ReadsbProvider):
    name = "adsb.fi"
    url = "https://adsb.fi"
    license = "non-commercial use, attribution required"
    base = "https://opendata.adsb.fi/api/v2"
    min_interval = 1.1
    paths: ClassVar[dict[str, str]] = {
        "point": "/lat/{lat}/lon/{lon}/dist/{radius}",
        "hex": "/hex/{hex}",
        "callsign": "/callsign/{callsign}",
        "registration": "/registration/{registration}",
        "military": "/mil",
        "squawk": "/sqk/{squawk}",
    }


class FlyItalyAdsb(ReadsbProvider):
    name = "flyitalyadsb"
    url = "https://flyitalyadsb.com"
    license = "free tier with API key (30 req/min, 300k/month)"
    base = "https://api.flyitalyadsb.com/v2"
    min_interval = 2.1
    # Soft rolling cadence floor (~6.67 req/min = ~288k/month) protects the 300k/month free tier
    # if all other primary providers go down simultaneously.
    rolling_min_interval = 9.0
    paths: ClassVar[dict[str, str]] = {
        "point": "/lat/{lat}/lon/{lon}/dist/{radius_km}",
        "hex": "/hex/{hex}",
        "callsign": "/callsign/{callsign}",
        "registration": "/registration/{registration}",
        "military": "/mil",
        "squawk": "/sqk/{squawk}",
    }

    def __init__(self, api_key: str | None = None, max_wait: float = 2.5) -> None:
        super().__init__(max_wait=max_wait)
        self.api_key = (api_key or "").strip() or None
        self.configured = self.api_key is not None
        if not self.configured:
            self.last_error = "disabled: set FLYITALYADSB_API_KEY"

    def _headers(self) -> dict[str, str]:
        return {"X-Api-Key": self.api_key} if self.api_key else {}

    async def query(self, client: httpx.AsyncClient, kind: str, **p: Any) -> list[Aircraft]:
        if not self.configured:
            raise Unsupported(f"{self.name} is not configured")
        tmpl = self.paths.get(kind)
        if tmpl is None:
            raise Unsupported(f"{self.name} does not support {kind}")
        if kind == "point":
            radius_km = min(max(int(round(p["radius"] * 1.852)), 1), 500)
            p = {**p, "radius_km": radius_km, "lat": round(p["lat"], 4), "lon": round(p["lon"], 4)}
        url = self.base + tmpl.format(**p)
        data = await self.get_json(client, url, headers=self._headers())
        aircraft, hints = parse_readsb_with_hints(data, self.name)
        self.last_motion_hints = hints
        return aircraft


class AvioAdsb(ReadsbProvider):
    name = "avioadsb"
    url = "https://avioadsb.org"
    license = "CC BY-NC 4.0 (anon: 1 req/10s, 100/day)"
    base = "https://avioadsb.org/v1"
    anon_daily_cap = 90
    window_seconds = 86400.0
    paths: ClassVar[dict[str, str]] = {
        "point": "/point/{lat}/{lon}/{radius}",
        "hex": "/hex/{hex}",
        "callsign": "/callsign/{callsign}",
        "registration": "/reg/{registration}",
        "type": "/type/{type}",
        "military": "/mil",
        "squawk": "/squawk/{squawk}",
    }

    def __init__(self, api_key: str | None = None, max_wait: float = 2.5) -> None:
        super().__init__(max_wait=max_wait)
        self.api_key = (api_key or "").strip() or None
        self.authenticated = self.api_key is not None
        self.configured = True
        self.fallback_only = not self.authenticated
        self.min_interval = 1.1 if self.authenticated else 10.5
        self.daily_cap: int | None = None if self.authenticated else self.anon_daily_cap
        self._daily_hits: deque[float] = deque()

    def _headers(self) -> dict[str, str]:
        return {"X-API-Key": self.api_key} if self.api_key else {}

    def _prune_hits(self) -> None:
        cutoff = time.monotonic() - self.window_seconds
        while self._daily_hits and self._daily_hits[0] <= cutoff:
            self._daily_hits.popleft()

    def available(self) -> bool:
        if not super().available():
            return False
        if self.daily_cap is not None:
            self._prune_hits()
            if len(self._daily_hits) >= self.daily_cap:
                return False
        return True

    def status(self) -> dict[str, Any]:
        info = super().status()
        info["authenticated"] = self.authenticated
        if self.daily_cap is not None:
            self._prune_hits()
            info["daily_limit"] = self.daily_cap
            info["daily_remaining"] = max(0, self.daily_cap - len(self._daily_hits))
        return info

    async def query(self, client: httpx.AsyncClient, kind: str, **p: Any) -> list[Aircraft]:
        tmpl = self.paths.get(kind)
        if tmpl is None:
            raise Unsupported(f"{self.name} does not support {kind}")
        if self.daily_cap is not None:
            self._prune_hits()
            if len(self._daily_hits) >= self.daily_cap:
                raise ProviderBusy(f"daily quota reached ({self.daily_cap}/24h)")
            self._daily_hits.append(time.monotonic())
        if kind == "point":
            max_radius = 250 if self.authenticated else 100
            p = {**p, "radius": min(int(round(p["radius"])), max_radius), "lat": round(p["lat"], 4), "lon": round(p["lon"], 4)}
        url = self.base + tmpl.format(**p)
        headers = self._headers()
        data = await self.get_json(client, url, headers=headers) if headers else await self.get_json(client, url)
        aircraft, hints = parse_readsb_with_hints(data, self.name)
        self.last_motion_hints = hints
        return aircraft
