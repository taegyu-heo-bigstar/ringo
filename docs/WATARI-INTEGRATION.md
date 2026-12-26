# Watari integration (opt-in preview)

The [Watari override](../compose.watari.yaml) is optional. Use it only on a trusted Linux host after approving analysis access. The private bridge carries plaintext RTSP. The dedicated reader can read only `live/camera-1`. [UDP discovery](DISCOVERY.ko.md) is a separate opt-in.

## Prepare the remote profile

Follow the [operation guide](guides/operation.en.md) to stop the matching Ringo Serve route and prepare the private socket directory, owner and HTTPS origin. Keep Serve closed until the whole stack has been verified. The gateway and backend reject local development on Watari. Leave `SNR_LOCAL_DEV=0` and `SNR_ENABLE_TEST_SOURCE=0`. Never combine this profile with `compose.host-camera.yaml` or give analysis containers access to either socket directory.

Nginx accepts remote browser requests only through the Serve socket. Compose still maps host loopback 8080, but remote mode has no HTTP listener there or on the analysis interface. FastAPI uses its own socket. MediaMTX HLS, its control API and the publisher callback stay on loopback inside the shared namespace.

## Start the private reader

Use an internal, local Docker bridge shared only with approved readers. If `watari-media` does not exist, create it once.

```sh
docker network create --internal --driver bridge --label watari.security_isolatable=true watari-media
```

Check any new or existing network. Proceed only if the result is `bridge true local`. Check the attached containers separately. Leave the shared network intact on shutdown.

```sh
docker network inspect --format '{{.Driver}} {{.Internal}} {{.Scope}}' watari-media
```

Set `RINGO_RTSP_USER` and a separate `RINGO_RTSP_PASSWORD` of at least 32 characters in a private shell. Supply them only to the generator and the approved Misa reader. Keep the generated file in a private directory outside the checkout. It contains a password hash and the generator refuses to overwrite it.

```sh
export RINGO_MANAGED_MTX_CONFIG=/absolute/private/path/mediamtx-watari.yml
python scripts/make-watari-mediamtx-config.py "$RINGO_MANAGED_MTX_CONFIG"
unset RINGO_RTSP_PASSWORD
export RINGO_ID=ringo-01
docker compose -f compose.yaml -f compose.watari.yaml config --quiet
docker compose -f compose.yaml -f compose.watari.yaml down
docker compose -f compose.yaml -f compose.watari.yaml up -d --build --wait
```

Keep the same project name, volumes and Linux camera overrides. Recreate the entire stack when switching profiles. For discovery, use the [discovery wrapper](DISCOVERY.ko.md) with the same overrides throughout.

Check that the approved Misa reader decodes the first frame and that an incorrect password and another camera path are rejected. From the analysis network, verify that HTTP management, playback and internal API routes are unreachable. Check both sockets and the health result in the operation guide before enabling Serve. A healthy backend alone does not establish playback or isolation.

## Lifecycle

Register only the gateway's exact Docker ID as the logical Ringo instance. The gateway owns the network namespace. Stopping it alone can leave the backend, MediaMTX and capture running. The managed override disables automatic restarts. Use Compose for the whole group and verify device release separately. Multiple instances need distinct project names, aliases, host port mappings, socket directories and camera devices.

[MediaMTX authentication](https://mediamtx.org/docs/features/authentication) · [MediaMTX configuration](https://mediamtx.org/docs/features/configuration)

Version contract and inspection: [VERSIONING.md](VERSIONING.md).
