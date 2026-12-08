"""_pages.py · 六类产物共用的页面引擎

「看中哪页，产物里就是那一页」在这里落地。每一类产物（发布会、官网、看板、海报、文档、
架构文档）只声明三件事：

  * 角色（hero / features / pricing …）和它的各种叫法——词汇表里的 id、画廊页面的 id、
    拖拽用的 block_id 都指向同一个角色；
  * 这个角色从用户给的内容里取什么（内容包：标题、要点、数字、段落、表格……）；
  * 没有内容时提示版写什么。

版式怎么装内容是共用的：同一套版式函数吃内容包。所以画廊里的任一页（版式 + 深色 +
背景装饰，见 recipes.json）都能装进任何一类产物的内容。

四条规矩（generators/_content.py）在这里的落法：

  * 自动模式（没选模板也没选页）：按默认顺序出「有内容」的页，没内容的不出；
  * 选了模板或页面：选了几页就出几页，一页都不丢。同一个角色选了两页时，后一页先用
    它自己的内容（brief.content.pages[页 id]，工作台区块节点上写的那一段），再拿一块
    导入的素材，都没有才出「【待补充】」提示版；
  * 导入的素材一块一页。选了正文类的页，素材就装进那一页——版式、深色、背景都是所选的；
    多出来的接在后面沿用同一版式，一页都没装上就接在结尾页之前；
  * 所选版式装不下手里的内容时（选了数字页却没有数字），退到同一角色认的、装得下的
    版式——装饰与深色照旧带过来。

工作台「基础内容区块」的十二个 id（hero / feats / pricing …）在任何一类产物里都要有页接得住：
每类产物只声明哪几个落到自己的角色上，其余的落到同名的通用角色（GENERIC_ROLES）。

页面 id 是契约：画廊页用它的页 id，拖进来的页用区块 id，素材块用它自己的 id——回写与
素材映射都靠它。

转义约定：设计系统里只有 title 的每一行是原样输出的，所以标题行都先过 kit.esc；其余
字段组件内部自己转义，传原文，别转两次。
"""
from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from .. import gallery_kit as kit
from ..generators._tokens import DEFAULT_PRESET, get_preset
from ..template_gallery import gallery_recipe
from . import _content as cx
from ._shared import brand_line

PROMPT = cx.PROMPT
Builder = Callable[[Any, dict, dict], dict]     # (Pool, 内容包, 骨架参数) → 版式的 c
Bundler = Callable[[Any, str], dict]            # (Pool, 角色) → 内容包
Check = Callable[[dict], bool]
HasContent = Callable[[str, Any], bool]         # (角色, Pool) → 这类内容给了没有

# 内容包的空底子。paras 是段落正文，items 是「标题 + 说明」的要点，dated 是带时间的条目。
EMPTY: dict[str, Any] = {
    "type": "", "kicker": None, "title": "", "lead": "", "items": [], "numbers": [], "paras": [],
    "dated": [], "table": ([], []), "plans": [], "meta": [], "actions": [], "qa": False,
    "prompt": False, "slots": [], "extra": {},
}

# 各版式要什么内容才装得下
NEEDS: dict[str, Callable[[dict], bool]] = {
    "cover": lambda B: True,
    "close": lambda B: True,
    "statement": lambda B: len(B["title"] or B["lead"]) <= 40,
    "stack": lambda B: bool(B["paras"]) or bool((B.get("extra") or {}).get("charts")),
    "tiles": lambda B: len(B["items"]) >= 2,
    "steps": lambda B: 2 <= len(B["items"]) <= 4,
    "list": lambda B: bool(B["items"]) or bool(B["numbers"]),
    "stats": lambda B: len(B["numbers"]) >= 2,
    "split": lambda B: len(B["items"]) >= 2,
    "timeline": lambda B: len(B["dated"]) >= 2,
    "table": lambda B: bool(B["table"][1]),
    "compare": lambda B: len(B["plans"]) >= 2,
    "arch": lambda B: len((B.get("extra") or {}).get("layers") or []) >= 2,
    "record": lambda B: bool((B.get("extra") or {}).get("decisions")),
    "board": lambda B: bool((B.get("extra") or {}).get("columns")),
}

# 能装下整段正文的版式：导入的素材只进这些页
PROSE = ("stack", "essay", "doc")

# 工作台「基础内容区块」的十二个 id
PRIMITIVES = ("hero", "feats", "pricing", "faq", "kpi", "chart", "table", "cover", "quote", "road", "layers", "cta")

# 结尾页 / 行动号召页上可以带的联系信息：brief 字段 → 版面上的名字
META = {"date": "日期", "time": "时间", "site": "网站", "email": "联系", "phone": "电话",
        "contact": "联系", "place": "地点", "venue": "地点", "address": "地址"}

_DATE_RE = re.compile(
    r"^(\d{4}\s*(?:年|Q[1-4]|-\d{1,2})?|\d{1,2}\s*月|第[一二三四]季度|Q[1-4]|明年|今年|下周|本月|下月)"
)
# 手写的图表数据一行一项：「周一 120」「一季度：3000 万」
_ROW_RE = re.compile(
    r"^(.+?)\s*[：:|｜]?\s*(-?\d+(?:\.\d+)?)\s*(万|亿|%|％|元|人|次|个|家|单|小时|分钟|天|周|个月|月|年)?\s*$"
)
_SCALE = {"万": 1e4, "亿": 1e8}


def _e(text: Any) -> str:
    return kit.esc(text)


def _lines(text: Any) -> list[str]:
    return [_e(line) for line in cx.split_title(text)] if text else []


