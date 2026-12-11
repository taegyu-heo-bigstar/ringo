# Shared contracts

The API stays under /api/v1. api-routes.json locks public route/method/success-status compatibility. The server exports a full OpenAPI 3.1 document from its FastAPI implementation using the offline exporter; its route contract is checked in tests. The schema of some legacy responses is intentionally unconstrained until explicit response models are added.

fault-codes.json is authoritative for server severity and client-report allowlisting. The browser build generates a local ES module from it; the server reads the same checked-in JSON. Neither component depends on the other's source. The browser only sees public fault definitions, never private configuration.

Run from the repository root:
```bash
PYTHONPATH=apps/server/src python scripts/export_openapi.py --output contracts/openapi.json
```
The generated OpenAPI file is a CI artifact rather than a hand-maintained duplicate. No OpenAPI HTTP route is enabled in production. Route and response compatibility are tested separately; full schema enforcement is a later task.

## Experimental crypto contract

crypto-policy.json documents the SNR-HLS-GCM-1 profile; crypto-test-vector.json is a public deterministic test vector, not an enrollment key. Actual API routing and fault catalog are tested. Device sessions and media envelopes are described in [CRYPTO](../docs/CRYPTO.md). Full JSON Schema coverage and independent protocol security review are pending.
