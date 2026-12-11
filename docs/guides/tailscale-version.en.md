# Tailscale version advisory

Recommend the latest stable version at or above 1.106.0. No application-enforced minimum supported version is defined; working Serve/HTTPS and existing security policies remain prerequisites. Older versions trigger advisory warnings only, not denied access, failed health checks, stopped playback, or forced updates. Unknown versions are reported as unknown. Negotiated PQC remains UNKNOWN.

## Host

Native backend startup attempts to read only the local daemon Version from tailscale status --json. In Docker, the host daemon is not accessible by design. The optional host-side Python 3 helper checks that version and optionally launches Compose with a version-only snapshot:

```bash
python scripts/check_tailscale.py
python scripts/check_tailscale.py --compose up -d --build
```

Without Python, inspect the daemon version with tailscale status --json or tailscale version --daemon and set SNR_TAILSCALE_HOST_VERSION in .env. Existing Docker commands remain valid; unknown versions do not affect startup. Recheck and recreate the backend after updating Tailscale. No socket mounts, API tokens, peer lists, IP addresses or raw JSON are stored or transmitted.

## Client

PWA cannot query the installed Tailscale app. Inspect its version in the local CLI or mobile app and enter it in Settings → Tailscale Client version. Only the version is stored in browser localStorage and it remains a self-reported advisory, never an authentication factor. Host and client warnings are shown independently; missing information does not establish a negotiated PQC handshake.

References: https://tailscale.com/docs/concepts/post-quantum-cryptography · https://tailscale.com/docs/reference/tailscale-cli · https://tailscale.com/docs/reference/tailscale-client-versions
