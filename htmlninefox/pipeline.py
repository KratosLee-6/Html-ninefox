"""pipeline.py · 编排流水线（CLI 与 Web 端共用的装配层）

run_expert()   —— 5 专家流水线：route → brief → style → asset → generate，写产物 + 状态
run_feedback() —— 反馈迭代：解析反馈 → 改 token → 重渲染（真实迭代，非重新生成）

状态文件 .foxstate.json 保存在项目目录，使 --revise 无需 LLM 即可确定性地重渲染。
"""

from __future__ import annotations

import json
import re
import shutil
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from . import recipe_run, revisions
from .alliance.router import AllianceRouter

# How many times publishing will re-derive a free name before giving up. Each
# attempt costs one rename; the bound only exists so a pathological directory
# cannot spin forever.
_PUBLISH_ATTEMPTS = 8
from .experts import asset_expert, brief_expert, generate_expert, style_expert
from .experts import feedback_expert as feedback_expert_mod
from .generators import _tokens

STATE_FILE = ".foxstate.json"
PREVIEW_INTENTS = {"landing", "dashboard", "deck", "poster", "archdoc", "doc"}

# 模板预览用的演示内容：说的是 Html九尾狐 自己的真实情况（张数由 tests/test_preview_brief.py
# 对着画廊清单核对），不是一款虚构产品。以前预览是把整份词汇表硬出一遍，页面里大半是
# 写死的 SaaS 文案；现在预览和用户产物走同一条路——自动模式，有内容的页才出。
_PREVIEW_BRIEF = {
 "brief": {
  "goal": {
   "type": "product-preview",
   "audience": "创作者与产品团队",
   "job_to_be_done": "快速判断页面骨架与视觉风格是否适合当前需求",
   "success_metric": "无需生成即可看懂版式与风格"
  },
  "content": {
   "brand": "Html九尾狐",
   "headline": "把想法变成可交付的页面",
   "subheadline": "选模板、拖单页、写下需求，生成的就是所选页面的版式。",
   "core_message": "所选即所得 · 单文件 HTML · 离线可用",
   "must_have": [
    "19 张模板",
    "70 页页面可单页取用",
    "23 种版式",
    "6 类内容",
    "单文件 HTML",
    "离线可用"
   ],
   "cta": "开始创作",
   "problem": "每次面对不同的客户，都要重新设计、调整、改版。",
   "demo": "在工作台里拖入一张模板，或者只取其中几页。写下需求，生成出来的页面用的就是所选页面的版式、配色和装饰，文字全是你自己的。",
   "roadmap": "v0.9.8 模板市场\nv0.9.10 画廊设计系统\nv1.0 方案库",
   "faq": "需要联网吗？不需要。没有模型也能用，规则引擎离线完成拆解和生成。\n能导出什么？逐页图、长图、PDF，发布会和文档还能导成可编辑的 PPT 与 Word。",
   "summary": "面对不同客户时，快速调出自己的产品介绍方案：看中哪页、哪个字体、哪个内容，就按需求组装并产出高质量 HTML。",
   "body": "版式来自画廊：每一页的版式、深色与背景装饰都记在配方里，生成时按所选页面取用。文字只来自用户：需求原文、导入的素材，没有内容的部分不会用别人的文案来填。",
   "conclusion": "下一步：把常用的客户方案存进方案库，按客户快速取用。",
   "layers": [
    {
     "name": "工作台",
     "note": "拖入模板、单页、配色与字体"
    }
   ],
   "decisions": [
    {
     "title": "为什么文字只来自用户",
     "text": "用别人的文案填出来的成品看上去像做完了，实际每一句都要重写。"
    }
   ],
   "table": {
    "headers": [
     "导出",
     "用途"
    ],
    "rows": [
     [
      "逐页图 / 长图",
      "发图文、做汇报配图"
     ],
     [
      "PDF",
      "打印与传阅"
     ],
     [
      "PPT / Word",
      "继续编辑"
     ]
    ]
   },
   "activity": "模板库：19 张模板，可整张取用\n页面库：70 页，可单页加入",
   "columns": [
    {
     "title": "取模板",
     "cards": [
      {
       "text": "整张模板进工作台"
      }
     ]
    },
    {
     "title": "取单页",
     "cards": [
      {
       "text": "只取看中的那一页"
      }
     ]
    },
    {
     "title": "写需求",
     "cards": [
      {
       "text": "一句话，或者导入素材"
      }
     ]
    }
   ]
  },
  "style": {
   "tone": "minimal",
   "reference": []
  },
  "constraints": {
   "forbidden": [],
   "technical": [
    "responsive",
    "single-file-html"
   ]
  }
 }
}


