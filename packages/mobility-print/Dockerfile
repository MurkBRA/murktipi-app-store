# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Native Go cross-compilation of minimal supervisor & healthcheck binary
# Replaces Python 3 + supervisord + bash run.sh (~20 MiB saved, clean SIGTERM).
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.27-alpine@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS supervisor-builder

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src

COPY go.mod ./
COPY main.go priv_linux.go priv_other.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -ldflags="-s -w" -o /out/mobility-print-supervisor .

# =============================================================================
# Stage 2: Fetch, SHA256-verify, and extract PaperCut Mobility Print runtime
# Runs on $BUILDPLATFORM; curl never enters the runtime image, and unused
# Silver/updater binaries (pc-mobility-print, pc-updater, updaterconfigtool =
# ~20.5 MiB) are omitted because mobility-print runs directly under Go PID 1.
# =============================================================================
FROM --platform=$BUILDPLATFORM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS papercut-builder

ARG MOBILITY_PRINT_VERSION=1.0.4309
ARG MOBILITY_PRINT_SHA256=c9c79d65e5d5be82cb07bb9bc9293167ec86274b6fe8421be3985a12ed0eb062

RUN rm -f /etc/apt/apt.conf.d/docker-clean \
    && echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        curl

RUN set -eux; \
    curl -fsSL -o /tmp/installer.sh \
        "https://cdn.papercut.com/web/products/mobility-print/installers/server/linux/pc-mobility-print-${MOBILITY_PRINT_VERSION}.sh"; \
    echo "${MOBILITY_PRINT_SHA256}  /tmp/installer.sh" | sha256sum -c -; \
    mkdir -p /tmp/extracted /opt/papercut/data/logs; \
    dd if=/tmp/installer.sh bs=4096 skip=1 status=none | tar -xzf - -C /tmp/extracted --strip-components=2; \
    VER_DIR="$(basename "$(find /tmp/extracted -maxdepth 1 -type d -name 'v*' | head -n 1)")"; \
    test -n "${VER_DIR}"; \
    mkdir -p "/opt/papercut/${VER_DIR}"; \
    cp -a \
        "/tmp/extracted/${VER_DIR}/mobility-print" \
        "/tmp/extracted/${VER_DIR}/pc-gs-convert" \
        "/tmp/extracted/${VER_DIR}/pc-printer-caps" \
        "/tmp/extracted/${VER_DIR}/pc-spool-job" \
        "/tmp/extracted/${VER_DIR}/include.conf" \
        "/tmp/extracted/${VER_DIR}/THIRDPARTYLICENSEREADME.txt" \
        "/opt/papercut/${VER_DIR}/"; \
    cp -a /tmp/extracted/.version /tmp/extracted/LICENCE.TXT /opt/papercut/; \
    chmod 0755 \
        "/opt/papercut/${VER_DIR}/mobility-print" \
        "/opt/papercut/${VER_DIR}/pc-gs-convert" \
        "/opt/papercut/${VER_DIR}/pc-printer-caps" \
        "/opt/papercut/${VER_DIR}/pc-spool-job"; \
    test -x "/opt/papercut/${VER_DIR}/mobility-print"; \
    test -x "/opt/papercut/${VER_DIR}/pc-gs-convert"; \
    test -x "/opt/papercut/${VER_DIR}/pc-printer-caps"; \
    test -x "/opt/papercut/${VER_DIR}/pc-spool-job"; \
    rm -rf /tmp/installer.sh /tmp/extracted

# =============================================================================
# Stage 3: Minimal Debian Trixie Runtime (CUPS + Ghostscript + Mobility Print)
# Zero Python 3, zero supervisord, zero sudo, zero wget, zero iptables/iproute2.
# =============================================================================
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS runtime

ARG MOBILITY_PRINT_VERSION=1.0.4309

LABEL org.opencontainers.image.title="PaperCut Mobility Print + CUPS (Slim)" \
      org.opencontainers.image.source="https://github.com/MurkBRA/murktipi-app-store" \
      org.opencontainers.image.version="${MOBILITY_PRINT_VERSION}"

ENV MOBILITY_PORT=9163 \
    CUPS_PORT_INTERNAL=631 \
    MOBILITY_DNS_PORT=9153

RUN set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates \
        cups \
        cups-bsd \
        ghostscript \
        printer-driver-cups-pdf \
        printer-driver-gutenprint \
        tzdata; \
    groupadd --gid 65532 papercut; \
    useradd --uid 65532 --gid 65532 --create-home --home-dir /home/papercut --shell /usr/sbin/nologin -G lp,lpadmin papercut; \
    mkdir -p /run/cups /var/spool/cups-pdf/ANONYMOUS; \
    chmod 1777 /var/spool/cups-pdf/ANONYMOUS; \
    /usr/sbin/cupsd -f & \
    CUPS_PID=$!; \
    for _ in $(seq 1 20); do [ -S /run/cups/cups.sock ] && break; sleep 0.25; done; \
    cupsctl --remote-admin --remote-any; \
    kill "$CUPS_PID" 2>/dev/null || true; \
    wait "$CUPS_PID" 2>/dev/null || true; \
    sed -i '1s/^/ServerAlias *\n/' /etc/cups/cupsd.conf; \
    cp -a /etc/cups /etc/cups.orig; \
    rm -rf \
        /run/cups/* \
        /usr/share/doc/* \
        /usr/share/man/* \
        /usr/share/info/* \
        /usr/share/bash-completion \
        /var/lib/apt/lists/* \
        /var/cache/apt/archives/* \
        /var/cache/debconf/* \
        /var/log/* \
        /var/tmp/* \
        /tmp/*

COPY --from=papercut-builder --chown=65532:65532 /opt/papercut /home/papercut/pc-mobility-print
COPY --from=supervisor-builder /out/mobility-print-supervisor /usr/local/bin/mobility-print-supervisor

RUN set -eux; \
    test -x /usr/local/bin/mobility-print-supervisor; \
    test -x /home/papercut/pc-mobility-print/v*/mobility-print; \
    command -v cupsd gs lpr lpstat lpoptions chpasswd; \
    ! command -v python3; \
    ! command -v supervisord; \
    ! command -v sudo; \
    ! command -v wget; \
    ! command -v iptables; \
    ! command -v systemctl

EXPOSE 9163 9164 631

VOLUME ["/home/papercut/pc-mobility-print/data", "/etc/cups", "/var/spool/cups", "/var/cache/cups"]

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/usr/local/bin/mobility-print-supervisor", "-healthcheck"]

ENTRYPOINT ["/usr/local/bin/mobility-print-supervisor"]
