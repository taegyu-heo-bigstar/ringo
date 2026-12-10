# syntax=docker/dockerfile:1
# Build local frontend assets; no Node.js or Python required on the host.
FROM node:22-bookworm-slim AS node-assets
WORKDIR /build/frontend
COPY frontend/package.json ./
RUN npm install --omit=dev --no-audit --no-fund

FROM python:3.12-slim-bookworm AS assets
WORKDIR /build
COPY frontend/ frontend/
COPY --from=node-assets /build/frontend/node_modules frontend/node_modules
COPY scripts/setup_assets.py scripts/setup_assets.py
RUN python scripts/setup_assets.py

FROM nginx:1.28-alpine AS gateway
COPY config/nginx.docker.conf /etc/nginx/nginx.conf
COPY --from=assets /build/frontend/index.html /usr/share/nginx/html/index.html
COPY --from=assets /build/frontend/manifest.json /usr/share/nginx/html/manifest.json
COPY --from=assets /build/frontend/css /usr/share/nginx/html/css
COPY --from=assets /build/frontend/js /usr/share/nginx/html/js
COPY --from=assets /build/frontend/vendor /usr/share/nginx/html/vendor
COPY --from=assets /build/frontend/icons /usr/share/nginx/html/icons
RUN nginx -t

FROM python:3.12-slim-bookworm AS backend
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN python -m pip install -r requirements.txt
COPY backend/ backend/
COPY scripts/docker_entrypoint.py scripts/docker_entrypoint.py
RUN mkdir -p /app/runtime/data /app/runtime/logs
CMD ["python", "scripts/docker_entrypoint.py"]

FROM backend AS test
COPY requirements-dev.txt ./
RUN python -m pip install -r requirements-dev.txt
COPY tests/ tests/
CMD ["python", "-m", "pytest", "-q"]
