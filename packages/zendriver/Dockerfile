# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Builder (Python 3.12 + pip + binutils/strip)
# =============================================================================
FROM python:3.12-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS builder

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

# Prune non-runtime artifacts and strip ELF debug/static symbol tables
RUN set -eux; \
    SITE="/opt/venv/lib/python3.12/site-packages"; \
    rm -rf \
        "$SITE"/pip* \
        /opt/venv/bin/pip* \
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
    find "$SITE" -type f \( -name '*.so' -o -name '*.so.*' \) -exec sh -c 'for f in "$@"; do strip --strip-unneeded "$f" 2>/dev/null || true; done' _ {} +; \
    chmod -R a+rX /opt/venv /usr/local/lib/python3.12

# =============================================================================
# Stage 2: Minimal Debian Trixie Runtime (Chromium + Xvfb + Python 3.12)
# =============================================================================
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/bin:$PATH" \
    LD_LIBRARY_PATH="/usr/local/lib" \
    PORT=9222 \
    CDP_INTERNAL_PORT=9223 \
    USER_DATA_DIR=/config/profile \
    HEADLESS=virtual

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        chromium \
        fonts-liberation \
        xvfb \
    && rm -rf /var/lib/apt/lists/* /usr/share/doc/* /usr/share/man/*

COPY --from=builder /usr/local/bin/python3.12 /usr/local/bin/python3.12
COPY --from=builder /usr/local/lib/libpython3.12.so* /usr/local/lib/
COPY --from=builder /usr/local/lib/python3.12 /usr/local/lib/python3.12
COPY --from=builder /opt/venv /opt/venv

RUN ln -sf /usr/local/bin/python3.12 /usr/local/bin/python \
    && ln -sf /usr/local/bin/python3.12 /usr/local/bin/python3 \
    && ldconfig \
    && groupadd -g 1000 zendriver \
    && useradd -u 1000 -g zendriver -m -s /bin/sh zendriver \
    && mkdir -p /app /config \
    && chown -R zendriver:zendriver /app /config

WORKDIR /app
COPY --chown=zendriver:zendriver server.py /app/server.py

USER zendriver

EXPOSE 9222

VOLUME ["/config"]

HEALTHCHECK --interval=30s --timeout=5s --retries=5 --start-period=60s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9222/health', timeout=5)"]

CMD ["python", "/app/server.py"]
