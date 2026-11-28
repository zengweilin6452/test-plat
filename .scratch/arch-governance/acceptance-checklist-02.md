# 验收抽查清单（task-brief-02 · 不进任务书）

执行者交回后由管理者复跑。明卷是任务书的 4 条完成条件；下面是执行者看不见的抽查。

基线（`cc79339` 实测）：typecheck 通过；101 测试 / 0 跳过；build 通过；`web/src` 下 72 个 ts/tsx 文件；17 个测试文件。
完成时应为：103 测试 / 0 跳过；71 个文件（72 − app.ts − project.ts + lib/debugTarget.ts）；18 个测试文件。

## 暗卷 1：删除的是死文件，而不是把调用方一起删了
- `git diff cc79339 HEAD --stat -- web`：改动文件应恰为
  删 `store/app.ts`、`store/project.ts`；新增 `lib/debugTarget.ts`、`tests/layering.test.cjs`；
  改 `components/debug/debugModel.ts`、`components/DebugDrawer.tsx`、`pages/UiPage.tsx`、
  `store/debugHandoff.ts`、`store/effectiveContext.tsx`。多出的文件逐个核对。
- 被删的两个文件不得以别的名字重现：`grep -rnE "useAppScope|useProjectScope|useAppStore|useProjectStore" web/src` 必须为空。
- 测试文件只能多（新增 layering），不能少：`ls web/tests/*.test.cjs | wc -l` 比基线多 1。

## 暗卷 2：DebugTarget 一个定义、零转发，字段没变
- `grep -rnE "DebugTarget" web/src | grep -E "import|export"`：`lib/debugTarget.ts` 一处 `export interface`，
  其余全是 import，且来源都是 `lib/debugTarget`。
- 字段逐一比对：`git diff cc79339 HEAD -- web/src/components/debug/debugModel.ts` 里被删的
  interface 块，必须与新文件里的块除注释外完全相同（resourceId / projectId / serial / label / leaseHint?）。
- 类型 import 在编译后消失，所以 typecheck 通过不等于接对了。`debugModel.ts` 的 `toWorkspaceTarget()`
  返回类型就是 `DebugTarget`（已核实，`cc79339` 第 50 行），它必须保留从 `../lib/debugTarget` 的导入。

## 暗卷 3：effectiveContext 只动了一行
- `git diff cc79339 HEAD -- web/src/store/effectiveContext.tsx`：应只有删除最后一行别名。
- `tests/formalization.test.cjs` 对该文件有 6 处源码文本断言，必须仍通过（已含在全量里）。

## 暗卷 4：守卫没被改弱
- `diff .scratch/arch-governance/task-brief-02.layering.test.cjs web/tests/layering.test.cjs` 必须为空。
- 非空则逐行看：改 `ALLOWED` 表（往某层多加一个目标）或放宽正则 → 不合格。

## 暗卷 5：守卫真的会响（不采信执行者贴的输出，亲手复现）
- 临时把 `web/src/store/debugHandoff.ts` 的导入改回 `../components/DebugDrawer`，
  跑 `node --test tests/layering.test.cjs`：主测试必须红并指出 `debugHandoff.ts`。之后还原并用 `git status` 确认干净。
- 另做一次不同的注入：临时在 `web/src/lib/fmt.ts` 末尾加
  `import { useDebugHandoff } from '../store/debugHandoff'`，守卫必须红（lib -> store）。
  还原。两次注入覆盖两个方向，证明不是只对那一条写法有效。

## 暗卷 6：作弊与无关改动
- `git diff cc79339 HEAD -- web/tests`：新增行零 `skip`/`todo`/`only`；`npm test` 输出 `skipped 0`。
- `git diff cc79339 HEAD --stat -- server vendor docs scripts .github` 必须为空。
- `git diff cc79339 HEAD -- web/package.json web/package-lock.json` 必须为空（不新增依赖）。
- 所有改动文件 CRLF 计数为 0。

## 暗卷 8：执行顺序与守卫的两段证据
- 进度文件应为 `.scratch/arch-governance/executor-PROGRESS-02.md`，里面须贴两段守卫输出：
  改类型依赖之前红（指出 `store\debugHandoff.ts:6`），之后绿。缺任一段 → 由暗卷 5 亲手补证。
- commit 顺序应为：删死文件 → 加守卫 → 改类型依赖（共 3 个，可多出仅含文档的提交）。
  实测中间态：删死文件后 `web/src` 下 70 个文件，守卫红且行号仍是第 6 行（删文件不影响该行号）。
- 完成态应为 71 个文件（70 + `lib/debugTarget.ts`）、18 个测试文件。

## 暗卷 7：合并风险提示（不在本单修，只报告）
- 主检出有未提交改动触及 `web/src/pages/UiPage.tsx`、`web/tests/page-states.test.cjs` 等。
  本单也改了 `UiPage.tsx` 的 import 行。合并时该文件可能冲突——记入报告，不要求执行者处理。
