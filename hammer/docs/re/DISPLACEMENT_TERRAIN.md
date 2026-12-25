# Displacement tool (13) and Terrain tool (31): port-grade RE

hammer.dll build 20261112 (Ghidra / ReVa project "hammer"; addresses are 20261112, see ghidra-build-mismatch). Read
2026-12-05. Tags: [D] read in a decompile or disassembly, [I] inferred. Tool offsets are CToolMeshDisplacement-relative
unless marked `sc+` (the sculptor at tool+0x2d0).

Port:
- `web/src/lib/mesh/`: `sculpt-falloff.ts` (§2.1), `sculpt-ops.ts` (§2.4), `sculpt-gather.ts` (§2.3),
  `sculpt-smooth.ts` (§2.5), `displacement-sculptor.ts` (§2.2), `adapt-faces.ts` (§2.6), `sculpt-brush.ts`
  (average normal, ring rays; §1.5).
- `web/src/features/displacement/`: `displacement-store.ts` (ctor defaults, persistence; §1.6), `disp-ops.ts` (op table,
  dab mapping, ring; §1.0 / §1.5), `disp-hover.ts` (pick, hover, ring; §1.3 / §1.5), `disp-sculptor.ts` (press / drag / end,
  AdjustRadius, Mode*, Pick / ResetNormal; §1.7), `displacement-commands.ts`, `disp-view-commands.ts`, `disp-space.ts`,
  `components/` (panel §1.8, overlay and text §1.9).
- Terrain: absent in CS2 (§3), so `config/tools.ts` keeps tool 31 without a command.

## Status

