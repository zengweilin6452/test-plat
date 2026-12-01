---
id: FM-014
name: 创建、版本化并复用图像模板
status: active
priority: P1
surface: web, api, device
discovery_basis: requirement
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Product/design documentation; confirm authority and applicable acceptance criteria.
  - source-inference|.scratch/prototype-alignment/issues/25-template-library.md|Historical planning/discovery evidence; not an approved independent oracle.
  - implementation|web/src/components/TemplateLibrary.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|server/tests/test_issue25_template_library.py|Implementation evidence only; not an independent statement of intended behavior.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "No product verification was executed during this documentation migration."
last_verdict: NOT_RUN
entry_refs:
  - ui-route|`#/debug` 图像模式；`#/templates` 模板库。|web/src/components/TemplateLibrary.tsx
---
# FM-014 — 创建、版本化并复用图像模板

## Sub-features

- 在冻结快照上拖动框选或输入设备像素坐标。
- 校验选区边界、4×4 下限与 0.10–1.00 阈值。
- 从保留快照由服务端裁剪并登记模板版本，不接受浏览器上传图片。
- 搜索模板库、复制 IMAGE 表达式、重新匹配并查看真实结果。
- 跨调试会话复用；任务固定 version_id 与 sha256，缺失/不符时阻断。

## How to get to it (user POV)

- Actor / role：设备调试使用者、UI 测试维护者。
- Primary entry point：`#/debug` 图像模式；`#/templates` 模板库。
- Alternative entry points：`#/ui` 调试页签；模板 API。
- Navigation / command / API operation：冻结 → 框选 → 验证 → 登记 → 模板库引用 → 任务锁定。
- Required permissions：活动会话、有效快照、设备空闲；创建需 web 客户端标识。
- Preconditions：选区与预览共用快照坐标映射；验证凭证一次性且修改即失效。
- Source references：原型对齐规格 §6.9、AC-DBG-04/05；工单 25。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 在冻结快照上拖动框选或输入设备像素坐标。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 在冻结快照上拖动框选或输入设备像素坐标。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 校验选区边界、4×4 下限与 0.10–1.00 阈值。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 校验选区边界、4×4 下限与 0.10–1.00 阈值。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 从保留快照由服务端裁剪并登记模板版本，不接受浏览器上传图片。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 从保留快照由服务端裁剪并登记模板版本，不接受浏览器上传图片。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 搜索模板库、复制 IMAGE 表达式、重新匹配并查看真实结果。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 搜索模板库、复制 IMAGE 表达式、重新匹配并查看真实结果。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |
| 跨调试会话复用；任务固定 version_id 与 sha256，缺失/不符时阻断。 | Not established in current documentation; confirm before execution | Not established; confirm authorization before writes | Confirm from approved contract before execution | 跨调试会话复用；任务固定 version_id 与 sha256，缺失/不符时阻断。; exact observable acceptance result requires confirmation | REQUIREMENT_GAP: no action-specific independent acceptance oracle confirmed |

## Driving it with available harness

- Harness capability：Web + API + Android 图像 + 文件摘要。
- Actual tool / command：模板库与调试页；`GET /api/v1/template-library`、`/templates`、`/templates/validate-crop` 等。
- Setup：真机冻结画面；两个调试会话；同名模板、不同来源尺寸与阈值边界夹具。
- Steps：
  1. 冻结并框选，核对设备像素坐标与预览一致。
  2. 验证越界、非整数、小于 4×4、阈值 0.09/1.01 均被拒绝。
  3. 验证 0.10/1.00；登记模板并核对服务端裁剪图与摘要。
  4. 同名未确认新增返回冲突，确认后追加版本且旧版本不变。
  5. 新会话列出旧模板并重新匹配，核对新 snapshot_id、分数、阈值和版本。
  6. 任务固定模板版本与摘要，篡改/缺失后执行按 missing/mismatch 阻断。
- Expected observable outcome：版本不可变、跨会话可见、执行锁定真实生效，失败不显示模拟成功。
- Independent oracle：原型对齐规格 §6.9、AC-DBG-05；工单 25 验收项。
- Side effects to inspect：共享模板库 manifest、图片与 sha256、任务修订 pins、匹配记录。
- Evidence to capture：快照/选区、阈值、裁剪图与摘要、版本列表、跨会话读取、执行阻断。
- Cleanup / reset：关闭调试会话但保留模板版本；不删除有引用资产。

## Gotchas

- 已批准的模板作用域是项目/应用；当前源码与工单实现表明共享库为单工作空间全局，属于 REQUIREMENT_GAP，需负责人确认，不能静默当已满足。
- IMAGE 表达式不能走原生 locators 接口；应使用模板匹配路径。
- 复制表达式只是编辑期行为，不自动锁版本；正式执行必须显式固定。
- 切换设备/重采快照/来源尺寸不兼容时必须清旧选区。
- H.264 预览分辨率可能低于快照，精确框选必须使用全分辨率冻结画面。
