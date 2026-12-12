# v0.0.1 Acceptance test plan
Run only on dedicated test hosts with synthetic data or consented camera video. Never expose LOCAL_DEV via Serve. Preserve production volumes and keys; never use down -v on an operational stack.
| ID | Procedure | Pass evidence |
|---|---|---|
| AT-001 | Fresh clone dev, copy .env, configure local synthetic flags, Compose config --quiet/up --build --wait | containers healthy and UI accessible |
| AT-002 | Linux rootful V4L2 mapping via compose.camera.yaml; Windows native DirectShow separately | selected camera identity and actual picture |
| AT-003 | Synthetic and physical source; play/stop | decoded frames, no false ready |
| AT-004 | Remote approved Windows/Android on different network; local dev disabled; Serve HTTPS | successful TLS and playback |
| AT-005 | Unapproved Tailnet identity, forged identity header, direct LAN access | denied; no video; no exposed internal ports |
| AT-006 | Register two cameras; switch/stop repeatedly | previous player and capture/session resources handled as designed |
| AT-007 | Unplug/replug test camera; inspect diagnostics | correct failure and bounded recovery, no false healthy |
| AT-008 | Restart backend and stack | playback recoverable; correct session termination |
| AT-009 | Register camera, create/close session, down/up without -v | same camera and session records |
| AT-010 | Android lock/unlock and background/foreground | truthful playback state; recovery or clear error |
| AT-011 | Temporarily disconnect test client, reconnect; direct vs DERP separately | documented recovery and measured time |
| AT-012 | Isolated REQUIRED with generated CDN credential; enroll, approve, authenticate, play, revoke | valid encrypted manifest/init/segment/decoded playback; replay/plaintext denied |
| AT-013 | 1h, 8h, 24h continuous playback; reauthenticate on documented expiry | resource trends, interruptions, errors and recovery recorded; no unexplained leak/crash |
| AT-014 | Backup test DB consistently while stopped; restore into isolated test volume; keys separate | data restored; no secrets in ordinary backup |
| AT-015 | Inspect published ports, listening addresses, Tailnet grants and Serve/Funnel status | only intended loopback gateway; no Funnel or public forwarding |
For every run record commit SHA, OS/device/browser/Docker versions, camera, config profile (redacted), timestamps, expected/actual, logs sanitized, pass/fail/not-run. Do not log tokens, keys, full config, or private identities. Use tests/integration/smoke.py and crypto_smoke.py only against isolated synthetic environment.
