# Locator tool (CToolLocator, tool 35, Shift+L) and the mesh / path locators

hammer.dll 20261112 addresses (Ghidra/ReVa build). The 20261124 addresses come from `tools/re/fnmap.py`. Every
function listed here is byte-identical modulo addresses (`fn-same`):
- the tool's own functions (0x18033xxxx), 0x18004d450, 0x1800567f0, 0x1800577d0, 0x1802e1080 and 0x180313770 keep
  their address;
- the map-node and math functions from 0x1808xxxxx up are 0x10 lower (0x180b29290 → 0x180b29280, 0x1808af460 →
  0x1808af450, 0x1814219b0 → 0x1814219a0);
- vtables: CToolLocator 0x181e370d8 → 0x181e370f8 (render subobject 0x181e370a0 → 0x181e370c0, hit-test subobject
  0x181e37058 → 0x181e37078), CMapMeshLocator 0x1817da7c8 → 0x1817da7d8, CMapPathLocator 0x1817edf00 → 0x1817edf10,
  CMapLocator 0x18179f258 → 0x18179f268;
- data: DAT_186783ea8, DAT_182504588 and DAT_18250c5e8 are unchanged.

Names are in `tools/re/names/manual_locator.json`.

Tags: [D] = read from the decompile or disassembly; [I] = the port's choice where the binary gives no answer, or a
browser difference; [O] = still open.

Source file: toollocator.cpp. The tool places locators, small transform nodes, on mesh faces and path curves. A
locator becomes a child of the mesh or path it was placed on and follows it from then on.

## 1. Classes [D]

| class | factory | display name | base |
|---|---|---|---|
| CToolLocator | CreateTools 0x180337900 | Locator (palette) | CBaseTool |
| CMapMeshLocator | 0x180b28e80 ("CMapMeshLocator", mapmeshlocator) | "Mesh Locator" (factory); GetDisplayName vf187 = CMapLocator's "Locator" | CMapLocator → CMapTransform |
| CMapPathLocator | 0x180b71290 (desc 0x180b716b0, mappath.cpp) | "Path Locator" | CMapLocator → CMapTransform |

CMapLocator's vf 0x7f0 model is `models/editor/axis_helper_thick.vmdl`. Each class has its own precache handle, and
all of them name that same file:

| handle | used by | set in |
|---|---|---|
| DAT_186783ea8 | the tool | 0x18004d450 |
| DAT_182504588 | CMapMeshLocator | 0x1800567f0 |
| DAT_18250c5e8 | CMapPathLocator | 0x1800577d0 |

## 2. CToolLocator [D]

Vtable slots (DOCUMENT/APP numbering):

| slot | address | what |
|---|---|---|
| vf0 | 0x1803354e0 | destructor |
| vf5 | 0x180334bd0 | bind descriptor; registration 0x180334c40 |
| vf9 | 0x180335650 | Init: +0x228 = CHammerModelInstance (FUN_180983250) of DAT_186783ea8 |
| vf10 | 0x180335730 | Shutdown: frees +0x228 |
| vf21 | 0x180335760 | Activate |
| vf23 | 0x180335910 | EndCurrentOperation |
| vf37 | | WantsSelectionStencil, true |
| vf38 | 0x180336e10 | GetSelectionOutlineColor: 0xff20e080 = (128, 224, 32); ported in `models/selection-outline.ts` |
| vf44 | 0x180335a40 | OnMouseMove → hover FUN_180336890 |
| vf54 | 0x1802e1080 | snapping: the document snap flag XOR the ToggleSnapping key (shared) |

Fields:

| offset | what |
|---|---|
| +0x128 | the hover hit (a 0xd0 record) |
| +0x130 | the path parameter |
| +0x200 | the hover position, followed by its rotation (a quaternion) |
| +0x220 | the hover node |
| +0x228 | the preview model |
| +0x230 | the placed list (count, array) |

### 2.1 Bindings

| command | keys | handler |
|---|---|---|
| HammerEditorSession/ToolLocator | Shift+L | SetActiveTool(35) |
| PlaceLocator | Space, LMouse | 0x180337190 → 0x180337030 |
| Finish | Enter, NumEnter | 0x1803371a0 |
| Cancel | Esc | 0x1803371a0 (same as Finish) |
| ToggleSnapping | held modifier | read by vf54 |

### 2.2 Activate / EndCurrentOperation

**Activate** does three things:
1. `0x1808a2f10(selSet, 0, 1, 0)` empties the current selection set.
2. `FUN_180891ba0(doc, 2)` sets COverlayRenderable +0x70 to 2, which turns the selection tint off.
3. It hit-tests the view under the cursor (view vf 0x18, then vf 0x50 / 0x68 with flags (0, 1, 0)) and runs the hover.

