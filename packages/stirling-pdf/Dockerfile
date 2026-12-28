# syntax=docker/dockerfile:1

# =============================================================================
# Stirling-PDF (Complete, Slim & Clean Multi-Arch Image)
#
# Keeps 100% of standard Stirling-PDF v3.6.3 features:
#   - Full :proprietary backend (login/security, SAML/OAuth2, H2/PostgreSQL,
#     S3, pipelines, Auto Form Detection ONNX engine, office-convert, veraPDF)
#   - Full embedded React editor + admin portal + REST API
#   - Ghostscript 10.08.0 (--without-x --disable-cups --disable-gtk), QPDF 12.4.2,
#     Poppler + poppler-data, unpaper, pngquant, Tesseract OCR (eng, deu, fra,
#     por, chi_sim, osd), OCRmyPDF (Python 3.13 venv linked to distro libxml2)
#
# Cleanups vs official stirlingtools/stirling-pdf:3.6.3 (666.7 MiB compressed):
#   1. debian:trixie-slim base instead of ubuntu:noble + stirling-pdf-base
#   2. Custom jlink JRE 25 (only required runtime modules, stripped, zip-6)
#   3. Keeps precompressed .br (Brotli) static siblings for zero-CPU serving
#      via WebMvcConfig, drops duplicate .gz siblings (~35.8 MiB), and adds
#      text/javascript to server.compression.mime-types so gzip-only clients
#      fall back cleanly to dynamic compression
#   4. Single copy of bundled fonts at /app/classes/static/fonts symlinked into
#      /usr/share/fonts/truetype/stirling (eliminates 4x font duplication and
#      skips redundant apt font packages such as fonts-noto-extra/cjk/core)
#   5. Builds unpaper 7.0.0 against a minimal static FFmpeg 7.1.6 (pbm/pgm/ppm/
#      pam/png/bmp/tiff + image2 + file) into an ~860 KiB binary, eliminating
#      66 Debian media/codec packages (~112.5 MiB) pulled by apt's unpaper
#   6. -PtesseractPlatforms=none (drops ~6.7 MiB duplicate JavaCPP Tesseract
#      natives since CLI tesseract + OCRmyPDF are installed)
#   7. Does not pre-bake ffdetr.onnx (~25.5 MiB); FormDetectionModelManager keeps
#      the ONNX engine ready and downloads the SHA-256-verified model on demand
#      into the persistent /configs volume
#   8. Exploded /app/classes + /app/lib layout, no curl in runtime (Python
#      HEALTHCHECK), stripped ELF binaries/libs, docs/man/locales pruned
# =============================================================================

# =============================================================================
# Stage 1: Fetch & commit-verify pinned Stirling-PDF upstream source
# =============================================================================
FROM --platform=$BUILDPLATFORM alpine:3.25@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e AS source-fetch

ARG STIRLING_VERSION=3.6.3
ARG STIRLING_COMMIT=8e6dbb291d4a9665b7dc9fe690578067b6e54180

RUN apk add --no-cache ca-certificates git

RUN set -eux; \
    git init /src; \
    cd /src; \
    git fetch --depth 1 https://github.com/Stirling-Tools/Stirling-PDF.git "${STIRLING_COMMIT}"; \
    git checkout FETCH_HEAD; \
    ACTUAL_VER="$(sed -n "s/^[[:space:]]*version = '\([^']*\)'.*/\1/p" build.gradle | head -n 1)"; \
    test "${ACTUAL_VER}" = "${STIRLING_VERSION}"; \
    rm -rf /src/.git

# =============================================================================
# Stage 2: Build full JAR + embedded React frontend natively on $BUILDPLATFORM
# Avoids QEMU emulation for Node/Vite/Gradle during multi-arch builds.
# =============================================================================
FROM --platform=$BUILDPLATFORM gradle:9.9.4-jdk25@sha256:252142bf1c383d09281569bafad41e4cd4e5bb1e08f275fe3e735adb761e20e4 AS app-build

