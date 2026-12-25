// Do two modes of the CS2 shaders give the same picture? For every material a shader can have, the vertex and pixel programs of
// its ToolsVis mode with g_nToolsVisMode 0 against those of its CsgoForward mode (docs/re/TOOLS_VIS.md "Lit views").
//   node compare.mjs requests <info dir> <ids.tsv> <materials.jsonl,...> <requests.tsv> [shader ...]   the programs to export
//   node compare.mjs run <program dir> <pairs.json> <result.tsv> [seeds] [shader ...]                  compares them
// Between them: tools_vis programs <requests.tsv> <program dir>. `info dir`: thumbsrv /shaderinfo answers, info_<shader>.json;
// ids.tsv: tools_vis ids; materials: one {shader, ints} a line. The materials come from the programs' own static combos (every
// one the shader compiled with S_MODE_TOOLS_VIS 1), so all of a shader's combos are covered with the dynamic combos at 0; the
// combos of shipped materials also run with each dynamic combo alone.
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { compile, mix32 } from './spirv-run.mjs'
import { comboValues, featureValues, resolveDynamics, resolveStatics } from '../../../web/src/lib/vfx/combos.ts'

const MODE = 'S_MODE_TOOLS_VIS'
const [, , step, ...args] = process.argv
const idOf = (ranges, v) => { let id = 0, m = 1; for (const r of ranges) { id += (v[r.name] - r.min) * m; m *= r.max - r.min + 1 } return id }
const ofId = (ranges, id) => Object.fromEntries(ranges.map((r) => { const n = r.max - r.min + 1, x = id % n; id = Math.floor(id / n); return [r.name, r.min + x] }))

if (step === 'requests') {
  const [infoDir, idsFile, mats, out, ...only] = args
  const ids = {}
  for (const l of readFileSync(idsFile, 'utf8').trim().split(/\r?\n/)) { const [s, stage, list] = l.split('\t'); (ids[s] ??= {})[stage] = new Set(list.split(',').map(Number)) }
  const shipped = new Map()
  for (const f of mats.split(',')) for (const l of readFileSync(f, 'utf8').trim().split('\n')) { const m = JSON.parse(l); const s = m.shader.replace(/\.vfx$/, '').toLowerCase(); (shipped.get(s) ?? shipped.set(s, new Map()).get(s)).set(JSON.stringify(m.ints), m.ints) }
  const requests = new Set(), pairs = []
  for (const shader of Object.keys(ids)) {
    if (only.length && !only.includes(shader)) continue
    const inf = JSON.parse(readFileSync(`${infoDir}/info_${shader}.json`, 'utf8'))
    if (!inf.vertex || !inf.pixel) { console.log(shader, 'no vertex or pixel program'); continue }
    const feature = new Map(inf.vfx.map((l) => /^StaticCombo\(\s*(\w+)\s*,\s*(F_\w+)\s*[,)]/.exec(l)).filter(Boolean).map((m) => [m[1], m[2]]))
    const seen = new Set(), missing = new Set()
    const combo = (p, stage, ints, tv, dyn) => {
      const s = resolveStatics(comboValues(inf.vfx, p.static, ints, { [MODE]: tv, S_SHADER_QUALITY: 1 }), p.static, p.staticRules ?? [], inf.features ?? [], ints)
      const d = resolveDynamics(comboValues(inf.vfx, p.dynamic, ints, dyn), p.dynamic, p.dynamicRules ?? [], inf.features ?? [], ints, p.static, s)
      return { stage, s, d, sid: idOf(p.static, s), did: idOf(p.dynamic, d) }
    }
    const add = (given, dyn, from) => {
      const ints = featureValues(inf.features ?? [], given, inf.featureRules)
      const c = [combo(inf.vertex, 'v', ints, 0, dyn), combo(inf.pixel, 'p', ints, 0, dyn), combo(inf.vertex, 'v', ints, 1, dyn), combo(inf.pixel, 'p', ints, 1, dyn)]
      const lost = c.filter((x) => !ids[shader][x.stage]?.has(x.sid))
      if (lost.length) { lost.forEach((x) => missing.add(`${x.stage}${x.sid}`)); return }
      const key = c.map((x) => `${x.sid}.${x.did}`).join('|')
      if (seen.has(key)) return
      seen.add(key)
      const text = (x) => Object.entries({ ...x.s, ...x.d }).filter(([, v]) => v).map(([k, v]) => `${k}=${v}`).join(',')
      const programs = c.map((x) => `${shader}\t${x.stage}\t${x.sid}\t${x.did}`)
      programs.forEach((r) => requests.add(r))
      // a combo that differs between the modes beyond the mode itself (the programs' own rules)
      const rule = [[0, 2], [1, 3]].flatMap(([a, b]) => Object.keys({ ...c[a].s, ...c[a].d }).filter((k) => k !== MODE && { ...c[a].s, ...c[a].d }[k] !== { ...c[b].s, ...c[b].d }[k]).map((k) => `${c[a].stage}:${k}`))
      pairs.push({ shader, from, programs, combo: text(c[3]), rule })
    }
    for (const [stage, p] of [['v', inf.vertex], ['p', inf.pixel]]) for (const id of ids[shader][stage] ?? []) {
      const v = ofId(p.static, id)
      if (MODE in v && !v[MODE]) continue
      add(Object.fromEntries(Object.entries(v).filter(([k]) => feature.has(k)).map(([k, x]) => [feature.get(k), x])), {}, 'combo')
    }
    const all = pairs.length
    const dynamics = new Map([...inf.vertex.dynamic, ...inf.pixel.dynamic].map((r) => [r.name, r]))
    for (const ints of shipped.get(shader)?.values() ?? [{}]) {
      add(ints, {}, 'material')
      for (const r of dynamics.values()) for (let x = Math.max(1, r.min); x <= r.max; x++) add(ints, { [r.name]: x }, 'dynamic')
    }
    console.log(shader, 'pairs so far', pairs.length, 'with dynamics', pairs.length - all, 'not compiled', missing.size)
  }
  writeFileSync(out, [...requests].sort().join('\n') + '\n')
  writeFileSync(out.replace(/\.tsv$/, '') + '.pairs.json', JSON.stringify(pairs))
  console.log(pairs.length, 'pairs', requests.size, 'programs')
}

