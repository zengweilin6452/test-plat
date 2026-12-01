# P0 Feature Map Oracle Reconciliation

- Date: 2026-11-30
- Scope: FM-001 through FM-012 only
- Product revision inspected: e09a9a9
- Action rows reconciled: 70
- Product code changed: No
- Runtime verification performed: No; all 12 P0 cards remain NOT_RUN

## Authority and confidence

- FM-001/FM-002 use .scratch/product-formalization/spec.md as a requirement source. Its header records user-confirmed formalization decisions and explicit AC-01 through AC-16.
- FM-003 through FM-012 use docs/plan/prototype-alignment-spec.md as a maintained product-spec source. Its header explicitly says D1-D14 were user-approved, while the document itself remains a final-candidate specification and is not a product acceptance record. The mapped AC references are documented expected-behavior oracles, not proof that runtime behavior passed.
- FM-012 also references docs/plan/device-registration.md sections 4 and 7. The document says the feature was implemented but real-device acceptance was pending; this is a contract source, not proof of current device behavior.
- Implementation files and tests remain provenance/evidence sources; they are not promoted to product oracles.

## Changes

- Replaced generic placeholders in P0 Action Matrices with action-level preconditions, permissions, side effects, observable outcomes, and specific requirement/product-spec references.
- Split materially different create, rename, archive, restore, run, cancel, and rerun actions where their semantics differ.
- Corrected discovery_basis for P0 cards and corrected test-file source types.
- Added canonical UI route, HTTP OpenAPI, and WebSocket entry references.
- Added project-adapter.json to check UI routes, HTTP operations, and WebSocket paths against actual repository contracts.
- Kept last_verdict=NOT_RUN and last_run_* empty; mapping a requirement does not verify implementation.

## Environment gate for subsequent runtime verification

- API port 8000: not listening; read-only health/onboarding/resources requests could not connect.
- Web port 5173: not listening.
- PostgreSQL port 55432: not listening.
- ADB CLI invocation succeeded, but adb devices -l returned an empty device list. The command started the local ADB daemon; no device operation was performed.
- Playwright is not installed in web/node_modules.
- No services were started, no database was modified, and no test run or device action was submitted.

## P0 action-to-oracle index

