"""gallery_specs.py · 画廊 19 张模板的内容与编排。

画廊里的每一页都是「一种版式 + 一段内容」。版式在 gallery_kit.py，内容在这里：
每个模板一个虚构的品牌与一段自己的故事——模板是给人在上面换内容的，
所以内容本身必须像一份真的做完了的东西。

这条纪律的来历：v0.9.8 体检发现，5 张「归藏系」模板其实是同一套版式换了 5 个
配色、连文案都一字不差，页面上是「可见 / 可选 / 可用」这样的占位词。数量是够了，
19 张里真实独立的设计不到 15 种。

约束：
  * 页面 id 与 build_gallery.py 从清单里读到的旧 id 一一对应，不许增删改名
    （拖拽与采纳链路靠它）。
  * 品牌与数字全部虚构，不引用真实客户、真实产品。
  * 内容要撑得住版式：缩在角落的页面、溢出的页面都会被
    tests/test_gallery_kit.py 的门禁点名。
"""
from __future__ import annotations

from htmlninefox import gallery_kit as k
from htmlninefox.generators import _tokens as tk


def pg(pid: str, layout: str, label: str, **kw) -> dict:
    return {"id": pid, "layout": layout, "label": label, **kw}


def panel(title: str, tab: str, body: str, span_all: bool = False) -> str:
    style = ' style="grid-column:1/-1"' if span_all else ""
    return (f'<div class="card panel"{style}><h3>{k.esc(title)}<span>{k.esc(tab)}</span></h3>'
            f'<div class="fit">{body}</div></div>')


def snip(*rows: str) -> str:
    """卡片底部的小「实物」：日志、版本、地址。rows 是构建期的受信 HTML。"""
    return '<div class="snip">' + "".join(f"<div>{row}</div>" if not row.startswith("<div") else row
                                         for row in rows) + "</div>"


def row(left: str, right: str = "") -> str:
    return f'<div class="row"><span>{left}</span><span>{right}</span></div>'


def coderows(rows: list[tuple[str, str, int, int]]) -> str:
    """访谈编码表：编号 / 主题 / 计数 / 占比条。"""
    return '<div class="ui-main">' + "".join(
        f'<div class="coderow"><span class="mono">{k.esc(code)}</span><b>{k.esc(name)}</b>'
        f'<div class="tr"><i style="width:{pct}%"></i></div><em>{count}</em></div>'
        for code, name, count, pct in rows) + "</div>"


SPECS: list[dict] = []

# =============================================================================
# 落地页 · 暗夜开发者产品页（星野部署平台）
# =============================================================================
VL = k.theme(tk.PRESETS["vercel-dark"])
_vercel_ui = k.ui_shell(
    "星野部署 · 控制台", "星野", ["项目", "部署", "预览", "日志", "设置"], 1,
    k.ui_kpis([("今日部署", "128", "+12%", True), ("平均构建", "38s", "-6s", True),
               ("成功率", "99.2%", "+0.4%", True)])
    + k.ui_panel("构建时长", "近 7 天",
                 k.bars([52, 46, 49, 41, 44, 36, 38], ["一", "二", "三", "四", "五", "六", "日"], hi=6, height=84)),
    dark=True)

SPECS.append({
    "id": "fox-vercel-landing", "theme": VL,
    "name": "星野 · 部署平台产品页", "category": "product",
    "description": "深色开发者产品页：产品假窗、带日志实物块的三支柱卡、带走势图的数字页——适合工具与平台类产品的技术叙事。",
    "title": "星野 · 部署平台产品页", "brand": "星野部署", "doc": "产品页",
    "tagline": "推送即构建 · 分支即预览 · 回滚一键",
    "pages": [
        pg("hero", "cover", "首页", c=dict(
            kicker="XINGYE DEPLOY · 2026",
            title=["构建、预览、<em>上线</em>", "一次提交全完成"],
            lead="推送即构建，分支即预览，回滚一键完成——为长时间盯着日志的眼睛设计的深色部署平台。",
            actions=[("开始部署", ""), ("观看 90 秒演示 →", "ghost")], visual=_vercel_ui),
            bg=k.art(k.glow("-10%", "-34%", 760, "var(--t-accent)", 20),
                     k.glow("60%", "36%", 720, "var(--t-primary)", 34), k.bg_grid("72%", "24%"))),
        pg("features", "tiles", "三条支柱",
           c=dict(title="三条支柱，撑住每一次上线",
                  lead="部署这件事的复杂度不该转嫁给提交代码的人。星野把它收成三件确定的事。",
                  cols=3, tiles=[
                      ("分支即预览", "每个分支自动生成一个可点开的预览地址，评审不用再问「部署好了吗」。",
                       "branch", None, "", snip(row("<span class='pr'>preview-4f2a</span>", "<span class='pill ok'>ready</span>"),
                                                "xingye.dev/4f2a", row("build", "38s"), row("cdn", "<span class='ok'>✓</span>"))),
                      ("原子回滚", "版本按构建原子记录，回滚是一次指向的切换，不存在回滚到一半的状态。",
                       "clock", None, "", snip("<div class='hl row'><span class='pr'>v142</span><span>current</span></div>",
                                               row("v141", "2h ago"), row("v140", "yesterday"), row("v139", "2d ago"))),
                      ("流式日志", "构建日志实时流式输出，失败的那一行直接标红并给出修复建议。",
                       "code", None, "", snip("<div><span class='ok'>✓</span> install 12.4s</div>",
                                              "<div><span class='ok'>✓</span> build 9.1s</div>",
                                              "<div class='hl'><span class='ac'>!</span> typecheck · 3 errors</div>",
                                              "<div class='ac'>→ src/app.ts:41</div>")),
                  ])),
        pg("metrics", "stats", "数字",
           c=dict(title="数字自己说话", lead="过去 90 天，1,284 个团队的 41 万次构建。",
                  stats=[("38", "s", "平均构建时长", "↓ 6s", [52, 46, 49, 41, 44, 36, 38]),
                         ("99.95", "%", "季度可用性", None, [99.9, 99.95, 99.96, 99.94, 99.97, 99.95, 99.96]),
                         ("0", "", "手工发布步骤", "全自动化", [6, 5, 4, 3, 2, 1, 0]),
                         ("128", "k", "每日预览环境", "↑ 9%", [92, 98, 104, 101, 110, 118, 128])])),
        pg("cta", "close", "开始使用",
           c=dict(kicker="GET STARTED", title=["把第一次部署", "压到 <em>五分钟</em> 以内"],
                  lead="连接仓库、选一个分支、点部署——之后的每一次 push 都自动走完整条流水线。",
                  actions=[("连接仓库 →", ""), ("读接入文档", "ghost")],
                  meta=[("免费额度", "每月 100 次构建"), ("上手", "文档 5 分钟"), ("支持", "工作日 4 小时响应")]),
           deep=True,
           bg=k.art(k.glow("50%", "-20%", 900, "var(--t-accent)", 26), k.glow("-14%", "50%", 640, "var(--t-primary)", 34),
                    k.bg_grid("50%", "10%"))),
    ],
})

# =============================================================================
# 看板 · 柔和银灰客户成功面板
# =============================================================================
SS = k.theme(tk.PRESETS["fox-soft-silver"])
_nav = [("工作台", [("总览", "grid", None), ("客户", "users", None), ("工单", "message", 3)]),
        ("分析", [("转化漏斗", "target", None), ("服务健康", "heart", None), ("报表", "chart", None)])]

