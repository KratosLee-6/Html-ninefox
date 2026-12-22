"""0.9.12 方案库的浏览器门禁：按钮真的连到后端，人在界面上能存、能改、能删。

后端门禁（tests/test_playbooks.py）证明 API 与产物对；这一条证明「人点得到」：
更多菜单 → 方案库 → 从产物存为方案 → 一键复用 → 调整后换客户 → 从检查器再存 →
删除。全程收集 pageerror，为零才算过。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

from test_playbooks import (
    BLOCKS, COPY, GALLERY, PRESET, PRIMARY, PROMPT, pages_of, request,
)

READY = (
    "window.FoxPlaybooks && window.FoxWorkbenchUI && window.FoxProjects && window.FoxGeneration"
    " && window.FoxInteraction && typeof allowNodeEnter !== 'undefined' && allowNodeEnter === true"
    " && typeof bootFitTimer !== 'undefined' && bootFitTimer === null"
)


def _clear_toasts(page) -> None:
    """通知条会盖住弹窗右下角几秒；像点掉关闭按钮一样把它清掉，保证点击测的是目标按钮。"""
    page.evaluate("document.querySelectorAll('.fox-toast-close').forEach(button => button.click())")
    page.wait_for_function("!document.querySelector('.fox-toast.is-visible')", timeout=5000)


def _wait_saved(page, count: int) -> None:
    page.wait_for_function(
        "n => document.querySelectorAll('#playbook-list .playbook-card').length === n",
        arg=count, timeout=20000)


def _layout_of(html: str) -> list[tuple[str, str]]:
    return pages_of(html)


def test_ui_playbook_save_reuse_reskin_and_delete(workbench_server) -> None:
    with workbench_server as server:
        generated = request(server.base_url, "/api/generate", "POST", {
            "prompt": PROMPT, "intent": "deck", "template": PRESET, "gallery_id": GALLERY,
            "blocks": BLOCKS, "content": dict(COPY), "primary": PRIMARY, "font": "serif",
            "tone": "techy", "quiet_llm": True,
        })
        original = Path(generated["project"])
        original_html = (original / "output.html").read_text(encoding="utf-8")
        original_pages = pages_of(original_html)
        assert len(original_pages) == 5

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            errors: list[str] = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(server.base_url + "/")
            page.wait_for_function(READY, timeout=60000)
            assert page.evaluate("typeof window.FoxPlaybooks.apply === 'function'")

            # 入口在「更多项目操作」菜单里，普通宽度下不会把顶栏挤爆
            page.click(".topbar-more > summary")
            page.click(".topbar-more [data-action='openPlaybooks']")
            page.wait_for_selector("#playbook-modal:not([hidden])", timeout=10000)

            # 弹窗打开后就列出来源项目的产物
            page.wait_for_function(
                "name => [...document.querySelectorAll('#playbook-source option')].some(o => o.value === name)",
                arg=original.name, timeout=15000)
            page.select_option("#playbook-source", original.name)
            page.fill("#playbook-name", "智澜 · 客户标准版")
            page.fill("#playbook-desc", "白底，五页讲完")
            _clear_toasts(page)
            page.click("#playbook-save")
            _wait_saved(page, 1)
            card = page.locator("#playbook-list .playbook-card").first
            card_text = card.inner_text()
            for needle in ("智澜 · 客户标准版", "白底，五页讲完", "5 页", PRESET, GALLERY, PRIMARY):
                assert needle in card_text, f"方案卡片没显示 {needle!r}：{card_text!r}"
            assert page.inner_text("#playbook-count").strip() == "1 套"
            assert "已存入方案库" in page.inner_text("#playbook-save-status")
            # 存完自动打开调整面板，已填入方案的值
            page.wait_for_selector("#playbook-apply-card:not([hidden])", timeout=10000)
            assert page.is_visible("#playbook-apply-card")
            assert page.input_value("#playbook-apply-primary") == PRIMARY
            assert page.input_value("#playbook-apply-font") == "serif"
            assert page.input_value("#playbook-apply-tone") == "techy"
            assert page.is_checked("#playbook-apply-inherit")
            assert page.input_value("#playbook-apply-prompt") == PROMPT

            stored = request(server.base_url, "/api/playbooks")["items"]
            assert len(stored) == 1
            playbook = stored[0]
            assert playbook["name"] == "智澜 · 客户标准版" and playbook["source"]["project"] == original.name
            assert (server.output_root / ".library" / "playbooks" / playbook["id"] / "playbook.json").is_file()
            assert "白底，五页讲完" in card_text and "来自项目" in card_text

            # ---- 一键复用：真的是点击按钮，不是调用模块
            _clear_toasts(page)
            card.locator("[data-action='applyPlaybook']").click()
            page.wait_for_selector("#playbook-status.ok", timeout=120000)
            assert "已生成" in page.inner_text("#playbook-status")
            page.wait_for_function("document.querySelector('.playbook-card .playbook-usage').textContent.includes('1 次')", timeout=15000)
            # 列表整块重绘后焦点要回到同一张卡片的同一个动作上（不是掉到 body）
            page.wait_for_function(
                "document.activeElement && document.activeElement.dataset.action === 'applyPlaybook'"
                " && document.activeElement.dataset.id === document.querySelector('.playbook-card').dataset.playbookId",
                timeout=5000)
            projects = request(server.base_url, "/api/projects")["items"]
            assert len(projects) == 2
            reused_name = next(p["name"] for p in projects if p["name"] != original.name)
            reused = server.output_root / reused_name
            reused_html = (reused / "output.html").read_text(encoding="utf-8")
            assert reused_html == original_html, "一键复用应还原同一份产物"
            reused_state = json.loads((reused / ".foxstate.json").read_text(encoding="utf-8"))
            assert reused_state["composition"]["playbook_id"] == playbook["id"]
            assert reused_state["style_overrides"] == {"primary": PRIMARY, "font": "serif", "tone": "techy"}

            # 新产物真的落在画布成了 output 节点并且被选中；检查器里出现「存为方案」
            playbook_nodes = page.evaluate(
                "nodes.filter(n => n.kind === 'output' && n.data.playbook_id).map(n => ({project_name: n.data.project_name, playbook_id: n.data.playbook_id}))")
            assert len(playbook_nodes) == 1
            assert playbook_nodes[0]["project_name"] == reused_name
            assert playbook_nodes[0]["playbook_id"] == playbook["id"]
            assert page.locator("#inspector [data-action='savePlaybook']").count() == 1

            # ---- 调整后生成：换客户 + 换主色 + 换字体
            _clear_toasts(page)
            page.click("#playbook-list [data-action='adjustPlaybook']")
            page.wait_for_selector("#playbook-apply-card:not([hidden])", timeout=10000)
            page.fill("#playbook-apply-prompt", "为「新月咖啡」做一份新品介绍演示，主打冷萃、三种风味、限时上市，面向门店伙伴。")
            page.uncheck("#playbook-apply-inherit")
            page.fill("#playbook-apply-primary", "#B4530A")
            page.select_option("#playbook-apply-font", "sans")
            page.click("#playbook-apply-submit")
            page.wait_for_function("document.querySelector('.playbook-card .playbook-usage').textContent.includes('2 次')", timeout=120000)
            assert "已生成" in page.inner_text("#playbook-status")
            assert page.locator(".playbook-card .playbook-swatch-row span").first.inner_text().startswith(PRIMARY), (
                "改了主色只影响这一次生成的产物，方案库里的原方案不应该被悄悄改掉")

            projects = request(server.base_url, "/api/projects")["items"]
            assert len(projects) == 3
            latest = None
            for entry in projects:
                state = json.loads((server.output_root / entry["name"] / ".foxstate.json").read_text(encoding="utf-8"))
                if state["composition"].get("playbook_id") == playbook["id"] and state["style_overrides"].get("primary") == "#B4530A":
                    latest = server.output_root / entry["name"]
            assert latest is not None, "调整后生成的产物没有带上新的主色与来源方案"
            reskinned_html = (latest / "output.html").read_text(encoding="utf-8")
            assert pages_of(reskinned_html) == original_pages, "换客户换肤后版式必须还是方案那一套"
            assert "#B4530A" in reskinned_html and PRIMARY not in reskinned_html
            assert "新月咖啡" in reskinned_html and "智澜" not in reskinned_html
            assert "三种风味" in reskinned_html and "把温度留给生活" not in reskinned_html
            latest_state = json.loads((latest / ".foxstate.json").read_text(encoding="utf-8"))
            assert latest_state["style_overrides"] == {"primary": "#B4530A", "font": "sans", "tone": "techy"}
            assert request(server.base_url, "/api/playbooks/" + quote(playbook["id"]))["item"]["usage_count"] == 2

            # ---- 关掉弹窗后，从检查器再点「存为方案」：来源自动选中当前最新产物
            _clear_toasts(page)
            page.click("#playbook-modal [data-action='closePlaybooks']")
            page.wait_for_selector("#playbook-modal", state="hidden", timeout=10000)
            page.click("#inspector [data-action='savePlaybook']")
            page.wait_for_selector("#playbook-modal:not([hidden])", timeout=10000)
            page.wait_for_function(
                "name => document.querySelector('#playbook-source').value === name", arg=latest.name, timeout=10000)

            # ---- 删除：确认框确认后卡片消失，服务端清单空，已生成的产物还在
            page.once("dialog", lambda dialog: dialog.accept())
            _clear_toasts(page)
            page.click("#playbook-list [data-action='deletePlaybook']")
            page.wait_for_function("!document.querySelector('#playbook-list .playbook-card')", timeout=15000)
            assert "还没有方案" in page.inner_text("#playbook-list")
            assert page.evaluate("document.activeElement && document.activeElement.id") == "playbook-close", (
                "被删掉的那张卡片的按钮已经不在了，焦点应落到弹窗关闭按钮而不是 body")
            assert request(server.base_url, "/api/playbooks")["items"] == []
            assert (original / "output.html").is_file() and (latest / "output.html").is_file()

            # 窄屏下弹窗不横向溢出
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(250)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")

            assert not errors, f"方案库交互过程中出现未捕获的页面错误：{errors}"
            browser.close()
