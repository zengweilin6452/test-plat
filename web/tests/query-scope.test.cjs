// 查询缓存键必须包含项目范围：否则切换项目后，键不变，react-query 不会重取，
// 页面继续展示上一个项目的数据（工单 05 的规则见 store/effectiveContext.tsx scopeKey）。
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const test = require('node:test')
const ts = require('typescript')
const React = require('react')
const { renderToStaticMarkup } = require('react-dom/server')
const { QueryClient, QueryClientProvider } = require('@tanstack/react-query')
const { MemoryRouter } = require('react-router-dom')
for (const extension of ['.ts', '.tsx']) {
  require.extensions[extension] = (module, filename) => {
    const { outputText } = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
      fileName: filename,
      compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
    })
    module._compile(outputText, filename)
  }
}

const ROOTS = ['src/pages', 'src/components']

function sourceFiles() {
  const files = []
  for (const root of ROOTS) {
    const dir = path.join(__dirname, '..', root)
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      if (entry.isFile() && /\.(tsx|ts)$/.test(entry.name)) files.push(path.join(dir, entry.name))
    }
  }
  return files
}

// 用 TS AST 只看 useQuery({...}) 的对象字面量：queryFn 引用 ctx.projectId 时，
// queryKey 必须也带 projectId。字符串/距离匹配会被相邻代码误导，所以走语法树。
function scopedKeyProblems(source, fileName) {
  const sourceFile = ts.createSourceFile(
    fileName, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX,
  )
  const problems = []
  const visit = node => {
    if (ts.isCallExpression(node) && node.expression.getText(sourceFile) === 'useQuery') {
      const options = node.arguments[0]
      if (options && ts.isObjectLiteralExpression(options)) {
        let keyText = null
        let fnText = ''
        for (const property of options.properties) {
          if (!ts.isPropertyAssignment(property)) continue
          const name = property.name.getText(sourceFile)
          if (name === 'queryKey') keyText = property.initializer.getText(sourceFile)
          if (name === 'queryFn') fnText = property.initializer.getText(sourceFile)
        }
        if (keyText && /\bctx\.projectId\b/.test(fnText) && !/projectId/.test(keyText)) {
          problems.push(keyText)
        }
      }
    }
    ts.forEachChild(node, visit)
  }
  visit(sourceFile)
  return problems
}

test('UiPage 的资源与套件查询键随项目切换而变化', () => {
  const source = fs.readFileSync(path.join(__dirname, '../src/pages/UiPage.tsx'), 'utf8')
  assert.match(source, /queryKey: \['resources', targetScope, ctx\.projectId\]/)
  assert.match(source, /queryKey: \['suites', 'ui', ctx\.projectId\]/)
})

test('所有页面与组件里，queryFn 带 ctx.projectId 的查询必须把 projectId 放进键', () => {
  const offenders = []
  for (const file of sourceFiles()) {
    const problems = scopedKeyProblems(fs.readFileSync(file, 'utf8'), file)
    if (problems.length) offenders.push(`${path.basename(file)}: ${problems.join(' | ')}`)
  }
  assert.deepEqual(offenders, [], '以下查询键缺少 ctx.projectId：\n' + offenders.join('\n'))
})

const PROJECT = '11111111-1111-1111-1111-111111111111'
const APP_A = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
const APP_B = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
const applications = [APP_A, APP_B].map((id, index) => ({
  id, project_id: PROJECT, name: index === 0 ? '应用 A' : '应用 B',
  platform: 'android', identifier: `com.example.${index}`, task_count: 1,
}))

function context(appId) {
  return {
    projectId: PROJECT, appId, applications, projects: [], loading: false, error: null,
    project: null, application: applications.find((app) => app.id === appId) ?? null,
    allProjects: false, projectArchived: false, applicationArchived: false,
    refresh() {}, setProject() {}, setApplication() {},
  }
}

function task(appId, name) {
  return {
    id: `task-${appId}`, display_id: `TASK-${name}`, name, test_type: 'ui', lifecycle: 'ready',
    lock_version: 1, application: { id: appId, name: `应用 ${name}` }, platform: 'android',
    revision_id: `revision-${appId}`, readiness: 'validated', run: null, revision_count: 1,
  }
}

function run(appId, name) {
  return {
    id: `run-${appId}`, display_id: `RUN-${name}`, name: `应用 ${name} 运行`, task_id: null,
    application: { id: appId, name: `应用 ${name}` }, platform: 'android', test_type: 'ui',
    state: 'completed', outcome: 'passed', reason_code: null, not_tested_reason: null,
    progress: 100, resource: null, view_url: `/runs/${appId}/report/view`,
    started_at: '2026-11-01T00:00:00Z', ended_at: '2026-11-01T00:01:00Z', created_at: '2026-11-01T00:00:00Z',
  }
}

