# G21 [I] items: views and transform pins (group VIEWS_PINS)

hammer.dll 20261112 (Ghidra / ReVa), 2026-12-11. Each item lists the [I] text as it was, the functions read, the
Hammer behaviour, what changed, tests and the perf cost.

Summary: 1, 3, 4, 5, 6 (follow-up) and 7 are closed, plus backup `EntityNames.tsx:10`. 2 is **not closed** (reason below).

---

## 1. ToggleSingleView with no +0x80 view: CLOSED

**Was** (`web/src/stores/editor/view-slice.ts:87`): "With no pane under the mouse it takes the +0x80 view's slot
(FUN_18013faa0 + FUN_1813173a0); with none, FUN_18013faa0 returns 0 and the slot search matches an empty slot or none
[I: treated as none, nothing happens]."

**Read**

- `Cmd_ToggleSingleView 0x18013f930`: runs for each frame of the session (+0x108 / +0x110). When the frame is not
  maximized (`FUN_181317550`: `+0xa4 != -1`), it takes `FUN_1813173d0(frame)`. If that is 4, it takes the first view of
  `CMapViewMgr +0x58` whose vf 0x18 is true, then `FUN_18013faa0(session, view)` and `FUN_1813173a0(frame, pane)`. A
  slot < 4 goes to `FUN_181317a60(frame, slot)`. When maximized: `iVar5 = FUN_180847620(frame)` (= `+0xa4`), then
  ApplyLayout. Then `FUN_181317430(frame, slot)`: if that pane is a CQHammerPaneContainer with a map view,
  `SetActiveView(mgr, view, 2)` and focus.
- `FUN_1813173d0`: the first slot (+0x58..+0x70) whose pane is non-null and `QWidget::underMouse`, else 4.
- `FUN_18013faa0(session, view)`: `if (param_2 != 0) { … search every frame's panes (FUN_181317440) and the
  floating pane containers (qFindChildren on g_pHammerApp+0x230) for the one whose +0x58 → +0x48 is view … }
  return 0;`. With a null view it returns 0 at once.
- `FUN_1813173a0(frame, p)`: `for i in 0..3: if (frame[+0x58 + 8i] == p) return i; return 4`. With p = 0 this is
  the first **null** slot.
- `ApplyLayout 0x181317c30`: for each slot i, `table 0x1821ff128[layout*4 + i]` zero → the pane is deleted
  (`vf 0x170`, pane `vf 0x18(1)`) and **the slot set to 0** (`param_1[0xb + i] = 0`); non-zero → the pane is kept,
  or created (`vf 0x168` = CreatePane) when null. So the null slots are exactly the slots the layout hides.
- `FUN_181317a60(frame, slot)`: hides and resizes every other non-null pane to 0, reparents it, empties the box
  layout, then `QBoxLayout::addWidget(frame+0x58[slot])` (a null widget here: Qt adds nothing), `+0xa4 = slot`, and
  focuses nothing (`this` stays null).
- `FUN_181317430(frame, slot)` = `frame+0x58[slot]`: null for that slot, so nothing is activated.
- Pane deletion: the CQHammerPaneContainer's map-view pane dtor (`CQHammerMapViewPane vf3 0x1801d7620`) calls
  `FUN_1801d77d0(pane, 0)`. That clears the manager's +0x30 / +0x38 if they hold the view, removes the view from
  +0x58 and from the MRU +0x40, deletes the CMapView and activates no other view. `CMapViewMgr::CreateView
  0x180181fb0` appends a new view to both lists. The `CMapView` ctor 0x18016d3b0 zeroes +0x80.

**Hammer:** with no pane under the mouse and no `+0x80` view, the first slot the layout hides is maximized: the
frame shows no view and nothing is activated. ToggleSingleView again restores the layout. A layout that shows all four
slots (Four-View Quad) has no null slot, so `FUN_1813173a0` returns 4 and nothing happens. ApplyLayout deletes the
views of the hidden slots, so a deleted `+0x80` view leaves no view with `+0x80` set. The new views join the MRU
last, in slot order.

**Changed**

