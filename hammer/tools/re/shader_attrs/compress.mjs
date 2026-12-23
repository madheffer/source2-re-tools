// node compress.mjs out/attrs.tsv ../../../web/src/data/shader_attributes.json
// Shrinks shader_attrs' per-static-combo dump to what the browser needs: per shader and attribute, the static
// combos its value depends on (the smallest set that decides it over every compiled combo), each combo's feature
// (StaticCombo( S_X, F_X ); null for a combo the engine sets), and the value per combination of those combos:
// true / false, an expression over the features ("F_OVERLAY ? 1 : 0"), or null (the combo declares none); a texture attribute's value is "@" and
// the texture variable it names.
// toolsWireframe: each shader's ToolsWireframe mode, the program another shader ("csgo_tools_wireframe"), "own" (its
// S_MODE_TOOLS_WIREFRAME combo) or "self"; a shader missing from it has no such mode. depth: the same for the Depth mode
// ("own": S_MODE_DEPTH 1 in the shader's own programs).
// vertex: the same per attribute of the vertex program ("V" lines), left out where the pixel program's rule is the same: the
// engine gives a material the attributes of every stage (materialsystem2 0x18000fa90). renderState: likewise the render state
// program's ("S" lines), left out where the pixel program's rule is the same.
// defaults: the default of each parameter the expressions read ("D" lines), for a material that does not set it.
import { readFileSync, writeFileSync } from 'node:fs'

const [src, dst] = process.argv.slice(2)
const lines = readFileSync(src, 'utf8').split(/\r?\n/).filter(Boolean)
const attrs = lines[0].split('\t').slice(1)
const shaders = new Map()
const vertex = new Map()
const renderState = new Map()
const defaults = {}
const modes = { ToolsWireframe: {}, Depth: {} }
for (const l of lines.slice(1)) {
  const [k, name, ...rest] = l.split('\t')
  if (k === 'M') modes[rest[2]][name] = rest[0] ? rest[0].replace(/\.vfx$/, '') : rest[1] ? 'own' : 'self'
  if (k === 'D') { (defaults[name] ??= {})[rest[0]] = rest[1].split(',').slice(0, Number(/\d?$/.exec(rest[2])[0] || 1)).map(Number); continue }
  const into = k[0] === 'V' ? vertex : k[0] === 'S' ? renderState : shaders
  const kind = k.replace(/^[VS]/, '')
  if (kind === 'C') into.set(name, { combos: rest[0].split(','), links: {}, rows: [] })
  else if (kind === 'F') for (const p of rest[0] ? rest[0].split(',') : []) { const [s, f] = p.split('='); into.get(name).links[s] = f }
  else if (kind === 'R') into.get(name).rows.push({ combo: rest[0].split(',').map(Number), vals: rest.slice(1) })
}

const value = (v) => (v === '-' ? null : v === 'True' ? true : v === 'False' ? false : v.startsWith('=') ? v.slice(1) : v.startsWith('@') ? v : /^-?\d+$/.test(v) ? Number(v) : (() => { throw new Error(`value ${v}`) })())

function* subsets(n, k, from = 0) {
  if (k === 0) { yield []; return }
  for (let i = from; i < n; i++) for (const r of subsets(n, k - 1, i + 1)) yield [i, ...r]
}

/** the smallest set of combo indices deciding the column, with its table */
function decide(rows, col, n) {
  for (let k = 0; k <= n; k++) {
    for (const set of subsets(n, k)) {
      const map = new Map()
      let ok = true
      for (const r of rows) {
        const key = set.map((i) => r.combo[i]).join(',')
        const v = r.vals[col]
        if (map.has(key) && map.get(key) !== v) { ok = false; break }
        map.set(key, v)
      }
      if (ok) return { set, map }
    }
  }
  throw new Error('undecidable')
}

const out = {}
const outVertex = {}
const outState = {}
const names = [...new Set([...shaders.keys(), ...vertex.keys(), ...renderState.keys()])].sort((a, b) => a.localeCompare(b))
const show = (r) => JSON.stringify(r)
for (const name of names) {
  for (const [s, to] of [[shaders.get(name), out], [vertex.get(name), outVertex], [renderState.get(name), outState]]) {
    if (!s) continue
    for (let col = 0; col < attrs.length; col++) {
      if (s.rows.every((r) => r.vals[col] === '-')) continue
      const { set, map } = decide(s.rows, col, s.combos.length)
      const combos = set.map((i) => s.combos[i])
      const rule = {
        combos, features: combos.map((c) => s.links[c] ?? null),
        values: Object.fromEntries([...map].sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => [k, value(v)])),
      }
      const key = attrs[col].toLowerCase()
      if (to === out || show(out[name]?.[key]) !== show(rule)) (to[name] ??= {})[key] = rule
    }
  }
}
const sorted = (m) => Object.fromEntries(Object.entries(m).sort(([a], [b]) => a.localeCompare(b)))
writeFileSync(dst, JSON.stringify({ toolsWireframe: sorted(modes.ToolsWireframe), depth: sorted(modes.Depth), attributes: out, vertex: outVertex, renderState: outState, defaults: sorted(defaults) }, null, 1) + '\n')
const engine = Object.entries(out).flatMap(([n, a]) => Object.entries(a).filter(([, x]) => x.features.includes(null)).map(([k, x]) => `${n}.${k}: ${x.combos.join(',')}`))
console.log(`${Object.keys(out).length} shaders; combos the engine sets: ${engine.join('; ') || 'none'}`)
