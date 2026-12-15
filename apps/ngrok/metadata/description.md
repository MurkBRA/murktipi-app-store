# Ngrok

**[Ngrok](https://ngrok.com)** creates secure, instant HTTPS tunnels to expose local Runtipi services or internal Docker containers to the internet without opening router ports or configuring dynamic DNS.

## Features

- **Zero-Port-Forwarding Tunnels:** Expose local services behind NAT or CGNAT safely over encrypted tunnels.
- **Static Domain Support:** Bind your Ngrok static domain (`NGROK_URL`) directly to any container or port.
- **Built-In Request Inspector:** Inspect HTTP traffic, headers, and replay webhooks live via the web dashboard on port `4040`.
- **Docker Network Ready:** Forward directly to other Runtipi containers on `tipi_main_network` (such as `runtipi-reverse-proxy:80`).

## Quick Start

Set `NGROK_AUTHTOKEN`, `NGROK_URL`, and `NGROK_TARGET` in the app configuration, then open `http://<server-ip>:4040` to inspect live tunnel requests.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `NGROK_AUTHTOKEN` | Authentication token from your Ngrok dashboard | *(empty)* |
| `NGROK_URL` | Static Ngrok domain or endpoint URL | *(empty)* |
| `NGROK_TARGET` | Target port or `host:port` to forward | `80` |
| `CONTAINER_NAME` | Custom Docker container name | `ngrok` |

## Persistent Data

Ngrok runs statelessly without persistent host volumes.

## Links

- [Official Website](https://ngrok.com)
- [Ngrok Documentation](https://ngrok.com/docs)
- [Source Code (GitHub)](https://github.com/ngrok)
