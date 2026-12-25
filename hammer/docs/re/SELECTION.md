# Selection: click, box, lasso, hover and mode conversion (hammer.dll 20261124)

What this covers: how every selection mode turns a mouse action into a selection change. That
includes the pick rays and radii, how a hit becomes a node or a component, the modifier semantics,
box and lasso rules (inside or touching, occlusion), double-click actions, the selection-mode
switch and its conversions, and the colours and marker sizes used to draw the selection.

Build: hammer.dll 20261124, image base 0x180000000. This is static analysis only: ReVa decompiles on
:8081, plus PE disassembly (`disasm.py`, `vt.py`). Names are in `tools/re/names/manual_selection.json`.
Machine-readable constants are in `docs/data/selection_rules.json`.

Tags:
- **[D]** decompiled or disassembled and read.
- **[I]** inferred from callers, argument use or naming. Not read to the end.

Related docs:
- `APP.md` §3 (the tool table, `SetActiveTool`), §4 "Picking path" and §5 (input phases);
- `MESH.md` §7 (the component sets) and §8 (CBaseMeshSelectionTool slots);
- `DOCUMENT.md` (node vtable slots 44/51/93/94/95/117/118).

## 0. Input timing that every selection command depends on [D]

Selection commands are bind commands. The phase numbers are the ones in `APP.md` §5. Two
`CActiveCommand` rules matter here.

- **Creation** (ctor 0x181305ac0):
  - A command with a drag callback (phase 2) and without the small-drag flag starts in state 1.
    It waits for the drag threshold: 5 px (a cmd+0x30 == 1 command has none: it drags from its first move).
  - Every other command starts in state 5, with a **hold timer of now + 0.2 s**.
  - Reaching the drag threshold also arms the timer: state 5, now + 0.2 s (0x181306550).
