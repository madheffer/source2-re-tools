# ModelDoc document model and .vmdl format (modeldoc_editor.dll 20261124)

All addresses are modeldoc_editor_20261124.dll unless marked `tier0:` (tier0_20261112.dll in Ghidra; the 20261124
tier0 has the same 42 modeldoc format strings, so the upgrade table should be the same; not diffed).
[I] marks what is not recovered. Raw decompiles: kept only in the RE session's scratchpad.

## 0. Summary of the pipeline

```
open file  0x1805e2810  fs->ReadFile (vf 0xc8) into CUtlBuffer, stores file time (fs vf 0xc0) at doc+0x420
  -> 0x1805e24a0  LoadKV3(kv, &err, buf, format=&KV3ID modeldoc41 (0x181054130), "", 0)        [tier0 import]
       tier0 LoadKV3 -> tier0:0x1800e4480 ConvertKV3Format(file format -> modeldoc41) runs the upgrade chain (§2)
     doc+0x60++ (notification suppress), 0x1805deb50 (clear doc)
     KV3 load-transfer ctx (0x180af0440) with interfaces "CKV3TransferInterface_ModelDoc" (=doc) and
       "IModelDocExtraDataLoad" (= root-level "extra_data" array, vtable 0x181054228)
     0x1805e21d0  reads "rootNode" (polymorphic, 0x1805db020) -> node tree; validates; ensures singletons
     ctx status (ctx+8) == 1 -> ok, 0x1805de750 (post-load); else
       "Failed to unserialize document data from kv3 data:\n%s" (all logged errors joined), doc cleared,
       0x1805ddf80 (fresh singletons), new undo histories -> the document opens EMPTY.
save       0x1805e51c0 (to file) / 0x1805e50b0 (to buffer)
  -> 0x1805e4db0  builds KV3: { rootNode = <root node>, (rootNode.document_sub_type) } (extra_data: §3, never written)
  -> SaveKV3(encoding=text e21c7f3c-8a33-41c5-9977-a76d3a32aa0d (0x181054100),
             format=modeldoc41 {12fc9d44-453a-4ae4-b4d9-7e2ac0bbd4e0} (0x181054130), kv, &err, buf, flags=0)
     buf: CUtlBuffer::SetBufferType(text=true, CRLF=false); then fs->WriteFile (vf 0xd0); doc+0x420 = new file time.
```

## 1. File format facts

- Header: `<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:modeldoc41:version{12fc9d44-453a-4ae4-b4d9-7e2ac0bbd4e0} -->`.
  GUID bytes at 0x181054108 / 0x181054138 (3c7f1ce2 338ac541 9977a76d3a32aa0d / 449dfc12 3a45e44a b4d97e2ac0bbd4e0).
- tier0 also declares modeldoc41 with extensions `"vmdl;vmdl_prefab"` (tier0 record 0x1803a0548: {"modeldoc41",0,0,1,"vmdl;vmdl_prefab"}).
- `tier0 IsModelDocFormat` (0x1800ef310): a format is ModelDoc if its GUID is one of modeldoc0..modeldoc41 (table 0x180320680, 24-byte {name*, GUID}).
- Line endings / final newline (measured, 1,741 files under content/):
  - 1,738 modeldoc41 files: CRLF, **no final newline** (1,737) — one (`dkr_remix/.../boomer.vmdl`) has a final newline (hand edit / other tool).
  - The 2 modeldoc28 files are LF (written by other tools), the modeldoc36 one is CRLF/no-final-newline.
  - Code: the buffer is text-mode without the CRLF flag (0x1805e51c0 `SetBufferType(true,false)`); CRLF comes from the
    text-mode file write. Rule for the port: write LF internally, output CRLF, no trailing newline after the last `}`.
- Floats (measured): every one of 131,763 float tokens in the 1,738 modeldoc41 files equals the **shortest round-trip
  float32 representation, positional notation (never exponent), integral values get `.0`**, plus 465 `-0.0`.
  This single rule explains both "6 decimals" (39.094025, 74.56868, -0.047012) and "8–9 digits" (-0.46679688,
  0.00024414062, -0.0000008537736, 194887300.0). Float members are float32 (`(double)f` is stored in the KV3 double slot,
  e.g. WeightList 0x1806175b0 `*(double*)(kv+8) = (double)fVar1`), and 0.1f is written `0.1`, so the writer formats the
  value as float32-shortest. JS: `Math.fround(v)`, then shortest digits d with `Math.fround(parseFloat(d)) === v` (try
  toPrecision(1..9)), expand to positional, append `.0` if no '.'.
  **Correction (port check):** toPrecision rounds a tie up, the files round it to even as C printf does (2^-12 is
  written 0.00024414062, toPrecision gives …063). The port (`doubleKv3`, web/src/lib/kv3/kv3-text-write.ts) rounds the
  exact binary value ties-to-even; with it 1,737 of the 1,738 modeldoc41 files re-save byte for byte (the outlier,
  dkr_remix boomer.vmdl, differs before any float). Dotted keys are written bare (1,269 in the files); the one file
  that quotes them (workshop breakable_glass_01.vmdl) also has a non-shortest float (79.223099) and was not written
  by this editor build.
  [D 2026-12-23] The writer is tier0 FUN_1800d7b10 (header line FUN_1800d9470, keys FUN_1800d79d0 / FUN_180225020,
  strings FUN_180225330), ported in `web/src/features/modeldoc/kv3-text.ts`. A double that is a float32 value goes
  through V_FloatToString_NoExponent (0x18001f4a0), any other through V_DoubleToString_NoExponent (0x18001f570), both
  shortest round trip; nan / inf / -inf as words. So the float32 rule holds for float members only: a member kept as
  KV3 (`game_keys`, `event_keys`, `dynamic_attributes`, `chain`) keeps its double's digits (79.223099). Scalar arrays
  stay on one line up to 4 elements, longer ones are written 4 to a line. Strings escape only \t \n \" \\; the """ form
  needs KV3 format metadata, which the save arena (FUN_180ade8d0(…, 0)) does not have.