const hash = (s) => { let h = 7; for (let i = 0; i < s.length; i++) h = mix32(h, s.charCodeAt(i)); return h }
const NAMES = new Map()
const nameHash = (s) => NAMES.get(s) ?? NAMES.set(s, hash(s)).get(s)
/** What the client writes for a ToolsVis layer of a lit view (0x181204b40), and what the shaders default to in CsgoForward */
export const FIXED = { g_nToolsVisMode: 0, g_bHighlightDeprecated: 0, g_bShowLightmapTexels: 0, g_bShowLPVVoxels: 0, g_bCubemapNormalization: 1, g_bDisableNormalMapping: 0, g_bRenderingToCubemaps: 0 }
/** The same with a transform that turns, scales evenly and moves, and without texture coordinates scaled by the model: what the
 *  two modes' vertex programs do differently is the rest (docs/re/TOOLS_VIS.md) */
export const EVEN = { ...FIXED, g_bTexCoordScaleByModel: 0 }
/** Barn lights with a luminaire (g_BarnLights +0xcc, scenesystem 0x1801b14b0), the others without */
const AREA = { ...EVEN, area: true }
/** A g_BarnLights member: a light whose box holds the drawn point, so that its light is computed; undefined: any value. */
function barnLight(h, offset, area) {
  const at = offset % 480, i = at / 4, u = (mix32(h, 9) >>> 0) / 4294967296
  if (at < 64) return i === 15 ? 1 : i === 11 ? 0.5 : i % 4 === 3 || i > 11 ? 0 : 0.2 * u - 0.1
  if (at >= 0x110 && at < 0x140) return 0
  if (at === 0xcc) return area ? 1 + Math.floor(u * 5) : 0
  if (at === 0x108) return (mix32(h, 9) >>> 0) & (process.env.NOSPEC ? 5 : 4) // bit 1: a light without specular
  if (at === 0xac) return u < 0.5 ? 0 : u
  return undefined
}
function evenTransform(h, offset) {
  const at = Math.floor(offset / 48) * 48, u = (i) => (mix32(mix32(h, at), i) >>> 0) / 4294967296, r = Math.floor((offset % 48) / 16), c = (offset % 16) / 4
  if (c === 3) return u(10 + r) * 4 - 2
  const q = [0, 1, 2, 3].map((i) => u(i) - 0.5), l = Math.hypot(...q), [x, y, z, w] = q.map((v) => v / l), k = 0.5 + u(5)
  return k * [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]][r][c]
}
export function environment(seed, names, vertexOut, fixed = FIXED) {
  const u = (h) => (mix32(h, seed) >>> 0) / 4294967296
  const value = (h, kind) => (kind === 'f' ? (u(h) < 0.12 ? 0 : u(h) < 0.2 ? 1 : u(mix32(h, 5)) * 2 - 0.5) : kind === 'bool' ? u(h) < 0.5 : Math.floor(u(h) * 4))
  return {
    buffer(name, offset, kind) {
      if (name.startsWith('g:')) {
        const n = name.slice(2)
        if (n in fixed) return fixed[n]
        const h = mix32(nameHash(name), offset)
        if (/^g_[ts][A-Z]/.test(n) && kind !== 'f') return 16 + (mix32(h, 3) >>> 0) % 60000
        return n.startsWith('g_b') ? (u(h) < 0.5 ? 1 : 0) : value(h, kind)
      }
      const h = mix32(nameHash(name), offset)
      if (fixed !== FIXED && !vertexOut && name === 'b4:30' && kind === 'f') return evenTransform(mix32(h - h, seed), offset)
      // the tint and alpha of an instance, four bytes: any colour, an alpha that shows
      if (name === 'b4:32' && offset % 32 === 0 && kind !== 'f') return (mix32(h, seed) & 0xffffff | (u(h) < 0.5 ? 255 : 192 + (mix32(h, 3) & 63)) << 24) >>> 0
      // PerViewConstantBufferCsgo_t word 9, multiscattering: view attribute 0x81482b5e, r_csgo_multiscattering (1) in a ToolsVis
      // layer (client 0x181202c70); only the ToolsVis programs read it
      if (name === 'b3' && offset === 0x24) return 1
      if (name === 'b3:31') { const x = barnLight(mix32(h, seed), offset, fixed.area); if (x !== undefined) return x }
      return name === 'b3:30' ? 1 | mix32(h, seed) & mix32(h, seed + 91) & mix32(h, seed + 17) : value(h, kind)
    },
    input(k, c, kind) {
      if (vertexOut && k.startsWith('in')) { const o = vertexOut['out' + k.slice(2)]; if (!o) throw new Error(`no vertex output for ${k}`); return o[c] ?? 0 }
      const h = mix32(nameHash(names?.[k] ?? k), c)
      if (k === 'builtin15') return c < 2 ? u(h) * 900 : c === 2 ? u(h) : 0.2 + u(h)
      return value(h, kind)
    },
  }
}

