"""画廊设计系统门禁（v0.9.10）。

19 张画廊模板全部由 htmlninefox/gallery_kit.py + scripts/gallery_specs.py 生成。这里守四件事：

1. 产物与规格一致（漂移）—— 手改 gallery/*.html 会在下次构建时被冲掉；
2. 版心健康（浏览器实测）—— 每页不溢出、不裁字、块与块不互相遮挡、标题行不伸出标题盒、
   假窗不用缩到 90% 以下、文字加图形不缩在角落。口径在 scripts/gallery_probe.py，
   本地体检脚本用的是同一份；
3. 深色页对比 —— 反色页上的主色和强调色压在深底上至少 4.5:1；
4. 内容诚实 —— 没有占位文案、模板之间没有整句雷同、封面假窗里的数字照清单实测。

v0.9.10 体检时的教训，每一条都对应下面一个用例：
  * 反模式门禁把画廊目录写成了不存在的路径，对画廊空转了若干个版本；
  * 悬浮卡的位置类写了 tl，撞上时间轴版式的 .tl，数字卡掉进假窗中间；
  * 沙丘事务所结尾页的强调字是深蓝压深蓝；
  * 旧画廊里「可见 / 可选 / 可用」各当了 12 处占位文案。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from htmlninefox import gallery_kit as k  # noqa: E402
from htmlninefox.template_gallery import GALLERY_ROOT, MANIFEST_PATH  # noqa: E402
import gallery_probe as gp  # noqa: E402
import gallery_specs as gs  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEEP_CONTRAST_MIN = 4.5
# 旧画廊的占位原话：整格文字就是这三个词。正文里正常用到「可用」不算（「离线规则引擎全程可用」）
PLACEHOLDER_TEXTS = {"可见", "可选", "可用", "Your Product", "产品界面预览区", "产品名称", "公司名称",
                     "示例文本", "待补充", "Lorem ipsum", "TODO", "占位"}
LAYOUT_ALIASES = set(k.LAYOUTS) | {"tl"}      # 时间轴版式的类名是 .tl


def _manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 1. 漂移
def test_generated_gallery_matches_specs() -> None:
    """画廊 HTML 必须是规格的产物：手改的会在下次构建时被冲掉。"""
    run = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "build_gallery.py"), "--check"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert run.returncode == 0, (run.stdout + run.stderr)[-800:]


def test_every_layout_is_used_by_some_page() -> None:
    """没人用的版式就是没被浏览器实测过的死代码（首轮结束时 table 版式就是这样）。"""
    used = {page["layout"] for spec in gs.SPECS for page in spec["pages"]}
    assert used == set(k.LAYOUTS), f"没有页面在用的版式：{sorted(set(k.LAYOUTS) - used)}"


def test_layout_class_names_are_not_reused_as_modifiers() -> None:
    """版式类名只能当版式用：另一个类名紧贴在它前面（.foo.bar）就是撞车。

    悬浮卡的位置类曾写成 tl，撞上时间轴的 .tl，绝对定位被 position:relative 顶掉。
    """
    css = k.SHELL_CSS + k.TYPE_CSS + k.COMP_CSS + k.LAYOUT_CSS
    hits = set()
    for name in sorted(LAYOUT_ALIASES):
        hits.update(m.group(0) for m in re.finditer(rf"\.[-\w]+\.{re.escape(name)}(?![\w-])", css))
    assert not hits, sorted(hits)


# ---------------------------------------------------------------- 2. 版心健康（浏览器实测）
@pytest.fixture(scope="module")
def browser_page():
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=gp.VIEWPORT)
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        yield page, errors
        browser.close()


@pytest.mark.parametrize("template_id", [item["id"] for item in _manifest()["items"]])
def test_every_page_is_visually_sound(browser_page, template_id: str) -> None:
    """逐页实测：不溢出、不裁字、不互相遮挡、标题行不出盒、假窗不缩太小、内容不缩在角落。"""
    page, errors = browser_page
    before = len(errors)
    results = gp.probe_pages(page, ids=(template_id,))
    assert errors[before:] == [], f"{template_id} 有脚本错误：{errors[before:]}"
    bad = {f"{pid}: {' | '.join(flags)}" for pid, info in results[template_id].items() if (flags := gp.problems(info))}
    assert not bad, f"{template_id} 版心不健康 → {bad}"


# ---------------------------------------------------------------- 3. 深色页对比
def _contrast(a: str, b: str) -> float:
    la, lb = k._luminance(k._rgb(a)), k._luminance(k._rgb(b))  # type: ignore[arg-type]
    return (max(la, lb) + .05) / (min(la, lb) + .05)


def test_deep_pages_keep_primary_and_accent_legible() -> None:
    """每张有反色页的模板：反色页上的主色、强调色与深底的对比至少 4.5:1。

    沙丘事务所结尾页的强调字曾是深蓝压深蓝（约 1.7:1）。
    """
    low = []
    for spec in gs.SPECS:
        x = spec["theme"]["x"]
        if not any(page.get("deep") for page in spec["pages"]):
            continue
        for key in ("primary", "accent"):
            ratio = _contrast(x[f"deep_{key}"], x["deep"])
            if ratio < DEEP_CONTRAST_MIN:
                low.append(f"{spec['id']}.{key} {ratio:.1f}:1")
    assert not low, f"深色页对比不足：{low}"


def test_lift_keeps_hue_and_leaves_good_colors_alone() -> None:
    """提亮只动太暗的颜色；已经够对比的原样返回。"""
    navy = k._lift_for_deep("#1F3A6E", "#121419")
    assert navy[1] is True and _contrast(navy[0], "#121419") >= 5.0
    orange = k._lift_for_deep("#E8590C", "#121419")
    assert orange == ("#E8590C", False)
    assert k._lift_for_deep("var(--t-primary)", "#121419") == ("var(--t-primary)", False)


# ---------------------------------------------------------------- 4. 内容诚实
_TAG = re.compile(r"<[^>]+>")
_SPLIT = re.compile(r"[\s，。、；：！？,.!?;:|—\-·「」『』（）()\[\]<>]+")


def _segments(obj) -> list[str]:
    if isinstance(obj, str):
        return [s for s in _SPLIT.split(_TAG.sub(" ", obj)) if len(s) >= 10]
    if isinstance(obj, dict):
        return [s for key, v in obj.items() if key != "theme" for s in _segments(v)]
    if isinstance(obj, (list, tuple)):
        return [s for v in obj for s in _segments(v)]
    return []


def test_no_placeholder_copy_anywhere() -> None:
    """产物里不能有整格就是占位词的文本。旧画廊里「可见 / 可选 / 可用」各出现了 12 次。"""
    hits = []
    for path in sorted(GALLERY_ROOT.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        body = re.sub(r"<(style|script)[^>]*>.*?</\1>", "", text, flags=re.S)
        for node in re.findall(r">([^<>]+)<", body):
            if node.strip() in PLACEHOLDER_TEXTS:
                hits.append(f"{path.name}:{node.strip()}")
    assert not hits, f"占位文案：{hits}"


def test_no_sentence_repeated_across_templates() -> None:
    """模板之间不抄句子（≥ 10 字的整段雷同）。首轮融资 5 张 guizang 模板是同一套说辞换了 5 种配色。"""
    where: dict[str, set[str]] = defaultdict(set)
    for spec in gs.SPECS:
        for seg in _segments({key: v for key, v in spec.items() if key != "theme"}):
            where[seg].add(spec["id"])
    dup = {seg: sorted(ids) for seg, ids in where.items() if len(ids) > 1}
    assert not dup, f"跨模板重复句：{dup}"


def test_cover_mock_counts_match_the_real_gallery() -> None:
    """产品页假窗里的「六类内容 · 19 张」照清单实测，不写编的数字。

    类名取自工作台前端的 INTENT_LABEL，张数取自画廊清单——两边改了，这里就会红。
    """
    html = (GALLERY_ROOT / "pixel-garden-product.html").read_text(encoding="utf-8")
    tiles = re.findall(r'<div class="th-name"><b>([^<]+)</b><em>(\d+) 张</em>', html)
    assert len(tiles) == 6, tiles
    shown = {name: int(n) for name, n in tiles}

    core_js = (ROOT / "htmlninefox" / "server" / "static" / "fox-core.js").read_text(encoding="utf-8")
    labels = dict(re.findall(r"(\w+):'([^']+)'", re.search(r"const INTENT_LABEL = \{([^}]*)\}", core_js).group(1)))
    counts: dict[str, int] = defaultdict(int)
    for item in _manifest()["items"]:
        counts[labels[item["intent"]]] += 1
    assert shown == dict(counts), f"假窗 {shown} ≠ 清单 {dict(counts)}"
    assert len(counts) == 6, dict(counts)
    header, total = re.search(r'<div class="ui-h">([^<]*?)<span class="ui-tab">(\d+) 张</span>', html).groups()
    assert "六类" in header, header
    assert int(total) == sum(counts.values()), total
