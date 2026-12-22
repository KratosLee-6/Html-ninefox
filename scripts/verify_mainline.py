"""verify_mainline.py · 0.9.x 主线功能可用性巡检（真实 serve + 离线规则引擎）

测试套件绿 ≠ 真实服务可用。本脚本起真实 server（不配任何密钥，纯规则引擎），
对当前 main 的核心功能逐项真链验证，输出 PASS/FAIL 矩阵；任何 FAIL 退出码 1。

覆盖：health/capabilities · workflows(0.9.4) · analyze(tone+motion+core_message,
0.9.1/0.9.2) · tone 非法 400 · generate(tone+workflow 真产物) · recipe-run 徽章与
剧本留痕(0.9.1/0.9.4) · feedback hex → OKLCH 收域(0.9.5) · voice-profile learn(0.9.3)
· polish-slots 无 AI 照实说(0.9.2) · 画廊/模板 · PDF 导出 · **交付包字体子集
@font-face 实证(0.9.5 挂账收尾)** · 多页站点(0.9.7) · 方案库存→复用→换肤(0.9.12)。

**隔离纪律（2026-11-23 事故后立）**：巡检全程跑在一个一次性的沙盒目录里
（系统临时目录下 fox-verify-*），`serve --output <沙盒>`，结束即整目录删除。
巡检会清空语气档案、生成项目、打交付包——这些动作只允许落在沙盒：
本脚本初版直接跑在默认工作目录上，四次运行把机主真实的语气档案覆盖成了
测试样本，并留下了三个测试项目。隔离校验不过就立即中止，后续项目一项都不跑。

    python -I scripts/verify_mainline.py [--port 8633] [--keep]
"""
from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import quote as _url_quote
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RESULTS: list[tuple[str, str, str]] = []  # (item, status, note)


def check(item: str, fn) -> bool:
    try:
        note = fn()
        RESULTS.append((item, "PASS", str(note or "")))
        return True
    except Exception as error:  # noqa: BLE001
        RESULTS.append((item, "FAIL", f"{error.__class__.__name__}: {error}"))
        return False


