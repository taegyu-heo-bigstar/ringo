# Crypto overhead benchmark (not yet executed)
Compare ordinary HLS/fMP4 OFF and REQUIRED, not LL-HLS versus HLS. Same synthetic source, encoder, host/client, network, duration and warm-up. Keep HTTPS/Tailnet policy equivalent. Use isolated profiles and generated credentials; don't expose local dev or log secrets. Repeat 3+ trials per profile, randomize order, record client decode/CPU and gateway/backend CPU/RAM, bandwidth, startup latency, source-to-render p50/p95, stalls/drops. Record session expiry/reauth separately. CDN upstream behavior differs in REQUIRED; report as whole-profile overhead, not pure AES cost. If isolating AES cost, separately microbenchmark same buffer sizes and report method.
| Profile | Trials | p50/p95 latency | Startup | CPU/RAM | Bandwidth | Stability | Status |
|---|---|---|---|---|---|---|---|
| OFF | — | — | — | — | — | — | NOT RUN |
| REQUIRED | — | — | — | — | — | — | NOT RUN |
No default policy change without security review and user approval.
