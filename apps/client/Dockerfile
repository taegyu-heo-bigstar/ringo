# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS node-assets
WORKDIR /build/apps/client
COPY apps/client/package.json ./
RUN npm install --omit=dev --no-audit --no-fund

FROM python:3.12-slim-bookworm AS assets
WORKDIR /build
COPY apps/client/public/ apps/client/public/
COPY apps/client/src/ apps/client/src/
COPY apps/client/scripts/ apps/client/scripts/
COPY contracts/fault-codes.json contracts/fault-codes.json
COPY --from=node-assets /build/apps/client/node_modules apps/client/node_modules
RUN python apps/client/scripts/build.py

FROM nginx:1.28-alpine
COPY infrastructure/nginx/nginx.docker.conf /etc/nginx/nginx.conf
COPY --from=assets /build/apps/client/dist/ /usr/share/nginx/html/
RUN nginx -t
