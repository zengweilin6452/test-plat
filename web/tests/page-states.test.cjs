/**
 * 工单 09：页面四类状态（加载 / 失败 / 真实空态 / 部分缺失）的前端契约。
 *
 * 背景缺陷：Overview / Reports / Ui / Perf 把「请求还没回来」渲染成「还没有数据」，
 * 验收时会被误判为真实空态。这里用纯函数 + 静态渲染把「加载 ≠ 空」钉住。
 */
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

const SRC = path.join(__dirname, '..', 'src')

const { pagePhase } = require(path.join(SRC, 'lib', 'pageState.ts'))
const { Empty } = require(path.join(SRC, 'components', 'Empty.tsx'))
const { overviewFoot, passRateFoot, activeRunsCopy, recentRunsCopy } = require(
  path.join(SRC, 'pages', 'OverviewPage.tsx'),
)
const { reportsEmptyCopy } = require(path.join(SRC, 'pages', 'ReportsPage.tsx'))
const { perfAnalysisEmptyCopy, perfRunsEmptyCopy } = require(path.join(SRC, 'pages', 'PerfPage.tsx'))
const { PlatformProvider } = require(path.join(SRC, 'store', 'platform.tsx'))
const { OverviewPage } = require(path.join(SRC, 'pages', 'OverviewPage.tsx'))
const { AppsPage } = require(path.join(SRC, 'pages', 'AppsPage.tsx'))
const { UiPage } = require(path.join(SRC, 'pages', 'UiPage.tsx'))
const { PerfPage } = require(path.join(SRC, 'pages', 'PerfPage.tsx'))
const { DevicesPage } = require(path.join(SRC, 'pages', 'DevicesPage.tsx'))
const { TasksPage } = require(path.join(SRC, 'pages', 'TasksPage.tsx'))
const { ReportsPage } = require(path.join(SRC, 'pages', 'ReportsPage.tsx'))
const { IntegrationPage } = require(path.join(SRC, 'pages', 'IntegrationPage.tsx'))
const { DatabasePage } = require(path.join(SRC, 'pages', 'DatabasePage.tsx'))
const { identityCheckNote } = require(path.join(SRC, 'components', 'InputRegistration.tsx'))
const { copyExpression } = require(path.join(SRC, 'components', 'DebugDrawer.tsx'))
const { TaskDrawer } = require(path.join(SRC, 'components', 'TaskDrawer.tsx'))
const { ApiError } = require(path.join(SRC, 'api', 'client.ts'))
const effectiveContext = require(path.join(SRC, 'store', 'effectiveContext.tsx'))

function render(element) {
  return renderToStaticMarkup(element)
}

test('pagePhase 先判加载、再判失败、最后才判空', () => {
  assert.equal(pagePhase({ isLoading: true, isError: false, count: 0 }), 'loading')
  assert.equal(pagePhase({ isLoading: true, isError: false, count: 3 }), 'loading')
  assert.equal(pagePhase({ isLoading: false, isError: true, count: 0 }), 'error')
  assert.equal(pagePhase({ isLoading: false, isError: false, count: 0 }), 'empty')
  assert.equal(pagePhase({ isLoading: false, isError: false, count: 2 }), 'ready')
})

test('概览统计卡的脚注区分加载中、失败与已加载，不把加载失败说成「接口未接入」', () => {
  const overview = {
    application_total: 4,
    run_total: 9,
    run_running: 2,
    passed: 5,
    failed: 1,
    not_tested: 3,
    pass_rate: 83.3,
    needs_attention: 4,
    resource_total: 1,
    resource_ready: 1,
  }
  assert.match(overviewFoot(overview, 'ready'), /执行中 2 次/)
  assert.match(overviewFoot(overview, 'ready'), /已登记应用 4 个/)
  assert.match(overviewFoot(null, 'loading'), /正在加载/)
  assert.match(overviewFoot(null, 'error'), /失败/)
  assert.match(overviewFoot(null, 'empty'), /尚未返回/)
  for (const phase of ['loading', 'error', 'empty']) {
    assert.ok(!/接口未接入/.test(overviewFoot(null, phase)), phase + ' 时不能声称接口未接入')
  }
  // 通过率分母为 0 时后端给 null：显示破折号由 StatCard 负责，脚注只解释口径
  assert.match(passRateFoot({ ...overview, pass_rate: null }, 'ready'), /分母为 0/)
  assert.match(passRateFoot(null, 'loading'), /正在加载/)
  assert.match(passRateFoot(null, 'error'), /失败/)
})

