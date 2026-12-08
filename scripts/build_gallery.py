"""build_gallery.py · 用画廊设计系统生成全部模板，并同步清单。

画廊里的 HTML 是 gallery_kit.py + gallery_specs.py 的产物——不要手改任何一张
templates/gallery/*.html，改规格然后重跑本脚本：

    python scripts/build_gallery.py            # 生成全部，改写清单
    python scripts/build_gallery.py --only fox-vercel-landing
    python scripts/build_gallery.py --check    # 只核对，产物与规格不一致则退出 1

清单同步的规则：每张模板的页面 id 与 block_id 原样保留（拖拽与采纳链路靠它），
页面顺序必须与规格一致；名称、说明、页面文案、设计令牌以规格为准。

同时导出 recipes.json——每张模板每一页的「版式配方」：版式、深色与否、骨架参数、背景装饰。
配方里没有一个字：页面上的文案是模板自己的虚构品牌，不能跟着版式进用户的产物
（「所选即所得」要的是版式，不是别人的话）。生成发布会时按配方重排用户的内容，见
htmlninefox/generators/deck.py。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from htmlninefox import gallery_kit as kit  # noqa: E402
from htmlninefox.generators import _tokens  # noqa: E402
from htmlninefox.template_gallery import GALLERY_ROOT, MANIFEST_PATH, RECIPES_PATH  # noqa: E402
import gallery_specs  # noqa: E402

# 页面规格里只管骨架、不含一个字的字段
_SHAPE_KEYS = ("center", "cols", "side", "rev", "xl", "one", "size")
_WM_RE = re.compile(r'<i class="wm"([^>]*)>(.*?)</i>', re.S)


def _plain(text: Any) -> str:
    """标题（字符串或多行的列表）→ 清单里用的纯文本。"""
    import re
    if isinstance(text, (list, tuple)):
        text = " ".join(str(line) for line in text)
    return re.sub(r"<[^>]+>", "", str(text or "")).strip()


def _manifest_pages(spec: dict, existing: list[dict]) -> list[dict]:
    """规格页 → 清单页。id / block_id 沿用旧清单，缺一即错——页面 id 是契约。"""
    old = {page["id"]: page for page in existing}
    ids = [page["id"] for page in spec["pages"]]
    missing = [pid for pid in old if pid not in ids]
    if missing or set(ids) != set(old):
        raise SystemExit(
            f"{spec['id']} 的页面 id 与清单不一致：规格 {ids}，清单 {list(old)}")
    out = []
    for page in spec["pages"]:
        c = page.get("c", {})
        headline = _plain(c.get("title") or c.get("quote") or c.get("sub") or "")
        out.append({
            "id": page["id"],
            "name": page.get("label") or headline[:12] or page["id"],
            "headline": headline[:60],
            "kicker": c.get("kicker", ""),
            "block_id": old[page["id"]].get("block_id", page["id"]),
            "layout": page["layout"],
        })
    return out


def _recipe(spec: dict) -> dict:
    """一张模板的版式配方：主题派生自哪家预设、改了哪些令牌，以及每一页的骨架。

    巨字水印只留位置和字号，字换成本页页码——它本来是模板文案里的数字（「20 页书」「40%」），
    那是别人的内容；页码谁都能用，构图也还在。页码走 data-fox-chrome（CSS 生成内容），
    不做文本节点，这样它不会被当成正文导进 PPT。
    """
    theme = spec["theme"]
    tokens = theme["tokens"]
    base_id, best = "", -1
    for pid, preset in _tokens.PRESETS.items():
        score = sum(1 for key, value in tokens.items() if preset["tokens"].get(key) == value)
        if score > best:
            base_id, best = pid, score
    base_x = kit.theme(_tokens.PRESETS[base_id])["x"] if base_id else {}
    pages = {}
    for pg in spec["pages"]:
        c = pg.get("c", {})
        # <i class="wm" style="…">20</i> → <i class="wm" style="…" data-fox-chrome="{n}" aria-hidden="true"></i>
        bg = _WM_RE.sub(lambda m: f'<i class="wm"{m.group(1)} data-fox-chrome="{{n}}" aria-hidden="true"></i>',
                        pg.get("bg", ""))
        leftover = re.sub(r"<[^>]+>", "", bg).strip()
        if leftover:
            raise SystemExit(f"{spec['id']}/{pg['id']} 的背景装饰里有文字：{leftover[:30]!r}")
        pages[pg["id"]] = {
            "layout": pg["layout"], "label": pg.get("label", ""), "deep": bool(pg.get("deep")),
            "shape": {k: c[k] for k in _SHAPE_KEYS if isinstance(c.get(k), (int, float, str, bool))},
            "bg": bg,
        }
    return {
        "preset": base_id,
        "overrides": {k: v for k, v in tokens.items()
                      if base_id and _tokens.PRESETS[base_id]["tokens"].get(k) != v},
        "x": {k: v for k, v in theme["x"].items() if base_x.get(k) != v},
        "pages": pages,
    }


def build_recipes() -> dict:
    return {"version": kit.KIT_VERSION,
            "items": {spec["id"]: _recipe(spec) for spec in gallery_specs.SPECS}}


def build(only: list[str] | None = None, check: bool = False) -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    items = manifest["items"]
    specs = gallery_specs.SPECS
    by_id = {spec["id"]: spec for spec in specs}
    if len(by_id) != len(specs):
        raise SystemExit("gallery_specs.py 里有重复的模板 id")
    unknown = [pid for pid in (only or []) if pid not in by_id]
    if unknown:
        raise SystemExit(f"没有这些模板的规格：{unknown}")
    if not only:
        orphan = [item["id"] for item in items if item["id"] not in by_id]
        if orphan:
            raise SystemExit(f"清单里有模板没有规格：{orphan}")
        extra = [pid for pid in by_id if pid not in {item["id"] for item in items}]
        if extra:
            raise SystemExit(f"规格里有模板不在清单里：{extra}")

    drift = []
    for item in items:
        spec = by_id.get(item["id"])
        if not spec or (only and spec["id"] not in only):
            continue
        html = kit.render_template(spec)
        target = GALLERY_ROOT / item["file"]
        if check:
            if not target.is_file() or target.read_text(encoding="utf-8") != html:
                drift.append(item["id"])
            continue
        target.write_text(html, encoding="utf-8", newline="\n")
        item["name"] = spec["name"]
        item["description"] = spec["description"]
        item["category"] = spec.get("category", item.get("category", ""))
        item["pages"] = _manifest_pages(spec, item.get("pages", []))
        item["tokens"] = spec["theme"]["tokens"]
        item["kit"] = kit.KIT_VERSION
        print(f"built {item['id']:26s} {len(spec['pages'])} 页  {len(html.encode('utf-8')) // 1024} KB")
    if check:
        recipes_now = json.dumps(build_recipes(), ensure_ascii=False, indent=1) + "\n"
        if drift:
            print("与规格不一致的模板：", drift)
            return 1
        if not RECIPES_PATH.is_file() or RECIPES_PATH.read_text(encoding="utf-8") != recipes_now:
            print("版式配方 recipes.json 与规格不一致，重跑本脚本")
            return 1
        print("画廊产物与规格一致")
        return 0
    if not check and not only:
        MANIFEST_PATH.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n")
        RECIPES_PATH.write_text(
            json.dumps(build_recipes(), ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8", newline="\n")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="*", help="只生成这些模板（不改清单）")
    parser.add_argument("--check", action="store_true", help="只核对不写入")
    args = parser.parse_args()
    return build(args.only, args.check)


if __name__ == "__main__":
    raise SystemExit(main())
