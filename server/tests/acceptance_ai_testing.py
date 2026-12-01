"""Explicit real-model + browser acceptance. Run this file by name (see docs)."""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"
REQUIREMENT = (
    "在 TestDock 的项目与应用页面分别验证两条路径。"
    "一是使用新编码创建项目，刷新后仍可看到原项目。"
    "二是用已有编码和不同名称再次创建，页面应提示冲突，已有项目的身份和名称保持不变。"
)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def stop(process):
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=15)


def test_requirement_to_report(private_pg_instance, tmp_path):
    node = shutil.which("node")
    vite = WEB / "node_modules/vite/bin/vite.js"
    assert node and vite.exists(), "请先安装 Node.js 并执行 npm ci --prefix web"
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    output = Path(os.environ.get("TESTDOCK_AI_EVIDENCE", ROOT / ".runtime/ai-testing" / uuid4().hex)).resolve()
    assert not output.exists(), f"请为本次证据指定新目录：{output}"
    api_port = free_port()
    env = dict(
        os.environ,
        TESTDOCK_DATABASE_URL=private_pg_instance,
        TESTDOCK_BUILD_COMMIT=revision,
        TESTDOCK_DATA_DIR=str(tmp_path / "data"),
        TESTDOCK_RUNTIME_DIR=str(tmp_path / "runtime"),
        TESTDOCK_PORT=str(api_port),
        TESTDOCK_HOST="127.0.0.1",
        TESTDOCK_WEB_HOST="127.0.0.1",
        TESTDOCK_DEMO_MODE="0",
        TESTDOCK_FAKE_RUNNER="0",
        PYTHONUTF8="1",
    )
    hidden = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    build = str(tmp_path / "dist")
    subprocess.run(
        [node, str(vite), "build", "--outDir", build, "--sourcemap", "false"],
        cwd=WEB,
        env=env,
        check=True,
        timeout=120,
        creationflags=hidden,
    )
    with ExitStack() as stack:

        def start(command, cwd, label):
            stream = stack.enter_context((tmp_path / f"{label}.log").open("wb"))
            process = subprocess.Popen(
                command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT, creationflags=hidden
            )
            stack.callback(stop, process)
            return process

        api = start([sys.executable, "-m", "app.main"], ROOT / "server", "api")
        web_port = free_port()
        web = start(
            [
                node,
                str(vite),
                "preview",
                "--host",
                "127.0.0.1",
                "--port",
                str(web_port),
                "--strictPort",
                "--outDir",
                build,
            ],
            WEB,
            "web",
        )
        base_url = f"http://127.0.0.1:{web_port}"
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline and api.poll() is None and web.poll() is None:
            try:
                with urlopen(base_url + "/api/v1/health", timeout=2) as response:
                    if json.load(response).get("commit") == revision:
                        break
            except (URLError, OSError, ValueError):
                pass
            time.sleep(0.25)
        else:
            raise AssertionError(f"TestDock 未就绪，诊断日志见 {tmp_path}")
        completed = subprocess.run(
            [sys.executable, "-m", "scripts.ai_testing", REQUIREMENT, "--base-url", base_url, "--output", str(output)],
            cwd=ROOT,
            env=env,
            timeout=420,
        )
        print(f"验收报告：{output / 'report.md'}")
        assert completed.returncode == 0, (output / "report.md").read_text(encoding="utf-8")

    result = json.loads((output / "result.json").read_text(encoding="utf-8"))
    assert result["verdict"] == "VERIFIED" and result["preflight"]["verified"]
    paths = []
    for scenario in result["scenarios"]:
        assert scenario["verdict"] == "VERIFIED"
        posts = [
            r["status"]
            for r in scenario["http_responses"]
            if r["method"] == "POST" and r["url"].endswith("/api/v1/projects")
        ]
        paths.append(posts)
        actions = [step["action"] for step in scenario["steps"] if step["status"] == "completed"]
        if posts == [201]:
            assert "reload_projects" in actions
            assert "observe_original_project_preserved" in actions[actions.index("reload_projects") + 1 :]
        if posts == [201, 409]:
            assert "observe_duplicate_rejected" in actions
            assert "observe_original_project_preserved" in actions[actions.index("observe_duplicate_rejected") + 1 :]
        evidence = scenario["evidence"]
        assert (output / evidence["screenshot"]).read_bytes().startswith(b"\x89PNG")
        assert json.loads((output / evidence["log"]).read_text(encoding="utf-8"))["entries"]
        with ZipFile(output / evidence["trace"]) as trace:
            assert b"frame-snapshot" in trace.read("trace.trace")
    assert sorted(paths) == [[201], [201, 409]]
