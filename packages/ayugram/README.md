# AyuGram no navegador (Docker + Webtop)

AyuGram Desktop 7.2.9 rodando dentro de um desktop Linux no navegador, via
LinuxServer Webtop (Arch + XFCE). Não é WebAssembly e não é o Telegram Web:
é o AyuGram de verdade, com modo fantasma e customização, exibido no browser.

## Pré-requisitos (confira no DietPi antes)

```bash
# 1. CPU precisa ter AVX2 (o binário é x86-64-v3). Tem que mostrar `avx2`:
grep -m1 -o avx2 /proc/cpuinfo

# 2. Espaço livre: a imagem tem ~2-3 GB
df -h /

# 3. Arquitetura x86_64 (não funciona em ARM)
uname -m
```

## Subir

O Portainer, no editor web de stack, **não** consegue fazer `build:` a partir
de uma pasta local. O build tem que ser via SSH, uma vez só:

```bash
mkdir -p /home/Docker/AyuGram
# copie Dockerfile e docker-compose.yml desta pasta para /home/Docker/AyuGram
cd /home/Docker/AyuGram
docker compose up -d --build
```

Depois disso, o Portainer passa a enxergar o container `ayugram` normalmente
e dá para gerenciar (start/stop/logs) por lá.

Troque a senha antes de subir: edite `PASSWORD=troque-esta-senha` no
`docker-compose.yml`. Sem senha, qualquer um na sua rede abre o desktop.

## Usar

1. Abra `http://<ip-do-dietpi>:3000` e faça login com usuário `abc` e a senha
   que você definiu.
2. No menu do XFCE, abra **AyuGram Desktop** (ou rode `AyuGram` no terminal
   do desktop).
3. Faça login com seu número do Telegram e o código que chegar no app.

A sessão do Telegram fica salva no volume `ayugram-config`, então sobrevive
a reinícios do container.

## Abrir o AyuGram automaticamente ao entrar no desktop (opcional)

Dentro do desktop do Webtop, abra um terminal e rode:

```bash
mkdir -p ~/.config/autostart
cp /usr/share/applications/com.ayugram.desktop.desktop ~/.config/autostart/
```

## Atualizar o AyuGram

Quando sair versão nova, atualize a URL e o SHA256 no `Dockerfile` com os
valores do pacote `ayugram-desktop-bin` no AUR
(`https://aur.archlinux.org/packages/ayugram-desktop-bin`), depois:

```bash
cd /home/Docker/AyuGram
docker compose up -d --build
```

## Otimizações aplicadas (guia murktipi-app-store)

- Base fixada por digest, versão do AyuGram travada em `ARG` e download com
  SHA256 verificado.
- Tudo num único `RUN` (instala, baixa, verifica, instala, limpa); o `curl`
  é removido no mesmo `RUN` se não já estava na base, então não fica no runtime.
- Labels OCI e `.dockerignore` deny-by-default.
- Cursor e fontes **não** removidos: o streaming de desktop precisa do cursor,
  e fontes mudam o fingerprint do navegador.

O que **não** foi aplicado, de propósito:

- **Multi-stage:** o ganho seria quase zero aqui — o runtime *é* o desktop
  (a base já é o runtime). Separar o download economizaria só o `curl`, que
  já sai no mesmo `RUN`.
- **scratch/distroless/alpine:** app gráfico Qt precisa do desktop completo.
- **`read_only` / `cap_drop: ALL`:** o supervisor s6 do Webtop precisa de
  `CHOWN`/`SETUID`/`SETGID` e de `/config` gravável.
- **`init: true` / tini:** o s6-overlay já é o PID 1 e recolhe zumbis.
- **Healthcheck por flag do binário:** o AyuGram não tem flag de health.
- **Usuário não-root:** já é o usuário `abc` via `PUID`/`PGID` do Webtop.

Medir depois do build (não consegui medir aqui, não tenho Docker neste ambiente):

```bash
docker images ayugram-webtop
docker history ayugram-webtop
```

A imagem continua na casa dos ~2 GB: a base Webtop + Qt6 domina o tamanho.
As otimizações economizam MBs, não o grosso — o ganho real do guia aqui é
reprodutibilidade (digest + versão travada) e não deixar ferramenta de build
no runtime.

## Avisos

- O binário é pré-compilado pelo CachyOS e distribuído via AUR
  (`ayugram-desktop-bin`). O próprio AyuGram avisa que esses binários não
  são mantidos oficialmente por eles. Você vai logar sua conta do Telegram
  nele: é uma decisão de confiança sua. O caminho 100% oficial seria
  compilar do código-fonte, seguindo `docs/building-linux.md` do repositório
  AyuGram/AyuGramDesktop — mas é um build pesado de Qt/C++ (muitas horas,
  bastante RAM e disco).
- Não exponha a porta 3000 para a internet. Use só na LAN, ou por trás do
  seu reverse proxy com autenticação.
- Versões verificadas em 2026-12-10: AyuGram 7.2.9, pacote
  `ayugram-desktop-7.2.9-4-x86_64.pkg.tar.zst` (50,8 MB, SHA256 conferido),
  base `lscr.io/linuxserver/webtop:arch-xfce`.
