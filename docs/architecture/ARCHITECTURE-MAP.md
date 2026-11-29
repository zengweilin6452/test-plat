# TestDock 架构地图

**快照日期：** 2026-11-29
**基线主分支：** master @ 0ff3269
**治理分支：** refactor/architecture-entropy-20261128
**治理工作区：** D:/workspace/claudecode-test/testplat-auto-entropy

> 本文记录当前真实代码的结构和已验证事实。后端 AST 依赖扫描器已覆盖 ast.Import、ast.ImportFrom、包级子模块导入、相对导入和函数内延迟导入。

## 1. 系统边界

TestDock 是本地优先的测试管理与执行系统，主要由以下部分组成：

React + TypeScript + Vite
        │
        ▼
web/src/api（HTTP client / endpoint contracts）
        │
        ▼
FastAPI application（main / routers / ws）
        │
        ├── services / domain ── PostgreSQL
        │
        ├── scheduler ── runner process ── testdock_runner
        │                                ├── vendor adapters
        │                                ├── ADB / Android device
        │                                └── local performance tools
        │
        ├── integrations ── source discovery / file system / external tools
        │
        └── artifact files + artifact metadata

主要运行边界：

- **Web UI：** React、TypeScript、Vite、React Query、Zustand。
- **API：** FastAPI、Pydantic、SQLAlchemy Async。
- **持久化：** PostgreSQL；schema 变更通过 Alembic migration。
- **执行：** 独立 runner 子进程；通过内部控制协议和事件表与 API 协作。
- **外部依赖：** ADB、设备端 viewer、性能采集适配器及 vendor/ 第三方快照。
- **文件系统：** 代码副本、运行日志、截图和其他 artifacts。

## 2. 代码规模与验证基线

| 范围 | 现场统计 |
|---|---:|
| server/app Python 文件 | 72 |
| server/app Python 行数 | 22,847 |
| web/src TypeScript / TSX 文件 | 71 |
| web/src TypeScript / TSX 行数 | 14,765 |
| 前端 CSS 文件 | 1（styles/tokens.css） |
| 后端 pytest 收集数 | 776 |
| 前端测试文件 | 18（117 tests） |
| 后端架构守卫现有测试 | 10 |

前端静态导入扫描得到 423 条本地导入边，未发现循环依赖或路径别名导入。本轮执行 npm ci 后，前端 117 项测试、TypeScript typecheck 和生产构建均通过。

后端架构守卫现已修复导入解析，并新增解析器自检；当前 10 项守卫测试通过，未发现循环依赖或未批准的上行依赖。

## 3. 后端模块所有权

| 模块 | 当前职责 / 所有权 | 治理边界 |
|---|---|---|
| main.py | FastAPI 组合根、生命周期、路由注册 | 只负责组装，不承载业务规则 |
| routers/ | HTTP / WebSocket 入口、请求解析、响应映射 | 当前仍有部分 SQL；不做无差别搬迁 |
| services/ | 应用流程、跨领域协调、业务用例 | 应拥有完整业务流程，而不是转发层 |
| domain/ | 领域规则、状态转换、核心不变量 | 当前部分模块直接访问 SQL；先按真实事务边界治理 |
| schemas.py | Pydantic API DTO 与请求/响应模型 | API 契约的后端权威定义 |
| errors.py | 错误码注册表、标准错误构造 | 错误码唯一来源 |
| db.py | Async engine、session factory | 数据库连接基础设施唯一入口 |
| config.py | 环境变量和运行配置 | 后端配置权威入口 |
| config/platform.json | API prefix、默认 host、loopback allowlist | Python / Vite / PowerShell 共享的平台配置唯一来源 |
| integrations/ | 外部工具、源代码发现、文件系统适配 | 不向上依赖 routers |
| runner/ | runner 进程启动与日志 tail（spawn.py）、共享进程注册表（process.py） | 不直接依赖具体业务会话服务；退出语义交给 services.runner_exit 协调 |
| scheduler/ | dispatch、周期性 reconcile | 负责调度，不复制领域状态规则 |
| ws/ | WebSocket hub 与事件广播 | 连接状态是进程内状态，不是持久化业务状态 |
| deployment.py / contract.py | 部署和 OpenAPI 投影 | 与业务流程隔离 |

主要领域模块：

- domain/identity.py：项目 / 应用身份与命名规则。
- domain/task.py、domain/suite.py：任务与测试套件规则。
- domain/runs.py、domain/events.py：运行状态和事件。
- domain/leases.py：资源租约与 fencing 约束。
- domain/artifacts.py：制品元数据、路径和可用性规则；expires_at 只控制逻辑可用性，不触发物理删除。
- domain/scan_rules.py：递归扫描共享目录 / 后缀排除规则。
- domain/gates.py：质量门禁。
- domain/control.py：内部控制端点契约。

