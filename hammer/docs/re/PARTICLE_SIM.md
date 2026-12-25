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
before the time +0x50, the frame runs no steps, which a delayed child that started past 0 can meet.

**The least step.** The frame's last step is at least m_flMinimumTimeStep long (def +0x32c; the convar DAT_18065aac8 beside it is 0,
0x180002bb0; 130 shipped systems set it, most to about 0.1). When that lengthens it, the collection first copies its values
(+0x2a0, streams +0x6b8, the blocks in use) and runs ahead: no step until +0x58 has reached +0x50. A step not lengthened frees the
copy. While +0x54 ≤ +0x58 < +0x50, with a copy and not standing still (+0x8c1 bit 0x10), the sprite and trail fills (0x1800238b0,
0x18032a230) draw position, radius, roll, yaw, pitch, tint, alpha and the second alpha's field at copy + (current − copy) · k,
k = (+0x58 − +0x54) / (+0x50 − +0x54), ages up to +0x58, and particles made since +0x54 with alpha 0; the rest is current. Ropes
(0x180333300) and every other renderer draw the current values. C_OP_Spin / SpinYaw take no turn off in such a step. Port:
`kept-values.ts`, checked bit for bit with the frame's clocks (`tools/re/particles/kept_values_emu.py`, 180 runs of 14 frames).

