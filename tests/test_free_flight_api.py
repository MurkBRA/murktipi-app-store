import asyncio
import importlib.util
import py_compile
import re
import sys
import time
import types
from pathlib import Path
from typing import Any, ClassVar

from PIL import Image
from pydantic import BaseModel, Field


def _load_freeflight_modules(pkg_dir: Path):
    """Load packages/free-flight-api/*.py with minimal stubs for upstream-only modules."""
    saved = {k: v for k, v in sys.modules.items() if k == "freeflight" or k.startswith("freeflight.")}
    try:
        pkg = types.ModuleType("freeflight")
        pkg.__path__ = [str(pkg_dir)]
        pkg.__version__ = "1.0.2"
        sys.modules["freeflight"] = pkg

        models_mod = types.ModuleType("freeflight.models")

        class Aircraft(BaseModel):
            hex: str
            callsign: str | None = None
            registration: str | None = None
            type: str | None = None
            description: str | None = None
            lat: float | None = None
            lon: float | None = None
            altitude_ft: int | None = None
            altitude_m: int | None = None
            geo_altitude_ft: int | None = None
            on_ground: bool = False
            ground_speed_kt: float | None = None
            speed_kmh: float | None = None
            track: float | None = None
            vertical_rate_fpm: int | None = None
            squawk: str | None = None
            emergency: str | None = None
            category: str | None = None
            military: bool = False
            origin_country: str | None = None
            position_source: str | None = None
            seen_pos_s: float | None = None
            distance_nm: float | None = None
            provider: str = ""
            providers: list[str] = Field(default_factory=list)

            def fill_units(self):
                if self.altitude_ft is not None and self.altitude_m is None:
                    self.altitude_m = round(self.altitude_ft / 3.28084)
                if self.ground_speed_kt is not None and self.speed_kmh is None:
                    self.speed_kmh = round(self.ground_speed_kt * 1.852, 1)
                return self

        class ProviderReport(BaseModel):
            name: str
            ok: bool
            aircraft: int = 0
            elapsed_ms: int = 0
            error: str | None = None
            skipped: bool = False

        class FlightsResponse(BaseModel):
            count: int
            aircraft: list[Aircraft]
            providers: list[ProviderReport] = Field(default_factory=list)
            cached: bool = False
            timestamp: float = 0.0

        models_mod.Aircraft = Aircraft
        models_mod.ProviderReport = ProviderReport
        models_mod.FlightsResponse = FlightsResponse
        sys.modules["freeflight.models"] = models_mod

        enrich_mod = types.ModuleType("freeflight.enrich")

        class TTLCache:
            def __init__(self, ttl: float, max_items: int = 20000) -> None:
                self.ttl, self.max_items = ttl, max_items
                self._d: dict[str, tuple[float, Any]] = {}
                self.last_ttl_set: float | None = None

            def get(self, key: str) -> tuple[bool, Any]:
                hit = self._d.get(key)
                if hit and hit[0] > time.monotonic():
                    return True, hit[1]
                return False, None

            def set(self, key: str, value: Any, ttl: float | None = None) -> None:
                eff = self.ttl if ttl is None else ttl
                self.last_ttl_set = eff
                self._d[key] = (time.monotonic() + eff, value)

        class Enricher:
            def __init__(self, ttl: float = 86400, photos: bool = True) -> None:
                self.ttl, self.photos = ttl, photos

            async def route(self, client, callsign):
                return None

            async def aircraft(self, client, hex_):
                return None

        enrich_mod.TTLCache = TTLCache
        enrich_mod.Enricher = Enricher
        sys.modules["freeflight.enrich"] = enrich_mod

        prov_pkg = types.ModuleType("freeflight.providers")
        prov_pkg.__path__ = []
        sys.modules["freeflight.providers"] = prov_pkg

        base_mod = types.ModuleType("freeflight.providers.base")
        base_mod.USER_AGENT = "FreeFlightTest/1.0"
        base_mod.EMERGENCY_SQUAWKS = {"7500": "unlawful", "7600": "nordo", "7700": "general"}

        class ProviderError(Exception):
            pass

        class ProviderBusy(ProviderError):
            pass

        class ProviderBlocked(ProviderError):
            pass

        class Unsupported(ProviderError):
            pass

        class Provider:
            name: ClassVar[str]
            url: ClassVar[str] = ""
            license: ClassVar[str] = ""
            kinds: ClassVar[set[str]] = set()
            min_interval: ClassVar[float] = 1.05

            def __init__(self, max_wait: float = 2.5) -> None:
                self.max_wait = max_wait
                self.cooldown_until = 0.0
                self.failures = 0
                self.requests = 0
                self.successes = 0
                self.last_error: str | None = None

            def available(self) -> bool:
                return time.monotonic() >= self.cooldown_until

            def _fail(self, err: str, blocked: bool) -> None:
                self.failures += 1
                self.requests += 1
                self.last_error = err
                self.cooldown_until = time.monotonic() + (30.0 if blocked else 0.0)

            def status(self) -> dict[str, Any]:
                return {
                    "name": self.name,
                    "available": self.available(),
                    "cooldown_seconds": max(0, round(self.cooldown_until - time.monotonic())),
                    "requests": self.requests,
                    "last_error": self.last_error,
                }

            async def query(self, client, kind: str, **params: Any):
                raise Unsupported(kind)

        def haversine_nm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
            import math

            r = 3440.065
            p1, p2 = math.radians(lat1), math.radians(lat2)
            dp, dl = p2 - p1, math.radians(lon2 - lon1)
            a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
            return 2 * r * math.asin(min(1.0, math.sqrt(a)))

        def clean_callsign(value: Any) -> str | None:
            if not value:
                return None
            return str(value).strip().upper() or None

        base_mod.Provider = Provider
        base_mod.ProviderError = ProviderError
        base_mod.ProviderBusy = ProviderBusy
        base_mod.ProviderBlocked = ProviderBlocked
        base_mod.Unsupported = Unsupported
        base_mod.haversine_nm = haversine_nm
        base_mod.clean_callsign = clean_callsign
        sys.modules["freeflight.providers.base"] = base_mod

        opensky_mod = types.ModuleType("freeflight.providers.opensky")

        class OpenSky(Provider):
            name = "opensky"
            kinds = {"world", "hex"}

            def __init__(self, client_id=None, client_secret=None):
                super().__init__()
                self.authenticated = bool(client_id and client_secret)

        opensky_mod.OpenSky = OpenSky
        opensky_mod.parse_states = lambda data: []
        sys.modules["freeflight.providers.opensky"] = opensky_mod

        def _load_file(mod_name: str, file_name: str, *, is_package: bool = False):
            spec = importlib.util.spec_from_file_location(
                mod_name,
                pkg_dir / file_name,
                submodule_search_locations=[] if is_package else None,
            )
            mod = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = mod
            spec.loader.exec_module(mod)
            return mod

        predictor_mod = _load_file("freeflight.predictor", "predictor.py")
        readsb_mod = _load_file("freeflight.providers.readsb", "providers_readsb.py")
        prov_init_mod = _load_file("freeflight.providers", "providers_init.py", is_package=True)
        config_mod = _load_file("freeflight.config", "config.py")
        core_mod = _load_file("freeflight.core", "core.py")

        return types.SimpleNamespace(
            config=config_mod,
            core=core_mod,
            models=models_mod,
            base=base_mod,
            predictor=predictor_mod,
            readsb=readsb_mod,
            providers_init=prov_init_mod,
        )
    finally:
        for k in list(sys.modules):
            if k == "freeflight" or k.startswith("freeflight."):
                sys.modules.pop(k, None)
        sys.modules.update(saved)


