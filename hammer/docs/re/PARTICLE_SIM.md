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
| +0x58 | the frames' time added up |
| +0x5c | endcap start time; flag +0x8c1 bit 6 = in endcap |
| +0x60 | the time the operators' clocks count from (§4) |
| +0x64 | dt of this step; +0x68 dt of the previous step |
| +0x74 / +0x7c | active count / max particles |
| +0x8c | particles created this step |
| +0x2d8 + 8·a | attribute stream a; stride byte at +0x460 + a (0 = a constant shared by all) |
| +0x4c8 + 8·a | the initial-value stream of a; stride at +0x650 + a |
| +0x8a8 | the constant (default) value table, 0x60 bytes per attribute |
| +0x904 | particle id counter |
| +0x910 / +0x914 | random stream counter / seed (§2) |
| +0x918 | per-function random offset (§2) |

**Frame** 0x1800474a0 (`param_2` = dt; `collection-frame.ts`), read 2026-12-23. While the time is below 0 (a child with a
start delay, an endcap child) the frame only adds dt to it and saves the control points. The first real frame begins with
0x1800443f0, once per run (+0x8bc bit 0): dt = 0, previous time = 1e23, the pre-emission operators, the control points
saved after each (previous step length 0.05), then m_nInitialParticles. Then dt is capped at 10 × m_flMaximumTimeStep
(default 0.1; a missing value reads as 0.1) and split into steps; the children's frames follow; the control points are
saved (0x180043ed0) with the frame's length as the previous one; +0x88 grows by +0x8c. With m_flMaximumSimTime set, the
first m_nMinimumFrames + 1 frames run up to it, at least m_flMinimumSimTime each time it cuts one; past
m_flStopSimulationAfterTime (+0x8c1 bit 0x10) no frame runs until a stop. +0x58 grows by the capped dt of each such frame
(not while the collection waits; pre-simulation sets it to its time): when it lies at or after the previous time +0x54 and
before the time +0x50, the frame runs no steps, which a delayed child that started past 0 can meet. m_flMinimumTimeStep (66 files) is **open**: its
convar's default (DAT_18065aac8) and the renderers' interpolation between steps are not read.

**Step**: previous time = time, time += dt, +0x64 = dt; +0x918 = 0; the pre-emission operators (def+0x10), each with
+0x918 += 0x11; **emission** 0x180044630; +0x918 = 0; the **operators** (def+0x58) over all particles if any;
renderers' zero-dt hooks.

**Pre-simulation** 0x18001b0b0 takes the place of the first frame when m_flPreSimulationTime is not 0: the first
frame's pass, then the collection at that time with (time − the old one) as the previous step length, each child at it less
its delay, below 0 too (an endcap child only in the endcap). A time not after the collection's own does nothing, so with a
negative one the first frame never comes. Hammer's emitters jump there (vf 0x130, **open**); the port runs the steps.

**Emission** 0x180044630: for each emitter (def+0x28) that passes the strength check (§4): its emit
(vtable +0x110). The particles it made (count after − before) go to **InitializeNewParticles**
0x18001a850 with the emitter's m_nEmitterIndex: the attributes any initializer needs are first filled
from the constant table (0x18001b760: particle id = (seed + id counter++) & 0xfff, creation time =
the current time, everything else the constant), then each initializer (def+0x40) whose
m_nAssociatedEmitterIndex is −1 or the emitter's index and whose strength check passes runs on them (`new-particles.ts`).
The strength is evaluated before the index is tested, so its draws count either way.

**The mask**: an initializer is handed the attributes the particles still need: (+0x2b8 | +0x2b0) without what the emitter
set (the creation time, 0x100; nothing for m_nInitialParticles), less, after each initializer that ran, what it writes
(vf 0xf0, `init-writes.ts`: all 111 classes, run in unicorn over random fields, `tools/re/particles/init_writes_emu.py`,
2,323 cases). The port starts from what the initializers write together: nothing tests another bit. With
m_nBehaviorVersion < 6 one before m_nFirstMultipleOverride_BackwardCompat (all of them when that is negative) that writes no
attribute still needed does not run.

**The load** (0x1800abe10, `particles/load-filter.ts`) has already removed from every list the empty records, the disabled
functions when m_nBehaviorVersion > 4, the classes outside their MParticleMinVersion / MaxVersion, and in a GPU system those
of lists 2..6 without MGPUParticleFunction; they take no seeds, order nothing and mark no control point. An initializer removed
below m_nFirstMultipleOverride_BackwardCompat takes one off it.

