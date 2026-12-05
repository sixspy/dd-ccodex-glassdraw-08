from __future__ import annotations

from typing import Any

CUT_NAME = "机次结批后禁手改拉速设定"
PRIMARY_SCENE = "speed_edit"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：机次结批后禁手改拉速设定"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "机次结批后禁手改拉速设定" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return str(ctx.get("batch_status", "")) == "closed"
