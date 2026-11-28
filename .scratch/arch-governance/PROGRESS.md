# 架构治理进度（arch-governance）

- 分支：`worktree-arch-governance`，基点 `14fa226`（本地 master）
- 开始：2026-11-28
- 约定：每批有效改进独立 commit；不 push、不合并、不开 PR（需用户另行授权）

## 阶段 0：基线

| 项 | 起点（14fa226 未改） | 当前 |
| --- | --- | --- |
| 后端 ruff | 通过 | 通过 |
| 后端全量（含 PG） | 4 个错误码未登记 → 1 失败 | 848 通过 / 2 环境跳过 / 0 失败 |
| 前端 typecheck | 通过 | 通过 |
| 前端测试 | 99 通过 / 2 失败 | 101 通过 |
| 前端 build | 通过 | 通过 |

2 个跳过项：`test_03_code_copy::test_rejects_symlink_inside_source`、
`test_import_and_finalize::test_import_rejects_symlink_escape_and_hidden_files`——
当前 Windows 账户无创建符号链接特权，属环境限制，与 CI 口径一致。

master 基线为红的原因（均来自未推送提交 `fdf753e`）：

1. 新增 4 个错误码字面量未登记到 `ERROR_CODES`：`task_archived`、`resource_selection_mismatch`、
   `debug_session_resource_mismatch`、`debug_cleanup_pending`。
2. `TaskDrawer` 被连带删除「配置就绪 ≠ 设备就绪」说明。
3. UI 自动化页的运行清单迁到执行中心后，`uiRunsEmptyCopy` 成为死代码，
   `page-states.test.cjs` 仍要求 `UiPage` 调用 `pagePhase`。

修复：登记错误码；恢复说明；删除死代码并把测试保护对象迁到 `ExecutionPage.RunHistory`。

> 主检出另有 9 个未提交改动（`web/tests/page-states.test.cjs`、`query-scope.test.cjs` 等），
> 未带入本 worktree。合并时 `page-states.test.cjs` 会冲突，需人工合并。

## 阶段 1：架构地图

### 后端分层（`server/app`，约 2.3 万行）

```
main / runtime            应用装配、运行终态化
routers (22 个文件)       HTTP 路由          ← 最大：runs.py 1656 行、debug.py 1364 行
services                  业务流程
integrations              vendor / adb 适配（app 不得 import vendor）
domain                    领域规则与 SQL
schemas / errors / db / config / dependencies   基础层
runner / scheduler / ws   子进程执行、调度、推送
```

### 依赖图发现（AST 扫描）

上行依赖（低层 import 高层）共 8 处：

| 来源 | 目标 | 根因 | 状态 |
| --- | --- | --- | --- |
| `domain/identity.py` | `services.builds` | 包名正则定义在服务层 | **已治理** |
| `domain/gates.py`（3 处） | `integrations.mobile_perf` | 门禁判定调用 vendor 报告适配 | 待治理 |
| `runner/spawn.py` | `routers.debug` | 会话关闭逻辑写在路由里 | 待治理 |
| `runner/dispatch_runner.py` | `routers.debug_runtime` | 控制凭证读取写在路由里 | 待治理 |
| `routers/workspace.py`、`routers/debug_runtime.py` | `main` | 反向读取 FastAPI 应用对象 | 待治理 |

import 循环 1 个：`domain.identity ⇄ services.builds`（**已治理**，随上行依赖一并消除）。

路由层直接 import 领域内部 9 处（`analyses`、`baselines`、`debug`、`gate_policies`）。

路由层直接写 SQL：`runs.py` 29 处、`baselines.py` 12 处、`gate_policies.py` 10 处、
`debug.py` 9 处等——业务查询散落在 HTTP 层，是「改一个概念要动多个文件」的主要来源。

超过 200 行的函数 8 个：`sync_resources` 262、`run_readiness_check` 258、`_insert_run` 248、
`finalize_run` 244、`evaluate_run_original` 237、`create_debug_session` 226、`dispatch_one` 216、
`_report_view` 208。

