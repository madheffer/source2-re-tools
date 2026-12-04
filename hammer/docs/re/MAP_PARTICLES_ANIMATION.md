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
No other writer of +0x2f8 was found [I], so the seed is 1 for every helper.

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

Instance slots (+0xc0/+0xc8): one per render variant of the entity (`0x1807f5f80`, from `0x180861040(entity,
…, 2)`), normally one [D/I].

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

Cycle wrap: looping sequences wrap over their cycle frames, others hold the last frame [I: the controller's
cycle rule was not traced]. Frames are interpolated (lerp / nlerp) [I].

### 2.4 Data: thumbsrv `GET /modelanim` [V]

`tools/thumbsrv/ModelAnim.cs`, route in `Program.cs`, proxied by `web/vite.config.ts` (`^/modelanim`):
- `?path=m.vmdl` → bones (bind pose, parent-relative: VRF `Skeleton.Bones`), sequences (VRF
  `Model.GetAllAnimations` with an IFileLoader over thumbsrv's VPK reader: name, activities, looping, hidden,
  delta, fps, frames), `animGraph` (the legacy `anim_graph_resource` keyvalue, §16.3), and per
  /model buffer (same order as ModelExport) the blend indices remapped to skeleton bones
  (`Model.GetRemapTable(meshIndex)`, `VBIB.GetBlendIndicesArray`) and weights.
- `?path=m.vmdl&seq=N` → fps, frames, cycleFrames, looping and per frame per bone pos/rot/scale
  (`AnimationFrameCache.GetFrame`).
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
- the sequential path's bulge controls 1/2: the start point's forward [I: which point].
With no frame (PET's preview) nothing changes. The helper gives CP0 the entity's angles and an attached
`cpoint<N>` its target's angles (`map-particles/particle-helper.ts` `controlPoints`); fixed points keep their
orientation. Renderer orientation modes that read a point's axes were not looked at (gap).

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
  RestartParticleEffects includes them. Not ported: the texture override, the env_sun type.
- **CParticleRopeHelper** (`particle_rope`, factory 0x180198680 → ctor 0x180198700 on the particle helper base
  0x1807f1dd0; reads vdata `default_radius` / `default_spacing`) [D]. It lives on a CMapPath
  (path_particle_rope_clientside is a `path` class) and runs the rope along the path's nodes. **Not ported**:
  the browser's document has no CMapPath or path nodes (no NodeKind, not loaded from the vmap), so the rope has
  nothing to follow. It needs path support first; the rope renderer itself exists (TrailRenderer draws
  C_OP_RenderRopes).

### 4.4 Particles in the 2D views: unsettled

The helper's draw path does not look at the view: vf2 0x1807f4a40 only sets selection / overlay layer flags on
the instance's scene object (0x18085f5a0), vf43 only tests Show Particles [D]. 2D views render the same scene
world through CMapView::SetupRenderLayers 0x180173d60 with render modes < 3 (the FullBright / HighContrast
pipeline names and the `ToolsWireframe` layers) [D]; whether that pipeline draws particle scene objects is
decided by scenesystem's layer matching, which was not traced. Not ported (3D views only).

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
tree like `cps`; `SimOptions` / `GroupOptions.snapshots`). The map effect puts the helper's `snapshot_file`, else the
system's `m_hSnapshot`, into CP 0 before the simulation starts [I: the definition's snapshot as CP 0's default].

### 6.3 Functions [D, particles_20261124.dll]
Census of the 2,676 base CS2 systems (thumbsrv GET /particle): 167 name an `m_hSnapshot`; emitters with
`m_nSnapshotControlPoint`: 203; C_INIT_InitFromCPSnapshot 127; C_OP_SetFromCPSnapshot 21;
C_INIT_InitSkinnedPositionFromCPSnapshot 19; C_OP_LightningSnapshotGenerator 9; C_OP_MovementSkinnedPositionFromCPSnapshot
6; C_OP_SnapshotSkinToBones 3; C_OP_SnapshotRigidSkinToBones 2.
- **C_OP_InstantaneousEmitter** count (0x180103820): with `m_nSnapshotControlPoint` (+0x65c) ≥ 0 the count is that
  CP's snapshot count (0 without a snapshot) instead of m_nParticlesToEmit; with a creation-time column it emits by
  time (not ported). Port: `emitters.ts`.
