# Known issues
- R-001: historical encrypted HLS HTTP 503. Source rejects query-bearing playlists; upstream session-specific URLs are a likely incompatibility (see [MediaMTX issue #6230](https://github.com/bluenviron/mediamtx/issues/6230) and [v1.22.1 config](https://github.com/bluenviron/mediamtx/blob/v1.22.1/mediamtx.yml)). Internal CDN credential candidate fix in 2766c54; encrypted HTTP acceptance passed in run 49032428941; Chromium registration failed. Browser follow-up replaces string-eval waits with locator waits; full integration remains open.
- R-002: clone directory names corrected; legacy Compose project/volume names intentionally preserved.
- R-003: physical camera, Tailnet, mobile, fault injection, recovery and long-run tests pending.
- R-004: experimental custom handshake without independent review, forward secrecy, automatic master rotation, encryption at rest or independent trusted browser distribution. OFF default; do not claim production security.
- R-005: Tailscale recommendation only; no version probe/gate/warning.
- WebRTC, RTSP/UDP, GPU acceleration, Private CA, exact identity mapping, full protocol comparison and advanced diagnostics remain pending. Session records are playback estimates.
