"""landing.py · 产品官网：用画廊设计系统渲染的长页面

旧版内置了一款虚构 SaaS 的全套文案：定价（免费版 ¥0 / 专业版 ¥99）、常见问题（「数据安全
如何保障？」）、一段终端动画、六张共用填充语的功能卡，外加「产品界面预览区 —— 由
Html九尾狐 生成」和页脚的「Powered by Html九尾狐」。给保温杯做官网，这些原样出现。

这一版只有两件事：版式来自画廊（滚动的长页面，每一段就是画廊里的那一页），文字只来自
用户——标题、要点短句、数字、导入的素材，以及 brief 里写明的方案与问答。没给内容的段
在自动模式下不出；用户显式选了的段出「【待补充】」提示版。页面计划与版式装配见 _pages.py。
"""
from __future__ import annotations

from .. import gallery_kit as kit
from . import _content as cx, _pages as pages
from ._pages import GENERIC, Builder, Spec, _e, _sentences, _slots, _window, primitive_aliases

VOCAB = ["hero", "features", "metrics", "showcase", "pricing", "faq", "cta"]
# 词汇表的 id、画廊页面的 id、拖拽用的 block_id，都指向同一个角色；其余基础区块走通用角色
ALIASES = {
    "hero": "hero", "nav": "hero", "features": "features", "metrics": "metrics", "showcase": "showcase",
    "pricing": "pricing", "faq": "faq", "cta": "cta", "cta_footer": "cta",
    **primitive_aliases(hero="hero", cover="hero", cta="cta", feats="features", kpi="metrics",
                        pricing="pricing", faq="faq"),
}
STRUCTURAL = {"hero", "cta"}
ROLES = {
    "hero": ("cover", "首屏"), "features": ("tiles", "功能"), "metrics": ("stats", "数据"),
    "showcase": ("showcase", "演示"),
    # 定价优先用方案对比：清单版式装得下价钱，却会把写明的方案（名字、包含什么）漏掉
    "pricing": ("compare", "定价"), "faq": ("list", "常见问题"),
    "cta": ("close", "行动"),
}
ACCEPTS = {
    "hero": ("cover", "statement"), "features": ("tiles", "works", "steps", "list"),
    "metrics": ("stats", "list"), "showcase": ("showcase", "split", "stack"),
    "pricing": ("compare", "stats", "list", "tiles"), "faq": ("list",), "cta": ("close", "statement"),
}
PROMPTS = {
    "features": ("功能亮点", "每个功能一张卡：一句标题，一句说明。"),
    "metrics": ("几个数字", "写下最能说明产品的两三个数字，带上单位。"),
    "showcase": ("产品演示", "放一段演示、一张截图，或者三步流程。"),
    "pricing": ("定价", "写下每个方案的名字、价格和包含的内容。"),
    "faq": ("常见问题", "一行一个问题：先写问题，问号后面写回答。"),
}
SLOTS = {
    "features": ["第一个功能", "第二个功能", "第三个功能"],
    "metrics": ["第一个数字", "第二个数字", "第三个数字"],
    "pricing": ["第一个方案", "第二个方案", "第三个方案"],
    "faq": ["第一个问题", "第二个问题", "第三个问题"],
}
_ART = ("ridge", "orbit", "sun", "blocks", "arc", "wave", "pixel")


PRICE_HEADS = ("定价", "价格", "套餐", "收费")


def _short_pricing_sections(pool: cx.Pool) -> list[dict]:
    """导入素材里标题写着「定价」且两段话以内的分块（只找不取）。更长的留给它自己出一页，不截断。"""
    secs = pool.sections_for(*PRICE_HEADS)
    return secs if secs and all(len(cx.paragraphs_of(s.get("content"))) <= 2 for s in secs) else []


