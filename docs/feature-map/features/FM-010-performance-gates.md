---
id: FM-010
name: 分析性能、管理基线与三态门禁
status: active
priority: P0
surface: web, api
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - product-doc|README.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - implementation|web/src/pages/PerfPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - test|server/tests/test_gates_logic.py|Existing regression test evidence; not a substitute for an independent product requirement.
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
  - http-api|GET /api/v1/analyses|docs/contracts/openapi.json
  - http-api|GET /api/v1/gate-policies|docs/contracts/openapi.json
  - http-api|POST /api/v1/gate-policies|docs/contracts/openapi.json
  - http-api|PUT /api/v1/gate-policies/{policy_id}|docs/contracts/openapi.json
  - http-api|POST /api/v1/runs/{run_id}/gate-evaluations|docs/contracts/openapi.json
---
# FM-010 — 分析性能、管理基线与三态门禁

## Sub-features

- 查看真实指标汇总、样本数、单位、趋势与上下文。
- 选择同档案基线；跨档案或条件不足时明确不可比。
- 配置阈值策略，生成 passed/failed/not_tested 判定及原因；warn 仅作为告警级别展示，不改变判定三态。
- 在采集开始前固定默认策略与基线快照。
- 追加 reanalysis，保留 original 与历史报告不变。

## How to get to it (user POV)

- Actor / role：性能工程师。
- Primary entry point：`#/perf` 运行分析、基线与门禁区域。
- Alternative entry points：报告抽屉的分析跳转；公开分析/门禁 API。
- Navigation / command / API operation：选 completed 性能/joint 运行 → 选 evaluation/基线/策略 → 保存或试算。
- Required permissions：运行已完成且数据可核实；策略/基线属于正确应用与档案。
- Preconditions：至少一个可用性能组件；缺策略/基线允许未判定，不允许伪造通过。
- Source references：原型对齐规格 §6.4、§6.8、AC-PERF-01/02/03、AC-GATE-01/02。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 查看真实性能分析结果 | 性能运行已完成；分析数据可读取 | 只读查询 | 无业务写入 | 展示真实 summary、样本数、单位和上下文；无历史序列明确显示无时序，不合成曲线 | docs/plan/prototype-alignment-spec.md §6.4、AC-PERF-01、AC-CONTRACT-04 |
| 选择基线并处理不可比情况 | 运行档案和候选基线档案均可读取 | 只读选择；不修改运行原始判定 | 无业务写入 | 同档案基线按契约比较；跨档案或条件不足返回 not_tested/profile_mismatch，不生成可比百分比 | docs/plan/prototype-alignment-spec.md §6.4、§6.8、AC-PERF-02、AC-GATE-01 |
| 保存阈值策略并执行门禁判定 | 策略归属正确；运行数据和所选基线可核实 | 保存策略需要本机写入；分析查看只读 | 保存策略版本；门禁结果由服务端计算 | 判定保留 passed、failed、not_tested 三态及原因；warn 仅是告警级别，不替代判定 | docs/plan/prototype-alignment-spec.md §5 INV-05、§6.4、AC-PERF-02、AC-PERF-03 |
| 在采集开始前固定默认策略和基线 | 运行已排队或准备启动；默认策略/基线可解析 | 服务端在执行开始前解析并固化快照；显式版本由用户选择 | 保存本次运行实际使用的策略和基线快照 | 排队期间默认值更新按开始执行时规则确定；采集中更改不影响 original；显式指定失效时拒绝，不自动换版本 | docs/plan/prototype-alignment-spec.md §6.8、AC-GATE-01 |
| 追加历史 reanalysis | 运行 completed 且留存数据/档案可核实；用户显式选择策略和基线 | 创建 reanalysis 需要本机写入授权 | 新增 reanalysis 记录，不修改 original 或历史报告 | 缺 original 的历史运行只追加 reanalysis 并持续显示 original 缺失；非 completed/数据不可用拒绝；重复请求幂等 | docs/plan/prototype-alignment-spec.md §6.4、§6.8、AC-PERF-03、AC-GATE-02、AC-CONTRACT-04 |

## Driving it with available harness

- Harness capability：Web + API + 只读数据库。
- Actual tool / command：性能页面；`GET /api/v1/analyses`、基线与 gate-policies API、`POST /api/v1/runs/{id}/gate-evaluations`。
- Setup：同档案与跨档案基线各一；策略 T1/T2；一份 original 与可重分析历史数据。
- Steps：
  1. 打开运行分析，核对默认 original、真实指标/样本/单位。
  2. 选择跨档案基线，核对 not_tested/profile_mismatch 且不计算伪百分比。
  3. 保存 T2 并显式试算，核对新增 reanalysis。
  4. 重新读取历史报告/导出，核对 original 仍为 T1。
  5. 排队期间更新默认策略，核对新运行在开始执行前固定实际版本。
  6. 对缺 original 的 completed 历史运行显式试算，核对只追加、不补造历史。
- Expected observable outcome：三态不被压成二态；warn 只告警；缺失指标不写 0；试算不覆盖原始判定。
- Independent oracle：`README.md` 领域规则；原型对齐规格 §5 INV-04/05/08、§6.8。
- Side effects to inspect：evaluations、policy/baseline 版本、原始快照、报告与导出内容。
- Evidence to capture：original/reanalysis ID、策略版本、基线 ID、判定与原因、历史哈希对比。
- Cleanup / reset：保留隔离策略/试算记录；不改历史运行或正式基线。

## Gotchas

- 前端只展示后端门禁结果，不得自行计算通过/失败。
- `not_tested` 原因可能是样本不足、缺指标、缺策略、缺基线或档案不可比，不能统一写成样本不足。
- 默认策略/基线在实际开始采集前确定，不是排队提交时预览值。
- 试算请求必须固定幂等键并绑定内容；超时重试不得静默追加不同结果。
- 历史无真实序列时明确“无时序数据”，不得用中位数拼曲线。
