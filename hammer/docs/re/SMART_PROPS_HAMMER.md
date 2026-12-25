# Smart props: the Hammer side (hammer.dll 20261112)

Addresses are hammer.dll 20261112 (Ghidra /hammer.dll) unless marked. The runtime (smartprops.dll: definitions,
elements, evaluation) is ported separately (`web/src/lib/smartprops`, `SMART_PROPS_RUNTIME.md`); this file covers
what hammer.dll does around it. [D] = read in the decompile.

## 1. CMapSmartProp fields

| offset | what | writer / reader |
| --- | --- | --- |
| +0x4a8 | smartPropFilename | SetSmartPropFilename 0x1809d64a0 |
| +0x580 | evaluation version {definitionVersion int, classes [{name, version}]}; definitionVersion −1 = unset (0x1813afda0) | vf246 load, 0x1813afa10 copy |
| +0x5a0 | evaluation locked (bool) | block reason |
| +0x5b0 | store: config entries (0x60 each), parameter set at +0x18 (count +0x20, values +0x28, 0x20 each: id, name, KV3), legacy list +0x38, config hash +0x50 | vf246 / vf245, 0x1813b4050, 0x1813b40d0 |
| +0x620/+0x628 | shapes (0x30) | 0x1809d68b0 |
| +0x638/+0x648 | elementVertexData table | vf245 / vf246 |
| +0x688 | collision mode | |
| +0x6a0 | definition resource handle (*handle = CSmartProp; byte +0x18 bit 1 = missing) | |
| +0x6a8/+0x6b4 | the culling box (every instance's box), node space | 0x1809d6620, vf189 |
| +0x6c0/+0x6cc, +0x6d8 | the primary instance's box and the scales x it was made at | 0x1809d6620, vf188 (§3.6) |
| +0x6dc | evaluated once (set at the end of the update job) | vf245 |
| +0x6de | definition load pending | OnDefinitionResourceLoaded 0x1809d47f0 |
| +0x720/+0x728 | instances (CMapSmartPropInstance per instance path; path hash MurmurHash2 at +0x740) | 0x1809ce000 |
| +0x7e0/+0x7e8 | parameters (CMapSmartPropParameter, 0xa0) | RebuildParameters 0x1809d9e70 |
| +0x818 | dirty bits: 2 parameters changed, 4 definition changed (job vf1 rebuilds shapes 0x1809d68b0 and parameters 0x1809d9e70), 0x10 prune store 0x1813b3c10; 8 counts with 2 for InvalidateRender's argument | |
| +0x820/+0x828 | dirty shape indices | |
| +0x838 | the choice overrides (path 0x38 bytes, mode +0x38; 0x40 each) the next evaluation of the primary instance takes, then cleared (0x1809d54c0) | 0x1809c4be0 |

## 2. Runtime seam (`features/smart-props/smart-prop-seam.ts`)

Hammer calls, by smartprops.dll vtable slot (CSmartPropSystem vtable 0x1801234d8, CSmartProp 0x180122b88 in the
24 build, `tools/re/out/smartprops_vtables.json`):
- CSmartProp vf 0x28 (slot 5, 0x1800082d0): the parameter descriptors, 0xa8 bytes each: +0 kind, +4 data type,
  +8 id, +0x10 name, +0x18 display name, +0x20 default KV3, +0x30/+0x40/+0x50 min/max/step KV3s, +0x60 model path,
  +0x68 suppress expression, +0x70 readonly expression, +0x78 choice count, +0x80 values, +0x98 captions.
- CSmartProp vf 0x10 (slot 2): the definition's evaluation version.
- CSmartPropSystem vf 0x88 (slot 17, 24-build 0x18001f960): Evaluate(env, def, xform, &seed, flags, vars, list,
  store, config out, store, out models (instance +0x88, 0xd0 each), instance +0xa0, instance +0xc0); each argument's
  meaning by the disassembly of the call: §3.4.

## 3. Evaluation driving

### 3.1 Update job
UpdateJob vf103 0x1809bd1d0 creates CMapSmartPropUpdateJob. vf1 0x1809d4c50 (dirty 4: shapes + parameters; 0x10
prune). vf2 0x1809d4860 → 0x1809d81b0(node, paramsChanged = (+0x818 >> 1) & 1, out list). The job's end clears
+0x820 and +0x818, sets +0x6dc and calls vf 0xb0 on the helpers at +0x188.

### 3.2 0x1809d81b0
1. reason = GetEvaluationBlockReason 0x1809c9a60 (taken once, before evaluating).
2. The primary instance (0x1809ce000; instance path from vf 0x4f8 / 0x1808a4290 or the node id at +0x300, hashed
   by 0x1807e7e80): when 0x1809e4a80 and (paramsChanged or 0x1809e49d0), 0x1809ea220(instance, reason == 0,
   node +0x838, store) and, if it evaluated, it joins the out list. 0x1809d54c0(+0x838).
3. Every other instance the same with no choice overrides (+0x838 is the primary's only). The store is one: each
   evaluation takes the configuration the one before left and writes its own back, so the primary goes first.
4. reason 0: 0x1813afa10 copies the definition's version (CSmartProp vf 0x10; the static empty version at
   0x1821e0210 while the handle is unloaded or missing) into +0x580.

0x1809ea220 → 0x1809e9e40: transform from the path matrix (0x1808a4550, decompose 0x180bfb080): position, uniform
scale = the largest |axis scale| (overwritten in lane 3 by 0x18085da30), quaternion 0x180c01f50; environment
CMapDocSmartPropEvaluationEvironment (vf0 0x1809e5d20, vf1 0x1809df680, world at +8); seed node vf 0x618; then the
runtime's Evaluate (§2); then 0x1813b3670 (config hash) and 0x1813b4820 (outputs to node-local space).

#### 3.2.1 Decompiled detail (2026-12-21; ported in `evaluate-instance.ts`, `smart-prop-instances.ts`)
- 0x1809ea220(inst, full, cfgOut, store): evaluates (0x1809e9e40) when `full` or inst+0x160 == 0; then, unless
  (`full` and 0x1809dcac0(node) == 0), 0x1809e83f0(inst+0x88) and 0x1802bda30(inst+0xa0); clears the dirty byte
  inst+0x80; returns whether it evaluated. 0x1809e4a80 = node+0x370 byte && 0x1808a4ac0(inst+0x10); 0x1809e49d0 =
  inst+0x80. 0x1809dcac0: game setting 0x18097c350 and node vf 0x4a0 == 3 → the nearest CMapDeformer ancestor
  (stops at a parent whose vf 0x4a0 & ~2 == 0) with +0x4b1 set and 0x180c268c0(+0x4c0) → its deformer (+0x4c0).
- 0x1809e9e40(inst, cfgOut, store): clears the output (0x1813ad1d0(inst+0xc0), +0x1e0 = 0); definition = node+0x6a0
  (0x1809d30f0); world vf 0x4f8: none → tail-calls vf 0x4f8(node, 0) and returns. Environment {vftable, world}:
  world = node+0x5a8 byte (0x1809d1bc0) ? CMapNode_GetParentWorld(node) : vf 0x4f8 result +0x88. Transform:
  0x1808a4550(inst+0x10, node, M) then 0x180bfb080(scale, M, rot): uniform scale = max |s| (x, y then z, `<=`),
  quaternion 0x180c01f50(rot), position rot row 3. Named transforms: 0x1813ae1d0(list) then 0x180864e30(node, 1,
  inst+0x10, list): the node's own +0x460 list (0x1813ae200), every parent's (0x1813ae480(…, 1)), then the instance
  path's nodes' (inline 7, then heap; 0x1813ae480(…, 0)). Configuration: 0x1808a4400(inst+0x10, M) then
  0x1809d2ba0(node, M, cfg). Parameters 0x1809d2ef0 = 0x180acfd50(node+0x5b0). Seed: node vf 0x618. Tint lane 3 =
  node+0xb8 (0x18085da30). Call: g_pSmartPropsSystem vf 0x88(env, def, xf, seed, params, named, cfg, typed, cfgOut,
  typed, inst+0x88 (locator / sizer records), inst+0xa0, inst+0xc0 output). Then 0x1813b3670(typed), and every
  0xd0 record at inst+0x90 gets 0x1813b4820(record, xf) (the 0x20-byte transform copied to record+0x70).
- 0x1809d2ba0(node, M, cfg): only when node+0x7c8 == node+0x620 (locator count matches): per locator i a 0x40 entry
  {name = 0x1800ccc40(+0x628 + 0x30·i), +0x30 = vf 0x10 of node+2000[i], +0x10 transform = 0x180c04380 of the
  locator's (0x1807570a0) +0xa0 / 0x180c01a00(+0xac) under M}, default 0x18251ced0.. otherwise.

### 3.3 Block reason 0x1809c9a60 [D] — `evaluation-block.ts`
0 when the node has no evaluation version (0x1813afda0); 2 when the handle's missing bit is set; 1 when locked;
3 when 0x1813afbc0 says the versions differ; else 0. 0x1813afbc0(node, def): definitionVersion differs → differ;
else the node's classes are walked against the definition's as two name-sorted lists (V_stricmp_fast; the
definition cursor advances past smaller names and stops at a larger one): a matched name with another version
differs.

### 3.4 The vf 0x88 call, scheduling and the browser port (2026-12-21) [D]
Port: `named-values.ts` (0x180864e30), `evaluation-env.ts`, `evaluate-instance.ts` (0x1809e9e40),
`smart-prop-instances.ts` (instance store + job vf1 / vf2), `smart-prop-update.ts` (dirty bits, scheduling).
- **Arguments of g_pSmartPropsSystem vf 0x88** (Win64, disassembly 0x1809ea017..0x1809ea098): rdx &env, r8 def,
  r9 &xf, [0x20] &tint (vf195 0x1809bd500 = +0x5a4, the `tintColor` attribute), [0x28] store+0x18 (parameter values
  by id), [0x30] named-value list, [0x38] shape transforms (0x1809d2ba0, 0x40 each), [0x40] store (configuration in;
  0x1800969c0 is identity), [0x48] +0x838 choice overrides (primary instance only, else 0), [0x50] store
  (configuration out), [0x58] inst+0x88 locators, [0x60] inst+0xa0 handles, [0x68] inst+0xc0 output. Runtime names:
  transform, tint, extras.idValues, extras.typedParameters, namedTransforms, configuration, choiceOverrides.
- **xf**: M = 0x1808a4550(path, node) = path matrix · vf 0xa0; 0x180bfb080(scale, M, N); q = 0x180c01f50(N);
  position = N's column 3. maxS = max(max(|sx|, |sy|), |sz|) is computed, then lane 3 is REPLACED by node+0xb8
  (scales.x, 0x18085da30) with insertps 0x30 at 0x1809ea05c. So the evaluation's scale is the node's scales x; maxS
  survives only in the locator post-pass.
- **After the call**: 0x1813b17e0 (thunk 0x1813b3670) re-indexes the configuration hash (no semantic change);
  0x1813aa910(output, invertXf(xf)) brings every part's +0x40 transform into node space (and deformers, 0x80 each,
  via 0x180c204a0); locator records' +0x70 = concatXf(invertXf(xf with maxS), rec.xf) (0x1813b4820).
- **Named values 0x180864e30**: entries {name, m_DataType int (default 1), KV}. Own list +0x460 copied
  (0x1813ae200); each parent (+0x198 chain) with 0x1813ae480(…, 1): add only if the name is absent (0x1813add90,
  case-insensitive); then the instance path's nodes with mode 0: 0x1813aeb50 replaces type+value of an existing name
  or appends. +0x460 is markupAttributes; loader 0x180856a50 → 0x1813ae350 reads `{ m_Attributes: [ { m_Name,
  m_DataType, m_Data } ] }`; m_DataType table 0x182207440: 0 INVALID, 1 STRING, 2 BOOL, 3 INTEGER, 4 FLOAT,
  5 VECTOR2, 6 VECTOR3, 7 VECTOR4, 8 COLOR, 9 ANGLES. `lib/vmap/markup.ts` reads and writes this form
  (vf245 0x1808568b0 / vf246 0x180856a50), so every type reaches the evaluation with its m_Data as is (closed
  2026-12-21; ENTITY_UI.md §6).
- **isEditorView** (env vf1 0x1809df680) = CommandLine() vf 0x20(0x9ab9ddf) cached: a command-line switch; a default
  launch answers false, and so does the browser.
- **Dirty bits +0x818** (all followed by `if +0x370 && MarkProceduralDirty 0x180867090 → vf 0x760 InvalidateRender
  (1 if +0x818 & 0xA else 2)`):
  - |2: OnTransformChanged vf16 0x1809bd160 (kinds 0 and 3), slot 87 0x1809bdac0, RefreshResources vf178
    0x1809bd010, SetTintColor vf196 0x1809bd510 (only when the value changes), slot 84 0x1809bcf10 (a child
    CMapSmartPropLocator removed → 0x1813b3cd0).
  - |1 and per-instance dirty: vf88 0x1809bcd90(instanceNode) (CMapInstance vf1 0x18098b570 calls it on its
    target's contents): every not-dirty instance whose path holds it (0x1808a49b0) → 0x1809e5c90 (+0x80 = 1).
  - resource listener vf1 0x1809bdeb0: own vsmart reload → |6; a vmdl reload → instances using the model
    (0x1809e49e0) dirty, |1.
  - MarkProceduralDirty: +0x37c set → true; else 0x1808873b0 adds the node to the doc's procedural list
    (+0x5d0 + 0x20·vf 0x330), +0x37c = 1. The browser queues the node and runs the jobs on the next frame, 8 ms of them a frame and the rest
    on the frames after, in queue order [browser]; a job put off shows its last parts where the node is now, and a
    save or Collapse Smart Props runs what is left first (`settleJobs`), so the document they read is the one
    Hammer's single update leaves.
- **Instance ctor 0x1809dea40**: +8 node, +0x10 path (0x1808a3ab0), +0x80 dirty = 1, +0x88 locators, +0xa0
  handles, +0xc0 output (0x1813aa140; parts +0x160 count / +0x168, 0xa0 each; models +0x178). +0x1e0/+0x1e8 render
  objects per part (0x1809e5410: model 0x1813ab690, cached by the model resource +0xd0/+0xd8). +0x250 trace env
  (0x1809ea2a0, §6.1). 0x1809e2800 = 0x1809e5410 + 0x1809ea2a0 (callers 0x1809bd280 slot 164, 0x1809c9ed3,
  0x1809ca610).
- **Browser write-back**: the job's node data (configuration, evaluation version) is written with
  `editNodes(null, …, unrecorded)` and the document's modified flag is left as it was: Hammer keeps the store inside
  the node and an evaluation is no user edit.

### 3.5 Drawing 0x1809e8810 [D]
Called from CMapSmartProp vf2 (vtable 0x181786150 slot 2, 0x1809bbfda) for the primary instance, between
0x18141e7d0 / 0x18141e6c0 (render context push / pop) with the selection flags 0x18085f5a0. Per part with a render
object: xf = {position from the path matrix N's column 3, scale = node+0xb8, q}; matrix 0x1813aa9d0(part, &xf,
deform, out): Mp = QuaternionMatrix(part q +0x50, pos +0x40) (0x180c04010), its 3×3 × part scale (+0x4c) when ≠ 1,
then 0x180bfc060 scales columns by the model scale (+0x60; m[0,4,8] × s0, m[1,5,9] × s1, m[2,6,10] × s2);
Mx = QuaternionMatrix(xf) with 3×3 × xf scale; out = ConcatMatrix 0x180bf88a0(Mx, Mp). A part with +0x98 == 1
takes the deformer path. The highlight test compares the part's element path prefix with 0x1809d2b80(node).
**Deformers in the draw [D, ported 2026-12-21: part-draw-matrix.ts, part-deform.ts]:** per part, deform mode
0x180ac2940 (+0x98) != 0 picks 0x1813ab0f0's own record (0x1809dc900 copy, 0x180c204a0 carried by the node's own
transform {+0xa0, 0x18085da30 scales x, 0x180c01a00(+0xac)}), else D = 0x1809dcac0(node) as it is, only when instance
+0x190 (output deformers) == 0. Mode 1: 0x1813aa9d0 → 0x180c1ed40(ev, deformer, identity) + 0x180c226a0(ev, out, M):
axes and lengths (z² + y²) + x², o' = def(o), d0 / d1 from def(o + â0 / â1) − o', w = d0 × d1, v = w × d0, columns
s0·d0, s1·v, s2·w, o'. Mode 2: 0x18141e7e0(ctx, deformer) and 0x1813aa9d0 without one (the model's vertices go
through the lattice). QuaternionMatrix 0x180c04010 and ConcatMatrix 0x180bf88a0 ported lane for lane (rows
((a.z·b2 + a.y·b1) + a.x·b0) + a & lane-3 mask). tools/re/smartprops/draw_part_emu.py: 300 cases (158 with a
lattice) bit for bit (part-draw-matrix.test.ts).
**Highlight [D]:** 0x1809d2b80(node) = node+0x758 (path A) when it has elements, else +0x790 (path B); a part whose
element path starts with it draws with flags 0x1d001cd8 (vf1 0x1809e8d30, desc local_1fc). Path A: set / cleared by
CSmartPropConfigurationHelper vf1 0x1802bd760 (the hovered configuration entry, 0x1809d6160 / 0x1809c9e20). Path B:
CMapSmartProp vf154 (0x4d0, CToolSelection::OnMouseMove's hover call, SELECTION.md §2.6) = the hovered part's path
(0x1809e2820(hit +0x38 render object, hit +0x40 index)); vf181 0x1809bc990(0) clears it.
- **vf154 0x1809bc660(on, hits)** [D]: with `on`, the node selected (+0x1f0) and the first hit's render object one of
  this node's instances, path = 0x1809e2820(instance, part): among the instance's configuration handles (+0xa0, 0x70
  each, `configHandles`) the longest path (strictly longer than the best so far, starting from 0, so the first of equal
  lengths) that is a prefix of the part's element path; no such handle → empty. Otherwise empty. Stored at +0x790 and
  vf 0x760(1) (redraw) only when it changed. vf155 is `ret 0` (0x180070df0).
- **CToolSelection** [D]: vf44 0x1803a0270 per mouse move (first hit's node: vf154(1, hits), vf155(op); the node
  hovered before (+0x438) when it is no longer the first hit: vf154(0, 0), vf155(0)); vf23 0x18039b470 (Clear, from
  CBaseTool::DeactivateCommon) does the same to +0x438 and resets it. No other function writes +0x438.
- **What 0x1d001cd8 does** [D]: the draw description's +0xc is passed to CModelInstance 0x1814379f0 → 0x181437b00,
  which, when it is non-zero, adds the scene object to that layer (g_pSceneSystem vf 0x450(object)). It is the
  HighlightStencil layer token (INSTANCES_OVERLAYS.md §5): the highlighted parts draw into stencil 7 with no depth test
  and get the HighlightOverlayLayer tint (64,255,64) at 46.
**Colour, material override and tint sets [D, ported 2026-12-21]:**
- vf1 0x1809e8d30's colour: part tint +0x6c, each channel × the render context's path record +0x80 → +8 colour
  ((a·b + 127) / 255, also the alpha byte), then alpha = part alpha +0x6f × node alpha (0x1809d3030) / 255 → the
  description's colour pointer (+0x10). Port: `part-look.ts` (`pathTint` from `instance-copies.ts`, prop `pathTint` of
  a smart prop copy).
