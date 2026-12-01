---
id: FM-005
name: 创建、修订并验证测试任务
status: active
priority: P0
surface: web, api
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - requirement|.scratch/product-formalization/spec.md|User-confirmed formalization decisions and explicit acceptance criteria for onboarding and project/application lifecycle.
  - implementation|web/src/components/TaskWizard.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - test|server/tests/test_issue07_task_revisions.py|Existing regression test evidence; not a substitute for an independent product requirement.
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
  - http-api|POST /api/v1/tasks|docs/contracts/openapi.json
  - http-api|PATCH /api/v1/tasks/{task_id}|docs/contracts/openapi.json
  - http-api|POST /api/v1/tasks/{task_id}/validate|docs/contracts/openapi.json
  - http-api|GET /api/v1/tasks/{task_id}/revisions|docs/contracts/openapi.json
---
# FM-005 — 创建、修订并验证测试任务

## Sub-features

- 选择应用、平台、测试类型、构建、套件/场景版本和环境。
- 保存草稿、补齐缺项、按 `lock_version` 并发更新。
- 验证配置并生成 validated 修订；失败给出可修复缺项。
- 区分配置就绪、设备在线、资源空闲与设备就绪。
- 搜索并按模块/状态筛选任务配置，保持可恢复的列表上下文。
- 保持任务定义与一次运行分离，旧运行不受后续编辑影响。

## How to get to it (user POV)

- Actor / role：测试执行者。
- Primary entry point：`#/execution?tab=configs` 的任务配置区。
- Alternative entry points：UI/性能页快捷建任务；旧 `#/tasks` 重定向；任务 API。
- Navigation / command / API operation：`POST /api/v1/tasks`、`PATCH /api/v1/tasks/{id}`、`POST /api/v1/tasks/{id}/validate`。
- Required permissions：应用/项目未归档，构建与套件归属正确。
- Preconditions：已登记必要输入；草稿允许缺项，但不能为过验证伪造数据。
- Source references：原型对齐规格 §6.1、AC-CORE-01/02、AC-CONTRACT-01/02。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 创建任务草稿 | 项目/应用有效；测试类型和平台明确；构建、套件等输入允许暂缺 | 本机任务写入；服务端校验项目/应用归属 | 创建任务及首个草稿修订 | 草稿可保留缺项并准确显示 missing/invalid；不得伪造构建或空用例以通过验证 | docs/plan/prototype-alignment-spec.md §6.1、AC-CORE-01、AC-CORE-02 |
| 补齐或修改草稿修订 | 任务存在；提交当前 lock_version；新绑定归属正确 | 本机任务写入；服务端执行乐观并发校验 | PATCH 追加新草稿修订；不回写旧修订 | 旧 lock_version 返回 stale_version 且不覆盖并发更新；config 按契约整份替换 | docs/plan/prototype-alignment-spec.md §6.1、§9.1、AC-CONTRACT-02 |
| 验证任务并生成 validated 修订 | 任务草稿已补齐；测试类型对应的真实输入和关联均有效 | 本机任务写入；服务端校验并生成修订 | 追加 validated 修订并保存 readiness | 成功响应的新 revision.id 和 lock_version 被页面采用；失败准确列出 missing/invalid，旧修订不变 | docs/plan/prototype-alignment-spec.md §6.1、AC-CORE-02、AC-CONTRACT-02 |
| 区分配置就绪与设备就绪 | 任务配置和资源状态均可读取；设备检查按测试类型执行 | 状态读取只读；设备主动检查须设备空闲且遵守互斥 | 无业务配置写入；检查结果记录适用类型和时间 | 配置就绪、设备在线、资源空闲、设备就绪分别展示，任何一项不能替代其他项 | docs/plan/prototype-alignment-spec.md §5 INV-02、§6.1、§6.6、AC-RES-03 |
| 搜索和筛选任务配置 | 任务列表可读取；当前项目/应用 scope 明确 | 只读查询和 URL 状态更新 | 无业务数据写入；筛选条件随 scope 变化重置 | 搜索、模块、状态组合筛选可刷新和前后导航恢复；scope 改变不保留陈旧过滤 | docs/plan/prototype-alignment-spec.md AC-FILTER-01 |
| 编辑任务后保持旧运行修订不变 | 至少存在一个引用旧修订的运行；任务允许创建新修订 | 本机任务写入；服务端按修订身份关联 | 追加新修订，不修改历史运行快照 | 旧运行仍引用原 revision 和固定输入；新运行显式绑定新 validated revision | docs/plan/prototype-alignment-spec.md §6.1、AC-CONTRACT-02 |

## Driving it with available harness

- Harness capability：Web + API + 只读数据库。
- Actual tool / command：任务向导；OpenAPI 中任务创建/更新/验证端点。
- Setup：隔离应用与多版本输入；两个浏览器会话用于并发负例。
- Steps：
  1. 创建草稿，核对缺项与不可运行原因。
  2. 补齐构建/套件/环境，验证并采用响应的新 revision_id。
  3. 用旧 lock_version 更新，核对 stale_version 且不覆盖。
  4. 创建同名不同配置任务，核对冲突而非静默复用。
  5. 编辑已运行任务，核对生成新修订且旧运行引用不变。
- Expected observable outcome：配置整份替换；修订历史清晰；跨应用/项目引用被服务端拒绝。
- Independent oracle：原型对齐规格 §6.1、§9.1、AC-CONTRACT-02。
- Side effects to inspect：任务、修订、readiness、幂等记录、历史运行输入快照。
- Evidence to capture：表单错误、修订列表、请求/响应、旧运行报告快照。
- Cleanup / reset：归档或保留隔离任务；不删除历史运行。

## Gotchas

- 任务没有通过/失败结论，结论属于运行。
- validated 不等于设备可用，也不保证未来成功。
- 同名任务不同配置必须明确冲突；技术幂等键不能合并不同业务内容。
- `config` 整份替换，不做隐式深合并。
- 旧 `#/tasks` 是兼容入口，不应在功能地图中被当成独立第二套任务系统。
