// rms.mjs <rendered.json>: per material RMS (0..255 levels, RGB) of the rendered pixels against every Hammer cache PNG of it
import fs from 'node:fs'
import path from 'node:path'
import { decodePng } from './png.mjs'
const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1'))
const dir = process.env.CACHE_DIR ?? path.join(here, '..', 'cache', 'png')
const r = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))
const files = fs.readdirSync(dir)
const rows = []
for (const [p, v] of Object.entries(r)) {
  const key = p.replaceAll('/', '~') + '.png'
  for (const f of files.filter((f) => f.endsWith('__' + key))) {
    if (v.startsWith('ERR')) { rows.push([p, f.split('__')[0], v]); continue }
    const a = Buffer.from(v, 'base64'), { data: b } = decodePng(path.join(dir, f))
    let s = 0; for (let i = 0; i < a.length; i += 4) for (let k = 0; k < 3; k++) { const d = a[i + k] - b[i + k]; s += d * d }
    rows.push([p, f.split('__')[0], Math.sqrt(s / (a.length / 4 * 3)).toFixed(2)])
  }
}
for (const x of rows) console.log(x[2].padStart(8), x[1].padEnd(10), x[0])