- `stores/editor/view-slice.ts`:
  - `paneSlots(layout)`: the slots that hold a pane.
  - `applyLayoutPanes(from, to, …)`: keeps the panes of slots shown before and after. It clears `frameView` when its
    slot is deleted, and orders the MRU as kept views, then new views in slot order. A slot with no pane has no
    CMapView, so it is not in the MRU at all (round 2: round 1 appended the empty slots after the views, which made
    paste's FUN_180147420 centre on a hidden 2D view in layouts that hide one). The start-up MRU is the default layout's
    shown slots in slot order (`paneSlots(6)` = 0, 1, 3), not 0..3. Read in round 2: ApplyLayout 0x181317c30 walks
    slots 0..3 in order (`param_1[0xb..0xe]`), creating a pane (vf 0x168) for a shown slot that has none and
    `setParent(pane, frame)` (Qt appends a new child; the same parent again is a no-op). A map view gets its CMapView
    only when a session attaches: `CHammerApp::OnActiveEditorSessionChanged` 0x180126000 walks the frame's panes in
    `qFindChildren` order (child order = creation order) and calls `FUN_1801e9270(pane, session)` → `FUN_1801d7710` →
    `FUN_1801d77d0(pane, session+0x130)`, which removes the pane's old view from the old manager and
    `CMapViewMgr::CreateView`s a new one in the new manager (appended to +0x58 and the MRU +0x40). The asset pane
    (+0x60) goes to `FUN_1801be570` instead and gets no CMapView. So a session's MRU starts as the map-view panes in
    creation order: slot order for the start-up layout. New open item: on every session switch Hammer rebuilds the
    MRU this way, while the browser's session frame (features/session-switch/session-frame.ts) restores the saved
    per-session order; and the browser's MRU also holds the asset pane's slot, which Hammer's does not.
  - `toggleSingle`: falls back to the first empty slot, and activates only a slot that holds a map view.
- `features/viewport/view-hosts.ts` `visibleViews`: a maximized slot that holds no pane shows nothing.
- `features/viewport/components/Viewports.tsx`: the arrangement of an empty maximized slot is empty.

**Tests:** `view-slice.test.ts` has two new tests: the empty-slot maximize with restore and the quad no-op, and the
ApplyLayout `frameView` / MRU rules. `active-frame.test.ts` gets the visibleSlots of an empty maximized slot.

**Perf:** a store write per command or layout change, over at most 4 slots; nothing per frame.

## 2. New pane camera: NOT CLOSED

**Was** (`view-slice.ts:11`): "[I: the slot's camera is kept, a new CMapView would start from its default pose]".

**Read**

- `CreatePane` (CQHammerSplitterFrame vf45 0x1801f1820) → `Cmd_2D_Top_etc 0x1801ecb30(pane, 0, 3, 6)`. That makes a
  CQHammerMapViewPane (`FUN_1801d6b40`) → `CMapViewMgr::CreateView` → `CMapView` ctor 0x18016d3b0 (the per-type camera
  saves at +0x16c0 + type·0x28 are zeroed, so none is "saved") → `CMapView::Init` → `SetViewType 0x18016e650`.
- `CBindableCamera` 0x1814a19b0 → CCamera ctor `FUN_181420d00`: origin 0, identity frame, fov +0x68 = 90.
- `SetViewType` for a 3D type with no saved state: `FUN_1814229b0(cam, fov clamp(5..170, DAT_1824c9538))`, then
  **`FUN_180886bc0(doc, cam)`**: `elem = g_pDataModel->vf 0xa8(rootElement(doc+0x80)+0x150)` (the root's
  `defaultcamera` CStoredCamera, DOCUMENT.md §1), `SetOrigin(cam, elem+0x98 position)`, and for a perspective camera
  `FUN_181422b90(cam, elem+0xb0 lookat)`. Then `FUN_181422f90(cam, 1.0)`.

**Why not closed:** a new 3D pane starts at the map's `defaultcamera` position, looking at its `lookat` (new maps:
position (0, −1000, 1000), lookat 0, `lib/vmap/new-file.ts`). The browser does not read `defaultcamera` on load.
Reading it needs `lib/vmap/load.ts`, which the brief bars for this session. The writers of `defaultcamera` (for
example on save) are not traced either. The ViewController / restoreCameras first-mount pose
(−620, −560, 420; yaw 45°, pitch −28°) has no decompile source for the same reason. Next step: load `defaultcamera`
into the document, give a recreated 3D pane (and a fresh session's 3D views) that pose through `FUN_181422b90`'s
look-at, and clear the slot's per-type `saved` entries (the ctor zeroes all four).

## 3. PinToObject's view: CLOSED

**Was** (`features/transform-pins/pin-commands.ts:41`): "Hammer takes the first view whose vf 0x18 is true [I: the
view under the mouse]".

