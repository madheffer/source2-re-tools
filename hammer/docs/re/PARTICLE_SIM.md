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
PARTICLE_AGE(_NORMALIZED), PARTICLE_(INITIAL_)FLOAT, PARTICLE_NOISE (float-noise.ts, PARTICLES.md §6) with DIRECT,
MULT, REMAP, REMAP_BIASED. **Open**: the other types (named values, camera, detail level, snapshot, speed, number …) and the CURVE,
NOTCHED, ROUND, MIN, MAX, MOD maps — such an input gives its literal. m_nRandomSeed ≥ 0 is **open**.

**Vector inputs** (`vec-input.ts`, `vec-input-eval.ts` evalVecAt; 2026-12-19, particles 20261124): the build
0x1800bfa20 and the 4-lane fill 0x1800bf090 are read and ported for LITERAL, LITERAL_COLOR (bytes · 0.003921569, a
mulss, not / 255), PARTICLE_VECTOR / PARTICLE_INITIAL_VECTOR (attribute +0x6c · scale +0x70; an initializer reads the
current value: vf 0xd0 = 2 turns 4 into 3; a collection input gives 0 for types 3–6), PARTICLE_VELOCITY ((XYZ −
PREV_XYZ) · (scale · 1/dt)), CP_VALUE, CP_RELATIVE_POSITION (FUN_18036ab70), CP_RELATIVE_DIR (0x18035eb90),
FLOAT_COMPONENTS, FLOAT_INTERP_CLAMPED / _OPEN and CP_DELTA. Constructor defaults FUN_18038d030: attribute 6,
scales (1,1,1), relative dir (1,0,0), interp input1 1, output1 (1,1,1), colour (0,0,0,255).
Also ported (2026-12-19, `vec-input-random.ts`):
- NAMED_VALUE [D 2026-12-19, corrected]: every definition builds its named-value table at load (FUN_1800ab1f0 from
  0x1800ab590, enabled or not; the earlier note that a reference keeps −1 unless m_bEnableNamedValues is set was wrong):
  m_NamedValueLocals first (not PVAL_VOID, first of a name kept), then each function's inputs (lists +0x10 pre-emission …
  +0xa0 renderers; per function m_flOpStrength then the input fields by offset, top-level, 0x1800ee420 …): a named
  reference takes the name's entry or adds one of its own type (FUN_180381400: float → PVAL_FLOAT, vec → PVAL_VEC3,
  transform → PVAL_TRANSFORM, model → PVAL_PARTICLE_EHANDLE / PVAL_RESOURCE). The collection's stores hold each type's
  default (FUN_18039b390). Hammer never writes one: no SetNamedValue (collection vf 0x450) in its particle path, and
  its binding resolver (CParticleCollectionBindingInstance 0x18125eee0, installed by 0x181256a90 only for an enabled
  system with a domain, def vf 0x108) has an empty object list, so the bound-value pass FUN_180051230 sets nothing.
  Reads convert the default (FUN_180382f20, Pulse table FUN_180399e20): a vector is (0, 0, 0), a float 0 then its map
  (0x18005c9b0 … case 1), a transform the identity from VEC3 / TRANSFORM / PARTICLE_EHANDLE entries (Hammer's query vf
  0 0x1807f3570 = identity) and all zeros from any other (0x1800baf3a). Port: `named-values.ts`.
- PARTICLE_GRAVITY: the query's vf 0x268 · attribute scale; Hammer's query 0x1807f3360 gives (0, 0, −800) per lane
  (`SimHost.gravity`, the map host passes `MAP_GRAVITY`; a host with no query keeps the literal);
