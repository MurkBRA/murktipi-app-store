# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Builder (Python 3.12 + pip + binutils/strip)
# =============================================================================
FROM python:3.15-slim-trixie@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN rm -f /etc/apt/apt.conf.d/docker-clean \
    && echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        binutils

COPY requirements.txt /build/requirements.txt

RUN --mount=type=cache,target=/root/.cache/pip \
    python3.12 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-compile -r /build/requirements.txt

# Prune non-runtime artifacts, foreign-OS selenium-manager binaries, and strip ELF debug symbols
RUN set -eux; \
    SITE="/opt/venv/lib/python3.12/site-packages"; \
    ARCH="$(uname -m)"; \
    rm -rf \
        "$SITE"/pip* \
        /opt/venv/bin/pip* \
        "$SITE"/selenium/webdriver/common/macos \
        "$SITE"/selenium/webdriver/common/windows \
        /usr/local/lib/python3.12/site-packages/pip* \
        /usr/local/lib/python3.12/ensurepip \
        /usr/local/lib/python3.12/idlelib \
        /usr/local/lib/python3.12/pydoc_data \
        /usr/local/lib/python3.12/tkinter \
        /usr/local/lib/python3.12/lib2to3 \
        /usr/local/lib/python3.12/turtledemo \
        /usr/local/lib/python3.12/turtle.py \
        /usr/local/lib/python3.12/config-3.12-* \
        /usr/local/lib/python3.12/lib-dynload/_test*.so \
        /usr/local/lib/python3.12/lib-dynload/readline.*.so \
        /usr/local/lib/python3.12/lib-dynload/_dbm.*.so \
        /usr/local/lib/python3.12/lib-dynload/_gdbm.*.so; \
    if [ "$ARCH" = "x86_64" ]; then \
        rm -rf "$SITE"/selenium/webdriver/common/linux-arm64; \
    elif [ "$ARCH" = "aarch64" ]; then \
        rm -rf "$SITE"/selenium/webdriver/common/linux-x86_64; \
    fi; \
    find "$SITE" -type d \( -name tests -o -name test -o -name __pycache__ \) -prune -exec rm -rf {} +; \
    find "$SITE" -type f \( -name '*.pyi' -o -name '*.pyc' -o -name '*.pyo' \) -delete; \
    find /usr/local/lib/python3.12 -type d -name __pycache__ -prune -exec rm -rf {} +; \
    find /usr/local/lib/python3.12 -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete; \
    find "$SITE" -type f \( -name '*.so' -o -name '*.so.*' \) -exec sh -c 'for f in "$@"; do strip --strip-unneeded "$f" 2>/dev/null || true; done' _ {} +; \
    chmod -R a+rX /opt/venv /usr/local/lib/python3.12

# =============================================================================
# Stage 2: Minimal Debian Trixie Runtime (Chromium + Xvfb + Python 3.12)
# =============================================================================
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    LD_LIBRARY_PATH="/usr/local/lib" \
    HOME=/config \
    XDG_CACHE_HOME=/config/.cache \
    PORT=9225 \
    USER_DATA_DIR=/config/profile \
    DOWNLOADS_DIR=/config/downloads \
    HEADLESS=virtual

WORKDIR /app

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        chromium \
        dbus-x11 \
        fonts-liberation \
        xvfb \
    && groupadd --gid 65532 seleniumbase \
    && useradd --uid 65532 --gid 65532 --home-dir /config --no-create-home --shell /usr/sbin/nologin seleniumbase \
    && mkdir -p /app /config/profile /config/downloads /config/.cache \
    && chown -R 65532:65532 /config \
    && rm -rf \
        /usr/share/doc/* \
        /usr/share/man/* \
        /usr/share/bash-completion \
        /var/lib/apt/lists/* \
        /var/cache/apt/archives/* \
        /var/cache/debconf/* \
        /var/log/apt/* \
        /var/log/dpkg.log \
        /var/tmp/* \
        /tmp/*

COPY --from=builder /etc/services /etc/protocols /etc/
COPY --from=builder /usr/local/bin/python3.12 /usr/local/bin/python3.12
COPY --from=builder /usr/local/lib/libpython3.12.so* /usr/local/lib/
COPY --from=builder /usr/local/lib/python3.12 /usr/local/lib/python3.12
COPY --from=builder /opt/venv /opt/venv

RUN ln -sf /usr/local/bin/python3.12 /usr/local/bin/python \
    && ln -sf /usr/local/bin/python3.12 /usr/local/bin/python3 \
    && ldconfig \
    && python -c "import ssl, sqlite3, ctypes, urllib.request, aiohttp, seleniumbase; from seleniumbase import cdp_driver, sb_cdp; print('SeleniumBase runtime verified OK')" \
    && command -v chromium \
    && command -v Xvfb \
    && command -v setpriv

COPY --chmod=0644 config_builder.py server.py /app/

EXPOSE 9225

VOLUME ["/config"]

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --retries=5 --start-period=60s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9225/health', timeout=5)"]

CMD ["python", "-u", "/app/server.py"]
