# executor-PROGRESS

- 目标：消除后端 5 处反向依赖，清空 ALLOWED_UPWARD，新增防回归测试（850→851）。
- 顺序：核验→件1 spawn 导入→件2 control_endpoint 收敛→件3 APP_VERSION→件4 gates→件5 清豁免+守卫测试→四连验收。
- 核验（2026-11-28，HEAD=6491503，server/ 与 19bd0cb 无 diff）：6 passed / All checks passed! / 850 collected，全部符合。
- Done：件1 ee1c9e6（spawn 直连 services.debug_session）；件2 3b32458（control_endpoint 收敛三份实现，删 debug_runtime.py，p5 测试 4 个全保留）；件3 c2afe9e（APP_VERSION→config.py）；件4 050a203（删 build_report_view，load_judge 移入 APPROVED_UPWARD，gates 29 passed）；件5 056d2f1（守卫测试已证明会响：注入 workspace.py:88 即红）。
- 豁免变化：ALLOWED_UPWARD 空集；APPROVED_UPWARD 仅 1 条（gates.load_judge，理由=README「阈值比较只在 vendor judge 里做」领域规则）。
- 验收（全过）：arch 7 passed / collect 851 / ruff+OpenAPI 过 / 全量 `849 passed, 2 skipped, 4 warnings in 846.00s` EXIT=0（2 skip 恰为符号链接特权用例）。
- 备注：全量第 1 次运行因监控日志被 tail 缓冲看不到进度，为取实时日志主动终止（当时已 67% 全绿）；诊断用 py-spy/psql 确认无死锁、无服务端锁，DB 往返独立进程实测 60-90ms。第 2 次一次通过，实际 pytest 墙钟 846s，与任务书「约 16 分钟」一致。
- 状态：完成，未 push、未开 PR（遵守任务书）。
