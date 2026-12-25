# Selection input: TranslateLasso, AddToSelection, Constrain, AlternateManipulation, HideElement / Variations

Bindings come from `bindings.json` (build 20261124). Decompiles were read in Ghidra/ReVa (build 20261112). Both builds'
addresses are listed, mapped with `tools/re/fnmap.py` (all fn-same). Names: `tools/re/names/manual_selection_input.json`
(1112 addresses). Markers: [D] decompiled and ported, [I] inferred, [O] open.

Count: [I] 0, [O] 0 (§3 Constrain wired 2026-12-11). HideElement / NextVariation / PreviousVariation (§5) are
ported 2026-12-22 (`features/smart-props/configuration-commands.ts`).

## 1. TranslateLasso (Space held during a lasso) [D]

| what | 20261124 | 20261112 |
| --- | --- | --- |
| ToolSelection / ToolPhysics press (slot 0x40) | 0x1800cee50 | 0x1800cee50 |
| ToolSelection / ToolPhysics release (slot 0x1c0) | 0x1800cef00 | 0x1800cef00 |
| ToolSelection BoxSelect / LassoSelect drag tick | 0x1800ceba0 | 0x1800ceba0 |
| CToolSelection::GetBindFlags | 0x1803a0150 | 0x1803a0150 |
| mesh tools press / release | 0x1800b48c0 / 0x1800b4970 | same |
| mesh LassoSelect press / drag tick | 0x1800b4500 / 0x1800b45d0 | same |
| CBaseMeshSelectionTool::GetBindFlags | 0x1800b2390 | 0x1800b2390 |
| CLasso::Begin / AddPoint / Translate / End / Draw | 0x181427960 / 0x181429190 / 0x181429150 / 0x1814256f0 / 0x1814269f0 | +0x10 each |
| CLasso::IsActive | 0x181425e50 | 0x181425e60 |

- Press: the tool takes the first view of the document (tool+0xf0 → +0x130 list) whose vf 0x18 is true. It sets
  flag = 1 and keeps the cursor (view vf 0x50): the objects tool at +0x360/+0x364, the mesh tools at +0x3e8/+0x3ec.
  Release clears both.
- Drag tick (objects: only once the box state +0x104 is 2): if the lasso is active and the flag is set, then
  delta = cursor − kept, kept = cursor, `CLasso::Translate(delta)`; otherwise `AddPoint(cursor)`. Then the view
  redraws.
- Gating: ToolSelection / ToolPhysics need bind flag 0x20 (state == 2: a drag has moved). Mesh tools need flag 2
  (lasso mode word at tool+0x168 ≠ 0). Without the flag, Space falls to HammerEditorSession CycleSelectionModes.
- CLasso:
  - Begin keeps trunc(cursor), unclamped.
  - AddPoint clamps to [1, size − 2]. Box mode writes 4 corners from p0. Free-hand mode skips a repeated point and
    collapses runs along one row: when the last two points and the new one share y, the new point replaces the last.
  - Translate adds (int)delta to every point, unclamped.
  - End drops a closing duplicate on the first row, rotates a first-row run, and needs ≥ 3 points. The bbox grows by
    2 and is clamped to the view.

## 2. AddToSelection (Ctrl+Up, vertex / edge / face tools) [D]

| what | 20261124 | 20261112 |
| --- | --- | --- |
| CBaseMeshSelectionTool handler (press slot 0x40 arg 1, repeat slot 0x100 arg 0) | 0x1800b4d20 | same |
| selection data count == 0 (vf 0xd8) | 0x1800ba420 | same |
| CPolyVertexSelectionSet::vf40 | 0x18090c490 | 0x18090c4a0 |
| CPolyEdgeSelectionSet::vf40 | 0x180913c00 | 0x180913c10 |
| CPolyFaceSelectionSet::vf40 | 0x18091ba60 | 0x18091ba70 |
| face strip walk | 0x18091de70 | 0x18091de80 |
| FindEdgeRing (wrapper / core) | 0x180cb3de0 / 0x180cb2f30 | 0x180cb3df0 / 0x180cb2f40 |
| face shared by two edges | 0x180cb40e0 | 0x180cb40f0 |
| vertex shared by two edges | 0x180cbdc30 | 0x180cbdc40 |
| face valid and visible (face, 3, 1) | 0x1808dfab0 | 0x1808dfac0 |
| select add (mode 2) | 0x1803766b0 / 0x1800bfcf0 | same |

