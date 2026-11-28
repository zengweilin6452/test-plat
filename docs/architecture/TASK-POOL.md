# 架构降熵优化任务池

优先级由收益、风险、依赖和实施成本共同决定。状态只代表当前治理分支。

| ID | 优先级 | 任务 | 当前证据 | 状态 |
|---|---|---|---|---|
| AG-001 | P0 | pytest 代码副本文件系统隔离 | _make_code_copy() 曾落入共享 data/code-copies | **完成** |
| AG-002 | P1 | 修复后端 AST 依赖扫描漏检 | 忽略 ast.Import；包级导入无法解析到子模块；__init__.py 名称错误 | 待执行 |
| AG-003 | P1 | 消除后端模块循环和错误所有权 | task/suite、runner/debug_session 双向依赖；runtime 被 routers/runner 导入 | 待执行 |
| AG-004 | P1 | Tasks API 增加 application / platform 服务端过滤 | TasksPage 在前端过滤；API 仅按 project 过滤 | 待执行 |
| AG-005 | P1 | Loopback allowlist 和 API prefix 跨语言单一来源 | config.py、vite.config.ts、main.py、debug.py、api/client.ts 多处定义 | 待执行 |
| AG-006 | P2 | 统一递归文件扫描排除策略 | artifacts 与 discover 维护相同目录和后缀集合 | 待执行 |
| AG-007 | P2 | 清理 Debug router 对 service 私有状态的兼容导出 | 多个测试通过 routers.debug 访问 service 状态和函数 | 待执行 |
| AG-008 | P2 | 统一 viewer HTTP 转发的共同传输实现 | router/service 有相似实现，但错误语义不同 | 待分析 |
| AG-009 | P2 | CI 安装和架构守卫确定性 | npm ci || npm install；架构测试未在 DB 前置阶段运行；测试下限 550，当前收集 760 | 待执行 |
| AG-010 | P2 | API TS 类型从 OpenAPI 生成的收益评估 | Pydantic/OpenAPI 与人工 TS DTO 需要同步；尚无证据表明生成成本一定更低 | 待评估 |
| AG-011 | P2 | 明确 artifacts 过期后的物理保留策略 | expires_at 只影响逻辑可用性；未发现物理 purge | **待产品决策** |
| AG-012 | P3 | 评估 request_key 查询是否值得提取 | 同一查询在 runs router 出现 3 次 | 待评估 |
| AG-013 | P3 | 前端 query key 工厂 | 多处 query keys 分散，但 wizard 的重复 key 是有意共享缓存 | 暂缓 |
| AG-014 | P3 | 大模块拆分 | DebugDrawer、runs router、leases 较大，但有状态 / 事务 / 时间耦合 | 暂缓 |

## AG-001 — pytest 文件系统隔离

**验收：**

- pytest 进程默认使用独立临时代码副本根目录。
- 结束时只删除本次临时根目录。
- 恢复调用前环境变量。
- 不触碰原有 data/code-copies。
- 已由 commit 9b54c80 完成。

## AG-002 — 后端依赖扫描器

**范围：**

- 将 __init__.py 解析为其所属 package module。
- 同时扫描 ast.Import 与 ast.ImportFrom。
- 对 from . import submodule、from .. import module、from ..pkg import submodule 正确解析 base package 和 submodule。
- 保留函数内部的 local import 检查。
- 未归类的顶层模块不得绕过分层守卫。
- 为解析器添加纯 AST 单元测试。
- 修复后端真实循环和 upward edges，不允许通过扩大 allowlist 让测试变绿。

**验收：**

- 所有 app 模块都有明确层级。
- 无未批准 upward edge。
- 无未批准 import cycle。
- domain.gates → integrations.mobile_perf.load_judge 保留现有批准理由，不增加其他例外。

## AG-003 — 后端模块所有权

**候选迁移：**

- app/runtime.py 的 run finalization / report projection 职责归入 services/run_lifecycle.py，迁移所有调用方并删除旧模块，不保留无必要转发层。
- TEST_TYPES 从 task module 抽到唯一的领域 catalog，消除 task/suite 循环；所有调用方迁移。
- runner 退出时不再直接导入 debug session service；通过明确的退出回调或应用层协调接口完成 session close。
- runner 进程查找 / 终止能力归 runner 所有，service 不直接操作 runner 私有 _PROCESSES。
- 删除不再使用的 thread-safe spawn 包装；先确认所有调用方。

**验收：**

- 行为不变，run terminalization、debug close、orphan recovery 的关键路径有针对性测试。
- 所有旧 import 路径和调用方完成迁移。
- 不保留兼容 wrapper，除非存在真实外部契约。
- 相关架构守卫通过。

## AG-004 — Tasks 服务端过滤

**范围：**

- Tasks API 支持可选 application_id 和 platform 过滤。
- 前端 fetchTasks 传递当前 app / target scope。
- 删除重复的前端过滤逻辑，保留与 API 语义不同的展示过滤。
- 为跨 application / platform 的任务列表增加针对性 API 测试。

**验收：**

- 同一 project 下不同 application 的任务不会互相混入查询结果。
- 不传筛选参数时保持原有全 project 行为。
- 旧 API 调用方兼容。
- 后端定向测试、前端 typecheck / test 通过。

## AG-005 — 跨语言平台配置

**范围：**

- 将 loopback host allowlist 与 API prefix 放入一个可由 Python 和 Vite 读取的共享静态配置。
- Python、Vite、前端 API client 全部读取同一来源。
- 不改变默认监听行为、URL 或安全策略。
- 删除旧常量定义，增加一致性测试。

**验收：**

- 每个概念只有一个静态定义。
- backend startup、Vite config、frontend build 通过。
- 不通过环境变量默认值在多个语言中重复定义。

## AG-006 — 文件扫描规则

**范围：**

- 复用 artifacts / discover 的共同目录和后缀排除规则。
- 删除旧别名和重复集合。
- 保留两个工作流各自不同的路径校验和安全策略。

**验收：**

- 排除集合只有一个权威定义。
- 源码发现、制品扫描行为不变。
- 相关测试通过。

## AG-007 / AG-008 — Debug 边界

- 先把测试对 service 私有状态的引用迁移到真正状态所有者。
- 再删除 router 的测试兼容导出。
- viewer 转发只抽取共同 HTTP 传输；保留 session-not-active 与 viewer-unavailable 的不同错误语义。
- 不在此任务中拆分 DebugDrawer 或 WebSocket 状态机。

## AG-009 — CI

- 锁文件存在时只使用 npm ci，不静默回退到非锁定安装。
- 将架构守卫放入数据库测试前置阶段。
- 单独 lint 架构守卫测试文件，或调整 Ruff 测试排除策略。
- 更新过时的测试数量下限，使用当前收集基线并保留合理容差。

## 需要决策的任务

**AG-011 artifacts retention：** 当前过期意味着不可用还是必须物理删除？删除前需确定 grace period、运行中引用、审计要求、恢复方式和磁盘清理触发条件。决策前只记录风险，不实现删除。

**AG-010 OpenAPI type generation：** 先比较生成代码、开发依赖、CI、手写 UI 类型边界和迁移成本；若不能减少总复杂度则保持现状。