**EndCurrentOperation** clears the hover hit, position and rotation, sets the node to null and the placed count to 0,
and calls `FUN_180891ba0(doc, 0)`.

### 2.3 PlaceLocator 0x180337030

Nothing happens without a hover node. With one, every click does this:
1. `UndoRecordStateWithDesc(history, doc, "Place Locator", 0)`, so each placement is its own record.
2. For a path: FUN_180812e50(path, t) makes the locator (factory), adds it as a child (FUN_1808794d0), calls
   SetPathParameter(t) (FUN_180b71880) and records the creation (FUN_18086e270).
3. For a mesh: FUN_1809a8020(mesh, face, position) makes the locator (factory 0x180b28e80), adds it as a child,
   calls SetOrigin(position) (0x180a1f980), then SetFace (FUN_180b29250 → FUN_180b29290), and records the creation.
4. The new node is appended to +0x230.

### 2.4 Finish / Cancel 0x1803371a0

If any locators were placed, `FUN_1808a3060(selSet, list, 1, 1)` runs on the current set:

| call | what |
|---|---|
| vf 0x220 | begin |
| FUN_180894790 | |
| vf 0xb8 | clear (mode 1) |
| vf 0x38 | add the list (mode 2) |
| vf 0x228 | end |

A component set's vf 0x38 only takes CMapMesh nodes (and their children), so placed locators leave it empty
([G21 backup](I_CLOSED_G21_MISC.md)). There is no undo record. Then `SetActiveTool(g_SelectionModeToToolId[mode], 0, 0, 1)`.

## 3. Hover FUN_180336890 [D]

It invalidates the view (vf 0x178), then resets the hover. It walks the 0xd0-byte hits in list order:
- **The first CMapPath hit:** FUN_180336330 gives the position, the tangent and t. The rotation is
  AngleQuaternion(VectorAngles(tangent)). It stores the position (+0x200), the node (+0x220), the hit (+0x128) and t
  (+0x130), then stops.
- **The first CMapMesh hit whose face handle (hit+8) is valid:** the position is FUN_180335b50 and the rotation is
  AngleQuaternion(FUN_180b28650 face frame). Then it stops.
- Any other hit is passed over.

### 3.1 0x1808af460(ctx, P, A, B, maxDist, gridFlag, &out, &frac)

This is CUT_TOOL.md §3, plus the `frac` output. Success gives frac = |best − a| / |b − a| in work-plane space.
Failure gives out = (0, 0, 0) and frac = the parameter of the closest point.

### 3.2 FUN_180335b50 (mesh)

1. With snapping off (vf54), the result is the hit point.
2. With snapping on, it starts from the face's listed world vertices (0x180cc2d40 with the mesh's vf 0xa0). It takes
   the nearest one (strict <, starting from FLT_MAX).
3. With snap flag 2 (grid), for each edge (i, i+1 mod n) it calls `0x1808af460(ctx, hit, a, b, FLT_MAX, 1)` and takes
   the output when it is nearer the hit. A failed call outputs (0, 0, 0), and that point competes too.
4. Then `0x1808afd30(ctx, hit, face world plane (0x180cc2c40), 1)` gives a point. It is taken when it is nearer and
   inside the face polygon (0x180d1c750 + 0x180d23980).

The CSnapContext is (GetGridSize(), FUN_180886290, a copy of the work plane at doc+0xda8, tool+0x98).

Port: `features/locator/locator-snap.ts` meshHoverPoint. [D] (2026-12-11; was [I]) The plane distance is −d of the
Newell plane: 0x180cc2c40 gathers the face's world points (0x180cc3290) and calls 0x180bfb320, which returns the
Newell normal / (len + FLT_EPSILON) and d = −(n_raw·Σp) / (count·(len + FLT_EPSILON)); 0x180cc2c40 stores
plane+0xc = d ^ 0x80000000 = n̂·centroid. 0x1808afd30 reads the plane as n·x = plane[3] (line 121: dot(p, n) −
param_3[3]; grid branch lines 130–133 map n·plane[3] to work-plane space). Port already matched (`newell` in
lib/mesh/f32.ts, `snapOnPlane(hit, n, −d)`); test: locator-snap.test.ts, a face at z = 40 off the grid planes
(fails with the sign flipped).

### 3.3 FUN_180336330 (path)

1. t starts at 0 with the distance to the first node (FUN_18081a110). If the last node (FUN_18081a240) is strictly
   nearer, t is 1.
2. It builds the curve (FUN_18081ee50(path, 1)) and tessellates it (FUN_180c1a780(curve, 1, 0.01)).
3. Per tessellated segment it calls `0x1808af460(ctx, hit, p_i, p_{i+1}, FLT_MAX, vf54())`, so the grid flag means
   "snapping on". A success that is nearer sets t = lerp(param_i, param_{i+1}, frac).
