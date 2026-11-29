# vendor 集成与适配（vendor-integration.md）

> 配套：`docs/plan/development-plan.md` §5、`docs/plan-input/mobile-auto-capability.md`（536 行）、`docs/plan-input/mobile-perf-capability.md`（345 行）。
> 硬规则：**两个源仓库永不写入**；`vendor/**` 只由 `vendor_sync.py` 整体覆盖；平台改造集中在 `server/app/integrations/` 与 `server/runner_pkg/`。

## 1. 复制清单（精确）

权威来源是 `scripts/vendor_sync.py` 的 `SOURCES[*]["include"]`；下表为与之逐项对齐的实测结果（数字取自当前 `VENDOR.lock.json`）。

| # | 源（只读） | 目标 | 文件数 / 大小 | 理由 |
| --- | --- | --- | --- | --- |
| 1 | `moblie-auto/src/mobile_auto/**` | `vendor/mobile_auto/src/mobile_auto/**` | 46 / 3.71 MiB | UI 自动化本体 |
| 2 | `moblie-auto/tools/adb/**` | `vendor/mobile_auto/tools/adb/**` | 5 / 9.16 MiB | `find_adb_binary()` 优先此路径（`backend.py:46-60`），不依赖宿主 PATH |
| 3 | `moblie-auto/tests/{unit,contract,integration,fixtures}/**` | 同名 | 75 / 1.86 MiB | 回归基线 |
| 4 | `moblie-auto/docs/{integration.md,validation.md}` | `vendor/mobile_auto/docs/` | 2 / 0.07 MiB | 契约说明留档 |
| 5 | `moblie-auto/{pyproject.toml,requirements-lock.txt,GLOSSARY.md,README.md}` | `vendor/mobile_auto/` | 4 / 0.02 MiB | 可编辑安装 + pytest11 入口 + 术语与使用说明 |
| 6 | `moblie-xn/src/mobile_perf/**` | `vendor/mobile_perf/src/mobile_perf/**` | 27 / 1.40 MiB | 性能采集本体 |
| 7 | `moblie-xn/tests/{unit,contract,fixtures}/**` + `tests/conftest.py` | 同名 | 53 / 0.65 MiB | 回归基线（上游无 `tests/integration`） |
| 8 | `moblie-xn/dist/solopi/**` | `vendor/mobile_perf/dist/solopi/**` | 1 / 7.62 MiB | SoloPi debug apk（部署前置，上游未入库，见 §5.1 P3） |
| 9 | `moblie-xn/SoloPi/platform-tools/**` | `vendor/mobile_perf/SoloPi/platform-tools/**` | 14 / 16.72 MiB | `mobile_perf/adb.py` 的 `BUNDLED_ADB_REL_PATH` 指向此处的 `adb.exe` |
| 10 | `moblie-xn/SoloPi/solopi-skill/scripts/harness/**` | 同名 | 126 / 1.56 MiB | `mobile_perf/solo.py` 的 `HARNESS_ENTRY_REL_PATH` 指向此处的 harness 入口 |
| 11 | `moblie-xn/{pyproject.toml,README.md}` | `vendor/mobile_perf/` | 2 / 0.01 MiB | 同上 |

**不复制**：`tests/device/**`（moblie-auto 7.1MB / moblie-xn 60K）、SoloPi 源码（56MB）、`runs/`、`docs/`、`docs/snapshots/`（3.6MB）、`solopi-master.tar.gz`（17.8MB）、`__pycache__`、`.git`、`.venv`。

合计 **355 文件 / 42.8 MiB**（mobile_auto 132 / 14.82 MiB，mobile_perf 223 / 27.95 MiB），全部入 git（apk 与 adb 二进制换取可复现）。其中二进制占大头：`platform-tools` 16.72 MiB、`dist/solopi` 7.62 MiB、`tools/adb` 9.16 MiB。

> 边界：vendor 只收「运行必需的代码 + 回归基线 + 少量契约说明」，且两个包的清单**并不对称**：
> - `mobile_auto` 收 `GLOSSARY.md` 与 `docs/{integration.md,validation.md}`（上表第 4、5 项），其 README 没有相对链接，故无死链。
> - `mobile_perf` **不收** `GLOSSARY.md`，也不收 `docs/`（含 `docs/adr/`），只收 `README.md` 与 `pyproject.toml`。因此 vendor 内 `mobile_perf/README.md` 的 6 条相对文档链接全部是死链——这是既定的取舍，理由见 §5.1。

