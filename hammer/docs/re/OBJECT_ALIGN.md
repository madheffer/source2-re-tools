# Align to object (CToolSelection: B, Alt+B, Alt+T, Alt+R, Alt+O) — hammer.dll 20261124

Tags: **[D]** read in the disassembly, **[I]** inferred. Addresses are build 20261124 (`tools/re/binaries/
hammer_20261124.dll`, read with the PE tools `hdis.py` / `vt.py`; §4.3 and the §5.2 mesh texture pass also through the
ReVa decompile of 20261112, whose addresses there sit 0x10 higher). Browser code:
`web/src/features/object-align/`. Names: `tools/re/names/manual_object_align.json`.

## 1. Commands [D]

ToolSelection bind context (`docs/data/bindings.json`), every one a fixed-slot (+0x180) callback with a bound
argument and entry flags +0x2c = 1; keys from `hammer_key_bindings.txt`:

| command | key | handler | arg | Tool Properties row (UI.md "ToolSelection") |
|---|---|---|---|---|
| SnapToObjectPosition | B | 0x1803a3030 | 1 (position only) | Snap position to last selected object (smart prop flags 0) |
| SnapToObject | Alt+B | 0x1803a3030 | 0 | Align to last selected object (smart prop flags 0) |
| AlignObjects | Alt+T | 0x1803a3d60 | 0 | Align to target under cursor |
| AlignObjectsRotation | Alt+R | 0x1803a3d60 | 1 | Rotate to target under cursor |
| AlignOriginToObject | Alt+O | 0x1803a3d60 | 2 (AlignObjectsMode_t) | Set origin to target under cursor |

The rows are CQHotkeyTable rows (display only); they show the key once the command is registered. There is no
context-menu entry. All five are in the Repeat Command list (REPEAT_COMMAND.md §8.6): registering them is enough.
PinToObject (Alt+X, 0x1803a3690) shares the cursor trace 0x1803a32e0 and is ported in `features/transform-pins`.

The objects are the selection set's (tool+0xf8, CObjectSelectionSet vtable 0x181777258): vf 0x70 (0x180935340)
copies its ordered array (+8), the newest last (SELECTION.md "Item order inside a set"); vf 0x50 (0x180936b80)
is IsSelected (a lookup in +0x20). The reference values are the CMapPoint fields as stored: origin +0xa0, angles
+0xac (world positions here, since child origins are world positions, gizmo-target.ts). After an edit both handlers
call set vf 0x160 (0x1801df3c0, bounds refresh), vf 0x248 (0x1800bd110) and RefreshGizmoForMode 0x1803a9d80; the
browser derives those from the nodes. Messages go through 0x18089c2d0 (level 4 warnings, level 5 results).

## 2. SnapToObjectPosition / SnapToObject (0x1803a3030) [D]

1. list = set vf 0x70. `count < 2` → "Selection must contain at least two objects." (4), return.
2. ref = list[count − 1] (the last selected); origin = ref+0xa0, angles = ref+0xac.
3. `UndoRecordStateWithDesc(history, selection, "Snap Objects", 0)`.
4. For list[0 .. count − 2] (null skipped): MarkElement(node+0xc8, 1); position only → node vf 0x88
   SetOrigin(origin), else vf 0x350 SetOriginAndAngles(origin, angles).
5. "Snapped %i objects to the last selected object." (5) with count − 1.

## 3. AlignObjects / AlignObjectsRotation / AlignOriginToObject (0x1803a3d60) [D]

1. View = the first of CMapViewMgr (session+0x130) +0x58/+0x60 whose vf 0x18 is true (the map view last activated, `frameView`:
   `object-align/cursor-target.ts` alignView); none → return silently.
2. list = set vf 0x70; empty → "Must select one or more objects to align to the object under the cursor." (4).
3. Mode 2: list walked from the end, an object whose vf 0x450 HasEditableBounds is false is removed (the order is
   kept); empty → "There are no objects in the selection whose origin can be edited." (4).