def _brief_to_md(brief_payload: dict) -> str:
    b = brief_payload
    lines = ["# Brief（标准 v0.1）", ""]
    g = b.get("goal", {})
    lines += [
        f"- **类型**: {g.get('type', '')}",
        f"- **受众**: {g.get('audience', '')}",
        f"- **核心任务**: {g.get('job_to_be_done', '')}",
        f"- **成功指标**: {g.get('success_metric', '')}",
        "",
        f"## 内容", "",
        f"- **品牌**: {b.get('content', {}).get('brand', '')}",
        f"- **核心信息**: {b.get('content', {}).get('core_message', '')}",
        f"- **必备要点**: {'、'.join(b.get('content', {}).get('must_have', [])[:6])}",
        "",
        f"## 风格", "",
        f"- **基调**: {b.get('style', {}).get('tone', '')}",
        f"- **参考**: {'、'.join(b.get('style', {}).get('reference', []))}",
        "",
        f"## 禁忌（不要做）", "",
    ]
    for f in b.get("constraints", {}).get("forbidden", []):
        lines.append(f"- ❌ {f}")
    for t in b.get("constraints", {}).get("technical", []):
        lines.append(f"- 🔧 {t}")
    return "\n".join(lines) + "\n"


def _apply_caller_copy(brief_result: dict[str, Any], copy: dict[str, Any] | None) -> None:
    """Explicit copy wins over the rules — but only the keys the caller named.

    Word 导入的文案是人审过的；brief_expert 仍要跑（它负责 intent 与 confidence），
    只是它生成的那几句中文不能盖掉审核台上改过的标题与摘要。
    """
    if not isinstance(copy, dict):
        return
    payload = brief_result.setdefault("brief", {})
    content = payload.setdefault("content", {})
    for key, value in copy.items():
        # pages 走下面的逐页合并（0.9.4 起的工作台区块文案通道），不能被整体覆盖。
        if key == "pages" and isinstance(value, dict):
            continue
        # 0.9.12 Playbook：一整套方案要连列表/结构化文案（must_have、要点、表格）一起复用。
        # 调用方明确给的这些值优先于规则引擎重写的结果，和字符串键同一条规则。
        if isinstance(value, (list, dict)):
            if value:
                content[key] = value
            continue
        if not isinstance(value, str):
            continue
        # 空字符串只对 brand 有意义（"没有品牌"），其他键空白一律忽略。
        if value.strip() or key == "brand":
            content[key] = value.strip()
    # 工作台区块节点上写的字：{页 id: 这一页的话}。落在 brief 里，重渲染不会丢
    pages = copy.get("pages")
    if isinstance(pages, dict):
        merged = content.setdefault("pages", {})
        for page_id, text in pages.items():
            if isinstance(text, str) and text.strip():
                merged[str(page_id)] = text.strip()
            elif isinstance(text, (list, dict)) and text:
                # 0.9.12：页面内容也可以是结构化数据（图表序列、卡片清单、问答对）——
                # 生成器的 Pool.structured() 读的就是它，复用时不能只留字符串页。
                merged[str(page_id)] = text


def _page_hints(composition: dict[str, Any] | None) -> dict[str, Any] | None:
    """用户在工作台里选了哪张模板、哪几页：告诉简报模型，它才知道该按页写哪些内容。"""
    composition = composition or {}
    pages = [str(block) for block in composition.get("blocks") or [] if isinstance(block, str)]
    hints: dict[str, Any] = {}
    if composition.get("gallery_id"):
        hints["所选模板"] = str(composition["gallery_id"])
    if pages:
        hints["所选页面"] = pages
    return hints or None


