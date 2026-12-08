"""generators · 6 类内容生成器（Html九尾狐 v0.2「多内容」核心）

每个内容类型一个模块，统一契约：
    render(brief: dict, style: dict, assets: dict, report=None) -> str  # 完整单文件 HTML

v0.9.10 起六类都由画廊设计系统（gallery_kit）渲染，页面计划与版式装配共用
generators/_pages.py：版式可以来自画廊配方，文字只来自用户（generators/_content.py）。
每个模块只声明这类产物的角色，以及每个角色从用户内容里取什么。

风格由预设驱动（_tokens.py 的 preset），feedback --revise 通过「改 token → 重渲染」
实现真实迭代。report（可选）让渲染器交代「哪些页出了、哪些没出、哪些是待补充」。
"""

from . import _tokens, _pages
from .archdoc import SPEC as _ARCHDOC
from .dashboard import SPEC as _DASHBOARD
from .deck import SPEC as _DECK
from .doc import SPEC as _DOC
from .landing import SPEC as _LANDING
from .poster import SPEC as _POSTER

_SPECS = {
    "landing": _LANDING, "dashboard": _DASHBOARD, "deck": _DECK, "poster": _POSTER,
    "archdoc": _ARCHDOC, "doc": _DOC,
}


def render(intent: str, brief: dict, style: dict, assets: dict, report: dict | None = None) -> str:
    """按内容类型路由到具体生成器；未知类型兜底 landing。

    style 兼容三种输入：preset dict（含 tokens）/ {"preset": …} / None（用默认预设）。
    """
    preset = style.get("preset") if isinstance(style, dict) and "preset" in style else style
    if not isinstance(preset, dict) or "tokens" not in preset:
        preset = dict(_tokens.get_preset(_tokens.DEFAULT_PRESET))
    return _pages.render(_SPECS.get(intent, _LANDING), brief, preset, assets or {}, report)


__all__ = ["render"]
