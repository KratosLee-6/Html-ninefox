"""产物里的话只来自用户（generators/_content.py）的回归门禁。

量到的问题：六个渲染器各自内置一套虚构文案，一句话需求生成出来的成品里原样出现——给保温杯
做的官网顶着「数据安全如何保障？」，看板上写着「深圳·极狐科技 专业版 ¥2,970」，发布会后面
五页是 Html九尾狐 自己的广告。看上去像做完了，实际每一句都是别人的。

这里盯五件事：

  1. 编造的东西都有特征——是数字、价钱、别人家的名字。所以盯特征而不是盯具体句子：
     成品里每个数字、每串拉丁字，都必须在用户给的内容里找得到；
  2. 自动模式不出「【待补充】」，显式选了却没内容的页才出；
  3. 所选画廊页面的版式、深色、顺序进得了产物；配方里不带任何文字；
  4. 版面骨架（页眉页脚页码）不是文本节点——PPT、Word、点选即改只看得到正文；
  5. 选了几页就是几页：模板里的每一页、工作台的每个基础区块都进得了产物；同一个角色选了
     两页，后一页用它自己的内容；导入的素材装进所选的页。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from htmlninefox import docx_export, pipeline, pptx_export, rules, template_gallery
from htmlninefox.generators import _SPECS, _content as cx, _pages, render

ROOT = Path(__file__).resolve().parents[1]
RECIPES = ROOT / "htmlninefox" / "templates" / "gallery" / "recipes.json"
INTENTS = ["landing", "dashboard", "deck", "poster", "archdoc", "doc"]
PRIMITIVES = list(_pages.PRIMITIVES)

ONE_LINE = {
    "landing": "做一个智能水杯的产品官网",
    "dashboard": "做一个销售数据看板",
    "deck": "做一个智能水杯的产品官网发布会",
    "poster": "做一张读书会海报，主题是「慢读一夜」",
    "archdoc": "做一份订单系统的架构文档，主题是「统一订单中台」",
    "doc": "做一份项目方案文档，主题是「门店数字化改造」",
}
RICH = {
    "landing": "做一个「暖行」智能保温杯的产品官网，316 不锈钢内胆，12 小时保温，售价 199 元，30 天待机",
    "dashboard": "做一个销售数据看板，月活 1.2 万，转化率 4.6%，客单价 199 元，复购率 30%",
    "deck": "做一个发布会 PPT，主题是「暖行」智能保温杯，316 不锈钢内胆，12 小时保温，售价 199 元，30 天待机",
    "poster": "做一张读书会海报，主题是「慢读一夜」，3 月 12 日 19:00 开始，地点杭州良渚文化艺术中心，限额 80 人",
    "archdoc": "做一份订单系统的架构文档，主题是「统一订单中台」，日均 100 万单，峰值 5000 单每秒",
    "doc": "做一份项目方案文档，主题是「门店数字化改造」，分 3 个阶段，周期 12 周，覆盖 200 家门店",
}
# 旧版写死的文案里最有辨识度的几句——留在这儿当哨兵：它们回来一次，这里红一次。
# 角色的通名（「组件清单」「决策记录」这类提示版标题）不在此列，那是版面在说这一页该补什么。
FILLER = [
    "数据安全如何保障？", "可以随时取消订阅吗？", "是否提供 API？", "免费版", "专业版", "企业版",
    "为真实工作流而生", "三步接入，即刻提效", "简单透明的定价", "免费注册，无需信用卡",
    "总用户数", "24,813", "最近订单", "本周访问趋势", "流量构成", "极狐科技", "支付网关延迟",
    "今天的问题", "数字说话", "谢谢观看", "路线图", "ANNOUNCING", "立即扫码报名", "席位有限",
    "Skill 联盟三位作者", "系统分层", "生成流水线", "关键决策", "入口层", "编排层",
    "背景与目标", "方案与路径", "风险与对策", "里程碑计划", "结论与下一步", "编制：",
    "Your Product", "产品界面预览区", "Powered by", "Html九尾狐", "MIT",
]
# 旧版工作台（fox-core.js 的 BLOCK_TEXT）垫在区块节点上的示例文案：拼进需求后就成了「用户说的」
SAMPLE_LINES = [
    "价格：免费版 ¥0 / 专业版 ¥99每月 / 企业版 联系我们", "指标：总用户 24813 · 月活跃 8392 · 转化 4.6% · 今日收入 ¥18204",
    "封面标题：重新定义团队的创作方式", "路线图：Q3 开源 · Q4 联盟 · Q1 模板市场",
    "FAQ：数据安全？可随时取消？有 API 吗？", "分层：入口层 / 编排层 / 联盟层 / 沉淀层 / 模型层",
]
GALLERY = {
    "deck": ("guizang-editorial-ink", "guizang-magazine"),
    "landing": ("pixel-garden-product", "fox-pixel-garden"),
    "dashboard": ("fox-linear-dashboard", "linear-light"),
    "poster": ("fox-vibrant-poster", "vibrant-poster"),
    "doc": ("fox-doc-clean-brief", "doc-clean"),
    "archdoc": ("fox-vercel-archdoc", "vercel-dark"),
}
SECTIONS = [
    {"id": "page-section-1", "kind": "sections", "heading": "为什么选我们",
     "content": "PAGE_PROSE_ALPHA 独有的产品说明文字，必须出现在成品里。"},
    {"id": "page-section-2", "kind": "sections", "heading": "怎么开始",
     "content": "PAGE_PROSE_BETA 独有的上手步骤说明，同样必须出现在成品里。"},
]


def make(prompt: str, assets: dict | None = None, preset: str | None = None):
    from htmlninefox.generators import _tokens
    style = dict(_tokens.get_preset(preset)) if preset else None
    report: dict = {}
    html = render(rules.classify_intent(prompt)[0], rules.extract_brief(prompt), style, assets or {}, report)
    return html, report


def auto() -> dict:
    return {"composition": {"blocks": [], "selection_mode": "automatic"}}


def body_of(html: str) -> str:
    match = re.search(r"<body[^>]*>(.*)</body>", html, re.S)
    assert match, f"no <body> in output:\n{html[:400]}"
    return match.group(1)


def pages_of(html: str) -> list[tuple[str, str]]:
    """产物里的 (页 id, 版式)，按先后。"""
    return re.findall(r'<section class="[^"]*" data-page="([^"]+)" data-layout="([^"]+)"', html)


def page_of(html: str, page_id: str) -> str:
    match = re.search(r'<section class="[^"]*" data-page="%s"[^>]*>(.*?)</section>' % re.escape(page_id),
                      html, re.S)
    assert match, f"产物里没有 {page_id} 页"
    return match.group(1)


def without_nav(html: str) -> str:
    """去掉侧栏目录、看板菜单：那里列的是各页标题，不算正文重复。"""
    body = re.sub(r'<aside class="doc-side">.*?</aside>', "", body_of(html), flags=re.S)
    return re.sub(r'<aside class="dash-side">.*?</aside>', "", body, flags=re.S)


def content_text(html: str) -> list[str]:
    """正文里的文字行：去掉版面装饰（编号、假窗侧栏）和空行。"""
    rows = []
    for page in pptx_export.kit_outline(html):
        for entry in page["entries"]:
            if entry[0] != "text":
                continue
            node = entry[2]
            if getattr(node, "classes", frozenset()) & __import__("htmlninefox.gallery_kit", fromlist=["x"]).PPTX_DECO:
                continue
            if entry[1].strip():
                rows.append(entry[1])
    return rows


def assert_provenance(intent: str, html: str, given: str) -> None:
    """成品里的每个数字、每串拉丁字，都要在 given 里找得到。"""
    for row in content_text(html):
        for number in re.findall(r"\d+(?:\.\d+)?", row):
            assert number in given, f"{intent} 成品里出现了用户没给的数字 {number!r}：{row!r}"
        for word in re.findall(r"[A-Za-z][A-Za-z]+", row):
            assert word.lower() in given.lower(), f"{intent} 成品里出现了用户没给的拉丁词 {word!r}：{row!r}"


# ---------------------------------------------------------------- 1. 不编事实
@pytest.mark.parametrize("intent", INTENTS)
@pytest.mark.parametrize("prompt_kind", ["one", "rich"])
def test_no_digit_or_latin_word_that_the_user_did_not_give(intent: str, prompt_kind: str) -> None:
    prompt = (ONE_LINE if prompt_kind == "one" else RICH)[intent]
    html, _ = make(prompt, auto())
    assert_provenance(intent, html, prompt)


@pytest.mark.parametrize("intent", INTENTS)
def test_brief_fields_the_user_or_the_review_desk_wrote_reach_the_page(intent: str) -> None:
    """审核台或模型写进 brief 的结构化内容（方案、问答、表格）是合法来源，要上得了页面。"""
    prompt = RICH[intent]
    brief = rules.extract_brief(prompt)
    content = brief["brief"]["content"]
    content.update({
        "problem": "冬天路上的水总是凉得太快。",
        "demo": "双层真空内胆，拧开就能喝到热水。",
        "roadmap": "一月 上市\n三月 进驻 200 家门店",
        "faq": "保温多久？12 小时。怎么清洗？口径大，手能伸进去。",
        "summary": "这份方案说明暖行智能保温杯的卖点与节奏。",
        "conclusion": "下一步确认首批备货。",
        "plans": [{"name": "标准版", "price": "199", "unit": "元", "items": ["12 小时保温"]},
                  {"name": "礼盒版", "price": "259", "unit": "元", "items": ["定制刻字"], "hot": True}],
        "table": {"headers": ["渠道", "首月"], "rows": [["线上", "3000 只"], ["线下", "1200 只"]]},
        "layers": [{"name": "接入层", "note": "统一网关"}, {"name": "服务层", "note": "订单中心"}],
        "flow": ["下单", "支付", "履约"],
        "decisions": [{"title": "先做线上", "text": "线下渠道第二批再铺。"}],
        "activity": "九月 品牌定名暖行",
        "columns": [{"title": "待办", "cards": [{"text": "首批备货 3000 只", "tags": ["供应链"], "who": ["暖行"]}]}],
    })
    html = render(intent, brief, None, auto())
    body = body_of(html)
    expected = {
        "deck": ["冬天路上的水总是凉得太快。", "双层真空内胆"],  # 要解决的问题 / 演示文案
        "landing": ["标准版", "礼盒版", "保温多久？", "定制刻字"],
        "dashboard": ["渠道", "线上", "首批备货 3000 只", "供应链", "九月 品牌定名暖行"],
        "doc": ["这份方案说明暖行智能保温杯的卖点与节奏。", "下一步确认首批备货。", "保温多久？", "线上"],
        "archdoc": ["接入层", "订单中心", "先做线上", "下单"],
        "poster": [],
    }[intent]
    for text in expected:
        assert text in body, f"{intent} 丢了 brief 里写明的内容 {text!r}"


@pytest.mark.parametrize("intent", INTENTS)
def test_old_filler_copy_never_comes_back(intent: str) -> None:
    """哨兵：旧版写死的文案一个都不许回来——自动模式、显式选页、导入素材三条路都查。"""
    spec = _SPECS[intent]
    outputs = [
        make(ONE_LINE[intent], auto())[0],
        make(ONE_LINE[intent], {"composition": {"blocks": list(spec.vocabulary)}})[0],
        make(ONE_LINE[intent], {"blocks": SECTIONS})[0],
    ]
    for html in outputs:
        text = " ".join(content_text(html))
        for marker in FILLER:
            assert marker not in text, f"{intent} 的成品里回来了旧版写死的文案 {marker!r}"
        assert "Your Product" not in html and "Html九尾狐" not in body_of(html)


def test_rules_engine_leaves_brand_empty_instead_of_a_placeholder() -> None:
    brief = rules.extract_brief("做一个智能水杯的产品官网")
    assert brief["brief"]["content"]["brand"] == ""
    assert "content.brand" in brief["missing_fields"]
    assert cx.Pool(brief, {}).name == "智能水杯"


@pytest.mark.parametrize("prompt,brand,cover", [
    ("做一场「暖行」发布会 PPT", "暖行", "暖行"),                   # 动词 + 量词：以前剩一个「场」
    ("为「暖行」设计一张海报", "暖行", "暖行"),                     # 「为 X 设计…」：主题在「为」后面
    ("写给设计师的设计规范文档", "", "设计师的设计规范"),           # 「设计师」是名词，不能当动词劈开
    ("做一个「暖行」保温杯官网，12 小时保温", "暖行", "暖行保温杯"),  # 剥掉引号，汉字之间不留空格
    ("做一个「面向区域制造企业的品牌与获客一体化数字化底座建设方案」官网", "",
     "面向区域制造企业的品牌与获客一体化数字化底座建设方案"),       # 引号里是一整个标题，不是品牌
    ("做自己的品牌官网", "", ""),                                  # 「品牌官网」不是在报品牌
])
def test_the_title_comes_out_of_the_prompt_clean(prompt: str, brand: str, cover: str) -> None:
    """封面标题是从需求原句里剥出来的：动作词、量词、类型词、引号都要剥干净，
    品牌只认真的是品牌（以前出过「场「暖行」」、「师的设计规范」、品牌叫「官网」）。"""
    content = rules.extract_brief(prompt)["brief"]["content"]
    assert content["brand"] == brand
    if cover:
        assert cx.Pool({"content": content}, {}).cover == cover


def test_the_brand_clause_is_not_a_feature_card() -> None:
    """「品牌「狐构」」是在报品牌，不是一条卖点。以前它占着第一张功能卡，还挤掉一条真卖点。"""
    html, _ = make("做一个 SaaS 落地页，品牌「狐构」，主推 AI 创作工具，支持团队协作，导出 HTML 和 PDF")
    assert "品牌" not in body_of(html)
    assert "支持团队协作" in body_of(html) and "导出 HTML 和 PDF" in body_of(html)


def test_numbers_need_a_unit_and_keep_their_label() -> None:
    chips = ["316 不锈钢内胆", "12 小时保温", "月活 1.2 万", "售价 199 元", "2026 年规划", "续航 30 天"]
    assert cx.numbers_of(chips) == [("12", "小时", "保温"), ("1.2", "万", "月活"), ("199", "元", "售价"), ("30", "天", "续航")]
    assert ("3", "年", "质保") in cx.numbers_of(["整机 3 年质保"]), "带说明的年数是指标，不是年份"


def test_date_and_place_are_facts_not_metrics() -> None:
    pool = cx.Pool({"brief": {"content": {"headline": "慢读一夜", "must_have": [
        "3 月 12 日 19:00 开始", "地点杭州良渚文化艺术中心", "限额 80 人"]}}}, {})
    assert pool.facts == [("时间", "3 月 12 日 19:00 开始"), ("地点", "杭州良渚文化艺术中心"), ("限额", "80人")]
    assert [n[:2] for n in pool.numbers] == [("80", "人")]


@pytest.mark.parametrize("prompt,intent", [
    ("做一个智能水杯的产品官网发布会", "deck"),      # 句尾才是中心词
    ("发布会的官网", "landing"),
    ("做一份订单系统的架构文档", "archdoc"),          # 复合词不能拆开各算一次
    ("做一份项目实施方案", "doc"),
])
def test_intent_ties_go_to_the_head_noun(prompt: str, intent: str) -> None:
    assert rules.classify_intent(prompt)[0] == intent


def test_the_workbench_sample_copy_never_reaches_a_brief() -> None:
    """旧版工作台给每个基础区块垫一句虚构 SaaS 文案，生成时拼在需求后面——给保温杯官网拖一张
    「定价」页，需求里就多出「专业版 ¥99每月」。前端不再垫；后端把老画布发过来的整行剔掉。"""
    prompt = "做一个智能保温杯的产品官网\n" + "\n".join(SAMPLE_LINES)
    cleaned = rules.strip_sample_copy(prompt)
    assert cleaned == "做一个智能保温杯的产品官网", cleaned
    brief = rules.extract_brief(prompt)
    must_have = " ".join(brief["brief"]["content"]["must_have"])
    for sample in SAMPLE_LINES:
        assert sample not in must_have and sample not in brief["brief"]["content"]["core_message"]
    # 用户自己写的同类句子不受影响：只认整行完全相同的一句
    assert rules.strip_sample_copy("价格：专业版 99 元\n封面标题：重新定义团队的保温杯") == "价格：专业版 99 元\n封面标题：重新定义团队的保温杯"

    static = ROOT / "htmlninefox" / "server" / "static"
    core = (static / "fox-core.js").read_text(encoding="utf-8")
    assert "BLOCK_TEXT[" not in core.replace("LEGACY_BLOCK_TEXT[", ""), "前端还在按区块 id 给节点垫文字"
    uses = [line.strip() for line in core.splitlines() if "LEGACY_BLOCK_TEXT[" in line]
    assert len(uses) == 1 and uses[0].endswith("n.data.text = '';"), (
        f"旧示例文案表只能用来清掉存过盘的旧文字：{uses}")
    generation = (static / "lifecycle-generation.js").read_text(encoding="utf-8")
    assert "content: { pages: pageTexts }" in generation, "区块节点上写的字要按页 id 传给后端，不能拼进需求"


# ---------------------------------------------------------------- 2. 没内容不出，选了才提示
@pytest.mark.parametrize("intent", INTENTS)
def test_automatic_mode_never_shows_a_placeholder(intent: str) -> None:
    html, report = make(RICH[intent], auto())
    assert "【待补充】" not in body_of(html), f"{intent} 自动模式不该出现提示版"
    assert report["prompted"] == [], "页面报告要说清楚哪些页是提示版"
    if intent != "poster":      # 海报的内容够两页时，确实没有页需要略过
        assert report["skipped"], "页面报告要说清楚哪些页因为没有内容没出"
    assert re.findall(r'data-page="([^"]+)"', html) == report["rendered"]


@pytest.mark.parametrize("intent", INTENTS)
def test_explicit_pages_without_content_are_marked_not_dropped(intent: str) -> None:
    spec = _SPECS[intent]
    html, report = make(ONE_LINE[intent], {"composition": {"blocks": list(spec.vocabulary)}})
    assert report["prompted"], f"{intent} 显式选了页面却没有标出待补充"
    assert "【待补充】" in body_of(html)
    # 选了就只出所选的：除封面 / 结尾这类必出页外，没有多出来的页
    chosen = set(spec.vocabulary) | set(spec.structural)
    assert set(report["rendered"]) <= chosen, f"{intent} 出了没选的页：{set(report['rendered']) - chosen}"
    assert report["skipped"] == []
    # 所选的每一页都在产物里
    assert set(spec.vocabulary) <= set(report["rendered"]), f"{intent} 选了的页没出：{set(spec.vocabulary) - set(report['rendered'])}"


def test_unknown_block_ids_fall_back_to_automatic_and_are_reported() -> None:
    """老项目、别的类型的页：id 一个都不认识时当没选处理，不能整份变成提示版；但要说出来。"""
    html, report = make(RICH["deck"], {"composition": {"blocks": ["nope", "else"]}})
    assert "【待补充】" not in body_of(html) and report["prompted"] == []
    assert report["unknown"] == ["nope", "else"], "选了却没人接的 id 要报出来，不能悄悄忽略"
    mixed, report2 = make(RICH["deck"], {"composition": {"blocks": ["cover", "nope", "metrics"]}})
    assert [pid for pid, _ in pages_of(mixed)] == ["cover", "metrics", "ending"] and report2["unknown"] == ["nope"]


def test_structure_only_page_is_not_blank(intent: str = "dashboard") -> None:
    html, _ = make(ONE_LINE[intent], {"blocks": [{"id": "s", "kind": "sections", "heading": "标题", "content": ""}]})
    assert re.findall(r'data-layout="([^"]+)"', html) == ["dash"]
    assert "—" in body_of(html), "一个数字都没给时指标卡给占位，不出一屏空白"


# ---------------------------------------------------------------- 3. 所选即所得
@pytest.mark.parametrize("intent", INTENTS)
def test_every_recipe_page_reaches_the_artifact_in_order(intent: str) -> None:
    gallery, preset = GALLERY[intent]
    recipe = template_gallery.gallery_recipe(gallery)
    html, report = make(RICH[intent], {"composition": {"gallery_id": gallery, "blocks": [], "selection_mode": "custom"}}, preset)
    ids = pages_of(html)
    assert [page_id for page_id, _ in ids] == expected_recipe_pages(intent, recipe), (
        f"{intent} 选了整张模板，产物却不是模板的那几页")
    for classes, page_id, _ in re.findall(r'<section class="([^"]*)" data-page="([^"]+)" data-layout="([^"]+)"', html):
        assert ("deep" in classes) == bool(recipe["pages"].get(page_id, {}).get("deep")), f"{page_id} 的深色没带过来"
    assert report["recipe"] == gallery and report["unknown"] == []


@pytest.mark.parametrize("intent", INTENTS)
def test_recipe_layout_is_used_when_the_content_fits(intent: str) -> None:
    """所选版式装得下就用所选版式；装不下（选了数字页却没有数字）才退到同角色认的版式。"""
    gallery, preset = GALLERY[intent]
    recipe = template_gallery.gallery_recipe(gallery)
    html, _ = make(RICH[intent], {"composition": {"gallery_id": gallery, "blocks": []}}, preset)
    used = dict(re.findall(r'data-page="([^"]+)" data-layout="([^"]+)"', html))
    spec = _SPECS[intent]
    # 内容装得下的页，用的就是所选版式：封面、要点页、数字页这些需求里给了内容的
    pool = cx.Pool(rules.extract_brief(RICH[intent]), {"composition": {"gallery_id": gallery, "blocks": []}})
    for page_id, rp in recipe["pages"].items():
        role = spec.aliases[page_id]
        if role not in spec.structural or rp["layout"] not in spec.accepts_of(role):
            continue
        bundle = {**_pages.EMPTY, **spec.bundle(pool, role)}
        if _pages._fits(spec, rp["layout"], bundle):
            assert used[page_id] == rp["layout"], f"{page_id} 内容装得下，却没用所选版式"
    assert any(used[pid] == rp["layout"] for pid, rp in recipe["pages"].items()), (
        f"{intent} 所选模板的版式一个都没进产物：{used}")


def test_single_gallery_pages_carry_their_layout() -> None:
    """从「可抽取的真实页面」里拖一页进来：那一页的版式就是产物里那一页。"""
    html, report = make(RICH["deck"], {"composition": {
        "gallery_id": "guizang-swiss-signal", "blocks": ["metrics", "cover"]}}, "fox-swiss-signal")
    pages = pages_of(html)
    assert pages[0] == ("cover", "cover"), "封面永远第一页"
    assert ("metrics", "stats") in pages and pages[-1][0] == "ending"
    assert "【待补充】" not in body_of(html)


def expected_recipe_pages(intent: str, recipe: dict) -> list[str]:
    """模板的页面顺序原样进产物：选了几页就是几页；封面 / 结尾必出。"""
    spec = _SPECS[intent]
    out = list(recipe["pages"])
    if spec.first and spec.first not in out:
        out.insert(0, spec.first)
    if spec.last and spec.last not in out:
        out.append(spec.last)
    return out


def test_recipes_carry_layout_but_never_text() -> None:
    data = json.loads(RECIPES.read_text(encoding="utf-8"))
    assert len(data["items"]) == 19
    for gallery, recipe in data["items"].items():
        for page_id, page in recipe["pages"].items():
            assert set(page) <= {"layout", "label", "deep", "shape", "bg", "block_id"}, (gallery, page_id)
            leftover = re.sub(r"<[^>]+>", "", page.get("bg") or "")
            assert not leftover.strip() or re.fullmatch(r"\d{2}", leftover.strip()), (
                f"{gallery}/{page_id} 的背景装饰里带着文字：{leftover!r}")
            assert not re.search(r"[\u4e00-\u9fff]", json.dumps(page.get("shape") or {}, ensure_ascii=False))


def test_every_gallery_page_id_is_known_to_its_intent() -> None:
    """画廊页面 id 是契约：拖拽链路靠它。每张模板的每一页，都要有对应的产物角色接得住。"""
    for item in template_gallery.list_gallery():
        spec = _SPECS[item["intent"]]
        for page in item["pages"]:
            assert page["id"] in spec.aliases, f"{item['name']} 的 {page['id']} 页没有对应的产物角色"
            assert page["block_id"] in spec.aliases, f"{item['name']} 的 {page['block_id']} 拖进工作台后没人接"


# ---------------------------------------------------------------- 5. 选了几页就是几页
def test_two_pages_of_one_role_in_a_template_both_reach_the_artifact() -> None:
    """三页的文档模板里有两页正文（使用步骤、规格参数）。以前按角色去重，后一页被悄悄丢掉。"""
    gallery, preset = GALLERY["doc"]
    html, report = make(RICH["doc"], {"composition": {"gallery_id": gallery, "blocks": [], "selection_mode": "custom"}}, preset)
    assert [pid for pid, _ in pages_of(html)] == ["cover", "howto", "reference"]
    # 两页正文都没内容：都是提示版——一页不少，标出来才知道该补什么
    assert report["prompted"] == ["howto", "reference"]
    howto, reference = page_of(html, "howto"), page_of(html, "reference")
    assert "同一类内容" in reference and "同一类内容" not in howto, "后一页要点明它和前面那页重复了"


def test_the_second_page_of_one_role_takes_its_own_text() -> None:
    """工作台区块节点上写的那一段，只上它自己那一页。"""
    brief = rules.extract_brief(RICH["doc"])
    typed = {
        "howto": "每天出门前装满热水，拧开就能喝。",
        "reference": "容量 500 毫升，316 不锈钢内胆，整机 3 年质保。",
    }
    brief["brief"]["content"]["pages"] = typed
    gallery, _preset = GALLERY["doc"]
    report: dict = {}
    html = render("doc", brief, None, {"composition": {"gallery_id": gallery, "blocks": [], "selection_mode": "custom"}}, report)
    assert report["prompted"] == [] and "【待补充】" not in body_of(html)
    howto, reference = page_of(html, "howto"), page_of(html, "reference")
    assert typed["howto"] in howto and typed["howto"] not in reference
    assert typed["reference"] in reference and typed["reference"] not in howto
    assert body_of(html).count(typed["reference"]) == 1
    assert_provenance("doc", html, RICH["doc"] + "".join(typed.values()))


def test_sections_fill_the_selected_pages_in_their_layout() -> None:
    """导入素材 + 选了模板：一块素材装进所选的一页，版式、深色、背景都是所选的那一页；
    多出来的接在后面沿用同一版式。以前只要有素材，所选模板就被整个忽略。"""
    gallery, preset = GALLERY["doc"]
    recipe = template_gallery.gallery_recipe(gallery)
    sections = [
        {"id": "s-1", "kind": "sections", "heading": "开箱", "content": "PAGE_PROSE_ALPHA 开箱说明。"},
        {"id": "s-2", "kind": "sections", "heading": "规格", "content": "PAGE_PROSE_BETA 规格说明。"},
        {"id": "s-3", "kind": "sections", "heading": "保养", "content": "PAGE_PROSE_GAMMA 保养说明。"},
    ]
    html, report = make(RICH["doc"], {"composition": {"gallery_id": gallery, "blocks": sections, "selection_mode": "custom"}}, preset)
    assert pages_of(html) == [("cover", "doc"), ("s-1", "doc"), ("s-2", "doc"), ("s-3", "doc")]
    assert report["prompted"] == [] and report["source"] == "sections"
    body = without_nav(html)
    for prose in ("PAGE_PROSE_ALPHA", "PAGE_PROSE_BETA", "PAGE_PROSE_GAMMA"):
        assert body.count(prose) == 1, f"{prose} 出现了 {body.count(prose)} 次"


def test_leftover_sections_follow_the_one_page_the_user_picked() -> None:
    """只选了一页正文版式，却有五块素材：第一块装进它，后面每一块沿用这一页的版式，一块不少。"""
    sections = [{"id": f"s-{i}", "kind": "sections", "heading": f"第{i}块", "content": f"PAGE_PROSE_{i} 这一块独有的说明。"}
                for i in range(1, 6)]
    checked = 0
    for item in template_gallery.list_gallery():
        intent = item["intent"]
        for page_id, rp in template_gallery.gallery_recipe(item["id"])["pages"].items():
            if rp["layout"] not in _pages.PROSE:
                continue
            block_id = rp.get("block_id", page_id)
            html, report = make(ONE_LINE[intent], {"composition": {"gallery_id": item["id"], "blocks": [block_id, *sections]}})
            pages = pages_of(html)
            if block_id in [pid for pid, _ in pages]:
                continue      # 这一页的角色需求里本来就有内容：页照出，素材接在结尾之前
            section_pages = [(pid, layout) for pid, layout in pages if pid.startswith("s-")]
            assert [pid for pid, _ in section_pages] == [s["id"] for s in sections], pages
            assert {layout for _, layout in section_pages} == {rp["layout"]}, pages
            assert report["prompted"] == []
            first, last = _SPECS[intent].first, _SPECS[intent].last
            assert pages[0][0] == (first or sections[0]["id"]) and pages[-1][0] == (last or sections[-1]["id"]), pages
            checked += 1
    assert checked, "画廊里没有一页正文版式能装素材"


def test_primitive_page_takes_sections_too() -> None:
    """没选画廊页、只拖了一个「演示」区块：素材装进这一页，后面沿用正文版心。"""
    html, report = make(RICH["deck"], {"composition": {"blocks": ["demo", *SECTIONS]}})
    assert [pid for pid, _ in pages_of(html)] == ["cover", "page-section-1", "page-section-2", "ending"]
    assert report["prompted"] == [] and "PAGE_PROSE_ALPHA" in body_of(html)


@pytest.mark.parametrize("intent", INTENTS)
def test_every_basic_block_reaches_every_intent(intent: str) -> None:
    """工作台「基础内容区块」的十二个 id：以前多数没人接，拖进工作区没反应。"""
    for block in PRIMITIVES:
        html, report = make(ONE_LINE[intent], {"composition": {"blocks": [block]}})
        ids = [pid for pid, _ in pages_of(html)]
        assert block in ids, f"{intent} 选了基础区块 {block}，产物里没有这一页：{ids}"
        assert report["unknown"] == [] and block not in report["skipped"]
        visible = re.sub(r"<[^>]+>", "", page_of(html, block)).strip()
        assert visible, f"{intent}.{block} 是一页空白"
        assert_provenance(f"{intent}.{block}", html, ONE_LINE[intent])


def test_hand_written_chart_data_is_drawn() -> None:
    """图表页上写的「周一 120」一行一项，画成柱状图；数据全是用户给的。"""
    brief = rules.extract_brief(RICH["deck"])
    brief["brief"]["content"]["pages"] = {"chart": "周一 120\n周二 180\n周三 90"}
    report: dict = {}
    html = render("deck", brief, None, {"composition": {"blocks": ["chart"]}}, report)
    page = page_of(html, "chart")
    assert 'class="chart"' in page and page.count('class="bcol"') == 3 and "周一" in page
    assert "【待补充】" not in page and report["prompted"] == []


def test_lines_typed_on_a_card_page_become_cards() -> None:
    """在「卖点」区块上写三行：就是三张卡，不是把三行挤成一个标题，也不再把需求要点印一遍。"""
    brief = rules.extract_brief(RICH["deck"])
    brief["brief"]["content"]["pages"] = {"solution": "防水溅\n一键开盖\n可拆洗"}
    html = render("deck", brief, None, {"composition": {"blocks": ["solution"]}}, {})
    page = page_of(html, "solution")
    for line in ("防水溅", "一键开盖", "可拆洗"):
        assert page.count(line) == 1, f"{line} 出现了 {page.count(line)} 次"
    assert "316 不锈钢内胆" not in page
    assert_provenance("deck.solution", html, RICH["deck"] + "防水溅一键开盖可拆洗")


def test_the_asset_plan_is_not_mistaken_for_a_selection() -> None:
    """资产专家会把这类产物的全部默认区块规划进内容包。请求没选任何页时那只是规划，不是选择——
    以前只要 composition 里没有 blocks 就回落到它，一句话需求被当成「选了全部页」，页页都是提示版。"""
    html, report = make(RICH["poster"], {"blocks": ["headline", "key_info", "details", "action_bar"], "composition": {}})
    assert report["prompted"] == [] and report["skipped"] == [], report
    assert [pid for pid, _ in pages_of(html)] == ["poster", "details"], "没选页就按内容出，不按资产规划出"


def test_a_second_poster_page_without_its_own_text_is_a_prompt_not_a_crash() -> None:
    """同一个角色选了两页（旧词汇表里 headline / key_info 都是海报页）：后一页是提示版。"""
    html, report = make(RICH["poster"], {"composition": {"blocks": ["headline", "key_info"]}})
    assert [pid for pid, _ in pages_of(html)] == ["headline", "key_info"] and report["prompted"] == ["key_info"]
    assert "【待补充】" in page_of(html, "key_info")


@pytest.mark.parametrize("intent", INTENTS)
def test_the_real_pipeline_treats_a_bare_requirement_as_automatic(intent: str, tmp_path: Path) -> None:
    """走正式管线（run_expert，命令行和测试的入口）：直接调渲染器的门禁看不到这条路。
    以前海报在这条路上直接崩，其余类型页页都是提示版。"""
    run = pipeline.run_expert(ONE_LINE[intent], output=str(tmp_path / intent), quiet_llm=True, intent_override=intent)
    state = json.loads((Path(run["work"]) / ".foxstate.json").read_text(encoding="utf-8"))
    report = state["page_report"]
    assert report["prompted"] == (["kpi"] if intent == "dashboard" else []), report
    assert report["skipped"] and report["unknown"] == [], report
    html = (Path(run["work"]) / "output.html").read_text(encoding="utf-8")
    assert_provenance(intent, html, ONE_LINE[intent])


# ---------------------------------------------------------------- 4. 骨架不是文本
@pytest.mark.parametrize("intent", INTENTS)
def test_chrome_is_not_a_text_node(intent: str) -> None:
    html, _ = make(RICH[intent], auto())
    nodes = [node["text"] for node in pptx_export.iter_text_nodes(html)]
    assert nodes, f"{intent} 没有可编辑的文本"
    assert not any(re.fullmatch(r"\d{2} · .+", text) for text in nodes), "页眉页码成了文本节点"
    assert not any(re.fullmatch(r"\d{2} / \d{2}", text) for text in nodes), "翻页计数成了文本节点"


def test_slides_outline_keeps_every_number_and_card() -> None:
    html, _ = make(RICH["deck"], auto())
    slides = {slide["title"]: slide for slide in pptx_export.parse_deck_slides(html)}
    assert "12小时 · 保温" in slides["几个数字"]["bullets"], "数字卡导出后不能只剩标题"
    assert slides["卖点"]["bullets"][:4] == ["316 不锈钢内胆", "12 小时保温", "售价 199 元", "30 天待机"]


def test_docx_mapping_reads_kit_cards(tmp_path: Path) -> None:
    project = tmp_path / "p"
    project.mkdir()
    html, _ = make(RICH["doc"], auto())
    (project / "output.html").write_text(html, encoding="utf-8")
    parsed = docx_export.parse_document_blocks(html)
    assert parsed["unmapped_chars"] == 0, "设计系统的卡片被记成了未映射文字"
    assert any(block["text"] == "分 3 个阶段" for block in parsed["blocks"] if block["kind"] == "paragraph")


# ---------------------------------------------------------------- 导入素材
@pytest.mark.parametrize("intent", INTENTS)
def test_page_prose_reaches_every_intent_exactly_once(intent: str) -> None:
    html, report = make(ONE_LINE[intent], {"blocks": SECTIONS})
    body = without_nav(html)
    assert body.count("PAGE_PROSE_ALPHA") == 1 and body.count("PAGE_PROSE_BETA") == 1
    assert report["source"] == "sections"


@pytest.mark.parametrize("intent", INTENTS)
def test_imported_sections_keep_the_cover_and_the_ending(intent: str) -> None:
    """自动模式 + 导入素材：封面还在、素材一块一页、结尾还在。以前只剩素材，连封面都没有。"""
    spec = _SPECS[intent]
    html, report = make(ONE_LINE[intent], {"blocks": SECTIONS})
    ids = [pid for pid, _ in pages_of(html)]
    assert ids[0] == (spec.first or spec.vocabulary[0]), f"{intent} 导入素材后丢了封面：{ids}"
    if spec.last:
        assert ids[-1] == spec.last and ids[-3:-1] == ["page-section-1", "page-section-2"], ids
    else:
        assert ids[-2:] == ["page-section-1", "page-section-2"], ids
    # 看板的概览屏必出：一个数字都没给时它是提示版（四张「待补充」的卡），其余不该有提示版
    assert report["prompted"] == (["kpi"] if intent == "dashboard" else []), report


def test_document_sections_sit_where_the_body_goes() -> None:
    """文档：素材用正文页的版式（带目录），位置在正文该在的地方——要点页排在它后面。"""
    html, _ = make(RICH["doc"], {"blocks": SECTIONS})
    pages = pages_of(html)
    assert pages[0][0] == "cover", pages
    assert dict(pages)["page-section-1"] == "doc" and dict(pages)["page-section-2"] == "doc", pages
    order = [pid for pid, _ in pages]
    assert order.index("page-section-2") < order.index("key_points"), pages
    assert 'class="doc-toc cur">怎么开始' in page_of(html, "page-section-2"), "目录里高亮的是当前这一页"


@pytest.mark.parametrize("intent", INTENTS)
def test_heading_that_repeats_the_prose_is_printed_once(intent: str) -> None:
    """端点的另一种形状：标题就是正文的开头。两处都印，同一句话会出现两遍。"""
    html, _ = make(ONE_LINE[intent], {"blocks": [
        {"id": "b", "kind": "sections", "heading": "暖行智能保温杯",
         "content": "暖行智能保温杯采用 316 不锈钢内胆，12 小时保温。"}]})
    assert without_nav(html).count("暖行智能保温杯") == 1


def test_long_section_continues_onto_the_next_page() -> None:
    html, report = make(ONE_LINE["doc"], {"blocks": [
        {"id": "long", "kind": "sections", "heading": "缘起", "content": "这一段很长。" * 300}]})
    ids = report["rendered"]
    assert ids[0] == "cover" and ids[1] == "long", ids
    section_pages = [pid for pid in ids if pid.startswith("long")]
    assert len(section_pages) >= 3, "一块装不下就续页，不能截断也不能溢出"
    assert body_of(html).count("（续）") == len(section_pages) - 1
    assert body_of(html).count("这一段很长") == 300, "续页之后一个字都不能少"
    assert section_pages[0] == "long" and all(pid.startswith("long") for pid in section_pages)


def test_a_section_named_after_a_role_is_printed_once() -> None:
    """标题写着「背景」的素材会被文档的摘要页取用：内容上的是那一页，用的还是它自己的标题，
    不再另起一页印第二遍（以前两处都出）。"""
    text = "PAGE_PROSE_ALPHA 这一段讲的是项目的来龙去脉。"
    html, report = make(ONE_LINE["doc"], {"blocks": [{"id": "bg", "kind": "sections", "heading": "背景", "content": text}]})
    assert without_nav(html).count("PAGE_PROSE_ALPHA") == 1
    assert "summary" in report["rendered"] and "bg" not in report["rendered"], report
    assert "背景" in page_of(html, "summary"), "素材自己的标题就是这一页的标题"


def test_many_short_paragraphs_are_all_kept() -> None:
    """三十条短句：以前只取前 12 段，后面的悄悄丢了。"""
    html, report = make(ONE_LINE["doc"], {"blocks": [
        {"id": "s", "kind": "sections", "heading": "清单", "content": "\n".join(f"第 {i} 条要点" for i in range(1, 31))}]})
    assert body_of(html).count("条要点") == 30 and len(report["rendered"]) >= 3


def test_a_block_of_another_kind_with_content_is_still_a_page() -> None:
    """端点老形状：kind 不叫 sections 但带着正文。带正文的就是一块素材，不能因为 kind 不认就丢。"""
    html, report = make(ONE_LINE["doc"], {"blocks": [
        {"id": "key_points", "kind": "key_points", "heading": "关键数字", "content": "PAGE_PROSE_ALPHA 上线 3 天，服务 1.2 万家。"}]})
    assert report["rendered"][1] == "key_points" and "PAGE_PROSE_ALPHA" in body_of(html)
    assert "【待补充】" not in body_of(html), "带正文的分块是素材，不是选页，不该出提示版"


def test_a_section_named_after_a_page_that_did_not_render_is_not_lost() -> None:
    """常见问题页因为排不成问答被跳过时，它算内容包时点名的「常见问题」素材不能跟着消失：
    回到待排队列，自己出一页。（以前那一页不出，素材却被记成「已取用」，整块不见了。）"""
    html, report = make(ONE_LINE["doc"], {"blocks": [
        {"id": "faq", "kind": "sections", "heading": "常见问题", "content": "支持随时取消。"}]})
    assert "支持随时取消" in without_nav(html), report
    assert "faq" in report["rendered"] and "faq" not in report["prompted"], report


def test_only_sections_that_parse_become_the_table() -> None:
    """标题带着「计划」「口径」的两块素材：排得成表格的上了表格页；排不成的（一句话的实施计划）
    不被表格页认领，自己出一页——不能因为它叫「计划」就消失。"""
    html, report = make(ONE_LINE["doc"], {"blocks": [
        {"id": "plan", "kind": "sections", "heading": "实施计划", "content": "首期八周完成内容中台与看板上线。"},
        {"id": "metrics", "kind": "sections", "heading": "指标口径",
         "content": "指标 ｜ 口径 ｜ 频率\n产出 ｜ 已发布素材数 ｜ 周\n线索 ｜ 有效线索数 ｜ 周"}]})
    assert "<table" in html and "已发布素材数" in html, report
    assert "table" in report["rendered"] and "metrics" not in report["rendered"], report
    assert "首期八周完成内容中台与看板上线" in without_nav(html) and "plan" in report["rendered"], report


def test_a_long_section_is_not_claimed_by_a_page_that_would_cut_it() -> None:
    """定价页一条只放得下两段话。五段话的定价说明不往定价页里塞——塞了就得截断，后三段会不见；
    定价页也不能因此空着出来：它自己出一整页。"""
    content = "\n".join(f"PRICING_LINE_{i} 这是定价说明的第 {i} 段。" for i in range(1, 6))
    html, report = make(ONE_LINE["landing"], {"blocks": [
        {"id": "price", "kind": "sections", "heading": "定价", "content": content}]})
    for i in range(1, 6):
        assert f"PRICING_LINE_{i}" in without_nav(html), f"定价说明第 {i} 段丢了：{report}"
    assert "price" in report["rendered"] and "pricing" not in report["rendered"], report


# ---------------------------------------------------------------- 模板预览说的是自己的真实情况
def test_preview_numbers_match_the_gallery() -> None:
    items = template_gallery.list_gallery()
    pages = sum(len(item["pages"]) for item in items)
    content = pipeline._PREVIEW_BRIEF["brief"]["content"]
    assert f"{len(items)} 张模板" in content["must_have"]
    assert f"{pages} 页页面可单页取用" in content["must_have"]
    assert any(chip.startswith(f"{pages} 页") for chip in content["must_have"])


@pytest.mark.parametrize("intent", INTENTS)
def test_preview_is_full_pages_not_placeholders(intent: str) -> None:
    html = pipeline.render_template_preview(intent, "fox-swiss-signal")
    assert "【待补充】" not in body_of(html), f"{intent} 的模板预览不该是提示版"
    assert len(re.findall(r'class="page slide', html)) >= 2


def test_gallery_id_alone_carries_its_preset_through_application(tmp_path: Path) -> None:
    """HTTP / MCP 入口只传 gallery_id、不另传 template 时，画廊模板自带的预设配色也要跟进产物；
    显式传了别的 template 则以显式为准（允许混搭版式与配色）。"""
    from htmlninefox.application import GenerationRequest, StudioApplication, StudioDependencies
    from htmlninefox.generators import _tokens

    app = StudioApplication(StudioDependencies.for_workspace(tmp_path))
    result = app.generate(GenerationRequest(
        prompt=RICH["landing"], intent="landing", gallery_id="fox-vercel-landing", quiet_llm=True))
    assert result.preset_id == "vercel-dark"
    html = (result.work / "output.html").read_text(encoding="utf-8")
    expected_bg = _tokens.get_preset("vercel-dark")["tokens"]["bg"]
    assert f"--fox-bg: {expected_bg}" in html and "暖行" in html
    assert len(pages_of(html)) == len(template_gallery.gallery_recipe("fox-vercel-landing")["pages"])

    mixed = app.generate(GenerationRequest(
        prompt=RICH["landing"], intent="landing", gallery_id="fox-vercel-landing",
        template="fox-pixel-garden", quiet_llm=True))
    assert mixed.preset_id == "fox-pixel-garden"


# ---------------------------------------------------------------- 滚动模式与动效
def test_landing_is_one_long_page_without_a_pager() -> None:
    html, _ = make(RICH["landing"], auto())
    assert re.search(r'htmlninefox-mode" content="scroll"', html)
    assert "<nav" not in body_of(html)
    assert "fox-reveal" in html and "IntersectionObserver" in html, "长页面的卡片滚动显形"


def test_single_page_artifact_has_no_pager_and_paged_ones_do() -> None:
    single, _ = make(ONE_LINE["poster"], auto())
    assert "<nav" not in body_of(single), "单页不出翻页栏"
    paged, _ = make(RICH["deck"], auto())
    assert '<nav class="nav deckbar hud"' in paged and paged.count('class="page slide') == 4


def test_motion_personality_reaches_the_artifact() -> None:
    from htmlninefox.generators import _tokens
    preset = dict(_tokens.get_preset(_tokens.DEFAULT_PRESET))
    preset["_motion"] = {"ink_ms": 1000, "reveal_step_ms": 45, "reveal_cap_ms": 300}
    html = render("deck", rules.extract_brief(RICH["deck"]), preset, auto())
    assert 'htmlninefox-motion" content="ink=1000;step=45;cap=300"' in html
    assert "--fx-ink:1000ms;--fx-step:45ms" in html
    assert "prefers-reduced-motion" in html, "动效要尊重系统的减弱动态设置"


def test_six_intents_share_one_engine_and_declare_only_roles() -> None:
    assert set(_SPECS) == set(INTENTS)
    for intent, spec in _SPECS.items():
        assert spec.intent == intent and (not spec.first or spec.first in spec.vocabulary)
        assert set(PRIMITIVES) <= set(spec.aliases), f"{intent} 有基础区块没人接：{set(PRIMITIVES) - set(spec.aliases)}"
        for role in spec.roles:
            accepts = spec.accepts_of(role)
            assert accepts, (intent, role)
            for layout in accepts:
                assert spec.builder(layout), f"{intent}.{role} 认 {layout}，却没有装配函数"
            assert spec.default_of(role) in accepts, f"{intent}.{role} 的默认版式不在它认的版式里"
        # 通用角色只服务显式选择：自动模式按这类产物自己的词汇表出页
        assert not set(spec.generic) & set(spec.vocabulary)
