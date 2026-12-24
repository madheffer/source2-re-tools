# Texture Projection Tool (CToolTextureProjection, tool 9)

Reversed from hammer.dll **20261112** (the Ghidra / ReVa build); every address below is for that build. Tags: [D]
decompiled and ported as read. There are no [I] items: everything the port does was read from the binary, and the
UV maths and matrices were checked bit for bit against the binary under unicorn (§8).

Port: `web/src/features/texture-projection/`. Tests sit next to the code. The panel is described from the user's
side in `UI.md` "Texture Projection Tool".

## 1. State [D]

`CToolTextureProjection` is a `CGizmoBasedTool<CBaseTool>` (vtable 0x181e3ffb0). It is created in CreateTools
(0x180337900, ctor inlined at 0x180337e70) with 0x328 bytes from `g_pMemAlloc->Alloc` (not zeroed).

| offset | meaning | ctor |
|---|---|---|
| +0x10 | IToolRenderCallbacks (vtable 0x181e3ff78; vf2 0x1803bc3e0 renders, §7) | |
| +0xf8 | gizmo listener (vtable 0x181e40190: vf0 0x1803bcdc0 begin, vf1 0x1803bcdf0 tick, vf2 0x1803bce80 end) | |
| +0x108 | CGizmoHelper (0x18011cc70, 0x10e0 bytes), made by Init | 0 |
| +0x110 | CGizmoBasedTool gizmo enabled (base ctor 0x1800bab20 sets 1; only vf56 SetGizmoEnabled 0x1800babe0 writes it; this tool never calls it) | 1 |
| +0x148 | CQToolTextureProjectionUI (0x90 bytes), made by Init | |
| +0x150 / +0x158 | the meshes of the face set | |
| +0x168 / +0x170 | restore entries: (16-byte key, object), one per mesh (FUN_1800cd250(mesh+0xe0)) | |
| +0x180 | the tool's own CPolyFaceSelectionSet | |
| +0x268 | the projection frame (3x4) | identity |
| +0x298 | its inverse (0x180bfa9b0) | identity |
| +0x2c8 | the frame at the drag's start | identity |
| +0x2f8 | gizmo type: 0 translate, 2 rotate | 0 |
| +0x2fc | Auto | 1 |
| +0x300 | projection: 0 Plane, 1 Cylinder | 1 |
| +0x304 | primary: 0 U, 1 V | 1 |
| +0x308 / +0x30c | U / V repeats, 0 = World | not written; 1, 1 after the panel's build |
| +0x310 | offset (the box centre in the frame) | 0, 0, 0 |
| +0x31c | size | 1, 1, 1 |

The ctor leaves the repeats uninitialised, but the panel's build writes them before anything reads them: its refresh
0x1802aff40 blocks only the vector editors' signals, so setCurrentIndex(findData(1)) at 0x1802b02f7 moves the combo from
its first item (Plane) to Cylinder and currentIndexChanged runs UpdateToolOperationFromUI there and then. The World boxes
are still unchecked and the edits hold "1": both repeats become 1, and the panel opens with World unchecked.

**Init vf9 0x1803bbf30.** Creates the gizmo helper (+0x108) and sets it up (0x1803bcb60, §5). Creates and builds
the panel (+0x148, §6). Subscribes to the settings-changed event (FUN_180885d40()+8) with the gizmo setup
0x1803bcb60 as callback; the names file calls that callback `CmdPress_ToggleSnapping`, wrongly.

## 2. Activation, the face set and the frame's start [D]