SPECS.append({
    "id": "fox-soft-dashboard", "theme": SS,
    "name": "星野 · 客户成功面板", "category": "ops",
    "description": "柔和银灰数据面板：应用外框、带走势图的 KPI 卡、柱状与环图并排、漏斗与明细条——长时间值守不刺眼。",
    "title": "星野 · 客户成功面板", "brand": "星野 · 客户成功", "doc": "季度看板",
    "tagline": "Q4 · 每周一 09:00 自动更新",
    "pages": [
        pg("overview", "dash", "总览", c=dict(
            logo="users", nav=_nav, current="总览", title="客户成功总览",
            tools="2026 年第 4 季度 · 第 12 周", action="导出报表",
            kpis=[("提案采纳率", "86.9%", "↑ 3.1 环比", "up", [71, 74, 72, 78, 80, 79, 84, 86]),
                  ("首次响应", "12 分钟", "↓ 2.4 环比", "up", [20, 18, 19, 16, 15, 14, 13, 12]),
                  ("活跃客户", "41", "↑ 6 本月新增", "up", [28, 30, 31, 33, 34, 36, 38, 41]),
                  ("健康分", "92", "↑ 1 环比", "up", [86, 88, 87, 89, 90, 90, 91, 92])],
            panels=(panel("周活跃客户", "近 7 周",
                          k.bars([28, 31, 30, 34, 36, 39, 41], ["W40", "W41", "W42", "W43", "W44", "W45", "W46"],
                                 hi=6, height=290, show_values=True))
                    + panel("提案采纳", "按方案类型",
                            '<div style="display:grid;grid-template-columns:auto minmax(0,1fr);gap:22px;align-items:center">'
                            + k.donut(86.9, "86.9%", "整体采纳率", 156)
                            + k.legend([("产品介绍", "92%", "var(--t-primary)"), ("方案汇报", "88%", "var(--t-accent)"),
                                        ("年度总结", "81%", "var(--x-accent2)"), ("其他", "74%", "var(--t-line-strong)")])
                            + "</div>")))),
        pg("funnel", "dash", "漏斗", c=dict(
            logo="users", nav=_nav, current="转化漏斗", title="从开通到续约",
            tools="第 12 周 · 41 家活跃客户", action="导出报表",
            kpis=[("开通", "100", "本季累计", "up", None), ("首周生成", "77", "转化 77%", "up", None),
                  ("四周活跃", "63", "转化 82%", "up", None), ("续约意向", "58", "转化 92%", "up", None)],
            panels=(panel("转化漏斗", "开通 → 续约",
                          k.funnel([("开通", 100, "100"), ("七日内首次生成", 77, "77"), ("连续两周活跃", 70, "70"),
                                    ("连续四周活跃", 63, "63"), ("表达续约意向", 58, "58")]))
                    + panel("首周流失原因", "访谈 23 家",
                            k.hbars([("没有现成模板", 70, "9 家"), ("不知道从哪开始", 46, "6 家"),
                                     ("品牌素材没准备好", 31, "4 家"), ("其他原因", 31, "4 家")]))
                    + panel("本周改进", "Q4-OKR2",
                            '<div class="callout" style="border-left-color:var(--t-primary);background:var(--t-soft)">'
                            + k.icon("spark", 22) + '<span>「首周生成 → 四周活跃」是全年最薄的一层。按行业预置三套起步方案，'
                            '让新客户第一天就有东西可以改——方案库上线后按行业灰度验证。</span></div>', span_all=True)))),
        pg("health", "dash", "健康", c=dict(
            logo="users", nav=_nav, current="服务健康", title="服务健康",
            tools="实时 · 每 30 秒刷新", action="查看值班表",
            kpis=[("生成服务", "正常", "P99 4.2s", "up", None), ("导出服务", "正常", "队列 3", "up", None),
                  ("回调服务", "观察", "重试率 1.8%", "wn", None), ("本月事故", "0", "连续 46 天", "up", None)],
            panels=panel("服务明细", "近 24 小时", k.table(
                ["服务", "状态", "P99 延迟", "错误率", "队列", "负责人"], [
                    ["生成服务", "正常", "4.2s", "0.03%", "0", "林一舟"],
                    ["导出 · PDF", "正常", "6.8s", "0.11%", "3", "周雨桐"],
                    ["导出 · 演示文稿", "正常", "9.1s", "0.24%", "2", "周雨桐"],
                    ["回调推送", "观察", "2.4s", "1.80%", "41", "陈可"],
                    ["素材存储", "正常", "0.3s", "0.00%", "0", "林一舟"]], hi=3), span_all=True))),
    ],
})

# =============================================================================
# 文档 · 浅色接入文档
# =============================================================================
LL = k.theme(tk.PRESETS["linear-light"])
_toc = [("快速开始", ["三步接入", "获取密钥"]), ("接口", ["事件上报", "状态查询", "失败重放"]),
        ("支持", ["常见问题", "更新日志"])]
_doc = dict(logo="code", brand="星野 · 开发者", toc=_toc, version="v2.4", updated="11-18 更新")

SPECS.append({
    "id": "fox-linear-doc", "theme": LL,
    "name": "星野 · 接入文档", "category": "guide",
    "description": "克制浅色接入文档：左侧目录、编号步骤卡、带语法高亮的接口清单、键帽标注——工程师扫一眼就能动手。",
    "title": "星野 · 接入文档", "brand": "星野 · 接入文档", "doc": "开发者文档",
    "tagline": "v2.4 · 2026 年 11 月更新",
    "pages": [
        pg("overview", "doc", "快速开始", c=dict(
            **_doc, current="三步接入", kicker="GETTING STARTED", title="三步完成接入",
            lead="从创建应用到收到第一条回调，全部步骤不超过十分钟。",
            body='<div class="procedure">'
                 '<div><div><b>创建应用</b><p>控制台「应用」页点新建，填名称与回调域即可，其余字段保持默认。</p></div></div>'
                 '<div><div><b>把密钥放进环境变量</b><p>密钥只在服务端使用，不要提交进仓库；需要轮换时在应用详情页点「轮换」，旧密钥 24 小时后失效。</p></div></div>'
                 '<div><div><b>发起第一次调用</b><p>用右边的最小示例验证连通性，返回 200 即接入成功。</p></div></div>'
                 '<div><div><b>配置回调域</b><p>回调域必须是 HTTPS，并在应用详情页加入白名单；本地调试可以把回调转到本机。</p></div></div></div>'
                 '<div class="doc-body">'
                 '<div class="code">curl -X POST <span class="s">https://api.xingye.dev/v1/events</span> \\\n'
                 '  -H <span class="s">"Authorization: Bearer $XINGYE_KEY"</span> \\\n'
                 '  -d <span class="s">\'{"type":"app.created"}\'</span></div>'
                 '<div class="callout">' + k.icon("lock", 22) + '<span>密钥只放服务端。浏览器、小程序、'
                 '安装包里出现过的密钥一律视为泄露，直接轮换。</span></div></div>',
            two=True)),
        pg("api", "doc", "接口参考", c=dict(
            **_doc, current="事件上报", kicker="API REFERENCE", title="核心接口一览",
            lead="四个接口覆盖 95% 的接入场景。幂等键放在 Idempotency-Key 头里，重复推送是安全的。",
            body='<div class="doc-body two"><div class="doc-body"><div class="api">'
                 '<div><span class="verb post">POST</span><div><b>/v1/events</b><p>上报业务事件，单次最多 500 条；幂等窗口 24 小时。</p></div></div>'
                 '<div><span class="verb get">GET</span><div><b>/v1/status</b><p>查询最近一次事件的处理状态与错误详情。</p></div></div>'
                 '<div><span class="verb post">POST</span><div><b>/v1/replay</b><p>按时间窗重放失败事件，重放不重复计费。</p></div></div>'
                 '<div><span class="verb get">GET</span><div><b>/v1/health</b><p>服务健康检查，不需要鉴权，适合放进探活。</p></div></div></div>'
                 + '<div class="callout">' + k.icon("lock", 22) + '<span>幂等键 24 小时内有效；同一把键重复推送，服务端只处理一次。</span></div></div>'
                 '<div class="doc-body">'
                 '<div class="code">curl -X POST <span class="s">https://api.xingye.dev/v1/events</span> \\\n'
                 '  -H <span class="s">"Authorization: Bearer $XINGYE_KEY"</span> \\\n'
                 '  -H <span class="s">"Idempotency-Key: order-20261118-001"</span> \\\n'
                 '  -d <span class="s">\'{"type":"plan.adopted","plan":"intro-q4"}\'</span></div>'
                 + k.table(["错误码", "含义"], [["400", "请求体不合法"], ["401", "密钥无效或已轮换"],
                                               ["429", "超过限流，带 Retry-After 头"], ["5xx", "服务端错误，已自动重试"]])
                 + "</div></div>")),
        pg("faq", "doc", "常见问题", c=dict(
            **_doc, current="常见问题", kicker="FAQ", title="常见问题",
            lead="按被问到的次数排序。没有找到答案时，工单的平均首次响应是 12 分钟。",
            body='<div class="doc-body"><div class="faq">'
                 '<div><b>回调一直收不到？</b><p>先确认回调域是 HTTPS 且已加入白名单。失败会按 1 / 5 / 30 分钟重试三次，三次都失败后进入「失败重放」队列，保留 7 天。</p></div>'
                 '<div><b>预览环境会被收回吗？</b><p>会。分支合并或删除 24 小时后预览环境自动回收；标记为「保留」的最多留 30 天。</p></div>'
                 '<div><b>本地开发怎么调试？</b><p>安装命令行工具后执行 <span class="kbd">xingye</span> <span class="kbd">dev</span>，本地回调会转到本机的 8620 端口。</p></div>'
                 '<div><b>如何提升限额？</b><p>控制台「用量」页可自助提额，实时生效，不需要联系销售。</p></div></div></div>')),
    ],
})

# =============================================================================
# 演示 · 杂志风电子墨水阅读器发布会（墨屏 Note）
# =============================================================================
EI = k.theme(tk.PRESETS["guizang-magazine"], bg="#F4EFE5", surface="#FFFDF8")

