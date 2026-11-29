#!/usr/bin/env bash
# vendor 两个能力包的回归测试（unit + contract）。
#
# 两种模式：
#   installed （默认，宿主/CI）: vendor 已 pip install -e，pytest 走正常入口
#   pathonly  （DSH 沙箱兜底）: 不安装，PYTHONPATH 指向 vendor/*/src
#
# 为什么要 pathonly：DSH 沙箱禁止 pip 的临时文件（mode 0600/0700，WinError 13/5），
# 且 pytest mkdir(mode=0o700) 建的 tmp 目录在沙箱内不可访问。
# 宿主/CI 无此问题，因此 P0 验收必须在宿主或 CI 执行（development-plan.md §12.1）。
#
# 用法:
#   bash scripts/run_vendor_tests.sh              # installed 模式，两个包
#   bash scripts/run_vendor_tests.sh pathonly     # PYTHONPATH 模式，两个包
#   MOBILE_PKG=auto bash scripts/run_vendor_tests.sh   # 只跑一个
#
# 两种模式在跑 pytest 前都会先做「导入来源校验」：本次要测的包必须真的从
# 本仓库 vendor/<pkg>/ 之下导入。宿主机的 site-packages 里可能存在指向
# 上游工作副本的 editable 安装（如 _editable_impl_mobile_perf.pth ->
# D:\workspace\...\moblie-xn\src），那样 pytest 跑的是上游 HEAD 而不是
# vendor 快照，会产出与快照无关的"回归"（2026-11-29 实测 14 个失败）。
# 校验失败即以非零码退出，不产出误导性的测试结论。
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

# PYTHON 优先，其次 TESTDOCK_PYTHON（仓库统一的解释器变量，见 README），
# 最后才落到 PATH 里的 python。校验与 pytest 共用同一个解释器。
PYTHON="${PYTHON:-${TESTDOCK_PYTHON:-python}}"
MODE="${1:-installed}"
SCOPE="${MOBILE_PKG:-all}"

# PYTHONPATH 分隔符必须跟解释器的 os.pathsep 走：Windows 原生 Python（含 Git
# Bash 下调用的 python.exe）按 ';' 切分，':' 会把两段路径并成一个失效条目
# （2026-11-14 实测：sys.path 里出现整串合并路径，tests 包解析失败）。
PY_SEP="$("$PYTHON" -c "import os; print(os.pathsep)")"

# MSYS/Git Bash 只自动转换命令行参数（如 --basetemp），不转换 PYTHONPATH 这类
# 自定义环境变量；pwd 产出的 /d/... 形式 Windows Python 无法解析（同样是
# 2026-11-14 实测的 'No module named tests' 来源），须显式转成 Windows 形式。
if command -v cygpath >/dev/null 2>&1; then
  PY_ROOT="$(cygpath -m "$REPO_ROOT")"
else
  PY_ROOT="$REPO_ROOT"
fi

if [ "$MODE" = "pathonly" ]; then
  export PYTHONPATH="$PY_ROOT/vendor/mobile_auto/src${PY_SEP}$PY_ROOT/vendor/mobile_perf/src${PYTHONPATH:+${PY_SEP}${PYTHONPATH}}"
fi

# 包根也进 PYTHONPATH：mobile_perf 新测试跨模块导入 tests.unit.test_kit，
# 需要能以 tests 包解析 vendor/<pkg>/tests（与源仓库在其根目录跑 pytest 同构）。
export PYTHONPATH="$PY_ROOT/vendor/mobile_auto${PY_SEP}$PY_ROOT/vendor/mobile_perf${PYTHONPATH:+${PY_SEP}${PYTHONPATH}}"

# 临时目录收进仓库内（F17）；宿主上也可安全使用
RUNTIME="$REPO_ROOT/.runtime"
export TMP="$RUNTIME/tmp"
export TEMP="$TMP"
export TMPDIR="$TMP"
mkdir -p "$TMP"

# 本次要测的包；导入来源校验与 pytest 共用这一份数组，避免两处口径漂移。
# 非法 SCOPE 直接报错——否则一个拼写错误会让校验和 pytest 都空跑而"成功"。
case "$SCOPE" in
  auto) PKGS=(mobile_auto) ;;
  perf) PKGS=(mobile_perf) ;;
  all) PKGS=(mobile_auto mobile_perf) ;;
  *)
    echo "未知 MOBILE_PKG='$SCOPE'（可选：auto / perf / all）" >&2
    exit 2
    ;;
