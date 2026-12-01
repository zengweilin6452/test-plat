---
id: FM-017
name: 查阅接入、能力、数据字典与帮助
status: active
priority: P1
surface: web, api
discovery_basis: requirement
source_refs:
  - product-doc|docs/plan/frontend-spec.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - product-doc|docs/plan/prototype-alignment-spec.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|web/src/pages/IntegrationPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|web/src/pages/DatabasePage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|server/tests/test_issue21_integration_probe.py|Implementation evidence only; not an independent statement of intended behavior.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "No product verification was executed during this documentation migration."
last_verdict: NOT_RUN
entry_refs:
  - ui-route|`#/help`、`#/settings → #/about`。|web/src/pages/IntegrationPage.tsx
  - ui-route|`#/help`、`#/settings → #/about`。|web/src/pages/DatabasePage.tsx
---
# FM-017 — 查阅接入、能力、数据字典与帮助

## Sub-features

- 查看平台存活、能力探测和公开接入说明。
- 区分成功、失败与未检查，不把存活 200 当全能力健康。
- 查看真实版本、构建标识与本机使用边界。
- 按组/表/字段检索数据字典，查看约束、引用关系与流程。
- 通过帮助与兼容深链接访问接入、数据设计和旧数据说明。

## How to get to it (user POV)

- Actor / role：接入开发者、平台运维者、排障人员。
- Primary entry point：`#/help`、`#/settings → #/about`。
- Alternative entry points：兼容入口 `#/integration`、`#/database`。
- Navigation / command / API operation：查看 health/capabilities/schema，搜索字典并导出。
- Required permissions：后端可达；只读，不要求设备或业务写权限。
- Preconditions：OpenAPI/schema 与当前迁移一致；能力未知时不渲染为失败。
- Source references：原型对齐规格 R-INT-01/02、R-DB-01/02、AC-INT-01/02、AC-DB-01～03。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 查看平台存活、能力探测和公开接入说明。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 查看平台存活、能力探测和公开接入说明。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 区分成功、失败与未检查，不把存活 200 当全能力健康。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 区分成功、失败与未检查，不把存活 200 当全能力健康。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 查看真实版本、构建标识与本机使用边界。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 查看真实版本、构建标识与本机使用边界。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 按组/表/字段检索数据字典，查看约束、引用关系与流程。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 按组/表/字段检索数据字典，查看约束、引用关系与流程。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 通过帮助与兼容深链接访问接入、数据设计和旧数据说明。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 通过帮助与兼容深链接访问接入、数据设计和旧数据说明。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |

## Driving it with available harness

- Harness capability：Web + API + 静态文档对照。
- Actual tool / command：帮助/接入/数据设计页；`GET /api/v1/health`、`/capabilities`、`/schema`；`docs/contracts/openapi.json`。
- Setup：正常后端，以及 DB 不可达、vendor 缺失、runner 未知三种隔离状态。
- Steps：
  1. 核对公开路由、错误码和表名与实际 OpenAPI 一致。
  2. 分别制造能力失败/未知，核对中性展示且不启动运行或占设备。
  3. 核对关于页构建标识来自真实配置，缺失时显示不可用。
  4. 用中英文搜索表/字段，核对无匹配空态与引用跳转。
  5. 导出字典，核对当前迁移 head、nullable/default/PK/FK。
- Expected observable outcome：文档可核查、能力三态准确、schema 完整且导出一致。
- Independent oracle：原型对齐规格 AC-INT-01/02、AC-DB-01～03。
- Side effects to inspect：无业务写入；探测不得占用设备；生成器只读业务库。
- Evidence to capture：页面截图、探测响应、OpenAPI/schema 对照、导出摘要。
- Cleanup / reset：无状态变更；仅清理本轮下载文件。

## Gotchas

- `X-TestDock-Client: web` 是客户端标识，不是身份认证。
- `/internal/*` 与控制 token 不属于普通公开接入 API，不得作为公开入口或在接入文档/示例中暴露。
- `database_target` 等敏感字段已由后端有意脱敏，不应尝试恢复显示。
- 数据字典是设计结构，不是实时业务数据；表数量必须读真实响应。
- 兼容深链接应可达，但不应在主导航重复呈现为第二套产品能力。