**Read**

- `CToolSelection::Cmd_PinToObject 0x1803a3690`: the first view of `CMapViewMgr +0x58` (session +0xf0 → +0x130) whose
  vf 0x18 is true, else return.
- CMapView primary vtable 0x181dfd618 (ctor 0x18016d3f0 stores it at +0): slot 3 = `0x18016b360` (`+0x80 != 0`), the
  view SetActiveView last activated (UI.md "active view frame"). Slot 10 (0x50) = `0x1801797e0`, slot 13 (0x68) =
  `0x18016f600`.
- `FUN_1803a32e0(view)`: `pos = view.vf 0x50`, `view.vf 0x68(pos, hits, 0, 1, 0)`, the first hit whose vf 8 is true →
  node (`hit − 0xd8`).
- `CMapView vf10 0x1801797e0`: `FUN_181306530` → `FUN_18130ec90(bindMgr)` = the ints at bindMgr +0x120 / +0x124,
  mapped through `view+0x60 vf 0x28` (mapFromGlobal, not clipped; POLYGON_TOOL.md §7). The +0x120 writers are
  `FUN_181312e00` (GetCursorPos each frame) and `CQInputBindManager::eventFilter 0x181313500` (installed on the
  QApplication), so this is the one global cursor.

**Hammer:** the target is picked in the `+0x80` view (`frameView`) at the global cursor, mapped into that view and
not clipped to it. With no `+0x80` view, nothing happens.

**Changed:** `pin-commands.ts` uses `frameMapView()` (`views[frameView]`) and picks at the window pointer position.

**Tests:** none added. The command reads the live view controllers and the DOM pointer. The pick itself is unchanged.
**Perf:** none (one command).

## 4. The pin follow's "being transformed" set: CLOSED

**Was** (`features/transform-pins/pin-follow.ts:11`): "'Being transformed' is the set the gesture moves (+0x3c8 [I])."

**Read:** `FUN_180861950` = `node+0x3c8`. CMapNode scope vf0 `0x180850af0` (vtable 0x18175bb98 slot 0): `+0x2e8` of
the scope interface at node+0xe0 (= node+0x3c8) = mode. Then, for each handle in the child list (+0x118 count /
+0x120 data, resolved through `g_pDataModel vf 0xa8` and IsA-checked against `DAT_1824ca300`), the child's scope vf0
with the same arguments. This was already reversed in TOOLBAR.md §2.3 (2026-12-11), which also names the gesture
openers (CObjectSelectionSet vf57 0x180933760 and others). Re-read here.

**Hammer / port:** inside a gesture the selection and every descendant have +0x3c8 != 0. The callers already pass
`withChildren(selection)` as `moving`. Only the [I] note was stale.

**Changed:** the comment in `pin-follow.ts`. **Tests:** existing `pin-scope.test.ts`. **Perf:** none.

## 5. Pin helpers' "render pass is not mode 4": CLOSED

**Was** (`features/transform-pins/components/PinHelpers.tsx:3`): "the render pass is not mode 4 [I]".

**Read**

- `FUN_180b46250` (CMapNodeTransformPin draw): returns when `ctx+0x40 == 4`.
- `FUN_181444220` (per scene-object-list tool render): `FUN_18140e900(ctx, view, …, FUN_1800ba410(*list), …)`. The
  init stores param 4 at `ctx+0x40` (`*(int*)(ctx+0x40) = param_4`).
- `FUN_1800ba410` = `*(int*)(p+8)`, the list kind (list ctor 0x1814482e0). Kinds from the name tables 0x181442ff8 /
  0x1814421f0 (ENTITIES.md): 0 AllViews, 1 AllViewsDirectLight, 2 AllViewsIndirectLight, 3 AllViewsParticles,
  4 "View ScreenSpace", 5 WorldSpace, 6 ActiveView, 7 Lights.

**Hammer:** the helpers draw in every world-space list and skip only a view's screen-space overlay list. The port
draws them in the view's world scene, which matches.

**Changed:** comments in `PinHelpers.tsx`, TRANSFORM_PINS.md §5. **Tests / perf:** none (no behaviour change).

## 6. Local-mode gizmo snap frame origin: CLOSED (follow-up)

