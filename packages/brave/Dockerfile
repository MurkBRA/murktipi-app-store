# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Native Go cross-compilation of minimal supervisor/healthcheck binary
# Replaces s6-overlay + bash init scripts + openssl CLI (~2 MiB static binary).
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.27-alpine@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa AS supervisor-builder

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src

COPY go.mod ./
COPY main.go priv_linux.go priv_other.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -ldflags="-s -w" -o /out/brave-supervisor .

# =============================================================================
# Stage 2: Fetch & SHA256-verify self-contained Selkies 2.3.1 bundle + Brave key
# Runs natively on $BUILDPLATFORM; curl/binutils never enter the runtime image.
# Selkies 2.3.1 embeds its WebCodecs/WebAssembly web UI, Opus/PulseAudio server,
# file transfer sidebar, clipboard, Wayland/X11 WM, Xvfb, Xwayland, auto-TLS,
# and WebSocket congestion-control pacing (0x09 fragmentation).
# =============================================================================
FROM --platform=$BUILDPLATFORM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS selkies-builder

ARG TARGETARCH
ARG SELKIES_VERSION=2.3.1
ARG SELKIES_SHA256_AMD64=2b8d365558fbbe7fcabc5b40dc5b1be4a2a633c2111ae1e5e354d6daa7bc8cda
ARG SELKIES_SHA256_ARM64=e5be93502429a7b59723fe266add079c8e66522c97fe702a3e39298075c5f914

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
# Stage 3: Minimal Debian Trixie Runtime with full GPU/VA-API/Vulkan/NVIDIA EGL
# Zero firmware-nonfree, zero Qt5/Qt6, zero Breeze/KDE, zero Node/Python/git,
# zero s6-overlay, zero systemd (via dbus-x11); keeps ALL Brave locales,
# Selkies 2.3.1 WebCodecs/WASM UI, real-time Opus audio, file upload/download,
# VA-API (Mesa + Intel iHD/i965 on amd64), Vulkan, NVIDIA EGL, and Noto fonts.
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime

ARG BRAVE_VERSION=1.101.68

ENV HOME=/config \
    TITLE=Brave \
    PIXELFLUX_WAYLAND=true \
    NVIDIA_DRIVER_CAPABILITIES=all \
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

# Install Brave (with all original locales preserved), Noto fonts, VA-API,
# Vulkan, NVIDIA EGL, and strictly required Wayland/X11/audio/clipboard libs:
# - Enable contrib/non-free/non-free-firmware for libnvidia-egl-gbm1 and Intel
#   non-free VA-API drivers (intel-media-va-driver-non-free, i965-va-driver-shaders).
# - Install ca-certificates first from Debian HTTP so APT trusts Brave's HTTPS repo.
# - Explicitly specify Trixie t64 providers (libcurl4t64, libgtk-3-0t64, etc.) so
#   APT resolves brave-browser's virtual OR-dependencies deterministically.
# - Guard Intel-only VA-API packages on amd64 so linux/arm64 builds cleanly.
# - dbus-x11 prevents GTK3/dconf from pulling systemd (~17 MiB + systemd CVEs saved).
# - locales + tzdata ensure LC_ALL (e.g. pt_BR.UTF-8) and TZ (e.g. America/Sao_Paulo) work cleanly.
RUN set -eux; \
    sed -i 's/^Components: main$/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates; \
    ARCH="$(dpkg --print-architecture)"; \
    echo "deb [arch=${ARCH} signed-by=/usr/share/keyrings/brave-browser-archive-keyring.gpg] https://brave-browser-apt-release.s3.brave.com/ stable main" \
        > /etc/apt/sources.list.d/brave-browser-release.list; \
    EXTRA_GPU_PKGS=""; \
    if [ "${ARCH}" = "amd64" ]; then \
        EXTRA_GPU_PKGS="i965-va-driver-shaders intel-media-va-driver-non-free"; \
    fi; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        brave-browser="${BRAVE_VERSION}" \
        dbus-x11 \
        fonts-noto-color-emoji \
        fonts-noto-core \
        fonts-noto-mono \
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
        libnvidia-egl-gbm1 \
        libnvidia-egl-wayland1 \
        libpulse0 \
        libva-drm2 \
        libva-wayland2 \
        libva-x11-2 \
        libva2 \
        libwayland-client0 \
        libwayland-cursor0 \
        libwayland-egl1 \
        libxkbcommon-x11-0 \
        locales \
        mesa-va-drivers \
        mesa-vulkan-drivers \
        tzdata \
        vainfo \
        wl-clipboard \
        xclip \
        ${EXTRA_GPU_PKGS}; \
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

# Copy self-contained Selkies 2.3.1 bundle & Go supervisor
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
    ls /usr/lib/*/dri/*_drv_video.so >/dev/null; \
    ls /usr/lib/*/libvulkan_*.so >/dev/null; \
    ls /usr/lib/*/libnvidia-egl-gbm.so* /usr/lib/*/libnvidia-egl-wayland.so* >/dev/null; \
    if [ "$(dpkg --print-architecture)" = "amd64" ]; then \
        test -f /usr/lib/x86_64-linux-gnu/dri/iHD_drv_video.so; \
        test -f /usr/lib/x86_64-linux-gnu/dri/i965_drv_video.so; \
    fi; \
    command -v setpriv vainfo xclip wl-copy; \
    ! command -v systemctl

EXPOSE 3000 3001

VOLUME /config

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/usr/local/bin/brave-supervisor", "-healthcheck"]

ENTRYPOINT ["/usr/local/bin/brave-supervisor"]