## 2. Load: format upgrades (tier0)

`tier0:0x1800e4480` (called from LoadKV3 via ConvertKV3Format 0x1800e3a40): if file format == requested, or the
requested format is the generic GUID (0x41b818518343427e / 0xb5f447c23c0cdf8c), nothing happens. Otherwise
0x1800e4050 finds a path through the registered converters (linked list head `tier0:DAT_1803d74d0`, node =
{from KV3ID*, to KV3ID*, fn, next}, registered by static initialisers 0x180002ba0..), then calls each fn in order; a
fn returning != 1 aborts with its message; no path -> "No valid format conversion from '%s' to '%s'"
-> editor: "Failed to load document kv3 data: %s" and nothing is loaded.

All upgraders walk **every table in the file** (depth-first iterator 0x180214f40/0x18021d440/0x180218fd0/0x1802154b0)
and match on `_class` (exact, case-sensitive strcmp), unless stated. Helpers: 0x180219ad0 GetMemberString(def ""),
0x180219550 GetMemberBool, 0x180219830 GetMemberFloat, 0x180218070 FindMember, 0x1802182a0 FindOrCreateMember,
0x18021f6e0 RemoveMember(name), 0x18021f660 RemoveMember(ptr), 0x180220d30 SetString, 0x180220a50 SetInt,
0x180220790 SetFloat, 0x180220500 SetBool, 0x1802208f0 SetFloatArray, 0x180220ed0 SetMember(copy kv),
0x180216210 ArrayAppend, 0x180216c90 copy table, 0x1800ef4d0(kv, class) RemoveAllNodesOfClass (recursive, removes
from arrays and tables), 0x1800ef360(root, class, create) find a direct child of rootNode.children by `_class`, append
`{_class=class}` if absent and create.

Steps that matter for real files (modeldoc28 x2, modeldoc36 x1 in content/):

| step | fn | change |
|---|---|---|
| 28→29 | 0x1800f7760 | ClothEffectAnimEvent: if `persistent` true → `operation = 1` (int) |
| 29→30 | 0x1800f7910 | AnimEvent with event_class `AE_CL_CLOTH_STIFFEN`: event_keys.`Speed` (float) removed, written as `SpeedIn` and `SpeedOut` (same value) |
| 30→31 | 0x1800f7be0 | remove every node of class IKLock, IKRigSimple, IKRigBiped, IKRigBug, BaseIKRig, IKChainOld, IKRuleGround, IKRuleFollowAnimation, IKRuleDebug, BaseIKRule |
| 31→32 | 0x1800f7ca0 | AnimForceBonePosition: vector `rotation_xyz` [x,y,z] → `rotation` = [y, z, x] (float array of 3, flags 0x22; from the stack layout: out[0]=local_b8=in[1], out[1]=local_b4=in[2], out[2]=local_b0=in[0], i.e. x=roll moved last as pitch/yaw/roll), remove `rotation_xyz` |
| 32→33 | 0x1800f7ea0 | AnimEvent event_class `AE_CL_BODYGROUP_SET_VALUE` or `AE_SV_BODYGROUP_SET_VALUE` → `AE_BODYGROUP_SET_VALUE` |
| 33→34 | 0x1800f8090 | AnimForceBoneScaleLerp / AnimForceBoneScaleSet: start/peak/tail/end_frame (ints, each clamped ≥ previous, start ≥0) + start_scale (def 0) + peak_scale (def 1.0) → new `curve` table {m_spline:[{x,y}...], m_tangents:[{m_nIncomingTangent,m_nOutgoingTangent}="CURVE_TANGENT_LINEAR"...], m_vDomainMins=[start, min(start_scale,0)], m_vDomainMaxs=[end, max(1, peak_scale)]}; points: if start_scale==peak_scale or start==end → (start,start_scale),(end,peak_scale); else (start==peak ? (peak,peak_scale) : (start,start_scale),(peak,peak_scale)), then (tail,peak_scale) if tail≠peak, then (end,start_scale) if end≠tail or only one point so far. Removes start_frame, peak_frame, tail_frame, end_frame, start_scale, peak_scale, lerp_curve (only when all four frames exist is the curve built; the keys are removed anyway) |
| 34→35 | 0x1800f8dc0 | morph lists: MorphCombinationShapeList / MorphDominanceList nodes → `_class="Folder"`, name = old class if empty; MorphStereoControlList / MorphControlPairList / MorphIncrementalControlList under MorphRuleList are copied into MorphControlList.children as `Folder` (name = old class if empty; `disabled=true` if MorphRuleList.disabled) and removed from MorphRuleList; every MorphIncrementalControl gets `incremental_shapes` array of its MorphIncrementalShape children (copy, `_class` removed) and those children are removed; every MorphDominator gets `suppressed_shapes` from its MorphSuppressedShape children likewise. MorphControlList/MorphRuleList are created under root if missing (0x1800ef360 create=1) |
| 35→36 | 0x1800f9c90 | BreakPieceExternal/BreakPieceEmbedded: `spawn_entity` = "ragdoll" if `is_ragdoll` else "prop_physics"; `ragdoll_applies_bind_pose_root = false` |
| 36→37 | 0x1800f9ee0 | IKChain: key `"m_DefaultSolverSettings.m_SolverType "` (trailing space!) → `m_DefaultSolverSettings.m_SolverType` (same string) and, by table 0x180320aa0, `m_DefaultSolverSettings.m_EndEffectorRotationFixUpMode` = "MatchTargetOrientation" for IKSOLVER_Fabrik and "None" (0x1803201a0) for IKSOLVER_Perlin/TwoBone/DogLeg3Bone/CCD [D 2026-12-23: FUN_1800f9ee0; the first matching name writes the mode and ends the loop, an unknown solver writes none]; old key removed. Class match is a prefix compare of 8 bytes "IKChain\0" |
| 37→38 | 0x1800fa190 | BreakPieceExternal/Embedded: `inherit_owner_joints` true → `physics_joint_modification_mode = 1`; key removed |
| 38→39 | 0x1800fa3b0 | PhysicsMeshFile: maxMeshVertices, qemError, small_element_threshold, thin_element_threshold moved into table `simplification_params` |
| 39→40 | 0x1800fa670 | MeshSimplify: targetTrianglePercent, targetError, attributeAware, normalWeight, uvWeight, jointWeightWeight, colorWeight, lockBorder, removeSmallComponents, smallComponentSize, weldVertices, weldPositionTolerance, visualizeEdges (table 0x18039b440) moved into `simplify_params`; LODGroup: string array `meshes` → `mesh_references` = [{mesh_name = s}...], `meshes` removed |
| 40→41 | 0x1800faa10 | any table with `regularize`: if true → `regularization = "normal"` (string set on FindOrCreate member); `regularize` removed |

