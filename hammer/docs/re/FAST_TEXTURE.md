# Fast Texture tool (CToolFastTexture, tool 27, Ctrl+G)

hammer.dll **20261112** addresses (Ghidra / ReVa build; the 20261124 docs build is 0x10 lower for the solver
functions, see the memory note on the build mismatch). Evidence marks as elsewhere: [D] read in the decompile,
[I] inferred, [O] open.

Port: `web/src/lib/mesh/{utl-hash,unwrap-chart,unwrap-linear,unwrap-solve,unwrap-square,unwrap-conformal,
unwrap-quads,fast-texture-uvs}.ts` (the maths) and `web/src/features/fast-texture/` (tool, popup, UV widget).

## 1. Activation [D]

- `ToolFaceSelection/FastTextureTool` (Ctrl+G), Cmd_FastTextureTool 0x180387cb0: SetActiveTool(0x1b), the previous
  tool remembered.
- vf12 CanActivate 0x18032f4a0 → 0x18032f170, messages in order:
  - no active view: "Need an active view for the fast texturing tool.";
  - no selected face: "Need a face selection for the fast texturing tool.";
  - GetSelectedFacesByMesh ≠ 1 mesh: "Can only fast-texture faces from a single mesh at a time.";
  - FindFaceIslands ≠ 1: "Can only fast-texture a single island of faces at a time.";
  - FindBoundaryEdgesOfFaces empty: "Cannot fast-texture faces with no boundary edges.".
  The tool's face list (+0x190/+0x198) is the island's face order.
- vf22 0x18032f5a0 (activate):
  1. the original corners = every face-vertex of the faces (0x180cb5be0), their uvs from the HammerSettings uv set
     (+0x74; 3 = every present channel, read channel 0);
  2. undo "Begin Fast Texturing" (the snapshot of the mesh kept at +0x208);
  3. the material = the active material (g_pHammerApp+0x290); FUN_1809a8540(mesh, faces, material) **assigns it to
     the faces**;
  4. session ← persistent: inset, flips cleared, mode, axis (0 when mode 4), rect;
  5. hotspot document 0x180b273e0(material, uvset == 1);
  6. Compute 0x180331190.
- vf21: Apply 0x180331d00, then the popup (0x180287cc0, parent the main window) shown at its saved geometry
  (0x180289cc0).
- vf23 (deactivate): session → persistent (mode, axis, inset, rect), the popup geometry saved, deleteLater.
- vf2 0x1803302b0 (viewport draw): the session faces through the mesh face-draw helper 0x1808fa040 with flags
  0x22 + the selection-overlay setting bit, as the face selection draws them.

## 2. State [D]

Persistent (ctor 0x18032eb10 → 0x180333120): +0x110 mode 0, +0x114 axis 0, +0x118 rect min (0,0), +0x120 rect max
(1,1), +0x128/+0x12c inset 0.

Session (CToolFastTextureState at +0x130, the undo element):

| offset | field |
|---|---|
| +0x140 | mesh |
| +0x148 / +0x150 | material name / material |
| +0x158 / +0x160 | rect min / max (uv) |
| +0x168 / +0x16c | inset U / V (texels, 0..32) |
| +0x170 / +0x171 | flip H / V |
| +0x174 | mode: 0 Unwrap Square, 1 Unwrap Conforming, 2 Follow Quads, 3 Planar, 4 Use Existing |
| +0x178 | axis: 0 U, 1 V |
| +0x17c | scale: 0 Fit To Rectangle, 1 World Scale, 2 Tile U, 3 Tile V |
| +0x180 | tiling: 0 Maintain Aspect Ratio, 1 Repeat |
| +0x184 | repeat (1.0) |
| +0x188 / +0x18c | pin indices into the output corners (−1 none) |
| +0x190 | faces |
| +0x1a8 / +0x1c0 | output corners / uvs |
| +0x1d8 / +0x1f0 | original corners / uvs |
| +0x220 | hotspot rectangle document |

