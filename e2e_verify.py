"""e2e_verify.py · 发布验收：生成 5 类内容 + 反馈迭代 + Web 工作台截图

运行：python e2e_verify.py
输出：e2e-shots/*.png + 控制台验收结果

默认**不**写 assets/screenshots/v<version>/。那是已发布版本的发布物目录，
每次跑验收都往里覆盖截图会让「跑过一次测试」悄悄改掉仓库里的发布资源。
需要重拍发布截图时显式开启：HTMLNINEFOX_E2E_RELEASE_SHOTS=1
"""

from __future__ import annotations

import asyncio
import os
import shutil
import sys
import threading
import time
from pathlib import Path

from htmlninefox import __version__, pipeline
from htmlninefox.server import app as server_app

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "e2e-shots"
SHOTS.mkdir(exist_ok=True)
# 发布截图只在校验脚本里、且显式开启时才落盘。默认空字符串表示「本次不重拍」，
# 于是 RELEASE_SHOTS 下的写入是 no-op —— 用一个不存在的目录比 mkdir 更安全。
_WRITE_RELEASE_SHOTS = bool(os.environ.get("HTMLNINEFOX_E2E_RELEASE_SHOTS"))
RELEASE_SHOTS = (
    HERE / "assets" / "screenshots" / f"v{__version__}"
    if _WRITE_RELEASE_SHOTS
    else HERE / "e2e-shots" / ".release-disabled"
)
OUT = HERE / "e2e-output"

PROMPTS = [
    ("landing", "做一个 SaaS 落地页，品牌「狐构」，主推 AI 创作工具，目标用户是设计师"),
    ("dashboard", "做一个运营数据看板，深色，展示订单和KPI"),
    ("deck", "做一个发布会 PPT，主题是 AI-native 创作工具狐构"),
    ("poster", "设计一张活动宣传海报，鲜艳活力"),
    ("archdoc", "写一份狐构技术方案文档，包含架构图"),
]

results = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"[{'✓' if ok else '✗'}] {name}" + (f"  {detail}" if detail else ""))


def start_server(output_root: Path, port=8640):
    output_root.mkdir(parents=True, exist_ok=True)
    server_app._OUTPUT_ROOT = output_root
    from htmlninefox.server.app import ThreadingHTTPServer, _Handler
    srv = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{port}", srv


