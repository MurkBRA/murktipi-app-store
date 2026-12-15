# Email OAuth2 Proxy UI

**Email OAuth2 Proxy UI** is a web management dashboard for [Email OAuth2 Proxy](https://github.com/simonrob/email-oauth2-proxy). It lets you inspect accounts, manage OAuth2 authorizations, edit `emailproxy.config`, view live logs, and control the proxy container without manual CLI edits.

## Features

- **Visual Account & Config Management:** Add, edit, and monitor OAuth2 email accounts and proxy ports directly in the web UI.
- **Interactive OAuth2 Authorization:** Complete Microsoft 365 and Google OAuth2 authorization flows from your browser.
- **Live Container Control:** Restart the proxy container, toggle debug mode (`SIGUSR1`), and inspect logs in real time.
- **Optional Session Authentication:** Protect dashboard access with `ADMIN_USER` and `ADMIN_PASSWORD`.

## Quick Start

Open `http://<server-ip>:8090` in your browser. Make sure `PROXY_STORE_ID`, `PROXY_HOST`, and `PROXY_CONTAINER` match your existing Email OAuth2 Proxy installation in Runtipi.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `PROXY_STORE_ID` | Runtipi store subfolder of `email-oauth2-proxy` (`migrated` or `runtipi`) | `migrated` |
| `PROXY_HOST` | Docker network hostname of `email-oauth2-proxy` | `email-oauth2-proxy` |
| `PROXY_CONTAINER` | Exact Docker container name of `email-oauth2-proxy` | `email-oauth2-proxy` |
| `ADMIN_USER` | Web UI login username (used when `ADMIN_PASSWORD` is set) | `admin` |
| `ADMIN_PASSWORD` | Optional password to protect the Web UI | *(empty)* |
| `CONTAINER_NAME` | Custom Docker container name | `email-oauth2-proxy-ui` |

## Persistent Data

Reads and edits the shared `emailproxy.config` directly inside `${ROOT_FOLDER_HOST}/app-data/${PROXY_STORE_ID}/email-oauth2-proxy/data/config` (`/config`).

## Links

- [Email OAuth2 Proxy (Upstream)](https://github.com/simonrob/email-oauth2-proxy)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/email-oauth2-proxy-ui)
- [Store Repository](https://github.com/MurkBRA/murktipi-app-store)
