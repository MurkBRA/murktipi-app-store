# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Native Go cross-compilation of minimal supervisor/healthcheck binary
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.27-alpine@sha256:70bd7ddea8b6cbe5d6943cde279d6b67feb10cc924fb9100d1d8757c1575b280 AS supervisor-builder

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src

COPY go.mod ./
COPY main.go priv_linux.go priv_other.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -ldflags="-s -w" -o /out/ayugram-supervisor .

# =============================================================================
# Stage 2: Fetch & SHA256-verify self-contained Selkies 2.3.1 bundle
# =============================================================================
FROM --platform=$BUILDPLATFORM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS selkies-builder

ARG SELKIES_VERSION=2.3.1
ARG SELKIES_SHA256_AMD64=2b8d365558fbbe7fcabc5b40dc5b1be4a2a633c2111ae1e5e354d6daa7bc8cda

RUN rm -f /etc/apt/apt.conf.d/docker-clean \
    && echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        binutils \
        ca-certificates \
        curl

RUN set -eux; \
    curl -fsSL -o /tmp/selkies.tar.gz \
        "https://github.com/selkies-project/selkies/releases/download/${SELKIES_VERSION}/selkies-${SELKIES_VERSION}-x86_64-linux-gnu.tar.gz"; \
    echo "${SELKIES_SHA256_AMD64}  /tmp/selkies.tar.gz" | sha256sum -c -; \
    mkdir -p /opt/selkies; \
    tar -xzf /tmp/selkies.tar.gz -C /opt/selkies --strip-components=1; \
    rm -f /tmp/selkies.tar.gz /opt/selkies/lib/selkies/preload/*_32.so; \
    find /opt/selkies/libexec /opt/selkies/lib -type f -exec strip --strip-unneeded {} + 2>/dev/null || true; \
    chmod -R a+rX /opt/selkies

# =============================================================================
# Stage 3: Minimal Arch Linux Runtime + Selkies 2.3.1 + AyuGram Desktop
# Eliminates LSIO webtop/XFCE/firmware-nonfree/Breeze/s6-overlay/dind bloat.
# =============================================================================
FROM archlinux:latest AS runtime

LABEL org.opencontainers.image.title="AyuGram no navegador (Slim Selkies)"
LABEL org.opencontainers.image.source="https://github.com/AyuGram/AyuGramDesktop"
LABEL org.opencontainers.image.version="7.2.9"
LABEL org.opencontainers.image.licenses="GPL-3.0-or-later"

ARG AYAGRAM_VERSION=7.2.9
ARG AYAGRAM_PKG_URL=https://cdn77.cachyos.org/repo/x86_64/cachyos/ayugram-desktop-${AYAGRAM_VERSION}-4-x86_64.pkg.tar.zst
ARG AYAGRAM_PKG_SHA256=d411231c15ecf2b78dadf839a0f1f93b84c855f0506e51c50babb04b6f4a64a8

ENV HOME=/config \
    TITLE=AyuGram \
    PIXELFLUX_WAYLAND=true \
    XCURSOR_THEME=Adwaita \
    NVIDIA_DRIVER_CAPABILITIES=all \
    CUSTOM_PORT=3000 \
    CUSTOM_HTTPS_PORT=3001 \
    SELKIES_WM=true \
    SELKIES_APP_LOGS=false \
    SELKIES_COMMAND_ENABLED=true \
    SELKIES_AUDIO_ENABLED=true \
    SELKIES_FILE_TRANSFERS=upload,download \
    SELKIES_UI_SIDEBAR_SHOW_FILES=true \
    SELKIES_ENABLE_CLIPBOARD=true \
    SELKIES_ENABLE_BASIC_AUTH=false \
    SELKIES_APP_RESTART=true

RUN set -eux; \
    if pacman -Q curl >/dev/null 2>&1; then CURL_PREINSTALLED=1; fi; \
    pacman -Syu --noconfirm; \
    pacman -S --noconfirm --needed \
        adwaita-icon-theme \
        curl \
        dbus \
        egl-gbm \
        egl-wayland \
        intel-media-driver \
        libpulse \
        libva \
        libva-intel-driver \
        libva-utils \
        mesa \
        ttf-liberation \
        tzdata \
        vulkan-icd-loader \
        vulkan-intel \
        vulkan-radeon \
        wl-clipboard \
        xclip; \
    curl -fsSL -o /tmp/ayugram-desktop.pkg.tar.zst "${AYAGRAM_PKG_URL}"; \
    echo "${AYAGRAM_PKG_SHA256}  /tmp/ayugram-desktop.pkg.tar.zst" | sha256sum -c -; \
    pacman -U --noconfirm /tmp/ayugram-desktop.pkg.tar.zst; \
    rm -f /tmp/ayugram-desktop.pkg.tar.zst; \
    if [ -z "${CURL_PREINSTALLED:-}" ]; then pacman -Rns --noconfirm curl; fi; \
    pacman -Scc --noconfirm; \
    groupadd --gid 65532 ayugram; \
    useradd --uid 65532 --gid 65532 --home-dir /config --no-create-home --shell /usr/sbin/nologin ayugram; \
    mkdir -p /config/.XDG /config/ssl /config/Desktop /config/Downloads /usr/share/selkies/www /etc/xdg/labwc /etc/xdg/openbox /defaults /tmp/.X11-unix /usr/share/icons/default; \
    printf '[Icon Theme]\nInherits=Adwaita\n' > /usr/share/icons/default/index.theme; \
    chmod 0700 /config/.XDG; \
    chmod 1777 /tmp/.X11-unix; \
    chown -R 65532:65532 /config; \
    rm -rf \
        /usr/share/doc/* \
        /usr/share/man/* \
        /usr/share/info/* \
        /usr/share/gtk-doc/* \
        /var/cache/pacman/pkg/* \
        /var/lib/pacman/sync/* \
        /var/log/* \
        /tmp/*

COPY --from=selkies-builder /opt/selkies /opt/selkies
COPY --from=supervisor-builder /out/ayugram-supervisor /usr/local/bin/ayugram-supervisor
COPY --chmod=0755 root/usr/local/bin/startwm /usr/local/bin/startwm
COPY --chmod=0755 root/defaults/autostart /defaults/autostart

RUN set -eux; \
    sed -i 's/\r$//' /usr/local/bin/startwm /defaults/autostart; \
    cp /defaults/autostart /etc/xdg/labwc/autostart; \
    cp /defaults/autostart /etc/xdg/openbox/autostart; \
    ln -sf /opt/selkies/bin/selkies /usr/bin/selkies; \
    ln -sf /opt/selkies/bin/selkies-desktop /usr/bin/selkies-desktop; \
    selkies --version; \
    test -x /usr/bin/AyuGram; \
    test -f /usr/share/icons/Adwaita/cursors/default; \
    command -v setpriv xclip wl-copy vainfo

EXPOSE 3000 3001

VOLUME /config

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/usr/local/bin/ayugram-supervisor", "-healthcheck"]

ENTRYPOINT ["/usr/local/bin/ayugram-supervisor"]
