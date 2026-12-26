# Independent media encryption — experimental guide

**English** | [한국어](crypto.ko.md)

Version 0.0.3 / SNR-HLS-GCM-1. OFF is available only for isolated local compatibility. Remote startup requires REQUIRED. Independent review and mobile and Tailnet acceptance are pending. Keep existing Tailscale Grants and HTTPS.

## 1. Isolated local test

Close the existing Serve route, make a consistent SQLite backup, and back up the key store separately with encryption. Startup migrates SQLite v2 to v3 and preserves cameras and history. Assign roles and camera access explicitly on the host after upgrading. If migration fails, keep remote access closed while resolving the failure or restoring a compatible image and backup pair. Use an isolated test host and set .env as follows.

```dotenv
SNR_LOCAL_DEV=1
SNR_ENABLE_TEST_SOURCE=1
SNR_CRYPTO_MODE=REQUIRED
SNR_CRYPTO_EXPERIMENTAL=1
SNR_HLS_PROTOCOL=HLS
SNR_HLS_VARIANT=fmp4
SNR_HLS_CDN_SECRET=<64 lowercase hex characters>
```

Generate a fresh value locally using `openssl rand -hex 32` or Python `secrets.token_hex(32)` and enter it in .env. Do not use the placeholder literally. This internal MediaMTX CDN credential is separate from device PSKs; never commit .env or print it. Use `docker compose config --quiet`. Docker administrators can inspect environment variables. Existing REQUIRED deployments need this setting; OFF does not.

```bash
docker compose down
docker compose up -d --build --wait
docker compose ps
```

Open http://127.0.0.1:8080 on the Host and inspect Device Key in Settings. Never expose LOCAL_DEV via Serve or LAN.

## 2. Device enrollment

From a trusted local Host terminal:

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin issue
```

On the Client select Settings → Device Key → Scan QR and physically scan the Host display. The Client origin must match the QR origin exactly. The scanner operates in browser memory without saving or uploading photographs. Camera permission and a secure context are required; physical-device compatibility remains to be tested.

For manual PC entry, `issue --manual` displays the secret payload on the local console. Transfer locally; avoid messaging, remote screen sharing, synced clipboard, terminal recording and photographs. Protect terminal scrollback.

After proof verification, approve within the 60-second issuance window:

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin list
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin approve DEVICE_ID
```

Once the key is approved, assign access from a private interactive terminal on the host. Devices can play only the cameras assigned to them.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin init-admin ADMIN_DEVICE_ID --camera CAMERA_ID
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin grant VIEWER_DEVICE_ID --role viewer --camera CAMERA_ID
```

Repeat `--camera` for each allowed camera. The supplied list replaces the previous list. Omit it to grant access to zero cameras. Designate one administrator at a time. For an empty installation, run `init-admin` without a camera and approve the first camera registration with `allow-once ADMIN_DEVICE_ID create`. After registering it, assign playback access with `grant ADMIN_DEVICE_ID --role admin --camera CAMERA_ID`.

Select Authenticate on the client and play HLS in Monitor. Reauthenticate after access changes, session expiration at 30 minutes, or backend restart. Viewer devices see assigned cameras and playback controls. Administrator history and diagnostics are limited to assigned cameras. The server checks the same permission when it receives a control or video request.

### Approve a sensitive management request

Specify the administrator device and camera from the host terminal. The approval authorizes one matching request within 60 seconds.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin allow-once ADMIN_DEVICE_ID update --camera CAMERA_ID
```

Actions are `create`, `update`, `enable`, `disable`, and `credentials`. Omit the camera for `create`. For the other actions, specify a camera assigned to the administrator. Device approval and revocation run on the host.

## 3. Recover the administrator or revoke a device

Enroll the replacement and run `approve` after proof verification. Supply the lost administrator's ID and the replacement ID, and assign the replacement's viewing list. Recovery revokes the lost device's app access immediately. Tailnet access removal belongs to the stage acceptance in 1.4.

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin recover-admin LOST_DEVICE_ID NEW_DEVICE_ID --camera CAMERA_ID
```

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin revoke DEVICE_ID
```

Subsequent requests fail; bytes already delivered or buffered cannot be recalled. Forget local key only deletes browser storage, not the server registration. Revoke an old device before issuing a replacement QR.

The local CLI reports app access, how many playback sessions ended, and the key outcome. If database or key storage needs attention, restore access to that store and retry `revoke` with the same device ID. Verify removal of the Tailnet node and rejection of a fresh connection separately. While either action is incomplete, close the affected Serve route and retest the failed action. [Stage 1 acceptance checklist](../SECURITY-STAGE-1-ACCEPTANCE.ko.md)

## 4. Remote test

Use only authorized devices on a restricted Tailnet. Disable local dev and synthetic source, set the actual owner login and HTTPS Serve origin, and recreate the entire stack. The QR origin must match that HTTPS URL. Issue a distinct QR for each device. Complete bypass, spoofing, tampering, revocation and real playback tests before any production use. Never enable Funnel or public port forwarding.

## 5. Key storage and limitations

The separate snr-keys volume contains /app/keys/store with POSIX 0700/0600 permissions. **Encryption at rest is not implemented.** Trust the Host administrator, storage encryption and backup handling. Do not put the key files in ordinary DB backups. down -v deletes both keys and DB. The PWA stores a non-extractable HKDF CryptoKey in IndexedDB; hostile same-origin JavaScript and compromised endpoints remain outside its protection. PSK/HKDF does not provide forward secrecy against later master-key compromise.

Returning to OFF requires stack recreation. A previously enrolled browser refuses implicit downgrade until the key is explicitly forgotten; revoke the device on the Host. Native Windows is not supported by the experimental POSIX key store. Use Linux or Linux containers.

[Crypto profile](../CRYPTO.md) · [Test report](../TEST-REPORT.md)
