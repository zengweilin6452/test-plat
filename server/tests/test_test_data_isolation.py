"""测试文件系统隔离：固定代码副本不能写入开发数据目录。"""

import shutil
from pathlib import Path

from app.integrations.discover import configured_code_copies_root

from tests._p3_common import _make_code_copy


def test_make_code_copy_uses_process_isolated_root() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    isolated_root = configured_code_copies_root()
    copy = _make_code_copy("isolation-check")
    created = isolated_root / copy["copy_id"]

    try:
        assert isolated_root.parent == repo_root / ".runtime"
        assert isolated_root.name.startswith("test-code-copies-")
        assert created.is_dir()
        assert isolated_root != repo_root / "data" / "code-copies"
    finally:
        shutil.rmtree(created, ignore_errors=True)