### 重复实现

| 概念 | 平行实现 | 状态 |
| --- | --- | --- |
| Android 包名形状 | `services.builds.PACKAGE_NAME_RE`（权威）、`schemas._PACKAGE_NAME_RE`（死代码，正则不等价） | **已治理** |
| 归档对象写入 | `object_archived`（项目 / 应用）、`task_archived`（任务） | 待确认是否合并 |
| 前端应用 / 项目选择 | `store/app.ts` + `store/project.ts` 与 `store/effectiveContext.tsx` 各有一套 query key 与 storage key | 待治理 |

### 前端（`web/src`，约 1.4 万行）

- `DebugDrawer.tsx` 2355 行，单文件承载设备调试全部 UI 与交互。
- `store/debugHandoff.ts` 反向依赖 `components/DebugDrawer`（取 `DebugTarget` 类型）。
- `types.ts`（490 行）与 `api/types.ts`（619 行）两套类型并存，待核对是否重复。

## 已完成批次

### 批次 1：修复 master 基线（commit 1）

见「阶段 0」。

### 批次 2：包名规则唯一来源 + 架构守卫（commit 2）

- 包名正则下沉到 `app/domain/identity.py`（它本身就是「应用标识」的领域规则，同时是防
  adb shell 注入的安全白名单）；迁移 `services/builds.py`、`scheduler/dispatcher.py` 两个调用方；
  删除 `schemas._PACKAGE_NAME_RE` 死常量与旧定义。
- 消除唯一的 import 循环与 1 处上行依赖。
- 新增 `server/tests/test_architecture.py`：
  - 分层方向检查，带只减不增的豁免表 `ALLOWED_UPWARD`（现余 5 条）；
  - 豁免表无过期项检查；
  - import 循环检查；
  - 包名规则唯一来源检查（按正则形状识别，不按变量名）；
  - 检测器自检（6 条再定义写法必须抓到、3 条无关正则不得误判）；
  - 权威正则拒绝命令注入的行为基线（此前该规则零测试覆盖）。
- 验证：ruff 通过；受影响链路 97 项通过（含 PG 用例）；前端 typecheck / 101 测试 / build 通过。

## 任务池（按价值 / 风险排序）

| # | 任务 | 类型 | 风险 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 修复 master 红色基线 | 缺陷 | 低 | 完成 |
| 2 | 包名规则唯一来源 + 架构守卫 | SSOT / 分层 | 低 | 完成 |
| 3 | `runner → routers`：会话关闭只是 services 的别名转发，直接改为导入 services | 分层 | 低 | 完成（`ee1c9e6`） |
| 4 | `runner → routers`：控制面地址与令牌 3 份实现收成 `domain/control.control_endpoint`，删除 `debug_runtime.py` | SSOT / 分层 | 中 | 完成（`3b32458`） |
| 5 | `routers → main`：版本号提为 `config.APP_VERSION` 唯一来源 | SSOT / 分层 | 低 | 完成（`c2afe9e`） |
| 6 | `domain.gates`：`build_report_view` 纯转发删除；`load_judge` 2 处经批准保留 | 分层 | 低 | 完成（`050a203`） |
| 7 | 路由层 SQL 下沉到 domain / services | 分层 / 内聚 | — | **调研后不立项**（逐条核对后多数不是重复；理由见第三轮调研结论） |
| 8 | 前端 `store/app.ts`、`store/project.ts` 是死代码（被 `effectiveContext` 取代后未删），删除 | 删除 | 低 | 完成（`bea2d54`） |
| 9 | `types.ts` 与 `api/types.ts` 去重 | SSOT | — | **已核实不是重复（同名导出 0），关闭** |
| 10 | `store/debugHandoff` 的 `DebugTarget` 类型移到 store 与组件共同的下层（`lib/`） | 分层 | 低 | 完成（`b632612`） |
| 11 | `DebugDrawer.tsx` 拆分（2355 行） | 内聚 | 高 | **调研后暂不立项**（预览与会话生命周期经 ref 和时序耦合，需先补 WebSocket 时序测试） |
| 12 | 前端分层方向守卫（沿用后端 AST 守卫模式） | 防回归 | 低 | 完成（`baae701`） |
| 13 | 加强 `test_control_url_literal_has_single_source`：按语句含义判定，f-string 与跨行书写同样拦下 | 防回归 | 低 | 完成（`51b40ce`） |

