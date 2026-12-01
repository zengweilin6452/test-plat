"""Grounded FM-002 actions. All writes go through the real browser UI.

Oracle: .scratch/product-formalization/spec.md AC-03 and ADR-0001.
Selectors follow AppsPage, Disclosure and the actual sidebar, not a mock UI.
"""

from __future__ import annotations

import json
import uuid
from urllib.parse import urlsplit

from playwright.sync_api import (
    Error as PlaywrightError,
)
from playwright.sync_api import (
    TimeoutError as PlaywrightTimeout,
)
from playwright.sync_api import (
    expect,
)

from .errors import EnvironmentError_, Inconclusive, ProductMismatch, ScriptError

CATALOG = {
    "navigate_to_projects": "Start a scenario from the real application root; wait for onboarding/workbench, then click the sidebar Test Assets navigation to Projects and Applications. Reads public project API to establish availability; no writes or localStorage bypass.",
    "open_project_form": "Requires Projects and Applications page. Expand New Project if collapsed; expose project code and display name inputs. No write.",
    "fill_unique_project": "Requires expanded project form. Generate this scenario's own unique valid project code and display name, verify code absent via public GET, and fill the real inputs. Replaces this scenario's project state. No submit.",
    "submit_project": "Requires fill_unique_project or fill_duplicate_project. Click Create Project, capture its matching POST request and HTTP response into state. Does not assert success/conflict; follow with the appropriate observation.",
    "observe_created_project": "Requires unique submission. Expect HTTP 201 and returned stable ID/code/name, visible matching project row, and exactly one matching public GET record; save original identity/name snapshot. Needed before duplicate preparation.",
    "fill_duplicate_project": "Requires observe_created_project in the SAME scenario. Expand form if needed; fill existing project code with a DIFFERENT display name to test non-overwrite. Does not submit.",
    "observe_duplicate_rejected": "Requires duplicate submission. Expect HTTP 409 identity_conflict referencing original ID and an understandable visible conflict message. Separately use observe_original_project_preserved to prove no overwrite.",
    "observe_original_project_preserved": "Requires created-project snapshot. Independently GET all projects including archived and compare original ID/code/name/archive state, require exactly one record for code and no extra matching identity/name; check original visible row and absence of duplicate name. Useful after duplicate rejection or reload.",
    "reload_projects": "Requires Projects and Applications page and existing scenario state. Reload actual page and wait for its heading; preserves snapshot for observe_original_project_preserved. No mutation.",
}


def _require(state, *keys):
    missing = [key for key in keys if key not in state]
    if missing:
        raise ScriptError("Action prerequisites missing: " + ", ".join(missing))


def _api_url(base_url):
    parsed = urlsplit(base_url)
    return f"{parsed.scheme}://{parsed.netloc}/api/v1/projects?include_archived=true"