ARG TARGETARCH
ARG TASK_VERSION=3.54.0
ARG NODE_MAJOR_VERSION=24
ARG STIRLING_FLAVOR=proprietary
ARG BUILD_PORTAL=true

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends curl ca-certificates \
    && update-ca-certificates \
    && curl -fsSL "https://deb.nodesource.com/setup_${NODE_MAJOR_VERSION}.x" | bash - \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends nodejs \
    && ARCH="$(dpkg --print-architecture)" \
    && curl -fsSL "https://github.com/go-task/task/releases/download/v${TASK_VERSION}/task_${TASK_VERSION}_linux_${ARCH}.deb" -o /tmp/task.deb \
    && dpkg -i /tmp/task.deb \
    && rm -f /tmp/task.deb \
    && rm -rf /var/lib/apt/lists/*

ENV JDK_JAVA_OPTIONS="--add-exports=jdk.compiler/com.sun.tools.javac.api=ALL-UNNAMED \
  --add-exports=jdk.compiler/com.sun.tools.javac.file=ALL-UNNAMED \
  --add-exports=jdk.compiler/com.sun.tools.javac.parser=ALL-UNNAMED \
  --add-exports=jdk.compiler/com.sun.tools.javac.tree=ALL-UNNAMED \
  --add-exports=jdk.compiler/com.sun.tools.javac.util=ALL-UNNAMED"

WORKDIR /app

COPY --from=source-fetch /src/build.gradle /src/settings.gradle /src/gradlew ./
COPY --from=source-fetch /src/gradle/ gradle/
COPY --from=source-fetch /src/buildSrc/build.gradle buildSrc/
COPY --from=source-fetch /src/buildSrc/src/main/ buildSrc/src/main/
COPY --from=source-fetch /src/app/core/build.gradle app/core/
COPY --from=source-fetch /src/app/common/build.gradle app/common/
COPY --from=source-fetch /src/app/proprietary/build.gradle app/proprietary/

RUN --mount=type=cache,id=stirling-pdf-gradle-cache,target=/home/gradle/.gradle,sharing=locked \
    gradle dependencies --no-daemon || true

COPY --from=source-fetch /src/. .

ENV STIRLING_FLAVOR=${STIRLING_FLAVOR}

RUN --mount=type=cache,id=stirling-pdf-npm-cache,target=/root/.npm,sharing=locked \
    --mount=type=cache,id=stirling-pdf-gradle-cache,target=/home/gradle/.gradle,sharing=locked \
    case "${TARGETARCH}" in \
        amd64) JPDFIUM_PLATFORM="linux-x64" ;; \
        arm64) JPDFIUM_PLATFORM="linux-arm64" ;; \
        *) echo "Unsupported TARGETARCH: ${TARGETARCH}" >&2; exit 1 ;; \
    esac \
    && DISABLE_ADDITIONAL_FEATURES=false \
       STIRLING_FLAVOR="${STIRLING_FLAVOR}" \
       gradle clean build \
         -PbuildWithFrontend=true \
         -PbuildWithPortal="${BUILD_PORTAL}" \
         -PjpdfiumPlatforms="${JPDFIUM_PLATFORM}" \
         -PtesseractPlatforms=none \
         -PbundleOnnxRuntime=true \
         -x spotlessApply -x spotlessCheck -x test -x sonarqube \
         --no-daemon \
    && ls -lh /app/app/core/build/libs/*.jar /app/build/libs/restart-helper.jar

# =============================================================================
# Stage 3: Extract exploded Spring Boot 4 layout, slim ONNX Runtime for
# TARGETARCH, keep precompressed .br static assets (drop duplicate .gz
# siblings), and add text/javascript to server.compression.mime-types.
# =============================================================================
FROM --platform=$BUILDPLATFORM gradle:9.9.4-jdk25@sha256:252142bf1c383d09281569bafad41e4cd4e5bb1e08f275fe3e735adb761e20e4 AS jar-extract

ARG TARGETARCH

WORKDIR /tmp

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends zip unzip \
    && rm -rf /var/lib/apt/lists/*

COPY --from=app-build /app/app/core/build/libs/*.jar /tmp/app.jar
COPY --from=source-fetch /src/scripts/slim-onnxruntime.sh /tmp/slim-onnxruntime.sh

RUN set -eux; \
    java -Djarmode=tools -jar /tmp/app.jar extract --layers --destination /layers; \
    sh /tmp/slim-onnxruntime.sh /layers/dependencies "${TARGETARCH}"; \
    mkdir -p /out/app/classes /out/app/lib; \
    for d in /layers/dependencies /layers/snapshot-dependencies /layers/application; do \
        if [ -d "${d}/lib" ]; then \
            cp -a "${d}/lib/." /out/app/lib/; \
        elif [ -d "${d}/BOOT-INF/lib" ]; then \
            cp -a "${d}/BOOT-INF/lib/." /out/app/lib/; \
        fi; \
    done; \
    APP_PART="$(find /layers/application -maxdepth 1 -name '*.jar' | head -n 1)"; \
    if [ -n "${APP_PART}" ]; then \
        unzip -qo "${APP_PART}" -d /out/app/classes; \
        if [ -d /out/app/classes/BOOT-INF/classes ]; then \
            cp -a /out/app/classes/BOOT-INF/classes/. /out/app/classes/; \
            rm -rf /out/app/classes/BOOT-INF; \
        fi; \
    elif [ -d /layers/application/BOOT-INF/classes ]; then \
        cp -a /layers/application/BOOT-INF/classes/. /out/app/classes/; \
    else \
        echo "Unexpected Spring Boot layers layout:" >&2; \
        find /layers -maxdepth 4 >&2; \
        exit 1; \
    fi; \
    # Keep precompressed .br (Brotli) siblings and drop duplicate .gz siblings
    # (~35.8 MiB). Modern browsers get zero-CPU Brotli via
    # PreferredEncodingResourceResolver. Upstream server.compression.mime-types
    # lists application/javascript but omits text/javascript (the Content-Type
    # Jetty sends for .js bundles), so we add text/javascript to ensure gzip-only
    # clients still receive dynamically compressed JS responses.
    grep -q '^server\.compression\.mime-types=' /out/app/classes/application.properties; \
    if ! grep -q '^server\.compression\.mime-types=.*text/javascript' /out/app/classes/application.properties; then \
        sed -i 's/^\(server\.compression\.mime-types=.*application\/javascript\)/\1,text\/javascript/' /out/app/classes/application.properties; \
    fi; \
    grep -q '^server\.compression\.mime-types=.*text/javascript' /out/app/classes/application.properties; \
    BEFORE_STATIC="$(du -sm /out/app/classes/static | cut -f1)"; \
    find /out/app/classes/static -type f -name '*.gz' -delete; \
    BR_COUNT="$(find /out/app/classes/static -type f -name '*.br' | wc -l)"; \
    GZ_COUNT="$(find /out/app/classes/static -type f -name '*.gz' | wc -l)"; \
    AFTER_STATIC="$(du -sm /out/app/classes/static | cut -f1)"; \
    echo "Static assets: ${BEFORE_STATIC}MB -> ${AFTER_STATIC}MB (kept ${BR_COUNT} .br, ${GZ_COUNT} .gz)"; \
    test -f /out/app/classes/application.properties; \
    test -f /out/app/classes/stirling/software/SPDF/SPDFApplication.class; \
    test -d /out/app/classes/static/fonts; \
    test "$(find /out/app/classes/static/fonts -maxdepth 1 -name '*.ttf' | wc -l)" -gt 20; \
    test "${BR_COUNT}" -gt 0; \
    test "${GZ_COUNT}" -eq 0; \
    test "$(find /out/app/lib -name '*.jar' | wc -l)" -gt 100; \
    chmod -R a+rX /out/app

# =============================================================================
# Stage 4: Custom minimal jlink JRE 25 for the target architecture
# Retains every module needed by Spring Boot, Jetty, Hibernate, SAML/OAuth2,
# LDAP/JNDI, AWS S3, PDFBox, Batik, JPDFium, ONNX Runtime, and headless AWT.
# =============================================================================
FROM eclipse-temurin:25-jdk-noble@sha256:4b8048a40721206a8880e8cd3a6a699fb3d94be4afb5c8ff587bbd8b303149a1 AS jre-build

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends binutils \
    && rm -rf /var/lib/apt/lists/*

RUN set -eux; \
    jlink \
        --add-modules java.base,java.compiler,java.desktop,java.instrument,java.logging,java.management,java.naming,java.net.http,java.prefs,java.rmi,java.scripting,java.security.jgss,java.security.sasl,java.sql,java.transaction.xa,java.xml,java.xml.crypto,jdk.charsets,jdk.crypto.cryptoki,jdk.crypto.ec,jdk.localedata,jdk.management,jdk.naming.dns,jdk.security.auth,jdk.security.jgss,jdk.unsupported,jdk.zipfs \
        --strip-debug \
        --no-man-pages \
        --no-header-files \
        --compress=zip-6 \
        --output /opt/jre; \
    find /opt/jre -name '*.so*' -type f -exec strip --strip-unneeded {} + 2>/dev/null || true; \
    /opt/jre/bin/java -XX:+UseCompactObjectHeaders -XX:+UseG1GC -XX:+UseStringDeduplication -version

# =============================================================================
# Stage 5: Build Ghostscript 10.08.0 headless from source (no X11/CUPS/GTK)
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS gs-build

ARG TARGETPLATFORM
ARG GS_VERSION=10.08.0

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/tmp/gs-build,id=stirling-gs-build-${TARGETPLATFORM:-local} \
    set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        binutils build-essential ca-certificates curl libfontconfig1-dev; \
    rm -rf /var/lib/apt/lists/*; \
    GS_TAG="gs$(printf '%s' "${GS_VERSION}" | tr -d '.')"; \
    cd /tmp/gs-build; \
    rm -rf ghostscript-*; \
    (test -d "ghostscript-${GS_VERSION}" || curl -fsSL --max-time 300 --retry 3 --retry-delay 5 "https://github.com/ArtifexSoftware/ghostpdl-downloads/releases/download/${GS_TAG}/ghostscript-${GS_VERSION}.tar.gz" | tar xz); \
    cd "ghostscript-${GS_VERSION}"; \
    ./configure \
        --prefix=/usr/local \
        --without-x \
        --disable-cups \
        --disable-gtk; \
    make -j"$(nproc)"; \
    make install; \
    strip --strip-unneeded /usr/local/bin/gs; \
    rm -rf /usr/local/share/ghostscript/*/doc /usr/local/share/ghostscript/*/examples

# =============================================================================
# Stage 6: Build QPDF 12.4.2 static release binary on Debian Trixie
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS qpdf-build

ARG TARGETPLATFORM
ARG QPDF_VERSION=12.4.2

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/tmp/qpdf-build,id=stirling-qpdf-build-${TARGETPLATFORM:-local} \
    set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        build-essential ca-certificates cmake curl libjpeg-dev libssl-dev pkg-config zlib1g-dev; \
    rm -rf /var/lib/apt/lists/*; \
    cd /tmp/qpdf-build; \
    rm -rf qpdf-*; \
    (test -d "qpdf-${QPDF_VERSION}" || curl -fsSL --max-time 300 --retry 3 --retry-delay 5 "https://github.com/qpdf/qpdf/releases/download/v${QPDF_VERSION}/qpdf-${QPDF_VERSION}.tar.gz" | tar xz); \
    cd "qpdf-${QPDF_VERSION}"; \
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DALLOW_CRYPTO_OPENSSL=ON -DDEFAULT_CRYPTO=openssl; \
    cmake --build build --parallel "$(nproc)"; \
    cmake --install build --strip

# =============================================================================
# Stage 7: Build unpaper 7.0.0 linked to a minimal static FFmpeg 7.1.6
# Avoids Debian's unpaper package pulling 66 video/audio codec packages (~112.5 MiB).
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS unpaper-build

ARG TARGETPLATFORM
ARG FFMPEG_VERSION=7.1.6
ARG UNPAPER_VERSION=7.0.0

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/tmp/unpaper-build,id=stirling-unpaper-build-${TARGETPLATFORM:-local} \
    set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        binutils build-essential ca-certificates curl pkg-config xz-utils zlib1g-dev; \
    rm -rf /var/lib/apt/lists/*; \
    cd /tmp/unpaper-build; \
    rm -rf ffmpeg-* unpaper-*; \
    mkdir -p "ffmpeg-${FFMPEG_VERSION}" "unpaper-${UNPAPER_VERSION}"; \
    curl -fsSL --max-time 300 --retry 3 --retry-delay 5 \
        "https://ffmpeg.org/releases/ffmpeg-${FFMPEG_VERSION}.tar.xz" \
        | tar xJ -C "ffmpeg-${FFMPEG_VERSION}" --strip-components=1; \
    cd "ffmpeg-${FFMPEG_VERSION}"; \
    ./configure \
        --prefix=/opt/ffmpeg-min \
        --enable-static \
        --disable-shared \
        --disable-programs \
        --disable-doc \
        --disable-network \
        --disable-avdevice \
        --disable-avfilter \
        --disable-swscale \
        --disable-swresample \
        --disable-postproc \
        --disable-autodetect \
        --disable-everything \
        --disable-asm \
        --enable-zlib \
        --enable-protocol=file \
        --enable-demuxer=image2,image_png_pipe,image_bmp_pipe,image_tiff_pipe,image_pbm_pipe,image_pgm_pipe,image_ppm_pipe,image_pam_pipe \
        --enable-muxer=image2 \
        --enable-decoder=png,bmp,tiff,pbm,pgm,ppm,pam \
        --enable-encoder=pbm,pgm,ppm \
        --enable-small \
        --extra-cflags="-O2 -fPIC"; \
    make -j"$(nproc)" install; \
    cd /tmp/unpaper-build; \
    curl -fsSL --max-time 300 --retry 3 --retry-delay 5 \
        "https://github.com/unpaper/unpaper/archive/refs/tags/unpaper-${UNPAPER_VERSION}.tar.gz" \
        | tar xz -C "unpaper-${UNPAPER_VERSION}" --strip-components=1; \
    cd "unpaper-${UNPAPER_VERSION}"; \
    printf '#pragma once\n#define VERSION_STR "%s"\n' "${UNPAPER_VERSION}" > version.h; \
    export PKG_CONFIG_PATH=/opt/ffmpeg-min/lib/pkgconfig; \
    gcc -O2 -std=c11 -D_POSIX_C_SOURCE=200809L -I. \
        $(pkg-config --cflags libavformat libavcodec libavutil) \
        file.c imageprocess.c parse.c tools.c unpaper.c \
        -o /usr/local/bin/unpaper \
        $(pkg-config --libs --static libavformat libavcodec libavutil) -lm; \
    strip --strip-unneeded /usr/local/bin/unpaper; \
    ls -lh /usr/local/bin/unpaper; \
    /usr/local/bin/unpaper --version

# =============================================================================
# Stage 8: Build Python 3.13 OCRmyPDF venv linked to Debian Trixie libxml2
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS python-venv-build

ARG LXML_VERSION=6.1.3

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        binutils build-essential ca-certificates libxml2-dev libxslt1-dev python3 python3-dev python3-venv; \
    rm -rf /var/lib/apt/lists/*

RUN --mount=type=cache,target=/root/.cache/pip,sharing=locked \
    set -eux; \
    python3 -m venv /opt/venv --system-site-packages; \
    /opt/venv/bin/pip install --no-cache-dir --no-compile --prefer-binary --only-binary=:all: \
        pdf2image ocrmypdf \
        cryptography "pillow>=13.0.0" "Brotli>=1.2.1"; \
    /opt/venv/bin/pip install --no-cache-dir --no-compile --no-binary=lxml --force-reinstall \
        "lxml==${LXML_VERSION}"; \
    /opt/venv/bin/python -c \
        "from lxml import etree; assert etree.LIBXML_VERSION == (2, 9, 14), etree.LIBXML_VERSION"; \
    rm -rf \
        /opt/venv/lib/python*/site-packages/pip \
        /opt/venv/lib/python*/site-packages/pip-*.dist-info \
        /opt/venv/lib/python*/site-packages/setuptools \
        /opt/venv/lib/python*/site-packages/setuptools-*.dist-info \
        /opt/venv/bin/pip*; \
    find /opt/venv -type d \( -name __pycache__ -o -name tests -o -name test \) -prune -exec rm -rf {} +; \
    find /opt/venv -type f \( -name '*.pyc' -o -name '*.pyi' \) -delete; \
    find /opt/venv -name '*.so*' -type f -exec strip --strip-unneeded {} + 2>/dev/null || true

