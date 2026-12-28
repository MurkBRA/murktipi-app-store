# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Builder (Python 3.15 + pip + binutils/strip)
# =============================================================================
FROM python:3.15-slim-trixie@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS builder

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
    python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-compile -r /build/requirements.txt

# Prune non-runtime artifacts, strip ELF debug/static symbol tables, and stage
# version-agnostic Python runtime files for Stage 2.
RUN set -eux; \
    PYLIB="$(python3 -c 'import sys; print(f"python{sys.version_info.major}.{sys.version_info.minor}")')"; \
    PYVER="${PYLIB#python}"; \
    SITE="/opt/venv/lib/${PYLIB}/site-packages"; \
    test -d "${SITE}/zendriver"; \
    rm -rf \
        "$SITE"/pip* \
        /opt/venv/bin/pip* \
        "/usr/local/lib/${PYLIB}/site-packages"/pip* \
        "/usr/local/lib/${PYLIB}/ensurepip" \
        "/usr/local/lib/${PYLIB}/idlelib" \
        "/usr/local/lib/${PYLIB}/pydoc_data" \
        "/usr/local/lib/${PYLIB}/tkinter" \
        "/usr/local/lib/${PYLIB}/lib2to3" \
        "/usr/local/lib/${PYLIB}/turtledemo" \
        "/usr/local/lib/${PYLIB}/turtle.py" \
        "/usr/local/lib/${PYLIB}"/config-${PYVER}-* \
        "/usr/local/lib/${PYLIB}"/lib-dynload/_test*.so \
        "/usr/local/lib/${PYLIB}"/lib-dynload/readline.*.so \
        "/usr/local/lib/${PYLIB}"/lib-dynload/_dbm.*.so \
        "/usr/local/lib/${PYLIB}"/lib-dynload/_gdbm.*.so; \
    find "$SITE" -type d \( -name tests -o -name test -o -name __pycache__ \) -prune -exec rm -rf {} +; \
    find "$SITE" -type f \( -name '*.pyi' -o -name '*.pyc' -o -name '*.pyo' \) -delete; \
    find "/usr/local/lib/${PYLIB}" -type d -name __pycache__ -prune -exec rm -rf {} +; \
    find "/usr/local/lib/${PYLIB}" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete; \
    find "$SITE" -type f \( -name '*.so' -o -name '*.so.*' \) -exec sh -c 'for f in "$@"; do strip --strip-unneeded "$f" 2>/dev/null || true; done' _ {} +; \
    chmod -R a+rX /opt/venv "/usr/local/lib/${PYLIB}"; \
    mkdir -p /opt/py-runtime/bin /opt/py-runtime/lib; \
    cp -a "/usr/local/bin/${PYLIB}" /opt/py-runtime/bin/; \
    cp -a "/usr/local/lib/libpython${PYVER}.so"* /opt/py-runtime/lib/; \
    cp -a "/usr/local/lib/${PYLIB}" /opt/py-runtime/lib/; \
    ln -sf "${PYLIB}" /opt/py-runtime/bin/python; \
    ln -sf "${PYLIB}" /opt/py-runtime/bin/python3

# =============================================================================
# Stage 2: Minimal Debian Trixie Runtime (Chromium + Xvfb + Python 3.15)
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/bin:$PATH" \
    LD_LIBRARY_PATH="/usr/local/lib" \
    PORT=9222 \
    USER_DATA_DIR=/config/profile \
    HEADLESS=virtual

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        chromium \
        dbus-x11 \
        fonts-liberation \
        xvfb \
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

COPY --link --from=builder /opt/py-runtime/bin/ /usr/local/bin/
COPY --link --from=builder /opt/py-runtime/lib/ /usr/local/lib/
COPY --link --from=builder /opt/venv /opt/venv

RUN ldconfig \
    && groupadd -g 1000 zendriver \
    && useradd -u 1000 -g zendriver -m -s /bin/sh zendriver \
    && mkdir -p /app /config \
    && chown -R zendriver:zendriver /app /config

WORKDIR /app
COPY --chown=zendriver:zendriver server.py /app/server.py

USER zendriver

RUN python -c "import ssl, sqlite3, ctypes, urllib.request, aiohttp, zendriver; print('Zendriver runtime verified OK')"

EXPOSE 9222

VOLUME ["/config"]

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --retries=5 --start-period=60s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9222/health', timeout=5)"]

CMD ["python", "-u", "/app/server.py"]
