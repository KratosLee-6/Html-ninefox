"""dashboard.py · 数据看板：用画廊设计系统渲染

旧版的指标卡、柱状图、环形图、订单表、动态全是写死的样例数据：总用户数 24,813、
「深圳·极狐科技 专业版 ¥2,970 已支付」、「支付网关延迟 P99 > 800ms」。任何人生成看板，
拿到的都是这同一套别人的经营数据——看上去像真的报表。

这一版：版式来自画廊（所选页面的那一屏），数据只来自用户——要点里的「说明 + 数字 +
单位」（月活 1.2 万、转化率 4.6%）、brief 里写明的表格与图表序列、导入的素材。没有的
面板不出。页面计划与版式装配见 _pages.py。
"""
from __future__ import annotations

from .. import gallery_kit as kit
from . import _content as cx, _pages as pages
from ._pages import GENERIC, Builder, Spec, _e, _sentences, _slots, charts_of, primitive_aliases

VOCAB = ["kpi", "table", "activity", "board"]
# 画廊里的 overview / funnel / health / burndown 都是「指标 + 面板」这一屏，落在同一个角色上；
# 主视觉 / 封面也落在这一屏，数据表格 → 明细；其余基础区块走通用角色
ALIASES = {
    "kpi": "kpi", "topbar": "kpi", "kpi_row": "kpi", "charts": "kpi", "overview": "kpi", "funnel": "kpi",
    "health": "kpi", "burndown": "kpi", "metrics": "kpi", "table": "table", "details": "table", "oncall": "table",
    "activity": "activity", "notes": "activity", "board": "board",
    **primitive_aliases(hero="kpi", cover="kpi", kpi="kpi", table="table"),
}
STRUCTURAL = {"kpi"}
ROLES = {
    "kpi": ("dash", "概览"), "table": ("table", "明细"), "activity": ("list", "动态"), "board": ("board", "看板"),
}
ACCEPTS = {
    "kpi": ("dash", "stats"), "table": ("table", "list"), "activity": ("list", "table"), "board": ("board", "list"),
}
PROMPTS = {
    "table": ("明细表", "写上表头和每一行数据，一行一条。"),
    "activity": ("动态", "一行一条：时间或类型，后面写发生了什么。"),
    "board": ("看板", "三列，每列若干张卡片：卡片内容、标签、负责人。"),
}


ACTIVITY_HEADS = ("动态", "记录", "日志", "事件")


def _activity(pool: cx.Pool) -> list[str]:
    typed = pool.lines("activity", "updates", "events")
    if typed:
        return typed
    # 标题写着「动态」「日志」的导入分块：八行装得下才放到这一页，更长的留给它自己出一页，不截断
    heads = pool.sections_for(*ACTIVITY_HEADS)
    lines = cx.lines_of("\n".join(str(s.get("content") or "") for s in heads), 9)
    if len(lines) > 8:
        return []
    pool.take(heads)
    return lines


def _columns(pool: cx.Pool):
    raw = pool.structured("columns", "board")
    if not isinstance(raw, (list, tuple)):
        return None
    columns = []
    for col in raw:
        if not isinstance(col, dict) or not col.get("title"):
            continue
        cards = []
        for card in col.get("cards") or []:
            if isinstance(card, str) and card.strip():
                cards.append((card.strip(), [], []))
            elif isinstance(card, dict) and (card.get("text") or card.get("title")):
                cards.append((str(card.get("text") or card.get("title")),
                              [(str(t), "") for t in card.get("tags") or []],
                              [str(w) for w in card.get("who") or card.get("people") or []]))
        columns.append((str(col["title"]), str(len(cards)), cards[:6]))
    return columns or None


def bundle(pool: cx.Pool, role: str) -> dict:
    if role == "kpi":
        # 已经做成指标卡的短句不再进「要点」面板——同一句话不在一屏里出现两遍
        plain = [chip for chip in pool.chips if chip not in pool.number_sources.values()]
        return {"title": pool.copy("title") or f"{pool.brand} · 数据看板".strip(" ·"),
                "lead": pool.copy("subtitle", "period", "updated"), "numbers": pool.numbers[:4],
                "items": [(chip, "") for chip in plain[:6]], "table": pool.table(),
                "extra": {"charts": charts_of(pool)}}
    if role == "table":
        return {"title": pool.copy("table_title") or "明细", "lead": pool.copy("table_sub"),
                "table": pool.table("明细", "清单", "列表", "订单", "记录", "表格")}
    if role == "activity":
        return {"title": pool.copy("activity_title") or "动态", "lead": pool.copy("activity_sub"),
                "items": [_sentences(line) for line in _activity(pool)]}
    # board
    return {"title": pool.copy("board_title") or "看板", "lead": pool.copy("board_sub"),
            "extra": {"columns": _columns(pool)}}


