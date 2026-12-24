# Changelog
## 0.0.3
- Add an opt-in Windows webcam publisher with DirectShow capture, per-camera RTSP credentials, and automatic reconnection.
- Preserve the gateway URL when MediaMTX redirects LL-HLS requests.

## 0.0.2
- Rename the application header and browser title to Ringo.
- Clarify camera and playback history labels and move Device Key into Settings.

## 0.0.1 — dev stabilization (unreleased)
- Candidate fix: authenticated internal MediaMTX CDN mode for REQUIRED; keep strict query-free external paths. New locally generated credential required only for REQUIRED.
- Add regression checks and non-secret failure status reporting.
- Fix clone directory/URL in bilingual documentation; preserve existing runtime names.
- Add stabilization plan, acceptance procedures, initial traceability, known issues and benchmark methods.
- No main merge, version increment or tag. Actual test results must be recorded separately.
