# 架构降熵治理进度

**更新日期：** 2026-11-28
**治理分支：** refactor/architecture-entropy-20261128
**治理工作区：** D:/workspace/claudecode-test/testplat-auto-entropy
**起始基线：** master @ 0ff3269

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

**Phase 2 — 后端依赖图与模块所有权：待执行**

已确认的重点：

1. 修复 AST 导入解析器的包级导入漏检，并为解析器自身增加测试。
2. 处理 domain.task ↔ domain.suite 循环。
3. 处理 runner.spawn ↔ services.debug_session 双向依赖。
4. 将顶层 runtime.py 迁移到正确的 application service 所有权位置，更新全部调用方并删除旧路径。
5. 重新生成完整依赖图，保持现有唯一批准的 upward exception，不增加例外。

## 其他已发现的高价值任务

- Tasks 页面当前按 application 过滤的逻辑位于前端；API 仅按 project 过滤，导致同一项目下不同 application 的数据被重复拉取。
- Loopback host allowlist 在 Python 和 Vite 中重复定义。
- API prefix 在后端 main、debug router 和前端 API client 中重复定义。
- 文件扫描排除目录 / 后缀集合在 artifacts 与 discover 中重复定义。
- Debug router 将 debug service 内部状态和函数重新导出给历史测试；测试应迁移到真正的状态所有者。
- CI 使用 npm ci || npm install，锁文件存在时仍允许非锁定安装回退。
- CI 测试数量阈值仍为 550，而当前后端收集数为 760。
- artifacts 的 expires_at 当前用于逻辑可用性判断，没有发现物理清理任务；保留策略需产品决策。

## 工作区保护

- 原工作区 D:/workspace/claudecode-test/testplat-auto：只读检查，保持干净。
- 其他 Agent worktree：存在未提交或独立成果，全部保留，不在本轮清理。
- 本治理 worktree：只在此分支修改和提交。
- data/、.runtime/、用户生成 artifacts、vendor snapshots：禁止批量删除或覆盖。
- 不 push、不合并主分支；每批本地独立 commit，完成后再交付合并建议。

## 下一步顺序

1. 后端依赖图扫描器和模块循环治理。
2. Tasks API 增加 application / platform 服务端过滤，迁移 UI 调用方。
3. 跨语言共享平台配置，统一 loopback allowlist 与 API prefix。
4. 文件扫描规则唯一来源。
5. Debug router 测试兼容导出清理。
6. CI 确定性安装与架构守卫前置。
7. 对剩余 P2/P3 任务重新做收益 / 风险评估。

## 验收原则

- 每批先检查现状和调用方。
- 不引入长期新旧并行实现。
- 只运行与本批直接相关的测试和核心冒烟。
- 独立复审关键差异。
- 达到验收条件后 commit，不无限扩大测试范围。