4. A non-finite t becomes −1. If t is in [0, 1], it evaluates the curve there (0x180c1aa50). Otherwise the position
   and tangent are zero.

Port: pathHover.

### 3.4 Path hits [D]

Hammer hits a CMapPath through the shape it draws while the render context has its pick target set:

```
CMapView::HitTestMapObjects → IHitTestable vf0 (CMapNode 0x180855410) → FUN_181420ba0 → FUN_1814478b0
CMapPath::vf2 0x18080e0e0 → FUN_18081d2d0(path, ctx, draw, …, hitTest = 1) → FUN_18081d620 per segment
```

- When: the path is drawn (path or a node selected, or ShowHelpers && !ShowGameObjectsOnly), or its class has the
  KV3 flag `always_hit_test` (then the hit shape alone, nothing drawn).
- Per segment the Bézier is sampled at 24 points (CBezierCurve::Sample 0x180313770), the same polyline the path draws.
  FUN_18140eba0 sets the pick target to the path, then FUN_18141b690 draws a **4-sided tube** round it:
  - radius at the segment's first / last point = max(0.03125, FUN_1814219b0(point, **8 px**), path+0x1860), linear
    by point index between them. FUN_1814219b0 is the world length of 8 px across the screen at that point (two rays
    ±4 px cut at the point's distance). path+0x1860 is −1 from the CMapPath constructor 0x18080cb00 (+0x185c = 16,
    +0x1864 loop = 0) and nothing writes it (a byte scan finds no other store).
  - ring at point i (FUN_18140f4c0): direction FUN_18140fef0 (first d0; inner d(i−1) + d(i), the first inner with d0
    normalised; last d(n−2)); axes FUN_180bfd030 (right = normalize(−dy, dx, 0), up = d × right; for d ≈ ±Z right =
    (0, 1, 0), up = (−dz, 0, 0)); vertex k = p + r(sin a·right + cos a·up), a = k·2π/4 (0x18141b755: 2π).
- The hit is the cursor ray's nearest crossing of the tube's triangles; the hit point goes to FUN_180336330 (§3.3).

- The tube has no index buffer: FUN_18141b690 writes a plain triangle list of (n − 1) · sides · 6 vertices (0x38 bytes
  each, allocated at 0x18141b9e2) and hands it to the context's vf 0x20 (0x18141c122). Rings are built two at a time
  into a ping-pong pair (FUN_18140f4c0 at 0x18141b9a1 for ring 0, 0x18141ba91 per next ring); vertex k of a ring is
  angle k (sin table at +0, cos at +4, 0x18141b78c / 0x18141b798). Per ring pair A = ring i, B = ring i + 1 the inner
  loop walks (kp, k) = (sides − 1, 0), (0, 1), … and copies, in order, **B[kp], A[k], A[kp]** and **B[k], A[k], B[kp]**
  (0x18141bb4d … 0x18141c0a0). So every side quad is split on the diagonal **A[k]–B[kp]**. **[D], port already
  matched** (its triangles were (A[k], A[k+1], B[k]) and (B[k], A[k+1], B[k+1]), the same diagonal); `tubeHit` now
  lists them in Hammer's vertex order.

Port: `features/locator/locator-path-hit.ts` (ray vs tube, a box reject per segment first; the hit sorts with the mesh
hits by distance from the eye). Measured on cache_zoo: 3 px off the curve hits, 12 px misses. Cost (node, 50 runs):
one hover tick's tube tests on a 12-node path p95 0.004 ms, max 0.02 ms; 1001 segments that all pass the box reject
(184 triangles each) p95 14.7 ms, max 18.0 ms.

## 4. Render [D]

### 4.1 Tool render vf2 0x180336e30

It skips view type 4 (ctx+0x40). It draws only when there is both a hover node and the preview model:
- Scale = max(1, FUN_1814219b0(view, pos, 32) × 0.0625), uniform.
- It pushes the hover transform, draws the model with render flag 0x100000 (SelectionStencil) around it, and pops.
- For a mesh hover it then calls FUN_180b29050 (§4.2).

Port: `components/LocatorOverlay.tsx`. The preview's group joins `toolStencil` (models/selection-outline.ts), so the
outline pass rings it in the tool's outline colour (vf38) with the selection stencil.

### 4.2 FUN_180b29050(ctx, mesh, face): the face highlight

It calls 0x1808fa040 with flags 3:
- **fill:** render mode (3 & 8 | 0xe0) >> 3 = 0x1c, colour (0x28, 0xdc, 0xff), alpha (int)(DAT_1824c956c 0.18 × 0.75
  × 255) = 34;
- **edges:** layer 7, mode 5, width 2, colour 0xffffdc28 (the same RGB, opaque).

Port: `components/LocatorFace.tsx`.

### 4.3 Selection tint

