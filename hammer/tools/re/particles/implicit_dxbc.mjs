// Runs CS2's own compute program on the bricks of a C_OP_RenderGpuImplicit draw, for
// web/src/features/particle-render/implicit-mesher.test.ts: the D3D11 bytecode's disassembly (implicit_surface.vfx, program 4
// with one radius for all, 12 with a radius each) is turned into JavaScript one instruction at a time; nothing here knows
// what the program does.
//
// A case of blobs_emu.py's (it has `constants`) runs program 0, C_OP_RenderBlobs'.
//
//   node implicit_dxbc.mjs <folder of the programs> <cases.json of implicit_emu.py> <out.json> [max bricks]
//
// The folder has implicit_surface_pc_50_ComputeShader_{0,4,12}.dxbc and .asm (core/shaders_pc_dir.vpk's vcs, unpacked by
// ValveResourceFormat; the .asm is D3DDisassemble's). A literal's bits come from the bytecode: the text rounds them.
//
// A group's 64 threads run in turn from barrier to barrier, the groups one after the other: one of the orders a GPU may take.
// The arithmetic the D3D11 rules leave open: mad rounds once, div and rsq to nearest, dp3 adds x, y, z in turn.
import { readFileSync, writeFileSync } from 'node:fs'

const [dir, casesFile, outFile, most = '60'] = process.argv.slice(2)
const tables = readFileSync(new URL('../../../web/src/data/implicit-tables.ts', import.meta.url), 'utf8')
const T = new Uint32Array(Uint8Array.from(atob(tables.match(/WORDS = '([^']+)'/)[1]), (c) => c.charCodeAt(0)).buffer)
const offset = (n) => +tables.match(new RegExp(`${n}_OFFSET = (\\d+)`))[1]

const COMP = 'xyzw'
/** `a, l(1, 2), b` at the top level's commas */
function split(s) {
  const out = []
  let depth = 0, from = 0
  for (let i = 0; i < s.length; i++) { if (s[i] === '(') depth++; else if (s[i] === ')') depth--; else if (s[i] === ',' && !depth) { out.push(s.slice(from, i).trim()); from = i + 1 } }
  return [...out, s.slice(from).trim()].filter(Boolean)
}

function compile(n) {
  const name = `${dir}/implicit_surface_pc_50_ComputeShader_${n}`, code = readFileSync(`${name}.dxbc`)
  const words = new Set()
  for (let i = 0; i + 4 <= code.length; i += 4) words.add(code.readUInt32LE(i))
  const F = new Float32Array(1), U = new Uint32Array(F.buffer)
  const literal = (t) => {
    if (!t.includes('.')) return Number(t) >>> 0
    const exact = [...words].filter((w) => { U[0] = w; return Number.isFinite(F[0]) && F[0].toFixed(6) === t && (F[0] !== 0 || w === 0) })
    if (t === '0.000000') return 0
    if (exact.length !== 1) throw new Error(`literal ${t}: ${exact.length} words in the bytecode`)
    return exact[0]
  }
  /** the word of component `c` of a source, as an expression; `kind` f or u, or m: a word moved as it is, whose modifiers
   *  are a float's (mov and movc) */
  const src = (t, c, kind) => {
    let neg = false, abs = false, bits = kind === 'm'
    if (bits) kind = 'u'
    if (t[0] === '-') { neg = true; t = t.slice(1) }
    if (t[0] === '|') { abs = true; t = t.slice(1, -1) }
    let e
    if (t.startsWith('l(')) {
      const v = split(t.slice(2, -1)), w = literal(v[v.length === 1 ? 0 : c])
      F[0] = 0; U[0] = w
      e = kind === 'f' ? (Object.is(F[0], -0) ? '-0' : `${F[0]}`) : `${w}`
    } else {
      const [, base, swz] = t.match(/^(.+)\.([xyzw]+)$/), k = COMP.indexOf(swz[swz.length === 1 ? 0 : c]), A = kind.toUpperCase()
      let m
      if ((m = base.match(/^r(\d+)$/))) e = `${A}[${+m[1] * 4 + k}]`
      else if ((m = base.match(/^cb0\[(\d+)\]$/))) e = `C${A}[${+m[1] * 4 + k}]`
      else if (base === 'vThreadGroupID') e = `group[${k}]`
      else if (base === 'vThreadIDInGroup') e = `id[${k}]`
      else throw new Error(`operand ${t}`)
    }
    if (bits) return `${neg ? '(' : ''}${abs ? `(${e} & 0x7fffffff)` : e}${neg ? ' ^ 0x80000000) >>> 0' : ''}`
    if (abs) e = `Math.abs(${e})`
    return neg ? (kind === 'f' ? `(-(${e}))` : `(-(${e}) >>> 0)`) : e
  }
  const dest = (t) => { const [, r, mask] = t.match(/^r(\d+)\.([xyzw]+)$/); return [...mask].map((m) => ({ c: COMP.indexOf(m), at: +r * 4 + COMP.indexOf(m) })) }
  const strides = {}
  const out = []
  const put = (d, kind, make) => { const cs = dest(d), K = kind.toUpperCase(); out.push(cs.length === 1 ? `${K}[${cs[0].at}] = ${make(cs[0].c)}` : `{ ${cs.map((x, i) => `const t${i} = ${make(x.c)}`).join('; ')}; ${cs.map((x, i) => `${K}[${x.at}] = t${i}`).join('; ')} }`) }
  const fl = (d, a, g) => put(d, 'f', (c) => g(...a.map((x) => src(x, c, 'f'))))
  const un = (d, a, g) => put(d, 'u', (c) => g(...a.map((x) => src(x, c, 'u'))))
  const where = (t) => t.match(/^([tug]\d+)/)[1]
  const swizzle = (t, c) => COMP.indexOf(t.match(/\.([xyzw]+)$/)[1][c])
  const f = (x) => `Math.fround(${x})`
  for (const line of readFileSync(`${name}.asm`, 'latin1').split(/\r?\n/)) {
    const s = line.trim()
    if (!s || s.startsWith('//') || s === 'cs_5_0') continue
    const sp = s.search(/\s/), op = (sp < 0 ? s : s.slice(0, sp)).replace(/\(.*$/, ''), a = split(sp < 0 ? '' : s.slice(sp).replace(/^.*?\)\((?:mixed|uint),.*?\)/, ''))
    if (op.startsWith('dcl_')) {
      if (/tgsm_structured|resource_structured/.test(op)) strides[a[0]] = +a[1]
      continue
    }
    switch (op) {
      case 'mov': put(a[0], 'u', (c) => src(a[1], c, 'm')); break
      case 'add': fl(a[0], a.slice(1), (x, y) => f(`${x} + ${y}`)); break
      case 'mul': fl(a[0], a.slice(1), (x, y) => f(`${x} * ${y}`)); break
      case 'div': fl(a[0], a.slice(1), (x, y) => f(`${x} / ${y}`)); break
      case 'mad': fl(a[0], a.slice(1), (x, y, z) => f(`${x} * ${y} + ${z}`)); break
      case 'rsq': fl(a[0], a.slice(1), (x) => f(`1 / Math.sqrt(${x})`)); break
      case 'round_ne': fl(a[0], a.slice(1), (x) => `even(${x})`); break
      case 'dp3': { const e = [0, 1, 2].map((c) => `${src(a[1], c, 'f')} * ${src(a[2], c, 'f')}`); put(a[0], 'f', () => f(`${e[2]} + ${f(`${e[1]} + ${f(e[0])}`)}`)); break }
      case 'ge': case 'lt': put(a[0], 'u', (c) => `${src(a[1], c, 'f')} ${op === 'ge' ? '>=' : '<'} ${src(a[2], c, 'f')} ? 0xffffffff : 0`); break
      case 'ieq': case 'ine': case 'ult': case 'uge': un(a[0], a.slice(1), (x, y) => `${x} ${{ ieq: '===', ine: '!==', ult: '<', uge: '>=' }[op]} ${y} ? 0xffffffff : 0`); break
      case 'movc': put(a[0], 'u', (c) => `${src(a[1], c, 'u')} ? ${src(a[2], c, 'm')} : ${src(a[3], c, 'm')}`); break
      case 'utof': put(a[0], 'f', (c) => f(src(a[1], c, 'u'))); break
      case 'ftou': put(a[0], 'u', (c) => `toUint(${src(a[1], c, 'f')})`); break
      case 'and': un(a[0], a.slice(1), (x, y) => `${x} & ${y}`); break
      case 'or': un(a[0], a.slice(1), (x, y) => `${x} | ${y}`); break
      case 'iadd': un(a[0], a.slice(1), (x, y) => `${x} + ${y}`); break
      case 'imul': if (a[0] !== 'null') throw new Error('imul high'); un(a[1], a.slice(2), (x, y) => `Math.imul(${x}, ${y})`); break
      case 'imad': un(a[0], a.slice(1), (x, y, z) => `Math.imul(${x}, ${y}) + ${z}`); break
      case 'ishl': un(a[0], a.slice(1), (x, y) => `${x} << ${y}`); break
      case 'ushr': un(a[0], a.slice(1), (x, y) => `${x} >>> ${y}`); break
      case 'umin': case 'umax': un(a[0], a.slice(1), (x, y) => `Math.${op.slice(1)}(${x}, ${y})`); break
      case 'ubfe': un(a[0], a.slice(1), (w, o, x) => `bits(${w}, ${o}, ${x})`); break
      case 'bfi': un(a[0], a.slice(1), (w, o, x, y) => `insert(${w}, ${o}, ${x}, ${y})`); break
      case 'firstbit_lo': un(a[0], a.slice(1), (x) => `lowest(${x})`); break
      case 'ld_structured_indexable': case 'ld_structured': put(a[0], 'u', (c) => `read(M.${where(a[3])}, (${src(a[1], 0, 'u')} * ${strides[where(a[3])]} + ${src(a[2], 0, 'u')}) / 4 + ${swizzle(a[3], c)})`); break
      case 'ld_indexable': put(a[0], 'u', () => `read(M.${where(a[2])}, ${src(a[1], 0, 'u')})`); break
      case 'ld_raw': put(a[0], 'u', (c) => `read(M.${where(a[2])}, ${src(a[1], 0, 'u')} / 4 + ${swizzle(a[2], c)})`); break
      case 'store_structured': [...a[0].split('.')[1]].forEach((_, i) => out.push(`write(M.${where(a[0])}, (${src(a[1], 0, 'u')} * ${strides[where(a[0])]} + ${src(a[2], 0, 'u')}) / 4 + ${i}, ${src(a[3], i, 'u')})`)); break
      case 'store_raw': [...a[0].split('.')[1]].forEach((_, i) => out.push(`write(M.${where(a[0])}, ${src(a[1], 0, 'u')} / 4 + ${i}, ${src(a[2], i, 'u')})`)); break
      // a typed buffer's address is an element's, a raw one's a byte's; every raw one here is at 0
      case 'atomic_umax': out.push(`M.${where(a[0])}[${src(a[1], 0, 'u')}] = Math.max(M.${where(a[0])}[${src(a[1], 0, 'u')}], ${src(a[2], 0, 'u')})`); break
      case 'imm_atomic_iadd': put(a[0], 'u', () => `added(M.${where(a[1])}, ${src(a[2], 0, 'u')}, ${src(a[3], 0, 'u')})`); break
      case 'sync_g_t': out.push('yield'); break
      case 'if_nz': out.push(`if (${src(a[0], 0, 'u')}) {`); break
      case 'endif': case 'endloop': out.push('}'); break
      case 'loop': out.push('for (;;) {'); break
      case 'breakc_nz': out.push(`if (${src(a[0], 0, 'u')}) break`); break
      case 'breakc_z': out.push(`if (!(${src(a[0], 0, 'u')})) break`); break
      case 'break': out.push('break'); break
      case 'ret': out.push('return'); break
      default: throw new Error(`instruction ${s}`)
    }
  }
  const help = `const read = (m, i) => (i < m.length ? m[i] : 0), write = (m, i, v) => { if (i < m.length) m[i] = v }, added = (m, i, v) => { const w = m[i]; m[i] = w + v; return w },
    bits = (w, o, x) => (w ? (o + w < 32 ? (x << (32 - w - o)) >>> (32 - w) : x >>> o) : 0), lowest = (x) => (x ? 31 - Math.clz32(x & -x) : 0xffffffff),
    insert = (w, o, x, y) => { const m = (((1 << w) - 1) << o) >>> 0; return ((x << o) & m) | (y & ~m) },
    toUint = (x) => (x > 0 ? Math.min(Math.trunc(x), 0xffffffff) : 0), even = (x) => { const r = Math.floor(x), d = x - r; return d < 0.5 || (d === 0.5 && r % 2 === 0) ? r : r + 1 }`
  return new Function('M', 'CU', 'CF', 'group', 'id', `${help}\nreturn (function* () { const U = new Uint32Array(80), F = new Float32Array(U.buffer)\n${out.join('\n')}\n})()`)
}

const programs = { 1: compile(4), 0: compile(12) }
let blobs
const cf = new Float32Array(32), cu = new Uint32Array(cf.buffer), VERTEX = 0x30000, INDEX = 0x40000
const done = []
for (const [n, k] of JSON.parse(readFileSync(casesFile, 'utf8')).cases.entries()) {
  const o = k.out
  if (!o || o.dispatch.length > 2 * +most) continue
  cf.fill(0)
  cu[0] = offset('TRIANGLE'); cu[1] = offset('CLASS'); cu[2] = offset('VERTEX'); cu[3] = o.brick; cu[4] = o.threshold
  cu.set(o.origin, 16); cu.set(o.size, 20); cu.set(o.step, 24); cu[27] = VERTEX - 12; cu[28] = INDEX - 15
  if (o.constants) { blobs ??= compile(0); cu.set(o.constants, 12) }
  cu[29] = o.radius
  const r = cf[29], a = Math.fround(Math.fround(1 / r) ** 2), b = Math.fround(a * a)
  cu[29] = 0
  // SoftObjectCoefficients, 0x180011d70
  if (o.single && !o.constants) cf.set([Math.fround(-0.4444444477558136) * Math.fround(b * a), Math.fround(1.8888888359069824) * b, Math.fround(-2.444444417953491) * a, r], 8)
  const M = { t0: T, t1: Uint32Array.from(o.dispatch), t2: Uint32Array.from(o.list), u0: new Uint32Array(48), u1: new Uint32Array(VERTEX / 4), u2: new Uint32Array(INDEX / 4) }
  for (let g = 0; g < o.dispatch.length / 2; g++) {
    Object.assign(M, { g0: new Uint32Array(128), g1: new Uint32Array(1), g2: new Uint32Array(98), g3: new Uint32Array(1), g4: new Uint32Array(49) })
    const threads = Array.from({ length: 64 }, (_, i) => (o.constants ? blobs : programs[o.single])(M, cu, cf, [g, 0, 0], [i & 7, i >> 3, 0]))
    for (let left = 64; left > 0;) for (const t of threads) if (t.next().done) left--
  }
  const vertices = M.u0[8], indices = M.u0[0]
  done.push({ case: n, single: o.single, radius: o.radius, constants: o.constants, threshold: o.threshold, brick: o.brick, origin: o.origin, size: o.size, step: o.step, dispatch: o.dispatch, list: o.list,
    vertices, indices, vertex: Array.from(M.u1.subarray(0, Math.min(vertices * 4, M.u1.length))), index: Array.from(M.u2.subarray(0, Math.min(indices, M.u2.length))) })
}
writeFileSync(outFile, JSON.stringify(done))
console.log(done.length, 'draws', done.filter((d) => d.single).length, 'with one radius', done.reduce((n, d) => n + d.dispatch.length / 2, 0), 'bricks', done.reduce((n, d) => n + d.vertices, 0), 'vertices', done.reduce((n, d) => n + d.indices / 3, 0), 'triangles')
