"""动效质量门禁（v0.8.7 接入 motion-design-skill，评估见 docs/EVAL-motion-design-skill-20261101.md）。

规则源自 LottieFiles/motion-design-skill（MIT）的 CRITICAL 质量律与时长表，
自研实现并注明来源；「只禁变差」纪律沿用——下列不变量今天全部成立，
门禁的价值是拦住未来的回归：

  * 时长 token 对齐元素类型表（tooltip 80-120 / 按压 120-180 / 图标 150-250 / 卡片 200-350）；
  * 入场 > 退场（用户在意出现的东西）；重量递增（轻 ≤ 中 ≤ 重）；
  * CRITICAL #1：空间位移禁止 linear 缓动——白名单仅 spinner/progress（skill 原文同款例外）；
  * CRITICAL #2：显形不得 opacity-only——必须伴随 transform；
  * 编排预算：stagger 总预算 < 500ms；戏剧性显式揭示 ∈ 600-1200ms；
  * 环境循环必须 ease-in-out/sine（无缝循环禁 linear/过冲）。

v0.9.10 起产物里的动效在画廊设计系统（htmlninefox/gallery_kit.py），不在旧渲染器的共享层里：
下面盯的是设计系统的源码，也就是真正发出去的那一套。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

STATIC = ROOT / "htmlninefox" / "server" / "static"
KIT = ROOT / "htmlninefox" / "gallery_kit.py"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _motion_tokens() -> dict[str, int]:
    """从 motion-system.js 的 root 注入行解析 --motion-*:NNms。"""
    js = _read(STATIC / "motion-system.js")
    tokens = {name: int(ms) for name, ms in
              re.findall(r"--motion-([a-z]+):(\d+)ms", js)}
    assert tokens, "motion-system.js 里一个时长 token 都没扫到，正则可能失效"
    return tokens


def test_duration_tokens_match_element_type_table():
    tokens = _motion_tokens()
    # 元素类型表（motion-design-skill Duration Table）
    assert 80 <= tokens["instant"] <= 120, tokens   # tooltip / 微反馈
    assert 120 <= tokens["feedback"] <= 180, tokens  # 按压 / 开关
    assert 150 <= tokens["enter"] <= 250, tokens     # 图标过渡
    assert 200 <= tokens["panel"] <= 350, tokens     # 卡片进退场
    # 入场 > 退场（Enter > Exit 规则）；重量递增（轻 ≤ 中 ≤ 重）
    assert tokens["enter"] > tokens["exit"], tokens
    assert tokens["instant"] <= tokens["feedback"] <= tokens["enter"] <= tokens["panel"], tokens


def test_no_linear_easing_for_spatial_movement():
    """CRITICAL #1：linear 只留给 spinner/progress——空间位移必须有缓动。"""
    allowed = re.compile(r"spin|progress|marquee", re.IGNORECASE)
    offenders: list[str] = []
    files = list(STATIC.glob("*.css")) + [STATIC / "motion-system.js", KIT]
    for path in files:
        if not path.is_file():
            continue
        for line_no, line in enumerate(
                _read(path).splitlines(), start=1):
            if "linear-gradient" in line:
                continue
            for declaration in re.findall(
                    r"(?:animation|transition):[^;{}\"]+", line):
                if not re.search(r"(?<![-\w])linear(?![\w-])", declaration):
                    continue
                if allowed.search(declaration):
                    continue
                offenders.append(f"{path.name}:{line_no} {declaration.strip()}")
    assert not offenders, (
        f"空间位移用了 linear 缓动（动效导演规则：linear 仅限 spinner/progress）：{offenders}")


def test_reveal_accompanies_transform_and_stays_in_budget():
    """CRITICAL #2 + 编排预算：滚动显形的 transition 写在变化后的状态（.fox-in）上，
    且同时携带 opacity + transform；stagger 上限随动效人格参数化但恒 < 500ms。

    历史教训（0.8.7 实锤）：transition 写在 .fox-reveal 基类时，会被同特异性的交互
    transition 整体覆盖——0.6s 编排静默死亡，显形退化瞬切。写在变化后的状态上天然免疫。
    transition 只列 opacity 和 transform 这两个属性：不写 all，别的属性走各自的交互档。"""
    kit = _read(KIT)
    fox_in = re.search(r"\.fox-reveal\.fox-in\s*\{(.*?)\}", kit, re.S)
    assert fox_in, "找不到 .fox-reveal.fox-in 块——显形结构变了？"
    transition = re.search(r"transition:([^;}]+)", fox_in.group(1))
    assert transition, "fox-in 态没有 transition——显形会退化为瞬切"
    props = transition.group(1)
    assert "opacity" in props and "transform" in props, (
        f"fox-in 的 transition 退化为 opacity-only（CRITICAL #2）：{props.strip()}")
    assert "all" not in props, f"transition 写了 all，别的属性的交互会被拖慢：{props.strip()}"
    assert ".6s" in props, "入场编排不再是 .6s——电影感丢失"
    # stagger 上限参数化：源码用 __CAP__ / __STEP__ 占位，权威值在 _tokens.MOTION_ARCHETYPES
    assert "__CAP__" in kit and "__STEP__" in kit, "stagger 上限 / 间隔的占位符丢失——回退硬编码了？"
    from htmlninefox.generators._tokens import MOTION_ARCHETYPES
    overflow = {name: spec["reveal_cap_ms"] for name, spec in MOTION_ARCHETYPES.items()
                if not (120 <= spec["reveal_cap_ms"] < 500)}
    assert not overflow, f"原型 stagger cap 越出 [120,500) 预算：{overflow}"


def test_ink_in_is_a_dramatic_reveal_not_a_page_load():
    """标题落纸随动效人格原型参数化（0.9.1 风格轴），但恒落在戏剧档（600-1200ms）——
    再快就丢失仪式感。权威值在 _tokens.MOTION_ARCHETYPES；渲染时越界的数收进档内。"""
    kit = _read(KIT)
    assert "animation:fx-ink var(--fx-ink,700ms)" in kit, "标题落纸的时长占位符丢失——回退硬编码了？"
    from htmlninefox.generators import _tokens, render
    offrange = {name: spec["ink_ms"] for name, spec in _tokens.MOTION_ARCHETYPES.items()
                if not (600 <= spec["ink_ms"] <= 1200)}
    assert not offrange, f"原型 ink 时长落在戏剧档之外：{offrange}"
    preset = dict(_tokens.get_preset(_tokens.DEFAULT_PRESET))
    preset["_motion"] = {"ink_ms": 99}
    html = render("deck", {"brief": {"content": {"headline": "动效预算"}}}, preset, {})
    assert 'htmlninefox-motion" content="ink=600;' in html, "越界的时长要收进档内，不能照单全收"


def test_ambient_loops_are_seamless_not_linear():
    """环境循环走向规则：ease-in-out/sine——linear 循环看着像传送带。
    设计系统今天没有环境循环；以后要加，这条先等着。"""
    kit = _read(KIT)
    for declaration in re.findall(r"animation:[^;{}\"]*infinite[^;{}\"]*", kit):
        assert not re.search(r"(?<![-\w])linear(?![\w-])", declaration), declaration
        assert "ease-in-out" in declaration or "sine" in declaration, declaration