## 分工（2026-11-28 用户调整）

用户指示：发现的问题写成任务书，交给其他编码 Agent 执行；本会话只做调研、写书与验收。
批次 1、2 由本会话完成并提交；此后不再直接改产品代码。

| 任务书 | 范围 | 状态 |
| --- | --- | --- |
| `task-brief-01.md` | 任务 3–6（清空 `ALLOWED_UPWARD`） | 执行 Agent 完成（5 个 commit，`ee1c9e6`..`056d2f1`） |
| `acceptance-checklist-01.md` | 任务书 01 的验收抽查（执行者不可见） | 验收通过（2026-11-28） |
| `task-brief-02.md` | 任务 8、10、12（前端死文件、共享契约、分层守卫） | 执行 Agent 完成（3 个 commit，`bea2d54`、`baae701`、`b632612`） |
| `acceptance-checklist-02.md` | 任务书 02 的验收抽查（执行者不可见） | 验收通过（2026-11-28） |
| `task-brief-03.md` | 任务 13（后端地址守卫加强） | 执行 Agent 完成（1 个 commit，`51b40ce`） |
| `acceptance-checklist-03.md` | 任务书 03 的验收抽查（执行者不可见） | 验收通过（2026-11-28） |

### 任务书 03 验收记录（2026-11-28）

本会话独立复跑，不采信执行者自述。

| 检查 | 结果 |
| --- | --- |
| 守卫 | 8 项通过（主测试 1 + 自检 1 + 既有 6） |
| 替换段与附件 | 逐字节相同；文件 430 行 |
| 改动范围 | 只有 `server/tests/test_architecture.py`，删除块落在原第 187–213 行内 |
| 相邻守卫 | 包名、分层、循环守卫的代码零删除 |
| `app/` 残留 | 零；被注入过两次的 `runner/spawn.py` 与基线逐字节相同 |
| 注入 A：f-string（旧守卫的盲点） | 主测试红，指出 `runner/spawn.py:582` |
| 注入 B：跨行书写 | 主测试红，指出 `scheduler/reconciler.py:223` |
| 注入 C：注释同时含 URL 与 `settings.host` | 主测试保持绿，未误报 |
| 三次注入 | 均已还原，`app/` 内零探针残留 |
| 静态与契约测试 | 35 项通过 |
| 收集用例数 | 852（其余 844 项不变 + 守卫 8 项，守卫文件净增 1） |

**结论：任务书 03 验收通过。**

### 当前基线（任务书 03 之后，分支 `51b40ce`）

- 后端：收集 852 用例；守卫 `tests/test_architecture.py` 8 项；全量沿用任务书 01 验收时的
  849 通过 / 2 环境跳过（其后两单未改产品代码，`app/` 与当时一致）。
- 前端：typecheck 通过；103 测试 / 0 跳过；build 通过；守卫 `tests/layering.test.cjs` 2 项。

### 治理收尾（2026-11-28）

任务池 13 项的最终状态：完成 10 项（1、2、3、4、5、6、8、10、12、13），关闭 1 项
（9，核实不是重复），调研后不立项 2 项（7 路由层 SQL 下沉、11 `DebugDrawer` 拆分）。
没有可安全实施的进一步改进。

### 合并方案（2026-11-28 用户选定：先存 WIP 再快进）

