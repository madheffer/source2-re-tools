# Work plane and pivot picker (hammer.dll build 20261112)

Tags: **[D]** read in a decompile, **[I]** inferred. All addresses are build 20261112 (Ghidra "/hammer.dll").
`doc` = CMapDoc (session+0x138), `S` = g_HammerSettings. This doc builds on TOOLBAR.md Appendix A §3,
which has the CWorkPlane layout, the doc fields and the first pass over CToolWorkPlane. Browser code:
`web/src/features/workplane/`.

## 1. CWorkPlane and where it lives

| item | value | tag |
|---|---|---|
| struct | origin +0, X +0xc, Y +0x18, to-world +0x24 (columns X, Y, Z = X×Y, origin), to-local +0x64, normal +0xa4, dist +0xb0 | D (TOOLBAR A §3.1) |
| current / default | doc+0xda8 / doc+0xe5c; doc+0xd80 = current.toWorld == default.toWorld | D |
| default value | **identity, settled**: the CMapDocSession ctor 0x180163120 runs CWorkPlane::Init on both planes, then `FromOriginAxes(default, (0,0,0), (1,0,0), (0,1,0))`, copies it into the current plane and sets the is-default byte to 1 | D |
| saved in the .vmap? | **no**. No workplane attribute or string is used by the map save/load path; the only workplane strings are UI, events, the marker class and the paste dialog | D (string scan) |
| IsDefault 0x180924f50 | origin == (0,0,0), X == (1,0,0), Y == (0,1,0) (floats [0..8] of the struct) | D |
| 0x180924bb0 | plane → QAngle (MatrixAngles of to-world) | D (AlignObjectsToWorkplane use) |

Port: `work-plane.ts` (maths, FromOriginAxes, FromMatrix, SnapPointToGrid, segment/plane),
`work-plane-store.ts` (one plane per open session, keyed by the session record; runtime only).

## 2. SetWorkPlane 0x1801635d0(doc, wp, mode, instance, marker) [D]

```
if (current.toWorld == wp.toWorld && mode != 2) return
current = wp; doc+0xd80 = (current.toWorld == default.toWorld)
invalidate every view's renderables; swap the active CMapWorkplaneMarker
fire EventWorkPlaneChange_t (0x180164a50)
FUN_180182dd0(viewMgr, mode == 1, instance)
```
Modes: 0 picks / resets / align, 1 a work-plane gizmo tick (the active view keeps its camera), 2 the
gizmo release (forced). Port: `set-work-plane.ts` (`setWorkPlane`, `onWorkPlaneChange` for the event,
`resetWorkPlane`); the marker argument is ported (§9).

## 3. CToolWorkPlane (tool 12)

Vtable 0x181e40d88 (overrides: 9 Init 0x1803c9ad0 (cursor, gizmo 0x18011cc70 with the listener at
tool+0xf8), 14 panel 0x1803c9c70, 21 Activate 0x1803c9dc0, 23 EndCurrentOperation 0x1803c9e30,
38 outline colour 0x1803cb430, 51 cursor 0x1803cb440). Gizmo listener vtable 0x181e40c80.

### 3.1 Activate / deactivate [D]
Activate: gizmo enable; **0x1803cba40(tool, 2) = the rotate gizmo**; `FUN_180891ba0(doc, 2)` writes
`doc+0xad0 → +0x70 = 2` (and 0 on deactivate) and dirties that renderable; `FUN_1803c9ea0(tool, 1)`
collects every node of type 0x29 (CMapWorkplaneMarker) and sets their visible/active flag
(0x180a96d40, the shown-by-tool flag +0x4aa) while the tool is active.
**doc+0xad0 (settled)**: created in the CMapDoc init 0x180876760 as the document's **COverlayRenderable**
(TOOLBAR.md Appendix B §5). +0x70 is its mode: 0 draws the prefab and selection tints when
DrawSelectionOverlay is on, 1 always, **2 never**; the highlight and instance layers are unaffected. So
while the work plane tool is active the selection tint is off. Port: `models/components/SelectionOutlinePass.tsx`.

### 3.2 PickWorkPlaneFromSurface (LMouse) 0x1803cb450 / FrameFromHit 0x1803ca930
- **Mesh branch 0x1803ca550 [D]** (settled): FUN_1803344d0 lists the hit face's half-edges; for each,
  FUN_180ccaf60 gives the world position of the half-edge's vertex (polymesh +0x58 half-edge table, 0x50
  bytes per entry, vertex handle at +0); the one **nearest the hit point** (hit+0x18) is the origin;
  FUN_180cc73e0 returns the half-edge's `next` (+0x20); **X = normalize(pos(next) − origin)**,
  **Y = normalize(hitNormal × X)** (hit+0x24), so Z = the hit normal. (A fallback to the node origin and
  angles exists for an empty list, but its result is overwritten.) The scan keeps the first of equally near
  half-edges (strict `<` from FLT_MAX) in FUN_1803344d0's order, which starts at the face's first half-edge;
  a PolyMesh loop starts at that half-edge's tail, so the port scans face[1] … face[0] [D] (2026-12-04).