Older steps (summarised from the strings each function uses; port only if pre-28 files must load):
0→1 0x1800ef680 CommandProcedure→CommandProcedureList; 1→2 0x1800ef940 physics shapes surface_prop/collision_prop "default";
2→3 0x1800efbe0 Animation→AnimFile (+looping from loop); 3→4 0x1800efda0 PhysicsFileReference→PhysicsFile;
4→5 0x1800eff00 SequenceMarkup/AnimProxy → SequenceMarkupList/AnimationList; 5→6 0x1800f02b0 AnimFile sequence_name/anim_name, AnimProxy;
6→7 0x1800f06d0 BlendList→AnimationList; 7→8 0x1800f08e0 AnimProxy/1DBlend/Anim/EmptyAnim anim_name;
8→9 0x1800f0b50 AnimDelta → AnimFile+Subtract (anim_name_a/b, composite, delta, frame); 9→10 0x1800f15b0 PhysicsFile recenter_on_parent_bone;
10→11 0x1800f1720 class renames (Align→AnimAlign, LinearDelta→AnimLinearDelta, Subtract→AnimSubtract, IkLockLocal→AnimIkLockLocal,
AnimLayer→AnimLayerBase, AddLayer→AnimAddLayer, BlendLayerBase→AnimBlendLayerBase, BlendLayer→AnimBlendLayer,
BlendLayerPoseParam→AnimBlendLayerPoseParam, AutoLayer→AnimAutoLayer, CycleOverride→AnimCycleOverride, SmoothLoop→AnimSmoothLoop,
StartLoop→AnimStartLoop, Offset→AnimOffset, IKRig→BaseIKRig, PhysicsBoneMarkup→PhysicsBodyMarkup, AnimCommonParams→AnimBaseParams);
11→12 0x1800f1a60 PhysicsFile shapeType → PhysicsMeshFile/PhysicsHullFile (faceMergeAngle, maxVerticesPerHull→maxHullVertices);
12→13 0x1800f1e50 cloth_collide physics shapes → ClothShapeList ClothShapeCapsule/Sphere; 13→14 0x1800f2810 BreakPiece is_debris/health/game keys → BreakCommand;
14→15 0x1800f2d00 BreakPieceEmbedded physics children, PhysicsHullFromRender; 15→16 0x1800f3220 (1,197 lines) GenericGameData prop_data/ explosive/ cables/ particles keys and AE_* event keys rewrite;
16→17 0x1800f4bb0 BodyGroup meshes → children; 17→18 0x1800f4f60 remove BentNormalData; 18→19 0x1800f4f80 GenericGameData breakable_model/skin/count;
19→20 0x1800f51f0 GenericGameData prop_data keys (ai_model_info, carry_type, explosion_*, physicsmode, multiplayer_break);
20→21 0x1800f5db0 BreakPiece placement_bone/attach → placement_mode; 21→22 0x1800f6030 IKChain→IKChainOld; 22→23 0x1800f61b0 IKRig* to root;
23→24 0x180065340 no-op (`return 1`); 24→25 0x1800f6670 WeightList master_morph_weight; 25→26 0x1800f6800 RenderMeshFile RemoveBoneAndChildren bone_name→bone_names, VSNAPFile;
26→27 0x1800f72f0 PreviewPresetList → DynamicConfigList (PreviewPreset); 27→28 0x1800f7490 AnimEvent AE_NPC_START_POWERED_RAGDOLL pose_control bool → pose_control_type "AbsolutePoseControl"/"NoPoseControl".

## 3. Load: KV3 → node tree

- Root (0x1805e21d0): root table must be a table ("Class data is a '%s', not a table"); `rootNode` read polymorphically
  (0x1805db020). Missing → "No root node - malformed document?". Then: every node's parent pointer (+0x50) is set
  recursively (0x1805f8b00/0x1805e56f0); doc+0x3b8 |= 7; AddNode validation of the whole tree 0x1805dbca0(doc, root,
  &err, 0, 2) (below); on success 0x1805ddf80 (ensure singletons), root->vf81 (0x288), 0x1805dfd30 for each child.
- Polymorphic node read 0x1805db020: null KV → no node. `_class` missing/empty → error "Tried to load a polymorphic
  pointer with no '_class' key". Factory: 0x1805f5ea0 → 0x180b827a0 hashes the name (**lower-cased**, MurmurHash2 m=0x5bd1e995,
  seed = len ^ 0x31415926) → 0x180751420 linear search of the type registry (count DAT_1819552a8, array DAT_1819552b0;
  descriptor +0 = name hash) → descriptor+0x40 factory, unless descriptor+0x134 == 2 (abstract base: AnimMarkupCurveBase,
  BreakPiece, BaseParametricMeshOp, BasePhysicsShape, BaseTextureGenerator, PhysicsFromRender, Primitive) → null.
  So `_class` is case-insensitive; friendly names with spaces are simply the registered names (descriptor +0x8).
  Unknown/abstract `_class` → error "Failed to allocate an instance of class '%s' (type '%s')" (level 2) → **the whole
  load fails** (ctx error sink 0x180af0b40 sets status 0 on level 2) and the document opens empty with the message.
  The null child is also removed from the children list at the end of 0x1805f5ed0.
