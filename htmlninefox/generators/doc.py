"""doc.py · 文档（报告 / 方案 / 白皮书）：用画廊设计系统渲染

旧版在没给内容时自带一整套虚构文档：三个章节（背景与目标 / 方案与路径 / 风险与对策）、
三个关键数字（3 阶段 / 8 周 / 5 项）、一张里程碑计划表，页脚写着「编制：Html九尾狐」。
用户的标题下面，接的是一份别人的项目计划。

这一版：版式来自画廊（左侧目录 + 正文、封面、结语），文字只来自用户——标题、要点、
导入的素材分块（一块一页，长了续页）、brief 里写明的表格与问答。页面计划与版式装配见
_pages.py。
"""
from __future__ import annotations

from . import _content as cx, _pages as pages
from ._pages import (GENERIC, Builder, Spec, _e, _hint, _lead_once, _lines, _prose, _title, _titled,
                     primitive_aliases)

VOCAB = ["cover", "summary", "body", "key_points", "table", "faq", "conclusion"]
# 主视觉 / 封面 → 封面页，特性网格 → 要点页，FAQ / 数据表格 各归各页，CTA → 结论页；其余基础区块走通用角色
ALIASES = {
    "cover": "cover", "title": "cover", "summary": "summary", "body": "body", "sections": "body",
    "howto": "body", "reference": "body", "overview": "body", "solution": "body", "roadmap": "body",
    "key_points": "key_points", "table": "table",
    "api": "table", "faq": "faq", "conclusion": "conclusion", "closing": "conclusion",
    **primitive_aliases(hero="cover", cover="cover", cta="conclusion", feats="key_points", faq="faq", table="table"),
}
STRUCTURAL = {"cover"}
ROLES = {
    "cover": ("cover", "封面"), "summary": ("stack", "摘要"), "body": ("doc", "正文"),
    "key_points": ("tiles", "要点"), "table": ("table", "表格"), "faq": ("list", "常见问题"),
    "conclusion": ("close", "结论"),
}
ACCEPTS = {
    "cover": ("cover", "doc", "statement"), "summary": ("stack", "statement", "list", "doc"),
    "body": ("doc", "essay", "stack"), "key_points": ("tiles", "list", "stats", "steps"),
    "table": ("table", "list"), "faq": ("list",), "conclusion": ("close", "stack", "statement", "doc"),
}
PROMPTS = {
    "summary": ("摘要", "用两三句话写下这份文档的摘要。"),
    "body": ("正文", "把正文贴进需求里，或者导入 Word / PDF。"),
    "key_points": ("要点", "每个要点一张卡：一句标题，一句说明。"),
    "table": ("表格", "写上表头和每一行数据，一行一条。"),
    "faq": ("常见问题", "一行一个问题：先写问题，问号后面写回答。"),
    "conclusion": ("结论", "写下这份文档的结论和下一步。"),
}
SLOTS = {"key_points": ["第一个要点", "第二个要点", "第三个要点"], "faq": ["第一个问题", "第二个问题", "第三个问题"]}


def _text(pool: cx.Pool, keys: tuple[str, ...], headings: tuple[str, ...]) -> str:
    return pool.copy(*keys) or pool.section_text(*headings)


SUMMARY_HEADS = ("摘要", "概述", "引言", "背景")


