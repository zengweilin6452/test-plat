"""调试会话的业务服务（自 routers/debug.py 迁入，P2-03 分层）。

职责边界
--------
只放「没有 HTTP 语义的会话业务与进程内状态」：

- viewer 端口登记表（internal ready 上报的落点，代理/WS 读它）；
- runner 进程管理（进程表 + 命令行兜底扫描 + 跨 loop 拉起）；
- 会话关闭编排（幂等）：控制权归还 -> state=closed -> 释放租约 -> 审计；
- 框选验证凭证的进程内凭证库（发放 / 校验消费 / 按会话作废）。

HTTP 层（端点、vendor 代理 _forward、WS 透传、视图投影）留在
routers/debug.py。进程内 dict 由本模块持有，路由层经别名导入共享**同一
对象**（单进程 uvicorn 口径，多 worker 部署要换共享存储）。
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import os
import re
import secrets
import signal
import subprocess
import sys
import time
import uuid as uuid_mod
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..errors import ApiError, conflict
from ..integrations import leases as local_leases

logger = logging.getLogger(__name__)
CLIENT_IDLE_SECONDS = 120
BROWSER_ACTOR_PREFIX = "debug-browser:"

#: opening 会话超过这个时长仍没有 viewer 端口、且 runner 进程已不存在时，
#: 判定为启动失败（viewer 冷启动实测约 3–15s，60s 留足抖动余量）。
DEBUG_OPENING_GRACE_SECONDS = 60
#: runner 进程探活结果缓存（秒）：GET /debug-sessions 轮询会频繁触发，
#: 避免每次都为同一会话跑一遍 PowerShell。
_RUNNER_LIVENESS_TTL_SECONDS = 3.0
_RUNNER_LIVENESS: dict[str, tuple[float, bool | None]] = {}

#: 进程内 viewer 端口表：{session_id: port}，ready 上报时写入，关闭时删除。
READY_PORTS: dict[str, int] = {}

#: 框选验证凭证有效期（秒）。验证只证明「发凭证那一刻画面上唯一命中」，
#: 窗口内必须完成登记，否则重新验证（阈值/框选/画面都可能已经变了）。
CROP_VERIFICATION_TTL_SECONDS = 120.0
#: 进程内验证凭证：token -> {session_id, snapshot_id, region, threshold, expires_at}。
#: 单进程 uvicorn 下与 READY_PORTS 同口径：多 worker 部署要换成共享存储。
CROP_VERIFICATIONS: dict[str, dict[str, Any]] = {}

#: 直接操控：平台代浏览器持有 vendor 控制权 token；浏览器永远拿不到 token。
#: 与 READY_PORTS/CROP_VERIFICATIONS 同口径，多 worker 部署需换共享存储。
CONTROL_TOKENS: dict[str, str] = {}
#: 每会话最多一条手势 WS（vendor 侧每设备同时只允许一个手势）。
GESTURE_CLIENTS: dict[str, int] = {}


# --------------------------------------------------------------------------- #
# viewer 端口登记
# --------------------------------------------------------------------------- #
def register_viewer_port(session_id: str, port: int) -> None:
    """internal ready 端点回报的 viewer 端口登记（进程内表，见模块 docstring）。"""
    READY_PORTS[str(session_id)] = int(port)


# --------------------------------------------------------------------------- #
# runner 进程管理
# --------------------------------------------------------------------------- #
def find_runner_pid_by_run_id(run_id: str) -> int | None:
    """进程表丢失（API 重启过）时按命令行找该 run_id 的 runner 进程。

    spawn 的命令行固定是 `python -m testdock_runner ... --run-id <run_id>`，
    所以限定 python 进程名——否则扫描进程（powershell）自己的命令行也含
    脚本文本，会把扫描器本身当成 runner。
    """
    # Interpolate only a validated UUID into the process query.
    run_id = str(uuid_mod.UUID(run_id))
    runner = r'(^|\s)-m\s+"?testdock_runner"?\s+"?debug"?(\s|$)'
    marker = rf'(^|\s)--run-id\s+"?{run_id}"?(\s|$)'
    if os.name == "nt":
        script = (
            "Get-CimInstance Win32_Process | Where-Object { "
            "$_.Name -like 'python*' "
            "-and $_.CommandLine "
            f"-and $_.CommandLine -match '{runner}' "
            f"-and $_.CommandLine -match '{marker}' }} "
            "| ForEach-Object { $_.ProcessId }"
        )
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "$ErrorActionPreference='Stop'; " + script],
            capture_output=True, text=True, timeout=10, check=True,
        )
        candidates = completed.stdout.split()
    else:
        completed = subprocess.run(
            ["ps", "-eo", "pid=,args="], capture_output=True, text=True, timeout=10, check=True,
        )
        candidates = [
            line.split(None, 1)[0]
            for line in completed.stdout.splitlines()
            if re.search(runner, line) and re.search(marker, line)
        ]
    return next((int(pid) for pid in candidates if int(pid) != os.getpid()), None)


def terminate_runner_blocking(run_id: str) -> None:
    """杀 runner 进程树（同步 subprocess，避开 Selector loop 不支持子进程的限制）。

    spawn._PROCESSES 是进程内表，API 重启后为空——只查它的话，重启前 spawn 的
    runner 会漏杀，成为持有本地设备锁的孤儿（新会话 runner 全部 DeviceBusy，
    reason=local_lease_busy）。所以进程表没有时按命令行兜底扫描。
    """
    from ..runner import spawn as spawn_mod

    proc = spawn_mod.get_process(str(run_id))
    pid = proc.pid if proc is not None else None
    if pid is None:
        pid = find_runner_pid_by_run_id(str(run_id))
    if pid:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(pid)],
                capture_output=True, timeout=10, check=True,
            )
        else:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(os.getpgid(pid), signal.SIGKILL)
        if proc is not None:
            proc.process.wait(timeout=10)
        elif find_runner_pid_by_run_id(str(run_id)) is not None:
            raise RuntimeError("调试 runner 仍在运行")
    spawn_mod._PROCESSES.pop(str(run_id), None)


def spawn_runner_threadsafe(**kwargs) -> int:
    """在独立线程 + Proactor loop 里 spawn runner。

    请求处理器跑在 Selector loop（psycopg 异步需要），而 Windows 的
    asyncio.create_subprocess_exec 只有 Proactor loop 支持；跨 loop 子进程
    归属也不对，所以在专用线程里起一个短命 Proactor loop 完成拉起。
    """
    import threading

    from ..runner import spawn as spawn_mod

    result: dict[str, Any] = {}

    def _run() -> None:
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

        async def _inner() -> None:
            result["pid"] = await spawn_mod.spawn_runner(**kwargs)

        try:
            asyncio.run(_inner())
        except Exception as exc:  # noqa: BLE001
            result["error"] = exc

    thread = threading.Thread(target=_run, name="debug-spawn", daemon=True)
    thread.start()
    thread.join(timeout=30.0)
    if "error" in result:
        raise result["error"]
    if "pid" not in result:
        raise RuntimeError("runner 拉起超时（30s）")
    return int(result["pid"])


# --------------------------------------------------------------------------- #
# 审计 / 占用者 / 会话关闭
# --------------------------------------------------------------------------- #
async def audit(
    session: AsyncSession,
    *,
    project_id: str,
    action: str,
    entity_id: str,
    changes: dict[str, Any],
) -> None:
    await session.execute(
        text(
            """
            INSERT INTO audit_events (
                id, project_id, actor_ref, action, entity_type, entity_id,
                request_id, changes
            ) VALUES (
                CAST(:id AS uuid), CAST(:pid AS uuid), :actor, :action, 'debug_session',
                CAST(:eid AS uuid), :rid, CAST(:changes AS jsonb)
            )
            """
        ),
        {
            "id": str(uuid_mod.uuid4()),
            "pid": str(project_id),
            "actor": str(changes.get("actor_ref") or "web-client"),
            "action": action,
            "eid": str(entity_id),
            "rid": uuid_mod.uuid4().hex,
            "changes": json.dumps(changes, ensure_ascii=False, default=str),
        },
    )


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def public_holder_id(value: Any) -> str | None:
    """占用者标识的公开形态：浏览器身份只显示「浏览器调试」，不泄露 uuid。"""
    text_value = str(value or "")
    if not text_value:
        return None
    if text_value.startswith(BROWSER_ACTOR_PREFIX):
        return "浏览器调试"
    return text_value


def holder_public_view(
    row: dict[str, Any], *, browser_actor: str | None = None
) -> dict[str, Any]:
    """把 busy_holder 的原始行翻译成前端可解释的占用说明。

    只使用已有数据：租约通道决定 kind，debug_sessions/device_checks 提供
    操作者与状态。**不包含** fencing token、控制 token 或浏览器 uuid。
    """
    debug_session_id = row.get("debug_session_id")
    check_id = row.get("check_id")
    run_id = row.get("run_id")
    if debug_session_id:
        kind = "debug"
    elif check_id:
        kind = "check"
    else:
        kind = "run"

    actor = row.get("actor_ref")
    same_browser = bool(browser_actor and actor == browser_actor)
    if same_browser:
        owner = "当前浏览器"
    elif kind == "debug" and isinstance(actor, str) and actor.startswith(BROWSER_ACTOR_PREFIX):
        owner = "其他浏览器调试会话"
    elif kind == "debug":
        owner = public_holder_id(actor) or "其他操作者"
    elif kind == "run":
        owner = "测试运行"
    else:
        owner = "设备检查"

    stale = bool(row.get("stale"))
    # 只有「可证明已失效的调试会话」允许由服务端安全回收。运行/检查租约即使
    # 心跳到期也仍有 runner/子进程可能正在操作设备，不能在这里承诺可接管。
    reclaimable = kind == "debug" and stale

    if kind == "debug":
        if reclaimable:
            next_action = "retry_reconnect"
        elif same_browser:
            next_action = "resume_session"
        else:
            next_action = "wait_for_release"
    elif kind == "run":
        next_action = "wait_for_run"
    elif kind == "check":
        next_action = "wait_for_check"
    else:
        next_action = "retry_reconnect"

    return {
        "kind": kind,
        "run_id": str(run_id) if run_id else None,
        "debug_session_id": str(debug_session_id) if debug_session_id else None,
        "check_id": str(check_id) if check_id else None,
        "check_kind": row.get("check_kind"),
        "check_state": row.get("check_state"),
        "debug_state": row.get("debug_state"),
        "holder_id": public_holder_id(row.get("holder_id")),
        "owner": owner,
        "is_current_browser": same_browser,
        "display_id": row.get("display_id"),
        "started_at": _iso(row.get("lease_created_at")),
        "expires_at": _iso(row.get("lease_expires_at")),
        "session_expires_at": _iso(row.get("debug_expires_at")),
        "lease_remaining_seconds": row.get("lease_remaining_seconds"),
        "stale": stale,
        "reclaimable": reclaimable,
        "next_action": next_action,
    }


async def busy_holder(session: AsyncSession, serial: str) -> dict[str, Any] | None:
    """设备当前占用信息，适用于同一序列号在多个项目中的登记。"""
    row = (
        await session.execute(
            text(
                """
                SELECT rl.project_id, rl.resource_id,
                       rl.run_id, rl.debug_session_id, rl.check_id, rl.holder_id,
                       rl.created_at AS lease_created_at,
                       rl.expires_at AS lease_expires_at,
                       GREATEST(
                         0, EXTRACT(EPOCH FROM (rl.expires_at - now()))
                       )::int AS lease_remaining_seconds,
                       dc.kind AS check_kind, dc.state AS check_state,
                       ds.state AS debug_state, ds.actor_ref,
                       ds.created_at AS debug_created_at,
                       ds.expires_at AS debug_expires_at,
                       (
                         rl.expires_at <= now()
                         OR (
                           rl.debug_session_id IS NOT NULL
                           AND (
                             ds.id IS NULL OR ds.expires_at <= now()
                             OR ds.state NOT IN ('opening', 'active')
                           )
                         )
                       ) AS stale,
                       er.resource_key AS display_id,
                       er.status AS resource_status
                  FROM resource_leases rl
                  JOIN execution_resources er ON er.id = rl.resource_id
                  LEFT JOIN debug_sessions ds ON ds.id = rl.debug_session_id
                  LEFT JOIN device_checks dc ON dc.id = rl.check_id
                 WHERE er.resource_key = :serial
                   AND rl.released_at IS NULL
                 ORDER BY rl.created_at DESC
                 LIMIT 1
                """
            ),
            {"serial": serial},
        )
    ).mappings().first()
    return dict(row) if row else None


# --------------------------------------------------------------------------- #
# 本机残留 runner / 锁文件（只处理可明确归属且已失效的进程）
# --------------------------------------------------------------------------- #
_RUNNER_MODULE_RE = re.compile(r"(?:^|\s)-m\s+\"?testdock_runner\"?(?:\s|$)")
_DEBUG_RUNNER_RE = re.compile(
    r"(?:^|\s)-m\s+\"?testdock_runner\"?\s+\"?debug\"?(?:\s|$)"
)
_RUN_ID_ARG_RE = re.compile(r"--run-id\s+\"?([0-9a-fA-F-]{36})\"?")
_SERIAL_ARG_RE = re.compile(r"--serial\s+\"?([^\s\"']+)\"?")


def _device_lock_file(serial: str) -> Path:
    """与 runner 侧 LocalDeviceLock 完全一致的锁文件位置。"""
    override = os.environ.get("TESTDOCK_DEVICE_LOCK_DIR")
    base = Path(override) if override else settings.runtime_dir / "device-locks"
    digest = hashlib.sha256(serial.encode("utf-8")).hexdigest()[:24]
    return base / (digest + ".lock")


def _read_lock_pid(path: Path) -> int | None:
    try:
        raw = path.read_text(encoding="utf-8").strip()
        return int(raw.split()[0]) if raw else None
    except (OSError, ValueError):
        return None


def _release_lock_file(path: Path) -> None:
    with contextlib.suppress(OSError):
        path.unlink()


def _process_command_line(pid: int) -> str | None:
    """读取指定 pid 的命令行；读不到返回 None（调用方据此放弃杀进程）。"""
    try:
        if os.name == "nt":
            # 强制 UTF-8 输出：否则非 ASCII 路径会按 OEM 编码返回，解码后
            # 连 testdock_runner 标记都可能对不上，导致把活 runner 误判成
            # pid 复用而删锁（并发风险）。
            script = (
                "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
                "(Get-CimInstance Win32_Process -Filter \"ProcessId = %d\").CommandLine"
                % int(pid)
            )
            completed = subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
        else:
            completed = subprocess.run(
                ["ps", "-p", str(int(pid)), "-o", "args="],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if completed.returncode != 0:
        return None
    return (completed.stdout or "").strip() or None


def terminate_pid_tree(pid: int, *, serial: str, run_id: str) -> None:
    """只杀仍匹配该设备/会话的 runner 进程树；绝不按进程名杀 adb。

    进程可能在第一次探活后退出并发生 PID 复用，因此杀前再核对一次
    module/serial/run-id。杀后若原 runner 仍活着或身份无法确认，抛错让
    调用方保留本地锁，不能在旧 runner 仍活着时放行新会话。
    """
    command = _process_command_line(int(pid))
    serial_match = _SERIAL_ARG_RE.search(command or "")
    run_match = _RUN_ID_ARG_RE.search(command or "")
    if (
        command is None
        or _DEBUG_RUNNER_RE.search(command) is None
        or serial_match is None
        or serial_match.group(1) != serial
        or run_match is None
        or run_match.group(1).lower() != str(run_id).lower()
    ):
        raise RuntimeError("runner 进程身份已变化或无法确认；保留设备锁")

    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(int(pid))],
            capture_output=True,
            timeout=10,
            check=False,
        )
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(os.getpgid(int(pid)), signal.SIGKILL)

    if local_leases._pid_alive(int(pid)):
        command = _process_command_line(int(pid))
        serial_match = _SERIAL_ARG_RE.search(command or "")
        run_match = _RUN_ID_ARG_RE.search(command or "")
        still_same_runner = (
            command is not None
            and _DEBUG_RUNNER_RE.search(command) is not None
            and serial_match is not None
            and serial_match.group(1) == serial
            and run_match is not None
            and run_match.group(1).lower() == str(run_id).lower()
        )
        if command is None or still_same_runner:
            raise RuntimeError("无法确认旧调试 runner 已停止；保留设备锁")


async def reclaim_stale_local_holder(
    session: AsyncSession, *, serial: str
) -> dict[str, Any] | None:
    """在创建调试会话前处理本机锁残留。

    安全边界：
      * 锁文件 pid 已死 -> 删除残留锁，不杀任何进程；
      * pid 活着但不是 testdock_runner（pid 被复用）-> 只删锁文件；
      * 是 testdock_runner 且 --serial 匹配本设备，但它的 run_id 已没有
        活动租约 -> 这是可证明失效的孤儿，按 pid 杀进程树并删锁；
      * 其余情况（读不到命令行 / 不属于本设备 / 租约仍有效）-> 不杀、
        不删，返回占用说明让调用方拒绝并解释。
    """
    path = _device_lock_file(serial)
    if not path.exists():
        return None
    pid = _read_lock_pid(path)
    if pid is None:
        # 锁文件无法解析 pid：runner 侧本来也按 stale 处理，这里直接清掉。
        _release_lock_file(path)
        return {"reclaimed": True, "reason": "stale_lock_unreadable"}

    if not local_leases._pid_alive(pid):
        _release_lock_file(path)
        return {"reclaimed": True, "pid": pid, "reason": "stale_lock_owner_dead"}

    command = await asyncio.to_thread(_process_command_line, pid)
    if command is None:
        # 读命令行失败可能只是进程刚好退出；再探一次存活，死了就清锁。
        if not local_leases._pid_alive(pid):
            _release_lock_file(path)
            return {"reclaimed": True, "pid": pid, "reason": "stale_lock_owner_dead"}
        return {
            "reclaimed": False,
            "holder": {
                "kind": "local_process",
                "holder_pid": pid,
                "owner": "未退出的采集进程",
                "stale": False,
                "reclaimable": False,
                "next_action": "wait_for_cleanup",
            },
        }

    if _RUNNER_MODULE_RE.search(command) is None:
        # pid 被无关进程复用：锁文件是残留，删锁即可，绝不杀这个进程。
        _release_lock_file(path)
        return {"reclaimed": True, "pid": pid, "reason": "stale_lock_pid_reused"}

    if _DEBUG_RUNNER_RE.search(command) is None:
        # 其他 testdock_runner 模式（run/check/readiness/perf）不由 debug 创建
        # 路径接管；即使租约状态异常，也交给各自的 reconciler 处理。
        return {
            "reclaimed": False,
            "holder": {
                "kind": "local_process",
                "holder_pid": pid,
                "owner": "其他测试运行进程",
                "stale": False,
                "reclaimable": False,
                "next_action": "wait_for_cleanup",
            },
        }

    serial_match = _SERIAL_ARG_RE.search(command)
    if serial_match is None or serial_match.group(1) != serial:
        return {
            "reclaimed": False,
            "holder": {
                "kind": "local_process",
                "holder_pid": pid,
                "owner": "其他设备的采集进程",
                "stale": False,
                "reclaimable": False,
                "next_action": "wait_for_cleanup",
            },
        }

    run_match = _RUN_ID_ARG_RE.search(command)
    if run_match is None:
        return {
            "reclaimed": False,
            "holder": {
                "kind": "local_process",
                "holder_pid": pid,
                "owner": "未退出的采集进程",
                "stale": False,
                "reclaimable": False,
                "next_action": "wait_for_cleanup",
            },
        }
    try:
        run_id = str(uuid_mod.UUID(run_match.group(1)))
    except ValueError:
        # 命令行里的 --run-id 不是合法 UUID：无法证明归属，不杀。
        return {
            "reclaimed": False,
            "holder": {
                "kind": "local_process",
                "holder_pid": pid,
                "owner": "未退出的采集进程",
                "stale": False,
                "reclaimable": False,
                "next_action": "wait_for_cleanup",
            },
        }

    live = (
        await session.execute(
            text(
                """
                SELECT 1 FROM resource_leases
                 WHERE released_at IS NULL
                   AND (
                     run_id = CAST(:rid AS uuid)
                     OR debug_session_id = CAST(:rid AS uuid)
                   )
                 LIMIT 1
                """
            ),
            {"rid": run_id},
        )
    ).first()
    if live is not None:
        # 该 runner 仍对应一条活动租约：设备确实被占用，不能动它。
        return {
            "reclaimed": False,
            "holder": {
                "kind": "local_process",
                "holder_pid": pid,
                "run_id": run_id,
                "owner": "仍在运行的采集进程",
                "stale": False,
                "reclaimable": False,
                "next_action": "wait_for_cleanup",
            },
        }

    await asyncio.to_thread(terminate_pid_tree, pid, serial=serial, run_id=run_id)
    _release_lock_file(path)
    _RUNNER_LIVENESS.pop(str(run_id), None)
    return {"reclaimed": True, "pid": pid, "run_id": run_id, "reason": "stale_runner"}


async def has_live_runner(session_id: str) -> bool | None:
    """调试会话的 runner 是否还活着。

    返回 None 表示无法判定（扫描失败）——调用方必须按「可能还活着」处理，
    绝不因为一次扫描失败就回收仍在操作的会话。
    """
    sid = str(session_id)
    now = time.monotonic()
    cached = _RUNNER_LIVENESS.get(sid)
    if cached is not None and now - cached[0] < _RUNNER_LIVENESS_TTL_SECONDS:
        return cached[1]

    from ..runner import spawn as spawn_mod

    if spawn_mod.get_process(sid) is not None:
        _RUNNER_LIVENESS[sid] = (now, True)
        return True
    try:
        pid = await asyncio.to_thread(find_runner_pid_by_run_id, sid)
    except (OSError, subprocess.SubprocessError, ValueError, RuntimeError):
        # 扫描失败不等于进程死了：缓存「无法判定」，短时间内不重复跑扫描。
        _RUNNER_LIVENESS[sid] = (now, None)
        return None
    alive: bool | None = pid is not None
    _RUNNER_LIVENESS[sid] = (now, alive)
    return alive


async def _forward(
    session_id: str,
    method: str,
    path: str,
    *,
    json_body: Any = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    """vendor 请求通道（与路由层 _forward 同形，端口查 READY_PORTS）。

    服务层的关闭/控制权释放需要对 vendor 发请求；与路由层分开存在是为了
    不让 services 反向 import routers。上游不可达 -> 503 viewer_unavailable。
    """
    port = READY_PORTS.get(str(session_id))
    if port is None:
        raise ApiError(
            503,
            "viewer_unavailable",
            "viewer 上游不可达：会话未激活或端口未回报",
            {"session_id": str(session_id)},
        )
    url = f"http://127.0.0.1:{port}{path}"
    try:
        async with httpx.AsyncClient(timeout=30.0, trust_env=False) as client:
            upstream = await client.request(method, url, json=json_body, headers=headers)
    except (httpx.HTTPError, OSError) as exc:
        raise ApiError(
            503,
            "viewer_unavailable",
            f"viewer 上游不可达：{exc.__class__.__name__}",
            {"session_id": str(session_id)},
        ) from exc
    return upstream


async def release_control(session_id: str) -> None:
    """尽力释放 vendor 控制权并清掉本地 token；会话关闭/清理共用。

    调用处在 suppress 里，vendor 不可达时静默放弃（与迁移前行为一致）。
    """
    sid = str(session_id)
    token = CONTROL_TOKENS.pop(sid, None)
    GESTURE_CLIENTS.pop(sid, None)
    if not token:
        return
    with contextlib.suppress(Exception):
        await _forward(
            sid,
            "POST",
            "/api/v1/control",
            headers={"X-Viewer-Control": token},
            json_body={"enabled": False},
        )


async def close_session(
    session_id: str, *, reason: str, stop_runner: bool = False,
    stale_only: bool = False, token: int | None = None,
    orphan_confirmed: bool = False,
) -> dict[str, Any] | None:
    """在同一事务中关闭会话和它持有的租约。异常路径先确认 runner 停止。

    orphan_confirmed=True 只由 reconciler 在「active 会话没有 viewer 端口且
    runner 进程已确认不存在」时传入；行锁内会再检查一次 viewer 端口是否刚
    被 runner 重新登记，避免和正在恢复的 runner 抢设备。
    """
    from ..db import get_sessionmaker
    from ..domain import leases as leases_mod

    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        async with session.begin():
            row = (
                await session.execute(
                    text(
                        """
                        SELECT id, project_id, state, expires_at <= now() AS expired
                          FROM debug_sessions WHERE id = CAST(:sid AS uuid)
                          FOR UPDATE
                        """
                    ),
                    {"sid": str(session_id)},
                )
            ).mappings().first()
            if row is None:
                return None
            terminal = row["state"] in ("closed", "lost")
            lease = await leases_mod.live_lease_for_debug(session, session_id)
            if token is not None and not terminal and (
                lease is None or token != lease["fencing_token"]
            ):
                from ..errors import fence_mismatch

                raise fence_mismatch(session_id, token)
            if orphan_confirmed and (
                row["state"] not in ("opening", "active")
                or READY_PORTS.get(str(session_id)) is not None
            ):
                # runner 在扫描与加锁之间重新登记了 viewer 端口：它又活了，
                # 这次回收作废，不能把一个刚恢复的会话判死。
                return {"id": str(session_id), "state": row["state"]}
            if stale_only and not (
                row["expired"] or terminal or lease is None or lease["expired"]
                or row["state"] == "closing" or orphan_confirmed
            ):
                return {"id": str(session_id), "state": row["state"]}
            if stop_runner and (not terminal or lease is not None):
                try:
                    await asyncio.to_thread(terminate_runner_blocking, str(session_id))
                except (OSError, subprocess.SubprocessError, RuntimeError):
                    logger.warning("无法确认调试 runner %s 已停止", session_id, exc_info=True)
                    raise conflict(
                        "debug_cleanup_pending",
                        "暂时无法确认旧调试进程已经停止。设备仍受保护，请稍候刷新设备状态。",
                    ) from None
            if not terminal:
                state = "lost" if stale_only else "closed"
                await session.execute(
                    text(
                        """
                        UPDATE debug_sessions
                           SET state = :state, closed_at = now()
                         WHERE id = CAST(:sid AS uuid)
                        """
                    ),
                    {"sid": str(session_id), "state": state},
                )
            else:
                state = row["state"]
            if lease is not None:
                await leases_mod.release_lease_for_debug(
                    session, debug_session_id=str(session_id), reason=reason,
                    token=lease["fencing_token"],
                )
            if not terminal:
                await audit(
                    session,
                    project_id=str(row["project_id"]),
                    action="debug_session_closed",
                    entity_id=str(session_id),
                    changes={"reason": reason},
                )
            elif lease is not None:
                # 会话早已是终态，这里只是补释放残留租约。用不同 action，
                # 避免覆盖用户看到的真实关闭原因（last_close_reason 只读
                # debug_session_closed）。
                await audit(
                    session,
                    project_id=str(row["project_id"]),
                    action="debug_lease_released",
                    entity_id=str(session_id),
                    changes={"reason": reason},
                )
    drop_crop_verifications(str(session_id))
    await release_control(str(session_id))
    READY_PORTS.pop(str(session_id), None)
    _RUNNER_LIVENESS.pop(str(session_id), None)
    return {"id": str(session_id), "state": state}


async def reconcile_debug_sessions(*, serial: str | None = None, session_id: str | None = None) -> None:
    """回收过期/不一致/孤儿调试会话，关闭前在行锁下重查。

    判定分三类：
      1. 终态（closed/lost）却还挂着租约 —— 释放租约；
      2. 非终态但已过期 / 无租约 / 租约过期 / closing —— 关闭并释放；
      3. 非终态、租约仍有效，但本进程没有 viewer 端口登记：
         - active：会话曾经就绪过，没有端口只可能是 API 重启或 runner 已死。
           用 runner 进程探活判定；确认进程不存在才回收（API 重启后仍活着的
           runner 会在下一次心跳重新登记端口，探活会看到它）。
         - opening：给 viewer 冷启动留 60s 宽限，超时且进程不存在才算启动失败。
    第 3 类是本轮修复的核心：它让「页面刷新/API 重启后 active 会话没有
    viewer、重新连接永远无效」有确定的自动恢复路径，而不是干等 120s 租约过期。
    """
    from ..db import get_sessionmaker

    async with get_sessionmaker()() as session:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT ds.id, ds.state, ds.created_at,
                           ds.expires_at <= now() AS expired,
                           rl.id AS lease_id,
                           COALESCE(rl.expires_at <= now(), false) AS lease_expired,
                           GREATEST(
                             0, EXTRACT(EPOCH FROM (rl.expires_at - now()))
                           )::int AS lease_remaining
                      FROM debug_sessions ds
                      JOIN execution_resources er ON er.id = ds.resource_id
                      LEFT JOIN resource_leases rl
                             ON rl.debug_session_id = ds.id AND rl.released_at IS NULL
                     WHERE (CAST(:serial AS text) IS NULL OR er.resource_key = :serial)
                       AND (CAST(:sid AS uuid) IS NULL OR ds.id = CAST(:sid AS uuid))
                       AND (
                         ds.state NOT IN ('closed', 'lost')
                         OR rl.id IS NOT NULL
                       )
                    """
                ),
                {"serial": serial, "sid": session_id},
            )
        ).mappings().all()

    now = datetime.now(UTC)
    for row in rows:
        sid = str(row["id"])
        state = row["state"]
        terminal = state in ("closed", "lost")

        if terminal:
            if row["lease_id"] is None:
                continue
            reason, orphan = "debug_expired", False
        elif (
            state == "closing"
            or row["expired"]
            or row["lease_id"] is None
            or row["lease_expired"]
        ):
            reason, orphan = "debug_expired", False
        elif state == "active":
            # 心跳（runner 每 10s 一次）会把租约续到默认 120s；剩余明显低于
            # 90s 说明最近 30s 没有心跳。端口在 + 心跳新鲜才直接放行；否则
            # 做进程探活——覆盖「API 重启丢了端口表」和「runner 已死但端口
            # 仍留在内存表」两种「重连永远无效」的场景。
            remaining = row["lease_remaining"]
            heartbeat_fresh = remaining is not None and int(remaining) > 90
            if READY_PORTS.get(sid) is not None and heartbeat_fresh:
                continue
            alive = await has_live_runner(sid)
            if alive is not False:
                # 仍活着（或无法判定）：保留。活着的 runner 会重新登记端口。
                continue
            reason, orphan = "runner_exit", True
        elif state == "opening":
            created_at = row["created_at"]
            if created_at is not None and created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=UTC)
            age = (now - created_at).total_seconds() if created_at is not None else 0.0
            if age < DEBUG_OPENING_GRACE_SECONDS:
                continue
            alive = await has_live_runner(sid)
            if alive is not False:
                continue
            reason, orphan = "spawn_timeout", True
        else:
            continue

        if orphan:
            # READY_PORTS 是进程内缓存，runner 崩溃时可能留下旧端口。
            # 对 active/opening 都只在进程已确认不存在后清掉旧值；若新 runner
            # 此后重新 ready，close_session 会在行锁内看到新端口并取消回收。
            READY_PORTS.pop(sid, None)

        try:
            await close_session(
                sid,
                reason=reason,
                stop_runner=True,
                stale_only=True,
                orphan_confirmed=orphan,
            )
        except ApiError as exc:
            if exc.code != "debug_cleanup_pending":
                raise