- Node load = vtable slot 53 (+0x1a8); base CModelDocNode::Load 0x1805f5ed0, in this order:
  `name` → node+0xa0 (CUtlString), `note` → +0xb0, `children` (0x1805f1740, polymorphic array) → +0x78/+0x80,
  `dynamic_attributes` (KV3 table copy) → +0x90; then every attribute of the slot-7 list (vf7 +0x38) in order:
  t = attr->vf13(+0x68) (the attr's transfer object, at attr+0x290 / +0x298 depending on the template);
  if t->vf2(+0x10) [= !(attr.flags & 4)] → t->vf1(+0x08) load.
  Missing keys: base keys get the null-KV value ("" / empty list / empty table). Typed attribute load
  (bool example 0x1801988c0): key present → convert (0x180ae4f60 for bool) and set through the accessor; key **absent →
  attr->vf34 (+0x110) "reset to default"** (bool 0x180198eb0, string 0x180197ed0): value := metadata default variant
  (attr vf11 +0x58; 0x180139870 returns empty for these templates) else dynamic default fn (attr[0x30]/[0x31] member
  fn on the node) else the **static default stored in the attr object** (bool at attr+0x91, string at attr+0x98).
  So a missing key does NOT keep the C++ constructor value; it takes the attribute's default.
  Unknown keys are never looked up → silently ignored (and dropped on the next save).
- Class overrides of slot 53 call the base first, then read their extra keys (or fix legacy defaults):
  RenderMeshFile family 0x18061f000 / PhysicsHull/MeshFile 0x180698b00: `import_filter` (0x180623190: exclude_by_default bool, exception_list strings);
  GenericGameData/BreakCommand 0x1805d8910: `game_class` (string), `game_keys` (KV3 table copy);
  MaterialGroup 0x180792340 / DefaultMaterialGroup 0x180792440: `remaps` (+ use_global_default, global_default_material);
  WeightList 0x1806173a0: default_weight, weights[{bone,weight}], master_morph_weight, morph_weights[{morph,weight}];
  AnimEvent 0x1807bf880: `event_keys` table; 1DBlend 0x1807624d0: poseParam, blendList; 2DBlend 0x180765730;
  LookAtChain 0x18078ffa0; IKChain 0x180610be0 (flattened schema keys, see §5); Root 0x180753280: `importer_notes`;
  BreakPiece* 0x18064e8b0: if `render_color_mode` absent → +0x120 = 1, if `material_group_mode` absent → +0x124 = 1
  (legacy files); PhysicsJoint_* 0x18071e040: if node vf82 and `motion_resistance` absent and `friction` present and
  friction(+0xec) != 0 → +0xe4 = 1; PhysicsShapeList 0x180604330: `body_order` absent → +0xbc = 0. Full list of
  overriders (slot 52/53 pairs) in §5.
- AddNode validation 0x1805dbca0 (also used by edits, messages identical): "Invalid node type: %s"; "Cannot add node
  before root: %s" (first node must be RootNode, 0x180753130); "Node '%s' not allowed in this document type (%s)"
  (descriptor+0x130+subtype byte, all 387 classes allow subtype 0); singleton already present → "Cannot add multiple
  instances of singleton node type: %s"; invalid name (0x1805f6c10) → "Node cannot be added with invalid name: %s";
  a name already used in the descriptor's namespace (+0x48) is made unique (0x1805e1060 + rename 0x1805f8980) when
  neither node is flagged by 0x1805f5b90, otherwise "Cannot add node with duplicate name: %s (Namespace '%s')". Recurses
  into children that pass child->vf35 (+0x118).
  [D 2026-12-24] On load a second singleton of a class is not registered, but it stays in the tree and is saved with its
  children (0x1805f6420), as in the port. The unique name on load is ported (`loaded-names.ts`); names compare without
  case (0x1805e0b70, 0x18005a9e0). An unknown or abstract `_class` makes Valve's whole load fail (0x1805db020,
  0x1805e24a0); the port opens the file and keeps the node.
- Singletons (descriptor+0x134 == 1; 44 classes: RootNode, PrimarySelectionSet, and every *List / ScratchArea /
  Skeleton / Softbody / IKData ...): 0x1805ddf80 creates each missing one (0x1805de370) after load and for a new doc.
- `document_sub_type` is written on save but **never read** (only one use of its hash 0x6a0a89f8, in save);
  doc+1000 (byte) has one value: 0 = "ModelDocSubType_None" (0x18076cc20; anything else prints "INVALID SUBTYPE!").
- `extra_data` (root level, array) is optional: written only when an IModelDocExtraDataSave user appended to it
  (0x1805dc860 returns the index). Not present in any content file. [D 2026-12-23] No node uses
  it: the hashes 0x43ea55f0 (save) and the load one occur only in FUN_1805e4db0 / FUN_1805e24a0, in this DLL and in every
  other DLL that links the library, so the array is never written and one in a file is dropped on save.

## 4. Node creation and defaults

- Factory: type descriptor (slot 31 of the node vtable, KV3 `_class` at +0x8) +0x40 = factory fn; descriptor +0x134:
  0 normal, 1 singleton auto-created, 2 abstract (not creatable).
