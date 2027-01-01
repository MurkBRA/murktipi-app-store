"""Lightweight, physics-bounded real-time aircraft trajectory predictor (CTR + reconciliation).

Pure Python with __slots__ and zero external dependencies. Smoothly advances aircraft positions
between upstream ADS-B polls while enforcing per-class flight envelopes, coordinated turn limits,
airport approach/MCP targets, outlier rejection, out-of-order protection, and exponential residual
blending so real updates confirm predictions without snapping or rubber-banding.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any

G_MPS2 = 9.80665
KT_TO_MPS = 0.514444
KT_TO_KMH = 1.852
KM_PER_DEG_LAT = 110.574
KM_PER_DEG_LON_EQ = 111.320
MAX_SEEN_POS_CLAMP_S = 120.0
OUTLIER_SPEED_FACTOR = 1.45
OUTLIER_MIN_JUMP_KM = 2.0
SNAP_ERROR_KM = 5.0
SUBSTEP_MAX_S = 0.5


def _finite_float(val: Any, lo: float | None = None, hi: float | None = None) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    if lo is not None and f < lo:
        return None
    if hi is not None and f > hi:
        return None
    return f


def wrap_lon(lon: float) -> float:
    return ((lon + 180.0) % 360.0) - 180.0


def clamp_lat(lat: float) -> float:
    if lat > 89.99:
        return 89.99
    if lat < -89.99:
        return -89.99
    return lat


def wrap_heading(deg: float) -> float:
    return deg % 360.0


def shortest_angle_diff(target: float, current: float) -> float:
    """Signed angular delta target - current in [-180, 180)."""
    return ((target - current + 540.0) % 360.0) - 180.0


def km_per_deg_lon(lat_deg: float) -> float:
    return KM_PER_DEG_LON_EQ * max(0.05, abs(math.cos(math.radians(lat_deg))))


def approx_dist_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    mid_lat = 0.5 * (lat1 + lat2)
    dlon = shortest_angle_diff(lon2, lon1)
    dlat = lat2 - lat1
    dn = dlat * KM_PER_DEG_LAT
    de = dlon * km_per_deg_lon(mid_lat)
    return math.hypot(dn, de)


class MotionHint:
    """Optional ADS-B kinematic hints excluded from the public Aircraft JSON schema."""

    __slots__ = ("track_rate_dps", "roll_deg", "nav_heading_deg", "nav_alt_ft")

    def __init__(
        self,
        track_rate_dps: float | None = None,
        roll_deg: float | None = None,
        nav_heading_deg: float | None = None,
        nav_alt_ft: float | None = None,
    ) -> None:
        self.track_rate_dps = track_rate_dps
        self.roll_deg = roll_deg
        self.nav_heading_deg = nav_heading_deg
        self.nav_alt_ft = nav_alt_ft

    @classmethod
    def from_raw(cls, r: dict[str, Any]) -> MotionHint | None:
        tr = _finite_float(r.get("track_rate"), -25.0, 25.0)
        roll = _finite_float(r.get("roll"), -70.0, 70.0)
        nh = _finite_float(r.get("nav_heading"), -360.0, 720.0)
        if nh is not None:
            nh = wrap_heading(nh)
        na = _finite_float(r.get("nav_altitude_mcp"), -1500.0, 65000.0)
        if tr is None and roll is None and nh is None and na is None:
            return None
        return cls(track_rate_dps=tr, roll_deg=roll, nav_heading_deg=nh, nav_alt_ft=na)


@dataclass(frozen=True, slots=True)
class ClassLimits:
    name: str
    min_speed_kt: float
    max_speed_kt: float
    max_turn_rate_dps: float
    max_bank_deg: float
    max_accel_ktps: float
    max_vrate_fpm: float
    min_turn_speed_kt: float


CLASS_GROUND = ClassLimits("ground", 0.0, 40.0, 6.0, 0.0, 4.0, 0.0, 8.0)
CLASS_HELI = ClassLimits("heli", 0.0, 180.0, 12.0, 30.0, 5.0, 2500.0, 15.0)
CLASS_LIGHT = ClassLimits("light", 40.0, 260.0, 6.0, 30.0, 3.0, 2500.0, 30.0)
CLASS_TURBOPROP_BIZ = ClassLimits("turboprop_biz", 75.0, 460.0, 4.5, 30.0, 3.0, 4000.0, 40.0)
CLASS_NARROW = ClassLimits("narrow", 110.0, 560.0, 3.5, 30.0, 3.5, 4500.0, 50.0)
CLASS_WIDE = ClassLimits("wide", 120.0, 590.0, 3.0, 25.0, 2.5, 4000.0, 50.0)
CLASS_MILITARY = ClassLimits("military", 100.0, 750.0, 8.0, 45.0, 8.0, 10000.0, 50.0)
CLASS_UNKNOWN = ClassLimits("unknown", 60.0, 580.0, 3.5, 30.0, 3.0, 4500.0, 40.0)

_HELI_PREFIXES = (
    "EC", "H160", "H175", "H60", "H64", "H47", "H53", "H135", "H145", "AS3", "AS5", "AS6",
    "R22", "R44", "R66", "B06", "B40", "B41", "B42", "B47", "A109", "A119", "A139", "A169",
    "A189", "A149", "S61", "S76", "S92", "MD52", "MD60", "AW", "EXPL", "LYNX", "PUMA",
)
_WIDE_PREFIXES = (
    "A30", "A310", "A33", "A34", "A35", "A38", "B74", "B76", "B77", "B78",
    "MD11", "DC10", "IL96", "IL76", "A124", "A225", "A400", "C5M", "C130", "C30J",
)
_NARROW_PREFIXES = (
    "A19", "A20", "A21", "A318", "A319", "A32", "A22", "B37", "B38", "B39",
    "B73", "B75", "B71", "B72", "BCS", "E17", "E19", "E29", "E75", "CRJ", "RJ", "MD8", "MD9",
)
_TURBO_BIZ_PREFIXES = (
    "AT4", "AT7", "DH8", "PC12", "PC24", "TBM", "BE", "B350", "SF34", "E110", "E120",
    "L410", "LJ", "C525", "C56", "C68", "C70", "C75", "CL3", "CL6", "E50P", "E55P", "FA", "GL",
)
_LIGHT_PREFIXES = ("C1", "C2", "C3", "C4", "P28", "PA", "SR2", "DA4", "DA6", "RV", "M20", "DR4")


def _matches_any(ac_type: str, prefixes: tuple[str, ...]) -> bool:
    return any(ac_type.startswith(p) for p in prefixes)


def classify_aircraft(category: str | None, ac_type: str | None, *, on_ground: bool, military: bool) -> ClassLimits:
    if on_ground:
        return CLASS_GROUND
    if military:
        return CLASS_MILITARY
    cat = (category or "").upper()
    tp = (ac_type or "").upper()
    if cat == "A7" or (tp and _matches_any(tp, _HELI_PREFIXES)):
        return CLASS_HELI
    if cat in ("A5", "A6") or (tp and _matches_any(tp, _WIDE_PREFIXES)):
        return CLASS_WIDE
    if cat in ("A3", "A4") or (tp and _matches_any(tp, _NARROW_PREFIXES)):
        return CLASS_NARROW
    if cat == "A2" or (tp and _matches_any(tp, _TURBO_BIZ_PREFIXES)):
        return CLASS_TURBOPROP_BIZ
    if cat in ("A1", "B1", "B2", "B3", "B4") or (tp and _matches_any(tp, _LIGHT_PREFIXES)):
        return CLASS_LIGHT
    return CLASS_UNKNOWN


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


class _TrackState:
    __slots__ = (
        "hex",
        "fix_lat",
        "fix_lon",
        "fix_alt_ft",
        "fix_gs_kt",
        "fix_track_deg",
        "fix_vrate_fpm",
        "fix_ts_mono",
        "fix_wall_ts",
        "fix_provider",
        "omega_dps",
        "accel_ktps",
        "nav_heading_deg",
        "nav_alt_ft",
        "roll_deg",
        "track_rate_dps",
        "category",
        "ac_type",
        "on_ground",
        "military",
        "err_n_km",
        "err_e_km",
        "err_alt_ft",
        "err_track_deg",
        "residual_ts_mono",
        "consecutive_fixes",
        "pending_outlier",
        "last_touch_mono",
    )

    def __init__(
        self,
        hex_: str,
        lat: float,
        lon: float,
        alt_ft: float | None,
        gs_kt: float | None,
        track_deg: float | None,
        vrate_fpm: float | None,
        fix_ts_mono: float,
        now_mono: float,
        wall_ts: float,
        provider: str,
        category: str | None,
        ac_type: str | None,
        on_ground: bool,
        military: bool,
        hint: MotionHint | None,
    ) -> None:
        self.hex = hex_
        self.fix_lat = lat
        self.fix_lon = lon
        self.fix_alt_ft = alt_ft
        self.fix_gs_kt = gs_kt
        self.fix_track_deg = wrap_heading(track_deg) if track_deg is not None else None
        self.fix_vrate_fpm = vrate_fpm
        self.fix_ts_mono = fix_ts_mono
        self.fix_wall_ts = wall_ts
        self.fix_provider = provider
        self.omega_dps = 0.0
        self.accel_ktps = 0.0
        self.nav_heading_deg = hint.nav_heading_deg if hint else None
        self.nav_alt_ft = hint.nav_alt_ft if hint else None
        self.roll_deg = hint.roll_deg if hint else None
        self.track_rate_dps = hint.track_rate_dps if hint else None
        self.category = category
        self.ac_type = ac_type
        self.on_ground = on_ground
        self.military = military
        self.err_n_km = 0.0
        self.err_e_km = 0.0
        self.err_alt_ft = 0.0
        self.err_track_deg = 0.0
        self.residual_ts_mono = now_mono
        self.consecutive_fixes = 1
        self.pending_outlier: tuple[float, float, float] | None = None
        self.last_touch_mono = now_mono


class KinematicPredictor:
    """Maintains per-aircraft physical state and serves smooth predicted fixes."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        max_predict_s: float = 20.0,
        blend_s: float = 2.0,
        turn_decay_s: float = 12.0,
        accel_decay_s: float = 4.0,
        track_ttl_s: float = 90.0,
        max_tracks: int = 512,
    ) -> None:
        self.enabled = enabled
        self.max_predict_s = max(1.0, float(max_predict_s))
        self.blend_s = max(0.0, float(blend_s))
        self.turn_decay_s = max(1.0, float(turn_decay_s))
        self.accel_decay_s = max(0.5, float(accel_decay_s))
        self.track_ttl_s = max(15.0, float(track_ttl_s))
        self.max_tracks = max(1, int(max_tracks))
        self._tracks: dict[str, _TrackState] = {}
        self.outliers_rejected = 0
        self.predictions_served = 0
        self.fixes_ingested = 0
        self._error_ema_m: float | None = None
        self._last_error_m: float | None = None

    @property
    def active_tracks(self) -> int:
        return len(self._tracks)

    def _limits(self, st: _TrackState) -> ClassLimits:
        return classify_aircraft(st.category, st.ac_type, on_ground=st.on_ground, military=st.military)

    def _propagate_raw(self, st: _TrackState, target_mono: float) -> tuple[float, float, float | None, float | None, float | None]:
        """Integrate CTR kinematics forward from st.fix_* to target_mono (no residual)."""
        lat = st.fix_lat
        lon = st.fix_lon
        alt = st.fix_alt_ft
        gs = st.fix_gs_kt
        trk = st.fix_track_deg

        dt_total = target_mono - st.fix_ts_mono
        if dt_total <= 0.0 or gs is None or trk is None:
            return lat, lon, alt, gs, trk
        if dt_total > self.max_predict_s:
            dt_total = self.max_predict_s

        limits = self._limits(st)
        if st.on_ground and gs < 5.0:
            return lat, lon, alt, gs, trk

        # Allow slow airborne aircraft (gliders/flare) below min_speed without forcing acceleration.
        speed_lo = min(gs, limits.min_speed_kt) if not st.on_ground else 0.0
        speed_hi = limits.max_speed_kt
        speed = _clamp(gs, speed_lo, speed_hi)
        vrate = _clamp(float(st.fix_vrate_fpm or 0.0), -limits.max_vrate_fpm, limits.max_vrate_fpm) if not st.on_ground else 0.0
        heading = trk
        omega0 = _clamp(st.omega_dps, -limits.max_turn_rate_dps, limits.max_turn_rate_dps)
        if abs(omega0) < 0.35 or speed < limits.min_turn_speed_kt:
            omega0 = 0.0
        accel0 = _clamp(st.accel_ktps, -limits.max_accel_ktps, limits.max_accel_ktps)
        nav_hdg = st.nav_heading_deg
        nav_alt = st.nav_alt_ft
        stopped_turn = omega0 == 0.0

        elapsed = 0.0
        while elapsed < dt_total:
            step = dt_total - elapsed
            if step > SUBSTEP_MAX_S:
                step = SUBSTEP_MAX_S
            mid = elapsed + 0.5 * step

            # Speed with decaying acceleration and envelope clamping.
            accel_eff = accel0 * math.exp(-mid / self.accel_decay_s) if accel0 != 0.0 else 0.0
            speed_mid = _clamp(speed + accel_eff * 0.5 * step, speed_lo, speed_hi)

            # Heading with decaying turn rate and autopilot nav_heading capture.
            if not stopped_turn:
                omega_eff = omega0 * math.exp(-mid / self.turn_decay_s)
                if abs(omega_eff) < 0.15:
                    stopped_turn = True
                    hdg_mid = heading
                else:
                    d_hdg = omega_eff * step
                    if nav_hdg is not None:
                        err = shortest_angle_diff(nav_hdg, heading)
                        if abs(err) <= 0.5:
                            heading = nav_hdg
                            hdg_mid = heading
                            stopped_turn = True
                        elif err * omega_eff > 0.0 and abs(d_hdg) >= abs(err):
                            hdg_mid = wrap_heading(heading + 0.5 * err)
                            heading = nav_hdg
                            stopped_turn = True
                        else:
                            hdg_mid = wrap_heading(heading + 0.5 * d_hdg)
                            heading = wrap_heading(heading + d_hdg)
                    else:
                        hdg_mid = wrap_heading(heading + 0.5 * d_hdg)
                        heading = wrap_heading(heading + d_hdg)
            else:
                hdg_mid = heading

            # Horizontal displacement along midpoint heading.
            dist_km = speed_mid * KT_TO_KMH * (step / 3600.0)
            rad = math.radians(hdg_mid)
            dn = math.cos(rad) * dist_km
            de = math.sin(rad) * dist_km
            next_lat = clamp_lat(lat + dn / KM_PER_DEG_LAT)
            lon_scale = km_per_deg_lon(0.5 * (lat + next_lat))
            lon = wrap_lon(lon + de / lon_scale)
            lat = next_lat

            speed = _clamp(speed + accel_eff * step, speed_lo, speed_hi)

            # Vertical displacement with MCP target capture and ground floor.
            if alt is not None and not st.on_ground and vrate != 0.0:
                next_alt = alt + vrate * (step / 60.0)
                if nav_alt is not None:
                    if vrate > 0.0 and alt < nav_alt <= next_alt:
                        next_alt = nav_alt
                        vrate = 0.0
                    elif vrate < 0.0 and alt > nav_alt >= next_alt:
                        next_alt = nav_alt
                        vrate = 0.0
                if next_alt < 0.0:
                    next_alt = 0.0
                    vrate = 0.0
                alt = next_alt

            elapsed += step

        return lat, lon, alt, speed, heading

    def _residual_factor(self, st: _TrackState, now_mono: float) -> float:
        if self.blend_s <= 0.0:
            return 0.0
        dt = now_mono - st.residual_ts_mono
        if dt <= 0.0:
            return 1.0
        if dt >= self.blend_s:
            return 0.0
        tau = self.blend_s / 3.0
        f = math.exp(-dt / tau)
        return 0.0 if f < 0.01 else f

    def _project_displayed(self, st: _TrackState, now_mono: float) -> tuple[float, float, float | None, float | None, float | None]:
        lat, lon, alt, gs, trk = self._propagate_raw(st, now_mono)
        rf = self._residual_factor(st, now_mono)
        if rf > 0.0:
            if st.err_n_km != 0.0 or st.err_e_km != 0.0:
                next_lat = clamp_lat(lat + (st.err_n_km * rf) / KM_PER_DEG_LAT)
                lon = wrap_lon(lon + (st.err_e_km * rf) / km_per_deg_lon(0.5 * (lat + next_lat)))
                lat = next_lat
            if alt is not None and st.err_alt_ft != 0.0:
                alt = max(0.0, alt + st.err_alt_ft * rf)
            if trk is not None and st.err_track_deg != 0.0:
                trk = wrap_heading(trk + st.err_track_deg * rf)
        return lat, lon, alt, gs, trk

    def _estimate_omega(
        self,
        st: _TrackState,
        new_trk: float | None,
        new_gs: float | None,
        dt_obs: float,
        hint: MotionHint | None,
        limits: ClassLimits,
    ) -> float:
        if st.on_ground and (new_gs is None or new_gs < limits.min_turn_speed_kt):
            return 0.0
        if new_gs is not None and new_gs < limits.min_turn_speed_kt:
            return 0.0

        # Priority 1: Direct ADS-B track_rate.
        if hint and hint.track_rate_dps is not None:
            tr = _clamp(hint.track_rate_dps, -limits.max_turn_rate_dps, limits.max_turn_rate_dps)
            return 0.0 if abs(tr) < 0.35 else tr

        # Priority 2: Coordinated turn formula from ADS-B bank angle (roll).
        if not st.on_ground and hint and hint.roll_deg is not None and new_gs is not None and new_gs >= 40.0:
            bank = _clamp(hint.roll_deg, -limits.max_bank_deg, limits.max_bank_deg)
            speed_mps = new_gs * KT_TO_MPS
            omega_raw = math.degrees((G_MPS2 * math.tan(math.radians(bank))) / speed_mps)
            omega_raw = _clamp(omega_raw, -limits.max_turn_rate_dps, limits.max_turn_rate_dps)
            return 0.0 if abs(omega_raw) < 0.35 else omega_raw

        # Priority 3: Finite difference from consecutive real fixes (deadband against jitter).
        if new_trk is not None and st.fix_track_deg is not None and 1.5 <= dt_obs <= 25.0:
            d_trk = shortest_angle_diff(new_trk, st.fix_track_deg)
            if abs(d_trk) < 1.5:
                return st.omega_dps * 0.4 if abs(st.omega_dps * 0.4) >= 0.35 else 0.0
            omega_est = _clamp(d_trk / dt_obs, -limits.max_turn_rate_dps, limits.max_turn_rate_dps)
            blended = 0.55 * omega_est + 0.45 * st.omega_dps
            return 0.0 if abs(blended) < 0.35 else blended

        # Preserve gently decayed previous rate if interval was too short.
        decayed = st.omega_dps * 0.7
        return 0.0 if abs(decayed) < 0.35 else decayed

    def _evict(self, now_mono: float) -> None:
        cutoff = now_mono - self.track_ttl_s
        stale = [hx for hx, st in self._tracks.items() if st.last_touch_mono < cutoff]
        for hx in stale:
            self._tracks.pop(hx, None)
        if len(self._tracks) > self.max_tracks:
            overflow = len(self._tracks) - self.max_tracks
            oldest = sorted(self._tracks.items(), key=lambda kv: kv[1].last_touch_mono)[:overflow]
            for hx, _ in oldest:
                self._tracks.pop(hx, None)

    def ingest(self, aircraft: list[Any], hints: dict[str, MotionHint] | None, now_mono: float) -> None:
        """Update track anchors from a newly merged real snapshot (never from predicted values)."""
        if not self.enabled:
            return
        wall_now = time.time()
        for a in aircraft:
            lat = _finite_float(a.lat, -90.0, 90.0)
            lon = _finite_float(a.lon, -180.0, 180.0)
            if lat is None or lon is None:
                continue
            seen_raw = _finite_float(a.seen_pos_s, 0.0, None)
            seen_clamped = _clamp(seen_raw, 0.0, MAX_SEEN_POS_CLAMP_S) if seen_raw is not None else 0.0
            fix_ts_mono = min(now_mono, now_mono - seen_clamped)
            alt_ft = _finite_float(a.altitude_ft, -1500.0, 65000.0)
            gs_kt = _finite_float(a.ground_speed_kt, 0.0, 1500.0)
            trk_deg = _finite_float(a.track, -360.0, 720.0)
            if trk_deg is not None:
                trk_deg = wrap_heading(trk_deg)
            vrate = _finite_float(a.vertical_rate_fpm, -20000.0, 20000.0)
            hint = hints.get(a.hex) if hints else None

            st = self._tracks.get(a.hex)
            if st is None:
                st = _TrackState(
                    hex_=a.hex,
                    lat=lat,
                    lon=lon,
                    alt_ft=alt_ft,
                    gs_kt=gs_kt,
                    track_deg=trk_deg,
                    vrate_fpm=vrate,
                    fix_ts_mono=fix_ts_mono,
                    now_mono=now_mono,
                    wall_ts=wall_now - seen_clamped,
                    provider=a.provider,
                    category=a.category,
                    ac_type=a.type,
                    on_ground=bool(a.on_ground),
                    military=bool(a.military),
                    hint=hint,
                )
                if hint is not None and (hint.track_rate_dps is not None or hint.roll_deg is not None):
                    st.omega_dps = self._estimate_omega(st, trk_deg, gs_kt, 0.0, hint, self._limits(st))
                self._tracks[a.hex] = st
                self.fixes_ingested += 1
                continue

            st.last_touch_mono = now_mono
            if a.category:
                st.category = a.category
            if a.type:
                st.ac_type = a.type
            if a.military:
                st.military = True

            # Guard 1: reject out-of-order / duplicate older fixes from slower providers.
            dt_obs = fix_ts_mono - st.fix_ts_mono
            if dt_obs <= 0.05:
                continue

            # Save currently displayed position BEFORE updating anchor so reconciliation is continuous.
            disp_lat, disp_lon, disp_alt, _disp_gs, disp_trk = self._project_displayed(st, now_mono)

            # Guard 2: reject single-sample MLAT/position spikes unless a 2nd fix agrees.
            on_ground_changed = bool(a.on_ground) != st.on_ground
            limits = classify_aircraft(st.category, st.ac_type, on_ground=bool(a.on_ground), military=st.military)
            jump_km = approx_dist_km(st.fix_lat, st.fix_lon, lat, lon)
            if not on_ground_changed and 0.0 < dt_obs < 60.0 and jump_km > OUTLIER_MIN_JUMP_KM:
                implied_kt = (jump_km / (dt_obs / 3600.0)) / KT_TO_KMH
                if implied_kt > limits.max_speed_kt * OUTLIER_SPEED_FACTOR:
                    pend = st.pending_outlier
                    if pend is not None:
                        p_ts, p_lat, p_lon = pend
                        p_dt = fix_ts_mono - p_ts
                        p_km = approx_dist_km(p_lat, p_lon, lat, lon)
                        p_kt = ((p_km / (p_dt / 3600.0)) / KT_TO_KMH) if p_dt > 0.05 else 0.0
                        if p_dt > 0.0 and p_kt <= limits.max_speed_kt * OUTLIER_SPEED_FACTOR:
                            # Second consecutive consistent fix -> accept recovery snap.
                            st.pending_outlier = None
                        else:
                            st.pending_outlier = (fix_ts_mono, lat, lon)
                            self.outliers_rejected += 1
                            continue
                    else:
                        st.pending_outlier = (fix_ts_mono, lat, lon)
                        self.outliers_rejected += 1
                        continue
            st.pending_outlier = None

            # Record EMA of prediction error before applying the new fix (only real short-horizon comparisons).
            pred_lat, pred_lon, _pred_alt, _pred_gs, _pred_trk = self._propagate_raw(st, fix_ts_mono)
            if st.consecutive_fixes >= 2 and 0.5 <= dt_obs <= self.max_predict_s:
                err_m = approx_dist_km(pred_lat, pred_lon, lat, lon) * 1000.0
                self._last_error_m = round(err_m, 1)
                self._error_ema_m = err_m if self._error_ema_m is None else (0.25 * err_m + 0.75 * self._error_ema_m)

            # Update dynamics before overwriting anchor fields.
            if on_ground_changed:
                st.on_ground = bool(a.on_ground)
                limits = self._limits(st)
                st.omega_dps = 0.0
                st.accel_ktps = 0.0
                new_vrate = 0.0 if st.on_ground else (vrate or 0.0)
            else:
                # Duplicate coordinates across different timestamps: preserve heading/speed without bogus spike.
                new_omega = self._estimate_omega(st, trk_deg, gs_kt, dt_obs, hint, limits)
                if gs_kt is not None and st.fix_gs_kt is not None and 1.0 <= dt_obs <= 25.0:
                    acc_est = _clamp((gs_kt - st.fix_gs_kt) / dt_obs, -limits.max_accel_ktps, limits.max_accel_ktps)
                    if abs(acc_est) < 0.15:
                        acc_est = 0.0
                    st.accel_ktps = 0.4 * acc_est + 0.6 * st.accel_ktps
                else:
                    st.accel_ktps *= 0.5
                st.omega_dps = new_omega
                new_vrate = (
                    0.5 * vrate + 0.5 * st.fix_vrate_fpm
                    if (vrate is not None and st.fix_vrate_fpm is not None)
                    else (vrate if vrate is not None else st.fix_vrate_fpm)
                )

            st.fix_lat = lat
            st.fix_lon = lon
            if alt_ft is not None:
                st.fix_alt_ft = alt_ft
            if gs_kt is not None:
                st.fix_gs_kt = gs_kt
            if trk_deg is not None:
                st.fix_track_deg = trk_deg
            st.fix_vrate_fpm = new_vrate
            st.fix_ts_mono = fix_ts_mono
            st.fix_wall_ts = wall_now - seen_clamped
            st.fix_provider = a.provider
            if hint is not None:
                st.nav_heading_deg = hint.nav_heading_deg
                st.nav_alt_ft = hint.nav_alt_ft
                st.roll_deg = hint.roll_deg
                st.track_rate_dps = hint.track_rate_dps
            else:
                st.roll_deg = None
                st.track_rate_dps = None
            st.consecutive_fixes += 1
            self.fixes_ingested += 1

            # Compute smooth residual between previous displayed state and new fix projected to now.
            new_lat, new_lon, new_alt, _new_gs, new_trk = self._propagate_raw(st, now_mono)
            err_n_km = (disp_lat - new_lat) * KM_PER_DEG_LAT
            err_e_km = shortest_angle_diff(disp_lon, new_lon) * km_per_deg_lon(new_lat)
            err_km = math.hypot(err_n_km, err_e_km)
            if on_ground_changed or dt_obs > 30.0 or err_km > SNAP_ERROR_KM or self.blend_s <= 0.0:
                st.err_n_km = 0.0
                st.err_e_km = 0.0
                st.err_alt_ft = 0.0
                st.err_track_deg = 0.0
            else:
                st.err_n_km = err_n_km
                st.err_e_km = err_e_km
                st.err_alt_ft = (disp_alt - new_alt) if (disp_alt is not None and new_alt is not None) else 0.0
                st.err_track_deg = shortest_angle_diff(disp_trk, new_trk) if (disp_trk is not None and new_trk is not None) else 0.0
            st.residual_ts_mono = now_mono

        self._evict(now_mono)

    def predict(self, aircraft: list[Any], merged_base_mono: float, now_mono: float) -> list[Any]:
        """Return aircraft list advanced smoothly to now_mono with honest seen_pos_s."""
        out: list[Any] = []
        for a in aircraft:
            st = self._tracks.get(a.hex) if self.enabled else None
            if st is None or a.lat is None or a.lon is None:
                age = max(0.0, now_mono - merged_base_mono)
                if age > 0.0 and a.seen_pos_s is not None:
                    out.append(a.model_copy(update={"seen_pos_s": round(a.seen_pos_s + age, 1)}))
                else:
                    out.append(a)
                continue

            lat, lon, alt, gs, trk = self._project_displayed(st, now_mono)
            true_age_s = max(0.0, now_mono - st.fix_ts_mono)
            upd: dict[str, Any] = {
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "seen_pos_s": round(true_age_s, 1),
            }
            if alt is not None:
                alt_i = int(round(alt))
                upd["altitude_ft"] = alt_i
                upd["altitude_m"] = round(alt_i / 3.28084)
            if gs is not None:
                gs_r = round(gs, 1)
                upd["ground_speed_kt"] = gs_r
                upd["speed_kmh"] = round(gs_r * KT_TO_KMH, 1)
            if trk is not None:
                upd["track"] = round(trk, 1)
            out.append(a.model_copy(update=upd))
            self.predictions_served += 1
        return out

    def stats(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "max_predict_seconds": self.max_predict_s,
            "blend_seconds": self.blend_s,
            "turn_decay_seconds": self.turn_decay_s,
            "active_tracks": len(self._tracks),
            "fixes_ingested": self.fixes_ingested,
            "predictions_served": self.predictions_served,
            "outliers_rejected": self.outliers_rejected,
            "mean_error_m": round(self._error_ema_m, 1) if self._error_ema_m is not None else None,
            "last_error_m": self._last_error_m,
        }
