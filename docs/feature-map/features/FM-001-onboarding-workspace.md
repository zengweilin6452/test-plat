---
id: FM-001
name: 完成首次使用配置与工作空间设置
status: active
priority: P0
surface: web
discovery_basis: requirement
source_refs:
  - requirement|.scratch/product-formalization/spec.md|User-confirmed formalization decisions and explicit acceptance criteria for onboarding and project/application lifecycle.
  - product-doc|README.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|web/src/pages/OnboardingPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|web/src/pages/SettingsPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "P0 Oracle 已映射到独立产品规格；本次未执行产品运行时验证。"
last_verdict: NOT_RUN
entry_refs:
  - ui-route|/onboarding|web/src/routes.tsx
  - ui-route|/settings|web/src/routes.tsx
  - http-api|GET /api/v1/onboarding/status|docs/contracts/openapi.json
  - http-api|GET /api/v1/workspace|docs/contracts/openapi.json
  - http-api|PATCH /api/v1/workspace|docs/contracts/openapi.json
---
# FM-001 — 完成首次使用配置与工作空间设置

## Sub-features

- 根据真实数据计算首次使用待办，而不是显示固定步骤或演示完成状态。
- 建立工作空间名称，创建项目和 Android 应用，进入后续设备与测试配置。
- 跳过引导后可从设置再次返回；完成状态随真实数据变化。
- 修改工作空间名称，侧栏与面包屑使用同一来源。
- 加载失败、保存失败、空数据分别显示，不用伪造默认值掩盖错误。

## How to get to it (user POV)

- Actor / role：本机测试执行者或平台管理员；本期无登录或角色权限。
- Primary entry point：打开 Web 根路径，由 `#/onboarding` 或 `#/settings` 进入。
- Alternative entry points：侧栏「设置 → 工作空间 / 首次使用」。
- Navigation / command / API operation：`GET /api/v1/onboarding/status`；`GET/PATCH /api/v1/workspace`；跳过引导仅记录浏览器本地状态。
- Required permissions：本机回环服务可访问；写操作需要当前环境授权。
- Preconditions：迁移到 head，后端/数据库可用；不需要 seed 或演示数据。
- Source references：`.scratch/product-formalization/spec.md` §4、§7、AC-01/02/12/15；`README.md`「首次使用」。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 读取首次使用状态并计算待办 | 正式模式已完成迁移；onboarding/status 可读取；不运行 seed | 只读；无需额外角色权限 | 仅读取工作空间、项目、应用等真实状态，不写业务数据 | 空库显示真实待办；完成项由真实记录计算；读取失败显示错误与重试，不伪造默认完成态 | .scratch/product-formalization/spec.md §7 AC-01、AC-12、AC-15 |
| 保存工作空间名称 | 工作空间设置可读；输入 trim 后长度为 1–60 字符 | 本机设置写入；本期无登录或角色权限模型 | 仅更新唯一工作空间名称设置 | 保存后持久化；切页和刷新后侧栏、面包屑一致；空值或超长值拒绝，失败不显示成功 | .scratch/product-formalization/spec.md §4 AC-02 |
| 创建项目 | 迁移完成；项目编码为 1–60 位小写字母、数字或短横线，首位为字母或数字，且全工作空间唯一 | 本机业务写入；服务端执行唯一性校验 | 创建稳定项目 ID、固定编码和显示名称 | 新项目可查询和选择；重复编码返回冲突，不产生重复对象 | .scratch/product-formalization/spec.md §5.1 AC-03、AC-15 |
| 创建 Android 应用 | 所属项目有效且未归档；Android 包名合法；同项目和目标端下标识唯一 | 本机业务写入；服务端校验归属和唯一性 | 创建稳定应用 ID，并固定项目、目标端和应用标识 | 应用出现在所属项目下；本期新建可执行应用仅限 Android，不将 iOS/Web 规划态伪装成可执行 | .scratch/product-formalization/spec.md §5.1 AC-03、AC-15 |
| 跳过并重新进入首次使用引导 | 首次使用状态可读；跳过标记仅保存在浏览器本地 | 跳过仅修改本地引导状态；重新进入为只读导航 | 只写本地 skip 标记，不创建业务记录 | 跳过不伪造完成；设置页可重新进入；完成度仍由真实数据计算 | .scratch/product-formalization/spec.md §7 AC-01、AC-15 |
| 处理设置读取失败、保存失败与空数据 | 仅在隔离环境模拟 API 失败；不向正式库注入故障 | 读取只读；保存仅在隔离环境且获准时执行 | 失败写入不提交；空数据保持真实空态 | 加载、空态、读取失败和保存失败明确区分；失败可重试且不显示假成功 | .scratch/product-formalization/spec.md §4 AC-02、§9 AC-12 |

## Driving it with available harness

- Harness capability：Web/浏览器 + API；证据存 `artifacts/feature-map/<run-id>/`。
- Actual tool / command：已安装浏览器技能打开 `http://127.0.0.1:5173/#/onboarding`；用脱敏 API 请求辅助核对状态。
- Setup：独立空测试库、独立产物目录、正式模式（非 `TESTDOCK_DEMO_MODE`）；记录提交号。
- Steps：
  1. 打开根路径，核对待办来自空库真实状态。
  2. 保存合法工作空间名称，切页并刷新。
  3. 创建一个项目和一个 Android 应用，核对引导进度。
  4. 分别制造读取失败、保存失败、空名称/超长名称，核对错误反馈。
  5. 跳过引导后从设置重新进入，核对状态可恢复。
- Expected observable outcome：名称 trim 后持久化；长度 1–60；侧栏/面包屑一致；无演示业务记录；失败不显示成功。
- Independent oracle：`.scratch/product-formalization/spec.md` §4、§7、AC-01/02/12/15。
- Side effects to inspect：工作空间设置、项目、应用和引导状态；只读 SQL 可辅助确认。
- Evidence to capture：前后截图、设置读取响应、保存错误态、数据库计数、提交号。
- Cleanup / reset：仅删除本轮创建的隔离测试数据；不碰正式库。

## Gotchas

- 「本机模式」不是认证或访问隔离保证；不要用无登录推断多人安全。
- 引导完成不等于设备就绪、构建已确认或测试通过。
- 工作空间、项目名、应用名是显示信息，不能代替稳定 ID。
- 正式启动检测到 `TESTDOCK_FAKE_RUNNER=1` 应拒绝；假执行只允许测试或显式演示环境。
- 演示模式必须使用独立数据库与产物目录；不可在正式库执行 seed。