class _StubProvider:
    def __init__(self, base_mod, name: str, responses: list[Any], *, fallback_only: bool = False, rolling_min_interval: float = 0.0):
        self.name = name
        self.kinds = {"point"}
        self.configured = True
        self.fallback_only = fallback_only
        self.rolling_min_interval = rolling_min_interval
        self.cooldown_until = 0.0
        self.calls = 0
        self.last_error = None
        self._responses = list(responses)
        self._base = base_mod

    def available(self) -> bool:
        return time.monotonic() >= self.cooldown_until

    def _fail(self, err: str, blocked: bool) -> None:
        self.last_error = err
        if blocked:
            self.cooldown_until = time.monotonic() + 30.0

    def status(self) -> dict[str, Any]:
        return {"name": self.name, "available": self.available(), "requests": self.calls, "last_error": self.last_error}

    async def query(self, client, kind: str, **params: Any):
        self.calls += 1
        item = self._responses.pop(0) if len(self._responses) > 1 else self._responses[0]
        if callable(item):
            item = item()
            if asyncio.iscoroutine(item):
                item = await item
        if isinstance(item, Exception):
            if isinstance(item, self._base.ProviderBlocked):
                self._fail(str(item), blocked=True)
            else:
                self._fail(str(item), blocked=False)
            raise item
        return item


def test_free_flight_api_config_fields_and_metadata(get_app_config):
    config = get_app_config("free-flight-api")
    assert config["id"] == "free-flight-api"
    assert config["name"] == "FreeFlight API"
    assert config["port"] == 8095
    assert config["available"] is True
    assert config["dynamic_config"] is True
    assert config["exposable"] is True
    assert config["version"] == "1.0.6"
    assert config["version"] != "latest"
    assert re.match(r"^\d+\.\d+\.\d+$", config["version"])
    assert config["tipi_version"] >= 7
    assert set(config["categories"]) == {"utilities", "network", "automation", "ai"}
    assert config["supported_architectures"] == ["amd64", "arm64"]
    assert config["source"] == "https://github.com/Ethos6/free-flight-api"
    assert config["website"] == "https://github.com/Ethos6/free-flight-api"

    fields = {f["env_variable"]: f for f in config.get("form_fields", [])}
    assert set(fields.keys()) == {
        "FREEFLIGHT_QUERY_MODE",
        "FREEFLIGHT_PROVIDERS",
        "FLYITALYADSB_API_KEY",
        "AVIOADSB_API_KEY",
        "AIRPLANES_LIVE_API_KEY",
        "FREEFLIGHT_OPENSKY",
        "FREEFLIGHT_OPENSKY_CLIENT_ID",
        "FREEFLIGHT_OPENSKY_CLIENT_SECRET",
        "FREEFLIGHT_CACHE_TTL",
        "FREEFLIGHT_ROLLING_INTERVAL",
        "FREEFLIGHT_ROLLING_STALE_TTL",
        "FREEFLIGHT_ROLLING_IDLE_TTL",
        "FREEFLIGHT_PREDICT",
        "FREEFLIGHT_PREDICT_MAX_S",
        "FREEFLIGHT_PREDICT_BLEND_S",
        "FREEFLIGHT_PREDICT_TURN_DECAY_S",
        "FREEFLIGHT_WORLD_TTL",
        "FREEFLIGHT_TIMEOUT",
        "FREEFLIGHT_PHOTOS",
        "FREEFLIGHT_LOGO_URL",
        "FREEFLIGHT_API_KEYS",
        "FREEFLIGHT_RATE_LIMIT",
        "FREEFLIGHT_CORS_ORIGINS",
        "CONTAINER_NAME",
    }

    assert fields["FREEFLIGHT_QUERY_MODE"]["default"] == "rolling"
    assert [opt["value"] for opt in fields["FREEFLIGHT_QUERY_MODE"]["options"]] == [
        "rolling",
        "round_robin",
        "merge",
        "fast",
    ]
    assert fields["FREEFLIGHT_PROVIDERS"]["default"] == "adsb.fi,flyitalyadsb,adsb.lol,avioadsb,airplanes.live"
    for key_var in (
        "FLYITALYADSB_API_KEY",
        "AVIOADSB_API_KEY",
        "AIRPLANES_LIVE_API_KEY",
        "FREEFLIGHT_OPENSKY_CLIENT_SECRET",
        "FREEFLIGHT_API_KEYS",
    ):
        assert fields[key_var]["type"] == "password"
        assert fields[key_var]["required"] is False

    assert fields["FREEFLIGHT_OPENSKY"]["default"] == "true"
    assert [opt["value"] for opt in fields["FREEFLIGHT_OPENSKY"]["options"]] == ["true", "false"]
    assert fields["FREEFLIGHT_CACHE_TTL"]["type"] == "number"
    assert fields["FREEFLIGHT_CACHE_TTL"]["default"] == 5
    assert fields["FREEFLIGHT_ROLLING_INTERVAL"]["type"] == "number"
    assert fields["FREEFLIGHT_ROLLING_INTERVAL"]["default"] == 5
    assert fields["FREEFLIGHT_ROLLING_STALE_TTL"]["type"] == "number"
    assert fields["FREEFLIGHT_ROLLING_STALE_TTL"]["required"] is False
    assert fields["FREEFLIGHT_ROLLING_IDLE_TTL"]["type"] == "number"
    assert fields["FREEFLIGHT_ROLLING_IDLE_TTL"]["default"] == 60
    assert fields["FREEFLIGHT_PREDICT"]["default"] == "true"
    assert [opt["value"] for opt in fields["FREEFLIGHT_PREDICT"]["options"]] == ["true", "false"]
    assert fields["FREEFLIGHT_PREDICT_MAX_S"]["type"] == "number"
    assert fields["FREEFLIGHT_PREDICT_MAX_S"]["default"] == 20
    assert fields["FREEFLIGHT_PREDICT_BLEND_S"]["type"] == "number"
    assert fields["FREEFLIGHT_PREDICT_BLEND_S"]["default"] == 2.0
    assert fields["FREEFLIGHT_PREDICT_TURN_DECAY_S"]["type"] == "number"
    assert fields["FREEFLIGHT_PREDICT_TURN_DECAY_S"]["default"] == 12
    assert fields["FREEFLIGHT_TIMEOUT"]["type"] == "number"
    assert fields["FREEFLIGHT_TIMEOUT"]["default"] == 6
    assert fields["FREEFLIGHT_PHOTOS"]["default"] == "true"
    assert [opt["value"] for opt in fields["FREEFLIGHT_PHOTOS"]["options"]] == ["true", "false"]
    assert fields["FREEFLIGHT_RATE_LIMIT"]["type"] == "number"
    assert fields["FREEFLIGHT_RATE_LIMIT"]["default"] == 0
    assert fields["FREEFLIGHT_CORS_ORIGINS"]["default"] == "*"
    assert fields["CONTAINER_NAME"]["default"] == "free-flight-api"
    assert fields["CONTAINER_NAME"]["required"] is False