test('概览两个运行面板：加载中不写「还没有运行记录」', () => {
  assert.match(activeRunsCopy('loading').title, /正在加载/)
  assert.match(activeRunsCopy('loading').description, /GET \/api\/v1\/runs/)
  assert.match(activeRunsCopy('empty').title, /没有执行中的运行/)
  assert.match(activeRunsCopy('ready').title, /没有执行中的运行/)
  assert.match(recentRunsCopy('loading').title, /正在加载/)
  assert.ok(!/还没有运行记录/.test(recentRunsCopy('loading').title))
  assert.match(recentRunsCopy('empty').title, /还没有运行记录/)
})

test('报告清单：加载中 / 无数据 / 筛选为空 / 失败四种文案互不冒用', () => {
  assert.match(reportsEmptyCopy('loading', false).title, /正在加载/)
  assert.match(reportsEmptyCopy('loading', false).description, /state=completed/)
  assert.ok(!/还没有已完成/.test(reportsEmptyCopy('loading', false).title))
  assert.match(reportsEmptyCopy('empty', false).title, /还没有已完成的运行/)
  assert.match(reportsEmptyCopy('empty', true).title, /没有匹配/)
  assert.match(reportsEmptyCopy('empty', true).description, /清除搜索关键词|全部模块/)
  assert.match(reportsEmptyCopy('error', false).title, /暂不可用/)
})

test('性能页的运行清单：加载中与规划中目标端都不冒充真实空态', () => {
  assert.match(perfAnalysisEmptyCopy('loading', false).title, /正在加载/)
  assert.match(perfAnalysisEmptyCopy('empty', false).title, /还没有已完成的性能运行/)
  assert.match(perfAnalysisEmptyCopy('empty', true).title, /尚未接入/)
  assert.match(perfRunsEmptyCopy('loading', false).title, /正在加载/)
  assert.ok(!/还没有性能运行/.test(perfRunsEmptyCopy('loading', false).title))
  assert.match(perfRunsEmptyCopy('empty', false).title, /还没有性能运行/)
  assert.match(perfRunsEmptyCopy('error', false).title, /暂不可用/)
})

test('加载态在 DOM 上与真实空态可区分（aria-busy / role=status / data-state）', () => {
  const loading = render(React.createElement(Empty, { loading: true, title: '正在加载运行记录' }))
  assert.match(loading, /aria-busy="true"/)
  assert.match(loading, /role="status"/)
  assert.match(loading, /data-state="loading"/)
  assert.match(loading, /正在加载运行记录/)

  const empty = render(React.createElement(Empty, { title: '还没有运行记录' }))
  assert.ok(!/aria-busy/.test(empty), '真实空态不能带 aria-busy')
  assert.match(empty, /data-state="empty"/)
})

test('身份未学习 / 未判定 / 冲突各有说人话的下一步', () => {
  assert.match(identityCheckNote(null), /尚未读取/)
  assert.match(identityCheckNote('unknown'), /未判定/)
  assert.match(identityCheckNote('conflict'), /身份冲突/)
  assert.match(identityCheckNote('match', 'pending'), /尚未学习完成/)
  assert.match(identityCheckNote('match', 'confirmed'), /已固定/)
})

