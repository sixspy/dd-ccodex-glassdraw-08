from __future__ import annotations

from typing import Any, Callable

from backend.stubs import (
    检修牌未摘禁开拉管机次,
    入窑支数与出窑支数须同笔对齐,
    冷却风机反馈断禁开下一段程控,
    出窑缺应力快测联检,
    双请求抢冷却位占用,
    同窑位双路抢占用牌,
    壁厚样未回禁盖出窑合格章,
    合格章未盖前应力栏禁预填,
    样管号跨窑错挂致错源检定,
    机次结批后禁手改拉速设定,
    炉温未达线禁开拉管机次,
    测厚仪空读禁用估算壁厚顶替,
    试拉批次被库页标成量产可售,
    退火曲线断点禁记入正式窑志,
    错发管须整车退回或影子扣留择一,
)

CutFn = Callable[[str, dict[str, Any]], dict[str, Any]]

CUT_MODULES: list[tuple[str, CutFn]] = [
    ("炉温未达线禁开拉管机次", 炉温未达线禁开拉管机次.evaluate),
    ("壁厚样未回禁盖出窑合格章", 壁厚样未回禁盖出窑合格章.evaluate),
    ("退火曲线断点禁记入正式窑志", 退火曲线断点禁记入正式窑志.evaluate),
    ("机次结批后禁手改拉速设定", 机次结批后禁手改拉速设定.evaluate),
    ("测厚仪空读禁用估算壁厚顶替", 测厚仪空读禁用估算壁厚顶替.evaluate),
    ("冷却风机反馈断禁开下一段程控", 冷却风机反馈断禁开下一段程控.evaluate),
    ("同窑位双路抢占用牌", 同窑位双路抢占用牌.evaluate),
    ("试拉批次被库页标成量产可售", 试拉批次被库页标成量产可售.evaluate),
    ("出窑缺应力快测联检", 出窑缺应力快测联检.evaluate),
    ("错发管须整车退回或影子扣留择一", 错发管须整车退回或影子扣留择一.evaluate),
    ("合格章未盖前应力栏禁预填", 合格章未盖前应力栏禁预填.evaluate),
    ("样管号跨窑错挂致错源检定", 样管号跨窑错挂致错源检定.evaluate),
    ("双请求抢冷却位占用", 双请求抢冷却位占用.evaluate),
    ("入窑支数与出窑支数须同笔对齐", 入窑支数与出窑支数须同笔对齐.evaluate),
    ("检修牌未摘禁开拉管机次", 检修牌未摘禁开拉管机次.evaluate),
]

SCENE_HOOKS: dict[str, list[str]] = {
    "open_draw_run": ["炉温未达线禁开拉管机次", "检修牌未摘禁开拉管机次"],
    "ship_stamp": ["壁厚样未回禁盖出窑合格章", "出窑缺应力快测联检", "合格章未盖前应力栏禁预填"],
    "anneal_log": ["退火曲线断点禁记入正式窑志", "冷却风机反馈断禁开下一段程控"],
    "gauge_read": ["测厚仪空读禁用估算壁厚顶替", "样管号跨窑错挂致错源检定"],
    "slot_lock": ["同窑位双路抢占用牌", "双请求抢冷却位占用"],
    "ship_lot": ["入窑支数与出窑支数须同笔对齐", "错发管须整车退回或影子扣留择一", "试拉批次被库页标成量产可售"],
    "speed_edit": ["机次结批后禁手改拉速设定"],
}


def run_cut_checks(scene: str, ctx: dict[str, Any]) -> list[dict[str, Any]]:
    names = SCENE_HOOKS.get(scene, [])
    lookup = {name: fn for name, fn in CUT_MODULES}
    results: list[dict[str, Any]] = []
    for name in names:
        fn = lookup.get(name)
        if fn:
            results.append(fn(scene, ctx))
    return results


def all_cut_names() -> list[str]:
    return [name for name, _ in CUT_MODULES]