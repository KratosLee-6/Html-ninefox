"""0.9.12 方案库（Playbook）门禁

北极星动词「调」：面对不同客户时，快速调用自己的产品介绍方案。
一个方案 = 一整套（内容类型 + 画廊版式 + 预设 + 主色/字体/调性 + 所选页 + 文案）。

验收的是真实链路，不是字符串存在：
  * 落盘：playbook.json 真的在 <output>/.library/playbooks/<id>/ 里；
  * 选中即所得：从真实产物存下来的方案，复用后页面/版式/主色/文案一致；
  * 换客户：带新 prompt 复用时按新需求写文案（旧文案不偷偷盖上来），
    换主色/字体后产物真的变，而版式不丢；
  * HTTP：GET/POST/PATCH/DELETE/apply 全通，错误有正确的 4xx 与错误码。
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from htmlninefox import pipeline
from htmlninefox.playbooks import PlaybookError, PlaybookStore, resolve_apply

PROMPT = (
    "为「智澜」智能水杯做一份产品发布会演示，讲 316 不锈钢内胆、24 小时保温、"
    "三种配色，适合设计团队。"
)
GALLERY = "guizang-swiss-signal"
PRESET = "fox-swiss-signal"
PRIMARY = "#173C8F"
BLOCKS = ["cover", "problem", "solution", "metrics", "ending"]
COPY = {
    "brand": "智澜",
    "headline": "把温度留给生活",
    "problem": "很多保温杯只保温两小时，出门携带也不方便。",
    "must_have": ["316 不锈钢内胆", "24 小时保温", "三种配色", "450 毫升容量", "3 年质保"],
}


# ------------------------------------------------------------------ helpers
def make_project(root: Path, *, name: str | None = None) -> Path:
    """Generate one real gallery-backed deck through the offline pipeline."""
    generated = pipeline.run_expert(
        PROMPT,
        output=str(root),
        quiet_llm=True,
        template=PRESET,
        intent_override="deck",
        style_overrides={"primary": PRIMARY, "font": "serif", "tone": "techy"},
        composition={
            "gallery_id": GALLERY,
            "blocks": list(BLOCKS),
            "content": dict(COPY),
            "selection_mode": "custom",
        },
    )
    return Path(generated["work"])


def pages_of(html: str) -> list[tuple[str, str]]:
    return re.findall(r'data-page="([^"]+)" data-layout="([^"]+)"', html)


def page_text(html: str) -> str:
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))


def request(base: str, path: str, method: str = "GET", data: dict | None = None,
            expected: int = 200) -> dict:
    body = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(base + path, data=body, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            assert response.status == expected
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        payload = json.loads(error.read().decode("utf-8"))
        assert error.code == expected, payload
        return payload


def new_prompt_body(**extra) -> dict:
    body = {
        "prompt": "为「新月咖啡」做一份新品介绍演示，主打冷萃、三种风味、限时上市，面向门店伙伴。",
        "content": {"brand": "新月咖啡"},
        "primary": "#B4530A",
        "font": "sans",
    }
    body.update(extra)
    return body


# ------------------------------------------------------------------ 1. store
def test_store_roundtrip_is_plain_json_on_disk(tmp_path: Path) -> None:
    store = PlaybookStore(tmp_path / "library")
    item = store.create({
        "name": "客户产品介绍 · 标准版",
        "description": "白底深字，六页讲完",
        "tags": ["产品介绍", "发布会", "产品介绍"],
        "intent": "deck",
        "template": PRESET,
        "gallery_id": GALLERY,
        "style": {"primary": "#173c8f", "font": "serif", "tone": "techy"},
        "blocks": BLOCKS,
        "content": COPY,
        "prompt": PROMPT,
    })
    assert item["id"].startswith("pb-")
    assert item["style"]["primary"] == PRIMARY.upper()
    assert item["tags"] == ["产品介绍", "发布会"]
    assert item["usage_count"] == 0 and item["last_used_at"] is None
    path = tmp_path / "library" / item["id"] / "playbook.json"
    assert path.is_file(), "方案必须落盘为 playbook.json"
    on_disk = json.loads(path.read_text(encoding="utf-8"))
    assert on_disk["id"] == item["id"] and on_disk["blocks"] == BLOCKS
    assert on_disk["template"] == PRESET and on_disk["gallery_id"] == GALLERY

    assert [entry["id"] for entry in store.list()] == [item["id"]]
    assert store.get(item["id"])["name"] == item["name"]

    updated = store.update(item["id"], {"name": "标准版 v2", "style": {"primary": "#b4530a"}})
    assert updated["name"] == "标准版 v2"
    assert updated["style"]["primary"] == "#B4530A"
    assert updated["style"]["font"] == "serif", "part of style not given must survive"
    assert updated["id"] == item["id"] and updated["created_at"] == item["created_at"]
    assert store.get(item["id"])["name"] == "标准版 v2"

    used = store.record_use(item["id"])
    assert used["usage_count"] == 1 and used["last_used_at"]
    assert store.get(item["id"])["usage_count"] == 1

    # 更新不得接受客户端夹带的身份字段
    forged = store.update(item["id"], {"id": "pb-hijack", "usage_count": 999, "created_at": "1999"})
    assert forged["id"] == item["id"] and forged["usage_count"] == 1
    assert store.get(item["id"])["created_at"] == item["created_at"]

    assert store.delete(item["id"]) is True
    assert store.list() == []
    with pytest.raises(PlaybookError) as caught:
        store.get(item["id"])
    assert caught.value.code == "playbook_not_found" and caught.value.status == 404


@pytest.mark.parametrize("patch, code", [
    ({"name": ""}, "playbook_name_required"),
    ({"intent": "not-an-intent"}, "playbook_invalid"),
    ({"template": "no-such-preset"}, "playbook_template_invalid"),
    ({"style": {"primary": "red"}}, "playbook_invalid"),
    ({"style": {"font": "comic"}}, "playbook_invalid"),
    ({"style": {"tone": "screaming"}}, "playbook_invalid"),
    ({"blocks": "cover"}, "playbook_invalid"),
    ({"content": ["not", "an", "object"]}, "playbook_invalid"),
])
def test_create_validates_and_writes_nothing_on_failure(tmp_path: Path, patch: dict, code: str) -> None:
    store = PlaybookStore(tmp_path / "library")
    payload = {"name": "有效名字", "prompt": "做一个产品介绍演示", **patch}
    with pytest.raises(PlaybookError) as caught:
        store.create(payload)
    assert caught.value.code == code
    assert store.list() == []
    assert list((tmp_path / "library").iterdir()) == [], "失败的创建不能留下半截目录"


def test_create_requires_a_prompt(tmp_path: Path) -> None:
    store = PlaybookStore(tmp_path / "library")
    with pytest.raises(PlaybookError) as caught:
        store.create({"name": "没有需求", "template": PRESET})
    assert caught.value.code == "playbook_invalid"


def test_store_ids_cannot_escape_the_library(tmp_path: Path) -> None:
    store = PlaybookStore(tmp_path / "library")
    for bad in ("../../etc", "pb-../x", "pb-x/../../y", ""):
        with pytest.raises(PlaybookError) as caught:
            store.get(bad)
        assert caught.value.code == "playbook_not_found"
    with pytest.raises(PlaybookError) as caught:
        store.delete("../outside")
    assert caught.value.code == "playbook_not_found"
    assert not (tmp_path.parent / "outside").exists()


def test_update_rejects_bad_patch_without_touching_disk(tmp_path: Path) -> None:
    store = PlaybookStore(tmp_path / "library")
    item = store.create({"name": "标准版", "prompt": "做一个产品介绍", "style": {"primary": PRIMARY}})
    before = (tmp_path / "library" / item["id"] / "playbook.json").read_text(encoding="utf-8")
    with pytest.raises(PlaybookError):
        store.update(item["id"], {"name": "改名", "style": {"primary": "rgb(1,2,3)"}})
    after = (tmp_path / "library" / item["id"] / "playbook.json").read_text(encoding="utf-8")
    assert before == after, "校验失败时不能已经写入了前面的合法字段"


def test_unknown_playbook_update_and_delete_are_404(tmp_path: Path) -> None:
    store = PlaybookStore(tmp_path / "library")
    with pytest.raises(PlaybookError) as update_error:
        store.update("pb-missing", {"name": "x"})
    assert update_error.value.status == 404 and update_error.value.code == "playbook_not_found"
    with pytest.raises(PlaybookError) as delete_error:
        store.delete("pb-missing")
    assert delete_error.value.status == 404


# ------------------------------------------------------------------ 2. capture
def test_capture_from_real_project_keeps_the_whole_recipe(tmp_path: Path) -> None:
    work = make_project(tmp_path / "output")
    store = PlaybookStore(tmp_path / "library")
    item = store.capture(work, name="智澜 · 客户标准版", description="首次拜访用", tags=["Q4"])

    assert item["name"] == "智澜 · 客户标准版"
    assert item["description"] == "首次拜访用" and item["tags"] == ["Q4"]
    assert item["intent"] == "deck"
    assert item["template"] == PRESET
    assert item["gallery_id"] == GALLERY
    assert item["blocks"] == BLOCKS
    assert item["style"] == {"primary": PRIMARY, "font": "serif", "tone": "techy"}
    assert item["prompt"] == PROMPT
    assert item["content"]["brand"] == "智澜"
    assert item["content"]["headline"] == "把温度留给生活"
    assert item["content"]["must_have"] == COPY["must_have"]
    assert item["site_enabled"] is False
    assert item["source"]["kind"] == "project"
    assert item["source"]["project"] == work.name
    assert item["source"]["revision"] == 0
    assert item["usage_count"] == 0

    # 重新从磁盘读，确认不是只存在内存里
    reloaded = PlaybookStore(tmp_path / "library").get(item["id"])
    assert reloaded["blocks"] == BLOCKS and reloaded["content"]["brand"] == "智澜"


def test_capture_legacy_project_infers_resolved_tokens(tmp_path: Path) -> None:
    """0.9.11 及更早的 .foxstate.json 没有 style_overrides，也能从已落盘的 token 还原。"""
    project = tmp_path / "html9n-legacy"
    project.mkdir()
    serif_family = "'Georgia','Noto Serif SC','Songti SC','SimSun',serif"
    (project / pipeline.STATE_FILE).write_text(json.dumps({
        "prompt": "给城市书店做一页周年海报",
        "intent": "poster",
        "preset_id": "vibrant-poster",
        "revision": 3,
        "preset": {"tokens": {"primary": "#b4530a", "font_body": serif_family}},
        "composition": {"gallery_id": None, "blocks": [], "content": {}, "selection_mode": "automatic"},
        "brief": {"brief": {"content": {"headline": "十年一页", "must_have": ["9 月 1 日开幕"]}}},
    }, ensure_ascii=False), encoding="utf-8")

    item = PlaybookStore(tmp_path / "library").capture(project)
    assert item["name"] == "html9n-legacy"
    assert item["style"] == {"primary": "#B4530A", "font": "serif", "tone": ""}
    assert item["source"]["revision"] == 3
    assert item["content"]["headline"] == "十年一页"
    assert item["blocks"] == [] and item["gallery_id"] == ""
    assert item["selection_mode"] == "automatic"


def test_capture_refuses_a_project_without_state(tmp_path: Path) -> None:
    empty = tmp_path / "nothing"; empty.mkdir()
    with pytest.raises(PlaybookError) as caught:
        PlaybookStore(tmp_path / "library").capture(empty, name="x")
    assert caught.value.status == 409 and caught.value.code == "playbook_source_missing"
    assert PlaybookStore(tmp_path / "library").list() == []


# ------------------------------------------------------------------ 3. apply semantics
def test_resolve_apply_defaults_to_saved_recipe(tmp_path: Path) -> None:
    work = make_project(tmp_path / "output")
    item = PlaybookStore(tmp_path / "library").capture(work, name="标准版")
    resolved = resolve_apply(item, {})
    assert resolved["prompt"] == PROMPT
    assert resolved["intent"] == "deck"
    assert resolved["template"] == PRESET and resolved["gallery_id"] == GALLERY
    assert resolved["blocks"] == BLOCKS
    assert resolved["primary"] == PRIMARY and resolved["font"] == "serif" and resolved["tone"] == "techy"
    assert resolved["site"] is False
    assert resolved["content"]["brand"] == "智澜"
    assert resolved["selection_mode"] == "custom"
    assert resolved["content"] is not item["content"]


def test_new_prompt_writes_new_copy_and_reuses_the_design(tmp_path: Path) -> None:
    work = make_project(tmp_path / "output")
    item = PlaybookStore(tmp_path / "library").capture(work, name="标准版")

    fresh = resolve_apply(item, new_prompt_body())
    assert "新月咖啡" in fresh["prompt"]
    assert fresh["content"] == {"brand": "新月咖啡"}, "给了新 prompt 就不能偷偷铺上旧文案"
    # 设计语言仍然来自方案
    assert fresh["gallery_id"] == GALLERY and fresh["template"] == PRESET and fresh["blocks"] == BLOCKS
    assert fresh["primary"] == "#B4530A" and fresh["font"] == "sans"
    assert fresh["tone"] == "techy", "没被明确覆盖的调性继续跟着方案走"

    kept = resolve_apply(item, new_prompt_body(inherit_copy=True))
    assert kept["content"]["brand"] == "新月咖啡", "显式给的字段覆盖方案里的同名文案"
    assert kept["content"]["headline"] == "把温度留给生活", "inherit_copy=True 时保留方案原文案"
    assert kept["content"]["must_have"] == COPY["must_have"]
    assert "新月咖啡" in kept["prompt"]


def test_content_overrides_merge_pages_and_none_clears(tmp_path: Path) -> None:
    store = PlaybookStore(tmp_path / "library")
    item = store.create({
        "name": "带逐页文案", "prompt": "做一个产品介绍", "intent": "deck",
        "content": {"brand": "旧品牌", "headline": "旧标题", "problem": "旧问题",
                    "pages": {"solution": "旧卖点", "metrics": "旧数字"}},
    })
    resolved = resolve_apply(item, {"content": {
        "brand": "新品牌", "problem": None, "pages": {"solution": "新卖点", "ending": "新结尾"},
    }})
    assert resolved["content"]["brand"] == "新品牌"
    assert resolved["content"]["headline"] == "旧标题"
    assert "problem" not in resolved["content"], "None 是显式清除某个旧文案字段"
    assert resolved["content"]["pages"] == {"solution": "新卖点", "metrics": "旧数字", "ending": "新结尾"}


def test_explicit_layout_overrides_win_and_empty_list_means_whole_template(tmp_path: Path) -> None:
    store = PlaybookStore(tmp_path / "library")
    item = store.create({"name": "x", "prompt": "p", "intent": "deck", "gallery_id": GALLERY,
                         "template": PRESET, "blocks": BLOCKS, "selection_mode": "custom"})
    overridden = resolve_apply(item, {"gallery_id": "guizang-editorial-ink",
                                      "template": "guizang-magazine", "blocks": []})
    assert overridden["gallery_id"] == "guizang-editorial-ink"
    assert overridden["template"] == "guizang-magazine"
    assert overridden["blocks"] == []
    cleared = resolve_apply(item, {"primary": "", "font": "", "tone": "", "gallery_id": "", "template": ""})
    assert cleared["primary"] is None and cleared["font"] is None and cleared["tone"] is None
    assert cleared["gallery_id"] is None and cleared["template"] is None


def test_reapplying_a_saved_playbook_reproduces_the_artifact(tmp_path: Path) -> None:
    work = make_project(tmp_path / "pass1")
    original_html = (work / "output.html").read_text(encoding="utf-8")
    original_pages = pages_of(original_html)
    assert original_pages == [
        ("cover", "cover"), ("problem", "statement"), ("solution", "tiles"),
        ("metrics", "stats"), ("ending", "close"),
    ]
    item = PlaybookStore(tmp_path / "library").capture(work, name="标准版")
    resolved = resolve_apply(item, {})

    again = pipeline.run_expert(
        resolved["prompt"],
        output=str(tmp_path / "pass2"),
        quiet_llm=True,
        template=resolved["template"],
        intent_override=resolved["intent"],
        style_overrides={key: resolved[key] for key in ("primary", "font", "tone") if resolved[key]},
        composition={
            "gallery_id": resolved["gallery_id"],
            "blocks": resolved["blocks"],
            "content": resolved["content"],
            "selection_mode": resolved["selection_mode"],
        },
    )
    produced_html = (Path(again["work"]) / "output.html").read_text(encoding="utf-8")
    assert pages_of(produced_html) == original_pages, "复用方案必须保留所选页面与版式"
    assert again["preset_id"] == PRESET and again["intent"] == "deck"
    assert PROMPT == resolved["prompt"]
    text = page_text(produced_html)
    for needle in ("智澜", "把温度留给生活", "316 不锈钢内胆", "24 小时保温", "450 毫升容量", "3 年质保"):
        assert needle in text, f"复用后的产物丢了方案文案：{needle}"
    assert PRIMARY in produced_html, "复用后的主色必须保持"
    assert "Georgia" in produced_html, "复用后的字体必须保持"
    assert "【待补充】" not in text
    assert produced_html == original_html, "同一输入下复用方案应逐字节还原原产物"


def test_reskin_changes_palette_and_copy_but_not_layout(tmp_path: Path) -> None:
    work = make_project(tmp_path / "output")
    item = PlaybookStore(tmp_path / "library").capture(work, name="标准版")
    original_pages = pages_of((work / "output.html").read_text(encoding="utf-8"))
    resolved = resolve_apply(item, new_prompt_body())

    reskinned = pipeline.run_expert(
        resolved["prompt"], output=str(tmp_path / "reskin"), quiet_llm=True,
        template=resolved["template"], intent_override=resolved["intent"],
        style_overrides={key: resolved[key] for key in ("primary", "font", "tone") if resolved[key]},
        composition={"gallery_id": resolved["gallery_id"], "blocks": resolved["blocks"],
                     "content": resolved["content"], "selection_mode": resolved["selection_mode"]},
    )
    html = (Path(reskinned["work"]) / "output.html").read_text(encoding="utf-8")
    text = page_text(html)
    assert pages_of(html) == original_pages, "换肤换文案不能把版式换掉"
    assert "#B4530A" in html and PRIMARY not in html
    assert "Inter" in html and "Georgia" not in html
    assert "新月咖啡" in text and "三种风味" in text and "限时上市" in text
    for old in ("智澜", "把温度留给生活", "316 不锈钢内胆", "24 小时保温"):
        assert old not in text, f"给新客户生成时旧文案不该再出现：{old}"


# ------------------------------------------------------------------ 4. HTTP
def test_http_playbook_full_lifecycle(tmp_path: Path, workbench_server) -> None:
    server = workbench_server
    with server:
        generated = request(server.base_url, "/api/generate", "POST", {
            "prompt": PROMPT, "intent": "deck", "template": PRESET, "gallery_id": GALLERY,
            "blocks": BLOCKS, "content": dict(COPY), "primary": PRIMARY, "font": "serif",
            "tone": "techy", "quiet_llm": True,
        })
        assert generated["ok"] is True
        original = Path(generated["project"])
        original_html = (original / "output.html").read_text(encoding="utf-8")
        assert pages_of(original_html) == [
            ("cover", "cover"), ("problem", "statement"), ("solution", "tiles"),
            ("metrics", "stats"), ("ending", "close"),
        ]

        saved = request(server.base_url, "/api/playbooks", "POST", {
            "project": original.name, "name": "智澜 · 客户标准版",
            "description": "白底，六步讲完", "tags": ["发布会", "标准方案"],
        }, expected=201)
        item = saved["item"]
        pid = item["id"]
        assert pid.startswith("pb-")
        stored = server.output_root / ".library" / "playbooks" / pid / "playbook.json"
        assert stored.is_file(), "方案要落在输出目录的 .library/playbooks 里"
        assert json.loads(stored.read_text(encoding="utf-8"))["gallery_id"] == GALLERY

        listed = request(server.base_url, "/api/playbooks")
        assert [entry["id"] for entry in listed["items"]] == [pid]
        fetched = request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid))["item"]
        assert fetched["name"] == "智澜 · 客户标准版" and fetched["style"]["primary"] == PRIMARY

        # 一键复用：不给任何参数 → 原样重出一个新 Project
        once = request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid) + "/apply", "POST", {})
        assert once["ok"] is True and once["playbook_id"] == pid
        reused = Path(once["project"])
        assert reused.name != original.name
        reused_html = (reused / "output.html").read_text(encoding="utf-8")
        assert reused_html == original_html, "一键复用应还原同一份产物"
        reused_state = json.loads((reused / ".foxstate.json").read_text(encoding="utf-8"))
        assert reused_state["composition"]["playbook_id"] == pid, "产物要留下来源方案"
        after_once = request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid))["item"]
        assert after_once["usage_count"] == 1 and after_once["last_used_at"]

        # 换客户：新需求 + 新主色/字体 + 覆盖品牌名
        twice = request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid) + "/apply", "POST",
                        new_prompt_body())
        reskinned = Path(twice["project"])
        assert reskinned != reused and twice["intent"] == "deck" and twice["preset_id"] == PRESET
        html = (reskinned / "output.html").read_text(encoding="utf-8")
        text = page_text(html)
        assert pages_of(html) == pages_of(original_html), "复用方案仍走同一套页面版式"
        assert "#B4530A" in html and PRIMARY not in html
        assert "新月咖啡" in text and "智澜" not in text and "把温度留给生活" not in text
        state = json.loads((reskinned / ".foxstate.json").read_text(encoding="utf-8"))
        assert state["style_overrides"] == {"primary": "#B4530A", "font": "sans", "tone": "techy"}
        assert state["composition"]["playbook_id"] == pid
        assert request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid))["item"]["usage_count"] == 2

        # 通用 /api/generate 也认 playbook_id（结构化 API 不被专用端点垄断）
        third = request(server.base_url, "/api/generate", "POST",
                        {"playbook_id": pid, "quiet_llm": True, "primary": "#7C3AED"})
        assert third["playbook_id"] == pid and third["intent"] == "deck"
        third_state = json.loads((Path(third["project"]) / ".foxstate.json").read_text(encoding="utf-8"))
        assert third_state["composition"]["playbook_id"] == pid
        assert third_state["brief"]["brief"]["content"]["headline"] == "把温度留给生活"
        assert request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid))["item"]["usage_count"] == 3

        # 编辑
        updated = request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid), "PATCH",
                          {"name": "智澜 · 客户标准版 v2", "style": {"font": "sans"}})
        assert updated["item"]["name"] == "智澜 · 客户标准版 v2"
        assert updated["item"]["style"] == {"primary": PRIMARY, "font": "sans", "tone": "techy"}
        assert updated["item"]["usage_count"] == 3
        assert request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid))["item"]["name"].endswith("v2")

        # 删除
        removed = request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid), "DELETE")
        assert removed["ok"] is True
        assert request(server.base_url, "/api/playbooks")["items"] == []
        missing = request(server.base_url, "/api/playbooks/" + urllib.parse.quote(pid), expected=404)
        assert missing["error"]["code"] == "playbook_not_found"
        assert not stored.exists()
        # 删方案不删已经生成出来的产物
        assert (original / "output.html").is_file() and (reskinned / "output.html").is_file()


def test_http_playbook_error_paths(tmp_path: Path, workbench_server) -> None:
    with workbench_server as server:
        bad = request(server.base_url, "/api/playbooks", "POST", {"name": "", "prompt": "p"}, expected=400)
        assert bad["error"]["code"] == "playbook_name_required"
        no_preset = request(server.base_url, "/api/playbooks", "POST",
                            {"name": "x", "prompt": "p", "template": "ghost"}, expected=400)
        assert no_preset["error"]["code"] == "playbook_template_invalid"
        unknown_project = request(server.base_url, "/api/playbooks", "POST",
                                  {"project": "html9n-nope", "name": "x"}, expected=404)
        assert unknown_project["error"]["code"] == "project_not_found"
        unknown = request(server.base_url, "/api/playbooks/pb-nope/apply", "POST", {}, expected=404)
        assert unknown["error"]["code"] == "playbook_not_found"
        invalid = request(server.base_url, "/api/generate", "POST",
                          {"playbook_id": "pb-nope", "quiet_llm": True}, expected=404)
        assert invalid["error"]["code"] == "playbook_not_found"
        assert request(server.base_url, "/api/playbooks")["items"] == []


def test_http_job_path_accepts_a_playbook_and_records_use(tmp_path: Path, workbench_server) -> None:
    with workbench_server as server:
        item = request(server.base_url, "/api/playbooks", "POST", {
            "name": "快速发布方案", "prompt": "为「青禾」做一份产品介绍落地页，突出本地优先、离线可用。",
            "intent": "landing", "template": "fox-pixel-garden", "primary": "#0F766E", "font": "sans",
            "content": {"brand": "青禾", "headline": "把数据留在自己手里"},
            "blocks": ["hero", "features", "cta_footer"],
        }, expected=201)["item"]
        submitted = request(server.base_url, "/api/jobs", "POST",
                            {"playbook_id": item["id"], "quiet_llm": True}, expected=202)
        job_id = submitted["job"]["id"]
        deadline = time.time() + 90
        job = {}
        while time.time() < deadline:
            job = request(server.base_url, "/api/jobs/" + job_id)
            if job.get("status") not in {"queued", "running"}:
                break
            time.sleep(0.1)
        assert job.get("status") == "succeeded", job
        result = job["result"]
        assert result["playbook_id"] == item["id"]
        work = Path(result["project"])
        assert (work / "output.html").is_file()
        state = json.loads((work / ".foxstate.json").read_text(encoding="utf-8"))
        assert state["composition"]["playbook_id"] == item["id"]
        html = (work / "output.html").read_text(encoding="utf-8")
        assert "青禾" in html and "#0F766E" in html
        # 后台任务真的用了方案参数，并且在完成后记了一次使用
        assert request(server.base_url, "/api/playbooks/" + urllib.parse.quote(item["id"]))["item"]["usage_count"] == 1


# ------------------------------------------------------------------ 5. M4 评审补上的门禁
def test_capture_accepts_import_adopted_projects(tmp_path: Path) -> None:
    """Word / PDF / PPTX 采纳生成的 Project：selection_mode 是 docx/pdf/pptx，只是留痕。"""
    work = make_project(tmp_path / "output")
    state_path = work / ".foxstate.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["composition"]["selection_mode"] = "docx"
    state["composition"]["blocks"] = [
        {"id": "doc-section-1", "kind": "sections", "heading": "一、背景", "content": "客户现在分散在三个团队。"},
    ]
    state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    item = PlaybookStore(tmp_path / "library").capture(work, name="从 Word 来的方案")
    assert item["selection_mode"] == "custom", "非法的导入留痕值不能把采集整条卡死"
    assert item["source"]["selection_mode"] == "docx", "原始来源如实保留"
    assert item["blocks"] == state["composition"]["blocks"], "导入拆出来的结构化区块必须整块留住"
    resolved = resolve_apply(item, {})
    assert resolved["blocks"] == state["composition"]["blocks"]
    assert resolved["selection_mode"] == "custom"


def test_capture_reads_font_from_matched_by_when_tokens_lack_it(tmp_path: Path) -> None:
    project = tmp_path / "html9n-legacy-font"
    project.mkdir()
    (project / pipeline.STATE_FILE).write_text(json.dumps({
        "prompt": "做一个产品介绍演示", "intent": "deck", "preset_id": "fox-swiss-signal",
        "preset": {"tokens": {"primary": "#173C8F"}},
        "preset_matched_by": "瑞士国际主义 · 极客 +字体(mono)",
        "composition": {"blocks": ["cover"], "selection_mode": "custom"},
    }, ensure_ascii=False), encoding="utf-8")
    item = PlaybookStore(tmp_path / "library").capture(project)
    assert item["style"]["font"] == "mono"


def test_caller_copy_list_and_structured_pages_reach_brief() -> None:
    """0.9.12 新分支：调用方给的 list/dict（must_have、图表、逐页结构化内容）优先于引擎结果。"""
    result = {"brief": {"content": {"must_have": ["引擎抽的"], "headline": "旧标题"}}}
    pipeline._apply_caller_copy(result, {
        "must_have": ["调用方给的要点", "第二条"],
        "charts": [{"label": "本周", "value": 42}],
        "pages": {
            "chart": [{"label": "周一", "value": 120}],
            "solution": "新卖点",
            "metrics": {"items": [{"value": "42%", "label": "留存"}]},
        },
    })
    content = result["brief"]["content"]
    assert content["must_have"] == ["调用方给的要点", "第二条"]
    assert content["charts"] == [{"label": "本周", "value": 42}]
    assert content["headline"] == "旧标题", "调用方没给的字段保持引擎结果"
    assert content["pages"]["chart"] == [{"label": "周一", "value": 120}]
    assert content["pages"]["metrics"] == {"items": [{"value": "42%", "label": "留存"}]}
    assert content["pages"]["solution"] == "新卖点"
    # 空 list / dict 不算显式要求：不能把已有内容清空
    pipeline._apply_caller_copy(result, {"must_have": [], "charts": {}, "pages": {"chart": "   "}})
    assert content["must_have"] == ["调用方给的要点", "第二条"]
    assert content["charts"] == [{"label": "本周", "value": 42}]
    assert content["pages"]["chart"] == [{"label": "周一", "value": 120}]


def test_caller_supplied_list_copy_beats_engine_extraction_end_to_end(tmp_path: Path) -> None:
    """一句话 bare prompt 引擎抽不出要点；调用方给的 must_have 必须真的画到页面上。"""
    generated = pipeline.run_expert(
        "做一份产品介绍演示", output=str(tmp_path), quiet_llm=True, template=PRESET,
        intent_override="deck",
        composition={
            "gallery_id": GALLERY, "blocks": list(BLOCKS), "selection_mode": "custom",
            "content": {"brand": "青禾", "headline": "把数据留在自己手里",
                        "problem": "客户数据散落在好几个表格里，每次汇报都要重新核对。",
                        "must_have": ["只讲本地优先", "数据自己保管", "断网也能导出",
                                      "月活 1.2 万", "售价 199 元", "30 天待机"]},
        },
    )
    html = (Path(generated["work"]) / "output.html").read_text(encoding="utf-8")
    text = page_text(html)
    for needle in ("只讲本地优先", "数据自己保管", "断网也能导出", "月活", "199", "30 天",
                   "客户数据散落在好几个表格里"):
        assert needle in text, f"调用方给的文案没有上版：{needle}"
    assert "【待补充】" not in text


def test_memory_brand_cannot_override_explicit_copy(tmp_path: Path, workbench_server) -> None:
    """记忆里的品牌不能在调用方明确给了 brand 时盖上来（显式要求 > Project Memory）。"""
    from htmlninefox import project_memory

    with workbench_server as server:
        project_memory.ProjectMemoryStore(server.output_root).save({"profile": {"brand": "旧品牌"}})
        data = request(server.base_url, "/api/generate", "POST", {
            "prompt": "做一份面向门店伙伴的产品介绍演示，讲三件事：本地优先、离线可用、数据自己保管。",
            "intent": "deck", "template": PRESET, "gallery_id": GALLERY, "blocks": BLOCKS,
            "content": {"brand": "青禾科技"}, "quiet_llm": True,
        })
        work = Path(data["project"])
        html = (work / "output.html").read_text(encoding="utf-8")
        text = page_text(html)
        assert "青禾科技" in text, "调用方明确给的品牌必须上版"
        assert "旧品牌" not in text, "记忆里的品牌盖住了明确给的品牌"
        state = json.loads((work / ".foxstate.json").read_text(encoding="utf-8"))
        covered = {entry.get("field") for entry in (state.get("memory_applied") or {}).get("covered", [])}
        assert "brand" in covered


def test_playbook_apply_respects_explicit_intent_and_passthrough_fields(tmp_path: Path, workbench_server) -> None:
    with workbench_server as server:
        item = request(server.base_url, "/api/playbooks", "POST", {
            "name": "意图可覆盖", "prompt": "做一份产品介绍", "intent": "landing",
            "template": "fox-pixel-garden", "content": {"brand": "青禾", "headline": "本地优先"},
        }, expected=201)["item"]
        assert resolve_apply(item, {"intent": "poster"})["intent"] == "poster"
        result = request(server.base_url, "/api/generate", "POST", {
            "playbook_id": item["id"], "intent": "poster", "quiet_llm": True,
        })
        assert result["playbook_id"] == item["id"]
        assert result["intent"] == "poster", "请求显式 intent 应优先于方案的 landing"
        state = json.loads((Path(result["project"]) / ".foxstate.json").read_text(encoding="utf-8"))
        assert state["composition"]["playbook_id"] == item["id"]
