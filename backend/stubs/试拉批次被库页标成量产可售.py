from __future__ import annotations

from typing import Any

CUT_NAME = "试拉批次被库页标成量产可售"
PRIMARY_SCENE = "ship_lot"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：试拉批次被库页标成量产可售"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "试拉批次被库页标成量产可售" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("trial_retail_mismatch", 0)) == 1
