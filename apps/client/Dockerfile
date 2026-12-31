# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS node-assets
WORKDIR /build/apps/client
COPY apps/client/package.json ./
RUN npm install --omit=dev --no-audit --no-fund

FROM python:3.12-slim-bookworm AS assets
WORKDIR /build
ARG PROJECT_VERSION=0.0.3
ARG VCS_REVISION=
ARG VCS_DIRTY=unknown
COPY VERSION ./
COPY scripts/version_build.py scripts/version_build.py
COPY apps/client/public/ apps/client/public/
COPY apps/client/src/ apps/client/src/
COPY apps/client/scripts/ apps/client/scripts/
COPY contracts/fault-codes.json contracts/fault-codes.json
COPY --from=node-assets /build/apps/client/node_modules apps/client/node_modules
RUN python apps/client/scripts/build.py
RUN python3 scripts/version_build.py gateway "$PROJECT_VERSION" "$VCS_REVISION" "$VCS_DIRTY" apps/client/dist/version.json

FROM nginx:1.28-alpine

ARG PROJECT_VERSION=0.0.3
ARG VCS_REVISION=
ARG VCS_DIRTY=unknown
LABEL org.opencontainers.image.version="${PROJECT_VERSION}" \
      org.opencontainers.image.revision="${VCS_REVISION}" \
      org.opencontainers.image.source="https://github.com/taegyu-heo-bigstar/ringo" \
      io.github.taegyu-heo-bigstar.watari.schema_version="1" \
      io.github.taegyu-heo-bigstar.watari.project="ringo" \
      io.github.taegyu-heo-bigstar.watari.image_component="ringo-gateway" \
      io.github.taegyu-heo-bigstar.watari.contracts='{"ringo.http":"1","ringo.rtsp":"1"}' \
      io.github.taegyu-heo-bigstar.watari.dirty="${VCS_DIRTY}"

COPY infrastructure/nginx/*.inc infrastructure/nginx/*.docker.conf /etc/nginx/
COPY infrastructure/nginx/gateway.sh /usr/local/bin/ringo-gateway
COPY --from=assets /build/apps/client/dist/ /usr/share/nginx/html/
RUN mkdir -p /run/ringo-serve/private /run/ringo-api \
    && chmod 0700 /run/ringo-serve/private \
    && nginx -t -c /etc/nginx/nginx.docker.conf \
    && nginx -t -c /etc/nginx/nginx.local.docker.conf \
    && nginx -t -c /etc/nginx/nginx.local.webrtc.docker.conf
ENTRYPOINT ["/bin/sh", "/usr/local/bin/ringo-gateway"]
