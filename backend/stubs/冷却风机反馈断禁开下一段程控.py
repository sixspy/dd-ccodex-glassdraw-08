from __future__ import annotations

from typing import Any

CUT_NAME = "冷却风机反馈断禁开下一段程控"
PRIMARY_SCENE = "anneal_log"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：冷却风机反馈断禁开下一段程控"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "冷却风机反馈断禁开下一段程控" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("fan_feedback_ok", 1)) == 0