**Step**: previous time = time, time += dt, +0x64 = dt; +0x918 = 0; the pre-emission operators (def+0x10), each with
+0x918 += 0x11 when it ran; **emission** 0x180044630; +0x918 = 0; the **operators** (def+0x58) over all particles until none is
left, +0x918 += 0x11 for each that ran; then vf 0x180 of the renderers whose strength is above 0 (0x180048287: the models' and the
ropes' updates, PARTICLE_RENDER.md §10, §12).

**Pre-simulation** 0x18001b0b0 takes the place of the first frame when m_flPreSimulationTime is not 0: the first
frame's pass, then the collection at that time with (time − the old one) as the previous step length, each child at it less
its delay, below 0 too (an endcap child only in the endcap). A time not after the collection's own does nothing, so with a
negative one the first frame never comes. Before the children each emitter jumps there (vf 0x130), and what jumps is the collection:
frames 0x1800474a0 of one m_flMaximumTimeStep each, children too, from a time set back up to the one it had (one part of a step
past it). C_OP_InstantaneousEmitter 0x180102f10 goes back to 0; C_OP_ContinuousEmitter 0x1801058f0 to its start when it ends, else
to 0, and four seconds at most; neither with a start not before the time, nor a continuous one of parent events; C_OP_NoiseEmitter
0x180108c90 only sets its counts back; C_OP_MaintainEmitter has none, so alone it makes nothing. With two emitters the stretch runs
twice. A continuous emitter that ends, or in the endcap, does the same when it is started again (vf 0x118), over
m_flNoDrawTimeToGoToSleep at most. Port: `rerun` in `collection-frame.ts`, checked with `tools/re/particles/jump_emu.py` (224 cases).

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
(`particle-order.ts`: m_bForcePreserveParticleOrder, a renderer / operator whose vf 0x88 answers true, or a child collection
with the bit, 0x180039334). A
pre-emission operator with m_bRunOnce runs in the first frame's pass only.

Port (`particle-system.ts`): as above. The constant table is built from the definition's constants
(m_flConstantLifespan, m_flConstantRadius, m_flConstantRotation / RotationSpeed stored as they are, so radians,
m_ConstantColor / 255 with its alpha, m_nConstantSequenceNumber(1), m_ConstantNormal; alpha2, glow colour and alpha,
force scale, 39 and 40 = 1, trail length 0.1, parent index and id (33, 46) the bits of −1 and −2³¹) by 0x18003b690
(`constant-defaults.ts`, checked against the emulated table). The emitters and initializers leave +0x918 as the
pre-emission operators left it (its only writers: 0x1800443fd, 0x180044472, 0x1800477df).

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
its address + Plat_USTime(). The restart 0x18003b070 (not the Particle Editor's: its Restart Sim makes a new effect, PARTICLES.md §4.3) makes the collection again with the seed it has and the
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
  (0x180036480, 0x18003ec30), every point at the restart 0x18003b070 (0x18003eb10), −1 again after the reset in place (0x18003ff50).
- CP_SPEED (8): the point's move over the step / dt; the previous position is saved at the step's end (0x180043ed0).
- CP_DISTANCE (9), SNAPSHOT_COUNT (13), PARTICLE_VECTOR_COMPONENT (23) and its initial form (24), PARTICLE_SPEED (25).
- DETAIL_LEVEL (10): the LOD of the detail convar, 3 by default (`detail-level.ts`).
- CLOSEST_CAMERA_DISTANCE (12): the root's nearest camera (+0x8c8), m_flNoCameraFallback without one.
- PARTICLE_NUMBER (26), NUMBER_NORMALIZED (27): in an initializer counted from the particles the step's earlier emitters
  made (+0x88 + +0x90 / +0x94), +0x88 being those of earlier frames; m_bReverseOrder counts down from the live count; the normalized one divides by count − 1, by
  count when m_nBehaviorVersion < 12.
- 0x1803849d0 (`float-input-settle.ts`): when an input settles, for the continuous emitter's emit rate (§5).

Checked bit for bit against the dll's own code in unicorn (`tools/re/particles/float_input_emu.py`: 20,000 random cases;
`float-input-map.test.ts` keeps 1,400 of them). Every type is ported; the ones no particle file of the game uses: CONCURRENT_DEF_COUNT 11
(`live-collections.ts`), SNAPSHOT_CHANGED 14, RENDERER_CAMERA_DISTANCE / DOT 16 / 17, ROPE_SEGMENT(_NORMALIZED) 28 / 29,
SCREENSPACE_CAMERA_DISTANCE / DOT 30 / 31 (`float-camera.ts`). m_nRandomSeed (7 systems) is read by nothing in the dll.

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
  default (FUN_18039b390). C_OP_SetVariable (vf 0x450, §11.16) writes them, and in
  the Particle Editor's preview so does the dock (PARTICLES.md "Named points"); nothing else does: Hammer's
  binding resolver (CParticleCollectionBindingInstance 0x18125eee0, installed by 0x181256a90 only for an enabled
  system with a domain, def vf 0x108) has an empty object list, so the bound-value pass FUN_180051230 sets nothing.
  Reads convert what the entry holds (FUN_180382f20, Pulse table FUN_180399e20). Unwritten: a vector is (0, 0, 0), a float 0 then its map
  (0x18005c9b0 … case 1), a transform the identity from VEC3 / TRANSFORM / PARTICLE_EHANDLE entries (Hammer's query vf
  0 0x1807f3570 = identity) and PVAL_ANY ones, and all zeros from any other (0x1800baf3a). Names take no notice of case (0x180052000).
  Port: `named-values.ts` (the definition's table), `named-store.ts` (the values of a running collection).
- PARTICLE_GRAVITY: the query's vf 0x268 · attribute scale; Hammer's query 0x1807f3360 gives (0, 0, −800) per lane
  (`SimHost.gravity`, the map host passes `MAP_GRAVITY`; the tool scenes `TOOL_GRAVITY`, the same unless the Particle Editor's preview changes it; a host with no query keeps the literal);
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
  does not end and the collection is out of its endcap; then the jump of §1), stop 0x180104d50 (force-last sets force-once; active
  = 0), may-create-more 0x180106ae0.
- With m_bInitFromKilledParentParticles (§11.12) it runs for an event only: the start, the duration and the rate are evaluated and
  tested as above, then (0x180107e78) the list's length is added to the accumulator, whatever the rate, stopped or not; all are
  created at the end of the window.
- The catch-up 0x1801058f0 (vf 0x130) is `jump` in `emitters.ts`.

**C_OP_InstantaneousEmitter** (vtable 0x1804e6990; m_nParticlesToEmit +0x1e8, m_flStartTime +0x360,
m_flInitFromKilledParentParticles +0x4d8, m_nMaxEmittedPerFrame +0x658, snapshot +0x65c/+0x660):
- post-load 0x180102c90: max per frame < 0 → min(20000 (100000 with a flag), max particles).
- context init 0x180103660: remaining 0, computed 0, start −1, offset 0, active 1.
- 0x180103820, once: start = offset + eval(start time); once time ≥ start, without a snapshot point: remaining = (int)(scale ·
  eval(count)), the scale 1, or with a parent whose m_flParentParticleScale is not −1 that times the parent's particle count. With one
  (m_nSnapshotControlPoint ≥ 0): the points of the snapshot, or of m_strSnapshotSubset. When it has creation times (attribute 8) the
  points whose time has come since the last step are added until all have, and each is created at start + its time.
- For an event (m_flInitFromKilledParentParticles f > 0, §11.12): the count is evaluated until its input has settled; remaining =
  (int)(n · fround(count · f)), the start is now and m_flStartTime is not read.
- emit 0x180104690: nothing before the start or with nothing left; take min(remaining, per frame);
  n = min((int)(take · strength), room), the product in single precision; all created at the **start time**.
- restart 0x180103690: the context init, then offset = time (0 in an endcap child).
- stop 0x180102e40: active = 0; at time 0 a count starting at 0 still emits once.

**C_OP_MaintainEmitter** (vtable 0x1804e6b00, `maintain-emitter.ts`): emit 0x18010ae50; the duration is evaluated with the
count and again once the live count is below it, the second value is stored and tested. Restart 0x180109560: offset = time,
active, duration again, remainder 0; the offset moves the start and the creation times, not the duration's end.

The three emits and restarts are checked bit for bit against the dll's code (`tools/re/particles/emitter_emu.py`: 4,500 runs of
eight steps, 166,351 particles; `emitters.test.ts` keeps 75 runs), with literal, varying random and collection-age inputs;
the
continuous emitter's parent and snapshot scales are read, not run. The events, the instantaneous emitter's parent scale and its snapshots
are checked the same way (`emitter_emu.py … events`, 360 runs over three seeds; `emitter-events.vectors.json` keeps 75).

## 6. Initializers

| class | address | behaviour (read) |
| --- | --- | --- |
| C_INIT_RandomLifeTime | 0x180141ee0 → 0x1801233b0, blocks 0x1801235a0 | lifetime = min' + (max' − min')·r^exp in float32, min / max × strength. Single: r = stream(), the CRT's powf unless exp is 1. Blocks: one thread SIMD draw per four; the exponent held to −255..255 after loading (0x180141e50), then to 0..20, exp(log(r)·exp) by 0x1803612e0 / 0x180361070, exp ≤ 0 gives 1 (convar particle_powsimd_random_range_exp, on by default; off: quarter powers) |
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
| C_OP_BasicMovement | 0x1801c09c0, with m_bUseNewCode 0x1801c29d0 | gravity (vec input), drag d = max(0, min(0.9999999, d)); F = (dt / previous dt)·V_expf(V_logf(1 − d) / (1/30) · dt); new = ((cur − prev)·F + forceScale·(dt²·acceleration)) + cur; prev = cur (the stream pointers swap). The gravity starts the acceleration buffer, each force generator with a strength adds into it (0x1801c0ba0). The operator's own strength is not read; +0x918 stays the same for all the forces (only the operator and pre-emission loops add 0x11). Constraints (def+0x88, passes m_nMaxConstraintPasses): constraints.ts. New code (no game system sets it): with a force each particle has a mass (0x1801c1750) m_flScale·((r² or, mode 2, r)·r), r = radius / nominal; gravity × mass + forces, the drag after the forces, the acceleration times (forceScale·rcpps(mass))·dt² (`basic-movement.ts`) |
| C_OP_Decay | 0x1801d0d90 | kill when lifetime ≤ 0 or lifetime ≤ age. m_bRopeDecay: only when the particle and the next two are past their lifetime (<), the last one standing in past the end |
| C_OP_FadeAndKill | 0x1801c3460, post-load 0x1801c33f0 | the post-load moves an end before its start to it, then orders the two starts and the two ends. t = age · rcpps(life); kill when life < age; fade in on [startIn, endIn): smoothstep(f)·(a0 − a0·startAlpha) + a0·startAlpha; fade out on [startOut, endOut): a0 + smoothstep(f)·(a0·endAlpha − a0); a0 = initial alpha; strength < 1 blends with the current alpha |
| C_OP_AlphaDecay | 0x1801d3150 | kill when alpha · alpha2 ≤ min + FLT_EPSILON |
| C_OP_RadiusDecay | 0x1801d33c0 | kill when radius ≤ min |
| C_OP_VelocityDecay | 0x1801d2e70 | kill when \|pos − prev\|² · rcpps(dt) ≤ min² (1/dt, not 1/dt², as written) |
| C_OP_InterpolateRadius | 0x1801d6fa0, post-load 0x1801d6eb0 | t = age/life; inside [start, end + dt/life] (end becomes start + dt/life when the span is under a step): x = (t − start)/(end − start) biased (k = 1/bias − 2; bias 0 reads 0.5; ≤ 0 / ≥ 1 constant), scale = clamp(lerp(startScale, endScale, x)), radius = scale · initial radius. m_bEaseInAndOut: x²(3 − 2x) in place of the bias. The divisions are rcpps estimates, the span's with a Newton step |
| C_OP_ColorInterpolate | 0x1801d74e0, post-load 0x1801d7480 | for life > 0: t = clamp((age/life − start)/(end − start)), eased with smoothstep when m_bEaseInOut (default on); colour = lerp(initial, fade / 255, t); strength < 1 → colour·s + initial·(1 − s) |

All of them are checked bit for bit against the dll's own code (§11.11).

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
| `workshop-functions.ts` and the modules it names, `named-store.ts` | §11.16 |
| `system-group.ts` | §11.7 (ParticleSystemGroup: a system and its children) |
| `components/ParticleSimScene.tsx` | runs the group, draws each renderer through `features/particle-render/sprite-renderer.ts` (§8) |

The Particle Editor's text (pet.dll 0x180059880, `particles/preview-stats.ts`): the root's particles (+0x74), the most of them seen
and its places (+0x1e8 = ((max + 37) >> 3) · 8 + 8, 0x18003c690); the same of the whole tree, its places the sum of the maxima
(+0x7c, at most 20,000, a GPU system's 100,000); "Total particles created" (+0x88) once there is one. Restart Sim (0x180024360),
Restart Across All Tools (0x1800243e0), an edit (0x1800236d0) and another active session (0x180058430) start the most seen again. Stop Sim and Stop Sim With Endcap (0x180024470, 0x1800244a0 →
0x180113f70) are one StopEmission 0x18004c500 per press, without and with the endcap, and turn the preview's own restart off (PARTICLES.md §4.3).

## 10. Open

- The collection's pause 0x18004c840 (vf 0x238, +0x8c1 bit 1): nothing in particles.dll, in pet.dll's particle code or in hammer.dll's
  particle manager (0x181250000 .. 0x181264000) calls it. Not ported.

## 11. Functions ported from ZE Browser

The classes below were ported from ZE Browser (`D:\ze browser\web\src\fx\particles\functions`), whose notes read
them from an older particles.dll (its "RE" entries) or cross-check them against VRF (its "VRF" entries). Every
class has since been read again in build 20261124 (2026-12-24: each names its functions there, in a row here or in its file). They were
chosen by a census of the game's 2,676 particle systems (`particles/**/*.vpcf` through thumbsrv's GET /particle):
the most-used classes the simulation skipped. With them the simulation runs every function of 681 system trees
(with children) where it ran 192 single files before; 1,888 trees draw sprites in their first two seconds. With
the trail and light renderers (PARTICLE_RENDER.md §8, §9) that is 804 trees and 2,185. The largest gaps left are
C_OP_RenderRopes (272 trees), C_OP_WorldTraceConstraint (213), C_INIT_PositionWarp (209), C_OP_SetVec (199),
C_INIT_CreateSequentialPathV2 (198) and C_INIT_InitFromCPSnapshot (184).

The preview's control points never move and have no orientation, so local space is world space and
C_OP_PositionLock carries by the point's move since its last run (§11.6).

### 11.1 Emission and pre-emission

| class | ZE source | behaviour |
| --- | --- | --- |
| C_OP_MaintainEmitter | 0x18010ae50, count 0x180109cb0 (`maintain-emitter.ts`) | from m_flStartTime while the step's start is inside m_flEmissionDuration (0: always), tops the live count up to trunc(trunc(m_nParticlesToMaintain, or the snapshot's / subset's count) × m_flScale); a positive m_flEmissionRate allows rate × dt plus the kept remainder; the strength is not read. Creation times start at the step's start (or the emitter's), 1/n of the rest apart, all at once with m_bEmitInstantaneously and no rate. Stop (0x180109540) clears the remainder and ends it, or with m_bFinalEmitOnStop lets it emit once more |
| C_OP_NoiseEmitter | 0x180108d90, post-load 0x180108b70, context 0x180108c10, reset 0x180108c40 (`noise-emitter.ts`, `noise_emitter_emu.py`) | the rate is value noise 0x1803666a0 at (m_flOffset + time) · m_flNoiseScale on all three axes, plus the point m_nWorldNoisePoint's place · m_flWorldNoiseScale and the machine's clock (Plat_MSTime) · m_flWorldTimeScale, into m_flOutputMin .. m_flOutputMax, below 0 as 0. One particle is due from the start (the accumulator begins at 1) |
| C_OP_ExternalWindForce | 0x180114cf0, one sample 0x1801140e0, context 0x180114080 (`external-wind-force.ts`, `op5_cases.py`) | (wind + the query's gravity · m_flLocalGravityScale, or m_vecGravityForce) · m_vecScale; in water the gravity · m_flLocalBuoyancyScale or m_vecBuoyancyForce instead. m_bUseBasicMovementGravity: the gravity counts by the movement's z / −800 and the movement's own is taken off (+0x1e0, handed over by vf 0x118 at 0x1801c0d5a / 0x1801c2832). A place that is not read from the particles is sampled once per 0.1 s; there the wind counts twice, only m_bSampleWater looks for water and the movement's gravity comes off only with m_bSampleGravity. Read from the particles: water always counts, m_bDampenNearWaterPlane fades gravity and buoyancy over the 4 units next to the plane. Query: Hammer's map view no wind (0x1807f3580), no water (0x18009db60), gravity −800 (0x1807f3350); tool scenes pet_preview_wind / _underwater / _gravity (0x18146e620, 0x18146e390, 0x18146dc50), 0 / off / (0, 0, −800) unless the Particle Editor changes them |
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
| C_OP_SetFloat | 0x18020bc70, post-load 0x18020bb00 (`operators-set-float.ts`) | m_Lerp (clamped to 0..1) of the way from the current value to the target of the set method: v, v · initial, v + initial, v · current, v + current; ramp: + lerp·(strength·dt)·v. An angle's v in degrees but for the two scales; clamped to the field's range (alpha 0..1, radius and trail length ≥ 0); a strength below 1 mixes with the initial value in 1 and 2, else with the current one |
| C_OP_OscillateScalar | 0x1801c55f0 (`operators-scalar.ts`) | field += parabola(phase)·(rate·(strength·dt)) inside a per-particle window (draws 11, 12); rate draw 1, frequency draw 0. The parabola 4r − 4r² per half turn stands in for sin(π·phase). Every draw is the table at seed + **+0x918** + k + id |
| C_OP_RampScalarLinear | 0x1801ce7c0, post-load 0x1801ce6f0 | field += (draw 0 between the rates)·(strength·dt) inside the window; with the default window every particle that has a life, past its end too; clamped to the field's range |
| C_OP_RampScalarLinearSimple | 0x1801cf1b0, post-load 0x1801cf140 | field += m_Rate·(strength·dt) while start ≤ age·rcpps(life) < end |
| C_OP_ClampScalar | 0x1801c4e30 | min(m_flOutputMax, max(m_flOutputMin, v)), strength-blended |
| C_OP_LerpScalar | 0x1801cc160 | initial → m_flOutput over [start, end] of age / (life + 1.19e-7), then the strength of the way from the current value. The dll's input pointer goes on only for a particle inside the window, so with a per-particle input the particles take the first ones' values, and the output field itself is read as already written |
| C_OP_Spin, C_OP_SpinYaw / C_OP_SpinUpdate | 0x1801d68f0, post-load 0x1801d68b0 / 0x1801d6c90 | roll (yaw) += \|2·rate\|·π·dt (2π × the rate in radians: Source's FIXME, kept; V_fmodf by a turn without a stop time), slowing over m_fSpinRateStopTime · life to the minimum; one turn taken off past ±2π, but in a step that ends after the frame when the collection keeps values to interpolate (+0x2a0, `kept-values.ts`). SpinUpdate adds min(dt, age)·strength·roll speed |

### 11.5 Fades and the endcap

| class | ZE source | behaviour |
| --- | --- | --- |
| C_OP_FadeIn | 0x1801c4180, post-load 0x1801c4150 (`operators-fade.ts`) | alpha = smoothstep(rcpps(fade time)·t)·initial alpha, t = the age, or age·rcpps(life) in 0..1 with m_bProportional. Which particles: max(0, **previous** time − creation) < fade time, in seconds in both modes. The fade time = draw 0 ^ exponent (in quarters, 0x18036be80) between min and max |
| C_OP_FadeOut | 0x180263420 / 0x180263750 / 0x180263aa0 / 0x180264050, post-load 0x1801c4890 | past life − fade time (1 − it with m_bProportional): (1 − u)·initial alpha, u eased with m_bEaseInAndOut. m_flFadeBias does nothing in the dll: the post-load takes the biased loops only when it is 0.5, where they bend nothing (0x1801c4982). Fade times 0 and 0 read as 1.19e-7 |
| C_OP_FadeInSimple / C_OP_FadeOutSimple | 0x1801c4a50 / 0x1801c4c70 | smoothstep over the first m_flFadeInTime / the last m_flFadeOutTime of the life; the way out never above the value the field has |
| C_OP_EndCapTimedDecay | 0x1801d1f60 (`op5_cases.py`) | in the endcap, everything dies once m_flDecayTime < its age; the input is evaluated outside an endcap too |
| C_OP_EndCapDecay | 0x1801d2be0 (`op5_cases.py`) | in the endcap, a particle dies when life ≤ 0 or life ≤ (time − endcap start) − endcap start |
| C_OP_LerpEndCapScalar | 0x1801cc8e0, context 0x1801cc890 (`op5_cases.py`) | from the endcap's start, the field moves from its value then to m_flOutput over m_flLerpTime + FLT_EPSILON; a vector field's x |

### 11.6 Movement and forces

| class | ZE source | behaviour |
| --- | --- | --- |
| C_OP_OscillateVector | 0x1801c5e70 (`oscillate-vector.ts`) | per axis as OscillateScalar (draws 3/8, 7/12, 9/15), × the rate-scale input; m_bOffset also moves prev; colours clamped to 0..1 |
| C_OP_MaxVelocity | 0x1801f6660 (`max-velocity.ts`) | the step pos − prev kept in [min, max]·dt, strength-blended. In a block of four with a minimum > 0 and a particle that did not move, such particles draw x and y from the thread's stream and all four get z = 0.1 − x − y |
| C_OP_PositionLock | `position-lock.ts` | 0x1801d8cb0 (post-load 0x1801d8770, context 0x1801d87e0) [D]: move of the transform input since the last run (context +4; the first run: a control point's saved position, else none) · strength, or with m_bLockRot the matrix now · the inverse of the last one (context +0x10; strength is left out of it only while the life windows run). A particle younger than dt gets age / dt. Windows run when m_flStartTime_min < 1: two draws of the thread stream per block, hold = 1 − clamp((life part − start) / (end − start)); a block with no held lane is skipped whole, else its lanes of hold 0 go through it as well (with m_flRange and m_bLockRot they move in full, 1 − r · 0). A move past m_flJumpThreshold (0: never) holds all at 1. Bit-exact, `operators2-dll.test.ts` |
| C_OP_RandomForce (force) | 0x18010f4f0 (`op5_cases.py`) | acc += lerp(min, max, r) per axis × strength, r from the thread's float4 stream (0x18036b960): x, y, z of four particles at a time |
| C_OP_TwistAroundAxis (force) | 0x180110560 (`op5_cases.py`) | acc += normalise(d − d·(axis·d)) × axis × m_fForceAmount × strength, d the unit way from the point; nothing on the axis (squares ≤ FLT_EPSILON) |
| C_OP_AttractToControlPoint (force) | 0x180110df0, post-load 0x180110a90 (`op5_cases.py`) | acc −= offset × amount / dist × dist^−falloff × component scale × strength, the falloff cut to quarters (0x18036be80), dist 1 under m_fMinimumDistance; the point's orientation turns the component scale |

### 11.7 Child systems

`system-group.ts` loads m_Children (m_ChildRef resource paths, read from the game through the same GET /particle
cache; a child that names an ancestor, nests past 16 or makes more than 64 systems is cut, an m_bDisableChild one
skipped) and steps the tree parent first, depth first. A child waits out m_flDelay on its parent's clock; an
m_bEndCap child runs only while its parent is in the endcap **[D 2026-12-24]**: 0x180038bc0 starts a child at −m_flDelay and an endcap child at
−FLT_MAX, 0x1800474a0 only adds the frame's time while it is below 0, and the stop that plays the endcap (0x18004c500) puts an endcap child at 0. A
child whose m_nDetailLevel is above r_particle_max_detail_level (0x18065ac08, default 3 = ULTRA; the Particle Editor's Detail Level writes it) is not made: none at the default. A PARTICLE_DETAIL_LEVEL input reads the setting with every value, so a running effect follows it (`detail-level.ts`). Each child is its own collection with its own seed (§1) and shares the parent's control points.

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
  volume's curve and bloom and without the env_sky. The volume: no tool scene reads one (PET_LIGHTING.md §6)
  [D 2026-12-25]. The sky is hidden in the map file: THUMBNAIL_LIGHTING.md §6.1 **[D]**.
- **What the pictures show (2026-12-23, 2,676 game systems).** 574 of 2,488 pictures were blank (no channel more than 3 from the
  background); 570 once an unnamed texture draws base_sprite.vtex. Of the 574, drawn over black and white too, 73 of them do show there and vanish on the grey, 26 are faint on anything, 147 have
  no live particle at the captured moment, 314 have particles and no pixel. Of those last: m_bInfiniteBounds systems have no
  bounds (0x18004a190), so the box stays (0, 0, 0) and the camera sits at the origin (0x180025a50 passes no previous box,
  0x1806da5a0) **[D]**; zero radius or alpha; ropes with all points in one place; lights and cables with nothing to draw.
  C_OP_RandomForce draws from a per-thread generator, so in Hammer a system with it is a little different on every render.
- **Classes.** On 2026-12-23 1,763 of 2,676 systems (452 of the 574 blank ones) ran at least one of 139 classes the port did
  not have; it has them all now. Only C_OP_ClientPhysics (3 systems) and C_OP_RenderSound are taken without doing anything: they
  show nothing in Hammer either. 180 of the schema's classes are in no system of the game. Of those, 49 are in the particles of
  the 377 workshop VPKs installed here (752 of 23,898 systems, 2026-12-24): most in C_OP_LerpVector and
  C_OP_SetControlPointToWaterSurface (one underwater overlay in some 110 maps).
  Those are ported too (§11.15, §11.16, PARTICLE_RENDER.md §15–18; 2026-12-24). The 36 initializers (§11.17) and 17 renderers (PARTICLE_RENDER.md
  §15, §19–21) that nothing of the game or of those VPKs has (many for other games: Citadel, TF, VR) came after them, and
  the 72 operators, forces and pre-emission operators of §11.18 last: all 376 function classes of the schema are ported or shown to do nothing (19 of the
  renderers). What all of them report at load is ported and checked (`function-inputs.test.ts`).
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
- Valve's asset browser shows the thumbnail its compile step renders (its framing and its moment, assetpreview 0x180025500:
  `particles/asset-preview-frame.ts`); the install's `tools_thumbnail_cache.sqlite3` holds no particle thumbnails.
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

### 11.10 Initializers read 2026-12-23 (dll 20261124)

Each class runs through the dispatch 0x1800a0e60 in unicorn (`tools/re/particles/fields_{a..h}_emu.py` over `fields_emu.py`: post-load,
context init, then the run; literal and random inputs, per particle and whole blocks) and in the port
(`initializers-fields.test.ts`), compared bit for bit. "Cases" are local runs on several seeds; the committed
`initializers-fields-*.vectors.json` hold 14 or 16 of each. All **[D]** but for the marks below.

| Class | dll | Behaviour | Cases |
|---|---|---|---|
| C_INIT_PositionWarp | 0x180145f90 (`position-warp.ts`) | position and previous one, in the point's axes at the creation time, × a vector between m_vecWarpMin / Max (random, by the time since the start over m_flWarpTime, or by a count); the previous one × m_flPrevPosScale too | 450 |
| C_INIT_PositionWarpScalar | 0x1801468d0 (`position-warp.ts`) | the same, m_InputValue's part of the way from min to max | 450 |
| C_INIT_DistanceToCPInit | 0x180153740 (`distance-to-cp.ts`) | the distance to m_nStartCP where it is now, remapped and biased into a field; m_bLOS traces (mask 0x80080). Past m_flMaxTraceLength the trace goes along the particle's normalised *position* (0x180154442) | 600 |
| C_INIT_CreationNoise | 0x180146ff0, blocks 0x180146d40 (`init-noise.ts`) | value noise of place and creation time into a field; one creation time for the run (blocks: the first block's four), the world time only per particle | 450 |
| C_INIT_AgeNoise | 0x18014cb80 (`init-noise.ts`) | the creation time goes back by noise (0x180366430) × lifetime | 450 |
| C_INIT_RemapScalarToVector | 0x18014d0d0 (`remap-scalar-to-vector.ts`) | a field onto a vector range, each part biased; positions through the point's rows | 450 |
| C_INIT_VelocityFromNormal | 0x18013cbf0 (`velocity-from-normal.ts`) | the previous position goes back along the normal at a random speed | 450 |
| C_INIT_SequenceLifeTime | 0x18014ce40 (`sequence-life-time.ts`) | the sequence's time / m_flFramerate; unknown sequences live 1 s | 300 |
| C_INIT_PositionPlaceOnGround | 0x18013b360 (`place-on-ground.ts`) | a trace along m_vecTraceDir puts the particle on what it meets, off by m_flOffset and the radius (second trace) | 485 |
| C_INIT_CreateFromParentParticles | 0x180151b60 (`create-from-parent.ts`) | at the parent's particles in turn or at random, between two for a fractional step, with their speed | 300 |
| C_INIT_NormalAlignToCP | 0x18015a480 (`normal-initializers.ts`) | an axis of the transform at the creation time | 300 |
| C_INIT_NormalOffset | 0x18015a8b0 (`normal-initializers.ts`) | a random vector added to the normal | 300 |
| C_INIT_CreateAlongPath | 0x180149b80 (`create-along-path.ts`) | at m_fT on the path; both inputs read from the collection's first value on | 300 |
| C_INIT_Orient2DRelToCP | 0x180143290 (`cp-initializers.ts`) | the angle to the point in the xy plane + half a turn + m_flRotOffset | 300 |
| C_INIT_InheritVelocity | 0x18014c480 (`cp-initializers.ts`) | the point's last step × scale; none at 100 a second or more | 300 |
| C_INIT_ScaleVelocity | 0x180145a60 (`cp-initializers.ts`) | the step × m_vecScale | 300 |
| C_INIT_RemapTransformOrientationToRotations | 0x180161a00 (`cp-initializers.ts`) | the transform's axes + m_vecRotation as normal or pitch / yaw / roll | 600 |
| C_INIT_RemapInitialDirectionToTransformToVector | 0x180160e10, blocks 0x180161090 (`transform-remaps.ts`) | the way from the transform, turned and scaled; the block path does every block of the collection and divides by the step | 285 |
| C_INIT_RemapTransformToVector | 0x180150c40 (`transform-remaps.ts`) | the transform's position remapped into a field | 285 |
| C_INIT_InitVecCollection | 0x180170a10, blocks 0x180170f20 (`transform-remaps.ts`) | one vector value for the run | 285 |
| C_INIT_InitFromParentKilled | 0x18015ef30 (`init-from-parent-killed.ts`) | a field from the parent's particles of the event | 285 |
| C_INIT_CreateOnGrid | 0x180137ce0 (`create-on-grid.ts`) | the places of a grid in turn, m_bHollow only its faces | 325 |
| C_INIT_MoveBetweenPoints | 0x18014adb0 (`move-between-points.ts`) | flies to the end point and lives as long as the way takes | 285 |
| C_INIT_ColorLitPerParticle | 0x180144700 (`color-lit.ts`) | RandomColor with the light at each particle | 300 |
| C_INIT_VelocityFromCP | 0x18014ca90 (`velocity-from-cp.ts`) | one velocity, turned by the transform, for the run | 300 |
| C_INIT_VelocityRadialRandom | 0x1801407b0 (`velocity-from-cp.ts`) | away from a point at a random speed, scaled in local axes | 300 |
| C_INIT_RemapParticleCountToScalar | 0x18014baf0 (`count-to-scalar.ts`) | the function's own running count remapped into a field | 300 |
| C_INIT_CreateSequentialPath | 0x18014f3a0 (`create-sequential-path.ts`) | the next of m_flNumToAssign places on the path (the older class beside V2) | 300 |
| C_INIT_RtEnvCull | 0x1801590b0, blocks 0x1801595f0 (`rt-env-cull.ts`) | a ray (query vf 0x80) kills by what it meets; the two paths differ about hits on another normal | 550 |
| C_INIT_SetAttributeToScalarExpression | 0x180166830, blocks 0x180167b90, post-load 0x1801667c0 (`attribute-expressions.ts`) | an expression of two inputs through m_flOutputRemap's map (0x18005a930) into a field; the block path writes every block of the collection, and its remainder is a − trunc(a / b) b instead of V_fmodf | 700 |
| C_INIT_SetVectorAttributeToVectorExpression | 0x180168b70, blocks 0x180169c60 (`attribute-expressions.ts`) | the same for vectors, colours held to 0 .. 1, optional unit length; m_flLerp is read from the collection's first particle on and held to 0 .. 1 in blocks only; blocks divide by rcpps + one Newton step and normalise by the bare rsqrtps | 700 |
| C_INIT_LifespanFromVelocity | 0x180154a60, blocks 0x180155290, post-load 0x180154a20 (`lifespan-from-velocity.ts`) | the time to what a trace along the velocity meets; traces kept in the root's plane cache +0xc8 (`plane-cache.ts`); nothing met: −1, in blocks 0 | 850 |
| C_INIT_CreateFromCPs | 0x180152be0, post-load 0x180152b00 (`create-from-cps.ts`) | the next control point for each particle, kept between runs |
| C_INIT_CreateFromPlaneCache | 0x180155ca0 (`create-from-plane-cache.ts`) | a hit of the root's plane cache; the offset, z first, turned by the normal's angles, so its z goes along the normal |
| C_INIT_RadiusFromCPObject | 0x1801621e0, blocks 0x180162270 (`cp-object-initializers.ts`) | the query's object scale through RandomRadius' code: 1 in the map view |
| C_INIT_InitialSequenceFromModel | 0x180162400 (`cp-object-initializers.ts`) | runs only with an entity on the point, which Hammer never has |
| C_INIT_SequenceFromCP | 0x1801453e0 (`sequence-from-cp.ts`) | the point's position as digits, z's first; particles without a digit die whatever m_bKillUnused says |
| C_INIT_CreateSpiralSphere | 0x180125fc0, context init and reset 0x180125fb0 (`create-spiral-sphere.ts`) | golden angle steps from the top; the walk is kept between runs |
| C_INIT_CreateInEpitrochoid | 0x1801275b0, post-load 0x180127560 (`create-in-epitrochoid.ts`) | creation time or the running count times the density as the turn |
| C_INIT_DistanceToNeighborCull | 0x180157eb0 (`neighbor-cull.ts`) | all three inputs are read from the collection's first particle on, not the first new one |
| C_INIT_InitialRepulsionVelocity | 0x18014fa60, post-load 0x18014fa40 (`initial-repulsion-velocity.ts`) | six traces; per particle the next particle traces along the last one's pushes, and m_bProportional multiplies up over the run otherwise |
| C_INIT_CreateOnModel | 0x180129da0, sampling 0x18004f580, post-load 0x180128a30 (`create-on-model.ts`, `hitbox-sample.ts`) | places in the boxes of a model (§11.13): a box at random, by volume (not of bones) or m_nDesiredHitbox / a point's x; a place from the table at twice the seed or the radical inverses 2, 3, 5; m_flShellSize < 1 puts it on two opposite sides; of m_nForceInModel + 1 tries (6 with a bias) the one farthest along the bias, with 72 units of chance. m_flBoneVelocity: the box' own move into the previous position. Sampled a hundred at a time. No boxes: the transform's place | 1,640 |
| C_INIT_CreateOnModelAtHeight | 0x18012cb50, sampling 0x18004ff80 (`create-on-model-at-height.ts`, `hitbox-sample.ts`) | the same in the boxes whose two corners lie on both sides of a height (above the point, m_nHeightCP or the water); no such box: lifetime 0. m_bPreferMovingBoxes multiplies the weight by the box' move; the bias counts from the box' half size, its mins left out (0x180050437) | 2,240, about three in ten with a box at the height |

Open and inferred:

- **The map view's ray query** (RtEnvCull): 0x1807f5b80 in hammer.dll writes normals 0 and distance 1 but leaves the hit number
  unwritten, so particles.dll reads what its own stack held: no fixed answer. The map view gives no `traceRay` and the
  port then meets nothing. The tool scenes do (`toolTraceRay` in `tool-scene-query.ts`: hammer 0x18146edc0, assetpreview 0x1806eb6d0,
  pet 0x1803ec7f0, the last two alike instruction for instruction): the plane z = 0 from either side, whatever the environment. Checked on
  the dll's code (`tool_ray_emu.py`; its lane masks are filled at start-up by 0x180008bb0). A ray from the plane itself meets
  nothing, so de_dust's dust_drift and its kind (a disc on the ground, m_bCullOnMiss) are empty in a thumbnail.
- **The thumbnails' and the asset browser's traces**: assetpreview's TraceLine 0x1806eb950 is pet.dll's 0x1803eca70 instruction for
  instruction, the world (+0x20) is 0 from the ctor (0x1806e7c2e), and pet_preview_underwater is 0 as registered (0x180014d10). So both
  scenes trace against z = 0 (`petTraceLine`), and what is placed on the ground lies there.
- PositionPlaceOnGround's code for ParticleTraceOffsetOnlyHit 0 (0x18013c79e) never runs: CS2's gameinfo.gi has 1.
- Values nothing sets in the dll: ColorLitPerParticle's blend mode outside 0 .. 4 (an unset stack value: the plain colour); RemapParticleCountToScalar's point above
  63 (the dll reads a 65th byte of its map: point 64); an unknown expression number in SetVectorAttributeToVectorExpression's
  blocks (the registers of the block before: the current value).
- **From the host**: InitFromParentKilled's `sim.eventParticles` comes from the events (§11.12); SequenceLifeTime's
  `sim.sequenceTimes` from the sheet of the definition's first renderer that has one (`particle-render/sequence-times.ts`: sprites,
  trails and ropes 0x1802c23a0, the texture override before layer 0), loaded with the system tree (`particles/tree-assets.ts`).
- `ParticleStore` keeps whole-number attributes (`isInteger`) as float32 numbers: an expression's bits written there lose what is past 24
  binary digits, where the dll keeps all 32.

### 11.11 Operators, forces and emitters read 2026-12-23 (dll 20261124)

Each is called through its own vf 0x110, after its post-load and context init, in unicorn (`tools/re/particles/op_emu.py`) and
compared bit for bit: 900 random cases per class over three seeds, particle counts of every remainder, strengths of 1 and
below; `operators-dll.test.ts` keeps 11 of each. From C_OP_CurlNoiseForce on: `op2_emu.py` with the cases of `op3_cases.py`,
300 or more per class over three seeds, 8 of each kept in `operators3-dll.vectors.json`; the operators on children in
`op4_cases.py` / `operators4-dll.vectors.json` (12 of each) and, running, `child-collections.test.ts`.

| class | address | behaviour |
| --- | --- | --- |
| C_OP_SetVec | 0x18020d1f0 | builds m_InputValue (its float parts for every particle), then m_Lerp for every particle, then goes block by block. Target by m_nSetMethod: v, v · initial, v + initial, v · dt + current, v · current, v + current; the colour fields (mask 0xc100c0) clamp it to 0..1; blended by clamp(strength · lerp); m_bNormalizedOutput multiplies by the bare rsqrtps estimate, no Newton step. Written to a scalar field every block lands on the first one's lanes; the dll also writes the last block's unused lanes there, which the port has no values for |
| C_OP_Noise | 0x1801d06c0, post-load 0x1801d05d0 | value noise 0x1803666a0 at position · scale, time · animation scale on x; noise · half + middle. m_bAdditive multiplies half and middle by dt first and adds. Roll, yaw and pitch (0x101010) take the range in degrees. The strength is not read |
| C_OP_VectorNoise | 0x1801d08d0 | three samples, at the point and at two offsets added in turn (0x180534ad0 …); additive: · dt · strength, on the previous position too when the field is the position. m_bOffset is not read by the operate |
| C_OP_DampenToCP | 0x1801de260, post-load 0x1801de240 | within m_flRange: the step's move times V_powf(distance / range, m_flScale), blended by the strength; a range ≤ 0 does nothing |
| C_OP_RemapSpeed | 0x1801ce1c0, post-load 0x1801ce190 | both inputs at least 0.001; speed = move / dt (/ 1 with m_bIgnoreDelta); an equal input range divides by 1; the alphas' output range is clamped to 0..1; the six set methods, blended by the strength |
| C_OP_SetControlPointToCenter | 0x1802815a0, post-load 0x180128000 | the middle of the box the last frame left (+0x210 / +0x21c, children merged in), or the mean position with m_bUseAvgParticlePos and any particles, plus the offset; set on this system, its parent (1) or the root (2) |
| C_OP_SetControlPointToPlayer | 0x1802810f0, post-load 0x180280fb0 | the query's vf 0x88 position plus the offset; for PARTICLE_FLASHLIGHT the radius into a component of m_nRadiusCP (0x180274420); then the axes of the query's vf 0x98 transform. The queries in hammer (0x1807f3580 / 0x1807f3560, map and tool scene) and assetpreview (0x18057dcc0 / 0x1806ea7d0) answer the origin, no radius and the identity transform their static initializers fill (hammer 0x180058ac0, assetpreview 0x180004578): the port's default without `SimHost.player` |
| C_OP_TurbulenceForce | 0x180111a90 | four octaves of the three-value noise 0x180364af0 (corner hash bytes · 0.007843138 − 1, raw fractions) times the amount, added in turn. The strength is not read |
| C_OP_TimeVaryingForce | 0x1801118c0 | from the starting to the ending force, both times the strength, by the age between the two times, clamped |
| C_OP_LocalAccelerationForce | 0x180116210 | m_vecAccel once; with m_nCP ≥ 0 times the scale point's position part by part, then turned by the point's axes (0x18035eb90). The strength is not read |
| C_OP_CurlNoiseForce | 0x1801120f0 | noise(position · freq + (rate · time + offset)) · scale · strength; by m_nNoiseType the three-value noise 0x180364af0, the curl of the table noise 0x180368670, or the way to the nearest worley point 0x180367880 |
| C_OP_PerParticleForce | 0x180113260 | m_vForce · (strength · m_flForceScale) for each particle, turned by the axes of m_nCP when that is ≥ 0 |
| C_OP_RemapDotProductToScalar | 0x1801f9bd0 | the forward axis of m_nInputCP2 · that of m_nInputCP1, · the particle's direction of travel, or · its normal, remapped into a scalar field by m_nSetMethod; m_bActiveRange leaves a value outside the input range alone. The strength is not read |
| C_OP_RotateVector | 0x1801f5b80, post-load 0x1801f5b00 | turns a vector field about an axis between the two by rate · m_flScale · dt degrees, axis and rate from one draw without the +0x918 offset; then normalized (m_bNormalize) and blended by the strength |
| C_OP_RemapCPtoVector | 0x1801fab40, context 0x1801fab20 | a point's position from the input box to the output one, component by component, for particles made between m_flStartTime and m_flEndTime; the output box turned by the axes of m_nLocalSpaceCP; method 3 adds dt · value to the initial value; m_flInterpRate goes to it over that many seconds from the point's last change. The strength is not read |
| C_OP_SetControlPointOrientation | 0x18027fe90, post-load 0x18027fe40, context 0x18027fcd0 | the axes of m_nCP from m_vecRotation (m_bRandomize: three draws at the start), in the world or on top of those of m_nHeadLocation (the same point: nothing); m_flInterpolation ≠ 1 slerps from its present axes; m_bSetOnce ignores the interpolation |
| C_OP_SetControlPointPositions | 0x18027d580 | four points at offsets in the head's axes as they were when it began, or in the world; m_bOrient hands on the head's axes; m_bSetOnce is taken back by a restart |
| C_OP_DistanceBetweenCPsToCP | 0x180280af0, post-load 0x180280a70 | the distance remapped into one component of a point of this system, its parent or the root; m_bLOS: a hit scales it by fraction · m_flLOSScale (mask 0x80080). Past m_flMaxTraceLength the trace ends at start + that length along the end point's own position vector, not along the line between them, as the dll has it |
| C_OP_SetCPOrientationToPointAtCP | 0x180284cd0 | turns m_nOutputCP to m_nInputCP (the same point: nothing; in one place: up), m_flInterpolation of the way from its present axes by the approximate slerp; the other axes from 0x18035ec20, or with m_bAvoidSingularity from 0x180274330 |
| C_OP_SetFloatCollection | 0x18020b5e0, post-load 0x18020b020 | as SetFloat with inputs evaluated once, both times the strength; angles in radians. Method 0 works out the first four particles and writes those four values to every block (0x18020b959) |
| C_OP_CalculateVectorAttribute | 0x18026a1f0 | (start + the two points and two fields, each · its scale) · m_vFinalOutputScale; a first point of −1 leaves out both; the points' offsets are not read; a normal is scaled to length 1 by the bare rsqrtps estimate |
| C_OP_NormalizeVector | 0x1801fcb90 | FLT_EPSILON added to z, rsqrtps and a Newton step, · m_flScale |
| C_OP_SetCPtoVector | 0x1801fb610 | the point's position at now, through its lerp from the previous one |
| C_OP_RemapCPtoScalar | 0x1801fa2e0, post-load 0x1801fa2a0, context 0x1801fa2d0 | as RemapCPtoVector for one component of the point's plain position; the ramp method adds to the current value |
| C_OP_RemapTransformOrientationToRotations | 0x1801fd970 → 0x1801fd5a0 | the transform's angles plus m_vecRotation into pitch, yaw and roll, or their forward axis into the normal; m_bUseQuat multiplies the quaternions, with the QAngle taken as (rotation y, z, x) |
| C_OP_RemapControlPointOrientationToRotation | 0x1801fdcb0 | m_flOffsetRot (radians) − one angle of the point's axes |
| C_OP_OrientTo2dDirection | 0x1801f47d0 | atan2 of the input's y and x + π + offset, m_flSpinStrength of the way there; x = y = 0 keeps the rotation |
| C_OP_MovementRotateParticleAroundAxis | 0x1801f54c0 | position and previous position about an axis through the transform by m_flRotRate · dt degrees, blended by the strength |
| C_OP_Cull | 0x1801d4d10 | two draws of the +0x910 stream per particle, used or not |
| C_OP_PlaneCull | 0x1801ec550 | below the plane; the offset moves it against its normal |
| C_OP_DistanceCull | 0x1801ecc00 | outside or inside m_flDistance; with a valid box of the last frame only when "the sphere touches the box" (0x18036bef0) equals m_bCullInside, so culling the outside does nothing while the sphere touches the box |
| C_OP_PointVectorAtNextParticle | 0x1801c72b0 | towards the next (previous) particle; the end one copies its neighbour's value. With m_bPrevious the interpolation input is one particle behind. A lone particle copies its block's lane 3 (previous: lane 1), past the count (0x1801c7a09): a removed particle's value, else memory nothing has set (the port keeps its own then). **[O]** an operator that writes whole blocks changes that lane too, which is not followed: every block operator would have to run on the lanes past the count, from memory nobody set. The four systems of the game with the class (smokegrenade_body_fx_trails, three weapon_tracers_rifle) have no other operator that writes the field, the normal, so there the lane is Hammer's |
| C_OP_LerpToOtherAttribute | 0x1801cd280 | between two fields into a third; a scalar goes into each part of a vector, a vector into a scalar by its length |
| C_OP_SetAttributeToScalarExpression | 0x180202ce0 | the expression · strength (comparisons without it), m_flOutputRemap's map, the six set methods |
| C_OP_DistanceToTransform | 0x1801e4f50, context 0x1801e4bc0 | works in squared distances: (d² − min²) / (max² − min²), the scale part by part first; m_bLOS (transform to particle, mask 0x80080) scales d² by fraction · m_flLOSScale, and m_flMaxTraceLength is compared with d². m_bAdditive adds the present value again, to every particle of a block of four with one in the active range. **[O]** in the last, unfilled block the lanes past the count take part in that test; their contents are not modelled, for the same reason as PointVectorAtNextParticle's. None of the game's 55 systems with the class sets m_bAdditive |
| C_OP_SetChildControlPoints | 0x1801db100, post-load 0x1801dafe0 | particles from m_nFirstSourcePoint on, onto consecutive points of every child whose definition's m_nGroupID (+0x260) is the group; the axes from velocity, normal or rotations |
| C_OP_SetPerChildControlPoint | 0x1801dcac0 | one particle per child of the group. The number is held to all children, of any group. m_nOrientationField turns the point only while m_bSetOrientation is off (that one means the velocity) |
| C_OP_SetPerChildControlPointFromAttribute | 0x1801ddba0 | the same with any attribute; an integer one gives its bits as a float |
| C_OP_ChooseRandomChildrenInGroup | 0x180289400, context and reset 0x1802892f0 | holds the group back (clock −FLT_MAX, +0x8bc bit 0x40), restarts the drawn ones (0x18003ff50 mode 0), stops the others with a kill |
| C_OP_EnableChildrenFromParentParticleCount | 0x180285760, context and reset 0x1802856f0 | holds the group back and starts a child per particle; a finished child is held back again and may start anew. A child it stopped is not started emitting again: only its clock is set |
| C_OP_RestartAfterDuration | 0x1801f4fc0, context 0x1801f4f70, post-load 0x1801f4f20 | 0x18003ff50 mode 0 on the system or the group's children |
| C_OP_InheritFromParentParticlesV2 | 0x1801f2430, the taking 0x1801f2020 | the parent particle is kept as index and id (33, 46). A kill in the parent (0x1800372f0) moves its children's indices to the particles' new places by id, a gone one's id becomes −2³¹. m_flScale and m_flInterpolation advance only with the particles that take a value; the strength is not read |
| C_OP_LockToBone | 0x1801e8910, post-load 0x1801e8710 (`lock-to-bone.ts`) | particles follow their box (attributes 14, 15) by what their place in it moved since the last fill, fading between the two life times, or lie on it (m_bRigid); a jump of the transform input past m_flJumpThreshold carries them in full; normal or pitch / yaw / roll follow by the box' turn, cur × inverse(prev), or lerp to box × m_vecRotation. Boxes of a snapshot with column 14 only hand their numbers out. The first block of four with nothing to do ends the run, and a block's unmasked lanes still turn, by the last box found |
| C_OP_RemapModelVolumetoCP | 0x18027a480, post-load 0x18027a440 (`model-volume-to-cp.ts`) | volume, size, corners, radius or surface of a point's snapshot, model or bounds, remapped onto one or two points; the cube root is V_powf(v, 0.33333334) |
| C_OP_SetControlPointsToModelParticles | 0x1801dc680, vf 0x128 0x1801dc5b0 (`set-points-to-model-particles.ts`) | points onto particles, in the children too, each carrying the collection, the particle's model and its id (§11.13) |

**The rare classes** (`rare-functions.ts`; `op2_emu.py` with the cases of `rare_cases.py`, 1,170 random cases on a last fresh seed
besides those run while porting; 4 of each kept in `operators-rare.vectors.json`). The module named holds the details.

| class | address | module, and what is easy to get wrong |
| --- | --- | --- |
| C_OP_SelectivelyEnableChildren | 0x180286050, context 0x180286040 | `child-collections.ts` |
| C_OP_ConnectParentParticleToNearest | 0x18026b950, without radii 0x180271d90 | `connect-parent-particle.ts` |
| C_OP_LockToSavedSequentialPathV2 | 0x1801f8920, post-load 0x1801f8790, context 0x1801f8820 | `lock-to-sequential-path.ts` |
| C_OP_MovementPlaceOnGround | 0x1801f05a0, post-load 0x1801f0470, context 0x1801f0520 | `movement-place-on-ground.ts` |
| C_OP_SetControlPointToImpactPoint | 0x180283e60, post-load 0x180283dc0, context 0x180283e30 | `cp-impact-point.ts` |
| C_OP_ExternalGameImpulseForce | 0x180115c60, post-load 0x180115c20 | `impulse-force.ts`; the query's list (vf 0x200) is filled by C_INIT_CreateParticleImpulse alone (vf 0x208, §11.17): the tool scenes keep one, the map view none (0x180070e00, 0x180070df0) |
| C_OP_SetGravityToCP | 0x180293200 | `gravity-to-cp.ts` |
| C_OP_DecayMaintainCount | 0x1801d39c0, post-load 0x1801d3990, context 0x180123d00 | `operators-rare.ts` |
| C_OP_ColorInterpolateRandom, C_OP_DistanceBetweenVecs | 0x1801d7fc0 (post-load 0x1801d7f10), 0x1801e3f30 | `operators-rare.ts` |
| C_OP_SetFloatAttributeToVectorExpression, …VectorAttribute…, C_OP_SetControlPointFieldFromVectorExpression | 0x180204fd0, 0x180203e00, 0x180278590 | `vector-expression-ops.ts`; the last does not read m_flLerp |
| C_OP_SetControlPointToVectorExpression | 0x1802793e0 | `cp-vector-expression.ts` |
| C_OP_OscillateVectorSimple | 0x1801c6a30 | `oscillate-vector.ts`; every particle gets the same step |
| C_OP_RemapCrossProductOfTwoVectorsToVector, C_OP_DifferencePreviousParticle | 0x1801fc610, 0x1801c6eb0 | `operators-pair.ts` |
| C_OP_RemapTransformVisibilityToScalar | 0x1801cba80, post-load 0x1801cba10 | `operators-pair.ts`; Hammer's query (vf 0xd0, hammer 0x18017ce40) always answers "all of it" |
| C_OP_MovementLoopInsideSphere | 0x1801e6c80 | `movement-loop-sphere.ts` |
| C_OP_DecayOffscreen | 0x1801d1170, context 0x1801d1160 | `decay-offscreen.ts` |
| C_OP_ControlPointToRadialScreenSpace | 0x18028a620, post-load 0x18028a500 | `cp-screen-space.ts`; m_vecCP1Pos is not read |
| C_OP_FadeAndKillForTracers | 0x1801c3be0, post-load 0x1801c33f0 | `tracer-fade.ts`; the loop never moves its position pointers on |
| C_OP_VelocityMatchingForce | 0x1801eedf0, context 0x1801eed30 | `velocity-matching.ts`; the pairs with m_bUseAABB in the box tree's order (`near-pairs.ts`: 0x18004b9a0, 0x180120f00) |
| C_OP_DistanceBetweenTransforms | 0x1801e1b50, context 0x1801e1930 | `distance-between-transforms.ts` |
| C_OP_RemapDirectionToCPToVector, C_OP_RemapVelocityToVector, C_OP_RemapScalar | 0x1801fc0b0, 0x1801fb920, 0x1801c8cb0 | `operators-remap-field.ts` |
| C_OP_Orient2DRelToCP, C_OP_RemapTransformOrientationToYaw, C_OP_SetToCP, C_OP_RemapCPVelocityToVector, C_OP_LockPoints, C_OP_MovementMaintainOffset | 0x1801f5140, 0x1801ddf60, 0x1801de5b0, 0x1801fbbd0, 0x1802683a0, 0x1801efc20 | `operators-to-cp.ts` |
| C_OP_ForceBasedOnDistanceToPlane, C_OP_CPVelocityForce | 0x180111560 (post-load 0x180111530), 0x18010f7e0 | `forces-cp.ts` |
| C_OP_RemapCPtoCP, C_OP_RemapSpeedtoCP, C_OP_SetControlPointFieldToScalarExpression, C_OP_SetControlPointRotation | 0x180283750, 0x180274750, 0x180276f80, 0x1802827d0 | `operators-cp-remap.ts` |
| C_OP_SetControlPointToHMD | 0x180018100 | an empty function; read, no case |
| C_OP_EndCapTimedFreeze | 0x1801d1970 | `operators-endcap.ts`; +0x8c1 bit 0x10 on the collection and its children (0x180046fc0); read, no case |
| C_OP_ClientPhysics (a renderer) | 0x1802ffee0 → 0x18033fed0 | the query's vf 0x280 makes its simulation; Hammer's answers −1 (hammer 0x1807f2b30), so nothing runs and nothing is drawn |

**The older operators, read again** (2026-12-23): BasicMovement and the rest of §7, SetFloat, ClampScalar, LerpScalar,
OscillateScalar / Vector, RampScalarLinear and its Simple, Spin, SpinYaw, SpinUpdate, the four fades and MaxVelocity were
computed in doubles from ZE Browser's read; they now run in the dll's float32 order. `tools/re/particles/op2_emu.py` (the
fields as a document holds them, by their schema offsets; cases in `op2_cases.py`) checks them bit for bit, about 135
random cases per class over three seeds; `operators2-dll.test.ts` keeps 12 of each.

### 11.12 Particle events

`particle-events.ts`, `particle-events.test.ts`.

- An event is a bit of EventTypeSelection_t. 0x1800372f0(collection, event, list): the event is wanted when it is in +0x8b4
  (`event-flags.ts`); then for each child in order 0x180044630(child, event, list, n), at the child's own time and at once; then the
  collection's own functions with vf 0x68 / 0x198 (ClientPhysics only); a kill removes the particles last, so the children read
  them where they were (+0x98 the list, +0xa0 its length: C_INIT_InitFromParentKilled).
- It runs after each operator, for what that operator killed. A stop that kills (0x180037f80) raises nothing.
- 0x180044630 is the ordinary emission too (event 0). An emitter runs when its vf 0x90 answers yes for a step without an event,
  or its vf 0x68 has the event's bit; those of the instantaneous emitter with m_flInitFromKilledParentParticles above 0 and of the
  continuous one with m_bInitFromKilledParentParticles are out of the ordinary step, before their strength is evaluated. Every other
  emitter's vf 0x68 is 0.
- After each emission the new particles raise 0x800 (lifetime ≤ 0), then 1 (above 0), when wanted.
- Shipped systems: 63 instantaneous and 18 continuous emitters wait for the kill, none for another event.
- The culls raise 0x400 before the kill (C_OP_Cull 0x1801d4d10, 0x1801ec550, 0x1801ecc00, 0x1801ed550), C_OP_WorldTraceConstraint 4 .. 0x20
  (0x1800fbc80, 0x1800fe0e0): `particle-events.ts`.

### 11.13 The boxes of a control point's model (dll 20261124, 2026-12-23)

Five classes place things on a point's hitboxes; all go through one record per point (entry +0xa0), filled once a step by 0x18004eaf0
(`hitbox-cache.ts`): the host's hitboxes or bones, or for a point that carries an ancestor's particle that ancestor's boxes, or, each when the
definition allows it (+0x359 .. +0x35b, default on), the point's snapshot (0x18004dd10), the collision hulls, the render bounds as one box.
The last fill's boxes stay as the previous ones. A record filled at the present time is left alone whatever is asked for, and a new one
has time 0, so nothing is filled at time 0. **[D]**

**Checks.** The dll fills and reads the record itself in unicorn, with the query, the snapshot, an ancestor and earlier records random
(`tools/re/particles/hitbox_world.py`); operators by `op2_emu.py … hitbox_cases`, initializers by `fields_h_emu.py`. Every bit equal:
LockToBone 2,400 cases over 9 seeds, RemapModelVolumetoCP and SetControlPointsToModelParticles 1,200 each over 6, the initializers as in
§11.10, 80 of them with 110 to 205 particles (more than one batch). `operators-hitboxes.vectors.json` and
`initializers-fields-h.vectors.json` keep a few of each (`pick_cases.py`). The emulator answers for the model library (0x18037eb50 …, 0x18037d660, 0x18037d870).

**The host** gives `SimHost.models` (`model-query.ts`, `SimOptions.models`): hitboxes by set, bones, hulls, render bounds, bounds, water
height. Hammer's map view (0x1807f3070 ff.) and a tool scene without a preview model answer nothing, for a point on an entity too: without
a snapshot either, the render-bounds fallback is an empty box at the world's origin, so the particles start at (0, 0, 0), not at the point.

**A particle's model on the point** (C_OP_SetControlPointsToModelParticles with C_OP_RenderModels) answers for itself: the renderer's object
(`PointObject`, `particle-render/model-object.ts`) gives hitboxes, bones and render bounds, and the renderer fills the record and moves the
point to the attachment at the end of each step, before the children's frames (PARTICLE_RENDER.md §12). `collection-frame.ts` calls
`sim.modelStep` there; it exists only while a renderer lives in a system with the operator.

Open:

- The Particle Editor's preview model **[D]** answers `models` on every point (`pet-preview-host.ts`), in the pose it plays: its triangles (11.18), a box of
  16 units about each bone (vf 0x68, pet 0x1803eace0), its hitboxes (vf 0x58, 0x1803eaf60 → 0x1803dca80: a bone's place for each box, the model's own for
  a model without bones or a box whose bone it lacks) and its bounds (vf 0x78 0x1803eb000, vf 0x1c0 0x1803eb0f0).
- CreateOnModel's m_bUseMesh **[D]** (0x18012b550, `create-on-mesh.ts`): sixteen triangles by tier0's RandomInt, one of them by area, a place on
  it, its corners skinned by their first four bones. False (no model, no triangle) sends 0x180129da0 on to the boxes for all particles.
  The corners' bones come from the asset server's `/modelanim?lod=N`. None of the 10 shipped uses sets it.
- The GPU variant of CreateOnModel **[D]** (vf 0xe0 0x180128ab0, read in full; its only reference is the slot 0x1804fc7d0, so no other
  class runs it) makes no particle. It fills a constant buffer: up to 64 hitboxes (a random pick above that) as half extents times the
  bone's scale, matrix, velocity from the box of the step before (clamped, times dt) and weight by volume, the box index from the input
  or a control point, and the count (+0xac8). The particles come from the compute shaders of `materials/dev/gpu_particles_initialize.vmat`
  and `gpu_particles_simulate.vmat` (named in 0x1800047d8, dispatched by 0x180045900 from 0x1800b7ba0), for a system with
  m_bIsGPUParticleSystem (def+0x334). Neither material, nor a shader of that name, is in any VPK of the CS2 install (all `*_dir.vpk`
  searched), so there is no program to port and nothing would read the buffer. The port runs such a system's CPU code
  instead: its own choice, not Hammer's.
- An unanimated particle model's boxes **[D]** (`particle-render/static-object.ts`, against the dlls in unicorn: `static_object_emu.py`): the
  renderer never asks for them (its object's vf 0xb8 is null, so 0x1802e1080 leaves the point alone); a child system whose point carries the
  particle does (0x18004eaf0 → 0x18004f420, the object of the wrapper's vf 0xb0). Bones (0x18004e6c0): one box of 16 units on the object times the
  inverse bind pose of its first mesh's first bone. Bounds (scenesystem 0x18004dc80): its pieces' boxes and the model's view box, by the mesh groups
  of the step before. Hitboxes (0x18004dab0): one box of the set's first size. **[O]** Its place is stack memory nothing wrote, so there is no value
  to port; the port puts it at the world's origin.
- A bone no flag of 0x538 asks for keeps the bind pose on the matrix the scene object was made with **[D]** (0x18017c190, meshsystem
  0x1800265d0 fills the array, 0x18017d6d0 writes only the bones asked for): PARTICLE_RENDER.md §12, `model-object.ts` `bindWorld`.
- The three set names that take part of a snapshot are `water` (0x6575c41c), `on_fire` (0xd44ca982) and `electrified` (0x530951e8).
- Named-value models (PM_TYPE_NAMED_VALUE_*) have no boxes in the port, nor does Hammer give any.
- Reads in front of an array (a negative box number in CreateOnModel or a named snapshot, a negative m_nFirstSourcePoint) are left out.

### 11.14 Snapshot points on a model's bones (dll 20261124, 2026-12-24)

C_INIT_InitSkinnedPositionFromCPSnapshot (0x18015d710), C_OP_MovementSkinnedPositionFromCPSnapshot (0x1802067b0) and
C_OP_SnapshotSkinToBones (0x1801eb670) put a snapshot's points on the model of their point and keep them there. **[D]**

- **Snapshot.** The "skinning" column becomes two attributes (0x180020b60): 0x1f, four bone numbers of 16 bits (0xffff: none), and 0x20, three
  weights (the fourth is the rest to 1, clamped to 0..1), with a list of bone names. A name finds the model's bone by its lower-case
  murmur2 hash (0x1800a3750); without names the numbers are the model's own. Three shipped snapshots have the column, all in
  `characters/models/shared/character_fx`. An int "hitbox" column gives one number per point; no shipped snapshot has it.
- **Matrix** (0x1800a3b10, 0x1800a2b90): box matrix · inverse bind matrix of the bone, mixed by weight, from the boxes of §11.13, now and
  at the fill before. The inverse bind is meshsystem's own (0x18003a190, 0x180030990: `particle-render/inverse-binds.ts`).
- **Init**: bone and normal velocity times the length of the step before (+0x68), not of this step, unless m_bIgnoreDt.
- **SnapshotSkinToBones**: the post-load 0x1801eb630 squares m_flJumpThreshold.
- Port: `skin-matrix.ts`, `skinned-snapshot.ts`, `snapshot-skin-to-bones.ts`; a host answers with `ModelQuery.skin`, a particle's model with
  `PointObject.skin`.

**Checks.** The three functions run whole in unicorn on random collections, models, snapshots and earlier fills (`tools/re/particles/
skin_emu.py`): 4,123 cases over two seeds, every bit equal; two more, one per seed and class, stopped in the dll on a null model
(0x18037e170). The inverse binds ran natively in meshsystem on 4,000 skeletons over two seeds, equal. `skinned-snapshot-dll.vectors.json` and
`inverse-binds.vectors.json` keep a few. Not reached by any case: the search for a model through ancestor collections, a snapshot column of
another type than its name has, the shortcuts of input evaluation the port shares with other functions, an empty collection, NaN weights, and
the freeing of temporary memory.

**Cost** (browser, 480 steps): `burning_char_prev`, the dearest for these functions, 0.02 ms a step of 0.21 ms. The dearest of the 11 systems
as a whole, `ui_mvp_winner_ace_panel`, 0.59 ms a step (p95 1.0 ms); these functions are under 0.01 ms of it.

Open:

- `/vsnap` (tools/thumbsrv/SnapshotData.cs) sends the skinning, fields 31 and 32, and `bones`.
- C_OP_SnapshotRigidSkinToBones (0x1801eaef0): `snapshot-rigid-skin.ts`, 178 cases of the dll's code (`skin_emu.py`) bit for bit. No
  shipped system uses it.
- `ui_map_mvp_fire_body` hangs its model on CP 44 while its fire reads CP 0, which nothing gives a model: the fire has a body's shape but
  stands at CP 0, beside the model. By the dll's rules that is what the file says; not compared with the game.
- The asking for a second model's bind pose (convar particle_snapshot_allow_combined_models, query vf 0x1f0) is ported as `ModelSkin.other`; only
  the game answers it.
- Bone numbers of a particle no function wrote are whatever the dll's memory held; the port has none there.

### 11.15 Initializers of workshop maps' systems (dll 20261124, 2026-12-24)

`workshop-initializers.ts` groups the eleven. **[D]**, addresses in the files' headers.

| class | init | what to know |
| --- | --- | --- |
| C_INIT_RandomTrailLength | 0x180144a10, blocks 0x1801449b0 | min + (max − min) · rand^exponent |
| C_INIT_RandomRotation, C_INIT_RandomYaw | 0x180142f80, blocks 0x180142ec0 | one code, the attribute from vf 0x128 (0x180143200, 0x180143500); per particle the strength does not count, in blocks it does |
| C_INIT_DistanceCull, C_INIT_ModelCull | 0x180156c60, 0x180156420 | a particle taken away gets the lifetime −1 |
| C_INIT_CreatePhyllotaxis | 0x180128020 | the context counts the particles over all runs |
| C_INIT_SetRigidAttachment | 0x180161cd0 | the input attribute as a place about the point, in the point's space (m_bLocalSpace), or with the point's position added |
| C_INIT_RemapInitialTransformDirectionToRotation | 0x180161560 | one angle of the transform's, in radians, off m_flOffsetRot; two ways before and from behaviour version 7 |
| C_INIT_SetHitboxToClosest | 0x18012e1e0 | a hundred particles a query, the mask decides what is written |
| C_INIT_RandomNamedModelSequence | 0x1801634d0, context 0x180163280 | names looked up once, 0x1800a0880, 64 at most |
| C_INIT_RemapNamedModelSequenceToScalar | 0x180163a60, post-load 0x180163960, context 0x1801639c0 | the same lookup |

- **Exponents.** The post-load 0x180141e50 holds the exponent to −255 .. 255 for RandomTrailLength, RandomLifeTime and RandomRadius
  (vf 0x30 of each), 0x180142e60 for the rotations.
- **The host** answers ModelCull and SetHitboxToClosest (`box-query.ts`): the tool scenes from the model's boxes (hammer.dll 0x18146b960,
  0x18146ca10; assetpreview.dll 0x1806e7ff0, 0x1806e9180), Hammer's map view refuses the one (0x1807f25b0: every particle goes) and
  answers the other with zeros (0x1807f31c0).
- A point nothing has set (entry +0x90) stops SetHitboxToClosest. The map host cannot tell: `map-effects.ts` fills all 64 points.

**Checks.** `tools/re/particles/fields_i_emu.py`: the dll's own functions, with assetpreview.dll's and hammer.dll's query code beside them.
Every bit equal: seeds 1, 77 and 311, 60 cases of each class (2,340, RandomLifeTime and RandomRadius among them), a strength of its own in the random ones. `initializers-fields-i.vectors.json` keeps nine of each.
Instructions no case reaches: the thread-local allocator's paths (gs:[0x58]) and the float inputs' inlined evaluators in ModelCull
(0x180156b14, assetpreview 0x1806e8568), DistanceCull and SetHitboxToClosest (0x18012e9a0, 0x180229c62, assetpreview 0x1806e9b9b);
CreatePhyllotaxis' roots of negative numbers (0x180128434, 0x1801284cb, 0x180128512) and a run that ends at particle 0 (0x180128465);
RemapInitialTransformDirectionToRotation without a definition (0x1801615b7) or with a transform of no known type (0x18016162c); the name
lookup's log messages (0x1800a0986, 0x1800a0ad8); the random range with particle_powsimd_random_range_exp off (0x1801237be, 0x180123950).

### 11.16 Operators of workshop maps, and named values (dll 20261124, 2026-12-24)

30 operators that systems of workshop maps use and the base game's do not (`workshop-functions.ts`). **[D]** Each module's header holds
the details.

| class | address | module, and what is easy to get wrong |
| --- | --- | --- |
| C_OP_LerpVector, C_OP_WindForce, C_OP_RemapControlPointDirectionToVector | 0x1801ccdd0, 0x180113d60, 0x1801fcce0 | `workshop-vectors.ts` |
| C_OP_MovementRigidAttachToCP | 0x1801e0d60, post-load 0x1801e0c60 | `workshop-vectors.ts`; its vf 0x98 / 0xa0 are not ported (below) |
| C_OP_DecayClampCount | 0x1801d4670 | `workshop-vectors.ts`; the first particles go, not the last |
| C_OP_ClampVector | 0x1801c5260, inputs 0x1800c1720 | `clamp-vector.ts`; the dll writes the larger vector over the smaller one where that has float parts (the thread's stack allocator, tier0 0x18019dfa0, rewinds), and clamps to what is then there |
| C_OP_CycleScalar, C_OP_OscillateScalarSimple, C_OP_RampScalarSpline, C_OP_RemapVisibilityScalar | 0x180269900, 0x1801c5bc0, 0x1801cec30, 0x1801cb750 | `workshop-scalars.ts`; on a vector field they touch x alone; everything counts as seen (vf 0xd0: 1 in Hammer and the asset preview) |
| C_OP_PercentageBetweenTransforms, C_OP_CPOffsetToPercentageBetweenCPs | 0x1801e2900, 0x1801ec0e0 | `percentage-between.ts` |
| C_OP_HSVShiftToCP, C_OP_ColorAdjustHSL | 0x180283a90, 0x18026a630 | `workshop-colors.ts` |
| C_OP_NormalLock | 0x1801fa740, context 0x1801fa690 | `normal-lock.ts`; a restart in place keeps the last matrix |
| C_OP_PinParticleToCP | 0x1801dfc40, context and reset 0x1801deae0 | `pin-particle.ts`; a broken pin stays broken until the next restart |
| C_OP_InheritFromParentParticles, C_OP_LockToSavedSequentialPath | 0x1801f1b70, 0x1801f9280 | `operators-first-version.ts`; the fades of the second have no reader |
| C_OP_ModelCull | 0x1801ed550 | `model-cull-operator.ts`; the host answers (below) |
| C_OP_SetControlPointsToParticle, C_OP_SetParentControlPointsToChildCP, C_OP_RampCPLinearRandom | 0x1801dbe60, 0x18027c910, 0x18027c620 | `points-from-system.ts` |
| C_OP_SetControlPointFromObjectScale, C_OP_RemapExternalWindToCP, C_OP_SetControlPointToWaterSurface | 0x1802808e0, 0x180292c80, 0x180287a50 | `points-from-system.ts`; the host answers (below) |
| C_OP_SetControlPointToHand | 0x180018100 | an empty function |
| C_OP_RepeatedTriggerChildGroup, C_OP_PlayEndCapWhenFinished, C_OP_SetSimulationRate | 0x180288400, 0x1802872a0, 0x180289f60 | `child-triggers.ts` |
| C_OP_SetVariable | 0x18027cae0 | `set-variable.ts`; float, vector and transform only |

**What the hosts answer.**

- The simulation rate (+0x8c4, 1 in a new collection) is read by the effect's update alone, from the root (hammer 0x18125d639,
  assetpreview 0x1808eee89): a frame's time is multiplied by what the root's last frame left there. A child's own has no reader.
- Water (query vf 0x260): none in Hammer's map view (0x18009db60). A tool scene has it only with `pet_preview_underwater` (hammer 0x18146e390,
  assetpreview 0x1806eabd0).
- Places in a model (vf 0x28): Hammer's map view answers nothing (0x1807f25b0), so ModelCull kills nothing there. A tool scene: 0x18146b960
  in hammer, 0x1806e7ff0 in assetpreview.
- Wind (vf 0x198): none in the map view (0x1807f3580); `pet_preview_wind` in a tool scene (0x18146e620).

**Named values.** SetNamedValue (collection vf 0x450, 0x180051180) sets the value on the collection and on every descendant whose definition
has the name, each in its own entry's type. C_OP_SetVariable and the Particle Editor's named points call it. A collection has three stores: *now* (+0x980), *first* (+0x968: what *now* was when the first
frame began, or the first one after a restart in place) and *last* (+0x998). At the end of a frame *now* and *last* change places
(0x1800485f1), so a value that is not written every frame alternates between the two last ones. A float input reads *now*; a vector and a
transform read it with m_bFollowNamedValue, else *first*. Conversions (0x180382f20):

- VEC3 ↔ TRANSFORM by the place alone; float → bool, integer, string and back; VEC3 → string, whose number is its first; no other pair.
- A string is "%f" without its last zeros. Read back, tier0's V_atofloat32 (0x180018bd0) gathers the digits in a double and divides by ten
  per decimal, so the last bit can differ from a correctly rounded read (`lib/tier0/atof.ts`).
- PVAL_ANY converts both ways but carries nothing over: a read gives its own type's default, the identity for a transform.

**Checks.** `op2_emu.py` with `workshop_cases.py`: 200 random cases per class on each of two last seeds, 12,000 in all, every bit equal;
`operators-workshop.vectors.json` keeps 5 to 36 of each. ModelCull and the water run Hammer's own answers. `named_convert_emu.py` runs the conversions on entries of all 33 types, with tier0's own
printing and reading of numbers: 623 cases, equal (`named-store.test.ts`). The written attributes (vf 0xf0, 0x108) were compared the same way.

Not reached by any case: an empty collection; set methods above 5; missing definitions and unmapped points in the inlined SetControlPoint, and
setting a point to the value it has; of the shared float inputs function kind 2, the attributes read in place and the heap fallback; in
PinParticleToCP a break point of −1 with some distances, and particle numbers below −1; in RepeatedTriggerChildGroup grandchildren and
a child with +0x8c1 bit 1 (the same code as 0x18004c3a0, ported elsewhere). `context_cases.py` runs
the context init (vf 0x58) and the reset (vf 0xa8) of the seven of them that keep a context over an earlier run's context, then the operator.

Open:

- InheritFromParentParticles with a negative m_nIncrement reads in front of the parent's arrays: the particle is left alone.
- MovementRigidAttachToCP's vf 0x98 and 0xa0 give the bounds of a tree that sleeps (§11.19).
- A NaN written as a string is "-nan(ind)", which reads as −0: SSE's own NaN is the negative one.

**What a class does at load, all of them.** `inputs_emu.py` gives an object of a class random values in every field and runs its post-load
(vf 0x30), its inputs' registration (vf 0x50) and its control point report (vf 0x70, whose arguments are the behaviour version and the
list). It covers the 392 operators, initializers, emitters, renderers, forces, constraints and pre-emission operators of the schema that
have a vtable, ported or not. Five classes are only bases, with a type descriptor and no vtable, so nothing can make one: C_INIT_RandomNamedModelElement,
C_INIT_RemapNamedModelElementToScalar, C_OP_RemapDistanceToLineSegmentBase, C_OP_RemapNamedModelElementEndCap and
C_OP_RemapNamedModelElementOnceTimed. **[D]**

- The post-load's ranges are in `cp-usage-clamps.ts`, written by `clamps_emu.py` (every whole-number field swept through the class' own post-load);
  ranges that follow another field are in `post-load.ts`. `buildFunction` applies both, so the simulation and the renderers read what the dll's object holds.
- Two classes register inputs only sometimes, and an input left out takes no seed: C_INIT_PositionOffset its transform (with m_bLocalCoords,
  0x180139094) and C_OP_GameDecalRenderer m_flDecalSize, m_nDecalGroupIndex and m_flDecalRotation (`registered-inputs.ts`).
- The spritecard renderers register the inputs of the texture groups that are layers only (0x1802c4d00), and an input the schema does not name
  (+0x2d38, constructor 0x1802be422, behind m_flAlphaReferenceSoftness, 0x1802c54ea). C_OP_RenderSprites' post-load makes that a random one (0x180350979), so
  every C_OP_RenderSprites takes one seed more, and the functions behind it other random numbers than without it.
- C_OP_SetFromCPSnapshot evaluates m_flInterpolation for every particle before it looks for a snapshot, then the start point, then the increment;
  C_INIT_InitFromCPSnapshot its increment (once, for the collection) and m_nManualSnapshotIndex. Their random numbers are drawn whatever follows. Point −1 of a
  vector column (reversed, past the end) is its point 3.
- On a restart in place C_OP_ExternalWindForce starts its context again, and C_OP_SetFloatCollection evaluates its input for nothing (0x18020b090): one draw.
- Snapshot and scale points clamped to 64, not 63 (DecayMaintainCount, the three emitters, RemapParticleCountToScalar and its relatives,
  RestartAfterDuration): the table of points is as long as the highest point used (0x180039f11), so the dll reads memory behind it. The port finds no
  snapshot there and the place (0, 0, 0). The same for a pair of path points that begins at 63.

`clamp_cases.py` (operators) and `fields_clamps_emu.py` (initializers) run the functions themselves with points and components out of range:
`operators-clamps.vectors.json`, `initializers-fields-clamps.vectors.json`.

### 11.17 The other initializers (dll 20261124, 2026-12-24)

36 initializers that no system of the game or of the workshop VPKs of §11.8 has, and one operator (`rest-initializers.ts`, `rare-functions.ts`).
Each module's header holds the details. **[D]**

| class (C_INIT_) | address | module, and what is easy to get wrong |
| --- | --- | --- |
| RandomScalar, RandomAlphaWindowThreshold, RandomAlpha | 0x180141ff0, 0x180142b70, 0x180142de0 | `random-range-initializers.ts`; the exponents' ranges are the classes' own |
| RandomRotationSpeed | 0x180142f80 | `random-rotation.ts`; per particle the strength does not count, in blocks it does |
| RandomVectorComponent, AddVectorToVector, OffsetVectorToVector | 0x180142410, 0x180142590, 0x18014d880 | `vector-initializers.ts` |
| ChaoticAttractor | 0x180151510 | `chaotic-attractor.ts` |
| CreateWithinCone, CreateWithinCapsuleTransform | 0x180135ea0, 0x180132d90 | `create-within-cone.ts`, `create-within-capsule.ts`; the block paths draw other numbers than the plain ones |
| PlaneCull | 0x180157560 | `model-cull.ts` |
| QuantizeFloat | 0x180165c10 | `quantize-float.ts` |
| PositionOffsetToCP, PointList | 0x18013ad80, 0x180162d10 | `position-offset.ts`, `point-list.ts`; along a path the previous position lands on another particle |
| RemapQAnglesToRotation, RemapInitialVisibilityScalar | 0x180161820, 0x180161fa0 | `remap-initial.ts`; everything counts as seen |
| SetFloatAttributeToVectorExpression | 0x18016bc90, blocks 0x18016ada0 | `float-from-vectors-init.ts`; the blocks write older particles again |
| CheckParticleForWater, SkyVisCull | 0x180148670, 0x180159ff0 | `surroundings-initializers.ts`; Hammer's queries never say sky |
| CreateParticleImpulse | 0x180164920 | `impulse-force.ts` |
| StatusEffect, StatusEffectCitadel, StatusEffectTf | 0x180163ec0, 0x180164290, 0x180164640 | `status-effect-init.ts`; nothing draws them in Hammer (PARTICLE_RENDER.md §15) |
| RandomModelSequence, SetHitboxToModel, InitialVelocityFromHitbox | 0x180145850, 0x18012ebc0, 0x18013fec0 | `model-initializers.ts`; a particle flies into the box |
| RandomNamedModelBodyPart, -MeshGroup | 0x1801634d0 | `named-model-sequence.ts` |
| RemapNamedModelBodyPartToScalar, -MeshGroupToScalar | 0x180163a60 | `named-model-sequence.ts` |
| RemapParticleCountToNamedModelSequence-, -BodyPart-, -MeshGroup-, -ElementScalar | 0x18014baf0, context 0x18014bde0 | `count-to-scalar.ts` |
| InitFromVectorFieldSnapshot | 0x18015f320 | `vector-field-snapshot.ts`; the loader (0x180020b60) makes every snapshot count × 1 × 1, so a field has one row; the three draws off the point add the stream's seed twice |
| ScreenSpacePositionOfTarget; C_OP_ScreenSpacePositionOfTarget | 0x180127e90; 0x1801c7d10; both 0x1800a40a0 | `screen-space-target.ts`; every particle gets the call's first target, and the initializer writes to the collection's count each time |

**What the hosts answer.**

- The camera (query vf 0x2e0): none in the map view (0x18009db60), a copy of the scene's CFrustum in a tool scene (hammer 0x18146e010, PET
  0x1803eb8f0, assetpreview 0x1806ea7f0). `screen-view.ts` makes it as hammer.dll 0x180c33e30 does.
- Impulses (vf 0x200, 0x208): kept by the tool scenes, not by the map view. So C_OP_ExternalGameImpulseForce does something there now.

**Checks.** The functions themselves in the emulator, 200 random cases or more per class on each of two fresh seeds, every bit equal, values out of
range included; the camera with 400 on each of two seeds against hammer.dll. The vector files keep a few of each.

- InitFromVectorFieldSnapshot with m_nLocalSpaceCP −1 turns by twelve numbers of the stack nothing has written (0x18015f77a); the port does not turn.
- SetFloatAttributeToVectorExpression's block past the last particle reads what follows the inputs in the thread's stack allocator; the port
  gives it the last particle's.

### 11.18 The other operators, forces and pre-emission operators (dll 20261124, 2026-12-24)

72 classes that no system of the game or of the workshop VPKs of §11.8 has (`rest-functions.ts`). Each module's header holds the details and
the addresses. **[D]**

| module | classes (C_OP_) and what is easy to get wrong |
| --- | --- |
| `endcap-remaps.ts` | ReinitializeScalarEndCap, RemapScalarEndCap, RemapParticleCountOnScalarEndCap, RemapScalarOnceTimed, LerpEndCapVector; of the ones that write once, only RemapScalarOnceTimed starts again with a restart in place |
| `between-transforms-rest.ts` | CylindricalDistanceToTransform, PercentageBetweenTransformsVector, PercentageBetweenTransformLerpCPs, RemapDistanceToLineSegmentToScalar, ..ToVector |
| `scalar-steps.ts` | RampScalarSplineSimple, QuantizeFloat, DirectionBetweenVecsToVec, RemapTransformVisibilityToVector, RemapTransformToVelocity, GlobalLight, DragRelativeToPlane (a plane by the point's height alone) |
| `vector-steps.ts` | LerpToInitialPosition, RemapVectorToRotations, RemapGravityToVector, ChladniWave |
| `particles-from-others.ts` | ReadFromNeighboringParticle, InheritFromPeerSystem, PinRopeSegmentParticleToParent, LockToPointList |
| `points-from-measures.ts` | RemapDotProductToCP, RemapAverageScalarValuetoCP, RemapBoundingVolumetoCP, QuantizeCPComponent, SetControlPointToCPVelocity, SetControlPointOrientationToCPVelocity, RemapVectortoCP, SetCPOrientationToDirection, DriveCPFromGlobalSoundFloat, SetControlPointPositionToTimeOfDayValue, SetControlPointFieldToWater |
| `points-by-chance.ts` | SetControlPointPositionToRandomActiveCP, SetRandomControlPointPosition |
| `ground-orientation.ts` | SetCPOrientationToGroundNormal |
| `count-and-life.ts` | RemapParticleCountToScalar, LazyCullCompareFloat, LagCompensation, SequenceFromModel |
| `model-followers.ts`, `named-model-elements.ts` | MoveToHitbox, ModelDampenMovement, RemapAverageHitboxSpeedtoCP; the six RemapNamedModel… |
| `pair-forces.ts`, `near-pairs.ts` | ParentVortices, IntraParticleForce |
| `density-functions.ts`, `density-grid.ts` | DensityForce, Diffusion, RemapDensityToVector, RemapDensityGradientToVectorAttribute |
| `screen-space-target.ts`, `screen-space-edge.ts` | ScreenSpacePositionOfTarget (one code with its initializer, §11.17); ScreenSpaceDistanceToEdge, ScreenSpaceRotateTowardTarget |
| `skinned-path.ts`, `vector-field-operator.ts` | MovementMoveAlongSkinnedCPSnapshot, VectorFieldSnapshot |
| `multi-segment-snapshot.ts`, `model-surface-snapshot.ts` | the two snapshot generators |
| `user-event.ts`, `teleport-beam.ts`, `rt-env-cull.ts` | SetUserEvent, TeleportBeam, RtEnvCull |
| `light-source.ts` | UpdateLightSource; `light-source-renderer.ts` hands its light to the scene |
| `rest-functions.ts` | RemapVectorComponentToScalar 0x1801f4670 (the code of an operator ported before) |

**Silent, from the code.** C_OP_Callback is a renderer whose draw (vf 0x118) is 0x18001fed0, `return 0` (`renderer-classes.ts`).
C_OP_ForceControlPointStub's operate is the empty function 0x180018100; it only reports its control point as used.

**Valve slips, kept.** LazyCullCompareFloat compares m_flComparsion1 with itself. RemapDensityToVector reads the grid at the particle's world
place. The density smear takes the z cells from the y of the particle's box, and a second block of four particles puts down the colours of the
first. ParentVortices' m_bFlipBasedOnYaw turns the place, not the spin. SetUserEvent: only the first one of a system sees its own bit.
The model surface generator leaves out the last triangle. The segment display repeats its first character behind a short text. Many read no
strength, and InheritFromPeerSystem's m_nIncrement, PinRopeSegmentParticleToParent's m_flInterpolation and MoveToHitbox's m_transformInput have no
reader.

**What the hosts answer** (query vtables: map view hammer 0x181753638, tool scenes hammer 0x181a42b10, assetpreview 0x180c20b00, pet
0x18069d540).

| vf | asked by | map view | tool scenes |
| --- | --- | --- | --- |
| 0x18 light | GlobalLight | white | black |
| 0x78 model bounds | VectorFieldSnapshot | 0 | the point's model |
| 0x80 rays | RtEnvCull, ground normal | the map | the tool scene's |
| 0xc0 sequence | SequenceFromModel | −1, rate 1 | the same |
| 0xd0 visibility | RemapTransformVisibilityToVector | 1 | 1 |
| 0xe0 model | the named elements | none | the model on the point |
| 0x1a0, 0x1a8 sound | DriveCPFromGlobalSoundFloat | 0 | 0 without a sound event that sets it (0x18146e290); no sound event runs in the browser |
| 0x1b8 time of day | SetControlPointPositionToTimeOfDayValue | the default handed in | the same |
| 0x1c8 water | SetControlPointFieldToWater | whether the place is below 0 (0x1807f37c0) | the same function |
| 0x250 grid size | VectorFieldSnapshot | 32 | 32 |
| 0x268 gravity | RemapGravityToVector | one everywhere | the same |
| 0x2e0 camera | the ScreenSpace ones | none: position 0 | the scene's own (`screen-view.ts`) |

UpdateLightSource makes its light in the collection's scene (scene system vf 0x130, desc +0x98 place, +0x4 colour, +0x1c range). In the browser a
particle light reaches the background map of the tool scenes, as those of the light renderers do.

**The triangles of a model** (ModelSurfaceSnapshotGenerator, `model-triangles.ts`). 0x18028ea80 walks every mesh of the CModel (+0x70 / +0x78): all
levels of detail, whatever the mesh group, in the model's order, and of each the triangle lists of its draw calls (mesh +0x200, meshsystem
0x180029ff0). Bones, scale and the point's place do not come in. thumbsrv gives one level at a time, so the eight are asked for once per model
and joined by mesh number. The model of a point (0x1800a1200) needs an object on it: a particle's (SetControlPointsToModelParticles), whose model
answers, or the Particle Editor's preview model, which 0x18002a840 puts on a listed point with an attachment type other than worldorigin (8, a
new point's; the editor showed absorigin there before) (`pet-cp-attach.ts`). Hammer's map view has none. A named value holds no model in any
host here: the stores carry floats, vectors and transforms. Sample: `tools/re/particles/pictures/model_surface.vpcf`.

**The points of the Particle Editor on its preview model** (pet_20261124.dll; `pet-cp-attach.ts`, `pet-attach-place.ts`, `pet-preview-pose.ts`,
`pet-preview-host.ts`).

- Where (0x1803e9700): types 0, 1, 9, 10, 14, 15 the model's place moved by the point's values; 4 and 5 the named attachment moved by them; 7 above the
  model, by the top of its box; 13 the middle of its box, without the values; 2, 3, 6, 8, 11, 12 leave the point alone. The box is that of the model's
  physics (0x1800ba660), else its view bounds, else its hull bounds (0x1800ba520).
- When: a new collection sets every point the system reads to its definition's initial value (0x1803dacd0), then each listed point (0x180059240 →
  0x18002a840). Attached points are placed again before every frame (0x180111760), so the model's animation carries them and what an operator
  wrote there is gone. An edit (0x180059530) sets the point's own values first; one of a type that is left alone stays on those.
- The model plays the session's sequence (at first its default one, looped, at rate 1; 0x180058690, PARTICLES.md): from the start with a new or edited system or a new model, not with Restart Sim
  (0x180019d10). A frame takes 0.3 s at most (0x1803e1680) times the rate, the particles 0.1 s of it (0x18010e3c0). Its scale is the client's
  answer (engine2 0x1801fa130 → client 0x180b68fb0): 1 for every model.
- The query: hitboxes on their bones (0x1803dca80), a box of 16 units a bone (0x1803eace0), no hulls (0x18001bf70), bounds over the meshes shown (0x1803c1c00).
  C_OP_RemapModelVolumetoCP reads the model's own bounds and hull volume (particles 0x18037d660, 0x18037d5a0, 0x18037d870) instead.
- [browser] A model arrives after the system has started; its points are set again then.
- Checked: `pet_attach_run.py` runs the dlls' own code in-process: places, bounds, volumes, bones and attachments bit for bit on four seeds.

**Checks.** `op2_emu.py` with `rest_cases.py`, `skin_emu.py` and `generator_cases.py`: 200 or more random cases per class on each of two fresh seeds, every
bit equal; `operators-rest.vectors.json` and `generators.vectors.json` keep a few of each. `emu_base.py` runs a dpps with a
rip-relative operand too. A number printed with a fixed count of decimals rounds an exact tie to the even digit (`printf-f.ts`; tier0 loaded
natively, where the old vectors came from an emulator that rounds it up).

Open:

- Where the Particle Editor moves an attached point (0x1803e9700): `particles/pet-attach-place.ts`, the box of the model `particle-render/model-physics.ts`.
- VectorFieldSnapshot with attribute −1 and m_bSetVelocity reads a mask word in front of the attributes' pointers (+0x2d0): 0 does nothing, any other is taken for an address and crashes Hammer (not ported).
- The segment display's masks outside ' ' … '}' are function addresses that move with where the dll is loaded: dark here.
- IntraParticleForce with more than 1024 particles and m_bUseAABB adds its pairs in the order Valve's threads finish.
- SetUserEvent with a falling event that kills: the rising list names the particles after the removal (`user-event.ts`).
- A vector written into a scalar field that an input reads in the same step **[D 2026-12-25]**: closed for every function. The evaluator
  0x18005ad30 answers a float input of type 0x15 or 0x16 without a map (not a vector, rotation or whole-number field: masks
  0xf00200004800, 0x101030) with a pointer into the field, so whoever reads it finds what the function has written so far; a vector
  input's float parts are such pointers too, copied four lanes at a time when the first is asked for (0x1800bf090, 0x1800bf810). Ported once
  in `input-range.ts`. CreateWithinCapsuleTransform (0x180132d90) and CreateWithinSphereTransform (0x18012ffe0) read their speeds after the
  place per particle, before it in blocks (0x180133ee0, 0x180131110). Compared with the dll's own code by `live_cases.py` and
  `live_init_emu.py` (tools/re/particles): the operators, and the initializers of the `fields_*`, `attr` and `shape` harnesses.