def _apply_memory_context(brief_result: dict[str, Any], memory_context: dict[str, Any] | None) -> None:
    if not isinstance(memory_context, dict):
        return
    values = memory_context.get("values")
    if not isinstance(values, dict) or not values:
        return
    brief = brief_result.setdefault("brief", {})
    content = brief.setdefault("content", {})
    goal = brief.setdefault("goal", {})
    style = brief.setdefault("style", {})
    constraints = brief.setdefault("constraints", {})
    if values.get("brand"):
        content["brand"] = values["brand"]
    if values.get("audience"):
        goal["audience"] = values["audience"]
    if values.get("tone"):
        style["tone"] = values["tone"]
    if values.get("forbidden"):
        current = constraints.get("forbidden") if isinstance(constraints.get("forbidden"), list) else []
        constraints["forbidden"] = list(dict.fromkeys(current + list(values["forbidden"])))


def run_expert(prompt: str, skill: Optional[str] = None, template: Optional[str] = None,
               output: str = "./output", intent_override: Optional[str] = None,
               quiet_llm: bool = False,
               style_overrides: Optional[Dict[str, Any]] = None,
               composition: Optional[Dict[str, Any]] = None,
               memory_context: Optional[Dict[str, Any]] = None,
               progress_callback: recipe_run.ProgressCallback | None = None) -> Dict[str, Any]:
    """Run the observable five-stage generation pipeline."""
    out_dir = Path(output).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    # Generate inside a dot-prefixed staging dir and publish by rename, so a
    # crash never leaves a half-written project visible in the workbench.
    project_name = _next_project_name(out_dir, ts)
    staging = out_dir / f".gen-{uuid.uuid4().hex}"
    staging.mkdir(parents=True)
    published = False
    try:
        result = _run_expert_into(staging, project_name, ts, prompt, skill, template, intent_override,
                                  quiet_llm, style_overrides, composition, memory_context,
                                  progress_callback,
                                  lambda final: _publish_project(out_dir, project_name, final))
        published = True
        return result
    finally:
        if not published:
            shutil.rmtree(staging, ignore_errors=True)


def _next_project_name(out_dir: Path, ts: str) -> str:
    """A free project directory name for this timestamp.

    Existence-check-then-name is a check-then-use gap: two runs in the same
    second both get `html9n-<ts>`, and the loser used to die in `rename` with a
    bare `PermissionError: [WinError 5]` that named neither the collision nor a
    retry. The publish step retries, so the loop here is the reservation, not
    the guarantee — `_publish_project` is what actually has to cope.
    """
    name = f"html9n-{ts}"
    suffix = 1
    while (out_dir / name).exists():
        suffix += 1
        name = f"html9n-{ts}-{suffix}"
    return name


def _free_project_name(out_dir: Path, name: str) -> str:
    """The first name derived from `name` that is not taken.

    The base is kept whole and a counter is appended to it. Passing the full
    `html9n-<ts>` back into `_next_project_name` treated it as a timestamp and
    produced `html9n-html9n-2026-10-07-012829-2` — a real directory, on disk,
    with a doubled prefix nobody would recognise as a project.

    Splitting on the last `-` is not the inverse of that: the timestamp itself
    ends in digits, so `html9n-2026-10-07-012829` parsed as stem
    `html9n-2026-10-07-01` plus counter `2829`, and the "free" name came out
    `html9n-2026-10-07-12830` — which is both a different timestamp and
    silently wrong. Count from 2 and never try to parse what came before.
    """
    if not (out_dir / name).exists():
        return name
    counter = 2
    candidate = f"{name}-{counter}"
    while (out_dir / candidate).exists():
        counter += 1
        candidate = f"{name}-{counter}"
    return candidate


def _publish_project(out_dir: Path, name: str, staging: Path) -> Path:
    """Move the staging directory into place, taking a free name if needed.

    The rename is the only atomic claim on the final name, so the retry lives
    here rather than in the caller: on Windows `Path.rename` will not replace an
    existing directory, and the exception it raises says nothing about why.
    """
    target = out_dir / name
    for _ in range(_PUBLISH_ATTEMPTS):
        if target.exists():
            target = out_dir / _free_project_name(out_dir, target.name)
        try:
            staging.rename(target)
            return target
        except PermissionError:
            # Someone else took the name between the check and the rename.
            # Re-derive and try again rather than surfacing a bare WinError 5.
            continue
    raise FileExistsError(
        f"could not claim a free project name under {out_dir} "
        f"after {_PUBLISH_ATTEMPTS} attempts (last tried {target.name})")