SPECS.append({
    "id": "guizang-editorial-ink", "theme": EI,
    "name": "墨屏 Note · 电子墨水阅读器发布会", "category": "launch",
    "description": "杂志风产品发布会：衬线大标题、设备假屏、带走势图的数据页、十年时间线——适合硬件与新品的克制叙事。",
    "title": "墨屏 Note · 电子墨水阅读器发布会", "brand": "纸间科技", "doc": "冬季发布会",
    "tagline": "不发光的屏幕 · 读四周的电",
    "pages": [
        pg("cover", "cover", "封面", c=dict(
            kicker="纸间科技 · 2026 冬季发布会",
            title=["把一整座图书馆，", "装进 <em>一张纸</em> 里"],
            lead="墨屏 Note：10.3 英寸电子墨水屏，289 克，一次充电读四周。",
            actions=[("立即预约", ""), ("观看发布会回放 →", "ghost")], visual=k.reader("山的四季", 9)),
            foot="11 月 26 日 20:00 · 线上直播", tag="墨屏 Note",
            bg=k.art(k.art_ridges(seed=11, n=5, base=.66, amp=34, step=36, start=.035, gain=.028), k.bg_noise())),
        pg("problem", "statement", "问题", deep=True,
           c=dict(title=["我们每天盯着屏幕 4 小时，", "却读不完 <em>20 页</em> 书"],
                  lead="不是不想读。通知、蓝光和无穷的信息流，把整块的时间切成了碎片。",
                  note=["成年人日均深度阅读 12 分钟", "手机每天被解锁 96 次", "63% 的人一年读完的书不到 3 本"]),
           bg=k.art(k.watermark("20", "right:-30px;bottom:-190px;font-size:640px;opacity:.07"), k.glow("78%", "6%", 720, "var(--t-accent)", 20),
                    k.bg_grid("76%", "20%"))),
        pg("solution", "split", "方案",
           c=dict(title=["像纸一样安静，", "像图书馆一样大"],
                  text="墨屏 Note 不发光。环境光越亮，它越清楚——就像一本真正的书。",
                  points=[("moon", "不发光的墨水屏", "300 ppi，阳光下和纸面一样清楚；没有蓝光，也就没有通知。"),
                          ("battery", "充一次电，读四周", "待机 45 天。按每天读一小时算，一个月只需要充一次。"),
                          ("layers", "十万本书，随手放", "32GB 本地存储，支持开放格式，不绑定任何书城。")],
                  visual=k.reader("第二章 · 风从哪里来", 11))),
        pg("metrics", "stats", "数据",
           c=dict(title="比一代更轻，也更持久", lead="每一项都是在 1,000 台工程机上实测出来的。",
                  stats=[("289", "g", "整机重量", "↓ 31g", [320, 314, 308, 300, 296, 292, 289]),
                         ("4", "周", "单次充电续航", "每天读 1 小时", [2.5, 2.8, 3, 3.2, 3.4, 3.7, 4]),
                         ("300", "ppi", "屏幕像素密度", "↑ 25%", [212, 227, 240, 265, 280, 300, 300]),
                         ("45", "天", "超长待机", None, [30, 33, 35, 38, 40, 43, 45])])),
        pg("roadmap", "timeline", "时间线",
           c=dict(title="从一块工程屏，到今天这一台", lead="三年，四次迭代，每一次都只回答一个问题：怎么让人读得下去。",
                  items=[("2023", "立项", "三个人，一块工程机屏幕。", True), ("2024", "墨屏 Mini", "6 英寸，专为一手阅读设计。", True),
                         ("2025", "Note 一代", "10.3 英寸，第一次把手写笔做轻。", True), ("2026", "Note 二代", "就是今天这一台。", False)])),
        pg("ending", "close", "结尾", deep=True,
           c=dict(kicker="AVAILABLE NOW", title=["翻开 <em>第一页</em>"],
                  lead="墨屏 Note 今日开启预约，12 月 3 日首批发货。",
                  actions=[("立即预约 →", ""), ("找一家线下体验店", "ghost")],
                  meta=[("预约价", "¥1,999"), ("首发", "12 月 3 日"), ("以旧换新", "最高抵 ¥400")]),
           bg=k.art(k.glow("50%", "0%", 820, "var(--t-primary)", 30), k.bg_noise())),
    ],
})

# =============================================================================
# 演示 · 用户调研年报（星野内容交付平台）
# =============================================================================
_codes = [("C-01", "不知道从哪开始", 312, 100), ("C-02", "模板找不到合适的", 268, 86),
          ("C-03", "想要直接改文字", 241, 77), ("C-04", "导出后还要再排版", 197, 63),
          ("C-05", "AI 写的不像我", 163, 52), ("C-06", "客户想看案例", 142, 46)]

SPECS.append({
    "id": "guizang-indigo-research", "theme": SS,
    "name": "星野 · 2026 用户调研年报", "category": "research",
    "description": "调研报告：编码表假窗、四步研究法、带引语面板的发现页、带走势图的核心指标——用数据讲结论。",
    "title": "星野 · 2026 用户调研年报", "brand": "星野 · 用户研究组", "doc": "年度报告",
    "tagline": "1,284 场访谈 · 42 家客户",
    "pages": [
        pg("cover", "cover", "封面", c=dict(
            kicker="用户研究组 · 年度报告",
            title=["1,284 次访谈之后，", "我们改了 <em>三个</em> 判断"], size=72,
            lead="星野内容交付平台 2026 用户调研年报：我们问了什么，听到了什么，明年打算怎么做。",
            visual=k.window("访谈编码 · 主题分布", coderows(_codes))),
            foot="研究负责人 沈知远 · 2026 年 11 月", tag="内部资料"),
        pg("problem", "statement", "被推翻的判断", c=dict(
            title=["三个被数据", "<em>推翻</em> 的判断"],
            lead="年初我们以为的三件事，年末被访谈一个一个推翻。",
            note=["「功能越多越好用」—— 不成立", "「价格是首要顾虑」—— 只排第四", "「没人敢用 AI 文案」—— 68% 的人正在用"]),
            bg=k.art(k.watermark("×3", "right:-40px;bottom:-150px;font-size:520px"), k.bg_grid("82%", "20%"))),
        pg("solution", "steps", "研究方法",
           c=dict(title="我们怎么问", lead="没有问卷，没有题库。每一场都是从一个很具体的问题开始的。",
                  steps=[("招募", "42 家客户，1,284 位使用者，覆盖 6 个行业。", "42 家"),
                         ("访谈", "每人 45 分钟，半结构化，全程录音转写。", "1,284 场"),
                         ("编码", "两人独立编码，分歧当场对齐。", "87% 一致"),
                         ("回访", "把结论带回去，让受访者纠正我们。", "3 轮")])),
        pg("demo", "showcase", "发现",
           c=dict(title="访谈告诉我们的事", center=True,
                  lead="26 个初始主题收敛成 9 个。排在最前面的三个，没有一个是「再加一个功能」。",
                  visual=k.ui_shell("调研面板 · 主题收敛", "研究", ["主题", "受访者", "引语", "报告"], 0,
                                    k.ui_kpis([("有效访谈", "1,284", "+212", True), ("编码一致率", "87%", "+4%", True),
                                               ("核心主题", "9", "-17", True)])
                                    + k.ui_panel("主题出现次数", "Top 3", coderows(_codes[:3]))),
                  floats=[("tl", "26 → 9", "主题收敛"), ("br", "68%", "正在用 AI 文案")])),
        pg("metrics", "stats", "核心指标",
           c=dict(title="几个值得记住的数字", lead="口径写在报告附录，每一项都能追到原始访谈。",
                  stats=[("1,284", "场", "深度访谈", "覆盖 42 家客户", [320, 540, 710, 860, 990, 1130, 1284]),
                         ("9", "个", "核心主题", "从 26 个收敛而来", [26, 22, 18, 15, 13, 11, 9]),
                         ("87", "%", "双人编码一致率", "α = 0.84", [74, 78, 80, 83, 85, 86, 87]),
                         ("4.6", "/ 5", "愿意再次参与", "来年回访意愿", [4.1, 4.2, 4.3, 4.5, 4.5, 4.6, 4.6])])),
        pg("ending", "close", "结尾", deep=True,
           c=dict(kicker="NEXT", title=["把听到的话，", "变成 <em>明年的路线</em>"],
                  lead="三条建议已经进入明年 Q1 的路线评审。完整报告 64 页，欢迎找我们聊。",
                  actions=[("索取完整报告", ""), ("预约一场分享", "ghost")],
                  meta=[("报告", "64 页"), ("数据", "2026.01 – 2026.11"), ("联系", "research@xingye.dev")]),
           bg=k.art(k.glow("70%", "-10%", 860, "var(--t-accent)", 26), k.bg_grid("72%", "14%"))),
    ],
})

# =============================================================================
# 演示 · 瑞士风季度路线评审
# =============================================================================
SW = k.theme(tk.PRESETS["fox-swiss-signal"], bg="#EFEFEB", surface="#FBFBF9")

