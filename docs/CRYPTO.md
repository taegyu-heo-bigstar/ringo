# Shinigami no Ringo — Application Encryption Design

- Version: 0.0.1
- Date: 2026-12-11
- Status: SNR-HLS-GCM-1 experimental implementation; OFF by default; not independently security-reviewed.
- Related: [SDS](SDS.md), [SRS](SRS.md), [FDS](FDS.md)

## 1. Purpose and threat model

Provide an optional application-layer media encryption boundary independent of Tailscale/WireGuard and TLS/DTLS-SRTP. Preserve existing secure streaming when the feature is explicitly disabled; do not silently fall back to unencrypted application data when it is required.

Additional encryption is not a quantitative doubling of security. It can protect media from an intermediary that lacks the independent keys, but does not protect against a compromised capture endpoint, authorized playback endpoint, malicious code delivered to the browser, or traffic timing/size analysis. If encryption begins after MediaMTX, MediaMTX still sees clear encoded media. To protect media from MediaMTX itself requires encryption before that trust boundary and a compatible media forwarding implementation.

## 2. Logical layers and insertion points

```mermaid
flowchart TD
    C[Camera] --> E[Capture and Encoder]
    E --> M[Media server]
    M --> X[Optional protocol-specific encryption boundary]
    X --> T[TLS or DTLS-SRTP]
    T --> W[Tailscale / WireGuard]
    W --> R[Client transport]
    R --> D[Optional protocol-specific decryption]
    D --> P[Player decode and display]
    K[Independent key management] -.-> X
    K -.-> D
```

This diagram is logical, not a generic packet processing implementation. For each protocol, the encryption and decryption boundaries must be defined independently. A generic ciphertext stream cannot be assumed compatible with H.264, MediaMTX, RTP, HLS packaging or browser decoding. If an encrypted-media forwarding server is needed, choose or modify an implementation before enabling that profile.

| Layer | Existing / proposed responsibility |
|---|---|
| Capture and Encoding | FFmpeg; H.264 reference |
| Media distribution | MediaMTX candidate |
| Application encryption | Optional protocol-specific adapter; independent keys |
| Transport security | HTTPS/TLS or DTLS-SRTP as applicable |
| Network security | Tailscale/WireGuard and access controls |
| Playback | Player adapter with a compatible decryption insertion point |
| Key management | Independent enrollment, key distribution, rotation, revocation |

## 3. Module contracts

| Module | Contract |
|---|---|
| CryptoProvider | encrypt(plaintext, context), decrypt(ciphertext, context); use a vetted AEAD library, reject invalid authentication tags |
| EncryptionAdapter | prepare/close encrypted session; transform only supported media units |
| DecryptionAdapter | validate negotiated profile, decrypt and authenticate before decoding |
| KeyManager | resolve key handles, initialize/rotate/revoke keys, reject unauthorized requests |
| NonceManager | allocate unique nonces per key; enforce restart/concurrency/usage limits |
| EncryptionPolicy | select OFF or REQUIRED plus explicit protocol profile; reject unsupported configuration |
| SecureFrame / MediaUnit | abstract authenticated media metadata and ciphertext; concrete wire representation is protocol-specific |

```mermaid
classDiagram
    class CryptoProvider {
        <<interface>>
        +encrypt(data, context)
        +decrypt(data, context)
    }
    class AESGCMProvider
    class EncryptionAdapter
    class DecryptionAdapter
    class KeyManager
    class NonceManager
    class EncryptionPolicy
    class ProtocolMediaIntegration
    class PlayerAdapter
    CryptoProvider <|.. AESGCMProvider
    EncryptionAdapter --> CryptoProvider
    DecryptionAdapter --> CryptoProvider
    EncryptionAdapter --> KeyManager
    DecryptionAdapter --> KeyManager
    EncryptionAdapter --> NonceManager
    EncryptionAdapter --> EncryptionPolicy
    DecryptionAdapter --> EncryptionPolicy
    ProtocolMediaIntegration --> EncryptionAdapter
    PlayerAdapter --> DecryptionAdapter
```

These are design-level interfaces, not a finalized wire format or a requirement to implement every class as a separate process.

## 4. Protocol feasibility

| Protocol | Candidate | Constraint |
|---|---|---|
| HLS | RFC 8216 AES-128 segment encryption | AES-128-CBC is not AES-GCM; separate profile and key-delivery design required; not independent authenticated media encryption by itself |
| LL-HLS | Compatible encrypted segments/parts or explicitly supported alternative | Verify playlist, partial segments, player and server interoperability |
| WebRTC | SFrame (RFC 9605), compatible encoded transforms or media endpoint | Both sender and receiver must support the profile; standard MediaMTX/browser integration must be verified; no assumption of built-in SFrame |
| RTSP | RTSPS baseline; additional application encryption only with compatible sender/receiver | Arbitrary ciphertext breaks standard decoding and may require custom transport |
| Custom protocol | AES-GCM only after standard solutions are assessed | Separate framing, interoperability, replay and key management design review |

