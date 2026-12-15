# Technitium DNS Server

**[Technitium DNS Server](https://technitium.com/dns/)** is an open-source authoritative and recursive DNS server built for privacy, security, and network-wide ad blocking. Supports DNS-over-TLS (DoT), DNS-over-HTTPS (DoH), DNS-over-QUIC (DoQ), and DNSSEC out of the box.

## Features

- **Network-Wide Ad & Tracker Blocking:** Subscribe to blocklists to filter ads, telemetry, and malware domains across all devices.
- **Encrypted DNS Protocols:** Built-in support for DoH, DoT, DoQ, and DNSSEC validation.
- **Full Authoritative & DHCP Server:** Host local DNS zones, split-horizon records, and manage local DHCP leases from one console.
- **Web Admin Console:** Real-time query logs, statistics charts, and zone editor on port `5380`.

## Quick Start

Open `http://<server-ip>:5380` in your browser and sign in with username `admin` and the password configured in `DNS_SERVER_ADMIN_PASSWORD`. Point your router or devices to `<server-ip>` on port `53` for DNS resolution.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `DNS_SERVER_DOMAIN` | Primary FQDN domain name for the DNS server | `technitium-dns` |
| `DNS_SERVER_RECURSION` | Policy governing DNS recursion | `Allow` |
| `DNS_SERVER_ADMIN_PASSWORD` | Admin password for the DNS web console | *(configured at install)* |
| `CONTAINER_NAME` | Custom Docker container name | `technitium-dns` |

## Persistent Data

DNS zones, blocklists, settings, and query logs are persisted in `${APP_DATA_DIR}/data/config` (`/etc/dns`) and `${APP_DATA_DIR}/data/logs` (`/var/log/technitium/dns`).

## Links

- [Official Website](https://technitium.com/dns/)
- [Source Code (GitHub)](https://github.com/TechnitiumSoftware/DnsServer)
- [Documentation](https://github.com/TechnitiumSoftware/DnsServer/blob/master/APIDOCS.md)
