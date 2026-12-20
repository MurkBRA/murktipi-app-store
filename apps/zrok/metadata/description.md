# zrok

**[zrok](https://zrok.io)** is an open-source, self-hosted zero-trust sharing and tunneling platform built on OpenZiti. It lets you expose local HTTP services and create private peer-to-peer shares across networks without opening inbound application ports or relying on third-party SaaS relays.

## Features

- **Complete zrok2 Stack:** Runs official `openziti/zrok2` (`2.0.12`) alongside `openziti/ziti-controller` (`2.0.9`), `openziti/ziti-router` (`2.0.9`), PostgreSQL 16, and RabbitMQ 3.13 for dynamic named public shares.
- **Automated First-Boot Provisioning:** Automatically initializes OpenZiti PKI, enrolls the edge router, bootstraps the zrok2 database and `dynamicProxyController` service, creates the public namespace, and configures the AMQP-backed frontend.
- **Auto-Generated Secrets:** Generates strong random credentials on install for `ZROK2_ADMIN_TOKEN`, `ZITI_PWD`, `ZROK2_DB_PASSWORD`, and `RABBITMQ_PASSWORD` instead of shipping static default passwords.
- **Runtipi Port Compatibility:** Serves the zrok2 controller API and embedded web console on port `18080` and maps the dynamic wildcard share frontend to host port `8088` (avoiding Termix on port `8080`).

> **DNS & Network Note:** Because Runtipi apps share `tipi_main_network` without custom network aliases, create DNS A records for `*.<ZROK2_DNS_ZONE>`, `ziti.<ZROK2_DNS_ZONE>`, and `router.<ZROK2_DNS_ZONE>` pointing to your server IP, ensure ports `1280` (OpenZiti controller) and `3022` (OpenZiti edge router) are reachable, and route `zrok2.<ZROK2_DNS_ZONE>` to port `18080` and `*.<ZROK2_DNS_ZONE>` to port `8088` through your reverse proxy with TLS. Loopback or LAN-only domains without hairpin NAT cannot reach `ziti.<ZROK2_DNS_ZONE>` or `router.<ZROK2_DNS_ZONE>` from inside the containers.

## Quick Start

1. Point DNS records for `*.<ZROK2_DNS_ZONE>`, `ziti.<ZROK2_DNS_ZONE>`, and `router.<ZROK2_DNS_ZONE>` to your server IP and set `ZROK2_DNS_ZONE` during install.
2. Once the stack is healthy, create your first zrok2 account from the controller container:

```sh
docker exec -e ZROK2_ADMIN_TOKEN=<your-admin-token> zrok-controller \
  zrok2 admin create account user@example.com strongpassword
```

3. On a client machine with the `zrok2` CLI installed, enable your environment and start sharing:

```sh
zrok2 config set apiEndpoint https://zrok2.<ZROK2_DNS_ZONE>
zrok2 enable <account-token>
zrok2 share public localhost:3000
```

First-boot values (`ZROK2_DNS_ZONE`, secrets, and `ZROK2_NAMESPACE_TOKEN`) are persisted into the generated OpenZiti PKI and `ctrl.yaml`. Changing them later requires removing `${APP_DATA_DIR}/data/zrok2/config/ctrl.yaml` (or resetting app data for a new DNS zone) and restarting.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `ZROK2_DNS_ZONE` | Base DNS zone for wildcard shares, `ziti.`, and `router.` records | *(required)* |
| `ZROK2_ADMIN_TOKEN` | Administrative token for `zrok2 admin` commands and API | *(auto-generated)* |
| `ZITI_PWD` | OpenZiti controller admin password | *(auto-generated)* |
| `ZROK2_DB_PASSWORD` | Password for bundled PostgreSQL (`zrok2` database/user) | *(auto-generated)* |
| `RABBITMQ_PASSWORD` | Password for bundled RabbitMQ (`zrok2` user) | *(auto-generated)* |
| `ZROK2_FRONTEND_PORT` | Host port mapped to the dynamic share frontend (`8080` in container) | `8088` |
| `ZITI_CTRL_PORT` | TCP port for OpenZiti controller API and enrollment | `1280` |
| `ZITI_ROUTER_PORT` | TCP port for OpenZiti edge router data plane | `3022` |
| `ZROK2_NAMESPACE_TOKEN` | Default open public namespace token created on first boot | `public` |
| `CONTAINER_NAME` | Custom Docker container name for zrok2 controller | `zrok-controller` |
| `FRONTEND_CONTAINER_NAME` | Custom Docker container name for zrok2 dynamic frontend | `zrok-frontend` |
| `ZROK_INIT_CONTAINER_NAME` | Custom Docker container name for one-shot zrok2 bootstrap job | `zrok-init` |
| `ZITI_CONTROLLER_CONTAINER_NAME` | Custom Docker container name for OpenZiti controller | `zrok-ziti-controller` |
| `ZITI_ROUTER_INIT_CONTAINER_NAME` | Custom Docker container name for one-shot router enrollment job | `zrok-ziti-router-init` |
| `ZITI_ROUTER_CONTAINER_NAME` | Custom Docker container name for OpenZiti edge router | `zrok-ziti-router` |
| `POSTGRES_CONTAINER_NAME` | Custom Docker container name for PostgreSQL | `zrok-postgres` |
| `RABBITMQ_CONTAINER_NAME` | Custom Docker container name for RabbitMQ | `zrok-rabbitmq` |

## Persistent Data

All state persists under `${APP_DATA_DIR}/data/`: `zrok2` stores controller/frontend YAML configs and Ziti identities, `ziti-controller` and `ziti-router` store OpenZiti PKI, databases, and enrollment certs, `postgres` stores the zrok2 PostgreSQL cluster, and `rabbitmq` stores AMQP broker state.

## Links

- [Official Website](https://zrok.io)
- [Source Code (GitHub)](https://github.com/openziti/zrok)
- [Self-Hosting Documentation](https://netfoundry.io/docs/zrok/category/deployment)
