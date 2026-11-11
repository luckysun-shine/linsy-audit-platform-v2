import { readdirSync, readFileSync, statSync } from 'node:fs'
import { resolve, relative } from 'node:path'

const workspace=resolve(process.cwd(),'../..')
const roots=[resolve(workspace,'apps/api/app'),resolve(workspace,'apps/web/src'),resolve(workspace,'.github')]
const ignored=new Set(['node_modules','dist','__pycache__','.test-deps'])
const rules=[
  ['private key',/-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/],
  ['AWS access key',/AKIA[0-9A-Z]{16}/],
  ['OpenAI-style secret',/\bsk-[A-Za-z0-9_-]{32,}\b/],
  ['GitHub token',/\bgh[pousr]_[A-Za-z0-9]{30,}\b/],
]
const findings=[]
function walk(path){for(const name of readdirSync(path)){if(ignored.has(name))continue;const full=resolve(path,name);const info=statSync(full);if(info.isDirectory())walk(full);else if(/\.(?:py|ts|vue|js|mjs|ya?ml|json)$/.test(name)){const content=readFileSync(full,'utf8');for(const [label,pattern] of rules)if(pattern.test(content))findings.push(`${relative(workspace,full)}: ${label}`)}}}
for(const root of roots)walk(root)
if(findings.length){console.error(`敏感信息扫描失败：\n${findings.join('\n')}`);process.exit(1)}
console.log('敏感信息扫描通过：未发现私钥或高风险令牌。')