- **Frame tick** (`CQInputBindManager` vf2, 0x181310c90): when the hold timer has elapsed it logs
  `EXEC-HELD`, invokes **phase 4 (held)** once and disarms the timer. Phase 4 is therefore
  "held for 200 ms". It is **not** a per-frame tick (correcting APP.md's [I] label).

Release (0x18130d2e0) fires phase 5 (click) only when nothing was dragged. It then fires phase 6
(end).

## 1. Selection manager and per-mode sets [D]

`CSelection` (vtable 0x181768548, ctor 0x18089d440) is `CMapDoc+0x120`. CMapDocSession+0x130 is
the same object.

| off | field |
|---|---|
| +0x08 | CMapDoc* |
| +0x10 | **selection mode** (0 Groups, 1 Objects, 2 Meshes, 3 Vertices, 4 Edges, 5 Faces, 6 Nav, 7 Dota tiles); read by `0x180089690` |
| +0x30 | CUtlVector of **pick candidates** (0x18-byte CUtlVector<CMapNode*> each) |
| +0x48 | current candidate index (-1 = none) |
| +0x50 + 8·mode | the set for each mode |

The sets, by slot:

| slot | set | ctor |
|---|---|---|
| [0], [1], [2] | three separate `CObjectSelectionSet` (vtable 0x181777258), with their mode at +0x54 | 0x180933030(…, mode) |
| [3] | CPolyVertexSelectionSet | 0x18090c110 |
| [4] | CPolyEdgeSelectionSet | 0x1809138d0 |
| [5] | CPolyFaceSelectionSet | 0x18091b820 |
| [6] | mixed set (CMixedSelectionSet family, ctor arg 6) | 0x180b838e0 |
| [7] | Dota tile set | 0x180b22d20 |

Every selection goes through the active set, `sets[mode]`. The calls:
- `ApplyToActiveSet(list, op)`: 0x1808a3050;
- `SelectItems`: set vf7 (+0x38);
- `Clear`: vf23 (+0xb8);
- `IsEmpty`: vf27 (+0xd8);
- `CanSelect(item)`: vf89 (+0x2c8);
- the change bracket: vf68/vf69 (+0x220/+0x228).

### Selection operations (one numbering everywhere) [D]

| op | meaning | where read |
|---|---|---|
| 1 | replace: clear the set, then add | `CSelectionSet<CMapNode*>::SelectItems` 0x1801e0540; components 0x18036b0b0 etc. |
| 2 | add | 0x1801e15e0 |
| 3 | remove | 0x1801e15e0 |
| 4 | toggle: items in the list that are already selected are removed, the others added | 0x1801e15e0 |
| 5 | replace only if some item is not already selected (all already selected: no change) | 0x1801e0540; components 0x18036b0b0 |

The modifier to op mapping is the same in every tool [D]. It is `add = SELECTION_ADD_KEY = Shift`,
`remove = SELECTION_REMOVE_KEY = Ctrl`:

    op = add ? (remove ? 4 : 2) : (remove ? 3 : 1)

So **Ctrl+Shift toggles**. Where the modifier indices come from:
- ToolSelection: `AddObjectToSelection` index 1, `RemoveObjectFromSelection` index 2. Read at
  0x1800ce930, 0x1800cecf0, 0x1800cd720 and 0x1803a6c50.
- Component tools: `SelectionAddModifier` index 0, `SelectionRemoveModifier` index 1, in slot 73
  `UpdateSelectionModeFromModifiers` 0x1800b2120 (face 0x18037f330). The result is stored at tool+0x148.
- A modifier press or release re-runs slot 73 (0x1800b5340), so the op follows the keys live.

### Item order inside a set [D] (0x1801e15e0)

- Added items are **appended** (the newest is last).
- With object sets (flags = 2, `0x180937890`), adding a **single** item that is already selected in
  op 2 **moves it to index 0**.
- Removing a single item (op 3, n = 1) is swap-with-last.
- Removing several, or toggling, compacts the array in order.
- `CanSelect` (vf89) filters adds unless flag 1 is passed. The object set's (0x1809369b0) refuses an item with a selected
  ancestor, the open edit scope's own node (0x180885620) and, unless set +0x50 is 1, a node outside the scope
  (0x180881d60). Port: `stores/editor/can-select.ts` (the scope test is the instance feature's).

## 2. Objects / Meshes / Groups: CToolSelection (tool id 0)

### 2.1 Bindings and when each is live [D]

Key bindings (`hammer_key_bindings.txt`):

| input | command |
|---|---|
| LMouse | Select, BoxSelect, MoveSelected |
| Alt+LMouse | SelectAndMove2D |
| MMouse | LassoSelect |
| Space | TranslateLasso |
| LMouseDoubleClick | ActivateObject |
| PgUp | SelectNext |
| PgDn | SelectPrev |
| Esc | CancelSelectOperation, and the session ClearSelection |
| Shift | Add modifier |
| Ctrl | Remove modifier |

Which commands can fire is decided by `CToolSelection::GetBindFlags` (0x1803a0150), matched against
each command's `required_flags`:

| bit | set when | used by |
|---|---|---|
| 1 | NOT (cursor over a selected object AND `bMoveSelectedEnabled`) | BoxSelect, LassoSelect |
| 2 | the cursor is over a selected object (the first hit's root is selected, tool+0x100 and +0x110 from OnMouseMove 0x1800ce0f0) AND `bMoveSelectedEnabled` | MoveSelected |
| 4 | the hot view is 2D (type ≤ 2), or there is no view | SelectAndMove2D |
| 8 | the hot view is 3D | — |
| 0x10 | manipulation mode 4 (pivot) | EndPivotManipulation |
| 0x20 | a box or lasso is in progress (tool+0x104 == 2) | TranslateLasso |

`bMoveSelectedEnabled` ("Allow drag move of selected objects", settings+0x1e) **defaults to
false**. So by default LMouse is Select + BoxSelect in **every** view, 2D and 3D, and MoveSelected
never fires. Objects move through the gizmo, which has its own bind target.

### 2.2 Click [D]

The `Select` command uses only phases 4, 6 and 7. State is kept at tool+0x104: 0 idle, 1 clicked,
2 box, 3 moving.

- phase 4, held 0.2 s (0x1800cea30): if state == 0, then state = 1, tool+0x108 = now + 500 ms,
  and `SelectAtCursor`.
- phase 6, end (0x1800cea70): if state == 0, `SelectAtCursor`. Then state = 0 in every case.
- phase 7, cancel (0x1800ceab0): state 1 → 0.

`SelectAtCursor` (0x1800ce930):
1. Take the first view with vf3 true (the hot view), and the current cursor position from view vf10.
2. Work out `op` from Shift and Ctrl.
3. Call `CMapView::SelectObjectsAtPoint(view, pos, op, bPathNodeMode = 0)` (0x18016fd50).
4. Invalidate.

So **selection happens on release**, at the release position (the cursor moved less than 5 px),
**or 200 ms after the press** if the button is still held. Holding on (vf29, §9.5) steps through the pick candidates every
500 ms. Port: `features/viewport/select-click.ts`. A drag that starts after those 200 ms
cannot become a box, because the box drag needs state 0.

`SelectObjectsAtPoint` (0x18016fd50):
1. If the selection mode is 3 (Vertices) it returns at once. Then it clears the pick candidates
   (0x18089e1b0).
2. It calls `HitTest(view, pos, results, flags = SelectBackfacing ? 1 : 0, radius = 1, extras = 0)`.
   Radius 1 means **one ray** through the cursor pixel.
   - The flags do not contain 8, so the **active tool's IHitTestable runs first**. For CToolSelection
     (0x1803a8dd0) that is the gizmo manipulator's hit-testable, then the tool renderable. If it
     returns hits, only those are used.
   - Otherwise `HitTestMapObjects` runs (the helpers of the selected objects), then the world.
     0x18016f1e0 [D 2026-12-22]: selected objects in selection order, each through 0x180861960 (its own helpers, then its
     children depth first); the first helper hit wins with its nearest hit. No map geometry is tested before it, so a
     mesh in front never hides a handle. Port: `viewport/manipulator-pick.ts`, `helper-order.ts`. Every helper with
     handles registers there (`addHandles`), and a tool's own HitTest without flag 8 asks `helperTakesPick` / `helperPick`.
   - The results are sorted (see §4.1).
3. For each hit, in sorted order:
   - If it is not a CMapNode (a gizmo or a manipulator), remember `sawNonNodeHit = true`.
   - Otherwise take `root = node->GetSelectionRoot(mode)` (vf94). A null root means "not selectable"
     and the hit is skipped silently.
   - A root already in the list is skipped.
   - Otherwise append it, and set `sawNonNodeHit = true`.
4. Path nodes: if a root is path-node-like (vf97) and one of its ancestors is also in the list, the
   ancestor (the path) is removed.
5. **Empty list:**
   - If `!sawNonNodeHit && op == 1 && selection not empty`: undo "Clear Selection", then clear.
   - Otherwise nothing changes. Shift, Ctrl or Ctrl+Shift on empty space keep the selection.
     A click on the gizmo never clears.
6. **Otherwise** each root becomes one **pick candidate**:
   - if the root is the node that was hit, `root->OnActivate(mode, 0, hit, &list)` (vf93; the base
     returns `[root]`, a lattice returns its control points);
   - otherwise the candidate is `[root]`.
7. Undo `"Select: " | "Deselect: " (op 3) | "Toggle Select: " (op 4)` + the first root's name.
8. `SelectPickCandidate(0, op)` (0x1808a3570) applies **candidate 0, the front-most**.

**SelectNext / SelectPrev** (PgUp/PgDn, 0x1800ce4d0 → 0x180888900 / 0x180888950):
- They need at least 2 candidates.
- They move the candidate index by +1 or -1, **wrapping** at both ends.
- They apply that candidate with op = Shift ? 2 : 1. The previous candidate is re-applied with the
  same op first, which is a no-op for 1 and 2.
- The candidates are the roots under the cursor at the **last click**. PgUp is the next one [D]
  (20261124, 2026-12-06; was [I]): the ToolSelection descriptor registers SelectNext with the byte 1
  (0x180398c16) and SelectPrev with 0 (0x180398ca1). 1 → 0x180888900 → SelectPickCandidate(-1, op): index + 1;
  0 → 0x180888950 → (-2, op): index − 1. Past the end the index wraps to 0, below 0 to the last. The apply
  (0x1808a3060) records no undo; op 1 clears then adds. ClearPickCandidates (0x18089e1b0) has one caller,
  SelectObjectsAtPoint. Port: `features/viewport/pick-candidates.ts` (click and PgUp/PgDn).

### 2.3 What a hit resolves to: `CMapNode::GetSelectionRoot(mode)` (vf94, 0x180851050) [D]

1. If node+0x371 (the selectable flag) is clear, the result is **null**.
2. Collect the ancestors (node+0x198, the parent chain). From the **top-most ancestor downwards**,
   the first ancestor whose vf95 `CapturesChildSelection(ancestor, node, mode)` is true is returned.
   So the outermost capturing ancestor wins.
3. Otherwise, if some element refers to the node through an attribute named `"target"`, and that
   element is a CMapInstance-type node (DAT_1824d7630) with byte +0x55f set, that element is
   returned. [D for the code; the meaning of +0x55f is I]
4. Otherwise: **null if the node is a group** (vf35 IsGroup); else the node itself.

The vf95 overrides:

| class(es) | captures when | addr |
|---|---|---|
| CMapGroup, SpawnGroup, Tile, TileMeshGroup, WeightedGroup, WorldLayer | `mode == 0` and the group has **no referrers** (it is not an instance target) | 0x1809ebc80 |
| CMapEntity, ChoreoAnchor, PathNode | the GameData class type (GDclass+0xc) is 5 = **solidclass**: `mode != 2`; otherwise `mode == 0` | 0x180896ab0 |
| CMapPath, Cable, NavLink | `mode == 0` | 0x18080e5f0 |
| CMapDeformer, DeformerPath, DeformerSimple | `byte +0x4b0 == 0`, in any mode | 0x1809db870 |
| CMapDeformerLattice | as a deformer, except that `CMapLatticeControlPointLocator` children are never captured | 0x180a28670 |
| everything else | never (0x18009db60) | |

Two other vf94 overrides:
- CMapProxyInstance (0x180aa0fe0) climbs past proxy-instance parents and asks the first non-proxy
  ancestor.
- CMapMeshLocator returns itself; CMapTileObject returns null.

What each mode selects:
- **Groups (0):** the top-most non-referenced group (or world layer) above the hit. For a brush
  (solidclass) entity, point entity, path or cable that is not grouped, the entity or path itself.
  An entity also captures its own children.
- **Objects (1):** the hit node itself, except:
  - the mesh child of a **solidclass** entity becomes the entity;
  - children of an active deformer become the deformer;
  - groups never capture.
- **Meshes (2):** the hit node itself, even a mesh inside a solidclass entity. The entity no longer
  captures, but deformers still do.
- **Point entities in Meshes mode** stay selectable: nothing restricts the root to meshes in
  click-select. Eligibility only removes nodes whose root is null.
- **Prefab / instance contents:** the world hit test skips any node that has referrers, i.e.
  instance targets (`0x18086ca90`, `FUN_180864c00(node,0) > 0`). Instance contents are hit through
  the instance node itself, which becomes its own root. [D for the skip; I that the instance node's
  hit-testable stands in for the contents]

### 2.4 Box select and lasso (BoxSelect = LMouse drag, LassoSelect = MMouse) [D]

Both commands share one handler, with bound `LassoMode_t`: **BoxSelect = 2 (rectangle)**,
**LassoSelect = 1 (free-hand)**. The arguments are read at the registration in 0x180397800. Both are
live in 2D and 3D views (§2.1).

- phase 0 (0x1800cead0): state = 0. If view byte +0xd7 is set, `CLasso::Begin(view, cursor, mode)`
  (0x181427960) at tool+0x2b0.
- phase 2, drag (0x1800ceba0):
  - if state == 0, state = 2;
  - if state != 2, nothing happens (a click-select already fired);
  - while **TranslateLasso** (Space) is held (tool+0x360), the whole polygon moves by the cursor
    delta (0x181429150);
  - otherwise `CLasso::AddPoint` (0x181429190).
- phase 6 (0x1800cecf0):
  - `CLasso::End` (0x1814256f0);
  - if state == 2: `ApplyBoxSelect(op, lasso, settings.LassoSelectIntersecting)` (0x1800cdea0);
  - then state = 0.

`CLasso`:
- Points are integer pixels, clamped to `[1, viewport − 2]`.
- Box mode keeps 4 points: press corner, (press.x, cur.y), cur, (cur.x, press.y).
- Free-hand appends a point when it differs from the last one. Three points on one horizontal line
  collapse.
- `End` drops a duplicated closing point and needs at least 3 points. It computes the polygon bbox
  **padded by 2 px**, clamped to the viewport. It builds the scanline edge table and a float
  depth/mask buffer of w·h, plus a sub-frustum for that rectangle.
- `IsEmpty` (0x181426240): `points ≤ 2 || w ≤ 0 || h ≤ 0`.

`ApplyBoxSelect` (0x1800cdea0):
1. If the lasso is empty, nothing happens.
2. `CollectNodesInLasso(doc, mode, lasso, out, intersecting)` (0x1800cd870). It walks the active
   world's tree **post-order**, children before parents. Every node is visited, but a node is
   *tested* only when all of these hold:
   - it is not hidden (0x180866b50);
   - it is not the world;
   - it has no referrers (it is not an instance target);
   - `vf44 CanLassoSelect` is true. CMapEntity (0x180896af0) is false for solid classes and for classes with
     `no_lasso_select`, and needs a visible helper (+0x9c) whose vf49 is true; a mesh (0x1808f0770) needs a face that is
     not hidden; a path (0x18080e610) must be drawn, its nodes (0x1808226a0) follow it
     (`features/viewport/lasso-classes.ts` has the whole list);
   - it is in the active world;
   - it is inside the current prefab/instance edit context, when there is one.
3. The test for each such node:
   - The world bounds must **touch** the lasso (0x181425d90). If they lie **entirely inside**, the
     node is accepted (0x181425cd0).
   - Otherwise the geometry decides (`MapNode_TestInLasso` 0x18015e160, with `full = !intersecting`):
     - meshes: their **vertices** (0x18015da60, each by TestPoint 0x181425f30, under the active lattice): `full` needs
       every one inside, else any one does; a face that crosses the lasso with no vertex inside does not count;
     - static overlays: the box of ±½ OverlayBoxSize (settings +0x9a8, 16) through their transform (0x180907360);
     - model helpers: the vertices of every mesh and draw of the model (0x18015dd40), the same rule;
     - instances: recurse into the target with the instance transform;
     - nodes with children whose vf45 is true: **all** visible children must pass;
     - otherwise the oriented local bounds.
4. Each accepted node is replaced by `GetSelectionRoot(mode)`. A root that is not the node and
   claims the node through its vf230 container is skipped. Duplicates are allowed; the set ignores
   them. The tool's vf 0x1e0 then filters the list (true for ToolSelection; ToolPhysics 0x18035fee0 keeps what
   CanSimulate answers 1 for), from the last item to the first, a refused one replaced by the last.
   Port of 2-5: `region-objects.ts`, `lasso-geometry.ts`, `lasso-classes.ts`, `region-apply.ts` (g27, 2026-12-23).
5. If `count == 0 && op != 1`, nothing happens. Otherwise: undo `"Box Select %d Objects"`, then
   `ApplyToActiveSet(list, op)`. A **replace-box over empty space clears** the selection.
6. **No occlusion test** for objects. Box-selecting objects always "selects through".
   `Lasso select through` only affects components.

`CancelSelectOperation` (Esc, 0x1803a6b60): if a lasso is active, cancel it. Otherwise, if not
moving, the session `ClearSelection`. Otherwise cancel the move.

### 2.5 Double-click: ActivateObject (0x1803a6d50) [D]

1. `HitTest(pos, flags 8, radius 1)`. Flag 8 means the tool's hit-testables are skipped.
2. No hit: if the session is not in a prefab/instance edit context, the document handler 0x18088bc50
   runs [D] (2026-12-11; was [I: it leaves edit mode]; 20261112 0x18088bc60): it pops the top of the active
   edit-scope stack doc+0x98 (0x180931b80) and selects the closed scope node (0x180143e00); with an empty stack
   nothing changes. Port: instances `deactivateInstance`; test active-instance.test.ts.
3. Otherwise take the top hit node, and `root = GetSelectionRoot(mode == 0 ? 1 : mode)`.
   **Double-click in Groups mode resolves as Objects.** A top hit that is not a CMapNode, or a null root,
   ends the command: later hits are not tried [D] (20261124). Port: view `pickActivate`.
4. `root->OnActivate` (vf93) fills a list.
   - If the list is only `[root]`:
     - CMapWorkplaneMarker: aligns the workplane.
     - CMapSavedCamera: moves the view camera.
     - Otherwise `0x180138b20`:
       - a lattice control point uses its parent;
       - **a mesh does nothing**;
       - a DotaTileGrid switches to tool 25;
       - a node with a vf230 sub-editor enters it (0x180138c40);
       - otherwise **ShowObjectProperties** (0x1800ce7a0).
   - Otherwise (for example a lattice's control points) the list is applied with the modifier op,
     with undo "Select: …".

### 2.6 Hover (objects) [D]

`CBaseSelectionTool::OnMouseMove` (0x1800ce0f0) runs for every mouse move with the view's hits.
- It records which hit roots are already selected (tool+0x118). It sets tool+0x100 when the
  **first** hit's root is selected. That drives the bind flags of §2.1.
- `CToolSelection::OnMouseMove` (0x1803a0270) takes the first hit node and calls
  `node->vf 0x4d0(true, hits)` and `node->vf 0x4d8(op)`. That is a per-node hover state carrying the
  live modifier op. The previously hovered node gets `vf 0x4d0(false)` and `vf 0x4d8(0)`.
- How a node draws hover [D 2026-12-24]: vf 0x4d0 and 0x4d8 are empty in every node class but three.
  CMapDeformerLattice lights the hovered cage edge green, CMapLatticeControlPointLocator its marker in SelectionAdd /
  SelectionRemove (DEFORMERS.md §5), CMapSmartProp highlights a configuration's parts (SMART_PROPS_HAMMER.md §3.5). Port:
  `selection-tool/object-hover.ts`, `node-hover.ts`.

## 3. Vertices / Edges / Faces: CBaseMeshSelectionTool and the three poly tools

### 3.1 Bindings [D]

| input | command |
|---|---|
| LMouse | Select (shared handlers 0x1800b3f10 / 0x1800b4160 / 0x1800b42f0) |
| MMouse | LassoSelect (0x1800b4500 / 0x1800b45d0 / 0x1800b4700) |
| Space | TranslateLasso, only while a lasso is active (bind flag 2, `CBaseMeshSelectionTool::GetBindFlags` 0x1800b2390) |
| Shift / Ctrl | add / remove (op at tool+0x148) |
| LMouseDoubleClick | vertex and face SelectContiguous, edge SelectSingleLoop |
| Alt+LMouseDoubleClick | face SelectContiguousFiltered |

### 3.2 Click, paint and box with LMouse (0x1800b3f10 / 0x1800b4160 / 0x1800b42f0) [D]

**Press:**
1. Store the cursor (tool+0x160).
2. `UpdateHoverComponent(op, view, pos, filter)`, where filter = 2D view ? 0 :
   (SelectBackfacing ? 0 : 2).
3. Open the set bracket.
4. If the tool is not in transform-extrude mode (vf67):
   - undo "Select components";
   - **3D view**: `SelectComponentAtCursor(op, view, pos, 1)` at once, on press, and mark
     "painting" (+0x27c);
   - **2D view**: `CLasso::Begin(mode 2 = box)` instead.
5. Otherwise (vertex extrude via the Shift modifier): start a gizmo-style drag (vf68).

**Drag:**
- in a gizmo drag, move it;
- else if a lasso is active, add a point;
- else (3D) **paint**: `SelectComponentAtCursor(op == 1 ? 2 : op, view, cur, 1)`. Dragging in 3D adds
  (or removes, or toggles) every component the cursor passes over.

**End:**
1. If the 2D lasso is empty, it is a click: `SelectComponentAtCursor(op, view, pressPos, 1)`.
2. Otherwise `SelectComponentsInRect(op, lasso, occlude, cullBack, intersecting)` (vf64), with:

   | view and options | occlude | cullBack |
   |---|---|---|
   | 2D view, or `LassoSelectThrough` | 0 | 0 |
   | 3D, not through, `SelectBackfacing` on | 1 | 0 |
   | 3D, not through, `SelectBackfacing` off | 1 | 1 |

3. Close the bracket.

So in components:
- **2D views box-select with LMouse;**
- **3D views click or paint with LMouse;**
- **LassoSelect (MMouse, free-hand, mode 1) works in both.** Its End (0x1800b4700) uses the same
  flags and the undo "Lasso select components".

`SelectComponentAtCursor` (vf63: edge 0x18036b0b0, vertex 0x180392460, face 0x18037efc0):
1. Pick (§3.3) with filter = SelectBackfacing ? 0 : 2. This applies to **2D views too**.
2. With nothing hit and `bAlways` (callers pass 1), it continues.
3. op 5: if the component is already selected, nothing happens; else clear and add.
4. op 1: **clear the set, then add the hit**. So a click on empty space in replace mode **clears**.
5. op 2, 3, 4: add, remove or toggle the one component.
6. On a change: refresh the gizmo, invalidate.

### 3.3 How a component is hit [D]

The shared ray pick is `PickMeshFace(view, pos, radius, filter, onlyMeshes, keepDeformed, meshFilter)`
(0x1800b6340).

**HitTest flags** are `0x28` (no filter list) or `0x4028`:
- `|0x40` when onlyMeshes;
- `|1` when filter 0 (both sides);
- `|2` when filter 1;
- filter 2 adds nothing (front faces only).

What the flag bits mean:

| bit | meaning |
|---|---|
| 8 | skip the active tool's hit-testables |
| 0x20 | per mesh, stop at the **first ray that hits it**. The rays are ordered center, then (0,+k), (+k,0), (0,−k), (−k,0) for k = 1..radius−1 |
| 0x40 | only meshes and instances are tested (world walk 0x18086ca90) |
| 0x80 | include nodes whose +0x371 is clear |
| 1 / 2 | the face cull mode passed to the tracer (0x1808e8c20): flags&1 → 0 = no culling; flags&2 → 1 = front faces culled; neither → 2 = back faces culled [D] (2026-12-11; was [I]): 0x1808e9520 maps the flags, 0x181386600 picks the leaf (0 → 0x181391560, 1 → 0x18138a210, 2 → 0x18138dc20). Every leaf drops \|n·d\| ≤ 1e-10 (0x182207060); mode 1 keeps n·d > 0 (0x18138a71f `cmpltps 0, n·d`), mode 2 keeps n·d < 0 (0x18138e12f); both skip the side test for a triangle whose flags (+0x2e) have bit 2, the face material's renderbackfaces (pm+0x34d8, filled by 0x1808eaac0 from 0x1808dbb20). Port: hit-test.ts `faceSideOk` + `meshTwoSided` (test hit-test.test.ts) |

How the pick result is chosen:
- The first sorted result that is a CMapMesh with a valid face is the face. With a mesh filter, it is
  the first such result whose mesh is in the filter.
- Unless keepDeformed is set, a face on a mesh driven by an **active deformer** (0x1809dcab0) is
  dropped.
- It also returns the hit point and distance.

**Eligible meshes:** any mesh hit by the rays. **The mesh does not need to be selected or under a
selection.** All callers pass no mesh filter. Hidden or unselectable nodes (+0x371 clear) and
instance targets are never hit. Meshes under an active deformer are excluded (hover, click and box).
Selection-set `CanSelect` (vf89) also needs a valid handle, a parented mesh and mesh vf 0x7f0.

The per-tool rules (all distances are screen pixels; "proj" = view vf7 WorldToScreen):

| tool | radius | rule |
|---|---|---|
| **Face** (vf62 0x18037f200 / vf63) | 1, one ray | the face is the pick result. Hover passes keepDeformed = 1; the click passes 0 |
| **Edge** (`PickMeshEdge` 0x1800b6e50, called with tool+0x488 = **8**) | 8 | (1) `PickMeshFace(radius 8, filter)` gives the face, hit point H and distance d0. (2) Over that face's edges, take the closest point on the 3D segment to H, and measure `|proj(closest) − proj(H)|`. The edge with the smallest value **< 8** wins (0x1800b6aa0). (3) If a face was found but no edge: re-hit with all rays (0x1800b66b0, flags = filter only, so the tool's testables run too). For each face hit closer than d0 (strictly), run the same edge test with **< 9**. (4) When filter = 2 (front only), a further pass hits **back faces only** (flags 2, radius 8). Their **open (boundary) edges** are candidates (< 9) when nearer than the best so far. So the silhouette edges of single-sided planes stay pickable. |
| **Vertex** (`CToolPolyVertexSelection::PickVertex` 0x180392210) | 8 | (1) `PickMeshVertex` (0x1800b78c0): face pick as for edges, then the face's vertices. The one with the smallest `|proj(v) − proj(H)|` **< 9** wins (0x1800b7660). If none, fall back as for edges (HitTest flags 0, radius 8, faces nearer than d0). (2) Then among the **currently selected vertices** (all meshes, no occlusion), the one with the smallest squared screen distance to the **cursor** that is ≤ (d + 1)² wins, if any. d is the cursor-to-picked-vertex distance, or 8 when nothing was picked. Ties go to the later one. **Selected vertices take priority**, even when occluded. |

Without a mesh filter only the **first result** counts (0x1800b6340 lines 54 to 68): the tools pass onlyMeshes 0, so a model, an
icon, a helper line, an overlay or an instance in front of the meshes means no face, and no vertex; an edge then only from step 4.
Flag 0x20 holds for every hit-testable (0x18142a350, 0x180baf0a8), not only meshes.

Port [D, 2026-12-24]: `viewport/component-pick.ts` (the three picks) over `component-view.ts` (one gathering of the objects near the
rays per cursor position, `hit-test.ts` `gatherPick`). Until then the port took the nearest vertex or edge on screen over every mesh
of the map, through walls, with one ray for faces. It works near the cursor now, not over the map.

### 3.4 Hover [D]

- `CBaseMeshSelectionTool::OnMouseMove` (0x1800b2190) runs only when the session's active tool is
  this tool and the tool is active. When the gizmo is not dragging:
  - if the first view hit is a manipulator/helper whose vf 0x1b8 is true, **the hover is cleared**
    (the gizmo has priority);
  - otherwise `UpdateHoverComponent(op, view, pos, filter = 2D ? 0 : (SelectBackfacing ? 0 : 2))`.
- The hover stores the hover component (+0x490, face +0x488) and the hover mesh (+0x238).
- A change of hover mesh rebuilds the list of meshes whose components are drawn
  (0x1800b3ae0: slot 66's selection meshes plus the hover mesh).
- A face hover also sets the face highlight on the mesh: `0x1809b6070` → mesh vf 0x828, only when
  mesh+0x3bac is set.

### 3.5 Box and lasso rules for components (vf64) [D]

Candidate meshes:
- every visible (+0x370) `CMapMesh` in the world, not hidden, whose bounds touch the lasso
  (0x18015c8c0);
- with **occlude** they come from 0x18015ccb0, which leaves static overlays out and also **rasterizes each
  candidate mesh (0x18015d140) and every model whose node's bounds touch the lasso (0x18015d610) into the lasso's
  depth buffer** (below);
- meshes under an active deformer are skipped (after they were rasterized, deformed).

The depth buffer [D, run in unicorn against the port: `tools/re/lasso/lasso_emu.py`]:
- **Pixels** are device pixels: the view is the widget's size times devicePixelRatioF (0x181422e20) and the points come in
  scaled the same way (port: `viewport/region-lasso.ts`). The projection's jitter (camera +0x414 / +0x418, added by
  0x180c33e40) is 0: the camera's constructor 0x180c31b70 clears it (0x180c31ba5) and nothing else stores there.
- **End 0x181425700:** bbox + 2 px clamped to the view, w · h floats set to 0; the camera copied with that sub-window
  and rebuilt (0x180c33e40), so clip z runs over [0, w]. Depth = 1 − z/w: nearer is larger, 0 is the far plane. A 2D
  camera has near = NearPlane, far 56755.84 (DAT_1824d7460 = (MaxCoord + MaxCoord) * 1.7320508, stored by 0x180054150 and 0x18097d610; until 2026-12-25 read as 16384 here) and its origin half of that behind the plane through the world origin.
- **Triangles:** a mesh's faces in handle order without flag bits 0–2 and with a shown slot (0x180ccf5b0), as
  0x180cc7fa0 gives them: no level at the first half-edge's corner → triangulated (0x180d25020) from loop[1] round;
  else each corner's displaced cells (A, B, C), (A, C, D). A model: all meshes, every LOD and mesh group (objects: `lasso-geometry.ts` too, since 2026-12-24). Under an
  active deformer the world points go through the lattice, and a flip (+0x70) turns the triangle round.
- **RasterizeTriangle 0x181426810:** skipped when the camera is behind its plane; clipped (0x181426270) against
  z ≥ 0, z ≤ w, x ≥ −w, x ≤ w, y ≤ w, y ≥ −w with in > 0.01 and out < −0.01 (z itself, then distances divided by w; the
  cut from the undivided ones); x, y clamped to [0, size − 0.001].
- **Rows 0x181426450:** left x from the row's end the edge leans to, right x likewise, truncated; z steps from the
  left by (zr − zl)/(xr − xl) over [xl, xr); a pixel takes z when it is larger than its own. **No bias.** An edge's
  running x / z start at the end point, not at the row's border (0x181426e36), so later rows lag by that part of a row.
- **Compare 0x1814284f0:** a span is visible when, at any of its pixels, that pixel or the one above, below, left or
  right holds ≤ depth + 1e-5 (left only when the span starts past column 0, right only when it ends before the last).

Per component:

| set | inside test | cullBack test |
|---|---|---|
| **Vertex** (0x1803925b0) | the vertex is not hidden (0x1808dfce0 flag 3) and the point is inside (`CLasso::TestPoint` 0x181425f20) | at least one adjacent face has the camera on its front side: `dot(n, camPos) − d ≥ 0` |
| **Edge** (0x18036a8b0) | not hidden. Segment test (0x1814280c0) after clipping to the lasso rectangle frustum. **Fully inside** (intersecting off) means every rasterized row span lies fully inside the polygon. **Intersecting** returns true as soon as a row span does **not** overlap the polygon, otherwise the depth result (see the quirk below) | at least one of its two faces faces the camera |
| **Face** (0x18037f510) | the polygon is triangulated, each triangle clipped to the lasso rectangle and rasterized (0x181428c90). Fully inside: every row of every surviving triangle lies fully inside the polygon, and at least one pixel passes depth. **Triangles clipped away entirely are ignored.** Intersecting: any row with overlap and depth pass | the camera is on the face's front side |

`CLasso::TestPoint` and the span tests with occlude:
1. The point is moved **1 unit toward the camera**, then projected (clip z ≥ 0 required, 0x181426085).
2. It is visible when the depth-buffer value at the pixel or at any of its 4 neighbours is
   `≤ depth + 1e-5`.
3. When the centre fails, the 3×3 block of rows and columns is tried.
4. Without occlude the depth test always passes.

The result is applied with `SelectItems(list, op)`: vertex 0x1800be360, edge 0x180375f20, face
0x1800be360. A **replace box with nothing inside clears**.

Quirk ([D], keep for parity): in edge **intersecting** mode, a row span with no overlap returns
*true* (0x181428466). This only matters for rows inside the 2 px padding band of the lasso bbox, and
in the concave parts of a free-hand lasso.

### 3.6 Double-click [D]

- **Faces, SelectContiguous** (0x180384350, LMouseDoubleClick):
  1. If op ≠ 3 and the selection holds more than one face, it first calls set vf 0x1809210b0(set, 0,
     mode 2, n − 2, n − 1) [D] (20261124, 2026-12-06; was [I] "undoes the first click's addition"): the
     **face ring between the last two selected faces**, added. If that changed the face count the
     double-click ends here. The two faces must be on one mesh. A work list [a, b] is popped from the top;
     an even-sided face takes the first of its edges (loop order) whose neighbour is highest in the list
     below it, else the first whose FindFaceRing holds the highest such face; that ring is trimmed to
     [a, b] (MESH.md §4.15 5.3) and collected, trimmed rings before untrimmed ones (untrimmed only when no
     ring was trimmed), and its faces leave the list. Port: `lib/mesh/face-ring-between.ts`.
  2. `PickMeshFace(radius 1, filter)`, undo "Select Contiguous Faces".
  3. If op == 2 and **ContigousSelectFloodFill** (settings+0x280, default **true**): flood fill
     (0x1809208f0). BFS from the face over adjacent faces, **never entering faces that are already
     selected**: from [face], the edge one-ring (0x180cb7130) of the list, minus the selected faces, is
     appended until nothing joins; the seed stays even when selected. The result is added (mode 2) [D].
  4. Otherwise a temporary set gets the face, then grows to the whole connected face island (set
     vf37 0x18091fac0: per mesh, 0x180cb7130 → 0x180cb62c0(faces, n, 0, out) adds the faces across the
     twins of every listed face's half-edges, repeated until none is new [D] (2026-12-06; was [I]): the
     edge-connected island). It is merged with op.
- **Faces, SelectContiguousFiltered** (Alt+double-click): as above, but the growth is filtered by
  "Use Material" (tool+0x4aa), "Use UV Island" (+0x4ab) and "Use Normal" (+0x4ac), with the angle
  threshold **SelectContiguousNormalThreshold** (settings+0x284, default **15°**). Then it is merged
  with op. The angle is taken against the face a face is reached from, not the picked one (0x18091fec0). Use Normal
  starts on, the other two off. Port: `lib/mesh/contiguous-filtered.ts`, `viewport/commands/face-contiguous.ts`.
- **Vertices, SelectContiguous** (0x180395610):
  1. Undo "Select Contiguous Vertices".
  2. `PickMeshFace(radius 1, filter 2)`. It is always front-only and ignores SelectBackfacing.
  3. Take that face's first vertex and expand to all vertices connected to it (vertex set vf37).
  4. Merge with op.
- **Edges, SelectSingleLoop** (0x1800b4bf0), only when the edge selection is not empty:
  1. Undo "Select loop".
  2. `SelectComponentAtCursor(2 = add, pos, bAlways = 0)`, so it adds only when an edge is hit.
  3. Edge set vf42 `SelectLoop(1, op)` (MESH.md §4.15) [D] (20261124, 2026-12-06; was [I]): with 1 only the
     mesh of the **last** selected edge is used; FindEdgeLoops runs on that mesh's selected edges and on
     [last edge] alone, and only the first result's edges that are in the second's are selected with op
     (0x180919900; walked from the end, a dropped edge's slot takes the list's last edge). With 0 every mesh's
     FindEdgeLoops result is selected; that is `Cmd_SelectLoop` 0x1800b4b70 (op 2 = add). FindEdgeLoops (MESH.md
     §4.15) returns the loop segments between separate selected pieces, or, when there are none, every loop it
     walked: a lone edge gives its whole loop, two edges apart on one loop give the stretch between them. Port:
     `lib/mesh/edge-loops-find.ts`, wired in `selection-commands.ts` (2026-12-06).

### 3.7 What clearing does [D]

- The session `ClearSelection` (Esc, 0x180139120): if the active set is not empty, undo
  "Clear Selection", then clear **only the active mode's set**.
- `CBaseSelectionTool::ClearSelection` slot 18 uses the same undo text.
- A replace click or box on nothing also clears (§2.2, §3.2, §3.5).

## 4. Shared hit-test details [D]

### 4.1 Result order (comparator 0x18017ecf0)

Results are 0xd0-byte records: +0 IHitTestable*, +8 component index, +0x10 int class, +0x14 float
distance, +0x18 hit point, +0x24 normal. They are ordered by:
1. the IHitTestable's vf7 priority, **descending** (0 for meshes, tools and nodes by default);
2. +0x10, ascending;
3. distance, ascending.

Before sorting:
- hits nearer than `cameraNear / |rayDir|` are removed, unless their class is −5000 (0x18142a170);
- with flag 0x800, hits whose vf3 is true are removed (0x18142a270).

### 4.2 The world walk (0x18092f920 → 0x18086ca90)

- It recurses over children.
- It skips instance targets (referrers > 0).
- It tests only nodes with +0x371 set (unless flag 0x80), and only meshes and instances under 0x40.
- A node's IHitTestable (node+0xd8) runs only when its bounds, grown by vf 0x710, are hit by a ray.
- The mesh's own test (`CMapMeshBase` vf0 0x1808edf40) grows its bounds by 1 unit and traces the
  render mesh.
- With **one ray, every face crossed by that ray** is reported (they are sorted later). With several
  rays, each face keeps its nearest hit.

## 5. Switching the selection mode [D]

`SelectionMode*` keys: 1 Vertices, 2 Edges, 3 Faces, 4 Meshes, 5 Objects, 6 Groups, 8 Nav. The
handler is 0x180138f70. It reads the held session modifiers to get the **convert kind**:
- **Alt** = `SelectionConvert` → 1 "Convert selection";
- otherwise **Ctrl** = `SelectionBoundry` → 3 "Convert selection boundary";
- otherwise **Shift** = `SelectionConnected` → 2 "Convert selection connected";
- none → 0 "Change selection mode".

Precedence is Alt > Ctrl > Shift. The handler:
1. Calls `CmdCb6_ManipulationModeSelection_etc(session, 0)` (0x1801382a0 in 20261112), the ManipulationMode*
   keys' release, which ends a held temporary manipulation mode.
2. Calls `CSelection::SetSelectionMode(mode, kind)` (0x1808a3610).
3. Adds a `CHammerSelectionModeCommand` with that label to the Command History. It is never repeatable
   (REPEAT_COMMAND.md §3.3).

`SetSelectionMode`, when the mode changes:
1. `newSet->ConvertFrom(oldSet, kind)` (vf29).
2. `oldSet->SetActive(false)` (vf18).
3. mode = new.
4. Fire the mode-change event.
5. `newSet->SetActive(true)`.

The tool manager then switches tool through table 0x181e37980.

`SetActive(false)`:
- **object sets clear themselves** (0x180937d90);
- component sets keep their items and only drop invalid ones (vf19 0x1800bb570).

So a component selection **persists** while you are in another mode. An object selection does
**not**.

`ConvertFrom` per target set:

| new mode | from | kind 0 | kind 1 (Alt) | kind 2 (Shift) | kind 3 (Ctrl) |
|---|---|---|---|---|---|
| Groups (0) | anything | no conversion (vf29 returns when its mode is 0) | = | = | = |
| Objects / Meshes (1, 2) | vertex, edge or face set | **replace** the set with `GetSelectionRoot(newMode)` of every mesh owning a selected component. An **empty component selection clears it** | = | = | = |
| Objects / Meshes | an object set | replace with the roots (in the new mode) of every old item **and all its descendants** (0x18089c0f0 / 0x180860610) | = | = | = |
| Faces (5) | vertices | keep the old face selection | clear; faces whose **all** vertices are selected | clear; faces touching any selected vertex | keep |
| Faces | edges | keep | clear; faces whose **all** edges are selected | clear; faces touching any selected edge | keep |
| Faces | an object set | keep | replace with **all faces of the selected meshes** | same as kind 1 | keep |
| Edges (4) | vertices | keep | clear; edges with **both** ends selected | clear; edges touching a selected vertex | keep |
| Edges | faces | keep | clear; all edges of the selected faces | same as kind 1 | clear; **boundary** edges only (dropping edges shared by two selected faces) |
| Edges | an object set | keep | all edges of the selected meshes | same as kind 1 | keep |
| Vertices (3) | edges | keep | clear; the vertices of the selected edges | same as kind 1 | keep |
| Vertices | faces | keep | clear; the vertices of the selected faces | same as kind 1 | clear; vertices of the selected faces that touch an unselected face or an open edge (drops interior vertices: `selectedFaceCount ≥ faceCount(v)` and not on an open edge, 0x180ca38f0 / 0x180323770) |
| Vertices | an object set | keep | all vertices of the selected meshes | same as kind 1 | keep |

Port (2026-12-23): `lib/mesh/convert-selection.ts` (the component rows) and `features/edit/selection-convert.ts`; an object
set converts through vf14 / vf7, which descend into the children, so a selected group gives its meshes' components.

Here "keep" means the set keeps whatever it held when it was last active, minus stale items. "=" is
the same as kind 0.

What that means in use:
- Entering a component mode plainly (1, 2, 3) shows that mode's previous component selection.
- Alt+3 with meshes selected selects all their faces.
- Going back to Objects (5) always rebuilds the object selection from the meshes of the components
  left in the mode you are leaving.

`CycleSelectionModes` (Space) and `CycleSelectionTopLevelModes` (Shift+Space) go through
0x18089e410. They are not decompiled here.

## 6. Colours and markers [D]

Colours are uint32 with byte 0 = R, byte 1 = G, byte 2 = B; `0x180847520` forces A = 255 and
`0x180847540` sets A = round(a·255). The defaults come from `HammerSettings_SetDefaultColors`
0x180847d50. They are overridden by `Custom2DColors/*` when `UseCustom` is set (loader 0x180848440).

| setting key | settings off | default | use |
|---|---|---|---|
| `Selection` | +0x14c | (255,255,0) yellow | selected vertices and selected edges; the lasso outline in op 1 or 4 |
| `SelectionOverlay` | +0x150 | (255,183,45) orange | selected-face tint, alpha **SelectionOverlayAlpha_2** (settings+0xfc, default **0.18**) |
| `SelectionAdd` | +0x154 | (64,255,64) green | the **hovered** vertex, edge or face; the lasso outline in op 2 |
| `SelectionRemove` | +0x158 | (64,64,255) | hover while Ctrl (op 3) is held; the lasso outline in op 3 |
| `SelectionWireframe` | +0x15c | (80,200,255) | the render colour of a selected node (0x1808655a0): the lines of a selected mesh in 2D views, and of the box, rectangle, ortho volume, line, edit box and cable helpers |

- **Vertices** (0x180393050): each selected vertex except the hovered one is drawn through
  `0x181415910(ctx, size = 6.0, …, Selection)`. The hovered vertex uses the same size with
  SelectionAdd (or SelectionRemove in op 3). These are 6 px screen-space markers. [D size; I that
  the marker is a square]
- **Edges** (0x18036ba10, 0x18036b230): selected edges use Selection and the hovered edge
  SelectionAdd or SelectionRemove, both through 0x1800b91c0. With **ShowSelectedEdgesAngles**
  (settings+0x25f) and exactly one mesh with two selected edges, the angle is drawn. With
  **EdgeSelectionPreviewEdgeLength** (settings+0x25c), the hovered edge's length is drawn.
  [D 2026-12-24] Tool pass, 0x180918640: render mode 4 (no depth test), width **3.0** (0x18141ff20 with 0x40400000),
  the edge's polyline 0x180cc1d20 (at most 34 points), then a marker 0x181415920 of size 2 (no border) at its first and
  last point, all in the current colour. Screen pass, only for an open edge (exactly one half has a face), 0x1800b8640:
  ticks into the face along that half, tail to head. Per polyline segment: the world ends cut to the view's frustum
  (0x1814213b0, six planes, perspective views only), projected, cut to the view (0x181421250); tick direction = the
  screen direction from the segment's middle to the middle + n × d (n the normal at its first point from
  0x180cc1d20: the sum of the edge's faces' normals, or the patches' border normals 0x180cfc3b0 on a subdivided face).
  L = the summed screen length: nothing below 1; trunc(L / `hammer_open_edge_hash_spacing` 6) ticks at least 4, the
  first and last on the ends, each `hammer_open_edge_hash_length` 6 px, 1 px wide, device pixels.
  Port: `edge-marks.ts`, `open-edge-hash.ts`, `components/EdgeMarks.tsx`.
- **Faces** (0x180380370):
  - selected faces are drawn by face set 0x18091f680 in pass 5, with SelectionOverlay at alpha 0.18
    (flags `0x22 + b`, `|8` when SelectBackfacing);
  - the hovered face uses mesh 0x1808fa030 with SelectionAdd (or SelectionRemove) at alpha
    **64/255 = 0.251** (`0x3e808081`);
  - [D 2026-12-24] 0x1808fa040 (flags): bit 0 the fill, render mode 0x1c (0x1d, both sides, with bit 3 = SelectBackfacing);
    bit 1 the outline, width **2**, render mode 4 over everything with bit 5 (the face and Mirror tools), else mode 5
    (depth tested with the tools' bias: a locator's face). Both are copied out of the mesh's render data (0x1808f94c0 →
    0x180b9a9f0 → 0x180b958f0: the faces' own index ranges), under the node's active deformer: the fill is the face's
    render triangles or displaced surface, the outline its part of the "Polymesh wireframe". The hovered face's fill
    does not follow DrawSelectionOverlay. Port: `face-geometry.ts`, `components/FaceMarks.tsx`, `components/NodeFaces.tsx`;
  - the screen pass draws a square at tool+0x4c0 / +0x4c4 when tool+0x4d0 is set (vf2's `this` is tool+0x10): white
    p ± 4 (0x1814111b0), black outline p ± 5 (0x181411630). [D 2026-12-23] It marks the corner ReflectPie found under
    the cursor (0x18038a930 sets the flag at 0x18038ac4c, paints the views and clears it at 0x18038b123;
    MISC_COMMANDS.md §8.5). Port: `mesh/components/ReflectMarker.tsx`.
- **Lasso / box outline** (`CLasso::Draw` 0x1814269f0): drawn in the screen pass (ctx+0x40 == 4) as
  a closed polyline of more than one point, never filled. A box: render mode 9 (line pattern 1: 16 px on, 16 off, from
  each segment's first point), 1 px; free-hand: mode 3, width 2. [D 2026-12-24] The colour is the operation's for the
  mesh tools (0x1800b2420, tool+0x148) and by the two modifiers for the object tool (0x1800cd7d0: both or none
  Selection, 1 SelectionAdd, 2 SelectionRemove). Port: `components/RegionOverlay.tsx`.
- **The operation** (tool+0x148, 0x1800b2120): add 2, remove 3, both 4, none 1, set when either modifier command goes down
  or up (0x18037f330), which also refreshes the views. Port: `hover-look.ts` recolours the shared hover materials in
  place, so a modifier key renders no component.

### 6.1 Edge measurements (edge tool, CToolPolyEdgeSelection::vf2 0x18036b230) [D] (build 20261112)

- **Hovered edge length** (FUN_1800b8d60), with EdgeSelectionPreviewEdgeLength (settings+0x25c, default on): the
  edge is cut to the near plane (FUN_1814213b0), projected and cut to the view (Liang–Barsky, FUN_181421250).
  The offset o = (dy, −dx), normalised, is flipped so that it points up on a flat edge (|ox| ≤ |oy|) or right on a
  steep one. The text "%.2f" in white goes at mid + 18·o − (10, 0).
- **Angle of two selected edges** (0x18036ba10 → FUN_1800b9c50), with ShowSelectedEdgesAngles (settings+0x25f,
  default on), when exactly two edges are selected and both are on one mesh. The edges need a shared vertex, are
  not colinear (|dot| < cos 0.1°) and border a common face; of the common faces, the smaller angle wins. Per
  corner: u points to the next vertex and w to the previous one, angle = acos(u·w), and 360 − angle when
  normal·(u×w) < 0. The radius is min(edge lengths)/2, then capped each frame at the world size of 70 px at the
  vertex (FUN_1814219b0). Past 180° the sweep is −angle and the radius is halved. Drawn in white at alpha 0x80,
  2 px, in render mode 7 (translucent, through geometry): an arc of max(8, ⌊angle/10⌋) segments, a tick across
  it from 0.9r to 1.1r, and "%0.2f" at 1.2r.
- **Edge index numbers** (FUN_1800b7da0 / 0x1800b8360) are drawn only under the debug ConVar
  `hammer_edge_debug_info`, which defaults to 0. Hammer doesn't show them in normal use, so they are not ported.
- **Display Selection Bounds** ("/"): the selection bounds renderable of §8.7.
- The box helper's dimension line (CEditBoxHelper FUN_180104630, called from its vf2 0x180104a10): only while one
  of the helper's faces is dragged (+0x115 set, +0x10c the face 0..5). A line between the face's centre and the
  opposite one (FUN_180101760, k and k + 3), white at alpha 0x40, mode 7. Its length in white at the midpoint,
  "%i" (DAT_181ddf47c) near an integer, else "%.2f"; nothing under 0.0625. CEditBoxHelper is built only by the FGD
  helper factories `box_*` (HelperFactory_box_oriented → 0x180101280). Ported with the box helper's face drag:
  HELPERS_LIGHTS.md §2.9, `features/box-helper/`.

Port: `edge-measure.ts` (pure, tested), `screen-project.ts`, `components/EdgeMeasure.tsx`, used from MeshNode.

## 7. Settings that change selection [D] (loader 0x180848e20)

| key | settings off | default | effect |
|---|---|---|---|
| `Lasso select through` (`ToggleSelectThrough`, Ctrl+Shift+L) | +0x3c | false | components: no occlusion in box and lasso |
| `Lasso select intersecting` (`ToggleSelectIntersecting`) | +0x3d | false | box and lasso: touching instead of fully inside (objects and components) |
| `Select Backfacing` (`ToggleSelectBackfacing`, Ctrl+Shift+F9) | +0x3e | false | object click: HitTest flag 1, both face sides. Components: pick filter 0 instead of 2; box and lasso cullBack off |
| `bMoveSelectedEnabled` | +0x1e | false | enables MoveSelected and SelectAndMove2D (drag on a selected object moves it, §2.1) |
| `ContigousSelectFloodFill` | +0x280 | true | face double-click with Shift: flood fill |
| `SelectContiguousNormalThreshold` | +0x284 | 15.0 | face filtered contiguous |
| `SelectionOverlayAlpha_2` | +0xfc | 0.18 | selected-face tint alpha |
| `EdgeSelectionPreviewEdgeLength` | +0x25c | true | hovered edge length label |
| `ShowSelectedEdgesAngles` | +0x25f | true | the angle between two selected edges |

## 8. Transforming the selection: the translate gizmo [D] (build 20261112)

**Selection set transform** (CObjectSelectionSet, vtable 0x181777258):

| slot | address | does |
| --- | --- | --- |
| vf57 | 0x180933760 | begin: sets +0xd0 = 1 and +0xd4 = the transform kind, calls vf 0x220, sets every selected node's selection state to 2 (0x18086bf10), then calls each node's +0xe0 handler vf0(1, kind) |
| vf58 | 0x1809336d0 | per tick: applies the matrix to each **selected** node (0x1809eb800); unless flags & 0x50, also vf 0x1e0; then vf 0x160 |
| vf59 | 0x180933580 | per tick, one matrix per node (array of 0x40-byte matrices) |
| vf61 | 0x180933610 | per tick from a transform record (0x1809eb700 per node), vf 0x1e0 with its translation unless flags & 0x50 |
| vf62 | 0x180934600 | end: each node's +0xe0 handler vf1, restores the selection state from +0xd8, vf 0x160, vf 0x228, clears +0xd0 / +0xd4 |

A drag touches the selected nodes only; nothing walks or copies the rest of the document per tick.

**CTranslateGizmoHelper** (vtable 0x1816db8e8). vf43 0x1806beec0 starts the drag: it picks the drag
plane (0x1806be5e0: for an axis handle, of the two planes containing the axis, the one whose normal is
more parallel to the view ray) and stores the grab point (+0x240) and the plane normal (+0x138).
vf53 0x1806bfbd0 is the drag update:

1. P = the cursor ray hit on the drag plane (0x1806b8e80; clamped to 0.95 × the view's far distance).
2. D = P − grab point, constrained: an axis handle (0x1806b7240 true) keeps D = axis · dot(axis, D)
   (axis from 0x1806b8260); a plane handle removes the normal: D −= n · dot(n, D).
3. If snapping is on (vf 0x178), Q = pivot (+0x1e4) + D goes through the tool's snapper (helper +0x18,
   vf4 at +0x20) with the constraint (type 1 = axis with its direction, 2 = plane with its normal).
   D = snapped Q − pivot, constrained again as in step 2. When the snapper reports a snap (return 1)
   the difference to the unsnapped D is kept at +0x26c (the distance readout), otherwise +0x26c = 0.
4. D is the translation of the transform (+0x30 / +0x40 / +0x50, matrix built by 0x180bfcfa0).

So the **pivot** lands on the grid on the dragged axis or plane (absolute, not the delta), and the
pivot's other coordinates never change: dragging a floor at z = −8 along X leaves it at z = −8.
vf52 0x1806bf6c0 is the surface variant (snaps to the trace hit, flag +0x100). vf44 0x1806bf3e0 picks it for the
**centre handle** (handle 0, or when +0x268 is set) in every drag, not only drops; vf53 is for the axis and plane
handles. Port (2026-12-07): `TranslateGizmo.tsx` drags the centre through `surfaceDrag` (drop-place.ts); before,
it used the flat drag plane. See §8.2a.

Port: `web/src/features/viewport/gizmo-snap.ts` (`constrainedSnap`), used by `Gizmo.tsx` and
`CompGizmo.tsx`; the per-tick write replaces only the selected nodes (`editNodes`, docs/PERFORMANCE.md).

**Gizmo pixels are device pixels (2026-12-04) [D, 20261124].** hammer_gizmo_axis_length (80) and the line
thickness are in the view's own pixels: 0x1806b9760 steps them on the viewport the view keeps at +0x3c / +0x40
(2D: +0x78 / +0x7c times the zoom +0x44), and CQToolSceneWidget vf45 / vf51 (→ 0x181422e20) sets that viewport from
the widget size times QPaintDevice::devicePixelRatioF (0x181332dc0); cursor positions reach the tools scaled the
same way. So on a high-DPI screen the gizmos are 1 / devicePixelRatio as large in logical pixels. Port:
`gizmo-screen.ts` `hammerPx()` scales `unitsPerPx` and every gizmo hit radius / line width (translate, rotate,
scale, box, edit-box handles); `cssUnitsPerPx` stays for comparing with pointer distances.

### 8.1 The rotate gizmo [D] (build 20261112)

**CRotateGizmoHelper** (vtable 0x1816dbc50, 52 slots; ctor 0x1806c22e0, one of the five helpers CGizmo
0x1806b6590 builds). Handles (+0x1f4 while dragging, set by CBaseGizmoHelper vf19 0x1806b89a0): 2 = the
free (trackball) sphere, 3/4/5 = the X/Y/Z rings (axis = handle % 3); the render (vf24 0x1806c4060)
tints 3 red, 4 green, 5 blue, 2 white.

- **Size.** The render and the drag read the ConVar `hammer_gizmo_axis_length` (80, object 0x1824c2040,
  registered at 0x180051560) as the ring/sphere radius and `hammer_gizmo_line_thickness` (3, 0x1824c2050)
  as the line width. `hammer_gizmo_rot_inflate` (6) sizes the pick shapes (0x1806c8040 / 0x1806c87d0 read it,
  "Gizmo pick winner" below); `gizmo_rot_max_dist` (8, 0x1824c2020) has no reader: the image refers to it only from its registration 0x180051770
  and its destructor 0x18166df90 [D 2026-12-24].
- **Start** (vf43 0x1806c3190). Ring: if |dot(axis, normalize(pivot − eye))| <= 0.1 the ring is edge-on
  and the drag is a screen drag along the tangent of the projected axis (+0x270 = 1, tangent at
  +0x254); otherwise the start angle +0x274 is the cursor's angle on the ring plane (0x1806c26f0:
  atan2 in the plane of the other two frame axes, degrees, +360 when negative). Trackball: the start
  point is the cursor ray on the sphere (0x180bfe430; a miss uses the closest point at the radius).
- **Update** (vf44 0x1806c3610). Ring: the cursor angle (edge-on: 0.5 degree per pixel along the
  tangent) goes through 0x1806c92c0, which keeps the running angle (+0x278) continuous across the
  0/360 seam (a jump over 180 degrees adds or removes 360; the result is fmod 360). If helper vf48
  (0x1806b8df0 → snapper vf2) says rotation snapping is on, snapper vf6 truncates it: CSnapContext with
  the RotationSnapAngle, then 0x1808af050 = `(int)(angle / step) * step` (towards zero, not rounded).
  The transform is the rotation about the axis through the pivot (+0x1e4). Trackball: axis =
  normalize(cross(start, now)), angle = acos (degrees), never snapped. The readout is `" Angle: "`.
- **Snapping on** = snapper vf2 (0x18035bc20, the selection tool's snap helper, vtables 0x181e37398 /
  0x181e376a0 / 0x181e3f480): the tool's vf 0x1b0 = CBaseSelectionTool vf54 (0x1800ce470:
  **SnappingEnabled** g_HammerSettings +0x68, 0x1806b4dc0, XOR the tool's ToggleSnapping modifier, Ctrl,
  0x1813069d0(tool, 0)) **and** RotationSnappingEnabled (+0x6b, 0x180848070, default 1;
  HammerEditorSession/ToggleSnapRotation 0x18013f000). GridSnappingEnabled (+0x69) plays no part.
  Step = RotationSnapAngle (+0x70, default 15).
  Increase/DecreaseRotationSnapping (0x18013f030 / 0x18013f020) walk the table 0x181761f80:
  0.25, 0.5, 1, 5, 5.625, 11.25, 15, 22.5, 30, 45, 90.
- vf38 0x1806c2e30 → 0x1806c2be0 is the Alt+arrow nudge (§8.3).
- **Typed angle.** The selection tools bind GizmoNumKey0..9 / GizmoNumKeyDecimal / GizmoComma /
  GizmoNumKeyMinus (0x1800cfda0 → tool vf 0x1d0 = the CGizmo (tool+0x3d0+0xd8) → CGizmo vf36 → helper
  vf32), GizmoClearValue (Backspace, 0x1800cfdf0 → helper vf33) and GizmoApplyValue (NumEnter, 0x1800cfe30
  → CGizmo vf38 → helper vf34). GizmoManipulator/GizmoApplyValue (0x18011ecb0, while the gizmo is
  hovered) first ends a drag in progress, then applies the same way.
  - vf32 (0x1806b8d70) works only while the helper has a handle: rotate vf42 (0x1806c2b80) is
    `+0x25c != -1`, and vf43 sets +0x25c to the dragged handle and keeps it after the drag; vf30(1) resets
    it to −1. '-' is accepted only as the first character and only when +0x238 is set: the base
    constructor 0x1806b7280 writes the word +0x238 = 1, and only the two scale helpers' constructors
    (0x1806c0540, 0x1806bb3a0) clear the byte again, so **the rotate helper accepts a leading '-' and the
    scale helpers refuse it**. The text lives at +0x230.
  - vf36 (0x1806c2f00) shows the text in the status-bar readout, prefixed with "-" (or with its own
    "-" removed) when the last angle +0x260 is negative.
  - vf34 (0x1806c23a0): `sscanf("%f")`; on failure the readout gets "<Bad value> : <text>". The value
    takes the last angle's sign when that is negative; `delta = value − last; last = value`; the
    rotation by delta about the handle's axis (handle 2: the trackball's last axis +0x264) through the
    pivot runs as a complete transform: vf49 begin → vf50 update → vf51 end, so one "Rotate selection"
    record. After a 30 degree drag, typing 45 turns 15 more.
  - vf44 writes `+0x260 = angle` every tick, and the readout (0x1806bb030 → 0x1806c2150) gets
    `" Angle: "` plus the angle as CUtlString::operator+=(double), i.e. `%lg`.
- **Status bar readout** (EventGizmoAngleChanged_t → CQHammerStatusBar 0x1801f4320; Length 0x1801f41b0 and
  Scale 0x1801f4490 work the same): the event carries the text and an RGB mask. Unless the mask is
  (1,1,1) the label starts with the names of its non-zero components, "Red", "Green", "Blue" joined by
  ", "; then " Angle: " and the text, set on the plain QLabel +0x88 (no colour). The rotate helper's mask
  is its handle colour: X ring "Red Angle: 15", trackball (white) " Angle: 15".
- **Colours** (0x1806c9120, entries of the gizmo table 0x1816db5b0 read by 0x1806b7220, RGBA bytes):
  rings X / Y / Z = (200,30,30) / (50,200,30) / (30,110,200), the hot handle (render data +0x70) =
  (255,230,0).
- **What the render adds to the rings** [D 2026-12-24] (0x1806c8040, layer 0xc; `RotateIndicators.tsx`): in a perspective
  view a circle facing the eye, ring radius, 3 px, entry 5 (100,100,100); the sphere (0x181419250, 20 × 20, radius
  r − w·0.5·6) in entry 4 (255,255,0,120), mode 0x13 while handle 2 is hot, else pick only (0x1f); after the rings
  a cross of ±0.1 r along the world axes through the pivot, entry 8 (255,255,0). While dragging (0x1806c8e90) a ring
  fills the sector (0x181416480, both windings, max(1, |trunc(angle·64/360)|) segments) from the start angle over the
  snapped angle in the undragged frame, entry 6 (120,120,120,128), and draws the line from the pivot to the cursor's
  point on the ring plane (+0x27c, zero until the first such drag, kept by an edge-on one), entry 7 (180,180,180);
  the trackball fills the arc between its current and start points (0x181416020, 10 segments) and marks both with a
  square of 2 line widths facing the view (0x181418090), entry 9 (white). The screen pass writes a ring drag's angle
  "%0.2f" in white 1.2 r along the view's right from the pivot. The rings themselves turn with the drag's matrix (+0x4b0).
- The selection set applies the matrix to each selected node's transform (vf58, §8): origin turns
  about the pivot and the angles become MatrixAngles(R × AngleMatrix(angles)); a mesh keeps its local
  vertices (Freeze Rotation bakes them).

Port: `web/src/features/viewport/rotate-drag.ts` (math), `rotate-apply.ts` (node),
`components/RotateGizmo.tsx`; undo "Rotate selection" (CToolSelection listener vf0 0x1803a7190 picks
"Rotate selection" for flag 0x40), one chain id per drag.

### 8.1b The scale gizmo [D] (build 20261112)

**CScaleGizmoHelper** (vtable 0x1816dbaa0, 52 slots; ctor 0x1806c0540; CGizmo +0x578, gizmo type 3 = the
Scale manipulation mode; type 4, CBoxScaleGizmoHelper 0x1816db720 at +0x810, is the Select mode's box).
Handles: **1** the uniform cube at the pivot, **3/4/5** the X/Y/Z axes, **6/7/8** the XY / YZ / XZ planes.
All the maths runs in the gizmo frame (the axes matrix +0x148: the work plane in world space, the object
matrix in local space, §8 and TOOLBAR.md §1.5). The bounds are copied at the drag's begin (vf49 0x1806c16e0:
in local space the second box argument of CBaseGizmoHelper vf1 (+0x214), else the first (+0x1fc), to +0x27c).

- **Start** (vf43 0x1806c18a0): +0x274 = the cursor, +0x24c = the handle. Except for handle 1: the handle
  point (0x1806c0b50, axes scaled by L = `hammer_gizmo_axis_length` in world units at the pivot,
  0x1806b79f0): the axis end, or 0.55·(a + b)·L for a plane; the drag plane (0x1806c12b0): an axis takes,
  of the other two axes, the one with the larger |dot| with the cursor ray (a tie takes the second); plane
  6 / 7 / 8 takes Z / X / Y; the start point +0x240 = the cursor ray on that plane (0x1806b8e80).
- **Update** (vf44 0x1806c1970):
  - uniform: `s = (x − x0)·0.01 + 1`, clamped to [0.001, 10000], written straight into the matrix diagonal
    and +0xac; never snapped;
  - otherwise the cursor on the drag plane; an axis (0x1806b7240) keeps only its movement along the axis
    from the start point; then 0x1806c0e20 in the frame: n = the handle direction, `s = max(0, dot(p −
    pivot, n)) / |handle − pivot|` (the cursor point itself, not its movement: grabbing an axis line half
    way starts at 0.5). With snapping (param 4) s goes through 0x1806c1e70 and the minimum size; then each
    axis with |n| > 0.001 gets s (+0xac), the others 1; +0x94 = the handle offset, +0xa0 = offset × scale.
  - **Snap** 0x1806c1e70, only while snapper vf1 (the tool's vf54: SnappingEnabled XOR Ctrl) is on: for
    each axis with n ≥ 0.001 and each bounds face e of that axis with |e − pivot| ≥ 0.001: target =
    (e − pivot)·s + pivot; lo = (int)(target / grid)·grid (towards zero), hi = lo − grid when target ≤ 0,
    else lo + grid; the candidate scales max(0, (lo − pivot)/(e − pivot)) and the same for hi replace the
    best (starting at **1**) only when strictly nearer to s. No face: s unchanged. A box whose faces sit on
    the grid, scaled 2x about its centre, has the candidates 1 and 3 equally near and stays at 1.
  - **Minimum size** (snapper present, s < 1): for each axis with n > FLT_EPSILON and extent > FLT_EPSILON,
    r = min(1, minSize(extent·s) / extent), snapper vf3 (0x18035bcb0) minSize(v) = max(grid, v) with
    snapping on, else max(0.125, v); s is raised to the smallest r when s ≤ it.
  - The readout (EventGizmoScaleChanged_t, 0x1806bb210 → 0x1801f4490): the handle's mask (x for 3/6/8, y for
    4/6/7, z for 5/7/8, all for 1), the scale vector and the text. Label: the colour names unless the mask
    is (1,1,1), " Scale: ", then the typed text, else each masked component `%.2f` joined by ", ", or for
    the (1,1,1) mask **the length of the scale vector** (`%lg`: a uniform 2 reads 3.4641).
- **Render** (vf24 0x1806c1ce0 → CScaleGizmoRenderData 0x1816dbfd8, drawn by 0x1806c7370), L in world
  units (0x1806b96d0: the ConVar clamped to [10, 400] px), ConVars axis length (80), line thickness (3) and
  `hammer_gizmo_axis_scale` (1.5, 0x1824c2030): each axis a line from the pivot to L·scale and a cube of half
  size 0.1·L at its end (0x1806c7be0); the uniform cube (half 0.1·L) at the pivot, colour entry 16
  (200,60,200); each plane the square A·a + B·b, a in [0.5·L·sa, 0.5·L·sa + 0.25·L], b likewise
  (0x1806c79f0 → 0x181416b70), coloured as its normal axis (XY blue, YZ red, XZ green). An axis within 0.999
  of the view direction (0x1806b9b20) hides with its planes. While dragging (vf22) only the dragged handle
  draws, and a point marker (0x181415920: size 4.0, handle_circle, depth tested, no border) instead of the uniform cube,
  whichever handle is dragged (corrected 2026-12-24: +0x62, not the uniform handle; `ScaleGizmo.tsx`). The pick pass (mode
  0x1f) adds a strip along each axis from 0.1·L to 1.1·L, width 2·1.5·0.1·L. A moved pivot draws a line to
  the reference point (entry 15).
- **Typed values** (vf34 0x1806c0620; keys as in §8.1; vf42 0x1806bcd70: +0x24c != −1): uniform and axes
  read "%f", a plane "%f%c%f" (else one "%f" for both values); failure → "<Bad value> : <text>". Values are
  relative to the last scale +0x250 (vf44 copies +0xac there every tick; vf30 resets it to (1,1,1) outside
  a drag): uniform s = value / last.x, clamped; otherwise the handle offset scaled per axis by value / last
  goes through 0x1806c0e20 without snapping, so a plane gets the mean of its two ratios; a plane's two
  values go to XY = (x, y), YZ = (y, z), XZ = (x, z). One complete transform (vf49 → vf50 → vf51 with
  0x200), then last ×= scale.
- **Applying** (vf46 0x1806c1620: flags 0x10, | 0x20 for the uniform handle, | 8 in local space with
  several objects): CObjectSelectionSet vf61 → node vf26 with the record:
  - **CMapMesh** vf26 0x1809a28e0: M = A·diag(s)·A⁻¹ about the pivot (0x180b1dbc0; flag 8: each node in its
    own matrix, 0x180b1d240). CMapMesh::DoTransform 0x1809a2710 runs CMapNode::Transform (CMapPoint vf25
    0x1809eb380 moves **only the origin**: origin = M·origin) and bakes `inv(new)·M·old` into the vertices
    (CHammerPolyMesh::ApplyTransform 0x1808b9f70; flag 8 drops its translation). Angles and scales stay;
    texture axes, texture scale and corner UVs are untouched (TOOLBAR.md App. E).
  - **CMapEntity** vf26 0x180895df0, by its GD class type (+0x550 → +0xc): **5 (SolidClass) does not scale
    itself** (only its children); 10 / 11 (path / pathnode) and any uniform scale take M; every other
    entity re-expresses a non-uniform scale in its own axes (0x180b1d720: the handle offset and its scaled
    offset through the frame into entity space, ratio per axis, clamped to [0.001, 10000]; 0x180b1d9c0:
    E·diag(r)·E⁻¹ about the pivot). CMapEntity vf25 0x180895c10 multiplies its **scales** (+0xb8) by the
    column lengths (0x180bffc30) of M·E (E = vf 0xa8, the unscaled matrix) and moves the origin by M.
  - **CMapBox** (CMapCordon, CImagePlaneNode) vf26 0x180badec0: the entity rule (own axes, plain for a uniform
    scale), no children; vf25 0x180bae1b0 multiplies its scales, which are its size, by the same column lengths.
  - Other nodes (CMapNode vf26 0x180856de0): the origin moves by M, then the children.
- **Mesh components** (CBaseMeshSelectionTool, the same helpers): the component sets move positions only
  (TOOLBAR.md App. E), so a scale or rotation moves the selected vertices about the pivot.

Port: `web/src/features/viewport/scale-drag.ts` (maths, readout), `scale-apply.ts` (nodes, bounds),
`scale-typed.ts`, `components/ScaleGizmo.tsx`. The rotate and scale gizmos take a target (`gizmo-target.ts`:
one object, or mesh components with the work plane axes) built by `hooks/use-gizmo-target.ts`. Undo "Scale
selection" for objects. Entity `scales` load into the node props and save back (lib/vmap). Read 2026-12-10
(20261112) for the gizmo pick: hover 0x180178f90 → PickObjectsAtPoint 0x18016f600 → the tool's IHitTestable
(CToolSelection vf0 0x1803a8dd0 → tool+0x3d0 CGizmoHelper +8 vf0 0x180820d00 → 0x181420ba0 → 0x1814478b0) runs
each tool scene object's hit test; CVertexListSceneObject 0x18143cad0 tests **every triangle** of every batch
against the pick segment (0x180c38280, t in [0, 1]) and **appends** each hit in batch order; batches are appended
in submission order, one per pick id (vf7 0x18143d6f0 via 0x18140eba0). PickObjectsAtPoint then returns entry
**[0]** of the tool's list without sorting (0x18017bbd0), so within one vertex list the *first* drawn handle under
the cursor wins, whatever its depth. No back-face culling: the cull flag is render object +0x18 bit 5 (ctor
0x18141fff0 sets +0x18 = 1; only CMapCable vf10 0x180a05eeb sets bit 5 through 0x181420990).

**Gizmo pick winner [D]** (read 2026-12-10, build 20261112; port changed). Builders and lines:
- A draw gets its builder from 0x18141cf60, keyed (0x18140e490) by the context's material state (+0x88..+0x9f,
  set by PushRenderMode 0x18141e850 from the mode), the pick-mode flag (mode 0x1f), +0xc0, the layer hash and the
  primitive type (5 triangles → +0x4e0 = 3, 1 lines → 2, 0 points → 1; 0x18143f990, one class for all). A new
  builder is appended to the context's list (0x1814470d0 → list +0x98/+0xa0 of ctx+0x78).