test('配置有效与执行设备当前不可用在任务详情中分别呈现', () => {
  const projectId = '11111111-1111-4111-8111-111111111111'
  const appId = '22222222-2222-4222-8222-222222222222'
  const taskId = '33333333-3333-4333-8333-333333333333'
  const deviceId = '44444444-4444-4444-8444-444444444444'
  const originalUseEffectiveContext = effectiveContext.useEffectiveContext
  effectiveContext.useEffectiveContext = () => ({
    projectId,
    appId,
    applications: [{ id: appId, name: '应用 A', project_id: projectId }],
  })
  try {
    for (const readiness of ['validated', 'draft']) {
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
      client.setQueryData(['task-revisions', taskId], { items: [] })
      client.setQueryData(['builds', appId, projectId], { items: [] })
      client.setQueryData(['suites', 'ui', projectId], { items: [] })
      client.setQueryData(['resources', 'saved-config', projectId], {
        items: [{ id: deviceId, name: '离线测试机', platform: 'android', status: 'offline', busy: false }],
      })
      const task = {
        id: taskId,
        name: '配置详情测试',
        test_type: 'ui',
        platform: 'android',
        readiness,
        lifecycle: 'ready',
        application: { id: appId, name: '应用 A' },
        config: { package_name: 'com.example.app' },
        revision_count: 1,
        lock_version: 1,
        run: null,
      }
      const html = render(React.createElement(
        QueryClientProvider,
        { client },
        React.createElement(
          MemoryRouter,
          null,
          React.createElement(TaskDrawer, { open: true, task, onClose: () => undefined }),
        ),
      ))
      const statusSummary = /<dl class="summary-dl">([\s\S]*?)<\/dl>/.exec(html)?.[1] ?? ''
      assert.match(statusSummary, new RegExp(`class="badge ${readiness === 'validated' ? 'green' : 'amber'}"`))
      assert.match(html, new RegExp(`<option value="${deviceId}" disabled="">`))
      assert.match(html, /离线测试机/)
    }
  } finally {
    effectiveContext.useEffectiveContext = originalUseEffectiveContext
  }
})

test('复制表达式只在剪贴板真正写入后提示成功，避免假成功 toast', async () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, 'navigator')
  const messages = []
  const show = (message) => messages.push(message)
  const setNavigator = (value) =>
    Object.defineProperty(globalThis, 'navigator', { value, configurable: true })
  const flush = () => new Promise((resolve) => setTimeout(resolve, 0))
  try {
    // 非安全上下文 / 老浏览器：没有 clipboard，不能提示成功
    setNavigator({})
    copyExpression('xpath=//a', show)
    assert.match(messages.at(-1), /复制失败/)
    assert.ok(!messages.includes('表达式已复制'), '没有剪贴板时不能提示复制成功')

    messages.length = 0
    setNavigator({ clipboard: { writeText: () => Promise.resolve() } })
    copyExpression('xpath=//a', show)
    await flush()
    assert.deepEqual(messages, ['表达式已复制'])

    messages.length = 0
    setNavigator({ clipboard: { writeText: () => Promise.reject(new Error('denied')) } })
    copyExpression('xpath=//a', show)
    await flush()
    assert.match(messages.at(-1), /复制失败/)
    assert.ok(!messages.includes('表达式已复制'), '剪贴板拒绝时不能提示复制成功')
  } finally {
    if (original) Object.defineProperty(globalThis, 'navigator', original)
    else delete globalThis.navigator
  }
})

const PAGE_PROJECT = '11111111-1111-4111-8111-111111111111'
const PAGE_APP = '22222222-2222-4222-8222-222222222222'
const EMPTY_LIST = { items: [], total: 0 }
const EMPTY_RUN_PAGES = { pages: [{ ...EMPTY_LIST, next_cursor: null }], pageParams: [undefined] }
const OVERVIEW_EMPTY = {
  application_total: 0,
  run_total: 0,
  run_running: 0,
  passed: 0,
  failed: 0,
  not_tested: 0,
  pass_rate: null,
  needs_attention: 0,
  resource_total: 0,
  resource_ready: 0,
}