class Api:
    def __init__(self, base: str) -> None:
        self.base = base

    def get(self, path: str, timeout: float = 30.0):
        with urllib.request.urlopen(self.base + path, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def post(self, path: str, body: dict, timeout: float = 180.0):
        req = urllib.request.Request(
            self.base + path, data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8")), r.status
        except urllib.error.HTTPError as error:
            return json.loads(error.read().decode("utf-8")), error.code


def _inside(path: str | Path, root: Path) -> bool:
    try:
        return Path(path).resolve().is_relative_to(root.resolve())
    except (OSError, ValueError):
        return False


def _write_fixture_font(cache_dir: Path) -> bool:
    """往沙盒的字体缓存里放一只现场造的微字体（fontTools FontBuilder）。

    巡检不打网络：真字体下载是 `python -m htmlninefox.fontsubset fetch` 的事，
    这里验证的是「缓存里有字体 → 子集化 → 内嵌 → 进 zip」这条链本身。
    """
    try:
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen
    except ImportError:
        return False
    text = "性能监控看板一屏尽览立即接入开发者数据密度" \
           "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    glyphs = [".notdef"] + [f"g{i}" for i in range(len(text))]
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(glyphs)
    fb.setupCharacterMap({ord(ch): f"g{i}" for i, ch in enumerate(text)})
    glyf = {}
    for name in glyphs:
        pen = TTGlyphPen(None)
        pen.moveTo((0, 0)); pen.lineTo((500, 0)); pen.lineTo((250, 700)); pen.closePath()
        glyf[name] = pen.glyph()
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics({n: (600, 50) for n in glyphs})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    fb.setupNameTable({"familyName": "FoxVerifyFixture", "styleName": "Regular"})
    cache_dir.mkdir(parents=True, exist_ok=True)
    fb.save(str(cache_dir / "NotoSansSC-Regular.woff2"))
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8633)
    parser.add_argument("--keep", action="store_true", help="保留沙盒目录（默认整目录删除）")
    args = parser.parse_args()
    port = args.port
    base = f"http://127.0.0.1:{port}"

    sandbox = Path(tempfile.mkdtemp(prefix="fox-verify-")).resolve()
    api = Api(base)
    isolated = False

    def wait_job(job_id: str, timeout_s: float = 300.0) -> dict:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            job = api.get(f"/api/jobs/{job_id}")
            if job.get("status") in ("done", "succeeded", "completed"):
                return job
            if job.get("status") in ("failed", "error"):
                raise AssertionError(f"job 失败: {str(job)[:200]}")
            time.sleep(2)
        raise AssertionError(f"job 超时 {timeout_s}s: {job_id}")

    proc = subprocess.Popen(
        [sys.executable, "-I", "-m", "htmlninefox", "serve",
         "--host", "127.0.0.1", "--port", str(port), "--output", str(sandbox)],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                if api.get("/api/health", timeout=2).get("ok"):
                    break
            except Exception:
                time.sleep(1)
        else:
            raise SystemExit("server not healthy in 60s")

        project_name = ""

        # 1. 健康与能力
        def _health():
            h = api.get("/api/health")
            assert h.get("ok") or h.get("api_version"), h
            caps = api.get("/api/capabilities")
            assert caps.get("features"), f"capabilities 无 features: {caps}"
            return f"api_version={caps.get('api_version')} · features={len(caps.get('features', []))}"
        check("01 health + capabilities", _health)

        # 2. 工作流剧本（0.9.4）
        def _workflows():
            data = api.get("/api/workflows")
            ids = [w["id"] for w in data.get("workflows", [])]
            assert len(ids) == 6, f"剧本数量 {len(ids)}"
            one = api.get("/api/workflows/one-article-three-outputs")
            abilities = {s["ability"] for s in one["workflow"]["steps"]}
            assert abilities <= {"generate", "intake", "adopt", "feedback",
                                 "export"}, abilities
            return "6 条 + ability 白名单 ✓"
        check("02 workflows 六条剧本 + 详情真链 (0.9.4)", _workflows)

        # 3. analyze：tone + workflow → motion/理由/core_message（0.9.1/0.9.2）
        analyze_payload = {
            "prompt": "做一个面向开发者的性能监控看板，深色，强调数据密度",
            "tone": "vibrant",
            "workflow": "one-article-three-outputs",
        }

        def _analyze():
            data, code = api.post("/api/analyze", analyze_payload)
            assert code == 200, (code, data)
            assert data.get("motion"), "motion 原型缺失"
            assert data.get("style_reason"), "推荐理由缺失"
            assert data.get("core_message"), "core_message 缺失 (0.9.2)"
            motion = data["motion"]
            return f"motion={motion.get('archetype') if isinstance(motion, dict) else motion}"
        check("03 analyze tone+workflow → 动效/理由/core_message", _analyze)

        # 4. tone 非法 400（0.9.1 校验）
        def _tone_invalid():
            data, code = api.post("/api/analyze", {**analyze_payload, "tone": "霓虹辣妹"})
            assert code == 400, (code, data)
            return "400 tone_invalid ✓"
        check("04 analyze 非法 tone → 400", _tone_invalid)

        # 5. generate 真产物（tone+workflow 进产物）——同时是隔离校验点
        def _generate():
            nonlocal project_name, isolated
            data, code = api.post("/api/generate", analyze_payload, timeout=300)
            assert code == 200 and data.get("ok"), (code, str(data)[:200])
            project_name = data.get("project") or (data.get("result") or {}).get("project") or ""
            assert project_name, f"无项目名: {str(data)[:200]}"
            assert _inside(project_name, sandbox), (
                f"隔离校验失败：server 把项目写到了沙盒之外（{project_name} 不在 {sandbox} 内）"
                "——立即中止，后续会改动状态的巡检项一律不跑")
            isolated = True
            out = Path(project_name) / "output.html"
            assert out.is_file(), f"产物不存在 {out}"
            assert "fox-" in out.read_text(encoding="utf-8"), "动效层缺失"
            return f"project={Path(project_name).name}（落在沙盒内 ✓）"
        check("05 generate tone+workflow → 真产物落盘（隔离校验）", _generate)
        if not isolated:
            raise SystemExit(
                "\n!! 隔离校验未通过，巡检中止——沙盒之外的任何目录都没有被触碰。")

        # 6. recipe-run 徽章与剧本留痕（0.9.1/0.9.4）
        def _recipe():
            name = Path(project_name).name
            data = api.get(f"/api/projects/{name}/recipe-run")
            stages = data.get("stages") or []
            assert len(stages) >= 4, f"stages={len(stages)}"
            assert "one-article-three-outputs" in json.dumps(data, ensure_ascii=False), \
                "剧本未进时间线"
            return f"{len(stages)} 段 + 剧本留痕 ✓"
        check("06 recipe-run 时间线 + 剧本留痕", _recipe)

        # 7. feedback hex → OKLCH 收域（0.9.5 真链）
        def _feedback_constraint():
            name = Path(project_name).name
            data, code = api.post("/api/feedback", {
                "project": name, "note": "主色改成 #00FF00"})
            assert code == 200 and data.get("ok"), (code, str(data)[:200])
            html = (sandbox / name / "output.html").read_text(encoding="utf-8")
            import re as _re
            m = _re.search(r"--fox-primary:\s*(#[0-9A-Fa-f]{6})", html)
            assert m, "产物缺 --fox-primary"
            assert m.group(1).upper() != "#00FF00", "荧光绿原样进产物——收域链断了"
            from htmlninefox.generators._oklch import hex_to_oklch
            l, _c, _h = hex_to_oklch(m.group(1))
            assert l < 0.75, f"明度未收域 L={l:.2f}"
            return f"primary={m.group(1)} L={l:.2f}（收域 ✓）"
        check("07 feedback hex → OKLCH 收域进产物 (0.9.5)", _feedback_constraint)

        # 8. voice-profile learn（0.9.3）——会清空档案，只因为隔离已校验才允许跑
        def _voice():
            api.post("/api/voice-profile/clear", {})
            data, code = api.post("/api/voice-profile/learn", {"samples": [
                "巡检样本的交付速度很快。巡检样本交付的内容可以直接用。",
                "我们巡检样本一向把日期盯得死。巡检样本说话算数。",
            ]})
            assert code == 200 and data.get("ok"), (code, str(data)[:200])
            profile = api.get("/api/voice-profile").get("profile") or {}
            entries = profile.get("entries") or {}
            kinds = [k for k, v in entries.items() if v]
            assert kinds, f"档案空: {str(profile)[:150]}"
            return f"特征类 {kinds}（≥2 证据入档 ✓，沙盒内）"
        check("08 voice-profile learn ≥2 证据入档 (0.9.3)", _voice)

        # 9. polish-slots 无 AI 照实说（0.9.2 诚实降级）
        def _polish():
            data, code = api.post("/api/polish-slots", {
                "prompt": "做一个开发者看板",
                "slots": {"headline": "性能监控一屏尽览", "cta": "立即接入"}})
            assert code == 200, (code, str(data)[:200])
            assert data.get("available") is False, data
            assert data.get("reason"), "降级原因缺失"
            return "available=false + 中文原因 ✓"
        check("09 polish-slots 无密钥 → 照实说 available=false", _polish)

        # 10. 画廊与模板
        def _gallery():
            g = api.get("/api/gallery")
            items = g.get("items") or []
            assert len(items) >= 19, f"画廊只有 {len(items)} 张"
            bad = []
            for item in items:
                r = urllib.request.urlopen(
                    base + item["preview_url"], timeout=20)
                body = r.read().decode("utf-8", errors="replace")
                if r.status != 200 or f'data-page="{item["pages"][0]["id"]}"' not in body:
                    bad.append(item["id"])
            assert not bad, f"画廊预览不可用：{bad}"
            return f"画廊 {len(items)} 张，预览全部可加载 ✓"
        check("10 画廊清单 + 逐张预览真链", _gallery)

        # 11. PDF 导出真链（异步 job → 轮询）
        def _export_pdf():
            name = Path(project_name).name
            data, code = api.post("/api/exports", {
                "project_name": name, "format": "pdf", "scope": "auto",
                "paper": "A4", "landscape": False}, timeout=60)
            assert code in (200, 202), (code, str(data)[:200])
            if code == 202:
                data = wait_job(data["job"]["id"]).get("result") or {}
            files = data.get("files") or []
            export_id = data.get("export_id") or ""
            assert export_id, f"无 export_id: {str(data)[:200]}"
            assert any((sandbox / name / "exports" / export_id / f["name"]).is_file()
                       for f in files), files
            return f"{export_id[:19]} · {len(files)} 文件"
        check("11 PDF 导出真链（异步 job，playwright chromium）", _export_pdf)

        # 12. 交付包 + 字体子集 @font-face（0.9.5）
        def _bundle_fonts():
            name = Path(project_name).name
            if not _write_fixture_font(sandbox / ".settings" / "fonts"):
                return "SKIP：fontTools 未安装，字体内嵌链未验证"
            data, code = api.post("/api/exports/bundle", {"project_name": name},
                                  timeout=60)
            assert code in (200, 202), (code, str(data)[:200])
            if code == 202:
                data = wait_job(data["job"]["id"]).get("result") or {}
            fonts = data.get("fonts") or {}
            embedded = fonts.get("embedded") or []
            assert embedded, f"字体内嵌报告空: {fonts}"
            zip_path = Path(data["zip"])
            assert _inside(zip_path, sandbox), f"交付包落在沙盒之外：{zip_path}"
            with zipfile.ZipFile(zip_path) as zf:
                html = zf.read("output.html").decode("utf-8")
            assert "@font-face" in html and "data:font/woff;base64," in html, \
                "交付包 zip 内无子集字体"
            sizes = ", ".join(f"{e['family']} {e['bytes'] // 1024}KB" for e in embedded)
            return f"fonts=[{sizes}] · zip {zip_path.stat().st_size // 1024}KB · 现场造的夹具字体"
        check("12 交付包字体子集 @font-face 实证 (0.9.5)", _bundle_fonts)

        # 13. 多页站点：analyze 识别 + generate site=true → 三页落盘导航可达 (0.9.7)
        def _site_plan():
            data, code = api.post("/api/analyze", {
                "prompt": "做一个智能水杯官网，含产品详情"})
            assert code == 200 and data.get("site_plan"), (code, str(data)[:150])
            assert [p["slug"] for p in data["site_plan"]["pages"]] == \
                ["index", "details", "about"]
            return "site_plan 三页配方 ✓"
        check("13 analyze 识别站点 brief → site_plan (0.9.7)", _site_plan)

        def _site_generate():
            data, code = api.post("/api/generate", {
                "prompt": "做一个智能水杯的产品官网", "site": True}, timeout=300)
            assert code == 200 and data.get("ok"), (code, str(data)[:200])
            site_dir = Path(data["project"]) / "site"
            pages = {}
            for slug in ("index", "details", "about"):
                pages[slug] = (site_dir / f"{slug}.html").read_text(encoding="utf-8")
            parsed = json.loads((site_dir / "site.json").read_text(encoding="utf-8"))
            assert parsed.get("kind") == "site" and len(parsed.get("pages")) == 3
            for slug, html in pages.items():
                assert 'data-site-nav="1"' in html, f"{slug} 无站点导航"
                for other in ("index", "details", "about"):
                    href = "./index.html" if other == "index" else f"./{other}.html"
                    assert f'href="{href}"' in html, f"{slug} 缺到 {other} 的链接"
            data, code = api.post("/api/exports/bundle", {
                "project_name": Path(data["project"]).name}, timeout=60)
            assert code in (200, 202), (code, str(data)[:150])
            if code == 202:
                data = wait_job(data["job"]["id"]).get("result") or {}
            with zipfile.ZipFile(Path(data["zip"])) as zf:
                for arc in ("site/index.html", "site/details.html",
                            "site/about.html", "site/site.json"):
                    assert arc in zf.namelist(), f"zip 缺 {arc}"
            return "三页落盘 · 导航互达 · zip 含 site/ ✓"
        check("14 多页站点端到端：识别→组装→导航互达→zip (0.9.7)", _site_generate)

        # 15. 方案库（0.9.12）：存整套 → 原样复用 → 换客户需求/主色/字体
        def _playbook():
            seed, code = api.post("/api/generate", {
                "prompt": "为「巡检」智能水杯做一份产品发布会演示，讲 316 不锈钢内胆、24 小时保温。",
                "intent": "deck", "template": "fox-swiss-signal",
                "gallery_id": "guizang-swiss-signal", "blocks": ["cover", "solution", "ending"],
                "content": {"brand": "巡检", "headline": "把温度留给生活",
                            "must_have": ["316 不锈钢内胆", "24 小时保温"]},
                "primary": "#173C8F", "font": "serif", "tone": "techy",
            }, timeout=300)
            assert code == 200 and seed.get("ok"), (code, str(seed)[:200])
            seed_name = Path(seed["project"]).name
            original = (sandbox / seed_name / "output.html").read_text(encoding="utf-8")
            captured, code = api.post("/api/playbooks", {
                "project": seed_name, "name": "巡检 · 标准客户方案"})
            assert code == 201 and captured.get("ok"), (code, str(captured)[:200])
            item = captured["item"]
            assert item.get("gallery_id") == "guizang-swiss-signal" and item.get("blocks"), \
                "方案没有接住整套页面/版式"
            assert item.get("style", {}).get("primary") == "#173C8F", "方案没有接住显式主色"
            # 方案 id 可以带中文（来自方案名），URL 路径里必须 percent-encode
            pb_path = "/api/playbooks/" + _url_quote(item["id"], safe="")
            reused, code = api.post(pb_path + "/apply", {}, timeout=300)
            assert code == 200 and reused.get("ok"), (code, str(reused)[:200])
            new_work = Path(reused["project"])
            assert new_work != Path(seed["project"]), "复用应生成新的 Project"
            html = (new_work / "output.html").read_text(encoding="utf-8")
            assert html == original, "原样复用没有还原同一份产物"
            state = json.loads((new_work / ".foxstate.json").read_text(encoding="utf-8"))
            assert state["composition"].get("playbook_id") == item["id"], "产物没留下来源方案"
            reskinned, code = api.post(pb_path + "/apply", {
                "prompt": "为「新月咖啡」做一份产品介绍，只讲一个核心卖点：本地优先。",
                "primary": "#B4530A", "font": "sans",
            }, timeout=300)
            assert code == 200 and reskinned.get("ok"), (code, str(reskinned)[:200])
            changed = (Path(reskinned["project"]) / "output.html").read_text(encoding="utf-8")
            assert "#B4530A" in changed and "#173C8F" not in changed, "换主色没进产物"
            assert "新月" in changed and "把温度留给生活" not in changed, "换客户后旧文案盖住了新需求"
            usage = next((entry.get("usage_count") for entry in api.get("/api/playbooks").get("items", [])
                          if entry.get("id") == item["id"]), 0)
            assert usage == 2, f"复用没有记使用（usage_count={usage}）"
            return "存整套 → 原样复用逐字节一致 → 换需求换肤 → usage=2 ✓"
        check("15 方案库：存整套 → 一键复用 → 换肤换文案 (0.9.12)", _playbook)

    finally:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       capture_output=True)
        if args.keep:
            print(f"(沙盒保留：{sandbox})")
        else:
            shutil.rmtree(sandbox, ignore_errors=True)
            if sandbox.exists():
                print(f"!! 沙盒未能删净：{sandbox}")

    print()
    fails = 0
    for item, status, note in RESULTS:
        if status == "FAIL":
            fails += 1
        print(f"{item}  [{status}]  {note}")
    print(f"\n== {len(RESULTS) - fails}/{len(RESULTS)} PASS ==")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
