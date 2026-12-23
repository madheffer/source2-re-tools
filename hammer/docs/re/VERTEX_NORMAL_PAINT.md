# Vertex Normal Paint (tool 30, CToolVertexNormalPaint)

Hammer's Vertex Normal Paint tool (`toolvertexnormalpaint.cpp`), reversed from hammer.dll build 20261112 (Ghidra
"hammer" project). Port: `web/src/features/vertex-normal-paint/`, stored normals `lib/mesh` + `lib/vmap/stored-normals.ts`.
Marks: [D] decompiled / disassembled, [F] from data files (bindings.json, keybindings.json, classes.json).

## 1. Class, slot, commands

| what | value | |
| --- | --- | --- |
| class | CToolVertexNormalPaint: CBaseTool, IBindTarget, IToolRenderCallbacks, IHitTestable; vftable 0x181e40938 (59 slots), `_at_10` 0x181e40900 (IToolRenderCallbacks), `_at_18` 0x181e40b18 | [D] [F] |
| created | CreateTools 0x180337900: RegisterTool(id 0x1e = 30); constructor inline (§2) | [D] |
| session command | HammerEditorSession `ToolVertexNormalPaint`: binding slot 0x180 → 0x180137fb0(30) = SetActiveTool(30); no default key | [F] |
| toolbar | the palette button is gated by the game setting `VertexNormalPaintEnabled` (0x18097cb10, read by HammerGameSettings_LoadFromGameInfo 0x18097cb80, string 0x18177c088); CS2's gameinfo leaves it off, so the palette has no button (data/hammer.json ui.bars.palette has no tool 30). The tool is reached through the session command | [D] |
| vtable overrides | slot 0 dtor 0x1803c1d40 (→ 0x1803c1d80: frees the four vectors, cache entries by 0x1803c85d0); slot 5 descriptor 0x1803c0f50 (static 0x1803c0fc0); slot 21 Activate and slot 23 EndCurrentOperation = 0x1803c7be0 (Reset, §3); slot 44 OnMouseMove 0x1803c2040; `_at_10` slot 2 render 0x1803c2710. Everything else is CBaseTool's: no properties panel (slot 14 nullsub), cursor slot 51 returns 0 (the default arrow) | [D] |

Context `ToolVertexNormalPaint` (init 0x1803c1039) [F] [D]:

| command | key | phase handlers |
| --- | --- | --- |
| Paint | LMouse | begin 0x40 → 0x1803c7b40; end 0x1c0 and cancel 0x200 → 0x1803c7be0 |
| Erase | Ctrl (modifier) | begin and end → 0x1803c7c70 |
| FreezeNormal | Shift (modifier) | begin and end → 0x1803c7c90 |
| ScaleBrush | MMouse | begin 0x40 → 0x1803c7cb0; drag 0xc0 → 0x1803c7d60 (drag descriptor 0x1803c8010, setter 0x1803c8260) |

## 2. State and convars [D]

Tool fields (constructor in 0x180337900): +0xf8 brush position (0), +0x104 brush normal (0), +0x110 radius and +0x114
saved radius = `hammer_vertex_normal_paint_initial_brush_radius`, +0x118 strength = `…_initial_strength`, +0x11c
painting, +0x11d erase, +0x11e freeze (0), +0x120 ScaleBrush press cursor, +0x128 brush scale (screen units per world
unit, §4), +0x130 undo mesh list, +0x148 mesh cache (0xb8-byte entries, §4), +0x160 normal lines (0x1c bytes: position,
direction, weight), +0x178 debug triangles.

ConVars (static initialisers from 0x18004dd70; the value at ConVar data +0x58):

| name | type | default |
| --- | --- | --- |
| hammer_vertex_normal_paint_initial_brush_radius | float | 32 |
| hammer_vertex_normal_paint_initial_strength | float | 0.03 (0x3cf5c28f) |
| hammer_vertex_normal_paint_brush_screensize | float | 0.002 (0x3b03126f) |
| hammer_vertex_normal_paint_debug_triangulation | bool | false |
| hammer_vertex_normal_paint_cached_mesh_evict_distance | float | 128 |
| hammer_vertex_normal_paint_brush_size_max | float | 100 |

The browser has no console: the convars are their defaults (like hammer_stroke_steps, disp-sculptor.ts). With
debug_triangulation false the weight function gets no debug list (0x1803c2ff0 is never called) and the render's
triangle block draws nothing.

## 3. Commands [D]

- **Reset 0x1803c7be0** (Activate, EndCurrentOperation, Paint end / cancel): painting = 0; lines cleared; every cache
  entry destroyed (0x1803c85d0, last to first); undo mesh list cleared; Invalidate (vf 0x178).
