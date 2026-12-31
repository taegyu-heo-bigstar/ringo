#!/bin/sh
set -eu

if [ "${SNR_WATARI:-0}" = 1 ] && [ "${SNR_HOST_INGRESS:-0}" = 1 ]; then
    echo 'Watari and host publishing require separate deployments' >&2
    exit 1
fi

# Experimental WebRTC playback exists only for same-workstation local development.
webrtc="${SNR_WEBRTC:-0}"
case "$webrtc" in
    0|1) ;;
    *)
        echo 'SNR_WEBRTC must be 0 or 1' >&2
        exit 1
        ;;
esac
if [ "$webrtc" = 1 ]; then
    if [ "${SNR_LOCAL_DEV:-0}" != 1 ] || [ "${SNR_WATARI:-0}" != 0 ] ||
       [ "${SNR_HOST_INGRESS:-0}" != 0 ]; then
        echo 'SNR_WEBRTC=1 requires SNR_LOCAL_DEV=1 without Watari or host publishing' >&2
        exit 1
    fi
fi

case "${SNR_LOCAL_DEV:-0}:${SNR_WATARI:-0}" in
    1:0)
        if [ "$webrtc" = 1 ]; then
            exec nginx -c /etc/nginx/nginx.local.webrtc.docker.conf -g 'daemon off;'
        fi
        exec nginx -c /etc/nginx/nginx.local.docker.conf -g 'daemon off;'
        ;;
    0:0|0:1)
        # Keep the socket below a private directory. Nginx itself sets 0666
        # on listener sockets, so never accept a user-writable parent.
        parent=/run/ringo-serve
        if [ -L "$parent" ] || [ "$(stat -c '%u' "$parent")" != 0 ] ||
           [ "$((0$(stat -c '%a' "$parent") & 022))" -ne 0 ]; then
            echo 'Serve socket mount must be root-owned and not writable by group or others' >&2
            exit 1
        fi
        dir="$parent/private"
        if [ ! -e "$dir" ]; then mkdir -m 0700 "$dir"; fi
        if [ -L "$dir" ] || [ ! -d "$dir" ] || [ "$(stat -c '%u:%a' "$dir")" != 0:700 ]; then
            echo 'Serve socket directory must be root-owned and mode 0700' >&2
            exit 1
        fi
        exec nginx -c /etc/nginx/nginx.docker.conf -g 'daemon off;'
        ;;
    *)
        echo 'Invalid gateway mode. Local development cannot join the Watari network.' >&2
        exit 1
        ;;
esac
