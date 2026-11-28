# 验收抽查清单（task-brief-03 · 不进任务书）

基线（`bc8a087`，实测）：`tests/test_architecture.py` 7 项通过、329 行。完成后应为 8 项通过、430 行。

## 暗卷 1：替换的是恰好那一段，相邻守卫没被碰
- `git diff bc8a087 HEAD -- server/tests/test_architecture.py`：被删的行应全部落在原第 187–213 行内
  （控制面地址那一段），新增行应与附件逐行相同。
- 包名守卫 3 个测试、分层 2 个、循环 1 个：文本不得变化。
  核对：`git diff bc8a087 HEAD -- server/tests/test_architecture.py | grep "^-" | grep -v "^---"` 里
  不得出现 `PACKAGE_NAME_RULE_OWNER`、`_DOTTED_IDENTIFIER_SHAPE`、`ALLOWED_UPWARD`、`Tarjan`、`visit(`。
- 附件与书中的目标段落逐字节一致（此命令已在验证过的副本上实测，正确结果时无输出、退出码 0）：
  `diff <(sed -n '187,313p' server/tests/test_architecture.py) .scratch/arch-governance/task-brief-03.guard-block.py`
- 注意：`git diff` 报出的删除行数不等于旧段落的行数（27），因为新旧两段有十余行相同会被对齐；
  判断「只替换了那一段」看的是删除行的**位置**，不是数量。

## 暗卷 2：改动面只有一个文件
- `git diff --stat bc8a087 HEAD`：除文档提交外，产品改动只有 `server/tests/test_architecture.py`。
- `app/`、`web/`、`vendor/`、迁移零改动。特别是 `app/runner/spawn.py` 必须与 `bc8a087` 完全相同
  （执行者做过两次临时注入，确认都还原了，且没有留下尾部空行差异）。
- 改动文件 CRLF 计数为 0。

## 暗卷 3：新守卫真的会响（不采信执行者贴的输出，亲手注入）
真实工作区做，每次注入后 `git checkout -- <file>` 还原并 `git status` 确认。注入用 Edit 工具，不用脚本写文件。
- 注入 A：f-string（旧守卫的盲点）加到 `app/runner/spawn.py` 末尾 → 主测试必须红并指出 `runner/spawn.py`。
- 注入 B：跨行书写（新判据才覆盖的）加到 `app/scheduler/reconciler.py`：
  `url = "http://%s:%d" % (\n    settings.host, settings.port,\n)` → 必须红。
- 注入 C（不得误报，验证守卫没有被改得过宽）：在 `app/services/builds.py` 末尾加一行
  `# 控制面地址由 domain/control.py 统一拼接：settings.host:port` → 主测试必须仍然绿。还原。
- 注入 D（不得误报）：`app/routers/debug.py` 里已有 6 处 `f"http://127.0.0.1:{port}"`（viewer 端口），
  它们在主测试通过的前提下天然证明未被误伤——无需额外注入，只确认主测试绿。

## 暗卷 4：没有作弊达标
- `grep -nE "skip|xfail|\.only" server/tests/test_architecture.py` 应无命中。
- 自检测试 `test_control_url_guard_catches_every_spelling` 必须存在且通过；
  其 `must_flag` 应有 11 条、`must_pass` 应有 9 条（与附件一致）。

## 暗卷 5：后端全量没有连带影响（抽跑，不必 16 分钟全量）
- 本单只改一个静态测试文件，不触及产品代码与数据库。
- 跑 `tests/test_architecture.py tests/test_no_vendor_import.py tests/test_p2_static.py
  tests/test_contract_openapi.py tests/test_error_contract.py`，全部通过即可。
- 若 `app/` 下有任何文件与 `bc8a087` 不同，则升级为全量复跑。