def _run_expert_into(work: Path, project_name: str, ts: str, prompt: str, skill: Optional[str] = None,
                     template: Optional[str] = None,
                     intent_override: Optional[str] = None,
                     quiet_llm: bool = False,
                     style_overrides: Optional[Dict[str, Any]] = None,
                     composition: Optional[Dict[str, Any]] = None,
                     memory_context: Optional[Dict[str, Any]] = None,
                     progress_callback: recipe_run.ProgressCallback | None = None,
                     publish: Optional[Callable[[Path], Path]] = None) -> Dict[str, Any]:
    """Run the observable five-stage generation pipeline."""
    tracker = recipe_run.RecipeRunTracker(prompt, progress_callback)
    active_stage = "analyze"
    router = AllianceRouter()
    verification: dict[str, Any] = {}
    state: dict[str, Any] = {}

    try:
        tracker.start("analyze", {
            "prompt_chars": len(prompt),
            "llm_enabled": not quiet_llm,
            "intent_override": intent_override,
            "project_memory": bool((memory_context or {}).get("applied")),
        })
        brief_result = brief_expert.BriefExpert().execute({
            "prompt": prompt, "allow_llm": not quiet_llm, "context_hints": _page_hints(composition)})
        _apply_caller_copy(brief_result, (composition or {}).get("content"))
        _apply_memory_context(brief_result, memory_context)
        intent = intent_override or brief_result.get("intent", "landing")
        tracker.complete("analyze", {
            "intent": intent,
            "confidence": brief_result.get("confidence"),
            "missing_fields": brief_result.get("missing_fields", []),
            "memory_applied": (memory_context or {}).get("applied", []),
            "memory_covered": (memory_context or {}).get("covered", []),
        }, model=brief_result.get("_model"), fallback_used=brief_result.get("fallback_used", False))

        active_stage = "compose"
        tracker.start("compose", {
            "requested_skill": skill,
            "requested_template": template,
            "selected_blocks": len((composition or {}).get("blocks", [])),
            "memory_overrides": (memory_context or {}).get("overrides", {}),
        })
        route = router.route(brief_result, intent, skill_override=skill)
        # 调性覆盖（0.9.1 风格轴）：用户显式选的 tone 必须在 style_expert
        # 匹配前写进 brief——它决定 preset 选择与动效人格两件事。
        tone_override = (style_overrides or {}).get("tone")
        if tone_override:
            brief_payload = brief_result.get("brief") or brief_result
            brief_payload.setdefault("style", {})["tone"] = tone_override
        style_result = style_expert.StyleExpert().execute(
            {"brief": brief_result, "intent": intent, "allow_llm": not quiet_llm})
        preset = style_result["preset"]
        if template:
            preset = dict(_resolve_template_preset(template))
            preset["tokens"] = dict(preset["tokens"])
        if tone_override:
            from .generators._tokens import motion_params_for
            motion = motion_params_for(tone_override)
            preset["_motion"] = motion
            preset["_reason"] = f"{preset['name']} · {motion['name']}——{motion['copy']}"
            preset["_matched_by"] = preset.get("_matched_by", "") + f" +调性覆盖({tone_override})"

        if style_overrides:
            tokens = preset["tokens"]
            if style_overrides.get("primary") and re.fullmatch(
                    r"#[0-9A-Fa-f]{6}", style_overrides["primary"]):
                tokens["primary"] = style_overrides["primary"].upper()
                preset["_matched_by"] += " +色卡覆盖"
            font_map = {
                "serif": "'Georgia','Noto Serif SC','Songti SC','SimSun',serif",
                "sans": "'Inter','PingFang SC','Microsoft YaHei',sans-serif",
                "mono": "'JetBrains Mono',Consolas,monospace",
            }
            font_key = style_overrides.get("font")
            if font_key in font_map:
                tokens["font_body"] = tokens["font_display"] = font_map[font_key]
                preset["_matched_by"] += f" +字体({font_key})"

        assets_result = asset_expert.AssetExpert().execute({"brief": brief_result, "intent": intent})
        composition = dict(composition or {})
        selected_blocks = _normalize_blocks(composition.get("blocks", []))
        if selected_blocks:
            assets_result["blocks"] = selected_blocks
            assets_result["block_notes"] = "用户从模板作品或素材库中选择的页面配方"
        assets_result["composition"] = composition
        tracker.complete("compose", {
            "intent": intent,
            "route_decision": route.get("decision"),
            "skill": route.get("skill"),
            "workflow": (composition or {}).get("workflow"),
            "preset_id": preset.get("id"),
            "blocks": assets_result.get("blocks", []),
            "selection_mode": composition.get("selection_mode"),
            "memory_applied": (memory_context or {}).get("applied", []),
        }, model=style_result.get("model"), fallback_used=style_result.get("fallback_used", False))

        active_stage = "generate"
        tracker.start("generate", {
            "intent": intent,
            "preset_id": preset.get("id"),
            "route_decision": route.get("decision"),
        })
        gen_result = generate_expert.GenerateExpert().execute(
            {"brief": brief_result, "style": {"preset": preset}, "assets": assets_result,
             "route": route})
        html = gen_result["html"]
        page_report = gen_result.get("report") or {}
        tracker.complete("generate", {
            "generator": gen_result.get("generator"),
            "skill_used": gen_result.get("skill_used"),
            "html_bytes": len(html.encode("utf-8")),
            **({"pages": page_report} if page_report else {}),
        }, model=gen_result.get("generator"), fallback_used=gen_result.get("fallback_used", False))

        active_stage = "verify"
        tracker.start("verify", {"html_bytes": len(html.encode("utf-8"))})
        verification = recipe_run.verify_html(html)
        if not verification["ok"]:
            raise ValueError("生成结果未通过 HTML 基础质量验证")
        tracker.complete("verify", verification, model="html-quality-gate", fallback_used=False)

        active_stage = "deliver"
        tracker.start("deliver", {"output_root": str(work.parent), "project_name": project_name})
        revisions.atomic_write(work / "output.html", html)
        revisions.atomic_write(work / "brief.json",
                               json.dumps(brief_result, ensure_ascii=False, indent=2))
        revisions.atomic_write(work / "brief.md", _brief_to_md(brief_result.get("brief", {})))
        revisions.atomic_write(work / "style.md", style_result.get("style_md", ""))
        revisions.atomic_write(work / "assets.json",
                               json.dumps(assets_result, ensure_ascii=False, indent=2))

        state = {
            "version": "v0.3",
            "prompt": prompt,
            "intent": intent,
            "preset_id": preset["id"],
            "preset": {key: value for key, value in preset.items() if not key.startswith("_")},
            "preset_matched_by": preset.get("_matched_by", ""),
            "brief": brief_result,
            "assets": assets_result,
            "route": {key: value for key, value in route.items() if key != "output_path"},
            "composition": composition,
            # 0.9.12：显式调用方选择（主色/字体/调性覆盖）落盘，存为方案与后续复用时
            # 才能不靠猜——final preset 已被 OKLCH 校正，只有这里知道原始的覆盖意图。
            "style_overrides": {
                str(key): value for key, value in (style_overrides or {}).items()
                if isinstance(value, str) and value.strip()
            },
            "revision": 0,
            "created_at": ts,
            "verification": verification,
            "recipe_run": tracker.snapshot(),
            "memory_applied": memory_context or {"enabled": False, "applied": [], "covered": []},
            # 页面报告单独存一份：下次重渲染、审核台解释「为什么只有两页」都看它
            "page_report": page_report,
        }
        revisions.atomic_write(work / STATE_FILE, json.dumps(state, ensure_ascii=False, indent=2))
        tracker.complete("deliver", {
            "project_name": project_name,
            "files": 9,
            "preview": "output.html",
        }, model="local-filesystem", fallback_used=False)
        run = tracker.succeed()
        state["recipe_run"] = run
        revisions.atomic_write(work / STATE_FILE, json.dumps(state, ensure_ascii=False, indent=2))
        revisions.snapshot(work, state, html)
        recipe_run.write_recipe_run(work, run)
        if publish is not None:
            work = publish(work)
    except Exception as error:
        if tracker.run.get("status") != "failed":
            tracker.fail(active_stage, error)
        recipe_run.write_recipe_run(work, tracker.snapshot())
        raise

    files = [
        "output.html", "revisions/rev0.html", "revisions/rev0.json", "brief.json", "brief.md", "style.md", "assets.json",
        STATE_FILE, recipe_run.RECIPE_RUN_FILE,
    ]
    return {
        "work": work,
        "files": files,
        "intent": intent,
        "preset_id": preset["id"],
        "preset_name": preset["name"],
        "route_decision": route.get("decision"),
        "skill": route.get("skill"),
        "brief_confidence": brief_result.get("confidence"),
        "fallback_used": brief_result.get("fallback_used", False),
        "html_bytes": len(html.encode("utf-8")),
        "verification": verification,
        "recipe_run": run,
        "page_report": page_report,
        "memory_applied": memory_context or {"enabled": False, "applied": [], "covered": []},
    }