**Was** (`features/viewport/gizmo-snap.ts:30`): "the frame's origin is the pivot at drag start [I: the frame
origin]".

**Read: the snap frame**

- The snapper vtable 0x181e37398 (SELECTION.md §8.1), slot 4 `0x18035bd30`, calls `FUN_1800cfcb0(tool)`. That calls
  `CToolSnapHelper::Snap 0x18090b5f0(helper, 1, tool.vf 0x1d0() (the CGizmo), grid, angle, doc+0xda8, …)`.
- In `Snap`, when `param_2 == 1` and `S.space == 1` (`FUN_1802c3810`), it calls `gizmo.vf 0x58(&m)` and then
  `CWorkPlane::FromMatrix 0x180924be0(&wp, &m)`, which replaces the work plane. Then it builds `CSnapContext(grid,
  angle, &wp, helper)` and calls `SnapPoint`.
- The CGizmo vtable is 0x1816db450 (ctor 0x1806b6590). Its vf 0x58 `0x1806b6a40` calls the active helper's (`+0x58`)
  `vf 0x140` if one is set, or else copies `gizmo+0x18` (3x4).
  - vf 0x50 `0x1806b6a70` = `gizmo+0x18`.
  - The CTranslateGizmoHelper's vf 0x140 `0x1806b7a80` calls `helper+8`'s vf 0x50. `helper+8` is the CGizmo:
    `FUN_1806b8310`, called from the CGizmo ctor.
  - So the frame is always `gizmo+0x18`.
- `CGizmo::vf9 0x1806b6ea0` (setup) writes `gizmo+0x18 = param_9`, the **object matrix** (TOOLBAR.md §1.5), and
  `+0x48 = pivot`.
- The object tool's setup `0x1803a9f80` takes the object matrix from `FUN_1800cefd0`:
  - `first = set.vf 0x68`, the set's list[0], i.e. the first selected node.
  - `first.vf 0x5c0(set, &m)` first, as an override.
  - Else, for several nodes in local space with gizmo type 0 (translate), or for one node, `first.vf 0xa0` (origin
    +0xa0, angles +0xac).
  - Else identity.

**Read: what runs the setup during a drag.** `0x1803a9d80` → `0x1803a9f80` and its callers:

- **Drag begin**: `FUN_18039b670`, reached from the gizmo listener vf0 0x1803a7190. It sets **tool+0x3b2 = 1**.
- **Drag end**: `FUN_18039b840`, reached from listener vf2 0x1803a7cb0 and from `CObjectSelectionGizmoCommand` vf1.
  When +0x3b2 is set, it clears it and then runs the setup `0x1803a9d80`.
- **Per tick**: the listener vf1 0x1803a7430 runs `FUN_18039b9c0` / `FUN_18039bb00`. It does not reach the setup.
- **Event handlers.** `FUN_180397260` registers them with param_3 = 1:
  - `EventSelectionBoundsChange_t` → `FUN_1803a8fc0`. This is the event a moving selection fires. With +0x3b2 set it
    only calls `gizmo.vf 0xf8(bounds)`. That goes to helper vf 0xd8 `0x1806b8960`, which writes the helper bounds
    +0x1fc / +0x214 and does not touch `gizmo+0x18`. The setup runs only when +0x3b2 is clear.
  - `EventSelectionChange_t` → `FUN_1803a9450`. It calls the setup unconditionally, but only on a selection change.
    The one such change inside a drag is Shift-clone's first tick: the clones are copied where the originals stand,
    so the frame is the same.
  - `EventSelectionModeChange_t` → `FUN_1803a9740`. When +0x3b2 is set, it first ends the gizmo transform.
  - `EventSelectedObjectsTransformed_t` → `FUN_1803a9130`. No setup.
  - `EventMapNodeTransformCapabilitiesChanged_t` → `0x1803aa870`.
- **CToolSelection vf32 0x1803a9a80** is `OnManipulationModeChanged` (APP.md tool slot 32, called by
  `CToolManager::SetManipulationMode 0x18033a660`). It ends the transform first, the same way.
- The commands that call the setup (BakeTransform, SetOrientationToWorld, ClearPinOffset, …) do not run during a drag.

**Hammer:** in local space the grid runs along the object matrix as the setup left it before the drag: the node's
origin and angles, or the first selected node's for a translate of several. The frame stays fixed for the whole
drag. It is the pivot only when the pivot sits on the node origin.