治理分支是 `master`（`14fa226`）的直接后代，22 个提交，可纯快进。主检出有 9 个改动 + 1 个新文件，
其中 6 个与本分支不重叠；重叠 3 个。

| 文件 | 主检出改动 | 本分支改动 | 位置关系 |
| --- | --- | --- | --- |
| `web/src/components/DebugDrawer.tsx` | +12/−4（设备加载/失败态） | +1/−2（类型导入位置） | 第 205 行起 vs 第 64–99 行，相距远 |
| `web/src/pages/UiPage.tsx` | +2/−0（传 props） | +2/−34（删死代码） | 第 648 行 vs 第 160–190 行，相距远 |
| `web/tests/page-states.test.cjs` | +308/−26 | +7/−10 | **真冲突** |

`page-states.test.cjs` 的冲突性质：主检出版本仍从 `UiPage` 导入本分支已删除的 `uiRunsEmptyCopy`，
也没有本分支新增的 ExecutionPage 守卫；但它新增的两个测试不依赖 `uiRunsEmptyCopy`，可保留。

步骤：
1. 主检出的在途改动提交到 `wip/ui-device-loading-states`（不留在 master）。
2. `master` 快进到 `worktree-arch-governance`。
3. 之后合并 wip 分支时，`page-states.test.cjs` 的取舍：
   - 保留本分支的：不含 `uiRunsEmptyCopy` 的导入、只测性能页的运行清单测试、ExecutionPage 守卫；
   - 采用 wip 的：`UiPage 调试页在设备加载、读取失败与真实无设备时分别呈现`、
     `配置有效与执行设备当前不可用在任务详情中分别呈现`；
   - 丢弃 wip 里调用 `uiRunsEmptyCopy` 的那条主断言块（该函数与 UiPage 的运行清单同时被移除）。

**未做、留给后续决定的事项：**
- 路由层 SQL 下沉：如要推进，应从幂等查询那 1 组 3 处逐字相同的 SQL 入手，而不是整体搬迁大函数。
- `DebugDrawer.tsx` 拆分：需先补 WebSocket 重连与手动关闭时序的测试，否则拆分无法验证。
- 分支 `worktree-arch-governance` 未 push、未合并；主检出有 9 个未提交改动，
  `web/src/pages/UiPage.tsx` 与 `web/tests/page-states.test.cjs` 合并时会冲突。

### 第三轮调研结论（2026-11-28）

| 候选 | 结论 | 依据 |
| --- | --- | --- |
| 路由层 SQL 下沉（任务 7） | **不立项** | 见下 |
| `DebugDrawer.tsx` 拆分（任务 11） | **不立项** | 见下 |
| 后端地址守卫加强（任务 13） | **立项**（任务书 03） | 实测旧守卫漏报、新守卫抓到 |

**路由层 SQL 下沉不立项的理由。** AST 统计：`routers/` 共 61 条 SQL，其中 50 条只读、6 增、5 改。
逐条核对 `runs.py` 的 24 条后，绝大多数不是重复：
- 按 id 读 state 的 3 处语义各异——`_project_of` 找不到抛 404、`cancel_run` 用 `.scalar_one()`、`import_run` 读两列。
  合并需给一个函数配三种失败语义，比三行原代码更复杂。
- 真正重复的只有幂等查询 1 组（`SELECT id, revision_id ... request_key`，3 处逐字相同）。
- 最大的两块（`_insert_run` 248 行、`_report_view` 208 行）是整体函数搬家，不是 SQL 治理。
- 调查中发现任务线（`task_request_keys` 表，迁移 0005）与运行线（`test_runs.request_key` 唯一约束）
  是两套幂等机制，但**语义不同且是有意的**：任务线带 fingerprint，同键不同内容返回 409；运行线不报冲突。
  统一两者会悄悄改变运行提交的幂等语义，属「为形式统一而合并语义不同的概念」，不做。
- 之前「29 处」的粗数高估了这块的价值。

