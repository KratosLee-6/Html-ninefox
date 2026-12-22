"""Local HTTP interface for the Html九尾狐 Web and PWA clients."""

from __future__ import annotations

import base64
import hashlib
import socket
import json
import mimetypes
import os
import re
import shutil
import sys
import time
import traceback
import copy
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, unquote, urlparse

from .. import __version__, exporting, intake, llm, pipeline, project_memory, revisions, template_gallery
from .. import docx_import, intake_adopt, intake_proposal
from .. import image_assets, pdf_import, pptx_export, pptx_import
from ..experts import copy_expert
from .. import voice_profile
from ..application import (
    ExportError, ExportRequest, ExportResult,
    FeedbackError, FeedbackRequest, FeedbackResult,
    GenerationBlock, GenerationError, GenerationRequest, GenerationResult,
    RestoreError, RestoreRequest, StudioApplication, StudioDependencies,
)
from ..user_gallery import UserGalleryError, UserGalleryStore
from ..playbooks import PlaybookError, PlaybookStore, resolve_apply as resolve_playbook_apply
from .diagnostics import create_diagnostic_bundle
from .inputs import InputError, InputStore
from .jobs import get_job_manager
from .settings import AISettingsStore
from .storage import ProjectStore, StoreError

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_FILES = {
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json; charset=utf-8", "no-cache"),
    "/sw.js": ("sw.js", "application/javascript; charset=utf-8", "no-cache"),
    "/icon.svg": ("icon.svg", "image/svg+xml; charset=utf-8", "public, max-age=86400"),
    "/logo-mark.svg": ("logo-mark.svg", "image/svg+xml; charset=utf-8", "public, max-age=86400"),
    "/logo-horizontal.svg": ("logo-horizontal.svg", "image/svg+xml; charset=utf-8", "public, max-age=86400"),
    "/canvas-engine.js": ("canvas-engine.js", "application/javascript; charset=utf-8", "no-cache"),
    # The shared front-end kernel, extracted from index.html so tests can load
    # it. It must stay in this table: STATIC_FILES is an explicit allowlist,
    # and an unregistered script 404s, which shows up as a blank page rather
    # than as a build or test failure.
    "/fox-core.js": ("fox-core.js", "application/javascript; charset=utf-8", "no-cache"),
    "/interaction-system.js": ("interaction-system.js", "application/javascript; charset=utf-8", "no-cache"),
    "/lifecycle-projects.js": ("lifecycle-projects.js", "application/javascript; charset=utf-8", "no-cache"),
    "/lifecycle-playbooks.js": ("lifecycle-playbooks.js", "application/javascript; charset=utf-8", "no-cache"),
    "/lifecycle-generation.js": ("lifecycle-generation.js", "application/javascript; charset=utf-8", "no-cache"),
    "/lifecycle-revisions.js": ("lifecycle-revisions.js", "application/javascript; charset=utf-8", "no-cache"),
    "/lifecycle-exports.js": ("lifecycle-exports.js", "application/javascript; charset=utf-8", "no-cache"),
    "/lifecycle-intake.js": ("lifecycle-intake.js", "application/javascript; charset=utf-8", "no-cache"),
    "/docx-desk.js": ("docx-desk.js", "application/javascript; charset=utf-8", "no-cache"),
    "/lifecycle-slides.js": ("lifecycle-slides.js", "application/javascript; charset=utf-8", "no-cache"),
    "/lifecycle-liveedit.js": ("lifecycle-liveedit.js", "application/javascript; charset=utf-8", "no-cache"),
    "/motion-system.js": ("motion-system.js", "application/javascript; charset=utf-8", "no-cache"),
    "/motion-lab": ("motion-lab.html", "text/html; charset=utf-8", "no-cache"),
    "/canvas-productivity.js": ("canvas-productivity.js", "application/javascript; charset=utf-8", "no-cache"),
    "/workbench-features.js": ("workbench-features.js", "application/javascript; charset=utf-8", "no-cache"),
    "/workbench-ui.js": ("workbench-ui.js", "application/javascript; charset=utf-8", "no-cache"),
    "/workbench-system.css": ("workbench-system.css", "text/css; charset=utf-8", "no-cache"),
}
APP_CAPABILITIES = {
    "api_version": "v1",
    "clients": {
        "web": "ready",
        "pwa": "ready",
        "windows": "beta",
        "linux": "beta",
        "macos": "beta",
        "ios": "planned",
        "android": "later",
        "wechat_mini_program": "later",
    },
    "features": [
        "generate", "analyze", "feedback", "projects", "project_crud",
        "workspace_recovery", "jobs", "diagnostics", "templates", "template_preview", "template_gallery",
        "page_extraction", "private_template_import", "template_usage_learning",
        "canvas_history", "canvas_multiselect", "canvas_grouping", "canvas_locking",
        "canvas_minimap", "canvas_command_palette", "interaction_system",
        "input_attachments", "ai_settings", "alliance",
        "export_center", "export_pdf", "export_png",
        "recipe_run", "recipe_partial_rerun", "project_memory", "adoption_signal",
        "revision_diff", "revision_history", "revision_labels", "revision_restore",
        "playbooks", "playbook_capture", "playbook_apply",
    ],
    "schemas": {"canvas": 1},
    "offline": {"workspace": True, "generation": False},
}

_OUTPUT_ROOT = Path.home() / "htmlninefox-output"


def _validated_workflow(value) -> str | None:
    """工作流剧本覆盖（0.9.4 拼装层）：空 = 不走剧本；给了必须在六条内。"""
    workflow = str(value or "").strip()
    if not workflow:
        return None
    from htmlninefox.workflow_presets import get_workflow
    if get_workflow(workflow) is None:
        raise StoreError("workflow_invalid",
                         f"未知工作流剧本：{workflow}", 400)
    return workflow


def _is_site_brief(prompt: str) -> bool:
    """站点类 brief 识别（0.9.7 多页站点）：官网/站点/整站/多页/网站。"""
    from htmlninefox.sites import is_site_brief
    return is_site_brief(prompt)


def _validated_tone(value) -> str | None:
    """调性覆盖（0.9.1 风格轴）：空 = 交给分析；给了必须在词表内。"""
    tone = str(value or "").strip()
    if not tone:
        return None
    from htmlninefox.generators._tokens import TONE_VOCABULARY
    if tone not in TONE_VOCABULARY:
        raise StoreError(
            "tone_invalid",
            f"未知调性：{tone}（可选：{'/'.join(TONE_VOCABULARY)}）", 400)
    return tone
MAX_REQUEST_BYTES = 36 * 1024 * 1024

_REVISION_ERROR_STATUSES = {
    "revision_forbidden": 403,
    "revision_invalid": 400,
    "revision_not_found": 404,
    "revision_too_large": 413,
    "revision_encoding_invalid": 422,
    "project_state_invalid": 409,
    "revision_conflict": 409,
    "revision_already_current": 409,
    "revision_state_missing": 409,
    "project_busy": 409,
}

from .intake_service import INTAKE_RATE_LIMITER as _INTAKE_RATE_LIMITER  # noqa: E402
from .intake_service import IntakeService  # noqa: E402
from .. import paraphrase as _paraphrase  # noqa: E402

# reference 正文的改写运输层（v0.7.7）。闭包内部失败归一为 None，未配置
# LLM 时拆块回落 structure_only；真链脚本与测试通过替换此全局注入假改写器。
_PARAPHRASE_REWRITER = _paraphrase.make_llm_rewriter(llm.router)


_SERVER_PORT = 8620   # lan-preview 用：工作台实际监听端口（serve 时写入）


class WorkbenchHTTPServer(ThreadingHTTPServer):
    """本地工作台服务：浏览器打开首页会并发拉几十个静态资源，默认监听队列 5 偏浅。"""
    request_queue_size = 128
    daemon_threads = True


def serve(host: str = "127.0.0.1", port: int = 8620, output: str | None = None) -> None:
    global _OUTPUT_ROOT, _SERVER_PORT
    if output:
        _OUTPUT_ROOT = Path(output).expanduser().resolve()
    _OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    _SERVER_PORT = port

    console = _console()
    server = WorkbenchHTTPServer((host, port), _Handler)
    console.print(f"[bold cyan]🦊 Html九尾狐 工作台[/bold cyan] v{__version__}")
    console.print(f"  地址: [cyan underline]http://{host}:{port}[/cyan underline]")
    console.print(f"  产物: [dim]{_OUTPUT_ROOT}[/dim]   Ctrl+C 退出")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        console.print("\n[yellow]已停止[/yellow]")
    finally:
        server.server_close()


