# 架构降熵优化任务池

优先级由收益、风险、依赖和实施成本共同决定。状态只代表当前治理分支。

| ID | 优先级 | 任务 | 当前证据 | 状态 |
|---|---|---|---|---|
| AG-001 | P0 | pytest 代码副本文件系统隔离 | _make_code_copy() 曾落入共享 data/code-copies | **完成** |
| AG-002 | P1 | 修复后端 AST 依赖扫描漏检 | 覆盖 ast.Import / ImportFrom、包级与相对导入、__init__.py、函数内 import；10 项守卫通过 | **完成** |
| AG-003 | P1 | 消除后端模块循环和错误所有权 | TEST_TYPES 独立目录；runner.process / services.runner_exit 明确职责；runtime 迁移；无循环 | **完成** |
| AG-004 | P1 | Tasks API 增加 application / platform 服务端过滤 | GET /tasks 支持 UUID application_id + platform；TasksPage 移除本地过滤；OpenAPI 与 typecheck 通过；DB 集成测试待环境 | **实现完成** |
| AG-005 | P1 | Loopback allowlist 和 API prefix 跨语言单一来源 | config/platform.json 被 Python、Vite、PowerShell 读取；API_PREFIX / API_BASE、生成 URL 与 dev_up health path 统一 | **完成** |
| AG-006 | P2 | 统一递归文件扫描排除策略 | domain/scan_rules.py 唯一维护目录与后缀集合；artifacts / discover 共享对象；行为差异保留 | **完成** |
| AG-007 | P2 | 清理 Debug router 对 service 私有状态的兼容导出 | 测试直接引用 services.debug_session；router 不再导出 service state / lifecycle helper | **完成** |
| AG-008 | P2 | 统一 viewer HTTP 转发的共同传输实现 | services.debug_session.request_viewer 共享 HTTP client；router 409 / service 503 缺失端口语义保留 | **完成** |
| AG-009 | P2 | CI 安装和架构守卫确定性 | npm ci only；架构守卫在 PostgreSQL 前执行；用例基线 775、最低门槛 700 | **实现完成（远端 CI 待执行）** |
| AG-010 | P2 | API TS 类型从 OpenAPI 生成的收益评估 | runtime OpenAPI 有 49 schemas，但 49 个响应仍为无 properties 的 generic object；前端还含 UI / vendor 类型 | **暂缓** |
| AG-011 | P2 | 明确 artifacts 过期后的物理保留策略 | 用户已确认：expires_at 到期只关闭业务访问；文件持续保留，不自动 purge | **决策完成** |
| AG-012 | P3 | 评估 request_key 查询是否值得提取 | 同一 SELECT 在 _insert_run 内出现 2 次，分别用于插入前检查与冲突后重查 | **暂缓** |
| AG-013 | P3 | 前端 query key 工厂 | 多处 query keys 分散，但 wizard 的重复 key 是有意共享缓存 | 暂缓 |
| AG-014 | P3 | 大模块拆分 | DebugDrawer、runs router、leases 较大，但有状态 / 事务 / 时间耦合 | 暂缓 |
| AG-015 | P1 | Agent Worktree 生命周期治理 | 默认只读扫描；clean + merged + aged + managed 才可清理；ignored / local data / locked / external 保留；13 项测试通过 | **完成** |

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
- runner 退出事件通过 services.runner_exit 应用层协调服务分派到 run_lifecycle / debug_session，不由 runner.spawn 直接导入具体 debug session service。
- runner.process 持有进程注册表、进程查找 API；debug_session 只使用公开进程接口，不访问 spawn 私有状态。
- 确认旧 thread-safe spawn wrapper 没有调用方且 Popen 路径不需要 Proactor，已删除死代码；debug router 直接调用唯一 spawn 实现。

**验收：**

- 行为不变，run terminalization、debug close、orphan recovery 的关键路径有针对性测试。
- 所有旧 import 路径和调用方完成迁移；app/runtime.py 已删除。
- 不保留兼容 wrapper，除非存在真实外部契约。
- run exit、debug exit、orphan recovery 有定向测试；架构守卫 10 项通过。

## AG-004 — Tasks 服务端过滤

**范围：**

- Tasks API 支持可选 application_id 和 platform 过滤。
- 前端 fetchTasks 传递当前 app / target scope。
- 删除重复的前端过滤逻辑，保留与 API 语义不同的展示过滤。
- 为跨 application / platform 的任务列表增加针对性 API 测试。

**验收：**

- 同一 project 下不同 application 的任务不会互相混入查询结果。
- 不传筛选参数时保持原有全 project 行为。
- 旧 API 调用方兼容；新增参数追加到 fetchTasks 尾部。
- SQL 过滤单元测试、OpenAPI 参数契约和前端 typecheck 通过。
- 已增加 PostgreSQL 集成测试；当前执行环境未配置 TESTDOCK_TEST_DATABASE_URL，数据库用例待有测试库时运行。

## AG-005 — 跨语言平台配置

**范围：**