- The description's render context (+0x40, CSmartPropModelRenderContext vtable 0x18178e298): vf0 0x1809e3aa0 →
  CSmartPropResourceModel vf14 0x1809e2c90 (per draw: the part's material group `materialGroup` by MurmurHash2
  0x31415926 through the model's groups 0x1810ab340 / 0x1810ab5d0, then the override set +0x8c (0x1813ab290 →
  output +0xe8, 0x28 each) entry for the material, 0x1813ab2c0 / 0x1813ab3c0: the model-list index whose resource
  handle (+0xd0 / +0xd8) is the material's, its replacement loaded through g_pResourceSystem vf 0x278); vf2 0x1809e31b0
  → vf15 0x1809e31d0 (0x1813aaeb0: the tint set +0x90 → output +0x100, 0x20 each, colour for the material's model
  index, then 0x180bfdbe0 to linear; none → (1, 1, 1), false); vf1 0x1809df700 applies the +0x18 / +0x20 overrides
  (0x1809cdba0's per-node entry). CModelInstance 0x18142ee80 runs them per draw of each mesh instance: changed
  materials → mesh vf 0x8; any tint → mesh vf 0x28 with every draw's tint ((1, 1, 1) where none).
- meshsystem CMeshInstance_Imp (vtable 0x1801547a0) vf 0x28 0x180007e00 writes the float3s into each draw record +4
  (0x120 each: m_vTintColor, m_flAlpha at +0x10). scenesystem's scene object descriptors' slot 4 (CSceneObjectDesc
  0x180078170, CAnimatableSceneObjectDesc 0x18007d7c0) build the draw colour: object RGB +0x94 to linear
  (0x18049ca70) × the draw tint, alpha = the render context's +0x38 × the draw's +0x10 (object +0x74 only when
  DAT_180922568, written once in 0x1800e2d30), packed by 0x18049c8d0 (clamp, to sRGB, ×255, clamp, cvtss2si). A tint of
  1 gives every byte back (all 256 checked).
- Port: thumbsrv `ModelExport.cs` exports a draw's `tint` (m_vTintColor when not 1); `lib/mathlib/draw-color.ts`;
  `models/draw-materials.ts` (vf14's override step, vf 0x28's replace-all rule); `smart-props/part-materials.ts`
  (the sets by resource name, interned); EditorModel's per-draw `cs2Tint` and looks. The draw alpha path (+0x38, the
  view's fade) is the existing renderamt handling, unchanged here.
**Saved vertex paint, elementVertexData (+0x638 / +0x7f8, render context +0x18 / +0x20) [D, ported 2026-12-21]:**
- vf246 0x1809bea10 reads `elementVertexData` into +0x638: per element path (ints by the switch at 0x1809bed39, six
  inline), one 0xf8 record per model (`modelName`, matched by resource; a repeat reads into the same record) with
  `vertexData` (0x180ba4640 → `m_Streams`, 0x180ba3e30 / 0x180ba4740: `m_Name`, `m_nMeshIndex` and `m_nDrawCall` by
  0x1802163a0, `m_Data` float4 rows by 0x180ba3fb0 / 0x1813efeb0(row, 4)). vf245 0x1809be070 writes it back; +0x6dc
  only skips paths and models whose runtime entry is gone (0x1809bfbe0) when set.
- 0x1809d96c0 (from SetSmartPropFilename 0x1809d64a0, 0x1809bb580, 0x1809d63d0, 0x1809c9e50) drops runtime entries
  (+0x7f8) whose model has no saved record, then for every saved .vmdl record (extension test 0x18139e8c0, resource
  loaded) makes one CModelOverrideData per material group of the model ("" for group 0, 0x1810ab590 for the rest)
  and uploads each stream (CModelOverrideData::UpdateVertexBuffer 0x180b6b770: rows × 16 bytes,
  "AdditionalVertexData", input layout from the stream name 0x180d3d6f0).
- The draw (vf1 0x1809e8d30 at 0x1809e97ab) puts two sources in the render context: +0x18 the instance's +0x210 entry
  for the part's path when its model matches (written only by CSmartPropResourceModel vf7 0x1809df850: baked
  "PerVertexLighting", the lighting bake; empty without one) and +0x20 0x1809cdba0 (node +0x7f8 by the part's path,
  model resource and `materialGroup` 0x1813ab250, else the "" entry). Context vf1 0x1809df700 → 0x180b6a0c0:
  0x180b69f00 lists the streams, 0x180b6a410 hands each mesh instance the streams of its draws (mesh index, draw index
  in the mesh) through mesh vf 0x48. The paint tool addresses the same pair through the model (0x1807edf30 →
  0x181433f70: model mesh list, the mesh's draws, rows = the draw's vertex count).
- Port: `lib/vmap/element-vertex-data.ts` (reader, lookup), `features/models/extra-streams.ts` (match, own geometry,
  binding to the program input whose semantic (material `inputSignature`, `inputSemantics` in cs2-material.ts) is the
  stream name), part-look `streams`, EditorModel (CS2 draws). The browser has no lighting bake, so +0x18 stays empty
  as in Hammer before a bake. Note: on cache_zoo (86 props with paint, streams VertexPaintBlendParams /
  VertexPaintTintColor) every painted material uses the vfx expression MatrixColorTint2 (ported on this
  branch, lib/vfx/color-matrix.ts); this install has no
  compiled or source .vsmart for cache_zoo's definitions, so its smart props do not evaluate here.

