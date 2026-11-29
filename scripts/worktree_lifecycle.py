#!/usr/bin/env python3
"""Safely report and clean merged Git worktrees.

The default mode is read-only. Removal requires --apply and is limited to
clean, merged, old-enough worktrees under known Agent-managed directories.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

MANAGED_WORKTREE_DIRS = (
    ".agents/worktrees",
    ".claude/worktrees",
    ".codex/worktrees",
    ".worktrees",
)
STATUS_ARGS = (
    "status",
    "--porcelain=v1",
    "--untracked-files=all",
    "--ignored=matching",
)


@dataclass(frozen=True)
class Worktree:
    path: Path
    head: str
    branch: str | None
    detached: bool = False
    locked: bool = False
    prunable: bool = False
    bare: bool = False


@dataclass(frozen=True)
class Decision:
    worktree: Worktree
    action: str
    reason: str


def run_git(
    cwd: Path,
    args: list[str],
    *,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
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
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"git {' '.join(args)} failed: {detail}")
    return result


def discover_repo(cwd: Path) -> tuple[Path, Path, Path]:
    current = Path(run_git(cwd, ["rev-parse", "--show-toplevel"]).stdout.strip()).resolve()
    common_value = Path(run_git(current, ["rev-parse", "--git-common-dir"]).stdout.strip())
    common_dir = common_value if common_value.is_absolute() else (current / common_value)
    common_dir = common_dir.resolve()
    primary_root = common_dir.parent if common_dir.name == ".git" and (common_dir / "HEAD").exists() else current
    return primary_root, common_dir, current


def resolve_base(root: Path, requested: str | None, current: Path | None = None) -> str:
    candidates: list[str] = []
    if requested:
        candidates.append(requested)
    else:
        current_branch = run_git(
            current or root, ["branch", "--show-current"], check=False
        ).stdout.strip()
        if current_branch in {"master", "main"}:
            candidates.append(current_branch)
        symbolic = run_git(
            root,
            ["symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"],
            check=False,
        )
        if symbolic.returncode == 0 and symbolic.stdout.strip():
            candidates.append(symbolic.stdout.strip())
        candidates.extend(("origin/master", "origin/main", "master", "main"))

    for candidate in candidates:
        result = run_git(
            root,
            ["rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}"],
            check=False,
        )
        if result.returncode == 0:
            return candidate
    raise RuntimeError(
        "Cannot resolve base branch. Fetch the remote or pass --base <branch-or-ref>."
    )


def parse_worktree_list(output: str) -> list[Worktree]:
    worktrees: list[Worktree] = []
    entry: dict[str, object] = {}

    def flush() -> None:
        if not entry:
            return
        path_value = entry.get("path")
        head_value = entry.get("head")
        if path_value and head_value:
            worktrees.append(
                Worktree(
                    path=Path(str(path_value)),
                    head=str(head_value),
                    branch=str(entry["branch"]) if entry.get("branch") else None,
                    detached=bool(entry.get("detached")),
                    locked=bool(entry.get("locked")),
                    prunable=bool(entry.get("prunable")),
                    bare=bool(entry.get("bare")),
                )
            )
        entry.clear()

    for line in output.splitlines():
        if not line:
            flush()
        elif line.startswith("worktree "):
            if entry:
                flush()
            entry["path"] = line[len("worktree ") :]
        elif line.startswith("HEAD "):
            entry["head"] = line[len("HEAD ") :]
        elif line.startswith("branch "):
            ref = line[len("branch ") :]
            entry["branch"] = ref.removeprefix("refs/heads/")
        elif line == "detached":
            entry["detached"] = True
        elif line.startswith("locked"):
            entry["locked"] = True
        elif line.startswith("prunable"):
            entry["prunable"] = True
        elif line == "bare":
            entry["bare"] = True
    flush()
    return worktrees


def is_managed_worktree(path: Path, root: Path) -> bool:
    resolved = path.resolve()
    for relative in MANAGED_WORKTREE_DIRS:
        managed_root = (root / relative).resolve()
        try:
            resolved.relative_to(managed_root)
            return resolved != managed_root
        except ValueError:
            continue
    return False


def is_ancestor(root: Path, commit: str, base_ref: str) -> bool | None:
    result = run_git(
        root,
        ["merge-base", "--is-ancestor", commit, base_ref],
        check=False,
    )
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    return None


def base_branch_name(base_ref: str) -> str:
    if base_ref.startswith("refs/heads/"):
        return base_ref.removeprefix("refs/heads/")
    if base_ref.startswith("refs/remotes/"):
        return base_ref.removeprefix("refs/remotes/").split("/", 1)[1]
    if base_ref.startswith("origin/"):
        return base_ref.removeprefix("origin/")
    return base_ref


def inspect_worktree(
    root: Path,
    current: Path,
    worktree: Worktree,
    base_ref: str,
    min_age_hours: float,
    include_external: bool,
) -> Decision:
    path = worktree.path.resolve()

    def keep(reason: str) -> Decision:
        return Decision(worktree, "KEEP", reason)

    if path == current.resolve():
        return keep("当前执行工作区")
    if worktree.bare:
        return keep("bare 仓库")
    if worktree.prunable or not path.exists():
        return keep("工作区路径不存在或 Git 标记为 prunable；需单独检查元数据")
    if worktree.branch == base_branch_name(base_ref):
        return keep("目标分支本身")
    if worktree.locked:
        return keep("Git worktree 已锁定")
    if worktree.detached or not worktree.branch:
        return keep("detached HEAD，不自动清理")
    if not include_external and not is_managed_worktree(path, root):
        return keep("外部或非托管路径；默认不触碰")

    status = run_git(path, list(STATUS_ARGS), check=False)
    if status.returncode:
        return keep("无法读取工作区状态")
    if status.stdout.strip():
        return keep("存在未提交、未跟踪或 ignored 文件；可能包含本地数据")

    merged = is_ancestor(root, worktree.head, base_ref)
    if merged is False:
        return keep("HEAD 尚未合入目标分支")
    if merged is None:
        return keep("无法确认合并关系")

    timestamp = run_git(
        root,
        ["show", "-s", "--format=%ct", worktree.head],
        check=False,
    )
    if timestamp.returncode:
        return keep("无法读取提交时间")
    age_hours = (datetime.now(UTC).timestamp() - int(timestamp.stdout.strip())) / 3600
    if age_hours < min_age_hours:
        return keep(f"最近提交距今 {age_hours:.1f} 小时，低于保留阈值 {min_age_hours:g} 小时")

    return Decision(worktree, "REMOVE", "干净、已合入、超过最短保留时间")


def scan_worktrees(
    root: Path,
    base_ref: str,
    min_age_hours: float,
    include_external: bool = False,
    current: Path | None = None,
) -> list[Decision]:
    if current is None:
        current = Path(run_git(root, ["rev-parse", "--show-toplevel"]).stdout.strip()).resolve()
    else:
        current = current.resolve()
    output = run_git(root, ["worktree", "list", "--porcelain"]).stdout
    worktrees = parse_worktree_list(output)
    return [
        inspect_worktree(root, current, worktree, base_ref, min_age_hours, include_external)
        for worktree in worktrees
    ]


def archive_event(common_dir: Path, event: str, decision: Decision, base_ref: str, detail: str = "") -> None:
    archive = common_dir / "worktree-lifecycle" / "archive.jsonl"
    archive.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "schema_version": 1,
        "event": event,
        "timestamp": datetime.now(UTC).isoformat(),
        "base_ref": base_ref,
        "worktree_path": str(decision.worktree.path),
        "branch": decision.worktree.branch,
        "head": decision.worktree.head,
        "reason": decision.reason,
    }
    if detail:
        record["detail"] = detail
    with archive.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def apply_removals(
    root: Path,
    common_dir: Path,
    base_ref: str,
    candidates: list[Decision],
    min_age_hours: float,
    include_external: bool,
    delete_merged_branches: bool,
    current: Path | None = None,
) -> tuple[int, int]:
    removed = 0
    failed = 0

    for candidate in candidates:
        path = candidate.worktree.path.resolve()
        fresh = next(
            (
                item
                for item in scan_worktrees(root, base_ref, min_age_hours, include_external, current)
                if item.worktree.path.resolve() == path
            ),
            None,
        )
        if fresh is None or fresh.action != "REMOVE" or fresh.worktree.head != candidate.worktree.head:
            print(f"[KEEP] {path} | 状态发生变化，跳过")
            continue

        archive_event(common_dir, "remove_started", fresh, base_ref)
        result = run_git(root, ["worktree", "remove", str(path)], check=False)
        if result.returncode:
            failed += 1
            detail = result.stderr.strip() or result.stdout.strip()
            archive_event(common_dir, "remove_failed", fresh, base_ref, detail)
            print(f"[FAILED] {path} | {detail}")
            continue

        removed += 1
        archive_event(common_dir, "removed", fresh, base_ref)

        if delete_merged_branches and fresh.worktree.branch:
            branch = fresh.worktree.branch
            branch_ref = f"refs/heads/{branch}"
            branch_head = run_git(root, ["rev-parse", "--verify", "--quiet", branch_ref], check=False)
            branch_merged = (
                branch_head.returncode == 0
                and branch_head.stdout.strip() == fresh.worktree.head
                and is_ancestor(root, branch_ref, base_ref) is True
            )
            if branch_merged:
                deletion = run_git(root, ["branch", "-d", "--", branch], check=False)
                if deletion.returncode == 0:
                    archive_event(common_dir, "branch_deleted", fresh, base_ref)
                    print(f"[BRANCH DELETED] {branch}")
                else:
                    detail = deletion.stderr.strip() or deletion.stdout.strip()
                    archive_event(common_dir, "branch_delete_failed", fresh, base_ref, detail)
                    print(f"[BRANCH KEPT] {branch} | {detail}")
            else:
                print(f"[BRANCH KEPT] {branch} | 分支引用已变化或无法确认已合入")

        print(f"[REMOVED] {path}")

    return removed, failed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Report or safely remove clean, merged Agent worktrees."
    )
    parser.add_argument("--base", help="目标分支或 commit ref；默认使用当前 master / main 或 origin/HEAD")
    parser.add_argument(
        "--min-age-hours",
        type=float,
        default=24.0,
        help="分支 tip 提交的最短保留时间，默认 24 小时；设为 0 可立即清理",
    )
    parser.add_argument("--apply", action="store_true", help="执行清理；默认仅报告，不修改")
    parser.add_argument(
        "--include-external",
        action="store_true",
        help="允许清理托管目录之外的 worktree；仍受干净、已合入、年龄和锁定检查保护",
    )
    parser.add_argument(
        "--delete-merged-branches",
        action="store_true",
        help="清理 worktree 后，额外使用 git branch -d 删除对应的本地已合并分支",
    )
    return parser


def configure_console_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    configure_console_encoding()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.min_age_hours < 0:
        parser.error("--min-age-hours must be >= 0")
    if args.delete_merged_branches and not args.apply:
        parser.error("--delete-merged-branches requires --apply")

    try:
        root, common_dir, current = discover_repo(Path.cwd())
        base_ref = resolve_base(root, args.base, current)
        base_sha = run_git(root, ["rev-parse", base_ref]).stdout.strip()
        decisions = scan_worktrees(root, base_ref, args.min_age_hours, args.include_external, current)
    except (OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(f"Repository: {root}")
    print(f"Current:    {current}")
    print(f"Base:       {base_ref} ({base_sha[:12]})")
    print(f"Mode:       {'APPLY' if args.apply else 'DRY RUN'}")
    print(f"Age guard:  {args.min_age_hours:g} hours")
    print("")

    for decision in decisions:
        branch = decision.worktree.branch or "detached"
        print(f"[{decision.action:6}] {branch} | {decision.worktree.path} | {decision.reason}")

    candidates = [item for item in decisions if item.action == "REMOVE"]
    print(f"\nCandidates: {len(candidates)} / Worktrees: {len(decisions)}")
    if not args.apply:
        print("No files changed. Re-run with --apply to remove listed candidates.")
        return 0
    if not candidates:
        print("Nothing to remove.")
        return 0

    removed, failed = apply_removals(
        root,
        common_dir,
        base_ref,
        candidates,
        args.min_age_hours,
        args.include_external,
        args.delete_merged_branches,
        current,
    )
    archive = common_dir / "worktree-lifecycle" / "archive.jsonl"
    print(f"\nRemoved: {removed}; failed: {failed}")
    print(f"Audit:   {archive}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
