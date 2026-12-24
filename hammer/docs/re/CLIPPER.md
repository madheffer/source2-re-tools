# Clipping Tool (CToolClipper, tool 8, `toolclipper.cpp`)

Reversed from hammer.dll **20261112** (Ghidra "hammer" project, ReVa :8081). All addresses below are that build's;
most clipper functions sit at the same address in 20261124 (`tools/re/out/update_20261124/map_hammer.json`), the
CBaseToolPlane ones (0x1800d....) were not checked there. [D] = decompiled / disassembled. Port: `web/src/features/clipper/`,
`web/src/lib/mesh/clip-plane.ts`, `web/src/lib/mesh/clip-mesh.ts`. The Tool Properties panel is UI.md "Clipping Tool".

## 1. Classes and state [D]

- `CToolClipper` (vtable 0x181e33548, 61 slots) derives from `CBaseToolPlane` (0x181de1dd8; ctor 0x1800d0b60), which
  derives from CBaseTool. CreateTools 0x180337900 allocates 0x1a8 bytes and sets the defaults below.
- **CBaseToolPlane** fields; the undoable part is `CToolPlaneState` at tool+0xf8 (vtable 0x181de1fc8):

  | off | field | default |
  |---|---|---|
  | +0x108 | has a line | 0 |
  | +0x10c | rotation, degrees | 0 |
  | +0x110 | surface normal of the first click | 0 |
  | +0x11c / +0x128 | point 0 / point 1 | 0 |
  | +0x138 | handle radius, px | 6 |
  | +0x13c | dragged handle: -1, 0, 1, 2 (line) | -1 |
  | +0x140 | dragging (vf16 returns it) | 0 |
  | +0x144 | last pick | — |

- **CToolClipperState** at tool+0x150 (vtable 0x181e337e8): captured objects +0x160 / +0x168 (0x38-byte records:
  the mesh, its selected faces at +8, its selected edges at +0x20), keep mode +0x178 (0 Front, 1 Back, 2 Both; default
  0), clip type +0x17c (-1 none, 0 objects, 1 faces, 2 edges; default -1), caps +0x180 (default false).
- Preview: +0x188 / +0x190, 0x70-byte records: front mesh, back mesh, front cut edges (+0x10), back cut edges (+0x28),
  new vertices for clip type 2 (+0x40). The panel is tool+0x1a0.
- vf59 0x1802e0ee0 marks both undoables (tool+0x150, tool+0xf8); CBaseToolPlane's vf59 0x1800d18b0 only the plane.

## 2. Bindings (descriptor 0x1802de891, `tools/re/out/b_old.json`) [D]

| command | key | callback | arg |
|---|---|---|---|
| DragClip | LMouse | press (slot 0x40) 0x1802e3860, drag (0xc0) 0x1802e3a00, end (0x1c0) 0x1802e39d0; capture flag 1 | |
| DoClip | Space | 0x1802e34c0 → 0x1802e30f0 | 0 |
| FinishClip | Enter, NumEnter | 0x1802e34c0 → 0x1802e30f0 | 1 |
| CancelClip | Esc | 0x1802e3b40 | |
| CycleClipMode | — | 0x1802e0e80 | |
| ToggleCreateCaps | Ctrl+Shift+X | 0x1802e34d0 | |
| RotatePlaneCW / CCW | G / F | 0x1802e3570 | 1 / 0 |
| ToggleSnapping | Ctrl (macro) | modifier, read by vf54 | |

The tool key HammerEditorSession/ToolClipper (Shift+X) goes through 0x180137fb0 → `CToolManager::SetActiveTool`
0x18033a210, which for the active tool calls **vf25 OnReselected** (`[tool+200]`), else the new tool's PreActivate
(vf22, 0xb0) **before** the old tool's Deactivate (vf24, 0xc0).

## 3. Activation [D]

- **vf22 PreActivate 0x1802e0a50** (bForce ≠ 1): `UndoRecordStateWithDesc("Begin Clipping")`, MarkElement of the tool
  manager state (doc+0x120 +0x50), vf59; CaptureSelection (below) from the current selection set
  (0x18089dc40); `0x1808a2f10(selection, 0, 1, 0)` = SelectObjects([null], replace): the current set is emptied; each
  captured mesh marked; the snap helper set up `0x18090b570(tool+0x98, mask 1, onlyIfVertex 1, doc, firstView)`
  (mesh vertices, only with vertex snapping on) and enabled (0x18090b150). The plane is **not** reset.