Scale, tiling and repeat are never reset by vf22: they live as long as the tool object (the session).
Display statics: grid level DAT_1824c9810 (0), Show Rectangles / Repeat Background / Show Coordinates
0x1824c9814/15/16 (false).

## 3. Commands [D]

ToolFastTexture: Finish (Enter, NumEnter, Space, Ctrl+G) 0x18032fbb0: undo "Fast Texture", Apply,
SetActiveTool(previous). Cancel (Esc) 0x18032fc90: undo "End Fast Texture", the snapshot restored,
SetActiveTool(previous).

| key | command |
|---|---|
| F / V | ToggleFlipHorizontal / ToggleFlipVertical: "Flip Horizontal" / "Flip Vertical", toggle, Apply |
| X | TogglePrimaryAxis: "Set Axis", toggle, Apply |
| 1–5 | MappingUnwrapSquare / Conforming / Quads / Planar / UseExisting (0x1803300c0) |
| [ / ] | SmallerGrid (level+1, max 8) / BiggerGrid (level−1, min 0) |
| -, NumSub / =, NumAdd | DecreaseInset / IncreaseInset (0x180333030, ±1 both axes) |
| Shift+A | FitSelectionInView: 0x18133fae0(rectMin·(d0,d4), rectMax·(d0,d4), margin 8, 0, 0, 0) |

Mapping 0x1803300c0 acts when the mode changed or the mode is Planar: "Change Mapping"; leaving mode 4 resets the
rect to (0,0)–(1,1); entering mode 4 zeroes +0x178 and +0x17c; Compute, Apply, the widget and popup refreshed; the
widget's hovered edge −1 and its hover re-run at the cursor (0x18028da20).

Inset 0x180333030(u, v, record): clamp 0..32, act only on a change; the record "Change Inset" only on the press
(repeat → no record).

Flip / axis: record, toggle, Apply, refresh widget and popup.

## 4. Compute, post-process, Apply [D]

Compute 0x180331190:
- mode ≠ 4: pins 0x180330350 (§4.1), axis argument = (+0x178 ≠ 0) + 1;
- 0 / 1: 0x180d2a590(mesh, faces, square = 1 / 0, axis, pinA, pinB, corners, uvs) (§5);
- 2: Follow Quads 0x180d2b0c0 (unwrap-quads.ts);
- 3: Planar 0x180330a00 on the original corners, U = −(0x1814223d0 left) = right, V = −(0x181422400 up), the
  vertex positions through the mesh's world transform (vf 0xa0, 0x180bfde00 at 0x180330b6c [D 2026-12-23; was "mesh-local"]),
  summed z·Uz + y·Uy + x·Ux;
- 4: 0x180330c50 (the tile nearest the origin; tile = (int)x − 1 when x < 0, so −1.0 → −2; index 0 first, strictly
  smaller squared length wins) on the original uvs, then 0x180331090: the rect = the uvs' bounds;
- then the pin indices = the first output corner equal to each pin (−1 if none, and both −1 in mode 4).

### 4.1 Pins 0x180330350 [D]

1. M = the mesh's world transform (vf 0xa0); the view = the document's first view whose vf 0x18 is true, else
   0x180182440, else the first view;
2. over FindBoundaryEdgesOfFaces(faces): each edge's vertices (0x180ccb3d0) transformed by M (0x180ccb060) and
   projected (view vf 0x38); d = normalized screen (dx, dy) (0 for zero length); the edge with the largest |dx|
   wins, the first edge initial, later ones on a strict >;
3. GetFacesConnectedToEdge: the first of its faces that is in the selection, else the second;
4. 0x180ccb3f0: the edge's vertices (A = tail, B = head) on that face; d = normalized screen dx of B − A;
5. n = M·faceNormal (0x180ca2550, 0x180bfcfa0); if n·forward (0x1814223c0) > 0, d = −d; if d < 0, A and B swap;
6. pinA = the corner of A in the face, pinB = the corner of B (0x180cb5ba0 → 0x180cafdd0).

