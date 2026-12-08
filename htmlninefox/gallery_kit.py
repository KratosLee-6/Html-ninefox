"""gallery_kit.py · 画廊设计系统（v0.9.10）

画廊里的 19 张模板全部由这一套设计系统生成：一份外壳、一套版式、一套组件，
每个主题一套令牌。起因是一次体检——此前的模板逐张手写，结果是 5 张「归藏系」
其实是同一套版式换了 5 个配色、连文案都一字不差；翻页计数压在页脚上；
内容溢出被裁；页面内容缩在左上角。逐张手写的流程里，这些缺陷每张都要重犯。

四条设计决定：

* **定尺画布** 1280×760，整体缩放贴合视口（幻灯片框架的做法）。页面内一切
  尺寸都是确定的像素——版式不会被视口比例撑破，缩略图与大图是同一幅画。
* **翻页栏在画布之外**（视口底部独立一条，类名保留 nav/counter 以兼容单页
  隔离预览），结构上不可能压住内容。
* **令牌即预设的 11 个 token**（--fox-*）。模板的观感 = 它绑定的预设 + 这套
  组件，所以「画廊里看到的样子」有一份可以带进产物的数据。
* **版式是带内容的函数**，不是静态片段：同一套版式既能渲染画廊里的演示
  内容，也能渲染用户自己的内容。

构建入口在 scripts/build_gallery.py（演示内容在 scripts/gallery_specs.py）；
提交进仓库的 HTML 是它的产物，tests/test_gallery_kit.py 盯着两者一致。
"""
from __future__ import annotations

import html as _html
import math
import random
from pathlib import Path
from typing import Any, Callable

CANVAS_W, CANVAS_H = 1280, 760

# 预设的 11 个 token 之外，每个主题还要给的量
THEME_X_DEFAULTS = {
    "accent2": "#8A8F98",       # 次强调色（图表第二序列、渐变的另一头）
    "deep": "#1A1C22",          # 反色页的底
    "deep_fg": "#F6F5F1",       # 反色页的字
    "track": "-.035em",         # 大标题字距（衬线体给 -.012em 左右）
    "weight": "800",
    "mono": "'JetBrains Mono','SFMono-Regular',Consolas,'Courier New',monospace",
    "shadow": "",               # 空 = 由文字色推导；深色主题给纯黑半透明
    "blend": "multiply",        # 噪点层的混合模式（深色主题用 overlay）
}

SANS = "'Inter','PingFang SC','Microsoft YaHei',sans-serif"


def esc(value: Any) -> str:
    return _html.escape(str(value), quote=True)


def title_html(value: Any) -> str:
    """标题可以是一行字符串（含 <br>/<em>），也可以是多行的列表。

    中文标题交给浏览器自动折行，断出来的形状没法看（「…继续生 / 长」这种孤字）。
    列表形式的每一行是一个不折行的块——在哪里断行是排版的一部分，由写内容的人决定；
    一行放不下不会被悄悄折开，而是溢出，被门禁看见。
    """
    if isinstance(value, (list, tuple)):
        return "".join(f'<span class="ln">{line}</span>' for line in value)
    return str(value)


def theme(preset: dict, **overrides: Any) -> dict:
    """主题 = 预设 token + 少量派生量。`overrides` 里 bg/surface/radius 等
    可以微调（同一家族的两张模板靠底色和圆角拉开），primary/accent 保持预设。"""
    tokens = dict(preset["tokens"])
    x = {k: (list(v) if isinstance(v, list) else v)
         for k, v in THEME_X_DEFAULTS.items()}
    x["deep"] = "#121419" if preset.get("dark") else _darken(tokens["text"])
    x["deep_fg"] = tokens["bg"] if preset.get("dark") else "#F7F5F0"
    if preset.get("dark"):
        x["shadow"] = "rgba(0,0,0,.55)"
        x["blend"] = "overlay"
    if "serif" in tokens["font_display"].lower() or "georgia" in tokens["font_display"].lower():
        x["track"], x["weight"] = "-.012em", "700"
    for key, value in overrides.items():
        if key in tokens:
            tokens[key] = value
        else:
            x[key] = value
    # 反色页上的主色 / 强调色：太暗就提亮；提亮过的按钮字改用深底色
    for key in ("primary", "accent"):
        x[f"deep_{key}"], lifted = _lift_for_deep(tokens[key], x["deep"])
        if key == "primary":
            x["deep_on_primary"] = x["deep"] if lifted else tokens["primary_text"]
    return {"tokens": tokens, "x": x, "dark": bool(preset.get("dark"))}


def _darken(hex_color: str) -> str:
    """把文字色再压暗一档当反色页的底（近黑，但带一点文字色的色相）。"""
    h = hex_color.lstrip("#")
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return "#121419"
    return "#{:02X}{:02X}{:02X}".format(max(8, r // 2), max(9, g // 2), max(12, b // 2))


def _rgb(hex_color: str) -> tuple[int, int, int] | None:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return None


def _luminance(rgb: tuple[int, int, int]) -> float:
    def channel(v: float) -> float:
        v /= 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    r, g, b = (channel(v) for v in rgb)
    return .2126 * r + .7152 * g + .0722 * b


def _lift_for_deep(color: str, deep_bg: str, target: float = 5.0) -> tuple[str, bool]:
    """反色页上的一抹色如果压在深底上看不清，就往白里混到够对比为止（色相不变）。

    返回 (用于反色页的颜色, 是否提亮过)。v0.9.10 首轮里沙丘事务所结尾页的强调字
    是深蓝压深蓝——每张深色页的主色和强调色都要过这一道。
    """
    fg, bg = _rgb(color), _rgb(deep_bg)
    if not fg or not bg:
        return color, False
    lo, hi = _luminance(bg), _luminance(fg)
    if (max(lo, hi) + .05) / (min(lo, hi) + .05) >= target:
        return color, False
    mix = 0.0
    while mix < 1:
        mix += .02
        lifted = tuple(round(c + (255 - c) * mix) for c in fg)
        if (_luminance(lifted) + .05) / (lo + .05) >= target:  # type: ignore[arg-type]
            return "#{:02X}{:02X}{:02X}".format(*lifted), True
    return "#FFFFFF", True


def theme_css(th: dict) -> str:
    fox = "\n".join(f"  --fox-{k}: {v};" for k, v in th["tokens"].items())
    # CSS 自定义属性用连字符：Python 侧的 deep_fg 要写成 --x-deep-fg。
    # v0.9.10 首轮 19 张里所有反色页都是深底黑字，就因为这里写成了 --x-deep_fg。
    x = "\n".join(f"  --x-{k.replace('_', '-')}: {v};" for k, v in th["x"].items())
    shadow = th["x"].get("shadow") or "color-mix(in srgb,var(--fox-text) 18%,transparent)"
    return ":root{\n" + fox + "\n" + x + f"""
  --t-bg:var(--fox-bg);--t-surface:var(--fox-surface);--t-text:var(--fox-text);--t-muted:var(--fox-muted);
  --t-primary:var(--fox-primary);--t-on-primary:var(--fox-primary_text);--t-accent:var(--fox-accent);
  --t-body:var(--fox-font_body);--t-display:var(--fox-font_display);
  --t-line:color-mix(in srgb,var(--fox-text) 12%,transparent);
  --t-line-strong:color-mix(in srgb,var(--fox-text) 24%,transparent);
  --t-soft:color-mix(in srgb,var(--fox-primary) 11%,transparent);
  --t-accent-soft:color-mix(in srgb,var(--fox-accent) 16%,transparent);
  --t-grid:color-mix(in srgb,var(--fox-text) 6.5%,transparent);
  --t-dot:color-mix(in srgb,var(--fox-text) 16%,transparent);
  --x-shadow:{shadow};
}}"""


# ----------------------------------------------------------------------------
# CSS —— 外壳
# ----------------------------------------------------------------------------
SHELL_CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{height:100%;overflow:hidden}
body{display:grid;grid-template-rows:minmax(0,1fr) auto;background:var(--t-bg);color:var(--t-text);
  font-family:var(--t-body);font-size:18px;line-height:1.6;-webkit-font-smoothing:antialiased;
  text-rendering:optimizeLegibility}
.stage{position:relative;overflow:hidden;background:var(--t-bg)}
.canvas{position:absolute;left:50%;top:50%;width:1280px;height:760px;transform-origin:center center}
.page{position:absolute;inset:0;display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr);
  background:var(--t-bg);color:var(--t-text);opacity:0;transform:translateY(18px);pointer-events:none;z-index:0;
  transition:opacity .18s ease,transform .26s cubic-bezier(.2,.8,.2,1)}
.page.on{opacity:1;transform:none;pointer-events:auto;z-index:1}
.page.deep{--t-bg:var(--x-deep);--t-text:var(--x-deep-fg);
  --t-primary:var(--x-deep-primary);--t-on-primary:var(--x-deep-on-primary);--t-accent:var(--x-deep-accent);
  --t-muted:color-mix(in srgb,var(--x-deep-fg) 64%,var(--x-deep));
  --t-surface:color-mix(in srgb,var(--x-deep-fg) 9%,var(--x-deep));
  --t-line:color-mix(in srgb,var(--x-deep-fg) 16%,transparent);
  --t-line-strong:color-mix(in srgb,var(--x-deep-fg) 30%,transparent);
  --t-grid:color-mix(in srgb,var(--x-deep-fg) 9%,transparent);--t-dot:color-mix(in srgb,var(--x-deep-fg) 22%,transparent)}
.bg{position:absolute;inset:0;overflow:hidden;pointer-events:none;z-index:0}
.bg>*{position:absolute;display:block}
.fg{position:relative;z-index:1;display:grid;grid-template-columns:repeat(12,minmax(0,1fr));
  grid-template-rows:auto minmax(0,1fr) auto;gap:20px 24px;padding:44px 72px 36px;min-width:0;min-height:0}
.fg.bare{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr);padding:0}
.lay{grid-column:1/-1;grid-row:2;display:grid;min-width:0;min-height:0}
.fill{display:grid;align-content:center;min-height:0}
a{color:inherit;text-decoration:none}
.nav.deckbar{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:16px;height:46px;padding:0 26px;
  background:var(--t-bg);color:var(--t-muted);font-size:13px;border-top:1px solid var(--t-line)}
.deckbar .brand{font-weight:700;color:var(--t-text);letter-spacing:.01em}
.deckbar .counter{justify-self:center;font-variant-numeric:tabular-nums;letter-spacing:.16em}
.deckbar .pager{justify-self:end;display:flex;gap:8px}
.deckbar .pager button{display:grid;place-items:center;width:38px;height:29px;border:1px solid var(--t-line-strong);
  background:var(--t-surface);color:var(--t-text);border-radius:8px;font:700 15px/1 var(--t-body);cursor:pointer;
  transition:border-color .14s ease,color .14s ease}
.deckbar .pager button:hover{border-color:var(--t-primary);color:var(--t-primary)}
.deckbar .pager button:focus-visible{outline:2px solid var(--t-primary);outline-offset:2px}
.head{grid-column:1/-1;grid-row:1;display:flex;justify-content:space-between;align-items:center;min-height:18px}
.head-r{display:flex;gap:18px;align-items:center;font-size:12.5px;font-weight:600;letter-spacing:.16em;
  text-transform:uppercase;color:var(--t-muted);white-space:nowrap}
.foot{grid-column:1/-1;grid-row:3;display:flex;justify-content:space-between;align-items:center;gap:24px;
  font-size:13px;line-height:1.35;color:var(--t-muted);padding-top:12px;border-top:1px solid var(--t-line)}
.foot .in{display:inline-flex;gap:16px;align-items:center;flex-wrap:wrap}
@media (prefers-reduced-motion: reduce){.page{transition:none}}
"""

# CSS —— 字体
TYPE_CSS = """
h1,h2,h3{font-family:var(--t-display);text-wrap:balance;line-break:strict}
.disp{font-family:var(--t-display);font-weight:var(--x-weight);font-size:84px;line-height:1.06;
  letter-spacing:var(--x-track);text-wrap:balance;line-break:strict}
.disp em{font-style:normal;color:var(--t-primary)}
.ln{display:block;white-space:nowrap}
.disp.xl{font-size:100px;line-height:1.04}
.h1{font-size:52px;line-height:1.12;font-weight:var(--x-weight);letter-spacing:calc(var(--x-track) * .7);
  text-wrap:balance;line-break:strict}
.h2{font-size:38px;line-height:1.2;font-weight:var(--x-weight);letter-spacing:calc(var(--x-track) * .5)}
.h3{font-size:26px;line-height:1.3;font-weight:700}
.lead{font-size:22px;line-height:1.62;color:var(--t-muted);text-wrap:pretty;line-break:strict}
.p{font-size:18px;line-height:1.75;color:var(--t-muted);text-wrap:pretty;line-break:strict}
.small{font-size:15px;line-height:1.6;color:var(--t-muted)}
.num{font-variant-numeric:tabular-nums}
.mono{font-family:var(--x-mono)}
b,strong{font-weight:700}
"""

# CSS —— 组件
COMP_CSS = """
.eyebrow{display:inline-flex;align-items:center;gap:12px;font-size:13px;font-weight:700;letter-spacing:.2em;
  text-transform:uppercase;color:var(--t-primary);line-height:1;white-space:nowrap}
.eyebrow::before{content:"";flex:none;width:24px;height:2px;border-radius:2px;background:currentColor}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:10px;height:50px;padding:0 28px;
  border-radius:calc(var(--fox-radius) + 4px);background:var(--t-primary);color:var(--t-on-primary);
  font:600 17px/1 var(--t-body);white-space:nowrap;
  box-shadow:0 1px 2px var(--x-shadow),0 12px 28px -10px color-mix(in srgb,var(--t-primary) 55%,transparent)}
.btn.ghost{background:transparent;color:var(--t-text);box-shadow:inset 0 0 0 1.5px var(--t-line-strong)}
.btn.sm{height:36px;padding:0 16px;font-size:14.5px;border-radius:calc(var(--fox-radius) + 2px)}
.btn.ac{background:var(--t-accent);color:var(--t-bg);
  box-shadow:0 1px 2px var(--x-shadow),0 12px 28px -10px color-mix(in srgb,var(--t-accent) 60%,transparent)}
.ic{display:block;flex:none}
.pill{display:inline-flex;align-items:center;gap:6px;height:26px;padding:0 11px;border-radius:999px;
  background:var(--t-soft);color:var(--t-primary);font-size:13.5px;font-weight:700;white-space:nowrap;line-height:1}