function setQueryPhase(client, queryKey, phase, data, errorCode) {
  const query = client.getQueryCache().build(client, {
    queryKey,
    queryFn: () => Promise.reject(new Error('SSR fixture must not fetch')),
  })
  if (phase === 'loading') {
    query.setState({
      data: undefined,
      dataUpdatedAt: 0,
      error: null,
      errorUpdatedAt: 0,
      status: 'pending',
      fetchStatus: 'fetching',
    })
  } else if (phase === 'error') {
    const error = new ApiError(errorCode, 'SSR fixture error', 500)
    Object.setPrototypeOf(error, ApiError.prototype)
    query.setState({
      data: undefined,
      dataUpdatedAt: 0,
      error,
      errorUpdatedAt: Date.now(),
      status: 'error',
      fetchStatus: 'idle',
    })
  } else {
    client.setQueryData(queryKey, data)
  }
}

function renderPageFixture(fixture, phase) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, retryOnMount: false, staleTime: Infinity } },
  })
  for (const entry of fixture.queries) {
    setQueryPhase(client, entry.key, entry.target ? phase : 'success', entry.data, entry.errorCode)
  }
  const originalWindow = Object.getOwnPropertyDescriptor(globalThis, 'window')
  const originalUseEffectiveContext = effectiveContext.useEffectiveContext
  const storage = { getItem: () => null, setItem: () => undefined, removeItem: () => undefined }
  Object.defineProperty(globalThis, 'window', {
    configurable: true,
    value: {
      origin: 'http://127.0.0.1:5174',
      crypto: require('node:crypto').webcrypto,
      localStorage: storage,
      sessionStorage: storage,
    },
  })
  effectiveContext.useEffectiveContext = () => ({
    projectId: PAGE_PROJECT,
    appId: PAGE_APP,
    applications: [{ id: PAGE_APP, name: '应用 A', project_id: PAGE_PROJECT }],
    refresh: () => undefined,
    setProject: () => undefined,
    setApplication: () => undefined,
    ...fixture.context,
  })
  try {
    const page = React.createElement(fixture.Page, fixture.props)
    const content = fixture.platformProvider
      ? React.createElement(PlatformProvider, null, page)
      : page
    return render(React.createElement(
      QueryClientProvider,
      { client },
      React.createElement(
        MemoryRouter,
        { initialEntries: [`${fixture.path}?project_id=${PAGE_PROJECT}&application_id=${PAGE_APP}&scope=android`] },
        content,
      ),
    ))
  } finally {
    effectiveContext.useEffectiveContext = originalUseEffectiveContext
    if (originalWindow) Object.defineProperty(globalThis, 'window', originalWindow)
    else delete globalThis.window
  }
}

function panelByTitle(html, title) {
  const heading = html.indexOf(`<h2>${title}</h2>`)
  assert.notEqual(heading, -1, `缺少面板：${title}`)
  const start = html.lastIndexOf('<section', heading)
  const end = html.indexOf('</section>', heading)
  return html.slice(start, end)
}

const perfTargetKeys = []
for (const testType of ['performance', 'joint']) {
  for (const completedOnly of [false, true]) {
    perfTargetKeys.push(['runs', 'perf-pages', 'android', PAGE_PROJECT, PAGE_APP, testType, completedOnly])
  }
}

