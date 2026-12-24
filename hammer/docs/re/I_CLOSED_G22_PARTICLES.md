# G22 particles: [I] items closed (2026-12-16)

Branch `i-items-g22-particles`. Area: particle render / sim / PET / map particles / model animation / physics.
particles.dll, pet.dll and vphysics2.dll addresses are build 20261124, hammer.dll and propertyeditor.dll 20261112.
11 items closed in code (item 2, the PET grid colours, changed only a comment and does not count); the ones tried
and not closed are listed at the end.

## Closed

### 1. Vertex controls c2.z: the definition's vfn 0x50
- Was: `web/src/features/particle-render/vertex-controls.ts:20` `[I: the name]`.
- Decompiled: spritecard slot 69 (vertex controls) reads vfn 0x50 of `**(collection+0x18)`. That object is the
  CParticleSystemDefinition (vtable 0x1804d5278). Slot 0x50 is 0x1800a9ad0, which returns def+0x360. The schema puts
  m_bScreenSpaceEffect at offset 864 = 0x360.
- Hammer: c2.z = 0 when the system definition's m_bScreenSpaceEffect is set, 1 otherwise or with no definition.
- Changed: comment; sprite-renderer.ts and trail-renderer.ts read `sim.def.m_bScreenSpaceEffect` only. They had also
  read a renderer-level field of the same name, which the dll never consults.
- Docs: PARTICLE_RENDER.md c2 row [I] → [D].

### 2. PET ground grid axis colours (comment only, not counted)
- Was: `web/src/features/particles/components/PetGrid.tsx:4` `[I: which axis takes which colour]`.
- Decompiled: pet.dll grid builder 0x1803ff5f0. Block 1 at 0x1803ff837 writes colour 0xff00ff00 (green) on lines along
  +Y. Block 2 at 0x1803ffadd writes 0xff0000ff (red) on lines along +X. Transform 0x1800aba40. The vertex layout is
  VertexColorUVPos_t: position DXGI 6, texcoord DXGI 16 at 0xc, colour DXGI 28 R8G8B8A8_UNORM at 0x14, so 0xff0000ff
  is red. The last line is skipped only when |offset| ≥ 0.1.
- Hammer: red along +X, green along +Y.
- Changed: no code change; the port already drew this. The comment now carries the evidence.
- Docs: PET_LIGHTING.md grid entry [I] → [D].

### 3. Rope (and trail) flag words, slot 70
- Was: `web/src/features/particle-render/trail-renderer.ts:3` `[I: the rest taken as the trail's]`.
- Decompiled:
  - shared part 0x1802c9580;
  - sprite slot 70 0x1802cb350;
  - trail slot 70 0x1802d7440;
  - rope slot 70 0x1802db1f0;
  - FUN_1802c9400 (sets a feature bit);
  - feature-name table PTR_s_UNUSED_18052aa40 (index 0xf = F_OPAQUE).
- Hammer:
  - **Rope:** shared part, then F_DRAW_AS_TRAIL. ADDRESS_V_CLAMP comes from the rope's m_bClampV (+0x34ec), and the
    orientation from m_nOrientationType (+0x351c) << 1. Feature 0x1c (HAS_NO_NORMAL_FOR_LIGHTING) = !m_bGenerateNormals
    (+0x3525). Feature 0xf (F_OPAQUE) = m_bDrawAsOpaque (+0x3524).
  - **Trail:** shared part, F_DRAW_AS_TRAIL, m_bClampV (+0x3350), orientation (+0x2ed8) << 1, then 0x1c =
    orientation != 3. The trail sets none of the sprite-only features: normal map, particle shadows, per-pixel and
    directional lighting.
- Changed: spritecard-flags.ts is split into `sharedFlags`, `spritecardFlags`, `trailFlags` and `ropeFlags`.
  trail-renderer.ts picks rope or trail. Two corrections: trails had taken the sprite features through
  `spritecardFlags`, and they never set HAS_NO_NORMAL; the old doc said they don't.
- Tests: `spritecard-controls.test.ts` "trail and rope flag words" (2 tests).
- Docs: PARTICLE_RENDER.md §8 and §10 [I] → [D], plus the HAS_NO_NORMAL correction.

### 4. InitFromCPSnapshot and PREV_XYZ
- Was: `web/src/features/particle-sim/snapshot-functions.ts:75` `[I: the dll's PREV_XYZ handling here is not read]`.
- Decompiled: C_INIT_InitFromCPSnapshot init 0x18015bf70; the PREV_XYZ store at 0x18015d2c7; the local-space attribute
  masks 0x200005 / 0x200004.
