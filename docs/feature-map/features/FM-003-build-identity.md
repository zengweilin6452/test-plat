---
id: FM-003
name: 登记构建并核对设备安装身份
status: active
priority: P0
surface: web, api, device
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - source-inference|.scratch/first-release-closure/issues/03-build-identity.md|Historical planning/discovery evidence; not an approved independent oracle.
  - implementation|web/src/components/InputRegistration.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - test|server/tests/test_issue04_builds.py|Existing regression test evidence; not a substitute for an independent product requirement.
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
  - ui-route|/ui|web/src/routes.tsx
  - http-api|GET /api/v1/builds|docs/contracts/openapi.json
  - http-api|POST /api/v1/builds|docs/contracts/openapi.json
  - http-api|POST /api/v1/builds/{build_id}/identity-checks|docs/contracts/openapi.json
  - http-api|POST /api/v1/builds/{build_id}/confirm-identity|docs/contracts/openapi.json
---
# FM-003 — 登记构建并核对设备安装身份

## Sub-features

- 为应用登记业务版本与不可覆盖的 `build_key`。
- 重复登记同身份返回已有构建；同 key 不同身份返回冲突。
- 在空闲设备上只读获取安装包名、versionName、versionCode。
- 首次实测身份经用户明确确认后成为基准；版本冲突或字段不可读时阻断。
- 每次正式运行在独占设备上重新核对身份。

## How to get to it (user POV)

- Actor / role：测试资产维护者；运行执行者确认设备版本。
- Primary entry point：应用工作区/输入登记区域，经任务配置进入构建登记。
- Alternative entry points：`GET/POST /api/v1/builds` 与 identity-check/confirm 系列 API。
- Navigation / command / API operation：登记构建 → 选择空闲设备 → 读取身份 → 明确确认。
- Required permissions：应用未归档；设备已授权、在线且空闲；身份读取需要设备独占。
- Preconditions：项目/应用存在，设备安装目标应用；不得由浏览器传入任意宿主路径。
- Source references：`docs/plan/prototype-alignment-spec.md` §6.5、AC-INPUT-01、AC-BUILD-01。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 登记构建与业务版本 | 应用未归档；build_key 在应用范围内有效；业务版本明确 | 本机测试资产写入；服务端校验应用归属 | 创建以项目、应用、build_key 为逻辑身份的构建记录 | 构建身份固定；source_commit 或包摘要缺失时不得宣称包内容已验证 | docs/plan/prototype-alignment-spec.md §6.0、§6.5、AC-INPUT-01 |
| 处理重复登记与身份冲突 | 同一应用已有相同 build_key 的构建；分别提交相同身份和不同身份 | 本机测试资产写入；服务端唯一性校验 | 相同身份不新增记录；冲突请求不覆盖原记录 | 相同身份返回已有对象；相同 key 不同身份返回冲突并保留原记录 | docs/plan/prototype-alignment-spec.md §6.0、AC-INPUT-01 |
| 只读读取设备安装身份 | 目标 Android 应用已安装；设备已授权、在线、空闲且可独占 | 只读设备访问；不得自动连接、安装或修改设置 | 记录本次设备、时间、预期与观测身份；不改变设备配置 | 读取包名、versionName、versionCode 等固定核对项；字段不可读时明确失败 | docs/plan/prototype-alignment-spec.md §6.5、§6.6、AC-INPUT-01、AC-READ-01 |
| 明确确认首次设备身份基准 | 已有完整且一致的设备观测；业务版本与观测 versionName 一致 | 需要执行者明确确认；服务端校验完整性 | 固定构建身份基准并记录确认事实 | 未确认前保持待核对；版本冲突或字段不全拒绝确认，不自动学习或覆盖 | docs/plan/prototype-alignment-spec.md §6.5、AC-BUILD-01 |
| 每次运行前重新核对设备身份 | 任务修订已 validated；目标设备已取得独占；构建已有固定基准 | 运行准备阶段只读设备访问；服务端持有有效租约 | 追加本次运行身份核对记录 | 每次运行都在实际目标设备复核；不匹配或不可读时阻断运行，且不更新既有基准 | docs/plan/prototype-alignment-spec.md §6.5、AC-BUILD-01、AC-CONTRACT-06 |

## Driving it with available harness

- Harness capability：Web + API + Android 设备；只读 SQL 辅助。
- Actual tool / command：应用页构建登记；`POST /api/v1/builds/{id}/identity-checks`、`POST /api/v1/builds/{id}/confirm-identity`（以 OpenAPI 为准）。
- Setup：隔离应用、空闲授权真机，准备正确安装和错误版本两种状态。
- Steps：
  1. 登记构建，核对身份处于待确认。
  2. 读取设备身份，核对预期/观测项与时间。
  3. 明确确认；再次读取确认幂等。
  4. 用冲突版本或身份不可读设备发起运行，核对阻断且不更新基准。
  5. 在另一台身份不同设备运行，核对仍以已确认基准比较。
- Expected observable outcome：确认只接受同构建完整且一致的结果；运行前复核不可省略；冲突无“忽略并视为通过”。
- Independent oracle：原型对齐规格 §6.5、AC-INPUT-01、AC-BUILD-01。
- Side effects to inspect：构建 identity_state、核对记录、运行阻断原因、原基准不变。
- Evidence to capture：设备 serial、安装身份、构建 ID、核对响应、阻断截图/日志。
- Cleanup / reset：释放设备与租约；不修改用户设备安装或设置。

## Gotchas

- `build_key` 是声明身份，不等于 APK 字节或 SHA-256 已验证。
- versionName/versionCode/包名不能证明 APK 字节完全相同。
- 设备忙时不得在等待期间偷偷探测；返回占用冲突。
- 配置验证可以允许待核对构建草稿，但真实设备执行前必须核对。
- 误登记应新建正确构建，不覆盖历史引用或静默学习另一台设备身份。
