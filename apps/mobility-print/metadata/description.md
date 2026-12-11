# PaperCut Mobility Print + CUPS (Slim Edition)

**PaperCut Mobility Print** makes it easy to share network and local CUPS printers with iOS/iPadOS, macOS, Windows, Android, and ChromeOS devices—both on your local network and remotely via **PaperCut Cloud Print**.

This custom slim image (`ghcr.io/murkbra/mobility-print`) rebuilds the `snorre0815/mobility-print` concept on a digest-pinned **`debian:trixie-slim`** base with a static Go PID 1 supervisor, removing Python 3, `supervisord`, `sudo`, `wget`, `iproute2`, `iptables`, and unused PaperCut Silver auto-updater binaries (`pc-mobility-print`, `pc-updater`, `updaterconfigtool`).

## Features Included

- **Mobility Print Admin UI (Port `9163` / HTTPS `9164`):** Manage published printers, client setup links, and PaperCut Cloud Print directly from your browser (`http://<server-ip>:9163/admin`).
- **Integrated CUPS Print Server (Port `631`):** Includes Ghostscript, driverless IPP Everywhere filters, Gutenprint drivers, and the virtual CUPS-PDF printer (`/var/spool/cups-pdf/ANONYMOUS`).
- **Zero-SSH CUPS Admin Setup:** Set `CUPS_ADMIN_PASSWORD` during install (with `CUPS_ADMIN_USER`, default `admin`) to sign straight into `https://<server-ip>:631/admin` and add printers (`ipp://<printer-ip>:631/ipp/print` or `socket://<printer-ip>:9100`).
- **Custom TLS Certificates:** Place `own.crt` and `own.key` inside `${APP_DATA_DIR}/data/cups-config/ssl/` and restart the container to deploy your own certificate automatically to both CUPS and Mobility Print.
- **Hardened Runtime & Clean Shutdown:** `mobility-print` runs as non-root **UID/GID `65532`** (`papercut`), `CUPS_ADMIN_PASSWORD` is stripped from child process environments, healthchecks run natively via `mobility-print-supervisor -healthcheck`, and `SIGTERM` shuts down both daemons cleanly.

## Requirements

- **Architecture:** `amd64` (`x86_64`) only — PaperCut distributes Mobility Print Linux binaries exclusively for 64-bit x86.
