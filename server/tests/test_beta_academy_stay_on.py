from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


SUITE_ROOT = Path(__file__).resolve().parents[2] / "local-suites" / "beta-academy-ui-smoke"
SPEC = importlib.util.spec_from_file_location("beta_academy_conftest", SUITE_ROOT / "conftest.py")
assert SPEC and SPEC.loader
conftest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(conftest)


class FakeDevice:
    def __init__(self, original: str):
        self.original = original
        self.value = None if original == "null" else int(original)
        self.commands: list[str] = []

    def shell(self, command: str) -> str:
        self.commands.append(command)
        if command == "settings get global stay_on_while_plugged_in":
            return self.original
        if command == "svc power stayon usb":
            self.value = 2
            return ""
        if command.startswith("settings put global stay_on_while_plugged_in "):
            self.value = int(command.rsplit(" ", 1)[1])
            return ""
        if command == "settings delete global stay_on_while_plugged_in":
            self.value = None
            return ""
        raise AssertionError(f"unexpected shell command: {command}")


@pytest.mark.parametrize("original", ["0", "2", "1", "3", "4", "6", "7", "null"])
def test_stay_on_restores_exact_original_after_success(original):
    device = FakeDevice(original)

    with conftest._preserve_stay_on(device):
        assert device.value == 2

    assert device.value == (None if original == "null" else int(original))
    expected = "settings delete global stay_on_while_plugged_in" if original == "null" else (
        f"settings put global stay_on_while_plugged_in {original}"
    )
    assert device.commands[0] == "settings get global stay_on_while_plugged_in"
    assert device.commands[1] == "svc power stayon usb"
    assert device.commands[-1] == expected


def test_stay_on_restores_original_after_test_failure():
    device = FakeDevice("3")

    with pytest.raises(RuntimeError, match="test failed"):
        with conftest._preserve_stay_on(device):
            assert device.value == 2
            raise RuntimeError("test failed")

    assert device.value == 3
    assert device.commands[-1] == "settings put global stay_on_while_plugged_in 3"


def test_stay_on_does_not_change_device_when_original_is_unreadable():
    class UnreadableDevice(FakeDevice):
        def shell(self, command: str) -> str:
            self.commands.append(command)
            return "device offline"

    device = UnreadableDevice("0")
    with pytest.raises(RuntimeError, match="无法读取"):
        with conftest._preserve_stay_on(device):
            pytest.fail("body must not run")
    assert device.commands == ["settings get global stay_on_while_plugged_in"]
