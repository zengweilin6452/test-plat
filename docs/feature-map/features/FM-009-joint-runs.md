---
id: FM-009
name: 执行 UI 与性能联动运行
status: active
priority: P0
surface: web, api, device
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - source-inference|.scratch/prototype-alignment/issues/16-joint-lifecycle.md|Historical planning/discovery evidence; not an approved independent oracle.
  - test|server/tests/test_issue16_joint_lifecycle.py|Existing regression test evidence; not a substitute for an independent product requirement.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "P0 Oracle 已映射到独立产品规格；本次未执行产品运行时验证。"
last_verdict: NOT_RUN
entry_refs:
  - ui-route|/execution|web/src/routes.tsx
  - http-api|POST /api/v1/runs|docs/contracts/openapi.json
  - http-api|GET /api/v1/runs/{run_id}/report|docs/contracts/openapi.json
  - websocket|/ws/runs/{run_id}|server/app/routers/ws.py
---
# FM-009 — 执行 UI 与性能联动运行

## Sub-features

- 在同一资源独占期执行一次固定 UI 套件，并用性能窗口包围该次执行。
- 保留 UI 与性能两个组件及各自结果。
- UI 正常结束立即停止采集，不补空闲样本凑时长。
- 按组件事实聚合整体结论，区分断言失败、样本不足、采集错误与取消。
- 在准备、启动、停止、归档超时或失联时安全收敛。

## How to get to it (user POV)

- Actor / role：需要评估真实操作性能的测试执行者。
- Primary entry point：`#/execution` 或 UI/性能模块中的 joint 任务入口。
- Alternative entry points：公开任务/运行 API。
- Navigation / command / API operation：选 joint 修订（UI 清单 + 性能配置 + ui_timeout_s）→ 运行 → 组件报告。
- Required permissions：UI 与 performance 两类前置均满足；设备独占且就绪。
- Preconditions：`ui_timeout_s` 默认 600，允许 10–3600 秒；总宿主预算必须覆盖各阶段。
- Source references：原型对齐规格 §6.7、AC-JOINT-01/02/03、AC-CONTRACT-06。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 启动 UI 与性能联动运行 | joint 修订同时固定 UI 清单/代码副本和性能配置；设备 ready+idle；两类检查均通过 | 本机运行授权；服务端取得一个共享设备独占租约 | 创建一个 run、两个组件并共享同一资源租约 | 性能窗口包围同一次 UI 执行；任一组件前置失败不得静默降级为 UI | docs/plan/prototype-alignment-spec.md §6.6、§6.7、AC-JOINT-01、AC-INPUT-03、AC-CONTRACT-06 |
| 分别保留 UI 与性能组件结果 | joint run 已创建；组件状态和产物可读取 | 只读查看 | 无额外写入；组件证据分别关联 run | UI 与性能组件均保留独立状态、结论和证据；整体结果不覆盖组件结果 | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-01、AC-JOINT-03、AC-REP-02 |
| UI 正常结束后立即停止性能采集 | UI 组件正常结束；性能采集正在运行 | 执行器按 joint 生命周期自动停止采集 | 停止采集并归档真实窗口 | 采集在 UI 结束时停止；不等待样本数、不补采空闲时间；短窗口按真实原因 not_tested | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-02 |
| 按组件事实聚合整体结论 | UI 和性能组件已分别产生结果或明确未执行状态 | 只读核对；聚合由服务端执行 | 生成整体终态和 outcome | 断言失败为 completed/failed；无有效 UI 或样本不足按规则 not_tested；基础设施错误为 errored/outcome=null；安全取消为 cancelled/outcome=null | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-03 |
| 处理启动失败、运行错误、取消竞争和超时 | joint 阶段进入准备、启动、停止或归档；可能发生取消/完成竞争 | 服务端执行器按租约与 fencing 控制；只允许本次运行清理自身资源 | 停止另一活动组件；保留已完成组件和部分证据；安全性未知时不释放资源 | 状态、outcome、组件原因符合收敛表；无法确认旧进程停止或 fencing 失效时设备保持不可分配 | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-03、AC-CONTRACT-05、AC-CONTRACT-06 |

## Driving it with available harness

- Harness capability：Web + API + Android 设备 + 事件/日志。
- Actual tool / command：joint 任务运行；核对运行组件、事件、采集窗口与产物。
- Setup：短 UI 套件、长 UI 套件、故意断言失败套件，以及采集启动/运行中失败夹具。
- Steps：
  1. 提交 joint 运行，核对一个 run 两个组件、共享一个有效租约。
  2. 核对采集开始早于 UI、UI 结束后立即停采，时间边界清楚。
  3. 验证短 UI 不补样本；样本不足如实 not_tested。
  4. 验证 UI 断言失败仍保留性能数据，整体 completed/failed。
  5. 验证采集启动失败不执行 UI；运行中错误停止另一组件。
  6. 验证取消/完成竞争与超时，核对状态、outcome、部分证据和资源可分配性。
- Expected observable outcome：不静默降级为 UI；组件结果不互相冒充；整体按已批准优先级聚合。
- Independent oracle：原型对齐规格 §6.7 收敛表、AC-JOINT-01/02/03。
- Side effects to inspect：采集与 UI 时间戳、runner 子进程、双组件产物、租约/fencing。
- Evidence to capture：run ID、组件 ID、时间边界、状态转换、停止原因、证据摘要。
- Cleanup / reset：确认两组件安全停止并释放资源；无法确认时保持设备不可分配。

## Gotchas

- UI 跑完后另行采集不是 joint。
- UI 断言失败不是 runner 故障；基础设施错误不得被组件通过/失败掩盖。
- 取消或 errored 的整体 outcome 必须为 NULL，部分数据不得冒充完整门禁结论。
- 准备/归档时间不能混入 UI 执行上限；合法 3600 秒窗口不能被总 deadline 提前截断。
- 联动锁适配与只读 readiness 必须用真实或受控替身证据证明，不能只看配置存在。