def _title(text: Any, width: int, base: int, shape: dict | None = None) -> tuple[list[str], int]:
    """大标题：按文字栏的宽断行、按最长的一行定字号（见 cx.fit_title）。所选页的配方给了字号，就以它为基准。"""
    lines, size = cx.fit_title(str(text or ""), width, int((shape or {}).get("size") or base))
    return [_e(line) for line in lines], size


def _sentences(text: Any) -> tuple[str, str]:
    """一段话 → (第一句, 其余)。"""
    parts = [p.strip() for p in re.split(r"(?<=[。！？!?；;])|\n+", str(text or "")) if p.strip()]
    return (parts[0], " ".join(parts[1:])) if parts else (str(text or ""), "")


def _prose(paras: list[str]) -> str:
    """一段素材 → 居中版心里的若干 <p>。很短的字放大。"""
    paras = [p for p in paras if p and p.strip()]
    short = " short" if sum(len(line) for line in paras) < 90 else ""
    return f'<div class="prose{short}">' + "".join(f"<p>{_e(line)}</p>" for line in paras) + "</div>"


def _hint(text: str) -> str:
    return f'<div class="prose"><p class="hint">{_e(text)}</p></div>'


def _body_after_title(text: str, title: str) -> list[str]:
    """首句已经做了标题：正文从它后面开始。"""
    body = str(text or "").strip()
    if title and body.startswith(title):
        body = body[len(title):].lstrip("，,。；;：:、 \n")
    return cx.paragraphs_of(body, 400)


def _titled(text: str, label: str, explicit: str = "") -> tuple[str, str, list[str]]:
    """一段话 → (标题, 引言, 正文段落)，同一句话不印两遍，也不丢。

    首句后面还有话：首句做标题和引言，其余按段落（段落版式里引言不再重复，见 _lead_once）。
    只有一句：标题用角色通名，这一句同时给引言和正文——陈述版式只印引言，段落版式只印正文，
    两边给同一份话，哪一种版式都不会只剩一个标题。"""
    text = str(text or "").strip()
    if not text:
        return "", "", []
    paras = cx.paragraphs_of(text, 400)
    if explicit:
        return explicit, "", paras
    first, rest = _sentences(text)
    if rest or len(paras) > 1:
        return first, rest, _body_after_title(text, first)
    return label, " ".join(text.split()), paras


def _lead_once(lead: str, paras: list[str]) -> str:
    """引言已经写在正文里时，段落版式不再单独印一遍引言。"""
    lead = (lead or "").strip()
    if lead and any(lead in para for para in paras):
        return ""
    return lead


def _window(pool: Any, numbers: list, rows: list[str] | None = None) -> str:
    """产品假窗：里面摆的是用户的数字或要点——窗只是摆法，内容全是用户给的。"""
    main = ""
    if numbers:
        main += kit.ui_kpis([(label, f"{v}{u}", "", True) for v, u, label in numbers[:3]])
    elif rows:
        main += kit.ui_panel("要点", str(len(rows)),
                             '<div class="rows">' + "".join(f"<div>{_e(c)}</div>" for c in rows) + "</div>")
    if not main:
        return ""
    return (f'<div style="width:min(540px,100%)">'
            f'{kit.ui_shell(f"{pool.name} · 数据", pool.name[:2], ["概览"], 0, main)}</div>')


def _meta_of(pool: Any) -> list[tuple[str, str]]:
    return [(label, pool.copy(key)) for key, label in META.items() if pool.copy(key)]


def _actions(pool: Any, B: dict) -> list[tuple[str, str]]:
    if B["actions"]:
        return list(B["actions"])
    return [(pool.copy("cta"), "")] if pool.copy("cta") else []


_CN = "一二三四五六七八九十"


def _ordinal(i: int) -> str:
    return _CN[i] if i < len(_CN) else str(i + 1)


def _slots(B: dict, n: int, default: str) -> list[str]:
    """提示版的占位标题。用中文数字编号：成品里不该出现用户没给的阿拉伯数字。"""
    def name(i: int) -> str:
        return f"第{_ordinal(i)}{default}"
    slots = B["slots"] or [name(i) for i in range(n)]
    return [PROMPT + (slots[i] if i < len(slots) else name(i)) for i in range(n)]


# ---------------------------------------------------------------- 几类产物都要用的内容读法
def dated_of(lines: Iterable[str]) -> list[tuple[str, str, str]]:
    """一行一个节点 → (时间, 标题, 说明)。没写时间的按先后记作第几步。"""
    out = []
    for i, line in enumerate(lines):
        match = _DATE_RE.match(line)
        if match:
            out.append((match.group(1), line[match.end():].strip(" ，,：:") or line, ""))
        else:
            title, rest = _sentences(line)
            out.append((f"第{_ordinal(i)}步", title, rest))
    return out


def layers_of(pool: Any) -> list[tuple[str, str]]:
    """架构分层：[{name, note}]，或一层一行「层名。职责说明」。"""
    raw = pool.structured("layers", "architecture") or pool.copy("layers")
    if isinstance(raw, str):
        raw = cx.lines_of(raw, 6)
    if not isinstance(raw, (list, tuple)):
        return []
    out = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            name, note = _sentences(item)
            out.append((name, note))
        elif isinstance(item, dict) and (item.get("name") or item.get("title")):
            out.append((str(item.get("name") or item.get("title")),
                        " ".join(cx.paragraphs_of(item.get("note") or item.get("desc") or item.get("text"))[:2])[:80]))
    return out[:6]


