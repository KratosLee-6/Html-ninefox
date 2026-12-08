"""poster.py · 宣传海报：用画廊设计系统渲染

旧版把时间（2026.09.12 14:00）、地点（线上直播 · 免费报名）、嘉宾（Skill 联盟三位作者）、
行动号召（立即扫码报名）全写死了，左上角还印着 Html九尾狐 的狐狸标。给读书会做海报，
上面写的是另一场活动的地点。

这一版：版式来自画廊（海报页 + 详情页），文字只来自用户——标题、副标题、要点里的数字、
brief 里写明的时间地点与联系方式、导入的素材。页面计划与版式装配见 _pages.py。
"""
from __future__ import annotations

from . import _content as cx, _pages as pages
from ._pages import GENERIC, Builder, Spec, _e, _meta_of, primitive_aliases

VOCAB = ["poster", "details"]
# 旧词汇表里 headline / key_info / action_bar 是海报上的三块，都落在海报页这一个角色上；
# 主视觉 / 封面 / CTA 也是海报页，KPI / 路线图是详情页；其余基础区块走通用角色
ALIASES = {
    "poster": "poster", "headline": "poster", "key_info": "poster", "action_bar": "poster", "cover": "poster",
    "details": "details", "roadmap": "details",
    **primitive_aliases(hero="poster", cover="poster", cta="poster", kpi="details", road="details"),
}
STRUCTURAL = {"poster"}
ROLES = {"poster": ("poster", "海报"), "details": ("splitband", "详情")}
ACCEPTS = {"poster": ("poster",), "details": ("splitband", "statement", "stack")}
PROMPTS = {"details": ("两个亮点", "选两个最能说明活动的数字或事实，一栏一个。")}


def _facts(pool: cx.Pool) -> list[tuple[str, str]]:
    """信息栏：brief 里写明的时间地点在前，其后是需求原文里的日期、地点和带单位的数字。"""
    return _meta_of(pool) + pool.facts


def _highlights(pool: cx.Pool) -> list[tuple[str, str, str]]:
    """详情页左右两栏的亮点：大字只放数字或两个字以内的标签——250px 的字一栏只放得下两个。"""
    highlights = [(v, f"{u} · {label}", pool.number_sources.get(v, "")) for v, u, label in pool.numbers[:2]]
    for label, value in pool.facts:
        if len(highlights) >= 2:
            break
        if len(label) <= 2 and all(value not in h[2] for h in highlights):
            highlights.append((label, value, ""))
    return highlights


def bundle(pool: cx.Pool, role: str) -> dict:
    fact_values = {value for _, value in pool.facts}
    if role == "poster":
        cta = pool.copy("cta")
        return {"brand": pool.brand or pool.name, "tag": pool.copy("tag", "event_type") or "宣传海报",
                "kicker": "", "title": pool.cover,
                # 日期、地点已经在信息栏里，副标题不把它们再念一遍
                "sub": pool.copy("subheadline", "hero_sub", "summary")
                or " · ".join(chip for chip in pool.chips[:4] if chip not in pool.number_sources.values()
                              and not any(chip.endswith(value) or value in chip for value in fact_values)),
                "info": _facts(pool)[:6] + ([("行动", cta)] if cta else [])}
    return {"title": "亮点", "numbers": pool.numbers[:2], "items": _highlights(pool)}


def has_content(role: str, pool: cx.Pool) -> bool:
    return bool(_highlights(pool))


def b_poster(pool: cx.Pool, B: dict, shape: dict) -> dict:
    # 提示版（比如同一张海报选了两页、后一页没有自己的内容）没有品牌、标签这些字段：缺的留空
    c = {key: B.get(key, "") for key in ("brand", "tag", "kicker", "sub")}
    if B["prompt"]:
        c["sub"] = B["lead"]
    lines, size = cx.fit_title(B["title"], 1136, 148)
    c["title"] = [_e(line) for line in lines] or [_e(pool.cover)]
    c["size"] = size
    c["info"] = list(B.get("info") or [])
    return c


def b_splitband(pool: cx.Pool, B: dict, shape: dict) -> dict:
    """海报内页：左右两块满幅色面，各放一个亮点。"""
    if B["prompt"] or not B["items"]:
        left = ("—", cx.PROMPT + "左栏亮点", B["lead"])
        right = ("—", cx.PROMPT + "右栏亮点", B["lead"])
    else:
        (big_a, title_a, desc_a), (big_b, title_b, desc_b) = (list(B["items"]) + [("", "", "")] * 2)[:2]
        left, right = (big_a or "—", title_a, desc_a), (big_b or "—", title_b, desc_b)
    # 两个汉字的大字（「时间」）比数字宽，放 250px 会顶着两边的边
    size = {"size": 150} if any(not big.strip("0123456789.,") for big in (left[0], right[0])) else {}
    return {"left": left, "right": right, **size}


BUILDERS: dict[str, Builder] = {**GENERIC, "poster": b_poster, "splitband": b_splitband}


def render(brief: dict, style: dict | None, assets: dict, report: dict | None = None) -> str:
    return pages.render(SPEC, brief, style, assets, report)

SPEC = Spec(
    intent="poster", vocabulary=VOCAB, aliases=ALIASES, structural=STRUCTURAL,
    defaults={role: layout for role, (layout, _) in ROLES.items()}, accepts=ACCEPTS,
    labels={role: label for role, (_, label) in ROLES.items()}, bundle=bundle, has_content=has_content,
    prompts=PROMPTS, builders=BUILDERS, first="poster",
)
