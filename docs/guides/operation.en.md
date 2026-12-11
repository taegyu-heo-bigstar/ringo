# Operation guide — Docker Compose

**English** | [한국어](operation.ko.md) | [Installation guide](installation.en.md)

Version 0.0.1, development preview. Remote integration and security validation remain pending. Run commands from the repository root; add the same -f options if using the camera override.

## 1. Local lifecycle

```bash
docker compose up -d
docker compose ps
docker compose logs -f --tail=100 backend mediamtx gateway
docker compose down
```

down preserves the named volume; down -v deletes the database and capture logs. The other services share the gateway network namespace. Do not recreate only the gateway; apply configuration changes and upgrades with a full down/up cycle.

## 2. Tailscale remote access

Install and sign in to Tailscale on the Host and remote PC/mobile devices. Restrict access to approved Tailnet devices with Grants and firewall rules. Remove preexisting overly broad permissions. Do not enable Funnel or public port forwarding.

```bash
tailscale status
tailscale serve status
```

Confirm the Host's Tailnet DNS name and HTTPS availability. Edit .env using your actual values.

```dotenv
SNR_LOCAL_DEV=0
SNR_ENABLE_TEST_SOURCE=0
SNR_OWNER_LOGIN=your-login@example.com
SNR_PUBLIC_ORIGIN=https://your-host.your-tailnet.ts.net
```

When switching from local testing, first stop the existing Serve route, then recreate the Compose stack and check its status.

```bash
docker compose down
docker compose up -d --build
docker compose ps
```

After verifying the access policy and Host configuration:

```bash
tailscale serve --bg http://127.0.0.1:8080
tailscale serve status
```

Review existing Serve routes before changing them. Open the HTTPS URL matching SNR_PUBLIC_ORIGIN from an approved remote device. Supported browsers can install the PWA; actual mobile playback and installation have not been tested.

- Only Host loopback TCP 8080 is published. MediaMTX API/RTSP/HLS and FastAPI listen on loopback inside the shared namespace.
- Nginx overwrites X-SNR-User using Serve's Tailscale-User-Login header. Remote mode rejects missing or nonmatching identity.
- Host-local processes and shared-namespace processes are trusted. This design does not independently authenticate an attacker with access to the local gateway.
- Test access denial from unapproved Tailnet devices and the LAN. Forwarded IP headers are not trusted by default; user identity is not device identity.
- The baseline uses LL-HLS only. Verify Apple playback over HTTPS separately. WebRTC and external RTSP/UDP ports remain disabled/unpublished.

Tailscale references: https://tailscale.com/docs/features/tailscale-serve and https://tailscale.com/docs/features/access-control/grants

## 3. Logs and status

```bash
docker compose ps
docker compose logs --tail=200 backend
docker compose logs --tail=200 mediamtx
docker compose logs --tail=200 gateway
docker compose exec backend ls -l /app/runtime/logs
```

Container logs use Docker's size-limited local logging driver. Per-camera FFmpeg file logs reside separately in the named volume; automatic 30-day retention has not been implemented. Never commit logs or databases containing personal information.

Diagnostics exposes recent faults and observed resource values. The server attempts up to three camera restarts, with manual Retry available after exhaustion. Fault journal: /app/runtime/logs/faults.jsonl (rotated). See [FAULTS](../FAULTS.md) for codes, thresholds and limitations.

## 4. Updates and recovery

```bash
git switch dev
git pull --ff-only origin dev
docker compose down
docker compose up -d --build
docker compose ps
```

Back up the database before schema-changing updates. Check device mapping, competing camera applications, FFmpeg logs and supported capture settings when a camera fails. After a media-server restart, an exited FFmpeg process may require camera Retry or a full stack restart.

## 5. Database backup

Create a consistent SQLite snapshot after the database exists.

```bash
docker compose exec -T backend python -c "import sqlite3; s=sqlite3.connect('/app/runtime/data/shinigami.db'); d=sqlite3.connect('/app/runtime/data/backup.db'); s.backup(d); d.close(); s.close()"
docker compose cp backend:/app/runtime/data/backup.db ./shinigami-backup.db
```

Treat backups as private data and store them securely. Restore only while the backend is stopped and DB/WAL/SHM files are not open, using a validated procedure that preserves the original volume. No automated restore script exists yet.

## 6. Tests

```bash
docker compose config --quiet
docker compose --profile test run --build --rm --no-deps test
```

The isolated test container runs pytest with simulated capture devices and no production volume. Also perform manual acceptance tests.

| Check | Acceptance criterion |
|---|---|
| Synthetic video | First frame and stop work |
| Linux camera | Registration, playback and disconnect error |
| Sessions | Start, close, timeout and persistence |
| Access control | Reject unapproved remote devices and LAN access |
| Ports | No published media/control ports other than Host loopback 8080 |
| PC/mobile | Approved devices can access and play over HTTPS |
| Restart | Data persists and enabled cameras are restarted |

Docker execution and the above acceptance tests have not yet been performed.

## Independent development checks

Server and client live under apps/server and apps/client. Client build/test: `npm install --prefix apps/client`, `python apps/client/scripts/build.py`, `npm test --prefix apps/client`. OpenAPI is exported offline by server CI, not exposed over HTTP. Run `python tests/integration/smoke.py` only against an isolated local synthetic test stack, not production data or cameras. See [REFACTORING](../REFACTORING.md).

## Experimental application encryption

OFF remains default. See [crypto usage guide](crypto.en.md) for QR device enrollment and experimental AES-256-GCM complete HLS. The separate snr-keys volume needs protected backup and Host storage encryption; `docker compose down -v` removes keys and DB. Independent review and physical-device acceptance are required before production activation.