def flow_of(pool: Any) -> list[str]:
    """流程：[名称]，或一行一步的文字。"""
    raw = pool.structured("flow", "steps") or pool.copy("flow")
    if isinstance(raw, (list, tuple)):
        return [str(item.get("name") or item.get("title") if isinstance(item, dict) else item).strip()
                for item in raw if str(item).strip()][:6]
    return cx.lines_of(raw, 6)


def charts_of(pool: Any) -> list[dict]:
    """图表序列：[{title, values: [数], labels: [名]}]。数值不是数就不要——画不出来的图不画。"""
    raw = pool.structured("charts", "series")
    rows = raw if isinstance(raw, list) else [raw] if isinstance(raw, dict) else []
    out = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        try:
            values = [float(v) for v in (item.get("values") or item.get("data") or [])][:12]
        except (TypeError, ValueError):
            continue
        if len(values) >= 2:
            out.append({"title": str(item.get("title") or ""),
                        "labels": [str(x) for x in (item.get("labels") or [])][:len(values)], "values": values})
    return out[:2]


def series_of(text: Any) -> list[dict]:
    """手写的图表数据：「周一 120」「一季度：3000 万」一行一项 → 一个序列。两行起才成图。"""
    rows = []
    for line in cx.lines_of(text, 12):
        match = _ROW_RE.match(line.strip())
        if match and match.group(1).strip():
            rows.append((match.group(1).strip(), float(match.group(2)) * _SCALE.get(match.group(3) or "", 1)))
    if len(rows) < 2:
        return []
    return [{"title": "", "labels": [name for name, _ in rows], "values": [value for _, value in rows]}]


def _charts_body(charts: list[dict]) -> str:
    """用户给的序列画成柱状图，一块图一张卡。"""
    charts = charts[:2]
    tall = 240 if len(charts) == 1 else 150
    cols = f' style="grid-template-columns:repeat({len(charts)},minmax(0,1fr))"' if len(charts) > 1 else ""
    return f'<div class="panels"{cols}>' + "".join(
        (f'<div class="card panel">' + (f'<h3>{_e(chart["title"])}</h3>' if chart["title"] else "")
         + f'<div class="fit">{kit.bars(chart["values"], chart["labels"], height=tall, show_values=True)}</div></div>')
        for chart in charts) + "</div>"


# ---------------------------------------------------------------- 通用的版式函数
def b_cover(pool: Any, B: dict, shape: dict) -> dict:
    # 文字栏有多宽：带假窗时是左栏（约 660px），不带时是整行让出右侧 300px（约 826px）
    visual = B["extra"].get("visual")
    title, size = _title(B["title"] or pool.cover, 660 if visual else 826, 80 if visual else 96, shape)
    c = {"kicker": B["kicker"] if B["kicker"] is not None else brand_line(pool.brand, B["type"]),
         "title": title or [_e(pool.name)], "lead": B["lead"] or " · ".join(pool.chips[:4]), "size": size}
    actions = _actions(pool, B)
    if actions:
        c["actions"] = actions
    if visual:
        c["visual"] = visual
    return c


def b_statement(pool: Any, B: dict, shape: dict) -> dict:
    title, lead = B["title"], B["lead"]
    if not title and lead:
        title, lead = lead, ""
    lines, size = _title(title, 1080, 100 if shape.get("xl") else 84, shape)
    c = {"title": lines, "lead": lead, "size": size}
    if shape.get("xl"):
        c["xl"] = True
    return c


def b_stack(pool: Any, B: dict, shape: dict) -> dict:
    if B["prompt"]:
        return {"title": _e(B["title"]), "lead": "", "body_cls": "fill", "body": _hint(B["lead"])}
    charts = (B["extra"].get("charts") or []) if B.get("extra") else []
    paras = list(B["paras"])
    title, lead = B["title"], B["lead"]
    if not title and paras:
        title, paras = paras[0], paras[1:]
    if not paras and not charts and lead:
        paras, lead = [lead], ""       # 只有引言没有正文：引言就当正文，别留一页空版心
    body = _prose(paras) if paras else (_charts_body(charts) if charts else "")
    return {"title": _e(title), "lead": _lead_once(lead, paras), "body_cls": "fill", "body": body}


def b_tiles(pool: Any, B: dict, shape: dict) -> dict:
    if B["prompt"]:
        items = [(t, "") for t in _slots(B, 3, "条")]
        return {"title": _e(B["title"]), "lead": B["lead"], "cols": 3, "cls": "terse",
                "tiles": [(t, x, None, f"{i + 1:02d}") for i, (t, x) in enumerate(items)]}
    items = [(t, x) for t, x in B["items"] if t][:6]
    # 列数让最后一行不落单：三条三列，四条两列，五条三列（3 + 2），六条三列
    cols_by_count = {1: 1, 2: 2, 3: 3, 4: 2, 5: 3, 6: 3}
    return {"title": _e(B["title"]), "lead": B["lead"], "cols": cols_by_count.get(len(items), 3),
            "cls": "terse" if not any(x for _, x in items) else "",
            "tiles": [(t, x, None, f"{i + 1:02d}") for i, (t, x) in enumerate(items)]}


def b_steps(pool: Any, B: dict, shape: dict) -> dict:
    items = [(t, "") for t in _slots(B, 3, "步")] if B["prompt"] else list(B["items"])
    return {"title": _e(B["title"]), "lead": B["lead"], "steps": [(t, x, "") for t, x in items[:4]]}


