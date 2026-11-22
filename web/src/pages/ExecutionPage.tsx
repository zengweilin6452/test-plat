import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { describeError } from '../api/client'
import { fetchRuns } from '../api/endpoints'
import { StatusBadge } from '../components/Badge'
import { Button } from '../components/Button'
import { PageHeading, Panel } from '../components/Card'
import { Empty } from '../components/Empty'
import { Notice } from '../components/Notice'
import { ContextBar, PrimaryAction, Toolbar } from '../components/PageBits'
import { QuickRun } from '../components/QuickRun'
import { ReportDrawer } from '../components/ReportDrawer'
import { isRunTerminal, RunDrawer } from '../components/RunDrawer'
import { Table, type Column } from '../components/Table'
import { Tabs } from '../components/Tabs'
import { moduleName } from '../constants'
import { displayStatus } from '../lib/display'
import { fmtDateTime } from '../lib/fmt'
import { contextSearch, runLocation } from '../lib/navigation'
import { scopeKey, useEffectiveContext } from '../store/effectiveContext'
import { useTargetScope } from '../store/scope'
import type { RunRecord } from '../types'
import { ReportsPage } from './ReportsPage'
import { TasksPage } from './TasksPage'

const tabs = [
  { value: 'history', label: '运行历史' },
  { value: 'configs', label: '常用配置' },
  { value: 'reports', label: '报告' },
] as const

const runColumns = (search: string): Column<RunRecord>[] => [
  { key: 'name', header: '运行 / 编号', render: run => <><Link className="link-btn" to={runLocation(search, run.id)}>{run.name}</Link><div className="task-sub">{run.display_id}</div></> },
  { key: 'application', header: '应用 / 类型', render: run => <>{run.application.name}<div className="task-sub">{moduleName(run.test_type)}</div></> },
  { key: 'status', header: '状态', render: run => <StatusBadge status={displayStatus(run.state, run.outcome)} /> },
  { key: 'resource', header: '执行设备', render: run => run.resource ?? '—' },
  { key: 'time', header: '创建时间', render: run => fmtDateTime(run.created_at) },
]

export function ExecutionPage() {
  const { search } = useLocation()
  const navigate = useNavigate()
  const ctx = useEffectiveContext()
  const { targetScope } = useTargetScope()
  const [open, setOpen] = useState(false)
  const [report, setReport] = useState<RunRecord | null>(null)
  const params = new URLSearchParams(search)
  const selected = params.get('tab')
  const tab = selected === 'configs' || selected === 'reports' ? selected : 'history'
  const runId = tab === 'history' ? params.get('run') : null
  const filterKey = `${scopeKey(ctx.projectId, ctx.appId)}:${targetScope}`

  return <>
    <PageHeading title="执行中心" actions={<>
      <Link className="btn" to={{ pathname: '/perf', search: contextSearch(search).toString() }}>性能分析与门禁</Link>
      <PrimaryAction label="运行测试" icon="play" onClick={() => setOpen(true)} />
    </>} />
    <Tabs items={tabs} active={tab} ariaLabel="执行中心视图" onChange={next => {
      const query = contextSearch(search)
      if (next !== 'history') query.set('tab', next)
      navigate({ search: query.toString() })
    }} />
    {tab === 'configs' ? <TasksPage key={filterKey} /> : tab === 'reports' ? <ReportsPage key={filterKey} /> : <RunHistory key={filterKey} />}
    {open ? <QuickRun onClose={() => setOpen(false)} /> : null}
    {report && report.id === runId ? (
      <ReportDrawer key={report.id} open run={report} onClose={() => setReport(null)} />
    ) : runId ? (
      <RunDrawer key={runId} open runId={runId} onReport={setReport} onClose={() => {
        params.delete('run')
        navigate({ search: params.toString() }, { replace: true })
      }} />
    ) : null}
  </>
}

function RunHistory() {
  const ctx = useEffectiveContext()
  const { targetScope, setTargetScope } = useTargetScope()
  const { search } = useLocation()
  const navigate = useNavigate()
  const [keyword, setKeyword] = useState('')
  const [testType, setTestType] = useState(new URLSearchParams(search).get('test_type') ?? '')
  const [pages, setPages] = useState<string[]>([])
  const cursor = pages.at(-1)
  const runs = useQuery({
    queryKey: ['runs', 'history', targetScope, ctx.projectId, ctx.appId, keyword, testType, cursor],
    queryFn: ({ signal }) => fetchRuns(targetScope, 50, signal, {
      project_id: ctx.projectId, application_id: ctx.appId ?? undefined,
      q: keyword.trim(), test_type: testType, cursor,
    }),
    retry: false,
    refetchInterval: query => query.state.data?.items.some(run => !isRunTerminal(run.state)) ? 3000 : false,
  })
  const rows = runs.data?.items ?? []
  const next = runs.data?.next_cursor
  const error = runs.isError ? describeError(runs.error) : null
  const openRun = (run: RunRecord) => navigate(runLocation(search, run.id))

  return <>
    <ContextBar scope={targetScope} onScopeChange={setTargetScope} />
    <Panel>
      <div className="panel-pad"><Toolbar search={keyword} onSearch={value => { setKeyword(value); setPages([]) }}>
        <select aria-label="测试类型" value={testType} onChange={event => { setTestType(event.target.value); setPages([]) }}>
          <option value="">全部类型</option>
          <option value="ui">UI 自动化</option>
          <option value="performance">性能测试</option>
          <option value="joint">联动</option>
        </select>
      </Toolbar></div>
      {error ? <Notice tone="red" title="运行历史读取失败">{error.message}</Notice> : null}
      {runs.isLoading ? <Empty loading title="正在读取运行历史" /> : null}
      {runs.isSuccess && !rows.length ? <Empty title={keyword || testType ? '没有匹配的运行' : '还没有运行记录'} /> : null}
      {rows.length ? <Table columns={runColumns(search)} rows={rows} rowKey={run => run.id} ariaLabel="运行历史" onRowClick={openRun} /> : null}
      {pages.length || next ? <div className="panel-pad flex">
        <Button disabled={!pages.length || runs.isFetching} onClick={() => setPages(stack => stack.slice(0, -1))}>上一页</Button>
        <Button disabled={!next || runs.isFetching} onClick={() => { if (next) setPages(stack => [...stack, next]) }}>下一页</Button>
      </div> : null}
    </Panel>
  </>
}
