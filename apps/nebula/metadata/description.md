# Nebula

**[Nebula](https://github.com/slackhq/nebula)** is a scalable, open-source overlay networking tool focused on performance, simplicity, and mutual-TLS-style certificate security. It connects devices across any network using encrypted peer-to-peer tunnels, security groups, and optional lighthouse discovery nodes.

## Features

- **Official Multi-Arch Image:** Runs `nebulaoss/nebula:1.12.0` (`amd64`/`arm64`) containing both `/nebula` and `/nebula-cert` with no third-party wrappers or extra sidecar containers.
- **Hardened Runtime:** Uses a read-only root filesystem, `no-new-privileges`, a root-owned `0755` tmpfs socket directory at `/var/run/nebula`, and native `nebula ctl` health checks over the local control socket.
- **Full TUN & Lighthouse Support:** Exposes UDP port `4242` with `NET_ADMIN` and `/dev/net/tun` enabled so the node can run as a mesh peer, relay, or lighthouse (set `tun.disabled: true` in `config.yml` for a lighthouse-only node).
- **Zero Extra Environment Variables:** Keeps all PKI paths, firewall rules, relays, DNS, and routing cleanly defined in `/config/config.yml`.

## Quick Start

Because the official distroless Nebula image requires a PKI identity and `config.yml` before startup, create your CA, node certificate, and configuration file in `<APP_DATA_DIR>/data/config` before starting the app (or copy existing credentials from your Nebula CA):

```sh
CONFIG_DIR="<APP_DATA_DIR>/data/config"
mkdir -p "$CONFIG_DIR"

# 1. Create a Certificate Authority (keep ca.key offline after signing peers)
docker run --rm -v "$CONFIG_DIR:/config" --entrypoint /nebula-cert \
  nebulaoss/nebula:1.12.0 ca -name "MyMesh" \
  -out-crt /config/ca.crt -out-key /config/ca.key

# 2. Sign the lighthouse node certificate
docker run --rm -v "$CONFIG_DIR:/config" --entrypoint /nebula-cert \
  nebulaoss/nebula:1.12.0 sign -name "lighthouse" -networks "192.168.100.1/24" \
  -ca-crt /config/ca.crt -ca-key /config/ca.key \
  -out-crt /config/host.crt -out-key /config/host.key
```

Create `$CONFIG_DIR/config.yml` (adjust values for your mesh; for a non-lighthouse peer, set `am_lighthouse: false` and populate `static_host_map` and `lighthouse.hosts`):

```yaml
pki:
  ca: /config/ca.crt
  cert: /config/host.crt
  key: /config/host.key

static_host_map: {}

lighthouse:
  am_lighthouse: true
  interval: 60
  hosts: []

listen:
  host: 0.0.0.0
  port: 4242

punchy:
  punch: true

tun:
  disabled: false
  dev: nebula1
  mtu: 1300

logging:
  level: info
  format: text

firewall:
  outbound_action: drop
  inbound_action: drop
  outbound:
    - port: any
      proto: any
      host: any
  inbound:
    - port: any
      proto: icmp
      host: any
```

Start (or restart) the app in Runtipi and verify it is healthy. Because Nebula operates over UDP port `4242`, domain exposure through Runtipi's HTTP reverse proxy is disabled (`exposable: false`); forward UDP port `4242` on your router or firewall if external peers connect to this lighthouse. You can inspect a running node using `docker exec nebula /nebula ctl -config /config/config.yml list-hostmap`.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `nebula` |

## Persistent Data

Nebula reads its configuration (`config.yml`) and PKI files (`ca.crt`, `host.crt`, `host.key`) from `${APP_DATA_DIR}/data/config` mounted at `/config` across restarts.

## Links

- [Official Website](https://nebula.defined.net)
- [Source Code (GitHub)](https://github.com/slackhq/nebula)
- [Documentation](https://nebula.defined.net/docs/)
