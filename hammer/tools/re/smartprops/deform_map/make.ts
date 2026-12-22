// Smart props whose parts go through deformers, as a map Valve's compiler can build (compare.ts checks our result
// against its output): own definitions with Bend / Midpoint deformers, rigid parts, nested deformers, turned and scaled
// props, props under the map's own deformers, an instance, and Valve's pipe kits. Usage:
//   node make.ts <base.vmap with a CMapDeformerLattice and CMapDeformerSimples> <addon content folder> <map name>
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { readDmx } from '../../../../web/src/lib/dmx/dmx.ts'
import { writeBinary } from '../../../../web/src/lib/dmx/binary.ts'
import { loadVmap } from '../../../../web/src/lib/vmap/load.ts'
import { storeVmap } from '../../../../web/src/lib/vmap/save.ts'
import { emptySmartPropData } from '../../../../web/src/lib/vmap/smart-prop-node-data.ts'
import type { MapNode } from '../../../../web/src/types/document.ts'

const [base, out, name] = process.argv.slice(2)
const PIPE = 'models/generic/pipe_kit_01_04_inch/pk01_04inch_pipe_turn_01a.vmdl' // 128 units along z
const BARRIER = 'models/props/de_train/hr_train_s2/train_spill/spill_kit_barrier_01a.vmdl' // no symmetry to hide a mistake

// ---- definitions ----
let id = 1
type O = Record<string, unknown>
const el = (cls: string, f: O = {}): O => ({ _class: `CSmartPropElement_${cls}`, m_nElementID: id++, ...f })
const op = (cls: string, f: O = {}): O => ({ _class: `CSmartPropOperation_${cls}`, ...f })
const model = (path: string, mods: O[] = [], f: O = {}) => el('Model', { m_sModelName: { resource: path }, m_Modifiers: mods, ...f })
const move = (...v: number[]) => op('Translate', { m_vPosition: v }), turn = (...v: number[]) => op('Rotate', { m_vRotation: v })
const source = (n: string) => ({ m_SourceName: n })
const float = (n: string, d: number, lo: number, hi: number): O => ({ _class: 'CSmartPropVariable_Float', m_nElementID: id++, m_VariableName: n, m_DefaultValue: d, m_flParamaterMinValue: lo, m_flParamaterMaxValue: hi, m_bExposeAsParameter: true })
const root = (children: O[], vars: O[] = []): O => ({ m_nContentVersion: 0, m_Variables: vars, m_Children: children })
const shapes = () => [model(PIPE), model(BARRIER, [move(0, 0, 40)]), model(BARRIER, [move(20, 5, 90), turn(0, 35, 0), op('RigidDeformation')]), model(BARRIER, [move(-20, 0, 70)], { m_bRigidDeformation: true })]
const bend = (f: O, kids: O[]) => el('BendDeformer', { m_vAngles: [-90, 0, 0], m_vSize: [128, 32, 32], ...f, m_Children: kids })
const mid = (f: O, kids: O[]) => el('MidpointDeformer', { m_vStart: [0, 0, 0], m_vEnd: [0, 0, 128], m_fRadius: 48, m_vOffset: [0, 20, 10], m_vAngles: [10, 20, 5], m_vScale: [1.2, 0.8], m_fFalloff: 0.6, ...f, m_Children: kids })
const DEFS: Record<string, O> = {
  bend: root([bend({ m_flBendAngle: source('angle'), m_flBendPoint: source('point'), m_flBendRadius: source('radius') }, shapes())], [float('angle', 45, -180, 180), float('point', 0.5, 0, 1), float('radius', 32, 0, 256)]),
  mid: root([mid({ m_bContinuousSpline: false }, shapes())]),
  spline: root([mid({ m_bContinuousSpline: true }, shapes())]),
  nested: root([bend({ m_flBendAngle: 60, m_flBendPoint: 0.3, m_Modifiers: [turn(0, 25, 10)] }, [model(BARRIER, [move(0, 0, 60)]), bend({ m_flBendAngle: -40, m_vOrigin: [0, 0, 16], m_Modifiers: [move(8, 0, 0)] }, shapes())])]),
  plain: root([model(BARRIER), model(BARRIER, [move(24, 0, 20), turn(0, 60, 0), op('RigidDeformation')])]),
}
const kv = (v: unknown, t = ''): string => {
  if (v === null) return 'null'
  if (Array.isArray(v)) return v.length ? `\n${t}[\n${v.map((x) => `${t}\t${kv(x, t + '\t').trimStart()},`).join('\n')}\n${t}]` : '[  ]'
  if (typeof v === 'object') { const o = v as O; return typeof o.resource === 'string' ? `resource_name:"${o.resource}"` : `\n${t}{\n${Object.entries(o).map(([k, x]) => `${t}\t${k} = ${kv(x, t + '\t')}`).join('\n')}\n${t}}` }
  return typeof v === 'string' ? JSON.stringify(v) : typeof v === 'number' && !Number.isInteger(v) ? String(v) : String(v)
}
const HEAD = '<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:generic:version{7412167c-06e9-4698-aff2-e63eb59037e7} -->'
mkdirSync(`${out}/smartprops`, { recursive: true }); mkdirSync(`${out}/maps`, { recursive: true })
for (const [n, d] of Object.entries(DEFS)) writeFileSync(`${out}/smartprops/hb_${n}.vsmart`, HEAD + kv({ generic_data_type: 'CSmartPropRoot', ...d }) + '\n')

