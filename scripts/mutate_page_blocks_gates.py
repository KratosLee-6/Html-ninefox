"""Mutation check for the page-block wiring.

Three properties, each of which can be undone in a way that fails quietly:

  * the slices are actually cut, including the inner sections a flat regex
    swallows
  * the copyright rule holds — a non-open page contributes structure and no
    prose
  * the blocks reach the document, in the page's own order
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mutation_support import finish, stale_report  # noqa: E402  (同目录共用诊断层)

ROOT = Path(__file__).resolve().parents[1]
INTAKE = ROOT / "htmlninefox" / "intake.py"
CORE = ROOT / "htmlninefox" / "server" / "static" / "fox-core.js"
FEATURES = ROOT / "htmlninefox" / "server" / "static" / "workbench-features.js"
DOC = ROOT / "htmlninefox" / "generators" / "doc.py"
SHARED = ROOT / "htmlninefox" / "generators" / "_shared.py"
PAGES = ROOT / "htmlninefox" / "generators" / "_pages.py"
GATE = [
    "tests/test_page_blocks_from_candidate.py",
    # P6 lives at the renderer layer, and the pipeline gate above only checked
    # section headings. This one counts the page's prose in the output.
    "tests/test_page_sections_reach_every_intent.py",
]

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


class MutationFailure(RuntimeError):
    """The mutation did not change the file — hard failure."""


def _run(extra: list[str]) -> subprocess.CompletedProcess:
    import os
    return subprocess.run(
        [sys.executable, "-m", "pytest", *GATE, *extra,
         "-q", "-p", "no:cacheprovider", "--no-header"],
        cwd=ROOT, capture_output=True, text=True, timeout=900,
        encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def m_back_to_a_flat_regex(intake: str, core: str, feat: str, doc: str, shared: str, pages: str):
    """The first version: a flat finditer, where <main> swallows every <section>
    inside it. The feature still "works" — it returns blocks — and delivers one
    useless summary instead of a decomposition.

    The implementation is now span-based (`_section_spans` + a leaf test), so
    the old revert of the recursion line no longer exists. The equivalent
    regression is dropping the leaf test: every span becomes a "section",
    containers swallow their contents, and a section directly inside a section
    is one summary again.
    """
    old = ('        if any(o["start"] > start and o["start"] + len(o["snippet"]) <= end\n'
           '               for j, o in enumerate(spans) if j != i):\n'
           '            continue\n')
    if old not in intake:
        raise MutationFailure(
            "没找到 _innermost_sections 的叶子过滤（切分器改形状了？）\n" + old)
    return intake.replace(old, "", 1), core, feat, doc, shared, pages


def m_carry_text_regardless_of_licence(intake: str, core: str, feat: str, doc: str,
                                        shared: str, pages: str):
    """The copyright rule undone: every page hands over its prose.

    This used to rewrite `may_carry_text = licence == "open"` in
    page_blocks_from_candidate. That line is gone — the rule moved into the
    shared `may_carry_verbatim_text`, so both paths now ask one function and
    cannot drift apart. Reverting the old line silently matched nothing and
    the case reported HARD FAIL, which is what it should have said: a mutation
    that never applied is not evidence that a gate let something through.

    It attacks the shared rule instead, which is where the decision lives now.
    """
    old = '    return str(license_class or "") == "open"'
    if old not in intake:
        raise MutationFailure(
            "没找到 intake.may_carry_verbatim_text 的判定"
            f"（许可规则改形状了？）\n{old}")
    return (intake.replace(old, '    return str(license_class or "") != ""', 1),
            core, feat, doc, shared, pages)


def m_mislabel_the_provenance(intake: str, core: str, feat: str, doc: str,
                               shared: str, pages: str):
    """The text is still carried, but the block claims to be structure only —
    the renderer and any future filter both trust the label.

    v0.7.7 起赋值改成 if/elif 三态形态（paraphrased 加入）；本变异改为把
    verbatim 分支的标签谎报为 structure_only，语义与旧目标一致。"""
    old = '            provenance, carried = "verbatim", content_text'
    if old not in intake:
        raise MutationFailure("没找到 provenance 的赋值")
    return intake.replace(old, '            provenance, carried = "structure_only", content_text', 1), core, feat, doc, shared, pages


def m_break_the_section_pairing(intake: str, core: str, feat: str, doc: str,
                               shared: str, pages: str):
    """Section tags never close: pairing is gone, so every span runs to EOF and
    the only leaf left is the last tag on the page.

    This used to break the regex backreference — the extractor returned zero
    sections, and the failure was at least total. The pairing now lives in
    `_section_spans`'s stack, and the silent shape is worse: records still come
    back, just one whole-page summary instead of the page's sections.
    """
    old = "        if match.group(1):  # 闭标签"
    if old not in intake:
        raise MutationFailure("没找到 _section_spans 的闭标签分支（配对改形状了？）")
    return intake.replace(old, "        if False:  # 闭标签", 1), core, feat, doc, shared, pages


def m_heading_becomes_the_whole_text_again(intake: str, core: str, feat: str,
                                           doc: str, shared: str, pages: str):
    """heading = content = the section's text head — the endpoint's own shape
    that made every renderer print each page's prose twice.

    The hand-made fixtures cannot see this: their heading differs from their
    content. Only the gates fed by `page_blocks_from_candidate` itself go red.
    """
    old = ('        heading, content_text = _split_heading(\n'
           '            str(section.get("snippet") or ""), str(section.get("text_head") or ""))\n')
    if old not in intake:
        raise MutationFailure("没找到 _split_heading 的调用（标题拆分改形状了？）")
    new = ('        heading = " ".join(str(section.get("text_head") or "").split())\n'
           '        content_text = heading\n')
    return intake.replace(old, new, 1), core, feat, doc, shared, pages


def m_drop_the_ordinal(intake: str, core: str, feat: str, doc: str, shared: str, pages: str):
    """Sections come back but in the wrong order: the page's own sequence is
    the one piece of structure that survives re-rendering."""
    old = '            "ordinal": ordinal,'
    if old not in intake:
        raise MutationFailure("没找到 ordinal 的赋值")
    return intake.replace(old, "            \"ordinal\": 0,", 1), core, feat, doc, shared, pages


def m_renderer_goes_back_to_matching_the_id_only(intake: str, core: str,
                                                 feat: str, doc: str,
                                                 shared: str, pages: str):
    """The page engine stops falling back to spec.vocabulary when blocks only
    carry unrecognized page-section-* ids.

    Previously this decision lived in `_shared.block_ids_of`; in v0.9.11 all six
    renderers moved onto `_pages.plan`, where `if not explicit:` restores
    `spec.vocabulary` whenever none of `pool.selected` matched `spec.aliases`.
    Guarding that fallback with `and not pool.selected` replays the exact old
    defect: a structure-only page shadows the brief's own vocabulary pages.
    """
    old = "    if not explicit:\n        steps = [Step(role, role, {}) for role in spec.vocabulary]"
    if old not in pages:
        raise MutationFailure(
            f"没找到 _pages.plan 里的词汇表回落（回落已改形状？）\n{old}")
    return intake, core, feat, doc, shared, pages.replace(
        old,
        "    if not explicit and not pool.selected:\n        steps = [Step(role, role, {}) for role in spec.vocabulary]",
        1,
    )


def m_pipeline_flattens_blocks_again(pipeline_like: str = "", core: str = "",
                                     feat: str = "", doc: str = ""):
    raise MutationFailure("unused")


MUTATIONS = [
    ("P1 退回平面正则（<main> 把内部 section 全吞掉）",
     m_back_to_a_flat_regex, "test_sections_directly_nested_are_yielded_as_leaves"),
    ("P2 不论许可都带正文（版权规则失效）",
     m_carry_text_regardless_of_licence,
     "test_text_is_carried_verbatim_only_for_an_open_licensed_page"),
    ("P3 正文照带但谎称 structure_only",
     m_mislabel_the_provenance,
     "test_text_is_carried_verbatim_only_for_an_open_licensed_page"),
    ("P4 配对失效（闭标签被无视，整页只剩一条摘要）",
     m_break_the_section_pairing,
     "test_slices_can_be_re_derived_from_the_stored_body"),
    ("P5 序号全置 0（顺序丢失）",
     m_drop_the_ordinal, "test_blocks_carry_what_a_renderer_needs_and_where_they_came_from"),
    ("P6 页面引擎只认词汇表 id（结构页遮蔽 brief 自己的内容页）",
     m_renderer_goes_back_to_matching_the_id_only,
     "test_structure_only_page_does_not_render_blank"),
    ("P7 heading 重新等于整段正文（每个 intent 渲染两遍）",
     m_heading_becomes_the_whole_text_again,
     "test_blocks_from_the_real_endpoint_render_each_prose_once"),
]


def main() -> int:
    # _shared.py and _pages.py join the tuple so backup/restore covers every
    # mutated file and never strands a mutation in production source.
    files = (INTAKE, CORE, FEATURES, DOC, SHARED, PAGES)
    original = {p: p.read_text(encoding="utf-8") for p in files}
    backup = Path(tempfile.mkdtemp(prefix="fox-pageblocks-backup-"))
    for p in files:
        shutil.copy2(p, backup / p.name)

    def restore() -> None:
        for p in files:
            shutil.copy2(backup / p.name, p)

    rows: list[tuple[str, str]] = []
    print("=" * 74)
    print("页面分块接线门禁 · 变异验证")
    print("=" * 74)
    try:
        clean = _run([])
        if clean.returncode != 0:
            print("基线就红：\n" + clean.stdout[-2500:])
            return 2
        print("基线：全过\n")

        for name, fn, gate in MUTATIONS:
            try:
                broken = fn(*(original[p] for p in files))
            except MutationFailure as exc:
                # 锚点找不到 ≠ 门禁有洞：测试体系过期，退出码 3。
                print(stale_report(
                    name, "htmlninefox/", str(exc),
                    reason="变异函数的锚点在当前源码里没命中",
                    hint="先确认功能还在，再更新锚点；不要删掉变异换绿。"))
                rows.append((name, "STALE"))
                restore()
                continue

            # Zip against `files`, not a hand-written tuple: when _shared.py
            # joined the tuple, the hard-coded four-path version raised KeyError
            # on it — a harness crash that reads like a broken mutation.
            texts = dict(zip(files, broken))
            if all(texts[p] == original[p] for p in files):
                print(f"HARD FAIL  {name}\n          变异没有改变任何内容")
                rows.append((name, "HARD FAIL"))
                continue

            for path, text in texts.items():
                path.write_text(text, encoding="utf-8", newline="")
            try:
                proc = _run(["-k", gate])
            finally:
                restore()

            if proc.returncode == 0:
                verdict = "MISSED"
            elif "no tests ran" in proc.stdout:
                verdict = "BROKEN SELECTOR"
            else:
                verdict = "CAUGHT"
            rows.append((name, verdict))
            print(f"{verdict:17} {name}")
    finally:
        restore()
        shutil.rmtree(backup, ignore_errors=True)
        for p in files:
            same = p.read_text(encoding="utf-8") == original[p]
            print(f"  还原 {p.name}: {'一致' if same else '不一致！'}")

    print("=" * 74)
    caught = sum(1 for _, v in rows if v == "CAUGHT")
    bad = [(n, v) for n, v in rows if v != "CAUGHT"]
    print(f"{caught}/{len(rows)} CAUGHT")
    for n, v in bad:
        print(f"  {v}  {n}")
    print("=" * 74)
    return finish(rows)


if __name__ == "__main__":
    raise SystemExit(main())