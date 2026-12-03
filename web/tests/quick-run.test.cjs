const assert = require('node:assert/strict')
const fs = require('node:fs')
const test = require('node:test')
const ts = require('typescript')
for (const extension of ['.ts', '.tsx']) require.extensions[extension] = (module, filename) => {
  const { outputText } = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    fileName: filename, compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
  })
  module._compile(outputText, filename)
}
const React = require('react')
const query = { ...require('@tanstack/react-query') }
const router = { ...require('react-router-dom') }
const context = require('../src/store/effectiveContext.tsx')
const scope = require('../src/store/scope.ts')
const Module = require('node:module')
const originalLoad = Module._load
Module._load = function (id, parent, ...args) {
  if (parent?.filename.endsWith('QuickRun.tsx')) {
    if (id === '@tanstack/react-query') return query
    if (id === 'react-router-dom') return router
  }
  return originalLoad.call(this, id, parent, ...args)
}
const { QuickRun } = require('../src/components/QuickRun.tsx')
Module._load = originalLoad
const app = { id: 'app', project_id: 'project', platform: 'android', identifier: 'com.example.app', name: '应用' }
const suite = { id: 'suite', name: '冒烟', application: app }
const version = { id: 'version', version: 1, has_code_copy: true }
const ready = { platform: 'android', id: 'ready', name: '手机', status: 'ready', busy: false }
function nodes(tree) {
  if (!tree || typeof tree !== 'object') return []
  return [tree, ...[tree.props?.children, tree.props?.footer].flat(Infinity).flatMap(nodes)]
}
function harness(overrides = {}, props = {}) {
  const state = [], submitted = [], retried = []
  let index = 0
  const data = { applications: [app], suites: [suite], 'suite-versions': [version], builds: [{ id: 'build' }], resources: [ready], ...overrides }
  const patches = [
    [React, 'useId', () => 'form'], [React, 'useRef', () => ({ current: null })],
    [React, 'useState', initial => { const key = index++; if (!(key in state)) state[key] = initial; return [state[key], value => { state[key] = value }] }],
    [query, 'useQueryClient', () => ({ invalidateQueries() {} })],
    [query, 'useQuery', ({ queryKey }) => {
      const value = data[queryKey[0]]
      return { data: Array.isArray(value) ? { items: value } : undefined, isSuccess: Array.isArray(value), isError: value instanceof Error, error: value instanceof Error ? value : null, isFetching: false, refetch: () => retried.push(queryKey[0]) }
    }],
    [query, 'useMutation', () => ({ mutate: body => submitted.push(body), isPending: false })],
    [router, 'useNavigate', () => () => {}], [router, 'useLocation', () => ({ search: '' })],
    [context, 'useEffectiveContext', () => ({ projectId: 'project', appId: 'app', application: app, ...overrides.context })],
    [scope, 'useTargetScope', () => ({ targetScope: 'android' })],
  ]
  const originals = patches.map(([object, key]) => object[key])
  for (const [object, key, value] of patches) object[key] = value
  return {
    data, submitted, retried,
    render() { index = 0; return QuickRun({ onClose() {}, ...props }) },
    close() { patches.forEach(([object, key], i) => { object[key] = originals[i] }) },
  }
}
function check(overrides, props, callback) {
  const h = harness(overrides, props)
  try { callback(h) } finally { h.close() }
}
const selects = tree => nodes(tree).filter(node => node.type === 'select')
const submitButton = tree => nodes(tree).find(node => node.props?.type === 'submit')
const messages = tree => JSON.stringify(tree)
test('one suite and one idle device can submit immediately using latest build/version', () => check({}, {}, h => {
  const tree = h.render()
  assert.equal(selects(tree)[2].props.value, 'suite')
  assert.equal(selects(tree)[3].props.value, 'ready')
  assert.equal(submitButton(tree).props.disabled, false)
  global.window = { crypto: require('node:crypto').webcrypto }
  try { nodes(tree).find(node => node.type === 'form').props.onSubmit({ preventDefault() {} }) } finally { delete global.window }
  assert.equal(h.submitted[0].suite_version_id, 'version')
  assert.equal(h.submitted[0].config.device.resource_id, 'ready')
}))
test('multiple suites or idle devices require a choice; busy device is never auto selected', () => {
  for (const override of [
    { suites: [suite, { ...suite, id: 'other' }] },
    { resources: [ready, { ...ready, id: 'other' }] },
    { resources: [{ ...ready, busy: true }] },
  ]) check(override, {}, h => assert.equal(submitButton(h.render()).props.disabled, true))
  check({ resources: [ready, { ...ready, id: 'busy', busy: true }] }, {}, h => assert.equal(selects(h.render())[3].props.value, 'ready'))
})
test('explicit suite and version win and explicitly selected busy device can queue', () => check({
  suites: [suite, { ...suite, id: 'chosen' }], 'suite-versions': [version, { ...version, id: 'pinned' }],
  resources: [ready, { ...ready, id: 'busy', busy: true }],
}, { initialSuite: { applicationId: 'app', id: 'chosen', versionId: 'pinned' } }, h => {
  let tree = h.render()
  assert.equal(selects(tree)[2].props.value, 'chosen')
  assert.equal(selects(tree)[5].props.value, 'pinned')
  selects(tree)[3].props.onChange({ target: { value: 'busy' } })
  tree = h.render()
  assert.equal(selects(tree)[3].props.value, 'busy')
  assert.equal(submitButton(tree).props.disabled, false)
}))
test('clearing a default is respected and validation updates after choosing again', () => check({}, {}, h => {
  selects(h.render())[3].props.onChange({ target: { value: '' } })
  let tree = h.render()
  assert.equal(selects(tree)[3].props.value, '')
  assert.equal(submitButton(tree).props.disabled, true)
  assert.match(messages(tree), /请选择已授权在线的设备/)
  selects(tree)[3].props.onChange({ target: { value: 'ready' } })
  tree = h.render()
  assert.equal(submitButton(tree).props.disabled, false)
  assert.doesNotMatch(messages(tree), /请选择已授权在线的设备/)
}))
test('missing builds/versions and legacy snapshot are visible before submit; explicit invalid version is preserved', () => {
  for (const override of [{ builds: [] }, { 'suite-versions': [] }, { 'suite-versions': [{ ...version, has_code_copy: false }] }]) check(override, {}, h => {
    const tree = h.render()
    assert.equal(submitButton(tree).props.disabled, true)
    assert.equal(nodes(tree).find(node => node.type === 'details').props.open, true)
    assert.match(messages(tree), /请补全运行输入/)
  })
  check({ 'suite-versions': [{ ...version, has_code_copy: false }, { ...version, id: 'good' }] }, {}, h => assert.equal(selects(h.render())[5].props.value, 'good'))
  check({ 'suite-versions': [{ ...version, has_code_copy: false }, { ...version, id: 'good' }] }, { initialSuite: { applicationId: 'app', id: 'suite', versionId: 'version' } }, h => {
    assert.equal(selects(h.render())[5].props.value, 'version')
    assert.equal(submitButton(h.render()).props.disabled, true)
  })
})
test('failed option queries retry in place and recovered inputs enable submit', () => check({ resources: new Error('network') }, {}, h => {
  let tree = h.render()
  assert.equal(submitButton(tree).props.disabled, true)
  nodes(tree).find(node => node.props?.children === '重新读取运行选项').props.onClick()
  assert.deepEqual(h.retried, ['resources'])
  h.data.resources = [ready]
  tree = h.render()
  assert.equal(submitButton(tree).props.disabled, false)
}))
test('unresolved explicit app context is not replaced by sole application', () => check({ context: { appId: 'missing', application: null } }, {}, h => {
  assert.equal(selects(h.render())[1].props.value, '')
  assert.equal(submitButton(h.render()).props.disabled, true)
}))

test('only Android resources are offered or selected for Android execution', () => {
  const ios = { ...ready, id: 'ios-device', platform: 'ios' }
  const web = { ...ready, id: 'web-device', platform: 'web' }
  for (const resources of [[ios], [web], [ios, web]]) check({ resources }, {}, h => {
    const tree = h.render()
    assert.equal(selects(tree)[3].props.value, '')
    assert.equal(nodes(selects(tree)[3]).filter(node => node.type === 'option').length, 1)
    assert.equal(submitButton(tree).props.disabled, true)
  })
  check({ resources: [ios, ready, web] }, {}, h => {
    const tree = h.render()
    assert.equal(selects(tree)[3].props.value, 'ready')
    assert.equal(nodes(selects(tree)[3]).filter(node => node.type === 'option').length, 2)
    assert.equal(submitButton(tree).props.disabled, false)
  })
})
test('explicitly clearing the application survives context and sole-app defaults', () => check({}, {}, h => {
  selects(h.render())[1].props.onChange({ target: { value: '' } })
  const tree = h.render()
  assert.equal(selects(tree)[1].props.value, '')
  assert.equal(submitButton(tree).props.disabled, true)
}))
