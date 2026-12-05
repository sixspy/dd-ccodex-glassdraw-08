from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.anneal.routes import router as anneal_router
from backend.db.connection import init_database
from backend.furnace.routes import router as furnace_router
from backend.gauges.routes import router as gauges_router
from backend.identity.routes import router as identity_router
from backend.mutex.routes import router as mutex_router
from backend.shipping.routes import router as shipping_router

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"

app = FastAPI(title="玻璃拉管退火台", version="1.0.0")


@app.on_event("startup")
def on_startup() -> None:
    init_database()


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "glassdraw"}


app.include_router(identity_router, prefix="/api/v1")
app.include_router(mutex_router, prefix="/api/v1")
app.include_router(furnace_router, prefix="/api/v1")
app.include_router(anneal_router, prefix="/api/v1")
app.include_router(gauges_router, prefix="/api/v1")
app.include_router(shipping_router, prefix="/api/v1")


@app.get("/")
def spa_index() -> FileResponse:
    return FileResponse(FRONTEND / "index.html")


app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")