def bundle(pool: cx.Pool, role: str) -> dict:
    if role == "cover":
        # 摘要留给摘要页：封面的引言只取副标题一类的字段，不然同一句话会在两页各印一遍
        return {"title": pool.cover, "lead": pool.copy("subheadline", "hero_sub")}
    if role == "summary":
        typed = pool.copy("summary", "abstract", "intro")
        own = pool.section_text(*SUMMARY_HEADS)
        heads = pool.sections_for(*SUMMARY_HEADS)
        if own and typed:
            # 文档自己的摘要章节是正文（Word 导入的方案都有「执行摘要」），简报里写的摘要放在前面当引言
            return {"title": heads[0].get("heading") or "摘要", "lead": typed, "paras": cx.paragraphs_of(own, 400)}
        title, lead, paras = _titled(own or typed, "摘要",
                                     (heads[0].get("heading") if own else None) or pool.copy("summary_title"))
        return {"title": title, "lead": lead, "paras": paras}
    if role == "body":
        title, _, paras = _titled(pool.copy("body"), "正文", pool.copy("body_title"))
        return {"title": title, "lead": "", "paras": paras}
    if role == "key_points":
        return {"title": pool.copy("key_points_title") or "要点", "lead": pool.copy("key_points_sub"),
                "items": [(chip, "") for chip in pool.chips[:6]]}
    if role == "table":
        return {"title": pool.copy("table_title") or "表格", "lead": pool.copy("table_sub"),
                "table": pool.table("表格", "清单", "明细", "计划", "里程碑")}
    if role == "faq":
        return {"title": pool.copy("faq_title") or "常见问题", "lead": pool.copy("faq_sub"),
                "items": pool.faq() or [(line, "") for line in pool.lines("faq")], "qa": True}
    # conclusion：结尾版式只印引言，段落版式只印正文——两处给同一份话，各印各的，不丢也不重
    text = _text(pool, ("conclusion", "closing", "next_steps"), ("结论", "总结", "下一步"))
    return {"title": pool.copy("conclusion_title") or "结论", "lead": " ".join(text.split()),
            "paras": cx.paragraphs_of(text, 400)}


def has_content(role: str, pool: cx.Pool) -> bool:
    if role == "summary":
        return bool(_text(pool, ("summary", "abstract", "intro"), ("摘要", "概述", "引言", "背景")))
    if role == "body":
        return bool(pool.copy("body"))
    if role == "key_points":
        return bool(pool.chips)
    if role == "table":
        return bool(pool.table("表格", "清单", "明细", "计划", "里程碑")[1])
    if role == "faq":
        return bool(pool.faq() or pool.copy("faq"))
    if role == "conclusion":
        return bool(_text(pool, ("conclusion", "closing", "next_steps"), ("结论", "总结", "下一步")))
    return False


def b_doc(pool: cx.Pool, B: dict, shape: dict) -> dict:
    """文档页：左侧目录写的是本产物自己的各页标题。"""
    nav = [n for n in B["extra"].get("nav") or [] if n]
    # 文档页的标题是用户自己的章节名，导入的 Word 里常有二十来字的：放不下就降字号
    title, size = _title(B["title"], 900, 48)
    if B["prompt"]:
        body = _hint(B["lead"])
    elif B["paras"]:
        body = _prose(list(B["paras"]))
    else:
        body = ""
    return {"toc": [("", nav)], "brand": pool.brand or pool.name,
            "current": B["extra"].get("current") or B["title"], "version": pool.copy("version"),
            "updated": pool.copy("updated", "date"), "kicker": B["kicker"] or "", "title": title, "size": size,
            "lead": "" if B["prompt"] else _lead_once(B["lead"], list(B["paras"])), "body": body, "two": False}


def b_essay(pool: cx.Pool, B: dict, shape: dict) -> dict:
    if B["prompt"] or not B["paras"]:
        return {"body": _hint(B["lead"]) if B["prompt"] else "", "aside": ""}
    return {"body": "".join(f"<p>{_e(line)}</p>" for line in B["paras"]), "aside": ""}


BUILDERS: dict[str, Builder] = {**GENERIC, "doc": b_doc, "essay": b_essay}
# 文档页只有标题也是一页（目录式封面）；随笔页要有正文
NEEDS = {"essay": lambda B: bool(B["paras"])}


def render(brief: dict, style: dict | None, assets: dict, report: dict | None = None) -> str:
    return pages.render(SPEC, brief, style, assets, report)

SPEC = Spec(
    intent="doc", vocabulary=VOCAB, aliases=ALIASES, structural=STRUCTURAL,
    defaults={role: layout for role, (layout, _) in ROLES.items()}, accepts=ACCEPTS,
    labels={role: label for role, (_, label) in ROLES.items()}, bundle=bundle, has_content=has_content,
    prompts=PROMPTS, builders=BUILDERS, needs=NEEDS, slots=SLOTS, first="cover",
)
