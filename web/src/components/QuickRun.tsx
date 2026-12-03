import { useId, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { executeRun, fetchApplications, fetchBuilds, fetchResources, fetchSuites, fetchSuiteVersions } from '../api/endpoints'
import { PERF_ITEM_OPTIONS, perfItemsLabel } from '../lib/perfItems'
import { useEffectiveContext } from '../store/effectiveContext'
import { useTargetScope } from '../store/scope'
import { Button } from './Button'
import { Dialog } from './Dialog'
import { ExecutionError } from './ExecutionError'
import { BuildRegistration, SuiteRegistration } from './InputRegistration'
import { Notice } from './Notice'
import { contextSearch, runLocation } from '../lib/navigation'
import { buildCreateTaskRequest, INITIAL_FORM, newRequestKey, scenarioOfVersion, validateStep1, validateStep2 } from './wizard/wizardModel'

interface QuickRunProps {
  onClose: () => void
  initialType?: 'ui' | 'perf'
  initialSuite?: { applicationId: string; id: string; versionId: string }
}

export function QuickRun({ onClose, initialType = 'ui', initialSuite }: QuickRunProps) {
  const ctx = useEffectiveContext()
  const { targetScope } = useTargetScope()
  const scopeAllowsAndroid = targetScope === 'all' || targetScope === 'android'
  const hasNonAndroidContext = !scopeAllowsAndroid || (ctx.application !== null && ctx.application.platform !== 'android')
  const client = useQueryClient()
  const navigate = useNavigate()
  const { search } = useLocation()
  const formId = useId()
  const [module, setModule] = useState(initialType)
  const [selectedApplicationId, setApplicationId] = useState<string | null>(initialSuite?.applicationId ?? null)
  const [suiteId, setSuiteId] = useState<string | null>(initialSuite?.id ?? null)
  const [versionId, setVersionId] = useState(initialSuite?.versionId ?? '')
  const [buildId, setBuildId] = useState('')
  const [resourceId, setResourceId] = useState<string | null>(null)
  const [save, setSave] = useState(false)
  const [name, setName] = useState('')
  const [duration, setDuration] = useState(INITIAL_FORM.duration)
  const [items, setItems] = useState(INITIAL_FORM.perfItems)
  const attempt = useRef<{ input: string; key: string } | null>(null)
  const applications = useQuery({
    queryKey: ['applications', 'wizard', ctx.projectId],
    queryFn: ({ signal }) => fetchApplications(signal, { project_id: ctx.projectId }),
    retry: false,
  })
  const androidApps = (applications.data?.items ?? []).filter(app => app.platform === 'android')
  const applicationId = selectedApplicationId ?? (scopeAllowsAndroid && ctx.application?.platform === 'android' ? ctx.application.id : '')
  const canAutoSelect = !hasNonAndroidContext && (!ctx.appId || ctx.application !== null)
  const application = androidApps.find(app => app.id === applicationId)
    ?? (selectedApplicationId === null && applicationId === '' && canAutoSelect && androidApps.length === 1 ? androidApps[0] : undefined)
  const projectId = application?.project_id
  const builds = useQuery({
    queryKey: ['builds', 'wizard', application?.id],
    queryFn: ({ signal }) => fetchBuilds(application!.id, signal),
    enabled: Boolean(application),
    retry: false,
  })
  const suites = useQuery({
    queryKey: ['suites', 'wizard', module, projectId],
    queryFn: ({ signal }) => fetchSuites(module === 'perf' ? 'performance' : 'ui', signal, projectId),
    enabled: Boolean(application),
    retry: false,
  })
  const suiteOptions = (suites.data?.items ?? []).filter(suite => suite.application.id === application?.id)
  const suite = suiteOptions.find(item => item.id === suiteId)
    ?? (suiteId === null && suiteOptions.length === 1 ? suiteOptions[0] : undefined)
  const versions = useQuery({
    queryKey: ['suite-versions', 'wizard', suite?.id],
    queryFn: ({ signal }) => fetchSuiteVersions(suite!.id, signal),
    enabled: Boolean(suite),
    retry: false,
  })
  const versionOptions = versions.data?.items ?? []
  const defaultVersion = module === 'ui'
    ? versionOptions.find(item => item.has_code_copy !== false) ?? versionOptions[0]
    : versionOptions[0]
  const version = versionOptions.find(item => item.id === versionId)
    ?? (versionId === '' ? defaultVersion : undefined)
  const buildOptions = builds.data?.items ?? []
  const build = buildOptions.find(item => item.id === buildId)
    ?? (buildId === '' ? buildOptions[0] : undefined)
  const devices = useQuery({
    queryKey: ['resources', 'wizard', projectId],
    queryFn: ({ signal }) => fetchResources('android', signal, projectId),
    enabled: Boolean(application),
    retry: false,
  })
  const deviceOptions = (devices.data?.items ?? []).filter(item => item.platform === 'android')
  const idleDevices = deviceOptions.filter(item => item.status === 'ready' && !item.busy)
  const device = deviceOptions.find(item => item.id === resourceId)
    ?? (resourceId === null && idleDevices.length === 1 ? idleDevices[0] : undefined)
  const scenario = module === 'perf' && version ? scenarioOfVersion(version) : null
  const lockedScenario = scenario !== null && scenario.duration_s !== null && scenario.items.length > 0
  const submit = useMutation({
    mutationFn: executeRun,
    onSuccess: (run, input) => {
      for (const key of ['runs', 'tasks', 'overview']) void client.invalidateQueries({ queryKey: [key] })
      const params = contextSearch(search)
      if (input.project_id) params.set('project', input.project_id)
      params.set('app', input.application_id)
      params.set('scope', input.platform)
      onClose()
      navigate(runLocation(params.toString(), run.id))
    },
  })
  const optionQueries = [applications, ...(application ? [suites, builds, devices] : []), ...(suite ? [versions] : [])]
  const requestError = optionQueries.find(query => query.isError)?.error
  const loading = optionQueries.some(query => query.isFetching && !query.data)
  const form = {
    ...INITIAL_FORM, module, name: save ? name : suite?.name.slice(0, 60) || '单次执行',
    applicationId: application?.id ?? '', identifier: application?.identifier ?? '',
    suiteId: suite?.id ?? '', suiteVersionId: version?.id ?? '', buildId: build?.id ?? '',
    resourceId: device?.status === 'ready' ? device.id : '',
    duration: scenario?.duration_s == null ? duration : String(scenario.duration_s),
    perfItems: scenario?.items.length ? scenario.items : items,
  }
  const problems = { ...validateStep1(form), ...validateStep2(form) }
  if (!suite) problems.suiteId = module === 'perf' ? '请选择性能场景。' : '请选择测试套件。'
  if (module === 'ui' && version?.has_code_copy === false) {
    problems.suiteVersionId = '该套件版本没有固定代码副本，请在 UI 自动化中重新发现并创建新版本。'
  }
  const errors = Object.values(problems)

  function run() {
    if (submit.isPending || loading || requestError || errors.length > 0) return
    const task = buildCreateTaskRequest(form)
    if (lockedScenario) delete task.config.perf
    const testType = module === 'perf' ? 'performance' as const : 'ui' as const
    const body = { ...task, test_type: testType, project_id: projectId, save_configuration: save }
    const input = JSON.stringify(body)
    if (attempt.current?.input !== input) attempt.current = { input, key: newRequestKey() }
    submit.mutate({ ...body, request_key: attempt.current.key })
  }

  return (
    <Dialog open onClose={() => { if (!submit.isPending) onClose() }} title="运行测试"
      footer={<>
        <Button onClick={onClose} disabled={submit.isPending}>取消</Button>
        <Button kind="primary" icon="play" type="submit" form={formId} disabled={submit.isPending || loading || Boolean(requestError) || errors.length > 0}>
          {submit.isPending ? '正在检查并提交…' : '运行测试'}
        </Button>
      </>}
    >
      <form id={formId} onSubmit={event => { event.preventDefault(); run() }}>
        <fieldset className="form-grid" disabled={submit.isPending} style={{ border: 0, margin: 0, padding: 0, minWidth: 0 }}>
          <div className="form-grid two">
            <label className="field"><span className="field-label">执行类型</span>
              <select value={module} onChange={event => { setModule(event.target.value as 'ui' | 'perf'); setSuiteId(null); setVersionId('') }}>
                <option value="ui">UI 自动化</option><option value="perf">性能测试</option>
              </select>
            </label>
            <label className="field"><span className="field-label">被测应用</span>
              <select value={application?.id ?? ''} onChange={event => { setApplicationId(event.target.value); setSuiteId(null); setVersionId(''); setBuildId(''); setResourceId(null) }}>
                <option value="">请选择应用</option>
                {androidApps.map(app => <option key={app.id} value={app.id}>{app.name} · {app.identifier}</option>)}
              </select>
            </label>
          </div>
          {hasNonAndroidContext && !application ? (
            <Notice tone="amber" title="当前一键执行仅支持 Android 真机">
              请在上方手动选择 Android 应用后继续。
            </Notice>
          ) : null}
          {applications.isSuccess && !androidApps.length ? (
            <Notice tone="amber" title="当前项目没有 Android 应用">
              <Link onClick={onClose} to={{ pathname: '/apps', search: contextSearch(search).toString() }}>登记被测应用</Link>
            </Notice>
          ) : null}
          <div className="form-grid two">
            <label className="field"><span className="field-label">{module === 'perf' ? '性能场景' : '测试套件'}</span>
              <select value={suite?.id ?? ''} disabled={!application} onChange={event => { setSuiteId(event.target.value); setVersionId('') }}>
                <option value="">请选择</option>
                {suiteOptions.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </label>
            <label className="field"><span className="field-label">执行设备</span>
              <select value={device?.id ?? ''} disabled={!application} onChange={event => setResourceId(event.target.value)}>
                <option value="">请选择设备</option>
                {deviceOptions.map(item => <option key={item.id} value={item.id} disabled={item.status !== 'ready'}>
                  {item.name} · {item.status === 'ready' ? (item.busy ? '占用中，可排队' : '可用') : ({ offline: '离线', unauthorized: '未授权', draining: '维护中' }[item.status] ?? item.status)}
                </option>)}
              </select>
            </label>
          </div>
          {application && suites.isSuccess && !suiteOptions.length && module === 'ui' ? (
            <Notice tone="amber" title="该应用尚未登记测试套件">
              <Link onClick={onClose} to={{ pathname: '/ui', search: new URLSearchParams({ app: application.id }).toString() }}>前往登记</Link>
            </Notice>
          ) : null}
          {application && devices.isSuccess && !deviceOptions.some(item => item.status === 'ready') ? (
            <Notice tone="amber" title="当前没有可执行的设备">
              <Link onClick={onClose} to={{ pathname: '/devices', search: new URLSearchParams({ project: application.project_id }).toString() }}>连接、授权并同步设备</Link>
            </Notice>
          ) : null}
          {application ? (
            <details open={Boolean(problems.buildId || problems.suiteVersionId)}>
              <summary>指定构建或套件版本</summary>
              <div className="form-grid two">
              <label className="field"><span className="field-label">构建</span>
                <select value={build?.id ?? ''} onChange={event => setBuildId(event.target.value)}>
                  <option value="" disabled>{builds.isFetching ? '正在读取构建…' : '没有已登记构建'}</option>
                  {buildOptions.map(item => <option key={item.id} value={item.id}>{item.version}（{item.build_key}）</option>)}
                </select>
              </label>
              <label className="field"><span className="field-label">套件版本</span>
                <select value={version?.id ?? ''} disabled={!suite} onChange={event => setVersionId(event.target.value)}>
                  <option value="" disabled>{suite ? '没有可用版本' : '请先选择套件'}</option>
                  {versionOptions.map(item => <option key={item.id} value={item.id}>v{item.version}{module === 'ui' && item.has_code_copy === false ? ' · 无固定代码副本' : ''}</option>)}
                </select>
              </label>
              </div>
            </details>
          ) : null}
          {application && builds.isSuccess && !buildOptions.length ? (
            <BuildRegistration key={application.id} applicationId={application.id} buildId="" resourceId={device?.id ?? ''} onRegistered={setBuildId} />
          ) : null}
          {application && module === 'perf' && suites.isSuccess ? <details open={suiteOptions.length === 0}>
            <summary>登记性能场景</summary>
            <SuiteRegistration key={application.id} applicationId={application.id} testType="performance"
              onRegistered={(id, registeredVersion) => { setSuiteId(id); setVersionId(registeredVersion ?? '') }} />
          </details> : null}
          {module === 'perf' && version ? lockedScenario ? (
            <p className="muted small">采集 {scenario.duration_s} 秒 · {perfItemsLabel(scenario.items)}</p>
          ) : (
            <div className="form-grid two">
              <label className="field"><span className="field-label">采集时长（秒）</span>
                <input inputMode="numeric" value={scenario?.duration_s ?? duration} readOnly={scenario?.duration_s != null} onChange={event => setDuration(event.target.value)} />
              </label>
              <div className="field">
                <span className="field-label">采集指标</span>
                {PERF_ITEM_OPTIONS.map(item => <label key={item.value} className="small">
                  <input type="checkbox" checked={(scenario?.items.length ? scenario.items : items).includes(item.value)}
                    disabled={Boolean(scenario?.items.length)}
                    onChange={event => setItems(event.target.checked ? [...items, item.value] : items.filter(value => value !== item.value))} /> {item.label}
                </label>)}
              </div>
            </div>
          ) : null}
          <label className="small"><input type="checkbox" checked={save} onChange={event => setSave(event.target.checked)} /> 保存为常用配置</label>
          {save ? <label className="field"><span className="field-label">配置名称</span>
            <input value={name} maxLength={60} onChange={event => setName(event.target.value)} />
          </label> : null}
          {!loading && !requestError && errors.length ? <Notice tone="red" title="请补全运行输入"><ul>{errors.map(message => <li key={message}>{message}</li>)}</ul></Notice> : null}
          {requestError ? <>
            <ExecutionError error={requestError} title="读取运行选项失败" />
            <Button disabled={optionQueries.some(query => query.isFetching)} onClick={() => {
              for (const query of optionQueries) if (query.isError) void query.refetch()
            }}>重新读取运行选项</Button>
          </> : null}
          {submit.isError ? <ExecutionError error={submit.error} /> : null}
        </fieldset>
      </form>
    </Dialog>
  )
}