- An empty selection does nothing. The press records undo "Extend selection" with the merge key
  "CBaseMeshSelectionTool:extend selection" (the chain RemoveFromSelection uses). A key repeat records nothing.
- vf40 needs ≥ 2 selected, with the last two (P second last, L last) on one mesh. It finds a sequence through P that
  holds L:
  - Edges: FindEdgeRing(P). It is closed when EdgeAcross(shared face, ring[0]) == ring[n−1]. If L is not on the ring,
    FindEdgeLoops([P]) is used instead, closed when its first and last edges share a vertex.
  - Faces: the strip across each edge of P, in face order; the first strip that holds L.
  - Vertices: the vertex path of FindEdgeLoops([edge]) for each edge round P; the first path that holds L.
- Next index: in an open sequence 2·iL − iP; in a closed one, iL > n/2 ? 2·iL − n : 2·iL mod n. The element is added
  only when the index is inside [0, n). A face must also be visible.
- FindEdgeRing core: walk A from h, stepping to twin(across(cur)), until it is back at h. `across` takes n/2 `next`
  steps in an even face of ≥ 3 corners. If A is not closed (or has < 2 halves), walk B from twin(h). The output is B
  reversed, then A, each as its full edge.

## 3. Constrain (Alt, vertex / edge / face tools) [D]

| what | 20261124 | 20261112 |
| --- | --- | --- |
| gizmo listener vf1 (drag tick) | 0x1800b3480 | same |
| slide records build | 0x1800b2ba0 | same |
| records empty | 0x1808df900 | 0x1808df910 |
| vertex / edge slide builders | 0x1808ddb20 / 0x1808dd310 | 0x1808ddb30 / 0x1808dd320 |
| vertex's neighbours (out half-edge ring) | 0x1808b2130 | 0x1808b2140 |
| TransformPositions with slide map (vertex / edge / face sets) | 0x18090d330 / 0x180914110 / 0x18091c2a8 | 0x18090d340 / 0x180914120 / 0x18091c2b8 |
| per-mesh record lookup | 0x1808dc3c0 | 0x1808dc3d0 |
| CHammerPolyMesh::TransformPositions | 0x1808e97f0 | 0x1808e9800 |
| records cleared at the drag end (listener vf2 0x1800b3640) | 0x1808bec70 | 0x1808bec80 |

- Every tick, before the update 0x1800b2630: the tool's modifier-2 command (Extrude / TransformExtrude, Shift) not
  held; its modifier-5 command (Constrain, Alt) held; the records (tool +0x3f8) empty (0x1808df910: mesh count and
  record count 0); 0x1800b2ba0 builds them. Then UndoRecordStateWithDesc "Constrain %s" (%s the component type name,
  set vf 0x240) on the selection manager. With Shift held the tick only ORs 0x80 (extrude). The records live until the
  drag end. Alt pressed mid-drag constrains from that tick on.
- 0x1800b2ba0 by the set's type (vf 0x2a8): 3 vertices → the vertex builder over each mesh's selected vertices;
  4 edges → the edge builder over each mesh's selected edges; 5 faces → each mesh's faces' vertices (0x180cbef90)
  through the vertex builder; other types build nothing and return 0 (no record).
- Vertex builder 0x1808ddb30: per vertex, origin = its position (0x180ccb060 with the position attribute), targets
  = 0x1808b2140: the heads of its outgoing half-edges from its out half-edge, h = next(twin(h)) (every neighbour,
  selected or not); the record is stored under the murmur3 fmix32 of the vertex handle.
- Edge builder 0x1808dd320: the edges' vertices (GetVerticesOfEdges); per vertex, its edges (0x180323770) that are
  not in the selected list, each giving its other vertex (0x180ccb3d0) as a target.