- **C_INIT_InitFromCPSnapshot** (vtable 0x1804eaa88; post-load 0x18015ae70, init 0x18015bf70): post-load clamps the CP
  to 0..63, the local-space CP to −1..63, and a read field of −1 takes the write field. Per new particle the index is
  the manual one (when `m_nManualSnapshotIndex` is not the literal −1: max(0, trunc) mod count), a random one
  (count · T[(table offset + k) & 0xfff], k the collection counter when `m_nRandomSeed` is 0, else seed + a per-function
  counter), or the next in order (the function's persistent counter, reversed count − 1 − counter; counter = (counter +
  max(1, trunc(increment))) mod count). The read column goes to the write field, through the local-space CP's transform
  (positions) / rotation (normals) when set. Not ported: `m_strSnapshotSubset`, the angle-component path
  (`m_bLocalSpaceAngles`), PREV_XYZ from the frame time.
- **C_OP_SetFromCPSnapshot** (vtable 0x180507300, operate 0x1801ff700): each step over the particles in order from
  ceil(clamp(`m_nSnapShotStartPoint`, 0, count − 1)), stepping max(1, trunc(increment)) mod count (reverse / random as
  above), `m_bPrev` also writes PREV_XYZ. Not ported: `m_flInterpolation` / `m_bSubSample` (the fractional start).
Port: `particle-sim/snapshot-functions.ts` (+ test), registered in `function-registry.ts`. The skinned and generator
functions are not ported.

### 6.4 snapshot_mesh and the path snapshot
- `snapshot_mesh` names a mesh node; the helper's snapshot +0x2e0 comes from it through vf26 / 0x1807f5910 (not
  reversed); meshes fill a snapshot with `CMapMesh::FillParticleSnapshot` (vf177, DOCUMENT.md). Not ported.
