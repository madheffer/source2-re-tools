# Particle simulation (particles.dll)

Phase 1 of the Particle Editor port: the simulation core and a sprite renderer, read from
particles.dll build 20261124 (`tools/re/binaries/particles_20261124.dll`, MD5
9285afc401e4caff07fb0c6d52c4e3f6). Ghidra: imported into the `hammer` project as
`/particles_20261124.dll` (full auto-analysis, 9,198 functions). Vtables come from RTTI (the
CompleteObjectLocator → `.?AV<class>@@` walk `tools/re/rtti_vtable.py` does). Every address below is
this build. The browser code is `web/src/features/particle-sim/`.

Status words: **read** = ported from the decompile; **partly read** = the main path ported, a side
path not; **open** = not read, the port does something stated instead.

## 1. The collection and its step

CParticleCollection fields used (offsets into the collection):

| offset | field |
| --- | --- |
| +0x18 | the definition (`**(+0x18)` = CParticleSystemDefinition) |
| +0x40..0x50 | current time (×4 for SIMD, +0x50 scalar) |
| +0x54 | previous time |
| +0x5c | endcap start time; flag +0x8c1 bit 6 = in endcap |
| +0x64 | dt of this step; +0x68 dt of the previous step |
| +0x74 / +0x7c | active count / max particles |
| +0x8c | particles created this step |
| +0x2d8 + 8·a | attribute stream a; stride byte at +0x460 + a (0 = a constant shared by all) |
| +0x4c8 + 8·a | the initial-value stream of a; stride at +0x650 + a |
| +0x8a8 | the constant (default) value table, 0x60 bytes per attribute |
| +0x904 | particle id counter |
| +0x910 / +0x914 | random stream counter / seed (§2) |
| +0x918 | per-function random offset (§2) |

**Step** 0x1800474a0 (`param_2` = dt): dt is capped at 10 × m_flMaximumTimeStep (default 0.1; a
missing value reads as 0.1); m_flMaximumSimTime / m_nMinimumFrames clamp it further (not ported).
Then: previous time = time, time += dt, +0x64 = dt; +0x918 = 0; the pre-emission operators
(def+0x10), each with +0x918 += 0x11; **emission** 0x180044630; +0x918 = 0; the **operators**
(def+0x58) over all particles if any; renderers' zero-dt hooks.

**Emission** 0x180044630: for each emitter (def+0x28) that passes the strength check (§4): its emit
(vtable +0x110). The particles it made (count after − before) go to **InitializeNewParticles**
0x18001a850 with the emitter's m_nEmitterIndex: the attributes any initializer needs are first filled
from the constant table (0x18001b760: particle id = (seed + id counter++) & 0xfff, creation time =
the current time, everything else the constant), then each initializer (def+0x40) whose
m_nAssociatedEmitterIndex is −1 or the emitter's index and whose strength check passes runs on them
(vtable +0x120 → +0x110 per block).

**Operators**: each (def+0x58) whose strength check passes, vtable +0x110 with the strength.
Killed particles are collected per operator (0x180053dc0) and removed after it (0x1800372f0); the
port collects them over the step and removes them at its end.

Port (`particle-system.ts`): as above. The constant table is built from the definition's constants
(m_flConstantLifespan, m_flConstantRadius, m_flConstantRotation / RotationSpeed in radians,
m_ConstantColor / 255 with its alpha, m_nConstantSequenceNumber(1), m_ConstantNormal, alpha2 = 1,
force scale = 1) — the table's builder is **open**. +0x918 is reset before the emitters and the
operators and grows by 0x11 per operator and per initializer (seen for the pre-emission loop; for
the other lists **open**). A frame advances by at most 10 maximum steps, in steps of at most one
(the sub-step split is **open**). Removal moves the last particle into a dead slot
(m_bForcePreserveParticleOrder is **open**).

**Init / restart**: collection init 0x180038bc0 sets the seed (§2), the clock to −start offset (0 on
a restart, 0x18003b070), and fills every function's context data: first its seed slots
(`(int)(stream() · −2147483648)` each), then the function's context init (vtable +0x58) and +0xc8.
Restart 0x18003b070 passes the old seed back, so a restart replays the same numbers. Port: the same
seeding order, one seed slot per float input of a function in field order (which input reads
which slot, input +0x88, is **open**). m_nInitialParticles are created at restart through
InitializeNewParticles, and m_flPreSimulationTime is run in maximum steps before the first frame
(both **open**: the code that does this in the engine was not found).