- Entity: the entity axis most aligned with the hit normal picks the reference (F→L, L→U, U→F),
  Y = n×ref, X = Y×n, origin = hit point [D]; ties go to the later axis: `|F·n| <= |L·n|` takes L, then
  `max <= |U·n|` takes U, so up beats left beats forward [D] (0x1803ca930 re-read 2026-12-04).
- CMapLocator: node origin and F/L of its angles [D].
- The branches go by IsA in the order CMapMesh, CMapEntity, CMapLocator (subclasses included: CMapPath, CMapCable,
  CMapNavLink, CMapChoreoAnchor are entities; CMapInstance / CMapPrefab and CMapSmartProp are not) [D];
  `config/map-node-classes.ts`.
- Otherwise FallbackPick 0x1803c9fa0 [D]: view ray segment against (2D) the plane through the current
  origin with normal = camera forward, or (3D) the current plane; |f0−f1| < 0.001 is parallel (start
  point if |f0| < 0.001); t in [0,1]; the hit is snapped with a CSnapContext on the current plane; axes
  stay the current plane's.
- PickWorkPlaneFromObject (Shift+LMouse) 0x1803cb690: object origin, X = forward, Y = left [D].

Port: `surface-pick.ts` (pure), `work-plane-tool.ts` (trace via the new `ViewCtl.trace`).