@revisions.locked_project
def rerun_project(project: str | Path, stage: str = "generate",
                  progress_callback: recipe_run.ProgressCallback | None = None) -> Dict[str, Any]:
    """Rerun the render or verification stage using persisted project state."""
    if stage not in {"generate", "verify"}:
        raise ValueError("局部重跑仅支持 generate 或 verify")
    project_path = Path(project).expanduser().resolve()
    state_path = project_path / STATE_FILE
    if not state_path.is_file():
        raise ValueError(f"项目缺少 {STATE_FILE}")
    state = revisions.load_state(project_path)
    before = dict(state)
    previous_run = state.get("recipe_run") if isinstance(state.get("recipe_run"), dict) else {}
    tracker = recipe_run.RecipeRunTracker(
        state.get("prompt", ""), progress_callback,
        parent_run_id=previous_run.get("id"), rerun_from=stage,
    )
    for reused_stage in ("analyze", "compose"):
        tracker.reuse(reused_stage)
    html_path = project_path / "output.html"
    active_stage = stage
    try:
        if stage == "generate":
            tracker.start("generate", {
                "preset_id": state.get("preset_id"),
                "revision": state.get("revision", 0),
                "source": "persisted_project_state",
            })
            html = _render_state(state, state.get("preset", {}))
            tracker.complete("generate", {
                "generator": "local:state-rerender",
                "html_bytes": len(html.encode("utf-8")),
            }, model="local:state-rerender", fallback_used=False)
        else:
            tracker.reuse("generate", {"source": "existing_output.html"})
            if not html_path.is_file():
                raise ValueError("项目缺少 output.html")
            html = html_path.read_text(encoding="utf-8")

        active_stage = "verify"
        tracker.start("verify", {"html_bytes": len(html.encode("utf-8"))})
        verification = recipe_run.verify_html(html)
        if not verification["ok"]:
            raise ValueError("产物未通过 HTML 基础质量验证")
        tracker.complete("verify", verification, model="html-quality-gate", fallback_used=False)

        active_stage = "deliver"
        tracker.start("deliver", {"project_name": project_path.name})
        tracker.complete("deliver", {
            "project_name": project_path.name,
            "files_updated": ["output.html", STATE_FILE, recipe_run.RECIPE_RUN_FILE],
        }, model="local-filesystem", fallback_used=False)
        run = tracker.succeed()
        state["verification"] = verification
        state["recipe_run"] = run
        state["updated_at"] = datetime.now().isoformat(timespec="seconds")
        if stage == "generate":
            state = revisions.commit(project_path, before, state, html, kind="rerun")
        else:
            revisions.atomic_write(state_path, json.dumps(state, ensure_ascii=False, indent=2))
        recipe_run.write_recipe_run(project_path, run)
    except Exception as error:
        if tracker.run.get("status") != "failed":
            tracker.fail(active_stage, error)
        recipe_run.write_recipe_run(project_path, tracker.snapshot())
        raise

    return {
        "ok": True,
        "project": str(project_path),
        "project_name": project_path.name,
        "preview_url": f"/output/{project_path.name}/output.html",
        "intent": state.get("intent"),
        "preset_id": state.get("preset_id"),
        "revision": state.get("revision", 0),
        "verification": verification,
        "recipe_run": run,
        "rerun_from": stage,
    }