def test_free_flight_api_compose_extended_container(repo_root, get_app_config, get_app_compose):
    config = get_app_config("free-flight-api")
    compose = get_app_compose("free-flight-api")
    services = compose["services"]

    assert list(services.keys()) == ["free-flight-api"]
    svc = services["free-flight-api"]
    assert svc.get("image") == f"ghcr.io/murkbra/free-flight-api:{config['version']}"
    assert svc.get("container_name") == "${CONTAINER_NAME:-free-flight-api}"
    assert svc.get("restart") == "unless-stopped"
    assert svc.get("security_opt") == ["no-new-privileges:true"]
    assert "privileged" not in svc
    assert "network_mode" not in svc
    assert "depends_on" not in svc

    assert [str(p) for p in svc.get("ports", [])] == ["${APP_PORT}:8000"]
    assert svc.get("x-runtipi") == {"is_main": True, "internal_port": 8000}

    env = [str(e) for e in svc.get("environment", [])]
    assert env == [
        "TZ=${TZ}",
        "PORT=8000",
        "FREEFLIGHT_QUERY_MODE=${FREEFLIGHT_QUERY_MODE:-rolling}",
        "FREEFLIGHT_PROVIDERS=${FREEFLIGHT_PROVIDERS:-adsb.fi,flyitalyadsb,adsb.lol,avioadsb,airplanes.live}",
        "FLYITALYADSB_API_KEY=${FLYITALYADSB_API_KEY:-}",
        "AVIOADSB_API_KEY=${AVIOADSB_API_KEY:-}",
        "AIRPLANES_LIVE_API_KEY=${AIRPLANES_LIVE_API_KEY:-}",
        "FREEFLIGHT_OPENSKY=${FREEFLIGHT_OPENSKY:-true}",
        "FREEFLIGHT_OPENSKY_CLIENT_ID=${FREEFLIGHT_OPENSKY_CLIENT_ID:-}",
        "FREEFLIGHT_OPENSKY_CLIENT_SECRET=${FREEFLIGHT_OPENSKY_CLIENT_SECRET:-}",
        "FREEFLIGHT_CACHE_TTL=${FREEFLIGHT_CACHE_TTL:-5}",
        "FREEFLIGHT_ROLLING_INTERVAL=${FREEFLIGHT_ROLLING_INTERVAL:-5}",
        "FREEFLIGHT_ROLLING_STALE_TTL=${FREEFLIGHT_ROLLING_STALE_TTL:-}",
        "FREEFLIGHT_ROLLING_IDLE_TTL=${FREEFLIGHT_ROLLING_IDLE_TTL:-60}",
        "FREEFLIGHT_PREDICT=${FREEFLIGHT_PREDICT:-true}",
        "FREEFLIGHT_PREDICT_MAX_S=${FREEFLIGHT_PREDICT_MAX_S:-20}",
        "FREEFLIGHT_PREDICT_BLEND_S=${FREEFLIGHT_PREDICT_BLEND_S:-2.0}",
        "FREEFLIGHT_PREDICT_TURN_DECAY_S=${FREEFLIGHT_PREDICT_TURN_DECAY_S:-12}",
        "FREEFLIGHT_WORLD_TTL=${FREEFLIGHT_WORLD_TTL:-}",
        "FREEFLIGHT_TIMEOUT=${FREEFLIGHT_TIMEOUT:-6}",
        "FREEFLIGHT_PHOTOS=${FREEFLIGHT_PHOTOS:-true}",
        "FREEFLIGHT_LOGO_URL=${FREEFLIGHT_LOGO_URL:-https://raw.githubusercontent.com/sexym0nk3y/airline-logos/main/logos/{icao}.png}",
        "FREEFLIGHT_API_KEYS=${FREEFLIGHT_API_KEYS:-}",
        "FREEFLIGHT_RATE_LIMIT=${FREEFLIGHT_RATE_LIMIT:-0}",
        "FREEFLIGHT_CORS_ORIGINS=${FREEFLIGHT_CORS_ORIGINS:-*}",
    ]

    hc = svc.get("healthcheck", {})
    assert "/health" in " ".join(hc.get("test", []))
    assert hc.get("interval") == "30s"
    assert hc.get("timeout") == "5s"
    assert hc.get("retries") == 3
    assert hc.get("start_period") == "10s"

    assert svc.get("networks") == ["tipi_main_network"]
    assert compose.get("networks") == {"tipi_main_network": {"external": True}}

    pkg_dir = repo_root / "packages" / "free-flight-api"
    wf_file = repo_root / ".github" / "workflows" / "docker-free-flight-api.yml"
    assert pkg_dir.exists()
    assert wf_file.exists()
    df_text = (pkg_dir / "Dockerfile").read_text(encoding="utf-8")
    assert "ghcr.io/ethos6/free-flight-api:1.0.0@sha256:" in df_text
    assert "STOPSIGNAL SIGTERM" in df_text
    assert "exec uvicorn" in df_text
    assert "USER app" in df_text

    # Verify all patched Python modules compile cleanly
    for py_name in ("api.py", "config.py", "core.py", "predictor.py", "providers_init.py", "providers_readsb.py"):
        py_compile.compile(str(pkg_dir / py_name), doraise=True)

    api_text = (pkg_dir / "api.py").read_text(encoding="utf-8")
    assert "/v2/stream/{lat}/{lon}/{radius}" in api_text
    assert "/logos/{icao}.png" in api_text
    assert "wait_region_update" in api_text
    assert "X-Accel-Buffering" in api_text

    readsb_text = (pkg_dir / "providers_readsb.py").read_text(encoding="utf-8")
    assert "class FlyItalyAdsb" in readsb_text
    assert "1.852" in readsb_text
    assert '"X-Api-Key"' in readsb_text
    assert "class AvioAdsb" in readsb_text
    assert "anon_daily_cap = 90" in readsb_text
    assert "fallback_only = not self.authenticated" in readsb_text
    assert "fia_" not in readsb_text