## 2. `VENDOR.lock.json` 与 `vendor_sync.py`

```json
{
  "schema_version": 1,
  "note": "由 scripts/vendor_sync.py sync 生成；vendor/** 只读，禁止手工编辑",
  "sources": {
    "mobile_perf": {
      "root": "D:\\workspace\\claudecode-test\\moblie-xn",
      "target": "mobile_perf",
      "git_head": "<同步时源仓库 HEAD>",
      "files": 223, "bytes": 29310553,
      "include": ["src/mobile_perf", "dist/solopi", "…"]
    }
  },
  "files": { "mobile_perf/README.md": { "sha256": "…", "size": 9316 } }
}
```

| 命令 | 行为 | 退出码 |
| --- | --- | --- |
| `sync [包名]` | 按清单从源**工作区**复制，重建锁文件；需 `TESTDOCK_MOBILE_*_SOURCE` | 0 |
| `check` | 只读校验：每文件存在且 sha256 匹配、无多余文件；不需要源目录 | 0 一致 / 1 不一致（打印差异） |
| `list` | 打印锁文件摘要（文件数、字节数、`git_head`、include 清单） | 0 |

CI 与发布门禁：`check` 必须绿。任何手工改 `vendor/**` 都会被它抓出来。

**`git_head` 的语义（重要）**：它记录的是**同步那一刻源仓库的 HEAD**，而文件取自源**工作区**。因此源工作区里尚未提交的改动会以"内容与 `git_head` 不一致"的形式进入快照——这是工具的正常行为，不是损坏。逐文件的可信度只由 `sha256` 保证；`git_head` 只标识批次。已知的此类偏离见 §5.1。

`sync` 是**整包**操作：它会按 include 清单覆盖该包的全部文件，没有单文件粒度。因此"只回退某个文件"不能靠 `sync` 完成，只能先让源工作区处于目标状态再同步，或整包接受。

## 3. 可编辑安装与环境注入

```bash
# CI 与宿主验收用这条（[image]/[viewer] 两个 extra 缺装会在收集期 ModuleNotFoundError）
python -m pip install -e "./vendor/mobile_auto[image,viewer]" -e ./vendor/mobile_perf
```

| 注入项 | 值 | 原因 |
| --- | --- | --- |
| `TMP` / `TEMP` / `TMPDIR` | `.runtime/tmp` | 受限账户下 `%TEMP%` 可能不可写（实测 `WinError 5`）；`server/app/config.py:101` 的 `tmp_dir` 与 `run_vendor_tests.sh:49` 均指向此处 |
| `HOME` / `USERPROFILE` | `.runtime/tmp`（与 `TMP` 同目录） | vendor 租约默认目录 `~/.mobile-auto/leases`（`lease.py:27`）收敛进仓库 |
| `PYTHONPATH` | `server/runner_pkg` → `vendor/mobile_auto/src` → `vendor/mobile_perf/src` | `runner_pkg` 必须在最前，`python -m testdock_runner` 靠它解析；故意不继承宿主 `PYTHONPATH`（`spawn.py:build_env`） |
| `PYTHONIOENCODING` | `utf-8` | 中文日志/路径 |
| `NO_PROXY` | `127.0.0.1,localhost` | 反代与心跳不被代理拦截 |

## 4. 四个适配层文件

### 4.1 `server/app/integrations/mobile_auto.py`

```python
def build_config(*, artifacts_dir: Path, serial: str, package: str) -> MobileConfig:
    # screenshot_source='u2'：全分辨率取证（scrcpy 流分辨率会缩到 max_size=1080）
    # injection_source='auto'，wait_timeout=10.0，poll_interval=0.5
def open_session(cfg: MobileConfig, *, lease_factory) -> DeviceSession: ...
async def with_adapter(session, fn) -> T: ...
```

要点：`DeviceSession(config=cfg, lease_factory=lease_factory)`；`start()` 前必须已持有平台租约（顺序见 §4.4）。

### 4.2 `server/app/integrations/mobile_perf.py`

```python
def build_kit(*, serial: str, runs_dir: Path, adb_path: Path, gate) -> PerfKit:
def metrics_from_report(report: dict) -> list[MetricRow]:
    # 26 键字典：metrics.column_to_metric 翻译；value=NULL 时必带 missing_reason
def verdict_from_judge(report: dict, spec: JudgeSpec) -> VerdictOut:
    # 直接调 judge.judge；not_tested 的中文原因 -> reason_code + reason_text
def normalize_profile(device_profile: str) -> str:
    # 'Android 14 / 1440x3120 / Pixel 7 Pro' -> 'android14|1440x3120|pixel7pro'
```