async def last_close_reason(session: AsyncSession, session_id: str) -> str | None:
    """会话关闭原因（审计里的最新一条 debug_session_closed）。

    会话行没有 reason 列；关闭路径（client_closed / runner_exit / spawn_failed /
    local_lease_busy…）都写审计，detail 据此给前端一个可行动的失败原因。
    """
    row = (
        await session.execute(
            text(
                """
                SELECT changes FROM audit_events
                 WHERE entity_type = 'debug_session'
                   AND entity_id = CAST(:sid AS uuid)
                   AND action = 'debug_session_closed'
                 ORDER BY created_at DESC
                 LIMIT 1
                """
            ),
            {"sid": str(session_id)},
        )
    ).mappings().first()
    if row is None or row["changes"] is None:
        return None
    changes = row["changes"]
    if isinstance(changes, str):
        try:
            changes = json.loads(changes)
        except ValueError:
            return None
    reason = changes.get("reason") if isinstance(changes, dict) else None
    return str(reason) if reason else None


# --------------------------------------------------------------------------- #
# 框选验证凭证库
# --------------------------------------------------------------------------- #
def prune_crop_verifications() -> None:
    now = time.monotonic()
    for token in [t for t, rec in CROP_VERIFICATIONS.items() if rec["expires_at"] <= now]:
        CROP_VERIFICATIONS.pop(token, None)


