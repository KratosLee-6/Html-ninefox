"""build_gallery.py · 用画廊设计系统生成全部模板，并同步清单。

画廊里的 HTML 是 gallery_kit.py + gallery_specs.py 的产物——不要手改任何一张
templates/gallery/*.html，改规格然后重跑本脚本：

    python scripts/build_gallery.py            # 生成全部，改写清单
    python scripts/build_gallery.py --only fox-vercel-landing
    python scripts/build_gallery.py --check    # 只核对，产物与规格不一致则退出 1

清单同步的规则：每张模板的页面 id 与 block_id 原样保留（拖拽与采纳链路靠它），
页面顺序必须与规格一致；名称、说明、页面文案、设计令牌以规格为准。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from htmlninefox import gallery_kit as kit  # noqa: E402
from htmlninefox.template_gallery import GALLERY_ROOT, MANIFEST_PATH  # noqa: E402
import gallery_specs  # noqa: E402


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
        if drift:
            print("与规格不一致的模板：", drift)
            return 1
        print("画廊产物与规格一致")
        return 0
    if not check and not only:
        MANIFEST_PATH.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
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
