"""Composition root: dependency construction and application lifecycle."""
import asyncio
import logging
import sqlite3
import threading
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI

from .infrastructure.capture import CaptureManager
from .infrastructure.persistence.database import Store
from .infrastructure.faults import FaultManager
from .settings import Settings
from .application.supervisor import Supervisor
from .application.cameras import camera_service
from .application.sessions import session_service
from .api.security import install_security
from .api.crypto_routes import crypto_router
from .application.crypto_sessions import CryptoService
from .api.routes import camera_router, session_router, system_router
from .domain.tailscale_version import host_advisory

logger = logging.getLogger(__name__)

def create_app(settings=None, capture=None):
    settings = settings or Settings.from_env()
    store = Store(settings.db_path)
    capture = capture or CaptureManager(settings.log_dir, settings.ffmpeg, settings.allow_test_source)
    control_lock = threading.RLock()
    faults = FaultManager(settings.log_dir)
    crypto = CryptoService(settings, faults)
    supervisor = Supervisor(store, capture, faults, control_lock, settings.db_path.parent)
    protocols = [settings.hls_protocol] + (["WebRTC"] if settings.webrtc else [])
    cameras = camera_service(store,capture,settings,supervisor,control_lock)
    sessions = session_service(store,settings,faults,control_lock,protocols,cameras)

    async def expiration_loop():
        while True:
            await asyncio.sleep(settings.heartbeat_seconds)
            try:
                await asyncio.to_thread(sessions.expire)
                if settings.crypto_mode=="REQUIRED":
                    await asyncio.to_thread(crypto.sweep, store)
            except sqlite3.Error:
                faults.event("SES_RECORD_FAILED")
                logger.exception("Session expiration failed")

    async def supervision_loop(stop):
        while not stop.is_set():
            try:
                await asyncio.to_thread(supervisor.tick)
            except (OSError, sqlite3.Error, RuntimeError):
                faults.event("DEP_SUPERVISION_FAILED")
                logger.exception("Supervision failed")
            try:
                await asyncio.wait_for(stop.wait(), timeout=5)
            except asyncio.TimeoutError:
                pass

    @asynccontextmanager
    async def lifespan(app):
        faults.open()
        try:
            settings.validate()
        except ValueError:
            faults.event("CFG_INVALID_VALUE")
            faults.close()
            raise
        try:
            store.initialize()
        except sqlite3.Error:
            faults.event("DB_OPERATION_FAILED")
            faults.close()
            raise
        if settings.crypto_mode=="REQUIRED":
            try:
                crypto.keys.prepare()
            except OSError:
                faults.event("CRY_KEY_STORE_UNAVAILABLE")
                faults.close()
                raise
        app.state.tailscale_advisory = await asyncio.to_thread(host_advisory)
        ts = app.state.tailscale_advisory
        if ts["status"] == "BELOW_RECOMMENDED":
            logging.getLogger("uvicorn.error").warning(
                "Tailscale Host %s is below recommended %s; operation continues.",
                ts["version"], ts["recommended_min"])
        elif ts["status"] == "UNKNOWN":
            logging.getLogger("uvicorn.error").info("Tailscale Host version unknown; operation continues.")
        store.finish_open("HOST_RESTART")
        for row in store.all("SELECT * FROM shinigami WHERE enabled=1"):
            await asyncio.to_thread(capture.start, row)
        task = asyncio.create_task(expiration_loop())
        stop = asyncio.Event()
        monitor = asyncio.create_task(supervision_loop(stop)) if isinstance(capture, CaptureManager) else None
        try:
            yield
        finally:
            stop.set()
            if monitor:
                await monitor
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            try:
                await asyncio.to_thread(capture.stop_all)
            finally:
                try:
                    store.finish_open("HOST_SHUTDOWN")
                finally:
                    faults.close()

    app = FastAPI(title="Shinigami no Ringo", version="0.0.1",
                  docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.store = store
    app.state.faults = faults
    app.state.supervisor = supervisor

    app.state.crypto = crypto
    install_security(app,settings,faults,crypto)
    app.include_router(crypto_router(crypto,cameras))
    app.include_router(system_router(store,capture,settings,supervisor,faults,protocols,cameras))
    app.include_router(camera_router(cameras))
    app.include_router(session_router(sessions))
    return app

app = create_app()