### 4.2 Post-process 0x1803315d0 (fast-texture-uvs.ts finishUVs) and Apply 0x180331d00

See the header of `fast-texture-uvs.ts`. Apply: operation "FastTextureTool", the post-processed uvs written into
every channel of the uv set (3 = every present channel), the corner index by 0x180cc1130, the faces marked with
flag 0x10 (0x180ccfa80).

## 5. Chart and solver [D]

UnwrapFaces 0x180d2a590: the chart (unwrap-chart.ts), UnwrapChart_Solve 0x180d36df0 (unwrap-conformal.ts,
unwrap-solve.ts, unwrap-square.ts, unwrap-linear.ts). The headers of those files hold the compiled detail;
MESH.md "Square / Conforming solver" holds the older outline.

- 5.1 the hash table (utl-hash.ts): CUtlHashtable, murmur fmix32 of the handle, linear probing, insert at home
  with displacement 0x1801ef8c0, grow 0x180333f70 to nextpow2(max(n, 32)).
- 5.2 SolveBase / frame 0x180d31c70 / rows 0x180d2fe10 / PickRightAngleCorner 0x180d35110 / Align 0x180d30210.
- 5.3 the sparse matrix 0x180c0a700 and the conjugate gradient.
- Triangulation [D, 2026-12-10]: UnwrapFaces calls 0x180cc46f0(mesh, 1, faces, n, 0, 0, outFaces, outCorners,
  0, 0) at 0x180d2a61b. Param 2 = 1 leaves the subdivision stream null (polymesh+0x1b30 only when param 2 = 0 and
  0x180d04a30), so 0x180d03cd0 returns level 0 and each edge adds 1 << 0 = 1 point, lerp(p_i, p_i+1, 0) = p_i:
  **no split points exist on this path**. The polygon is the float32 heads from the face's first half-edge
  (position stream 0x180cc6900). 0x180bfb320 gives the float Newell normal (y² + z² + x², 1 / (|N| + FLT_EPSILON)).
  0x180d25020 does the triangulation (call 0x180cc5f1f); only a result above 2 indices adds triangles, and a loop
  that runs out of ears returns **0** (the scan ends with best = −1, `break`, `return 0`), dropping any ears
  already cut. outCorners = the corners' half-edges, outFaces = the face handle.
  **Port changed**, because the Fast Texture chart (`lib/mesh/unwrap-chart.ts`) had three differences from the
  binary:
  1. It triangulated double positions against a double normal.
  2. It used a single walk queue. 0x180d29990 keeps two queues: a face across a smooth edge goes to +0x10, across
     a hard edge to +0x28 (cmove at 0x180d29f3f), and +0x10 is drained first. With one queue, a hard edge could be
     merged when its face was reached across it before a smooth path, so the seams differed.
  3. It used a double smoothing test.

  The hotspot unwrap calls the same function and already had the [D] walk and float maths
  (`lib/hotspot/hotspot-unwrap-chart.ts`), so `buildChart` now delegates to `buildUnwrapChart`. Both use the float
  triangulator `lib/mesh-import/polygon-triangulate.ts` with cap (n − 2)·3. Bug found on the way:
  `lib/mesh/polygon-contains.ts` triangulatePolygon returned the ears it had cut when no ear was left, and now
  returns none, as the binary does. On integer-grid polygons it now agrees with the float port in 200k random
  cases. Tests: `lib/mesh/unwrap-chart.test.ts` (seam case, float32, no-ear).
  Perf (node, 40 runs, buildChart): 1024-quad grid p95 2.9 ms, max 8.8 ms; 4096-quad grid p95 10.7 ms, max
  11.9 ms; 32×16 cylinder + 32-gon caps p95 3.1 ms, max 3.5 ms. The old chart measured 4.2 / 12.5 / 2.4 ms p95.
  The whole Conforming unwrap (20 runs) is dominated by the solver, which this change does not touch: 1024 quads
  p95 109 ms, max 116 ms; cylinder p95 30 ms, max 34 ms; 4096 quads p95 912 ms, which is over budget (closed
  below, "Solver speed").