esac

# 只读校验先跑：确认 vendor/ 与锁文件逐字节一致，再让下面的校验 import 这些文件。
echo "== vendor 只读校验 =="
"$PYTHON" scripts/vendor_sync.py check

# 导入来源校验：用同一解释器、同一 PYTHONPATH、同一 cwd import 待测包，确认
# __file__ 落在 $REPO_ROOT/vendor/<pkg>/ 之下。否则 pytest 跑的是别处的代码——
# 最常见的是 site-packages 里的 editable 安装指向上游工作副本，结果看起来像
# "快照回归"，实为跑错了代码。校验代码走 stdin heredoc，不落盘临时脚本。
if ! "$PYTHON" - "$PY_ROOT" "$SCOPE" "${PKGS[@]}" <<'PY'
import importlib
import os
import sys
from pathlib import Path

# 与脚本里 bash 打印的中文横幅统一走 UTF-8（Windows 控制台默认 GBK，混排会乱码）；
# 无法编码的字符转义而不是在报错路径上再抛一次 UnicodeEncodeError。
sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")

repo_root = Path(sys.argv[1]).resolve()
scope = sys.argv[2]
pkgs = sys.argv[3:]

failures = []
for pkg in pkgs:
    expected = (repo_root / "vendor" / pkg).resolve()
    try:
        module = importlib.import_module(pkg)
    except Exception as exc:  # 未安装、依赖缺失、导入期报错都算来源不可确认
        failures.append((pkg, expected, None, f"无法导入，来源不可确认：{exc!r}"))
        continue
    origin = getattr(module, "__file__", None)
    if not origin:
        failures.append((pkg, expected, None, "包没有 __file__（命名空间包？）"))
        continue
    actual = Path(origin).resolve()
    # resolve() 后比目录归属；Windows 上 pathlib 按大小写不敏感比较，分隔符也已归一。
    if actual.is_relative_to(expected):
        print(f"[导入来源校验] {pkg} -> {actual}")
    else:
        failures.append((pkg, expected, actual, None))

if failures:
    detail = []
    for pkg, expected, actual, reason in failures:
        detail.append(f"  - {pkg}")
        detail.append(f"      期望位于: {expected}{os.sep}")
        if actual is not None:
            detail.append(f"      实际导入: {actual}")
        if reason is not None:
            detail.append(f"      原因: {reason}")
    lines = [
        "[导入来源校验] 失败：待测包不是从本仓库 vendor/ 导入的。",
        f"  解释器: {sys.executable}",
        *detail,
        "",
        "  常见原因：本机 site-packages 里的 editable 安装指向上游工作副本",
        "  （例如 _editable_impl_mobile_perf.pth -> ...\\moblie-xn\\src），",
        "  于是 installed 模式跑的是上游 HEAD 而不是 vendor 快照；",
        "  这不代表快照有回归——修好导入来源之前，任何失败结论都不作数。",
        "",
        "  两条出路：",
        "    1) 不安装、直接按路径跑（PYTHONPATH 模式）：",
        f"         MOBILE_PKG={scope} bash scripts/run_vendor_tests.sh pathonly",
        "    2) 给本仓库建独立 venv，并用 TESTDOCK_PYTHON 指过去：",
        "         python -m venv .runtime/venv",
        '         .runtime/venv/Scripts/python -m pip install -e "./vendor/mobile_auto[image,viewer]" -e ./vendor/mobile_perf pytest pytest-asyncio httpx',
        f"         MOBILE_PKG={scope} TESTDOCK_PYTHON=.runtime/venv/Scripts/python bash scripts/run_vendor_tests.sh",
    ]
    # stdout 有缓冲、stderr 没有：先冲刷，保证 2>&1 重定向后顺序仍是脚本原顺序。
    sys.stdout.flush()
    print("\n".join(lines), file=sys.stderr)
    sys.exit(1)
PY
then
  exit 1
fi

run_pkg() {
  local pkg="$1"
  local dir="$REPO_ROOT/vendor/$pkg"
  echo
  echo "== $pkg: unit + contract  (mode=$MODE) =="
  "$PYTHON" -m pytest "$dir/tests/unit" "$dir/tests/contract" \
    -q -p no:cacheprovider --basetemp="$RUNTIME/pytest-$pkg"
}

for pkg in "${PKGS[@]}"; do
  run_pkg "$pkg"
done

echo
echo "== 完成: $SCOPE ($MODE) =="
