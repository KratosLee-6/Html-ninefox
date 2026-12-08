"""PPTX file bridge (V0.6-S13): controlled mapping from deck artifacts.

Maps our generated deck HTML (section.slide pages) into a standards-
compliant .pptx via python-pptx: per slide a title text frame, body
paragraphs, and a solid background color. Complex visuals (svg, canvas,
video) are counted as flattened and reported, never silently dropped.
"""

from __future__ import annotations

import html as html_mod
import re
from datetime import datetime
from html.parser import HTMLParser as _HTMLParser
from pathlib import Path
from typing import Any

SLIDE_PATTERN = re.compile(r'<section[^>]*class="[^"]*slide[^"]*"[^>]*>([\s\S]*?)</section>', re.I)
HEADING_PATTERN = re.compile(r"<h([12])[^>]*>([\s\S]*?)</h\1>", re.I)
PARAGRAPH_PATTERN = re.compile(r"<(p|li)[^>]*>([\s\S]*?)</\1>", re.I)
BG_PATTERN = re.compile(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,8})")
FLATTEN_TAGS = ("svg", "canvas", "video", "iframe")


def _strip_tags(fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", fragment)
    return " ".join(html_mod.unescape(text).split())


def _bg_of(slide_html: str, default: str) -> tuple[str, list[str]]:
    flattened: list[str] = []
    for tag in FLATTEN_TAGS:
        count = len(re.findall(rf"<{tag}[\s>]", slide_html, re.I))
        if count:
            flattened.append(f"{tag}×{count}")
    match = BG_PATTERN.search(slide_html)
    color = match.group(1) if match else default
    if len(color) == 4:
        color = "#" + "".join(ch * 2 for ch in color[1:])
    return color.upper(), flattened


def _luminance(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def parse_deck_slides(html_text: str) -> list[dict[str, Any]]:
    """Extract controlled-mapping slide data from a generated deck artifact."""
    if 'name="htmlninefox-kit"' in html_text:
        return _kit_slides(html_text)
    slides: list[dict[str, Any]] = []
    matches = SLIDE_PATTERN.findall(html_text)
    default_bg = "#173C8F"
    bg_match = re.search(r"body\s*{[^}]*background[^:]*:\s*(#[0-9a-fA-F]{3,6})", html_text, re.I)
    if bg_match:
        default_bg = bg_match.group(1)
    for index, slide_html in enumerate(matches):
        background, flattened = _bg_of(slide_html, default_bg)
        headings = [(int(level), _strip_tags(text)) for level, text in HEADING_PATTERN.findall(slide_html)]
        headings = [(level, text) for level, text in headings if text]
        bullets = [_strip_tags(text) for _, text in PARAGRAPH_PATTERN.findall(slide_html)]
        bullets = [text for text in bullets if text][:14]
        title = headings[0][1] if headings else f"第 {index + 1} 页"
        subtitle = headings[1][1] if len(headings) > 1 else ""
        slides.append({
            "index": index,
            "title": title[:120],
            "subtitle": subtitle[:120],
            "bullets": bullets,
            "background": background,
            "dark_background": _luminance(background) < 0.45,
            "flattened": flattened,
        })
    return slides


def export_deck_pptx(project: str | Path, out_dir: str | Path | None = None) -> dict[str, Any]:
    """Render the project's deck artifact into an editable .pptx file."""
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.util import Inches, Pt
    except ImportError as exc:  # pragma: no cover - guarded by optional extra
        raise RuntimeError("需要 python-pptx：pip install 'htmlninefox[pptx]'") from exc

    project = Path(project)
    html_path = project / "output.html"
    if not html_path.is_file():
        raise FileNotFoundError(f"项目缺少 output.html：{project}")
    html_text = html_path.read_text(encoding="utf-8", errors="replace")
    slides = parse_deck_slides(html_text)
    if not slides:
        raise RuntimeError("该产物不是分页 deck（未找到 slide 结构），请使用 PDF / PNG 导出")

    out_dir = Path(out_dir) if out_dir else project / "exports" / (
        datetime.now().strftime("%Y%m%d-%H%M%S") + "-pptx")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{project.name}.pptx"

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    total = len(slides)
    flattened_all: list[str] = []

    for slide_data in slides:
        slide = prs.slides.add_slide(blank)
        bg_hex = slide_data["background"].lstrip("#")
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor.from_string(bg_hex)
        # 设计系统产物带自己的主题色；老产物沿用原来的两套
        text_color = slide_data.get("text_color") or ("F4F0E7" if slide_data["dark_background"] else "17283D")

        # 标题越长字号越小：一整句话的陈述页（设计系统里的 statement）用 40pt 会冲出文本框
        title = slide_data["title"]
        longest = max((len(line) for line in title.split("\n")), default=0)
        title_pt = 44 if longest <= 16 else 36 if longest <= 30 else 28

        title_box = slide.shapes.add_textbox(Inches(0.7), Inches(0.6), Inches(12), Inches(1.6))
        frame = title_box.text_frame
        frame.word_wrap = True
        run = frame.paragraphs[0].add_run()
        run.text = title
        run.font.size = Pt(title_pt)
        run.font.bold = True
        run.font.color.rgb = RGBColor.from_string(text_color.lstrip("#"))

        body_lines: list[str] = []
        if slide_data["subtitle"]:
            body_lines.append(slide_data["subtitle"])
        body_lines.extend(slide_data["bullets"])
        tables = slide_data.get("tables") or []
        table_bottom = Inches(1.9)
        for headers, rows in tables[:1]:
            grid = ([headers] if headers else []) + rows
            if not grid:
                continue
            columns = max(len(row) for row in grid)
            shape = slide.shapes.add_table(len(grid), columns, Inches(0.7), Inches(1.9), Inches(12),
                                           Inches(min(4.6, 0.45 * len(grid))))
            for r_index, row in enumerate(grid):
                for c_index in range(columns):
                    cell = shape.table.cell(r_index, c_index)
                    cell.text = row[c_index] if c_index < len(row) else ""
                    for paragraph in cell.text_frame.paragraphs:
                        for run in paragraph.runs:
                            run.font.size = Pt(14)
                            run.font.bold = bool(headers) and r_index == 0
            body_lines = []       # 表格页的正文就是表格本身，不再另起一段
        if body_lines:
            body_box = slide.shapes.add_textbox(Inches(0.9), Inches(2.2), Inches(11.5), Inches(4.6))
            body_frame = body_box.text_frame
            body_frame.word_wrap = True
            for line_index, line in enumerate(body_lines):
                paragraph = body_frame.paragraphs[0] if line_index == 0 else body_frame.add_paragraph()
                run = paragraph.add_run()
                run.text = "• " + line if line_index else line
                run.font.size = Pt(20 if len(body_lines) <= 12 else 16)
                run.font.color.rgb = RGBColor.from_string(text_color.lstrip("#"))

        footer = slide.shapes.add_textbox(Inches(11.6), Inches(7.0), Inches(1.6), Inches(0.4))
        run = footer.text_frame.paragraphs[0].add_run()
        run.text = f"{slide_data['index'] + 1} / {total}"
        run.font.size = Pt(12)
        run.font.color.rgb = RGBColor.from_string("8A93A6")
        flattened_all.extend(f"slide {slide_data['index'] + 1}: {item}" for item in slide_data["flattened"])

    prs.save(target)
    report = {
        "file": str(target),
        "slides": total,
        "editable_elements": sum(2 + len(s["bullets"]) for s in slides),
        "flattened_elements": flattened_all,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }
    return report


# ---------------------------------------------------------------- 设计系统产物的幻灯片清单
# 上面的「受控映射」只读 h1/h2 与 p/li。设计系统（gallery_kit）的数字卡、要点卡、
# 时间轴用的是 div / b / span / small——照那套读法，「几个数字」那一页导出后只剩标题，
# 12 小时、199 元全丢。这里按标记结构把每页的文字读全：一张卡并成一行，装饰不进清单。

_VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
_INLINE_TAGS = frozenset("a b strong i em small span u s sub sup code mark abbr time bdi bdo".split())
_SKIP_TAGS = frozenset({"script", "style", "svg", "noscript", "template", "head", "title"})
# 紧贴前一个片段、不加分隔的行内标签：数字和单位（12<small>小时</small>）是一句话
_STICKY_TAGS = frozenset({"small", "sub", "sup"})


class _Node:
    __slots__ = ("tag", "attrs", "classes", "children")

    def __init__(self, tag: str, attrs: dict) -> None:
        self.tag, self.attrs, self.children = tag, attrs, []
        self.classes = frozenset((attrs.get("class") or "").split())


class _TreeBuilder(_HTMLParser):
    """够用的 DOM：设计系统的标记是良构的（每个标签都显式闭合），不需要纠错。"""

    def __init__(self, html_text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#root", {})
        self._stack = [self.root]
        self.feed(html_text)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, dict(attrs))
        self._stack[-1].children.append(node)
        if tag not in _VOID_TAGS:
            self._stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self._stack[-1].children.append(_Node(tag, dict(attrs)))

    def handle_endtag(self, tag):
        for depth in range(len(self._stack) - 1, 0, -1):
            if self._stack[depth].tag == tag:
                del self._stack[depth:]
                break

    def handle_data(self, data):
        self._stack[-1].children.append(data)


def _soft(node: Any) -> list[tuple[str, str]] | None:
    """元素里只有行内内容 → (文字, 来源标签) 片段；有块级子元素 → None。"""
    from . import gallery_kit
    out: list[tuple[str, str]] = []
    for child in node.children:
        if isinstance(child, str):
            out.append((child, ""))
        elif child.tag in _SKIP_TAGS or child.classes & gallery_kit.PPTX_DECO:
            continue
        elif child.tag == "br":
            out.append(("\n", "br"))
        elif child.tag in _INLINE_TAGS and not child.classes & gallery_kit.PPTX_ITEM:
            sub = _soft(child)
            if sub is None:
                return None
            out.extend((text, tag or child.tag) for text, tag in sub)
            if "ln" in child.classes:       # 手工断行的标题：每行一个 span.ln
                out.append(("\n", "br"))
        else:
            return None
    return out


def _text_of(chunks: list[tuple[str, str]]) -> str:
    """行内片段 → 一段文字。接缝处有空白就留一个空格；单位和上下标贴着前面的片段；
    其余相邻的两个元素之间是「标签 · 说明」这种并排关系，用间隔点分开。"""
    lines = [""]
    prev_tag, prev_open = "", False
    for raw, tag in chunks:
        for n, piece_raw in enumerate(raw.split("\n")):
            if n:
                lines.append("")
                prev_tag, prev_open = "br", False
            piece = " ".join(piece_raw.split())
            if not piece:
                continue
            lead_open = bool(piece_raw[:1].isspace())
            if lines[-1]:
                if tag in _STICKY_TAGS or prev_tag in _STICKY_TAGS:
                    pass
                elif prev_open or lead_open:
                    lines[-1] += " "
                else:
                    lines[-1] += " · "
            lines[-1] += piece
            prev_tag, prev_open = tag, bool(piece_raw[-1:].isspace())
    return "\n".join(lines)


def _lines_of(node: Any, out: list[tuple[str, Any]]) -> None:
    """按阅读顺序产出条目：("text", 文字, 来源元素) 或 ("table", 表头, 数据行, 来源元素)。"""
    from . import gallery_kit
    loose: list[tuple[str, str]] = []

    def flush() -> None:
        text = _text_of(loose) if loose else ""
        loose.clear()
        for line in text.split("\n"):
            if line:
                out.append(("text", line, node))

    for child in node.children:
        if isinstance(child, str):
            if child.strip():
                loose.append((child, ""))
            continue
        if child.tag in _SKIP_TAGS or child.classes & gallery_kit.PPTX_DECO:
            continue
        soft = _soft(child)
        if soft is not None:
            if child.tag in _INLINE_TAGS and not child.classes & gallery_kit.PPTX_ITEM:
                loose.extend(soft)
                continue
            flush()
            for line in _text_of(soft).split("\n"):
                if line:
                    out.append(("text", line, child))
            continue
        flush()
        if child.tag == "table":
            headers, rows = _table_of(child)
            if headers or rows:
                out.append(("table", headers, rows, child))
            continue
        is_item = bool(child.classes & gallery_kit.PPTX_ITEM and "plan" not in child.classes)
        if is_item:
            inner: list[tuple[str, Any]] = []
            _lines_of(child, inner)
            if inner:
                out.append(("text", " · ".join(entry[1] for entry in inner), child))
        else:
            _lines_of(child, out)
    flush()


def _table_of(node: Any) -> tuple[list[str], list[list[str]]]:
    """设计系统的表格：<th> 是表头，其余 <tr> 是数据行。"""
    headers: list[str] = []
    rows: list[list[str]] = []
    for tr in _descendants(node, "tr"):
        cells = [(cell.tag, _text_of(_soft(cell) or [])) for cell in tr.children
                 if isinstance(cell, _Node) and cell.tag in ("td", "th")]
        if any(tag == "th" for tag, _ in cells):
            headers = [text for _, text in cells]
        elif cells:
            rows.append([text for _, text in cells])
    return headers, rows


def _descendants(node: Any, tag: str) -> list[Any]:
    if isinstance(node, str):
        return []
    out = [child for child in node.children if isinstance(child, _Node) and child.tag == tag]
    for child in node.children:
        out.extend(_descendants(child, tag))
    return out


def kit_outline(html_text: str) -> list[dict[str, Any]]:
    """设计系统产物的每页提纲：[{index, deep, entries}]。

    entry 是 ("text", 文字, 来源元素) 或 ("table", 表头, 数据行, 来源元素)。PPT 桥接与
    Word 桥接共用这一份读法——两边对同一页读出同样的文字。
    """
    root = _TreeBuilder(html_text).root
    outline: list[dict[str, Any]] = []

    def sections(node: Any):
        if isinstance(node, str):
            return
        if node.tag == "section" and "slide" in node.classes:
            yield node
        for child in node.children:
            yield from sections(child)

    for index, section in enumerate(sections(root)):
        entries: list[tuple[Any, ...]] = []
        _lines_of(section, entries)
        outline.append({"index": index, "deep": "deep" in section.classes, "entries": entries,
                        "section": section})
    return outline


def _count_tags(node: Any, tags: tuple[str, ...]) -> int:
    if isinstance(node, str):
        return 0
    return (1 if node.tag in tags else 0) + sum(_count_tags(child, tags) for child in node.children)


def _hex6(value: str) -> str | None:
    match = re.fullmatch(r"#([0-9a-fA-F]{6})", (value or "").strip())
    return "#" + match.group(1).upper() if match else None


def _kit_slides(html_text: str) -> list[dict[str, Any]]:
    var = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;}]+)", html_text))
    base_bg = _hex6(var.get("--fox-bg", "")) or "#FFFFFF"
    base_fg = _hex6(var.get("--fox-text", "")) or "#111111"
    slides: list[dict[str, Any]] = []

    for page in kit_outline(html_text):
        entries = [entry for entry in page["entries"] if entry[0] == "text" or entry[1] or entry[2]]
        texts = [entry[1] if entry[0] == "text" else "" for entry in entries]
        title_at = next((i for i, entry in enumerate(entries)
                         if entry[0] == "text" and getattr(entry[2], "tag", "") == "h1"), None)
        lead_at = next((i for i, entry in enumerate(entries) if entry[0] == "text" and title_at is not None
                        and i > title_at and "lead" in getattr(entry[2], "classes", ())), None)
        if title_at is None:
            first = next((i for i, entry in enumerate(entries) if entry[0] == "text"), None)
            title, title_at = (texts[first] if first is not None else f"第 {page['index'] + 1} 页"), first
        else:
            title = texts[title_at]
        subtitle = texts[lead_at] if lead_at is not None else ""
        bullets = [entry[1] for i, entry in enumerate(entries)
                   if entry[0] == "text" and i not in (title_at, lead_at)]
        tables = [(entry[1], entry[2]) for entry in entries if entry[0] == "table"]
        section = page["section"]
        deep = page["deep"]
        background = (_hex6(var.get("--x-deep", "")) if deep else None) or base_bg
        text_color = (_hex6(var.get("--x-deep-fg", "")) if deep else None) or base_fg
        flattened = [f"{tag}×{_count_tags(section, (tag,))}" for tag in FLATTEN_TAGS
                     if _count_tags(section, (tag,))]
        slides.append({
            "index": page["index"],
            "title": title[:120],
            "subtitle": subtitle[:120],
            "bullets": bullets[:40],
            "tables": tables[:2],
            "background": background,
            "text_color": text_color,
            "dark_background": _luminance(background) < 0.45,
            "flattened": flattened,
        })
    return slides


