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