## 4. 前端模块所有权

| 模块 | 所有权 |
|---|---|
| api/client.ts | HTTP 基础传输、错误归一 |
| api/endpoints.ts | API 请求方法与 endpoint |
| api/types.ts | API DTO 类型 |
| types.ts | UI / 页面领域类型 |
| pages/ | 页面级组合和路由状态 |
| components/ | 可复用 UI 与业务组件 |
| components/wizard/ | 向导模型与步骤展示 |
| store/scope.ts | 当前 target/platform scope 的轻量状态镜像 |
| store/effectiveContext.tsx | project/application 有效上下文 |
| lib/ | 页面无关的领域展示和格式化逻辑 |
| constants.ts | 前端展示常量与选项 |
| styles/tokens.css | 当前唯一 CSS token / 全局样式来源 |

前端状态所有权不是一个全局 store：

- URL：可分享的 project/application 与页面筛选上下文。
- React Query：服务端数据缓存和请求生命周期。
- Zustand：target scope 的轻量镜像，供非组件代码读取。
- React Context：project/application 的有效上下文。
- localStorage：偏好或上下文恢复信息，不是业务数据权威来源。
- 组件局部 state：弹窗、草稿、临时交互状态。

当前前端没有发现循环依赖；types.ts 与 api/types.ts 没有同名导出冲突，不应为了“统一”而机械合并。

## 5. 关键数据流

### 5.1 常规测试运行

Page / Component
  → api/endpoints
  → routers/runs
  → services / domain
  → PostgreSQL
  → scheduler/dispatcher
  → runner/spawn
  → testdock_runner
  → integrations / device / vendor
  → domain/events + artifacts
  → WebSocket hub
  → React Query / UI

Runner 进程退出后由 services.runner_exit 按 run_id 识别持有者，再委派给 run_lifecycle 或 debug_session；runner.spawn 不直接导入具体业务会话服务。

### 5.2 Debug session

Debug UI
  → routers/debug
  → services/debug_session
  → domain/leases + PostgreSQL
  → runner.spawn
  → runner.process（共享进程注册表与进程查找）
  → viewer / device
  → HTTP / WebSocket proxy

runner.spawn 的退出事件交给 services.runner_exit；该应用层协调服务根据数据库记录区分 test_run 与 debug_session，再调用对应生命周期服务。debug_session 只依赖 runner.process，不依赖 spawn 编排。

### 5.3 Tasks 列表过滤

Tasks UI
  → web/src/api/endpoints.fetchTasks
  → GET /api/v1/tasks
  → routers/tasks.list_tasks
  → SQL 按 project_id / application_id / platform / test_type / run_state / q 过滤
  → PostgreSQL

应用和目标端过滤由服务端执行；前端 query key 包含项目、应用和目标端上下文，不再下载整个项目后在浏览器二次筛选。

### 5.4 制品

制品文件存放在本地文件系统，数据库记录其元数据、路径和有效期。当前 expires_at 用于读取时的可用性判定；本轮没有发现自动物理清理任务。是否在过期后删除文件属于保留策略决策，不应直接实现破坏性删除。

## 6. 状态所有权地图

