# Container deployment specification (0.0.1)

Status: baseline Docker HTTP integration passed remote CI; physical device and experimental crypto acceptance tracked separately.

## Architecture

![Architecture](diagrams/images/DEPLOYMENT/01.png)

[Mermaid source](diagrams/sources/DEPLOYMENT/01.mmd)

## Services

| Service | Image/build | Responsibility |
|---|---|---|
| gateway | apps/client/Dockerfile, nginx:1.28-alpine | Static PWA and HTTP reverse proxy; owns the network namespace |
| backend | apps/server/Dockerfile runtime target, python:3.12-slim-bookworm | FastAPI, SQLite, FFmpeg, camera and session lifecycle |
| mediamtx | bluenviron/mediamtx:1.22.1 | RTSP ingest, LL-HLS distribution |
| test | apps/server/Dockerfile test target; optional profile | Isolated mock-device pytest; no production volume |

Node.js 22 and Python are used in the independent client asset build; only generated dist/ resources are copied into gateway. Server and client Dockerfiles consume only their own source plus shared contracts from the root build context. Compose service names, shared namespace, port mapping and runtime volume remain unchanged. Backend and MediaMTX share the gateway network namespace with network_mode: service:gateway. This is a deployment grouping of mutually trusted services, not a security boundary between them. Host Tailscale is intentionally outside Compose, avoiding a privileged VPN container.

Only the development gateway listens on the port mapped to host loopback 8080. The [Linux remote profile](guides/operation.en.md) receives Serve requests on a private Unix socket. Nginx connects to FastAPI through a second socket on the `snr-api` volume. The optional MediaMTX publisher callback uses a dedicated loopback listener on 8001. The [Misa analysis bridge](DISCOVERY.ko.md) permits an approved RTSP reader and optional discovery. The gateway refuses local development or Windows publishing on this bridge. Use rootful Docker Engine 28+ on Linux for remote mode.

## Startup and data

Compose starts gateway, MediaMTX, then backend. Backend waits for the MediaMTX Control API, then initializes SQLite and runs one Uvicorn worker on the selected transport with proxy headers disabled. Healthcheck tests the gateway/API route and MediaMTX Control API. Readiness does not establish actual video output. Recreate the entire stack on gateway replacement. The supervisor now attempts bounded camera recovery after observable faults; a complete MediaMTX crash or network namespace replacement is not automatically recoverable in all cases. Fault history is stored in the runtime volume. See [FAULTS](FAULTS.md).

Named volume snr-runtime mounts /app/runtime and preserves DB and capture logs across down/up. Docker local logs are size-limited; per-camera FFmpeg log rotation is pending. No recording or additional application-layer AES is enabled.

## Platform support

Linux rootful Docker with an explicitly mapped V4L2 device is the intended physical-camera baseline. The optional compose.camera.yaml maps a selected device to /dev/video0. Multiple cameras require distinct explicit mappings. Windows/macOS Docker Desktop can run synthetic-video tests; native Host cameras require a separately validated USB/IP/device path or native execution. GPU acceleration, USB/IP integration, RTSP external tests and WebRTC deployment are not configured.

## Profiles and security

Default configuration fails closed unless the owner login and HTTPS origin are set or local-only development is explicitly enabled. Local mode must never be exposed via Serve. Tailscale Grants and Host firewall rules remain mandatory for remote deployment. Raw client IP forwarding is disabled by default. The gateway strips/overwrites internal identity headers; a local trusted Host is assumed. Container secrets must not be included in build context, Git, logs or SQLite. No cryptographic protection from a compromised Host or shared namespace is claimed.

## Verification

- docker compose config --quiet
- docker compose up -d --build
- docker compose ps
- docker compose --profile test run --build --rm --no-deps test
- Manual acceptance checks in the operation guides.

None of these execution checks has yet been performed in the authoring environment; the code and configuration are development preview.

## Guides and references
- [Installation (KO)](guides/installation.ko.md), [Installation (EN)](guides/installation.en.md)
- [Operation (KO)](guides/operation.ko.md), [Operation (EN)](guides/operation.en.md)
- Docker namespace sharing: https://docs.docker.com/reference/compose-file/workload-spec/
- Docker port publishing: https://docs.docker.com/engine/network/port-publishing/
- MediaMTX: https://mediamtx.org/docs/features/configuration
- USB/IP: https://docs.docker.com/desktop/features/usbip/

## Independent builds and verification

- `docker compose build backend`
- `docker compose build gateway`
- `docker compose --profile test run --build --rm --no-deps test`
- Integration CI covers synthetic HTTP and Chromium playback plus volume persistence. Physical mobile acceptance remains manual.

### Server and client layout

The backend image uses `apps/server/src/snr_server`. The gateway serves the static build from `apps/client`. Both builds use the repository root for [shared contracts](../contracts/README.md), including the fault catalog and offline OpenAPI export. Nginx and MediaMTX configuration live in `infrastructure`, with container startup under `deployment/docker`. The server still uses some FastAPI and SQL types directly. The client uses ES modules.

When migrating a checkout from the old backend/frontend layout, stop the stack without removing volumes and take a consistent backup of SQLite and the separate key store. Record the working commit, Compose project name and volume names. Rebuild both images from the same revision and check health, camera records, synthetic playback and session history. If recovery is needed, restore the matching revision and compatible backup together. Do not attach a newer database to an older binary without a compatibility check.

## Experimental crypto profile

The optional REQUIRED profile is explicitly gated by SNR_CRYPTO_EXPERIMENTAL=1, HLS and MediaMTX fmp4. OFF remains default. snr-keys is separate from snr-runtime; the backend creates /app/keys/store with owner-only POSIX permissions. Do not delete volumes during normal shutdown. This storage does not provide encryption at rest. Nginx proxies /streams/secure/ to the bounded backend media adapter; raw HLS access is denied by authorization in REQUIRED. See [crypto guide EN](guides/crypto.en.md) / [KO](guides/crypto.ko.md).

## Repository rename

The repository is now ringo. Keep the historical Compose project name shinigami-no-ringo to preserve existing runtime and key volumes.
