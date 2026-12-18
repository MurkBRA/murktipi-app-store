"""Environment configuration builder for the SeleniumBase CDP/Playwright server."""

from __future__ import annotations

import os
import shlex
from typing import Any, Mapping, Optional
from urllib.parse import urlsplit


def parse_bool_env(value: Optional[str]) -> Optional[bool]:
    """Parse an optional boolean environment value ('true'/'false')."""
    if value is None:
        return None
    normalized = value.strip().lower()
    if not normalized:
        return None
    if normalized in ("1", "true", "yes", "on"):
        return True
    if normalized in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"Invalid boolean value: {value!r}")


def parse_headless_env(value: Optional[str]) -> bool:
    """Resolve HEADLESS env var ('virtual' -> False, 'true' -> True, 'false' -> False)."""
    raw = (value or "virtual").strip().lower()
    if raw in ("virtual", "false", "0", "no"):
        return False
    if raw in ("true", "1", "yes"):
        return True
    raise ValueError(f"Unsupported HEADLESS mode {value!r}; expected 'virtual', 'true', or 'false'.")


def resolve_uid_gid(env: Mapping[str, str] | None = None) -> Optional[tuple[int, int]]:
    """Return numeric (uid, gid) when PUID or PGID is configured, otherwise None."""
    source = os.environ if env is None else env
    raw_uid = (source.get("PUID") or "").strip()
    raw_gid = (source.get("PGID") or "").strip()
    if not raw_uid and not raw_gid:
        return None
    uid = int(raw_uid) if raw_uid else int(raw_gid)
    gid = int(raw_gid) if raw_gid else uid
    if uid < 0 or gid < 0:
        raise ValueError(f"PUID and PGID must be non-negative integers, got uid={uid}, gid={gid}.")
    return uid, gid


def normalize_proxy_for_seleniumbase(raw_proxy: Optional[str]) -> Optional[str]:
    """Normalize proxy URLs so SeleniumBase cdp_util parses authenticated proxies properly.

    SeleniumBase splits authenticated proxies on '@' and then splits the userinfo
    segment on ':' to extract (user, pass). Passing 'http://user:pass@host:port'
    verbatim would misparse 'http' as the username. Converting that form to
    'user:pass@host:port' preserves credentials and host:port cleanly.
    """
    if raw_proxy is None:
        return None
    cleaned = raw_proxy.strip()
    if not cleaned:
        return None

    if "://" in cleaned and "@" in cleaned:
        parsed = urlsplit(cleaned)
        if parsed.username is not None:
            user = parsed.username
            password = parsed.password or ""
            host_port = parsed.netloc.rsplit("@", 1)[-1]
            scheme = parsed.scheme.lower()
            if scheme in ("http", ""):
                return f"{user}:{password}@{host_port}"
            return f"{user}:{password}@{scheme}://{host_port}"

    return cleaned


def build_browser_args(env: Mapping[str, str] | None = None) -> list[str]:
    """Build Chromium launch arguments from environment configuration."""
    source = os.environ if env is None else env
    args = [
        "--disable-dev-shm-usage",
        "--disable-gpu-sandbox",
    ]

    locale_raw = (source.get("LOCALE") or "").strip()
    if locale_raw:
        primary_locale = locale_raw.split(",")[0].strip()
        if primary_locale:
            args.append(f"--lang={primary_locale}")

    if parse_bool_env(source.get("BLOCK_IMAGES")):
        args.append("--blink-settings=imagesEnabled=false")

    extra_raw = (source.get("BROWSER_ARGS") or "").strip()
    if extra_raw:
        args.extend(arg for arg in shlex.split(extra_raw) if arg)

    return args


def build_seleniumbase_kwargs(
    env: Mapping[str, str] | None = None,
    *,
    user_data_dir: str = "/config/profile",
    downloads_path: str = "/config/downloads",
    browser_executable_path: Optional[str] = None,
) -> dict[str, Any]:
    """Build keyword arguments for seleniumbase.undetected.cdp_driver.cdp_util.start_async.

    Important: never pass host or port here; SeleniumBase treats (host, port) as
    connect_existing=True and skips spawning the Chromium process.
    """
    source = os.environ if env is None else env
    headless = parse_headless_env(source.get("HEADLESS"))

    kwargs: dict[str, Any] = {
        "user_data_dir": user_data_dir,
        "downloads_path": downloads_path,
        "headless": headless,
        # When running inside our managed Xvfb display (headless=False), set headed=True
        # and xvfb=False so cdp_util does not invoke sbvirtualdisplay/pip_install(pyautogui).
        "headed": not headless,
        "xvfb": False,
        "sandbox": False,
        "browser_args": build_browser_args(source),
    }

    exe_override = (source.get("BROWSER_EXECUTABLE_PATH") or "").strip() or browser_executable_path
    if exe_override:
        kwargs["browser_executable_path"] = exe_override

    locale_raw = (source.get("LOCALE") or "").strip()
    if locale_raw:
        kwargs["lang"] = locale_raw

    proxy_val = normalize_proxy_for_seleniumbase(source.get("PROXY_SERVER"))
    if proxy_val:
        kwargs["proxy"] = proxy_val

    user_agent = (source.get("USER_AGENT") or "").strip()
    if user_agent:
        kwargs["agent"] = user_agent

    ad_block = parse_bool_env(source.get("AD_BLOCK"))
    if ad_block is not None:
        kwargs["ad_block"] = ad_block

    disable_csp = parse_bool_env(source.get("DISABLE_CSP"))
    if disable_csp is not None:
        kwargs["disable_csp"] = disable_csp

    return kwargs