def b_list(pool: Any, B: dict, shape: dict) -> dict:
    c: dict[str, Any] = {"title": _e(B["title"]), "lead": B["lead"]}
    if B["prompt"]:
        items = [(t, hint) for t, hint in zip(_slots(B, 3, "条"), [B["lead"]] * 3)]
    elif B["qa"]:
        c["side"] = True       # 问答式：问在左、答在右，不叠放
        items = list(B["items"])
    elif B["items"]:
        items = list(B["items"])
    else:
        items = [(f"{v}{u}", label) for v, u, label in B["numbers"]]
    numbered = not B["qa"]
    c["items"] = [(f"{i + 1:02d}" if numbered else "", t, x, "") for i, (t, x) in enumerate(items[:8])]
    if len(c["items"]) <= 2:
        c["cls"] = " few"
    return c


def b_stats(pool: Any, B: dict, shape: dict) -> dict:
    if B["prompt"]:
        return {"title": _e(B["title"]), "lead": B["lead"],
                "stats": [("—", "", w, None, None, "") for w in _slots(B, 3, "个数字")], "cls": "plain"}
    return {"title": _e(B["title"]), "lead": B["lead"],
            "stats": [(v, u, label, None, None, "") for v, u, label in B["numbers"][:4]], "cls": "plain"}


def b_split(pool: Any, B: dict, shape: dict) -> dict:
    """分栏：左边是要点清单，右边是用户的数字——两边内容不同，不把同四条印两遍。"""
    if B["prompt"]:
        items = [(t, "") for t in _slots(B, 3, "条")]
        return {"title": _e(B["title"]), "text": B["lead"], "points": [("check", t, x) for t, x in items],
                "visual": "", "rev": bool(shape.get("rev"))}
    items = list(B["items"])
    return {"title": _e(B["title"]), "text": B["lead"], "points": [("check", t, x) for t, x in items],
            "visual": _window(pool, B["numbers"][:3], [t for t, _ in items] if not B["numbers"] else None),
            "rev": bool(shape.get("rev"))}


def b_timeline(pool: Any, B: dict, shape: dict) -> dict:
    if B["prompt"]:
        slots = _slots(B, 3, "个节点")
        return {"title": _e(B["title"]), "lead": B["lead"],
                "items": [(when, "", "", i == len(slots) - 1) for i, when in enumerate(slots)]}
    items = []
    for i, (when, title, text) in enumerate(B["dated"]):
        items.append((when or f"第{_ordinal(i)}步", title, text, i < len(B["dated"]) - 1))
    return {"title": _e(B["title"]), "lead": B["lead"], "items": items}


def b_close(pool: Any, B: dict, shape: dict) -> dict:
    title_text = B["title"] or pool.tagline or "谢谢"
    title, size = _title(title_text, 896, 80, shape)
    c = {"kicker": B["kicker"] if B["kicker"] is not None else pool.brand, "title": title, "size": size,
         # 署名已经做了标题时不再拿它当副标题
         "lead": B["lead"] or (pool.tagline if pool.tagline != title_text else "")}
    actions = _actions(pool, B)
    if actions:
        c["actions"] = actions
    meta = B["meta"] or _meta_of(pool)
    if meta:
        c["meta"] = meta
    return c


def b_table(pool: Any, B: dict, shape: dict) -> dict:
    if B["prompt"]:
        headers, rows = [_e(PROMPT + "列名")] * 3, [[PROMPT + "一行数据", "", ""]]
    else:
        headers, rows = B["table"]
    return {"title": _e(B["title"]), "lead": B["lead"], "headers": headers, "rows": rows,
            "hi": B["extra"].get("hi")}


def b_compare(pool: Any, B: dict, shape: dict) -> dict:
    if B["prompt"]:
        plans = [(PROMPT + "方案名", "—", "", [PROMPT + "这个方案包含什么"], "", "")] * 3
    else:
        plans = list(B["plans"])
    return {"title": _e(B["title"]), "lead": B["lead"], "plans": plans}


def b_showcase(pool: Any, B: dict, shape: dict) -> dict:
    """演示页：把用户的数字和要点装进一个产品假窗——数字是用户给的，窗只是摆法。"""
    return {"title": _e(B["title"]), "lead": B["lead"], "center": bool(shape.get("center")),
            "visual": _window(pool, B["numbers"][:3], [t for t, _ in B["items"]]),
            "floats": [("tl", f"{v}{u}", label) for v, u, label in B["numbers"][:1]]}


_ICONS = ("layers", "box", "cpu", "shield", "link", "globe", "code", "grid")


def b_arch(pool: Any, B: dict, shape: dict) -> dict:
    """架构分层：左边自上而下的层与数据流，右边是说明。"""
    extra = B["extra"]
    layers = [(name, note, _ICONS[i % len(_ICONS)]) for i, (name, note) in enumerate(extra.get("layers") or [])]
    return {"layers": layers, "flow": list(extra.get("flow") or []), "title": _lines(B["title"]),
            "text": B["lead"], "points": [("check", t, x) for t, x in B["items"]]}


GENERIC: dict[str, Builder] = {
    "cover": b_cover, "statement": b_statement, "stack": b_stack, "tiles": b_tiles, "steps": b_steps,
    "list": b_list, "stats": b_stats, "split": b_split, "timeline": b_timeline, "close": b_close,
    "table": b_table, "compare": b_compare, "showcase": b_showcase, "arch": b_arch,
}


# ---------------------------------------------------------------- 通用角色：基础内容区块
@dataclass(frozen=True)
class Role:
    """一类产物自己没声明、但别名指到的角色：版式、内容包、提示语都在这儿。

    has_content 为 None 表示不看内容——封面、结尾这类永远出。"""
    layout: str
    accepts: tuple[str, ...]
    label: str
    bundle: Bundler
    has_content: HasContent | None
    prompt: tuple[str, str]


def _role_lines(pool: Any, *keys: str) -> list[str]:
    return pool.lines(*keys, limit=8)