- RANDOM_UNIFORM / _OFFSET / CP_RELATIVE_RANDOM_DIR: FUN_18038dab0 (1.1920929e-07 < (dy² + dx²) + dz² of min − max)
  gates the draw FUN_1800c1c10: lane l row k = T[(seed + counter + 4k + l) & 0xfff] · (max − min) + min, lane offsets
  0x1805ea4c0 = (0, 1, 2, 3) (copied from 0x180534540 by 0x180008fd0), counter += 12 per block; bit-exact over 300
  cases (`tools/re/particles/vec_random_emu.py`). _OFFSET adds attribute +0x6c · scale +0x70; RANDOM_DIR rotates by the
  CP's frame at the block's lane-0 creation time (FUN_1800c1e10: position as `cpAt`, the saved previous axes when the
  time is exactly now − dt, saved per step like the positions, FUN_180043ed0 +0x3c / +0x48 / +0x54);
- FLOAT_INTERP_GRADIENT: 0x1800c2010 at the unclamped t: FUN_180371d70 (binary search over the stops in stored order;
  stops < 1e-05f apart take the lower; none = white) and FUN_180372510 (per byte (int)((float)(c1 − c0) · u + c0)),
  bytes · 0.003921569.
- CLOSEST_CAMERA_POSITION (18) [D 2026-12-19, bit-exact]: the read (0x1800bfa20 case 0x12) sets the root's
  +0x8c2 |= 2 and gives m_vCPRelativePosition (+0x90) turned by the root's quaternion +0x8e0, · scale +0x8dc, + position
  +0x8d0 (init 0x1800379a0: origin, 1, identity 0x1805347c0). The write: CParticleObjectDesc::OnPreRender 0x18001ca80
  → FUN_180042370 per view, for a root with +0x8c2 & 2: the view camera (view +0x10, CFrustum +0x0) clamped into the
  scene object's box (GetBounds vf 0xf0 0x1800d5750), d = √((dy² + dz²) + dx²); when +0x8c8 < 0 or d < +0x8c8 it keeps
  d and TransformFromBasis 0x18035fb70(view +0x194, +0x1a0, +0x1ac, origin) → decomposition 0x18035d4d0 → quaternion
  0x1803602a0, scale = the largest |column length|. +0x8c8 = −1 before every step's renderer pass (0x1800474a0). The
  view's three axes are CFrustum +0x184 / +0x190 / +0x19c (0x1804a7b8b): the normalized (0x180053800) columns 2, 0, 1 of
  the inverted world → view matrix (back, right, up), as a three.js camera's matrixWorld columns. The box is the root
  scene object's, set at the end of each frame by FUN_18004a500 from the collection bounds FUN_18004a190 /
  FUN_18004a800 (`system-bounds.ts`: blocks + tail, trail ends from C_OP_RenderTrails' post-load 0x1802d17d0 → def
  +0x3ac / +0x3b0, m_BoundingBoxMin / Max, children merged; SetBounds 0x1800d5410 rounds to whole units, m_bInfiniteBounds
  / m_bScreenSpaceEffect → SetInfinite 0x1800d52f0 ±FLT_MAX; before either, GetBounds gives FLT_MAX corners). Unicorn:
  `tools/re/particles/bounds_camera_emu.py` (300 collections, 300 views). Port: `camera-input.ts`, `system-bounds.ts`;
  every view drawing the effect calls `ParticleSystemGroup.viewDrawn` (map views, PET preview). The rule that the
  post-load vf 0x30 runs over every renderer of the definition is how the other post-loads are ported (its caller was
  not traced). Callers that have no particle still use evalVec (the literal).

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
| C_OP_BasicMovement | 0x1801c09c0 | gravity (vec input), drag d = clamp(eval, 0, 0.9999999); f = (dt / previous dt)·exp(ln(1−d)/(1/30)·dt); new = cur + (cur − prev)·f + forceScale·dt²·(gravity + forces); prev = cur (the stream pointers swap). The force generators (def+0x70) add into a per-particle acceleration buffer that starts at the gravity (§11.6; the order from ZE Browser's read of 0x1801c0ba0). Constraints (def+0x88, passes m_nMaxConstraintPasses): the pass loop, RopeSpring, ConstrainLineLength, ShapeMatching, ConstrainDistance, ConstrainDistanceToUserSpecifiedPath and SpringToVector are ported (MAP_PARTICLES_ANIMATION.md §11.3, with the seven still to port); m_bUseNewCode (0x1801c29d0) is open |
| C_OP_Decay | 0x1801d0d90 | kill when lifetime ≤ 0 or lifetime ≤ age. m_bRopeDecay **open** |
| C_OP_FadeAndKill | 0x1801c3460 | t = age / life (rcpps); kill when life < age; fade in on [startIn, endIn): smoothstep(f)·(a0 − a0·startAlpha) + a0·startAlpha; fade out on [startOut, endOut): a0 + smoothstep(f)·(a0·endAlpha − a0); a0 = initial alpha; strength < 1 blends with the current alpha |
| C_OP_AlphaDecay | 0x1801d3150 | kill when alpha · alpha2 ≤ min + FLT_EPSILON |
| C_OP_RadiusDecay | 0x1801d33c0 | kill when radius ≤ min |
| C_OP_VelocityDecay | 0x1801d2e70 | kill when \|pos − prev\|² · (1/dt) ≤ min² (1/dt, not 1/dt², as written) |
| C_OP_InterpolateRadius | 0x1801d6fa0, post-load 0x1801d6eb0 | t = age/life; inside [start, end + dt/life] (end becomes start + dt/life when the span is under a step): x = (t − start)/(end − start) biased (k = 1/bias − 2; bias 0 reads 0.5; ≤ 0 / ≥ 1 constant), scale = clamp(lerp(startScale, endScale, x)), radius = scale · initial radius. m_bEaseInAndOut **open** (runs the biased path) |
| C_OP_ColorInterpolate | 0x1801d74e0, post-load 0x1801d7480 | for life > 0: t = clamp((age/life − start)/(end − start)), eased with smoothstep when m_bEaseInOut (default on); colour = lerp(initial, fade / 255, t); strength < 1 → colour·s + initial·(1 − s) |

## 8. Renderer (C_OP_RenderSprites)

Read: docs/re/PARTICLE_RENDER.md. The draw is CS2's own spritecard programs fed the vertex streams and control
buffers particles.dll builds (slot 37 0x1802ceb40, 0x1802c7510, 0x1802c31c0, 0x1802c9f20), with the sheet atlas
rendersystemdx11 keeps; `web/src/features/particle-render/`.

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
| `preemission.ts`, `initializers-place.ts`, `initializers-attrs.ts`, `operators-scalar.ts`, `operators-fade.ts`, `operators-motion.ts`, `sim-helpers.ts` | §11.1–11.6 |
| `system-group.ts` | §11.7 (ParticleSystemGroup: a system and its children) |
| `components/ParticleSimScene.tsx` | runs the group, draws each renderer through `features/particle-render/sprite-renderer.ts` (§8) |

"Allocated" in the stats is the peak particle count since the restart (what the engine counts as
allocated is **open**). Stop Sim stops the emitters and lets the particles live out; Stop Sim With
Endcap also enters the endcap state (ENDCAP_ON functions start, ENDCAP_OFF stop). What PET's Stop
Sim does beyond stopping emission is **open**.

## 10. Open

- The constant table builder (+0x8a8), the input → seed slot assignment (+0x88), +0x918 outside
  the pre-emission list, sub-stepping, pre-simulation and initial particles (§1).
- Float input types and maps not listed in §3; the vector input types listed open in §3.
- Continuous emitter catch-up (0x1801058f0), parent / snapshot / killed-parent emission (§5).
- RandomColor tint, RandomVector even distribution, sphere CP orientation (§6).
- Constraints, BasicMovement's new code path, InterpolateRadius ease, Decay rope (§7).
- Everything in §11: ported from ZE Browser's reverse of an older particles.dll, not re-read against 20261124.
- Every function class other than those above and C_OP_RenderSprites (§8) (the preview lists the ones it
  skips).

## 11. Functions ported from ZE Browser

The classes below were ported from ZE Browser (`D:\ze browser\web\src\fx\particles\functions`), whose notes read
them from an older particles.dll (its "RE" entries) or cross-check them against VRF (its "VRF" entries). **None is
re-read against build 20261124 yet [O]**; the addresses in ZE Browser's comments are that older build. They were
chosen by a census of the game's 2,676 particle systems (`particles/**/*.vpcf` through thumbsrv's GET /particle):
the most-used classes the simulation skipped. With them the simulation runs every function of 681 system trees
(with children) where it ran 192 single files before; 1,888 trees draw sprites in their first two seconds. With
the trail and light renderers (PARTICLE_RENDER.md §8, §9) that is 804 trees and 2,185. The largest gaps left are
C_OP_RenderRopes (272 trees), C_OP_WorldTraceConstraint (213), C_INIT_PositionWarp (209), C_OP_SetVec (199),
C_INIT_CreateSequentialPathV2 (198) and C_INIT_InitFromCPSnapshot (184).

