# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Builder (Python 3.12 + pip + binutils/strip + pinned fpgen model)
# =============================================================================
FROM python:3.12-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# Install strip (binutils) strictly in the builder stage so it never enters runtime.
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

# Pre-download pinned fpgen fingerprint model using a BuildKit secret mount
# (never persisted in image layers or history).
RUN --mount=type=secret,id=GITHUB_TOKEN,required=false \
    if [ -s /run/secrets/GITHUB_TOKEN ]; then export GITHUB_TOKEN="$(cat /run/secrets/GITHUB_TOKEN)"; fi \
    && /opt/venv/bin/python -c "from camoufox.fpgen_model import ensure_fpgen_model; ensure_fpgen_model()"

# Prune non-runtime artifacts and strip ELF debug/static symbol tables before copying to runtime:
# - zstandard/_cffi*.so (~11.6 MiB): unused on CPython when cffi is not installed
# - playwright Vite UI (Trace Viewer/HTML Report/Codegen) & .d.ts types (~5.3 MiB)
# - numpy tests/testing/f2py/C headers & *.pyi stubs (~9.3 MiB)
# - pip/ensurepip/idlelib/tkinter/pydoc_data/lib2to3/test modules from stdlib (~12.7 MiB)
# - strip --strip-unneeded on Playwright Node (~17-19 MiB) & Python C extensions (~16 MiB)
RUN set -eux; \
    SITE="/opt/venv/lib/python3.12/site-packages"; \
    rm -rf \
        "$SITE"/pip* \
        /opt/venv/bin/pip* \
        "$SITE"/zstandard/_cffi*.so \
        "$SITE"/zstandard/backend_cffi.py \
        "$SITE"/playwright/driver/package/lib/vite \
        "$SITE"/playwright/driver/package/types \
        "$SITE"/numpy/f2py \
        "$SITE"/numpy/_core/include \
        "$SITE"/numpy/testing \
        "$SITE"/numpy/doc \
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
    find "$SITE" -type d \( -name tests -o -name test -o -name __pycache__ \) -prune -exec rm -rf {} +; \
    find "$SITE" -type f \( -name '*.pyi' -o -name '*.pyc' -o -name '*.pyo' \) -delete; \
    find /usr/local/lib/python3.12 -type d -name __pycache__ -prune -exec rm -rf {} +; \
    find /usr/local/lib/python3.12 -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete; \
    strip --strip-unneeded "$SITE/playwright/driver/node"; \
    find "$SITE" -type f \( -name '*.so' -o -name '*.so.*' \) -exec sh -c 'for f in "$@"; do strip --strip-unneeded "$f" 2>/dev/null || true; done' _ {} +; \
    chmod -R a+rX /opt/venv /usr/local/lib/python3.12

# =============================================================================
# Stage 2: Minimal Debian Trixie Runtime (zero pip, zero binutils, zero systemd)
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    HOME=/config \
    XDG_CACHE_HOME=/config/.cache \
    BOOTSTRAP_STATUS_FILE=/tmp/camoufox-bootstrap.json \
    PORT=9223 \
    INTERNAL_WS_PORT=9224 \
    INTERNAL_WS_PATH=/camoufox

WORKDIR /app

# Install Firefox/Camoufox & Xvfb runtime libraries FIRST so OS layer cache
# stays intact across Python/requirements.txt updates.
# - dbus-x11 satisfies dconf-service's dbus-session-bus dependency WITHOUT
#   pulling dbus-user-session + systemd (~17 MiB & systemd CVE surface saved).
# - Prune unused headless desktop data (Adwaita cursors/icons, GTK emoji picker,
#   source MIME XMLs, apt/dpkg caches & logs) in the SAME RUN layer.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        dbus-x11 \
        libasound2t64 \
        libatk-bridge2.0-0t64 \
        libatk1.0-0t64 \
        libcairo-gobject2 \
        libcairo2 \
        libdbus-glib-1-2 \
        libegl1 \
        libfontconfig1 \
        libgbm1 \
        libgdk-pixbuf-2.0-0 \
        libgl1 \
        libglib2.0-0t64 \
        libgtk-3-0t64 \
        libharfbuzz0b \
        libnspr4 \
        libnss3 \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libpciaccess0 \
        libx11-xcb1 \
        libxcb-shm0 \
        libxcomposite1 \
        libxdamage1 \
        libxi6 \
        libxrandr2 \
        libxrender1 \
        libxshmfence1 \
        libxt6t64 \
        xvfb \
    && groupadd --gid 65532 camoufox \
    && useradd --uid 65532 --gid 65532 --home-dir /config --no-create-home --shell /usr/sbin/nologin camoufox \
    && mkdir -p /config/.cache \
    && chown -R 65532:65532 /config \
    && if [ -d /usr/share/icons/Adwaita ]; then find /usr/share/icons/Adwaita -mindepth 1 ! -name 'index.theme' -delete; fi \
    && rm -rf \
        /usr/share/gtk-3.0/emoji \
        /usr/share/mime/packages \
        /usr/share/bash-completion \
        /usr/share/doc/* \
        /usr/share/man/* \
        /usr/share/info/* \
        /var/lib/apt/lists/* \
        /var/cache/apt/archives/* \
        /var/cache/debconf/* \
        /var/log/apt/* \
        /var/log/dpkg.log \
        /var/tmp/* \
        /tmp/*

# Copy lean Python 3.12 runtime, CA bundle, netbase, and pre-stripped /opt/venv from builder
COPY --from=builder /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=builder /etc/services /etc/protocols /etc/
COPY --from=builder /usr/local/bin/python3.12 /usr/local/bin/python3 /usr/local/bin/python /usr/local/bin/
COPY --from=builder /usr/local/lib/libpython3.12.so.1.0 /usr/local/lib/libpython3.12.so /usr/local/lib/libpython3.so /usr/local/lib/
COPY --from=builder /usr/local/lib/python3.12 /usr/local/lib/python3.12
COPY --from=builder /opt/venv /opt/venv

# Register /usr/local/lib and verify the pruned/stripped runtime on every target arch
RUN ldconfig \
    && python -c "import ssl, sqlite3, ctypes, xml.parsers.expat, urllib.request, camoufox, playwright, fpgen, zstandard, indexed_zstd, numpy, orjson, maxminddb, yaml, greenlet; from camoufox.fpgen_model import is_pinned; assert is_pinned(), 'fpgen model not pinned'; assert zstandard.ZstdCompressor().compress(b'ok'); assert int(numpy.array([1, 2]).sum()) == 3; print('Official Camoufox runtime verified OK')" \
    && NODE_BIN=$(python -c "from camoufox.server import get_nodejs; print(get_nodejs())") \
    && "$NODE_BIN" --version \
    && "$NODE_BIN" -e "const p = require(process.argv[1]); if (!p.firefox) process.exit(1)" "$(dirname "$NODE_BIN")/package/index.js" \
    && command -v Xvfb \
    && command -v setpriv

# Application code last (changes most frequently -> maximum layer cache reuse)
COPY --chmod=0644 config_builder.py proxy.mjs server.py /app/

EXPOSE 9223

VOLUME /config

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --start-period=300s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9223/health', timeout=5)"]

CMD ["python", "-u", "/app/server.py"]
