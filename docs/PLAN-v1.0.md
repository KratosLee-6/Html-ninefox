# PLAN-v1.0 · 正式可用版本路线（2026-11-14 定稿）

**使命**：从「能用的工具」到「正式可用的产品」——把 0.9.x 攒下的能力发出去、
把输出端升级到站点级、把选择面撑起来、把质量债清干净，然后以 v1.0 名号正式发布。

**北极星标尺**（[VISION.md](VISION.md)）：每个新能力都必须同时有**结构化数据形态**
（API 可驱动）与**界面形态**（人可见可改）——只有其一就是断链。

---

## 一、v1.0 的 Definition of Done（正式可用的判定，全部可验证）

| # | 判定 | 验证方式 |
|---|---|---|
| 1 | 发布物与主线一致 | GitHub Release 资产版本 = main = 桌面安装包（攒批归零） |
| 2 | 站点级输出可用 | analyze/generate 产出多页站点：页间导航真实可达、站点 zip 导出、巡检项通过 |
| 3 | 模板选择面撑起来 | 画廊 ≥18 张（6 意图 × ≥3 覆盖矩阵绿）+ 外部库接入 + 市场 UI 采纳真链 |
| 4 | 全链路离线可用 | 零密钥巡检 12+ 项全 PASS（`verify_mainline.py` 扩版） |
| 5 | 无障碍基线 | 读屏器审计走查完成，role/aria 缺口清零或如实挂账 |
| 6 | 桌面形态人工验收 | 壳双击清单（双击→加载→工作台→托盘→关窗回收）机主签字 |
| 7 | 质量债不再恶化 | 间距 burn-down 只禁变差；已知 flake 归零；preflight 七套绿 |
| 8 | 文档与实物一致 | README/SKILL/CHANGELOG/RELEASE-NOTES 与 v1.0 逐字对齐（统规口径） |
| 9 | 方案可整套复用 | Playbook：从 Project 存整套（版式+预设+覆盖+页面+文案）→ 一键复用还原 → 换客户需求/主色/字体仍保版式；API 与工作台双形态 |

---

## 二、批次切分（每批有独立验收，完成一批发一批的里程碑）

