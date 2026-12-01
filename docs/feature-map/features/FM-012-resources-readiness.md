---
id: FM-012
name: 同步设备、检查就绪与安全分配资源
status: active
priority: P0
surface: web, api, device
discovery_basis: product-doc
source_refs:
  - product-doc|docs/plan/prototype-alignment-spec.md|Maintained product specification with invariants and acceptance criteria; D1-D14 approval status is stated in its header.
  - product-doc|docs/plan/device-registration.md|Device synchronization contract and explicit resource acceptance criteria in sections 4 and 7.
  - implementation|web/src/pages/DevicesPage.tsx|Implementation evidence only; not an independent statement of intended behavior.
  - implementation|server/app/routers/resources.py|Implementation evidence only; not an independent statement of intended behavior.
last_run_commit: ""
last_run_at: ""
last_run_report: ""
last_oracle_ref: ""
last_harness_probe: ""
last_blocker: ""
last_verdict_reason: "P0 Oracle 已映射到独立产品规格；本次未执行产品运行时验证。"
last_verdict: NOT_RUN
entry_refs:
  - ui-route|/devices|web/src/routes.tsx
  - http-api|GET /api/v1/resources|docs/contracts/openapi.json
  - http-api|POST /api/v1/resources/sync|docs/contracts/openapi.json
  - http-api|POST /api/v1/resources/{resource_id}/readiness|docs/contracts/openapi.json
---
# FM-012 — 同步设备、检查就绪与安全分配资源

## Sub-features

- 手动同步本机 Android 设备，按项目/节点观察新增、更新、离线与占用。
- 区分在线、已授权、ready、busy、draining 与空闲候选。
- 对 UI/performance/joint 分别执行只读 readiness 检查。
- 用数据库权威租约与 fencing token 保证运行/调试/检查互斥。
- 安全释放资源；无法确认旧执行停止时保持不可分配。

## How to get to it (user POV)

- Actor / role：设备操作员、测试执行者。
- Primary entry point：`#/devices` 执行资源页。
- Alternative entry points：`POST /api/v1/resources/sync`、`GET /api/v1/resources`、`POST /api/v1/resources/{id}/readiness`。
- Navigation / command / API operation：选范围 → 同步 → 查看状态/占用 → 检查或进入调试。
- Required permissions：本机 ADB 可用，设备已连接并授权；检查需取得资源独占。
- Preconditions：节点可达；未授权需人工在设备确认；忙设备不得额外探测。
- Source references：设备登记规格；原型对齐规格 §6.6、AC-RES-01/02/03、AC-READ-01。


## Action Matrix

| Action | Preconditions | Permission | Side Effects | Expected Outcome | Oracle |
|---|---|---|---|---|---|
| 同步本机 Android 设备 | ADB 可用；项目范围有效；由用户明确触发同步 | 本机资源池写入；同步接口受现有 Web 写操作守卫保护 | 新增或更新资源；消失设备置 offline；不得删除资源行；busy 资源跳过 | 返回同步统计和设备状态；重复同步不产生重复档案；项目过滤有效 | docs/plan/device-registration.md §4.1、§7(1–6、8–11)；docs/plan/prototype-alignment-spec.md AC-RES-01 |
| 区分设备在线、授权、就绪、占用和排空状态 | 资源列表可读取；状态数据来自同步/调度器 | 只读查看 | 无业务写入 | ready+idle、ready+busy、offline、unauthorized、draining 分开显示；busy/draining 不计入空闲候选 | docs/plan/device-registration.md §7(1–6)；docs/plan/prototype-alignment-spec.md AC-RES-01 |
| 按 UI、performance、joint 执行只读 readiness 检查 | 设备空闲且未被运行/调试持有；测试类型明确 | 只读检查；不得自动自愈或改变设备设置 | 只记录检查结果和时间，不执行 tcpip/connect、安装或设置修改 | UI 仅检查 UI 所需能力；performance/joint 检查采集工具和绑定；busy 时不探测；未知项不冒充通过 | docs/plan/prototype-alignment-spec.md §6.0、§6.6、AC-RES-03、AC-READ-01 |
| 用租约和 fencing 保证运行、调试与检查互斥 | 运行/调试/检查任一流程申请同一资源；资源状态可读取 | 服务端租约和 fencing 是唯一权威；客户端状态不可替代 | 创建或更新资源持有关系；拒绝第二个活动拥有者 | 同一资源最多一个活动持有者；busy 期间同步不得覆盖资源状态；占用查看不另起 debug 或采屏 | docs/plan/prototype-alignment-spec.md §5 INV-06、§6.6、AC-RES-01、AC-RES-02、AC-CONTRACT-06；docs/plan/device-registration.md §7(5、11) |
| 安全释放资源或保持不可分配 | 本次执行器已停止且 fencing/租约仍有效；否则停止事实不确定 | 只允许释放本次运行创建的租约；不清理其他会话 | 确认安全后释放租约；无法确认时保持占用/不可分配 | 只有确认旧进程停止后才显示空闲；失联、超时或 fencing 失效时拒绝重新分配 | docs/plan/prototype-alignment-spec.md §6.7、AC-JOINT-03、AC-CONTRACT-06 |

## Driving it with available harness

- Harness capability：Web + API + Android/ADB + 只读数据库。
- Actual tool / command：设备页；公开 resources API；`adb devices` 仅作辅助诊断。
- Setup：ready+idle、ready+busy、offline、unauthorized、draining 五类资源；可控 ADB 替身用于只读负例。
- Steps：
  1. 同步设备池，核对新增/更新/离线/占用跳过与项目范围。
  2. 核对在线数与空闲候选数分开，busy 不计空闲。
  3. 对空闲设备分别检查 UI/performance/joint，核对逐项结果与阻断原因。
  4. busy 时请求检查，核对零额外 ADB 访问与占用冲突。
  5. 并发运行/调试/检查，核对只有一个活动持有者。
  6. 模拟 fence 失效或停止未确认，核对设备不被分配。
- Expected observable outcome：readiness 只检查不自愈；unknown 不冒充通过；状态不互相替代。
- Independent oracle：原型对齐规格 §5 INV-02/06、§6.6、AC-RES-01～03、AC-READ-01。
- Side effects to inspect：资源档案、last_seen、租约 holder/fencing、ADB 命令、检查记录。
- Evidence to capture：资源状态、占用者、检查时间/类型/逐项结果、ADB 命令记录、租约释放。
- Cleanup / reset：及时释放检查与调试租约；不修改设备连接模式或设置。

## Gotchas

- 当前设备页主要展示状态与占用，readiness 明细入口需通过 API 或后续 UI 验证，不能假定页面已有完整检查面板。
- 节点不可达不等于所有设备离线；busy 设备可能跳过同步状态更新。
- 物理 serial 跨项目仍可能全局互斥；项目过滤不是第二把设备锁。
- 目前以手动同步为主，不要宣称有实时设备发现。
- vendor 文件锁不是平台唯一互斥层，性能采集窗口内尤其不能依赖它。