def drop_crop_verifications(session_id: str) -> None:
    """会话关闭即作废该会话的全部验证凭证（按 session 清，不动别的会话）。

    TTL 只是兜底：会话已经关了，凭证再"没过期"也不能证明当前画面仍然成立。
    """
    target = str(session_id)
    for token in [
        t for t, rec in CROP_VERIFICATIONS.items() if rec["session_id"] == target
    ]:
        CROP_VERIFICATIONS.pop(token, None)


def issue_crop_verification(
    *, session_id: str, snapshot_id: str, region: list[int], threshold: float
) -> str:
    """发放一次性登记凭证：绑定验证时的会话、新快照、命中框与阈值。"""
    prune_crop_verifications()
    token = secrets.token_urlsafe(24)
    CROP_VERIFICATIONS[token] = {
        "session_id": str(session_id),
        "snapshot_id": str(snapshot_id),
        "region": [int(value) for value in region],
        "threshold": float(threshold),
        "expires_at": time.monotonic() + CROP_VERIFICATION_TTL_SECONDS,
    }
    return token


def reject_unverified(reason: str, **extra: Any) -> ApiError:
    return conflict(
        "crop_not_verified",
        "框选尚未验证通过，不能登记模板：" + reason + "。请用当前画面重新验证框选。",
        extra,
    )