| Feature | Action | Oracle |
|---|---|---|
| FM-001 | 读取首次使用状态并计算待办 | .scratch/product-formalization/spec.md §7 AC-01、AC-12、AC-15 |
| FM-001 | 保存工作空间名称 | .scratch/product-formalization/spec.md §4 AC-02 |
| FM-001 | 创建项目 | .scratch/product-formalization/spec.md §5.1 AC-03、AC-15 |
| FM-001 | 创建 Android 应用 | .scratch/product-formalization/spec.md §5.1 AC-03、AC-15 |
| FM-001 | 跳过并重新进入首次使用引导 | .scratch/product-formalization/spec.md §7 AC-01、AC-15 |
| FM-001 | 处理设置读取失败、保存失败与空数据 | .scratch/product-formalization/spec.md §4 AC-02、§9 AC-12 |
| FM-002 | 创建项目 | .scratch/product-formalization/spec.md §5.1 AC-03 |
| FM-002 | 修改项目显示名称 | .scratch/product-formalization/spec.md §4–§5、AC-03、AC-09 |
| FM-002 | 创建 Android 应用 | .scratch/product-formalization/spec.md §5.1 AC-03 |
| FM-002 | 修改应用显示名称 | .scratch/product-formalization/spec.md §5.1、§5.2、AC-03、AC-09 |
| FM-002 | 拒绝重复身份与不可变身份修改 | .scratch/product-formalization/spec.md §5.1 AC-03；docs/adr/0001-stable-project-application-identity.md |
| FM-002 | 切换项目范围并解析深链接 | .scratch/product-formalization/spec.md §6 AC-07、AC-08 |
| FM-002 | 归档项目 | .scratch/product-formalization/spec.md §5.2 AC-04、AC-05、AC-06 |
| FM-002 | 归档应用 | .scratch/product-formalization/spec.md §5.2 AC-04、AC-05、AC-06 |
| FM-002 | 恢复项目 | .scratch/product-formalization/spec.md §5.2 AC-05 |
| FM-002 | 恢复应用 | .scratch/product-formalization/spec.md §5.2 AC-05 |
| FM-002 | 保持归档历史只读并拒绝新写入 | .scratch/product-formalization/spec.md §5.2 AC-05、AC-06、AC-09 |
| FM-003 | 登记构建与业务版本 | docs/plan/prototype-alignment-spec.md §6.0、§6.5、AC-INPUT-01 |
| FM-003 | 处理重复登记与身份冲突 | docs/plan/prototype-alignment-spec.md §6.0、AC-INPUT-01 |
| FM-003 | 只读读取设备安装身份 | docs/plan/prototype-alignment-spec.md §6.5、§6.6、AC-INPUT-01、AC-READ-01 |
| FM-003 | 明确确认首次设备身份基准 | docs/plan/prototype-alignment-spec.md §6.5、AC-BUILD-01 |
| FM-003 | 每次运行前重新核对设备身份 | docs/plan/prototype-alignment-spec.md §6.5、AC-BUILD-01、AC-CONTRACT-06 |
| FM-004 | 查看宿主预配置的可信来源 | docs/plan/prototype-alignment-spec.md §6.0、§6.5、AC-INPUT-02 |
| FM-004 | 发现 UI 用例并发布固定代码副本 | docs/plan/prototype-alignment-spec.md §6.5、AC-INPUT-02 |
| FM-004 | 发布声明式性能场景版本 | docs/plan/prototype-alignment-spec.md §6.6、AC-INPUT-03 |
| FM-004 | 发布 UI 与性能联合版本 | docs/plan/prototype-alignment-spec.md §6.6、§6.7、AC-INPUT-03、AC-JOINT-01 |
| FM-004 | 按类型验证 manifest | docs/plan/prototype-alignment-spec.md §6.0、§6.6、AC-INPUT-03 |
| FM-004 | 更新来源并保持旧版本不可变 | docs/plan/prototype-alignment-spec.md §6.5、AC-INPUT-02 |
| FM-005 | 创建任务草稿 | docs/plan/prototype-alignment-spec.md §6.1、AC-CORE-01、AC-CORE-02 |
| FM-005 | 补齐或修改草稿修订 | docs/plan/prototype-alignment-spec.md §6.1、§9.1、AC-CONTRACT-02 |
| FM-005 | 验证任务并生成 validated 修订 | docs/plan/prototype-alignment-spec.md §6.1、AC-CORE-02、AC-CONTRACT-02 |
| FM-005 | 区分配置就绪与设备就绪 | docs/plan/prototype-alignment-spec.md §5 INV-02、§6.1、§6.6、AC-RES-03 |
| FM-005 | 搜索和筛选任务配置 | docs/plan/prototype-alignment-spec.md AC-FILTER-01 |
| FM-005 | 编辑任务后保持旧运行修订不变 | docs/plan/prototype-alignment-spec.md §6.1、AC-CONTRACT-02 |
| FM-006 | 提交指定任务修订的运行 | docs/plan/prototype-alignment-spec.md §6.2、AC-CORE-01、AC-CONTRACT-01、AC-CONTRACT-02 |
| FM-006 | 自动分配或指定设备 | docs/plan/prototype-alignment-spec.md §6.2、AC-RES-01、AC-CONTRACT-06 |
| FM-006 | 查看运行进度、事件并恢复连接 | docs/plan/prototype-alignment-spec.md §6.2、AC-LIVE-01、AC-CONTRACT-03 |
| FM-006 | 请求取消并等待安全收敛 | docs/plan/prototype-alignment-spec.md §6.2、§6.7、AC-LIVE-01、AC-JOINT-03、AC-CONTRACT-03 |
| FM-006 | 从历史运行发起重跑 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03、AC-CONTRACT-01 |
| FM-007 | 选择固定 UI 套件、构建和设备 | docs/plan/prototype-alignment-spec.md §6.5、§6.6、AC-INPUT-03、AC-CORE-02 |
| FM-007 | 在独占设备上执行真实 UI 用例 | docs/plan/prototype-alignment-spec.md §5 INV-03、INV-09、§6.6、AC-CORE-01 |
| FM-007 | 区分断言失败与执行错误 | docs/plan/prototype-alignment-spec.md §5 INV-03、AC-REP-02 |
| FM-007 | 查看和下载 UI 失败证据 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03 |
| FM-007 | 终态后释放资源并查看报告 | docs/plan/prototype-alignment-spec.md §6.2、§6.3、AC-CORE-01、AC-CONTRACT-06 |
| FM-008 | 发布固定性能场景版本 | docs/plan/prototype-alignment-spec.md §6.6、AC-INPUT-03 |
| FM-008 | 在独占 Android 设备上采集性能 | docs/plan/prototype-alignment-spec.md §6.6、AC-PERF-01、AC-RES-03、AC-READ-01 |
| FM-008 | 展示指标、样本数、单位和缺失原因 | docs/plan/prototype-alignment-spec.md §5 INV-04、§6.4、AC-PERF-01 |
| FM-008 | 区分样本不足、工具不可用与执行错误 | docs/plan/prototype-alignment-spec.md §5 INV-03、INV-05、AC-PERF-01 |
| FM-008 | 将真实采集数据用于分析与门禁 | docs/plan/prototype-alignment-spec.md §6.4、AC-PERF-01 |
| FM-009 | 启动 UI 与性能联动运行 | docs/plan/prototype-alignment-spec.md §6.6、§6.7、AC-JOINT-01、AC-INPUT-03、AC-CONTRACT-06 |
| FM-009 | 分别保留 UI 与性能组件结果 | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-01、AC-JOINT-03、AC-REP-02 |
| FM-009 | UI 正常结束后立即停止性能采集 | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-02 |
| FM-009 | 按组件事实聚合整体结论 | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-03 |
| FM-009 | 处理启动失败、运行错误、取消竞争和超时 | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-03、AC-CONTRACT-05、AC-CONTRACT-06 |
| FM-010 | 查看真实性能分析结果 | docs/plan/prototype-alignment-spec.md §6.4、AC-PERF-01、AC-CONTRACT-04 |
| FM-010 | 选择基线并处理不可比情况 | docs/plan/prototype-alignment-spec.md §6.4、§6.8、AC-PERF-02、AC-GATE-01 |
| FM-010 | 保存阈值策略并执行门禁判定 | docs/plan/prototype-alignment-spec.md §5 INV-05、§6.4、AC-PERF-02、AC-PERF-03 |
| FM-010 | 在采集开始前固定默认策略和基线 | docs/plan/prototype-alignment-spec.md §6.8、AC-GATE-01 |
| FM-010 | 追加历史 reanalysis | docs/plan/prototype-alignment-spec.md §6.4、§6.8、AC-PERF-03、AC-GATE-02、AC-CONTRACT-04 |
| FM-011 | 检索完整 completed 报告集合 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-01、AC-CONTRACT-03 |
| FM-011 | 查看运行身份与历史输入快照 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-04 |
| FM-011 | 查看和下载报告证据 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03 |
| FM-011 | 导出报告 JSON | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03 |
| FM-011 | 从报告跳转性能分析 | docs/plan/prototype-alignment-spec.md §6.4、AC-CONTRACT-04 |
| FM-011 | 从报告发起重跑 | docs/plan/prototype-alignment-spec.md §6.3、AC-REP-03 |
| FM-012 | 同步本机 Android 设备 | docs/plan/device-registration.md §4.1、§7(1–6、8–11)；docs/plan/prototype-alignment-spec.md AC-RES-01 |
| FM-012 | 区分设备在线、授权、就绪、占用和排空状态 | docs/plan/device-registration.md §7(1–6)；docs/plan/prototype-alignment-spec.md AC-RES-01 |
| FM-012 | 按 UI、performance、joint 执行只读 readiness 检查 | docs/plan/prototype-alignment-spec.md §6.0、§6.6、AC-RES-03、AC-READ-01 |
| FM-012 | 用租约和 fencing 保证运行、调试与检查互斥 | docs/plan/prototype-alignment-spec.md §5 INV-06、§6.6、AC-RES-01、AC-RES-02、AC-CONTRACT-06；docs/plan/device-registration.md §7(5、11) |
| FM-012 | 安全释放资源或保持不可分配 | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-03、AC-CONTRACT-06 |

## Focused regression smoke

- Date: 2026-11-30
- Result: 13 selected tests passed; 0 failed; pytest exit code 0.
- Coverage:
  - Build identity: idempotent registration/conflict and version-name mismatch rejection.
  - Suite source: fixed V1 code copy and V1 immutability after source changes.
  - Task revisions: validated revision adoption and stale update rejection.
  - Run lifecycle: queued cancellation convergence and WebSocket terminal replay after reconnect.
  - Joint lifecycle: assertion failure classification, collection-start failure preventing UI execution, cancellation preserving components without outcome.
  - Gate logic: cross-profile baseline remains not_tested and warning-level threshold does not convert pass into fail.
- Test database: created by repository conftest as a process-owned temporary PostgreSQL instance; TESTDOCK_TEST_DATABASE_URL and TESTDOCK_DATABASE_URL were unset before invocation.
- Cleanup: pytest teardown removed the temporary PostgreSQL data directory and per-run code-copy directory; no 56000-58999 listener remained.
- Limitation: these are focused backend/API regression tests. They do not constitute a browser journey, live Android run, or full P0 product acceptance. P0 verdicts remain NOT_RUN.