async def main():
    # ---------- 1. CLI 流水线：5 类内容 ----------
    outputs = {}
    for intent, prompt in PROMPTS:
        r = pipeline.run_expert(prompt, output=str(OUT), quiet_llm=True)
        outputs[intent] = r["work"]
        html = (r["work"] / "output.html").read_text(encoding="utf-8")
        # HTML doctype 大小写不敏感：原生 generators 用小写 <!doctype html>，
        # 而可选的 templates 家族（templates/landing.html 等）用大写 <!DOCTYPE html>。
        # 装/不装 jinja2 会走到不同渲染路径，这里必须大小写无关地判断，
        # 否则「templates」extra 一装，验收门禁就假失败。
        check(f"生成 {intent}", html[:15].lower().startswith("<!doctype html>") and len(html) > 3000,
              f"{len(html)}B · {r['preset_id']} · {r['route_decision']}")

    # ---------- 2. 反馈迭代（真实变化）----------
    work = outputs["landing"]
    before = (work / "output.html").read_text(encoding="utf-8")
    fb = pipeline.run_feedback(str(work), "颜色再深一点，标题大一点", revise=True)
    after = (work / "output.html").read_text(encoding="utf-8")
    check("反馈迭代 rev1", fb.get("ok") and before != after,
          f"rules={fb.get('applied_rules')}")
    fb2 = pipeline.run_feedback(str(work), "参考 vercel", revise=True)
    check("反馈迭代 rev2（参考预设切换）", fb2.get("ok") and fb2.get("revision") == 2)

    # ---------- 3. Playwright 截图 ----------
    from playwright.async_api import async_playwright
    # HTMLNINEFOX_E2E_CHANNEL=msedge validates the real system Edge engine
    # (WebView2-equivalent) instead of the bundled Chromium.
    # HTMLNINEFOX_E2E_ENGINE=webkit validates the Safari engine (S18).
    engine = (os.environ.get("HTMLNINEFOX_E2E_ENGINE") or "chromium").lower()
    channel = os.environ.get("HTMLNINEFOX_E2E_CHANNEL") or None
    async with async_playwright() as p:
        if engine == "webkit":
            browser = await p.webkit.launch()
        else:
            browser = await p.chromium.launch(channel=channel)

        for intent, _ in PROMPTS:
            page = await browser.new_page(viewport={"width": 1440, "height": 900})
            await page.goto((outputs[intent] / "output.html").as_uri())
            await page.wait_for_timeout(600)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            # 环境动效定格：验收截图是终态文档，视口外卡片不留在未显形状态
            await page.evaluate(
                "() => document.querySelectorAll('.fox-reveal')"
                ".forEach(el => el.classList.add('fox-in'))")
            await page.wait_for_timeout(200)
            await page.screenshot(path=SHOTS / f"{intent}.png")
            check(f"截图 {intent}", not errors and (SHOTS / f"{intent}.png").exists())
            await page.close()

        # deck 翻页交互验证（设计系统把翻页计数放在 data-fox-chrome，不做文本节点）
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        await page.goto((outputs["deck"] / "output.html").as_uri())
        await page.keyboard.press("ArrowRight")
        await page.wait_for_timeout(600)
        cur = await page.get_attribute(".counter", "data-fox-chrome") or await page.text_content(".counter")
        check("deck 翻页交互", bool(cur and cur.strip().startswith("02 /")), f"page={cur}")
        await page.screenshot(path=SHOTS / "deck-page2.png")
        await page.close()

        # 无限画布工作台 UI（使用隔离输出目录，不读取或覆盖用户快照）
        workbench_root = OUT / f"workbench-{time.time_ns()}"
        workbench_root.mkdir(parents=True, exist_ok=True)
        shutil.copytree(outputs["deck"], workbench_root / "export-deck")
        base, srv = start_server(workbench_root)
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        page_errors = []
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        try:
            await page.goto(base + "/")
            await page.wait_for_function("typeof allowNodeEnter !== 'undefined' && allowNodeEnter === true", timeout=15000)
            await page.wait_for_timeout(400)
            kinds = await page.evaluate("nodes.map(node => node.kind)")
            seeded = kinds.count("ws") == 1 and kinds.count("requirement") == 1
            nav_count = await page.locator(".workspace-nav-item").count()
            check("工作区列表与预置场景", seeded and nav_count == 1, f"kinds={kinds}")

            point = await page.evaluate("""() => {
                const ws = nodes.find(node => node.kind === 'ws');
                const rect = viewport.getBoundingClientRect();
                return {
                    x: Math.min(rect.right - 80, rect.left + camera.x + (ws.x + ws.w - 110) * camera.z),
                    y: Math.min(rect.bottom - 80, rect.top + camera.y + (ws.y + ws.h - 90) * camera.z),
                };
            }""")
            before = await page.evaluate("""() => {
                const ws=nodes.find(node=>node.kind==='ws'), req=nodes.find(node=>node.kind==='requirement');
                return {wx:ws.x, wy:ws.y, rx:req.x, ry:req.y};
            }""")
            await page.mouse.move(point["x"], point["y"])
            await page.mouse.down()
            await page.mouse.move(point["x"] + 96, point["y"] + 64, steps=8)
            await page.mouse.up()
            after = await page.evaluate("""() => {
                const ws=nodes.find(node=>node.kind==='ws'), req=nodes.find(node=>node.kind==='requirement');
                return {wx:ws.x, wy:ws.y, rx:req.x, ry:req.y};
            }""")
            dx, dy = after["wx"] - before["wx"], after["wy"] - before["wy"]
            moved_together = dx != 0 and dy != 0 and after["rx"] - before["rx"] == dx and after["ry"] - before["ry"] == dy
            check("工作区整体拖动", moved_together, f"delta=({dx},{dy})")

            await page.locator(".workspace-nav-edit").first.click()
            await page.fill("#workspace-name", "品牌官网工作区")
            await page.locator(".workspace-color").nth(2).click()
            renamed = await page.evaluate("nodes.find(node=>node.kind==='ws').title")
            color = await page.evaluate("nodes.find(node=>node.kind==='ws').data.color")
            check("工作区重命名与颜色", renamed == "品牌官网工作区" and color == "#E07A3F", f"{renamed} · {color}")

            await page.locator("header.topbar .topbar-more > summary").click()
            await page.get_by_role("menu").get_by_role("button", name="新建工作区").click()
            nav_count = await page.locator(".workspace-nav-item").count()
            status = await page.text_content("#tl-status")
            check("多工作区导航与独立进度", nav_count == 2 and "0 素材" in (status or ""), f"nav={nav_count} · {status}")

            templates = await page.evaluate("fetch('/api/templates').then(response=>response.json()).then(data=>data.items)")
            ids = {item["id"] for item in templates}
            required = {"fox-pixel-garden", "fox-duotone-studio", "fox-editorial-ink", "fox-swiss-signal", "fox-soft-silver"}
            check("11 套真实视觉系统", len(templates) >= 11 and required <= ids, f"templates={len(templates)}")
            await page.click('.tab[data-tab="styles"]')
            await page.wait_for_timeout(900)
            theme_before = await page.get_attribute("html", "data-theme")
            await page.click("#btn-theme")
            theme_after = await page.get_attribute("html", "data-theme")
            stored_theme = await page.evaluate("localStorage.getItem('fox-ui-theme')")
            check("像素花园双主题", theme_before == "pixel-paper" and theme_after == "pixel-night" and stored_theme == "pixel-night", f"{theme_before} -> {theme_after}")
            await page.screenshot(path=SHOTS / f"workbench-v{__version__}-night.png")
            if _WRITE_RELEASE_SHOTS:
                await page.screenshot(path=RELEASE_SHOTS / "workbench-night.png")
            await page.click("#btn-theme")
            await page.screenshot(path=SHOTS / f"workbench-v{__version__}-paper.png")
            if _WRITE_RELEASE_SHOTS:
                await page.screenshot(path=RELEASE_SHOTS / "workbench-overview.png")

            export_node = await page.evaluate("""() => {
                const ws = activeWorkspace();
                const node = addNode('output', ws.x + ws.w + 70, ws.y + 30, {
                    workspaceId:ws.id, title:'发布会 · 可交付产物', project_name:'export-deck',
                    preview_url:'/output/export-deck/output.html', intent:'deck',
                    preset_id:'fox-pixel-garden', revision:0, feedback:[],
                });
                select(node.id);
                return node.id;
            }""")
            await page.get_by_role("button", name="导出 PDF / PNG").click()
            await page.wait_for_selector("#export-analysis .export-score", timeout=10000)
            export_summary = await page.text_content("#export-analysis")
            check("导出中心真实分页分析", "独立页面" in (export_summary or ""), f"node={export_node}")
            await page.fill("#export-pages", "1")
            await page.click("#export-start")
            await page.wait_for_selector("#export-result .export-file", timeout=30000)
            exported = list((workbench_root / "export-deck" / "exports").glob("*/page-01.png"))
            report = list((workbench_root / "export-deck" / "exports").glob("*/export-report.json"))
            check("工作台 PNG 导出与报告", bool(exported and report), f"files={len(exported)}")
            await page.screenshot(path=SHOTS / f"export-center-v{__version__}.png")
            if _WRITE_RELEASE_SHOTS:
                await page.screenshot(path=RELEASE_SHOTS / "export-center.png")
            check("工作台无 JS 错误", not page_errors, "; ".join(page_errors[:3]))
        finally:
            srv.shutdown()
            srv.server_close()
        await browser.close()

    # ---------- 汇总 ----------
    fails = [r for r in results if not r[1]]
    print(f"\n{'=' * 50}\n验收结果：{len(results) - len(fails)}/{len(results)} 通过")
    if fails:
        for name, _, detail in fails:
            print(f"  ✗ {name}  {detail}")
        sys.exit(1)
    print("全部通过 ✅")


if __name__ == "__main__":
    asyncio.run(main())
