"""verify_mainline.py 的隔离纪律。

巡检会清空语气档案、生成项目、打交付包。2026-11-14 ~ 11-16 的四次运行直接
跑在默认工作目录上，把机主真实的语气档案覆盖成了测试样本，还留下三个测试
项目。这条门禁锁住让那次事故成为可能的两个条件：脚本不得解析到用户主目录，
也不得引用默认输出目录——沙盒是唯一被允许落盘的地方。
"""

from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify_mainline.py"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def test_inspection_never_resolves_the_user_home_directory():
    src = _source()
    assert "Path.home()" not in src, "巡检脚本不得解析用户主目录"
    assert "expanduser" not in src, "巡检脚本不得展开 ~"


def test_inspection_never_names_the_default_output_directory():
    # 「htmlninefox-output」在源码里只允许出现在事故说明的注释/文档字符串里；
    # 真正危险的是把它拼成一个会被写入的路径。
    code = "\n".join(line for line in _source().splitlines()
                     if not line.lstrip().startswith(("#", '"', "'"))
                     and '"""' not in line)
    assert "htmlninefox-output" not in code, "巡检脚本不得引用默认输出目录"


def test_inspection_hands_its_sandbox_to_the_server_and_aborts_if_it_leaks():
    src = _source()
    assert '"--output", str(sandbox)' in src, "serve 必须显式拿到沙盒目录"
    assert "mkdtemp" in src, "沙盒必须是一次性临时目录"
    # 隔离校验失败 → 中止；会清空档案的那一项必须排在校验之后
    assert "if not isolated:" in src
    assert src.index("if not isolated:") < src.index('api.post("/api/voice-profile/clear"')
    assert "shutil.rmtree(sandbox" in src, "结束必须删除沙盒"