async function renderScopedPage(Page, appId, seed, inspect, filterSearch = '') {
  const contextModule = require('../src/store/effectiveContext.tsx')
  const original = contextModule.useEffectiveContext
  contextModule.useEffectiveContext = () => context(appId)
  const originalWindow = global.window
  global.window = {
    origin: 'http://localhost',
    crypto: require('node:crypto').webcrypto,
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    sessionStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  }
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  seed(client)
  try {
    const search = `?project=${PROJECT}${appId ? `&app=${appId}` : ''}&scope=android${filterSearch}`
    const html = renderToStaticMarkup(React.createElement(QueryClientProvider, { client },
      React.createElement(MemoryRouter, { initialEntries: [`/execution${search}`] },
        React.createElement(Page))))
    if (inspect) await inspect(client)
    return html
  } finally {
    contextModule.useEffectiveContext = original
    global.window = originalWindow
    client.clear()
  }
}

function assertOnlyApp(html, appId) {
  const own = appId === APP_A ? '应用 A' : appId === APP_B ? '应用 B' : null
  const other = appId === APP_A ? '应用 B' : '应用 A'
  if (own) assert.match(html, new RegExp(own))
  else {
    assert.match(html, /应用 A/)
    assert.match(html, /应用 B/)
  }
  if (appId) assert.ok(!html.includes(other), `应用 ${appId === APP_A ? 'A' : 'B'} 范围混入了 ${other}`)
}

test('TasksPage passes application and target scope to the server and renders the returned scope', async () => {
  const { TasksPage } = require('../src/pages/TasksPage.tsx')
  const endpoints = require('../src/api/endpoints.ts')
  const originalFetchTasks = endpoints.fetchTasks
  const items = [task(APP_A, 'A'), task(APP_B, 'B')]
  const seed = (client) => {
    for (const appId of [APP_A, APP_B, null]) {
      const scopedItems = appId ? items.filter((item) => item.application.id === appId) : items
      client.setQueryData(
        ['tasks', 'saved', '', '', '', PROJECT, appId, 'android'],
        { items: scopedItems },
      )
    }
  }
  let requested
  endpoints.fetchTasks = async (...args) => {
    requested = args
    const appId = args[7]
    const scopedItems = appId ? items.filter((item) => item.application.id === appId) : items
    return { items: scopedItems, total: scopedItems.length }
  }
  try {
    for (const appId of [APP_A, APP_B, null]) {
      const html = await renderScopedPage(TasksPage, appId, seed, async (client) => {
        const query = client.getQueryCache().getAll().find((entry) =>
          entry.queryKey[0] === 'tasks' && typeof entry.options.queryFn === 'function')
        await query.options.queryFn({ signal: new AbortController().signal, client })
      })
      assertOnlyApp(html, appId)
      assert.equal(requested[5], PROJECT)
      assert.equal(requested[6], true)
      assert.equal(requested[7], appId)
      assert.equal(requested[8], 'android')
    }
  } finally {
    endpoints.fetchTasks = originalFetchTasks
  }
})

test('报告请求携带应用范围，应用切换使用独立缓存，清除后恢复项目范围', async () => {
  const { ReportsPage } = require('../src/pages/ReportsPage.tsx')
  const endpoints = require('../src/api/endpoints.ts')
  const originalFetchRuns = endpoints.fetchRuns
  const items = [run(APP_A, 'A'), run(APP_B, 'B')]
  const seed = (client) => {
    client.setQueryData(['runs', 'reports', 'android', '', '', '', null, PROJECT], { items })
    for (const appId of [APP_A, APP_B, null]) {
      client.setQueryData(['runs', 'reports', 'android', '', '', '', null, PROJECT, appId], {
        items: appId ? items.filter((item) => item.application.id === appId) : items,
      })
    }
  }
  let requested
  endpoints.fetchRuns = async (...args) => { requested = args; return { items: [] } }
  try {
    for (const appId of [APP_A, APP_B, null]) {
      const html = await renderScopedPage(ReportsPage, appId, seed, async (client) => {
        const query = client.getQueryCache().getAll().find((entry) =>
          entry.queryKey[1] === 'reports' && typeof entry.options.queryFn === 'function')
        await query.options.queryFn({ signal: new AbortController().signal, client })
      })
      assertOnlyApp(html, appId)
      assert.equal(requested[0], 'android')
      assert.equal(requested[1], 50)
      assert.equal(requested[3].application_id, appId ?? undefined)
      assert.equal(requested[3].project_id, PROJECT)
      assert.equal(requested[3].state, 'completed')
    }
  } finally {
    endpoints.fetchRuns = originalFetchRuns
  }
})