@revisions.locked_project
def run_feedback(project: str, note: str, revise: bool = True, allow_llm: bool = True) -> Dict[str, Any]:
    """反馈迭代：解析反馈 → 改 token → 重渲染 output.html。

    返回 {ok, project, revision, suggestion, applied_rules, ask_user?}
    """
    proj = Path(project).expanduser().resolve()
    state_path = proj / STATE_FILE
    output_path = proj / "output.html"
    if not state_path.exists():
        return {"ok": False, "error": f"项目缺少 {STATE_FILE}（请用 htmlninefox expert 生成）"}

    state = revisions.load_state(proj)
    before = dict(state)
    preset = state.get("preset") or {}
    if "tokens" not in preset:
        preset = _tokens.get_preset(state.get("preset_id", _tokens.DEFAULT_PRESET))

    # 反馈解析（LLM 优先 / 离线规则兜底）
    fb = feedback_expert_mod.FeedbackExpert().execute(
        {"user_note": note, "project_id": proj.name, "allow_llm": allow_llm})
    if not fb.get("actionable"):
        return {"ok": False, "ask_user": fb.get("ask_user", "反馈太模糊"), "project": str(proj)}

    if not revise:
        return {"ok": True, "dry_run": True, "suggestion": fb.get("suggestion", ""),
                "applied_rules": fb.get("rules", []), "project": str(proj)}

    # 真实迭代：改 token → 重渲染
    new_preset = _tokens.apply_feedback(preset, fb.get("tokens_extracted", {}),
                                        fb.get("rules", []))
    new_preset["_matched_by"] = f"feedback:rev{state.get('revision', 0) + 1}"
    html = _render_state(state, new_preset)

    state["preset"] = {k: v for k, v in new_preset.items() if not k.startswith("_")}
    state["preset_id"] = new_preset.get("id", state.get("preset_id"))
    state["last_feedback"] = {"note": note, "suggestion": fb.get("suggestion", ""),
                              "rules": fb.get("rules", []), "tokens": fb.get("tokens_extracted", {})}
    state["verification"] = recipe_run.verify_html(html)
    if not state["verification"]["ok"]:
        raise ValueError("产物未通过 HTML 基础质量验证")
    state["recipe_run"] = None
    state = revisions.commit(proj, before, state, html, kind="feedback")
    new_rev = state["revision"]

    # 项目内反馈沉淀
    fb_md = proj / "feedback.md"
    with fb_md.open("a", encoding="utf-8") as f:
        f.write(f"\n## {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · rev{new_rev}\n\n"
                f"> {note}\n\n"
                f"- **执行**: {fb.get('suggestion', '')}\n"
                f"- **规则**: `{', '.join(fb.get('rules', []))}`\n"
                f"- **模型**: `{fb.get('_model', 'rules')}`\n")

    return {"ok": True, "project": str(proj), "revision": new_rev,
            "suggestion": fb.get("suggestion", ""), "applied_rules": fb.get("rules", []),
            "tokens": fb.get("tokens_extracted", {}),
            "model": fb.get("_model", "rules"),
            "output": str(output_path)}