SPECS.append({
    "id": "guizang-swiss-signal", "theme": SW,
    "name": "路线 · 第四季度路线评审", "category": "review",
    "description": "瑞士国际主义版式：零圆角、巨字水印、直给的数字——适合季度评审、OKR 复盘这类要把话说清楚的场合。",
    "title": "路线 · 第四季度路线评审", "brand": "产品部", "doc": "季度评审",
    "tagline": "少开工 · 多上线",
    "pages": [
        pg("cover", "cover", "封面", c=dict(
            kicker="PRODUCT · ROADMAP REVIEW",
            title=["第四季度", "路线评审"],
            lead="三件事做完，两件事砍掉，一件推倒重做。",
            actions=[("看上季度复盘 →", "ghost")]),
            foot="产品部 · 2026 年 10 月 · 内部材料", tag="Q4",
            bg=k.art(k.watermark("Q4", "right:-60px;bottom:-170px;font-size:600px"), k.bg_grid("30%", "20%"))),
        pg("problem", "statement", "上季度", deep=True,
           c=dict(xl=True, title=["做得多，", "<em>交付得少</em>"],
                  lead="上个季度我们开了 11 个项目，按期上线的只有 3 个。",
                  note=["11 个项目开工", "3 个按期上线", "人均并行 4.2 个项目"]),
           bg=k.art(k.watermark("11", "right:10px;bottom:-200px;font-size:680px;opacity:.08"), k.bg_dots("90deg"))),
        pg("solution", "tiles", "三个决定",
           c=dict(title="第四季度的三个决定", lead="少开工，多上线。每个决定都对应一个月底能检查的数字。",
                  cols=3, tiles=[
                      ("砍到 5 个项目", "在做完之前不开新的。谁的手空出来，就去帮最快要上线的那个。",
                       "branch", "01", "", snip("<div class='hl row'><span>模板市场</span><span class='ok'>继续</span></div>",
                                                row("导出中心重做", "<span class='ok'>继续</span>"),
                                                row("协作编辑", "<span class='ac'>冻结</span>"),
                                                row("移动端", "<span class='ac'>砍掉</span>"))),
                      ("每两周发一次", "不发完不算做完。发布节奏倒逼范围收敛。",
                       "calendar", "02", "", snip(row("10.12", "<span class='ok'>v0.9.6</span>"), row("10.26", "<span class='ok'>v0.9.7</span>"),
                                               row("11.09", "<span class='ok'>v0.9.8</span>"), row("11.23", "v0.9.9"))),
                      ("重做导出中心", "用户访谈里被提到 19 次的问题。这一次先做对，再做多。",
                       "box", "03", "", snip("<div><span class='ok'>✓</span> 按意图自动组包</div>",
                                              "<div><span class='ok'>✓</span> 交付包带字体</div>",
                                              "<div class='hl'><span class='ac'>□</span> 批量导出</div>")),
                  ])),
        pg("metrics", "stats", "本季度目标",
           c=dict(title="月底拿这几个数字对账", lead="不写形容词，只写能数出来的东西。",
                  stats=[("5", "个", "在建项目", "从 11 砍下来", [11, 10, 9, 7, 6, 5, 5]),
                         ("14", "天", "发布周期", "缩短一半", [31, 28, 25, 21, 18, 15, 14]),
                         ("19", "次", "导出中心被提到", "访谈原话", [2, 4, 7, 10, 13, 16, 19]),
                         ("0", "", "新增需求", "冻结到季度末", [6, 5, 4, 3, 1, 0, 0])])),
        pg("roadmap", "list", "排期",
           c=dict(title="五件事，五个负责人", lead="只列本季度要上线的东西。状态每周五更新。",
                  items=[("11.07", "模板市场 UI", "林一舟 · 按意图分组、按调性筛选", k.pill("进行中")),
                         ("11.21", "导出中心重做", "周雨桐 · 先做对，再做多", k.pill("进行中")),
                         ("11.07", "交付包字体子集", "陈可 · 按实际用字裁剪内嵌", k.pill("已上线", "ok")),
                         ("明年 Q1", "协作编辑", "冻结到本季度结束", k.pill("已冻结", "warn")),
                         ("—", "移动端", "不再排期", k.pill("已砍掉", "bad"))])),
        pg("ending", "close", "结尾", deep=True,
           c=dict(kicker="NEXT REVIEW", title=["少做一件事，", "做好 <em>三件</em>"],
                  lead="下次评审：12 月 18 日。带着上线的东西来。",
                  actions=[("看排期表 →", "")],
                  meta=[("下次评审", "12 月 18 日"), ("地点", "3 楼小会议室"), ("时长", "60 分钟")]),
           bg=k.art(k.bg_dots("270deg"))),
    ],
})

# =============================================================================
# 演示 · 牛皮纸品牌十年故事（拾光面包）
# =============================================================================
KS = k.theme(tk.PRESETS["guizang-magazine"], bg="#EBDCC3", surface="#FBF3E4",
             primary="#9A4A1E", accent="#5F6F3A", border="#D9C8A9")
_recipe = ('<div class="ui-main"><div class="ui-h">天然乡村 <span class="ui-tab">No.001</span></div>'
           + "".join(f'<div class="coderow"><span class="mono">{n}</span><b>{name}</b><div class="tr"><i style="width:{pct}%"></i></div><em>{w}</em></div>'
                     for name, n, w, pct in [("T65 面粉", "A1", "1,000g", 100), ("老面", "A2", "180g", 18),
                                             ("水", "A3", "700g", 70), ("海盐", "A4", "20g", 5)])
           + "</div>")

SPECS.append({
    "id": "guizang-kraft-story", "theme": KS,
    "name": "拾光 · 品牌十年故事", "category": "story",
    "description": "牛皮纸色调的品牌故事：配方卡假窗、顾客引语、五年段时间线——适合周年、品牌手册这类有人情味的叙事。",
    "title": "拾光 · 品牌十年故事", "brand": "拾光面包", "doc": "十周年纪念册",
    "tagline": "2016 — 2026 · 自然醒发，当日现烤",
    "pages": [
        pg("cover", "cover", "封面", c=dict(
            kicker="拾光面包 · 2016 — 2026",
            title=["从一台家用烤箱，", "到 <em>十二家</em> 门店"],
            lead="一个面包品牌的十年，和它一直没变的几件事。",
            actions=[("翻一翻这十年 →", "ghost")], visual=k.window("拾光 · 配方卡", _recipe)),
            foot="品牌十周年 · 内部纪念册", tag="拾光面包",
            bg=k.art(k.art_ridges(seed=21, n=5, base=.7, amp=26, step=34, start=.04, gain=.03), k.bg_noise())),
        pg("problem", "statement", "2019", deep=True,
           c=dict(title=["最难的那一年，", "我们差点把酵母换了"],
                  lead="2019 年面粉涨了 40%。换成工业酵母，成本能立刻降下三分之一。我们开了三次会，最后没有换。",
                  note=["2019 年 综合成本 +40%", "三次合伙人会议", "0 次妥协"]),
           bg=k.art(k.watermark("40%", "right:-40px;bottom:-190px;font-size:560px;opacity:.07"), k.glow("78%", "8%", 700, "var(--t-accent)", 30),
                    k.bg_noise())),
        pg("solution", "tiles", "没变的三件事",
           c=dict(title="十年没变的三件事", lead="生意可以慢，这三件事不能让。",
                  cols=3, tiles=[
                      ("天然酵母", "养了十年的老面，每天喂一次，风雨无阻。", "leaf", None, "",
                       snip(row("<span class='pr'>老面 · 2016 年起</span>"), row("04:30", "喂面"), row("07:00", "第一次醒发"),
                            row("10:00", "第二次醒发"), row("14:00", "回种"))),
                      ("当日现烤", "凌晨四点开工。晚上八点以后的东西，不卖。", "sun", None, "",
                       snip(row("<span class='pr'>04:00</span>", "开炉"), row("07:00", "第一炉出炉"),
                            row("12:00", "午市补烤"), row("18:00", "最后一炉"), row("<span class='ac'>20:00</span>", "<span class='ac'>当天不再售卖</span>"))),
                      ("开在社区里", "每家店都开在菜市场或者学校旁边，走路五分钟就能到。", "pin", None, "",
                       snip(row("<span class='pr'>滨江店</span>", "菜市场东门"), row("文二店", "小学对面"),
                            row("湖畔店", "社区中心一楼"), row("留下店", "养老院旁"), row("转塘店", "菜市场北门"))),
                  ])),
        pg("demo", "quote", "顾客的话",
           c=dict(title="有些人买了很多年", lead="这是店长在滨江店的留言本上抄下来的一条。",
                  quote="每天早上七点闻到这个味，就知道该起床了。孩子上小学那年开始买，现在都上初中了。",
                  name="林阿姨", role="滨江店 · 老顾客 8 年", avatars=["林", "周", "陈", "吴"])),
        pg("roadmap", "timeline", "十年",
           c=dict(title="十年，五个节点", lead="没有融资，没有加盟。一家一家开，一年一年过。",
                  items=[("2016", "第一台烤箱", "小区车库，每周只做周五和周六。", True),
                         ("2019", "成本危机", "面粉涨价四成，没有换酵母。", True),
                         ("2021", "中央厨房", "老面有了两个家，互为备份。", True),
                         ("2024", "第十二家店", "第一次出了杭州。", True),
                         ("2026", "十年", "还是那炉面包。", False)])),
        pg("ending", "close", "结尾", deep=True,
           c=dict(kicker="THANK YOU", title=["下一个十年，", "还是 <em>那炉面包</em>"],
                  lead="11 月 28 日，十二家门店同时送出第一万炉面包。",
                  actions=[("领一张十周年面包券", "")],
                  meta=[("时间", "11 月 28 日 07:00"), ("地点", "十二家门店"), ("数量", "每店 100 份")]),
           bg=k.art(k.bg_noise(), k.glow("50%", "-10%", 800, "var(--t-primary)", 34))),
    ],
})

