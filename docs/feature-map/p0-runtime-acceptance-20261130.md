# P0 本地真实运行验收进度

- 日期：2026-11-30
- 代码版本：`e09a9a9`
- 范围：FM-001～FM-012 的真实环境推进；本报告不替代完整产品验收。
- 总结：本地 API/Web/数据库恢复；FM-001、FM-002 核心写读路径通过；FM-004 套件固定副本和用例发现通过；FM-005 任务配置验证通过；FM-012 已完成无设备同步探测。真实 Android 执行仍被“ADB 无连接设备”阻断。

## 1. 环境与数据隔离

| 项目 | 当前值 |
|---|---|
| API | `http://127.0.0.1:8010` |
| Web | `http://127.0.0.1:5174` |
| PostgreSQL | `127.0.0.1:55432` |
| 验收数据库 | `testdock_acceptance_20261130` |
| 独立数据目录 | `.runtime/acceptance-data` |
| 独立运行目录 | `.runtime/acceptance-runtime` |
| Demo Mode | false |
| Fake Runner | false |
| API Health | status=ok, db=ok, mobile_auto/mobile_perf=present |

原有 `testdock` 数据库没有被用作验收库，也没有执行迁移或业务写入。最后一次核对仍为：projects=7、applications=7、suites=10、runs=17、resources=26、nodes=8、run_events=404。

独立验收库当前数据：projects=1、applications=2、suites=1、tasks=1、nodes=1、resources=0、runs=0、device_checks=0。所有新建记录都只存在于该验收库。

## 2. 已验证路径

### FM-001 / FM-002：首次使用、工作空间、项目与应用

- 首次使用状态可读取，空库状态正确。
- 工作空间名称更新成功。
- 项目创建成功；重复项目编码返回 HTTP 409。
- Android 应用创建成功；重复应用标识返回 HTTP 409。
- 缺少 `X-TestDock-Client: web` 的写请求返回 HTTP 428，未创建对象。
- Chrome Headless 实际加载 `/onboarding`、`/apps` 页面；项目和应用记录可在浏览器渲染结果中找到。
- 这属于真实 API + 浏览器渲染冒烟，不声称已经完成浏览器点击级 E2E。

### FM-004：可信套件来源与固定版本

- 从现有 Beta Academy UI 测试资产中复用冷启动测试思路，建立了验收专用的最小来源目录：`.runtime/acceptance-suite-source/beta-academy-ui`。
- 只保留 `conftest.py`、`flows.py`、`pytest.ini`、`test_smoke.py` 四个文件；没有复制原项目的 `local.toml`、设备序列号或 artifacts。
- 验收专用 fixture 不执行 `svc power stayon`，不自动拒绝系统权限弹窗；测试只冷启动应用并读取 Search / language accessibility anchors。若落在登录页，测试会明确 skip，不自动提交登录。
- 配置了宿主可信 source_id：`beta-academy-ui`。pytest collect-only 成功，发现 1 个用例。
- TestDock 成功发布 V1，生成 4 文件固定代码副本和 SHA-256 树摘要；未在可变来源目录上执行测试。

### FM-005：任务修订与配置验证

- 创建任务 `Beta Academy Cold Start Smoke`。
- 第一条修订为 draft；调用 validate 后追加 revision 2，状态为 validated，case_count=1。
- 这只证明任务配置就绪，不代表设备就绪、构建身份已确认或运行可执行。

### FM-012：设备同步的无设备路径

- 使用项目内随包 ADB 执行 `adb devices -l`，当前没有连接设备。
- 对隔离项目执行一次资源同步：本机执行节点登记成功，ADB seen=0、created=0、updated=0、offlined=0。
- 资源数仍为 0，onboarding 的 device 步骤仍未完成。
- 没有执行设备 readiness、安装、启动或任何手机设置变更。

## 3. 部分完成与阻断

### FM-003：构建身份

- 已登记 Beta Academy 构建：version=`1.9.77`、build_key=`beta-academy-v1.9.77`。
- 版本号来自既有本地测试配置中的声明，不代表本次已安装版本。
- 当前 `identity_state=pending`、`verification_level=none`、`apk_digest_verified=false`；没有设备，因此尚未读取安装包名、versionName、versionCode，也没有确认基准。
- 未提供 APK SHA-256，不能声称 APK 内容已验证。

### FM-006 / FM-007：运行与 UI 执行

- 任务已 validated，UI 套件已有固定版本。
- 因当前 ADB 设备列表为空、资源池无 ready 设备、构建身份未确认，没有提交运行，也没有启动 Fake Runner。
- 因此没有真实 pytest 设备执行、UI 断言结果、运行报告或证据产物。

### FM-008～FM-011：性能、联动、门禁与报告

- 当前没有真实性能采样和运行数据；这些功能不标记通过。
- Joint 运行、性能门禁、历史报告与 reanalysis 均未进行真实运行验收。

## 4. 当前状态判定

- 已完成：本地隔离环境、FM-001/002 核心 API 路径、FM-004 套件发现与固定副本、FM-005 配置验证、FM-012 无设备同步路径。
- 部分完成：FM-003 构建登记。
- 阻断：真实设备身份核对与 FM-006/007 真实 UI 执行。
- 未执行：FM-008/009/010/011 的真实运行链路。
- 所有 P0 Feature Card 的整体 verdict 继续保持 `NOT_RUN`；本报告中的局部通过不能被提升为整卡 VERIFIED。

## 5. 下一步唯一外部依赖

请将 Android 真机通过 USB 连接到这台 Windows 电脑，并在手机上允许 USB 调试。连接后先确认：

```powershell
D:\workspace\claudecode-test\testplat-auto\vendor\mobile_auto\tools\adb.exe devices -l
```

预期设备状态为 `device`，不是 `unauthorized` 或 `offline`。随后才能执行设备同步、只读构建身份核对和 readiness 检查。若设备上安装的 `com.sinosoft.trainapp` 版本不是 1.9.77，应先按实际安装版本重新登记构建，不得直接确认当前基准。