- **Only type-5 builders get pick batches.** A batch (vf7 0x18143d6f0: +0 the pick target, +0x18 the first
  primitive) is added by 0x18140eba0 (begin pick id: vf7 on every tree entry whose +0x10 type == 5), by
  0x18141cf60 for a builder created during a pick id (only when `local_128[0] == 5`) and by 0x18141ca40 (end pick
  id: vf7(0) on every type-5 entry). The hit test 0x18143cad0 returns at once when the batch count +0x418 is 0 and
  skips batches whose target +0 is null, so line and point builders are never hit-tested, and nothing drawn
  outside a pick id is either.
- **List order = creation order in this rebuild.** The render object's rebuild 0x181444220 clears the builders
  (0x181447280 with dirty bit 1, else 0x1814473e0; both empty hit-test object +0xb8/+0xc0), builds a fresh
  CToolRenderContext (0x18140e900) and points its +0x78 at hit object +0x20 (0x18141fe00 with 0x180946710 =
  param + 0x20), so ctx+0x78's list +0x98/+0xa0 is hit object +0xb8/+0xc0, the list 0x1814478b0 walks first. So
  the hits are: builder by builder in the order this rebuild created them, batch by batch, triangle by
  triangle, and entry [0] wins.
- **Plane square** 0x181416b70: `param_10` != 0 draws the outline (four type-1 lines), 0 the fill 0x181417290
  (type 5, both windings). Translate 0x1806bab50 and scale 0x1806c79f0 draw the visible square (mode 0xb, or 3
  with the outline) before 0x18140eba0 and the pick square in mode 0x1f with `param_10` = 0 after it: only the
  pick fill is hit-tested.
