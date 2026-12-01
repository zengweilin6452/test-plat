---
id: FM-002
name: 管理项目与应用并保持上下文和归档边界
status: active
priority: P0
surface: web, api
discovery_basis: requirement
source_refs:
  - requirement|.scratch/product-formalization/spec.md|User-confirmed formalization decisions and explicit acceptance criteria for onboarding and project/application lifecycle.
  - product-doc|docs/adr/0001-stable-project-application-identity.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|web/src/pages/AppsPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|web/src/store/effectiveContext.tsx|Implementation evidence only; not an independent statement of intended behavior.
last_run_commit: "f9303703c5d255919c9b62fd4e6e87d1aae33a5e"
last_run_at: "2026-12-01T13:34:55Z"
last_run_report: "docs/acceptance/ai-testing-20261201/report.md"
last_oracle_ref: ".scratch/product-formalization/spec.md"
last_harness_probe: "docs/acceptance/ai-testing-20261201/preflight.json"
last_blocker: ""
last_verdict_reason: "创建项目、刷新后保留与拒绝重复编码已经浏览器实测。整卡还含改名、应用、归档、恢复和跨范围行为，覆盖不完整。"
last_verdict: INCONCLUSIVE
entry_refs:
  - ui-route|/apps|web/src/routes.tsx
  - http-api|POST /api/v1/projects|docs/contracts/openapi.json
  - http-api|PATCH /api/v1/projects/{project_id}|docs/contracts/openapi.json
  - http-api|POST /api/v1/projects/{project_id}/archive|docs/contracts/openapi.json
  - http-api|POST /api/v1/projects/{project_id}/restore|docs/contracts/openapi.json
  - http-api|POST /api/v1/applications|docs/contracts/openapi.json
  - http-api|PATCH /api/v1/applications/{application_id}|docs/contracts/openapi.json
  - http-api|POST /api/v1/applications/{application_id}/archive|docs/contracts/openapi.json
  - http-api|POST /api/v1/applications/{application_id}/restore|docs/contracts/openapi.json
---
# FM-002 — 管理项目与应用并保持上下文和归档边界

## Sub-features

2026-12-01，项目创建及刷新保留、重复编码被拒且不覆盖原对象两个场景均为 VERIFIED。[浏览器报告、截图、日志与 Trace](../../acceptance/ai-testing-20261201/report.md)

- 创建项目与 Android 应用，修改显示名称。
- 保证项目编码、应用所属项目/目标端/标识创建后固定。
- 在全部项目与具体项目间切换，保持 URL、缓存和查询范围一致。
- 归档与恢复项目/应用，阻止新业务但保留只读历史。
- 识别重复身份、冲突 URL、归档占用和不支持的规划平台。

## How to get to it (user POV)

