---
id: FM-013
name: 使用冻结画面与原生控件定位调试
status: active
priority: P1
surface: web, api, device
discovery_basis: requirement
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|web/src/components/DebugDrawer.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|web/src/components/debug/debugModel.ts|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|server/tests/test_p5_debug_api.py|Implementation evidence only; not an independent statement of intended behavior.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "No product verification was executed during this documentation migration."
last_verdict: NOT_RUN
entry_refs:
  - ui-route|`#/devices → #/debug`，或 `#/ui` 的调试工作区。|web/src/components/DebugDrawer.tsx
---
# FM-013 — 使用冻结画面与原生控件定位调试

## Sub-features

- 从设备池或 UI 调试页建立受控调试会话。
- 查看实时画面，采集带唯一 snapshot_id 的冻结图像与节点树。
- 选择原生节点，查看属性、坐标与 resource-id 优先定位表达式。
- 验证定位并查看唯一/零/多匹配及对应快照。
- 关闭会话后释放资源，失效/过期快照不可继续操作。

## How to get to it (user POV)

- Actor / role：设备调试使用者。
- Primary entry point：`#/devices → #/debug`，或 `#/ui` 的调试工作区。
- Alternative entry points：`#/debug` 独立深链接。
- Navigation / command / API operation：选空闲设备 → 开始调试 → 冻结并检查 → 选节点 → 验证/复制表达式。
- Required permissions：设备 ready+idle；活动会话；定位验证可能重新采屏。
- Preconditions：runner/viewer 可用；冻结画面与树必须来自同一快照。
- Source references：原型对齐规格 §6.9、AC-DBG-01～04；API 设计调试章节。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 从设备池或 UI 调试页建立受控调试会话。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 从设备池或 UI 调试页建立受控调试会话。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 查看实时画面，采集带唯一 snapshot_id 的冻结图像与节点树。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 查看实时画面，采集带唯一 snapshot_id 的冻结图像与节点树。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 选择原生节点，查看属性、坐标与 resource-id 优先定位表达式。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 选择原生节点，查看属性、坐标与 resource-id 优先定位表达式。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 验证定位并查看唯一/零/多匹配及对应快照。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 验证定位并查看唯一/零/多匹配及对应快照。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 关闭会话后释放资源，失效/过期快照不可继续操作。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 关闭会话后释放资源，失效/过期快照不可继续操作。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |

## Driving it with available harness

- Harness capability：Web + API + Android 设备 + 截图/UI 树。
- Actual tool / command：调试页面；调试会话、快照与 locator 验证 API（以 OpenAPI 为准）。
- Setup：授权真机，准备画面 A→B 变化场景；记录会话、设备与快照 ID。
- Steps：
  1. 建立会话，核对 opening→active 与租约持有者。
  2. 采集画面 A 与节点树后让真机变为 B。
  3. 核对冻结图像、节点坐标仍对应 A。
  4. 选择含 resource-id/text 的节点，核对 resource-id 优先。
  5. 验证定位，核对结果与所示快照/来源一致。
  6. 关闭会话，核对状态 closed、租约释放并可立即再运行。
- Expected observable outcome：冻结同源；快照失效明确拒绝；空树不伪造节点；定位结果真实。
- Independent oracle：原型对齐规格 §5 INV-06/07、§6.9、AC-DBG-01～04。
- Side effects to inspect：调试会话、租约、快照缓存、节点树、定位验证记录。
- Evidence to capture：会话/快照 ID、设备 serial、A/B 画面、节点属性、匹配结果与关闭状态。
- Cleanup / reset：关闭本轮会话并核对资源释放；不删除用户既有快照或会话。

## Gotchas

- 实时定位验证会采集新快照，不能把新结果叠到旧冻结画面。
- 首次采集 UI 树需明确请求；空树可能是未采集/不支持，不等于没有控件。
- 快照缓存会淘汰；裁剪或验证必须使用刚采集且有效的 snapshot_id。
- 浏览器刷新只停本地心跳，可能复用其他标签页的活动会话。
- 忙设备只能读取已发布且获准查看的数据，不能新建会话或注入输入。