COverlayRenderable +0x70 = 2 for as long as the tool is active, so the selection tint is not drawn. Port:
`models/components/SelectionOutlinePass.tsx` (`activeTool !== 35`).

## 5. CMapMeshLocator [D]

Fields:

| offset | what |
|---|---|
| +0x4a8 | face handle |
| +0x4b8 | listed face vertex handles (count; pointer at +0x4c0) |
| +0x4d0 / +0x4d8 | weight count / weights |
| +0x4e8 | re-entrancy flag |

Vtable overrides:

| slot | what |
|---|---|
| vf94 | GetSelectionRoot = this (0x1800969c0) |
| vf117 | IsSelectable = false |
| CanSnapToGrid | false |
| SnapsToSurface | true |
| IsSurfaceLocator | true |
| vf 0x138 | the parent's GetMapMesh |
| vf 0x808 | 10.0 (CMapLocator: 0) |

### 5.1 Face order and frame

The face's vertices are listed from its first half-edge, each at that half-edge's head (0x180cc2d40 / 0x180ccb220). In
PolyMesh terms that is face[1] … face[0] (WORKPLANE.md §3.2).

FUN_180b28650 builds the face frame:

```
N = world Newell normal (0x180cc2c40 → 0x180bfb320)
X = normalize(p1 − p0)          // the first two listed world vertices
Y = N × X
Z = N
angles = MatrixAngles (0x180bfc760)
```

### 5.2 Weights and place