def _console():
    try:
        from rich.console import Console
        return Console()
    except ImportError:  # pragma: no cover
        class _P:
            def print(self, msg):
                import re
                print(re.sub(r"\[/?[a-z _]+\]", "", msg))
        return _P()


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    @property
    def request_id(self) -> str:
        if not hasattr(self, "_request_id"):
            self._request_id = uuid.uuid4().hex[:12]
        return self._request_id

    def _store(self) -> ProjectStore:
        return ProjectStore(_OUTPUT_ROOT)

    def _inputs(self) -> InputStore:
        return InputStore(_OUTPUT_ROOT)

    def _user_gallery(self) -> UserGalleryStore:
        return UserGalleryStore(_OUTPUT_ROOT / ".library" / "gallery")

    def _playbooks(self) -> PlaybookStore:
        return PlaybookStore(_OUTPUT_ROOT / ".library" / "playbooks")

    def _intake_service(self) -> IntakeService:
        # P1-7：intake 编排收敛到 IntakeService，handler 只剩解析与错误映射。
        # v0.7.7：rewriter = reference 正文的 LLM 改写运输层；未配置 LLM 时
        # 闭包内部失败归一为 None，拆块回落 structure_only（离线可用不变）。
        # 模块级间接引用供真链脚本与测试注入假改写器。
        return IntakeService(output_root=_OUTPUT_ROOT,
                             gallery=self._user_gallery(),
                             rewriter=_PARAPHRASE_REWRITER)

    def _intake_candidates(self) -> intake.CandidateStore:
        return self._intake_service().candidates()

    def _intake_components(self) -> intake.ComponentStore:
        return self._intake_service().components()

    def _intake_motion(self) -> intake.MotionStore:
        return self._intake_service().motion()

    def _intake_style_presets(self) -> intake.StylePresetStore:
        return self._intake_service().style_presets()

    def _api_intake_fetch(self, body: dict) -> dict:
        return self._intake_service().fetch(body)

    def _api_intake_fetch_batch(self, body: dict) -> dict:
        return self._intake_service().fetch_batch(body)

    def _api_intake_zip(self, body: dict) -> dict:
        return self._intake_service().import_zip(body)

    @staticmethod
    def _docx_upload(body: dict) -> bytes:
        """The upload is base64 JSON, like the ZIP import — no multipart parser."""
        payload = str(body.get("docx_base64") or "").strip()
        if not payload:
            raise StoreError("docx_upload_required", "请选择一份 .docx 文件", 400)
        try:
            data = base64.b64decode(payload, validate=True)
        except (ValueError, TypeError) as exc:
            raise StoreError("docx_upload_invalid", "Word 文件不是合法 Base64", 400) from exc
        if not data:
            raise StoreError("docx_upload_required", "请选择一份 .docx 文件", 400)
        return data

    def _attach_slot_images(self, body: dict, proposal) -> tuple[list[dict], dict]:
        """图片位挂真实资产（v0.8.4）：slot_images = {槽位名: base64}。

        每张附图：inspect 得检查摘要 → InputStore 入库为输入附件 → 参与
        本次生成。槽位名对不上计划位的附图照样入库，不静默丢弃。
        返回 (附件回显列表, {槽位: 检查摘要})。
        """
        slot_images = body.get("slot_images")
        if not isinstance(slot_images, dict) or not slot_images:
            return [], {}
        plan = {item.slot: item for item in proposal.image_plan}
        attachments: list[dict] = []
        assets_by_slot: dict[str, dict] = {}
        for slot, encoded in slot_images.items():
            try:
                raw = base64.b64decode(str(encoded), validate=True)
                inspection = image_assets.inspect_image(raw)
            except image_assets.ImageAssetError as exc:
                raise StoreError("image_asset_invalid", f"图片位 {slot}：{exc}", 400) from exc
            except (ValueError, TypeError) as exc:
                raise StoreError("image_upload_invalid", f"图片位 {slot}：{exc}", 400) from exc
            stored = self._inputs().save({
                "name": f"slot-{slot}.{inspection['format']}",
                "mime": f"image/{inspection['format']}",
                "data_base64": str(encoded),
            })
            if slot in plan:
                assets_by_slot[slot] = inspection
            attachments.append({"slot": slot, "input_id": stored["id"], **inspection})
        return attachments, assets_by_slot

    def _docx_outline(self, body: dict):
        data = self._docx_upload(body)
        try:
            return docx_import.parse_docx(data)
        except docx_import.DocxIntakeError as exc:
            raise StoreError("docx_unreadable", str(exc), 400) from exc

    def _api_intake_docx(self, body: dict) -> dict:
        """Parse an uploaded .docx and return the proposal a person reviews."""
        outline = self._docx_outline(body)
        proposal = intake_proposal.propose(outline)
        return {
            "ok": True,
            "source": outline.as_dict()["source"],
            "counts": outline.counts,
            "evidence_complete": outline.evidence_complete,
            "limitations": list(dict.fromkeys((*outline.limitations, *proposal.limitations))),
            "proposal": proposal.as_dict(),
        }

    def _api_intake_docx_adopt(self, body: dict) -> dict:
        """Render the reviewed proposal through the existing generation use case."""
        outline = self._docx_outline(body)
        base = intake_proposal.propose(outline)
        try:
            proposal = intake_adopt.apply_overrides(base, body.get("proposal"))
        except ValueError as exc:
            raise StoreError("docx_proposal_invalid", str(exc), 400) from exc
        attachments, assets_by_slot = self._attach_slot_images(body, proposal)
        sections, notes = intake_adopt.sections_from_outline(outline)
        payload = self._generation_result({
            "prompt": proposal.copy.get("headline") or outline.source.title or "Word 导入",
            "intent": proposal.intent,
            "template": proposal.preset_id,
            "blocks": sections,
            "content": {
                "brand": "",
                "headline": proposal.copy.get("headline", ""),
                "hero_sub": proposal.copy.get("summary", ""),
                "summary": proposal.copy.get("summary", ""),
            },
            "quiet_llm": True,
            "selection_mode": "docx",
            "inputs": [a["input_id"] for a in attachments],
        })
        payload["limitations"] = list(dict.fromkeys(
            (*outline.limitations, *proposal.limitations, *notes)))
        payload["docx"] = {"title": outline.source.title, "sections": len(sections),
                           "counts": outline.counts}
        payload["slot_attachments"] = attachments
        payload["proposal"] = {"image_plan": [
            dict(item.as_dict(),
                 **({"asset": assets_by_slot[item.slot]} if item.slot in assets_by_slot else {}))
            for item in proposal.image_plan]}
        return payload

    @staticmethod
    def _pptx_upload(body: dict) -> bytes:
        """Same base64-JSON transport as the DOCX desk — no multipart parser."""
        payload = str(body.get("pptx_base64") or "").strip()
        if not payload:
            raise StoreError("pptx_upload_required", "请选择一份 .pptx 文件", 400)
        try:
            data = base64.b64decode(payload, validate=True)
        except (ValueError, TypeError) as exc:
            raise StoreError("pptx_upload_invalid", "PPT 文件不是合法 Base64", 400) from exc
        if not data:
            raise StoreError("pptx_upload_required", "请选择一份 .pptx 文件", 400)
        return data

    def _pptx_outline(self, body: dict):
        data = self._pptx_upload(body)
        try:
            return pptx_import.parse_pptx(data)
        except pptx_import.PptxIntakeError as exc:
            raise StoreError("pptx_unreadable", str(exc), 400) from exc

    def _api_intake_pptx(self, body: dict) -> dict:
        """Parse an uploaded .pptx and return the proposal a person reviews.

        The proposal layer consumes the shared `intake_outline` contract, so a
        deck is proposed exactly the way a document is — no PPTX branch here.
        """
        outline = self._pptx_outline(body)
        proposal = intake_proposal.propose(outline)
        return {
            "ok": True,
            "source": outline.as_dict()["source"],
            "counts": outline.counts,
            "evidence_complete": outline.evidence_complete,
            "limitations": list(dict.fromkeys((*outline.limitations, *proposal.limitations))),
            "proposal": proposal.as_dict(),
        }

    @staticmethod
    def _pdf_upload(body: dict) -> bytes:
        """Same base64-JSON transport as the DOCX/PPTX desks."""
        payload = str(body.get("pdf_base64") or "").strip()
        if not payload:
            raise StoreError("pdf_upload_required", "请选择一份 .pdf 文件", 400)
        try:
            data = base64.b64decode(payload, validate=True)
        except (ValueError, TypeError) as exc:
            raise StoreError("pdf_upload_invalid", "PDF 文件不是合法 Base64", 400) from exc
        if not data:
            raise StoreError("pdf_upload_required", "请选择一份 .pdf 文件", 400)
        return data

    def _pdf_outline(self, body: dict):
        data = self._pdf_upload(body)
        try:
            return pdf_import.parse_pdf(data)
        except pdf_import.PdfIntakeError as exc:
            raise StoreError("pdf_unreadable", str(exc), 400) from exc

    def _api_intake_pdf(self, body: dict) -> dict:
        """Parse an uploaded .pdf and return the proposal a person reviews."""
        outline = self._pdf_outline(body)
        proposal = intake_proposal.propose(outline)
        return {
            "ok": True,
            "source": outline.as_dict()["source"],
            "counts": outline.counts,
            "evidence_complete": outline.evidence_complete,
            "limitations": list(dict.fromkeys((*outline.limitations, *proposal.limitations))),
            "proposal": proposal.as_dict(),
        }

    def _api_intake_pdf_adopt(self, body: dict) -> dict:
        """Render the reviewed PDF proposal through the existing generation use case."""
        outline = self._pdf_outline(body)
        base = intake_proposal.propose(outline)
        try:
            proposal = intake_adopt.apply_overrides(base, body.get("proposal"))
        except ValueError as exc:
            raise StoreError("pdf_proposal_invalid", str(exc), 400) from exc
        attachments, assets_by_slot = self._attach_slot_images(body, proposal)
        sections, notes = intake_adopt.sections_from_outline(outline)
        payload = self._generation_result({
            "prompt": proposal.copy.get("headline") or outline.source.title or "PDF 导入",
            "intent": proposal.intent,
            "template": proposal.preset_id,
            "blocks": sections,
            "content": {
                "brand": "",
                "headline": proposal.copy.get("headline", ""),
                "hero_sub": proposal.copy.get("summary", ""),
                "summary": proposal.copy.get("summary", ""),
            },
            "quiet_llm": True,
            "selection_mode": "pdf",
            "inputs": [a["input_id"] for a in attachments],
        })
        payload["limitations"] = list(dict.fromkeys(
            (*outline.limitations, *proposal.limitations, *notes)))
        payload["pdf"] = {"title": outline.source.title, "sections": len(sections),
                          "counts": outline.counts}
        payload["slot_attachments"] = attachments
        payload["proposal"] = {"image_plan": [
            dict(item.as_dict(),
                 **({"asset": assets_by_slot[item.slot]} if item.slot in assets_by_slot else {}))
            for item in proposal.image_plan]}
        return payload

    def _api_intake_pptx_adopt(self, body: dict) -> dict:
        """Render the reviewed deck proposal through the existing generation use case."""
        outline = self._pptx_outline(body)
        base = intake_proposal.propose(outline)
        try:
            proposal = intake_adopt.apply_overrides(base, body.get("proposal"))
        except ValueError as exc:
            raise StoreError("pptx_proposal_invalid", str(exc), 400) from exc
        attachments, assets_by_slot = self._attach_slot_images(body, proposal)
        sections, notes = intake_adopt.sections_from_outline(outline)
        payload = self._generation_result({
            "prompt": proposal.copy.get("headline") or outline.source.title or "PPT 导入",
            "intent": proposal.intent,
            "template": proposal.preset_id,
            "blocks": sections,
            "content": {
                "brand": "",
                "headline": proposal.copy.get("headline", ""),
                "hero_sub": proposal.copy.get("summary", ""),
                "summary": proposal.copy.get("summary", ""),
            },
            "quiet_llm": True,
            "selection_mode": "pptx",
            "inputs": [a["input_id"] for a in attachments],
        })
        payload["limitations"] = list(dict.fromkeys(
            (*outline.limitations, *proposal.limitations, *notes)))
        payload["pptx"] = {"title": outline.source.title, "sections": len(sections),
                           "counts": outline.counts}
        payload["slot_attachments"] = attachments
        payload["proposal"] = {"image_plan": [
            dict(item.as_dict(),
                 **({"asset": assets_by_slot[item.slot]} if item.slot in assets_by_slot else {}))
            for item in proposal.image_plan]}
        return payload

    def _api_intake_decide(self, candidate_id: str, action: str) -> dict:
        return self._intake_service().decide(candidate_id, action)

    def _api_intake_motion_import(self, body: dict) -> dict:
        return self._intake_service().motion_import(body)

    def _intake_stats(self) -> dict:
        return self._intake_service().stats()

    def _api_intake_components_import(self, body: dict) -> dict:
        return self._intake_service().components_import(body)

    def _api_intake_style_preset_create(self, body: dict) -> dict:
        return self._intake_service().style_preset_create(body)

    def _api_intake_page_blocks(self, body: dict) -> dict:
        return self._intake_service().page_blocks(body)

    def _api_intake_ai_analyze(self, body: dict) -> dict:
        candidate_id = str(body.get("candidate_id") or "")
        candidate = self._intake_candidates().get(candidate_id)
        if not self._activate_ai():
            raise StoreError("ai_not_configured", "请先在 AI 模型配置中启用并保存密钥", 400)
        prompt = intake.build_analysis_prompt(candidate)
        try:
            result = llm.router.call(prompt=prompt, agent="brief_expert",
                                     task="intake_analysis", system=intake.ANALYSIS_SYSTEM_PROMPT,
                                     temperature=0.3, max_tokens=600)
        except Exception as exc:
            raise StoreError("intake_analysis_failed", f"AI 分析失败：{exc}", 502) from exc
        analysis = intake.parse_analysis(result.text)
        candidate = intake.apply_analysis(candidate, analysis)
        candidate = self._intake_candidates().save(candidate, {"body": self._intake_candidates().body(candidate_id)})
        return {"ok": True, "candidate": candidate, "model": result.model}

    def _api_intake_batch(self, body: dict) -> dict:
        action = str(body.get("action") or "")
        ids = body.get("ids") if isinstance(body.get("ids"), list) else []
        if action not in {"approve", "reject"}:
            raise StoreError("intake_status_invalid", "action 只允许 approve/reject", 400)
        if not ids:
            raise StoreError("intake_candidate_invalid", "ids 不能为空", 400)
        results: list[dict] = []
        for candidate_id in ids[:24]:
            try:
                outcome = self._api_intake_decide(str(candidate_id), action)
                results.append({"id": str(candidate_id), "ok": True,
                                "gallery_item": outcome.get("gallery_item")})
            except (StoreError, intake.IntakeError) as error:
                results.append({"id": str(candidate_id), "ok": False,
                                "error": getattr(error, "message", str(error))})
        return {"ok": True, "action": action, "results": results}

    def _ai_settings(self) -> AISettingsStore:
        return AISettingsStore(_OUTPUT_ROOT)

    def _memory(self) -> project_memory.ProjectMemoryStore:
        return project_memory.ProjectMemoryStore(_OUTPUT_ROOT)

    def _voice(self) -> voice_profile.VoiceProfileStore:
        return voice_profile.VoiceProfileStore(_OUTPUT_ROOT)

    def _memory_recommendation(self, prompt: str, body: dict) -> dict:
        return self._studio().recommend_memory(prompt, self._generation_request(body))

    def _activate_ai(self) -> bool:
        return self._studio().activate_ai()


    def _prompt_and_inputs(self, body: dict) -> tuple[str, list[dict]]:
        prompt = (body.get("prompt") or "").strip()
        input_ids = body.get("inputs") if isinstance(body.get("inputs"), list) else []
        items = self._inputs().describe([str(item) for item in input_ids])
        if not prompt and items:
            prompt = "请根据用户上传的附件生成合适的 HTML 作品"
        return prompt + InputStore.prompt_context(items), items

    def _jobs(self):
        return get_job_manager(_OUTPUT_ROOT)

    def _json(self, data: dict, status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Request-ID", self.request_id)
        self.end_headers()
        self.wfile.write(body)

    def _error(self, error: StoreError):
        return self._json({
            "ok": False,
            "error": {
                "code": error.code,
                "message": error.message,
                "details": error.details,
            },
            "request_id": self.request_id,
        }, error.status)

    def _file(self, path: Path, mime: str, cache_control: str = "no-store",
              headers: dict[str, str] | None = None):
        if not path.is_file():
            raise StoreError("not_found", "资源不存在", 404)
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Request-ID", self.request_id)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _html(self, html: str, cache_control: str = "no-store",
              headers: dict[str, str] | None = None):
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Request-ID", self.request_id)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        if length > MAX_REQUEST_BYTES:
            raise StoreError("request_too_large", "请求体不能超过 36MB", 413)
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise StoreError("invalid_json", "请求体不是合法 JSON", 400) from exc
        if not isinstance(payload, dict):
            raise StoreError("invalid_json", "请求体必须是 JSON object", 400)
        return payload

    def _run(self, action: Callable[[], None]):
        try:
            return action()
        except StoreError as error:
            return self._error(error)
        except intake.IntakeError as error:
            return self._error(StoreError(error.code, error.message, error.status))
        except revisions.RevisionError as error:
            return self._error(StoreError(error.code, str(error), error.status))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            return self._error(StoreError("internal_error", "服务内部错误", 500,
                                          {"request_id": self.request_id}))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)
        return self._run(lambda: self._get(path, query))

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        return self._run(lambda: self._post(path, self._body()))

    def do_PUT(self):
        path = unquote(urlparse(self.path).path)
        return self._run(lambda: self._put(path, self._body()))

    def do_PATCH(self):
        path = unquote(urlparse(self.path).path)
        return self._run(lambda: self._patch(path, self._body()))

    def do_DELETE(self):
        path = unquote(urlparse(self.path).path)
        return self._run(lambda: self._delete(path))

    def _get(self, path: str, query: dict[str, list[str]] | None = None):
        query = query or {}
        if path == "/":
            return self._file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
        if path == "/classic":
            return self._file(STATIC_DIR / "classic.html", "text/html; charset=utf-8")
        if path in STATIC_FILES:
            filename, mime, cache_control = STATIC_FILES[path]
            headers = {"Service-Worker-Allowed": "/"} if path == "/sw.js" else None
            return self._file(STATIC_DIR / filename, mime, cache_control, headers)
        if path == "/api/health":
            return self._json({"ok": True, "version": __version__, "api_version": "v1",
                               "output_root": str(_OUTPUT_ROOT),
                               "distribution": os.getenv("HTMLNINEFOX_DISTRIBUTION", "python")})
        if path == "/api/capabilities":
            return self._json(APP_CAPABILITIES)
        if path == "/api/lan-preview":
            ips: set[str] = set()
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                probe.connect(("10.255.255.255", 1))
                ips.add(probe.getsockname()[0])
            except OSError:
                pass
            finally:
                probe.close()
            try:
                for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                    ip = info[4][0]
                    if not ip.startswith("127."):
                        ips.add(ip)
            except OSError:
                pass
            listen_port = self.server.server_address[1]  # 真实监听端口，任何创建方式都对
            urls = [f"http://{ip}:{listen_port}" for ip in sorted(ips)]
            qr_svg = None
            if urls:
                try:
                    import io as _io
                    import segno
                    buf = _io.BytesIO()
                    segno.make(urls[0], error="m").save(buf, kind="svg", scale=5, border=2)
                    qr_svg = buf.getvalue().decode()
                except ImportError:
                    qr_svg = None   # 无 segno：降级为纯地址文本，不静默装包
            return self._json({"ok": True, "urls": urls, "qr_svg": qr_svg,
                               "warning": "本地服务无鉴权，二维码仅限可信局域网使用"})
        if path == "/api/exports/capabilities":
            return self._json({"ok": True, **exporting.runtime_capabilities()})
        if path == "/api/templates":
            return self._json({"items": pipeline.list_templates()})
        if path == "/api/gallery":
            return self._json({"items": template_gallery.list_gallery(self._user_gallery().root)})
        if path == "/api/playbooks":
            return self._json({"ok": True, "items": self._playbooks().list()})
        if path.startswith("/api/playbooks/") and "/" not in path[len("/api/playbooks/"):]:
            playbook_id = path[len("/api/playbooks/"):]
            try:
                item = self._playbooks().get(playbook_id)
            except PlaybookError as error:
                raise StoreError(error.code, error.message, error.status) from error
            return self._json({"ok": True, "item": item})
        if path == "/api/intake/motion":
            return self._json({"ok": True, "motions": self._intake_motion().list()})
        if path == "/api/intake/stats":
            return self._json({"ok": True, "stats": self._intake_stats()})
        if path == "/api/intake/components":
            return self._json({"ok": True, "components": self._intake_components().list()})
        if path.startswith("/api/projects/") and path.endswith("/slides"):
            name = path[len("/api/projects/"):-len("/slides")]
            project = self._store().resolve_project(name)
            html_path = project / "output.html"
            if not html_path.is_file():
                raise StoreError("not_found", "该产物缺少 output.html，无法编辑幻灯片", 404)
            slides = pptx_export.iter_slide_texts(
                html_path.read_text(encoding="utf-8", errors="replace"))
            state = revisions.load_state(project)
            return self._json({"ok": True, "slides": slides,
                               "revision": state.get("revision", 0)})
        if path.startswith("/api/projects/") and path.endswith("/recipe-run"):
            # 配方时间线（0.9.1 后半）：五段流水线的每段状态 + AI 参与徽章
            # （recipe-run.json 已带 model/fallback_used——数据一直都在）
            name = path[len("/api/projects/"):-len("/recipe-run")]
            project = self._store().resolve_project(name)
            run_path = project / "recipe-run.json"
            if not run_path.is_file():
                raise StoreError("not_found", "该产物没有配方记录", 404)
            run = json.loads(run_path.read_text(encoding="utf-8", errors="replace"))
            stages = [{"id": stage.get("id"), "label": stage.get("label"),
                       "label_en": stage.get("label_en"),
                       "status": stage.get("status"),
                       "duration_ms": stage.get("duration_ms"),
                       "model": stage.get("model"),
                       "fallback_used": bool(stage.get("fallback_used")),
                       # 0.9.5 巡检修复：compose 段的剧本/预设/路由留痕就在
                       # output_summary 里——字段白名单漏掉它，UI 时间线永远
                       # 看不到「哪条剧本」
                       "output_summary": stage.get("output_summary") or {}}
                      for stage in run.get("stages", [])]
            return self._json({"ok": True, "stages": stages,
                               "status": run.get("status"),
                               "duration_ms": run.get("duration_ms")})
        if path.startswith("/api/projects/") and path.endswith("/text-nodes"):
            name = path[len("/api/projects/"):-len("/text-nodes")]
            project = self._store().resolve_project(name)
            html_path = project / "output.html"
            if not html_path.is_file():
                raise StoreError("not_found", "该产物缺少 output.html，无法点选编辑", 404)
            nodes = pptx_export.iter_text_nodes(
                html_path.read_text(encoding="utf-8", errors="replace"))
            state = revisions.load_state(project)
            return self._json({"ok": True, "nodes": nodes,
                               "revision": state.get("revision", 0)})
        if path == "/api/intake/style-presets":
            return self._json({"ok": True, "presets": self._intake_style_presets().list()})
        if path == "/api/intake/sources":
            return self._json({"ok": True, "sources": intake.load_sources(
                extra_dir=Path.home() / ".htmlninefox" / "sources")})
        if path == "/api/intake/candidates":
            status = (query.get("status") or ["pending"])[0]
            source = (query.get("source") or [""])[0]
            candidates = self._intake_candidates().list(status if status != "all" else None)
            if source:
                candidates = [item for item in candidates if item.get("source") == source]
            return self._json({"ok": True, "candidates": candidates,
                               "sources": intake.load_sources(
                                   extra_dir=Path.home() / ".htmlninefox" / "sources")})
        if path.startswith("/api/intake/candidates/") and path.endswith("/preview"):
            candidate_id = path[len("/api/intake/candidates/"):-len("/preview")]
            body_bytes = self._intake_candidates().body(candidate_id)
            content = body_bytes.decode("utf-8", errors="replace")
            # The iframe is embedded with sandbox="" (no allow-scripts) and this
            # CSP keeps candidate scripts from ever running in the workbench.
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'unsafe-inline'; img-src data:")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content.encode("utf-8"))
            return
        if path == "/api/gallery-preview":
            item_id = (query.get("id") or [""])[0]
            page_id = (query.get("page") or [None])[0]
            try:
                item = template_gallery.get_gallery_item(item_id, self._user_gallery().root)
                html = template_gallery.render_gallery_preview(
                    item_id, page_id, self._user_gallery().root)
            except ValueError as exc:
                raise StoreError("gallery_preview_invalid", str(exc), 400) from exc
            headers = None
            if item.get("source") == "user":
                headers = {
                    "Content-Security-Policy": (
                        "default-src 'self' data: blob: https: http:; "
                        "script-src 'self' 'unsafe-inline' data: blob: https: http:; "
                        "style-src 'self' 'unsafe-inline' data: blob: https: http:; "
                        "connect-src 'none'; object-src 'none'; form-action 'none'; "
                        "frame-ancestors 'self'; sandbox allow-scripts"
                    ),
                    "X-Content-Type-Options": "nosniff",
                }
            return self._html(html, "private, max-age=300", headers)
        if path.startswith("/api/gallery-assets/"):
            relative = path[len("/api/gallery-assets/"):]
            item_id, separator, asset_path = relative.partition("/")
            if not separator:
                raise StoreError("gallery_asset_invalid", "模板资源路径无效", 400)
            try:
                target = self._user_gallery().resolve_file(item_id, asset_path)
            except UserGalleryError as exc:
                raise StoreError("gallery_asset_invalid", str(exc), 404) from exc
            mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            return self._file(target, mime, "private, max-age=300")
        if path == "/api/settings/ai":
            return self._json({"ok": True, "settings": self._ai_settings().public()})
        if path == "/api/memory":
            return self._json({"ok": True, "memory": self._memory().read()})
        if path == "/api/voice-profile":
            return self._json({"ok": True, "profile": self._voice().read()})
        if path == "/api/template-preview":
            intent = (query.get("intent") or ["landing"])[0]
            template_id = (query.get("template") or [None])[0]
            try:
                html = pipeline.render_template_preview(intent, template_id)
            except ValueError as exc:
                raise StoreError("template_preview_invalid", str(exc), 400) from exc
            return self._html(html, "private, max-age=300")
        if path == "/api/alliance":
            from ..alliance.router import AllianceRouter
            return self._json({"items": AllianceRouter().list_available_skills()})
        if path == "/api/workflows":
            from ..workflow_presets import list_workflows
            return self._json({"ok": True, "workflows": list_workflows()})
        if path.startswith("/api/workflows/"):
            from ..workflow_presets import get_workflow
            workflow = get_workflow(path[len("/api/workflows/"):])
            if not workflow:
                raise StoreError("not_found", "未知工作流", 404)
            return self._json({"ok": True, "workflow": workflow})
        if path == "/api/projects":
            return self._json({"items": self._store().list_projects()})
        if path == "/api/jobs":
            return self._json({"items": self._jobs().list()})
        if path.startswith("/api/jobs/"):
            return self._json(self._jobs().get(path[len("/api/jobs/"):]))
        if path == "/api/workspace":
            return self._json(self._store().load_workspace())
        if path.startswith("/api/projects/") and path.endswith("/revisions"):
            name = path[len("/api/projects/"):-len("/revisions")]
            return self._json(self._store().revision_history(name))
        if path.startswith("/api/projects/") and path.endswith("/diff"):
            name = path[len("/api/projects/"):-len("/diff")]
            def revision_param(key: str) -> int | None:
                raw = (query.get(key) or [None])[0]
                if raw in {None, ""}:
                    return None
                try:
                    value = int(raw)
                except ValueError as exc:
                    raise StoreError("revision_invalid", f"{key} 版本必须是整数", 400) from exc
                if value < 0:
                    raise StoreError("revision_invalid", f"{key} 版本不能小于 0", 400)
                return value
            return self._json(self._store().compare_revisions(
                name, revision_param("from"), revision_param("to")))
        if path.startswith("/api/projects/"):
            return self._json(self._store().get_project(path[len("/api/projects/"):]))
        if path.startswith("/output/"):
            relative = Path(path[len("/output/"):])
            target = (_OUTPUT_ROOT / relative).resolve()
            try:
                target.relative_to(_OUTPUT_ROOT.resolve())
            except ValueError as exc:
                raise StoreError("output_forbidden", "禁止访问工作目录外文件", 403) from exc
            mime = (
                "text/html; charset=utf-8" if target.suffix == ".html" else
                "application/json; charset=utf-8" if target.suffix == ".json" else
                "application/zip" if target.suffix == ".zip" else
                mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            )
            headers = None
            if (query.get("download") or [""])[0] == "1":
                safe_filename = target.name.replace('"', "")
                headers = {"Content-Disposition": f'attachment; filename="{safe_filename}"'}
            return self._file(target, mime, headers=headers)
        raise StoreError("not_found", "接口不存在", 404)

    def _post(self, path: str, body: dict):
        if path == "/api/generate":
            return self._api_generate(body)
        if path == "/api/analyze":
            return self._api_analyze(body)
        if path == "/api/polish-slots":
            return self._api_polish_slots(body)
        if path == "/api/voice-profile/learn":
            samples = body.get("samples") if isinstance(body.get("samples"), list) else []
            texts = [str(x) for x in samples if str(x).strip()]
            if not texts:
                raise StoreError("voice_learn_empty",
                                 "至少需要一段你亲手写的文本（≥2 处相似表达才会入档）", 400)
            return self._json({"ok": True,
                               "profile": self._voice().learn(texts),
                               "learned_from": len(texts)})
        if path == "/api/voice-profile/edit":
            kind = str(body.get("kind") or "")
            term = str(body.get("term") or "")
            try:
                return self._json({"ok": True,
                                   "profile": self._voice().edit(kind, term, body)})
            except ValueError as error:
                raise StoreError("voice_entry_invalid", str(error), 400) from error
        if path == "/api/voice-profile/remove":
            kind = str(body.get("kind") or "")
            term = str(body.get("term") or "")
            return self._json({"ok": True,
                               "profile": self._voice().remove(kind, term)})
        if path == "/api/voice-profile/clear":
            return self._json({"ok": True, "profile": self._voice().clear()})
        if path == "/api/feedback":
            return self._api_feedback(body)
        if path == "/api/inputs":
            try:
                item = self._inputs().save(body)
            except InputError as exc:
                raise StoreError("input_invalid", str(exc), 400) from exc
            return self._json({"ok": True, "input": item}, 201)
        if path == "/api/gallery/import":
            try:
                item = self._user_gallery().import_files(
                    body.get("files") if isinstance(body.get("files"), list) else [],
                    name=str(body.get("name") or ""), entry=str(body.get("entry") or ""),
                    tags=body.get("tags") if isinstance(body.get("tags"), list) else [],
                )
            except UserGalleryError as exc:
                raise StoreError("gallery_import_invalid", str(exc), 400) from exc
            return self._json({"ok": True, "item": item}, 201)
        if path == "/api/playbooks":
            project_name = body.get("project") or body.get("project_name")
            try:
                if project_name:
                    project = self._store().resolve_project(str(project_name))
                    item = self._playbooks().capture(
                        project, name=body.get("name") or None,
                        description=body.get("description") or "",
                        tags=body.get("tags") or [],
                    )
                else:
                    item = self._playbooks().create(body)
            except PlaybookError as error:
                raise StoreError(error.code, error.message, error.status) from error
            return self._json({"ok": True, "item": item}, 201)
        if path.startswith("/api/playbooks/") and path.endswith("/apply"):
            playbook_id = path[len("/api/playbooks/"):-len("/apply")]
            try:
                self._playbooks().get(playbook_id)
            except PlaybookError as error:
                raise StoreError(error.code, error.message, error.status) from error
            payload = dict(body)
            payload["playbook_id"] = playbook_id
            return self._json(self._generation_result(payload))
        if path == "/api/settings/ai/test":
            if not self._activate_ai():
                raise StoreError("ai_not_configured", "请先启用并保存 AI 模型配置", 400)
            try:
                result = llm.router.call("只回复 OK", agent="brief_expert", task="settings_test",
                                         use_cache=False, temperature=0, max_tokens=16)
            except Exception as exc:  # noqa: BLE001
                raise StoreError("ai_connection_failed", str(exc), 502) from exc
            return self._json({"ok": True, "model": result.model, "reply": result.text[:120]})
        if path == "/api/jobs":
            return self._api_submit_job(body)
        if path == "/api/exports/analyze":
            project_name = str(body.get("project_name") or "").strip()
            if not project_name:
                raise StoreError("export_project_required", "请选择需要导出的项目", 400)
            return self._json({"ok": True, "manifest": exporting.analyze_project(_OUTPUT_ROOT, project_name)})
        if path == "/api/exports/bundle":
            project_name = str(body.get("project_name") or "").strip()
            if not project_name:
                raise StoreError("export_project_required", "请选择需要导出的项目", 400)
            project = self._store().get_project(project_name)
            intent = project.get("intent", "landing")
            formats = ["pdf"]
            if intent == "deck":
                formats.append("pptx")
            elif intent in ("doc", "archdoc"):
                formats.append("docx")
            job = self._jobs().submit(
                "bundle",
                lambda: self._export_bundle_files(project_name, intent, formats))
            return self._json({"ok": True, "job": job}, 202)
        if path == "/api/exports":
            request = self._export_request(body)
            try:
                self._studio().validate_export(request)
            except ExportError as error:
                raise self._export_store_error(error) from error
            job = self._jobs().submit(
                "export", lambda: self._export_payload(self._studio().export(request))
            )
            return self._json({"ok": True, "job": job}, 202)
        if path == "/api/diagnostics":
            bundle = create_diagnostic_bundle(_OUTPUT_ROOT, APP_CAPABILITIES)
            return self._json({"ok": True, "bundle": bundle}, 201)
        if path == "/api/intake/fetch":
            return self._json(self._api_intake_fetch(body))
        if path == "/api/intake/fetch-batch":
            return self._json(self._api_intake_fetch_batch(body))
        if path == "/api/intake/zip":
            return self._json(self._api_intake_zip(body))
        if path == "/api/intake/docx":
            return self._json(self._api_intake_docx(body))
        if path == "/api/intake/docx/adopt":
            return self._json(self._api_intake_docx_adopt(body))
        if path == "/api/intake/pptx":
            return self._json(self._api_intake_pptx(body))
        if path == "/api/intake/pptx/adopt":
            return self._json(self._api_intake_pptx_adopt(body))
        if path == "/api/intake/pdf":
            return self._json(self._api_intake_pdf(body))
        if path == "/api/intake/image":
            payload = str(body.get("image_base64") or "").strip()
            if not payload:
                raise StoreError("image_upload_required", "请选择一张 PNG / JPEG 图片", 400)
            try:
                raw = base64.b64decode(payload, validate=True)
            except (ValueError, TypeError) as exc:
                raise StoreError("image_upload_invalid", "图片不是合法 Base64", 400) from exc
            try:
                return self._json({"ok": True,
                                   "asset": image_assets.inspect_image(raw)})
            except image_assets.ImageAssetError as exc:
                raise StoreError("image_asset_invalid", str(exc), 400) from exc
        if path == "/api/intake/pdf/adopt":
            return self._json(self._api_intake_pdf_adopt(body))
        if path == "/api/intake/candidates/batch":
            return self._json(self._api_intake_batch(body))
        if path == "/api/intake/components/import":
            return self._json(self._api_intake_components_import(body))
        if path == "/api/intake/motion/import":
            return self._json(self._api_intake_motion_import(body))
        if path == "/api/intake/analyze":
            return self._json(self._api_intake_ai_analyze(body))
        if path == "/api/intake/style-presets/create":
            return self._json(self._api_intake_style_preset_create(body))
        if path == "/api/intake/page-blocks":
            return self._json(self._api_intake_page_blocks(body))
        if path.startswith("/api/intake/style-presets/") and path.endswith("/apply"):
            preset_id = path[len("/api/intake/style-presets/"):-len("/apply")]
            applied = self._intake_style_presets().apply(
                preset_id, Path.home() / ".htmlninefox" / "templates")
            return self._json({"ok": True, "applied": str(applied),
                               "templates": pipeline.list_templates()})
        if path.startswith("/api/intake/candidates/") and path.endswith("/approve"):
            return self._json(self._api_intake_decide(
                path[len("/api/intake/candidates/"):-len("/approve")], "approve"))
        if path.startswith("/api/intake/candidates/") and path.endswith("/reject"):
            return self._json(self._api_intake_decide(
                path[len("/api/intake/candidates/"):-len("/reject")], "reject"))
        if path.startswith("/api/projects/") and path.endswith("/restore-revision"):
            name = path[len("/api/projects/"):-len("/restore-revision")]
            store = self._store()
            project = store.resolve_project(name)
            try:
                result = self._studio().restore(RestoreRequest(
                    project=project,
                    revision=body.get("revision"),
                    expected_revision=body.get("expected_revision"),
                ))
            except RestoreError as error:
                raise self._restore_store_error(error) from error
            return self._json({
                "ok": True,
                "project": store.get_project(result.project.name),
            })
        if path.startswith("/api/projects/") and path.endswith("/recipe-rerun"):
            name = path[len("/api/projects/"):-len("/recipe-rerun")]
            stage = str(body.get("stage") or "generate")
            if stage not in {"generate", "verify"}:
                raise StoreError("recipe_stage_invalid", "局部重跑仅支持 generate 或 verify", 400)
            project = self._store().get_project(name)
            job = self._jobs().submit(
                "recipe-rerun",
                lambda report: pipeline.rerun_project(project["project"], stage, report),
                with_reporter=True,
            )
            return self._json({"ok": True, "job": job}, 202)
        if path.startswith("/api/projects/") and path.endswith("/adopt"):
            name = path[len("/api/projects/"):-len("/adopt")]
            project = self._store().get_project(name)
            try:
                result = self._memory().adopt(project["project"])
            except ValueError as exc:
                raise StoreError("project_memory_adopt_invalid", str(exc), 400) from exc
            return self._json({"ok": True, **result})
        if path.startswith("/api/projects/") and path.endswith("/duplicate"):
            name = path[len("/api/projects/"):-len("/duplicate")]
            project = self._store().duplicate_project(name, body.get("new_name"))
            return self._json({"ok": True, "project": project}, 201)
        raise StoreError("not_found", "接口不存在", 404)

    def _put(self, path: str, body: dict):
        if path.startswith("/api/projects/") and path.endswith("/slides"):
            name = path[len("/api/projects/"):-len("/slides")]
            edits = body.get("edits") if isinstance(body.get("edits"), list) else []
            if not edits:
                raise StoreError("slides_edit_empty", "edits 不能为空", 400)
            store = self._store()
            project = store.resolve_project(name)
            expected = body.get("expected_revision")
            with revisions.project_lock(project):
                before = revisions.load_state(project)
                if type(expected) is not int or expected != before.get("revision", 0):
                    raise StoreError("revision_conflict",
                                     "项目已有新版本，请刷新后重试", 409)
                html_path = project / "output.html"
                if not html_path.is_file():
                    raise StoreError("not_found", "该产物缺少 output.html", 404)
                html_text = html_path.read_text(encoding="utf-8", errors="replace")
                new_html = pptx_export.apply_text_edits(html_text, edits)
                after = copy.deepcopy(before)
                after["updated_at"] = datetime.now().isoformat(timespec="seconds")
                state = revisions.commit(project, before, after, new_html,
                                         kind="slides-edit")
            return self._json({"ok": True, "revision": state.get("revision"),
                               "project": store.get_project(name)})
        if path.startswith("/api/projects/") and path.endswith("/text"):
            # 点选即改（v0.8.8）：所有意图通用。edits = [{slide, node, text,
            # current}]——current 是前端看到的现文，服务端与映射表比对，
            # 防止 DOM 枚举与字符跨度错位时改错节点（v0.7.4 一致性教训）。
            name = path[len("/api/projects/"):-len("/text")]
            edits = body.get("edits") if isinstance(body.get("edits"), list) else []
            if not edits:
                raise StoreError("text_edit_empty", "edits 不能为空", 400)
            store = self._store()
            project = store.resolve_project(name)
            expected = body.get("expected_revision")
            with revisions.project_lock(project):
                before = revisions.load_state(project)
                if type(expected) is not int or expected != before.get("revision", 0):
                    raise StoreError("revision_conflict",
                                     "项目已有新版本，请刷新后重试", 409)
                html_path = project / "output.html"
                if not html_path.is_file():
                    raise StoreError("not_found", "该产物缺少 output.html", 404)
                html_text = html_path.read_text(encoding="utf-8", errors="replace")
                nodes = pptx_export.iter_text_nodes(html_text)
                for edit in edits:
                    node_index = int(edit.get("node", -1))
                    if not 0 <= node_index < len(nodes):
                        raise StoreError("text_edit_noop",
                                         "文本节点已变化，请刷新后重试", 409)
                    current = " ".join(str(edit.get("current") or "").split())
                    if current and current != nodes[node_index]["text"]:
                        raise StoreError("text_node_mismatch",
                                         "页面内容已变化，请刷新编辑器后重试", 409)
                try:
                    new_html = pptx_export.apply_text_edits(html_text, edits)
                except RuntimeError as error:
                    raise StoreError("text_edit_noop", str(error), 409) from error
                after = copy.deepcopy(before)
                after["updated_at"] = datetime.now().isoformat(timespec="seconds")
                state = revisions.commit(project, before, after, new_html,
                                         kind="text-edit")
            return self._json({"ok": True, "revision": state.get("revision"),
                               "project": store.get_project(name)})
        if path == "/api/workspace":
            return self._json({"ok": True, **self._store().save_workspace(body)})
        if path == "/api/memory":
            try:
                memory = self._memory().save(body)
            except ValueError as exc:
                raise StoreError("project_memory_invalid", str(exc), 400) from exc
            return self._json({"ok": True, "memory": memory})
        if path == "/api/settings/ai":
            try:
                settings = self._ai_settings().save(body)
            except ValueError as exc:
                raise StoreError("ai_settings_invalid", str(exc), 400) from exc
            self._activate_ai()
            return self._json({"ok": True, "settings": settings})
        raise StoreError("not_found", "接口不存在", 404)

    def _patch(self, path: str, body: dict):
        if path.startswith("/api/playbooks/"):
            playbook_id = path[len("/api/playbooks/"):]
            if not playbook_id or "/" in playbook_id:
                raise StoreError("playbook_not_found", "方案不存在", 404)
            try:
                item = self._playbooks().update(playbook_id, body)
            except PlaybookError as error:
                raise StoreError(error.code, error.message, error.status) from error
            return self._json({"ok": True, "item": item})
        if path.startswith("/api/projects/") and path.endswith("/revision-label"):
            name = path[len("/api/projects/"):-len("/revision-label")]
            return self._json(self._store().name_revision(name, body.get("revision"), body.get("label")))
        if path.startswith("/api/projects/"):
            name = path[len("/api/projects/"):]
            project = self._store().rename_project(name, body.get("new_name", ""))
            return self._json({"ok": True, "project": project})
        raise StoreError("not_found", "接口不存在", 404)

    def _delete(self, path: str):
        if path == "/api/memory":
            return self._json({"ok": True, "memory": self._memory().clear()})
        if path == "/api/voice-profile":
            return self._json({"ok": True, "profile": self._voice().clear()})
        if path.startswith("/api/jobs/"):
            return self._json({"ok": True, "job": self._jobs().cancel(path[len("/api/jobs/"):])})
        if path.startswith("/api/projects/"):
            name = path[len("/api/projects/"):]
            return self._json({"ok": True, **self._store().delete_project(name)})
        if path.startswith("/api/playbooks/"):
            playbook_id = path[len("/api/playbooks/"):]
            try:
                self._playbooks().delete(playbook_id)
            except PlaybookError as error:
                raise StoreError(error.code, error.message, error.status) from error
            return self._json({"ok": True, "deleted": playbook_id})
        if path.startswith("/api/gallery/"):
            item_id = path[len("/api/gallery/"):]
            if not self._user_gallery().delete(item_id):
                raise StoreError("gallery_not_found", "私人模板不存在", 404)
            return self._json({"ok": True, "deleted": item_id})
        raise StoreError("not_found", "接口不存在", 404)

    def _api_generate(self, body: dict):
        return self._json(self._generation_result(body))

    def _api_submit_job(self, body: dict):
        request = self._generation_request(body)
        try:
            self._studio().validate_generation(request)
        except GenerationError as error:
            raise self._generation_store_error(error) from error
        staging_root = _OUTPUT_ROOT / ".jobs-work" / uuid.uuid4().hex

        def run_staged(report):
            payload = self._staged_generation(request, staging_root, report)
            if request.playbook_id:
                try:
                    self._playbooks().record_use(request.playbook_id)
                except PlaybookError:
                    pass
            return payload

        job = self._jobs().submit(
            "generate",
            run_staged,
            with_reporter=True,
        )
        return self._json({"ok": True, "job": job}, 202)

    def _export_bundle_files(self, project_name: str, intent: str,
                             formats: list[str]) -> dict:
        """交付包（v0.8.6）：按意图自动组包——逐格式导出 + 网页本体 → zip。"""
        from ..exporting import export_project
        project_dir = _OUTPUT_ROOT / project_name
        html_src = project_dir / "output.html"
        # (绝对路径, 包内归档名)：逐格式导出的 export-report.json 同名，
        # 平铺进 zip 会重名互覆（zipfile 只告警不拦截）——按格式分目录归档。
        produced: list[tuple[str, str]] = []
        for fmt in formats:
            result = export_project(_OUTPUT_ROOT, {
                "project_name": project_name, "format": fmt,
                "scope": "auto", "paper": "A4", "landscape": False})
            # export_project 的产物键是 export_id + files[].name（仅基名），
            # 完整路径 = 项目 exports/<export_id>/<name>
            export_dir = project_dir / "exports" / result["export_id"]
            # docx/pptx 路径把 report 一并放进 files；其余格式才需要单独补——
            # 无条件补会造出真重复（重名门禁首跑即抓到）。
            files = result.get("files", [])
            if not any(f["name"] == "export-report.json" for f in files):
                files = [*files, {"name": "export-report.json"}]
            for f in files:
                produced.append((str(export_dir / f["name"]), f"{fmt}/{f['name']}"))
        if html_src.is_file():
            produced.append((str(html_src), "output.html"))
        # 0.9.7 多页站点：项目带 site/ 目录时整目录入包（index/doc/about +
        # site.json——相对链接在 zip 内自洽，解压即浏览）
        from ..sites import site_files as _site_files
        for site_path in _site_files(project_dir):
            produced.append((str(site_path), f"site/{site_path.name}"))
        stamp = time.strftime("%Y%m%d-%H%M%S")
        out_dir = project_dir / "exports" / f"{stamp}-bundle"
        out_dir.mkdir(parents=True, exist_ok=True)
        # v0.9.5-B：交付包副本内嵌子集字体 —— 有 fonttools + 缓存字体才生效，
        # 否则上面的原件照旧入包（工作区 output.html 永不改动）。内嵌副本
        # 覆盖归档条目（同名后写覆盖 zipfile 里的前一条）。
        font_report: dict = {"embedded": [], "skipped": [], "chars": 0}
        if html_src.is_file():
            from ..fontsubset import embed_fonts_into_html
            try:
                html_for_bundle, font_report = embed_fonts_into_html(
                    html_src.read_text(encoding="utf-8"), _OUTPUT_ROOT)
            except Exception as error:  # noqa: BLE001 — 字体内嵌失败不拖垮交付包
                html_for_bundle, font_report = None, {
                    "embedded": [], "skipped": [error.__class__.__name__], "chars": 0}
            if html_for_bundle and font_report.get("embedded"):
                staged_html = out_dir / "output.html"
                staged_html.write_text(html_for_bundle, encoding="utf-8")
                produced.append((str(staged_html), "output.html"))
        zip_path = out_dir / "bundle.zip"
        import zipfile
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path, arcname in produced:
                zf.write(file_path, arcname)
        site_pages = sorted(arc for _, arc in produced if arc.startswith("site/"))
        manifest = {"intent": intent, "formats": formats,
                    "files": [arcname for _, arcname in produced],
                    "fonts": font_report,
                    "site": {"pages": site_pages} if site_pages else None}
        (out_dir / "bundle-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        # 下载链接与 export_project 同构（/output/<相对路径>?download=1）——
        # 只回绝对路径前端拼不出「下载」按钮的 href。
        return {"ok": True, "zip": str(zip_path), "formats": formats,
                "files": manifest["files"], "intent": intent,
                "fonts": font_report,
                "site": manifest["site"],
                "zip_bytes": zip_path.stat().st_size,
                "zip_name": zip_path.name,
                "download_url":
                    f"/output/{project_name}/exports/{out_dir.name}/bundle.zip?download=1"}

    def _staged_generation(self, request: GenerationRequest, staging_root: Path,
                           progress_callback=None) -> dict:
        staging_root.mkdir(parents=True, exist_ok=True)
        try:
            try:
                generated = self._studio(staging_root).generate(request, progress_callback)
            except GenerationError as error:
                raise self._generation_store_error(error) from error
            result = self._generation_payload(generated)
            source = Path(result["project"])
            target = _OUTPUT_ROOT / source.name
            suffix = 2
            while target.exists():
                target = _OUTPUT_ROOT / f"{source.name}-{suffix}"
                suffix += 1
            source.rename(target)
            result["project"] = str(target)
            result["project_name"] = target.name
            result["preview_url"] = f"/output/{target.name}/output.html"
            return result
        finally:
            shutil.rmtree(staging_root, ignore_errors=True)

    def _studio(self, generation_root: Path | None = None) -> StudioApplication:
        return StudioApplication(StudioDependencies.for_workspace(
            _OUTPUT_ROOT, generation_root=generation_root or _OUTPUT_ROOT,
        ))

    def _playbook_body(self, body: dict) -> dict:
        """Resolve an optional playbook_id into concrete generation fields."""
        playbook_id = body.get("playbook_id")
        if not isinstance(playbook_id, str) or not playbook_id.strip():
            return body
        playbook_id = playbook_id.strip()
        try:
            playbook = self._playbooks().get(playbook_id)
        except PlaybookError as error:
            raise StoreError(error.code, error.message, error.status) from error
        # 方案拥有的字段交给 resolve_apply 解算；其余请求级参数（附件、技能、AI 开关、
        # 工作流以及以后新增的字段）一律原样保留——黑名单式透传，不是白名单。
        owned = {"playbook_id", "prompt", "intent", "template", "gallery_id", "blocks",
                 "primary", "font", "tone", "site", "site_enabled", "content",
                 "selection_mode", "inherit_copy"}
        merged = {key: value for key, value in body.items() if key not in owned}
        merged.update(resolve_playbook_apply(playbook, body))
        merged["playbook_id"] = playbook["id"]
        return merged

    def _generation_request(self, body: dict) -> GenerationRequest:
        body = self._playbook_body(body)
        input_ids = body.get("inputs") if isinstance(body.get("inputs"), list) else []
        blocks = body.get("blocks") if isinstance(body.get("blocks"), list) else []
        return GenerationRequest(
            prompt=str(body.get("prompt") or ""),
            input_ids=tuple(str(item) for item in input_ids),
            skill=body.get("skill") or None,
            template=body.get("template") or None,
            intent=body.get("intent") or None,
            quiet_llm=bool(body.get("quiet_llm", False)),
            primary=body.get("primary") or None,
            font=body.get("font") or None,
            tone=_validated_tone(body.get("tone")),
            workflow=_validated_workflow(body.get("workflow")),
            site_enabled=bool(body.get("site", False)),
            gallery_id=body.get("gallery_id") or None,
            blocks=tuple(
                GenerationBlock.from_value(item)
                for item in blocks
            ),
            selection_mode=body.get("selection_mode") or "custom",
            content=body.get("content") if isinstance(body.get("content"), dict) else {},
            playbook_id=body.get("playbook_id") or None,
        )

    @staticmethod
    def _generation_payload(result: GenerationResult) -> dict:
        return {
            "ok": True,
            "project": str(result.work),
            "project_name": result.work.name,
            "preview_url": f"/output/{result.work.name}/output.html",
            "intent": result.intent,
            "preset_id": result.preset_id,
            "preset_name": result.preset_name,
            "route_decision": result.route_decision,
            "skill": result.skill,
            "brief_confidence": result.brief_confidence,
            "verification": result.verification.to_mapping(),
            "recipe_run": result.recipe_run.to_mapping(),
            "memory_applied": result.memory_applied.to_mapping(),
            "site": result.site,
            "site_preview_url": (f"/output/{result.work.name}/site/index.html"
                                 if result.site else None),
            "playbook_id": result.playbook_id,
        }

    @staticmethod
    def _generation_store_error(error: GenerationError) -> StoreError:
        status = 400 if error.code == "prompt_required" else 500
        return StoreError(error.code, error.message, status, error.details)

    def _generation_result(self, body: dict, output_root: Path | None = None,
                           progress_callback=None) -> dict:
        try:
            result = self._studio(output_root).generate(
                self._generation_request(body), progress_callback,
            )
        except GenerationError as error:
            raise self._generation_store_error(error) from error
        if result.playbook_id:
            try:
                self._playbooks().record_use(result.playbook_id)
            except PlaybookError:
                pass
        return self._generation_payload(result)

    def _api_analyze(self, body: dict):
        prompt, input_items = self._prompt_and_inputs(body)
        if not prompt:
            raise StoreError("prompt_required", "prompt 或附件至少需要一个", 400)
        from ..experts import brief_expert, copy_expert
        from ..generators import _tokens
        ai_enabled = self._activate_ai()
        memory_applied = self._memory_recommendation(prompt, body)
        memory_values = memory_applied.get("values", {})
        memory_overrides = memory_applied.get("overrides", {})
        result = brief_expert.BriefExpert().execute({"prompt": prompt, "allow_llm": ai_enabled})
        explicit_tone = _validated_tone(body.get("tone"))
        if explicit_tone:
            brief_payload = result.setdefault("brief", {})
            brief_payload.setdefault("style", {})["tone"] = explicit_tone
        payload = result.get("brief", {})
        goal = payload.get("goal", {})
        content = payload.get("content", {})
        style = payload.get("style", {})
        # 风格轴（0.9.1）：match_preset 附带动效人格与中文推荐理由——
        # 规则引擎也照给（「AI 增强可见」的兜底半场）。
        matched = _tokens.match_preset(result, result.get("intent", "landing"))
        # 0.9.2 compose 推荐 LLM 化：有 AI 时让模型从 11 家预设里挑并给理由；
        # 校验（preset_id 必须在库）不过 / 无 AI = 规则结果照旧。记忆模板 > LLM > 规则。
        if ai_enabled and not memory_overrides.get("template"):
            recommendation = copy_expert.CopyExpert().recommend_preset(
                result, result.get("intent", "landing"),
                memory=memory_values, allow_llm=True)
            if not recommendation["fallback_used"]:
                matched = dict(matched)
                matched["id"] = recommendation["preset_id"]
                matched["_matched_by"] = matched.get("_matched_by", "") + " +AI 推荐"
                if recommendation["reason"]:
                    matched["_reason"] = (
                        f"{_tokens.PRESETS[matched['id']]['name']} · "
                        f"{recommendation['reason']}（AI 推荐）")
        preset_id = memory_overrides.get("template") or matched["id"]
        recommended = template_gallery.recommend_gallery(
            result.get("intent", "landing"), preset_id, self._user_gallery().root)
        # 0.9.7 多页站点：站点类 brief（官网/站点/整站/多页/网站）→ 默认多页配方
        # （机器形态，analyze 只识别不生成；generate 带 site=true 才组装）
        site_plan = None
        if _is_site_brief(prompt):
            from ..sites import default_site_plan
            site_plan = default_site_plan(
                prompt=prompt, intent=result.get("intent", "landing"))
        return self._json({
            "ok": True,
            "intent": result.get("intent", "landing"),
            "intent_confidence": result.get("intent_confidence", 0),
            "confidence": result.get("confidence", 0),
            "brand": memory_values.get("brand") or content.get("brand", ""),
            "audience": memory_values.get("audience") or goal.get("audience", ""),
            "tone": memory_values.get("tone") or style.get("tone", ""),
            "motion": matched.get("_motion", {}),
            "style_reason": matched.get("_reason", ""),
            "headline": content.get("headline", ""),
            "core_message": content.get("core_message", ""),
            "must_have": (content.get("must_have") or [])[:4],
            "blocks": content.get("blocks") or [],
            "preset_id": preset_id,
            "engine": "rules" if result.get("fallback_used") else "llm",
            "inputs": input_items,
            "recommended_template": recommended,
            "recommended_blocks": [page["block_id"] for page in recommended.get("pages", [])],
            "memory_applied": memory_applied,
            "site_plan": site_plan,
        })

    def _api_polish_slots(self, body: dict):
        """槽位文案润色（0.9.2）：LLM 建议、逐槽门禁、人握采纳。

        无 AI 照实说（available=false，规则引擎不代写文案）。"""
        prompt, input_items = self._prompt_and_inputs(body)
        slots = body.get("slots") if isinstance(body.get("slots"), dict) else {}
        slots = {str(k): str(v) for k, v in slots.items() if str(v).strip()}
        if not slots:
            raise StoreError("polish_slots_required", "slots 不能为空", 400)
        ai_enabled = self._activate_ai()
        if not ai_enabled:
            return self._json({
                "ok": True, "available": False,
                "reason": "未配置 AI 模型——文案润色需要 LLM，规则引擎不代写文案。"
                          "（AI 模型菜单里配置后可用）"})
        memory_values = self._memory_recommendation(prompt, body).get("values", {})
        result = copy_expert.CopyExpert().polish_slots(
            slots,
            {"intent": str(body.get("intent") or ""),
             "tone": str(body.get("tone") or ""),
             "memory": memory_values},
            allow_llm=True)
        return self._json({
            "ok": True, "available": True,
            "suggestions": result["suggestions"],
            "dropped": result["dropped"],
            "model": result["model"],
            "fallback_used": result["fallback_used"],
        })

    @staticmethod
    def _export_request(body: dict) -> ExportRequest:
        pages_value = body.get("pages")
        if pages_value is None:
            pages = ""
        elif isinstance(pages_value, str):
            pages = pages_value
        elif isinstance(pages_value, list):
            pages = tuple(pages_value)
        else:
            raise StoreError("export_pages_invalid", "pages 必须是数组或页码字符串", 400)
        return ExportRequest(
            project_name=str(body.get("project_name") or ""),
            format=str(body.get("format") or "pdf"),
            scope=str(body.get("scope") or "auto"),
            pages=pages,
            width=body.get("width"),
            height=body.get("height"),
            scale=body.get("scale"),
            paper=str(body.get("paper") or "A4"),
            landscape=bool(body.get("landscape", False)),
        )

    @staticmethod
    def _export_payload(result: ExportResult) -> dict:
        return result.to_mapping()

    @staticmethod
    def _export_store_error(error: ExportError) -> StoreError:
        # C5：状态随 ExportError 自身声明（raise 处即声明处）。
        # 18 条硬编码表已拆除——忘登记就静默变 500 的通道不存在了。
        # export_failed 兜底（无 code 的意外错误）保持 500，与旧表缺省一致。
        status = error.status if isinstance(getattr(error, "status", None), int) else 500
        return StoreError(error.code, error.message, status, error.details)

    def _api_feedback(self, body: dict):
        try:
            result = self._studio().feedback(self._feedback_request(body))
        except FeedbackError as error:
            raise self._feedback_store_error(error) from error
        return self._json(self._feedback_payload(result))

    def _feedback_request(self, body: dict) -> FeedbackRequest:
        project = str(body.get("project") or "").strip()
        resolved: Path | None = None
        if project:
            # 0.9.5 巡检修复：相对项目名与其他端点同走 resolve_project——
            # 裸相对名会把「项目缺少 .foxstate.json」误报给存在的项目；
            # 绝对路径保持原行为直传（既有调用方/测试均传绝对路径）
            candidate = Path(project)
            resolved = (candidate if candidate.is_absolute()
                        else self._store().resolve_project(project))
        return FeedbackRequest(
            project=resolved,
            note=str(body.get("note") or ""),
            dry_run=False,
            quiet_llm=False,
        )

    @staticmethod
    def _feedback_payload(result: FeedbackResult) -> dict:
        payload = {
            "ok": True,
            "project": str(result.project),
            "suggestion": result.suggestion,
            "applied_rules": list(result.applied_rules),
            "tokens": result.tokens.to_mapping(),
            "model": result.model,
            "preview_url": f"/output/{result.project.name}/output.html",
        }
        if result.revision is not None:
            payload["revision"] = result.revision
        if result.output is not None:
            payload["output"] = str(result.output)
        if result.dry_run:
            payload["dry_run"] = True
        return payload

    @staticmethod
    def _restore_store_error(error: RestoreError) -> StoreError:
        statuses = {"project_required": 400, **_REVISION_ERROR_STATUSES}
        return StoreError(
            error.code,
            error.message,
            statuses.get(error.code, 500),
            error.details,
        )

    @staticmethod
    def _feedback_store_error(error: FeedbackError) -> StoreError:
        statuses = {
            "feedback_fields_required": 400,
            "feedback_not_actionable": 422,
            **_REVISION_ERROR_STATUSES,
        }
        return StoreError(
            error.code,
            error.message,
            statuses.get(error.code, 500),
            error.details,
        )