### 3.3 Gizmo (Shift+T / Shift+R, and the default rotate gizmo) [D] (settled)
0x1803cba40 sets the gizmo on the plane (to-world as both object and work-plane matrix). Listener
0x181e40c80: vf0 0x1803cb190 copies the current plane (start); vf1 0x1803cb2b0 `wp = FromMatrix(delta ·
start.toWorld)`, `SetWorkPlane(doc, wp, 1)`, Invalidate; vf2 0x1803cb360 the same with mode 2, then
0x1803cba40(tool, gizmo.type) again; vf3 (stamp) is empty. No undo record. EventWorkPlaneChange_t (0x1803cb9b0) sets
the gizmo up again whenever no handle is dragged, so during a drag its matrix stays the one of the press.
**Snapping [D]**: the gizmo's snap provider is CGizmoBasedTool's interface at tool+0x100 (vtable 0x181e40cf0, the same
functions in 7 tool classes): slot 0 grid size, slot 1 the tool's effective snapping (vf54), slot 2 snapping && rotation
snapping (0x180886980 → S+0x6b), slot 3 the step floor (max(grid, x) when snapping, else max(0.125, x)), slot 4
0x1800b3940 → 0x1800cfcb0 → CToolSnapHelper::Snap 0x18090b5f0 and slot 5 0x1800b3960 → 0x1800cfaf0 → 0x1800cf970 /
0x1808afd30 (both with 1: in local transform space the gizmo's matrix CGizmo +0x18 is the grid's plane), slot 6 a
CSnapContext(grid, angle snap 0x180886290, the document's current work plane). In world space the grid is the
document's plane **now**, which the last tick set: from the press on with snapping it is the start plane's grid (whole
steps), and snapping switched on mid-drag steps from where the plane then is. Turns truncate to the angle step
(0x1808af050).
Port: `work-plane-gizmo.ts` (the target), `work-plane-matrix.ts`, `components/WorkPlaneGizmo.tsx` with the ported
`TranslateGizmo` / `RotateGizmo` (SELECTION.md §8.1, §8.1e). Found on the way and fixed for every tool that uses them:
the snap grid starts at the work plane's origin also when its axes are the world's (SnapPointToGrid 0x180925000 always
takes the whole to-local matrix), and the centre handle's surface drag snaps on the gizmo's matrix in local space.
**ToggleSnapping (Ctrl) [D]**: the tool's vf54 0x1802e1080 (shared by 8 tool classes, CToolWorkPlane and
CToolPivotPicker among them) returns `SnappingEnabled (S+0x68) XOR FUN_1813069d0(tool, 0)` (modifier 0 =
the context's ToggleSnapping binding held). Port: `pivot-snap.ts effectiveSnapping`, the work plane gizmo,
the pivot picker; the modifier is registered as a polled command in both contexts.

### 3.4 Other tool commands
ResetWorkPlane 0x1803caf10, ResetWorkPlaneAndDropTool (Esc) 0x1803caf50, DropTool 0x1802ead40 (back to the
selection mode's tool), DragWorkPlane (no binding; press/drag only look up the active view) [D].
CreateWorkplaneMarker 0x1803cb000: ported, see §9.

### 3.5 Tool Properties [D]
vf14 → CQToolWorkplaneUI 0x1802b39b0: group box "Workplane Tool", one command table (fixed height 260,
key column 90) with rows Pick Workplane From Surface, Pick Workplane From Object, Create Workplane Marker,
Translate Mode, Rotate Mode, Close Tool (DropTool), Clear Workplane and Close; then the session's
ResetWorkPlane ("Clear Workplane"), ReorientCameraToWorkplane, ReorientCameraToWorld.
Port: `components/WorkPlaneToolPanel.tsx`, selected in `tools/components/ToolProperties.tsx`.

## 4. Views

### 4.1 2D cameras [D]
SetViewType's 0x18016e2d0 and SetWorkPlane's 0x180182dd0 both call 0x181422b40(cam, a, b, c), which
(0x180c33c90) stores a, b, c as the **columns of the camera matrix = (forward, left, up)** (right-handed in
all three cases):

| type | forward | left | up | default plane |
|---|---|---|---|---|
| 0 Top | −N | −X | Y | looks down −Z, +X right |
| 1 Front | X | Y | N | looks along **+X, −Y right** |
| 2 Side | Y | −X | N | looks along +Y, +X right |

Then 0x180171540 centres the view on the instance's origin (instance handler), else the selection centre
(0x18089f310: the active selection set's bounds centre, objects or components by selection mode, when the set is not empty [D 2026-12-11]), else the plane origin. The active view is skipped in mode 1.
**Correction:** the browser's Front view used to look along −X with +Y right; it now follows the table.

### 4.2 Grid [D]
UpdateGridDesc 0x180171b90: 3D quad origin/axes = plane origin/X/Y; 2D grid axes = the plane axes nearest
the camera's right and up (0x1801707e0 / 0x180170be0), origin = plane origin. Colours: doc+0xd80 set →
as before; **non-default plane → whole units Grid0×0.6, fractional Grid0×0.6×0.8 (each truncated, alpha
kept), 64/spec lines Grid0, origin lines Grid1024, 1024 lines Grid10**.
Port: `lib/grid/grid-desc.ts` (`defaultPlane` argument), `AnalyticGrid.tsx`, `LineGrid.tsx`, `view-basis.ts`.

### 4.3 3D camera re-orient FUN_1801726c0(view, M) [D] (settled)
`f,l,u` = camera vectors; 0x181422830 stores M as the camera's reference frame (cam+0xc, 3x4);
0x180bfa9b0 = MatrixInvert (orthonormal); each vector rotated into M's frame (0x180bfcfa0); MatrixAngles;
roll = 0; 0x181422780 sets the angles. So the view keeps its look direction and its up becomes the plane
normal; yaw/pitch are relative to M afterwards. Callers: 0x18014c6a0 (ResetWorkPlaneAndCamera,
ReorientCameraToWorkplane: active view must be 3D, the latter beeps otherwise) and
ReorientCameraToWorld 0x18014c7f0 (M = identity, beeps without a 3D active view).
Port: `view-orient.ts reorientCamera`, `ViewCtl.frame` with `forward/viewUp/inFrame` in
`viewport/views.ts`, used by fly (`camera-motion.ts`) and orbit (`camera-commands.ts`). M is written here only, so a view
that goes to a 2D type and back keeps it (`views.ts saved`).

### 4.4 The "Camera or Workplane Modified: " bar [D]
The pane's second QGroupBox (+0x78, below the attach bar): the label, " Reset Camera" ("Reset the camera orientation to the
world", ReorientCameraToWorld), " Reset Workplane" ("Reset the workplane to default", ResetWorkPlane), " Reset Both"
(ResetWorkPlaneAndCamera), each with common/remove.png and no focus, then a stretch. CQMapView vf8 0x18022bb20: camera
modified = the view's M is not the identity within 1e-5 (0x181422430); workplane modified = doc+0xd98 is a
CMapWorkplaneMarker (a plane picked without one does not count). The first enables Reset Camera, the second Reset Workplane,
either Reset Both; shown under a 3D view with either. vf8 runs from SetViewType, 0x180182dd0 (every view) and 0x1801726c0.
Port: `workplane/reference-bar.ts` (+ test), `components/ReferenceBar.tsx`.

## 5. Selection tool commands [D]
- AlignObjectsToWorkplane (Alt+E) 0x1803a41f0: empty selection → "Must select one or more objects to align
  to the workplane." (level 4); else angles = 0x180924bb0(plane), undo "Align to workplane", node vf 0x90
  SetAngles on each selected node, then "Aligned %i objects to the workplane.".
- AlignWorkplaneToObject (Alt+Q) 0x1803a4160: SetWorkPlane(FromMatrix(first selected node's world matrix), 0).
Port: `align.ts` (SetAngles about the node origin through rotate-apply's rotateNode, which also turns a
mesh's display-space vertices).

## 6. Lock [D]
Only reader: EventActiveInstanceChanged_t handler 0x180138a20 (TOOLBAR A §3.5). Port: `instance-lock.ts`
The event follows the edit scope stack's CMapInstance list, so also an open prefab (CMapPrefab derives from it, 0x1821dff98)
and an undo / redo of Activate (0x180932950 → 0x180931ee0): `instances/active-instance-event.ts` (2026-12-24).
Handler port:
`onActiveInstanceChanged(instance | null, previous?)`, called by it on activate (new instance) and deactivate (the instance below, or null, with the closed one as `previous`). The instance bar's **" Local Workplane"** button [D] (0x1801cbbd0: icon
workplane_instance_reset.png, text beside the icon; clicked → 0x1801cc3a0): the active instance's world
matrix as the plane, `SetWorkPlane(doc, FromMatrix(instance), 0, instance, 0)`, whatever the lock. Port:
`instance-lock.ts localWorkplane`, `instances/components/InstancePathBar.tsx` (INSTANCES_OVERLAYS.md §2.2).
Also fixed the
toggle table's command name (`LockWorkPlane`; settings key stays `LockWorkplane`), which had kept the
toolbar button from saving and loading its state.

## 7. Pivot picker [D]
- TAB callbacks (b_old.json): phase 0 0x180138400, **phase 4 (+0x140)** 0x180138410, phase 6 0x180138490.
  Hold timing: CActiveCommand ctor 0x181305ad0 puts a command without a drag callback in state 5 with
  deadline `Plat_FloatTime() + 0.2`; CQInputBindManager vf2 0x181310ca0 polls the active commands each
  frame and, past the deadline, logs "EXEC-HELD: %s" and invokes phase 4 (state 7). So **held ≥ 0.2 s =
  pivot picker until release, shorter = ToggleTransformSpace**.
- CToolPivotPicker vtable 0x181e3af60: Activate 0x1803668a0 (tool snapper +0x98 set up with flags 0xf for
  the active view and enabled), deactivate 0x180366990, OnMouseMove 0x1803669a0: active view only; no hit
  → ray segment against the plane through the previous point (tool+0xf8) with normal = camera forward
  (bVar = view is 2D); hit → first hit point (bVar = 1). Snapper result r: kept when r != 0 and (r != 1 or
  bVar), i.e. grid results only for hits and 2D views [D] (2026-12-11; was [I: 1 = grid]): CSnapContext::SnapPoint
  0x1808af070 returns 1 from its grid branch (flag 2, line 53) and otherwise the taken snap point's type (line 123),
  which every gatherer writes as 2 (0x1808dbed0 lines 88 / 160, 0x180929510 entity corners, CMapLocator::vf151
  0x180b65f10); vf44 copies the out point (rsp+0x50) to tool+0xf8 at 0x180366d98–0x180366db8 under that test. Port:
  `pivot-snap-result.ts` (used by pivot-picker.ts pivotPoint), test pivot-snap-result.test.ts. PlacePivot (LMouse, phase 5)
  0x180367180: `docSelectionSet.vf 0x240(tool+0xf8)` (SetPivot), Invalidate.
- Which set gets the pivot [D]: FUN_18089dc40(selection manager) returns `manager+0x50 + mode·8` for the
  current selection mode (< 8): Vertices / Edges / Faces set the component set's pivot, the object modes the
  object set's, for any number of selected items.
- Snapper: Activate sets up the tool snapper +0x98 with mask 0xf; SnapPoint grid-snaps first, then a vertex
  within VertexSnapRadius replaces it (result 2, kept for 3D misses too).
- FallbackPick's snap (0x1808af860) is a plain CWorkPlane::SnapPointToGrid with the context's grid
  (GetGridSize): no vertex snapping and **no snapping toggle** there [D]; the port snaps it always.
- Snap points, mask 0xf (0x180929510 → node vf151): bit 1 mesh vertices, bit 2 mesh face centres
  (0x1808dbed0 → 0x1808c1be0), bit 4 entity box corners, bit 8 locator origins.
- Entity box corners [D 2026-12-10] (0x180929510 itself, not vf151): only with bit 4, for a CMapEntity (vf 0x770
  IsA) whose selection state +0x1f0 is not 0 (FUN_180866d90; the setter 0x18086bf80 recurses into the children, so
  under a selected group too). Its local box +0x14c (FUN_180864de0) gives 8 corners, x slowest and z fastest, each
  through GetLocalTransform (vf 0xa0, CMapPoint 0x1809eb280: angles +0xac and origin +0xa0, no scale) by
  FUN_180bfde00, then per instance path (FUN_180861040, visible paths only 0x1808a4ac0) through the path's matrix
  (0x1808a4400) into the list (0x18090af90). +0x14c is built by the bounds update FUN_18085eb20: cleared, the
  entity's vf188 (empty), the visible children's GetBounds (vf 0x2d8) in the entity's frame, then each helper's
  vf61 third output: CAlignedBoxHelper 0x1807d23e0 mins..maxs about the origin, CModelHelper 0x1807ef910 its local
  box +0xc0 (not with nobounds), CBaseOrthoVolumeHelper 0x180b68200 its vf 0x230 box, CIconHelper 0x1807d84f0
  nothing; still empty → the point (0, 0, 0) (DAT_181dced00). Unselected entities give no points. Port:
  `pivot-points.ts` with `helpersLocalBox` (helper-bounds.ts). vf 0x230 [D 2026-12-10]: slot 70 of the helper,
  COverlayHelper 0x1807f0310 (env_decal: the width / height / depth / centeru / centerv box from the keys,
  FUN_1808378e0 = the key as a float or the default) or CBaseOrthoVolumeHelper 0x180b67c40 (CLODHintHelper); neither
  reads the entity's scales, and vf61 0x180b68200 hands the box to its fourth output (+0x14c) through FUN_18086d920,
  a plain box union. The world box beside it (FUN_180b67730) and the drawn box (FUN_180b67dc0) put vf 0x230's
  corners through the entity's vf 0xa0, CMapPoint::GetLocalTransform 0x1809eb280 (AngleMatrix 0x180bf5070 of the
  angles +0xac, origin +0xa0 as the translation): no scales either. Port changed: helpersLocalBox adds the decal box
  as it is, and helper-bounds.ts `orthoVolume` and decals `DecalBox.tsx` use `entityLocalTransform` (angles +
  origin) instead of the scaled entity frame (one fewer multiply per corner; node, 4500 rotated scaled env_decals,
  entityBounds + helpersLocalBox each, 25 runs: median 10.3 ms, p95 14.4 ms, max 18.7 ms; DecalBox's corners are
  memoized per node as before). Tests: helper-bounds.test.ts (scaled env_decal, world and local box);
  the picker caches the points per document, selection, FGD and model state. The port before this gave every shown
  entity's centred browser box. Cost of a rebuild (node, 17000 nodes: 12000 meshes, 4500 entities, 25 runs):
  no selection p95 18.6 ms / max 37.0 ms; 20 selected entities p95 21.5 ms / max 83.8 ms (one GC); all 4500
  selected p95 26.0 ms / max 37.4 ms. Per mouse move nothing new (the cached points). SnapPoint: candidates within
  (R + 28) px, the occlusion trace from the near-plane point under the cursor (a mesh hit before 0.99 of
  the way drops the point), the nearest on screen; snapped below R px.
- Drawing, CBaseTool::Render 0x1800cf7a0 → the snap helper 0x18090b430 (not in view type 4):
  t = (distance − R) / 28 clamped; snapped: a 4 px ring, width 2, (255,255,40), and the R ring turns
  (40,255,80); a candidate: the R px ring, width 4, (255,40,40) at alpha 255 − 239·t.
- Port: `tab-hold.ts`, `pivot-picker.ts` (OnMouseMove from the view's pointer move, PlacePivot on the
  click), `pivot-points.ts` (mask 0xf; entity boxes below), `pivot-snap.ts`
  (candidate, occlusion through the new `ViewCtl.blocked`), `components/PivotHud.tsx` (the rings), `pivot-store.ts` (both pivots absolute
  points; dropped on a new selection [D]: CObjectSelectionSet vf38 0x180935500 stores vf47 there after a
  selection change when +0x78 is set).
- Object pivot under transforms [D] (2026-12-05): CObjectSelectionSet vf58 0x1809336d0 applies M to each node
  (FUN_1809eb800), then, unless the flags have 0x50, vf60 0x1801df4b0 = SetPivot(M · pivot); so a translation
  carries the pivot and a rotation or scale (about the pivot, or each node about its own origin with flag 8)
  leaves it. Port: `carried` / `trackObjectPivot` (the first node's change that keeps props and mesh is a
  translation); test `pivot-store.test.ts`. The earlier port kept it in the node's frame, which moved it under a
  scale about the pivot or a local-space rotation.
  Gizmo.tsx, RotateGizmo.tsx and CompGizmo.tsx sit on it.

## 7a. Component set pivot, pivot mode and the pivot commands [D] (build 20261112, 2026-12-02)
- **Storage.** CSelectionSet<T> +0xd0 (Vec3); vf 0x238 0x1800bd090 returns it, SetPivot vf 0x240
  0x1800bd0a0 stores it if it changed and flags +0x8a (pivot-changed notify 0x1808a0500).
- **Re-derived on every selection change.** SelectItems 0x1800be360 (and 0x1800be510): when the set's +0x88
  flag is set, pivot = vf47 0x18090fe40 = the centre of the selected components' world bounds (vf 0x2e8 →
  vf 0x168 bounds, 0x18086d750 = (min + max) / 2). It is the bounds centre, not the vertex average.
  ResetPivot vf73 0x1800bd110 = SetPivot(vf47()).
- **Carried by transforms.** Set vf58 (vertex 0x18090d780, face 0x18091c490, edge 0x180914560) applies M to
  the components, then, unless the flags have 0x50, vf60 0x1800bcfd0 = SetPivot(M · pivot). A rotation or
  scale about the pivot leaves it in place; a translation moves it with the drag.
- **Extrude** saves and restores it (SELECTION.md §8.2). **Drag end** in Select mode resets it.
- **Callers of ResetPivot** (vcall scan of slot 0x248): the listener's drag end (mode 0),
  CMeshSelectionGizmoCommand vf1 (typed values, mode 0), ClearPivot, and edge/face set vf64 (topology
  operations).
- **Pivot mode** (manipulation mode 4, HammerEditorSession/ManipulationModePivot, Ins). The mesh tool gives
  CGizmo type 1 = CPivotTranslateGizmoHelper (vtable 0x1816dbdf8, ctor 0x1806c4260: a CTranslateGizmoHelper
  plus a box-snap helper at +0x280, 0x1806c9320 with mode 5). The listener's press records "Move pivot
  position" (CToolSelection: "Move pivot", 0x1803a7190). The update sends the matrix to set vf60, so only
  the pivot moves. The tick vf44 0x1806bf3e0 calls vf52 when +0x268 is set or the handle (+0x1f4) is 0, else
  vf53. Handle 0 is the centre: FUN_1806ba270 draws it under pick name 0. (An earlier note said gizmo handles always
  reach vf53; that was wrong, corrected 2026-12-23.)
  Pivot vf53 0x1806c4850 (axes, planes): D = the drag-plane hit (0x1806b8e80) − grab (+0x240). With snapping, pivot + D
  goes through the tool's snapper unconstrained (grid; a vertex in reach replaces it), D = snapped − pivot,
  then the handle's constraint (0x1806be430).
  Pivot vf52 0x1806c4480 (the centre): with snapping a vertex in reach gives D = vertex − pivot. Else D = the first
  HitTest(8) hit − pivot, in 2D and 3D views, or stays the last tick's. Then, with snapping, D itself goes through the
  snapper as a point: D = Snap(D) − Snap(0).
  Drawing vf24 0x1806c49c0: axis length 0.7 × the ConVar, the centre as two cones along the third axis (entry 14), no
  grey second gizmo. The snapper is the tool's, so the grid is the work plane's (local space: the gizmo's matrix).
  Port: `workplane/pivot-gizmo.ts` on the ported translate gizmo (it was drei's controls on the world grid).
- **The +0x280 helper** (0x1806c9370 → 0x1806c9b20) [D], reachable only from vf52 and only while +0x290 is
  set. Nothing but the ctor writes +0x290 (0), so in this build it never runs. What it would do: the
  selection's box (world, or local corners through the frame), the cursor segment against its 12 triangles
  (faces table 0x1821ba520, front faces only, 0x180c38280), the nearest hit (kind 1). Then the closest
  points between the cursor segment and each face edge (0x180bf6800); within 20 units² it snaps to the edge
  (kind 2), then to an end corner (3), then to the edge midpoint (4); without an edge it snaps to the face
  centre within 20 units² (4). vf52 without it: the snapper's vertex, else the trace hit, else a grid snap.
- **Undo** [D]: UndoRecordStateWithDesc(CSelection, CMapDocSession +0x130). CSelection::Clone 0x1808a38c0 →
  CSelectionStateBackup (0x18089fdd0): per mode, the set's vf66 data (CVertexSelectionData etc.: the items
  and the pivot at +0x28) plus the quick-hide sets. CopyFrom 0x1808a2a50 → set vf67 0x180910d00:
  SelectItems(items, replace), then SetPivot(saved). Records: the mesh tools' gizmo press ("Transform %s" /
  "Extrude %s" / "Move pivot position", %s = GetComponentTypeName vf72: Vertices 0x18038eda0, Edges
  0x1803673d0, Faces 0x180377af0), ClearPivot, CenterPivotInView, SetPivotToWorldOrigin. PlacePivot (the TAB
  picker) records nothing.
- **EndPivotManipulation** (tool context, Ins, required bind flag 1 = mode 4, CBaseMeshSelectionTool::
  GetBindFlags 0x1800b2390: 1 mode 4, 2 lasso) 0x1800b5a70: mode = tool+0x25c, or 0 when it is −1. Only the
  ctor 0x1800b1620 writes +0x25c (−1); a full scan of the mesh tool code found no other writer. So Ins
  returns to **Select** mode.
- **ClearPivot** (Home) 0x1800b5870: undo "Clear Pivot", ResetPivot. **SetPivotToWorldOrigin** (Ctrl+End)
  0x1800b59e0: nothing in mode 0, else undo "Set Pivot To Origin", SetPivot(0, 0, 0). **CenterPivotInView**
  (Ctrl+Home) 0x1800b58d0 → 0x1801711c0: the active view, f = forward, out = eye + f · |(−f)·eye − (−f)·pivot|
  (the view's centre ray at the pivot's depth).
- **ManipulationMode* keys** [D]: press 0x180138050, held (0.2 s) 0x180138170, release 0x1801382a0, state at
  session +0x1e8, using the tool manager's slot +0x68/+0x6c (PushSelectionToolForMode 0x18033a510; the TAB
  picker's CmdCb4 0x180138410 uses the same slot). Press: with mode −1, the same mode, or a filled slot →
  SetActiveTool(selection tool, mode, 0, 1), else Push. Held: a selection tool 0..3 active with a filled
  slot → state 2. Release: state 2 → SetActiveTool(slot, 0, 1), else empty the slot. SetActiveTool with the
  same id changes only the mode and never empties the slot (0x18033a210), so after a held key on the same
  tool the slot stays filled until the next tap's release. Each phase returns early while an asset drag
  hovers the active view (CMapViewDropTarget +0xe8). Browsers send no key events during drag-and-drop, so
  that check is not needed here.
- Port: `pivot-store.ts` (compCentre, compPivot, setCompPivot, resetCompPivot), `pivot-commands.ts`,
  `selection-undo.ts`, `components/PivotGizmo.tsx`, `viewport/gizmo-target.ts` compTarget,
  `viewport/components/CompGizmo.tsx`, `commands/bind.ts` bindFlags, `commands/manip-mode-keys.ts`, the slot
  in `stores/editor/tool-slice.ts` (manipPrev, pushManip, pushTool, popManip). Tests: `pivot-store.test.ts`,
  `selection-undo.test.ts`, `commands/manip-mode-keys.test.ts`.

## 8. Not ported / not settled
1. ~~Which primitive 0x181419bd0 id 1 is~~ settled 2026-12-04: entry 1 of the render context's model table
   (+0x2b8, indexed by 0x181446b00), filled from 0x18006d2e0's list: 0 models/editor/axis_helper_thick.vmdl,
   **1 models/editor/camera.vmdl** (CMapSavedCamera vf2 0x180a62050 draws the same entry) [D].
2. ~~Entity box corners use the browser's helper box~~ they use the node's local box with its model's bounds
   (`workplane/pivot-points.ts`, `helpers/node-local-box.ts`).
3. ~~The instance bar itself~~ ported 2026-12-23 (INSTANCES_OVERLAYS.md §2.2); it holds the Local Workplane button.

## 9. CMapWorkplaneMarker [D]
- Class: factory 0x180a95f80, base **CMapLocator**, display name "Workplane Marker" (0x180a94ef0); vf239
  0x180a94e10 is-a CMapWorkplaneMarker / CMapLocator / CMapTransform. Attribute table 0x180a95c40: one
  attribute **`reorientCamera`** (bool, m_bReorientCamera +0x4a8, "Re-orient camera on activation"); vf123
  copies it. Runtime flags: +0x4a9 active (0x180a96d00), +0x4aa shown by the tool (0x180a96d40).
- Bounds: vf188 the locator bounds grown to ±8; vf189 extra bounds ±64.
- Create (Ctrl+D) 0x1803cb000: undo "Create Workplane Marker"; placed with the current plane's origin and
  angles (0x180a1f9e0 with 0x180924bb0), shown, added (0x1808794d0), selected (0x180890cb0); then
  SetWorkPlane(FromMatrix(marker world) via 0x180a96150, 0, 0, marker).
- Double-click (ActivateObject 0x1803a6d50 → 0x180163930): the same SetWorkPlane; with reorientCamera also
  FUN_18014c6a0. The tool's picks on a marker (0x1803cb450 / 0x1803cb690) pass the marker too.
- SetWorkPlane's marker argument: the previous doc+0xd98 marker is deactivated, the new one linked and
  activated; a plane set without a marker leaves none active.
- Drawing, render vf2 0x180a94f10 (only while visible): scale clamp(0.0625 · the world length of 32 px at
  the marker (0x1814219b0), 1, 8), ×1.25
  when active; slab (−8,−8,−2)..(8,8,2) and post (−2,−2,−2)..(2,2,8); axis beams 0x180a96180 (1.125..8, ±1,
  X red, Y green, Z blue), again at alpha 0.15 see-through when active, tool-shown or selected; a glyph when
  reorientCamera (0x181419bd0 primitive id 1 = models/editor/camera.vmdl with the default render params, half
  scale, at z = 8); when active the outline of the
  square (−8,−8,0)..(8,8,0) twice (0x181411850: four line segments, width 2 by 0x18141ff20): 0xc040c040 in mode 8
  (translucent, depth tested with bias), then 0x4040c040 in mode 7 (no depth test); a flat box (−8,−8,0)..(8,8,0) at z = 0; a grid on the marker plane
  (grid descriptor: extents ±8, spacing 2, the marker's axes and origin, Grid0 colour (settings +0x128) at alpha
  0xc0).
- The z = 0 pieces [D 2026-12-10, 0x180a94f10]: the "outline" is DrawSolidBox 0x181418eb0((−8,−8,0), (8,8,0)) in
  render mode 0x16 (flags 0x22: translucent fill material, depth tested with bias, no depth write) after
  SetColor 0x18141fdb0(0x18000000) = black at alpha 0x18: a flat box, so one of its two coincident faces survives
  culling and it is a faint filled square, not a line. The grid is a grid scene object (0x180a9a950 descriptor,
  0x180a9b6f0 / 0x180a9c2b0 / 0x180a9c5a0, added by 0x18140eb90) whose frame is the scaled marker matrix, so it lies
  on the marker plane z = 0 too. The slab and post before them are DrawSolidBox in mode 0x1f (flags 0x10) inside
  the pick target 0x18140eba0 / 0x18141ca40; 0x18141cf60 keys their batch with `mode == 0x1f`, and 0x18143f990
  turns that into scene-object flag 0x1000000000000000 (+0x80).
  **Flag 0x1000000000000000 in scenesystem [D 2026-12-10, scenesystem_20261112.dll]: objects with it are culled
  from render views, so the slab and post are pick shapes only and hide nothing.** Read:
  - Every scene object has a cull entry (0x30 bytes: bounds +0x00 / +0x10, flags +0x20, object +0x28; object
    +0x20 points at it). Its +0x20 is a copy of the object's +0x80 flags, written when the entry is made
    (0x1800d51ce / 0x1800d51d2..d9) and on every flag change (0x1800d88d0: entry +0x20 = object +0x80, then the
    same for the attached child objects, 0x1800d8924..); setters call that through the scene system's vf 0x458
    (0x18005fc6f, 0x1800d883a, 0x1801664dd).
  - The render-view setup 0x1800f4ce0 (strings "#%s/SetupGpuCull-RenderView", "Thread_RenderViewLayer") starts
    two masks at ~0 (0x1800f5221 / 0x1800f5228), ANDs each layer's +0x480 / +0x488 into them (0x1800f5318..40),
    then unconditionally ORs 0x1000000000000000 into the second (0x1800f5496 / 0x1800f54a0 / 0x1800f54be), and
    stores the first at cull-request +0x1c0 and the second at +0x1c8 (0x1800f54ef / 0x1800f54f6; the request is
    rsi, set at 0x1800f4d7c, kept in [rbp+8] 0x1800f4dd4 and passed on at 0x1800f5888).
  - 0x1800f5891 calls CSceneSystem::Thread_CullView 0x1800ef980 (string at 0x1800efbe2) with that request as
    param_3; it captures &param_3 (lea [rbp+0x77], the r8 home, 0x1800efc07) in the job at captures +8; the job's
    vtable 0x1805f1020 slot 1 = 0x18010b720 (rcx = job+8, jmp 0x1800f0130), which passes [[captures+8]] = the
    request as rdx to the walker 0x1800f0460 (0x1800f024f / 0x1800f025e / 0x1800f0282; r12 = rdx at 0x1800f048d).
  - The walker loads +0x1c0 into r10 and +0x1c8 into r11 (0x1800f0704 / 0x1800f070e) and for each entry skips it
    (jne 0x1800f1061) unless (flags & r10) == r10 and (flags & r11) == 0 (0x1800f078b..0x1800f079d), before the
    bounds test.
  So any object with the bit set is dropped by every view 0x1800f4ce0 sets up. Other readers skip such objects
  too: the light-probe-volume upload 0x1801ba8f2 ("UploadLightProbeVolumeConstants"), BLAS building 0x18008ef97 /
  0x18008f09a. (0x18021ba1f is an unrelated overflow constant in a hex parser; SCENEOBJECTFLAG_DELETED is bit 62,
  the assert at 0x1800d73b1.) Port changed: the slab and post keep their meshes for picking but write no colour
  and no depth, their edge lines and selection stencil are gone, and the z = 0 square and grid moved from the
  slab top (2.07 / 2.06) to z = 0. The outline line loop (orange when selected) had already become the filled
  square, black at alpha 0x18, in every state. The active squares (0xc040c040 / 0x4040c040)
  are outlines at z = 0 [D 2026-12-24] (the port had filled squares at z = 2.05). The selection outline does not draw the slab [D 2026-12-24]:
  its stencil is a layer of the same view (TOOLBAR.md, SetupRenderLayers), so it gets only the objects that view's walker
  0x1800f4ce0 kept.
- Port: `marker.ts`; `components/WorkplaneMarkerNode.tsx` (drawn from `viewport/components/NodeObject.tsx`:
  all of the above; the scale is set per frame on an inner group that keeps its own matrix; the camera
  glyph in `MarkerCameraGlyph.tsx`; the square and grid at z = 0, see above); `lib/vmap/load.ts` / `save.ts` (element
  CMapWorkplaneMarker: CMapNode base + transform block + `reorientCamera` [D 2026-12-11, port changed: vf10 0x180a94d60 is
  CMapLocator's vf10 with no DM attribute of its own; vf29 0x180a94e80 calls CMapNode::RegisterEmbeddedProperties 0x180861b30
  (origin … randomSeed) and then 0x180a95c40 (m_bReorientCamera); test `marker-io.test.ts`]); the active
  marker per session in `work-plane-store.ts`; the double-click in `instances/instance-commands.ts`.
  Test: `marker-io.test.ts`.

The scale and box gizmos with a work plane that is moved but not turned [D 2026-12-24]: IsDefault tests the origin, so
0x1800cf0e0 takes the set's box through the plane's to-local matrix (vf 0x168) and the box, the handles and 0x1806c0e20's
snap all count from the plane's origin. The port did not test the origin and snapped from the world's there (fixed). The translate, rotate and pivot gizmos and MoveSelected are ported (0x18090b5f0, 0x18035bd30, 0x1806c49c0).

## 10. ScreenToWorkplane and the cursor text [D]
- ScreenToWorkplane 0x180170f00: the plane through the work-plane origin whose normal is the plane axis
  nearest the view's forward (0x1801707e0); the view ray at the screen point against it; parallel or miss →
  the view's screen-to-world (vf 0x58).
- Status-bar cursor 0x1801f48b0: that point in work-plane coordinates (0x180925290); "xy@% 4d, % 4d" (x, y)
  Top, "yz@" (y, z) Front, "xz@" (x, z) Side, each cast to int. 3D views: with exactly one item in the
  current mode's set, "   [dist: %.1f]" from the camera to its origin (+0xa0) or, without a node, its bounds
  centre; else empty. Port: `cursor-dist.ts`.
- New Cordon's box centre: ScreenToWorkplane at the first 2D view's centre.
- Port: `screen-to-workplane.ts`, `viewport/components/Viewport.tsx`, `cordons/cordon-commands.ts`
  (`defaultNewBox`). Test: `screen-to-workplane.test.ts`.
