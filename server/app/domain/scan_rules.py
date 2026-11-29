"""Shared recursive file-scan exclusions.

Callers own their distinct hidden-file, symlink, boundary, and error policies.
This module contains only the common generated-directory and temporary-suffix rules.
"""

SKIP_DIRS = frozenset({".pytest_cache", "__pycache__", ".git", ".cache", ".ipynb_checkpoints"})
SKIP_SUFFIXES = frozenset({".pyc", ".pyo", ".tmp", ".part", ".swp"})

__all__ = ["SKIP_DIRS", "SKIP_SUFFIXES"]
