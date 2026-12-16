# Test report — v0.0.1 development preview
## Historical evidence (baseline 835cda0, 2026-12-11)
- [Server CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48714027040): 18 passed, Docker build succeeded.
- [Client CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48714027050): 4 tests, build succeeded.
- [Integration CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48714027045): OFF synthetic HLS and persistence passed; REQUIRED manifest HTTP 503, Chromium not reached.
## Candidate fix 2766c54
[Server CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/49032428903): 21 passed, Docker build succeeded. [Integration CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/49032428941): OFF and persistence passed; authenticated encrypted manifest/init/segment, replay, plaintext blocking and revocation passed; Chromium failed at browser registration (Error). Locator-based test follow-up avoids string-eval waits without weakening CSP; exact failure cause and browser acceptance still unconfirmed. Check [Actions](https://github.com/taegyu-heo-bigstar/ringo/actions) for exact commit results. Added config, upstream credential/redirect and fMP4 initialization checks. No local Docker execution performed during repository edit.
## Encryption regression history
- At c84e2d9, an HLS redirect escaped the expected prefix in [run 48694822149](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48694822149). The correction passed [run 48709497835](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/48709497835).
- At cd98db3, server, client and baseline integration runs 48710871655, 48710871710 and 48710871698 passed.
- The follow-up at 8f0056a passed encrypted HTTP and Chromium playback in [Integration CI](https://github.com/taegyu-heo-bigstar/ringo/actions/runs/49719051077). See [known issues](KNOWN-ISSUES.md) for the remaining physical acceptance work.

## Manual acceptance
AT-001–015 real-device/operational evidence not supplied; status NOT RUN (historical synthetic checks are not physical acceptance). Benchmarks not measured. Do not declare release readiness.
