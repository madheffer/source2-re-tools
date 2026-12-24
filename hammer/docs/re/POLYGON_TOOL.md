# Polygon Tool (CToolPolygon, tool 26) — hammer.dll 20261112

Tags: **[D]** read in a decompile, **[I]** inferred. Addresses are build 20261112 (Ghidra "/hammer.dll"); every
function below has the same address in 20261124 (map_hammer.json). Source file `src/tools/hammer/toolpolygon.cpp`.
Browser code: `web/src/features/polygon/`. Names: `tools/re/names/manual_polygon.json`.

The tool draws one planar polygon point by point and turns it into a one-face CMapMesh.

## 1. Class, vtable, commands [D]

- Vtable 0x181e3d448 (59 slots; 0x181e3d468 in 20261124), secondary IToolRenderCallbacks 0x181e3d3c8 and
  IHitTestable 0x181e3d400. Built in CreateTools 0x180337900.
- **Overrides**: vf0 dtor 0x18038d5c0, vf5 descriptor 0x18038cb60, vf29 OnFrame 0x18038da50, vf34
  FinishCurrentOperation 0x18038da40, render (IToolRenderCallbacks vf2) 0x18038d790. Nothing else: no Init,
  Activate, Deactivate, EndCurrentOperation, status text, cursor (default arrow) or Tool Properties panel (UI.md:
  the dock shows an empty widget). vf54 is the CBaseTool body 0x1800cf930 = `SnappingEnabled` (S+0x68 via
  0x1806b4dc0), **no ToggleSnapping modifier**.
- So the pending polygon **survives tool switches**: switching away and back shows it again (only the active tool
  renders and thinks).
- Bindings (hammer_key_bindings.txt, context ToolPolygon): AddPoint = LMouse; Finish = Enter, NumEnter;
  Apply = LMouseDoubleClick, Space; Cancel = Esc. No default key activates the tool (HammerEditorSession/ToolPolygon
  has no binding; the tool palette's Polygon Tool button does).
- Commands: AddPoint 0x18038da70; Finish / Apply 0x18038de50(this, 1 / 0); Cancel 0x18038e170.
  vf34 = 0x18038de50(this, 0).

## 2. State [D]

`tool+0xf0` session. **CUndoablePolygonData** is embedded at tool+0xf8 (vtable 0x181e3d658, IUndoable, 12 slots):

| tool+ | data+ | field |
|---|---|---|
| 0x100 | 0x08 | point count (CUtlVector<Vector>, data +0x108) |
| 0x118 | 0x20 | the point count the triangles were made for |
| 0x120 | 0x28 | triangle index count (CUtlVector<int>, data +0x128) |
| 0x138 | 0x40 | flipped (the polygon is wound against the work-plane normal) |
| 0x140 | 0x48 | owner tool |
| 0x148 | — | **auto work plane** flag (not undoable) |

- vf0 0x18038e7a0 clone, vf1 0x18038e840 copy (points, +0x20, indices, flipped, then the owner's vf47
  Invalidate), vf2 0x18038e950 delete.
- Every undo record the tool writes marks this element (CUndoManager_MarkElement(…, tool+0xf8, 1)), so undo and redo
  restore the pending polygon. The auto work plane flag and the work plane are not part of it.

## 3. The point under the cursor: 0x18038e270(tool, view, out, bPreview) [D]

```
cursor = view vf 0x50 (the bind manager's one mouse position, +0x120, mapped into the view)
hit = false
if count == 0:
    n = view vf 0x70 PickObjectAtPoint(cursor, &res, flags 0, rays 1, extra 0)   // first hit
    if n > 0:
        hit = true; base = res.position (+0x18)
        if !bPreview and view is 3D (+0x84 > 2):
            (f, l, u) = 0x1801707e0(view, X, Y, N of the work plane, bAdjust 1)
            SetWorkPlane(doc, FromOriginAxes(base, -l, u), 0, 0, 0); tool+0x148 = 1
else base = points[0]
plane = the current work plane (doc+0xe4c normal, +0xe58 dist)          // read after the SetWorkPlane above
if view is 2D:
    (f, l, u) = 0x1801707e0(view, X, Y, N, 1); plane = (normalize(-f), dot(base, that))
if hit: point = base
else:
    (a, b) = view vf 0x40 (the view segment, near to far)
    f0 = n·a − d, f1 = n·b − d
    |f0 − f1| >= 0.001: t = −f0 / (f1 − f0); t in [0, 1] → point = lerp(a, b, t); else FAIL
    else |f0| >= 0.001 → FAIL; else point = a
    FAIL: 3D → return false; 2D → point = view vf 0x58 (the near-plane point under the cursor)
if vf54 (SnappingEnabled): 0x1800cfaf0(tool, 0, &point, &plane)
return true
```

- **0x1800cfaf0** is the plane snap CLIPPER.md §4 describes. The tool's snap helper (tool+0x98) is never enabled by
  this tool (no Activate override), so `CToolSnapHelper::Snap` does not vertex-snap; the grid half runs:
  0x1808afd30 with the plane's d rounded to 0.01, the grid size and the current work plane, grid snapping (snap flags
  & 2) choosing grid lines or a plain projection onto the plane.