- **Port** (`smart-props/sp-hover.ts`, `selection-tool/object-hover.ts` / `node-hover.ts`, `instances/overlay-layers.ts`
  `highlight` + `highlightObject`, `models/selection-outline.ts`): the parts carry their index (`userData.spPart`,
  `part-hit.ts`), view hits report it, and the overlay pass puts only the highlighted parts of a highlighted node (and
  its copies) into the highlight stencil. Path A (the configuration helper's hover) belongs to the helper port (§8.2).
  Browser-only: the trace runs only while the selection holds a class with a vf154 or a node is hovered (every other
  node's vf154 is empty).

### 3.6 Bounds [D]

- 0x1809d6620 (vf166 0x1809bccd0, and 0x1809c9e50 after every job): +0x6a8 = the point 0 widened by every instance's box; +0x6c0 = the
  point 0 widened by the primary instance's box and +0x6d8 = the node's scales x, these two only while 0x180861950 == 0
  (outside the transform scope); then 0x1808670d0 marks the node's and its parents' bounds dirty.
- An instance's box 0x1809e00a0: per part the point 0 and the model instance's bounds (vf2 0x1809e0750 → 0x181432780:
  +0x18 / +0x24) through 0x1813aa9d0 with {position 0, scale = the node's, rotation identity}. A part with a deformer
  (its own 0x1813ab0f0 carried by the path's transform, else GetActiveDeformer when the output has none): mode 1 the
  rigid matrix with the path's matrix as the evaluator's object matrix, mode 2 the box's 12 edges, 16 points each
  (0x180c27ea0), through the lattice (0x180c1f750). The same pass keeps the world box in instance +0x68.
- vf188 0x1809bc9c0: local box = +0x6c0 · (scales x / +0x6d8; 0 when +0x6d8 <= FLT_EPSILON), world box = that through
  vf a0. vf189 0x1809bcad0: +0x6a8 through vf a0 into +0x11c (the culling box; the browser culls the parts themselves).
- The node bounds update 0x18085eb20 leaves out children whose vf92 is false: CMapSmartPropLocator, CMapPhysicsPin,
  CMapPrefabVariableLocator, CMapGameDataNodeLocator, CMapNavLinkLocator, CMapChoreoAnchorLocator.
- Box select (0x18015e160): vf45 is false for a smart prop, so its oriented local box is tested, not its children.
- Port: `features/smart-props/smart-prop-bounds.ts`, `features/helpers/class-bounds.ts` (status bar, bounds box, scale
  snapping, nudge, box select, Trace Down, paste, deformers, cordons).

- **The box of a selected smart prop** (vf2 0x1809bc061) [D]: with ShowSelectionBounds (0x1824c96cd), each valid instance
  (0x1809e49a0, 0x1809d3040) draws its box in 0xfffad78c. Port: `hooks/use-selection-box.ts`.

### 3.7 Smart props in prefab maps [D]
A CMapPrefab's map is loaded into the document as nodes of its own under a CMapWorld (LoadTargetMap), so a smart prop
in it is a node like any other: its own store (what the file holds, then what its evaluations leave), +0x818 bits,
queue entry, instances (its paths, 0x180861040, go through the prefab) and, with constrainToPrefab, a trace of the
prefab's world. A moved prefab marks each of them through vf88 (§3.8), so all evaluate again.
Port: `prefab-smart-props.ts` (the attached nodes over the document's index, with ids that stay: `tree-ids.ts`; what an
evaluation left on a copy: `copy-state.ts`), rebuilt when a prefab or a prefab map changes; `hooks/use-draw-instance.ts`
draws the instance of a copy's path; `instances/prefab-content.ts` hands an opened prefab what was evaluated.

### 3.8 Visibility and instance notifications [D]
- An instance is evaluated only while valid: 0x1809e4a80 = node +0x370 and +0x370 of every node of its path. Bits set on a
  hidden prop stay; vf193 0x1809bd0e0 (the node's own +0x370 changed) queues it when it is shown.
- A CMapInstance passes its changes to what its target holds: its job vf1 0x18098b570 calls vf88 (transform or edit;
  smart prop 0x1809bcd90: the instances whose path holds it dirty, |1), its vf193 0x18098b620 calls vf89 (visibility;
  smart prop 0x1809bce60: |1, no instance dirty), and vf89 0x18098b6c0 of a nested instance goes on into its own target.
  The base vf88 0x180850c80 only tells the helpers: an instance inside a target does not forward it.
- vf165 (CMapInstance 0x18098cbb0 → smart prop 0x1809bcd40 → 0x1809d7190) brings the instance list up to date with no bit
  and no queue entry; vf69 (added to a world, 0x1809bcb20; CMapInstance 0x18098c050 → SetTarget 0x18098fc40 /
  0x18098fea0) does it for nodes that join. An instance that appears is dirty from its constructor.
- A loaded or reloaded definition (0x1809d47f0, 0x1809da440) rebuilds the parameters whether the prop is shown or not.
- Transform scope (0x180850af0 / 0x180850bc0, node +0x3c8): a drag evaluates each tick, but the locators and the
  primary's box wait for its end.
- Port: `instance-notify.ts`, `smart-prop-visibility.ts`, `tree-shown.ts`, `viewport/transform-scope.ts`.

## 4. Parameters

### 4.1 InitializeParameter 0x1809d33a0 [D] — `parameter-init.ts`
Value type −1, edit kind 0; id, name, display name, default copied; choices cleared; metadata "editor" = "".
- kind 0: value type = table 0x18178c868[type] = {−1, 11, 0, 1, 3, 5, 4, 6, 9, 7} (data types 1 string, 2 bool,
  3 int, 4 float, 5–7 two to four floats, 8 three ints (vsmart COLOR), 9 three floats). int: min/max/step by GetInt
  0x180097eb0 into +0x48/+0x4c/+0x54, slider (edit kind 1) when (float)max > the float field +0x58 (still 0). float:
  GetFloat 0x180097f60 into +0x58/+0x5c/+0x64, slider when max > min.
- kind 4: string, edit 3, choice i = {values[i], captions[i] or values[i] when empty}.
- kind 1 (CSmartPropVariable_MaterialGroup): string, edit 3; the model +0x60 loaded ('vmdl'), one choice per material
  group (0x18101c8d0 count, 0x1810ab590 = name of the 0x20-byte entry at CModel +0x118): group 0 {"", name or
  "default"}, group i {n, n} with n = name or "Unnamed Group %i"; no choices → one {"", "default"}.
- kind 5: string, editor "SurfacePropPicker()". kind 2 / 3: string, edit 9, subtype "vmdl" / "vmat", editor
  "AssetBrowse( vmdl )" / "AssetBrowse( vmat )".
- Then "allow_linking" = true, "suppress_expr" / "readonly_expr" when non-empty.

### 4.2 Store sync 0x1813b40c0 → 0x1813b40d0 [D] — `parameter-sync.ts`
Per descriptor, 0x1813b1a70 finds the entry: by id when its name stricmp-equals the descriptor's name or display
name; else the first entry whose name matches either; else the id's entry when its basic type is the descriptor's
(kind ≠ 0 string; kind 0: 1 string, 2 bool, 3 int, 4 double, 5–9 array). None: a new entry {id, name, default}.
Found (among the old entries): id and name updated; a value of another basic type becomes the default, unless
0x1813eb210 lets it convert (scalars; arrays only in their packed form, subtypes 0x48–0xc8, with a header count
(bits 34..38, where 0x1813e6550 stores it) below 5; the DM reader 0x180b72f00 makes packed arrays for int arrays
below 0x1f items, float arrays below 0x20 and every vector item, through 0x1813f88d0 / 0x1813f84a0): its text (0x1813edba0)
parsed into the default's type (0x1813f5420 flags 0x5a), the default again on a parse error. Old entries no
descriptor matched are removed. Added / removed / new id → 0x1813b3400.

### 4.3 Get / Set — `parameter-value.ts`, `parameter-store.ts`
vf1 0x1809c63a0: the stored value by id (0x1813b1dd0) else the default, then by value type: 0 0x1813ee420
(bool; a string through V_StringToBool; else GetInt64 ≠ 0), 1/2 0x1813ee930 (%llu for uint64, else GetInt64 %lld),
3 0x1813ee700 (GetFloat %g), 4/7 three floats, 5 two, 6 four (0x1813ee540: GetFloat %g joined by " ", "0" past the
array), 9 three ints, 10 four (0x1813ee750), 11 the string.
vf0 0x1809c65d0 parses by value type: 0 0x1813f83f0 (V_StringToBool default false), 1/2 0x1813f8b50 ("" and "+" 0,
'-' V_StringToInt64, else V_StringToUint64 kept int64 below 2^63), 3 0x1813f87d0 (nan / inf / +inf / -inf, else
V_StringToFloat64), arrays 0x1813f84d0 / 0x1813f8900 (exactly n elements; pieces of CSplitString " ", missing ones
0), 11 the string. 0x1813b4050 replaces the entry with that id when 0x1813f3850 says the value differs (no entry: no
change); a change sets +0x818 |= 2 and, for a node in the document that MarkProceduralDirty 0x180867090 accepts,
InvalidateRender vf 0x760 (1 when +0x818 & 0xA, else 2).

### 4.4 Rows — `parameter-rows.ts`
Browser plumbing: one FGD-style row per parameter in group "Parameters", typed so the entity property editor picks
the same widget kind (checkbox, slider for ranged int/float, vector edit, colour, choices, text).
Wired: `smart-prop-properties.ts` + `components/SmartPropProperties.tsx` (in PropertyTree after the embedded rows),
shown when every selected node is a CMapSmartProp naming the same definition and it has loaded; values read through
the store synced with the descriptors (0x1813b40c0), edits through vf0 → 0x1813b4050 in one "Change: <display>" group
on every selected prop; material-group rows list the model's groups once the model has loaded.

### 4.5 Attribute expressions (suppress_expr / readonly_expr) [D, 2026-12-22] — `lib/smartprops/expr/attr-expr*.ts`
- GetPropertyInfo 0x18149db70 evaluates a row's `suppress_expr` (true: the row is not built) and `readonly_expr`
  (true: read-only) with 0x1814fa320(expr, ctx, default 0, row) → 0x1814f9f00: parse with 0x1815fb8c0 (the parser is
  smartprops' — lexer DFAs, 53 token names and 56 follow sets byte-identical, so `parse-expr.ts` is Hammer's parser),
  resolve each symbol (0x1814fa590), evaluate the root through 0x1815fc8b0 / 0x1815fcc80; any error gives the default.
- Values (attr-expr-value.ts): null / bool / int64 / double / string; == 0x1815fc3a0 (strings by bytes, "" == int 0,
  else both as doubles, a failed cast falls back to same type and value); + with a string joins the texts; int ÷ int
  stays int; an int modulo by 0 or INT64_MIN % −1 crashes Hammer (not ported: an error, so the default).
- Resolver 0x1814fa590 (`features/smart-props/smart-prop-attr-expr.ts`): the node's attributes in enumeration order —
  CMapNode embedded (origin, angles, scales, uniformScale, transformPin, customVisGroup, randomSeed), AddToolAttrs
  (smartPropFilename, rendercolor, evaluationLocked, constrainToPrefab, shapeReferences, alpha … renderWithDynamic),
  then the parameters — compared with V_stricmp_fast, first match; the value text (vf1 GetValueString) typed by
  0x1814fa770 (bool word, number, quoted string, else string); transformPin / shapeReferences have no value (null).
  Unresolved: the row lookup (row vf0 0x1800160d0 → 0x180039210) reaches the domain, which answers only "mod"
  (CToolAttrPropertyDomain vf29 0x1814a0ee0 → engine2 0x18018d990: the gameinfo directory, "csgo"); anything else
  reads as its own name (a string).

### 4.6 Object Properties rows [D, 2026-12-22] — `smart-prop-attrs.ts`, `components/SmartPropAttrs.tsx`
- AddToolAttrs 0x1809ce390's 23 rows with groups (Render Properties, Lighting, Build Settings), help, choices, sliders
  (alpha 0..255, boost 0..8) and sort priority (File, tint, Lock, Constrain and "+Parameters" 0; Input Shapes −1;
  the rest −2). Value texts per type (bool "1"/"0", int "%d", float "%g", Color "%d %d %d %d"); setters parse with
  V_StringToBool(0x42) / V_StringToInt32(2) / V_StringToFloat64(2) / V_StringToColor(2); Cast Shadows is a byte.
- Fade Start Distance is editable only while Cull Distance > 0 (0x1809d4620); readonly_expr "evaluationLocked ==
  true" (Constrain To Prefab) and "emissiveLightingEnabled == false" (Emissive Boost). A parameter row is editable
  only at block reason 0 (CMapSmartPropParameter vf16 0x1809d45d0).
- Collision Property Override: CollisionPropertyPicker (CQAttributeEditor_CollisionProperty 0x181499a50): an empty
  item plus scripts/collision_properties.txt's names (tooltip = description), sorted case-sensitively.
- Input Shapes (shapeReferences): suppressed while empty, auto-expanded, element rows labelled by referenceName only
  when every selected node's count agrees (0x18001f4a0); "Target Node" (CMapNodeReference targetNodeID,
  HammerObjectPicker): get 0x180b6f450 = the resolved target's id or 0; set 0x180b70850 binds a node whose vf118
  is true (the base returns vf51; a smart prop's locator has its own, true), else clears the reference.
- Load / save: every scalar attribute is kept in the node's props (`lib/vmap/smart-prop-props.ts`) and written when it
  differs from the element; constrainToPrefab re-evaluates (0x1809d5ea0, +0x818 |= 2).

### 4.7 Material seam [D, 2026-12-22] — `evaluation-material.ts`
- SurfaceProperties / MaterialAttributes read the hit material through IMaterial2 vf 0x60 / vf 0x50 (materialsystem2
  0x18000bd80 / 0x18000bb80): the material's own m_stringAttributes / m_intAttributes by key hash, the ints written over
  by the shader's attributes (0x18000e690; data/shader_attributes.json, every Bool / Int attribute of every CS2 pixel program). No CS2 shader
  declares a string attribute a filter could ask for. A material not loaded yet answers null (as an unloaded binding)
  and the prop evaluates again when it arrives [browser].

## 5. Commands
- ReplaceSelectedWithSmartProp 0x1803a60f0 [D]: per selected object a new CMapSmartProp (factory 0x1809d3130 /
  0x18099cf80 with the object's document type +0x58), origin (+0xa0) and angles (+0xac) copied, added under the
  object's parent (0x1808794d0), creation recorded (0x18086e270: only while the undo history records; it opens no
  record of its own), the object deleted (0x180880d70); the new nodes selected (vf 0x38, replace). No file is set.
  Undo: the command opens no group. The two records (added 0x18152aee0, deleted 0x18152acf0) go into the newest group of the
  history (list +0x08 / +0x10, a closed one too); only an empty history gets a group for them, without a name. So one undo
  takes back the replace and the edit before it, and the redo list stays (corrected 2026-12-24). Port `features/smart-props/replace-with-smart-prop.ts`.
- ConvertObjectsToSmartProp 0x18013cb10: behind feature mask 2 (Generic Internal only, 0x1808480a0): not in CS2.
- BakeSelectedSmartProps 0x1803a6410 [D]: the selected smart props (0x1803ab9e0); UndoRecordStateWithDesc "Collapse
  smart prop"; selection cleared (0x1808a2f10(set, 0, 1, 0)); per prop 0x1809c6d10: a new group node (factory
  0x1809ece10) with the prop's origin / angles (vf 0x350), 0x1809ed090(group, 0) when the primary instance's +400 is
  set, and the instance's generated objects (0x1809e1100) as its children (vf 0x1c8); the group joins the prop's
  parent (0x1808794d0), its creation is recorded (0x18086e270(…, 1): with children), the prop deleted; the groups
  selected (0x1808a3060(set, list, 1, 1)). Port (2026-12-22) `features/smart-props/bake-collapse.ts`,
  `bake-descs.ts`; the whole command is one undo record "Collapse smart prop".
  - 0x1809e1100(instance, list) [D]: the descriptions (0x1809e6be0, below); per output deformer a plain CMapDeformer
    (factory 0x1809dd030) set by 0x1809dd980: the record copied (0x1809dc900) and carried by the instance xf
    (0x180c204a0), the node origin / angles from it (0x180a1f9e0 → 0x180a21290: SetOrigin 0x1809eb1a0, CMapPoint::vf18
    0x1809eb1c0; no OnTransformChanged), then SetSize 0x1809ddb50(size · scale lane): only when it differs from node
    +0x4a0 (constructor 0x1809dc226: 0), Resize 0x180c286f0 (points and handles scaled new / old per axis, old ≤ 0 →
    1) and the lattice transform = the node frame (0x180c28610). Per description an entity (Folded_CMapEntity::vf121)
    set by 0x18089b0a0: SetClass vf 0x860, origin vf 0x88, angles vf 0x90, scales vf 0x98 (CMapEntity::vf19
    0x180895b20: a SolidClass keeps scales 1), the keyvalue table as text (0x1813edba0: "%lld", "%g", "true" /
    "false"), then the part's `materialGroup` into the class's first materialgroup variable; its vertex paint through
    0x1807e25f0; the entity becomes the child of the deformer its part names (+0x94), else joins the list. AddChild
    (CMapNode 0x18084f650, CMapGroup vf57 0x1809eba50) only reparents: the transforms stay as made.
  - 0x1809e6be0 (descriptions) [D]: parts with a model name and a 'vmdl' resource; classname = entityKeys.classname
    or "prop_static"; the render keys only when the class is missing or its metadata has `static_prop`: rendercolor,
    renderamt, fademindist / fademaxdist (cullDistance > 0), lightingorigin, disableshadows (castShadows ? node
    disableShadows : 1), bakelighting, lightmapscalebias, bakelightdoublesided, emissive, emissive_lighting_boost,
    emissive_mode (+0x684: only the constructor and the copy write it, so always 0), solid (≥ 0), collision_override,
    surface_property_override, visoccluder, rendertocubemaps, disableinlowquality, baketoworld, disablemerging,
    renderwithdynamic, lodlevel, clutterinstance, clutterFadeStartSize / EndSize, disableDynamicDeformable. The part
    transform is 0x1813aace0 (shared with the nav gather), the deformer the part's own (carried) or, when the output
    has none, the active deformer's raw lattice (0x1809dcac0, not carried); rigid only for mode 1.
  - Vertex paint (0x1809e6640 → 0x180ba43c0 → 0x1807e25f0) [D]: the node's saved streams for the part's path and model
    (then the instance's baked lighting, none in the browser), grouped by (mesh, draw) in first-seen order; on the
    entity a CDmExtraVertexData `extra_vertex_data` with one CDmExtraVertexStream per (mesh, draw) and a DmeVertexData
    field per stream (VertexPaintDetailWeight a float array of x, others vector4 arrays; indices 0 .. n − 1)
    (`lib/vmap/extra-vertex-data.ts`; the node field `extraVertexData`, written into the new element on save).
  - The plain CMapDeformer's lattice travels in nodeData `deformer` (vf245 0x1809db950 / vf246 0x1809dbaf0, only
    when vf 0x7f0 is true: the plain class alone); the writer's `n_bFlipFaces` is read back as `m_bFlipFaces`, so a
    loaded lattice is never flipped (`lib/vmap/deformer-base.ts`). It draws through the Simple / Path draw (vf2
    0x1809daf10, shared) and deforms through `deformerLatticeOf`; a transform setter resets its lattice transform to
    the node frame (vf16 0x1809db660), so a moved one saves that frame.
  - Entity draw [D]: CModelHelper::vf63 0x1807ee560 (helper attached to its entity; no gate on the helper's
    `extra_vertex_data` argument) → 0x1807eaa90 → per field 0x1807e2d40: VertexPaintDetailWeight is not uploaded, a
    vector3 / vector4 field is (through its indices, 0x1815d3420) into the helper's CModelOverrideData for the draw its
    indices name; fewer rows than the draw's vertex count (+0x28) → ignored with "The stored paint is stale". Port:
    `entityStreams` / `drawStreams` (features/models/extra-streams.ts), the load reads the attribute with peek /
    peekRows (cache_zoo: 99 painted entities, 39 ms with the scan), a loaded element keeps its attribute on save.

### 5.1 Locators (CMapSmartPropLocator), 2026-12-22 [D, ported]
**Port:** `lib/smartprops/locator-key.ts`, `locator-config.ts`; `features/smart-props/locator-sync.ts` (children after the
job, the edit follower), `locator-helpers.ts` (vf250's helper by kind), `SmartPropLocatorBody` (the axis model),
`SmartPropLocatorLayer` (edit box and rotator per view), `SmartPropLocatorAttrs` and `entities/transform-rows.ts` (rows),
`transform-caps.ts` (vf144), `selectable-nodes.ts lassoSelects` (vf44), `config/map-node-classes.ts NOT_DELETABLE` (vf46).
The rotator helper is HELPERS_LIGHTS.md §2.12.
CMapSmartPropLocator : CMapProceduralLocator (factory 0x180ba5180, 0x540 bytes, ctor vtable 0x1817f7880 in 20261112;
vf46 / vf47 false (not user-transformable / deletable as a node), vf48 IsProceduralLocator true, vf50 true, vf51
false). Fields: +0x4a8 the key (element path + name, 0x180ba83b0; 0x180ba8fc0 copies it from a record, 0x180ba6b50),
+0x51c angle, +0x528 min, +0x534 max (vec3), set by 0x180ba8b50 (min), 0x180ba89c0 (max), 0x180ba8860 (angle),
0x180ba86f0 (display scale), 0x180ba85a0 (colour), 0x180ba8e50 / 0x180ba8ce0 (limit min / max), 0x180ba9140 (kind,
flags, snap).
- Sync 0x1809d8500(node, noCreate) (from the job): +0x6dd = 1 while it runs; the records of the primary instance
  (+0x88, 0x1809c4db0) then of every other instance; with a world: the existing CMapSmartPropLocator children hashed by
  key (0x1813afcc0 / 0x1813afa40); node xf = vf 0xa0 decomposed (0x180bfb080, quaternion 0x180c01f50); per record:
  the child of its key, else (noCreate false) a new one (0x18099cf80 with the node's document type, key from the
  record). Then entry = 0x1813b1990(store, key) (find only: config entry by path 0x1813b17f0, then the delta by
  stricmp name; 0 when missing); min / max = 0x1813b45e0(record, entry): initial (+0x90 / +0x9c) + entry delta (+0x30 /
  +0x3c), then **per axis** i, when limitMin[i] < limitMax[i] (+0xb8 / +0xc4), min[i] and max[i] each clamped to
  [limitMin[i], limitMax[i]] (corrected 2026-12-22: not the x lane only), then both times the record transform's scale
  lane (+0x7c);
  angle 0x1813b4800 (initial + entry angle); display scale +0xac, colour +0xb0, limits +0xb8 / +0xc4, kind +0x60,
  flags +0x64, snap +0xb4. A new one: referenceID from entry +0x50 (0x18086bee0), added under the node
  (0x1808794d0), entry +0x50 = its referenceID (0x1808652e0). Transform: 0x1813b4760(record, entry) = record +0x70
  concatenated (0x180c04380) with the entry's delta masked by the flags (no 2: position 0; no 4: identity rotation; no
  8: scale 1), then under the node xf, into origin / angles (0x180a21200). Children left unmatched are deleted
  (0x18088efb0).
- Drag write-back: CMapSmartProp vf100 0x1809bcec0 (a CMapSmartPropLocator child changed) → 0x1809d9370: skipped
  while syncing (+0x6dd) or while 0x180861950() ≠ 0; the primary instance's record of the key (0x1809e29b0) and the
  store entry (0x1813b1990): delta transform = record⁻¹ · node⁻¹ · locator (0x180c045f0 / 0x180c04380, locator xf from
  its origin, AngleQuaternion of its angles, scale lane 0x18085da30), through 0x1813b4580, into entry +0x10; delta
  min / max = locator min / max ÷ record scale − record initial; delta angle = locator angle − record initial angle;
  then dirty |2 (0x1809d4650).
- CMapSmartProp vf84 0x1809bcf10 (a child removed, not while syncing): a CMapSmartPropLocator's stored change goes
  (0x1813b3cd0(entry, name)), dirty |2.
- Node slots (20261112 vtable 0x1817f7880; DOCUMENT.md names corrected): +0x508 kind, +0x50c flags, +0x514 display
  scale (ctor 1.0), +0x518 snap angle, +0x51c value (angle), +0x528 / +0x534 extents min / max; vf44 CanLassoSelect =
  kind == 1; vf50 (listed in the outliner) true, vf51 (saved as a child) false; vf92 false; vf109 = (flags & 0xe)
  == 0; vf110 / vf111 / vf112 = !(flags & 2) / !(flags & 4) / !(flags & 8) (translation / rotation / scale locked;
  read ONLY by the Object Properties hide callbacks Origin 0x18086ca00 / Angles 0x18086c910 / Scale 0x18086ca40, each
  hidden = vf109 || vfX — the gizmos do not restrict); vf118 IsClickSelectable true; vf179 1; vf180(mode 0) → parent CMapSmartProp 0x1809c9d60(prop,
  locator); vf187 "Locator"; vf254 (CMapLocator vf 0x7f0, the model) only with flags & 1 (else none), CMapLocator's
  axis_helper_thick; vf255 (scale vf 0x7f8) = display scale on all three axes.
- Draw (d0 interface slot 2 0x180ba5e90): nothing when the parent is a CMapSmartProp that is selected (+0x1f0,
  0x180866d90) and +0x380 == 0 (0x180864bf0: not drawn as selected by the active tool, INSTANCES_OVERLAYS.md);
  otherwise CMapLocator::vf2 (LOCATOR_TOOL.md §8: the model, scale vf 0x7f8, white).
- Embedded properties (0x180ba6d10, "hammer_embedded_properties"): extentsMin "Minimum" (setter 0x180ba8b50) and
  extentsMax "Maximum" (0x180ba89c0), hidden unless flags & 0x3f0 (0x180ba91b0); editValue "Value" (0x180ba8860),
  hidden unless flags & 0x400 (0x180ba91a0); displayScale (0x180ba86f0), displayColor (0x180ba85a0), snapangle
  (0x180ba8fd0), limitMin (0x180a80f20 …), limitMax. The setters record undo and send the attribute-change event
  (0x180861000, 0x18140cee0 with 0x1f736449) when the value changes; 0x180ba9140 sets kind / flags / snap and
  re-applies (0x180b66f80, 0x180868520).
- Records hash (0x1809c4db0, CUtlHashtable minSize 0x20, first wins; `lib/navgen/remesh/utl-hashtable.ts` is the
  same template): the slot order decides the creation order of new children. Key hash 0x1813afcc0: name FNV-1a with
  ASCII lowercase (h = 0x811c9dc5; h = (lower(b) ^ h)·0x1000193), lo = (h << 17 ^ h) + (h >> 21); p = path hash
  0x180946480; k64 = ((p << 32) | lo) ^ (p >> 1); k *= 0xff51afd7ed558ccd; k = (k >> 33 ^ k)·0xc4ceb9fe1a85ec53;
  result u32(k >> 33) ^ u32(k). Path hash 0x180946480: the path is a small vector (6 ints inline: count +0, data +4;
  the rest on the heap: count +0x20, pointer +0x28); MurmurHash2 (m 0x5bd1e995) over the heap ints with seed
  0x3501a674 (heap count 0 → 0x3501a674 unmixed), then MurmurHash2 over the inline ints seeded with that (final mix
  runs even for length 0). Equality 0x1813afa40: same total length, same ints, V_stricmp_fast names.
- Sync caller: only 0x1809c9e50 (after the job), noCreate = 0x180861950(prop) ≠ 0 (node +0x3c8, the BeginScope
  transform scope: no new children during a gesture). Afterwards 0x1809d96c0 and 0x1809d6620. A null entry for a new
  locator would crash in 0x18086bee0 (entry +0x50): avoided, not ported (memory "Hammer crashes").
- Transform detail: nodeBase = {translation of vf 0xa0 (slot 20), maxS = max |s|, q 0x180c01f50}; set through
  0x180a21200 → 0x180a21290(node, origin, angles, scales), writing only the parts that differ (SetOrigin 0x1809eb1a0,
  CMapPoint::vf18 0x1809eb1c0, 0x1809eb260); vf147 (+0x4a0) = 1, so scales = (s, s, s).
- Class: ctor +0x514 = 1.0, +0x508 / +0x50c / +0x51c / +0x528 / +0x534 = 0; OnConstruction vf10 0x180ba5450 registers
  only the CMapTransform (0x180b1d220), CMapPoint (0x1809eb730) and CMapNode (0x180867800) attributes, then +0x4a0 = 1.
  **The node is not saved** (corrected 2026-12-23): vf51 is false and CMapSmartProp has no vf125 of its own, so the PreSave
  0x180851dd0 leaves it out of the children and 0x180b74770 out of the visibility rows; the first sync after a load makes it
  again with the stored entry's referenceID (+0x50). One from a file written another way has an empty key (the fields are no
  registered attributes) and the first sync deletes it. Port: `lib/vmap/saved-children.ts`. CopyFrom vf123
  0x180ba55b0 copies the key and all locator fields (clone / undo). The removal 0x1813b3cd0 swap-removes the delta
  (the last item moves into its place). No shipped CS2 content contains CMapSmartPropLocator.
- +0x380 resolved [D]: written only by CObjectSelectionSet vf82, which CBaseSelectionTool vf21 (Activate) / vf23
  (Deactivate) and CToolSelection's mode change 0x1803a9740 call with 1 / 0 on the tool's current set (the face
  tool's +0x4e0 set is a face set). So +0x380 ⇔ selected && activeTool === 0 (CToolSelection) && selectionMode ≤ 2.
  This also corrects `features/helpers/helper-classes.ts` (its VF48 note "+0x380 not traced: taken as 0"), which
  affects CAxisRotatorHelper too: `helpers/highlight-enabled.ts` is the shared test (2026-12-22).
- Undo: CMapSmartProp vf123 0x1809bb790 (CopyFrom, flags & 0xc == 0) copies the store (+0x5b0) and, unless flags &
  2, sets dirty |2 and queues: undo / redo of a configuration change re-evaluates. The browser's `inputsChanged`
  (`smart-prop-update.ts`) lacks configuration; add it with a `produced` WeakSet so the job's own writes don't
  re-queue.

### 5.2 CSmartPropConfigurationHelper, 2026-12-22 [D, ported]
**Port:** `features/smart-props/config-handles.ts` (markers, colours, hit test, prop order), `config-marker-material.ts`,
`components/ConfigurationHandles.tsx` (per view), `config-handle-hover.ts` (hover, picks, bindings),
`choice-overrides.ts` (+0x838), `configuration-edit.ts` / `configuration-commands.ts` (0x1809c4be0, vf180 and the six
ToolSelection commands). Corrections made while porting:
- Pass 4 is the screen space list, drawn over the finished view with vertices at z = 0: map geometry never hides a
  marker. "Off screen" is only a depth outside the near / far planes (0x181423140).
- The primary instance (0x1809ce000) is the one whose path is the open instances' path; with no such path the prop has
  no handles. The overrides go to it only.
- The highlight compare is of whole paths; an empty handle path equals an empty highlight path, so it is green.
- SetTarget vf10 0x1802bf190 runs only when the hovered helper changes (UpdateHoverManipulator 0x180178db0): going straight
  from one handle of a prop to another keeps the first handle and its highlight.
- The pointing hand (vf12 0x1802bf0c0) shows in 3D views only. GetBindFlags 0x1802bf280 gives 2 in a 3D view and 1 in a
  2D one, and the wheel commands need 2: in a 2D view the wheel over a handle zooms. Click works in both.
- The hit test does not check the transform scope; only the draw does.
- An override with an empty path matches every choice (smartprops.dll 0x18000fab0): Randomize Configuration with nothing
  highlighted uses it. A configuration entry's save flag is its "read by an evaluation" byte; dirty bit 0x10 (Reset
  Configuration of an element) drops the entries without it.
- The hover stays when the cursor leaves the view, until a view gets a mouse move; the pick order across helpers is
  0x18016f1e0's (`viewport/manipulator-pick.ts`, `helper-order.ts`).

- Created by every CMapSmartProp: vf250 0x1809bba50 (unless +0x364) → HelperRegistry_Create
  ("smartPropConfigurationHelper"), factory 0x1802bcb00, 200 bytes. vf47 (prop selected) and vf48 (+0x380, §5.1).
- vf22 0x1802bccf0: clears its list (+0xb0 count / +0xb8 data, 0x70-byte items), then 0x1809e2c60 → 0x1809df210 copies
  the primary instance's +0xa0 config handles (`choice-select.ts` addConfigHandle records) as they are, no transform:
  the position +0x40 is world space (the draw projects it directly with view vf 0x38).
- Draw vf2 0x1802bcd50 (prop must be a CMapSmartProp; pass filter +0x80):
  - pass +0x40 == 4 and the prop's scope 0x180861950 == 0: per handle, project +0x40 (vf 0x38; skipped when off
    screen); fill = per-channel min(255, (int)(c·0.9)), outline = min(255, (int)(c·0.8)) of colour +0x60 (RGBA bytes,
    alpha too). When the handle path equals 0x1809d2b80 (the highlight path: A else B) both colours = SelectionAdd
    green (DAT_1824c95c4, `hammer-colors.ts` selectionAdd 0xff40ff40) through 0x180847530 (alpha 255).
  - shape byte +0x64, size +0x68 (int), all through 0x181415920 (ctx, size, shape, colour, screen pos, b0 0, b1 0,
    b2 1 — the translucent materials, no border; CUT_TOOL.md §0.3 table `b2 + 2·shape`):
    shape 1: (max(size − 4, 2), shape 1 square, fill) then (size, shape 5 square_ring, outline);
    shape 2: (max(size − 4, 2), shape 2 circle, fill) then (size, shape 4 ring, outline);
    shape 3: (size, shape 7 diamond, outline) only; other values draw nothing. (Disasm 0x1802bd029..0x1802bd0fd: the
    inner call takes r9 = fill, the outer r9 = outline; ebx / [rbp+0x77].)
  - other passes: block reason 0x1809c9a60 ≠ 0 (`evaluation-block.ts`) → layer 0xb, a sprite (0x181418df0, white
    0xffffffff) at the prop origin (+0xa0) with material 1 materials/editor/smart_prop_locked_user.vmat,
    2 smart_prop_locked_missing.vmat, 3 smart_prop_locked_version.vmat (static init 0x18004c738); pipeline
    DAT_186783470 built once by 0x1802bd270 with D_NO_ZTEST = 1 (over everything). The materials (thumbsrv
    /material): tools_sprite, F_TEXTURED, F_ALPHA_TEST 2 (ref 0.3), F_WORLD_SPACE_SIZE, g_flUniformPointSize 16 —
    `config-marker-material.ts` draws them (read from the compiled material).
- Hit test (+8 interface vf0 0x1802bd3e0): needs +0x94 active, prop selected (0x180865560), block reason 0; per
  handle the screen position, 0x180939270 hits when |dx| ≤ size && |dy| ≤ size (size +0x68, px), hit priority
  0xffffec78 (−5000). Manipulator "staticPointManipulator" (CStaticPointManipulator, vtable 0x181e2f7d8).
- Bindings (docs/data/bindings.json, hammer_key_bindings.txt): Click = LMouse → handle interface vf2; MouseWheelUp →
  vf3; MouseWheelDown → vf4. Handle interface (+0xa0, vtable 0x181e2f280): vf0 cursor QCursor(0x11, pointing hand);
  vf1 0x1802bd760 hover(on, idx): on → +8 = idx, 0x1809d6160(prop, path) sets path A (+0x758) and redraws (vf 0x760(1))
  only when it changed; off → +8 = −1, 0x1809c9e20 clears path A; then vf 0x200(1). vf2 "Pick Random" (mode 1), vf3
  "Pick Next" (2), vf4 "Pick Previous" (3): UndoRecordStateWithDesc + CUndoManager_MarkElement(prop), then
  0x1809c4be0(prop, handle, mode): append {path 0x38 bytes, mode +0x38} to the prop's +0x838 list (0x40 per item),
  +0x818 |= 2, queue (vf 0x760). The primary evaluation reads +0x838 as its choiceOverrides (`choice-select.ts`
  pick: 2 next, 3 previous, 1 reroll) and 0x1809d54c0 clears it afterwards (one-shot).

## 6. Nav
vf223 0x1809bd410 → 0x1809ce000 (primary instance) → 0x1809e3270(instance, out): per output object (instance
+0x1e8, vf 0x50 non-null) a 0xc0-byte part: the object (+0), the game-data class (CGameData::FindClass of
0x1813ab150's class name, +8), transforms from 0x1813aace0 with the node's path transform; parent transform from
0x1809dcac0 when +400 is 0.

**Port [D, bit-exact]:** `features/nav-tool/gather/physics-objects.ts` walks the nav world's objects; a CMapSmartProp
object takes the instance of its path (0x1809cd7c0, keyed by the path ids) and `smartPropPartEntries`
(`gather/smart-prop-parts.ts`) gives one entry per part with a model: the class (0x1813ab150, game data lookup), the
world transform vectors of 0x1813aace0 (`smart-prop-parts.vectors.json`, unicorn) and, deformMode 2, the lattice
(0x1809dc900, `lattice-deform.ts`). Each entry's model aggregate becomes a body through `modelObjectBody`
(FUN_180ab7580). An instance without a result yet is reported in `out.smartProps` (the run waits for it, as Hammer's
synchronous update job would have finished). The editor's own draw of the same parts reads the same functions
(§3.5), so the nav world and the view agree.

## 6.1 Definitions and the world trace
- The definition is read from the compiled vsmart (thumbsrv `GET /vsmart?path=`, raw `_c` bytes;
  `features/smart-props/definition-store.ts`, one load per path, pending → loaded / missing).
- CMapDocSmartPropEvaluationEvironment vf0 0x1809e5d20 [D] maps the runtime trace flags to the query mask: bit 0 →
  0x100, bit 1 → 0x1000, bit 2 → 0x20, bit 3 → 1, bit 5 → 0x4000, bit 4 → 0x8000000, bit 6 → 0x20000000; filter =
  {mask, op 6, int64 0}. Port: `features/smart-props/world-trace.ts` (+ `trace-lanes.ts`, `material-flags.ts`),
  **bit-exact against unicorn** (`tools/re/smartprops/trace_emu.py` → `world-trace.vectors.json`, 300 worlds; also
  0x181397a90's records and 0x180bfabf0). [D] chain:
  - 0x180930b40: dir normalised ((z²+y²)+x², 1/len), delta = (d·L + s) − s; 0x1809305a0 → fraction = dist /
    √((x²+y²)+z²) of the delta; outside [0, 1] no hit (NaN passes); position = delta·frac + start.
  - 0x1809305a0: 0x1809312e0(world) only flushes pending raytrace providers (W+0x2de8 gate, 0x180b69520 per provider,
    child worlds +0x5bf, env rebuild 0x1813982d0); the ray goes in as start + 0 / end = delta + start (0x18139cf20 bins
    rays into 8 direction octants, 4 per SSE packet; 0x18139d510 pads a packet with lane 0 and traces); query block
    +0x420 = mode 2, +0x428 = filter.
  - 0x18139e280: packet delta = end − start, len √((z²+y²)+x²), dir = delta·rcpNewton(guard(len)) (guard: |x| <
    FLT_MIN ORs 0x34000000); mode 2 → 0x18138e680 on the world env (no own triangles), then 0x181395140 over its
    instances; a hit with len < dist is dropped. Result 0x38: +0 normal, +0xc tri id (−1 none), +0x10 dist, +0x18
    env, +0x20 instance, +0x28 hit object (env+0xf0[tri]), +0x30/+0x34 barycentrics.
  - 0x18139bc80(filter, env): skip when env flags & mask, else op 6 skips when 0 ≤ env+0x28 — every env keeps
    INT64_MIN there (ctor 0x181397ed0), so only the mask skips.
  - 0x181395140: instance BVH (env +0x158 count, +0x160 nodes 0x30: box, +0x20 first, +0x24 end, +0x28 0 = leaf,
    +0x178 instance list); box test 0x181398910 against [0, len]; per instance (0xd0: +0 env, +0x10 3x4, +0x40 inverse
    by 0x180bfabf0 in 0x18139a7e0) the ray into local space (grouping read from the instructions 0x1813953f3..; the
    decompile's flat sums are wrong), dir renormalised with rsqrtNewton, k = rcpNewton(s), tmax' = k·len; 0x1813871f0
    (sign split, mode leaf, nested instances); hit back by 0x1813959b0, dist = √((dz²+dy²)+dx²), normal through the
    inverse's transpose (0x180bfb2d0, 0x181383d00), renormalised (z² + (y² + x²)); best replaced when none or dist <
    best (strict).
  - 0x18138e680 (mode 2): env box clip (+4..+0x18) with rcpNewton(guard(dir)); kd traversal (+0x68 nodes, low 2 bits
    axis / 3 leaf, +0xa8 refs, +0x80 shift / +0x84 mask into chunk table +0x90, 0x30-byte records, mailbox by ref low
    byte); leaf: tri flags (+0x2e) & mask → skip; |n·d| > 1e-10 and n·d < 0 unless flag 2; t = (d − n·s)/(n·d) in
    (0, best) (best starts 0x65a96816); w1, w2 ≥ 0, w2 + w1 ≤ 1.
  - rcpps / rsqrtps are the CPU's estimates (lib/tier0/rcpps.ts, rsqrtps.ts), in the vectors too (trace_emu.py runs them
    natively).
  - The world env's providers (0x18092ec90 meshes' +0xf8, 0x18092eb40 others): CMapMeshBase (ported), and also
    model helpers (0x1807e9ed0 → 0x181433b60 → 0x181446400, the model's render meshes), smart prop instances' own
    generated-model env (instance +0x250, filled by 0x1809ea2a0, added by 0x1809e5ca0), terrain (0x180b4fa00) and
    iso surfaces (0x180b7a680). Ported (2026-12-22): meshes, model helpers (`model-trace.ts`) and cables
    (`cable-trace.ts`), each once per placement (`world-placements.ts`); the rest add nothing a smart prop trace can
    hit (below).
  - Placements [D]: provider vf3 = 0x180861040(node, list, 1): nothing unless node +0x370 (the visibility state,
    `shownTest`); walking up from the node, the first node that is some instance's target gives its referrers (none:
    one empty path); a referrer counts only when its +0x370 is set and (node vf 0x100, false for entities, meshes,
    instances and prefabs) or 0x18098f5c0(referrer) = +0x370 && +0x55c, which CMapTileObject::vf10 0x180b4151e clears
    and every other instance keeps 1; paths outermost first. 0x180b69520 places the env once per path at
    ConcatTransforms 0x180bf88a0(FUN_1808a4400(path), vf2). An edit of plain meshes, entities and groups places only
    those again (`world-follow.ts`, as 0x1809312e0 flushes only the pending providers); any other change of the
    document or of a visibility input builds the world again [browser], over the same instance lists.
  - Smart prop instance envs: 0x1809ea2a0 writes env +0x28 (instance +0x278) = 0, so the filter's op 6 skips them:
    a smart prop trace never hits smart prop output.
  - Cables [D]: CMapCable::vf69 0x180a06832 adds the cable's +0xf8 interface (vtable 0x181797798: vf0 0x180a08bc0 env
    +0x1818, vf4 0x180070df0 nothing, vf6 0x180a08bd0 = 0x20030000, cable_dynamic 0xa0030000, cable_deformable
    | 0x40000000, so trace flag bit 6 masks every cable). vf103 0x180a06fe5 queues
    CMapCableRaytraceEnvironmentUpdateJob (vf2 0x180a117a0) while +0x1900 is set and the cable is in a world: every
    triangle of the render mesh 0x180a0d9b0 with flags 0 and the hit object +0x18c0 (vf127 0x180a06695: the material
    loaded from a non-empty materialName). 0x180a0d9b0 = 0x180a0d110 for every class but "water_tube" (in no CS2
    FGD): FUN_180813ca0(mode 0, tessellationSpacing), radius pairs × radius (no 1.025), FUN_180814510(numSides as it
    is, flipFaces, closedLoop); tints, texture v and params 8–12 reach only colour / UV / normal streams
    (0x180816e20).
  - Not ported, terrain (0x180b4fa00, added at 0x180b4d832) and iso surfaces (0x180b7a680): CS2's Hammer cannot make either
  node. The terrain tool is registered for game id 1 only (0x18097c8f0), and "Create IsoSurface" needs menu mask 2 and
  a command-line switch (0xe6f73aa1, UI.md). No .vmap of CS2's content holds one (393 maps). Their classes and
  factories are not gated, so a hand-made .vmap with such a node would load in Hammer and be hit there, not here. The model helper provider [D so far]:
  CModelHelper (secondary vtable 0x1817520e8 at helper+0x28; slots 0x1807ec480, 0x180089680, 0x1808203d0, 0x180820390,
  0x1807ebf40, 0x180820430, 0x1807ebed0) vf0 0x1807ec4c2 builds the model instance's env (0x181433b60(instance+0x90,
  node not … 0x180861950 == 0) → 0x181446400): every mesh i of the model with LOD flags 0 or bit 0 (0x1810ab300) and
  mesh-group bits & the helper's mask (0x1810ab960) becomes an instance (identity, 0x181396d50) of its
  CMeshRayTrace (meshsystem 20261124 0x180021010: per draw call the vertex positions (0x48 stride) and triangles,
  flags from the draw's material int attributes = the 0x1808dbb20 table: alphatest / translucent / bShaderBlended 1,
  renderbackfaces 2, needsdynamicshadows 8, mapbuilder.detail 0x800, mapbuilder.sky 0x1000, visblocker 0x10,
  nodraw 0x20, blocklight 0x40, tools.toolsmaterial 0x100, tools.reference_notrace 0x200), then the kd build
  0x1813982d0; an animated instance (vf 0x68) goes through 0x181446020 instead. The world adds a provider with
  0x18092eb40 (world vf 0x720 gate) → 0x180b685d0 / 0x180b69520: provider vf0 env, vf3 the placement count, vf1 / vf2
  an optional matrix, vf5 → 0x180bfdbe0 into instance +0x90, vf4 per placement, 0x18139a7e0 inserts.
  CBaseHelper's slots (vtable 0x18175f5d8) forward to the owner node's provider interface (node + 0xf8, CMapNode
  vtable 0x18175bc60, looked up by the helper's node id +0x70): vf2 0x180855c70 = node vf22 (0xb0, the world
  transform), vf3 0x180855c90 = 0x180861040(node, list, 1) (one entry per drawn path: the instance copies), vf5
  0x180855cb0 = node vf195 (the tint, into instance +0x90: not geometry), vf6 0x180855ce0: 0x20 unless node+0xf8+0x278,
  scope 0x1000000 / 0x2000000 / 0x4000000 (outside every smart prop mask). CModelHelper::vf6 0x1807ebed0 ORs
  0x80b4000 (0x80b0000 when helper +0x8a), 0xa000 / 0x2000 by +0x101 == 1 / 2, 0x80 by +0x110, 2 by +0x108: so a
  smart prop trace with flag bit 4 (mask 0x8000000) never hits a model helper, and bit 5 (0x4000) skips it unless
  +0x8a. CModelHelper::vf4 0x1807ebf40 maps each model material through the instance paths' material remaps
  (+0x4f0 / path +0xf8) and the skin (0x1810ab340 / 0x1810ab630) into the placement's hit-material table
  (0x180b68950): the hit's material is the drawn one.
