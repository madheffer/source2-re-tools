import { decodePng } from './png.mjs'
const { data } = decodePng(process.argv[2])
const at = (x, y) => data[(y * 256 + x) * 4 + (+process.argv[3] || 0)]
for (const y of [60, 128, 250]) console.log('y', y, [0, 16, 32, 64, 96, 128, 160, 192, 224, 240, 255].map((x) => at(x, y)).join(' '))
for (const x of [128, 250]) console.log('x', x, [40, 64, 96, 128, 160, 192, 224, 255].map((y) => at(x, y)).join(' '))
