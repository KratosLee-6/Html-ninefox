"""画廊逐页视觉探测：体检脚本与 tests/test_gallery_kit.py 共用同一份口径。

每页量五件事（都在「该页处于显示状态、过渡已关」的前提下量）：

  overflow   —— .fg 下的元素超出页面边界（装饰层 .bg 内的不算，它自己会裁）；
  clip       —— overflow:hidden 的容器里，内容比容器高或宽（文字被切）；
  overlap    —— 版心里的块互相遮挡：标题区 × 假窗、侧栏 × 正文这类。只比「块」，
                绝对定位的装饰与悬浮卡不比（它们本来就是压在上面的）；
  longline   —— 标题行（.ln，不换行）比它的标题盒宽，字会伸出去；
  scale      —— 假窗被 fitv 缩小的倍数。低于下限说明内容该删，而不是靠缩。

视口取 1280×806 = 画布 1280×760 + 翻页栏 46：画布缩放恰为 1，读数没有缩放误差。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
GALLERY = ROOT / "htmlninefox" / "templates" / "gallery"
VIEWPORT = {"width": 1280, "height": 806}
SCALE_FLOOR = 0.9      # 假窗缩到这个倍数以下，视为规格塞多了
COVER_MIN = (55, 40)  # 文字 + 图形的外接框至少铺这么多（% 宽，% 高），再小就是缩在角落

SHOW = """([pid]) => { const ps=[...document.querySelectorAll('.page')];
  const i = ps.findIndex(p => p.dataset.page === pid);
  ps.forEach((p,k) => p.classList.toggle('on', k === i)); return i >= 0; }"""

PROBE = r"""
([pid]) => {
  const sec = document.querySelector(`.page[data-page="${pid}"]`);
  if (!sec) return null;
  const r = sec.getBoundingClientRect();
  const tol = 1.5;
  const over = [], clip = [], overlap = [], scale = [], longline = [], leaves = [];
  const name = el => (el.className && typeof el.className === 'string' && el.className.trim())
      ? '.' + el.className.trim().split(/\s+/).join('.') : el.tagName.toLowerCase();
  const inArt = el => !!el.closest('.bg') || (!!el.closest('svg') && el.tagName.toLowerCase() !== 'svg');
  // 外接框只量内容区（.lay；满幅版式直接量 .fg）。页眉页脚每页都顶到四边，算进去的话
  // 带页眉的页面读数恒为 89%×89%——v0.9.10 首轮覆盖度检查因此对 47 张带页眉的页面是空转的。
  const root = sec.querySelector('.lay') || sec.querySelector('.fg');
  for (const el of sec.querySelectorAll('.fg, .fg *')) {
    if (inArt(el)) continue;
    const b = el.getBoundingClientRect();
    if (b.width < 1 || b.height < 1) continue;
    if (root.contains(el) && el.children.length === 0 && el.textContent.trim()) leaves.push(b);
    if (b.right > r.right + tol || b.bottom > r.bottom + tol || b.left < r.left - tol || b.top < r.top - tol) {
      over.push(name(el));
    }
    const cs = getComputedStyle(el);
    if ((cs.overflowY === 'hidden' || cs.overflow === 'hidden' || cs.overflowY === 'clip') &&
        (el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2)) {
      clip.push(name(el) + ` ${el.scrollWidth}x${el.scrollHeight}>${el.clientWidth}x${el.clientHeight}`);
    }
    const m = /scale\(([\d.]+)\)/.exec(el.style.transform || '');
    if (m) scale.push(name(el) + ' ' + m[1]);
    if (el.classList.contains('ln') && el.scrollWidth > el.clientWidth + 1) {
      longline.push(el.textContent.trim().slice(0, 16));
    }
  }
  const blocks = [...sec.querySelectorAll(
      '.fg > .head, .fg > .foot, .lay > *, .stack > *, .split > *, .essay > *, .doc-side, .doc-body,'
      + ' .dash-side, .dash-main, .show-stage > .win, .show-stage > .term, .show-stage > .phone')]
    .filter(el => !inArt(el))
    .map(el => [el, el.getBoundingClientRect(), getComputedStyle(el).position])
    .filter(([, b, pos]) => b.width > 1 && b.height > 1 && pos !== 'absolute' && pos !== 'fixed');
  for (let i = 0; i < blocks.length; i++) for (let j = i + 1; j < blocks.length; j++) {
    const [a, ba] = blocks[i], [c, bc] = blocks[j];
    if (a.contains(c) || c.contains(a)) continue;
    const w = Math.min(ba.right, bc.right) - Math.max(ba.left, bc.left);
    const h = Math.min(ba.bottom, bc.bottom) - Math.max(ba.top, bc.top);
    if (w > 3 && h > 3) overlap.push(name(a) + ' × ' + name(c) + ` ${Math.round(w)}x${Math.round(h)}`);
  }
  let L = 1e9, T = 1e9, R = -1e9, B = -1e9;
  for (const b of leaves) { L = Math.min(L, b.left); T = Math.min(T, b.top); R = Math.max(R, b.right); B = Math.max(B, b.bottom); }
  // 覆盖度：文字 + 图形（假窗里的条、缩略格、色块、整块 svg）合起来的外接框，外加它的中心位置。
  // 缩在角落的页面在这里现形；居中构图是另一种版式，不按角落算。
  // 带含义的巨字水印（.bg .wm，比如陈述页右下的「11」）算内容，它的盒子裁到页面之内再量。
  let l2 = 1e9, t2 = 1e9, r2 = -1e9, b2 = -1e9;
  for (const el of [...root.querySelectorAll('*'), ...sec.querySelectorAll('.bg .wm')]) {
    const inDecor = (!!el.closest('.bg') && !el.classList.contains('wm'))
        || (!!el.closest('svg') && el.tagName.toLowerCase() !== 'svg');
    if (inDecor) continue;
    const isSvg = el.tagName.toLowerCase() === 'svg';
    if (el.children.length && !isSvg) continue;
    const b = el.getBoundingClientRect();
    if (b.width < 2 || b.height < 2) continue;
    l2 = Math.min(l2, Math.max(b.left, r.left)); t2 = Math.min(t2, Math.max(b.top, r.top));
    r2 = Math.max(r2, Math.min(b.right, r.right)); b2 = Math.max(b2, Math.min(b.bottom, r.bottom));
  }
  const uniq = xs => [...new Set(xs)].slice(0, 6);
  const has = r2 > -1e9;
  return {over: uniq(over), clip: uniq(clip), overlap: uniq(overlap), scale: uniq(scale), longline: uniq(longline),
          occupy: leaves.length ? [Math.round((R - L) / r.width * 100), Math.round((B - T) / r.height * 100)] : [0, 0],
          cover: has ? [Math.round((r2 - l2) / r.width * 100), Math.round((b2 - t2) / r.height * 100),
                       Math.round((l2 + r2) / 2 / r.width * 100 - 50), Math.round((t2 + b2) / 2 / r.height * 100 - 50)] : [0, 0, 0, 0],
          w: Math.round(R - L), h: Math.round(B - T)};
}
"""


def probe_pages(page: Any, ids: tuple[str, ...] = (), on_page=None) -> dict[str, dict[str, dict]]:
    """在已打开的浏览器页 page 上逐页探测。返回 {模板 id: {页面 id: 结果}}，ids 为空则全量。

    on_page(模板 id, 页面 id) 在该页显示之后、探测之前被调用——截图用。
    """
    manifest = json.loads((GALLERY / "manifest.json").read_text(encoding="utf-8"))
    out: dict[str, dict[str, dict]] = {}
    for item in manifest["items"]:
        if ids and item["id"] not in ids:
            continue
        page.goto((GALLERY / item["file"]).resolve().as_uri(), wait_until="networkidle")
        page.add_style_tag(content="*{transition:none!important;animation:none!important}")
        page.wait_for_timeout(350)
        found: dict[str, dict] = {}
        for pg in item.get("pages", []):
            if not page.evaluate(SHOW, [pg["id"]]):
                found[pg["id"]] = {"missing": True}
                continue
            page.wait_for_timeout(120)
            if on_page:
                on_page(item["id"], pg["id"])
            found[pg["id"]] = page.evaluate(PROBE, [pg["id"]]) or {"missing": True}
        out[item["id"]] = found
    return out


def problems(info: dict) -> list[str]:
    """把一页的探测结果翻译成问题清单；空列表 = 这一页干净。"""
    if info.get("missing"):
        return ["MISSING 页面在 HTML 里不存在"]
    flags = []
    if info["over"]:
        flags.append(f"OVERFLOW {info['over']}")
    if info["clip"]:
        flags.append(f"CLIP {info['clip']}")
    if info["overlap"]:
        flags.append(f"OVERLAP {info['overlap']}")
    if info["longline"]:
        flags.append(f"LONGLINE {info['longline']}")
    small = [s for s in info["scale"] if float(s.rsplit(" ", 1)[1]) < SCALE_FLOOR]
    if small:
        flags.append(f"SCALE {small}")
    cw, ch, cx, cy = info.get("cover", [0, 0, 0, 0])
    centered = abs(cx) <= 10 and abs(cy) <= 12
    if (cw < COVER_MIN[0] or ch < COVER_MIN[1]) and not centered:
        flags.append(f"CORNER 文字加图形只铺了 {cw}% 宽 {ch}% 高")
    return flags