## 2. Random numbers

- One table: 4096 floats at **0x180598f60** (.data, initialised in the file): k/4096 for a
  permutation of k = 0..4095 (stored to 6 decimals). `random-table.ts` carries it verbatim.
- The stream: `T[(seed + counter++) & 0xfff]` (+0x914 seed, +0x910 counter).
- The seed: collection address + Plat_USTime() at creation, or 1 when a global flag
  (`*(DAT_18065ab58+0x58)`) is set, or the seed handed in (0x180038bc0). The preview picks a
  random one per simulation; tests fix it.
- Constant-mode inputs (§3) index the table without advancing it.
- RandomVector indexes `counter + 2·seed` (the seed is added twice, 0x1801422af).

## 3. Float inputs (CParticleFloatInput)

Record offsets: m_nType +0x10, m_nMapType +0x14, m_flLiteralValue +0x18, m_nControlPoint +0x60,
m_nScalarAttribute +0x64, m_flRandomMin/Max +0x74/+0x78, m_bHasRandomSignFlip +0x7c,
m_nRandomSeed +0x80, m_nRandomMode +0x84, (+0x88 the seed slot offset, not schema), m_nInputMode
+0xf8, m_flMultFactor +0xfc, m_flInput0/1 +0x100/+0x104, m_flOutput0/1 +0x108/+0x10c, notched
+0x110..+0x11c, m_nRoundType +0x120, m_nBiasType +0x124, m_flBiasParameter +0x128, m_Curve +0x130,
m_flCompareValue +0x170.

**Setup** 0x18005b350 (evaluator built by 0x1800360d0):
- RANDOM_UNIFORM → map REMAP, input 0..1 → output min..max;
- RANDOM_BIASED → map REMAP_BIASED, same ranges, the input's bias type and parameter;
- else the input's map type: MULT (factor), NOTCHED (sorted range, outside, inside), MIN/MAX/MOD
  (compare value), REMAP / REMAP_BIASED (in0..in1 → out0..out1 via 0x18005b550), DIRECT / ROUND /
  CURVE (map type only).
- 0x18005b550: in range, out range, output clamp = [min(out0,out1), max(out0,out1)]; bias:
  standard and gain: b = clamp((p+1)/2); k = 1/b − 2 inside (0,1), else a constant 0 (b ≤ 0) or 1;
  exponential: exponent 1 − clamp(p) for p ≥ 0, 20 − 19·clamp(p+1) below.

**Evaluate** 0x18005ad30 dispatches on the map type: DIRECT 0x18005c9b0, MULT 0x18005d1d0, REMAP
0x18005da30, REMAP_BIASED 0x18005e4a0, CURVE 0x18005f0d0, NOTCHED 0x18005fb00, ROUND 0x180060390,
MIN 0x180060d60, MAX 0x180061610, MOD 0x180061ec0. Each switches on the type:
- LITERAL: the literal, whatever the map (read in DIRECT, MULT, REMAP).
- COLLECTION_AGE: time − evaluator+0x6c (0 for these evaluators).
- ENDCAP_AGE: time − endcap time while in endcap, else 0.
- CONTROL_POINT_COMPONENT: the CP position component, clamped to 0..3.
- PARTICLE_AGE (0x13): time − creation time. AGE_NORMALIZED (0x14): that / lifetime, 0 when the
  lifetime ≤ 0. PARTICLE_FLOAT (0x15) / INITIAL_FLOAT (0x16): the attribute (initial stream);
  rotation attributes (mask 0x101030: roll, roll speed, yaw, pitch) are read in degrees (×57.295776),
  integer ones (mask 0xf00200004800) truncated. In an initializer 0x16 reads as 0x15 (vtable +0xd0
  returns 2).
- Random (0x18008f560 in DIRECT, 0x1800907f0 in REMAP): VARYING draws `stream()`; CONSTANT reads
  `T[seed + fnSeed[slot] + +0x918 (+ particle id per particle)]`. The sign flip is a second value
  (varying: another draw; constant: the same index + 0x25) and negates when < 0.5, after the remap.
- REMAP: looped input → `in1 · frac(x / in1)`; t = (x − in0)/(in1 − in0) (a zero range gives 1 for
  x ≥ in0, else 0); out = clamp(t · outRange + out0).
