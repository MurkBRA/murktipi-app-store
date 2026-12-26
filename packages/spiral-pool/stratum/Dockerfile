# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Native Go cross-compilation on host ($BUILDPLATFORM) — zero QEMU
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.26.12-trixie AS builder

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
# Stage 2: Slim Debian Trixie runtime (multi-arch amd64/arm64)
# =============================================================================
FROM debian:trixie-slim AS runtime

ARG SPIRAL_POOL_VERSION=3.1.0

LABEL org.opencontainers.image.title="Spiral Pool Stratum" \
      org.opencontainers.image.description="Multi-arch slim Spiral Pool Stratum V1/V2/TLS mining pool server" \
      org.opencontainers.image.source="https://github.com/SpiralPool/Spiral-Pool" \
      org.opencontainers.image.version="${SPIRAL_POOL_VERSION}"

ENV DEBIAN_FRONTEND=noninteractive \
    TZ=UTC \
    INSTALL_DIR=/spiralpool \
    POOL_USER=spiraluser \
    PATH="/spiralpool/bin:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
      bash \
      ca-certificates \
      curl \
      gettext-base \
      grep \
      iproute2 \
      openssl \
      postgresql-client \
      supervisor \
      tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -r -m -s /bin/bash "${POOL_USER}" \
    && mkdir -p "${INSTALL_DIR}"/bin "${INSTALL_DIR}"/config "${INSTALL_DIR}"/defaults "${INSTALL_DIR}"/logs "${INSTALL_DIR}"/data "${INSTALL_DIR}"/tls \
    && mkdir -p "/home/${POOL_USER}/.spiralpool" "/home/${POOL_USER}/.spiralsentinel" \
    && chown -R "${POOL_USER}:${POOL_USER}" "${INSTALL_DIR}" "/home/${POOL_USER}"

COPY --from=builder /out/spiralstratum /out/spiralctl "${INSTALL_DIR}/bin/"
COPY --from=upstream --chown=spiraluser:spiraluser docker/config/config.docker.template "${INSTALL_DIR}/defaults/config.docker.template"
COPY --from=upstream --chown=spiraluser:spiraluser docker/config/config.docker.template "${INSTALL_DIR}/config/config.docker.template"
COPY --from=upstream docker/supervisord.conf /etc/supervisor/conf.d/spiralpool.conf
COPY --from=upstream docker/scripts/stratum-entrypoint.sh /usr/local/bin/stratum-entrypoint.sh
COPY stratum-wrapper.sh /usr/local/bin/stratum-wrapper.sh

RUN sed -i 's/\r$//' /usr/local/bin/stratum-wrapper.sh \
    && chmod 0755 \
         /usr/local/bin/stratum-entrypoint.sh \
         /usr/local/bin/stratum-wrapper.sh \
         "${INSTALL_DIR}/bin/spiralstratum" \
         "${INSTALL_DIR}/bin/spiralctl"

EXPOSE 3333 4000 9100

VOLUME ["/spiralpool/logs", "/spiralpool/data"]

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -fsS http://127.0.0.1:4000/api/pools || exit 1

WORKDIR "${INSTALL_DIR}"
USER "${POOL_USER}"

ENTRYPOINT ["/usr/local/bin/stratum-wrapper.sh"]
