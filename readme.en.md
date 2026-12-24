# ringo

**English** | [한국어](readme.ko.md)

> L、知っているか？ 死神はリンゴしか食べない。
>
> Now you can watch your Shinigami through your very own Note.

A lightweight, privacy-focused, self-hosted camera monitoring system for PC and mobile.

**Version: 0.0.3 · Development preview**

## Features

- Monitor: browser-based HLS/LL-HLS live video.
- Shinigami (Camera): register, configure, enable and disable cameras.
- Death Note (Playback History): SQLite-backed playback session estimates; cause of death: Heart Attack.
- Shared responsive browser/PWA client for PC and mobile.
- Diagnostics: operational faults, local journal and bounded camera recovery.
- Docker Compose deployment, local assets, no cloud video storage.
- Tailscale on the Host and remote clients; HTTPS via Serve.
- WebRTC/WHEP is experimental and disabled; independent QR device authentication and AES-256-GCM HLS are experimental and OFF by default. See [experimental guide](docs/guides/crypto.en.md).

## Architecture

Camera → FFmpeg (backend container) → MediaMTX → Nginx gateway → Browser

Control: Browser → Tailscale Serve (Host) → Nginx → FastAPI → SQLite

Three services share a dedicated network namespace; only Host loopback TCP 8080 is published. SQLite and capture logs reside in the named runtime volume. See [SDS](docs/SDS.md).

## Quick start (local synthetic video only)

Prerequisites: Git, Docker Engine 28+ or current Docker Desktop with Linux containers, Docker Compose v2 (2.20+ recommended). No host Python, Node.js, FFmpeg or Nginx installation is required.

```bash
git clone -b dev https://github.com/taegyu-heo-bigstar/ringo.git
cd ringo
cp .env.example .env
```

On PowerShell use `Copy-Item .env.example .env` instead of cp. In .env explicitly set:

```dotenv
SNR_LOCAL_DEV=1
SNR_ENABLE_TEST_SOURCE=1
```

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Open http://127.0.0.1:8080. Register the synthetic source in Shinigami (Camera) using Summon (Add Camera), select it in Monitor, then press Play.

**Never expose local development mode through Tailscale Serve or a public interface.** Stop it with `docker compose down` (data persists).

## Installation and operation

| Task | Guide |
|---|---|
| Docker installation, local setup, Linux camera mapping, Windows limitations | [Installation](docs/guides/installation.en.md) |
| Remote access, Tailscale, lifecycle, logs, backup and tests | [Operation](docs/guides/operation.en.md) |
| Native installation (including Windows DirectShow alternative) | [Native guide](docs/guides/native.en.md) |

Linux rootful Docker can map an explicit V4L2 device using compose.camera.yaml. Windows Docker Desktop does not automatically expose native DirectShow devices to Linux containers; use the synthetic source or the native alternative unless USB/IP has been verified. PC/mobile clients only require a browser and Tailscale for remote access.

## Repository layout

| Path | Responsibility |
|---|---|
| apps/server/ | FastAPI server, independent Dockerfile and pytest |
| apps/client/ | Shared PC/mobile PWA, independent Dockerfile and Node tests |
| contracts/ | Public route/status contract and shared fault catalog |
| infrastructure/ | Nginx and MediaMTX configuration |
| deployment/docker/ | Container entrypoint |
| tests/integration/ | Synthetic video HTTP integration checks |

Build separately: `docker compose build backend`, `docker compose build gateway`. Neither image builds the other application's source. Integrated Compose commands remain unchanged. See [DEPLOYMENT](docs/DEPLOYMENT.md).

## Development and verification

```bash
docker compose --profile test run --build --rm --no-deps test
```

This runs backend tests using simulated capture devices; it does not validate browser playback or physical cameras. Remote CI passed the baseline Docker build and OFF-profile HTTP integration checks. Physical devices and independent security audit remain pending.

## Design documents

[SRS](docs/SRS.md) · [FDS](docs/FDS.md) · [SDS](docs/SDS.md) · [ERD](docs/ERD.md) · [UID](docs/UID.md) · [Encryption design](docs/CRYPTO.md) · [Fault management](docs/FAULTS.md)

## Limitations

The default container profile uses LL-HLS with CPU H.264 encoding. WebRTC, external RTSP/UDP, GPU acceleration, camera capability discovery, reliable client IP/device mapping, advanced network and hardware diagnostics, real-device encrypted playback acceptance and production security validation remain pending. Session history is a client-reported playback estimate, not a complete access audit.

## License

[MIT](LICENSE). Third-party components have their own licenses.

## Recommended Tailscale version

Recommend the latest stable version at or above v1.106. The application does not enforce a minimum version, query installed versions, or show version warnings. Negotiated PQC is not independently verified.

[Stabilization / 안정화](docs/TEST-PLAN.md) · [Known issues](docs/KNOWN-ISSUES.md)