AES-256-GCM is an initial AEAD candidate, not a mandatory cipher for every protocol. Select standards-based profiles first. SFrame defines an AES-256-GCM cipher suite; do not invent its own frame encoding, nonce derivation or fragmentation. HLS AES-128 is a distinct option and must not be represented as equivalent to AES-GCM.

## 5. Key lifecycle and trust boundary

- Generate independent keys using a cryptographically secure generator. Do not reuse WireGuard/TLS credentials, static keys or user passwords directly as media keys.
- Establish independent client enrollment and authenticated key provisioning before enabling encryption. Candidate approaches include out-of-band enrollment of a client public key and reviewed key establishment/wrapping standards. Initial prototype: physical per-device 32-byte PSK QR, two-sided HMAC proof with HKDF-derived distinct keys, 60-second pending state, local approval.
- Treat device revocation and key rotation as separate from Tailnet access; rekey affected active streams on revocation. Do not promise revocation of previously received media.
- Keep secrets out of source code, SQLite, localStorage, URL parameters, logs and Git. Prefer OS-protected key storage; browser non-extractable CryptoKey is not protection against hostile same-origin JavaScript.
- If protection against the UI-serving Host or proxy is required, a separately trusted client distribution and key bootstrap is necessary; a browser that loads modifiable JavaScript from that Host cannot supply that guarantee alone.
- For raw GCM candidates, use a reviewed library, unique nonce per key, 96-bit nonce and 128-bit tag unless the selected standard defines otherwise. Enforce bounded key use and new keys or safe persisted counters after restart. Use authenticated metadata and replay handling as defined by the selected standard/profile.
- No secrets or key bytes in API response diagnostics; only non-secret profile/status and opaque key identifiers where necessary.

## 6. Policy and failure behavior

Initial default: application encryption OFF. This does not disable Tailscale, TLS or native protocol security. REQUIRED mode must be explicitly configured and may start only when the negotiated profile, both endpoint implementations, and key lifecycle have passed validation.

Unsupported profile, invalid tag, unknown/revoked key, nonce exhaustion, replay rejection or failed handshake: do not render affected unauthenticated media; stop or recover only according to the selected profile. No silent fallback to OFF. Log non-sensitive diagnostic codes.

## 7. Proposed directory layout

```text
apps/server/src/snr_server/infrastructure/crypto/
    base.py
    aes_gcm.py
    key_manager.py
    nonce_manager.py
    policy.py
apps/client/src/crypto/
    decryptor.js
    key-manager.js
    crypto-worker.js
tests/security/
    test_crypto.py
    test_key_lifecycle.py
tests/benchmark/
    encryption/
```

The prototype uses dedicated media routes in the existing single backend process with bounded buffered resource fetches; a separate media service is deferred pending performance measurements. Two nullable non-secret death_note columns were added; no SQLite key table.

## 8. Acceptance tests and benchmark

| ID | Validation |
|---|---|
| CT-001 | Baseline behavior unchanged with encryption OFF |
| CT-002 | Known-answer and interoperability tests for selected profile |
| CT-003 | Reject modified ciphertext, wrong key and invalid authenticated metadata |
| CT-004 | Verify nonce uniqueness under concurrency, rotation and restart |
| CT-005 | Reject replay according to profile semantics without rejecting valid reordering |
| CT-006 | Reject unregistered/revoked clients; rotate keys when needed |
| CT-007 | REQUIRED rejects unsupported negotiation and does not downgrade |
| CT-008 | No keys, credentials or plaintext media in logs/Git/storage beyond authorized endpoints |
| CT-009 | Verify actual plaintext trust boundary and browser delivery assumptions |
| CT-010 | Compare latency, FPS, dropped frames, CPU/GPU/RAM and bandwidth with identical input, encoding, protocol and network path, changing only application encryption |

The prototype remains optional and OFF by default. Acceptance tests distinguish unit, CI integration and real-device tests.

## 8.1 Container deployment boundary

The baseline Docker Compose deployment uses a shared network namespace for gateway, backend and MediaMTX; it is not a cryptographic isolation boundary. Tailscale runs on the Host. The additional encryption feature remains OFF by default; do not place media keys in Docker build arguments, image layers, Git or SQLite. A separate POSIX-restricted snr-keys volume is used; encryption at rest and independent storage key wrapping are not implemented. See [DEPLOYMENT](DEPLOYMENT.md).

