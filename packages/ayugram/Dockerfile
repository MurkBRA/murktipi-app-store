# syntax=docker/dockerfile:1
# AyuGram Desktop 7.2.9 no navegador, via LinuxServer Webtop (Arch + XFCE)
#
# Como funciona:
# - Base: lscr.io/linuxserver/webtop:arch-xfce -> desktop Linux completo no navegador
#   (abre em http://<host>:3000, com usuario/senha definidos no compose).
# - AyuGram: binario pre-compilado 7.2.9 do repositorio CachyOS, o mesmo que o
#   pacote AUR `ayugram-desktop-bin` usa como fonte. Nao ha binario Linux
#   oficial do AyuGram nas releases do GitHub, por isso usamos esse prebuilt.
# - O pacman instala o pacote e resolve todas as dependencias (Qt6, ffmpeg...).
#
# Otimizacoes aplicadas (Guia de Otimizacao de Imagens Docker, murktipi-app-store):
# - Base fixada por digest (2.3), versao do app travada em ARG + download com
#   SHA256 verificado (2.3).
# - Tudo num unico RUN: instala, baixa, verifica, instala e limpa (1, 2.6, 2.7).
#   O curl e removido no mesmo RUN se nao ja estava na base, entao nao fica
#   no runtime (2.8). Cache do pacman limpo no mesmo RUN.
# - Labels OCI (2.12) e .dockerignore deny-by-default (2.4).
# - Cursor/Adwaita e fontes NAO removidos (2.7): streaming de desktop precisa
#   do cursor, e fontes mudam o fingerprint do navegador.
# Nao aplicado de proposito (ver README): multi-stage, scratch/distroless,
# read_only/cap_drop ALL, tini e healthcheck por flag do binario.
#
# ATENCAO:
# - O binario usa instrucoes x86-64-v3 (AVX2). Confira no host antes:
#     grep -m1 -o avx2 /proc/cpuinfo
#   Se nao mostrar `avx2`, o AyuGram nao vai abrir. Nesse caso o caminho e
#   compilar do codigo-fonte (guia oficial: docs/building-linux.md).
# - Binario de terceiro (CachyOS, via AUR), nao mantido oficialmente pelo
#   AyuGram. Voce vai logar sua conta do Telegram nele: confie por sua conta.
# - A imagem final continua grande (~2 GB): a base Webtop + Qt6 domina o
#   tamanho. As otimizacoes aqui economizam MBs, nao o grosso.
# - Nao exponha a porta 3000 para a internet sem senha forte.

FROM lscr.io/linuxserver/webtop:arch-xfce@sha256:743a8b08b98a5ab7731015dc88e7b23c4d6190573dae76004ffc35b40aad238f

LABEL org.opencontainers.image.title="AyuGram no navegador (Webtop)"
LABEL org.opencontainers.image.source="https://github.com/AyuGram/AyuGramDesktop"
LABEL org.opencontainers.image.version="7.2.9"
LABEL org.opencontainers.image.licenses="GPL-3.0-or-later"

ARG AYAGRAM_VERSION=7.2.9
ARG AYAGRAM_PKG_URL=https://cdn77.cachyos.org/repo/x86_64/cachyos/ayugram-desktop-${AYAGRAM_VERSION}-4-x86_64.pkg.tar.zst
ARG AYAGRAM_PKG_SHA256=d411231c15ecf2b78dadf839a0f1f93b84c855f0506e51c50babb04b6f4a64a8

RUN set -eux; \
    if pacman -Q curl >/dev/null 2>&1; then CURL_PREINSTALLED=1; fi; \
    pacman -Syu --noconfirm; \
    pacman -S --noconfirm --needed curl; \
    curl -fsSL -o /tmp/ayugram-desktop.pkg.tar.zst "${AYAGRAM_PKG_URL}"; \
    echo "${AYAGRAM_PKG_SHA256}  /tmp/ayugram-desktop.pkg.tar.zst" | sha256sum -c -; \
    pacman -U --noconfirm /tmp/ayugram-desktop.pkg.tar.zst; \
    rm -f /tmp/ayugram-desktop.pkg.tar.zst; \
    if [ -z "${CURL_PREINSTALLED:-}" ]; then pacman -Rns --noconfirm curl; fi; \
    pacman -Scc --noconfirm; \
    test -x /usr/bin/AyuGram
