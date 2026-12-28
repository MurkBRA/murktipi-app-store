# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Builder (Python 3.14 + binutils/strip + pruned venv & stdlib)
# =============================================================================
FROM python:3.14-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS builder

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

COPY --from=upstream src/dashboard/requirements.txt /tmp/requirements.txt

RUN --mount=type=cache,target=/root/.cache/pip \
    python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-compile -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

# Prune non-runtime artifacts (pip, stdlib dev/GUI extras, tests, stubs, bytecode)
# and strip ELF symbols before staging lean runtime Python + venv.
RUN set -eux; \
    PYLIB="$(python3 -c 'import sys; print(f"python{sys.version_info.major}.{sys.version_info.minor}")')"; \
    PYVER="${PYLIB#python}"; \
    SITE="/opt/venv/lib/${PYLIB}/site-packages"; \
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
# Stage 2: Minimal Debian Trixie Runtime (zero curl, zero pip, zero binutils)
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime

ARG SPIRAL_POOL_VERSION=3.1.0

LABEL org.opencontainers.image.title="Spiral Pool Dashboard" \
      org.opencontainers.image.description="Multi-arch slim Spiral Pool web dashboard" \
      org.opencontainers.image.source="https://github.com/SpiralPool/Spiral-Pool" \
      org.opencontainers.image.version="${SPIRAL_POOL_VERSION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    DASHBOARD_AUTH_ENABLED=true \
    DASHBOARD_SESSION_LIFETIME=24

RUN set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        libbz2-1.0 \
        libffi8 \
        liblzma5 \
        libsqlite3-0 \
        libssl3t64 \
        libuuid1 \
        libzstd1 \
        zlib1g; \
    useradd -r -m -s /usr/sbin/nologin spiraluser; \
    mkdir -p /home/spiraluser/.spiralpool /app/data /spiralpool/data /spiralpool/dashboard/data; \
    chown -R spiraluser:spiraluser /home/spiraluser /app/data /spiralpool/data /spiralpool/dashboard/data; \
    chmod 700 /app/data /spiralpool/dashboard/data; \
    chmod 775 /spiralpool/data; \
    rm -rf \
        /usr/share/doc/* \
        /usr/share/man/* \
        /usr/share/info/* \
        /usr/share/bash-completion \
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
    && python -c "import ssl, sqlite3, flask, flask_socketio, flask_login, requests, werkzeug, gunicorn, yaml, bcrypt, psycopg2, pytz; print('dashboard runtime ok')" \
    && ! command -v curl \
    && ! command -v pip

COPY --from=upstream --chown=spiraluser:spiraluser src/dashboard /app
COPY --from=upstream --chown=spiraluser:spiraluser src/sentinel/miner_automation.py /app/miner_automation.py

WORKDIR /app
USER spiraluser

EXPOSE 1618

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:1618/api/health/live', timeout=5)"]

CMD ["python", "dashboard.py"]
