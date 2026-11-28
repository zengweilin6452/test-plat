# 前端：删 2 个死文件、修 1 处反向依赖、加分层守卫

## 这活为什么干
前端 `web/src/store/` 下 `app.ts`、`project.ts` 已被统一有效上下文取代，现在没有任何调用方，却各带一份重复规则。另外 `store/debugHandoff.ts` 反向依赖 2355 行的组件文件，只为取一个类型。前端目前没有任何分层检查。

## 任务 0：先核验，对不上就停
- 工作目录 `D:/workspace/claudecode-test/testplat-auto/.claude/worktrees/arch-governance`，分支 `worktree-arch-governance`，起点 `cc79339`。**只改 `web/` 下的文件**，不要动 `server/`、`vendor/`、`docs/`、`scripts/`。不新开 worktree。
- 在它的 `web/` 子目录执行，输出必须一致：

```bash
npm run typecheck
```
无错误，退出码 0
```bash
npm test 2>&1 | grep -E "^ℹ (tests|pass|fail|skipped)"
```
`tests 101` / `pass 101` / `fail 0` / `skipped 0`

- 核验后先写 `.scratch/arch-governance/executor-PROGRESS-02.md`（不超过 10 行：理解的目标、顺序、最大风险），再动工。

## 要做的 3 件事（每件一个 commit；实际顺序是 1 → 3 → 2，原因见「防回归检查」）

**1. 删除死文件 `web/src/store/app.ts`、`web/src/store/project.ts`**
它们导出的符号在产品代码和测试里零引用。直接删两个文件即可，不用改别的。
删掉后 UUID 校验正则只剩 `effectiveContext.tsx` 里的一份。

**2. 把 `DebugTarget` 类型搬到 store 与组件共同的下层**
它是 5 个字段的纯数据契约，被交接状态（store）和调试工作区（components）同时使用。做法：
- 新建 `web/src/lib/debugTarget.ts`，只放这一个 `interface`，原样搬过去（连同每个字段的注释）。
- `components/debug/debugModel.ts` 删掉本地定义，改为 `import type { DebugTarget } from '../../lib/debugTarget'`。
- `components/DebugDrawer.tsx`：删掉 `export type { DebugTarget } from './debug/debugModel'` 这行对外转发；它内部用到的 `DebugTarget` 改从 `../lib/debugTarget` 导入。
- `pages/UiPage.tsx`：`DebugTarget` 改从 `../lib/debugTarget` 导入，不再从 `DebugDrawer` 取。
- `store/debugHandoff.ts`：改从 `../lib/debugTarget` 导入。
- 顺手删 `effectiveContext.tsx` 最后一行的别名 `export { isValidId as isValidContextId }`（零引用）。

做完后 `DebugTarget` 全仓只有一个定义处、没有任何转发。

**3. 加分层守卫**
把 `.scratch/arch-governance/task-brief-02.layering.test.cjs` **原样复制**为 `web/tests/layering.test.cjs`，一个字符都不要改。

## 防回归检查
第 3 件的守卫自己带自检：用一棵虚构文件树验证「6 条反向 import 必须报出、9 条合法方向不得误报」，不依赖真实源码。
另需证明它在真实代码上会响，所以**第 3 件先于第 2 件做**，顺序是：删死文件 → 复制守卫并跑一次 → 改类型依赖 → 再跑一次。
第一次跑守卫，主测试必须**失败**并指出 `store\debugHandoff.ts:6`；改完类型依赖再跑必须通过。两段输出都贴进进度文件。

## 不许（违反即不合格）
- 不许改任何页面行为：`DebugTarget` 的字段、名字、可选性一个都不动。不改 `effectiveContext.tsx` 除最后那行别名以外的任何内容。
- 不许让测试变绿而放松检查：不加 skip，不删除断言，不改守卫的 `ALLOWED` 表与判定逻辑，不用 `|| true`。
- 不许动 `server/`、`vendor/`、`docs/`、`scripts/`、历史迁移。
- 不许新增 npm 依赖，不许引入 ESLint。
- 文件保持 LF 换行。用脚本改文件时指定 `newline="\n"` 或写 bytes。
- 不 push，不开 PR。需要改对外行为才能继续时，写 `BLOCKED.md` 并停下。

## 完成条件（在 `web/` 执行）
```bash
npm run typecheck && npm test 2>&1 | grep -E "^ℹ (tests|pass|fail|skipped)"
```
typecheck 通过；`tests 103` / `pass 103` / `fail 0` / `skipped 0`

```bash
npm run build 2>&1 | grep -E "built in|error"
```
有 `built in`，无 error

```bash
ls src/store/app.ts src/store/project.ts 2>&1 | head -2
```
两行都是 `No such file`

```bash
grep -rnE "export (interface|type) \{?\s*DebugTarget" src
```
只有 `src/lib/debugTarget.ts` 一行

## 同一验收连败 3 次就停，写 `BLOCKED.md` 说明卡在哪。结果比起点差就回滚并如实报告。

## 未经确认就替你定的 3 处（有异议先停下）
- `DebugTarget` 放在 `lib/` 而不是 `store/`：store 不能被 lib 依赖，而组件和 store 都要能用它。
- 守卫只认能解析到真实文件的相对 import：解析不到的路径一律不管，避免误伤外部包。
- `types.ts` 与 `api/types.ts` 两套类型文件经核实没有重复定义（同名导出为 0），本单不处理。
