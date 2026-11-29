"""Runner process handles and the single in-process process registry."""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import uuid as uuid_mod


class RunnerProcess:
    """Popen 的异步等待适配，同时支持 Windows Selector 与 Proactor。"""

    def __init__(self, process: subprocess.Popen) -> None:
        self.process = process
        self.pid = process.pid

    @property
    def returncode(self):
        return self.process.poll()

    async def wait(self):
        return await asyncio.to_thread(self.process.wait)

    def kill(self):
        self.process.kill()

#: API process-local source of truth: run_id -> child process handle.
_PROCESSES: dict[str, RunnerProcess] = {}


def get_process(run_id: str) -> RunnerProcess | None:
    process = _PROCESSES.get(str(run_id))
    if process is not None and process.returncode is None:
        return process
    return None


def remove_process(run_id: str) -> None:
    _PROCESSES.pop(str(run_id), None)


def running_run_ids() -> list[str]:
    return [rid for rid, process in _PROCESSES.items() if process.returncode is None]


def find_runner_pid_by_run_id(run_id: str) -> int | None:
    """进程表丢失（API 重启过）时按命令行找该 run_id 的 runner 进程。

    spawn 的命令行固定是 `python -m testdock_runner ... --run-id <run_id>`，
    所以限定 python 进程名——否则扫描进程（powershell）自己的命令行也含
    脚本文本，会把扫描器本身当成 runner。
    """
    # Interpolate only a validated UUID into the process query.
    run_id = str(uuid_mod.UUID(run_id))
    runner = r'(^|\s)-m\s+"?testdock_runner"?\s+"?debug"?(\s|$)'
    marker = rf'(^|\s)--run-id\s+"?{run_id}"?(\s|$)'
    if os.name == "nt":
        script = (
            "Get-CimInstance Win32_Process | Where-Object { "
            "$_.Name -like 'python*' "
            "-and $_.CommandLine "
            f"-and $_.CommandLine -match '{runner}' "
            f"-and $_.CommandLine -match '{marker}' }} "
            "| ForEach-Object { $_.ProcessId }"
        )
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "$ErrorActionPreference='Stop'; " + script],
            capture_output=True, text=True, timeout=10, check=True,
        )
        candidates = completed.stdout.split()
    else:
        completed = subprocess.run(
            ["ps", "-eo", "pid=,args="], capture_output=True, text=True, timeout=10, check=True,
        )
        candidates = [
            line.split(None, 1)[0]
            for line in completed.stdout.splitlines()
            if re.search(runner, line) and re.search(marker, line)
        ]
    return next((int(pid) for pid in candidates if int(pid) != os.getpid()), None)

__all__ = [
    "RunnerProcess",
    "_PROCESSES",
    "find_runner_pid_by_run_id",
    "get_process",
    "remove_process",
    "running_run_ids",
]
