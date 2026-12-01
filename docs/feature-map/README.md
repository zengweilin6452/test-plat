---
title: TestDock Project Feature Map
updated: 2026-12-01
product_revision: f930370
---

# TestDock 项目功能地图

## 产品与范围

- 产品：TestDock，Windows 同机移动端 UI 自动化与性能测试平台。
-  actors：测试执行者、测试资产维护者、设备/调试使用者、平台运维者、外部集成系统。
- 版本：`master @ e09a9a9`（2026-11-29 建图；无版本 tag）。
- 范围内表面：Web、公开 HTTP API、CLI/运维命令；Android 真机是执行资源，不是独立移动 App。
- 范围内能力：正式初始化与引导、项目/应用、构建与套件输入、任务与运行、UI/性能/联动、报告证据、资源与调试、模板、旧数据处理、部署维护。
- 范围外：账号/角色权限、多工作空间、多租户、iOS/Web 真执行、跨机器调度、APK 上传与自动安装、永久删除、vendor 源码编辑、实时性能曲线推送。依据：`.scratch/product-formalization/spec.md` §2、§12，`docs/plan/prototype-alignment-spec.md` §1。
- 权威依据顺序：已批准规格/验收条件 → 产品文档与领域术语 → 实际入口 → 测试与源码。规格与现状冲突时保留冲突，不用源码反向定义正确性。

## Available Harness capabilities

| Agent | Capability | Stage | Tool / Skill | Version | Probe evidence | Restrictions | Checked at |
|---|---|---|---|---|---|---|---|
| Codex | Web/浏览器、API、Trace | PROBED | Python Playwright，`python -m scripts.ai_testing` | Playwright 1.64.1，Chromium 156.0.8078.4 | [FM-002 浏览器实测，含请求与快照](../acceptance/ai-testing-20261201/report.md) | Windows 11 x64，本机独立数据库，项目创建和重复编码 | 2026-12-01 |
| ChatGPT coordinating Agent | CLI/PowerShell | PROBED | VSMCP terminal + PowerShell/Python | Python 3.12 observed | Read-only repository inspection; feature-map validator/auditor invoked; see p0-oracle-mapping-20261130.md | No product runtime or destructive operation | 2026-11-30 |
| ChatGPT coordinating Agent | API/HTTP | UNKNOWN | PowerShell HTTP client | N/A | 127.0.0.1:8000 not listening; read-only requests could not connect | No service started | 2026-11-30 |
| ChatGPT coordinating Agent | Web/browser | UNKNOWN | No active browser harness in this session | N/A | 127.0.0.1:5173 not listening; Playwright package absent from web/node_modules | No UI journey executed | 2026-11-30 |
| ChatGPT coordinating Agent | Android/device | UNKNOWN | ADB CLI | Installed on PATH | adb devices -l returned no devices; local daemon started | No device action performed | 2026-11-30 |
| ChatGPT coordinating Agent | Database | UNKNOWN | PostgreSQL local port | N/A | 127.0.0.1:55432 not listening | No database connection or write | 2026-11-30 |

## 2026-12-01 浏览器验收

FM-002 的两个场景通过。创建后刷新仍显示同一项目；重复编码提交返回 409、显示冲突提示且原记录保持不变。该卡还包括改名、应用、归档和恢复，这些动作未在此次执行。其他 18 张卡沿用此前记录。[实际报告与证据](../acceptance/ai-testing-20261201/report.md) · [运行说明](../ai-testing-agent.md)

## 2026-11-30 建图与 P0 Oracle 对齐口径

本轮先完成 CREATE 迁移后的 P0 Oracle reconciliation，不代表 VERIFY 完成。FM-001～FM-012 已将 Action Matrix 的通用占位替换为具体前置条件、权限、副作用、可观察结果和产品规格引用；详细映射见 [P0 Oracle 对齐记录](p0-oracle-mapping-20261130.md)。

所有 P0 卡片仍为 NOT_RUN。需求/产品规格被映射为 Oracle，只表示预期行为有文档依据，不代表当前实现通过。FM-003～FM-012 所引用的 prototype-alignment-spec.md 头部注明 D1-D14 已获用户批准，但整体仍为定稿候选；没有运行证据前不得标记 VERIFIED。