- MovementMoveAlongSkinnedCPSnapshot: a first point without any of the model's bones goes by what the stack held; here by itself.

### 11.19 The sleep of effects nobody sees (dll 20261124, hammer.dll 20261112, 2026-12-24)

`dormancy.ts`, run by `system-group.ts`; every view of an effect says what it saw with `viewDrawn`.

- Every draw of the root (0x180042780) puts off its sleep to m_flNoDrawTimeToGoToSleep seconds from now (+0x920; 8 by default, below
  0: 65536), and so does the effect's first update (0x18125b94b).
- The particle manager's update 0x18125b820 puts an effect to sleep once that time has come, unless it has no particle alive or is
  in its endcap. The host could keep it awake (vf 0xb0); Hammer's answers 0 (0x18009db60).
- Asleep (0x180048680, +0x8bc bit 8) no frame runs and its definitions count one collection less (CONCURRENT_DEF_COUNT). The frame
  after the next draw goes on where it stopped, with that frame's time alone.
- PositionLock, LockToBone, MovementRigidAttachToCP and MoveToHitbox say where the particles would be meanwhile (vf 0x98, 0xa0): a tree
  with one of them has its bounds follow every frame (0x180048ee0), so it is seen where its point has gone.
- [browser] "Drawn" is the bounds against the view's frustum.
- The other writers of +0x920, on the root alone **[D 2026-12-25]**: StartEmission (0x18004c720) as a draw does. StopEmission's fourth argument
  (0x18004c500): now + 10 at least. StopAfterCPDuration (0x180282170), PlayEndCapWhenFinished (0x1802872a0) and the Particle Editor's
  forced restart with the endcap (pet 0x180113f70) pass 1; the operators that stop a child (0x180285760, 0x180286050, 0x180289400) do too, where it
  does nothing; Stop Sim, the restart in place (0x18003ff10) and 0x18004a020 pass 0. A stopped effect is in its endcap, so it does not
  sleep anyway: the time counts once something starts it again. SetControlPointSnapshot's fourth (0x180036710) would do as a draw does; every caller
  passes 0, so there is nothing to port: particles.dll at 0x180039e94, 0x18003b11b, 0x18003ec11, 0x1800470bc, 0x18028daab, 0x18028fac6, its own recursion
  at 0x18003686b, and MultiSegmentDisplaySnapshotGenerator (0x180290e90), which clears r9d at 0x180292765 for its call at 0x180292779; pet.dll (0x1803dacd0);
  hammer.dll (0x1807f27d0).
