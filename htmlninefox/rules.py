"""rules.py · 离线规则引擎（Html九尾狐 v0.2 核心）

0 资金原则下的「无 LLM 也可用」底座：
  1. classify_intent()   —— 一句话需求 → 内容类型（landing/dashboard/deck/poster/archdoc）
  2. extract_brief()     —— 一句话需求 → Brief 标准 v0.1 结构化 JSON（离线兜底）
  3. parse_feedback()    —— 口语化反馈 → token 变更指令（离线反馈闭环）

所有规则匹配都返回 evidence（命中关键词），保证可解释、可测试。
LLM 可用时专家层优先走 LLM，规则引擎只作 fallback——但这个 fallback
必须"真实可用"，这是「可上线」与 demo 的分界线。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

# ============================================================
# 1. 内容类型与意图分类
# ============================================================

CONTENT_TYPES = ("landing", "dashboard", "deck", "poster", "archdoc", "doc",
                  # v0.3 飞书绝活大会新增 3 类
                  "ppt_image",     # 宝玉图片版幻灯片
                  "ppt_html",      # 张咋啦网页 PPT
                  "html_template", # 张咋啦 28 套模板
                  "infographic")   # 已有·huashu 走这条

_INTENT_KEYWORDS: Dict[str, List[str]] = {
    "landing": [
        "落地页", "官网", "首页", "landing", "product page", "产品页",
        "营销页", "推广页", "介绍页", "主页", "saas", "定价", "pricing",
        "hero", "waitlist", "early access",
    ],
    "dashboard": [
        "看板", "仪表盘", "dashboard", "数据面板", "管理后台", "后台",
        "admin", "控制台", "console", "monitor", "监控", "报表", "bi",
        "kpi", "指标", "概览",
    ],
    "deck": [
        "ppt", "发布会", "幻灯片", "slides", "deck", "keynote", "路演",
        "演示", "演讲", "汇报", "分享会", "翻页", "pitch",
    ],
    # v0.3 新增：宝玉 AI 画图图片版幻灯片
    "ppt_image": [
        "图片版ppt", "图片幻灯片", "ai画图ppt", "社媒ppt", "微信转发ppt",
        "slide image", "image deck", "图片版幻灯片", "画图ppt",
    ],
    # v0.3 新增：张咋啦网页 PPT（3 版首页选，避开 AI 紫渐变）
    "ppt_html": [
        "网页ppt", "html幻灯片", "html演示", "避开紫渐变", "三版首页",
        "web deck", "html slides", "网页演示", "前端ppt",
    ],
    # v0.3 新增：张咋啦 28 套现成 HTML 模板
    "html_template": [
        "28套模板", "html模板", "现成模板", "懒人出片", "模板选择",
        "beautiful templates", "html template", "套模板",
    ],
    "poster": [
        "海报", "poster", "宣传单", "传单", "封面图", "banner", "易拉宝",
        "大字报", "招生", "活动宣传", "展板", "邀请函", "announcement",
    ],
    "archdoc": [
        # 复合词单独列出：「架构文档」里「架构」「文档」各算一次命中，打平后会被判成文档
        "架构文档", "技术文档", "技术方案", "架构设计",
        "架构图", "架构", "arch", "architecture",
        "设计文档", "rfc", "技术评审", "系统设计", "流程图",
        "readme", "spec",
    ],
    # 通用文档（报告/方案/纪要/白皮书）——以 HTML 为载体的文档
    "doc": [
        "文档", "报告", "汇报", "纪要", "说明书", "白皮书", "总结",
        "商业方案", "实施方案", "计划书", "doc", "report", "memo", "proposal",
    ],
}

# 每类内容的默认受众 / 成功指标（离线推断用）
_INTENT_DEFAULTS: Dict[str, Dict[str, str]] = {
    "landing": {
        "audience": "目标客户与潜在用户（首次到访）",
        "job_to_be_done": "快速理解产品价值并产生注册/咨询动作",
        "success_metric": "首屏停留 >10s，CTA 点击率 >3%",
    },
    "dashboard": {
        "audience": "内部运营/管理员（每日高频使用）",
        "job_to_be_done": "一眼掌握核心指标并定位异常",
        "success_metric": "关键 KPI 3 秒内可读，异常项可下钻",
    },
    "deck": {
        "audience": "现场/线上听众（大屏投喂）",
        "job_to_be_done": "跟随叙事节奏理解产品/方案主张",
        "success_metric": "每页一个主张，全场节奏 15-20 分钟",
    },
    "poster": {
        "audience": "路过的目标人群（3 秒注意力）",
        "job_to_be_done": "3 秒内接收主题+时间+行动指令",
        "success_metric": "主信息可远距离识别，行动指令清晰",
    },
    "archdoc": {
        "audience": "工程师/技术评审参与者",
        "job_to_be_done": "理解系统分层、依赖与关键决策",
        "success_metric": "评审会上无需额外口头补充",
    },
    "doc": {
        "audience": "相关方/决策者（阅读与评审）",
        "job_to_be_done": "快速掌握背景、要点与结论并做出决策",
        "success_metric": "5 分钟读完可决策，无需口头补充",
    },
}

# 受众/风格词抽取（中文优先，够用即可）
_AUDIENCE_HINTS: List[Tuple[str, str]] = [
    (r"设计师|designer", "设计师/前端"),
    (r"开发者|程序员|工程师|developer", "开发者"),
    (r"企业|b端|to ?b|客户", "企业客户/决策者"),
    (r"学生|校园|大学生", "学生群体"),
    (r"创作者|自媒体|博主", "内容创作者"),
    (r"运营|市场|增长", "运营/市场人员"),
    (r"管理者|老板|ceo|cto", "管理者/决策层"),
]

_TONE_HINTS: List[Tuple[str, str]] = [
    (r"深色|dark|暗黑|夜间", "dark"),
    (r"极简|克制|linear|vercel|notion", "minimal"),
    (r"杂志|编辑|serif|衬线", "editorial"),
    (r"活泼|鲜艳|活力|霓虹|gradient|渐变", "vibrant"),
    (r"专业|企业|商务|稳重|金融", "professional"),
    (r"科技|ai|未来|赛博|tech", "techy"),
]

_BRAND_RE = re.compile(
    r"[「『\"“]([\w\u4e00-\u9fff·\- ]{1,20})[」』\"”]"             # 「品牌」
    r"|(?:叫做?|名为?)\s*([\w\u4e00-\u9fff·\-]{1,20})"
    # 「品牌是 / 品牌为 / 品牌：」后面才是名字；「品牌官网」「品牌视觉」是普通词组，不是在报品牌
    r"|品牌(?:[是为：:])\s*([\w\u4e00-\u9fff·\-]{1,20})"
    # 「为 Acme 品牌制作…」：品牌名写在「品牌」前面
    r"|(?:为|给|替)\s*([\w\u4e00-\u9fff·\-]{1,20})\s*品牌"
)

# 每类内容的 must_have 区块（asset_expert 离线规划用）
_INTENT_BLOCKS: Dict[str, List[str]] = {
    "landing": ["nav", "hero", "features", "showcase", "pricing", "faq", "cta_footer"],
    "dashboard": ["topbar", "kpi_row", "charts", "table", "activity"],
    "deck": ["cover", "problem", "solution", "demo", "metrics", "roadmap", "ending"],
    "poster": ["headline", "key_info", "details", "action_bar"],
    "archdoc": ["title", "layer_diagram", "flow", "component_table", "decisions"],
    "doc": ["title", "summary", "sections", "key_points", "table", "conclusion"],
}

# 旧版工作台（fox-core.js 的 BLOCK_TEXT）给每个基础区块垫过的示例文案——一款虚构产品的
# 定价、指标、口号。生成时被拼在需求后面，就成了「用户说的」，印在他的成品上。老浏览器的
# 标签页、没迁移的画布还会发过来：按整行剔掉。
SAMPLE_COPY_LINES = (
    "主标题：把想法变成可交付的成果", "副标题：为高效团队打造的下一代创作工具",
    "特性：Brief 标准 · 审美模板 · 反馈迭代 · 联盟路由", "价格：免费版 ¥0 / 专业版 ¥99每月 / 企业版 联系我们",
    "FAQ：数据安全？可随时取消？有 API 吗？", "指标：总用户 24813 · 月活跃 8392 · 转化 4.6% · 今日收入 ¥18204",
    "图表：周一到周日的访问趋势", "表格：最近订单与状态", "封面标题：重新定义团队的创作方式",
    "口号：经验应该被沉淀，而不是被重复", "路线图：Q3 开源 · Q4 联盟 · Q1 模板市场",
    "分层：入口层 / 编排层 / 联盟层 / 沉淀层 / 模型层", "行动：立即免费开始 →",
)


def strip_sample_copy(prompt: str) -> str:
    """去掉混在需求里的旧版示例文案。只认整行完全相同的一句：用户自己写的「价格：99 元」不受影响。"""
    kept = [line for line in str(prompt or "").split("\n") if line.strip() not in SAMPLE_COPY_LINES]
    return "\n".join(kept).strip()


def classify_intent(text: str) -> Tuple[str, float, List[str]]:
    """意图分类：返回 (intent, confidence, evidence)。

    confidence = 命中关键词权重归一（命中越多越确信）；
    无命中时按字面兜底为 landing（最高频场景）并给低置信度。
    """
    t = strip_sample_copy(text).lower()
    best, best_hits, best_last, best_evidence = "landing", 0, -1, []
    for intent, kws in _INTENT_KEYWORDS.items():
        hits = [k for k in kws if k in t]
        last = max((t.rfind(k) for k in hits), default=-1)
        # 命中数打平时取关键词最靠后的一类：中文里落在句尾的才是中心词。
        # 「产品官网发布会」是发布会，「发布会官网」是官网——以前打平永远算官网，
        # 一句「做个××发布会」出去的是一张长网页。
        if len(hits) > best_hits or (len(hits) == best_hits and last > best_last):
            best, best_hits, best_last, best_evidence = intent, len(hits), last, hits
    if best_hits == 0:
        return "landing", 0.35, []
    confidence = min(0.95, 0.55 + 0.13 * (best_hits - 1))
    return best, round(confidence, 2), best_evidence


def detect_tone(text: str) -> Tuple[str, List[str]]:
    """从需求文本里抽风格倾向，返回 (tone_key, evidence)。"""
    t = (text or "").lower()
    for pattern, tone in _TONE_HINTS:
        m = re.search(pattern, t)
        if m:
            return tone, [m.group(0)]
    return "minimal", []


_LEAD_VERB_RE = re.compile(
    r"^(请|帮我|帮忙|给我)?"
    # 动词后面跟着量词或「给」才是指令（「做一场发布会」「写给设计师的规范」）；「做自己的品牌官网」
    # 里的「做」没有量词，是标题的一部分，要留。设计 / 生成 / 策划 同理：「设计师」「生成式」是名词
    r"(?:(?:创建|制作)(?:一?[两三]?[个份张套场款页篇版])?"
    r"|(?:做|写|画|办|出|来|设计|生成|策划)(?:一?[两三]?[个份张套场款页篇版]|给))"
)
# 「为「暖行」设计一张海报」：为 / 给 / 替 后面才是主题
_FOR_RE = re.compile(r"^(?:为|给|替)(.+?)(?:做|设计|制作|生成|画|写|创建)(?:一?[两三]?[个份张套场款页篇版])")
_TOPIC_MARK_RE = re.compile(r"^(主题是?|主推|关于|介绍|围绕|叫做?|名为?)")


def clean_headline(prompt: str) -> str:
    """从一句话需求提炼可上版面的主标题（去掉动作词和类型词）。"""
    text = (prompt or "").strip()
    clauses = [c.strip() for c in re.split(r"[，,。；;]", text) if c.strip()]
    # 优先取「主题是/主推/关于」后面的从句
    for c in clauses:
        m = _TOPIC_MARK_RE.match(c)
        if m and len(c) > len(m.group(0)):
            return c[len(m.group(0)):].strip()
    # 否则取第一个从句，去掉开头动作词
    head = clauses[0] if clauses else text
    named = _FOR_RE.match(head)
    if named and named.group(1).strip():
        return named.group(1).strip()
    head = _LEAD_VERB_RE.sub("", head).strip()
    return head or text[:40]


def detect_brand(text: str) -> str:
    """尽力抽品牌名；抽不到返回空串。"""
    m = _BRAND_RE.search(text or "")
    if not m:
        return ""
    # 引号里塞着一整个长标题的，那是主题不是品牌
    if m.group(1) and len(m.group(1).strip()) > 12:
        return ""
    brand = (m.group(1) or m.group(2) or m.group(3) or m.group(4) or "").strip()
    if m.group(4) and brand in {"新", "旧", "某", "这", "该", "本", "各", "自己", "我们", "客户"}:
        return ""
    return brand


def detect_audience(text: str) -> Tuple[str, List[str]]:
    t = (text or "").lower()
    for pattern, audience in _AUDIENCE_HINTS:
        m = re.search(pattern, t)
        if m:
            return audience, [m.group(0)]
    return "", []


# ============================================================
# 2. 离线 Brief 抽取（brief_expert fallback 的真实实现）
# ============================================================

def extract_brief(prompt: str) -> Dict[str, Any]:
    """一句话需求 → Brief 标准 v0.1 结构化 JSON（离线规则版）。

    与 LLM 版输出同构（brief/goal/context/content/style/constraints 五字段
    + confidence + missing_fields），保证下游不需要区分来源。
    """
    prompt = strip_sample_copy(prompt)
    intent, intent_conf, evidence = classify_intent(prompt)
    tone, tone_ev = detect_tone(prompt)
    brand = detect_brand(prompt)
    audience, aud_ev = detect_audience(prompt)
    defaults = _INTENT_DEFAULTS[intent]

    missing: List[str] = []
    if not audience:
        audience = defaults["audience"]
        missing.append("goal.audience")
    if not brand:
        # 不印占位符：品牌没给就是没给，产物里拿主题名顶着（generators/_content.Pool.name）。
        # 以前这里写 "Your Product"，随后原样出现在客户的成品上。
        brand = ""
        missing.append("content.brand")

    # 内容要点：从 prompt 切出短句作为 must_have 候选。首句多半是「做一个××官网」这种
    # 指令，不是要点；没有要点就空着——以前会拿一句默认文案凑数，那句话随后被印进成品。
    # 留 8 条：「品牌××」「主推××」也占位，只留 6 条时用户写到第七个卖点就被悄悄截掉
    chips = [s.strip() for s in re.split(r"[，,。;；/、]", prompt) if 2 <= len(s.strip()) <= 24]
    must_have = [c for c in chips if not _LEAD_VERB_RE.match(c)][:8]

    brief = {
        "goal": {
            "type": {"landing": "产品官网", "dashboard": "数据看板", "deck": "演示文稿",
                     "poster": "宣传海报", "archdoc": "技术文档", "doc": "文档/报告"}.get(intent, "产品官网"),
            "audience": audience,
            "job_to_be_done": defaults["job_to_be_done"],
            "success_metric": defaults["success_metric"],
        },
        "context": {
            "device": "通用（响应式）",
            "occasion": intent,
            "emotion": {"dark": "沉浸专注", "minimal": "克制专业", "editorial": "叙事质感",
                        "vibrant": "热情有力", "professional": "稳重可信", "techy": "未来科技"}.get(tone, "克制专业"),
        },
        "content": {
            "brand": brand,
            "core_message": prompt[:80],
            "headline": clean_headline(prompt),
            "must_have": must_have,
            "blocks": list(_INTENT_BLOCKS[intent]),
        },
        "style": {
            "tone": tone,
            "reference": _tone_references(tone, intent),
        },
        "constraints": {
            "forbidden": _tone_forbidden(tone),
            "technical": ["单文件 HTML，无外部依赖", "中文排版，含 viewport meta", "语义化标签"],
        },
    }

    return {
        "brief": brief,
        "confidence": round(min(0.85, 0.45 + intent_conf * 0.4), 2),
        "missing_fields": missing,
        "reasoning": f"离线规则引擎：intent={intent}（evidence={evidence or '默认'}），"
                     f"tone={tone}（evidence={tone_ev or '默认 minimal'}）",
        "_engine": "rules",
    }


def _tone_references(tone: str, intent: str) -> List[str]:
    refs = {
        "dark": ["Linear.app", "Vercel.com", "Raycast.com"],
        "minimal": ["Linear.app", "Notion.so", "Stripe.com"],
        "editorial": [" guizang 电子杂志风", "Medium.com", "The Verge"],
        "vibrant": ["Figma.com", "Duolingo.com", "Stripe.press"],
        "professional": ["Stripe.com", "IBM.com", "McKinsey.com"],
        "techy": ["OpenAI.com", "Vercel.com", "HuggingFace.co"],
    }.get(tone, ["Linear.app"])
    if intent == "deck":
        refs = ["guizang-ppt 电子杂志风", "Apple Keynote"] + refs[:1]
    if intent == "dashboard":
        refs = ["Grafana", "Linear Insights", "Vercel Analytics"]
    return refs


def _tone_forbidden(tone: str) -> List[str]:
    base = ["不要 emoji 堆砌当装饰", "不要超过 3 种主色", "不要默认浏览器蓝链接"]
    extra = {
        "dark": ["不要纯黑 #000 背景（用 #0A0A0B 级别的近黑）", "不要低对比灰字（对比度 ≥ 4.5:1）"],
        "minimal": ["不要渐变背景大色块", "不要插画师风格插图"],
        "vibrant": ["不要满屏高饱和（留白呼吸）", "不要彩虹渐变文字"],
        "editorial": ["不要无衬线通篇（标题需衬线对比）", "不要居中对称的 PPT 版式"],
        "professional": ["不要手写体", "不要游戏化元素"],
        "techy": ["不要廉价的发光标题", "不要 3D 挤压文字"],
    }.get(tone, [])
    return base + extra


# ============================================================
# 3. 离线反馈解析（feedback_expert fallback 的真实实现）
# ============================================================

_HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}\b")
_SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(px|rem|%)")

_FEEDBACK_RULES: List[Dict[str, Any]] = [
    # 全局明暗
    {"re": r"深色|暗一?[点些]|dark", "neg": r"浅|亮", "target": "global.theme", "op": "theme_dark",
     "suggestion": "切换为深色主题（背景近黑/文字浅灰/主色提亮）", "confidence": 0.75},
    {"re": r"浅色|亮一?[点些]|light", "neg": r"深", "target": "global.theme", "op": "theme_light",
     "suggestion": "切换为浅色主题（浅底深字）", "confidence": 0.75},
    # 颜色（先判明确方向，通用规则避开含方向的句子）
    {"re": r"浅一?[点些]|亮一?[点些]", "neg": None, "target": "global.colors", "op": "color_lighten",
     "suggestion": "主色整体提亮一档（HSL 亮度 +8%）", "confidence": 0.65},
    {"re": r"深一?[点些]|暗一?[点些]", "neg": None, "target": "global.colors", "op": "color_shift",
     "suggestion": "主色整体加深一档（HSL 亮度 -8%）", "confidence": 0.65},
    {"re": r"颜色|配色|色彩|主色|color", "neg": r"深|浅|亮|暗", "target": "global.colors", "op": "color_shift",
     "suggestion": "主色整体加深/调整一档（HSL 亮度 -8%）", "confidence": 0.6},
    # 圆角
    {"re": r"圆角|更圆|radius", "neg": None, "target": "global.radius", "op": "radius_up",
     "suggestion": "卡片圆角 +4px（更柔和）", "confidence": 0.7},
    {"re": r"锐利|硬朗|直角", "neg": None, "target": "global.radius", "op": "radius_down",
     "suggestion": "圆角减半（更锐利）", "confidence": 0.7},
    # 字号
    {"re": r"字.{0,3}大|大.{0,3}字|标题.{0,4}大|font.?size.{0,6}(up|big)", "neg": r"小一?点",
     "target": "global.font_scale", "op": "font_up", "suggestion": "全局字号 +8%", "confidence": 0.7},
    {"re": r"字.{0,3}小|小.{0,3}字|font.?size.{0,6}(down|small)", "neg": None,
     "target": "global.font_scale", "op": "font_down", "suggestion": "全局字号 -8%", "confidence": 0.7},
    # 间距
    {"re": r"宽松|留白|spacing.{0,6}(up|more)|呼吸", "neg": None,
     "target": "global.spacing", "op": "spacing_up", "suggestion": "区块间距 ×1.2（更宽松）", "confidence": 0.65},
    {"re": r"紧凑|密一?点|spacing.{0,6}(down|less)", "neg": None,
     "target": "global.spacing", "op": "spacing_down", "suggestion": "区块间距 ×0.85（更紧凑）", "confidence": 0.65},
    # 参考某产品
    {"re": r"参考\s*(linear|vercel|stripe|notion|figma|shadcn|apple)", "neg": None,
     "target": "global.reference", "op": "reference_preset", "suggestion": "对齐指定产品的风格预设",
     "confidence": 0.8},
]


def parse_feedback(note: str) -> Dict[str, Any]:
    """口语化反馈 → 结构化 token 变更（离线版）。

    返回与 feedback_expert LLM 版同构：
    {target_element, suggestion, confidence, actionable, tokens_extracted, rules}
    离线策略：宁可信其可用——命中规则即 actionable；完全不命中则 ask_user。
    """
    note = (note or "").strip()
    if not note:
        return {"actionable": False, "ask_user": "反馈内容为空", "confidence": 0.0,
                "target_element": "", "suggestion": "", "tokens_extracted": {}, "rules": []}

    tokens: Dict[str, Any] = {}
    rules_hit: List[str] = []
    suggestions: List[str] = []
    conf = 0.0

    for rule in _FEEDBACK_RULES:
        if re.search(rule["re"], note, re.IGNORECASE) and not (rule["neg"] and re.search(rule["neg"], note, re.IGNORECASE)):
            rules_hit.append(rule["op"])
            suggestions.append(rule["suggestion"])
            conf = max(conf, rule["confidence"])

    # 显式 hex 颜色
    hexes = _HEX_RE.findall(note)
    if hexes:
        tokens["primary_override"] = hexes[0].upper()
        rules_hit.append("hex_color")
        suggestions.append(f"主色覆盖为 {hexes[0].upper()}")
        conf = max(conf, 0.9)

    # 显式字号
    sizes = _SIZE_RE.findall(note)
    if sizes and re.search(r"字号|字体大小|font", note, re.IGNORECASE):
        tokens["font_size_override"] = f"{sizes[0][0]}{sizes[0][1]}"
        rules_hit.append("font_size")
        suggestions.append(f"基础字号设为 {sizes[0][0]}{sizes[0][1]}")
        conf = max(conf, 0.85)

    # 参考产品 → 预设
    m = re.search(r"参考\s*(linear|vercel|stripe|notion|figma|shadcn|apple)", note, re.IGNORECASE)
    if m:
        tokens["reference_preset"] = m.group(1).lower()
        conf = max(conf, 0.8)

    if not rules_hit:
        return {
            "actionable": False,
            "ask_user": "离线解析未能定位反馈（可说明：颜色/字号/间距/圆角/明暗，或给出 hex 值）；"
                        "安装 LLM 依赖后可解析任意口语反馈",
            "confidence": 0.3,
            "target_element": "",
            "suggestion": "",
            "tokens_extracted": {},
            "rules": [],
        }

    return {
        "target_element": "global",
        "suggestion": "；".join(suggestions[:3]),
        "confidence": conf,
        "actionable": True,
        "tokens_extracted": tokens,
        "rules": rules_hit,
    }
