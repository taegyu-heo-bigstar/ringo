# Installation guide — Docker Compose

**English** | [한국어](installation.ko.md) | [README](../../readme.en.md)

Version 0.0.1, development preview. Install Docker only on the Host; remote PC/mobile clients use Tailscale and a browser. This is not a validated production deployment.

## 1. Prerequisites

| Component | Requirement |
|---|---|
| Linux Host | Rootful Docker Engine 28+ and Compose v2.20+ recommended |
| Windows/macOS Host | Current Docker Desktop, Linux containers |
| Source | Git |
| Remote access | Tailscale on Host and remote devices |
| Resources | CPU H.264 encoding capability, storage for builds and DB |

Official installation references:
- Linux: https://docs.docker.com/engine/install/
- Windows: https://docs.docker.com/desktop/setup/install/windows-install/
- macOS: https://docs.docker.com/desktop/setup/install/mac-install/
- Compose: https://docs.docker.com/compose/install/
- Tailscale: https://tailscale.com/download

```bash
docker version
docker compose version
docker info
```

Ensure the daemon is running. Grant Docker access only to trusted Host administrators. Engine versions older than 28 have a documented same-L2 loopback-publishing exposure issue and are outside the baseline.

## 2. Source and environment

```bash
git clone -b dev https://github.com/taegyu-heo-bigstar/shinigami-no-ringo.git
cd shinigami-no-ringo
cp .env.example .env
```

PowerShell: `Copy-Item .env.example .env`.

For local testing edit .env:

```dotenv
SNR_LOCAL_DEV=1
SNR_ENABLE_TEST_SOURCE=1
SNR_OWNER_LOGIN=
SNR_PUBLIC_ORIGIN=
SNR_CAMERA_DEVICE=/dev/video0
```

The supplied example fails closed by default (local mode off; remote credentials/origin must be configured). Never expose local development through Serve. See the [operation guide](operation.en.md) for remote mode.

## Independent builds

```bash
docker compose build backend
docker compose build gateway
```

Each application has its own Dockerfile under apps/server or apps/client and consumes shared definitions from contracts. Integrated Compose and data paths are unchanged.

## 3. First run with synthetic video

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 backend mediamtx gateway
```

The build downloads images and npm/pip dependencies. Host Python, Node.js, FFmpeg and Nginx are not required. Direct dependencies and image tags are versioned, but transitive dependencies and image digests are not fully locked.

Once the backend is healthy, open http://127.0.0.1:8080 on the Host. Shinigami → Summon → FFmpeg synthetic test pattern → register → Monitor → select camera → Play.

If access fails, inspect container state and logs. The healthcheck verifies API and media-server responses, not successful video playback.

## 4. Physical cameras on Linux

Connect a camera and inspect its V4L2 nodes.

```bash
ls -l /dev/video*
ls -l /dev/v4l/by-id/
```

Identify the actual capture node, then set SNR_CAMERA_DEVICE in .env (for example /dev/video2). Use v4l2-ctl --list-devices and --list-formats-ext on the Host if available.

```bash
docker compose down
docker compose -f compose.yaml -f compose.camera.yaml config --quiet
docker compose -f compose.yaml -f compose.camera.yaml up -d --build
docker compose -f compose.yaml -f compose.camera.yaml exec backend ls -l /dev/video0
```

The selected camera appears as /dev/video0 inside the container. Add explicit distinct device mappings to compose.camera.yaml for additional cameras. Review registered identifiers when changing mappings so an existing camera ID does not inadvertently refer to another physical camera.

- Do not mount the entire /dev tree, Docker socket or enable privileged mode.
- Verify device permissions on Host and container. Rootless Docker, unusual cameras and GPU acceleration require separate validation.
- If reconnecting changes the device node, recreate the services and review camera registration.
- Prefer using the same -f options for lifecycle and logging commands.

## 5. Windows and macOS

Docker Desktop Linux containers do not directly access native Host camera APIs. A Windows DirectShow camera is not made available merely by using compose.camera.yaml. Test synthetic video first. USB/IP requires a supported Docker environment, appropriate camera drivers and V4L2 exposure; verify separately. Alternative: [native guide](native.en.md).

Official USB/IP reference: https://docs.docker.com/desktop/features/usbip/

## 6. Data and next steps

SQLite and FFmpeg logs are stored under /app/runtime in the snr-runtime named volume. Docker may prefix the volume name with the project name. docker compose down preserves it; down -v deletes data and must not be used for normal shutdown.

Next: [operation guide](operation.en.md) for remote access, shutdown, logs, backups and tests.

## Experimental application encryption

OFF remains default. See [crypto usage guide](crypto.en.md) for QR device enrollment and experimental AES-256-GCM complete HLS. The separate snr-keys volume needs protected backup and Host storage encryption; `docker compose down -v` removes keys and DB. Independent review and physical-device acceptance are required before production activation.
