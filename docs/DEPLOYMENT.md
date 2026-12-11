# Container deployment specification (0.0.1)

Status: baseline Docker HTTP integration passed remote CI; physical device and experimental crypto acceptance tracked separately.

## Architecture

```mermaid
flowchart LR
    C[PC / mobile browser] <-->|Tailnet + HTTPS| T[Tailscale Serve on Host]
    T -->|127.0.0.1:8080| G
    subgraph NS[Compose shared network namespace]
        G[Nginx gateway :8080]
        B[FastAPI :8000 / FFmpeg]
        M[MediaMTX :8554 / :8888 / :9997]
        G <-->|localhost| B
        G <-->|localhost HLS| M
        B -->|RTSP TCP localhost| M
        B -->|Control API localhost| M
    end
    D[Explicit V4L2 device] --> B
    B --> V[(Named volume snr-runtime)]
```

## Services

| Service | Image/build | Responsibility |
|---|---|---|
| gateway | apps/client/Dockerfile, nginx:1.28-alpine | Static PWA and HTTP reverse proxy; owns the network namespace |
| backend | apps/server/Dockerfile runtime target, python:3.12-slim-bookworm | FastAPI, SQLite, FFmpeg, camera and session lifecycle |
| mediamtx | bluenviron/mediamtx:1.22.1 | RTSP ingest, LL-HLS distribution |
| test | apps/server/Dockerfile test target; optional profile | Isolated mock-device pytest; no production volume |

Node.js 22 and Python are used in the independent client asset build; only generated dist/ resources are copied into gateway. Server and client Dockerfiles consume only their own source plus shared contracts from the root build context. Compose service names, shared namespace, port mapping and runtime volume remain unchanged. Backend and MediaMTX share the gateway network namespace with network_mode: service:gateway. This preserves existing loopback-only contracts without exposing a new backend listener. This is a deployment grouping of mutually trusted services, not a security boundary between them. Host Tailscale is intentionally outside Compose, avoiding a privileged VPN container.

Only gateway has a published port: Host 127.0.0.1:8080. The dedicated bridge must not be joined by unrelated containers. Do not use host networking or privileged mode. The backend and MediaMTX drop all Linux capabilities; device access is explicit. The initial deployment assumes a trusted rootful Docker Host, and Docker Engine >=28 or current Docker Desktop.

## Startup and data

Compose starts gateway, MediaMTX, then backend. Backend waits for the MediaMTX Control API, then initializes SQLite and runs Uvicorn on loopback with a single worker and no proxy headers. Healthcheck tests the gateway/API route and MediaMTX Control API. Readiness does not establish actual video output. Recreate the entire stack on gateway replacement. The supervisor now attempts bounded camera recovery after observable faults; a complete MediaMTX crash or network namespace replacement is not automatically recoverable in all cases. Fault history is stored in the runtime volume. See [FAULTS](FAULTS.md).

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
- Integration CI runs isolated synthetic playback HTTP and volume persistence checks. Actual browser/physical device tests remain manual.

See [REFACTORING](REFACTORING.md).

## Experimental crypto profile

The optional REQUIRED profile is explicitly gated by SNR_CRYPTO_EXPERIMENTAL=1, HLS and MediaMTX fmp4. OFF remains default. snr-keys is separate from snr-runtime; the backend creates /app/keys/store with owner-only POSIX permissions. Do not delete volumes during normal shutdown. This storage does not provide encryption at rest. Nginx proxies /streams/secure/ to the bounded backend media adapter; raw HLS access is denied by authorization in REQUIRED. See [crypto guide EN](guides/crypto.en.md) / [KO](guides/crypto.ko.md).

## Tailscale version advisory and repository rename

Repository is now ringo. Keep historical Compose project name shinigami-no-ringo to preserve existing runtime and key volumes. Host-side optional check passes a sanitized daemon version snapshot only; the browser uses local manual entry. No hard version gate or daemon socket access. [Guide](guides/tailscale-version.en.md).
