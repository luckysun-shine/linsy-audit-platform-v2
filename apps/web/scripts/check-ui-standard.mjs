import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'

const root = resolve(import.meta.dirname, '..')
const read = (path) => readFileSync(resolve(root, path), 'utf8')
const tokens = read('src/styles/tokens.css')
const standard = read('src/styles/ui-standard.css')
const entry = read('src/main.ts')
const layout = read('src/layouts/PlatformLayout.vue')
const router = read('src/router/index.ts')
const audit = read('src/views/audit/AuditWorkspace.vue')

const requiredTokens = [
  '--linsy-vitality', '--linsy-immersive', '--font-body', '--font-caption',
  '--font-chart', '--control-height', '--page-inline', '--content-max',
  '--radius-md', '--shadow-subtle', '--space-4', '--space-6',
  '--color-text-tertiary', '--color-warning'
]
const requiredPrimitives = [
  '.platform-shell .ui-page', '.platform-shell .ui-card',
  '.platform-shell .ui-toolbar', '.platform-shell .ui-status',
  '.platform-shell .ui-empty'
]
const expectedImports = [
  "./styles/tokens.css", "./styles/global.css", "./styles/ui-standard.css"
]
const requiredComponents = [
  'src/components/common/AppPageHeader.vue',
  'src/components/common/AppEmpty.vue',
  'src/components/common/AppSkeleton.vue',
]
const requiredUsage = [
  ['src/views/inspection/VisitLedger.vue', 'AppPageHeader'],
  ['src/views/supervision/ClueWorkspace.vue', 'AppPageHeader'],
  ['src/views/inspection/CaseWorkspace.vue', 'AppEmpty'],
  ['src/views/models/DataRequirementLedger.vue', 'AppEmpty'],
  ['src/views/risk/RiskTypeLibrary.vue', 'AppEmpty'],
  ['src/views/inspection/VisitLedger.vue', 'AppSkeleton'],
  ['src/views/supervision/ClueWorkspace.vue', 'AppSkeleton'],
  ['src/components/ledger/SmartLedger.vue', 'useQuerySync'],
  ['src/views/consultation/ConsultationLedger.vue', 'useQuerySync'],
  ['src/views/models/DataRequirementLedger.vue', 'useQuerySync'],
  ['src/views/supervision/ClueWorkspace.vue', 'useQuerySync'],
  ['src/views/risk/RiskTypeLibrary.vue', 'useQuerySync'],
]

const failures = []
for (const token of requiredTokens) {
  if (!tokens.includes(`${token}:`)) failures.push(`缺少设计令牌 ${token}`)
}
for (const selector of requiredPrimitives) {
  if (!standard.includes(selector)) failures.push(`缺少通用样式 ${selector}`)
}

let cursor = -1
for (const file of expectedImports) {
  const next = entry.indexOf(file)
  if (next < 0) failures.push(`main.ts 未引入 ${file}`)
  else if (next < cursor) failures.push(`样式引入顺序错误：${file}`)
  cursor = next
}

for (const file of requiredComponents) {
  try { read(file) } catch { failures.push(`缺少公共组件 ${file}`) }
}

if (!layout.includes("label: '监察业务'")) failures.push('菜单未合并监察业务分组')
if (!layout.includes("label: '模型与数据'")) failures.push('菜单未将模型列表调整为模型与数据')
if (!layout.includes("label: '审监报表'")) failures.push('审监报表未独立为菜单分组')
if (layout.includes("label: '监察管理'")) failures.push('菜单仍保留被拆开的监察管理分组')
if (!router.includes("title: '审计问题列表'")) failures.push('审计问题路由标题未统一')
if (audit.includes('问题发现') || audit.includes('审计问题在线登记')) failures.push('审计问题页面仍使用不一致命名')

for (const [file, token] of requiredUsage) {
  if (!read(file).includes(token)) failures.push(`${file} 未使用 ${token}`)
}

function walk(dir, files = []) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) walk(path, files)
    else if (/\.(vue|css)$/.test(name)) files.push(path)
  }
  return files
}

for (const file of walk(resolve(root, 'src'))) {
  const text = readFileSync(file, 'utf8')
  const rel = relative(root, file)
  if (/font-size:\s*(8|9|10)px/.test(text)) failures.push(`${rel} 仍有小于 11px 的业务文字`)
  if (/v-if="toast"[\s\S]{0,180}(CircleCheck|✓)/.test(text)) {
    failures.push(`${rel} 仍使用带成功对勾的本地提示`)
  }
  if (text.includes('剩余/超时')) failures.push(`${rel} 仍使用开发口径「剩余/超时」`)
  if (text.includes('统一聚合与下钻契约')) failures.push(`${rel} 仍露出开发用语`)
}

if (failures.length) {
  console.error('UI 基线检查未通过：')
  failures.forEach((failure) => console.error(`- ${failure}`))
  process.exitCode = 1
} else {
  console.log('UI 基线检查通过：令牌、公共组件、命名、提示和页面规范已对齐。')
}
