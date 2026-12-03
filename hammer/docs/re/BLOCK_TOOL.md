# Block Tool (CToolBlock, tool 5)

Reversed from hammer.dll **20261112** (the Ghidra / ReVa build). The addresses below are for that build. The
generator addresses in MESH.md §5 are for 20261124. Tags: [D] decompiled and ported as read; [I] inferred, with
the reason given.

Port: `web/src/features/block/` and `web/src/lib/mesh/stock-solids.ts`, `stock-mesh.ts`. Tests sit next to the
code.

## 1. State [D]

`CToolBlock` (toolblock.cpp, vtable 0x181e32c30 at +0x10 for the render callbacks). Fields used:

| offset | meaning |
|---|---|
| +0x95 | vf17 "no block": set by vf18, cleared on release |
| +0x1c8 | preview node (not in the document) |
| +0x1cc | the work plane when the drag began |
| +0x280 / +0x28c | drag start / current point, drag-plane local |
| +0x298 | dragging |
| +0x299 | the press was in a 2D view |
| +0x29a | quad, kept equal to combo index == 0 by UpdateTool |
| +0x2d0 | CToolBlockState (undo element) |
| +0x2e0 / +0x2ec | box min / max, drag-plane local. Reset (0x18086d860) = +FLT_MAX / −FLT_MAX; valid = 0x18086d820 |
| +0x2f8 | the AlignToSurface modifier at the press |
| +0x2fc | the drag plane |
| +0x320 | the drag plane's to-world matrix |

CToolBlockState vf1 0x1802d6d00 (undo / redo restore):
1. Copy the box, the align flag and the drag plane back.
2. Rebuild the preview.
3. Gizmo on and set up over a valid box, else off.
4. `SetWorkPlane(align ? drag plane : +0x1cc)`.
5. Redraw and update the status text.

## 2. Flow [D]

Bindings (ToolBlock):

| command | key |
|---|---|
| DragBlock | LMouse, capture flag 1 |
| Finish | Enter, NumEnter |
| Apply | Space |
| CancelCreate | Esc |
| ToggleSnapping | Ctrl (modifier) |
| AlignToSurface | Shift (modifier) |

The tool key is HammerEditorSession/ToolBlock, Shift+B.

- **Press 0x1802d3d30** (active view):
  1. Undo "Drag block" (marks CToolBlockState).
  2. A valid pending box is created without its own record (0x1802d49b0(…, 0)).
  3. The selection is cleared (0x1808a0a50).
  4. Only while no preview is alive: align = AlignToSurface; the drag plane 0x1802d3870 is written to +0x2fc, whether
     or not there is a point.
  5. With a point:
     - +0x1cc = the work plane;
     - with align, SetWorkPlane(drag plane);
     - gizmo off, preview deleted, vf18;
     - dragging; start = current = the point in drag-plane coordinates; +0x299 = 2D view.
