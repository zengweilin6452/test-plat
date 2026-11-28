# 后端：加强控制面地址守卫，堵住换写法绕过

## 这活为什么干
`server/tests/test_architecture.py` 里有个守卫，规定控制面地址只能在 `domain/control.py` 拼一处。它现在只认 `"http://%s:%d"` 这一种写法，改成 f-string 就能绕过。同一份文件用 f-string 注入后实测：旧守卫通过，漏洞真实存在。

## 任务 0：先核验，对不上就停
- 工作目录 `D:/workspace/claudecode-test/testplat-auto/.claude/worktrees/arch-governance`，分支 `worktree-arch-governance`。**只改 `server/tests/test_architecture.py` 这一个文件**。不新开 worktree。
- 在它的 `server/` 子目录执行，输出必须一致：

```bash
python -m pytest tests/test_architecture.py -p no:cacheprovider -o addopts="" -q | tail -1
```
`7 passed`
```bash
wc -l < tests/test_architecture.py
```
`329`

- 核验后先写 `.scratch/arch-governance/executor-PROGRESS-03.md`（不超过 10 行：理解的目标、顺序、最大风险），再动工。

## 要做的 1 件事（1 个 commit）
把 `tests/test_architecture.py` 的**第 187 到 212 行**（含首尾）整段替换为 `.scratch/arch-governance/task-brief-03.guard-block.py` 的全文。附件一个字符都不要改。

这段的范围：以 `# 控制面地址唯一来源` 那三行横幅开头，到函数 `test_control_url_literal_has_single_source` 的最后一行 `    )` 为止。第 213 行是一个空行，第 214 行也是空行，都不要动。

建议用行号切片做，不要手工挑：
- 前 186 行保留，接附件全文，接原文件第 213 行起。
- 写文件用二进制或指定 `newline="\n"`。

替换后立刻核对四件事，任何一件对不上就回滚重做：
```bash
wc -l < tests/test_architecture.py
```
`430`
```bash
grep -c "^# 包名规则唯一来源" tests/test_architecture.py
```
`1`
```bash
grep -n "^def test_" tests/test_architecture.py
```
共 8 个测试，其中 2 个名字含 `control_url`

再核对替换后那段与附件完全相同：
```bash
diff <(sed -n '187,313p' tests/test_architecture.py) ../.scratch/arch-governance/task-brief-03.guard-block.py
```
无输出

## 防回归检查
先证明旧守卫确实有漏洞，再证明新守卫补上了。两步都把输出贴进进度文件。
1. 替换**之前**：在 `app/runner/spawn.py` 末尾临时追加下面 3 行，跑任务 0 的第一条命令。旧守卫应该**仍然通过**（说明它看不见）。随后 `git checkout -- app/runner/spawn.py` 还原。
```python
def _probe_inject():
    from ..config import settings
    return f"http://{settings.host}:{settings.port}"
```
2. 替换**之后**：再做一次同样的临时追加，跑同一条命令。新守卫必须**失败**并指出 `runner/spawn.py`。随后还原，并用 `git status --short` 确认 `app/` 下没有改动。

## 不许（违反即不合格）
- 不许改附件内容，不许改守卫的判定逻辑、`CONTROL_URL_RULE_OWNER` 与自检用例。
- 不许动 `server/tests/test_architecture.py` 以外的任何文件。`app/`、`vendor/`、`web/`、迁移都不许动；两次临时注入必须还原。
- 不许让测试变绿而放松检查：不加 skip/xfail，不删断言，不用 `|| true`。
- 不 push，不开 PR。对不上就停，写 `BLOCKED.md`。

## 完成条件（在 `server/` 执行）
```bash
python -m pytest tests/test_architecture.py -p no:cacheprovider -o addopts="" -v 2>&1 | grep -E "PASSED|FAILED|passed|failed"
```
8 行 `PASSED`，0 个 `FAILED`，末尾 `8 passed`

```bash
git status --short
```
只出现 `.scratch/arch-governance/executor-PROGRESS-03.md`（进度文件留到验收时再提交，这次不要提交它）

```bash
git diff --stat HEAD~1 HEAD
```
只改了 `server/tests/test_architecture.py` 这 1 个文件

## 同一验收连败 3 次就停，写 `BLOCKED.md` 说明卡在哪。

## 未经确认就替你定的 3 处（有异议先停下）
- 判据改为「同一条语句里既有 URL 字面量、又读取 `settings.host` 或 `settings.port`」。所以跨行书写也会被抓到。
- docstring 里的说明文字不算违规；一个普通字符串值里同时写着 URL 和 `settings.host` 的，会被判违规（仓库里没有这种写法）。
- 不用 ruff 验收：项目配置把 `tests/` 排除在强制检查之外，对这个文件不生效。
