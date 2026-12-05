from __future__ import annotations

from typing import Any

CUT_NAME = "出窑缺应力快测联检"
PRIMARY_SCENE = "ship_stamp"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：出窑缺应力快测联检"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "出窑缺应力快测联检" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("stress_checked", 1)) == 0
