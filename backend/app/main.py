"""FastAPI application entry point."""
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router
from .api.ws import manager
from .config import get_settings
from .services.runtime import BadRequest, NotFound, runtime

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("ner.main")
settings = get_settings()
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)


async def risk_loop() -> None:
    while True:
        await asyncio.sleep(settings.risk_refresh_seconds)
        try:
            await asyncio.to_thread(runtime.risk_cycle)
        except Exception:
            log.exception("Risk refresh failed")


async def vehicle_loop() -> None:
    dt_min = settings.sim_tick_seconds * settings.sim_speedup / 60.0
    while True:
        await asyncio.sleep(settings.sim_tick_seconds)
        try:
            await asyncio.to_thread(runtime.vehicle_cycle, dt_min)
        except Exception:
            log.exception("Vehicle update failed")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    manager.bind(asyncio.get_running_loop())
    runtime.publish = manager.publish_threadsafe
    await asyncio.to_thread(runtime.start)
    tasks = [asyncio.create_task(risk_loop()), asyncio.create_task(vehicle_loop())]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()


app = FastAPI(
    title="NER Smart Logistics & Accessibility Intelligence Platform",
    description="Predict before you reroute: disruption prediction, risk-aware routing and live tracking for the North Eastern Region.",
    version="1.0.0",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(NotFound)
async def not_found_handler(_request, exc: NotFound):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(BadRequest)
async def bad_request_handler(_request, exc: BadRequest):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


app.include_router(router)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        await ws.send_text('{"type": "hello"}')
        while True:
            await ws.receive_text()  # clients send keep-alive pings; content is ignored
    except WebSocketDisconnect:
        pass
    except Exception:
        log.debug("WebSocket closed", exc_info=True)
    finally:
        manager.disconnect(ws)