- **CMapPath::vf177** 0x18080ea90 [D] (the path's FillParticleSnapshot): `FUN_180813ca0(path, 0, particleSnapshotSpacing
  (+0x185c), positions, colours, radii)` samples the curve, and the snapshot gets the columns "position", "color" and
  "radius". The sampler [D, partly]: per segment the points are spaced along the curve (FUN_180c17ec0, not read), the
  radius is lerped between the two nodes' `radius_scale` (and `radius_scale_height`; 1 when the class has neither,
  0x1808260e0), the colour between their tint colours (vf195 GetTintColor, 0x180826470). Not ported (§7.3).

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
`helpers/helper-set.ts` calls `writePath` for them (one line, rebuilt with the line helpers). [I] a path without
`interpolationType` is treated as 2 (node types); loops wrap only through the drawn closing segment, the end tangents
use the node itself as the missing neighbour even on a loop.
Path nodes and the Path tool: §12.

### 7.3 path_particle_rope_clientside (ported in §11)
What it needs, in order: the path snapshot (§6.4: the curve sampler FUN_180c17ec0 and how CParticleRopeHelper hands
the snapshot and the path's CPs to its effect, not reversed); then, in the default effect
`particles/entity/path_particle_cable_default.vpcf`, C_OP_RopeSpringConstraint (the simulation runs no constraints,
PARTICLE_SIM.md §7) and the C_OP_RenderCables renderer (not among the browser's renderers); with 15 s of
pre-simulation. Without the constraint the rope falls under gravity, so drawing it now would be wrong.

## 8. Uncontrolled points and the 2D views (follow-up)

- **Uncontrolled control points start at the world origin** [D]: `FUN_180039ef0` (particles_20261124.dll) allocates a
  collection's control-point entries (one per point the definition uses, mask +0x148; CP 0 and 1 always) and zero-fills
  them: position (0,0,0) at entry +0. A point the helper never binds keeps that. Port: the map effect's CP array starts
  with 64 points at (0,0,0) (`map-effects.ts`), replacing the CP0 fallback for map effects (PET's preview keeps its own
  choice).
- **2D views**: SetupRenderLayers 0x180173d60 runs the same world pipeline for 2D views and, for render modes < 3,
  sets the tools vis-mode attribute 0xe3bf15cd to "FullBright" / "HighContrast" (FUN_18017d940) [D]; the string is not
  referenced in scenesystem_20261124.dll (only `mat_fullbright`), so the mode is interpreted by the game's render
  pipeline (CSGO pipeline, client side), whose handling of particle layers in that mode was not traced. Unsettled; 2D
  views still draw no particles.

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
  tint per channel; force scale 1, 0 at the point of every node with `pin_enabled` (0x1808260c0; FGD default 1).
Port: `features/paths/rope-snapshot.ts` (+ test). [I] the curve length (FUN_180823a10) as a 64-step polyline; colour
bytes → linear as the sRGB curve (0x180bfdbe0's tail not read). The map effect for a `particle_rope` class on a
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
`BasicMovement` (operators.ts), registered in `function-registry.ts`. Other constraints (collisions, world trace,
plane, ...) are not ported. InitFromCPSnapshot writing XYZ also sets PREV_XYZ [I: the dll's handling of PREV there
was not read; without it snapshot particles start with a velocity].

### 11.4 C_OP_RenderCables (approximated)
`particle-render/cable-renderer.ts`, registered in `particle-renderer.ts` and `RENDERERS`: a tube through the
particles in index order (radius · m_flRadiusScale, tint · m_vecColorScale, alpha · m_flAlphaScale, texture repeats
per segment and around). [I] The engine's cable programs (the material's own shader, tessellation, roundness, caps,
lighting) were not reversed (vtable 0x180520248): 8 sides, unlit, the material's colour texture thumbnail.
Checked in headless Edge: a path_particle_rope_clientside with two pinned nodes draws its path line, node spheres and
a hanging cable; in node, the default effect (`path_particle_cable_default.vpcf`, 11 snapshot points) keeps its ends
pinned and sags between them.

## 12. Paths: nodes and the Path tool

- **Path nodes** (FUN_180826d40) [D]: only while the path is drawn, a point in the selection colour and a white wire
  sphere (5 × 5, radius 16 px at the node, FUN_1814219b0 → FUN_181419250) with the node's pick id. Port:
  `paths/path-nodes.ts` (sphere and point written with the path's lines from `helpers/helper-set.ts`; [I] a
  world-size radius of 8, the line batch being world space) and `paths/components/PathNodeShape.tsx` (the node's pick
  shape, present exactly while its path is drawn); `viewport/components/NodeObject.tsx` (shared) draws no entity box
  for CMapPathNode.
- **The Path tool** (CToolPath, toolpath.cpp; bindings ToolPath/PlacePathNode LMouse, Apply Space, Finish Enter,
  Cancel Esc, AdjustRadiusScale MMouse) [D]: PlacePathNode 0x18035ac30 (trace, else the work plane between the ray's
  ends) → 0x18035a890: undo "Create Path Node"; no path in progress → a path of the tool's combo-box class at the point,
  added and selected; a node appended (vf 0x898) at the point with in / out tangent types 1 (0x1808275d0) and the last
  node's radius_scale when the class has it. Apply 0x18035b530(0) ends the path; Finish 0x18035b530(1) selects it and
  returns to the selection mode's tool; Cancel 0x18035b600 returns to that tool. Port: `paths/path-tool.ts` (+ test),
  `paths/path-tool-commands.ts` (PlacePathNode held with `drags: false`), registered in `app/register-commands.ts`;
  `lib/vmap/save.ts` (shared) now creates CMapPath / CMapPathNode elements with their attribute order. [I] the combo's
  default class (first FGD `path` class), a new path's interpolationType (0) and particleSnapshotSpacing (16, as in
  base files), the node class fallback when the path class has no `path_node_class`. Not ported: AdjustRadiusScale,
  the tool panel (class combo), PathPointManipulator dragging.

## 13. 2D views, snapshot_mesh, skinned snapshots, anim graphs (follow-up)

- **2D views**: the vis-mode attribute hash 0xe3bf15cd (the "FullBright" / "HighContrast" value SetupRenderLayers
  sets for render modes < 3) has no constant use in client_20261124.dll (find-constant-uses, instruction-limited) and
  client has no "FullBright" / "HighContrast" strings (only `mat_fullbright`, `fullbright`); the pipeline that reads it
  was not found. Unsettled; 2D views draw no particles.
- **snapshot_mesh and the skinned / generator snapshot functions**: not ported in this pass (the mesh snapshot builder
  0x1807f5910 and CMapMesh::FillParticleSnapshot, and C_INIT_InitSkinnedPositionFromCPSnapshot (19 base systems),
  C_OP_LightningSnapshotGenerator (9), C_OP_MovementSkinnedPositionFromCPSnapshot (6), C_OP_SnapshotSkinToBones (3),
  C_OP_SnapshotRigidSkinToBones (2) were not reversed).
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

- Particles in the 2D views (§13), snapshot_mesh and the skinned / generator snapshot functions (§13), the engine's
  cable programs (§11.4, approximated), constraints other than the rope spring, InitFromCPSnapshot's subset / angle
  paths, the glow's texture override and the env_sun type, render variants (several slots), renderer orientation
  modes that read a point's axes, the Path tool's AdjustRadiusScale / class combo / point dragging.
- Entity CP targets resolve to the first entity with that targetname, case-blind [I: 0x18092b9e0 not read].
- Model animation: pose parameters, the open sequence-container items of §16.6, and
  the CS2 programs' extra streams (`addStreams`, tangents), which are not skinned.
- thumbsrv must be rebuilt and restarted to serve /modelanim (with activity `weights`) and /vsnap.


## 15. Path tool additions (coordinator pass 2026-12-01)

- **AdjustRadiusScale** (MMouse drag; press 0x18035b1a0, move 0x18035af30, end 0x18035b500) [D]: on press, with a
  path in progress whose last node supports a radius: undo "Adjust radius scale"; max = max(64, grid · 32);
  f0 = sqrt((r − 1/16) / (max − 1/16)); a pixel range W = clamp(viewWidth / 2, 100, 400) starting at
  cursorX − f0 · W, kept inside 16 .. viewWidth − 16. Each move: f = (x − start) / W clamped, r = (max − 1/16) ·
  f² + 1/16; with snapping (tool vf 0x1b0) r ≥ grid rounds to the grid, else to 2^round(log2 r); the node's
  radius_scale is set. Port: `features/paths/path-radius.ts` (+test), registered in `path-tool-commands.ts`.
- **Tool panel** (CQToolPathUI, build 0x18029f500, docs/data/tool_panels.json): group "Path Tool", "Path Type:"
  entity class combo with filter mask 0x14 (path and cable classes), bound to the tool's path class, and the
  key table. Port: `features/paths/components/PathToolPanel.tsx`, mounted for tool 29 in
  `tools/components/ToolProperties.tsx`. [I: the combo's recent-classes section is not kept.]
- **PathPointManipulator is not a path-node drag** [D]: its Drag (press 0x18019bf10 / move 0x18019bfc0 / end
  0x18019c000) belongs to **CPathPositionHelper** (pathpositionhelper.cpp, FGD helper `path_position`): it drags an
  entity's position-along-its-path keyvalue (one key, or a start / end pair kept inside 0..1, 0x18019a7d0, undo
  "Adjust Path Position"). **No class in CS2's game data uses `path_position`**, so there is nothing to drag in
  CS2 content: exact parity. Path nodes and their tangent handles move with the normal gizmo.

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
   whose `m_keyValues` has `bind_pose` becomes a `CBindPoseSequence` with its name; else with model flag 0x800000 or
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
