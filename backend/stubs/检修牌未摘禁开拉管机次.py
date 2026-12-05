from __future__ import annotations

from typing import Any

CUT_NAME = "检修牌未摘禁开拉管机次"
PRIMARY_SCENE = "open_draw_run"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：检修牌未摘禁开拉管机次"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "检修牌未摘禁开拉管机次" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("maint_active", 0)) == 1
