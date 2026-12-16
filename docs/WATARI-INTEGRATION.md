# Watari integration (opt-in preview)

Normal Ringo operation and default Compose remain unchanged. MediaMTX RTSP normally binds to loopback in the shared gateway namespace. The explicit override allows authenticated read access from a private Docker bridge. No RTSP port is published, API and HLS remain loopback, and local publishing permissions remain unchanged. The managed account can read only live/camera-1. A trusted single-host network is assumed; this does not provide RTSP encryption.

## Setup
Create the private media network once (shared with Misa):
```sh
docker network create --internal --label watari.security_isolatable=true watari-media
```
Set RINGO_RTSP_USER and a strong independent RINGO_RTSP_PASSWORD (at least 32 characters) in the operator environment. Supply the same values to Misa, not Watari's database. Generate the configuration outside the repository:
```sh
export RINGO_MANAGED_MTX_CONFIG=/absolute/private/path/mediamtx-watari.yml
python scripts/make-watari-mediamtx-config.py "$RINGO_MANAGED_MTX_CONFIG"
export RINGO_ID=ringo-01
docker compose -f compose.yaml -f compose.watari.yaml up -d --build
```
MediaMTX config contains a SHA-256 password hash, not the plaintext; protect the file nonetheless. See https://mediamtx.org/docs/features/authentication and https://mediamtx.org/docs/features/configuration. Never expose this bridge to untrusted containers; use TLS/VPN across hosts.

Register only the gateway's exact Docker ID as the logical Ringo instance. The gateway is the shared network-namespace owner; stopping it is not the same as stopping the entire Compose project or all processes. MediaMTX/backend have no Watari management labels because they are coupled to the gateway. Full Ringo group lifecycle and group quarantine are not implemented; use operator Compose controls when required. Watari security termination is container-scoped only. The managed override sets restart policies to no. Multiple Ringo instances require distinct Compose project names, aliases, HTTP ports and camera devices. Actual camera→Misa streaming and runtime verification remain untested.

Version contract and inspection: [VERSIONING.md](VERSIONING.md).