# ---------------------------------------------------------------- slide text editing (S13U-a)


class _TextNodeMapper(_HTMLParser):
    """Map every visible text node to its exact char span, per slide.

    v0.8.8 起恒收集全部分区外文本（span.slide=-1 标记孤儿）；每个 span
    带全序列稳定 node id——iter_text_nodes（点选即改）与 iter_slide_texts
    （deck 清单）对同一 HTML 给出同一套编号，apply_text_edits 按 id 匹配。
    SKIP 里 title 与前端 walker（body 起步）对齐，head 文本不参与编辑。"""

    SKIP = {"script", "style", "title"}

    def __init__(self, html_text: str):
        super().__init__(convert_charrefs=False)
        self._raw = html_text
        self._line_starts = [0]
        for line in html_text.splitlines(keepends=True):
            self._line_starts.append(self._line_starts[-1] + len(line))
        self.slide = -1
        self.skipping = 0
        self.spans: list[dict] = []
        # 实体缓冲：&nbsp; 等会把一个 DOM 文本节点拆成多段 data——把相邻
        # data/实体并入同一缓冲，按原文切片成单 span，与浏览器 DOM 一一
        # 对应（点选即改的编号对齐前提）。
        self._buf_start: int | None = None
        self._buf_raw: list[str] = []
        self._buf_visible: list[str] = []

    def _offset(self) -> int:
        line, col = self.getpos()
        return self._line_starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        self._flush()   # 标签边界 = DOM 文本节点边界：缓冲只收相邻文本/实体
        if tag in self.SKIP:
            self.skipping += 1
        elif tag == "section" and any(name == "class" and "slide" in (value or "")
                                      for name, value in attrs):
            self.slide += 1

    def handle_endtag(self, tag):
        self._flush()
        if tag in self.SKIP and self.skipping:
            self.skipping -= 1

    def handle_data(self, data):
        if self.skipping:
            return
        self._feed(data, data)

    def handle_entityref(self, name):
        if self.skipping:
            return
        self._feed(f"&{name};", html_mod.unescape(f"&{name};"))

    def handle_charref(self, name):
        if self.skipping:
            return
        self._feed(f"&#{name};", html_mod.unescape(f"&#{name};"))

    def _feed(self, raw: str, visible: str) -> None:
        if self._buf_start is None:
            self._buf_start = self._offset()
        self._buf_raw.append(raw)
        self._buf_visible.append(visible)

    def _flush(self) -> None:
        if self._buf_start is None:
            return
        start = self._buf_start
        raw = "".join(self._buf_raw)
        visible = "".join(self._buf_visible)
        self._buf_start, self._buf_raw, self._buf_visible = None, [], []
        if not visible.strip():
            return
        end = start + len(raw)
        # 保守策略：原文切片与拼装结果不一致（解析位移异常）时跳过该节点
        if self._raw[start:end] != raw:
            return
        # 规范化与浏览器 DOM walker 同语义：str.split() 与 JS 的 \s 一样
        # 把 \xa0（&nbsp; 解码产物）当作空白
        self.spans.append({
            "slide": self.slide, "node": len(self.spans),
            "start": start, "end": end,
            "raw": raw, "text": " ".join(visible.split()),
        })

    def close(self) -> None:
        super().close()
        self._flush()


