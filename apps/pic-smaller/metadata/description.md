# Pic Smaller

**[Pic Smaller](https://picsmaller.com)** is an open-source, privacy-friendly image compression web app that runs compression entirely in your browser using WebAssembly. Shrink JPEG, PNG, WebP, AVIF, SVG, and GIF files instantly with zero server uploads.

## Features

- **100% Client-Side Compression:** Uses WebAssembly codecs so images never leave your device.
- **Wide Format Support:** Compresses JPEG, PNG, WebP, AVIF, SVG, and GIF files with real-time visual diff comparison.
- **Batch Download:** Process multiple images at once and export them individually or as a ZIP archive.
- **Ultra-Lightweight Container:** Served as static assets with minimal memory and CPU footprint.

## Quick Start

Open `http://<server-ip>:3002` in your browser and drop your images onto the workspace to compare and download compressed files.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `pic-smaller` |

## Persistent Data

All image compression runs locally in the user's browser; no files are stored on the server.

## Links

- [Official Website](https://picsmaller.com)
- [Source Code (GitHub)](https://github.com/joye61/pic-smaller)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/pic-smaller)
