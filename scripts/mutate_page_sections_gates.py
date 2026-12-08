"""Mutation check for the page-section channel.

The claim is that a page's sections now reach the generated page, and that the
change did not alter what existing projects render. Both directions need
proving: a mutation that puts the flattening back, and a mutation that makes
the new channel do nothing.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "htmlninefox" / "pipeline.py"
SHARED = ROOT / "htmlninefox" / "generators" / "_shared.py"
CONTENT = ROOT / "htmlninefox" / "generators" / "_content.py"
PAGES = ROOT / "htmlninefox" / "generators" / "_pages.py"
GATE = "tests/test_page_sections_reach_output.py"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


class MutationFailure(RuntimeError):
    """The mutation did not change the file — hard failure."""


def _run(extra: list[str]) -> subprocess.CompletedProcess:
    import os
    return subprocess.run(
        [sys.executable, "-m", "pytest", GATE, *extra,
         "-q", "-p", "no:cacheprovider", "--no-header", "-x"],
        cwd=ROOT, capture_output=True, text=True, timeout=900,
        encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def m_flatten_blocks_again(pipe: str, shared: str, content: str, pages: str):
    """The original defect: str() every block, so structure becomes a repr."""
    old = "        if isinstance(block, str):\n            value = block.strip()\n            key = value\n        elif isinstance(block, dict):"
    if old not in pipe:
        raise MutationFailure("没找到 _normalize_blocks 的分支")
    new = ("        if isinstance(block, str):\n            value = block.strip()\n"
           "            key = value\n        elif isinstance(block, dict):\n"
           "            value = str(block).strip()\n            key = value\n        if False:")
    return pipe.replace(old, new, 1), shared, content, pages


def m_blocks_of_drops_dict_ids(pipe: str, shared: str, content: str, pages: str):
    """blocks_of stops reducing a dict to its id, so every membership check in
    the six renderers misses it and a page-derived project renders nothing."""
    old = '        elif isinstance(block, dict) and block.get("id"):\n            out.append(str(block["id"]))'
    if old not in shared:
        raise MutationFailure("没找到 blocks_of 的 dict 分支")
    return pipe, shared.replace(old, "        else:\n            pass", 1), content, pages


def m_sections_of_returns_nothing(pipe: str, shared: str, content: str, pages: str):
    """The channel exists but carries nothing — the plumbing works and the user
    still sees no imported prose."""
    old = "    return [b for b in (assets.get(\"blocks\") or [])\n            if isinstance(b, dict) and b.get(\"content\")]"
    if old not in shared:
        raise MutationFailure("没找到 sections_of 的实现")
    return pipe, shared.replace(old, "    return []", 1), content, pages


def m_engine_ignores_page_sections(pipe: str, shared: str, content: str, pages: str):
    """内容池丢掉页面分块——通道通了但没人消费。"""
    old = "        self.page_sections = list(sections)"
    if old not in content:
        raise MutationFailure("没找到 _content.Pool 里的 page_sections 赋值")
    return pipe, shared, content.replace(old, "        self.page_sections = []", 1), pages


def m_prompt_marker_silently_dropped(pipe: str, shared: str, content: str, pages: str):
    """选了页却没给内容时，不再出提示版——空页悄悄混过去。"""
    old = '"prompt": True, "title": PROMPT + label,'
    if old not in pages:
        raise MutationFailure("没找到 _pages.prompt_bundle 里的 prompt/title 标记")
    return pipe, shared, content, pages.replace(old, '"prompt": False, "title": label,', 1)


def m_drop_the_id_from_the_payload(pipe: str, shared: str, content: str, pages: str):
    """The id is kept out of the dict, so a renderer that wants both the id and
    the content has to reach back into the enclosing structure."""
    old = '            value = {"id": identifier, **value}'
    if old not in pipe:
        raise MutationFailure("没找到 _normalize_blocks 里写回 id 的那行")
    return pipe.replace(old, "            value = dict(value)", 1), shared, content, pages


MUTATIONS = [
    ("P1 又把 block 压成字符串（原缺陷）",
     m_flatten_blocks_again, "test_a_structured_block_survives_the_pipeline"),
    ("P2 blocks_of 不再从 dict 取 id",
     m_blocks_of_drops_dict_ids, "test_membership_checks_still_see_a_dict_block_s_id"),
    ("P3 sections_of 什么都不返回",
     m_sections_of_returns_nothing, "test_the_sections_reader_returns_only_the_structured_ones"),
    ("P4 页面引擎无视页面分块（通道通了但没人用）",
     m_engine_ignores_page_sections,
     "test_doc_renders_the_pages_own_sections_when_they_are_there"),
    ("P5 选了页却没给内容时不标提示版",
     m_prompt_marker_silently_dropped,
     "test_doc_marks_the_pages_it_was_asked_for_and_given_nothing_for"),
    ("P6 id 没写回 payload",
     m_drop_the_id_from_the_payload, "test_a_structured_block_survives_the_pipeline"),
]


def main() -> int:
    files = (PIPELINE, SHARED, CONTENT, PAGES)
    original = {p: p.read_text(encoding="utf-8") for p in files}
    backup = Path(tempfile.mkdtemp(prefix="fox-sections-backup-"))
    for p in files:
        shutil.copy2(p, backup / p.name)

    def restore() -> None:
        for p in files:
            shutil.copy2(backup / p.name, p)

    rows: list[tuple[str, str]] = []
    print("=" * 74)
    print("页面分块通道门禁 · 变异验证")
    print("=" * 74)
    try:
        clean = _run([])
        if clean.returncode != 0:
            print("基线就红：\n" + clean.stdout[-2500:])
            return 2
        print("基线：全过\n")

        for name, fn, gate in MUTATIONS:
            try:
                p2, s2, c2, g2 = fn(original[PIPELINE], original[SHARED], original[CONTENT], original[PAGES])
            except MutationFailure as exc:
                print(f"HARD FAIL  {name}\n          {exc}")
                rows.append((name, "HARD FAIL"))
                restore()
                continue

            if (p2, s2, c2, g2) == tuple(original[p] for p in files):
                print(f"HARD FAIL  {name}\n          变异没有改变任何内容")
                rows.append((name, "HARD FAIL"))
                continue

            PIPELINE.write_text(p2, encoding="utf-8", newline="")
            SHARED.write_text(s2, encoding="utf-8", newline="")
            CONTENT.write_text(c2, encoding="utf-8", newline="")
            PAGES.write_text(g2, encoding="utf-8", newline="")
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
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
