# -*- coding: utf-8 -*-
"""README 配图：v0.9.11「所选即所得 + 产物里的话只来自用户」的真实截图。

  1. before-after.png    同一句需求，上一提交（v0.9.10）和现在的产物并排：
                         以前是写死的「Your Product / 产品界面预览区」与九尾狐广告页，现在只说用户的话
  2. six-intents.png     六类产物各一页，内容全部来自那句需求
  3. picked-pages.png    选了画廊模板后：版式与深色带进产物，有内容的换上你的话，没内容的页出「【待补充】」

「以前」那一半由上一提交的代码（git archive HEAD 导出到 .tmp/head/）真实渲染；
本地没有这份导出时只出后两张。全部输出落进 .tmp/ 沙盒，不触碰用户真实目录。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

PORT = 8798
BASE = f"http://127.0.0.1:{PORT}"
ROOT = Path(__file__).resolve().parents[1]
HEAD_TREE = ROOT / ".tmp" / "head"
RENDER_OLD = ROOT / ".tmp" / "post0911" / "render_old.py"
SHOTS = ROOT / "assets" / "screenshots" / "v0.9.11"
TMP = ROOT / ".tmp" / "post0911"
SHOTS.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)
SANDBOX_OUT = ROOT / ".tmp" / "xhs-serve-out"

RICH = {
    "deck": "做一个发布会 PPT，主题是「暖行」智能保温杯，316 不锈钢内胆，12 小时保温，售价 199 元，30 天待机",
    "landing": "做一个「暖行」智能保温杯的产品官网，316 不锈钢内胆，12 小时保温，售价 199 元，30 天待机",
    "dashboard": "做一个销售数据看板，月活 1.2 万，转化率 4.6%，客单价 199 元，复购率 30%",
    "poster": "做一张读书会海报，主题是「慢读一夜」，3 月 12 日 19:00 开始，地点杭州良渚文化艺术中心，限额 80 人",
    "doc": "做一份项目方案文档，主题是「门店数字化改造」，分 3 个阶段，周期 12 周，覆盖 200 家门店",
    "archdoc": "做一份订单系统的架构文档，主题是「统一订单中台」，日均 100 万单，峰值 5000 单每秒",
}
ONE = {"landing": "做一个智能水杯的产品官网", "deck": "做一个智能水杯的产品官网发布会"}
BG = "#E9E6DE"


def post(path: str, body: dict, timeout: int = 300) -> dict:
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def settle(page) -> None:
    page.add_style_tag(content=".fox-toast{display:none!important}")
    page.wait_for_timeout(1200)


def shot_page(page, html_path: Path, index: int, scroll_y: int = 0) -> Image.Image:
    """定尺产物翻到第 index 页（从 0 数，用真实翻页键）或长页滚到 scroll_y 后截图。"""
    page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
    page.wait_for_timeout(500)
    for _ in range(index):
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(140)
    if scroll_y:
        page.evaluate(f"window.scrollTo(0, {scroll_y})")
        page.wait_for_timeout(400)
    settle(page)
    path = TMP / "frame.png"
    page.screenshot(path=str(path))
    return Image.open(path).convert("RGB").crop((0, 0, 1280, 760))


def grid(cells: list[Image.Image], columns: int, cell=(640, 380), gap=8) -> Image.Image:
    rows = -(-len(cells) // columns)
    sheet = Image.new("RGB", (columns * (cell[0] + gap) - gap, rows * (cell[1] + gap) - gap), BG)
    for i, image in enumerate(cells):
        sheet.paste(image.resize(cell, Image.LANCZOS),
                    ((i % columns) * (cell[0] + gap), (i // columns) * (cell[1] + gap)))
    return sheet


def main() -> int:
    if SANDBOX_OUT.exists():
        shutil.rmtree(SANDBOX_OUT, ignore_errors=True)
    SANDBOX_OUT.mkdir(parents=True, exist_ok=True)
    log = open(TMP / "serve.log", "wb")
    proc = subprocess.Popen(
        [sys.executable, "-I", "-m", "htmlninefox", "serve", "--host", "127.0.0.1", "--port", str(PORT),
         "--output", str(SANDBOX_OUT)], cwd=str(ROOT), stdout=log, stderr=log)
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen(BASE + "/api/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(1)
        else:
            raise RuntimeError("server not healthy")

        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 760})
            made = {}
            for intent, prompt in RICH.items():
                made[intent] = post("/api/generate", {"prompt": prompt, "intent": intent, "quiet_llm": True})
                print(intent, "→", made[intent].get("project_name"), made[intent].get("preset_id"))

            # 2. 六类各一页
            order = [("landing", 0, 0), ("deck", 2, 0), ("dashboard", 0, 0),
                     ("poster", 0, 0), ("doc", 1, 0), ("archdoc", 0, 0)]
            cells = [shot_page(page, Path(made[intent]["project"]) / "output.html", idx, sy)
                     for intent, idx, sy in order]
            grid(cells, 3).save(SHOTS / "six-intents.png", optimize=True)
            print("saved six-intents.png")

            # 顺手拍一下官网的定价页（验证单价改大号数字卡的效果），仅落 .tmp 目检
            shot_page(page, Path(made["landing"]["project"]) / "output.html", 0, scroll_y=760 * 3).save(
                TMP / "landing-pricing-check.png")
            # 顺手拍一下发布会封面（验证 brand_line 无尾点），仅落 .tmp 目检
            shot_page(page, Path(made["deck"]["project"]) / "output.html", 0, 0).save(
                TMP / "deck-cover-check.png")

            # 3. 选中的模板带着版式、配色与深色进产物
            picked = post("/api/generate", {
                "prompt": RICH["deck"], "intent": "deck", "quiet_llm": True,
                "gallery_id": "guizang-editorial-ink", "selection_mode": "template"})
            print("picked →", picked.get("project_name"), picked.get("preset_id"))
            path = Path(picked["project"]) / "output.html"
            # 第 0 页封面、第 1 页问题（待补充提示版）、第 2 页卖点（选定版式+你的内容）、第 4 页几个数字
            grid([shot_page(page, path, 0), shot_page(page, path, 1),
                  shot_page(page, path, 2), shot_page(page, path, 4)], 2).save(
                SHOTS / "picked-pages.png", optimize=True)
            print("saved picked-pages.png")

            # 1. 以前（v0.9.10） / 现在（v0.9.11）
            if (HEAD_TREE / "htmlninefox" / "generators" / "deck.py").is_file() and RENDER_OLD.is_file():
                old_dir = TMP / "old"
                old_dir.mkdir(exist_ok=True)
                subprocess.run([sys.executable, "-I", str(RENDER_OLD), str(HEAD_TREE), str(old_dir)],
                               cwd=str(ROOT), check=True)
                old_landing_img = shot_page(page, old_dir / "landing.html", 0)
                old_deck_img = shot_page(page, old_dir / "deck.html", 1)  # 第 2 页就是以前的九尾狐广告页
                fresh_l = post("/api/generate", {"prompt": ONE["landing"], "intent": "landing", "quiet_llm": True})
                new_landing_img = shot_page(page, Path(fresh_l["project"]) / "output.html", 0)
                fresh_d = post("/api/generate", {"prompt": ONE["deck"], "intent": "deck", "quiet_llm": True})
                new_deck_img = shot_page(page, Path(fresh_d["project"]) / "output.html", 0)
                # 上排：以前（官网 + 发布会第 2 页）；下排：现在（同一句需求生成的官网 + 发布会）
                grid([old_landing_img, old_deck_img, new_landing_img, new_deck_img], 2).save(
                    SHOTS / "before-after.png", optimize=True)
                # 单帧也留到 .tmp/post0911 给后面小红书配图复用
                old_landing_img.save(TMP / "old-landing.png")
                old_deck_img.save(TMP / "old-deck-p2.png")
                new_landing_img.save(TMP / "new-landing-one.png")
                new_deck_img.save(TMP / "new-deck-one.png")
                print("saved before-after.png")
            else:
                print("skip before-after.png（没有 .tmp/head 导出）")
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
        shutil.rmtree(SANDBOX_OUT, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
