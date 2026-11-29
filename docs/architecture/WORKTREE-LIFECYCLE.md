# Agent Worktree 生命周期治理

## 目标与边界

统一管理本仓库通过 Git worktree 创建的 Agent 工作区，减少已经合并的旧工作区长期堆积。

本机制只处理 Git worktree 目录和可选的本地分支，不清理业务数据、运行环境或测试产物。归档只保存 Git 元数据，不复制工作区文件。

## 生命周期

1. Agent 在独立 worktree 中开发，完成后提交。
2. 代码合并到目标分支并推送。
3. 合并后的本地 post-merge hook 自动执行只读扫描，列出可清理候选。
4. 人工检查候选后，显式执行 --apply。
5. 成功移除的工作区写入本地审计日志；本地分支默认保留，可单独选择删除。

自动扫描不等于自动删除。Hook 永远不执行破坏性操作，避免在 Agent 仍使用工作区时误删。

## 候选资格

默认只有同时满足以下条件的 worktree 才会成为删除候选：

- 不是当前执行命令的工作区，也不是目标分支本身。
- 位于 .agents/worktrees/、.claude/worktrees/、.codex/worktrees/ 或 .worktrees/。
- 不是 detached HEAD、bare worktree、locked worktree 或 Git 标记为 prunable 的条目。
- 工作区路径存在。
- git status --porcelain --untracked-files=all --ignored=matching 为空，即没有未提交、未跟踪或 ignored 文件。
- worktree 的 HEAD 是目标分支的祖先，能够由 Git 明确证明已合入。
- 分支 tip commit 至少 24 小时前；年龄按提交时间计算，不按目录时间计算。

以下情况一律保留：

- 有未提交修改、未跟踪文件或 ignored 文件。包括 .runtime/、数据库、data/、node_modules/ 等本地数据。
- 尚未合入目标分支。
- detached、locked 或 prunable worktree。
- 默认托管目录之外的 worktree。
- 最近 24 小时内产生 tip commit 的 worktree。

Squash merge / rebase 后，原分支 tip 可能不再是目标分支祖先。为避免错误判断，这类 worktree 默认保留；不要通过强制删除绕过。应先人工确认 PR / commit 对应关系，再单独处理。

## 使用命令

在仓库根目录执行。

~~~powershell
# 1. 更新远端引用
git fetch origin

# 2. 只读扫描（默认行为）
python scripts/worktree_lifecycle.py

# 3. 执行安全清理；只移除报告为 REMOVE 的候选
python scripts/worktree_lifecycle.py --apply

# 4. 清理工作区后，同时尝试删除对应的本地已合并分支
#    使用 git branch -d，不使用 -D；删除失败会保留分支
python scripts/worktree_lifecycle.py --apply --delete-merged-branches

# 5. 对托管目录之外的 worktree，必须显式 opt-in
python scripts/worktree_lifecycle.py --apply --include-external

# 6. 若已人工确认，无需等待 24 小时
python scripts/worktree_lifecycle.py --apply --min-age-hours 0
~~~

--base 可覆盖默认目标分支。从本地 master / main 执行时优先使用当前本地分支；从其他 worktree 执行时优先使用 origin/HEAD，再回退到 origin/master、origin/main、master、main。

## 活跃 Agent 的保护

脚本无法可靠判断某个 CLI Agent 进程是否仍在使用一个干净的工作区。开始长任务时，应锁定对应 worktree：

~~~powershell
git worktree lock "D:\path\to\worktree" --reason "Agent task still active"
~~~

任务结束后解锁：

~~~powershell
git worktree unlock "D:\path\to\worktree"
~~~

锁定状态由 git worktree list --porcelain 提供，脚本会无条件保留 locked worktree。

## 合并后自动扫描

启用仓库内的 Git hook（每个本地 clone 配置一次）：

~~~powershell
git config --local core.hooksPath .githooks
~~~

.githooks/post-merge 只运行默认 dry-run 报告，不删除文件、不删除分支，也不会让合并因扫描失败而失败。

关闭：

~~~powershell
git config --local --unset core.hooksPath
~~~

## 审计记录

每次清理尝试将追加到：

~~~text
.git/worktree-lifecycle/archive.jsonl
~~~

记录包含事件类型、时间、目标分支、worktree 路径、分支名、HEAD SHA 和处理原因。它是本地 Git 元数据，不提交、不推送，也不保存源文件或数据库内容。

## 自动化验证

~~~powershell
python scripts/test_worktree_lifecycle.py
python -m ruff check --config server/pyproject.toml scripts/worktree_lifecycle.py scripts/test_worktree_lifecycle.py
~~~

测试使用临时 Git 仓库，不会操作当前项目的真实 worktree。