- Env flags of a mesh = CMapMeshBase::vf6 0x1808f08c0: 0x20 hidden (+0x278), 0x4000 CMapEntity parent, 0xa000 / 0x2000
    for +0x3a74 (the mesh's +0x3b6c, `disableShadows`) 1 / 2, which the ambient occlusion mask 0x8070 tests (§6.3); scope
    bits are outside every mask of the port; +0x3508 (0x1808dba40) has no writer in .text.
  - Equal-distance hits keep the first found in Hammer's own walk order: the port builds and walks Hammer's kd-tree
    and instance BVH (§6.2), so ties resolve as in Hammer.
- 0x1813b4820(output, xf) [D] copies the 0x20-byte transform into the output at +0x70.

## 6.2 RayTracingEnvironment: build and walk [D, 2026-12-22] — `rt-env.ts`, `rt-kd-build.ts`, `rt-trace.ts`
Bit-exact against hammer.dll's own code under unicorn (`tools/re/smartprops/build_emu.py` → `rt-env.vectors.json`:
80 worlds, envs of 1..120 triangles with degenerate, duplicate and axis-flat ones, envs of instances, double
placements; records, kd nodes and refs, boxes, instance order and world boxes, instance BVH, 320 traces).
- Env (0x1d0+): +0 flags, +4 / +0x10 box, +0x28 INT64_MIN, +0x60 / +0x68 kd nodes (8 bytes: axis | child·4 and the
  split, or ref·4 + 3 and the count), +0x7c / +0x80.. records (CUtlBlockVector, 0x30 each: raw vertices at +4, then
  0x181397a90's record; +0x2c / +0x2d axes, +0x2e flags), +0xa0 / +0xa8 leaf refs, +0xe8 / +0xf0 hit objects, +0x150
  built, +0x158 / +0x160 instance BVH, +0x170 / +0x178 instances, +0x188 / +0x190 envs that hold it, +0x1c4 no split.
  The ctor 0x1803574e0 leaves it built; 0x1813972b0 (add a triangle) does not clear that, so a provider builds its
  triangles itself (meshes 0x180d3c455, cables 0x180a11884, deformed models 0x1814466ad: 0x18139aa50), and an env of
  instances is built by 0x1813982d0 (adding one, 0x181396d50, clears built up the holders, 0x181398ae0).
- 0x18139aa50: each record precomputed (a copy) and its three vertices rebuilt from the plane and edge equations; one
  non-finite value of the nine removes it by moving the last record into its slot (the object list stays: a hit on the
  moved record reports the removed one's object); TriangleBounds_t from the raw vertices; RefineNode from the root;
  every record precomputed in place; per instance the inverse 3x4 (0x180bfabf0) and the world box 0x180bfc8d0(M, env
  box) (inverted box kept); the instance BVH 0x18139bd00 (std::sort 0x181396be0 by box centre on the longest axis,
  split at lo + (n+1)/2, the env's list keeps the sorted order); the env box widened by its root. The RefineNode jobs
  only change node numbers and the ref list's leaf order, not the tree; the port runs the left child first.
- RefineNode 0x181399510 / candidate 0x1813986b0 / cost 0x181397690: as in `rt-kd-build.ts` (leaf size 10, 32 with
  flags 0x10000; 12 candidates; cost < n·167 and n > 19 or both sides used; split moved below the lowest lo when all
  go above, to max(highest hi, split) when all go below; areas dz·dx + dy·dx + dz·dy; ·167 + 75).
- Walk 0x1813871f0 → 0x18138e680 (kd, near child by the direction's sign bit, far pushed with (max(tmin, t), tmax),
  stop after a leaf with refs when best < tmax) → 0x181395140 (instance BVH, right child popped first, box test
  0x181398910 with 1/dir (0 → +inf) against the caller's [tmin, tmax]); the filter 0x18139bc80 skips an env's own
  triangles and its instances.
- Leaf sizes in the smart prop world: meshes 10 (CMapMeshBase::vf6 has no 0x10000), cables 32 (0x20030000), a
  model's CMeshRayTrace envs 32 (0x90000, meshsystem 0x180021010), a deformed model's own env 32 (0x80b4000 /
  0x80b0000). A model helper is an env of identity instances of its masked meshes' CMeshRayTrace envs (0x181446400),
  or its own triangles through the lattice (0x181446020 / 0x181445ba0); 0x18139a8e0 (env flag 0x80000) stores the
  vertices' texcoords for the alpha callback, which a smart prop trace does not pass.
- The world's instance list across edits (`world-order.ts`): 0x18092eb40 registers a provider and places it at once
  (appended); 0x180b69520 on a pending provider keeps its instance slots (0x18139a7e0 sets env and 3x4), appends
  extra placements and removes surplus ones from its last down (0x18139a630: the world list's last swapped into the
  slot); no env removes them all in order; each build sorts the list in place, and later changes start from that
  order. Providers flushed together leave the pending hash set (W+0x2dc8, keyed by provider pointer) in heap-address
  order, which no other program can reproduce; the port takes document order there.
- Worlds (`world-build.ts`, `trace-tree.ts`): every CMapWorld has its environment (W+0x2bd0). A provider joins the
  world it is added to (OnAddedToWorld: meshes vf69 0x1808ed8a0, model helpers 0x1807ea39f with 0x18081fec0, cables;
  → 0x18092eb40). A prefab's world (its parent = the prefab's parent world, CMapPrefab vf6) joins its parent world
  right after it loads (CMapWorld vf69 0x180925ec0 → 0x18092ec90: child-world list +0x2df0 and its +0xf8 interface as
  a provider). That interface (vtable 0x181776360: vf0 0x1809266f0 = W+0x2bd0, vf1 0x18009db60 false, vf3 0x180861040,
  vf6 0x180855ce0) has no matrix, so 0x180b69520 places the world's environment at the identity once per placement
  path (the cVar3 == 0 branch); the content was placed inside through the prefab's path already (0x180861040 stops at
  the world: CMapPrefab vf267 0x858 = 0, an instance-type referrer; 0x18098f5c0(prefab) holds). The world gate
  vf 0x720 0x180855c30 (+0x378, set 1 by the CMapNode ctor 0x18086786f; cleared only by CMapPrefab vf268's
  collapse) passes for prefab worlds. 0x180861040 mode 1 also needs the world's own +0x370.
- The hit object is the innermost triangle's (env+0xf0[tri], never remapped by 0x181395140; 0x1809305a0 hands out
  result +0x28), so a model's material map is the model provider's, however deep its world.
- The evaluation's world (0x1809e9e40): node+0x5a8 (constrainToPrefab, getter 0x1809d1bc0) → CMapNode_GetParentWorld;
  else vf 0x4f8(node, 0) + 0x88: vf 0x4f8 climbs the parents (0x180852f90) to the document world (CMapWorld vf 0x4f8
  0x180925d70: a nested world's parent is its parent world), whose document's +0x88 is the document world. So an
  unconstrained trace always runs on the document world.
- [browser] Prefab maps are read apart from the document: the trace tree is the nav port's prefab-world attach
  (`prefabWorlds`), an open prefab's edit root standing in for its world (with the prefab map's force_hidden /
  editorOnly), and an evaluation whose trace met a prefab map still loading runs again once it has loaded (Hammer
  loads prefabs during the attach, before any evaluation).
- [browser] A leaf env's kd-tree is built when a walk first reaches it (the records, bounds and box are fixed by the
  build, so the tree is the same).