.pill.acc{background:var(--t-accent-soft);color:var(--t-accent)}
.pill.ok{background:color-mix(in srgb,#2E9E6B 16%,transparent);color:#1F7A52}
.pill.warn{background:color-mix(in srgb,#D9803B 20%,transparent);color:#A5561C}
.pill.bad{background:color-mix(in srgb,#D64545 15%,transparent);color:#A82F2F}
.card{position:relative;background:var(--t-surface);border:1px solid var(--t-line);
  border-radius:var(--fox-radius);box-shadow:0 1px 2px var(--x-shadow),0 18px 40px -28px var(--x-shadow)}
.card.flat{box-shadow:none}
.ico{width:46px;height:46px;border-radius:calc(var(--fox-radius) + 4px);background:var(--t-soft);
  color:var(--t-primary);display:grid;place-items:center;flex:none}
.ico.acc{background:var(--t-accent-soft);color:var(--t-accent)}
.no{font-family:var(--x-mono);font-size:14px;font-weight:700;letter-spacing:.08em;color:var(--t-primary)}
.kbd{display:inline-block;min-width:24px;padding:2px 8px;border-radius:6px;border:1px solid var(--t-line-strong);
  border-bottom-width:2px;background:var(--t-surface);font:600 13px/1.5 var(--x-mono);color:var(--t-text);
  text-align:center;vertical-align:1px}
.avs{display:flex}
.av{width:36px;height:36px;border-radius:50%;display:grid;place-items:center;font-size:14px;font-weight:700;
  color:#fff;border:2px solid var(--t-surface);margin-left:-10px;background:var(--t-primary)}
.av:first-child{margin-left:0}
.av.a{background:var(--t-accent)}.av.b{background:var(--x-accent2)}.av.c{background:var(--t-muted)}
.tbl{width:100%;border-collapse:separate;border-spacing:0;font-size:16.5px;background:var(--t-surface);
  border:1px solid var(--t-line);border-radius:var(--fox-radius);overflow:hidden}
.tbl th{text-align:left;font-size:12.5px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;
  color:var(--t-muted);padding:13px 20px;border-bottom:1px solid var(--t-line-strong);
  background:color-mix(in srgb,var(--t-text) 3.5%,transparent);white-space:nowrap}
.tbl td{padding:13px 20px;border-bottom:1px solid var(--t-line);vertical-align:middle;line-height:1.4}
.tbl tr:last-child td{border-bottom:0}
.tbl tr.hi td{background:var(--t-soft)}
.tbl .mono{font-size:15px;font-weight:600}
.tbl .r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tbl .muted{color:var(--t-muted)}
.mini{display:grid;gap:7px;width:100%;font:500 13px/1.5 var(--x-mono);color:var(--t-muted);
  border-top:1px solid var(--t-line);padding-top:14px}
.snip .ok{color:#2E9E6B;font-weight:700}.snip .ac{color:var(--t-accent);font-weight:700}
.snip .pr{color:var(--t-primary);font-weight:700}
.logos{display:flex;flex-wrap:wrap;gap:14px 34px;align-items:center}
.logos span{font-size:17px;font-weight:800;letter-spacing:.06em;color:var(--t-muted);opacity:.85;white-space:nowrap}
/* ---- 产品界面假窗 ---- */
.win{background:#FCFCFD;border:1px solid color-mix(in srgb,var(--t-text) 20%,transparent);border-radius:14px;
  overflow:hidden;box-shadow:0 2px 4px var(--x-shadow),0 34px 80px -30px var(--x-shadow);color:#1D2129}
.win.dark{background:#0F1218;color:#E6E8EC;border-color:rgba(255,255,255,.1)}
.win-bar{display:flex;align-items:center;gap:8px;height:38px;padding:0 16px;
  border-bottom:1px solid rgba(0,0,0,.07);background:rgba(0,0,0,.025)}
.win.dark .win-bar{border-bottom-color:rgba(255,255,255,.08);background:rgba(255,255,255,.03)}
.win-bar i{width:11px;height:11px;border-radius:50%}
.win-bar i:nth-child(1){background:#FF5F57}.win-bar i:nth-child(2){background:#FEBC2E}.win-bar i:nth-child(3){background:#28C840}
.win-title{margin-left:10px;font-size:13px;color:rgba(0,0,0,.45);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.win.dark .win-title{color:rgba(255,255,255,.45)}
.win-body{padding:18px}
.ui{display:grid;grid-template-columns:138px minmax(0,1fr);min-height:0}
.ui-side{border-right:1px solid rgba(0,0,0,.07);padding:14px 10px;display:flex;flex-direction:column;font-size:13.5px}
.win.dark .ui-side{border-right-color:rgba(255,255,255,.08)}
.ui-logo{display:flex;align-items:center;gap:9px;font-weight:800;font-size:14.5px;padding:0 10px 18px}
.ui-logo i{width:22px;height:22px;border-radius:6px;background:var(--t-primary);flex:none}
.ui-item{display:flex;align-items:center;gap:9px;padding:7px 10px;border-radius:7px;color:rgba(29,33,41,.62);
  font-weight:600;white-space:nowrap}
.win.dark .ui-item{color:rgba(230,232,236,.62)}
.ui-item.on{background:color-mix(in srgb,var(--t-primary) 13%,transparent);color:var(--t-primary)}
.ui-main{padding:16px 18px;display:grid;gap:14px;align-content:start;min-width:0}
.ui-h{display:flex;justify-content:space-between;align-items:center;font-size:15px;font-weight:700}
.ui-h .ui-tab{font-size:12px;font-weight:600;padding:5px 10px;border-radius:999px;
  background:color-mix(in srgb,var(--t-primary) 13%,transparent);color:var(--t-primary)}
.ui-kpis{display:grid;grid-template-columns:repeat(var(--n,3),minmax(0,1fr));gap:9px}
.ui-kpi{border:1px solid rgba(0,0,0,.08);border-radius:10px;padding:11px 12px;display:grid;gap:2px;min-width:0}
.win.dark .ui-kpi{border-color:rgba(255,255,255,.09)}
.ui-kpi span{font-size:12px;color:rgba(29,33,41,.55);white-space:nowrap}
.win.dark .ui-kpi span{color:rgba(230,232,236,.55)}
.ui-kpi b{font-size:22px;line-height:1.2;font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.ui-kpi em{font-size:12px;font-style:normal;font-weight:700;color:#1F9A6C}
.win.dark .ui-kpi em{color:#4BD6A4}
.ui-kpi em.dn{color:#D64545}
.ui-panel{border:1px solid rgba(0,0,0,.08);border-radius:10px;padding:14px 16px;display:grid;gap:10px}
.win.dark .ui-panel{border-color:rgba(255,255,255,.09)}
.ui-panel .ui-h{font-size:13.5px}
.sk{height:9px;border-radius:5px;background:rgba(0,0,0,.085)}
.win.dark .sk{background:rgba(255,255,255,.1)}
.sk.a{background:color-mix(in srgb,var(--t-primary) 48%,transparent)}
.sk.acc{background:color-mix(in srgb,var(--t-accent) 62%,transparent)}
.sk.w60{width:60%}.sk.w75{width:75%}.sk.w40{width:40%}.sk.w88{width:88%}.sk.w30{width:30%}
.coderow{display:grid;grid-template-columns:44px minmax(0,1fr) 112px 52px;gap:10px;align-items:center;
  font-size:13.5px;padding:8px 0;border-bottom:1px solid rgba(0,0,0,.07)}
.coderow:last-child{border-bottom:0}
.coderow b{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.coderow .mono{color:var(--t-primary)}
.coderow .tr{height:8px;border-radius:999px;background:rgba(0,0,0,.08);overflow:hidden}
.coderow .tr i{display:block;height:100%;border-radius:999px;background:var(--t-primary)}
.coderow em{font-style:normal;color:rgba(29,33,41,.5);text-align:right;font-variant-numeric:tabular-nums}
.ui-tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.ui-tile{display:grid;gap:6px;padding:7px;min-width:0;border:1px solid rgba(0,0,0,.08);border-radius:10px;background:#fff}
.win.dark .ui-tile{border-color:rgba(255,255,255,.09);background:rgba(255,255,255,.04)}
.ui-tile .thumb{height:48px;padding:6px 8px;border-radius:6px;overflow:hidden;background:var(--t-soft);display:grid;gap:4px;align-content:center}
.ui-tile .thumb i{display:block;height:4px;border-radius:2px;background:color-mix(in srgb,var(--t-text) 24%,transparent)}
.ui-tile .th-deck{grid-template-columns:1.2fr 1fr;grid-template-rows:auto auto;gap:5px 7px}
.ui-tile .th-deck i:nth-child(1){height:7px;width:90%;background:var(--t-primary)}
.ui-tile .th-deck i:nth-child(2){width:64%}
.ui-tile .th-deck i:nth-child(3){grid-column:2;grid-row:1/3;height:100%;border-radius:3px;
  background:color-mix(in srgb,var(--t-primary) 34%,transparent)}
.ui-tile .th-site{justify-items:center}
.ui-tile .th-site i:nth-child(1){width:24%}
.ui-tile .th-site i:nth-child(2){width:94%;height:7px;background:var(--t-primary)}
.ui-tile .th-site i:nth-child(3){width:72%}
.ui-tile .th-site i:nth-child(4){width:22%;height:8px;border-radius:999px;background:var(--t-primary)}
.ui-tile .th-board{grid-template-columns:repeat(3,minmax(0,1fr));grid-template-rows:12px 18px}
.ui-tile .th-board i{height:100%;border-radius:3px;background:color-mix(in srgb,var(--t-text) 13%,transparent)}
.ui-tile .th-board i:nth-child(1){background:var(--t-primary);opacity:.8}
.ui-tile .th-board i:nth-child(4){grid-column:1/4;background-color:color-mix(in srgb,var(--t-text) 7%,transparent);
  background-image:repeating-linear-gradient(90deg,color-mix(in srgb,var(--t-primary) 60%,transparent) 0 6px,transparent 6px 12px);
  background-size:100% 50%;background-position:left bottom;background-repeat:no-repeat}
.ui-tile .th-poster{grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;align-content:stretch;gap:3px;padding:5px}
.ui-tile .th-poster i{height:100%;border-radius:2px;background:var(--t-primary);opacity:.85}
.ui-tile .th-poster i:nth-child(2){opacity:.25}
.ui-tile .th-poster i:nth-child(3){opacity:.42}
.ui-tile .th-poster i:nth-child(4){opacity:.62}
.ui-tile .th-arch{grid-template-columns:repeat(3,minmax(0,1fr));grid-template-rows:repeat(3,1fr);gap:4px 7px}
.ui-tile .th-arch i{height:100%;border-radius:3px;border:1px solid color-mix(in srgb,var(--t-primary) 55%,transparent);
  background:color-mix(in srgb,var(--t-primary) 14%,transparent)}
.ui-tile .th-arch i:nth-child(1){grid-column:1/4;background:var(--t-primary);border-color:var(--t-primary)}
.ui-tile .th-arch i:nth-child(5){grid-column:1/4}
.ui-tile .th-manual{grid-template-columns:24% 1fr;grid-template-rows:auto auto auto;gap:5px 7px}
.ui-tile .th-manual i:nth-child(-n+3){grid-column:1;background:color-mix(in srgb,var(--t-text) 20%,transparent)}
.ui-tile .th-manual i:nth-child(1){grid-row:1}
.ui-tile .th-manual i:nth-child(2){grid-row:2}
.ui-tile .th-manual i:nth-child(3){grid-row:3}
.ui-tile .th-manual i:nth-child(n+4){grid-column:2}
.ui-tile .th-manual i:nth-child(4){grid-row:1;height:7px;width:84%;background:var(--t-primary)}
.ui-tile .th-manual i:nth-child(5){grid-row:2;width:96%}
.ui-tile .th-manual i:nth-child(6){grid-row:3;width:68%}
.ui-tile .th-name{display:flex;justify-content:space-between;align-items:baseline;gap:8px;padding:0 3px;
  font-size:12.5px;min-width:0}
.ui-tile .th-name b{font-weight:650;white-space:nowrap}
.ui-tile .th-name em{font-style:normal;color:rgba(29,33,41,.5);font-variant-numeric:tabular-nums;white-space:nowrap}
.win.dark .ui-tile .th-name em{color:rgba(230,232,236,.5)}
.term{background:#15181D;color:#D7DBE2;border-radius:12px;overflow:hidden;
  box-shadow:0 2px 4px var(--x-shadow),0 30px 70px -30px var(--x-shadow)}
.term .win-bar{background:rgba(255,255,255,.035);border-bottom-color:rgba(255,255,255,.07)}
.term .win-title{color:rgba(255,255,255,.45)}
.term-body{padding:18px 20px;font:500 14px/1.85 var(--x-mono);white-space:pre;overflow:hidden}
.term-body .p{color:#49B894}.term-body .d{color:#7C8596}.term-body .k{color:#8AB8F5}.term-body .s{color:#E8C07D}
.term-body .o{color:#E6E8EC}
/* ---- 图表 ---- */
.chart{display:grid;gap:6px;min-width:0}
.chart .xlab{display:flex;justify-content:space-between;font-size:12.5px;color:var(--t-muted)}
.chart .xlab span{flex:1;text-align:center;white-space:nowrap}
.ln-area{fill:var(--t-primary);opacity:.14}
.ln-line{fill:none;stroke:var(--t-primary);stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}
.ln-dot{fill:var(--t-surface);stroke:var(--t-primary);stroke-width:2.6}
.ln-grid{stroke:var(--t-line);stroke-width:1;vector-effect:non-scaling-stroke}
.ln-grid.strong{stroke:var(--t-line-strong)}
.bars{display:flex;align-items:flex-end;gap:12px}
.bcol{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:7px;height:100%}
.bcol .bv{font-size:13px;font-weight:700;font-variant-numeric:tabular-nums;color:var(--t-muted);line-height:1}
.b{width:100%;max-width:44px;border-radius:7px 7px 3px 3px;background:color-mix(in srgb,var(--t-primary) 40%,var(--t-surface))}
.b.acc{background:var(--t-accent)}.b.soft{background:color-mix(in srgb,var(--t-primary) 18%,var(--t-surface))}
.donut{position:relative;display:grid;place-items:center;flex:none}
.donut svg{position:absolute;inset:0}
.donut-c{display:grid;gap:1px;text-align:center;position:relative}
.donut-c b{font-size:30px;line-height:1.1;font-variant-numeric:tabular-nums;letter-spacing:calc(var(--x-track) * .6)}
.donut-c span{font-size:12.5px;color:var(--t-muted);white-space:nowrap}
.legend{display:grid;gap:10px;font-size:15px}
.legend span{display:flex;align-items:center;gap:10px;color:var(--t-muted)}
.legend i{width:11px;height:11px;border-radius:3px;background:var(--t-primary);flex:none}
.legend b{margin-left:auto;color:var(--t-text);font-variant-numeric:tabular-nums}
.funnel{display:grid;align-content:center;height:100%}
.fn-row{display:grid;grid-template-columns:max-content minmax(0,1fr) 64px;gap:18px;align-items:center;font-size:15.5px}
.fn-row+.fn-row{margin-top:14px}
.fn-track{height:30px;border-radius:8px;background:color-mix(in srgb,var(--t-text) 6%,transparent);overflow:hidden}
.fn-track i{display:block;height:100%;border-radius:8px;background:color-mix(in srgb,var(--t-primary) 72%,var(--t-surface))}
.fn-row:first-child .fn-track i{background:var(--t-primary)}
.fn-val{text-align:right;font-variant-numeric:tabular-nums;font-weight:700}
.fn-row span:first-child{color:var(--t-muted);white-space:nowrap}
.segbar{display:flex;height:16px;border-radius:999px;overflow:hidden;gap:3px}
.segbar i{display:block;height:100%;border-radius:999px}
/* ---- 设备 ---- */
.reader{width:360px;aspect-ratio:3/4;border-radius:22px;background:#1B1C1F;padding:14px;
  box-shadow:0 2px 4px var(--x-shadow),0 44px 90px -34px var(--x-shadow),inset 0 0 0 1.5px rgba(255,255,255,.14)}
.reader .scr{width:100%;height:100%;border-radius:12px;background:#E9E6DC;padding:30px 28px;overflow:hidden;
  display:grid;gap:9px;align-content:start;color:#25231F}
.reader .scr h4{font:700 24px/1.25 var(--t-display);margin-bottom:10px;letter-spacing:.01em}
.reader .scr i{display:block;height:7px;border-radius:4px;background:rgba(37,35,31,.2)}
.phone{width:232px;aspect-ratio:9/19;border-radius:34px;background:#15171B;padding:10px;
  box-shadow:0 2px 4px var(--x-shadow),0 40px 80px -34px var(--x-shadow),inset 0 0 0 1.5px rgba(255,255,255,.14)}
.phone .scr{width:100%;height:100%;border-radius:26px;background:#F6F6F8;padding:26px 16px 16px;overflow:hidden;
  display:grid;gap:10px;align-content:start;color:#1D2129}
.phone .notch{width:84px;height:22px;border-radius:999px;background:#15171B;justify-self:center;margin-bottom:4px}
/* ---- 装饰层 ---- */
.glow{border-radius:50%}
.bg-grid{inset:0;background-image:linear-gradient(var(--t-grid) 1px,transparent 1px),
  linear-gradient(90deg,var(--t-grid) 1px,transparent 1px);background-size:64px 64px;
  -webkit-mask-image:radial-gradient(ellipse at var(--mx,70%) var(--my,30%),black 10%,transparent 76%);
  mask-image:radial-gradient(ellipse at var(--mx,70%) var(--my,30%),black 10%,transparent 76%)}
.bg-dots{inset:0;background-image:radial-gradient(var(--t-dot) 1.3px,transparent 1.4px);background-size:22px 22px;
  -webkit-mask-image:linear-gradient(var(--md,180deg),black 20%,transparent 90%);
  mask-image:linear-gradient(var(--md,180deg),black 20%,transparent 90%)}
.bg-noise{inset:0;opacity:.06;mix-blend-mode:var(--x-blend);
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='180' height='180'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%25' height='100%25' filter='url(%23n)'/></svg>")}
.art{inset:0;width:100%;height:100%}
.art.box{inset:auto}
.wm{font-family:var(--t-display);font-weight:900;font-size:560px;line-height:.8;letter-spacing:calc(var(--x-track) * 2);
  color:var(--t-text);opacity:.045;white-space:nowrap;user-select:none}
"""

# CSS —— 版式
LAYOUT_CSS = """
.actions{display:flex;flex-wrap:wrap;gap:14px;margin-top:36px}
.cover{grid-row:1/-1;display:grid;grid-template-columns:minmax(0,7.4fr) minmax(0,4.6fr);gap:48px;align-items:center;
  height:100%;padding:64px 80px 56px}
.cover .disp{font-size:80px}
.cov-visual>.win{width:calc(100% + 60px);max-width:none;margin-right:-60px}
.cov-visual>.term{width:calc(100% + 40px);max-width:none;margin-right:-40px}
.cover.no-visual{grid-template-columns:minmax(0,1fr);padding-right:300px}
.cover.no-visual .disp{font-size:96px}
.cover .disp{margin:28px 0 24px}
.cover .lead{max-width:30em}
.cov-visual{display:grid;place-items:center;min-width:0}
.cov-visual>*{max-width:100%}
.statement{align-self:center;display:grid;gap:26px;justify-items:start;max-width:1080px;padding-bottom:6px}
.statement .note{display:flex;gap:14px 30px;flex-wrap:wrap;font-size:16px;color:var(--t-muted)}
.stack{display:grid;grid-template-rows:auto minmax(0,1fr);gap:30px;height:100%;min-height:0}
.sec-head{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,5fr);gap:48px;align-items:end}
.sec-head.one{grid-template-columns:minmax(0,1fr)}
.sec-head .h1{margin-top:0}
.sec-head .lead{font-size:20px;line-height:1.6;padding-bottom:6px}
.sec-head.center{grid-template-columns:minmax(0,1fr);justify-items:center;text-align:center;max-width:880px;
  margin:0 auto;gap:0}
.sec-head.center .lead{padding:6px 0 0}
.tiles{display:grid;gap:18px;min-height:0}
.tiles.c2{grid-template-columns:repeat(2,minmax(0,1fr))}
.tiles.c3{grid-template-columns:repeat(3,minmax(0,1fr))}
.tiles.c4{grid-template-columns:repeat(4,minmax(0,1fr))}
.tiles>.tile{min-height:0;padding:26px 28px;display:flex;flex-direction:column;gap:12px;overflow:hidden}
.tile .tail{flex:1;min-height:0;display:grid;margin-top:auto}
.snip{display:grid;gap:9px;align-content:center;min-height:0;overflow:hidden;padding:14px 16px;
  border:1px solid var(--t-line);border-radius:calc(var(--fox-radius) + 6px);
  background:color-mix(in srgb,var(--t-text) 4.5%,transparent);font:500 14px/1.5 var(--x-mono);color:var(--t-muted)}
.snip>div{padding:3px 0}
.snip .row{display:flex;justify-content:space-between;gap:12px;align-items:center}
.snip .row .pill{height:22px;font-size:12px}
.snip .hl{margin:0 -16px;padding:3px 16px;background:var(--t-soft)}
.tile h3{font-size:23px;line-height:1.25}
.tile p{font-size:16px;line-height:1.65;color:var(--t-muted);text-wrap:pretty}
.tile.span2{grid-column:span 2}
.tile.acc{background:var(--x-deep);color:var(--x-deep-fg);border-color:transparent}
.tile.acc p{color:color-mix(in srgb,var(--x-deep-fg) 68%,var(--x-deep))}
.tile.acc .ico{background:color-mix(in srgb,var(--x-deep-fg) 13%,transparent);color:var(--t-accent)}
.tile.acc .no{color:var(--t-accent)}
.split{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:72px;align-items:center;
  height:100%;min-height:0}
.split.rev{grid-template-columns:minmax(0,6fr) minmax(0,5fr)}
.split .h1{margin-bottom:18px}
.sp-visual{min-width:0;display:grid;place-items:center}
.sp-visual>*{max-width:100%}
.points{list-style:none;display:grid;gap:18px;margin-top:32px}
.points li{display:grid;grid-template-columns:44px minmax(0,1fr);gap:16px;align-items:start}
.points .ico{width:44px;height:44px}
.points b{display:block;font-size:19px;line-height:1.4}
.points span{display:block;font-size:16px;line-height:1.55;color:var(--t-muted);margin-top:3px;text-wrap:pretty}
.show-stage{position:relative;display:grid;place-items:center;min-height:0}
.show-stage>.win,.show-stage>.term{width:min(820px,100%)}
.float{position:absolute;z-index:2;padding:14px 18px;border-radius:calc(var(--fox-radius) + 4px);display:grid;gap:2px;
  box-shadow:0 1px 2px var(--x-shadow),0 24px 50px -20px var(--x-shadow)}
.float b{font-size:24px;line-height:1.1;font-variant-numeric:tabular-nums;letter-spacing:calc(var(--x-track) * .6)}
.float span{font-size:13.5px;color:var(--t-muted);white-space:nowrap}
.float.f-tl{left:0;top:4%}.float.f-br{right:0;bottom:5%}.float.f-tr{right:0;top:6%}.float.f-bl{left:0;bottom:8%}
.stats{display:grid;gap:18px;min-height:0}
.stats.c3{grid-template-columns:repeat(3,minmax(0,1fr))}
.stats.c4{grid-template-columns:repeat(4,minmax(0,1fr))}
.stat{padding:26px 30px;display:flex;flex-direction:column;gap:10px;min-height:0}
.stat .v{font-family:var(--t-display);font-size:60px;font-weight:var(--x-weight);line-height:1;
  letter-spacing:calc(var(--x-track) * .6);font-variant-numeric:tabular-nums;white-space:nowrap}
.stat .v small{font-size:.4em;font-weight:700;letter-spacing:0;margin-left:6px;color:var(--t-muted)}
.stat .l{font-size:15.5px;color:var(--t-muted);line-height:1.4}
.stat-chart{flex:1;min-height:0;display:grid;margin:8px 0 4px}
.stat-chart .spark{display:block;width:100%;height:100%}
.spark{display:block}
.stat .d{display:flex;align-items:center;justify-content:space-between;gap:12px}
.steps{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));align-content:center;gap:0 8px;height:100%}
.step{position:relative;padding:0 28px 0 0;min-width:0}
.step .n{position:relative;z-index:1;width:54px;height:54px;border-radius:50%;display:grid;place-items:center;
  background:var(--t-primary);color:var(--t-on-primary);font-weight:800;font-size:20px;
  font-variant-numeric:tabular-nums;box-shadow:0 0 0 8px var(--t-bg)}
.step::after{content:"";position:absolute;left:54px;right:0;top:26px;height:2px;background:var(--t-line-strong)}
.step:last-child::after{display:none}
.step h3{font-size:23px;margin-top:26px}
.step p{font-size:16.5px;line-height:1.65;color:var(--t-muted);margin-top:8px;text-wrap:pretty}
.step .pill{margin-top:14px}
.compare{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:18px;min-height:0}
.plan{padding:26px 28px;display:flex;flex-direction:column;gap:12px;min-height:0}
.plan h3{font-size:24px}
.plan .price{font-family:var(--t-display);font-size:44px;font-weight:var(--x-weight);line-height:1;
  letter-spacing:calc(var(--x-track) * .6);font-variant-numeric:tabular-nums;white-space:nowrap}
.plan .price small{font-size:16px;font-weight:600;color:var(--t-muted);letter-spacing:0;margin-left:4px}
.plan ul{list-style:none;display:grid;gap:9px;margin:6px 0 auto;font-size:16px;color:var(--t-muted)}
.plan li{display:grid;grid-template-columns:18px minmax(0,1fr);gap:8px;align-items:start;line-height:1.5}
.plan li svg{width:18px;height:18px;color:var(--t-primary);margin-top:2px}
.plan.hot{border-color:var(--t-primary);box-shadow:0 0 0 1.5px var(--t-primary),0 18px 40px -24px var(--x-shadow)}
.plan.dark{background:var(--x-deep);color:var(--x-deep-fg);border-color:transparent}
.plan.dark li{color:color-mix(in srgb,var(--x-deep-fg) 70%,var(--x-deep))}
.plan.dark li svg{color:var(--t-accent)}
.plan .btn{margin-top:12px}
.tl{position:relative;display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));padding-top:54px;
  align-content:center;height:100%}
.tl::before{content:"";position:absolute;left:0;right:0;top:79px;height:2px;background:var(--t-line-strong)}
.tl>div{position:relative;padding:0 26px 0 0;min-width:0}
.tl .yr{position:absolute;top:-54px;left:0;font-family:var(--t-display);font-size:30px;line-height:1;
  font-weight:var(--x-weight);letter-spacing:calc(var(--x-track) * .6);color:var(--t-primary);
  font-variant-numeric:tabular-nums;white-space:nowrap}
.tl i{position:absolute;left:0;top:19px;width:16px;height:16px;border-radius:50%;background:var(--t-bg);
  border:3px solid var(--t-primary)}
.tl i.done{background:var(--t-primary)}
.tl h3{font-size:21px;margin-top:54px}
.tl p{font-size:15.5px;line-height:1.6;color:var(--t-muted);margin-top:6px;text-wrap:pretty}
.quote{display:grid;grid-template-columns:minmax(0,8fr) minmax(0,4fr);gap:64px;align-items:center;height:100%}
.quote blockquote{font-family:var(--t-display);font-size:44px;line-height:1.34;font-weight:var(--x-weight);
  letter-spacing:calc(var(--x-track) * .4);text-wrap:balance}
.quote blockquote::before{content:"「";color:var(--t-primary)}
.quote blockquote::after{content:"」";color:var(--t-primary)}
.quote .who{display:grid;gap:14px;justify-items:start}
.quote .who b{font-size:18px;display:block}
.quote .who span{font-size:15px;color:var(--t-muted);display:block}
.works{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px;min-height:0}
.work{display:grid;grid-template-rows:minmax(0,1fr) auto;min-height:0;overflow:hidden}
.work .artbox{position:relative;min-height:0;overflow:hidden}
.work .artbox>*{position:absolute;inset:0;width:100%;height:100%}
.work figcaption{padding:15px 20px 17px;display:grid;gap:2px}
.work b{font-size:18px}
.work span{font-size:14.5px;color:var(--t-muted)}
.close{grid-row:1/-1;display:grid;align-content:center;justify-items:center;text-align:center;gap:24px;padding:0 120px}
.close .disp{font-size:80px}
.close .actions{justify-content:center;margin-top:4px}
.close .meta{display:flex;gap:14px 36px;font-size:16px;color:var(--t-muted);margin-top:14px;flex-wrap:wrap;
  justify-content:center}
.close .meta b{color:var(--t-text);margin-right:6px}
/* 行卡清单：三到六条内容，等分整页高度 */
.rowlist{display:grid;gap:14px;min-height:0}
.rowlist>.rrow{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:26px;align-items:center;
  padding:0 32px;min-height:0}
.rrow .no{font:700 15px var(--x-mono);color:var(--t-primary);white-space:nowrap}
.rrow b{font-size:23px;display:block;line-height:1.35}
.rrow p{font-size:16.5px;line-height:1.6;color:var(--t-muted);margin-top:4px;text-wrap:pretty}
.rrow .rtail{justify-self:end;white-space:nowrap}
.rrow.side{grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:48px}
.rrow.side b{font-size:23px}
/* 文档：左目录 + 正文 */
.doc{display:grid;grid-template-columns:236px minmax(0,1fr);grid-template-rows:minmax(0,1fr);gap:0;padding:0;
  background:color-mix(in srgb,var(--t-text) 2.5%,transparent)}
.doc-side{border-right:1px solid var(--t-line);padding:36px 0 28px 36px;display:flex;flex-direction:column}
.doc-logo{display:flex;align-items:center;gap:10px;font-weight:800;font-size:17px;padding:0 22px 26px;
  letter-spacing:-.01em;white-space:nowrap}
.doc-logo i{width:26px;height:26px;border-radius:7px;background:var(--t-primary);display:grid;place-items:center;
  color:var(--t-on-primary);flex:none}
.doc-grp{font-size:12px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--t-muted);
  padding:18px 22px 8px}
.doc-toc{display:flex;align-items:center;gap:10px;padding:9px 12px 9px 22px;margin-right:12px;font-size:15.5px;
  color:var(--t-muted);border-left:2.5px solid transparent;white-space:nowrap;border-radius:0 8px 8px 0}
.doc-toc.cur{color:var(--t-primary);border-left-color:var(--t-primary);font-weight:700;background:var(--t-soft)}
.doc-ver{margin-top:auto;padding:18px 22px 0;font-size:13px;color:var(--t-muted);display:flex;gap:8px;
  align-items:center;white-space:nowrap}
.doc-main{padding:44px 64px 38px;display:grid;grid-template-rows:auto minmax(0,1fr);gap:26px;min-height:0}
.doc-main .h1{font-size:48px;margin-top:14px}
.doc-main .lead{font-size:19px;max-width:40em;margin-top:12px}
.doc-body{display:grid;gap:14px;align-content:start;min-height:0}
.doc-body>.card{min-width:0}
.doc-body.two{grid-template-columns:repeat(2,minmax(0,1fr));align-content:stretch}
.procedure{counter-reset:s;display:grid;gap:12px;align-content:start}
.procedure>div{counter-increment:s;display:grid;grid-template-columns:40px minmax(0,1fr);gap:16px;
  align-items:start;padding:18px 20px}
.procedure>div::before{content:counter(s,decimal-leading-zero);font-family:var(--x-mono);font-weight:700;
  font-size:15px;color:var(--t-primary);line-height:1.6}
.procedure b{display:block;font-size:19px;line-height:1.4}
.procedure p{font-size:16px;line-height:1.62;color:var(--t-muted);margin-top:4px;text-wrap:pretty}
.callout{display:grid;grid-template-columns:22px minmax(0,1fr);gap:12px;padding:15px 18px;
  border-left:3px solid var(--t-accent);background:var(--t-accent-soft);
  border-radius:0 var(--fox-radius) var(--fox-radius) 0;font-size:15.5px;line-height:1.6}
.code{background:#15181D;color:#D7DBE2;border-radius:calc(var(--fox-radius) + 6px);padding:18px 20px;
  font:500 14px/1.8 var(--x-mono);overflow:hidden;white-space:pre;box-shadow:0 1px 2px var(--x-shadow),
  0 22px 50px -26px var(--x-shadow)}
.api{display:grid;gap:12px;align-content:start}
.api>div{padding:17px 22px;display:grid;grid-template-columns:76px minmax(0,1fr);gap:20px;align-items:center}
.verb{font:700 13px/1 var(--x-mono);padding:8px 0;border-radius:8px;text-align:center;color:#fff}
.verb.get{background:#2E9E6B}.verb.post{background:#2F6FDE}.verb.put{background:#B7791F}.verb.del{background:#C53030}
.api b{font:600 17.5px/1.3 var(--x-mono);display:block;white-space:nowrap}
.api p{font-size:15.5px;line-height:1.55;color:var(--t-muted);margin-top:4px}
.faq{display:grid;gap:12px;align-content:start}
.faq>div{padding:18px 24px;display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:24px;
  align-items:center}
.faq b{font-size:19px;line-height:1.4}
.faq p{font-size:16.5px;line-height:1.6;color:var(--t-muted)}
/* 看板：应用外框 */
.dash{display:grid;grid-template-columns:216px minmax(0,1fr);grid-template-rows:minmax(0,1fr);gap:0;padding:0;
  background:color-mix(in srgb,var(--t-text) 2.5%,transparent)}
.dash-side{border-right:1px solid var(--t-line);padding:26px 0;display:flex;flex-direction:column}
.dash-logo{display:flex;align-items:center;gap:10px;font-weight:800;font-size:17px;padding:0 22px 24px;
  white-space:nowrap}
.dash-logo i{width:26px;height:26px;border-radius:7px;background:var(--t-primary);display:grid;place-items:center;
  color:var(--t-on-primary);flex:none}
.dash-grp{font-size:11.5px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--t-muted);
  padding:16px 22px 7px}
.dash-item{display:flex;align-items:center;gap:12px;padding:9px 10px 9px 22px;margin:2px 12px 2px 0;font-size:15px;
  font-weight:600;color:var(--t-muted);white-space:nowrap;border-radius:0 10px 10px 0}
.dash-item.on{color:var(--t-primary);background:var(--t-soft);box-shadow:inset 3px 0 0 var(--t-primary)}
.dash-item .pill{margin-left:auto}
.dash-main{padding:30px 40px 34px;display:grid;grid-template-rows:auto auto minmax(0,1fr);gap:18px;min-height:0}
.dash-top{display:flex;justify-content:space-between;align-items:center;gap:24px}
.dash-top h1{font-size:26px;font-weight:var(--x-weight);letter-spacing:calc(var(--x-track) * .5);line-height:1.2}
.dash-top .tools{display:flex;gap:10px;align-items:center;font-size:14px;color:var(--t-muted);white-space:nowrap}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.kpi{padding:16px 20px;display:grid;gap:2px}
.kpi .d{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:30px;
  font-size:13.5px;font-weight:700}
.kpi .d>span{white-space:nowrap;flex:none}
.kpi .d .spark{flex:1;min-width:36px;height:28px}
.kpi>span{font-size:14px;color:var(--t-muted)}
.kpi b{font-size:32px;line-height:1.18;font-weight:var(--x-weight);letter-spacing:calc(var(--x-track) * .6);
  font-variant-numeric:tabular-nums;white-space:nowrap}
.up{color:#2E9E6B}.dn{color:#D64545}.wn{color:#C2711C}
.panels{display:grid;gap:16px;min-height:0}
.panels.c2{grid-template-columns:minmax(0,7fr) minmax(0,5fr)}
.panels.c21{grid-template-columns:minmax(0,5fr) minmax(0,7fr)}
.panel{padding:18px 22px;display:grid;grid-template-rows:auto minmax(0,1fr);gap:12px;min-height:0}
.panel h3{font-size:16.5px;display:flex;justify-content:space-between;align-items:center;gap:12px;font-weight:700}
.panel h3 span{font-size:13px;font-weight:600;color:var(--t-muted);white-space:nowrap}
.panel .fit{min-height:0;display:grid}
.hbars{display:grid;gap:12px;align-content:center}
.hbar{display:grid;grid-template-columns:max-content minmax(0,1fr) 56px;gap:16px;align-items:center;font-size:14.5px}
.hbar span:first-child{color:var(--t-muted);white-space:nowrap}
.hbar .tr{height:12px;border-radius:999px;background:color-mix(in srgb,var(--t-text) 7%,transparent);overflow:hidden}
.hbar .tr i{display:block;height:100%;border-radius:999px;background:var(--t-primary)}
.hbar.acc .tr i{background:var(--t-accent)}
.hbar b{text-align:right;font-variant-numeric:tabular-nums}
.board{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;min-height:0}
.col{display:grid;grid-template-rows:auto minmax(0,1fr);gap:12px;min-height:0;
  background:color-mix(in srgb,var(--t-text) 3.5%,transparent);border-radius:calc(var(--fox-radius) + 6px);
  padding:14px}
.col h3{font-size:14.5px;font-weight:700;display:flex;justify-content:space-between;align-items:center;
  padding:2px 6px 0;color:var(--t-muted);letter-spacing:.04em}
.col .list{display:grid;gap:10px;align-content:start;min-height:0}
.kcard{padding:15px 16px;display:grid;gap:10px}
.kcard p{font-size:16px;font-weight:600;line-height:1.4}
.kcard .row{display:flex;justify-content:space-between;align-items:center;gap:8px}
.kcard .avs .av{width:28px;height:28px;font-size:12px;border-width:2px;border-color:var(--t-surface)}
/* 架构文档 */
.rec-sec h2{font-size:14px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--t-primary);
  margin-bottom:10px;font-family:var(--t-body)}
.rec-main .rec-sec+.rec-sec{margin-top:4px}
.stack-art{position:relative;width:100%;aspect-ratio:1/1.06}
.stack-art>div{position:absolute;border-radius:var(--fox-radius);overflow:hidden;
  box-shadow:0 1px 2px var(--x-shadow),0 34px 64px -26px var(--x-shadow)}
.stack-art>div:nth-child(1){inset:0 16% 14% 0}
.stack-art>div:nth-child(2){inset:46% 0 0 36%}
.stack-art svg{display:block;width:100%;height:100%}
.checks{display:grid;gap:10px;align-content:start}
.checks>div{display:grid;grid-template-columns:26px minmax(0,1fr);gap:12px;align-items:start;padding:13px 18px;
  font-size:16px;line-height:1.55}
.checks svg{width:20px;height:20px;color:var(--t-primary);margin-top:2px}
.checks span{color:var(--t-muted)}
.checks b{display:block}
.layers{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,5fr);gap:56px;align-items:center;
  height:100%;min-height:0}
.stack3d{display:grid;gap:12px}
.layer{padding:15px 22px;display:grid;grid-template-columns:44px minmax(0,1fr);gap:16px;align-items:center;
  border-left:4px solid var(--t-primary)}
.layer .ico{background:color-mix(in srgb,var(--t-primary) 10%,var(--t-surface))}
.layer b{font-size:19px;display:block;line-height:1.3}
.layer span{font-size:14.5px;color:var(--t-muted);line-height:1.4}
.flow{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:20px}
.flow .node{padding:8px 14px;border-radius:8px;background:var(--t-soft);color:var(--t-primary);font-weight:700;
  font-size:14.5px;white-space:nowrap}
.flow svg{width:18px;height:18px;color:var(--t-muted);flex:none}
.record{display:grid;grid-template-columns:minmax(0,8fr) minmax(0,4fr);gap:40px;height:100%;min-height:0}
.rec-main{display:grid;gap:22px;align-content:center;min-width:0}
.rec-main h2{font-size:14px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--t-primary);
  margin-bottom:10px;font-family:var(--t-body)}
.rec-main p{font-size:18px;line-height:1.75;color:var(--t-muted);text-wrap:pretty}
.rec-side{padding:24px 26px;display:grid;gap:0;align-content:start;font-size:15.5px;align-self:center}
.rec-side div{display:grid;grid-template-columns:72px minmax(0,1fr);gap:12px;padding:11px 0;
  border-bottom:1px solid var(--t-line)}
.rec-side div:last-child{border-bottom:0}
.rec-side dt{color:var(--t-muted)}
.rec-side dd{font-weight:600;line-height:1.45}
/* 海报 */
.poster{grid-row:1/-1;display:grid;grid-template-rows:auto 1fr auto;padding:48px 72px 44px}
.poster .top{display:flex;justify-content:space-between;align-items:center;font-size:13.5px;font-weight:700;
  letter-spacing:.22em;text-transform:uppercase}
.poster .mid{display:grid;align-content:center;gap:18px;padding:16px 0}
.poster .mega{font-family:var(--t-display);font-weight:900;font-size:148px;line-height:.92;
  letter-spacing:calc(var(--x-track) * 1.4)}
.poster .sub{font-size:25px;line-height:1.45;max-width:28em}
.poster .infoband{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:2px solid var(--t-text);
  padding-top:16px;gap:24px}
.poster .infoband b{display:block;font-size:12px;letter-spacing:.2em;text-transform:uppercase;
  color:var(--t-muted);margin-bottom:6px}
.poster .infoband span{font-size:20px;font-weight:700;white-space:nowrap}
.splitband{display:grid;grid-template-columns:1fr 1fr;height:100%}
.splitband>div{padding:56px 64px;display:grid;align-content:center;gap:14px;overflow:hidden}
.splitband .big{font-family:var(--t-display);font-size:250px;line-height:.8;font-weight:900;
  letter-spacing:calc(var(--x-track) * .8)}
.splitband b{font-size:30px;line-height:1.3}
.splitband .desc{font-size:20px;opacity:.86;line-height:1.6;max-width:22em}
.essay{display:grid;grid-template-columns:minmax(0,8fr) minmax(0,4fr);gap:80px;height:100%;align-items:center;
  padding:0 112px}
.essay .measure{max-width:29em;font-size:20px;line-height:2.05;color:color-mix(in srgb,var(--t-text) 86%,var(--t-bg))}
.essay .measure p+p{margin-top:1.1em;text-indent:2em}
.pull{font-family:var(--t-display);font-size:34px;line-height:1.4;font-weight:var(--x-weight);
  letter-spacing:calc(var(--x-track) * .4);border-left:4px solid var(--t-primary);padding-left:26px;text-wrap:balance}
.dropcap::first-letter{float:left;font-family:var(--t-display);font-size:84px;line-height:.82;font-weight:700;
  padding:8px 12px 0 0;color:var(--t-primary)}
"""


# ----------------------------------------------------------------------------
# JS —— 画布贴合视口 + 翻页
# ----------------------------------------------------------------------------
DECK_JS = (
    "(function(){var stage=document.getElementById('stage'),canvas=document.getElementById('canvas');"
    "var pages=[].slice.call(document.querySelectorAll('.page')),counter=document.querySelector('.counter');"
    "var index=0,W=1280,H=760;"
    "function fit(){if(!stage||!canvas)return;var s=Math.min(stage.clientWidth/W,stage.clientHeight/H);"
    "canvas.style.transform='translate(-50%,-50%) scale('+s+')';}"
    "function show(n){index=(n+pages.length)%pages.length;"
    "pages.forEach(function(p,i){p.classList.toggle('on',i===index);"
    "if(i===index){p.removeAttribute('aria-hidden')}else{p.setAttribute('aria-hidden','true')}});"
    "var kids=pages[index]?pages[index].querySelectorAll('.card,.rrow'):[];"
    "for(var k=0;k<kids.length;k++){kids[k].style.setProperty('--i',Math.min(k,8))}"
    "if(counter){var t=String(index+1).padStart(2,'0')+' / '+String(pages.length).padStart(2,'0');"
    # 用户产物里翻页计数是版面骨架（data-fox-chrome），不是文本节点：点选即改要求 DOM 文本数
    # 与服务端映射表一致，JS 往 counter 里写字会让两边对不上
    "if(counter.hasAttribute('data-fox-chrome')){counter.setAttribute('data-fox-chrome',t)}else{counter.textContent=t}}}"
    "var prev=document.querySelector('[data-prev]'),next=document.querySelector('[data-next]');"
    "if(prev){prev.onclick=function(){show(index-1)}}if(next){next.onclick=function(){show(index+1)}}"
    "addEventListener('keydown',function(e){"
    "if(['ArrowRight','PageDown',' '].indexOf(e.key)>=0){e.preventDefault();show(index+1)}"
    "if(['ArrowLeft','PageUp'].indexOf(e.key)>=0){e.preventDefault();show(index-1)}"
    "if(e.key==='Home'){show(0)}if(e.key==='End'){show(pages.length-1)}});"
    # 假窗比舞台高（或宽）时整体等比缩小，不再顶进标题区。地板 .75：再小说明内容该删，留给体检点名
    "function sh(el,box,both){if(!el)return;var k=Math.min(1,box.clientHeight/el.offsetHeight,"
    "both?box.clientWidth/el.offsetWidth:1);"
    "el.style.transform=k<.995?'scale('+Math.max(k,.75).toFixed(3)+')':''}"
    "function fitv(){"
    "[].slice.call(document.querySelectorAll('.show-stage')).forEach(function(st){"
    "sh(st.querySelector('.win,.term,.phone,.reader'),st,true)});"
    "[].slice.call(document.querySelectorAll('.cov-visual,.sp-visual')).forEach(function(st){"
    "sh(st.firstElementChild,st,false)});}"
    "fit();fitv();"
    "if(window.ResizeObserver&&stage){new ResizeObserver(function(){fit();fitv()}).observe(stage)}"
    "else{addEventListener('resize',function(){fit();fitv()})}"
    "if(document.fonts&&document.fonts.ready){document.fonts.ready.then(fitv)}"
    "show(0);setTimeout(function(){fit();fitv()},60);})();")


# ----------------------------------------------------------------------------
# 图标（描边，原创简单几何；名称即语义）
# ----------------------------------------------------------------------------
_ICON_PATHS = {
    "bolt": '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    "layers": '<path d="M12 2 22 8.5 12 15 2 8.5z"/><path d="M2 15.5 12 22l10-6.5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "shield": '<path d="M12 2 20 6v6c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6z"/><path d="M9 12l2 2 4-4"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M2 20h20"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/>'
             '<circle cx="17.5" cy="9" r="2.5"/><path d="M17 14c2.8 0 4.8 1.9 4.8 5"/>',
    "spark": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.8 3 2.8 15 0 18M12 3c-2.8 3-2.8 15 0 18"/>',
    "lock": '<rect x="4.5" y="11" width="15" height="10" rx="2.5"/><path d="M8 11V7.5a4 4 0 0 1 8 0V11"/>',
    "pin": '<path d="M12 22s7-6.4 7-12a7 7 0 1 0-14 0c0 5.6 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15.5H6.5A2.5 2.5 0 0 0 4 21z"/>'
             '<path d="M4 18.5A2.5 2.5 0 0 1 6.5 16H20M8 7.5h8"/>',
    "code": '<path d="M8.5 7 3.5 12l5 5M15.5 7l5 5-5 5"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    "pen": '<path d="M4 20l4-1 11-11a2.1 2.1 0 0 0-3-3L5 16zM13.5 6.5l3 3"/>',
    "drop": '<path d="M12 3s6 6.5 6 11a6 6 0 1 1-12 0c0-4.5 6-11 6-11z"/>',
    "leaf": '<path d="M20 4C11 4 5 9 5 17c0 1.5.4 2.6.9 3.3C10 21 20 19 20 4z"/><path d="M6 20c2-6 6-9 11-12"/>',
    "battery": '<rect x="2" y="8" width="17" height="8" rx="2"/><path d="M21.5 11v2M5.5 11v2M9 11v2M12.5 11v2"/>',
    "camera": '<rect x="3" y="7" width="18" height="13" rx="2.5"/><path d="M8.5 7 10 4h4l1.5 3"/><circle cx="12" cy="13.5" r="3.5"/>',
    "message": '<path d="M4 5.5h16v10H9l-5 4z"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.3 1.3"/>'
             '<path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.3-1.3"/>',
    "cpu": '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5"/>'
           '<path d="M9 2.5v3.5M15 2.5V6M9 18v3.5M15 18v3.5M2.5 9H6M2.5 15H6M18 9h3.5M18 15h3.5"/>',
    "flag": '<path d="M5 21V4M5 4h11l-1.5 3L16 10H5"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M18.7 5.3l-1.8 1.8M7.1 16.9l-1.8 1.8"/>',
    "moon": '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
    "rocket": '<path d="M12 2.5c3.5 1.8 5.5 5.5 5.5 9.5L15 15h-6l-2.5-3c0-4 2-7.7 5.5-9.5z"/>'
              '<circle cx="12" cy="9" r="1.8"/><path d="M9 15l-2.5 6L12 18.5 17.5 21 15 15"/>',
    "heart": '<path d="M12 20.5s-8-5-8-11a4.5 4.5 0 0 1 8-2.8 4.5 4.5 0 0 1 8 2.8c0 6-8 11-8 11z"/>',
    "star": '<path d="M12 3l2.7 5.7 6.3.8-4.6 4.3 1.2 6.2L12 17l-5.6 3 1.2-6.2L3 9.5l6.3-.8z"/>',
    "cup": '<path d="M5 8h12v7a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5zM17 9.5h1.5a2.5 2.5 0 0 1 0 5H17M7.5 4.5v1.5M11 3.5V5"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    "grid": '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/>'
            '<rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>',
    "box": '<path d="M12 2.5 21 7.5v9l-9 5-9-5v-9zM3 7.5l9 5 9-5M12 12.5v9"/>',
    "wifi": '<path d="M3 9a14 14 0 0 1 18 0M6.5 12.8a9 9 0 0 1 11 0M10 16.5a4 4 0 0 1 4 0"/><circle cx="12" cy="20" r="1"/>',
    "branch": '<circle cx="6" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="8" r="2.5"/>'
              '<path d="M6 7.5v9M18 10.5c0 4-4 4.5-9 5.5"/>',
    "ticket": '<path d="M3.5 7.5h17v3a2.5 2.5 0 0 0 0 5v3h-17v-3a2.5 2.5 0 0 0 0-5z"/><path d="M14.5 7.5v11" stroke-dasharray="2 3"/>',
    "run": '<circle cx="15" cy="4.5" r="1.8"/><path d="M12.5 21l1-6.5-3-2.5 1-4.5 4.5 2 3 2.5M9.5 9 6 11l-1 4.5M14 14.5l3 2.5 1 4"/>',
    "scale": '<path d="M12 3v18M5 6.5h14M5 6.5 2.5 13h5zM19 6.5 16.5 13h5zM8 21h8"/>',
}


def icon(name: str, size: int = 22) -> str:
    path = _ICON_PATHS.get(name, _ICON_PATHS["spark"])
    return (f'<svg class="ic" viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'focusable="false">{path}</svg>')


# ----------------------------------------------------------------------------
# 装饰与图形
# ----------------------------------------------------------------------------
def art(*layers: str) -> str:
    return '<div class="bg" aria-hidden="true">' + "".join(layers) + "</div>"


def glow(x: str, y: str, size: int, color: str = "var(--t-primary)", alpha: int = 30) -> str:
    return (f'<i class="glow" style="left:{x};top:{y};width:{size}px;height:{size}px;'
            f'background:radial-gradient(circle,color-mix(in srgb,{color} {alpha}%,transparent),transparent 68%)"></i>')


def bg_grid(mx: str = "70%", my: str = "30%") -> str:
    return f'<i class="bg-grid" style="--mx:{mx};--my:{my}"></i>'


def bg_dots(direction: str = "180deg") -> str:
    return f'<i class="bg-dots" style="--md:{direction}"></i>'


def bg_noise() -> str:
    return '<i class="bg-noise"></i>'


def watermark(text: str, style: str = "") -> str:
    """画布边缘的巨字水印（被 .bg 的 overflow 裁掉）。"""
    return f'<i class="wm" style="{style}">{esc(text)}</i>'


def _svg(w: int, h: int, body: str, cls: str = "art", style: str = "") -> str:
    return (f'<svg class="{cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice" '
            f'aria-hidden="true" focusable="false" style="{style}">{body}</svg>')


def art_ridges(seed: int = 3, n: int = 7, base: float = 0.5, amp: int = 64, step: int = 48,
               color: str = "var(--t-primary)", start: float = 0.06, gain: float = 0.034) -> str:
    """层叠的山脊：从画面中部往下一条条压过来的曲线面（沙丘 / 等高线 / 纸的褶皱）。"""
    rnd = random.Random(seed)
    w, h = CANVAS_W, CANVAS_H
    out = []
    for k in range(n):
        y0 = h * base + k * step
        d = f"M0,{y0:.0f}"
        x = 0
        while x < w:
            dx = rnd.randint(150, 260)
            nx = min(w, x + dx)
            ny = y0 + rnd.uniform(-amp, amp) * (1 - k / (n + 3))
            d += f" C{x + dx * .4:.0f},{y0:.0f} {x + dx * .72:.0f},{ny:.0f} {nx:.0f},{ny:.0f}"
            x, y0 = nx, ny
        out.append(f'<path style="fill:{color};opacity:{start + k * gain:.3f}" d="{d} L{w},{h} L0,{h} Z"/>')
    return _svg(w, h, "".join(out))


def art_orbit(cx: float = 980, cy: float = 250, r: float = 520, rings: int = 5,
              color: str = "var(--t-primary)", tilt: float = -18) -> str:
    """同心椭圆轨道 + 卫星点。"""
    out = []
    for k in range(rings):
        rr = r * (0.32 + k * 0.17)
        dash = ' stroke-dasharray="3 11"' if k % 2 else ""
        out.append(f'<ellipse style="fill:none;stroke:{color};stroke-width:1.4;opacity:{.62 - k * .09:.2f}"'
                   f' stroke-linecap="round"{dash} cx="{cx}" cy="{cy}" rx="{rr:.0f}" ry="{rr * .46:.0f}" '
                   f'transform="rotate({tilt} {cx} {cy})"/>')
    for k, frac in ((0, .32), (2, .66), (4, 1.0)):
        ang = math.radians(200 + k * 70)
        rr = r * frac
        px = cx + rr * math.cos(ang) * math.cos(math.radians(tilt)) - rr * .46 * math.sin(ang) * math.sin(math.radians(tilt))
        py = cy + rr * math.cos(ang) * math.sin(math.radians(tilt)) + rr * .46 * math.sin(ang) * math.cos(math.radians(tilt))
        rad = 7 + k * 3
        out.append(f'<circle style="fill:{color}" cx="{px:.0f}" cy="{py:.0f}" r="{rad}"/>')
    out.append(f'<circle style="fill:{color};opacity:.12" cx="{cx}" cy="{cy}" r="{r * .2:.0f}"/>')
    return _svg(CANVAS_W, CANVAS_H, "".join(out))


def art_sun(cx: float = 900, cy: float = 330, r: float = 230, color: str = "var(--t-primary)") -> str:
    """一轮被横线切开的圆（日出 / 信号灯）。"""
    bands = "".join(
        f'<rect x="{cx - r - 20:.0f}" y="{cy + r * .18 + k * 26:.0f}" width="{2 * r + 40:.0f}" height="{11 + k * 2}" '
        f'style="fill:var(--t-bg)" opacity="{.55 + k * .12:.2f}"/>' for k in range(6))
    return _svg(CANVAS_W, CANVAS_H, (
        f'<circle style="fill:{color};opacity:.1" cx="{cx}" cy="{cy}" r="{r * 1.5:.0f}"/>'
        f'<circle style="fill:{color}" cx="{cx}" cy="{cy}" r="{r:.0f}"/>{bands}'))


def art_mosaic(seed: int = 7, cell: int = 26, density: float = .34,
               colors: tuple[str, ...] = ("var(--t-primary)", "var(--t-accent)", "var(--x-accent2)"),
               x0: float = 0, y0: float = 0, x1: float = CANVAS_W, y1: float = CANVAS_H,
               hole: tuple[float, float, float, float] | None = None) -> str:
    """像素马赛克（像素花园）。hole=(左, 上, 右, 下) 是留白区：文字压在方块上读不出来。"""
    rnd = random.Random(seed)
    out = []
    cols, rows = int((x1 - x0) // cell), int((y1 - y0) // cell)
    for cx in range(cols):
        for cy in range(rows):
            # 越靠右下越密，向左上淡出
            fade = (cx / max(1, cols - 1)) * .6 + (cy / max(1, rows - 1)) * .4
            if hole:
                px, py = x0 + cx * cell + cell / 2, y0 + cy * cell + cell / 2
                # 离留白区越近越稀：区内全空，区外 120px 内线性淡入
                fade *= min(1, max(hole[0] - px, px - hole[2], hole[1] - py, py - hole[3], 0) / 120)
            if rnd.random() > density * fade:
                continue
            out.append(f'<rect x="{x0 + cx * cell + 1:.0f}" y="{y0 + cy * cell + 1:.0f}" width="{cell - 2}" '
                       f'height="{cell - 2}" style="fill:{rnd.choice(colors)}" opacity="{rnd.choice(("1", ".55", ".3"))}"/>')
    return _svg(CANVAS_W, CANVAS_H, "".join(out))


def art_skyline(seed: int = 5, color: str = "var(--t-primary)", base_y: float = CANVAS_H,
                x0: float = 560, min_h: int = 80, max_h: int = 460) -> str:
    """一排高低不一的竖条（柱状 / 楼群 / 音轨）。"""
    rnd = random.Random(seed)
    out, x = [], x0
    while x < CANVAS_W + 40:
        w = rnd.choice((34, 46, 58, 70))
        h = rnd.randint(min_h, max_h)
        out.append(f'<rect x="{x}" y="{base_y - h:.0f}" width="{w}" height="{h}" rx="6" '
                   f'style="fill:{color}" opacity="{rnd.choice((".12", ".2", ".34", ".55", ".9"))}"/>')
        x += w + 18
    return _svg(CANVAS_W, CANVAS_H, "".join(out))


def art_discs(items: tuple[tuple[float, float, float, str, float], ...]) -> str:
    """任意一组圆：items = (cx, cy, r, color, opacity)。"""
    return _svg(CANVAS_W, CANVAS_H, "".join(
        f'<circle style="fill:{c}" cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" opacity="{o}"/>' for x, y, r, c, o in items))


def tile_art(kind: str, th: dict, seed: int = 1) -> str:
    """作品集/案例格子里的抽象小画：按种类与主题色生成，viewBox 自适应铺满格子。"""
    p, a, a2 = "var(--t-primary)", "var(--t-accent)", "var(--x-accent2)"
    rnd = random.Random(seed)
    W = H = 400
    if kind == "ridge":
        body = "".join(
            f'<path style="fill:{p};opacity:{.14 + k * .13:.2f}" d="M0,{150 + k * 44} '
            + " ".join(f"C{x} {150 + k * 44},{x + 60} {150 + k * 44 + rnd.randint(-46, 46)},{x + 130} {150 + k * 44 + rnd.randint(-30, 30)}"
                       for x in range(0, 400, 130)) + f' L400,400 L0,400 Z"/>' for k in range(6))
        return _svg(W, H, body, "art")
    if kind == "orbit":
        return _svg(W, H, "".join(
            f'<ellipse style="fill:none;stroke:{p};stroke-width:{5 - k * .6:.1f};opacity:{.9 - k * .16:.2f}" '
            f'cx="200" cy="200" rx="{46 + k * 30}" ry="{30 + k * 22}" transform="rotate({-24 + k * 9} 200 200)"/>'
            for k in range(5)) + f'<circle style="fill:{a}" cx="318" cy="118" r="16"/>'
            f'<circle style="fill:{p}" cx="200" cy="200" r="26"/>', "art")
    if kind == "sun":
        return _svg(W, H, f'<rect width="400" height="400" style="fill:{p};opacity:.1"/>'
                     f'<circle style="fill:{a}" cx="200" cy="190" r="118"/>'
                     + "".join(f'<rect x="0" y="{236 + k * 20}" width="400" height="{8 + k}" style="fill:var(--t-bg)"/>'
                               for k in range(7)), "art")
    if kind == "blocks":
        return _svg(W, H, "".join(
            f'<rect x="{18 + c * 94}" y="{18 + r * 94}" width="82" height="82" rx="{rnd.choice((6, 20, 41))}" '
            f'style="fill:{rnd.choice((p, a, a2))}" opacity="{rnd.choice((".16", ".34", ".6", ".95"))}"/>'
            for r in range(4) for c in range(4)), "art")
    if kind == "pixel":
        return _svg(W, H, "".join(
            f'<rect x="{c * 25}" y="{r * 25}" width="23" height="23" '
            f'style="fill:{rnd.choice((p, a, a2, a2))}" opacity="{rnd.choice((".2", ".45", ".8", "1"))}"/>'
            for r in range(16) for c in range(16) if rnd.random() < .38), "art")
    if kind == "arc":
        return _svg(W, H, "".join(
            f'<path style="fill:none;stroke:{p if k % 2 else a};stroke-width:{16 - k}" d="M{200 - 40 - k * 30},400 '
            f'A{40 + k * 30},{40 + k * 30} 0 0 1 {200 + 40 + k * 30},400" opacity="{1 - k * .1:.2f}"/>'
            for k in range(6)), "art")
    if kind == "wave":
        waves = "".join(
            f'<path style="fill:none;stroke:{p};stroke-width:5;stroke-linecap:round;opacity:{.9 - k * .11:.2f}" '
            f'd="M-20,{70 + k * 40} C70,{10 + k * 40} 150,{130 + k * 40} 230,{60 + k * 40} '
            f'S360,{110 + k * 40} 430,{40 + k * 40}"/>' for k in range(7))
        return _svg(W, H, f'<rect width="400" height="400" style="fill:{p};opacity:.08"/>' + waves, "art")
    return _svg(W, H, f'<circle style="fill:{p}" cx="200" cy="200" r="130"/>')


# ----------------------------------------------------------------------------
# 组件
# ----------------------------------------------------------------------------
def btn(text: str, kind: str = "", ic: str | None = None) -> str:
    return (f'<span class="btn {kind}">{esc(text)}{icon(ic, 18) if ic else ""}</span>' if ic
            else f'<span class="btn {kind}">{esc(text)}</span>')


def pill(text: str, kind: str = "") -> str:
    return f'<span class="pill {kind}">{esc(text)}</span>'


def card(inner: str, cls: str = "") -> str:
    return f'<div class="card {cls}">{inner}</div>'


def window(title: str, body: str, dark: bool = False, style: str = "") -> str:
    return (f'<div class="win{" dark" if dark else ""}" style="{style}"><div class="win-bar"><i></i><i></i><i></i>'
            f'<span class="win-title">{esc(title)}</span></div>{body}</div>')


def terminal(title: str, lines: list[str], style: str = "") -> str:
    """终端窗。lines 是已带 <span class="p|d|k|s|o"> 的受信行。"""
    body = "".join(f'<div>{line}</div>' for line in lines)
    return (f'<div class="term" style="{style}"><div class="win-bar"><i></i><i></i><i></i>'
            f'<span class="win-title">{esc(title)}</span></div><div class="term-body">{body}</div></div>')


def ui_shell(title: str, logo: str, nav: list[str], active: int, main: str, dark: bool = False) -> str:
    """产品界面假窗：左导航 + 右内容。"""
    items = "".join(f'<span class="ui-item{" on" if i == active else ""}">{esc(name)}</span>'
                    for i, name in enumerate(nav))
    return window(title, f'<div class="ui"><aside class="ui-side"><div class="ui-logo"><i></i>{esc(logo)}</div>'
                 f'{items}</aside><div class="ui-main">{main}</div></div>', dark=dark)


def ui_kpis(items: list[tuple[str, str, str, bool]]) -> str:
    return (f'<div class="ui-kpis" style="--n:{len(items)}">' + "".join(
        f'<div class="ui-kpi"><span>{esc(label)}</span><b>{esc(value)}</b>'
        f'<em class="{"" if up else "dn"}">{esc(delta)}</em></div>' for label, value, delta, up in items)
        + "</div>")


def ui_panel(title: str, tab: str, body: str) -> str:
    return f'<div class="ui-panel"><div class="ui-h">{esc(title)}<span class="ui-tab">{esc(tab)}</span></div>{body}</div>'


_THUMB_BARS = {"deck": 3, "site": 4, "board": 4, "poster": 4, "arch": 5, "manual": 6}


def ui_tiles(items: list[tuple[str, str, str]]) -> str:
    """模板缩略格：(名称, 张数, 版式)。窄窗里名称整字显示，不截断。"""
    tiles = "".join(
        f'<div class="ui-tile"><div class="thumb th-{kind}">{"<i></i>" * _THUMB_BARS[kind]}</div>'
        f'<div class="th-name"><b>{esc(name)}</b><em>{esc(count)}</em></div></div>'
        for name, count, kind in items)
    return f'<div class="ui-tiles">{tiles}</div>'


def sk(width: str = "", kind: str = "") -> str:
    return f'<i class="sk {width} {kind}"></i>'


def _curve(pts: list[tuple[float, float]]) -> str:
    """过点列的平滑曲线（Catmull-Rom 转三次贝塞尔）。折线图用它才不像心电图。"""
    if len(pts) < 3:
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
    return d


def bars(values: list[float], labels: list[str] | None = None, hi: int | None = None,
         height: int = 150, show_values: bool = False) -> str:
    mx = max(values) or 1
    cols = ""
    for i, v in enumerate(values):
        top = f'<span class="bv">{v:g}</span>' if show_values else ""
        cls = " acc" if hi is not None and i == hi else ""
        cols += (f'<div class="bcol">{top}<i class="b{cls}" '
                 f'style="height:{max(5, round(v / mx * height))}px"></i></div>')
    lab = (f'<div class="xlab">{"".join(f"<span>{esc(x)}</span>" for x in labels)}</div>' if labels else "")
    return f'<div class="chart"><div class="bars" style="height:{height}px">{cols}</div>{lab}</div>'


def linechart(values: list[float], labels: list[str] | None = None, w: int = 520, h: int = 200) -> str:
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    pl, pr, pt, pb = 6, 12, 12, 10
    pts = [(pl + i * (w - pl - pr) / (len(values) - 1), pt + (1 - (v - lo) / span) * (h - pt - pb))
           for i, v in enumerate(values)]
    d = _curve(pts)
    area = d + f" L{pts[-1][0]:.1f},{h} L{pts[0][0]:.1f},{h} Z"
    grid = "".join(f'<line class="ln-grid{" strong" if k == 3 else ""}" x1="{pl}" x2="{w - pr}" '
                   f'y1="{pt + k * (h - pt - pb) / 3:.1f}" y2="{pt + k * (h - pt - pb) / 3:.1f}"/>' for k in range(4))
    lx, ly = pts[-1]
    svg = (f'<svg viewBox="0 0 {w} {h}" width="100%" preserveAspectRatio="none" aria-hidden="true">'
           f'{grid}<path class="ln-area" d="{area}"/><path class="ln-line" d="{d}" vector-effect="non-scaling-stroke"/></svg>')
    lab = (f'<div class="xlab">{"".join(f"<span>{esc(x)}</span>" for x in labels)}</div>' if labels else "")
    return f'<div class="chart">{svg}{lab}</div>'


def spark(values: list[float], w: int = 150, h: int = 44, fill: bool = True) -> str:
    """走势小图。

    viewBox 归一到 100×32 并 preserveAspectRatio=none：外层给它多宽它就长多宽，
    线宽由 non-scaling-stroke 保持恒定。w / h 两个参数保留只是为了调用方好读，
    实际尺寸由外层容器决定。
    """
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    pad = 3.5
    pts = [(pad + i * (100 - 2 * pad) / (len(values) - 1), 32 - pad - (v - lo) / span * (32 - 2 * pad))
           for i, v in enumerate(values)]
    d = _curve(pts)
    area = d + " L96.5,32 L3.5,32 Z"
    lx, ly = pts[-1]
    grid = "".join(f'<line class="ln-grid" x1="0" x2="100" y1="{y}" y2="{y}"/>'
                   for y in (8, 16, 24))
    return (f'<svg class="spark" viewBox="0 0 100 32" preserveAspectRatio="none" aria-hidden="true">'
            + (f'<path class="ln-area" d="{area}"/>' if fill else "")
            + f'{grid}<path class="ln-line" d="{d}" vector-effect="non-scaling-stroke"/></svg>')


def donut(pct: float, label: str, sub: str = "", size: int = 150) -> str:
    r = (size - 20) / 2
    c = 2 * math.pi * r
    return (f'<div class="donut" style="width:{size}px;height:{size}px">'
            f'<svg viewBox="0 0 {size} {size}"><circle cx="{size / 2}" cy="{size / 2}" r="{r:.1f}" fill="none" '
            f'style="stroke:var(--t-line);stroke-width:18"/>'
            f'<circle cx="{size / 2}" cy="{size / 2}" r="{r:.1f}" fill="none" '
            f'style="stroke:var(--t-primary);stroke-width:18;stroke-linecap:round" '
            f'stroke-dasharray="{c * pct / 100:.1f} {c:.1f}" transform="rotate(-90 {size / 2} {size / 2})"/></svg>'
            f'<div class="donut-c"><b>{esc(label)}</b><span>{esc(sub)}</span></div></div>')


def legend(items: list[tuple[str, str, str]]) -> str:
    """items = (名称, 数值, css 颜色)。"""
    return '<div class="legend">' + "".join(
        f'<span><i style="background:{color}"></i>{esc(name)}<b>{esc(value)}</b></span>' for name, value, color in items) + "</div>"


def funnel(rows: list[tuple[str, float, str]]) -> str:
    """rows = (阶段, 百分比, 数值)。"""
    return '<div class="funnel">' + "".join(
        f'<div class="fn-row"><span>{esc(name)}</span><div class="fn-track"><i style="width:{pct}%"></i></div>'
        f'<span class="fn-val">{esc(value)}</span></div>' for name, pct, value in rows) + "</div>"


def hbars(rows: list[tuple[str, float, str]], acc_last: bool = False) -> str:
    """rows = (名称, 百分比, 数值)。"""
    return '<div class="hbars">' + "".join(
        f'<div class="hbar{" acc" if acc_last and i == len(rows) - 1 else ""}"><span>{esc(name)}</span>'
        f'<div class="tr"><i style="width:{pct}%"></i></div><b>{esc(value)}</b></div>'
        for i, (name, pct, value) in enumerate(rows)) + "</div>"


def avatars(names: list[str]) -> str:
    kinds = ("", "a", "b", "c")
    return '<div class="avs">' + "".join(
        f'<span class="av {kinds[i % 4]}">{esc(name[:1])}</span>' for i, name in enumerate(names)) + "</div>"


def table(headers: list[str], rows: list[list[str]], hi: int | None = None,
          right: tuple[int, ...] = (), mono: tuple[int, ...] = ()) -> str:
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = ""
    for i, row in enumerate(rows):
        cells = "".join(
            f'<td class="{"r " if c in right else ""}{"mono" if c in mono else ""}">{esc(cell)}</td>'
            for c, cell in enumerate(row))
        body += f'<tr class="{"hi" if hi == i else ""}">{cells}</tr>'
    return f'<table class="tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def kpi(label: str, value: str, delta: str, kind: str = "up", spark_values: list[float] | None = None) -> str:
    """看板 KPI 卡：标签 / 数值 / 一行里左边涨跌、右边走势。"""
    trend = spark(spark_values) if spark_values else ""
    return (f'<div class="card kpi"><span>{esc(label)}</span><b>{esc(value)}</b>'
            f'<div class="d"><span class="{kind}">{esc(delta)}</span>{trend}</div></div>')


def stat(value: str, unit: str, label: str, delta: str | None = None,
         chart: list[float] | None = None, note: str = "") -> str:
    """数字卡：数值、标签、一张撑满余下高度的走势图、涨跌。

    没有走势的数字卡中间会空出一大块——所以 chart 几乎总是该给。
    """
    unit_html = f"<small>{esc(unit)}</small>" if unit else ""
    foot = ""
    if delta or note:
        foot = (f'<div class="d">{pill(delta, "ok") if delta else ""}'
                f'<span class="small">{esc(note)}</span></div>')
    return (f'<div class="card stat"><div class="v">{esc(value)}{unit_html}</div><div class="l">{esc(label)}</div>'
            + (f'<div class="stat-chart">{spark(chart)}</div>' if chart else "")
            + foot + "</div>")


def tile(title: str, text: str = "", ic: str | None = None, number: str | None = None,
         cls: str = "", tail: str = "") -> str:
    mark = (f'<div class="ico{" acc" if cls == "acc" else ""}">{icon(ic, 24)}</div>' if ic
            else f'<div class="no">{esc(number)}</div>' if number else "")
    return (f'<div class="card tile {cls}">{mark}<h3>{esc(title)}</h3>'
            f'{f"<p>{esc(text)}</p>" if text else ""}{f'<div class="tail">{tail}</div>' if tail else ""}</div>')


def point(ic: str, title: str, text: str) -> str:
    return f'<li class="point"><div class="ico">{icon(ic, 22)}</div><div><b>{esc(title)}</b><span>{esc(text)}</span></div></li>'


def step(n: int, title: str, text: str, tag: str = "") -> str:
    return (f'<div class="step"><div class="n">{n:02d}</div><h3>{esc(title)}</h3><p>{esc(text)}</p>'
            f'{pill(tag) if tag else ""}</div>')


def timeline(items: list[tuple[str, str, str, bool]]) -> str:
    return '<div class="tl" style="--n:' + str(len(items)) + '">' + "".join(
        f'<div class="ti"><span class="yr">{esc(year)}</span><i class="{"done" if done else ""}"></i>'
        f'<h3>{esc(title)}</h3><p>{esc(text)}</p></div>' for year, title, text, done in items) + "</div>"


def work(kind: str, seed: int, title: str, sub: str) -> str:
    return (f'<figure class="card work"><div class="artbox">{tile_art(kind, {}, seed)}</div>'
            f'<figcaption><b>{esc(title)}</b><span>{esc(sub)}</span></figcaption></figure>')


def reader(headline: str = "", lines: int = 9) -> str:
    widths = (88, 75, 60, 88, 40, 75, 88, 60, 75, 30)
    body = (f'<h4>{esc(headline)}</h4>' if headline else "") + "".join(
        f'<i style="width:{widths[i % len(widths)]}%"></i>' for i in range(lines))
    return f'<div class="reader"><div class="scr">{body}</div></div>'


def phone(notch: bool = True) -> str:
    return '<div class="phone"><div class="scr">' + ('<div class="notch"></div>' if notch else "") + "</div></div>"


# ----------------------------------------------------------------------------
# 页框与版式
# ----------------------------------------------------------------------------
Layout = Callable[[dict], str]


def _actions(actions: list[tuple[str, str]] | None) -> str:
    return f'<div class="actions">{"".join(btn(text, kind) for text, kind in actions or [])}</div>' if actions else ""


def _sec_head(c: dict) -> str:
    lead = f'<p class="lead">{esc(c["lead"])}</p>' if c.get("lead") else ""
    one = " one" if not lead else ""
    if c.get("center"):
        return f'<div class="sec-head center"><h1 class="h1">{title_html(c["title"])}</h1>{lead}</div>'
    return f'<div class="sec-head{one}"><h1 class="h1">{title_html(c["title"])}</h1>{lead}</div>'


def lay_cover(c: dict) -> str:
    # size：标题字号（px）。行比文字栏宽时降字号，别让它伸到右侧假窗跟前——体检的 LONGLINE 会点名
    size = f' style="font-size:{int(c["size"])}px"' if c.get("size") else ""
    text = (f'<div class="eyebrow">{esc(c.get("kicker", ""))}</div><h1 class="disp"{size}>{title_html(c["title"])}</h1>'
            + (f'<p class="lead">{esc(c["lead"])}</p>' if c.get("lead") else "") + _actions(c.get("actions")))
    visual = f'<div class="cov-visual">{c["visual"]}</div>' if c.get("visual") else ""
    return f'<div class="cover{" no-visual" if not visual else ""}"><div class="cov-text">{text}</div>{visual}</div>'


def lay_statement(c: dict) -> str:
    xl = " xl" if c.get("xl") else ""
    # size：标题字号（px）——用户产物的标题多长都有，生成器按文字栏宽度算好了传进来
    size = f' style="font-size:{int(c["size"])}px"' if c.get("size") else ""
    note = (f'<div class="note">{"".join(f"<span>{esc(x)}</span>" for x in c["note"])}</div>' if c.get("note") else "")
    return (f'<div class="statement"><div class="eyebrow">{esc(c.get("kicker", ""))}</div>'
            f'<h1 class="disp{xl}"{size}>{title_html(c["title"])}</h1>'
            + (f'<p class="lead">{esc(c["lead"])}</p>' if c.get("lead") else "") + note + "</div>")


def lay_stack(c: dict) -> str:
    return f'<div class="stack">{_sec_head(c)}<div class="{c["body_cls"]}">{c["body"]}</div></div>'


def lay_tiles(c: dict) -> str:
    cols = c.get("cols", 3)
    body = '<div class="tiles ' + f"c{cols}" + (f" {c['cls']}" if c.get("cls") else "") + '">' + "".join(
        tile(t[0], t[1] if len(t) > 1 else "", ic=t[2] if len(t) > 2 and t[2] else None,
             number=t[3] if len(t) > 3 else None, cls=t[4] if len(t) > 4 else "", tail=t[5] if len(t) > 5 else "")
        for t in c["tiles"]) + "</div>"
    return f'<div class="stack">{_sec_head(c)}{body}</div>'


def lay_split(c: dict) -> str:
    points = f'<ul class="points">{"".join(point(*p) for p in c["points"])}</ul>' if c.get("points") else ""
    text = (f'<div><h1 class="h1" style="margin-top:0">'
            f'{title_html(c["title"])}</h1>' + (f'<p class="p" style="margin-top:16px">{esc(c["text"])}</p>' if c.get("text") else "")
            + points + "</div>")
    return f'<div class="split{" rev" if c.get("rev") else ""}">{text}<div class="sp-visual">{c["visual"]}</div></div>'


def lay_showcase(c: dict) -> str:
    floats = ""
    for where, value, label in c.get("floats", []):
        # 位置类带 f- 前缀：裸写 tl 会撞上时间轴版式的 .tl，被它的 position:relative 顶掉绝对定位
        floats += f'<div class="card flat float f-{where}"><b>{esc(value)}</b><span>{esc(label)}</span></div>'
    return f'<div class="stack">{_sec_head(c)}<div class="show-stage">{c["visual"]}{floats}</div></div>'


def lay_stats(c: dict) -> str:
    body = '<div class="stats ' + f"c{len(c['stats'])}" + (f" {c['cls']}" if c.get("cls") else "") + '">' \
        + "".join(stat(*s) for s in c["stats"]) + "</div>"
    return f'<div class="stack">{_sec_head(c)}{body}</div>'


def lay_steps(c: dict) -> str:
    body = '<div class="steps" style="--n:' + str(len(c["steps"])) + '">' + \
        "".join(step(i + 1, *s) for i, s in enumerate(c["steps"])) + "</div>"
    return f'<div class="stack">{_sec_head(c)}{body}</div>'


def lay_compare(c: dict) -> str:
    cols = ""
    for name, price, unit, items, cls, action in c["plans"]:
        lis = "".join(f'<li>{icon("check", 18)}<span>{esc(x)}</span></li>' for x in items)
        badge = '<div><span class="pill acc">最受欢迎</span></div>' if cls == "hot" else ""
        cols += (f'<div class="card plan {cls}">{badge}<h3>{esc(name)}</h3>'
                 f'<div class="price">{esc(price)}<small>{esc(unit)}</small></div><ul>{lis}</ul>'
                 f'{btn(action, "sm" if cls == "hot" else "sm ghost")}</div>')
    return f'<div class="stack">{_sec_head(c)}<div class="compare" style="--n:{len(c["plans"])}">{cols}</div></div>'


def lay_timeline(c: dict) -> str:
    return f'<div class="stack">{_sec_head(c)}{timeline(c["items"])}</div>'


def lay_quote(c: dict) -> str:
    who = (f'<div class="who">{avatars(c.get("avatars", []))}<div><b>{esc(c["name"])}</b>'
           f'<span>{esc(c["role"])}</span></div></div>')
    return (f'<div class="stack">{_sec_head(c)}<div class="quote"><blockquote>{esc(c["quote"])}</blockquote>{who}</div></div>')


def lay_works(c: dict) -> str:
    return f'<div class="stack">{_sec_head(c)}<div class="works">{c["body"]}</div></div>'


def lay_close(c: dict) -> str:
    meta = (f'<div class="meta">{"".join(f"<span><b>{esc(k)}</b>{esc(v)}</span>" for k, v in c["meta"])}</div>'
            if c.get("meta") else "")
    size = f' style="font-size:{int(c["size"])}px"' if c.get("size") else ""
    return (f'<div class="close"><div class="eyebrow" style="--t-primary:var(--t-accent)">{esc(c.get("kicker", ""))}</div>'
            f'<h1 class="disp"{size}>{title_html(c["title"])}</h1>' + (f'<p class="lead">{esc(c["lead"])}</p>' if c.get("lead") else "")
            + _actions(c.get("actions")) + meta + "</div>")


def lay_table(c: dict) -> str:
    return (f'<div class="stack">{_sec_head(c)}<div class="fill">'
            + table(c["headers"], c["rows"], c.get("hi"), c.get("right", ()), c.get("mono", ())) + "</div></div>")


def lay_splitband(c: dict) -> str:
    """海报内页：左右两块满幅色面。"""
    left, right = c["left"], c["right"]
    size = f' style="font-size:{int(c["size"])}px"' if c.get("size") else ""
    return (f'<div class="splitband"><div style="background:var(--t-primary);color:var(--t-on-primary)">'
            f'<span class="big"{size}>{esc(left[0])}</span><b>{esc(left[1])}</b><span class="desc">{esc(left[2])}</span></div>'
            f'<div style="background:var(--t-accent);color:var(--t-bg)"><span class="big"{size}>{esc(right[0])}</span>'
            f'<b>{esc(right[1])}</b><span class="desc">{esc(right[2])}</span></div></div>')


# ---- 自带整页外框的版式（不套通用页眉页脚） ----
def lay_poster(c: dict) -> str:
    band = "".join(f'<div><b>{esc(k)}</b><span>{esc(v)}</span></div>' for k, v in c["info"])
    size = f' style="font-size:{int(c["size"])}px;line-height:1.02"' if c.get("size") else ""
    return (f'<div class="poster"><div class="top"><span>{esc(c["brand"])}</span><span>{esc(c["tag"])}</span></div>'
            f'<div class="mid"><div class="eyebrow" style="color:var(--t-accent)">{esc(c.get("kicker", ""))}</div>'
            f'<h1 class="mega"{size}>{title_html(c["title"])}</h1><p class="sub">{esc(c["sub"])}</p></div>'
            f'<div class="infoband">{band}</div></div>')


def _doc_side(c: dict) -> str:
    groups = ""
    for group, items in c["toc"]:
        groups += f'<div class="doc-grp">{esc(group)}</div>' + "".join(
            f'<div class="doc-toc{" cur" if name == c.get("current") else ""}">{esc(name)}</div>' for name in items)
    return (f'<aside class="doc-side"><div class="doc-logo"><i>{icon(c.get("logo", "book"), 15)}</i>{esc(c["brand"])}</div>'
            f'{groups}<div class="doc-ver">{pill(c.get("version", "v1.0"), "acc")}<span>{esc(c.get("updated", ""))}</span></div></aside>')


def lay_doc(c: dict) -> str:
    size = f' style="font-size:{int(c["size"])}px"' if c.get("size") else ""
    return (f'<div class="doc">{_doc_side(c)}<div class="doc-main"><div><div class="eyebrow">{esc(c.get("kicker", ""))}</div>'
            f'<h1 class="h1"{size}>{title_html(c["title"])}</h1>'
            + (f'<p class="lead">{esc(c["lead"])}</p>' if c.get("lead") else "") + f'</div>'
            f'<div class="doc-body{" two" if c.get("two") else ""}">{c["body"]}</div></div></div>')


def _dash_side(c: dict) -> str:
    groups = ""
    for group, items in c["nav"]:
        groups += f'<div class="dash-grp">{esc(group)}</div>' + "".join(
            f'<div class="dash-item{" on" if name == c.get("current") else ""}">{icon(ic, 17) if ic else ""}'
            f'{esc(name)}{pill(str(badge), "warn") if badge else ""}</div>' for name, ic, badge in items)
    return (f'<aside class="dash-side"><div class="dash-logo"><i>{icon(c.get("logo", "grid"), 15)}</i>{esc(c["brand"])}</div>'
            f'{groups}</aside>')


def lay_dash(c: dict) -> str:
    kpis = '<div class="kpis' + (f" c{len(c['kpis'])}" if len(c["kpis"]) != 4 else "") + '">' + \
        "".join(kpi(*k) for k in c["kpis"]) + "</div>"
    panels = f'<div class="panels {c.get("panel_cls", "c2")}">{c["panels"]}</div>'
    return (f'<div class="dash">{_dash_side(c)}<div class="dash-main">'
            f'<div class="dash-top"><h1>{esc(c["title"])}</h1>'
            f'<div class="tools"><span>{esc(c.get("tools", ""))}</span>{btn(c.get("action", "导出"), "sm")}</div></div>'
            f'{kpis}{panels}</div></div>')


def lay_record(c: dict) -> str:
    """决策记录：左边是正文（分节），右边一张卡写状态、日期、负责人。"""
    main = "".join(
        f'<div class="rec-sec"><h2>{esc(head)}</h2>' + "".join(f"<p>{esc(x)}</p>" for x in paras) + "</div>"
        for head, paras in c["sections"])
    side = "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in c.get("meta") or ())
    return (f'<div class="record"><div class="rec-main">{main}</div><div class="card rec-side">{side}</div></div>'
            if side else f'<div class="record"><div class="rec-main">{main}</div></div>')


def lay_board(c: dict) -> str:
    """迭代看板：三列，每列若干卡片（标签、负责人）。"""
    cols = ""
    for title, count, cards in c["columns"]:
        body = "".join(
            f'<div class="card kcard"><p>{esc(text)}</p><div class="row">'
            + "".join(pill(p, kind) for p, kind in pills)
            + (avatars(who) if who else "") + "</div></div>" for text, pills, who in cards)
        cols += f'<div class="col"><h3>{esc(title)}<span>{esc(count)}</span></h3><div class="list">{body}</div></div>'
    return f'<div class="stack">{_sec_head(c)}<div class="board">{cols}</div></div>'


def lay_arch(c: dict) -> str:
    """架构分层：左边自上而下的层与数据流，右边是说明。"""
    layers = "".join(
        f'<div class="card layer"><div class="ico">{icon(ic, 22)}</div><div><b>{esc(name)}</b>'
        f'<span>{esc(note)}</span></div></div>' for name, note, ic in c["layers"])
    # 用户没给数据流时只画分层
    flow = (f'<div class="flow"><span class="node">{esc(c["flow"][0])}</span>'
            + "".join(icon("arrow", 18) + f'<span class="node">{esc(n)}</span>' for n in c["flow"][1:]) + "</div>"
            if c.get("flow") else "")
    points = f'<ul class="points">{"".join(point(*p) for p in c["points"])}</ul>' if c.get("points") else ""
    right = (f'<div><h1 class="h1">{title_html(c["title"])}</h1>'
             + (f'<p class="p" style="margin-top:16px">{esc(c["text"])}</p>' if c.get("text") else "") + points + "</div>")
    return f'<div class="layers"><div class="stack3d">{layers}{flow}</div>{right}</div>'


def checks(items: list[tuple[str, str]]) -> str:
    """清单：左边勾选框，右边标题与说明。文档页右栏、准备事项用它填实。"""
    return '<div class="checks">' + "".join(
        f'<div class="card">{icon("check", 20)}<div><b>{esc(title)}</b><span>{esc(note)}</span></div></div>'
        for title, note in items) + "</div>"


def lay_list(c: dict) -> str:
    """行卡清单：items = (编号, 标题, 说明, 右侧附注 HTML)。

    几行的表格放在 760 高的页面上会漂在中间，上下各空两百像素；同样的内容做成
    等分高度的行卡，页面就是满的。"""
    side = bool(c.get("side"))  # 问答式：问在左、答在右，不叠放
    rows = ""
    for k, title, text, tail in c["items"]:
        head = f'<span class="no">{esc(k)}</span>' if k else ""
        if side:
            rows += (f'<div class="card rrow side">{head}<b>{esc(title)}</b>'
                     + (f"<p>{esc(text)}</p>" if text else "")
                     + (f'<div class="rtail">{tail}</div>' if tail else "") + "</div>")
        else:
            rows += (f'<div class="card rrow">{head}<div><b>{esc(title)}</b>'
                     + (f"<p>{esc(text)}</p>" if text else "") + "</div>"
                     + (f'<div class="rtail">{tail}</div>' if tail else "") + "</div>")
    return f'<div class="stack">{_sec_head(c)}<div class="rowlist{c["cls"] if c.get("cls") else ""}">{rows}</div></div>'


def lay_essay(c: dict) -> str:
    prose = f'<div class="measure">{c["body"]}</div>'
    side = f'<div>{c["aside"]}</div>' if c.get("aside") else ""
    return f'<div class="essay">{prose}{side}</div>'


LAYOUTS: dict[str, Layout] = {
    "cover": lay_cover, "statement": lay_statement, "stack": lay_stack, "tiles": lay_tiles,
    "split": lay_split, "showcase": lay_showcase, "stats": lay_stats, "steps": lay_steps,
    "compare": lay_compare, "timeline": lay_timeline, "quote": lay_quote, "works": lay_works,
    "close": lay_close, "table": lay_table, "poster": lay_poster, "doc": lay_doc, "dash": lay_dash,
    "splitband": lay_splitband, "essay": lay_essay, "record": lay_record, "board": lay_board,
    "arch": lay_arch, "list": lay_list,
}

# 这些版式自己撑满整页，不套通用页眉页脚
BARE = {"cover", "close", "poster", "doc", "dash", "splitband", "essay"}

# 产物进 PPT 时（pptx_export）怎么读这些标记——只认文本节点的桥接会把数字卡、
# 要点卡整个漏掉（它们不是 p / li）。PPTX_DECO 是版面装饰：不进幻灯片。
# PPTX_ITEM 是「一张卡」：卡里的几段并成一行，读起来还是一张卡。
PPTX_DECO = frozenset({"no", "n", "av", "sk", "win-bar", "ui-side", "ui-tab", "xlab"})
PPTX_ITEM = frozenset({"card", "step", "rrow", "point", "ti", "ui-kpi"})


def _page_frame(index: int, total: int, pg: dict, spec: dict) -> tuple[str, str, str]:
    """通用页眉 / 页脚。页脚在画布之内、内容之下，独占一行——和翻页栏互不相干。"""
    brand, title = spec["brand"], spec["title"]
    head = (f'<div class="head"><div class="eyebrow">{index:02d} · {esc(pg.get("label", ""))}</div>'
            f'<div class="head-r"><span>{esc(brand)}</span><span>{esc(spec.get("doc", ""))}</span></div></div>')
    right = pg.get("tag") or esc(spec.get("tagline", ""))
    foot = (f'<div class="foot"><span>{esc(pg.get("foot") or title)}</span><span>{right}</span></div>')
    return head, foot, ""


def render_template(spec: dict) -> str:
    """把一份模板规格渲染成自包含的单文件 HTML。

    spec = {id, title, brand, doc, tagline, theme, pages:[{id, layout, label, deep, bg, c, tag, foot}]}
    规格里的 title（含 <br>/<em>）、visual、body 是构建期的受信内容；用户内容走
    esc() 的那条路。
    """
    th = spec["theme"]
    pages, total = [], len(spec["pages"])
    for i, pg in enumerate(spec["pages"], 1):
        layout = pg["layout"]
        inner = LAYOUTS[layout]({"brand": spec["brand"], **pg.get("c", {})})
        cls = "page" + (" deep" if pg.get("deep") else "")
        if layout in BARE:
            fg = f'<div class="fg bare">{inner}</div>'
        else:
            head, foot, _ = _page_frame(i, total, pg, spec)
            fg = f'<div class="fg">{head}<div class="lay">{inner}</div>{foot}</div>'
        pages.append(f'<section class="{cls}" data-page="{esc(pg["id"])}" data-layout="{layout}" '
                     f'aria-hidden="{"false" if i == 1 else "true"}">{pg.get("bg", "")}{fg}</section>')
    bar = (f'<div class="nav deckbar"><span class="brand">{esc(spec["title"])}</span>'
           f'<span class="counter">01 / {total:02d}</span>'
           f'<span class="pager"><button type="button" data-prev aria-label="上一页">←</button><button type="button" data-next aria-label="下一页">→</button></span></div>')
    return ("<!doctype html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>{esc(spec['title'])}</title>\n<!-- 由 htmlninefox/gallery_kit.py 生成，请勿手改；"
            f"重跑 scripts/build_gallery.py -->\n"
            f"<style>{theme_css(th)}\n{SHELL_CSS}\n{TYPE_CSS}\n{COMP_CSS}\n{LAYOUT_CSS}</style>\n</head>\n"
            f"<body>\n<main class=\"stage\" id=\"stage\"><div class=\"canvas\" id=\"canvas\">{''.join(pages)}</div></main>\n"
            f"{bar}\n<script>{DECK_JS}</script>\n</body>\n</html>\n")


# 用户产物专用（画廊不用）：导入素材的长文页、提示版
# 滚动模式：官网这类长页面。画布不再是定尺舞台，页面从上到下排开；
# 视口比画布窄时整体缩放（zoom 影响布局，不用另算高度）。
# 长页模式：页面从上到下排开，窄视口整体缩放（scroll_js 按舞台宽度给画布设 zoom）。body 不能沿用
# 上面的栅格——自动列会被 1280px 的画布撑开，舞台量到的永远是 1280，缩放就永不触发。
SCROLL_CSS = """
html,body{height:auto;overflow:auto}
body{display:block}
.stage{position:relative;overflow:visible}
.canvas{position:relative;left:auto;top:auto;width:1280px;height:auto;margin:0 auto}
.page{position:relative;height:760px;opacity:1;transform:none;pointer-events:auto}
.fox-reveal{opacity:0;transform:translateY(14px)}
.fox-reveal.fox-in{opacity:1;transform:none;
  transition:opacity .6s cubic-bezier(.16,1,.3,1) var(--fox-stagger,0ms),
              transform .6s cubic-bezier(.16,1,.3,1) var(--fox-stagger,0ms)}
@media (prefers-reduced-motion: reduce){.fox-reveal{opacity:1;transform:none;transition:none}}
@media print{.fox-reveal{opacity:1 !important;transform:none !important}}
"""
def scroll_js(step_ms: int, cap_ms: int) -> str:
    """滚动模式的最小脚本：窄视口整体缩放；卡片滚进视口时按次序显形。

    类名沿用 .fox-reveal / .fox-in：导出前 exporting._settle_ambient 就是按这两个类名
    把没显形的元素直接定到终态的。reduced-motion 或没有 IntersectionObserver 时全部直接呈现；
    另有 1.8 秒兜底——内容永远不可见比少一段编排严重得多。
    """
    return (
        "(function(){var s=document.getElementById('stage'),c=document.getElementById('canvas');"
        "function fit(){if(s&&c){c.style.zoom=Math.min(1,s.clientWidth/1280)}}"
        "fit();if(window.ResizeObserver&&s){new ResizeObserver(fit).observe(s)}"
        "else{addEventListener('resize',fit)}"
        "var reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;"
        "var cards=[].slice.call(document.querySelectorAll('.card'));"
        "function showAll(){cards.forEach(function(el){el.classList.add('fox-in')})}"
        "if(reduce||!('IntersectionObserver' in window)){showAll()}"
        "else{var io=new IntersectionObserver(function(es){es.forEach(function(e){"
        "if(!e.isIntersecting)return;var el=e.target;"
        "el.style.setProperty('--fox-stagger',Math.min(__CAP__,(parseInt(el.dataset.foxIndex||'0',10))*__STEP__)+'ms');"
        "el.classList.add('fox-in');io.unobserve(el)})},{threshold:.12});"
        "cards.forEach(function(el,i){el.dataset.foxIndex=i%7;io.observe(el)});setTimeout(showAll,1800)}})();"
    ).replace("__CAP__", str(cap_ms)).replace("__STEP__", str(step_ms))
# 看板只有一行指标卡时，下面不让它空着：指标卡撑满剩余高度
ARTIFACT_CSS = """
.prose{display:grid;gap:14px;align-content:center;max-width:920px;min-width:0}
.prose p{font-size:22px;line-height:1.75;text-wrap:pretty}
.prose .hint{color:var(--t-muted);font-size:20px}
.ghost{color:var(--t-muted)}
.stats.c2{grid-template-columns:repeat(2,minmax(0,1fr))}
.rows{display:grid;gap:11px;padding:4px 2px}
.rows>div{display:flex;align-items:center;gap:12px;font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis}
.rows>div:before{content:'';width:8px;height:8px;border-radius:50%;background:var(--t-primary);flex:none}
/* 版面骨架（页眉、页脚、页码水印、翻页栏）用 CSS 生成内容显示，不做文本节点：
   PPT 导出和点选即改都只认文本节点，它们就只看得到正文。 */
[data-fox-chrome]:empty::after{content:attr(data-fox-chrome);white-space:pre}
/* 用户的要点常常只有一句标题、没有说明——画廊里的卡片是按「标题 + 两行说明 + 小图」设计的，
   照搬会下半截空着。只剩标题的卡片把编号放大、内容居中。 */
.tiles.terse>.tile{justify-content:center;gap:16px}
.tiles.terse .tile .no{font-size:46px;line-height:1;letter-spacing:-.02em}
.tiles.terse .tile h3{font-size:30px;line-height:1.25;margin-top:8px}
/* 没有走势可画的数字不装走势图：数值放大、整卡居中 */
.stats.plain .stat{justify-content:center;gap:14px}
.stats.plain .stat .v{font-size:96px}
.stats.plain .stat .l{font-size:19px}
/* 入场动效（body.fx，只有用户产物有）：换到哪一页，哪一页的标题落纸、卡片依次显形。
   backwards 而不是 both——放完就回到交互档，hover 的抬升不会被动画的终态压住。 */
.fx .page.on .h1,.fx .page.on .disp,.fx .page.on .mega{animation:fx-ink var(--fx-ink,700ms) cubic-bezier(.16,1,.3,1) backwards}
.fx .page.on .card,.fx .page.on .rrow{animation:fx-rise .55s cubic-bezier(.16,1,.3,1) backwards;
  animation-delay:calc(var(--i,0) * var(--fx-step,55ms))}
@keyframes fx-ink{from{opacity:0;transform:translateY(12px);filter:blur(5px)}}
@keyframes fx-rise{from{opacity:0;transform:translateY(14px)}}
@media (prefers-reduced-motion: reduce){.fx .page.on .card,.fx .page.on .rrow,.fx .page.on .h1,.fx .page.on .disp,.fx .page.on .mega{animation:none}}
/* 导入素材的长文：居中的一块浅底版心 */
.fill:has(>.prose){justify-items:center}
.dash-main:has(.panels:empty){grid-template-rows:auto minmax(0,1fr)}
.dash-main:has(.panels:empty) .kpis{grid-row:2;align-content:center}
.dash-main:has(.panels:empty) .kpi{padding:34px 28px}
/* 只有一两条的行卡清单居中排，不拉伸成一张巨卡 */
.rowlist.few{align-content:center;grid-auto-rows:min-content}
.rowlist.few>.rrow{min-height:104px}
.dash-main:has(.panels:empty) .kpi b{font-size:48px}
/* 用户产物里没有「导出」「v1.0」这类缺省的界面字：空的不画 */
.dash-top .tools .btn:empty,.doc-ver .pill:empty{display:none}
/* 指标卡不是四张时按张数分列 */
.kpis.c2{grid-template-columns:repeat(2,minmax(0,1fr))}
.kpis.c3{grid-template-columns:repeat(3,minmax(0,1fr))}
/* 架构分层：用户给了几层就画几层 */
.layers .layer span:empty{display:none}
.prose{width:100%;padding:44px 52px;border-radius:18px;background:color-mix(in srgb,var(--t-text) 4.5%,transparent)}
.prose.short p{font-size:30px;line-height:1.6}
"""


def render_artifact(pages: list[dict], th: dict, *, title: str, brand: str = "", doc: str = "",
                    generator: str = "htmlninefox-kit", mode: str = "deck",
                    motion: dict | None = None) -> str:
    """用画廊设计系统渲染用户的产物。和画廊用同一套样式、同一份脚本，所以「看中哪页」
    在产物里就是那一页的样子。

    pages = [{id, layout, label, deep, bg, c, tag}]。c 里的文字必须已经转义——渲染器
    不认识任何一句内置文案，页面上有的每个字都是用户的。

    和 render_template 只差三处，都是为了让下游照常工作：section 带 slide 类（PPT 导出
    与点选即改按它切页）、翻页栏带 hud 类（导出时整条藏掉）、页眉页脚与页码是版面骨架
    （data-fox-chrome，不是文本节点）。

    mode="deck"（默认）是定尺舞台 + 翻页，单页时不出翻页栏；mode="scroll" 是长页面：
    页面从上到下排开，窄视口整体缩放，没有翻页。
    """
    total = len(pages)
    # 动效人格（_tokens.motion_params_for，v0.9.1 风格轴）：标题落纸时长、卡片显形的间隔与上限
    motion = motion or {}
    ink_ms = max(600, min(1200, int(motion.get("ink_ms", 700))))
    step_ms = max(20, min(90, int(motion.get("reveal_step_ms", 60))))
    cap_ms = max(120, min(480, int(motion.get("reveal_cap_ms", 360))))
    out = []
    for i, pg in enumerate(pages, 1):
        layout = pg["layout"]
        inner = LAYOUTS[layout]({"brand": brand, **pg.get("c", {})})
        cls = "page slide" + (" deep" if pg.get("deep") else "")
        bg = pg.get("bg", "").replace("{n}", f"{i:02d}")
        if layout in BARE:
            fg = f'<div class="fg bare">{inner}</div>'
        else:
            label = pg.get("label") or ""
            number = f"{i:02d}{' · ' + label if label else ''}"
            left = title if brand and title.startswith(brand) else (f"{brand} · {title}" if brand else title)
            head = (f'<div class="head"><div class="eyebrow" data-fox-chrome="{esc(number)}" aria-label="{esc(number)}"></div>'
                    f'<div class="head-r"><span data-fox-chrome="{esc(brand)}"></span>'
                    f'<span data-fox-chrome="{esc(doc)}"></span></div></div>')
            foot = (f'<div class="foot"><span data-fox-chrome="{esc(left)}"></span>'
                    f'<span data-fox-chrome="{esc(pg.get("tag") or "")}"></span></div>')
            fg = f'<div class="fg">{head}<div class="lay">{inner}</div>{foot}</div>'
        out.append(f'<section class="{cls}" data-page="{esc(pg["id"])}" data-layout="{layout}" '
                   f'data-block="{esc(pg["id"])}" aria-hidden="{"false" if i == 1 else "true"}">{bg}{fg}</section>')
    bar = ""
    script = DECK_JS
    if mode == "scroll":
        script = scroll_js(step_ms, cap_ms)
    elif total > 1:
        bar = (f'<nav class="nav deckbar hud" aria-label="翻页"><span class="brand" data-fox-chrome="{esc(brand)}"></span>'
               f'<span class="counter" data-fox-chrome="01 / {total:02d}"></span>'
               f'<span class="pager"><button type="button" id="prev" data-prev data-fox-chrome="←" aria-label="上一页"></button>'
               f'<button type="button" id="next" data-next data-fox-chrome="→" aria-label="下一页"></button></span></nav>')
    shell = SCROLL_CSS if mode == "scroll" else ""
    return ("<!doctype html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<meta name=\"generator\" content=\"{esc(generator)}\">\n"
            f"<meta name=\"htmlninefox-kit\" content=\"{KIT_VERSION}\">\n"
            f"<meta name=\"htmlninefox-mode\" content=\"{esc(mode)}\">\n"
            f"<meta name=\"htmlninefox-motion\" content=\"ink={ink_ms};step={step_ms};cap={cap_ms}\">\n"
            f"<meta name=\"htmlninefox-pages\" content=\"{esc(','.join(pg['id'] for pg in pages))}\">\n"
            f"<title>{esc(title)}</title>\n"
            f"<style>{theme_css(th)}\n{SHELL_CSS}\n{shell}\n{TYPE_CSS}\n{COMP_CSS}\n{LAYOUT_CSS}\n{ARTIFACT_CSS}</style>\n"
            f"<style>:root{{--fx-ink:{ink_ms}ms;--fx-step:{step_ms}ms}}</style>\n</head>\n"
            f"<body class=\"fx\">\n<main class=\"stage\" id=\"stage\"><div class=\"canvas\" id=\"canvas\">{''.join(out)}</div></main>\n"
            f"{bar}\n<script>{script}</script>\n</body>\n</html>\n")


KIT_VERSION = 1
__all__ = ["CANVAS_H", "CANVAS_W", "KIT_VERSION", "LAYOUTS", "Path", "esc", "render_artifact",
           "render_template", "theme"]