本次只做了只读环境探测：8000、5173、55432 均未监听；ADB 命令可调用但没有连接设备；web/node_modules 未安装 Playwright。没有启动服务、连接数据库、执行运行或操作设备。调用 adb devices -l 时本机 ADB daemon 自动启动，这是本轮唯一的本机运行态变化。

## 环境与生命周期

默认正式环境为回环服务；首次使用不需要 seed，不创建演示项目、伪设备或假结果。

| 项目 | 稳定入口 / 说明 |
|---|---|
| 便携 PostgreSQL 初始化 | `powershell -ExecutionPolicy Bypass -File scripts/pg_portable_setup.ps1 init` |
| 启动 PostgreSQL | `powershell -ExecutionPolicy Bypass -File scripts/pg_portable_setup.ps1 start` |
| 数据库状态 | `powershell -ExecutionPolicy Bypass -File scripts/pg_portable_setup.ps1 status` |
| 依赖安装 | `& $env:TESTDOCK_PYTHON -m pip install -e "server[dev]"`；前端 `npm ci --prefix web` |
| 迁移 | `cd server; & $env:TESTDOCK_PYTHON -m alembic upgrade head` |
| 一键启动 | `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/dev_up.ps1`；若后端已响应平台 health，会复用而不是重启，须核对 `/health` 提交号、PID 与监听端口 |
| 一键停止 | `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/dev_down.ps1`；按 PID 文件停止并清理本项目孤儿 Vite，执行前后均须核对 PID/命令行/端口，不能把脚本输出当作安全停止证明 |
| 就绪检查 | `GET http://127.0.0.1:8000/api/v1/health`；必须核对平台响应结构，不能只看 HTTP 200 |
| Web 入口 | `http://127.0.0.1:5173/#/overview`；默认 hash 路由 |
| 清理边界 | 只停止本轮实例并清理本轮创建的资源；`dev_down.ps1` 依赖 PID 文件且未校验进程创建时间/命令行，PID 复用时存在误杀风险，操作前先核对进程身份；停止后仍须核对 5173/8000 端口实际监听者 |

PowerShell 7 是项目历史实测的启停入口；PowerShell 5.1 曾因 UTF-8 无 BOM 脚本解析失败。默认端口为 API 8000、Web 5173、PG 55432，均受 `TESTDOCK_*` 配置覆盖。启动、代理、健康检查必须使用同一组端口；不要把他人的进程返回 200 当作本平台就绪。`dev_up.ps1` 发现前端依赖不完整时会自动执行 `npm ci`，会修改本地依赖目录；需要严格只读或固定依赖时先预装并核对。

## 当前会话能力与限制

以本次会话实际证据为准，不沿用其他 Agent 或历史会话的能力声明：

| 能力 | 当前证据 | 阶段 | 限制 |
|---|---|---|---|
| CLI/PowerShell | 已执行只读 PowerShell/Python 命令及 Feature Map validator/auditor | PROBED | 可访问仓库；尚未执行产品服务命令 |
| API/HTTP | HTTP 客户端可调用，但本机 API 端口未监听 | UNKNOWN | 不能据此宣称 API 已连接 |
| Web/浏览器 | 当前没有可用项目浏览器会话；Web 端口未监听，项目未安装 Playwright | UNKNOWN | 未执行真实 UI 路径 |
| Android | ADB CLI 可调用，设备列表为空 | UNKNOWN | 没有真机可供验证 |
| 数据库 | 本机 PostgreSQL 端口未监听 | UNKNOWN | 未连接数据库 |
| 日志/事件 | 尚无当前 run ID 或运行实例 | UNKNOWN | 不读取无关日志 |
| 证据存储 | Feature Map 文档目录可写 | DISCOVERED | 不提交大二进制或秘密 |

## 本次 P0 回归冒烟结果

- 2026-11-30：13 项定向后端/API 回归测试通过，0 失败。
- 覆盖：构建身份、固定套件副本、任务修订、运行取消/重连、joint 组件收敛、门禁三态。
- 测试使用仓库 conftest 自动创建的进程私有临时 PostgreSQL；结束后已清理临时数据库和代码副本目录。
- 本次未启动正式服务、未连接真机、未执行浏览器端到端流程；P0 卡片仍为 NOT_RUN，不得据此宣称产品验收通过。
- 详细用例与限制见 [P0 Oracle 对齐记录](p0-oracle-mapping-20261130.md)。