**Activate vf21 0x1803bc2a0** → 0x1803bc4c0(tool, the document's current selection set FUN_18089dc40), then
`gizmo->vf 0x150(+0x110)` (enabled):
1. every restore entry restored, the list emptied;
2. the face set cleared (vf 0xb8);
3. TakeSelectionSpace 0x1803bcf60 (§5);
4. the document selection copied into the face set with `ConvertFrom` kind 1 (vf 0xe8 → vf29 0x18091cc80);
5. the meshes collected, one restore entry each;
6. if Auto, the auto-fit 0x180a697b0 (§4);
7. the entries restored, then the projection applied (0x180a6a960) with the inverse frame.

**Deactivate vf23 0x1803bc300**: the entries restored (the preview is thrown away), the set cleared,
`gizmo->vf 0x150(0)`.

**ConvertFrom kind 1 into faces (vf29 0x18091cc80):**
- from a face set: copied;
- from an object set: vf7 0x180923280: each selected node's faces when it is a CMapMesh, in handle order, then its
  children's, all the way down (0x180922ee0), so a selected group gives its meshes' faces;
- from vertices: FindFacesConnectedToVertices 0x180cb7dd0 — the faces round each selected vertex in
  GetFacesConnectedToVertex order, kept first-met with a count of selected vertices each; then, from the back, a face
  whose count is not its vertex count is swap-removed (0x180ca3af0); the rest are added in mode 2;
- from edges: the same with FindFacesConnectedToEdges 0x180cb7150 over GetSelectedEdgesByMesh.

Every way but the copy drops the faces failing 0x1808dfac0(face, 3, 1) (quick-hidden, hidden by a face set or by their
material).

**The selection set's vf47 point** (used by TakeSelectionSpace):
- component sets (folded 0x18090fe40): the bounds of the selected components' vertices in world (vf 0x2e8 →
  vf 0x168 with the identity), centre (min + max) · 0.5 (FUN_18086d750); nothing selected leaves the reset box
  (FLT_MAX, −FLT_MAX), whose centre is 0;
- CObjectSelectionSet vf47 0x1809353d0: the first selected node's origin.

Port: `selection-faces.ts`, `texture-projection-tool.ts` `activate` / `deactivate`.

## 3. Matrix helpers [D]

A 3x4 is 12 floats, row-major; its columns are the X, Y, Z axes and the origin.
- ConcatTransforms 0x180bf88a0(a, b, out): out[i][j] = ((a[i][2]·b[2][j] + a[i][1]·b[1][j]) + a[i][0]·b[0][j]) +
  (j = 3 ? a[i][3] : 0).
- MatrixInvertTR 0x180bfa9b0(in, out): the 3x3 transposed; t'[r] = −((tz·o[r][2] + ty·o[r][1]) + tx·o[r][0]);
  every element × 1 / |X|² when | |X|² − 1 | ≥ 0.001, |X|² = (m4² + m0²) + m8².
- Point transform 0x180bfcfe0 (through 0x180bfde00, SIMD): x' = (m3 + m1·y) + (m2·z + m0·x), likewise y', z'.
- AngleMatrix 0x180c01500 with angles (0, 0, 0): the identity rotation at a point.

Port: `projection-math.ts`.

## 4. Fit and projection [D]

**Preview 0x1803bc740(tool, commit):** if Auto, the auto-fit; every entry restored; if commit, MarkElement per mesh
(CUndoManager_MarkElement); then 0x180a6a960. No undo record of its own.

**Auto-fit 0x180a697b0:** offset and size zeroed. Per mesh with selected faces: combined = concat(inverse frame,
the mesh's local-to-world vf 0xa0); every vertex of each face through it (0x180cc2d40) into a box (0x18086da00:
non-finite points skipped, strict min / max). offset = (min + max) · 0.5; size = max − min with every component
≤ 1 set to 1. No faces: offset 0, size 1.

**Apply 0x180a6a960:** builds CTextureProjectOpPlane (vtable 0x1817b30f0) for type 0 or CTextureProjectOpCylinder
(0x1817b3100) for type 1, inited by 0x180b656a0(op, tool+0x300, tool+0x310): +8 type, +0xc primary, +0x10 U
repeats, +0x14 V repeats, +0x18 offset, +0x24 size, +0x30 min = offset − size · 0.5. Per mesh: MarkElement, then
0x1809b4ef0 → CHammerPolyMesh::InitializeTextureUVs 0x1808de760(mesh, faces, channel = settings +0x74 (the edit UV
set), local-to-world, inverse frame, op):
- combined = concat(inverse frame, local-to-world);
- the corners are each face's half-edges in order (0x1803344d0), each with its face's index in the list as group;
- the texture size is GetMaterialTextureSizes(channel)[the material of the **first** face in the list];
- the channels: UV set 3 = every channel the mesh has, else that channel when present (as `editChannels`);
- the op writes one UV per corner; the faces are flagged 0x10 (UVs set explicitly).

