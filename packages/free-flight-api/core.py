"""FreeFlight: queries several free ADS-B networks, merges or rotates them, caches and coalesces requests.

In the default ``rolling`` mode, a single background harvester polls one healthy primary provider
every ``FREEFLIGHT_ROLLING_INTERVAL`` seconds (default 5s), stores each provider's snapshot in its
own per-region slice, and serves every client directly from the merged in-memory cache in < 1 ms
without blocking on upstream HTTP or flickering between networks.

Legacy modes remain supported:
- ``round_robin``: one primary provider per cache refresh (rotates per refresh).
- ``merge``: all healthy primary providers queried in parallel per cache refresh.
- ``fast``: primary providers queried sequentially in priority order.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from . import __version__
from .config import Settings
from .enrich import Enricher, TTLCache
from .models import Aircraft, FlightsResponse, ProviderReport
from .predictor import KinematicPredictor, MotionHint
from .providers import (
    READSB_PROVIDERS,
    AdsbFi,
    AdsbLol,
    AirplanesLive,
    AvioAdsb,
    FlyItalyAdsb,
    OpenSky,
    Provider,
    ProviderBlocked,
    ProviderBusy,
    ProviderError,
    Unsupported,
    haversine_nm,
)
from .providers.base import USER_AGENT

MAX_RADIUS_NM = 250
RADIUS_BUCKETS = (25, 50, 100, 150, 200, 250)


class NoData(Exception):
    """No provider could answer."""


@dataclass
class _ProviderSlice:
    aircraft: list[Aircraft]
    fetched_at: float  # time.monotonic()
    wall_ts: float  # time.time()
    report: ProviderReport
    hints: dict[str, MotionHint] = field(default_factory=dict)


@dataclass
class _RollingRegion:
    key: str
    lat: float
    lon: float
    radius: int
    last_access: float
    last_tick_at: float = 0.0
    slices: dict[str, _ProviderSlice] = field(default_factory=dict)
    last_attempt_at: dict[str, float] = field(default_factory=dict)
    last_reports: dict[str, ProviderReport] = field(default_factory=dict)
    last_error: str | None = None
    primed: bool = False
    dirty: bool = True
    merged_aircraft: list[Aircraft] = field(default_factory=list)
    merged_base_mono: float = 0.0
    merged_wall_ts: float = 0.0
    merged_hints: dict[str, MotionHint] = field(default_factory=dict)
    predictor: KinematicPredictor | None = None
    version: int = 0
    waiters: set[asyncio.Event] = field(default_factory=set)


def _build_provider(name: str, settings: Settings) -> Provider | None:
    if name == AdsbFi.name:
        return AdsbFi()
    if name == AdsbLol.name:
        return AdsbLol()
    if name == FlyItalyAdsb.name:
        return FlyItalyAdsb(api_key=settings.flyitalyadsb_api_key)
    if name == AvioAdsb.name:
        return AvioAdsb(api_key=settings.avioadsb_api_key)
    if name == AirplanesLive.name:
        return AirplanesLive(api_key=settings.airplanes_live_api_key)
    cls = READSB_PROVIDERS.get(name)
    return cls() if cls is not None else None


def _is_fresher(cand: Aircraft, cur: Aircraft) -> bool:
    """Return True if cand's position is fresher than cur's.

    Lists passed to merge_aircraft are ordered oldest -> newest, so ties and
    all-None pairs break toward the newer slice.
    """
    if cand.seen_pos_s is None and cur.seen_pos_s is None:
        return True
    if cand.seen_pos_s is None:
        return False
    if cur.seen_pos_s is None:
        return True
    return cand.seen_pos_s <= cur.seen_pos_s


def merge_aircraft(lists: list[list[Aircraft]]) -> list[Aircraft]:
    """Merge by ICAO hex. The freshest position wins; missing fields are filled from other networks.

    Input lists should be ordered oldest -> newest so ties break toward the newer slice.
    """
    merged: dict[str, Aircraft] = {}
    for items in lists:
        for a in items:
            cur = merged.get(a.hex)
            if cur is None:
                merged[a.hex] = a.model_copy(update={"providers": list(a.providers)})
                continue
            base, other = (a, cur) if _is_fresher(a, cur) else (cur, a)
            data = base.model_dump()
            for k, v in other.model_dump().items():
                if k in ("providers", "provider", "distance_nm"):
                    continue
                if k == "military":
                    data[k] = bool(data.get(k) or v)
                    continue
                cur_v = data.get(k)
                # Only None and empty string count as missing — never overwrite 0, 0.0, or False.
                if (cur_v is None or cur_v == "") and (v is not None and v != ""):
                    data[k] = v
                elif k == "position_source" and cur_v == "other" and v not in (None, "", "other"):
                    data[k] = v
            data["provider"] = base.provider
            data["providers"] = sorted(set(cur.providers) | set(a.providers))
            merged[a.hex] = Aircraft(**data)
    return list(merged.values())


def bbox_center_radius(lamin: float, lomin: float, lamax: float, lomax: float) -> tuple[float, float, float]:
    lat = (lamin + lamax) / 2
    lon = (lomin + lomax) / 2
    radius = max(haversine_nm(lat, lon, la, lo) for la in (lamin, lamax) for lo in (lomin, lomax))
    return lat, lon, radius


def in_bbox(a: Aircraft, lamin: float, lomin: float, lamax: float, lomax: float) -> bool:
    return a.lat is not None and a.lon is not None and lamin <= a.lat <= lamax and lomin <= a.lon <= lomax


class FreeFlight:
    def __init__(self, settings: Settings | None = None, providers: list[Provider] | None = None, opensky: OpenSky | None = None):
        self.settings = settings or Settings.from_env()
        s = self.settings
        if providers is None:
            built: list[Provider] = []
            seen: set[str] = set()
            for n in s.providers:
                if n in seen:
                    continue
                p = _build_provider(n, s)
                if p is not None:
                    built.append(p)
                    seen.add(p.name)
            providers = built
        self.providers: dict[str, Provider] = {p.name: p for p in providers}
        if opensky is None and s.opensky_enabled:
            opensky = OpenSky(s.opensky_client_id, s.opensky_client_secret)
        self.opensky = opensky
        self.cache = TTLCache(s.cache_ttl, max_items=5000)
        self.enricher = Enricher(s.enrich_ttl, s.photos)
        self._inflight: dict[str, asyncio.Task] = {}
        self._world: tuple[float, FlightsResponse] | None = None
        self._world_lock = asyncio.Lock()
        self._client: httpx.AsyncClient | None = None
        self._rr_index = 0
        # Rolling staggered-cache harvester state (created lazily inside a running event loop).
        self._rolling_regions: dict[str, _RollingRegion] = {}
        self._provider_last_hit: dict[str, float] = {}
        self._worker_task: asyncio.Task | None = None
        self._rolling_wakeup: asyncio.Event | None = None
        self._last_global_tick: float = 0.0
        self._rolling_ticks: int = 0
        self._rolling_last_error: str | None = None
        self._closing: bool = False

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=self.settings.timeout,
                follow_redirects=True,
            )
        return self._client

    async def aclose(self) -> None:
        self._closing = True
        for reg in self._rolling_regions.values():
            for ev in tuple(reg.waiters):
                ev.set()
        task = self._worker_task
        self._worker_task = None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        if self._inflight:
            pending = list(self._inflight.values())
            self._inflight.clear()
            for t in pending:
                if not t.done():
                    t.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> FreeFlight:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    # ------------------------------------------------------------- plumbing
    async def _shared(self, key: str, ttl: float, factory: Callable[[], Awaitable[FlightsResponse]]) -> FlightsResponse:
        """Cache + request coalescing: concurrent identical requests share one upstream call."""
        hit, val = self.cache.get(key)
        if hit:
            return val.model_copy(update={"cached": True})
        task = self._inflight.get(key)
        if task is None:

            async def run() -> FlightsResponse:
                try:
                    res = await factory()
                    # Always honor ttl (even for empty skies) so clients cannot bypass rate/quota pacing.
                    self.cache.set(key, res, ttl)
                    return res
                finally:
                    self._inflight.pop(key, None)

            task = asyncio.create_task(run())
            self._inflight[key] = task
        return await asyncio.shield(task)

    async def _ask(self, provider: Provider, kind: str, params: dict[str, Any]) -> tuple[list[Aircraft], ProviderReport]:
        start = time.perf_counter()
        try:
            res = await provider.query(self.client, kind, **params)
            return res, ProviderReport(name=provider.name, ok=True, aircraft=len(res), elapsed_ms=int((time.perf_counter() - start) * 1000))
        except ProviderBusy as exc:
            return [], ProviderReport(name=provider.name, ok=False, skipped=True, error=str(exc))
        except (ProviderBlocked, ProviderError, Unsupported) as exc:
            return [], ProviderReport(
                name=provider.name, ok=False, error=str(exc)[:200], elapsed_ms=int((time.perf_counter() - start) * 1000)
            )
        except Exception as exc:  # noqa: BLE001 - never let one network break a request
            provider._fail(f"{type(exc).__name__}: {exc}"[:200], blocked=False)
            return [], ProviderReport(name=provider.name, ok=False, error=f"{type(exc).__name__}: {exc}"[:200])

    async def _query(self, kind: str, params: dict[str, Any], mode: str | None = None) -> FlightsResponse:
        active_mode = mode or self.settings.query_mode
        if active_mode == "rolling":
            active_mode = "round_robin"
        capable = [p for p in self.providers.values() if kind in p.kinds and getattr(p, "configured", True)]
        if not capable:
            raise NoData(f"no provider supports {kind!r}")

        primaries = [p for p in capable if not getattr(p, "fallback_only", False)]
        fallbacks = [p for p in capable if getattr(p, "fallback_only", False)]

        ready_primary = [p for p in primaries if p.available()]
        ready_fallback = [p for p in fallbacks if p.available()]

        reports: list[ProviderReport] = [
            ProviderReport(name=p.name, ok=False, skipped=True, error="cooling down")
            for p in capable
            if not p.available()
        ]
        lists: list[list[Aircraft]] = []

        if active_mode == "round_robin":
            if ready_primary:
                start = self._rr_index % len(ready_primary)
                ordered = ready_primary[start:] + ready_primary[:start]
                self._rr_index = (start + 1) % len(ready_primary)
            else:
                ordered = []
            for p in ordered:
                res, rep = await self._ask(p, kind, params)
                reports.append(rep)
                if rep.ok:
                    lists.append(res)
                    break
            if not lists:
                for p in ready_fallback:
                    res, rep = await self._ask(p, kind, params)
                    reports.append(rep)
                    if rep.ok:
                        lists.append(res)
                        break
        elif active_mode == "fast":
            for p in ready_primary + ready_fallback:
                res, rep = await self._ask(p, kind, params)
                reports.append(rep)
                if rep.ok:
                    lists.append(res)
                    break
        else:
            if ready_primary:
                for res, rep in await asyncio.gather(*(self._ask(p, kind, params) for p in ready_primary)):
                    reports.append(rep)
                    if rep.ok:
                        lists.append(res)
            if not lists and ready_fallback:
                for p in ready_fallback:
                    res, rep = await self._ask(p, kind, params)
                    reports.append(rep)
                    if rep.ok:
                        lists.append(res)
                        break

        if not any(r.ok for r in reports):
            raise NoData("all providers failed: " + "; ".join(f"{r.name}: {r.error}" for r in reports))
        aircraft = merge_aircraft(lists)
        return FlightsResponse(count=len(aircraft), aircraft=aircraft, providers=reports, timestamp=time.time())

    # ------------------------------------------------------------- rolling cache harvester
    def _ensure_worker(self) -> None:
        if self._closing:
            return
        if self._rolling_wakeup is None:
            self._rolling_wakeup = asyncio.Event()
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._rolling_loop(), name="freeflight-rolling-harvester")

    def _wake_worker(self) -> None:
        if self._closing:
            return
        self._ensure_worker()
        if self._rolling_wakeup is not None:
            self._rolling_wakeup.set()

    def _rolling_primaries(self, kind: str = "point") -> list[Provider]:
        return [
            p
            for p in self.providers.values()
            if kind in p.kinds and getattr(p, "configured", True) and not getattr(p, "fallback_only", False)
        ]

    def _effective_stale_ttl(self, num_regions: int | None = None, num_primaries: int | None = None) -> float:
        if self.settings.rolling_stale_ttl and self.settings.rolling_stale_ttl > 0:
            return max(self.settings.rolling_interval, self.settings.rolling_stale_ttl)
        r = max(1, num_regions if num_regions is not None else len(self._rolling_regions))
        n = max(1, num_primaries if num_primaries is not None else len(self._rolling_primaries("point")))
        # Two full staggered cycles across active regions and primary providers, plus grace for one slow poll.
        return min(180.0, max(45.0, r * n * self.settings.rolling_interval * 2.0 + 10.0))

    def _evict_rolling_regions(self, now: float) -> None:
        idle_ttl = self.settings.rolling_idle_ttl
        idle_keys = [k for k, reg in self._rolling_regions.items() if (now - reg.last_access) > idle_ttl]
        for k in idle_keys:
            self._rolling_regions.pop(k, None)
        max_regions = self.settings.rolling_max_regions
        if len(self._rolling_regions) > max_regions:
            overflow = len(self._rolling_regions) - max_regions
            oldest = sorted(self._rolling_regions.items(), key=lambda item: item[1].last_access)[:overflow]
            for k, _ in oldest:
                self._rolling_regions.pop(k, None)

    def _prune_expired_slices(self, region: _RollingRegion, now: float, stale_ttl: float) -> None:
        expired = [name for name, sl in region.slices.items() if (now - sl.fetched_at) > stale_ttl]
        if expired:
            for name in expired:
                region.slices.pop(name, None)
            region.dirty = True

    def _new_predictor(self) -> KinematicPredictor:
        s = self.settings
        return KinematicPredictor(
            enabled=s.predict_enabled,
            max_predict_s=s.predict_max_s,
            blend_s=s.predict_blend_s,
            turn_decay_s=s.predict_turn_decay_s,
        )

    def _notify_region(self, region: _RollingRegion) -> None:
        region.version += 1
        for ev in tuple(region.waiters):
            ev.set()

    def region_key(self, lat: float, lon: float, radius_nm: float) -> str:
        r = max(1.0, min(float(radius_nm), MAX_RADIUS_NM))
        g_lat, g_lon = round(lat * 4) / 4, round(lon * 4) / 4
        need = r + haversine_nm(lat, lon, g_lat, g_lon)
        g_radius = next((b for b in RADIUS_BUCKETS if b >= need), MAX_RADIUS_NM)
        return f"point:{g_lat}:{g_lon}:{g_radius}:rolling"

    async def wait_region_update(self, key: str, seen_version: int, timeout: float) -> int:
        """Wait until a real fix updates `key`, or `timeout` seconds elapse."""
        if self._closing:
            return seen_version
        region = self._rolling_regions.get(key)
        if region is None:
            await asyncio.sleep(max(0.05, timeout))
            return seen_version
        if region.version != seen_version:
            return region.version
        ev = asyncio.Event()
        region.waiters.add(ev)
        try:
            await asyncio.wait_for(ev.wait(), timeout=max(0.05, timeout))
        except asyncio.TimeoutError:
            pass
        finally:
            region.waiters.discard(ev)
        return region.version

    def _rebuild_merged_cache(self, region: _RollingRegion, now: float) -> None:
        """Recompute merged aircraft snapshot only when slices change or expire (zero hot-path model_dump)."""
        fresh_slices = sorted(region.slices.values(), key=lambda sl: sl.fetched_at)
        aged_lists: list[list[Aircraft]] = []
        merged_hints: dict[str, MotionHint] = {}
        latest_wall = 0.0
        for sl in fresh_slices:
            age = max(0.0, now - sl.fetched_at)
            latest_wall = max(latest_wall, sl.wall_ts)
            if sl.hints:
                merged_hints.update(sl.hints)
            if age > 0:
                aged_lists.append(
                    [
                        a.model_copy(update={"seen_pos_s": round(a.seen_pos_s + age, 1)}) if a.seen_pos_s is not None else a
                        for a in sl.aircraft
                    ]
                )
            else:
                aged_lists.append(sl.aircraft)
        region.merged_aircraft = merge_aircraft(aged_lists)
        region.merged_base_mono = now
        region.merged_wall_ts = latest_wall or time.time()
        region.merged_hints = merged_hints
        region.dirty = False
        if region.predictor is None:
            region.predictor = self._new_predictor()
        region.predictor.ingest(region.merged_aircraft, merged_hints, now)

    def _provider_rolling_ready(self, p: Provider, now: float) -> bool:
        if not p.available():
            return False
        soft_min = float(getattr(p, "rolling_min_interval", 0.0) or 0.0)
        if soft_min > 0:
            last = self._provider_last_hit.get(p.name)
            if last is not None and (now - last) < soft_min:
                return False
        return True

    def _materialize_region(self, region: _RollingRegion, now: float, *, cached: bool) -> FlightsResponse:
        stale_ttl = self._effective_stale_ttl()
        self._prune_expired_slices(region, now, stale_ttl)
        if region.dirty:
            self._rebuild_merged_cache(region, now)
        if region.predictor is not None and self.settings.predict_enabled:
            aircraft = region.predictor.predict(region.merged_aircraft, region.merged_base_mono, now)
        else:
            age = max(0.0, now - region.merged_base_mono)
            if age > 0:
                aircraft = [
                    a.model_copy(update={"seen_pos_s": round(a.seen_pos_s + age, 1)}) if a.seen_pos_s is not None else a
                    for a in region.merged_aircraft
                ]
            else:
                aircraft = region.merged_aircraft
        reports = list(region.last_reports.values())
        return FlightsResponse(
            count=len(aircraft),
            aircraft=aircraft,
            providers=reports,
            cached=cached,
            timestamp=region.merged_wall_ts or time.time(),
        )

    async def _refresh_region_once(self, region: _RollingRegion) -> bool:
        """Query one healthy primary provider (failing over on errors) and update only its slice.

        Returns True if a provider answered successfully (even with 0 aircraft).
        """
        now = time.monotonic()
        self._rolling_ticks += 1
        region.last_tick_at = now
        self._last_global_tick = now

        capable = [p for p in self.providers.values() if "point" in p.kinds and getattr(p, "configured", True)]
        if not capable:
            region.last_error = "no provider supports 'point'"
            self._rolling_last_error = region.last_error
            return False

        primaries = [p for p in capable if not getattr(p, "fallback_only", False)]
        fallbacks = [p for p in capable if getattr(p, "fallback_only", False)]
        priority = {p.name: idx for idx, p in enumerate(primaries)}

        stale_ttl = self._effective_stale_ttl(len(self._rolling_regions) or 1, len(primaries) or 1)
        self._prune_expired_slices(region, now, stale_ttl)

        for p in capable:
            if not p.available():
                region.last_reports[p.name] = ProviderReport(name=p.name, ok=False, skipped=True, error="cooling down")

        ready_primary = [p for p in primaries if self._provider_rolling_ready(p, now)]
        # Pick the least-recently-attempted provider for this region (ties follow configured order).
        ordered = sorted(ready_primary, key=lambda p: (region.last_attempt_at.get(p.name, -1.0), priority[p.name]))
        params = {"lat": region.lat, "lon": region.lon, "radius": region.radius}

        for p in ordered:
            attempt_ts = time.monotonic()
            region.last_attempt_at[p.name] = attempt_ts
            res, rep = await self._ask(p, "point", params)
            if not rep.skipped:
                self._provider_last_hit[p.name] = attempt_ts
            region.last_reports[p.name] = rep
            if rep.ok:
                now_mono = time.monotonic()
                now_wall = time.time()
                hints = getattr(p, "last_motion_hints", None) or {}
                if hasattr(p, "last_motion_hints"):
                    p.last_motion_hints = {}
                region.slices[p.name] = _ProviderSlice(
                    aircraft=res,
                    fetched_at=now_mono,
                    wall_ts=now_wall,
                    report=rep,
                    hints=dict(hints),
                )
                region.dirty = True
                region.primed = True
                region.last_error = None
                self._rolling_last_error = None
                self._rebuild_merged_cache(region, now_mono)
                self._notify_region(region)
                return True

        has_soft_paced_primary = any(p.available() and not self._provider_rolling_ready(p, now) for p in primaries)

        # Protect fallback-only daily quotas (e.g. AvioADSB 90/24h): only call them when this region
        # has no fresh slice left and no primary is merely waiting on its soft pacing interval.
        if not region.slices and not has_soft_paced_primary:
            for p in fallbacks:
                if not p.available():
                    continue
                attempt_ts = time.monotonic()
                region.last_attempt_at[p.name] = attempt_ts
                res, rep = await self._ask(p, "point", params)
                if not rep.skipped:
                    self._provider_last_hit[p.name] = attempt_ts
                region.last_reports[p.name] = rep
                if rep.ok:
                    now_mono = time.monotonic()
                    now_wall = time.time()
                    hints = getattr(p, "last_motion_hints", None) or {}
                    if hasattr(p, "last_motion_hints"):
                        p.last_motion_hints = {}
                    region.slices[p.name] = _ProviderSlice(
                        aircraft=res,
                        fetched_at=now_mono,
                        wall_ts=now_wall,
                        report=rep,
                        hints=dict(hints),
                    )
                    region.dirty = True
                    region.primed = True
                    region.last_error = None
                    self._rolling_last_error = None
                    self._rebuild_merged_cache(region, now_mono)
                    self._notify_region(region)
                    return True

        if not ready_primary and has_soft_paced_primary:
            if region.slices:
                return False
            region.last_error = "rate-limit pacing active; retry shortly"
            self._rolling_last_error = region.last_error
            return False

        errs = "; ".join(f"{name}: {rep.error}" for name, rep in region.last_reports.items() if not rep.ok)
        region.last_error = errs or "no healthy provider available"
        self._rolling_last_error = region.last_error
        return False

    async def _rolling_loop(self) -> None:
        assert self._rolling_wakeup is not None
        while True:
            try:
                now = time.monotonic()
                self._evict_rolling_regions(now)
                if not self._rolling_regions:
                    self._rolling_wakeup.clear()
                    # Re-check after clear to prevent a lost wakeup.
                    if not self._rolling_regions:
                        await self._rolling_wakeup.wait()
                    continue

                wait_s = (self._last_global_tick + self.settings.rolling_interval) - now
                if wait_s > 0:
                    await asyncio.sleep(wait_s)
                    continue

                self._evict_rolling_regions(time.monotonic())
                candidates = [r for r in self._rolling_regions.values() if r.key not in self._inflight]
                if not candidates:
                    await asyncio.sleep(self.settings.rolling_interval)
                    continue
                region = min(
                    candidates,
                    key=lambda r: (r.last_tick_at, r.last_access),
                )
                tick_started = time.monotonic()
                await self._refresh_region_once(region)
                # Anchor next tick to tick_started to eliminate drift, with a 0.2s floor anti-burst guard.
                elapsed = time.monotonic() - tick_started
                await asyncio.sleep(max(0.2, self.settings.rolling_interval - elapsed))
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - keep the background harvester alive
                self._rolling_last_error = f"{type(exc).__name__}: {exc}"[:200]
                await asyncio.sleep(min(self.settings.rolling_interval, 5.0))

    async def _nearby_rolling(self, g_lat: float, g_lon: float, g_radius: int) -> FlightsResponse:
        key = f"point:{g_lat}:{g_lon}:{g_radius}:rolling"
        now = time.monotonic()
        region = self._rolling_regions.get(key)
        if region is None:
            region = _RollingRegion(key=key, lat=g_lat, lon=g_lon, radius=g_radius, last_access=now)
            self._rolling_regions[key] = region
            self._evict_rolling_regions(now)
        else:
            region.last_access = now

        stale_ttl = self._effective_stale_ttl()
        self._prune_expired_slices(region, now, stale_ttl)

        if region.slices:
            self._wake_worker()
            return self._materialize_region(region, now, cached=True)

        # Cold start or total upstream outage past stale_ttl: coalesce one fetch across concurrent callers.
        task = self._inflight.get(key)
        if task is None:
            # Reserve the global tick slot before spawning/waking the harvester so cold start never double-fetches.
            region.last_tick_at = now
            self._last_global_tick = now

            async def warm() -> FlightsResponse:
                try:
                    ok = await self._refresh_region_once(region)
                    after = time.monotonic()
                    if ok or region.slices:
                        return self._materialize_region(region, after, cached=False)
                    raise NoData(f"all providers failed: {region.last_error or 'no data'}")
                finally:
                    self._inflight.pop(key, None)
                    if not self._closing:
                        self._wake_worker()

            task = asyncio.create_task(warm())
            self._inflight[key] = task
        return await asyncio.shield(task)

    def _rolling_status(self) -> dict[str, Any]:
        now = time.monotonic()
        stale_ttl = self._effective_stale_ttl()
        regions_info = []
        active_tracks = 0
        fixes_ingested = 0
        predictions_served = 0
        outliers_rejected = 0
        err_samples: list[float] = []
        last_err: float | None = None
        for reg in self._rolling_regions.values():
            self._prune_expired_slices(reg, now, stale_ttl)
            fresh = [name for name in reg.slices]
            if fresh and reg.dirty:
                self._rebuild_merged_cache(reg, now)
            if reg.predictor is not None:
                ps = reg.predictor.stats()
                active_tracks += ps["active_tracks"]
                fixes_ingested += ps["fixes_ingested"]
                predictions_served += ps["predictions_served"]
                outliers_rejected += ps["outliers_rejected"]
                if ps["mean_error_m"] is not None:
                    err_samples.append(ps["mean_error_m"])
                if ps["last_error_m"] is not None:
                    last_err = ps["last_error_m"]
            regions_info.append(
                {
                    "key": reg.key,
                    "aircraft": len(reg.merged_aircraft) if fresh else 0,
                    "fresh_providers": sorted(fresh),
                    "idle_age_s": round(max(0.0, now - reg.last_access), 1),
                    "last_refresh_age_s": round(max(0.0, now - reg.last_tick_at), 1) if reg.last_tick_at else None,
                    "last_error": reg.last_error,
                }
            )
        return {
            "enabled": self.settings.query_mode == "rolling",
            "poll_interval_seconds": self.settings.rolling_interval,
            "idle_ttl_seconds": self.settings.rolling_idle_ttl,
            "stale_ttl_seconds": self.settings.rolling_stale_ttl,
            "effective_stale_ttl_seconds": round(stale_ttl, 1),
            "active_regions": len(self._rolling_regions),
            "max_regions": self.settings.rolling_max_regions,
            "ticks": self._rolling_ticks,
            "last_tick_age_s": round(max(0.0, now - self._last_global_tick), 1) if self._last_global_tick else None,
            "last_error": self._rolling_last_error,
            "worker_running": bool(self._worker_task and not self._worker_task.done()),
            "predictor": {
                "enabled": self.settings.predict_enabled,
                "max_predict_seconds": self.settings.predict_max_s,
                "blend_seconds": self.settings.predict_blend_s,
                "turn_decay_seconds": self.settings.predict_turn_decay_s,
                "active_tracks": active_tracks,
                "fixes_ingested": fixes_ingested,
                "predictions_served": predictions_served,
                "outliers_rejected": outliers_rejected,
                "mean_error_m": round(sum(err_samples) / len(err_samples), 1) if err_samples else None,
                "last_error_m": last_err,
            },
            "regions": regions_info,
        }

    # ------------------------------------------------------------- public API
    async def nearby(self, lat: float, lon: float, radius_nm: float = 50, mode: str | None = None) -> FlightsResponse:
        active_mode = mode or self.settings.query_mode
        radius_nm = max(1.0, min(float(radius_nm), MAX_RADIUS_NM))
        # Snap to a grid so nearby users share upstream calls; then filter exactly.
        g_lat, g_lon = round(lat * 4) / 4, round(lon * 4) / 4
        need = radius_nm + haversine_nm(lat, lon, g_lat, g_lon)
        g_radius = next((b for b in RADIUS_BUCKETS if b >= need), MAX_RADIUS_NM)
        if active_mode == "rolling":
            res = await self._nearby_rolling(g_lat, g_lon, g_radius)
        else:
            key = f"point:{g_lat}:{g_lon}:{g_radius}:{active_mode}"
            res = await self._shared(
                key,
                self.settings.cache_ttl,
                lambda: self._query("point", {"lat": g_lat, "lon": g_lon, "radius": g_radius}, active_mode),
            )
        out = []
        for a in res.aircraft:
            if a.lat is None or a.lon is None:
                continue
            d = haversine_nm(lat, lon, a.lat, a.lon)
            if d <= radius_nm:
                out.append(a.model_copy(update={"distance_nm": round(d, 2)}))
        out.sort(key=lambda a: a.distance_nm if a.distance_nm is not None else 0.0)
        return res.model_copy(update={"aircraft": out, "count": len(out)})

    async def bbox(self, lamin: float, lomin: float, lamax: float, lomax: float) -> FlightsResponse:
        lamin, lamax = sorted((lamin, lamax))
        lomin, lomax = sorted((lomin, lomax))
        lat, lon, radius = bbox_center_radius(lamin, lomin, lamax, lomax)
        if radius <= MAX_RADIUS_NM and self.providers:
            try:
                res = await self.nearby(lat, lon, radius)
                inside = [a.model_copy(update={"distance_nm": None}) for a in res.aircraft if in_bbox(a, lamin, lomin, lamax, lomax)]
                return res.model_copy(update={"aircraft": inside, "count": len(inside)})
            except NoData:
                pass
        res = await self.world()
        inside = [a for a in res.aircraft if in_bbox(a, lamin, lomin, lamax, lomax)]
        return res.model_copy(update={"aircraft": inside, "count": len(inside)})

    async def world(self) -> FlightsResponse:
        """Every aircraft currently tracked worldwide (OpenSky global snapshot, cached)."""
        if self.opensky is None:
            raise NoData("world snapshot needs OpenSky (FREEFLIGHT_OPENSKY=true)")
        ttl = self.settings.world_refresh
        if self._world and time.time() - self._world[0] < ttl:
            return self._world[1].model_copy(update={"cached": True})
        async with self._world_lock:
            if self._world and time.time() - self._world[0] < ttl:
                return self._world[1].model_copy(update={"cached": True})
            res, rep = await self._ask(self.opensky, "world", {})
            if rep.ok:
                snap = FlightsResponse(count=len(res), aircraft=res, providers=[rep], timestamp=time.time())
                self._world = (time.time(), snap)
                return snap
            if self._world:  # serve the last good snapshot rather than nothing
                stale = self._world[1]
                return stale.model_copy(update={"cached": True, "providers": [*stale.providers, rep]})
            raise NoData(f"OpenSky unavailable: {rep.error}")

    async def lookup(self, kind: str, value: str) -> FlightsResponse:
        value = value.strip()
        norm = value.lower() if kind == "hex" else value.upper()
        key = f"{kind}:{norm}"

        async def fetch() -> FlightsResponse:
            try:
                res = await self._query(kind, {kind: norm})
            except NoData:
                res = FlightsResponse(count=0, aircraft=[], timestamp=time.time())
            if kind == "hex" and not res.count and self.opensky is not None:
                extra, rep = await self._ask(self.opensky, "hex", {"hex": norm})
                res = res.model_copy(update={"aircraft": extra, "count": len(extra), "providers": [*res.providers, rep]})
            return res

        return await self._shared(key, self.settings.cache_ttl, fetch)

    async def military(self) -> FlightsResponse:
        return await self._shared("military", 15, lambda: self._query("military", {}, mode="fast"))

    async def squawk(self, code: str) -> FlightsResponse:
        return await self._shared(f"squawk:{code}", 10, lambda: self._query("squawk", {"squawk": code}, mode="fast"))

    async def emergencies(self) -> FlightsResponse:
        async def fetch() -> FlightsResponse:
            results = [await self.squawk(c) for c in ("7500", "7600", "7700")]
            aircraft = merge_aircraft([r.aircraft for r in results])
            reports = [rep for r in results for rep in r.providers]
            return FlightsResponse(count=len(aircraft), aircraft=aircraft, providers=reports, timestamp=time.time())

        return await self._shared("emergencies", 15, fetch)

    async def track(self, ident: str) -> dict[str, Any]:
        """Everything about one flight: live position (by callsign or hex), route, aircraft details, photo."""
        ident = ident.strip()
        is_hex = len(ident) == 6 and all(c in "0123456789abcdefABCDEF" for c in ident)
        res = await self.lookup("hex" if is_hex else "callsign", ident)
        if not res.count and is_hex:
            res = await self.lookup("callsign", ident)
        ac = res.aircraft[0] if res.aircraft else None
        callsign = (ac.callsign if ac else None) or (None if is_hex else ident.upper())
        hex_ = ac.hex if ac else (ident.lower() if is_hex else None)
        route, info = await asyncio.gather(
            self.enricher.route(self.client, callsign) if callsign else _none(),
            self.enricher.aircraft(self.client, hex_) if hex_ else _none(),
        )
        return {
            "query": ident,
            "live": ac.model_dump() if ac else None,
            "route": route.model_dump() if route else None,
            "aircraft": info.model_dump() if info else None,
            "providers": [r.model_dump() for r in res.providers],
        }

    def status(self) -> dict[str, Any]:
        provs = [p.status() for p in self.providers.values()]
        if self.opensky is not None:
            provs.append(
                {**self.opensky.status(), "authenticated": self.opensky.authenticated, "world_refresh_seconds": self.settings.world_refresh}
            )
        return {
            "version": __version__,
            "query_mode": self.settings.query_mode,
            "providers": provs,
            "rolling": self._rolling_status(),
            "world_snapshot_age_s": round(time.time() - self._world[0]) if self._world else None,
            "world_snapshot_aircraft": self._world[1].count if self._world else None,
        }


async def _none() -> None:
    return None