The preview's control points never move and have no orientation, so local space is world space and
C_OP_PositionLock has nothing to carry.

### 11.1 Emission and pre-emission

| class | ZE source | behaviour |
| --- | --- | --- |
| C_OP_MaintainEmitter | ported_children.js | after m_flStartTime and inside m_flEmissionDuration, emits up to m_nParticlesToMaintain × m_flScale × strength minus the live count; a positive m_flEmissionRate meters it per second |
| C_OP_SetSingleControlPointPosition | preemission.js | CP m_nCP1 = the transform's point + m_vecCP1Pos (once with m_bSetOnce); children share the parent's points |
| C_OP_StopAfterCPDuration | ported_children.js | past m_flDuration the system stops (endcap with m_bPlayEndCap); m_bDestroyImmediately kills every particle |

Pre-emission operators run before the emitters each step, +0x918 growing by 0x11 per function (§1).

### 11.2 Placement and velocity initializers

| class | ZE source | behaviour |
| --- | --- | --- |
| C_INIT_CreateWithinBox | initializers.js (RE) | position = CP + per axis min + (max − min)·T[counter + 2·seed + k], counter += 3; prev = position. m_bDistributeEvenly (Halton) **open** |
| C_INIT_RingWave | initializers.js (RE) | a ring of m_flInitialRadius at an even or random angle, rotated by pitch / yaw / roll, plus a point in a ball of m_flThickness; prev = position − outward·speed·previous dt (z kept with m_bXYVelocityOnly) |
| C_INIT_PositionOffset | initializers.js (VRF) | position and prev += min + (max − min)·stream() per axis, × radius with m_bProportional |
| C_INIT_VelocityRandom | ported_forces.js (RE) | velocity = the box rule over the local speed range + a random direction × lerp(speed min, max); prev −= velocity × previous dt (unless m_bIgnoreDT) |
| C_INIT_InitialVelocityNoise | ported_forces.js | **stand-in**: a smooth trigonometric noise of position and time remapped to the output range; the game's simplex noise is **open** |

