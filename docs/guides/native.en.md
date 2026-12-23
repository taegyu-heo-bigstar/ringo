# Native installation and operation (alternative to Docker)

**English** | [한국어](native.ko.md)

> L、知っているか？ 死神はリンゴしか食べない。
>
> Now you can watch your Shinigami through your very own Note.

A lightweight, privacy-focused, self-hosted camera monitoring system.

**Version: 0.0.2 · Development preview**

Docker Compose is now the preferred deployment path. This guide preserves the native alternative for direct Windows camera capture and manual development. See [Docker installation](installation.en.md).

## Features

- Monitor: browser-based live playback via HLS/LL-HLS.
- Shinigami: register, configure, enable and disable camera devices.
- Death Note (Playback History): SQLite-backed playback session history. Cause of death: Heart Attack.
- Local-first PWA assets, Tailscale access, no cloud video storage.
- WebRTC/WHEP adapter is experimental and disabled by default.
- Optional independent application encryption is designed, not implemented.

## Architecture

Camera → FFmpeg → MediaMTX → Browser Player

Control: Browser → Tailscale Serve → Nginx → FastAPI → SQLite

The management API does not relay video. See [SDS](../SDS.md) for the design.

## Local development

Prerequisites: Python 3.11+, Node.js/npm (asset preparation only), FFmpeg with libx264, MediaMTX 1.22.x, Nginx with auth_request. Linux and Windows camera discovery are initial targets; real hardware compatibility has not been verified.

Run from the repository root.

```bash
git clone -b dev https://github.com/taegyu-heo-bigstar/ringo.git
cd ringo
python -m venv .venv
source .venv/bin/activate
python -m pip install -r apps/server/requirements-dev.txt
npm install --prefix apps/client
python apps/client/scripts/build.py --prepare-runtime
```

On Windows PowerShell, activate using `.venv\Scripts\Activate.ps1` or directly use the virtual environment's Python.

Start MediaMTX in one terminal:

```bash
mediamtx infrastructure/mediamtx/mediamtx.yml
```

Start the API in another terminal (local development only):

```bash
SNR_LOCAL_DEV=1 SNR_ENABLE_TEST_SOURCE=1 python -m uvicorn snr_server.main:app --app-dir apps/server/src --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

PowerShell equivalent:

```powershell
$env:SNR_LOCAL_DEV="1"
$env:SNR_ENABLE_TEST_SOURCE="1"
python -m uvicorn snr_server.main:app --app-dir apps/server/src --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

Start Nginx with the repository as its prefix (absolute path ending in a separator):

```bash
nginx -p "$PWD/" -c infrastructure/nginx/nginx.conf -t
nginx -p "$PWD/" -c infrastructure/nginx/nginx.conf
```

PowerShell: `nginx -p "$($PWD.Path)/" -c infrastructure/nginx/nginx.conf`.

Open http://127.0.0.1:8080. In Shinigami (Camera), use Summon (Add Camera) to register the synthetic test source or an available camera, then select it in Monitor and press Play. Default LL-HLS is a provisional profile. Stop Nginx with the same prefix and `-s stop`; stop Uvicorn and MediaMTX in their terminals. Runtime files are ignored by Git.

**Never expose a local-development instance to a network or use Tailscale Serve with SNR_LOCAL_DEV=1.**

## Remote access (deployment checklist; not yet integration-tested)

- Disable local development and test source. Set SNR_OWNER_LOGIN to the exact Tailscale user login and SNR_PUBLIC_ORIGIN to the HTTPS Serve URL.
- Keep API/Nginx/MediaMTX HTTP and RTSP listeners on loopback. Run Uvicorn with one worker and --no-proxy-headers. Do not publish those ports.
- Configure Tailscale Grants to restrict access to your authorized devices; remove overly broad allow rules. Verify IPv4/IPv6 firewall exposure.
- Only after checking the policy, use `tailscale serve --bg http://127.0.0.1:8080`. Do not enable Funnel.
- Nginx passes Serve's identity header to FastAPI. A trusted local Host is assumed. Verify unauthorized access and header spoofing tests before relying on remote deployment.
- Raw forwarded IPs are deliberately not trusted by default; unavailable IP and device identity are recorded as unknown.
- WebRTC is disabled by default. Enabling it requires explicit Tailnet-only ICE listener/address, firewall and WHEP proxy interoperability verification. Native RTSP is loopback-only in the baseline.

## Tests

```bash
python -m pytest apps/server -q
```

The test suite uses simulated capture devices; it does not prove physical-camera, browser, Tailscale or MediaMTX integration. Test execution results have not been established for this preview.

## Documentation

[SRS](../SRS.md) · [FDS](../FDS.md) · [SDS](../SDS.md) · [ERD](../ERD.md) · [UID](../UID.md) · [Encryption design](../CRYPTO.md)

## Limitations

Initial implementation; platform-specific device capability probing, reliable IP/device identity mapping, full protocol benchmarks, operational diagnostics, complete playback recovery and independent media encryption remain pending. Session history is a client-reported playback estimate, not a complete media-access audit. No production security validation has been performed.

## License

[MIT](../../LICENSE). Third-party components are subject to their respective licenses.