| 批次 | 内容 | 规模 | 验收门禁 |
|---|---|---|---|
| **v0.9.6 发版基线**（2026-11-14 起随时可开工） | 把攒在 main 上的 0.9.1~0.9.5+巡检修复**正式发出去**：版本同步 → RELEASE-NOTES/CHANGELOG（补 0.9.1~0.9.6 六批）→ 全量 pipefail → tag+Release（全部资产 sha256）→ verify_mainline 进发版前必跑清单；机主侧：OSS 补传 + 壳人工清单 | ≈1 天 | Release 资产 sha256 齐 · wheel 抽查（新模块在包内）· 巡检 12/12 · CI 双绿 |
| **v0.9.7 多页站点（E）✅（2026-11-16 落地）** | 输出端质变：**站点 = 多个单文件页 + 共享 token + 站内导航**（不破坏单文件承诺，site 是组装层不是新引擎）。①site.json 结构（页面清单/共享令牌/导航树——机器形态）②analyze 识别「做一个站点」类 brief → 多页配方（首页+详情+关于）③generate 落盘多页目录（site/ 三页）+ site_preview_url④导出：bundle 含 site/（相对链接 zip 内自洽）⑤巡检 +2 项全 PASS（共 14 项）。**实际落地比预估轻**：复用 family/切片语义后 1 天内完成；自定义页面清单与站点级 UI（页面树/站点预览画布节点）留待后续批 | 预估 4-5 天 | 端到端门禁（brief→site.json→多页落盘→页间链接可达→zip 回读）✓ · 变异 CAUGHT ✓ · 单文件产物回归不变 ✓ |
| **v0.9.8 模板生态（B/C 档）✅（2026-11-16 落地）** | 选择面质变：①画廊 **19 张**（6 意图全 ≥3：3/4/3/3/3/3；**4 家闲置 preset 全部上画廊**：vercel-dark×2/linear-light×2/fox-duotone-studio/fox-soft-silver；deck 同质化重排 guizang-indigo-research→fox-soft-silver；`_tokens.list_presets()` 让 preset 覆盖软门变硬门）②**市场 UI**：版式面板按意图六组（组名带张数）+ 调性筛选 chips（7 档）+ 采纳真链沿用；pure 门禁抓顶层 window 赋值→bridge 函数内挂载③**外部库 34 套未接**（RFC-021 决定 B 精选分批，见 fox-soft-archdoc 模板——挪后续批）④preset 扩族未做（挪 v1.0 后）⑤`scripts/check_upstream.py` 上游巡检（死链/许可变化硬失败；首跑 4 家有上游更新提示，无死链） | ≈4 天→实际 1 天 | 每意图 ≥3 门禁 ✓ · 画廊契约 19 张八字段 ✓ · 浏览器实证（chips 7/分组六意图/筛选互斥/零 JS 错）✓ |
| **v0.9.9 视觉翻新半批 + 导出联盟 ✅（2026-11-22 落地）** | ①**模板视觉翻新半批**（[EVAL-refero-design](EVAL-refero-design-20261116.md)）：mood board（Refero 参考板 + 设计源）→ Design Tokens 层重做（排版节奏/阴影深度/细节清单）→ 3 张代表模板重做视觉层对照参考板（骨架/内容/契约不动）✅（fox-vercel-landing 暗夜 landing：顶导航+渐变光斑+macOS 假窗；fox-soft-dashboard：双层阴影 KPI 卡+tabular-nums+sparkline；fox-linear-doc：左目录侧栏+42em 版心+kbd；前后对比存证 docs/evidence/visual-refresh/）②**ppt-master 联盟接入 ✅**（data/alliance/ppt-master.yaml：export-adapter 型、intents 空不进产物路由避平分抢占、MIT、79.2k★、fallback local:pptx 与自研导出互补）③设计源清单巡检入月度（Refero 付费墙内，参考板改用 vercel/linear/stripe 公开首页+设计知识提炼）| ≈2-3 天 → 实际 1 天 |
| **v0.9.10 画廊设计系统 ✅（2026-11-30 落地）· 方案库未动** | ①**没按原计划「只动视觉层、骨架/内容/契约不动」做**——一张张修修不动（精修完 3 张，第 4 张又是老样子：36 处「可见/可选/可用」占位、封面标题全在讲工具自己），改成**设计系统生成**：`htmlninefox/gallery_kit.py`（23 种版式 + 组件 + 图形 + 假窗自适应缩放）+ `scripts/gallery_specs.py`（19 份规格，每张一个独立场景与自己的品牌）→ `scripts/build_gallery.py` 生成画廊与清单。**页面 id 是契约**：原 69 页全部保留，迭代看板新增「值班表」页 → 70 页 ②**逐页视觉门禁**（`tests/test_gallery_kit.py` + `scripts/gallery_probe.py`）：溢出 / 裁字 / 互相遮挡 / 标题行出盒 / 假窗缩放 / 缩在角落 / 脚本报错，70 页 0 问题；变异验证 7 项全部会报。另有：深色页主色与强调色自动提亮到 ≥4.5:1、版式类名撞车、占位文案、跨模板重复句、封面假窗数字照清单实测 ③**顺带查出两道空转门禁并修掉**：反模式测试扫的是不存在的目录；服务端用例写死旧文案当指纹（改为「接口返回与磁盘文件逐字节一致」） ④**没做，挪下一批**：方案库（Playbook）；**「所选即所得」**——内置画廊选中后带进产物的只有页面清单，版式与配色都不过去（北极星「看中哪页用哪页」的缺口，`application.py` 生成链路核实）；canvas flake 专项 | ≈3-4 天 → 视觉部分 1 天 | 漂移门禁 `build_gallery.py --check` ✓ · 70 页 × 7 项 0 问题 ✓ · 变异 CAUGHT ✓ · 画廊相关 39 项全绿 ✓ · 全量 **973 passed / 4 skipped** ✓ · 巡检 14/14 ✓ |
| **v0.9.11 所选即所得 + 产物里的话只来自用户 ✅（2026-12-08 落地）** | ①**彻底清掉六类生成器与前端 `BLOCK_TEXT` 内置的虚构 SaaS / 工具广告文案**（`generators/_content.py` 内容池 + `generators/_pages.py` 六类共用页面引擎 + 六类生成器全迁 `gallery_kit.py`）：自动模式只出有内容的页，显式选页一页不丢、空页出可点改的「【待补充】」提示版，支持每页独立内容 `content.pages`；素材分块坚持「只在完整上版时才算取用」（`pool.take/whole` + `claims/used/lost` 释放），长文自动续页，不截断不丢失 ②**画廊真正「所选即所得」**：选模板或单页把版式、深色、背景装饰与配色预设一起带进产物（`application.py` 只传 `gallery_id` 也默认带预设，显式 `template` 仍可混搭），12 个基础区块全意图标配接住 ③**排版与标题治理**：`fit_title` 按文字栏宽度断行与降字号（5 意图 × 3 标题零溢出），引号内长标题保留完整不被多剥，单价定价页自动用大号数字卡 ④**长页缩放与首屏竞态根治**：补齐 `SCROLL_CSS` 的 `body{display:block}` 修复窄视口缩放与落地页点选即改；治掉被误记三次 flake 的 `test_canvas_project_delete` 根因（首屏 `init()` 异步落定前的选中/状态竞态） | 预估 3 天 → 实际 2 天 | 诚实与所选即所得门禁 `test_content_honesty.py` 全绿 ✓ · 画廊漂移 `build_gallery.py --check` ✓ · 巡检 14/14 ✓ · 全量 **1,126 passed / 4 skipped**（13 分 23 秒，0 败）✓ |
| **v0.9.12 方案库 + 质量收口 + rc** | 方案库（Playbook）/ 读屏器审计（键盘专项另一半）/ 间距 burn-down 只禁变差 / impeccable D 吸收 / APCA 实验（可选）；rc：功能冻结全量验收（巡检 + preflight + 三平台 CI + 壳真装 + **北极星五动词逐项演示：调/组/产/导/汇**）→ v1.0 正式发布「从 0.9.0 到 1.0：桌面化→AI 深化→站点与方案」 | ≈3 天 | DoD 八条签字（站点判定加方案库条目） · rc→1.0 零功能变更 |

