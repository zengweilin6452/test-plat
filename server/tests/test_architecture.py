"""架构守卫：后端分层方向、包名规则唯一来源。

规则（与 server/app 各层职责一致）：

1. 依赖只能自上而下：routers → services → integrations → domain → schemas / 基础层。
   低层不得 import 高层；函数内延迟 import 同样计入（延迟只是规避循环的手段，不是许可）。
2. app 内不得出现 import 循环。
3. Android 包名形状只有 ``app.domain.identity.PACKAGE_NAME_RE`` 一个来源；
   任何模块不得再定义第二份包名正则。
4. 控制面地址拼接（``"http://%s:%d" % (settings.host, ...)``）只有
   ``app.domain.control.control_endpoint`` 一个来源；任何模块不得再拼第二份。

现有豁免（ALLOWED_UPWARD）记录尚未治理的上行依赖，每条带原因；只允许减少，
新增需在 ADR 中说明。这样治理进度可见，且回归会立刻失败。

经批准的例外（APPROVED_UPWARD）记录**长期保留**的上行依赖，每条带一句批准
理由（指向领域规则 / ADR）。两张表在分层判定上同等放行；已不存在的例外同样
必须从表里删掉。
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1] / "app"
PACKAGE = "app"

#: 层级：数值越小越底层。未列出的顶层模块不参与分层判定。
LAYER_RANK = {
    "deployment": 0,
    "contract": 0,
    "config": 0,
    "db": 0,
    "dependencies": 0,
    "errors": 0,
    "schemas": 1,
    "domain": 2,
    "integrations": 3,
    "runner": 4,
    "scheduler": 4,
    "services": 4,
    "ws": 4,
    "routers": 5,
    "main": 7,
}

#: 尚未治理的上行依赖豁免：(文件相对 app/, 目标模块)。治理完成即从这里删除。
ALLOWED_UPWARD: frozenset[tuple[str, str]] = frozenset()

#: 经批准、长期保留的上行依赖例外：(文件相对 app/, 目标模块)。每条带批准理由；
#: 例外消失（如依赖被重构掉）时必须从这里删除。
APPROVED_UPWARD: frozenset[tuple[str, str]] = frozenset(
    {
        # 批准理由：「阈值比较只在 vendor judge 里做」是 README 的领域规则，
        # gates.load_judge 需要加载 vendor judge 才能构造判定器；反转它要给
        # 门禁判定加注入参数，会把 vendor 细节扩散到所有调用方（2026-11-28 治理裁决）。
        ("domain/gates.py", "app.integrations.mobile_perf"),
    }
)

#: 「点分标识符形状」判据：一个捕获分组，以转义点开头、后跟字母类（``[A-Za-z]`` / ``\\w``）、
#: 带重复量词，即 ``(\. [字母类] ...)+`` ——「点分隔、每段以字母开头」的规则都长这样。
#: 按形状识别而不是按变量名识别：换名字、换字符类写法、放进类体或 if/try 块里再定义
#: 一份同样会被发现。不匹配非捕获的数字段分组（系统版本号的 ``(?:\.[0-9]+)*``）。
#:
#: 用 re.escape 与拼接构造，不手写反斜杠层数（手写版曾两次写错并让守卫静默失效）。
_ESCAPED_DOT = re.escape("\\.")
_CHAR_CLASS = r"\[[^\]]+\]"
_DOTTED_IDENTIFIER_SHAPE = re.compile(
    r"\(" + _ESCAPED_DOT + r"(?:\\w|" + _CHAR_CLASS + r")[^)]*\)[+*]"
)

#: 唯一允许定义包名形状规则的位置。
PACKAGE_NAME_RULE_OWNER = "domain/identity.py:PACKAGE_NAME_RE"


# --------------------------------------------------------------------------- #
# import 图
# --------------------------------------------------------------------------- #
def _module_name(path: Path, app_root: Path = APP_ROOT) -> str:
    """将 __init__.py 归一为 package 名，而不是虚构的 package.__init__ 模块。"""
    parts = list(path.relative_to(app_root).with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    suffix = ".".join(parts)
    return f"{PACKAGE}.{suffix}" if suffix else PACKAGE


def _layer(module: str) -> str:
    """Return the top-level architectural package for an app module."""
    parts = module.split(".")
    return parts[1] if len(parts) > 1 else parts[0]


def _import_targets(
    node: ast.AST,
    *,
    source: str,
    is_package: bool,
    known: set[str],
) -> set[str]:
    """解析真实的 app 内部模块依赖，覆盖 import / from / 相对及包级导入。"""
    if isinstance(node, ast.Import):
        return {
            alias.name
            for alias in node.names
            if (alias.name == PACKAGE or alias.name.startswith(f"{PACKAGE}."))
            and alias.name in known
        }

    if not isinstance(node, ast.ImportFrom):
        return set()

    if node.level == 0:
        base = node.module or ""
    else:
        package = source if is_package else source.rpartition(".")[0]
        package_parts = package.split(".") if package else []
        if node.level > len(package_parts):
            return set()
        base_parts = package_parts[: len(package_parts) - node.level + 1]
        base = ".".join(base_parts)
        if node.module:
            base = f"{base}.{node.module}" if base else node.module

    if not (base == PACKAGE or base.startswith(f"{PACKAGE}.")):
        return set()

    targets: set[str] = set()
    if base in known:
        targets.add(base)

    for alias in node.names:
        if alias.name == "*":
            targets.update(
                module
                for module in known
                if module.startswith(f"{base}.") and module.rpartition(".")[0] == base
            )
            continue
        child = f"{base}.{alias.name}"
        if child in known:
            targets.add(child)
    return targets


def _imports_from_paths(
    paths: list[Path],
    app_root: Path,
) -> list[tuple[str, str, str, int]]:
    """返回 (来源模块, 目标模块, app/ 下相对路径, 行号)。函数内 import 同样计入。"""
    files = sorted(paths)
    modules = {path: _module_name(path, app_root) for path in files}
    known = set(modules.values())
    found: set[tuple[str, str, str, int]] = set()

    for path in files:
        source = modules[path]
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            for target in _import_targets(
                node,
                source=source,
                is_package=path.name == "__init__.py",
                known=known,
            ):
                if target != source:
                    found.add(
                        (source, target, path.relative_to(app_root).as_posix(), node.lineno)
                    )
    return sorted(found)


def _imports() -> list[tuple[str, str, str, int]]:
    return _imports_from_paths(sorted(APP_ROOT.rglob("*.py")), APP_ROOT)


def test_import_graph_resolves_python_import_forms(tmp_path: Path) -> None:
    """守卫自检：包级、相对、绝对、ast.Import 和函数内延迟 import 都必须进入依赖图。"""
    app_root = tmp_path / "app"
    files = {
        "__init__.py": "",
        "services/__init__.py": "",
        "services/run_lifecycle.py": "",
        "consumer.py": "import app.domain.suite\nfrom app.domain import task\n",
        "domain/__init__.py": "from . import task, suite\n",
        "domain/task.py": "def validate():\n    from . import suite\n",
        "domain/suite.py": "from .task import TEST_TYPES\n",
        "runner/__init__.py": "from . import spawn\n",
        "runner/spawn.py": "from ..services.run_lifecycle import finalize_run\n",
    }
    for relative, content in files.items():
        path = app_root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    paths = sorted(app_root.rglob("*.py"))
    edges = {(source, target) for source, target, _, _ in _imports_from_paths(paths, app_root)}

    assert _module_name(app_root / "domain" / "__init__.py", app_root) == "app.domain"
    assert ("app.domain", "app.domain.task") in edges
    assert ("app.domain", "app.domain.suite") in edges
    assert ("app.domain.task", "app.domain.suite") in edges
    assert ("app.domain.suite", "app.domain.task") in edges
    assert ("app.runner.spawn", "app.services.run_lifecycle") in edges
    assert ("app.consumer", "app.domain.suite") in edges
    assert ("app.consumer", "app.domain.task") in edges
    assert not any(target.endswith(".TEST_TYPES") for _, target in edges)


def test_all_app_modules_have_a_layer_classification() -> None:
    """新建顶层包不得因未登记层级而静默绕过架构守卫。"""
    modules = {_module_name(path) for path in APP_ROOT.rglob("*.py")}
    unclassified = sorted(
        module
        for module in modules
        if module != PACKAGE and _layer(module) not in LAYER_RANK
    )
    assert not unclassified, f"以下模块没有明确架构层级：{unclassified}"


def test_no_upward_layer_import() -> None:
    violations: list[str] = []
    for source, target, path, line in _imports():
        src_layer, dst_layer = _layer(source), _layer(target)
        if src_layer not in LAYER_RANK or dst_layer not in LAYER_RANK:
            continue
        if LAYER_RANK[dst_layer] > LAYER_RANK[src_layer] and (path, target) not in (
            ALLOWED_UPWARD | APPROVED_UPWARD
        ):
            violations.append(f"{path}:{line}  {_layer(source)} -> {dst_layer}  imports {target}")
    assert not violations, "低层不得 import 高层（新增上行依赖需先治理或记入 ADR）：\n" + "\n".join(
        violations
    )


def test_allowed_upward_list_has_no_stale_entries() -> None:
    """豁免表只允许缩小：已不存在的上行依赖必须从表里删掉，否则豁免会掩盖之后的回归。

    对 ALLOWED_UPWARD 与 APPROVED_UPWARD 同等检查：例外消失（依赖被重构掉）
    时，表里的记录同样失效。
    """
    live = {(path, target) for _, target, path, _ in _imports()}
    for name, table in (("ALLOWED_UPWARD", ALLOWED_UPWARD), ("APPROVED_UPWARD", APPROVED_UPWARD)):
        stale = sorted(entry for entry in table if entry not in live)
        assert not stale, f"{name} 含已不存在的豁免，请删除：{stale}"


def test_no_import_cycles() -> None:
    edges: dict[str, set[str]] = {}
    for source, target, _, _ in _imports():
        edges.setdefault(source, set()).add(target)

    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    cycles: list[list[str]] = []
    counter = 0

    def visit(node: str) -> None:
        nonlocal counter
        index[node] = low[node] = counter
        counter += 1
        stack.append(node)
        on_stack.add(node)
        for nxt in sorted(edges.get(node, ())):
            if nxt not in index:
                visit(nxt)
                low[node] = min(low[node], low[nxt])
            elif nxt in on_stack:
                low[node] = min(low[node], index[nxt])
        if low[node] == index[node]:
            component: list[str] = []
            while True:
                member = stack.pop()
                on_stack.discard(member)
                component.append(member)
                if member == node:
                    break
            if len(component) > 1:
                cycles.append(sorted(component))

    for node in sorted(edges):
        if node not in index:
            visit(node)
    assert not cycles, f"app 内出现 import 循环：{cycles}"


# --------------------------------------------------------------------------- #
# 控制面地址唯一来源
# --------------------------------------------------------------------------- #
#: 唯一允许用本进程地址（settings.host / settings.port）拼 URL 的模块。
CONTROL_URL_RULE_OWNER = "domain/control.py"

_URL_SCHEMES = ("http://", "https://")
_SETTINGS_ADDRESS = re.compile(r"""\bsettings\.(host|port)\b""")


def _docstring_ids(tree: ast.AST) -> set[int]:
    """模块 / 函数 / 类 docstring 的字符串节点 id——它们只是说明，不产生地址。"""
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", None)
            if body and isinstance(body[0], ast.Expr):
                first = body[0].value
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    ids.add(id(first))
    return ids


def _statement_of(node: ast.AST, statements: list[ast.stmt]) -> ast.stmt | None:
    """包含 node 的最内层简单语句（赋值 / 表达式 / return 等），用于取它的行范围。"""
    best: ast.stmt | None = None
    for stmt in statements:
        start, end = stmt.lineno, stmt.end_lineno or stmt.lineno
        if start <= node.lineno <= end:
            if best is None or (end - start) < ((best.end_lineno or best.lineno) - best.lineno):
                best = stmt
    return best


def control_url_offenders(source_of, files) -> list[str]:
    """返回在唯一来源之外、用本进程地址拼 URL 的位置：``文件:行号``（URL 字面量所在行）。

    判据按含义、不按拼接语法：同一条语句里既有 URL 字面量，又读取 settings.host /
    settings.port，即算。f-string（其固定部分在 AST 里同样是 Constant）、% 格式、
    .format、字符串拼接、跨行书写，全部命中。注释不在 AST 里；docstring 被显式排除，
    所以说明性文字不会误报。只读地址做别的事（监听绑定、uvicorn 端口）也不命中，
    因为那一行没有 URL 字面量。
    """
    hits: list[str] = []
    for rel, path in files:
        if rel == CONTROL_URL_RULE_OWNER:
            continue
        source = source_of(path)
        tree = ast.parse(source)
        lines = source.splitlines()
        statements = [n for n in ast.walk(tree) if isinstance(n, ast.stmt)]
        docs = _docstring_ids(tree)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs):
                continue
            if not any(scheme in node.value for scheme in _URL_SCHEMES):
                continue
            stmt = _statement_of(node, statements)
            if stmt is None:
                continue
            start, end = stmt.lineno, stmt.end_lineno or stmt.lineno
            if any(_SETTINGS_ADDRESS.search(lines[i]) for i in range(start - 1, min(end, len(lines)))):
                hits.append(f"{rel}:{node.lineno}")
    return sorted(set(hits))


def test_control_url_literal_has_single_source() -> None:
    """控制面地址拼接只有 domain/control.py 一个来源。

    2026-11-28 治理前它有三份实现（debug_runtime / internal._expected_token /
    spawn.build_spec），收敛到 domain.control.control_endpoint。任何模块再拼第二份
    都会让 runner 与校验侧各说各话——这里直接拦下。
    """
    hits = control_url_offenders(
        lambda p: p.read_text(encoding="utf-8"),
        [(p.relative_to(APP_ROOT).as_posix(), p) for p in sorted(APP_ROOT.rglob("*.py"))],
    )
    assert not hits, f"控制面地址拼接出现第二份（唯一来源 {CONTROL_URL_RULE_OWNER}）：\n" + "\n".join(hits)


def _offenders_in(source: str, rel: str = "x/other.py") -> list[str]:
    """对一段源码单独跑判定（自检用，不读写磁盘）。"""
    return control_url_offenders(lambda _path: source, [(rel, None)])


def test_control_url_guard_catches_every_spelling() -> None:
    """守卫自检：换写法再拼一份必须被抓到；说明性文字不得误报。

    初版按行匹配 ``"http://%s:%d"``，改成 f-string 就能绕过。这里把每种写法逐条钉住。
    """
    must_flag = [
        ("percent 格式（初版唯一认得的写法）", 'url = "http://%s:%d" % (settings.host, settings.port)'),
        ("f-string", 'url = f"http://{settings.host}:{settings.port}"'),
        ("f-string https", 'url = f"https://{settings.host}:{settings.port}"'),
        (".format", 'url = "http://{}:{}".format(settings.host, settings.port)'),
        ("字符串拼接", 'url = "http://" + settings.host + ":" + str(settings.port)'),
        ("只读 host 的拼接", 'url = "http://" + settings.host + ":8000"'),
        ("只读 port 的拼接", 'url = "http://127.0.0.1:" + str(settings.port)'),
        ("属性链上的 settings", 'url = f"http://{cfg.settings.host}:{cfg.settings.port}"'),
        ("跨行书写", 'url = "http://%s:%d" % (\n    settings.host, settings.port,\n)'),
        ("作为函数实参", 'spawn(control_url=f"http://{settings.host}:{settings.port}")'),
        ("return 语句里", 'def f():\n    return "http://" + settings.host'),
    ]
    must_pass = [
        ("注释只是描述", "# 控制面地址由 domain/control.py 统一拼接：settings.host:port"),
        ("与进程地址无关的 URL", 'HEALTH_PATH = "http://example.invalid/health"'),
        ("只读 host，不拼 URL（监听地址）", "bind = ensure_loopback_host(settings.host)"),
        ("只读 port，不拼 URL（uvicorn 配置）", "config = uvicorn.Config(app, port=settings.port)"),
        ("模块 docstring 里的说明", '"""控制面地址形如 http://host:port，由 settings.host 决定"""\nURL = 1'),
        (
            "函数 docstring 里的说明",
            'def f(settings):\n    """地址由 settings.host 决定，形如 http://x"""\n    return 1',
        ),
        ("类 docstring 里的说明", 'class A:\n    """http://x 由 settings.port 决定"""\n    x = 1'),
        # viewer 端口不是进程地址；这种写法在仓库里真实存在 6 处
        ("viewer 端口不是进程地址", 'url = f"http://127.0.0.1:{port}{path}"'),
        ("地址与 URL 在相邻但不同的语句里", 'host = settings.host\nurl = "http://127.0.0.1:8000"'),
    ]
    for name, source in must_flag:
        assert _offenders_in(source), f"应报违规但没报：{name}"
    for name, source in must_pass:
        hits = _offenders_in(source)
        assert not hits, f"不应报但误报了：{name} -> {hits}"

    # 唯一来源自己不受限
    hits = _offenders_in('url = "http://%s:%d" % (settings.host, settings.port)', CONTROL_URL_RULE_OWNER)
    assert hits == [], "唯一来源模块不应被判违规"


