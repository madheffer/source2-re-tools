import { decodePng } from './png.mjs'
const { data } = decodePng(process.argv[2])
for (let y = 8; y < 256; y += 40) console.log([8, 48, 88, 128, 168, 208, 248].map((x) => data[(y * 256 + x) * 4]).join('\t'))
