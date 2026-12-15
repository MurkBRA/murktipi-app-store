# Spiral Mining Pool

**[Spiral Pool](https://github.com/SpiralPool/Spiral-Pool)** is a high-performance solo and multi-coin cryptocurrency mining pool with Stratum V1/V2 support, auxiliary merge mining, and a real-time web dashboard powered by PostgreSQL.

## Features

- **Single & Multi-Coin Mining:** Mine a dedicated coin (`single`) or run Bitcoin (BTC), DigiByte (DGB), Litecoin (LTC), and Dogecoin (DOGE) simultaneously (`multi`).
- **Stratum V1 & V2:** Supports classic Stratum V1 plus encrypted Stratum V2 with Noise protocol (`STRATUM_V2_ENABLED`).
- **Merge Mining:** Optional auxiliary coin merge mining (such as LTC+DOGE or BTC+NMC).
- **Web Dashboard:** Real-time hashrate, worker status, and block metrics on port `1618`.

## Quick Start

Configure your blockchain node RPC/ZMQ settings (`DAEMON_HOST`, `DAEMON_RPC_PORT`, `DAEMON_ZMQ_PORT`) and payout wallet address (`POOL_ADDRESS`), then open `http://<server-ip>:1618` and point your miners to `<server-ip>:${STRATUM_PORT}`.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `POOL_MODE` | Mining mode (`single` or `multi`) | `single` |
| `POOL_COIN` | Primary coin in `single` mode | `bitcoin` |
| `POOL_ID` | Unique pool identifier for metrics | `btc_sha256_1` |
| `POOL_ADDRESS` | Primary coin payout wallet address | *(empty)* |
| `COINBASE_TEXT` | Custom coinbase transaction tag | `Mined by Spiral Pool` |
| `STRATUM_PORT` | Stratum V1 listening port | `4333` |
| `STRATUM_V2_ENABLED` | Enable encrypted Stratum V2 (`true`/`false`) | `false` |
| `DAEMON_HOST` | Blockchain node hostname or IP | `bitcoind` |
| `DAEMON_RPC_PORT` | Blockchain node RPC port | `8332` |
| `DAEMON_ZMQ_PORT` | Blockchain node ZMQ notification port | `28332` |
| `DAEMON_RPC_USER` | Node RPC username (optional with cookie auth) | *(empty)* |
| `DAEMON_RPC_PASSWORD` | Node RPC password (optional with cookie auth) | *(empty)* |
| `ENABLE_BTC` / `BTC_POOL_ADDRESS` | Enable Bitcoin and payout address in multi mode | `false` |
| `ENABLE_DGB` / `DGB_POOL_ADDRESS` | Enable DigiByte and payout address in multi mode | `false` |
| `ENABLE_LTC` / `LTC_POOL_ADDRESS` | Enable Litecoin and payout address in multi mode | `false` |
| `ENABLE_DOGE` / `DOGE_POOL_ADDRESS` | Enable Dogecoin and payout address in multi mode | `false` |
| `MERGE_MINING_ENABLED` | Enable auxiliary merge mining (`true`/`false`) | `false` |
| `DASHBOARD_ADMIN_PASSWORD` | Admin password for web dashboard | `spiraladmin` |
| `DB_PASSWORD` | Internal PostgreSQL password | `spiraldbpassword1234` |
| `DASHBOARD_CONTAINER_NAME` | Dashboard container name | `spiral-pool-dashboard` |
| `STRATUM_CONTAINER_NAME` | Stratum container name | `spiral-pool-stratum` |
| `POSTGRES_CONTAINER_NAME` | PostgreSQL container name | `spiral-pool-postgres` |

## Persistent Data

Database state, pool configuration, logs, and dashboard data are stored in `${APP_DATA_DIR}/data/` (`postgres`, `config`, `shared`, `logs`, `dashboard`).

## Links

- [Source Code (GitHub)](https://github.com/SpiralPool/Spiral-Pool)
- [Documentation](https://github.com/SpiralPool/Spiral-Pool#readme)