const pageFixtures = [
  {
    name: 'OverviewPage',
    Page: OverviewPage,
    path: '/overview',
    queries: [
      { key: ['overview', 'android', PAGE_PROJECT, PAGE_APP], data: OVERVIEW_EMPTY },
      { key: ['runs', 'overview', 'android', PAGE_PROJECT, PAGE_APP], data: EMPTY_LIST, target: true, errorCode: 'SSR_OVERVIEW_ERROR' },
      { key: ['runs', 'overview-active', 'android', PAGE_PROJECT, PAGE_APP], data: EMPTY_LIST, target: true, errorCode: 'SSR_OVERVIEW_ERROR' },
    ],
  },
  {
    name: 'AppsPage',
    Page: AppsPage,
    path: '/apps',
    platformProvider: true,
    panelTitle: '项目',
    queries: [
      { key: ['applications', false], data: EMPTY_LIST },
      { key: ['projects', false], data: EMPTY_LIST, target: true, errorCode: 'SSR_PROJECTS_ERROR' },
    ],
  },
  {
    name: 'UiPage',
    Page: UiPage,
    path: '/ui',
    panelTitle: '测试套件',
    queries: [
      { key: ['applications', 'all', PAGE_PROJECT], data: EMPTY_LIST },
      { key: ['suites', 'ui', PAGE_PROJECT], data: EMPTY_LIST, target: true, errorCode: 'SSR_UI_ERROR' },
    ],
  },
  {
    name: 'PerfPage',
    Page: PerfPage,
    path: '/perf',
    queries: [
      ...perfTargetKeys.map((key) => ({ key, data: EMPTY_RUN_PAGES, target: true, errorCode: 'SSR_PERF_ERROR' })),
      { key: ['baselines', PAGE_APP], data: EMPTY_LIST },
      { key: ['gate-policies', PAGE_APP], data: EMPTY_LIST },
    ],
  },
  {
    name: 'DevicesPage',
    Page: DevicesPage,
    path: '/devices',
    queries: [
      { key: ['projects', 'all'], data: EMPTY_LIST },
      { key: ['resources', PAGE_PROJECT, 'android'], data: EMPTY_LIST, target: true, errorCode: 'SSR_DEVICES_ERROR' },
    ],
  },
  {
    name: 'TasksPage',
    Page: TasksPage,
    path: '/tasks',
    queries: [
      { key: ['tasks', 'saved', '', '', '', PAGE_PROJECT, PAGE_APP, 'android'], data: EMPTY_LIST, target: true, errorCode: 'SSR_TASKS_ERROR' },
    ],
  },
  {
    name: 'ReportsPage',
    Page: ReportsPage,
    path: '/reports',
    queries: [
      { key: ['runs', 'reports', 'android', '', '', '', null, PAGE_PROJECT, PAGE_APP], data: EMPTY_LIST, target: true, errorCode: 'SSR_REPORTS_ERROR' },
    ],
  },
  {
    name: 'IntegrationPage',
    Page: IntegrationPage,
    path: '/integration',
    successIsObject: true,
    queries: [
      { key: ['health'], data: { status: 'ok' }, target: true, errorCode: 'SSR_HEALTH_ERROR' },
    ],
  },
  {
    name: 'DatabasePage',
    Page: DatabasePage,
    path: '/database',
    queries: [
      { key: ['schema'], data: {}, target: true, errorCode: 'SSR_SCHEMA_ERROR' },
    ],
  },
]

for (const fixture of pageFixtures) {
  test(`${fixture.name} 的加载、失败与成功空态由渲染结果区分`, () => {
    const errorCode = fixture.queries.find((entry) => entry.target).errorCode
    const loading = renderPageFixture(fixture, 'loading')
    assert.match(loading, /data-state="loading"/)
    assert.match(loading, /role="status"/)
    assert.match(loading, /aria-busy="true"/)

    const error = renderPageFixture(fixture, 'error')
    const errorRegion = fixture.panelTitle ? panelByTitle(error, fixture.panelTitle) : error
    assert.match(errorRegion, new RegExp(errorCode))
    assert.doesNotMatch(errorRegion, /data-state="loading"/)
    if (fixture.name === 'AppsPage') assert.doesNotMatch(errorRegion, /data-state="empty"/)

    const empty = renderPageFixture(fixture, 'success')
    const emptyRegion = fixture.panelTitle ? panelByTitle(empty, fixture.panelTitle) : empty
    assert.doesNotMatch(emptyRegion, new RegExp(errorCode))
    assert.doesNotMatch(emptyRegion, /data-state="loading"/)
    if (fixture.successIsObject) assert.match(emptyRegion, /class="badge /)
    else assert.match(emptyRegion, /data-state="empty"/)
  })
}

test('UiPage 调试页在设备加载、读取失败与真实无设备时分别呈现', () => {
  const fixture = {
    name: 'UiPageDebug',
    Page: UiPage,
    path: '/debug',
    props: { mode: 'debug' },
    queries: [
      { key: ['applications', 'all', PAGE_PROJECT], data: EMPTY_LIST },
      { key: ['resources', 'android', PAGE_PROJECT], data: EMPTY_LIST, target: true, errorCode: 'SSR_DEBUG_DEVICES_ERROR' },
    ],
  }
  const loading = renderPageFixture(fixture, 'loading')
  assert.match(loading, /data-state="loading"/)
  assert.doesNotMatch(loading, /class="notice(?: |")/)

  const error = renderPageFixture(fixture, 'error')
  assert.match(error, /SSR_DEBUG_DEVICES_ERROR/)
  const noticeClasses = Array.from(error.matchAll(/<div class="(notice[^"]*)"/g), (match) => match[1])
  assert.ok(noticeClasses.length > 0)
  assert.ok(noticeClasses.every((value) => value.includes('red')), '读取失败不能再附带无设备空态提示')

  const empty = renderPageFixture(fixture, 'success')
  assert.doesNotMatch(empty, /SSR_DEBUG_DEVICES_ERROR|data-state="loading"/)
  assert.match(empty, /class="notice(?: |")/)
})