def _b_hero(pool: Any, role: str) -> dict:
    return {"title": pool.cover, "lead": pool.copy("subheadline", "hero_sub", "summary")}


def _b_feats(pool: Any, role: str) -> dict:
    return {"title": pool.copy("features_title") or "特性", "lead": pool.copy("features_sub"),
            "items": [(chip, "") for chip in pool.chips[:6]]}


def _b_pricing(pool: Any, role: str) -> dict:
    return {"title": pool.copy("pricing_title") or "定价", "lead": pool.copy("pricing_sub"),
            "plans": pool.plans(), "numbers": pool.prices[:4]}


def _b_faq(pool: Any, role: str) -> dict:
    return {"title": pool.copy("faq_title") or "常见问题", "lead": pool.copy("faq_sub"),
            "items": pool.faq() or [(line, "") for line in pool.lines("faq")], "qa": True}


def _b_kpi(pool: Any, role: str) -> dict:
    return {"title": pool.copy("metrics_title") or "指标", "lead": pool.copy("metrics_sub"),
            "numbers": pool.numbers[:4]}


def _b_chart(pool: Any, role: str) -> dict:
    return {"title": pool.copy("chart_title") or "图表", "lead": pool.copy("chart_sub"),
            "extra": {"charts": charts_of(pool) or series_of(pool.copy("chart"))}}


def _b_quote(pool: Any, role: str) -> dict:
    text = pool.copy("quote", "slogan", "tagline", "motto")
    return {"title": text, "xl": len(text) <= 16}


def _b_road(pool: Any, role: str) -> dict:
    lines = _role_lines(pool, "road", "roadmap", "milestones", "plan")
    return {"title": pool.copy("roadmap_title") or "路线图", "lead": pool.copy("roadmap_sub"),
            "dated": dated_of(lines), "items": [_sentences(line) for line in lines]}


def _b_layers(pool: Any, role: str) -> dict:
    return {"title": pool.copy("architecture_title") or "架构分层", "lead": pool.copy("architecture_sub"),
            "items": layers_of(pool), "extra": {"layers": layers_of(pool), "flow": flow_of(pool)}}


def _b_table(pool: Any, role: str) -> dict:
    headers, rows = pool.table("表格", "清单", "明细", "计划", "里程碑")
    return {"title": pool.copy("table_title") or "表格", "lead": pool.copy("table_sub"),
            "table": (headers, rows), "items": [(" · ".join(row), "") for row in rows]}


def _b_cta(pool: Any, role: str) -> dict:
    return {"title": pool.copy("cta_title", "cta_heading") or pool.tagline,
            "lead": pool.copy("cta_sub", "cta_subheadline", "cta_text") or pool.copy("cta")}


GENERIC_ROLES: dict[str, Role] = {
    "hero": Role("cover", ("cover", "statement"), "主视觉", _b_hero, None, ("主视觉", "写下标题和一句副标题。")),
    "cover": Role("cover", ("cover", "statement"), "封面", _b_hero, None, ("封面", "写下标题和一句副标题。")),
    "feats": Role("tiles", ("tiles", "list", "steps"), "特性", _b_feats,
                  lambda pool: bool(pool.chips), ("特性", "每个特性一张卡：一句标题，一句说明。")),
    "pricing": Role("compare", ("compare", "stats", "list"), "定价", _b_pricing,
                    lambda pool: bool(pool.plans() or pool.prices),
                    ("定价", "写下每个方案的名字、价格和包含的内容。")),
    "faq": Role("list", ("list",), "常见问题", _b_faq,
                lambda pool: bool(pool.faq() or pool.copy("faq")),
                ("常见问题", "一行一个问题：先写问题，问号后面写回答。")),
    "kpi": Role("stats", ("stats", "list"), "指标", _b_kpi,
                lambda pool: bool(pool.numbers), ("指标", "写下最能说明情况的两三个数字，带上单位。")),
    "chart": Role("stack", ("stack",), "图表", _b_chart,
                  lambda pool: bool(charts_of(pool) or series_of(pool.copy("chart"))),
                  ("图表", "一行一项，先写名字再写数值。")),
    "quote": Role("statement", ("statement",), "一句话", _b_quote,
                  lambda pool: bool(pool.copy("quote", "slogan", "tagline", "motto")),
                  ("一句话", "写下想让大家记住的那一句话。")),
    "road": Role("timeline", ("timeline", "list"), "路线图", _b_road,
                 lambda pool: len(_role_lines(pool, "road", "roadmap", "milestones", "plan")) >= 2,
                 ("路线图", "一行一个节点，先写时间再写事项。")),
    "layers": Role("arch", ("arch", "list", "stack"), "架构分层", _b_layers,
                   lambda pool: len(layers_of(pool)) >= 2, ("架构分层", "一层一行：层名，加一句职责说明。")),
    "table": Role("table", ("table", "list"), "表格", _b_table,
                  lambda pool: bool(pool.table("表格", "清单", "明细", "计划", "里程碑")[1]),
                  ("表格", "写上表头和每一行数据，一行一条，列与列用「｜」隔开。")),
    "cta": Role("close", ("close", "statement"), "行动", _b_cta, None, ("行动", "写下希望大家做什么、怎么联系。")),
}


def primitive_aliases(**native: str) -> dict[str, str]:
    """基础内容区块怎么接：写了的落到这类产物自己的角色，其余的落到同名的通用角色。"""
    return {pid: native.get(pid, pid) for pid in PRIMITIVES}


