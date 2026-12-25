// The meshes subdiv_emu.py runs hammer.dll on, with the half-edge table the port makes for them.
// node tools/re/paint/subdiv_cases.mjs   (prints JSON: per case verts, faces, levels, disp and the table by handle)
import { topology } from '../../../web/src/lib/mesh/half-edge-order.ts'

let seed = 11
const rnd = () => { seed = (Math.imul(seed, 1103515245) + 12345) >>> 0; return (seed >>> 8) / 0x1000000 }
const f = Math.fround, at = (a, b) => f(a + rnd() * (b - a))
const grid = (n, s) => {
  const verts = [], faces = []
  for (let y = 0; y <= n; y++) for (let x = 0; x <= n; x++) verts.push([f(x * s + at(-9, 9)), f(y * s + at(-9, 9)), at(-20, 20)])
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const a = y * (n + 1) + x; faces.push([a, a + 1, a + n + 2, a + n + 1]) }
  return { verts, faces }
}
// a closed fan of 5 round vertex 0: three quads, a triangle and a pentagon
const fan = () => {
  const verts = [[at(-3, 3), at(-3, 3), 7.25]]
  for (let i = 0; i < 11; i++) verts.push([f(Math.cos(i * 0.57) * at(80, 120)), f(Math.sin(i * 0.57) * at(80, 120)), at(-25, 25)])
  return { verts, faces: [[0, 1, 2, 3], [0, 3, 4], [0, 4, 5, 6, 7], [0, 7, 8, 9], [0, 9, 10, 11, 1]] }
}
const box = () => ({ verts: [0, 1, 2, 3, 4, 5, 6, 7].map((i) => [at(-4, 4) + ((i & 1) ? 64 : -64), at(-4, 4) + ((i & 2) ? 48 : -48), at(-4, 4) + ((i & 4) ? 32 : -32)].map(f)),
  faces: [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]] })
// edge flags: every fifth edge hard, every fifth soft (none with `plain`); cos: the float at polymesh+0x3470
const build = (name, m, lv, bump, cos = 0.7660444, plain = false) => {
  const levels = [], disp = []
  m.faces.forEach((L, fi) => L.forEach(() => {
    const l = lv(fi); levels.push(l)
    disp.push(l > 0 ? Array.from({ length: ((1 << (l - 1)) + 1) ** 2 * 3 }, () => (bump ? at(-bump, bump) : 0)) : null)
  }))
  const t = topology(m), d = t.data(), edgeFlags = {}, flagOf = []
  const at2 = (h) => [t.V.at[t.head[h]], t.V.at[t.tail(h)]].sort((a, b) => a - b)
  for (let e = 0; e * 2 < d.head.length; e++) { const v = plain ? 0 : [1, 0, 2, 0, 0][(e * 3) % 5]; flagOf.push(v); if (v) edgeFlags[at2(2 * e).join()] = v }
  return { name, ...m, levels, disp, cos: f(cos), edgeFlags, flagOf, he: { head: [...d.head], twin: [...d.twin], next: [...d.next], face: [...d.face], out: [...d.out], first: [...d.first], fDense: [...d.f.dense], vDense: [...d.v.dense] } }
}
console.log(JSON.stringify([
  build('grid', grid(3, 64), (i) => [2, 1, 2, 0, 3, 2, 1, 2, 2][i], 6),
  build('same', grid(2, 50), () => 2, 4, 0.93, true),
  build('fan', fan(), (i) => [2, 3, 1, 2, 2][i], 5),
  build('box', box(), () => 2, 8, 0),
  build('flat', grid(2, 128), () => 3, 0),
  build('part', grid(3, 96), (i) => [2, 0, 1, 0, 0, 3, 2, 2, 0][i], 9, 0.7660444, true),
]))