test('报告从 URL 恢复搜索、模块和结论并请求同一过滤集合', async () => {
  const { ReportsPage } = require('../src/pages/ReportsPage.tsx')
  const endpoints = require('../src/api/endpoints.ts')
  const originalFetchRuns = endpoints.fetchRuns
  let requested
  endpoints.fetchRuns = async (...args) => { requested = args; return { items: [] } }
  try {
    const html = await renderScopedPage(ReportsPage, APP_A, (client) => {
      client.setQueryData(['runs', 'reports', 'android', '关键字', 'performance', 'attention', null, PROJECT, APP_A], { items: [] })
    }, async (client) => {
      const query = client.getQueryCache().getAll().find((entry) => entry.queryKey[1] === 'reports')
      await query.options.queryFn({ signal: new AbortController().signal })
    }, '&q=%E5%85%B3%E9%94%AE%E5%AD%97&test_type=performance&outcome=attention')
    assert.equal(requested[3].q, '关键字')
    assert.equal(requested[3].test_type, 'performance')
    assert.equal(requested[3].outcome, 'attention')
    assert.equal(requested[3].state, 'completed')
    assert.match(html, /value="关键字"/)
    assert.match(html, /value="attention" selected=""/)
    assert.match(html, /value="performance" selected=""/)
    assert.match(html, /清除筛选/)
  } finally {
    endpoints.fetchRuns = originalFetchRuns
  }
})

test('性能与联动分页在服务端先过滤，较早完成运行可同时用于分析和基线', async () => {
  const { PerfPage, mergePerformancePages } = require('../src/pages/PerfPage.tsx')
  const oldPerf = { ...run(APP_A, 'A'), id: 'old-perf', display_id: 'RUN-0001', name: '较早性能运行', test_type: 'performance', created_at: '2026-11-01T00:00:00Z' }
  const oldJoint = { ...run(APP_A, 'A'), id: 'old-joint', display_id: 'RUN-0002', name: '较早联动运行', test_type: 'joint', created_at: '2026-10-01T00:00:00Z' }
  const newerUi = Array.from({ length: 100 }, (_, index) => ({
    ...run(APP_A, 'A'), id: `ui-${index}`, display_id: `RUN-${String(index + 100).padStart(4, '0')}`,
    name: `较新 UI ${index}`, test_type: 'ui', created_at: new Date(Date.UTC(2026, 10, index + 1)).toISOString(),
  }))
  const seed = (client) => {
    client.setQueryData(['runs', 'perf', 'android', APP_A, PROJECT], { items: newerUi })
    for (const testType of ['performance', 'joint']) {
      const items = [testType === 'performance' ? oldPerf : oldJoint]
      for (const completedOnly of [false, true]) {
        client.setQueryData(['runs', 'perf-pages', 'android', PROJECT, APP_A, testType, completedOnly], {
          pages: [{ items, next_cursor: testType === 'performance' ? 'older-performance' : null }],
          pageParams: [undefined],
        })
      }
    }
    client.setQueryData(['baselines', APP_A], { items: [] })
    client.setQueryData(['gate-policies', APP_A], { items: [] })
  }
  assert.deepEqual(mergePerformancePages([{ items: [oldPerf] }]).map((item) => item.id), ['old-perf'])
  const html = await renderScopedPage(PerfPage, APP_A, seed)
  assert.match(html, /较早性能运行/)
  assert.match(html, /较早联动运行/)
  assert.ok(html.includes('value="old-perf"'), '分析与基线来源都应包含较早性能运行')
  assert.ok(html.includes('value="old-joint"'), '联动运行也应可选中')
  assert.ok(!html.includes('较新 UI 0'), '性能页不应取回并展示较新的 UI 运行')

  const merged = mergePerformancePages(
    [{ items: [oldJoint, oldPerf], next_cursor: 'next' }],
    [{ items: [oldPerf], next_cursor: null }],
  )
  assert.deepEqual(merged.map((item) => item.id), ['old-perf', 'old-joint'], '合并后按创建顺序去重排序')
})

test('性能来源查询按类型、完成态、应用、项目和游标发起，单页上限保持 50', async () => {
  const { PerfPage } = require('../src/pages/PerfPage.tsx')
  const endpoints = require('../src/api/endpoints.ts')
  const originalFetchRuns = endpoints.fetchRuns
  const calls = []
  endpoints.fetchRuns = async (...args) => { calls.push(args); return { items: [], next_cursor: null } }
  try {
    await renderScopedPage(PerfPage, APP_A, () => {}, async (client) => {
      const queries = client.getQueryCache().getAll().filter((entry) =>
        entry.queryKey[0] === 'runs' && entry.queryKey[1] === 'perf-pages' && typeof entry.options.queryFn === 'function')
      assert.equal(queries.length, 4)
      for (const query of queries) {
        await query.options.queryFn({ signal: new AbortController().signal, pageParam: 'next-page', client })
      }
    })
    assert.equal(calls.length, 4)
    for (const [scope, limit, , extra] of calls) {
      assert.equal(scope, 'android')
      assert.equal(limit, 50)
      assert.equal(extra.application_id, APP_A)
      assert.equal(extra.project_id, PROJECT)
      assert.equal(extra.cursor, 'next-page')
      assert.ok(['performance', 'joint'].includes(extra.test_type))
      assert.ok([undefined, 'completed'].includes(extra.state))
    }
    assert.deepEqual(calls.map((call) => call[3].test_type).sort(), ['joint', 'joint', 'performance', 'performance'])
    assert.equal(calls.filter((call) => call[3].state === 'completed').length, 2)
  } finally {
    endpoints.fetchRuns = originalFetchRuns
  }
})
