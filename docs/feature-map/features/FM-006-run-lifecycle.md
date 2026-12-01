---
id: FM-006
name: 发起、跟踪、取消与重跑运行
status: active
priority: P0
surface: web, api
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - implementation|web/src/components/RunDrawer.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|web/src/components/QuickRun.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - test|server/tests/test_issue08_run_lifecycle.py|Existing regression test evidence; not a substitute for an independent product requirement.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "P0 Oracle 已映射到独立产品规格；本次未执行产品运行时验证。"
last_verdict: NOT_RUN
entry_refs:
  - ui-route|/overview|web/src/routes.tsx
  - ui-route|/execution|web/src/routes.tsx
  - http-api|POST /api/v1/runs|docs/contracts/openapi.json
  - http-api|GET /api/v1/runs/{run_id}|docs/contracts/openapi.json
  - http-api|GET /api/v1/runs/{run_id}/events|docs/contracts/openapi.json
  - http-api|POST /api/v1/runs/{run_id}/cancel|docs/contracts/openapi.json
  - websocket|/ws/runs/{run_id}|server/app/routers/ws.py
---
# FM-006 — 发起、跟踪、取消与重跑运行

## Sub-features

- 从工作台快捷运行或执行中心提交确定任务修订。
- 自动分配或指定设备，进入真实队列并显示服务端状态。
- 查看组件、进度、事件和终态；断线/刷新后恢复真实状态。
- 请求取消并等待安全收敛；与完成竞争时以服务端终态为准。
- 从历史运行重跑，生成新运行并保留来源关联。

## How to get to it (user POV)

- Actor / role：测试执行者。
- Primary entry point：`#/overview` 快捷运行、`#/execution?tab=configs` 或运行详情深链。
- Alternative entry points：报告抽屉「重跑」；`POST /api/v1/runs`、`POST /api/v1/runs/{id}/cancel`。
- Navigation / command / API operation：选应用/修订/设备 → 运行 → `?run=<UUID>` → 跟踪/取消。
- Required permissions：对象未归档，修订 validated，固定输入归属一致。
- Preconditions：调度器与 runner 可用；设备可分配；写操作需隔离环境授权。
- Source references：原型对齐规格 §6.2、AC-LIVE-01、AC-CONTRACT-01/03/06。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 提交指定任务修订的运行 | 任务修订 validated；显式提供 application_id、platform、task_id、revision_id、request_key；对象未归档 | 本机运行写入；服务端校验身份、归属和幂等键 | 创建 run 身份并进入调度流程 | 运行绑定明确修订和固定输入；同键同输入重试不重复创建，不同输入冲突 | docs/plan/prototype-alignment-spec.md §6.2、AC-CORE-01、AC-CONTRACT-01、AC-CONTRACT-02 |
| 自动分配或指定设备 | 运行输入有效；自动分配时存在 ready+idle 资源，指定设备属于目标应用范围 | 使用设备需要本机运行授权；服务端执行独占分配 | 创建或等待资源租约；记录服务端队列状态 | 忙设备按服务端规则排队或拒绝；不得通过第二个调试会话绕过独占 | docs/plan/prototype-alignment-spec.md §6.2、AC-RES-01、AC-CONTRACT-06 |
| 查看运行进度、事件并恢复连接 | 已创建 run；运行详情和事件接口可读 | 只读查看与订阅 | 无业务写入；客户端仅更新显示状态 | 以服务端 snapshot/state/event 为准；断线重连不丢终态、不重复事件，不伪造匀速进度 | docs/plan/prototype-alignment-spec.md §6.2、AC-LIVE-01、AC-CONTRACT-03 |
| 请求取消并等待安全收敛 | 运行处于可取消的活动状态；运行身份明确 | 本机运行操作；服务端确认请求并由执行器停止 | 追加取消请求和实际停止/终态事实 | 接口受理不等于已取消；只有收到服务端终态才显示取消；完成竞争服从原子终态事实 | docs/plan/prototype-alignment-spec.md §6.2、§6.7、AC-LIVE-01、AC-JOINT-03、AC-CONTRACT-03 |
| 从历史运行发起重跑 | 原运行报告及固定输入可读取；目标对象未归档且资源可用 | 创建新运行需要本机运行授权 | 创建新 run 并关联 parent/source run | 重跑引用原输入并产生新运行；原报告、原始判定和证据不变 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03、AC-CONTRACT-01 |

## Driving it with available harness

- Harness capability：Web + API + 运行事件/日志 + 只读数据库。
- Actual tool / command：执行中心；`GET /api/v1/runs/{id}`、事件接口、运行 WebSocket；日志位于 `data/runner-logs/<run_id>.log`。
- Setup：隔离 validated 任务、可分配设备、可控长任务；记录请求幂等键。
- Steps：
  1. 提交运行，核对唯一 run ID、display ID、初始状态和固定修订。
  2. 重复点击/模拟超重重试，核对同键同输入只产生一个运行。
  3. 跟踪 queued→dispatching→running→finalizing→completed/errored/cancelled。
  4. 断网、刷新、重连，核对终态与事件不丢、不重复执行。
  5. 对长任务取消，核对先受理再收敛、outcome 为 NULL、设备释放。
  6. 对终态运行重跑，核对新 ID 与 parent_run_id。
- Expected observable outcome：状态/组件/进度一致；取消不伪装测试失败；非 completed 的 outcome 必须为空。
- Independent oracle：原型对齐规格 §5 INV-03、§6.2/§6.7、AC-LIVE-01。
- Side effects to inspect：运行、事件、租约、runner 进程、产物、取消请求、重跑关联。
- Evidence to capture：run ID、事件序列、状态投影、日志末行/退出码、租约释放证据。
- Cleanup / reset：等待安全终态并释放设备；不得强杀后直接宣称资源已空闲。

## Gotchas

- HTTP 200 可能只是幂等重放，不是新执行成功。
- 页面即使使用轮询补拉，也必须核对真实状态，不只看抽屉打开。
- 测试命令退出码 0 可能包含“测试失败但结果已提交”，必须读取运行 outcome。
- 取消与完成并发时不能以按钮点击时间伪造 cancelled。
- fencing 失效或无法确认旧进程停止时，设备必须保持不可分配。
