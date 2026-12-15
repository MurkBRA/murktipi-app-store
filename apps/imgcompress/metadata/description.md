# ImgCompress

**[ImgCompress](https://imgcompress.karimzouine.com)** is a fast, self-hosted batch image compressor with a clean web interface. Optimize JPEG, PNG, WebP, AVIF, and SVG files locally without uploading private images to third-party cloud services.

## Features

- **Multi-Format Optimization:** Supports JPEG, PNG, WebP, AVIF, and SVG compression with quality controls.
- **Batch Processing:** Drag and drop multiple images and download compressed results individually or as a ZIP archive.
- **Privacy-First:** All image processing happens locally inside your own server.
- **Apprise Notifications:** Optional batch completion alerts via `NOTIFY_URL`.

## Quick Start

Open `http://<server-ip>:3001` in your browser and drag and drop images to start compressing.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `imgcompress` |
| `MAX_UPLOAD_SIZE_MB` | Maximum upload size limit in megabytes | *(empty)* |
| `WEB_WORKERS` | Web worker concurrency (`auto` or integer) | *(empty)* |
| `DISABLE_LOGO` | Hide the sidebar mascot (`true`/`false`) | *(empty)* |
| `DISABLE_STORAGE_MANAGEMENT` | Disable automatic temporary cleanup (`true`/`false`) | *(empty)* |
| `DISABLE_UPDATE_CHECK` | Disable GitHub update checks (`true`/`false`) | *(empty)* |
| `NOTIFY_URL` | Optional Apprise URL for completion alerts | *(empty)* |
| `PUBLIC_BASE_URL` | Optional public base URL for notification links | *(empty)* |

## Persistent Data

Processed images are handled in temporary storage and automatically cleaned up unless `DISABLE_STORAGE_MANAGEMENT=true`.

## Links

- [Official Website](https://imgcompress.karimzouine.com)
- [Source Code (GitHub)](https://github.com/karimz1/imgcompress)