# =============================================================================
# 落地页 · 设计工作室作品集（沙丘事务所）
# =============================================================================
DU = k.theme(tk.PRESETS["fox-editorial-ink"])

SPECS.append({
    "id": "guizang-dune-portfolio", "theme": DU,
    "name": "沙丘事务所 · 设计作品集", "category": "portfolio",
    "description": "编辑风作品集：衬线标题、叠放的抽象作品图、三种合作方式、把丑话说在前面的问题表——工作室的自我介绍。",
    "title": "沙丘事务所 · 设计作品集", "brand": "沙丘事务所", "doc": "作品集 2026",
    "tagline": "一年只接六个项目",
    "pages": [
        pg("hero", "cover", "首页", c=dict(
            kicker="DUNE ATELIER · 作品集 2026",
            title=["让品牌像沙丘，", "长出 <em>自己的形状</em>"],
            lead="沙丘事务所：品牌识别、空间导视与数字体验。一支九个人的小团队，一年只接六个项目。",
            actions=[("看作品 →", ""), ("聊聊项目", "ghost")],
            visual='<div class="stack-art"><div>' + k.tile_art("orbit", {}, 31) + '</div><div>' + k.tile_art("sun", {}, 32) + "</div></div>"),
            bg=k.art(k.art_ridges(seed=41, n=6, base=.58, amp=50, step=40, start=.05, gain=.032), k.bg_noise())),
        pg("features", "works", "作品",
           c=dict(title="三件最近的作品", lead="每一件都是从一个很具体的问题开始的。",
                  body=(k.work("orbit", 51, "山止茶事 · 品牌识别", "把一座山的轮廓收进一个杯垫")
                        + k.work("sun", 52, "回声美术馆 · 空间导视", "三层楼，三种颜色，不用看地图")
                        + k.work("blocks", 53, "栖云民宿 · 数字体验", "订房流程从九步减到三步")))),
        pg("pricing", "compare", "合作方式",
           c=dict(title="三种合作方式", lead="按项目算，不按人天算。",
                  plans=[("单项目", "¥8 万", "起", ["范围明确的单一交付物", "两轮方案，三轮修订", "交付后 30 天免费调整"], "", "联系我们"),
                         ("年度合作", "¥26 万", "/ 年", ["一年内最多 6 个项目", "48 小时内响应", "每季度一次品牌体检"], "hot", "预留档期"),
                         ("品牌陪伴", "面议", "", ["一个人常驻你的团队", "参与每一次关键决策", "按年起签"], "", "先聊一次")])),
        pg("faq", "list", "常见问题",
           c=dict(title="把丑话说在前面", lead="这些问题每一单都会被问到，索性写在这里。", side=True, items=[
               (None, "可以先出方案再签合同吗？", "可以。我们先给一页纸的思路，不收费，也不用它约束你。", None), (None, "多久能开工？", "一般要提前四到六周预约；年度合作伙伴优先排期。", None), (None, "源文件交付吗？", "交付。包括设计稿、字体授权说明和使用手册。", None),
               (None, "接很急的项目吗？", "两周以内的不接——赶出来的东西，我们不署名。", None), (None, "不满意怎么办？", "合同里写明：第一轮方案后可无条件终止，只收第一轮的费用。", None)])),
        pg("cta", "close", "联系我们", deep=True,
           c=dict(kicker="SAY HELLO", title=["聊聊你的", "<em>下一个项目</em>"],
                  lead="发一封邮件，说说你想解决什么问题。48 小时内回。",
                  actions=[("hello@dune.studio", "")],
                  meta=[("工作室", "杭州 · 天目里"), ("每年", "6 个项目"), ("回复", "48 小时内")]),
           bg=k.art(k.art_ridges(seed=42, n=5, base=.7, amp=30, step=38, start=.05, gain=.03))),
    ],
})

# =============================================================================
# 落地页 · 像素花园创作工作台（产品自己）
# =============================================================================
PG = k.theme(tk.PRESETS["fox-pixel-garden"])
_garden_ui = k.ui_shell(
    "像素花园 · 工作台", "花园", ["版式", "内容", "风格", "文件"], 0,
    '<div class="ui-h">我的工作区 <span class="ui-tab">推进 →</span></div>'
    '<div class="ui-kpis" style="--n:2"><div class="ui-kpi"><span>画布节点</span><b>16</b></div>'
    '<div class="ui-kpi"><span>已存版本</span><b>4</b></div></div>'
    # 六类意图的名称与张数照清单实测（INTENT_LABEL 同名）；tests/test_gallery_kit.py 会核对
    + k.ui_panel("模板 · 六类内容", "19 张", k.ui_tiles([
        ("发布会 PPT", "4 张", "deck"), ("落地页", "3 张", "site"), ("数据看板", "3 张", "board"),
        ("海报", "3 张", "poster"), ("架构文档", "3 张", "arch"), ("文档", "3 张", "manual")])))

SPECS.append({
    "id": "pixel-garden-product", "theme": PG,
    "name": "像素花园 · 创作工作台产品页", "category": "product",
    "description": "像素花园自己的产品页：像素马赛克底纹、工作台假窗、六个能力卡——把「放进画布到交付」讲成一条线。",
    "title": "像素花园 · 创作工作台产品页", "brand": "像素花园", "doc": "产品页",
    "tagline": "放进画布 · 推荐组装 · 点选即改",
    "pages": [
        pg("hero", "cover", "首页", c=dict(
            kicker="PIXEL GARDEN · 像素花园",
            title=["把材料放进画布，", "拖成 <em>能交付的网页</em>"],
            lead="一句话、一份 Word、一份 PPT——放进画布，推荐、组装、点选即改，最后得到一个单文件 HTML。",
            actions=[("打开工作台 →", ""), ("看六类产物", "ghost")], visual=_garden_ui),
            bg=k.art(k.art_mosaic(seed=5, cell=28, density=.30, x0=620, y0=0, hole=(0, 150, 780, 620)))),
        pg("features", "tiles", "六个能力",
           c=dict(title="从一句话，到能发出去的东西", lead="每一步都看得见、改得动；AI 只做建议，拍板的永远是你。",
                  cols=3, tiles=[
                      ("放进画布", "文字、文件、图片和散落的模板，拖进同一张画布。", "grid"),
                      ("AI 推荐，带理由", "推荐组合写着为什么这么选，不同意就不采纳。", "spark"),
                      ("看中哪页用哪页", "19 张真实模板，按内容类型分组，按调性筛选。", "layers"),
                      ("点选即改", "预览里单击文字直接改，改完自动存一个版本。", "pen"),
                      ("文案润色逐槽采纳", "AI 给的每一句都和原文并排，数字一个不许改。", "check"),
                      ("一键交付包", "按意图自动组包：HTML、PDF、演示文稿或文档。", "box")])),
        pg("pricing", "stats", "数字",
           c=dict(title="几个数字", lead="全部来自当前版本的真实构建。",
                  stats=[("6", "类", "产物意图", "落地页到架构文档", [1, 2, 3, 4, 5, 6, 6]),
                         ("19", "张", "画廊真实模板", "每张都是单文件 HTML", [6, 8, 10, 10, 14, 17, 19]),
                         ("11", "家", "风格预设", "品牌色自动收进风格范围", [3, 5, 6, 8, 9, 11, 11]),
                         ("0", "", "必需的密钥", "离线规则引擎全程可用", [1, 1, 1, 1, 0, 0, 0])])),
        pg("faq", "list", "常见问题",
           c=dict(title="常见问题", lead="按被问到的次数排序。", side=True, items=[
               (None, "没有 AI 密钥能用吗？", "能。规则引擎全程可用；AI 是可选增强，没有密钥时它照实说不提供。", None),
               (None, "产物是单文件吗？", "是。一个 HTML 文件，没有外部依赖，发出去就能打开。", None),
               (None, "我的内容会上传吗？", "不会。生成在本地完成，只有打开 AI 增强时文案才会发给你配置的模型。", None),
               (None, "能导出成什么？", "PDF、长图、可编辑的演示文稿和文档，也可以直接打成交付包。", None)])),
        pg("cta", "close", "开始", deep=True,
           c=dict(kicker="START", title=["从 <em>一句话</em> 开始"],
                  lead="不用先想清楚版式。先把材料放进去，推荐会告诉你下一步。",
                  actions=[("打开工作台 →", ""), ("读三分钟上手指南", "ghost")],
                  meta=[("上手", "3 分钟"), ("依赖", "零"), ("数据", "留在本机")]),
           bg=k.art(k.art_mosaic(seed=9, cell=34, density=.34, hole=(300, 170, 980, 600)))),
    ],
})

# =============================================================================
# 海报 · 荧光夜跑
# =============================================================================
VB = k.theme(tk.PRESETS["vibrant-poster"])