- Solver speed [2026-12-10]: the same float32 operations in the same order (iteration count max(5n, 200), tol
  0x322bcc77, the row sums, dot lanes and chunks of §5.3 unchanged); only the containers and the kernel changed:
  1. The time was the CG: 3175 steps on the 4096-quad grid (8446 unknowns, M 99 410 entries), each a matvec over
     JS row objects (`{c: number[], v: number[]}`), ~0.25 ms a step. Second, `normalMatrix` densified A
     (16 384 × 8446 floats, 550 MB, seconds of GC and paging under load), and B was dense too.
  2. A, Aᵀ, M are compressed rows in typed arrays (`unwrap-linear.ts` Csr, A built in 6-entry slots with the
     0x180c0a700 set rules); M is scattered from A's stored entries (the dense loop's other terms add ±0 to a sum
     that starts at +0: same bits); B keeps only its set entries (its zeros add nothing to b).
  3. The CG runs in a small WebAssembly module emitted by `unwrap-cg-wasm.ts`: WebAssembly f32 ops round like
     Math.fround and never fuse. M goes in groups of four rows, one f32x4 lane per row, each row still summed in its
     own entry order from +0; a shorter row is padded with value 0 at a zero cell (0·0 = +0 never changes such a
     sum, for any p). A group is one dot group, so dot(Ap, p) and dot(r, r) are summed as the values come out
     (lanes, 0x8000-group chunks, (l2 + l3) + (l0 + l1), tail one by one). The vector steps are their own functions
     so they tier up during the first solve. No WebAssembly SIMD → the JS loop (`conjugateGradientJs`), same bits.
  4. Edge keys in boundaryLoops / triEdgeFlags are numbers, not strings; the triangle loop allocates less.
  Tests: `lib/mesh/unwrap-solve.test.ts` pins the uvs from the old solver (grid, cylinder, irregular grid, an L
  shape that takes the half-square solve, two 16×16 cases; 1e-5) and passes unchanged; `unwrap-cg-wasm.test.ts`
  checks the module against the JS CG bit for bit (ragged rows, n mod 4 = 0…3, dot chunks past 0x8000 groups).
  The uvs were bit-identical (hash of every uv) on every bench mesh.
  Perf (node, 20 runs, whole unwrap incl. chart, quiet machine), before → after, p95 / max:

  | mesh | Conforming | Square |
  | --- | --- | --- |
  | 1024-quad grid | 212 / 247 → 18 / 21 ms | 131 / 135 → 19 / 21 ms |
  | 4096-quad grid | 1454 / 1544 → 108 / 114 ms | 3716 / 9053 → 150 / 152 ms |
  | 4096-quad jittered, bent grid | 3333 / 8583 → 110 / 113 ms | 3324 / 9342 → 133 / 134 ms |
  | 32×16 cylinder + caps | 38 / 46 → 6.4 / 9.8 ms | 65 / 68 → 13 / 14 ms |

  With other processes holding the CPU at 70–100 % the 4096-quad p95 rose to 150–270 ms (before: 2–6 s). The
  CG is now ~26 µs a step (gather-bound: one address and one p load per entry); a second accumulator chain did not
  help. Follow Quads 4096 quads p95 5.4 ms; Planar and Use Existing are linear passes over the corners.

## 6. Popup CQToolFastTexturePopup 0x180287cc0 [D]

Title "Fast Texturing Tool", window flags 0xa008001, resize(735, 880). Top HBox of group boxes, then the UV widget
(stretch 1):
- **Mapping** (VBox, spacing 3): checkable tool buttons Unwrap Square, Unwrap Conforming, Follow Quads, Planar,
  Use Existing.