def _render_state(state: dict, preset: dict) -> str:
    """用状态 + 新 token 重渲染（不重跑 Brief/Style，保证确定性）。"""
    from . import generators
    return generators.render(state.get("intent", "landing"), state.get("brief", {}),
                             preset, state.get("assets", {}))


def _normalize_blocks(raw_blocks: Any) -> list:
    """Carry a page's sections through without flattening them.

    This used to be `[str(block).strip() for block in ...]`, which is where the
    structure died: a block like `{"id": "s3", "kind": "features", "heading":
    "...", "content": "..."}` arrived downstream as its Python repr string.
    `GenerationBlock` (application.py) is explicitly a container for arbitrary
    JSON and the HTTP layer wraps whatever the client sent, so structured
    blocks are legal at this boundary — the coercion destroyed them.

    Both shapes are accepted, and both are load-bearing:

      * a plain string is the id of a section the renderer already has written
        out. This is what every existing project on disk contains, and there is
        no version field on .foxstate.json and no migration in load_state, so
        dropping string support would silently empty every existing project.
      * a dict is a section with content. Its `id` is what `blocks_of` still
        matches on, so the 34 membership checks across the six renderers keep
        working unchanged.

    Deduplication is on the rendered id, so a page that names the same section
    twice still renders once. Anything that is neither a string nor a dict is
    dropped rather than str()'d into something a renderer will silently ignore.
    """
    if not isinstance(raw_blocks, (list, tuple)):
        return []
    out: list = []
    seen: set = set()
    for block in raw_blocks:
        if isinstance(block, str):
            value = block.strip()
            key = value
        elif isinstance(block, dict):
            value = {k: v for k, v in block.items() if k != "id"} or None
            if value is None:
                continue
            identifier = str(block.get("id") or "").strip()
            if not identifier:
                continue
            # keep the id inside the payload so downstream readers do not have
            # to reach back into the enclosing structure
            value = {"id": identifier, **value}
            key = identifier
        else:
            continue
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(value)
    return out


