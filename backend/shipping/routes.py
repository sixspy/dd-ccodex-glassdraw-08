from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from backend.identity.routes import _require_session
from backend.shipping import service as ship_svc

router = APIRouter(prefix="/shipping", tags=["shipping"])


class LotBody(BaseModel):
    run_id: int | None = None
    slot_id: int | None = None
    in_tube_count: int = Field(gt=0, le=500)
    trial_batch: int = 0
    retail_tag: str = "hold"


class OutCountBody(BaseModel):
    out_tube_count: int = Field(ge=0, le=500)


class StressBody(BaseModel):
    stress_mpa: float = Field(gt=0, le=200)


class StampBody(StressBody):
    pass


class DispositionBody(BaseModel):
    mode: str


class RetailBody(BaseModel):
    retail_tag: str


class OccupyBody(BaseModel):
    delta: int


@router.get("/lots")
def lots(status: str | None = None, authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    return {"items": ship_svc.list_lots(status)}


@router.post("/lots")
def create_lot(body: LotBody, authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    return ship_svc.create_ship_lot(body.model_dump())


@router.post("/lots/{lot_id}/out-count")
def out_count(lot_id: int, body: OutCountBody, authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    result = ship_svc.align_out_count(lot_id, body.out_tube_count)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason") or result.get("cuts"))
    return result


@router.post("/lots/{lot_id}/stress")
def stress(lot_id: int, body: StressBody, authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    result = ship_svc.record_stress_check(lot_id, body.stress_mpa)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason"))
    return result


@router.post("/lots/{lot_id}/stamp")
def stamp(lot_id: int, body: StampBody, authorization: str | None = Header(default=None)) -> dict:
    session = _require_session(authorization)
    result = ship_svc.apply_pass_stamp(lot_id, body.stress_mpa, session["user_id"])
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason") or result.get("cuts"))
    return result


@router.post("/lots/{lot_id}/wrong-ship")
def wrong_ship(lot_id: int, body: DispositionBody, authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    result = ship_svc.wrong_ship_disposition(lot_id, body.mode)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason"))
    return result


@router.patch("/lots/{lot_id}/retail")
def retail(lot_id: int, body: RetailBody, authorization: str | None = Header(default=None)) -> dict:
    session = _require_session(authorization)
    try:
        result = ship_svc.set_retail_tag(lot_id, body.retail_tag, session)
    except Exception:
        # 落库失败：正式零售标记零改（服务端已在事务内回滚）。
        raise HTTPException(status_code=500, detail="零售标签落库失败，已整体回滚")
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason"))
    return result


@router.get("/slots")
def slots(authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    return {"items": ship_svc.list_slots()}


@router.post("/slots/{slot_id}/occupy")
def occupy(slot_id: int, body: OccupyBody, authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    result = ship_svc.occupy_slot(slot_id, body.delta)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason"))
    return result


@router.get("/stats")
def stats(authorization: str | None = Header(default=None)) -> dict:
    _require_session(authorization)
    return ship_svc.shipping_dashboard()