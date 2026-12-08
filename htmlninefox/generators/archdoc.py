"""archdoc.py · 技术文档（架构 / 方案）：用画廊设计系统渲染

旧版在没给内容时画的是 Html九尾狐 自己：五层架构（入口层 / 编排层 / 联盟层…）、六个组件
的流水线、一张八行的组件清单、三条它自己的技术决策。用户要的是自己系统的架构文档，
拿到的是别人的。

这一版：版式来自画廊（分层图、决策记录、方案对比、背景陈述），内容只来自用户——标题、
要点、导入的素材、brief 里写明的分层 / 流程 / 表格 / 决策。页面计划与版式装配见 _pages.py。
"""
from __future__ import annotations

from . import _content as cx, _pages as pages
from ._pages import GENERIC, Builder, Spec, _meta_of, _titled, flow_of, layers_of, primitive_aliases

VOCAB = ["title", "context", "architecture", "flow", "compare", "table", "decisions"]
# 主视觉 / 封面 → 封面页，架构分层 → 架构页，路线图 → 流程页，数据表格 → 组件页；其余基础区块走通用角色
ALIASES = {
    "title": "title", "cover": "title", "context": "context", "background": "context", "proposal": "context",
    "architecture": "architecture", "layer_diagram": "architecture", "arch": "architecture",
    "flow": "flow", "process": "flow", "compare": "compare", "options": "compare",
    "component_table": "table", "table": "table", "decisions": "decisions", "decision": "decisions",
    "tradeoffs": "decisions",
    **primitive_aliases(hero="title", cover="title", layers="architecture", road="flow", table="table"),
}
STRUCTURAL = {"title"}
ROLES = {
    "title": ("cover", "封面"), "context": ("statement", "背景"), "architecture": ("arch", "架构"),
    "flow": ("steps", "流程"), "compare": ("compare", "方案对比"), "table": ("table", "组件"),
    "decisions": ("record", "决策"),
}
ACCEPTS = {
    "title": ("cover", "statement"), "context": ("statement", "stack", "split"),
    "architecture": ("arch", "stack", "table"), "flow": ("steps", "list", "stack"),
    "compare": ("compare", "list", "stack"), "table": ("table", "list"),
    "decisions": ("record", "list", "stack", "close"),
}
PROMPTS = {
    "context": ("背景", "写下这份方案要解决的问题和前提。"),
    "architecture": ("架构分层", "一层一行：层名，加一句职责说明。"),
    "flow": ("流程", "按先后写下每一步。"),
    "compare": ("方案对比", "每个方案的名字和各自的要点。"),
    "table": ("组件清单", "写上表头和每一行数据，一行一条。"),
    "decisions": ("决策记录", "每条决策一个标题，下面写理由。"),
}
SLOTS = {"flow": ["第一步", "第二步", "第三步"]}


def _context(pool: cx.Pool) -> str:
    return pool.copy("context", "background", "problem") or pool.section_text("背景", "上下文", "目标", "现状")


def _decisions(pool: cx.Pool) -> list[tuple[str, list[str]]]:
    """决策：[{title, text}]，标题写着「决策」的导入分块，或一行一条的文字。

    这一页自己写了字的先用它——同一个角色选了两页时，后一页不能把前一页的决策再印一遍。"""
    own = pool.own_text()
    if own:
        return [(line, []) for line in cx.lines_of(own, 5)]
    raw = pool.structured("decisions", "decision_records")
    if isinstance(raw, (list, tuple)):
        out = []
        for item in raw:
            if isinstance(item, dict) and (item.get("title") or item.get("q")):
                out.append((str(item.get("title") or item.get("q")),
                            cx.paragraphs_of(item.get("text") or item.get("a") or item.get("content"))[:3]))
        return out[:5]
    # 标题写着「决策」的导入分块：三段话以内才放到这一页，更长的那块自己出一页
    sections = pool.whole(pool.sections_for("决策", "取舍", "结论"),
                          lambda secs: all(len(cx.paragraphs_of(s.get("content"))) <= 3 for s in secs))
    if sections:
        return [(str(s.get("heading") or ""), cx.paragraphs_of(s.get("content"))[:3]) for s in sections]
    return [(line, []) for line in pool.lines("decisions")]


def bundle(pool: cx.Pool, role: str) -> dict:
    if role == "title":
        return {"title": pool.cover, "lead": pool.copy("subheadline", "summary")}
    if role == "context":
        title, lead, paras = _titled(_context(pool), pool.copy("context_title") or "背景")
        return {"title": title, "lead": lead, "paras": paras}
    if role == "architecture":
        return {"title": pool.copy("architecture_title") or "架构分层", "lead": pool.copy("architecture_sub"),
                "items": [(chip, "") for chip in pool.chips[:5]],
                "extra": {"layers": layers_of(pool), "flow": flow_of(pool)}}
    if role == "flow":
        return {"title": pool.copy("flow_title") or "流程", "lead": pool.copy("flow_sub"),
                "items": [(name, "") for name in flow_of(pool)]}
    if role == "compare":
        return {"title": pool.copy("compare_title") or "方案对比", "lead": pool.copy("compare_sub"), "plans": pool.plans()}
    if role == "table":
        return {"title": pool.copy("table_title") or "组件清单", "lead": pool.copy("table_sub"),
                "table": pool.table("组件", "模块", "接口", "清单")}
    # decisions
    return {"title": pool.copy("decisions_title") or "决策记录", "lead": pool.copy("decisions_sub"),
            "extra": {"decisions": _decisions(pool)}}


def has_content(role: str, pool: cx.Pool) -> bool:
    if role == "context":
        return bool(_context(pool))
    if role == "architecture":
        return len(layers_of(pool)) >= 2
    if role == "flow":
        return len(flow_of(pool)) >= 2
    if role == "compare":
        return len(pool.plans()) >= 2
    if role == "table":
        return bool(pool.table("组件", "模块", "接口", "清单")[1])
    if role == "decisions":
        return bool(_decisions(pool))
    return False


def b_record(pool: cx.Pool, B: dict, shape: dict) -> dict:
    if B["prompt"] or not B["extra"].get("decisions"):
        sections = [(cx.PROMPT + "决策标题", [B["lead"]])]
    else:
        sections = [(head or cx.PROMPT + "决策标题", paras) for head, paras in B["extra"]["decisions"]]
    c = {"sections": [(head, paras) for head, paras in sections]}
    if not B["prompt"]:
        c["meta"] = [("决策", f"{pages._ordinal(len(sections) - 1)}项")] + _meta_of(pool)
    return c


BUILDERS: dict[str, Builder] = {**GENERIC, "record": b_record}
NEEDS = {"record": lambda B: bool(B["extra"].get("decisions"))}


def render(brief: dict, style: dict | None, assets: dict, report: dict | None = None) -> str:
    return pages.render(SPEC, brief, style, assets, report)

SPEC = Spec(
    intent="archdoc", vocabulary=VOCAB, aliases=ALIASES, structural=STRUCTURAL,
    defaults={role: layout for role, (layout, _) in ROLES.items()}, accepts=ACCEPTS,
    labels={role: label for role, (_, label) in ROLES.items()}, bundle=bundle, has_content=has_content,
    prompts=PROMPTS, builders=BUILDERS, needs=NEEDS, slots=SLOTS, first="title",
)
