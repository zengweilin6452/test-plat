"""Execute an adapter plan and retain evidence, without upgrading uncertainty to a defect."""

from __future__ import annotations

import json
import os
import platform
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_SECRET = re.compile(r"password|passwd|secret|token|authorization|cookie|api.?key", re.IGNORECASE)
_LABELS = {
    "passed": "通过",
    "potential_product_defect": "潜在产品缺陷",
    "script_error": "测试脚本错误",
    "environment_error": "环境或网络错误",
    "inconclusive": "证据不足，无法判断",
}
_VERDICTS = {
    "passed": "VERIFIED",
    "potential_product_defect": "FAILED",
    "script_error": "INCONCLUSIVE",
    "environment_error": "BLOCKED",
    "inconclusive": "INCONCLUSIVE",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(value):
    """Redact structured credentials and common credential text in adapter messages."""
    if isinstance(value, dict):
        return {str(k): "[REDACTED]" if _SECRET.search(str(k)) else _clean(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_clean(v) for v in value]
    if isinstance(value, str):
        value = re.sub(r"(?i)(bearer\s+)[\w.\-]+", r"\1[REDACTED]", value)
        return re.sub(
            r"""(?i)((?:password|passwd|secret|token|authorization|cookie|api[_-]?key)["']?\s*[:=]\s*["']?)[^\s,"'&}]+""",
            r"\1[REDACTED]",
            value,
        )
    return value


def _url(value: str) -> str:
    parts = urlsplit(value)
    host = parts.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    if parts.port:
        host += f":{parts.port}"
    query = urlencode([(k, "[REDACTED]" if _SECRET.search(k) else v) for k, v in parse_qsl(parts.query)])
    return urlunsplit((parts.scheme, host, parts.path, query, ""))


def _write_json(path: Path, value) -> None:
    path.write_text(json.dumps(_clean(value), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _assertion(step: dict) -> bool:
    action = step.get("action", "")
    return (
        isinstance(action, str) and action.startswith(("assert", "expect", "verify", "check", "observe_"))
    ) or step.get("assertion") is True


def _validate(plan: dict, base_url: str) -> None:
    if not isinstance(plan, dict):
        raise TypeError("计划必须为 JSON 对象")
    for key in ("requirement", "feature_id", "scope", "oracle"):
        if not plan.get(key):
            raise ValueError(f"计划缺少 {key}")
    scenarios = plan.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("计划必须包含至少一个场景")
    ids = set()
    for scenario in scenarios:
        if not isinstance(scenario, dict) or not all(scenario.get(k) for k in ("id", "title", "expected")):
            raise ValueError("每个场景必须包含 id、title 和 expected")
        scenario_id = str(scenario["id"])
        if scenario_id in ids:
            raise ValueError(f"场景 ID 重复：{scenario_id}")
        ids.add(scenario_id)
        if not isinstance(scenario.get("steps"), list) or not scenario["steps"]:
            raise ValueError(f"场景 {scenario_id} 没有执行步骤")
        for step in scenario["steps"]:
            if not isinstance(step, dict) or not isinstance(step.get("action"), str) or not step["action"]:
                raise ValueError(f"场景 {scenario_id} 包含无效 action")
    url = urlsplit(base_url)
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
        raise ValueError("base_url 必须是无内嵌凭据的 HTTP(S) 地址")


def _report(output: Path, result: dict) -> None:
    result["verdict"] = _VERDICTS[result["status"]]
    for scenario in result["scenarios"]:
        scenario["verdict"] = _VERDICTS[scenario["status"]]
    _write_json(output / "result.json", result)
    oracle = str(result.get("oracle", ""))
    oracle_path = Path(__file__).resolve().parents[2] / oracle.split(" §", 1)[0]
    oracle_reference = oracle
    if oracle_path.is_file():
        try:
            target = Path(os.path.relpath(oracle_path, output)).as_posix()
        except ValueError:  # Windows 输出目录可位于另一盘符。
            target = oracle_path.as_uri()
        oracle_reference = f"[{oracle}](<{target}>)"
    lines = [
        "# AI 测试执行报告",
        "",
        f"结论：**{result['verdict']} / {_LABELS[result['status']]}**",
        "",
        f"需求：{result.get('requirement', '')}",
        "",
        f"范围：{result.get('scope', '')}",
        "",
        f"独立验收依据：{oracle_reference}",
        "",
        "[执行计划](plan.json) · [结构化结果](result.json)",
        "",
        f"版本：`{result['revision']}`",
        "",
        f"开始：{result['started_at']}；结束：{result['finished_at']}",
        "",
        (
            f"环境：{result['environment']['os']}，Python {result['environment']['python']}，"
            f"浏览器 {result['environment'].get('browser', '未启动')}"
        ),
        "",
        f"目标：{result['base_url']}",
        "",
        f"原因：{result['reason']}",
        "",
    ]
    if result.get("preflight"):
        health = result["preflight"]
        lines += [
            "## 环境预检查",
            "",
            (
                f"HTTP：{health.get('http_status', '未收到响应')}；"
                f"status：{health.get('status', '未知')}；db：{health.get('db', '未知')}；"
                f"commit：{health.get('commit', '未知')}"
            ),
            "",
            "[预检查证据](preflight.json)",
            "",
        ]
    for scenario in result["scenarios"]:
        lines += [
            f"## {scenario['id']}：{scenario['title']}",
            "",
            f"结论：{_LABELS[scenario['status']]}。{scenario['reason']}",
            "",
            f"预期：{scenario['expected']}",
            "",
            f"已完成步骤：{scenario['completed_steps']}；已观察断言：{scenario['assertions_observed']}",
            "",
        ]
        for entry in scenario["steps"]:
            if entry.get("observed"):
                lines.append(f"- {entry['observed']}")
            elif entry["status"] == "failed":
                lines.append(f"- 步骤 {entry['index']} `{entry['action']}` 失败：{entry['reason']}")
        lines.append("")
        labels = {"screenshot": "页面截图", "trace": "Playwright Trace", "log": "逐步日志与 HTTP 记录"}
        for name, path in scenario["evidence"].items():
            lines += [f"- [{labels[name]}]({path})"]
        if scenario["evidence"]:
            lines += [""]
        if scenario["evidence_errors"]:
            lines += ["证据采集问题：" + "；".join(scenario["evidence_errors"]), ""]
    (output / "report.md").write_text(_clean("\n".join(lines)), encoding="utf-8")


def run_plan(
    plan: dict,
    *,
    base_url: str,
    output: Path,
    revision: str,
    browser_channel: str | None = None,
) -> int:
    """Return 0 only for fully evidenced passes; all other outcomes return 1."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    result = {
        "schema_version": 1,
        "requirement": plan.get("requirement", "") if isinstance(plan, dict) else "",
        "feature_id": plan.get("feature_id", "") if isinstance(plan, dict) else "",
        "scope": plan.get("scope", "") if isinstance(plan, dict) else "",
        "oracle": plan.get("oracle", "") if isinstance(plan, dict) else "",
        "revision": revision,
        "base_url": _clean(base_url),
        "started_at": _now(),
        "environment": {
            "os": platform.platform(),
            "python": sys.version.split()[0],
            "browser_channel": browser_channel or "chromium",
            "headless": True,
        },
        "status": "inconclusive",
        "reason": "尚未执行",
        "scenarios": [],
    }
    browser = None
    playwright = None
    try:
        if not (output / "plan.json").exists():
            _write_json(output / "plan.json", plan)
        try:
            _validate(plan, base_url)
            result["base_url"] = _url(base_url)
        except (ValueError, TypeError) as exc:
            result.update(status="script_error", reason=str(exc))
            return 1
        try:
            from playwright.sync_api import Error as PlaywrightError
            from playwright.sync_api import TimeoutError as PlaywrightTimeout
            from playwright.sync_api import sync_playwright

            from .errors import (
                EnvironmentError_,
                Inconclusive,
                ProductMismatch,
                ScriptError,
            )
            from .testdock import execute_step
        except (ImportError, SyntaxError) as exc:
            result.update(status="environment_error", reason=f"运行器依赖或适配器不可用：{exc}")
            return 1
        try:
            playwright = sync_playwright().start()
            options = {"headless": True}
            if browser_channel:
                options["channel"] = browser_channel
            browser = playwright.chromium.launch(**options)
            result["environment"]["browser"] = f"Chromium {browser.version}"
        except (PlaywrightError, OSError) as exc:
            result.update(status="environment_error", reason=f"浏览器启动失败：{exc}")
            return 1

        preflight = {
            "url": _url(base_url.rstrip("/") + "/api/v1/health"),
            "time": _now(),
        }
        result["preflight"] = preflight
        health_context = None
        try:
            health_context = browser.new_context()
            health_response = health_context.request.get(preflight["url"], timeout=15000)
            preflight["http_status"] = health_response.status
            try:
                payload = health_response.json()
            except ValueError as exc:
                raise EnvironmentError_("健康检查未返回 JSON，无法验证服务身份") from exc
            if not isinstance(payload, dict):
                raise EnvironmentError_("健康检查返回格式无效，无法验证服务身份")
            preflight.update({key: payload.get(key) for key in ("status", "db", "commit")})
            if health_response.status != 200 or payload.get("status") != "ok" or payload.get("db") != "ok":
                raise EnvironmentError_("健康检查未通过，服务或数据库不可用")
            actual = payload.get("commit")
            if not all(isinstance(v, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", v) for v in (revision, actual)):
                raise EnvironmentError_("健康检查缺少可核对的 Git 版本，无法确认目标身份")
            if not (actual.lower().startswith(revision.lower()) or revision.lower().startswith(actual.lower())):
                raise EnvironmentError_(f"服务版本与测试版本不匹配：期望 {revision}，观察到 {actual}")
            preflight["verified"] = True
        except (EnvironmentError_, PlaywrightError, OSError) as exc:
            preflight.update(verified=False, reason=str(exc))
            result.update(status="environment_error", reason=f"环境预检查阻塞：{exc}")
            return 1
        finally:
            if health_context is not None:
                health_context.close()
            _write_json(output / "preflight.json", preflight)

        for index, scenario in enumerate(plan["scenarios"], 1):
            folder = output / f"scenario-{index:03d}"
            folder.mkdir(exist_ok=True)
            item = {
                "id": str(scenario["id"]),
                "title": scenario["title"],
                "expected": scenario["expected"],
                "started_at": _now(),
                "status": "inconclusive",
                "reason": "尚未执行",
                "completed_steps": 0,
                "assertions_observed": 0,
                "steps": [],
                "evidence": {},
                "evidence_errors": [],
                "http_responses": [],
            }
            result["scenarios"].append(item)
            entries = []
            context = None
            page = None
            tracing = False
            current_step = None
            step_ref = {"index": None}

            def log(message, entries=entries, step_ref=step_ref):
                entries.append(
                    {
                        "time": _now(),
                        "step": step_ref["index"],
                        "message": _clean(str(message)),
                    }
                )

            def response_seen(response, item=item, step_ref=step_ref):
                request = response.request
                if request.resource_type in ("document", "xhr", "fetch"):
                    item["http_responses"].append(
                        {
                            "time": _now(),
                            "step": step_ref["index"],
                            "method": request.method,
                            "url": _url(response.url),
                            "status": response.status,
                        }
                    )

            try:
                context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="zh-CN")
                context.set_default_timeout(10000)
                context.set_default_navigation_timeout(20000)
                context.tracing.start(screenshots=True, snapshots=True, sources=False)
                tracing = True
                page = context.new_page()
                page.on("response", response_seen)
                page.on(
                    "requestfailed",
                    lambda req, log=log: log(f"请求失败：{req.method} {_url(req.url)} {req.failure}"),
                )
                state = {}
                for step_index, step in enumerate(scenario["steps"], 1):
                    current_step = step_index
                    step_ref["index"] = step_index
                    entry = {
                        "index": step_index,
                        "action": step["action"],
                        "started_at": _now(),
                        "status": "running",
                    }
                    item["steps"].append(entry)
                    log(f"执行操作：{step['action']}")
                    try:
                        observed = execute_step(page, step, state, base_url, log)
                        if observed:
                            entry["observed"] = observed
                            log(observed)
                    except Exception as exc:
                        entry.update(status="failed", reason=_clean(str(exc)), finished_at=_now())
                        raise
                    entry.update(status="completed", finished_at=_now())
                    item["completed_steps"] += 1
                    if _assertion(step):
                        item["assertions_observed"] += 1
                    log("操作完成")
                if not item["assertions_observed"]:
                    raise Inconclusive("所有操作已执行，但没有可识别的验收断言，不能判定通过")
                item.update(status="passed", reason="全部步骤和验收断言完成")
            except ScriptError as exc:
                item.update(status="script_error", reason=str(exc))
            except EnvironmentError_ as exc:
                item.update(status="environment_error", reason=str(exc))
            except ProductMismatch as exc:
                if current_step is not None and _assertion(scenario["steps"][current_step - 1]):
                    item["assertions_observed"] += 1
                item.update(status="potential_product_defect", reason=str(exc))
            except Inconclusive as exc:
                item.update(status="inconclusive", reason=str(exc))
            except PlaywrightTimeout as exc:
                item.update(
                    status="environment_error" if current_step is None else "inconclusive",
                    reason=f"浏览器等待超时，不能仅凭超时认定产品缺陷：{exc}",
                )
            except PlaywrightError as exc:
                message = str(exc)
                if current_step is None or "net::ERR_" in message or "closed" in message:
                    status = "environment_error"
                elif any(marker in message.lower() for marker in ("selector", "locator", "strict mode")):
                    status = "script_error"
                else:
                    status = "inconclusive"
                item.update(status=status, reason=f"浏览器操作失败：{message}")
            except Exception as exc:  # noqa: BLE001 - preserve evidence of an adapter bug
                item.update(
                    status="script_error",
                    reason=f"适配器或运行器异常：{type(exc).__name__}: {exc}",
                )
            finally:
                if page is not None:
                    try:
                        page.screenshot(
                            path=str(folder / "screenshot.png"),
                            full_page=True,
                            timeout=10000,
                        )
                        item["evidence"]["screenshot"] = f"{folder.name}/screenshot.png"
                    except (PlaywrightError, OSError) as exc:
                        item["evidence_errors"].append(f"截图失败：{exc}")
                if tracing:
                    try:
                        context.tracing.stop(path=str(folder / "trace.zip"))
                        item["evidence"]["trace"] = f"{folder.name}/trace.zip"
                    except (PlaywrightError, OSError) as exc:
                        item["evidence_errors"].append(f"Trace 保存失败：{exc}")
                if context is not None:
                    try:
                        context.close()
                    except (PlaywrightError, OSError) as exc:
                        item["evidence_errors"].append(f"浏览器上下文关闭失败：{exc}")
                if item["status"] in ("passed", "potential_product_defect") and (
                    item["evidence_errors"] or not {"screenshot", "trace"} <= item["evidence"].keys()
                ):
                    item.update(status="inconclusive", reason=f"{item['reason']}；缺少完整可复核证据")
                item["finished_at"] = _now()
                log(f"场景结论：{item['status']}，{item['reason']}")
                _write_json(
                    folder / "log.json",
                    {"entries": entries, "http_responses": item["http_responses"]},
                )
                item["evidence"]["log"] = f"{folder.name}/log.json"

        statuses = {item["status"] for item in result["scenarios"]}
        for status in (
            "potential_product_defect",
            "script_error",
            "environment_error",
            "inconclusive",
            "passed",
        ):
            if status in statuses:
                result.update(
                    status=status,
                    reason="；".join(
                        f"{_LABELS[s]} {sum(item['status'] == s for item in result['scenarios'])} 个"
                        for s in _LABELS
                        if s in statuses
                    ),
                )
                break
    except OSError as exc:
        result.update(
            status="environment_error",
            reason=f"执行或证据写入失败：{type(exc).__name__}: {exc}",
        )
        return 1
    except Exception as exc:  # noqa: BLE001 - report unexpected runner failures to CLI users
        result.update(status="script_error", reason=f"运行器异常：{type(exc).__name__}: {exc}")
        return 1
    finally:
        for resource in (browser, playwright):
            if resource is not None:
                try:
                    resource.close() if resource is browser else resource.stop()
                except (PlaywrightError, OSError) as exc:
                    result.update(status="environment_error", reason=f"浏览器资源清理失败：{exc}")
        result["finished_at"] = _now()
        _report(output, result)
    return 0 if result["status"] == "passed" else 1
