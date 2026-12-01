---
id: FM-007
name: 执行 Android UI 自动化并保留断言结果
status: active
priority: P0
surface: web, api, device
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - product-doc|README.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - source-inference|.scratch/first-release-closure/acceptance.md|Historical planning/discovery evidence; not an approved independent oracle.
  - implementation|web/src/pages/UiPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - test|server/tests/test_issue24_execution_wiring.py|Existing regression test evidence; not a substitute for an independent product requirement.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "P0 Oracle 已映射到独立产品规格；本次未执行产品运行时验证。"
last_verdict: NOT_RUN
entry_refs:
  - ui-route|/ui|web/src/routes.tsx
  - ui-route|/execution|web/src/routes.tsx
  - http-api|POST /api/v1/runs|docs/contracts/openapi.json
  - http-api|GET /api/v1/runs/{run_id}/report|docs/contracts/openapi.json
  - http-api|GET /api/v1/runs/{run_id}/artifacts|docs/contracts/openapi.json
---
# FM-007 — 执行 Android UI 自动化并保留断言结果

## Sub-features

- 选择固定 UI 套件版本、构建与空闲 Android 设备。
- 在独占设备上执行真实 pytest 用例并记录逐例断言。
- 区分 completed/passed、completed/failed 与执行错误。
- 保留失败截图、UI 树、日志等现场证据。
- 运行后释放资源并生成可追溯报告。

## How to get to it (user POV)

- Actor / role：Android 测试执行者。
- Primary entry point：`#/ui` 套件区快捷运行，或执行中心选择 UI 任务。
- Alternative entry points：工作台快捷运行；公开运行 API。
- Navigation / command / API operation：选套件版本/设备 → 运行 → 运行详情/报告。
- Required permissions：可信套件来源、已确认构建、ready+idle 设备、有效任务修订。
- Preconditions：Android 真机与 runner 工具可用；不自动安装应用或修改设备设置。
- Source references：`README.md` 领域规则；原型对齐规格 §6.6、AC-CORE-01、AC-REP-02。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 选择固定 UI 套件、构建和设备 | UI manifest 非空且代码副本固定；构建身份已确认；任务修订 validated；Android 设备 ready+idle | 使用可信套件和授权设备；选择过程只读 | 选择任务输入，不自动安装应用或修改设备设置 | 选择项归属一致；UI 检查只要求 UI 所需服务，不因缺纯性能工具而阻断 | docs/plan/prototype-alignment-spec.md §6.5、§6.6、AC-INPUT-03、AC-CORE-02 |
| 在独占设备上执行真实 UI 用例 | 已满足 UI 输入与设备检查；runner 可用；设备已取得独占 | 本机运行授权；服务端控制设备租约 | 执行真实 pytest；记录逐例断言、运行状态和证据 | 真实用例执行并产生逐例结果；不以模拟结果或历史运行冒充本次通过 | docs/plan/prototype-alignment-spec.md §5 INV-03、INV-09、§6.6、AC-CORE-01 |
| 区分断言失败与执行错误 | 运行已执行并产生真实终态 | 只读查看结果 | 无额外写入；保留原始 outcome | completed/passed 与 completed/failed 按断言结果区分；errored/cancelled 的 outcome 为空并说明原因 | docs/plan/prototype-alignment-spec.md §5 INV-03、AC-REP-02 |
| 查看和下载 UI 失败证据 | 运行报告和 artifact 元数据可读取；产物状态明确 | 只读查看；下载仅限 available 产物 | 下载不改变运行原始判定 | 截图、UI 树、日志和异常关联到 run；expired/missing 不提供假可用下载入口 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03 |
| 终态后释放资源并查看报告 | 运行进入真实终态；执行器停止事实可确认 | 只释放本次运行拥有的资源；报告只读 | 确认停止后释放租约并形成可追溯报告 | 设备仅在安全停止后回到可分配状态；报告可追溯 run、修订、构建、套件和证据 | docs/plan/prototype-alignment-spec.md §6.2、§6.3、AC-CORE-01、AC-CONTRACT-06 |

## Driving it with available harness

- Harness capability：Web + API + Android 设备 + 日志/证据。
- Actual tool / command：UI 页面与 `POST /api/v1/runs`；runner 通过平台子进程执行，禁止在 `app/` 直接 import vendor。
- Setup：隔离应用与套件，准备一个通过套件和一个故意失败套件；记录设备 serial。
- Steps：
  1. 选择固定 V1 套件、构建和设备，提交运行。
  2. 核对执行使用 V1 副本与已确认构建身份。
  3. 运行通过套件，核对逐例结果与 completed/passed。
  4. 运行失败套件，核对 completed/failed、失败断言与证据。
  5. 模拟 runner 故障，核对 errored/outcome=NULL，不冒充断言失败。
  6. 终态后核对租约释放，并立即发起下一运行。
- Expected observable outcome：真实用例执行；断言失败与基础设施错误分离；证据可下载且关联运行。
- Independent oracle：原型对齐规格 §5 INV-03/09、§6.6、AC-CORE-01、AC-REP-02。
- Side effects to inspect：runner 进程、设备状态、用例结果、截图/树/日志、租约与报告。
- Evidence to capture：设备 serial、构建/套件版本、run ID、逐例结果、证据摘要与内容哈希。
- Cleanup / reset：停止本轮进程、释放租约；只清理本轮创建的隔离数据。

## Gotchas

- 非 Android 端只能配置草稿/规划态，不能伪装真执行。
- UI 执行不需要纯性能工具；不得因缺性能能力阻断 UI。
- 套件代码固定不等于所有依赖环境固定，报告须说明边界。
- `TESTDOCK_FAKE_RUNNER=1` 仅允许测试/显式演示，正式环境不得产生看似真实的通过结果。
- 历史真机通过记录不能替代当前提交、当前套件与当前设备的复验。
