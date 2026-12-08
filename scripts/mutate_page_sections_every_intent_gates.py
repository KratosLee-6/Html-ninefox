"""Reverse verification for the every-intent page-sections fix.

Each regression removes one part of the fix in a throwaway copy of the tree and
requires the gate to go red. A green gate against a broken renderer is worse
than no gate, so every case is checked, not assumed.

The tree is copied, not the whole repository: this repo holds ~178k files /
6.5 GB of workspace output, and copying it per case turns a seconds-long check
into minutes that look like a hang.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GATE = "tests/test_page_sections_reach_every_intent.py"
SKIP = shutil.ignore_patterns(
    ".git", "e2e-shots", "e2e-output", "__pycache__", ".pytest_cache",
    "*.png", "*.gif", "*.jpg",
)


# (name, generator file, revert old, revert new, intent whose tests must go red)
#
# The intent — not a specific test function name — is the contract here. A
# revert legitimately turns several gates red at once (removing the vocabulary
# fallback breaks the structure-only AND the no-blocks cases together), and
# pinning one function name reported those as MISSED when the gate had in fact
# caught the regression. That is a false negative in the measuring instrument,
# which is the more expensive kind.
REGRESSIONS = [
    (
        "内容池丢掉导入的页面分块",
        "_content.py",
        "        self.page_sections = list(sections)",
        "        self.page_sections = []",
        "landing",
    ),
    (
        "页面引擎不再把队列里的分块排成页",
        "_pages.py",
        "        rows[at:at] = [_section_row(sec, index, style) for index, sec in enumerate(queue, len(rows) + 1)]",
        "        pass",
        "deck",
    ),
    (
        "页面引擎导入素材后丢掉封面/结尾骨架",
        "_pages.py",
        "    steps = ((first or [Step(spec.first, spec.first, {})]) if spec.first else []) + \\\n"
        "        [s for s in steps if s.role not in (spec.first, spec.last)] + \\\n"
        "        ((last or [Step(spec.last, spec.last, {})]) if spec.last else [])",
        "    steps = [s for s in steps if s.role not in (spec.first, spec.last)]",
        "archdoc",
    ),
    (
        "自动模式下丢掉必出结构页（空正文结构块时看板变空白）",
        "_pages.py",
        "            if not (chosen.explicit or forced) and role not in spec.structural:",
        "            if not (chosen.explicit or forced):",
        "dashboard",
    ),
    (
        "显式选页不再按所选清单出页",
        "_pages.py",
        "    explicit = bool(steps)",
        "    explicit = False",
        "landing",
    ),
]


def make_skeleton(dest: Path) -> None:
    """Lay down only what the gate imports.

    Copying the repository per case pulled in 607 MB / 57k files of workspace
    output and took minutes — which reads as a hang, not as a slow test. The
    gate imports `htmlninefox.generators`, so the package and the test file
    are the whole requirement.
    """
    (dest / "tests").mkdir(parents=True)
    shutil.copytree(
        REPO / "htmlninefox", dest / "htmlninefox",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copy2(REPO / GATE, dest / "tests" / Path(GATE).name)
    for extra in ("pyproject.toml", "pytest.ini", "setup.cfg"):
        src = REPO / extra
        if src.exists():
            shutil.copy2(src, dest / extra)


def run_gate(work: Path) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", GATE, "-q", "-p", "no:cacheprovider",
         "--no-header", "-rf"],
        cwd=work, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    return proc.returncode, proc.stdout + proc.stderr


def _failed_ids(out: str) -> list[str]:
    """The pytest node ids of the failures, from the short summary."""
    ids = []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("FAILED "):
            ids.append(line[len("FAILED "):].strip())
    return ids


def main() -> int:
    results = []
    for name, rel, old, new, intent in REGRESSIONS:
        src = REPO / "htmlninefox" / "generators" / rel
        original = src.read_text(encoding="utf-8")
        if old not in original:
            print(f"SKIP  {name}: revert fragment not found in {rel}")
            results.append((name, False))
            continue
        unfixed = original.replace(old, new, 1)
        if unfixed == original:
            print(f"SKIP  {name}: revert did not change the source")
            results.append((name, False))
            continue

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "repo"
            make_skeleton(work)
            (work / "htmlninefox" / "generators" / rel).write_text(
                unfixed, encoding="utf-8", newline="")
            code, out = run_gate(work)
            failed = _failed_ids(out)
            caught = code != 0 and any(intent in f for f in failed)
            print(f"{'CAUGHT' if caught else 'MISSED':>7}  {name}  "
                  f"(exit={code}, {len(failed)} failed, intent={intent})")
            if not caught:
                print(f"        failed ids: {failed[:8]}")
            results.append((name, caught))

    missed = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(missed)}/{len(results)} reverts caught by the gate")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())