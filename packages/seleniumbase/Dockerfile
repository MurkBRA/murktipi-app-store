# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Builder (Alpine 3.25 + Python 3.14 + C toolchain + binutils/strip)
# =============================================================================
FROM alpine:3.25@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN apk add --no-cache \
        binutils \
        gcc \
        linux-headers \
        musl-dev \
        py3-packaging \
        py3-virtualenv \
        python3 \
        python3-dev

COPY requirements.txt /build/requirements.txt

RUN --mount=type=cache,target=/root/.cache/pip \
    virtualenv --symlinks /opt/venv \
    && /opt/venv/bin/pip install --no-compile -r /build/requirements.txt \
    && PYLIB="$(python3 -c 'import sys; print(f"python{sys.version_info.major}.{sys.version_info.minor}")')" \
    && test -d "/opt/venv/lib/${PYLIB}/site-packages/seleniumbase"

# Prune non-runtime artifacts, selenium-manager/devtools/unused-browser drivers,
# test suites, stubs, and strip ELF debug/static symbol tables.
RUN set -eux; \
    PYLIB="$(python3 -c 'import sys; print(f"python{sys.version_info.major}.{sys.version_info.minor}")')"; \
    SITE="/opt/venv/lib/${PYLIB}/site-packages"; \
    rm -rf \
        "$SITE"/pip* \
        "$SITE"/setuptools* \
        "$SITE"/wheel* \
        "$SITE"/_distutils_hack \
        "$SITE"/distutils-precedence.pth \
        /opt/venv/bin/pip* \
        "$SITE"/selenium/webdriver/common/macos \
        "$SITE"/selenium/webdriver/common/windows \
        "$SITE"/selenium/webdriver/common/linux-x86_64 \
        "$SITE"/selenium/webdriver/common/linux-arm64 \
        "$SITE"/selenium/webdriver/common/selenium-manager* \
        "$SITE"/selenium/webdriver/common/devtools \
        "$SITE"/selenium/webdriver/edge \
        "$SITE"/selenium/webdriver/firefox \
        "$SITE"/selenium/webdriver/ie \
        "$SITE"/selenium/webdriver/safari \
        "$SITE"/selenium/webdriver/webkitgtk \
        "$SITE"/selenium/webdriver/wpewebkit; \
    find "$SITE" -type d \( -name tests -o -name test -o -name __pycache__ \) -prune -exec rm -rf {} +; \
    find "$SITE" -type f \( -name '*.pyi' -o -name '*.pyc' -o -name '*.pyo' -o -name '*.a' -o -name '*.c' -o -name '*.h' \) -delete; \
    find "$SITE" -type f \( -name '*.so' -o -name '*.so.*' \) -exec sh -c 'for f in "$@"; do strip --strip-unneeded "$f" 2>/dev/null || true; done' _ {} +; \
    chmod -R a+rX /opt/venv

# =============================================================================
# Stage 2: Minimal Alpine 3.25 Runtime (Chromium + Xvfb + Python 3.14)
# =============================================================================
FROM alpine:3.25@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    HOME=/config \
    XDG_CACHE_HOME=/config/.cache \
    PORT=9225 \
    USER_DATA_DIR=/config/profile \
    DOWNLOADS_DIR=/config/downloads \
    HEADLESS=virtual

WORKDIR /app

RUN set -eux; \
    apk add --no-cache \
        ca-certificates \
        chromium \
        dbus-x11 \
        font-liberation \
        python3 \
        tzdata \
        xvfb; \
    ln -sf /usr/bin/python3 /usr/bin/python; \
    PYLIB="$(python3 -c 'import sys; print(f"python{sys.version_info.major}.{sys.version_info.minor}")')"; \
    addgroup -g 65532 -S seleniumbase; \
    adduser -u 65532 -G seleniumbase -S -D -H -h /config -s /sbin/nologin seleniumbase; \
    mkdir -p /app /config/profile /config/downloads /config/.cache; \
    chown -R 65532:65532 /config; \
    if [ -d /usr/lib/chromium/locales ]; then \
        find /usr/lib/chromium/locales -type f -name '*.pak' \
            ! -name 'en-US*.pak' ! -name 'en-GB*.pak' \
            ! -name 'pt-BR*.pak' ! -name 'pt-PT*.pak' \
            ! -name 'es*.pak' -delete; \
    fi; \
    if [ -d /usr/share/icons/Adwaita ]; then \
        find /usr/share/icons/Adwaita -mindepth 1 ! -name 'index.theme' -delete; \
    fi; \
    rm -rf \
        /usr/lib/chromium/ui_test.pak \
        "/usr/lib/${PYLIB}/ensurepip" \
        "/usr/lib/${PYLIB}/idlelib" \
        "/usr/lib/${PYLIB}/pydoc_data" \
        "/usr/lib/${PYLIB}/tkinter" \
        "/usr/lib/${PYLIB}/lib2to3" \
        "/usr/lib/${PYLIB}/turtledemo" \
        "/usr/lib/${PYLIB}/turtle.py" \
        "/usr/lib/${PYLIB}/config-${PYLIB#python}-*" \
        /usr/share/gtk-3.0/emoji \
        /usr/share/mime/packages \
        /usr/share/doc/* \
        /usr/share/man/* \
        /usr/share/info/* \
        /var/cache/apk/* \
        /tmp/*; \
    find "/usr/lib/${PYLIB}" -type d \( -name test -o -name tests -o -name __pycache__ \) -prune -exec rm -rf {} +; \
    find "/usr/lib/${PYLIB}" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete; \
    mkdir -p /tmp/.X11-unix; \
    chmod 1777 /tmp/.X11-unix

COPY --from=builder /opt/venv /opt/venv

RUN set -eux; \
    OUT="$(python -c "import ssl, sqlite3, ctypes, urllib.request, aiohttp, seleniumbase; from seleniumbase import cdp_driver, sb_cdp; print('SeleniumBase Alpine runtime verified OK')" 2>&1)"; \
    echo "$OUT"; \
    ! echo "$OUT" | grep -q "Error processing line"; \
    command -v chromium; \
    command -v Xvfb; \
    ! command -v pip; \
    ! command -v gcc; \
    ! command -v strip

COPY --chmod=0644 config_builder.py server.py /app/

EXPOSE 9225

VOLUME ["/config"]

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --retries=5 --start-period=60s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9225/health', timeout=5)"]

CMD ["python", "-u", "/app/server.py"]
