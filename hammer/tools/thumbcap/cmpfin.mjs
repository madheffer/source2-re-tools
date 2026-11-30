// cmpfin.mjs <final.json> <path> <capture-final.bgra> [raw]: RMS of our render against a captured final frame (the
// batch path's post bytes; ours mapped back as rmsbase does unless `raw`)
import fs from 'node:fs'
const [jf, p, bgra, raw] = process.argv.slice(2)
const rb = (b) => Math.round(255 * (b / 255) ** (1 / 2.2)), inv = new Array(256).fill(-1)
for (let b = 255; b >= 0; b--) inv[rb(b)] = b
for (let v = 1; v < 256; v++) if (inv[v] < 0) inv[v] = inv[v - 1]
const v = JSON.parse(fs.readFileSync(jf, 'utf8'))[p]; const comp = v.startsWith('C:')
const a = Buffer.from(v.replace(/^C:/, ''), 'base64'), b = fs.readFileSync(bgra)
let s = 0; for (let i = 0; i < 65536; i++) for (let k = 0; k < 3; k++) { const x = raw || comp ? a[i * 4 + k] : inv[a[i * 4 + k]]; const d = x - b[i * 4 + (2 - k)]; s += d * d }
console.log(Math.sqrt(s / 196608).toFixed(2), p)
