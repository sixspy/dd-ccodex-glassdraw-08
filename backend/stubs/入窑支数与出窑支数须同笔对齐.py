from __future__ import annotations

from typing import Any

CUT_NAME = "入窑支数与出窑支数须同笔对齐"
PRIMARY_SCENE = "ship_lot"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：入窑支数与出窑支数须同笔对齐"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "入窑支数与出窑支数须同笔对齐" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("count_mismatch", 0)) == 1
