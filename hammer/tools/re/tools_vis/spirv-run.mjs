// Runs a CS2 vertex or pixel program (SPIR-V, tools_vis Program.cs) on the CPU: compile(bytes, names) turns the module into a
// JavaScript function run(env) that gives the outputs, whether the pixel was discarded, and the blocks it went through.
// Numbers are 64 bit, so two programs that compute the same thing in another order agree to ~1e-9. What the program reads comes
// from env: env.buffer(name or "b<set>:<binding>", byte offset, kind), env.input(location or built-in, component, kind). A texture is
// a smooth function of its number, its sampler and its coordinates; a derivative is a fixed linear map, as it is in the calculus.
const DECODE = new TextDecoder()
const text = (w, from, to) => { const b = new Uint8Array(w.buffer, w.byteOffset + from * 4, (to - from) * 4); return DECODE.decode(b.subarray(0, b.indexOf(0))) }

const f32 = new Float32Array(1), i32 = new Int32Array(f32.buffer), u32 = new Uint32Array(f32.buffer)
const toBits = (kind, x) => { if (kind === 'f') f32[0] = x; else i32[0] = x; return i32[0] }
const ofBits = (kind, x) => { i32[0] = x; return kind === 'f' ? f32[0] : kind === 'u' ? u32[0] : i32[0] }

export function mix32(a, b) { let h = Math.imul(a ^ (b + 0x9e3779b9 + (a << 6) + (a >>> 2)), 0x85ebca6b); h ^= h >>> 13; h = Math.imul(h, 0xc2b2ae35); return h ^ (h >>> 16) }
const map = (f, ...v) => (Array.isArray(v[0]) ? v[0].map((_, i) => f(...v.map((x) => x[i]))) : f(...v))
const flat = (v) => (Array.isArray(v) ? v.flatMap(flat) : [v])
const sum = (a) => a.reduce((x, y) => x + y, 0)
const dot = (a, b) => sum(a.map((x, i) => x * b[i]))
const transpose = (m) => m[0].map((_, r) => m.map((c) => c[r]))
const matVec = (m, v) => m[0].map((_, r) => sum(m.map((c, i) => c[r] * v[i])))
const length = (v) => (Array.isArray(v) ? Math.sqrt(dot(v, v)) : Math.abs(v))
const clone = (v) => (Array.isArray(v) ? v.map(clone) : v)
const det = (m) => (m.length === 1 ? m[0][0] : sum(m.map((c, i) => (i & 1 ? -1 : 1) * c[0] * det(m.filter((_, j) => j !== i).map((x) => x.slice(1))))))
const inverse = (m) => { const d = det(m); return m.map((_, i) => m.map((_, j) => ((i + j) & 1 ? -1 : 1) * det(m.filter((_, c) => c !== j).map((x) => x.filter((_, r) => r !== i))) / d)) }

/** The texture's answer: smooth, so that a rounding difference in a coordinate stays one in the colour. */
function sample(kind, tex, sampler, coord, extra, n = 4) {
  const x = flat([coord, extra]), out = []
  for (let c = 0; c < n; c++) {
    let h = mix32(mix32(kind, tex), mix32(sampler, c)), a = (h >>> 0) / 4294967296 * 6.283185307179586
    for (let i = 0; i < x.length; i++) { h = mix32(h, i + 1); a += x[i] * (0.4 + (h >>> 0) / 4294967296 * 1.3) }
    out.push(0.5 + 0.5 * Math.sin(a))
  }
  return out
}
const size = (tex, n) => { const s = [0, 1, 2].slice(0, n).map((c) => 1 << (4 + (mix32(tex, c + 77) >>> 0) % 7)); return n === 1 ? s[0] : s }