## 本次真实环境验收进度

本地 API/Web/独立 PostgreSQL 已恢复；FM-001/002 核心 API + 浏览器渲染冒烟、FM-004 套件固定副本与用例发现、FM-005 任务配置验证、FM-012 无设备同步路径已完成。当前 ADB 无连接设备，FM-003 构建身份仍 pending，未提交真实运行；FM-006/007 的真实 UI 执行和 FM-008～FM-011 仍未验收。所有 P0 Feature Card 整体 verdict 继续保持 NOT_RUN。

详细环境、数据库隔离、接口结果、固定代码副本、阻断项和下一步设备接入要求见 [P0 本地真实运行验收进度](p0-runtime-acceptance-20261130.md)。

## 建议验证顺序

1. **环境基线**：先验证 FM-019 的隔离安装、迁移、health 与清理，确认版本身份。
2. **空库主链**：FM-001 → FM-002 → FM-012（同步并确认 ready+idle）→ FM-003/FM-004 → FM-005 → FM-006 → FM-007/FM-008 → FM-010/FM-011。
3. **资源与联动**：FM-012 通过后执行 FM-009，核对单租约、双组件、时间窗和安全释放。
4. **调试链**：FM-013 → FM-014 → FM-015；每步记录会话/快照/模板版本，结束验证设备可立即复用。
5. **跨页面收口**：FM-016/FM-017/FM-018，最后复核上下文、文档、旧数据与部署恢复；按 AC-VIS-01 在实际 Windows 100%/125% 缩放、高对比度与键盘焦点下完成跨页面验收，未执行不得标通过。

每步只在独立环境使用测试数据；真机步骤先确认设备 serial 与授权。任一步失败只更新对应卡片，不删除功能或修改预期来制造通过。

## 功能索引

| ID | 用户能力 | 优先级 | 生命周期 | 表面 | 本次判定 | 详情 |
|---|---|---|---|---|---|---|
| FM-001 | 完成首次使用配置与工作空间设置 | P0 | active | web | NOT_RUN | [卡片](features/FM-001-onboarding-workspace.md) |
| FM-002 | 管理项目与应用并保持上下文和归档边界 | P0 | active | web, api | INCONCLUSIVE（项目创建和重复编码已通过，整卡部分覆盖） | [卡片](features/FM-002-project-application-lifecycle.md) |
| FM-003 | 登记构建并核对设备安装身份 | P0 | active | web, api, device | NOT_RUN | [卡片](features/FM-003-build-identity.md) |
| FM-004 | 登记可信套件来源并固定代码与场景版本 | P0 | active | web, api | NOT_RUN | [卡片](features/FM-004-suite-source-versioning.md) |
| FM-005 | 创建、修订并验证测试任务 | P0 | active | web, api | NOT_RUN | [卡片](features/FM-005-task-revisions.md) |
| FM-006 | 发起、跟踪、取消与重跑运行 | P0 | active | web, api | NOT_RUN | [卡片](features/FM-006-run-lifecycle.md) |
| FM-007 | 执行 Android UI 自动化并保留断言结果 | P0 | active | web, api, device | NOT_RUN | [卡片](features/FM-007-ui-automation.md) |
| FM-008 | 执行独立性能采集 | P0 | active | web, api, device | NOT_RUN | [卡片](features/FM-008-performance-collection.md) |
| FM-009 | 执行 UI 与性能联动运行 | P0 | active | web, api, device | NOT_RUN | [卡片](features/FM-009-joint-runs.md) |
| FM-010 | 分析性能、管理基线与三态门禁 | P0 | active | web, api | NOT_RUN | [卡片](features/FM-010-performance-gates.md) |
| FM-011 | 检索报告、查看证据并导出重跑 | P0 | active | web, api | NOT_RUN | [卡片](features/FM-011-reports-evidence.md) |
| FM-012 | 同步设备、检查就绪与安全分配资源 | P0 | active | web, api, device | NOT_RUN | [卡片](features/FM-012-resources-readiness.md) |
| FM-013 | 使用冻结画面与原生控件定位调试 | P1 | active | web, api, device | NOT_RUN | [卡片](features/FM-013-debug-snapshots-locators.md) |
| FM-014 | 创建、版本化并复用图像模板 | P1 | active | web, api, device | NOT_RUN | [卡片](features/FM-014-image-templates.md) |
| FM-015 | 直接操控设备与查看实时预览 | P1 | active | web, api, device | NOT_RUN | [卡片](features/FM-015-direct-control-preview.md) |
| FM-016 | 在工作台按范围查看状态并进入业务 | P1 | active | web | NOT_RUN | [卡片](features/FM-016-overview-scope.md) |
| FM-017 | 查阅接入、能力、数据字典与帮助 | P1 | active | web, api | NOT_RUN | [卡片](features/FM-017-integration-schema-help.md) |
| FM-018 | 预览并逐项处理旧演示数据 | P1 | active | web, api | NOT_RUN | [卡片](features/FM-018-legacy-demo-review.md) |
| FM-019 | 安装、升级、备份与恢复平台 | P1 | active | cli | NOT_RUN | [卡片](features/FM-019-deployment-recovery.md) |

