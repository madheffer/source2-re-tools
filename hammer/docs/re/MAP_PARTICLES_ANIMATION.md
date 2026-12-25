# Particle effects and model animation in the map views

hammer.dll build **20261112** (Ghidra/ReVa). [D] = read in the decompile, [I] = inferred, [V] = read by
ValveResourceFormat (no engine reversing). Starts from TOOLBAR.md Appendix D §3 (Show Particles,
RestartParticleEffects) and §4 (model animation); this doc does not repeat what is settled there.

Port: `web/src/features/map-particles/`, `web/src/features/model-animation/`, `web/src/lib/vmdl/model-anim.ts`,
thumbsrv `GET /modelanim` (`tools/thumbsrv/ModelAnim.cs`).

---

## 1. CParticleHelper

### 1.1 Which entities

`HelperFactory_particle` 0x1807f2600, registered at 0x180052387 for the FGD helper **`particle`** (tier 1,
flags 0) [D]. In CS2's FGD only **info_particle_system** has `particle()` [D: fgd.json scan]. The vtable
0x1817530b8 is shared by 3 classes [D]; the other FGD particle helpers are `particle_rope`
(path_particle_rope_clientside) and `helper_particle_glow` (env_particle_glow). They have their own factories
and were not reversed here (gap, §4).

Factory [D]:
```
key = "effect_name"; if helper has args: key = args[0]        # +0xb0, the key naming the effect
h = alloc(0x308); CBaseHelper ctor; +0xa8 = 1
+0xb8 = 0 (effect resource), +0xc0/+0xc8 = 0 (instance slots), +0x2d8 = -1, +0x2e0..+0x2f0 = 0
+0x2fc = -1 (data_cp), +0x300 = -1 (tint_cp)
memset(+0xd8, 0, 0x200)          # 64 control-point entity handles
+0x2f8 = 1                       # the seed every instance is created with
```
Writers of +0x2f8 [D] (2026-12-11; a scan of every `mov [reg+0x2f8]` in hammer.dll's .pdata functions, then the
CParticleHelper family's: vtables 0x1817530b8, CParticleRopeHelper, CEnvParticleGlowHelper 0x181def9f0): the base ctor
0x1807f1dd0 (`mov dword [rdi+0x2f8], 1` at 0x1807f1e9e; also run by the rope ctor 0x180198700 and the glow factory
0x180112520), this factory (0x1807f2746, = 1), and CEnvParticleGlowHelper's key refresh 0x180112a10 (0x180112c09,
= 2) only when its type +0x348 is 1, which the glow factory sets for the helper name `helper_env_sun`; no class in
CS2's FGD has that helper (fgd.json: 0 uses). No vtable method of the three classes writes it otherwise. So in CS2
the seed is 1 for every particle, rope and glow helper (was [I]: "no other writer found"). Port already matched
(`map-particles/map-effects.ts` SEED = 1); test `map-particles/particle-helper.test.ts` (helper_env_sun is no
particle helper here, so nothing reaches seed 2). Runtime behaviour unchanged, no perf check needed.

### 1.2 Keyvalues: `SetDefinitionByName` 0x1807f4230 (vf15) [D]

Called per keyvalue (name, value):
- **key == +0xb0** (effect_name): stop and destroy every instance (0x1807f2bc0); empty value → release the
  resource; otherwise load `<value>` as a `vpcf` resource (`0x66637076`) and, when loaded, start it (0x1807f2a60:
  per slot seed = +0x2f8, create the instance 0x1807f27d0, then vf 0x238 refresh). Then reads `effect_configuration`.
- `snapshot_file` (vsnap resource, +0x2e8/+0x2f0) and `snapshot_mesh` (0x1807f5910): **not ported** (§4).
- **data_cp** = clamp(atoi, -1..64). The old data CP (if any) is set to the fixed value `"0 0 0"`, or to
  `tint_cp_color` when tint_cp names the same CP; then +0x2fc = new, and CP[+0x2fc] = `data_cp_value`.
- **data_cp_value**: CP[entity.data_cp] = value.
- **tint_cp** / **tint_cp_color**: the same with the roles swapped.
- **cpoint%d** (exactly, `%n` at the string end): `0x1807f53e0(i, value)`.

`0x1807f55b0(cp, "x y z")` [D]: `sscanf("%f %f %f") == 3` else nothing; for cp in 0..63 in every slot: type
(slot+0xd8+cp*0x28) = **2**, value at slot+0xf0+cp*0x28, entity 0, then re-apply (0x1807f4890). So a colour
goes in as 0..255 floats.

`0x1807f53e0(cp, targetname)` [D]: entity = `0x18092b9e0(world, name, 0)` (empty name → none); unchanged →
return 0. For cp < 64 in every slot: type = **1**, entity = it, re-apply. The handle is kept at helper
+0xd8+cp*8 (0x18086d100 tracks it). vf26 0x1807f3fb0 re-resolves `cpoint<N>` when that entity changes (param 1)
or re-applies everything (0x1807f3810) on other changes; vf71 0x1807f52f0 re-resolves all 64.

### 1.3 Applying the control points (0x1807f4890 per CP, 0x1807f27d0 / 0x1807f3810 / 0x1807f4f80 all 64) [D]
```
type 0 (default):  CP0 -> SetControlPoint(slot+0x68, inst, 0, slot+0xb0 /*the helper's object*/, attach 1)
                   CPn -> 0x1812593f0(prop, inst, n)   # removes the CP's binding: the effect keeps / sets it
type 1 (entity):   entity != 0 -> SetControlPoint(…, n, &slot[cp].entity, attach 1)   else as type 0
type 2 (fixed):    0x1812574a0(inst, n, &value) -> inst+0x20 vf 0x88 (SetControlPointPosition)
```
`start_active` is never read by the helper: its only reference is game code (0x18153ed20) [D], so the editor
always plays the effect.

Instance slots (+0xc0/+0xc8) [D, 2026-12-19]: `0x1807f5f80` keeps one particle instance per instance path of the
entity (`0x180861040(entity, out, 2)`; a plain entity has one path), matched by a MurmurHash2 (seed 0x3501a674) of
the path's id list: a kept path keeps its running instance, a new path gets one (0x1807f2300), a gone path's is
destroyed. It lists no path while +0x9c is 0; +0x9c (1 from the CBaseHelper ctor 0x18081f650) follows the draw test
vf 0x158 = 0x1807f5b60 (CBaseHelper vf43 0x180820c00 and Show Particles): 0x180820290 / 0x180820d20 set it through vf
0x150 and call vf 0xd8 0x1807f4870, which rebuilds the slots when it changed (also vf9 0x1807f37f0 on attach). So an
effect is dropped while hidden and starts over when shown. Port: the effects come from `drawnNodes` (instance copies
with path-stable ids, features/instances) keyed by node id, and `MapParticles` mounts one only while `shown`.

### 1.4 Drawing

- `CParticleHelper::vf2` 0x1807f4a40 [D]: per slot only updates the instance's scene object layer flags
  (0x18085f5a0); the helper draws no placeholder of its own. What shows when no effect runs is whatever the
  class's other helpers draw (info_particle_system: `editormodel("models/editor/cone_helper_xyz.vmdl")`).
- `vf43` 0x1807f5b74 = `CBaseHelper::vf43() && ShowParticles` (TOOLBAR.md D §3).
- `vf25` 0x1807f5f50: if vf 0x238 then re-apply all CPs.

### 1.5 Restart (TOOLBAR.md D §3) — `FUN_1807f4f80`

Destroys every instance (0x1807f2bc0), then per slot: seed = +0x2f8, `0x181258fd0(prop, def, seed)` (new
instance), the 64 CPs applied as §1.3, vf 0x238.

### 1.6 Port

| what | where |
|---|---|
| helper key, CP kinds/values from the keys in order (§1.2), CP positions (§1.3), restart targets | `features/map-particles/particle-helper.ts` (+ test) |
| one running effect per entity shared by the 3D views: game system tree, `ParticleSystemGroup` with seed 1 and the helper's CP array; advance once per frame (first view of the frame); restart = the sim's own same-seed restart | `features/map-particles/map-effects.ts` |
| per view: the Particle Editor's renderers, compiled in parallel, updated per camera | `features/map-particles/components/MapParticleEffect.tsx` |
| which entities: the class's `particle` helper, node drawn (hidden / cordon / view filters), Show Particles on; 3D views only | `features/map-particles/components/MapParticles.tsx`, mounted in `viewport/components/Scene.tsx` |
| `HammerEditorSession/RestartParticleEffects` (selected particle helpers, else all) | `features/map-particles/map-particles-commands.ts`, registered before the toolbar in `app/register-commands.ts` (the toolbar's no-op is gone) |
| shared CP array option | `features/particle-sim/system-group.ts` `GroupOptions.cps` |

Show Particles stays the toolbar's settings flip. Hidden effects unmount; showing them again starts them over,
which is the restart Cmd_ToggleShowParticles does when it turns the flag on. Hammer keeps simulating hidden
effects, but since showing restarts them, that progress is never visible.

Cost: only mounted (drawn, shown) effects tick, once per frame across views; the 3D views already repaint
every frame.

---

## 2. Model animation

### 2.1 The flag — DAT_18273899c [D]

Only `Cmd_ToggleModelAnimation` 0x180123720 writes it; the other references only read it (FUN_18142e3e0,
AppRunFrame 0x180127050, the shader constant in 0x1801773f0, the toolbar/menu check state 0x1801c78e0). The
byte is 0 in the image (.data, read-memory) → **off at start**. `config/hammer-settings.ts` had `true`; it is
now `false`.

### 2.2 Which sequence plays

`CModelHelper::vf15` 0x1807eb300 (keyvalue changes) [D]:
- a key whose FGD variable has metadata **`is_preview_animation`**: unless 0x1807ebe50, set the animation
  (0x181439910) to `previewAnimation(entity)` (0x1807e3eb0);
- **`defaultanim`**: unless 0x1807ebe50, set the animation to the value;
- **`use_animgraph`**: if not 0x1807ebe50 → the preview animation, else "" (the graph plays).
- type-0x53 (`animgraph_enum`) / 0x54 (`animgraph`) variables go to the instance's **legacy AnimGraph1** parameters /
  graph (0x18142cea0 / 0x18142c770, resource type `vanmgrph`): no CS2 class has such a variable and CS2 ships no
  vanmgrph, so there is nothing to port (§16).

Which key wins [D] (2026-12-16; was [I] "the key applied last wins, here `defaultanim`"): a new helper gets every
key from CMapEntity vf 0x7d8 (0x180856ee0), which calls the helper's vf 0x78 once per tool attr, absent keys with "".
The attrs come from vf 0xe8 (base attrs), then BuildGameDataToolAttrs 0x180835180: the class's GDclass variables in
order (row list 0x180841b50, `FUN_1806a6a00(gdclass, i)` for i < +0x30), then one per entity_properties key that no
row names. The `model` row reaches 0x1807ef560 with the name the factory already loaded, so it makes nothing.
No CS2 class has a `defaultanim` variable (fgd.json: only prop_dynamic, _override and _ornament have preview variables,
rows 47-50), so an entity's `defaultanim` key comes last and wins, even when empty (SetAnimation("") → the default). An
edit runs vf15 for the changed key only, so a preview key edited after `defaultanim` switches to the preview animation
until the next load.

Model key, helper re-creation, undo [D] (2026-12-16; was "Not ported: an edited `model` key restarting the new instance
at "" (its +0x588 / +0xb0 / +0xb1 conditions were not read), and whether undo / redo reach vf15", with an [O] reading
resourcesystem vf 0x278's second argument as "wait for the load"):
- **The bytes.** The ctor 0x1807e1c30 sets +0x588 = 0, +0xb0 = +0xb1 = 0, +0x568 = "preview_model", +0x578 =
  "preview_clip". HelperFactory_model 0x1807e46e0 (0x1807e4c24..0x1807e4cc5): +0xb1 = 1 when the helper's first
  argument is non-empty and none of the six keywords (0x1821deb30: static, fixedbounds, castshadows, nobounds, posable,
  postocclusionquery; the model is that argument), or when the helper block has KV3 `preview_modelname`; else 0 and the
  model is the entity's `model` key. +0xb0 = 1 for `editormodel` or the block's KV3 bool `editorobject`. +0x570 = the
  model name for `editormodel` only. FUN_1807ea3d0, the only writer of +0x588 = 1 (and +0x590 = the source key), runs
  for the block's `model_from_key` (source_key + value_to_vmdl). No CS2 helper block has `preview_modelname` or
  `model_from_key` (fgd.json, checked by helper-anim.test.ts).
- **0x1807ef560** (vf15, after the early-returning keys): with +0x588, +0xb0 and +0xb1 clear, a `model` key names a
  model; a `preview_model` key (+0x568) whose value differs from +0x570 (V_stricmp_fast) is stored there and names a
  model. The current instance's resource name and the new one go through FUN_18139f930: empty or rejected names give
  the id (0, 0), others (FUN_18139e910 = MurmurHash64B of the fixed name, seed 0xedabcdef; the ids match CS2's
  compiled ExternalReferences) plus the extension token. A different id calls 0x1807e9ed0(name, +0x140, no default,
  no source): the old instance is destroyed; a name with no extension or `mdl` gets `.vmdl` (FUN_18139fb90 →
  FUN_18139fd10), any other is checked as it is (FUN_18139fa50), both through FixupResourceNameExt 0x18139f140 with
  vmdl; a rejected name leaves no instance. The new instance (0x180983250 → 0x181435dd0 with no default, so +0x2a0 is
  "") is emptied by FUN_181439ab0 (+0x2a8 = ""): the helper's `defaultAnimation` argument is gone for good.
- **resourcesystem vf 0x278** = 0x180016540 (CResourceSystem vtable 0x180065348, resourcesystem.dll 20261124,
  disassembled): look the id up (0x180012d90); if it is missing and the flag is set, log "WARNING: %s resource '%s'
  … requested but is not in the system. (Missing from from a manifest?)" and call 0x180017da0 (acts only with
  ExitOnResourceLoadFailure); then 0x1800178e0 creates or returns the handle. The flag means "warn when missing", not
  "wait". vf 0xb0 (0x18001aa80) opens a load scope, vf 200 (0x18001ac10) queues it (+0x2ac0) and runs the blocking
  loop 0x18001a660 only after PreShutdown (+0x2dec); vf 0x188 (0x180017330) is the handle's status (3 = loaded).
- **Edits.** SetKeyValue 0x18083e430 runs CMapEntity vf267 0x180898bb0 only when the value changed (V_stricmp_fast).
  When the key's FGD variable is a model variable (a resource / resource_name whose innermost subtype token is `vmdl`,
  FUN_1806b0ef0; gameunitclass, gameitemclass, vdata_choice, subclass_choice unless KV3 `can_change_model` is false;
  any other type when it is true) and +0x1821 is clear (ctor 0x180811600 clears it; only Cmd_RandomizeChoices sets it,
  then makes the helpers itself, 0x18089a9d0; the browser has no Randomize Choices yet, and a port of it calls
  `markHelpersRemade`), the helpers are made again (CreateHelpers 0x1808991e0 → vf 0x7d8, the
  key pass above); then CMapGameDataNode vf267 0x1808289f0 hands the key to each helper's vf15.
