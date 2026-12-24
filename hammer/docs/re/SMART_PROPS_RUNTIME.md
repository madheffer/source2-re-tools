# Smart prop runtime — smartprops_20261124.dll

Port: `web/src/lib/smartprops/` (lib layer, framework-free). Tools: `tools/re/smartprops/` (decompile dump
`dump_decomp.py`, `peread.py`, `sp_emu.py` unicorn harness, `sp_defaults.py` class defaults, `gen_schema_ts.py`,
`gen_transform_vectors.py`). Generic expressions: `docs/re/GENERIC_EXPR.md`.

## 1. Public surface

`smart-prop-system.ts`: ISmartPropSystem (vtable 0x1801234d8) slots 13 / 17, ISmartProp (0x180122b88) slots 1, 2, 5,
the environment (vf0 Trace, vf1 the experimental-node gate), output and handle records. Implementation:
`sp-system.ts` (`CSmartPropSystem`), `sp-prop.ts` (`SmartPropDef`).

Correction to the hammer side: the 0xd0 records of argument 12 (hammer instance +0x88) are **locator / sizer**
records made by 0x180010ab0 for CreateLocator / CreateSizer, not models.

## 2. Loading

- **Format upgrades** (tier0, build 2026-12-17) [D]: a definition's data carries its KV3 format's id, and the loader asks for
  smartprop2. tier0 keeps the registered converters in a list (head 0x1804f20d0, nodes `{from, to, fn, next}`) and runs the
  chain from the file's format to the asked one; no chain, nothing is loaded. generic `7c161274…` → smartprop0 0x1800feb00;
  smartprop0 `edabae31…` → smartprop1 0x1800ff310; smartprop1 `f056b65a…` → smartprop2 (`6eb6dd4d…`) 0x1801003c0. 57 of CS2's 370
  vsmarts are smartprop1; what a mapper compiles from `.vdata` is generic. Port: `sp-upgrade.ts`, `sp-upgrade-old.ts`,
  `sp-upgrade-kv.ts`, called by `sp-resource.ts`. Read as smartprop2 without it, they lose the renamed members.
- **Referenced definitions** [D]: the resource's post-load 0x180005bd0 loads the vsmarts its SmartProp elements name, so a
  definition is ready only with them (`definition-store.ts`, `referencedNames` in `sp-prop.ts`).
- Classes: `sp-schema.ts` is generated from the schema (field names, kinds) and every class's
  MGetKV3ClassDefaults object, run under unicorn (`sp_defaults.py`, 96 of 110 classes; the rest are abstract or
  have no defaults function). An absent member keeps the constructor value, as the generated loaders (e.g.
  Translate 0x180056310) read it from the class defaults.
- Polymorphic pointers 0x18004c500: `_class` through the schema; an unknown class leaves null.
- Attributes 0x1800922e0 / 0x1800926b0 / 0x180092b30; enum literals 0x18001eca0 → 0x18001ec70 (strcmp, unknown 0);
  plain enum fields 0x18002e6d0 (strcmp, else V_StringToInt32 flags 10); CSmartPropVariableComparison 0x180095e60
  (comparison table 0x180151640: EQUAL 0, NOT_EQUAL 1, LESS 2, LESS_OR_EQUAL 3, GREATER 4, GREATER_OR_EQUAL 5).
