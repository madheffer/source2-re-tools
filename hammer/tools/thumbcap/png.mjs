import zlib from 'node:zlib'
import fs from 'node:fs'
export function decodePng(buf) {
  if (typeof buf === 'string') buf = fs.readFileSync(buf)
  let p = 8, w, h, bd, ct, idat = [], plte
  while (p < buf.length) {
    const len = buf.readUInt32BE(p), type = buf.toString('ascii', p + 4, p + 8), d = buf.subarray(p + 8, p + 8 + len)
    if (type === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); bd = d[8]; ct = d[9]; if (d[12]) throw new Error('interlaced') }
    else if (type === 'IDAT') idat.push(d)
    else if (type === 'PLTE') plte = d
    p += 12 + len
  }
  if (bd !== 8) throw new Error('bitdepth ' + bd)
  const ch = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 }[ct]
  const raw = zlib.inflateSync(Buffer.concat(idat)), stride = w * ch
  const out = new Uint8Array(w * h * 4), cur = new Uint8Array(stride), prev = new Uint8Array(stride)
  for (let y = 0; y < h; y++) {
    const f = raw[y * (stride + 1)], row = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1))
    for (let i = 0; i < stride; i++) {
      const a = i >= ch ? cur[i - ch] : 0, b = prev[i], c = i >= ch ? prev[i - ch] : 0
      let v = row[i]
      if (f === 1) v += a; else if (f === 2) v += b; else if (f === 3) v += (a + b) >> 1
      else if (f === 4) { const pp = a + b - c, pa = Math.abs(pp - a), pb = Math.abs(pp - b), pc = Math.abs(pp - c); v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c }
      cur[i] = v
    }
    for (let x = 0; x < w; x++) {
      const o = (y * w + x) * 4, s = x * ch
      if (ct === 2 || ct === 6) { out[o] = cur[s]; out[o + 1] = cur[s + 1]; out[o + 2] = cur[s + 2]; out[o + 3] = ct === 6 ? cur[s + 3] : 255 }
      else if (ct === 3) { const k = cur[s] * 3; out[o] = plte[k]; out[o + 1] = plte[k + 1]; out[o + 2] = plte[k + 2]; out[o + 3] = 255 }
      else { out[o] = out[o + 1] = out[o + 2] = cur[s]; out[o + 3] = ct === 4 ? cur[s + 1] : 255 }
    }
    prev.set(cur)
  }
  return { w, h, data: out }
}
