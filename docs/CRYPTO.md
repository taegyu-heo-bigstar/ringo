# Shinigami no Ringo — Application Encryption Design

- Version: 0.0.1
- Date: 2026-12-10
- Status: Proposed architecture; not implemented or enabled.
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
- Establish independent client enrollment and authenticated key provisioning before enabling encryption. Candidate approaches include out-of-band enrollment of a client public key and reviewed key establishment/wrapping standards. Exact method is pending threat-model and interoperability testing.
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

Only create implementation files once the profile and interface contracts are selected. Keep media-plane crypto outside the management request path; do not route all video through FastAPI merely to encrypt it. No new DB columns or secret-key tables in this revision.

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

This phase is an optional future enhancement (P3). It is not a prerequisite for the initial MVP.

## 8.1 Container deployment boundary

The baseline Docker Compose deployment uses a shared network namespace for gateway, backend and MediaMTX; it is not a cryptographic isolation boundary. Tailscale runs on the Host. The additional encryption feature remains OFF; do not place future media keys in Docker build arguments, image layers, Git or SQLite. Select an independently authenticated runtime secret provisioning and storage mechanism during implementation. See [DEPLOYMENT](DEPLOYMENT.md).

## 9. References
- NIST SP 800-38D: https://csrc.nist.gov/pubs/sp/800/38/d/final
- RFC 5116 (AEAD): https://www.rfc-editor.org/rfc/rfc5116
- RFC 9605 (SFrame): https://www.rfc-editor.org/rfc/rfc9605
- RFC 8216 (HLS): https://www.rfc-editor.org/rfc/rfc8216
- W3C WebRTC Encoded Transform: https://www.w3.org/TR/webrtc-encoded-transform/
- MediaMTX configuration: https://mediamtx.org/docs/references/configuration-file

The server/client module split preserves the planned sender/receiver encryption boundaries. No crypto implementation is activated by the refactor.