`normalize_profile` 是 R4 风险的唯一解：vendor 判定只比 `deviceProfile` 字符串，不规范化就会恒 `not_tested`。平台在写 `resource_profiles.profile_key` 与读 vendor `report.deviceProfile` 时都过它，并覆盖 6 种脏写法单测。

### 4.3 `server/app/integrations/viewer_proxy.py`

vendor viewer 三重硬限制（`viewer/app.py:1485,1490`、`server.py:69`）：Host/Origin 只认 `127.0.0.1|localhost|::1`、只 bind 回环、无鉴权。代理方案：

```
浏览器 -> api /api/v1/debug/{sid}/**  -> httpx / websockets -> 127.0.0.1:<vendor_port>/**
                 | 平台校验 debug_session 存活与归属
                 转发时改写 Host: 127.0.0.1:<vendor_port>
                 转发时改写 Origin: http://127.0.0.1:<vendor_port>
```

| 项 | 处理 |
| --- | --- |
| 路径白名单 | `/api/v1/{devices,status,snapshots,templates,control,input,locators,preview,evidence}`；其余 404 |
| WS 帧 | 双向原样转发（text 与 bytes 都支持），不做 JSON 解析 |
| 关闭码 | 透传 vendor 4403/4404/4429，平台侧新增 4410（会话已关闭） |
| 超时 | HTTP 30s；WS 无空闲超时（由会话生命周期控制） |
| 失败隔离 | vendor 进程死 → `debug_sessions.state=lost` + 释放租约 + WS close(1011) |
| 备选（R3） | WS 代理不稳时改 `iframe` 直连 `127.0.0.1:<port>`，代价是失去统一鉴权（仅回环可接受） |

### 4.4 `server/app/integrations/leases.py`（双锁顺序，最容易写错）

```python
class PlatformGate(mobile_perf.gate.DeviceGate):
    def borrow(self, serial, *, purpose='', timeout_s=10.0):
        # 1) 先校验平台 token 仍归本 run（GET /internal/runs/{id}/fence），失配 -> FenceMismatch
        # 2) 再取 vendor 本机锁 FileLockGate().borrow(serial)，失败 -> GateBusyError
        # 3) 两者都拿到才 yield；退出时先放 vendor 锁，再由 api 释放 DB 租约（顺序不可反）
```

| 场景 | 结果 |
| --- | --- |
| fence 失配（进入时） | `errored`，outcome NULL，不碰设备 |
| vendor 锁被占（别的账号/残留进程） | `errored`，`error_code=local_lease_busy`，DB 租约释放 |
| 执行中 fence 失配（租约被回收） | 立即停设备操作、结果丢弃、`errored` |
| runner 崩溃 | reconciler 60s 后释放 DB 租约；vendor 锁随进程死自动放 |
| api 重启 | 旧 token 失效；在跑 runner 心跳 401 → 自行收尾退出 |

## 5. 已知缺陷登记（vendor 缺口 → 平台对策）

| # | vendor 缺口 | 平台对策 | 期 |
| --- | --- | --- | --- |
| V1 | 租约仅 Windows `msvcrt`，非 Windows 抛 `DeviceUnavailable`（`lease.py:72`） | DB 租约权威；容器化时注入 `PortableLease`（fcntl），不改 vendor（`lease_factory` 已支持） | 三期 |
| V2 | `mobile_perf.gate` 非 Windows 完全 passthrough（`gate.py:140`） | PlatformGate 提供真实互斥 | 首期（DB） |
| V3 | `collect` 数分钟窗口内不持锁（每条命令各借一次） | run 全程持平台租约，vendor 锁只作命令级兜底 | 首期 |
| V4 | 性能实时指标推送缺失（`cli.py:366` 仅返回 2） | 只推阶段进度，不推指标值；UI 明确提示采集中、完成后出曲线 | 首期 |
| V5 | `mark()` 无回调 | 不从 vendor 打标；需要时平台自行记 run_events | 二期 |
| V6 | `report.html` 里 marks 不画曲线（`report.py:642`） | 平台按 `marks[].elapsedS` 在趋势图打竖线 | 首期 |
| V7 | `artifacts` 是采集机绝对路径 | 归档改写为根相对 URI（`runs/<run_id>/...`） | 首期 |
| V8 | `report.json schemaVersion=1` 无迁移 | 归档记 schemaVersion，导入按版本分支；未知版本拒绝 | 首期 |
| V9 | `mobile_auto` 无 `extract_list` | 用 `find_elements()`（要求无序号）+ `dump_ui` 兜底 | 首期 |
| V10 | viewer 快照纯内存（重启即失） | 冻结快照立即落 `artifacts` 才持久 | 首期 |
| V11 | viewer 无鉴权/仅回环 | 平台反代 + 会话校验（§4.3） | 首期 |
| V12 | `--mobile-config` 只由 `tests/device/conftest.py` 提供，插件不注册 | runner 生成临时 `conftest.py` 提供该选项 | 首期 |

