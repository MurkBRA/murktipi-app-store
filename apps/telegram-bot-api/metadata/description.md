# Telegram Bot API

**[Telegram Bot API](https://core.telegram.org/bots/api#using-a-local-bot-api-server)** runs an official local HTTP server for Telegram bots using [aiogram/telegram-bot-api](https://github.com/aiogram/telegram-bot-api). Hosting your own Bot API server removes the 20 MB download / 50 MB upload file limits (increasing them up to 2 GB) and lowers webhook latency.

## Features

- **Large File Support:** Upload and download files up to 2 GB instead of the cloud API's 50 MB / 20 MB limits.
- **Local File Path Mode:** Access downloaded files directly on disk when `TELEGRAM_LOCAL=1`.
- **High-Throughput Webhooks:** Supports local HTTP webhook endpoints and custom `max_connections` limits.
- **Built-In Statistics:** Optional HTTP stats endpoint on port `2627`.

## Quick Start

Obtain your `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` from [my.telegram.org](https://my.telegram.org), configure them in Runtipi, and point your bot library to `http://<server-ip>:2627`.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `TELEGRAM_API_ID` | Telegram client API ID from `my.telegram.org` | *(empty)* |
| `TELEGRAM_API_HASH` | Telegram client API Hash from `my.telegram.org` | *(empty)* |
| `TELEGRAM_LOCAL` | Enable local request/file access mode (`1` or `0`) | `1` |
| `TELEGRAM_HTTP_PORT` | Internal HTTP port inside the container | `2627` |
| `TELEGRAM_STAT` | Enable HTTP statistics endpoint (`1` or `0`) | `1` |
| `TELEGRAM_VERBOSITY` | Log verbosity level (`0` = minimal) | `0` |
| `CONTAINER_NAME` | Custom Docker container name | `telegram-bot-api` |

## Persistent Data

Bot API state and downloaded local files are persisted across restarts in `${APP_DATA_DIR}/data` (`/var/lib/telegram-bot-api`).

## Links

- [Local Bot API Documentation](https://core.telegram.org/bots/api#using-a-local-bot-api-server)
- [Telegram API Credentials (my.telegram.org)](https://my.telegram.org)
- [Container Image (aiogram/telegram-bot-api)](https://github.com/aiogram/telegram-bot-api)
- [Official TDLib Bot API Source](https://github.com/tdlib/telegram-bot-api)