# =============================================================================
# Stage 9: Minimal Complete Debian Trixie Runtime (zero duplicate fonts/.gz,
# zero curl, zero build tools, zero ffmpeg/codec bloat, zero bundled ffdetr.onnx,
# custom jlink JRE 25, minimal static unpaper 7.0.0)
# =============================================================================
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS runtime

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG STIRLING_VERSION=3.6.3
ARG PUID=1000
ARG PGID=1000

ENV LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    JAVA_HOME=/opt/jre \
    PATH="/opt/jre/bin:/opt/venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    TESS_BASE_PATH=/usr/share/tesseract-ocr/5/tessdata \
    VERSION_TAG=${STIRLING_VERSION} \
    ORT_DISABLE_TELEMETRY=1 \
    STIRLING_AOT_ENABLE="false" \
    _JVM_OPTS="-XX:+ExitOnOutOfMemoryError -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/configs/heap_dumps -XX:+UnlockExperimentalVMOptions -XX:+UseG1GC -XX:G1PeriodicGCInterval=10000 -XX:G1PeriodicGCSystemLoadThreshold=0.0 -XX:+G1PeriodicGCInvokesConcurrent -XX:+UseCompactObjectHeaders -XX:+UseStringDeduplication -XX:+ExplicitGCInvokesConcurrent -XX:ReservedCodeCacheSize=96m -XX:CICompilerCount=2 -XX:-UseBASE64Intrinsics -Dspring.threads.virtual.enabled=true -Djava.awt.headless=true" \
    JAVA_CUSTOM_OPTS="" \
    HOME=/home/stirlingpdfuser \
    PUID=1000 \
    PGID=1000 \
    UMASK=022 \
    STIRLING_TEMPFILES_DIRECTORY=/tmp/stirling-pdf \
    DBUS_SESSION_BUS_ADDRESS=/dev/null \
    SAL_TMP=/tmp/stirling-pdf/libre

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    set -eux; \
    apt-get update; \
    DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --no-install-recommends; \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        coreutils \
        fontconfig \
        libfontconfig1 \
        libfreetype6 \
        libjpeg62-turbo \
        libstdc++6 \
        libx11-6 \
        libxext6 \
        libxi6 \
        libxml2 \
        libxrender1 \
        libxslt1.1 \
        libxtst6 \
        pngquant \
        poppler-data \
        poppler-utils \
        procps \
        python3 \
        python3-packaging \
        tesseract-ocr \
        tesseract-ocr-chi-sim \
        tesseract-ocr-deu \
        tesseract-ocr-eng \
        tesseract-ocr-fra \
        tesseract-ocr-osd \
        tesseract-ocr-por \
        tini \
        tzdata \
        util-linux \
        zlib1g; \
    apt-get autoremove --purge -y || true; \
    rm -rf /var/lib/apt/lists/*; \
    # Strip unused docs, manpages, GUI assets, locales, python stdlib extras
    rm -rf \
        /usr/share/doc/* /usr/share/man/* /usr/share/info/* \
        /usr/share/lintian/* /usr/share/linda/* /usr/share/bug/* \
        /usr/share/icons/* /usr/share/themes/* /usr/share/javascript/* \
        /usr/share/gtk-3.0/* /usr/share/liblangtag/* /usr/share/tcltk/* \
        /usr/share/python-wheels/* /usr/share/glib-2.0/schemas/* \
        /usr/share/mime/* /usr/share/xml/iso-codes /usr/share/iso-codes \
        /usr/share/GConf /usr/share/bash-completion /usr/share/zsh \
        /usr/share/libmysofa /usr/share/alsa /usr/share/perl5 \
        /usr/share/libthai /usr/share/libexttextcat /usr/share/openal \
        /usr/share/gcc /usr/share/i18n/locales /usr/share/i18n/charmaps \
        /usr/share/tesseract-ocr/*/tessdata/tessconfigs; \
    find /usr/share/locale -mindepth 1 -maxdepth 1 -type d \
        ! -name 'en*' ! -name 'pt*' -exec rm -rf {} + 2>/dev/null || true; \
    rm -rf \
        /usr/lib/python3.*/test \
        /usr/lib/python3.*/idlelib \
        /usr/lib/python3.*/tkinter \
        /usr/lib/python3.*/lib2to3 \
        /usr/lib/python3.*/pydoc_data \
        /usr/lib/python3.*/ensurepip \
        /usr/lib/python3/dist-packages/scipy \
        /usr/lib/python3/dist-packages/sympy \
        /usr/lib/python3/dist-packages/mpmath \
        /usr/lib/python3/dist-packages/cffi \
        /usr/lib/python3/dist-packages/cffi-*.dist-info \
        /usr/lib/python3/dist-packages/_cffi_backend*.so \
        /usr/lib/python3/dist-packages/_cffi_backend*.cpython*.so \
        2>/dev/null || true; \
    find /usr/lib/python3* -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true; \
    find /usr/lib/python3* -type f \( -name '*.pyc' -o -name '*.pyi' \) -delete 2>/dev/null || true; \
    # Keep only essential gconv charset modules
    GCONV_DIR="$(find /usr/lib -type d -name gconv 2>/dev/null | head -n 1 || true)"; \
    if [ -n "${GCONV_DIR}" ] && [ -d "${GCONV_DIR}" ]; then \
        mkdir -p /tmp/gconv-keep; \
        for mod in UTF-8.so UTF-16.so UTF-32.so UTF-7.so \
                   ISO8859-1.so ISO8859-15.so ISO8859-2.so ISO8859-9.so \
                   UNICODE.so CP1252.so CP1251.so CP1250.so \
                   EUC-JP.so EUC-KR.so EUC-CN.so \
                   SHIFT_JIS.so GB18030.so BIG5.so \
                   gconv-modules gconv-modules.d gconv-modules.cache; do \
            [ -e "${GCONV_DIR}/${mod}" ] && cp -a "${GCONV_DIR}/${mod}" /tmp/gconv-keep/ 2>/dev/null || true; \
        done; \
        rm -rf "${GCONV_DIR:?}"/*; \
        cp -a /tmp/gconv-keep/* "${GCONV_DIR}/" 2>/dev/null || true; \
        rm -rf /tmp/gconv-keep; \
    fi; \
    # Remove unused headless GPU libraries if pulled transitively
    MULTIARCH_LIBDIR="$(dpkg-architecture -qDEB_HOST_MULTIARCH 2>/dev/null \
        || find /usr/lib -maxdepth 1 -type d -name '*-linux-gnu' | head -n 1)"; \
    rm -f "${MULTIARCH_LIBDIR}"/libLLVM*.so* "${MULTIARCH_LIBDIR}"/libgallium*.so* 2>/dev/null || true; \
    # Clear apt/dpkg metadata caches
    rm -rf \
        /var/lib/dpkg/info/*.list /var/lib/dpkg/info/*.md5sums \
        /var/lib/dpkg/info/*.conffiles /var/lib/dpkg/info/*.postinst \
        /var/lib/dpkg/info/*.preinst /var/lib/dpkg/info/*.prerm \
        /var/lib/dpkg/info/*.postrm /var/lib/dpkg/info/*.triggers \
        /var/lib/dpkg/info/*.shlibs /var/lib/dpkg/info/*.symbols \
        /var/lib/dpkg/info/*.templates \
        /var/cache/apt/* /var/cache/debconf/* /var/log/apt/* /var/log/dpkg.log /tmp/*; \
    # Create non-root runtime user and required directories
    groupadd -g "${PGID}" stirlingpdfgroup; \
    useradd -m -u "${PUID}" -g stirlingpdfgroup \
        -d /home/stirlingpdfuser -s /bin/bash stirlingpdfuser; \
    mkdir -p /app /configs/cache /configs/heap_dumps /logs /customFiles \
             /pipeline/watchedFolders /pipeline/finishedFolders \
             /storage /tmp/stirling-pdf/heap_dumps /usr/share/fonts/truetype; \
    chown -R stirlingpdfuser:stirlingpdfgroup \
        /app /home/stirlingpdfuser /configs /logs /customFiles /pipeline /storage /tmp/stirling-pdf; \
    chmod 750 /tmp/stirling-pdf /tmp/stirling-pdf/heap_dumps

WORKDIR /app

COPY --link --from=jre-build /opt/jre /opt/jre
COPY --link --from=qpdf-build /usr/local/bin/qpdf /usr/bin/qpdf
COPY --link --from=unpaper-build /usr/local/bin/unpaper /usr/bin/unpaper
COPY --link --from=gs-build /usr/local/bin/gs /usr/local/bin/gs
COPY --link --from=gs-build /usr/local/share/ghostscript /usr/local/share/ghostscript
COPY --link --from=python-venv-build /opt/venv /opt/venv
COPY --link --from=jar-extract --chown=1000:1000 /out/app/ /app/
COPY --link --from=app-build --chown=1000:1000 /app/build/libs/restart-helper.jar /restart-helper.jar
COPY --link --from=source-fetch --chown=1000:1000 \
    /src/scripts/init.sh \
    /src/scripts/init-without-ocr.sh \
    /src/scripts/installFonts.sh \
    /src/scripts/stirling-diagnostics.sh \
    /src/scripts/aot-diagnostics.sh \
    /scripts/

# Wire exploded classpath into init-without-ocr.sh, deduplicate fonts via a single
# symlink, rebuild fontconfig cache, and validate every native binary & library.
RUN set -eux; \
    ldconfig /usr/local/lib; \
    chmod +x /scripts/*; \
    ln -sf /opt/venv/bin/ocrmypdf /usr/local/bin/ocrmypdf; \
    ln -s /logs /app/logs; \
    ln -s /configs /app/configs; \
    ln -s /customFiles /app/customFiles; \
    ln -s /pipeline /app/pipeline; \
    ln -s /storage /app/storage; \
    chown -h stirlingpdfuser:stirlingpdfgroup /app/logs /app/configs /app/customFiles /app/pipeline /app/storage; \
    # Single copy of bundled Noto/CJK/DejaVu/Liberation/Carlito/Caladea fonts
    ln -s /app/classes/static/fonts /usr/share/fonts/truetype/stirling; \
    rm -rf /var/cache/fontconfig/*; \
    fc-cache -f; \
    # Support exploded /app/classes + /app/lib/* in init-without-ocr.sh (startup + AOT)
    python3 -c 'from pathlib import Path; p = Path("/scripts/init-without-ocr.sh"); s = p.read_text(); old_run = "elif [ -f \"/app/app.jar\" ]; then"; new_run = "elif [ -d \"/app/classes\" ] && [ -d \"/app/lib\" ]; then\n  JAVA_CMD+=(\"-cp\" \"/app/classes:/app/lib/*\" \"stirling.software.SPDF.SPDFApplication\")\nelif [ -f \"/app/app.jar\" ]; then"; assert old_run in s, "startup hook missing"; s = s.replace(old_run, new_run, 1); old_aot = "if [ -f /app/app.jar ] && [ -d /app/lib ]; then"; new_aot = "if [ -d /app/classes ] && [ -d /app/lib ]; then\n          generate_aot_cache \"$AOT_CACHE\" -cp \"/app/classes:/app/lib/*\" stirling.software.SPDF.SPDFApplication || _gen_rc=$?\n        elif [ -f /app/app.jar ] && [ -d /app/lib ]; then"; assert old_aot in s, "AOT hook missing"; s = s.replace(old_aot, new_aot, 1); p.write_text(s)'; \
    bash -n /scripts/init.sh /scripts/init-without-ocr.sh; \
    echo "${STIRLING_VERSION}" > /etc/stirling_version; \
    # Verify shared libraries for CLI tools and headless JVM
    for bin in /usr/local/bin/gs /usr/bin/qpdf /usr/bin/tesseract /usr/bin/unpaper \
               /usr/bin/pngquant /usr/bin/pdftoppm /opt/jre/bin/java; do \
        OUT="$(ldd "${bin}")"; \
        if printf '%s\n' "${OUT}" | grep -q 'not found'; then \
            echo "Missing library for ${bin}:" >&2; \
            printf '%s\n' "${OUT}" | grep 'not found' >&2; \
            exit 1; \
        fi; \
    done; \
    for so in /opt/jre/lib/libawt*.so /opt/jre/lib/libfontmanager.so; do \
        [ -f "${so}" ] || continue; \
        OUT="$(LD_LIBRARY_PATH=/opt/jre/lib:/opt/jre/lib/server ldd "${so}")"; \
        if printf '%s\n' "${OUT}" | grep -q 'not found'; then \
            echo "Missing library for ${so}:" >&2; \
            printf '%s\n' "${OUT}" | grep 'not found' >&2; \
            exit 1; \
        fi; \
    done; \
    # Verify Python OCR stack, cacerts, Tesseract languages, fonts & pruned bloat
    PYTHONDONTWRITEBYTECODE=1 /opt/venv/bin/python -c "import cffi, ocrmypdf, pdf2image, cryptography, PIL, brotli, lxml; print('OCR stack OK')"; \
    test "$(wc -c < /opt/jre/lib/security/cacerts)" -gt 50000; \
    LANGS="$(tesseract --list-langs)"; \
    for l in eng deu fra por chi_sim osd; do printf '%s\n' "${LANGS}" | grep -qx "${l}"; done; \
    test "$(fc-list | wc -l)" -gt 30; \
    test -L /usr/share/fonts/truetype/stirling; \
    ! command -v curl; \
    ! test -e /opt/stirling/preinstalled-models/ffdetr.onnx; \
    test "$(find /app/classes/static -type f -name '*.br' | wc -l)" -gt 0; \
    test "$(find /app/classes/static -type f -name '*.gz' | wc -l)" = "0"; \
    grep -q '^server\.compression\.mime-types=.*text/javascript' /app/classes/application.properties; \
    ! find /usr/lib -name 'libavcodec.so*' -o -name 'libx265.so*' | grep -q .; \
    test "$(find /app/lib -name 'tesseract-*-linux-*.jar' -o -name 'leptonica-*-linux-*.jar' | wc -l)" = "0"; \
    test "$(find /app/lib -name 'common-*-plain.jar' | wc -l)" = "1"; \
    test "$(find /app/lib -name 'proprietary-*-plain.jar' | wc -l)" = "1"; \
    rm -rf /tmp/*

ENV TMPDIR=/tmp/stirling-pdf \
    TEMP=/tmp/stirling-pdf \
    TMP=/tmp/stirling-pdf

LABEL org.opencontainers.image.title="Stirling-PDF (Complete Slim)" \
      org.opencontainers.image.description="Full Stirling-PDF on Debian Trixie with custom jlink JRE 25, deduplicated fonts/static assets, on-demand FFDetr model, Ghostscript, QPDF, Tesseract OCR, and OCRmyPDF" \
      org.opencontainers.image.source="https://github.com/MurkBRA/murktipi-app-store" \
      org.opencontainers.image.url="https://www.stirlingpdf.com" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.version="${STIRLING_VERSION}"

EXPOSE 8080/tcp
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=15s --start-period=120s --retries=5 \
    CMD ["python3", "-c", "import os, sys, urllib.request; p = os.environ.get('SYSTEM_ROOTURIPATH', '').rstrip('/'); sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:8080{p}/api/v1/info/status', timeout=8).status == 200 else 1)"]

ENTRYPOINT ["tini", "--", "/scripts/init.sh"]
CMD []