## 证据与保留策略

- 运行证据根目录：`artifacts/feature-map/<run-id>/`；建议 run ID 为 `FM-<编号>-<UTC时间>-<提交短号>`。
- 每份证据记录功能 ID、完整提交号、环境、actor、前置数据、操作、预期来源、实际结果和未覆盖项。
- 推荐保留：请求/响应脱敏摘录、截图或可访问性快照、运行状态/事件、报告与证据摘要、只读 SQL 结果、命令与退出码。
- 证据默认不纳入 git；仓库 `.scratch/release-readiness/evidence/` 是历史证据，不用新报告覆盖。
- 禁止写入密码、token、cookie、session ID、凭据 URL、完整数据库连接串或个人数据。
- 清理仅限本轮创建且已释放的资源；不能删除用户会话、业务数据、worktree 或历史产物。

## 地图维护

- 最近对齐：`e09a9a9`，2026-11-29。
- 功能 ID 永久稳定；退役不重用。新增能力优先判断属于现有卡片的子能力还是独立用户目标。
- 变更 API、路由、任务修订、门禁、租约、调试、模板或初始化流程时，同步复核受影响卡片。
- 每次 VERIFY 只更新对应卡片的验证提交、日期与判定；未执行的卡片保持 NOT_RUN。
- 当前已知 REQUIREMENT_GAP：模板库已批准范围为项目/应用，但当前 `/api/v1/template-library` 明确为单工作空间全局库（`server/app/routers/debug.py:803`）；需负责人确认，不能静默当已满足。
- 当前已知 DOC_DRIFT 风险：报告页 `keyword/module` 仅存组件 state，未写入 URL（`web/src/pages/ReportsPage.tsx:92-107`），与 AC-FILTER-01 的刷新/导航恢复要求存在偏差；需 VERIFY 确认实际影响。
- 当前已知 HARNESS_GAP：本次未建立当前提交的浏览器/真机/隔离库证据链；历史脚本不等于当前可运行。
- 当前已知 ENVIRONMENT_BLOCKER：真机可用性、可信套件来源、隔离测试库和 Windows 显示设置均未在本次探测；执行前必须现场核验。
- 当前已知 DOC_DRIFT 风险：部分工作台档案仍描述旧分支/迁移/CI 状态，功能地图以仓库当前文件与 `STATUS.md` 更正口径为准。
- 结构校验：`python <feature-map-verification技能目录>/scripts/validate_feature_map.py docs/feature-map`。校验通过只证明结构有效。


## v1.1.0 迁移记录

- 迁移日期：2026-11-30；迁移范围：19 个既有 Feature 卡片与 README。
- 未修改产品代码，未执行产品运行时验证。
- 旧版 NOT_VERIFIED 统一为 NOT_RUN：原地图明确声明本次仅 CREATE、未执行产品行为。
- 来源引用已补充类型与支撑说明；实现源码、测试及历史规划材料均不冒充独立 Oracle。
- Action Matrix 从既有 Sub-features 提取；权限、前置条件、精确副作用及验收结果缺少依据时明确待确认。
- 未确认的独立验收依据标记 REQUIREMENT_GAP；Harness 仅记录本次可证明的发现阶段。