- Attributes: slot 7 builder (base 0x1805f4b20) appends static attribute objects (magic-static, built once) to a
  CUtlVector<IBaseToolAttr*>; derived builders call the base first (e.g. CModelDocRoot 0x180752830 → 0x1805f4b20 then
  model_archetype, primary_associated_entity, anim_graph_name). Attr object layout (CConcreteToolAttrGetSet<T,Node>):
  +0x08 key, +0x10 owner class, +0x18 lib, +0x20 help id "modeldocattr.<Owner>.<key>", +0x38 display name,
  +0x60 metadata KV3 (0x180b02c50 sets keys such as `animgraph_incompatible`), **+0x80 flags** (0x180b02c40 ORs),
  +0x88 accessor (get/set), static default at a type-dependent offset (bool +0x91, CUtlString +0x98),
  dynamic default member fn at attr[0x30]/[0x31] (bool) / attr[0x31]/[0x32] (string), custom IsDefault fn after it,
  transfer object at +0x290 (bool) / +0x298 (string) with vtable (bool: 0x1810564a8):
  slot0 save 0x180198aa0, slot1 load 0x1801988c0, slot2 "transfers" = !(flags&4) (0x180193890),
  slot3 "skip-if-default capable" = flags&8 (0x180193880), slot4 → attr vf49 (+0x188) "don't save" (0x180193840).
- Flags seen: node_name 7 (bit 4 = not transferred as an attribute; written by the base as `name`), disabled 9,
  anim_graph_name 8. Bit 8 = omit when equal to default. Measured: anim_graph_name is present in only 58/1,741 files
  (all `""`, older builds), `disabled` only when true.
- Extracting defaults by emulation: run each class's slot-7 builder (straight-line code over magic statics; only
  allocations, CUtlString::Set, 0x180b02c40, 0x180b02c50, atexit) and read, per attr object: flags (+0x80), static
  default (+0x91 bool / +0x94 4, 8 and 12-byte values / +0x98 string, vector, curve; tools/re/modeldoc_defaults.py), and whether a
  dynamic default fn is set. The *constructor* value (what a newly created node shows) comes from the factory
  (descriptor+0x40) + the attr's getter (accessor at attr+0x88, vf0 (+0x00) returns the value pointer given the
  CModelDocAtom context {node, "CModelDocAtom", 0x5801818e, node, node+8}). The two can differ; load-with-missing-key
  uses the attr default, New uses the constructor. Emulated by tools/re/modeldoc_defaults.py
  (FUN_180752050): no class constructor differs from the attr default in the 1,307 attributes (MODELDOC.md).

## 5. Save: serialization order and rules

- Document (0x1805e4db0): `rootNode` = root node (0x1805db230: polymorphic write; null → KV3 null), then
  `rootNode.document_sub_type = "ModelDocSubType_None"` appended **last inside rootNode**, then root-level `extra_data`
  only if non-empty. Double writes log "Double-save to Member '%s'".
- Polymorphic write 0x180af1410(ctx, kv, mode, class): mode 2 = make table + `_class = <descriptor +0x8 name>` first;
  mode 1 = plain table (used for import_filter, remap entries); mode 3 = null.