DTS below is GetDefaultTextureScale 0x18097c320 (0.125); every operation is float32.

**Plane, vf0 0x180b64fd0:**
- su = U repeats ≠ 0 ? U repeats / size.x : 1 / (DTS · texture width); sv likewise with V, size.y, height;
- per corner p (in the frame, 0x180ccaf60): lx = p.x − min.x, ly = p.y − min.y;
- primary U: (lx · su, (−ly) · sv); primary V: ((−ly) · su, lx · sv).

**Cylinder, vf0 0x180b64950:**
- r = sqrt(size.x² + size.y²) · 0.5; C = (r + r) · π (π = 3.1415927f);
- primary U: A = size.z, B = C; primary V: A = C, B = size.z;
- su = U repeats ≠ 0 ? U repeats / A : 1 / (DTS · texture width); sv = V repeats ≠ 0 ? V repeats / B :
  1 / (DTS · texture height);
- pass 1 per corner: a = V_atan2f(p.y − offset.y, p.x − offset.x) + π; per group lo = min, hi = max of a
  (`a <= lo` / `hi <= a` take a), starting at FLT_MAX / −FLT_MAX;
- pass 2 per corner, in degrees (×57.295776f, back ×0.017453292f): d = AngleDiff(hi°, lo°); if d < −180 or
  d > 180: d −= floorf(d · 0.0027777778 + 0.5) · 360, clamped to [−180, 180]; if d < 0, d += 360;
  angle = |d| ≤ 90 ? AngleDiff(a°, lo°)·rad + lo : hi − AngleDiff(hi°, a°)·rad; arc = r · angle; z = p.z (not offset);
- primary U: (z · su, arc · sv); primary V: (arc · su, (−z) · sv).
- AngleDiff 0x180bf4da0(a, b): d = V_fmodf(a − b, 360); if a ≤ b and d ≤ −180, d += 360; if a > b and d ≥ 180, d −= 360.

Port: `projection-ops.ts`, `projection-apply.ts`. The browser's mesh vertices are relative to the node origin and
already carry its rotation, so the local-to-world is the translation by the origin.

## 5. Commands and the gizmo [D]

The commands are std::function commands with no enable predicate, so always enabled. Bindings (bindings.json,
ToolTextureProjection):

| command | key | handler |
|---|---|---|
| Apply | — | 0x1803bca20(0) |
| Finish | Enter, NumEnter, Space | 0x1803bca20(1) |
| Cancel | Esc | 0x1803bc8e0 |
| TakeWorkplane | — | 0x1803bcec0 |
| TakeSelectionSpace | — | 0x1803bcf60 |
| Translate | Shift+T | +0x2f8 = 0, gizmo set up again |
| Rotate | Shift+R | +0x2f8 = 2, gizmo set up again |
| ToggleSnapping | Ctrl | modifier (vf54) |

- **Apply / Finish 0x1803bca20(tool, leave):** UndoRecordStateWithDesc "Texture Projection" (0x18086e500, before the set
  is looked at: Finish after Apply makes a second, empty record); the preview with commit 1; the set and the entries cleared; if leave, SetActiveTool(g_SelectionModeToToolId[selection mode]).
  vf34 FinishCurrentOperation = 0x1803bca20(1).
