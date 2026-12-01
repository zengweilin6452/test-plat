---
id: FM-019
name: 安装、升级、备份与恢复平台
status: active
priority: P1
surface: cli
discovery_basis: requirement
source_refs:
  - product-doc|README.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|scripts/dev_up.ps1|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|scripts/dev_down.ps1|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|scripts/pg_portable_setup.ps1|Implementation evidence only; not an independent statement of intended behavior.
  - source-inference|.scratch/release-readiness/evidence/08-windows-deployment.md|Historical planning/discovery evidence; not an approved independent oracle.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "No product verification was executed during this documentation migration."
last_verdict: NOT_RUN
entry_refs:
  - cli|PG init/start/status → 安装依赖 → alembic upgrade head → dev_up/dev_down → health。|scripts/dev_up.ps1
  - cli|PG init/start/status → 安装依赖 → alembic upgrade head → dev_up/dev_down → health。|scripts/dev_down.ps1
  - cli|PG init/start/status → 安装依赖 → alembic upgrade head → dev_up/dev_down → health。|scripts/pg_portable_setup.ps1
---
# FM-019 — 安装、升级、备份与恢复平台

## Sub-features

- 在 Windows 安装便携 PostgreSQL、Python/Node 依赖并执行追加迁移。
- 使用统一端口与目录配置启动、健康检查和停止实例。
- 从空库正式初始化，不运行 seed 或创建伪业务数据。
- 备份数据库、产物与配置，升级后验证历史可用。
- 在隔离副本演练恢复，处理端口冲突与含空格安装路径。

## How to get to it (user POV)

- Actor / role：平台运维者。
- Primary entry point：README「正式初始化」「升级、备份与恢复」。
- Alternative entry points：分别启动后端 `python -m app.main` 与前端 `npx vite`。
- Navigation / command / API operation：PG init/start/status → 安装依赖 → alembic upgrade head → dev_up/dev_down → health。
- Required permissions：本机文件与回环端口；无需管理员；恢复/删除需独立授权。
- Preconditions：Python 3.12、Node 20+、便携 PG 工具完整；配置不含秘密泄露。
- Source references：README 对应章节；正式化规格 §9、AC-11/13/16。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 在 Windows 安装便携 PostgreSQL、Python/Node 依赖并执行追加迁移。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 在 Windows 安装便携 PostgreSQL、Python/Node 依赖并执行追加迁移。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 使用统一端口与目录配置启动、健康检查和停止实例。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 使用统一端口与目录配置启动、健康检查和停止实例。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 从空库正式初始化，不运行 seed 或创建伪业务数据。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 从空库正式初始化，不运行 seed 或创建伪业务数据。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 备份数据库、产物与配置，升级后验证历史可用。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 备份数据库、产物与配置，升级后验证历史可用。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 在隔离副本演练恢复，处理端口冲突与含空格安装路径。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 在隔离副本演练恢复，处理端口冲突与含空格安装路径。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |

## Driving it with available harness

- Harness capability：CLI + HTTP 健康检查 + 文件/数据库只读核对。
- Actual tool / command：`scripts/pg_portable_setup.ps1`、`scripts/dev_up.ps1`、`scripts/dev_down.ps1`、`alembic`、`pg_dump`。
- Setup：独立含空格目录、独立 PG/数据目录、端口覆盖；空库与旧迁移副本。
- Steps：
  1. 初始化空库并迁移，核对无演示项目/设备/结果。
  2. 启动后核对 `/api/v1/health` 的提交号与响应结构。
  3. 制造端口冲突，核对明确失败且不误认其他服务。
  4. 停止并核对 8000/5173 实际监听者，不只信脚本输出。
  5. 备份后升级旧迁移副本，核对历史运行/报告/证据仍可读。
  6. 在隔离副本恢复并核对哈希、计数与健康状态。
- Expected observable outcome：正式与演示隔离；端口/路径一致；升级只追加；备份可恢复。
- Independent oracle：README 操作步骤；正式化规格 AC-11/13/16。
- Side effects to inspect：数据库迁移、data/.runtime/.env、进程/PID、端口监听、备份文件。
- Evidence to capture：命令、退出码、日志末行、health 响应、迁移 head、备份恢复核对。
- Cleanup / reset：只停止本轮实例并保留备份；不得删除用户运行目录或旧数据。

## Gotchas

- 历史实测 PowerShell 7 可运行，PowerShell 5.1 曾因无 BOM 中文脚本解析失败。
- `dev_down.ps1` 后 Vite node 可能仍占 5173，必须核对实际监听进程；PID 文件未校验创建时间/命令行，复用 PID 时可能误杀，停止前先核对进程身份。
- `dev_up.ps1` 可能复用已有后端，也可能在依赖不完整时自动执行 `npm ci`；启动前后都要核对 health 提交号、进程与端口。
- 不向正式库 seed；演示必须独立库与产物目录，正式环境拒绝 fake runner。
- 后端测试不要指向 55432 共享开发库；便携 PG 缺 `createdb.exe` 时需专用隔离库。
- `scripts/verify_p1.ps1` 会 seed 且引用不存在的 shell 脚本，不作为默认验收入口。
