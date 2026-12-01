---
id: FM-011
name: 检索报告、查看证据并导出重跑
status: active
priority: P0
surface: web, api
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - implementation|web/src/pages/ReportsPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|web/src/components/ReportViewer.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - test|server/tests/test_issue10_report_search.py|Existing regression test evidence; not a substitute for an independent product requirement.
  - test|server/tests/test_issue11_report_evidence.py|Existing regression test evidence; not a substitute for an independent product requirement.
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
  - http-api|GET /api/v1/runs|docs/contracts/openapi.json
  - http-api|GET /api/v1/runs/{run_id}/report|docs/contracts/openapi.json
  - http-api|GET /api/v1/runs/{run_id}/report/export|docs/contracts/openapi.json
  - http-api|GET /api/v1/runs/{run_id}/artifacts/{artifact_id}/download|docs/contracts/openapi.json
---
# FM-011 — 检索报告、查看证据并导出重跑

## Sub-features

- 在完整 completed 集合中搜索运行编号、任务名、应用名并游标翻页。
- 查看运行身份、修订、构建、套件、资源档案、组件与原始判定。
- 查看/下载截图、UI 树、异常、日志等证据，识别 available/missing/expired。
- 在隔离环境查看在线报告，导出同语义 JSON。
- 从报告跳转性能分析或以原输入重跑。

## How to get to it (user POV)

- Actor / role：测试执行者、结果复核者。
- Primary entry point：`#/execution?tab=reports`。
- Alternative entry points：旧 `#/reports` 重定向；报告深链接；报告 API。
- Navigation / command / API operation：筛选/搜索 → 报告抽屉 → 证据/导出/重跑/分析。
- Required permissions：报告可读；归档对象的历史仍可访问。
- Preconditions：完成报告列表只含 completed；errored/cancelled 的部分证据从运行详情访问。
- Source references：原型对齐规格 §6.3、§9.3–§9.4、AC-REP-01～04、AC-FILTER-01。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 检索完整 completed 报告集合 | 存在混合状态运行；目标 completed 报告可能位于首屏截断范围之外 | 只读查询 | 无业务写入 | 报告列表只纳入 completed；搜索/筛选/分页作用于完整集合，不因固定 200 条截断遗漏目标 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-01、AC-CONTRACT-03 |
| 查看运行身份与历史输入快照 | run ID 有效；报告或详情可读取 | 只读查询 | 无业务写入 | 报告显示运行、修订、构建、应用、运行时资源档案、组件、原始判定、阈值和证据引用；缺失字段如实标缺失 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-04 |
| 查看和下载报告证据 | 证据元数据存在；产物状态为 available、missing 或 expired 之一 | 只读查看；仅 available 允许下载 | 下载不改写原始运行或证据元数据 | available 提供可执行下载；missing/expired 保留元数据和原因，不展示假下载入口 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03 |
| 导出报告 JSON | 报告快照可读取；导出端点可用 | 只读导出 | 生成下载响应，不修改运行数据 | 导出内容与在线报告保持相同原始语义；文件名稳定，不包含凭据或宿主敏感路径 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03 |
| 从报告跳转性能分析 | 运行含可用性能组件或明确缺失状态 | 只读导航与分析查询 | 无业务写入 | 分析默认展示 original；只有显式选择 evaluation_id 才查看 reanalysis；缺 original 不用最新试算兜底 | docs/plan/prototype-alignment-spec.md §6.4、AC-CONTRACT-04 |
| 从报告发起重跑 | 原运行固定输入可读取；对象未归档；设备可用 | 创建新运行需要本机运行授权 | 创建新 run 并保留来源运行关联 | 重跑引用原输入，产生新 run；原报告、原始判定和证据不变 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03 |

## Driving it with available harness

- Harness capability：Web + API + 文件证据 + 只读数据库。
- Actual tool / command：报告页；`GET /api/v1/runs`、`GET /api/v1/runs/{id}/report`、report/export、artifacts/cases。
- Setup：超过 200 条混合状态运行，目标 completed 位于截断范围外；准备 available/missing/expired 证据。
- Steps：
  1. 搜索目标编号/任务名/应用名，核对只返回匹配。
  2. 翻页并改变筛选，核对无重复遗漏、游标不串条件。
  3. 打开报告，核对固定输入、组件结论与原始判定。
  4. 下载证据与导出 JSON，核对可用性状态和内容语义。
  5. 查看在线报告，确认图表/证据实际渲染且脚本被隔离。
  6. 重跑并核对新 run 与 parent_run_id，原记录不变。
- Expected observable outcome：完成报告完整可检索；缺失证据不提供假下载；报告可追溯且导出不混入试算。
- Independent oracle：原型对齐规格 AC-REP-01～04、AC-CONTRACT-03/04。
- Side effects to inspect：查询过滤/游标、报告快照、证据状态、导出文件、重跑关联。
- Evidence to capture：请求参数、报告字段、证据内容/哈希、导出对比、浏览器渲染截图。
- Cleanup / reset：下载文件放本轮证据目录；重跑产生的运行单独记录并安全收口。

## Gotchas

- 当前搜索/筛选的 URL 持久化需现场复核；源码调研发现 q/module 可能只在组件 state 中，存在刷新丢失风险。
- 在线报告必须浏览器实际查看；响应头正确不能证明脚本策略或图表渲染正确。
- available 才可执行下载；expired/missing 保留元数据与原因。
- 报告默认反映 original，不能默认用最新 reanalysis 替代。
- 错误/取消运行的部分证据不能混入“完成报告”冒充完整验收。
