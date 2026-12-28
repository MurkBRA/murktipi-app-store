# Stirling-PDF

**[Stirling-PDF](https://github.com/Stirling-Tools/Stirling-PDF)** is a locally hosted web platform for editing, converting, merging, splitting, signing, redacting, and OCR-processing PDF documents through both a modern browser UI and a REST API.

## Features

- **Complete PDF Toolbox:** Merge, split, compress, rotate, watermark, sign, redact, annotate, compare, validate PDF/UA, and convert PDFs to and from Office formats using JPDFium, PDFBox, veraPDF, Ghostscript `10.08.0`, QPDF `12.4.2`, Poppler, minimal static `unpaper 7.0.0`, and `pngquant`.
- **Full OCR Support:** Ships OCRmyPDF and Tesseract CLI with preinstalled `eng`, `deu`, `fra`, `por`, `chi_sim`, and `osd` language packs, plus support for dropping additional `.traineddata` files into `/usr/share/tessdata`.
- **Authentication & Auto Form Detection:** Includes the full security stack (optional login, roles, API keys, SAML/OAuth2) and the ONNX Runtime engine for Auto Form Detection, downloading the verified model on demand into `/configs`.
- **Clean Multi-Arch Image:** Built on Debian Trixie (`amd64`/`arm64`) with a custom `jlink` JRE 25, deduplicated fonts, precompressed Brotli (`.br`) static bundles (duplicate `.gz` removed; `text/javascript` dynamic fallback enabled), and a minimal static `unpaper` without FFmpeg video/audio codec bloat.

## Quick Start

Open `http://<server-ip>:8082` (or your configured Runtipi reverse proxy URL) in your browser. If `SECURITY_ENABLELOGIN` is set to `true`, sign in using the default initial credentials (`admin` / `stirling`) and change the password immediately.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `CONTAINER_NAME` | Custom Docker container name | `stirling-pdf` |
| `SECURITY_ENABLELOGIN` | Enable user authentication, roles, and API keys (`true` or `false`) | `false` |
| `PUID` | User ID owning files inside persistent volumes | `1000` |
| `PGID` | Group ID owning files inside persistent volumes | `1000` |
| `SYSTEM_DEFAULTLOCALE` | Default interface locale (for example, `pt-BR` or `en-US`) | *(upstream default)* |
| `SYSTEM_ROOTURIPATH` | Optional URL subpath prefix for reverse proxies | *(root `/`)* |
| `MEM_LIMIT` | Container memory limit used for dynamic JVM heap sizing | `4g` |
| `JAVA_CUSTOM_OPTS` | Extra JVM flags appended to the default runtime options | *(empty)* |

## Persistent Data

Application settings, database files, downloaded form-detection models, and optional AOT caches are persisted in `${APP_DATA_DIR}/data/configs`, alongside `logs`, `customFiles`, `pipeline`, `storage`, and custom OCR `tessdata` subdirectories under `${APP_DATA_DIR}/data`.

## Links

- [Official Website](https://www.stirlingpdf.com)
- [Source Code (GitHub)](https://github.com/Stirling-Tools/Stirling-PDF)
- [Documentation](https://docs.stirlingpdf.com)
- [Image Source (murktipi-app-store)](https://github.com/MurkBRA/murktipi-app-store/tree/main/packages/stirling-pdf)
