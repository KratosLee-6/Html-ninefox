"""README 配图：v0.9.7–v0.9.10 开发批次的真实截图。

一次起本地服务（输出目录指向沙盒）：
  1. 生成一个多页站点，拍首页 + 详情页 + 关于页        -> site-pages.png（0.9.7）
  2. 市场面板整面墙（6 帧真实滚轮滚动拼成）            -> market-wall.png（0.9.8）
  3. 产品内放大预览弹层                                -> gallery-preview.png（0.9.10）
  4. 画廊六页拼图（直接开画廊文件逐页实拍）            -> gallery-pages.png（0.9.10）
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

PORT = 8797
BASE = f"http://127.0.0.1:{PORT}"
ROOT = Path(__file__).resolve().parents[1]
GALLERY = ROOT / "htmlninefox" / "templates" / "gallery"
SHOTS = ROOT / "assets" / "screenshots" / "v0.9.10"
TMP = ROOT / ".tmp" / "post"
SHOTS.mkdir(parents=True, exist_ok=True)
VIEW = {"width": 1280, "height": 806}


def post(path: str, body: dict, timeout: int = 300) -> dict:
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


log = open(TMP / "serve.log", "wb")
proc = subprocess.Popen(
    [sys.executable, "-I", "-m", "htmlninefox", "serve", "--host", "127.0.0.1", "--port", str(PORT),
     "--output", str(ROOT / ".tmp" / "xhs-serve-out")], cwd=str(ROOT), stdout=log, stderr=log)
try:
    for _ in range(60):
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=2) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(1)
    from playwright.sync_api import sync_playwright
    import importlib.util
    spec = importlib.util.spec_from_file_location("gallery_probe", ROOT / "scripts" / "gallery_probe.py")
    gp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gp)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        # 1. 多页站点
        made = post("/api/generate", {"prompt": "做一个智能水杯的产品官网", "site": True})
        site_dir = Path(made["project"]) / "site"
        slugs = ("index", "details", "about")
        page = browser.new_page(viewport=VIEW)
        tiles = {}
        for slug in slugs:
            page.goto((site_dir / f"{slug}.html").resolve().as_uri(), wait_until="networkidle")
            page.wait_for_timeout(700)
            page.screenshot(path=str(TMP / f"site-{slug}.png"))
            tiles[slug] = Image.open(TMP / f"site-{slug}.png").convert("RGB")
        W = 1280
        sheet = Image.new("RGB", (W, 760 + 12 + 372), "#E9E6DE")
        sheet.paste(tiles["index"].crop((0, 0, W, 760)), (0, 0))
        for i, slug in enumerate(("details", "about")):
            sheet.paste(tiles[slug].crop((0, 0, W, 764)).resize((634, 372), Image.LANCZOS), (i * 646, 772))
        sheet.save(SHOTS / "site-pages.png", optimize=True)
        print("site-pages.png", sheet.size, "preset:", made.get("preset_id"))

        # 2. 市场面板
        ui = browser.new_page(viewport={"width": 1440, "height": 960})
        ui.goto(BASE, wait_until="networkidle")
        ui.wait_for_timeout(2500)
        pal = ui.locator("#pal")
        ui.mouse.move(115, 520)
        frames, tops = [], []
        for i in range(6):
            if i:
                ui.mouse.wheel(0, 725)
            ui.wait_for_timeout(1500)
            tops.append(pal.evaluate("el => el.scrollTop"))
            path = TMP / f"wall-{i}.png"
            pal.screenshot(path=str(path))
            frames.append(Image.open(path).convert("RGB"))
        w, fh = frames[0].size
        wall = Image.new("RGB", (3 * w + 12, 2 * fh), "#E9E6DE")
        for i, im in enumerate(frames):
            wall.paste(im, ((i % 3) * (w + 6), (i // 3) * fh))
        wall.save(SHOTS / "market-wall.png", optimize=True)
        print("market-wall.png", wall.size, "tops:", tops)

        # 3. 预览弹层
        ui.evaluate("() => openGalleryPreview('guizang-editorial-ink', 'problem')")
        ui.wait_for_timeout(1700)
        x, y, mw, mh = [round(v) for v in ui.evaluate(
            "() => { const r = document.querySelector('.preview-modal').firstElementChild.getBoundingClientRect();"
            " return [r.x, r.y, r.width, r.height]; }")]
        ui.screenshot(path=str(TMP / "modal.png"))
        Image.open(TMP / "modal.png").convert("RGB").crop((x, y, x + mw, y + mh)).save(
            SHOTS / "gallery-preview.png", optimize=True)
        print("gallery-preview.png", (mw, mh))

        # 4. 画廊六页
        picks = [("guizang-editorial-ink", "problem"), ("pixel-garden-product", "hero"),
                 ("guizang-indigo-research", "demo"), ("fox-linear-doc", "api"),
                 ("guizang-dune-portfolio", "hero"), ("fox-vibrant-poster", "poster")]
        cell = (640, 380)
        grid = Image.new("RGB", (3 * cell[0] + 16, 2 * cell[1] + 8), "#E9E6DE")
        for i, (tid, pid) in enumerate(picks):
            page.goto((GALLERY / f"{tid}.html").resolve().as_uri(), wait_until="networkidle")
            page.add_style_tag(content="*{transition:none!important;animation:none!important}")
            page.wait_for_timeout(350)
            assert page.evaluate(gp.SHOW, [pid]), (tid, pid)
            page.wait_for_timeout(150)
            path = TMP / "gp.png"
            page.screenshot(path=str(path))
            grid.paste(Image.open(path).convert("RGB").crop((0, 0, 1280, 760)).resize(cell, Image.LANCZOS),
                       ((i % 3) * (cell[0] + 8), (i // 3) * (cell[1] + 8)))
        grid.save(SHOTS / "gallery-pages.png", optimize=True)
        print("gallery-pages.png", grid.size)
        browser.close()
finally:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
