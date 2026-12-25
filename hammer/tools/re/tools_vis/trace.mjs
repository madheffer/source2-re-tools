// Where two programs of compare.mjs part: node trace.mjs <program dir> <v0,p0,v1,p1> <seed> [count] prints the first results of the
// forward pixel program (their SPIR-V ids are the names in the GLSL text, _<id>) that the ToolsVis one never has.
import { readFileSync } from 'node:fs'
import { compile } from './spirv-run.mjs'
import { environment, EVEN } from './compare.mjs'

const [, , dir, ids, seed, count = '12'] = process.argv
const [v0, p0, v1, p1] = ids.split(',').map((n) => {
  const lines = readFileSync(`${dir}/${n}.txt`, 'utf8').split('\n').map((l) => l.split('\t'))
  const m = compile(readFileSync(`${dir}/${n}.spv`), lines.filter((l) => l[0] === 'g').map((l) => l[1]), true)
  return Object.assign(m, { names: Object.fromEntries(lines.filter((l) => l[0] === 'i').map((l) => ['in' + l[1], l[2]])) })
})
const text = (v) => JSON.stringify(v, (_, x) => (typeof x === 'number' ? Number(x.toPrecision(7)) : x))
const run = (v, p) => {
  const a = v.run({ ...environment(Number(seed), v.names, null, EVEN), trace() {} }), seen = []
  p.run({ ...environment(Number(seed), null, a.outputs, EVEN), trace(id, x) { seen.push([id, text(x)]) } })
  return seen
}
const a = run(v0, p0), b = run(v1, p1)
for (const [from, x, y] of [['forward', a, b], ['ToolsVis', b, a]]) {
  const has = new Set(y.map((r) => r[1]))
  console.log(from, x.filter((r) => !has.has(r[1])).slice(0, Number(count)).map(([id, v]) => `_${id} ${v}`).join('\n'))
}
