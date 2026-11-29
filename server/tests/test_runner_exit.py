"""Runner exit dispatch belongs to the application lifecycle coordinator."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.domain import runs as runs_mod
from app.services import runner_exit


class _Session:
    def __init__(self, row):
        self.row = row

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def execute(self, *_args, **_kwargs):
        return self

    def mappings(self):
        return self

    def first(self):
        return self.row


def test_debug_runner_exit_is_dispatched_to_debug_session(monkeypatch, tmp_path):
    closed = []

    async def _close(session_id, *, reason):
        closed.append((session_id, reason))

    monkeypatch.setattr(runner_exit, "get_sessionmaker", lambda: lambda: _Session(None))
    monkeypatch.setattr(runner_exit.debug_session, "close_session", _close)

    asyncio.run(
        runner_exit.handle_runner_exit("debug-session-id", 0, artifacts_dir=tmp_path)
    )

    assert closed == [("debug-session-id", "runner_exit")]


def test_test_run_exit_uses_shared_run_finalizer(monkeypatch, tmp_path):
    finalized = []
    row = {
        "project_id": "project-id",
        "state": "running",
        "cancel_requested_at": None,
    }

    async def _finalize(**kwargs):
        finalized.append(kwargs)

    monkeypatch.setattr(runner_exit, "get_sessionmaker", lambda: lambda: _Session(row))
    monkeypatch.setattr(
        runner_exit,
        "map_exit_code",
        lambda _code: SimpleNamespace(
            state=runs_mod.STATE_COMPLETED, outcome="passed", reason_code=None
        ),
    )
    monkeypatch.setattr(runner_exit.run_lifecycle, "finalize_run", _finalize)

    asyncio.run(
        runner_exit.handle_runner_exit("run-id", 0, artifacts_dir=tmp_path)
    )

    assert len(finalized) == 1
    assert finalized[0]["run_id"] == "run-id"
    assert finalized[0]["project_id"] == "project-id"
    assert finalized[0]["artifacts_dir"] == tmp_path
    assert finalized[0]["release_lease_reason"] == "runner_exit"
