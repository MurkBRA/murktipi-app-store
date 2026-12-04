# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Native cross-compile on host ($BUILDPLATFORM) without QEMU emulation
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.27-alpine@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS builder

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src

# Copy module manifest first for better layer cache reuse when source edits happen.
COPY go.mod ./
COPY main.go ./
COPY internal ./internal
COPY web ./web

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -ldflags="-s -w" -o /out/email-oauth2-proxy-ui .

# =============================================================================
# Stage 2: Zero-OS minimal runtime image (~3.5 MiB compressed, 0 shell, 0 CVEs)
# Note: Runs as root intentionally because Runtipi mounts /var/run/docker.sock
# (0660 root:docker) and host-owned /config + /compose directories for proxy management.
# =============================================================================
FROM scratch AS runtime

COPY --from=builder /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=builder /out/email-oauth2-proxy-ui /email-oauth2-proxy-ui

ENV LISTEN_ADDR=":8090" \
    CONFIG_DIR="/config" \
    COMPOSE_DIR="/compose" \
    PROXY_HOST="email-oauth2-proxy" \
    ADMIN_USER="admin"

EXPOSE 8090

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --retries=3 --start-period=10s \
    CMD ["/email-oauth2-proxy-ui", "-healthcheck"]

ENTRYPOINT ["/email-oauth2-proxy-ui"]
