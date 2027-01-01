"""Configuration from environment variables (and an optional .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

VALID_QUERY_MODES = {"rolling", "round_robin", "merge", "fast"}


def _load_dotenv(path: str = ".env") -> None:
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def _list(name: str, default: str = "", lower: bool = False) -> list[str]:
    return [x.strip().lower() if lower else x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


def _num(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _mode(name: str, default: str = "rolling") -> str:
    raw = os.getenv(name, default).strip().lower()
    return raw if raw in VALID_QUERY_MODES else default


@dataclass
class Settings:
    providers: list[str] = field(
        default_factory=lambda: ["adsb.fi", "flyitalyadsb", "adsb.lol", "avioadsb", "airplanes.live"]
    )
    query_mode: str = "rolling"
    opensky_enabled: bool = True
    opensky_client_id: str | None = None
    opensky_client_secret: str | None = None
    flyitalyadsb_api_key: str | None = None
    avioadsb_api_key: str | None = None
    airplanes_live_api_key: str | None = None
    # How long live area results are shared between clients (seconds)
    cache_ttl: float = 5.0
    # Rolling staggered-cache harvester settings (used when query_mode == "rolling")
    rolling_interval: float = 5.0
    rolling_stale_ttl: float | None = None
    rolling_idle_ttl: float = 60.0
    rolling_max_regions: int = 64
    # Real-time CTR kinematic prediction & reconciliation settings (used in rolling mode)
    predict_enabled: bool = True
    predict_max_s: float = 20.0
    predict_blend_s: float = 2.0
    predict_turn_decay_s: float = 12.0
    # World snapshot refresh (seconds). Default depends on OpenSky credentials.
    world_ttl: float | None = None
    enrich_ttl: float = 86400.0
    timeout: float = 6.0
    api_keys: list[str] = field(default_factory=list)
    rate_limit: int = 0
    cors_origins: list[str] = field(default_factory=lambda: ["*"])
    photos: bool = True
    logo_url: str = "https://raw.githubusercontent.com/sexym0nk3y/airline-logos/main/logos/{icao}.png"

    @property
    def world_refresh(self) -> float:
        if self.world_ttl:
            return self.world_ttl
        # anonymous: 400 credits/day, 4 per global query -> ~1 snapshot / 15 min
        # with free credentials: 4000 credits/day -> ~1 snapshot / 90 s
        return 90.0 if self.opensky_client_id and self.opensky_client_secret else 900.0

    @classmethod
    def from_env(cls) -> Settings:
        _load_dotenv(os.getenv("FREEFLIGHT_ENV_FILE", ".env"))
        return cls(
            providers=_list("FREEFLIGHT_PROVIDERS", "adsb.fi,flyitalyadsb,adsb.lol,avioadsb,airplanes.live", lower=True),
            query_mode=_mode("FREEFLIGHT_QUERY_MODE", "rolling"),
            opensky_enabled=os.getenv("FREEFLIGHT_OPENSKY", "true").lower() not in ("0", "false", "no"),
            opensky_client_id=os.getenv("FREEFLIGHT_OPENSKY_CLIENT_ID") or None,
            opensky_client_secret=os.getenv("FREEFLIGHT_OPENSKY_CLIENT_SECRET") or None,
            flyitalyadsb_api_key=os.getenv("FLYITALYADSB_API_KEY") or None,
            avioadsb_api_key=os.getenv("AVIOADSB_API_KEY") or None,
            airplanes_live_api_key=os.getenv("AIRPLANES_LIVE_API_KEY") or None,
            cache_ttl=max(0.5, _num("FREEFLIGHT_CACHE_TTL", 5)),
            rolling_interval=max(1.0, _num("FREEFLIGHT_ROLLING_INTERVAL", 5)),
            rolling_stale_ttl=_num("FREEFLIGHT_ROLLING_STALE_TTL", 0) or None,
            rolling_idle_ttl=max(10.0, _num("FREEFLIGHT_ROLLING_IDLE_TTL", 60)),
            rolling_max_regions=max(1, int(_num("FREEFLIGHT_ROLLING_MAX_REGIONS", 64))),
            predict_enabled=os.getenv("FREEFLIGHT_PREDICT", "true").lower() not in ("0", "false", "no"),
            predict_max_s=max(1.0, min(60.0, _num("FREEFLIGHT_PREDICT_MAX_S", 20))),
            predict_blend_s=max(0.0, min(10.0, _num("FREEFLIGHT_PREDICT_BLEND_S", 2.0))),
            predict_turn_decay_s=max(1.0, min(60.0, _num("FREEFLIGHT_PREDICT_TURN_DECAY_S", 12))),
            world_ttl=_num("FREEFLIGHT_WORLD_TTL", 0) or None,
            enrich_ttl=_num("FREEFLIGHT_ENRICH_TTL", 86400),
            timeout=_num("FREEFLIGHT_TIMEOUT", 6),
            api_keys=_list("FREEFLIGHT_API_KEYS"),
            rate_limit=int(_num("FREEFLIGHT_RATE_LIMIT", 0)),
            cors_origins=_list("FREEFLIGHT_CORS_ORIGINS", "*"),
            photos=os.getenv("FREEFLIGHT_PHOTOS", "true").lower() not in ("0", "false", "no"),
            logo_url=os.getenv(
                "FREEFLIGHT_LOGO_URL",
                "https://raw.githubusercontent.com/sexym0nk3y/airline-logos/main/logos/{icao}.png",
            ).strip(),
        )
