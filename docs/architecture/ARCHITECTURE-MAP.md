# TestDock 架构地图

**快照日期：** 2026-11-28
**基线主分支：** master @ 0ff3269
**治理分支：** refactor/architecture-entropy-20261128
**治理工作区：** D:/workspace/claudecode-test/testplat-auto-entropy

> 本文记录当前真实代码的结构和已验证事实。依赖扫描器尚有漏检，文中标注“待复核”的边在扫描器修复前不能视为完整依赖图。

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
| server/app Python 文件 | 68 |
| server/app Python 行数 | 22,899 |
| web/src TypeScript / TSX 文件 | 71 |
| web/src TypeScript / TSX 行数 | 14,763 |
| 前端 CSS 文件 | 1（styles/tokens.css） |
| 后端 pytest 收集数 | 760 |
| 前端测试文件 | 18 |
| 后端架构守卫现有测试 | 8 |

前端静态导入扫描得到 423 条本地导入边，未发现循环依赖或路径别名导入。前端已有分层测试；本轮尚未在隔离工作区重新安装 npm 依赖并运行完整前端验证。

后端独立扫描发现现有架构守卫的导入解析不完整：它未正确解析包级子模块导入，也忽略 ast.Import。因此，现有 8 项测试通过不代表后端依赖图已经完整。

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
| integrations/ | 外部工具、源代码发现、文件系统适配 | 不向上依赖 routers |
| runner/ | runner 进程启动、日志 tail、进程生命周期 | 不应反向依赖 debug session 业务服务 |
| scheduler/ | dispatch、周期性 reconcile | 负责调度，不复制领域状态规则 |
| ws/ | WebSocket hub 与事件广播 | 连接状态是进程内状态，不是持久化业务状态 |
| deployment.py / contract.py | 部署和 OpenAPI 投影 | 与业务流程隔离 |

主要领域模块：

- domain/identity.py：项目 / 应用身份与命名规则。
- domain/task.py、domain/suite.py：任务与测试套件规则。
- domain/runs.py、domain/events.py：运行状态和事件。
- domain/leases.py：资源租约与 fencing 约束。
- domain/artifacts.py：制品元数据、路径和可用性规则。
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

### 5.2 Debug session

Debug UI
  → routers/debug
  → services/debug_session
  → domain/leases + PostgreSQL
  → runner process
  → viewer / device
  → HTTP / WebSocket proxy

当前 runner.spawn 在进程退出时直接导入 services.debug_session.close_session，而 debug session service 又导入 runner 进程模块，形成双向依赖迹象。应通过进程退出回调或明确的应用层协调接口打破反向依赖。

### 5.3 制品

制品文件存放在本地文件系统，数据库记录其元数据、路径和有效期。当前 expires_at 用于读取时的可用性判定；本轮没有发现自动物理清理任务。是否在过期后删除文件属于保留策略决策，不应直接实现破坏性删除。

## 6. 状态所有权地图

| 状态类别 | 权威来源 | 说明 |
|---|---|---|
| 项目、应用、任务、套件、运行、事件、租约、制品、门禁、审计 | PostgreSQL | 持久化业务状态 |
| 数据库结构 | Alembic migrations | migration append-only；不重写历史 |
| 任务 / 运行 / 租约状态转换 | 对应 domain/* | 不应在 UI 或多个 service 中复制状态规则 |
| runner 进程注册表 | runner.spawn 进程内映射 | 非持久化；API 重启后需通过进程扫描 / reconcile 恢复 |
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
| API prefix | main.py、routers/debug.py、web/src/api/client.ts | 同一语义存在多处定义，待统一 |
| Loopback host allowlist | config.py、web/vite.config.ts | 跨语言重复，安全策略可能漂移 |
| 文件扫描排除规则 | domain/artifacts.py、integrations/discover.py | 目录和后缀集合重复，注释要求同一口径 |
| Test type catalog | domain/task.py | domain/suite.py 反向导入该常量，导致领域模块循环 |
| API DTO | schemas.py + OpenAPI snapshot + TS 类型 | 后端契约有快照；TS 类型目前人工维护，生成方案待评估 |
| UI 设计 token | styles/tokens.css | 单一 CSS 文件，无第二套 token 系统 |
| 包版本 | config.py、server/pyproject.toml、web/package.json | 当前数值相同；运行版本与包元数据语义未证明完全相同，暂不合并 |

其他已核查的情况：

- QuickRun 与 TaskWizard 的部分 React Query keys 相同，是共享同一份 options 数据的有意缓存复用，不是重复业务状态。
- PerfPage 的多个 runs 查询使用不同过滤条件，不能仅因 endpoint 相同就合并。
- DebugDrawer.tsx 约 2,354 行，但包含强时间耦合的 WebSocket / session 状态；未补足行为测试前不按行数拆分。
- routers/runs.py 中 SQL 大多对应不同事务和状态边界；不进行全量 repository 化。
- Debug router 与 debug service 存在相似 viewer 转发代码，但“viewer 不存在”的错误语义不同；需要先抽出共同传输层并保留边界错误，不做简单复制粘贴合并。

## 8. 依赖图审计结果（待守卫修复后重新生成）

独立静态扫描当前后端代码时发现：

- routers.internal、routers.runs 和 runner.spawn 对顶层 runtime.py 存在 6 处导入。
- runtime.py 的职责是运行终态收敛和报告投影，更接近 application service，而不是高层 composition root。
- domain.task 与 domain.suite 存在循环依赖迹象：共享 TEST_TYPES 常量和 suite manifest 验证相互引用。
- runner.spawn 与 services.debug_session 存在双向依赖迹象。
- domain.gates 到 integrations.mobile_perf.load_judge 的两处向上依赖已有明确批准理由，应保留为唯一显式例外，不扩大例外列表。

当前 AST 守卫只扫描 ast.ImportFrom，且没有正确解析包级导入及 __init__.py 的真实模块名，以上部分边未被现有测试发现。完整图必须在守卫修复后重新生成。

## 9. 安全与生产约束

- 本项目是本地优先系统；Loopback allowlist 是安全边界。
- X-TestDock-Client 是客户端来源 / 写操作保护机制，不应误当成用户身份认证。
- 内部 runner 控制协议使用独立 token。
- vendor/ 是不可变第三方快照，CI 会校验其同步状态。
- data/、.runtime/、已有 artifacts、代码副本和其他工作区均是受保护数据。
- 旧代码副本目录当前约 8,697 个，其中约 8,693 个以 p3test- 开头。它们未被本轮修改；不能仅凭名称批量删除。
- 测试必须把新生成的代码副本写入隔离临时目录；该规则已在治理分支第一批落地。

## 10. 并行 Agent 模块边界

适合独立分派的模块所有权：

- Task / Suite：domain/task*、domain/suite.py、services/tasks.py、services/suites.py、对应 routers 与 tests。
- Run lifecycle：services/run_lifecycle.py（迁移后）、routers/runs.py、routers/internal.py、runner/spawn.py、对应 tests。
- Debug lifecycle：services/debug_session.py、routers/debug.py、viewer / WebSocket tests。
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