SPECS.append({
    "id": "fox-vibrant-poster", "theme": VB,
    "name": "霓虹 · 城市夜跑活动海报", "category": "event",
    "description": "高活力活动海报：巨字主视觉、霓虹光斑、楼群剪影、三格信息带——夜跑、派对、音乐节这类要一眼被看见的活动。",
    "title": "霓虹 · 城市夜跑活动海报", "brand": "荧光夜跑", "doc": "活动海报",
    "tagline": "CITY NIGHT RUN · 2026",
    "pages": [
        pg("poster", "poster", "主视觉", c=dict(
            brand="荧光夜跑", tag="CITY NIGHT RUN · 2026", kicker="11 · 29 · 周六 · 20:00 开跑",
            title=["荧光", "夜跑"],
            sub="戴上发光装备，跑过一座亮起来的城。全程 8 公里，终点有音乐和热汤。",
            info=[("日期", "11 月 29 日 周六"), ("集合", "滨江公园东门"), ("报名", "免费 · 限 2000 人")]),
            bg=k.art(k.glow("70%", "10%", 900, "var(--t-primary)", 34), k.glow("-10%", "50%", 700, "var(--t-accent)", 22),
                     k.art_skyline(seed=8, color="var(--t-primary)", min_h=60, max_h=360, x0=700),
                     k.glow("40%", "70%", 600, "var(--t-primary)", 18))),
        pg("details", "splitband", "路线", c=dict(
            left=("8", "公里 · 城市环线", "滨江公园东门出发，沿海边一路跑到老码头，全程封路；每公里一个里程牌，最后一个上坡在第六公里。"),
            right=("3", "个补给站", "水、能量胶，还有最后一站发放的发光装备；跑完在终点凭号码布领一碗热汤。"))),
    ],
})

# =============================================================================
# 看板 · 深色内容交付看板
# =============================================================================
SH = k.theme(tk.PRESETS["shadcn-dashboard"])
_dnav = [("运营", [("交付总览", "grid", None), ("项目", "box", None), ("渠道", "branch", None)]),
         ("质量", [("返工", "pen", 2), ("负责人", "users", None)])]

SPECS.append({
    "id": "fox-shadcn-dashboard", "theme": SH,
    "name": "星野 · 内容交付看板", "category": "metrics",
    "description": "深色高密度看板：折线趋势、按意图的环图、全宽明细表——运营团队盯交付用。",
    "title": "星野 · 内容交付看板", "brand": "星野 · 交付运营", "doc": "周看板",
    "tagline": "近 12 周 · 每周五 17:00 更新",
    "pages": [
        pg("overview", "dash", "总览", c=dict(
            logo="chart", nav=_dnav, current="交付总览", title="本周交付总览",
            tools="第 47 周 · 11 月 17 日 — 11 月 23 日", action="导出周报",
            kpis=[("本周交付", "128", "↑ 12% 环比", "up", [96, 101, 99, 108, 112, 114, 128]),
                  ("按时率", "96.4%", "↑ 1.2 环比", "up", [91, 92, 93, 94, 95, 95, 96]),
                  ("返工次数", "7", "↓ 3 环比", "up", [16, 15, 13, 12, 11, 10, 7]),
                  ("在途项目", "23", "持平", "up", [22, 24, 23, 21, 22, 23, 23])],
            panels=(panel("每周交付量", "近 12 周",
                          k.linechart([86, 92, 88, 97, 101, 96, 104, 99, 108, 112, 114, 128],
                                      ["W36", "W37", "W38", "W39", "W40", "W41", "W42", "W43", "W44", "W45", "W46", "W47"], 640, 300))
                    + panel("按意图", "本周 128 份",
                            '<div style="display:grid;grid-template-columns:auto minmax(0,1fr);gap:22px;align-items:center">'
                            + k.donut(41, "41%", "产品介绍", 150)
                            + k.legend([("产品介绍", "52", "var(--t-primary)"), ("方案汇报", "38", "var(--t-accent)"),
                                        ("培训材料", "23", "var(--x-accent2)"), ("其他", "15", "var(--t-line-strong)")])
                            + "</div>")))),
        pg("details", "dash", "明细", c=dict(
            logo="chart", nav=_dnav, current="渠道", title="渠道与负责人明细",
            tools="本周 · 按交付量排序", action="导出明细",
            kpis=[("直销", "61", "48% 占比", "up", None), ("渠道合作", "44", "34% 占比", "up", None),
                  ("老客户复购", "17", "13% 占比", "up", None), ("其他来源", "6", "5% 占比", "up", None)],
            panels=panel("项目明细", "本周在途 23 个", k.table(
                ["项目", "意图", "负责人", "进度", "计划交付", "状态"], [
                    ["山止茶事 · 品牌介绍", "产品介绍", "林一舟", "100%", "11 月 20 日", "已交付"],
                    ["回声美术馆 · 年度汇报", "方案汇报", "周雨桐", "100%", "11 月 21 日", "已交付"],
                    ["栖云民宿 · 新人培训", "培训材料", "陈可", "80%", "11 月 26 日", "进行中"],
                    ["拾光面包 · 十周年", "产品介绍", "周雨桐", "60%", "11 月 28 日", "进行中"],
                    ["墨屏 Note · 发布会", "方案汇报", "林一舟", "45%", "12 月 2 日", "返工中"],
                    ["沙丘事务所 · 作品集", "产品介绍", "陈可", "20%", "12 月 9 日", "进行中"]], hi=4), span_all=True))),
    ],
})

# =============================================================================
# 文档 · 保温杯使用说明书
# =============================================================================
DC = k.theme(tk.PRESETS["doc-clean"])
_mtoc = [("开始", ["开箱", "首次使用"]), ("日常", ["三档控温", "清洁保养"]), ("参考", ["规格参数", "常见问题"])]
_manual = dict(logo="drop", brand="暖行 · 使用说明", toc=_mtoc, version="R2", updated="2026 版")

SPECS.append({
    "id": "fox-doc-clean-brief", "theme": DC,
    "name": "暖行保温杯 · 使用说明书", "category": "manual",
    "description": "消费品说明书：左侧目录、编号步骤、勾选清单、规格表——开箱即用的那种清楚。",
    "title": "暖行保温杯 · 使用说明书", "brand": "暖行 · 使用说明", "doc": "产品说明书",
    "tagline": "暖行 R2 · 三档控温",
    "pages": [
        pg("cover", "doc", "开箱", c=dict(
            **_manual, current="开箱", kicker="开始使用", title="暖行 R2 · 使用说明书",
            lead="从开箱到第一口热水，大约需要五分钟。",
            body='<div class="procedure">'
                 '<div><div><b>撕掉保护膜</b><p>杯身、杯底和杯口各有一层出厂保护膜，第一次用之前全部撕掉。</p></div></div>'
                 '<div><div><b>用温水洗两遍</b><p>中性洗涤剂加温水即可，不要用钢丝球。杯口硅胶圈可以取下来单独清洗。</p></div></div>'
                 '<div><div><b>充满电再用</b><p>磁吸充电 90 分钟充满，充满后指示灯由呼吸变为常亮。</p></div></div></div>'
                 '<div class="doc-body">' + k.checks([
                     ("保温杯主体 ×1", "R2 · 450ml"), ("磁吸充电底座 ×1", "USB-C 接口"),
                     ("备用硅胶圈 ×1", "口径 42mm"), ("说明书与保修卡 ×1", "请保留购买凭证")])
                 + '<div class="callout">' + k.icon("battery", 22) + '<span>第一次充电请用 5V / 2A 以上的适配器。'
                 '用电脑 USB 口充电会慢一倍左右。</span></div></div>',
            two=True)),
        pg("howto", "doc", "日常使用", c=dict(
            **_manual, current="三档控温", kicker="日常使用", title="三档控温与清洁保养",
            lead="连按杯盖上的触摸键切换档位，指示灯的颜色对应温度。",
            body='<div class="doc-body two"><div class="procedure">'
                 '<div><div><b>选一个温度</b><p>45℃ 给孩子喝，55℃ 泡茶，100℃ 烧水。双击杯盖直接烧水。</p></div></div>'
                 '<div><div><b>等它到位</b><p>到达设定温度后指示灯常亮，并轻轻震一下。</p></div></div>'
                 '<div><div><b>喝之前摇一摇</b><p>静置两小时以上时杯底水温会略高，摇两下更均匀。</p></div></div></div>'
                 '<div class="doc-body"><div style="padding:2px 2px 0">' + k.table(
                     ["档位", "指示灯", "温度", "适合"], [["一档", "绿色", "45℃", "儿童、直接饮用"],
                                                      ["二档", "蓝色", "55℃", "泡茶、冲奶粉"],
                                                      ["三档", "红色", "100℃", "烧水、泡面"]]) + "</div>"
                 '<div class="callout">' + k.icon("shield", 22) + '<span>每周用一次柠檬酸浸泡 20 分钟，'
                 '可以去掉杯底的水垢。不要放进洗碗机。</span></div></div></div>')),
        pg("reference", "doc", "规格参数", c=dict(
            **_manual, current="规格参数", kicker="参考", title="规格参数与常见问题",
            lead="型号 R2，450ml。以下参数在 25℃ 室温下测得。",
            body='<div class="doc-body two"><div>' + k.table(
                ["项目", "参数"], [["容量", "450ml"], ["保温时长", "12 小时（55℃ 以上）"],
                                  ["烧水时间", "约 6 分钟（350ml）"], ["电池", "5,200mAh · 90 分钟充满"],
                                  ["重量", "486g"], ["材质", "316 不锈钢 · 食品级硅胶"]]) + "</div>"
                 '<div class="doc-body"><div class="faq">'
                 '<div><b>为什么烧水很慢？</b><p>室温低于 10℃ 或者电量低于 20% 时会变慢，充满电再试。</p></div>'
                 '<div><b>可以带上飞机吗？</b><p>可以托运，不能随身携带——电池容量超过了随身限额。</p></div>'
                 '<div><b>杯口有味道怎么办？</b><p>新的硅胶圈会有轻微气味，用温水加小苏打泡半小时即可。</p></div>'
                 '</div></div></div>')),
    ],
})