| item | status |
| --- | --- |
| Modes, effective op, modifiers (FUN_1802eaee0) | done [D] |
| Dab parameter mapping, pen pressure, stroke steps (FUN_1802ebf30) | done [D] |
| Sculptor dab: substeps, gather, plane offset, ops, smooth pass, refresh (FUN_180187b30) | done [D] |
| Ops push / erase / flatten×3 / move / pinch / inflate, extents | done [D], float32 order kept, doubles in JS |
| Flood fill + corner cache + box test (FUN_1808d40e0, FUN_18018b750 / baf0, 0x180bfe810) | done [D], including the neighbour test FUN_1808dfac0(f, 7, 1) |
| Smooth target kernel (FUN_180cf7760, 0x180d04280, 0x180d04070, 0x180cf68f0, 0x180d01d30) | done [D] |
| Falloff LUT (FUN_1801866d0), presets, curve image (FUN_180270710) | done [D] |
| End of stroke: AdaptFacesToDisplacement (0x180cf4480, 0x180d04750) | done [D] |
| Hover (FUN_1802eb460), pick (FUN_1802eb040: meshes only, instance targets skipped, nearest first), average normal (FUN_180186c60) | done [D]; camera focus call FUN_1814a7130 done |
| Ring (FUN_1802ec2c0) and projection (FUN_1801878e0 → 0x1808e9520) | done [D]; projection traces the mesh's raytrace triangles near the ring |
| Render vf2: arrow / cone / sphere, ring 3 px + dashed, highlight, text | done; arrow sized per frame (s at P), dashes 16 px on screen through `PatternLines` |
| Panel (16 slots, clamps, enables, flatten-combo index bug kept) | done [D]; mode buttons use the plain icons only (no `_activated` strings for them in the DLL) |
| Cursor per op (vf51 0x1802eadb0, 14 QCursors via FUN_181343610 / 0x1813434a0) | done [D] (`disp-cursor.ts`, the Block tool's recolour loader shared in `utils/tool-cursor.ts`) |
| No object manipulator while the tool is active (its vtable draws only the brush, §1.9.2) | done (Scene.tsx hides the object gizmos as for Paint / Block) |
| Persistence: DisplacementBrushSettings.<Mode>.NormalMode | done [D] (browser local storage) |
| Commands: Paint / AdjustRadius / modifiers / Mode* / PickNormal / ResetNormal / DropTool | done [D] (phases from bindings.json: Paint 0 / 2 / 6) |
| Undo: "Paint Displacement", one chain per stroke | done |
| .vmap data | already ported (`lib/vmap/subdivision-writer.ts`, `mesh-extras.ts`): the tool writes only the `displacement:0` samples and, at stroke end, vertex positions |
| Terrain tool (31) | absent in CS2 [D] (§3); nothing to port |

**Drag-time dab [D].** The Paint descriptor's std::function slots are begin +0x40 (0x1802ea3e0), drag-move +0xc0
(0x1802ea610, the handler Ghidra names a release) and end +0x1c0 (0x1802ea760). So every mouse move during a stroke is
hover(0) + a dab with p = 1 + ring; the end clears the op, runs AdaptFacesToDisplacement on the stroke's faces
(0x180cf4480 with sc+0xdf8 / +0xdf0), FUN_1808e0630, the mesh update and FUN_1808ccfd0, and empties the cache.

**Headless Edge check (2026-12-05, own vite on :5361, cache_zoo).** Mesh 27183's top face (256×128) at subdivision
level 3, the 3D view aimed at it, real CDP mouse events: the hover finds the face and builds a 32-point ring; one
LMouse stroke latches op 1, displaces 214 samples mid-stroke (max 42.8 units) and 320 at the end, AdaptFaces moves 3
cage vertices, the undo list gains one "Paint Displacement", and undo restores zero displacement. Found and fixed on
the way: the selected object's translate gizmo stayed hot under the tool and took the press. The image cursors fall
back to `crosshair` on a worktree without `public/game` (same as the Block tool cursor).

**Brush render fixes (2026-12-05, own vite on :5361, sample map).** vf2 recomputes s (the world size of 80 px at the
centre) every time it draws; the port computed it only when the hover changed, so the arrow grew and shrank while
the camera zoomed without a mouse move. The arrow is now built in units of s and its group is scaled by s in
`useFrame` (allocation-free): two zoom steps gave scale / camera distance 0.2636 at both 316 and 256 units. The
ring's dashed pass (render mode 10, line pattern 1) now draws through `PatternLines` (16 px dash / gap measured on
screen from each segment's first point, no z-test) instead of drei's world-unit dashes. The Selected Objects
highlight subscribed to `s.nodes` and rebuilt (and leaked) the triangles of every highlighted mesh on any store
change, i.e. every dab and every mouse move; it now selects only the face set's nodes (`useShallow`), builds one
memoized geometry per node keyed by the node, and disposes it: moving a node outside the set rebuilt nothing,
moving one in the set rebuilt only its geometry.

**Chrome check (2026-12-05, Claude in Chrome, own vite on :5361).** Same setup in a new tab: the hover shows the yellow
ring and arrow on the face; two LMouse drags give two "Paint Displacement" entries and 320 displaced samples (max 30.4);
in Wireframe the subdivided face shows the raised bump. The lit view of this white unlit material shows no shading, so
the bump is visible only from the side or in Wireframe there.

## 2. The sculptor (tool+0x2d0)

Fields: sc+0 document, +8 the CMapMesh the stroke locked (the first dab sets it, FUN_1808cbce0; a dab on another mesh
returns), +0x10 open byte, +0x14 state (0 idle, 1 painting), +0x18 the last point, +0x24 plane offset, +0x28 float[512]
LUT, +0x830 the corner cache, +0xdf0 / +0xdf8 the stroke's face list.

### 2.1 Falloff LUT FUN_1801866d0 [D]
See §1.4 (same text): cubic Bézier through (0,0), (inW, inSlope), (1−outW, 1−outSlope), (1,1), each
clamped to [0, 1], 4096 float steps of t += fround(1/4095), table[(int)(x·511)] = y, then table[0] = 0, table[511] = 1;
slots no step lands on keep their old value (the table is rebuilt in place). Every op reads
`lut[(int)((1 − √d² / R)·511)]`.

### 2.2 One dab FUN_180187b30(sc, face, cur, R, N, T, bf, op, s, p10, p11, p12, steps, iters, p15) [D]
- Returns unless the face handle is valid and op ≠ 0; state must be < 2 (else Warning "Attempted to perform %s
  operation while already performing a %s operation.").
- Open → state 1, open 0, `UndoRecordStateWithDesc(…, "Paint Displacement")` + MarkElement.
- prev = (state before was 1) ? sc+0x18 : cur; sc+0x18 = cur.
- Points (cur, prev, T) through the inverse node matrix (0x180bfa9b0 + 0x180bfde00), directions (N, bf) through
  0x180bfcfa0. R is used as is (mesh units).
- N_sub = clamp((int)(|cur − prev| / R · steps), 1, 64); centre_i = prev + (cur − prev)·i/N_sub, i = 1…N_sub.
- Pass 1 per substep: FUN_18018b750(sc, face, centre_i, R, normalCheck = op ≠ 8) → corners; the unique corners
  (local_7b0) and the unique faces of those corners (local_7c0; 0x180cc2900 is the half-edge's face) are collected,
  and new faces are appended to the stroke list (sc+0xdf0).
- Pass 2 per substep:
  - plane offset: p10 == 0 → +0x24 = p11; else when (state before ≠ 1 || p12): min = max = 0, FUN_18018b2b0 over the
    substep's corners folds dot(B − T, N) of first-touch samples with |centre − B|² < R²; +0x24 = min(R,
    |p10|·(p10 < 0 ? min : max) + p11).
  - per corner: op 1 push(−N), 2 push(N), 3 erase, 5/6/7 flatten(mode op−5, offset +0x24), 8 move(T), 9 pinch(prev, N,
    p11), 10 inflate(p11); 4 has no op.
- If iters > 0: smooth pass FUN_180189310(corners, iters, s, centre = cur, R, bf, n = p15 ? 0 : N).
- FUN_1808d5810(faces, n, 1) (the port's `refreshSubdivision`) and the mesh's vf 0x760 redraw.

### 2.3 What a dab touches [D]
- FUN_1808d40e0(mesh, start, centre, R, normalCheck, out faces, out dists): depth-first from the start face over
  each half-edge's twin face; the neighbour must pass FUN_1808dfac0(face, 7, 1) (below), be unvisited, and (normalCheck) not
  have dot(its Newell normal, the start face's) < −0.5. The shared edge's polyline: d03c30 says the corner has no level
  → the cage segment; else 0x180d04070(corner A, row 0) then 0x180d04070(corner B, column 0) written from index m−1
  (over the midpoint), so one segment jumps across. Accepted when the minimum closest-point distance² (0x180bf5f00)
  is ≤ (1.1·R)²; dist = √ of it. The visited set is an RB tree keyed by the face handle: the output is in handle order.
- FUN_1808dfac0(mesh, face, mask, checkMaterial) [D]: false for an invalid or freed handle (low 22 bits 0x3fffff, past
  the table at +0xa0, generation bits differ, dense index −1); false when the face's flags stream (+0x2fda, read only
  when that stream exists) & mask ≠ 0; with checkMaterial, the face's material index (stream +0x2fbc, −1 when it is
  missing or out of +0x34a0) goes through FUN_180ccf5b0(mesh, i): i < slot count (+0x3448) and the slot flag word
  (+0x3450 entry·0x10 + 8) & 5 == 0, i.e. the slot is not hidden by UpdateMaterialVisibility (TOOLBAR.md: bit 1
  hidden, bit 4 hidden blocklight). The flood passes mask 7, checkMaterial 1. Port: `faceFlagsOk` (lib) and
  `dispFaceOk` (`features/displacement/disp-face-ok.ts`, `slotHidden` in material-filter.ts); the start face is not
  tested.
- FUN_18018b750: per output face, from its first half-edge (the port's loop corner 1) round the loop, FUN_18018baf0:
  first sight makes the cache entry {A undisplaced, B displaced, C normals} from 0x180d03d80 plus the AABB of B; the
  corner counts when 0x180bfe810(box, centre, R) (squared box distance < max(R², FLT_MIN)).

### 2.4 The ops [D]
Common: skip unless |centre − B|² < R² (move: ≤); f = lut(that distance); f = 0 when dot(C, bf) < −0.1. `cur` is the
corner's current displaced grid (0x180d03d80), written back with 0x180d082f0 (disp = inverse(frame)·(grid − A)).
- 0x180188a80 push: t = max(0, 1 − |cur − B|/R); w = t²·f·s; cur += (R·dir)·w.
- 0x180188e60 erase: v = A − cur, L = |v|; L < 1 → cur = A; else t as push, cur += (v/L)·min(L, R)·t²·f·s.
- 0x180189b40 flatten: w = clamp(s, 0, 1)·f; dd = dot(cur − (N·off + T), N) (z + y + x order); mode 2: dd ≤ 0 → 0;
  mode 1: dd ≥ 0 → 0; cur = ((cur − N·dd) − cur)·w + cur.
- 0x180189f80 move: d = T − centre; cur = ((d + B) − B)·(f·s) + B.
- 0x18018a8e0 pinch: u = unit(centre − prev) (skip if |…| < 0.0001); a = min(|dot(cur − centre, u)|/R, 1);
  w = (1 − a)²·f·s; sc = dot(cur, u) − dot(prev, u); cur = ((((u·sc + prev) − cur)·0.9 + cur + p11·N) − cur)·w + cur.
- 0x18018aea0 inflate: skip when p11 == 0; t = max(0, 1 − |cur − B|/p11); cur += (p11·C)·t²·f·s.
- Arithmetic [D] (2026-12-23): float32, each step rounded. The sphere test sums dy² + dx² + dz²; every dot product and the
  moved distance |cur − B| sum z + y + x. Substep i's centre is ((1/N)·d)·i + prev (0x180188520), so the last one need not
  equal the brush point. `tools/re/paint/sculpt_emu.py` runs the seven ops, the extents pass and the smooth sample loop of
  the dll in unicorn; `sculpt-ops.test.ts` compares bit for bit. The port's frames, corner grids and smoothed targets
  (0x180cf8690, 0x180cf7760, subdivision-frame.ts) are still computed in double and rounded at the end.

### 2.5 Smooth
FUN_180189310: per iteration, every corner's target grid (FUN_180cf7760) first, then per corner each sample with
|cur − centre|² ≤ R² (the current grid, not B) moves by w = clamp(s, 0, 1)·f (f from the distance to cur, C for the
backface test): n ≠ 0 → k = dot(target − cur, n)/|n|², cur = ((n·k + cur) − cur)·w + cur; else cur = (target − cur)·w
+ cur. The kernel is in "Displacement smooth target" below.

### 2.6 AdaptFacesToDisplacement 0x180cf4480 [D]
CPolygonMeshOperation "AdaptFacesToDisplacement" (flag 0, record 1). Vertices of the stroke's faces (0x180cbef90),
faces round them (0x180cb8610); every corner of those faces keeps its displaced grid; each vertex's new position is
0x180d04750(v) (the first non-open face walking twin(out(v)), twin(next(h)): vertex + frame·disp[corner][0] when the
block exists, else the vertex); all positions computed, then written; faces round the vertices flagged 4
(0x180ccf9e0); every kept grid written back against the new cage (0x180d082f0). EndOperation's vf10 refreshes the
flag-4 faces (corner normals, 0x1808d5810). The port runs it on the local mesh and maps the vertices back to display
space.

## Open items (each with its blocker)

Settled 2026-12-05 (ReVa on 8081, build 20261112):
- Flood start-face distance [D]: FUN_1808d40e0 inserts the start face into its visited RB tree as {handle, local_6a8
  = 0} (FUN_1800c12d0 copies 24 bytes into the 0x28-byte node: key at +0x10, value at +0x20), and the distance
  output reads node +0x20. So 0, as the port had it.
- Mesh pick [D]: FUN_180860620(world, FUN_18087f050, list, "CMapMesh", 4) walks the world recursively;
  FUN_18087f050 only appends; class "CMapMesh" (vf 0x3c0 IsKindOf); flag 4 skips any node with instance-target
  referrers (0x180864c00(n, 0) ≥ 1, the CollectRenderables / world hit-test test) together with its subtree. Only
  those meshes are added to the trace (mesh+0xd8 vf0), so nothing else can block the brush; FUN_181429f90 lists
  the hits and std::sorts them ascending by hit+0x14 (nearest first). Port: `pickMesh` skips non-mesh nodes and
  meshes inside instance targets (`insideAnyTarget`) instead of stopping at them. Hidden meshes: CMapMesh's
  +0xd8 vf0 0x1808edf50 adds nothing without +0x370 (the visibility state), as the port's trace, which holds only drawn
  objects.
- Move+Reverse fallback axis FUN_181422400 = the camera's up vector [D] (SELECTION.md §8); the port already used it.
- Arrow render mode [D]: nothing is pushed, so the context's base mode applies: the CToolRenderContext ctor
  FUN_18140e900 sets +0x264 = view host vf 0x10 (CMapView GetRenderFlags: 3D 0x1b, table flags 0): opaque,
  depth-tested, back faces culled, unlit, default width (1). The cone is now built as 0x181413f60 builds it
  (`coneTris` from the Paint arrow: 16 sides, cap fan shaded by flatShade). The sphere is 0x181419250's own 12 × 12
  (`viewport/sphere-tris.ts`; 11 × 11 quads, poles on z), here, in the paint brush and in the transform pins.
- Ring dashes: 16 px on screen through `PatternLines` (see "Brush render fixes").

Closed since:
- FUN_1814a7130(view+0x500, camPos + fwd·k) [D, ported: `disp-hover.ts` onAxis, `camera-drag.ts` setTargetPoint]: on the view's CBindableCamera, when perspective
  (camera +0x918 ≠ −1): d = min(|cameraPos − p|, 100000) is written to +0xd50 (the orbit distance
  MouseControlCamera3D uses) and +0xd54 (ZoomCamera*'s dolly step, 0.1·clamp(d, 1, 1e5) per wheel step; APP.md
  CBindableCamera), then FUN_181422f90(camera, 1.0). So while the tool hovers, the wheel dolly and orbit scale with
  the hover depth. With no mesh under the
  cursor posA is the zero the hover starts with (0x1802eb040 writes nothing), so the distance is |camPos · fwd|.
- The polyline 0x1814170f0 gives each segment its own first point for the line pattern [D, 2026-12-10]: per
  segment (closed: last → first, then i−1 → i) it appends two 56-byte line vertices through the builder's vf 0x20
  (count 2), each holding position, normal (0,0,1) unless one is passed, **the segment's first point** (both
  vertices), the tangent (1,0,1 …) and colour ctx+0xc4: the same layout as the single line 0x181415c40. The
  tools_wireframe pattern measures from that point, so the dashed ring restarts its 16 px dash at every ring point.
  Port already matched (`PatternLines`, one segment per ring step).
- CPolyFaceSelectionSet::vf29 0x18091cc80 conversion per selection mode [D] (2026-12-11; was [I]: the port took the
  selected faces, else every face of the selected objects). vf21 builds the set (ctor 0x18091b830, vtable 0x181775568)
  and calls vf29(set, the current mode's set 0x18089dc40, 1): faces → items copied (0x1800be360); vertices → faces
  around the selected vertices with hit counts (0x180cb8610 → 0x180cb7dd0), kept when count == corner count
  (0x180ca3af0 → 0x1808c6700), added by 0x180922b70 mode 2 (drops faces failing 0x1808dfac0(face, 3, 1)); edges → the
  faces on both sides of each selected edge counted (0x180cb62c0 → 0x180cb7150, two increments per edge), same keep
  rule; objects → CObjectSelectionSet vf14 0x180935350 (the list as is) → vf7 0x180923280: each CMapMesh's
  faces in handle order passing 0x1808dfac0, then the same for the node's children (+0x1f8 / +0x200) at every depth
  (0x180922ee0, recursive; 2026-12-23, the note said no children: true of vf14's list, not of vf7); any other type adds nothing. Port: displacement-commands.ts
  selectionFaces (test disp-face-set.test.ts).
- The smooth kernel's stale-buffer quirk when a same-face fetch fails (non-uniform face): the port keeps the previous
  line and weight, starting from zeros with weight 0 (Hammer: uninitialised).
- (Scaled meshes: closed. The renderer builds the subdivided surface in mesh space too, `lib/mesh/subdivision-node.ts`.)


## 1. The tool (CToolMeshDisplacement): tables, render, hover, ctor, panel, commands

Tags: [D] read in a decompile or disassembly, [I] inferred. Offsets are **tool-relative** (tool = CToolMeshDisplacement*)
unless marked `ui+` (CQToolMeshDisplacementUI*) or `sc+` (the sculptor object at tool+0x2d0).
The render vf2 gets `this = tool+0x10`; its offsets were converted (decompile offset + 0x10).
Colour words are RGBA bytes in memory order: dword 0xAABBGGRR, so 0xff00ffff = (255,255,0,255).

Sources: dec/*.c in the (RE scratchpad), plus new decompiles in (RE scratchpad)/tr/ (0x1802e9300 ctor, 0x180bf5770 basis,
0x180847900/0x18084b980 settings, 0x1808e9520 mesh ray batch, 0x1802705f0, 0x180270b10, 0x18091f690, 0x1808fa040,
0x180d03b60, 0x180cc2c40, CPolyFaceSelectionSet::vf29 0x18091cc80).

---------------------------------------------------------------------------------------------------------------------
### 1.0 Mode / op / modifier tables, cursor

#### 1.0.1 Mode (tool+0xf8) [D]
0 PushPull, 1 Flatten, 2 Move, 3 Clay, 4 Smooth, 5 Erase, 6 Pinch, 7 Inflate.
Settings / mode keys (table 0x18227b930, stride 0x20 `{int id, char* key, char* display, char* ""}`):
"PushPull"/"Push-Pull", "Flatten", "Move", "Clay", "Smooth", "Erase", "Pinch", "Inflate".
Panel mode buttons (table 0x182280238, stride 0x28 `{name, icon, flags 0x101, int mode, ...}`), in button order:
Push Pull(0), Flatten(1), Move(2), Inflate(7), Clay(3), Pinch(6), Erase(5), Smooth(4). ui+0xb0..0xe8 hold the 8 buttons;
FUN_180270b10(ui, mode) checks the one whose descriptor mode == tool mode (signals blocked around it).

#### 1.0.2 Bind modifiers (FUN_1813069d0(tool, k) → InputBindManager query) [D order from bind dump 0x1802e7ee1]
k=0 "SmoothModifier", k=1 "EraseModifer" (sic), k=2 "ReverseModifier".

#### 1.0.3 Effective op, FUN_1802eaee0(tool) [D]
```
if mod(1) return 4            // Erase modifier wins
if mod(0) return 3            // Smooth modifier
r = mod(2) ? 1 : 0            // Reverse
switch mode:
 0 PushPull: return 1 + r                 // 1 push (raise), 2 pull (lower)
 1 Flatten : fm = tool+0x104
             fm==1 (Raise) → 6 + r        // 6 / 7
             fm==2 (Lower) → 7 - r        // (r^1)+6: 7 / 6
             else (Center) → 5 + 2r       // 5 / 7
 2 Move    : 10 + r
 3 Clay    : 8 + r
 4 Smooth  : 3
 5 Erase   : 4
 6 Pinch   : 12 + r
 7 Inflate : 14
 default   : 0
```
tool+0xfc holds the op latched at Paint press (0 = no stroke). Everything that wants "the op" uses
`op = tool+0xfc ? tool+0xfc : FUN_1802eaee0(tool)` (live modifiers while hovering).

Flatten mode combo item data [D 0x18026f340]: "Center"=0, "Lower"=2, "Raise"=1 (display order Center, Lower, Raise).
NB [D]: the panel sync FUN_180270d00 calls `setCurrentIndex(flattenCombo, tool+0x104)` using the *value* as the
index, so value 1 (Raise) shows "Lower" and value 2 shows "Raise" after a resync. Hammer bug; keep 1:1 or flag it.

#### 1.0.4 Cursor per op, vf51 0x1802eadb0 [D] (QCursor slots filled in the ctor from game:tools/images/hammer/*.png)
| op | cursor field | image |
|---|---|---|
| 0 / default | +0x1130 | displacement_crosshair.png |
| 1 | +0x1138 | displacement_raise.png |
| 2 | +0x1140 | displacement_lower.png |
| 3 | +0x1148 | displacement_smooth.png |
| 4 | +0x1150 | displacement_erase.png |
| 5 | +0x1158 | displacement_flatten.png |
| 6 | +0x1160 | displacement_flatten_raise.png |
| 7 | +0x1168 | displacement_flatten_lower.png |
| 8 | +0x1170 | displacement_clay.png |
| 9 | +0x1178 | displacement_clay_lower.png |
| 10, 11 | +0x1180 | displacement_move.png |
| 12 | +0x1188 | displacement_pinch.png |
| 13 | +0x1190 | displacement_pinch_lower.png |
| 14 | +0x1198 | displacement_inflate.png |

---------------------------------------------------------------------------------------------------------------------
### 1.9 Render

#### 1.9.1 vf2 0x1802ec8c0 (IToolRenderCallbacks, vtable 0x181e33d08 slot 2, this = tool+0x10) [D]
Whole body runs only when `ctx+0x40 == 5` (pass 5) **and** `!FUN_18141e220(ctx)` (not an orthographic view, see
CLIPPER.md §7). So nothing is drawn in 2D views, and nothing in the screen pass 4 (the text is drawn in pass 5 too).

1. **Selected-objects highlight**: if tool+0x17a4 (Selected Objects) && tool+0x17a5 (Highlight):
   `FUN_18091f690(faceSet tool+0x17a8, ctx, flags 1)`. It is a CPolyFaceSelectionSet; flags 1 → per mesh
   0x1808fa040 bit 0 only: faces filled, render mode `(1&8|0xe0)>>3 = 0x1c`, colour = FUN_180847550(g_HammerSettings,
   DAT_1824c95c0, DAT_1824c956c) = the SelectionOverlay colour with its overlay alpha (TOOLBAR.md: round(0.18·255)).
   No edge pass (bit 1 not set). Debug extra when `[0x1824ccc58]+0x58`.
2. `P = tool+0x27c` (brush centre), `n = tool+0x2b8` (stroke normal).
   `s = FUN_1806b79f0(view = ctx+0x30, px = [0x1824c2048]+0x58 (hammer_gizmo_axis_length, 80), P)` — world size of
   that many Hammer px at P (port: `worldSizeOfPx`, PAINT.md §1).
3. `op` as §1.0.3. `smooth = (tool+0x100 == 2) || op == 3 || mode == 4`.
   `t = smooth ? tool+0x108 (smooth amount) : strength[mode] (tool+0x114+mode*0x28)`.
   float32, this order:
   ```
   head = s * 0.25
   len  = (s*2.0 - s*0.75) * t + s*0.75
   ```
4. Only if the hover handle `tool+0x1110` is valid (FUN_180925520: mesh != 0 and face handle alive):
   - `tip = n*len + P` (per component `n.c*len + P.c`), `cap = n*head + tip`.
   - Default: line `P → tip`; cone base `tip`, apex `cap`.
   - Reversed ops `op ∈ {2, 9, 13}` (bitmask 0x2204: pull, clay-lower, pinch-lower):
     `b = P + n*head` (per component `P.c + n.c*head`); line `b → tip`; cone base `b`, apex `P`
     (sphere centre is `b` too in this case).
   - Colour `c = 0xff00ffff` (yellow, opaque); `c = 0xff2020ff` ((255,32,32) red) when tool+0x10c (picked normal) is set.
     Both are the two dwords at 0x181e33ae8 (+0 red, +4 yellow).
   - `SetColor(c)` (0x18141fdb0); line 0x181415c20(ctx, a, b) in the current render mode/width (no push, default
     width) [D]; the pass-5 default mode is the context ctor's, +0x264 = view host vf 0x10 (0x18140ea8a / 0x18140ea94; see "Arrow
     render mode") [D 2026-12-23].
   - smooth → sphere 0x181419250(ctx, base, radius `((s*0.25)*0.4)*1.2` = 0.12s, 12, 12, c).
     else → cone 0x181413f60(ctx, base, apex, radius `(s*0.25)*0.4` = 0.1s, 16 segments, capColour c, sideColour c,
     cap 1, mode 0) (geometry as PAINT.md §1).
   - Ring: `SetColor(0xff00ffff)` (DAT_181e33aec), PushRenderMode 3 (flags 0x01: wire material, depth tested),
     line width 3.0 (0x40400000), polyline 0x1814170f0(ctx, count tool+0x11a0, points tool+0x11a4 (vec3[128]),
     normal tool+0x2b8, closed 1); width 0; pop.
     Then PushRenderMode 10 (flags 0x91: no z-test + PatternType → 16 px dash / 16 px gap, BLOCK_TOOL.md §5.1),
     same polyline at default width; pop. So: solid 3 px yellow ring where visible, dashed 1 px yellow through geometry.
5. Text (independent of the hover handle): if `tool+0x100 != 0` (AdjustRadius drag active) and `view = ctx+0x30`
   exists: `(sx, sy) = view->vf 0x38(P)` (world → screen).
   - `iR = (tool+0x100 == 2 && tool+0x1d5 /*Smooth.saveRadius*/) ? 4 : mode`.
   - `"Radius: %.0f"` of `radius[iR]` (tool+0x110+iR*0x28) at `(sx+4, sy+4)`.
   - `(tool+0x100 == 2 || mode == 4)` → `"Smooth Amount: %.2f"` of tool+0x108, else `"Strength: %.2f"` of
     strength[iR] (iR == mode here), at `(sx+4, sy+18)`.
   - Colour 0xffffffff, FUN_181418ca0 (left edge at x, vertically centred, BLOCK_TOOL.md §5.2).

#### 1.9.2 vf51 0x1802eadb0 — cursor (§1.0.4), not a draw [D]. No other vfunc draws; no status-bar override in the
vtable (slots 0..66 listed, only 0,5,9,14,15,21,23,44,51,62 are tool-specific) [D].

#### 1.5.2 Ring builder FUN_1802ec2c0(tool, project) [D, disasm-checked constants]
```
op = tool+0xfc ? tool+0xfc : eaee0()
R  = ((tool+0x100==2 || op==3 || mode==4) && tool+0x1d5) ? tool+0x1b0 /*Smooth radius*/ : radius[mode]
u  = clamp((R - 64.0) / 960.0, 0, 1)          // minss 1.0 then maxss 0.0
N  = 32 - cvttss2si(u * -96.0)                 // 32..128, truncation toward zero → 32 + trunc(96u)
tool+0x11a0 = N
f  = brush normal tool+0x2a0 (copy)
(r, w) = basis 0x180bf5770(f):  f normalized in place; r = (1,0,0), or (0,1,0) if |r·f| > 0.999;
         w = f × r; r = w × f; normalize w, then r.   (r = first out, w = second out)
C  = tool+0x27c ;  Cn = R*f + C               // per component R*f.c + C.c
step = 6.2831855f / (float)N ; a = 0.0f
for k in 0..N-1:
   cs = V_cosf(a); sn = V_sinf(a)
   o  = (w*sn + r*cs) * R                      // per component (w.c*sn + r.c*cs)*R
   start_k = Cn + o                            // (R*f.c + C.c) + o.c
   delta_k = (start_k - (R*f + R*f)) - start_k // literally ((s - (Rf+Rf)) - s), ≈ -2R·f
   ring[k] = o + C                             // tool+0x11a4 + 12k   (flat ring, no projection)
   frac[k] = FLT_MAX
   a += step
```
Rays are Ray_t-shaped 0x50-byte records {start, delta, startOffset=0, extents=0, isRay=1, isSwept=(|delta|²!=0)}.
If `project`:
- hover mesh handle tool+0x1110 valid → FUN_1801878e0(mesh, rays, N, frac) (§1.5.3); else frac[k] = 0 for all k.
- Hole fill, **sequential and in place** (earlier filled values feed later ones):
  ```
  for i in 0..N-1:
    if frac[i] > 1.0:
      back = 0; j = i
      loop: p = (j < 1 ? N : j) - 1; if p == i break; back++; j = p; while frac[p] > 1.0
      fwd = 0; q = i
      loop: q = (q < N-1) ? q+1 : 0;  if q == i break; fwd++; while frac[q] > 1.0
      v = ((float)back / (float)(fwd + back)) * (frac[q] - frac[p]) + frac[p]
      frac[i] = min(v, 1.0)
  ```
  (When every ray misses: p == q == i, back = fwd = N-1, v = 0.5*(FLT_MAX-FLT_MAX)+FLT_MAX = FLT_MAX → 1.0; the
  next ones then interpolate against that 1.0.)
- `ring[k] = frac*delta.c*0.95 + start.c` (float order `(frac*delta)*0.95 + start`), overwriting tool+0x11a4.
  With no mesh (frac 0) the ring sits at `C + R·f + o` (lifted by R).
Callers: vf44 hover (project 1), Paint press (1), Paint release handler (`project = (op - 10) > 1u`, i.e. not for
Move: Move keeps the flat ring), AdjustRadius drag (1).

---------------------------------------------------------------------------------------------------------------------
### 1.3 Hover / normal maths (the average normal and the ring: §1.5; the LUT: §1.4)

#### 1.3.1 Hover update FUN_1802eb460(tool, view, mouse, updateHover) [D]
```
hitA = FUN_1802eb040(tool, view, mouse, &posA, &nrmA, &hA, ?, sel=tool+0x17a4)
hitB = FUN_1802eb040(...same args...)  -> posB, nrmB, hB     // two identical calls [D, disasm 0x1802eb4e3..55f]
if updateHover: tool+0x294 = nrmA; tool+0x264 = posA; tool+0x10e0 = hA
ray = view ray through mouse (FUN_181420e60(cam, mouse, &o, &e)); d = e - o
fwd = camera forward (FUN_1814223c0(cam))
plane: normal -fwd, dist = (-fwd)·H with H = tool+0x264 (float order H.z*-f.z + H.y*-f.y + H.x*-f.x)
M = o + d * t(FUN_180c37c60(ray, plane))     // camera-facing plane through the hover point
camPos = FUN_181422200(cam); k = (posA - camPos)·fwd;  FUN_1814a7130(view+0x500, camPos + fwd*k)  [D: camera orbit / dolly distance, ported]
upd = updatePlane[mode] (tool+0x134+mode*0x28)
tool+0x27c = tool+0x270 = tool+0x288 = posA
tool+0x10f8 = hA; tool+0x1110 = hA
switch tool+0xfc (latched op; 0 while hovering):
  1,2,4,12,13,14: tool+0x270 = posB; tool+0x10f8 = hB
  5,6,7 (flatten): tool+0x288 = upd ? posB : tool+0x264; tool+0x270 = posB; tool+0x10f8 = hB
  8,9  (clay)   : tool+0x288 = tool+0x270 = posB; tool+0x10f8 = hB
  10,11 (move)  : tool+0x288 = tool+0x27c = M; tool+0x270 = tool+0x264; tool+0x10f8 = tool+0x1110 = tool+0x10e0
  0,3           : nothing
if (upd || tool+0xfc == 0) && valid(tool+0x10f8):
  tool+0x2a0 = FUN_180186c60(sc = tool+0x2d0, handle tool+0x10f8 (24 bytes), pos tool+0x270, radius[mode])   // §1.5.1
stroke normal tool+0x2b8:
  if tool+0x10c (picked): = tool+0x2ac
  else switch normalMode[mode] (tool+0x130+mode*0x28), fwd = camera forward:
    0 Average   : tool+0x2a0
    1 Screen    : -fwd
    2 MouseDown : tool+0x294 (hover normal; frozen during a stroke because updateHover = 0 then)
    3 X : (-fwd.x >= 0) ? (1,0,0) : (-1,0,0)
    4 Y : (-fwd.y >= 0) ? (0,1,0) : (0,-1,0)
    5 Z : (-fwd.z >= 0) ? (0,0,1) : (0,0,-1)
    other: unchanged
if tool+0xfc == 11 (Move + Reverse): constrain along n = tool+0x2b8:
  a = W2S(H), b = W2S(H + n*10)  (FUN_1814231e0); ax = b - a (2D)
  if |ax| >= 0.1:
     ax /= |ax|; tproj = (mouse - a)·ax; m' = a + ax*tproj
     ray' through m'; Q = intersection with the camera-facing plane through H (as above)
     dist = |Q - H|; if tproj < 0: dist = -dist
  else:
     dist = (M - H)·FUN_181422400(cam)   [D: the camera's up vector, SELECTION.md §8]
  tool+0x288 = tool+0x27c = n*dist + H
```
Combos stored as handles: 0x10e0 = mouse-down/hover hit, 0x10f8 = brush-normal source, 0x1110 = drawn/ring mesh.

#### 1.3.2 Mesh pick FUN_1802eb040(tool, view, mouse, outPos, outNrm, outHandle, _, selOnly) [D]
- Gathers every CMapMesh of the document (FUN_180860620 with filter FUN_18087f050, arg 4 [D: class CMapMesh, instance targets
  skipped, Open items]), builds a trace from the view ray (FUN_181429b90), lets each mesh add itself
  (mesh+0xd8 vf0), runs it (FUN_181429f90), walks hits in result order [D: sorted nearest first, Open items].
- Per hit: write pos (hit+0x18) and normal (hit+0x24) first, then dynamic_cast to CMapMesh.
  Not a mesh, or (no outHandle and !selOnly) → return 1.
  Build handle {mesh, face} (FUN_180925370). selOnly → accept only if the handle is in the face set tool+0x17a8
  (FUN_1800c0a40(set+0x20, handle) != -1), else try the next hit (pos/normal already overwritten by the rejected hit).
  Accepted → write handle, return 1. No hit accepted → return 0 (the last rejected hit's pos/normal stay written).
- "Selected Objects" therefore restricts by face membership. The set is built once in vf21 (activation):
  a new CPolyFaceSelectionSet (0xe8 bytes, FUN_18091b830) filled by its vf29(selectionSet, 1) from the document's
  active selection set (`doc+0x120` → FUN_18089dc40: set[curMode] at +0x50+mode*8). vf29 converts the active set
  (face set copied; object/other sets → their meshes' faces) [D structure, I exact conversion per selection mode].
  It is not rebuilt while the tool stays active; the "Selected Objects" radio only flips tool+0x17a4.

#### 1.5.1 Average normal FUN_180186c60(sc, out, handle{mesh,face}, worldPos, R) [D]
```
if !valid(handle) return (0,0,0)
pm = mesh polygon mesh; Mw = mesh->vf 0xa0 (world matrix); Mi = inverse (FUN_180bfa9b0)
p  = Mi * worldPos                                   [D] (2026-12-11; was [I]): 0x180186d51 calls 0x180bfde00 with
   //   x, y, z in xmm0..2; it packs (x, y, z), and 0x180bfcfe0 blends lane 3 with 1.0 (blendps mask 8) before the
   //   three row dots: a full point transform, translation included. Port: disp-space.ts toLocal (test disp-space.test.ts)
if sc+0x14 == 0: R = max(min(R, 64), 16)            // outside an active operation: clamp to [16, 64]
faces, dists, patches = FUN_18018b750(sc, handle, p, R, 1)
   // faces: polygon faces within R of p (FUN_1808d40e0 region grow from the hit face), dists[i] per face;
   // patches: per face, each corner half-edge e (FUN_180cc4210 first, FUN_180cc73e0 next, until back to first)
   //          for which FUN_18018baf0(sc, pm, e, p, R) > 0 (its displacement patch has vertices; cached in sc+0x830)
acc = 0
for i, f in faces:
   if FUN_180d03b60(pm, f) == 0 && dists[i] <= R:   // the face's subdivision level is 0 [D] (2026-12-11; was [I]
      //   "face is displaced"): 0x180d03b60 takes the face's first half-edge (0x180cc4210), its corner index
      //   (0x180cc1130: the 0x50-byte record +0x40, field +4) and returns the byte pm+0x1b38[corner]
      //   (CUT_TOOL.md); the corner of the first half-edge is loop[1]. Port: sculpt-brush.ts averageNormal
      //   `levels[off + 1 % nc]`; test sculpt-brush.test.ts (same corner level, loop rotated: plane in / out)
      nf = face plane normal (FUN_180cc2c40 → Newell fit FUN_180bfb320, local space)
      w = 1.0 - dists[i] / R
      acc += nf * w
for e in patches:
   cnt = FUN_180aa0870(sc+0x830, e, 0, &P, &Nm)     // record 0x48: +0x38 positions, +0x40 normals, +0x10 power;
                                                    //   cnt = (2^(power-1) + 1)^2
   if cnt && P && Nm:
      n = 0; sw = 0; v = 0
      for j in 0..cnt-1:
         dd = |p - P[j]|                                    (sqrt of dz²+dy²+dx²)
         if dd <= R: n++; w = 1 - dd/R; sw += w; v += Nm[j]*w   (v.x = w*N.x + v.x; v.y = N.y*w + v.y; ...)
      if n > 0:
         v = normalize(v) (1/len; |len|<1e-17 or >1e17 → FUN_180bfcdf0, 0 → zero)
         acc += v * (sw / (float)n)
acc = normalize(acc) (same rules)
if |acc| < 0.5: acc = face normal of handle.face (FUN_180cc2c40)
if sc+0x14 == 0: free cache sc+0x830 (FUN_180aa0770)
out = Mw-rotate(acc) (FUN_180bfcfa0)   [D] (2026-12-11; was [I]): 0x18018778c..0x1801877c8 packs (x, y, z, 0)
   //   (xorps + movss/movlhps/shufps 0x88) and 0x180bfcfa0 takes the four-lane row dots as they are, so w = 0 drops the
   //   translation; 0x1801877d0..0x1801877f5 stores the result to out with no normalise. Port: disp-space.ts dirToWorld
   //   = nodeSpace linear (test disp-space.test.ts: a scale-2 node gives length 2)
```
sc+0x14 is 0 while hovering; 1 during a stroke: the first dab 0x180187b30 (from 0x1802ebf30) sets it at
0x180187c63 when sc+0x10 is 1; 0x180186640 zeroes it (0x1801866a5, from the press 0x1802ea3e0) [D 2026-12-23].
StartOperation guard (Paint press): `sc+0x14 == 0 && sc+0x10 != 1` → sc+0x10 = 1, sc+8 = 0, clear cache, sc+0xdf0 = 0.

#### 1.5.3 Ring projection FUN_1801878e0(mesh, rays, N, frac) [D]
Copies the N 0x50-byte rays to the stack, transforms start (point, FUN_180bfde00) and delta and the +0x20 vector
(FUN_180bfcfa0) by the inverse world matrix, then FUN_1808e9520(polymesh, rays, N, flags 0, frac):
flags 0 → face-cull arg 2, no other flag bits [D] (2026-12-11; was [I]). 0x181386600 picks the leaf by it (0 →
0x181391560, 1 → 0x18138a210, 2 → 0x18138dc20); mode 2 at 0x18138e12f keeps |n·d| > 1e-10 (0x182207060) and n·d < 0,
except for triangles whose flags (+0x2e, pm+0x34d8[material], filled by 0x1808eaac0 from 0x1808dbb20) have bit 2 =
renderbackfaces: back faces are culled. 0x180d3c670 casts the rays four at a time: origin = start + the +0x20 vector
(lines 119–140; Ray_t m_StartOffset, 0 for these rays), direction = delta normalised (sqrtps / divps / blendvps),
length |delta|; the collector 0x1813991e0 splits the packet's 0xd0-byte hits into one 0x38-byte list per ray and sorts
each by t (V_qsort, comparator 0x180930b10); the walk (lines 227–343) passes over a hit when the face's material index
(face-data stream of type 6, 0x18015e4f0(pm+0x29f8, 6), via GetFaceDataIndex) is ≥ 0 and the slot's flag word
(0x180cc67a0 = pm+0x3450[i]+8) & 5 is set (hidden by UpdateMaterialVisibility), stores t / |delta| as the fraction and,
without flag 8, stops at the first kept hit. So the fraction is the nearest front-facing (or renderbackfaces) hit on a
visible face. Port: sculpt-brush.ts rayFraction(faceOk, twoSided), called by disp-hover.ts updateRing with
faceSelectTest and renderBackfacesFlag (it took both sides and every face); test lib/mesh/sculpt-brush.test.ts; per ray frac = first hit's fraction, or
0x7f7fffff (FLT_MAX) on a miss [D 0x1808e9520]. A hit fraction is ≤ 1 (ray length 2R from C+R·f to C−R·f), so
`> 1.0` in §1.5.2 means a miss.

#### 1.4 Falloff LUT FUN_1801866d0(sc, inW, outW, inSlope, outSlope) → sc+0x28 float[512] [D]
Cubic Bézier P0=(0,0), P1=(inW, inSlope), P2=(1-outW, 1-outSlope), P3=(1,1); each input clamped to [0,1].
```
a=c(inW) b=c(outW) cS=c(inSlope) d=c(outSlope)
x1 = a*3.0 + -0.0;   x2 = a*-6.0 + 0.0 + (1-b)*3.0;   x3 = x1 + (1-b)*-3.0 + 1.0
y1 = cS*3.0 + -0.0;  y2 = cS*-6.0 + 0.0 + (1-d)*3.0;  y3 = y1 + (1-d)*-3.0 + 1.0
t = 0.0f
repeat 4096:                      // 0x200 iterations × 8 unrolled
   LUT[(int)((x3*t*t*t + x2*t*t + x1*t + 0.0) * 511.0)] = y3*t*t*t + y2*t*t + y1*t + 0.0
   t += 0x39800801 (=fround(1/4095))
LUT[0] = 0.0; LUT[511] = 1.0
```
The LUT is not cleared first: slots no sample lands on keep stale values from the previous build. The ctor builds
(0,0,0,0) (linear) then mode 0's curve. Rebuilt on: mode command, Paint press (with mode 4's curve when op==3),
preset activated, any weight/slope change.

---------------------------------------------------------------------------------------------------------------------
### 1.6 Constructor 0x1802e9300 (sole xref to vtables 0x181e33b28 / 0x181e33d08) [D]

Global state:
| field | default |
|---|---|
| +0xf8 mode | 9 written first, then 0 at the end (via the mode-set code path) |
| +0xfc op | 0 |
| +0x100 adjust state | 0 |
| +0x104 flatten mode | 0 (Center) |
| +0x108 smooth amount | 0.5 |
| +0x10c picked-normal flag | 0 |
| +0x254/+0x25c adjust start / last mouse | 0 |
| +0x264 hover pos, +0x270, +0x27c, +0x288 | 0 |
| +0x294 hover normal | (0,0,1) |
| +0x2a0 brush normal | (0,0,1) |
| +0x2ac picked normal | (0,0,1) |
| +0x2b8 stroke normal | (0,0,1) |
| sc (+0x2d0): +0 doc, +8 mesh, +0x10 byte, +0x14 int | 0 ; LUT built (0,0,0,0), then mode 0 |
| +0x10e0/+0x10f8/+0x1110 handles | empty (FUN_180925380) |
| +0x1128 UI | 0 |
| +0x11a0 ring count | 0 |
| +0x17a4 Selected Objects | 0 (Everything) |
| +0x17a5 Highlight Selected Objects | 1 |
| +0x17a8 face set | 0 (made in vf21) |

Per-mode block at +0x110 + m*0x28 (blocks: 0x110,0x138,0x160,0x188,0x1b0,0x1d8,0x200,0x228):
| off | field | default (all modes) | overrides |
|---|---|---|---|
| +0x00 | radius | 64.0 | |
| +0x04 | strength | 0.5 | Move 1.0 |
| +0x08 | offset | 0.5 | Pinch 0.0 |
| +0x0c | in weight | 0.5 | |
| +0x10 | out weight | 0.5 | |
| +0x14 | in slope | 0.0 | |
| +0x18 | out slope | 0.0 | |
| +0x1c | preset id | 0 (Smooth) | |
| +0x20 | normal mode | 0 Average | Flatten 2 (MouseDown) |
| +0x24 | update plane | 1 | Flatten 0, Move 0 |
| +0x25 | save radius | 0 | |
| +0x26 | exclude backfaces | 0 | |
| +0x27 | pen pressure | 1 | Move 0 |

+0x27 is pen pressure [D 0x1802ebf30]: when set, `pressure = InputBindManager+0x14c` value squared multiplies the
strength (op 3 reads Smooth's byte +0x1d7 instead). +0x26 passes the view vector to the stroke (else zero) [D].
Mode switch (Cmd_Mode*, 0x1802ecea0, and the ctor's tail): if `!saveRadius[new] && cur < 8`: radius[new] = radius[cur];
mode = new; rebuild LUT from new block; panel resync (FUN_180270d00).

#### 1.6.1 Persistence [D]
- Only the per-mode **normal mode** persists. Key path: `g_HammerSettings+0x268` = KV3 table loaded from / saved as
  the settings key **"DisplacementBrushSettings"** (load FUN_180848e30 @0x18084a356, save FUN_18084c2a0 @0x18084dfe6).
  Value: `DisplacementBrushSettings.<ModeKey>.NormalMode = "<NormalKey>"`, ModeKey from 0x18227b930
  ("PushPull","Flatten","Move","Clay","Smooth","Erase","Pinch","Inflate"), NormalKey from 0x18227b870
  ("Average","Screen","MouseDown","X","Y","Z"; display "Average","Screen","Mouse down","X","Y","Z").
- Read in vf21 (activate) via FUN_180847900(settings, modeKey) (GetString, default ""), matched with V_stricmp
  against the 6 keys; no match → field unchanged.
- Written only by the panel's normal-mode slot (metacall 4) via FUN_18084b980 (KV3 set string, type 0x1a).
- Nothing else is written (radius, strength, offset, curve, preset, flags, flatten mode, smooth amount,
  Selected Objects stay in the tool object for the session) [D: no other settings calls in the tool/UI code read].

---------------------------------------------------------------------------------------------------------------------
### 1.8 Panel (CQToolMeshDisplacementUI, metacall vf2 0x180083060 → FUN_180082a30, 16 slots) [D]

Widgets (ui+): 0x38 Normal mode combo, 0x40 Flatten mode combo, 0x48 Update Plane, 0x50 Save Radius,
0x58 Exclude Backfaces, 0x60 Strength, 0x68 Offset, 0x70 Smooth amount, 0x78 Radius, 0x80 Preset combo,
0x88/0x90/0x98/0xa0 In Weight/Out Weight/In Slope/Out Slope (double spin, singleStep 0.01 at +0xd8),
0xa8 curve QLabel (min width 100), 0xb0..0xe8 mode buttons, 0x130 Everything radio, 0x138 Selected Objects radio,
0x140 Highlight Selected Objects checkbox (setChecked(true) at build).
Slider ranges (FUN_181326b50 min / FUN_181326af0 max): Radius 4..1000, Strength 1..100, Offset 0..100,
Smooth amount 1..100.

Slots (all write the current mode's block; "redraw" = tool vf 0x178):
| # | signal | action |
|---|---|---|
| 0 | Radius valueChanged(float) | radius[mode] = clamp(v, 4, g_flConfigMaxCoord); redraw |
| 1 | Strength valueChanged(float) | strength[mode] = clamp(v/100, 0.01, 1); redraw |
| 2 | Offset valueChanged(float) | offset[mode] = clamp(v/100, 0, 1) (no redraw) |
| 3 | Smooth amount valueChanged(float) | tool+0x108 = clamp(v/100, 0.01, 1) (no redraw) |
| 4 | Normal mode currentIndexChanged(int) | normalMode[mode] = itemData; clear tool+0x10c; persist (§1.6.1) |
| 5 | Flatten mode currentIndexChanged(int) | tool+0x104 = itemData (global, not per mode) |
| 6 | Update Plane stateChanged(int) | updatePlane[mode] = (state == 2) |
| 7 | Save Radius stateChanged(int) | saveRadius[mode] = (state == 2) |
| 8 | Exclude Backfaces stateChanged(int) | excludeBackfaces[mode] = (state == 2) |
| 9 | Preset activated(int) | id = itemData; find preset with that id → preset[mode]=id, inW,outW,inSlope,outSlope = preset; rebuild LUT; resync curve (twice) |
| 10..13 | In W / Out W / In Slope / Out Slope valueChanged(double) | field = (float)v; rebuild LUT; redraw curve image (twice) |
| 14 | Selected Objects toggled(bool) | tool+0x17a4 = v; redraw |
| 15 | Highlight toggled(bool) | tool+0x17a5 = v; redraw |
Also Selected Objects toggled(bool) → Highlight checkbox setEnabled(bool) (direct Qt connect).
The weight/slope spin values are not clamped in the slot; the LUT builder clamps to [0,1].
Changing a curve value does not reset preset[mode] [D].

Preset table: base 0x181e33db0, 5 entries, stride 0x34 = `{char name[0x20]; int id; float inW, outW, inSlope, outSlope}`
(the metacall indexes from the id field 0x181e33dd0):
| id | name | inW | outW | inSlope | outSlope |
|---|---|---|---|---|---|
| 0 | Smooth | 0.5 | 0.5 | 0 | 0 |
| 1 | Linear | 0 | 0 | 0 | 0 |
| 2 | Sharp | 1 | 0 | 0 | 0 |
| 3 | Round | 0 | 1 | 0 | 0 |
| 4 | Hard | 0 | 1 | 1 | 0 |

#### 1.8.1 Panel resync FUN_180270d00 [D]
Signals blocked (FUN_1802705f0(ui,1) blocks every widget incl. 0x130/0x138/0x140); then Strength = strength*100,
Offset = offset*100, Smooth amount = smooth*100, Radius = radius; flatten combo index = tool+0x104 (§1.0 flatten-combo bug);
normal combo index = normalMode; checkboxes Update Plane / Save Radius / Exclude Backfaces from the block.
Enabled: Flatten combo only in Flatten; Strength unless Smooth; Offset only in Clay, Pinch, Inflate;
Update Plane only in Flatten. Unblock, mode buttons (FUN_180270b10), curve (FUN_180270710),
Selected Objects radio = tool+0x17a4, Highlight = tool+0x17a5, Highlight enabled = Selected Objects checked.
The Everything radio [D, 2026-12-10]: the panel build FUN_18026f340 creates "Everything" (ui+0x130) and "Selected
Objects" (ui+0x138) as plain QRadioButtons with the same parent and no QButtonGroup (Qt auto-exclusive) and calls
setChecked(true) on Everything; the resync only does setChecked(tool+0x17a4) on Selected Objects (FUN_180270d00), so
state 1 checks Selected Objects (auto-exclusion clears Everything) and state 0 leaves Everything checked. The panel is
rebuilt on every activation (vf14 0x1802ea120), and only slot 14 writes +0x17a4, so the pair always shows the state.
Port already matched (`DisplacementToolPanel.tsx`: Everything checked = !selectedOnly).

#### 1.8.2 Curve image FUN_180270710 [D]
Blocks signals, sets the 4 spins from the block (vf 0x368 setValue(double)), preset combo = findData(preset[mode]).
`QImage(100, 100, Format_Indexed8)`, colour table 0 = 0xff000000 black, 1 = 0xffffffff white, 2 = 0xff808080 grey;
fill 0. Samples: `f = 0.0f; for x in 0..99: v[x] = LUT[min((int)f, 512)]; f += 5.12f` (float accumulation).
Per column x: `y = (int)((1.0 - v)*100.0)` (trunc):
- y < 0: pixel (x,0) white, rows 1..99 grey;
- 0 ≤ y < 100: (x,y) white, rows y+1..99 grey;
- y ≥ 100: (x,99) white only.
`QLabel::setPixmap(QPixmap::fromImage)`; unblock.

---------------------------------------------------------------------------------------------------------------------
### 1.7 Other vfuncs and commands (strokes, Mode*, DropTool) [D]
- vf9 0x1802e9e90 (attach): tool+0xf0 = editor; register render callbacks (tool+0x28, flag 0x10 at +0x3c);
  sc+0 (tool+0x2d0) = editor+0x138 + 0x10 (document) or 0.
- vf14 0x1802ea120 builds the panel (VBox → CQToolMeshDisplacementUI(ui+0x30 = tool) → resync → stretch);
  vf15 clears tool+0x1128 when its parent dies.
- vf21 0x1802e9f40 (activate): face set from the selection (CPolyFaceSelectionSet vf29), normal modes from settings (§1.6.1).
- vf23 0x1802ea0a0 (deactivate): destroy face set (vf 0x20(1)), clear handles 0x10e0, 0x10f8, 0x1110.
- vf44 0x1802ea310 (mouse move): view type `+0x84 > 2` (3D), mouse inside the view rect (vf 0x48), tool+0xfc == 0
  and tool+0x100 == 0 → FUN_1802eb460(..., updateHover 1), FUN_1802ec2c0(1), redraw.
- Paint press 0x1802ea3e0: active 3D view; if a stroke is latched, end it (FUN_180186640) and op = 0;
  eb460(updateHover 0); if 0x10f8 valid: LUT from (op==3 ? Smooth block : mode block), curve redraw if UI,
  tool+0xfc = eaee0(), StartOperation (the sculptor guard; else Warning "Cannot call StartOperation() while in an operation,
  call FinishOperation() first."), stroke step FUN_1802ebf30(0.25, -camFwd), ring(1), redraw.
- Paint drag-move 0x1802ea610 (the 0xc0 slot; only with a latched op): eb460(0), FUN_1802ebf30(1.0, -camFwd), ring(project
  unless Move), redraw.
- Paint end 0x1802ea760 (the 0x1c0 slot, registered at 0x1802e859a) [D 2026-12-23]: with tool+0xfc == 0 nothing. Else
  tool+0xfc = 0; with sc+0x14 != 0 and a mesh in sc+8: AdaptFacesToDisplacement 0x180cf4480 over the stroke's faces
  (tool+0x10c8, count +0x10c0), the bounds cleared 0x1808e0630, 0x180861860(node, 1), 0x1808ccfd0; then sc+0x10 = 0,
  sc+0x14 = 0, sc+8 = 0, the cache freed (0x180aa0770), count 0. No ring, no redraw request. The port's `paintEnd` does this.
- AdjustRadius press 0x1802ea820: tool+0x100 = 1 + SmoothModifier; tool+0x254 = tool+0x25c = mouse.
- AdjustRadius drag 0x1802ea8e0 (bound as CmdRelease; per-move handler) with `dx = x - last.x`, `dy = |y - last.y|`,
  last = mouse:
  - |dx| > 2dy → radius: `idx = (state==2 && Smooth.saveRadius) ? 4 : mode`; radius[idx] = clamp(radius[idx] + dx,
    4, g_flConfigMaxCoord); panel Radius updated only if idx == mode.
  - dy > 2|dx| → `v = (last.y_old - y)*0.01`; state==2 or Smooth mode: smooth = clamp(smooth + v, 0.01, 1)
    (panel 0x70 = ×100); else strength[mode] = clamp(strength + v, 0.01, 1) via FUN_1802ecf40 (panel 0x60 = ×100).
  - else nothing. Always ring(1) + redraw. Release [D] (2026-12-05): 0x1802eab40 only writes tool+0x100 = 0 (no ring,
    no redraw).
- PickNormal 0x1802eab50 (no operation running): pick at mouse into tool+0x2ac (no selOnly);
  hit → tool+0x10c = 1; miss → if flag was set, clear it; then eb460(1), redraw.
- ResetNormal 0x1802eac70: if tool+0x10c: clear it, eb460(1), redraw.
- DropTool 0x1802ead40: back to the selection-mode tool (g_SelectionModeToToolId[mode]).

### 1.10 Settled since the tool pass
- The arrow's render mode and width with nothing pushed; the mesh filter 0x18087f050 (visible meshes that are no instance
  target); the hit order of 0x181429f90; the axis 0x181422400; the per-mode face set vf29: see "Status".
- pm+0x1b38[corner] is the byte 0x180d03b60's face test reads through 0x180cc1130 (the face's subdivision level), and
  0x18018baf0 / 0x180d03d80 give the corner's grids: §2.
- sc+0x14: §2.2; tool+0x100 = 0: 0x1802eab40; the operation ends in 0x1802ea760 or 0x180186640 (§1.7).

## Displacement smooth target (FUN_180cf7760, 0x180d04280, 0x180d04070)

Read 2026-12-05 from the Ghidra decompile, checked against the disassembly where it mattered (kernel order, weight
copy, constants, 0x180bfcfa0, 0x180cf68f0). Constants were read from the binary: 0x181e51b5c = 0.5f, 0x181e51bb4 = 1.0f.

Notation: h = the corner's half-edge handle (param_2). Its patch is the corner at head(h), as in the port.
c = 1 << (level-1) cells, n = c+1 points per side (the task's n), N = n+2 = c+3 the padded side.
D = the corner's displaced grid, n*n, row-major (D[r*n+col]).
All arithmetic is float32.

### Half-edge helpers met (half-edge record 0x50: +0x00 head vertex, +0x10 twin, +0x20 next, +0x30 face, +0x44 face-vertex row)

| Hammer | what | port |
|---|---|---|
| 0x180cc73e0 | next(h) (+0x20) | `PatchMesh.next` / `HalfEdgeMesh.next` |
| 0x180cc7630 | twin(h) (+0x10) | `PatchMesh.twin` |
| 0x180cbd980 → 0x180cbd530 | prev(h): walks next until next == h | `PatchMesh.prev` |
| 0x180cc2900 | face(h) (+0x30) | `PatchMesh.faceOf` (-1 = open) |
| 0x180ccae80 | head vertex (+0x00) | `HalfEdgeMesh.head` |
| 0x180cc1130 | face-vertex row (corner) (+0x44) | `PatchMesh.corner[h]` / `cornerOffsets` |
| 0x180cc11b0 | vertex position row | `m.verts[v]` |
| 0x180cc4210 | the face's first half-edge | `t.faceEdges(F)[0]` |
| 0x180cc3fb0 | twin(out(v)), a half-edge into v | `twin(firstOutgoing(m, v))` (half-edge-order.ts) |
| 0x180cc7220 | twin(next(h)) | `PatchMesh.turn` |
| 0x180ca38e0 → 0x180ca3750 | vertex valence: counts h = next(twin(h)) around out(v), open edges included | `edgesAroundVertex(m, v).length` [D] (2026-12-11; was [I] open-ring count): 0x180ca3750 starts at the vertex record's (0x20 bytes, pm+0x18) half-edge +0x00 and steps record+0x10 (twin) → +0x20 (next), counting until it is back; boundary half-edges are in that ring, so open edges count, as in HalfEdgeMesh.ring; test lib/mesh/vertex-valence.test.ts |
| 0x180ca3af0 → 0x1808c6700 | face vertex count (loop length) | `m.faces[fi].length` |
| 0x180ca2020 | face frame (B, T, N rows) and centre | `faceFrame` / `frameOf` |
| 0x180bfcfa0 | frame · d. Per axis: d.z·r.z + (d.y·r.y + d.x·r.x) (addps, checked) | `toWorld`: same sum ((x+y)+z) |
| 0x180cf9470 | controls c0..c3 + frame. p5 is an optional per-corner cache (int count + 0x58-byte records); it does not change the result | `PatchMesh.controls` |
| 0x180d03d80 | the corner's grids. cf7760 asks only for the displaced one (max 0x121) | `cornerDisplacedGrid(m, fi, k)` |

### 1. FUN_180cf7760(mesh, h, p3, out) → int

```
if h invalid or level(corner(h)) == 0: return 0
c = 1 << (level-1); n = c+1; N = c+3; s = (float)c        // s = cvtdq2ps(c)
D = d03d80(mesh, h, p3, displaced only, max 0x121)        // n*n world points
P[N*N] (vec3), W[N*N] (float)                              // padded position grid and weight grid, row-major
P[0] = P[n+1] = P[(n+1)*N] = P[N*N-1] = 0                  // the 4 corners. Their W is never written; the kernel never reads them
// interior
for r in 0..n-1, col in 0..n-1: P[(r+1)*N + col+1] = D[r*n+col]; W[...] = s
w = 0.0f                                                   // one float out-param shared by every fetch, zeroed once
L[n]                                                       // one line buffer shared by every fetch
// (1) bottom row, row n+1 <- prev(h) (same face), column c-1. The return is NOT checked
d04280(mesh, prev(h), side 1, idx c-1, p3, L, n, &w)
for i: P[(n+1)*N + 1+i] = L[i]; W[...] = w
// (2) right column, col n+1 <- next(h) (same face), row c-1. The return is NOT checked
d04280(mesh, next(h), side 0, idx c-1, p3, L, n, &w)
for i: P[(i+1)*N + n+1] = L[i]; W[...] = w
// (3) top row, row 0 <- twin(next(h)) (the neighbour corner at the same vertex across next(h)'s edge), column 1
if d04280(mesh, twin(next(h)), side 1, idx 1, p3, L, n, &w) == n:
    for i: P[1+i] = L[i]; W[1+i] = w
else:                                                       // open edge, unsubdivided neighbour, ...
    for i: W[1+i] = s; P[1+i] = D[i] + (D[i] - D[n+i])      // per axis a + (a - b): reflect row 1 through row 0
// (4) left column, col 0 <- prev(twin(h)) (the neighbour corner at the same vertex across h's edge), row 1
if d04280(mesh, prev(twin(h)), side 0, idx 1, p3, L, n, &w) == n:
    for i: P[(i+1)*N] = L[i]; W[(i+1)*N] = w
else:
    for i: W[(i+1)*N] = s; P[(i+1)*N] = D[i*n] + (D[i*n] - D[i*n+1])
// corner weights (these cells are the patch's vertex corner D[0] and its centre D[n*n-1])
val = ca38e0(head(h))                                      // vertex valence
W[N+1]        = maxss(s, ((float)(val-2) * s) * 0.5f)      // padded (1,1) = D[0]
fc = ca3af0(face(h))                                       // face vertex count
W[n*N + n]    = maxss(s, ((float)(fc-2) * s) * 0.5f)       // padded (n,n) = D[n*n-1]. The code writes it as index (c+3)*N - 2
// kernel: 4-neighbour weighted mean; the centre cell is NOT included
for r in 0..n-1, col in 0..n-1:
    k = (r+1)*N + col+1
    wu = W[k-N]; wl = W[k-1]; wr = W[k+1]; wd = W[k+N]
    inv = 1.0f / (((wl + wu) + wr) + wd)
    out[r*n+col].a = ((((wu*P[k-N].a + wl*P[k-1].a) + wr*P[k+1].a) + wd*P[k+N].a) * inv   // a = x, y, z, each the same
out[n*n-1] = cf68f0(mesh, face(h))                         // always overwritten
if val > 3: out[0] = d01d30(mesh, head(h))                 // otherwise D[0] keeps the kernel value
return n*n
```

maxss(a, b) is `a > b ? a : b`. The weight is copied as raw float bits (`rep stosd`), not converted. Index check
for (1)/(2): row c-1 or column c-1 is one step in from the seam this patch shares with that corner (column n runs
from the edge midpoint to the centre). (3)/(4) are one step in from the shared cage edge. These match the
neighbour corners `patchNormalGrid` uses (the doc's twin(next(h)) side 1 and prev(twin(h)) side 0, index 0).

Border cases:
- Same-face fetches (1)/(2) always succeed for a uniform face: count n, w = s. **[D 2026-12-23: 0x180cf7a18 zeroes w, 0x180cf7a6a / 0x180cf7b0d ignore the result] Hammer quirk:** if one of
  them failed (the face's first corner has level 0, or a non-uniform face, so the line has fewer than 2 points),
  L and w keep what the last fetch left. For (1) that is an uninitialised stack buffer with w = 0, so a NaN could
  leak in (0·NaN). For (2) it is (1)'s line and weight. The port should copy the stale buffer and weight. For (1),
  use w = 0 and points of 0.
- A neighbour of another level: d04280 resamples to n points, and w = its cell count c' (it can differ from s).
- The open / unsubdivided case is the reflect above with weight s.

**FUN_180cf68f0(mesh, face)**, the centre target:
- cc = the level cells of the face's FIRST half-edge's corner, t = (float)(cc-1) / (float)cc (divss), C = the
  centre from ca2020.
- For each half-edge e of the loop, starting at first:
  - V = verts[head(next(e))];
  - Q = lerp(V, C, t), per axis (C.a - V.a)*t + V.a;
  - d = disp block of corner(e) at index (cc+1)*cc - 1, which is grid (row cc-1, column cc) at row size cc+1;
  - acc.a = ((frame·d).a + Q.a) + acc.a.
- Result: acc * (1.0f / (float)count).
- It gives 0 when the face has no level or the position stream is missing. A corner with no block reads a null
  pointer, which Hammer does not check.
- [D 2026-12-23, 0x180cf68f0] Q uses the next vertex, not the grid point (cc-1, cc). That is literally what the code does,
  so port it as is.

**FUN_180d01d30(mesh, v)**, the vertex target:
- Pv = verts[v]. Walk e from h0 = twin(out(v)) with e = twin(next(e)) until e == h0.
- Skip an e with no face. If corner(e) has no disp block or level 0, return Pv at once.
- Otherwise, for that corner with cc cells and its face frame:
  - f = 0.5f / (float)cc;
  - d0 = frame·block[1], grid (0,1);
  - d1 = frame·block[cc+1], grid (1,0);
  - Pn = verts[head(next(e))], Pp = verts[head(prev(e))];
  - A.a = ((Pn.a - Pv.a)*f + Pv.a) + d0.a, and B.a the same with Pp and d1;
  - acc.a = ((A.a*cc) + acc.a) + B.a*cc;
  - wsum = (wsum + cc) + cc.
- Result: acc * (1.0f / wsum).
- An invalid start returns 0. All faces open would divide by 0, which cannot happen [D 2026-12-23]: the only
  caller 0x180cf7760 (0x180cf8646) passes head(h) of a corner that has a face, and the walk visits h.

### 2. FUN_180d04280(mesh, h, side, idx, p5, out, want, float* wOut) → int

```
if want < 2: return 0
m = d04070(mesh, h, side, idx, p5, buf[17*3], max 0x11)
if m < 2: return 0                                  // *wOut untouched
if m == want: out = buf
elif m > want: step = (m-1)/(want-1) (int); out[i] = buf[i*step], i < want
else: r = (want-1)/(m-1) (int); u = 1.0f/(float)r
      for j in 0..m-2, i in 0..r-1: out[j*r+i].a = (buf[j+1].a - buf[j].a) * ((float)i*u) + buf[j].a
      out[want-1] = buf[m-1]
if wOut: *wOut = (float)(m-1)                       // the neighbour's cell count
return want
```

Port: `resampleLine(pts, want)` in `lib/mesh/subdivision-quad-fix.ts` is this function exactly, without the
weight. Add `w = pts.length - 1`.

### 3. FUN_180d04070(mesh, h, side, idx, p5, out, max) → int

```
g = cfb9d0(mesh, h, side, idx, p5, &frame, out, max)    // undisplaced line points + frame
if g == 0: return 0
blk = displacement block of corner(h)                   // stream at +0x1b18 / +0x1d58
if blk:
    start, stride = side==0 ? (g*idx, 1) : (idx, g)     // side 0 = row idx, side 1 = column idx
    for k in 0..g-1: out[k] = frame·blk[start + k*stride] + out[k]   // per axis w.a + p.a
return g                                                // no block: undisplaced points, still g
```

**FUN_180cfb9d0:**
- It returns 0 when:
  - face(h) is invalid (open);
  - level == 0, where the level is that of the face's FIRST half-edge's corner, not h's;
  - idx is outside [0, cl], with cl = 1 << (level-1);
  - cf9470 fails;
  - g = cl+1 > max.
- It writes the frame (3x4, w = 0) before the max check.
- inv = 1.0f/(float)cl and t = (float)idx*inv, with controls c0 = corner, c1 = mid(next), c2 = mid(prev),
  c3 = centre.
- Side 0 (row idx): a = lerp(c0,c2,t), b = lerp(c1,c3,t), point k = ((float)k*inv)*(b-a) + a.
  - x is computed as ((c3.x-c1.x)*t + c1.x) - a.x first.
- Side 1 (column idx): a = lerp(c0,c1,t), b = lerp(c2,c3,t), point k = ((float)k*inv)*(b-a) + a.
- Every lerp is (y-x)*t + x.

Port: `lineIndices(n, side, idx)` over `cornerGrid` + `displaced` (subdivision-frame.ts). The private `line()` in
subdivision-quad-fix.ts already uses the face level (`hostFaceLevel`) and is 04070 at index 0. Use that one, with idx.
- Bit-level differences: c is a power of two, so r/n and r*(1/n) are equal.
  - Row lines and column 0 equal cornerGrid's points.
  - Column idx > 0 interpolates in the other axis order (c0→c1, then c2→c3, then along k), so it can differ by
    float ulps from cornerGrid's column. cf7760 uses column c-1 (fill 1) and column 1 (fill 3).
- The centre: cf9470 sums (1/nc)·p. `frameOf` sums p/nc. They are equal only for nc a power of two.
- The port works in doubles anyway, so these are ulp-level differences.

**FUN_1808d40e0's use:**
- It calls d04070(corner A, side 0, 0, 0, buf, 0x22): row 0, from A's vertex to the edge midpoint.
- Then it calls d04070(corner B = the other end's corner (from next), side 1, 0, 0, buf + (m-1), 0x22-(m-1)):
  column 0, from B's vertex to the same midpoint. This overwrites the midpoint.
- Segments = m - 2 + m2. The buffer runs vA..(one before mid), vB..mid, so one segment jumps across. The caller only
  takes the minimum segment distance, so this does not matter.
- When d03c30 says no level: the straight segment vA → vB.

## 3. Terrain tool (CToolTerrain, tool 31)

Tags: [D] decompiled (Ghidra/ReVa 8081), [Dd] confirmed from raw bytes/disasm, [I] inferred.
Source file: `src/tools/hammer/toolterrain.cpp` (assert strings). All addresses build 20261112.

### 0. The headline: the tool does not exist in CS2

- CToolManager::CreateTools 0x180337900 builds CToolTerrain only if `FUN_18097c8f0(gameSettings)` is true
  (decompile lines ~1008-1047) [D].
- `FUN_18097c8f0` (call it `HammerGameSettings_IsTerrainToolsEnabled`) [Dd] bytes:
  `mov edx,[rbx+0x994]; test edx,edx; jz false; cmp edx,1; jz ret_byte; lea eax,[rdx+8]; test eax,eax; jz false;
  lea eax,[rdx-1]; test eax,eax; jnz false; ret_byte: movzx eax, byte [rbx+0x9cd]`.
  => true only when game id (gs+0x994) == 1 (**Generic Internal**) AND gs+0x9cd.
- gs+0x9cd = gameinfo `Hammer { "TerrainTools" }` (GetInt != 0), read in HammerGameSettings_LoadFromGameInfo
  0x18097cb80 [D]; gs+0x9d0 = `"DefaultGrassMaterial"` string (getter 0x18097c280) [D].
- CS2's `game/csgo/gameinfo.gi` (local install): `"GameFeatureSet" "CounterStrike"` (id 7), `"TerrainTools" "1"`,
  `"DefaultGrassMaterial" "materials/grass/grassquad1.vmat"`. Game id 7 != 1, so **tools[31] stays null in CS2**.
  ToolTerrain (hammer.json HammerEditorSession command, no default key) therefore cannot activate a tool.
- The Terrain Graph pane mode (PaneContainer/TerrainGraph, PANE_MODE_TERRAIN_GRAPH = 4) has the same gate,
  0x18097c8e0 "(Generic Internal && TerrainTools)" — already recorded `cs2:false` in docs/data/ui_layout.json.
- The node classes (CMapTerrain*, factories, DM serialization, rendering) are in mapdoclib and are NOT gated
  by this check [D 2026-12-24: 0x180055eb0 registers CMapTerrain straight through 0x180619940, no branch; the
  other CMapTerrain* names the same way at 0x180055e4a (Element), 0x180055fca (Prefab), 0x18005606a (Layer),
  0x180056a8a (Feature) and the following. The functions named here before (0x180055ae0, 0x180055ed0, 0x180057f80:
  convars; 0x180056b80: a vertex format; 0x1800567f0: the axis helper model) do something else]. So CS2 Hammer can still
  load/draw a vmap that contains terrain elements, it just has no tool to make or edit them.
  CS2 content does not ship such vmaps [F 2026-12-11: no CMapTerrain* element in any of the 393 .vmap under
  `content/csgo*` (binary parsed with tools/vmap/dmx_read.py, keyvalues2 searched for the class name)].
- Strict parity for CS2 = tool absent. Everything below is the Generic-Internal build behaviour, for reference.

### 1. Tool object (0x1f8 bytes, ctor inlined in CreateTools) [D]

| off | type | default | meaning |
|---|---|---|---|
| +0x00 | vtbl 0x181e37750 (59 slots) | | CBaseTool; +0x10 vtbl_at_10 (IBindTarget), +0x18 vtbl_at_18 |
| +0xf0 | session* | set by vf9 Init | |
| +0xf8 | 0x181e37388 vtbl + list (+0x100 owner, +0x110 bound target) | 0 | event-listener registration (FUN_1803b7500) |
| +0x128 | QWidget* | 0 | CQToolTerrainUI (vf14 builds, vf15 clears) |
| +0x130 | int | 0 | drag state: 0 none, 1 ApplyBrush held, 2 AdjustBrush held |
| +0x138 | CEditBrush (vtbl 0x181e37930, IToolRenderCallbacks) | | brush render object; fields below are CEditBrush+N |
| +0x140 | Vector | (0,0,0) | brush centre (world, hit point) = brush+0x8 |
| +0x14c | float | **128.0** (0x43000000) | radius = brush+0x14 |
| +0x150 | float | **1.0** | "pressure" = brush+0x18 (only adjusted/drawn; NOT used by the dab) |
| +0x154 | float | 1.0 | brush+0x1c; never read [D 2026-12-23]: only the 16-byte copy at AdjustBrush press (0x1803b904d) touches it |
| +0x158 | float | 1.0 | brush+0x20; the same: the dab 0x1803b87f0 and Render 0x180106e00 read brush+8..+0x18 and +0x24 only |
| +0x15c | int | 0 | mode = brush+0x24 (table below) |
| +0x160 | Vector2D | 0 | mouse pos at AdjustBrush press |
| +0x168 | float | 128.0 | radius at AdjustBrush press |
| +0x16c | float | 1.0 | pressure at AdjustBrush press |
| +0x170,+0x174 | float | 1.0 | copies of +0x154/+0x158 at press |
| +0x178 | view render registration (FUN_18141fff0 ctor; FUN_181420470 register, FUN_1814209a0 enable, FUN_181420500 invalidate(0,0xff,1)) | | |
| +0x1e0 | CUtlVector<{terrain*, CUtlVector<element*>}> (0x20 per entry) | empty | current stroke target list |

Mode (+0x15c) [D], recomputed on every modifier press/release (0x1803b9230), ApplyBrush press/end, AdjustBrush end:
- if +0x130 == 2: mode = 5 + IsHeld(AdjustBrushPressure) -> **5 radius drag, 6 pressure drag**;
- else: IsHeld(ApplyBrushErase=Ctrl) -> **2 erase**; else IsHeld(ApplyBrushSmooth=Shift) -> **3 smooth**;
  else IsHeld(ApplyBrushAlternate=Alt) -> **4 alternate**; else **1 paint**.
- IsHeld = 0x1813069d0 -> InputBindManager 0x18130fcc0(target, modifierIndex) (modifier indices 0..3 from bindings.json).
- A mode change invalidates the views (render registration +0x178).
- AdjustBrush end (0x1803b9180) checks Erase on the tool like the others: rcx still holds the tool at 0x1803b91b1 (the
  decompiler's `FUN_1813069d0(0,0)` is an artefact) [D 2026-12-23].

### 2. Panel: CQToolTerrainUI (0xb0 bytes, ctor 0x1802ac6b0, vtbl 0x181e2b978) [D]

No sliders, no settings keys: radius/pressure are not on the panel and not persisted (tool members only).
Fields: +0x60 tool*, +0x68 btn "New Terrain", +0x70 btn "Edit Terrain Graph", +0x78 Layers table,
+0x80 btn "New Layer", +0x88 btn "Delete Layer", +0x90 Features table, +0x98 btn "New Feature",
+0xa0 btn "Delete Feature", +0xa8 CQTexturePreviewWidget.

Top-to-bottom VBox:
1. Command button "New Terrain" -> ToolTerrain/CreateTerrain (hash 0x03fb78e8), focus policy NoFocus.
   Buttons are FUN_18130b190(btn, parent, bindTarget=tool, cmdHash, text, 2) bind-command buttons.
2. Command button "Edit Terrain Graph" -> EditTerrainGraph (0x26fb635d).
3. QTableWidget (+0x90): 1 column, header tr("Features"), stretch last section, vertical header hidden,
   alternating row colours, **fixed height 200**, NoFocus. Rows: setRowHeight 20 (0x14).
4. HBox: "New Feature" (0x5e3f54aa), "Delete Feature" (0xa5bc7025).
5. QTableWidget (+0x78): same setup, header tr("Layers").
6. HBox: "New Layer" (0xf7a6ee42), "Delete Layer" (0x82754ae3).
7. HBox with CQTexturePreviewWidget (QWidget+0x30 = 0x200, sizePolicy(4,4) = Expanding/Expanding). Its sizeHint
   0x180258d70 is (0x200, 0x200) and heightForWidth 0x180258d80 returns the width: a square, 512 preferred [D 2026-12-23].
8. addStretch.
Connections: Layers itemSelectionChanged -> slot 0 0x1802ad780; Features itemSelectionChanged -> slot 1 0x1802adaa0
(qt_metacall CQToolTerrainUI::vf2 0x180088430 dispatches index 0/1).

Refresh 0x1802aceb0 = FillLayers 0x1802acfc0 + FillFeatures 0x1802ad3a0 + preview:
- terrain = FUN_1803b7d20(tool) = the single CMapTerrain owning every selected terrain element (null if 0 or >1).
- rows = terrain layers (FUN_180ae0cb0) / features (FUN_180ae0b10); item text = element vf 0x840 (display name),
  item data (role 0x100) = element*; row selected iff element is in the selection set (0x1808a0220);
  signals blocked while filling. Delete Layer / Delete Feature enabled iff at least one row selected.
- preview: if exactly one node selected, preview its texture: node+0x4d0 (layer texture interface) vf 0x38 ->
  texture handle -> FUN_180258e60(preview, tex); else preview(null).
- Re-refresh hooks (FUN_1802ac290 registers): node-added/removed (refresh if CMapTerrainElement),
  selection change (refresh if the changed node is the current terrain or a terrain element),
  EventTerrainElementsUpdated_t (refresh preview when the single selected node is in the updated list).
Slots:
- Layers selection (0x1802ad780) -> 0x1803b7fd0: undo "Select Layers" on the selection set; none selected ->
  select the terrain (0x1808a2f10(selSet, terrain,1,0)); else select the picked layers (0x1808a3060(sel, list,1,1)).
- Features selection (0x1802adaa0): same with undo "Select Features".

### 3. Tool lifecycle [D]

- vf9 Init 0x1803b7640: +0x94 = 0; store session; register tool event listeners and the brush render
  registration (+0x178 with CEditBrush at +0x138), disabled.
- vf10 Shutdown 0x1803b7800: unregister both.
- vf14 BuildUI 0x1803b78b0: VBox, new CQToolTerrainUI, hook EventTerrainElementsUpdated etc., refresh, addStretch.
- vf21 Activate 0x1803b7a90: clear selection (0x1808a3620(selSet,1,0)); if no single terrain is selected and the
  world's terrain list (session doc +0x88) is non-empty, select the first terrain (0x180890cb0); enable brush render.
- vf23 0x1803b7bd0 (Deactivate) [D 2026-12-11, disassembly]: `add rcx,0x178; xor edx,edx; jmp 0x1814209a0`, i.e.
  only enable(+0x178, 0): the brush render registration is switched off; nothing else. The browser has no terrain tool, so
  there is no port side to match.
- vf44 OnMouseMove 0x1803b7be0: takes the hover hit list (0xd0-byte hit records); if non-empty and hit pos
  (record+0x18) differs from +0x140, copy it to +0x140 and invalidate.

### 4. Brush commands (bindings.json slots: 0x40 begin, 0xc0 drag-move, 0x1c0 end) [D]

NB: names.tsv calls the 0xc0 handlers "CmdRelease_*"; they are phase 2 (drag move). The real end handlers are
0x1803b8ed0 (ApplyBrush) and 0x1803b9180 (AdjustBrush).

ApplyBrush (LMouse, capture_flags 1):
- begin 0x1803b8da0: `UndoRecordStateWithDesc(history, selSet, "Paint Terrain", 0)`; build stroke list
  (0x1803b8220: for every selected node, terrain = 0x180adadc0(node); group nodes by terrain into +0x1e0);
  if +0x130 != 1: +0x130 = 1, recompute mode; **one dab** (0x1803b87f0(brush, list)).
- drag-move 0x1803b8ea0: re-trace under cursor (0x1803b8530: active view (vf 0x18 true), mouse pos vf 0x50,
  trace vf 0x68(pos, hits, 0, 1, 0), first hit pos record+0x18 -> +0x140 if changed + invalidate); **one dab**.
  => one dab per mouse-move event during drag; no spacing / distance accumulation [D]. No dab on click-without-drag
  beyond the press dab; no timer.
- end 0x1803b8ed0: +0x130 = 0, recompute mode, clear the stroke list.
AdjustBrush (MMouse, capture_flags 11):
- begin 0x1803b8f70: find active view; +0x130 = 2; mode = 5 + IsHeld(AdjustBrushPressure); store mouse pos
  (+0x160), radius/pressure (+0x168/+0x16c), +0x154/+0x158 (+0x170).
- drag-move 0x1803b9070: dx = mouse.x - start.x (X only);
  mode 5: radius = max(0, start.radius + dx) (1 world unit per pixel);
  mode 6: pressure = clamp(start.pressure + dx*0.001, 0, 1); invalidate.
- end 0x1803b9180: start pos = 0; +0x130 = 0; recompute mode.
Modifiers ApplyBrushErase/Smooth/Alternate/AdjustBrushPressure (begin+end both 0x1803b9230): recompute mode only.

#### Dab 0x1803b87f0(brush, strokeList) [D]
For each {terrain, elements}:
- M = terrain vf 0xa8 (CMapTerrain vtable 0x1817c7e90 slot 21 = 0x1809eb2a0: the node matrix of vf 0xa0, inverted by
  0x180bfa9b0; a 3x4); p = 0x180bfde00(M, x, y, z of brush +0x8 / +0xc / +0x10) = the full affine transform M·(p, 1):
  it loads M's three rows and calls 0x180bfcfe0, which sets lane 3 to 1 and dots each row. World to terrain local, with
  the terrain's rotation and scale. Only the local x and y are used; z is dropped [D 2026-12-23].
- R = brush radius (+0x14).
- For each element: only if IsA "CMapTerrainLayerPaintable" (vf 0x770) AND vf 0x850 == 1
  (vf 0x850 = numFloatsPerSample, layer+0x4f0) — i.e. **only "Value" paintable layers; Color (3 floats) layers are
  never painted by the brush**.
  - idx = Gather(layer, p, R) 0x180afdf60: sample (ix,iy) in the clamped bbox whose centre is within R
    (dx²+dy² <= R²); index = iy*resX + ix.
  - positions = SamplePos(layer, idx, local=0) 0x180afe660: x = ((ix+0.5)/resX - 0.5)*sizeX,
    y = ((iy+0.5)/resY - 0.5)*(-sizeY) (row 0 = +Y edge).
  - values = layer vf 0x858(idx) (read).
  - mode 2 (erase): every value = 0.0.
  - every other mode (1 paint, 3 smooth, 4 alternate — **identical**): t = min(1, dist2D(sample, p)/R);
    v = min(1, v + (1 - t) * 0.1). Linear falloff, fixed rate 0.1 per dab, no pressure, no lower clamp.
  - write 0x180b4c5c0(layer, idx, n, values): per sample, per channel, into 64x64 tiles; grows each tile's dirty rect;
    layer+0x498 = 1 (dirty). Before writing, 0x180b4bf20 records undo per touched tile while the history is recording.
- Smooth and Alternate have no implementation in the dab [D]: they only change the mode (and nothing reads 3/4).

Paintable layer sample-grid fields [D]: +0x4d8 sizeX, +0x4dc sizeY (local units), +0x4e0 resX, +0x4e4 resY,
+0x4f0 floats per sample (1..16, SetFloatsPerSample 0x180b4c590 clamps to [1,16]), +0x510 tiles per row (short),
+0x520 tile array (0x30 each: dirty rect ints +4..+0x10, float* +0x20), tile = 64x64 samples.
SetResolution 0x180b4c550(layer, x, y): max(1, ·), then vf 0x878 realloc.

#### Brush drawing: CEditBrush::vf2 Render 0x180106e00 [D]
Colours are RGBA bytes (little-endian words): normal fill 0xffc0ffc0 (192,255,192,255), line 0xff40ff40
(64,255,64,255); erase mode: fill 0xff8080e0 (224,128,128,255), line 0xff2020c0 (192,32,32,255).
- s = 0x1806b79f0(view, hammer_gizmo_axis_length ConVar value (obj 0x1824c2040 +0x58... read via DAT_1824c2048+0x58),
  pos) = world size of that many pixels at the brush; a = 0.25*s.
- render layer 0xc (0x1812194d0(ctx,0xc)), PushRenderMode 0xc (0x18141e850).
- cone 0x181413f60(ctx, base = pos + (0,0,a), tip = pos, radius 0.4*a, 16 sides, capColour = line, sideColour = fill, cap 1, 0)
  — a small downward arrow head at the hit point.
- annulus 0x181417710(ctx, centre pos, normal (0,0,1) (DAT_181dee490), rIn = R, rOut = R + 0.05*s, 64 segments, line colour)
  — flat world-Z ring, not conformed to the surface.
- pop mode; if mode 5: text "Radius: %.0f" (R); mode 6: "Pressure: %.2f" with pressure*100 (prints e.g. "100.00");
  at screen(pos) + (4,4), colour 0xffffffff (ToolRenderContext_DrawScreenText 0x181418ca0). Back to layer 0.

### 5. Commands / flows [D]

Create Terrain 0x1803b92d0 (button "New Terrain"):
- material = current material (g_pHammerApp+0x290 vf0) ; undo "Create Terrain" on world state.
- CMapTerrain (factory 0x180ae0180, toolterrain.cpp:0x286); SetScales vf19 = (**4096, 4096, 2048**);
  SetOrigin vf17 = (0,0,0); add to world; mark created.
- children of the terrain, each named with FUN_180add740 and marked created:
  1. CMapTerrainLayerWorldHeight "World Height".
  2. CMapTerrainLayerPaintable "Ground Height", resolution **512 x 512** (0x180b4c550; floats per
     sample 1 from the factory 0x180b47770, +0x4f0 = 1 [D 2026-12-23]).
  3. CMapTerrainGround "Ground", material = current material (0x180b53590); input +0x4d8 (displacementInput)
     <- "Ground Height" output "Out".
  4. if DefaultGrassMaterial non-empty: CMapTerrainLayerPaintable "Grass Density" 512x512, and CMapTerrainGrass
     "Grass": +0x4d0 heightInput <- World Height "Out", +0x508 densityInput <- Grass Density "Out",
     grass material = DefaultGrassMaterial (0x180b5bd30).
- select the terrain (0x180890cb0).
Edit Terrain Graph 0x1803b96e0: needs a single terrain (else status message "Must have a terrain object selected.", level 3);
opens CQTerrainGraphEditorPopup (QWidget, parent main window, flags 3 then setWindowFlags 0xb (Tool window),
title "Terrain Graph Editor", WA_DeleteOnClose (0x37)) with a CQTerrainGraphEditorWidget (0x120 bytes,
ctor 0x18024e8c0, SetSession 0x18024ef70), resize 1400x800, show/raise/activate, focus the widget.
New Layer 0x1803b9890: requires session, selection set and a single terrain. Dialog CQTerrainElementCreateDialog
("New Layer", default name "NewLayer", types {"Value","Color","Image","World Height","Composite"}). On OK:
undo "New Layer", mark the terrain, parent = terrain vf 0x4f8(0) (world); create by type index:
0 Paintable floatsPerSample 1, 1 Paintable floatsPerSample 3, 2 CMapTerrainLayerImage, 3 WorldHeight,
4 Composite; name = edit text; add under the terrain; mark created; select the new layer.
A Paintable made here is **256 x 256** [D 2026-12-23]: the factory 0x180b47770 leaves +0x4e0 / +0x4e4 at 0, and its
SetParent (vf63 0x180b47d60, run by the add) sets 0x100 x 0x100 when either is not above 0.
Delete Layers 0x1803b9c80 / Delete Features 0x1803ba300: selected nodes (features list via 0x1803ba920: the
selected nodes that are a CMapTerrainFeature, vf 0x770) ; select the terrain; undo "Delete Layers" / "Delete Features"; delete each (0x180880d70).
New Feature 0x1803b9dd0: dialog "New Feature", default name "NewFeature", combo = every node factory whose
type chain contains CMapTerrainFeature (excluding itself; 0x1802c3ab0) with the factory as item data —
i.e. "Ground" (CMapTerrainGround), "Grass" (CMapTerrainGrass), "Detail Objects" (CMapTerrainDetail) [D factories].
On OK: undo "New Feature"; create via factory; name; a Ground gets the current material; add under the terrain;
mark created; select it.
CQTerrainElementCreateDialog (ctor 0x1802ae130, QDialog): VBox { HBox{"Name: " QLabel, QLineEdit (+0x30, text =
default, selectAll)}, HBox{"Type: " QLabel, QComboBox (+0x38)}, HBox{stretch, "&Ok" (+0x40), "&Cancel"} };
Ok enabled iff the name is non-empty (textEdited slot); Ok -> accept, Cancel -> reject.

Undo labels: "Paint Terrain", "Create Terrain", "New Layer", "Delete Layers", "New Feature", "Delete Features",
"Select Layers", "Select Features".

### 6. Data model (mapdoclib) — scope only

Class tree (factory display names, [D] from CMapNodeFactoryDesc::Init/SetDisplayName):
- CMapTerrain (0x4e8 bytes; vtbl 0x1817c7e90) — the container; size = node scales (default 1024^3 in vf10
  InitAttributes; Create Terrain sets 4096x4096x2048). Holds a cell grid: +0x4b8 x +0x4bc cells, array +0x4d8,
  0xd8 per cell (each with its own render registration at +0x70, dirty byte +0x38) [D vf236/vf74]; rebuilt on
  SetOrigin/SetScales (0x180ae1200 pushes the transform to every element). Each cell is a CGridRenderBlock and draws a
  grid ("TerrainGrid" is the name of its line buffers) [D 2026-12-23]:
  - Build 0x180ae1340: cells = ceil(scale * 1/1024) per axis from the corner (-scaleX/2, -scaleY/2), each 1024 units,
    clipped to the terrain; segments per line = ceil(size * 1/16) per axis; inner lines = max(0, ceil((size - 1) * 1/256) - 1).
    0x180ae0230 builds two line lists: the cell border (the far edge only on the last cell) and the inner lines.
  - Vertices 0x180ae1f70 (when dirty +0x38): points every 16 units along each line, inner lines every 256 units, clamped to
    the cell's far corner; heights from the terrain's ground (0x180ae04e0, 0x180adfce0).
  - Render CGridRenderBlock::vf2 0x180added0: only while the terrain or a node under it is selected (+0x1f0 != 0: the selection state, which 0x18086bf80 also sets on every child), in render
    mode 8; border colour RGBA (255, 255, 255, 192), inner lines (192, 224, 255, 192). ConVar `hammer_parallel_terrain_update`; job "UpdateTerrainElements"; post-load vf74
  re-evaluates dirty elements in dependency order.
- CMapTerrainElement (base, 0x4d0): DM attrs `displayName`, `graphPosition` (Vec2D, node position in the graph).
  Inputs are CTerrainInput structs: `sourceNodeId`, `sourceOutputName` ("Out"), labels "Source Node"/"Source Output".
- CMapTerrainLayer (0x4f0) : Element, texture `TerrainLayer_%s.vtex` (UpdateTexture).
  - "Paintable Layer" CMapTerrainLayerPaintable (0x550): editor props numSamplesX/numSamplesY ("Source Width",
    serialization_disabled), drawValues ("Visualize Values"), drawUpdateBoxes ("Draw Update Boxes") under "Debug";
    serialized data `numFloatsPerSample`, `numSamplePointsX`, `numSamplePointsY`, `compressedValues`
    [D strings; codec not decoded]. Names "Paintable Layer (Value)" / "(Color)".
  - "World Height" CMapTerrainLayerWorldHeight: `sampleSpacing`, `onlyMeshes`, `drawPoints`, `drawBoxes`; samples the
    world geometry height (CTerrainWorldHeightUpdateJob).
  - "Image Layer" CMapTerrainLayerImage: `imageFilename` (exr, png, tga, tif), `imageMode`
    {Grayscale, Vector Displacement (Z Up), Vector Displacement (Y Up)}.
  - "Composite Layer" CMapTerrainLayerComposite: `outputFormat` ("Color + Alpha"...), `compositeMode`, operators with
    `sourceNode`/`sourceOutput`, CTextureCompositor, `terrain_composite` shader, `composite_description`.
- CMapTerrainFeature : Element.
  - "Ground" CMapTerrainGround (0x7f0): `displacementInput`, `blendInputR/G/B` ("Blend Layer 1..3"), `quadSize`,
    `materialName`. Mesh = CBlockGrid<CTerrainGroundBlock>; per block an (n+1)x(m+1) vertex grid, 0x54-byte vertices,
    6 indices per quad, positions from the displacement input (0x180b536d0 UpdateMeshRenderData) [D].
    Collision type 4; ExportForBuilder true (DOCUMENT.md).
  - "Grass" CMapTerrainGrass: `heightInput`, `densityInput`, `tintInput`, material; CTerrainGrassTileRenderable.
  - "Detail Objects" CMapTerrainDetail: height/displacement, density, tint inputs, `objectSpacing`,
    `randomAmount` ("Randomness"), `orientToSurface`.
- CMapTerrainGroupBase: "Group" CMapTerrainGroup, "Prefab Group" CMapTerrainPrefab (`targetFilePath`,
  "Terrain Map File"); "Group Inputs" CMapTerrainGroupInputs (`externalInputs`), "Group Outputs"
  CMapTerrainGroupOutputs (`internalInputs`).
- Properties are "hammer_embedded_properties" (`EmbeddedProperty.<class>.<name>`), i.e. the normal embedded-property
  path of map nodes, not bespoke DM code (except the paintable data block).
- VmapUpdate_v8_to_v9 (0x18062a9b0 / visitor 0x18064d420) only renames `mapNodeName` -> `nodeID` (and clears
  "unnamed") for a list of classes that includes the legacy CMapTerrain / CMapTerrainCell / CTerrainSelection.
  There is no CMapTerrainCell class or factory in this build: it is a pre-v9 legacy element name only.

### 7. Terrain Graph — scope only
- Not a separate evaluation engine: the graph editor (qterraingrapheditor.cpp: CQTerrainGraphEditorWidget / View /
  Pane / Popup, CTerrainGraph vtbl 0x181e30018, CTerrainGraphNode vtbl 0x181e301d0) draws the terrain's elements as
  nodes at `graphPosition` with their CTerrainInput links; "Add Terrain Element" creates any terrain element factory;
  TerrainGraphEditor/DeleteSelected (Del); view PanView / ZoomView / ZoomViewInStep/OutStep / FitSelectionInView (F,
  Shift+A) / FitAllInView (A).
- Node types = the 12 element factories above (Paintable, World Height, Image, Composite, Ground, Grass, Detail Objects,
  Group, Prefab Group, Group Inputs, Group Outputs, + Feature base hidden).
- Evaluation (CMapTerrain vf74 0x180ade8d0 → 0x180ae18a0) [D 2026-12-23]:
  1. 0x180adfad0 collects the terrain's elements (0x180adb680 from +0x498: child order, a group's content after the group,
     vf 0x7f0). 0x180adf5c0 visits each once, its inputs first (0x180adb930, connected element 0x180ada7b0). An element gets
     a 0x58-byte record when its own dirty byte (+0x498) is set or an input got one. 0x180ad8920 then links each record to
     its inputs' records (count +0x28, pointers +0x30).
  2. Rounds: take every record that is not done and whose linked records are all done (0x180adc990), in list order. Each
     element makes its jobs (vf 0x800). With two or more jobs and threads on (0x1824fd608 +0x58) they run in the thread
     pool as "UpdateTerrainElements" (0x1817c88d8), else one after the other (job vf 1). After all jobs of the round, in list
     order: element vf 0x808 takes the results, vf 0x810 announces them, the dirty byte is cleared, the record is done
     (0x180addc90). The rounds end when none is ready.
  3. vf74 then marks the ground cells over the outputs that changed (0x180ae04e0, 0x180ae0660) and returns 2.

### 8. Sizes (port estimate, Generic-Internal parity)
- Tool + brush + panel + dialogs (§1-5): small/medium, ~600-900 lines TS: settled except the items in §9.
- Paintable layer data + undo tiles + compressedValues codec: medium (~400 lines) — codec not reversed.
- Ground mesh from displacement + blend materials: medium-large; World Height job: medium (world raytrace);
  Image/Composite layers (CTextureCompositor, terrain_composite shader): large; Grass and Detail renderers: large each.
- Terrain Graph editor UI: large (separate Qt graph view, ~13+ handlers, own bind contexts).
- For CS2 parity: **zero** — the tool, its panel and the graph pane are never created (game id 7).

### 9. Open / not settled
- The source of layer sizeX/sizeY (+0x4d8/+0x4dc; likely from the terrain scales) — not decompiled.
- compressedValues encoding, Ground quadSize default, Grass/Detail
  generation: not read.
- Whether CS2 Hammer draws terrain nodes from a vmap that has them: untested (needs such a vmap).
