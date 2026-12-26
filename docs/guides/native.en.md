# Native installation and operation (alternative to Docker)

**English** | [한국어](native.ko.md)

> L、知っているか？ 死神はリンゴしか食べない。
>
> Now you can watch your Shinigami through your very own Note.

A lightweight, privacy-focused, self-hosted camera monitoring system.

**Version 0.0.3 · Development preview**

Docker Compose is now the preferred deployment path. This guide preserves the native alternative for direct Windows camera capture and manual development. See [Docker installation](installation.en.md).

## Features

- Monitor: browser-based live playback via HLS/LL-HLS.
- Shinigami: register, configure, enable and disable camera devices.
- Death Note (Playback History): SQLite-backed playback session history. Cause of death: Heart Attack.
- Local-first PWA assets, Tailscale access, no cloud video storage.
- WebRTC/WHEP adapter is experimental and disabled by default.
- This native guide covers the default OFF profile. See the [experimental encryption guide](crypto.en.md) for the Docker profile.

## Architecture

Camera → FFmpeg → MediaMTX → Browser Player

Control: Browser → Tailscale Serve → Nginx → FastAPI → SQLite

FastAPI checks access on each HLS response. See [SDS](../SDS.md) for the design.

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

## Remote access on Linux

Use a dedicated Linux host with [Unix socket support in Serve](https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go). Follow the [remote access checks](operation.en.md) for Tailnet Grants, the firewall, HTTPS and shutdown of the matching Ringo route. Preserve other Serve routes. Stop the local development servers first. Use separate paths and processes from any Docker deployment.

As administrator, create the socket directories under trusted parents on each boot. This example assumes a dedicated non-root `ringo` user and group. Restrict the service account and its files to trusted operators. Anyone running as that user or as root can reach both sockets.

```bash
sudo install -d -o root -g root -m 0711 /run/ringo-serve
sudo install -d -o ringo -g ringo -m 0700 /run/ringo-serve/private /run/ringo-api
```

Run MediaMTX on loopback with `MTX_HLSVARIANT=fmp4`. Use the same private internal credential for `MTX_HLSCDNSECRET` and `SNR_HLS_CDN_SECRET` in the respective service environments. Generate and supply it privately as described in the [encryption guide](crypto.en.md). Run Uvicorn as `ringo` from the prepared checkout with the virtual environment active. Substitute your login and exact HTTPS origin.

```bash
export SNR_LOCAL_DEV=0 SNR_ENABLE_TEST_SOURCE=0
export SNR_OWNER_LOGIN=your-login@example.com
export SNR_PUBLIC_ORIGIN=https://your-host.your-tailnet.ts.net
export SNR_CRYPTO_MODE=REQUIRED SNR_CRYPTO_EXPERIMENTAL=1 SNR_HLS_PROTOCOL=HLS
python -m uvicorn snr_server.main:app --app-dir apps/server/src --uds /run/ringo-api/api.sock --workers 1 --no-proxy-headers
```

In another terminal under the same service account, start the remote Nginx configuration. The local `nginx.conf` uses loopback TCP for development and never forwards a trusted identity.

```bash
nginx -p "$PWD/" -c infrastructure/nginx/nginx.serve.conf -t
nginx -p "$PWD/" -c infrastructure/nginx/nginx.serve.conf
test -S /run/ringo-api/api.sock && test -S /run/ringo-serve/private/ingress.sock
```

Only after all checks pass, enable the dedicated socket in an administrator terminal. Keep remote access closed if Unix socket forwarding is unavailable. Never expose TCP 8080 via Serve or enable Funnel.

```bash
sudo tailscale serve --bg unix:/run/ringo-serve/private/ingress.sock
tailscale serve status
```

[Serve removes client identity headers](https://tailscale.com/docs/features/tailscale-serve). Nginx accepts the verified login only on the private ingress socket and contacts FastAPI on the API socket. Keep MediaMTX ports private. Verify approved HTTPS playback and rejection of other accounts, direct TCP requests and forged headers. Real-device acceptance remains pending.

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