def has_content(role: str, pool: cx.Pool) -> bool:
    if role == "table":
        return bool(pool.table("明细", "清单", "列表", "订单", "记录", "表格")[1])
    if role == "activity":
        return bool(_activity(pool))
    if role == "board":
        return bool(_columns(pool))
    return False


def _panels(B: dict) -> tuple[str, str]:
    """指标下面的面板：用户给的图表、表格，或者要点清单。一块都没有就不画。"""
    out = ""
    for chart in B["extra"].get("charts") or []:
        out += (f'<div class="card panel"><h3>{kit.esc(chart["title"])}</h3>'
                f'<div class="fit">{kit.bars(chart["values"], chart["labels"], height=150, show_values=True)}</div></div>')
    headers, rows = B["table"]
    if rows:
        out += (f'<div class="card panel"><h3>{_e(B["extra"].get("table_title") or "明细")}</h3>'
                f'<div class="fit" style="overflow:auto">{kit.table(headers, rows, hi=None)}</div></div>')
    items = [t for t, _ in B["items"] if t]
    if not out and items:
        out += (f'<div class="card panel"><h3>要点<span>{len(items)}</span></h3><div class="rows">'
                + "".join(f"<div>{_e(t)}</div>" for t in items) + "</div></div>")
    return out, ("c2" if out.count("card panel") >= 2 else "")


def b_dash(pool: cx.Pool, B: dict, shape: dict) -> dict:
    """看板的一屏。侧栏导航写的是本产物自己的各页标题，不是编出来的菜单。"""
    nav = [n for n in B["extra"].get("nav") or [] if n]
    if B["prompt"] or not B["numbers"]:
        kpis = [(w, "—", "", True) for w in _slots(B, 4, "个指标")]
        panels, panel_cls = "", ""
    else:
        kpis = [(label, f"{v}{u}", "", True) for v, u, label in B["numbers"][:4]]
        panels, panel_cls = _panels(B)
    return {"nav": [("", [(n, "", "") for n in nav])], "brand": pool.brand or pool.name,
            "current": B["extra"].get("current") or "", "title": B["title"],
            # 提示语的篇幅放到工具栏里读着像报错：提示版不写在工具栏
            "tools": "" if B["prompt"] else B["lead"],
            "action": pool.copy("cta"), "kpis": kpis, "panels": panels, "panel_cls": panel_cls}


def b_board(pool: cx.Pool, B: dict, shape: dict) -> dict:
    columns = B["extra"].get("columns")
    if B["prompt"] or not columns:
        columns = [(cx.PROMPT + w, "1", [(cx.PROMPT + "一张卡片", [], [])])
                   for w in ("第一列", "第二列", "第三列")]
    return {"title": _e(B["title"]), "lead": B["lead"], "columns": columns}


BUILDERS: dict[str, Builder] = {**GENERIC, "dash": b_dash, "board": b_board}
NEEDS = {"dash": lambda B: True, "board": lambda B: bool(B["extra"].get("columns"))}


def render(brief: dict, style: dict | None, assets: dict, report: dict | None = None) -> str:
    return pages.render(SPEC, brief, style, assets, report)

SPEC = Spec(
    intent="dashboard", vocabulary=VOCAB, aliases=ALIASES, structural=STRUCTURAL,
    defaults={role: layout for role, (layout, _) in ROLES.items()}, accepts=ACCEPTS,
    labels={role: label for role, (_, label) in ROLES.items()}, bundle=bundle, has_content=has_content,
    prompts=PROMPTS, builders=BUILDERS, needs=NEEDS, slots={"kpi": ["指标名一", "指标名二", "指标名三", "指标名四"]},
    # 概览这一屏必出；可一个数字都没给时它只有四张空卡——按提示版出，页面上说的和报告里一致
    blank=lambda role, B: role == "kpi" and not B["numbers"],
)