**合计约 3 周量级**；顺序的理由：先立基线（发布物=主线）→ 再做最大增量（站点）→ 再扩生态（模板）→ 清债 → rc。批次间无硬依赖，v0.9.7/0.9.8 可并行切。

---

> **2026-12-22 进度（已合入 main 开发批，未发版）**：v0.9.12 的「方案库 Playbook」第一批已实现，并经 M4 只读架构
> 评审 + 修复其全部 P0/P1 发现——保存整套方案 → 一键复用（0.9.12 起产物逐字节还原）→ 换客户需求/主色/字体
> → 删除；新增 `htmlninefox/playbooks.py`、`/api/playbooks*`、`lifecycle-playbooks.js`，门禁
> `tests/test_playbooks.py`（31 条）+ `tests/test_playbook_ui.py`（真实浏览器）。补齐 venv 可选依赖后
> 全部修复后最终全量回归 1158 passed / 4 skipped，`scripts/verify_mainline.py` 15/15 PASS，
> `e2e_verify.py` 22/22，`build_gallery.py --check` 一致。读屏器审计 / 间距 burn-down / rc 收口与正式发版未完成；
> 迭代记录与未决项见 [ITERATION-v0.9.12-WIP.md](ITERATION-v0.9.12-WIP.md)。
>
> **内容线（不占版本号）**：小红书图文生产重新纳入收口清单——见 [XHS-CONTENT-LINE.md](XHS-CONTENT-LINE.md)。
> 2026-12-22 已出「方案库一键复用」8 卡草稿（成稿待发）；「小红书图文」是否做进产品（新意图 / 3:4 导出 /
> 联盟接入）是 v0.9.13+ 候选，未进当前 DoD。

## 三、挂账清偿表（v1.0 前必须归零或签字保留）

| 挂账 | 状态 | 归属批 |
|---|---|---|
| 攒批 0.9.1~0.9.5 未发版 | 代码全绿，发布物停在 0.9.0 | **v0.9.6** |
| OSS 0.8.4~0.9.0 六版补传 | 机主动作（ZCode 侧公网回读验证） | v0.9.6 |
| v0.9.0 壳双击人工清单 | 机主桌面行为 | v0.9.6 |
| v0.9.5 发布帖 | 就绪待发（2026-11-13 全套） | 随 v0.9.6 发版帖合并或单独发 |
| 读屏器审计 | 未动工 | v0.9.9 |
| 间距 burn-down（95 处） | 基线在，未收敛 | v0.9.9 |
| canvas_project_delete 三次 flake | ✅ 已治根因（2026-12-08：非 flake，根因=首屏 `init()` 异步落定前选中与 `#tl-status` 竞态，已修 `fox-core.js` 条件清选并等 `allowNodeEnter`） | v0.9.11 |
| impeccable D（durable-truth） | 未动工 | v0.9.9 |
| 做同款/做新一期（连载）、封面矩阵导出 | v1.0 观察项，**不进 DoD** | v1.0 后讨论 |

---

## 四、风险与既有雷区（承接 0.9.x 教训）

1. **发版链契约**：改流水线必须同步 `test_packaging_matrix.py`（字面量锁）；版本同步必须在全量回归**启动前**完成；`git push` 重试循环必须 `set -o pipefail`。
2. **每批完成必须跑 `verify_mainline.py`**——0.9.5 巡检实锤：套件绿 ≠ 服务可用（feedback resolve / recipe-run 白名单 / OKLCH 顺序三个 bug 都是它抓的）。
3. **模板接入合规**：MIT 保留版权声明入 manifest（origin+license 必填）；AGPL 系只学方法不搬码（guizang 红线）；新成员防路由平分抢占（guidance-source 不进产物候选——0.9.5 教训）。
4. **站点批不破坏单文件承诺**：单文件产物路径的行为回归门禁必须照旧全绿；站点是组装层。
5. **外部库 34 套分批接**：一次全接会让画廊 UI 变长列表——按意图分 3 小批，每批过覆盖矩阵。

---

## 五、需要机主拍板

1. **发版命名**：攒批内容发 **v0.9.6**（推荐——v1.0 名号留给站点落地后的正式版），还是直接叫 v1.0-rc.1？
2. **站点形态边界**：站点 = 静态多页 + 相对链接 + zip 导出（推荐，零服务端）；不做 CMS/托管？
3. **模板 C 档节奏**：34 套外部库 B 档（18 张原创）之后马上接，还是 v1.0 后？（全做 ≈ 多 1.5 天）
