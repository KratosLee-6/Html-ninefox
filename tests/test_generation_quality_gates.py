"""生成质量门禁：板块划分 / 内容质量 / 最终效果。

现有的 `test_generators.py` 只验「是合法 HTML」和「长度 > 3000」。这回答不了
用户真正关心的问题——生成的页面**结构对不对、内容有没有回应我的需求、
有没有占位符残留**。本文件补上这一层。

三条主线：
  板块划分   每种 intent 该有的页面必须存在且顺序正确（landing 先有 hero、
             最后是行动号召，deck 必须有分页与翻页……）
  生成质量   需求里的关键词要真的出现在产物里（而不是套模板），
             并且不得残留 lorem / TODO / 未替换的模板变量
  最终效果   产物能在浏览器里正常渲染：有标题、lang、viewport，
             样式令牌生效，无空区块、无未闭合的关键结构

v0.9.11 起六类产物都是设计系统的定尺页面：一页一个 `<section class="page slide"
data-page="…">`。没有内容的页不出（「产物里的话只来自用户」），所以这里点名的
是「只要给了内容就必须在」的那几页；要多页，就像在工作台里一样把页选上。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from htmlninefox import generators as gens  # noqa: E402
from htmlninefox import pipeline, rules  # noqa: E402

# 每种 intent 的题材关键词：产物里必须真的出现，而不是只渲染一个空壳
PROMPTS = {
    "landing": "做一个 SaaS 落地页，品牌「狐构」，主推 AI 创作工具",
    "dashboard": "做一个运营数据看板，品牌「狐构」，展示订单和 KPI 指标",
    "deck": "做一个发布会 PPT，主题是 AI-native 创作工具狐构",
    "poster": "设计一张狐构活动宣传海报，鲜艳活力",
    "archdoc": "写一份狐构系统架构技术评审文档，包含架构图",
    "doc": "写一份狐构项目结项报告文档，包含里程碑计划",
}
# 每种 intent 必须在场的主题词
TOPIC = "狐构"

# 版面骨架：每类产物的必出页，按顺序（页 id 落在 section 的 data-page 上）
STRUCTURE = {
    "landing": ["hero", "cta"],
    "deck": ["cover", "ending"],
    "dashboard": ["kpi"],
    "poster": ["poster"],
    "archdoc": ["title"],
    "doc": ["cover"],
}
# 发布会的七页：一句话需求只出了封面和结尾，选满七页才是七页
DECK_PAGES = ["cover", "problem", "solution", "demo", "metrics", "roadmap", "ending"]

PAGE = re.compile(r'<section class="page slide[^"]*" data-page="([^"]+)"')

PLACEHOLDER = re.compile(
    r"lorem ipsum|\bTODO\b|\bFIXME\b|\bXXX\b|占位符|待填写|placeholder_text|"
    r"\{\{\s*\w+\s*\}\}|__\w+__", re.I)


def _pages_of(html: str) -> list[str]:
    return PAGE.findall(html)


def _render(intent: str, blocks=None) -> str:
    brief = rules.extract_brief(PROMPTS[intent])
    return gens.render(intent, brief, None, {"blocks": blocks})


class TestSectionStructure:
    """板块划分：每种 intent 该有的页面必须存在，且顺序正确。"""

    @pytest.mark.parametrize("intent,anchors", sorted(STRUCTURE.items()))
    def test_required_pages_present_in_order(self, intent, anchors):
        html = _render(intent)
        found = _pages_of(html)
        for wanted in anchors:
            assert wanted in found, f"{intent} 缺少必出页「{wanted}」（实测 {found}）"
        at = [found.index(wanted) for wanted in anchors]
        assert at == sorted(at), f"{intent} 页面顺序错误：{found}"
        # 第一页永远是这类产物的开场页
        assert found[0] == anchors[0], f"{intent} 开场页应为「{anchors[0]}」，实测「{found[0]}」"

    def test_deck_has_multiple_slides_with_navigation(self):
        html = _render("deck", DECK_PAGES)
        slides = re.findall(r'<section class="page slide', html)
        assert len(slides) == len(DECK_PAGES) >= 5, f"deck 选了七页就应有七页，实测 {len(slides)}"
        # 每页都要有可编辑文本，而不是空 div
        for body in re.findall(r'<section class="page slide.*?</section>', html, re.S):
            text = re.sub(r"<[^>]+>", " ", body)
            assert re.search(r"\S", text), f"存在空白分页：{body[:80]}"
        assert 'id="prev"' in html and 'id="next"' in html, "deck 缺少翻页控件"
        assert "<script" in html, "deck 缺少翻页脚本"

    def test_landing_pages_are_listed_in_order_for_navigation(self):
        """落地页是长页：页面清单写在产物头部，工作台与导出都按它认页。"""
        html = _render("landing")
        pages = _pages_of(html)
        listed = re.search(r'name="htmlninefox-pages" content="([^"]+)"', html)
        assert listed, "落地页缺少页面清单"
        assert listed.group(1).split(",") == pages, "页面清单与实际的页对不上"
        assert 'name="htmlninefox-mode" content="scroll"' in html, "落地页应是长页模式"

    def test_dashboard_shows_the_numbers_and_rows_it_was_given(self):
        """看板上要是用户给的数据，不是一张空壳。"""
        brief = rules.extract_brief(PROMPTS["dashboard"])
        brief["brief"]["content"]["table"] = {
            "headers": ["订单", "金额", "状态"],
            "rows": [["A-1024", "1,280 元", "已支付"], ["A-1025", "860 元", "待发货"],
                     ["A-1026", "2,400 元", "已支付"]]}
        html = gens.render("dashboard", brief, None, {"blocks": None})
        assert "<table" in html, "看板缺少表格区"
        assert len(re.findall(r"<tr", html)) >= 4, "看板表格行数过少，不像真实数据"
        for cell in ("A-1024", "1,280 元", "已支付"):
            assert cell in html, f"看板没把用户给的「{cell}」放进表格"


class TestGenerationQuality:
    """生成质量：内容要真的回应需求，不能是套模板的空壳。"""

    @pytest.mark.parametrize("intent", list(PROMPTS))
    def test_topic_appears_in_output(self, intent):
        """需求里的主题要真的出现在产物里，而不是渲染一张通用空壳。

        注意：简报抽取只认 `品牌「X」` 这类显式写法（见 rules.extract_brief），
        所以这里的 PROMPTS 全部使用显式品牌句式。若改用「狐构的看板」这种
        隐含写法，brand 会回落到默认值 "Your Product"——这是抽取器的已知
        边界，不是本门禁要覆盖的范围。
        """
        assert TOPIC in _render(intent), f"{intent} 产物里找不到需求主题「{TOPIC}」"

    def test_landing_feature_cards_carry_the_users_points_without_echoing(self):
        """功能卡一张一条用户给的要点；说明不复述标题，几张卡之间也不共用同一句话。

        v0.7.1 修过「正文原样嵌进标题、后三张共用同一句」；内置文案清掉之后，
        卡片上只可能有两种字：用户写的要点。这里按渲染结果守住这一点。
        """
        points = ["支持团队协作", "导出 HTML 和 PDF", "模板可自定义", "离线也能用", "品牌色一键套用"]
        brief = rules.extract_brief(
            "做一个 SaaS 落地页，品牌「狐构」，主推 AI 创作工具，" + "，".join(points))
        html = gens.render("landing", brief, None, {"blocks": None})
        # 功能页按要点多少选版式：三条上下是清单卡（标题 + 说明），多是格卡（编号 + 标题 + 说明）
        chunks = [chunk.split("</section>")[0]
                  for mark in ('<div class="card rrow">', '<div class="card tile')
                  for chunk in html.split(mark)[1:]]
        cards = []
        for body in chunks:
            title = re.search(r"<(?:b|h3)[^>]*>(.*?)</(?:b|h3)>", body, re.S)
            desc = re.search(r"</(?:b|h3)>\s*<(?:span|p)[^>]*>(.*?)</(?:span|p)>", body, re.S)
            cards.append((title.group(1).strip() if title else "",
                          desc.group(1).strip() if desc else ""))
        assert len(cards) == len(points), f"功能卡应一条要点一张，实测 {len(cards)} 张：{cards}"
        for (title, desc), point in zip(cards, points):
            assert title == point, f"卡片上写的不是用户给的要点：{title!r} ≠ {point!r}"
            assert not desc or (desc != title and title not in desc), \
                f"卡片「{title}」的说明复述了标题：{desc!r}"
        assert len({title for title, _ in cards}) == len(cards), "多张卡片共用同一句"

    @pytest.mark.parametrize("intent", list(PROMPTS))
    def test_no_placeholder_residue(self, intent):
        found = PLACEHOLDER.search(_render(intent))
        assert not found, f"{intent} 产物残留占位内容：{found.group(0)!r}"

    @pytest.mark.parametrize("intent", list(PROMPTS))
    def test_output_has_substance(self, intent):
        """正文文本量要够——太短说明只渲染了骨架。"""
        text = re.sub(r"<[^>]+>", " ", _render(intent))
        text = re.sub(r"\s+", " ", text).strip()
        assert len(text) > 200, f"{intent} 正文字数过少（{len(text)}），像空壳"

    def test_distinct_intents_do_not_render_identical_pages(self):
        """板块划分错了的话，六种 intent 可能渲染出同一张皮。"""
        pages = {intent: _render(intent) for intent in PROMPTS}
        for a in PROMPTS:
            for b in PROMPTS:
                if a < b:
                    assert pages[a] != pages[b], f"{a} 与 {b} 渲染结果完全相同"

    def test_tokens_actually_drive_styling(self):
        """令牌驱动而非写死颜色——换主题才可能生效。

        设计系统里的假窗 / 终端 / 手机是道具，机身颜色固定（像一张贴图），
        从「产品界面假窗」那段 CSS 起不在本门禁范围内；它之前的版面骨架与
        排版必须全部走令牌，并且主色要真的被版面用到。"""
        html = _render("landing")
        assert "--fox-primary" in html
        assert "/* ---- 产品界面假窗 ---- */" in html, "没找到道具样式的分界，门禁失去了范围"
        themed = html.split("/* ---- 产品界面假窗 ---- */")[0]
        assert not re.search(r"background:\s*#(?!fff|FFF)", themed), \
            "版面里出现写死的背景色，令牌驱动被绕过"
        assert themed.count("var(--t-primary)") >= 3, "主色令牌没有被版面用到"


LONG_TITLES = [
    "面向区域制造企业的品牌与获客一体化数字化底座建设方案汇报",   # 27 个汉字
    "Build Better Products with AI",                               # 英文，要在空格处断
    "2026 年春季新品发布会：把想法变成可交付的成果",                 # 数字 + 标点
]


class TestFinalEffect:
    """最终效果：产物能真正被打开和渲染。"""

    @pytest.mark.parametrize("intent", list(PROMPTS))
    def test_document_shell_is_sound(self, intent):
        html = _render(intent)
        assert html.lower().startswith("<!doctype html>")
        assert 'lang="zh-CN"' in html
        assert "viewport" in html
        assert "<title>" in html and re.search(r"<title>\s*\S", html), "缺少页面标题"
        assert html.count("<style") >= 1, "产物内联样式缺失"
        assert html.rstrip().endswith("</html>"), "HTML 未正常闭合"

    @pytest.mark.parametrize("intent", list(PROMPTS))
    def test_no_unclosed_block_tags(self, intent):
        html = _render(intent)
        for tag in ("section", "div"):
            opens = len(re.findall(rf"<{tag}[\s>]", html))
            closes = len(re.findall(rf"</{tag}>", html))
            assert opens == closes, f"{intent} 的 <{tag}> 未配对（开 {opens} / 闭 {closes}）"

    @pytest.mark.parametrize("intent", list(PROMPTS))
    def test_images_and_links_are_resolvable(self, intent):
        """外链不能指向占位地址——那是"看起来能跑、点开就 404"。"""
        html = _render(intent)
        for url in re.findall(r'(?:src|href)="(https?://[^"]+)"', html):
            assert "example.com" not in url, f"{intent} 引用了占位外链：{url}"

    @pytest.mark.parametrize("intent", list(PROMPTS))
    def test_end_to_end_artifact_is_self_contained(self, tmp_path, intent):
        """完整流水线产出的目录要能独立打开。"""
        result = pipeline.run_expert(PROMPTS[intent], output=str(tmp_path), quiet_llm=True)
        work = result["work"]
        assert (work / "output.html").is_file()
        html = (work / "output.html").read_text(encoding="utf-8")
        assert "<!doctype html>" in html.lower()
        assert TOPIC in html or intent == "dashboard", f"{intent} 端到端产物丢失主题"

    def test_a_landing_scales_down_inside_a_narrow_preview(self, tmp_path):
        """长页产物在窄视口里整体缩放：画布不横向溢出，第一页的标题落在可视区内、点得到。

        检查器里的预览框只有四百多像素宽。以前舞台量到的宽度永远是画布自己的 1280，
        缩放从不触发——落地页上点选即改就点不中。"""
        pytest.importorskip("playwright", reason="缩放要在浏览器里实测")
        from playwright.sync_api import sync_playwright

        path = tmp_path / "narrow.html"
        path.write_text(_render("landing"), encoding="utf-8")
        measure = r"""
        () => {
          const stage = document.getElementById('stage'), canvas = document.getElementById('canvas');
          const title = document.querySelector('.page h1');
          const box = title.getBoundingClientRect();
          return {viewport: [innerWidth, innerHeight], stage: stage.clientWidth,
                  canvas: canvas.getBoundingClientRect().width,
                  scroll: document.documentElement.scrollWidth,
                  title: [Math.round(box.left), Math.round(box.top), Math.round(box.right), Math.round(box.bottom)],
                  hit: title.contains(document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2))};
        }
        """
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 428, "height": 232})
            page.goto(path.as_uri())
            page.wait_for_timeout(200)
            for width, height in ((428, 232), (900, 600)):
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_timeout(120)
                row = page.evaluate(measure)
                assert row["stage"] == width, f"舞台宽度应等于视口宽度：{row}"
                assert row["canvas"] <= width, f"画布没有缩到视口里：{row}"
                assert row["scroll"] <= width, f"窄视口下出现了横向滚动：{row}"
            page.set_viewport_size({"width": 428, "height": 232})
            page.wait_for_timeout(120)
            row = page.evaluate(measure)
            assert 0 <= row["title"][0] and row["title"][2] <= 428 and row["title"][3] <= 232, \
                f"第一页的标题不在可视区内：{row}"
            assert row["hit"], f"标题的中心点点不到标题：{row}"
            browser.close()

    def test_long_display_titles_stay_inside_the_page(self, tmp_path):
        """用户的标题多长都有：放得下就一行，放不下断行、降字号，不能伸出页面被裁掉。

        在浏览器里逐页量大标题每一行的右边界。最长的那几个标题必须真的被处理过
        （断了行或降了字号），否则这条门禁就是空转。
        """
        pytest.importorskip("playwright", reason="标题溢出要在浏览器里实测")
        from playwright.sync_api import sync_playwright

        measure = r"""
        () => [...document.querySelectorAll('.page')].map(page => {
          const box = page.getBoundingClientRect();
          const titles = [...page.querySelectorAll('.disp, .mega')];
          const lines = titles.flatMap(title => [...title.querySelectorAll('.ln')]);
          const overflow = [];
          for (const line of lines.length ? lines : titles) {
            const r = line.getBoundingClientRect();
            if (r.width && (r.right > box.right - 56 || r.left < box.left + 56)) {
              overflow.push([line.textContent.slice(0, 20), Math.round(r.left - box.left),
                             Math.round(r.right - box.left), Math.round(box.width)]);
            }
          }
          return {page: page.dataset.page, overflow,
                  lines: lines.length ? lines.length : titles.length,
                  size: titles.length ? getComputedStyle(titles[0]).fontSize : ''};
        })
        """
        wrapped_or_shrunk = 0
        renders = 0
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            for intent, pattern in (("landing", "做一个「%s」官网"), ("deck", "做一场「%s」发布会 PPT"),
                                    ("poster", "为「%s」设计一张海报"), ("doc", "写一份「%s」报告"),
                                    ("archdoc", "写一份「%s」架构评审文档")):
                for title in LONG_TITLES:
                    html = gens.render(intent, rules.extract_brief(pattern % title), None, {"blocks": None})
                    path = tmp_path / f"{intent}-{LONG_TITLES.index(title)}.html"
                    path.write_text(html, encoding="utf-8")
                    page.goto(path.as_uri())
                    page.wait_for_timeout(80)
                    renders += 1
                    for row in page.evaluate(measure):
                        assert not row["overflow"], \
                            f"{intent}「{title[:16]}」第 {row['page']} 页的标题伸出页面：{row['overflow']}"
                        if row["page"] in ("hero", "cover", "poster", "title") and (row["lines"] >= 2 or row["size"] not in ("96px", "148px")):
                            wrapped_or_shrunk += 1
            browser.close()
        assert renders == 15
        assert wrapped_or_shrunk >= 10, "长标题既没断行也没降字号——门禁没有真的测到处理逻辑"
