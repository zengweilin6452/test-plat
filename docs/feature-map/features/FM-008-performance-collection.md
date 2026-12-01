---
id: FM-008
name: 执行独立性能采集
status: active
priority: P0
surface: web, api, device
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - product-doc|docs/plan-input/mobile-perf-capability.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|web/src/pages/PerfPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - test|server/tests/test_issue06_perf_dispatch.py|Existing regression test evidence; not a substitute for an independent product requirement.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "P0 Oracle 已映射到独立产品规格；本次未执行产品运行时验证。"
last_verdict: NOT_RUN
entry_refs:
  - ui-route|/perf|web/src/routes.tsx
  - ui-route|/execution|web/src/routes.tsx
  - http-api|POST /api/v1/runs|docs/contracts/openapi.json
  - http-api|GET /api/v1/analyses|docs/contracts/openapi.json
---
# FM-008 — 执行独立性能采集

## Sub-features

- 发布固定性能场景版本，包含目标应用、时长与采集项。
- 在独占 Android 设备上采集真实性能样本。
- 展示支持/缺失指标、样本数、单位与真实缺失原因。
- 区分采集成功、样本不足、工具不可用和执行错误。
- 将真实数据交给分析与门禁，不由前端编造结论。

## How to get to it (user POV)

- Actor / role：性能测试执行者。
- Primary entry point：`#/perf` 场景与运行入口。
- Alternative entry points：执行中心 performance 任务；公开运行 API。
- Navigation / command / API operation：选择固定场景版本/设备 → 运行 → 分析/报告。
- Required permissions：应用未归档、构建身份已确认、采集工具与设备可用。
- Preconditions：duration_s 为 10–3600 秒整数；目标应用状态满足采集要求。
- Source references：原型对齐规格 §6.6、§6.7、AC-INPUT-03、AC-PERF-01。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 发布固定性能场景版本 | 应用有效；duration_s 为 10–3600 秒整数；场景只声明实际支持的采集项 | 本机测试资产写入；服务端校验 schema | 创建不可变性能场景版本 | 性能场景保持声明式输入，不伪造 UI cases；修改后生成新版本 | docs/plan/prototype-alignment-spec.md §6.6、AC-INPUT-03 |
| 在独占 Android 设备上采集性能 | performance 修订 validated；构建身份已确认；设备 ready+idle；采集工具和所需服务可用 | 本机运行授权；只读检查后由运行持有设备独占 | 执行采集并保存真实样本、摘要和产物 | 采集窗口、样本和指标来自真实设备；缺必需工具或身份不可读时阻断 | docs/plan/prototype-alignment-spec.md §6.6、AC-PERF-01、AC-RES-03、AC-READ-01 |
| 展示指标、样本数、单位和缺失原因 | 已存在性能采集结果或明确的缺失状态 | 只读查看 | 无业务写入 | 真实样本显示实际统计值和单位；不支持或未采到的指标以 value=null 和 missing_reason 表示，不补零 | docs/plan/prototype-alignment-spec.md §5 INV-04、§6.4、AC-PERF-01 |
| 区分样本不足、工具不可用与执行错误 | 运行或采集组件已产生状态和原因 | 只读查看 | 无业务写入；不重写原始结果 | 样本不足/不可判定保留 not_tested 及原因；执行失败为 errored 且 outcome=null；未知原因不映射成样本不足 | docs/plan/prototype-alignment-spec.md §5 INV-03、INV-05、AC-PERF-01 |
| 将真实采集数据用于分析与门禁 | 运行完成且实际采集数据可读取 | 分析读取只读；策略保存和试算另行授权 | 分析结果引用真实采集数据；不修改原始样本 | summary、样本数、单位和序列来自真实数据；无时序时明确无时序，不用中位数拼曲线 | docs/plan/prototype-alignment-spec.md §6.4、AC-PERF-01 |

## Driving it with available harness

- Harness capability：Web + API + Android 设备 + 日志/证据。
- Actual tool / command：性能页面；平台 runner 的 performance 路径，不直接调用 vendor 私有对象替代用户流程。
- Setup：隔离性能场景、授权真机、独立产物目录；准备支持与缺失指标场景。
- Steps：
  1. 发布场景版本并核对类型化 manifest 与时长。
  2. 提交运行，核对设备独占、身份与采集工具检查。
  3. 等待真实采集结束，核对样本数、单位、时间窗口与产物。
  4. 对不支持/未采到的指标核对 `value=null` 与 `missing_reason`，不得显示 0。
  5. 核对 completed 后组件结论与整体结论，再进入 FM-010 门禁验证。
- Expected observable outcome：真实样本与原始数据可追溯；缺失不补零；失败/样本不足不伪装通过。
- Independent oracle：原型对齐规格 §5 INV-03/04/05、§6.6、AC-PERF-01。
- Side effects to inspect：设备前台状态、采集进程、原始样本、指标摘要、产物与租约。
- Evidence to capture：场景版本、设备 serial、run ID、采集窗口、样本数、缺失原因。
- Cleanup / reset：停止本轮采集并释放设备；不修改用户设备设置。

## Gotchas

- 独立性能场景是静态采集窗口，不代表执行了滑动/搜索等业务动作。
- 进程级 PSS/CPU/FPS 等可能要求目标应用保持前台；历史记录显示应用不在前台会造成指标缺失。
- 缺策略/基线仍可采集，但原始结果应如实未判定，不能误判通过。
- 样本数为 0 可以是真实观测，不等于指标值为 0。
- 长采集期间必须核验心跳持续落库；历史版本曾因心跳幂等塌缩误回收健康运行。