- Hammer:
  - Writing XYZ also stores the same value into PREV_XYZ.
  - Writing PREV_XYZ reads the column as a velocity: PREV_XYZ = XYZ − rotation(v · dt). dt is the previous step
    (collection +0x68), or 0.033333335 when that is 0.
  - A local-space CP transforms XYZ (full), and rotates PREV_XYZ and NORMAL. Other vectors are copied as read; the port
    had rotated every vector write.
- Changed: `initWrite` in snapshot-functions.ts.
- Tests: `snapshot-functions.test.ts` "XYZ also sets PREV_XYZ; a PREV_XYZ write is XYZ − velocity · the previous dt".
- Not ported, and not an [I]: m_bLocalSpaceAngles' angle conversion (scalar path FUN_18035e720).
- Docs: MAP_PARTICLES_ANIMATION.md §11.3 [I] → [D].

### 5. Camera bias: rsqrtps
- Was: `web/src/features/particle-render/sprite-vertices.ts:120` `[I] exact, CS2's rsqrtps is a ~12-bit estimate`.
- Decompiled:
  - sprite template 0x180029567..0x1800295cf (rsqrtps at 0x180029591, plus the other template sites);
  - trail builder 0x18034b900..0x18034b956.
- Hammer: d = P − eye, r = rsqrtps(dz² + (dy² + dx²)), P − (d·r)·bias, all in float32 with no Newton step.
- Changed:
  - New `rsqrtps.ts`: the RSQRTPS table measured on this machine's Ryzen 7 7800X3D (Zen 4). The instruction was run
    from executable memory over every float in [1, 4). The result depends only on exponent parity and the top 12
    mantissa bits, and scales by 4^−k. Checked on every 7th positive normal float (3.0·10^8 inputs, 0 mismatches,
    special values included).
  - `cameraBiased` in sprite-vertices.ts, used by sprites and trails.
- Caveat: RSQRTPS is implementation-defined. On an Intel CPU, Hammer's own output differs in the last bits, so the
  port is exact against Hammer on AMD Zen 4.
- Tests: `rsqrtps.test.ts` (32 measured hardware pairs, special inputs, one biased position).
- Docs: PARTICLE_RENDER.md §1 row plus a new §1.1.

### 6. Map effects: the definitions' m_hSnapshot
- Was: `web/src/features/map-particles/map-effects.ts:38` `[I: the definition's default snapshot, taken as CP0's]`.
- Decompiled:
  - collection init 0x180038bc0: children created first through 0x1800b2ca0, then SetControlPointSnapshot at
    0x180039e94;
  - SetControlPointSnapshot 0x180036710, which recurses over the +0x20 / +0x30 child links;
  - def accessors vf 0xd0 / 0xd8 (0x1800a9af0 / 0x1800a9b00);
  - hammer.dll helper 0x1807f27d0, which sets the CP0 snapshot only when helper+0xad8 is set.
- Hammer: each collection's CP n holds the snapshot of its outermost ancestor-or-self whose definition names one at
  m_nSnapshotControlPoint. The helper's own snapshot, when it has one, then goes on CP0 of every collection.
- Changed:
  - `startSnapshots`, `defSnapshotPath` and `GroupOptions.defSnapshot` in system-group.ts (per-sim snapshot arrays);
  - `treeSnapshots` in game-snapshots.ts;
  - used by map-effects.ts, PET's ParticleSimScene, ParticleAssetPreview and the particle thumbnails.
- Tests: `system-group.test.ts` "starts each collection with the outermost definition snapshot …".
- Docs: MAP_PARTICLES_ANIMATION.md [I] → [D].

### 7. Sequential path: which point's forward
- Was: `web/src/features/particle-sim/paths.ts:5` `[I: which point's forward]`.
- Decompiled:
  - path function 0x18004d110;
  - SetControlPointOrientationFLU 0x18003ec30 (forward at CP entry +0x18);
  - CP table init 0x180039ef0 (forward (1, 0, 0));
  - CPathParameters layout from the schema.
- Hammer: m_nBulgeControl 2 uses the end point's forward; any other value the start point's. k = 1 − |(E−S)/|E−S| · f|,
  0 when |E−S| ≤ 1e-6. M += f · |E−S| · bulge · k / |f| when |f| > 1e-6.
- Changed: pathAt in paths.ts.
- Tests: new `paths.test.ts`. Control 2 with a +z end forward bulges; control 1 with a start forward along the path
  does not.
- Docs: PARTICLE_SIM.md §11.9.