## 6.3 Packets of four rays, and the instance environments [D, 2026-12-24] — `rt-packet.ts`, `instance-trace-env.ts`
The ambient occlusion bake (PAINT.md, 0x180d3a7c0) casts through mode 0 of the same environments. Bit-exact against the
dll under unicorn: `tools/re/smartprops/packet_emu.py` (400 worlds, 24,266 rays, 10,834 hits; 27 worlds kept in
`rt-packet.vectors.json`) and `ao_emu.py` (the whole solver job, 800 corners). A ray sent alone gives another answer in 2 of
the 24,266 rays, and both worlds are among the kept ones.
- 0x18139cd80(env, stream, start, end, out): the ray joins the packet of its direction's octant; the fourth ray sends it.
  0x18139d3a0 sends what is left, the empty lanes copies of lane 0. Stream: +0x420 mode, +0x424 mask.
- 0x18139de80: length, direction (rcpps + Newton), the env's own triangles 0x181390c10, its instances 0x181394130; a hit
  beyond the length is none.
- 0x181390c10 / 0x181394130: skipped when env flags & mask (no op-6 filter here, so a smart prop instance's env is hit).
  A kd node, a leaf and an instance that one lane needs is taken by all four.
- 0x181385cb0 (an instance's env): lanes whose local directions fall in different octants are walked one octant after the
  other; the lanes outside the group keep their start and take the direction of the group's first lane.
- A smart prop instance's env 0x1809ea2a0 (+0x250, flags 0x70000), rebuilt after an evaluation and flushed into the world
  (0x18092e0e0): per part with a vmdl model the matrix 0x1813aa9d0(part, identity) (deform mode 1: through 0x180c226a0 with
  the object matrix of the instance's xf) and the model's env there (0x181433b60 → 0x181446400, flags 0, no deformer);
  deform mode 2 with a valid lattice (0x180c268c0): the masked meshes' triangles (0x181435b60, 0x181445ba0), each corner
  through the matrix and then the lattice, into the instance's env itself. Provider (vtable 0x18178e258): vf0 the env,
  vf2 0x1809e7ee0 = 0x1808a4550 with its 3x3 times the node's scales x, vf3 0x1809e7d40 one placement when the node and
  its path show, vf6 0. The world of the smart prop traces leaves them out, as their filter skips them.

## 7. Load / save (vf245 / vf246) — `lib/vmap/smart-prop-node-data.ts`, `kv3-dm.ts`
See the code comments: nodeData KV3 ↔ DmElement (writer 0x180b73b90, reader 0x180b72b00 / 0x180b72f00); corpus
round trip 439 vmaps, 1221 smart props, 0 mismatches.

## 8. Port status and next steps (2026-12-21, for a successor)
Done on branch worktree-agent-acbcbb02f1ca1ccd3 (runtime merged from worktree-agent-a5b098aecac0577ca at 226ddd8):
- Evaluation driver (§3.4): named values, environment, 0x1809e9e40, instance store, job vf1 / vf2, dirty bits from the
  edit trail, write-back of the configuration and evaluation version. Load keeps `scales`, `tintColor`,
  `evaluationLocked` and `alpha` in the node's props (`lib/vmap/smart-prop-element.ts`, `load.ts`).
- Drawing (§3.5): `components/SmartPropBody.tsx` → `SmartPropChunk` → `SmartPropPart` → EditorModel's body with the
  part's Mp and key; Mx on the group and on the batches' parent (`model-batches.ts`, `wire-batches.ts` `setParent`).
  Per-path instance lookup for instance copies (`hooks/use-draw-instance.ts`, `instance-copies.ts` `copyPath`).
  Verified in headless Edge on smartprop_zoo: 835 props, 13,660 parts drawn.
- Perf numbers: docs/PERFORMANCE.md "Smart props".
#### Detail objects (clutter) [D, read 2026-12-21, ported 2026-12-21]

- vf1 0x1809e8d30 (decompile at 0x1809e9821 l.99–352): when game settings +0xa30 (0x18097c8c0) is set and the part
  has `detailObject` (0x1813ef2a0), the part is not drawn as a model. +0xa30 is gameinfo `Hammer`
  `SmartPropInstanceRendering` (0x18097d4cf; 0 in the ctor 0x18097c0b0); CS2's gameinfo.gi sets it to "1".
- The part goes into the instance's batch map (0x1809df410 hash, 0x1809de0f0 find-or-insert, 0x90-byte entries).
  Key: model resource (vf 0x58), MurmurHash2(materialGroup, 0x31415926) or 0, 1.0f, `detailFadeStartSize`,
  `detailFadeEndSize` (0x1813ef6d0), 0. Value: +0x28 the first model instance; vectors +0x30 position (12 bytes),
  +0x48 packed orientation (x·2047 11 bits, y and z ·1023 10 bits, sign of w bit 31, from 0x180c01f50), +0x60 the
  largest absolute axis scale, +0x78 the part colour (tint × path tint, alpha × node alpha). Then vf1 returns.
- After the parts, 0x1809e8810 calls 0x1809e1680: one `ClutterSceneObjectDesc` scene object per entry; its vf 0x18
  (scenesystem 0x18005f750) gets the model, the group hash, start, end and the arrays. It stores +0xe4 = 1,
  +0xe8 = min(max(start, clamp01(end)), 1), +0xec = clamp01(end), +0xf0 = −0.5·end, splits the instances into
  tiles (0x40 bytes: bounds, first and last instance) and makes a `CInstancedMeshSceneObject` per tile
  (block +0xd8 copied to the child's +0x118).
- Per view (0x180060700): `sc_clutter_enable` (default 1); `sc_clutter_desity_override` (default 0) replaces
  +0xe8 / +0xec with `sc_clutter_density_full_size` (0.0075) / `sc_clutter_density_none_size` (0.0035). A tile
  draws when it passes the frustum and its screen size (the scenesystem screen-size formula on the tile bounds,
  radius = model bounds radius × the largest instance scale +0x128) × 1.01 is at least +0xec.
- Per instance, compute shader `cull_instanced_meshes` (core, dumped with VRF + SPIRV-Cross): with
  `g_bEnableDensityCulling` (`sc_instanced_mesh_gpu_density_culling`, default 1) and MeshData m8 > 0, an instance
  is dropped when `size + hash(i)·(i / n)·m10 < m9` (xxHash32-style mix of i + 374761393, i = instance index in
  the request, n = request +0x1c >> 16; size = saturate(r / (d·tan(fov/2))), 1 inside the radius).
- MeshData (scenesystem 0x180064dd0, l.937–941, rebuilt by 0x180060700 when the override changes the sizes):
  m6 (+0x60) = child +0x124 = 1, m8 (+0x68) = +0x128 = the full size, m9 (+0x6c) = +0x12c = the none size,
  m10 (+0x70) = +0x130 = −0.5·none; m7 (+0x64) = the model bounds radius. So with the defaults an instance is
  dropped when `size − 0.5·none·h·(i / n) < none`: the full size only switches the test on (m8 > 0), and the
  drop rises from the first instance of a tile (never dropped above the none size) to the last (dropped below
  1.5·none·h). The general size cull `size < g_fCullViewSizeThreshold·m6` runs first.
- Tiles and requests: Hammer's 0x1809e0be0 makes one tile per batch entry (all its instances, the union of their
  bounds from the model bounds 0x1810ab810 × scale, rotated by 0x180c03fb0). 0x18005f750 hands the tile to
  `CInstancedMeshSceneObject`s of at most 0x2000 instances each (child vf 0x18 0x180062970 +0xd8; fill vf 0x28
  0x1800634b0), each child +0xdc = its first instance in the tile, +0xde = the tile count. The cull requests
  (0x180068fe8 l.509–575: 192 instances each) set `_m7` = request offset + child +0xdc, so in the shader
  i = the instance's index in its tile and n = the tile's instance count.
- Size thresholds: the tile gate's and (by the same form) the shader's size cull is
  max(view +0x5724, view +0x572c / √(w² + h²)) × `sc_instanced_mesh_size_cull_bias` (1.5; `_shadow` for shadow
  views) × +0xe4 (1). +0x5724 / +0x572c are set only by the view setters 0x1801226f0 / 0x180122720 (percent / 100)
  and the view copy 0x18011f230. Closed 2026-12-21: no writer reaches a Hammer map view: hammer.dll's RenderView 0x180184810 and SetupRenderLayers
  0x180173d60 call neither slot, and its three float vf 0x200 calls are other objects; engine2 sets
  `r_size_cull_threshold` (0.8) only on the game session's per-player "MainView" (CRenderingWorldSession vf 0x58
  0x18023f170 → 0x18023fbf0); client's only float vf 0x1f8 call is CMouseTraceCoordReadbackRenderer's own view
  (`r_size_cull_threshold_shadow`). So a map view has no size cull. The shadow views do: a cascade's +0x5724 is the
  `lb_sun_csm_size_cull_threshold_texels` minimum (0x1801a5c00, lib/lights/size-cull.ts); a barn view's is record
  +0x18 = 0 (ctor 0x1801585f0).
- Cull view: the shader's tanHalfFov is view +0x83c = cull frustum (+0x430) +0x40c, written by scenesystem 0x1804a94d0
  as tan(fov · 0.5 · π/180) with +0x410 = 1 / that (the CPU pass's K): the same horizontal fov as the view.
- Tile bounds (0x1809e0be0): Hammer decodes the packed rotation itself (x · 0.0004885198 · 2 − 1, y / z · 0.0009775171
  · 2 − 1, w = ±√(1 − |v|²), or v normalised and w = 0 when |v|² ≥ 1) and turns the scaled model box with 0x180c03fb0
  → 0x180c03c40: the centre turned by q, the extents Σ|e · R| with R the unit axes (static inits 0x1800589f0..) turned
  by q's normalised conjugate (identity (0, 0, 0, 1) from 0x180048a80 when the length is 0).
- Shadow views (view flag 0x20, vf 0xc8 bit 5): the clutter object casts (flag bit 38 CAST_SHADOWS_ENABLED, set in
  0x1809e1680), and each shadow view culls it with itself as the cull view and the top of its parent chain (the map
  view) as the root: the tile gate runs in both (0x180060700, the shadow view's bias `sc_instanced_mesh_size_cull_bias
  _shadow` 2, the map view's 1.5; scenesystem 0x180004603 / 0x180004553), and cull_instanced_meshes gets CullView =
  the shadow view, RootView = the map view (uniform hashes MurmurHash2(lowercase name, 0x31415926) matched
  `cullview*` / `rootview*` in 0x180068fe8); the density test reads the cull view. The tile size in another view is
  0x18004c390 at the tile box's nearest point (r · K · rsqrtss(d²), d² = (dy² + dx²) + dz²). A cascade is ortho with
  its box width; a barn view (0x1800cea50 → 0x1800eb360, which copies the record's frustum to view +0x10 and +0x430)
  has the transform's origin, ortho / width from 0x1804a7a60's edge-ray test on the inverse (0x180498c70, Gauss-Jordan)
  of S · R · m0, and tan / K = 1 (the template 0x1804a6d80; 0x1804a94d0 never runs on it).
- Port: `lib/smartprops/clutter.ts` (packing, sizes, tile gate and size, the shader's sphere size, hash and density
  test, tile bounds), `features/smart-props/detail-part.ts` (vf1's gate; a detail part draws LOD 0, as
  cull_instanced_meshes picks none, SHADERS.md "LOD selection": no draw
  description), `SmartPropBody.tsx` (the packed matrix is drawn; one batch entry per (model, materialGroup, start,
  end) in part order) and `SmartPropClutter.tsx` (per view and frame: tile gate, then per instance the density test,
  hidden through `ModelBatches.setShown` / `WireBatches.setShown` and the part's group, written only on change;
  `clutter-cull.ts`). Shadow views: a part group's `userData.shadowCull` holder, read by `shadow-casters.ts cullOf`;
  `shadow-atlas.ts` culls those casters per view with the view's `cull` and the map view as root, and signs the
  atlas key with the results (a root move that changes them draws the view again). thumbsrv `/model` returns the model bounds (union over every LOD's reference meshes, 0x1810ab810).

Not done yet (in the coordinator's order):
1. Draw details: all ported (deformers f470a82, hover highlight bf19a59, part colour with the override and tint sets
   0f4d1bc, saved vertex paint 3a98bce, lodLevel 5ebf32e, detail objects d9bbbff / 454ec37).
2. Nav: 0x1809e3270 ported (`features/nav-tool/gather/smart-prop-parts.ts`, §6). Detail parts take part: their
   render object is made by 0x1809e5410 → 0x1809e2a20 for every model part with no `detailObject` test (vf1 only
   decides how it draws), so vf 0x50 answers for them as for any part.
3. Locators and configuration-helper drags; 4. Bake 0x1809e1100; 5. trace providers (model helpers 0x1807e9ed0,
   instance envs 0x1809ea2a0, terrain 0x180b4fa00, iso surfaces 0x180b7a680, instance / prefab matrices);
   6. kd-tree build 0x1813982d0.
Requests for the runtime agent: CSmartProp slot 4 (the shape list for 0x1809d68b0 / 0x1809d2ba0, named transforms);
the configuration entry's +0x40 byte (the store's save flag) in the result; fill `materialOverrideSets` /
`materialTintSets`; confirm `typedParameters` = {name, m_DataType, value}.

### 8.1 Checks and the next session's plan (2026-12-21, coordinator's order)
- **isEditorView** (env vf1 0x1809df680) [D]: a cached bool at 0x1824e14c4 (init guard 0x1824e14c8,
  0x181592620 / 0x1815925b4); on first call tier0 `CommandLine()` (import 0x18169d840), vf 0x20(cmdline, 0x9ab9ddf)
  at 0x1809df6c8..0x1809df6dd. vf 0x20 takes a token, not a string; 0x9ab9ddf did not match MurmurHash2 (seeds
  0x31415926 / 0 / 0x3501a674 / ~0, as is and lowercased) of any ASCII string in tools/re/binaries/*.dll, and not
  "tools" / "-tools" (0x785be7a7 / 0x0bc4f1a2). **Closed 2026-12-21 [D]:** CCommandLine (tier0 20261112, vtable
  0x18030cb70) vf 0x20 0x18005ec20 = HasParm(token): a linear search of the per-argument token array +0x48 (from
  index 1); the tokens are made in 0x18005e3bf → 0x18005f220, lower-case MurmurHash2 of the whole argument with seed
  0x31415926 (h = len ^ seed). Checked on hammer.dll's other HasParm sites (19 tokens): -retail, -Workshop,
  -spaceWalkCamera, -smoothToolCamera, -testmode, -nop4sync, -usep4port, -fullimport, -emaildumps_to,
  -emaildumps_subject_extra, -vrad3LargeBlockSize resolve. 0x9ab9ddf matches none of 7.2 M strings (ASCII and UTF-16,
  bare and with - / +) of every file in game/bin/win64 (cs2.exe, csgocfg.exe and the Workshop Tools launch path, all
  DLLs), game/*/gameinfo*.gi and tools/re/binaries, nor 3-word combinations of the editor vocabulary: no shipped
  launcher or config passes it, so a Workshop Tools launch (`-tools`) answers false. The port's `false`
  (`evaluation-env.ts`) is the default launch's value; the switch exists only for someone who types it.
- **lodLevel** [D]: the evaluation only stores the attribute (Model element m_nLodLevel ≥ 0, part +0x70). The draw
  reads it: CSmartPropResourceModel vf1 0x1809e8d30 puts 0x1813ab650(part) (`lodLevel`, default -1) into the draw
  description handed to CModelInstance 0x1814379f0 (+0x30), i.e. a forced LOD. [D, ported 2026-12-21] 0x181430420:
  a value below 0 takes the instance's own (vf 0x20 0x1814325a0, +0x3f4: -1 from the ctor 0x18142b4db, set only by
  0x1814397a0 from a prop entity's draw 0x1807eb300, so -1 for a smart prop); 0..7 is written to the scene object's
  extra data +0x44b, anything else 0xff. scenesystem 0x1800450f0 (both builds): the convar at DAT_180922c80, then
  the view's vf 0x270, then +0x44b; a forced k gives the LOD mask 1 << k, unclamped (a model without LOD k draws
  nothing), and a mesh draws when its LOD mask (+0x6e) has the bit (0x180078170). Port: part-look `lod`,
  `useModel(name, lod)`, thumbsrv `/model?lod=k` (VRF …ForLod(k)). Not on the shared thumbsrv until it is rebuilt
  from this branch: an older server ignores `lod` and answers LOD 0. Without a `lodLevel` (part-look `auto`) each view
  chooses by size (SHADERS.md "LOD selection", ported 2026-12-24).
- **Perf plan (coordinator, p95 < 40 ms for every action incl. gk01)**: (1) parts straight into `model-batches`
  instances (one entry per part, no JSX per part; a re-evaluation patches only changed instance ranges; picking
  through `nodeMeshHits` style per-part boxes); (2) evaluation in a Web Worker (CMapSmartPropUpdateJob is an async
  job): old parts stay until the result arrives, the move itself is `setParent` in the same frame; the runtime agent
  is making evaluate worker-safe and speeding up gk01; (3) re-measure dev + production, ≥20 runs, move / parameter
  edit / undo / place, for lamp_kit_01, gk01 and all of smartprop_zoo (harness scratchpad `sp/sp-run.mjs`).
- Then: nav (§8 item 2), locators + config-helper drags, Bake 0x1809e1100, structured markup `m_Attributes`
  (vector / colour / angle) in lib/vmap/markup.ts, drawing gaps, trace providers, kd build 0x1813982d0.

### 8.2 After merging claude/smart-props (cffb636), 2026-12-21
- gk01_gas_kit_01's 10,000 parts came from the earlier runtime, not the Hammer-side input: with the merged runtime
  the zoo node (id 51926, 91 configuration entries, 10 parameters) evaluates to 31 parts through `runSmartPropJob`
  (node test against the zoo vmap; ~100 ms the first time, which includes the lazy world build of the trace).
- Argument 7 now goes through `input.parameters` (`evaluate-instance.ts`), not `extras.typedParameters`.
- Closed since: isEditorView (§8.1), the AO change (every caller of features/paint/ao-raytrace.ts goes through
  0x181397a90's precompute; paint, mesh projection, model trace and world trace tests keep their results), deformers
  in the draw and the highlight (§3.5), nav (§6).
- The rest of this list closed by 2026-12-22: mesh shape seam (CMapSmartPropShapeMesh vtable 0x181786e38) and shapes list,
  material seam, locators and the configuration helper, Bake 0x1809e1100, m_Attributes, trace providers, kd build
  0x1813982d0, detail objects.

### 8.3 State on 2026-12-22
Ported on claude/smart-props (not merged), each with node tests: locators (§5.1), the axis rotator (HELPERS_LIGHTS.md
§2.12), the configuration helper and the pick order of selected helpers (§5.2, `viewport/manipulator-pick.ts`), undo /
redo of a pick, node bounds (§3.6), vf47 for Shift+drag clones and pastes, extra_vertex_data (0x1809d96c0:
`lib/vmap/element-vertex-data.ts`), Collapse Smart Props. The lists in §8, §8.1 and §8.2 are history.

Terrain and iso surface trace providers (0x180b4fa00, 0x180b7a680) stay out: CS2's Hammer cannot create either node
(game id 1 only, 0x18097c8f0; a command-line switch) and none of its 393 content maps holds one.

Checked in a browser (headless Edge, production build, smartprop_zoo and train_zoo, 2026-12-22): locator boxes, axis models and
rows, the rotator ring, configuration markers (hover, click, wheel, undo; also at 1.5 device pixels per CSS pixel and in the 2D
view), parameter rows, wireframe and F8 overlays, delete with locators and its undo. A click is Pick Random: an element
in a mode other than random keeps its choice (0x18000f8e0), so on such a marker it records an undo step and
changes nothing. pk01_postcardholder_standing_01's black markers are its own m_HandleColor (0xff000000, size 20). Every action
is under 40 ms p95 beside a running CS2 but for one of five train_zoo passes (docs/PERFORMANCE.md "With CS2 running").
Also there: cordon hiding, a map of 835 smart props placed as a prefab, and a save right after moving all 835 (every prop saved in
its new place; the only other differences to the live data are what vf245 leaves out: configuration entries no evaluation
read, paint of parts that are gone). Deformed parts: a map of
24 props made for it matches the output of Valve's map compiler (DEFORMERS.md §1.2), and the browser's scene matches that too: all
91 parts, within 0.043 units (the view's draw path 0x1809e8810 takes the node's angles where the compile takes the
decomposed matrix). Compared with a running Hammer: §8.4.

### 8.4 Compared with Hammer (2026-12-23, build 2026-12-17)

The same maps opened in both, every smart prop turned into plain objects with Collapse Smart Props, both saved and compared
value by value; and four views photographed from the same camera (`cs2 -tools -insecure`).

- smartprop_zoo (835 props, 3,527 objects) and the same with other random seeds and parameters (3,430 objects), and a map of deformed
  parts (24 props; Hammer's Select All leaves out the 7 inside map deformers, so 17 are compared). Both zoo files are equal in every attribute but the
  random seeds; the deformed parts' positions and models are equal too, but for parts that depend on a random seed the map does not store
  (Valve's pipe kits).
- `randomSeed` of new nodes is drawn anew by each program: not a difference.
- What it found, all fixed: 46 of the 835 props had missing or other parts (definitions in the older KV3 formats, and
  definitions placed inside others: SMART_PROPS_RUNTIME.md §2); angles were kept as text of 6 decimals, now as the exact
  float32 (`f32Text`), and matrices are made from float32 angles (`angleMatrix`), without which traces onto a turned mesh were
  off by 1e-6; map groups drew a coloured box at their origin, where Hammer draws nothing (CMapNode's 0x180853870,
  NodeObject.tsx); model parts with a `csgo_static_overlay` material (the stains on street signs) drew opaque white, without
  the program's blend state (overlay-draw.ts); path nodes drew their pick sphere in white (HELPERS_LIGHTS.md §2.8).
- Not smart props: Hammer's Fullbright view was brighter than ours (medians fit one more linear -> sRGB encode within 4 of 255, four
  views). **[D 2026-12-24]** it is the PC's saved Brightness, `r_fullscreen_gamma 1`, not an encode: SHADERS.md §7.8. point_worldtext (19 in the zoo) drew its text in
  Hammer and nothing here: ported since, WORLD_TEXT.md. Hammer showed no 3D grid because its own setting was off (`ShowGrid3D = false` in
  game/_toolsettings/hammer/settings.txt), which also holds the other view settings a comparison needs.
- Hammer needs a mapper's definition as `.vdata` and `.vsmart` beside each other to compile it.

Port choices to know: a browser loads definitions and models asynchronously, so a job runs again when they arrive;
Hammer's crashes are avoided, not ported (each named at its place); isEditorView is the default launch's false (§8.1);
locators are saved with base attributes only and load as new nodes, as Hammer does.