- **vf21 Activate 0x1802e0c90**: panel controls enabled iff `(uint)clipType < 2`.
- **vf24 Deactivate 0x1802e0d10** (bForce ≠ 1): "End Clipping" (tool manager state, vf59), 0x1802dfda0 (the captured
  objects shown again with `0x180891470(doc, list, 8, 1)`, the records dropped, clip type -1), the preview dropped,
  the snap helper off.
- **CaptureSelection 0x1802dffe0**: by the class of the selection set — CObjectSelectionSet → type 0: for each selected
  object its vf 0x138 (the mesh itself) and every mesh below it (0x180154f00(obj, list, 9)); CPolyFaceSelectionSet → 1
  (GetSelectedFacesByMesh); CPolyEdgeSelectionSet → 2 (GetSelectedEdgesByMesh); anything else → -1, nothing.
- **vf25 OnReselected 0x1802e0e80**: with clip type < 2, checks the Keep Mode button `(keep + 1) % 3`.

## 4. The plane (CBaseToolPlane) [D]

- **Facing** 0x1800d08a0: rotation ≠ 0 → the surface normal turned by a quaternion about normalize(p1 − p0),
  angle × 0.017453292 / 2; else the surface normal.
- **Plane** 0x1800d18e0: `n = normalize(facing × (p1 − p0))` (length outside [1e-17, 1e17] → zero), `d = dot(n, p0)`;
  fails without a line.
- **Handle hit** 0x1800d23e0: point 0, then point 1, when its screen position (view vf 0x38) is within ±radius on both
  axes; else 2 when the cursor is within radius of the screen segment (0x180bf5e10); else -1.
- **Drag begin** 0x1800d2120: `+0x13c = hit`; the pick (below, first = hit == -1); on success with hit -1 → handle 0,
  p0 = p1 = the point, surface normal = the pick's normal, rotation 0; last = point; has = dragging = 1.
- **Drag move** 0x1800d2240: dragging and handle ≠ -1; a pick that differs from last moves p[handle] (0 / 1) or both
  points by the change (2); last = point.
- **Cursor** vf51 0x1800d0e80: hover 0 / 1 → Qt::CrossCursor (2), 2 → OpenHandCursor (17); dragging 0 / 1 →
  SizeAllCursor (9), 2 → ClosedHandCursor (18).
- **Pick** 0x1800d1ac0(view, &point, &normal, first, ignore):
  - view type < 3 (2D): 0x180170f00 ScreenToWorkplane; the normal is 0x1801707e0's first output (up × right of the
    work-plane axes nearest the view's right and up: into the view);
  - 3D, not first: needs a line; the view segment (0x181420e60) against the plane through p0 with the normalized
    surface normal (|f0 − f1| < 0.001 parallel rule, t in [0, 1]); the normal is the facing;
  - 3D, first: the view trace (vf 0x70, mask 0xc0) with the preview meshes added (0x1802e3620 lists both pieces'
    node+0xd8); a hit gives point and normal; no hit → the view segment (vf 0x40) against the work plane
    (0x1800cf7b0 = doc+0xda8; origin +0, normal +0xa4).
  - then, if vf54 (0x1802e1080: SnappingEnabled XOR the ToggleSnapping modifier), 0x1800cfaf0 with the plane
    (normalize(normal), dot(point, normal)): `CToolSnapHelper::Snap` with a plane constraint (type 2); a result of 2
    (vertex snap) gives `point + ((v − point) − n·dot(v − point, n))` (0x1808ae6f0); otherwise 0x1808afd30 with the
    snap context of 0x1800cf970 (grid size, work plane) and the plane's d rounded to 0.01:
    grid snapping off (snap flags & 2 clear) → the point projected on the plane; on → in work-plane coordinates the
    12 grid lines round the point's cell (`floor`/`ceil` of p/g, each line one unit past the cell; order x-lines
    (y,z) ∈ {f,c}², y-lines (x,z), z-lines (x,y)) cut against the plane (0.001 rule), the nearest crossing to the
    point (strict <, so the first wins a tie); none → the point unchanged.

## 5. Preview [D]

- **0x1802e0fb0**: plane ok → 0x1802e16b0; else the preview dropped.
- **0x1802e16b0**: preview records resized to the captured count; per record with a mesh, by clip type:
  - 0 → 0x1802e10e0 → CMapMesh::SplitByPlane 0x1809b9e60(mesh, plane, caps, activeMaterial (g_pHammerApp+0x290),
    &front, &back, &frontCut, &backCut);
  - 1 → 0x1802e1350: CMapMesh_Create + copy of the object, then 0x1809af5f0(selectedFaces, plane, bRemove, caps):
    keep 1 negates the plane; keep 0 / 1 bRemove = 1, keep 2 bRemove = 0;
  - 2 → 0x1802e1540: a copy, then CutEdgeByPlane 0x1809af4c0(selectedEdges, plane) → new vertices.
  - each piece's `+0x364 = 1` and 0x18085eb20(piece, 1); then the captured objects are hidden
    (`0x180891470(doc, list, 8, 0)`).
