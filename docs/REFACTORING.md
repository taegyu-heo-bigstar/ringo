# Server–Client separation (0.0.1)

Base: 80fd51a. Monorepo retained; branch dev. Existing API /api/v1, SQLite schema, named volume snr-runtime, Compose service names, loopback port mapping, Tailnet policy and PWA UI remain compatible by design.

## Implemented layout
- apps/server/src/snr_server: composition root, API routes/security, camera/session services, domain models/contracts, infrastructure adapters.
- apps/client/src: API, view modules, player and session controllers, HLS/WebRTC players; public/ static input, dist/ generated output.
- contracts: shared fault catalog, route/success-status contract, offline OpenAPI exporter. Response models for all legacy payloads and checked-in full schema snapshots are not yet complete.
- infrastructure: Nginx and MediaMTX config.
- deployment/docker: entrypoint. Root compose files remain.
- tests: server, client and integration smoke.
- Independent Dockerfiles use root context to consume only necessary shared files.
- CI workflows validate applications separately and exercise synthetic media pipeline.

## Compatibility and validation
No schema migration, port or service rename, extra encryption activation or UI redesign. The preexisting persistence and capture implementations were relocated with imports adjusted; camera/session logic extracted from the composition root. Application services still use some FastAPI request/query typing and SQL directly; full ports/repository abstraction is deferred. Frontend remains plain ES modules. npm direct version stays pinned; lockfile not generated in the authoring environment due registry access constraints.

Terminal DNS resolution for github.com failed and Docker CLI was unavailable during authoring. Baseline and refactored Docker/pytest/browser runtime could not be run here. CI provides repeatable validation, not a claim of passed tests. HLS manifest smoke does not prove decoded video or remote device compatibility. Run full regression and fault-injection tests before relying on deployment.

## Migration
Back up the DB, pull dev, stop the entire stack without -v, rebuild both images, verify health and synthetic stream. Native users must follow the updated native guide; old backend/frontend paths are no longer present. To roll back, check out 80fd51a and rebuild with the same named volume, preserving data.

See [DEPLOYMENT](DEPLOYMENT.md), [FAULTS](FAULTS.md) and [contracts](../contracts/README.md).
