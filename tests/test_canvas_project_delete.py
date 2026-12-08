"""Browser regression tests for deleting canvas project nodes."""

from __future__ import annotations

from playwright.sync_api import sync_playwright


def test_missing_project_can_be_removed_from_canvas(workbench_server):
    with workbench_server as server:
        base = server.base_url
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.goto(base + "/")
            page.evaluate("localStorage.clear()")
            page.reload()
            # 首屏要等好几趟网络才落定（allowNodeEnter 在初始化末尾才置位）。以前固定等 300 毫秒：
            # 没落定就加节点，初始化收尾时的 timeline() 会把删除提示盖回默认文案——所谓三次 flake 就是它
            page.wait_for_function("typeof allowNodeEnter !== 'undefined' && allowNodeEnter === true")
            output_id = page.evaluate("""() => {
                const node = addNode('output', 620, 220, {
                    title: '已失效产物',
                    project_name: 'missing-project',
                    intent: 'landing',
                    preset_id: 'fox-pixel-garden',
                    revision: 0,
                });
                select(node.id);
                return node.id;
            }""")
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator("#inspector .btn-danger-ghost").click()

            page.wait_for_function(
                "document.querySelector('#tl-status').textContent.includes('已从画布移除')",
                timeout=15000)
            assert page.evaluate("id => !nodes.some(node => node.id === id)", output_id)
            assert "已从画布移除" in page.locator("#tl-status").inner_text()
            browser.close()
