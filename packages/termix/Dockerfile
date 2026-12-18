# syntax=docker/dockerfile:1

# =============================================================================
# Stage 1: Native Go cross-compilation of minimal supervisor/healthcheck binary
# Replaces bash entrypoint.sh + gosu + envsubst + groupmod/usermod + node healthcheck.
# =============================================================================
FROM --platform=$BUILDPLATFORM golang:1.27-alpine@sha256:5f45016684b61f62471a0fb44e9f5db16a4583df2cd2897c8e601123415c124d AS supervisor-builder

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src

COPY go.mod ./
COPY main.go priv_linux.go priv_other.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -ldflags="-s -w" -o /out/termix-supervisor .

# =============================================================================
# Stage 2: Fetch and commit-verify pinned Termix upstream source on $BUILDPLATFORM
# =============================================================================
FROM --platform=$BUILDPLATFORM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS source-fetch

ARG TERMIX_VERSION=26.12.1
ARG TERMIX_COMMIT=bdb12c92dc2a078bf26c80ef76eda366845d99e8

RUN apk add --no-cache ca-certificates git

RUN set -eux; \
    git init /src; \
    cd /src; \
    git fetch --depth 1 https://github.com/Termix-SSH/Termix.git "${TERMIX_COMMIT}"; \
    git checkout FETCH_HEAD; \
    ACTUAL_VER="$(sed -n 's/.*"version":[[:space:]]*"\([^"]*\)".*/\1/p' package.json | head -n 1)"; \
    test "${ACTUAL_VER}" = "${TERMIX_VERSION}"; \
    rm -rf /src/.git

# =============================================================================
# Stage 3: Build frontend, frame runtime, backend JS, OpenAPI spec & plugins
# Runs once on $BUILDPLATFORM (avoids QEMU emulation where Vite/Rolldown hangs).
# Separates /out/html from /out/dist/backend and /out/dist/plugins so /app/html
# never ships a second 142 MiB copy of plugins & backend, strips 57 MiB of
# plugin sourcemaps, and drops 43.8 MiB of unused drizzle-kit snapshot JSONs.
# =============================================================================
FROM --platform=$BUILDPLATFORM node:26-slim@sha256:d1bc497dd8ceb2b022365a924f667bca16d1cfe64079911ede70f426a8346818 AS js-builder

ARG PLUGIN_PROFILE=standard

WORKDIR /app

COPY --from=source-fetch /src/package.json /src/package-lock.json /src/.npmrc ./
COPY --from=source-fetch /src/packages/plugin-sdk/package.json ./packages/plugin-sdk/package.json
COPY --from=source-fetch /src/vendor ./vendor
COPY --from=source-fetch /src/scripts/patch-ssh2-agent.cjs /src/scripts/patch-ssh2-sk.cjs /src/scripts/patch-ssh2-write.cjs ./scripts/

RUN --mount=type=cache,target=/root/.npm \
    npm ci --ignore-scripts --no-audit --no-fund \
    && node scripts/patch-ssh2-agent.cjs \
    && node scripts/patch-ssh2-sk.cjs \
    && node scripts/patch-ssh2-write.cjs

COPY --from=source-fetch /src/. .

RUN find public/fonts -name "*.ttf" ! -name "*Regular.ttf" ! -name "*Bold.ttf" ! -name "*Italic.ttf" -delete

RUN --mount=type=cache,target=/app/node_modules/.cache/termix-bundled-plugins \
    TERMIX_RUNTIME_BASE_PATH=true NODE_OPTIONS="--max-old-space-size=3072" npm run build \
    && node scripts/generate-openapi.mjs dist/backend/openapi.json \
    && if [ "${PLUGIN_PROFILE}" != "standard" ]; then node scripts/build-plugins.cjs --profile "${PLUGIN_PROFILE}"; fi

RUN set -eux; \
    mkdir -p /out/dist /out/html /out/packages/plugin-sdk /out/drizzle /out/nginx; \
    mv /app/dist/backend /out/dist/backend; \
    mv /app/dist/plugins /out/dist/plugins; \
    cp -a /app/dist/. /out/html/; \
    rm -f \
        /out/html/icon.icns \
        /out/html/icons/icon.icns \
        /out/html/icon-mac.png \
        /out/html/banner.png \
        /out/html/full-icon.png \
        /out/html/pdf.worker.min.js \
        /out/html/icons/trayTemplate.svg \
        /out/html/icons/trayTemplate.png \
        /out/html/icons/trayTemplate@2x.png; \
    find /out/html /out/dist -type f \( -name '*.map' -o -name '*.d.ts' \) -delete; \
    cp -a /app/packages/plugin-sdk/package.json /out/packages/plugin-sdk/; \
    cp -a /app/packages/plugin-sdk/dist /out/packages/plugin-sdk/; \
    find /out/packages/plugin-sdk/dist -type f \( -name '*.map' -o -name '*.d.ts' -o -name '*.d.ts.map' \) -delete; \
    for dialect in sqlite postgres mysql; do \
        if [ -d "/app/drizzle/${dialect}" ]; then \
            mkdir -p "/out/drizzle/${dialect}/meta"; \
            cp -a /app/drizzle/"${dialect}"/*.sql "/out/drizzle/${dialect}/" 2>/dev/null || true; \
            cp -a /app/drizzle/"${dialect}"/meta/_journal.json "/out/drizzle/${dialect}/meta/"; \
        fi; \
    done; \
    cp -a /app/docker/nginx.conf /out/nginx/nginx.conf.template; \
    cp -a /app/docker/nginx-https.conf /out/nginx/nginx-https.conf.template; \
    cp -a /app/package.json /out/package.json

# =============================================================================
# Stage 4: Download & SHA256-verify OPKSSH binary on $BUILDPLATFORM
# =============================================================================
FROM --platform=$BUILDPLATFORM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS opkssh-downloader

ARG TARGETARCH
ARG OPKSSH_VERSION=v0.19.2
ARG OPKSSH_SHA256_AMD64=e799b780d5477e8d986a2e6784773ebb2451d860dd842d23e271baf88aee2da3
ARG OPKSSH_SHA256_ARM64=4f31e47addec3b0beebef7d5d99d11e2d459b9a8e5298077879b2df34d13aedf

WORKDIR /opkssh

RUN apk add --no-cache ca-certificates curl

RUN set -eux; \
    case "${TARGETARCH}" in \
        amd64) OPKSSH_ARCH=amd64; OPKSSH_SHA256="${OPKSSH_SHA256_AMD64}" ;; \
        arm64) OPKSSH_ARCH=arm64; OPKSSH_SHA256="${OPKSSH_SHA256_ARM64}" ;; \
        *) echo "Unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o "opkssh-linux-${OPKSSH_ARCH}" \
        "https://github.com/openpubkey/opkssh/releases/download/${OPKSSH_VERSION}/opkssh-linux-${OPKSSH_ARCH}"; \
    echo "${OPKSSH_SHA256}  opkssh-linux-${OPKSSH_ARCH}" | sha256sum -c -; \
    chmod 0755 "opkssh-linux-${OPKSSH_ARCH}"; \
    printf '%s' "${OPKSSH_VERSION}" > version.txt

# =============================================================================
# Stage 5: Production Node dependencies compiled natively for Alpine/musl
# Compiles better-sqlite3, prunes dead frontend/desktop/SDK-CLI packages from
# package-lock.json closure, deletes non-target prebuilds/C sources/maps/types,
# and strips /usr/local/bin/node (~23 MiB saved) + native .node/.so modules.
# =============================================================================
FROM node:26-alpine@sha256:df75aada7d777a1df91caffb68473c444bd6c9704280d878e6d66b4f638a58d3 AS native-deps

ARG TARGETARCH

WORKDIR /app

RUN --mount=type=cache,target=/etc/apk/cache \
    apk add python3 py3-setuptools make g++ binutils

COPY --from=source-fetch /src/package.json /src/package-lock.json /src/.npmrc ./
COPY --from=source-fetch /src/packages/plugin-sdk/package.json ./packages/plugin-sdk/package.json
COPY --from=source-fetch /src/vendor ./vendor
COPY --from=source-fetch /src/scripts/patch-ssh2-agent.cjs /src/scripts/patch-ssh2-sk.cjs /src/scripts/patch-ssh2-write.cjs ./scripts/

RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev --ignore-scripts --no-audit --no-fund \
    && node scripts/patch-ssh2-agent.cjs \
    && node scripts/patch-ssh2-sk.cjs \
    && node scripts/patch-ssh2-write.cjs \
    && rm -rf node_modules/better-sqlite3/prebuilds \
    && npm run build-release --prefix node_modules/better-sqlite3 \
    && test -f node_modules/better-sqlite3/build/Release/better_sqlite3.node

# Prune non-runtime npm packages (UI animations, Electron updater, plugin-SDK CLI
# compilers like esbuild/tailwindcss/lightningcss/swagger-jsdoc, desktop node-pty,
# and @types/*) deterministically from package-lock.json, then scrub native bloat.
RUN node -e ' \
const fs = require("node:fs"); \
const path = require("node:path"); \
const pkg = JSON.parse(fs.readFileSync("package.json", "utf8")); \
const sdk = JSON.parse(fs.readFileSync("packages/plugin-sdk/package.json", "utf8")); \
const lock = JSON.parse(fs.readFileSync("package-lock.json", "utf8")); \
const pkgs = lock.packages || {}; \
const skipRoot = new Set(["motion", "electron-updater", "@types/compression", "@types/semver", "@simplewebauthn/browser", "@tanstack/react-virtual", "node-pty"]); \
const skipSdk = new Set(["@deadendjs/swagger-jsdoc", "@tailwindcss/node", "@tailwindcss/oxide", "esbuild", "tailwindcss"]); \
const resolve = (name, cur) => { \
  const parts = cur ? cur.split("/") : []; \
  for (;;) { \
    const cand = (parts.length ? parts.join("/") + "/" : "") + "node_modules/" + name; \
    if (pkgs[cand]) return cand; \
    if (!parts.length) return null; \
    parts.pop(); \
  } \
}; \
const keep = new Set(["node_modules/@termix-ssh/plugin-sdk"]); \
const q = []; \
for (const k of Object.keys(pkg.dependencies || {})) if (!skipRoot.has(k)) { const r = resolve(k, ""); if (r) q.push(r); } \
for (const k of Object.keys(sdk.dependencies || {})) if (!skipSdk.has(k)) { const r = resolve(k, "packages/plugin-sdk"); if (r) q.push(r); } \
while (q.length) { \
  const cur = q.shift(); \
  if (keep.has(cur)) continue; \
  keep.add(cur); \
  const m = pkgs[cur] || {}; \
  for (const dm of ["dependencies", "optionalDependencies"]) { \
    for (const dep of Object.keys(m[dm] || {})) { \
      if (dep.startsWith("@types/") || dep === "undici-types") continue; \
      const r = resolve(dep, cur); \
      if (r && !keep.has(r)) q.push(r); \
    } \
  } \
} \
const toDrop = Object.keys(pkgs).filter((k) => k.startsWith("node_modules/") && !keep.has(k)); \
toDrop.sort((a, b) => b.length - a.length); \
for (const p of toDrop) { \
  if (fs.existsSync(p)) fs.rmSync(p, { recursive: true, force: true }); \
  const parent = path.dirname(p); \
  if (path.basename(parent).startsWith("@") && fs.existsSync(parent) && fs.readdirSync(parent).length === 0) { \
    fs.rmdirSync(parent); \
  } \
} \
console.log("Pruned", toDrop.length, "non-runtime packages; kept", keep.size); \
'

RUN set -eux; \
    case "${TARGETARCH}" in \
        amd64) NODE_ARCH="x64" ;; \
        arm64) NODE_ARCH="arm64" ;; \
        *) echo "Unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    mkdir -p /tmp/bs3-keep; \
    cp -a node_modules/better-sqlite3/build/Release/better_sqlite3.node /tmp/bs3-keep/; \
    rm -rf node_modules/better-sqlite3/deps node_modules/better-sqlite3/src node_modules/better-sqlite3/build; \
    mkdir -p node_modules/better-sqlite3/build/Release; \
    mv /tmp/bs3-keep/better_sqlite3.node node_modules/better-sqlite3/build/Release/; \
    rm -rf /tmp/bs3-keep node_modules/ssh2/lib/protocol/crypto/build node_modules/.bin node_modules/.package-lock.json; \
    if [ -d node_modules/@serialport/bindings-cpp/prebuilds ]; then \
        find node_modules/@serialport/bindings-cpp/prebuilds -mindepth 1 -maxdepth 1 ! -name "linux-${NODE_ARCH}" -exec rm -rf {} +; \
        rm -f node_modules/@serialport/bindings-cpp/prebuilds/"linux-${NODE_ARCH}"/*.glibc.node; \
        rm -rf node_modules/@serialport/bindings-cpp/src; \
    fi; \
    find node_modules -type d \( -name tests -o -name test -o -name __tests__ -o -name docs -o -name example -o -name examples -o -name '@types' \) -prune -exec rm -rf {} +; \
    rm -rf node_modules/moment/min node_modules/moment/src node_modules/moment/dist node_modules/moment-timezone/builds node_modules/js-md4/doc node_modules/xml2js/lib/xml2js.bc.js; \
    find node_modules -type f ! -iname 'licen[cs]e*' ! -iname 'copying*' ! -iname 'notice*' \( \
        -name '*.map' -o -name '*.d.ts' -o -name '*.d.cts' -o -name '*.d.mts' -o -name '*.d.ts.map' \
        -o -name '*.pdb' -o -name '*.exe' -o -name '*.dll' -o -name '*.dylib' \
        -o -name '*.c' -o -name '*.cc' -o -name '*.cpp' -o -name '*.h' -o -name '*.hpp' \
        -o -name '*.o' -o -name '*.a' -o -name '*.md' -o -name '*.markdown' \
        -o -name 'CHANGELOG*' -o -name 'HISTORY*' \
    \) -delete; \
    strip --strip-unneeded /usr/local/bin/node; \
    find node_modules -type f \( -name '*.node' -o -name '*.so*' \) -exec sh -c 'for f in "$@"; do strip --strip-unneeded "$f" 2>/dev/null || true; done' _ {} +

# =============================================================================
# Stage 6: Minimal Alpine 3.23 Runtime (Node 26 + Nginx + Go supervisor)
# Zero npm/npx/corepack/gosu/gettext-base/python3/git/bash bloat; non-root 65532.
# =============================================================================
FROM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS runtime

ARG TERMIX_VERSION=26.12.1
ARG OPKSSH_VERSION=v0.19.2
ARG OPKSSH_SHA256_AMD64=e799b780d5477e8d986a2e6784773ebb2451d860dd842d23e271baf88aee2da3
ARG OPKSSH_SHA256_ARM64=4f31e47addec3b0beebef7d5d99d11e2d459b9a8e5298077879b2df34d13aedf

LABEL org.opencontainers.image.title="Termix (Slim)" \
      org.opencontainers.image.source="https://github.com/MurkBRA/murktipi-app-store" \
      org.opencontainers.image.version="${TERMIX_VERSION}"

ENV DATA_DIR=/app/data \
    TERMIX_FRAME_DIR=/app/html/frame \
    OPKSSH_BUNDLED_DIR=/app/opkssh-bundled \
    OPKSSH_VERSION=${OPKSSH_VERSION} \
    OPKSSH_SHA256_AMD64=${OPKSSH_SHA256_AMD64} \
    OPKSSH_SHA256_ARM64=${OPKSSH_SHA256_ARM64} \
    PORT=8080 \
    NODE_OPTIONS="--max-semi-space-size=2" \
    NODE_ENV=production

WORKDIR /app

RUN set -eux; \
    apk add --no-cache \
        ca-certificates \
        iputils-ping \
        libatomic \
        libgcc \
        libstdc++ \
        nftables \
        nginx \
        openssl \
        tzdata; \
    PING_BIN="$(command -v ping)"; \
    cp "${PING_BIN}" "${PING_BIN}.plain"; \
    chmod 0755 "${PING_BIN}.plain"; \
    mv "${PING_BIN}.plain" "${PING_BIN}"; \
    addgroup -g 65532 -S node; \
    adduser -u 65532 -S -G node -h /home/node -s /sbin/nologin node; \
    mkdir -p /app/data /app/uploads /app/nginx /tmp/nginx /var/lib/nginx/tmp /var/log/nginx /run/nginx; \
    chown -R 65532:65532 /app /tmp/nginx /var/lib/nginx /var/log/nginx /run/nginx; \
    chmod 0755 /app/data /app/uploads /app/nginx /tmp/nginx; \
    rm -rf /usr/share/doc/* /usr/share/man/* /var/cache/apk/* /tmp/*

COPY --from=native-deps --link /usr/local/bin/node /usr/local/bin/node
COPY --from=supervisor-builder --link /out/termix-supervisor /usr/local/bin/termix-supervisor
COPY --from=js-builder --chown=65532:65532 --link /out/nginx /app/nginx
COPY --from=js-builder --chown=65532:65532 --link /out/html /app/html
COPY --from=js-builder --chown=65532:65532 --link /out/dist/backend /app/dist/backend
COPY --from=js-builder --chown=65532:65532 --link /out/dist/plugins /app/dist/plugins
COPY --from=js-builder --chown=65532:65532 --link /out/packages/plugin-sdk /app/packages/plugin-sdk
COPY --from=js-builder --chown=65532:65532 --link /out/drizzle /app/drizzle
COPY --from=js-builder --chown=65532:65532 --link /out/package.json /app/package.json
COPY --from=native-deps --chown=65532:65532 --link /app/node_modules /app/node_modules
COPY --from=opkssh-downloader --chown=65532:65532 --link /opkssh /app/opkssh-bundled

RUN set -eux; \
    ln -sf /usr/local/bin/node /usr/local/bin/nodejs; \
    ln -sf /usr/local/bin/termix-supervisor /usr/local/bin/termix-health; \
    ln -sf /usr/local/bin/termix-supervisor /usr/local/bin/termix-recover; \
    ln -sf /usr/local/bin/termix-supervisor /entrypoint.sh; \
    node --version; \
    node -e ' \
      Promise.all([ \
        import("better-sqlite3"), \
        import("express"), \
        import("ssh2"), \
        import("drizzle-orm"), \
        import("sharp"), \
        import("serialport"), \
        import("pg"), \
        import("mysql2"), \
        import("@sigstore/verify"), \
        import("@termix-ssh/plugin-sdk/backend"), \
        import("@termix-ssh/plugin-sdk/db"), \
      ]).then(async ([{ default: Database }, _e, _s, _d, { default: sharp }]) => { \
        const db = new Database(":memory:"); \
        if (db.prepare("SELECT 1 AS ok").get().ok !== 1) process.exit(1); \
        db.close(); \
        const png = await sharp({ create: { width: 1, height: 1, channels: 3, background: "red" } }).png().toBuffer(); \
        if (!png.length) process.exit(1); \
        console.log("Termix Alpine slim runtime verified OK"); \
      }).catch((err) => { console.error(err); process.exit(1); }); \
    '; \
    test -x /app/opkssh-bundled/opkssh-linux-*; \
    for bin in nginx openssl nft ping termix-supervisor termix-health termix-recover; do \
        command -v "${bin}"; \
    done; \
    ! command -v npm; \
    ! command -v npx; \
    ! command -v python3; \
    ! command -v gosu; \
    ! command -v envsubst; \
    ! command -v git

VOLUME ["/app/data"]

EXPOSE ${PORT}

STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["/usr/local/bin/termix-supervisor", "-healthcheck"]

ENTRYPOINT ["/usr/local/bin/termix-supervisor"]