- REMAP_BIASED: t capped at 1, then the bias curve 0x18006f180: standard t/((1−t)k+1); gain
  half-and-half of it on 2t / 2−2t; exponential t^e (0 at t ≤ 0, 1 at t ≥ 1, 1 when e ≤ 0).
- MULT: x · factor.

Ported: LITERAL, RANDOM_UNIFORM, RANDOM_BIASED, COLLECTION_AGE, ENDCAP_AGE, CP_COMPONENT,
PARTICLE_AGE(_NORMALIZED), PARTICLE_(INITIAL_)FLOAT with DIRECT, MULT, REMAP, REMAP_BIASED. **Open**:
the other types (named values, noise, camera, detail level, snapshot, speed, number …) and the CURVE,
NOTCHED, ROUND, MIN, MAX, MOD maps — such an input gives its literal. m_nRandomSeed ≥ 0 is **open**.

**Vector inputs**: only PVEC_TYPE_LITERAL (m_vLiteralValue) and PVEC_TYPE_LITERAL_COLOR
(m_LiteralColor / 255, the renderers' colour scale default) are ported; the vector evaluator
(0x1800bfa20 / 0x1800bf810) is **open**.

A plain number in a document where an input is expected is a literal (`m_fDrag = 0.013`), a plain
array a literal vector (`m_Gravity = [0, 0, 25]`), as compiled game files write them.

## 4. Function strength and time

CParticleFunction fields: m_flOpStrength +0x8, m_nOpEndCapState +0x180, m_nToolsState +0x184, fades
+0x188..+0x194, oscillate +0x198, normalize +0x19c, time offset +0x1a0..+0x1a8, time scale seed
+0x1ac and range +0x1b0/+0x1b4, m_bDisableOperator +0x1ba.

**Check** 0x18003f7c0, before every function: not disabled; m_nToolsState: −1 always, otherwise
skipped when `(state == TOOLS_ONLY) != in tools` (0x180380b20) — so GAME_ONLY functions do not run in
PET; vtable +0x90 (base 0x1800a0240); endcap state −1, or ENDCAP_ON only in the endcap and
ENDCAP_OFF only out of it; strength = m_flOpStrength (collection evaluation); for a positive
strength the fade window on the operator time t: 0 before startIn, 0 after endOut (> 0);
endIn' = max(endIn, startIn), startOut' = max(startOut, endIn'), endOut' = max(endOut, startOut');
f = (t − startIn)/(endIn' − startIn) inside the fade-in, min'd with (t − endOut')/(startOut' −
endOut') inside the fade-out; strength · f. The function runs if the result is > 0.

**Operator time** 0x18003f680: max(0, time − +0x60); normalize-to-stop with ENDCAP_ON subtracts the
endcap time; a time offset seed adds `min + (max−min)·T[seed + offsetSeed]`; a time scale seed
divides the time after startIn by `max(1e-4, min + (max−min)·T[seed + scaleSeed])`; an oscillate
period returns `fmod(time / period, 1)`. All **read** and ported.

## 5. Emitters

**C_OP_ContinuousEmitter** (vtable 0x1804e6cd0; m_flEmissionDuration +0x1e8, m_flStartTime +0x360,
m_flEmitRate +0x4d8, m_flEmissionScale +0x650, m_flScalePerParentParticle +0x654,
m_bInitFromKilledParentParticles +0x658, m_nLimitPerUpdate +0x670, force first/last +0x674/+0x675):
- post-load 0x180104b70: 0x1803849d0 on the emit rate → +0x676 "settles", +0x678 its time, +0x677 =
  not (settles at ≤ 0).
- context init 0x180104de0: accumulator (double) 0, emitted 0, start −1, start offset 0, duration 0,
  active 1, force-once 0.
- emit 0x180106c40: duration = eval(duration) (stored); if not +0x677 it becomes +0x678 (when 0) or
  min with it; start = offset + eval(start time); nothing before the start. rate = max(0, strength ·
  eval(rate)), × per-parent scale (× parent count) or × emission scale × (instances + 1). While
  active or forced, when (duration = 0 or time − dt ≤ start + duration), not past the operator's
  fade-out end (without oscillation), and (not settled, or before the settle time, or still
  positive): window [max(prev time, start), min(time, start + duration)] (clamped only when the
  duration is set or the rate ends), span = min(window, dt); accumulator += max(0, rate · span);
  n = floor(acc + 0.001) − emitted; force-first gives ≥ 1 on the first update, force-once ≥ 1 once;
  m_nLimitPerUpdate caps; emitted += n (before the max-particles cap); n capped by free room;
  creation times `min(end, begin + span/n · (i+1))`.
- start 0x180104d90 (active = 1, calls +0x130 = 0x1801058f0, which simulates up to 4 s of catch-up
  when the start lies in the past — **open**), stop 0x180104d50 (force-last sets force-once; active
  = 0), may-create-more 0x180106ae0.
- **Partly read**: the parent / killed-parent paths, the snapshot CP and the catch-up are open.

**C_OP_InstantaneousEmitter** (vtable 0x1804e6990; m_nParticlesToEmit +0x1e8, m_flStartTime +0x360,
m_flInitFromKilledParentParticles +0x4d8, m_nMaxEmittedPerFrame +0x658, snapshot +0x65c/+0x660):
- post-load 0x180102c90: max per frame < 0 → min(20000 (100000 with a flag), max particles).
- context init 0x180103660: remaining 0, computed 0, start −1, offset 0, active 1.
- 0x180103820: start = offset + eval(start time); once time ≥ start: remaining = (int)(parent scale ·
  eval(count)).
- emit 0x180104690: nothing before the start or with nothing left; take min(remaining, per frame);
  n = min((int)(take · strength), room); all created at the **start time**.
- stop 0x180102e40: active = 0; at time 0 a count starting at 0 still emits once.
- **Partly read**: killed-parent emission and snapshot are open.

## 6. Initializers

| class | address | behaviour (read) |
| --- | --- | --- |
| C_INIT_RandomLifeTime | 0x180141ee0 → 0x1801233b0 | lifetime = min' + (max' − min')·r^exp, r = stream(), min/max × strength |
| C_INIT_RandomRadius | 0x180142c10 → 0x1801233b0 | the same on the radius |
| C_INIT_RandomColor | 0x180143c30, post-load 0x1801437d0 | colours / 255; one r = stream(); rgb = min + (max − min)·r; alpha untouched. The tint path (m_flTintPerc ≠ 0, 0x180143890 / 0x180143510) is **open** |
| C_INIT_InitFloat | 0x18016dc10, post-load 0x18016db10 | v = m_InputValue, w = m_InputStrength (per particle); k = π/180 for rotation outputs unless scaling; replace `cur + (v·k − cur)·w`, scale `cur + (v·cur·k − cur)·w`, add `cur + v·k·w`, ramp `cur + v·dt·k·w` |
| C_INIT_RandomVector | 0x1801420a0 | per axis `min + (max−min)·T[counter + 2·seed + i]`, counter += 3. m_bDistributeEvenly (Halton bases 5, 3, …) **open** |
| C_INIT_CreateWithinSphereTransform | 0x18012ffe0, speed 0x1800a0390 | below |

CreateWithinSphereTransform, per particle: u = seed + counter; z = 2(T[u]·0.9999 + 0.0001) − 1,
φ = (T[u+1]·0.9999 + 0.0001)·2π, f = (T[u+2]·0.9999 + 0.0001)^(1/3) (constant 0x180534180);
counter += 3; direction (√(1−z²)cos φ, √(1−z²)sin φ, z)·f, components with a non-zero
m_vecDistanceBiasAbs made absolute, × m_vecDistanceBias, normalised; distance = rMin + (rMax − rMin)·f;
position = CP + direction·distance. Velocity: speed = sMin + (sMax − sMin)·stream()^m_fSpeedRandExp,
local speed per axis `lerp(min, max, T[counter + i])` (counter += 3) along the CP axes; with
m_nFieldVelocity = PREV_XYZ, prev = position − (direction·speed + local)·(previous dt). **Open**: the
CP orientation and its previous-to-current interpolation (the preview has fixed CPs without
orientation), m_bLocalCoords' rotation.

## 7. Operators

| class | address | behaviour (read) |
| --- | --- | --- |
| C_OP_BasicMovement | 0x1801c09c0 | gravity (vec input), drag d = clamp(eval, 0, 0.9999999); f = (dt / previous dt)·exp(ln(1−d)/(1/30)·dt); new = cur + (cur − prev)·f + forceScale·dt²·(gravity + forces); prev = cur (the stream pointers swap). Force generators and constraints (def+0x70 / +0x88, passes m_nMaxConstraintPasses) are **open**, as is m_bUseNewCode (0x1801c29d0) |
| C_OP_Decay | 0x1801d0d90 | kill when lifetime ≤ 0 or lifetime ≤ age. m_bRopeDecay **open** |
| C_OP_FadeAndKill | 0x1801c3460 | t = age / life (rcpps); kill when life < age; fade in on [startIn, endIn): smoothstep(f)·(a0 − a0·startAlpha) + a0·startAlpha; fade out on [startOut, endOut): a0 + smoothstep(f)·(a0·endAlpha − a0); a0 = initial alpha; strength < 1 blends with the current alpha |
| C_OP_AlphaDecay | 0x1801d3150 | kill when alpha · alpha2 ≤ min + FLT_EPSILON |
| C_OP_RadiusDecay | 0x1801d33c0 | kill when radius ≤ min |
| C_OP_VelocityDecay | 0x1801d2e70 | kill when \|pos − prev\|² · (1/dt) ≤ min² (1/dt, not 1/dt², as written) |
| C_OP_InterpolateRadius | 0x1801d6fa0, post-load 0x1801d6eb0 | t = age/life; inside [start, end + dt/life] (end becomes start + dt/life when the span is under a step): x = (t − start)/(end − start) biased (k = 1/bias − 2; bias 0 reads 0.5; ≤ 0 / ≥ 1 constant), scale = clamp(lerp(startScale, endScale, x)), radius = scale · initial radius. m_bEaseInAndOut **open** (runs the biased path) |
| C_OP_ColorInterpolate | 0x1801d74e0, post-load 0x1801d7480 | for life > 0: t = clamp((age/life − start)/(end − start)), eased with smoothstep when m_bEaseInOut (default on); colour = lerp(initial, fade / 255, t); strength < 1 → colour·s + initial·(1 − s) |

## 8. Renderer (C_OP_RenderSprites)

Vtable 0x18052f018 (render 0x1802c23a0 …): **not read**. The preview draws each particle as a
camera-facing quad of half-size radius · m_flRadiusScale, rolled by the roll attribute
· m_flRollScale, coloured colour · m_vecColorScale, alpha · m_flAlphaScale; additive for the
ADD-family m_nOutputBlendMode values (ADD, BLEND_ADD, HALF_BLEND_ADD, NEG_HALF_BLEND_ADD), alpha
blended otherwise. The texture (m_vecTexturesInput) is not loaded: a soft round disc stands in.
Orientation types, min/max size and fade sizes, animation, lighting, feathering and the shader are
**open**. A later pass can load the first texture through thumbsrv's
`GET /texture?path=….vtex&mip=N`.

## 9. Browser mapping

| file | from |
| --- | --- |
| `random-table.ts`, `random-stream.ts` | §2 |
| `kv-read.ts` | effective values: class defaults (PARTICLES.md §2.4) under the document |
| `float-input.ts`, `vec-input.ts` | §3 |
| `op-strength.ts` | §4 |
| `particle-store.ts` | the attribute streams (§1; names from the table at 0x1804d79f0) |
| `sim-function.ts`, `function-registry.ts` | function instances, seeds, the ported classes |
| `particle-system.ts` | §1 (ParticleSystemSim: restart, stop, step, advance, stats) |
| `emitters.ts`, `initializers.ts`, `operators.ts` | §5–7 |
| `sprite-batch.ts`, `sprite-mesh.ts`, `components/ParticleSimScene.tsx` | §8 |

"Allocated" in the stats is the peak particle count since the restart (what the engine counts as
allocated is **open**). Stop Sim stops the emitters and lets the particles live out; Stop Sim With
Endcap also enters the endcap state (ENDCAP_ON functions start, ENDCAP_OFF stop). What PET's Stop
Sim does beyond stopping emission is **open**.

## 10. Open

- The constant table builder (+0x8a8), the input → seed slot assignment (+0x88), +0x918 outside
  the pre-emission list, sub-stepping, pre-simulation and initial particles (§1).
- Float input types and maps not listed in §3; the vector evaluator.
- Continuous emitter catch-up (0x1801058f0), parent / snapshot / killed-parent emission (§5).
- RandomColor tint, RandomVector even distribution, sphere CP orientation (§6).
- Force generators, constraints, BasicMovement's new code path, InterpolateRadius ease, Decay rope (§7).
- The sprite renderer and textures (§8); every other function class (the preview lists the ones it
  skips).