**Changed**

- `gizmo-snap.ts` `constrainedSnapLocal(start, raw, axis, g, R, O)`: snaps in the frame with origin `O`, the same
  way `constrainedSnapPlane` does for a work plane.
- `TranslateGizmo.tsx` passes `t`, captured at drag begin (`Drag.t`), as `O`.
- `NodeTargetScope.tsx`: for a translate of several nodes in local space, `t` = the first selected node's origin.
  Before, it was zero. Components keep `t` = the component frame origin (`cs.vf46`, already their gizmo matrix).

**Tests:** `gizmo-snap.test.ts` gets a new test: with a pivot off the node origin, the snapped local X is measured
from the node origin and the pivot's local Y is kept. The existing local test now passes `O` explicitly.

**Perf:** none. It is the same arithmetic per tick, with one captured vector.

**Follow-up, round 2: the vf 0x5c0 override is ported (§6b below).** `node.origin` stays vf 0xa0's origin for
every other node, as `gizmo-frame.ts` already does for the single node.

### 6b. Control-point object matrix: CMapLatticeControlPointLocator::vf184: CLOSED (round 2)

**Was:** `vf 0x5c0` has one override, `CMapLatticeControlPointLocator::vf184 0x180a27310` (561 lines, vtable
0x1817a0678). `gizmo-frame.ts` did not port it, so a control point got its plain node frame (axes from its `angles`,
origin its own `origin`) for the gizmo axes and the local snap origin. TOOLBAR.md §1.5 open item 2.

**Read: who calls vf 0x5c0, and when** (`FUN_1800cefd0`, decompile in full):

```c
iVar3 = set->vf 0xe0();                                   // selected count
bVar1 = iVar3 >= 2 && FUN_1802c3810(&g_HammerSettings) == 1;   // several, local space
iVar3 = tool->vf 0x1d0() ? tool->vf 0x1d0()->vf 0x20() : 5;    // gizmo type (0 translate)
first = set->vf 0x68();                                   // list[0]
if (first) {
  if (first->vf 0x5c0(first, set, out)) return;           // the override, ANY count, ANY space, ANY gizmo
  if ((bVar1 && iVar3 == 0) || set->vf 0xe0() == 1) { first->vf 0xa0(first, out); return; }
}
FUN_180bfc0f0(out);                                       // identity
```

So vf 0x5c0 is asked first, before the count / space / gizmo-type test; vf 0xa0 only when it returns false. The
matrix is only read in local space (axes: CBaseGizmoHelper::vf1; snap: `Snap` with S.space == 1), so the port applies
it there. Every class but the locator has the base slot `0x18009db60` (`return 0`); checked: the lattice's own
vtable 0x1817a1088 slot 0x5c0 = 0x18009db60, slot 0xa0 = 0x1809eb280.

**Read: vf184 `0x180a27310(this, set, out)`** (decompile + disassembly 0x180a27310–0x180a282c0):

1. `parent = CMapNode_GetParent()`; unless `parent->vf 0x770("CMapDeformerLattice")` (IsA) → **return 0**.
2. `FUN_180a2d100(parent, &map)`: a hash map point index → locator node. It walks the lattice's `children`
   (+0x1f8 count / +0x200 handles, DOCUMENT.md), resolves each handle by `g_pDataModel` vf 0xa8, keeps the ones that
   are `IsA CMapLatticeControlPointLocator`, key = the locator's +0x4a8 (its index). An index already in the map is
   skipped (the first child wins).
3. `L = parent + 0x4c0`, the lattice: counts +0x2c nx / +0x30 ny / +0x34 nz (SetCounts 0x180c28620 writes them in
   that order), point count +0x40, float xyz points +0x48 (stride 0xc; rest grid 0x180c28240).