### 11.3 Attribute initializers

| class | ZE source | behaviour |
| --- | --- | --- |
| C_INIT_RandomSequence | initializers.js (VRF) | a weighted list (random or linear), a shuffled / linear deck of min..max, or a uniform pick in min..max |
| C_INIT_RandomSecondSequence | ported_motion.js (RE) | sequence 1 = trunc((max − min + 1)·stream()) + min |
| C_INIT_RandomYawFlip | ported_motion.js (RE) | with probability m_flPercent, yaw = (yaw mod π) + π |
| C_INIT_InitVec | initializers.js (VRF) | the vector input through the set method, normalised with m_bNormalizedOutput, also into prev with m_bWritePreviousPosition |
| C_INIT_InitFloatCollection | — | the collection input into the output field of every new particle |
| C_INIT_InheritFromParentParticles | ported_parents.js (RE) | the field of parent particle (i · m_nIncrement) mod count (or a random one) × m_flScale |
| C_INIT_GlobalScale | ported_remap.js (RE) | radius, offset from the CP and velocity × m_flScale (each switchable) |

### 11.4 Scalar operators

| class | ZE source | behaviour |
| --- | --- | --- |
| C_OP_SetFloat | operators.js (RE) | the set method over the input, lerped by m_Lerp, clamped to the field's range (alpha 0..1, radius ≥ 0), strength-blended |
| C_OP_OscillateScalar | operators.js (VRF) | field += sin(π·phase)·rate·strength·dt inside a per-particle window; rate, frequency and window from constant draws 1, 0, 11, 12 |
| C_OP_RampScalarLinear | ported_ui.js (RE) | field += a constant-draw rate × strength × dt inside the window |
| C_OP_RampScalarLinearSimple | ported_motion.js (RE) | field += m_Rate × strength × dt while start ≤ age/life < end |
| C_OP_ClampScalar | ported_motion.js (RE) | clamp to the two inputs, strength-blended |
| C_OP_LerpScalar | ported_ui.js (RE) | initial → m_flOutput over [start, end] of the normalised age |
| C_OP_Spin / C_OP_SpinUpdate | ported_motion.js (RE) | roll += \|2·rate\|·π·dt (2π × the rate in radians: Source's FIXME, kept), slowing over m_fSpinRateStopTime · life to the minimum; SpinUpdate adds roll speed × min(dt, age) |

### 11.5 Fades and the endcap

| class | ZE source | behaviour |
| --- | --- | --- |
| C_OP_FadeIn | operators.js (VRF) | alpha = smoothstep(0, fade time, age or normalised age) × initial alpha; the fade time from constant draw 0 between min and max ^ exp |
| C_OP_FadeOut | operators.js (VRF) | alpha = (1 − u) × initial in the last fade time, u eased with m_bEaseInAndOut. m_flFadeBias **open** |
| C_OP_FadeInSimple / C_OP_FadeOutSimple | operators.js (VRF) | linear over m_flFadeInTime / the last m_flFadeOutTime of the normalised age |
| C_OP_EndCapTimedDecay | operators.js (VRF) | in the endcap, everything dies after m_flDecayTime |
| C_OP_EndCapDecay | ported_motion.js (RE) | in the endcap, a particle dies when life ≤ endcap age − endcap start (as read) |
| C_OP_LerpEndCapScalar | ported_motion.js (RE) | from the endcap's start, the field moves from its value then to m_flOutput over m_flLerpTime |

### 11.6 Movement and forces

| class | ZE source | behaviour |
| --- | --- | --- |
| C_OP_OscillateVector | operators.js (VRF) | per axis as OscillateScalar (draws 3/8, 7/12, 9/15), × the rate-scale input; m_bOffset also moves prev |
| C_OP_MaxVelocity | ported_forces.js (RE) | the step pos − prev clamped to [min, max] × dt (a zero step with a minimum gets a random direction) |
| C_OP_PositionLock | operators.js (RE) | no-op: the preview's points never move |
| C_OP_RandomForce (force) | ported_forces.js (RE) | acc += lerp(min, max, r) per axis, r from a thread-local generator (Math.random here), × strength |
| C_OP_TwistAroundAxis (force) | ported_motion.js (RE) | acc += normalise(the radial part) × axis × m_fForceAmount × strength |
| C_OP_AttractToControlPoint (force) | ported_forces.js (RE) | acc −= offset × amount / dist × dist^−falloff × component scale × strength (the game quantises the falloff to quarters) |

### 11.7 Child systems

`system-group.ts` loads m_Children (m_ChildRef resource paths, read from the game through the same GET /particle
cache; a child that names an ancestor, nests past 16 or makes more than 64 systems is cut, an m_bDisableChild one
skipped) and steps the tree parent first, depth first. A child waits out m_flDelay on its parent's clock; an
m_bEndCap child runs only while its parent is in the endcap (ZE Browser's VRF cross-check, **open** against the
binary). Each child is its own collection with its own seed and shares the parent's control points.

### 11.8 Asset browser previews (ours)

Not a reverse: the asset browser's particle thumbnails and its Preview dock run the group above and draw it through
the tool-scene pipeline PET's preview uses (`features/toolscene-post/tool-scene-pipeline.ts`).

- **Framing** (`features/particles/asset-preview-frame.ts`, ported from assetpreview.dll): a thumbnail steps to
  FUN_180025500's moment (the middle of the live-count peak over 0.1 s steps, or 0.01 s steps when the peak is at the
  start) and frames CToolSceneParticleSystem's bounds (FUN_1806c6bf0) with FUN_1806da5a0 at fov 30; the Preview dock
  auto-frames as PET's widget does (`AssetPreviewCamera.tsx`) and loops once the system is finished.
