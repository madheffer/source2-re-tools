import fs from 'node:fs'
const r = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))
for (const [p, v] of Object.entries(r)) {
  if (v.startsWith('ERR')) { console.log(p, v); continue }
  const b = Buffer.from(v, 'base64'); const f = new Float32Array(b.buffer, b.byteOffset, b.length / 4)
  const px = (x, y) => Array.from(f.subarray((y * 256 + x) * 4, (y * 256 + x) * 4 + 4)).map((x) => +x.toFixed(4))
  console.log(p.split('/').pop(), 'c', px(128, 128), 'tl', px(3, 3), 'br', px(252, 252), 'mid-edge', px(128, 3))
}
