// sp_math_server.mjs -- answers sp_world.py's tier0 libm calls with the repo's ports (one line per call:
// "<name> <hex float bits>..." -> "<hex float bits>"; "!<reason>" when there is no port for the input).
//   sinf / cosf / tanf: crt-nan-exact.ts (mesh-import/crt-sincosf.ts, crt-tanf.ts: tier0's FMA3 path);
//   atan2f crt-atan2f.ts, asinf crt-asinf.ts, acosf crt-acosf.ts, atanf crt-atanf.ts, expf / exp2f / log2f / log10f /
//   roundf / sinhf / coshf / tanhf / fmodf libm/*, logf vLogf, powf crtPowf.
// A NaN argument to a function whose port does not carry tier0's NaN bits is refused (no guessed bits).
import { createInterface } from 'node:readline'

const W = new URL('../../../web/src/lib/', import.meta.url)
const m = async (p) => import(new URL(p, W).href)
const nan = await m('smartprops/expr/libm/crt-nan-exact.ts')
const { crtAtan2f } = await m('mesh-import/crt-atan2f.ts')
const { crtAsinf } = await m('mesh-import/crt-asinf.ts')
const { crtAcosf } = await m('uv-unwrap/crt-acosf.ts')
const { crtPowf } = await m('mesh-import/crt-powf.ts')
const { crtAtanf } = await m('smartprops/expr/libm/crt-atanf.ts')
const { crtExpf } = await m('smartprops/expr/libm/crt-expf.ts')
const { crtExp2f } = await m('smartprops/expr/libm/crt-exp2f.ts')
const { crtLog2f } = await m('smartprops/expr/libm/crt-log2f.ts')
const { crtLog10f } = await m('smartprops/expr/libm/crt-log10f.ts')
const { crtRoundf } = await m('smartprops/expr/libm/crt-roundf.ts')
const { crtSinhf, crtCoshf } = await m('smartprops/expr/libm/crt-sinhf-coshf.ts')
const { crtTanhf } = await m('smartprops/expr/libm/crt-tanhf.ts')
const { crtFmodf } = await m('smartprops/expr/libm/crt-fmodf.ts')

const nanExact = { sinf: nan.vSinf, cosf: nan.vCosf, tanf: nan.vTanf, logf: nan.vLogf }
const plain = {
  atan2f: crtAtan2f, asinf: crtAsinf, acosf: crtAcosf, powf: crtPowf, atanf: crtAtanf, expf: crtExpf, exp2f: crtExp2f,
  log2f: crtLog2f, log10f: crtLog10f, roundf: crtRoundf, sinhf: crtSinhf, coshf: crtCoshf, tanhf: crtTanhf, fmodf: crtFmodf,
}
const buf = new DataView(new ArrayBuffer(4))
const fromBits = (h) => { buf.setUint32(0, parseInt(h, 16)); return buf.getFloat32(0) }
const toBits = (x) => { buf.setFloat32(0, x); return buf.getUint32(0).toString(16).padStart(8, '0') }

for await (const line of createInterface({ input: process.stdin })) {
  const [name, ...hs] = line.trim().split(' ')
  const xs = hs.map(fromBits)
  let out
  if (nanExact[name]) out = toBits(nanExact[name](...xs))
  else if (plain[name]) out = xs.some(Number.isNaN) ? '!nan argument' : toBits(plain[name](...xs))
  else out = '!no port for ' + name
  process.stdout.write(out + '\n')
}
