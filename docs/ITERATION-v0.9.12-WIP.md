# v0.9.12 · 方案库 Playbook 第一批 — 迭代记录（2026-12-22）

> 状态：**第一批已实现、经 M4 架构评审并修复其全部 P0/P1 发现；全部验证通过后合入 `main`（开发批，未发版）。**
> 机主指示（12-22 凌晨）：先用 M4 做骨架检查与整体规划/排期，再由 deepseek-flash 执行。

## 1. 这一批做了什么

对应路线图 v0.9.12 的第一块，也是北极星动词「调」（调自己的产品介绍方案）：

- **方案 = 一整套**：`intent` + `gallery_id`（版式配方）+ `template`（视觉预设）+ `style{primary,font,tone}`
  + `blocks`（所选页面，含导入文档拆出的结构化区块）+ `content`（文案，含逐页文案与结构化页内容）
  + `prompt` + `site_enabled` + `selection_mode`。**不含**附件、技能与技术流剧本（见边界）。
- **本地持久化**：`<输出目录>/.library/playbooks/<id>/playbook.json`（纯 JSON，不联网）。
- **从产物存为方案**：读取 Project 的 `.foxstate.json`（不重新生成、不改原产物）；旧项目可从
  已落盘 token、`preset_matched_by` 里的 `+字体(serif)` 还原主色/字体，调性缺失留空。
  Word/PDF/PPTX 采纳生成的产物（`selection_mode` 为 `docx/pdf/pptx`）也能采集：归一为
  `custom/automatic`，原值记在 `source.selection_mode`。
- **复用**：`POST /api/playbooks/<id>/apply`（也支持在 `/api/generate`、`POST /api/jobs` 里传
  `playbook_id`）。默认复用原文案 + 版式 + 主色/字体/调性。
  - **给了新 `prompt` → 默认按新需求写文案**，不带旧文案；要保留旧文案需显式 `inherit_copy: true`。
  - 显式覆盖：`intent` / `primary` / `font` / `tone` / `template` / `gallery_id` / `blocks` / `site` /
    `selection_mode` / `content`（`pages` 按页合并；值 `null` 清除方案文案里的该字段）。
  - 请求级参数（`skill` / `workflow` / `inputs` / `quiet_llm` 与以后新增字段）黑名单式透传，不被方案吞掉。
  - 生成新 Project，记录 `composition.playbook_id`、`style_overrides`；记 `usage_count`。
- **工作台 UI**（`lifecycle-playbooks.js` + `index.html` 的 `#playbook-modal`）：
  - 入口：右上角「更多项目操作」→ **方案库**；任意产物/历史项目检查器 →「📌 存为方案」。
  - 弹窗：选来源产物 → 起名/说明 → 存入方案库；卡片上「一键复用」「调整后生成」「删除」。
  - 「调整后生成」带入方案需求、主色、字体、调性、沿用原文案开关；列表重绘后焦点回到原卡片按钮 /
    删除后落在关闭按钮；列表不再整体 aria-live。
- **文档**：`README.md` / `README.en.md` / `CONTEXT.md` / `docs/PLAN-v1.0.md`（DoD 增第 9 条）；
  `docs/PLAYBOOKS.md`（字段、语义、API、例子、边界）；`assets/screenshots/v0.9.12/playbook.png`。

## 2. 改动文件（相对 `main` 的 `a9df538`）

新增：
- `htmlninefox/playbooks.py`（PlaybookStore / 校验 / capture / resolve_apply）
- `htmlninefox/server/static/lifecycle-playbooks.js`
- `tests/test_playbooks.py`（31 条）
- `tests/test_playbook_ui.py`（1 条真实浏览器旅程，含焦点回归断言）
- `docs/PLAYBOOKS.md`、`docs/ITERATION-v0.9.12-WIP.md`、`assets/screenshots/v0.9.12/playbook.png`

修改：
- `htmlninefox/application.py`：`GenerationRequest.playbook_id`、`GenerationResult.playbook_id`，
  composition 带 `playbook_id`；`_memory_context()` 现在带调用方显式给的 `brand` / `tone`
  （否则记忆档案里的品牌会盖掉调用方/方案给的品牌）。
- `htmlninefox/pipeline.py`：持久化 `style_overrides`（`application.generate` 合并后的有效覆盖）；
  `_apply_caller_copy` 接受 list/dict 值（must_have、结构化页内容），`pages` 逐页合并也收 list/dict。