- **Undo / redo** (CUndoHistory::vf2 0x18152bca0): CopyFrom 0x1808977e0 → 0x180833fc0 sets the snapshot's keys through
  SetKeyValue; then IUndoable OnUndoApplied 0x1808561a0 drops the helpers (0x180869070 keeps only those whose vf 0x1d0
  bit 0 is set; CModelHelper's is 0) and calls CMapEntity vf 0x7d0 0x180898ba0 = CreateHelpers(…, 1). The restored
  node's model helper is a new one.

Port: `helper-anim.ts` (`helperCreated`, `helperAfterEdit`, `remakesHelpers`), `model-resource-id.ts`,
`history-restore.ts` (marks the props an undo / redo puts back), held per node in `use-animated-pose.ts`; tests in
`helper-anim.test.ts`.

`0x1807ebe50` [D]: the model has an anim graph (0x1810aa750) and the entity's `use_animgraph` is true. The graph is the
legacy **AnimGraph1** the sequence container holds (model+0x350 vf 0x18), set from the model keyvalue
`anim_graph_resource`, never the model's AnimGraph2 (§16); no base CS2 model has that keyvalue, so in CS2 the test is
always false and `use_animgraph` never stops a sequence.

`0x1807e3eb0` previewAnimation [D]: over the class's variables with `is_preview_animation`, the non-empty value
with the highest `preview_animation_priority` (`iBest < prio`, start -1) [D]. The priority is read with KV3 GetInt 0x1813ef880, default 0 (`xor r8d` at 0x1807e3f7c), so a missing or null priority reads 0. 0x180097eb0 converts by KV3 type: bool → 0/1, int64/uint64 → low 32 bits (a uint64 of subtype 0x1b → 0), double → cvttsd2si, string → tier0 V_StringToInt32(s, 0, 0, 0, 0x200). The tier0_20261112 V_StringToInt32 was run under unicorn. It skips C whitespace, takes one optional sign and the decimal digits up to the first other character. No digits, or a value outside int32, gives the default; "" gives 0. The value's KV3 type is the one tier0 gave it when the FGD parser loaded the `{ }` block with LoadKV3Text_NoHeader (calls at 0x1806a857d for class metadata and 0x1806ae5f0 for variable metadata). That loader was run under unicorn too (source2-re-tools hammer/tools/re/kv3_text_emu.py):
- A quoted value is a string.
- true / false / null in any case are bool / null; inf, -inf and nan in any case are doubles (not "-nan", not "infinity").
- A word made only of digits, `+ - . e E` is a number, and any other word fails the load ("Invalid value"). A number with only an optional leading sign and digits is an int64. Below the int64 range it is clamped to int64 min. Above it, it is a uint64 (subtype 0x17, so GetInt takes its low 32 bits), clamped to 2^64 − 1. "-" alone fails.
- Every other number is a double and must parse whole: "1.", ".5", "00.5", "5.e3" parse; "1.2.3", "1e", "5-" fail.

Port: `scripts/sync-game.mjs` records the type of each unquoted metadata value in fgd.json (`metaTypes` on variables and classes, `flatMetaTypes` for the merged class metadata; no entry means a string). It warns about a word tier0 would fail on; the CS2 FGDs have none. `kv3WordType` / `kv3GetInt` / `stringToInt32` live in `lib/kv3/kv3-scalar.ts`. The CS2 FGDs carry the unquoted priority `2` (int64) three times.
CS2: prop_dynamic(+_override, _ornament) `StartingAnim` (priority 2) and `IdleAnim` (none) [D: fgd.json].

`SetAnimation` 0x181439910(inst, name) [D]:
```
seq = -1
if name: seq = sequenceByName(name) (0x1810ac1f0, hashed stricmp)
         else activity = 0x1810bb7b0(name); if found: seq = 0x1810bbba0(activity)   # weighted pick
if seq == -1:
   name2 = inst+0x2a0 (the helper's defaultAnimation argument) -> same lookups
   if still -1: flags(inst+0x40) & 0x400 -> -1 ; & 0x800 -> 0 ; else 0x1810a9e20 (default sequence)
0x1814397c0(inst, seq)
```
Flags from the helper argument parser 0x1807e9920 [D]: for an **editor object** (helper `editormodel`, or the
class metadata `editorobject`) the `defaultAnimation <name>` argument is read and neither flag is set; for
every other model `flags |= (UseFirstAnimationAsDefault + 1) * 0x400`. `UseFirstAnimationAsDefault` is the
gameinfo Hammer key read by `HammerGameSettings_LoadFromGameInfo` 0x18097cb80 into +0x9e1 (default 0); CS2's
gameinfo does not set it → **0x400: a game model whose preview animation names nothing plays nothing**.

Default sequence 0x1810a9e20 [D]. Sequences whose vf 0x70 is set (**delta**, §16.4; was taken as hidden) are skipped. One pass over the rest:
- When the ConVar **`model_default_preview_sequence_name`** is non-empty, the first sequence with that name is the result at once (V_stricmp_fast). The ConVar object is 0x18265bb50, read through `DAT_18265bb58+0x58`, registered by 0x180065130 with default "" and flags 0x2080.
- The first sequence with activity 0 `ACT_NEUTRAL_REF_POSE` or named `tools_preview` is the reference. With the ConVar empty, it is the result at once.
- The pass also notes the first `ACT_IDLE`, the last sequence named `"idle"` (string 0x1819f76c8, read from the disassembly), and the first other sequence whose name contains "idle".

The result is the first found of: the reference, `ACT_IDLE`, the last "idle", the first "…idle…". Otherwise it is 0, or −1 with no sequences.
Port: `defaultSequence` in `sequence-choice.ts`, with the ConVar at its default.

`0x1814397c0(inst, seq)` [D]: sets the sequence on the controller (+0x2b0 vf 0x38, vf 0x50(2)), poses with dt 0
(0x18142def0(inst, 0, …)); `+0x2c4 = 0x1810abf40()` (the model animates) puts the instance in / out of the
global animated list `DAT_182215a60[DAT_182215a58]`. So a model with a sequence always shows that sequence's
frame 0, animated or not.

### 2.3 Clock and playback

TOOLBAR.md D §4 [D]: dt = doc time − last doc time (FUN_180883e70), `dt > 1 → 0.1` (FUN_18142e3e0), each
instance advanced by `dt * inst+0x2c0` (playback rate, 0x18142def0). +0x2c0 is always 1 (§4.5). While on, all views repaint every frame. Off: cycle 0 on every
animated model (0x181438ae0) and a final pose at dt 0.

Cycle [D] (2026-12-16; was [I] "looping wrap, others hold the last frame, the controller's cycle rule was not
traced"): the instance's controller is animationsystem's (AnimationSystemUtils_001 vf 0 0x180070460 → ctor
0x18006cdf0, vtable 0x180723128). 0x18142def0 calls its update vf 0x88 (0x18006f3f0) with dt · +0x2c0, and the
sequence update 0x18006e8c0 does cycle = rate · dt + cycle (mulss, addss; rate = sequence vf 0x178 0x180082c80 =
+0x4c, set by the ctor 0x180082550 to fps / (frames − 1), 0 with one frame). Out of [0, 1] the cycle wraps
(c − trunc(c), below 0 plus 1); a non-looping sequence (vf 0x60) clamps only when the controller's +0x85 is set or its
mode +0x88 (vf 0xf0) is not 0. The ctor zeroes both, nothing else in animationsystem writes +0x85, and Hammer calls
only vf 0 / 0xc8 / 0x38 / 0x50 / 0x88 / 0x130 on it (no vf 0xf0 call through +0x2b0 in hammer.dll), so every
sequence wraps, looping or not; exactly 1 stays 1. A new sequence (vf 0x38 0x18006d850) starts at cycle 0. Port:
`cycleRate` / `advanceCycle` (model-anim.ts, + test), `anim-clock.ts`.

Sampler [D] (2026-12-16; was [I] "frames are interpolated (lerp / nlerp)", "the frame of a cycle is the sampler's,
not traced"), animationsystem.dll 20261124: the controller's update 0x18006f3f0 hands its layers (sequence, cycle,
weight) to the decode context (0x1804ab9c0); the batch decode (AnimationSystem_001 vf 0x68 0x180069bf0) turns each into
commands (0x180474870 → 0x180474e00 → the ModelDoc sequence's vf 0x18 0x180083080, which with weight 1 calls the
recorder's vf 0x48 0x180476fd0: command 10, its animation +0x38 and the cycle) and runs them (0x180476630 →
0x1804769b0). Command 10 (0x18047f460): frame = (float)(frames − 1) · cycle, i = (int)frame, t = frame − i. Then
0x18047e670: t clamped to [0, 1]; i < 0 → frame 0, t 0; i ≥ frames − 1 → frame frames − 1, t 0. In frame block
i / m_nFramesPerBlock (0 when that is 0; the last frame its own block) a segment whose decoder's vf 0x10 is true
decodes frames i and i + 1 and blends them with t (vf 0x28) when t > 0, else frame i; a CCompressedStatic* decoder
(vf 0x10 0x180021ab0, false) decodes its one value. The blends in float32: Vector3 0x18047af70 (b − a)·t + a; Float
(the scale) 0x18047ab20 (1 − t)·a + t·b; Quaternion 0x18047c6d0 b's sign flipped when dpps(a, b) has its sign bit
set, r = b·t + a·(1 − t), then r · y(3 − y·y·n)·0.5 with n = dpps(r, r) and y = rsqrtps(n) (the Zen 4 table of
PARTICLE_RENDER.md §1.1). thumbsrv sends which channels of each frame's block are animated (`animated`, from VRF's
frame blocks and segment decoders and the ANIM block's m_nFramesPerBlock). Port: `anim-sample.ts` (+ test),
`skinMatrices` (model-anim.ts), `AnimatedChannels` (thumbsrv ModelAnim.cs). Not ported (a separate feature, no [I]
here): an animation with an m_hierarchyArray goes through 0x18047d530 instead (CAnimLocalHierarchy).

### 2.4 Data: thumbsrv `GET /modelanim` [V]

`tools/thumbsrv/ModelAnim.cs`, route in `Program.cs`, proxied by `web/vite.config.ts` (`^/modelanim`):
- `?path=m.vmdl` → bones (bind pose, parent-relative: VRF `Skeleton.Bones`), sequences (VRF
  `Model.GetAllAnimations` with an IFileLoader over thumbsrv's VPK reader: name, activities, looping, hidden,
  delta, fps, frames), `animGraph` (the legacy `anim_graph_resource` keyvalue, §16.3), and per
  /model buffer (same order as ModelExport) the blend indices remapped to skeleton bones
  (`Model.GetRemapTable(meshIndex)`, `VBIB.GetBlendIndicesArray`) and weights.
- `?path=m.vmdl&seq=N` → fps, frames, cycleFrames, looping, `animated` (per frame per bone: 1 position, 2 rotation,
  4 scale held by an animated decoder in the frame's block; §2.3 Sampler) and per frame per bone pos/rot/scale
  (`AnimationFrameCache.GetFrame`).
- `?path=m.vmdl&clip=a.vnmclip` → an AnimGraph2 clip's own frames, for the Particle Editor's Open Clip (`ModelClip.cs`).
VRF lists the sequences' animation descs too (names starting with `@`); the browser does not treat them as
sequences [I] (superseded: §16.4, they are sequences). nmclip models (e.g. the chicken) listed their clips, and
reported an anim graph (both wrong, fixed in §16).

**The running thumbsrv must be rebuilt and restarted** for the endpoint to exist (`dotnet build` in
tools/thumbsrv, then restart it). Until then /modelanim 404s and models keep their bind pose as before. The
endpoint was checked on a test instance: inferno_ceiling_fan → 5 bones, sequences ref/idle/idle2, 24-frame
looping idle at 13 fps.

### 2.5 Port

| what | where |
|---|---|
| decode /modelanim, frame position, skinning matrices, linear blend skinning | `lib/vmdl/model-anim.ts` (+ test) |
| preview animation, editor object, defaultAnimation argument, anim-graph switch, SetAnimation lookup and fallbacks, default sequence | `features/model-animation/sequence-choice.ts` (+ test) |
| the flag (store toggles), doc-clock dt rule, rate, repaint every view while on, frame-0 reset when off | `features/model-animation/anim-clock.ts` |
| fetch and cache | `features/model-animation/anim-store.ts` |
| one pose per (node, model, sequence) shared by the views; CPU skinning into shared position/normal attributes | `features/model-animation/animated-pose.ts`, `use-animated-pose.ts` |
| `HammerApp/ToggleModelAnimation` | `features/model-animation/model-animation-commands.ts` |
| drawing | `features/models/components/EditorModel.tsx`: an animated model's parts use the pose's attributes and leave the view's model batch (a batch uploads its geometry once) |

Skinning is on the CPU so that every way EditorModel draws a model (colour-texture looks, the CS2 programs,
wireframe, triangle picking, the selection outline) shows the animated pose; only animated models pay, and each
pose is computed once per frame for all views. Game models with no preview animation do not ask thumbsrv
(they play nothing, §2.2).

Checked in headless Edge (dev server :5179, /modelanim served from a test thumbsrv): a prop_dynamic with the
inferno ceiling fan and `IdleAnim idle` shows frame 0, turns while ToggleModelAnimation is on (2D views repaint
too), and is back at frame 0 when it is turned off. An info_particle_system with
`particles/burning_fx/env_fire_large.vpcf` burns at the entity in the 3D view.

---

### 2.6 The pose in the bounds, and extracted motion (hammer.dll 20261112, animationsystem.dll 20261124) [D 2026-12-24]

- **The boxes.** 0x1807eeb40 writes a model helper's local box (+0xc0) and world box (+0xd8, about the origin). With the
  default bounds mode they hold the instance's pose when it has one (0x181430060 → 0x18142e520): the positions of the bones
  a mesh uses (m_nFlag & 0x4a0 = 0x480, and 0x400000 only together with 8) and the model's box moved by what bone 0 moved
  from its rest place (translation of pose[0] · inverse(rest[0])). An active deformer turns both model boxes through its lattice first.
  `fixedbounds` and `nobounds` never take a pose. vf61 0x1807ef910 adds them to every box of the node (+0x11c, +0x134, +0x14c, +0x164).
- **Who has a pose.** An instance with an animation controller (+0x2b0). 0x181435dd0 makes it when the model has
  `m_vecNmSkeletonRefs` (then nothing plays, a static helper too), or when the helper is not `static` and the model has sequences.
  An entity's own pose (PosableSkeleton with boneNames, vf 0x78) goes first (0x18143b770). Of base CS2's 14,007 models 446 have
  a bone that counts and a sequence or an NM skeleton.
- **Which frame.** The update runs when the helper is made, its model changes, and the entity's origin, angles or scales
  change. An animation tick, a new animation key and Toggle Model Animation do not run it: the box keeps the pose it was made with.
- **Extracted motion.** With General option "Apply extracted motion when previewing animations" (`bPreviewMotionExtraction`,
  key `Preview MotionExtraction`, 0x1824c948f, default on; instance vf 0x158 0x180983580) the root bones hang under +0x2d0, the
  motion of the sequence from cycle 0 to the current cycle: controller update 0x18006e8c0 (movement mode 2, vf 0x50) → sequence vf 0x1a0
  0x18007d190 → 0x1800833f0 over `m_movementArray` (piece: d = (v1 − v0) · t² / 2 + v0 · t along its vector, the angle
  linear; each whole cycle adds the last piece). Only the yaw turns. A model that plays nothing (sequence −1) keeps the rest pose but takes
  sequence 0's motion (0x1804aea80). No base CS2 model has `m_movementArray` entries; addon models may.
- **Port.** `lib/vmdl/model-pose.ts`, `lib/vmdl/extracted-motion.ts`, `features/model-animation/bone-pose-points.ts` (bones →
  points and offset), `posed-box.ts` (who, which frame), `features/models/model-helper-box.ts` (the two boxes),
  `loaded-model-box.ts` (what every reader of node boxes asks). thumbsrv: `/model` "pose" and `/modelanim&seq` "motion" (`ModelPose.cs`;
  `thumbsrv --modelpose <model.vmdl>` prints both). [browser] A model's sequences and frames load on demand; until they are
  in, the box is the model's own.

## 3. Functions

| address | name | notes |
|---|---|---|
| 0x1807f2600 | HelperFactory_particle | §1.1 |
| 0x1807f4230 | CParticleHelper::SetDefinitionByName (vf15) | §1.2 |
| 0x1807f53e0 | set CP from targetname | type 1 |
| 0x1807f55b0 | set CP fixed value | type 2 |
| 0x1807f4890 | apply one CP | §1.3 |
| 0x1807f27d0 | create instance with seed, apply 64 CPs | |
| 0x1807f2a60 | start all slots (after the resource loads) | |
| 0x1807f3810 | re-create instances / re-apply 64 CPs | |
| 0x1807f4f80 | restart | §1.5 |
| 0x1807f3fb0 | vf26 (target entity changed) | |
| 0x1807f52f0 | vf71 (re-resolve all cpoint keys) | |
| 0x1807f4a40 | vf2 (scene object flags) | |
| 0x1807f5b74 | vf43 (draw test) | |
| 0x1807f5f80 | slots per render variant | |
| 0x1812593f0 | stop controlling a CP | particles lib in hammer.dll |
| 0x1812574a0 | set CP position | |
| 0x180123720 | Cmd_ToggleModelAnimation | |
| 0x18142e3e0 | advance / stop every animated instance | |
| 0x18142def0 | advance one instance by dt × rate | |
| 0x1807eb300 | CModelHelper::vf15 | §2.2 |
| 0x1807e3eb0 | preview animation | |
| 0x1807ebe50 | plays anim graph | |
| 0x1807e9920 | model helper argument parser | defaultAnimation, flags |
| 0x181439910 | SetAnimation | |
| 0x1810ac1f0 | sequence by name | |
| 0x1810a9e20 | default sequence | |
| 0x1814397c0 | set sequence, animated list | |
| 0x18097cb80 | HammerGameSettings_LoadFromGameInfo | UseFirstAnimationAsDefault → +0x9e1 |
| 0x18097caf0 | get +0x9e1 | |

---

## 4. Follow-up pass

### 4.1 Control-point orientation [D in hammer.dll, port]

CParticleProperty applies an attached point (`0x181259fc0`, per binding with type ≠ 2) as
`AngleVectors(entity transform) → SetControlPointOrientation(inst, cp, forward, right, up)` (0x1812574c0) then
`SetControlPointPosition` (0x1812574a0) [D]; a fixed point (type 2, 0x1812574a0 alone) gets a position only.
So particles.dll keeps a point's orientation as forward / right / up vectors.

Port: the simulation now carries `cpFrames` (forward / left / up, the columns that take a point-local vector
to world space; `particle-sim/sim-helpers.ts` `CpFrame`, `cpToWorld`) beside `cps`, shared by a tree like `cps`
(`SimOptions.cpFrames`, `GroupOptions.cpFrames`). The functions whose local space the preview had flattened now
turn with the point:
- CreateWithinSphereTransform: the direction with `m_bLocalCoords`; the local speed always along the point's
  axes (as PARTICLE_SIM.md §6 reads it);
- PositionOffset (`m_bLocalCoords`, the transform's point), CreateWithinBox (`m_bLocalSpace`), VelocityRandom
  (local speed), TwistAroundAxis (`m_bLocalSpace`);
- the sequential path's bulge controls 1/2: **[D]** 0x18004d110 reads the forward (entry +0x18) of the end CP for
  m_nBulgeControl 2 and of the start CP for any other value (2026-12-18; the whole path re-ported from 20261124,
  PARTICLE_SIM.md §11.9).
With no frame (PET's preview) nothing changes. The helper gives CP0 the entity's angles and an attached
`cpoint<N>` its target's angles (`map-particles/particle-helper.ts` `controlPoints`); fixed points keep their
orientation. Renderer orientation modes that read a point's axes **[D]** (2026-12-18; was "not looked at"): none in
particles_20261124. ParticleOrientationChoiceList_t (0 screen, 1 screen-Z, 2 world-Z, 3 particle normal, 4 screen and
particle normal, 5 full 3-axis) reads no CP. The sprite's and trail's `m_nOrientationControlPoint` (schema +0x3058 /
+0x2edc) is read only by their used-CP registration (vf slot 14: 0x1803509e0 / 0x1802d1490 →
FUN_18038c810(list, cp, 3, 1)) and the KV3 read / write (a displacement scan of the image finds no other reader);
C_OP_RenderRopes has no such field (its +0x2edc is m_flMinSize, read by the draw setup 0x1802d8c70); Omni2Light's
orientation comes from per-particle vector inputs (m_vNormal / m_vTarget), and it and C_OP_RenderTreeShake are not
among the ported renderers (`renderer-classes.ts` RENDERERS). So the port has nothing to add here.

### 4.2 `cpoint<N>_parent` and uncontrolled points

- hammer.dll has no `cpoint%d_parent` (or any cpoint `_parent`) string: the only cpoint strings are `cpoint`
  (vf26, vf71) and `cpoint%d%n` (SetDefinitionByName) [D]. The FGD's `cpoint1_parent`..`cpoint7_parent` are game
  keys the editor ignores. Nothing to port.
- A point the helper does not control: 0x1812593f0 removes its binding after one last update
  (`0x181259fc0(…, 1, i)`) [D]; a point never bound keeps the value the collection gave it at creation. That
  initial value is set inside particles.dll's collection creation (reached through the particle system manager
  from 0x1812586b0); it was **not located** in particles_20261124.dll in this pass, so the browser keeps the
  simulation's fallback (`cpOf`: an unset point reads CP0; `CP_COMPONENT` reads 0). **Settled in §8: (0,0,0).**

### 4.3 env_particle_glow and path_particle_rope_clientside

- **CEnvParticleGlowHelper** (`helper_particle_glow`, factory 0x180112520; in CS2's FGD only env_particle_glow;
  `helper_env_sun` shares the factory as type 1, and no CS2 class uses it). It is a particle helper: its vtable
  (0x181def9f0) reuses CParticleHelper's SetDefinitionByName, draw test (vf43 0x1807f5b60) and restart [D].
  `vf15` 0x180112930 = SetDefinitionByName, then 0x180112a10, which reads `alphascale`, `scale`,
  `selfillumscale` (GetKeyValueFloat, default 0), `colortint` (a colour, default white),
  `effect_textureOverride` (a texture) and `snapshot_mesh`, and restarts (0x1807f4f80) on any change. `vf71`
  0x180112e40, type 0: CP16 = colortint r g b (0..255), CP17 = (alphascale, scale, selfillumscale), both fixed
  (0x1807f5540, kind 2), then the texture override on the instance (0x1807f5820 → renderer vf 0x318) and the
  snapshot mesh [D].
  Port: `particle-helper.ts` `particleHelperOf` / `glowPoints`; MapParticles draws glows like particle helpers;
  RestartParticleEffects includes them.
  Texture override [D, 2026-12-18]: 0x1807f5820 calls the root collection's vf 0x318 (CParticleCollection vtable
  0x1804d4530 → 0x1800494a0): +0x928 = the texture, then every renderer's vf 0x1a0; the sprite / trail / rope renderers
  (0x1802c18c0) take its bindless index (+0x2d08), and their draw (0x1802c7510) uses it in place of the texture list's
  entry 0 (+0x2ec8, FUN_1802c4d00: enabled groups with a texture and a type below NORMALMAP, at most 5). Child
  collections keep theirs. Port: `ParticleSystemSim.textureOverride`, `rendererInputs(…, override)`, set from
  `effect_textureOverride` in `map-effects.ts` (+ `renderer-inputs.test.ts`).
  env_sun type [D]: type 1 only for the helper name `helper_env_sun`, which no CS2 FGD class names, so nothing draws
  through it.
- **CParticleRopeHelper** (`particle_rope`, factory 0x180198680 → ctor 0x180198700 on the particle helper base
  0x1807f1dd0; reads vdata `default_radius` / `default_spacing`) [D]. It lives on a CMapPath
  (path_particle_rope_clientside is a `path` class) and runs the rope along the path's nodes. **Not ported**:
  the browser's document has no CMapPath or path nodes (no NodeKind, not loaded from the vmap), so the rope has
  nothing to follow. It needs path support first; the rope renderer itself exists (TrailRenderer draws
  C_OP_RenderRopes).

### 4.4 Particles in the 2D views [D 2026-12-19, ported]

  [Wrong, corrected 2026-12-24: the effects live in the AllViewsParticles world (CParticlesLibHost_MapDocLib vf19 0x180b81ce0 →
  0x1808862b0 → 0x181442420), which the view build 0x180184810 hands only to a 3D view (0x180184cb6) that does not draw
  wireframe (0x180184cbe) with Draw Particles on (0x180184cc5). 2D views and 3d Wire draw none: `ViewParticles.tsx`.]

The helper's draw path does not look at the view: vf2 0x1807f4a40 only sets selection / overlay layer flags on
the instance's scene object (0x18085f5a0), vf43 only tests Show Particles [D]. 2D views render the same scene
world through CMapView::SetupRenderLayers 0x180173d60 with render modes < 3. What differs for a 2D view (+0x84 < 3):
scene-view flag 0x100 (vf 0xc0 → CSceneView +0x3c80; no reader: scenesystem tests only bits 1, 0x4802 and 0x80000
of +0x3c80, and no GetFlags (vf 0xc8) call in client, particles or scenesystem is followed by a 0x100 test), no
worklight (FUN_180176c20), no active-instance stencil / overlay layers, and the pipeline variant string 0xe3bf15cd
that nothing reads. The layer flags from 0x1801773f0 set `rendertranslucent` (the particles' layer) from
hammer_translucent_enable in every draw mode. So the 2D views draw the effects; the port mounts `MapParticles` in
every view (§8).

### 4.5 Playback rate and the activity pick

- Rate (+0x2c0): every write in the model-instance code (0x181400000–0x181460000, capstone scan) stores the
  constant 1.0 (0x18142b3bb in the constructor, 0x181435e5e), and no hammer.dll string names a playback-rate key
  [D]. **It is always 1** in the editor; the browser's rate 1 stands.
- Activity (0x1810bb7b0 → 0x1810bbba0) [D]: the name is matched against each sequence's **first** activity
  (vf 0xe0(0)); then come that activity's sequences with their weights; `r = RandomInt(0, total − 1)`, and the
  walk takes each weight off r until `r < weight`. Port: `sequence-choice.ts` `pickActivity`; thumbsrv now sends
  each sequence's activity `weights` (ModelAnim.cs, VRF `AnimationActivity.Weight`); the hook draws once per
  SetAnimation (memoized), not per render.

### 4.6 snapshot_file / snapshot_mesh (snapshot_file ported in §6)

The helper hands the instance a snapshot: slot+0xad8 = the snapshot generated from `snapshot_mesh` (+0x2e0, a
mesh node, built by 0x1807f5910 / vf26), else the `snapshot_file` vsnap (+0x2f0), applied with
`inst+0x20 vf 0xa8(0, snapshot, 0)` (0x1807f27d0, 0x1807f6670) [D]. Missing in the browser:
1. a vsnap reader (VRF has `Blocks.ParticleSnapshot`, so a thumbsrv endpoint is the route);
2. building a snapshot from a mesh node's vertices (0x1807f5910, not reversed);
3. the simulation's snapshot functions (C_INIT_InitFromCPSnapshot and the other snapshot initializers and
   operators: none ported; PARTICLE_SIM.md lists InitFromCPSnapshot among the largest gaps);
4. a snapshot slot on the simulation.

### 4.7 Anim graphs

Superseded by §16: the controller at +0x2b0 drives the legacy AnimGraph1 (`vanmgrph`), not AnimGraph2, and Hammer runs a
placed model's AnimGraph2 only for nav-link previews.

## 6. Snapshots

### 6.1 thumbsrv GET /vsnap [V]
`tools/thumbsrv/SnapshotData.cs`, route in `Program.cs`, proxied by `web/vite.config.ts` (`^/vsnap`). ValveResourceFormat
reads the compiled vsnap_c (`Blocks.ParticleSnapshot`) and names each particle attribute's column
(`ParticleSnapshot.GetSnapshotAttributeName`), so the JSON keys columns by attribute index:
`{ count, fields: { "<attr>": { size: 1 | 3, data: base64 f32 } } }`. Checked on a test instance:
`particles/entity/path_particle_rope_placeholder.vsnap` → 11 points, columns 0 (position), 3 (radius), 6 (colour,
0..1), 34 (force scale: 0 at the pinned end). Browser side: `particle-sim/snapshot.ts` (`decodeSnapshot`,
`makeSnapshot`), `particles/game-snapshots.ts` (fetch + cache).

### 6.2 Where a snapshot lives [D]
A collection's control points are entries of 0xe0 bytes (+0x170, index map +0x168); the snapshot pointer is entry
+0x78, its count at snapshot+0x9e0, columns at +0x28 / stride +0x3a8 per attribute (index +0x9e8). The particle helper
hands its snapshot to CP 0 (`inst vf 0xa8(0, snapshot)`, 0x1807f27d0). Port: `SimHost.snapshots` (per CP, shared by a
tree like `cps`; `SimOptions` / `GroupOptions.snapshots`). The definition's snapshot [D] (2026-12-16; was [I] "the
definition's snapshot as CP 0's default"): collection init 0x180038bc0 creates and initialises the children first
(0x1800b2ca0 → 0x180038bc0), then stores def+0x2d8 (m_hSnapshot) at collection +0x10 and calls SetControlPointSnapshot
0x180036710(coll, def+0x2d0 m_nSnapshotControlPoint, snapshot, 0) (0x180039e94), which sets the CP entry's +0x78 and
recurses into every descendant (+0x20 / +0x30 links); the CP accessors are def vf 0xd0 / 0xd8 (0x1800a9af0 /
0x1800a9b00). So each collection's point n holds the snapshot of its outermost ancestor-or-self whose definition names
one there. The helper then hands its own snapshot (snapshot_file, or the path's built one) to CP 0 only when it has
one (0x1807f27d0: `if helper+0xad8`), over every collection. Port: `startSnapshots` / `defSnapshotPath` and
`GroupOptions.defSnapshot` (system-group.ts, + test), `treeSnapshots` (particles/game-snapshots.ts) used by the map
effect, PET's view, the asset preview and the thumbnails.

### 6.3 Functions [D, particles_20261124.dll]
Census of the 2,676 base CS2 systems (thumbsrv GET /particle): 167 name an `m_hSnapshot`; emitters with
`m_nSnapshotControlPoint`: 203; C_INIT_InitFromCPSnapshot 127; C_OP_SetFromCPSnapshot 21;
C_INIT_InitSkinnedPositionFromCPSnapshot 19; C_OP_LightningSnapshotGenerator 9; C_OP_MovementSkinnedPositionFromCPSnapshot
6; C_OP_SnapshotSkinToBones 3; C_OP_SnapshotRigidSkinToBones 2.
- **C_OP_InstantaneousEmitter** count (0x180103820): with `m_nSnapshotControlPoint` (+0x65c) ≥ 0 the count is that
  CP's snapshot count (0 without a snapshot) instead of m_nParticlesToEmit; with a creation-time column it emits by
  time (not ported). Port: `emitters.ts`.
- **C_INIT_InitFromCPSnapshot** (vtable 0x1804eaa88; post-load 0x18015ae70, init 0x18015bf70) [D, 2026-12-18]: post-load
  clamps the CP to 0..63, the local-space CP to −1..63, and a read field of −1 takes the write field. Skipped
  (FUN_18015b420) without a snapshot with points, without the read column, or when the column's type (0x1800a6310: the
  attribute's, vf 0x120) is not the write attribute's; skipped too when `m_strSnapshotSubset` names a subset
  0x1800a8220 does not find or that has no indices. inc = max(1, (int)increment). With `m_bLocalSpaceAngles` and a
  write in the mask 0x80000101010 the angle component (ROLL 2, YAW 1, else 0) goes through degrees: v · 57.295776 into
  that component of (0, 0, 0), FUN_18035e720 (AngleMatrix 0x18035c290, the 3x4 product, MatrixAngles 0x18035e410)
  with the local CP's 3x4 (FUN_180049850: rows [forward, left, up, position]), then · 0.017453292. The transform is on
  with a local CP and the angle path or a write in 0x200005 (XYZ, PREV_XYZ, NORMAL), its translation zeroed for the
  angle path and 0x200004; points go through 0x18035ebd0 (w = 1). Stepped (reverse, random, the angle path, inc ≠ 1,
  a manual index, or a subset name): one particle per block; else blocks of min(left, count − c) from c = min(the
  function's counter, count − 1). Floats / ints: manual max(0, (int)v) % count; random (int)(count · T[(+0x914 + k) &
  0xfff]) with no clamp; a subset: j = c % n, point subset[j], c = j + inc; else reversed count − c − 1, c = (inc + c) %
  count; unstepped c = (c + block) % count. Vectors per particle: point c % count, manual / random as above, a subset
  j = c % n, point subset[j], c = j + inc − 1, else reversed, c = (inc − 1 + c) % count; then c += 1; after each block
  c = (inc − 1 + c) % count (a stepped run moves 2·inc − 1 points a particle, as the dll counts). PREV_XYZ: v · dt
  (+0x68, 0.033333335 when 0), through the rotation, stored XYZ − v; an XYZ write writes PREV_XYZ the same.
  Subsets: only the particle manager's 0x180020b20 → 0x1800a83a0 adds them; neither the vsnap loader nor Hammer's
  snapshot builder (0x18086d3e0) calls it, so a map's snapshots have none (`ParticleSnapshot.subsets` is there for
  completeness). The 3x4 point and angle transforms are checked against particles.dll in unicorn bit for bit
  (`tools/re/particles/cp_transform_emu.py`, 300 + 300 vectors with V_sincosf / V_atan2f recorded and replayed;
  `particle-sim/cp-transform-f32.ts` + test).
  [D] browser differences for undefined dll behaviour: a read past a column (index count, reachable by the vector
  counter quirk) reads the column's unused padding or the next heap block (0x18036d4d0 allocates without clearing);
  the port reads 0. `m_bLocalSpaceAngles` without a local CP converts through an uninitialised stack matrix; the port
  uses the identity.
- **C_OP_SetFromCPSnapshot** (vtable 0x180507300, post-load 0x1801ff6a0, operate 0x1801ff700) [D, 2026-12-18]: the same
  clamps and type check; blocks restart at ceil(clamp(`m_nSnapShotStartPoint`, 0, count − 1)) every step; floats copy
  a block as is, stepped floats next = (inc + i) % n, stepped vectors next = ((inc − 1 + i) % n) + 1; `m_flInterpolation`
  writes (v − attr) · t + attr; `m_bSubSample` lerps each point toward the one below by the start's fraction; random
  as above; PREV_XYZ from the step's dt (1/30 when 0). The local transform as InitFromCPSnapshot's (mask 0x200005).
Port: `particle-sim/snapshot-functions.ts` (InitFromCPSnapshot), `snapshot-set.ts` (SetFromCPSnapshot), `snapshot.ts`
(`attrType`, `pointAt`, `subsetOf`), registered in `function-registry.ts` (+ tests). Cost (node, 2,000 particles,
40 steps): SetFromCPSnapshot XYZ through a local CP with interpolation median 0.25 ms / p95 0.74 ms, a stepped float
column 0.08 / 0.16 ms.
- **C_OP_LightningSnapshotGenerator** (operate 0x18028c870; start lists FUN_18028b3b0, branch FUN_18028bf40, random
  point in the sphere FUN_180049100 with its own SSE sine / cosine, context 0x18028b150 / 0x18028b390) [D, 2026-12-19]:
  every `m_flRedrawRate` it rebuilds a bolt between two CPs (m_nSegments passes of midpoint splitting with offset,
  decay, branching, radius scale, twist and UVs), writes XYZ and RADIUS columns of min(points, max particles) points
  into its own snapshot and sets it on `m_nCPSnapshot` of the collection and every descendant (SetControlPointSnapshot
  0x180036710). Bit-exact against particles 20261124 in unicorn (300 cases; tier0 V_powf called natively, unicorn has
  no FMA3). The dll inserts in place; the port walks the two lists linearly (same values). Port:
  `particle-sim/lightning-snapshot.ts`, `random-sphere.ts`, `cp-snapshot-tree.ts` (+ tests, `tools/re/particles/
  lightning_emu.py`). Cost (node): 319 points p95 0.65 ms, 16,088 points p95 10.2 ms.
- **The skinned functions** [D, 2026-12-19]: C_INIT_InitSkinnedPositionFromCPSnapshot (vtable 0x1804f69d8, init
  0x18015d710) and C_OP_MovementSkinnedPositionFromCPSnapshot (vtable 0x180503740, operate 0x1802067b0) gate on bone
  columns 0x1f / 0x20 (and normal 0x15, tint 6, alpha 7, radius 3 when flagged), then refresh the CP's hitbox cache
  (FUN_18004f2f0 / FUN_18004eaf0 with "use the model" 1 → FUN_18004e6c0). With no entity or renderable on the CP, as in
  Hammer, the hitbox count is the query's vf 0x68, which Hammer's query (vtable 0x181753638 +0x68 = 0x180070e00)
  answers 0; so the bone path (FUN_1800a3750 / FUN_1800a3b10, rigid lock, normal and bone velocity) does not run on a
  map entity's own points. It does run on a point that carries a particle's model
  (C_OP_SetControlPointsToModelParticles) and is ported since 2026-12-24: PARTICLE_SIM.md §11.14. Without bones the init copies the point into XYZ = PREV_XYZ (normal, radius, tint,
  alpha when flagged), the movement lerps XYZ, PREV_XYZ (normal, radius) toward it by `m_flInterpolation`. The point:
  DIRECT (uint)(int)index % count; random (int)((float)count · T[…]) (collection counter, or seed + the context's
  counter); else the uint32 order counter with the full-loop wrap and (int)(int64)increment, kept in the init's
  context (start +0x388), restarted from the start-point input every movement step. Inputs are evaluated before the
  gate (init: the read index over the new particles; movement: interpolation, read index, increment, full loop, start).
  C_OP_SnapshotSkinToBones (0x1801eb670) and C_OP_SnapshotRigidSkinToBones (0x1801eaef0) need hitboxes and
  FUN_1800a3750 (a CP model or renderable; Hammer's query vf 0x1f0 = 0x18009db60 returns false): nothing to do on such
  points; the first is ported (§11.14), the second is still a no-op. Port: `particle-sim/skinned-snapshot.ts` (+ test). Cost (node, 10,000 particles, init and
  movement with normal and radius): the step p95 1.6 ms.

### 6.4 snapshot_mesh and the path snapshot
- **snapshot_mesh** [D, 2026-12-18]: SetDefinitionByName 0x1807f4230 reads GetKeyValueInt("snapshot_mesh", −1)
  (0x1808379c0, CMapGameDataNode only) into helper +0x2d8 and runs 0x1807f5910 (also from FUN_180112770, FUN_1807f2040
  and the glow's vf71): the old snapshot is released (FUN_180869670); an id ≠ 0 resolves in the helper's world
  (FUN_18092bfc0: 1 = the world, else the world's id map +0x2b28); a node found gives +0x2e0 = FUN_18085c760(node): the
  node's snapshot (+0x450, made once through the particle manager vf 0x148, shared, counted at +0x458), filled by the
  node's vf177 and converted by FUN_18086d3e0 (position → XYZ, normal → NORMAL by stream type 0xd, "color" →
  TINT_RGB; other columns dropped; CParticleSnapshot 0x1800a6460). Per instance CP 0 takes +0x2e0 when set, else the
  snapshot_file's (inst +0xad8, FUN_1807f4cc0). A change of the node refills the same snapshot (0x18086d2b0, from
  CMapMesh vf1 0x1809a4d60, FUN_1809a8560, FUN_1809b8c80, CMapPath vf74 0x18080fbb4, 0x18081ee43) and nothing restarts.
- **vf177 per class** (vtable scan): CMapMesh / CMapStaticOverlay / CMapTileMesh 0x1809a3930; CMapPath and CMapCable
  0x18080ea90; CMapPathNode 0x180822240 (its parent path's); every other node CMapNode::vf177 0x180854740, which asks
  its helpers' vf38 (ret 0 in all 249 helper vtables but one unrelated predicate) and fills nothing.
- **CMapMesh::FillParticleSnapshot** 0x1809a3930 [D]: every full edge (0x180913570) grouped into open-edge chains
  (0x180cbc230 → 0x180cbb560, the canonical halves); per chain edge its face (else the twin's, 0x180cc28d0), the tail of
  the edge's half in that face (0x180ccb3f0), and the face's half-edge into it (0x180cb5ba0), added once (a set keyed by
  the half-edge index); then every live half-edge of the table in index order with a valid face (0x180cc2900) not yet
  added. Columns: position = the head vertex's position row; normal = the corner's normal row (standard id 1); color
  = the corner's row of the standard colour stream (id 3, float4, its xyz) when the mesh has one (paint streams have no
  standard id: base meshes get none). Mesh-local space.
- **CMapPath::vf177** 0x18080ea90 [D]: FUN_180813ca0(path, 0, particleSnapshotSpacing (+0x185c, factory 16), positions,
  colours, radii): the rope's sampler in mode 0 (FUN_180c17ec0: per segment max(4, (int)ceilf(length / spacing))
  points, FUN_180823a10 tolerance 1), colours the nodes' linear tints and radii their radius_scale, lerped by
  k / (count − 1); fewer than two nodes fill nothing. `particleSnapshotSpacing` is now read (CMapPath and CMapCable,
  `lib/vmap/path-data.ts`).
Port: `map-particles/mesh-snapshot.ts`, `snapshot-target.ts`, `hooks/use-snapshot-target.ts`, `paths/path-samples.ts`
(the shared sampler; `rope-snapshot.ts` uses it), `map-effects.ts` `setHelperSnapshot` (in-place refill,
`ParticleSystemGroup.replaceSnapshot`), wired in `MapParticleEffect.tsx` (+ tests). Cost of a mesh snapshot (node,
21 runs, 16,384 quads): 49.8 ms p95 with Bridge's list-based chain walk; the walk on the half-edge table with index
tables (`openChainEdges`, same order, checked against openEdgeChains on a mesh with holes), typed-array columns and no
per-point allocation: corner order 0.66 ms median, the whole snapshot 14.1–14.5 ms median / 18.2–22.4 ms p95 (two
runs, the corner normals included); it runs only when the named node changes (cached per mesh object). [browser: a helper drawn as an instance copy resolves the id in the open document.]

## 7. Paths

### 7.1 Load / save [D]
`lib/vmap/load.ts` already reads CMapPath / CMapPathNode as entity nodes (the node children under their path).
This pass adds `MapNode.path` (`types/document.ts`) with the attributes the drawing reads: CMapPath
`interpolationType` / `closedLoop`, CMapPathNode `inTangent` / `outTangent` / `inTangentType` / `outTangentType`
(`lib/vmap/path-data.ts`, read only, so the elements keep them). Unedited saves are byte-identical on
content/csgo/maps/editor/zoo/smartprop_zoo.vmap (1 path, 4 nodes) and the c2m2 fairgrounds environment prefab
(15 paths, 83 nodes; addon content, used only as a second check). The first run found 15 differing bytes, all entity
`angles` rewritten from their 6-decimal prop; save.ts now keeps the element's floats when the prop still reads as
loaded (the same fix landed from another session at the same time; the file has one copy of it).

### 7.2 Drawing [D]
CMapPath::vf2 0x18080e0e0 → FUN_18081d4f0 (visibility) → FUN_18081d2d0 → FUN_18081d620 per segment (HELPERS_LIGHTS.md
§2.8 has the colours and widths; `helpers/path-lines.ts` is the helpers agent's builder). The tangents
(FUN_180824930 → FUN_180c182c0) [D]: the kind is the path's interpolationType when 0 or 1, else the node's in / out
type; kind 3 = the stored tangent; else a direction (0: neighbour − node, 1: neighbour − other neighbour, 2: the stored
tangent) normalised and scaled by |node − neighbour| / 3; at an end the missing neighbour is the node itself.
Port: `features/paths/path-like.ts` (+ test) maps each CMapPath and its node children to `PathLike`;
`helpers/helper-set.ts` calls `writePath` for them (one line, rebuilt with the line helpers).
[D] (2026-12-11; was [I]: "a path without interpolationType is treated as 2; loops wrap only through the drawn closing
segment, the end tangents use the node itself as the missing neighbour even on a loop"):
- interpolationType is +0x1858 (tool attr getter 0x18081a230, setter FUN_18081ec40; choices Linear 0, Spline 1,
  Piecewise Bezier 2 in CMapPath::AddToolAttrs 0x180819250). The element factory `__CDmElementFactory<CMapPath>::vf0`
  0x18080cb00 stores **1** (also +0x185c particleSnapshotSpacing = 16.0, +0x1864 closedLoop = 0). Load does not
  change a missing value: PostLoad (CMapEntity::vf127 0x180895490) calls SetClass(classname, 1, 0) = CMapPath::vf268
  0x18080de00, which applies `default_interpolation` only when the entity_properties element's classname (+0x98)
  differs from the new one, and on load it is the same. So a path without the attribute is **Spline (1)**.
- FUN_180824930 asks for the neighbours with wrap = 1: FUN_18081a610 (previous) gives the **last** node for the first
  one, and FUN_18081a2f0 (next) the **first** for the last one, when the path's closedLoop (+0x1864) is set, the path
  has more than one node, and its class (+0x550) metadata (+0xc0, the bases' merged in: I_CLOSED_AGENT1 #12) has
  `supports_loop` (FUN_1813ef2a0, default false); otherwise the node itself. So on a drawn loop the end tangents point
  across the closing segment.
Port changed: `lib/vmap/path-data.ts` and `paths/path-like.ts` (`DEFAULT_INTERPOLATION` = 1, the loop neighbours,
`pathMeta` = flatMeta, used by helper-set, locator-path, node-display-name and the rope snapshot; before, they read the
class's own metadata, so path_particle_rope_clientside, whose `supports_loop` comes from PathParticleRopeBase, never
looped). Test `paths/path-like.test.ts`. Perf: headless Edge, own vite :5191, cache_zoo — see §12 (path drawing
`pathLikes` over the whole document, Path tool, undo / redo).
Path nodes and the Path tool: §12.

### 7.3 path_particle_rope_clientside (ported in §11)
What it needs, in order: the path snapshot (§6.4: the curve sampler FUN_180c17ec0 and how CParticleRopeHelper hands
the snapshot and the path's CPs to its effect, not reversed); then, in the default effect
`particles/entity/path_particle_cable_default.vpcf`, C_OP_RopeSpringConstraint (the simulation runs no constraints,
PARTICLE_SIM.md §7) and the C_OP_RenderCables renderer (§11.4); with 15 s of
pre-simulation. Without the constraint the rope falls under gravity, so drawing it now would be wrong.

## 8. Uncontrolled points and the 2D views (follow-up)

- **Uncontrolled control points start at the world origin** [D]: `FUN_180039ef0` (particles_20261124.dll) allocates a
  collection's control-point entries (one per point the definition uses, mask +0x148; CP 0 and 1 always) and zero-fills
  them: position (0,0,0) at entry +0. A point the helper never binds keeps that. Port: the map effect's CP array starts
  with 64 points at (0,0,0) (`map-effects.ts`), replacing the CP0 fallback for map effects (PET's preview keeps its own
  choice).
- **2D views** [wrong: see the correction in §4.4]: SetupRenderLayers 0x180173d60 runs the same world pipeline for 2D views; for
  render modes < 3 it also sets the string 0xe3bf15cd to "FullBright" / "HighContrast" (FUN_18017d940), a pipeline
  variant name that no CS2 DLL reads (DECALS.md; no string in any 20261124 DLL hashes to it, MurmurHash2 seeds
  0x31415926 / 0x3501a674). 0x1801773f0 sets `rendertranslucent` (0xf820ab6c, MurmurHash2 seed 0x31415926), the
  layer particles draw in, from the ConVar hammer_translucent_enable (registered at 0x18004b480, default on) in
  every draw mode (mode 0 Wireframe included), and CParticleHelper::vf43 0x1807f5b74 tests no view. So 2D views draw
  the effects as 3D views do (`MapParticles` in every view; a 2D view asks for frames while an effect is mounted).

## 9. Anim graphs: assessment

Superseded by §16 (the earlier reading that Hammer runs every prop_dynamic's graph was wrong).

## 11. path_particle_rope_clientside (ported)

### 11.1 CParticleRopeHelper [D]
Factory 0x180198680 → ctor 0x180198700 (particle helper base 0x1807f1dc0; vtable 0x181e00d38, its slot n = the
particle helper's slot n + 4). `vf15` 0x180199150 = SetDefinitionByName, then 0x1801991a0: with the helper's
vdata mode 1 it reads the path's `radius` (+0x318, also written to the path +0x1860), `particle_spacing` (+0x320),
`slack` (+0x31c), `max_simulation_time` (+0x324), `color_tint` (+0x328, linear floats) and restarts on a change.
`vf71` 0x1801998b0: FUN_1801994a0 samples the path; the particle manager (DAT_182737da0 vf 0x148 / 0x150) makes
the snapshot (+0x338) from the columns; for each slot 0x1807f5840 puts it in CP 0's snapshot slot and CP 1 is fixed
at (radius, slack, 0) (0x1807f5540).

### 11.2 The path sampler [D]
- FUN_1808138a0: the path's nodes in path-local space (the path's world-to-local, vf 0xa8) with their effective
  in / out tangents (FUN_180824930), 9 floats each; a closed loop of a supports_loop class repeats the first node.
- FUN_180c17ec0(curve, n, mode 0, spacing): per segment a cubic Bézier (A, A + out, B + in, B) sampled uniformly in
  t (FUN_180313770) at max(4, ceil(FUN_180823a10(length) / spacing)) points; each segment after the first drops its
  first point (shared with the previous segment's last); per node the index of its point.
- FUN_180813ca0: per point, by its index in the segment, the two nodes' radius_scale lerped (0x1808260e0:
  `radius_scale`, and `radius_scale_height` when the class has both; 1 otherwise) and their tint lerped (vf195
  GetTintColor → linear, 0x180826470).
- FUN_1801994a0: radius = lerped radius_scale · rope radius; colour = linear→sRGB (0x180bfdda0) of rope tint · node
  tint per channel; force scale 1, 0 at the point of every node with `pin_enabled` (0x1808260c0: V_atoi of the key, 0 when the node has none).
Port: `features/paths/rope-snapshot.ts` (+ test). [D] (2026-12-11; was [I] "64-step polyline", "0x180bfdbe0's tail
not read"), all in float (`lib/mathlib/cubic-f32.ts`, `srgb-f32.ts`, tests):
- FUN_180823a10(curve, tol, &n): power basis c3 = ((P1·3 − P0) − P2·3) + P3, c2 = (P0·3 − P1·6) + P2·3, c1 = P1·3 − P0·3;
  the polyline from P0 through p(i/(n − 1)), steps sqrt((dz² + dy²) + dx²) summed; n = 2, 4, … while tol/100 <= |Δsum|/sum
  and n <= 128. FUN_180c17ec0 passes tol 1.0, then count = max(4, (int)ceilf(length / spacing)) (cvttss2si: a zero
  spacing gives 4);
- FUN_180313770 evaluates the same basis at t = 0, t += 1/(n − 1) (accumulated);
- FUN_180813ca0's lerp per point is u = (float)i / (float)(n − 1), a + (b − a)·u;
- 0x180bfdbe0: byte · 0.003921569, clamped, > 0.04045 → V_powf((v + 0.055)/1.055, 2.4) (constant read at 0x180bfdc6d),
  else v / 12.92; 0x180bfdda0: clamped, <= 0.0031308 → ·12.92, else V_powf(x, 0.41666666)·1.055 − 0.055; the rope's
  color_tint goes through 0x180bfdbe0 too (0x1801991a0, default 0xffffffff);
- FUN_1801994a0: radius = radius_scale · the rope radius; colour = 0x180bfdda0(rope tint · node tint) per channel;
- defaults: the getters' defaults are the helper's fields (ctor 0x180198700: radius 1.0, particle_spacing 32.0), so a
  missing key keeps the last value (the port keeps them per path).
[D, 2026-12-18; was [O] V_powf and the path-local transform's rounding]: V_powf is the static CRT powf
(`lib/mesh-import/crt-powf.ts`, used by `lib/mathlib/srgb-f32.ts`, checked in unicorn,
`tools/re/particles/srgb_powf_emu.py`); the path-local transform runs in the dll's float operation order
(`paths/path-curve-f32.ts`, `tools/re/particles/path_tangent_emu.py`). The map effect for a `particle_rope` class on a
CMapPath (`map-particles/particle-helper.ts`, `MapParticles.tsx`, `MapParticleEffect.tsx`, `map-effects.ts`) gets
this snapshot in CP 0, CP 0 at the path entity (its angles as the frame, so the path-local positions land in place
through InitFromCPSnapshot's default local-space CP 0), CP 1 = (radius, slack, 0); a change to the path or its nodes
starts a new effect (Hammer restarts it, 0x1801991a0 → 0x1807f4f80). RestartParticleEffects includes ropes.

### 11.3 Constraints [D, particles_20261124.dll]
C_OP_BasicMovement (0x1801c09c0), after integrating and swapping the position streams: each constraint is prepared
(vf 0x110) and asked whether it is final (vf 0x120); up to m_nMaxConstraintPasses (BasicMovement +0xea0, default 3)
passes, each non-final constraint not yet marked runs (strength check 0x18003f7c0) and is marked; one that reports a
change clears the others' marks; a pass with no change ends; then the final constraints run once.
C_OP_RopeSpringConstraint (vtable 0x1804e6290, apply 0x1800f0b40 → 0x1800f0700, initial length 0x1800f03a0): see
`particle-sim/constraints.ts` for the rule (rest length, [min, max] band, dt ≤ 0.1, dt · m_flAdjustmentScale, the
force-scale pinning). Port: `particle-sim/constraints.ts` (+ test), `SimHost.applyConstraints`, called at the end of
`BasicMovement` (operators.ts), registered in `function-registry.ts`.
Further constraints [D, 2026-12-18] (apply = vf 0x118; call shape (collection, {start 0, blocks +0x78, count +0x74,
ctx}); positions are SoA 4-lane blocks, XYZ at collection +0x2d8, block stride byte +0x460 / 0xc):
- C_OP_ConstrainLineLength 0x1800f30e0 (`constraints-line.ts`): (blocks >> 1) iterations over two 4-blocks, pairs
  lanes (0, 1) and (2, 3); an odd last block (and any system of ≤ 4 particles) is untouched; mid ± rsqrtps(|d|²)·d·0.5·
  clamp(sqrt|d|², min, max), the bare estimate.
- C_OP_ShapeMatchingConstraint 0x1800efde0 (`constraints-shape.ts`): > 2 particles and an initial XYZ stream; centroids
  0x18036b3b0 (vectorcall x, y, z in xmm0..2), fit 0x18036ae50 (lane sums (l2 + l3) + (l0 + l1)), Müller rotation
  extraction 0x18036c1c0 (20 iterations from (0, 0, 0, 1) = DAT_18065c890, static init 0x180001000; cos / sin are the
  dll's static AMD libm 0x180438880 / 0x180438d80, FMA3 path), the conjugate to 3x4 0x180360e60 with translation
  cCur − cInit (not rotated), then each particle ((m2·iz + t) + m1·iy) + m0·ix blended by k = clamp(dt / restoration
  time). Bit-exact (`tools/re/particles/shape_match_emu.py`: centroid in unicorn, fit run natively because unicorn has
  no FMA).
- C_OP_ConstrainDistance 0x1800e76f0, kernel 0x180102680 (`constraints-distance.ts`): see the file header; the
  zero-distance case draws RandomFloat(−0.001, 0.001) three times from the thread stream and blends y and z over the
  new x (a Hammer quirk, kept). Every particle is written back as C + (P − C). Bit-exact
  (`constrain_distance_emu.py`; unicorn's rsqrtps is exact, so that one instruction runs natively).
- The thread random stream (`simd-random.ts`): seed FUN_18000d4e0, draw FUN_18036b8d0 = RandomFloat(lo xmm1, hi xmm2)
  over a 55-entry float4 lagged Fibonacci table; bit-exact (`simd_random_emu.py`).
- CParticleTransformInput (`transform-input.ts`): types 0 (identity constant 0x1805e43b0: (0,0,0) scale 1, quaternion (0,0,0,1) from the
  static inits 0x180008db0 → 0x180008d70), 1 (named value: the identity or zeros by the name's entry type, PARTICLE_SIM.md
  §3.4 NAMED_VALUE), 2 (CP: FUN_18035fb70 = MatrixDecompose 0x18035d4d0 + MatrixQuaternion
  0x1803602a0 of the CP rows [forward, left, up, position], bit-exact), 3 (CP range). Evaluated at the collection's
  time 0x1800bb470 returns the current transform; another time lerps the position and blends the quaternion with the
  fast-slerp polynomial (3.55645 …) and dpps normalisation.
- C_OP_ConstrainDistanceToUserSpecifiedPath 0x1800eb330 (`constraints-user-path.ts`, 2026-12-19): ≤ 32 points, each
  FUN_1800a3540 (CP position + offset, turned by the CP's rows when local), time = the durations before it, the loop's
  closing point when looped and < 32; age = (now − creation time) · time scale (fmodf by the total when looped); the
  last segment holding the age gives the target; a hit particle with len < min or maxps(min, max) < len moves to
  target + rsqrtps(dz² + (dy² + dx²)) · d · clamp(len) (the sqrt's sum is (dz² + dy²) + dx²). Bit-exact over 300
  random cases (`user_path_emu.py`, on `emu_base.py`, the shared harness: fake collection, IAT hooks, native
  rsqrtps / rcpps).
- C_OP_SpringToVectorConstraint 0x1800f1f40 (`constraints-spring.ts`): per particle with FORCE_SCALE ≠ 0, the anchor
  vector input, lo / hi = min / max · (rest · resting), a pull to the nearer bound (1 / maxss(len, FLT_EPSILON));
  always reports a change. Float order from the asm (0x1800f2c01–0x1800f2d81); hand-checked tests.
Ported 2026-12-19 (branch `claude/particles-2-af520d`), each bit-exact in unicorn against particles 20261124
(harnesses on `tools/re/particles/emu_base.py`):
- C_OP_ConstrainDistanceToPlane / Planar 0x1800ebae0 and C_OP_BoxConstraint 0x1800ee510 (`constraints-planar.ts`,
  `constraints-box.ts`);
- C_OP_CollideWithSelf 0x1800e9b00 (`constraints-self.ts`, 300 sets: 4-lane blocks gated by m_flMinimumSpeed² vs
  speed²; radius-sum² > d2 pushes by rsqrtps + one Newton step, constants 0x180589070 / 0x1805890a0, d2 ≈ 0 replaced
  by 0x1805890b0 under 0x180589120; RADIUS +0x2f0);
- C_OP_CollideWithParentParticles 0x1800ea1a0 (`constraints-parent.ts`, 300 sets);
- C_OP_ConstrainDistanceToPath 0x1800eaba0, post-load 0x1800eab00 (`constraints-path.ts`, 400 cases; the per-block
  distance limit lives in xmm9);
- C_OP_WorldCollideConstraint (`constraints-world.ts`, 120 cases): ctx 0x1800ed1d0, prepare (vf 0x110) 0x1800ed270 →
  plane cache 0x1800ecc90 mode 1 / 0x1800ec9b0 at CP0: 26 traces from CP0 by (x, y, z) ∈ {−1, 0, 1}³ · 1000 (0 skipped)
  on the first calls, then one slot per call (cycle 0..26); a hit stores point d·frac + s and normal; apply 0x1800ed2c0:
  dist = ((dy·ny + nz·dz) + dx·nx) − r, any lane < 0 → every lane P −= n·min(dist, 0). The prepare of every constraint
  runs before the passes whatever its strength (BasicMovement 0x1801c09c0). Host: `SimHost.traceLine`, Hammer's query
  TraceLine 0x1807f5bb0 (`map-particles/particle-trace-line.ts`, + test): len = sqrt((dz² + dy²) + dx²), FLT_MIN or
  FLT_EPSILON, dir = d·rcpNewton(len), the packet leaf FUN_181390c10 with cull 0 (nd = ((D2·r2) + (D1·r1)) + D0·r0
  kept outside ±f(1e-10); t = (d − no) / nd in (0, len); barycentric w1, w2 ≥ 0, w1 + w2 ≤ 1), frac = min(1, t / len).
  The trace walks the document world's environment as Hammer does (`smart-props/rt-trace.ts` with both sides, the same
  distance bit for bit as the packet walk for four equal rays). What it holds (`particle-world.ts`) [D 2026-12-24]: every raytrace
  provider of the map that shows (+0x370; 0x180b69520 places no hidden one): meshes, model helpers, cables, the worlds of
  prefabs and the instances of smart props; no overlays, lights, sprites or helper brushes. Skip mask 0x20: triangles of
  mapbuilder.nodraw materials and of faces with flag bit 2. The other source of the env bit, mesh data +0x3508
  (0x1808dba40), has no writer by displacement in hammer 20261112.
- C_OP_WorldTraceConstraint (`constraints-world-trace.ts`, `world-trace-block.ts`, `world-trace-bounce.ts`,
  `plane-cache.ts`, `plane-test.ts`, `event-flags.ts`; 160 cases of 1..3 applies, bit-exact, `world_trace_emu.py`)
  [D 2026-12-19]: setup 0x1800edd10 (modeMin = min(modeMin, mode); m_nMaxTracesPerFrame −1 → 100); ctx 0x1800edd50
  (ctx[0] = query vf 0x40 = 0; ctx[1] from r_particle_max_detail_level, an int ConVar defaulting to 3 (FUN_180006090),
  so ctx[1] = m_nCollisionMode in Hammer); final 0x1800ed990; apply 0x1800ee320 → kill body 0x1800fbc80 /
  no-kill body 0x1800fe0e0. Modes 0..2 share one plane cache per mode on the root collection (+0xc8 + 8·mode, made
  lazily with time −1; forced when new or retest ≥ 0 and retest + time < now; 0x1800ecc90 at m_nCP + m_vecCpOffset with
  m_flCpMovementTolerance); mode 3 traces per lane. Per block: the stick pass at the start, segment Q → P + r·dir and
  the plane test FUN_1800eddf0, the confirmation traces (cs² ≤ |S − E|²/dt, at most m_nMaxTracesPerFrame per block,
  64 units past the end, written into the cache: 41 slots, then cycling from 26), the kill / slow kill (m_flMinSpeed),
  newP = frac·d + Q, bounce (reflection, random direction from the thread stream with rejection, rsqrtps + one Newton
  step, decay, slide), the stick pass after, NORMAL and attribute 45's FIRST_COLLISION bit. Float orders and gates are
  in the files' headers. Hammer quirk kept: a block whose lanes are all stuck does not advance attribute 45's pointer.
  The event mask +0x8b4 (0x1800398f1) is the OR over the children's emitters / initializers and the own renderers of vf
  0x68 (only Instantaneous / Continuous emitters with killed-parent emission answer); its bits 4 (bounce + FLT_EPSILON)
  and 0x20 (no PREV write in the kill body) change the result. The event lists themselves feed killed-parent emission,
  which the emitters do not port (they return early on it), so nothing reads them. The entity-stick branch needs
  contents from TraceLine, which Hammer's query never writes (always 0), and vf 0xa8 / 0xb0 answer false.
The world ones trace through the collection's query (+0x1d8): the default CDefaultParticleSystemQuery (0x18059d050)
trace 0x1800b04b0 only returns fraction 1; Hammer's CParticleSystemQueryHammerMapDoc (vtable 0x181753638, made in the
CMapDoc ctor 0x180876760 → doc+0xaf8, handed out by CParticlesLibHost_MapDocLib vf20 0x180b81cc2) traces the world
raytrace environment (world +0x2bd0) in TraceLine vf4 0x1807f5bb0 (above); its gravity vf 0x268 0x1807f3360 is
(0, 0, −800) in every lane (`MAP_GRAVITY`); a hit sets fraction min(1, t / len), the end point and
the plane normal, no hit fraction 1. InitFromCPSnapshot and PREV_XYZ [D] (2026-12-16; was [I] "the dll's handling of PREV there
was not read"), init 0x18015bf70: writing XYZ stores the same (transformed) value into PREV_XYZ too (`if write == 0`
after the store, stream 2 = collection +0x2e8); writing PREV_XYZ reads the column as a velocity, PREV_XYZ = XYZ −
rotation(v · dt) with dt = collection +0x68 (the previous step), 0.033333335 when it is 0 (warning "framerate unknown
initializing PREV_XYZ"; with no XYZ stream it warns and writes nothing). A local-space CP transforms only XYZ (full),
PREV_XYZ and NORMAL (attribute mask 0x200005 sets the transform, 0x200004 zeroes its translation); other vectors are
copied as read (the port rotated every vector write; fixed). Port: `initWrite` in `particle-sim/snapshot-functions.ts`
(+ test). Not ported (no [I] here, a separate feature): m_bLocalSpaceAngles' angle conversion for ROLL / YAW / PITCH.

### 11.4 C_OP_RenderCables
The draw [D, 2026-12-19] is vtable 0x180520248 slot 37, 0x1800c4210: nothing with fewer than 2 particles, with bit 35 of
the scene object's flags (+0x480) or with r_particle_cables_render (DAT_18065b598, 1) off; the material is the renderer's
m_hMaterial (+0xc00), or the collection's override (+0x208) when set; it draws only when that material's "shader" is
cables.vfx (V_stricmp_fast). Then, per view: FUN_1800c46e0 (the frame's buffers, once per frame under the cache's mutex:
again when DAT_180655bf0 vf 0x2b0's frame number differs from cache +0x2a8 or the last id +0x2a4 is −1), FUN_1800c71f0
(tessellation for the view) and, when a segment is visible, FUN_1800c7e90. FUN_1800371d0 (cache +0x288 = the view and
+0x290 = its frame) lets the draw reuse what FUN_1800c41b0 computed ahead for that view (c46e0 + c71f0 into cache
+0x2c8 / +0x2e0 / +0x2f8): the same values. Ported 2026-12-19, bit-exact in unicorn (`tools/re/particles/cable_emu.py`,
300 cables, 268 with buffers; `cable-buffers.test.ts`):
- **Static buffers** (start-up, `cable-static.ts`): FUN_1800c2cc0 "cable_tesselation_vb" (129 × 33 of (sin θ, cos θ,
  row / 128, col / 32); V_sinf / V_cosf are the CRT sinf / cosf, `Math.fround(Math.sin)` on all 63 angles), FUN_1800c8890
  "cable_tesselation_ib" and the ranges DAT_18065c660 [roundness · 9 + level], FUN_1800c2580 the meshlet VB / IB and
  DAT_18065b600 (36 lists of 16-byte descriptors). SHA-256 of every buffer equal.
- **FUN_1800c46e0** (`cable-buffers.ts`): per segment P[i] → P[i+1] the direction normalized with rsqrtss and one Newton
  step (x² + 1.1920929e-07 first) and w = |P[i] − P[i+1]| · r_particle_cables_culling_bounds_scale (1.2).
- **FUN_1800c4fe0**: the point frames (FUN_18035eab0 for the first, then parallel transport: the rotation between
  segments when |cos| ≤ 0.999, made perpendicular and normalized with rsqrtss + Newton; a zero segment keeps the frame;
  the last copies the one before); m_flRadiusScale, m_flAlphaScale, then (only when neither is 0, else no buffers, id
  −1) m_vecColorScale through FUN_1800a0630; vertex buffer (DAT_180655bf0 vf 0x2c8): a 3 × 4 identity header, then per
  vertex [P, r] [frame, 0] [PREV_XYZ, r] for points −1 .. n + 1 clamped, r = max(0, radius · scale); m_bDrawCableCaps adds
  four vertices at each end (FUN_1800c6b20 / FUN_1800c6e50: offsets 0.01 and r · m_flCapOffsetAmount [0.01, 2], w =
  −3 r · m_flCapRoundness [0, 2]; the last start vertex is P + (k + k) in every lane, 0x1800c6dfd, where Ghidra prints
  (P + k) + k for x); instances: per segment (colour, vertex base, −1, segment, first vertex, 0, 0, 1.0f), one more at
  each end with caps, the last entry repeats the one before. Colours: tint and alpha bytes with cvttss2si & 0xff, alpha
  · m_flAlphaScale twice (the byte, then lane 3 of FUN_1800a0720), cvtps2dq + packusdw + packuswb.
- **FUN_1800c71f0** (`cable-tess.ts`): per segment the screen fraction of w / 2 at its midpoint (perspective: · view
  +0x420 (1 / tan(fov / 2)) · rsqrtss(d²), 1 inside the sphere; orthographic 2ρ / view +0x38), · m_flTessScale · ((width
  << 6) / 1920) where width is the viewport width: the scene layer's (context +0x10, a CRenderViewport at layer +0x10:
  version, x, y, width +0x1c, height, minZ, maxZ), else the view's copy at +0xc70 (width +0xc8c, scenesystem
  0x1800eb0f8); level = log2 of the power of two below clamp((int) t, min, max) in [1, 128], plus the bend (2 or 1),
  in [0, 7]; roundness m_nRoundness (or the dynamic rule with r_particle_cables_dynamic_roundness, 0); visibility
  FUN_18035cd60 against the view's frustum rows (+0x40) with half-extents w unless r_particle_cables_culling < 1; then
  the median of each inner level and the last one in [1, 4].
- **FUN_1800c7e90** (`cable-draws.ts`) with FUN_1800c3700: the UV constants (frac of the colour / normal map offsets,
  repeats around, repeats per segment / (n ± 1) for TEXTURE_REPETITION_PATH) as 0x4934eb63 / 0x9988bb1c, the material
  float vars (v, v, v, v) and vec vars (x, y, z, 0) in list order; indexed path: the visible span (Hammer stops one
  short of the last visible segment when the last one is hidden) in runs of one level, DrawIndexedInstanced(ranges[r ·
  9 + level] ..); meshlet path: the descriptors of each visible segment's (roundness, level), +0xc = id + segment, one
  dispatch. Which path a material takes is its compiled program's (material system vf 0x88 for a mode-4 pass).

- **The program** [D 2026-12-25]: no shader VPK of the build (csgo or core, pc or vulkan) has a mesh or amplification program for
  cables.vfx (`cables_pc_50_{features,vs,ps,psrs}.vcs` only), so 0x1800c454e finds no mode-4 pass and the indexed path always runs.
  The vertex program takes the instance number (TEXCOORD13, a buffer of 0, 1, 2, … that scene system vf 0x2b8 0x1800eb6b0 binds
  from the id on) and the grid's vertex, reads the instance record and the one after it (the two ends' colours) and the points
  first - 1 .. first + 2: a Catmull-Rom curve and its radius, the frame of the nearer end, the normal away from a cap's point
  when its w is negative. With F_CLAMP_MIN_RADIUS the radius is at least |view z| · g +0x274, which client 0x181202c70
  (word 0x9d) sets to tan(view fov / viewport width) · r_csgo_cable_pixel_radius_clamp (1.2).
- **Shadows** [D 2026-12-25]: an opaque cable without donotcastshadows is drawn in the sun's cascades, tessellated for each cascade's view
  (PET_LIGHTING.md §9d). Ported for the Particle Editor's preview (`toolscene-shadows/cable-set.ts`) and
  for map views (`map-lights/moving-shadows.ts`, LIGHTS.md §8).
- **A scale of 0** (id -1): 0x1800c7e90 runs all the same, and vf 0x2b8 binds the numbers 4 bytes before their buffer, so every
  instance reads the frame's record 0, some other object's. No picture to port; nothing is drawn.

Port: `particle-render/cable-renderer.ts` builds the buffers per frame and the tessellation per view (10k points p95 2.7 ms in
node, 1k 0.56 ms), `cable-program.ts` has the material's own program read the two buffers from textures ([browser] a cable has
more records than a uniform block holds), `cable-object.ts` draws one object per DrawIndexedInstanced. [browser] The view comes
from the three camera (projectionMatrix[0] = 1 / tan(horizontal fov / 2), planes made relative to the eye, the viewport width in
device pixels); the frame key is the simulation's time and count.

## 12. Paths: nodes and the Path tool

- **Path nodes** (FUN_180826d40) [D]: only while the path is drawn, a point in the selection colour and a white wire
  sphere (5 × 5, radius 16 px at the node, FUN_1814219b0 → FUN_181419250) with the node's pick id. Port:
  `paths/path-nodes.ts` (the point written with the path's lines from `helpers/helper-set.ts`) and
  `paths/components/PathNodeShape.tsx` (the node's pick shape, present exactly while its path is drawn);
  `viewport/components/NodeObject.tsx` (shared) draws no entity box for CMapPathNode.
  **Sphere size [D]** (2026-12-11; was [I]: "a world-size radius of 8, the line batch being world space"):
  FUN_180826d40 calls FUN_181419250(ctx, pos, r, 5, 5, 0xffffffff) with r = FUN_1814219b0(view camera (ctx+0x30),
  pos, 0x10). FUN_1814219b0 0x1814219b0: d = |pos − eye|; the point is moved in front of the camera
  (pos + (|f| − f)·forward, f = (pos − eye)·forward), projected (view vf 0x38), its pixel moved ±px/2 along x, both
  pixels unprojected at distance d (FUN_181421bb0), and r = the distance between the two points: the world length of
  16 pixels at the node, per view and per frame. Port changed: the spheres leave the world-space line batch;
  `helpers/helper-set.ts`'s path pass collects one centre + colour per drawn node (`NodeSphereWriter`, kept with the
  pass's cache, so an edit with no path in it keeps the same object); `paths/components/PathNodeSpheres.tsx` (one
  LineSegments per view, from `helpers/components/EntityHelpers.tsx`) draws them with a shader whose vertex stage
  scales the unit 5 × 5 sphere by `pxWorldSize` (`paths/sphere-size.ts`, the same rule on the view-space centre and the
  projection matrix; Hammer pixels = device pixels, the drawing buffer's size), so a camera move rebuilds nothing; its
  program is linked with compileAsync at canvas mount and after a load (warm task). The pick sphere
  (PathNodeShape.tsx) uses the same radius in the view being picked. Test `paths/sphere-size.test.ts` (against
  `viewport/screen-project.ts` pxWorldSize, the behind-camera mirror, orthographic).
- **The Path tool** (CToolPath, toolpath.cpp; bindings ToolPath/PlacePathNode LMouse, Apply Space, Finish Enter,
  Cancel Esc, AdjustRadiusScale MMouse) [D]: PlacePathNode 0x18035ac30 (trace, else the work plane between the ray's
  ends) → 0x18035a890: undo "Create Path Node"; no path in progress → a path of the tool's combo-box class at the point,
  added and selected; a node appended (vf 0x898) at the point with in / out tangent types 1 (0x1808275d0) and the last
  node's radius_scale when the class has it. Apply 0x18035b530(0) ends the path; Finish 0x18035b530(1) selects it and
  returns to the selection mode's tool; Cancel 0x18035b600 returns to that tool. Port: `paths/path-tool.ts` (+ test),
  `paths/path-tool-commands.ts` (PlacePathNode held with `drags: false`), registered in `app/register-commands.ts`;
  `lib/vmap/save.ts` (shared) now creates CMapPath / CMapPathNode elements with their attribute order.
  Checked again 2026-12-23 [D]: the click point is not rounded (the trace's float point, else the view segment of 65536
  units against the work plane, 0.001 parallel test, t in 0..1). Apply, Finish and Cancel act at the execute phase only
  (slot 0x180). Finish and Cancel call SetActiveTool(mode's tool, 0, 0, 1): manipulation mode 0 (Selection), like every
  DropTool 0x1802ead40 (port: `toSelectionTool` in `stores/editor/tool-slice.ts`). With no class found the record is made
  and nothing else; a cable class makes a CMapCable with the active material (0x180a11980). The new node takes the last
  node's radius pair, both keys. vf21 0x18035a2c0 sets the Objects mode and leaves only the CMapPathNodes of the previous
  selection selected; vf23 0x18035a560 ends the path. AdjustRadiusScale and the panel: §15.
- **The combo's default class [D]** (2026-12-11; was [I]: "the first FGD `path` class"): CToolPath +0x3c0 (the
  remembered class) is zeroed by its ctor (CreateTools 0x18033932d) and written only by CQToolPathUI's
  OnValueChanged (qt_metacall 0x180087910 / 0x180087820); vf14 0x18035a0c0 restores it only when not empty. The combo
  is a CQEntityClassComboBox with mask 0x14 (0x18029f500 → `+0x70 = 0x14`), filled by Populate(1) 0x1801b9830
  (signals blocked): path (type 10) and cable (type 12) classes plus the always-listed types, case-blind order, the
  current item the first one equal (V_stricmp_fast) to HammerSettings' default point / solid / path entity
  (0x180847820 / 0x180847840 / 0x180847800), else item 0. 0x18035a890 reads the combo's `currentText` (CToolPath +0x3b0 → +0x68). With CS2's
  FGD that is `path_generic`. Port changed: `paths/path-tool.ts` `pathClass` uses `classComboNames(…, 0x14)` and
  `defaultEntityClass` (entity-tool/default-entity-class.ts, the same Populate(1) pick). Test `paths/path-tool.test.ts`.
- **A new path's interpolationType and particleSnapshotSpacing [D]** (2026-12-11; was [I]: "interpolationType (0)
  and particleSnapshotSpacing (16, as in base files)"): 0x18035a890 makes the path through the class's node factory
  (0x18099cf80), then SetClass(class, 0, 0) (vf 0x860). The CMapPath factory 0x18080cb00 stores +0x1858 = 1 and
  +0x185c = 16.0 (0x41800000; the `particleSnapshotSpacing` tool attr's getter 0x18081a4a0 reads +0x185c); SetClass =
  CMapPath::vf268 0x18080de00 with a new class reads the class metadata's `default_interpolation` (0x18080dec8):
  "linear" 0, "spline" 1, "bezier" 2 (V_stricmp_fast), anything else leaves the 1. CS2: path_particle_rope_clientside
  (from PathParticleRopeBase) is linear (0), every other path class Spline (1). Port changed (it wrote 0):
  `newPathInterpolation`; save.ts's 16 for particleSnapshotSpacing is the factory's value (unchanged). Test
  `paths/path-tool.test.ts`.
- **The node class [D]** (2026-12-11; was [I]: "the node class fallback when the path class has no path_node_class"):
  AddNode = CMapPath::vf275 0x180810140 makes a CMapPathNode (0x180824b00), adds it to the path (0x1808794d0 →
  CMapPath::vf83 0x18080e980, child added) and then, when the class metadata's `node_entity_class` is not empty, sets
  that class. vf83 (the same rule as 0x18081a580, and vf268 for every node on a class change) gives the node the
  metadata's `path_node_class` (FUN_1813efa40, default "path_node_generic"), replaced by "path_node_generic" when
  CGameData::FindClass finds no such class or its type (+0xc) is not 11 (pathnode) (FUN_180840d20 = the class set).
  The metadata is the class's with the bases' merged in (path_particle_rope_clientside gets path_node_particle_rope
  from its base). Port changed (it used the class's own metadata and a `path_particle_rope*` name rule): `nodeClass`.
  Test `paths/path-tool.test.ts`.
- Perf (2026-12-11, headless Edge, own vite :5191, cache_zoo, 25 runs each; each number is the call plus two
  frames, so ~33 ms of it is the two vsyncs; the call alone p95 1.6 / max 4.8 ms): click that starts a path p95 68 /
  max 184 ms, click that appends a node p95 71 / max 83 ms, undo p95 72 / max 80, redo p95 50 / max 52, selecting /
  deselecting a path (node spheres appear) p95 62 / max 63, `pathLikes` over the document p95 0.1 / max 0.1 ms.
  Before: placePathNode recorded through `edit()` (a deep copy of every node, so every view rebuilt every object):
  ~1.9 s a click on cache_zoo. Now a record that shares the document (`recordAux(…, before)`) and an edit trail naming
  the new nodes (docs/PERFORMANCE.md "Document edits").

## 13. 2D views, snapshot_mesh, skinned snapshots, anim graphs (follow-up)

- **2D views**: they draw no particles (corrected 2026-12-24, §4.4).
- **snapshot_mesh**: ported 2026-12-18 (§6.4). **The skinned / generator snapshot functions**: ported 2026-12-19
  (§6.3): C_OP_LightningSnapshotGenerator bit-exact; the skinned init and movement in their no-bone branch, the only
  one Hammer runs (no hitboxes on a map CP); SkinToBones / RigidSkinToBones are no-ops in Hammer.
- **Anim graphs, node types** (ValveResourceFormat dump of the compiled graphs; §16 has the full census and why Hammer
  never evaluates them on placed models):
  - chicken.vnmgraph: CNmClipNode 390, CNmIDComparisonNode 113, CNmStateNode 98, CNmTransitionNode 90,
    CNmParameterizedClipSelectorNode 40, CNmStateMachineNode 33, CNmStateCompletedConditionNode 12, CNmNotNode 11,
    CNmParameterizedSelectorNode 10, CNmIDToFloatNode 9, CNmAndNode 9, CNmControlParameterBoolNode 4,
    CNmControlParameterIDNode 3, CNmControlParameterFloatNode 3, CNmReferencePoseNode 2, CNmFloatSwitchNode 2,
    CNmChainLookatNode 2, CNmBlend1DNode 2, CNmLayerBlendNode 1, CNmIDBasedClipSelectorNode 1,
    CNmControlParameterVectorNode 1 (21 types);
  - egg_pristine_world.vnmgraph: CNmClipNode 27, CNmTransitionNode 10, CNmStateNode 10, CNmIDComparisonNode 5,
    CNmStateMachineNode 4, CNmParameterizedClipSelectorNode 4, CNmStateCompletedConditionNode 3,
    CNmControlParameterFloatNode 2, CNmAndNode 2, CNmControlParameterIDNode 1, CNmControlParameterBoolNode 1 (11 types).
  An evaluator for these needs state machines with transitions and their condition graphs (ID comparison, and / not,
  state completed), clip and selector nodes driven by control parameters at their defaults, Blend1D, layer blend,
  reference pose and chain look-at, plus the transition blending; that is not a small set, so it was not ported.

## 14. Not ported / unsettled

Ported 2026-12-18 (branch `claude/particles-paths-cables-eb270a`): snapshot_mesh with the mesh and path vf177 (§6.4),
InitFromCPSnapshot's subset / angle paths and SetFromCPSnapshot's interpolation / sub-sampling (§6.3), the glow's
texture override and the env_sun type (§4.3), the CP target order (below), V_powf and the path transform's float
order (§11). The Path tool's AdjustRadiusScale, class combo and point dragging were already ported (§15).
Still not ported (each needs its own RE pass; nothing in the port guesses at them):
- Render variants 0x1807f5f80 / 0x180861040: [D] 2026-12-19, already ported through the instance copies (§1.3);
- Renderer orientation modes that read a point's axes: none exist in 20261124 (§11). (CLOSEST_CAMERA_POSITION: ported
  2026-12-19, PARTICLE_SIM.md §3.4.)
- [D] Entity CP targets: CMapWorld FindEntityByName 0x18092b9e0 (from 0x1807f53e0, bOnlyVisible 0). A query with
  '*' walks the world's IO-node list (+0x1828), any other its bucket (+0x1840 + 0x18 x (MurmurHash2_Bind(query,
  len, 0x3501a674) % 200)); MurmurHash2_Bind 0x180098160 lowercases first (CBufferString::ToLowerFast, tier0
  0x1800544c0, A-Z only); the buckets are filled by 0x18092aef0 (create; empty names skipped) and 0x18092b0b0
  (rename). Match = 0x180989fb0: vf 0x7e0 non-null and V_CompareNameWithWildcards(query, name, 0) == 0 (tier0
  0x18000d4d0: '*' with backtrack to the last star, '?' one byte, ASCII case fold). vf 0x7e0 = 0x180829430
  (`targetname`, "" without; CMapEntity / Path / PathNode / World / Cable / NavLink / ManifestInstance /
  ChoreoAnchor), CMapPrefab 0x180993280 (targetName), CMapInstance 0x18009f710 (""). Port:
  `lib/tier0/name-wildcards.ts` (compare checked against tier0 under unicorn, 42 vectors) +
  `map-particles/cp-target.ts` (+ tests). Cost (20 000 nodes, 25 runs, per store write): exact name 0.30 ms
  median / 0.70 p95 (was 0.18 / 0.45 with the old toLowerCase find); `*` or `?` query 0.45 / 0.72.
  Order among several matching nodes [D, 2026-12-18; was [O]]: the list / bucket insertion order, kept per world
  (`features/entities/world-io-lists.ts`: add 0x18092dfd0 in pre-order, remove 0x18092ef20 swap-remove post-order,
  rename 0x18092b0b0 swap-removing the bucket's last entry into the gap); `cp-target.ts` reads it (+ tests).
- Model animation: pose parameters, the open sequence-container items of §16.6, and
  the CS2 programs' extra streams (`addStreams`, tangents), which are not skinned.
- thumbsrv must be rebuilt and restarted to serve /modelanim (with activity `weights`) and /vsnap.


## 15. Path tool additions (coordinator pass 2026-12-01)

- **AdjustRadiusScale** (MMouse drag; press 0x18035b1a0, move 0x18035af30, end 0x18035b500) [D]: on press, with a
  path in progress whose last node's class has radius_scale: undo "Adjust radius scale" (changed or not); max =
  max(64, grid · 32); t = sqrt(clamp((r − 1/16) / (max − 1/16))); the span is the bevel tools' (`sliderSpan`): W =
  clamp(viewWidth / 2, 100, 400) round the cursor; a start under 16 gives 16 .. W (not 16 + W); an end past
  viewWidth − 16 is moved there; a view narrower than W centres it; the cursor goes to round(min + t · (max − min)).
  Each move: r = (max − 1/16) · t² + 1/16; with snapping (vf54 0x1800ce470) r ≥ grid rounds to the grid, else to
  2^round(log2 r). A radius that differs is written as "%g" (0x18083e7b0) to radius_scale, and to radius_scale_height when
  the class has both (0x180827540). Port: `features/paths/path-radius.ts`, tests in `path-tool.test.ts`.
- **Tool panel** (CQToolPathUI, build 0x18029f500, docs/data/tool_panels.json): group "Path Tool", "Path Type:"
  entity class combo with filter mask 0x14 (path and cable classes), bound to the tool's path class, and the
  key table. Port: `features/paths/components/PathToolPanel.tsx`, mounted for tool 29 in
  `tools/components/ToolProperties.tsx`. The combo's recent-classes section stays empty [D]: its recent list is never
  filled in this build (`class-combo-list.ts`).
- **PathPointManipulator is not a path-node drag** [D]: its Drag (press 0x18019bf10 / move 0x18019bfc0 / end
  0x18019c000) belongs to **CPathPositionHelper** (pathpositionhelper.cpp, FGD helper `path_position`): it drags an
  entity's position-along-its-path keyvalue (one key, or a start / end pair kept inside 0..1, 0x18019a7d0, undo
  "Adjust Path Position"). **No class in CS2's own .fgd files uses `path_position`**; an addon's .fgd can. Ported in full
  (`features/paths/path-position.ts`, `components/PathPositionHandle.tsx`, test); one difference: the arrow follows its
  path's nodes, Hammer's waits for a change of the path or the key (CMapPath::vf74 calls the helpers' empty slot 23). Path nodes and their tangent handles move with the normal gizmo.

## 16. AnimGraph2 in Hammer (2026-12-02)

Question: how does Hammer run a placed model's AnimGraph2 (`.vnmgraph`, the CNm* "animlib" runtime), so the browser can
do the same? Answer from the binaries: **it doesn't** for anything CS2 can place. Builds: hammer.dll 20261112 (Ghidra
`/hammer.dll`) cross-checked against 20261124 (`tools/re/binaries`, `out/update_20261124/map_hammer.json`),
animationsystem.dll 20261124 and meshsystem.dll 20261124 (both imported into the Ghidra project this pass).

### 16.1 Where the runtime lives [D]

- The whole animlib (CNmGraphInstance, ~110 `CNm*Node::CDefinition` classes, the pose tasks, `animgraph_instance.cpp`)
  is linked into hammer.dll, animationsystem.dll and client.dll alike (151 / 154 / 165 CNm RTTI names). The graph
  instances Hammer makes come from `AnimationSystem_001` (`DAT_182737bb8`) vf 0x1a0 and are destroyed with vf 0x1a8;
  Hammer then calls the animlib code linked into hammer.dll on them directly (0x18049ec70, 0x18049d420, 0x1814321f0).
- The model instance's animation controller (+0x2b0) is **not** a graph: it is animationsystem's `CAnimationHelper`
  (vtable 0x180723128, created by `AnimationSystemUtils_001` `DAT_182737bc0` vf0 in 0x181435dd0). Its update
  (vf 0x88 0x18006f3f0) plays sequence layers or a legacy AnimGraph1 (`CAnimationGraphInstance`, +0x150 via vf 0xc0);
  it has no AnimGraph2 path.

### 16.2 The only AnimGraph2 instance on a model [D]

- `CBaseToolsModelInstance` +0x298 holds an AnimGraph2 instance. The only writer of a non-null value is 0x18142d250
  (20261124: 0x18142d240): with no graph given it takes the model's first `m_animGraph2Refs` entry whose
  `m_sIdentifier` is empty (0x1810abb00 count, 0x1810aa6f0 identifier, 0x1810aa710 graph), fills the create-params
  (graph, -1, debug name) and calls vf 0x1a0. Every other store to +0x298 clears it (constructor 0x18142b2e0, vf5,
  0x181435dd0, 0x181436050, 0x181436f20, 0x181437170, all after vf 0x1a8).
- Its pose reaches the bones in 0x18143b770 → 0x18142d420: the graph's final pose (instance+0x108 → +0x47d8),
  mapped NM-skeleton → model bones (0x1810aa140; unmapped bones take the bind pose, 0x1810aaa10), parent-multiplied.
- 0x18142d250 has **one caller in both builds**: `CMapNavLink::SetModelPreview` 0x180191510 (scripts/navlinks.vdata
  `m_vecAnimgraphVars`, `m_sAnimGraphNavlinkType`, `e_navlink_type`, `v_navlink_target`, external graph
  `m_sExternalGraphName`, debug name "NavLinkAnimPreviewHelper"). A `CMapNavLink` is made for an FGD class carrying the
  `navlinkclass` metadata (hammer string table 0x1821b9888); **no CS2 FGD class has it** (fgd.json metadata keys), so
  CS2 Hammer never creates an AnimGraph2 instance on a map object.

### 16.3 What `use_animgraph` really tests [D]

- 0x1807ebe50 → 0x1810aa750 → model+0x350 vf 0x18. Model+0x350 is the sequence container (animationsystem
  `CAnimContainer_Imp`, vtable 0x180722c70, made by `CAnimationSystem` vf 0x58 0x180070ad0 in meshsystem 0x18001bcf0).
  Its graph handle is set by container vf 0x20 from the model keyvalue **`anim_graph_resource`** (top-level member of
  the model's keyvalues, meshsystem 0x180039900) when that resource loads: a legacy AnimGraph1.
- The type-0x54 key path (0x18142c770) loads resource type `vanmgrph` (0x687072676d6e6176), i.e. AnimGraph1 too, and
  logs "Animgraph Model base mismatch" when the graph belongs to another model.
- Census of base CS2 (14056 models, csgo + core VPKs): **no model has `anim_graph_resource`**, and the VPKs hold no
  vanmgrph. So in CS2 Hammer `use_animgraph` never blocks a sequence: a prop_dynamic plays its StartingAnim /
  IdleAnim / defaultanim whatever `use_animgraph` says.
- The browser had `animGraph` = "the model names any anim graph", true for every model with `m_animGraph2Refs`
  (chickens, egg, 80 agents), which made such prop_dynamics play nothing. Fixed: thumbsrv `LegacyAnimGraph`.

### 16.4 The sequence container (what Hammer can play) [D]

animationsystem `CAnimContainer_Imp` vf0 0x180070d30(container, model, groups, n), called by meshsystem 0x18001bcf0
with the model's anim groups:
1. each group and, depth-first, its `m_includedGroupArray` (0x180071470);
2. model flag 0x400000 → a leading `CBindPoseSequence` named "bindPose" (vtable 0x180722ee8);
3. per group the S1 sequence descs (0x180075f80, 0x120-byte records): a name already in the table is skipped; a desc
   whose `m_SequenceKeys` holds `bind_pose` = true (read as a bool; not `m_keyValues`, corrected 2026-12-23) becomes a `CBindPoseSequence` with its name; else with model flag 0x800000 or
   `m_bModelDoc`, the same-named animation backs it (`CModelDocAnimResourceSeq` / `…Delta` / `…WorldSpace`); else a
   `CSeqResourceS1Sequence`;
4. every animation not already named by a sequence becomes a sequence (0x1800781a0; a different sequence of the same
   name logs "sequence/animation name collision"). So the `@`-prefixed animations **are** sequences;
5. `reorder_sequences` (0x180078780) and the activity / pose-parameter tables.
AnimGraph2 clips (`.vnmclip`) are never added. ValveResourceFormat's `Model.GetAllAnimations` appends them (87 for a
chicken, 2190 for an agent), so thumbsrv listed graph clips as sequences; fixed (`ModelSequences.cs`).

Sequence vf 0x70 (the default sequence 0x1810a9e20 skips it) is **delta**, not hidden: `CAnimResourceSequence` family
0x180082890 = constructor 0x180082550's bit = animation `m_bDelta && !m_bImplicitSeqIgnoreDelta`;
`CSeqResourceS1Sequence` 0x18007e940 = desc `m_bLegacyDelta`; `CBindPoseSequence` 0x180067030 = false.

Census (base CS2 csgo VPK, 14001 models): flag 0x800000 on all, 0x400000 on none, no external `m_refAnimGroups`, no
multi / cmd sequence descs. So VRF's list minus the clips is the engine's list in order for every CS2 model. Checked
with ModelAnim.Info: chicken 21 sequences (its body-shape poses and `ref`; none moves the chicken), ctm_fbi 2
(`eye_test`, `tools_preview`), inferno_ceiling_fan 6 (`ref idle idle2 @ref_0 @idle_1 @idle2_2`).

### 16.4a How a sequence is applied, and the chicken's shape poses [D]

The sequence's vf 0x18 (add to pose, args pose, cycle, weight) decides replace vs add:
- plain `CModelDocAnimResourceSeq` (vtable 0x1807221e8) 0x180083080: weight 1 → pose vf 0x48(anim) samples the animation
  straight into the pose, **replacing** it; another weight → sample into a temporary pose (0x180476fd0) and blend with
  pose vf 0x8;
- `CModelDocAnimResourceSeqDelta` (0x180721fe8) 0x180083150: sample into a temporary pose and **add** it (pose vf 0x10).
The two classes differ only there (and vf 0x38 / 0x1f8). The Delta class is chosen only when the animation has
`m_bDelta && !m_bImplicitSeqIgnoreDelta` (0x180075f80 / 0x1800781a0).

chicken_animset's 20 body-shape poses (`chicken_hips_max` … `chicken_waddle_min`, one frame, CCompressedStaticFloat,
every bone's rotation and movement bit set) store identity rotations, zero translations and a scale on a few bones
(`chicken_neck_max`: neck_0 1.63, neck_1 0.66, neck_2 1.19, head 0.78): offsets from the reference meant for adding, but
`m_bDelta` is false. So Hammer plays them with the plain class and replaces the pose: every bone collapses onto its
parent's origin. The browser draws the same collapsed chicken (headless Edge, 2026-12-02) and `ref` draws it intact, so
the decode matches; nothing to change.

### 16.5 Port

| what | where |
|---|---|
| sequence list without AnimGraph2 clips; per-sequence `delta` (vf 0x70) and `bindPose`; bind-pose frames | `tools/thumbsrv/ModelSequences.cs`, `ModelAnim.cs` |
| `animGraph` = legacy `anim_graph_resource` that loads | `ModelSequences.cs` `LegacyAnimGraph` |
| `@` animations are sequences; default sequence skips delta | `web/src/features/model-animation/sequence-choice.ts` (+ test) |
| `bindPose` field | `web/src/lib/vmdl/model-anim.ts` |

No AnimGraph2 evaluator is ported: no CS2 path in Hammer evaluates one on a placed model, so drawing graph poses would
be behaviour Hammer does not have. thumbsrv must be rebuilt and restarted for the new list and flags.

### 16.6 Open

- The order of groups meshsystem passes when a model has both own and include-model groups was not traced to the
  model loader (CS2 models have no external groups, and VRF's order matches every model checked).
- `reorder_sequences` (0x180078780) and multi / cmd sequence descs are not ported: no CS2 model uses them (census).
- AnimGraph2 census for reference (base CS2, 232 graphs, 57 node types; the two CS-specific nodes `CNmAimCSNode` and
  `CNmSnapWeaponNode` exist only in client.dll): graphs are referenced only by the chicken models, egg_pristine and the
  80 agent models (`worldmodel`, `uimodel`, `hudmodel` identifiers).