# =============================================================================
# 架构文档 · 瑞士风架构说明
# =============================================================================
SPECS.append({
    "id": "fox-swiss-archdoc", "theme": SW,
    "name": "星洲 · 内容交付平台架构说明", "category": "architecture",
    "description": "瑞士风架构说明：五层分层图、数据流、右侧两条铁律、决策记录表——给新同事讲清楚系统怎么搭的。",
    "title": "星洲 · 内容交付平台架构说明", "brand": "星洲 · 平台组", "doc": "架构说明",
    "tagline": "六段流水线 · 两个铁律",
    "pages": [
        pg("architecture", "arch", "分层",
           c=dict(title=["五层结构，", "两个铁律"],
                  text="任何一层只认识它下面那一层。换掉一层，其余四层不用改。",
                  layers=[("工作台", "画布 · 素材库 · 检查器", "grid"), ("应用层", "生成 / 反馈 / 导出的用例编排", "layers"),
                          ("领域服务", "六个产物意图的规则引擎与智能体", "cpu"), ("存储", "项目目录 · 修订历史 · 配方时间线", "box"),
                          ("导出", "PDF / 演示文稿 / 文档 / 交付包", "box")],
                  flow=["一句话需求", "拆解", "推荐", "生成", "交付"],
                  points=[("shield", "状态只在一处写回", "修订号由唯一拥有者推进，并发编辑永远不会互相覆盖。"),
                          ("branch", "规则不依赖模型", "模型只做增强。拿掉模型，六条链路照常跑通。")])),
        pg("decisions", "list", "决策记录",
           c=dict(title="已经采纳的五个决定", lead="每个决定都写明理由；一年后复审。",
                  items=[("ADR-003", "单一状态写回", "并发编辑互相覆盖过一次。", k.pill("已采纳", "ok")),
                         ("ADR-005", "规则引擎离线可用", "客户环境常常没有网络。", k.pill("已采纳", "ok")),
                         ("ADR-007", "导出层独立队列", "大文件导出堵住普通生成。", k.pill("已采纳", "ok")),
                         ("ADR-009", "站点是组装层", "不破坏单文件承诺。", k.pill("已采纳", "ok")),
                         ("ADR-010", "品牌色收进风格域", "荧光色直接进过产物。", k.pill("复审中", "warn"))])),
    ],
})

# =============================================================================
# 架构文档 · 暗夜决策记录
# =============================================================================
SPECS.append({
    "id": "fox-vercel-archdoc", "theme": VL,
    "name": "星野 · 架构决策记录", "category": "adr",
    "description": "暗色架构决策记录：压测终端、正文加侧栏元数据的记录页、代价与护栏表——技术评审与留档用。",
    "title": "星野 · 架构决策记录", "brand": "星野 · 平台组", "doc": "ADR-007",
    "tagline": "导出层独立队列",
    "pages": [
        pg("context", "split", "背景",
           c=dict(rev=True, title=["为什么导出层", "要一个 <em>独立队列</em>"],
                  text="导出（PDF、演示文稿）和生成共用一个线程池。一个大文件导出，会把后面所有普通生成请求一起堵住。",
                  points=[("chart", "尾部延迟放大 3 倍", "P95 从 0.8s 涨到 2.4s，高峰时段更糟。"),
                          ("users", "排队不分轻重", "一个 30MB 的 PDF 和一次 0.1s 的生成排同一条队。"),
                          ("clock", "高峰期尤其明显", "每周一上午 9 点到 10 点，超时告警集中出现。")],
                  visual=k.terminal("压测 · 共用线程池", [
                      '<span class="d">$</span><span class="o"> xingye load --mix export:30,gen:70</span>',
                      '<span class="d">P50</span>   <span class="o">0.21s</span>',
                      '<span class="d">P95</span>   <span class="s">2.41s</span>  <span class="d">← 生成请求</span>',
                      '<span class="d">P99</span>   <span class="s">6.87s</span>',
                      '<span class="d">超时</span>  <span class="s">1.9%</span>',
                      '',
                      '<span class="p">✓</span> <span class="o">拆队列后重跑：</span>',
                      '<span class="d">P95</span>   <span class="p">0.83s</span>  <span class="d">← 生成请求</span>',
                      '<span class="d">超时</span>  <span class="p">0.02%</span>']))),
        pg("decision", "record", "决策",
           c=dict(sections=[
               ("背景", ["导出与生成共用一个线程池，大文件导出会阻塞普通生成请求，尾部延迟放大三倍。"]),
               ("决策", ["拆队列，不拆进程：导出任务走独立队列、独立并发上限（导出 2、生成 4），生成侧不再被长任务挤压。",
                         "进程内实现，不引入外部消息中间件。"]),
               ("放弃的方案", ["独立导出进程隔离更彻底，但部署形态与运维成本翻倍——桌面单机场景不值得。"])],
              meta=[("编号", "ADR-007"), ("状态", '<span class="pill ok">已采纳</span>'), ("日期", "2026-11-02"),
                    ("负责人", "周雨桐"), ("复审", "2027-11")])),
        pg("tradeoffs", "list", "代价",
           c=dict(title="代价与护栏", lead="每个决定都有代价。写下来，是为了下一个人不用重新发现它。",
                  items=[("01", "并发上限写死在代码里", "调整需要改代码，不能改配置。", k.pill("留一个环境变量入口")),
                         ("02", "监控按进程聚合", "看不到单个任务的排队时长。", k.pill("两个迭代后补")),
                         ("03", "两条队列互不抢占", "导出空闲时，生成的并发不会自动变多。", k.pill("保留退回共用队列的开关")),
                         ("04", "一年后复审", "桌面场景到那时可能已经变了。", k.pill("写进 ADR-007 复审日期", "acc"))])),
    ],
})

# =============================================================================
# 海报 · 双色摄影双年展
# =============================================================================
DD = k.theme(tk.PRESETS["fox-duotone-studio"])

SPECS.append({
    "id": "fox-duotone-poster", "theme": DD,
    "name": "双色 · 城市摄影双年展海报", "category": "event",
    "description": "双色调展览海报：两枚满幅色圆、克制的巨字、三格信息带——展览、艺术节的留白感。",
    "title": "双色 · 城市摄影双年展海报", "brand": "双色摄影双年展", "doc": "展览海报",
    "tagline": "BIENNIAL OF URBAN PHOTOGRAPHY",
    "pages": [
        pg("poster", "poster", "主视觉", c=dict(
            brand="双色摄影双年展", tag="BIENNIAL · 2026", kicker="2026 · 12 · 05 — 2027 · 01 · 18",
            title=["两种颜色，", "一座城"],
            sub="42 位摄影师，用同一座城市的清晨与深夜，做了 168 张两色作品。",
            info=[("展期", "12 月 5 日 — 1 月 18 日"), ("地点", "西岸艺术中心 B 馆"), ("门票", "早鸟 ¥60 · 现场 ¥80")]),
            bg=k.art(k.art_discs([(1000, 560, 520, "var(--t-primary)", .92), (1180, 150, 230, "var(--t-accent)", .95)]),
                     k.bg_noise())),
        pg("details", "splitband", "参观", c=dict(
            left=("42", "位摄影师", "来自 11 座城市，最长的一次拍摄跟了 9 个月；其中 14 位是第一次参加双年展。"),
            right=("168", "张两色作品", "全部为本次展览新作，按清晨与深夜两个时段分成两个展厅；展后出版画册。"))),
    ],
})

# =============================================================================
# 海报 · 像素花园夜谈
# =============================================================================
SPECS.append({
    "id": "fox-pixel-poster", "theme": PG,
    "name": "像素花园 · 夜谈直播海报", "category": "event",
    "description": "像素质感的直播海报：马赛克底纹、直给的大字、三格信息带——直播、线上分享会、工作坊。",
    "title": "像素花园 · 夜谈直播海报", "brand": "像素花园 · 夜谈", "doc": "直播海报",
    "tagline": "LIVE · 第 1 期",
    "pages": [
        pg("poster", "poster", "主视觉", c=dict(
            brand="像素花园 · 夜谈", tag="LIVE · 第 1 期", kicker="11 · 21 · 周六 · 20:00 · 线上直播",
            title=["像素花园", "夜谈第一期"],
            sub="从一张空白画布开始，现场把三份完全不同的素材做成三张页面。观众点单，当场做。",
            info=[("时间", "11 月 21 日 20:00"), ("形式", "直播 + 回放"), ("报名", "免费")]),
            bg=k.art(k.art_mosaic(seed=14, cell=30, density=.36, x0=560), k.bg_grid("74%", "30%"))),
        pg("details", "splitband", "流程", c=dict(
            left=("3", "份素材", "一句话需求、一份 Word、一份 PPT——三种最常见的素材，现场各做一张。"),
            right=("3", "张页面", "落地页、演示、文档——同一篇内容的三种出口，用的是同一套颜色和字体。"))),
    ],
})