**FUN_180b29290** computes the weights:
1. The origin goes into mesh-local space (the mesh's vf 0xa8 inverse).
2. It takes the face-local positions (0x180ccb220, identity matrix) and their Newell plane (n, d).
3. p' = p − n(n·p + d).
4. Weights = mean value coordinates 0x180c3d270(positions, p').
5. Then FUN_180b29890.

**0x180c3d270**, mean value coordinates (port: `lib/mesh/mean-value-coords.ts`):

```
n = 1 → weight 1
prev = unit(v[n−1] − p)
ref  = (v[0] − p) × prev
per i:
  d = v_i − p
  r = |d|
  r < FLT_EPSILON → all 0, w_i = 1, done
  u = d · (1/r)
  c = u × prev
  s = max(|c|, FLT_EPSILON)
  sign = c·ref ≥ 0 ? 1 : −1
  t_i = sign · (1 − u·prev) / s
  prev = u
w_k = (t_k + t_{k+1 mod n}) / r_k      // computed from the last k down
then each w_k / Σ
```

**FUN_180b29890** places the locator. It needs a weight count that matches, the parent mesh, and the re-entrancy flag
clear. Then:
- local = Σ w_i · pos_i, then to world through vf 0xa0;
- the angles of the face frame;
- SetOriginAndAngles 0x180a1f9e0.

**FUN_180b29680:** if the listed vertex handles are unchanged, it places from the weights. Otherwise it runs
FUN_180b29290.

Port: `lib/mesh/mesh-locator.ts`. In the browser, world = origin + Σ w_i · display_i, and the weights are taken in
mesh-local space through the node's angles.

### 5.3 Follow triggers

| trigger | condition | call |
|---|---|---|
| CMapMesh::vf1 0x1809a48d0 (op listener) | scope mode (node+0x3c8) == 1 | every child mesh locator → FUN_180b29680 |
| FUN_1809ba770(mesh, changed faces) | the locator's face is in the set | that child → FUN_180b29680 |
| vf16 OnTransformChanged 0x180b27cc0 | reason 3, flag clear; parent scope mode != 0 | FUN_180b29680 |
| (same) | reason 3, flag clear; parent scope mode == 0 | FUN_180b29290 |

**vf26 0x180b27e40** (a transform from a gizmo record; record type = the helper: 0 translate, 2 rotate, 3 scale, 4 box):
1. new = origin + the record's move of it.
2. **Type 0 (translate):** if the record has a surface hit (+0xe0) whose face handle (+0x100) is a live face of the
   *parent* mesh (the hit's own mesh is not compared) and differs from +0x4a8, the locator takes that face and runs
   FUN_180b29290. No clamp. The hit fields come from CTranslateGizmoHelper vf52 0x1806bf6c0 (helper +0x20 is the
   record): +0xe0 = a perspective trace (flags 0x8888) hit, +0xf0 its normal (trace +0x24), +0x100 the trace's +8
   (the face handle).
3. **Any other type:** FUN_180b28bc0(mesh, face, old, new) clamps: the face's world vertices (0x180cc2d40); fewer than
   3 → new; else FUN_180d1c750 triangulates them and FUN_180d1eb70 → FUN_180d1f190 clips the segment old → new
   against every triangle's prism (FUN_180d1ec80: per edge prev → cur the plane through the edge midpoint with normal
   N × normalize(cur − prev); no projection on the face plane), joins the pieces across shared edges
   (FUN_180d23d80 / FUN_180d248b0, points snapped within min(1, size / 10000)), sorts them along the segment
   (FUN_180d21150) and lists start / end pairs (FUN_180d223f0). Two or more points → the last one, the far end of the
   furthest piece; else new.
4. SetOrigin (FUN_180a1f980) → OnTransformChanged → FUN_180b29290.

The gizmo listener restores the snapshots every tick, so old is the drag's begin state (SELECTION.md §8).

**Face identity.** +0x4a8 is a face handle (index | serial << 22) and +0x4b8 the listed vertex handles. A mesh op keeps
the handles of the faces and vertices it keeps, whatever their dense positions become (swap-delete). FUN_180b29680
compares the listed vertex handles with the kept ones. A dead face handle lists no vertices: the count differs, so
FUN_180b29290 runs (+0x4a8 is not 0x3fffff, so it goes on with no vertices), and FUN_180b29890 with 0 weights sums
nothing: the locator goes to the mesh's origin (vf 0xa0 of 0 0 0), with angles FUN_180b28650 gives an invalid face
(0 0 0). Example: Extrude (BevelFaces 0x180c981a0, `lib/mesh/extrude-faces.ts`) frees the extruded face and makes the
cap a new face, so a locator on an extruded face drops to the mesh origin. Checked on cache_zoo: the cap gets handle 1
and handle 0 is dead.

Port:
- `features/locator/locator-move.ts` locatorVf26, run by the object gizmos per tick on the begin state
  (`viewport/gizmo-target.ts` objectsTarget `each`). The surface record carries the trace's face (`surface-align.ts`
  SurfaceRecord.face, set in `TranslateGizmo.tsx`), and `translate(delta, hitFace)` passes it on;
- `lib/mesh/face-clamp.ts` clampToFace (any triangulation gives the same union, so the ear choice does not matter);
- `features/locator/locator-follow.ts`: a parent's change → FUN_180b29680; a locator moved or given a face by itself →
  FUN_180b29290. LocatorData keeps `handle` (face) and `verts` (vertex handles, `mesh-locator.ts` vertexHandles); the
  face index is `faceOfHandle` in the mesh as it is (`half-edge-order.ts`).

**faceIndex of a dead handle [D], port changed to −1.** FUN_180cdabc0(mesh, handle) returns the dense index only when
index != 0x3fffff, index < the slot count (+0xa0) and the slot's handle (+0xa8 table, +8) has the same index and serial
(bits 22+); otherwise **0xffffffff** (0x180cdabc0). PreSave vf125 0x180b279e0 writes that as `faceIndex`, so a dead
handle saves −1 (and with no parent mesh, vf 0x138 = 0, PreSave adds no attribute). On load, PostLoad vf127 0x180b27ae0
takes FUN_180ce3430(mesh, index): an index outside [0, count (+0x88)) gives the invalid handle 0x3fffff, and
FUN_180b29290 returns at its head (0x180b29290: counts cleared, `(+0x4a8 & 0x3fffff) == 0x3fffff` → return), so the
locator keeps the file's origin and the next save writes −1 again. A later parent change (FUN_180b29680) lists 0
vertices for it, equal to the cleared count, and FUN_180b29890 places it from 0 weights at the mesh origin, as for a
dead handle; a move of its own (FUN_180b29290) leaves it where it was moved.

Port: `locator-follow.ts` followMesh sets face −1 for a dead handle (handle kept) and for the invalid one (no handle, its
own move keeps the new origin); `lib/vmap/locator-data.ts` settleMeshLocators turns a loaded index out of range into
face −1 and keeps the file's origin. The old behaviour kept the stale index, which also drew the old face's highlight
(SelectedLocatorFaces) for a locator whose face was gone. Cost (node): followMesh on a dead / invalid handle with a
20k-face parent p95 0.010 / 0.006 ms, max 0.039 / 0.012 ms (50 runs); settleMeshLocators with 500 out-of-range
locators p95 0.11 ms, max 0.16 ms (30 runs).

### 5.4 Serialization

- **vf125 PreSave 0x180b279e0** adds an int attribute `faceIndex` = FUN_180cdabc0(handle), the dense face index,
  after every other attribute. **vf126 PostSave** removes it again.
- **vf127 PostLoad 0x180b27ae0** reads `faceIndex` and removes it. FUN_180ce3430(index) gives the handle, then
  FUN_180b29290 runs.
- There are no embedded properties: 0x1821e1ed0 is an empty CDefaultToolAttrTableForStruct.

Port: `lib/vmap/locator-data.ts`. On load, `settleMeshLocators` runs FUN_180b29290 for every mesh locator.

### 5.5 Render vf2 0x180b27d40

It runs CMapLocator::vf2 first. Then, if the locator is selected (FUN_180866d90) and its parent mesh is not, it draws
the face highlight FUN_180b29050. Port: `components/SelectedLocatorFaces.tsx`.

## 6. Path curve [D]

Port: `lib/mesh/path-curve.ts`.

- **FUN_1808138a0(path, mode 1, records)** builds 0x24-byte records: world pos, inTangent (FUN_180824930 isOut 0) and
  outTangent. The nodes are the path's CMapPathNode children. With closedLoop, n > 1 and supports_loop, it appends a
  copy of record 0. Fewer than 2 records gives an empty curve.
- **Segment i** is a Bézier: P0 = pos_i, P1 = pos_i + out_i, P2 = pos_{i+1} + in_{i+1}, P3 = pos_{i+1}.
- **0x180823a10(bez, tol, &N)** measures a segment:
  - power basis a = 3P1 − P0 − 3P2 + P3, b = 3P0 − 6P1 + 3P2, c = 3P1 − 3P0;
  - the polyline length through N = 2, 4, 8 … points at u = i·(1/(N−1));
  - it keeps doubling while tol/100 ≤ |L − Lprev| / L, until N ≥ 129. The N it writes back can therefore be 256 (it
    writes N after the last doubling). It returns the last L.
- **0x180c1d7a0** builds the knots. The segment lengths are measured with tol 1.0 and stored at curve+0x38, with the
  total at curve+0x48. Knots are 0, then cumulative / total (when total > 0).
- **0x180c1cf50** finds the segment of t:
  - t is clamped to the knots; the result is the first i whose next knot is above t, at most the last segment;
  - −1 when there are no segments;
  - it caches a hint at +0x4c, and scans linearly under 64 segments, otherwise binary search.
- **0x180c1aa50(curve, t, pos, tan, flags)** evaluates:
  - u = (t − k_i) / (k_{i+1} − k_i), clamped, or 0 for equal knots;
  - tan = the normalised derivative (0x180c1af60), zero below 1e-17.
- **0x180c1a780(curve, 1, tol) → 0x180c17ec0** tessellates (mode 1). Per segment:
  - N comes from 0x180823a10(bez, tol); the third output is the count, read at 0x180c181e3;
  - 0x180313770 samples N points with u accumulating += 1/(N−1);
  - a later segment first drops the previous segment's last point;
  - each point gets a parameter clamp(k_i + (k_{i+1} − k_i)·u).
- **VectorAngles 0x180bfb7f0:**
  - yaw = atan2(y, x) · 57.295776, +360 if negative;
  - pitch = atan2(−z, √(x² + y²)) · 57.295776, +360 if negative;
  - x = y = 0 → yaw 0, pitch 90 (z ≤ 0) or 270;
  - roll 0.

## 7. CMapPathLocator [D]

Fields: +0x4a8 float t, +0x4ac re-entrancy flag.

### 7.1 pathParameter

An embedded property: float, "Path Parameter", range 0..1, registered by FUN_180b71340 under
"hammer_embedded_properties". Its setter FUN_180b71230 calls FUN_180b71880. In the vmap it is a float attribute of the
element.

**FUN_180b71880**:
1. Clamps t to [0, 1] (maxss 0, minss 1: NaN → 0, §7.2).
2. Only if t changed and the parent is a CMapPath (and the flag is clear): builds the curve (path, 1), evaluates
   0x180c1aa50(t, flags 0), sets angles = VectorAngles(tangent), and calls SetOriginAndAngles.

At creation FUN_180812e50 calls this right after the factory (0x180b71290). The constructor sets +0x4a8 = 0
(0x180b70e78), so a locator made at exactly t = 0 is not placed: it stays at the world origin with angles 0 until its
path is re-evaluated (CMapPath vf74 on a dirty path). Port: `locator-tool.ts` placeLocator.

### 7.2 Follow and gizmo

- **CMapPath::vf74 0x18080fac0** on a dirty path (+0x1865): every child path locator → FUN_180b71a00 (the same
  evaluation).
- **vf26 0x180b70bb0:** t += (delta · tangent at t) / curve length (FUN_180c1d740 = curve+0x48), then FUN_180b71880.
  SetOrigin alone (a property edit) does not change t.

Port: `features/locator/locator-path.ts`, `locator-follow.ts` (dirty path), `locator-move.ts` (vf26, from the gizmo's
begin state).

**A zero-length curve [D], port changed (it kept t; Hammer resets it to 0).** vf26 0x180b70bb0 evaluates the tangent
at t (0x180c1aa50, flags 0) and calls FUN_180b71880((y·ty + z·tz + x·tx) / FUN_180c1d740 + t) with no guard. A
zero-length curve has curve+0x48 = 0 and a zero tangent (the derivative is exactly 0, below 1e-17), so the step is
0 / 0 = NaN. FUN_180b71880 clamps with `maxss xmm1, 0` then `minss xmm1, 1.0` (0x180b71898 / 0x180b7189c): maxss returns
its second operand on NaN, so t becomes **0**. The ucomiss at 0x180b718a4 then places the locator only when 0 differs
from the stored t; at t = 0 nothing is set and the locator keeps its begin state (vf26 does not call the generic
transform). An empty curve (fewer than 2 records): 0x180c1aa50 finds no segment (FUN_180c1cf50 = −1) and returns 0
without writing, so vf26 sees tangent 0 and length 0 (NaN → 0 the same way), and FUN_180b71880 / FUN_180b71a00 place
the locator at the zeroed outputs: origin 0 0 0, angles VectorAngles(0 0 0) = (90, 0, 0).

Port: `locator-path.ts` clampParameter (maxss / minss), movedParameter (no guard, Hammer's sum order), pathPlace (an
empty curve gives origin 0 0 0, angles 90 0 0); `locator-move.ts` returns the begin state when the clamped t is
unchanged or the parent is not a CMapPath. Cost (node, 50 runs): the vf26 step on a 12-node path p95 0.009 ms, max
0.011 ms; on a zero-length curve p95 0.003 ms, max 0.020 ms.

**Load.** PostLoad of a path locator is CMapNode's (vf127 0x180852430): it applies the embedded pathParameter through
its setter FUN_180b71230 → FUN_180b71880, which places the locator when t differs from the constructor's 0. A t = 0
locator keeps the file's origin and angles. CMapPath's PostLoad 0x18080dca0 only numbers its path nodes
(FUN_1808273f0) before CMapEntity's; it does not mark the path dirty. Port: `locator-follow.ts` loadedPathLocators,
run on a new document (nodes replaced with empty undo and redo lists).

## 8. CMapLocator render vf2 0x180b65900 [D]

When the node is visible (+0x370) and has a model instance (+0x498), it draws the model with:
- the node's world transform (vf 0xb0);
- scale vf 0x7f8 (1, 1, 1);
- tint vf 0x800 (white).

Port: `viewport/components/NodeObject.tsx` draws locators through EditorModel with
`{ helper: 'editormodel', model: axis_helper_thick, bounds: 2 }`, which goes through the model batch.

### 8.1 Hit test and selectability [D]

- CMapLocator's IHitTestable vf0 0x180b65bc0 runs the node's own test (its model), then, when vf 0x808 returns a
  radius > 0, intersects the ray with a sphere of that radius round the origin (FUN_180bfe3b0) and adds the hit with
  the normal from the centre (FUN_181429ee0). CMapMeshLocator and CMapPathLocator share vf 0x808 0x180b280a0 = 10.0;
  CMapLocator's is 0 (0x1800c60c0). Port: `components/LocatorPickSphere.tsx` (an exact sphere on the pick layer),
  mounted by NodeObject for locators.
- vf117 IsSelectable is false for both (0x18009db60). Its only node reader is CMapNode::vf115 (!vf117), and vf115's
  only reader is 0x18086c9c0, the second hidden callback (attr +0xe8, OVERLAYS_NAV_DETAIL.md "Hidden rows") of the
  `transformPin` attr "Pinned To": hidden when IsTerrainElement (vf109) || !IsSelectable. The other byte-pattern hits
  for +0x3a8 / +0x398 are other interfaces. Nothing in picking or selection reads it. Port: `PropertyTree.tsx` shows no
  Pinned To rows for a locator.

## 9. Port map

| RE | port |
|---|---|
| §2 tool, commands, activation | `features/locator/locator-tool.ts`, `locator-commands.ts`, `locator-store.ts` |
| §3 hover | `locator-snap.ts`, `locator-path.ts`, `locator-path-hit.ts` |
| §5.3 / §7.2 vf26 | `locator-move.ts`, `lib/mesh/face-clamp.ts` |
| §8.1 pick sphere | `components/LocatorPickSphere.tsx` |
| §4 render | `components/LocatorOverlay.tsx`, `LocatorAxisModel.tsx`, `LocatorFace.tsx`, `SelectedLocatorFaces.tsx` |
| §5 mesh locator | `lib/mesh/mesh-locator.ts`, `lib/mesh/mean-value-coords.ts`, `features/locator/locator-follow.ts` |
| §5.4 / §7.1 vmap | `lib/vmap/locator-data.ts` (load.ts / save.ts hooks) |
| §6 curve | `lib/mesh/path-curve.ts` |

The follow works off the document (`locator-index.ts`):
- an editNodes change patches the index from the edit trail;
- the locators move in the same document state, with an edit trail and no undo record of their own (the operation's
  record already holds the document before the change);
- the cost of each change is the changed nodes plus their parents' locators.

A placement appends one node with an edit trail, recorded through `recordAux("Place Locator", …, before)`.

## 10. Browser check (cache_zoo, 2026-12-10)

Own vite on :5194, one headless Edge from `tools/edge/edge-slot.mjs`, the Locator tool on a 128 × 256 upward face of
mesh 27183 and on a two-node path made over it. Screenshots in the session scratchpad (`loc/shots/1…9`).

| check | result |
|---|---|
| face hover, snapping off / on | (−1455, −4157, 136) / (−1472, −4160, 136) on the grid-64 segment snap; angles (0, 180, 0) |
| path hover, snapping off / on | t 0.58505 / 0.48 (grid crossing); 3 px off the curve hits, 12 px misses (falls to the mesh) |
| place + Finish | CMapMeshLocator under the mesh, "Place Locator" undo, the locator selected, tool 0 back |
| face highlight, preview outline | fill and edges drawn; the hover model ringed in the tool's green |
| mesh drag (30 chained editNodes ticks) | the locator moved with the mesh (+60, 0, 0) |
| face extrude | the face handle dies (cap = new handle), the locator drops to the mesh origin (§5.3) |
| path node drag (+80 Y on the far node) | t kept, origin +40 Y, angles 0 21.8 0 |
| save → reload | both locators come back with the same origin, angles, face / t |

Costs (headless Edge, 1600 × 1000, the full cache_zoo document):
- hover tick (updateHover incl. the view trace): 0.57 ms on a face, 0.49 ms near a path;
- mesh drag tick with a locator child: 4.16 ms against 2.75 ms for the same editNodes on a mesh with none, so the
  follow adds ~1.4 ms per tick (max tick 34.7 ms, the first);
- the extrude edit with its follow: 28.5 ms.

## 11. Open items

None. Settled 2026-12-10 from the binary:
- §3.4 the tube side quads' diagonal: A[k]–B[kp] (FUN_18141b690), the port already matched.
- §5.3 faceIndex of a dead handle: −1 (FUN_180cdabc0), port changed; a loaded out-of-range index is the invalid handle.
- §7.2 a zero-length curve: vf26's 0 / 0 is clamped to t = 0 (FUN_180b71880 maxss), port changed; an empty curve places
  at 0 0 0 with angles 90 0 0.

Ported 2026-12-11 (was a port gap): PreSave vf125 0x180b279e0 (20261112, read again) writes `faceIndex` only when the
parent's vf 0x138 (GetMapMesh: CMapMesh, CMapStaticOverlay, CMapTileMesh) is non-null; a mesh locator under a group or
the world saves none. `lib/vmap/locator-data.ts` writeLocator(el, n, parent) drops the attribute there (PostLoad had
removed the loaded one); test locator-data.test.ts. Cost: one Set lookup per locator per save.


## 12. Performance pass (2026-12-10)

Steps written (activate, hover tick, place, Enter, gizmo move of a locator, mesh drag with locators following, gizmo
begin + end, undo, redo; 20-30 repeats to the frame), not yet measured: the run on train_zoo was cut short when CS2
started (no Edge runs while it is open). From the code: a hover tick changes only the Locator store (no document write)
and traces the views' hit list; place appends one node with a trail (`placeLocator`: one O(N) id scan and array copy);
the follow (`locator-follow.ts`) patches its index from the trail and touches only locators of changed parents. The
document-wide costs every write paid on train_zoo (docs/PERFORMANCE.md "Idle frames and per-edit costs") applied to
these operations too.

Measured 2026-12-11 (docs/PERFORMANCE.md "Second pass"), train_zoo, 20-30 repeats, p95 to frame. Before = commit
7f623e7, same harness, machine and hour. Finish was the slow one: the placed locators' labels mounted drei `<Html>`,
whose mount runs `scene.updateMatrixWorld()` over the whole scene (~75 ms per view; now `ViewHtml`), Finish made two
selection writes (now one), and the gizmo of the selected locators linked three programs in its frame each time (its
JSX materials die with it; now held by the gizmo keepers), as did the preview model's parts (now kept per model).

| operation (p95 to frame, ms) | before, dev | after, dev | after, production |
| --- | --- | --- | --- |
| first activation | 184 | 149 | 96 |
| activate | 213 | 151 | 98 |
| hover tick | 125 | 75 | 40 |
| place | 224 | 207 | 96 |
| Finish (Enter) | 1478 | 232 | 117 |
| gizmo move of a locator (tick) | 247 | 156 | 68 (one GC rep: 420) |
| mesh drag, locators follow (tick) | 259 | 145 | 62 |
| gizmo begin + end | 781 | 696 GC (≤ 200 the rest) | 84 |
| undo | 253 | 156 | 60 |
| redo | 258 | 138 | 53 |

cache_zoo, development, after: every row 33-71 ms but the mesh drag (235, one GC rep). Development Finish and place
sit at ~200-230 ms on train_zoo: ~90-100 ms of development React work plus two frames of ~40 ms.
