"""Safety tests for the Agent worktree lifecycle command."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "worktree_lifecycle_under_test",
    ROOT / "scripts" / "worktree_lifecycle.py",
)
lifecycle = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = lifecycle
SPEC.loader.exec_module(lifecycle)


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if check and result.returncode:
        raise AssertionError(result.stderr or result.stdout)
    return result


class WorktreeLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.temp_root = Path(self.temp.name)
        self.repo = self.temp_root / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "master")
        git(self.repo, "config", "user.name", "Lifecycle Test")
        git(self.repo, "config", "user.email", "lifecycle@example.invalid")
        (self.repo / ".gitignore").write_text(".runtime/\n", encoding="utf-8")
        (self.repo / "README.md").write_text("base\n", encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "initial")
        self.common_dir = lifecycle.discover_repo(self.repo)[1]

    def tearDown(self) -> None:
        self.temp.cleanup()

    def add_worktree(
        self,
        branch: str = "feature/test",
        *,
        managed: bool = True,
        merge: bool = True,
    ) -> Path:
        if managed:
            path = self.repo / ".claude" / "worktrees" / branch.replace("/", "-")
        else:
            path = self.temp_root / f"external-{branch.replace('/', '-')}"
        path.parent.mkdir(parents=True, exist_ok=True)
        git(self.repo, "worktree", "add", "-b", branch, str(path))
        (path / "change.txt").write_text("feature\n", encoding="utf-8")
        git(path, "add", "change.txt")
        git(path, "commit", "-m", "feature change")
        if merge:
            git(self.repo, "merge", "--ff-only", branch)
        return path

    def scan(self, *, min_age_hours: float = 0, include_external: bool = False):
        return lifecycle.scan_worktrees(
            self.repo,
            "master",
            min_age_hours,
            include_external,
        )

    def decision_for(self, path: Path):
        return next(item for item in self.scan() if item.worktree.path.resolve() == path.resolve())

    def test_discovery_uses_primary_repo_root_and_preserves_current_worktree(self) -> None:
        path = self.add_worktree(merge=False)
        primary, common, current = lifecycle.discover_repo(path)
        self.assertEqual(primary, self.repo.resolve())
        self.assertEqual(common, self.common_dir)
        self.assertEqual(current, path.resolve())
        decision = next(
            item
            for item in lifecycle.scan_worktrees(primary, "master", 0, current=current)
            if item.worktree.path.resolve() == path.resolve()
        )
        self.assertEqual(decision.action, "KEEP")
        self.assertIn("当前执行", decision.reason)

    def test_local_default_branch_is_used_as_base_after_a_local_merge(self) -> None:
        self.assertEqual(lifecycle.resolve_base(self.repo, None, self.repo), "master")

    def test_porcelain_parser_handles_branch_locked_and_detached_entries(self) -> None:
        parsed = lifecycle.parse_worktree_list(
            "worktree C:/repo\n"
            "HEAD abc123\n"
            "branch refs/heads/feature/a\n"
            "\n"
            "worktree C:/repo with spaces\n"
            "HEAD def456\n"
            "detached\n"
            "locked active agent\n"
            "\n"
        )
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].branch, "feature/a")
        self.assertTrue(parsed[1].detached)
        self.assertTrue(parsed[1].locked)
        self.assertEqual(parsed[1].path, Path("C:/repo with spaces"))

    def test_dry_run_marks_clean_merged_worktree_without_removing_it(self) -> None:
        path = self.add_worktree()
        decision = self.decision_for(path)
        self.assertEqual(decision.action, "REMOVE")
        self.assertTrue(path.exists())

    def test_apply_removes_candidate_archives_metadata_and_optionally_deletes_branch(self) -> None:
        path = self.add_worktree()
        decision = self.decision_for(path)
        removed, failed = lifecycle.apply_removals(
            self.repo,
            self.common_dir,
            "master",
            [decision],
            0,
            False,
            True,
        )
        self.assertEqual((removed, failed), (1, 0))
        self.assertFalse(path.exists())
        self.assertNotEqual(
            git(self.repo, "show-ref", "--verify", "--quiet", "refs/heads/feature/test", check=False).returncode,
            0,
        )
        archive = self.common_dir / "worktree-lifecycle" / "archive.jsonl"
        events = [json.loads(line)["event"] for line in archive.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(events, ["remove_started", "removed", "branch_deleted"])

    def test_ignored_local_data_protects_worktree(self) -> None:
        path = self.add_worktree()
        (path / ".runtime").mkdir()
        (path / ".runtime" / "local.db").write_bytes(b"local data")
        decision = self.decision_for(path)
        self.assertEqual(decision.action, "KEEP")
        self.assertIn("ignored", decision.reason)

    def test_untracked_files_protect_worktree(self) -> None:
        path = self.add_worktree()
        (path / "local-notes.txt").write_text("keep me", encoding="utf-8")
        decision = self.decision_for(path)
        self.assertEqual(decision.action, "KEEP")
        self.assertIn("文件", decision.reason)

    def test_detached_worktree_is_never_a_candidate(self) -> None:
        path = self.repo / ".claude" / "worktrees" / "detached"
        path.parent.mkdir(parents=True, exist_ok=True)
        git(self.repo, "worktree", "add", "--detach", str(path), "master")
        decision = self.decision_for(path)
        self.assertEqual(decision.action, "KEEP")
        self.assertIn("detached", decision.reason)

    def test_apply_keeps_local_branch_by_default(self) -> None:
        path = self.add_worktree()
        decision = self.decision_for(path)
        removed, failed = lifecycle.apply_removals(
            self.repo,
            self.common_dir,
            "master",
            [decision],
            0,
            False,
            False,
        )
        self.assertEqual((removed, failed), (1, 0))
        self.assertFalse(path.exists())
        self.assertEqual(
            git(self.repo, "show-ref", "--verify", "--quiet", "refs/heads/feature/test", check=False).returncode,
            0,
        )

    def test_unmerged_worktree_is_never_a_candidate(self) -> None:
        path = self.add_worktree(merge=False)
        decision = self.decision_for(path)
        self.assertEqual(decision.action, "KEEP")
        self.assertIn("尚未合入", decision.reason)

    def test_external_worktree_requires_explicit_opt_in(self) -> None:
        path = self.add_worktree(managed=False)
        decision = next(item for item in self.scan() if item.worktree.path.resolve() == path.resolve())
        self.assertEqual(decision.action, "KEEP")
        self.assertIn("外部", decision.reason)
        included = lifecycle.scan_worktrees(self.repo, "master", 0, include_external=True)
        external = next(item for item in included if item.worktree.path.resolve() == path.resolve())
        self.assertEqual(external.action, "REMOVE")

    def test_locked_worktree_is_never_a_candidate(self) -> None:
        path = self.add_worktree()
        git(self.repo, "worktree", "lock", str(path), "--reason", "agent still active")
        decision = self.decision_for(path)
        self.assertEqual(decision.action, "KEEP")
        self.assertIn("锁定", decision.reason)

    def test_recent_branch_tip_is_kept_by_default_age_guard(self) -> None:
        path = self.add_worktree()
        decision = next(
            item
            for item in lifecycle.scan_worktrees(self.repo, "master", 24)
            if item.worktree.path.resolve() == path.resolve()
        )
        self.assertEqual(decision.action, "KEEP")
        self.assertIn("24", decision.reason)


if __name__ == "__main__":
    unittest.main()