def bundle(pool: cx.Pool, role: str) -> dict:
    if role == "hero":
        c = {"kicker": pool.brand, "title": pool.cover,
             "lead": pool.copy("subheadline", "hero_sub", "summary")}
        if pool.numbers:
            c["extra"] = {"visual": _window(pool, pool.numbers[:3], pool.chips[:4])}
        return c
    if role == "features":
        return {"title": pool.copy("features_title") or "功能亮点", "lead": pool.copy("features_sub"),
                "items": [(chip, "") for chip in pool.chips[:6]]}
    if role == "metrics":
        return {"title": pool.copy("metrics_title") or "几个数字", "lead": pool.copy("metrics_sub"),
                "numbers": pool.numbers[:4]}
    if role == "showcase":
        text = pool.copy("demo", "how_it_works", "walkthrough")
        return {"title": pool.copy("demo_title") or "看它怎么工作", "lead": pool.copy("demo_sub"),
                "paras": cx.paragraphs_of(text), "items": [(chip, "") for chip in pool.chips[:6]],
                "numbers": pool.numbers[:3]}
    if role == "pricing":
        return {"title": pool.copy("pricing_title") or "定价方案", "lead": pool.copy("pricing_sub"),
                "plans": pool.plans(), "numbers": pool.prices[:4],
                "items": [_sentences(line) for line in pool.lines("pricing", "price")] + _section_items(pool)}
    if role == "faq":
        return {"title": pool.copy("faq_title") or "常见问题", "lead": pool.copy("faq_sub"),
                "items": pool.faq() or [(line, "") for line in pool.lines("faq")], "qa": True}
    # cta
    return {"title": pool.copy("cta_title", "cta_heading") or pool.tagline,
            "lead": pool.copy("cta_sub", "cta_subheadline", "cta_text") or pool.copy("cta")}


def _section_items(pool: cx.Pool) -> list[tuple[str, str]]:
    """导入素材里标题写着「定价」的分块：一块一条。两段话以内才放到这一页，更长的那块自己出一页。"""
    sections = pool.take(_short_pricing_sections(pool))
    return [(_sentences(s.get("heading"))[0], " ".join(cx.paragraphs_of(s.get("content"))[:2]))
            for s in sections]


def has_content(role: str, pool: cx.Pool) -> bool:
    if role == "features":
        return bool(pool.chips)
    if role == "metrics":
        return len(pool.numbers) >= 2
    if role == "showcase":
        return bool(pool.copy("demo", "how_it_works", "walkthrough"))
    if role == "pricing":
        return bool(pool.plans() or pool.prices or pool.copy("pricing", "price") or _short_pricing_sections(pool))
    if role == "faq":
        return bool(pool.faq() or pool.copy("faq"))
    return False


def b_works(pool: cx.Pool, B: dict, shape: dict) -> dict:
    """作品格：每张卡上面是一幅按主题色生成的抽象图形（纯装饰），下面是用户的要点。"""
    if B["prompt"]:
        items = [(t, hint) for t, hint in zip(_slots(B, 3, "个"), [B["lead"]] * 3)]
    else:
        items = [(t, x) for t, x in B["items"] if t][:6]
    body = "".join(kit.work(_ART[i % len(_ART)], i + 3, t, x) for i, (t, x) in enumerate(items))
    return {"title": _e(B["title"]), "lead": B["lead"], "body": body}


BUILDERS: dict[str, Builder] = {**GENERIC, "works": b_works}
# 只有一个标价（如「售价 199 元」）且没有方案明细时，用大号数字卡比「01 199元」单行清单撑得住版面
NEEDS = {"works": lambda B: 3 <= len(B["items"]) <= 6, "stats": lambda B: bool(B["numbers"]) and not B["items"]}


def render(brief: dict, style: dict | None, assets: dict, report: dict | None = None) -> str:
    return pages.render(SPEC, brief, style, assets, report)

SPEC = Spec(
    intent="landing", vocabulary=VOCAB, aliases=ALIASES, structural=STRUCTURAL,
    defaults={role: layout for role, (layout, _) in ROLES.items()}, accepts=ACCEPTS,
    labels={role: label for role, (_, label) in ROLES.items()}, bundle=bundle, has_content=has_content,
    prompts=PROMPTS, builders=BUILDERS, needs=NEEDS, slots=SLOTS, mode="scroll", first="hero", last="cta",
)