- **Translate** 0x1806ba530: axis h (0x1806bad10) begins pick id h, draws the line (type 1) and the cone
  (0x181413f60: 8 sides, cap, triangles only, mode 0x1c / 0xb) then, unless dragging (+0x62), the strip
  (0x181417c80 → 0x181417290, mode 0x1f); the centre (0x1806ba270, pick id 0) a point (type 0) and, in mode 0x1f,
  the screen quad 0x18141eb70 → 0x181417290; planes 6, 7, 8 their pick fills. The cone builder is created at axis
  3's cone, before the mode-0x1f builder (axis 3's strip), so the order is: **cones 3, 4, 5, then strips 3, 4, 5,
  the centre quad, planes 6, 7, 8; the first under the cursor wins.** Cone vertices: 0x180bf5770 across tip −
  base (u = +X, or +Y when |u·d| > 0.999; v = d × u; u = v × d), base + r(v cos a + u sin a), a = i·2π/8.
- **Scale** 0x1806c7370: axis h (0x1806c7be0) draws its line, its cube (0x181412b10 → 0x181413140, 12 triangles,
  mode 0xb) and, unless dragging, its strip in mode 0x1f; the uniform cube (pick id 1) only the mode-0xb cube;
  planes their pick fills. **Cubes 3, 4, 5, the uniform cube, then strips 3, 4, 5, planes 6, 7, 8.**
