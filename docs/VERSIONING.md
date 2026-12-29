# Ringo version management — VMC-001

Product version is maintained in root `VERSION` (currently 0.0.3). Run
`python scripts/sync-version.py --write` after an approved update; check mode is the CI gate.
The package declarations and server version constant are generated/checked. Existing health/status APIs retain their version field.
With existing owner/device authentication, `GET /api/v1/version` returns backend metadata.
The client build produces `/version.json` for the gateway's own build; Diagnostics shows each independently. Missing revision is unknown, not proof of a matching build.

```sh
python scripts/build-version.py
docker compose up -d --no-build
docker inspect --format '{{.Image}}' <container-id>
docker image inspect <actual-image-id> --format '{{json .Config.Labels}}'
```
Use the same Compose project/options for build and run. With Watari add `-f compose.yaml -f compose.watari.yaml` to the build wrapper and Compose. Git-aware builds inject full revision and dirty state; plain Compose builds leave provenance unknown. A changed image requires registered identity validation; do not bypass quarantine. No automatic release/version bump.

Image component labels are `ringo-gateway` and `ringo-backend`. Gateway registration alone never verifies backend or MediaMTX. An operator may link the exact backend Docker ID for read-only Watari version observation; it must share the same Compose project and gateway namespace. MediaMTX remains its own third-party image. No group control is added.

Contracts: `ringo.http:1` covers the existing /api/v1 family and authentication. `ringo.rtsp:1` covers the opt-in authenticated `live/camera-1` path in the [private RTSP guide](DISCOVERY.ko.md). Validate compatibility end to end. The JSON schema and fixture are in contracts/. RTSP stays on the private network.

The client build renders the header and gateway metadata from the same root VERSION. Diagnostics reports drift when product versions or known revisions differ. A matching revision is conclusive only for two clean builds. Missing provenance or local edits otherwise leave the result unknown.