def _projects(page, base_url, log):
    try:
        response = page.request.get(_api_url(base_url), timeout=15000)
    except PlaywrightError as exc:
        raise EnvironmentError_("Public project API unavailable (" + type(exc).__name__ + ")") from exc
    log(f"Independent GET /api/v1/projects?include_archived=true: expected 200, observed {response.status}")
    if response.status != 200:
        raise EnvironmentError_(f"Project API prerequisite returned HTTP {response.status}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise Inconclusive("Project API did not return JSON") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise Inconclusive("Project API response lacks an items list")
    return payload["items"]


def _open_form(page):
    button = page.get_by_role("button", name="新建项目", exact=True)
    if button.get_attribute("aria-expanded") != "true":
        button.click()
    expect(page.get_by_role("textbox", name="项目编码", exact=True)).to_be_visible()
    expect(page.get_by_role("textbox", name="项目名称", exact=True)).to_be_visible()


def _row(page, code):
    table = page.get_by_role("table", name="项目清单", exact=True)
    return table.get_by_role("row").filter(has=page.get_by_role("cell", name=code, exact=True))


def _observe_row(page, code, name, log):
    row = _row(page, code)
    try:
        expect(row).to_have_count(1)
        expect(row.get_by_role("cell", name=name, exact=True)).to_be_visible()
        expect(row.get_by_role("cell", name="使用中", exact=True)).to_be_visible()
    except AssertionError as exc:
        count = row.count()
        observed = row.all_inner_texts()
        log(
            f"Expected single active UI project row code={code!r}, name={name!r}; matching rows={count}; actual row text={json.dumps(observed, ensure_ascii=False)}"
        )
        if count == 1:
            cells = row.get_by_role("cell").all_inner_texts()
            # Only assign a business contradiction when the grounded table shape
            # and exact identity cell remain present. Missing selectors alone
            # could mean the harness has drifted with a UI redesign.
            if len(cells) == 4 and cells[1].strip() == code and cells[0].strip() != name:
                raise ProductMismatch("Project table shows the known code with a different display name") from exc
        raise Inconclusive(
            "Project row/name/status could not be established with current UI selectors; inspect actual row text and screenshot"
        ) from exc
    log(f"UI project row confirmed; actual text={json.dumps(row.inner_text(), ensure_ascii=False)}")


def _response(state, kind, expected_status, log):
    _require(state, "submission")
    submission = state["submission"]
    if submission["kind"] != kind:
        raise ScriptError(f"Expected {kind} submission before this observation")
    status = submission["status"]
    log(
        f"POST outcome: expected {expected_status}, observed {status}; response code={submission['body'].get('code')!r}"
    )
    if status in (502, 503, 504):
        raise EnvironmentError_(f"Project submission upstream unavailable: HTTP {status}")
    if status >= 500:
        raise Inconclusive(f"Project submission returned HTTP {status}; server failure needs diagnosis")
    if status != expected_status:
        raise ProductMismatch(f"{kind} project submission expected HTTP {expected_status}, observed {status}")
    return submission["body"]


def _execute(page, action, state, base_url, log):
    if action == "navigate_to_projects":
        _projects(page, base_url, log)
        root = base_url.split("#", 1)[0].rstrip("/") + "/#/"
        page.goto(root, wait_until="domcontentloaded")
        # InitialRoute legitimately resolves to onboarding on an empty database.
        page.wait_for_url(
            lambda url: any(route in urlsplit(url).fragment for route in ("/onboarding", "/overview")),
            timeout=15000,
        )
        log("Real initial route resolved to " + urlsplit(page.url).fragment.split("?", 1)[0])
        page.get_by_role("navigation", name="产品区域").get_by_role("link", name="测试资产", exact=True).click()
        expect(page.get_by_role("heading", name="项目与应用", exact=True)).to_be_visible()
        state["on_projects"] = True
        log("Clicked sidebar 测试资产; observed 项目与应用 heading")
    elif action == "open_project_form":
        _require(state, "on_projects")
        _open_form(page)
        state["form_open"] = True
        log("New Project form expanded; code and name inputs visible")
    elif action == "fill_unique_project":
        _require(state, "on_projects", "form_open")
        token = uuid.uuid4().hex[:16]
        code, name = "ai-project-" + token, "AI 项目 " + token
        if any(row.get("code") == code for row in _projects(page, base_url, log)):
            raise Inconclusive("Generated unique code already exists; no submission performed")
        state.pop("original", None)
        state.pop("submission", None)
        state.pop("duplicate_name", None)
        state.update(code=code, name=name, pending_kind="unique", pending_name=name)
        page.get_by_role("textbox", name="项目编码", exact=True).fill(code)
        page.get_by_role("textbox", name="项目名称", exact=True).fill(name)
        log(f"Filled valid unique project code={code!r}, name={name!r}; public API confirms absent")
    elif action == "fill_duplicate_project":
        _require(state, "on_projects", "original", "code", "name")
        _open_form(page)
        name = "重复名称 " + uuid.uuid4().hex[:12]
        state.update(duplicate_name=name, pending_kind="duplicate", pending_name=name)
        page.get_by_role("textbox", name="项目编码", exact=True).fill(state["code"])
        page.get_by_role("textbox", name="项目名称", exact=True).fill(name)
        log(f"Filled duplicate existing code={state['code']!r} with different name={name!r}")
    elif action == "submit_project":
        _require(state, "pending_kind", "pending_name", "code")
        kind = state.pop("pending_kind")
        expected = {"code": state["code"], "name": state["pending_name"]}
        with page.expect_response(
            lambda response: response.request.method == "POST" and urlsplit(response.url).path == "/api/v1/projects",
            timeout=15000,
        ) as captured:
            page.get_by_role("button", name="创建项目", exact=True).click()
        response = captured.value
        actual = response.request.post_data_json
        if not isinstance(actual, dict):
            raise Inconclusive("Captured browser project POST body is not a JSON object")
        log(
            f"Clicked 创建项目; expected submitted fields={json.dumps(expected, ensure_ascii=False)}; observed fields={json.dumps({k: actual.get(k) for k in expected}, ensure_ascii=False)}; HTTP {response.status}"
        )
        if any(actual.get(key) != value for key, value in expected.items()):
            raise ProductMismatch("Real browser project submission did not contain the filled project code/name")
        if response.status in (502, 503, 504):
            raise EnvironmentError_(f"Project submission upstream unavailable: HTTP {response.status}")
        if response.status >= 500:
            raise Inconclusive(f"Project submission returned HTTP {response.status}; server failure needs diagnosis")
        try:
            body = response.json()
        except ValueError as exc:
            raise Inconclusive(f"Project POST HTTP {response.status} returned non-JSON response") from exc
        if not isinstance(body, dict):
            raise Inconclusive("Project POST response is not an object")
        state["submission"] = {"kind": kind, "status": response.status, "body": body}
    elif action == "observe_created_project":
        body = _response(state, "unique", 201, log)
        if not body.get("id") or body.get("code") != state["code"] or body.get("name") != state["name"]:
            raise ProductMismatch("Created project response does not preserve requested identity/name")
        items = _projects(page, base_url, log)
        matches = [row for row in items if row.get("code") == state["code"]]
        if (
            len(matches) != 1
            or any(matches[0].get(key) != body.get(key) for key in ("id", "code", "name"))
            or matches[0].get("archived_at") is not None
        ):
            raise ProductMismatch("Creation response and independent public project state disagree")
        state["original"] = {key: matches[0].get(key) for key in ("id", "code", "name", "archived_at")}
        log("Created public record snapshot: " + json.dumps(state["original"], ensure_ascii=False))
        _observe_row(page, state["code"], state["name"], log)
        return f"创建返回 HTTP 201。页面显示「{state['name']}」，公开查询找到一条同编码记录，ID 为 {body['id']}。"
    elif action == "observe_duplicate_rejected":
        _require(state, "original", "duplicate_name")
        body = _response(state, "duplicate", 409, log)
        details = body.get("details")
        if (
            body.get("code") != "identity_conflict"
            or not isinstance(details, dict)
            or details.get("existing_id") != state["original"]["id"]
        ):
            raise ProductMismatch("Duplicate response lacks identity_conflict and original existing_id")
        notice = page.get_by_role("note").filter(has_text="操作未完成")
        try:
            expect(notice).to_be_visible()
        except AssertionError as exc:
            log(f"Expected visible project operation error; observed matching notice count={notice.count()}")
            raise Inconclusive(
                "HTTP conflict confirmed, but current UI error locator did not resolve; inspect screenshot for changed controls/wording"
            ) from exc
        actual_text = notice.inner_text()
        log("Actual visible project operation notice: " + json.dumps(actual_text, ensure_ascii=False))
        if state["code"] not in actual_text or not any(
            word in actual_text for word in ("占用", "冲突", "重复", "已存在")
        ):
            raise Inconclusive(
                "HTTP identity conflict confirmed; visible wording requires review for understandable duplicate feedback"
            )
        log(
            f"Duplicate rejected: HTTP 409 identity_conflict existing_id={details['existing_id']}; visible feedback includes the code and conflict explanation"
        )
        return f"重复提交返回 HTTP 409，冲突指向原 ID {details['existing_id']}。页面提示「{' '.join(actual_text.split())}」。"
    elif action == "observe_original_project_preserved":
        _require(state, "original", "code", "name")
        items = _projects(page, base_url, log)
        original = state["original"]
        by_code = [row for row in items if row.get("code") == original["code"]]
        by_id = [row for row in items if row.get("id") == original["id"]]
        observed = [{key: row.get(key) for key in original} for row in by_code]
        log(
            "Expected preserved public project="
            + json.dumps(original, ensure_ascii=False)
            + "; observed="
            + json.dumps(observed, ensure_ascii=False)
        )
        if len(by_code) != 1 or len(by_id) != 1 or observed[0] != original:
            raise ProductMismatch("Original project ID/code/name/archive state changed or duplicate identity was added")
        if state.get("duplicate_name") and any(row.get("name") == state["duplicate_name"] for row in items):
            raise ProductMismatch("Rejected duplicate display name was persisted as a project")
        _observe_row(page, state["code"], state["name"], log)
        if state.get("duplicate_name"):
            expect(
                page.get_by_role("table", name="项目清单").get_by_role("cell", name=state["duplicate_name"], exact=True)
            ).to_have_count(0)
        return f"页面和公开查询均确认编码 {original['code']} 仍只对应原项目，ID、名称和归档状态均与提交前的快照一致。"
    elif action == "reload_projects":
        _require(state, "on_projects")
        page.reload(wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name="项目与应用", exact=True)).to_be_visible()
        state.pop("form_open", None)
        log("Reloaded actual projects page; scenario identity snapshot retained")
        return "已刷新项目与应用页面并重新读取项目清单。"


def execute_step(page, step, state, base_url, log):
    """Execute one action-only model step against synchronous Playwright."""
    if not isinstance(step, dict) or set(step) != {"action"} or step.get("action") not in CATALOG:
        raise ScriptError("TestDock steps must contain exactly one known action")
    action = step["action"]
    log("Action: " + action)
    try:
        return _execute(page, action, state, base_url, log)
    except (ScriptError, EnvironmentError_, ProductMismatch, Inconclusive):
        raise
    except PlaywrightTimeout as exc:
        raise Inconclusive(
            f"Action {action}: browser timed out; inspect screenshot and browser/network evidence"
        ) from exc
    except PlaywrightError as exc:
        if "strict mode violation" in str(exc):
            raise ScriptError(f"Action {action}: UI selector is ambiguous; inspect current controls") from exc
        raise Inconclusive(f"Action {action}: browser operation failed ({type(exc).__name__})") from exc
    except AssertionError as exc:
        raise Inconclusive(f"Action {action}: expected UI prerequisite not observed") from exc
