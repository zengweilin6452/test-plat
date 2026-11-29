"""调试会话占用根因修复的定向回归（stale device_busy / reconnect 语义）。

覆盖：
  * 同浏览器重开调试页复用原 session（200），不新增 lease；
  * 终态会话仍挂租约 -> 创建时自动释放并新建，旧 fencing token 失效；
  * active 会话没有 viewer 端口且 runner 已死 -> 自动回收后新建；
  * 有效的 run 租约不会被调试创建抢占（409 + 可解释 holder）；
  * 他人浏览器/操作者的有效调试租约不会被抢占；
  * DELETE 幂等，且不会误释放另一条租约。

不启动真实 runner：spawn 用 monkeypatch 替身，避免测试占用真机。
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import uuid

import pytest
from app.domain import leases as leases_mod
from app.routers import debug
from app.services import debug_session as debug_session_mod
from app.services.debug_session import BROWSER_ACTOR_PREFIX, holder_public_view
from sqlalchemy import text

from tests._p3_common import CLIENT_HEADERS, TEST_DB, drop_project, make_project, requires_db
from tests._p3_common import api_client as api_client  # noqa: F401 - 夹具复用
from tests._p3_common import control_token as control_token  # noqa: F401 - 夹具复用
from tests._p3_common import make_run as make_run  # noqa: F401 - 夹具复用
from tests._p3_common import p3_project as p3_project  # noqa: F401 - 夹具复用
from tests._p3_common import sync_engine as sync_engine  # noqa: F401 - 夹具复用


def _token() -> int:
    return random.randint(100_000, 900_000_000)


def _insert_session_and_lease(
    sync_engine,
    project: dict,
    *,
    actor: str,
    state: str = "opening",
    resource_index: int = 0,
    lease_seconds: int = 600,
) -> tuple[str, str, str]:
    """直接造一条调试会话 + 活动租约（不经过 API/runner）。"""
    session_id = str(uuid.uuid4())
    resource = project["resources"][resource_index]
    with sync_engine.begin() as conn:
        # 与 acquire_lease_for_debug 同一口径：token 来自 resource.fence_counter，
        # 这样「新会话 token 更高」才是可验证的租约转手事实。
        token = conn.execute(
            text(
                "UPDATE execution_resources SET fence_counter = fence_counter + 1"
                " WHERE id = CAST(:rid AS uuid) RETURNING fence_counter"
            ),
            {"rid": resource["id"]},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO debug_sessions"
                " (id, project_id, resource_id, actor_ref, state, expires_at, closed_at)"
                " VALUES (CAST(:id AS uuid), CAST(:pid AS uuid), CAST(:rid AS uuid),"
                "         :actor, :state, now() + interval '10 minutes',"
                "         CASE WHEN :state IN ('closed','lost') THEN now() ELSE NULL END)"
            ),
            {
                "id": session_id,
                "pid": project["project_id"],
                "rid": resource["id"],
                "actor": actor,
                "state": state,
            },
        )
        conn.execute(
            text(
                "INSERT INTO resource_leases"
                " (id, project_id, resource_id, debug_session_id, fencing_token,"
                "  holder_id, expires_at)"
                " VALUES (CAST(:id AS uuid), CAST(:pid AS uuid), CAST(:rid AS uuid),"
                "         CAST(:sid AS uuid), :token, :actor,"
                "         now() + make_interval(secs => :seconds))"
            ),
            {
                "id": str(uuid.uuid4()),
                "pid": project["project_id"],
                "rid": resource["id"],
                "sid": session_id,
                "token": int(token),
                "actor": actor,
                "seconds": lease_seconds,
            },
        )
    return session_id, resource["id"], resource["serial"]


def _lease_state(sync_engine, session_id: str) -> dict | None:
    with sync_engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT id, fencing_token, released_at FROM resource_leases"
                " WHERE debug_session_id = CAST(:sid AS uuid)"
                " ORDER BY created_at DESC LIMIT 1"
            ),
            {"sid": session_id},
        ).mappings().first()
    return dict(row) if row else None


def _session_state(sync_engine, session_id: str) -> str | None:
    with sync_engine.connect() as conn:
        return conn.execute(
            text("SELECT state FROM debug_sessions WHERE id = CAST(:sid AS uuid)"),
            {"sid": session_id},
        ).scalar()


def _active_lease_count(sync_engine, resource_id: str) -> int:
    with sync_engine.connect() as conn:
        return int(
            conn.execute(
                text(
                    "SELECT count(*) FROM resource_leases"
                    " WHERE resource_id = CAST(:rid AS uuid) AND released_at IS NULL"
                ),
                {"rid": resource_id},
            ).scalar()
            or 0
        )


@pytest.fixture
def no_spawn(monkeypatch):
    """create 只走到 spawn 之前；替身避免真的拉起 runner。"""

    async def _fake_spawn(**kwargs):
        return 424242

    monkeypatch.setattr(debug.spawn_mod, "spawn_runner", _fake_spawn)
    return _fake_spawn


def _create(
    api_client,
    resource_id: str,
    project_id: str,
    serial: str,
    browser_id: str | None = None,
):
    body: dict = {
        "resource_id": resource_id,
        "project_id": project_id,
        "serial": serial,
        "purpose": "pytest",
    }
    if browser_id:
        body["browser_id"] = browser_id
    return api_client.post("/api/v1/debug-sessions", json=body, headers=CLIENT_HEADERS)


# --------------------------------------------------------------------------- #
# 纯函数：占用说明不泄露敏感信息
# --------------------------------------------------------------------------- #
def test_holder_view_explains_run_and_never_exposes_secrets():
    row = {
        "run_id": str(uuid.uuid4()),
        "debug_session_id": None,
        "check_id": None,
        "actor_ref": None,
        "holder_id": "pytest-run-holder",
        "stale": False,
        "lease_created_at": None,
        "lease_expires_at": None,
        "debug_expires_at": None,
        "lease_remaining_seconds": 120,
        "display_id": "SERIAL-1",
    }
    view = holder_public_view(row)
    assert view["kind"] == "run"
    assert view["reclaimable"] is False, "运行租约永远不能被调试创建接管"
    assert view["next_action"] == "wait_for_run"
    dumped = json.dumps(view)
    assert "fencing" not in dumped
    assert "token" not in dumped


def test_holder_view_hides_browser_identity_and_marks_reclaimable():
    browser = BROWSER_ACTOR_PREFIX + str(uuid.uuid4())
    row = {
        "run_id": None,
        "debug_session_id": str(uuid.uuid4()),
        "check_id": None,
        "actor_ref": browser,
        "holder_id": browser,
        "stale": True,
        "lease_created_at": None,
        "lease_expires_at": None,
        "debug_expires_at": None,
        "lease_remaining_seconds": 0,
        "display_id": "SERIAL-1",
    }
    view = holder_public_view(row, browser_actor=browser)
    assert view["kind"] == "debug"
    assert view["is_current_browser"] is True
    assert view["reclaimable"] is True
    assert view["next_action"] == "retry_reconnect"
    dumped = json.dumps(view)
    assert browser not in dumped, "不能把浏览器身份 uuid 回显给前端"
    assert "fencing" not in dumped


def test_other_runner_mode_is_not_reclaimed_by_debug_create(tmp_path, monkeypatch):
    """debug 创建流程不得接管仍活着的 run/check runner。"""
    serial = "other-runner-device"
    monkeypatch.setenv("TESTDOCK_DEVICE_LOCK_DIR", str(tmp_path))
    path = debug_session_mod._device_lock_file(serial)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("4242", encoding="utf-8")
    monkeypatch.setattr(debug_session_mod.local_leases, "_pid_alive", lambda _pid: True)
    monkeypatch.setattr(
        debug_session_mod,
        "_process_command_line",
        lambda _pid: (
            "python -m testdock_runner readiness --run-id "
            + str(uuid.uuid4()) + " --serial " + serial
        ),
    )
    killed: list[int] = []
    monkeypatch.setattr(debug_session_mod, "terminate_pid_tree", lambda pid: killed.append(pid))

    result = asyncio.run(debug_session_mod.reclaim_stale_local_holder(None, serial=serial))

    assert result is not None and result["reclaimed"] is False
    assert result["holder"]["kind"] == "local_process"
    assert path.exists()
    assert killed == []


def test_failed_runner_termination_keeps_reclaim_from_claiming_success(monkeypatch):
    """taskkill/kill 后 runner 仍活着或无法确认时必须失败，不能让调用方删锁。"""
    from types import SimpleNamespace

    if os.name == "nt":
        monkeypatch.setattr(
            debug_session_mod.subprocess,
            "run",
            lambda *args, **kwargs: SimpleNamespace(returncode=1),
        )
    else:
        monkeypatch.setattr(debug_session_mod.os, "getpgid", lambda pid: pid)
        monkeypatch.setattr(debug_session_mod.os, "killpg", lambda *args: None)

    monkeypatch.setattr(debug_session_mod.local_leases, "_pid_alive", lambda _pid: True)
    monkeypatch.setattr(
        debug_session_mod,
        "_process_command_line",
        lambda _pid: "python -m testdock_runner debug --run-id 00000000-0000-0000-0000-000000000001 --serial serial-1",
    )

    with pytest.raises(RuntimeError, match="保留设备锁"):
        debug_session_mod.terminate_pid_tree(4242, serial='serial-1', run_id='00000000-0000-0000-0000-000000000001')


def test_stale_lock_with_reused_pid_is_removed_without_killing(tmp_path, monkeypatch):
    """锁文件里的 pid 被无关进程复用时，只删锁，绝不杀该进程。"""
    lock_dir = tmp_path / "device-locks"
    monkeypatch.setenv("TESTDOCK_DEVICE_LOCK_DIR", str(lock_dir))
    serial = "UNIT-SERIAL-REUSE"
    path = debug_session_mod._device_lock_file(serial)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(os.getpid()), encoding="utf-8")

    def _must_not_kill(pid: int) -> None:  # pragma: no cover - 触发即失败
        raise AssertionError("pid 复用场景不得杀进程: %s" % pid)

    monkeypatch.setattr(debug_session_mod, "terminate_pid_tree", _must_not_kill)
    result = asyncio.run(
        debug_session_mod.reclaim_stale_local_holder(None, serial=serial)  # type: ignore[arg-type]
    )
    assert result is not None
    assert result["reclaimed"] is True
    assert result["reason"] == "stale_lock_pid_reused"
    assert not path.exists()


# --------------------------------------------------------------------------- #
# 心跳续约：租约由 runner 心跳推后；会话过期后停止续约并要求 runner 收尾
# --------------------------------------------------------------------------- #
@requires_db
def test_debug_heartbeat_renews_lease_and_stops_after_session_expiry(
    api_client, p3_project, sync_engine, control_token
):
    session_id, _, _ = _insert_session_and_lease(
        sync_engine, p3_project, actor="pytest", state="opening"
    )
    token = int(_lease_state(sync_engine, session_id)["fencing_token"])

    def _remaining_seconds() -> float:
        with sync_engine.connect() as conn:
            return float(
                conn.execute(
                    text(
                        "SELECT extract(epoch FROM expires_at - now())"
                        "  FROM resource_leases"
                        " WHERE debug_session_id = CAST(:sid AS uuid)"
                        "   AND released_at IS NULL"
                    ),
                    {"sid": session_id},
                ).scalar()
                or 0
            )

    with sync_engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE resource_leases SET expires_at = now() + interval '5 seconds'"
                " WHERE debug_session_id = CAST(:sid AS uuid) AND released_at IS NULL"
            ),
            {"sid": session_id},
        )
    assert _remaining_seconds() <= 6

    response = api_client.post(
        f"/internal/debug-sessions/{session_id}/heartbeat",
        json={"fencing_token": token, "pid": os.getpid(), "progress": 50, "stage": 2},
        headers={"X-Control-Token": control_token},
    )
    assert response.status_code == 200, response.text
    assert response.json()["fence_ok"] is True
    assert _remaining_seconds() > 60, "心跳必须把租约推到默认时长"

    # 会话过期后：心跳返回 cancel，且不再延长租约（避免过期会话继续占设备）
    with sync_engine.begin() as conn:
        conn.execute(
            text(
                # ck_debug_sessions_expires_at_after_created 要求 expires_at >
                # created_at，所以把 created_at 一起前移。
                "UPDATE debug_sessions"
                "   SET created_at = now() - interval '10 minutes',"
                "       expires_at = now() - interval '1 second'"
                " WHERE id = CAST(:sid AS uuid)"
            ),
            {"sid": session_id},
        )
        conn.execute(
            text(
                "UPDATE resource_leases SET expires_at = now() + interval '5 seconds'"
                " WHERE debug_session_id = CAST(:sid AS uuid) AND released_at IS NULL"
            ),
            {"sid": session_id},
        )
    response = api_client.post(
        f"/internal/debug-sessions/{session_id}/heartbeat",
        json={"fencing_token": token, "pid": os.getpid(), "progress": 50, "stage": 2},
        headers={"X-Control-Token": control_token},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is False
    assert body["cancel"] is True
    assert body["fence_ok"] is False
    assert _remaining_seconds() <= 6, "过期会话的心跳不得续租"


# --------------------------------------------------------------------------- #
# 浏览器 presence 只续约自己的会话
# --------------------------------------------------------------------------- #
@requires_db
def test_browser_presence_extends_only_matching_browser_session(
    api_client, p3_project, sync_engine
):
    browser = str(uuid.uuid4())
    actor = BROWSER_ACTOR_PREFIX + browser
    session_id, _, _ = _insert_session_and_lease(
        sync_engine, p3_project, actor=actor, state="active"
    )
    with sync_engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE debug_sessions SET expires_at = now() + interval '10 seconds' "
                "WHERE id = CAST(:sid AS uuid)"
            ),
            {"sid": session_id},
        )

    def _session_remaining() -> float:
        with sync_engine.connect() as conn:
            return float(
                conn.execute(
                    text(
                        "SELECT extract(epoch FROM expires_at - now()) "
                        "FROM debug_sessions WHERE id = CAST(:sid AS uuid)"
                    ),
                    {"sid": session_id},
                ).scalar()
                or 0
            )

    wrong = api_client.post(
        f"/api/v1/debug-sessions/{session_id}/presence",
        json={"browser_id": str(uuid.uuid4())},
        headers=CLIENT_HEADERS,
    )
    assert wrong.status_code == 200, wrong.text
    assert wrong.json()["ok"] is False
    assert _session_remaining() <= 11

    right = api_client.post(
        f"/api/v1/debug-sessions/{session_id}/presence",
        json={"browser_id": browser},
        headers=CLIENT_HEADERS,
    )
    assert right.status_code == 200, right.text
    assert right.json()["ok"] is True
    assert _session_remaining() > 60


# --------------------------------------------------------------------------- #
# 同浏览器复用
# --------------------------------------------------------------------------- #
@requires_db
def test_same_browser_reopens_same_session_without_new_lease(
    api_client, p3_project, sync_engine, no_spawn
):
    browser = str(uuid.uuid4())
    actor = BROWSER_ACTOR_PREFIX + browser
    session_id, resource_id, serial = _insert_session_and_lease(
        sync_engine, p3_project, actor=actor, state="opening"
    )
    before = _lease_state(sync_engine, session_id)
    assert before is not None and before["released_at"] is None

    response = _create(api_client, resource_id, p3_project["project_id"], serial, browser)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == session_id, "必须回到原会话，不能新建"
    assert body.get("recovered") is True
    assert _active_lease_count(sync_engine, resource_id) == 1, "不能出现第二条活动租约"
    after = _lease_state(sync_engine, session_id)
    assert after is not None and after["id"] == before["id"]


@requires_db
def test_debug_session_binds_selected_project_resource_and_keeps_serial_global_lock(
    api_client, p3_project, sync_engine, no_spawn, make_run
):
    """同一 serial 在不同项目有多条资源行时，精确绑定所选行并跨项目互斥。"""
    other_project = make_project(sync_engine, resources=1)
    first_resource = p3_project["resources"][0]
    other_resource = other_project["resources"][0]
    serial = first_resource["serial"]
    with sync_engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE execution_resources SET resource_key = :serial "
                "WHERE id = CAST(:rid AS uuid)"
            ),
            {"serial": serial, "rid": other_resource["id"]},
        )

    browser = str(uuid.uuid4())
    session_id = None
    try:
        created = _create(
            api_client,
            first_resource["id"],
            p3_project["project_id"],
            serial,
            browser,
        )
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        with sync_engine.connect() as conn:
            bound = conn.execute(
                text(
                    "SELECT resource_id, project_id FROM debug_sessions "
                    "WHERE id = CAST(:sid AS uuid)"
                ),
                {"sid": session_id},
            ).mappings().one()
        assert str(bound["resource_id"]) == first_resource["id"]
        assert str(bound["project_id"]) == p3_project["project_id"]

        # 另一个项目即使持有不同 resource_id，也不能为同一物理 serial 再领取 run 租约。
        run_id = make_run(
            state="queued",
            request_key="physical-lock-" + uuid.uuid4().hex[:8],
            project=other_project,
        )
        from sqlalchemy.ext.asyncio import create_async_engine

        engine = create_async_engine(TEST_DB)

        async def _try_cross_project_run_lease():
            async with engine.begin() as conn:
                return await leases_mod.acquire_lease(
                    conn,
                    project_id=other_project["project_id"],
                    run_id=run_id,
                    holder_id="pytest-cross-project-run",
                    resource_id=other_resource["id"],
                )

        try:
            run_lease = asyncio.run(_try_cross_project_run_lease())
        finally:
            asyncio.run(engine.dispose())
        assert run_lease is None, "debug 租约活动期间，其他项目不得通过另一 resource_id 领取 run 租约"

        # 同浏览器不能把另一项目的同 serial 误当作原会话恢复。
        wrong_project = _create(
            api_client,
            other_resource["id"],
            other_project["project_id"],
            serial,
            browser,
        )
        assert wrong_project.status_code == 409, wrong_project.text
        assert wrong_project.json()["code"] == "debug_session_resource_mismatch"

        # 其他浏览器/项目仍然看到同一物理设备被占用。
        other_browser = _create(
            api_client,
            other_resource["id"],
            other_project["project_id"],
            serial,
            str(uuid.uuid4()),
        )
        assert other_browser.status_code == 409, other_browser.text
        assert other_browser.json()["code"] == "device_busy"
        assert _active_lease_count(sync_engine, first_resource["id"]) == 1
        assert _active_lease_count(sync_engine, other_resource["id"]) == 0
    finally:
        if session_id:
            api_client.delete(
                f"/api/v1/debug-sessions/{session_id}", headers=CLIENT_HEADERS
            )
        drop_project(other_project["project_id"])


# --------------------------------------------------------------------------- #
# 终态会话仍挂租约 -> 自动释放并新建
# --------------------------------------------------------------------------- #
@requires_db
def test_terminal_session_with_live_lease_is_released_on_create(
    api_client, p3_project, sync_engine, no_spawn
):
    session_id, resource_id, serial = _insert_session_and_lease(
        sync_engine, p3_project, actor="pytest", state="lost"
    )
    old = _lease_state(sync_engine, session_id)
    assert old is not None and old["released_at"] is None

    response = _create(api_client, resource_id, p3_project["project_id"], serial)
    assert response.status_code == 201, response.text
    new_id = response.json()["id"]
    assert new_id != session_id

    old_after = _lease_state(sync_engine, session_id)
    assert old_after is not None and old_after["released_at"] is not None
    assert _session_state(sync_engine, session_id) == "lost"

    new_lease = _lease_state(sync_engine, new_id)
    assert new_lease is not None and new_lease["released_at"] is None
    assert int(new_lease["fencing_token"]) > int(old["fencing_token"]), (
        "新会话必须拿到更高的 fencing token，旧执行者立即失效"
    )


# --------------------------------------------------------------------------- #
# active 会话无 viewer 端口且 runner 已死 -> 孤儿回收
# --------------------------------------------------------------------------- #
@requires_db
def test_active_orphan_without_runner_is_reclaimed(
    api_client, p3_project, sync_engine, monkeypatch, no_spawn
):
    browser = str(uuid.uuid4())
    actor = BROWSER_ACTOR_PREFIX + browser
    session_id, resource_id, serial = _insert_session_and_lease(
        sync_engine, p3_project, actor=actor, state="active"
    )
    debug_session_mod.READY_PORTS.pop(session_id, None)

    async def _dead(_sid: str):
        return False

    monkeypatch.setattr(debug_session_mod, "has_live_runner", _dead)

    response = _create(api_client, resource_id, p3_project["project_id"], serial, browser)
    assert response.status_code == 201, response.text
    assert response.json()["id"] != session_id
    assert _session_state(sync_engine, session_id) == "lost"
    assert _lease_state(sync_engine, session_id)["released_at"] is not None


# --------------------------------------------------------------------------- #
# runner 已死但 READY_PORTS 留有旧端口 -> 仍应回收
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("state", ["active", "opening"])
@requires_db
def test_orphan_with_stale_viewer_port_is_reclaimed(
    p3_project, sync_engine, monkeypatch, state
):
    browser = str(uuid.uuid4())
    actor = BROWSER_ACTOR_PREFIX + browser
    session_id, _, _ = _insert_session_and_lease(
        sync_engine, p3_project, actor=actor, state=state, lease_seconds=50
    )
    if state == "opening":
        with sync_engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE debug_sessions SET created_at = now() - interval '70 seconds' "
                    "WHERE id = CAST(:sid AS uuid)"
                ),
                {"sid": session_id},
            )
    # 心跳已不新鲜但租约尚未过期；模拟同一 API 进程内 viewer 已崩溃、
    # 但 READY_PORTS 仍留有旧端口。
    debug_session_mod.READY_PORTS[session_id] = 58001

    async def _dead(_sid: str):
        return False

    monkeypatch.setattr(debug_session_mod, "has_live_runner", _dead)
    monkeypatch.setattr(debug_session_mod, "terminate_runner_blocking", lambda _sid: None)

    asyncio.run(debug_session_mod.reconcile_debug_sessions(session_id=session_id))

    assert _session_state(sync_engine, session_id) == "lost"
    assert _lease_state(sync_engine, session_id)["released_at"] is not None
    assert session_id not in debug_session_mod.READY_PORTS



# --------------------------------------------------------------------------- #
# 有效 run 租约不能被抢占
# --------------------------------------------------------------------------- #
@requires_db
def test_valid_run_lease_is_not_taken_over(
    api_client, p3_project, sync_engine, make_run
):
    resource = p3_project["resources"][0]
    run_id = make_run(
        state="running",
        request_key="recovery-run-" + uuid.uuid4().hex[:8],
        project=p3_project,
    )
    with sync_engine.begin() as conn:
        bound = conn.execute(
            text("SELECT resource_id FROM test_runs WHERE id = CAST(:r AS uuid)"),
            {"r": run_id},
        ).scalar()
        assert str(bound) == resource["id"]
        conn.execute(
            text(
                "INSERT INTO resource_leases"
                " (id, project_id, resource_id, run_id, fencing_token, holder_id, expires_at)"
                " VALUES (CAST(:id AS uuid), CAST(:pid AS uuid), CAST(:rid AS uuid),"
                "         CAST(:run AS uuid), :token, 'pytest-run-holder',"
                "         now() + interval '10 minutes')"
            ),
            {
                "id": str(uuid.uuid4()),
                "pid": p3_project["project_id"],
                "rid": resource["id"],
                "run": run_id,
                "token": _token(),
            },
        )

    response = _create(
        api_client, resource["id"], p3_project["project_id"], resource["serial"]
    )
    assert response.status_code == 409, response.text
    body = response.json()
    assert body["code"] == "device_busy"
    holder = body["details"]["holder"]
    assert holder["kind"] == "run"
    assert holder["run_id"] == run_id
    assert holder["reclaimable"] is False
    assert holder["next_action"] == "wait_for_run"
    assert _active_lease_count(sync_engine, resource["id"]) == 1, "不得释放有效运行租约"


# --------------------------------------------------------------------------- #
# 他人调试会话不能被抢占
# --------------------------------------------------------------------------- #
@requires_db
def test_other_browser_debug_lease_is_not_taken_over(
    api_client, p3_project, sync_engine
):
    session_id, resource_id, serial = _insert_session_and_lease(
        sync_engine, p3_project, actor="pytest", state="opening"
    )
    response = _create(
        api_client, resource_id, p3_project["project_id"], serial, str(uuid.uuid4())
    )
    assert response.status_code == 409, response.text
    holder = response.json()["details"]["holder"]
    assert holder["kind"] == "debug"
    assert holder["is_current_browser"] is False
    assert holder["reclaimable"] is False
    assert holder["next_action"] == "wait_for_release"
    assert _lease_state(sync_engine, session_id)["released_at"] is None


# --------------------------------------------------------------------------- #
# 关闭幂等 + 不跨租约释放
# --------------------------------------------------------------------------- #
@requires_db
def test_double_close_is_idempotent_and_leaves_other_lease(
    api_client, p3_project, sync_engine
):
    session_a, _, _ = _insert_session_and_lease(
        sync_engine, p3_project, actor="pytest-a", state="opening", resource_index=0
    )
    session_b, resource_b, _ = _insert_session_and_lease(
        sync_engine, p3_project, actor="pytest-b", state="opening", resource_index=1
    )

    first = api_client.delete(f"/api/v1/debug-sessions/{session_a}", headers=CLIENT_HEADERS)
    second = api_client.delete(f"/api/v1/debug-sessions/{session_a}", headers=CLIENT_HEADERS)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert second.json()["state"] == "closed"
    assert _lease_state(sync_engine, session_a)["released_at"] is not None
    assert _lease_state(sync_engine, session_b)["released_at"] is None, (
        "关闭 A 不得释放 B 的租约"
    )
    assert _active_lease_count(sync_engine, resource_b) == 1