4. hit = 0x1803a32e0(view) (§3.2); null → "No object under cursor. Move the cursor over an object to align the
   selected objects to it." (4).
5. target = hit vf 0x2f0 GetSelectionRoot(`selection mode == 2 ? 2 : 1`): Groups mode resolves as Objects, so a
   group is never the target, its member is. If set vf 0x50(target) (the target is selected) → return silently.
   [D 2026-12-10] Nothing checks for null: set vf 0x50 is CObjectSelectionSet 0x180936b90 (a search of +0x20,
   false for null), then target+0xa0 is read, an access violation. GetSelectionRoot (CMapNode::vf94 0x180851060)
   is null only for a node without +0x371 or for a group with no capturing ancestor (mode 1 / 2: groups capture
   only in mode 0). The hit cannot be either: the world walk (0x18086ca90, flags 0) tests only +0x371 nodes, and a
   node's IHitTestable (CMapNode +0xd8 vf0 0x180855410, CMapGroup / CMapWorldLayer the same) reports only its own
   scene objects (+0x220) and its helpers' (+0x180 / +0x188). A group has no helpers, and its renderable's vf0 is
   CMapNode's 0x180853800 (vtable +0xd0 0x18178ecf8), which only sizes the per-instance-path contexts
   (FUN_180865320) and creates nothing; its vf2 0x180853870 draws immediate debug lines. The port returns
   silently there (a crash is not ported).
6. origin = target+0xa0, angles = target+0xac; `UndoRecordStateWithDesc(…, "Align Objects", 0)`.
7. Per object: MarkElement; mode 1 → vf 0x90 SetAngles(angles); mode 0 → vf 0x350 SetOriginAndAngles(origin,
   angles); mode 2 → vf 0x460 SetPivotPosition(origin).
8. "Aligned %i objects to the object under the cursor." (5) with the (filtered) count.

### 3.2 The node under the cursor (0x1803a32e0) [D]

`view.vf 0x68 HitTest(view, view.vf 0x50 cursor, results, flags 0, radius 1, 0)`: one ray, back faces culled, every
testable; the sorted 0xd0-byte records (SELECTION.md §4.1) are walked and the first whose IHitTestable vf 8 is true
gives the node (testable − 0xd8). Only selectable nodes (+0x371) are tested, so nodes outside the open instance are
not hit and a hit on an instance copy is the instance (`instances/scoped-pick.ts`). A gizmo or a selected
object's helper under the cursor is the only record (SELECTION.md §3.1) and no node. Port: `ViewCtl.traces` at the tracked
cursor (`pasteCursor`), `cursor-target.ts`.

## 4. The setters [D]

### 4.1 Which implementation (vtable scan of every RTTI CMap* class)

| family | classes | vf 0x88 / 0x90 / 0x350 | vf 0x450 | vf 0x460 |
|---|---|---|---|---|
| mesh | CMapMesh, CMapStaticOverlay | 0x1809a23c0 / 0x1809a2510 / CMapNode 0x1808517d0 | true 0x180089680 | SetPivotPosition 0x1809a2160 |
| group | CMapGroup, SpawnGroup, Tile, TileMeshGroup, TileSet, WeightedGroup, WorldLayer | 0x1808959b0 / 0x180895a20 / 0x180895a90 | true | 0x1809ebd50 = `jmp CMapNode::SetOrigin` |
| entity | CMapEntity, Path, PathNode, Cable, NavLink, ChoreoAnchor | as group | 0x180896190 | 0x180896210 |
| world | CMapWorld | as group | CMapNode 0x180852800 | CMapNode 0x180852900 |
| instance | CMapInstance, ProxyInstance, PrefabSubInstance | 0x18098bd60 / 0x18098be60 / CMapNode | true | 0x18098b960 |
| prefab | CMapPrefab | as instance | false 0x18009db60 | `ret` 0x180070df0 |
| transform | locators (incl. workplane marker), CMapTransform, SmartProp, SavedCamera, deformers | SetTransform 0x180a21280 (0x180a1f970 / 990 / 9d0) | locators false, lattice deformer true, rest CMapNode | CMapNode |
| node | the rest (CMapBox, CMapCordon, proxies, vis/nav data, …) | CMapNode 0x180851650 / 0x1808516d0 / 0x1808517d0 | CMapNode | CMapNode |

