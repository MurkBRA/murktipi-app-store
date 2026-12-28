# Guia de Otimização de Imagens Docker

> Documento para instruir uma IA (ou pessoa) a produzir imagens Docker **mínimas, reprodutíveis, seguras e rápidas de parar**.
> Baseado em práticas aplicadas e medidas neste repositório (`murktipi-app-store`):
>
> | Imagem | Antes | Depois (`amd64` / `arm64`) | Redução (`amd64`) |
> |---|---|---|---|
> | `pic-smaller` | 85,12 MiB | **6,70 / 6,46 MiB**³ | -92,1% |
> | `email-oauth2-proxy-ui` | — | **3,60 / 3,29 MiB** | `FROM scratch` |
> | `camoufox` | 215,44 MiB | **187,20 / 183,96 MiB** | -13,1% |
> | `zendriver` | 306,94 MiB | **297,66 / 298,72 MiB**⁴ | -3,0% |
> | `spiral-pool-dashboard` | 57,43 MiB | **42,58 / 44,42 MiB**⁴ | -25,9% |
> | `spiral-pool-stratum` | 76,79 MiB | **62,86 / 61,73 MiB**⁴ | -18,1% |
> | `brave` (vs `lscr.io/linuxserver/brave`) | 718,69 MiB | **453,22 / 434,36 MiB**¹ | -36,9% |
> | `stirling-pdf` (vs `stirlingtools/stirling-pdf:3.6.3`) | 666,7 MiB | **460,69 / 455,71 MiB**² | -30,9% |
>
> Tamanhos medidos no GHCR (soma de `layers[].size`, camadas comprimidas).
> ¹ Com stack GPU VA-API/Vulkan/NVIDIA EGL + fontes Noto + Selkies `2.3.1` (~1,75 GB descomprimido vs ~2,90 GB do `lscr.io/linuxserver/brave`).
> ² Medido após substituir `unpaper` do apt por build estático mínimo (`860 KB`, eliminando 66 pacotes / `112,5 MiB`) e manter apenas `.br` pré-comprimidos (sem `.gz` duplicados) + `text/javascript` dinâmico (PR #31). Pré-PR #31 com `.br` + `.gz` era `539,86 MiB`; sem nenhum pré-comprimido (mas com bug de JS cru) era `474,9 MiB`.
> ³ Inclui `+0,05 MiB` da compressão dinâmica `gzip` para `.mjs`/`.css`/`.wasm` adicionada no PR #32 (`6,65` → `6,70 MiB` em `amd64`).
> ⁴ Tamanhos publicados no GHCR após o PR #32 (`dbus-x11` + poda desktop no `zendriver`; multi-stage/strip/sem `curl` e `pip` no `spiral-pool-dashboard`; extração de `pg_isready`/`psql` sem Perl 5.40 no `spiral-pool-stratum`).

---

## 0. Instruções para a IA executora

1. **Meça antes de mudar — e compare a métrica certa.**
   - **Comprimido no registry (download real):** soma de `layers[].size` no manifest GHCR (única comparação *apples-to-apples* entre arquiteturas).
   - **Camadas / `docker history`:** mostra exatamente qual `RUN` ou `COPY` inflou a imagem.
   - **Cuidado com `docker image inspect '{{.Size}}'` e `docker images`:** com containerd/Docker Desktop, `DISK USAGE` soma o content store comprimido **mais** as camadas descomprimidas em disco (ex.: `stirling-pdf` mostrou `1.55GB` local vs `539,86 MiB` comprimidos no GHCR), e runners diferentes (`ubuntu-latest` vs `ubuntu-24.04-arm`) podem reportar tamanhos comprimidos vs descomprimidos.
   - **Cuidado com `dpkg-query Installed-Size`:** ele reflete o tamanho *antes* de `rm -rf`. Sempre confirme o espaço real em disco com `du -sh` (ex.: `gnupg-l10n` listava `4,9 MiB` no `dpkg-query`, mas ocupava apenas `4 KB` após `rm -rf /usr/share/locale/*`).
2. **Entenda o que o app realmente precisa em runtime** (binários, libs `.so`, dados, fontes, cursores, locales, certificados). Use `ldd`, `strace -f -e trace=file`, `apt-get -s purge --auto-remove <pacote>` ou o próprio log de erro do app.
3. **Audite nativos e bibliotecas duplicadas dentro de pacotes de linguagem** (JARs em `/app/lib/*.jar` carregando `.dll`/`.dylib`/`.so` de outras arquiteturas; wheels Python `*.libs` duplicando `libqpdf`/`libfreetype`/`libjpeg`).
4. **Aplique as regras abaixo na ordem**, rebuild, **meça de novo** e **rode smoke tests**. Nunca declare redução sem número medido.
5. **Toda remoção é uma hipótese**: valide com teste funcional real (não só "o container subiu") — inclusive compressão HTTP em `.js`/`.css` e execução real dos binários recompilados.
6. Prefira imagem oficial upstream se ela já for enxuta; só crie imagem própria quando houver ganho mensurável.

---

## 1. Fundamentos (por que a imagem fica grande)

- **Camadas só adicionam.** Arquivo criado num `RUN` e apagado em outro continua ocupando espaço (e pode vazar segredos). → *Crie e limpe no mesmo `RUN`*, ou use multi-stage.
- **Cache de cima para baixo.** Mudou uma linha, ela e todas abaixo são refeitas. → *Coisas estáveis e lentas no topo, código no fim.*
- **O contexto de build vai inteiro para o daemon.** → *`.dockerignore` deny-by-default.*

---

## 2. Checklist de otimização (em ordem de impacto)

### 2.1 Multi-stage build (maior ganho)
- Estágio **builder**: compiladores, `pip`, `npm`, `binutils`, downloads, testes.
- Estágio **runtime**: só o artefato final + libs estritamente necessárias.
- Copie apenas o necessário: `COPY --from=builder /out/app /app`.

### 2.2 Escolha da base de runtime (do menor para o maior)
| Base | Quando usar |
|---|---|
| `scratch` | Binário estático (Go `CGO_ENABLED=0`, Rust musl). Copie `ca-certificates.crt` se fizer HTTPS. |
| `gcr.io/distroless/static` / `base` / `cc` | Binário que precisa de glibc/libstdc++, sem shell. |
| `alpine` | Pequena, mas musl pode quebrar binários glibc (Chromium, Firefox, wheels Python). |
| `debian:<ver>-slim` | Apps com muitas libs glibc (navegadores, GTK, Python com extensões C). |
| `python:3.x-slim` / `node:x-slim` | Quando precisa do runtime da linguagem. |

> **Truque:** frontend estático (Next.js `output: export`, Vite, etc.) → build no Node, servir com um servidor Go estático em `FROM scratch` (caso `pic-smaller`: 85 → 6,6 MiB).

### 2.3 Fixar versões e digests (reprodutibilidade)
- Base por digest: `FROM debian:trixie-slim@sha256:<digest>`.
- Versão do app: `ARG APP_VERSION=1.2.3` (nunca `latest`).
- Dependências travadas: `requirements.txt` com `==`, `package-lock.json`, `go.sum`.
- Downloads externos verificados: `echo "<sha256>  file.tar.gz" | sha256sum -c -`.
- Exceção para bases *rolling release* (ex.: `archlinux:latest` em `packages/ayugram`): mirrors removem snapshots antigos e `pacman -Syu` quebra com digest antigo. Nesses casos, mantenha versão + SHA256 fixos nos pacotes baixados e no bundle do Selkies.
- Atualização automática: **Dependabot** (`package-ecosystem: docker`) ou **Renovate**.

### 2.4 `.dockerignore` deny-by-default
```text
*
!requirements.txt
!main.py
!src/
```
> Cada arquivo local importado pelo app (`utils.py`, `config.py`, templates, estáticos) precisa de uma linha `!arquivo` **e** de um `COPY`. Erro típico de esquecer: `"/requirements.txt": not found` ou `ModuleNotFoundError` em runtime.

### 2.5 Ordem das instruções (cache)
1. Pacotes do SO (mudam raramente).
2. Manifesto de dependências (`go.mod`, `requirements.txt`, `package*.json`) → instalar deps.
3. Downloads grandes (navegadores, modelos).
4. Código da aplicação (**por último**).

### 2.6 APT / gerenciador de pacotes
```dockerfile
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends pkg1 pkg2 \
 && rm -rf /var/lib/apt/lists/* /var/cache/apt/* /var/cache/debconf/* /var/log/apt/* /var/log/dpkg.log
```
- Sempre `--no-install-recommends`.
- `DEBIAN_FRONTEND` **inline**, não em `ENV` do runtime.
- Debian Trixie: use nomes `t64` explícitos (`libasound2t64`, `libgtk-3-0t64`, `libcurl4t64`...) para resolver dependências virtuais.
- Para HTTPS em repositório de terceiros, instale `ca-certificates` antes de adicionar o repo.
- **Evite systemd por tabela:** em imagens GTK/Chromium, `dbus-x11` satisfaz `dbus-session-bus` sem puxar `dbus-user-session` + `systemd` (~16–20 MiB e grande superfície de CVEs — aplicado em `camoufox`, `brave` e `zendriver`).
- **Audite dependências transitivas ocultas com `apt-get -s purge --auto-remove <pkg>`:** pacotes pequenos frequentemente arrastam dezenas de MB inúteis. Exemplos reais deste repositório:
  - **`unpaper` (Debian Trixie)** puxou **66 pacotes exclusivos de vídeo/áudio (`112,5 MiB`)** (`libx265-215`, `libavcodec61`, `libcodec2-1.2`, `libsvtav1enc2`, `librsvg2-2`, `libaom3`, `libvpx9`, etc.) apenas para limpar páginas P&B escaneadas no OCRmyPDF. **Solução:** stage `unpaper-build` compilando `unpaper 7.0.0` contra um `FFmpeg 7.1.6` estático mínimo (`--disable-everything --disable-asm`, `pbm/pgm/ppm/pam/png/bmp/tiff` + `image2` + `file` + `zlib`) → binário final de **`860 KB` (`amd64`) / `900 KB` (`arm64`)** ligado só a `libz`, `libm` e `libc`.
  - **`postgresql-client` (Debian Trixie)** puxou **`48,1 MiB` de Perl completo** (`libperl5.40` + `perl-modules-5.40`) só por causa do wrapper Perl `pg_wrapper`, enquanto os binários C reais (`pg_isready`, `psql`) em `/usr/lib/postgresql/*/bin/` só dependem de `libpq5` (e `libreadline8t64` para `psql`). **Solução:** copiar apenas os binários C de um stage builder e instalar só `libpq5` (+ `libreadline8t64` se `psql` for necessário) no runtime.

### 2.7 Limpeza agressiva (no builder ou no mesmo `RUN`)
- Python: remover `pip*`, `ensurepip`, `idlelib`, `tkinter`, `lib2to3`, `pydoc_data`, `test/`, `tests/`, `__pycache__`, `*.pyc`, `*.pyi`; `numpy/f2py`, `numpy/_core/include`, `numpy/testing`.
- Node/Playwright: `playwright/driver/package/lib/vite` (UI do trace viewer), `types/`.
- ELF: `strip --strip-unneeded` em `.so` e binários (instale `binutils` só no builder; para arm64 use `aarch64-linux-gnu-strip`).
- Docs: `/usr/share/doc/*`, `/usr/share/man/*`, `/usr/share/bash-completion`, `/usr/share/gtk-3.0/emoji`.

> ⚠️ **Lições aprendidas (não remova sem testar):**
> - `/usr/share/icons/Adwaita/cursors` → em apps com streaming de desktop (Selkies/Wayland) o **cursor do mouse some**.
> - Locales do app (`/opt/brave.com/brave/locales/*.pak`) → remove idiomas da UI.
> - `ca-certificates.crt` → HTTPS quebra em `scratch`.
> - Fontes (`fonts-*`) → mudam renderização e *fingerprint* de navegador.

### 2.8 Ferramentas de build fora do runtime
- `--platform=$BUILDPLATFORM` + `TARGETOS/TARGETARCH` para **cross-compile nativo** (Go/Rust) sem QEMU.
- Downloads (curl, tar) acontecem no builder; runtime não precisa de `curl`.

### 2.9 Cache do BuildKit (build mais rápido, imagem igual)
No cache de APT, remova antes o `docker-clean` da imagem Debian, senão os `.deb` são apagados e o cache fica vazio:
```dockerfile
RUN rm -f /etc/apt/apt.conf.d/docker-clean \
 && echo 'Binary::apt::APT::Keep-Downloaded-Packages "true";' > /etc/apt/apt.conf.d/keep-cache
```
Faça isso **só no estágio builder**: a imagem final precisa do `docker-clean` e não deve guardar `.deb`.
```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
RUN --mount=type=cache,target=/root/.cache/go-build go build ...
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked apt-get update && apt-get install ...
```
> Requer **BuildKit/buildx**. Sem ele (`the --mount option requires BuildKit`): instale `docker-buildx-plugin` (docker-ce) ou `docker-buildx` (docker.io), ou remova os `--mount` e use `--no-cache-dir`. `COPY --chmod`, `COPY --link` e `RUN --mount=type=secret` também exigem BuildKit.

- `COPY --link` desacopla a camada da anterior: trocar a base não invalida camadas copiadas. Útil em `COPY --from=builder` grandes.

### 2.11 Scripts de shell e quebras de linha (CRLF)
- Scripts editados no Windows com CRLF falham no container com `/bin/sh^M: not found`.
- Prevenção: `.gitattributes` com `*.sh text eol=lf` (e para scripts sem extensão, liste o caminho). Rede de segurança no Dockerfile: `sed -i 's/\r$//' /usr/local/bin/script`.

### 2.12 Metadados e lint
- Labels OCI: `org.opencontainers.image.source`, `.version`, `.revision`, `.licenses` (o `docker/metadata-action` gera automaticamente).
- Lint: `docker build --check` (checagens nativas) e **hadolint**.

### 2.13 Compressão das camadas (opcional)
- `--output type=image,compression=zstd,force-compression=true` reduz o download e acelera o pull. Exige Docker ou containerd recente no host que vai baixar; mantenha gzip se precisar de compatibilidade ampla.

### 2.14 Compressão HTTP de assets estáticos (armadilha `.br`/`.gz` e `text/javascript`)
Nunca apague arquivos pré-comprimidos (`.br`/`.gz`) assumindo "o servidor comprime dinamicamente" **sem validar os MIME types e testar um `.js` real**:
- **Caso real (`stirling-pdf`):** o `application.properties` upstream listava `application/javascript` em `server.compression.mime-types`, **mas omitia `text/javascript`** — o `Content-Type` que o Jetty realmente envia para bundles `.js`. Ao apagar `.br`/`.gz`, o CI só testava `Content-Encoding: gzip` em `/` (`text/html`), deixando passar **todos os `.js` sem compressão** (`1,92 MB` vs `0,50 MB` no carregamento inicial — **3,8× mais bytes**!) e CSS sofrendo compressão `gzip` por requisição (2,6–3,1× mais lento que `.br` pré-comprimido).
- **Regra de ouro (menor imagem + máxima velocidade):**
  1. **Se o build gerar `.br` e `.gz`:** preserve **apenas `.br`** (Brotli zero-CPU, menor que gzip) e **remova os `.gz` duplicados** (no `stirling-pdf`, economizou **35,8 MiB**).
  2. **Sempre inclua `text/javascript`** (além de `application/javascript`, `text/css`, `application/json`, `application/wasm`, `image/svg+xml`) na configuração de compressão dinâmica do servidor (`server.compression.mime-types`, `gzip_types` do Nginx ou middleware `compress/gzip` em Go) para cobrir clientes só-`gzip` e assets sem variante pré-comprimida.
  3. **No servidor Go estático em `FROM scratch` (ex.: `pic-smaller`):** registre MIME types explícitos (`text/javascript`, `application/wasm`, etc.) **e** adicione compressão `gzip` com `Vary: Accept-Encoding` para não servir bundles JS/CSS/WASM crus.
  4. **No CI:** extraia os paths reais `index-*.js` e `index-*.css` do `index.html` e valide `Content-Encoding: br` (com `Accept-Encoding: br, gzip`) **e** `Content-Encoding: gzip` (com `Accept-Encoding: gzip`).

### 2.10 Segredos
- **Nunca** em `ARG`/`ENV`/`COPY` (ficam no histórico).
- Use secret mount: `RUN --mount=type=secret,id=GITHUB_TOKEN,required=false ...` e `docker build --secret id=GITHUB_TOKEN,env=GITHUB_TOKEN`.
- Se vazou numa imagem publicada: **rotacione a credencial**.

---

## 3. Segurança e execução

### 3.1 Não rodar como root
- `USER 65532:65532` (UID padrão distroless "nonroot"). Em `scratch`, use UID numérico.
- Arquivos que o app **escreve em runtime** precisam pertencer ao usuário — use `COPY --chown=65532:65532` (**não** `RUN chown -R`, que duplica a camada).
- Descubra onde o app escreve: o erro `Permission denied: '<caminho>'` aponta o diretório. Exemplos reais:
  - `camoufox` grava `fontconfig/` dentro da pasta de instalação → `COPY --chown` em `/opt/cache/camoufox`.
  - `playwright_captcha` grava scripts dentro de `site-packages/.../addon/scripts` → `COPY --chown` do venv (ou só desse subdiretório), ou redirecionar a escrita para um diretório gravável.
- Quando o volume montado vem como root (ex.: `/config`), use um **supervisor** que faz `chown` e depois `setpriv --reuid=65532 --regid=65532 --clear-groups` (ver `packages/brave/priv_linux.go`).

### 3.2 Processos filhos e zumbis (reaper sem race condition / init)
Todo container cujo PID 1 inicia subprocessos (navegadores, `Xvfb`, `cupsd`, `nginx`, workers) **precisa** recolher filhos órfãos (`<defunct>` / estado `Z`) que são reparentados para o PID 1. Nunca deixe isso para `cmd.Wait()` isolado:

- **Supervisor Go como PID 1 (ex.: `brave`, `ayugram`, `mobility-print`):**
  - **Não** envolva com `tini`/`init: true` se o CI exige `PID1_UID=65532` (o `tini` ficaria como PID 1 com UID `0`).
  - Registre `SIGCHLD` **antes** de `cmd.Start()` e centralize toda a colheita em **um único loop** `syscall.Wait4(-1, &ws, syscall.WNOHANG, nil)` (ver `registerSigChld`/`waitAndReapChildren` em `packages/brave/priv_linux.go` e `startMultiChildWaiter` em `packages/mobility-print/priv_linux.go`).
  - **Nunca** chame `cmd.Wait()` em paralelo com `Wait4(-1, ...)` — isso cria *race condition* e pode roubar o exit code do filho monitorado.
- **Supervisor Python como PID 1 (ex.: `camoufox`, `seleniumbase`, `zendriver`):**
  - Use um reaper `SIGCHLD` baseado em `/proc/<pid>/stat` + `os.waitpid(pid, os.WNOHANG)` (não `waitid(P_ALL, WNOWAIT)`, que pode sofrer *starvation* atrás de um zumbi rastreado) ignorando `tracked_pids`, respeitando contexto `spawning()` e *grace period* (ex.: `2s`). Funciona de forma idêntica em **Debian glibc** e **Alpine musl**, sem interferir em `Popen.poll()`/`wait()` ou `asyncio`.
- **Quando o PID 1 é trocado via `exec` para um runtime que não colhe zumbis (ex.: `termix` → `node`):**
  - Ative `init: true` no `docker-compose.yml` (`--init` no `docker run` do CI), preservando `cap_drop`/`security_opt` e UID não-root nos serviços internos.
- **Containers de processo único sem filhos (ex.: `pic-smaller`, `email-oauth2-proxy-ui`):** não precisam de reaper nem de `init: true`.

### 3.3 Encerramento limpo (SIGTERM)
- `CMD`/`ENTRYPOINT` em **formato exec** (`["bin","arg"]`), nunca shell form.
- `STOPSIGNAL SIGTERM`.
- O processo PID 1 deve propagar o sinal ao grupo de processos e sair em segundos (teste: `docker stop` < 8 s e exit code 0).
- Uvicorn: `--timeout-graceful-shutdown 5`.

### 3.4 Healthcheck em formato exec
- Prefira um flag no próprio binário (`app -healthcheck`) — não precisa de `curl` na imagem. O flag precisa existir no código (ver `runHealthcheck` em `packages/brave/main.go`).
- Aponte para uma rota que existe de verdade (`/health`). `/docs` do FastAPI some se `docs_url=None`.
- Apps com download ou bootstrap lento: aumente `--start-period` (o camoufox usa `300s`).
- Python: `CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]`.

### 3.5 Hardening no compose (quando o app permitir)
```yaml
read_only: true
tmpfs: [/tmp]
cap_drop: [ALL]
security_opt: [no-new-privileges:true]
```
- Teste um item de cada vez. Navegadores precisam de diretórios graváveis (`/tmp`, `$HOME`, perfil) e, para o sandbox nativo, de `seccomp:unconfined`. Nesse caso troque `no-new-privileges` pela detecção de sandbox descrita em 3.6.
- Supervisores que fazem `chown` e `setpriv` como root no boot precisam de `CHOWN`, `SETUID`, `SETGID` e `DAC_OVERRIDE`; não use `cap_drop: ALL` neles.

### 3.6 Navegadores e streaming desktop em container
- `shm_size: "${SHM_SIZE:-1gb}"` no compose (Chromium/Firefox travam com 64 MB).
- **Limite de memória obrigatório:** defina `mem_limit: "${MEM_LIMIT:-2g}"` e `memswap_limit: "${MEM_LIMIT:-2g}"` (com `MEM_LIMIT` opcional no `config.json`) para evitar que abas/streams vazem ou esgotem a RAM do host.
- Sandbox do Chromium: em containers não-root com `security_opt: [seccomp:unconfined]`, passe `--no-sandbox` explicitamente no wrapper do navegador.
- **Streaming desktop com Selkies:** fixe **`SELKIES_VERSION >= 2.3.1`** (inclui fragmentação `0x09`, controle de congestionamento e correção de retenção de memória `mmap` da glibc).
  - Instale stack GPU completa com guard de arquitetura (`amd64`-only para drivers Intel `iHD`/`i965`):
    - Debian: `libva2`, `libva-drm2`, `libva-wayland2`, `libva-x11-2`, `mesa-va-drivers`, `mesa-vulkan-drivers`, `libnvidia-egl-gbm1`, `libnvidia-egl-wayland1`, `vainfo` (+ `intel-media-va-driver-non-free`, `i965-va-driver-shaders` em `amd64`).
    - Arch: `libva`, `mesa`, `vulkan-icd-loader`, `vulkan-intel`, `vulkan-radeon`, `intel-media-driver`, `libva-intel-driver`, `egl-gbm`, `egl-wayland`, `libva-utils`.
  - Exponha `NVIDIA_DRIVER_CAPABILITIES=all`, conceda `g+rw` e grupos suplementares de `/dev/dri/*` via `setpriv --groups=` (`prepareDeviceAccess` em `priv_linux.go`) e configure `SELKIES_ENABLE_DUAL_MODE=false` quando não houver TURN/STUN/WebRTC configurado, `SELKIES_COMMAND_ENABLED=true` e `SELKIES_APP_LOGS=false`.
- Streaming WebCodecs (Selkies/KasmVNC) exige **HTTPS** (Secure Context) fora de `localhost`.
- Inclua `tzdata` e `locales` (com `localedef`) se o usuário configurar `TZ`/`LC_ALL`.
- Mantenha um tema de cursor (`Adwaita` + `/usr/share/icons/default/index.theme` + `XCURSOR_THEME`) em qualquer imagem com streaming de desktop.

### 3.7 Integração com Runtipi (específico deste repositório)
- App que serve HTTPS próprio: `"https": true` no `config.json`, `internal_port` apontando para a porta HTTPS e labels do Traefik `loadbalancer.server.scheme: https` + `loadbalancer.serverstransport: insecuretransport@file`.
- Toda mudança no app ou na imagem com a **mesma tag**: incremente `tipi_version` para o Runtipi oferecer o Update e baixar a imagem nova. Sem isso, basta um `docker compose pull` manual.
- Use tag de versão (`1.2.3`), nunca `latest`, alinhada entre `config.json`, `docker-compose.yml` e o workflow.

### 3.8 Performance de inicialização (JVM, `mem_limit` e healthcheck)
- **Heap inicial vs `mem_limit`:** imagens Java com `-XX:InitialRAMPercentage=2` escalam muito conforme o limite do container — com `mem_limit: 4g` o heap inicial cai para **~82 MB** (vs **~642 MB** sem limite num host de 32 GB), gerando mais ciclos de GC no boot do Spring Boot. Se o cold start ficar sensível, ajuste `JAVA_CUSTOM_OPTS` (ex.: `-XX:InitialRAMPercentage=10`).
- **Warmup vs regime estável:** meça o primeiro request (`/api/v1/info/status`) separado dos subsequentes (`100 ms` frio vs `14–20 ms` quente na JVM) para não confundir JIT warmup com lentidão de rede ou asset.
- **Caches AOT (Project Leyden):** ativar `STIRLING_AOT_ENABLE=true` acelera reinícios *subsequentes*, mas torna o *primeiro* boot mais pesado enquanto treina o cache em `/configs`.
- **Healthcheck:** `interval: 30s` e `start_period: 120s` atrasam a transição para *healthy* no orquestrador mesmo após o app já responder HTTP `200`; use intervalos menores quando a sonda for barata.

---

## 4. Verificação obrigatória (CI)

Pipeline mínimo (ver `.github/workflows/docker-*.yml`). Rode o smoke test **com a configuração real de produção** (mesmo `USER`, mesmas variáveis, `--security-opt`, `--shm-size`) — os erros `Permission denied` deste projeto só apareciam assim:
1. Testes unitários do código (ex.: `go test ./...`).
2. Build local `linux/amd64` com `load: true`.
3. **Relatório de tamanho** no `$GITHUB_STEP_SUMMARY`.
4. **Smoke tests de runtime**:
   - ferramentas e libs indesejadas ausentes (`! command -v git python3 systemctl curl ...`, `! find /usr/lib -name 'libavcodec.so*' -o -name 'libx265.so*' | grep -q .`, `! find /usr/lib -name 'libperl.so*' | grep -q .`);
   - arquivos essenciais presentes (certificados, cursores, locales, `.br` quando aplicável);
   - HTTP/HTTPS respondem `200`; healthcheck retorna `0`;
   - **compressão HTTP validada nos bundles reais** (`index-*.js` e `index-*.css` extraídos do `index.html`, testando `Accept-Encoding: br, gzip` → `br` e `Accept-Encoding: gzip` → `gzip`, nunca só `/`);
   - PID 1 com UID `65532` (ou não-root aplicável);
   - **`ZOMBIE_COUNT=0`** em toda imagem multiprocesso (`awk '$3=="Z"{c++} END{print c+0}' /proc/[0-9]*/stat` ou `ps -eo stat`);
   - `docker stop` < 8 s com exit code `0`;
   - **teste funcional real** do endpoint principal e de qualquer binário substituído/compilado (ex.: `ocrmypdf --clean --deskew` para `unpaper` mínimo, `pg_isready` + conexão real ao Postgres sem `postgresql-client`/Perl).
   - **Cuidado com `set -euo pipefail` + `grep -q`:** nunca faça `cmd | grep -q` (ou `-iq`/`-qw`) sob `pipefail`, pois `grep -q` fecha o pipe cedo e gera `SIGPIPE` (exit `141`). Capture a saída em variável e teste com here-string (`OUT=$(cmd); grep -q "pat" <<< "$OUT"`).
5. **Trivy** (`aquasecurity/trivy-action`) — `CRITICAL,HIGH`.
6. Push multi-arch (`linux/amd64,linux/arm64`) com `provenance: mode=max` e `sbom: true`. Para Go/Rust, cross-compile com `$BUILDPLATFORM`; só use QEMU quando o estágio final precisar executar `apt-get` ou binários da arquitetura alvo.
7. `schedule` semanal para reconstruir com patches de segurança.

Medição rápida: `docker buildx imagetools inspect ghcr.io/OWNER/IMG:TAG` (mostra os digests por plataforma) e `dive ghcr.io/OWNER/IMG:TAG` (mostra os arquivos de cada camada).

Medição do tamanho comprimido no GHCR (PowerShell):
```powershell
$tok = (Invoke-RestMethod "https://ghcr.io/token?service=ghcr.io&scope=repository:OWNER/IMG:pull").token
$h = @{ Authorization = "Bearer $tok"; Accept = "application/vnd.oci.image.index.v1+json" }
$idx = Invoke-RestMethod "https://ghcr.io/v2/OWNER/IMG/manifests/TAG" -Headers $h
foreach ($m in $idx.manifests | ? { $_.platform.os -eq 'linux' }) {
  $mf = Invoke-RestMethod "https://ghcr.io/v2/OWNER/IMG/manifests/$($m.digest)" -Headers @{ Authorization="Bearer $tok"; Accept="application/vnd.oci.image.manifest.v1+json" }
  "{0}: {1:N2} MiB" -f $m.platform.architecture, (($mf.layers | measure size -Sum).Sum/1MB)
}
```

---

## 5. Template de referência (Python + navegador)

> Requer BuildKit (usa `--mount`). A lista de bibliotecas do runtime está **abreviada**; use a lista completa que o seu navegador exige (veja `packages/camoufox/Dockerfile`). O `--chown` no venv é necessário porque `playwright_captcha` grava arquivos dentro do `site-packages`.

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm@sha256:<digest> AS builder
ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 XDG_CACHE_HOME=/opt/cache
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends binutils \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m venv /opt/venv && /opt/venv/bin/pip install --no-compile -r /tmp/requirements.txt
RUN --mount=type=secret,id=GITHUB_TOKEN,required=false \
    if [ -s /run/secrets/GITHUB_TOKEN ]; then export GITHUB_TOKEN="$(cat /run/secrets/GITHUB_TOKEN)"; fi; \
    /opt/venv/bin/python -m camoufox fetch
RUN set -eux; S=/opt/venv/lib/python3.12/site-packages; \
    rm -rf "$S"/pip* /opt/venv/bin/pip* "$S"/playwright/driver/package/lib/vite "$S"/playwright/driver/package/types; \
    find "$S" -type d \( -name tests -o -name __pycache__ \) -prune -exec rm -rf {} +; \
    find "$S" -name '*.so*' -type f -exec strip --strip-unneeded {} + 2>/dev/null || true

FROM python:3.12-slim-bookworm@sha256:<digest> AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/opt/venv/bin:$PATH" XDG_CACHE_HOME=/opt/cache HOME=/home/app
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      libgtk-3-0 libdbus-glib-1-2 libxt6 libasound2 libx11-xcb1 libgbm1 fonts-liberation xvfb \
 && groupadd -g 65532 app && useradd -u 65532 -g 65532 -m -d /home/app -s /usr/sbin/nologin app \
 && rm -rf /usr/share/doc/* /usr/share/man/* /var/lib/apt/lists/* /var/cache/apt/* /var/log/*.log
COPY --from=builder --chown=65532:65532 /opt/venv /opt/venv
COPY --from=builder --chown=65532:65532 /opt/cache/camoufox /opt/cache/camoufox
RUN python -c "import fastapi, uvicorn, camoufox" && command -v Xvfb
WORKDIR /app
COPY --chown=65532:65532 main.py .
USER 65532:65532
EXPOSE 8000
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/docs', timeout=4)"]
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000","--timeout-graceful-shutdown","5"]
```

## 6. Template de referência (Go estático)

> Se o módulo não tiver dependências externas, não existe `go.sum`: use só `COPY go.mod ./`. O `HEALTHCHECK` assume que o binário implementa o flag `-healthcheck`.

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.27-alpine@sha256:<digest> AS builder
ARG TARGETOS TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /out/app .

FROM scratch
COPY --from=builder /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=builder /out/app /app
USER 65532:65532
STOPSIGNAL SIGTERM
HEALTHCHECK CMD ["/app","-healthcheck"]
ENTRYPOINT ["/app"]
```

---

## 7. Referências

**Vídeo base**
- Velum Theory — *Docker Image BEST Practices - From 1.1GB to 8MB*: https://www.youtube.com/watch?v=4EeDdXNdP-A

**Documentação oficial Docker**
- Best practices: https://docs.docker.com/build/building/best-practices/
- Multi-stage builds: https://docs.docker.com/build/building/multi-stage/
- Build secrets: https://docs.docker.com/build/building/secrets/
- Dockerfile reference: https://docs.docker.com/reference/dockerfile/
- Cache / `RUN --mount=type=cache`: https://docs.docker.com/build/cache/optimize/
- BuildKit: https://docs.docker.com/build/buildkit/
- `.dockerignore`: https://docs.docker.com/build/concepts/context/#dockerignore-files
- Multi-platform: https://docs.docker.com/build/building/multi-platform/
- SBOM & provenance attestations: https://docs.docker.com/build/metadata/attestations/

**Imagens base mínimas**
- Distroless: https://github.com/GoogleContainerTools/distroless
- Debian slim: https://hub.docker.com/_/debian
- Python oficial: https://hub.docker.com/_/python

**Atualização e segurança**
- Trivy: https://github.com/aquasecurity/trivy-action
- Docker Scout: https://docs.docker.com/scout/
- Dependabot (docker): https://docs.github.com/en/code-security/dependabot/dependabot-version-updates/configuration-options-for-the-dependabot.yml-file
- Renovate: https://docs.renovatebot.com/docker/

**Ferramentas de análise**
- dive (explorar camadas): https://github.com/wagoodman/dive
- docker-slim / SlimToolkit: https://github.com/slimtoolkit/slim
- hadolint (lint de Dockerfile): https://github.com/hadolint/hadolint
- Build checks: https://docs.docker.com/build/checks/
- tini (init para PID 1): https://github.com/krallin/tini
- Compressão zstd / exporters: https://docs.docker.com/build/exporters/image-registry/
- `COPY --link`: https://docs.docker.com/reference/dockerfile/#copy---link
- Labels OCI: https://github.com/opencontainers/image-spec/blob/main/annotations.md
- Compose (`init`, `read_only`, `cap_drop`, `security_opt`): https://docs.docker.com/reference/compose-file/services/

**Runtipi**
- Documentação: https://runtipi.io/docs
- App store oficial (exemplos com `https: true`): https://github.com/runtipi/runtipi-appstore

**Casos específicos usados neste repo**
- Selkies (streaming WebCodecs): https://github.com/selkies-project/selkies
- LinuxServer baseimage-selkies (referência do que *não* incluir): https://github.com/linuxserver/docker-baseimage-selkies
- Camoufox: https://github.com/daijro/camoufox

**Exemplos neste repositório**
- `packages/pic-smaller/Dockerfile` — static export + Go em `scratch` com compressão `gzip` para JS/CSS/WASM.
- `packages/email-oauth2-proxy-ui/Dockerfile` — Go em `scratch`, cross-compile sem QEMU.
- `packages/camoufox/Dockerfile` — Python slim multi-stage, strip, non-root, `dbus-x11`.
- `packages/zendriver/Dockerfile` — Python 3.15 + Chromium slim, `dbus-x11`, zero systemd/Adwaita.
- `packages/spiral-pool/dashboard/Dockerfile` — Python slim multi-stage, strip, zero `curl`/pip.
- `packages/spiral-pool/stratum/Dockerfile` — Go cross-compile + binários C `pg_isready`/`psql` sem `48 MiB` de Perl.
- `packages/brave/Dockerfile` — navegador + Selkies em `debian:trixie-slim`, supervisor Go.
- `packages/stirling-pdf/Dockerfile` — Debian Trixie + `jlink` JRE 25 + `unpaper 7.0.0` estático mínimo (sem codecs FFmpeg) + `.br` pré-comprimidos e `text/javascript`.
- `.github/workflows/docker-*.yml` — smoke tests, validação de compressão JS/CSS, Trivy, SBOM, multi-arch.
