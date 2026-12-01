---
id: FM-015
name: 直接操控设备与查看实时预览
status: active
priority: P1
surface: web, api, device
discovery_basis: product-doc
source_refs:
  - source-inference|.scratch/debug-direct-control/issues/01-direct-control.md|Historical planning/discovery evidence; not an approved independent oracle.
  - source-inference|.scratch/debug-direct-control/issues/02-h264-preview.md|Historical planning/discovery evidence; not an approved independent oracle.
  - implementation|web/src/lib/h264Preview.ts|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|web/src/components/DebugDrawer.tsx|Implementation evidence only; not an independent statement of intended behavior.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "No product verification was executed during this documentation migration."
last_verdict: NOT_RUN
entry_refs:
  - ui-route|`#/debug` 或 `#/ui` 调试工作区工具栏。|web/src/components/DebugDrawer.tsx
---
# FM-015 — 直接操控设备与查看实时预览

## Sub-features

- 默认关闭的直接操控，经用户确认后领取短期控制权。
- 在实时画面点击、拖动、长按，并使用 Back/Home。
- 控制权领取、心跳与释放；他人占用或 TTL 过期时如实失败。
- 优先 H.264 投屏，显示 FPS；不支持/失败/超时回退 JPEG 并说明原因。
- 冻结、图像模板模式或会话非 active 时禁止直接操控。

## How to get to it (user POV)

- Actor / role：已获授权的设备调试使用者。
- Primary entry point：`#/debug` 或 `#/ui` 调试工作区工具栏。
- Alternative entry points：设备页进入调试；平台手势/视频 WebSocket 代理。
- Navigation / command / API operation：启用直接操控 → 确认 → 手势/按键 → 关闭或冻结自动释放。
- Required permissions：活动调试会话、ready+idle 设备、有效控制权；token 留在服务端。
- Preconditions：浏览器支持所需指针/解码能力；H.264 还需 WebCodecs 与 vendor 编码器。
- Source references：两个 debug-direct-control 工单的 What to build 与验收条款。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 默认关闭的直接操控，经用户确认后领取短期控制权。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 默认关闭的直接操控，经用户确认后领取短期控制权。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 在实时画面点击、拖动、长按，并使用 Back/Home。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 在实时画面点击、拖动、长按，并使用 Back/Home。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 控制权领取、心跳与释放；他人占用或 TTL 过期时如实失败。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 控制权领取、心跳与释放；他人占用或 TTL 过期时如实失败。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 优先 H.264 投屏，显示 FPS；不支持/失败/超时回退 JPEG 并说明原因。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 优先 H.264 投屏，显示 FPS；不支持/失败/超时回退 JPEG 并说明原因。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 冻结、图像模板模式或会话非 active 时禁止直接操控。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 冻结、图像模板模式或会话非 active 时禁止直接操控。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |

## Driving it with available harness

- Harness capability：Web + Android 设备 + WebSocket/画面截图。
- Actual tool / command：调试页面；平台 `POST /api/v1/debug-sessions/{session_id}/control` 与 `/api/v1/ws/debug/{session_id}/gesture`，由 UI 驱动；禁止浏览器直连 vendor viewer。
- Setup：授权真机、活动会话、另一会话/设备用于单操作者负例；记录控制状态。
- Steps：
  1. 确认默认关闭，冻结/图像模式下操作不可用。
  2. 启用控制权，点击、拖动、长按及 Back/Home，核对真实画面响应。
  3. 用另一会话/设备尝试控制，核对 409 control-busy；同会话第二条手势连接应被拒绝（4429）。
  4. 停止心跳至 TTL 过期，核对 control_expired 且不泄露 token。
  5. 验证 H.264 与 FPS；禁用 WebCodecs 或制造超时，核对回退 JPEG 与原因。
  6. 关闭会话，核对控制权与设备租约均释放。
- Expected observable outcome：单操作者控制、坐标归一化、错误可读、回退明确、冻结/关闭释放。
- Independent oracle：`.scratch/debug-direct-control/issues/01-direct-control.md` 与 `02-h264-preview.md` 验收条款。
- Side effects to inspect：控制权、token 服务端状态、设备输入事件、视频通道、租约。
- Evidence to capture：设备 serial、操作前后画面、控制错误码、FPS/回退原因、释放状态。
- Cleanup / reset：关闭本轮会话并确认无输入/租约残留；不操作用户其他会话。

## Gotchas

- 旧原型规格曾把触控延期；本能力依据后续独立工单、实现与历史验收记录，范围确认仍应在变更时复核，不能继续机械套用旧“只读”边界。
- 浏览器后台标签页心跳可能被节流，超过 5 秒 TTL 会失效并要求重新启用。
- 同一调试会话的多个浏览器客户端可能复用服务端控制 token，并不等同于多人分别鉴权；单操作者边界以会话/设备占用为准。
- H.264 码流可能只有 486×1080；精确拾取仍用全分辨率快照。
- 每会话只允许一条视频通道，另一标签页占用需明确错误。
- 直接操控会改变设备真实界面，必须使用授权测试设备并避免敏感操作。
