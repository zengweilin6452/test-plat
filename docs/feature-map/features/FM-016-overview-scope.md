---
id: FM-016
name: 在工作台按范围查看状态并进入业务
status: active
priority: P1
surface: web
discovery_basis: requirement
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|web/src/pages/OverviewPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|web/src/store/effectiveContext.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|server/tests/test_issue18_overview_scope.py|Implementation evidence only; not an independent statement of intended behavior.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "No product verification was executed during this documentation migration."
last_verdict: NOT_RUN
entry_refs:
  - ui-route|`#/overview`。|web/src/pages/OverviewPage.tsx
  - ui-route|`#/overview`。|web/src/store/effectiveContext.tsx
---
# FM-016 — 在工作台按范围查看状态并进入业务

## Sub-features

- 按全部项目或具体项目查看统计、最近运行、告警与资源。
- 从新建任务、模块卡、告警和最近运行进入正确业务目标。
- 区分平台范围与项目范围，空数据不伪造零通过率。
- 展示活动运行和可操作入口，与执行中心状态一致。

## How to get to it (user POV)

- Actor / role：测试执行者、结果复核者。
- Primary entry point：`#/overview`。
- Alternative entry points：根路径按引导状态跳转；活动运行/告警深链接。
- Navigation / command / API operation：切项目/范围 → 查看概览 → 点击入口。
- Required permissions：本机模式；项目范围决定可见数据，但不是权限隔离。
- Preconditions：后端可读；无运行/告警/资源时分别有空态。
- Source references：原型对齐规格 R-OV-01/02、AC-OV-01/02。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 按全部项目或具体项目查看统计、最近运行、告警与资源。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 按全部项目或具体项目查看统计、最近运行、告警与资源。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 从新建任务、模块卡、告警和最近运行进入正确业务目标。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 从新建任务、模块卡、告警和最近运行进入正确业务目标。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 区分平台范围与项目范围，空数据不伪造零通过率。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 区分平台范围与项目范围，空数据不伪造零通过率。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 展示活动运行和可操作入口，与执行中心状态一致。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 展示活动运行和可操作入口，与执行中心状态一致。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |

## Driving it with available harness

- Harness capability：Web + API 对照。
- Actual tool / command：工作台；`GET /api/v1/overview` 与项目范围参数。
- Setup：两个项目、Android/iOS/Web 隔离样本、无判定样本与告警/资源状态。
- Steps：
  1. 在全部范围核对统计与列表来源。
  2. 切具体项目，核对统计、最近运行、告警和资源同步变化。
  3. 点击新建、模块卡、告警和运行，核对目标身份正确。
  4. 制造无告警、无资源、读取失败，核对状态不混淆。
  5. 核对无判定样本时通过率显示为空/未判定，不是 0%。
- Expected observable outcome：scope 一致约束所有模块；入口定位准确；空/错/未判定分离。
- Independent oracle：原型对齐规格 AC-OV-01/02。
- Side effects to inspect：范围查询参数、前端缓存、跳转 URL 与目标对象。
- Evidence to capture：不同范围截图、API 响应、点击后 URL/对象 ID。
- Cleanup / reset：恢复本轮范围选择；不修改业务数据。

## Gotchas

- “全部项目”是跨项目汇总，不等同于当前项目过滤。
- 概览计数和通过率不得用页面本地假数据补足。
- 当前显示名与稳定 ID 分轨；跳转必须使用正确身份。
- 工作台是入口与状态摘要，不能替代运行详情和报告证据。
