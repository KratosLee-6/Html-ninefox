"""A page's own sections must reach the page, in every intent.

量到的历史（v0.7）：带页面分块生成时，landing 渲染了 0 个正文字符，archdoc 只有 26 个
（外壳），dashboard / deck / poster 悄悄出货的是渲染器内置的文案；只有 doc 消费这条通道。
那时每个渲染器都自带一款虚构产品的全套内容，页面素材只是「替换掉其中几块」。

现在契约反过来了（generators/_content.py）：产物里的话只来自用户，渲染器没有内置文案。
所以这里的门禁盯四件事，每一类产物都查：

  1. 带正文的分块一块一页，正文出现在成品里，而且只出现一次；
  2. 封面 / 结尾这类必出页还在素材外面（v0.9.10 有一阵只剩素材，连封面都没有）；
  3. 选了哪些页就出哪些页：没选的角色不出，选了没内容的出提示版，不替用户编内容；
  4. 旧版内置文案的几句哨兵永不回来。
"""

from __future__ import annotations

import re

import pytest

from htmlninefox.generators import _SPECS, _tokens, render

INTENTS = ["landing", "dashboard", "deck", "poster", "archdoc", "doc"]
BRIEF = {"brief": {"brand": "狐构", "headline": "把想法变成可交付的成果"}}
PRESET = dict(_tokens.get_preset(_tokens.DEFAULT_PRESET))

ALPHA = "PAGE_PROSE_ALPHA 独有的产品说明文字，必须出现在成品里。"
BETA = "PAGE_PROSE_BETA 独有的上手步骤说明，同样必须出现在成品里。"

PAGE_BLOCKS = [
    {"id": "page-section-1", "kind": "sections",
     "heading": "为什么选我们", "content": ALPHA},
    {"id": "page-section-2", "kind": "sections",
     "heading": "怎么开始", "content": BETA},
]

# 旧版每个渲染器自带文案里最有辨识度的几句：它们回来一次，这里红一次
BUILTIN_MARKERS = {
    "landing": ["为真实工作流而生", "数据安全如何保障？", "三步接入，即刻提效"],
    "dashboard": ["数据概览", "本周访问趋势", "最近订单"],
    "deck": ["今天的问题", "数字说话", "路线图", "谢谢观看"],
    "poster": ["ANNOUNCING", "立即扫码报名"],
    "archdoc": ["系统分层", "生成流水线", "组件清单", "关键决策"],
    "doc": ["背景与目标", "方案与路径", "风险与对策"],
}


def body_of(html: str) -> str:
    m = re.search(r"<body[^>]*>(.*)</body>", html, re.S)
    assert m, f"no <body> in output:\n{html[:400]}"
    return m.group(1)


def page_ids(html: str) -> list[str]:
    return re.findall(r'data-page="([^"]+)"', html)


@pytest.mark.parametrize("intent", INTENTS)
def test_page_prose_reaches_the_rendered_page(intent):
    out = render(intent, BRIEF, PRESET, {"blocks": PAGE_BLOCKS})
    body = body_of(out)
    assert ALPHA in body, f"{intent} dropped the first page section"
    assert BETA in body, f"{intent} dropped the second page section"


@pytest.mark.parametrize("intent", INTENTS)
def test_page_prose_is_never_pasted_onto_someone_elses_copy(intent):
    """页面素材不能和渲染器自带的产品混在一起——那比两种都糟，因为它看上去像做完了。
    现在渲染器压根没有自带内容：哨兵句一句都不许在。"""
    body = body_of(render(intent, BRIEF, PRESET, {"blocks": PAGE_BLOCKS}))
    for marker in BUILTIN_MARKERS[intent]:
        assert marker not in body, f"{intent} 的内置文案 {marker!r} 和页面的素材一起出现了"


@pytest.mark.parametrize("intent", INTENTS)
def test_page_prose_appears_exactly_once(intent):
    """A section rendered twice is a visible defect, so count, don't just test."""
    body = body_of(render(intent, BRIEF, PRESET, {"blocks": PAGE_BLOCKS}))
    assert body.count(ALPHA) == 1, f"{intent} rendered the first section {body.count(ALPHA)} times"
    assert body.count(BETA) == 1, f"{intent} rendered the second section {body.count(BETA)} times"


@pytest.mark.parametrize("intent", INTENTS)
def test_the_frame_stays_around_the_page_sections(intent):
    """封面 / 结尾是版面的骨架，不因为导入了素材就没了一整份文档只剩素材。"""
    spec = _SPECS[intent]
    ids = page_ids(render(intent, BRIEF, PRESET, {"blocks": PAGE_BLOCKS}))
    if spec.first:
        assert ids[0] == spec.first, f"{intent} 导入素材后丢了第一页：{ids}"
    if spec.last:
        assert ids[-1] == spec.last, f"{intent} 导入素材后丢了结尾页：{ids}"
    tail = ids[-3:-1] if spec.last else ids[-2:]
    assert tail == ["page-section-1", "page-section-2"], f"{intent} 的素材块没有各成一页：{ids}"


