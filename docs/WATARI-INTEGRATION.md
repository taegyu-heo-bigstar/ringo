# Watari integration (development paused)

Watari development is paused while Ringo and Misa mature. Use the [private RTSP and discovery guide](DISCOVERY.ko.md) to connect Ringo directly to Misa. The existing Compose and script names still use Watari for compatibility.

## Existing managed installations

The managed profile registers the Ringo gateway by its exact Docker ID. The gateway owns the shared network namespace. Stopping the gateway alone can leave the backend, MediaMTX and capture running. Use the original project name and Compose overrides to stop or restart the whole stack, and verify camera release separately. The managed override disables automatic restarts. Separate instances require distinct project names, aliases, host ports, socket directories and camera devices.

Before recreating a registered container, check its previous Docker ID and its connection and isolation state in Watari. Keep analysis on the same trusted Linux host and its private Docker bridge. The previous setup is documented in the [original integration guide](https://github.com/taegyu-heo-bigstar/ringo/blob/a0f07c9f347737fa2d84bf680b6e4ef3c9fd388c/docs/WATARI-INTEGRATION.md) and [archived workflow](../.github/workflow-archive/watari-config-ci.yml). The [Misa configuration workflow](../.github/workflows/misa-config-ci.yml) covers the RTSP and discovery profiles used by direct integration.

## When to revisit

Review Watari again once Ringo can repeatedly play and recover with a real camera and Misa can independently analyze the stream and recover after a disconnect. Reassess the remaining management and automation needs before resuming development.