const EXT = {
  1: Math.round, 2: Math.round, 3: Math.trunc, 4: Math.abs, 5: (x) => Math.abs(x | 0), 6: Math.sign, 7: (x) => Math.sign(x | 0), 8: Math.floor, 9: Math.ceil, 10: (x) => x - Math.floor(x),
  11: (x) => x * Math.PI / 180, 12: (x) => x * 180 / Math.PI, 13: Math.sin, 14: Math.cos, 15: Math.tan, 16: Math.asin, 17: Math.acos, 18: Math.atan, 19: Math.sinh, 20: Math.cosh, 21: Math.tanh,
  25: Math.atan2, 26: Math.pow, 27: Math.exp, 28: Math.log, 29: (x) => 2 ** x, 30: Math.log2, 31: Math.sqrt, 32: (x) => 1 / Math.sqrt(x),
}
const min = (a, b) => (a !== a ? b : b !== b ? a : a < b ? a : b), max = (a, b) => (a !== a ? b : b !== b ? a : a > b ? a : b)
Object.assign(EXT, {
  37: min, 38: (a, b) => (a >>> 0 < b >>> 0 ? a : b), 39: (a, b) => ((a | 0) < (b | 0) ? a : b), 40: max, 41: (a, b) => (a >>> 0 > b >>> 0 ? a : b), 42: (a, b) => ((a | 0) > (b | 0) ? a : b),
  43: (x, a, b) => min(max(x, a), b), 44: (x, a, b) => Math.min(Math.max(x >>> 0, a >>> 0), b >>> 0), 45: (x, a, b) => Math.min(Math.max(x | 0, a | 0), b | 0), 46: (a, b, t) => a * (1 - t) + b * t,
  48: (e, x) => (x < e ? 0 : 1), 49: (a, b, x) => { const t = min(max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t) }, 50: (a, b, c) => a * b + c,
  73: (x) => { x |= 0; return x ? 31 - Math.clz32(x & -x) : -1 }, 75: (x) => (x ? 31 - Math.clz32(x) : -1), 74: (x) => ((x |= 0) < 0 ? 31 - Math.clz32(~x) : x ? 31 - Math.clz32(x) : -1), 79: min, 80: max, 81: (x, a, b) => min(max(x, a), b),
})
const HALF = (h) => { const s = h & 0x8000 ? -1 : 1, e = (h >> 10) & 31, m = h & 1023; return e === 0 ? s * m * 2 ** -24 : e === 31 ? (m ? NaN : s * Infinity) : s * (1 + m / 1024) * 2 ** (e - 15) }
const toHalf = (x) => { if (x !== x) return 0x7e00; const s = x < 0 || Object.is(x, -0) ? 0x8000 : 0; x = Math.abs(x); if (x >= 65520) return s | 0x7c00; if (x < 2 ** -14) return s | Math.round(x * 2 ** 24); const e = Math.floor(Math.log2(x)); return s | (((e + 15) << 10) + Math.round((x / 2 ** e - 1) * 1024)) }
const extVector = {
  66: length, 67: (a, b) => length(map((x, y) => x - y, a, b)), 68: (a, b) => [a[1] * b[2] - b[1] * a[2], a[2] * b[0] - b[2] * a[0], a[0] * b[1] - b[0] * a[1]],
  70: (n, i, r) => (dot(r, i) < 0 ? n : n.map((x) => -x)),
  69: (a) => { const l = length(a); return map((x) => x / l, a) }, 71: (i, n) => { const d = 2 * dot(n, i); return i.map((x, k) => x - d * n[k]) }, 33: det, 34: inverse,
  72: (i, n, eta) => { const d = dot(n, i), k = 1 - eta * eta * (1 - d * d); return i.map((x, j) => (k < 0 ? 0 : eta * x - (eta * d + Math.sqrt(k)) * n[j])) },
  58: (v) => toHalf(v[0]) | (toHalf(v[1]) << 16), 62: (u) => [HALF(u & 0xffff), HALF((u >>> 16) & 0xffff)],
  54: (v) => v.reduce((o, x, i) => o | ((Math.round(min(max(x, -1), 1) * 127) & 255) << (8 * i)), 0), 55: (v) => v.reduce((o, x, i) => o | (Math.round(min(max(x, 0), 1) * 255) << (8 * i)), 0) >>> 0,
  56: (v) => v.reduce((o, x, i) => o | ((Math.round(min(max(x, -1), 1) * 32767) & 65535) << (16 * i)), 0), 57: (v) => v.reduce((o, x, i) => o | (Math.round(min(max(x, 0), 1) * 65535) << (16 * i)), 0) >>> 0,
  63: (u) => [0, 8, 16, 24].map((s) => max((((u >>> s) & 255) << 24 >> 24) / 127, -1)), 64: (u) => [0, 8, 16, 24].map((s) => ((u >>> s) & 255) / 255),
  60: (u) => [0, 16].map((s) => max((((u >>> s) & 65535) << 16 >> 16) / 32767, -1)), 61: (u) => [0, 16].map((s) => ((u >>> s) & 65535) / 65535),
}
const rt = { map, dot, transpose, matVec, clone, sample, size, EXT, extVector, toBits, ofBits, flat, sum }