- Post-load 0x180006870 → 0x18001db40: null children / variables / choices of the root dropped; elements walked
  breadth first (vf 0x28 appends a group's children), null modifiers (vf 0x60) and null group children dropped;
  negative m_nElementID get max+1 onwards in walk order. Evaluation version 0x18001e3b0 + 0x180095bc0: content
  version and (class, MSmartPropClassVersion) of the root, every element and element modifier, sorted by V_stricmp;
  only CSmartPropRoot has the metadata and its value (0x180167c88) is .bss no code writes: 0.

## 3. Evaluation

- Slot 17 0x18001f960 → ctx ctor 0x18000d4b0, configuration in 0x18000df50, named transforms 0x18000e630, named values
  0x180096370, then 0x18000eb00: stream state 2, surface probe (start + (0,0,100), dir (-0,-0,-1), 200, flags 0x27;
  normal / material from the hit, zeros without one), object and element transform / tint, then 0x18000ee00.
- 0x18000ee00 / 0x18000f320 / 0x18000d020 / 0x18000f250 / 0x18000d400: `sp-evaluate.ts` (limits 50000 elements,
  10000 parts, depth min(1000, m_nMaxDepth); vf 0x68 save block; experimental gate).
- Variables 0x180021010, choices 0x1800216e0 (only with an id-value store), value cache 0x180020b20 (colour through
  sRGB → linear, `mathlib/srgb-f32.ts`), expression binding 0x180015710, compile cache 0x180015aa0, EvalExprBool
  |r| > 0.0001f (0x1801388e0). Expression functions 0x180014990 … 0x180014b70 (RandomFloat draws on NaN: comiss/jae).
- Element stream 0x1800118a0, configuration entries 0x18000f4f0 (`eval-config.ts`).
- KV3 equality 0x1800a69d0 / greater 0x180016bb0 (`kv-compare.ts`).

## 4. Ported nodes

Dispatch (`sp-evaluate.ts`) goes by the function each concrete class's vtable holds (`sp-dll-vtables.ts`, from
`tools/re/out/sp_vtables.txt`): a class shares a port only with classes that share the dll function, never a base's.
A class reached without a port is recorded in the result's `unported` (browser-only field); `sp-dispatch.test.ts`
checks every concrete class has a port or is on the not-ported list, which may only shrink.

| kind | classes |
| --- | --- |
| elements | Group 0x18000d010, Model 0x18000bd70, ModifyState 0x18000b8c0, SmartProp 0x18000ca40, PickOne 0x180030ad0, FitOnLine 0x180026230, PlaceMultiple 0x1800372d0, PlaceInSphere 0x180035290 (random 0x180034c80, regular sphere 0x180033e40 / circle 0x1800336b0, count split 0x180033290), PlaceOnPath 0x18003d2b0 (`path-spline.ts`, `path-place.ts`, `elements-path.ts`), Layout2DGrid 0x1800290d0, ModelEntity / PropPhysics / PropDynamic 0x18002e960 (vf 0x78 0x18002ee50 / 0x18002ef10; ModelEntity's is _purecall), BendDeformer 0x180022f60 (bend lattice 0x1800823e0 = hammer 0x180c24c20, `lib/deform/bend-f32.ts`), MidpointDeformer 0x18002b950 (lattice 0x180083280, `midpoint-deformer.ts`) |
| operations | Translate, Rotate, Scale, RandomOffset, RandomRotation, RandomScale, SetVariable, SaveState, RestoreState, Save* (Position, Direction, Scale, SurfaceNormal, Color), SetTintColor, RandomColorTintColor, CreateLocator / CreateSizer / CreateRotator, MaterialOverride 0x18001ca10, SetMateraialGroupChoice 0x18001cd50, MaterialTint 0x18001d130, SetPosition 0x180018b10, ResetRotation 0x180018800, ResetScale 0x180018aa0, SetOrientation 0x180018910, TraceInDirection 0x18001a400 / TraceToPoint 0x18001a570 / TraceToLine 0x18001a770 (core 0x180019f00, hit alignment 0x180019a90, trace away 0x18001a2b0), Compute* 0x18001ba20 / 0x18001bba0 / 0x18001bd20 / 0x18001c030 / 0x18001c3f0 / 0x18001c5e0, RotateTowards 0x180018d50 (inverse transform 0x180077d60), RigidDeformation 0x180019960 and the CreateLocator deformer branch (evaluator 0x180082f70 over the shared lattice grid 0x1800807c0 / 0x180080940 = hammer 0x180c20c60 / 0x180c20de0, rigid transform 0x180081210; `rigid-deform.ts`) |
| filters | VariableValue 0x180016d10, Expression 0x180016ea0, Probability 0x1800169c0, SurfaceAngle 0x180016ae0 |

Math helpers: `sp-basis.ts` (VectorNormalize 0x180011a50, 0x180076bf0, perpendicular 0x180076cc0, basis 0x180077c40,
orientation 0x180010410, QuaternionAngles 0x180077970 + MatrixAngles 0x180076a80), `sp-quat.ts` (rotation between
0x180077670, quaternion product 0x1800775f0, look rotation 0x1800771c0, random unit vector 0x1800768c0 with its
inlined packed sine), `fit-line.ts` (FitOnLine helpers 0x1800249a0 … 0x180026030).

Bit-exact under unicorn: ConcatTransforms 0x180077af0 and the space conversion 0x1800100e0 (600 vectors,
`sp-transform.vectors.json`). unicorn (QEMU 5) sums `dpps` sequentially; the CPU adds pairwise, so `sp_emu.py` hooks
every dpps of the image. AngleQuaternion 0x180076df0 is the same sequence as hammer's (`mesh-import/f32-math.ts`, tier0
V_sincosf import).

