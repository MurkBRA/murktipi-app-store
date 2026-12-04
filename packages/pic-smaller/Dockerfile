# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Static Next.js export on host ($BUILDPLATFORM) — zero QEMU emulation
# Pic Smaller runs 100% client-side in WebAssembly (zero server API routes), so
# `npm run build:pages` exports pure static assets without shipping Node.js/sharp.
# =============================================================================
FROM --platform=$BUILDPLATFORM node:26-alpine@sha256:0b8e30cad39525bc7475b098af04fae90f37a981945a51bc129288087ec9129f AS web-builder

WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

COPY --from=upstream package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --no-audit --no-fund

COPY --from=upstream . .
RUN npm run build:pages \
    && test -f /app/out/index.html \
    && (test -f /app/out/en-US.html || test -f /app/out/en-US/index.html) \
    && test -f /app/out/codecs/avif/wasm/avif-enc/avif_enc.wasm \
    && test -f /app/out/wasm/gif.wasm \
    && chmod -R a+rX /app/out

# =============================================================================
# Stage 2: Native Go cross-compilation on host ($BUILDPLATFORM) — zero QEMU
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.27-alpine@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS server-builder

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src

COPY go.mod ./
COPY main.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -ldflags="-s -w" -o /out/pic-smaller-server .

# =============================================================================
# Stage 3: Zero-OS FROM scratch non-root runtime (~6-7 MiB compressed, 0 CVEs)
# =============================================================================
FROM scratch AS runtime

COPY --from=server-builder /out/pic-smaller-server /pic-smaller-server
COPY --from=web-builder /app/out /www

ENV LISTEN_ADDR=":3000" \
    STATIC_DIR="/www"

USER 65532:65532

EXPOSE 3000

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["/pic-smaller-server", "-healthcheck"]

ENTRYPOINT ["/pic-smaller-server"]
