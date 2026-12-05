from __future__ import annotations

from typing import Any

CUT_NAME = "双请求抢冷却位占用"
PRIMARY_SCENE = "slot_lock"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：双请求抢冷却位占用"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "双请求抢冷却位占用" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("cooling_race", 0)) == 1
