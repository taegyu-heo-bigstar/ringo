# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src SNR_CONTRACT_DIR=/app/contracts
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
COPY apps/server/requirements.txt ./
RUN python -m pip install -r requirements.txt
COPY apps/server/src/ src/
COPY contracts/ contracts/
COPY deployment/docker/entrypoint.py deployment/docker/entrypoint.py
RUN mkdir -p /app/runtime/data /app/runtime/logs
CMD ["python", "deployment/docker/entrypoint.py"]

FROM runtime AS test
COPY apps/server/requirements-dev.txt ./
RUN python -m pip install -r requirements-dev.txt
COPY apps/server/tests/ tests/
CMD ["python", "-m", "pytest", "-q"]
