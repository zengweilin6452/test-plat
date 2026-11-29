# ADR 0003：Agent Worktree 生命周期治理

- **状态：** Accepted
- **日期：** 2026-11-29
- **范围：** 本地开发工作流 / Git worktree

## 背景

仓库长期使用多个 CLI Agent 并行开发。任务合并后，旧 worktree、分支和本地缓存可能继续占用磁盘；但 worktree 也可能包含未提交成果、ignored 数据库、运行环境或仍被 Agent 使用的文件。

仅凭“分支已合并”或“工作区看起来干净”就直接删除，会丢失 Git 默认不展示的 ignored 数据，也可能中断仍在使用的 Agent 工作区。

## 决策

- 使用仓库内标准库 Python 脚本统一扫描和清理，不引入额外依赖。
- 默认只读报告；破坏性清理必须显式传入 --apply。
- 仅自动处理仓库内约定的 Agent worktree 目录；外部路径必须显式 opt-in。
- 只有 Git 能证明 HEAD 是目标分支祖先，且提交至少 24 小时前，才进入候选。
- 当前工作区、目标分支、detached、locked、prunable、未合入、存在未提交 / 未跟踪 / ignored 内容的 worktree 一律保留。
- 清理前重新扫描并核对 HEAD；使用 git worktree remove，不使用强制删除。
- 本地分支默认保留；用户显式指定后才使用 git branch -d 尝试删除，绝不使用 -D。
- post-merge hook 只运行 dry-run 报告，不执行删除，也不阻断合并。
- 清理审计只写入 Git common dir 下的 .git/worktree-lifecycle/archive.jsonl，不归档源文件和本地数据库。

## 后果

**正面：**

- 合并后能快速识别已过期且确实可安全删除的 Agent 工作区。
- ignored 文件和本地数据成为明确的保护条件，不会因为 Git status 默认输出干净就被误删。
- 清理行为可审计；分支删除与 worktree 删除分离。
- hook 为本地 merge 提供自动提示，但不会引入隐式破坏性副作用。

**限制：**

- 运行中的 Agent 进程无法仅通过 Git 状态可靠识别；长任务应使用 git worktree lock。
- squash merge / rebase 后原 HEAD 不一定是目标分支祖先，此类工作区会保留，等待人工确认。
- 外部 Agent 管理器创建的 worktree 默认不自动清理。
- 审计日志保存在本地 Git 元数据，不随仓库推送。

## 验证

- scripts/test_worktree_lifecycle.py：临时 Git 仓库测试。
- Ruff 定向检查。
- 本地真实仓库 dry-run。