4. For axis k = 0, 1, 2 (three unrolled copies): `n = FUN_180c23d20(L, idx, k)` (the next point); look n up in the
   map (null when absent) and call `set->vf 0x50(node)`. True → the axis neighbour is n. Else `p = FUN_180c23dc0(L,
   idx, k)` (the previous point), the same test; true → p, else −1. (`set == null` would take n / p by existence
   only; FUN_1800cefd0 always passes the set.)
   - `FUN_180c23d20`: `yz = (nz+1)(ny+1)`, `r = i % yz`; k 0: `nx <= i/yz` → −1 else `i + yz`; k 1: `ny <= r % (ny+1)`
     → −1 else `i + 1`; k 2: `nz <= r / (ny+1)` → −1 else `i + 1 + ny`.
   - `FUN_180c23dc0`: k 0: `i/yz < 1` → −1 else `i − yz`; k 1: `r % (ny+1) < 1` → −1 else `i − 1`; k 2:
     `r/(ny+1) < 1` → −1 else `i − 1 − ny`; a negative result → −1.
   - `set->vf 0x50`: the object set is CObjectSelectionSet (vtable 0x181777258, RTTI 0x181e7c688; its slot 79 is
     `CSelectionSet<CMapNode*>::vf79` 0x1801df660, I_CLOSED_G21_MISC.md). Slot 10 = `0x180936b90`:
     `return FUN_1801b81b0(set + 0x20, &node) != -1`, a tree search of the selected nodes: **IsSelected**. A null node
     is never found.
5. `P = FUN_180c23cb0(L, idx)` (the point; (0,0,0) for an index outside 0..count−1).
6. Choice of X and Y (a, b, c the three neighbours; `dir(n) = VectorNormalize(P[n] − P)`, the subtraction subss):
   - a ≥ 0: X = dir(a); Y = dir(b) if b ≥ 0, else dir(c) if c ≥ 0, else the fallback over axes 1, 2;
   - a < 0, b ≥ 0: X = dir(b); Y = dir(c) if c ≥ 0, else the fallback over axes 0, 2;
   - a, b < 0, c ≥ 0: X = dir(c); the fallback over axes 0, 1;
   - all < 0: X = (1,0,0) (.rdata 0x181ddc348), Y = (0,1,0) (0x181de1700).
   - The fallback: `FUN_180a2d660(&r, &idx, k, L, &map, 0)` for both axes (both calls always run, 0x180a27c78 /
     0x180a27c9f). Its 6th argument (the set) is r13, which every path to 0x180a27b8a zeroes (0x180a27a28 / a3a / b3f /
     b63 / b7e): so the set test is skipped and it returns the next point, else the previous one, else −1. The first
     axis with one gives Y = dir(it); with none, Y = `FUN_180bfcec0(X)`.
   - `FUN_180bfcec0(v, out)`: `out = ((1 − v.z)·(v.y·v.y − 0) + v.z, 0, −v.x)` (1.0 at 0x181e51bb4, sign mask xorps),
     VectorNormalize, `k = ((out.z·v.z) + (v.y·out.y)) + (out.x·v.x)`, `out −= k·v` per component, VectorNormalize.
     (Unreachable for a real lattice: SetCounts keeps ny, nz ≥ 1, so every point has a y and a z neighbour.)
7. `Z = X × Y` (Zx = X.y·Y.z − X.z·Y.y, Zy = X.z·Y.x − X.x·Y.z, Zz = X.x·Y.y − X.y·Y.x), normalised inline;
   `Y = Z × X` (X.z·Zy − X.y·Zz, X.x·Zz − X.z·Zx, X.y·Zx − X.x·Zy), normalised inline. The inline normalise is
   VectorNormalize's: `len² = (z² + y²) + x²`, `sqrtss`, in [1e-17 (0x181e51ab8), 1e17 (0x181e51e4c)] → times
   `1/len` (1.0 0x181e51bb4); len == 0 → zero; else `FUN_180bfcdf0`.
   - `VectorNormalize 0x18009f970`: the same with `len² = (y² + z²) + x²`.
   - `FUN_180bfcdf0`: in double, `len = sqrt((y² + x²) + z²)`, `r = 1.0/len` (0x181e51c60), each `(float)(r·c)`.
8. `M = parent->vf 0xa0()` = CMapPoint::GetLocalTransform 0x1809eb280 (AngleMatrix 0x180bf51f0 of the lattice's
   angles and origin, `lib/vmap/angles-f32.ts angleMatrixF`).
   `FUN_180bfcfa0(v, row0, row1, row2)` thrice (X, Y, Z; v = (x, y, z, z) from the shufps 0x88): mulps then the
   shuffles 0xee / 0x44 / 0xe8 / 0xdd / 0xc8: lane i = `(v.z·m_i2) + ((v.y·m_i1) + (v.x·m_i0))`.
   `FUN_180bfde00(P.x, P.y, P.z, &M)` → `FUN_180bfcfe0`: `blendps` lane 3 with 1.0 (0x1821e3c40), mulps, shuffles
   0xee / 0x44 / 0x0e / 0x04 / 0xdd / 0xc8: lane i = `((1·m_i3) + (P.y·m_i1)) + ((P.z·m_i2) + (P.x·m_i0))`.