- **Cancel 0x1803bc8e0:** the entries restored, the set cleared, SetActiveTool(the selection mode's tool). No undo.
- **TakeWorkplane 0x1803bcec0:** frame = doc+0xdcc (the work plane's to-world); inverse; preview(0); gizmo set up.
- **TakeSelectionSpace 0x1803bcf60:** frame = AngleMatrix(the document selection set's vf47 point, 0); inverse;
  preview(0); gizmo set up.
- **Gizmo setup 0x1803bcb60:** gizmo vf 0x48(type +0x2f8, 0, transform space g_HammerSettings+0x38, pivot = the
  frame's origin, …, object matrix = the frame, work plane matrix doc+0xdcc), then vf 0x60(1). In local space the
  axes are the frame's, in world space the work plane's.
- **Listener:** begin 0x1803bcdc0 saves the frame (+0x2c8), no undo; tick 0x1803bcdf0: frame = ConcatTransforms(the
  tick's transform, the saved frame), inverse, preview(0), redraw; end 0x1803bce80: gizmo set up again, preview(0).
- Snapping is CBaseTool's vf54: snapping XOR this tool's ToggleSnapping modifier.

Port: `texture-projection-commands.ts`, `texture-projection-tool.ts`, `projection-gizmo.ts` (the shared translate
and rotate gizmos with `snapContext` ToolTextureProjection).

## 6. Panel: CQToolTextureProjectionUI [D]

### 6.1 Build, slots and refresh

Build 0x1802aecb0 (widget fields in parentheses):
1. QToolButtons with CQBindableCommandAction textMode 2, size policy (Minimum, Fixed), made by 0x1802afe30:
   Reset Gizmo to Workplane (TakeWorkplane), Reset Gizmo to Selection (TakeSelectionSpace), Translate, Rotate;
   addSpacing 5; Finish; addSpacing 5;
2. "Projection:" label and a combo (+0x78) Plane (data 0) / Cylinder (1);
3. group "Axis Mapping": radios Primary = U (+0x48) and Primary = V (+0x50), V checked;
4. group "Settings", a grid: Auto (+0x38) / Manual (+0x40) on row 0 (Auto checked); "Size" (+0x80) on row 1 and
   "Offset" (+0x88) on row 2, CQVector3Editors;
5. group "Mapping", a grid: "U Axis Repeats", a QLineEdit with QDoubleValidator (+0x60, text "1") and "World"
   (+0x58) at column 2; the same for V (+0x70, +0x68) on row 1;
6. a stretch; refresh.

Connections: the combo's currentIndexChanged, the axis radios' clicked, the edits' textChanged and the World boxes'
clicked → UpdateToolOperationFromUI; Auto / Manual clicked → a mapper → SetAutoSettings(bool); each vector
editor's signal 0 → UpdateToolSettingsFromUI. Moc slots: 0 UpdateUIFromTool (refresh), 1 UpdateToolSettingsFromUI
0x1802b04f0, 2 UpdateToolOperationFromUI, 3 SetAutoSettings.

- **UpdateToolOperationFromUI:** type = combo data; primary = !(Primary = U checked); U repeats = World ? 0 :
  toFloat(text), likewise V; preview(0); refresh. No undo.
- **SetAutoSettings(b):** false: the auto-fit once, Auto = 0, the projection re-applied with the fitted box, redraw;
  true: Auto = 1, preview(0). Then refresh.
- **UpdateToolSettingsFromUI:** the six vector texts through toFloat into offset and size; preview(0). No refresh.
- **Refresh 0x1802aff40** (called only by the build and the slots, not on activation or gizmo moves, so Size /
  Offset can show stale values, as in Hammer): the Auto / Manual radios; with the editors' signals blocked, Size /
  Offset enabled only in Manual and their texts QString::number(v, 'g', 6); the primary radio; the combo's findData;
  each repeat ≠ 0: World unchecked, edit enabled, text arg(v, 0, 'g', -1) (precision −1 is 6); = 0: World checked,
  edit disabled, text "1".

### 6.2 CQVector3Editor and CQSmartLineEdit

CQVector3Editor 0x1802b0690: a QHBoxLayout, spacing 0, of three pairs: a QLabel strip 4 px wide (auto-filled red
Qt 7, dark green Qt 14, blue Qt 9) and a CQSmartLineEdit (0x181341fc0; numeric mode 2 = float, no bounds; min width
20; stretch 1). The edit's signal 3 is connected to the editor's signal 0 (0x1800887c0); its signal 4 and
editingFinished go to the editor's signal 1 (0x1800887e0), which the panel does not connect. So a typed value
reaches the tool only at the next scrub tick.

CQSmartLineEdit scrub (float mode, no bounds):
- press vf16 0x181342de0 with the middle button (Qt button 4): start = toFloat(text), press x = globalX; speed =
  start ≠ 0 ? powf(10, roundf(log10f(|start|)) − 1) · (1 / (width · 0.1)), at least 0.01 : 0.1 (width = the
  widget's QRect x2 − x1 + 1, QWidgetData +0x1c − +0x14 + 1);
- move vf19 0x181342b80: Shift (0x2000000) multiplies the speed by 0.25; with the middle button down value = start
  + (globalX − press x) · speed; if it differs from start: setNum(value, 'g', 6), setText (keeping a full
  selection), textEdited, signal 3 (0x181341ad0); without the button the scrub ends with signal 4 (0x181341a90).
- vf21 (keys) and vf24 (focus-out) do not emit signal 3.

Port: `components/TextureProjectionToolPanel.tsx`, `Vector3Editor.tsx`, `SmartLineEdit.tsx`; the widgets' values
live in the store's `panel` and only refresh writes them from the tool.

## 7. Render [D]

Render callbacks vf2 0x1803bc3e0, pass 5, every view while the tool is active:
- Plane (0x180b65430): a magenta (0xffff00ff) polyline: centre frame · offset, half extents size.x / 2 along the
  frame's X and size.y / 2 along its Y; corners +X+Y, −X+Y, −X−Y, +X−Y, back to +X+Y.
- Cylinder (0x180b65190): two white circles of 32 segments (0x181413be0) on the frame's X and Y axes, radius
  sqrt(size.x² + size.y²) / 2, centred at frame · (offset.x, offset.y, offset.z ± size.z / 2).
- Neither pushes a render mode, so the context's base mode applies: the CToolRenderContext init at 0x18140ea94 sets
  +0x264 from the view host's vf 0x10 (CMapView GetRenderFlags: +0x88 == 0 ? 3 : 0x1b; 1 without a host). In table
  0x181a3e230 mode 3 has flags 1 and mode 0x1b flags 0; neither has the 0x10 no-depth bit, so the lines are opaque
  and depth-tested.

Then the gizmo (translate or rotate) in the active view.

Port: `projection-lines.ts` (both, bit for bit against the binary: `tools/re/paint/projection_lines_emu.py`),
`components/TextureProjectionOverlay.tsx`.

## 8. Verification

- `projection-ops.test.ts`: Plane and Cylinder UVs against CTextureProjectOpPlane::vf0 / CTextureProjectOpCylinder::vf0
  run under unicorn (source2-re-tools `hammer/tools/re/emu_call.py`; 0x180ccaf60 hooked to hand back given points,
  GetDefaultTextureScale hooked to 0.125, V_fmodf / V_atan2f hooked). 141 of 141 UVs over 12 cases (both types, both
  primaries, World and repeats, a group straddling the ±π seam) were bit-identical; four cases are in the test.
- V_atan2f (tier0 0x180007f10, a static CRT atan2f computing in double): 30 000 float pairs under unicorn, all
  bit-identical to `Math.fround(Math.atan2(y, x))`.
- `projection-math.test.ts`: ConcatTransforms and MatrixInvertTR against the binary on 200 matrix pairs (with and
  without scale), all bit-identical; two are in the test.
- `selection-faces.test.ts`, `texture-projection-tool.test.ts`: the face conversion, vf47 point, auto-fit,
  activation, apply / cancel, gizmo ticks and the panel slots.

## 9. Align Cylinder [D]

The face tool's Align Cylinder (20261112 0x180a6ac50) builds CRemapCylinderAroundZ (vtable 0x1817b3110, vf0
0x180a68fe0) and calls the same 0x1809b4ef0 → InitializeTextureUVs, so its texture size is also the material of the
first face in the list. `features/face-texture/face-texture-align.ts` already does this; its [I] tag (and the MESH.md
port note) became [D].
