---
id: FM-004
name: 登记可信套件来源并固定代码与场景版本
status: active
priority: P0
surface: web, api
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - source-inference|.scratch/first-release-closure/issues/02-suite-source-version-lifecycle.md|Historical planning/discovery evidence; not an approved independent oracle.
  - source-inference|.scratch/first-release-closure/beta-academy-suite/PROVENANCE.md|Historical planning/discovery evidence; not an approved independent oracle.
  - test|server/tests/test_issue05_suite_sources.py|Existing regression test evidence; not a substitute for an independent product requirement.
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
  - ui-route|/perf|web/src/routes.tsx
  - http-api|GET /api/v1/suite-sources|docs/contracts/openapi.json
  - http-api|POST /api/v1/suites|docs/contracts/openapi.json
  - http-api|POST /api/v1/suites/{suite_id}/discover|docs/contracts/openapi.json
  - http-api|POST /api/v1/suites/{suite_id}/versions|docs/contracts/openapi.json
---
# FM-004 — 登记可信套件来源并固定代码与场景版本

## Sub-features

- 查看宿主预配置的可信来源，不暴露绝对路径或凭据。
- 从受控来源发现 UI 用例并发布固定代码副本版本。
- 发布声明式性能场景与 joint 完整组合版本。
- 用带类型的 manifest 验证 UI/performance/joint，拒绝空或不适用清单。
- 来源更新产生新版本；旧版本发现与执行继续读原副本。

## How to get to it (user POV)

- Actor / role：测试资产维护者；宿主运维者预先配置来源。
- Primary entry point：`#/ui` 套件区、`#/perf` 场景区及应用输入登记。
- Alternative entry points：`GET /api/v1/suite-sources`、`POST /api/v1/suites`、discover/versions API。
- Navigation / command / API operation：选来源 → 登记/发现 → 核对清单 → 发布版本。
- Required permissions：应用未归档；来源必须在 `TESTDOCK_SUITE_SOURCES` 中；浏览器不能指定任意目录。
- Preconditions：可信测试代码已准备；pytest 发现会加载模块/conftest，来源必须事先可信。
- Source references：原型对齐规格 §6.0、§6.5–§6.6、AC-INPUT-02/03。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 查看宿主预配置的可信来源 | 宿主已配置 TESTDOCK_SUITE_SOURCES；来源配置可读取 | 只读查看；浏览器不得提交任意宿主路径 | 无业务写入，不返回凭据或完整宿主敏感配置 | 只展示可选来源的安全标识；不暴露绝对路径、凭据或令牌 | docs/plan/prototype-alignment-spec.md §6.0、§6.5、AC-INPUT-02 |
| 发现 UI 用例并发布固定代码副本 | 来源在宿主可信白名单内；来源目录可读；路径和符号链接未越界 | 本机测试资产写入；仅允许受控来源 | 创建版本 manifest、文件清单、内容摘要和固定副本 | 发现失败不发布半成品；执行与发现使用固定副本，不修改可信来源原件 | docs/plan/prototype-alignment-spec.md §6.5、AC-INPUT-02 |
| 发布声明式性能场景版本 | 应用有效；duration_s 为 10–3600 秒整数；采集项属于实际支持字段 | 本机测试资产写入；服务端校验场景 schema | 创建不可变性能场景版本 | 性能场景以声明式配置发布，不伪造 pytest cases；修改场景生成新版本 | docs/plan/prototype-alignment-spec.md §6.6、AC-INPUT-03 |
| 发布 UI 与性能联合版本 | 固定 UI 清单/代码副本和固定性能配置均存在且归属一致 | 本机测试资产写入；服务端校验两部分关联 | 创建包含 UI 与性能配置的完整联合快照 | joint 版本同时固定两部分输入；缺少任一部分不得发布可执行版本 | docs/plan/prototype-alignment-spec.md §6.6、§6.7、AC-INPUT-03、AC-JOINT-01 |
| 按类型验证 manifest | UI 清单非空且有固定代码副本；performance 有声明式场景；joint 同时包含两者 | 只读验证；验证通过后由明确发布操作写入版本 | 验证过程不补造用例或修改源文件 | 空 UI、测试类型不匹配、缺失 joint 组件被拒绝；performance 不要求伪造 cases | docs/plan/prototype-alignment-spec.md §6.0、§6.6、AC-INPUT-03 |
| 更新来源并保持旧版本不可变 | 已有 V1 固定副本；可信来源发生明确变更 | 显式发现/发布操作需要资产写入；读取旧版本只读 | 创建新的 V2 副本；不得覆写或自动清理 V1 | V1 内容摘要不变；旧任务/运行仍使用 V1；V1 缺失或损坏时阻断，不回退可变来源目录 | docs/plan/prototype-alignment-spec.md §6.5、AC-INPUT-02 |

## Driving it with available harness

- Harness capability：Web + API + CLI 文件摘要核对。
- Actual tool / command：套件页面；`python scripts/vendor_sync.py check` 仅用于 vendor 完整性，不替代套件副本验证。
- Setup：隔离可信来源目录、独立副本目录；准备 V1 与更新后的来源。
- Steps：
  1. 查看来源列表，确认无宿主敏感路径泄露。
  2. 登记/发现 UI 套件，核对用例与代码副本摘要。
  3. 修改来源目录，再次发现生成 V2，确认 V1 内容不变。
  4. 分别提交空 UI、声明式性能、缺任一组件的 joint 清单，核对拒绝。
  5. 损坏固定副本后重跑旧版本，核对阻断而非回退来源目录。
- Expected observable outcome：版本不可变、清单类型正确、越界/逃逸拒绝、发现失败不发布半成品。
- Independent oracle：原型对齐规格 §6.5–§6.6、AC-INPUT-02/03。
- Side effects to inspect：来源标记、版本、manifest、文件清单、摘要与副本引用。
- Evidence to capture：V1/V2 文件差异摘要、API 响应、错误码、副本路径的脱敏标识。
- Cleanup / reset：保留隔离版本供核对；不自动删除有引用副本。

## Gotchas

- `source_commit=local` 不是固定代码证明；必须有实际副本与摘要。
- pytest 子进程发现不是安全沙箱；受控来源信任是前置条件。
- 纯性能场景不需要伪造 pytest cases；joint 必须包含真实 UI 与性能两部分。
- 磁盘不足应明确失败，不自动淘汰旧副本。
- 当前档案中“来源为空”可能已过时，执行前读取实时 `/api/v1/suite-sources`。
