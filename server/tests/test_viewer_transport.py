"""The shared viewer transport must not collapse caller-specific API errors."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from app.errors import ApiError
from app.routers import debug
from app.services import debug_session


def test_request_viewer_uses_one_local_http_transport(monkeypatch):
    captured = {}

    class FakeClient:
        def __init__(self, *, timeout, trust_env):
            captured["client"] = {"timeout": timeout, "trust_env": trust_env}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def request(self, method, url, *, json, headers):
            captured["request"] = {
                "method": method, "url": url, "json": json, "headers": headers,
            }
            return object()

    monkeypatch.setattr(debug_session.httpx, "AsyncClient", FakeClient)
    response = asyncio.run(
        debug_session.request_viewer(43123, "POST", "/api/v1/control",
                                      json_body={"enabled": False},
                                      headers={"X-Viewer-Control": "secret"})
    )

    assert response is not None
    assert captured["client"] == {"timeout": 30.0, "trust_env": False}
    assert captured["request"] == {
        "method": "POST",
        "url": "http://127.0.0.1:43123/api/v1/control",
        "json": {"enabled": False},
        "headers": {"X-Viewer-Control": "secret"},
    }


def test_router_and_service_keep_distinct_missing_port_errors():
    session_id = "viewer-not-ready"
    debug_session.READY_PORTS.pop(session_id, None)

    with pytest.raises(ApiError) as router_error:
        asyncio.run(debug._forward(session_id, "GET", "/api/v1/snapshots"))
    assert router_error.value.status_code == 409
    assert router_error.value.code == "debug_session_not_active"

    with pytest.raises(ApiError) as service_error:
        asyncio.run(debug_session._forward(session_id, "GET", "/api/v1/snapshots"))
    assert service_error.value.status_code == 503
    assert service_error.value.code == "viewer_unavailable"


def test_both_callers_map_transport_failure_to_viewer_unavailable(monkeypatch):
    session_id = "viewer-unreachable"
    debug_session.READY_PORTS[session_id] = 43124

    class FailingClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def request(self, *_args, **_kwargs):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(debug_session.httpx, "AsyncClient", FailingClient)
    try:
        for forward in (debug._forward, debug_session._forward):
            with pytest.raises(ApiError) as exc_info:
                asyncio.run(forward(session_id, "GET", "/api/v1/snapshots"))
            assert exc_info.value.status_code == 503
            assert exc_info.value.code == "viewer_unavailable"
    finally:
        debug_session.READY_PORTS.pop(session_id, None)
