import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const root = resolve(import.meta.dirname, '..')
const read = (path) => readFileSync(resolve(root, path), 'utf8')
const tokens = read('src/styles/tokens.css')
const standard = read('src/styles/ui-standard.css')
const entry = read('src/main.ts')

const requiredTokens = [
  '--linsy-vitality', '--linsy-immersive', '--font-body', '--font-caption',
  '--font-chart', '--control-height', '--page-inline', '--content-max',
  '--radius-md', '--shadow-subtle', '--space-4', '--space-6'
]
const requiredPrimitives = [
  '.platform-shell .ui-page', '.platform-shell .ui-card',
  '.platform-shell .ui-toolbar', '.platform-shell .ui-status',
  '.platform-shell .ui-empty'
]
const expectedImports = [
  "./styles/tokens.css", "./styles/global.css", "./styles/ui-standard.css"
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

if (failures.length) {
  console.error('UI 基线检查未通过：')
  failures.forEach((failure) => console.error(`- ${failure}`))
  process.exitCode = 1
} else {
  console.log('UI 基线检查通过：品牌令牌、通用组件和样式入口完整。')
}
