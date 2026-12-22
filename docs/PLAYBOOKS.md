# 方案库 · Playbook（v0.9.12 第一批）

> 对应北极星动词 **「调」**：面对不同客户时，快速调用自己的产品介绍方案。
> 状态：WIP 分支 `feat/v0.9.12-playbook-wip` 开发中，**未合入 `main`、未随应用安装包发布**
> （应用包仍是 0.9.6）。

## 一个 Playbook 是什么

一套**命名**的客户方案，一次保存一整套：

| 字段 | 含义 |
|---|---|
| `intent` | 内容类型：`landing` / `deck` / `dashboard` / `poster` / `doc` / `archdoc` |
| `gallery_id` | 选中的画廊模板（版式配方：layout / 深色页 / 背景装饰） |
| `template` | 视觉预设 id（主色之外的全部 token，如 `fox-swiss-signal`） |
| `style` | `{primary, font, tone}` 三项显式覆盖；可空（跟随预设） |
| `blocks` | 所选页面（画廊页 id / 区块 id，或导入文档拆出的结构化区块） |
| `content` | 上版文案：`brand` / `headline` / `must_have` / `problem` / `pages` 等 |
| `prompt` | 方案的需求原文（复用与换文案时喂给引擎） |
| `site_enabled` | 生成时是否组装多页站点 |
| `source` | 来源：`{kind:"project", project, revision, captured_at}`（导入类产物另带原 `selection_mode`）或 `{kind:"manual"}` |
| `usage_count` / `last_used_at` | 被复用的次数与最近时间（`"last_used_at": null` 表示还没用过） |

落盘位置：`<输出目录>/.library/playbooks/<方案 id>/playbook.json`（纯 JSON，本地，不联网）。
`<输出目录>` 默认为用户主目录下的 `htmlninefox-output`（即 `~/htmlninefox-output`）。

## 语义（重要）

- **保存（capture）**：从已有 Project 的 `.foxstate.json` 读取上述字段，**不重新生成**。
  0.9.11 及更早的项目没有 `style_overrides`，主色与字体从已落盘的 preset token 还原，
  调性无法还原时留空。生成产物本身不会被改动。
  - 0.9.11 及更早的项目「主色/字体」记的是**当时生效的值**（可能本来就是预设自带），
    之后换预设时会被当作显式覆盖继续生效；想让新预设接管主色，请把 `primary` 覆盖为空串。
  - 调性缺失的旧项目不可能逐字节还原（动效人格来自调性）；「逐字节一致」只对
    0.9.12 起生成、带 `style_overrides` 的产物成立。
  - 采用 Word / PDF / PPTX 导入产物生成的 Project（`selection_mode` 为 `docx`/`pdf`/`pptx`）
    也能存为方案：采集时归一为 `custom`/`automatic`，原值记在 `source.selection_mode`。
- **复用（apply）**：由服务端 `resolve_apply(playbook, overrides)` 解算成普通生成字段，
  走同一条生成链路（同一个 Project 落盘、验证、Revision 起点）。
- **给了新 `prompt`** → 默认按新需求重写文案，**不带入**方案里的旧文案（否则旧文案会盖住新 brief）；
  版式、预设、主色/字体/调性继续沿用。
- 想在新需求上继续用方案原文案 → 显式 `inherit_copy: true`。此时方案文案优先，请求里同名的
  `content` 字段覆盖方案，`pages` 按页 id 合并。
- `content` 里把某个键设成 `null` 表示**从方案文案里清除**它（例如 `{"problem": null}`）。
  如果这次请求同时给了新 `prompt` 且没开 `inherit_copy`，文案本来就会按新需求重写，
  `null` 只作用于方案自带的那份文案；方案文案里的 `pages` 值可以是字符串，也可以是
  结构化数据（图表序列、卡片清单等）。
- **请求级参数不会被白名单吞掉**：`skill` / `workflow` / `inputs` / `quiet_llm` 以及以后新增的
  请求字段原样进入本次生成。**但它们不属于方案**——方案只记录版式、预设、主色/字体/调性、
  页面与文案；用工作流/技能/附件做过的产物存成方案后再复用，这三样需要当次请求另行提供。
- 显式 `intent`、`primary`、`font`、`tone`、`template`、`gallery_id`、`blocks`、`site`、
  `selection_mode`、`content` 都优先于方案里的值。
- 其他显式覆盖：`primary` / `font` / `tone`（空串 = 清掉该覆盖）、`template` / `gallery_id`
  （空串 = 清掉，回到自动）、`blocks`（`[]` = 用整张画廊模板的默认页）、`site`、`selection_mode`。