def test_free_flight_api_description_documents_usage_and_vars(apps_dir, get_app_config):
    config = get_app_config("free-flight-api")
    desc_text = (apps_dir / "free-flight-api" / "metadata" / "description.md").read_text(encoding="utf-8")

    assert f"ghcr.io/murkbra/free-flight-api:{config['version']}" in desc_text
    assert "/v2/point/{lat}/{lon}/{nm}" in desc_text
    assert "/health" in desc_text
    assert "RadarMASH" in desc_text
    assert "FlyItalyADSB" in desc_text
    assert "AvioADSB" in desc_text
    assert "rolling" in desc_text
    assert "round_robin" in desc_text
    assert "FREEFLIGHT_PREDICT" in desc_text
    for field in config["form_fields"]:
        assert f"`{field['env_variable']}`" in desc_text


def test_free_flight_api_logo_is_square_official_navy_jpg(apps_dir):
    logo_path = apps_dir / "free-flight-api" / "metadata" / "logo.jpg"
    assert logo_path.exists(), "free-flight-api logo.jpg does not exist"
    with Image.open(logo_path) as img:
        assert img.format == "JPEG"
        w, h = img.size
        assert w == h == 512
        r, g, b = img.getpixel((10, 10))
        assert r >= 245 and g >= 245 and b >= 245
        navy_pixels = sum(
            1
            for px in img.getdata()
            if px[0] <= 30 and 15 <= px[1] <= 55 and 35 <= px[2] <= 80
        )
        assert navy_pixels > 50000, f"Expected official FreeFlight navy mark pixels, got {navy_pixels}"


def test_rolling_staggered_accumulation_and_slice_replacement(repo_root):
    ff_mod = _load_freeflight_modules(repo_root / "packages" / "free-flight-api")
    Aircraft = ff_mod.models.Aircraft

    def ac(hex_, lat=-16.62, lon=-49.24, prov="adsb.fi", seen=1.0, **kw):
        return Aircraft(hex=hex_, lat=lat, lon=lon, provider=prov, providers=[prov], seen_pos_s=seen, **kw)

    async def scenario():
        p_fi = _StubProvider(ff_mod.base, "adsb.fi", [[ac("e4a274", prov="adsb.fi", callsign="PSSFJ")], []])
        p_it = _StubProvider(ff_mod.base, "flyitalyadsb", [[], []])
        p_lol = _StubProvider(ff_mod.base, "adsb.lol", [[ac("e4a995", prov="adsb.lol", callsign="PSATT")]])
        settings = ff_mod.config.Settings(query_mode="rolling", rolling_interval=10.0, opensky_enabled=False)

        async with ff_mod.core.FreeFlight(settings=settings, providers=[p_fi, p_it, p_lol], opensky=None) as ff:
            # Cold start fetches only adsb.fi (first in priority order).
            r0 = await ff.nearby(-16.6194, -49.2385, 23)
            assert r0.cached is False
            assert [a.hex for a in r0.aircraft] == ["e4a274"]
            assert (p_fi.calls, p_it.calls, p_lol.calls) == (1, 0, 0)

            # Subsequent client read hits cache immediately with zero extra upstream calls.
            r0_cached = await ff.nearby(-16.6194, -49.2385, 23)
            assert r0_cached.cached is True
            assert [a.hex for a in r0_cached.aircraft] == ["e4a274"]
            assert (p_fi.calls, p_it.calls, p_lol.calls) == (1, 0, 0)

            # Tick 1 hits flyitalyadsb (empty []): must NOT erase adsb.fi's slice!
            region = next(iter(ff._rolling_regions.values()))
            assert await ff._refresh_region_once(region) is True
            assert (p_fi.calls, p_it.calls, p_lol.calls) == (1, 1, 0)
            r1 = await ff.nearby(-16.6194, -49.2385, 23)
            assert [a.hex for a in r1.aircraft] == ["e4a274"]

            # Tick 2 hits adsb.lol: merges union [e4a274, e4a995].
            assert await ff._refresh_region_once(region) is True
            assert (p_fi.calls, p_it.calls, p_lol.calls) == (1, 1, 1)
            r2 = await ff.nearby(-16.6194, -49.2385, 23)
            assert {a.hex for a in r2.aircraft} == {"e4a274", "e4a995"}

            # Tick 3 refreshes adsb.fi with []: e4a274 is removed cleanly while e4a995 stays!
            assert await ff._refresh_region_once(region) is True
            assert (p_fi.calls, p_it.calls, p_lol.calls) == (2, 1, 1)
            r3 = await ff.nearby(-16.6194, -49.2385, 23)
            assert [a.hex for a in r3.aircraft] == ["e4a995"]

    asyncio.run(scenario())


def test_merge_aircraft_fixes_zero_false_other_and_calc_track(repo_root):
    ff_mod = _load_freeflight_modules(repo_root / "packages" / "free-flight-api")
    Aircraft = ff_mod.models.Aircraft

    # calc_track fallback when track and true_heading are absent
    parsed = ff_mod.readsb.parse_readsb(
        {"ac": [{"hex": "e4a7a5", "lat": -16.65, "lon": -49.46, "alt_baro": 4375, "calc_track": 357, "type": "adsb_icao"}]},
        "flyitalyadsb",
    )
    assert len(parsed) == 1
    assert parsed[0].track == 357.0

    # Older slice has stale non-zero/True/adsb values; fresher slice has 0/0.0/False/"other".
    older = Aircraft(
        hex="e4a111",
        lat=-16.60,
        lon=-49.20,
        altitude_ft=1500,
        ground_speed_kt=120.0,
        track=90.0,
        on_ground=True,
        military=True,
        position_source="adsb",
        callsign="TAM1234",
        seen_pos_s=12.0,
        provider="adsb.fi",
        providers=["adsb.fi"],
    )
    fresher = Aircraft(
        hex="e4a111",
        lat=-16.61,
        lon=-49.21,
        altitude_ft=0,
        ground_speed_kt=0.0,
        track=0.0,
        on_ground=False,
        military=False,
        position_source="other",
        seen_pos_s=2.0,
        provider="flyitalyadsb",
        providers=["flyitalyadsb"],
    )
    merged = ff_mod.core.merge_aircraft([[older], [fresher]])
    assert len(merged) == 1
    ac = merged[0]
    assert ac.lat == -16.61
    assert ac.altitude_ft == 0
    assert ac.ground_speed_kt == 0.0
    assert ac.track == 0.0
    assert ac.on_ground is False
    assert ac.military is True
    assert ac.callsign == "TAM1234"
    assert ac.position_source == "adsb"
    assert ac.provider == "flyitalyadsb"
    assert ac.providers == ["adsb.fi", "flyitalyadsb"]

    # All-None seen_pos_s tie-breaks toward the later (newer) slice.
    t_old = Aircraft(hex="e4b222", lat=-16.60, lon=-49.20, seen_pos_s=None, provider="adsb.fi", providers=["adsb.fi"])
    t_new = Aircraft(hex="e4b222", lat=-16.65, lon=-49.25, seen_pos_s=None, provider="adsb.lol", providers=["adsb.lol"])
    assert ff_mod.core.merge_aircraft([[t_old], [t_new]])[0].lat == -16.65