**`DebugDrawer` 拆分不立项的理由。** 2347 行里一个组件占 2133 行：39 个 state、23 个 ref、15 个 effect。
按职责可分成 6 簇，文本统计显示跨簇 setter 调用为 0，一度看起来可拆。但读代码后发现「预览」那段的
effect 同时管理会话簇的 `wsStatus`、`wsNotice`、`wsAttempt` 与 `closingRef`、`sessionRef`，
并与 `handleClose` 通过 `closingRef` 有微妙的时序约定（`PROGRESS.md` 记录过这里出过真实缺陷）。
耦合是通过 ref 和时序发生的，文本统计的「9 行交叉」严重低估。现有测试覆盖不到 WebSocket 时序，
typecheck 与测试通过也不能证明没引入回归。需要先补时序测试才谈得上拆分。

**任务书 03 的依据。** 旧守卫按行匹配 `"http://%s:%d"`。同一个 f-string 注入：旧守卫 `1 passed`（漏报），
新守卫 `1 failed` 并指出位置。新判据按含义：同一条语句里既有 URL 字面量、又读取
`settings.host` / `settings.port`；用 AST 排除 docstring。自检 11 种写法必须抓到、9 种合法写法不得误报。
参考实现在仓库外的副本上验证：8 项通过。

### 任务书 02 验收记录（2026-11-28）

本会话独立复跑，不采信执行者自述。执行顺序为 1 → 3 → 2，与任务书一致。

| 检查 | 结果 |
| --- | --- |
| typecheck、测试、build | 通过；103 通过 / 0 跳过；`built in 1.12s` |
| 死文件 | `store/app.ts`、`store/project.ts` 已删，导出符号零残留 |
| `DebugTarget` | 唯一定义在 `lib/debugTarget.ts`，零转发；接口体与迁移前逐行相同 |
| `effectiveContext.tsx` | 只删了最后一行零引用别名 |
| 守卫文件 | 与附件逐字节一致 |
| 守卫会响（亲手注入两次） | `store → components` 红在 `debugHandoff.ts:6`；`lib → store` 红在 `fmt.ts:7`；均还原 |
| 无关改动 | `server/`、`vendor/`、`docs/`、`scripts/`、`package.json`、lock 文件零改动；改动文件全 LF |
| 文件数 | `web/src` 下 71 个 ts/tsx，18 个测试文件 |

**结论：任务书 02 验收通过。**

### 当前基线（任务书 02 之后，分支 `b632612`）

- 后端：收集 851 用例；全量 849 通过 / 2 环境跳过；守卫 `tests/test_architecture.py` 7 项。
- 前端：typecheck 通过；103 测试 / 0 跳过；build 通过；守卫 `tests/layering.test.cjs` 2 项。
- 任务书 02 未触碰 `server/`，后端数字沿用任务书 01 验收时的实测。

### 任务书 02 调研结论（2026-11-28，本会话在仓库外的临时副本上端到端验证）

| 候选 | 结论 | 证据 |
| --- | --- | --- |
| `store/app.ts`、`store/project.ts` | 死代码，零外部引用 | 导出符号在产品代码与测试中零引用；删后 typecheck 通过、101 测试通过 |
| UUID 校验 | 3 份正则、1 个别名 | 2 份随死文件消失；别名 `isValidContextId` 零引用 |
| `store/debugHandoff` → `components/DebugDrawer` | 反向依赖成立 | 只为取 `DebugTarget` 类型；该类型真正定义在 `components/debug/debugModel.ts` |
| `types.ts` 与 `api/types.ts` | **不是重复**：同名导出 51 vs 38，重叠 0 | 用户裁决：不动，任务 9 关闭 |
| 前端分层 | 当前恰好 1 处违规，规则零误伤 | 守卫在未修复代码上红并准确指出 `debugHandoff.ts:6`；修复后绿 |