/** Operators on scalars, by opcode: the text of the result over a, b, c. */
const OPS = {
  126: '-a|0', 127: '-a', 128: 'a+b|0', 129: 'a+b', 130: 'a-b|0', 131: 'a-b', 132: 'Math.imul(a,b)', 133: 'a*b', 134: '(b?(a>>>0)/(b>>>0):0)>>>0', 135: '(b?a/b:0)|0', 136: 'a/b', 137: '(b?(a>>>0)%(b>>>0):0)>>>0',
  138: '(b?a%b:0)|0', 139: '(b?((a%b)+b)%b:0)|0', 140: 'a%b', 141: 'a-b*Math.floor(a/b)', 164: 'a===b', 165: 'a!==b', 166: 'a||b', 167: 'a&&b', 168: '!a', 169: 'a?b:c', 170: '(a|0)===(b|0)', 171: '(a|0)!==(b|0)',
  172: '(a>>>0)>(b>>>0)', 173: '(a|0)>(b|0)', 174: '(a>>>0)>=(b>>>0)', 175: '(a|0)>=(b|0)', 176: '(a>>>0)<(b>>>0)', 177: '(a|0)<(b|0)', 178: '(a>>>0)<=(b>>>0)', 179: '(a|0)<=(b|0)',
  180: 'a===b', 181: '!(a===b)', 182: 'a!==b', 183: 'a!==b', 184: 'a<b', 185: '!(a>=b)', 186: 'a>b', 187: '!(a<=b)', 188: 'a<=b', 189: '!(a>b)', 190: 'a>=b', 191: '!(a<b)', 156: 'a!==a', 157: 'Math.abs(a)===Infinity',
  194: '(a>>>0)>>>b', 195: '(a|0)>>b', 196: 'a<<b', 197: 'a|b', 198: 'a^b', 199: 'a&b', 200: '~a', 109: 'a>=4294967295?4294967295:a>0?Math.floor(a):0', 110: 'a!==a?0:Math.max(-2147483648,Math.min(2147483647,Math.trunc(a)))', 111: 'a|0', 112: 'a>>>0', 113: 'a', 114: 'a', 115: 'a',
  207: 'a*.37', 208: 'a*.53', 209: 'Math.abs(a*.37)+Math.abs(a*.53)', 210: 'a*.37', 211: 'a*.53', 212: 'Math.abs(a*.37)+Math.abs(a*.53)', 213: 'a*.37', 214: 'a*.53', 215: 'Math.abs(a*.37)+Math.abs(a*.53)',
  205: '((x=>{let n=0;for(;x;x&=x-1)n++;return n})(a|0))', 400: 'a', 83: 'a', 204: '((x=>{let r=0;for(let i=0;i<32;i++)r=(r<<1)|((x>>>i)&1);return r})(a))',
}

