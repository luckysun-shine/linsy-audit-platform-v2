import { readdirSync, statSync } from 'node:fs'
import { resolve } from 'node:path'

const assets=resolve(process.cwd(),'dist/assets')
const names=readdirSync(assets)
const js=names.filter(name=>name.endsWith('.js')).map(name=>({name,size:statSync(resolve(assets,name)).size}))
const maps=names.filter(name=>name.endsWith('.map'))
const oversized=js.filter(item=>item.size>950*1024)
if(maps.length||oversized.length){if(maps.length)console.error('生产构建不得包含 source map');for(const item of oversized)console.error(`${item.name} 超过 950 KiB：${(item.size/1024).toFixed(1)} KiB`);process.exit(1)}
const largest=[...js].sort((a,b)=>b.size-a.size)[0]
console.log(`构建预算检查通过：最大 JS 包 ${largest.name} ${(largest.size/1024).toFixed(1)} KiB。`)
