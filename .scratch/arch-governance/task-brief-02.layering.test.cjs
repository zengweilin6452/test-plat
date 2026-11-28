/**
 * 前端分层方向守卫：低层不得 import 高层。
 *
 * 层级（从高到低）与每层允许 import 的目标层：
 *   pages       -> pages, components, store, lib, api, 根文件
 *   components  -> components, store, lib, api, 根文件
 *   store       -> store, lib, api, 根文件
 *   lib         -> lib, 根文件
 *   api         -> api, 根文件
 * 「根文件」指 src/ 下没有子目录的模块（constants.ts、types.ts 等）。
 *
 * 只统计能解析到 src/ 内真实文件的相对 import（from './x'）。
 */
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const test = require('node:test')

const SRC = path.join(__dirname, '..', 'src')

const ALLOWED = {
  pages: ['pages', 'components', 'store', 'lib', 'api', '(root)'],
  components: ['components', 'store', 'lib', 'api', '(root)'],
  store: ['store', 'lib', 'api', '(root)'],
  lib: ['lib', '(root)'],
  api: ['api', '(root)'],
}

function layerOf(srcRoot, file) {
  const parts = path.relative(srcRoot, file).split(path.sep)
  return parts.length > 1 ? parts[0] : '(root)'
}

function listSources(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) return listSources(full)
    return /\.(ts|tsx)$/.test(entry.name) && !entry.name.endsWith('.d.ts') ? [full] : []
  })
}

/**
 * 判定核心。source(file) 返回该文件的源码文本，exists(path) 判断路径是否存在；
 * 两者都由调用方提供，所以自检可以喂一棵虚构的文件树，不必改动真实源码。
 */
function upwardImports(srcRoot, files, source, exists) {
  const found = []
  for (const file of files) {
    const layer = layerOf(srcRoot, file)
    if (!(layer in ALLOWED)) continue
    source(file).split('\n').forEach((line, index) => {
      for (const match of line.matchAll(/\bfrom\s+['"](\.[^'"]+)['"]/g)) {
        const spec = match[1]
        if (!spec.startsWith('.')) continue
        const base = path.resolve(path.dirname(file), spec)
        const candidates = [base + '.ts', base + '.tsx', path.join(base, 'index.ts'), path.join(base, 'index.tsx')]
        const target = candidates.find(exists)
        if (!target) continue
        const targetLayer = layerOf(srcRoot, target)
        if (!ALLOWED[layer].includes(targetLayer)) {
          found.push(`${path.relative(srcRoot, file)}:${index + 1} (${layer}) -> ${spec} (${targetLayer})`)
        }
      }
    })
  }
  return found
}

test('前端分层：低层不得 import 高层', () => {
  const files = listSources(SRC)
  const read = (file) => fs.readFileSync(file, 'utf8')
  const exists = (candidate) => fs.existsSync(candidate) && fs.statSync(candidate).isFile()
  const violations = upwardImports(SRC, files, read, exists)
  assert.deepEqual(violations, [], '发现反向依赖：\n' + violations.join('\n'))
})

test('分层守卫会响：反向 import 必须被报出来，合法方向不得误报', () => {
  // 虚构文件树：不读写磁盘，逐条验证判定逻辑本身。
  const root = path.resolve('/virtual/src')
  const at = (...parts) => path.join(root, ...parts)
  const sources = new Map()
  const exists = (candidate) => {
    const rel = path.relative(root, path.resolve(candidate))
    const key = rel.replace(/\.tsx?$/, '').split(path.sep).join('/')
    return ['components/DebugDrawer', 'components/debug/debugModel', 'components/Toast', 'pages/UiPage',
      'pages/ReportsPage', 'components/Button', 'store/debugHandoff', 'store/scope', 'lib/debugTarget',
      'constants'].includes(key)
  }
  const check = (file, line) => {
    sources.set(file, line + '\n')
    return upwardImports(root, [file], (f) => sources.get(f), exists)
  }
  const handoff = at('store', 'debugHandoff.ts')
  const page = at('pages', 'UiPage.tsx')
  const drawer = at('components', 'DebugDrawer.tsx')
  const lib = at('lib', 'fmt.ts')
  const scope = at('store', 'scope.ts')

  // 必须报出来的反向依赖
  const mustFlag = [
    [handoff, "import type { DebugTarget } from '../components/DebugDrawer'", 'store -> components（治理前真实存在的那条）'],
    [handoff, "export { x } from '../components/debug/debugModel'", 'store -> components 的子目录'],
    [handoff, "import { useToast } from '../pages/UiPage'", 'store -> pages'],
    [lib, "import { fmt } from '../store/scope'", 'lib -> store'],
    [lib, "import { useToast } from '../components/Toast'", 'lib -> components'],
    [lib, "import { x } from '../pages/UiPage'", 'lib -> pages'],
  ]
  // 合法方向，不得误报
  const mustPass = [
    [page, "import { ReportsPage } from './ReportsPage'", '同层兄弟页面'],
    [page, "import { Button } from '../components/Button'", 'pages -> components'],
    [drawer, "import { useDebugHandoff } from '../store/debugHandoff'", 'components -> store'],
    [drawer, "import { DebugTarget } from '../lib/debugTarget'", 'components -> lib'],
    [handoff, "import type { DebugTarget } from '../lib/debugTarget'", 'store -> lib（治理后的方向）'],
    [lib, "import { STATUS_MAP } from '../constants'", 'lib -> 根文件'],
    [scope, "import { create } from 'zustand'", '外部包'],
    [scope, "import x from './missing'", '解析不到的路径'],
    [scope, "import type { DebugTarget } from '../lib/debugTarget'", 'type import 与普通 import 同等计入'],
  ]
  for (const [file, line, why] of mustFlag) {
    assert.notDeepEqual(check(file, line), [], `应报违规但没报：${why}：${line}`)
  }
  for (const [file, line, why] of mustPass) {
    assert.deepEqual(check(file, line), [], `不应报但误报了：${why}：${line}`)
  }
})

module.exports = { upwardImports, layerOf, ALLOWED }
