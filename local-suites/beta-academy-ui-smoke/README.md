# Beta Academy UI Smoke Suite

- 应用：beta_academy
- Android package：com.sinosoft.trainapp
- 真机基线：749622c9 / Xiaomi 2206123SC / Android 14 / 1080x2400
- 当前已验证构建：1.9.77-20261020（versionCode 416）
- Suite ID：8b6b4a9c-a28b-4829-8648-1f302b8ae4bf
- 固定套件版本：V1 / bc158231-9c07-4f20-8786-09ca44599670
- 保存任务：Beta Academy UI Smoke / 9a09203d-b5bb-40f7-8127-b361d99a6e29
- 首次真机通过记录：RUN-1038 / 02fa3cf3-a6e6-4437-9169-cd5deabb2b57

## 覆盖范围

只保留一个真实端到端 smoke case：

1. 通过 MobileAdapter / DeviceSession 冷启动应用。
2. 检查首页 Search 与 language 两个 accessibility 锚点。
3. 点击底部「我的」，检查「学习时长」。
4. 点击「首页」返回，并再次检查 Search。

选择器复用 .scratch/first-release-closure/beta-academy-suite/flows.py 中已有真机验证锚点。应用使用 Compose，优先 accessibility description；底部导航与「学习时长」沿用此前验证过的文本锚点。

## 前置条件

- 目标 Android 真机通过 ADB 在线，且 TestDock 资源处于可分配状态。
- 对应版本的应用已安装。
- 应用会话有效并能直接进入首页。若冷启动落到登录页，用例明确失败；需人工登录后重跑，不会自动处理账号、密码或验证码。
- TestDock runner 会注入 --mobile-config（设备序列号、包名、Activity、产物目录）；本套件不保存任何凭据。

## 版本更新门禁

**每次 beta_academy 发布新的 Android 构建版本，都复用上面的保存任务执行一次本 Smoke。** 不新建第二套测试、不复制任务、不扩充用例。

### 新版本执行步骤

1. **安装待验收版本**：将新 APK 安装到基线真机 `749622c9`，确认应用能启动；如会话过期，人工完成登录。
2. **登记新构建并确认安装身份**：
   - 在 TestDock「任务中心」打开「新建配置草稿」，选择应用 `beta_academy`、Android、UI 和基线真机。
   - 展开「登记构建 / 核对安装身份」。
   - `业务版本`填写 APK 的 versionName；`构建号`填写唯一的 CI build number 或 versionCode。一个 build_key 只对应一个构建身份，不要复用旧构建号登记不同版本。
   - 点击「登记构建」，再点击「读取设备安装身份」。确认包名为 `com.sinosoft.trainapp`、versionName 与登记值一致；首次登记该构建时，核对通过后点击「确认以上身份并固定基准」，固定该构建自己的 versionCode。
   - 这里只需要完成构建登记与身份确认；**不要提交这个临时新建配置**，关闭向导即可。
3. **更新保存任务的构建绑定**：
   - 在「常用配置」打开已有任务 `Beta Academy UI Smoke`。
   - 在「绑定构建与套件版本」中选择刚登记的新构建，点击「保存绑定」。
   - 保持 Suite V1、环境、设备和用例不变。保存会追加一条任务修订，不会覆盖历史修订。
4. **执行门禁**：点击「运行测试」，等待 Run 完成并查看运行报告。平台会在正式执行前复核该构建在真机上的包名、versionName、versionCode；身份不匹配时应阻断执行，不要绕过。

### 通过标准

以下条件必须同时满足，才记为该版本 Smoke 通过：

- Run `state=completed` 且 `outcome=passed`。
- JUnit：`tests=1`、`failures=0`、`errors=0`、`skipped=0`。
- 运行来自真实 Runner（`fake=false` / 报告 `mode=live`），不是导入或模拟结果。
- 运行前构建身份复核通过。
- 执行结束后设备租约已释放，设备回到 `ready`。

登录失效、设备离线、身份不匹配、测试失败、异常或未判定都不能记为通过；先处理对应问题，再重跑。

### 当前基线记录

- Build：`1.9.77-20261020` / build_key `416` / build ID `c57d062a-8dd0-474a-9290-db98f740a6c8`
- Saved Task：`9a09203d-b5bb-40f7-8127-b361d99a6e29`
- Suite Version：`bc158231-9c07-4f20-8786-09ca44599670`
- Baseline Run：`RUN-1038`，1 passed，0 failed，0 skipped，耗时约 9 秒
- 完整真机记录：`.runtime/ui-smoke-bootstrap/real-device-run-1038.md`

## 自动化边界与证据口径

- 当前这是**人工触发的版本验收门禁**：TestDock 已支持构建登记、身份核对、保存任务绑定和真实执行；当前没有把它接入 CI/CD 发布流水线，也不会自动阻断部署。后续如需自动触发，需另行接入 CI webhook。
- 身份核对只读取设备上已安装应用的包名、versionName、versionCode。登记时填写的 APK SHA-256 是声明值，当前不验证 APK 文件字节摘要。
- 本 Smoke 只验证冷启动、首页关键元素和一次页面导航，不代表完整功能回归。

## 执行

由 TestDock 登记该目录为可信 UI suite source，绑定 com.sinosoft.trainapp 应用和可用设备后执行。也可在具备 mobile_auto 与 pytest 依赖的宿主环境中运行：

~~~powershell
python -m pytest -p mobile_auto.evidence.pytest_plugin --mobile-evidence --mobile-devices 749622c9 --mobile-config <TestDock生成的mobile-config.toml> -o addopts= test_ui_smoke.py
~~~

本套件不修改业务数据，不安装/卸载 APK，不触碰购买、收藏或学习等有副作用操作。
