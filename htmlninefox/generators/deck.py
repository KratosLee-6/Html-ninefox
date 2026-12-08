"""deck.py · 发布会：用画廊设计系统渲染

旧版除了封面，后面五页的正文是写死的——而且是 Html九尾狐 自己的广告（「今天的问题：每一次
创作都从零开始」「$ htmlninefox expert …」「MIT 开源」）。任何人用一句话需求生成发布会，
拿到的都是一张自己标题的封面加五页工具广告。这一版换成两件事：

  1. 版式来自画廊。选了画廊模板，就用所选页面的版式、深色与背景装饰（版式配方，见
     scripts/build_gallery.py 导出的 recipes.json）；没选就用默认版式。配色与字体一直跟着
     预设走，这一点没变。
  2. 文字只来自用户（generators/_content.py）：标题、要点短句、数字、导入的素材。没给
     内容的页在自动模式下不出；用户显式选了的页出「【待补充】」提示版。

页面计划、版式装配和另外五类产物共用一套引擎（_pages.py），这里只声明发布会的角色和
每个角色从用户内容里取什么。

导入素材（Word / PPT / PDF 的分块）一块一页：选了正文类的页就装进那一页，没选就接在结尾页之前。
"""
from __future__ import annotations

from . import _content as cx, _pages as pages
from ._pages import GENERIC, Spec, _sentences, _titled, dated_of, primitive_aliases

VOCAB = ["cover", "problem", "solution", "demo", "metrics", "roadmap", "ending"]
STRUCTURAL = {"cover", "ending"}
# 区块 → (默认版式, 页眉标签)。标签用角色通名——配方里带的是模板自己场景的名字
#（「被推翻的判断」「上季度」），不能印在用户的页眉上。
ROLES = {
    "cover": ("cover", "封面"), "problem": ("statement", "问题"), "solution": ("tiles", "方案"),
    "demo": ("stack", "演示"), "metrics": ("stats", "数据"), "roadmap": ("list", "路线"),
    "ending": ("close", "结尾"),
}
ACCEPTS = {
    "cover": ("cover",), "problem": ("statement", "stack"),
    "solution": ("tiles", "steps", "split", "list"), "demo": ("stack", "showcase"),
    "metrics": ("stats", "list"), "roadmap": ("list", "timeline"), "ending": ("close",),
}
PROMPTS = {
    "problem": ("要解决的问题", "写下你的产品替谁、解决了什么问题。点一下这段文字就能改。"),
    "solution": ("卖点", "每个卖点一张卡：一句标题，一句说明。"),
    "demo": ("产品演示", "放一段演示、一张截图，或者三步流程。"),
    "metrics": ("几个数字", "写下最能说明产品的两三个数字，带上单位。"),
    "roadmap": ("接下来的安排", "三个里程碑，各配一个时间。"),
}
SLOTS = {
    "solution": ["第一个卖点", "第二个卖点", "第三个卖点"],
    "metrics": ["第一个数字", "第二个数字", "第三个数字"],
    "roadmap": ["第一个里程碑", "第二个里程碑", "第三个里程碑"],
}


def _roadmap_lines(pool: cx.Pool) -> list[str]:
    return pool.lines("roadmap", "milestones", "plan", limit=6)


def bundle(pool: cx.Pool, role: str) -> dict:
    if role == "cover":
        return {"title": pool.cover, "lead": pool.copy("subheadline", "hero_sub", "summary")}
    if role == "problem":
        title, lead, paras = _titled(pool.copy("problem", "pain", "challenge"),
                                     pool.copy("problem_title") or "要解决的问题")
        return {"title": title, "lead": lead, "paras": paras}
    if role == "solution":
        # 需求里或这一页上写了卖点的：一行一张卡；没写就拿要点短句
        lines = pool.lines("solution", "solution_points")
        return {"title": pool.copy("solution_title") or "卖点", "lead": pool.copy("solution_sub"),
                "items": [_sentences(line) for line in lines] or [(chip, "") for chip in pool.chips[:6]],
                "numbers": pool.numbers[:3]}
    if role == "demo":
        text = pool.copy("demo", "how_it_works", "walkthrough")
        return {"title": "看它怎么工作", "lead": pool.copy("demo_sub"),
                "paras": cx.paragraphs_of(text), "items": [(chip, "") for chip in pool.chips[:6]],
                "numbers": pool.numbers[:3]}
    if role == "metrics":
        return {"title": "几个数字", "lead": pool.copy("metrics", "metrics_sub"), "numbers": pool.numbers[:4]}
    if role == "roadmap":
        return {"title": "接下来的安排", "lead": pool.copy("roadmap_sub"), "dated": dated_of(_roadmap_lines(pool))}
    # ending
    return {"title": pool.copy("ending_title") or "谢谢",
            "lead": pool.copy("cta_sub", "summary", "ending_sub") or pool.tagline}


def has_content(role: str, pool: cx.Pool) -> bool:
    if role == "problem":
        return bool(pool.copy("problem", "pain", "challenge"))
    if role == "solution":
        return bool(pool.chips or pool.lines("solution", "solution_points"))
    if role == "demo":
        # 假窗里摆的仍是用户给的数字——那是数据页的内容，不算演示。演示页要有演示文案。
        return bool(pool.copy("demo", "how_it_works", "walkthrough"))
    if role == "metrics":
        return len(pool.numbers) >= 2
    if role == "roadmap":
        return bool(_roadmap_lines(pool))
    return False



def render(brief: dict, style: dict | None, assets: dict, report: dict | None = None) -> str:
    return pages.render(SPEC, brief, style, assets, report)

# 基础内容区块：主视觉 / 封面 → 封面页，特性网格 → 卖点，KPI → 数字页，路线图 → 里程碑，CTA → 结尾；
# 定价、FAQ、图表、表格、口号、分层走通用角色
SPEC = Spec(
    intent="deck", vocabulary=VOCAB,
    aliases={**{role: role for role in VOCAB},
             **primitive_aliases(hero="cover", cover="cover", cta="ending", feats="solution", kpi="metrics",
                                 road="roadmap")},
    structural=STRUCTURAL,
    defaults={role: layout for role, (layout, _) in ROLES.items()}, accepts=ACCEPTS,
    labels={role: label for role, (_, label) in ROLES.items()}, bundle=bundle, has_content=has_content,
    prompts=PROMPTS, builders=GENERIC, slots=SLOTS, first="cover", last="ending",
)