# =============================================================================
# 看板 · 迭代进度看板
# =============================================================================
SPECS.append({
    "id": "fox-linear-dashboard", "theme": LL,
    "name": "狐构 · 迭代进度看板", "category": "ops",
    "description": "浅色迭代看板：三列看板卡片、燃尽折线、值班表、会议决定——周会、sprint 复盘用。",
    "title": "狐构 · 迭代进度看板", "brand": "狐构 · 迭代 41", "doc": "迭代看板",
    "tagline": "每周五 17:00 冻结",
    "pages": [
        pg("board", "board", "看板",
           c=dict(title="迭代 41 · 进行中", lead="本周四张在跑，三张待办，五张已经完成。",
                  columns=[
                      ("进行中", "4", [("导出队列拆分", [("架构", ""), ("2 点", "acc")], ["周", "陈"]),
                                   ("画廊视觉翻新", [("设计", "acc")], ["林"]),
                                   ("读屏审计 · 第二轮", [("质量", "")], ["吴"]),
                                   ("站点页面自定义清单", [("功能", "")], ["陈", "林"])]),
                      ("待办", "3", [("模板市场 · 分组折叠", [("界面", "")], ["林"]),
                                   ("对比度实验", [("研究", "acc")], []),
                                   ("上游巡检月度化", [("运维", "")], ["吴"])]),
                      ("已完成", "5", [("多页站点组装层", [("功能", ""), ("已上线", "ok")], ["陈"]),
                                      ("交付包字体子集", [("导出", ""), ("已上线", "ok")], ["周"]),
                                      ("品牌色收进风格域", [("设计", ""), ("已上线", "ok")], ["林"]),
                                      ("发版基线", [("发布", ""), ("已上线", "ok")], ["周"]),
                                      ("主线功能巡检", [("质量", ""), ("已上线", "ok")], ["吴"])])],
                  )),
        pg("burndown", "stack", "燃尽",
           c=dict(title="本周燃尽", lead="周五收口没有问题；唯一的风险项是读屏审计的范围还没有圈定。",
                  body_cls="fill", body='<div class="card panel" style="height:100%"><h3>剩余故事点<span>目标 0 · 当前 5</span></h3>'
                  '<div class="fit">' + k.linechart([12, 11, 11, 9, 6, 5], ["周一", "周二", "周三", "周四", "周五", "下周一"], 900, 310)
                  + "</div></div>")),
        pg("oncall", "table", "值班",
           c=dict(title="下周值班表", lead="一线 15 分钟内响应，二线 30 分钟内接手；升级路径写在值班手册第 2 节。",
                  headers=["日期", "一线", "二线", "负责范围", "交接物"],
                  rows=[["周一 12.07", "林一舟", "陈可", "生成与画布", "周一站会纪要"],
                        ["周二 12.08", "陈可", "周雨桐", "导出与交付包", "导出队列日巡记录"],
                        ["周三 12.09", "吴清", "林一舟", "模板与画廊", "画廊巡检截图"],
                        ["周四 12.10", "周雨桐", "吴清", "发版与巡检", "候选包校验值"],
                        ["周五 12.11", "林一舟", "陈可", "迭代冻结", "冻结清单与回滚点"],
                        ["周末 12.12 – 12.13", "值班热线", "吴清", "只接 P0", "事件时间线"]], hi=4)),
        pg("notes", "list", "决定",
           c=dict(title="本周定下来的三件事", lead="纪要摘录。原话在会议记录里，这里只写结论。",
                  items=[("决定 1", "站点不做内容管理", "站点是静态多页加一个压缩包，托管交给用户自己的渠道。", k.pill("已定", "ok")),
                         ("决定 2", "外部模板库分三小批接入", "一次全接会让画廊变成没人愿意翻的长列表；三批，每批都过覆盖矩阵和许可审查。", k.pill("已定", "ok")),
                         ("决定 3", "功能巡检进发版必跑清单", "测试全绿不等于服务可用——这句话已经被实锤过三次。", k.pill("已定", "ok"))])),
    ],
})

# =============================================================================
# 文档 · 杂志风深度长文
# =============================================================================
MZ = k.theme(tk.PRESETS["guizang-magazine"])

SPECS.append({
    "id": "fox-guizang-doc", "theme": MZ,
    "name": "归藏 · 深度长文", "category": "essay",
    "description": "杂志感长文：首字下沉、两倍行高的版心、右侧引言拉排——专栏、深度内容、有观点的文章。clean-room 原创，AGPL 系只学方法不搬码。",
    "title": "归藏 · 深度长文", "brand": "归藏 · 长文", "doc": "专栏",
    "tagline": "模板不是皮肤，是内容的骨架",
    "pages": [
        pg("cover", "cover", "封面", c=dict(
            kicker="归藏 · 长文 · 第 07 期",
            title=["模板不是皮肤，", "是内容的 <em>骨架</em>"],
            lead="一篇长文页该长什么样，取决于它在讲什么，而不是它想穿什么衣服。"),
            foot="专栏 · 第 07 期", tag="约 6 分钟"),
        pg("body", "essay", "正文", c=dict(
            body="<p>骨架决定读者按什么顺序消化信息：论述型靠段落推进，数据型靠证据排布，叙事型靠节奏换气。色板与字体是气质层，它可以换；顺序换错了，多贵的字都救不回来。</p>"
                 "<p>这也是「内容类型」被放在第一步的原因——它是骨架的选择，其余都是装饰。先决定读者按什么顺序读，再决定他们看到什么颜色。</p>"
                 "<p>所以拿到一篇稿子，先别问它想用什么颜色。先问：读者需要按什么顺序知道哪几件事？把这个顺序排出来，版式自己就长出来了——哪一段该大、哪一段该退到边上，都不再是口味问题。</p>"
                 "<p>装饰每多一分，论证就轻一分。把骨架搭对，把事实摆稳，把多余的形容词删掉，剩下的交给留白。</p>",
            aside='<div class="pull">先决定读者按什么顺序读，再决定他们看到什么颜色。</div>')),
        pg("closing", "close", "结语", deep=True,
           c=dict(kicker="结语", title=["少一点装饰，", "多一点 <em>论证</em>"],
                  lead="长文页最贵的资源，是读者的注意力。",
                  actions=[("读上一期 →", "ghost")],
                  meta=[("专栏", "第 07 期"), ("下一篇", "版式里的节奏"), ("订阅", "每周五更新")]),
           bg=k.art(k.art_ridges(seed=61, n=5, base=.7, amp=30, step=38, start=.05, gain=.03), k.bg_noise())),
    ],
})

# =============================================================================
# 架构文档 · 技术方案评审
# =============================================================================
SPECS.append({
    "id": "fox-soft-archdoc", "theme": SS,
    "name": "星野 · 技术方案评审", "category": "rfc",
    "description": "柔和的技术方案评审：问题陈述、三个备选方案并排、结论页——RFC、方案对比、选型记录。",
    "title": "星野 · 技术方案评审", "brand": "星野 · 平台组", "doc": "RFC-021",
    "tagline": "外部模板库怎么接",
    "pages": [
        pg("proposal", "statement", "提案",
           c=dict(title=["外部模板库 34 套，", "要不要 <em>一次全接</em>"],
                  lead="一次全接选择面最大；但画廊会长到没人愿意翻。",
                  note=["外部库 34 套 · 许可允许整条引入", "现有画廊 19 张", "每多一张，单张被看到的概率就低一分"]),
            bg=k.art(k.watermark("?", "right:20px;bottom:-190px;font-size:560px;opacity:.05"), k.bg_grid("78%", "22%"))),
        pg("compare", "compare", "备选方案",
           c=dict(title="三种接入形态", lead="评审的结论是 B：精选分批。",
                  plans=[("整条引入", "A", "", ["选择面最大", "画廊列表过长", "同质化不可控"], "", "不采纳"),
                         ("精选分批", "B", "", ["按意图分三小批", "每批过覆盖矩阵与许可审查", "画廊密度可控"], "hot", "采纳"),
                         ("仅作参考", "C", "", ["不进画廊", "选择面不变大", "失去现成可用的价值"], "", "不采纳")])),
        pg("decision", "close", "结论", deep=True,
           c=dict(kicker="DECISION", title=["采纳 <em>B</em>：精选分批"],
                  lead="第一批（落地页与文档）随本批发布；每批结束回看采纳率，两批数据决定第三批去留。",
                  actions=[("看评审记录 →", "")],
                  meta=[("编号", "RFC-021"), ("状态", "已通过"), ("评审", "2026-11-16")]),
           bg=k.art(k.glow("64%", "-6%", 860, "var(--t-accent)", 26), k.bg_grid("68%", "12%"))),
    ],
})

# =============================================================================
# 海报占位校验：以上共 19 张
# =============================================================================
assert len({s["id"] for s in SPECS}) == 19, len({s["id"] for s in SPECS})