def iter_text_nodes(html_text: str) -> list[dict]:
    """All visible text nodes in document order (any intent, v0.8.8):
    [{slide, node, text}] — slide=-1 outside deck sections; node is the
    stable full-sequence id, aligned with iter_slide_texts and
    apply_text_edits for the same HTML (revision lock guards staleness)."""
    mapper = _TextNodeMapper(html_text)
    mapper.feed(html_text)
    mapper.close()
    return [{"slide": span["slide"], "node": span["node"], "text": span["text"]}
            for span in mapper.spans]


def iter_slide_texts(html_text: str) -> list[dict]:
    """Group visible text nodes per slide: [{index, title, texts:[{node, text}]}]."""
    mapper = _TextNodeMapper(html_text)
    mapper.feed(html_text)
    mapper.close()
    slides: dict[int, dict] = {}
    for span in mapper.spans:
        if span["slide"] < 0:
            continue   # 分区外（页壳）文本归点选即改，不进幻灯片清单
        slide = slides.setdefault(span["slide"], {
            "index": span["slide"], "title": "", "texts": []})
        slide["texts"].append({"slide": span["slide"], "node": span["node"],
                               "text": span["text"]})
        if not slide["title"] and span["slide"] >= 0:
            slide["title"] = span["text"][:120]
    return [slides[key] for key in sorted(slides)]


def apply_text_edits(html_text: str, edits: list[dict]) -> str:
    """Replace exact text spans: edits = [{slide, node, text}]."""
    mapper = _TextNodeMapper(html_text)
    mapper.feed(html_text)
    mapper.close()
    result = html_text
    applied = 0
    for edit in sorted(edits, key=lambda item: -int(item.get("node", 0))):
        slide_index, node_index = int(edit.get("slide", -1)), int(edit.get("node", -1))
        new_text = str(edit.get("text") or "")
        matching = [span for span in mapper.spans
                    if span["slide"] == slide_index and span["node"] == node_index]
        if not matching:
            continue
        span = matching[0]
        start, end = span["start"], span["end"]
        if result[start:end] != span["raw"]:
            continue
        result = result[:start] + new_text + result[end:]
        applied += 1
    if not applied:
        raise RuntimeError("没有任何文本节点被更新（可能页面已变化），请刷新后重试")
    return result
