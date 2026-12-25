// Our smart prop parts against Valve's compiled map, vertex by vertex, in world space. Usage:
//   node compare.ts <map.vmap> <world_dump output of its compile> <folder with the addon's compiled smartprops/>
// Ours: the evaluation, the draw matrix (0x1813aa9d0) and the vertices through the deformer, as SmartPropBody draws them.
// Normals: the compile deforms them on the CPU (0x180c21270, bakedNormal below), the view on the GPU (skinning_cs,
// web/src/lib/deform/lattice-skin.ts). The compile is compared with the first; the last line gives how far the view's
// normals are from it (the two methods differ where the lattice bends within one unit).
//
// The compiled inputs: copy each .vsmart to .vdata, compile it with game/bin/win64/resourcecompiler.exe and rename the
// .vdata_c to .vsmart_c (the shipped compiler has no .vsmart identifier); Hammer wants both .vdata and .vsmart there; the map with cs2-map-compiler's
// tools/pipeline/compile_fresh.py <addon> <map> --out <map.vpk>; world_dump then writes its geometry.
import { existsSync, readFileSync } from 'node:fs'
import * as THREE from '../../../../web/node_modules/three/build/three.module.js'
import { readDmx } from '../../../../web/src/lib/dmx/dmx.ts'
import { loadVmap } from '../../../../web/src/lib/vmap/load.ts'
import { instanceIndex } from '../../../../web/src/features/instances/instance-index.ts'
import { activeDeformer } from '../../../../web/src/features/deformers/active-deformer.ts'
import { definitionOf, onDefinitionSettled, setDefinitionFetcher } from '../../../../web/src/features/smart-props/definition-store.ts'
import { primaryInstance, runSmartPropJob } from '../../../../web/src/features/smart-props/smart-prop-instances.ts'
import { smartPropEnvironment } from '../../../../web/src/features/smart-props/evaluation-env.ts'
import { basis, normalize } from '../../../../web/src/features/asset-spray/spray-math.ts'
import { latticeDeformer, type DeformLattice } from '../../../../web/src/features/nav-tool/gather/lattice-deform.ts'
import { deformedPartGeometry, drawDeformers, vertexDeforms } from '../../../../web/src/features/smart-props/part-deform.ts'
import { partDrawMatrix } from '../../../../web/src/features/smart-props/part-draw-matrix.ts'
import type { Xf } from '../../../../web/src/features/modeldoc/mirror-xform.ts'
import type { MapNode } from '../../../../web/src/types/document.ts'

const [map, dump, compiled] = process.argv.slice(2)
const KITS = 'D:/_cursor projects/cs2-hammer-browser/tools/re/out/vsmart/csgo/'
interface Placed { model: string; material: string; pos: number[]; nrm: number[]; tint?: number[]; label: string; used?: boolean }
const valve: Placed[] = readFileSync(dump, 'utf8').trim().split('\n').map((l) => JSON.parse(l))
const { nodes } = loadVmap(readDmx(new Uint8Array(readFileSync(map))))
const props = nodes.filter((n) => n.cls === 'CMapSmartProp')

setDefinitionFetcher(async (p) => { const f = [compiled, KITS].map((d) => `${d}/${p}_c`).find(existsSync); return f ? new Uint8Array(readFileSync(f)) : null })
await Promise.all([...new Set(props.map((n) => n.props.smartPropFilename))].map((p) => new Promise<void>((res) => { onDefinitionSettled((k) => { if (k === p) res() }); if (definitionOf(p).state !== 'pending') res() })))

const floats = (b: string) => { const x = Buffer.from(b, 'base64'); return new Float32Array(x.buffer.slice(x.byteOffset, x.byteOffset + x.length)) }
type F3 = [number, number, number]
/** 0x180c21270: the normal from the deformed point and the points one unit along VectorVectors 0x180bfd030 of the normal,
 *  in the model's space: the evaluator holds the part's matrix, so on a scaled part the unit is the model's. */