### 4.2 Bodies

- **CMapPoint store**: SetOrigin 0x1809eb190 writes +0xa0; SetAngles 0x1809eb1b0 writes +0xac after zeroing every
  component with |x| < 0.001 and adding 360 to a negative yaw until it is not negative.
- **CMapNode** SetOrigin 0x180851650 / SetOriginAndAngles 0x1808517d0: the store, helpers vf 0x60 / 0x68, vf 0x80(3).
  No child moves.
- **Group / entity** vf17 0x1808959b0, vf106 0x180895a90 (vf18 0x180895a20 the same shape): old origin and angles
  kept, the CMapNode setter, then 0x18085d0d0(old, new): nothing when equal; M = Make(new) · Make(old)⁻¹
  (0x180b1d690); every child (+0x1f8) with no instance referrers (0x180864bf0) gets TransformNode(M, 0x41)
  (0x1809eb7f0), inside a texture-lock scope BeginScope(1, mask) unless the child is already in one (+0x3c8). The
  record reaches every descendant (vf26), and meshes end with the mode-1 texture pass (TOOLBAR.md App. E §8).
- **Mesh** vf17 / vf18: BeginScope(1, mask) / BeginScope(1, mask | 0x40) around the store (the mesh moves / turns
  about its origin; App. E §2). vf106 is the CMapNode store: no scope, no texture pass; the contents turn with the
  node (face texture axes are mesh space, MESH.md §4).
- **Instance** vf17 0x18098bd60 / vf18 0x18098be60: unchanged value → nothing; the CMapNode store; active (+0x55f) →
  the target's vf 0x88 / vf 0x90 with the same value; the target and its descendants refreshed (vf 0x2c0).
- **CMapTransform** SetTransform 0x180a21280: vf 0x88 / 0x90 / 0x350 (0x180a1f970 / 0x180a1f990 / 0x180a1f9d0) are tail
  calls that pass the stored origin (+0xa0), angles (+0xac) or scales (+0xb8) for the part not given. §4.3.

### 4.3 CMapTransform SetTransform and its descendants (0x180a21280 → 0x180a1ffa0 → 0x180a201c0) [D]

1. Changed bits: 1 origin, 2 angles, 4 scales (the scales read per vf 0x498: CMapTransform 2 = three values,
   CMapSmartProp 1 = one, the path and lattice deformers 0 = none), each compared raw with the stored value. None →
   return (nothing stored, nothing re-derived).
2. The CMapPoint stores per bit: 0x1809eb190 origin, vf18 0x1809eb1b0 angles (the §4.2 normalisation), 0x1809eb250
   scales; the node goes into a changed-bits map for the helper notify (0x180a21080, last).
3. vf 0x7e0 (252): CMapTransform and every subclass but one `mov al, 1` (0x180089680); CMapSmartProp 0x1809bda80 =
   its document (vf 0x4f8, through the owning smart prop +0x6e0) exists and doc+0x650 is 0. True → with bits & 3 the
   delta is built and handed to 0x180a1ffa0: pivot = (old origin, 1), pre-rotation identity, T = new origin − old
   origin, Q = normalize(q(new angles) · conj(q(old angles))) (identity when the length is 0), scale (1, 1, 1, 1).
   With bit 4 a second pass runs with the scale ratios only (not reached by these commands: the scales are the
   stored ones).