def _resolve_template_preset(preset_id: str) -> Dict[str, Any]:
    """Resolve a template id to a preset, user templates included.

    This used to be `_tokens.get_preset(preset_id)`, which is a lookup in the
    built-in table with a silent fallback to the default. A user template is
    not in that table, so importing a page as a style preset produced a page in
    the *default* palette — while `render_template_preview`, a few lines away
    in the same file, resolved user templates correctly. The user previewed one
    thing and generated another, and nothing reported it.

    Both paths now come through here so they cannot drift apart again. A user
    template's tokens are merged over the defaults rather than replacing them:
    a page's palette rarely covers every token the generators emit.
    """
    builtin = _tokens.PRESETS.get(preset_id)
    if builtin is not None:
        return {**builtin, "_matched_by": f"builtin:{preset_id}"}

    user = next((item for item in list_templates() if item["id"] == preset_id), None)
    if user is None:
        raise ValueError(f"模板不存在：{preset_id}")
    default = _tokens.get_preset(_tokens.DEFAULT_PRESET)
    return {
        "id": user["id"],
        "name": user["name"],
        "dark": user["dark"],
        "visual_system": user.get("visual_system", "user"),
        "origin": user.get("origin", "用户模板"),
        "tokens": {**default["tokens"], **user.get("tokens", {})},
        "_matched_by": f"user-template:{preset_id}",
    }


def list_templates() -> list:
    """内置 6 风格预设 + 用户模板（~/.htmlninefox/templates/）。"""
    items = []
    for pid, p in _tokens.PRESETS.items():
        items.append({"id": pid, "name": p["name"], "dark": p["dark"],
                      "source": "builtin", "visual_system": p.get("visual_system", "token-default"),
                      "origin": p.get("origin", "Html九尾狐内置"), "tokens": p["tokens"]})
    user_dir = Path.home() / ".htmlninefox" / "templates"
    if user_dir.is_dir():
        for d in sorted(user_dir.iterdir()):
            style_json = d / "style.json"
            if d.is_dir() and style_json.exists():
                try:
                    data = json.loads(style_json.read_text(encoding="utf-8"))
                    items.append({"id": d.name, "name": data.get("name", d.name),
                                  "dark": data.get("dark", False), "source": "user",
                                  "visual_system": data.get("visual_system", "user"),
                                  "origin": data.get("origin", "用户模板"),
                                  "tokens": data.get("tokens", {})})
                except (json.JSONDecodeError, OSError):
                    continue
    return items


def render_template_preview(intent: str, template_id: str | None = None) -> str:
    """Render an in-memory HTML preview without creating a project directory."""
    from . import generators

    if intent not in PREVIEW_INTENTS:
        raise ValueError(f"不支持的预览类型：{intent}")
    preset_id = template_id or _tokens.DEFAULT_PRESET
    if preset_id not in _tokens.PRESETS:
        user_template = next((item for item in list_templates() if item["id"] == preset_id), None)
        if not user_template:
            raise ValueError(f"模板不存在：{preset_id}")
        default = _tokens.get_preset(_tokens.DEFAULT_PRESET)
        preset = {
            "id": user_template["id"],
            "name": user_template["name"],
            "dark": user_template["dark"],
            "tokens": {**default["tokens"], **user_template["tokens"]},
        }
    else:
        base = _tokens.get_preset(preset_id)
        preset = {**base, "tokens": dict(base["tokens"])}
    return generators.render(intent, _PREVIEW_BRIEF, preset,
                             {"composition": {"blocks": [], "selection_mode": "automatic"}})
