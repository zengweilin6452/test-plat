import { useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { describeError } from '../api/client'
import {
  executeTask,
  fetchBuilds,
  fetchResources,
  fetchSuiteVersions,
  fetchSuites,
  fetchTaskRevisions,
  patchTask,
} from '../api/endpoints'
import { moduleName, TARGET_CATALOG } from '../constants'
import { useEffectiveContext } from '../store/effectiveContext'
import { displayStatus, displayTaskStatus } from '../lib/display'
import { DASH, fmtDateTime } from '../lib/fmt'
import type {
  ReadinessIncompleteDetails,
  TaskReadiness,
  TaskRecord,
  TaskRevisionRecord,
} from '../types'
import { StatusBadge } from './Badge'
import { Button } from './Button'
import { Drawer } from './Dialog'
import { Empty } from './Empty'
import { Notice } from './Notice'
import { useToast } from './Toast'
import { ExecutionError } from './ExecutionError'
import { runLocation } from '../lib/navigation'
import { newRequestKey } from './wizard/wizardModel'

/** 后端可能返回 revisions 为数组或 { items } —— 两种都接住，缺失时返回空数组而不是假数据 */
function readRevisions(payload: unknown): TaskRevisionRecord[] {
  if (Array.isArray(payload)) return payload as TaskRevisionRecord[]
  if (payload && typeof payload === 'object') {
    const items = (payload as { items?: unknown }).items
    if (Array.isArray(items)) return items as TaskRevisionRecord[]
  }
  return []
}

/** 缺失项字段名兼容 missing / missing_checks / items —— 都从 details 里取，缺失就返回空 */
export function readMissingItems(details: unknown): string[] {
  if (!details || typeof details !== 'object') return []
  const bag = details as ReadinessIncompleteDetails
  const raw = bag.missing ?? bag.missing_checks ?? bag.items
  if (!Array.isArray(raw)) return []
  return raw.map((item) => {
    if (typeof item === 'string') return item
    if (item && typeof item === 'object') {
      const record = item as Record<string, unknown>
      const label = record.label ?? record.name ?? record.field ?? record.code
      if (typeof label === 'string') {
        const hint = record.hint ?? record.detail ?? record.message
        return typeof hint === 'string' && hint ? `${label}（${hint}）` : label
      }
      return JSON.stringify(item)
    }
    return String(item)
  })
}

const READINESS_LABEL: Record<TaskReadiness, string> = {
  draft: '未验证',
  validated: '已验证',
}

function ReadinessBadge({ readiness }: { readiness: TaskReadiness | null | undefined }) {
  if (!readiness) return <span className="muted small">{DASH}</span>
  return (
    <span className={'badge ' + (readiness === 'validated' ? 'green' : 'amber')}>
      <i className="dot" />
      {READINESS_LABEL[readiness] ?? readiness}
    </span>
  )
}

interface TaskDrawerProps {
  open: boolean
  /** 被点击的任务行；为空时抽屉不渲染内容 */
  task: TaskRecord | null
  onClose: () => void
}

export function TaskDrawer({ open, task, onClose }: TaskDrawerProps) {
  const ctx = useEffectiveContext()
  const { search } = useLocation()
  const navigate = useNavigate()
  const requestKey = useRef<string | null>(null)
  const queryClient = useQueryClient()
  const toast = useToast()
  const [validationError, setValidationError] = useState<ReturnType<typeof describeError> | null>(null)
  // 绑定表单：套件选择驱动版本列表；构建默认取最新修订已绑定的值
  const [suiteId, setSuiteId] = useState('')
  const [suiteVersionId, setSuiteVersionId] = useState('')
  const [buildId, setBuildId] = useState('')
  const [deviceId, setDeviceId] = useState('')
  // 抽屉拿到的 task 是列表快照：验证 / 绑定都会 bump lock_version，
  // 这里跟着响应更新，避免第二次保存拿着旧版本号撞 409 stale_version
  const [lockVersion, setLockVersion] = useState<number | null>(null)
  // 绑定会追加一条 draft 修订：本地 readiness 跟着回落，不能继续显示"已验证"
  const [readinessOverride, setReadinessOverride] = useState<TaskReadiness | null>(null)

  useEffect(() => {
    if (open) {
      setValidationError(null)
      requestKey.current = null
      setSuiteId('')
      setSuiteVersionId('')
      setBuildId('')
      setDeviceId('')
      setLockVersion(task?.lock_version ?? null)
      setReadinessOverride(null)
    }
  }, [open, task?.id])

  const revisionsQuery = useQuery({
    queryKey: ['task-revisions', task?.id],
    queryFn: ({ signal }) => fetchTaskRevisions(task!.id, signal),
    enabled: open && Boolean(task?.id),
    retry: false,
  })

  const revisionsError = revisionsQuery.isError ? describeError(revisionsQuery.error) : null
  const revisions = useMemo(() => {
    const items = readRevisions(revisionsQuery.data)
    return [...items].sort((a, b) => (b.revision ?? 0) - (a.revision ?? 0))
  }, [revisionsQuery.data])

  /** 最新修订：优先用修订接口的第 1 条；接口不可用时退回任务行字段（并明确标注来源） */
  const latestRevision = revisions[0] ?? null
  const readiness: TaskReadiness | null =
    readinessOverride ?? latestRevision?.readiness ?? task?.readiness ?? null
  const testType = latestRevision?.test_type ?? task?.test_type ?? null
  const boundBuildId = latestRevision?.build_id ?? null
  const boundSuiteVersionId = latestRevision?.suite_version_id ?? null
  const projectId = ctx.applications.find(app => app.id === task?.application.id)?.project_id
  const resources = useQuery({
    queryKey: ['resources', 'saved-config', projectId],
    queryFn: ({ signal }) => fetchResources('android', signal, projectId),
    enabled: open && task?.platform === 'android' && Boolean(projectId),
    retry: false,
  })

  const buildsQuery = useQuery({
    queryKey: ['builds', task?.application.id, ctx.projectId],
    queryFn: ({ signal }) => fetchBuilds(task!.application.id, signal),
    enabled: open && Boolean(task?.application.id),
    retry: false,
  })
  const suitesQuery = useQuery({
    queryKey: ['suites', testType, ctx.projectId],
    queryFn: ({ signal }) => fetchSuites(testType ?? undefined, signal, ctx.projectId),
    enabled: open && Boolean(testType),
    retry: false,
  })
  const versionsQuery = useQuery({
    queryKey: ['suite-versions', suiteId],
    queryFn: ({ signal }) => fetchSuiteVersions(suiteId, signal),
    enabled: open && Boolean(suiteId),
    retry: false,
  })

  // 只列本应用的构建与本类型的套件（/suites 不支持按应用过滤，前端筛）
  const builds = useMemo(
    () => (buildsQuery.data?.items ?? []).filter((item) => item.application_id === task?.application.id),
    [buildsQuery.data, task?.application.id],
  )
  const suites = useMemo(
    () => (suitesQuery.data?.items ?? []).filter((item) => item.application.id === task?.application.id),
    [suitesQuery.data, task?.application.id],
  )
  const versions = versionsQuery.data?.items ?? []

  // 补齐草稿的构建 / 套件版本绑定（CAS：lock_version）
  const bindMutation = useMutation({
    mutationFn: (body: { build_id?: string; suite_version_id?: string }) =>
      patchTask(task!.id, { lock_version: lockVersion ?? task!.lock_version, ...body }),
    onSuccess: (updated) => {
      setValidationError(null)
      requestKey.current = null
      setReadinessOverride(updated?.readiness ?? 'draft')
      if (typeof updated?.lock_version === 'number') setLockVersion(updated.lock_version)
      toast.show('已保存测试输入。', 'success')
      void queryClient.invalidateQueries({ queryKey: ['tasks'] })
      void queryClient.invalidateQueries({ queryKey: ['task-revisions', task?.id] })
    },
    onError: (error) => {
      const described = describeError(error)
      if (described.code === 'stale_version') {
        setValidationError(described)
        toast.show('任务已被他人更新，请关闭抽屉后重新打开再试。', 'error')
      } else {
        setValidationError(described)
      }
    },
  })

  // 只有选出了与当前绑定不同的值才允许保存，避免空 PATCH 追加无意义修订
  const bindDirty =
    (Boolean(buildId) && buildId !== (boundBuildId ?? '')) ||
    (Boolean(suiteVersionId) && suiteVersionId !== (boundSuiteVersionId ?? ''))

  const runMutation = useMutation({
    mutationFn: (taskId: string) => {
      requestKey.current ??= newRequestKey()
      return executeTask(taskId, {
        request_key: requestKey.current,
        ...(deviceId ? { device: { resource_id: deviceId } } : {}),
      })
    },
    onSuccess: (created) => {
      requestKey.current = null
      for (const key of ['runs', 'tasks', 'task-revisions', 'overview']) {
        void queryClient.invalidateQueries({ queryKey: [key] })
      }
      onClose()
      navigate(runLocation(search, created.id))
    },
  })

  const footer = task ? (
    <>
      <Button disabled={runMutation.isPending || bindMutation.isPending} onClick={onClose}>关闭</Button>
      {task.platform === 'android' ? (
        <Button kind="primary" icon="play" disabled={runMutation.isPending || bindMutation.isPending || bindDirty}
          onClick={() => runMutation.mutate(task.id)}>
          {runMutation.isPending ? '正在检查并提交…' : '运行测试'}
        </Button>
      ) : null}
    </>
  ) : null

  return (
    <>
    <Drawer
      open={open && Boolean(task)}
      onClose={() => { if (!runMutation.isPending && !bindMutation.isPending) onClose() }}
      title={task ? task.name : '任务详情'}
      description={
        task
          ? `${task.display_id} · ${TARGET_CATALOG[task.platform]?.label ?? task.platform} · ${moduleName(task.test_type)}`
          : undefined
      }
      footer={footer}
      footHint={task ? '保存配置会产生新修订；历史运行保留当时的固定输入' : undefined}
    >
      {!task ? null : (
        <>
          <div className="drawer-section">
            <h3>就绪状态</h3>
            <dl className="summary-dl">
              <dt>任务生命周期</dt>
              <dd>
                <StatusBadge status={displayTaskStatus(task.lifecycle, readiness)} />{' '}
                <span className="muted small">{task.lifecycle}</span>
              </dd>
              <dt>修订 readiness（配置就绪）</dt>
              <dd>
                <ReadinessBadge readiness={readiness} />
              </dd>
              <dt>最近一次运行（运行状态）</dt>
              <dd>
                {task.run ? (
                  <>
                     <StatusBadge status={displayStatus(task.run.state, task.run.outcome)} /> <Button size="small" onClick={() => { onClose(); navigate(runLocation(search, task.run!.id)) }}>查看运行详情</Button>{' '}
                    {task.run.outcome === null && task.run.state === 'completed' ? (
                      <span className="muted small">后端未给出结论</span>
                    ) : null}
                  </>
                ) : (
                  <span className="muted small">尚未产生运行（草稿不计入通过率）</span>
                )}
              </dd>
              <dt>修订总数</dt>
              <dd>{task.revision_count}</dd>
            </dl>
            <p className="muted small" style={{ marginTop: 8 }}>
              配置就绪（readiness = validated）只说明输入已通过校验；设备就绪由执行资源页与运行时的租约决定，
              两者任一不满足都不会真正开跑。
            </p>
            {task.platform === 'android' ? <label className="field mt">
              <span className="field-label">执行设备</span>
              <select value={deviceId} disabled={runMutation.isPending} onChange={event => {
                setDeviceId(event.target.value)
                requestKey.current = null
                runMutation.reset()
              }}>
                <option value="">使用配置中的设备</option>
                {(resources.data?.items ?? []).map(device => <option key={device.id} value={device.id} disabled={device.status !== 'ready'}>
                  {device.name}{device.busy ? ' · 占用中，可排队' : device.status !== 'ready' ? ' · 不可用' : ''}
                </option>)}
              </select>
            </label> : null}
            {resources.isError ? <ExecutionError title="设备列表读取失败" error={resources.error} /> : null}
            {runMutation.isError ? <ExecutionError error={runMutation.error} /> : null}
            {validationError ? <Notice tone="red" title={'保存失败（' + validationError.code + '）'}>
              {validationError.message}
            </Notice> : null}
          </div>

          <div className="drawer-section">
            <h3>绑定构建与套件版本</h3>
            <p className="muted small">
              运行使用已保存的构建与套件版本。
            </p>
            <dl className="summary-dl">
              <dt>当前绑定</dt>
              <dd className="mono">
                {boundBuildId ?? DASH} / {boundSuiteVersionId ?? DASH}
              </dd>
            </dl>

            {buildsQuery.isError || suitesQuery.isError ? (
              <Notice
                tone="red"
                title={
                  '绑定选项获取失败（' +
                  describeError(buildsQuery.error ?? suitesQuery.error).code +
                  '）'
                }
              >
                {describeError(buildsQuery.error ?? suitesQuery.error).message}
              </Notice>
            ) : (
              <>
                <div className="field">
                  <label htmlFor={`bind-build-${task.id}`}>构建版本</label>
                  <select
                    id={`bind-build-${task.id}`}
                    value={buildId || boundBuildId || ''}
                    onChange={(event) => setBuildId(event.target.value)}
                  >
                    <option value="">选择构建…</option>
                    {builds.map((build) => (
                      <option key={build.id} value={build.id}>
                        {build.version}
                        {build.build_key ? ` · ${build.build_key}` : ''}
                      </option>
                    ))}
                  </select>
                  {builds.length === 0 && !buildsQuery.isLoading ? (
                    <div className="field-hint">该应用还没有登记构建，先在应用页上传或登记构建。</div>
                  ) : null}
                </div>

                <div className="field">
                  <label htmlFor={`bind-suite-${task.id}`}>套件</label>
                  <select
                    id={`bind-suite-${task.id}`}
                    value={suiteId}
                    onChange={(event) => {
                      setSuiteId(event.target.value)
                      setSuiteVersionId('')
                    }}
                  >
                    <option value="">选择套件…</option>
                    {suites.map((suite) => (
                      <option key={suite.id} value={suite.id}>
                        {suite.name}
                        {suite.latest_version ? ` · v${suite.latest_version.version}` : ''}
                      </option>
                    ))}
                  </select>
                  {suites.length === 0 && !suitesQuery.isLoading ? (
                    <div className="field-hint">该应用还没有 {moduleName(testType)} 套件。</div>
                  ) : null}
                </div>

                <div className="field">
                  <label htmlFor={`bind-suite-version-${task.id}`}>套件版本</label>
                  <select
                    id={`bind-suite-version-${task.id}`}
                    value={suiteVersionId}
                    disabled={!suiteId}
                    onChange={(event) => setSuiteVersionId(event.target.value)}
                  >
                    <option value="">
                      {suiteId ? (versionsQuery.isLoading ? '加载中…' : '选择版本…') : '先选套件'}
                    </option>
                    {versions.map((version) => (
                      <option key={version.id} value={version.id}>
                        v{version.version}
                        {version.case_count !== undefined ? ` · ${version.case_count} 用例` : ''}
                      </option>
                    ))}
                  </select>
                  {versionsQuery.isError ? (
                    <div className="field-hint">版本清单获取失败：{describeError(versionsQuery.error).message}</div>
                  ) : null}
                </div>

                <div className="mt">
                  <Button
                    kind="primary"
                    disabled={bindMutation.isPending || !bindDirty}
                    onClick={() => {
                      const body: { build_id?: string; suite_version_id?: string } = {}
                      if (buildId && buildId !== boundBuildId) body.build_id = buildId
                      if (suiteVersionId && suiteVersionId !== boundSuiteVersionId) {
                        body.suite_version_id = suiteVersionId
                      }
                      bindMutation.mutate(body)
                    }}
                  >
                    {bindMutation.isPending ? '保存中…' : '保存绑定'}
                  </Button>
                  {!bindDirty ? (
                    <span className="muted small" style={{ marginLeft: 8 }}>
                      未修改
                    </span>
                  ) : null}
                </div>
              </>
            )}
          </div>

          <div className="drawer-section">
            <h3>最新修订摘要</h3>
            <dl className="summary-dl">
              <dt>应用</dt>
              <dd>
                {task.application.name} <span className="muted small">（{task.platform}）</span>
              </dd>
              <dt>测试类型</dt>
              <dd>
                {moduleName(latestRevision?.test_type ?? task.test_type)}
              </dd>
              <dt>修订号</dt>
              <dd className="mono">
                {latestRevision?.revision !== undefined && latestRevision?.revision !== null
                  ? `r${latestRevision.revision}`
                  : DASH}{' '}
                <span className="muted small mono">{latestRevision?.id ?? task.revision_id ?? DASH}</span>
              </dd>
              <dt>创建时间</dt>
              <dd>{revisionsError ? DASH : fmtDateTime(latestRevision?.created_at)}</dd>
              <dt>构建 / 套件</dt>
              <dd className="mono">
                {latestRevision?.build_id ?? DASH} / {latestRevision?.suite_version_id ?? DASH}
              </dd>
              <dt>created_by</dt>
              <dd>{latestRevision?.created_by ?? DASH}</dd>
            </dl>
            {!latestRevision && !revisionsQuery.isLoading && !revisionsError ? (
              <div className="muted small" style={{ marginTop: 8 }}>
                修订接口未返回该任务的修订记录；以上仅包含任务行自身字段。
              </div>
            ) : null}
          </div>

          <div className="drawer-section">
            <h3>修订历史</h3>
            {revisionsError ? (
              <Notice tone="red" title={'修订历史获取失败（' + revisionsError.code + '）'}>
                {revisionsError.message}
                {revisionsError.code === 'HTTP_404' || revisionsError.code === 'not_found' ? (
                  <div className="small" style={{ marginTop: 6 }}>
                    GET /api/v1/tasks/{task.id}/revisions 可能尚未上线，修订历史暂不可用。
                  </div>
                ) : null}
              </Notice>
            ) : revisionsQuery.isLoading ? (
              <Empty loading icon="tasks" title="正在加载修订历史" description="正在请求 /api/v1/tasks/{id}/revisions" />
            ) : revisions.length === 0 ? (
              <Empty icon="tasks" title="暂无修订记录" description="该任务还没有可展示的修订。" />
            ) : (
              <div className="rev-list">
                {revisions.map((revision, index) => (
                  <div key={revision.id} className={'rev-row' + (index === 0 ? ' latest' : '')}>
                    <span className="rev-no">{`r${revision.revision}`}</span>
                    <div className="grow">
                      <div className="flex" style={{ gap: 8 }}>
                        <ReadinessBadge readiness={revision.readiness} />
                        <span className="muted small">
                          {moduleName(revision.test_type)}
                        </span>
                        {index === 0 ? <span className="muted small">最新</span> : null}
                      </div>
                      <div className="rev-meta">
                        {fmtDateTime(revision.created_at)} · {revision.created_by ?? DASH}
                        {revision.bound_run_id ? ' · 已绑定运行，不可修改' : ''}
                      </div>
                      {revision.note ? <div className="rev-meta">{revision.note}</div> : null}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </Drawer>
    </>
  )
}
