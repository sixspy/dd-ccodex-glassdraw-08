from __future__ import annotations

from typing import Any

CUT_NAME = "同窑位双路抢占用牌"
PRIMARY_SCENE = "slot_lock"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：同窑位双路抢占用牌"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "同窑位双路抢占用牌" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("dual_claim", 0)) == 1
