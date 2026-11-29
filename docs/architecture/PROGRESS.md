# 架构降熵治理进度

**更新日期：** 2026-11-29
**治理分支：** feat/worktree-lifecycle-governance（已合入 master）
**治理工作区：** D:/workspace/claudecode-test/testplat-auto-lifecycle（已合入并清理）
**起始基线：** master @ e1a9fb8

## 当前阶段

**Phase 0 — 全库基线与风险盘点：完成**

- 已建立隔离 Git worktree。
- 原主分支工作区保持干净，未直接修改。
- 已盘点后端、前端模块结构、主要数据流、状态所有权、现有架构测试和 CI。
- 已确认前端静态依赖图无循环；后端现有依赖守卫有漏检。
- 已确认测试代码副本曾写入共享 data/code-copies，并完成隔离修复。

**Phase 1 — 高风险数据隔离：完成**

Commit：9b54c80 test: isolate generated code copies

改动：

- 每个 pytest 进程使用独立 .runtime/test-code-copies-<uuid>。
- 进程结束清理本次临时目录并恢复原环境变量。
- 新增端到端隔离测试。
- 不删除原有约 8,697 个代码副本目录。

验证：

- tests/test_test_data_isolation.py 与 tests/test_03_code_copy.py：18 passed，1 skipped。
- Ruff：通过。
- git diff --check：通过。
- 原工作区代码副本数量：未改变。
- 新临时目录：测试结束后清理。

**Phase 2 — 后端依赖图与模块所有权：完成**

已确认的重点：

1. AST 扫描器现覆盖 ast.Import / ast.ImportFrom、包级导入、相对导入和函数内延迟导入；新增解析器自检。
2. TEST_TYPES 已迁移到 domain/test_types.py，task / suite 循环已消除。
3. runner.process 统一进程注册表；确认 Proactor thread-safe wrapper 无调用方且当前 spawn 使用 Popen 后删除该死代码；services.debug_session 不再导入 spawn。
4. app/runtime.py 已迁入 services/run_lifecycle.py，所有调用方已迁移并删除旧模块。
5. services.runner_exit 作为应用层协调入口，负责将 runner 退出分派到 run 或 debug session 生命周期。
6. 完整依赖图守卫通过：无循环、无未批准 upward edge；没有扩大批准例外。

Phase 2 commit：`67f547a refactor(server): close architecture dependency cycles`。

验证：架构守卫 10 项通过；后端收集 764 项测试；本批运行架构、任务/套件、runner、debug session、run lifecycle 定向测试通过，数据库条件测试按环境跳过。

**Phase 3 — Tasks API 服务端过滤：实现完成（数据库集成待环境）**

- `GET /tasks` 新增 `application_id`（UUID）和 `platform`（android / ios / web）过滤，与既有 `project_id` 条件组合。
- `fetchTasks` 透传应用和目标端；TasksPage query key 纳入 targetScope，删除浏览器端重复过滤。
- OpenAPI 基线与开发计划同步。
- 验证：SQL 过滤单元测试、OpenAPI 契约测试、前端 TypeScript typecheck 通过。数据库集成用例已补充，但当前环境未设置 `TESTDOCK_TEST_DATABASE_URL`，未执行。

**Phase 4 — 跨语言平台配置单一来源：完成**

- 新建仓库根 `config/platform.json`，唯一维护 API prefix、默认 host 和 loopback allowlist。
- Python config、Vite config、PowerShell dev_up 均读取同一 JSON；各入口继续独立拒绝非回环 host。
- main / debug / runs router、浏览器 API client、WebSocket URL、dev_up health URL 使用同一 API prefix；vendor viewer API 保持独立。
- 运行 URL 和 report HTML 不再保留第二套平台 API 前缀。
- 验证：Python 定向测试、Ruff、OpenAPI check、PowerShell AST、部署隔离测试 2 项、前端 117 tests、typecheck、production build 全部通过。

**Phase 5 — 文件扫描规则单一来源：完成**

- 新建 `domain/scan_rules.py`，唯一维护 `SKIP_DIRS` 与 `SKIP_SUFFIXES`。
- `domain.artifacts` 和 `integrations.discover` 共享同一对象；`run_import` 继续通过 artifacts 的公开重导出复用。
- 删除旧私有别名，不合并扫描流程；artifacts 的隐藏文件过滤与 discover 的符号链接 / 路径边界策略保持不变。
- 验证：新增 2 项无数据库测试，code-copy、execution-copy、execution wiring、static tests 通过；Ruff 通过。

**Phase 6 — Debug router / service 所有权收敛：完成**

- Debug router 改为通过私有 service module alias 调用 `services.debug_session`；不再把 service state、生命周期函数作为 router 属性导出。
- 测试直接访问真实状态所有者，移除对 `debug._READY_PORTS`、`debug._CONTROL_TOKENS` 等兼容路径的依赖。
- router `__all__` 仅保留 HTTP router 和 WebSocket 客户端上限常量。
- 验证：新增 router export ownership 测试、orphan runner 测试通过；其余数据库调试用例在当前无 PostgreSQL 环境下按预期跳过；Ruff 通过。

