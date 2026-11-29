"""Application-level coordination for runner process exit.

A runner process does not know whether its ID belongs to a test run or a
debug session. This service resolves that ownership and delegates to the
corresponding lifecycle owner.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text

from ..db import get_sessionmaker
from ..domain import runs as runs_mod
from ..integrations.mobile_auto import map_exit_code
from . import debug_session, run_lifecycle


async def handle_runner_exit(
    run_id: str, code: int | None, *, artifacts_dir: Path | str
) -> None:
    """Finalize the run or close the debug session identified by ``run_id``."""
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        row = (
            await session.execute(
                text(
                    "SELECT project_id, state, cancel_requested_at "
                    "FROM test_runs WHERE id = :id"
                ),
                {"id": run_id},
            )
        ).mappings().first()

    if row is None:
        await debug_session.close_session(run_id, reason="runner_exit")
        return
    if row["state"] in runs_mod.TERMINAL_STATES:
        return

    mapped = map_exit_code(code)
    state, outcome, reason = mapped.state, mapped.outcome, mapped.reason_code
    if state != runs_mod.STATE_COMPLETED and row["cancel_requested_at"] is not None:
        # A requested cancellation is not an infrastructure failure.
        state, outcome, reason = runs_mod.STATE_CANCELLED, None, "cancel_requested"

    await run_lifecycle.finalize_run(
        run_id=run_id,
        state=state,
        outcome=outcome,
        reason=reason,
        project_id=str(row["project_id"]),
        artifacts_dir=None if state == runs_mod.STATE_ERRORED else artifacts_dir,
        release_lease_reason=(
            "cancel_requested" if state == runs_mod.STATE_CANCELLED else "runner_exit"
        ),
        extra_event={"exit_code": code},
    )


__all__ = ["handle_runner_exit"]
