"""Run a natural-language acceptance requirement against a local TestDock test instance."""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from .planner import PlanningError, build_plan

ROOT = Path(__file__).resolve().parents[2]


def local_origin(value):
    parts = urlsplit(value)
    if (
        parts.scheme not in ("http", "https")
        or parts.hostname not in ("127.0.0.1", "localhost", "::1")
        or parts.username is not None
        or parts.password is not None
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise argparse.ArgumentTypeError("请提供本地 TestDock 测试实例的 Web 根地址。")
    try:
        _ = parts.port  # urlsplit validates the port when this property is read.
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return value.rstrip("/")


def main():
    parser = argparse.ArgumentParser(description="从功能需求生成并执行 TestDock 浏览器验收场景。")
    parser.add_argument(
        "requirement",
        help="自然语言需求，例如：验证创建项目成功，并拒绝已经使用的项目编码。",
    )
    parser.add_argument(
        "--base-url",
        type=local_origin,
        required=True,
        help="隔离测试实例的 Web 地址。运行会通过 UI 在该实例中创建测试项目。",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="本次运行的新目录。默认写入 .runtime/ai-testing 下。",
    )
    parser.add_argument("--revision", help="被测服务的 Git 提交。默认使用本仓库 HEAD。")
    parser.add_argument("--browser-channel", default="chromium", help="已安装的 Playwright 浏览器通道。")
    args = parser.parse_args()
    if not args.requirement.strip():
        parser.error("需求不能为空。")
    now = datetime.now(timezone.utc)
    output = args.output or ROOT / ".runtime/ai-testing" / (now.strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:8])
    if output.exists():
        parser.error(f"输出目录已存在，请指定新目录：{output}")
    revision = args.revision
    if not revision:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False)
        if commit.returncode:
            parser.error("无法读取当前 Git 提交，请使用 --revision 指定被测版本。")
        revision = commit.stdout.strip()
    output.mkdir(parents=True)
    try:
        plan = build_plan(args.requirement)
    except PlanningError as exc:
        result = {
            "requirement": args.requirement,
            "revision": revision,
            "base_url": args.base_url,
            "started_at": now.isoformat(),
            "stage": "planning",
            "status": exc.category,
            "verdict": "BLOCKED",
            "reason": str(exc),
            "scenarios": [],
        }
        (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        (output / "report.md").write_text(
            f"# 需求规划未完成\n\n需求：{args.requirement}\n\n分类：{exc.category}\n\n{exc}\n\n已执行场景：0。\n",
            encoding="utf-8",
        )
        status = 2
    else:
        from .runner import run_plan

        status = run_plan(
            plan,
            base_url=args.base_url,
            output=output,
            revision=revision,
            browser_channel=args.browser_channel,
        )
    print((output / "report.md").resolve())
    return status


if __name__ == "__main__":
    sys.exit(main())
