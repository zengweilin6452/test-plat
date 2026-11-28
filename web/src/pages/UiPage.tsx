/**
 * UI 自动化（原型 #ui / L188 起）。
 *
 * 数据源：
 *  - 调试 / 模板：平台代理到活动调试会话的 vendor viewer（见 DebugDrawer / TemplateLibrary）
 *  - 套件：GET /api/v1/suites?test_type=ui；用例：GET /api/v1/suites/{id}/versions 里
 *    最新版本的 manifest.cases（schema 没有 cases 表，清单就存在 jsonb 里）
 * 硬约束：断言结果与失败现场都来自后端，接口未接入时只显示空态。
 */
import { useEffect, useMemo, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { describeError } from '../api/client'
import {
  fetchResources,
  fetchApplications,
  fetchSuiteVersions,
  fetchSuites,
} from '../api/endpoints'
import type { ResourceRecord } from '../types'
import type {
  SuiteCaseRecord,
  SuiteRecord,
  SuiteVersionRecord,
} from '../api/types'
import { SuiteRegistration } from '../components/InputRegistration'
import { TemplateLibrary } from '../components/TemplateLibrary'
import { DebugDrawer, type DebugTarget } from '../components/DebugDrawer'
import { Button } from '../components/Button'
import { LinkButton } from '../components/Button'
import { PageHeading, Panel, PanelHead } from '../components/Card'
import { ContextBar, PlannedNotice, PrimaryAction, Toolbar } from '../components/PageBits'
import { Empty } from '../components/Empty'
import { Notice } from '../components/Notice'
import { Table, type Column } from '../components/Table'
import { QuickRun } from '../components/QuickRun'
import type { TabItem } from '../components/Tabs'
import { MODULE_NAMES, TARGET_CATALOG, isImplementedPlatform } from '../constants'
import { DASH, fmtDateTime } from '../lib/fmt'
import type { PagePhase } from '../lib/pageState'
import { useDebugHandoff } from '../store/debugHandoff'
import { useEffectiveContext } from '../store/effectiveContext'
import type { ApplicationRecord } from '../types'
import { useTargetScope } from '../store/scope'
import type { Platform, TargetScope } from '../types'

type UiTab = 'suites' | 'cases' | 'debug' | 'templates'

/**
 * 调试目标跨刷新保留（sessionStorage，仅当前标签页）：
 * 页面刷新后仍能按同一浏览器身份回到原调试会话，而不是留下一个没人认领的
 * active 会话把设备占住。主动「返回设备池」会清掉它。
 */
const DEBUG_TARGET_KEY = 'testdock.debug.target'
const DEBUG_DEVICE_KEY = 'testdock.debug.device'

function readStoredDebugDeviceSerial(): string | null {
  try {
    return window.sessionStorage.getItem(DEBUG_DEVICE_KEY)
  } catch {
    return null
  }
}

function storeDebugDeviceSerial(serial: string): void {
  try {
    window.sessionStorage.setItem(DEBUG_DEVICE_KEY, serial)
  } catch {
    // 存储被禁用时，不影响当前页面内的调试。
  }
}

function readStoredDebugTarget(): DebugTarget | null {
  try {
    const raw = window.sessionStorage.getItem(DEBUG_TARGET_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as {
      resourceId?: unknown
      projectId?: unknown
      serial?: unknown
      label?: unknown
    } | null
    if (
      !parsed
      || typeof parsed.resourceId !== 'string'
      || !parsed.resourceId
      || typeof parsed.projectId !== 'string'
      || !parsed.projectId
      || typeof parsed.serial !== 'string'
      || !parsed.serial
    ) return null
    return {
      resourceId: parsed.resourceId,
      projectId: parsed.projectId,
      serial: parsed.serial,
      label: typeof parsed.label === 'string' ? parsed.label : parsed.serial,
    }
  } catch {
    return null
  }
}

function storeDebugTarget(target: DebugTarget | null): void {
  try {
    if (target?.serial) {
      window.sessionStorage.setItem(
        DEBUG_TARGET_KEY,
        JSON.stringify({
          resourceId: target.resourceId,
          projectId: target.projectId,
          serial: target.serial,
          label: target.label,
        }),
      )
    } else {
      window.sessionStorage.removeItem(DEBUG_TARGET_KEY)
    }
  } catch {
    // 隐私模式 / 存储被禁用：不影响当前页面内的恢复
  }
}

const TABS: TabItem<UiTab>[] = [
  { value: 'suites', label: '测试套件' },
  { value: 'cases', label: '测试用例' },
  { value: 'debug', label: '设备调试' },
  // F6：与调试模式按钮「图像框选」区分开——这个页签是跨会话的模板清单
  { value: 'templates', label: '模板库' },
]

/**
 * 目标端筛选：/suites 只支持 test_type 过滤，platform 过滤在页面做
 * （与设备页按 platform 过滤同一口径，不伪造后端能力）。
 */
export function filterSuites(items: SuiteRecord[], scope: TargetScope): SuiteRecord[] {
  return scope === 'all' ? items : items.filter((item) => item.application.platform === scope)
}

/**
 * 选中的版本：后端按 version 倒序返回；选中的号不存在（换了套件、或新 discover
 * 把版本号推到后面）时回落到最新版本，而不是显示一张空表。
 */
export function pickVersion(
  versions: SuiteVersionRecord[],
  versionNo: number | null,
): SuiteVersionRecord | null {
  if (versions.length === 0) return null
  return versions.find((item) => item.version === versionNo) ?? versions[0]
}

/**
 * 版本固定代码副本状态：没有副本的旧版本不能执行，必须要求重新发现。
 * `has_code_copy` 缺失（更老的接口）时不下结论，返回 null 由后端 readiness 兜底。
 */
export function versionCopyNotice(version: SuiteVersionRecord): string | null {
  if (version.has_code_copy !== false) return null
  return '该版本未保留固定代码副本：执行会被阻断，请用「重新发现」创建带副本的新版本。'
}

/**
 * 「执行记录」页签的占位文案：加载中不能说「还没有 UI 自动化运行」，
 * 规划中的目标端（iOS/Web）也不是真实空态，而是执行能力未接入。
 */
export function uiRunsEmptyCopy(
  phase: PagePhase,
  planned: boolean,
): { title: string; description: string } {
  if (phase === 'loading') {
    return {
      title: '正在加载 UI 执行记录',
      description: '正在请求 GET /api/v1/runs；返回前不判断有没有运行。',
    }
  }
  if (phase === 'error') {
    return {
      title: '执行记录暂不可用',
      description: '接口返回错误（见上方错误码），请稍后重试或刷新页面。',
    }
  }
  if (planned) {
    return {
      title: '该目标端尚未接入',
      description: 'iOS / Web 目标端暂无执行能力，接入后按同一套接口开通；当前可切换目标端为 Android。',
    }
  }
  return {
    title: '还没有 UI 自动化运行',
    description: '创建 UI 用例并提交运行后，执行记录会出现在这里。',
  }
}

export function UiPage({ mode = 'suites' }: { mode?: 'suites' | 'debug' | 'templates' }) {
  const { targetScope, setTargetScope } = useTargetScope()
  const navigate = useNavigate()
  const { search } = useLocation()
  // 工单 19：工作区携带应用身份；过滤与提交都锚定这个应用（AC-APP-01）
  const ctx = useEffectiveContext()
  const appId = ctx.appId
  const appsQuery = useQuery({
    queryKey: ['applications', 'all', ctx.projectId],
    queryFn: ({ signal }) => fetchApplications(signal, { include_archived: true }),
    retry: false,
  })
  const currentApp = (appsQuery.data?.items ?? []).find((app: ApplicationRecord) => app.id === appId) ?? null
  const [tab, setTab] = useState<UiTab>(mode)
  const [runSuite, setRunSuite] = useState<SuiteRecord | null>(null)
  const [wizardOpen, setWizardOpen] = useState(false)
  // /debug 深链：刷新后从 sessionStorage 恢复上次设备，重连原会话而不是
  // 留下无人认领的 active 会话。显式「返回设备池」会清空。
  const [debugTarget, setDebugTarget] = useState<DebugTarget | null>(
    () => (mode === 'debug' ? readStoredDebugTarget() : null),
  )
  // 执行资源页「打开调试」跳转进来：落在调试标签并锚定该设备（消费即清空）
  const consumeHandoff = useDebugHandoff((state) => state.consume)
  useEffect(() => {
    if (mode !== 'debug') return
    const pending = consumeHandoff()
    if (pending) setDebugTarget(pending)
  }, [consumeHandoff, mode])
  useEffect(() => {
    if (mode !== 'debug') return
    storeDebugTarget(debugTarget)
  }, [debugTarget, mode])
  // 保持调试工作区挂载，切换标签时保留当前会话。
  const [debugEngaged, setDebugEngaged] = useState(false)
  useEffect(() => {
    if (tab === 'debug') setDebugEngaged(true)
  }, [tab])
  // 聚焦投屏（审查 F2）：压缩页头、隐藏页签与检查面板，画面按视口高度放大。
  // 状态在页面持有——聚焦还要压 DebugDrawer 之外的页头/上下文条。
  const [debugFocus, setDebugFocus] = useState(false)
  // 套件 / 用例页签：选中的套件与版本（versionNo 为 null 表示看最新版本）
  const [suiteId, setSuiteId] = useState<string | null>(null)
  const [versionNo, setVersionNo] = useState<number | null>(null)
  const planned = !isImplementedPlatform(targetScope)
  const queryClient = useQueryClient()

  // ---- 调试 tab：ready 设备清单（与 DevicesPage 同源 /api/v1/resources）----
  const resourcesQuery = useQuery({
    queryKey: ['resources', targetScope, ctx.projectId],
    queryFn: ({ signal }) => fetchResources(targetScope, signal, ctx.projectId),
    enabled: tab === 'debug',
    retry: false,
  })
  // 调试设备按 serial 去重：同一物理设备按项目各登记一行（INV-09）。
  // 下拉只展示当前项目优先的那一行，但会话必须携带该行 resource_id/project_id。
  const readyDevices = useMemo(() => {
    const rows = (resourcesQuery.data?.items ?? []).filter(
      (item) => item.status === 'ready',
    )
    const byKey = new Map<string, ResourceRecord>()
    for (const row of rows) {
      const existing = byKey.get(row.resource_key)
      if (existing === undefined) {
        byKey.set(row.resource_key, row)
        continue
      }
      const preferCurrent =
        ctx.projectId && row.project_id === ctx.projectId && existing.project_id !== ctx.projectId
      if (preferCurrent) byKey.set(row.resource_key, row)
    }
    return [...byKey.values()]
  }, [resourcesQuery.data, ctx.projectId])
  const defaultDebugDevice = readyDevices.find((device) => !device.busy) ?? readyDevices[0]
  // 刷新或切换项目后，旧的 sessionStorage / handoff 目标必须重新锚定到当前项目资源。
  useEffect(() => {
    if (tab !== 'debug' || !resourcesQuery.isSuccess || !debugTarget) return
    const exact = readyDevices.find(
      (device) => device.id === debugTarget.resourceId && device.project_id === debugTarget.projectId,
    )
    if (exact) return
    const sameSerial = readyDevices.find((device) => device.resource_key === debugTarget.serial)
    setDebugTarget(sameSerial ? toDebugTarget(sameSerial) : null)
  }, [tab, resourcesQuery.isSuccess, readyDevices, debugTarget?.resourceId, debugTarget?.projectId, debugTarget?.serial])
  useEffect(() => {
    if (tab === 'debug' && !debugTarget && defaultDebugDevice) {
      const previous = readyDevices.find((device) => device.resource_key === readStoredDebugDeviceSerial())
      setDebugTarget(toDebugTarget(previous ?? defaultDebugDevice))
    }
  }, [tab, debugTarget, defaultDebugDevice, readyDevices])
  useEffect(() => {
    if (debugTarget) storeDebugDeviceSerial(debugTarget.serial)
  }, [debugTarget])

  // ---- 套件 / 用例 tab ----
  // 后端 P2 起就有 GET /suites 与 /suites/{id}/versions；用例清单不在独立表里，
  // 而是 suite_versions.manifest.cases，所以"用例"页签读的是所选版本。
  const suitesQuery = useQuery({
    queryKey: ['suites', 'ui', ctx.projectId],
    queryFn: ({ signal }) => fetchSuites('ui', signal, ctx.projectId),
    enabled: !planned && (tab === 'suites' || tab === 'cases'),
    retry: false,
  })
  const suites = useMemo(
    () => filterSuites(suitesQuery.data?.items ?? [], targetScope).filter((suite) => !appId || suite.application.id === appId),
    [suitesQuery.data, targetScope, appId],
  )

  // 未点过套件时默认看第一个：切到「用例」页签不需要先回套件页签点一下
  const activeSuiteId = suiteId ?? suites[0]?.id ?? null
  const activeSuite = suites.find((item) => item.id === activeSuiteId) ?? null

  const versionsQuery = useQuery({
    queryKey: ['suite-versions', activeSuiteId],
    queryFn: ({ signal }) => fetchSuiteVersions(activeSuiteId as string, signal),
    enabled: !planned && tab === 'cases' && Boolean(activeSuiteId),
    retry: false,
  })
  const versions = versionsQuery.data?.items ?? []
  const activeVersion = pickVersion(versions, versionNo)
  const suiteCases: SuiteCaseRecord[] = activeVersion?.manifest?.cases ?? []
  // 旧版本没有固定代码副本时不能执行：直接要求重新发现，不显示"未验证"就放行。
  const copyNotice = activeVersion ? versionCopyNotice(activeVersion) : null
  const suitesError = suitesQuery.isError ? describeError(suitesQuery.error) : null
  const versionsError = versionsQuery.isError ? describeError(versionsQuery.error) : null

  /** 打开某个套件的用例（切到「用例」页签并重置版本到最新） */
  function openSuite(suite: SuiteRecord) {
    setSuiteId(suite.id)
    setVersionNo(null)
    setTab('cases')
  }

  const suiteColumns: Column<SuiteRecord>[] = [
    {
      key: 'name',
      header: '套件 / 应用',
      render: (suite) => (
        <>
          <span className="task-name">{suite.name}</span>
          <div className="task-sub">{suite.application.name}</div>
        </>
      ),
    },
    {
      key: 'platform',
      header: '目标端',
      render: (suite) => (
        <span className="module-pill">
          {TARGET_CATALOG[suite.application.platform as Platform]?.label ??
            suite.application.platform}
        </span>
      ),
    },
    {
      key: 'version',
      header: '最新版本',
      render: (suite) =>
        suite.latest_version ? (
          <span className="mono">v{suite.latest_version.version}</span>
        ) : (
          <span className="muted small">未发现</span>
        ),
    },
    {
      key: 'cases',
      header: '用例数',
      align: 'right',
      render: (suite) =>
        suite.latest_version ? (
          <span className="mono">{suite.latest_version.case_count}</span>
        ) : (
          <span className="muted">{DASH}</span>
        ),
    },
    {
      key: 'discovered',
      header: '最近发现',
      render: (suite) => (
        <span className="muted small">
          {suite.latest_version ? fmtDateTime(suite.latest_version.created_at) : DASH}
        </span>
      ),
    },
    {
      key: 'action',
      header: '操作',
      align: 'right',
      render: (suite) => (
        <div className="flex"><LinkButton
          onClick={() => { setRunSuite(suite); setWizardOpen(true) }}
          disabled={!suite.latest_version}
          title={suite.latest_version ? undefined : '该套件还没有 discover 过，没有可运行的版本'}
        >运行套件</LinkButton><LinkButton
          onClick={() => openSuite(suite)}
          disabled={!suite.latest_version}
          title={suite.latest_version ? undefined : '该套件还没有 discover 过，没有用例可看'}
        >
          查看用例<span aria-hidden="true">›</span>
        </LinkButton></div>
      ),
    },
  ]

  const caseColumns: Column<SuiteCaseRecord>[] = [
    {
      key: 'case',
      header: '用例',
      render: (item) => <span className="mono small">{item.case_key}</span>,
    },
    {
      key: 'file',
      header: '文件',
      render: (item) => <span className="muted small">{item.file ?? DASH}</span>,
    },
    {
      key: 'entry',
      header: '入口',
      render: (item) => <span className="mono small">{item.entry ?? DASH}</span>,
    },
    {
      key: 'tags',
      header: '标签',
      render: (item) =>
        item.tags && item.tags.length > 0 ? (
          <span className="muted small">{item.tags.join(' · ')}</span>
        ) : (
          <span className="muted">{DASH}</span>
        ),
    },
  ]

  return (
    <>
      {debugFocus ? (
        // 聚焦投屏：页头压成一行，隐藏上下文条/规划提示等非操作必需内容（审查 F2/F3）
        <div className="between mb debug-focus-head">
          <h1>设备调试 · 聚焦投屏</h1>
          <div className="flex">
            <Button size="small" onClick={() => setDebugFocus(false)}>展开检查</Button>
          </div>
        </div>
      ) : (
        <>
          <PageHeading
            title={mode === 'debug' ? '设备调试' : mode === 'templates' ? '图像模板库' : 'UI 套件与用例'}
            description={mode === 'suites' ? '管理测试套件、固定代码版本和用例' : undefined}
            actions={mode === 'suites' ? <PrimaryAction label="运行测试" icon="play" onClick={() => { setRunSuite(null); setWizardOpen(true) }} /> : undefined}
          />
          <ContextBar
            scope={targetScope}
            onScopeChange={setTargetScope}
            extra={<span className="muted small">断言与现场证据均在后端留存</span>}
          />

          {planned ? (
            <div className="mb">
              <PlannedNotice scope={targetScope} />
            </div>
          ) : null}
        </>
      )}

      {currentApp && mode === 'suites' ? (
        <div className="mb">
          <Notice tone="blue" title={'当前工作区：' + currentApp.name}>
            运行与任务都锚定该应用（id {currentApp.id.slice(0, 8)}…）；清单已按此应用过滤。
            {currentApp.platform !== 'android'
              ? ' iOS/Web 仅支持保存草稿，不显示设备就绪，也不伪装真实执行。'
              : ''}
          </Notice>
        </div>
      ) : null}

      {tab === 'debug' ? null : (
        <Panel>
        <PanelHead
          title={TABS.find((item) => item.value === tab)?.label ?? ''}
          hint={
            tab === 'templates'
                  ? '跨会话管理图像模板与版本'
                  : tab === 'suites'
                    ? '套件来自 test_suites；用例数取自最新 discover 版本'
                    : '用例清单存在套件版本的 manifest 里，每次 discover 追加新版本'
          }
        />
        {tab === 'templates' ? (
          <TemplateLibrary />
        ) : tab === 'suites' ? (
          <>
            {currentApp ? <div className="panel-pad"><SuiteRegistration key={currentApp.id} applicationId={currentApp.id} testType="ui" onRegistered={(id) => { setSuiteId(id); void queryClient.invalidateQueries({ queryKey: ['suites'] }); void queryClient.invalidateQueries({ queryKey: ['suite-versions'] }) }} /></div> : null}
            {suitesError ? (
              <div className="mb" style={{ padding: '0 var(--space-9)' }}>
                <Notice tone="red" title={'套件列表获取失败（' + suitesError.code + '）'}>
                  {suitesError.message}
                </Notice>
              </div>
            ) : null}
            <Table
              columns={suiteColumns}
              rows={suites}
              rowKey={(suite) => suite.id}
              ariaLabel="用例套件"
              onRowClick={openSuite}
              empty={
                suitesQuery.isError ? (
                  <Empty
                    icon="layers"
                    title="套件清单暂不可用"
                    description="接口返回错误（见上方错误码），请稍后重试；这不代表没有登记套件。"
                  />
                ) : (
                  <Empty
                    icon="layers"
                    loading={suitesQuery.isLoading}
                    title={
                      suitesQuery.isLoading
                        ? '正在加载套件…'
                        : targetScope !== 'all' && (suitesQuery.data?.items.length ?? 0) > 0
                          ? // 套件存在但被目标端筛掉了：别让用户以为库里一个套件都没有
                            TARGET_CATALOG[targetScope].label + ' 还没有登记套件'
                          : '还没有登记任何套件'
                    }
                    description={
                      suitesQuery.isLoading
                        ? 'GET /api/v1/suites?test_type=ui'
                        : '套件由后端登记；每个套件用 POST /api/v1/suites/{id}/discover 收集用例生成版本。'
                    }
                  />
                )
              }
              footer={<span>共 {suites.length} 个套件 · 类型 {MODULE_NAMES.ui}</span>}
            />
          </>
        ) : tab === 'cases' ? (
          <>
            <div className="panel-pad"><Button size="small" onClick={() => setTab('suites')}>返回测试套件</Button></div>
            {suitesError ? (
              <div className="mb" style={{ padding: '0 var(--space-9)' }}>
                <Notice tone="red" title={'套件列表获取失败（' + suitesError.code + '）'}>
                  {suitesError.message}
                </Notice>
              </div>
            ) : null}
            {versionsError ? (
              <div className="mb" style={{ padding: '0 var(--space-9)' }}>
                <Notice tone="red" title={'套件版本获取失败（' + versionsError.code + '）'}>
                  {versionsError.message}
                </Notice>
              </div>
            ) : null}
            {activeSuiteId ? (
              <div style={{ padding: '0 var(--space-9)' }}>
                <Toolbar>
                  <label className="muted small" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    套件
                    <select
                      value={activeSuiteId}
                      onChange={(event) => {
                        setSuiteId(event.target.value || null)
                        setVersionNo(null)
                      }}
                      aria-label="选择套件"
                    >
                      {suites.map((suite) => (
                        <option key={suite.id} value={suite.id}>
                          {suite.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="muted small" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    版本
                    <select
                      value={activeVersion ? String(activeVersion.version) : ''}
                      onChange={(event) =>
                        setVersionNo(event.target.value ? Number(event.target.value) : null)
                      }
                      aria-label="选择版本"
                      disabled={versions.length === 0}
                    >
                      {versions.map((version) => (
                        <option key={version.id} value={String(version.version)}>
                          v{version.version} · {version.case_count} 条
                        </option>
                      ))}
                    </select>
                  </label>
                  {activeVersion ? (
                    <span className="muted small">
                      {activeVersion.source_commit ?? 'local'} · 发现于{' '}
                      {fmtDateTime(activeVersion.created_at)}
                    </span>
                  ) : null}
                </Toolbar>
              </div>
            ) : null}
            {copyNotice ? (
              <div className="mb" style={{ padding: '0 var(--space-9)' }}>
                <Notice tone="amber" title={'v' + (activeVersion?.version ?? '') + ' 没有固定代码副本'}>
                  {copyNotice}
                </Notice>
              </div>
            ) : null}
            <Table
              columns={caseColumns}
              rows={suiteCases}
              rowKey={(item, index) => item.case_key + ':' + index}
              ariaLabel="套件用例清单"
              empty={
                versionsQuery.isError ? (
                  <Empty
                    icon="layers"
                    title="用例清单暂不可用"
                    description="套件版本接口返回错误（见上方错误码），请稍后重试；这不代表该版本没有用例。"
                  />
                ) : (
                  <Empty
                    icon="layers"
                    loading={versionsQuery.isLoading}
                    title={
                      !activeSuiteId
                        ? '还没有可查看的套件'
                        : versionsQuery.isLoading
                          ? '正在加载用例…'
                          : activeVersion
                            ? '该版本没有用例清单'
                            : '这个套件还没有 discover 过'
                    }
                    description={
                      !activeSuiteId
                        ? '先在「用例套件」页签登记套件，或在后端用 POST /api/v1/suites/{id}/discover 收集用例。'
                        : activeVersion
                          ? 'manifest.cases 为空：discover 收集到 0 条用例时后端会拒绝写入版本。'
                          : 'POST /api/v1/suites/{id}/discover 会在宿主跑 pytest --collect-only 生成第一个版本。'
                    }
                  />
                )
              }
              footer={
                activeVersion ? (
                  <span>
                    共 {suiteCases.length} 条用例 · {activeSuite?.name ?? ''} v{activeVersion.version}
                  </span>
                ) : null
              }
            />
          </>
        ) : null}
        </Panel>
      )}

      {tab === 'debug' || debugEngaged ? (
        <div style={{ display: tab === 'debug' ? undefined : 'none' }}>
          <DebugDrawer
            open={debugEngaged || tab === 'debug'}
            target={debugTarget}
            devices={readyDevices}
            devicesLoading={resourcesQuery.isLoading}
            deviceListError={resourcesQuery.isError ? describeError(resourcesQuery.error) : null}
            onTargetChange={(target) => setDebugTarget(target)}
            focus={debugFocus}
            onFocusChange={setDebugFocus}
            onClose={() => {
              // 显式返回设备池：清掉跨刷新恢复意图，下次进入 /debug 不再自动连旧设备
              storeDebugTarget(null)
              setDebugTarget(null)
              setDebugEngaged(false)
              setDebugFocus(false)
              navigate({ pathname: '/devices', search })
            }}
          />
        </div>
      ) : null}


      {wizardOpen ? <QuickRun
        initialSuite={runSuite?.latest_version ? { applicationId: runSuite.application.id, id: runSuite.id, versionId: runSuite.latest_version.id } : undefined}
        onClose={() => setWizardOpen(false)}
      /> : null}
    </>
  )
}


function toDebugTarget(device: ResourceRecord): DebugTarget {
  return {
    resourceId: device.id,
    projectId: device.project_id,
    serial: device.resource_key,
    label: device.name,
  }
}
