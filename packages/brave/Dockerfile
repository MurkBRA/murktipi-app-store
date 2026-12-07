# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Native Go cross-compilation of minimal supervisor/healthcheck binary
# Replaces s6-overlay + bash init scripts + openssl CLI (~2 MiB static binary).
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.27-alpine@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS supervisor-builder

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src

COPY go.mod ./
COPY main.go priv_linux.go priv_other.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -ldflags="-s -w" -o /out/brave-supervisor .

# =============================================================================
# Stage 2: Fetch & SHA256-verify self-contained Selkies 2.3.0 bundle + Brave key
# Runs natively on $BUILDPLATFORM; curl/binutils never enter the runtime image.
# Selkies 2.3.0 embeds its WebCodecs/WebAssembly web UI, Opus/PulseAudio server,
# file transfer sidebar, clipboard, Wayland/X11 WM, Xvfb, Xwayland, and auto-TLS.
# =============================================================================
FROM --platform=$BUILDPLATFORM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS selkies-builder

ARG TARGETARCH
ARG SELKIES_VERSION=2.3.0
ARG SELKIES_SHA256_AMD64=ff9a276e0396d4630eb2d54311bfda35bba62ca0bdb717cba520e755d1a42530
ARG SELKIES_SHA256_ARM64=5c27fa6a4d2ebda71fa1ef6dbe1a9bcccd983ca177258ab423eb58463b635751

RUN rm -f /etc/apt/apt.conf.d/docker-clean \
    && echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        binutils \
        binutils-aarch64-linux-gnu \
        ca-certificates \
        curl

