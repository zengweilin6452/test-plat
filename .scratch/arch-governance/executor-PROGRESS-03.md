# executor-PROGRESS-03

- 目标：把 test_architecture.py 的控制面地址守卫从「只认 "http://%s:%d" 一行」升级为「同一语句含 URL 字面量 + settings.host/port 即违规」，堵 f-string 绕过。
- 顺序：核验→漏洞证明→行号切片替换 187-212 行为附件全文→四项核对→新守卫下同样注入必须失败→还原→commit→三项完成条件。
- 核验（2026-11-28，HEAD=aaac53e）：arch `7 passed`；wc -l = 329，与任务书一致。
- 漏洞证明（替换前，measured）：spawn.py 末尾注入 `f"http://{settings.host}:{settings.port}"` 后旧守卫仍 `7 passed in 1.14s`——对换写法失明，已还原。
- 替换（measured）：行号切片 1-186 + 附件 127 行 + 213-329；四项核对全过：430 行 / 横幅计数 1 / 8 个测试含 2 个 control_url / `diff <(sed -n '187,313p' ...)` 无输出。
- 新守卫证明（替换后，measured）：同样注入 → `FAILED test_control_url_literal_has_single_source`，`E runner/spawn.py:582`，`1 failed, 7 passed`；`git checkout` 还原后 `git status` 仅剩本任务要改的 test_architecture.py 与进度文件，app/ 无残留。
- 完成（51b40ce，measured）：-v 跑 8 行 PASSED / 0 FAILED / 末尾 `8 passed in 1.45s`；`git status --short` 仅剩未跟踪的进度文件；`git diff --stat HEAD~1 HEAD` 仅 server/tests/test_architecture.py（115+/14-）。未 push。