# ---------------------------------------------------------------- 导入素材的分块
def _height(paras: list[str]) -> float:
    """一段正文在版心里大概多高（px）：每行约 37 个字、行高 38.5、段间距 14。"""
    return sum(38.5 * max(1, -(-len(para) // 37)) + 14 for para in paras)


def _chunk(paras: list[str], limit: float = 540) -> list[list[str]]:
    """按版心高度把段落分成一页一页；单段太长按句子再切。导入的长文一页放不下就续页。"""
    groups: list[list[str]] = []
    current: list[str] = []
    for para in paras:
        pieces = [para]
        if _height([para]) > limit:
            sentences = [s for s in re.split(r"(?<=[。！？!?])", para) if s.strip()]
            pieces, hold = [], ""
            for sentence in sentences:
                if hold and _height([hold + sentence]) > limit:
                    pieces.append(hold)
                    hold = ""
                hold += sentence
            if hold:
                pieces.append(hold)
        for piece in pieces:
            if current and _height(current + [piece]) > limit:
                groups.append(current)
                current = []
            current.append(piece)
    if current:
        groups.append(current)
    return groups or [[]]


def _section_row(sec: dict, index: int, style: dict) -> dict:
    """一块素材 → 一页。标题就是正文的开头时只印一遍；页面 id 用素材块自己的 id。"""
    heading = " ".join(str(sec.get("heading") or "").split())
    content = str(sec.get("content") or "").strip()
    if heading and content.startswith(heading):
        content = content[len(heading):].lstrip("，,。；;：:、 \n")
    paras = cx.paragraphs_of(content, 400)
    title, body = (heading, paras) if heading else ((paras[0], paras[1:]) if paras else ("", []))
    return {"id": str(sec.get("id") or f"section-{index}"), "role": "", "prompted": False,
            "layout": style.get("layout") or "stack", "deep": bool(style.get("deep")),
            "bg": style.get("bg", ""), "shape": {}, "label": "", "nav": title,
            "B": {**EMPTY, "title": title, "paras": body, "lead": ""}}


# ---------------------------------------------------------------- 页面计划
@dataclass
class Step:
    role: str
    key: str            # 页 id：画廊页 id 或区块 id
    rp: dict            # 所选画廊页的配方（版式 / 深色 / 背景），没选就是空


@dataclass
class Plan:
    steps: list[Step]
    explicit: bool
    unknown: list[str]  # 选了、但这类产物没人接的 id


@dataclass
class Spec:
    """一类产物的声明。见模块开头。"""
    intent: str
    vocabulary: list[str]
    aliases: dict[str, str]
    structural: set[str]
    defaults: dict[str, str]
    accepts: dict[str, tuple[str, ...]]
    labels: dict[str, str]
    bundle: Bundler
    has_content: HasContent
    prompts: dict[str, tuple[str, str]]
    builders: dict[str, Builder] = field(default_factory=dict)
    needs: dict[str, Callable[[dict], bool]] = field(default_factory=dict)
    slots: dict[str, list[str]] = field(default_factory=dict)
    mode: str = "deck"
    first: str = ""
    last: str = ""
    # 必出页却什么都没给时（看板一个数字都没有）：(角色, 内容包) → 这一页是不是空的。空的按提示版出
    blank: Callable[[str, dict], bool] | None = None
    # 别名指到、但这类产物自己没声明的角色（基础内容区块），由通用角色表接
    generic: dict[str, Role] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        for role in set(self.aliases.values()):
            if role in self.defaults:
                continue
            if role not in GENERIC_ROLES:
                raise ValueError(f"{self.intent}: 别名指向了没人接的角色 {role!r}")
            self.generic[role] = GENERIC_ROLES[role]

    @property
    def roles(self) -> list[str]:
        return list(self.vocabulary) + [role for role in self.generic if role not in self.vocabulary]

    def default_of(self, role: str) -> str:
        return self.defaults.get(role) or self.generic[role].layout

    def accepts_of(self, role: str) -> tuple[str, ...]:
        return self.accepts[role] if role in self.accepts else self.generic[role].accepts

    def label_of(self, role: str) -> str:
        return self.labels.get(role) or self.generic[role].label

    def builder(self, layout: str) -> Builder | None:
        return self.builders.get(layout) or GENERIC.get(layout)


def bundle_of(spec: Spec, pool: Any, role: str) -> dict:
    generic = spec.generic.get(role)
    return generic.bundle(pool, role) if generic is not None else spec.bundle(pool, role)


def _has_shared(spec: Spec, role: str, pool: Any) -> bool:
    """这类产物的角色共用内容给了没有（不看这一页自己写的那一段）。"""
    generic = spec.generic.get(role)
    if generic is not None:
        return True if generic.has_content is None else bool(generic.has_content(pool))
    return role in spec.structural or bool(spec.has_content(role, pool))


def _fits(spec: Spec, layout: str, B: dict) -> bool:
    check = spec.needs.get(layout) or NEEDS.get(layout)
    return bool(check(B)) if check else True


def pick_layout(spec: Spec, role: str, wanted: str, B: dict, prompted: bool) -> str:
    """提示版只用默认版式；有内容时先看所选版式装不装得下，装不下退到同角色认的版式。"""
    default = spec.default_of(role)
    if prompted:
        # 空的分层图是半页空白，提示语也没处放：提示版用正文版心
        return "stack" if default == "arch" and "stack" in spec.accepts_of(role) else default
    accepts = spec.accepts_of(role)
    if wanted in accepts and _fits(spec, wanted, B):
        return wanted
    for alt in accepts:
        if _fits(spec, alt, B):
            return alt
    return default


def plan(pool: Any, spec: Spec, recipe: dict) -> Plan:
    """选了几页就是几页，不去重：同一个角色选了两页，后一页用自己的内容（见 pages_for）。"""
    recipe_pages = (recipe or {}).get("pages") or {}
    steps: list[Step] = []
    unknown: list[str] = []
    if recipe_pages and not pool.selected:
        # 整张模板：按模板自己的页面顺序
        for pid, rp in recipe_pages.items():
            role = spec.aliases.get(pid)
            if role:
                steps.append(Step(role, pid, rp))
            else:
                unknown.append(pid)
    else:
        # 工作台里点了哪几页：配方页按 block_id 对，其余的按 id 对
        block_page = {rp.get("block_id", pid): pid for pid, rp in recipe_pages.items()}
        for bid in pool.selected:
            pid = block_page.get(bid) or (bid if bid in recipe_pages else None)
            role = spec.aliases.get(pid or bid)
            if role:
                steps.append(Step(role, bid, recipe_pages.get(pid) if pid else {}))
            else:
                unknown.append(bid)
    explicit = bool(steps)
    # 选的 id 一个都不认识（老项目、别的类型的页）：当没选处理，只出有内容的页
    if not explicit:
        steps = [Step(role, role, {}) for role in spec.vocabulary]
    # 封面永远第一页、结尾永远最后一页；选了页面却没选它们时也补上
    first = [s for s in steps if s.role == spec.first]
    last = [s for s in steps if s.role == spec.last]
    steps = ((first or [Step(spec.first, spec.first, {})]) if spec.first else []) + \
        [s for s in steps if s.role not in (spec.first, spec.last)] + \
        ((last or [Step(spec.last, spec.last, {})]) if spec.last else [])
    return Plan(steps, explicit, unknown)


def prompt_bundle(spec: Spec, role: str, note: str = "") -> dict:
    generic = spec.generic.get(role)
    if generic is not None:
        label, hint = generic.prompt
    else:
        label, hint = spec.prompts.get(role, (spec.labels.get(role, "这一页"), "补上内容后再生成。"))
    return {**EMPTY, "type": cx.TYPE_LABEL.get(spec.intent, ""), "prompt": True, "title": PROMPT + label,
            "lead": hint + note, "slots": list(spec.slots.get(role) or [])}


# 同一个角色选了两页、后一页没有自己的内容时，提示语要点明它和前面那一页的关系
AGAIN_AFTER_FILLED = "这一页和前面的某一页是同一类内容，那边的已经写好了——给这一页单独写一段，或者再导入一块素材。"
AGAIN_AFTER_PENDING = "这一页和前面的某一页是同一类内容，两页要各写各的——给这一页单独写一段，或者再导入一块素材。"


def _prose_layout(spec: Spec, role: str, rp: dict) -> str | None:
    """这一页选的版式装得下整段正文时，返回那个版式；其余返回 None。"""
    wanted = rp.get("layout") or spec.default_of(role)
    return wanted if wanted in PROSE else None


def _leftover_spot(spec: Spec, steps: list[Step], before: list[int], total: int, explicit: bool) -> tuple[int, str]:
    """没装进所选页的素材接在哪、用什么版式。

    自动模式：文档正文页（doc 版式，带目录）之后，沿用那个版式；没有就接在结尾页之前。
    选了页却一页都没装上（选的都是数字页、表格页）：接在结尾页之前，用正文版心。"""
    if not explicit:
        for i in range(len(steps) - 1, -1, -1):
            if spec.default_of(steps[i].role) == "doc":
                return (before[i + 1] if i + 1 < len(before) else total), "doc"
    for i in range(len(steps) - 1, -1, -1):
        if steps[i].role == spec.last:
            return before[i], "stack"
    return total, "stack"


def _keep_own_text(takes_items: bool, lines: list[str]) -> dict:
    """这一页写了字，角色却没有字段接它：好几行就是好几条要点，一句话就当引言。不能悄悄扔掉。"""
    if not lines:
        return {}
    if len(lines) >= 2 and takes_items:
        return {"items": [(line, "") for line in lines]}
    return {"lead": "\n".join(lines)}


def pages_for(pool: Any, spec: Spec, recipe: dict) -> tuple[list[dict], dict]:
    chosen = plan(pool, spec, recipe)
    steps = chosen.steps
    forced = not steps
    if forced:
        # 一页都没有：给首页的提示版，不出空白页
        steps = [Step(spec.vocabulary[0], spec.vocabulary[0], {})]

    # 先按页面顺序把每一页的共用内容包算一遍。两件事靠它定下来：这一页有没有内容；哪些素材块
    # 被角色取用了（标题写着「定价」「背景」的那几块——内容上的是那一页，不再自己出一页）。
    # 都算完再排素材，素材才不会既上了角色页、又另起一页。
    bundles, ready, claims = [], [], []
    pool.claimed.clear()
    for step in steps:
        had = set(pool.claimed)
        bundle = {**EMPTY, **bundle_of(spec, pool, step.role)}
        bundles.append(bundle)
        ready.append(_has_shared(spec, step.role, pool) and not (spec.blank and spec.blank(step.role, bundle)))
        # 这一页的角色点名的素材（标题写着「定价」「常见问题」的那几块）：这一页真出了才算数
        claims.append(pool.claimed - had)

    queue = deque(sec for sec in pool.page_sections if id(sec) not in pool.claimed)
    rows: list[dict] = []
    skipped: list[str] = []
    prompted: list[str] = []
    shown: set[str] = set()          # 这个角色前面已经出过有内容的页
    pending: set[str] = set()        # 这个角色前面已经出过提示版
    used: set[str] = set()           # 真的拿共用内容出了页的角色
    before: list[int] = []           # 每一步处理之前已经有了几页
    after_section: int | None = None
    carry: dict = {}

    for i, step in enumerate(steps):
        before.append(len(rows))
        role, rp = step.role, step.rp
        shared = bundles[i]
        own = shared
        if pool.has_page(step.key):
            own = {**EMPTY, **bundle_of(spec, pool.page(step.key), role)}
            # 这一页写了字，可这个角色没有字段接它：不能悄悄扔掉
            if own == shared:
                own = {**shared, **_keep_own_text("items" in shared, pool.page_lines(step.key))}
        if own is not shared:
            # 这一页自己写了内容
            B = own
            shown.add(role)
        elif ready[i] and role not in shown:
            B = shared
            shown.add(role)
            used.add(role)
        else:
            # 没有内容。自动模式里没内容的页不出（必出页除外——它按提示版出，页面上说的和报告里一致）；
            # 选了的页先拿一块素材装进去（用所选的版式），没有素材才是提示版
            if not (chosen.explicit or forced) and role not in spec.structural:
                skipped.append(role)
                continue
            prose = _prose_layout(spec, role, rp)
            if queue and not forced and prose:
                style = {"layout": prose, "deep": rp.get("deep", False), "bg": rp.get("bg", "")}
                sec = queue.popleft()
                pool.claimed.add(id(sec))
                rows.append(_section_row(sec, len(rows) + 1, style))
                after_section, carry = i, style
                continue
            note = AGAIN_AFTER_FILLED if role in shown else AGAIN_AFTER_PENDING if role in pending else ""
            B = prompt_bundle(spec, role, note)
            prompted.append(step.key)
            pending.add(role)
        rows.append({
            "id": step.key, "role": role, "prompted": B["prompt"],
            "layout": pick_layout(spec, role, rp.get("layout") or spec.default_of(role), B, B["prompt"]),
            "deep": bool(rp.get("deep")), "bg": rp.get("bg", ""), "shape": rp.get("shape") or {},
            "label": spec.label_of(role), "nav": spec.label_of(role), "B": B,
        })

    # 没拿共用内容出页的角色（自动模式里没内容的页、提示版、两页都写了自己的一段），它算内容包时
    # 点名要的素材回到待排的队列——不然那一块既没上它的页，也没另起一页，悄悄不见了
    lost = {sid for i, step in enumerate(steps) if step.role not in used for sid in claims[i]}
    if lost:
        pool.claimed -= lost
        queue = deque(sec for sec in pool.page_sections if id(sec) not in pool.claimed)
    if queue:
        if carry:
            # 多出来的素材接在最后一个装了素材的页后面，沿用那一页的版式
            at = before[after_section + 1] if after_section + 1 < len(before) else len(rows)
            style = carry
        else:
            at, layout = _leftover_spot(spec, steps, before, len(rows), chosen.explicit)
            style = {"layout": layout}
        rows[at:at] = [_section_row(sec, index, style) for index, sec in enumerate(queue, len(rows) + 1)]

    nav = [row["nav"] for row in rows if row["nav"]]
    pages: list[dict] = []
    for row in rows:
        B = dict(row["B"])
        # 看板、文档的侧栏导航写的是本产物自己的各页标题
        B["extra"] = {**B["extra"], "nav": nav, "current": row["nav"]}
        builder = spec.builder(row["layout"]) or GENERIC["stack"]
        # 正文页一页装不下就续页（导入的长文、很长的说明）
        limit = 380 if row["layout"] == "essay" else 540
        groups = (_chunk(B["paras"], limit) if row["layout"] in PROSE and _height(B["paras"]) > limit
                  else [B["paras"]])
        for j, group in enumerate(groups):
            part = {**B, "paras": group, "title": B["title"] if j == 0 else f"{B['title']}（续）"}
            pages.append({"id": row["id"] if j == 0 else f"{row['id']}-{j + 1}", "layout": row["layout"],
                          "label": row["label"], "deep": row["deep"], "bg": row["bg"], "tag": "",
                          "c": builder(pool, part, row["shape"])})
    info = {
        "rendered": [p["id"] for p in pages],
        "skipped": [] if chosen.explicit or forced else skipped,
        "prompted": prompted,
        "layouts": {p["id"]: p["layout"] for p in pages},
        "source": "sections" if pool.page_sections else "",
        "recipe": (pool.composition.get("gallery_id") or "") if recipe else "",
        "unknown": chosen.unknown,
    }
    return pages, info


def theme(preset: dict | None, recipe: dict) -> dict:
    # 配方里的底色 / 圆角微调只在用的就是那家预设时才带过来：换了一整套配色还套别人的底色，会打架
    base = preset if isinstance(preset, dict) and preset.get("tokens") else get_preset(DEFAULT_PRESET)
    overrides = {}
    if recipe and base.get("id") == recipe.get("preset"):
        overrides = {**recipe.get("overrides", {}), **recipe.get("x", {})}
    return kit.theme(base, **overrides)


def render(spec: Spec, brief: dict, style: dict | None, assets: dict, report: dict | None = None) -> str:
    pool = cx.Pool(brief, assets)
    gallery_id = str((pool.composition or {}).get("gallery_id") or "")
    recipe = gallery_recipe(gallery_id) if gallery_id else {}
    pages, info = pages_for(pool, spec, recipe)
    if report is not None:
        report.update(info)
    doc = cx.TYPE_LABEL.get(spec.intent, "")
    return kit.render_artifact(pages, theme(style, recipe), title=pool.tagline[:80] or doc, brand=pool.name,
                               doc=doc, generator=f"htmlninefox-kit/{spec.intent}", mode=spec.mode,
                               motion=(style or {}).get("_motion") if isinstance(style, dict) else None)
