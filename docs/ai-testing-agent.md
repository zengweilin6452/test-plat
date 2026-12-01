# 用一句需求验证 TestDock 项目创建

输入中文或英文需求，Agent 会读取 FM-002 功能卡和已确认的 AC-03 规格，生成场景，再用 Playwright 操作真实网页。当前可以验证新项目创建、刷新后保留，以及重复编码被拒且原项目不被覆盖。只要求验证重复编码时，场景会先创建自己的原项目。

## 首次准备

在仓库根目录打开 PowerShell。需要 Python 3.12、Node.js、可用的 Codex CLI 登录，以及 Chromium。实际验收使用 Codex CLI 0.172.0。规划器调用独立的只读 Codex 会话，使用默认认证，不加载个人配置或 MCP。需求、功能卡、规格摘录和动作说明会传给模型。

```powershell
python -m pip install -e "server[dev,ai-testing]"
python -m playwright install chromium
npm ci --prefix web
codex login status
```

## 在临时数据库上运行成功和失败路径

已有便携 PostgreSQL 的安装可直接执行下面的命令。首次安装按仓库 README 的「便携 PostgreSQL」准备二进制。验收复用后端测试夹具创建进程私有的临时 PostgreSQL，运行迁移，构建当前 Web，启动实际 API，并调用和下面相同的 Agent 入口。结束后关闭本次服务、清理临时数据库。若为其他测试设置过 `TESTDOCK_TEST_DATABASE_URL`，先在本 PowerShell 窗口移除该覆盖项。

```powershell
python -m pytest -q -s server/tests/acceptance_ai_testing.py
```

终端会打印报告路径，默认位于 `.runtime/ai-testing/<运行编号>/report.md`。验收会检查两条路径实际发出的 POST、刷新和冲突后的身份核对、PNG 文件和 Trace 中的页面快照。

## 输入自己的需求

把示例地址换成专用测试实例的 Web 根地址。该实例需通过 Web 端口代理 `/api/v1`，且健康接口能返回被测提交。每个场景会创建一个唯一编码的项目，针对自己启动的长期测试库运行时，这些项目保留在库中。

```powershell
python -m scripts.ai_testing "创建一个项目，刷新后仍能看到它；再次使用相同编码应提示冲突并保留原名称。" --base-url http://127.0.0.1:5174
```

运行默认核对当前仓库 HEAD。测试其他已知构建时可传入 `--revision <提交号>`。`--output <新目录>` 可以指定证据位置。程序启动浏览器前会检查计划中的动作、顺序、验证范围和断言，遇到归档、应用管理等尚未接入的要求会生成规划报告并返回退出码 2。

## 阅读结果

打开 `report.md` 查看版本、环境、预期和实测结果。`plan.json` 记录需求如何对应到可执行步骤，`result.json` 记录每一步的实际状态。每个已执行场景都有独立的截图、逐步日志和 Trace。可以在本机打开 Trace：

```powershell
python -m playwright show-trace <运行目录>/scenario-001/trace.zip
```

| 报告结论 | 判定依据 |
|---|---|
| VERIFIED | 页面操作、公开 API 回读和所需证据均已完成。预期的重复提交得到冲突响应和页面提示，也算场景通过。 |
| FAILED · 潜在产品缺陷 | 已观察到与规格矛盾的业务结果，例如已存在的编码被再次成功创建。 |
| INCONCLUSIVE · 测试脚本错误或证据不足 | 步骤或定位器有明确错误，或页面现象不足以归因。报告保留失败步骤与现场。 |
| BLOCKED | 环境前置条件不满足，例如浏览器缺失、数据库不健康、服务版本不符。规划阶段的范围缺口单独记录。 |

完整执行通过返回 0，执行失败或无法判定返回 1。Trace 包含隔离实例的页面快照和网络内容，日常运行默认仅写本地目录。

## 现状检查与选型

2026-12-01，Windows 11 x64、Python 3.12.10、Chromium 156 在版本 `f930370` 上完成了两条路径。公开 API 回读和 Trace 对应上了三次浏览器提交：成功路径返回 201，冲突路径先返回 201，再返回 409 且指向同一个项目 ID。冲突截图下方仍能看到前一次创建的短暂成功提示，上方错误条、第二次 POST 和回读结果记录了本次拒绝。临时库已由夹具回收。[验收报告、截图、日志与 Trace](acceptance/ai-testing-20261201/report.md)

另以受控输入检查归因：为应成功的创建提供相反的 HTTP 结果，得到 FAILED；提供未知动作，得到脚本错误和 INCONCLUSIVE；提供错误的服务提交或缺失的 Playwright 依赖，得到环境阻断。输入「创建项目，然后归档」得到范围缺口，实际执行零个场景。

2026-12-01 的基线为 `master@e09a9a9`。工作区已有 19 张尚未纳入 Git 的功能卡，结构检查通过。Verification Skill 定义了独立验收依据、证据要求和结论分类。FM-002 已有可执行的产品规格。历史 Windows 验收使用 Edge/CDP，11 月 30 日的项目创建记录覆盖 API 和页面渲染。Web 包没有声明 Playwright，本机已有可运行的 Python Playwright。

这次补齐了从自然语言需求、功能卡和规格到可执行计划的入口，以及浏览器提交、独立回读和报告之间的关联。Android 调度和设备运行仍沿用原架构。本次验收范围是 TestDock 自身的 Web 项目管理流程。