4. 0x180a1ffa0: the node iterator (0x180864a20 / 0x180864ef0, flags 0, pre-order) yields every descendant at every
   depth, instance targets included. Per node, vf 0x7e8 (253) on the transform: CMapTransform and its subclasses
   `mov eax, 1` (0x18009db90); CMapDeformerSimple / Path 0x180a2f400 = deformation shown (+0x4b1) ? 2 : 0;
   CMapDeformerLattice 0x180a28f30 = 1 for a direct CMapLatticeControlPointLocator child, else as Simple. 1 → the
   delta, 2 → the delta with its scale folded into the translation (the same delta at scale 1), 0 → the node stays.
   +0x4b1 is 1 from the constructors (word +0x4b0 = 0x0100); ToggleDeformation's setter 0x1809ddaa0 and the +0x498
   interface (vf11 / vf12) clear it only while +0x4b0 is set, which that interface's vf5 sets and vf6 clears (vf6
   also sets +0x4b1 back to 1): a deformer edit state the selection tool's commands never run in, and which the
   browser does not have. So here every descendant takes the delta.
5. 0x180a201c0(delta, node): the node's CTransform (origin, quaternion of its angles) composed with the delta about
   the pivot (TransformInvert 0x180c045e0, ConcatTransforms 0x180c04370: pos = a.pos + a.s · rotate(a.q, b.pos),
   q = normalize(a.q · b.q)), which at scale 1 is origin' = o1 + Q (origin − o0), q' = Q · q; the node's own scale
   per its vf 0x498 only when the delta scales; angles = QuaternionAngles 0x180c040b0; then the CMapPoint stores
   (origin, vf18 angles, scales) directly. No setter runs on the descendant: no group or entity follow, no instance
   hand-off, no texture-lock scope (a mesh's contents ride along with its transform). A node whose three values come
   out unchanged is not added to the notify map.

Port (`node-setters.ts` setTransform): nothing when origin and angles equal the stored ones; the store; every
descendant (pre-order) turned by R = R1 · R0ᵀ about the old origin and moved by the origin change, its angles
written through `normalizeAngles` (a descendant with yaw −90 reads 270 after a pure move). No texture pass. The
deformer edit state does not exist in the browser, so no descendant is skipped.

## 5. SetPivotPosition (vf 0x460) and HasEditableBounds (vf 0x450) [D]

### 5.1 HasEditableBounds

CMapNode 0x180852800: any helper (+0x180/+0x188) whose vf39 (0x138) is true. Only CEditBoxHelper overrides vf39
among the helper classes (scan of every `C*Helper` vtable): 0x180102540 = mode (+0xa8) 0 (box_*) and auto_center
(+0xb0) off. CMapEntity 0x180896190: children → true, else the CMapNode rule.

### 5.2 Per class

- **Mesh** 0x1809a2160: op "SetPivotPosition"; M0 = transform; SetOrigin(p); M1 = transform;
  ApplyTransform(inverse(M1) · M0). The origin moves and every vertex keeps its world place. Op+0xd0 = 1
  (0x180cdca90(op, 1) right after BeginOperation). The texture data:
  - SetOrigin is vf 0x88 = CMapMesh vf17: BeginScope(1, mask), its own op "SetAngles" (nested in the outer op, so it
    records nothing and runs no vf10), CMapNode::SetOrigin, EndScope. The scope end is closed before ApplyTransform:
    CMapMesh 0x1809a1650 refreshes only for mode 2 or mask & 0x30, then zeroes the listener mask (+0x3ac8 of the
    scope interface); CMapNode::vf1 0x180850bb0 zeroes the scope mode (node+0x3c8).
  - ApplyTransform 0x1808b9f60 flags every face 4 (0x180ccf9b0(mesh, 4) after the bounds reset).
  - The outer op's end (vf10, then the listener's vf1, TOOLBAR.md App. E §8) runs in mode 0: keep = op+0xd0 == 1 →
    true; the faces with any of 0x94 and none of 0x60 (every face) get their parameters refitted to their UVs at the
    new frame (0x1808c2770); no channel flag is set, so no UV is written. vf10 also recomputes the corner normals of
    the faces flagged & 0xd and refreshes the subdivision of those flagged & 5.
  Port: the shifted vertices, `keepBaseTexcoords` (a browser-made mesh gets the stored UVs Hammer always has), then
  one `operation(…, 1)` that flags every face 4, inside `onNode` (mode 0): the UVs stay and the parameters are
  refitted.
