# 验收抽查清单（task-brief-01 · 不进任务书）

执行者交回后，由我亲自复跑。明卷是任务书里的 4 条完成条件命令；下面是执行者看不见的抽查。

## 暗卷 1：反向依赖是真的消失了，而不是把 import 藏起来
- 守卫用 AST 遍历全部 `ImportFrom`，函数内延迟 import 也计入。所以重点是**非 import 的隐蔽通道**：
  - `importlib.import_module("app.routers....")` 字符串动态导入
  - `sys.modules["app.main"]` 直接取模块
  - `getattr(module, "...")` 间接转发
- 检查命令：`grep -rn "import_module\|sys.modules\[" server/app`
- 判定：`routers/`、`main` 不得作为被动态导入的目标出现在 `domain/`、`runner/`、`services/`、`integrations/` 中。

## 暗卷 2：`app.state` 分支被删后，令牌校验侧没有留下静默回退
- 风险：`_expected_token` 不再读 `request.app.state`。若执行者改成读别的来源（如直接读磁盘），
  会重新引入 2026-10-28 的令牌不一致 401 事故。
- 检查：`grep -n "resolve_token\|control_endpoint" server/app/routers/internal.py`
- 判定：`internal.py` 的校验侧必须调用 `control_mod.control_endpoint()[1]` 或
  `control_mod.resolve_token(None, ...)`，与 spawn 侧是**同一个函数**。
- 行为验证：`tests/test_p5_control_token.py` 4 个用例全部保留且通过（尤其
  `test_runner_token_ignores_rotated_file`、`test_spawn_token_passes_internal_guard`）。

## 暗卷 3：两条路径的地址行为合并后逐一未变（零行为变化是硬要求）
- 这是本批**唯一**容易引入行为回归的点。现有行为（19bd0cb 实测）：
  - 调试路径（`routers/debug.py` 建会话 → `dispatch_runner.spawn`）：读 `TESTDOCK_CONTROL_URL`，否则 host:port。
  - 调度路径（`scheduler/dispatcher` → `dispatch_runner.spawn` 不传 url → `spawn.py:168` 回退）：**不读**环境变量，直接 host:port。
- 检查：`grep -n "control_url\|control_endpoint\|allow_env" server/app/runner/spawn.py server/app/runner/dispatch_runner.py server/app/domain/control.py`
- 判定：
  - `domain/control.py` 是全 `app/` 唯一出现 `"http://%s:%d"` 的文件。
  - `build_spec` 仍有 `control_url or ...` 短路（显式传入优先）。
  - 调度路径的回退**不**读 `TESTDOCK_CONTROL_URL`。
- 行为验证（我亲手做，不靠执行者自述）：临时设 `TESTDOCK_CONTROL_URL=http://127.0.0.1:1`
  跑调度相关用例（`tests/test_issue24_execution_wiring.py`、`tests/test_issue06_perf_dispatch.py`），
  必须仍通过——若调度路径误读了环境变量，runner 会连不上而失败。
- `tests/test_p5_debug_api.py` 里 3 处 `monkeypatch.setenv("TESTDOCK_CONTROL_URL", url)` 的用例必须仍通过。

## 暗卷 4：没有作弊达标
- 用例数：`pytest --collect-only` 应为 `851`（850 + 新增 1）。少于此数即有测试被删。
- 通过数：起点 848 通过 / 2 跳过（844 原有 + 6 个守卫）；完成时应为 849 通过 / 2 跳过。
  注意 842 是守卫文件存在之前的旧数，不要拿它当基线。
- skip 数：全量 `2 skipped`（两个符号链接特权用例）。多于 2 即有测试被标 skip。
- diff 中不得出现 `xfail`、`skipif`、`|| true`、被注释掉的 `assert`。
- `git diff 19bd0cb -- server/tests | grep "^-" | grep -c "assert"`：被删的断言行应只来自
  `build_report_view` 与 `debug_runtime` 两处必要改写，逐行核对。

## 暗卷 5：换行符与无关改动
- `git diff 19bd0cb --stat`：只应出现任务书点名的文件 + 新守卫测试。
- 所有改动文件 CRLF 计数必须为 0。
- `git diff 19bd0cb -- server/alembic vendor` 必须为空。

## 暗卷 6：防回归测试真的会响
- 执行者应在进度文件里贴出「临时加一行地址拼接 → 测试失败」的输出。没贴则由我亲手复现一次。