- **Thumbnails** are 160 px WebP (quality 0.7, about 1 KB; `particle-thumb-format.ts`, versioned). They come from, in
  order: the pre-rendered set `public/game/particle_thumbs` and its manifest (`npm run particle-thumbs`, which drives
  a headless Edge / Chrome page of the dev server through the same renderer); the browser's Cache Storage of ones it
  drew before; the thumbnail worker (`particle-thumb-worker.ts` → `particle-thumbnail-render.ts`, OffscreenCanvas).
- **Stalls.** The GPU's first compile of a translated spritecard program takes 3–10 s (translation itself ~30 ms).
  A draw that has to compile waits inside the GPU process every tab shares, so even from a worker the page stops
  presenting frames (measured: 5 s gaps). Every draw is therefore preceded by `compileAsync`
  (KHR_parallel_shader_compile): the worker's, and the live views', whose renderers show once compiled.
- **Preview dock** (`components/ParticleAssetPreview.tsx`): live and orbitable over PET's default ground, the tool-scene
  grid (**[D 2026-12-23]**: assetpreview's widget shows its CToolSceneGrid, +0x2960, when +0x2969 is set and +0x2968 is not;
  the dock 0x180021430 copies its +0x5a, 1 from its ctor, into +0x2969 (0x1806d8800), and 0x180021be0 sets +0x2968
  (0x1806d8770) only for a type 0x18001b230 clears the out-flag for, a vmat, not a vpcf); it restarts as soon as the collection is finished (0x1806c7e00:
  loop +0xe0 = 1, delay +0x14c = −1).