9. `out` (3x4 row-major, stores at 0x180a281b8–0x180a28255): `[Xx Yx Zx Ox; Xy Yy Zy Oy; Xz Yz Zz Oz]` with X, Y, Z
   the rotated axes and O = M·P. Returns 1.

**Hammer:** a selected control point's gizmo frame is the lattice frame turned to its selected neighbours: X runs
to the first selected neighbour along lattice x, else y, else z (towards the next point, else the previous one), Y to
the next such neighbour or, failing that, any neighbour of the remaining axes; orthonormalised (Z = X × Y,
Y = Z × X). A lone selected control point gets the lattice's own rotation. The origin is the lattice matrix times
the stored float point, not the locator's own origin. No FMA anywhere on this path.

**Changed**

- `web/src/lib/deform/control-point-frame.ts` (new, pure maths): `nextPoint` / `prevPoint` (0x180c23d20 /
  0x180c23dc0), `vectorNormalizeF` (0x18009f970 + 0x180bfcdf0), `perpendicularF` (0x180bfcec0), `rotateF`
  (0x180bfcfa0), `transformF` (0x180bfcfe0), `controlPointMatrix` (vf184), every op `Math.fround`ed in the binary's
  order; points are rounded to float as +0x48 stores them.
- `web/src/features/deformers/control-points.ts` `controlPointObjectMatrix(cp, lattice, kids, isSelected)`: the
  parent IsA test (null = vf184 returns 0), the index → locator map (first child per index), M = `angleMatrixF`.
  Browser-only guard: a lattice node without lattice data gives null (Hammer's always has it; such a node has no
  control points).
- `web/src/features/viewport/gizmo-frame.ts`: `objectOverride(node)` (vf 0x5c0 against the store's selection;
  cached per node while its lattice node and the selection array are the same objects); `gizmoFrame` and
  `objectsFrame` return its axes first in local space, for any count and gizmo type, as FUN_1800cefd0 does;
  `objectsOrigin(nodes, translate)` gives the matching origin.
- `use-gizmo-target.ts`, `NodeTargetScope.tsx` (the translate snap origin `t`), `object-gizmo.ts` (pivot frame) take
  the origin from `objectsOrigin`; `nudge.ts` gets the axes through `gizmoFrame`.

**Tests:** `lib/deform/control-point-frame.test.ts`: neighbour indices; the lane orders of 0x180bfcfa0 / 0x180bfcfe0
(values where the order changes the float result); VectorNormalize's zero and tiny-length paths, the perpendicular;
a lone control point = the lattice rotation and M·P; a rotated (10, 35, −20), bent (last column swung 30°, one
point lifted) lattice with a selected x neighbour and with x + z selected (orthonormal, X along the neighbour, the
whole 3x4 pinned bit for bit); z only (Y falls back to x); the perpendicular branch. `features/deformers/
deformer-follow.test.ts`: `controlPointObjectMatrix` on a lattice node's generated control points, and null without
a lattice parent.

**Perf:** O(1) per call apart from the lattice's children (O(points) ≤ (nx+1)·16) and a Set of the selection, both
only when the first selected node is a control point and its lattice or the selection changed (cached). No per-frame
work.

**Doubt:** none for vf184 itself: every op, constant and branch is read from the disassembly. The bit-exact pins are
the port's own values (no Hammer capture); they lock the op order read above.

## 7. Leaving an instance: the event's evt[0]: CLOSED

**Was** (`features/workplane/instance-lock.ts:26`): "`previous`: the event's other instance (evt[0]) … [I: the event's
first field is taken to be the previously edited instance]".

**Read**