- **Alignment**: radios U Axis / V Axis (slot 0); Flip Horizontal, Flip Vertical (checkable, width 120); Pick Edge
  (checkable, width 120).
- **Scale**: radios Fit To Rectangle, World Scale, Tile U, Tile V (slot 1: TileU 2, TileV 3, World 1, else 0;
  ignored in mode 4).
- VBox: **Inset**: rows "U" / "V" (label width 10, line edit QIntValidator 0..32 width 32, slider 0..32);
  editingFinished clamps and records; slider press records; Shift links both sliders.
  **Tiling**: Maintain Aspect Ratio / Repeat (slot 2: tiling = !maintain, ignored in mode 4 or scale 0); line edit
  QDoubleValidator 0.03125..65536, 6 decimals, width 48; slider 1..64 (min width 128), value × 0.125 (press
  records "Change Tiling").
- **Display**: Grid − / Grid + (width 70), Frame UVs / Reset View (width 70), stretch, checkboxes Show Rectangles,
  Repeat Background, Show Coordinates; "Display:" combo (only when > 1 entry: Standard, Normal Map, Roughness);
  "Layer:" combo All Layers / Layer 1–4 (a one-hot layer mask on the preview).
- The command buttons (0x180289b80) are QToolButtons whose default action is a CQBindableAction (0x18130af90) on a bind
  target, identified by MurmurHash2(lower-case name, 0x31415926 ^ len): the mapping buttons, ToggleFlipHorizontal /
  ToggleFlipVertical, Grid − = **SmallerGrid** (0x4543899b), Grid + = BiggerGrid, Frame UVs = FitSelectionInView on
  the tool; Pick Edge = **BeginPickEdge** (0xb89bbeb6) and Reset View = ResetView on the widget. With a default action
  QToolButton::nextCheckState triggers the action instead of toggling, so a checkable button shows only what the sync
  sets: **Pick Edge is never checked** (the sync does not touch +0x68) [D, Qt 5.15 source].
- The Display combo lists the tool's preview modes (+0x238 count, +0x240 entries of 0x3c0, the name at +0x10) and is
  built only with more than one; its slot 0x180289f40 sets DAT_1824c9818 and re-renders the preview. The Layer combo's
  slot 0x180289fc0 maps the index through the 5-entry table 0x18227ba60/68 to the tools-vis string DAT_1824c9820.
- Window: flags 0xa008001 = Window | WindowMaximizeButtonHint | CustomizeWindowHint | WindowCloseButtonHint (title,
  maximize, close). Closing it is **Finish** [D] (2026-12-11; was [I] "no close handler, the tool stays active",
  which was wrong): CQToolFastTexturePopup's QWidget vtable 0x181e274c8 overrides slot 30 (closeEvent, between the
  resizeEvent and contextMenuEvent import thunks) with 0x180289cb0 = `mov rcx, [rcx+0x38]; jmp 0x18032fbb0`, the tool's
  Finish ("Fast Texture" record, Apply, SetActiveTool(previous)); the event is left accepted, so the window closes.
  Port: FastTexturePopup's close button → `popupCloseEvent` (fast-texture-tool.ts); test fast-texture.test.ts. resize(735, 880) is below the layout's minimum width (779 with Hammer's font, §6.1), so the window opens at that
  minimum (QLayout SetDefaultConstraint) [D].
- Shown 0x180289cc0: rect copied, the rect flag set, preview 0x18028fac0, data 0x18028eea0, activateWindow + focus on
  the widget, sync, then setGeometry(kept) or (none kept) moved so that its frame is centred on QCursor::pos (each axis
  max(0, ·)); show, raise; camera frame 0x18133fae0 → 0x18133f800 on min(rect.min, 0)–max(rect.max, 1) **in uv, not
  × d**, margin 8, mode 0.
- Sync 0x18028a100: the mode buttons, axis radios, flips, scale radios (disabled in mode 4); tiling enabled when
  mode ≠ 4 and scale ≠ 0; repeat text QString::number(repeat, 'f', 3); repeat slider = repeat × 8; inset edits
  "%1", enabled when scale ≠ 1 and mode ≠ 4. The tiling enable goes to the two radios and the repeat edit **twice**:
  the repeat slider (+0xc8) is never disabled [D].

### 6.1 Widget details (Qt 5.15.2 under CQSource2Style) [D]

The browser draws the popup with the app's dialog controls (fieldset group boxes, `Btn` with `checked`, `RadioField`,
`CheckField`, `CommitEdit`, range inputs, a `field` select), as every ported window does; it keeps the groups, their
order, the fixed widths and the wiring. What the binaries say about the Qt widgets, for reference:
- Command buttons (0x180289b80): QToolButton, setSizePolicy(Minimum, Fixed); the default action has text and no icon
  (0x181313000 mode 2: setText, setToolTip), so they are ToolButtonTextOnly and fill their column; the fixed-width
  ones (120, 70) are centred in it.