### 5.1 快照与 `git_head` 的已知偏离（溯源登记）

锁文件的 `git_head` 是批次标识，不等于"快照逐字节等于该提交"。下表登记所有已知偏离。注意 `check` 只校验 `sha256` 与磁盘是否一致，**不会**发现这类偏离，也不会因此报错。

| # | 文件 | 锁内 `sha256` | 实际来源 | 原因 | 处置 |
| --- | --- | --- | --- | --- | --- |
| P1 | `mobile_perf/tests/unit/test_kit.py` | `f48108ad…`（50406 B） | `9b7159a` 版本 + 平台提交 `3853378` 的 `_recent_run_id()` 修法 | 上游用例把 `host_run_id` 写死为 `run-20261025-100000-abcd`，`collector.enforce_retention` 按 run 目录名时间戳判 30 天过期，2026-11-29 起在 CI 写入 `report.json` 时 `FileNotFoundError`（CI run 46225579207 实证）。修法取自上游工作区未提交改动。 | **有意保留**，勿回退；上游提交该修法后可随整包升级自然收敛 |
| P2 | `mobile_perf/README.md` | `6764298f…`（9316 B） | 内容等于上游 `a9efec3:README.md`，但按 CRLF 落盘 | 见下方说明 | **有意保留**，见下方理由 |
| P3 | `mobile_perf/dist/solopi/SoloPi-selfbuild-debug.apk` | `17e73fba…`（7990796 B） | 任何上游提交中都查不到 | 上游 `.gitignore:21` 忽略 `dist/`，APK 只在构建机本地存在 | 只记录。`sha256` 可校验"与当时构建产物一致"，但无法从 git 反查构建来源；需要可追溯时须改由 CI 产出并留存构建日志 |
| P4 | `mobile_auto/GLOSSARY.md` | `515103fb…`（5182 B） | 上游工作区文件，未入库 | 上游 `.gitignore:38` 忽略 `/GLOSSARY.md` | 只记录。与 P3 同类：内容可校验，来源不可反查 |

**P2 的来龙去脉（`mobile_perf/README.md`）**

- 快照里的 README 是 2026-11-07 17:57 的提交 `14126b9` 带入的，其字节与上游 `a9efec3:README.md` 的 **LF 版**完全相同（`b7c0db98…`，9188 B）。
- 上游 `a9efec3` 的提交时间是 2026-11-10，**晚于**该次同步。因此准确说法是：平台当时抓取了上游**工作区里尚未提交**的 README，上游三天后才把它提交。快照并非"从更晚的提交同步"。
- 2026-11-14 `c8a7438` 把 vendor 快照按原始字节（CRLF）重新入库，锁内 `sha256` 随之变为 `6764298f…`。该提交对 README 只改换行符，内容未变。
- **不把 README 回退到 `9b7159a` 的理由**（三条，任一都足够）：
  1. **回退不可执行**：`sync` 从源**工作区**整包复制，而上游工作区当前已推进到 `a01ca04` 等价内容（26 个文件有差异）。要只拿到 `9b7159a` 的 README，只能写源仓库（违反"源仓库永不写入"硬规则）或构造合成源（会让锁里的 `git_head` 变成非真实值，溯源反而更差）。
  2. **死链论证不成立**：`mobile_perf` 只收 `README.md` 与 `pyproject.toml`，不收 `docs/`（含 `docs/adr/`）与 `GLOSSARY.md`。`9b7159a` 版 README 本身已有 5 条此类死链，`a9efec3` 版是 6 条——回退只是从 6 条减到 5 条，不解决死链问题。
  3. **内容对使用者有效且与代码相符**：`a9efec3` 新增的两处内容（`report` 增加 `network.har` 摘要、抓包验收步骤）对应的能力在快照代码里**都已存在**——`--capture-har*` 等 CLI 开关在 `9b7159a` 的 `cli.py` 里即有，`report.py` 的 `_har_rows_html()` 与 `network/app.har` 链接也在 `9b7159a` 就存在。回退会删掉对快照已有能力的正确描述。
