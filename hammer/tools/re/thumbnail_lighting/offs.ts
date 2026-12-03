import { readFileSync } from 'node:fs'
const L = 'file:///D:/_cursor projects/cs2-hammer-browser/web/src/lib/cs2-shader/'
const { readDecls } = await import(L + 'glsl-decls.ts')
const { spirvLayout, spirvWords } = await import(L + 'spirv-layout.ts')
const { buildBuffers, pathOffset } = await import(L + 'buffers.ts')
const { structLayout } = await import(L + 'std140.ts')
const j = JSON.parse(readFileSync(process.argv[2], 'utf8'))
const p = j.pixel
const d = readDecls(p.glsl)
const buf = buildBuffers(d, spirvLayout(spirvWords(Uint8Array.from(Buffer.from(p.spirv, 'base64')))), 'ps')
const dump = (type: string, base: number, depth: number, pre: string) => {
  const s = buf.structs.get(type); if (!s) return
  const lay = structLayout(s, buf.structs, buf.majors)
  s.members.forEach((m: any, i: number) => {
    console.log(`${'  '.repeat(depth)}${pre}.${m.name} ${m.type}${m.dims ?? ''} @0x${(base + lay.offsets[i]).toString(16)}`)
    if (depth < 3 && buf.structs.get(m.type)) dump(m.type, base + lay.offsets[i], depth + 1, pre + '.' + m.name)
  })
}
for (const name of process.argv.slice(3)) { const b = d.blocks.find((x: any) => x.name === name); console.log('==', name, b?.struct); if (b?.struct) dump(b.struct, 0, 0, name) }
