# Server application

Python/FastAPI modular monolith. API routes and security middleware in api/, camera/session orchestration and supervisor in application/, shared models and contracts in domain/, FFmpeg/SQLite/journal adapters in infrastructure/. The backend binds to loopback only and remains a single worker.

From root, use `docker compose build backend` or `docker compose --profile test run --build --rm --no-deps test`. Native tests: install apps/server/requirements-dev.txt and run `python -m pytest apps/server` from the repository root (or cd apps/server first and run pytest). The shared contract is loaded from the repository or SNR_CONTRACT_DIR.

The client source is not a server build dependency.