完整方案在副本上验证：typecheck 通过、103 测试通过（101 + 守卫 2）、分层违规 0。
`DebugTarget` 放在 `lib/debugTarget.ts`：store 与 components 都依赖它，而 store 不能依赖 components。

任务书 01 的起点提交写的是 `19bd0cb`；之后本分支只增加了文档提交（`e4acc5c` 至 `6491503`），
`server/` 内容未变，任务 0 的命令输出核验不受影响。

### 任务书 01 验收记录（2026-11-28）

本会话独立复跑，不采信执行者自述。

| 检查 | 结果 |
| --- | --- |
| 守卫 `tests/test_architecture.py` | 7 通过 |
| 收集用例数 | 851（850 + 新增 1，无测试被删） |
| ruff、OpenAPI `--check` | 通过，基线一致 |
| `ALLOWED_UPWARD` / `APPROVED_UPWARD` | 空集 / 仅 `load_judge` 1 条，带批准理由 |
| 隐蔽依赖通道（`import_module` / `sys.modules`） | `app/` 内无；已删模块零残留 |
| 令牌校验侧 | `_expected_token` 与 spawn 侧走同一个 `control_endpoint`，无静默回退 |
| 地址优先级（实测，设环境变量后调真实 `build_spec`） | 调试路径读、调度路径不读、显式传入优先，与原行为一致 |
| 作弊信号 | 新增行零 skip/xfail；测试断言删 1 加 2，删的是对已删函数的 monkeypatch |
| 无关改动 | `alembic`/`vendor`/`web`/`scripts`/`docs` 零改动；13 个改动文件全 LF |
| 后端全量（含 PG，本会话独立复跑） | **849 通过 / 2 环境跳过 / 0 失败**（851 收集；junit 独立核对，跳过项即 2 个符号链接特权用例） |

**结论：任务书 01 验收通过。** 执行者自述与独立复跑结果一致。

**已知弱点（不影响本次验收）**：新守卫 `test_control_url_literal_has_single_source` 按行匹配
`"http://%s:%d"`，改成 f-string 拼接地址抓不到（执行者按任务书原判据实现，自述已注明）。
列为后续加强项。

本机没有 `/goal` 命令：交付方式是把任务书全文直接发给执行 Agent，让它在本 worktree 目录内工作
（新开 worktree 没有便携 PostgreSQL，448 个数据库用例会静默跳过）。

## 待确认（产品 / 重大架构决策）

1. **`task_archived` 是否并入 `object_archived`**：两者语义相同（对已归档对象做业务写入），
   仅实体不同。合并会改变 `POST /runs` 对归档任务返回的 `code`，属对外契约变更。
   **2026-11-28 用户裁决：不改对外错误码，保持现状。** 已知遗留，不再列为待办。

2. **`domain.gates` 的 `load_judge` 上行依赖**：README 领域规则要求阈值比较只发生在
   vendor judge 里，门禁判定直接依赖集成层是有意的架构决策而非熵。反转会要求给判定函数
   加注入参数，把 vendor 细节扩散到调用方。作为经批准的例外保留（任务书 01 要求移入
   `APPROVED_UPWARD` 并逐条注明理由）。

3. **路由层 SQL 下沉（任务 7）**：`routers/runs.py` 29 处、`baselines.py` 12 处、
   `gate_policies.py` 10 处、`debug.py` 9 处等。改动面大且触及运行生命周期核心，
   尚未调查到可写任务书的程度，下一轮再处理。

## 运行说明

- worktree 内的便携 PostgreSQL 是从主检出复制到 `.runtime/pg17/pgsql`（888MB，不入库），
  测试套件自起随机端口的临时实例，不触碰主检出的真实库。
- 后端全量约 16 分钟；`conftest.py` 明确警告不能并发跑两份 pytest（临时实例端口互踩）。
- 仓库文件为 LF 且 `attr/-text`：用脚本改写文件时必须 `write_bytes` 或指定 `newline="\n"`，
  否则 Windows 上会写成 CRLF 产生整文件 diff。
