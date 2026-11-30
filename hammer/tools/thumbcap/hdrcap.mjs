// hdrcap.mjs: the capture's HDR target (1280x720 RGBA16F) -> its 256x256 top-left as float32 RGBA (out/hdr_cap.f32)
import fs from 'node:fs'
const dir = process.argv[2]
const b = fs.readFileSync(dir + '/rdc/hdr.raw'), h = new Uint16Array(b.buffer, b.byteOffset, b.length / 2)
const half = (x) => { const s = x >> 15 ? -1 : 1, e = (x >> 10) & 31, m = x & 1023; return e === 0 ? s * m * 2 ** -24 : e === 31 ? NaN : s * (1 + m / 1024) * 2 ** (e - 15) }
const o = new Float32Array(256 * 256 * 4)
for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) for (let k = 0; k < 4; k++) o[(y * 256 + x) * 4 + k] = half(h[(y * 1280 + x) * 4 + k])
fs.writeFileSync(dir + '/out/hdr_cap.f32', Buffer.from(o.buffer))
let s = [0, 0, 0]; for (let i = 0; i < 65536; i++) for (let k = 0; k < 3; k++) s[k] += o[i * 4 + k]
console.log('mean', s.map((v) => (v / 65536).toFixed(4)), 'px128', [...o.slice((128 * 256 + 128) * 4, (128 * 256 + 128) * 4 + 4)], 'px300?', half(h[(300 * 1280 + 300) * 4]))
