"""Failure categories shared by the Playwright driver and its report."""


class ScriptError(Exception):
    """The generated steps or the automation driver could not drive the action."""


class EnvironmentError_(Exception):
    """A required service, dependency or browser was unavailable."""


class ProductMismatch(Exception):
    """An observed outcome contradicted the applicable product contract."""


class Inconclusive(Exception):
    """Execution did not produce enough evidence to assign a cause."""
