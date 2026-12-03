"""报告结论与活动运行过滤必须在数据库分页前生效。"""

import base64
import json
import uuid

import pytest
from sqlalchemy import text

from tests._p3_common import CLIENT_HEADERS, requires_db
from tests.test_issue10_report_search import (
    _bulk_completed,
    _list,
    _walk_all,
    client,
    make_run,
    project,
    sync_engine,
)

pytestmark = requires_db


def test_outcomes_filter_before_pagination(client, project, sync_engine):
    failed = _bulk_completed(sync_engine, project, 3, outcome="failed")
    untested = _bulk_completed(sync_engine, project, 3)
    with sync_engine.begin() as conn:
        conn.execute(text("UPDATE test_runs SET outcome = 'not_tested', not_tested_reason = '未采集到数据' WHERE id = ANY(:ids)"),
                     {"ids": [uuid.UUID(run_id) for run_id in untested]})
    passed = _bulk_completed(sync_engine, project, 4, outcome="passed")
    common = {"state": "completed", "application_id": project["application_id"], "limit": 2}
    for outcome, expected in (("failed", failed), ("not_tested", untested), ("passed", passed),
                              ("attention", failed + untested)):
        items = _walk_all(client, outcome=outcome, **common)
        assert {item["id"] for item in items} == set(expected)
        assert len(items) == len(expected)


def test_cursor_binds_new_filters_and_accepts_legacy_signature(client, project, sync_engine):
    _bulk_completed(sync_engine, project, 4, outcome="failed")
    common = {"state": "completed", "application_id": project["application_id"], "limit": 2}
    first = _list(client, **common)
    token = first["next_cursor"]
    signature = json.loads(base64.urlsafe_b64decode(token))["f"]
    assert "outcome" not in signature and "active_only" not in signature
    assert _list(client, cursor=token, active_only=False, **common)["items"]
    for changed in ({"outcome": "attention"}, {"active_only": True}):
        response = client.get("/api/v1/runs", params={**common, **changed, "cursor": token}, headers=CLIENT_HEADERS)
        assert response.status_code == 400
    filtered = _list(client, outcome="failed", **common)
    response = client.get("/api/v1/runs", params={**common, "outcome": "passed", "cursor": filtered["next_cursor"]}, headers=CLIENT_HEADERS)
    assert response.status_code == 400


def test_active_only_includes_all_active_states(client, project, make_run, sync_engine):
    ids = {make_run(state=state, request_key=str(uuid.uuid4())) for state in
           ("queued", "dispatching", "running", "finalizing")}
    _bulk_completed(sync_engine, project, 3)
    for state in ("errored", "cancelled"):
        make_run(state=state, request_key=str(uuid.uuid4()))
    items = _walk_all(client, active_only=True, application_id=project["application_id"], limit=2)
    assert {item["id"] for item in items} == ids
    assert len(items) == 4


def test_invalid_outcome_rejected(client):
    response = client.get("/api/v1/runs", params={"outcome": "unknown"}, headers=CLIENT_HEADERS)
    assert response.status_code == 400
    assert response.json()["code"] == "validation_error"


def test_search_matches_display_number_with_five_digits(client, project, sync_engine):
    run_id = _bulk_completed(sync_engine, project, 1)[0]
    with sync_engine.begin() as conn:
        conn.execute(text("UPDATE test_runs SET display_no = 12345 WHERE id = CAST(:id AS uuid)"), {"id": run_id})
    result = _list(client, state="completed", application_id=project["application_id"], q="RUN-12345")
    assert [(item["id"], item["display_id"]) for item in result["items"]] == [(run_id, "RUN-12345")]
