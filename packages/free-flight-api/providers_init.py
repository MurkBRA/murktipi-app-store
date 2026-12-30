from .base import Provider, ProviderBlocked, ProviderBusy, ProviderError, Unsupported, haversine_nm
from .opensky import OpenSky, parse_states
from .readsb import AdsbFi, AdsbLol, AirplanesLive, AvioAdsb, FlyItalyAdsb, parse_readsb

READSB_PROVIDERS = {cls.name: cls for cls in (AdsbLol, AirplanesLive, AdsbFi, FlyItalyAdsb, AvioAdsb)}

__all__ = [
    "READSB_PROVIDERS",
    "AdsbFi",
    "AdsbLol",
    "AirplanesLive",
    "AvioAdsb",
    "FlyItalyAdsb",
    "OpenSky",
    "Provider",
    "ProviderBlocked",
    "ProviderBusy",
    "ProviderError",
    "Unsupported",
    "haversine_nm",
    "parse_readsb",
    "parse_states",
]