@pytest.mark.parametrize("intent,chosen", [
    ("landing", ["hero", "features"]), ("dashboard", ["charts", "table"]),
    ("deck", ["cover", "metrics"]), ("poster", ["headline", "details"]),
    ("archdoc", ["flow", "component_table"]), ("doc", ["summary", "key_points"]),
])
def test_plain_id_blocks_select_exactly_what_they_name(intent, chosen):
    """Every pre-existing project passes plain id blocks.

    Two things at once, because they fail in opposite directions: the ids that
    WERE asked for must appear, and the ones that were NOT must stay absent.
    选了却没内容的页是提示版——不再拿渲染器内置的内容来填。

    The ids come from each renderer's own vocabulary. A shared probe such as
    ["hero", "features"] is meaningless for a renderer that has never heard of
    them, and asserting on it turns an unrelated question into a false failure.
    """
    out = render(intent, BRIEF, PRESET, {"blocks": chosen})
    body = body_of(out)
    spec = _SPECS[intent]
    for probe in (ALPHA, BETA):
        assert probe not in body, f"{intent} invented page content"
    # 封面 / 结尾必出；选的 id 已经落到这个角色上时（headline 就是海报页）不再另补一页
    roles = {spec.aliases[block] for block in chosen}
    expected = set(chosen) | {role for role in (spec.first, spec.last) if role and role not in roles}
    assert set(page_ids(out)) == expected, (
        f"{intent}: 选的是 {chosen}，出的页是 {page_ids(out)}")
    assert "【待补充】" in body, f"{intent}: 选了页却没有内容，该出提示版"


@pytest.mark.parametrize("intent", INTENTS)
def test_structure_only_page_does_not_render_blank(intent):
    """A page that carries structure but no prose must not render blank.

    `sections_of` drops blocks without content, so a structure-only page —
    which is what every non-open licence produces — is simply not page material.
    The artifact is then whatever this brief supports; it must not be empty,
    and unrecognized page-section ids must not shadow the brief's own pages.
    """
    structure_only = [
        {"id": "page-section-1", "kind": "sections", "heading": "标题", "content": ""},
        {"id": "page-section-2", "kind": "sections", "heading": "小节", "content": ""},
    ]
    out = render(intent, BRIEF, PRESET, {"blocks": structure_only})
    body = body_of(out)
    visible = re.sub(r"<script[^>]*>.*?</script>", "", body, flags=re.S)
    visible = re.sub(r"<[^>]+>", "", visible).strip()
    assert page_ids(out), f"{intent} rendered no pages for a structure-only page"
    assert BRIEF["brief"]["brand"] in visible, f"{intent} rendered blank for a structure-only page: {visible!r}"
    assert len(visible) >= 10, f"{intent} rendered too little for a structure-only page: {visible!r}"
    assert page_ids(out) == page_ids(render(intent, BRIEF, PRESET, {})), (
        f"{intent} structure-only blocks changed the bare-brief page set")

    rich = {
        "prompt": "狐构：把想法变成可交付的成果。核心亮点：所选即所得、零编造文案、一键导出。关键指标：响应 12ms，覆盖 98%，效率提升 60%。",
        "brief": {**BRIEF["brief"], "summary": "从大纲到展示页一步到位，所有内容均由用户素材驱动。"},
    }
    assert page_ids(render(intent, rich, PRESET, {"blocks": structure_only})) == page_ids(
        render(intent, rich, PRESET, {})), (
        f"{intent} structure-only blocks shadowed the brief's own vocabulary pages")


@pytest.mark.parametrize("intent", INTENTS)
def test_no_blocks_at_all_never_ships_builtin_copy(intent):
    body = body_of(render(intent, BRIEF, PRESET, {}))
    for marker in BUILTIN_MARKERS[intent]:
        assert marker not in body, f"{intent} 没选任何页，却出了内置文案 {marker!r}"


# ------------------------------------------------------ the endpoint's shape

_ENDPOINT_PAGE = """
<html><body><main>
  <section class="hero"><h1>狐构·把想法变成可交付的成果</h1>
    <p>PAGE_PROSE_ALPHA 独有的产品说明文字，必须出现在成品里。</p>
  </section>
  <section class="features"><h2>为什么选我们</h2>
    <p>容器自己的说明文字。</p>
    <section class="nested"><h3>怎么开始</h3>
      <p>PAGE_PROSE_BETA 独有的上手步骤说明，同样必须出现在成品里。</p>
    </section>
  </section>
</main></body></html>
"""


@pytest.mark.parametrize("intent", INTENTS)
def test_blocks_from_the_real_endpoint_render_each_prose_once(intent):
    """The blocks must arrive the way `/api/intake/page-blocks` actually builds
    them — heading from the section's own heading tag, content the prose below
    it — and the prose must appear exactly once per document.

    The hand-made fixture above cannot see the shape this one covers: the real
    endpoint used to set heading = content = the section's text head, so every
    renderer printed each page's prose twice (once in the <h2>, once in the
    <p>) while these gates stayed green on blocks whose heading differed from
    their content. Same lesson as ever: exercise the producer's real shape, or
    the gate certifies a fixture instead of the feature.
    """
    from htmlninefox import intake

    candidate = {"candidate_id": "c-e2e", "title": "实测页",
                 "url": "https://example.com/page",
                 "final_url": "https://example.com/page",
                 "license_class": "open", "kind": "gallery"}
    blocks = intake.page_blocks_from_candidate(candidate, _ENDPOINT_PAGE)
    assert len(blocks) >= 2, f"端点形状的页面只切出 {len(blocks)} 个分区"
    body = body_of(render(intent, BRIEF, PRESET, {"blocks": blocks}))
    assert body.count("PAGE_PROSE_ALPHA") == 1, \
        f"{intent}: 第一段正文出现了 {body.count('PAGE_PROSE_ALPHA')} 次"
    assert body.count("PAGE_PROSE_BETA") == 1, \
        f"{intent}: 嵌套分区的正文出现了 {body.count('PAGE_PROSE_BETA')} 次"