### 8. PET property groups without `+`
- Was: `web/src/features/particles/components/ObjectFields.tsx:56` `[I: without + the flag takes the row's +0x73 default …]`.
- Decompiled (propertyeditor.dll):
  - 0x180011ee0: entry +0x10 = domain +0x73, or 1 with `+`;
  - 0x180012420 and 0x180013000 / 0x1800158f0: group node +0x38 = autoexpand;
  - 0x1800409e0: state 3 / 2 from the remembered expanded / collapsed sets, else autoexpand ? 1 : 0;
  - 0x180013dd0: the layout lays out a collapsible node's children only for states 1 and 3;
  - 0x1800144e0 and 0x18001af10: reset paths.
  - pet.dll vf 0x100 0x180020ed0: `xor al, al`.
- Hammer: a PET group without `+` starts collapsed; with `+` it starts expanded.
- Changed: new `features/particles/start-group.ts` (`startGroup`), used by ObjectFields.
- Tests: `start-group.test.ts`.
- Not ported (no [I] on it): `a/b` nested groups and `name:label` entries, which 0x180011ee0 splits; 2 CS2 fields use
  `/`.
- Docs: PARTICLES.md line 503 [I] → [D].

### 9. Model helper: which animation key wins (`use-animated-pose.ts`)
- Was: `web/src/features/model-animation/use-animated-pose.ts:18` `key applied last wins in Hammer, here defaultanim [I]`.
- Decompiled: CMapEntity vf 0x7d8 0x180856ee0 (calls the new helper's vf 0x78 for every tool attr, absent keys with
  ""), vf 0xe8 and BuildGameDataToolAttrs 0x180835180 (FGD rows from the cached row list 0x180841b50 in GDclass
  variable order, then the entity_properties keys no row names), CModelHelper::vf15 0x1807eb300, the model key path
  0x1807ef560 → 0x1807e9ed0 → 0x180983250 → 0x181435dd0, SetAnimation 0x181439910 (+0x2a8).
- Hammer: no CS2 class has a `defaultanim` variable, so the key comes after the preview rows and wins at creation,
  even when empty (then the default sequence). An edit runs vf15 for the changed key only: a preview key or
  `use_animgraph` edited later switches to the preview animation.
- Hammer, the rest of the helper's life (MAP_PARTICLES_ANIMATION.md §2.2 "Model key, helper re-creation, undo"):
  - +0xb1 / +0xb0 / +0x570 are written by HelperFactory_model 0x1807e46e0 (0x1807e4c24..0x1807e4cc5), +0x588 = 1 only by
    FUN_1807ea3d0 (`model_from_key` metadata, in no CS2 helper), the ctor 0x1807e1c30 clears them.
  - 0x1807ef560 compares FUN_18139f930 ids (MurmurHash64B of the fixed name, seed 0xedabcdef, checked against CS2's
    compiled ExternalReferences, plus the extension token); a new id makes a new instance (0x1807e9ed0) whose name and
    default are "".
  - An edit of a model variable makes the helpers again (CMapEntity vf267 0x180898bb0 → CreateHelpers 0x1808991e0);
    undo / redo do so always (OnUndoApplied 0x1808561a0 → CMapEntity vf 0x7d0 0x180898ba0).
  - resourcesystem vf 0x278 = 0x180016540 (disassembled from game/bin/win64): its flag means "warn when missing"; the
    earlier [O] "waits for the load" was wrong and is fixed in the doc.
- Changed: `helper-anim.ts` (factory, vf15 key handlers, 0x1807ef560, vf267, `remakesHelpers`), `model-resource-id.ts`,
  `history-restore.ts` (store listener from model-animation-commands.ts), use-animated-pose.ts; the key handlers left
  sequence-choice.ts.
- Tests: `helper-anim.test.ts` (9: hash vectors, names, creation, model-key reset, preview_model, re-creation, variable
  types, undo / redo marks, an fgd.json check that no CS2 helper uses the left-out factory branches).
- Cmd_RandomizeChoices makes the helpers again too: map-variables/randomize-choices.ts (`markHelpersRemade`).
- Commits: 70261c0, 69931c9, 42652fb.

### 10. Model animation cycle rule (`model-anim.ts`)
- Was: `web/src/lib/vmdl/model-anim.ts:46` `[I: the anim controller's cycle rule is not traced]`.
- Decompiled (animationsystem 20261124): AnimationSystemUtils_001 vf 0 0x180070460, controller ctor 0x18006cdf0
  (vtable 0x180723128), update vf 0x88 0x18006f3f0, the sequence step 0x18006e8c0, set sequence vf 0x38 0x18006d850,
  vf 0xf0 (mode setter), CModelDocAnimResourceSeq vf 0x178 0x180082c80 / vf 0x60 0x180082830, ctor 0x180082550; plus
  a scan of animationsystem for writes of +0x85 and of hammer.dll for vf 0xf0 calls through +0x2b0.