- **PickObjectAtPoint** (CMapView vf 0x70 = 0x18016fc20) returns PickObjectsAtPoint's (vf 0x68 0x18016f600) first
  hit; flags 0 (no 0x800: selected nodes are hit too), one pick ray.
- **0x1801707e0 CMapView::GetWorkPlaneAxesForView(view, f, l, u, X, Y, N, bAdjust)**, camera vectors from
  0x1814223c0 forward, 0x1814223d0 left, 0x181422400 up (normalized −row2, −row0, row1 of the view matrix),
  snap(v) = 0x180170be0 = the signed plane axis nearest v (nudge-axes.ts `snapAxis`):
  ```
  u = snap(up); l = snap(left)
  if |u·l| <= 0.1: f = l × u
  else: f = snap(forward); l = u × f
  if bAdjust and view is 3D:
      c = dot(camForward, N)
      if |c| > hammer_rotate_up_dot (ConVar, default 0.2, 0x18004b1d0):
          c < 0 and f != −N (exact): f, u = −u, f
          c > 0 and f != N (exact): f, u = u, −f        (only when the first case did not run)
      if dot(camUp, u) < 0: u = −u
  ```
  So in a 3D view the auto plane goes through the hit with the work plane's axis nearest the camera's view
  direction as its normal, and once the camera looks at the work plane steeper than ~11.5° (|c| > 0.2) it is the
  work plane's own orientation. The hit normal is not used.

## 4. AddPoint 0x18038da70 [D]

