"""Artifact expiry is an access policy, not a physical file-retention action."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.domain.artifacts import effective_availability


def test_expired_artifact_is_unavailable_but_file_is_retained(tmp_path: Path):
    artifact_root = tmp_path / "artifacts"
    artifact = artifact_root / "run-1" / "report.log"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("historical evidence", encoding="utf-8")
    original_content = artifact.read_text(encoding="utf-8")

    availability, reason = effective_availability(
        {
            "availability": "available",
            "expires_at": datetime.now(UTC) - timedelta(seconds=1),
            "storage_key": "run-1/report.log",
        },
        artifacts_root=artifact_root,
    )

    assert (availability, reason) == ("expired", "retention_expired")
    assert artifact.is_file()
    assert artifact.read_text(encoding="utf-8") == original_content