- **Group** 0x1809ebd50: CMapNode::SetOrigin — the children keep their place (child origins are world positions).
- **Entity** 0x180896210: nothing unless vf 0x450; with children CMapNode::SetOrigin(p), and with exactly one
  child that child's vf 0x460(p); without children CMapNode::UpdateOriginFromHelpers 0x180852900: every helper with
  vf39 and vf40 gets vf41(p) (CEditBoxHelper vf40 0x180102560 = vf39).
- **CEditBoxHelper vf41** 0x180102570: entity (0x18081fd50) missing, mode ≠ 0 or auto_center → nothing; p equal to
  the entity origin → nothing. Frame = the entity's local transform (vf 0xa0) when oriented (+0xac == 1), else
  its origin; d = frame⁻¹ · p; `IntersectRayWithBox(0, d, min +0xe8, max +0xf4, 0)` and, on a hit that starts solid
  (the origin inside the box), d *= t2, so the origin stays inside the box. min −= d, max −= d; entity vf 0x88
  SetOrigin(frame · d); the box_min / box_max keys written (0x18086b9b0 with the key names +0xc0 / +0xc8). The
  box keeps its world place.
- **Instance** 0x18098b960 (target +0x550, else nothing): d = p − origin; d1 = VectorRotate(d, vf 0xa8 inverse);
  M.t = VectorRotate(−d, (vf 0xa0 · target vf 0xa8)⁻¹) = −R_target · d1 on every child of the target
  (TransformNode(M, 1), recursing); every referrer r of the target (0x1808614f0, this instance included) gets
  TransformNode with t = VectorRotate(d1, r vf 0xa0) = L_r · d1. The instance reaches p and no instance of the
  target changes on screen. No SetOrigin on the instance itself.
- **Prefab** `ret`; the rest the CMapNode helper rule.

### 5.3 IntersectRayWithBox (0x180bfe1a0)

mathlib's: t1 = −1, t2 = 1, hitside = −1, startsolid = true; per face i < 3 `d1 = min − start, d2 = d1 − delta`,
i ≥ 3 `d1 = start − max, d2 = d1 + delta`; both > 0 → miss; both ≤ 0 → next; d1 > 0 clears startsolid; entering
(d1 > d2) raises t1 to max(0, d1 − tol) / (d1 − d2), leaving lowers t2 to (d1 + tol) / (d1 − d2); hit =
startsolid || (t1 < t2 && t1 ≥ 0). Port: `ray-box.ts`.

## 6. Port

`features/object-align/`: `object-align.ts` (the handlers as pure functions), `cursor-target.ts` (§3.2),
`node-families.ts` (§4.1), `node-setters.ts` (§4.2), `set-pivot.ts` (§5), `ray-box.ts`, `object-align-commands.ts`
(registration; one `editNodesPinned` call per command, so transform pins answer in the same undo record). Tests
next to them.

Not ported / outside this change:
- Found while porting, outside these commands: the object set's "re-adding a single selected item moves it to
  index 0" rule (SELECTION.md "Item order inside a set") is not in `stores/editor/selection-slice.ts`, so after
  such a click "last selected" can differ from Hammer's; `features/tools/selection-caps.ts` still treats an entity
  without children as having no editable bounds (box helpers now exist, §5.1); `features/entities/
  property-transform.ts` moves children only for `kind === 'entity'`, not for a CMapGroup (`kind 'group'`) or a
  light entity (`kind 'light'`), although their vf17 0x1808959b0 moves children too; PinToObject picks its target with the
  current selection mode instead of vf 0x2f0(mode == 2 ? 2 : 1).