def consume_crop_verification(
    *, token: Any, session_id: str, snapshot_id: str, region: list[int], threshold: float
) -> None:
    """校验并消费凭证：只有「刚刚用新画面唯一命中」的那次验证能解锁登记。

    任何一项不一致（会话 / 快照 / 框选 / 阈值）都按未验证处理，且**不消费**
    凭证，让客户端带着正确参数重试；命中后立即作废（一次性）。
    """
    prune_crop_verifications()
    if not isinstance(token, str) or not token:
        raise reject_unverified("缺少验证凭证")
    record = CROP_VERIFICATIONS.get(token)
    if record is None:
        raise reject_unverified("验证凭证已失效（已使用或已过期）")
    if record["session_id"] != str(session_id):
        raise reject_unverified("验证凭证属于另一个调试会话")
    if record["snapshot_id"] != str(snapshot_id):
        raise reject_unverified("快照与验证时不同（验证基于最新捕获的画面）")
    if record["region"] != [int(value) for value in region]:
        raise reject_unverified("框选区域与验证时不同")
    if abs(record["threshold"] - float(threshold)) > 1e-9:
        raise reject_unverified("阈值与验证时不同")
    CROP_VERIFICATIONS.pop(token, None)


__all__ = [
    "CONTROL_TOKENS",
    "CROP_VERIFICATION_TTL_SECONDS",
    "CROP_VERIFICATIONS",
    "GESTURE_CLIENTS",
    "READY_PORTS",
    "DEBUG_OPENING_GRACE_SECONDS",
    "busy_holder",
    "close_session",
    "consume_crop_verification",
    "drop_crop_verifications",
    "find_runner_pid_by_run_id",
    "has_live_runner",
    "holder_public_view",
    "issue_crop_verification",
    "last_close_reason",
    "prune_crop_verifications",
    "public_holder_id",
    "reclaim_stale_local_holder",
    "register_viewer_port",
    "reject_unverified",
    "release_control",
    "spawn_runner_threadsafe",
    "terminate_pid_tree",
    "terminate_runner_blocking",
]
