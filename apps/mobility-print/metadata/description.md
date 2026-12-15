# Mobility Print

**[PaperCut Mobility Print](https://www.papercut.com/products/free-software/mobility-print/)** makes printing effortless from Chromebooks, iPads, iPhones, Macs, Windows, and Android devices. Paired with an integrated [CUPS](https://www.cups.org/) server, it lets you share local or network printers across your LAN without complex driver setup.

## Features

- **BYOD Printing:** Native AirPrint, Mopria, and Chrome printing support with zero client driver headaches.
- **Integrated CUPS Server:** Built-in CUPS web admin panel on port `631` to add and manage printers from your browser.
- **Virtual PDF Printer:** Includes `cups-pdf` out of the box for instant PDF output testing.
- **HTTPS & IPPS Support:** Serves the Mobility Print admin interface on `9163` and IPPS printing on `9164`.

## Quick Start

Open `http://<server-ip>:9163` for the Mobility Print admin interface, or `https://<server-ip>:631/admin` to add printers in CUPS (when `CUPS_ADMIN_PASSWORD` is configured).

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `mobility-print` |
| `CUPS_ADMIN_USER` | CUPS `lpadmin` username (used when password is set) | `admin` |
| `CUPS_ADMIN_PASSWORD` | Optional password for CUPS web admin on port `631` | *(empty)* |
| `HTTPS_PORT` | Host port for Mobility Print HTTPS/IPPS | `9164` |
| `CUPS_PORT` | Host port for CUPS web UI and IPP endpoint | `631` |

## Persistent Data

Printer configurations, spool files, PDF output, and Mobility Print state are persisted in `${APP_DATA_DIR}/data/` (`papercut`, `cups-config`, `cups-spool`, `cups-cache`, `cups-pdf`).

## Links

- [Official Website](https://www.papercut.com/products/free-software/mobility-print/)
- [CUPS Documentation](https://www.cups.org/documentation.html)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/mobility-print)