- Hammer: cycle = rate · dt + cycle in float32 (mulss, addss), rate = fps / (frames − 1). Out of [0, 1] the cycle
  wraps, for every sequence: non-looping ones would clamp only with the controller's +0x85 or a mode other than 0,
  and nothing Hammer runs sets either. The port held non-looping sequences on their last frame.
- Changed: `cycleRate`, `advanceCycle` and `framePosition(cycle)` in model-anim.ts; the clock (anim-clock.ts) and the
  pose (animated-pose.ts) carry a cycle.
- Tests: `model-anim.test.ts` (rate, float32 advance, wrap, 1 stays 1, below 0).
- Commit: 9a85666.

### 11. Model animation sampler (`anim-sample.ts`)
- Was: MAP_PARTICLES_ANIMATION.md §2.3 "Frames are interpolated (lerp / nlerp) [I]", left open by item 10.
- Decompiled (animationsystem 20261124): the layer path 0x180474860 → 0x180474870 → 0x180474e00, seq vf 0x18
  0x180083080, recorder vf 0x48 0x180476fd0 (command 10: cycle, anim index), the command runner 0x180476630 →
  0x1804769b0, case 10 0x18047f460 (frame = f32(frames − 1) · cycle, cvttss2si, t), 0x18047e670 (clamps, blocks of
  m_nFramesPerBlock, the last frame's own block, the decoder's vf 0x10 static test), the blends 0x18047af70 (Vector3),
  0x18047ab20 (float), 0x18047c6d0 (quaternion: sign flip by dpps, r = b·t + a·(1−t), rsqrtps Newton step).
- Changed: `anim-sample.ts` (`sampleFrame`, `blendQuat`, `sampleLocals`), `model-anim.ts` (`animated` channel bits,
  `skinMatrices` from local transforms), animated-pose.ts; thumbsrv's ModelAnim.cs / ModelSequences.cs send the
  per-frame static-decoder bits (`animated`, read from VRF's frame blocks by reflection).
- Tests: `anim-sample.test.ts` (5), `model-anim.test.ts` updated.
- Commit: b850bc2.

### 12. Physics tool Add / Remove cursors (`selection-cursors.ts`)
- Was: `physics-cursor.ts` `[I: the browser's default arrow]`, PHYSICS_TOOL.md §1 and §11 item 7.
- Decompiled: CToolPhysics vf51 0x18035fb30 (FUN_1813069d0 bindings 1 / 2 → kind 2 add, 3 remove, 4 both),
  FUN_18033a860 (+0x80 / +0x88 / +0x90, else +0x78, + 0x20 · selection mode), CToolManager::LoadCursors 0x18033a8d0
  (base + mode overlay from 0x181e37980 + add / sub / toggle), the composite 0x1813431f0 (largest layer's size, layers
  drawn at 0, 0) and 0x1813434a0 (utils/tool-cursor.ts).
- Changed: `selection-cursors.ts` (new), physics-cursor.ts, physics-commands.ts (loads them at registration).
- Tests: `selection-cursors.test.ts` (3).
- Commit: a36b9a8.

## Tried, not closed

- **Physics friction mix.** vphysics2 0x180018e10 is CPhysicsFrictionSnapshot's last method (vtable 0x1803f5718):
  sqrt(a+0x24 · b+0x24). That is the friction it reports, not proven to be the solver's mix, and the solver is a
  stand-in. Body damping: VPhysXBodyPart_t's KV3 defaults (0x1800a6f40) give linear and angular damping 0, which the
  port already uses, but Rubikon's damping integration was not found. Neither is closed.
- **system-group.ts attach types (PET preview drivers).** PET places preview control points itself (pet.dll has its
  own m_iAttachType attribute table and a preview scene). This needs PET's preview entity / attachment code reversed.
- **paths.ts other parts.** Only the bulge was re-read against 20261124. The rest of the file still carries its [O]
  note (m_bCPPairs, the tolerance skip, the random-bulge table index at collection +0x914).
- **rope / trail NaN handling.** Browser-only (the D3D rasteriser drops NaN vertices), so it is not an item.
- **PetGroundPlane lighting, ParticleAssetPreview grid, cable-renderer programs.** Each needs a whole engine path
  (generic.vfx forward lit, assetpreview.dll, which is not in Ghidra, and the cable shaders). Not attempted.
- **Physics [I]s (lib/physics, features/physics).** The solver is a documented stand-in for Rubikon. A friction-like
  sqrt mix was found at vphysics2 0x180018e10, but its fields are unproven. None was closed.
