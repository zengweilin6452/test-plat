---
id: FM-018
name: 预览并逐项处理旧演示数据
status: active
priority: P1
surface: web, api
discovery_basis: requirement
source_refs:
  - source-inference|.scratch/product-formalization/spec.md|Historical planning/discovery evidence; not an approved independent oracle.
  - product-doc|README.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|web/src/pages/LegacyReviewPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - source-inference|.scratch/product-formalization/issues/09-legacy-demo-review.md|Historical planning/discovery evidence; not an approved independent oracle.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "No product verification was executed during this documentation migration."
last_verdict: NOT_RUN
entry_refs:
  - ui-route|`#/settings → #/legacy-review`。|web/src/pages/LegacyReviewPage.tsx
---
# FM-018 — 预览并逐项处理旧演示数据

## Sub-features

- 按固定 ID、原字段与关联关系识别旧演示候选。
- 预览当前/原始名称、匹配依据、关联数量、真实运行与活动占用。
- 逐项选择保留、改名或归档，不按名称批量删除。
- 执行前二次确认并重新校验预览指纹与占用。
- 对设备等无安全归档语义的记录保留并说明。

## How to get to it (user POV)

- Actor / role：平台管理员；处理真实库前需用户确认具体清单。
- Primary entry point：`#/settings → #/legacy-review`。
- Alternative entry points：旧数据预览 API。
- Navigation / command / API operation：读取预览 → 逐项选择 → 确认 → 查看 applied/rejected。
- Required permissions：写操作需 web 客户端标识与明确授权；真实库先备份。
- Preconditions：旧 seed 或混合存量数据；无活动占用；预览未过期。
- Source references：正式化规格 §8、AC-10；README「旧演示数据」说明。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 按固定 ID、原字段与关联关系识别旧演示候选。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 按固定 ID、原字段与关联关系识别旧演示候选。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 预览当前/原始名称、匹配依据、关联数量、真实运行与活动占用。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 预览当前/原始名称、匹配依据、关联数量、真实运行与活动占用。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 逐项选择保留、改名或归档，不按名称批量删除。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 逐项选择保留、改名或归档，不按名称批量删除。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 执行前二次确认并重新校验预览指纹与占用。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 执行前二次确认并重新校验预览指纹与占用。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 对设备等无安全归档语义的记录保留并说明。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 对设备等无安全归档语义的记录保留并说明。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |

## Driving it with available harness

- Harness capability：Web + API + 只读数据库。
- Actual tool / command：旧数据预览页；预览与 apply API。
- Setup：隔离存量副本，包含原始 seed、已改名 seed、真实同名项目与占用对象。
- Steps：
  1. 打开预览，核对候选依据与需人工判断项。
  2. 对空闲候选选择保留/改名/归档，检查确认清单。
  3. 执行后核对稳定 ID、历史引用与 applied/rejected。
  4. 用过期预览或被占用对象执行，核对拒绝且不改写。
  5. 核对真实同名项目保留，设备等无归档语义对象未被删除。
- Expected observable outcome：默认只预览；仅处理勾选项；占用/过期不执行；无物理删除。
- Independent oracle：正式化规格 §8、AC-10。
- Side effects to inspect：显示名、归档时间、关联记录、真实运行与占用。
- Evidence to capture：预览 token、候选清单、确认截图、逐项结果、前后 ID/关联对比。
- Cleanup / reset：只在隔离副本操作；真实数据处理不得用本地图当授权。

## Gotchas

- 禁止按“星河”“Demo”等名称批量删除或归档。
- 已被用户修改或信息不足的对象必须标为需人工判断。
- 预览指纹失效或占用出现时必须重新校验。
- 归档保留历史且不可自动当作新执行入口；本期不做永久删除。
- 正式初始化与升级不得重新灌入演示数据。