// ---- map ----
const { nodes: all, doc } = loadVmap(readDmx(new Uint8Array(readFileSync(base))))
const nodes: MapNode[] = all.filter((n) => /^CMapDeformer/.test(n.cls))
let nid = Math.max(...all.map((n) => n.id)) + 1
const put = (f: string, origin: number[], angles = '0 0 0', scale = 1, params: [string, unknown][] = [], parent: number | null = null) => {
  const vars = f.startsWith('hb_') ? (DEFS[f.slice(3)].m_Variables as O[]) : PARAMS[f] ?? []
  const parameters = params.map(([n, v]) => ({ id: vars.find((x) => x.m_VariableName === n)!.m_nElementID as number, name: n, value: typeof v === 'boolean' ? { t: 'bool', v } : { t: 'double', v } }))
  nodes.push({ id: nid++, name: '', cls: 'CMapSmartProp', kind: 'group', parent, origin, size: [16, 16, 16], color: '', visgroup: 'World',
    props: { smartPropFilename: f.startsWith('hb_') ? `smartprops/${f}.vsmart` : f, angles, scales: `${scale} ${scale} ${scale}` }, smartProp: { ...emptySmartPropData(), parameters } } as unknown as MapNode)
}
const KIT = (k: string) => `models/generic/${k}/${k}.vsmart`
const PARAMS: Record<string, O[]> = { [KIT('pipe_kit_01_04_inch')]: [{ m_VariableName: 'pipe_piece', m_nElementID: 1752 }] }
let x = 0
const next = () => [(x += 256), -4096, 64]
put('hb_bend', next()); put('hb_bend', next(), '0 0 0', 1, [['angle', 120], ['radius', 0]]); put('hb_bend', next(), '0 0 0', 1, [['angle', -75], ['point', 0], ['radius', 100]])
put('hb_bend', next(), '10 40 5'); put('hb_bend', next(), '-25 130 70', 1.5, [['angle', 90]]); put('hb_bend', next(), '0 0 0', 1, [['angle', 0]])
put('hb_mid', next()); put('hb_mid', next(), '15 200 -30', 0.75); put('hb_spline', next()); put('hb_spline', next(), '-40 75 10', 2)
put('hb_nested', next()); put('hb_nested', next(), '30 10 60', 1.25); put('hb_plain', next(), '0 45 0')
put(KIT('pipe_kit_01_04_inch'), next()); put(KIT('pipe_kit_01_04_inch'), next(), '0 90 0', 1, [['pipe_piece', true]]); put(KIT('pipe_kit_01_10_inch'), next()); put(KIT('pipe_kit_01_hvac'), next())
// under the map's own deformers: the part takes the map deformer only where the prop has none of its own
const simple = nodes.filter((n) => n.cls === 'CMapDeformerSimple'), lattice = nodes.find((n) => n.cls === 'CMapDeformerLattice')!
for (const [i, d] of simple.entries()) {
  const y = i ? 1657 : 1145
  put('hb_plain', [5658, y, -375], '0 30 0', 1, [], d.id); put('hb_plain', [5658, y + (i ? -100 : 100), -375], '20 0 0', 1.2, [], d.id); put('hb_bend', [5658, y + (i ? 100 : -100), -375], '0 15 0', 1, [], d.id)
}
put('hb_plain', [1251.9498291015625, -1152.062255859375, -384.3931884765625], '0 0 0', 1, [], lattice.id)
writeFileSync(`${out}/maps/${name}.vmap`, writeBinary(storeVmap(doc, nodes)))
console.log(nodes.length, 'nodes,', nodes.filter((n) => n.cls === 'CMapSmartProp').length, 'smart props')
