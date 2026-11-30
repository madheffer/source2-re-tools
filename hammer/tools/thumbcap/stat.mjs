import { decodePng } from './png.mjs'
for (const f of process.argv.slice(2)) {
  const { w, h, data } = decodePng(f)
  const px = (x, y) => [...data.subarray((y * w + x) * 4, (y * w + x) * 4 + 3)]
  console.log(f.split(/[\/]/).pop(), w, h, 'corners', px(0,0), px(w-1,h-1), 'mid', px(w>>1,h>>1), 'r200', px(128,200), px(10,250))
}
