"""Playbooks: named, reusable client-proposal recipes.

A Playbook is one whole answer to “面对不同客户时，快速调用自己的产品介绍方案”:
content type, gallery layout recipe, preset, palette / font / tone overrides,
the selected pages and the copy that actually went on those pages.  It is a
local library entry beside the private gallery: plain JSON on disk
(``<root>/<id>/playbook.json``), no binary blobs, no network.

Two directions matter and both are here:

* :meth:`PlaybookStore.capture` — turn an existing Project's persisted
  generation state into a Playbook (save-as-playbook).
* :func:`resolve_apply` — turn a Playbook plus explicit overrides back into
  generation fields (reuse / re-skin).  Explicit overrides always win; a new
  prompt means “write fresh copy for this client” unless ``inherit_copy`` is
  set, because otherwise the saved copy would silently drown the new brief.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
INTENTS = ("landing", "deck", "dashboard", "poster", "doc", "archdoc")
FONTS = ("serif", "sans", "mono")
TONES = ("dark", "minimal", "editorial", "vibrant", "professional", "techy")
SELECTION_MODES = ("automatic", "custom")

MAX_NAME = 80
MAX_DESCRIPTION = 800
MAX_TAGS = 12
MAX_TAG = 32
MAX_PROMPT = 20000
MAX_BLOCKS = 200
MAX_BLOCK_BYTES = 300_000
MAX_CONTENT_BYTES = 300_000

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_ID_RE = re.compile(r"^pb-[A-Za-z0-9_.\-\u4e00-\u9fff]+$")
_GALLERY_ID_RE = re.compile(r"^[A-Za-z0-9_.\-\u4e00-\u9fff]+$")
_SLUG_RE = re.compile(r"[^\w\u4e00-\u9fff-]+")

# The font-family strings pipeline.py writes for each style_overrides["font"]
# key.  Legacy projects never persisted the key itself, only the resolved
# tokens — infer it back so “save as playbook” still captures the typeface.
_FONT_FAMILIES = {
    "serif": "'Georgia','Noto Serif SC','Songti SC','SimSun',serif",
    "sans": "'Inter','PingFang SC','Microsoft YaHei',sans-serif",
    "mono": "'JetBrains Mono',Consolas,monospace",
}


class PlaybookError(ValueError):
    """A Playbook operation the caller can understand and correct."""

    def __init__(self, message: str, code: str = "playbook_invalid", status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _preset_ids() -> set[str]:
    from .generators import _tokens

    return {str(preset.get("id")) for preset in _tokens.list_presets()}


def _text(value: Any, limit: int, label: str, *, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise PlaybookError(f"{label}必须是文字")
    value = value.strip()
    if len(value) > limit:
        raise PlaybookError(f"{label}不能超过 {limit} 个字符")
    if required and not value:
        raise PlaybookError(f"{label}必填", code="playbook_name_required" if label == "方案名称" else "playbook_invalid")
    return value


def _json_value(value: Any, limit: int, label: str) -> Any:
    """Round-trip through JSON so only plain data is ever stored."""
    try:
        encoded = json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise PlaybookError(f"{label}不是可保存的 JSON 数据") from exc
    if len(encoded.encode("utf-8")) > limit:
        raise PlaybookError(f"{label}过大（上限 {limit // 1000} KB）")
    return json.loads(encoded)


def _tags(value: Any) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise PlaybookError("标签必须是文字列表")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise PlaybookError("标签必须是文字列表")
        text = item.strip()[:MAX_TAG]
        if text and text not in out:
            out.append(text)
    if len(out) > MAX_TAGS:
        raise PlaybookError(f"标签最多 {MAX_TAGS} 个")
    return out


def _style(source: Any, base: dict[str, str] | None = None) -> dict[str, str]:
    if source is None:
        source = {}
    if not isinstance(source, dict):
        raise PlaybookError("style 必须是对象（primary / font / tone）")
    merged = {"primary": "", "font": "", "tone": ""}
    merged.update(base or {})
    for key in ("primary", "font", "tone"):
        if key not in source:
            continue
        value = source.get(key)
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise PlaybookError(f"style.{key} 必须是文字")
        value = value.strip()
        if key == "primary":
            if value and not HEX_RE.match(value):
                raise PlaybookError("主色必须是 #RRGGBB 形式")
            merged["primary"] = value.upper()
        elif key == "font":
            if value and value not in FONTS:
                raise PlaybookError(f"字体只能是 {' / '.join(FONTS)} 之一")
            merged["font"] = value
        else:
            if value and value not in TONES:
                raise PlaybookError(f"调性只能是 {' / '.join(TONES)} 之一")
            merged["tone"] = value
    return merged


def _blocks(value: Any) -> list[Any]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise PlaybookError("页面组合（blocks）必须是列表")
    if len(value) > MAX_BLOCKS:
        raise PlaybookError(f"页面组合最多 {MAX_BLOCKS} 项")
    out: list[Any] = []
    for item in value:
        if isinstance(item, str):
            text = item.strip()
            if not text:
                raise PlaybookError("页面组合里有空的区块 id")
            if len(text) > 160:
                raise PlaybookError("页面组合里的区块 id 过长")
            out.append(text)
        elif isinstance(item, dict):
            out.append(_json_value(item, MAX_BLOCK_BYTES, "页面组合"))
        else:
            raise PlaybookError("页面组合只能是区块 id 或区块对象")
    _json_value(out, MAX_BLOCK_BYTES, "页面组合")
    return out


def _validate_known(field: str, value: str, allowed: tuple[str, ...]) -> str:
    if value and value not in allowed:
        raise PlaybookError(f"{field} 无效：{value}")
    return value


def _normalize_new(payload: dict[str, Any], *, from_state: bool = False) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise PlaybookError("方案数据必须是对象")
    name = _text(payload.get("name"), MAX_NAME, "方案名称", required=True)
    intent = _text(payload.get("intent"), 32, "内容类型")
    if intent and intent not in INTENTS:
        raise PlaybookError(f"内容类型无效：{intent}")
    template = _text(payload.get("template") or payload.get("preset_id"), 120, "视觉预设")
    if template and template not in _preset_ids():
        if from_state:
            template = ""
        else:
            raise PlaybookError(f"视觉预设不存在：{template}", code="playbook_template_invalid")
    gallery_id = _text(payload.get("gallery_id"), 128, "画廊模板")
    if gallery_id and (not _GALLERY_ID_RE.match(gallery_id) or ".." in gallery_id or not re.search(r"[\w\u4e00-\u9fff]", gallery_id)):
        raise PlaybookError("画廊模板 ID 无效")
    prompt = _text(payload.get("prompt"), MAX_PROMPT, "方案需求")
    if not prompt and not from_state:
        raise PlaybookError("方案需求（prompt）必填")
    content = payload.get("content")
    if content is None:
        content = {}
    if not isinstance(content, dict):
        raise PlaybookError("文案内容（content）必须是对象")
    content = _json_value(content, MAX_CONTENT_BYTES, "文案内容")
    selection_mode = _text(payload.get("selection_mode"), 24, "选页模式")
    if selection_mode and selection_mode not in SELECTION_MODES:
        raise PlaybookError(f"选页模式无效：{selection_mode}")
    if not selection_mode:
        selection_mode = "custom" if (gallery_id or payload.get("blocks")) else "automatic"
    return {
        "schema_version": SCHEMA_VERSION,
        "name": name,
        "description": _text(payload.get("description"), MAX_DESCRIPTION, "方案说明"),
        "tags": _tags(payload.get("tags")),
        "intent": intent,
        "template": template,
        "gallery_id": gallery_id,
        "style": _style(payload.get("style"), base=None) if "style" in payload else _style(
            {k: payload[k] for k in ("primary", "font", "tone") if k in payload}),
        "blocks": _blocks(payload.get("blocks")),
        "content": content,
        "prompt": prompt,
        "site_enabled": bool(payload.get("site_enabled") or payload.get("site")),
        "selection_mode": selection_mode,
    }


def _apply_patch(existing: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """Validate an update against the stored record; never trust id/timestamps from the client."""
    if not isinstance(patch, dict):
        raise PlaybookError("方案更新数据必须是对象")
    next_values = copy.deepcopy(existing)
    if "name" in patch:
        next_values["name"] = _text(patch.get("name"), MAX_NAME, "方案名称", required=True)
    if "description" in patch:
        next_values["description"] = _text(patch.get("description"), MAX_DESCRIPTION, "方案说明")
    if "tags" in patch:
        next_values["tags"] = _tags(patch.get("tags"))
    if "intent" in patch:
        intent = _text(patch.get("intent"), 32, "内容类型")
        if intent and intent not in INTENTS:
            raise PlaybookError(f"内容类型无效：{intent}")
        next_values["intent"] = intent
    if "template" in patch:
        template = _text(patch.get("template"), 120, "视觉预设")
        if template and template not in _preset_ids():
            raise PlaybookError(f"视觉预设不存在：{template}", code="playbook_template_invalid")
        next_values["template"] = template
    if "gallery_id" in patch:
        gallery_id = _text(patch.get("gallery_id"), 128, "画廊模板")
        if gallery_id and (not _GALLERY_ID_RE.match(gallery_id) or ".." in gallery_id):
            raise PlaybookError("画廊模板 ID 无效")
        next_values["gallery_id"] = gallery_id
    if "style" in patch or any(key in patch for key in ("primary", "font", "tone")):
        base = existing.get("style") if isinstance(existing.get("style"), dict) else {}
        if "style" in patch and patch["style"] is not None and not isinstance(patch["style"], dict):
            raise PlaybookError("style 必须是对象（primary / font / tone）")
        incoming = dict(patch.get("style") or {})
        for key in ("primary", "font", "tone"):
            if key in patch:
                incoming[key] = patch[key]
        next_values["style"] = _style(incoming, base=base)
    if "blocks" in patch:
        next_values["blocks"] = _blocks(patch.get("blocks"))
    if "content" in patch:
        content = patch.get("content")
        if not isinstance(content, dict):
            raise PlaybookError("文案内容（content）必须是对象")
        next_values["content"] = _json_value(content, MAX_CONTENT_BYTES, "文案内容")
    if "prompt" in patch:
        prompt = _text(patch.get("prompt"), MAX_PROMPT, "方案需求")
        if not prompt:
            raise PlaybookError("方案需求（prompt）不能为空")
        next_values["prompt"] = prompt
    if "site_enabled" in patch or "site" in patch:
        next_values["site_enabled"] = bool(patch.get("site_enabled", patch.get("site")))
    if "selection_mode" in patch:
        mode = _text(patch.get("selection_mode"), 24, "选页模式")
        if mode and mode not in SELECTION_MODES:
            raise PlaybookError(f"选页模式无效：{mode}")
        next_values["selection_mode"] = mode or (
            "custom" if (next_values.get("gallery_id") or next_values.get("blocks")) else "automatic")
    return next_values


def _safe_id(value: str) -> str:
    if not isinstance(value, str) or not _ID_RE.match(value):
        raise PlaybookError("方案 ID 无效", code="playbook_not_found", status=404)
    return value


def _new_id(root: Path, name: str) -> str:
    slug = _SLUG_RE.sub("-", name).strip("-")[:28] or "playbook"
    for _ in range(20):
        candidate = f"pb-{slug}-{uuid.uuid4().hex[:6]}"
        if not (root / candidate).exists():
            return candidate
    raise PlaybookError("无法生成方案 ID", code="playbook_invalid")


class PlaybookStore:
    """File-backed Playbook library rooted at ``<output>/.library/playbooks``."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ reading
    def _path(self, playbook_id: str) -> Path:
        return self.root / _safe_id(playbook_id) / "playbook.json"

    def _read(self, playbook_id: str) -> dict[str, Any]:
        path = self._path(playbook_id)
        if not path.is_file():
            raise PlaybookError(f"方案不存在：{playbook_id}", code="playbook_not_found", status=404)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PlaybookError("方案文件损坏", code="playbook_invalid") from exc
        if not isinstance(data, dict) or data.get("id") != playbook_id:
            raise PlaybookError("方案文件内容无效", code="playbook_invalid")
        return data

    def list(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for directory in sorted(self.root.iterdir(), key=lambda item: item.name):
            if not directory.is_dir() or not _ID_RE.match(directory.name):
                continue
            try:
                items.append(self._read(directory.name))
            except PlaybookError:
                continue
        items.sort(key=lambda item: str(item.get("last_used_at") or item.get("updated_at") or ""), reverse=True)
        return items

    def get(self, playbook_id: str) -> dict[str, Any]:
        return self._read(playbook_id)

    # ------------------------------------------------------------ writing
    def _write(self, record: dict[str, Any]) -> None:
        folder = self.root / record["id"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "playbook.json"
        temp = folder / f".playbook-{uuid.uuid4().hex}.tmp"
        temp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, path)

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        fields = _normalize_new(payload)
        now = _now()
        record = {
            "id": _new_id(self.root, fields["name"]),
            **fields,
            "created_at": now,
            "updated_at": now,
            "usage_count": 0,
            "last_used_at": None,
            "source": {"kind": "manual"},
        }
        self._write(record)
        return record

    def update(self, playbook_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        existing = self._read(playbook_id)
        next_values = _apply_patch(existing, patch)
        record = {**existing, **{key: value for key, value in next_values.items() if key not in {
            "id", "created_at", "updated_at", "usage_count", "last_used_at", "source"}}}
        record["updated_at"] = _now()
        self._write(record)
        return record

    def delete(self, playbook_id: str) -> bool:
        path = self._path(playbook_id)
        if not path.is_file():
            raise PlaybookError(f"方案不存在：{playbook_id}", code="playbook_not_found", status=404)
        shutil.rmtree(path.parent)
        return True

    def record_use(self, playbook_id: str) -> dict[str, Any]:
        record = self._read(playbook_id)
        record["usage_count"] = int(record.get("usage_count") or 0) + 1
        record["last_used_at"] = _now()
        self._write(record)
        return record

    # ------------------------------------------------------------ capture
    def capture(self, project: str | Path, *, name: str | None = None,
                description: str | None = None, tags: Any = None) -> dict[str, Any]:
        """Save the persisted generation state of a Project as a Playbook."""
        from . import pipeline

        project_path = Path(project)
        state_path = project_path / pipeline.STATE_FILE
        if not state_path.is_file():
            raise PlaybookError(f"项目缺少 {pipeline.STATE_FILE}", code="playbook_source_missing", status=409)
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PlaybookError("项目状态无法读取，不能存为方案", code="playbook_source_invalid", status=409) from exc
        if not isinstance(state, dict):
            raise PlaybookError("项目状态无法读取，不能存为方案", code="playbook_source_invalid", status=409)

        composition = state.get("composition") if isinstance(state.get("composition"), dict) else {}
        preset = state.get("preset") if isinstance(state.get("preset"), dict) else {}
        tokens = preset.get("tokens") if isinstance(preset.get("tokens"), dict) else {}
        # Written since 0.9.12; older Projects only kept the resolved preset.
        saved_style = state.get("style_overrides") if isinstance(state.get("style_overrides"), dict) else {}

        primary = saved_style.get("primary") or tokens.get("primary") or ""
        if not isinstance(primary, str) or not HEX_RE.match(str(primary)):
            primary = ""
        font = saved_style.get("font")
        if font not in FONTS:
            matched = re.search(r"字体\((serif|sans|mono)\)", str(state.get("preset_matched_by") or ""))
            font = matched.group(1) if matched else ""
        if font not in FONTS:
            body_font = str(tokens.get("font_body") or "")
            font = next((key for key, family in _FONT_FAMILIES.items() if body_font == family), "")
        tone = saved_style.get("tone") if saved_style.get("tone") in TONES else ""

        brief_root = state.get("brief") if isinstance(state.get("brief"), dict) else {}
        brief_payload = brief_root.get("brief") if isinstance(brief_root.get("brief"), dict) else brief_root
        content = brief_payload.get("content") if isinstance(brief_payload.get("content"), dict) else {}
        content = _json_value(content, MAX_CONTENT_BYTES, "文案内容")

        blocks = composition.get("blocks") if isinstance(composition.get("blocks"), list) else []
        blocks = _blocks(blocks)

        gallery_id = composition.get("gallery_id") or ""
        intent = state.get("intent") if state.get("intent") in INTENTS else ""
        # 0.9.12 之前/导入类项目（docx / pdf / pptx 采纳）的 selection_mode 不是普通选页模式；
        # 它只是留痕。采集时按「有页面就 custom、否则 automatic」归一，原值留在 source 里。
        raw_mode = str(composition.get("selection_mode") or "")
        selection_mode = raw_mode if raw_mode in SELECTION_MODES else (
            "custom" if (gallery_id or blocks) else "automatic")
        display_name = (name or "").strip() or project_path.name
        payload = {
            "name": display_name[:MAX_NAME],
            "description": description or "",
            "tags": tags or [],
            "intent": intent,
            "template": state.get("preset_id") or "",
            "gallery_id": gallery_id,
            "style": {"primary": primary, "font": font or "", "tone": tone or ""},
            "blocks": blocks,
            "content": content,
            "prompt": state.get("prompt") or "",
            "site_enabled": (project_path / "site" / "index.html").is_file(),
            "selection_mode": selection_mode,
        }
        fields = _normalize_new(payload, from_state=True)
        if not fields["prompt"]:
            fields["prompt"] = "请按方案内容生成合适的 HTML 作品"
        now = _now()
        revision = state.get("revision", 0)
        record = {
            "id": _new_id(self.root, fields["name"]),
            **fields,
            "created_at": now,
            "updated_at": now,
            "usage_count": 0,
            "last_used_at": None,
            "source": {
                "kind": "project",
                "project": project_path.name,
                "revision": int(revision) if isinstance(revision, (int, float)) else 0,
                "captured_at": now,
                **({"selection_mode": raw_mode} if raw_mode and raw_mode not in SELECTION_MODES else {}),
            },
        }
        self._write(record)
        return record


def _merge_content(base: dict[str, Any], extra: dict[str, Any]) -> None:
    """Overlay explicit copy on the saved copy; ``None`` clears a key, pages merge per page."""
    for key, value in extra.items():
        if key == "pages" and isinstance(value, dict) and isinstance(base.get("pages"), dict):
            merged = dict(base["pages"])
            for page_id, text in value.items():
                if text is None:
                    merged.pop(str(page_id), None)
                else:
                    merged[str(page_id)] = copy.deepcopy(text)
            base["pages"] = merged
        elif value is None:
            base.pop(key, None)
        else:
            base[key] = copy.deepcopy(value)


def resolve_apply(playbook: dict[str, Any], overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return generation fields for one Playbook apply.

    Explicit request fields win over the stored recipe.  Copy specifically:

    * no new ``prompt`` → the Playbook's copy is reused, then ``content`` overrides
      are layered on top (page entries merge by page id);
    * a new ``prompt`` → fresh copy is extracted from it; the saved copy is NOT
      silently applied.  Pass ``inherit_copy: true`` to keep the saved copy on
      top of the new brief anyway.
    """
    request = overrides if isinstance(overrides, dict) else {}
    raw_prompt = request.get("prompt")
    prompt_given = isinstance(raw_prompt, str) and bool(raw_prompt.strip())
    inherit_copy = request.get("inherit_copy") if isinstance(request.get("inherit_copy"), bool) else not prompt_given
    content: dict[str, Any] = copy.deepcopy(playbook.get("content") or {}) if inherit_copy else {}
    supplied_content = request.get("content") if isinstance(request.get("content"), dict) else {}
    _merge_content(content, supplied_content)

    style = playbook.get("style") if isinstance(playbook.get("style"), dict) else {}

    def pick(key: str) -> str:
        if key in request and request[key] is not None:
            value = request[key]
            return value.strip() if isinstance(value, str) else ""
        return str(style.get(key) or "")

    template = (request["template"].strip() if isinstance(request.get("template"), str)
                else str(playbook.get("template") or ""))
    gallery_id = (request["gallery_id"].strip() if isinstance(request.get("gallery_id"), str)
                  else str(playbook.get("gallery_id") or ""))
    blocks = (copy.deepcopy(request["blocks"]) if isinstance(request.get("blocks"), list)
              else copy.deepcopy(playbook.get("blocks") or []))
    if isinstance(request.get("site"), bool):
        site_enabled = request["site"]
    else:
        site_enabled = bool(playbook.get("site_enabled"))
    if isinstance(request.get("selection_mode"), str) and request["selection_mode"].strip():
        selection_mode = request["selection_mode"].strip()
    else:
        selection_mode = str(playbook.get("selection_mode") or ("custom" if (gallery_id or blocks) else "automatic"))
    return {
        "prompt": raw_prompt.strip() if prompt_given else str(playbook.get("prompt") or ""),
        "intent": (request["intent"].strip() if isinstance(request.get("intent"), str)
                   and request["intent"].strip() else (playbook.get("intent") or None)),
        "template": template or None,
        "gallery_id": gallery_id or None,
        "blocks": blocks,
        "primary": pick("primary") or None,
        "font": pick("font") or None,
        "tone": pick("tone") or None,
        "site": site_enabled,
        "content": content,
        "selection_mode": selection_mode,
    }
