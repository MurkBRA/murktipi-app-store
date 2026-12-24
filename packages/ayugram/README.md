# AyuGram no navegador (Slim Selkies 2.3.1)

AyuGram Desktop 7.2.9 rodando no navegador via **Arch Linux slim + Selkies 2.3.1 + supervisor Go** (`ayugram-supervisor`). Substitui a imagem legada baseada em `linuxserver/webtop:arch-xfce` por um build enxuto sem `s6-overlay`/XFCE/dind.

## Pré-requisitos

```bash
# 1. CPU x86_64 com AVX2 (o pacote CachyOS é x86-64-v3):
grep -m1 -o avx2 /proc/cpuinfo

# 2. Arquitetura suportada: linux/amd64
uname -m
```

## Build local

```bash
docker build -t ayugram:local packages/ayugram
docker run -d --name ayugram --shm-size=1g \
  -p 3000:3000 -p 3001:3001 \
  -e PASSWORD=troque-esta-senha \
  -v ayugram-config:/config \
  ayugram:local
```

Acesse `https://<host>:3001` (HTTPS é obrigatório para WebCodecs fora de `localhost`).

## Recursos e otimizações aplicados

- **Multi-stage build** (`golang:1.27-alpine` + `debian:trixie-slim` para Selkies + `archlinux:latest` para o runtime).
- **Selkies 2.3.1** com SHA256 verificado (inclui fragmentação `0x09`, controle de congestionamento e correção de retenção de memória `mmap`).
- **Aceleração de GPU:** pacotes VA-API/Vulkan/NVIDIA EGL (`mesa`, `libva`, `intel-media-driver`, `libva-intel-driver`, `vulkan-intel`, `vulkan-radeon`, `egl-gbm`, `egl-wayland`, `libva-utils`) e concessão automática de grupos suplementares para `/dev/dri/*` no supervisor.
- **Supervisor Go como PID 1 (`ayugram-supervisor`):** drop de privilégios para `65532:65532` via `setpriv`, **reaper de processos zumbis sem race condition** (`SIGCHLD` + `syscall.Wait4(-1, WNOHANG)`), encerramento limpo por `SIGTERM` e `-healthcheck` embutido.
- **Por que `archlinux:latest` não usa digest fixo:** Arch Linux é *rolling release* e remove snapshots antigos dos mirrors; `pacman -Syu` falharia ao fixar um digest desatualizado. O binário do AyuGram e o bundle do Selkies são fixados por versão e SHA256.
- **Cursor Adwaita e fontes preservados**; `curl` é removido no mesmo `RUN` caso não pré-instalado.

## Atualizar o AyuGram

Atualize `ARG AYAGRAM_VERSION`, `AYAGRAM_PKG_URL` e `AYAGRAM_PKG_SHA256` em `packages/ayugram/Dockerfile` usando os metadados de `ayugram-desktop-bin` no AUR (`https://aur.archlinux.org/packages/ayugram-desktop-bin`).

## Avisos

- O binário é pré-compilado pelo CachyOS e distribuído via AUR (`ayugram-desktop-bin`), não mantido oficialmente pelo projeto AyuGram.
- Não exponha as portas `3000`/`3001` diretamente para a internet sem reverse proxy e `PASSWORD`.
