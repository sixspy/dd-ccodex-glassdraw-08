from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from backend.gauges import service as gauge_svc
from backend.identity.routes import _require_session

router = APIRouter(prefix="/gauges", tags=["gauges"])


class GaugeBody(BaseModel):
    sample_tube_no: str
    kiln_slot_code: str
    measured_mm: float | None = None
    gauge_reading_ok: bool = True


class ReleaseBody(BaseModel):
    lot_id: int


@router.get("/wall")
def wall_gauges(kiln_slot: str | None = None, authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    return {"items": gauge_svc.gauge_table_enriched() if not kiln_slot else gauge_svc.list_gauges(kiln_slot)}


@router.post("/wall")
def post_gauge(body: GaugeBody, authorization: str | None = Header(default=None)) -> dict:
    session = _require_session(authorization)
    result = gauge_svc.record_gauge_reading(
        body.sample_tube_no,
        body.kiln_slot_code,
        body.measured_mm,
        body.gauge_reading_ok,
        session["user_id"],
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason") or result.get("cuts"))
    return result


@router.post("/wall/{gauge_id}/return")
def sample_return(gauge_id: int, authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    return gauge_svc.mark_sample_returned(gauge_id)


@router.get("/summary")
def summary(authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    return gauge_svc.joint_inspection_summary()


@router.get("/releases")
def releases(authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    return {"items": gauge_svc.list_releases()}


@router.post("/releases")
def approve_release(body: ReleaseBody, authorization: str | None = Header(default=None)) -> dict:
    session = _require_session(authorization)
    result = gauge_svc.approve_joint_release(body.lot_id, session)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason"))
    return result