- 复用会记一次使用、生成一个新的 Project；**不会改 Playbook 本身**，也不会改原 Project。

## HTTP API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/playbooks` | `{ok, items:[…]}`，按最近使用/更新时间倒序 |
| POST | `/api/playbooks` | 两种用法：`{project, name?, description?, tags?}` 从 Project 采集；或直接给字段创建（`name`、`prompt` 必填） |
| GET | `/api/playbooks/<id>` | `{ok, item}`；不存在 `404 playbook_not_found` |
| PATCH | `/api/playbooks/<id>` | 局部更新：`name` / `description` / `tags` / `prompt` / `style` / `content` …；身份与计数字段不可改 |
| DELETE | `/api/playbooks/<id>` | 只删方案；已生成的 Project 不受影响 |
| POST | `/api/playbooks/<id>/apply` | 按方案生成新产物；body 就是覆盖项（见上） |
| POST | `/api/generate`、`POST /api/jobs` | 原生成接口也接受 `playbook_id`；请求里显式字段优先于方案字段 |

错误码：`playbook_invalid`（400）、`playbook_name_required`（400）、`playbook_template_invalid`（400）、
`playbook_not_found`（404）、`playbook_source_missing` / `playbook_source_invalid`（409）。

生成结果（`/api/generate`、`/api/playbooks/<id>/apply` 与 job 的 `result`）带 `playbook_id`；
产物 `.foxstate.json` 的 `composition.playbook_id` 记录来源，`style_overrides` 记录本次显式覆盖。
通过方案生成的产物文件名仍是 `output.html`，不是独立模板格式。

### 例子

```bash
# 1. 把做完的产物存成方案（Windows PowerShell 用 Invoke-RestMethod 同理）
curl -X POST http://127.0.0.1:8620/api/playbooks \
  -H "Content-Type: application/json" \
  -d '{"project":"html9n-2026-12-22-005547","name":"智澜 · 客户标准版"}'

# 2. 原样复用（新 Project，同版式 / 主色 / 字体 / 文案）
curl -X POST http://127.0.0.1:8620/api/playbooks/<id>/apply -H "Content-Type: application/json" -d '{}'

# 3. 换客户：新需求 + 新主色 + 新字体（默认按新需求重写文案）
curl -X POST http://127.0.0.1:8620/api/playbooks/<id>/apply \
  -H "Content-Type: application/json" \
  -d '{"prompt":"为新月咖啡做一份新品介绍演示，主打冷萃","content":{"brand":"新月咖啡"},"primary":"#B4530A","font":"sans"}'
```

## 工作台入口

- 右上角「更多项目操作」菜单 → **方案库**。
- 任意产物（或历史项目）节点的检查器 → **📌 存为方案（下次一键复用）**。
- 弹窗里：选来源产物 → 起名 → 存入方案库；卡片上 **一键复用** / **调整后生成** / **删除**。
- 「调整后生成」会带入方案的需求、主色、字体、调性与「沿用原文案」勾选（默认勾选）：

  | 想要 | 需求框 | 沿用原文案 |
  |---|---|---|
  | 原样再来一份 | 不动 | 勾选 |（等价于直接点「一键复用」）
  | 同一客户，只换主色/字体 | 不动 | 勾选 |
  | 给新客户写新文案 | 改成新客户需求 | **取消勾选** |
  | 新需求 + 少量字段仍用原文案 | 改成新需求 | 勾选，并在 API 的 `content` 里覆盖字段 |

## 如实写下的边界

- 读屏器审计、间距 burn-down、rc 全量验收、正式发版仍属于 v0.9.12 余下批次，本次没有做。
- 工作台里目前能**从产物存为方案、一键复用、调整后生成、删除**；改名 / 改说明 / 改文案 / 页面组合
  还没有界面入口，结构化修改走 `PATCH /api/playbooks/<id>`（`name` / `description` / `content` /
  `blocks` / `style` 等）。
- 「新需求 + 沿用原文案」时，方案旧文案优先于新需求抽取的同名字段，这是显式 `inherit_copy` 的行为；
  若页面对应的内容被清空，会按 0.9.11 的规则出「【待补充】」可点改提示版，而不是编造填充。
- Playbook 引用的私人模板（`gallery_id: user-…`）若之后被删除，复用会退回到开头未找到画廊模板的路径；
  内置画廊 / 预设 id 在保存时校验，私人模板只在生成时解析。