def test_rolling_aging_seen_pos_prefers_newer_slice(repo_root):
    ff_mod = _load_freeflight_modules(repo_root / "packages" / "free-flight-api")
    Aircraft = ff_mod.models.Aircraft

    async def scenario():
        settings = ff_mod.config.Settings(query_mode="rolling", rolling_interval=10.0, opensky_enabled=False)
        async with ff_mod.core.FreeFlight(settings=settings, providers=[], opensky=None) as ff:
            now = time.monotonic()
            reg = ff_mod.core._RollingRegion(key="k", lat=-16.5, lon=-49.25, radius=50, last_access=now)
            rep = ff_mod.models.ProviderReport(name="p", ok=True, aircraft=1)
            # Older slice had raw seen_pos_s=1.0, fetched 20s ago -> effective seen_pos_s = 21.0
            reg.slices["adsb.fi"] = ff_mod.core._ProviderSlice(
                aircraft=[Aircraft(hex="abc123", lat=-16.50, lon=-49.20, seen_pos_s=1.0, provider="adsb.fi", providers=["adsb.fi"])],
                fetched_at=now - 20.0,
                wall_ts=time.time() - 20.0,
                report=rep,
            )
            # Newer slice had raw seen_pos_s=4.0, fetched 1s ago -> effective seen_pos_s = 5.0 (fresher!)
            reg.slices["adsb.lol"] = ff_mod.core._ProviderSlice(
                aircraft=[Aircraft(hex="abc123", lat=-16.55, lon=-49.25, seen_pos_s=4.0, provider="adsb.lol", providers=["adsb.lol"])],
                fetched_at=now - 1.0,
                wall_ts=time.time() - 1.0,
                report=rep,
            )
            res = ff._materialize_region(reg, now, cached=True)
            assert res.count == 1
            assert res.aircraft[0].lat == -16.55
            assert 4.9 <= res.aircraft[0].seen_pos_s <= 5.1

    asyncio.run(scenario())


def test_rolling_failover_fallback_protection_and_soft_floor(repo_root):
    ff_mod = _load_freeflight_modules(repo_root / "packages" / "free-flight-api")
    Aircraft = ff_mod.models.Aircraft

    async def scenario():
        p_fi = _StubProvider(ff_mod.base, "adsb.fi", [ff_mod.base.ProviderBlocked("HTTP 429")])
        p_it = _StubProvider(
            ff_mod.base,
            "flyitalyadsb",
            [[Aircraft(hex="e4a274", lat=-16.62, lon=-49.24, provider="flyitalyadsb", providers=["flyitalyadsb"])]],
            rolling_min_interval=9.0,
        )
        p_fb = _StubProvider(ff_mod.base, "avioadsb", [[]], fallback_only=True)
        settings = ff_mod.config.Settings(query_mode="rolling", rolling_interval=10.0, opensky_enabled=False)

        async with ff_mod.core.FreeFlight(settings=settings, providers=[p_fi, p_it, p_fb], opensky=None) as ff:
            # Cold start: adsb.fi returns 429 -> fails over immediately to flyitalyadsb; fallback untouched.
            r0 = await ff.nearby(-16.6194, -49.2385, 23)
            assert [a.hex for a in r0.aircraft] == ["e4a274"]
            assert p_fi.calls == 1
            assert p_it.calls == 1
            assert p_fb.calls == 0

            # Immediate next tick: adsb.fi is in cooldown, flyitalyadsb is inside soft 9.0s floor ->
            # keeps serving fresh cache without hitting flyitalyadsb or burning fallback quota!
            region = next(iter(ff._rolling_regions.values()))
            assert await ff._refresh_region_once(region) is False
            assert p_it.calls == 1
            assert p_fb.calls == 0
            r1 = await ff.nearby(-16.6194, -49.2385, 23)
            assert [a.hex for a in r1.aircraft] == ["e4a274"]

            # Simulate FlyItalyADSB soft floor elapsed -> refreshes normally.
            ff._provider_last_hit["flyitalyadsb"] = time.monotonic() - 10.0
            assert await ff._refresh_region_once(region) is True
            assert p_it.calls == 2
            assert p_fb.calls == 0

        # Verify FlyItalyAdsb class itself declares the 9.0s rolling soft floor.
        assert ff_mod.readsb.FlyItalyAdsb(api_key="dummy").rolling_min_interval == 9.0

        # Verify fallback IS used when all primaries are down and no fresh slice remains.
        p_dead = _StubProvider(ff_mod.base, "adsb.fi", [ff_mod.base.ProviderBlocked("HTTP 429")])
        p_fb2 = _StubProvider(ff_mod.base, "avioadsb", [[]], fallback_only=True)
        async with ff_mod.core.FreeFlight(settings=settings, providers=[p_dead, p_fb2], opensky=None) as ff2:
            r_fb = await ff2.nearby(-16.6194, -49.2385, 23)
            assert r_fb.count == 0
            assert p_fb2.calls == 1

    asyncio.run(scenario())