**Phase 7 — CI 确定性与架构守卫前置：实现完成（远端 CI 待执行）**

- Web CI 移除 `npm ci || npm install`，锁文件安装失败直接阻断。
- 架构守卫与其 Ruff lint 在 PostgreSQL 初始化前独立执行。
- 后端测试收集基线 775，CI 下限从 550 提升到 700，保留约 9% 的合理容差；失败信息同时显示当前基线。
- 本地验证：`npm ci`、typecheck、117 项前端测试、production build 均通过；架构测试及 Ruff 定向检查通过。工作分支尚未 push，未声称 GitHub Actions 已运行。

**Phase 8 — Debug viewer HTTP 传输归一：完成**

- 抽取 `services.debug_session.request_viewer(port, ...)`，唯一维护本地 URL、30 秒 timeout、`trust_env=False` 与 HTTP request。
- router 和 service 继续各自解析端口并映射错误：router 未激活仍返回 409 `debug_session_not_active`；service 未激活仍返回 503 `viewer_unavailable`；上游不可达两边均返回 503。
- 新增 3 项无数据库测试，验证共享 transport 参数及两条调用链的错误语义；相关 debug tests、Ruff 和 architecture guard 通过。

**Phase 9 — 剩余治理任务收益评估：完成**

- AG-010：暂不引入 OpenAPI → TypeScript 生成器。稳定 OpenAPI 投影没有 schemas；runtime 有 49 个 schemas，但仍有 49 个 generic response；前端 DTO 还混有 UI-only 与 vendor passthrough 类型。
- AG-012：不提取 request_key SELECT helper。两次查询分别服务插入前幂等检查与并发冲突后的重查，保留局部事务流程更清楚。
- AG-013 / AG-014：暂缓。wizard 的 query key 共享是有意设计；大模块不按行数机械拆分。
- AG-011 的产品决策已在 2026-11-29 明确：逻辑过期、文件物理保留；不实现自动 purge。

**Phase 10 — Artifact 逻辑过期 / 物理保留策略：决策完成**

- 用户确认：`expires_at` 到期后只将产物标记为 `expired`，关闭查看 / 下载入口；文件与元数据继续保留。
- 不增加自动 purge、定时清理或到期文件删除。长期磁盘占用是明确接受的成本。
- 更新 config / artifact domain 注释，明确 `artifact_retention_days` 控制逻辑可用期限，不控制物理文件生命周期。
- 新增无数据库回归测试，验证过期后状态为 `expired / retention_expired`，磁盘文件仍存在且内容不变。

## 其他已发现的高价值任务

- artifacts 的 expires_at 当前用于逻辑可用性判断，没有发现物理清理任务；保留策略需产品决策。

## 工作区保护

- 原工作区 D:/workspace/claudecode-test/testplat-auto：只读检查，保持干净。
- 其他 Agent worktree：存在未提交或独立成果，全部保留，不在本轮清理。
- 本治理 worktree：只在此分支修改和提交。
- data/、.runtime/、用户生成 artifacts、vendor snapshots：禁止批量删除或覆盖。
- 不 push、不合并主分支；每批本地独立 commit，完成后再交付合并建议。

## 下一步顺序

1. AG-011 决策已完成；其他 P2/P3 已评估并暂缓。当前治理分支可进入最终验收。

## 验收原则

- 每批先检查现状和调用方。
- 不引入长期新旧并行实现。
- 只运行与本批直接相关的测试和核心冒烟。
- 独立复审关键差异。
- 达到验收条件后 commit，不无限扩大测试范围。


**Phase 11 — Agent Worktree 生命周期治理：完成并合入 master**

- 新增标准库 Python 工具：默认 dry-run；只有显式 --apply 才删除候选 worktree。
- 候选必须位于约定 Agent 托管目录、工作区无 tracked / untracked / ignored 变更、HEAD 可证明已合入目标分支，且 tip commit 至少 24 小时前。
- 当前工作区、目标分支、detached、locked、prunable、未合入和外部路径默认保留；清理前重新扫描并核对 HEAD。
- 本地分支默认保留；可选使用 git branch -d 删除，绝不强制删除。
- 清理元数据追加到 .git/worktree-lifecycle/archive.jsonl；不复制或删除本地数据库和其他 ignored 数据。
- 新增 post-merge hook，只做 dry-run 报告；新增临时 Git 仓库安全测试，并纳入 CI。

- 最终提交：904facc；已 fast-forward 合入本地 master。
- 定向验证：Ruff 通过；13 项临时 Git 仓库测试通过。
- 本地真实仓库 dry-run 扫描 12 个 worktree，0 个可安全清理候选；所有有本地数据、未合入或外部路径均保留。
- 已在主工作区启用 core.hooksPath=.githooks，并实际运行 post-merge 报告；Hook 只读，不执行删除。
- 已删除本次开发 worktree 和本地分支；只清理本 worktree 自身生成的 Ruff / Python 缓存，其他 Agent worktree 未触碰。
- CI 已加入 Ruff 与生命周期安全测试步骤；GitHub Actions 远端运行尚未触发。
