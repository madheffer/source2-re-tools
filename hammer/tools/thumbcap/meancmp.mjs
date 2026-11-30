// meancmp.mjs <rendered.json> <substr>: mean RGB of render and cache, and a few pixels, for materials matching substr
import fs from 'node:fs'; import path from 'node:path'; import { decodePng } from './png.mjs'
const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1')); const dir = process.env.CACHE_DIR ?? path.join(here, '..', 'cache', 'png')
const r = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))
for (const [p, v] of Object.entries(r)) {
  if (!p.includes(process.argv[3]) || v.startsWith('ERR')) continue
  const a = Buffer.from(v, 'base64')
  for (const f of fs.readdirSync(dir).filter((f) => f.endsWith('__' + p.replaceAll('/', '~') + '.png'))) {
    const { data: b } = decodePng(path.join(dir, f)); const ma = [0, 0, 0], mb = [0, 0, 0]
    for (let i = 0; i < 65536; i++) for (let k = 0; k < 3; k++) { ma[k] += a[i * 4 + k]; mb[k] += b[i * 4 + k] }
    console.log(p.split('/').pop(), f.split('__')[0], 'web', ma.map((x) => (x / 65536).toFixed(1)), 'hammer', mb.map((x) => (x / 65536).toFixed(1)))
    for (const [x, y] of [[32, 32], [128, 128], [200, 60], [64, 200]]) { const i = (y * 256 + x) * 4; console.log('  ', x, y, [...a.subarray(i, i + 3)], [...b.subarray(i, i + 3)]) }
  }
}