- Layout: window VBox (margins 2, spacing 5); Mapping and Inset VBoxes spacing 3, and the inset rows' HBoxes inherit
  3 (qSmartSpacing takes the parent layout's spacing). With Hammer's font the layout's minimum width is 779, so
  resize(735, 880) opens 779 wide.
- "Layer:" label: setAlignment(AlignRight) drops the vertical centring, so Qt draws its text at the top.
- CQSource2Style::subControlRect 0x1805a6de0 (toolframework2 vf26): for CC_ComboBox / SC_ComboBoxEditField it grows
  the base rect by 1 px at the top and 2 px at the bottom [D, disassembly].
- Sliders: QSlider emits sliderPressed only for a press on the handle (or a middle press); a left press on the
  groove pages by 10 without it. The browser's range input calls the press slot on every pointer press [E].

## 7. UV widget CQUVWidget [D]

Canvas coordinates = uv × (d0, d4), (d0, d4) the preview aspect (the larger side 1). Bindings in
ToolFastTexture_UVWidget (hammer.json). Hit test 0x18028dc40: 2 none (DrawRectangle held or no rect), 1 in World
scale, else ±4 px on the screen rect: corners 8 (u0v0) 9 (u1v0) 10 (u0v1) 11 (u1v1), edges 4 v0, 5 v1, 6 u0,
7 u1, inside 3. Edge table 0x18227b780 [vmin, vmax, umin, umax]. Drag 0x18028df30 / 0x18028dff0 / 0x18028e710,
anchor 0x18028f2b0 (a rect corner within 20 px, else the nearest corner or face vertex), PickEdge 0x18028ea70,
edge hover 0x18028f830 (0x180bf6690 point–segment distance, 1e-5 degenerate), PickRectangle 0x180332980
(hotspot 0x180b26560, smallest edge distance among the containing rectangles of set 0). Paint vf27: background,
grid (spacing doubled to ≥ 8 px), tile lines and axes, hotspot rects, face polygons, mapping rect, anchor,
hovered edge — colours in `UVCanvas` (features/fast-texture/uv-paint.ts).

## 8. 2D camera C2DCanvasCamera [D]

Widget ctor 0x18133fd30: zoom 0.002 (canvas units per px), min 0.0001, max 0.02, step 0.0001, exponent 0.2.
Pan 0x18133f3e0, wheel 0x18133fe00, mouse zoom 0x18133f4f0, frame 0x18133f800, recenter 0x18133f470 — the port is
`features/fast-texture/uv-camera.ts`, its header has the formulas.

## 9. Browser port notes

- `features/fast-texture/`: tool (`fast-texture-tool.ts`), compute (`fast-texture-compute.ts`), pins, hotspots, edit
  commands, store, commands (`fast-texture-commands.ts`, registered from `app/register-commands.ts`), widget state
  (`uv-widget.ts`), camera (`uv-camera.ts`), paint (`uv-paint.ts`), popup (`components/`).
- Bind chain [D 2026-12-23]: CollectFocusChainTargets 0x18130c5f0 walks the QObject parents. The widget holds
  `2DCanvasCamera` (0x18133ee20) and in front of it `ToolFastTexture_UVWidget` (0x180287f5f); the popup 0x180287cc0
  registers no target of its own; its parent, the main window, holds the session's tool proxy (Activate 0x180137827),
  the session (vf48 0x1801cdf86) and the app (0x18148ca50), in this order, since 0x181305ea0 puts a new target at the
  front. So: `ToolFastTexture_UVWidget 2DCanvasCamera` + the main window's `ToolFastTexture HammerEditorSession
  HammerApp` + `GlobalHotkeys` (`shellChain()`); with the popup focused, the main window's part alone.
- Drag and PickEdge are both on the left button and never match together [D 2026-12-23]: the command table
  0x18028ae0d gives Drag and the four nudges the bind flag 1 (cmd+0x20), CancelPickEdge and PickEdge 2, and
  CQUVWidget::GetBindFlags (target vtable 0x181e271d8 slot 4 = 0x1800b0d80) returns the mode +0x108 (1 normal, 2 pick
  edge). So a click in normal mode leaves the pins alone, Esc in normal mode reaches the tool's Cancel, and in pick
  mode nothing drags or nudges.
- The bind manager's mouse delta is in device px; pan divides by the dpr (0x18133f3e0) [D]; the port's pointer
  deltas are CSS px and are used as they are for pan, × dpr for the mouse zoom.
- The viewport draw (vf2: the session faces with flags 0x22 + the overlay bit) is the face selection's own draw: the
  selection mode stays Faces and the selection holds the session's faces, so `MeshNode`'s outline draws them. Not the
  fill [D 2026-12-23]: vf2 0x1803302b0 passes 0x1808fa040 the outline colour the face tool's vf2 (0x1803805a4 →
  0x18091f690) passes, the same flags 0x22 + the overlay setting (+0xe8), but the fill colour 0 (alpha 0), so with the
  overlay on no fill is seen while this tool is active: the fill (0x1808fa040, render mode 0x1c = selection_overlay.vmat)
  outputs the vertex colour as it is, and its blend by alpha is what shows the usual fill at 46/255.
- **The preview** [D 2026-12-25] (0x18028fac0 → AssetPreviewSystem DAT_182737c00 vf 0x98 = assetpreview 20261124 0x180025f20, the
  material thumbnail's renderer; port `models/material-preview-render.ts`, drawn in a worker):
  - Size: the material's representative texture (IMaterial2 vf 0xa8; 1024 x 1024 without one), scaled down, never up, to fit
    g_pRenderDevice vf 0x518 (rendersystemdx11 0x180032150: the largest width and the largest height of all displays; a page
    knows the display it is on), truncated. +0xd0 / +0xd4 are the shares of the longer side.
  - View attributes: DisableDisplacementMapping (0xc3abfb2d) = 1, which the port's programs have no tessellation for; 0xcfa6d9df = 1:
    0x18001b80c skips the material's PreviewModel, so it is always the plane; the **Layer combo** as a one-hot vec4 0x155f48a5:
    0x18001b570 hands it to the plane object (0x1806d04a0, +0xf4 set, +0xf8 the vec4), whose mesh 0x1806d1590 then writes it as
    VertexPaintBlendParams of every vertex (0x1806d19ef) instead of the five bands (tools/re/assetpreview/plane_emu.py "layers").
    So Layer n shows layer n over the whole tile and All Layers the bands.
  - The camera is the thumbnail's (0x1806da5a0 mode 2, FOV 30 across), given the picture's own width and height.
  - A material the renderer has no program for shows its colour texture (`/thumb`) [browser].
  - The Display combo has one entry (Standard), so, as in Hammer with one entry, it is not built.
- Chart triangles: each face through the meshutils triangulator (0x180d25020) against its Newell normal, the port's
  `triangulatePolygon` (lib/mesh/polygon-contains.ts) [D, §5].