- `htmlninefox/server/app.py`：`_playbooks()`、`/api/playbooks*` 路由、`_playbook_body`（黑名单式透传）、
  `_generation_request` 从 staticmethod 改为实例方法、记录 usage、capabilities 加
  `playbooks` / `playbook_capture` / `playbook_apply`、STATIC_FILES 登记新脚本、
  `WorkbenchHTTPServer`（`request_queue_size=128`，serve 使用）。
- `htmlninefox/server/static/fox-core.js`：FoxActions 新动作 + FOX_ACTION_SIGNATURES + 产物与历史
  项目检查器的「存为方案」按钮（emoji `aria-hidden`）。
- `index.html`、`workbench-system.css`（新弹窗与样式；新间距全部走 token 网格）。
- `tests/test_action_registry.py`、`tests/test_frontend_state_schema.py`：收录新前端脚本与 FoxPlaybooks。
- `scripts/verify_mainline.py`：新增第 15 项「方案库：存整套 → 一键复用 → 换肤换文案」（URL 编码已修）。

## 3. M4 架构评审结论与处置（2026-12-22 白天）

M4（MiniMax-M4，只读评审）结论：方向对、骨架站得住；指出 2 个 P0、若干 P1/P2，全部已在本轮处理：

| 编号 | 发现 | 处置 |
|---|---|---|
| P0-1 | 巡检第 15 项 URL 里方案 id 带中文未编码 → `UnicodeEncodeError` | 已 `urllib.parse.quote`；实跑 15/15 PASS |
| P0-2 | Word/PDF/PPTX 产物 `selection_mode=docx/pdf/pptx` → capture 抛 `playbook_invalid` | 采集时归一为 `custom/automatic`，原值记 `source.selection_mode`；有测试 |
| P1-3 | 记忆档案的 brand 会盖掉显式 content.brand / 方案品牌 | `_memory_context()` 带 brand/tone；端到端测试确认产物用显式品牌、记忆标记 covered |
| P1-4 | `skill` / `workflow` / `inputs` 不进方案 | 明确口径：**不进方案**，但请求级参数一律透传；文档 + UI 提示写明「方案不含附件、技能与工作流剧本」 |
| P1-5 | 结构化 pages 被过滤；超限 blocks 静默丢弃 | `_apply_caller_copy` pages 收 list/dict；capture 超限时改为如实报错（不再静默降级） |
| P1-6 | list/dict 覆盖分支没有直接门禁 | 新增 3 条测试（单元 + 端到端产物断言） |
| P2-7 | 显式 `intent` 不能覆盖方案；白名单会吞未来字段 | `resolve_apply` 支持 intent 覆盖；`_playbook_body` 改黑名单式透传 |
| P2-8 | 字体还原靠复制一份字体栈全等 | 增加 `preset_matched_by` 的 `+字体(serif)` 第二来源 |
| P2-11 | 列表整块重绘丢焦点、`aria-live` 整表播报 | `lifecycle-playbooks.js` 用 `pendingFocus` + `syncBusy()`/`restoreFocus()`；移除列表 aria-live；UI 门禁断言焦点落点 |
| P3 | 文档口径、重复 padding 声明、DoD 缺方案库行 | 已修：WIP 状态、逐字节还原适用范围、PLAYBOOKS 边界、CONTEXT 措辞、DoD 第 9 条、CSS 去重 |

M4 提出的其它边界（未改，已在 `docs/PLAYBOOKS.md` 写明或记为已知边界）：
- 0.9.11 及更早项目的采集把当时生效的主色/字体当覆盖记录（可能本来就是预设自带）；
  调性缺失的旧项目不可能逐字节还原。
- 方案只支持存/复用/调整后生成/删除；改名、改文案、改页面组合走 `PATCH /api/playbooks/<id>`，无 UI 表单。
- 方案引用私人模板（`gallery_id: user-…`）不校验其存在；删除后复用会缺版式。
- `record_use` 读改写非原子（并发 apply 可能丢计数）；`list()` 每次读全部 JSON。

## 4. 验证（2026-12-22）

- **环境补齐**（venv 之前缺 `dev` / `font` extras 的包）：安装 `fonttools`、`brotli`、`pdfminer.six`、`mcp`、`segno`；
  重新 editable 安装到当前目录（旧 editable 指向搬目录前路径，导致 `python -I -m htmlninefox` 报
  `No module named htmlninefox`，这也是 `verify_mainline.py` 起不来的原因）。
- **全量回归（补依赖 + 修间距之后，改动前的状态）**：`2 failed, 1150 passed, 4 skipped in 846.21s`
  （日志 `.tmp/full-pytest-2.log`）。两条失败：`test_no_client_material.py::test_no_absolute_private_paths`
  （`docs/PLAYBOOKS.md` 写了 Windows 绝对路径样例 → 已改为相对描述）；`test_phone_preview_bundle.py`
  的 QR 断言（缺 `segno` → 已装）。**昨晚的 86 条 `RemoteDisconnected` 级联没有复现**；失败对照见下。