- **SplitByPlane 0x1809b9e60**: the plane into mesh space; 0x180ce0b60 counts face corners with d > 0.001 and
  d < −0.001; front count 0 → the whole mesh copied to the back piece; back count 0 → to the front piece. Otherwise
  front = clone + `ClipByPlane(plane, 0.001, caps)` (0x1808becf0 → 0x180c9d530 → ClipFacesByPlane 0x180c9db20 over
  every face, bRemove 1); if faces remain: 0x1809b5fc0 (the pivot to the centre of the world bounds, vf 0x460),
  AssignMaterialToFaces(caps, material), 0x1808ddfd0(caps, channel 3, frame, identity, align 1, flags 0xe),
  vf 0x80(5). Back: the same with (−n, −d).
- **ClipFacesByPlane 0x180c9db20** (scope "ClipFacesByPlane"): per listed face, Init 0x180d6fae0 + Run 0x180d703e0:
  - classify the face's corners: d > eps → 0, d < −eps → 1, else 2;
  - no class 0: removed when bRemove — a face wholly on the plane only when dot(faceNormal, n) > 0;
  - classes 0 and 1: crossings 0x180d70720 (on-plane corners; SplitEdge(v_i, v_j, d_i / (d_i − d_j)) for an edge
    crossing between non-plane corners), keyed along normalize(n × faceNormal), V_qsort ascending (0x180d703b0);
    SplitFace 0x180d6fc30: every neighbouring pair (k, k+1), different vertices, the first face of the work list
    holding both (0x180cb4b90), split when 0x180cce8d0 allows (below; 0x180c8d5e0); the split face flagged keep, the new
    face (appended) remove, the new edge a cut edge (flag 1); refused → the existing edge (0x180cb0450), if any, a cut
    edge (flag 0). Faces flagged remove are deleted (0x180cd79c0) when bRemove;
  - else the face is kept.
  - caps: per cut edge, the half-edge without a face starts CreateFaceInEdgeLoop 0x180c8fbf0 (scope
    "CreateFaceInEdgeLoop"); an edge with no open side is skipped. CreateFaceInEdgeLoop copies the material of the
    face across the loop's first edge onto the cap (CopyFaceMaterialIndex 0x180ca7c10, op flag 0x80). The port's caps
    did not copy it before 2026-12-05 (`lib/mesh/clip-plane.ts`); the texture pass of TOOLBAR.md Appendix E §8 reads
    the 0x80.
- **0x180cce8d0(mesh, face, a, b)** (may the face be split between corners a and b): needs the position stream and
  a ≠ b. dir = normalize(B − A); the face's corner positions (0x1808c6700 count, 0x180cc3660) and fitted normal
  (0x180bfb320); the plane S through A with normal normalize(dir × faceNormal); C0 = (dir, dir·A), C1 = (−dir, −dir·B).
  For each side (previous corner → corner, starting with the last → the first): its crossing with S (|f0 − f1| ≥
  0.001 and t in [0, 1]), or its start when it lies in S (|f0| < 0.001); a crossing more than 0.01 in front of both
  C0 and C1 refuses the split. Then the face is triangulated (0x180d1c750 → 0x180d221a0 / 0x180d22840) and the point
  a third of the way from A to B tested (0x180d23980: the bounds widened by 1% of the largest extent of the first
  polygon the process ever tested (a function-static), then each triangle by 0x180d22c20 — inside its three edge
  half-spaces by −1e-7 along the triangle normal, or within 1e-14 squared of an edge (0x180bf6190)); failing that the
  point two thirds of the way; neither inside → refused. The port tests the polygon itself (the triangles cover it).
- **CutEdgeByPlane**: per edge, `t = IntersectRayPlane(p0, p1 − p0)`, SplitEdge when 0.001 < t < 0.999 (MESH.md §4.14).

## 6. Apply and the commands [D]

- **0x1802e30f0(finish)** (DoClip 0 / FinishClip 1): with a preview and a plane — "Apply Clip", vf59,
  0x18089e070 (selection change begin); by clip type 0x1802e1ae0 / 0x1802e1e00 / 0x1802e2190; 0x1802dfc30 deletes
  the captured objects (0x180880d70); preview dropped; 0x18089f180; 0x1802dfda0; preview dropped; CaptureSelection of
  the current set; **finish 0** → `0x1808a2f10(sel, 0, 1, 0)` and return (the tool and the plane stay: the next cut).
  Without a preview / plane, finish 0 returns at once. **Finish 1** (also without a preview): the plane reset and
  `SetActiveTool(g_SelectionModeToToolId[selection mode], 0, 0, 1)`.
