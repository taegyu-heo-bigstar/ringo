# Independent encryption implementation plan — 0.0.1

Baseline: c84e2d9, branch dev. Keep Monorepo, existing SQLite data, Tailnet policy and HTTPS.
1. Fix HLS redirects/cookies and validate manifest and segments (Integration CI run 48694822149 failed after 302 escaped prefix).
2. Define versioned crypto contract; use vetted AES-256-GCM, HKDF-SHA-256 and HMAC, unique nonce and authenticated metadata, no downgrade.
3. Build local QR enrollment with 32-byte per-device random master key, expiry, single-use proof and local approval. No key material in API responses, URLs, DB, Git or logs. OS-protected storage, browser non-extractable CryptoKey with explicit same-origin trust limitation.
4. Independent authentication, session keys and expiry, revoke devices and invalidate active sessions. Additive database migration only if necessary.
5. Prototype authenticated complete HLS resources with custom loader, block legacy clear media path in REQUIRED; no native HLS fallback. LL-HLS/WebRTC later.
6. Extend diagnostics, fault codes, Docker, bilingual docs and test vectors. Test tampering, wrong keys, replay, revocation, restart, downgrade, camera/PC/mobile, performance.
7. Keep OFF by default; never enable REQUIRED for production before security review and real device acceptance.

References: [CRYPTO](CRYPTO.md), [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869), [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final), [baseline CI](https://github.com/taegyu-heo-bigstar/shinigami-no-ringo/actions/runs/48694822149).

## Implementation checkpoint

Baseline redirect correction passed Integration CI (48709497835). Experimental implementation cd98db3 passed Server, Client and baseline Integration CI (48710871655, 48710871710, 48710871698). Added shared vector and encrypted HTTP/Chromium acceptance checks; new run must be verified separately. Key at-rest encryption, independently reviewed handshake, real-device/Tailnet acceptance, performance benchmark, full lockfile and PQC verification remain open. No production rollout or default REQUIRED switch.
