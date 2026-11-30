// topng.mjs <linear.json> <X> <outdir>: side-by-side PNG (ours | Hammer) per material
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib'; import { decodePng } from './png.mjs'
const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1')); const dir = path.join(here, '..', 'cache', 'png')
const [jf, Xs, out] = process.argv.slice(2); const X = +Xs; fs.mkdirSync(out, { recursive: true })
const enc = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055)
const hable = (y) => (y * 0.001 * 0.001 + 1) / (y * 0.001 + 1) - 1; const N = 1 / hable(2 ** 1.5); const f = (x) => Math.round(255 * enc(Math.min(1, enc(Math.min(1, hable(Math.min(2.8 * Math.max(0, x), 2 ** 1.5)) * N)))))
const crcT = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c })
const crc = (b) => { let c = -1; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0 }
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]) }
function png(w, h, rgb) { const raw = Buffer.alloc((w * 3 + 1) * h); for (let y = 0; y < h; y++) rgb.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3); const ih = Buffer.alloc(13); ih.writeUInt32BE(w); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 2; return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]) }
const r = JSON.parse(fs.readFileSync(jf, 'utf8'))
for (const [p, v] of Object.entries(r)) {
  if (v.startsWith('ERR')) continue
  const b = Buffer.from(v, 'base64'); const L = new Float32Array(b.buffer, b.byteOffset, b.length / 4)
  const file = fs.readdirSync(dir).find((q) => q.endsWith('__' + p.replaceAll('/', '~') + '.png'))
  const H = file ? decodePng(path.join(dir, file)).data : null
  const rgb = Buffer.alloc(512 * 256 * 3)
  for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) { const i = y * 256 + x; for (let k = 0; k < 3; k++) { rgb[(y * 512 + x) * 3 + k] = L[i * 4 + 3] > 0 ? f(L[i * 4 + k]) : f(60 / 255); rgb[(y * 512 + 256 + x) * 3 + k] = H ? H[i * 4 + k] : 0 } }
  fs.writeFileSync(path.join(out, p.split('/').pop() + '.png'), png(512, 256, rgb))
}