if (step === 'run') {
  const [dir, pairsFile, out, seedText = '16', ...only] = args, seeds = Number(seedText)
  const index = new Map(readFileSync(`${dir}/index.tsv`, 'utf8').trim().split(/\r?\n/).map((l) => { const i = l.lastIndexOf('\t'); return [l.slice(0, i), Number(l.slice(i + 1))] }))
  let cache = new Map()
  const program = (n) => {
    if (cache.has(n)) return cache.get(n)
    const lines = readFileSync(`${dir}/${n}.txt`, 'utf8').split('\n').map((l) => l.split('\t'))
    const m = compile(readFileSync(`${dir}/${n}.spv`), lines.filter((l) => l[0] === 'g').map((l) => l[1]))
    m.names = Object.fromEntries(lines.filter((l) => l[0] === 'i').map((l) => ['in' + l[1], l[2]]))
    m.seen = new Set()
    cache.set(n, m)
    return m
  }
  const same = (a, b) => a === b || (a !== a && b !== b) || Math.abs(a - b) <= 1e-5 * Math.max(1, Math.abs(a), Math.abs(b))
  const differ = (a, b, keys) => keys.filter((k) => !a[k] !== !b[k] || (a[k] && a[k].some((x, i) => !same(x, b[k][i]))))
  const rows = existsSync(out) && only.length ? readFileSync(out, 'utf8').trim().split('\n').filter((l) => !only.includes(l.split('\t')[0])) : []
  const done = new Map()
  let shader = ''
  for (const p of JSON.parse(readFileSync(pairsFile, 'utf8'))) {
    if (only.length && !only.includes(p.shader)) continue
    if (p.shader !== shader) { writeFileSync(out, rows.join('\n') + '\n'); shader = p.shader; cache = new Map(); done.clear(); console.log(new Date().toISOString().slice(11, 19), shader) }
    const n = p.programs.map((r) => index.get(r) ?? -1), key = n.join()
    let r = done.get(key)
    if (!r) {
      if (n.some((x) => x < 0)) r = { state: `no program ${n.map((x) => (x < 0 ? 1 : 0)).join('')}` }
      else if (n[0] === n[2] && n[1] === n[3]) r = { state: 'one program' }
      else try {
        const [v0, p0, v1, p1] = n.map(program), bads = [new Map(), new Map(), new Map(), new Map()]
        let kept = 0, loops = 0
        // a program that ends its pixel (OpKill) shows nothing of what follows: more inputs until `seeds` of them got through. A
        // demoted one runs on, its colour counts
        for (let s = 0; s < seeds * 10 && kept < seeds; s++) {
          const fixed = s % 4 === 3 ? FIXED : EVEN, bad = bads[s % 4 === 3 ? 1 : 0]
          const a = v0.run(environment(s, v0.names, null, fixed)), b = v1.run(environment(s, v1.names, null, fixed))
          const add = (what, to = bad) => to.set(what, (to.get(what) ?? 0) + 1)
          for (const k of differ(a.outputs, b.outputs, Object.keys(a.outputs).filter((k) => k in b.outputs))) add(`vertex ${k}`)
          const x = p0.run(environment(s, null, a.outputs, fixed)), y = p1.run(environment(s, null, b.outputs, fixed))
          if (x.end || y.end) { loops++; continue }
          if (x.killed !== y.killed) add('discard')
          
          if (!x.gone && !y.gone) { kept++; if (process.env.SHOW) { const k = differ(x.outputs, y.outputs, Object.keys(x.outputs)); if (k.length) console.log(s, k.map((q) => `${q} ${x.outputs[q]} | ${y.outputs[q]}`).join('  ')) } for (const k of differ(x.outputs, y.outputs, [...new Set([...Object.keys(x.outputs), ...Object.keys(y.outputs)])])) add(`pixel ${k}`) }
          // the CsgoForward pixel program behind the ToolsVis vertex program, as the port draws a lit view
          const z = p0.run(environment(s, null, b.outputs, fixed))
          if (z.killed !== y.killed) add('discard', bads[2])
          
          if (!z.gone && !y.gone) for (const k of differ(z.outputs, y.outputs, [...new Set([...Object.keys(z.outputs), ...Object.keys(y.outputs)])])) add(`pixel ${k}`, bads[2])
          if (s % 2) {
            const c = v1.run(environment(s, v1.names, null, AREA)), e = p0.run(environment(s, null, c.outputs, AREA)), g = p1.run(environment(s, null, c.outputs, AREA))
            if (e.killed !== g.killed) add('discard', bads[3])
            
            if (!e.gone && !g.gone) for (const k of differ(e.outputs, g.outputs, Object.keys(g.outputs))) add(`pixel ${k}`, bads[3])
            g.seen.forEach((i) => p1.seen.add(i))
          }
          for (const [m, q] of [[v0, a], [p0, x], [v1, b], [p1, y]]) q.seen.forEach((i) => m.seen.add(i))
        }
        const say = (bad) => (bad.size ? [...bad].map(([k, c]) => `${k} (${c})`).join('; ') : 'same')
        r = { state: say(bads[0]), free: say(bads[1]), mixed: say(bads[2]), area: say(bads[3]), kept, loops, cover: `${p0.seen.size}/${p0.blocks} ${p1.seen.size}/${p1.blocks}` }
      } catch (e) { r = { state: `error: ${e.message}` } }
      done.set(key, r)
    }
    rows.push([p.shader, p.from, r.state, r.free ?? '', r.mixed ?? '', r.area ?? '', r.kept ?? '', r.loops ?? '', r.cover ?? '', p.rule.join(' '), n.join(), p.combo].join('\t'))
  }
  writeFileSync(out, rows.join('\n') + '\n')
  const count = new Map()
  for (const l of rows) { const [s, , state, free, mixed, area] = l.split('\t'), k = `${s}\t${state}\t${free}\t${mixed}\t${area}`.replace(/ \(\d+\)/g, ''); count.set(k, (count.get(k) ?? 0) + 1) }
  for (const [k, c] of count) console.log(c, k)
}
