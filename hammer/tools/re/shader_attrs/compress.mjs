// node compress.mjs out/attrs.tsv ../../../web/src/data/shader_attributes.json
// Shrinks shader_attrs' per-static-combo dump to what the browser needs: per shader and attribute, the static
// combos its value depends on (the smallest set that decides it over every compiled combo), each combo's feature
// (StaticCombo( S_X, F_X ); null for a combo the engine sets), and the value per combination of those combos:
// true / false, an expression over the features ("F_OVERLAY ? 1 : 0"), or null (the combo declares none).
// toolsWireframe: each shader's ToolsWireframe mode, the program another shader ("csgo_tools_wireframe"), "own" (its
// S_MODE_TOOLS_WIREFRAME combo) or "self"; a shader missing from it has no such mode.
import { readFileSync, writeFileSync } from 'node:fs'

const [src, dst] = process.argv.slice(2)
const lines = readFileSync(src, 'utf8').split(/\r?\n/).filter(Boolean)
const attrs = lines[0].split('\t').slice(1)
const shaders = new Map()
const wireframe = {}
for (const l of lines.slice(1)) {
  const [k, name, ...rest] = l.split('\t')
  if (k === 'M') wireframe[name] = rest[0] ? rest[0].replace(/\.vfx$/, '') : rest[1] ? 'own' : 'self'
  else if (k === 'C') shaders.set(name, { combos: rest[0].split(','), links: {}, rows: [] })
  else if (k === 'F') for (const p of rest[0] ? rest[0].split(',') : []) { const [s, f] = p.split('='); shaders.get(name).links[s] = f }
  else if (k === 'R') shaders.get(name).rows.push({ combo: rest[0].split(',').map(Number), vals: rest.slice(1) })
}

const value = (v) => (v === '-' ? null : v === 'True' ? true : v === 'False' ? false : v.startsWith('=') ? v.slice(1) : /^-?\d+$/.test(v) ? Number(v) : (() => { throw new Error(`value ${v}`) })())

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
for (const [name, s] of [...shaders].sort(([a], [b]) => a.localeCompare(b))) {
  for (let col = 0; col < attrs.length; col++) {
    if (s.rows.every((r) => r.vals[col] === '-')) continue
    const { set, map } = decide(s.rows, col, s.combos.length)
    const combos = set.map((i) => s.combos[i])
    ;(out[name] ??= {})[attrs[col].toLowerCase()] = {
      combos, features: combos.map((c) => s.links[c] ?? null),
      values: Object.fromEntries([...map].sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => [k, value(v)])),
    }
  }
}
const sorted = Object.fromEntries(Object.entries(wireframe).sort(([a], [b]) => a.localeCompare(b)))
writeFileSync(dst, JSON.stringify({ toolsWireframe: sorted, attributes: out }, null, 1) + '\n')
const engine = Object.entries(out).flatMap(([n, a]) => Object.entries(a).filter(([, x]) => x.features.includes(null)).map(([k, x]) => `${n}.${k}: ${x.combos.join(',')}`))
console.log(`${Object.keys(out).length} shaders; combos the engine sets: ${engine.join('; ') || 'none'}`)