- **Rotate** 0x1806c8040: pick id 2 draws the trackball sphere 0x181419250 (20 × 20, vertex (sinθ cosφ, sinθ sinφ,
  cosθ), θ = jπ/19, φ = 2πi/19) of radius +0x524 − 0.5·+0x528·inflate in mode 0x1f (0x13 while handle 2 is
  active); rings 3, 4, 5 (0x1806c87d0) draw the visible ring before their pick id and the pick band (0x1814185b0,
  32 segments, width inflate·+0x528, camera-facing: offset ±w/2 along normalize((pivot − eye) × tangent)) in mode
  0x1f after it. +0x524 = the ring radius (hammer_gizmo_axis_length px, clamped 10..400, 0x1806b96d0), +0x528 =
  hammer_gizmo_line_thickness px (+0x520, set with +0x51c by 0x1806c9170), inflate = `hammer_gizmo_rot_inflate`
  (6, ConVar 0x1824c2088, value at its +8 → +0x58; registered 0x180051970). A ring is full (0x181418be0, 0..360)
  in an orthographic view (+0x98 == −1) or when |axis · normalize(pivot − eye)| > 0.95, else its half facing the
  eye, −90..90 about f = normalize(eye − pivot projected into the ring plane), g = normalize(axis × f). The first
  section's tangent uses the point at (a0 − step) taken as radians with a0 in degrees (the binary's own mix-up).
  **Trackball first, then rings 3, 4, 5.**
- Port: `features/viewport/gizmo-pick.ts` (ray vs these triangles, two-sided), `TranslateGizmo.tsx` (cones, then
  strips, centre, planes), `ScaleGizmo.tsx` (cubes as the box's triangles, then strips, planes), `RotateGizmo.tsx`
  (trackball sphere, then the ring bands; this replaces the 8 px pick). The strip, centre and plane tests stay the
  port's screen-space shapes (their sizes as read before). Cost per hover move with every shape tested (worst
  case, node micro-benchmark): p50 0.033 ms, p95 0.11 ms. Visible rings [D] (2026-12-10, 0x1806c87d0): drawn before
  the pick id with the line thickness +0x528 as width and 0x40 = 64 segments, the full ring (0x181418be0) in the same
  cases as the pick, else the half arc (0x1814185b0 with −90 / 90, 0xc2b40000 / 0x42b40000) about the same f, g. Port
  changed: `RotateGizmo.tsx` Ring draws a static 64-segment half arc turned about the axis each frame by
  `gizmo-pick.ts visibleRing` (no allocation), the full circle otherwise; before, the rings were always full.


### 8.1c Several objects, groups, local space, transform lock [D] (build 20261112)

- **Pivot.** CObjectSelectionSet vf47 0x1809353d0 (the reference point): one non-group node its origin, else
  vf48(0) 0x1809350e0 = **the first selected node's origin**; vf38 0x180935500 copies it into the pivot +0xc0
  (vf72 0x180938270 SetPivot) after the selection changes. The pivot picker overrides it (WORKPLANE.md §7).
- **Frame** (FUN_1800cefd0): world space the work plane; local space one object its matrix (vf 0xa0 =
  CMapPoint::GetLocalTransform 0x1809eb280, origin + angles, for meshes too: their display vertices carry the
  rotation and `angles` keeps it), several objects the first object's matrix for the translate gizmo only and
  identity (world axes) for the others.
- **Bounds** passed to CGizmo vf9 by the object tool (0x1803a9f80): box 1 = one object in local space its own
  box (0x180864df0), else the world box (set vf 0x158) or, with a turned work plane, the union in work plane
  space (set vf45); box 2 = one object its own box, else the world box. vf49 takes box 2 in local space.
- **Children.** Node origins are world positions (vf20 composes no parent), and CMapNode vf26 0x180856de0 /
  CMapEntity vf26 hand the transform record to every child: a group or solid entity's children take the same
  transform, each by its own rules. Translate does the same (vf26 with the translation).
- **Flag 8.** The rotate helper sets it in local space (vf46 0x1806c2b40: 0x40 | 8·local), the scale and box
  helpers in local space with several objects (0x10 | 8). With it CMapMesh vf26 / CMapEntity vf26 skip the
  pivot: the rotation (axis in the gizmo frame, +0xc4) turns each node about its own origin in its own frame
  (DoTransform / CMapEntity vf25 set only the angles, 0x1809eb630 composing node × R; origin unchanged), and a
  scale works in each node's frame about its own origin (meshes bake diag(s) into their local vertices with no
  translation, entities multiply their scales and restore the origin).
