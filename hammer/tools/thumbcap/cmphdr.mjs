// cmphdr.mjs <a.f32> <b.f32>: per-channel mean and RMS difference of two 256x256 linear frames
import fs from 'node:fs'
const rd = (f) => { const b = fs.readFileSync(f); return new Float32Array(b.buffer, b.byteOffset, b.length / 4) }
const a = rd(process.argv[2]), b = rd(process.argv[3])
const m = [[0, 0, 0], [0, 0, 0]], d = [0, 0, 0]
for (let i = 0; i < 65536; i++) for (let k = 0; k < 3; k++) { m[0][k] += a[i * 4 + k]; m[1][k] += b[i * 4 + k]; d[k] += (a[i * 4 + k] - b[i * 4 + k]) ** 2 }
console.log('mean a', m[0].map((x) => (x / 65536).toFixed(4)), 'b', m[1].map((x) => (x / 65536).toFixed(4)), 'rms', d.map((x) => Math.sqrt(x / 65536).toFixed(4)))
for (const [x, y] of [[128, 128], [5, 5], [250, 250], [128, 5]]) { const i = (y * 256 + x) * 4; console.log(x, y, [...a.slice(i, i + 3)].map((v) => v.toFixed(4)), [...b.slice(i, i + 3)].map((v) => v.toFixed(4))) }
