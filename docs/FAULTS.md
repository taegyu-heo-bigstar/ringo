# Operational fault management — 0.0.1

Status: implementation added; runtime and fault injection verification pending.

## Architecture

CaptureManager detects FFmpeg process exit and frame-counter progress. Supervisor samples camera/media status and resources every 5 seconds, coordinating with the existing camera control lock. FaultManager keeps observed active conditions and a rotating JSONL event journal outside SQLite so DB faults remain observable. Diagnostics reads the journal and system status separately. Client reports are best-effort observations, never authoritative security or infrastructure detections.

## Implemented detection and response

| Family | Condition / code | Response |
|---|---|---|
| CAP | CAP_DEVICE_UNAVAILABLE | Registered device absent at start/retry |
| ENC | ENC_START_FAILED, ENC_PROCESS_EXITED, ENC_PROCESS_MISSING | Observe error and bounded restart |
| ENC | ENC_PROCESS_STALLED | No increase in FFmpeg output frame count for 20 seconds; bounded restart |
| STR | STR_NOT_READY | No ready stream after 15 seconds; bounded restart |
| STR | STR_CONTROL_UNAVAILABLE | MediaMTX control unavailable; suppress automatic camera restart until observable again |
| PLY | PLY_START_TIMEOUT | No initial output within 30 seconds; stop playback |
| PLY | PLY_FRAME_FREEZE, PLY_BUFFER_TIMEOUT | Foreground playback progress stalled 20 seconds; stop playback |
| PLY | PLY_PLAYBACK_FAILED, PLY_PROTOCOL_UNAVAILABLE, PLY_UNSAFE_ENDPOINT | Reject or stop playback |
| NET | NET_API_UNAVAILABLE | Client request failure observation; no claim of Tailnet root cause |
| SES | SES_HEARTBEAT_TIMEOUT, SES_RECORD_FAILED | Expire sessions or report record failure; retry session creation while playback advances |
| SEC | SEC_ACCESS_DENIED, SEC_ORIGIN_DENIED, SEC_SESSION_OWNER_MISMATCH, SEC_MEDIA_DENIED | Existing rejection; record rate-limited events without credentials or addresses |
| CFG | CFG_INVALID_VALUE, CFG_CONFLICT | Existing validation/rejection plus fault event |
| DB | DB_CORRUPTED, DB_LOCKED, DB_OPERATION_FAILED | API error classification and HTTP 503; no destructive automatic repair |
| SYS | SYS_DISK_LOW, SYS_DISK_CRITICAL, SYS_DISK_FULL | Runtime filesystem warnings at <512 MiB or <5%, critical <64 MiB, full at zero; no data deletion |
| SYS | SYS_MEMORY_LOW | <5% available, Linux cgroup v2 limit or OS memory when measurable |
| SYS | SYS_CPU_HIGH | Linux aggregate /proc/stat sampled CPU >=95%; Host/VM scope, not container CPU |
| SYS | SYS_CLOCK_CHANGED | Wall clock vs monotonic drift >=5 seconds between samples; observation only |
| DEP | DEP_SUPERVISION_FAILED, DEP_RECOVERY_EXHAUSTED | Journal event or active exhausted condition |

Startup failures in Docker remain visible in Compose logs/health state; an unavailable backend cannot report its own complete outage. CPU/memory measurements unsupported on a platform remain unknown.

## Recovery policy

The first eligible camera recovery is immediate. Subsequent attempts are separated by 30 and 60 seconds (next retry eligibility uses 30/60/120 second backoff). Maximum three automatic attempts; after exhaustion no further restart until explicit Enable/Retry, stream configuration change, or 60 seconds of continuous observed ONLINE state. Disabled cameras are never automatically started. An unavailable MediaMTX control API suppresses restart. Camera recovery closes existing logical sessions with UNKNOWN and CAMERA_FAULT_RECOVERY; it does not fabricate the actual end time. Existing clients may need manual Play after a server restart. No automatic network changes, DB repair, or file deletion.

FFmpeg frame progress is not scene-content analysis; repeated identical images with increasing frame counts are not detected. Browser watchdog excludes hidden pages and intentional pauses; rendered-frame counters are preferred with playback-time fallback. Browser reporting cannot reach the server during a total network outage.

## Shared fault contract

contracts/fault-codes.json is the authoritative catalog for severity and client-report eligibility. The server loads it at startup and the client build generates a local ES module. Fault behavior and journal format are unchanged.

## Storage and API

- runtime/logs/faults.jsonl: JSON lines with UTC timestamp, code, severity, camera ID, state (OPEN/RESOLVED/EVENT), source, count.
- 2 MiB per file, 3 rotated backups; last 500 events in memory and reloaded from journal at startup.
- Active conditions are in-memory and recomputed after restart. Point events are rate-limited by code/camera/source for 10 seconds. Counts are not a comprehensive audit count.
- GET /api/v1/system/status: resources, media API observation, active sessions, recovery and recent faults.
- GET /api/v1/system/faults?limit=100: active conditions and recent history (limit 1–500).
- POST /api/v1/system/faults/client: allowlisted code and optional camera ID; existing authorization/origin checks; HTTP 202; no arbitrary client messages.
- Existing shinigami and death_note schema unchanged; journal persists in Docker Named Volume.

## Verification and remaining work

Run docker compose --profile test run --build --rm --no-deps test. Added tests for journal persistence and deduplication, retry budget, FFmpeg progress stall, client report allowlist and session timeout events. Physical unplug/replug, actual stream freezing, browser watchdog, low disk, DB corruption and remote access require controlled fault-injection tests. Tailscale-specific diagnosis, packet loss/bandwidth measurements, certificate expiry monitoring, container OOM classification, cryptographic failure detection (feature OFF), pixel-content freeze and automatic client reconnection remain future work.

## Experimental crypto faults (2026-12-11)

Shared catalog adds CRY_KEY_STORE_UNAVAILABLE, CRY_INTEGRITY_FAILURE, CRY_REPLAY_DETECTED, CRY_NONCE_EXHAUSTED, CRY_DOWNGRADE_REJECTED, CRY_ENCRYPTION_FAILED, CRY_DECRYPTION_FAILED, CRY_MEDIA_UNSUPPORTED, ENR_REQUEST_EXPIRED, ENR_PROOF_FAILED, ENR_REQUEST_REPLAYED, SEC_DEVICE_AUTH_FAILED and SEC_DEVICE_REVOKED. Some codes are reserved for future specific detection; current server denies failed proof, replay, revoked keys, missing session, unavailable key store and unsupported media. Client decryption/integrity reports are labeled client_report. No automatic downgrade or security bypass. PQC status remains UNKNOWN; version support does not prove handshake state.

## Encrypted media availability

Unsupported upstream playlist/resource remains CRY_MEDIA_UNSUPPORTED. Upstream I/O/availability failures on encrypted requests record the existing STR_NOT_READY event with camera ID (rate-limited), without logging secrets or URL queries. A 503 alone is not proof of an authentication or cryptographic failure.
