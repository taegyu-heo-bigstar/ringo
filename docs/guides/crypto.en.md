# Independent media encryption — experimental guide

**English** | [한국어](crypto.ko.md)

Version 0.0.2 / SNR-HLS-GCM-1. OFF by default. This is a development preview without independent security audit or real mobile/Tailnet acceptance. Keep existing Tailscale Grants and HTTPS.

## 1. Isolated local test

Back up existing data and keys, disable existing Serve, and use an isolated test Host. Set .env:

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

Select Authenticate on the Client and play HLS in Monitor. Native HLS and LL-HLS fallback are forbidden in REQUIRED mode. Reauthenticate after the 30-minute session lifetime or a backend restart.

## 3. Revoke a device

```bash
docker compose exec backend python -m snr_server.infrastructure.crypto.local_admin revoke DEVICE_ID
```

Subsequent requests fail; bytes already delivered or buffered cannot be recalled. Forget local key only deletes browser storage, not the server registration. Revoke an old device before issuing a replacement QR.

## 4. Remote test

Use only authorized devices on a restricted Tailnet. Disable local dev and synthetic source, set the actual owner login and HTTPS Serve origin, and recreate the entire stack. The QR origin must match that HTTPS URL. Issue a distinct QR for each device. Complete bypass, spoofing, tampering, revocation and real playback tests before any production use. Never enable Funnel or public port forwarding.

## 5. Key storage and limitations

The separate snr-keys volume contains /app/keys/store with POSIX 0700/0600 permissions. **Encryption at rest is not implemented.** Trust the Host administrator, storage encryption and backup handling. Do not put the key files in ordinary DB backups. down -v deletes both keys and DB. The PWA stores a non-extractable HKDF CryptoKey in IndexedDB; hostile same-origin JavaScript and compromised endpoints remain outside its protection. PSK/HKDF does not provide forward secrecy against later master-key compromise.

Returning to OFF requires stack recreation. A previously enrolled browser refuses implicit downgrade until the key is explicitly forgotten; revoke the device on the Host. Native Windows is not supported by the experimental POSIX key store. Use Linux or Linux containers.

[Crypto profile](../CRYPTO.md) · [Test report](../TEST-REPORT.md)
