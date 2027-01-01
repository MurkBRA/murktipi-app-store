# MurkTipi App Store 🏪

[![CI & Anti-Regression Tests](https://github.com/murkbra/murktipi-app-store/actions/workflows/ci.yml/badge.svg)](https://github.com/murkbra/murktipi-app-store/actions/workflows/ci.yml)
[![Tests Passing](https://img.shields.io/badge/tests-80%20passed-brightgreen.svg)](https://github.com/murkbra/murktipi-app-store)
[![Runtipi Schema](https://img.shields.io/badge/runtipi%20schema-v2-blue.svg)](https://runtipi.io)

Repositório customizado de aplicativos (App Store de Usuário) para o **[Runtipi](https://runtipi.io)**, mantido por **[@murkbra](https://github.com/murkbra)**.

---

## 🚀 Como Adicionar esta Loja no seu Runtipi

1. Abra o painel do seu **Runtipi**.
2. Navegue até **Settings** (Configurações) > **App Stores**.
3. Clique em **Add Custom App Store**.
4. Insira a URL do repositório:
   ```text
   https://github.com/murkbra/murktipi-app-store
   ```
5. Clique em salvar. Os novos aplicativos aparecerão imediatamente na sua loja do Runtipi!

---

## 📦 Aplicativos Disponíveis

### 1. 🌀 [Spiral Mining Pool](apps/spiral-pool)
Servidor de pool de mineração solo e multi-moedas com Stratum V1/V2, dashboard administrativo e métricas Prometheus integradas.

- **Modos de Operação:** `single` (moeda dedicada) ou `multi` (múltiplas moedas simultâneas).
- **Algoritmos & Criptomoedas Suportadas:**
  - **SHA-256d:** Bitcoin (BTC), DigiByte (DGB), Litecoin Cash, Namecoin (NMC), Myriadcoin (XMY), Fractal Bitcoin (FBTC), eCash (XEC).
  - **Scrypt:** Litecoin (LTC), Dogecoin (DOGE), PepeCoin (PEP), Catcoin (CAT).
- **Merge Mining:** Suporte a mineração combinada (ex: LTC+DOGE ou BTC+NMC) sem perda de hashrate.
- **Portas Stratum Dinâmicas:** Configurável diretamente no instalador visual do Runtipi.
- **Segurança:** Suporte a Stratum V2 com criptografia ponta a ponta (Noise Protocol).

### 2. 🛡️ [Technitium DNS Server](apps/technitium)
Servidor DNS autoritativo e recursivo de nível corporativo com bloqueio de anúncios e rastreadores em toda a rede (estilo Pi-hole / AdGuard Home) e suporte a protocolos modernos.

- **Configuração Clara & Direta:**
  - `DNS_SERVER_DOMAIN`: Nome de domínio padrão (FQDN) do servidor.
  - `DNS_SERVER_RECURSION`: Política de recursão DNS (Allow, AllowOnlyForPrivateNetworks, Deny, etc.).
  - `DNS_SERVER_ADMIN_PASSWORD`: Senha do painel web administrativo.
- **Portas Suportadas:** Porta 53 (TCP e UDP) para consultas DNS de alto desempenho e porta 5380 para interface gráfica.
- **Resolução & Criptografia:** Suporte a DoH (DNS-over-HTTPS), DoT (DNS-over-TLS) e DoQ (DNS-over-QUIC) configuráveis pela interface.

### 3. 🤖 [Telegram Bot API](apps/telegram-bot-api)
Servidor local oficial da Telegram Bot API empacotado pelo projeto **aiogram** (`aiogram/telegram-bot-api`), removendo limites da API na nuvem e permitindo acesso a arquivos locais.

- **Credenciais Obrigatórias (`my.telegram.org`):**
  - `TELEGRAM_API_ID` e `TELEGRAM_API_HASH` (da conta cliente do Telegram, não o token do bot).
- **Variáveis Pré-configuradas no Instalador:**
  - `TELEGRAM_LOCAL`: `"1"` (modo local ativado).
  - `TELEGRAM_HTTP_PORT`: `2627` (porta HTTP interna mapeada via `${APP_PORT}:2627`).
  - `TELEGRAM_STAT`: `"1"` (endpoint de estatísticas ativo).
  - `TELEGRAM_VERBOSITY`: `0` (nível de logs padrão).
- **Persistência:** Dados armazenados automaticamente em `${APP_DATA_DIR}/data`.

### 4. 🔐 [Email OAuth2 Proxy UI](apps/email-oauth2-proxy-ui)
Painel web leve em Go ([`packages/email-oauth2-proxy-ui`](packages/email-oauth2-proxy-ui)) com imagem multi-arch (`amd64`/`arm64`) versionada e publicada via GitHub Actions no GHCR (`ghcr.io/murkbra/email-oauth2-proxy-ui`) para gerenciar uma instalação existente do **Email OAuth2 Proxy** no Runtipi.

- **Integração Automática via `ROOT_FOLDER_HOST`:** Monta automaticamente `${ROOT_FOLDER_HOST}/app-data/${PROXY_STORE_ID:-migrated}/email-oauth2-proxy/data/config` em `/config` e `${ROOT_FOLDER_HOST}/user-config/${PROXY_STORE_ID:-migrated}/email-oauth2-proxy` em `/compose`, além de `/var/run/docker.sock` e conexão na rede `tipi_main_network` (`PROXY_HOST`).
- **Funcionalidades:** Assistente OAuth 1-clique, monitor de pedidos OAuth externos, probes IMAP/SMTP/POP, geração de CA/certificados TLS, gerenciador de portas Docker/Compose (Modos A e B), editor do `emailproxy.config`, Debug ao vivo (`SIGUSR1`) e streaming de logs.
- **Autenticação Opcional:** Login por sessão configurável via `ADMIN_USER` e `ADMIN_PASSWORD`.

### 5. 🌐 [Browserless](apps/browserless)
Servidor de navegadores headless (**Browserless v2** `v2.64.3`) para automação via Puppeteer, Playwright e CDP na porta `9222` (`${APP_PORT}:3000`).

- **Escolha da Imagem Base (`BROWSERLESS_IMAGE`):** Seleção no instalador entre `chrome` *(padrão)*, `chromium`, `firefox`, `webkit` e `multi` (`ghcr.io/browserless/<imagem>:v2.64.3`, com tag versionada para updates pelo Runtipi).
- **Variáveis e `shm_size` Opcionais:** `SHM_SIZE`, `MAX_CONCURRENT_SESSIONS`, `CONNECTION_TIMEOUT`, `PREBOOT_CHROME`, `CHROME_REFRESH_TIME`, `ENABLE_CORS` e `DEMOING` sem valor forçado (se deixadas em branco, não são injetadas no container / `shm_size` mantém o padrão nativo `64m` do Docker).

### 6. 🚢 [Dockhand](apps/dockhand)
Painel moderno de gerenciamento Docker (`fnsys/dockhand:v1.0.59`) em **container único** com orquestração visual de Compose stacks, GitOps, terminal/logs interativos, scanner de vulnerabilidades e armazenamento **SQLite** embutido em `/app/data` (sem container Postgres extra nem sub-rede IPAM no Runtipi).

- **Porta Ajustada:** Porta padrão do host definida em `3180` (`${APP_PORT}:3000`), evitando conflito com serviços na porta `3000`.
- **Configuração Limpa:** Sem `PUID`/`PGID` e com `CONTAINER_NAME` opcional (`dockhand`). No primeiro acesso, basta adicionar o ambiente local em **Settings → Environments → Add environment** (`Unix socket`: `/var/run/docker.sock`) para listar containers e stacks.

### 7. 🖼️ [ImgCompress](apps/imgcompress)
Aplicação web self-hosted (`karimz1/imgcompress:1.0.0`) para compressão, conversão, redimensionamento, upscaling por IA e remoção de fundo de imagens localmente em container `nonroot` com suporte a mais de 70 formatos.

- **Porta e Healthcheck:** Expõe a interface web na porta padrão `3001` (`${APP_PORT}:5000`) com verificação nativa via `/container/healthcheck.py`.
- **Variáveis Opcionais Pass-Through:** `CONTAINER_NAME` configurável (`imgcompress`) e opções pass-through (`MAX_UPLOAD_SIZE_MB`, `WEB_WORKERS`, `DISABLE_LOGO`, `DISABLE_STORAGE_MANAGEMENT`, `DISABLE_UPDATE_CHECK`, `NOTIFY_URL` e `PUBLIC_BASE_URL`) que preservam os padrões originais quando deixadas em branco.

### 8. 🧩 [Pic Smaller](apps/pic-smaller)
Compressor de imagens em lote no navegador (`ghcr.io/murkbra/pic-smaller:1.1.0`, compilado a partir de `joye61/pic-smaller`) que utiliza **ImageQuant** (`libimagequant` / motor do `pngquant`) + **OxiPNG** para PNG, além de MozJPEG, WebP, AVIF, SVG, GIF e decodificação HEIC/HEIF com comparador visual antes/depois e exportação em ZIP.

- **Porta e Build Multi-Arch:** Expõe a interface web na porta padrão `3002` (`${APP_PORT}:3000`), com `CONTAINER_NAME` opcional (`pic-smaller`), healthcheck nativo e build automática `amd64`/`arm64` via GitHub Actions para o GHCR.

### 9. 🦊 [Camoufox](apps/camoufox)
Servidor WebSocket Playwright oficial do navegador anti-detecção **Camoufox** (`ghcr.io/murkbra/camoufox:0.5.9`, empacotando `daijro/camoufox` sobre imagem enxuta **`python:3.12-slim`** sem Selkies/VNC), expondo `playwright.firefox.connect(...)`, página de status, `/json` e `/health` na porta padrão `9223` (`${APP_PORT}:9223`).

- **Imagem Leve + Cache `/config`:** Mantém a imagem Docker pequena baixando o binário fixado do navegador no volume persistente `${APP_DATA_DIR}/data/config:/config` na primeira inicialização (e o banco GeoIP apenas se `GEOIP=true`), com opção `SLIM_FONTS=true` para economizar ~1,6 GB em disco.
- **Configuração Direta (12 campos):** Configura `CONTAINER_NAME`, `WS_TOKEN`, `HEADLESS` (`virtual` via `Xvfb` ou `true` nativo), `SLIM_FONTS`, `GEOIP`, `OS_TARGET`, `LOCALE`, `BLOCK_IMAGES`, `BLOCK_WEBRTC`, `DISABLE_COOP`, `MAIN_WORLD_EVAL` (também aceita `CAMOUFOX_MAIN_WORLD_EVAL`) e `SHM_SIZE` (padrão `1gb`) diretamente pela loja, mantendo builds multi-arch `amd64`/`arm64` no GHCR.

### 10. 🌐 [Ngrok](apps/ngrok)
Agente oficial de túneis **Ngrok** (`ngrok/ngrok:3.39.13-alpine`) em container único padrão, com inspetor web na porta `4040` (`${APP_PORT}:4040`), zero volumes de host e sem sub-rede IPAM extra ou `depends_on` no Runtipi.

- **Configuração Direta:** `NGROK_AUTHTOKEN` e `NGROK_URL` obrigatórios com `NGROK_TARGET` (padrão `80`, ex.: `80`, `8080`, `runtipi-reverse-proxy:80` ou `container:porta`) e `CONTAINER_NAME` opcionais, executando `ngrok http --url=${NGROK_URL} ${NGROK_TARGET:-80}`.

### 11. 🖥️ [Termix](apps/termix)
Plataforma self-hosted baseada em plugins para gerenciamento de servidores (**Termix** `ghcr.io/murkbra/termix:26.12.1`, compilado a partir de `Termix-SSH/Termix` sobre **Alpine 3.23 + Node 26 + Nginx + supervisor Go**), reunindo terminal SSH, gerenciador de arquivos SFTP, túneis SSH e área de trabalho remota nativa (**RDP, VNC, ARD, RustDesk e Telnet**) em **container único** sem necessidade do container auxiliar `guacd`.

- **Imagem Otimizada Multi-Stage (`amd64`/`arm64`):** Elimina a duplicação de `dist/plugins` e `dist/backend` dentro de `/app/html`, remove sourcemaps (`.map`), snapshots históricos do Drizzle, pacotes npm exclusivos de frontend/desktop/CLI (`motion`, `electron-updater`, `esbuild`, `tailwindcss`, `node-pty`) e símbolos ELF de debug do Node/módulos nativos, mantendo execução core e Nginx sob UID/GID não-root `65532` e isolamento por UID de cada plugin.
- **Configuração Limpa:** Expõe `${APP_PORT}:8080` na rede `tipi_main_network`, persistência em `${APP_DATA_DIR}/data:/app/data`, capacidades mínimas (`cap_drop: ALL` + `CHOWN`/`DAC_OVERRIDE`/`FOWNER`/`SETUID`/`SETGID`/`KILL`), `no-new-privileges:true`, healthcheck nativo em Go e variáveis opcionais pass-through (`LOG_LEVEL`, `ALLOW_REGISTRATION`, `ALLOW_PASSWORD_LOGIN`, `BASE_PATH`, `TRUSTED_PROXIES`, `REMOTE_DESKTOP_ENGINE` e `GUACD_URL`).

### 12. 🛡️ [SeleniumBase](apps/seleniumbase)
Servidor CDP stealth para **Playwright**, **Node-RED** e **n8n** (`ghcr.io/murkbra/seleniumbase:4.60.3`, empacotando **SeleniumBase CDP Mode** sobre **`alpine:3.23` + Python 3.12 + Chromium + Xvfb**), permitindo conectar via `connect_over_cdp("http://<ip>:9225")` ou WebSocket direto (`ws://<ip>:9225`) na porta padrão `9225` (`${APP_PORT}:9225`), compatível com os fluxos de Camoufox, Zendriver, CloakBrowser e Browserless.

- **Proxy CDP Flexível & Autenticação:** Suporta descoberta padrão (`/json/version`, `/json/list`), WebSocket direto em `/` ou `/<WS_TOKEN>`, autenticação opcional `WS_TOKEN` via `Authorization: Bearer`, `?token=` ou `/<token>`, dashboard HTML em `/` e `/health`, além de auto-recuperação do processo Chromium.
- **Runtime Enxuto & Configurável (`amd64`/`arm64`):** Executa sob UID/GID não-root `65532` com perfil persistente `/config/profile`, display virtual `Xvfb` (`HEADLESS=virtual` ou `true`), suporte a proxy autenticado (`PROXY_SERVER`), `LOCALE`, `USER_AGENT`, `AD_BLOCK`, `BLOCK_IMAGES`, `DISABLE_CSP` e `SHM_SIZE` (`1gb`).

### 13. 🔗 [Headscale](apps/headscale)
Servidor de controle open-source e self-hosted compatível com **Tailscale** (`headscale/headscale:v0.29.8`, imagem oficial multi-arch `amd64`/`arm64`), permitindo criar sua própria rede mesh WireGuard privada sob seu domínio sem depender do control plane da Tailscale Inc.

- **Inicialização Zero-Config + Suporte a `config.yaml`:** Sobe imediatamente via variáveis `HEADSCALE_*` com SQLite embutido, geração automática da chave Noise, prefixos padrão CGNAT/ULA, MagicDNS (`tailnet.internal`), DNS global (`1.1.1.1 1.0.0.1`) e mapa DERP oficial da Tailscale — mantendo `${APP_DATA_DIR}/data/config:/etc/headscale:ro` disponível para `policy.hujson` ou configurações avançadas.
- **Porta Ajustada & Runtime Endurecido:** Expõe `${APP_PORT}:8080` na porta padrão `8085` (evitando conflito com o Termix na porta `8080`), filesystem `read_only: true`, `tmpfs` em `/var/run/headscale`, healthcheck nativo `headscale health` e `HEADSCALE_TRUSTED_PROXIES` pass-through para uso atrás de proxy reverso.

### 14. 🦎 [Pangolin](apps/pangolin)
Dashboard de proxy reverso com identidade e controle de acesso (**Pangolin** `fosrl/pangolin:1.28.3` + `traefik:v3.7.23`, imagens oficiais `amd64`/`arm64`) em **modo local** compatível com Runtipi (sem Gerbil, sem `network_mode` e sem ocupar as portas `80`/`443` do host).

- **Roteamento Unificado na Porta `8086`:** O Traefik integrado expõe `${APP_PORT}:80` e divide automaticamente `/api/v1` (e WebSockets) para `pangolin:3000` e o frontend Next.js para `pangolin:3002`, além de consultar `http://<container_name>:3001/api/v1/traefik-config` com o plugin `badger` (`v1.7.0`).
- **Bootstrap Automático:** Gera `/app/config/config.yml`, `/etc/traefik/traefik_config.yml` e `/etc/traefik/dynamic_config.yml` no primeiro boot (preservando edições posteriores), com `SERVER_SECRET` gerado automaticamente pelo Runtipi (`type: "random"`), `disable_basic_wireguard_sites: true` e persistência SQLite em `${APP_DATA_DIR}/data/config`.

### 15. 🌐 [Netmaker](apps/netmaker)
Plataforma open-source de automação de redes **WireGuard** e VPN mesh (**Netmaker** `gravitl/netmaker:v1.8.0` + `gravitl/netmaker-ui:v1.8.0` + `eclipse-mosquitto:2.0.23-openssl` + `caddy:2.11.9-alpine`, imagens oficiais `amd64`/`arm64`) reunida atrás de uma única porta unificada **`8087`**, sem conflitar com as portas `80`/`443` do host.

- **Gateway Único via Caddy (`8087 -> 80`):** Roteia upgrades WebSocket MQTT (`@ws`) para o Mosquitto autenticado (`1883`), chamadas REST `/api/*` para o servidor Netmaker (`8081`), `/caddy-ping` para healthcheck e o restante para o painel `netmaker-ui` (`80`), com `route {}` ordenado e `auto_https off`.
- **Bootstrap Zero-Config & Persistência SQLite:** Gera `MASTER_KEY` e `MQ_PASSWORD` automaticamente (`type: "random"`), cria o `mosquitto.conf` com WebSockets e `password.txt` via `mosquitto_passwd -c -b`, deriva `BACKEND_URL`, `SERVER_NAME`, `SERVER_API_CONN_STRING`, `COREDNS_ADDR` e `BROKER_ENDPOINT` a partir de `NETMAKER_PUBLIC_URL` (suportando IPv4, domínios e IPv6), mantém `TELEMETRY=off` e `DISABLE_REMOTE_IP_CHECK=on`, e aguarda `service_healthy` entre os containers.

### 16. 🔀 [frp](apps/frp)
Servidor oficial **Fast Reverse Proxy** (**frps** `fatedier/frps:v0.72.1`, imagem oficial `amd64`/`arm64`) para expor serviços locais atrás de NAT ou firewall, com dashboard web autenticado na porta padrão `7500` (`${APP_PORT}:7500`) e porta de controle TCP `7000` (`${FRP_BIND_PORT:-7000}:7000/tcp`).

- **Zero-Config sem Segredos em Disco:** Gera `FRP_AUTH_TOKEN` e `FRP_DASHBOARD_PASSWORD` automaticamente (`type: "random"`) e cria `${APP_DATA_DIR}/data/config/frps.toml` no primeiro boot usando templates nativos `{{ .Envs.* }}` do frp (preservando edições avançadas posteriores como KCP/QUIC, `allowPorts`, `vhostHTTPPort`, TLS ou OIDC).
- **Runtime Endurecido & Healthcheck Moderno:** Executa com filesystem `read_only: true`, `tmpfs` em `/tmp`, `FRP_SUBDOMAIN_HOST` pass-through, `FRP_TLS_FORCE` opcional e healthcheck no listener dedicado `metricsServer` (`http://127.0.0.1:7501/healthz`).

### 17. 🕸️ [Nebula](apps/nebula)
Rede overlay peer-to-peer criptografada e escalável (**Nebula** `nebulaoss/nebula:1.12.0`, imagem oficial multi-arch `amd64`/`arm64` contendo `/nebula` e `/nebula-cert`), conectando dispositivos e servidores através de túneis autenticados por certificados PKI e grupos de segurança.

- **Runtime Oficial & Endurecido:** Expõe `${APP_PORT}:4242/udp` (`exposable: false`, já que o tráfego é UDP), com `NET_ADMIN`, `/dev/net/tun`, filesystem `read_only: true`, `no-new-privileges:true`, `tmpfs` em `/var/run/nebula` com `mode=0755,uid=0,gid=0` (exigido pelo `checkSocketDir` do Nebula) e healthcheck nativo `nebula ctl -config /config/config.yml version`.
- **Configuração Limpa:** Persiste `config.yml`, `ca.crt`, `host.crt` e `host.key` em `${APP_DATA_DIR}/data/config:/config` (com guia de criação via `/nebula-cert` na descrição do app) e expõe apenas `CONTAINER_NAME` opcional (`nebula`).

### 18. 🔐 [zrok](apps/zrok)
Plataforma self-hosted de túneis e compartilhamento zero-trust baseada em **OpenZiti** (**zrok2** `openziti/zrok2:2.0.12` + `openziti/ziti-controller:2.0.9` + `openziti/ziti-router:2.0.9` + `postgres:16.16-alpine` + `rabbitmq:3.13-management-alpine`, imagens oficiais `amd64`/`arm64`).

- **Provisionamento Automático & Segredos Aleatórios:** Gera `ZROK2_ADMIN_TOKEN`, `ZITI_PWD`, `ZROK2_DB_PASSWORD` e `RABBITMQ_PASSWORD` automaticamente (`type: "random"`), inicializa PKI OpenZiti com SAN interno para chamadas container-a-container via `tipi_main_network`, registra o edge router, executa o bootstrap do `zrok2`, cria o namespace público padrão e autentica o RabbitMQ sem `guest:guest`.
- **Portas Compatíveis com Runtipi:** Expõe API e console web do controller em `18080` (`${APP_PORT}:18080`), frontend dinâmico wildcard em `8088` (`${ZROK2_FRONTEND_PORT:-8088}:8080`, evitando conflito com o Termix na `8080`), API OpenZiti em `1280` e router em `3022`.

### 19. [EasyTier](apps/easytier)
Console web e servidor de configuração self-hosted para redes VPN mesh descentralizadas (**EasyTier** `easytier/easytier:v2.7.1`, executando `easytier-web-embed`, imagem oficial multi-arch `amd64`/`arm64`).

- **Console Web & API Same-Origin:** Expõe o painel e a API REST na porta `11211` (`${APP_PORT}:11211`, `exposable: true`) sem `--api-host` fixo (servindo `/api_meta.js` same-origin em IPs locais e atrás de proxy reverso HTTPS) e servidor de configuração na porta `22020` (UDP e TCP, suportando `udp`, `tcp` e `ws`).
- **Runtime Endurecido & Gateway Opcional:** Executa com filesystem `read_only: true`, `no-new-privileges:true`, `tmpfs` em `/tmp`, persistência SQLite em `${APP_DATA_DIR}/data:/data` (`/data/et.db`), healthcheck em `/api_meta.js` e modo Gateway central opcional via `EASYTIER_GATEWAY_PEER_URL` (sem exigir `NET_ADMIN` nem `/dev/net/tun`).

### 20. [Defguard](apps/defguard)
Plataforma open-source de acesso **Zero-Trust** e VPN **WireGuard** com MFA (TOTP, FIDO2/WebAuthn), SSO/OIDC e verificação de postura de dispositivo (**Defguard** `ghcr.io/defguard/defguard:2.2.1` + `ghcr.io/defguard/defguard-proxy:2.2.1` + `ghcr.io/defguard/gateway:2.2.0` + `postgres:18.7-alpine`, imagens oficiais `amd64`/`arm64`).

- **Auto-Adoção & Banco PostgreSQL 18:** Configura `DEFGUARD_DB_PASSWORD` aleatório (`type: "random"`), monta o PostgreSQL 18 em `/var/lib/postgresql` e aponta `DEFGUARD_ADOPT_EDGE`/`DEFGUARD_ADOPT_GATEWAY` dinamicamente para os nomes de container do Edge e Gateway durante o wizard inicial.
- **Portas & Healthchecks Compatíveis com Runtipi:** Expõe o Core na porta `8000` (`${APP_PORT}:8000`), mapeia o Edge/Proxy para `8089` (`${DEFGUARD_EDGE_PORT:-8089}:8080`, evitando conflito com Termix na `8080` e proxy reverso na `80`/`443`), WireGuard em `51820/udp`, e usa sondas `/dev/tcp` em `50051`/`50066` e `/api/v1/health` na `8000` (sem `curl`/`wget` e sem deadlock no `/health` `55003` do Gateway).

### 21. [OpenZiti](apps/openziti)
Plataforma open-source de rede overlay **Zero-Trust** (**OpenZiti** `openziti/ziti-controller:2.0.9` + `openziti/ziti-router:2.0.9`, imagens oficiais `amd64`/`arm64`) com **Ziti Admin Console (ZAC)** embutido em `/zac/`.

- **Provisionamento Automático & SANs FQDN/IPv4:** Gera `ZITI_PWD` automaticamente (`type: "random"`), inicializa a PKI do cluster com `fd 3` e `setpriv` (`2171:2171`), classifica automaticamente endereços IPv4/FQDN em `--ip`/`--dns` (incluindo `ZITI_ROUTER_IP_OVERRIDE` no router e `ZITI_INTERNAL_HOSTNAME` no controller), renova certificados `server` e `client` no restart e cria/matricula o edge router automaticamente.
- **Portas & TLS Nativo:** Expõe controller/ZAC na porta `1280` (`${APP_PORT}:${APP_PORT}`, `exposable: false` devido ao TLS/mTLS + ALPN nativo) e edge router em `3022` (`${ZITI_ROUTER_PORT:-3022}:${ZITI_ROUTER_PORT:-3022}`), permitindo coexistir com o **zrok** ao ajustar `APP_PORT` e `ZITI_ROUTER_PORT`.

### 22. 🔥 [Firezone](apps/firezone)
Gateway oficial de acesso **Zero-Trust** baseado em **WireGuard** (**Firezone Gateway** `ghcr.io/firezone/gateway:1.6.7`, imagem oficial multi-arch `amd64`/`arm64`), conectando sua rede ao control plane do Firezone (US Cloud, EU Cloud ou endpoint compatível) sem wrappers ou containers auxiliares.

- **Runtime Oficial & NAT Masquerading:** Concede `NET_ADMIN`, monta `/dev/net/tun`, aplica `no-new-privileges:true` e os 5 `sysctls` IPv4/IPv6 exigidos pelo Firezone para criar `tun-firezone` com masquerading (`100.64.0.0/11` e `fd00:2021:1111::/107`), expõe a porta UDP padrão `52625` (`${APP_PORT}:52625/udp`, `exposable: false`) e persiste `gateway_id` e `flow_logs` em `${APP_DATA_DIR}/data:/var/lib/firezone`.
- **Healthcheck em Loopback & Guardas `clap`:** Restringe `HEALTH_CHECK_ADDR` a `127.0.0.1:8080`, verifica simultaneamente a interface `tun-firezone` e `/healthz`, e protege variáveis tipadas (`FIREZONE_API_URL`, `FIREZONE_LOG_FORMAT`, `RUST_LOG`, `FIREZONE_NO_TELEMETRY`) contra strings vazias via `${VAR:-default}`.

### 23. 🕶️ [CloakBrowser](apps/cloakbrowser)
Multiplexador CDP stealth oficial (**CloakBrowser** `cloakhq/cloakbrowser:0.8.1`) em container único (`amd64`/`arm64`), com patches de fingerprint em nível de código-fonte, perfis persistentes por seed em `/profiles`, cache do binário em `/root/.cloakbrowser` e suporte a cookies de terceiros para **Playwright**, **Puppeteer**, **Node-RED** e **n8n**.

- **Porta e Rede:** Expõe `${APP_PORT}:9222` (porta padrão do host `9227`) na rede `tipi_main_network`, com comunicação interna em `http://cloakbrowser:9222` sem depender da porta publicada no host.
- **Configuração Direta:** `CLOAKBROWSER_LICENSE_KEY` obrigatória e mascarada, seleção de canal (`CLOAKBROWSER_RELEASE_CHANNEL`: `stable` ou `preview`), `CLOAKSERVE_IDLE_TIMEOUT` opcional (padrão `300` segundos), `SHM_SIZE` opcional (padrão `2g`), limites `mem_limit`/`memswap_limit` de `2g`, `CONTAINER_NAME` configurável e healthcheck em `GET /` (evitando acordar o Chromium ocioso).

### 24. [arr-mcp](apps/arr-mcp)
Servidor **Model Context Protocol (MCP)** unificado para a stack de mídia self-hosted (**arr-mcp** `ghcr.io/bardesss/arr-mcp:2.11.2`, imagem oficial multi-arch `amd64`/`arm64`), reunindo 24 serviços (Radarr, Sonarr, Whisparr, Lidarr, Prowlarr, Bazarr, Jellyfin, Emby, Plex, Seerr, SABnzbd, NZBGet, Transmission, qBittorrent, Deluge, Profilarr, Cleanuparr, Reclaimerr, Maintainerr, Dispatcharr, Shelfmark, Grimmory, SuggestArr e Tracearr) em um único endpoint `/mcp` e painel web na porta `6060`.

- **Configuração Web & Segurança:** Permite adicionar serviços, diagnosticar conexões, consultar logs/auditoria e emitir tokens MCP pela interface em `http://<host>:6060` (reivindique a página de setup antes de expor externamente), mantendo escritas desativadas até habilitação explícita por serviço.
- **Runtime Oficial & Persistência:** Persiste `config.yaml`, auditoria, sessões e histórico em `${APP_DATA_DIR}/data:/config`, executa com `no-new-privileges:true`, drop de privilégios via `gosu` (`PUID`/`PGID` padrão `1000`), `LOG_LEVEL` configurável e healthcheck nativo em `http://127.0.0.1:6060/healthz`.

### 25. [Stirling-PDF](apps/stirling-pdf)
Plataforma completa self-hosted de edição, conversão, OCR e automação de PDFs (**Stirling-PDF** `ghcr.io/murkbra/stirling-pdf:3.6.3`, compilada a partir de `Stirling-Tools/Stirling-PDF` sobre **Debian Trixie + JRE 25 customizado via `jlink`**) na porta padrão `8082` (`${APP_PORT}:8080`).

- **Completa sem Gordura (`amd64`/`arm64`):** Mantém 100% dos recursos padrão (`:proprietary` com login/roles/SAML/OAuth2, Ghostscript `10.08.0`, QPDF `12.4.2`, Poppler, `unpaper 7.0.0` estático mínimo sem codecs FFmpeg, `pngquant`, Tesseract OCR `eng`/`deu`/`fra`/`por`/`chi_sim`/`osd`, OCRmyPDF, JPDFium, office-convert, veraPDF e motor ONNX para Auto Form Detection com download sob demanda em `/configs`), preservando `.br` (Brotli) pré-comprimido (removendo `.gz` duplicados com fallback `text/javascript` dinâmico), eliminando a 4ª cópia das fontes (symlink único), pacotes `fonts-noto-extra`/`cjk`/`core` redundantes, 66 pacotes de mídia/áudio do `unpaper`, nativos duplicados JavaCPP Tesseract e `curl`.
- **Persistência & Limites:** Monta `configs`, `logs`, `customFiles`, `pipeline`, `storage` e `tessdata` em `${APP_DATA_DIR}/data/*`, define `mem_limit`/`memswap_limit` (`MEM_LIMIT`, padrão `4g`) para o dimensionamento dinâmico da JVM e usa healthcheck nativo em Python (`/api/v1/info/status`).

### 26. ✈️ [FreeFlight API](apps/free-flight-api)
API self-hosted e gratuita de rastreamento de voos ao vivo (**FreeFlight API** `ghcr.io/murkbra/free-flight-api:1.0.3`, estendendo a imagem oficial `ghcr.io/ethos6/free-flight-api:1.0.0` multi-arch `amd64`/`arm64`) na porta padrão `8095` (`${APP_PORT}:8000`).

- **Provedores Estendidos, Cache `rolling` & Predição CTR:** Suporta `adsb.fi`, **`FlyItalyADSB`** (`FLYITALYADSB_API_KEY`, `nm → km`, pacing `2.1s`, piso `9.0s` em `rolling` para proteger os `300k/mês`), `adsb.lol`, **`AvioADSB`** (fallback automático `90 req/24h` anônimo ou primário com `AVIOADSB_API_KEY`), `airplanes.live` (opcional via `AIRPLANES_LIVE_API_KEY`) e OpenSky (`FREEFLIGHT_OPENSKY`). O modo padrão `rolling` (`5s`) mantém **predição cinemática em tempo real** (`FREEFLIGHT_PREDICT`, curva coordenada/CTR com limites por classe, captura de `nav_heading`/`nav_altitude_mcp`, rejeição de outliers e reconciliação suave mantendo `seen_pos` honesto), com `round_robin`, `merge` e `fast` opcionais.
- **Compatibilidade Drop-In:** Expõe `/v2/point/{lat}/{lon}/{nm}` (ADSBExchange v2 / `adsb.lol` — pronto para **RadarMASH** e clientes estilo `tar1090`), `/api/states/all` (OpenSky), mapa Leaflet ao vivo em `/`, streaming SSE e servidor MCP.
- **Hardening & Healthcheck:** `exec uvicorn` com `STOPSIGNAL SIGTERM`, `no-new-privileges:true`, usuário não-root `app` (`10001`), chaves mascaradas, scan Trivy/SBOM no GHCR e healthcheck em `http://127.0.0.1:8000/health`.

---

## 🧪 Política de Testes & Anti-Regressão

Este repositório possui uma suíte rigorosa de testes automatizados e uma política estrita: **qualquer alteração, nova funcionalidade ou correção de bug DEVE vir acompanhada de novos testes anti-regressão.**

### Executando os Testes Localmente

1. Instale as dependências de desenvolvimento:
   ```bash
   pip install -r requirements-dev.txt
   ```

2. Execute o validador rápido da loja:
   ```bash
   python scripts/validate_store.py
   ```

3. Execute a suíte completa de testes via `pytest`:
   ```bash
   pytest -v
   ```

### Estrutura dos Testes

- `tests/test_schema_validation.py`: Valida o formato dos arquivos `config.json`, tipos de campos, obrigatoriedade de campos, logo 1:1 e descrições.
- `tests/test_compose_validation.py`: Valida a sintaxe YAML do `docker-compose.yml`, o padrão Runtipi v2 (`x-runtipi.schema_version: 2`), serviço principal (`is_main: true`) e mapeamento correto de todas as variáveis de ambiente.
- `tests/test_spiral_pool.py`: Testes específicos da Spiral Pool (modos single/multi, flags de moedas, dependência saudável do Postgres, portas Stratum).
- `tests/test_technitium.py`: Testes específicos do Technitium (validação das 3 variáveis de ambiente essenciais + `CONTAINER_NAME` opcional, portas DNS UDP/TCP 53, console 5380 e formato `logo.jpg`).
- `tests/test_telegram_bot_api.py`: Testes específicos do Telegram Bot API (obrigatoriedade de API ID/Hash, exclusão de `TZ` do formulário, preservação dos padrões originais + `CONTAINER_NAME` opcional, mapeamento `${APP_PORT}:2627` e `logo.jpg`).
- `tests/test_email_oauth2_proxy_ui.py`: Testes específicos do Email OAuth2 Proxy UI (integração `ROOT_FOLDER_HOST`, `PROXY_STORE_ID`, imagem GHCR, Dockerfile Go 1.27 Alpine e `logo.jpg`).
- `tests/test_browserless.py`: Testes específicos do Browserless (versão `v2.64.3` fixada, seleção de imagem com `chrome` padrão, variáveis/shm_size opcionais sem default forçado, `CONTAINER_NAME` opcional e `logo.jpg`).
- `tests/test_dockhand.py`: Testes específicos do Dockhand (`fnsys/dockhand:v1.0.59` em container único SQLite sem Postgres/rede IPAM, porta ajustada `3180 -> 3000`, ausência de `PUID`/`PGID`, `CONTAINER_NAME` configurável e `logo.jpg`).
- `tests/test_imgcompress.py`: Testes específicos do ImgCompress (`karimz1/imgcompress:1.0.0`, mapeamento `3001 -> 5000`, healthcheck `/container/healthcheck.py`, variáveis opcionais pass-through, `CONTAINER_NAME` configurável e `logo.jpg`).
- `tests/test_pic_smaller.py`: Testes específicos do Pic Smaller (`ghcr.io/murkbra/pic-smaller:1.1.0`, mapeamento `3002 -> 3000`, workflow multi-arch no GHCR, healthcheck, `CONTAINER_NAME` configurável e `logo.jpg`).
- `tests/test_camoufox.py`: Testes específicos do Camoufox (`ghcr.io/murkbra/camoufox:0.5.9`, mapeamento `9223 -> 9223`, pacote `packages/camoufox/`, workflow multi-arch no GHCR, segredos mascarados, healthcheck e `logo.jpg`).
- `tests/test_ngrok.py`: Testes específicos do Ngrok (imagem oficial `ngrok/ngrok:3.39.13-alpine`, container único sem rede IPAM/`depends_on`, mapeamento `4040 -> 4040`, `NGROK_AUTHTOKEN` e `NGROK_URL` obrigatórios, `NGROK_TARGET`/`CONTAINER_NAME` opcionais e `logo.jpg`).
- `tests/test_termix.py`: Testes específicos do Termix (`ghcr.io/murkbra/termix:26.12.1` em Alpine 3.23 + Node 26 + supervisor Go, container único com remote desktop embutido sem `guacd`, mapeamento `8080 -> 8080`, workflow multi-arch no GHCR, healthcheck e `logo.jpg`).
- `tests/test_seleniumbase.py`: Testes específicos do SeleniumBase (`ghcr.io/murkbra/seleniumbase:4.60.3`, mapeamento `9225 -> 9225`, pacote `packages/seleniumbase/`, proxy CDP/WS multi-modo, workflow multi-arch com smoke test real do Playwright `connect_over_cdp`, segredos mascarados, healthcheck e `logo.jpg`).
- `tests/test_headscale.py`: Testes específicos do Headscale (imagem oficial `headscale/headscale:v0.29.8`, mapeamento `8085 -> 8080`, boot zero-config via `HEADSCALE_*`, `read_only: true` + `tmpfs`, `HEADSCALE_TRUSTED_PROXIES` pass-through, healthcheck nativo `headscale health` e `logo.jpg`).
- `tests/test_pangolin.py`: Testes específicos do Pangolin (imagens oficiais `fosrl/pangolin:1.28.3` + `traefik:v3.7.23` em modo local sem Gerbil/`network_mode`, roteamento `/api/v1 -> 3000` e `/ -> 3002` na porta `8086`, validação YAML dos heredocs gerados no primeiro boot, `SERVER_SECRET` aleatório e `logo.jpg`).
- `tests/test_netmaker.py`: Testes específicos do Netmaker (imagens oficiais `gravitl/netmaker:v1.8.0` + `gravitl/netmaker-ui:v1.8.0` + `eclipse-mosquitto:2.0.23-openssl` + `caddy:2.11.9-alpine`, gateway único `8087 -> 80` com `route {}`, dependências `service_healthy`, `MASTER_KEY`/`MQ_PASSWORD` aleatórios, derivação de URL IPv4/IPv6 e `logo.jpg`).
- `tests/test_frp.py`: Testes específicos do frp (imagem oficial `fatedier/frps:v0.72.1`, mapeamento `7500 -> 7500` e `FRP_BIND_PORT -> 7000/tcp`, validação TOML do `frps.toml` gerado com templates `.Envs`, `read_only: true` + `tmpfs: [/tmp]`, healthcheck `metricsServer /healthz`, credenciais `random` e `logo.jpg`).
- `tests/test_nebula.py`: Testes específicos do Nebula (imagem oficial distroless `nebulaoss/nebula:1.12.0`, porta UDP `4242 -> 4242/udp` com `exposable: false`, `NET_ADMIN`, `/dev/net/tun`, `read_only: true`, `no-new-privileges`, `tmpfs` `/var/run/nebula:mode=0755,uid=0,gid=0`, healthcheck nativo `nebula ctl`, snippet YAML validado e `logo.jpg`).
- `tests/test_zrok.py`: Testes específicos do zrok (stack oficial `openziti/zrok2:2.0.12` + `ziti-controller`/`ziti-router:2.0.9` + `postgres:16.16-alpine` + `rabbitmq:3.13-management-alpine` autenticado, portas `18080` / `8088 -> 8080` / `1280` / `3022`, validação YAML de `ctrl.yaml` e `frontend.yaml`, wrapper SAN + `fd 3` + `setpriv` `2171`, segredos `random` e `logo.jpg`).
- `tests/test_easytier.py`: Testes específicos do EasyTier (imagem oficial `easytier/easytier:v2.7.1` executando `easytier-web-embed`, portas `11211` e `22020/udp` + `22020/tcp`, `read_only: true` + `no-new-privileges` + `tmpfs: [/tmp]`, guardas de flags `clap` v4 e `EASYTIER_GATEWAY_PEER_URL` com escape `$$`, healthcheck `/api_meta.js`, documentação dos campos e `logo.jpg`).
- `tests/test_defguard.py`: Testes específicos do Defguard (stack oficial `defguard:2.2.1`, `defguard-proxy:2.2.1`, `gateway:2.2.0` e `postgres:18.7-alpine` em `/var/lib/postgresql`, portas `8000` / `8089 -> 8080` / `51820/udp`, auto-adoção dinâmica `DEFGUARD_ADOPT_EDGE`/`DEFGUARD_ADOPT_GATEWAY`, senha aleatória `DEFGUARD_DB_PASSWORD`, healthchecks `/dev/tcp` sem deadlock e `logo.jpg`).
- `tests/test_openziti.py`: Testes específicos do OpenZiti (stack oficial `openziti/ziti-controller:2.0.9` + `openziti/ziti-router:2.0.9` com ZAC embutido em `/zac/`, porta `1280` com `exposable: false` e `ZITI_ROUTER_PORT` `3022`, regex FQDN/IPv4, SANs dinâmicos + `ZITI_ROUTER_IP_OVERRIDE`, detecção `.cert` + match exato no `router-init`, escape `$$` nos entrypoints, senha `random` `ZITI_PWD` e `logo.jpg`).
- `tests/test_firezone.py`: Testes específicos do Firezone (imagem oficial `ghcr.io/firezone/gateway:1.6.7`, porta UDP `52625 -> 52625/udp` com `exposable: false`, `NET_ADMIN`, `/dev/net/tun`, `no-new-privileges:true`, 5 `sysctls` IPv4/IPv6, persistência `/var/lib/firezone`, `HEALTH_CHECK_ADDR=127.0.0.1:8080`, healthcheck `tun-firezone` + `/healthz`, guardas `${VAR:-default}` para `clap` v4 e `logo.jpg`).
- `tests/test_cloakbrowser.py`: Testes específicos do CloakBrowser (imagem oficial `cloakhq/cloakbrowser:0.8.1`, mapeamento `9227 -> 9222`, `CLOAKBROWSER_LICENSE_KEY` obrigatória e mascarada, `CLOAKBROWSER_RELEASE_CHANNEL`, `CLOAKSERVE_IDLE_TIMEOUT`, volumes de perfis e cache, healthcheck em `GET /` e `logo.jpg`).
- `tests/test_arr_mcp.py`: Testes específicos do arr-mcp (imagem oficial `ghcr.io/bardesss/arr-mcp:2.11.2`, porta `6060 -> 6060` com `exposable: true`, persistência `/config`, `no-new-privileges:true`, guardas `${VAR:-default}` para `PUID`/`PGID`/`LOG_LEVEL`, healthcheck `127.0.0.1:6060/healthz` e `logo.jpg`).
- `tests/test_stirling_pdf.py`: Testes específicos do Stirling-PDF (`ghcr.io/murkbra/stirling-pdf:3.6.3` em Debian Trixie + `jlink` JRE 25, porta `8082 -> 8080`, deduplicação de fontes, `.br` preservado sem `.gz` duplicados e `text/javascript`, `unpaper` estático mínimo sem `libavcodec61`, `-PtesseractPlatforms=none`, ONNX engine com `ffdetr.onnx` sob demanda, workflow multi-arch com smoke test real de compressão JS/CSS, OCR `eng`+`por` e `ocrmypdf --clean --deskew`, healthcheck Python e `logo.jpg`).
- `tests/test_free_flight_api.py`: Testes específicos do FreeFlight API estendido (`ghcr.io/murkbra/free-flight-api:1.0.3`, porta `8095 -> 8000`, `FlyItalyADSB` com `X-Api-Key`, `nm -> km` e piso `9.0s`, `AvioADSB` com fallback `90/24h`, `AIRPLANES_LIVE_API_KEY` opcional, modo `rolling` escalonado, predição cinemática CTR com reconciliação suave e testes de modos de falha, compilação dos módulos em `packages/free-flight-api/`, `STOPSIGNAL SIGTERM` + `exec uvicorn`, chaves mascaradas, healthcheck `/health` e `logo.jpg`).
- `tests/test_regression.py`: **Suíte Anti-Regressão** (`REG-001` a `REG-074`) documentando cada caso de borda para garantir que bugs anteriores nunca voltem a ocorrer.
- `.github/workflows/ci.yml`: Automação contínua no GitHub Actions disparada a cada push e pull request.

---

## 📄 Licença

Distribuído sob licença MIT. Consulte `LICENSE` para mais detalhes.
