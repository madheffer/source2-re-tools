// sbsfin.mjs <final.json> <path> <capture.bgra> <out.png>: ours (raw bytes) | the captured final frame
import fs from 'node:fs'; import zlib from 'node:zlib'
const [jf, p, bgra, out] = process.argv.slice(2)
const a = Buffer.from(JSON.parse(fs.readFileSync(jf, 'utf8'))[p].replace(/^C:/, ''), 'base64'), b = fs.readFileSync(bgra)
const W = 512, H = 256, rgb = Buffer.alloc(W * H * 3)
for (let y = 0; y < H; y++) for (let x = 0; x < 256; x++) { const i = (y * 256 + x) * 4; for (let k = 0; k < 3; k++) { rgb[(y * W + x) * 3 + k] = a[i + k]; rgb[(y * W + x + 256) * 3 + k] = b[i + 2 - k] } }
const crcT = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c })
const crc = (bb) => { let c = -1; for (const x of bb) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0 }
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]) }
const raw = Buffer.alloc((W * 3 + 1) * H); for (let y = 0; y < H; y++) rgb.copy(raw, y * (W * 3 + 1) + 1, y * W * 3, (y + 1) * W * 3)
const ih = Buffer.alloc(13); ih.writeUInt32BE(W); ih.writeUInt32BE(H, 4); ih[8] = 8; ih[9] = 2
fs.writeFileSync(out, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]))