RUN set -eux; \
    case "${TARGETARCH}" in \
        amd64) SELKIES_ARCH="x86_64"; SELKIES_SHA256="${SELKIES_SHA256_AMD64}"; STRIP_BIN="strip" ;; \
        arm64) SELKIES_ARCH="aarch64"; SELKIES_SHA256="${SELKIES_SHA256_ARM64}"; STRIP_BIN="aarch64-linux-gnu-strip" ;; \
        *) echo "Unsupported TARGETARCH: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/selkies.tar.gz \
        "https://github.com/selkies-project/selkies/releases/download/${SELKIES_VERSION}/selkies-${SELKIES_VERSION}-${SELKIES_ARCH}-linux-gnu.tar.gz"; \
    echo "${SELKIES_SHA256}  /tmp/selkies.tar.gz" | sha256sum -c -; \
    mkdir -p /opt/selkies; \
    tar -xzf /tmp/selkies.tar.gz -C /opt/selkies --strip-components=1; \
    rm -f /tmp/selkies.tar.gz /opt/selkies/lib/selkies/preload/*_32.so; \
    find /opt/selkies/libexec /opt/selkies/lib -type f -exec sh -c 's="$1"; shift; for f in "$@"; do "$s" --strip-unneeded "$f" 2>/dev/null || true; done' _ "${STRIP_BIN}" {} +; \
    chmod -R a+rX /opt/selkies; \
    curl -fsSL -o /tmp/brave-browser-archive-keyring.gpg \
        https://brave-browser-apt-release.s3.brave.com/brave-browser-archive-keyring.gpg

# =============================================================================
# Stage 3: Minimal Debian Trixie Runtime (~330 MiB vs 719 MiB upstream LSIO)
# Zero firmware-nonfree, zero Qt5/Qt6, zero Breeze/KDE, zero Node/Python/git,
# zero s6-overlay, zero systemd (via dbus-x11); keeps ALL Brave locales,
# Selkies WebCodecs/WASM UI, real-time Opus audio, and file upload/download.
# =============================================================================
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS runtime

ARG BRAVE_VERSION=1.100.62

ENV HOME=/config \
    TITLE=Brave \
    PIXELFLUX_WAYLAND=true \
    XCURSOR_THEME=Adwaita \
    CUSTOM_PORT=3000 \
    CUSTOM_HTTPS_PORT=3001 \
    SELKIES_WM=true \
    SELKIES_AUDIO_ENABLED=true \
    SELKIES_FILE_TRANSFERS=upload,download \
    SELKIES_UI_SIDEBAR_SHOW_FILES=true \
    SELKIES_ENABLE_CLIPBOARD=true \
    SELKIES_ENABLE_BASIC_AUTH=false \
    SELKIES_APP_RESTART=true

COPY --from=selkies-builder /tmp/brave-browser-archive-keyring.gpg /usr/share/keyrings/brave-browser-archive-keyring.gpg

# Install Brave (with all original locales preserved) and strictly required
# Wayland/X11/audio/clipboard/locale/timezone libs in a single RUN layer:
# - Install ca-certificates first from Debian HTTP so APT trusts Brave's HTTPS repo.
# - Explicitly specify Trixie t64 providers (libcurl4t64, libgtk-3-0t64, etc.) so
#   APT resolves brave-browser's virtual OR-dependencies deterministically.
# - dbus-x11 prevents GTK3/dconf from pulling systemd (~17 MiB + systemd CVEs saved).
# - locales + tzdata ensure LC_ALL (e.g. pt_BR.UTF-8) and TZ (e.g. America/Sao_Paulo) work cleanly.
RUN set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates; \
    ARCH="$(dpkg --print-architecture)"; \
    echo "deb [arch=${ARCH} signed-by=/usr/share/keyrings/brave-browser-archive-keyring.gpg] https://brave-browser-apt-release.s3.brave.com/ stable main" \
        > /etc/apt/sources.list.d/brave-browser-release.list; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        brave-browser="${BRAVE_VERSION}" \
        dbus-x11 \
        libasound2t64 \
        libatk-bridge2.0-0t64 \
        libatk1.0-0t64 \
        libatspi2.0-0t64 \
        libcups2t64 \
        libcurl4t64 \
        libegl1 \
        libgl1 \
        libgles2 \
        libglib2.0-0t64 \
        libgtk-3-0t64 \
        libpulse0 \
        libwayland-client0 \
        libwayland-cursor0 \
        libwayland-egl1 \
        libxkbcommon-x11-0 \
        locales \
        tzdata \
        wl-clipboard \
        xclip; \
    localedef -i en_US -c -f UTF-8 en_US.UTF-8; \
    localedef -i pt_BR -c -f UTF-8 pt_BR.UTF-8; \
    groupadd --gid 65532 brave; \
    useradd --uid 65532 --gid 65532 --home-dir /config --no-create-home --shell /usr/sbin/nologin brave; \
    mkdir -p /config/.XDG /config/ssl /config/Desktop /config/Downloads /usr/share/selkies/www /etc/xdg/labwc /etc/xdg/openbox /defaults /tmp/.X11-unix; \
    chmod 0700 /config/.XDG; \
    chmod 1777 /tmp/.X11-unix; \
    chown -R 65532:65532 /config; \
    rm -f /opt/brave.com/brave/chrome-management-service; \
    mkdir -p /usr/share/icons/default; \
    printf '[Icon Theme]\nInherits=Adwaita\n' > /usr/share/icons/default/index.theme; \
    rm -rf \
        /usr/share/gtk-3.0/emoji \
        /usr/share/mime/packages \
        /usr/share/bash-completion \
        /var/lib/apt/lists/* \
        /var/cache/apt/archives/* \
        /var/cache/debconf/* \
        /var/log/apt/* \
        /var/log/dpkg.log \
        /var/tmp/* \
        /tmp/*

# Copy self-contained Selkies 2.3.0 bundle & Go supervisor
COPY --from=selkies-builder /opt/selkies /opt/selkies
COPY --from=supervisor-builder /out/brave-supervisor /usr/local/bin/brave-supervisor
COPY --chmod=0644 icon.png /usr/share/selkies/www/icon.png
COPY --chmod=0755 root/usr/local/bin/startwm /usr/local/bin/startwm
COPY --chmod=0755 root/usr/local/bin/wrapped-brave /usr/local/bin/wrapped-brave
COPY --chmod=0755 root/defaults/autostart /defaults/autostart

# Normalize potential CRLF line endings, link Selkies binaries, and verify runtime
RUN set -eux; \
    sed -i 's/\r$//' /usr/local/bin/startwm /usr/local/bin/wrapped-brave /defaults/autostart; \
    cp /defaults/autostart /etc/xdg/labwc/autostart; \
    cp /defaults/autostart /etc/xdg/openbox/autostart; \
    ln -sf /opt/selkies/bin/selkies /usr/bin/selkies; \
    ln -sf /opt/selkies/bin/selkies-desktop /usr/bin/selkies-desktop; \
    selkies --version; \
    brave-browser --version; \
    locale -a | grep -iq 'pt_BR'; \
    test -f /usr/share/zoneinfo/America/Sao_Paulo; \
    test -f /usr/share/icons/Adwaita/cursors/default; \
    test -f /usr/share/icons/Adwaita/cursors/pointer; \
    test -f /usr/share/icons/Adwaita/cursors/text; \
    test -f /usr/share/icons/default/index.theme; \
    command -v setpriv unshare xclip wl-copy; \
    ! command -v systemctl

EXPOSE 3000 3001

VOLUME /config

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/usr/local/bin/brave-supervisor", "-healthcheck"]

ENTRYPOINT ["/usr/local/bin/brave-supervisor"]