function bakedNormal(at: (p: number[]) => F3, l: DeformLattice, p: F3, n: F3): F3 {
  const [u, v] = basis(n), o = at(p), f = Math.fround
  const e = (d: F3) => { const q = at([f(d[0] + p[0]), f(d[1] + p[1]), f(d[2] + p[2])]); return normalize([f(q[0] - o[0]), f(q[1] - o[1]), f(q[2] - o[2])]) }
  const a = e(u), b = e(v), s = l.flip ? -1 : 1
  return normalize([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]).map((x) => x * s) as F3
}
const viewTurn: number[] = []
interface Draw { material: string; g: THREE.BufferGeometry; tan: Float32Array | null }
const models = new Map<string, Promise<Draw[]>>()
const modelOf = (path: string) => { let m = models.get(path); if (!m) models.set(path, (m = load(path))); return m }
async function load(path: string): Promise<Draw[]> {
  const j = await (await fetch(`http://localhost:5189/model?path=${path}`)).json()
  return j.draws.filter((d: any) => BigInt(j.meshes[d.mesh].groupMask) & BigInt(j.defaultMeshGroupMask)).map((d: any) => {
    const b = j.buffers[d.buffer], pos = floats(b.pos), nrm = floats(b.nrm), ib = Buffer.from(d.idx, 'base64')
    const used = [...new Set(new Uint32Array(ib.buffer.slice(ib.byteOffset, ib.byteOffset + ib.length)))]
    const pick = (a: Float32Array) => new THREE.BufferAttribute(new Float32Array(used.flatMap((i) => [a[i * 3], a[i * 3 + 1], a[i * 3 + 2]])), 3)
    const g = new THREE.BufferGeometry(); g.setAttribute('position', pick(pos)); g.setAttribute('normal', pick(nrm))
    const tan = b.tan ? floats(b.tan) : null
    return { material: d.material, g, tan: tan && new Float32Array(used.flatMap((i) => [...tan.subarray(i * 4, i * 4 + 4)])) }
  })
}

const ours: Placed[] = []
const idx = instanceIndex(nodes)
for (const node of props) {
  const kids = (id: number): MapNode[] => nodes.filter((n) => n.parent === id)
  const r = runSmartPropJob({ idx, node, bits: 6, env: smartPropEnvironment(nodes), kids, shown: () => true })
  const inst = primaryInstance(idx, node.id)
  const out = inst?.result?.output, label = `${node.id} ${node.props.smartPropFilename.split('/').pop()}`
  if (!out || !inst.xf) { console.log(label, 'no result', r.waits); continue }
  // A map compile bakes the props (0x1809e6be0): it carries the output's deformers by the decomposed node matrix, where
  // the view's draw (0x1809e8810) takes the node's own angles. The two differ in the last bit; DRAW=1 compares the draw's.
  const carry = process.env.DRAW ? undefined : { p: [...inst.xf.position, inst.xf.scale], q: [...inst.xf.rotation] } as Xf
  const deformerOf = drawDeformers(node, out, activeDeformer(idx.byId, node), carry)
  const viewOf = vertexDeforms(node, out, activeDeformer(idx.byId, node), inst.xf)
  for (const [i, p] of out.parts.entries()) {
    const l = deformerOf(p), m = partDrawMatrix(p, inst.xf, l).flat() as any, path = out.models[p.model].name
    for (const d of await modelOf(path)) {
      const d2 = p.deformMode === 2 ? viewOf(p) : null, g = d2 ? deformedPartGeometry(d.g, d.tan, d2) : d.g
      const M = new THREE.Matrix4().set(...(m as [any]), 0, 0, 0, 1), N = new THREE.Matrix3().setFromMatrix4(M)
      const pos: number[] = [], nrm: number[] = [], v = new THREE.Vector3(), a = g.getAttribute('position'), b = g.getAttribute('normal')
      const baked = l && d2 ? latticeDeformer(l, m) : null, a0 = d.g.getAttribute('position'), b0 = d.g.getAttribute('normal')
      for (let k = 0; k < a.count; k++) {
        v.fromBufferAttribute(a as any, k).applyMatrix4(M); pos.push(v.x, v.y, v.z)
        v.fromBufferAttribute(b as any, k).applyMatrix3(N).normalize()
        if (baked && l) {
          const drawn = v.clone(), q = new THREE.Vector3().fromBufferAttribute(a0 as any, k)
          v.fromBufferAttribute(b0 as any, k)
          v.set(...bakedNormal(baked, l, [q.x, q.y, q.z], [v.x, v.y, v.z])).applyMatrix3(N).normalize()
          viewTurn.push(drawn.angleTo(v) * 180 / Math.PI)
        }
        nrm.push(v.x, v.y, v.z)
      }
      ours.push({ model: path, material: d.material, pos, nrm, label: `${label} part ${i} ${l ? ['', 'rigid', 'deformed'][p.deformMode] : 'plain'} ${path.split('/').pop()}` })
    }
  }
}