- **Drag plane 0x1802d3870**:
  - 2D: 0x1801707e0's work-plane axes nearest the view's left / up. Plane = FromOriginAxes(work-plane origin, −left,
    up). The view segment against it (0x1800d25c0), snapped (0x1802d5df0).
  - 3D: the view trace (vf 0x70, mask 0x90).
    - Hit without align: the hit snapped; the plane through it with the work plane's axes.
    - Hit with align: FrameFromHit 0x1803ca930 gives the axes; the plane goes through the raw hit; while snapping, the
      hit is snapped on that plane.
    - No hit: the work plane, the segment against it, snapped.
  - FrameFromHit on a node type it does not handle leaves the axes unset [I: the port uses the work plane's axes].
- **Snap 0x1802d5df0**: while vf54 0x1800ce470 (SnappingEnabled XOR the ToggleSnapping modifier) is true,
  SnapPointToGrid on the current work plane.
- **Drag 0x1802d4720**: while dragging, the segment on the drag plane (eps 0.001), snapped, becomes the current
  point; then the status text.
- **Release 0x1802d4210**:
  - Not dragging: only the base tool's redraw (vf16 / vf62).
  - Dragging:
    1. box = min / max of start and current. A diagonal under 0.001 only ends the drag.
    2. The minimum size; +0x95 = 0.
    3. From a 2D view with Orient off: the corners go to world through the drag plane and into work-plane
       coordinates; the box is their min / max (minss / maxss); the drag plane becomes the work plane.
    4. The preview, gizmo type 4, and status "Press %s to complete the %s." (level 2). %s = the first Finish key,
       then "overlay" or "geometry".
- **Minimum size 0x1802d40d0**: m = the grid while snapping, else 0.125. max = min + m on each short axis. Quad: z
  min = z max = 0, absolute.
- **Create 0x1802d49b0(recordUndo)**:
  - It needs a valid box with an extent on all three axes (two for a quad). Otherwise: gizmo off, preview deleted,
    vf18, status.
  - With undo it records "New Object".
  - GenerateGeometry_Create builds the node. It is added to the world (0x1808794d0) and named (0x1808821c0).
  - The DmFileId (0x1805c9750) is set [I: not modelled; the browser document has no Dm file ids].
  - Selection (0x180890cb0(doc, node, 1, 1) → 0x1808a2f10): the current selection set's vf7 in replace mode.
    - The object set selects the node.
    - CPolyFaceSelectionSet::vf7 0x180923280 selects every face.
    - [I: the edge and vertex sets are read as doing the same for every edge / vertex.]
  - Then: SetWorkPlane(+0x1cc), reset, preview deleted, gizmo off, status bar, and status "Drag out a rectangle to
    create the geometry." (level 0).
- **Finish / Apply 0x1802d6930(done)**: create(1). With done:
  - SetActiveTool(toolmgr+0x68, +0x6c, 0, 1): the previous tool and mode (the port's `manipPrev`);
  - with none, SetActiveTool(g_SelectionModeToToolId[mode], 0, 0, 1).
- **CancelCreate 0x1802d6800**:
  - With a pending block: SetWorkPlane(+0x1cc) when its |X|² is within 0.05 of 1, gizmo off, preview deleted,
    vf18.
  - Otherwise: the selection-mode tool in mode 0.
  - Then the status bar and the drag message.
- **Activate vf21 0x1802d35a0**:
  1. Clear the selection.
  2. The drag message.
  3. vf18.
  4. Gizmo enabled = box valid.
  5. UpdateGeometryTypeForActiveMaterial 0x1802d6150; when the combo index changed, UpdateTool.
  6. Listeners.
- **Deactivate vf23 0x1802d3770**: without +0x95, create(1); purge; gizmo off. vf34 also calls create(1).
- **UpdateGeometryTypeForActiveMaterial 0x1802d6150**:
  - An overlay material (shader attribute `overlay` = 1): combo index 0, combo disabled, status "Active material
    is an overlay, drag out a rectangle to create an overlay." (level 2).
  - Otherwise: the combo is enabled.
- **Status bar 0x1802d59d0** (0x18089c2e0(text, 0)):
  - while dragging: `" %dw %dl %dh @(%.0f %.0f %.0f)"` with (int)(start − current) and the midpoints;
  - else "(no block)" while +0x95;
  - else (int)|max − min| and the box centre.

## 3. Geometry [D]

GenerateGeometry_Create 0x18011c6c0:
- A type with clamp set clamps its count and posts "The face count for a %s must be in the range of %d to %d."
  (0x18089c2c0(msg, 1)).
- The preview calls GenerateGeometry_CreateStockSolid 0x18011c430 directly, with no clamping.
- The params come from CQToolBlockUI: params[0] = the current type's sides edit (QString::toInt), or 10 for quad
  and block.

The type table and generators are in MESH.md §5. Corrections from the 20261112 disassembly:
- **StockSolid::SetFromBox 0x1809edca0** stores full extents. The generators halve them. StockQuad's vf0 0x1809edd00
  keeps half extents.
- **polyMake 0x180939dd0**: rx = (x2 − x1)·0.5, cx = rx + x1 (once). Each point is sin(a·0.017453292)·rx + cx, in
  float32.
- **Sphere 0x1809ed740**: the band angle accumulates. a1 = step + a0, and the next band's a0 is that a1, not j·step.
  Band 0 is `[A_i, B_i, B_i+1]` with count −3 (the pole lands last).
- **Quad 0x1809ed5b0**: the plane of the first axis without extent (x, then y, else the z centre plane). It is not
  chosen from extent signs.

CreateMeshFromPolygons:
- **Mesh**: CMapMesh_Create → InitializeFromPolygonGroup (one face per polygon, weld 0.001, world-aligned texture
  with alignment mode CHammerSettings +0x8 "Texture Alignment", default 1). Then the pivot goes to the bounds centre
  and the vertices turn by the drag plane.
- **Overlay**:
  1. CMapStaticOverlay (factory 0x1809020a0).
  2. InitializeFromPolygonGroup.
  3. 0x1809b5500 → JustifyFaceTextureParmeters(faces, 3, 6 = fit, frame, null).
  4. ApplyTransform with a **translation (0, 0, 16)** (MESH.md said "scale 16"; it is a translation).
  5. DoTransform (shared, 0x1809a2710).

## 4. Gizmo and snapping [D]

0x1802d6a60(4) sets up CGizmo as the box scale helper over the box, in the drag plane's to-world, world space.

Listener (tool+0x160, vtable 0x181e32978):
- **vf0 begin**: the snap helper on (0x18090b570, mask 9 = mesh vertices and locator origins, only while vertex
  snapping is on); undo "Resize box"; +0x1b0 = box.
- **vf1 tick**: P = inverse(to-world) · pivot (info +0x38), S = diag(info +0x8c). box = (P + S·(start − P)) per
  corner. Then the preview, the gizmo box (vf 0xf8), redraw and the status.
- **vf2 end**: vf1 once more, gizmo set up again, snap helper off.

Snap provider (tool+0x168, vtable 0x181e329c0):

| slot | does |
|---|---|
| 0x8 | the tool's vf54 |
| 0x18 (vf3 0x1802d7270) | minimum size: max(grid, x) while snapping, else max(1, x) (box helper 0x1806bbbb0) |
| 0x20 (vf4) | → 0x1800cfcb0 → CToolSnapHelper::Snap(type 1, snapping, grid, angle, work plane doc+0xda8) |

## 5. Render and cursor [D]

**vf2 0x1802d4f20**, every view:
1. The snap helper (0x18090b430).
2. While the box is valid, on every pass: 0x1814125e0(ctx, to-world, box), the box dimensions.
   - Orthographic view: the camera forward in box space; the two axes other than its largest component, from the
     min corner.
   - Otherwise: the nearest of the 8 corners that is inside the frustum (corner 0 if none is); all three axes.
   - Each axis (0x1814122e0) runs from that corner to the corner with that coordinate on the other side.
     - Line: width 2.0, render mode 4. Colours 0xff8c8cff / 0xff8cff8c / 0xffff8c8c.
     - Label in pass 4 at the midpoint, in the frustum only (0x181415d70): "%i" of (int)(len + 0.5) when within 0.01
       of it, else "%.2f", nothing under 0.01. [I: text alignment fields 3 / 3 read as centred.]
3. Pass 5, colour = settings +0x1a4 (table +0x84: yellow with WhiteOnBlack, else blue):
   - The box as a wire box (0x181412b60) in the to-world matrix, render mode 4.
   - While dragging, the rectangle s → (s.x, c.y) → c → (c.x, s.y) at s.z: four lines (0x181417670) under render
     state 0xc, render mode 10. Mode 10's flags are 0x91: mode 4's 0x11 plus 0x80. [I: the 0x80 pipeline variant
     is not identified; drawn as mode 4.]
4. Pass 4, while dragging (0x1802d51e0): per axis 0 and 1 with |c − s| > 0.1, `"w:%g"` / `"l:%g"` of it in white.
   The text's top left is at s with that coordinate moved to the midpoint, when that point is in front of the camera.

**vf51 0x1802d5f80**, cursor:
- 2D views: gizmo vf30 → the helper's vf28 0x1806b7f90 compares the view forward exactly with the frame's +X / +Y /
  +Z columns and maps the hot handle (+0x1f0):

  | forward | handle → direction |
  |---|---|
  | +X | 4→2, 5→0, 7→1, 10→6, 11→4, 13→7, 16→3, 19→5 |
  | +Y | 3→2, 5→0, 8→1, 9→6, 11→4, 14→3, 17→7, 20→5 |
  | +Z | 3→2, 4→0, 6→1, 9→6, 10→4, 12→3, 15→7, 18→5 |

  Directions 0/4 → SizeVer, 1/5 → SizeBDiag, 2/6 → SizeHor, 3/7 → SizeFDiag. The Top view looks along −Z, so it
  never matches.
- Otherwise `tools/images/hammer/block_tool_cursor.png` through 0x181343610 → 0x1813434a0: magenta → white, cyan →
  black, yellow → transparent; the first such pixel is the hotspot, (9, 10).

## 6. Tool Properties (CQToolBlockUI) [D]

Built once by vf9 0x1802d32e0 → ctor 0x18026cf10 and kept across activations. A VBox of:
1. An untitled QGroupBox with the CQStatusWidget (ui+0x68): text label minimum width 180, minimum height 36, word
   wrap.
2. An HBox: "Geometry Type:" and the QComboBox (ui+0x70). Items are g_GeometryTypes' names with their index as data;
   the current index is 1; currentIndexChanged → UpdateTool.
3. QCheckBox "Orient to the 2D view plane direction." from the file-static bool 0x1824c94f3 (BSS, false) →
   OrientPrimitivesChanged.
4. CreateGeometryOptions 0x18026d5a0(i):
   - nothing for quad and block;
   - for cylinder / spike / sphere, a QWidget (VBox → HBox): "Number of sides:" and a QLineEdit "16" (ui+0xa0 /
     +0xa8 / +0xb0); editingFinished → UpdateTool. Each is hidden at first.
5. A stretch.

**UpdateTool 0x18026dc40**:
1. With the tool active (+0x94): rebuild the preview and redraw.
2. Hide every sides widget; show the current index's.
3. When +0x29a ≠ (index data == 0): set it, run the minimum size, set the gizmo up again over a valid box, rebuild
   the preview and redraw.

**CQStatusWidget** (ctor 0x181308730, SetStatus 0x181308910): an HBox of an icon label (fixed 18×18) and a text
label (plain text, stretch 1). SetStatus(text, level) applies row `level` of the table 0x1821ff040:

| level | widget sheet | icon |
|---|---|---|
| 0, 1 | `padding: 2px` | none |
| 2 | `background-color: #5991e4; color: black` | icon_info_sm.png |
| 3 | `#e9ce93` | icon_warning_sm.png |
| 4 | `#b26262` | icon_error_sm.png |

The label is always `padding: 0px; font-weight: bold`; the icon label is transparent.