def test_rolling_cold_start_coalescing_eviction_and_empty_ttl(repo_root):
    ff_mod = _load_freeflight_modules(repo_root / "packages" / "free-flight-api")
    Aircraft = ff_mod.models.Aircraft

    async def scenario():
        async def slow_ok():
            await asyncio.sleep(0.05)
            return [Aircraft(hex="abc111", lat=-16.62, lon=-49.24, provider="adsb.fi", providers=["adsb.fi"])]

        p_fi = _StubProvider(ff_mod.base, "adsb.fi", [slow_ok])
        settings = ff_mod.config.Settings(
            query_mode="rolling",
            rolling_interval=10.0,
            rolling_idle_ttl=1.0,
            rolling_max_regions=2,
            cache_ttl=10.0,
            opensky_enabled=False,
        )

        async with ff_mod.core.FreeFlight(settings=settings, providers=[p_fi], opensky=None) as ff:
            # 5 concurrent cold-start callers share 1 upstream request.
            results = await asyncio.gather(*(ff.nearby(-16.6194, -49.2385, 23) for _ in range(5)))
            assert p_fi.calls == 1
            assert all(r.count == 1 for r in results)

            # Adding 2 more regions triggers LRU cap (max_regions=2).
            await ff.nearby(-23.55, -46.63, 25)
            await ff.nearby(-15.79, -47.88, 25)
            assert len(ff._rolling_regions) == 2

            # Aging all regions past idle_ttl evicts them cleanly.
            for reg in ff._rolling_regions.values():
                reg.last_access = time.monotonic() - 5.0
            ff._evict_rolling_regions(time.monotonic())
            assert len(ff._rolling_regions) == 0
            st = ff.status()
            assert st["rolling"]["enabled"] is True
            assert st["rolling"]["active_regions"] == 0

            # Legacy _shared() respects full cache_ttl even when count == 0 (no 2s override).
            empty_res = ff_mod.models.FlightsResponse(count=0, aircraft=[], timestamp=time.time())
            await ff._shared("empty-key", 10.0, lambda: asyncio.sleep(0, result=empty_res))
            assert ff.cache.last_ttl_set == 10.0

        # Ensure graceful shutdown never leaves an orphan worker task.
        assert ff._worker_task is None

        # Canceling an in-flight cold start during aclose() must not respawn the harvester.
        async def hang():
            await asyncio.sleep(10)
            return []

        p_hang = _StubProvider(ff_mod.base, "adsb.fi", [hang])
        ff_shut = ff_mod.core.FreeFlight(settings=settings, providers=[p_hang], opensky=None)
        caller = asyncio.create_task(ff_shut.nearby(-16.6194, -49.2385, 23))
        await asyncio.sleep(0.02)
        await ff_shut.aclose()
        await asyncio.gather(caller, return_exceptions=True)
        assert ff_shut._worker_task is None

    asyncio.run(scenario())


def test_predictor_straight_turn_mcp_and_honest_seen_pos(repo_root):
    import math

    ff_mod = _load_freeflight_modules(repo_root / "packages" / "free-flight-api")
    Aircraft = ff_mod.models.Aircraft
    pred_mod = ff_mod.predictor
    MotionHint = pred_mod.MotionHint

    # Parse hints cleanly without breaking Aircraft schema
    parsed_ac, hints = ff_mod.readsb.parse_readsb_with_hints(
        {
            "ac": [
                {
                    "hex": "e49388",
                    "lat": -16.788,
                    "lon": -49.354,
                    "alt_baro": 8875,
                    "baro_rate": -1472,
                    "gs": 292.1,
                    "track": 334.2,
                    "t": "A20N",
                    "category": "A3",
                    "nav_heading": 350.0,
                    "nav_altitude_mcp": 8800,
                    "roll": 20.0,
                    "seen_pos": 1.0,
                },
                {
                    "hex": "bad001",
                    "lat": -16.6,
                    "lon": -49.2,
                    "roll": float("nan"),
                    "track_rate": float("inf"),
                    "nav_altitude_mcp": 999999,
                },
            ]
        },
        "flyitalyadsb",
    )
    assert len(parsed_ac) == 2
    assert "e49388" in hints
    assert hints["e49388"].nav_heading_deg == 350.0
    assert hints["e49388"].nav_alt_ft == 8800.0
    assert hints["e49388"].roll_deg == 20.0
    assert "bad001" not in hints

    # Straight north flight: 360 kt = 185.2 m/s; in 5s = 0.926 km north.
    p = pred_mod.KinematicPredictor(max_predict_s=20.0, blend_s=2.0, turn_decay_s=12.0)
    t0 = 1000.0
    ac_n = Aircraft(hex="aaa001", lat=-16.60, lon=-49.20, altitude_ft=10000, ground_speed_kt=360.0, track=0.0, seen_pos_s=0.0, category="A3")
    p.ingest([ac_n], {}, t0)
    res5 = p.predict([ac_n], t0, t0 + 5.0)[0]
    dist_km = pred_mod.approx_dist_km(-16.60, -49.20, res5.lat, res5.lon)
    assert 0.90 <= dist_km <= 0.95
    assert res5.seen_pos_s == 5.0

    # Horizon cap: at t0 + 40s, position freezes at max_predict_s=20s while seen_pos_s stays honest (40.0).
    res20 = p.predict([ac_n], t0, t0 + 20.0)[0]
    res40 = p.predict([ac_n], t0, t0 + 40.0)[0]
    assert res40.lat == res20.lat and res40.lon == res20.lon
    assert res40.seen_pos_s == 40.0

    # Coordinated turn via roll + nav_altitude_mcp capture (20 deg bank @ 292 kt over 11s with 12s decay ~ +9.8 deg).
    p2 = pred_mod.KinematicPredictor(max_predict_s=20.0, blend_s=2.0, turn_decay_s=12.0)
    ac_app = parsed_ac[0]
    p2.ingest([ac_app], hints, t0)
    res_app = p2.predict([ac_app], t0, t0 + 10.0)[0]
    assert res_app.altitude_ft == 8800  # captured MCP instead of diving below 8800
    assert 342.0 <= res_app.track <= 346.0  # matches coordinated turn physics
    assert res_app.seen_pos_s == 11.0  # honest age (1.0 initial + 10.0 elapsed)

    # nav_heading capture: clamps cleanly at target heading with zero overshoot.
    p2_cap = pred_mod.KinematicPredictor(max_predict_s=20.0, blend_s=2.0, turn_decay_s=12.0)
    p2_cap.ingest([ac_app], {"e49388": MotionHint(roll_deg=25.0, nav_heading_deg=340.0, nav_alt_ft=8800)}, t0)
    assert p2_cap.predict([ac_app], t0, t0 + 15.0)[0].track == 340.0

    # Turning aircraft with no nav_heading rolls out smoothly (decays, never infinite donut).
    p3 = pred_mod.KinematicPredictor(max_predict_s=30.0, turn_decay_s=12.0)
    ac_turn = Aircraft(hex="trn001", lat=-16.60, lon=-49.20, altitude_ft=5000, ground_speed_kt=180.0, track=350.0, seen_pos_s=0.0, category="A3")
    p3.ingest([ac_turn], {"trn001": MotionHint(track_rate_dps=3.0)}, t0)
    r_turn = p3.predict([ac_turn], t0, t0 + 5.0)[0]
    # Wraps cleanly across 360 -> 0..10 deg!
    assert 0.0 <= r_turn.track <= 10.0
    assert not math.isnan(r_turn.lat) and not math.isnan(r_turn.lon)

    # Descent floor: never dives below 0 ft.
    p4 = pred_mod.KinematicPredictor(max_predict_s=20.0)
    ac_low = Aircraft(hex="low001", lat=-16.60, lon=-49.20, altitude_ft=50, ground_speed_kt=130.0, track=90.0, vertical_rate_fpm=-1200, seen_pos_s=0.0, category="A3")
    p4.ingest([ac_low], {}, t0)
    assert p4.predict([ac_low], t0, t0 + 10.0)[0].altitude_ft == 0


