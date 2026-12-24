# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src SNR_CONTRACT_DIR=/app/contracts
WORKDIR /app

ARG PROJECT_VERSION=0.0.3
ARG VCS_REVISION=
ARG VCS_DIRTY=unknown
LABEL org.opencontainers.image.version="${PROJECT_VERSION}" \
      org.opencontainers.image.revision="${VCS_REVISION}" \
      org.opencontainers.image.source="https://github.com/taegyu-heo-bigstar/ringo" \
      io.github.taegyu-heo-bigstar.watari.schema_version="1" \
      io.github.taegyu-heo-bigstar.watari.project="ringo" \
      io.github.taegyu-heo-bigstar.watari.image_component="ringo-backend" \
      io.github.taegyu-heo-bigstar.watari.contracts='{"ringo.http":"1","ringo.rtsp":"1"}' \
      io.github.taegyu-heo-bigstar.watari.dirty="${VCS_DIRTY}"

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
COPY apps/server/requirements.txt ./
RUN python -m pip install -r requirements.txt
COPY apps/server/src/ src/
COPY VERSION ./
COPY scripts/version_build.py scripts/version_build.py
RUN python3 scripts/version_build.py backend "$PROJECT_VERSION" "$VCS_REVISION" "$VCS_DIRTY" src/snr_server/_build_version.json
COPY contracts/ contracts/
COPY deployment/docker/entrypoint.py deployment/docker/entrypoint.py
RUN mkdir -p /app/runtime/data /app/runtime/logs
CMD ["python", "deployment/docker/entrypoint.py"]

FROM runtime AS test
COPY apps/server/requirements-dev.txt ./
RUN python -m pip install -r requirements-dev.txt
COPY apps/server/tests/ tests/
CMD ["python", "-m", "pytest", "-q"]
