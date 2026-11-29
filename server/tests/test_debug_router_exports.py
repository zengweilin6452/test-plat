"""Debug router owns HTTP wiring; debug_session owns state and lifecycle."""

from app.routers import debug
from app.services import debug_session


def test_debug_router_does_not_reexport_service_state_or_helpers():
    assert set(debug.__all__) == {"router", "MAX_WS_CLIENTS_PER_SESSION"}
    assert not hasattr(debug, "debug_session_service")
    for name in (
        "READY_PORTS",
        "CONTROL_TOKENS",
        "GESTURE_CLIENTS",
        "CROP_VERIFICATIONS",
        "close_session",
        "issue_crop_verification",
        "terminate_runner_blocking",
        "_READY_PORTS",
        "_CONTROL_TOKENS",
        "_close_session",
    ):
        assert not hasattr(debug, name)

    assert isinstance(debug_session.READY_PORTS, dict)
    assert isinstance(debug_session.CONTROL_TOKENS, dict)