/** `trace`: env.trace(id, value) gets every result, to find where two programs part (trace.mjs) */
export function compile(bytes, names = [], trace = false) {
  const w = new Uint32Array(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength))
  const type = new Map(), dec = new Map(), memberDec = new Map(), konst = new Map(), vars = new Map(), resultType = new Map()
  const at = (m, k) => m.get(k) ?? m.set(k, {}).get(k)
  const lines = []
  const kindOf = (t) => { const x = type.get(t); return x.k === 'vec' || x.k === 'mat' || x.k === 'array' ? kindOf(x.of) : x.k }
  const zero = (t) => { const x = type.get(t); return x.k === 'bool' ? false : x.k === 'struct' ? x.members.map(zero) : x.n ? Array.from({ length: x.n }, () => zero(x.of)) : 0 }
  let ext = 0, entry = 0, fn = null
  const fns = new Map()
  const ref = (id) => (konst.has(id) ? `K[${id}]` : `v${id}`)
  for (let i = 5; i < w.length;) {
    const op = w[i] & 0xffff, n = w[i] >>> 16, a = w.subarray(i + 1, i + n)
    if (op === 11) ext = a[0]
    else if (op === 15) entry = a[1]
    else if (op === 71) at(dec, a[0])[a[1]] = a[2] ?? true
    else if (op === 72) (at(memberDec, a[0])[a[1]] ??= {})[a[2]] = a[3] ?? true
    else if (op === 20) type.set(a[0], { k: 'bool' })
    else if (op === 21) type.set(a[0], { k: a[2] ? 'i' : 'u' })
    else if (op === 22) type.set(a[0], { k: 'f' })
    else if (op === 23) type.set(a[0], { k: 'vec', of: a[1], n: a[2] })
    else if (op === 24) type.set(a[0], { k: 'mat', of: a[1], n: a[2] })
    else if (op === 25) type.set(a[0], { k: 'image', dim: a[2], depth: a[3], arrayed: a[4] })
    else if (op === 26) type.set(a[0], { k: 'sampler' })
    else if (op === 27) type.set(a[0], { k: 'sampled', image: a[1] })
    else if (op === 28) type.set(a[0], { k: 'array', of: a[1], n: konst.get(a[2]) })
    else if (op === 29) type.set(a[0], { k: 'array', of: a[1], n: 0 })
    else if (op === 30) type.set(a[0], { k: 'struct', members: [...a.subarray(1)], id: a[0] })
    else if (op === 32) type.set(a[0], { k: 'ptr', storage: a[1], of: a[2] })
    else if (op === 19 || op === 33) type.set(a[0], { k: 'none' })
    else if (op === 41 || op === 42) konst.set(a[1], op === 41)
    else if (op === 43) { const k = kindOf(a[0]); konst.set(a[1], k === 'f' ? new Float32Array(new Uint32Array([a[2]]).buffer)[0] : k === 'i' ? a[2] | 0 : a[2]) }
    else if (op === 44) konst.set(a[1], [...a.subarray(2)].map((c) => konst.get(c)))
    else if (op === 46 || op === 1) { if (!fn) konst.set(a[1], zero(a[0])); else lines.push([op, a]) }
    else if (op === 59 && !fn) vars.set(a[1], { t: type.get(a[0]).of, storage: a[2], init: a[3] })
    else if (op === 54) { fn = a[1]; lines.length = 0; fns.set(fn, { lines: [], params: [] }) }
    else if (op === 56) fn = null
    else if (fn !== null) { if (op === 55) fns.get(fn).params.push(a[1]); fns.get(fn).lines.push([op, a]) }
    if (n === 0) throw new Error('bad SPIR-V')
    i += n
  }
  if (!fns.has(entry)) throw new Error('no entry point')
  for (const f of fns.values()) for (const [op, a] of f.lines) if (HAS_RESULT(op)) resultType.set(a[1], a[0])
  for (const [id, v] of vars) resultType.set(id, 0)

  // --- the buffers' leaves: byte offset and layout of a pointer into a buffer
  const strideOf = (t) => at(dec, t)[6] ?? 0
  const readBuffer = (env, name, t, offset, layout) => {
    const x = type.get(t)
    if (x.k === 'struct') return x.members.map((m, i) => { const d = memberDec.get(t)[i]; return readBuffer(env, name === '_Globals_' ? `g:${names[i]}` : name, m, name === '_Globals_' ? 0 : offset + d[35], d) })
    if (x.k === 'array') return Array.from({ length: x.n }, (_, i) => readBuffer(env, name, x.of, offset + i * strideOf(t), layout))
    if (x.k === 'mat') { const rows = type.get(x.of).n, s = layout[7]; return Array.from({ length: x.n }, (_, c) => Array.from({ length: rows }, (_, r) => env.buffer(name, offset + (layout[4] ? r * s + c * 4 : c * s + r * 4), 'f'))) }
    if (x.k === 'vec') { const k = kindOf(t); return Array.from({ length: x.n }, (_, i) => env.buffer(name, offset + i * 4 * (layout?.[4] ? layout[7] / 4 : 1), k)) }
    return env.buffer(name, offset, x.k)
  }
  const loadBuffer = (env, id, path) => {
    const v = vars.get(id), d = dec.get(id)
    let t = v.t, name = d[33] === 0 && d[34] < 2 && v.storage === 2 ? '_Globals_' : d[34] < 2 ? `b${d[33]}` : `b${d[34]}:${d[33]}`, offset = 0, layout = null
    for (let i = 0; i < path.length; i++) {
      const x = type.get(t), k = path[i]
      if (x.k === 'struct') { const m = memberDec.get(t)[k]; if (name === '_Globals_') { name = `g:${names[k]}`; offset = 0 } else offset += m[35]; layout = m; t = x.members[k] }
      else if (x.k === 'array') { offset += k * strideOf(t); t = x.of }
      else if (x.k === 'mat') { // a column, or one of its numbers
        const row = path[i + 1], s = layout[7]
        if (row !== undefined) return env.buffer(name, offset + (layout[4] ? row * s + k * 4 : k * s + row * 4), 'f')
        return Array.from({ length: type.get(x.of).n }, (_, r) => env.buffer(name, offset + (layout[4] ? r * s + k * 4 : k * s + r * 4), 'f'))
      } else { offset += 4 * k; t = x.of; layout = null }
    }
    return readBuffer(env, name, t, offset, layout)
  }
  const inputValue = (env, id) => {
    const v = vars.get(id), d = dec.get(id) ?? {}, k = d[11] !== undefined ? `builtin${d[11]}` : `in${d[30]}${d[31] ? '.' + d[31] : ''}`
    const read = (t, at0) => { const x = type.get(t); return x.n ? Array.from({ length: x.n }, (_, i) => read(x.of, at0 + i * (type.get(x.of).n ?? 1))) : env.input(k, at0, x.k) }
    return read(v.t, 0)
  }

  // --- code
  const out = []
  const uses = { blocks: 0 }
  for (const [fid, f] of fns) {
    const blocks = []
    let cur = null
    for (const [op, a] of f.lines) { if (op === 248) blocks.push((cur = { id: a[0], code: [] })); else cur?.code.push([op, a]) }
    const phis = new Map(blocks.map((b) => [b.id, b.code.filter(([op]) => op === 245)]))
    const go = (from, to) => {
      const p = phis.get(to)
      const set = p.map(([, a]) => { for (let i = 2; i < a.length; i += 2) if (a[i + 1] === from) return [a[1], ref(a[i])]; throw new Error('phi') })
      return `${set.map(([, r], i) => `const p${i}=${r};`).join('')}${set.map(([d], i) => `v${d}=p${i};`).join('')}b=${to};continue;`
    }
    const locals = new Set(), body = []
    for (const b of blocks) {
      uses.blocks++
      body.push(`case ${b.id}:{seen.add(${b.id});`)
      for (const [op, a] of b.code) {
        if (HAS_RESULT(op)) locals.add(a[1])
        body.push(statement(op, a, b.id, go))
        if (trace && HAS_RESULT(op)) body.push(`env.trace(${a[1]},v${a[1]});`)
      }
      body.push('}')
    }
    out.push(`function f${fid}(${f.params.map((p) => `v${p}`).join(',')}){let ${[...locals].filter((x) => !f.params.includes(x)).map((x) => `v${x}`).concat('b=' + blocks[0].id).join(',')};for(;;){if(++steps>400000)throw LOOP;switch(b){${body.join('\n')}}}}`)
  }
  function statement(op, a, block, go) {
    const T = a[0], R = `v${a[1]}`, o = (i) => ref(a[i])
    const n = a.length
    if (OPS[op]) {
      const k = type.get(T).k, args = [...a.subarray(2)]
      const wrap = kindOf(T) === 'u' && /\|0$|\||\^|&|~|<<|imul/.test(OPS[op]) && op !== 166 && op !== 167 ? `(${OPS[op]})>>>0` : OPS[op]
      if (op === 169 && type.get(T).k !== 'bool' && !type.get(resultType.get(a[2]) ?? -1)?.n && !Array.isArray(konst.get(a[2]))) return `${R}=${o(2)}?${o(3)}:${o(4)};`
      const ps = ['a', 'b', 'c'].slice(0, args.length).join(',')
      return k === 'vec' ? `${R}=map((${ps})=>${wrap},${args.map(ref).join(',')});` : `${R}=((${ps})=>${wrap})(${args.map(ref).join(',')});`
    }
    switch (op) {
      case 245: case 246: case 247: case 8: case 317: case 0: return ''
      case 1: return `${R}=clone(K0[${T}]??=zero(${T}));`
      case 249: return go(block, a[0])
      case 250: return `if(${o(0)}){${go(block, a[1])}}else{${go(block, a[2])}}`
      case 251: { let s = `switch(${o(0)}|0){`; for (let i = 2; i < n; i += 2) s += `case ${a[i] | 0}:{${go(block, a[i + 1])}}`; return `${s}default:{${go(block, a[1])}}}` }
      case 252: case 4416: return 'throw KILL;'
      case 253: return 'return;'
      case 254: return `return ${o(0)};`
      case 255: return 'throw new Error("unreachable");'
      case 5380: return 'killed=true;' // OpDemoteToHelperInvocation: the rest of the program runs on
      case 5381: return `${R}=killed;`
      case 57: return `${R}=f${a[2]}(${[...a.subarray(3)].map(ref).join(',')});`
      case 59: return `${R}={o:[${a[3] !== undefined ? `clone(${o(3)})` : `zero(${type.get(T).of})`}],p:[0]};`
      case 65: case 66: { const base = a[2], idx = [...a.subarray(3)].map((x) => (konst.has(x) ? konst.get(x) : ref(x))); return `${R}={...${pointer(base)},p:[...${pointer(base)}.p,${idx.join(',')}]};` }
      case 61: return `${R}=load(${pointer(a[2])});`
      case 62: return `store(${pointer(a[0])},${o(1)});`
      case 63: return `store(${pointer(a[0])},load(${pointer(a[1])}));`
      case 79: { const n1 = `${o(2)}`; return `{const s=[...${n1},...${o(3)}];${R}=[${[...a.subarray(4)].map((x) => (x === 0xffffffff ? '0' : `s[${x}]`)).join(',')}];}` }
      case 80: { const x = type.get(T); return x.k === 'vec' ? `${R}=[${[...a.subarray(2)].map(ref).join(',')}].flat();` : `${R}=[${[...a.subarray(2)].map(ref).join(',')}];` }
      case 81: return `${R}=${o(2)}${[...a.subarray(3)].map((x) => `[${x}]`).join('')};`
      case 82: { const path = [...a.subarray(4)]; return `{const c=clone(${o(3)});c${path.map((x) => `[${x}]`).join('')}=${o(2)};${R}=c;}` }
      case 77: return `${R}=${o(2)}[${o(3)}];`
      case 78: return `{const c=clone(${o(2)});c[${o(4)}]=${o(3)};${R}=c;}`
      case 84: return `${R}=transpose(${o(2)});`
      case 124: { const from = kindOf(typeOfValue(a[2])), to = kindOf(T); return `${R}=map(x=>ofBits('${to}',toBits('${from}',x)),${o(2)});` }
      case 142: return `${R}=map(x=>x*${o(3)},${o(2)});`
      case 143: return `${R}=${o(2)}.map(c=>c.map(x=>x*${o(3)}));`
      case 144: return `${R}=matVec(transpose(${o(3)}),${o(2)});` // vector * matrix
      case 145: return `${R}=matVec(${o(2)},${o(3)});`
      case 146: return `${R}=${o(3)}.map(c=>matVec(${o(2)},c));`
      case 147: return `${R}=${o(3)}.map(y=>${o(2)}.map(x=>x*y));`
      case 148: return `${R}=dot(${o(2)},${o(3)});`
      case 154: return `${R}=${o(2)}.some(Boolean);`
      case 155: return `${R}=${o(2)}.every(Boolean);`
      case 149: case 151: return `${R}=[Math.imul(${o(2)},${o(3)})>>>0,Number((BigInt(${o(2)}>>>0)*BigInt(${o(3)}>>>0))>>32n)];`
      case 201: return `${R}=map((x,y)=>{const m=${o(5)}>=32?-1:(1<<${o(5)})-1;return ((x&~(m<<${o(4)}))|((y&m)<<${o(4)}))>>>0},${o(2)},${o(3)});`
      case 202: return `${R}=map(x=>(${o(4)}?(x<<(32-${o(3)}-${o(4)}))>>(32-${o(4)}):0),${o(2)});`
      case 203: return `${R}=map(x=>(${o(4)}?((x<<(32-${o(3)}-${o(4)}))>>>(32-${o(4)})):0)>>>0,${o(2)});`
      case 86: return `${R}={t:${o(2)}.t,s:${o(3)}.t,k:${o(2)}.k};`
      case 100: return `${R}=${o(2)};`
      case 87: case 88: case 89: case 90: case 96: case 97: case 95: case 98: { // samples: what the operands are, in order, with their numbers
        const compare = op === 89 || op === 90 || op === 97, gather = op === 96 || op === 97, first = compare || gather ? 5 : 4
        const rest = first < n ? operands(a[first], [...a.subarray(first + 1)]) : ''
        const four = type.get(T).k === 'vec'
        const s = `sample(${o(2)}.k+${op === 87 ? 88 : op === 89 ? 90 : op}*8,${o(2)}.t,${o(2)}.s,${o(3)},[${compare ? o(4) : gather ? `${o(4)}*3.1` : '0'}${rest}])`
        return `${R}=${four ? `${s}.slice(0,${type.get(T).n})` : `${s}[0]`};`
      }
      case 103: case 104: { const k = type.get(T); return `${R}=size(${o(2)}.t,${k.n ?? 1});` }
      case 105: return `{const q=sample(105,${o(2)}.t,${o(2)}.s,${o(3)},[0]);${R}=[q[0]*4,q[1]*4-1];}`
      case 106: case 107: return `${R}=4;`
      case 234: case 239: case 236: case 240: case 227: return `${R}=0;` // atomics: the port and Hammer's colour never read them
      case 99: case 228: return ''
      case 12: {
        if (a[2] !== ext) throw new Error('extension set')
        const k = a[3], args = [...a.subarray(4)].map(ref)
        if (k === 35) return `${R}=${args[0]};store(${pointer(a[5])},map(Math.trunc,${R}));${R}=map((x)=>x-Math.trunc(x),${R});` // Modf
        if (EXT[k]) return type.get(T).k === 'vec' ? `${R}=map(EXT[${k}],${args.join(',')});` : `${R}=EXT[${k}](${args.join(',')});`
        if (extVector[k]) return `${R}=extVector[${k}](${args.join(',')});`
        throw new Error(`GLSL.std.450 ${k}`)
      }
      case 345: case 359: case 360: case 358: case 349: case 350: case 351: case 352: case 353: case 354: case 355: case 356: case 357: return op === 345 ? `${R}=${o(3)};` : `${R}=${o(4)};` // one pixel per subgroup
      case 337: case 338: case 333: return `${R}=${op === 333 ? 'true' : o(3)};`
      default: throw new Error(`opcode ${op}`)
    }
  }
  function operands(mask, ids) {
    let i = 0, s = ''
    if (mask & 1) s += `,map(x=>x*.11,${ref(ids[i++])})`
    if (mask & 2) s += `,map(x=>x*.31,${ref(ids[i++])})`
    if (mask & 4) { s += `,map(x=>x*.7,${ref(ids[i++])}),map(x=>x*.9,${ref(ids[i++])})` }
    if (mask & 8 || mask & 16 || mask & 32) s += `,map(x=>x*.21,${ref(ids[i++])})`
    if (mask & 64) s += `,map(x=>x*.43,${ref(ids[i++])})`
    if (mask & 128) s += `,map(x=>x*.17,${ref(ids[i++])})`
    return s
  }
  function typeOfValue(id) { if (resultType.get(id)) return resultType.get(id); for (const [op, a] of constLines()) if (a[1] === id) return a[0]; throw new Error('type') }
  function* constLines() { for (let i = 5; i < w.length; i += w[i] >>> 16) { const op = w[i] & 0xffff; if (op >= 41 && op <= 46 || op === 1) yield [op, w.subarray(i + 1, i + (w[i] >>> 16))] } }
  function pointer(id) { return vars.has(id) ? `G${id}` : `v${id}` }

  const K = Object.fromEntries(konst)
  const src = `"use strict";const {map,dot,transpose,matVec,clone,sample,size,EXT,extVector,toBits,ofBits}=rt;const K0={};
return function(env){let killed=false,gone=false,steps=0;const seen=new Set();
${[...vars.keys()].map((id) => `const G${id}={g:${id},o:null,p:[]};`).join('')}
const roots=new Map();
const root=(id)=>{let r=roots.get(id);if(!r){const v=vars.get(id);r=[v.storage===1?inputValue(env,id):v.init!==undefined?clone(K[v.init]):zero(v.t)];roots.set(id,r)}return r};
const load=(p)=>{if(p.o===null){const v=vars.get(p.g);if(v.storage===2||v.storage===12)return loadBuffer(env,p.g,p.p);if(v.storage===0){const d=dec.get(p.g);let t=v.t,i=0;for(const k of p.p){t=type.get(t).of;i=k}const x=type.get(t);return x.k==='image'?{t:env.texture?env.texture(i):i,k:x.dim*2+x.arrayed,s:0}:{t:i,k:0}}let x=root(p.g)[0];for(const k of p.p)x=x[k];return x}
let x=p.o;for(const k of p.p)x=x[k];return x};
const store=(p,value)=>{if(p.o===null){const v=vars.get(p.g);if(v.storage===2||v.storage===12)return;const r=root(p.g);if(!p.p.length){r[0]=clone(value);return}let x=r[0];for(let i=0;i<p.p.length-1;i++)x=x[p.p[i]];x[p.p[p.p.length-1]]=clone(value);return}
let x=p.o;for(let i=0;i<p.p.length-1;i++)x=x[p.p[i]];x[p.p[p.p.length-1]]=clone(value)};
${out.join('\n')}
let end=null;try{f${entry}()}catch(e){if(e===KILL)killed=gone=true;else if(e===LOOP)end='loop';else throw e}
const outputs={};for(const [id,v] of vars)if(v.storage===3){const d=dec.get(id)??{};outputs[d[11]!==undefined?'builtin'+d[11]:'out'+d[30]+(d[31]?'.'+d[31]:'')]=roots.has(id)?rt.flat(root(id)[0]):null}
return {outputs,killed,gone,end,seen}}`
  const run = new Function('rt', 'K', 'KILL', 'LOOP', 'vars', 'type', 'dec', 'zero', 'loadBuffer', 'inputValue', src)(rt, K, Symbol('kill'), Symbol('loop'), vars, type, dec, zero, loadBuffer, inputValue)
  return { run, blocks: uses.blocks, inputs: [...vars].filter(([, v]) => v.storage === 1).map(([id]) => dec.get(id)?.[30]).filter((x) => x !== undefined) }
}

function HAS_RESULT(op) {
  return !([0, 8, 62, 63, 99, 228, 246, 247, 248, 249, 250, 251, 252, 253, 254, 255, 317, 4416, 5380, 218, 219, 224, 225].includes(op))
}