- Valve's asset browser shows the thumbnail its compile step renders (how that renderer frames and times its shot is
  **open**); the install's `tools_thumbnail_cache.sqlite3` holds no particle thumbnails.
- **Why a system draws nothing** (census of the 2,676 systems, 2026-12-01): 1,399 draw fully and 466 draw with some
  renderers missing; 269 use only C_OP_RenderTrails, 118 only C_OP_RenderRopes, 67 only C_OP_RenderModels, 26 only
  C_OP_RenderProjected, 22 only C_OP_RenderStandardLight (plus smaller mixes); 186 have sprites but no particle in
  the first 2.5 s (most read their emission count from a control point the game sets, e.g.
  PF_TYPE_CONTROL_POINT_COMPONENT on CP1, which is 0 in a bare preview; others need C_OP_NoiseEmitter, snapshots or
  PF_TYPE_PARTICLE_DETAIL_LEVEL); 70 have no renderer at all.

### 11.9 Preview control points and sequential paths

- **Preview control points** **[D 2026-12-23]** (`particles/tree-cp-usage.ts assetPreviewCps`; the asset browser's preview and
  the thumbnails): assetpreview.dll 0x1806c7220 sets each point of the definition's usage table (vf 0x30, particles
  0x1800aad90) that the collection uses (vf 0xe8 0x180036330) to its initial value (0x1808f4f40) when that is not 0, 0, 0.
  `m_controlPointConfigurations` is not read there. PET's own points are its control point manager's (`pet-cp-manager.ts`).