- **Paint press 0x1803c7b40**: the Reset body, Invalidate, painting = 1, Invalidate. Painting itself happens on mouse
  moves (§4): the press does not paint.
- **Erase 0x1803c7c70 / FreezeNormal 0x1803c7c90**: toggle +0x11d / +0x11e on press and on release; Invalidate.
- **ScaleBrush press 0x1803c7cb0**: the active view (the first of session +0x130's view list +0x58/+0x60 whose vf 0x18
  is true); +0x120 = its cursor (view vf 0x50); saved radius = radius.
- **ScaleBrush drag 0x1803c7d60**: same view; the Reset body (stops a stroke); r = (cursor.x − press.x) + saved;
  radius = r when 1 ≤ r ≤ max (100), max when r > max, else 1 (NaN → 1); then UpdateBrush(view, brush position).

## 4. Mouse move and UpdateBrush [D]

**OnMouseMove 0x1803c2040(view, pos, hits)** (called on every mouse move in a view, APP.md: the one direct tool call,
strokes included): with a hit, p = hits[0] position (+0x18) − forward·0.5 (forward 0x1814223c0 as it comes, not
normalized). Without one: return when the brush normal or the brush position is (0,0,0) (x² + y² + z² == 0); the view
segment (0x181420e60 → start, end); n = −forward normalized (0x18009f970); d = n·brush (z, y, x); f3 = n·start − d,
f4 = n·end − d (y, z, x); when |f3 − f4| ≥ 0.001, t = −f3 / (f4 − f3), return unless 0 ≤ t ≤ 1, p = (end − start)·t +
start; else p = start, and return unless |f3| < 0.001. Then UpdateBrush(view, p).

**UpdateBrush 0x1803c6930(view, p)**:
1. brush position = p. s0 = 0x180c344c0(camera + 0x50, p), s1 = 0x180c344c0(camera + 0x50, p + normalize(left))
   (left 0x1814223d0); 0x180c344c0 is 0x180c017c0 through the matrix at camera + 0x2d8 (the one FUN_1814231e0 turns
   into pixels), so s0 / s1 are NDC; +0x128 = |s0.xy − s1.xy|.
2. Box b = p ± radius. Every CMapMesh of the world, static overlays not included (0x180860620(world, append 0x18087f050, "CMapMesh", flag 4: without flag 8 the class must be exactly CMapMesh, vf 0x3c0): instance
   targets skipped with their subtrees, hidden meshes included) whose box +0x134 (0x180865680) touches b (closed
   test) and has no cache entry gets one (0x1803c8470 grow, 0x1803c2380 build).
3. Cache entries, last to first: one whose box no longer touches b grown by the evict distance (128) is destroyed and
   removed; the others' in-range flag (+0xb0) = their box touches b.
4. Debug triangles cleared. With entries and not frozen: over every in-range entry's triangles (a, b, c world),
   w = 0x1803c3bb0(a, b, c, p, radius) (§4.1); w > 0 adds n·w with n = the plane normal 0x180bf8600(a, b, c) (the cross
   (c − a) × (b − a) per its component order, normalized by 0x18009f970). A non-zero sum, normalized by the inline
   VectorNormalize (y² + z² + x²; 0x180bfcdf0 outside [1e-17, 1e17]), becomes the brush normal.
5. Lines cleared. Per in-range entry: frame M = vf 0xa0 (CMapPoint::GetLocalTransform 0x1809eb280: angles and origin,
   no scales), M⁻¹ = vf 0xa8 (0x1809eb2a0); the polymesh; recorded = the mesh is in the undo list. Per cached vertex
   (world position wp): d² = (wp − p)² (y² + x² + z²); when d² < radius²:
   - painting and not recorded: an empty list first opens the undo record (UndoRecordStateWithDesc(active history,
     doc, "Paint Vertex Normals" 0x181e406f0, 0)); the mesh is appended and marked (CUndoManager_MarkElement(mesh + 200, 1)).
     `recorded` is read once per entry, so later vertices append and mark the same mesh again (no effect on the record);
   - falloff = clamp((√d² / radius − 0.5)·2, 0, 1) (the clamp: ≤ 0 → 0, then ≥ 1 → 1);
   - per corner of the vertex (§4.2): row = 0x180cc1130(handle). Painting: target = erase ? the vertex's default
     normal (+0xa0) : the brush normal; t = M⁻¹ rows · target (0x180bfcfa0, rotation only); with the normal stream
     (handle +0x10da) present and unlocked, row < rows (+0x1110): w = (1 − falloff)·strength, n = (t − n)·w + n per
     component, changed; the stream is unlocked again (0x180333b40, which bumps the change counters);
   - with the normal stream (kind 2) and a valid row: a line {wp, M rows · n (stored, local), 1 − falloff}.
   After the vertices, a changed mesh gets vf 0x760(1) (CMapMeshBase 0x1808ef5e0: CMapNode::vf236 and the render
   listeners): **no normal recompute** — the stream keeps what was painted.