- Stack apply `0x180931ee0`: `local_160 = stack+0x28`. `local_138 = FUN_1808a4a00(+0x28)` (the list's last entry)
  is read **before** the change. The list is cleared (`FUN_1808a4b10`) and refilled with the stack entries whose vf0
  IsA `"CMapInstance"` (`vf 0x770`, `FUN_1808a3d80`). `uVar7 = FUN_1808a4a00(+0x28)` after the refill. Then
  `FUN_180887820(doc, oldTop, newTop, local_138, uVar7)`.
- `FUN_180887820`: `if (param_5 != param_4) { evt = {param_4, param_5}; FUN_18086f1e0(doc+0x20, &evt);
  FUN_18086f1e0(session+8, &evt) }`. `FUN_18086f1e0` registers / posts **"EventActiveInstanceChanged_t"**. The
  `{param_2, param_3}` pair goes to `FUN_18086f050`, "EventActiveEditScopeChanged_t".
- Handler `0x180138a20`: `plVar5 = evt[0]`, `plVar2 = evt[1]`. With no lock and no evt[1]: the default plane, centred
  on evt[0]. Otherwise the plane is `FromMatrix(evt[1].vf 0xa0)`, centred on evt[1].

**Hammer:** evt[0] is the previously edited CMapInstance, evt[1] the new one, as the port has it.
`active-instance.ts` passes the closed instance as `previous` when leaving. On entering it passes null, which the
handler never reads in that case.

**Changed:** the comment in `instance-lock.ts`. **Tests / perf:** none (no behaviour change).

## Backup: EntityNames offset: CLOSED

**Was** (`features/view-toggles/components/EntityNames.tsx:10`): "The offset is read as screen pixels, y down [I]".

**Read:** `FUN_18141c810` copies the offset argument (`param_4`) into the scene text descriptor (`local_a8`, align
3 / 3, `local_9c = 3`, `local_98`) and makes the object through `g_pSceneSystem vf 0x120` with ±100000 bounds. The
layout side is already recorded in MISC_COMMANDS.md §3.1 [D]: CTextListSceneObjectDescriptor vf1 0x18143c7d0 and
materialsystem2 CTextLayout vf 0x90 0x180060200 / pen 0x180060830, y down. That part was not re-read this session.

**Changed:** the comment in `EntityNames.tsx` (no behaviour change).

## Independent check, 2026-12-24

Branch recheck-g21. Every row was read again by a second person against hammer.dll 20261112; the addresses are the ones that
person read in this check. "Not read" names what the row cites and this check did not open.

| row | verdict | read |
| --- | --- | --- |
| 1 ToggleSingleView | holds | 0x18013f930, 0x1813173d0, 0x18013faa0, 0x1813173a0, 0x181317c30, table 0x1821ff128. Not read: 0x181317a60, 0x1801d77d0, 0x180181fb0 |
| 2 new pane camera | holds (closed after this list) | 0x18016e650, 0x180886bc0, 0x181422b90 |
| 3 PinToObject's view | holds | 0x18016b360, 0x1803a3690, 0x1803a32e0, 0x1801797e0 |
| 4 "being transformed" set | holds | 0x180850af0, 0x180861950 |
| 5 pin helpers' render pass | holds | 0x180b46250, 0x181444220, 0x180847a30, 0x180847a60, 0x180847b60, 0x180866d90 |
| 6, 6b local snap frame, lattice point matrix | holds | vf184 0x180a27310, 0x180c23d20, 0x180c23dc0, 0x180bfcfa0, 0x180bfcfe0, 0x180a2d660, 0x1800cefd0, 0x1806b6a40, 0x18090b5f0, 0x18035bd30, 0x1800cfcb0, 0x1806b7a80, 0x1806b6ea0, 0x1803a9f80, 0x1803a9d80, 0x18039b670, 0x18039b840, 0x180924be0. Not read: 0x180a2d100 |
| 7 leaving an instance | fixed (cd19e703): undo / redo of Activate / Deactivate and opening or leaving a prefab post the event too (WORKPLANE.md §6) | 0x180931ee0, 0x180887820, 0x180138a20, 0x1808a4a00, 0x1801635d0, 0x180932950, 0x180931b90, 0x18088dfa0, 0x18088bc60, 0x18086f1e0, 0x1809eb280, 0x180924be0, 0x180141f70 |
| Backup EntityNames offset | holds; lights got no name (fixed since, `EntityNames.tsx`) | 0x18141c810, 0x1808956f0. The text layout side was not read again |

EntityNames: 0x1808956f0 draws for every CMapEntity, lights included. `EntityNames.tsx` leaves out nodes whose `kind` is
'light'; the condition should be `n.kind !== 'entity' && n.kind !== 'light'`. The file belongs to branch i-items-g28-view.
