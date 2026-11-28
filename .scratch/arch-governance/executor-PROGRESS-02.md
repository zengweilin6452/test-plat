# executor-PROGRESS-02

- 目标：删 2 个死文件（store/app.ts、store/project.ts）、把 DebugTarget 搬到 lib/debugTarget.ts 消除 store→components 反向依赖、加分层守卫测试。
- 顺序：核验→件1 删死文件→件3 复制守卫并跑（必须先红：指 store\debugHandoff.ts:6）→件2 搬类型→守卫转绿→四项验收。
- 核验（2026-11-28，HEAD=ec670d0）：typecheck 退出码 0；tests 101 / pass 101 / fail 0 / skipped 0，与任务书一致。
- 最大风险：DebugTarget 搬家要动 5 个文件的 import，漏一处会 typecheck 红；effectiveContext.tsx 只许删最后一行别名。
- 件1 bea2d54（删除 2 文件，178 行）；件3 守卫提交（128 行，一字未改，cmp 字节一致）。
- 守卫第一跑（红，measured）：`fail 1`，`AssertionError: 发现反向依赖：store\debugHandoff.ts:6 (store) -> ../components/DebugDrawer (components)`，actual=[该条] expected=[]。
- 守卫第二跑（绿，measured，搬完类型后）：`tests 103 / pass 103 / fail 0 / skipped 0`，typecheck 退出码 0。
- 件2 b632612（DebugTarget 下沉 lib/，6 文件 +22/-19，无 CRLF 翻转；顺手删零引用别名）。
- 四项验收全过（measured）：typecheck 0 错 + tests 103/103/0/0；build `✓ built in 1.14s` 无 error；两死文件 No such file；DebugTarget 定义仅 src\lib\debugTarget.ts:6 一处。
- 状态：完成，未 push、未开 PR。