6. Invalidate.

### 4.1 Triangle weight 0x1803c3bb0 [D]

The area of triangle abc inside the disc where the brush sphere (centre p, radius r) cuts the triangle's plane
(disassembly: the float return of every path; Ghidra's prototype fixed to `float (…)`):
- centroid g = (a + b + c)·0.3333333; return 0 when max |g − v| + r < |g − p|;
- edge lengths sorted; return 0 when (mid + min) − max ≤ 0.0001 (degenerate);
- plane n = 0x180bf8600(a, b, c), normalized again (0x18009f970), d = n·g; e = n·p − d; return 0 when r² ≤ e²;
- area A = 0x180bfcca0(a, b, c) (½|(c − a) × (b − a)|, its component order); return 0 when A ≤ 0;
- k = the number of corners with |v − p|² < r²; all three: return A;
- ρ² = r² − e² (disc radius²), q = p projected onto the plane (0x1803775b0); per edge the closest point
  (0x180bf5f00, t clamped to [0, 1], 0 when |edge|² < 1e-5) inside the sphere (|x − p|² < r²) counts the edge as cut;
  segment ∩ sphere 0x180bfdfe0 gives the entry / exit parameters; circular segment areas 0x1803c2ee0(x, y, q, ρ):
  h = |closest(q; x, y) − q|, 0 < h/ρ < 1 → θ = V_acosf(h/ρ), (2θ − V_sinf(2θ))·(ρ·ρ·0.5) (NaN → 0), else 0;
- the cases (corners in, edges cut) add triangle areas (0x180bfcca0, each clamped to A) and segment areas, each in the
  decompile's order (the port `triangle-disc-area.ts` names every branch): 1 edge cut → the segment, or π·ρ² minus it
  when q is nearer the far corner than the chord's midpoint; 2 corners in → 2 triangles + 1 segment; 1 corner in and
  2 edges → 1 triangle + 1 segment (π·ρ² minus it by the side test); 1 corner and 3 edges → 3 triangles + 2 segments;
  no corner, 2 edges → 2 triangles + 2 segments (one flipped by the side test); no corner, 3 edges → 4 triangles +
  3 segments;
- no corner in and no edge cut: q outside the triangle (three cross-product sign tests of (q − v)^ against the edges)
  → 0; inside → min(A, π·ρ²) (`LAB_1803c4c01`: the stack slot `center` was reused for A);
- 0x180bfdfe0 leaves its two outputs unwritten on a miss (the stale stack slots: `radius` = r² with its low byte set to
  the AB-cut test, `local_res8` = |g − p| with its low byte set to the BC-cut test); the port keeps them.

### 4.2 Mesh cache entry 0x1803c2380 [D]

+0 mesh; FUN_180cc4600(poly, 0, 0, positions, indices, triangle faces, corner handles): 0x180ccb9e0(poly, mode 0) lists
the faces of the face data store in row order (+0x2ff0) whose flags (+0x2fda) & 7 == 0 and whose material slot (+0x2fbc
into +0x3448) has (word +8) & 5 == 0 (not hidden by UpdateMaterialVisibility), and 0x180cc46f0 triangulates them
(polygon path, subdivided path) with the weld 0x180ca2fe0 (the port shares nav-tool/gather/gravity-mesh.ts'
`polygonTriangles` / `weldPositions` / `vertexNormalF`). World positions = M · local (0x180bfde00); per welded vertex the
corner handles met in index order, unique (FUN_1800c1060); per vertex the default normal 0x1808bf0a0(poly, head of
the first corner 0x180ccae80, M) (the sum of the unit Newell normals of the faces round it through M, normalized).

## 5. Where the normals live [D]

The painted values are the polymesh's face-vertex `normal` stream rows. Nothing recomputes them until an operation
flags a face & 0xd: CHammerPolyMesh::vf10 0x1808e2c30 then runs ComputeNormalsForFaces (0x1808c8e20 → 0x1808c8bf0),
which writes every half-edge into each vertex of the flagged faces (open-row-normals.ts). Saving writes the stream as
`normal:0`; CMapMesh::PostLoadFromFile 0x1809a2aa0 flags nothing (only a mesh with subdivision levels gets
SetFlagsOnAllFaces 5), so painted normals survive save and load.

Port: PolyMesh.normals holds the stored rows that differ from the computed corner normals (display space). The views,
the writer and the in-place save patch read `cornerNormals` (computed with the stored rows in place); EditMesh carries
stored rows with their corners (Corner.pn); `recomputeOpenRowNormals` drops the stored rows of the corners the recompute
reaches; a load keeps the file rows that differ from the computed ones (cache_zoo: 16 of 34,678 corners differ, by one
ulp; the rest are equal). For a rotated node the browser paints in display space and turns the rows back at save
(R⁻¹·n), which can differ from Hammer's local-space blend in the last bit; an unrotated node is bit-exact.

## 6. Render 0x1803c2710 (IToolRenderCallbacks slot 2) [D]

The snap helper's draw 0x18090b430 first (never enabled for this tool: no caller of 0x18090b150 reaches it). Then only
in pass 5 (ctx +0x40), every view (no orthographic test):
- s = screensize / +0x128 (0.002 / NDC per unit), 0.5 when +0x128 ≤ 0;
- colour (r, g, b, a) = (100, 100, 100, 255); painting → g = 255; erase → r = 255; freeze → r >>= 1, g >>= 1, b = 255;
- render layer 6 (0x1812194d0), mode 0x17 (0x18141e850; table 0x181a3e230 flags 0x6: translucent and D_SHADED, which
  FUN_181440ce0 selects as the state table's second half 0x1827472c0 = 64 entries on, the D_SHADED level; depth tested,
  back faces culled); debug triangles in mode 0x1a (none, §2);
- ring 0x181417710(ctx, brush, normal, r, r + 3s, 64 segments, colour) at the brush (frame 0x180bf5770, θ from 0 in
  float steps of 0x181e51d30 (2π) / 64 through V_cosf / V_sinf, vertex = (b·sin θ + a·cos θ)·radius + centre, every
  vertex's normal (0, 0, 1), triangles (Iₖ, Oₖ, Iₖ₊₁), (Oₖ, Oₖ₊₁, Iₖ₊₁)); then at brush − s·n with alpha 100
  and at brush − 2s·n with alpha 30 (0x1e); pop;
- mode 6 (flags 0x3: wire, translucent): each line with weight > 0: colour (|d.x|, |d.y|, |d.z|)·255 (the dot with each axis, truncated), alpha
  weight·255, from the vertex to vertex + d·s·16 (0x181415c40); pop;
- layer 0xc (a later sort layer), mode 0x1d (flags 0: opaque, unshaded): the brush ring again with alpha 200; pop.

## 7. Port map

| Hammer | port |
| --- | --- |
| state, convars, Invalidate | `vnp-state.ts` (outside the editor store: it changes per mouse move) |
| 0x1803c3bb0 and helpers 0x1803c2ee0 / 0x180bf5f00 / 0x180bfdfe0 / 0x1803775b0 / 0x180bfcca0 / 0x180bf8600 | `triangle-disc-area.ts` (every branch; tests against a sampled area) |
| world walk 0x180860620, box +0x134, cache entry 0x1803c2380 | `vnp-cache.ts` (face filter mode 0 through `polygonTriangles`' `keep`, nav-tool `gravity-mesh.ts`) |
| OnMouseMove 0x1803c2040, UpdateBrush 0x1803c6930 | `vnp-brush.ts`; one `editNodes` per tick, chained per stroke ("Paint Vertex Normals") |
| commands, Activate / EndCurrentOperation | `vnp-commands.ts`, registered from `app/register-commands.ts`; hover hook in `viewport/components/Viewport.tsx` |
| render 0x1803c2710 | `vnp-draw.ts` (buffers), `components/VertexNormalPaintOverlay.tsx` (mounted in `SceneOverlays.tsx`, every view; D_SHADED by `collision-materials.ts withShaded`) |
| normal stream rows | `PolyMesh.normals` (`lib/mesh`), `lib/vmap/stored-normals.ts` |
| (browser-only) redraw of a tick | `lib/mesh/normals-only.ts` + `world-meshes/world-chunk.ts` `patchNormals`; program prewarm `vnp-materials.ts` (docs/PERFORMANCE.md "Vertex Normal Paint") |

Port notes:
- The mesh box is the mesh's own vf188 box: children only widen +0x134, and nothing the brush weights or paints lies
  outside the mesh's own box, so no result depends on them.
- A cache entry keeps the positions and handles it was built with until it is evicted, as Hammer's does (Undo / Redo
  call FinishCurrentOperation, which this tool leaves empty). A cached handle resolves only in the mesh table it came
  from: when the node's face table is replaced (an undo of a topology edit while the brush is near), its corners give
  no row (0x180cc1130's −1), and the positions stay as cached.
- Painting blends the display-space row: an unrotated node is bit-exact with Hammer's local blend; a rotated one can
  differ in the last bit (§5).