- **昨晚 99 failed 归因**（`.tmp/full-pytest.log`）：1 条本次改动（间距，已修）；13 条环境缺包；
  ~86 条 `RemoteDisconnected` 级联；2 条负载型 flake（200ms 动效采样、`llm_runtime_settings` 假服务）。
  服务端整轮只打过 1 次异常（客户端超时后写回 10053），没有崩溃/线程错误记录。
- **并发探针**（`.tmp/probe_queue.py`）：`/api/health` 1/8/16/32/64 并发（共 363 次请求）全部 200，
  未复现丢连接。因此监听队列只是假设，不是确证；仍把 `serve()` 的监听队列从默认 5 提到 128 作为加固。
- **最终全量回归（本轮全部改动完成后）**：`1158 passed, 4 skipped in 1018.82s (0:16:58)`，退出码 0
  （日志 `.tmp/full-pytest-3.log`；= 原 1126 + Playbook 新增 32 条）。README 徽章已同步为 1158 passed | 4 skipped。
- **相关门禁联跑**：`tests/test_playbooks.py`（31 条）+ `tests/test_playbook_ui.py`（含焦点断言）+
  前端/设计契约/记忆/服务端 API 等 → 98 passed, 3 skipped。
- **`scripts/verify_mainline.py`**：最终代码上 `== 15/15 PASS ==`（2026-12-22，含第 15 项 Playbook 真链）。
- **`build_gallery.py --check`**：画廊产物与规格一致；**`e2e_verify.py`**：22/22 通过。
- 未做：三平台 CI、正式发版（应用包仍是 0.9.6）；v0.9.12 余下批次见下节。

## 5. 下一步（按 M4 的排期建议）

- **今天已完成**：A（回归定性 + 依赖 + 巡检）、B（P0/P1 修复 + 门禁 + 文档）、C（已验证后 squash 合入 main `42574c2` 并推送 origin/main，未发布）。
- **余下**：D 读屏器审计（DoD 第 5 条，含弹窗走查记录）→ E 间距 burn-down（95 → 收敛）
  → F rc 全量验收（功能冻结、北极星五动词逐项留证、壳双击清单机主签字）→ G 正式发版（版本同步、CHANGELOG、tag/Release）。
- 发版命名（v0.9.12 vs v1.0-rc.1）与机主侧动作（壳人工验收、OSS 补传）仍待机主拍板。

## 6. 内容线 · 小红书图文生产（2026-12-22 重新纳入）

机主当天指示：「还有小红书的图文生产，这个需要考虑进去，捡起来。」内容线**不占版本号**，纳入每批收口清单：
代码绿 + 巡检过 + **小红书图文草稿出**，三件一起算一批完成；发不发、何时发由机主定（agent 只出「成稿待发」）。

- 规范 / 现状 / 与开发线衔接：见 [XHS-CONTENT-LINE.md](XHS-CONTENT-LINE.md)。
- 盘点：内容工作区（E 盘 `03_内容/KratosLee小红书/`）有 2 篇待闭环的旧稿——「所选即所得与只说你的话_2026-12-08」
  （10 卡，📝 成稿待发）、「AI闪光点图文介绍_2026-12-08」（9 卡，⏳ 已定时发送，待回填 URL / 数据）。
- 今天新出：`Html九尾狐-方案库一键复用_2026-12-22/`（8 卡，Swiss editorial，900×1200 @2x）。正文 504 汉字、
  emoji 5 个、5 条候选标题 14–17 字；8 张 PNG `overflow=0px`、出界 0、内容覆盖 75–82%；47 词合规扫描 0 命中；
  口径含 32 条新增测试 / 全量 1158 passed / 巡检 15/15 / 端到端 22/22；已写入 `00_发布记录索引.md`。
  状态：**📝 成稿待发，待机主审阅**；未代发。
- 工作台截图合规：初版卡片截图里出现 `guizang-swiss-signal` 模板 id，按「帖内任何位置无第三方名」换成干净的
  `fox-pixel-garden` / `pixel-garden-product` 示例重拍，再重渲卡片。
- 产品侧候选（未拍板，不做进当前 DoD）：九尾狐要不要新增「小红书图文」意图 / 3:4 逐页导出 / 联盟接入
  `xhs-image-text` 或 `guizang-social-card-skill`（照 ppt-master 教训走 guidance-source / export-adapter，`intents: []`）。
