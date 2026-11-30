// rmsbase.mjs <final.json>: RMS per material against the base-CS2 references: the cubehost batch cache (post bytes:
// our readback byte mapped back to its post byte) and, for paths only in game/csgo's interactive cache, the bytes as is
import fs from 'node:fs'; import { decodePng } from './png.mjs'
const S = process.argv[3]
const batch = new Set(fs.readFileSync(S + '/cache_base/batch_paths.txt', 'utf8').split('\n').map((l) => l.trim()))
const rb = (b) => Math.round(255 * (b / 255) ** (1 / 2.2)), inv = new Array(256).fill(-1)
for (let b = 255; b >= 0; b--) inv[rb(b)] = b
for (let v = 1; v < 256; v++) if (inv[v] < 0) inv[v] = inv[v - 1]
const r = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), rows = []
for (const [p, v] of Object.entries(r)) {
  const f = `${S}/cache_base/png/base__${p.replaceAll('/', '~')}.png`
  if (!fs.existsSync(f)) continue
  if (v.startsWith('ERR')) { rows.push([999, p, batch.has(p) ? 'batch' : 'interactive', v.slice(0, 90)]); continue }
  // a composite frame (prefix C:) is the 8-bit target as is: no post, no mapping
  const comp = v.startsWith('C:') || (process.env.COMPOSITES ?? '').split(',').includes(p)
  const a = Buffer.from(v.replace(/^C:/, ''), 'base64'), { data: b } = decodePng(f), post = batch.has(p) && !comp
  let s = 0; for (let i = 0; i < 65536; i++) for (let k = 0; k < 3; k++) { const x = post ? inv[a[i * 4 + k]] : a[i * 4 + k]; const d = x - b[i * 4 + k]; s += d * d }
  rows.push([Math.sqrt(s / 196608), p, post ? 'batch' : 'interactive', ''])
}
rows.sort((x, y) => x[0] - y[0])
for (const x of rows) console.log((x[0] === 999 ? 'ERR' : x[0].toFixed(2)).padStart(7), x[2].padEnd(11), x[1], x[3])
const ok = rows.filter((x) => x[0] < 999).map((x) => x[0])
const q = (t) => ok.filter((x) => x <= t).length
console.log(`n=${rows.length} drawn=${ok.length} errors=${rows.length - ok.length}; <=1: ${q(1)}  <=3: ${q(3)}  <=6: ${q(6)}  <=12: ${q(12)}  >12: ${ok.length - q(12)}; median ${ok.sort((a, b) => a - b)[ok.length >> 1]?.toFixed(2)}`)