# --------------------------------------------------------------------------- #
# 包名规则唯一来源
# --------------------------------------------------------------------------- #
def _unwrap_re_compile(node: ast.expr) -> ast.expr:
    """re.compile(PATTERN) / re.compile(PATTERN, flags) 取出 PATTERN；其他原样返回。"""
    if isinstance(node, ast.Call) and node.args and _is_re_compile(node.func):
        return node.args[0]
    return node


def _is_re_compile(func: ast.expr) -> bool:
    return (isinstance(func, ast.Attribute) and func.attr == "compile") or (
        isinstance(func, ast.Name) and func.id == "compile"
    )


def _iter_regex_assignments(tree: ast.AST) -> list[tuple[str, ast.Constant]]:
    """任意深度（模块 / 类 / if / try 内）的正则字符串赋值：返回 (目标名, 模式串)。"""
    found: list[tuple[str, ast.Constant]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        value = _unwrap_re_compile(value)
        if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                found.append((target.id, value))
    return found


def _dotted_identifier_rules(source: str) -> list[str]:
    """一段源码里按形状判定为包名规则的赋值目标名。"""
    return [
        name
        for name, pattern in _iter_regex_assignments(ast.parse(source))
        if _DOTTED_IDENTIFIER_SHAPE.search(pattern.value)
    ]


def _package_name_patterns() -> list[str]:
    """app/ 里所有按形状判定为包名规则的赋值：``文件:变量名``。"""
    found: list[str] = []
    for path in sorted(APP_ROOT.rglob("*.py")):
        rel = path.relative_to(APP_ROOT).as_posix()
        found.extend(f"{rel}:{name}" for name in _dotted_identifier_rules(path.read_text(encoding="utf-8")))
    return found


def test_package_name_rule_has_single_source() -> None:
    """包名规则是安全白名单（防注入 adb shell），只能有一个权威定义。"""
    owners = _package_name_patterns()
    assert owners == [PACKAGE_NAME_RULE_OWNER], f"包名正则出现多份定义或缺失：{owners}"


def test_package_name_detector_catches_redefinitions() -> None:
    """检测器自身的变异测试：换名字、换写法、换位置再定义一份都必须被抓到。

    守卫测试最怕「看起来通过、其实什么都没查」；这里不依赖源码树，直接把违规片段
    喂给检测逻辑。首个片段就是仓库里真实存在过的第二份定义
    （schemas._PACKAGE_NAME_RE，2026-11-28 治理时删除）——它的正则与权威版本并不等价
    （``\\w`` 接受 Unicode 字母与数字）。
    """
    # 片段一律用 raw 字面量 + ast.parse 实际解析：喂给检测器的就是这里写出的源码。
    redefinitions = [
        # 仓库里真实存在过的第二份定义（schemas._PACKAGE_NAME_RE）：字符类写法不同，形状相同
        r'''_PACKAGE_NAME_RE = r"^[a-zA-Z]\w*(\.[a-zA-Z]\w*)+$"''',
        r'''APP_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")''',  # 换名字
        r'''_PKG = __import__("re").compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")''',
        r'''PKG: object = r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$"''',  # 带类型注解
        'if True:\n    _PKG = re.compile(r"^[a-z][a-z0-9_]*(\\.[a-z][a-z0-9_]*)+$")',  # if 块内
        'class X:\n    _PKG = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z][A-Za-z0-9_]*)+$")',  # 类体内
    ]
    parsed = [_iter_regex_assignments(ast.parse(snippet)) for snippet in redefinitions]
    # 自检：片段必须确实被解析成「名字 + 含转义点的正则」，否则下面的断言是空转
    assert all(name and r"\." in pattern.value for hits in parsed for name, pattern in hits), parsed
    for index, snippet in enumerate(redefinitions):
        assert _dotted_identifier_rules(snippet), f"变异 {index} 未被检测器抓到：{snippet}"

    # 反例：形状不同的正则不得被误判。
    harmless = [
        # 系统版本号：点后是数字段且为非捕获分组（真实存在于 domain/profiles.py）
        (
            r'''_OS_PATTERN = re.compile(r"^\\s*(?P<os>android|ios|ipados|harmonyos|web)'''
            r'''\\s*[-_/ ]?\\s*(?P<version>[0-9]+(?:\\.[0-9]+)*)?\\s*$")'''
        ),
        r'''PROJECT_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,59}$")''',  # 不含点分段
        r'''_VERSION_CODE_RE = re.compile(r"\bversionCode=(\d+)\b")''',  # 未锚定
    ]
    for snippet in harmless:
        assert not _dotted_identifier_rules(snippet), f"误判了无关正则：{snippet}"


def test_package_name_rule_rejects_shell_injection() -> None:
    """权威正则的行为基线：合法包名通过，命令注入与畸形输入一律拒绝。"""
    from app.domain.identity import PACKAGE_NAME_RE

    for valid in ("com.example.app", "a.b", "com.example.App_1.alpha2"):
        assert PACKAGE_NAME_RE.match(valid), valid
    for invalid in (
        "com.example.app; reboot",  # 命令分隔
        "com.example.app&&id",  # 命令拼接
        "com.example.app`id`",  # 命令替换
        "$(id).example",  # 命令替换
        "1com.example",  # 段以数字开头
        "_com.example",  # 段以下划线开头
        "com..example",  # 空段
        ".com.example",
        "com.example.",
        "single",  # 少于两段
        "com.例子",  # 非 ASCII
        "",
    ):
        assert PACKAGE_NAME_RE.match(invalid) is None, invalid
