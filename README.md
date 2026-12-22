<div align="center">
  <img src="htmlninefox/server/static/logo-horizontal.svg" width="430" alt="Html九尾狐 Pixel Garden Logo">
  <h1>Html九尾狐 · HTML 创作工作台</h1>
  <p><strong>把文字、文件、图片和散落的 HTML 模板放进一张无限画布，经过分析、推荐、自由组合与反馈迭代，生成真正可交付的单文件 HTML。</strong></p>
  <p>个人开源项目 by <a href="https://github.com/KratosLee-6">KratosLee</a> · 默认中文 · 离线规则引擎可用 · AI 可选增强</p>
  <p><strong>简体中文</strong> · <a href="README.en.md">English</a></p>
</div>

<div align="center">

[![App Release](https://img.shields.io/badge/app-v0.9.6-173C8F)](https://github.com/KratosLee-6/Html-ninefox/releases/tag/v0.9.6)
[![DSH Plugin](https://img.shields.io/badge/DSH_plugin-0.1.0--preview.1-49B894)](https://github.com/KratosLee-6/Html-ninefox/releases/tag/dsh-htmlninefox-v0.1.0-preview.1)
[![Build Packages](https://github.com/KratosLee-6/Html-ninefox/actions/workflows/build-release-packages.yml/badge.svg)](https://github.com/KratosLee-6/Html-ninefox/actions/workflows/build-release-packages.yml)
[![Test CI](https://github.com/KratosLee-6/Html-ninefox/actions/workflows/test.yml/badge.svg)](https://github.com/KratosLee-6/Html-ninefox/actions/workflows/test.yml)
[![Tests](https://img.shields.io/badge/pytest-1158%20passed%20%7C%204%20skipped-1F8A70)](docs/PLAN-v1.0.md)
[![Chromium E2E](https://img.shields.io/badge/Chromium%20E2E-22%2F22%20(v0.6.0)-173C8F)](docs/TEST-REPORT-v0.6.0.md)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![License](https://img.shields.io/badge/License-MIT-D9A441)](LICENSE)

</div>


> 当前应用包版本为 `0.9.6`（2026-11-14 发布，0.9.1→0.9.6 攒批归零）· [发布说明](https://github.com/KratosLee-6/Html-ninefox/releases/tag/v0.9.6) · 完整功能与架构见下。
> **AI / Agent 接入**：[Agent 调用指南](docs/AGENT-GUIDE.md)——CLI / HTTP API / Skill 三通路实测命令与回显。

---

![Html九尾狐 工作台主界面（v0.8.0 实拍）](assets/screenshots/v0.8.0/workbench-paper-1440.png)
<p align="center"><b>Html九尾狐 工作台 · Pixel Garden 界面</b>（v0.8.0 实拍：素材库 · 无限画布工作区 · 检查器）</p>

## ▶ 视频

> 解说版随 v0.7.0 Release 发布，在 Release 页在线播放。

- **[解说版 · 79 秒（v0.7.0 Release 页）](https://github.com/KratosLee-6/Html-ninefox/releases/tag/v0.7.0)** — 人声解说 + 发布会式动画 + 真实操作录屏：贴入 example.com → 审核台 → 采纳 → 拆块生成 → 页面自己的正文出现在成品里。由 [huashu-art-motion](https://github.com/alchaincyf/huashu-art-motion) 引擎的 t2 发布会语法驱动，工程在 `film/v070-huashu/`（随仓库外的工作区维护）。

![v0.7.0 解说版视频海报](assets/promo/poster-demo-v070.png)

## 🧪 v0.9.7 → v0.9.12 · 主线开发批次（攒批发版，尚未随应用包发布）

> v0.9.7–v0.9.11 五批已在 `main` 上落地并通过全量回归；v0.9.12 方案库第一批已于 2026-12-22 合入 `main`（开发批，**未发版**），迭代记录与未决项见 [ITERATION-v0.9.12-WIP.md](docs/ITERATION-v0.9.12-WIP.md)。**应用包仍是 0.9.6**——攒批发版，下一版一并出包。
> 切分与决策记录见 [PLAN-v1.0.md](docs/PLAN-v1.0.md)。

**多页站点 → 模板生态 → 19 张模板全部重做 → 让机器替我看版面 → 所选即所得，产物里的话只来自你。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.9.11/before-after.png" alt="同一句需求的前后对比：上排旧版自带 Your Product 与九尾狐广告页，下排新版只说用户的话"><br><b>0.9.11 · 产物里的话只来自用户</b><br>六个渲染器不再内置虚构 SaaS 文案（以前一句「智能水杯官网」会带出 <code>Your Product</code>、假定价与九尾狐广告页，见上排）。现在所有文案只来自你的需求、导入分块与 brief 字段（<code>generators/_content.py</code>）：自动模式有内容才出页，长标题按版心断行降字号，导入素材只在完整上版时才算取用、绝不悄悄截断。</td>
<td width="50%"><img src="assets/screenshots/v0.9.11/picked-pages.png" alt="选中画廊模板 guizang-editorial-ink 后：山脊封面、深色待补充页、分栏假窗卖点页全部进入产物"><br><b>0.9.11 · 所选即所得（画廊不再只是橱窗）</b><br>六类产物共用页面引擎（<code>_pages.py</code>）+ <code>gallery_kit.py</code>：选中画廊模板或单页，版式、配色预设、深色页与背景装饰一起进产物（API 只传 <code>gallery_id</code> 同样带预设，显式换配色可混搭）；选了几页出几页，没给内容的页出「【待补充】」提示版，点一下即可直接改（同批修掉长页窄视口缩放与首屏初始化竞态）。</td>
</tr>
<tr>
<td width="50%"><img src="assets/screenshots/v0.9.10/gallery-pages.png" alt="画廊模板六页：发布会陈述页 / 工作台产品页 / 调研面板 / 接入文档 / 设计作品集 / 活动海报"><br><b>0.9.10 · 画廊设计系统</b><br>19 张模板不再一张张手写：<code>gallery_kit.py</code>（23 种版式 + 组件 + 图形）+ 19 份规格，一条命令生成。每张模板是一个独立场景（调研年报 / 阅读器发布会 / 面包店十年 / 设计事务所作品集……），70 页合计 8,827 个汉字的原创文案。</td>
<td width="50%"><img src="assets/screenshots/v0.9.10/gallery-preview.png" alt="工作台里的放大预览：模板页面 + 页面清单"><br><b>0.9.10 · 逐页视觉门禁</b><br>70 页逐页在浏览器里实测 7 项：溢出 / 裁字 / 互相遮挡 / 标题行出盒 / 假窗缩放 / 缩在角落 / 脚本报错——0 问题；把版面故意弄坏复验，7 项全部会报。深色页的主色自动提亮到 ≥ 4.5:1。左图是工作台里的放大预览：看中哪页，可以单独抽进工作区。</td>
</tr>
<tr>
<td width="50%"><img src="assets/screenshots/v0.9.10/market-wall.png" alt="市场面板：19 张模板按内容类型分六组"><br><b>0.9.8 · 模板生态</b><br>画廊 10 → 19 张（六类意图各 ≥ 3），11 家风格预设全部上画廊；市场面板按内容类型分组、按调性筛选（7 档）。每张缩略图都是模板本体实时渲染出来的，不是另外存的图。</td>
<td width="50%"><b>0.9.7 · 多页站点</b><br>一句「做一个产品官网」→ analyze 给出三页配方（首页 / 详情 / 关于）→ 落盘为多个单文件页 + 共享 token + 站内导航；交付包里是相对链接的 <code>site/</code> 目录，解压就能互跳。<br><br><b>单文件承诺不破</b>：站点是组装层，不是新引擎。端到端门禁：brief → site.json → 多页落盘 → 页间链接可达 → zip 回读。<br><br><b>0.9.9 · 翻新半批 + 导出联盟</b>：先按「六项设计清单」精修了 3 张代表模板（对比存证在 <code>docs/evidence/visual-refresh/</code>），后被 0.9.10 的整体重做取代；需要继续编辑的演示文稿，现在可以导成原生可编辑的版本。</td>
</tr>
</table>

### 📌 v0.9.12（第一批）· 方案库 Playbook：把一整套客户方案存下来，下次换客户接着用

![方案库弹窗：左边从产物存为方案，右边我的方案；调整后生成可换新客户需求、主色与字体](assets/screenshots/v0.9.12/playbook.png)

- **存的是整套**：内容类型 + 画廊版式 + 视觉预设 + 主色/字体/调性 + 所选页面 + 文案，落在
  `<输出目录>/.library/playbooks/<id>/playbook.json`（纯本地 JSON，不联网）。
- **一键复用**：原样再出一份新产物（0.9.12 起生成、带 `style_overrides` 的产物，同一输入下与原 `output.html` 逐字节一致；更早项目与含技能/工作流/附件的产物只还原方案记录的部分）；**调整后生成**可换
  新客户需求、换主色、换字体——给了新需求就按新需求重写文案，旧文案不会偷偷铺上来；版式继续沿用。
  想在新需求上保留原文案，勾选「沿用原文案」（对应 API `inherit_copy: true`）。
- **入口**：右上角「更多项目操作」→ **方案库**；任意产物检查器 →「📌 存为方案（下次一键复用）」。
  API：`GET/POST /api/playbooks`、`GET/PATCH/DELETE /api/playbooks/<id>`、
  `POST /api/playbooks/<id>/apply`（`/api/generate`、`/api/jobs` 也接受 `playbook_id`）。
  完整字段、语义与示例见 [docs/PLAYBOOKS.md](docs/PLAYBOOKS.md)。
- **门禁**：`tests/test_playbooks.py`（存储 / 校验 / 采集 / 复用解算 / HTTP / 后台任务 / 评审回归 31 条）+
  `tests/test_playbook_ui.py`（真浏览器走完 存为方案 → 一键复用 → 调整后换客户 → 从检查器再存 → 删除）。
- 仍待下一批：读屏器审计、间距 burn-down、rc 全量验收与正式发版。

- **如实写在这里的缺口**：不开 AI、只给一句话需求时，产出页数等于你给的内容页数（不再编造填充，
  补齐内容或配合 AI / 导入 Word·PPT·PDF 即可展开）；Word / PDF 里的复杂表格仍先压成文本行再还原；
  方案库首版已在 v0.9.12 落地；读屏器审计、间距 burn-down 与 rc 验收留待下一批。

## 🆕 v0.9.1 → v0.9.6 · 主线能力（随 v0.9.6 正式发布）

> 0.9.1→0.9.5 五个开发批次随 **v0.9.6（2026-11-14）** 一起出包；全量 **934 passed /
> 4 skipped**，巡检 12/12（`scripts/verify_mainline.py`）。切分与决策记录见 [PLAN-v0.9.md](docs/PLAN-v0.9.md)。

**调性可控 → AI 只建议人拍板 → AI 记住你的口吻 → 多步玩法可点可查 → 品牌色不放飞。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.9.3/evidence-polish-voice.png" alt="调性选择器 + 文案润色逐槽采纳"><br><b>0.9.1+0.9.2 · 调性选择器 + 文案润色</b><br>创建面板选调性（自动/六词表），推荐卡带 🎬 动效人格徽章；「✨ 文案润色（AI 建议·逐槽采纳）」逐槽给 原文→建议，勾选、可改文本，改完以人的为准。</td>
<td width="50%"><img src="assets/screenshots/v0.9.3/evidence-voice-learn.png" alt="项目记忆 · 语气档案"><br><b>0.9.3 · 语气档案</b><br>项目记忆里贴几段你亲手写的话：每条特征 <b>≥2 处相似表达才入档</b>；润色时禁词叠加、保留你的说法——AI 学的是你的口吻，不是网文腔。</td>
</tr>
<tr>
<td width="50%"><img src="assets/screenshots/v0.9.4/evidence-tone-workflow-selectors.png" alt="工作流剧本选择器 + 调性选择器同框"><br><b>0.9.4 · 工作流剧本</b><br>创建面板选剧本：「一篇文章，三种出口」等六条多步玩法（页面→海报→文档版），选中即出描述；生成后 recipe-run 时间线可查留痕。</td>
<td width="50%"><b>0.9.5 · OKLCH 品牌色收域（实测）</b><br>品牌色不再直接用原色——收进当前风格的明度/彩度域，色相保留、对比度保障：<br><br><code>荧光绿 #00FF00 → vercel-dark 域 #008800</code><br>明度 0.87→0.51 · 对比 4.6:1 达标 · 绿相保留<br><br>交付包按实际用字<b>子集化内嵌</b>开源字体（<code>[font]</code> extra），无字体照旧导出、报告照实说。</td>
</tr>
</table>

- **0.9.1 后半 · 调性全链**：创建面板调性选择器（自动/6 词表）→ analyze/generate
  全链贯通，产物动效参数随之（vibrant→灵动 0.6s/14s · editorial→从容 0.9s/32s，
  端到端门禁锁死）；配方时间线每段 🤖 模型 / 📐 规则徽章——「哪段用了 AI」不靠猜。
- **0.9.2 · AI 生成深化**：compose 推荐 LLM 化（11 家预设挑一个 + 中文理由）+
  槽位文案润色——**数字串双向一致门禁**（不许丢数也不许编数），禁词/超长丢弃，
  宁缺勿错；无 AI 照实说 available=false，规则引擎不代写文案。
- **0.9.3 · 语气档案**：独立存储六类特征（常用词/禁词/句长节奏/开头/结尾/称呼），
  **每条 ≥2 处证据**才入档；copy_expert 消费——润色与去 AI 味共用档案。
- **0.9.4 · 拼装层第一批**：preset/模板全带家族标签（同一篇内容三种出口「一家人」）
  + 六条工作流剧本（一文三出口/旧文档翻新/演讲回收/品牌套件/口语迭代/一键交付，
  致敬 dsh-guizang-design 六工作流）——每步引用能力而非实现，剧本可点、可查、留痕。
- **0.9.5 · OKLCH + 字体子集**：品牌色两入口（反馈覆盖/LLM 微调）收进锚点域
  （primary ≥4.5:1 · accent ≥3:1，理由随决策可见，11 家预设零数据变更）；
  交付包**副本**子集化内嵌 woff，工作区原件永不动；联盟接入 dsh-guizang-design
  （AGPL 红线交底，只学思路不搬码）。

## v0.9.0 · 桌面壳 + 风格轴

**从「网页工具」到「桌面创作应用」：Tauri 桌面壳与 PyInstaller 并存；生成时选调性，产物气质可控。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.9.0/evidence-shell-workbench.png" alt="桌面壳内的工作台"><br><b>桌面壳 · 双击即用</b><br>Tauri 壳加载本地 sidecar 服务后导航工作台：无浏览器、系统托盘、关窗即回收；与便携包/安装包并存。</td>
<td width="50%"><img src="assets/screenshots/v0.9.0/evidence-style-recommend.png" alt="推荐组合卡 · 原型徽章与中文理由"><br><b>推荐组合卡 · 理由可见</b><br>一句话需求 → AI 分析 → 推荐组合：意图芯片、预设标签、🎬 动效人格徽章（锐利 Energetic）与 💡 中文理由（规则引擎照给），再决定用不用。</td>
</tr>
</table>

- **Tauri 桌面壳**：双击即用、无浏览器、系统托盘、关窗即回收。sidecar 链路
  照 verify_portable 纪律（空闲端口 → HtmlNineFox.exe → /api/health 轮询 →
  导航）；CI 三平台编译 + 发布流水线产 NSIS 壳安装包。
- **风格轴第一批**：动效人格四原型（灵动/从容/干练/锐利）驱动 ink/stagger/
  ambient 三轴参数，6 意图 × 4 原型覆盖矩阵做发版门禁；推荐组合卡渲染
  🎬 原型徽章 + 💡 中文理由（规则引擎照给）。
- 打包接线（onedir → NSIS）与 verify_shell 验收件；AI×风格深化总纲
  （六环节：推动/拆解/生成/组合/拼装/演示）见 [EVAL-AI-STYLE-DEEPEN-20261103.md](docs/EVAL-AI-STYLE-DEEPEN-20261103.md)。
- 全量 **885 passed / 4 skipped**（2026-11-03 实测）。
- 详见 [v0.9.0 发布说明](docs/RELEASE-NOTES-v0.9.0.md)。

## v0.8.8 · 点选即改

**预览里单击任意文字直接改，Enter 保存出 rev——所见即所得，全部六类意图可用。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.8/evidence-liveedit-hover.png" alt="点选即改 · 悬停提示"><br><b>悬停 · 哪里能改先告诉你</b><br>预览里可编辑文字悬停即出提示：单击文字直接改，Enter 保存、Esc 取消，改的是真产物文本。</td>
<td width="50%"><img src="assets/screenshots/v0.8.8/evidence-liveedit-saved.png" alt="点选即改 · 保存出新修订"><br><b>保存 · 每次都是新修订</b><br>标题改完 Enter，右下角「已保存为 rev1，继续点选可接着改」——与口语反馈共用同一套版本机制，可对比可回滚。</td>
</tr>
</table>

- **点选即改**（所见即所得 A1）：不再只是 deck 的幻灯片编辑——landing /
  dashboard / poster / doc 的产物文字都能在预览里点开就改。
- 每次保存都是新修订：可对比、可回滚，与口语反馈共用同一套版本机制；
  乐观锁 + 失配防护保证「绝不改错节点」。
- 一致性门禁（真实渲染里前端枚举与服务器映射逐位对应）首跑就抓到
  title 与 `&nbsp;` 两类错位——修完才发版。
- 全量 **878 passed / 4 skipped**（2026-11-02 实测）。
- 详见 [v0.8.8 发布说明](docs/RELEASE-NOTES-v0.8.8.md)。

## v0.8.7 · 动效质量层

**接入 LottieFiles 动效导演原则——AI 生成的网页，动效也过质检。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.7/evidence-motion-reveal-mid.png" alt="滚动显形 · 中间帧"><br><b>显形中间帧 · 卡片逐个落纸</b><br>「墨水落纸」动效层的滚动显形进行时：元素非 opacity-only 逐个入场，门禁禁掉一眼空白的瞬切。</td>
<td width="50%"><img src="assets/screenshots/v0.8.7/evidence-motion-reveal-settled.png" alt="滚动显形 · 落定"><br><b>落定 · 动效有终态</b><br>显形完成后页面进入稳定布局；时长 token 对齐元素类型表、stagger 有预算、循环缓动守律——只禁变差。</td>
</tr>
</table>

- **联盟第 8 位成员**：motion-design-skill（MIT）——首个 guidance-source
  知识型成员（无 CLI 无模块，探测技能目录落位）；未安装本地兜底照旧。
- **动效质量门禁 5 条**：时长 token 对齐元素类型表、linear 缓动禁令
  （spinner 白名单）、显形非 opacity-only、stagger<500ms 预算、循环缓动律；
  **三连变异验证全 CAUGHT**（门禁连自己都拦）。
- 接入前审计零违规——门禁锁住现有不变量，只禁变差。
- 全量 **868 passed / 4 skipped**（2026-11-01 实测）。
- 详见 [评估档](docs/EVAL-motion-design-skill-20261101.md) ·
  [v0.8.7 发布说明](docs/RELEASE-NOTES-v0.8.7.md)。

## v0.8.6 · 手机预览 + 一键交付包

**做完马上掏手机看，交付出厂一键完成——输出端最后一公里界面化。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.6/evidence-phone-qr.png" alt="发到手机 · 局域网二维码"><br><b>发到手机 · 扫码即看</b><br>顶栏 📱 弹出真实监听端口的局域网二维码，手机同网扫码即看产物；无鉴权警示随弹窗（仅限可信局域网），数据不出本机。</td>
<td width="50%"><img src="assets/screenshots/v0.8.6/evidence-bundle-result.png" alt="一键交付包 · zip 与清单"><br><b>一键交付包 · 按意图自动组包</b><br>导出中心 📦 一键：文档意图=PDF+DOCX+网页本体并 zip（204KB）+ 包内清单——逐格式真链导出，不是改后缀。</td>
</tr>
</table>

- **手机预览**（`[qr]` extra 可选）：顶栏 📱 一键枚举局域网地址、按真实监听
  端口出二维码，手机扫码即看产物；无 segno 时降级为地址文本，不静默装包。
  无鉴权警示随响应随弹窗（仅限可信局域网）。
- **一键交付包**：导出中心 📦 按意图自动组包——deck=HTML+PDF+PPTX ·
  doc/archdoc=HTML+PDF+DOCX · 其余=HTML+PDF——逐格式真链导出后打 zip + 清单。
- 门禁 5 条（真实端口回显、二维码 SVG 在场、双意图组包真链、zip 结构、错误
  命名）；全量 **861 passed / 4 skipped**（2026-11-01 实测）。
- 详见 [v0.8.6 发布说明](docs/RELEASE-NOTES-v0.8.6.md) · [v0.9 计划](docs/PLAN-v0.9.md)。

## v0.8.5 · Agent 一等公民

**工作台能力开放为 MCP 服务：Claude/Cursor 等任何 MCP agent 装上即可驱动全流程。**

- **MCP 服务**（`[mcp]` extra）：stdio 服务暴露 8 个工具——`intake_decompose`
  （文档 → 带出处提案）、`intake_adopt`（采纳生成，可挂真实图片）、`generate`、
  `analyze`、`feedback`、`list_projects`、`export`、`capabilities`。内部复用
  HTTP API，不另起服务。
- **模块正名**：`intake_proposal` / `intake_adopt`（原 docx 前缀模块服务全部
  四种格式，名字归位；旧路径留兼容 shim）。
- **反模式门禁**（impeccable B 档思路，自研实现）：禁过冲缓动、禁卡片套卡片、
  禁纯黑——「AI 味设计」在门禁层拦下。
- 门禁含 **stdio 真 MCP 握手冒烟**；全量 **853 passed / 4 skipped**。
- 详见 [Agent 调用指南](docs/AGENT-GUIDE.md) · [v0.9 计划](docs/PLAN-v0.9.md)。

## v0.8.4 · 贴入 PDF + 图片资产 + 设计质量层

**PDF 走同一条管线进来了；图片位能挂真实图片；联盟接入 88.7k★ 的设计质量层 impeccable。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.4/pdf-desk-proposal-1440.png" alt="审核台 · PDF 提案"><br><b>审核台 · 吃进 .pdf</b><br>只信文本层：页题成标题（字号推断，规则随附）、正文成段落；无文本层的页如实报「可能为扫描件」；每块带页号＋字符区间可回指。</td>
<td width="50%"><img src="assets/screenshots/v0.8.4/slot-attach-1440.png" alt="图片位挂真实图片"><br><b>图片位 · 挂真实图片</b><br>附 PNG/JPEG 即回填尺寸与主色摘要，采纳时入库为素材参与生成；接口返回规整数据供 agent 消费。</td>
</tr>
</table>

- **反向拆解矩阵**：DOCX → PPTX → **PDF**（`[pdf]` extra）——只信文本层、表格不坐标还原（宁「结构对、样式朴素」）。
- **图片资产**：`[image]` extra 主色提取，两级降级如实标注；OCR 维持 provider 决策默认关。
- **设计质量层**：联盟接入 impeccable（Apache-2.0）——装了可对产物跑 62 条确定性检测规则，未装本地兜底。
- **门禁**：新增 PDF 10+13、图片 5+2、挂图真链 2；变异第七套 4/4；preflight 七套全绿；全量 **847 passed / 4 skipped**。
- 详见 [v0.8.4 计划](docs/PLAN-v0.8.4.md) · [发布说明](docs/RELEASE-NOTES-v0.8.4.md)。

## v0.8.3 · 贴入 PPT + 键盘可达

**一份 .pptx 走 Word 同一条管线：拆成带出处的块，先看提案再生成；整个工作台键盘可用。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.3/pptx-desk-proposal-1440.png" alt="审核台 · PPT 提案"><br><b>审核台 · 吃进 .pptx</b><br>同一张界面按扩展名分流：页题成章节、要点成列表、讲稿进正文；「布局几何不还原」常驻边界清单，图表只计数，合并单元格如实上报。</td>
<td width="50%"><img src="assets/screenshots/v0.8.3/pptx-artifact-1440.png" alt="采纳后的 deck 产物"><br><b>采纳并生成 · deck 落地</b><br>每块 evidence 带页号＋形状号可回指；人改完意图/风格/文案再生成，零新渲染路径。</td>
</tr>
</table>

- **统一契约再进一格式**：`pptx_import` 产出同一份 `intake_outline`——解析、提案、审核台、采纳全程与 Word 共用；来源是演示时默认按 deck 处理（理由随提案可见，更强的信号可覆盖）。
- **键盘可达性专项**：委托层新增 keydown 路径（`role=button` 元素 Enter/Space 与点击同表派发）；Tab 走查门禁逐个断言两页全部可见控件可键盘操作、焦点环不被拆。走查抓回两个存量真 bug：classic 五个控件自 v0.7.8 起全灭（data-action 没人消费）、项目历史一直空白（`esc` 未定义被静默吞）——已修。
- **门禁**：PPTX 解析 15 ＋ API 13（六意图真链）＋ 真浏览器 1；键盘走查 5 条；变异新增 `mutate_pptx_gates` 4/4、委托套件扩至 6/6 全 CAUGHT（preflight 六套）；全量 **808 passed / 4 skipped**。
- 详见 [v0.8.3 计划](docs/PLAN-v0.8.3.md) · [反向拆解设计](docs/DESIGN-REVERSE-INTAKE.md)。

## v0.8.2 · 界面收敛：面替代线，动效同一时钟

**不换主题、不改品牌色：把 Pixel Garden 的执行层补齐 —— 用「面」分层而不是描边围框，按钮/动效/空态按一套尺度收口。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.2/workbench-pixel-paper-1440.png" alt="工作台 · 收敛后"><br><b>工作台 · 面层结构</b><br>边界改成墨色的 10/17/30% 透明度，结构交给底色与两级柔和投影；模板缩略图 86→128px，黑标签换成 mono 小标。</td>
<td width="50%"><img src="assets/screenshots/v0.8.2/word-desk-proposal-1440.png" alt="审核台 · 收敛后"><br><b>审核台 · 两层结构</b><br>区段用发丝线分隔；图片位从十二个小方框改成行分隔；主操作贴底常驻。</td>
</tr>
</table>

- **设计契约可执行**：`docs/design-contract.json` 与 `tests/test_design_contract.py` 双向比对，字号/圆角/颜色/间距/衬线任何一边改动都会红。
- **按钮系统**：32 默认 / 36 顶栏 / 40 移动；hover、active、disabled、busy、focus-visible 全部显式；一屏只一个实心主操作。
- **动效一条时钟**：instant 90 / feedback 140 / enter 180 / panel 200 / exit 140，全部来自 token；减少动效开关实测归零。
- **可访问性**：焦点环改钴蓝（陶土橙对纸白仅 2.87:1，低于 3:1）；纯图标按钮必须有可访问名与 32×32 点击区。
- **门禁**：设计契约 12 条 ＋ 按钮 4 条 ＋ 动效 8 条 ＋ 层级 6 条 ＋ 素材脱敏 3 条。

## v0.8.1 · 贴入 Word：解析 → 提案 → 采纳（v0.8.1 能力）

**一份 .docx 进工作台，先看到「它被怎么理解」的提案，人改完再生成。解析全程离线，不联网也能用。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.1/docx-desk-proposal-1440.png" alt="Word 导入审核台 · 提案"><br><b>审核台 · 提案全可见</b><br>意图、风格、标题、摘要、每个图片位都可改；每条建议带理由，解析边界（表格压平、图片留资产）同屏列出。</td>
<td width="50%"><img src="assets/screenshots/v0.8.1/docx-desk-adopted-1440.png" alt="采纳并生成"><br><b>采纳并生成</b><br>一次点击落成真实项目：目录、版本、导出全走既有链路，不另造渲染路径。</td>
</tr>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.1/docx-artifact-1440.png" alt="doc 产物"><br><b>doc 产物 · 文档自己的正文</b><br>一份 26 节的示例方案（虚构主体 · 星野智造／栖木云），落成 26 节、1.2 万字符；目录行与占位符都不会混进来。</td>
<td width="50%"><img src="assets/screenshots/v0.8.1/docx-artifact-deck-1440.png" alt="同一份文档换成 deck"><br><b>同一份文档 · 换成 deck</b><br>审核台里改意图即可换形态，不用重新上传。</td>
</tr>
</table>

- **提案先于生成**：意图 / 风格 / 图片计划 / 标题 / 摘要一次摆出来；未配模型时判据来自规则引擎并如实标 `rules`，人审完才落盘。
- **统一契约**：`intake_outline` 让解析、提案、采纳共用一份带 locator 的块——没有出处的内容进不来，边界（`limitations`）随提案一起交付。
- **不做第二条渲染路径**：采纳后转成既有分块通道的 `sections` 块，六个生成器零改动；预览与成品因此不会再漂移（v0.7.4 的旧账）。
- **边界如实上市**：表格压成文本行、图片保留为资产、Word 样式表未解析（自定义样式名退化为段落），三条都写在界面清单与接口字段里。
- **门禁**：DOCX 链 **56 条**（解析 11 · 提案 14 · 采纳 13 · 接口 14 · schema 3 · 真浏览器 1），变异 **6/6 CAUGHT**，全量 **741 passed / 4 skipped**。
- 详见 [v0.8.1 发布说明](docs/RELEASE-NOTES-v0.8.1.md) · [v0.8.1 开工记录](docs/ITERATION-v0.8.1-KICKOFF-20261018.md)。

## v0.8.0 · Word 语义导出 + 改写吸收（v0.8 主线能力）

**导出矩阵补上 Word 这一格：文档类产物切成真正的 .docx 结构；改写过的块可以一键重写。**

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.0/export-centre-docx.png" alt="导出中心 · Word 文档"><br><b>导出中心 · 选 Word 文档</b><br>doc / archdoc 走全文语义映射，deck 走讲义大纲；landing / poster / dashboard 如实引导 PDF / PNG，不假装能出 Word。</td>
<td width="50%"><img src="assets/screenshots/v0.8.0/output-doc-preview.png" alt="真实产物预览"><br><b>生成结果 · 真实产物预览</b><br>一条需求走完「分析 → 推荐 → 生成 → 预览」，产物在本地落盘、可导出可回滚。</td>
</tr>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.0/intake-blocks-preview.png" alt="拆块预览面板"><br><b>审核台 · 拆块预览</b><br>每块带 provenance 徽标（原文 / 改写 / 仅结构），改写块可一键「重新改写」。</td>
<td width="50%"><img src="assets/screenshots/v0.8.0/intake-blocks-retried.png" alt="重新改写后的块"><br><b>重新改写 · 绕过缓存重算</b><br>响应带 <code>retried</code> 标记，忠实度门禁照常拦截照抄。</td>
</tr>
</table>

- **语义映射（宁小勿假）**：h1–h6 → Heading 1–6、段落、ul/ol、表格、data: URI 内嵌图片（含 alt 题注）、引用、分隔线、`pre/code` 等宽段落。
- **降级清单如实上市**：外链图片不抓取（离线承诺）、CSS 配色 / 字体 / 布局不映射、非语义容器文本计数上报、界面 chrome 单独计数——每项都有门禁盯住「声称丢弃的真不在文档里」。
- **意图分工**：视觉型产物选 Word 得 400 并给出正确路径（`docx_intent_unsuited`），而不是给一份错形的 Word。
- **门禁**：v0.8.0 发布时 685 passed / 4 skipped；docx 变异 **3/3** ＋ paraphrased **5/5** 全 CAUGHT；真实链路 **18/18**。
- 详见 [v0.8.0 发布说明](docs/RELEASE-NOTES-v0.8.0.md) · [v0.8 迭代规划](docs/PLAN-v0.8.md)。

> **下一步 · v0.8.4**：PDF 反向拆解（`[pdf]` extra，扫描件如实报错）与图片资产增强；Tauri 壳动工（决策已定：与 PyInstaller 并存）。计划见 [v0.8.3 计划](docs/PLAN-v0.8.3.md)。

### 🔎 网页反向拆解（v0.7 能力，仍在主线）

把真实网页的分区变成结构可编辑的项目：`POST /api/intake/page-blocks` 只读不写回，携带正文必须由用户决定；`open` 才随行原文，`reference` / `inspiration-only` 只带结构与顺序。真实链路脚本：[scripts/verify_page_blocks_chain.py](scripts/verify_page_blocks_chain.py)。

## 🏗 整体架构

架构图由 [Archify](https://github.com/tt-a1i/archify) 生成（交互式 HTML 随仓库提供：[docs/architecture-v070.html](docs/architecture-v070.html)，下载后本地打开可探索节点、路径与图例）：

![Html九尾狐整体架构（Archify 生成）](assets/architecture-v070.png)

**重要后端模块**

| 模块 | 职责 |
|---|---|
| `intake.py` | 设计吸收：SSRF 防护抓取（连接级 IP 绑定）、来源注册、候选审核、风格预设、页面分块（`page_blocks_from_candidate`） |
| `pipeline.py` | 生成流水线：Brief → 路由 → 风格 → 素材 → 组合 → 生成 → 验证，`.foxstate.json` 状态落盘，反馈迭代确定性重渲染 |
| `rules.py` + `generators/` | 离线规则引擎与六个渲染器（landing/dashboard/deck/poster/archdoc/doc），分块通道全量消费 |
| `server/app.py` | 零依赖本地服务：工作台 API（intake / 生成 / 反馈 / 版本 / 导出 / 幻灯片编辑） |
| `exporting.py` + `pptx_export.py` | PDF / 逐页 PNG / 长图 + 兼容性报告；python-pptx 受控映射出可编辑 PPTX |
| `docx_export.py` + `docx_import.py` | Word 语义导出与读取；`intake_outline.py` 是跨格式统一契约（每块带 evidence，顶层带 limitations） |
| `docx_proposal.py` | v0.8.1 提案层：意图 / 风格 / 图片计划 / 文案，全部带理由，离线规则可独立跑 |
| `revisions.py` + `project_memory.py` | 版本历史快照与恢复；明确采用后才学习的本地偏好记忆 |

架构全文见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 🧩 功能板块

### 🖼 无限画布工作台

文字、文件、图片、HTML 模板放上画布，自由组合、推进生成；三栏层级 + 夜蓝双主题，桌面 / 平板 / 手机各有一套可读布局。

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.0/workbench-paper-1440.png" alt="Pixel Paper 桌面工作台"><br><b>Pixel Paper 桌面工作台（Web 端）</b><br>素材库 · 无限画布工作区 · 检查器。</td>
<td width="50%"><img src="assets/screenshots/v0.8.0/workbench-night-1440.png" alt="夜蓝主题桌面工作台"><br><b>夜蓝主题（Web 端）</b><br>同一层级的完整暗色主题，对比度达 WCAG AA。</td>
</tr>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.0/workbench-overview.png" alt="多工作区管理"><br><b>多工作区管理</b><br>导航卡并存，检查器直接改名与配色。</td>
<td width="50%"><img src="assets/screenshots/v0.8.0/sidebar-templates.png" alt="REAL HTML 模板库"><br><b>REAL HTML 模板库</b><br>采纳的网页与模板卡，直接可复用。</td>
</tr>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.0/workbench-tablet-768.png" alt="平板 768 布局"><br><b>平板 768 布局</b><br>侧栏折叠为顶栏抽屉，画布语义缩放；步骤条收成圆点不再溢出。</td>
<td width="50%"><img src="assets/screenshots/v0.8.0/workbench-mobile-390.png" alt="移动任务视图"><br><b>移动 390 任务视图</b><br>版本徽标在窄屏依旧可见，工作区动作与节点卡片替代缩小画布。</td>
</tr>
</table>

### 🕸 设计吸收

12 个内置源 + URL、ZIP 抓取（SSRF 防护：拒私网、防重绑定、限速），候选先落审核台人工确认；许可三档是代码里强制的，不是标签。

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.6.3/intake-review-pending.png" alt="素材审核台"><br><b>素材审核台 · 待审核</b><br>许可徽标、令牌色板、骨架大纲与吸收指标。</td>
<td width="50%"><img src="assets/screenshots/v0.6.3/intake-approved-absorption.png" alt="已采纳与六层入库"><br><b>已采纳 · 六层入库</b><br>风格预设 / 组件 / 动效 / 内容，吸收指标同步更新。</td>
</tr>
</table>

### 📄 Word 导入

贴入 `.docx` 就能开工：本地解析出带出处的块，规则引擎（可接模型）给出意图 / 风格 / 图片计划 / 文案的提案，人在审核台改完再生成。桌面与窄屏都能操作。

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.8.1/docx-desk-proposal-1440.png" alt="Word 审核台 · 桌面"><br><b>桌面 · 提案与边界同屏</b><br>改意图 / 换风格 / 编辑文案 / 增删图片位，主按钮贴底常驻。</td>
<td width="50%"><img src="assets/screenshots/v0.8.1/docx-desk-proposal-390.png" alt="Word 审核台 · 390px"><br><b>390px · 单列堆叠</b><br>实测 0 个元素越界，主按钮仍可点到。</td>
</tr>
</table>

### 📊 可编辑 PPTX

deck 产物导出标准 .pptx，PowerPoint / WPS 里文本框真正可编辑；工作台内逐页改写，写回带版本冲突保护。

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.6.3/slide-editor-dialog.png" alt="工作台内幻灯片编辑"><br><b>工作台内幻灯片编辑</b><br>逐页列出可编辑文本节点，保存即新版本。</td>
<td width="50%"><img src="assets/screenshots/v0.7.0/pptx-export-report.png" alt="PPTX 导出与报告"><br><b>导出中心 · PPTX 真实导出</b><br>兼容性 100 分 · 7 页 · 24 个可编辑元素 · 0 降级；报告与 pptx 双下载项（本图来自真实导出）。</td>
</tr>
</table>

### 📤 导出中心

PDF / 逐页 PNG / 完整长图 + **Word（.docx）** 四种真实导出 + 兼容性评分报告；deck 产物额外放开可编辑 PPTX。视觉型产物会被如实引导到高保真 PDF / PNG，而不是给一份错形的 Word。

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.7.0/png-export-result.png" alt="PNG 长图导出完成"><br><b>PNG 长图导出完成</b><br>兼容性 100 分；full-page.png 与 export-report.json 双下载项（真实导出实拍）。</td>
<td width="50%"><img src="assets/screenshots/v0.6.3/export-ready.png" alt="导出分析就绪"><br><b>导出分析就绪</b><br>兼容性评分、分页模型、动态特性与本地引擎状态。</td>
</tr>
</table>

### 🧠 项目记忆 + 版本历史

明确点击「采用此版本并学习」才进入长期记忆，测试稿不污染偏好；反馈、重跑、恢复全留快照，恢复生成新版本、不覆盖历史。

<table>
<tr>
<td width="50%"><img src="assets/screenshots/v0.6.3/project-memory.png" alt="项目记忆"><br><b>项目记忆</b><br>品牌、受众、语气、禁忌、模板本地保存复用。</td>
<td width="50%"><img src="assets/screenshots/v0.6.3/revision-restore.png" alt="版本历史与恢复"><br><b>版本历史与恢复</b><br>命名、行级差异，恢复不覆盖历史。</td>
</tr>
</table>

各板块的完整图文对照（含命令面板、输入入口、经典模式等 23 张实拍）见 [docs/HOMEPAGE-ARCHIVE.md](docs/HOMEPAGE-ARCHIVE.md)。

## 🧰 能力清单

| 能力 | 说明 |
|---|---|
| ✅ 六类内容一句话生成 | 落地页 / 数据看板 / 发布会 PPT / 海报 / 架构文档 / 文档；离线规则引擎兜底，不需要 API Key |
| ✅ 真实 LLM 接入 | MiniMax-M3 / Claude / GPT-4o 与 OpenAI 兼容接口，环境变量自动配置 |
| ✅ 设计吸收 + 网页反向拆解 | 12 个内置源安全抓取；采纳的网页拆成分区直接进生成，许可三档逐字段判定；配置 LLM 后参考类正文改写吸收（paraphrased），忠实度门禁防照抄 |
| ✅ 口语化反馈迭代 | 「颜色深一点、标题大一点」改的是设计令牌；`rev1 / rev2 / …` 历史可恢复 |
| ✅ 可编辑 PPTX + 多格式导出 | 标准 .pptx 真可编辑；PDF / 逐页 PNG / 长图 / **Word（.docx）** + 兼容性评分报告 |
| ✅ 项目记忆 | 明确采用才学习：品牌、受众、语气、模板本地复用，可查看、关闭、清空 |
| ✅ 命令面板与多端布局 | Ctrl+K 直达；桌面 / 平板 / 移动各有一套可读排版 |
| ✅ 隐私边界 | API Key、附件正文、反馈原文不写入记忆与诊断包；导出在本机完成不上传 |
| ✅ 全平台交付 | Windows 安装版/便携版、macOS Apple Silicon 与 Intel 双架构、Linux .deb / .tar.gz / .run、pip wheel、Docker——每份产物 CI 真实启动验证 + 发布前逐字节回读 |

## 🚀 快速开始

```bash
pip install htmlninefox          # 或下载 Release 包 / docker compose up --build
htmlninefox app                  # 打开 http://127.0.0.1:8620
htmlninefox expert "做一个 SaaS 落地页"   # CLI 直接生成
```

Windows（安装版 .exe / 便携版 .zip）、macOS（Apple Silicon / Intel 双架构 .zip）、Linux（.deb / .tar.gz / .run）、pip wheel 与 Docker 全部在 [**最新 Release**](https://github.com/KratosLee-6/Html-ninefox/releases/latest)（全部附 SHA-256，发布前经真实启动验证与逐字节回读）。离线可用，API Key 可选。

## 📜 版本迭代

| 版本 | 日期 | 一句话 |
|---|---|---|
| **v0.9.6** | 2026-11-14 | **攒批首发 + 巡检**：0.9.1→0.9.6 六批归并出包；主线可用性巡检 12/12 抓出三真 bug 全修（feedback 项目解析/剧本留痕透出/OKLCH 收域顺序）；发布物与主线归一 |
| **v0.9.5**（开发批） | 2026-11-12 | **OKLCH 品牌色收域 + 交付包字体子集**：品牌色收进风格明度/彩度域（色相保留、对比度保障、理由可见）；交付包副本按用字子集内嵌字体；联盟接入 dsh-guizang-design |
| **v0.9.4**（开发批） | 2026-11-10 | **拼装层第一批**：preset/模板家族标签（三出口一家人）+ 六条工作流剧本可点可查 + recipe-run 留痕 |
| **v0.9.3**（开发批） | 2026-11-09 | **语气档案**：六类特征每条 ≥2 处证据才入档；润色消费档案保留你的口吻 |
| **v0.9.2**（开发批） | 2026-11-07 | **AI 生成深化**：compose 推荐 LLM 化 + 槽位文案润色逐槽采纳（数字串双向一致门禁） |
| **v0.9.1**（开发批） | 2026-11-03~07 | **风格轴两批**：动效人格四原型→三轴参数；调性选择器全链贯通 + 配方时间线 🤖/📐 徽章 |
| **v0.9.0** | 2026-11-07 | **桌面壳 + 风格轴**：Tauri 壳（托盘/关窗回收）与 PyInstaller 并存、NSIS 壳安装包；动效人格四原型驱动 ink/stagger/ambient 三轴，推荐卡 🎬 徽章 + 💡 中文理由 |
| **v0.8.8** | 2026-11-02 | **点选即改**：六类意图产物文字在预览里点开就改，Enter 出 rev 与口语反馈共用版本机制；一致性门禁首跑抓 title 与 `&nbsp;` 两类错位 |
| **v0.8.7** | 2026-11-01 | **动效质量层**：motion-design-skill 联盟（首个 guidance-source 知识型成员）+ 动效门禁 5 条，三连变异全 CAUGHT |
| **v0.8.6** | 2026-11-01 | **手机预览 + 一键交付包**：局域网二维码扫码即看；导出中心按意图自动组包 zip + 清单 |
| **v0.8.5** | 2026-10-31 | **Agent 一等公民**：MCP 服务（stdio，8 工具）内部复用 HTTP API；模块正名 intake_*；反模式门禁拦「AI 味设计」 |
| **v0.8.4** | 2026-10-29 | **贴入 PDF + 图片资产 + 设计质量层**：PDF 只信文本层（页号+字符区间可回指）；图片位挂真实图片；联盟接入 impeccable |
| **v0.8.3** | 2026-10-25 | **贴入 PPT + 键盘可达**：`.pptx` 走 Word 同一条管线（拆块带出处→提案→采纳）；工作台键盘全量可用 |
| **v0.8.2** | 2026-10-20 | **界面收敛**：面替代线、按钮系统、动效时钟、空态与图标尺度；设计契约可执行 |
| **v0.8.1** | 2026-10-19 | **Word 导入**：`.docx` 离线解析 → 提案（意图/风格/图片位/文案，带理由）→ 审核台可改 → 一键成页；走既有分块通道，六生成器零改动；DOCX 链 56 条门禁 ＋ 变异 6/6 |
| **v0.8.0** | 2026-10-17 | **DOCX 语义导出**：doc/archdoc 全文 / deck 讲义，降级清单如实；paraphrased「重新改写」；导出矩阵补上 Word 这一格 |
| **v0.7.8** | 2026-10-17 | **C6 收口**：106 处内联 onclick 全量迁 data-action 委托，类型签名表守住「字符串 vs 数字 id」；顺带修掉真点击门禁暴露的芯片点击失灵 |
| **v0.7.7** | 2026-10-12 | **改写吸收（paraphrased）**：配置 LLM 后，参考类网页正文以改写形态进入产物（预览即所得），忠实度门禁防假标签；离线行为不变 |
| **v0.7.6** | 2026-10-12 | **打包矩阵补齐**：新增 macOS Intel 便携包与 Linux .deb，两平台产物真实启动验证、.deb 进字节级回读；应用零变化 |
| **v0.7.5** | 2026-10-12 | **C7 收口**：工作台全局 `state` 七键集中声明 + `FoxState` 只读暴露，静态双向镜/IIFE 锁/执行级核查三门禁；ROADMAP 结构性待办清零 |
| **v0.7.4** | 2026-10-12 | **结构补丁**：C5 ExportError 状态随错误声明 + C1 Runner 接口声明锁拥有权 + 模板渲染一致性（jinja2 extras 不再截走 landing 生成） |
| **v0.7.3** | 2026-10-11 | **「墨水落纸」动效层**：六类产物光带呼吸/墨水标题/滚动显形/光标辉光，reduced-motion 与导出定格三通路 |
| **v0.7.2** | 2026-10-09 | **结构补丁**：IntakeService 提取（P1-7）+ 候选键唯一化（C8）；行为零变化 |
| **v0.7.1** | 2026-10-08 | **体验修复**：平板步骤条溢出、移动徽标隐藏、landing 卡片文案回显——三处都是「修 CSS 断言计算样式」的门禁先把守 |
| **v0.7.0** | 2026-10-07 | **网页反向拆解**：页面分区 → 项目分区，六类全消费；发布前实测修复三个「全绿但坏了」 |
| v0.6.4 | 2026-10-06 | 门禁收口：发布物字节级回读；配色与 blocks 两个真缺陷 |
| v0.6.0 | 2026-10-01 | 设计吸收流水线 + 可编辑 PPTX 两条主线 |
| v0.5.0 | 2026-09-25 | RC3 收口，全平台安装包 |

完整逐版记录：[CHANGELOG](CHANGELOG.md) · 各版发布说明见 [docs/](docs/)。

---

## 🙏 致敬与感谢

本项目的部分能力建立在以下开源工作之上——按许可要求与礼节，一并致谢（详细来源与许可审查见 [DESIGN-SOURCES](docs/DESIGN-SOURCES.md)）：

| 来源 | 许可 | 用在哪里 |
|---|---|---|
| [Univer](https://github.com/dream-num/univer)（dream-num） | Apache-2.0 | v0.6 起的工作台内幻灯片可视化编辑基于 Univer Slides 构建 |
| [python-pptx](https://github.com/scanny/python-pptx)（Steve Canny） | MIT | .pptx 导出的服务端受控映射，文本框在 PowerPoint / WPS 里真正可编辑 |
| [python-docx](https://github.com/python-openxml/python-docx)（python-openxml） | MIT | .docx 语义导出的写出（v0.8）+ 读取（v0.8.1 的 `[docx]` extra） |
| [huashu-art-motion](https://github.com/alchaincyf/huashu-art-motion)（花叔） | MIT | v0.7.0 解说视频的 t2 发布会动画引擎（`film/v070-huashu/`） |
| [Archify](https://github.com/tt-a1i/archify)（tt-a1i） | MIT | README 架构图由 Archify 生成（交互版随仓库发布） |
| [op7418/guizang-product-video-skill](https://github.com/op7418/guizang-product-video-skill) | AGPL-3.0（仅借鉴方法论；SFX 为其原创合成并附使用声明） | 宣传片工程方法论；`film/sfx` 音效来源 |
| [宝玉 baoyu-slide-deck](https://github.com/JimLiu/baoyu-skills)（JimLiu） | MIT | v0.3 PPT 生成模块「AI 画图每页 PPT」的方法参考 |
| [张咋啦 frontend-slides / beautiful-html-templates](https://github.com/zarazhangrui)（zarazhangrui） | MIT | 模板库「避开 AI 紫渐变、稳定出片」的设计哲学来源 |
| [edge-tts](https://github.com/rany2/edge-tts) | 自定义（非标准许可） | 解说视频的人声合成 |
| 归藏 · 花叔 Design · Archify 等社区工作 | — | 设计方法与审美启发（逐项来源见 [DESIGN-SOURCES](docs/DESIGN-SOURCES.md)） |

早期版本的完整致敬长文（含引用原文）保留在 [docs/HOMEPAGE-ARCHIVE.md](docs/HOMEPAGE-ARCHIVE.md#致敬与感谢)。

## 📚 引用与署名

- 代码许可是 **MIT**（见 [LICENSE](LICENSE)）；署名、引用格式与第三方组件边界写在 [NOTICE.md](NOTICE.md)。
- 文章 / 教程 / 论文引用请带版本号，机器可读格式见 [CITATION.cff](CITATION.cff)（GitHub 侧栏会显示「Cite this repository」）。
- 分发或集成时，保留 `LICENSE` 与 `NOTICE.md` 即可满足 MIT 的署名要求；名称、Logo 与 Pixel Garden 视觉不在 MIT 范围内。

```text
KratosLee. (2026). Html九尾狐：人机共驾的 HTML 内容交付工作台（v0.8.0）[计算机软件].
https://github.com/KratosLee-6/Html-ninefox
```

[MIT License](LICENSE) © 2026 **KratosLee · Html九尾狐项目组**
