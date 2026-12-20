# OpenZiti

**[OpenZiti](https://openziti.io)** is an open-source zero-trust overlay networking platform that lets you build dark, encrypted networks with application-embedded or tunneler-based connectivity, removing the need to expose internal services directly to the public internet.

## Features

- **Official Multi-Arch Stack:** Runs `openziti/ziti-controller:2.0.9` and `openziti/ziti-router:2.0.9` (`amd64`/`arm64`) as non-root `ziggy` (`2171:2171`) after volume ownership setup.
- **Built-In Admin Console (ZAC):** Enables the embedded Ziti Administration Console SPA served over HTTPS at `/zac/` on the controller port (`1280` by default) with no extra container required.
- **Automated First-Boot Provisioning:** Initializes cluster PKI, generates a strong random `admin` password, creates and enrolls the edge router automatically, and renews controller leaf certificates on restart while preserving internal container-name DNS SANs.
- **FQDN and IPv4 Support:** Automatically places advertised addresses into the appropriate TLS DNS or IP SAN field for both the controller and edge router (via `ZITI_ROUTER_IP_OVERRIDE` when an IPv4 address is provided).

> **TLS & Coexistence Note:** OpenZiti serves native TLS/mTLS with ALPN on port `1280` for control plane, Edge API, OIDC, and `/zac/`, so Runtipi HTTP reverse-proxy exposure is disabled (`exposable: false`). Access ZAC directly over HTTPS (accepting the self-signed OpenZiti CA warning or trusting the generated root CA) or use TCP/TLS passthrough in your reverse proxy. If running alongside **zrok** on the same host, assign a different app port (for example `1281`) and `ZITI_ROUTER_PORT` (for example `3023`) during install.

## Quick Start

1. Set `ZITI_CTRL_ADVERTISED_ADDRESS` and `ZITI_ROUTER_ADVERTISED_ADDRESS` to the permanent FQDN or IPv4 addresses reachable by your clients (and forward TCP ports `1280` and `3022`, or your customized ports, if accessed externally).
2. Wait for `openziti-controller` and `openziti-router` to report healthy, then open the Ziti Admin Console:

```text
https://<ZITI_CTRL_ADVERTISED_ADDRESS>:<APP_PORT>/zac/
```

3. Sign in with username `admin` and the generated `ZITI_PWD` value from your Runtipi app settings, or use the CLI inside the controller container:

```sh
docker exec openziti-controller ziti edge list edge-routers
```

First-boot values (advertised addresses, trust domain, node name, router name, and ports) are persisted inside the generated PKI and `config.yml` files. Changing them later requires regenerating the affected config/PKI data directory and restarting.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `ZITI_CTRL_ADVERTISED_ADDRESS` | Permanent FQDN or IPv4 address for the controller | *(required)* |
| `ZITI_ROUTER_ADVERTISED_ADDRESS` | Permanent FQDN or IPv4 address for the edge router | *(required)* |
| `ZITI_PWD` | Password for the default `admin` controller user | *(auto-generated)* |
| `ZITI_ROUTER_PORT` | TCP port for edge router data plane and router links | `3022` |
| `ZITI_ROUTER_NAME` | Name of the auto-enrolled edge router identity | `ziti-router` |
| `ZITI_ROUTER_MODE` | Edge router tunneler mode (`host` or `none`) | `host` |
| `ZITI_CLUSTER_TRUST_DOMAIN` | SPIFFE trust domain for cluster PKI | `ziti` |
| `ZITI_CLUSTER_NODE_NAME` | Node name for the initial controller cluster member | `ziti-ctrl` |
| `CONTAINER_NAME` | Custom Docker container name for the controller | `openziti-controller` |
| `ROUTER_INIT_CONTAINER_NAME` | Custom Docker container name for the one-shot router enrollment job | `openziti-router-init` |
| `ROUTER_CONTAINER_NAME` | Custom Docker container name for the edge router | `openziti-router` |

## Persistent Data

All state persists under `${APP_DATA_DIR}/data/`: `ziti-controller` stores the OpenZiti PKI, Raft/Bolt database, and `config.yml`, while `ziti-router` stores the router identity certificates, enrollment JWT, `endpoints.yml`, and `config.yml`.

## Links

- [Official Website](https://openziti.io)
- [Source Code (GitHub)](https://github.com/openziti/ziti)
- [Documentation](https://netfoundry.io/docs/openziti)