- Node save = vtable slot 52 (+0x1a0); base 0x1805f6420, in this order:
  1. `name` only if non-empty; 2. `note` only if non-empty (Root also gets `importer_notes`, see below);
  3. `dynamic_attributes` only if the table has members (copy of node+0x90);
  4. `children` array, created lazily at the first child that is saved; a child is **skipped** when it came from a
     prefab (child+0x60 != 0), or when its class is a singleton (+0x134 == 1) with no children and child->vf74 (+0x250)
     false (base 0x1805f8b10 = has children; overrides: AnimationList 0x180604690 (+0xb8 default root bone name
     non-empty), BoneMarkupList 0x1806046d0 (vf73), PhysicsShapeList 0x180604700 (+0xba or 0x180603440),
     Softbody 0x180604740 (any non-zero setting), SoundeventList 0x18091b080). So empty list nodes vanish on save.
     Each child: `_class` then the child's slot 52.
  5. every slot-7 attribute in list order: t = attr->vf13; if t->vf2 (not flag 4): if t->vf3 (flag 8) and
     attr->vf33 IsDefault (+0x108; bool 0x180199110, string 0x180198140) → skip; else if !t->vf4 → t->vf0 write.
     IsDefault: attr byte +0x178 (bool) / +0x180 (string) set → treated as default (never written) [D 2026-12-24: never set.
     All 766 attribute constructors store 0 (e.g. 0x18019bac0), no other store at these offsets is on an attribute, and the
     attributes' vtables are written by the constructors alone, so none is made by a copy];
     custom fn → its answer; else compare current value with the dynamic default fn's value or the static default,
     then the metadata default variant (vf11) / vf10 / vf14 helpers.
  6. class extras (overrides call the base first, so their keys come **after all attributes**).
     Flag-4 attributes whose member a class key holds: IKChain (load 0x180610be0, save 0x180611230), AnimConstraintDotToMorph (0x180948be0,
     0x1809640b0), PoseSpaceMorph (0x180961f20, 0x1809642b6), PoseSpaceBone (0x180961bd0, 0x180949180), IKJointConstraint_Hinge (0x180682710,
     0x180682970: radians in the file, degrees in the row; an old file's degrees are converted). `private-attrs.ts` fills the rows from those
     keys and writes an edit to them; an attribute key of a flag-4 attribute is never written.
- Value encoding (transfer slot0): bool → KV3 bool (type 2 sub 0xd); float → double holding (double)float (type 5 sub 0x18);
  strings → string (flag 0x1a); vectors → float arrays. [D 2026-12-23] All 800 CConcreteToolAttrSaveLoadHelper<T>
  instances enumerated by RTTI (slot 0 save, slot 1 load); the list per T, the conversions of the loads and the port are
  in `web/src/features/modeldoc/attr-types.ts`: int 0x180199960, uint 0x18079e630, float 0x180195a50, bool 0x180198aa0,
  string 0x180197af0, Vec2 0x18068e570, Vec3 / QAngle / DegreeEuler 0x180193700, Color 0x1805cf830 (3 ints when the alpha
  is 255, else 4), enums by name (50 save tables equal the catalog's choices in value order; a value outside the table
  as an int; an unknown name loads as the setter's fallback, 51 of 51), string arrays 0x1806194c0 / 0x1801c92d0. Second
  check [D 2026-12-23]: members (FUN_180ae29e0) and `_class` (FUN_180b827a0) are found case-blind and saved in their own
  spelling; `name` / `note` load as text (FUN_180ae3840) and are saved only when non-empty, `dynamic_attributes` only with
  members; an array, table or blob in a string is ""; integers keep their 64 bits (`kv3-exact.ts`). Structs,
  arrays and the curve [D 2026-12-23] (`attr-structs.ts` has the functions per type, `attr-curve.ts`): a struct is a plain
  table of all its members in its own order, unknown keys dropped; a missing member loads from the null KV3 (0, "", false,
  empty), not from the attribute's default, except in CRenderMeshSimplifyParams (default object 0x180819b50). Some keys are
  not the attribute's name: MorphIncrementalShape `shape` (morph_shape), RbfBoneStruct `name` (bone_name), TestStruct
  `m_Int`, `m_Str`, `m_IntArray`, `m_TestEnum`, `m_EnumArray`. A value that is no array loads as an empty one. The curve
  (0x180ef9450 / 0x180ef9c90) recomputes its slopes from the tangents after the load (FUN_180efa0d0).
  KV3 multi-line string flag (bit 1) is set on `importer_notes` (0x180753370, 0x180aeb5a0(kv, flags|1)) only when the
  value has format metadata (0x180ae6980); a save has none, so the notes are written as one escaped string.
- Classes with their own slot 52/53 (keys written after the attributes, in this order):

| classes | save / load | extra keys |
|---|---|---|
| RootNode | 0x180753370 / 0x180753280 | `importer_notes` (only if non-empty, multi-line flag) |
| RenderMeshFile, RenderMeshAppendFile, RenderMeshAppendRenderMesh, GeoCacheMeshFile, GroomMeshFile, DistanceFieldFromFile, PrecomputedTransmissionFromFile | 0x18061f150 / 0x18061f000 | `import_filter = { exclude_by_default, exception_list = [..] }` (0x1806232b0 / 0x180623190) |
| PhysicsHullFile, PhysicsMeshFile | 0x180698c50 / 0x180698b00 | `import_filter` (same) |
| GenericGameData, BreakCommand | 0x1805d8ae0 / 0x1805d8910 | `game_class` (string, always), `game_keys` (table copy, always) |
| MaterialGroup | 0x180792940 / 0x180792340 | `remaps` (array of plain tables, 0x180792220/0x180790600) |
| DefaultMaterialGroup | 0x180792990 / 0x180792440 | `remaps`, `use_global_default`, `global_default_material` |
| WeightList | 0x1806175b0 / 0x1806173a0 | `default_weight`, `weights = [{bone, weight}]`, `master_morph_weight`, `morph_weights = [{morph, weight}]` (maps flattened by 0x180616e20 and sorted by 0x180615460, std::sort with strcmp(a.name, b.name) < 0 on the bytes [D 2026-12-23]) |
| AnimEvent | 0x1807bf980 / 0x1807bf880 | `event_keys` (table copy) |
| 1DBlend | 0x1807626a0 / 0x1807624d0 | `poseParam`, `blendList` |
| 2DBlend | 0x180765b30 / 0x180765730 | `row_pose_param_name`, `col_pose_param_name`, `row_weight_list`, `col_weight_list`, `blend_anim_list` |
| LookAtChain | 0x1807900f0 / 0x18078ffa0 | `lookat_chain` |
| IKChain | 0x180611230 / 0x180610be0 | `m_bDoBonesOrientAlongPositiveX`, `m_DefaultSolverSettings.m_nNumIterations`, `.m_SolverType`, `.m_EndEffectorRotationFixUpMode`, `m_DefaultTargetSettings.m_Bone`, `m_DefaultTargetSettings.m_TargetSource`, `m_Data.m_DefaultTargetSettings.m_AnimgraphParameterNamePosition`, `m_Data.m_DefaultTargetSettings.m_AnimgraphParameterNameOrientation`, `m_Data.m_EndEffectorFixedOffsetAttachment`, `m_Data.m_bParentJointRequiresAlignment`, `m_bUseNewPoleVectorForAxis`, `"m_PoleVectorForAxis "` (**trailing space in the key**) |
| also overridden (not decompiled here) | | Anim/AnimCrossfade/ClothCollisionGroup/ClothProxyMesh/VSNAP 0x18062c020+0x18062c010 (= base thunks), Cloth* 0x180774820, AnimConstraint*PoseSpace* 0x18089c8c0, AnimFile/Reverse/GeoCacheAnimFile 0x180637be0, BreakPieceSimpleParticles/ClothProxyMeshFile 0x1807e8750, (Primary)SelectionSet 0x1805e8ed0 (`nodes`), ClothChain 0x18064fb70, ClothRigidCloudCluster 0x18076e2a0, ClothSelfCollisionCluster 0x1806521b0, ConfigElement_RandomColor 0x18074cc50, ExtractMotion 0x1807793f0, IKJointConstraint_Hinge 0x180682970 / _Plane 0x180684040, ImportedCloth 0x180653900, MeshModifier_MaterialReplace 0x180792b20, MeshOpReplaceMaterial 0x1806f5430, MeshOpSelectByLasso 0x1806f5480, MeshSortOptions 0x180795170, MovementSettings 0x180795d40, PhysicsShape_Hull 0x1807fdae0, PhysicsShape_Mesh 0x1808eb190, RawGameKeys 0x180882f90, ScaleSet 0x1807a2890, VSNAPFile 0x1806a2cd0 |

- Keys in content files that **no code in this build reads or writes** (strings absent from the DLL): `collision_tags`,
  `fade_min_dist`, `fade_max_dist`, `enable_collision_with_parent`, `m_Data.m_DefaultTargetSettings.m_Bone` (current
  key is `m_DefaultTargetSettings.m_Bone`). They are leftovers of older editor builds: ignored on load, dropped on save.
  A byte-exact re-save of such files is therefore not what Valve's editor would produce.
- The coordinator's "not in any slot-7 list" root keys model_archetype / primary_associated_entity / anim_graph_name
  ARE slot-7 attributes of CModelDocRoot (builder 0x180752830; also in out/modeldoc_attrs.json) — (port check: docs/data/modeldoc_nodes.json has all three under RootNode; nothing was dropped.)
  anim_graph_name has flag 8 (omitted when default).
- `name`: attribute key is `node_name` (flags 7: not transferred); the base save/load writes it as `name` (+0xa0).

## 6. Undo

- Not the datamodel CUndoManager (those CUndoAttribute*/CUndoManager strings belong to linked-in DME code). ModelDoc uses
  the tool-framework `CUndoHistory` (vtable 0x181266080, ctor 0x180bda0d0(obj, a, maxSteps) — max clamped to [1, 10000];
  CModelDoc creates two: doc+0x3c8 and doc+0x3d0, size 100, linked to each other with 0x180bdba50(h, flag, other)).
- Recording is memento-based per node: before a node changes, `0x1805f6b40(node)` (PreChange) → current history
  (0x1805e1470) → 0x180bdaf30(history, node+0x40 IUndoable): if no step is open one is begun (0x180bdb450) and ended
  (0x180bdb8c0, auto step), the IUndoable is added once per step (0x180bdba60 dedupe), as an element 0x180bd9fc0 type 0
  = {undoable, CreateUndoCopy() (IUndoable slot0 0x1805f8ba0: new node of the same class via the factory + CopyFrom
  vf68 (+0x220) flags 3), parent IUndoable (slot8 0x1805f8c80), index in parent (slot10 0x1805f8c30)}; types 1/2 store
  parent+index only / the undoable only (add / remove). Restore = IUndoable slot1 0x1805f8b40 → CopyFrom(copy, 3).
  Then the doc is notified 0x1805e2910(doc, node, 8) (ModelDocEvent_NodesModified_t).
  [D 2026-12-24] The selection set is such an undoable too: a selection made without a step of its own is recorded in the
  newest step (0x180bdaf30), and undoing a step that holds no selection leaves the selection alone (0x180bdbe50).
- Undo step = 0xc0-byte entry: label char[0x80] at +0x24 (V_strncpy), id from a global counter (DAT_1816f5904),
  merge key string at +0xa8 + KV3 data at +0xb0: begin with the same non-empty key as the last step merges into it
  (continuous edits / drags). Menu text "&Undo: %s" / "&Redo: %s" (0x18012a690), "Disable Undo/Redo".
- [D 2026-12-23] Step labels. A labelled step is made only by 0x180bdb400(history, label, key), which begins and ends it
  at once (later changes join the newest step); 0x180bdb080 / 0x180bdb270 (element types 1 / 2) and 0x180bdaf30 make an
  unlabelled one only when the history is empty. All its ten callers pass key 0 (`xor r8d, r8d`), as do the other
  callers of 0x180bdb450: **ModelDoc never merges steps by key**. The step is there before the command works, so it stays when
  nothing changes (`modeldoc-history.ts` pushStep); only a wizard's empty step is dropped (0x1805e3ae0). Nine of them are the tool attributes' BeginUndo (0x1800502a0 …
  0x180089be0, label from the manipulator: "Transform", "Move point", "Adjust Radius", "Adjust DegreesMinMax",
  "Set Direction", "Manipulation"); the tenth is FUN_1805e2a30(doc, format, …), 189 call sites, every label read
  from the code:
  - node menu / outliner: Delete Nodes · Delete Child Nodes · Duplicate Nodes · Mirrored Duplicate Nodes · Enable · Disable ·
    Select Nodes In Set · Add Attribute: %s · Add %s · Add Node · Group Into Folder '%s' · Rename node %s · Replace nodes with
    %s · Change node subtype to %s · Edit note · Select From Outliner · Outliner Reparent · Outliner Drag Before · Outliner Drag
    After · Change Archetype / Associated Entity / Anim Graph: %s · New Anim Graph · New Anim Graph 2 · Paste · "%s %d Node%s"
    (0x180230f60) · Add Prefab Reference · Move Into Prefab · Flatten Prefab · Create One of Every Node · Import · wizards: their name ("%s")
  - selection: Select · Lasso select · Deselect All · Deselect Nodes · Go To Node: %s · Select From Timeline · Timeline Edit ·
    Timeline Activate
  - fixes: "Fix: " + Add eyes attachment · Add eye data · Add eye data and eyes attachment · %s Create: %s · %s Enable Node And
    Parents: %s · Add pose param '%s' · %s Create Default BodyGroup: %s · %s Create Default BodyGroupChoice · Add Mesh %s To %s
    BodyGroup Choice 0 · Reset Mesh Filter · Set Scale To 1.0 · Add prop_data · Remove prop_data
  - import filter: %s %s (Include / Exclude) · Include / Exclude / Solo-Include / Solo-Exclude %s · Include All · Exclude All · Reset
    Filter · Toggle Exclude By Default · Paste Import Filter · Match Filter Results
  - weights / scales: Modify Weight (%s) · Modify Weight List · Feather Weights (%s-%s) · Clear Weights · Include / Exclude
    Children · Include Bone (%s) · Include / Exclude Bone Children (%s) · Modify Scale (%s) · Modify Scale List · Modify Root Offset ·
    Clear Scales
  - blends: Change 1DBlend choice · Change 1DBlend weight[%d] %g -> %g · Remove / Add 1DBlend choice · Change 1DBlend Pose Param:
    %s · Removing row / col %d · Insert row / col before row / col %d · Append row / col after row / col %d · Expand By One · Change
    2DBlend Row / Col Pose Param: %s · Change row / col %d weight, %.2f -> %.2f · Change anim @ %d, %d, %s -> %s · Match Frame Counts
    On %s(%s) Animations
  - animation: Edit Animation Slice · Add Anim Hold · Del Hold :: %d · Hold %d :: %d, %d was %d, %d · Add / Change / Remove Motion
    Frame (%d) · Zero Extent · LookAt Chain Bone / Weight Changed · Add / Remove LookAt Chain Item
  - movement: Add / Remove Speed · Speed Changed · Speed Name Changed · Speed Range Enable Toggle · Speed / Stop Distance / Hop
    Distance Range Changed · Start Distance · Min Turn Radius · Gait Speed Enable · Use Crouch Speeds · Use Smooth Paths ·
    Spring Constant · Max Tension · Sharp Start Angle · Min Idle Turn Angle (each + " Changed")
  - materials: Toggle Global / Single Replacement · Set Global Replacement Material · Set Single Override Material · Modify material
    group · Remove remap from material group · Remove material from group
  - cloth: Change Cloth Chain · Change Imported Cloth · Change Cloth Self-Collision Cluster · Change Cloth Rigid Point Cloud
    Cluster · Add Node to %s · Add Nodes to list
  - mesh ops, preview: Fit Vertex Transform Bounds to Parent / Selection / Model · Fit bounds to selection · Pick MeshID '%s' ·
    Duplicate Faces Reset Pivot · Vertex Translate Reset Pivot · Create Attachment From Vertex · Mirror · Get Pose From Game · Build
    Ragdoll · Set LOD Threshold From Camera (%.2f) · Set EditorCamera from Viewport · Set EditorCamera Preset
  - Worksheet Attribute Change · Find And Replace · Bone Merge Tool: Add, Merge, Remove, Clear
  Port: every label its commands use is in this list with the same text; the ones it lacks belong to commands it does not
  have. "Select Nodes In Set" had no step of its own; it has now (`node-menu-actions.ts`).

## 7. Prefabs, templates, child documents, New

- `Prefab` node (CModelDocPrefab, builder 0x18074fda0, attrs node_name, disabled, target_file (+0xc0)) lives under the
  singleton PrefabList. The target file is loaded into the doc's prefab cache (node+200 → 0x1807a88f0 / 0x1807a8b70)
  and its nodes are instanced into this document (0x180750ad0 → 0x18074f110, recursive copy 0x1805de1b0, owner link
  0x1805f73b0); nodes owned by a prefab have node+0x60 set and are not saved (§5). Errors: "Prefab target file '%s' not
  found" (0x180750a20), "Failed to load prefab target file '%s'", "Child of a prefab must be a clone of a source node" /
  "Node is not a valid under the prefab's parent" (0x180750f00). Commands: AddPrefabReference, CreatePrefabFromSelection
  ("Create Prefab Model", saves selection to *.vmdl_prefab, "\prefabs" folder), CollapseSelectedPrefabs ("Flatten Prefab"),
  OpenSelectedPrefabs, wizard_flattenallprefabs. `.vmdl_prefab` is the same modeldoc41 KV3 format. [I] details of the
  instancing (which attributes the instance may override) not read.
- `.vmodel_template` appears only in file-dialog filters ("Model Doc Files (*.vmdl *.vmdl_prefab *.vmodel_template)",
  0x1802001e0) and AssetBrowse(vmodel_template); `modeldoc_prefab_asset` string at 0x1802001e0. [I] no template loader found: nothing else in this DLL names
  the extension. How a `.vmodel_template` opens was not tried.
- ChildDocumentList / ChildDocument: plain singleton list + node with only base attrs. [D 2026-12-23]
  Vtables 0x18111e0d8 / 0x181059f90 against the base's 0x181055ac0: the list has only its type slots; ChildDocument also
  adds the widget "ChildDocumentViewer" (0x1807694d0), frees and copies the embedded document at +0xb8 (0x180768e40,
  0x180768fb0). Save (+0x1a0) is the base's: no key of its own.
- New document: doc cleared and 0x1805ddf80 creates every singleton (RootNode first via the registry order) → saving
  a new doc writes `rootNode = { _class = "RootNode" model_archetype = "" primary_associated_entity = ""
  document_sub_type = "ModelDocSubType_None" }` (empty lists, `children`, `name`, `disabled=false`, `anim_graph_name=""`
  all omitted). Default file name "untitled" (0x180225712). [D 2026-12-23] Read, not
  emulated: FUN_1805ddf80, 0x1805f6420 (the `children` array is made at the first child written), 0x180752830 (flags 0
  for the two asset names, 8 for anim_graph_name), FUN_1805e4db0, the vf74 overrides.
- Legacy models: "This is a legacy model, it must be upgraded to modeldoc before editing." (0x180201200).

## 8. Save and compile

- 0x1802268a0: save first (0x180225f60) unless clean; then a KeyValues `compiler_hints` {`_ModelDocCompileProgressListener`
  = ptr, `_ModelDocEditorDocument` = ptr, `SuppressVNotifyMessages` = 1} and asset->vf17 (+0x88)(2, hints, 0, &errors, 1)
  on the editor's asset object (this+0xbf8) — an in-process asset compile (resource compiler via the asset system;
  "resourcecompiler.dll" string 0x180f43920). Result: "Compile succeeded" / "Compile failed" (0x18022b3d0 states 5/4),
  ModelDocEvent_DocumentCompiled_t. Dependent assets: 0x180226d40 ("Compiling dependent assets", "Compiling Asset: %s").
  Commands: SaveAndCompileIfNeeded, SaveAndForceCompile, SanityCheckCompileState, "Debug Compile Steps..." (CQModelDocEditorCompileDebugger).
- For the browser: the backend needs the saved .vmdl text and its path; compile mode 2 is "compile" (force flag for
  "Save And Force-Compile") [I: the mode goes to CResourceAsset::RecompileAsset
  (assetsystem 0x1800cf210) and, as the first dword of the options, to the resource compiler's vf 0x58 (0x1801897c0), which keeps it
  at context +0x60. There 0 and 1 also unpack a .vmap's VPK first (0x180161b00). The other readers of +0x60 were not traced. The
  same 2 is sent for both commands, so "force" is only whether ModelDoc asks at all; the server passes -f.]
