from __future__ import annotations

from typing import Any

CUT_NAME = "错发管须整车退回或影子扣留择一"
PRIMARY_SCENE = "ship_lot"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：错发管须整车退回或影子扣留择一"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "错发管须整车退回或影子扣留择一" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("wrong_ship_flag", 0)) == 1