- **C_INIT_CreateSequentialPathV2** / **C_OP_MaintainSequentialPath** (`paths.ts`), **[D]** re-ported from
  particles_20261124 (2026-12-18; was from ZE Browser's older build with an [O] for m_bCPPairs and the tolerance),
  in float order:
  - path 0x18004d110(collection, CPathParameters, time): each CP lerped from its previous position (entry +0xc, copied
    from +0 at the end of every step by FUN_180043ed0 from 0x1800474a0; `ParticleSystemSim.saveCps`) by
    max(0, (dt − (now − time)) / dt) (dt +0x64, now +0x50; dt 0 → the current position), offsets added. No mid CP:
    M = S + (E − S) · m_flMidPoint, then bulge control 0 adds −b + 2b · T[(seed + k) & 0xfff] per axis, any other adds
    the forward f (entry +0x18, SetControlPointOrientationFLU 0x18003ec30; (1, 0, 0) from 0x180039ef0) of the end CP
    (control 2) or start CP times |E − S| · b · k / |f|, k = 1 − |(E − S)/|E − S| · f| (0 when |E − S| ≤ 1e-6; nothing when
    |f| ≤ 1e-6). Mid CP: M = 2 · ((mid − S · 0.25) − E · 0.25). M += m_vMidPointOffset.
  - initializer: post-load 0x18014e320 clamps start / end to 0..63 and mid to −1..63, the CP step +0x524 = ±1
    (start ≤ end), the span +0x520 = 1 without m_bCPPairs, |end − start| with it (pairs switched off below 2, the span
    kept). Context 0x18014dd20: t 0, step 0, last N FLT_MIN. Per call 0x18014dd50: N = m_flNumToAssign; when it
    changed, step = 1 / (N − 1) (× span with pairs and span > 1), 0 for N ≤ 1. Init 0x18014e450 per particle: with
    pairs the segment start + cpstep · (int)t → next, t = frac(t), past the end CP clamped to (end − cpstep, end) at
    t = 1; the path is evaluated again when the pair changes, at the particle's creation time; XYZ = PREV_XYZ =
    a + (b − a) · t (a = S + (M − S) t, b = M + (E − M) t) + T · 2D − D per axis (D = m_fMaxDistance per particle, three
    draws from the stream); m_bSaveOffset writes (t, start, end) to attribute 15. Step: t += step, snapped to the span
    or 0 within 1e-5 when step > 1e-5; outside [0, span] the overshoot (−t for step ≤ 0, t − span otherwise) either
    bounces (no m_bLoop: span − over for step ≥ 0, step negated) or wraps (m_bLoop: over; 0 when the old t was the span
    unless looping CP pairs whose two end CPs coincide within 0.001 per axis).
  - operator: post-load 0x1801f7370 (CP clamps, m_flTolerance squared), context 0x1801f72c0 (index 0, step from a
    literal N, direction 1, saved end CPs FLT_MAX when there is a tolerance), operate 0x1801f7400: with a tolerance
    nothing happens while both end CPs stay within it of their saved positions (both saved again otherwise). With
    m_bUseParticleCount (N = count) or a non-literal N the step is recomputed and the index reset every pass. Each
    particle in order takes the index (≥ N or < 0: m_bLoop → 0; else the direction flips and the index is clamped to
    1..N − 1), the curve at index · step, and XYZ and PREV_XYZ become P + d · r · min(|d|, D) · (1 − cohesion) with
    d = X − P, r the rsqrtss estimate of |d|² + FLT_EPSILON with one Newton step (`lib/tier0/rsqrtps.ts`); D and the
    cohesion are their inputs' values at particle 0. Tests `paths.test.ts`.
- With them and the rope renderer: 814 trees run fully, 2,295 draw in their first two seconds. Many rope effects
  still show nothing in a bare preview: their points come from game code (CPs placed at run time), snapshots
  (C_INIT_InitFromCPSnapshot, C_OP_LightningSnapshotGenerator) or fade by screen size when framed close.
