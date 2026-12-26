# Operation guide — Docker Compose

**English** | [한국어](operation.ko.md) | [Installation guide](installation.en.md)

Version 0.0.3, development preview. Remote acceptance remains pending. Run from the repository root with the same project name and Compose overrides throughout.

## 1. Local lifecycle

```bash
docker compose up -d
docker compose ps
docker compose logs -f --tail=100 backend mediamtx gateway
docker compose down
```

down preserves the named volume; down -v deletes the database and capture logs. The other services share the gateway network namespace. Do not recreate only the gateway; apply configuration changes and upgrades with a full down/up cycle.

## 2. Remote access through Tailscale Serve on Linux

Use rootful Docker and a host [Serve implementation with Unix socket support](https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go). Keep remote access closed if the installed version cannot proxy to `unix:`. Never use TCP 8080 as a Serve target, enable Funnel or forward a public port. The Compose loopback mapping `127.0.0.1:8080` has a web listener only in local development. TCP clients cannot supply a trusted login.

1. Inspect `tailscale status` and `tailscale serve status`. Before changing modes, stop only the matching Ringo route by appending `off` to its [original Serve command](https://tailscale.com/docs/reference/tailscale-cli/serve). Preserve other routes. Reserve the HTTPS root for Ringo and restrict it to approved devices with [Grants](https://tailscale.com/docs/features/access-control/grants) and the host firewall.
2. Set the exact owner login and HTTPS origin in `.env`. Remote startup requires the experimental REQUIRED profile and a fresh private internal HLS credential. Follow the [encryption guide](crypto.en.md) for credential generation and device approval. Use a dedicated, root-owned directory outside the checkout for remote use. Compose mounts `${SNR_SERVE_DIR:-./runtime/serve}` at `/run/ringo-serve`. No untrusted user may write to this directory or replace its parents.

```dotenv
SNR_LOCAL_DEV=0
SNR_ENABLE_TEST_SOURCE=0
SNR_OWNER_LOGIN=your-login@example.com
SNR_PUBLIC_ORIGIN=https://your-host.your-tailnet.ts.net
SNR_SERVE_DIR=/run/ringo-serve
SNR_CRYPTO_MODE=REQUIRED
SNR_CRYPTO_EXPERIMENTAL=1
SNR_HLS_PROTOCOL=HLS
SNR_HLS_VARIANT=fmp4
```

3. Recreate the whole stack, preserving the DB and key volumes. Check both socket paths. Recreate the host directory at boot because `/run` is temporary.

```bash
sudo install -d -o root -g root -m 0700 /run/ringo-serve
docker compose config --quiet
docker compose down
docker compose up -d --build --wait
docker compose ps
sudo stat -c '%U %a %n' /run/ringo-serve /run/ringo-serve/private
sudo test -S /run/ringo-serve/private/ingress.sock
docker compose exec -T backend sh -c 'test -S /run/ringo-api/api.sock'
```

4. Continue only if the backend is healthy, both socket checks succeed and both directories show `root 700`. The private API volume belongs only to the gateway and backend. Treat root, Docker administrators and processes with socket access as trusted.

```bash
sudo tailscale serve --bg unix:/run/ringo-serve/private/ingress.sock
tailscale serve status
```

[Serve removes incoming identity headers](https://tailscale.com/docs/features/tailscale-serve) and supplies the authenticated login. Only the dedicated ingress socket accepts `Tailscale-User-Login`. Nginx sets `X-SNR-User` from it. FastAPI enforces the owner, origin and configured device checks. Approve devices only in a private host terminal.

Open `SNR_PUBLIC_ORIGIN` from an approved device and test Monitor. Verify that another account, a direct LAN client and requests with forged headers cannot gain access. If any check fails, turn off the Ringo route and leave it closed until retested.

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
| Ports | In remote mode, direct TCP 8080 and internal HTTP routes provide no access. No public media ports. |
| PC/mobile | Approved devices can access and play over HTTPS |
| Restart | Data persists and enabled cameras are restarted |

Docker execution and the above acceptance tests have not yet been performed.

## Independent development checks

Server and client live under apps/server and apps/client. Client build/test: `npm install --prefix apps/client`, `python apps/client/scripts/build.py`, `npm test --prefix apps/client`. OpenAPI is exported offline by server CI, not exposed over HTTP. Run `python tests/integration/smoke.py` only against an isolated local synthetic test stack, not production data or cameras. See [DEPLOYMENT](../DEPLOYMENT.md).

## Experimental application encryption

OFF remains default. See [crypto usage guide](crypto.en.md) for QR device enrollment and experimental AES-256-GCM complete HLS. The separate snr-keys volume needs protected backup and Host storage encryption; `docker compose down -v` removes keys and DB. Independent review and physical-device acceptance are required before production activation.
