"""Unit coverage for the task-list SQL scope filters (no database required)."""

from __future__ import annotations

import asyncio
import uuid

from app.routers.tasks import list_tasks


class _Result:
    def mappings(self):
        return self

    def all(self):
        return []


class _Session:
    def __init__(self):
        self.statement = None
        self.params = None

    async def execute(self, statement, params):
        self.statement = str(statement)
        self.params = params
        return _Result()


def test_list_tasks_applies_project_application_and_platform_filters():
    session = _Session()
    application_id = uuid.uuid4()

    response = asyncio.run(
        list_tasks(
            project_id="project-id",
            application_id=application_id,
            platform="ios",
            session=session,
        )
    )

    assert response == {"items": [], "total": 0}
    assert "t.project_id::text = :project_id" in session.statement
    assert "t.application_id = :application_id" in session.statement
    assert "a.platform = :platform" in session.statement
    assert session.params == {
        "project_id": "project-id",
        "application_id": application_id,
        "platform": "ios",
    }


def test_list_tasks_without_new_filters_preserves_project_wide_behavior():
    session = _Session()

    asyncio.run(list_tasks(project_id="project-id", session=session))

    assert "t.application_id = :application_id" not in session.statement
    assert "a.platform = :platform" not in session.statement
    assert session.params == {"project_id": "project-id"}
