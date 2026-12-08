"""_content.py · 产物里的话只来自用户

六个渲染器过去各自内置一套「演示文案」：一款虚构 SaaS 产品的功能、定价（免费版 ¥0 /
专业版 ¥99）、常见问题（「数据安全如何保障？」）、看板上的订单与流水；发布会后面五页
干脆是 Html九尾狐 自己的广告，架构文档画的是它自己的分层。用户只给一句话时，这些
文案原样出现在成品里——给保温杯做的官网顶着「数据安全如何保障？」，看上去像做完了。
这比空着更糟，因为它像真的。

这里只立一条规矩，分三句：

  1. 文案只有三个来源：用户的需求原文（标题、要点短句、数字）、导入的素材分块（标题 +
     正文）、审核台或模型写过并落进 brief 的字段。
  2. 没有内容的区块：自动模式下不出；用户显式选了的，出「【待补充】」提示版——选了六页
     只拿到两页会让人以为丢了东西，标出来才知道该补什么。
  3. 不编事实：规则引擎不替用户写卖点、定价、问答，也不替自己打广告。

Pool 是这套规矩的唯一实现，渲染器只问它要，不自己拼。
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Callable, Iterable

from . import _shared

PROMPT = "【待补充】"

TYPE_LABEL = {
    "landing": "产品官网", "dashboard": "数据看板", "deck": "演示文稿",
    "poster": "宣传海报", "archdoc": "技术文档", "doc": "文档",
}

# 需求原文里的「动作 + 类型」：剥掉以后剩下的才是主题
#（「做一个智能水杯的产品官网」→「智能水杯」）
_LEAD_RE = re.compile(
    r"^(?:请|帮我|帮忙|给我|替我|为我们)?"
    # 和 rules._LEAD_VERB_RE 同一条规矩：动词后面跟着量词或「给」才是指令；
    # 「设计师」「生成式」是名词，不能当动词劈开
    r"(?:(?:创建|制作)(?:一?[两三]?[个份张套场款页篇版])?"
    r"|(?:做|写|画|办|出|来|设计|生成|策划)(?:一?[两三]?[个份张套场款页篇版]|给))"
)
# 「为「暖行」设计一张海报」：为 / 给 / 替 后面才是主题
_FOR_RE = re.compile(r"^(?:为|给|替)(.+?)(?:做|设计|制作|生成|画|写|创建)(?:一?[两三]?[个份张套场款页篇版])")
# 判断一条要点是不是指令用的，比 _LEAD_RE 松：动词带不带量词都算，另配类型词一起看
_INSTRUCTION_RE = re.compile(
    r"^(?:请|帮我|帮忙|给我|替我|为我们)?(?:做|写|画|办|出|来|设计|生成|创建|制作|策划|整)(?:一?[两三]?[个份张套场款页篇版])?"
)
_MARK_RE = re.compile(r"^(?:主题是?|主打|主推|关于|围绕|叫做?|名为?|介绍)")
# 「品牌「狐构」」「品牌：狐构」是在报品牌，不是一条卖点（品牌另有去处）；「品牌色一键套用」才是卖点
_BRAND_CHIP_RE = re.compile(r"^品牌(?:叫|是|为|[：:「『\"“])")
# 「做一个××」只有在说到产物类型时才是指令；「做一个有温度的品牌」是口号，要留
_TYPE_IN_INSTRUCTION = re.compile(
    r"官网|网站|网页|落地页|首页|产品页|介绍页|PPT|ppt|发布会|演示|幻灯|汇报|演讲|海报|传单"
    r"|文档|报告|说明书|看板|面板|仪表盘|架构|方案|页|站|H5|h5|slide|deck|poster|landing|dashboard"
)
# 长的在前，先剥长的
_TYPE_WORDS = (
    "产品发布会", "的产品官网", "产品官网", "的官方网站", "官方网站", "的官网", "官网",
    "的网站", "网站", "落地页", "首页", "的产品页", "产品页", "产品介绍", "介绍页", "的介绍",
    "发布会 PPT", "发布会PPT", "发布会", "演示文稿", "幻灯片", "PPT", "ppt", "演讲", "汇报",
    "宣传海报", "活动海报", "架构文档", "架构图", "技术文档", "设计文档", "使用说明书",
    "数据看板", "说明书", "宣传单", "海报", "看板", "仪表盘", "文档", "报告", "网页", "页面",
    "介绍", "方案",
)
# 只说风格、不说内容的短句（「像素花园风格」「极简」「商务风」）。
# 只认整句就是风格词的，或以 风格/风/感 结尾的——「复古款保温杯」「4800 万像素」是卖点。
_STYLE_RE = re.compile(
    r"(?:风格|风|感)$|^(?:极简|深色|暗黑|暗夜|暗色|杂志感|编辑风|活泼|高活力|鲜艳|霓虹|商务"
    r"|稳重|高端|简约|大气|清新|复古|赛博|科技|未来|linear|vercel|notion|swiss|瑞士|像素花园"
    r"|深色系|浅色系|莫兰迪|多巴胺|美式|ins风)(?:风格|风|感|系)?$",
    re.I,
)
# 「说明 + 数字 + 单位 + 余下的话」：能进数字页的才叫数字，316 不锈钢不是。
# 说明在前（「月活 1.2 万」「续航 30 天」）或单位后还有话（「12 小时保温」）都认。
_NUMBER_RE = re.compile(
    r"^(?P<lead>售价|定价|价格|大约|约|高达|长达|仅需|只需|仅|最低|超过|超)?\s*"
    r"(?P<label>[^\d\s][^\d，,。；;、]{0,11})?\s*"
    r"(?P<value>\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*"
    r"(?P<unit>小时|分钟|天|日|周|个月|月|年|%|％|元|万元|亿|万像素|万|克|千克|kg|mg|毫米|mm|厘米|cm|米|英寸"
    r"|寸|升|毫升|ml|mL|L|人|位|家|次|个|件|台|倍|度|℃|°C|公里|km|GB|TB|MB|mAh|GHz|Hz"
    r"|万像素|项|种|款|页|条|张|场|届|期|分|秒)"
    r"\s*(?P<rest>.*)$"
)
# 价格：单位是钱
_CURRENCY_UNITS = frozenset({"元", "万元", "亿"})
_CUT_AFTER = "，,。；;：:！？!?、"
_SOFT_AFTER = "的与和给让把是为在"
_STRIP = _CUT_AFTER + " "
# 引号里的名字上了版面读作书名号，剥掉。用户也会把一整个长标题放进引号，所以不限 20 字
_QUOTE_RE = re.compile(r"[「『\"“]([^」』\"”]{1,60})[」』\"”]")


def _unquote(text: str) -> str:
    """去掉成对引号。引号后面是汉字或标点时不补空格（「暖行」保温杯 → 暖行保温杯），是英文才补。"""
    def drop(match: "re.Match[str]") -> str:
        after = text[match.end():match.end() + 1]
        wide = not after or unicodedata.east_asian_width(after) in ("W", "F") or after in "，,。；;：:、）)"
        return match.group(1) + ("" if wide else " ")
    return _QUOTE_RE.sub(drop, text)
_LINE_SPLIT_RE = re.compile(r"\n+|；|;")
# 日期时间：「3 月 12 日 19:00 开始」「2026 年 3 月 12 日」。它是事实，不是指标
_DATE_RE = re.compile(
    r"^(?:\d{4}\s*[年./-]\s*)?\d{1,2}\s*月\s*\d{1,2}\s*日?(?:\s*[（(][^）)]{1,4}[）)])?"
    r"(?:\s*\d{1,2}\s*[:：点]\s*\d{0,2}(?:\s*分)?)?(?:\s*(?:开始|开演|开播|开讲|截止))?")
# 「地点××」「票价××」：关键词是标签，后面是内容
_FACT_PREFIX = (
    ("时间", ("活动时间", "时间", "日期")), ("地点", ("地点", "地址", "场馆", "会场")),
    ("票价", ("票价", "门票", "费用", "价格", "售价", "定价")), ("嘉宾", ("嘉宾", "主讲", "阵容", "讲师")),
    ("报名", ("报名方式", "参与方式", "报名")),
)
_CELL_SPLIT_RE = re.compile(r"\s*[｜|]\s*")


def _clean(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def topic_of(text: str) -> str:
    """标题剥掉动作词和类型词后剩下的主题；剥空了就原样返回。

    引号里的字算用户定死的标题，不再往里剥类型词（「…底座建设方案」官网 → 剥「官网」，保留「方案」）。"""
    text = _clean(text).strip(_STRIP)
    if not text:
        return ""
    named = _FOR_RE.match(text)
    out = ((named.group(1).strip() if named and named.group(1).strip() else "")
           or _MARK_RE.sub("", _LEAD_RE.sub("", text)).strip() or text)
    while True:
        for word in _TYPE_WORDS:
            if out.endswith(word) and len(out) > len(word):
                out = out[: -len(word)].strip()
                break
        else:
            break
    out = _unquote(out.strip("的 "))
    return out if len(out) >= 2 else _unquote(text)


def content_points(raw: Iterable[Any], headline: str, topic: str = "") -> list[str]:
    """must_have 里真正在说内容的短句。

    规则引擎把需求按标点切成短句，第一句通常是「做一个××官网」这种指令；模型写的要点
    也可能混进「主题是××」「极简风格」。这些都不是卖点，不该变成功能卡。
    """
    out: list[str] = []
    for item in raw or []:
        chip = _clean(item).strip(_STRIP)
        if not chip or len(chip) > 60:
            continue
        if chip in (headline, topic):
            continue
        if _MARK_RE.match(chip) or _STYLE_RE.search(chip) or _BRAND_CHIP_RE.match(chip):
            continue
        if _INSTRUCTION_RE.match(chip) and _TYPE_IN_INSTRUCTION.search(chip):
            continue
        if chip not in out:
            out.append(chip)
    return out[:8]


def number_rows(chips: Iterable[str]) -> list[tuple[str, str, str, str]]:
    """要点里的「数字 + 单位」→ (数值, 单位, 说明, 出处短句)。说明优先取单位后面的话。"""
    out: list[tuple[str, str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    for chip in chips:
        chip = _clean(chip)
        date = _DATE_RE.match(chip)
        if date and len(date.group(0)) >= 5:
            continue
        match = _NUMBER_RE.match(chip)
        if not match:
            continue
        value, unit = match.group("value"), match.group("unit")
        rest = match.group("rest").strip(_STRIP)
        # 「2026 年规划」「2026 年上市」里的 2026 是年份，不是指标（「3 年质保」才是）
        if unit == "年" and 1900 <= int(float(value.replace(",", ""))) <= 2100:
            continue
        if (value, unit) in seen:
            continue
        seen.add((value, unit))
        label = (rest or match.group("label") or match.group("lead") or chip).strip()
        out.append((value, unit, label[:14], chip))
    return out


def numbers_of(chips: Iterable[str]) -> list[tuple[str, str, str]]:
    return [row[:3] for row in number_rows(chips)]


def facts_of(chips: Iterable[str], numbers: list[tuple[str, str, str, str]]) -> list[tuple[str, str]]:
    """要点里能上海报信息栏的事实 → (标签, 内容)：日期时间、「地点××」、带单位的数字。"""
    by_chip = {row[3]: row for row in numbers}
    out: list[tuple[str, str]] = []
    for chip in chips:
        for label, prefixes in _FACT_PREFIX:
            prefix = next((p for p in prefixes if chip.startswith(p)), None)
            if prefix:
                rest = chip[len(prefix):].lstrip("：:为是 ")
                if rest:
                    out.append((label, rest))
                break
        else:
            date = _DATE_RE.match(chip)
            if date and len(date.group(0)) >= 5:
                out.append(("时间", date.group(0)))
            elif chip in by_chip:
                value, unit, label, _ = by_chip[chip]
                out.append((label, f"{value}{unit}"))
    return out[:8]


def split_title(text: str, limit: int = 14) -> list[str]:
    """一句话标题 → 一到两行：在离中点最近的标点处切，其次在虚词后切，再其次在空格处切。

    标点、虚词、空格都没有（纯汉字的短语）才从中间硬切。英文在空格处切，不把单词劈开；
    「4 小时」「1,284 场」这种数与量词之间有逗号、顿号可切，轮不到空格。"""
    text = _clean(text)
    if len(text) <= limit:
        return [text]
    mid = len(text) / 2
    hard = [i + 1 for i, ch in enumerate(text[:-1]) if ch in _CUT_AFTER]
    soft = [i + 1 for i, ch in enumerate(text[:-1]) if ch in _SOFT_AFTER]
    spaces = [i + 1 for i, ch in enumerate(text[:-1]) if ch == " "]
    cut = min(hard or soft or spaces or [int(mid) + 1], key=lambda i: abs(i - mid))
    first, second = text[:cut].strip(_STRIP), text[cut:].strip(_STRIP)
    if len(first) < 2 or len(second) < 2:
        return [text]
    return [first, second]


def em_width(text: str) -> float:
    """一行字大概多宽（以字号为单位，留 4% 余量）：汉字和全角 1，字母数字 0.6，空格 0.28，半角符号 0.38。"""
    total = 0.0
    for ch in text:
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            total += 1.0
        elif ch == " ":
            total += 0.28
        elif ch.isalnum():
            total += 0.6
        else:
            total += 0.38
    return total * 1.04


def fit_title(text: str, width: int, base: int, floor: int = 44) -> tuple[list[str], int]:
    """用户的标题多长都有：放得下就一行；缩一成以内还放得下就略降字号；再放不下断成两行——不溢出、不裁字。

    width 是文字栏的像素宽，base 是这种版式平时的标题字号。返回 (各行, 字号)。
    特别长的标题（两行降到底还放不下）把最宽的一行再断一次，最多四行。"""
    text = _clean(text)
    if not text:
        return [], base
    whole = em_width(text)
    if whole * base <= width:
        return [text], base
    if whole * base * 0.9 <= width:
        return [text], int(width / whole)
    lines = split_title(text, limit=0)
    longest = max(em_width(line) for line in lines)
    size = max(floor, min(base, int(width / longest)))
    while size <= floor and longest * size > width and len(lines) < 4:
        index = max(range(len(lines)), key=lambda i: em_width(lines[i]))
        parts = split_title(lines[index], limit=0)
        if len(parts) < 2:
            break
        lines[index:index + 1] = parts
        longest = max(em_width(line) for line in lines)
        size = max(floor, min(base, int(width / longest)))
    return lines, size


def lines_of(text: Any, limit: int = 8) -> list[str]:
    """一段文字 → 若干行：按换行或分号切。"""
    return [line.strip() for line in _LINE_SPLIT_RE.split(str(text or "")) if line.strip()][:limit]


def paragraphs_of(text: Any, limit: int = 12) -> list[str]:
    """一段文字 → 若干段：有换行按换行；只有一长行时两三句一段。"""
    text = str(text or "").strip()
    if not text:
        return []
    paras = [line.strip() for line in text.split("\n") if line.strip()]
    if len(paras) == 1 and len(paras[0]) > 110:
        sentences = [s for s in re.split(r"(?<=[。！？!?])", paras[0]) if s.strip()]
        paras = ["".join(sentences[i:i + 2]) for i in range(0, len(sentences), 2)]
    return paras[:limit]


def pairs_of(raw: Any) -> list[tuple[str, str]]:
    """问答之类的成对内容。认三种写法：[{q, a}] / [[问, 答]] / 一问一答的文本。"""
    out: list[tuple[str, str]] = []
    if isinstance(raw, str):
        for line in lines_of(raw, 12):
            match = re.match(r"^(.*?[？?])\s*(.+)$", line)
            if match:
                out.append((match.group(1).strip(), match.group(2).strip()))
        return out
    if not isinstance(raw, (list, tuple)):
        return []
    for item in raw:
        if isinstance(item, dict):
            q = item.get("q") or item.get("question") or item.get("title")
            a = item.get("a") or item.get("answer") or item.get("text") or item.get("content")
            if q and a:
                out.append((_clean(q), _clean(a)))
        elif isinstance(item, (list, tuple)) and len(item) >= 2 and item[0] and item[1]:
            out.append((_clean(item[0]), _clean(item[1])))
    return out[:8]


def table_of(raw: Any) -> tuple[list[str], list[list[str]]]:
    """表格：{headers, rows} 或「首行是表头」的二维数组。"""
    headers: list[str] = []
    rows: list[list[str]] = []
    if isinstance(raw, dict):
        headers = [_clean(x) for x in raw.get("headers") or []]
        rows = [[_clean(c) for c in row] for row in raw.get("rows") or [] if isinstance(row, (list, tuple))]
    elif isinstance(raw, (list, tuple)) and raw and all(isinstance(r, (list, tuple)) for r in raw):
        grid = [[_clean(c) for c in row] for row in raw]
        if len(grid) >= 2:
            headers, rows = grid[0], grid[1:]
    rows = [row for row in rows if any(row)]
    return headers, rows


def table_from_text(text: Any) -> tuple[list[str], list[list[str]]]:
    """Word / PDF 导入时表格被压成文字（一行一格用「｜」隔开）。同样列数的行有两行以上，
    就把它还原成表格。"""
    grid = [_CELL_SPLIT_RE.split(line.strip()) for line in lines_of(text, 40) if "｜" in line or "|" in line]
    if len(grid) < 2:
        return [], []
    width = len(grid[0])
    grid = [row for row in grid if len(row) == width]
    if len(grid) < 2:
        return [], []
    return grid[0], grid[1:]


def _is_label(key: str) -> bool:
    """标题、标签类的字段：这一页自己写的字不往这儿放。"""
    return key in ("title", "tag", "kicker") or key.endswith(("_title", "_sub"))


# 简报的骨架字段：它们说明这份简报是什么，不是可以上版面的内容
FRAME = frozenset({"content", "goal", "context", "style", "constraints", "intent"})


class Pool:
    """一次生成里，用户给了什么。"""

    def __init__(self, brief: Any, assets: Any):
        self.brief = brief if isinstance(brief, dict) else {}
        inner = self.brief.get("brief")
        self.payload = inner if isinstance(inner, dict) else self.brief
        content = self.payload.get("content")
        content = content if isinstance(content, dict) else {}
        # Word 导入与手写的简报把标题、副标题、品牌写在顶层：也算内容（content 里写了的优先）
        extra = {key: value for key, value in self.payload.items()
                 if key not in content and key not in FRAME}
        self.content = {**extra, **content}
        self.assets = assets if isinstance(assets, dict) else {}
        composition = self.assets.get("composition")
        self.composition = composition if isinstance(composition, dict) else {}
        # 每一页自己的内容：{页 id: 文字或结构化数据}。同一类内容选了两页时，后一页从这里取
        pages = self.content.get("pages")
        self.pages = pages if isinstance(pages, dict) else {}
        self.page_key = ""

        self.core = _clean(self.content.get("core_message"))
        # 「主题是「暖行」智能保温杯」——标题里的引号是需求原文的写法，上了版面读作书名号；
        # topic_of 在去引号之前剥类型词，引号里自带的「方案」「报告」才不会被误剥
        raw_headline = _clean(self.content.get("headline"))
        self.headline = _unquote(raw_headline) or self.core
        brand = _clean(self.content.get("brand"))
        # 旧项目与旧版规则引擎会把占位符写进 brief；它从来不是用户给的品牌
        self.brand = "" if brand in ("", "Your Product") else brand
        self.topic = topic_of(raw_headline or self.core)
        self.name = self.brand or self.topic or self.headline or "未命名"
        # 封面标题：需求原句里的标题常拖着类型词（「智能水杯的产品官网发布会」），上版面要剥掉
        self.cover = self.topic or self.headline or self.name
        self.chips = content_points(self.content.get("must_have") or [], self.headline, self.topic)
        rows = number_rows(self.chips)
        self.numbers = [row[:3] for row in rows]
        # 每个数字出自哪句要点：海报内页那种「大数字 + 原句」的版式要用
        self.number_sources = {row[0]: row[3] for row in rows}
        self.facts = facts_of(self.chips, rows)
        self.prices = [n for n in self.numbers if n[1] in _CURRENCY_UNITS]
        sections = _shared.sections_of(self.assets)
        if not sections and isinstance(self.composition.get("blocks"), list):
            sections = [b for b in self.composition["blocks"] if isinstance(b, dict) and b.get("content")]
        self.sections = sections
        # 带正文的分块一块就是一页，不管它的 kind 叫什么
        self.page_sections = list(sections)
        # 已经被某个角色取用过的分块（标题写着「定价」「背景」的那几块）：内容上的是那一页，不再自己出一页。
        # 页视图和本体共用同一个集合
        self.claimed: set[int] = set()
        self.selected = selected_blocks(self.assets)
        self.explicit = set(self.selected)

    @property
    def tagline(self) -> str:
        """一句话署名：品牌 + 标题。标题里已经有品牌、或者没给品牌时，不再重复一遍。"""
        if not self.brand or self.brand in self.cover:
            return self.cover or self.name
        return f"{self.brand} · {self.cover}"

    def page(self, key: str) -> "Pool":
        """这一页自己的内容视图：先看 pages[页 id]，再走这个角色平时的来源。

        页自己的话只喂给第一处取用——不然同一句会在标题和副标题里各印一遍。"""
        view = object.__new__(Pool)
        view.__dict__.update(self.__dict__)
        view.page_key = key
        return view

    def has_page(self, key: str) -> bool:
        return bool(self.pages.get(key))

    def page_text(self, key: str) -> str:
        """这一页写的那一段，并成一行。"""
        value = self.pages.get(key)
        return _clean(value) if isinstance(value, str) else ""

    def page_lines(self, key: str) -> list[str]:
        value = self.pages.get(key)
        return [line.strip() for line in value.split("\n") if line.strip()] if isinstance(value, str) else []

    def own_text(self) -> str:
        """这一页自己写的那一段，换行原样保留（用过即止）。"""
        value = self._own(str)
        return value.strip() if value is not None else ""

    def _own(self, kinds: Any) -> Any:
        value = self.pages.get(self.page_key) if self.page_key else None
        if not isinstance(value, kinds) or not value:
            return None
        if isinstance(value, str) and (PROMPT in value or not value.strip()):
            return None
        self.page_key = ""
        return value

    def copy(self, *keys: str) -> str:
        """brief.content 里第一个非空的字符串字段；这一页自己写了字就先用它的（换行保留）。

        标题、标签类的字段（title、*_title、*_sub、tag）不占这一页的字——留给后面的正文。"""
        own = self._own(str) if any(not _is_label(key) for key in keys) else None
        if own is not None:
            return own.strip()
        for key in keys:
            value = _clean(self.content.get(key))
            if value and PROMPT not in value:
                return value
        return ""

    def lines(self, *keys: str, limit: int = 8) -> list[str]:
        return lines_of(self.copy(*keys), limit)

    def structured(self, *keys: str) -> Any:
        """brief.content 里第一个非空的列表 / 对象字段（结构化内容：方案、问答、表格）。"""
        own = self._own((list, dict))
        if own is not None:
            return own
        for key in keys:
            value = self.content.get(key)
            if isinstance(value, (list, dict)) and value:
                return value
        return None

    def sections_for(self, *keywords: str) -> list[dict]:
        """标题里点明了角色的分块（「定价」「常见问题」「路线图」）。只找不取：取用见 take / whole。"""
        return [s for s in self.sections
                if any(k.lower() in str(s.get("heading") or "").lower() for k in keywords)]

    def take(self, sections: Any) -> list[dict]:
        """记下这一页用掉了哪些分块：用过的不再另起一页。只记真上了版面的。"""
        kept = [s for s in sections if isinstance(s, dict) and s.get("content")]
        self.claimed.update(id(s) for s in kept)
        return kept

    def whole(self, sections: Any, fits: Callable[[list[dict]], bool]) -> list[dict]:
        """这一页装得下就整块取用；装不下的不取，留给它自己出一页——宁可多一页，不悄悄截断。"""
        sections = [s for s in sections if isinstance(s, dict) and s.get("content")]
        return self.take(sections) if fits(sections) else []

    def section_text(self, *keywords: str) -> str:
        """标题点明了角色的那些分块的正文，拼成一段。整段都会上版面的才调它。"""
        return "\n".join(_clean(s.get("content")) for s in self.take(self.sections_for(*keywords)))

    def faq(self) -> list[tuple[str, str]]:
        pairs = pairs_of(self.structured("faq", "faqs")) or pairs_of(self.copy("faq"))
        if pairs:
            return pairs
        # 标题写着「常见问题」的分块：排得成问答的才用；排不成的（没有问号）另起一页，不丢
        for sec in self.sections_for("常见问题", "faq", "问答", "q&a"):
            pairs = pairs_of(sec.get("content"))
            if pairs:
                self.take([sec])
                return pairs
        return []

    def plans(self) -> list[tuple[str, str, str, list[str], str, str]]:
        """定价方案：[{name, price, unit, items, hot, action}] → 版式要的六元组。"""
        raw = self.structured("plans", "pricing", "packages", "tiers", "options", "alternatives")
        out: list[tuple[str, str, str, list[str], str, str]] = []
        if not isinstance(raw, (list, tuple)):
            return out
        for item in raw:
            if not isinstance(item, dict) or not (item.get("name") or item.get("title")):
                continue
            features = item.get("items") or item.get("features") or []
            if isinstance(features, str):
                features = lines_of(features, 8)
            hot = bool(item.get("hot") or item.get("recommended") or item.get("featured"))
            out.append((
                _clean(item.get("name") or item.get("title")),
                _clean(item.get("price")),
                _clean(item.get("unit") or item.get("per")),
                [_clean(x) for x in features if _clean(x)][:8],
                "hot" if hot else ("dark" if item.get("dark") else ""),
                _clean(item.get("action") or item.get("cta")),
            ))
        return out[:4]

    def table(self, *keywords: str) -> tuple[list[str], list[list[str]]]:
        direct = table_of(self.structured("table", "rows")) or table_from_text(self.copy("table"))
        if direct != ([], []):
            return direct
        if not keywords:
            return [], []
        # 标题点明了表格的分块（「实施计划」「清单」）优先；都不像表时再看其余分块里整块就是管道表的
        matched = self.sections_for(*keywords)
        matched_ids = {id(s) for s in matched}
        for sec in matched:
            headers, rows = table_from_text(sec.get("content"))
            if rows:
                self.take([sec])
                return headers, rows
        for sec in self.sections:
            if id(sec) in matched_ids:
                continue
            headers, rows = table_from_text(sec.get("content"))
            if rows and len(rows) + 1 == len(lines_of(sec.get("content"), 40)):
                self.take([sec])
                return headers, rows
        return [], []


def selected_blocks(assets: Any) -> list[str]:
    """用户亲手选了哪些区块，按选的先后。

    管线带来的 composition 是请求的组装信息，以它为准（哪怕是空的）：自动模式是空表，
    工作台里点了哪几页就有哪几页。直接调用渲染器（命令行、测试）没有 composition 时，
    assets.blocks 里有什么就算选了什么。

    注意 assets.blocks 本身不是「选了什么」：资产专家会把这类产物的全部默认区块规划进去。
    以前只要 composition 里没有 blocks 就回落到它，于是走 run_expert 的一句话需求被当成
    「选了全部页」，每一页都成了提示版。"""
    if not isinstance(assets, dict):
        return []
    if "composition" in assets:
        composition = assets.get("composition")
        raw = composition.get("blocks") if isinstance(composition, dict) and isinstance(
            composition.get("blocks"), list) else []
    else:
        raw = assets.get("blocks") or []
    out: list[str] = []
    for block in raw:
        # 带正文的分块是导入的素材（一块一页），不是选页
        if isinstance(block, dict) and block.get("id") and not block.get("content"):
            identifier = str(block["id"]).strip()
        elif isinstance(block, str):
            identifier = block.strip()
        else:
            continue
        if identifier and identifier not in out:
            out.append(identifier)
    return out


def prompts(n: int, titles: Iterable[str], body: str) -> list[tuple[str, str]]:
    """提示版用的占位条目：标题点明要补什么，正文统一一句怎么补。"""
    titles = list(titles)
    return [(PROMPT + (titles[i] if i < len(titles) else f"第 {i + 1} 条"), body) for i in range(n)]