def test_predictor_safety_guards_out_of_order_outliers_envelopes_and_wrap(repo_root):
    ff_mod = _load_freeflight_modules(repo_root / "packages" / "free-flight-api")
    Aircraft = ff_mod.models.Aircraft
    pred_mod = ff_mod.predictor

    p = pred_mod.KinematicPredictor(max_predict_s=20.0, blend_s=2.0, max_tracks=3, track_ttl_s=30.0)
    t0 = 2000.0

    # 1. Out-of-order older fix rejected (does not pull aircraft backward).
    ac_new = Aircraft(hex="ooo001", lat=-16.60, lon=-49.20, altitude_ft=10000, ground_speed_kt=240.0, track=0.0, seen_pos_s=1.0, category="A3")
    p.ingest([ac_new], {}, t0)
    ac_old = Aircraft(hex="ooo001", lat=-16.70, lon=-49.20, altitude_ft=9500, ground_speed_kt=240.0, track=0.0, seen_pos_s=10.0, category="A3")
    p.ingest([ac_old], {}, t0 + 1.0)
    assert p._tracks["ooo001"].fix_lat == -16.60

    # 2. Single-sample MLAT spike rejected; 2nd consistent fix accepted!
    spike = Aircraft(hex="ooo001", lat=-16.10, lon=-49.20, altitude_ft=10000, ground_speed_kt=240.0, track=0.0, seen_pos_s=0.0, category="A3")
    p.ingest([spike], {}, t0 + 2.0)
    assert p.outliers_rejected == 1
    assert p._tracks["ooo001"].fix_lat == -16.60
    confirm_shift = Aircraft(hex="ooo001", lat=-16.095, lon=-49.20, altitude_ft=10000, ground_speed_kt=240.0, track=0.0, seen_pos_s=0.0, category="A3")
    p.ingest([confirm_shift], {}, t0 + 4.0)
    assert p._tracks["ooo001"].fix_lat == -16.095

    # 3. Class speed envelope caps C172 (light) <= 260 kt even under huge accel.
    p_env = pred_mod.KinematicPredictor(max_predict_s=20.0)
    c172 = Aircraft(hex="lit001", lat=-16.60, lon=-49.20, altitude_ft=4000, ground_speed_kt=258.0, track=90.0, seen_pos_s=0.0, type="C172", category="A1")
    p_env.ingest([c172], {}, t0)
    p_env._tracks["lit001"].accel_ktps = 20.0
    assert p_env.predict([c172], t0, t0 + 10.0)[0].ground_speed_kt <= 260.0

    # 4. Helicopter hovering at 0 kt stays stationary; ground < 5 kt stays stationary; air->ground resets residual.
    heli = Aircraft(hex="hel001", lat=-16.60, lon=-49.20, altitude_ft=800, ground_speed_kt=0.0, track=45.0, seen_pos_s=0.0, type="H135", category="A7")
    p_env.ingest([heli], {}, t0)
    h_pred = p_env.predict([heli], t0, t0 + 10.0)[0]
    assert h_pred.lat == -16.60 and h_pred.lon == -49.20
    air = Aircraft(hex="grd001", lat=-16.60, lon=-49.20, altitude_ft=100, ground_speed_kt=120.0, track=90.0, vertical_rate_fpm=-700, on_ground=False, seen_pos_s=0.0, category="A3")
    p_env.ingest([air], {}, t0)
    gnd = Aircraft(hex="grd001", lat=-16.60, lon=-49.199, altitude_ft=0, ground_speed_kt=3.0, track=90.0, vertical_rate_fpm=0, on_ground=True, seen_pos_s=0.0, category="A3")
    p_env.ingest([gnd], {}, t0 + 3.0)
    st_g = p_env._tracks["grd001"]
    assert st_g.on_ground is True and st_g.omega_dps == 0.0 and st_g.err_n_km == 0.0

    # 5. Antimeridian wrap (+179.99 east -> negative lon in [-180, 180]).
    am = Aircraft(hex="ant001", lat=0.0, lon=179.99, altitude_ft=35000, ground_speed_kt=500.0, track=90.0, seen_pos_s=0.0, category="A5")
    p_env.ingest([am], {}, t0)
    am_pred = p_env.predict([am], t0, t0 + 15.0)[0]
    assert -180.0 <= am_pred.lon < -179.0

    # 6. Smooth reconciliation: zero jump at confirmation moment, converges within blend_s.
    p_rec = pred_mod.KinematicPredictor(max_predict_s=20.0, blend_s=2.0)
    r1 = Aircraft(hex="rec001", lat=-16.60, lon=-49.20, altitude_ft=10000, ground_speed_kt=300.0, track=0.0, seen_pos_s=0.0, category="A3")
    p_rec.ingest([r1], {}, t0)
    before = p_rec.predict([r1], t0, t0 + 5.0)[0]
    r2 = Aircraft(hex="rec001", lat=-16.59, lon=-49.198, altitude_ft=10000, ground_speed_kt=300.0, track=0.0, seen_pos_s=0.0, category="A3")
    p_rec.ingest([r2], {}, t0 + 5.0)
    right_after = p_rec.predict([r2], t0 + 5.0, t0 + 5.0)[0]
    assert pred_mod.approx_dist_km(before.lat, before.lon, right_after.lat, right_after.lon) < 0.01
    settled = p_rec.predict([r2], t0 + 5.0, t0 + 7.5)[0]
    assert settled.lon > -49.199

    # 7. Memory bound (max_tracks=3) evicts oldest tracks cleanly.
    for i in range(5):
        p.ingest([Aircraft(hex=f"cap00{i}", lat=-16.6, lon=-49.2, seen_pos_s=0.0)], {}, t0 + 10.0 + i)
    assert p.active_tracks <= 3

    # 8. FREEFLIGHT_PREDICT=false disables prediction cleanly while still aging seen_pos_s.
    async def scenario_disabled():
        ac0 = Aircraft(hex="dis001", lat=-16.60, lon=-49.20, ground_speed_kt=360.0, track=0.0, seen_pos_s=1.0, provider="adsb.fi", providers=["adsb.fi"])
        settings = ff_mod.config.Settings(query_mode="rolling", rolling_interval=10.0, predict_enabled=False, opensky_enabled=False)
        async with ff_mod.core.FreeFlight(settings=settings, providers=[], opensky=None) as ff:
            now = time.monotonic()
            reg = ff_mod.core._RollingRegion(key="k", lat=-16.5, lon=-49.25, radius=50, last_access=now)
            reg.slices["adsb.fi"] = ff_mod.core._ProviderSlice(
                aircraft=[ac0],
                fetched_at=now - 5.0,
                wall_ts=time.time() - 5.0,
                report=ff_mod.models.ProviderReport(name="adsb.fi", ok=True, aircraft=1),
            )
            res = ff._materialize_region(reg, now, cached=True)
            assert res.aircraft[0].lat == -16.60
            assert 5.9 <= res.aircraft[0].seen_pos_s <= 6.1
            assert ff.status()["rolling"]["predictor"]["enabled"] is False

    asyncio.run(scenario_disabled())


