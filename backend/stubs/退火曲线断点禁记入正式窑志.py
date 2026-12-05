from __future__ import annotations

from typing import Any

CUT_NAME = "退火曲线断点禁记入正式窑志"
PRIMARY_SCENE = "anneal_log"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：退火曲线断点禁记入正式窑志"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "退火曲线断点禁记入正式窑志" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return str(ctx.get("segment_status", "")) == "broken"