An initializer's vf 0x120 (0x1800a0e60, the same for every C_INIT class; `initializer-pieces.ts`) splits the run: fewer
than 16 particles go to vf 0x110 (particles) in one call; from 16 on the ones up to a multiple of four go there, the whole
blocks to vf 0x118 (most classes' 0x180122e00 is vf 0x110 again) and the rest to vf 0x110. +0x94 (particles this
initializer has done, on top of +0x90, the ones this step's earlier emitters made) grows after each piece, so a
particle number restarts its count with a piece's own start; the last argument is +0x88 + the piece's place in the run
(the index of an evenly distributed random point). A collection made with a seed (+0x8c0 bit 1, below) runs each initializer
once per particle in place of once for the run, but for PointList, CheckParticleForWater and CreationNoise (vf 0xb8).

**Operators**: each (def+0x58) whose strength check passes, vtable +0x110 with the strength.
Killed particles are collected per operator (0x180053dc0) and removed after it (0x1800372f0 → 0x18004cf20), so the next one
sees them gone: the last live particle takes the lowest gap, or with +0x8c0 bit 8 the later ones move down
(`particle-order.ts`: m_bForcePreserveParticleOrder, or a renderer / operator whose vf 0x88 answers true). A
pre-emission operator with m_bRunOnce runs in the first frame's pass only.

Port (`particle-system.ts`): as above. The constant table is built from the definition's constants
(m_flConstantLifespan, m_flConstantRadius, m_flConstantRotation / RotationSpeed in radians,
m_ConstantColor / 255 with its alpha, m_nConstantSequenceNumber(1), m_ConstantNormal, alpha2 = 1,
force scale = 1) — the table's builder is **open**. +0x918 grows by 0x11 per function of the list that runs.

**Init / restart**: collection init 0x180038bc0 sets the seed (§2), the clock to −start offset (0 on
a restart, 0x18003b070), and fills every function's context data: first its seed slots
(`(int)(stream() · −2147483648)` each), then the function's context init (vtable +0x58) and +0xc8.
The slots are given out at load by 0x1800ac850, list by list (pre-emission, emitters, initializers, operators, forces,
constraints, renderers), per function m_flOpStrength's input first, then the fields' by offset (vf 0x18): a float input
takes one only for RANDOM_UNIFORM / _BIASED in constant mode (0x180384b30, offset at +0x88, −2 otherwise), a vector one
passes it on to its three components or its interpolation input when its type reads them (0x18038e310). The order within a
function is the one its class registers its inputs in (vf 0x50, into +0x1c8), which for 38 classes is not the fields' by
offset (`seed-order.ts`, read out of the 376 classes' code by script): in CreateWithinSphereTransform and
InitialVelocityNoise the floats come before the vectors, C_OP_CreateParticleSystemRenderer registers every m_vecCPs entry's m_Pos before its own two (0x180304890).
Inputs in arrays take slots as well (`input-lists.ts`, `texture-layers.ts`): C_OP_RenderCables' material variables last, floats then
vectors (0x1800c3300); the sprite, trail and rope renderers' texture layers behind m_flMotionVectorScaleV (0x1802c4fe0, the
layers of 0x1802c4d00). A renderer reads its own seeds (0x1800436c0 hands it its function's context).
**Seeds** (0x180038bc0, `collection-seeds.ts`): made with a seed S, the child of the k-th m_Children record (from 1, disabled
ones counted) is made with S + 0x81·k and the collection itself takes S + 0x81·(number of records); made with 0, each takes
its address + Plat_USTime(). Restart 0x18003b070 (Restart Sim) makes the collection again with the seed it has and the
children anew, so only a system without children replays the same numbers, and copies control points 0..k back through 0x18003eb10, which stamps their change time (k = +0x944:
m_nSnapshotControlPoint with a definition snapshot, else 0). The asset preview's loop (assetpreview 0x1806c7e00 → 0x1806c7220)
makes a new collection. A child without a delay gets one of 1.1920929e-07, so waits its first frame, when the parent has a
C_OP_SetControlPointsToModelParticles (+0x8c0 bit 0x20: an operator's vf 0x128).
**Restart in place** 0x18003ff50 (`restart-in-place.ts`, children too): the emitted counts and +0x900 go to 0, the endcap state
is off, and every function's seeds are drawn again from the stream as it stands, then its vf 0xa8 runs. Mode 2 also sets the
clocks to 0 (an endcap child's to −FLT_MAX), saves the control points with change times −1 and lets the first frame's pass run
again; mode 0 leaves time, particles, points and the first pass, and sets +0x60 = time. Vf 0xf8 is mode 0 and vf 0x100
(0x18003ff10) a stop with a kill, mode 2 and a start: the thumbnail capture's first and second restart. Vf 0xa8 is empty
(0x180018100: the state goes on) but for InitFromCPSnapshot, InitSkinnedPositionFromCPSnapshot,
MovementSkinnedPositionFromCPSnapshot, SetFromCPSnapshot, SetSingleControlPointPosition, CreateSequentialPathV2, PositionLock and
RopeSpringConstraint (the context init again), LightningSnapshotGenerator (0x18028b390: next time and pool) and the emitters
(§5). Stop 0x18004c500 / start 0x18004c720 go down to the
children (`stop-emission.ts`): a stop of either kind sets the endcap state on every collection but the endcap children;
one that plays the endcap sets it on those too, starts them at time 0 and stores the endcap's time; C_OP_StopAfterCPDuration (0x180282170) stops once the time is past (strictly) the duration.

## 2. Random numbers

- One table: 4096 floats at **0x180598f60** (.data, initialised in the file): k/4096 for a
  permutation of k = 0..4095 (stored to 6 decimals). `random-table.ts` carries it verbatim.
- The stream: `T[(seed + counter++) & 0xfff]` (+0x914 seed, +0x910 counter).
- The seed: collection address + Plat_USTime() at creation, or 1 when a global flag
  (`*(DAT_18065ab58+0x58)`) is set, or the seed handed in (0x180038bc0). The preview picks a
  random one per simulation; tests fix it.
- Constant-mode inputs (§3) index the table without advancing it.
- RandomVector, PositionOffset and the box rule 0x180123170 index `counter + 2·seed` (the seed is added twice, 0x1801422af).
- m_randomnessParameters with m_bDistributeEvenly (`random-box.ts`): no draw; the point (radical inverse base 2, 3, 5) of
  (m_nSeed, or m_nSeed + the system's seed when negative) + the particle's index, & 0x7fffffff.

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
- COLLECTION_AGE: time − evaluator+0x6c (0, but the start time for the continuous emitter's rate, 0x180107838).
- ENDCAP_AGE: time − endcap time while in endcap, else 0.
- CONTROL_POINT_COMPONENT: the CP position component, clamped to 0..3.
- PARTICLE_AGE (0x13): time − creation time. AGE_NORMALIZED (0x14): that / lifetime, 0 when the
  lifetime ≤ 0. PARTICLE_FLOAT (0x15) / INITIAL_FLOAT (0x16): the attribute (initial stream);
  rotation attributes (mask 0x101030: roll, roll speed, yaw, pitch) are read in degrees (×57.295776),
  integer ones (mask 0xf00200004800) truncated. In an initializer 0x16 reads as 0x15 (vtable +0xd0
  returns 2).
- Random (0x18008f560 in DIRECT, 0x1800907f0 in REMAP): VARYING draws `stream()` once per block of four, shared by its
  particles (a second one for the sign flip); CONSTANT reads
  `T[seed + fnSeed[slot] + +0x918 (+ particle id per particle)]`. The sign flip is a second value
  (varying: another draw; constant: the same index + 0x25) and negates when < 0.5, after the remap.
- REMAP: looped input → `in1 · frac(x / in1)`; t = (x − in0)/(in1 − in0) (a zero range gives 1 for
  x ≥ in0, else 0); out = clamp(t · outRange + out0).
- REMAP_BIASED: t capped at 1, then the bias curve 0x18006f180: standard t/((1−t)k+1); gain
  half-and-half of it on 2t / 2−2t; exponential t^e (0 at t ≤ 0, 1 at t ≥ 1, 1 when e ≤ 0).
- MULT: x · factor.

- CURVE: 0x18006f320: 0 with fewer than two keys, else the piecewise curve 0x18036fa20 (hammer.dll's own evaluator,
  `lib/curve/piecewise-curve.ts`); the load spreads keys closer than 0.0001 (0x18036fb70) and recomputes the slopes
  from the tangent kinds (0x1803709a0). A looped input repeats over the curve's domain maximum.
- NOTCHED: inside value within [min, max] (sorted), else the outside one. ROUND: nearest (cvtps2dq, halves to even),
  floor or ceil. MIN / MAX / MOD against m_flCompareValue.
- LITERAL and DETAIL_LEVEL ignore the map. INVALID (−1) reads 0 per particle, then the map.
- With no particle (a collection input) every type that reads one gives 0, without the map.
- pow is the dll's SIMD one (`lib/mathlib/simd-pow.ts`, log 0x1803612e0, exp 0x180361070): 0.5² is 0.25000307.

The types ported 2026-12-23 (`float-input-value.ts`):
- CP_CHANGE_AGE (7): time − the point's change time (entry +0x94), CP_IS_SET (15): whether that is not −1. `control-points.ts`
  keeps the times: −1 in a new entry (0x180039ef0), the collection's time when a set position or orientation differs
  (0x180036480, 0x18003ec30), every point at Restart Sim (0x18003eb10), −1 again after the reset in place (0x18003ff50).
- CP_SPEED (8): the point's move over the step / dt; the previous position is saved at the step's end (0x180043ed0).
- CP_DISTANCE (9), SNAPSHOT_COUNT (13), PARTICLE_VECTOR_COMPONENT (23) and its initial form (24), PARTICLE_SPEED (25).
- DETAIL_LEVEL (10): the LOD of the detail convar, 3 by default (`detail-level.ts`).
- CLOSEST_CAMERA_DISTANCE (12): the root's nearest camera (+0x8c8), m_flNoCameraFallback without one.
- PARTICLE_NUMBER (26), NUMBER_NORMALIZED (27): in an initializer counted from the particles the step's earlier emitters
  made (+0x88 + +0x90 / +0x94), +0x88 being those of earlier frames; m_bReverseOrder counts down from the live count; the normalized one divides by count − 1, by
  count when m_nBehaviorVersion < 12.
- 0x1803849d0 (`float-input-settle.ts`): when an input settles, for the continuous emitter's emit rate (§5).

Checked bit for bit against the dll's own code in unicorn (`tools/re/particles/float_input_emu.py`: 20,000 random cases;
`float-input-map.test.ts` keeps 1,400 of them). **Open** (`OPEN_TYPES`; no particle file of the game uses them, each gives
its literal): CONCURRENT_DEF_COUNT 11, SNAPSHOT_CHANGED 14, RENDERER_CAMERA_DISTANCE / DOT 16 / 17, ROPE_SEGMENT(_NORMALIZED)
28 / 29, SCREENSPACE_CAMERA_DISTANCE / DOT 30 / 31. m_nRandomSeed ≥ 0 (7 systems) is **open**.

**A run of particles** (`input-range.ts`), read 2026-12-23. An initializer's float inputs are evaluated for the whole run
before its loop, in the order it builds them (0x180122e20). A vector input's float parts are evaluated at the build, x for
every particle, then y, then z, from the block of four that holds its first particle to the collection's last one
(0x18005b6d0); its other types are filled four lanes at a time as the loop reaches the block (0x1800bf090), before the
function writes any of the four. The build's start is an argument: the first new particle's block and lane in InitVec,
CreateWithinSphereTransform, CreateWithinBox and InitialVelocityNoise; block 0 in PositionOffset, VelocityRandom and the
block versions of CreateWithinSphereTransform and InitialVelocityNoise, whose run's i-th particle so reads particle i.
A block path without its own first particle (InitialVelocityNoise's, 0x1800e7250) reads its floats from particle 0 as well.
InitVec, PositionOffset and VelocityRandom's box are checked bit for bit against the dll's code through 0x1800a0e60
(`tools/re/particles/init_emu.py`: 2,100 random cases; `initializers-vec.test.ts` keeps 105), and 17 classes with their
scalar and vector fields, at strength 1, in both the block and the single paths, by `attr_emu.py` (`initializers-dll.test.ts` keeps 170).

**Vectors and scalar attributes** (`attr-lanes.ts`). A vector read of a scalar attribute takes the first block for every
particle, lanes l, l + 4, l + 8 (0x1800bf090). A vector written to a scalar field goes one block on per component; in whole
blocks (0x180171bd0, 0x180143e40) every block lands on the first.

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
  not traced). A collection input is evalVecAt without a particle.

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
  not (settles at ≤ 0); m_flEmissionScale = 0 when m_nBehaviorVersion > 1, else at least 0.
- context init 0x180104de0: accumulator (double) 0, emitted 0, start −1, start offset 0, duration 0,
  active 1, force-once 0.
- emit 0x180106c40: start = offset + eval(start time), then duration = eval(duration) (both stored); if not +0x677 the
  duration becomes +0x678 (when 0) or min with it; nothing before the start. rate = max(0, strength ·
  eval(rate)), × per-parent scale (× parent count) or × emission scale × (+0x944, the highest control point set, + 1), × the
  points of m_nSnapshotControlPoint's snapshot or subset (0 without one). A start of exactly −1 is only refused when stopped
  past time 2 (0x1801081ac). While
  active or forced, when (duration = 0 or time − dt ≤ start + duration), not past the operator's
  fade-out end (without oscillation), and (not settled, or before the settle time, or still
  positive): window [max(prev time, start), min(time, start + duration)] (clamped only when the
  duration is set or the rate ends), span = min(window, dt); accumulator += max(0, rate · span);
  n = floor(acc + 0.001) − emitted; force-first gives ≥ 1 on the first update, force-once ≥ 1 once;
  m_nLimitPerUpdate caps; emitted += n (before the max-particles cap); n capped by free room;
  creation times t = min(t, end), from begin + step on, t += step = span / n. Single precision but for the window and the
  accumulator.
- restart 0x180104e00: nothing with a stored duration of 0 and a rate that does not end; else start = time + eval(start time),
  duration again, accumulator and emitted 0, offset = time.
- start 0x180104d90 (active = 1, calls +0x130 = 0x1801058f0: evaluates the start time again unless the duration is 0, the rate
  does not end and the collection is out of its endcap; it then simulates up to 4 s of catch-up
  when the start lies in the past — **open**), stop 0x180104d50 (force-last sets force-once; active
  = 0), may-create-more 0x180106ae0.
- **Partly read**: the killed-parent paths and the catch-up are open.

**C_OP_InstantaneousEmitter** (vtable 0x1804e6990; m_nParticlesToEmit +0x1e8, m_flStartTime +0x360,
m_flInitFromKilledParentParticles +0x4d8, m_nMaxEmittedPerFrame +0x658, snapshot +0x65c/+0x660):
- post-load 0x180102c90: max per frame < 0 → min(20000 (100000 with a flag), max particles).
- context init 0x180103660: remaining 0, computed 0, start −1, offset 0, active 1.
- 0x180103820: start = offset + eval(start time); once time ≥ start: remaining = (int)(parent scale ·
  eval(count)).
- emit 0x180104690: nothing before the start or with nothing left; take min(remaining, per frame);
  n = min((int)(take · strength), room), the product in single precision; all created at the **start time**.
- restart 0x180103690: the context init, then offset = time (0 in an endcap child).
- stop 0x180102e40: active = 0; at time 0 a count starting at 0 still emits once.
- **Partly read**: killed-parent emission and the parent scale are open.

**C_OP_MaintainEmitter** (vtable 0x1804e6b00, `maintain-emitter.ts`): emit 0x18010ae50; the duration is evaluated with the
count and again once the live count is below it, the second value is stored and tested. Restart 0x180109560: offset = time,
active, duration again, remainder 0; the offset moves the start and the creation times, not the duration's end.

The three emits and restarts are checked bit for bit against the dll's code (`tools/re/particles/emitter_emu.py`: 4,500 runs of
eight steps, 166,351 particles; `emitters.test.ts` keeps 75 runs), with literal, varying random and collection-age inputs;
the parent and snapshot scales are read, not run.

## 6. Initializers

| class | address | behaviour (read) |
| --- | --- | --- |
| C_INIT_RandomLifeTime | 0x180141ee0 → 0x1801233b0, blocks 0x1801235a0 | lifetime = min' + (max' − min')·r^exp in float32, min / max × strength. Single: r = stream(), the CRT's powf unless exp is 1. Blocks: one thread SIMD draw per four; exp clamped to 0..20, exp(log(r)·exp) by 0x1803612e0 / 0x180361070, exp ≤ 0 gives 1 (convar particle_powsimd_random_range_exp, on by default; off: quarter powers) |
| C_INIT_RandomRadius | 0x180142c10 → 0x1801233b0 | the same on the radius |
| C_INIT_RandomColor | 0x180143c30, blocks 0x180143e40, post-load 0x1801437d0 | colours / 255; one r (blocks: a SIMD draw per four); rgb = min + (max − min)·r; alpha untouched. m_flTintPerc ≠ 0: towards the blend (0x180143510) with the light at m_nTintCP (0x180143890): white in Hammer's map view (0x1807f33e0), black in the tool scenes (0x18146dcf0); `random-color.ts` |
| C_INIT_InitFloat | 0x18016dc10, post-load 0x18016db10 | v = m_InputValue, w = m_InputStrength (per particle); k = π/180 for rotation outputs unless scaling; replace `cur + (v·k − cur)·w`, scale `cur + (v·cur·k − cur)·w`, add `cur + v·k·w`, ramp `cur + v·dt·k·w` |
| C_INIT_RandomVector | 0x1801420a0 | per axis `min + (max−min)·T[counter + 2·seed + i]`, counter += 3; m_bDistributeEvenly: the Halton point of the particle's number (`random-box.ts`) |
| C_INIT_CreateWithinSphereTransform | 0x18012ffe0, speed 0x1800a0390; blocks 0x180131110 | below (`create-within-sphere.ts`) |

CreateWithinSphereTransform **per particle** (re-read 2026-12-23): u = seed + counter; z = 2(T[u]·0.9999 + 0.0001) − 1,
φ = (T[u+1]·0.9999 + 0.0001)·2π, f = (T[u+2]·0.9999 + 0.0001)^(1/3) (constant 0x180534180); counter += 3. Sine and cosine are
a parabola with one correction (0x1801303fb: x = φ/π, p = v(4 − 4v), s = (p² − p)·0.225 + p, cos = ±√(1 − s²)). Direction
(√(1−z²)cos φ, √(1−z²)sin φ, z)·f, the parts with a non-zero m_vecDistanceBiasAbs made absolute, × m_vecDistanceBias,
normalised (0x180052250), turned by the transform with m_bLocalCoords only when a bias part is not 1 or an absolute one not 0.
Distance = rMin + (rMax − rMin)·f. The centre runs from the transform one step back to the one now: with t the creation time,
at least now − dt, k = (t − (now − dt))/dt, the position is P0 + direction·distance + k·(P(t) − P0), and P(t) is itself mixed
at t, so k counts twice. The output field is written, then the speed vectors are read (one that reads the output field gets
the new start), then speed = sMin + (sMax − sMin)·stream()^m_fSpeedRandExp (clamped to ±255 at load) and one draw per axis
of the local speed along the transform's axes: m_nFieldVelocity = position − (direction·speed + local), × the previous dt
when it is PREV_XYZ; else, with the output in XYZ, PREV_XYZ = the position.

**Blocks** (from 16 new particles on) are another function: points of the cube −1 .. 1 from the thread's SIMD stream until all
four lanes are in the unit ball (a lane that is in keeps its draw), normalised with the bare rsqrtps, parts absolute only where
m_vecDistanceBiasAbs > 0; the centre from the last step's position to the current one, k unclamped; the axes per lane at the
creation time, times the transform's scale, m_bLocalCoords always turning; the exponent in quarters (0x18036be80).

**A transform at a time** (`transform-input-timed.ts`): 0x1800bad20 prepares the current and the saved transform of the
control point, 0x1800bb470 mixes them at (dt − (now − t))/dt in 0 .. 1, position and scale linearly, the quaternion by a
polynomial slerp. The identity (0x1805e43b0: scale 1, quaternion (0, 0, 0, 1)) is filled at load by 0x180008db0, then
0x180008d70. PT_TYPE_CONTROL_POINT_RANGE (2 fire effects) lists the points of its range that hold no value (+0x150,
`cp-used-mask.ts`) and draws one for every evaluation (0x1800bb1d0), over the first m_flEndCPGrowthTime seconds from the part
of the range reached so far.

CreateWithinSphereTransform, CreateWithinBox and InitialVelocityNoise are checked bit for bit against the dll's code
through 0x1800a0e60 (`tools/re/particles/shape_emu.py`: 1,600 random cases; `create-within.test.ts` keeps 160). The harness
runs dpps natively (unicorn's core adds the four products in turn, the processor in pairs) and the dll's constant
initializers in their table's order.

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
| `float-input.ts` (entry), `float-input-map.ts` (the ten maps), `float-input-value.ts` (the types), `float-input-types.ts`, `float-input-settle.ts`, `detail-level.ts`, `vec-input.ts` | §3 |
| `control-points.ts` | the control points, their previous state and change times (§3) |
| `collection-frame.ts` | the frame order (§1) |
| `initializer-pieces.ts`, `input-range.ts` | how an initializer's run is split and reads its inputs (§1, §3) |
| `init-vec.ts`, `position-offset.ts`, `random-box.ts` | InitVec, PositionOffset, the random box |
| `create-within-sphere.ts`, `create-within-box.ts`, `initial-velocity-noise.ts` | §6, §11.2 |
| `transform-input.ts`, `transform-input-timed.ts` | transform inputs at the collection's time and at a particle's (§6) |
| `collection-seeds.ts`, `seed-order.ts`, `stop-emission.ts`, `particle-order.ts` | seeds, seed slots, stop / start, removal order (§1) |
| `maintain-emitter.ts` | C_OP_MaintainEmitter (§11.1) |
| `constant-defaults.ts` | the constants a new particle starts from (§1) |
| `op-strength.ts` | §4 |
| `particle-store.ts` | the attribute streams (§1; names from the table at 0x1804d79f0) |
| `sim-function.ts`, `function-registry.ts` | function instances, seeds, the ported classes |
| `particle-system.ts` | §1 (ParticleSystemSim: restart, stop, step, advance, stats) |
| `emitters.ts`, `initializers.ts`, `operators.ts` | §5–7 |
| `preemission.ts`, `random-color.ts`, `random-sequence.ts`, `init-float.ts`, `velocity-random.ts`, `ring-wave.ts`, `unit-ball.ts`, `attr-lanes.ts`, `texture-layers.ts`, `input-lists.ts`, `initializers-attrs.ts`, `operators-scalar.ts`, `operators-fade.ts`, `operators-motion.ts`, `sim-helpers.ts` | §11.1–11.6 |
| `system-group.ts` | §11.7 (ParticleSystemGroup: a system and its children) |
| `components/ParticleSimScene.tsx` | runs the group, draws each renderer through `features/particle-render/sprite-renderer.ts` (§8) |

"Allocated" in the stats is the peak particle count since the restart (what the engine counts as
allocated is **open**). Stop Sim stops the emitters and lets the particles live out; Stop Sim With
Endcap also enters the endcap state (ENDCAP_ON functions start, ENDCAP_OFF stop). What PET's Stop
Sim does beyond stopping emission is **open**.

## 10. Open

- The constant table builder (+0x8a8), m_flMinimumTimeStep and the emitters' jump in pre-simulation (§1).
- The float input types listed open in §3; the vector input types listed open in §3.
- Continuous emitter catch-up (0x1801058f0), killed-parent emission (§5).
- StopEmission's flag bit 1 of +0x8c1, written by 0x18004c840 (not ported).
- RandomColor's blend mode outside 0..4 (§6).
- Constraints, BasicMovement's new code path, InterpolateRadius ease, Decay rope (§7).
- §11: ported from ZE Browser's reverse of an older particles.dll and not re-read against 20261124, but for the rows that
  name a 20261124 address.
- Every function class other than those above and C_OP_RenderSprites (§8) (the preview lists the ones it
  skips).

## 11. Functions ported from ZE Browser

The classes below were ported from ZE Browser (`D:\ze browser\web\src\fx\particles\functions`), whose notes read
them from an older particles.dll (its "RE" entries) or cross-check them against VRF (its "VRF" entries). Only the
rows that name a function address with a file of ours are re-read against build 20261124; **the others are not [O]**, and the
addresses in ZE Browser's comments are that older build. They were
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
| C_OP_MaintainEmitter | 0x18010ae50, count 0x180109cb0 (`maintain-emitter.ts`) | from m_flStartTime while the step's start is inside m_flEmissionDuration (0: always), tops the live count up to trunc(trunc(m_nParticlesToMaintain, or the snapshot's / subset's count) × m_flScale); a positive m_flEmissionRate allows rate × dt plus the kept remainder; the strength is not read. Creation times start at the step's start (or the emitter's), 1/n of the rest apart, all at once with m_bEmitInstantaneously and no rate. Stop (0x180109540) clears the remainder and ends it, or with m_bFinalEmitOnStop lets it emit once more |
| C_OP_SetSingleControlPointPosition | 0x18027dd10 | m_vecCP1Pos (evaluated even once m_bSetOnce is done) through m_transformInput with its scale, or as it is without one, → CP m_nCP1 |
| C_OP_StopAfterCPDuration | 0x180282170 | past (>) m_flDuration the system stops (endcap with m_bPlayEndCap); m_bDestroyImmediately kills every particle |

Pre-emission operators run before the emitters each step, +0x918 growing by 0x11 per function (§1).

### 11.2 Placement and velocity initializers

| class | ZE source | behaviour |
| --- | --- | --- |
| C_INIT_CreateWithinBox | 0x180136e60 (`create-within-box.ts`) | the random box of m_vecMin .. m_vecMax (§2, m_randomnessParameters) at the control point as it was at the creation time: added to it, or through its rows with m_bLocalSpace; position and prev |
| C_INIT_RingWave | 0x180125160 (`ring-wave.ts`) | a ring of m_flInitialRadius at an even or random angle, turned by pitch / yaw / roll, plus a point of a ball of m_flThickness (3 draws, then the angle, then the speed); prev = position − outward·speed·previous dt (z kept with m_bXYVelocityOnly), only where the particles still need one |
| C_INIT_PositionOffset | 0x1801391e0, blocks 0x180139bb0 | position and prev += the random box of the two vector inputs, × radius with m_bProportional, turned by m_TransformInput with m_bLocalCoords; the block path draws lane 3 first |
| C_INIT_VelocityRandom | 0x18013d230 (`velocity-random.ts`) | the random box of the local speeds (none when all six are 0) in the CP's axes at the creation time + a random direction × lerp(speed min, max), float32; prev −= velocity × previous dt (unless m_bIgnoreDT) |
| C_INIT_InitialVelocityNoise | 0x18013f030, blocks 0x18013e1d0 (`initial-velocity-noise.ts`) | value noise 0x1803666a0 at (position + m_vecOffsetLoc)·m_flNoiseScaleLoc + (creation time + m_flOffset)·m_flNoiseScale, the parts at (0, 0, 0), (100000.5, 300000.25, 9000001) and (110000.25, 310000.75, 9100000) further; −1 .. 1, or 0 .. 1 for the parts of m_vecAbsVal, over the output range; m_vecAbsValInv 1 − noise in a block, but per particle noise + 1 for the parts it names and −noise for the others (Hammer's masks are the other way round there); × the previous dt unless m_bIgnoreDt; turned by m_TransformInput; prev −= it |

### 11.3 Attribute initializers

| class | ZE source | behaviour |
| --- | --- | --- |
| C_INIT_RandomSequence | 0x180144d40 (deck), post-load 0x180144ab0 (`random-sequence.ts`) | a weighted list (random or linear), a shuffled / linear deck of min..max (shuffled from the collection's stream at its init), or a uniform pick in min..max |
| C_INIT_RandomSecondSequence | 0x1801509f0 (`random-sequence.ts`) | sequence 1 = trunc((max − min + 1)·stream()) + min |
| C_INIT_RandomYawFlip | 0x1801508b0 | with probability m_flPercent, yaw = (yaw mod π) + π |
| C_INIT_InitVec | 0x1801713c0, blocks 0x180171bd0 | the vector input per particle through the set method (3: · dt + current), normalised with m_bNormalizedOutput (blocks: rsqrtps and one Newton step), also into prev with m_bWritePreviousPosition when the output is the position |
| C_INIT_InitFloatCollection | `init-float.ts` | the collection input into the output field of every new particle, raw bits |
| C_INIT_InheritFromParentParticles | 0x180152410 | the field of parent particle (i · m_nIncrement) mod count (or a random one) × m_flScale; vector fields by the mask 0x10e0140628045 |
| C_INIT_GlobalScale | 0x180162740 | radius, offset from the CP and velocity × m_flScale (each switchable) |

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
binary). Each child is its own collection with its own seed (§1) and shares the parent's control points.

### 11.8 Asset browser previews (ours)

Not a reverse: the asset browser's particle thumbnails and its Preview dock run the group above and draw it through
the tool-scene pipeline PET's preview uses (`features/toolscene-post/tool-scene-pipeline.ts`).

- **Framing** (`features/particles/asset-preview-frame.ts`, ported from assetpreview.dll): a thumbnail steps to
  FUN_180025500's moment (the middle of the live-count peak over 0.1 s steps, or 0.01 s steps when the peak is at the
  start) and frames CToolSceneParticleSystem's bounds (FUN_1806c6bf0) with FUN_1806da5a0 at fov 30; the Preview dock
  auto-frames as PET's widget does (`AssetPreviewCamera.tsx`) and loops once the system is finished.
  Every step of a thumbnail is the scene's 0x1806c6420, whose tick 0x1806c7e00 (the particle object's vf 0x78) runs before the
  simulation, so its loop works there too **[D 2026-12-23]**: +0xe0 = 1 from the ctor 0x1806c6760; the only other writer,
  0x1806cd9d0, is called for another class (0x18001c35b). The watches stop at a finished collection; in the replay one that
  finishes is made anew (`captureSteps`). A system that never finishes and bursts now and then (m_flOpFadeOscillatePeriod, which
  reads the collection's time +0x50) can still be caught between bursts: the middle restart (mode 0) keeps the clock, the last
  one sets it to 0, so the moment of the peak differs (nuke_sparks1_core).
- **The thumbnail's rig and background.** 0x180024030 makes the rigs of the thumbnail cache, type 1 (THUMBNAIL) and 2
  (MATERIAL_THUMBNAIL), index 0, and nothing sets another; 0x180025860 applies the first to a vpcf **[D]**. In the csgo
  `toolscenelightrigs.vdata` that is "Dark (Thumbnail)": map `toolscene_thumbnail.vmap` (key 1.6, fill 0.4), background 57, grid
  off (rig +0x1909, so no CToolSceneGrid). The background goes in as byte / 255, not decoded (0x1806c51d0) **[D]**. It shows
  as 129 **[C]**: every picture with a background in the game's `tools_thumbnail_cache.sqlite3` (34 models, and
  default_composite_inputs.vmat, whose rig has 57 as well) is a flat (129, 129, 129), which is 57 / 255 in R11G11B10F through the
  engine's default curve (129.4); the map's vpost curve would give 122, and there is no sky. So thumbnails draw without the
  volume's curve and bloom and without the env_sky. Why the volume and the sky are off there was not followed **[O]**.
- **What the pictures show (2026-12-23, 2,676 game systems).** 574 of 2,488 pictures were blank (no channel more than 3 from the
  background); 570 once an unnamed texture draws base_sprite.vtex. Of the 574, drawn over black and white too, 73 of them do show there and vanish on the grey, 26 are faint on anything, 147 have
  no live particle at the captured moment, 314 have particles and no pixel. Of those last: m_bInfiniteBounds systems have no
  bounds (0x18004a190), so the box stays (0, 0, 0) and the camera sits at the origin (0x180025a50 passes no previous box,
  0x1806da5a0) **[D]**; zero radius or alpha; ropes with all points in one place; lights and cables with nothing to draw.
  C_OP_RandomForce draws from a per-thread generator, so a system with it is a little different on every render.
- **Classes not ported [O].** 1763 of the 2,676 systems (452 of the 574 blank ones) run at least one class the simulation or the renderers do not
  have, 139 classes in all, so their pictures are not Hammer's yet. By systems: C_INIT_PositionWarp 209, C_OP_SetVec 199, C_INIT_DistanceToCPInit 156, C_OP_RenderModels 156, C_OP_SetControlPointToPlayer 153, C_INIT_CreationNoise 150, C_INIT_RemapScalarToVector 140, C_INIT_AgeNoise 136, C_OP_TurbulenceForce 135, C_INIT_VelocityFromNormal 126, C_OP_CurlNoiseForce 123, C_OP_SetControlPointOrientation 122, C_OP_RemapDotProductToScalar 120, C_INIT_SequenceLifeTime 118, C_OP_PerParticleForce 111, C_OP_RemapCPtoVector 108, C_OP_SetControlPointPositions 98, C_INIT_PositionPlaceOnGround 96, C_OP_ExternalWindForce 93, C_OP_RotateVector 90.
  333 systems have a gradient texture layer (0x1802be660, PARTICLE_RENDER.md §2), not ported either.
- **Thumbnails** are 160 px WebP (lossless, about 2.4 KB; `particle-thumb-format.ts`, versioned). They come from, in
  order: the pre-rendered set `public/game/particle_thumbs` and its manifest (`npm run particle-thumbs`, which drives
  a headless Edge / Chrome page of the dev server through the same renderer); the browser's Cache Storage of ones it
  drew before; the thumbnail worker (`particle-thumb-worker.ts` → `particle-thumbnail-render.ts`, OffscreenCanvas).
- **Textures.** Block textures start with their mips of 64 texels and below; a thumbnail is drawn once, so it waits for the
  whole chains first (`features/particle-render/whole-textures.ts`, 2026-12-23).
- **Blank pictures of systems with visible particles** had three causes (2026-12-23, 103 systems checked):
  trails got m_flMaxSize 0, so every one with m_bEnableFadingAndClamping shrank to nothing (PARTICLE_RENDER.md §8; most of
  them); a trail's or rope's sheets went into the shared atlas after its upload, so the first draw sampled an empty one
  (env_sparks_a: blank, then right the second time); WebP at quality 0.7 flattened faint and few-pixel particles to the
  background (23 of the 63 that showed on the canvas).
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