// Valve merges the deformed and the stretched parts of one material into one mesh, so the match is per vertex: each of
// ours against the nearest of all of Valve's of that material, and each of Valve's against ours.
const CELL = 4
interface Vert { x: number; y: number; z: number; n: number[] }
type Cloud = Map<string, Vert[]>
function cloud(meshes: Placed[]): Cloud {
  const c: Cloud = new Map()
  for (const m of meshes) for (let i = 0; i < m.pos.length; i += 3) {
    const [x, y, z] = m.pos.slice(i, i + 3), k = [m.material, Math.floor(x / CELL), Math.floor(y / CELL), Math.floor(z / CELL)].join('|')
    let l = c.get(k)
    if (!l) c.set(k, (l = []))
    l.push({ x, y, z, n: m.nrm.slice(i, i + 3) })
  }
  return c
}
/** The distance to the nearest vertex (CELL or more: none near) and the smallest normal angle among those as near. */
function nearest(c: Cloud, m: Placed, i: number): [number, number] {
  const [x, y, z] = m.pos.slice(i, i + 3), n = m.nrm.slice(i, i + 3), at = [x, y, z].map((v) => Math.floor(v / CELL)), all: [number, Vert][] = []
  for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) for (let d = -1; d < 2; d++)
    for (const v of c.get([m.material, at[0] + a, at[1] + b, at[2] + d].join('|')) ?? []) all.push([Math.hypot(v.x - x, v.y - y, v.z - z), v])
  if (!all.length) return [CELL, 180]
  const near = Math.min(...all.map((e) => e[0]))
  const dot = Math.max(...all.filter((e) => e[0] <= near + 0.005).map(([, v]) => v.n[0] * n[0] + v.n[1] * n[1] + v.n[2] * n[2]))
  return [near, Math.acos(Math.max(-1, Math.min(1, dot))) * 180 / Math.PI]
}
let bad = 0, worst = 0
function report(list: Placed[], c: Cloud, name: (m: Placed) => string) {
  for (const m of list) {
    let far = 0, turn = 0, off = 0
    const n = m.pos.length / 3
    for (let i = 0; i < m.pos.length; i += 3) { const [d, t] = nearest(c, m, i); far = Math.max(far, d); if (d > 0.01) off++; else turn = Math.max(turn, t) }
    const ok = off === 0 && turn < 1
    if (!ok) bad++
    else worst = Math.max(worst, far)
    console.log(ok ? 'ok  ' : 'DIFF', name(m).padEnd(80), String(n).padStart(5), 'vertices, off', String(off).padStart(4), ' position', far.toFixed(5), ' normal', turn.toFixed(2))
  }
}
const theirs = cloud(valve), mine = cloud(ours)
report(ours, theirs, (m) => m.label)
report(valve, mine, (m) => `Valve ${m.model.split('/').pop()}`)
console.log(`${ours.length} meshes of ours, ${valve.length} of Valve's, ${bad} differ, worst accepted position ${worst.toFixed(5)}`)
viewTurn.sort((a, b) => a - b)
const at = (f: number) => (viewTurn[Math.floor((viewTurn.length - 1) * f)] ?? 0).toFixed(3)
console.log(`the view's normals against the compile's: median ${at(0.5)}, p99 ${at(0.99)}, max ${at(1)} degrees over ${viewTurn.length} vertices`)
if (process.env.OURS_OUT) (await import('node:fs')).writeFileSync(process.env.OURS_OUT, ours.map((o) => JSON.stringify(o)).join('\n'))