- Apply runs only when the preview count equals the captured count. Each kept piece: `+0x364 = 0`, added under the
  original's parent (0x1808794d0), takes its place in the 8 selection sets (0x1808a2930) and the map's saved
  selection sets (0x180a252b0: every set, recursively, vf 0x40) — object sets swap the node, vertex / edge / face sets (0x180910a70 / 0x180918bf0 / 0x18091f810) move the handles still valid on the piece to it, last —, MarkElement as created.
  - **type 0 (0x1802e1ae0)**: the edge set (class 4) cleared; the object selection cleared (0x1808a2f10(sel, 0, 1));
    front added unless keep = 1, back unless keep = 0, each selected (op 2) and its cut edges put in the edge set.
  - **type 1 (0x1802e1e00)**: face and edge sets cleared; the piece added; the face set gets the faces on the cut
    edges (0x180cb62c0) and the faces that were selected; the edge set the cut edges.
  - **type 2 (0x1802e2190)**: edge set cleared; the piece added; the edge set gets the edges at the new vertices
    (GetEdgesConnectedToVertices) and the edges that were selected.
- **CancelClip 0x1802e3b40**: 0x1802dfda0, preview dropped, plane fields reset, SetActiveTool(selection tool). The
  selection stays empty.
- **RotatePlane 0x1802e3570**: "Rotate Clip Plane" + MarkElement(tool+0xf8); rotation −90 (CW, arg 1) / +90; preview.
- **ToggleCreateCaps 0x1802e34d0**: "Toggle create caps", vf59, flip, the checkbox updated, preview.
- **CQToolClipperUI metacall 0x180082600**: 0 UpdateClipModeFromUI — the checked button; if it differs from keep:
  "Set Clip Mode", vf59, keep, preview. 1 cycle (as vf25). 2 preview. 3 SetCreateCaps — if it differs: "Toggle create
  caps", vf59, caps, preview.
- **DragClip**: press 0x1802e3860 — in the active view, "Adjust Clip Plane", vf59, drag begin (no preview); drag
  0x1802e3a00 — when dragging, drag move, preview; end 0x1802e39d0 — when dragging, dragging = 0, preview.

## 7. Render (IToolRenderCallbacks vf2 0x1802e24d0, pass 5) [D]

Colour words are RGBA bytes. Render modes (0x18141e850, table 0x181a3e230 `{mode, flags}`; flags bit 1 the
wireframe_vertex_color material; the state's shader combos (0x181440ce0, PAINT.md §1) 4 D_SHADED, 8 D_NO_CULLING,
0x10 D_NO_ZTEST, 0x20 D_DEPTH_BIAS): 3 = 0x01, 4 = 0x11, 5 = 0x21, 7 = 0x13,
8 = 0x23, 0x16 = 0x22.

- Orthographic view (`ctx+0x38 → +0x68 == −1`, 0x18141e220) → 0x1802e2530, only with a preview: originals' face
  outlines (0x1808fa530) red 0xff0000ff mode 3; kept pieces white mode 3.
- Else 0x1802e2760: originals' face outlines mode 3, white without a preview, red with one; kept pieces drawn through
  their render callbacks (node+0xd0 vf1..3) and outlined white in mode 5.
- Clip type 1: the selected faces (0x1802e2bd0) in the selection colour (settings +0x2c = (255,255,0)), mode 4 — on
  the originals for keep 2, else on the pieces. Clip type 2 (0x1802e2d50): the selected edges in that colour, mode 5,
  and the new vertices as points (0x181415920, size 4.0, red).
- Cut edges (0x1802e29e0): 0xff0080ff (255,128,0), line width 3.0, mode 4.
- CBaseToolPlane::vf2 0x1800d10d0, with a line: p0 → p1 0x60ffff00, width 3.0 in mode 5 (opaque), width 2.0 in mode 7;
  when 0x18141e1e0 (3D): the square of half-side |p1 − p0| / 2 at the midpoint spanned by the line direction and the
  facing — fill 0x60808080 mode 0x16, outline 0x80e0e0e0 modes 8 and 7, a tick along normalize(facing × dir) of
  0.1 × half-side in 0x40e0e0e0; then both points as handles (0x181415920, size = handle radius 6, 0xffffff00); then
  the snap helper's drawing (0x18090b430).