1. The view: the first of the session's views whose vf 0x18 (`+0x80 != 0`) is true; none → nothing.
2. 0x18038e270(view, &p, 0); false → nothing (no undo record).
3. Undo "Start New Polygon" (count 0) or "Add Point To Polygon"; mark the polygon data; append p.
4. With more than 2 points:
   - `N` = Newell normal of all points (0x180bfb320), `W` = the current work-plane normal;
     `flipped = W·N < 0`, when flipped N = −N;
   - indices = 0x180d25020(points, N, capacity (count − 2)·3); none → again with −N; none again → **return**
     (the point stays, the triangles and +0x118 keep the previous polygon's);
   - when flipped, the whole flat index list is reversed;
   - +0x138 = flipped, indices stored, +0x118 = count.

## 5. Apply / Finish 0x18038de50(tool, bFinish) [D]

Only when the index count (+0x120) is non-zero; otherwise nothing at all (Finish does not even leave the tool):

1. Undo "Create Polygon"; mark the polygon data.
2. `CMapMesh_Create(root file id 0x180885d20(doc), 0, toolpolygon.cpp, 0xcd)`.
3. One polygon from 0x18038e980: the first +0x118 points, **reversed when flipped** (so the face always faces the
   work-plane normal side when the triangulation succeeded with it).
4. `CMapMesh::InitializeFromPolygonGroup(mesh, polys, active material (g_pHammerApp+0x290 vf0), alignMode 2, 0)`
   (MESH.md §5: CreateFace, weld 0.001, texture init with **face alignment, fixed 2**, not the Texture Alignment
   setting; pivot = face bounds centre). Always a CMapMesh: no overlay-material branch.
5. 0x1808794d0(doc, mesh, 0) adds it to the world; UndoMarkNewElement(mesh+200). **The selection is untouched.**
6. Clear: +0x118 = +0x100 = +0x120 = 0, flipped = 0; if +0x148: `SetWorkPlane(doc, default plane doc+0xe5c)`
   and +0x148 = 0 (the **default** plane, not the one before); Invalidate.
7. Finish only: tool manager +0x68 == −1 → ActivateSelectionTool (SetActiveTool(modeTable[selection mode], 0, 0, 1));
   else SetActiveTool(+0x68, +0x6c, 0, 1).

## 6. Cancel 0x18038e170 [D]

- No point and no auto work plane: SetActiveTool(g_SelectionModeToToolId[the selection set's mode], 0, 0, 1).
- Else: clear as §5.6 (no undo record), the default work plane back when +0x148.

## 7. Render 0x18038d790 and OnFrame [D]

- OnFrame (vf29): with points, Invalidate every frame (each view redraws the rubber band).
- Render, every view, pass 5 only (`ctx+0x40 == 5`); the view is `dynamic_cast<CMapView>(ctx+0x30)`:
  1. `hover = 0x18038e270(view, &q, bPreview 1)` (no work plane change in preview);
  2. with triangles: SetColor 0x80ffffff, render mode **0x13** (flags 0x02: translucent fill, depth tested, no depth
     write, back faces culled), each triangle (0x18141b2f0) with the work-plane normal and colour (255,255,255,128);
  3. SetColor 0xffffffff, render mode **4** (flags 0x11: wire, no depth test): the points as an **open** polyline
     (0x1814170f0(ctx, count, points, normal 0, closed 0)); with `hover` and points, the line last point → q
     (0x181415c20); pop.
  4. The snap helper's own drawing (0x18090b430) — idle, the helper is never enabled.
- [D, 2026-12-10] Views other than the one under the cursor compute q from the same global cursor, mapped into
  their own coordinates. 0x18038e270 calls the view's vf 0x50 = CMapView vf10 0x1801797e0. That reads the bind
  manager's single cursor (0x181306530 → 0x18130ec90: the ints at +0x120 / +0x124) and maps it through
  view+0x60 vf 0x28 → 0x18130ecc0. 0x18130ecc0 finds the widget registered for the view and calls
  `QWidget::mapFromGlobal(bindMgr+0x120)` (0x18130eda3). The point is not clipped: `QRect::contains` only fills
  the optional out flag. The port already matched: PolygonOverlay passes the one client-space cursor to every
  view's `polygonPoint`, and each view traces it in its own rect. Nothing changed, so there is no perf cost.

## 8. Port notes

- `features/polygon/polygon-pick.ts` §3, `features/workplane/view-axes.ts` 0x1801707e0, `lib/mesh/polygon-fill.ts`
  §4's triangulation, `polygon-tool.ts` §4–6 with the undo aux (CUndoablePolygonData), `PolygonOverlay.tsx` §7.
- [D 2026-12-11] vf34's only caller is CMapDocSession vf3 0x180163590 (IMapDocSession slot 3: doc session +0xce0 →
  CToolManager +0x120 → active tool → `jmp [rax+0x110]`), called only from 0x180887990 (doc+0x78 vf3, then clear
  selection 0x1808a2f10), called only by the edit scope stack apply 0x180931ee0 when the new stack drops entries
  (pop 0x180931b90, clear 0x1809319f0, set path 0x180932710, CEditScopeStack vf1 0x180932950 undo / redo), before
  the dropped entries' vf6. So leaving an instance / prefab edit applies the pending polygon. Port:
  `tools/finish-operation.ts` (registered by polygon, mirror and texture projection), called by
  `instances/active-instance.ts` deactivateInstance and `instances/prefab-edit.ts` exitPrefab; test
  `polygon-tool.test.ts` "vf34 FinishCurrentOperation". Cost: the dispatch is < 0.01 ms (30 runs, cache_zoo). (was [I]:
  vf34 had no caller in the port.)
- [D 2026-12-11] The undo / redo path: CEditScopeStack is an IUndoable (vtable 0x181767120); its vf1 CopyFrom
  0x180932950 → 0x180931ee0(saved stack), so Undo / Redo (CmdCb6_UndoRedo 0x18013eec0 → DoUndoRedo 0x1808922d0 →
  PopAndApply 0x18152bcb0) that restores a stack without an entry the current one has runs vf34 inside the restore;
  PopAndApply holds +0x8c = 1, so IsRecording 0x18152ab40 is false and the tool's edit takes no record. Port:
  `edit/undo-redo.ts` (scopeDrops, the finish with history off, carryUnrecorded), test `undo-redo.test.ts`. All 11
  vf34 overrides are registered now (`tools/finish-operation.ts`). (was stand-in: the port's undo / redo did not call
  it; 8 of the 11 overrides were not registered.)