## 9. References
- NIST SP 800-38D: https://csrc.nist.gov/pubs/sp/800/38/d/final
- RFC 5116 (AEAD): https://www.rfc-editor.org/rfc/rfc5116
- RFC 9605 (SFrame): https://www.rfc-editor.org/rfc/rfc9605
- RFC 8216 (HLS): https://www.rfc-editor.org/rfc/rfc8216
- W3C WebRTC Encoded Transform: https://www.w3.org/TR/webrtc-encoded-transform/
- MediaMTX configuration: https://mediamtx.org/docs/references/configuration-file

## 10. Implemented experimental profile (authoritative implementation notes)

- Contract: contracts/crypto-policy.json; profile SNR-HLS-GCM-1. Only complete HLS resources (fMP4 variant); no LL-HLS parts, BYTERANGE, external URIs or native fallback. Requires SNR_CRYPTO_EXPERIMENTAL=1, mode REQUIRED and HLS with WebRTC off.
- Local QR issue/approve/revoke/list; POSIX files 0600 under 0700 directory; local operator approval after proof. Pending key lifetime 60 s; challenges single-use and 60 s. Server does not return master keys through HTTP.
- Transcript ASCII fields joined by |: profile, purpose (enroll/auth), configured origin, device ID, challenge ID, server nonce, client nonce. Nonces are canonical base64url 32 bytes. HKDF-SHA-256 uses SHA-256(transcript) as salt and profile|purpose as info. Distinct client-proof/server-proof/media/media-request keys. HMAC proofs bind transcript and role-specific binding (server VERIFIED or auth token). This bespoke handshake profile is not independently reviewed and does not give forward secrecy.
- Authenticated API session: opaque 32-byte bearer token over HTTPS, in memory, lifetime 1800 s; device state is rechecked. No automatic rekey yet; reauthenticate. Control API contents rely on HTTPS, not application AEAD.
- Media: fixed loopback MediaMTX origin, validated relative resource names, bounded 32 MiB responses, 4 concurrent upstream fetch slots. Per-request 128-bit random request ID; HMAC over AAD binds profile, "media", session token, canonical path, request ID. Server rejects reused request IDs and caps session at 16384 attempts. Fresh session keys after restart. Envelope = 12-byte big-endian counter nonce || GCM ciphertext || 16-byte tag; the same AAD is authenticated. Manifest, initialization and complete media segment bytes are sealed. Client authenticates before handing plaintext to hls.js. Bytes already delivered cannot be revoked.
- Browser: local live QR scanner, non-extractable HKDF CryptoKey in IndexedDB, memory-only token and derived keys. Same-origin hostile JS remains a trust-boundary risk. The gateway CSP is a mitigation, not a cryptographic guarantee.
- Fail-closed: REQUIRED blocks normal /streams/hls/ and /streams/webrtc/; unknown/expired/revoked sessions and malformed/unsupported upstream media are rejected. Previously enrolled browser rejects implicit OFF downgrade. The dedicated encrypted media route returns ciphertext only.
- Key metadata is kept with the owner-private key files, not new SQLite tables. Death Note migration user_version=1 adds nullable device_id and encryption_profile. Keys themselves are plaintext on disk under POSIX permissions; protect storage separately. Revoked file contents are replaced, not guaranteed securely erased.
- No ML-KEM or PQC attestation, independent client distribution, automated master rotation, LL-HLS/WebRTC extension or production-ready security claim.

See [local and remote experimental usage (KO)](guides/crypto.ko.md) / [EN](guides/crypto.en.md). Prior design diagrams and module names describe a logical target, not the literal implemented file layout.


## Tailscale version recommendation

Recommend v1.106 or later stable release as deployment guidance only. No application version probe, warning or minimum version gate. Actual negotiated PQC is not independently verified.

## Internal HLS CDN compatibility (2026-12-13)

MediaMTX 1.22.1 supports CDN bearer authentication. REQUIRED needs a locally generated 32-byte random hex credential (`SNR_HLS_CDN_SECRET`); Compose passes it only to MediaMTX and backend. This avoids session-specific upstream playlist URLs while keeping public query-free authenticated paths, fixed loopback origin, strict resource validation and no plaintext fallback. No client-supplied Authorization or query is forwarded. Do not expose internal listeners or print the credential; Docker administrators remain trusted. Native REQUIRED must configure the same value in MediaMTX and backend; native OFF is unchanged. This is a candidate fix for the prior 503; CI/runtime acceptance must establish correctness. See [known issues](KNOWN-ISSUES.md).