- Apply (the poly sets' vf61 → 0x1809a8440 → TransformPositions with the mesh's record set, 0x1808dc3d0; a mesh
  with no record set gets null): per vertex p' = M·p; with a map, a vertex without a record is not written; else
  the target whose unit direction from origin has the largest dot with normalize(p' − origin) (from −2, strictly
  larger); dot > 0: origin + (p' − origin)·u / (u·u) · u, or the target itself when that is longer than
  target − origin; dot ≤ 0: not written.
- Port: `web/src/lib/mesh/vertex-slide.ts` (+ test: builders and apply), `web/src/features/viewport/comp-constrain.ts`
  (the tick check, the record, the per-vertex place), hooked into `gizmo-target.ts` compTarget (each tick calls the
  check first; the vertex map of translate and of the matrix ticks goes through `place`). The "Constrain %s" record
  opens its own undo group: the edits after it join it, so one undo steps back to the constrain point, a second to
  the drag start. Port note: the port recomputes each tick from the drag's base positions (absolute), so a vertex
  that is not written keeps the previous tick's position.

## 4. AlternateManipulation (Alt, GizmoManipulator) [D]

| what | 20261124 | 20261112 |
| --- | --- | --- |
| callback (press and release) | 0x18011ec30 | same |
| CGizmo set +0x16 | 0x1806b6e30 | 0x1806b6e40 |
| accessor (only reader) | 0x1806b6990 | 0x1806b69a0 |

- On press and release, +0x16 = IsModifierActive(3), and the helper re-sends its transform mid-drag. The only reader
  is the CPathTangentHelper drag (0x18019cb8c). Ported as `gizmoLock.alternate`. It has no consumer until path
  tangent helpers are ported.

## 5. HideElement (Alt+H), NextVariation (Alt+F), PreviousVariation (Alt+V) (ToolSelection): ported, SMART_PROPS_HAMMER.md §5.2

- 0x1803a5dc0 (both builds) is called with 5 / 3 / 4. It keeps the selected nodes whose smart prop flags (vf 0x598)
  carry the mask bit (table 0x181763ab0: 16 / 8 / 8) and records undo "Change Configuration". Then
  CMapSmartProp::vf180 (1124 0x1809bd5f0, 1112 0x1809bd600) runs the choice op (hide / next / previous) on the choices
  at +0x758 / +0x790 (0x1809c4be0) and re-evaluates the prop.
- Ported 2026-12-22 with Randomize / Reevaluate / ResetConfiguration: `features/smart-props/configuration-commands.ts`
  (SMART_PROPS_HAMMER.md §5.2).

## 6. Port map

| Hammer | browser |
| --- | --- |
| CLasso | `web/src/lib/lasso/lasso.ts` (+ test) |
| tool lasso state, view, cursor | `web/src/features/viewport/region-lasso.ts` (outside the store) |
| TranslateLasso binds, bind flags 0x20 / 2 | `web/src/features/viewport/commands/lasso-commands.ts`; the mesh flag joins `workplane/pivot-commands.ts` |
| BoxSelect / LassoSelect phases | `web/src/features/viewport/commands/selection-commands.ts` regionPhases |
| CLasso::Draw | `web/src/features/viewport/components/RegionOverlay.tsx` (SVG path, useSyncExternalStore; SELECTION.md §6) |
| set vf40, FindEdgeRing, strip walk | `web/src/lib/mesh/extend-selection.ts` (+ test); FindEdgeLoops in `lib/mesh/edge-loops-find.ts` |
| AddToSelection handler | `web/src/features/mesh/add-to-selection.ts`, `add-to-selection-commands.ts` |
| AlternateManipulation | `features/viewport/gizmo-shift.ts` gizmoLock.alternate, `commands/gizmo-commands.ts` |
| Constrain (slide records, apply, tick check) | `web/src/lib/mesh/vertex-slide.ts`, `web/src/features/viewport/comp-constrain.ts`, hooked in `gizmo-target.ts` compTarget |

The store's `marquee` field (selection-slice) is no longer written. It is left in place for the sessions work item
to remove.

## 7. Cost

| op | cost | measured (cache_zoo, headless Edge, Top view) |
| --- | --- | --- |
| lasso drag tick | O(1) for box and free-hand append; O(points) while translating; no store write, no allocation | 65 ticks: p50 2.9 ms, p95 3.5 ms, max 3.8 ms op to frame |
| lasso end | O(points) + the region pick | unchanged |
| AddToSelection | O(rings / loops / strips through P) + topology (cached); one store write | one key press, not a per-tick op |