- **Snap helper** (tool+0x98). 0x18090b150(on) sets +0x18 = on and clears +0x1c, +0x30, +0x44 (PreActivate on,
  Deactivate off). Snap 0x18090b5f0 runs CSnapContext::SnapPoint with R = VertexSnapRadius and R + 28, which writes
  the result type +0x1c and the candidate type +0x30 / position +0x38; with a candidate, +0x44 = the pixel distance
  from the view's cursor (view vf 0x50) to it (view vf 0x38). Drawing 0x18090b430, not in pass 4, while +0x18:
  t = (+0x44 − R) / ((R + 28) − R) clamped; +0x1c > 1 → a ring (0x181415920, size 4.0, shape 2) 0xff28ffff and the big
  ring's colour 0xff50ff28; +0x30 > 1 → a ring of size R, shape 4, colour (255,40,40) with alpha 255 − 239·t; both in
  render layer 0xb (0x1812194d0). Called by CBaseToolPlane::vf2 after the `has line` block, so it draws without a
  line too.

## 8. Mouse capture (CQInputBindManager) [D]

StartActiveCommand 0x18130d900, for a command with flag word bit 1 (cmd+0x28): the first capture saves the cursor
(GetCursorPos 0x181332d60 → +0x130), sets an override BlankCursor (Qt 10) when bit 2 is set, records bit 2 (+0x140)
and a mode +0x144 (bit 4 → 1, else bit 8 → 2, else 0), and activates the captured widget's bind targets
(0x18130c9f0: the hot view). Each frame (0x181312e00) the cursor is read with GetCursorPos, deltas against +0x128;
mode 1 warps it back to +0x130 (SetCursorPos 0x181332ec0). The last capture's end (0x18130d480) restores the
override cursor (bit 2), warps the cursor back for mode 2 and deactivates the targets. Flag words in the bindings:
1 (49 commands, DragClip among them: a plain grab, the cursor visible and absolute), 7 (camera / zoom: hidden and
warped), 11 (brush radius / rotate: hidden, put back at the end). The port passes the word to `bind.onCapture`;
only bits 2 / 4 take the pointer lock.

## 9. Port (web/, 2026-12-02)

| Hammer | port |
|---|---|
| CBaseToolPlane state, facing, plane, handle hit, drag, cursor, grid-on-plane snap | `features/clipper/tool-plane.ts` |
| the pick 0x1800d1ac0 and the plane snap 0x1800cfaf0 | `features/clipper/clipper-pick.ts` |
| the snap helper's set-up (mask 1) | `features/clipper/clipper-snap.ts` |
| CToolClipper / CToolClipperState fields, preview records | `features/clipper/clipper-store.ts` |
| capture, PreActivate / Deactivate, undo records, DoClip / FinishClip, Cancel, rotate, caps, keep, OnReselected | `features/clipper/clipper-tool.ts` |
| preview 0x1802e16b0 and the three apply paths | `features/clipper/clipper-preview.ts` |
| the bindings, drag phases, cursor | `features/clipper/clipper-commands.ts` |
| CQToolClipperUI | `features/clipper/components/ClipperToolPanel.tsx` |
| the tool render | `components/ClipperOverlay.tsx`, `ClipperPieces.tsx` (kept pieces drawn as map meshes in 3D), `ClipperSnapRing.tsx` |
| ClipFacesByPlane, per-face clipper, 0x180cce8d0, caps | `lib/mesh/clip-plane.ts` |
| SplitByPlane, clip types 1 / 2, pivot re-centre | `lib/mesh/clip-mesh.ts` |
| RemoveFace | `lib/mesh/edit-mesh.ts` `removeFace` |
| SetActiveTool → OnReselected | `stores/editor/tool-slice.ts` `reselected` |
| capture flag word | `lib/keybind/bind-manager.ts` (`capture` number), `viewport/commands/camera-commands.ts` (lock only for bits 2 / 4) |

- The originals are hidden through `useClipper.hidden` (Scene.tsx skips them); preview pieces have ids from
  −1 000 000 000 down, never in the document.
- Tests: `lib/mesh/clip-mesh.test.ts`, `features/clipper/clipper-tool.test.ts`, `lib/keybind/bind-manager.test.ts`.
- Checked with real input in headless Edge (launch config `hammer-web-clip`, :5233, thumbsrv :5197): object, face
  and 2D-view clips, Space then Enter, keep-mode cycling with Shift+X, vertex snap with its rings, no pointer lock.
- Browser differences: the 1% bounds slack of 0x180d23980 (a function-static set by the first polygon Hammer tests) is
  not modelled; outside the window the drag follows the browser's pointer events, not GetCursorPos.

