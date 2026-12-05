from __future__ import annotations

from typing import Any

CUT_NAME = "样管号跨窑错挂致错源检定"
PRIMARY_SCENE = "gauge_read"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：样管号跨窑错挂致错源检定"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "样管号跨窑错挂致错源检定" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("kiln_mismatch", 0)) == 1