// 执行记录自 fdf753e 起统一在执行中心（ExecutionPage.RunHistory）；UiPage 不再渲染运行清单。
test('执行中心运行历史先判加载再判空，不允许「加载即空态」', () => {
  const history = fs.readFileSync(path.join(SRC, 'pages', 'ExecutionPage.tsx'), 'utf8')
  assert.match(history, /runs\.isLoading \? <Empty loading/, '运行历史缺少加载态分支')
  assert.match(history, /runs\.isSuccess && !rows\.length/, '运行历史的空态必须以请求成功为前提')
})


test('工作台分别展示较早活动运行与最近六条记录，并保留范围入口', () => {
  const recent = Array.from({ length: 6 }, (_, index) => ({
    id: `recent-${index}`, name: `新完成运行${index}`, display_id: `RUN-${index}`,
    state: 'completed', outcome: 'passed', platform: 'android', test_type: 'ui',
    created_at: '2026-12-01T00:00:00Z', progress: 100,
  }))
  const active = { ...recent[0], id: 'old-active', name: '较早仍在执行', state: 'running', outcome: null, progress: 25 }
  const html = renderPageFixture({
    Page: OverviewPage,
    path: '/overview',
    queries: [
      { key: ['overview', 'android', PAGE_PROJECT, PAGE_APP], data: { ...OVERVIEW_EMPTY, run_total: 57, run_running: 1 } },
      { key: ['runs', 'overview', 'android', PAGE_PROJECT, PAGE_APP], data: { items: recent, total: 57 } },
      { key: ['runs', 'overview-active', 'android', PAGE_PROJECT, PAGE_APP], data: { items: [active], total: 1 } },
    ],
  }, 'success')
  assert.match(panelByTitle(html, '执行中的运行'), /较早仍在执行/)
  assert.doesNotMatch(panelByTitle(html, '最近运行'), /较早仍在执行/)
  assert.match(panelByTitle(html, '最近运行'), /最多 6 条/)
  assert.match(html, /active_only=true/)
  assert.match(html, /outcome=attention/)
  assert.match(html, /每 10 秒/)
})


test('工作台确认上下文时显示加载，错误时不展示空运行或旧统计', () => {
  const fixture = pageFixtures.find((entry) => entry.name === 'OverviewPage')
  const loading = renderPageFixture({ ...fixture, context: { loading: true } }, 'success')
  assert.match(loading, /正在确认项目与应用/)
  assert.match(loading, /data-state="loading"/)
  assert.doesNotMatch(loading, /当前没有执行中的运行|还没有运行记录|class="stats"/)
  const error = renderPageFixture({ ...fixture, context: { loading: false, error: '范围读取失败' } }, 'success')
  assert.match(error, /当前上下文无效|范围读取失败/)
  assert.match(error, /重新读取范围/)
  assert.doesNotMatch(error, /当前没有执行中的运行|还没有运行记录|class="stats"|刷新概览/)
})