- 将 API prefix、default host 和 loopback host allowlist 放入仓库根 `config/platform.json`。
- Python `config.py`、Vite `vite.config.ts`、PowerShell `scripts/dev_up.ps1` 读取同一 JSON。
- `main.py`、debug / runs router、浏览器 API client 和 WebSocket URL 共用同一 API prefix。
- Vite API proxy root 从 API prefix 派生；dev_up health URL 使用同一 prefix。
- vendor viewer 自己的 `/api/v1/*` 协议不属于平台 API prefix，不替换。

**验收：**

- 每个概念只有一个静态定义；错误消息也从共享 allowlist 生成。
- Python loopback 测试、Vite build、frontend 117 tests、typecheck 通过。
- PowerShell dev_up AST 解析通过；OpenAPI contract 不变。
- 默认监听行为、API URL 和安全策略不变；无环境变量默认值重复定义。
## AG-006 — 文件扫描规则

**范围：**

- `domain/scan_rules.py` 唯一维护 `SKIP_DIRS` 和 `SKIP_SUFFIXES`。
- `domain.artifacts` 公开重导出这两个常量，供 `run_import` 继续使用。
- `integrations.discover` 直接导入同一对象；删除 `_SKIP_DIRS`、`_SKIP_SUFFIXES`、`_SKIP_DIR_NAMES` 等旧别名。
- 只统一目录与后缀集合；artifacts 的隐藏文件过滤、discover 的 symlink / trusted-root / path-boundary 校验保持原样。

**验收：**

- 两个扫描器引用同一常量对象；无重复集合和旧私有别名。
- 测试验证共同排除行为，以及隐藏文件策略的既有差异。
- code-copy、execution-copy、run-import 定向测试通过。
## AG-007 — Debug router 导出边界

- 测试对状态和生命周期函数的引用统一迁移到 `services.debug_session`。
- `routers.debug` 通过私有 service module alias 调用服务，不再导入 / 暴露状态字典和生命周期 helper。
- router `__all__` 只保留 `router` 与 `MAX_WS_CLIENTS_PER_SESSION`。
- 新增无数据库测试，防止 service state 重新从 router 暴露。

## AG-008 — viewer 转发

- `services.debug_session.request_viewer(port, ...)` 唯一维护 viewer HTTP client、URL 构造、timeout 和 trust_env 策略。
- router / service 各自负责端口解析与错误映射：router 缺失端口仍为 409 `debug_session_not_active`；service 缺失端口仍为 503 `viewer_unavailable`；上游不可达两边均为 503。
- 新增无数据库测试覆盖 transport 参数与错误语义；不拆分 DebugDrawer 或 WebSocket 状态机。

## AG-009 — CI

- 前端 CI 只使用 `npm ci`，锁文件安装失败直接失败，不回退 `npm install`。
- 在 PostgreSQL 初始化前单独运行 `tests/test_architecture.py`，并显式 Ruff lint 该测试文件。
- 后端当前收集基线 772，CI 最低门槛设为 700（约 9% 容差）；低于门槛明确失败。
- 本地 `npm ci`、typecheck、117 项前端测试和 production build 均已验证。
- 当前工作分支未 push，GitHub Actions 完整运行待后续触发。

## 需要决策的任务

**AG-011 artifacts retention — 决策完成：逻辑过期、物理保留。**

- `expires_at` 到期后，API / 报告将产物标记为 `expired`，不再提供 view / download 入口。
- 文件和 artifacts 元数据继续保留；不增加自动 purge、定时清理或过期文件删除。
- 过期文件持续占用磁盘空间，这是当前明确接受的成本；未来若需释放空间，必须另行提出独立清理策略与审批，不得复用逻辑过期机制偷偷删除。
- 新增无数据库回归测试：过期产物不可用，但文件仍存在且内容不变。

**AG-010 OpenAPI type generation — 评估结论：暂缓。**

- `docs/contracts/openapi.json` 是稳定投影，当前没有 `components.schemas`。
- runtime `app.openapi()` 有 49 个 schema，但有 49 个响应仍为无 properties 的 generic object，生成结果无法覆盖真实响应结构。
- `web/src/types.ts` 混有 `TargetScope`、`DisplayStatus`、`TestModule` 等 UI 类型；`web/src/api/types.ts` 还包含 vendor passthrough / report 类型，不能由平台 OpenAPI 完整生成。
- 全量生成会新增生成器依赖、生成文件和 CI 步骤，却仍需保留大量手写类型；当前净复杂度收益不足。
- 复议条件：先补齐核心 API 的显式 response_model，并让契约基线保留 schemas；届时只生成确实能替代的 API DTO。

**AG-012 request_key query — 评估结论：暂缓。**

- `runs.py::_insert_run` 中同一 SELECT 只有两处：插入前快速检查，以及 `ON CONFLICT DO NOTHING` 后的并发竞争重查。
- 两处位于同一幂等事务流程，语义清晰；提取 helper 只会增加跳转，不会消除业务规则或减少真实重复实现。

**AG-013 / AG-014：** 暂缓。wizard query key 的共享缓存是有意行为；大模块不按行数机械拆分，待出现独立职责或真实修改冲突再拆。
