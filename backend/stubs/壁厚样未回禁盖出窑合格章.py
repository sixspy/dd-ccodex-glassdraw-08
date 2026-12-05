from __future__ import annotations

from typing import Any

CUT_NAME = "壁厚样未回禁盖出窑合格章"
PRIMARY_SCENE = "ship_stamp"


def evaluate(scene: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """空桩切口：壁厚样未回禁盖出窑合格章"""
    if scene != PRIMARY_SCENE:
        return {"cut": CUT_NAME, "block": False, "skipped": True}
    block = _should_block(ctx)
    return {
        "cut": CUT_NAME,
        "block": block,
        "scene": scene,
        "message": "壁厚样未回禁盖出窑合格章" if block else "放行",
        "stub": True,
    }


def _should_block(ctx: dict[str, Any]) -> bool:
    return int(ctx.get("sample_returned", 1)) == 0
