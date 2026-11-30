// postrms.mjs <linear.json> <X> : RMS vs Hammer of srgb(srgb(X*x)) (alpha 0 -> Hammer background 129 as given)
import fs from 'node:fs'; import path from 'node:path'; import { decodePng } from './png.mjs'
const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1')); const dir = path.join(here, '..', 'cache', 'png')
const r = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')); const X = +process.argv[3]
const enc = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055)
const hable = (y) => (y * 0.001 * 0.001 + 1) / (y * 0.001 + 1) - 1; const N = 1 / hable(2 ** 1.5); const f = (x) => Math.round(255 * enc(Math.min(1, enc(Math.min(1, hable(Math.min(2.8 * Math.max(0, x), 2 ** 1.5)) * N)))))
for (const [p, v] of Object.entries(r)) {
  if (v.startsWith('ERR')) continue
  const b = Buffer.from(v, 'base64'); const L = new Float32Array(b.buffer, b.byteOffset, b.length / 4)
  for (const file of fs.readdirSync(dir).filter((q) => q.endsWith('__' + p.replaceAll('/', '~') + '.png'))) {
    const { data } = decodePng(path.join(dir, file)); let s = 0, n = 0
    for (let i = 0; i < 256 * 256; i++) for (let k = 0; k < 3; k++) { const o = L[i * 4 + 3] > 0 ? f(L[i * 4 + k]) : f(0.040915); const d = o - data[i * 4 + k]; s += d * d; n++ }
    console.log(Math.sqrt(s / n).toFixed(2).padStart(7), file.split('__')[0].padEnd(12), p.split('/').pop())
  }
}