| 状态类别 | 权威来源 | 说明 |
|---|---|---|
| 项目、应用、任务、套件、运行、事件、租约、制品、门禁、审计 | PostgreSQL | 持久化业务状态 |
| 数据库结构 | Alembic migrations | migration append-only；不重写历史 |
| 任务 / 运行 / 租约状态转换 | 对应 domain/* | 不应在 UI 或多个 service 中复制状态规则 |
| runner 进程注册表 | runner.process._PROCESSES | 非持久化；API 重启后需通过进程扫描 / reconcile 恢复 |
| Debug viewer 端口、控制 token、crop verification、gesture clients | services.debug_session | 进程内状态；关闭和 reconcile 时清理 |
| WebSocket 连接 | ws.hub 与 router socket handlers | 连接态，不是业务事实 |
| 页面服务端缓存 | React Query | 可丢弃缓存，不是业务权威来源 |
| 当前页面上下文 | URL + effectiveContext | localStorage 仅作恢复信息 |

## 7. 已确认的单一事实来源问题

| 概念 | 当前来源 | 现状 |
|---|---|---|
| 错误码 | server/app/errors.py | 已有注册表与契约测试，保留 |
| 项目 / 应用身份规则 | domain/identity.py | 已有唯一来源检查，保留 |
| 内部控制端点 | domain/control.py | 已有唯一来源检查，保留 |
| API prefix | config/platform.json → config.API_PREFIX / web API_BASE | main、debug、runs、浏览器 HTTP / WebSocket、dev_up health URL 共用；vendor viewer API 路径保持独立 |
| Loopback host allowlist / default host | config/platform.json | Python、Vite、PowerShell 均读取同一列表与默认 host，各入口独立 fail-closed 校验 |
| 文件扫描排除规则 | domain/scan_rules.py | artifacts / discover / run_import 共用目录和后缀集合；隐藏文件与 symlink 策略仍由调用方负责 |
| Test type catalog | domain/test_types.py | task 与 suite 共享同一枚举来源，不互相导入常量 |
| API DTO | schemas.py + OpenAPI snapshot + TS 类型 | 后端契约有快照；TS 类型目前人工维护，生成方案待评估 |
| UI 设计 token | styles/tokens.css | 单一 CSS 文件，无第二套 token 系统 |
| 包版本 | config.py、server/pyproject.toml、web/package.json | 当前数值相同；运行版本与包元数据语义未证明完全相同，暂不合并 |

其他已核查的情况：

- QuickRun 与 TaskWizard 的部分 React Query keys 相同，是共享同一份 options 数据的有意缓存复用，不是重复业务状态。
- PerfPage 的多个 runs 查询使用不同过滤条件，不能仅因 endpoint 相同就合并。
- DebugDrawer.tsx 约 2,354 行，但包含强时间耦合的 WebSocket / session 状态；未补足行为测试前不按行数拆分。
- routers/runs.py 中 SQL 大多对应不同事务和状态边界；不进行全量 repository 化。
- Debug router 与 debug service 存在相似 viewer 转发代码，但“viewer 不存在”的错误语义不同；需要先抽出共同传输层并保留边界错误，不做简单复制粘贴合并。

## 8. 依赖图审计结果（守卫修复后已重新生成）

修复 AST 导入解析器后，重新扫描当前后端代码得到以下结果：

- 原 app/runtime.py 的 run finalization / report projection 已迁入 services/run_lifecycle.py，6 个调用点完成迁移，旧模块删除。迁移仅调整相对导入路径，业务实现保持不变。
- domain.test_types.py 成为 TEST_TYPES 唯一来源，task 与 suite 循环已消除。
- runner.process 统一持有进程句柄与注册表；services.debug_session 不再访问 spawn 私有表。
- services.runner_exit 负责按 run_id 区分 test_run / debug_session 并协调终态收敛；runner.spawn 不再直接导入 debug_session。
- 当前依赖图无循环、无未批准 upward edge；domain.gates → integrations.mobile_perf 的既有批准例外保持不变。

## 9. 安全与生产约束

- 本项目是本地优先系统；config/platform.json 的 loopback allowlist 是安全边界，任何放开都必须先补齐认证。
- X-TestDock-Client 是客户端来源 / 写操作保护机制，不应误当成用户身份认证。
- 内部 runner 控制协议使用独立 token。
- vendor/ 是不可变第三方快照，CI 会校验其同步状态。
- data/、.runtime/、已有 artifacts、代码副本和其他工作区均是受保护数据。
- 旧代码副本目录当前约 8,697 个，其中约 8,693 个以 p3test- 开头。它们未被本轮修改；不能仅凭名称批量删除。
- 测试必须把新生成的代码副本写入隔离临时目录；该规则已在治理分支第一批落地。

## 10. 并行 Agent 模块边界

适合独立分派的模块所有权：

- Task / Suite：domain/task*、domain/suite.py、services/tasks.py、services/suites.py、对应 routers 与 tests。
- Run lifecycle：services/run_lifecycle.py、services/runner_exit.py、routers/runs.py、routers/internal.py、runner/spawn.py、对应 tests。
- Debug lifecycle：services/debug_session.py、runner/process.py、routers/debug.py、viewer / WebSocket tests。
- Frontend API：web/src/api/*、OpenAPI contract tests。
- Frontend design system：web/src/styles/tokens.css、基础 UI components。
- Platform config：config.py、vite.config.ts、共享配置契约。

高冲突文件：schemas.py、config.py、domain/leases.py、routers/runs.py、routers/debug.py、Alembic migrations。每批只能指定一个 Agent 作为这些文件的写入者；其他 Agent 只提交独立审查意见。

## 11. 当前明确不做的事

- 不为减少行数拆分 DebugDrawer、routers/runs 或 leases。
- 不建立通用 Repository / Manager / Utils 层来转发现有 SQL 或函数。
- 不在未确认保留策略前物理删除过期 artifacts。
- 不批量删除已有 data/code-copies 目录。
- 不为了表面统一合并语义不同的状态、缓存和页面上下文。
