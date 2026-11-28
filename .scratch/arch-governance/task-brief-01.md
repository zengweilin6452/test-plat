# 消除后端 5 处反向依赖

## 这活为什么干
后端分层规定低层不得 import 高层。现剩 5 处反向依赖，被 `server/tests/test_architecture.py` 的豁免表 `ALLOWED_UPWARD` 暂时放行。把它们治理掉并清空豁免，之后任何人再引入反向依赖，测试直接失败。

## 任务 0：先核验，对不上就停
- 工作目录 `D:/workspace/claudecode-test/testplat-auto/.claude/worktrees/arch-governance`，分支 `worktree-arch-governance`，起点 `19bd0cb`。**就在这个目录里改**，不要新开 worktree（新目录没有测试要用的便携数据库）。
- 在它的 `server/` 子目录执行，三行输出必须一致：

```bash
python -m pytest tests/test_architecture.py -p no:cacheprovider -o addopts="" -q
```
期望 `6 passed`
```bash
python -m ruff check .
```
期望 `All checks passed!`
```bash
python -m pytest tests --collect-only -q -p no:cacheprovider -o addopts="" | tail -2
```
期望 `850 tests collected`

- 核验后先写 `.scratch/arch-governance/executor-PROGRESS.md`（不超过 10 行：理解的目标、顺序、最大风险），再动工。之后每完成一件更新它。

## 要做的 5 件事（按序，每件一个 commit）

**1. `runner/spawn.py` 反向引用 `routers.debug`**
`_finalize_after_exit` 里导入的 `_close_session` 只是 `services.debug_session.close_session` 的别名。改为直接从 `services.debug_session` 导入。

**2. 控制面地址与令牌有 3 份实现，收成 1 份**
- 在 `domain/control.py` 加 `control_endpoint() -> tuple[str, str]`，返回（地址，令牌）。地址：环境变量 `TESTDOCK_CONTROL_URL` 非空则用它，否则 `http://<settings.host>:<settings.port>`。令牌：`resolve_token(None, settings.control_token_path)`。
- `routers/internal.py` 的 `_expected_token`、`routers/debug.py` 建会话处、`runner/dispatch_runner.py`、`runner/spawn.py` 的 `build_spec`（第 168 行）全部改用它。
- **对外行为不得变化。** 现有两条路径的地址规则不同：调试路径读环境变量 `TESTDOCK_CONTROL_URL`，调度路径（普通测试运行）不读。给 `control_endpoint` 加一个布尔参数（如 `allow_env_override`）区分这两种调用，调用方各传各的。优先级保持「调用方显式传入的地址 > 新函数的结果」，所以 `build_spec` 里保留 `control_url or ...` 的短路写法。
- 删除 `routers/debug_runtime.py` 整个文件。`_expected_token` 不再读 `request.app.state`。
- 同步改 `tests/test_p5_control_token.py`：它有 6 处引用 `debug_runtime`，其中 2 处 monkeypatch 了 `_current_app_state`。把 `debug_runtime.get_control_url_and_token()` 换成 `control_mod.control_endpoint()`，删掉那 2 行 monkeypatch。**4 个测试都要保留**，断言不许放松。

**3. `routers/workspace.py` 反向引用 `main`**
它只是为了取应用版本号。在 `config.py` 定义唯一常量 `APP_VERSION = "0.1.0"`，`main.py` 的 `FastAPI(version=...)` 与 `workspace.py` 都引用它，`workspace.py` 不再 import main。

**4. `domain/gates.py` 引用 integrations（3 处）**
- `build_report_view` 是纯转发，唯一业务调用方是 `services/analysis.py`。让调用方直接用 `integrations.mobile_perf.report_dict_for_judge`，删除 `build_report_view`，同步改 `tests/test_gates_logic.py` 里用到它的 1 处（该文件保持 `29 passed`）。
- `load_judge` 的 2 处**保留不动**。「阈值比较只在 vendor judge 里做」是 README 的领域规则，属经批准的例外。把这 2 条从 `ALLOWED_UPWARD` 移到新建的 `APPROVED_UPWARD`，测试对两张表同等放行，新表每条必须带一句批准理由。

**5. 更新守卫**
从 `ALLOWED_UPWARD` 删除第 1、2、3 件的 5 条豁免，使其成为空集。

## 防回归检查
在 `tests/test_architecture.py` 加 1 个测试：`app/` 内不得出现第二处控制面地址拼接（同一行同时出现 `"http://%s:%d"` 与 `settings.host`），只允许 `domain/control.py`。

加完后亲手证明它会响：临时在别的模块加一行同样的拼接，跑测试确认失败并贴输出，再删掉。

## 不许（违反即不合格）
- 不许改对外行为：OpenAPI 契约、错误码、接口响应字段。`/api/v1/capabilities` 的 `version` 必须仍是 `0.1.0`。
- 不许改历史迁移，不许碰 `vendor/`。
- 不许让测试变绿而放松检查：不加 skip/xfail，不删断言，不改守卫的判定逻辑，不用 `|| true`。
- 文件保持 LF 换行。用脚本改文件时指定 `newline="\n"`。
- 不并发跑两份 pytest（临时数据库端口会互相踩）。
- `task_archived` 与 `object_archived` 两个错误码不合并。
- 不 push，不开 PR。需要改对外契约才能继续时，写 `BLOCKED.md` 并停下。

## 完成条件（在 `server/` 执行）
```bash
python -m pytest tests/test_architecture.py -p no:cacheprovider -o addopts="" -q | tail -1
```
至少 `7 passed`、0 失败，且 `ALLOWED_UPWARD` 为空集

```bash
python -m pytest tests --collect-only -q -p no:cacheprovider -o addopts="" | tail -2
```
至少 `851 tests collected`

```bash
python -m pytest tests -p no:cacheprovider -o addopts="" -q | tail -1
```
0 失败，`2 skipped`（只有那 2 个符号链接特权用例可跳过；全量约 16 分钟）

```bash
python -m ruff check . && python ../scripts/export_openapi.py --check
```
两项都通过

## 同一验收连败 3 次就停，写 `BLOCKED.md` 说明卡在哪。结果比起点差就回滚并如实报告。

## 未经确认就替你定的 3 处（有异议先停下）
- `load_judge` 作为例外保留而非反转：反转要给门禁判定加注入参数，会把 vendor 细节扩散到调用方。
- `APP_VERSION` 写在 `config.py` 而不从 `pyproject.toml` 读：读包元数据在未安装环境下是否可靠未实测，不冒险。
- 新增 1 个测试，用例总数从 850 变 851。