def test_rolling_region_waiter_wakes_on_real_fix_and_cleans_up(repo_root):
    ff_mod = _load_freeflight_modules(repo_root / "packages" / "free-flight-api")
    Aircraft = ff_mod.models.Aircraft

    async def scenario():
        p_fi = _StubProvider(
            ff_mod.base,
            "adsb.fi",
            [
                [Aircraft(hex="sse001", lat=-16.60, lon=-49.20, seen_pos_s=0.0, provider="adsb.fi", providers=["adsb.fi"])],
                [Aircraft(hex="sse001", lat=-16.61, lon=-49.21, seen_pos_s=0.0, provider="adsb.fi", providers=["adsb.fi"])],
            ],
        )
        settings = ff_mod.config.Settings(query_mode="rolling", rolling_interval=10.0, opensky_enabled=False)
        async with ff_mod.core.FreeFlight(settings=settings, providers=[p_fi], opensky=None) as ff:
            await ff.nearby(-16.6194, -49.2385, 23)
            key = ff.region_key(-16.6194, -49.2385, 23)
            reg = ff._rolling_regions[key]
            seen_v = reg.version
            assert seen_v >= 1

            # Waiter returns promptly when _refresh_region_once pushes a real fix.
            async def trigger():
                await asyncio.sleep(0.03)
                await ff._refresh_region_once(reg)

            t0 = time.monotonic()
            trig = asyncio.create_task(trigger())
            new_v = await ff.wait_region_update(key, seen_v, 5.0)
            elapsed = time.monotonic() - t0
            await trig
            assert new_v == seen_v + 1
            assert elapsed < 1.0
            assert len(reg.waiters) == 0

            # Timeout path cleans up waiter set cleanly.
            same_v = await ff.wait_region_update(key, new_v, 0.06)
            assert same_v == new_v
            assert len(reg.waiters) == 0

            # Already-changed version returns immediately without waiting.
            assert await ff.wait_region_update(key, new_v - 1, 5.0) == new_v

    asyncio.run(scenario())


def test_normalize_logo_png_handles_indexed_trns_and_adam7(repo_root):
    import struct
    import zlib

    src = (repo_root / "packages" / "free-flight-api" / "api.py").read_text(encoding="utf-8")
    ns = {"struct": struct, "zlib": zlib}
    exec(src[src.index("_PNG_SIG = ") : src.index("\ndef apply_filters(")], ns)
    normalize = ns["normalize_logo_png"]

    def chunk(ct, pl):
        return struct.pack(">I", len(pl)) + ct + pl + struct.pack(">I", zlib.crc32(ct + pl) & 0xFFFFFFFF)

    sig = b"\x89PNG\r\n\x1a\n"
    # Indexed 2x2 PNG with tRNS (index 0 transparent white, index 1 opaque red)
    plte = bytes([255, 255, 255, 200, 10, 20])
    trns = bytes([0, 255])
    scan_idx = bytes([0, 0, 1, 0, 1, 0])
    indexed_png = sig + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 3, 0, 0, 0)) + chunk(b"PLTE", plte) + chunk(b"tRNS", trns) + chunk(b"IDAT", zlib.compress(scan_idx)) + chunk(b"IEND", b"")
    out = normalize(indexed_png)
    assert out[:8] == sig
    pos = 8
    ihdr = None
    idat = bytearray()
    while pos < len(out):
        ln, typ = struct.unpack(">I4s", out[pos : pos + 8])
        pl = out[pos + 8 : pos + 8 + ln]
        if typ == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", pl)
        elif typ == b"IDAT":
            idat.extend(pl)
        pos += 12 + ln
    assert ihdr == (2, 2, 8, 6, 0, 0, 0)
    raw = zlib.decompress(bytes(idat))
    assert raw == bytes([0, 255, 255, 255, 0, 200, 10, 20, 255, 0, 200, 10, 20, 255, 255, 255, 255, 0])
    # Already-normalized 8-bit RGBA non-interlaced PNG passes through identically.
    assert normalize(out) == out

    # Adam7 interlaced 2x2 RGBA PNG: pass 1 (0,0), pass 6 (1,0), pass 7 (0,1),(1,1)
    p1 = bytes([0, 10, 20, 30, 255])
    p6 = bytes([0, 40, 50, 60, 128])
    p7 = bytes([0, 70, 80, 90, 200, 100, 110, 120, 0])
    adam7_png = sig + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 6, 0, 0, 1)) + chunk(b"IDAT", zlib.compress(p1 + p6 + p7)) + chunk(b"IEND", b"")
    out2 = normalize(adam7_png)
    pos = 8
    ihdr2 = None
    idat2 = bytearray()
    while pos < len(out2):
        ln, typ = struct.unpack(">I4s", out2[pos : pos + 8])
        pl = out2[pos + 8 : pos + 8 + ln]
        if typ == b"IHDR":
            ihdr2 = struct.unpack(">IIBBBBB", pl)
        elif typ == b"IDAT":
            idat2.extend(pl)
        pos += 12 + ln
    assert ihdr2 == (2, 2, 8, 6, 0, 0, 0)
    raw2 = zlib.decompress(bytes(idat2))
    assert raw2 == bytes([0, 10, 20, 30, 255, 40, 50, 60, 128, 0, 70, 80, 90, 200, 100, 110, 120, 0])
