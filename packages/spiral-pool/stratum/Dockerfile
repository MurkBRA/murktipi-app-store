# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Native Go cross-compilation on host ($BUILDPLATFORM) — zero QEMU
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.26.12-trixie@sha256:b2c8c53becd3d01a624909c470eb30447fd04bbdd6785b24dfc6ec9842f73045 AS builder

ARG TARGETOS=linux
ARG TARGETARCH
ARG SPIRAL_POOL_VERSION=3.1.0
ARG SPIRAL_POOL_COMMIT=48f96c89c8727e112942261d11861b034af90c49

WORKDIR /src/stratum

COPY --from=upstream src/stratum/go.mod src/stratum/go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY --from=upstream src/stratum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    BUILD_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
    && SHORT_COMMIT="$(printf '%s' "${SPIRAL_POOL_COMMIT}" | cut -c1-12)" \
    && CGO_ENABLED=0 GOOS="${TARGETOS}" GOARCH="${TARGETARCH}" go build -trimpath \
        -ldflags "-s -w -X main.Version=${SPIRAL_POOL_VERSION} -X main.BuildTime=${BUILD_TIME} -X main.GitCommit=${SHORT_COMMIT} -X github.com/spiralpool/stratum/internal/ha.SpiralPoolVersion=${SPIRAL_POOL_VERSION} -X github.com/spiralpool/stratum/internal/api.Version=${SPIRAL_POOL_VERSION}" \
        -o /out/spiralstratum ./cmd/spiralpool \
    && CGO_ENABLED=0 GOOS="${TARGETOS}" GOARCH="${TARGETARCH}" go build -trimpath \
        -ldflags "-s -w -X main.Version=${SPIRAL_POOL_VERSION} -X main.BuildTime=${BUILD_TIME} -X main.GitCommit=${SHORT_COMMIT}" \
        -o /out/spiralctl ./cmd/spiralctl

# =============================================================================
# Stage 2: Extract raw C binaries pg_isready & psql from postgresql-client-17
# Eliminates postgresql-client-common + full Perl 5.40 (~48.1 MiB) from runtime.
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS pg-tools

RUN rm -f /etc/apt/apt.conf.d/docker-clean \
    && echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        postgresql-client-17 \
    && mkdir -p /out/pg \
    && cp -a /usr/lib/postgresql/*/bin/pg_isready /usr/lib/postgresql/*/bin/psql /out/pg/ \
    && chmod 0755 /out/pg/pg_isready /out/pg/psql

# =============================================================================
# Stage 3: Slim Debian Trixie runtime (multi-arch amd64/arm64, zero Perl 5.40)
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime

ARG SPIRAL_POOL_VERSION=3.1.0

LABEL org.opencontainers.image.title="Spiral Pool Stratum" \
      org.opencontainers.image.description="Multi-arch slim Spiral Pool Stratum V1/V2/TLS mining pool server" \
      org.opencontainers.image.source="https://github.com/SpiralPool/Spiral-Pool" \
      org.opencontainers.image.version="${SPIRAL_POOL_VERSION}"

ENV TZ=UTC \
    INSTALL_DIR=/spiralpool \
    POOL_USER=spiraluser \
    PATH="/spiralpool/bin:${PATH}"

RUN set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      bash \
      ca-certificates \
      curl \
      gettext-base \
      grep \
      iproute2 \
      libpq5 \
      libreadline8t64 \
      openssl \
      supervisor \
      tzdata; \
    useradd -r -m -s /bin/bash "${POOL_USER}"; \
    mkdir -p "${INSTALL_DIR}"/bin "${INSTALL_DIR}"/config "${INSTALL_DIR}"/defaults "${INSTALL_DIR}"/logs "${INSTALL_DIR}"/data "${INSTALL_DIR}"/tls; \
    mkdir -p "/home/${POOL_USER}/.spiralpool" "/home/${POOL_USER}/.spiralsentinel"; \
    chown -R "${POOL_USER}:${POOL_USER}" "${INSTALL_DIR}" "/home/${POOL_USER}"; \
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

COPY --link --from=pg-tools /out/pg/ /usr/local/bin/
COPY --link --from=builder /out/spiralstratum /out/spiralctl "${INSTALL_DIR}/bin/"
COPY --from=upstream --chown=spiraluser:spiraluser docker/config/config.docker.template "${INSTALL_DIR}/defaults/config.docker.template"
COPY --from=upstream --chown=spiraluser:spiraluser docker/config/config.docker.template "${INSTALL_DIR}/config/config.docker.template"
COPY --from=upstream docker/supervisord.conf /etc/supervisor/conf.d/spiralpool.conf
COPY --from=upstream docker/scripts/stratum-entrypoint.sh /usr/local/bin/stratum-entrypoint.sh
COPY stratum-wrapper.sh /usr/local/bin/stratum-wrapper.sh

RUN set -eux; \
    sed -i 's/\r$//' /usr/local/bin/stratum-wrapper.sh; \
    chmod 0755 \
         /usr/local/bin/stratum-entrypoint.sh \
         /usr/local/bin/stratum-wrapper.sh \
         "${INSTALL_DIR}/bin/spiralstratum" \
         "${INSTALL_DIR}/bin/spiralctl"; \
    for bin in /usr/local/bin/pg_isready /usr/local/bin/psql; do \
        OUT="$(ldd "${bin}")"; \
        if printf '%s\n' "${OUT}" | grep -q 'not found'; then \
            echo "Missing library for ${bin}:" >&2; \
            printf '%s\n' "${OUT}" >&2; \
            exit 1; \
        fi; \
    done; \
    pg_isready --version; \
    psql --version; \
    ! find /usr/lib -name 'libperl.so*' | grep -q .

EXPOSE 3333 4000 9100

VOLUME ["/spiralpool/logs", "/spiralpool/data"]

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -fsS http://127.0.0.1:4000/api/pools || exit 1

WORKDIR "${INSTALL_DIR}"
USER "${POOL_USER}"

ENTRYPOINT ["/usr/local/bin/stratum-wrapper.sh"]