- **不把 `docs/` 加入 include 的理由**：按 `sync` 的实际口径（源**工作区**，不是 git 索引）统计，`docs/` 有 **13 个文件 / 104.3 KB**，其中 **4 个中文文件名**：`嵌入指南.md`、`设计方案-App性能测试组件.md`、`设计方案-M6-GPU与弱网.md`、`项目优化任务书-2026-11-15.md`（最后一个在上游是**未跟踪**状态，但 `sync` 照样会抓）。若按 git 已跟踪口径则是 12 个文件 / 81.9 KB / 3 个中文名——两个口径的差值正是这类"工作区里存在但未提交"的文件，也是 §5.1 记录的偏离来源之一。
  加入后会额外带入设计文档与 ADR 全文，与 vendor 只收"运行必需的代码 + 回归基线 + 契约说明"的既定边界不符（§1），且中文路径在不同平台/CI 上的编码处理已有先例风险。仅为消解 README 的 6 条相对链接而扩大 include 面不划算。README 里的死链按"上游文档，需在上游仓库查看"理解即可。

> 维护约定：新增或消除上述任一条偏离时，同步更新本表并在提交信息里写明文件与原因。`check` 不会替我们发现这类偏离——它只保证"锁与磁盘一致"。

## 6. 许可与合规

| 组件 | 许可 | 结论 |
| --- | --- | --- |
| `mobile_auto` / `mobile_perf` 源码 | 内部项目许可 | 内部复制，保留源许可文件 |
| `uiautomator2` / `adbutils` / `Pillow` | 开源（MIT / Apache / HPND） | 作为依赖安装，不复制源码 |
| SoloPi APK（`com.alipay.hulu`） | 按上游许可 | 仅内部测试机安装，不再分发；来源与版本记入 lock |
| wetest scrcpy-server / libjpeg-turbo | **待确认** | 内部使用；若需对外分发改用 vendor 内置 `scrcpy-server-upstream.jar` |
| platform-tools（adb） | Apache-2.0 | 随包复制合规 |

## 7. 升级 vendor 流程（四步，前三步必须全绿）

1. **看清变化**：脚本没有 `--diff` 子命令，用 `git -C <源仓库> diff --stat <锁内 git_head>..HEAD -- <include 路径>` 与 `git -C <源仓库> status --short` 自行比对。后者尤其重要——`sync` 取的是**工作区**，未提交改动也会进来（见 §5.1）。
2. **同步**：`TESTDOCK_MOBILE_PERF_SOURCE=<源目录> python scripts/vendor_sync.py sync mobile_perf`（`mobile_auto` 同理）。`sync` 是整包覆盖，没有单文件粒度；源移除文件时会拒绝执行并要求显式批准清理。
3. **验证**：`python scripts/vendor_sync.py check` → 宿主跑 `run_vendor_tests.sh`（两包 unit+contract 全绿）→ `pytest server/tests -m integration`（适配层签名漂移检测）→ 端到端抽测（UI 1 套件 + 性能 1 采集）。
4. **登记偏离**：若本次同步带入了源工作区未提交的改动，或产生新的不可溯源文件，更新 §5.1 表格。

任一步红：git revert `vendor/**` 与 lock，记录不兼容点。

## 8. 集成验收

1. `python scripts/vendor_sync.py check` 绿（含 CI；同时跑 `scripts/test_vendor_sync_check.py`）。
2. `bash scripts/run_vendor_tests.sh` 宿主 100% 通过，日志中 `TMP` 指向 `.runtime/tmp`。沙箱内改用 `pathonly` 模式（不安装，走 `PYTHONPATH`）。
3. `python -c "import mobile_auto, mobile_perf; print(mobile_auto.__version__)"` 可用。
4. 干净环境（PATH 无 adb）下 runner 仍能找到 adb（走 `vendor/mobile_auto/tools/adb/adb.exe`）。
5. 平台起的 debug 会话能经反代拿到 vendor 快照与预览帧。
6. `PlatformGate` 五条异常路径单测全绿。