- **Capabilities.** The object tool sets the gizmo per manipulation mode only when CObjectSelectionSet vf26
  0x180933820 passes: no selected node is **transformLocked** (+0x367, FUN_180865570) and each node's vf144 has
  the mode's bits: Select 0xc (box gizmo, type 4), Translate 1 (type 0), Rotate 2 (type 2), Scale 4 (type 3),
  Pivot → type 1 (0x1803a9d80). vf144 by class (RTTI on 20261112):
  - CMapNode 0x180852b00 (meshes, entities, groups, paths, cables, cordons, nav links, overlays …): 0xf; minus 1
    when `origin` and 2 when `angles` is bound to an instance variable (the binding map +0x3d0 =
    variableTargetKeys / variableNames, resolved in the owning instance by FUN_180a8ef40); then AND each helper's
    vf51 (0x198);
  - CMapInstance / CMapPrefab / CMapPhysicsPin 0x18093e600: & 3; CMapProxyInstance 0x180070e00: 0; CMapDeformer
    0x1809db900: CMapTransform's, & 3 unless +0x4b1;
  - CMapTransform 0x180a1fc30 (CMapSmartProp, CMapWorkplaneMarker): with one object vf 0x498 == 0 → & ~0xc, == 1 →
    & ~8 (smart prop 0x18009db90: 1; workplane marker 0x180a1afe0: +0x4a0).
    CMapTransform under the gizmo (0x180a1f9f0 → 0x180a1fde0): rotated and scaled as a transform of its own about the
    shared pivot, its `scales` through 0x180a201d0 / 0x180a1ffb0 (`transform-family-apply.ts`); smart props,
    deformers and saved cameras included.
  Helper vf51 (FGD helper → class through the HelperRegistry_Register table 0x18080c820): CBaseHelper 0x18009db70
  0xf; 0x1800c60b0 → **3** for light, omnilight, barnlight, rectlight, particle, particle_rope,
  helper_particle_glow, area_footprint, externalHelper, gameItemModel / gameUnitModel, projectileemitter /
  projectilebarrage, orientedwidthheight(fixed), rectangle, bakeresource and wirebox (CAlignedBoxHelper);
  CAxisRotatorHelper 0x1800a28b0 → 7; CEditBoxHelper (box_*) 0x180102aa0 → 3 unless +0xb4 (the helper
  block's `allow_scale`, below; the constructor 0x180101280 clears it), then 0xf. So lights, particles and box-helper
  entities without `allow_scale` take no scale or box gizmo.
- **GizmoManipulator** (b_old.json descriptor 3): AbortDrag (Esc) has the same callback as Drag's release
  (0x18011ea90): it ends the drag and keeps it. SetBoxManipulateAboutCenter (K) / ...ApplyUniformScaling (J) /
  AlternateManipulation (Alt) / ToggleSnapping (Ctrl) pass their held state to CGizmo (0x1806b6e50 → helper vf16,
  0x1806b6e70 → vf17, 0x1806b6e30 → +0x16 and helper vf37, 0x1806b7080 → +0x17).

Port: `gizmo-target.ts` (objectsTarget: any count, children, flag 8), `rotate-apply.ts` rotateNodeLocal,
`scale-apply.ts` scaleNodeLocal, `transform-family-apply.ts` (CMapTransform and its classes), `gizmo-frame.ts` objectsFrame, `transform-caps.ts` (vf144, helpers, lock),
`components/Scene.tsx`, `commands/gizmo-commands.ts` (AbortDrag, K, J), lib/vmap/load.ts (transformLocked,
variable bindings). Resolved: a binding counts only when it names a variable of the map's CMapVariableSet
(root `mapVariables.variableNames`, found by FUN_180a8ef40 through CMapWorld vf160); a workplane marker's
+0x4a0 is 0 (its factory 0x180a95710 clears +0x498 and +0x4a0; the only writer, 0x180a1b280, needs +0x498 of
1 or 2), so one selected marker allows translate only; a CEditBoxHelper's +0xb4 is the helper block's
`allow_scale` (HelperFactory_box_*: KeyValues GetBool "allow_scale", default false), which lifts its vf51 from
3 to 0xf.

### 8.1d The component frame and the box gizmo [D] (build 20261112)

**Component frame** (CBaseMeshSelectionTool 0x1800b6020: in local space `frame = set vf46`, the pivot is its
origin; world space the work plane and the set's pivot). Columns X, Y, Z:
- Faces, CPolyFaceSelectionSet vf46 0x18091eaf0: the first island (FindFaceIslands) of the first mesh's
  selected faces → 0x1808c45d0: n = Σ world face normals, t = Σ texture axis U (channel 0 face data, mesh
  local), origin = mean face centre; |Σn| < 1 or |Σt| < 1 → the first face's n and t. X = n × t, Y = n × X,
  Z = n (each normalised). A mesh under a deformer goes through it (0x1809dcac0 / 0x180c1ef50).
- Edges, 0x1808c3d20: the face the first edge shares with a later edge (else its first face); d = the first
  edge's direction (half-edge order); every edge open and closing a border loop (0x1808c6380, 0x180c9c830 = 3)
  → origin the loop's centre, n its plane fit (0x180bfb320), else origin the first edge's midpoint and n that
  face's normal; tiny n / d → the node matrix's Z / X; X = n × d, Y = n × X, Z = n; n × d tiny → the node matrix.
- Vertices, 0x1808c4eb0: the edges between selected vertices (0x180cb3e20 → 0x180cb9a40: per selected vertex in
  order, its ring edges (GetEdgesConnectedToVertex, lower-handle halves), each once in first-met order, kept when both
  ends are selected) as above; none → the first vertex's first edge, origin at the vertex.

**CBoxScaleGizmoHelper** (vtable 0x1816db720, gizmo type 4, the Select mode's gizmo):
- Handles (0x1806c63f0, records {id, opposite, 0, point} at +0x268 over the vf49 box, in the frame): 3 / 4 / 5
  the +X / +Y / +Z face centres, opposite 9 / 10 / 11, each only with extent on its axis; edge midpoints 6..8,
  12..20 and corners 21..28 (a corner's opposite stays in the face plane most facing the view) are laid out
  too, but they draw and pick only with +0x556 set (0x1806c5950), which only the constructor writes (0): the
  six face handles are the live ones.
- Pivot (vf16 0x1806bdd60): the opposite handle, or with K the midpoint of handle and opposite.
- Drag plane (0x1806bc840): a face handle takes, of the other two axes, the one more parallel to the cursor
  ray (tie → the second), through the pivot; edges the plane of their two axes; corners the face plane, or a
  camera-facing plane with K.
- Update (vf44 0x1806bd430): the cursor on the plane, snapped on every axis by the snap helper (snapper vf4 →
  0x1800cfcb0 → CToolSnapHelper::Snap, no constraint) while snapping is on and uniform scaling off (vf47
  0x1806bde50), kept to the axis from the start point; 0x1806bbbb0 in the frame: d = handle − pivot, Δ = point
  − handle, for each moved axis with |d|, |Δ| > 0.001: s = Δ / d + 1; new size = max(1, size·s) in local space
  or without snapping, else snapper vf3 max(grid, size·s); uniform (J) gives every moved axis the largest s;
  +0x94 = d, +0xac = scale, +0xa0 = d·scale. With hammer_gizmo_compute_matrix (default 1) 0x1806bbfc0 also
  builds the matrix +0x24 about the pivot. Readout: " Scale: " with the mask of the axes along which handle
  and opposite differ (0x1806bba70). Apply: as the scale gizmo (vf46: 0x10, | 8 local with several objects).
- Render (vf24 0x1806bdba0 → 0x1806c5b20): face handles in their axis colours (entries 0 / 1 / 2, hot 3), a
  screen square of 6 px (edges / corners 4 px; ×1.5 hot, 0x1806c54e0) and a cone (0x1806c5da0) along handle −
  opposite from 18 px to 6 px inside the handle, radius 6 px, colour × 0.7; a face pair within 0.999 of the
  view direction hides (0x1806c4dd0).
- Typed (vf34 0x1806bb4c0): "%f" for a face handle (edges / corners "%f%c%f"), relative to the last scale
  +0x254, through 0x1806bbbb0 (minimum and snapping apply), one complete transform; '-' refused.

Component frame details: the edge direction is the chosen face's half-edge of the first edge (0x180ccb3f0
picks the half-edge in that face; 0x180ccb7f0 returns the twin's vertex, then its own), d = from − to against
the face's winding; the border loop is walked along the open side (0x180cc73e0) and fitted by Newell's normal
and centroid (0x180bfb320); an island's fallback face is its seed, the first selected face.

Port: `comp-frame.ts`, `hooks/use-gizmo-target.ts` (local component frame and pivot), `box-drag.ts`,
`box-typed.ts`, `components/BoxGizmo.tsx` (objects and components, Select mode). A half-edge's +0x00 is its
head (target) vertex [D] (MESH.md §2: AddEdge 0x180c92180, GetHalfEdgeVertex 0x180cc27c0, 0x180cafdd0), so
0x180ccb7f0's (twin's vertex, own vertex) is (from, to) along the face's winding, which fixes the signs of d and
of the loop normal.

Which edge and which face [D]: the vertex fallback takes the vertex record's stored outgoing half-edge (+0x00,
0x180cc3ce0) and turns it into its edge, the lower index of the pair (0x1800c50a0 compares against the twin at
+0x10); GetFacesConnectedToEdge 0x180cc3bc0 returns (face(that half), face(twin)), so an edge's faces are tried
canonical half first. Both choices come from the mesh's half-edge table (`PolyMesh.he`, MESH.md §2 "Half-edge state"): read from the vmap's
arrays (`lib/vmap/half-edge-order.ts`), kept by every topology op with Hammer's handle allocation (`lib/mesh/
half-edge-*.ts`, `edit-mesh-table.ts`), written back by `polygon-mesh-writer.ts`, and queried through
`lib/mesh/half-edge-order.ts`. FlipAllFaces (0x180cbfb50) swaps the heads of each pair's halves and points every vertex
at its half-edge's twin: a vertex keeps its neighbour and each canonical half reverses on the same face.
Every topology op keeps the table with Hammer's allocation, so the choices hold after edits too; edge component indices
are Hammer's edge numbering and an edge is handed to ops as its full edge (MESH.md §2 "Element numbering after
edits"). Only a mesh whose faces no table can hold (non-manifold input) falls back to the face walk. A face's texture axis is its stored one, else what InitializeFaceTextureParameters writes (world
alignment through the node frame, stored mesh-local; MESH.md §6); the old fallback skipped the inverse frame.

Cursor to plane, all gizmos [D] (2026-12-23): the drags meet their plane through 0x1806b8e80, which never fails: a cursor above the
plane's horizon gives the point 0.95 of the far distance along its ray, so a drag goes on. A 2D view's camera stands
28377.92 behind the origin's plane (0x180171540, far 56755.84), which is the eye the edge-on tests use. The trackball's miss of its
sphere uses the plane through the pivot facing the camera. Port: `gizmo-plane.ts`. The box gizmo snaps to a vertex under
the cursor first, then to the grid, which needs Grid Snapping (0x1808af070, snap flag 2), and starts at the handle's own pixel.

### 8.1e The translate gizmo's handles [D] (build 20261112)

CTranslateGizmoHelper (vtable 0x1816db8e8; the drag is §8) renders through CTranslateGizmoRenderData (0x1816db6c0,
vf24 0x1806c0020 → 0x1806ba530) with the colour table entries 0 / 1 / 2, hot 3, centre 16, pivot line 15 and the
ConVars axis length, line thickness, axis scale and 4.0 (centre point size):
- axis 3 / 4 / 5 (0x1806bad10): a line from the pivot to L and a cone from L to 1.25·L of radius 0.1·L, 8 sides;
  its pick strip runs from the centre size to 1.25·L, 2·1.5·0.1·L wide;
- centre 0 (0x1806ba270): shown with +0x4e4 = helper +0x279 (1 from the constructor 0x1806be010, never written
  again), drawn as a 4 px screen point while +0x4e5 = helper +0x27a is 0 (the constructor's 0);
- plane 6 / 7 / 8 (0x1806bab50 → 0x181416b10): the square of its axes from 0.5·L to 0.75·L, in its normal's colour;
- an axis within 0.999 of the view hides with its planes; while dragging only the dragged handle and the centre;
- the pick pass draws axes 3, 4, 5, the centre, planes 6, 7, 8: the last drawn under the cursor wins.
Per tick (vf44 0x1806bf3e0): +0x250 = D, +0x25c = D normalised; EventGizmoLengthChanged_t (0x1806bde80 →
0x1801f41b0): the mask's colour names, " Length: ", |D| (%lg). Typed (vf34 0x1806be150, while +0x25c is not zero,
vf42 0x1806be980): "%f", a leading '-' accepted; the move is value · +0x25c − +0x250, one complete transform.

Drawing details (build 20261112):
- The planes are solid quads in render mode 0xb. The render-mode table at 0x181a3e230 gives it flags 0, so
  their state has none of D_SHADED, D_NO_CULLING, D_NO_ZTEST, D_DEPTH_BIAS (bit meanings in PAINT.md §1, read 2026-12-05). While a handle is dragged in a perspective view they draw as outlines.
- The cone's base cap is a disc shaded by FUN_18141e270, dot(n, normalize(1, 2, 3))·0.35 + 0.65 (the
  open cone itself is unshaded).
- While snapping moves the gizmo away from the cursor's raw position, a ghost copy of the handles is drawn at the
  raw position in grey 0x808080 at alpha 0x80.
- With ShowTranslationDistance (settings+0x260, default on; it feeds +0x4e6, not +0x4e5), a line in the pivot
  line colour (15, 006ec8) runs from the drag's start to the gizmo, labelled with its length "%.2f" at the
  midpoint.

Port: `translate-drag.ts`, `translate-typed.ts`, `components/TranslateGizmo.tsx` (objects and components; the
drei handles are gone), with the snapping of gizmo-snap.ts / plane-snap.ts / vertex-snap.ts.

### 8.2 Shift with a gizmo: clone, stamp, extrude [D] (build 20261112)

Shift has three meanings, by binding (`hammer_key_bindings.txt`) and the command's modifier tag
(descriptor +0x24, tested by 0x1813069d0 → 0x18130fcc0 "is a binding with this tag held on the target"):

| where | binding | when | effect |
| --- | --- | --- | --- |
| object mode | ToolSelection/CloneSelection (Shift, modifier 3) | held when the drag begins | **Clone the selection and drag the copies** |
| any gizmo drag | GizmoManipulator/StampClone (Shift) | pressed during a drag | **Leave a copy behind** (object mode only) |
| face / vertex mode | ToolFaceSelection, ToolVertexSelection/Extrude (Shift, modifier 2) | held when the drag begins | **Extrude**, then drag the new caps |
| edge mode | ToolEdgeSelection/TransformExtrude (Shift, modifier 2) | held when the drag begins | extrude the edges, then drag |

- **When a drag begins** [D] (2026-12-23): GizmoManipulator/Drag's press (0x18011e800) only picks the handle, makes it hot and
  keeps the press point (+0x20, +0x28 = 1). The first drag move (phase 2, so after the command's 5 px; 0x18011e9a0, +0x29 == 0)
  begins the helper from that point (CGizmo vf 0x98 → helper vf 0x60 → listener vf0) and updates it at once; the end
  (0x18011ea90, also AbortDrag) clears both bytes. A click on a handle or a shorter move changes and records nothing, and Shift is
  read at that first drag move. Port: `features/viewport/gizmo-press.ts`.
- **The press takes the cursor to a translate gizmo** [D] (2026-12-23): when the gizmo's type +0x10 is 0 (translate, any handle),
  0x18011e800 projects the gizmo's position into the view, makes that the press point (+0x20) and, with no pen down
  (0x180946b80), sets the cursor there. A page cannot move the cursor, so the port adds the jump to every position of the drag
  (`features/viewport/translate-warp.ts`).
- **CloneSelection.** The selection tool hands the gizmo its listener at tool+0x370 (CToolSelection
  vf9 → CGizmoHelper ctor 0x18011cc70 → CGizmo 0x1806b6590 → each helper's +0x10). Listener vf0
  (0x1803a7190, drag begin): with modifier 3 held it sets +0x43 and records **"Clone objects"** instead of
  "Translate/Rotate/Scale selection" (also when nothing can be cloned). Listener vf1 (0x1803a7430, every tick): on the first tick, if +0x43
  and the modifier is still held, it gathers the cloneable selected nodes (node vf 0x178) and calls
  **CMapDoc CloneObjects 0x18087cf50 with flags 1** (bit 0 = select the copies, 0x1808a3060), passing the
  drag's translation; the copies get selection state 2 and the transform targets are rebuilt from the
  new selection. So the originals stay where they were and the copies move. +0x43 is cleared after.
- **StampClone.** GizmoManipulator/StampClone (0x18011eb60) → gizmo+0xd8+0x58 (the current helper) vf15
  (0x1806c0490): only while a handle is dragged (+0x1f4 != −1) it calls listener vf3. CToolSelection's
  vf3 (0x1803a8140) records **"Stamp Objects"** and calls CloneObjects with **flags 0**: a copy where
  the selection is now, not selected; the drag carries on with the same objects. ToolSelection/StampClone
  (0x1803a57b0) is the same call when the tool's state is 3. The mesh tools' listener (tool+0xf8,
  vtables 0x181e3cfb0 / 0x181e3b530 / 0x181e3dda8) has vf3 = 0x180070df0 (`ret`): **no stamp in
  face/edge/vertex mode.**
- **Extrude.** CBaseMeshSelectionTool listener vf0 (0x1800b3260): with modifier 2 held it records
  **"Extrude %s"** and ORs 0x80 into the begin flags; the begin (0x1800b24d0) then runs the tool's
  SetupForExtrude (vf69). Face tool: 0x180380e40 → per mesh CMapMesh::ExtrudeFaces (0x1809b11d0) with
  **distance 0** → CHammerPolyMesh::ExtrudeFaces (0x1808ce7e0) → CPolygonMesh::BevelFaces (0x180c981a0,
  mode 1: connected faces extrude as one region); each new side face copies material index (+0x2fbc) and
  face flags (+0x2fda) from its source face; OffsetFacesAlongNormal runs only for a non-zero distance.
  The gizmo then moves the caps. **The result is the same mesh with new faces, not a new object.** Edge
  tool: vf69 0x18036c060 → ExtrudeEdges (MESH.md §4.11).

- **When the extrude runs** [D] (re-read 2026-12-02): not at the begin. The begin 0x1800b24d0 only arms
  tool+0x14e. Every tick, listener vf1 0x1800b3480 ORs 0x80 into the tick's flags (+0x108) when modifier 2
  (Shift) is held **at that tick**. The update 0x1800b2630 skips ticks whose transform is the identity
  (translation < 0.001, unit scale) while +0x14e is set. On the first other tick it runs SetupForExtrude
  (vf69, slot 0x228) if that tick has 0x80, sets +0x14f (FinishExtrude at the end), re-snapshots the set
  and clears +0x14e. So the extrude is made by the first tick that moves, with Shift down then, for every
  gizmo type: translate, rotate (the **extrude rotation**: Shift + the rotate ring around a placed pivot
  turns the new strip about the pivot, one strip per drag), scale and the Select box. The undo text
  ("Extrude %s" or "Transform %s") is chosen at the begin (the first drag move). In manipulation mode 4 the update hands
  the drag's matrix to set vf60 (pivot only) instead of vf61.
- **The pivot through an extrude** [D]: edge SetupForExtrude 0x18036c060 reads the set's pivot (vf 0x238),
  clears the hover, RemoveAll, extrudes and SelectEdges per mesh, then SetPivot (vf 0x240) with the saved
  value (the vertex tool does the same). The selection change in between would otherwise reset it.
  Repeated Shift + rotate drags therefore keep turning about the same point.
- **Drag end** (listener vf2 0x1800b3640): in manipulation mode 0 (Select box) the set's ResetPivot (vf73).
- **Vertex tool:** vf69 0x180396040 → CMapMesh::ExtrudeVertices (0x1809b0640) with the grid size
  (MESH.md §4.11a). **Edge tool:** vf69 0x18036c060 → CMapMesh::ExtrudeEdges (0x1809b02f0), width
  grid × 0.25, which takes ExtendEdges instead when every selected edge is open (MESH.md §4.11, §4.11b).
  Both select what the operation returns, after clearing the set.
- **LockedManipulation** (GizmoManipulator, also Shift, 0x18011ebf0 on press and release): CGizmo+0x15 =
  "a modifier-2 binding is held" (0x1806b7020), then the helper re-sends its current transform (vf37 →
  vf50 0x1806b8640, only mid-drag). The only reader of +0x15 is CPathTangentHelper (0x18019cbda, via
  0x1806b6a90), so for object and component gizmos it changes nothing.

Port: `features/viewport/gizmo-shift.ts` (clone, stamp, lock flag), `stamp-undo.ts`,
`components/Gizmo.tsx` and `RotateGizmo.tsx` (CloneSelection on the first tick),
`commands/gizmo-commands.ts` (StampClone, LockedManipulation, typed values), `comp-extrude.ts` +
`components/CompGizmo.tsx` with `lib/mesh/extrude-faces.ts`, `extrude-vertices.ts`, `extrude-edges.ts`,
`extend-edges.ts`; the first-tick rule in `gizmo-target.ts` compTarget and `CompGizmo.tsx`. Undo: Hammer records the drag once at its start and the stamp's copies separately;
with whole-document snapshots the stamp opens its own group, the rest of the drag merges into it, and at
the end of the drag that group's snapshot takes everything as the drag left it minus the copies, so
undoing the stamp removes only the copies and a second undo reverts the drag.

### 8.2a Align To Surface (translate drags) [D] (build 20261112, same addresses in 20261124)

- **The checkbox.** CQToolTransformUI's "Align To Surface" (Translate only) binds tool +0x3b6. The slot dispatcher
  0x180088da0 case 0 writes +0x3b6 and the setting **TranslateToolAlignToSurface** (static 0x1824c96c8, default
  off), saves the settings (0x181481320), refreshes the tool (vf 0x178) and the panel (0x1802a2cf0). The Translate
  gizmo set-up 0x1803a9d80 reloads +0x3b6 from the setting.
- **ToolSelection/ToggleAlignToSurface** (Alt, modifier tag 4): press / release only refresh (0x180362090); the
  tick reads it.
- **The tick.** CToolSelection's gizmo listener vf1 0x1803a7430 restores the node snapshots, runs CloneSelection
  on the first tick (§8.2), then asks **0x1803aa330** for a mode: 0 → the plain apply 0x18039b9c0, else
  **0x18039bb00**(tool, record, mode). 0x1803aa330:
  1. 0 unless the gizmo manipulation mode (manager +0x64) is 1 and the record is a translate record (type 0).
  2. drop = active view (vf18) → +0x17b8 drop target → +0xe8 (an asset drag in progress).
  3. No drop and +0x3b6 off → 0. Alt alone does nothing.
  4. Any selected node whose vf 0x488 CanSnapToGrid is false (CMapMeshLocator, CMapPathLocator) → 0.
  5. drop → 1; Alt → 1; else 2.
- **0x18039bb00.** align = (drop ? +0x3b7 : +0x3b6) XOR (drop ? +0x3b8 : Alt). n = the record's hit normal
  (+0xf0, normalised) when align and the record has a hit (+0xe0), else the work plane normal (doc +0xe4c).
  - Mode 1: each selected node SetAngles(DropAnglesFromNormal 0x1809392a0(n, work plane X, Z)) (node vf 0x90), then
    selection set vf58(record translation, flags 0).
  - Mode 2: axis = normalize(start × n) (start = record +0xe4); |axis|² > 0.25 → angle = acos(min(dot, 1)),
    quaternion (sin ½a · axis, cos ½a); M = that rotation about the set's pivot (vf 0x238) plus the translation;
    vf58(M, 0x40), then vf60(record).
- **The record's surface fields.** 0x1806b87f0 resets the record (no hit, start = normal = 0) at every drag begin
  (vf12), at the end and in typed values (vf34). CTranslateGizmoHelper vf43 0x1806beec0, centre handle in a
  perspective view: start = the gizmo frame's Z column, replaced by the normal of the trace under the press (flags
  0x8888). vf52 sets +0xe0 / +0xf0 from its perspective trace, except when the snapper's vertex wins (that branch
  returns before touching them).
- **Drops.** +0x3b7 = CreateDragObjects' out flag (FUN_180180170): 1, except asset type index 0 (the
  FUN_180181100 branch, not dropped by the port). +0x3b8 = Alt: the CQMapView drag timer 0x18022b510 reads
  QGuiApplication::keyboardModifiers() bit 27; on a change it sets the flag and re-ticks (0x180179330). A right
  press during a drop adds 90 to tool +0x478 and re-ticks (0x180179660); a full byte scan finds no reader of +0x478.
- CMapPoint vf25 applies increments, but the listener restores the snapshots each tick, so every record is relative
  to the drag start (the port's TargetDrag).

Port: `web/src/features/viewport/surface-align.ts` (store, mode, normal, turn), `surface-tick.ts` (the per-tick
choice; canSnap computed once per drag), `surface-apply.ts` (the node writes), `gizmo-target.ts` objectsTarget
`surface`, `TranslateGizmo.tsx` (record fields), `translate-typed.ts` (reset record), `ToolPanel.tsx` (checkbox),
`asset-drop/drop-session.ts` (drop: mode 1 every tick). Tests: `surface-align.test.ts`. Checked in the browser on
the sample map: floor → wall turns 90°, Alt with the checkbox on uses the work plane angles, checkbox off (with or
without Alt) only moves.

### 8.3 Arrow-key nudges [D] (build 20261112)

ToolSelection/Nudge{Up,Down,Left,Right} (arrows) and NudgeRotate* (Alt+arrows) are one handler,
CmdPress_NudgeUp_etc 0x1803a52e0, registered (0x180397800) with direction 0..3 (Up, Down, Left, Right)
and mode 0 (translate) / 2 (rotate) on the press callback and on the key auto-repeat callback (CmdCb3);
the release (0x1803a5780) clears the repeat flag tool+0x3b5.

1. Gate: a view under the cursor; the setting "Nudge" (g_HammerSettings +0x82, loader default 1); the
   tool not busy (vf 0x88); a non-empty selection (set vf 0xd0(1)).
2. Undo description "Nudge up/down" / "Nudge left/right" (tool+0x3d8) and merge key
   "CToolSelection:nudge vert" / "...horiz" (tool+0x3e0), which the listener's drag begin passes to
   UndoRecordStateWithDesc, so a run of nudges in one orientation is one record.
3. CGizmo vf40 (0x1806b6c30, view, mode, dir): the current helper if its type is `mode`, else the
   translate (+0x60) or rotate (+0xd68) helper set up from the current one; then helper vf38.
4. Axes (FUN_1806b7650, adjust on): the camera's forward (0x1814223c0), left (0x1814223d0) and up
   (0x181422400) vectors each snap to the closest signed frame axis (0x180170be0: +X, +Y, +Z, −X, −Y, −Z,
   the first strictly larger dot). The camera (+0x50) holds a world-to-view basis as rows at +0x1d8
   (view x, right), +0x1e8 (view y, up) and +0x1f8 (view z, back); 0x180156ea0 and 0x180156fc0 return
   their row negated (`xorps` with the sign mask before the store), 0x1801570e0 as is. So 0x1814223c0 =
   forward (the vector SteamAudioGenerateSingleProbe steps along), 0x1814223d0 = left, 0x181422400 = up;
   the 2D pan agrees (0x1801571f0 returns forward, −row(+0x1d8) = left and up, and pans the camera by
   left·dx + up·dy). Unless
   the camera is orthographic (camera +0x68 == −1, written by the orthographic setup 0x181422890 that
   SetViewType calls for the 2D views): if `|dot(forward, frame Z)| > 0.2` and the snapped
   forward is not ±Z, forward becomes +up (looking up) or −up (looking down). Up is flipped last if it
   opposes the raw camera up.
5. Translate (vf38 0x1806bec50 → 0x1806bea10): step = the snapper's grid size when grid snapping is on,
   else 1; Up +step·up, Down −step·up, Left +step·left, Right −step·left. Rotate (vf38 0x1806c2e30 →
   0x1806c2be0): a fixed **45 degrees**, Up +45 about left, Down −45 about left, Left −45 about forward,
   Right +45 about forward. Either runs as one complete transform (begin, update, end).
6. 2D views (+0x84 < 3): if both corners of the selection bounds were on screen before the nudge
   (0x1801706e0) and the bounds still fit the view, each corner is brought back inside with a 25 px
   margin (0x180171330: shift = margin − p below 0, size − p − margin past the edge, divided by the
   zoom, and the camera pans by it).

Port: `features/viewport/nudge-axes.ts` (pure), `nudge.ts`, `commands/nudge-commands.ts`; the bind
manager gained the auto-repeat callback (`CommandHandler.repeat`). The transform is the object gizmo's
own (`gizmo-target.ts` objectsTarget) for any number of selected objects, about the set's pivot, with
children, transform pins and the texture scope as in a drag.

The gizmo's boxes (0x1803a9f80 → 0x1806b89d0, `frame-box.ts`) [D]: helper +0x214 = one item's local box
+0x14c (0x180864df0), else the set's world box (vf 0x158); helper +0x1fc = the local box in local space
with one item, else 0x1800cf0e0: the world box for an unturned work plane, the nodes' GetBounds in the
plane's frame (vf 0x168) for a turned one. The same bounds start a MoveSelected drag (0x1803a0790).

### 8.4 Quick hide (H, Ctrl+H, U) [D] (build 20261124)

Port: `web/src/features/quick-hide/`. Session handlers 0x18013ec90 / 0x18013ecb0 / 0x18013ecd0 take the
session's doc (+0x138, +0x10) and jump to CMapDoc 0x18088e3f0 / 0x18088e4f0 / 0x18088e530. Those work on the
selection manager at doc+0x120: +0x10 current mode, +0x50[mode] that mode's set, **+0x90/+0x98 a vector of
quick-hide sets, one per set type** (type = set vf 0x250, compared by its first dword).

- **QuickHideSelection 0x18088e3f0**: return if the mode's set is empty (0x1808a0110 → set vf 0xd8). Undo
  record `"Quick hide %d selected"` (count = set vf 0xe0) via UndoRecordStateWithDesc 0x18086e4f0 on the doc.
  0x1808a0680 → 0x18089dc50(mgr, set): find the quick-hide set of the same type, else clone an empty one
  (vf 0x28(1, mgr)) and append it; add the selection (vf 0xf8(set, 2, 0)); post
  EventSelectionQuickHide_t (0x18089d2b0). If that returned true, clear the mode's set (0x1808a0a40 → vf 0xb8).
- **QuickHideUnselected 0x18088e4f0**: undo record `"Quick hide un-selected"` first, then 0x1808a06a0: the
  objects to keep are the set's objects (vf 0x70), or with an empty set the top of the open-instance stack
  (0x180885610 → doc+0x98 → 0x180931a70); vertex / edge / face sets first quick-hide their meshes'
  unselected components (0x18089c890 / 0x18089c370 / 0x18089c5c0: a set of the same type filled over those
  meshes and inverted, CPoly*SelectionSet vf31 / vf35, then 0x18089dc50) and contribute their meshes.
  Nothing to keep → status `"Nothing selected, cannot hide un-selected."` (0x18089c2d0, level 3). Otherwise a
  temporary CObjectSelectionSet (0x180933030, filled 0x180937890, against the world 0x180935710) of the other
  objects goes through 0x18089dc50. The selection is not cleared.
- **ShowQuickHide 0x18088e530**: only if 0x18089fd40(mgr, null) (any quick-hide set); undo record
  `"Unhide quick-hidden"`, then 0x1808a37b0: every set cleared (vf 0xb8) and destroyed (vf 0x20), count 0,
  EventSelectionQuickHide_t.
- 0x18089fd40(mgr, node) with a node: true when some quick-hide set contains it (vf 0x270).
- Drawing: `CMapDoc::IsNodeVisible` 0x180891cd0 (mode 0) asks 0x1808a01a0(mgr, node), which walks the same
  quick-hide sets (vf 0x50); a quick-hidden node then gets `SetVisibilityState(false)` (vf193 0x608) through
  0x180894ca0, the same path a `force_hidden` node takes, so its scene objects (a light entity's scene light
  included) go off. The port drops quick-hidden lights from the lit views and Show Light Overlap.
- Quick hide never writes `force_hidden` (+0x366): only 0x18086bc00 writes it, called from one UI check box
  (0x1803b10ba). The sets are document state, not map elements, so they are not saved.
- Edge mode: ToolEdgeSelection binds H to SetNormalsHard (0x18036f1b0, arg 1), which wins over the session's
  QuickHideSelection while the view has focus. ToolSelection binds Alt+H to HideElement (0x1803a5dc0, arg 5:
  filters the selection by node vf 0x598 & 16, the table's value for 5) (effect: hides the picked smart prop element). 2026-12-05 [D], re-read 2026-12-23: 0x1803a5dc0 is
  CToolSelection's configuration command family (HideElement, Next/PreviousVariation, Randomize/Reevaluate/
  ResetConfiguration); the arg maps through the table 0x181763ab0 ({0,1},{1,2},{2,4},{3,8},{4,8},{5,16}) to a
  mask, so arg 5 keeps nodes whose vf 0x598 has bit 16, then calls vf 0x5a0(arg) on each under one "Change
  Configuration" undo (arg 1 without undo, + FUN_180867240). It acts on configurable elements (smart props),
  not on quick hide; ported 2026-12-22 (`features/smart-props/configuration-commands.ts`).
- [D] (2026-12-05, 20261112) A quick-hidden object hides its subtree: CMapDoc::IsNodeVisible 0x180891cd0 calls
  itself on the parent first, then tests the quick-hide sets (0x1808a01b0).
- **Which objects Ctrl+H hides [D]** (20261112, 2026-12-05; was [I]). 0x18088e500 → 0x1808a06b0: the kept list is
  the set's objects (vf 0x70), or with an empty set the open-instance stack top only (0x180885620; its target is
  not added); the component branches 0x18089c5d0 / c380 / c8a0 come first. A temporary CObjectSelectionSet
  (0x180933040) is filled with the kept list (0x1809378a0) and inverted against the world (0x180935720):
  - candidates L = the world's direct children (0x180860300(world, 0, flags 0x45, top level): flag 1 skips worlds,
    flag 4 skips nodes with `target` referrers, i.e. instance targets);
  - the invert 0x1809357e0, per old item k in order: X += k and the childless nodes under k (walk 0x180864a30);
    then breadth first from parent(k), per ancestor a: X += a, parent(a) queued; each instance referencing a
    (0x180861500): active (+0x55f) → X += it and its parent queued, inactive → Y += it; a's direct children that
    are not instance targets (0x180860300(a, 0, 4, top level)) → Y. Then Y −= X; the set becomes L − X (op 3),
    then Y is added (op 2).
  - So the kept objects' groups stay visible while their other members hide, other inactive instances of a kept
    object's target hide, and instance targets are never hidden. 0x18089dc60 adds the result to the quick-hide set.
  Port: `quick-hide.ts othersOf`; tests in `quick-hide.test.ts`.

### 8.4b Select All / Invert: which objects [D] (build 20261112, read 2026-12-05)

- Cmd_SelectAll 0x1801391d0 ("Select All") → 0x1808a2ee0 → the mode's set vf 0x110; Cmd_InvertSelection
  0x180139230 ("Invert Selection") → 0x1808a00c0 → vf 0x118. CObjectSelectionSet (vtable 0x181777258): vf34
  0x180937720 (vf 0x110) clears a non-empty set and adds the list (0x1801e15e0 mode 2, repeats dropped) inside the
  vf 0x220 / 0x228 bracket; vf35 0x1809356a0 (vf 0x118) inverts against the same list (0x1809357e0).
- The list, 0x1809346c0: the root is the first selected item's world (vf 0x500), else the document's
  (0x180885690: top of the edit-scope stack doc+0x98 that has a world, else doc+0x80). Its tree is walked depth
  first (0x180864a30 / 0x180864f00, flags 0): a node with children is descended into and **not returned**, so only
  childless nodes come out, in child order. Each gives GetSelectionRoot(mode) (vf94 0x2f0, null unless the node is
  selectable), kept when 0x180866ba0 (node+0x371, selectable = visible && in the editing scope) is set on it.
- So: Objects never takes a group (an empty group is a leaf whose root is null); Meshes keeps point entities and
  takes a solid entity's meshes; Groups takes each capturing group once; anything hidden (quick-hidden, set-hidden,
  filtered, cordoned out) or outside an open instance is skipped. Hide Unselected (Ctrl+Shift+R) uses vf 0x118, so
  its set holds the same leaves' roots, not their non-capturing parents.
- Components [D]: vertex Select All (CPolyVertexSelectionSet vf34 0x180910f30 → 0x180911dd0: GetAllElements, then
  SelectVertices 0x1809119d0) and edge Select All (vf34 0x180918f60 → 0x180919cf0: 0x180913570, then SelectEdges
  0x180919910) check only that each handle is live, so **hidden vertices and edges are selected too**; face Select
  All (0x180922ee0) keeps a face only when 0x1808dfac0(face, 3, 1) passes: not quick-hidden, not hidden by a face
  set, material slot not hidden by UpdateMaterialVisibility (MESH.md §4.29). Invert uses the same lists.
- Port: `edit/selection.ts selectableObjects` / `compKeys`, `viewport/selectable-nodes.ts selectableTest` (+0x371,
  shared with box / lasso). The port's documents hold one world, so the root choice reduces to it. Tests: `select-all.test.ts`.

### 8.5 Selection sets [D] (build 20261112; handler addresses are the same in 20261124)

**Whose sets [D 2026-12-23].** Every map root has its own manager (root +0x250). The commands take the active root
(0x180885690: the innermost open prefab's root, 0x180931a90, else the document's; none while the document is not active),
and the pane shows the root of EventActiveMapRootElementChanged_t (0x180249890: +0x78 = root+0x250, tree cleared and
rebuilt), posted by Activate 0x1808786a0 → 0x18086f370. So while a prefab is open its own map's sets and its own world's
CVisibilityMgr are the ones shown, changed and saved. Port: `instances/prefab-sets.ts` (entering swaps them into the store).
A closed prefab's copies follow those sets too: IsNodeVisible 0x180891cd0 asks the manager of the node's own world
(0x18092da70, 0x180b76080), so what the prefab's map hides is not drawn. Port: `shownPrefabNodes`, `prefabSource`;
the nav gather, Map Check and the smart props of prefab worlds take it through `ownWorldFlag` (prefab-worlds.ts).

Port: `web/src/features/selection-sets/`, file format `web/src/lib/vmap/selection-sets.ts` and
`face-flags.ts`. The set manager is the document's +0x250 (its first field is the map root; 0x180a2xxxx).

**File.** CMapRootElement `rootSelectionSet` is a CMapSelectionSet with no name and no data; its `children` are
the sets. CMapSelectionSet (attrs 0x180ad2960) has `children`, `selectionSetName`, `selectionSetData` (null until
something is added). Data elements: CObjectSelectionSetDataElement "objectSelectionSetData" `selectedObjects`
(element refs, vf10 0x180932c10); CFace/CEdge/CVertexSelectionSetDataElement "face/edge/vertexSelectionSetData"
`faces` / `edges` / `vertices` (int_array of mesh handles) parallel to `meshes` (CMapMesh refs), one row per
component (CFaceSelectionSetDataElement vf10 0x18091b610, writer 0x180912230). Shipped maps (toolscene_lighting_*,
the zoos) only have object sets. The current build writes no `setType`.

**Hiding** never touches `force_hidden`. 0x180a25a20(mgr, set, show) runs over the set and its sub-sets
(0x180a24210, sub-sets first) and calls each CSelectionSet's vf77 (0x268) with (world, flags = show·2+1, show, …):
- CObjectSelectionSet 0x180937e50 → 0x180891470 → per object 0x180b76510 on the world's CVisibilityMgr
  (saved as `visbility` `nodes` + `hiddenFlags`): hide ORs flag 1 into the object's row (a row is added on first
  use, 0x180b75e50); show clears flags 3 on the object and every ancestor up to the world.
- CPolyFaceSelectionSet 0x180923780: `CMapMesh::SetFaceFlags(mesh, face, 2, !show)` (faceData "flags:0" bit 1).
- Vertex and edge sets cannot hide: vf 0x260 is false (0x18009db60); objects and faces return true.
- With show false, the active selection's vf 0xa0 then drops what is now hidden.
- CMapDoc::IsNodeVisible 0x180891cd0: parent visible, and Show All (doc +0xa5f) or the CVisibilityMgr test
  0x180b76080 (row flags & 0xb & ~disabled == 0); then quick hide (0x1808a01b0).

**Commands** (undo text in quotes; UndoRecordStateWithDesc on the doc):
- HammerEditorSession/CreateSelectionSet (Ctrl+R, 0x18013eb60) and SelectionSetEditor/NewSelectionSet
  (0x1802492b0) both open 0x18024a620(mgr, mainwindow, fromEditor). Dialog 0x180244fa0 "Create selection set":
  "Name: " as an editable combo of every set's name (session) or a line edit (editor), preset with
  0x180a23c10(mgr, "SelectionSet") and selected; check boxes "Remove from other sets" / "Hide set" (statics
  0x1824c97e5 / e6, remembered); &Ok / &Cancel. On Ok: "Create Selection Set"; from the editor a name in use
  becomes 0x180a23c10(mgr, name); 0x180a23710 finds the named set or appends an empty one at the root; Remove →
  0x180a220c0(mgr, 3); 0x180a22370(mgr, set, 2, 0) adds the selection; Hide → 0x180a25a20(set, 0).
- 0x180a23c10 unique name: base + "%i", the lowest index in [0, set count) that no name sscanf's to, else count.
- 0x180ad3990 add/remove: a set without data clones the selection's type on its first add (remove does nothing),
  then ModifyItems (vf 0xf8).
- AddSelectionToSet / RemoveSelectionFromSet (0x180248e80, arg 1 / 0) on the tree's selected sets: "Add to
  selection set" (0x180a22370 mode 2, this set) / "Remove from selection set" (mode 3, with sub-sets). Adding to
  a hideable set none of whose items is visible hides it again afterwards.
- DeleteSelectionSet (Del, 0x180248a10): "Delete selection set"; 0x180a230b0 shows each set (sub-sets first) and
  removes it. DeleteEmptySets (0x180249510 → 0x180a22e40): "Delete Empty Sets", every set with no sub-sets and no
  items (0x180ad4f00), in post-order. RemoveSelectionFromAll (0x1802492d0): 0x180a220c0(mgr, 3), no record.
- SelectHidden (0x180249430): "Select Hidden", 0x180249580: for the tree's object sets 0x180a25520(set, op 1 then
  2, filter 2). DeleteHidden (0x180249490): "Delete Hidden", the same, then the doc's delete (0x180880df0).
- 0x180a25520(mgr, set, op, filter): switch the selection mode to the set's type if needed (0x1808a3620); op 1
  replace, 2 add, 3 remove, 4 toggle; filter 1 visible only (vf 0xa0), 2 hidden only (vf 0xa8); op 1/2 also show
  the set (vf77 (world, 3, 1)).
- ToggleShowAll (0x1802492f0 → 0x180890ee0): doc +0xa5f, views redraw (+0x678); not undoable, not saved.
  ToggleNumericDisplay (0x180249330): the counts columns. RenameSelectionSet (F2, 0x180249270): editItem; the
  commit is "Rename selection set" (0x18007d6ed).
- Tree (CQSelectionSetTreeWidget, refill 0x18024bda0, press vf84 0x18024c3e0): column 0 name, 1 selection icon
  (select_none / select_all / select_partial; a press is "Select set" with op 1, Shift add 2, Ctrl remove 3, both
  4), 2 type icon, 3 visibility icon (vis_none / vis_all / vis_partial, `_locked` while Show All; a press is
  "Toggle selection set visibility": show when no item is visible, else hide; ignored while Show All), 4-6 the
  item, selected and visible counts (0x180ad3ab0 over the set and its sub-sets). Tool bar (0x180247210): Show All,
  New selection set, Remove selected from all sets, Show Count Display ("Display item counts for each set").

**Component items across edits** [D]: a vertex / edge / face set's items are 24-byte rows {mesh, handle, …}. Its writer
0x180912230 first leaves out the rows whose handle is not valid (vf 0x2c8), so a set still holds a deleted face until
then and an undo makes the row valid again; every other row stays on its own component. Port: the store's keys are dense
indices, `stores/editor/component-follow.ts` reads each list again through the handles in the write that changes a mesh's
topology: the component selection, the sets and the quick-hide sets.
The selection's own sets drop invalid rows (vf19 +0x98: vertex / face 0x1800bb570, edge 0x1808a1a30; op 3 of 0x1800bfcf0,
last to first) for all sets (0x1808a1980) at the end of every undo / redo (OnUndoEvent 0x18088a690, kind 1) and in
DeleteNode 0x18088efb0, and for the set a selection mode leaves (vf18 0x1809124c0). An add refuses invalid rows only among
the ones added.

**Quick hide ↔ sets** (for the Hide/unhide work):
- SelectionSetFromQuickHide (Shift+R, 0x18013ecf0 → CMapDoc 0x18088e180): "Create selection set from quick
  hide"; for each quick-hide set: clone (vf 0x28), take its items (vf 0xf8 mode 1), keep those in the edited map
  (vf 0x278(W, 1): drops items whose world is not W, the open prefab's or the doc's; closed, [G21 §4](I_CLOSED_G21_MISC.md)), find-or-create the set named "Quick Hidden %s" with the type's name (vf 0x258: "Objects", "Mesh
  Faces", "Mesh Edges", "Mesh Vertices") via 0x180a23710, add (0x180ad3990 mode 2), hide it (0x180a25a20(set,
  0)); then 0x1808a37c0(mgr, W): with a world it clears nothing, only posts the event, so the quick-hide sets stay
  (corrected 2026-12-11, [G21 §4](I_CLOSED_G21_MISC.md)).
- HideUnselected (Ctrl+Shift+R, 0x18013ec10): "Hide unselected"; 0x180a22d60(mgr, 0) inverts the active
  selection (vf 0x118), makes a set "SelectionSet<n>" (0x180a23c10) of it at the root (0x180a22bb0), inverts back,
  then hides that set (0x180a25a20(set, 0)).

**Tree drag and drop and expanding** (port: `set-moves.ts`, `dropSets` in `selection-set-actions.ts`):
- CQSelectionSetTreeWidget::dropEvent (vf37 0x18024c600) moves the tree's selected sets; the target is the set
  under the cursor (none on empty space). Ctrl (modifier bit 0x04000000): "Copy selection set" (0x180248420 →
  0x180a22a20(mgr, set, target, "_copy")). Shift (0x02000000): "Merge selection set" (0x180248700: 0x180a24da0
  adds each set's items to the target, 0x180ad3990 mode 2, nothing with no target; then every dragged set is
  deleted through 0x180a230b0, which shows its items first). Otherwise, only over a set: indicator AboveItem /
  BelowItem → "Reorder selection sets" (0x180247e70 → 0x180a24e00(set, target, 0 / 1)); OnItem → "Reparent
  selection sets" (0x180248150 → 0x180a251a0(set, target)). Then the event's drop action is cleared.
- 0x180a251a0 reparent: no-op onto itself or its current parent; a null target means the root. A set may only go
  under a parent of the same type and never under itself or its sub-sets (0x180ad4bf0). The type is
  0x180ad45b0: the data's vf 0x250, or for a set without data the static hash of "invalid" (0x1824fc70c, not the
  object type 0x0deaf71a); the root set has no data, so only sets without data can be moved to the top level.
- 0x180a24e00 reorder: under the target's parent (refused when the target is the root or the set itself), with the
  same type check when the parent changes, then placed before / after the target (0x180ad49a0).
- 0x180a22a20 copy: name + "_copy", or 0x180a23c10 on that name when a set has it; a new set with the source's
  items (0x180a22bb0) under the target (the root when none), then each sub-set copied under the new set the same way.
- Expanding: 0x180247780 builds a set's item expanded only when the set is in the editor's list (+0x80); the
  tree's ItemExpanded / ItemCollapsed slots (connected in 0x180247210) add / remove it. Sets start collapsed, and
  the state is not saved in the map.

Port (2026-12-04): object-mode click and box / lasso go through `viewport/selection-root.ts` (the vf94 table of
§2.3 and §R2.7: Meshes keeps point entities, Groups takes the top-most unreferenced group). The CMapDeformer
capture byte +0x4b0 is its IMapEditScope (+0x498) state: vf5 0x1809dbc60 sets it, the next slot (0x1809dbd41)
clears it (20261124), so a deformer stops capturing while its edit scope is open [D].

A set of another type than the selection's ignores an add or remove, also when merging [D] (2026-12-05): 0x180ad3990
calls the data's ModifyItems vf31 (objects 0x180933510, faces 0x18091be60, edges 0x1809140b0, vertices 0x18090d070),
which returns false at once unless the source's vf 0x250 type hash is its own (`modifySet`).
The drop marker [D 2026-12-16]: the tree has no style of its own, so the application style (CQSource2Style over
QWindowsStyle) draws PE_IndicatorItemViewItemDrop as QCommonStyle does, with the viewport painter's initial pen
(QWidget::initPainter: palette Text, 1 px): on a set a box round the hovered cell (left..right + 1, top..bottom + 1),
above / below a line along that cell (QAbstractItemView::dragMoveEvent rects; margin qBound(2, qRound(h / 5.5), 12)).
CQHighlightDropProxyStyle 0x18022c1e0 (white whole-row boxes, no lines) belongs to the Outliner's tree only
(0x18022da10). Port: `selection-sets/drop-indicator.ts`. In the port: set-hidden objects drop out of picking, snapping and select-all as quick-hidden ones do.

### 8.6 The selection's bounds (status bar ' %dw %dl %dh @(...)') [D] (build 20261112, addresses 20261124)

- CQHammerStatusBar 0x1801f4f30: the active selection set's vf 0x158; when the box is valid, size =
  (int)(|max - min| + 0.5) per axis and centre %.0f. CObjectSelectionSet vf 0x158 = 0x1800ccbb0, the cached world
  box +0x60, refreshed by vf44 / vf93 0x1809338a0: per selected node the bounds update 0x18085eb10, then the union
  of each node's **+0x134** (0x180865680).
- **Node bounds 0x18085eb10**: +0x11c/+0x134/+0x14c/+0x164 cleared; vf188 (local; meshes their vertices), vf189;
  each visible child that is no instance target adds +0x11c, and +0x134 when its vf 0x2e0 is true; each helper
  (entity +0x180 / +0x188) gets vf61(+0x11c culling, +0x134 selection, +0x14c local, +0x164); an empty +0x134 becomes
  the origin point (0x18086d9f0). CMapEntity's vf188 / vf189 are `ret` (vtable 0x18175bd00), so an entity's box is
  its helpers'.
- **Helpers** (CMapEntity::CreateHelpers 0x1808991d0): an explicit FGD `size(...)` first adds a CAlignedBoxHelper
  of that box (0x180899130); `required_parent_class` adds an error_indicator; in editor mode 3, when no helper's
  vf 0x160 is true and vf 0x888, the default +-8 CAlignedBoxHelper (0x1807d1a00). [D, 20261124] vf 0x888 is CMapEntity
  vtable 0x18175bd00 slot 273 = 0x180089680 `mov al, 1; ret`, true for every entity, solid ones included. The
  "mode 3" in the guard is `[vf 0x4f8() + 0x680]`, the helper-creation mode `HelperRegistry_Create` gets; it is not
  the class type (the class type is `[+0x550] + 0xc`, 5 = SolidClass, CMapEntity::vf219). So a trigger with
  meshes gets the box too, and its children's boxes are added to it. The origin-point fallback for an empty
  +0x134 comes after the children are added. Port: `helpersBox` / `entityBounds` in helper-bounds.ts.
  The viewport follows the same rule for solid entities: `createsAlignedBox` (helper-bounds.ts) is false for a
  class with no `size` and a vf 0x160-true helper. Scene then marks the entity `boxless`, and NodeObject draws and
  picks no origin box for it; its meshes pick it. Checked in headless Edge on cache_zoo: post_processing_volume
  30932 (the only such class there) picks mesh 30933 at its origin in Meshes mode and the entity in Objects
  mode. Cost: one Set over the nodes per document change, like `unlitMap`.
  Point entities follow it as well: `noOriginBox` holds when CreateHelpers makes no CAlignedBoxHelper and each
  vf 0x160-true helper is one the browser draws and picks (icon sprites, the model family). A drawn box is the
  CAlignedBoxHelper itself: the FGD `size(...)` box (offset, never rotated) or the default ±8. Icon sprites pick
  as CIconHelper's hit test does (HELPERS_LIGHTS.md §2.1). Checked in headless Edge on cache_zoo: 479 of the 483
  point entities have no box. env_player_visibility 30935 picks at its sprite centre and just inside the edge,
  and misses just outside. light_environment has no box either [D]: CLightHelper draws only its scene light and
  picks nothing (its one hit-test entry, a CLightSceneObjectContainer, has an empty vf0), so it picks through its
  editormodel and iconsprites (HELPERS_LIGHTS.md §2.11). Checked on cache_zoo: 30937 picks at its origin.
  env_sky has no box since CSkyboxHelper is drawn (it picks nothing; env_sky picks through its iconsprite,
  SKYBOX.md §1). env_cubemap_fog and env_gradient_fog have no box [D]: CCubemapFogHelper and CGradientFogHelper
  are CBaseHelper with an empty vf2 and a hit test that never hits. They only set the fog render attributes.
  Both entities pick through their iconsprite (HELPERS_LIGHTS.md §2.10).
  Cost: per pick, one square test per sprite (no per-frame work).
- **vf61 by class** (every C*Helper vtable scanned, slots 0x160 / 0x1e8): writers of +0x134 are the model family
  0x1807ef900 (origin + its world box +0xd8 unless `nobounds`), CBaseOrthoVolumeHelper 0x180b681f0 (overlay,
  lodhint: vf70 through the entity transform, zero-thick axes +-0.5), CIconHelper / CErrorIndicatorHelper 0x1807d84e0
  (the origin point), CAlignedBoxHelper 0x1807d23d0 (origin + mins..maxs), orientedwidthheight 0x180192670 and
  sweptplayerhull 0x1802c09c0 (ported 2026-12-24); proxy selection 0x1801a06a0 and tile shape 0x1802c5b30 too, in no class of CS2's FGD. Spheres, lights (a +-4096 culling box only), capsules, lines,
  axes ... write only +0x11c or nothing. vf 0x160 is false for CEditBoxHelper (box_*), spheres, capsules, light cones,
  lines, axes, points, text, frustums, cubemaps, doors, water, external maps, bake / tonemap / fog-controller
  helpers and a few more; true for the rest (models, icons, overlays, lights, particles ...).
- So an iconsprite entity shows `0w 0l 0h`, an entity without helpers 16x16x16, a model its posed box, env_decal
  its decal box.
- Port: `web/src/features/helpers/helper-bounds.ts`, `selection-bounds.ts`, `hooks/use-selection-bounds.ts`;
  StatusBar.tsx. CMapInstance / CMapPrefab: their target's content (vf188 0x18098b750, `instances/instance-bounds.ts`). CMapStaticOverlay 0x1808fc740 (`static-overlays/overlay-box.ts`: the reach of the projection) and CMapNavLink 0x180bcb900 (`nav/nav-link-box.ts`: the link area and its helpers) 2026-12-24; CLODHintHelper's vf70 is CBaseOrthoVolumeHelper's
  0x180b67c40 [D 2026-12-23, `orthoLocalBox`].

### 8.7 The selection bounds: box and dimensions (CSelectionBoundsRenderable) [D] (build 20261112)

Every selection tool embeds a **CSelectionBoundsRenderable** (vtable 0x181e2ed78, constructor 0x1802b9d60): the
object tool's at +0x128, the mesh tools' at +0x260 (CBaseMeshSelectionTool constructor 0x1800b1620). A view
registration (FUN_181420470, the object at +0x248 / +0x380) hands it to every view while it is enabled
(FUN_1814209a0). That happens on activation (vf21), on deactivation (vf23, off) and whenever the answer may change.
The tool's vf59 (slot 0x1d8) gives the answer:
- objects, CBaseSelectionTool::vf59 0x1800cf260 (CToolSelection uses it): ShowSelectionBounds (settings+0x25d),
  and with one object selected, that object's CanScale (node vf137 0x180852790: false when a helper's vf53 is true;
  CEditBoxHelper's is `return 1`, 0x180089680);
- faces, CToolPolyFaceSelection slot 0x1d8 0x180380350: ShowSelectionBounds && ShowSelectionDimensions;
- vertices / edges, 0x1803673c0: tool+0x48c, 0 from the constructor. ToggleShowBounds ('/', 0x180395240 /
  0x180370f80) flips it. The same callback is bound to CmdCb4 (held 0.2 s) and CmdCb6 (release), so a tap flips
  it once and a hold shows the bounds until release. The toggle also checks the panel's "Display Selection
  Bounds [Tap or hold '/' key to toggle]" box (tool+0x4b8 → +400).
A selected smart prop also draws its own box from its vf2 (0x1809bc061), a different one: SMART_PROPS_HAMMER.md §3.6.
The mask at +0x18: the object tool's 2, | 1 with ShowSelectionDimensions (vf21 0x1800cd4f0, into +0x140); the
mesh tools' 7 (vf21 0x1800b1d60, toggles 0x1800b5e20, into +0x278).

Render (vf2 0x1802b9e50; nothing when the set is empty, nor in a view looking through the one selected node):
- The box is the set's box in the document's work plane (+8 is the document, 0x1800cd43e and mesh tool vf9 0x1800b1b70:
  plane +0xda8, matrix +0xdcc; set vf 0x168 there, or the world box vf 0x158 with the default plane), in local transform
  space too, cached until the box or frame changes, and grown by +0x104 / +0x110
  (min −= +0x104, max += +0x110). Both stay 0 [D 2026-12-10]: the constructor 0x1802b9d60 zeroes them, the 6-slot
  vtable 0x181e2ed78 has no setter, and a scan of every instruction in build 20261112 finds no store to +0x104..+0x118
  through a CSelectionBoundsRenderable (the ctor's only callers embed it at CBaseSelectionTool +0x128 (ctor
  0x180339b30) and CBaseMeshSelectionTool +0x260 (ctor 0x1800b1620); no store to tool +0x22c / +0x238 or +0x364 /
  +0x370 in those classes, the CBaseSelectionTool ctor's own +0x364 = 0 being another field). So the box is the
  set's box.
- Bit 1 first (FUN_1814125e0, below), then bit 2 (`pass != 4`): the box's 12 edges through the frame
  (FUN_181412b60) in the Selection colour, render mode 4, or 10 with bit 4 (vf2 0x1802ba0e8..). The render mode
  table 0x181a3e230 (8-byte entries, flags at +4) gives mode 4 0x11 (wire, D_NO_ZTEST) and mode 10 0x91 = 0x11 |
  0x80, the line pattern: PatternType 1, 16 px dashes and 16 px gaps from each edge's first point, over everything
  (BLOCK_TOOL.md §5.1) [D 2026-12-10]. Only the mesh tools' mask (7) has bit 4: their box is dashed, the object
  tool's (2 | 1) solid.
- Bit 1, FUN_1814125e0: in an orthographic view (camera +0x68 == −1), the min corner and the two axes across
  the view direction, taken into the frame (ties to the later axis). Otherwise the nearest of the 8 corners
  (x·4 + y·2 + z) whose point is in the frustum (FUN_180bf9d60; none → 0), and all three axes. Per axis,
  FUN_1814122e0 draws a line from the corner to the box's other side on that axis, mode 4 at 2.0 px
  (0x40000000), colours 0xff8c8cff / 0xff8cff8c / 0xffff8c8c = (255,140,140) / (140,255,140) / (140,140,255).
  In the screen pass, FUN_181415d70 puts its number at the midpoint in the same colour (left edge there, vertically centred:
  BLOCK_TOOL.md §5.2), when the
  midpoint is in the frustum. Under 0.01 there is no number; within 0.01 of an integer it is "%i" (DAT_181ddf47c,
  (int)(len + 0.5)); otherwise "%.2f".

Port: `features/selection-bounds/` (`show-bounds.ts` when and the mask, `MASK_PATTERN` for the mesh tools; the box
and the dimension lines without depth test, the mesh tools' box through `PatternLines` pattern 1 (its material made
once per mount, uniforms set only on a view resize: nothing per frame; the object tool's box one shared
LineBasicMaterial), `bounds-dims.ts` corners / axes / text,
tested, `components/SelectionBounds.tsx`, `components/SelectionBoundsLayer.tsx` mounted in every view by Scene,
`selection-bounds-commands.ts` ToggleShowBounds), the panel checkbox through ToolPanel.

## 9. Not settled

1. (settled 2026-12-11; was [I]) **Command order on LMouse release.** The release loop 0x18130f260 ends the
   released input's active commands in begin order (+0xa8; the CToolSelection descriptor registers Select before
   BoxSelect, so Select begins first). The box still applies because Select is gone before the release: on every mouse
   move 0x18130cc70 asks each active command's OnMouseMove 0x181306560, which returns 1 for a drag move of a command
   with a phase-2 callback; then 0x181312310 deactivates (0x181306db0) every other active held, non-modifier command
   (+0x38: a mouse button in its input, 0x181343be0, or cmd+0x28 & 7; a key's command stays)
   that is not of the drag kind (cmd+0x30 == 1 or no phase-2 callback), last first, logging "Binding removed due to
   active drag" and sending phase 7. Select's cancel (0x1800ceab0) only moves state 1 to 0, so BoxSelect's end sees
   state 2. Port `lib/keybind/drag-drop.ts` (called from BindManager.move), tested; polled commands stay, as
   Hammer's MoveCamera* keep working beside MouseControlCamera3D's drag.
2. **CMapView byte +0xd7**, which gates `CLasso::Begin` in object modes. Its writer was not found.
3. **World layers in Groups mode.** CMapWorldLayer shares the group vf95. Whether layers have
   referrers, which would stop them capturing, was not checked.
4. **Instance flag +0x55f**, used in GetSelectionRoot step 3 and in 0x180894c90.
5. (settled 2026-12-11; was open) **The consumer of tool+0x108**: CBaseSelectionTool::vf29 0x1800ce830 (tool Think).
   While state == 1 (the click held 0.2 s) and Plat_MSTime() > +0x108, with a hot view (view vf 0x18) it steps to the
   next pick candidate, 0x180888910(doc, modifier 1) → 0x1808a3580(sel, −1, op = Shift ? 2 : 1) (at least 2
   candidates), then +0x108 = now + 500. So holding the click cycles through the objects under the cursor every
   500 ms. The 0.2 s held phase is the bind manager's: the CActiveCommand ctor 0x181305ad0 arms +0x3c = now + 0.2
   (state 5) for a command that is not of the drag kind, OnMouseMove 0x181306560 does the same at a drag start, and
   the per-frame CQInputBindManager::vf2 0x181310ddb fires phase 4 ("EXEC-HELD") once the time passes. Port: the held timer is
   `lib/keybind/held-timer.ts` (BindManager.tick, driven per frame from features/commands/bind.ts while armed),
   tested (2026-12-11). Ported 2026-12-11 (Ghidra build 20261112: vf29 0x1800ce830, phase 4 0x1800cea30, phase 6
   0x1800cea70, SelectAtCursor 0x1800ce930): `features/viewport/select-click.ts` (state +0x104, +0x108, the think as
   a frame loop while state is 1, BoxSelect / LassoSelect's state gate of §2.4), wired in `commands/selection-commands.ts`
   (Select = phases 4 / 6 / 7 through `pick-candidates.ts`; SelectNext / SelectPrev); SelectAtCursor reads the cursor
   from `BindManager.cursor` (the last press / move position, standing in for view vf 0x50). A region the gate opens
   on a later move starts at the press point (CLasso::Begin is in phase 0). Tested (`select-click.test.ts`) and checked
   in the app: a held click over three stacked objects selected the front one, then 6 → 15 → 1 → 6. The wiring was
   ported from the decompile; claude/beautiful-merkle-3c7aee was not merged (its other changes conflict with this
   branch in 40 files, among them two different reworks of undo and edit trails).
6. (settled 2026-12-06, see §2.3) SelectNext passes `true` (0x180398c16).
7. The face filtered-contiguous predicate (0x18091feb0) and the face-island adjacency
   (0x180cb62c0). Only their inputs are settled.
8. The edge line width and the vertex marker shape (0x181415910). (The node hover, vf 0x4d0/0x4d8, is settled
   2026-12-21: CToolSelection vf44 / vf23, SMART_PROPS_HAMMER.md §3.5; only smart props draw it.)
9. (settled 2026-12-06, see §2.5 Faces) 0x1809210b0 = the face ring between the last two selected faces.

## Browser port rules

Constants are in `docs/data/selection_rules.json`. "op" is the selection operation of §1.

### R1. Input

1. Selection commands are bindings with phases:
   - drag threshold 5 px;
   - **hold timer 200 ms** from the press, armed only for commands without a drag callback;
   - release fires click (no drag), then end.
2. op = Shift ? (Ctrl ? 4 toggle : 2 add) : (Ctrl ? 3 remove : 1 replace). Re-read the op on every
   modifier change; hover colours follow it.

### R2. Objects, Meshes, Groups: click

1. In object modes LMouse runs Select and BoxSelect together. MoveSelected runs only if
   `moveSelectedEnabled` and the cursor's first hit root is selected; then BoxSelect is disabled.
2. `clickState`: 0 idle, 1 clicked, 2 box, 3 moving.
   - On the 200 ms hold, if `clickState == 0`: `clickState = 1` and select at the current cursor.
   - On release, if `clickState == 0`: select at the release cursor.
   - Then `clickState = 0`. Process box and move ends **before** this reset.
3. **Select at the cursor:**
   1. Clear the pick candidates.
   2. Cast **one** ray through the pixel centre. Use front faces only unless selectBackfacing.
   3. Test the active tool's gizmo or handles first. If they produce any hit, use only those hits.
   4. Otherwise test the selected objects' helpers, then the world tree. Skip hidden and unselectable
      nodes and instance targets.
   5. Remove hits nearer than the near plane. Sort by (priority desc, class asc, distance asc).
4. For each hit: if it is not a map node, `sawNonNode = true`. Otherwise `root =
   selectionRoot(node, mode)`.
   - Skip a null root.
   - Skip a root that is already listed.
   - Otherwise list it and set `sawNonNode = true`.
   - Then drop any listed path whose path-node child is also listed.
5. **Empty list:** if op == 1, `!sawNonNode` and the selection is not empty, clear it (undo "Clear
   Selection"). Otherwise do nothing.
6. **Otherwise:**
   1. Each root is a candidate: its `onActivate` list, or `[root]` when the root is an ancestor.
   2. Apply candidate 0 with op (undo "Select: / Deselect: / Toggle Select: " + name).
   3. Keep the candidates for PgUp/PgDn. Those step ±1 with wrap, use op = Shift ? 2 : 1, and need
      at least 2 candidates.
7. **`selectionRoot(node, mode)`:**
   1. Return null if the node is not selectable.
   2. Walk the ancestors from the top down. Return the first one that captures:
      - a group, world layer or tile, when mode == Groups and it is not an instance target;
      - a solidclass entity, when mode != Meshes;
      - any other entity, path, cable or navlink, when mode == Groups;
      - a deformer, when its "+0x4b0" flag is clear;
      - a lattice deformer, never for its control points.
   3. Otherwise return null if the node is a group, else the node.
8. **Applying op to an object set:**
   - op 1 clears, then appends;
   - op 2 appends new items, and a single already-selected item moves to the front;
   - op 3 removes (one item: swap with last);
   - op 4 XORs;
   - op 5 is replace unless all items are already selected.

### R3. Objects: box and lasso

1. LMouse drag (once past 5 px, before the 200 ms hold fires) is a **rectangle**. MMouse drag is a
   **free-hand** lasso. Both work in 2D and 3D. Space translates the polygon while held.
2. Points are integer pixels clamped to [1, size − 2]. The box is 4 corners. Free-hand appends
   distinct points.
3. On release: need at least 3 points and a non-empty bbox. The bbox is padded by 2 px.
4. Walk the active world post-order. Test a node only if all of these hold:
   - it is visible;
   - it is not the world;
   - it is not an instance target;
   - `canLassoSelect` is true;
   - it is in the active world and inside the edit context.
5. **Accept** a node if its world AABB is fully inside the lasso. If it only touches, the geometry
   decides: with `intersecting`, any part inside; else all inside (mesh vertices, model, children,
   oriented bounds).
6. Map each accepted node to `selectionRoot(node, mode)`.
7. If nothing is accepted and op != 1, do nothing. Otherwise apply op (undo `Box Select %d
   Objects`). **There is no occlusion test for objects.**
8. Esc: cancel an active lasso. Else, unless moving, clear the active set.

### R4. Objects: double-click and hover

1. **Double-click:** ray with tool hit-testables skipped. `root = selectionRoot(node, mode == Groups
   ? Objects : mode)`.
   - Workplane marker: align the workplane.
   - Saved camera: go to it.
   - Mesh: nothing.
   - Otherwise open the object properties, or the node's sub-editor.
   - A multi-item onActivate list is selected with op instead.
2. **Hover:** the first hit node gets hover state with the live op. Track whether the first hit's
   root is selected, which gates MoveSelected.

### R5. Components: picking

1. **Pick face:**
   - Rays: the centre, then a cross at ±1..±(r−1) px.
   - Per mesh, take only the first ray that hits it.
   - All meshes are eligible: visible, selectable, not instance targets, not under an active
     deformer.
   - The cull mode follows the filter: 0 both sides, 2 front only.
   - Result: the nearest hit face, its hit point H and its distance d0.
2. **Face tool:** r = 1. The face is the hit.
3. **Edge tool:** r = 8.
   1. Over the hit face's edges, find the closest 3D point to H on each edge. The winner has the
      smallest screen distance to proj(H) and that distance must be **< 8 px**.
   2. If none: over every face hit by the r = 8 rays (each face's nearest hit), consider only faces
      closer than d0. Use the same test with **< 9 px**, nearest face distance first.
   3. With filter 2 (front only), also consider the **open edges** of back-facing faces hit by the
      rays (< 9 px), when they are nearer than the current best.
4. **Vertex tool:** r = 8.
   1. Over the hit face's vertices, the winner has the smallest `|proj(v) − proj(H)|` and it must be
      **< 9 px**. Fall back as for edges.
   2. Then, among **all currently selected vertices**, the winner has the smallest screen distance to
      the cursor and it must be ≤ d + 1, where d is the picked vertex's cursor distance, or 8. It
      **overrides** the step 1 result. No occlusion.
5. The pick filter is (2D view ? 0 : selectBackfacing ? 0 : 2) for hover. For clicks it is
   selectBackfacing ? 0 : 2, in **all** views.

### R6. Components: click, paint, box and lasso

1. **LMouse press:** update the hover.
   - **3D view:** select now (op), and mark painting.
   - **2D view:** start a rectangle lasso.
2. **Drag:**
   - **3D view:** for each move, select the component under the cursor with op (replace counts as
     add while dragging).
   - **2D view:** grow the rectangle.
3. **Release:**
   - 2D with an empty rectangle: click-select at the press point.
   - Otherwise rectangle-select.
4. **MMouse:** a free-hand lasso in any view (undo "Lasso select components").
5. **Click-select:**
   - op 1 clears the set, then adds the hit if any (an empty click clears);
   - op 2, 3 and 4 change only the hit;
   - nothing hit and op ≠ 1: no change.
6. **Rectangle and lasso:**
   - `occlude = 3D && !selectThrough`.
   - `cullBack = occlude && !selectBackfacing`.
   - Candidate meshes are all visible meshes whose bounds touch the lasso.
   - With occlude, build a depth buffer of those meshes and of the models over the padded lasso rect (§3.5).
   - Port: `viewport/component-region.ts`, `mesh-region.ts`, `region-occluders.ts`, `lib/lasso/lasso-depth.ts`,
     `lasso-scan.ts`, `lasso-camera.ts`. A model whose LODs are not loaded yet is waited for before the op applies.
7. The per-component tests:
   - **Vertex:** not hidden; the projected point (moved 1 unit toward the camera) is inside; with
     occlude, visible within the 5-tap/3×3 tolerance and 1e-5 depth slack; with cullBack, at least one
     incident face faces the camera.
   - **Edge:** clip the segment to the lasso rect. Fully inside requires every scanline span inside
     the polygon. Intersecting accepts any overlap; keep the §3.5 quirk. With cullBack, one of its
     faces faces the camera.
   - **Face:** triangulate and clip. Fully inside requires every surviving scanline to be inside
     (triangles clipped away are ignored). Intersecting accepts any visible overlap. With cullBack,
     the face faces the camera.
   - Apply op. An op 1 box over nothing clears.

### R7. Components: double-click

1. **Faces:**
   - op 2 with floodFill on: BFS from the clicked face over adjacent faces, never entering faces
     that are already selected; add the result.
   - Otherwise take the face's whole connected island and merge with op.
   - Alt+double-click filters the growth by material, UV island and normal (≤ 15°), then merges
     with op.
2. **Vertices:** a front-only face pick, then every vertex connected to that face's first vertex,
   merged with op.
3. **Edges:** if any edge is selected, add the edge under the cursor, then select its loop with op.

### R8. Mode switching

1. On the mode key, the convert kind is Alt → 1, else Ctrl → 3, else Shift → 2, else 0. Run in order:
   1. `newSet.convertFrom(oldSet, kind)`;
   2. `oldSet.deactivate()`. **Object sets clear on deactivate**; component sets only prune stale
      items;
   3. set the mode;
   4. `newSet.activate()`;
   5. switch the tool via {0,0,0,3,2,1,22,25}.
2. Conversions follow the §5 table exactly:
   - Groups never converts.
   - Objects and Meshes **always** rebuild from the previous set: component meshes → roots; objects
     → roots of the objects and their descendants. An empty source gives an empty selection.
   - Component targets convert only for kinds 1 and 2, plus kind 3 for faces → edges and faces →
     vertices. Otherwise they show their own previous selection.

### R9. Drawing

1. Selected vertices: 6 px markers in `Selection` (255,255,0). The hovered vertex is the same size
   in `SelectionAdd` (64,255,64), or `SelectionRemove` (64,64,255) while op is 3.
2. Selected edges: lines in `Selection`. The hovered edge: SelectionAdd or SelectionRemove.
3. Selected faces: tint in `SelectionOverlay` (255,183,45) at alpha 0.18. The hovered face:
   SelectionAdd or SelectionRemove at alpha 64/255.
4. The lasso outline follows op: 1 or 4 Selection, 2 SelectionAdd, 3 SelectionRemove.
5. Draw a component overlay only for meshes that have selected components and for the hovered mesh.