- Actor / role：测试资产维护者。
- Primary entry point：`#/apps`；顶栏项目/应用上下文。
- Alternative entry points：工作台进入应用工作区；历史详情深链接；公开项目/应用 API。
- Navigation / command / API operation：`GET/POST /api/v1/projects`、`GET/POST /api/v1/applications`，以及各对象的 archive/restore 操作。
- Required permissions：本机模式，无角色权限；服务端仍强制归属与归档校验。
- Preconditions：至少一个有效项目；归档前确认关联运行、调试会话与资源占用。
- Source references：`.scratch/product-formalization/spec.md` §5–§6、AC-03～09；ADR-0001。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 创建项目 | 项目编码符合 1–60 位格式且全工作空间唯一 | 本机业务写入；服务端校验 | 创建稳定项目 ID、固定编码和显示名称 | 重复编码冲突；不按名称合并或覆盖已有项目 | .scratch/product-formalization/spec.md §5.1 AC-03 |
| 修改项目显示名称 | 目标项目存在且未归档；新名称 trim 后为 1–60 字符 | 本机业务写入；服务端校验长度 | 只更新显示名称，不改变项目 ID 或编码 | 名称在页面和切页后保持一致；身份字段不变，历史引用仍指向同一项目 | .scratch/product-formalization/spec.md §4–§5、AC-03、AC-09 |
| 创建 Android 应用 | 所属项目有效且未归档；Android 包名合法且在项目/目标端范围内唯一 | 本机业务写入；服务端校验关联 | 创建稳定应用 ID 和不可变身份字段 | 应用归属正确；同一项目/目标端重复标识返回冲突 | .scratch/product-formalization/spec.md §5.1 AC-03 |
| 修改应用显示名称 | 目标应用存在且未归档；新名称 trim 后为 1–60 字符 | 本机业务写入；服务端校验长度 | 只更新应用显示名称，不改变应用 ID、项目、目标端和包名 | 切页和刷新后名称一致；历史运行仍按稳定应用 ID 追溯 | .scratch/product-formalization/spec.md §5.1、§5.2、AC-03、AC-09 |
| 拒绝重复身份与不可变身份修改 | 已有项目或应用；尝试重复创建或修改创建后固定的身份字段 | 本机写入口；服务端强制唯一性和身份约束 | 冲突请求不修改原对象、不迁移历史引用 | 重复身份返回可理解冲突；归档记录仍占用唯一键；项目编码、应用所属项目/目标端/标识不可改 | .scratch/product-formalization/spec.md §5.1 AC-03；docs/adr/0001-stable-project-application-identity.md |
| 切换项目范围并解析深链接 | 至少两个项目；URL、缓存和应用关联可读取 | 只读查询与本地选择状态 | 更新 URL 和选择偏好；清理不兼容的应用、设备、构建、套件及待提交表单选择 | 列表、统计、请求和表单范围一致；无效或冲突 URL 明确提示，不静默落到其他项目 | .scratch/product-formalization/spec.md §6 AC-07、AC-08 |
| 归档项目 | 项目存在；项目内无非终态运行、未关闭调试会话或资源占用 | 本机业务写入；服务端原子校验归档与并发新写入 | 设置项目归档状态；阻止项目及其应用开展新业务；保留历史 | 存在活动占用时拒绝并指出阻塞对象；归档成功后历史仍可读且不得新增运行 | .scratch/product-formalization/spec.md §5.2 AC-04、AC-05、AC-06 |
| 归档应用 | 应用存在且所属项目有效；应用无非终态运行及相关调试会话/资源占用 | 本机业务写入；服务端强制校验 | 设置应用归档状态；保留应用历史和稳定身份 | 活动占用时拒绝；归档成功后禁止该应用新业务，历史详情仍可读 | .scratch/product-formalization/spec.md §5.2 AC-04、AC-05、AC-06 |
| 恢复项目 | 项目处于归档状态；确认恢复对象身份 | 本机业务写入；服务端校验 | 仅清除项目归档状态 | 项目恢复后可开展新业务；单独归档的子应用仍保持归档 | .scratch/product-formalization/spec.md §5.2 AC-05 |
| 恢复应用 | 应用处于归档状态且父项目未归档 | 本机业务写入；服务端校验父子生命周期 | 仅清除该应用归档状态 | 父项目仍归档时拒绝恢复子应用；恢复不改变应用身份和历史 | .scratch/product-formalization/spec.md §5.2 AC-05 |
| 保持归档历史只读并拒绝新写入 | 项目或应用已归档；历史详情和关联运行存在 | 历史查询只读；所有新业务写入由服务端拒绝 | 不得新增或修改业务配置、构建/套件/基线、任务、运行或调试；不删除历史 | 历史报告和证据可读；绕过页面直接提交新业务仍被服务端拒绝；历史快照不被改写 | .scratch/product-formalization/spec.md §5.2 AC-05、AC-06、AC-09 |

## Driving it with available harness

- Harness capability：Web/浏览器 + API + 只读数据库。
- Actual tool / command：浏览器进入 `#/apps`；请求使用 OpenAPI 中对应项目/应用端点。
- Setup：两个隔离项目，含同名应用；准备一个活动运行或调试会话用于占用负例。
- Steps：
  1. 创建项目和应用，验证唯一性与不可变身份。
  2. 改名并读取历史运行，核对稳定 ID 与当前显示名分轨。
  3. 切换项目、跨页、刷新和打开深链接，核对列表/计数/表单无串范围。
  4. 归档空闲对象，尝试创建运行/调试/新资产，验证服务端拒绝。
  5. 恢复父项目，核对单独归档的子应用不会自动恢复。
- Expected observable outcome：重复身份返回可理解冲突；占用时归档被拒绝；历史仍可读；父项目归档约束子应用新业务。
- Independent oracle：`.scratch/product-formalization/spec.md` AC-03～09；ADR-0001。
- Side effects to inspect：稳定 ID、归档时间、关联运行/会话、资源占用与历史快照。
- Evidence to capture：页面截图、API 状态/错误码、同对象前后对比、只读 SQL。
- Cleanup / reset：恢复本轮对象或保留在隔离库；不得按名称批量删除。

## Gotchas

- 归档不等于永久删除，也不能只靠隐藏按钮实现。
- 归档对象仍占用唯一键；恢复不改变身份或历史引用。
- 名称不是关联主键；不同项目允许同名同标识应用。
- 切换项目必须清理不兼容的构建、套件、设备和待提交表单选择。
- 历史报告可显示当前名称，但必须标明名称来源，不能伪装成运行时原名。
