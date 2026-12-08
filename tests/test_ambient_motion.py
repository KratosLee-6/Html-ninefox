"""入场动效门禁：动效必须在、必须可关、导出必须定格。

v0.9.10 起六类产物都由画廊设计系统（htmlninefox/gallery_kit.py）渲染，动效也在那里：

  * 定尺舞台（发布会 / 看板 / 文档 / 海报 / 架构文档）：换到哪一页，哪一页的标题落纸
    （fx-ink，时长随动效人格）、卡片依次显形（fx-rise，间隔与上限随人格）；
  * 滚动长页（官网）：卡片滚进视口时按次序显形（.fox-reveal → .fox-in），另有 1.8 秒兜底；
  * prefers-reduced-motion 两条通路都归静态终态；导出前 exporting._settle_ambient 把没显形的
    元素直接定到终态，截图再让 CSS 动画直接走完。

门禁分两层：

  结构层（渲染产物内容）：动效资产在、参数随人格、减弱动态时归终态；
  导出层（exporting / e2e 的源码）：截图和 PDF 是终态文档，不是录屏。

历史：v0.7.x 的共享动效层（generators/_shared.py 的 fox-ambient / fox-ink-drop）随旧渲染器
一起退役了，但盯它的门禁一直是绿的——测的不是发出去的东西。这里现在盯设计系统。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from htmlninefox import gallery_kit as kit  # noqa: E402
from htmlninefox.generators import _tokens, render  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

INTENTS = ["landing", "dashboard", "deck", "poster", "archdoc", "doc"]
STAGE = ["dashboard", "deck", "poster", "archdoc", "doc"]
BRIEF = {"brief": {"brand": "狐构", "headline": "把想法变成可交付的成果",
                   "must_have": ["一句话要点甲", "一句话要点乙", "一句话要点丙"]}}
PRESET = dict(_tokens.get_preset(_tokens.DEFAULT_PRESET))


def _html(intent: str, preset: dict | None = None) -> str:
    return render(intent, BRIEF, preset or PRESET, {})


@pytest.mark.parametrize("intent", STAGE)
def test_stage_motion_assets_present(intent):
    """定尺舞台：标题落纸、卡片依次显形、减弱动态开关、键盘焦点环都得在产物里。"""
    html = _html(intent)
    for needle, label in (
        ('<body class="fx">', "动效开关（body.fx）"),
        ("--fx-ink:", "标题落纸时长"),
        ("--fx-step:", "卡片显形间隔"),
        ("@keyframes fx-ink", "标题落纸 keyframes"),
        ("@keyframes fx-rise", "卡片显形 keyframes"),
        ("prefers-reduced-motion", "减弱动态"),
        (":focus-visible", "键盘焦点环"),
    ):
        assert needle in html, f"{intent} 缺少动效资产「{label}」（{needle}）"
    assert re.search(r'htmlninefox-motion" content="ink=\d+;step=\d+;cap=\d+"', html), f"{intent} 没交代动效参数"


def test_scroll_motion_assets_present():
    """滚动长页：卡片滚进视口时显形。"""
    html = _html("landing")
    for needle, label in (
        (".fox-reveal", "滚动显形"),
        (".fox-in", "显形后的终态"),
        ("IntersectionObserver", "显形观察器"),
        ("--fox-stagger", "显形间隔"),
    ):
        assert needle in html, f"landing 缺少动效资产「{label}」（{needle}）"


@pytest.mark.parametrize("intent", STAGE)
def test_reduced_motion_turns_the_entrance_off(intent):
    """减弱动态：入场动画显式关掉。关的是动画，不是内容——终态由页面基础样式给。"""
    html = _html(intent)
    assert re.search(r"@media \(prefers-reduced-motion: reduce\)\{[^@]*?animation:none", html), \
        f"{intent} 的减弱动态块没有关掉入场动画"


def test_scroll_reveal_ends_visible_under_reduced_motion_and_print():
    """滚动显形的初始态是 opacity:0：减弱动态和打印必须把它定回可见，不然是一页空白。"""
    html = _html("landing")
    assert "@media (prefers-reduced-motion: reduce){.fox-reveal{opacity:1;transform:none;transition:none}}" in html
    assert "@media print{.fox-reveal{opacity:1 !important;transform:none !important}}" in html


def test_reveal_has_content_safety_backstop():
    """显形必须有内容安全兜底：IO 不可用、减弱动态或超时后元素以终态呈现。
    内容永远不可见比少一段编排严重得多。"""
    js = kit.scroll_js(45, 300)
    assert "setTimeout(showAll,1800)" in js, "缺少超时兜底"
    assert "if(reduce||!('IntersectionObserver' in window)){showAll()}" in js, "减弱动态 / 没有 IO 时必须直接呈现"
    assert "Math.min(300," in js and ")*45)+" in js, "间隔与上限要接进脚本，不能写死"


def test_export_settles_motion():
    """导出必须先定格动效：导出件是终态文档，不是录屏。"""
    source = (ROOT / "htmlninefox" / "exporting.py").read_text(encoding="utf-8")
    assert "_settle_ambient" in source, "exporting.py 缺少动效定格步骤"
    calls = re.findall(r"^    _settle_ambient\(page\)$", source, re.M)
    assert len(calls) >= 2, f"PNG 与 PDF 两条导出路径都必须定格，实测调用 {len(calls)} 处"
    assert ".fox-reveal" in source and "fox-in" in source, "定格必须把 reveal 元素置为可见终态"
    # 设计系统的入场动效是 CSS 动画（fx-ink / fx-rise）：截图时让它们直接走完
    assert source.count('animations="disabled"') >= 2, "截图必须禁用动画，否则截到的是入场中途"


def test_acceptance_script_settles_before_screenshots():
    """e2e_verify 的验收截图同样要先定格（截图是终态文档）。"""
    source = (ROOT / "e2e_verify.py").read_text(encoding="utf-8")
    assert "fox-reveal" in source and "fox-in" in source, "e2e_verify.py 截图前必须定格滚动显形"


@pytest.mark.parametrize("name", sorted(_tokens.MOTION_ARCHETYPES))
def test_motion_stays_in_budget_for_every_personality(name):
    """动效参数随人格走，但都落在预算里：标题落纸 600–1200ms，显形总上限 < 500ms。"""
    spec = _tokens.MOTION_ARCHETYPES[name]
    preset = dict(PRESET)
    preset["_motion"] = {"ink_ms": spec["ink_ms"], "reveal_step_ms": spec.get("reveal_step_ms", 60),
                         "reveal_cap_ms": spec["reveal_cap_ms"]}
    html = _html("deck", preset)
    ink, step, cap = (int(x) for x in re.search(
        r'htmlninefox-motion" content="ink=(\d+);step=(\d+);cap=(\d+)"', html).groups())
    assert 600 <= ink <= 1200, f"{name} 的标题落纸 {ink}ms 越出戏剧档"
    assert 20 <= step <= 90 and 120 <= cap < 500, f"{name} 的显形间隔 / 上限 {step}/{cap}ms 越出预算"


def test_out_of_range_motion_is_clamped_not_obeyed():
    """人格表以外传进来的数（旧项目、手改的配置）也要收进预算，不能让标题落纸落三秒。"""
    preset = dict(PRESET)
    preset["_motion"] = {"ink_ms": 99, "reveal_step_ms": 5, "reveal_cap_ms": 5000}
    html = _html("deck", preset)
    assert 'htmlninefox-motion" content="ink=600;step=20;cap=480"' in html