End to end (`sp-e2e.test.ts`, `tools/re/smartprops/sp_e2e.py`): slot 17 of the dll under unicorn on every vsmart the
zoo maps use (199 cases); parts, models, configuration (with locator deltas), locators, override and tint sets compared
bit for bit. Harness notes: schemasystem writes each class record's m_pSelf (+0) in the engine, and the IsA check
0x18008f0f0 compares bindings read through it, so the harness sets it (without it every criterion lookup fails);
nested vsmarts named as `{"@resource_name": …}` are preloaded too (otherwise results depend on case order).
199 / 199 match.

Synthetic cases (`sp-synth.cases.json` from `tools/re/smartprops/gen_synth_cases.py`, vectors `sp-synth.vectors.json`):
vsmarts written as KV3 text that tier0's own LoadKV3 reads in the harness (stubs: FLS slots, HeapAlloc, the CRT locale
pointer 0x1803aab10 = 0x1803995d0); the vectors carry the KeyValues3 tier0 made, which the test loads. They reach what
the zoo does not: PlaceOnPath branches, REGULAR PlaceInSphere, Reset* / SetOrientation, Compute*, MaterialTint, trace
hits, Layout2DGrid, the entity props, RotateTowards, both deformers (the output's deformer list is compared too),
RigidDeformation and the CreateLocator deformer branch.

Output records: part +0x90 is the material-tint set (context +0x168), +0x94 the deformer (context +0x15c); the deformer
list (output +0xd0, 0x80 each, `sp-deformer-record.ts`): transform +0, size +0x20, counts +0x2c, mode +0x38, points
CUtlVector<Vector> +0x40, handles +0x58, flip byte +0x70 (no element sets it). A configuration entry's +0x40 byte is
set (0x180094810(1)) on every entry the evaluation reads (`read`). Argument 7 of slot 17 (typed parameters) is a
0x20-byte record {+0 CUtlString name, +8 data type 1–9, +0x10 KV3 value}, matched ASCII-folded, first wins. CSmartProp
slot 4 0x180007cb0 lists the named inputs (vf 0x48: PlaceOnPath m_PathName kind 0, PlaceOnMesh m_MeshName kind 1),
without empty or duplicate names, sorted by V_stricmp_fast.

Workers: `sp-output-pack.ts` packs a result into typed arrays (parts, deformer points / handles) for postMessage with
transfer; the evaluation has no DOM or main-thread state (checked in a node worker thread).

## 5. Open

Nothing in the dll's evaluation is left unported: `sp-dispatch.test.ts` NOT_PORTED is empty. End to end: 199 / 199 zoo
vsmarts (915 parts) and 33 / 33 synthetic vsmarts (459 parts) bit-exact; AngleQuaternion 0x180076df0 548 vectors.

What the port takes from its caller, by the dll's own seams (the Hammer side implements them from hammer.dll):

- **Mesh shapes** (`sp-mesh-shape.ts`): PlaceOnMesh 0x180037e40 calls the shape at named entry +0x30 through its
  slots; hammer's CMapSmartPropShapeMesh (ISmartPropShapeMesh vtable 0x181786e38, at object +8): vf 0x8 0x18009db90
  (1), vf 0x10 0x1809d28e0 faces, vf 0x18 0x1800c99e0 valid, vf 0x20 0x1809ca030 vertex count, vf 0x28 0x1809da6c0 open
  edges (face, invert, shared vert), vf 0x30 0x1809cd430 material faces, vf 0x38 0x1809c8420 / vf 0x40 0x1809c77a0
  face frames, vf 0x48 0x1809d1e40 edges by angle, vf 0x50 0x1809c6e40 edge frames, vf 0x58 0x1809da890 (fills a list
  the dll frees unread). The path shape (CMapSmartPropShapePath, vtable 0x181786df8): vf 0x8 0x180070e00 (0), vf 0x10
  0x1800a61e0. The bodies of those hammer functions are the Hammer side's port, not this one.
- **Materials** (`sp-material.ts`, `SmartPropEvaluationEnvironment.material`): the filters resolve context +0x128
  through g_pResourceSystem vf 0xe8 ('vmat', loaded bindings only), then IMaterial2 vf 0x60 (string attribute
  0xe9d2548e = "PhysicsSurfaceProperties") and vf 0x50 (int attribute by the lowercased name's MurmurHash2).
- **Argument 6** (`EvaluateExtras.idValues`): the node's stored parameter values by id. Hammer passes store +0x18
  (0x1809ea08a, 0x1809d2ef0 = 0x180acfd50(node+0x5b0)); 0x1800947b0 looks one up by its element's id.

Notes:

- RotateTowards 0x180018d50 with a space outside 0..2 (only an m_Expression gives one) reads stack slots nothing wrote
  (0x180018e23, 0x180018ec2, 0x180018f73). Hammer cannot get there: the class is experimental, so 0x18000f250 leaves it
  out unless the environment's vf1 is true, and Hammer's (0x1809df680) asks for a command-line token no launcher
  passes. The dll run that way leaves the modifier out (synthetic case rotate_towards_no_frame).
- CSmartPropOperation_Trace's Apply is _purecall (abort): a no-op in the port (a crash is not ported).
- CSmartProp slot 5, the parameter descriptors (0x1800082d0 → 0x18001e240, 0x18001efa0), is ported in
  `sp-param-descriptors.ts`: every choice, then the variables with m_bExposeAsParameter, without those of kind −1, id −1
  or an empty name. Hammer's caller is RebuildParameters 0x1809d9e70.
- KV3 array equality (0x1800a69d0 case 8), closed 2026-12-22: the count first; two arrays that are both packed (storage
  byte 0x48 … 0xc8, element codes 0x11 … 0x19) with one element code compare by memcmp, any other pair element by
  element. Kv3Node now carries what that needs (`kv-storage.ts`): the element code by storage class, the in-place
  unpacking (0x1800a5370) that a reader causes, and what a copy keeps (0x1800a0e80). Checked against the dll:
  `tools/re/smartprops/gen_kv_storage_vectors.py` → `kv-storage.vectors.json`.

### 5.1 Done (this pass)

PlaceOnPath; slot 4 named inputs; the configuration entry `read` byte (+0x40); typed parameters (argument 7);
worker packing (`sp-output-pack.ts`); synthetic KV3-text cases; Layout2DGrid; ModelEntity / PropPhysics /
PropDynamic; RotateTowards; BendDeformer, MidpointDeformer and the deformer list; RigidDeformation and the
CreateLocator deformer branch; PlaceOnMesh and its four criteria; the SurfaceProperties / MaterialAttributes filters;
AngleQuaternion vectors; the KV3 comparisons re-read (blobs, tables, uint subtype 0x1b) with tier0 V_stricmp_fast
0x180009060 (`lib/tier0/stricmp-fast.ts`); SmartPropParameterValue settled as argument 7's record.
