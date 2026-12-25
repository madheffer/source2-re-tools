# Static overlays, nav, grass / detail props, LPV sample grid

The View-bar toggles Toggle Overlay Shapes, Toggle Nav Always Visible, Toggle Nav Markup, Toggle grass /
detail props and Toggle LPV sample grid, and what each one shows. Most addresses are hammer.dll
**20261112** (the Ghidra project). client and scenesystem addresses are **20261124**.

Tags: [D] read in the decompile, [I] inferred, [F] measured on files.

## 0. Summary

| toggle | state | what it shows in Hammer | browser |
|---|---|---|---|
| Toggle Overlay Shapes | settings +0x46, default 0, not saved | CMapStaticOverlay's source mesh and its white wireframe | **ported** (§1) |
| (static overlays themselves) | — | the projected overlay surface, always | **ported** (§1) |
| Toggle Nav Always Visible | doc+0x10 +0xa5b, per document, starts 0 | CMapNavData's nav mesh while the nav tool is not active | **ported**: the flag semantics, the filter bit, drawing from the map's .nav (§2) |
| Toggle Nav Markup | doc+0x10 +0xa5c, per document, starts **1** | `func_nav_markup` entities | **ported** (§2) |
| Toggle grass / detail props | settings +0x41 ShowGrass, saved, default 1 | detail props and terrain grass tiles | state only. **CS2 content cannot produce any** (§3), so state-only is exact parity |
| Toggle LPV sample grid | settings +0x43, not saved, default 0 | sample spheres of the *selected* baked light probe volume | **ported** 2026-12-25 (LIGHTS.md §15.4) |
| (nav links) | — | CMapNavLink's link line, arrow, handle and area | **ported** (§2.5) |

## 1. CMapStaticOverlay

### 1.1 Data [F, D]

A CMapStaticOverlay is a `CMapMeshBase`. Its `meshData` holds the source polygons, with their material and
`texcoord:0`. On top of that it has the projection attributes; the tool attribute table is `AddToolAttrs`
0x180904a50. The projection job reads these object offsets (FUN_1809014a0, vf202 0x1808fd540):

| attribute | label | offset | corpus (1 620 overlays in csgo/maps/editor/zoo + toolscene) |
|---|---|---|---|
| projectionFar | Projection Distance | +0x3c40 float | 16 ×429, 25 ×389, 2 ×221, 8 ×216, 4 ×141 … |
| projectionMode | Projection Mode: All / Only world geometry / Only models / Target Objects | +0x3c44 int | 0 ×1309, 3 ×285, 1 ×26 |
| projectOnBackFaces | Project On Backfacing | +0x3c48 bool | always 0 |
| backFacingAngle | Maximum projection angle (0..180) | +0x3c4c float | 90 ×1617 |
| useBaseNormals | Use Normals From Base Polygons | +0x3c50 bool | 0 ×1618 |
| renderOrder | Render Order | +0x3c54 int | 0 ×1216, 1 ×383 … |
| disabledInLowQuality | Disable In Low Quality Mode | +0x3c58 | |
| projectionTargets | Projection Targets (HammerObjectPicker) | count +0x3c98, ids +0x3ca0 | 0 targets ×1222, 1 ×379 … |
| MaterialAdjustmentParamsStruct | Material Adjustment Params | floats +0x3c70..+0x3c90, packed into nibbles for the job | |

`Hammer/OverlayBoxSize` comes from gameinfo (HammerGameSettings +0x9a8, default 16.0). CS2 does not set
it [D 0x18097cb80, F gameinfo.gi].

### 1.2 The update job [D]

- `CMapStaticOverlay::vf87` 0x1808fd3f0 (InvalidateGeometry) marks every instance (+0x3cb8 count, list
  +0x3cc0) dirty and queues the node with the document (0x1808873b0).
- `vf103` 0x1808fd450 (QueueDeferredUpdate) → FUN_1809014a0 pushes one `CStaticOverlayInstanceUpdateJob`
  (vtable 0x181774848) per instance. The job (0x90 bytes) holds: instance, overlay, its mesh (+0x498),
  the world (or, in mode 3, the target nodes looked up by id with FUN_18092bfc0), doc+0xa08, the node
  transform (vf20), mode, far, back faces, angle, useBaseNormals and the packed material adjustment.
- `CStaticOverlayInstanceUpdateJob::vf2` 0x180908ac0 picks the gather flags from the mode:
  0 → 0xb7, 1 → 0xb1, 2 → 0xb6. Mode 3 → FUN_180b9f5f0 with 0xb7, or 0xbf when far <= 0.
  It then calls FUN_180b9fe50:
  1. FUN_180b9c8e0: build the instance's source polygons in world space (face stride 0x4a0: normal +4,
     corner count +0x28, corners +0x30, texcoords +0x108, triangulation count +0x3c8 / indices +0x3d0).
     It first swaps in the subdivided mesh when the mesh has subdivision (FUN_180d04a30 -> 0x1808b4080).
     Then, for i < mesh+0x3448, FUN_180cc99d0(mesh, 1, ..., i, ...) extracts sub-instance i (stride 0xf8),
     and empty ones are dropped. The material index i drives this, so there is **one sub-instance per
     material** [D 2026-12-18: +0x3448 is the material table's count: FUN_1808eaac0 resizes the handle vector +0x34a0,
     which FUN_1808da9c0(mesh, i) reads, to it]. Port: `overlayFaces` groups in table order (`materialOrder`). Each face then gets FUN_180d1d730
     (through the instance path's matrix, the overlay's own deformer first), 0x180d22840 (normal, triangulation, before
     the snap), FUN_180d24e40(face, 0.125): every corner coordinate onto the 1/8 unit grid, and FUN_180d24620: the
     texcoords less the whole tiles of their mean. A face with a hidden flag, or whose slot is hidden, gives no polygon.
     Port: `overlay-source.ts`, bit for bit against the dll (`overlay-projection-f32.test.ts`);
  2. FUN_180b9df90: the gathering box is the min / max over every corner `p` and `p - faceNormal * far`,
     expanded by 1 on every side;
  3. world vf 0x718(box, flags): gathers the candidate triangles in that box. Box tests [D 2026-12-16]:
     - flag bit 3 (only 0xbf: mode 3 with far <= 0) skips the node box test (CMapNode::vf227 0x180855520) and
       the mesh face filter; the box itself is still the one of step 2;
     - meshes (CMapMeshBase::vf191 0x1808ee080, bit 3 clear and no face list): FUN_1808d1940 keeps a face when
       a head vertex of its half-edge walk (from the first half-edge, through the node matrix 0x180bfde00) is
       inside the box (0x18086d6c0, inclusive), when the face has a subdivision level and a point of a corner's
       displaced grid (0x180d03d80, flags 0x121) is inside, or when the bounds of all those points overlap the
       box strictly (0x18086d7d0). Port: `face-filter.ts`;
     - models (CModelHelper::vf62 0x1807e91a0 → FUN_181434000): centre = (min + max)·0.5, half = max − centre;
       when the box is valid (max >= min per axis) each triangle passes FUN_180bfe8d0(centre, half, a, b, c,
       eps 0), a float separating-axis test (per-axis extents, the 9 edge-cross axes on normalised edges, the
       plane); an invalid box keeps every triangle. Port: `tri-box.ts`, from the disassembly;
     - the faces vf191 starts from are 0x180ccb9e0(mesh, 0, mask)'s, in the face data's row order (+0x2ff0; the
       overlay's own polygons, 0x180cc99d0, come in handle order): material index >= 0, the slot in the mask and not
       hidden (+0x3450 entry +8 & 5 == 0), face flags & 7 == 0 [D 2026-12-24];
     - the flags word of vf191 also leaves out the slots of tools.toolsmaterial (0x10) and mapbuilder.nonsolid (0x20)
       materials: every projection mode's flags hold both. After the face test each *triangle* of the mesh (its
       triangulation, or its displaced grid with the patch normals) must overlap the box too (FUN_180bfe8d0);
     - 0x180cc7fa0 gives a polygon beside a subdivided face no points on the shared edge, unlike the render build and
       0x180d3b2d0: 0x180ca4080 counts them (0x180d03cd0), but only to size the buffers and the triangulator's room, and
       the walk (to 0x180cc8897) takes one head vertex per half-edge [D 2026-12-24];
     - no overlay is a target: CMapStaticOverlay's slot 191 is an empty function (0x180070df0); CMapMeshBase, CMapMesh and
       CMapTileMesh hold 0x1808ee080 [D 2026-12-24];
     - a target under an active deformer is deformed first (0x180c219a0), its face filter skipped; node scales are in
       the matrix (vf 0xb0) for the positions and, unnormalised, the normals. Port: `overlay-triangles.ts`;
  4. per sub-instance (stride 0xf8): FUN_180d23ec0 = **ProjectPolygonsOntoTriangles**
     (meshutils/triangulatepolygon.cpp:1943), then the normals (from the target surface, or from the base
     polygons with useBaseNormals).

### 1.3 ProjectPolygonsOntoTriangles FUN_180d23ec0 [D]

- `n` = normalize(sum of the polygons' normals).
- `d` = n · the mean of the **first polygon's** corners: the loop over the polygons adds the first one's corners each
  time [D 2026-12-24, checked in the emulator: "first polygon's centre"].
- A parallel job (lambda 0x180d24aa0 → FUN_180d1cd10) handles each polygon. It calls FUN_180d20f40(poly,
  dir = -n, far, cull = !projectOnBackFaces, angle, triangles…):
  - FUN_180d23780 tests convexity (cached at poly+0, reset by FUN_180d22840): the per-corner value is
    −cross(b−a, c−b)·N with N the polygon's Newell normal (+4, 0x180bfb320); the first corner sets the sign as
    value > 0 (an exactly collinear first corner counts as negative); each later value ± 1e-7 must keep it or be
    0. A convex polygon clips as a whole (FUN_180d1f8a0). A concave one clips once per triangle of its own
    triangulation (+0x3c8 / +0x3d0, FUN_180d22840), corners in the stored order (0x180d20f40 loop) [D 2026-12-11].
    Port changed: `polygon-clip.ts isConvex` took +cross·N (the collinear-first case flipped) and the face
    normal divided by |N|; it now uses −cross·N and `loopNormal`; the concave clip used a fan from corner 0 and
    now uses `overlay-uv.ts trianglesOf` (triangulatePolygon, cached per face). Test: `overlay-uv.test.ts`.
- Every output vertex is moved onto the plane: `p' = p - (p·n - d) n`. Its texcoords are FUN_180d21cd0(poly, p')
  (§1.5). Two vec4 attributes are blended at face+0x198 (VertexPaintTintColor, default 1, 1, 1, 1) and
  face+0x2b0 (VertexPaintBlendParams, default 0) by FUN_180d1c2a0 [D 2026-12-23]: over the triangle holding p', else over
  the nearest point of the nearest edge (FUN_180bf5f00), the default when the stream is short. Port: `overlay-uv.ts cornerValue`.
- FUN_180b9cd40 builds the vertices [D 2026-12-23]: three per triangle, position, normal, tangent, texcoord, the two
  paint streams. Tangent: gu, gv of the output triangle (FUN_180d1de50), then FUN_180d1d8a0 lays both into the
  normal's plane and takes the direction halfway between U and V turned by 90 degrees; w = the sign of dot(S x T, n). Port: `overlay-geometry.ts`.

### 1.4 Clipping FUN_180d1f8a0 / FUN_180d1e1c0 [D]

```
cull (unless projectOnBackFaces):
  lim = clamp(cos(clamp(angle,0,180)°) + 1e-5, -1, 0.99999)
  keep triangle t when lim < (-dir) · normalize(cross(t1-t0, t2-t0))
if far > 0:
  clip by plane (normal -dir,  through poly[0])               // behind the polygon
  clip by plane (normal  dir,  through poly[0] + dir * far)   // not beyond the reach
for each edge (prev -> cur): clip by plane (normalize(cross(dir, normalize(cur - prev))), through prev)
FUN_180d25610: triangulate the piece (Newell normal, then the ear clipper 0x180d25020), not a fan
```

The job hands the clipper at most 4095 target vertices (1365 triangles) at a time, so a concave polygon's parts come
batch by batch, not part by part.  A crossing edge emits the kept corner first, then the crossing point.

FUN_180d1e1c0 keeps `dot(n, p) + w <= 0`. A distance whose square is below
`clamp(maxSquaredEdge * 9.999999e-9, 1.4210855e-14, 1)` counts as 0.

### 1.5 Texcoords FUN_180d21cd0 [D, except where marked]

1. If the polygon has fewer texcoords than corners (+0x100 < +0x28): (0, 0).
2. A convex quad: inverse bilinear coordinates in the quad (FUN_180c39070 returns 1 on success), then a
   bilinear blend of the four texcoords (FUN_180c39aa0) [D 2026-12-11]. FUN_180c39070(v1..v4, p, uv), read whole:
   edges A = v2−v1, D = v3−v4, B = v4−v1, C = v3−v2 normalised by FUN_18009f970 (length out); if
   unit(A)·unit(D) > 0.99 and ||A| − |D|| < 0.1 → FUN_180c398f0(v1, uA, |A|, uB, |B|, p) (two FUN_180c37d90 ray/ray
   solves against rays through p along −10·|B|·uB and −10·|A|·uA, divided by |A| / |B|). If unit(B)·unit(C) > 0.99
   A↔B swap and D = C. The dominant normal axis is dropped; the quadratic a, b, c is built in float, solved in
   double; |a| < 0.1 → FUN_180c398f0 with the averaged directions and lengths; disc < 0 → uv = −99999, return 2.
   Of the two roots the one inside [0,1]² wins, else the one with the smaller max(|x − (x ≥ 1)|); uv is (s, t)
   or swapped back; return 1 when inside. FUN_180c39aa0 = lerp(lerp(uv0, uv3, t), lerp(uv1, uv2, t), s). Port
   changed: `overlay-uv.ts` had its own inverse bilinear (axis drop by the normal, 1e-4 slack); it now calls
   `lib/mesh/point-in-quad.ts pointInQuad`, bit-exact against 400 unicorn runs of the binary
   (`point-in-quad.vectors.json`, test `point-in-quad.test.ts`).
3. Otherwise the triangle of the polygon's triangulation that holds the point (FUN_180d211e0), blended
   barycentrically [D 2026-12-11]: the triangles are FUN_180d22840's (+0x3c8 count, +0x3d0 indices): bounds, the
   Newell normal 0x180bfb320, then the meshutils triangulator 0x180d25020; the first triangle in that order whose
   FUN_180bf9180 weights (unsigned area ratios |pbc|, |pca|, |pab| over |abc|, all 0 when |abc| = 0) sum to 1
   within 0.001 wins. With fewer than 3 corners step 4 runs with the corner and its texcoord zeroed, so the result
   is (p.x, p.y). Port changed: `overlay-uv.ts` fanned from corner 0 with signed weights ≥ −1e-5 and returned (0, 0)
   for < 3 corners; it now uses `polygon-contains.ts triangulatePolygon` / `loopNormal` (cached per face, a
   WeakMap, since overlayUV runs per projected vertex) and `areaWeights`. Test: `overlay-uv.test.ts`.
4. Otherwise a linear map through the corner with the best FUN_180d21a10 score and its two neighbours
   (FUN_180d1de50) [D 2026-12-11]: FUN_180d21a10(prev, cur, next) = (1 − |â·b̂|)·|a|²·|b|² with a = prev − cur,
   b = next − cur; the loop starts at −1 and keeps the old corner while score <= best, so the first of equal
   corners wins. FUN_180d1de50 gives gu, gv (rows of inverse([T B T×B])), and the texcoord is
   (p − p_k)·gu + uv_k (0x180d21cd0 tail). A failed fit (both UV edges < 1e-3, or no inverse) keeps the outputs
   it wrote first, gu = (1, 0, 0), gv = (0, 1, 0). Port changed: `overlay-uv.ts` used the corner's sine; it now
   calls `face-uv-fit.ts cornerGradients` (the same 0x180d22690 loop BevelEdges uses). Test: `overlay-uv.test.ts`.

### 1.6 Drawing [D]

- `vf1` 0x1808fcde0 (IToolRenderCallbacks at +0xd0; not in the pick pass): for each instance,
  FUN_180b9e9c0 draws the projected mesh with its material. Tint = the node's tint (vf195 0x1809a1b70, the mesh's:
  a parent entity's tint, else its own) × the instance colour, plus the render alpha (FUN_1809b3bf0). It is
  sorted by Render Order. Blend: SHADERS.md §7.11.2.
- **Its layer [D 2026-12-24]** (an earlier note put it in the client's decal layer 0x1811d7300 because of object flag
  0x400000: a misread, the 0x400001 there is written to the layer's own flags +0x48). How a layer chooses objects
  (scenesystem_20261124 0x1800f3f11..0x1800f3f71): object flags (+0x80) must hold the layer's +0x480 and none of
  +0x488; type flags (+0x78) must hold +0x490 and none of +0x498; the layer's match id +0x6dc must equal the object's
  +0xc4 unless layer flag bit 26 is set. Then each draw's mesh flags against +0x4a0 / +0x4a4 / +0x4a8 (0x1800d2620).
  The decal layer ("Decals (Static and Dynamic)") requires type flag 0x8000, whose writer was not found, and nothing in +0x480. Object flag 0x400000 is only what
  the layers require when the view byte +0x1bd is set (otherwise they exclude 0x800000).
  An overlay's match id [D 2026-12-24]: its draw context names no layer, so 0x18140fca0 gives ToolsRenderLayer 0, whose hash is 0
  (table 0x182215eb0), and the scene object keeps 0 until the scene system's material update (0x1800d40f0) gives an object with an
  `overlay` material the id "StaticOverlayLayer". The one layer with it is "Static World Overlays" (client 0x1811f27c0): after the
  opaque world and before the water, where the port draws them (`materials/overlay-draw.ts`, I_CLOSED_G29_CODE.md).
- **What a view shows [D 2026-12-23]** (was [I] "only in shaded views"): 0x18141e240, the test in `vf1` and `vf2`, is
  the view host's vf 0x20 0x18016b370 = render mode 0 (3d Wire, the 2D views' Wireframe shading), not a pick pass
  (I_CLOSED_G21_BACKUPS.md §2; the two bullets below called it "pick pass"). So `vf1` draws the projected surface in every
  view that is not wireframe, 2D Fullbright included. Port: `overlay-drawing.ts`.
- `vf0` 0x1808fd4d0 (IHitTestable, vtable 0x18176fcc0) is the hit test: the source mesh (CMapMeshBase::vf0 0x1808edf50)
  only while Overlay Shapes is on, then the node's own pick triangles (0x181420ba0: the box handle's solid of layer 0x1f)
  unless hit flag 0x40 is set. With shapes off an overlay is picked by its box handle only (port changed: the source
  polygons used to pick).
- `vf2` 0x1808fd010, layer pass 5:
  - view not wireframe, with Overlay Shapes on: `CMapMeshBase::vf2` (the source mesh), then in layer 0x1b
    FUN_1808f9be0(node, ctx, 1, 0xffffffff): the source wireframe in white [D 2026-12-11: FUN_1808f9be0 checks 0x1808faf20 (node+0x520 = the node's own
    polymesh +0x498 face count > 0) and calls the mesh edge drawer 0x1808f94c0(node, 0, −1, ctx, 1, −1): the overlay's own
    source mesh. Port `overlay-shapes.ts` meshEdgeLines matched; test `overlay-shapes.test.ts`];
  - wireframe view: the source mesh whatever Overlay Shapes says, when the node is unselected or the view is
    orthographic (0x18141e220) (port changed: it drew nothing there);
  - the projection box: skipped in a +0x2e15 world, with ShowGameObjectsOnly, or when settings +0x47
    (getter 0x180847ae0) is off. +0x47 is unsaved; the loader writes u16 0x100 at +0x46, so its default
    is 1, and no button changes it. The box is a cube of OverlayBoxSize about the origin, in the node
    frame. [Corrected 2026-12-24] First in mode 0x1f for the pick pass (inside 0x18140eba0 / 0x18141ca40). Then, in a view that
    is not wireframe, a solid cube (0x181418eb0) in mode 0x1b with `materials/tools/static_overlay_helper.vmat` (0x1824d3698,
    set by 0x1800536f0: generic.vfx, translucent and unlit, reads no vertex colour), and when selected the cube again in mode
    0x1c in the selection overlay colour at SelectionOverlayAlpha. In a wireframe view the box lines (mode 3, 0x181412b60),
    (97,255,211) or the selection colour. Port: `overlay-box-solids.ts`, `overlay-box-lines.ts`;
  - selected, in a view that is not orthographic (0x18141e220): FUN_180909290 draws each source polygon, the polygon moved
    projectionFar along -faceNormal, and the joining edges in 0xffd3ff61 = **(97,255,211)**, in
    layers 3 (x-ray) and 10.

### 1.7 Browser port

- Load / save: `lib/vmap/load.ts` reads CMapStaticOverlay like CMapMesh (kind `mesh`, cls kept) plus
  `node.overlay` (`lib/vmap/static-overlay.ts`). `lib/vmap/save.ts` writes source mesh edits back.
  An unedited save leaves every overlay element untouched (`static-overlay.test.ts`, cache_zoo).
- Projection: `features/static-overlays/polygon-clip.ts` (§1.4, convexity), `overlay-uv.ts` (§1.5),
  `overlay-projection.ts` (§1.2–1.3). On cache_zoo, 414 of 420 overlays project, in 34 ms in total.
- Candidates: `overlay-targets.ts` keeps each overlay's mesh list per document version. It patches only
  what changed, and a list keeps its identity, so an overlay re-projects only when it or a mesh in its
  box changes.
- Drawing: `components/StaticOverlayNode.tsx`, routed from `viewport/components/NodeObject.tsx`.
  - Projected parts go into per-view batches by material and render order (`overlay-batches.ts`):
    the material's own CS2 program with its blend mode and depth bias (`overlay-looks.ts`, SHADERS.md §7.11.2), the tint
    in the vertices. Overlays of one material that cover each other go into separate batches.
  - Box handles are one LineSegments per view (`overlay-box-lines.ts`).
  - With shapes on, the overlay draws as a normal MeshNode plus the white wireframe. With shapes off, it
    draws only a pick-layer mesh. When selected, it also draws the projection volume.

- Second pass:
  - **Copy, paste and duplicate** keep the class: `save.ts createElement` -> `overlayElement` builds a
    CMapStaticOverlay. It has the cache_zoo attribute order and the source's class attributes, which load
    keeps in `overlay.classAttrs`, including MaterialAdjustmentParamsStruct. Its angles are the source's,
    and the mesh writer turns the display-space vertices back by them. Test: a pasted overlay reloads
    with identical attributes and texcoords.
  - **Model targets** (`model-triangles.ts`): an entity whose model helper gives triangles is a target in modes 0,
    2 and 3, but not in mode 1. **Which entities [D 2026-12-16]** (was [I] "by the `model` key"): vf227 calls each
    helper's vf62 (+0x1f0); only CModelHelper's 0x1807e91a0 gives triangles, when +0xb0 is clear (no `editormodel`,
    no KV3 `editorobject`), its model instance exists and +0x9c (vf43, written by vf42 0x180820bf0 from 0x180820290 /
    0x180820d20) is set; the model is the helper's (named argument, else the `model` key). `projectionModel`. Its triangles are the LOD 0 draws its bodygroups mask shows, posed by origin,
    angles and scales as EditorModel poses them. The overlay requests the model and re-projects once it
    has loaded. **Which targets [D 2026-12-11]** (was [I]: "an unloaded model has no bounds, so a model entity is
    a candidate when its origin lies within 256 units of the gathering box"): CMapNode::vf227 0x180855520 (world vf
    0x718) gathers a node when it is shown (+0x370), vf 0x150 is false, and with flag bit 7 vf 0x440
    (IsAlwaysEditorOnly) is false and +0x365 (editor only) is clear; unless flag bit 3 is set, the node's local box
    (+0x14c / +0x158) through vf 0xa0 (FUN_180bfc8d0: centre M·c, half |M|·e) must overlap the gather box
    (FUN_18086d7d0, strict <); then vf191 (mesh triangles), the helpers' vf62 (model triangles) and the children
    (+0x1f8 / +0x200), never into an instance target (0x180864c00). Modes 0-2 pass flags 0xb7 / 0xb1 / 0xb6 from
    the world (FUN_180b9fe50); mode 3 (FUN_180b9f5f0) calls vf 0x718 on each listed node with 0xb7 when far > 0,
    else 0xbf (no box test). 0x18009db60 (return 0) is vf 0x150 / 0x440 for entities and meshes. Port:
    `overlay-gather.ts` (`gathers`, the box from `nodeLocalBox`: an unloaded model is its FGD / default box until
    it loads, and the model store wakes the overlays whose list changes, `subscribeModelWakes`), `overlay-targets.ts`
    (index patched along the trail, descendants of changed nodes re-tested). Test: `overlay-gather.test.ts`. Perf
    (train_zoo, 12,918 nodes, 776 overlays, own dev server, 20 runs): move a prop, edit p95 6.1 ms (max 6.1),
    every overlay's list after it p95 0.2 ms (max 0.2); every list while models load p95 0.1 ms (max 0.1, 160
    samples).
  - **useBaseNormals:** each projected triangle takes its source polygon's normal (FUN_180b9fe50's
    param_10 branch; every normal (0,0,1) when the polygon list does not match the vertex count).
  - **Normals without it [D, 2026-12-10]** (FUN_180b9fe50 0x180b9fe50, build 20261112): world vf 0x718
    (CMapNode::vf227 0x180855520) returns three normals per gathered triangle next to its positions. A mesh gives
    them from CMapMeshBase::vf191 0x1808ee080 → FUN_180cc7fa0: its face-vertex `normal` stream (slot word
    +0x10da = face-vertex store +0xb20 + 0x5b8 + 2·id 1, used when its type byte is 2), i.e. the corner normals the
    views light (`lib/mesh/corner-normals.ts`). FUN_180d1f8a0 seeds each target triangle's corners with
    {triangle index, (1,0,0) / (0,1,0) / (0,0,1)} and the clipper carries those weights to every output vertex
    (FUN_180d1cd10 appends the 16-byte records); the job then writes, per vertex, normalize(w0·n0 + w1·n1 + w2·n2)
    (zero stays zero), and only when the normal count equals the position count. **Port changed** from the flat
    triangle normal: `gatherTargets` hands the fan triangles their corner normals and `blendedNormal` blends them
    by the vertex's barycentric weights (`overlay-projection.ts`; test "without useBaseNormals …"). Cost on
    cache_zoo, 420 overlays, 25 runs: all of them 6.1 ms median / 10.0 ms p95 (12.1 ms p95 before), one overlay
    ≤ 1.03 ms.
  - **Model target normals [D, 2026-12-11], port changed** (20261112). vf227 (0x180855520) calls the helper's vf62
    (vtable +0x1f0, line 184) with &local_98 = the node's vf22 matrix: CMapPoint::vf22 0x1809eb2d0 = vf20
    (FUN_180bf51f0, angles +0xac, origin +0xa0) then, when vf 0xd8 is true, FUN_180bfc060(node+0xb8 scales):
    element [r][c] × s[c], i.e. M = R · diag(s) | origin; FUN_180b9fe50 passes param_4 = 0, so no parent matrix
    (line 97). CModelHelper::vf62 0x1807e91a0 hands it to FUN_181434000 as param_4. The job's flags (0xb7 / 0xb1 /
    0xb6 / 0xbf) never set bit 6, so the identity swap at line 140 does not happen. FUN_181434000 then takes one of
    two paths: (a) skinned, when its deformer param_5 is null and FUN_18143a3d0 (model +0x2b0 / +0x2b8 / vf 0x170,
    or flag +0x40 bit 4 with vf 0x78) is true: FUN_181448760 (line 270), whose normals (param_11, only with bones:
    the bone count FUN_180185a60(param_7) = 0 path at 0x1814487a0..0x181448802 writes positions only) are
    FUN_180bfcfa0(Σ w_i · B_i n, M rows), 4 weights (param_7+0x48 < 5) or 12; (b) rigid (lines 584-870): each
    vertex (stride 0x48) normal at +0xc goes through FUN_180c21270(deformer, …), which copies it unchanged when
    the deformer is off (*param_1 == 0, lines 208-211), then FUN_180bfcfa0(n, M row 0, row 1, row 2) = M₃ₓ₃ · n:
    no translation, no inverse transpose, not normalised there (the job's normalize(Σ w n) does that). Port:
    `model-triangles.ts modelTargets` turns the model's `nrm` by R · diag(scales) per corner and `gatherTargets`
    blends them like a mesh's (path (b), the same static vertices the positions use); a model without a normal
    stream keeps the flat normal. Test: `model-triangles.test.ts`. **Which path a prop takes [D, 2026-12-11]** (20261112): FUN_18143a3d0 is true when instance +0x2b0 (anim
    instance) or +0x2b8 is set, or vf 0x170 returns non-null (CHammerModelInstance, vtable 0x18177ca58: slot 0x170 =
    0x180070e00, `return 0`), or flag +0x40 bit 4 (0x10) is set and vf 0x78 (0x1809837d0) returns non-null.
    vf 0x78 / 0x80 return the entity's posed skeleton +0x438 / count +0x440 (node at instance +0x958; FUN_180863f30 /
    FUN_180863f40), which FUN_18086cdf0 builds only from non-empty `boneNames` / `bonePositions` / `boneRotations`
    attributes (lines 53-105), else 0. +0x2b0 is created by FUN_181435dd0 (instance, flags, sequence) when the
    model's +0x440 count (a 0x50-byte list at +0x448, FUN_1810aa140) is > 0 (0x181435ec6), or when vf 0x160 (here
    0x18009db60, `return 0`) is true, or when flags & 4 is clear and FUN_1810aa190 finds a sequence (model +0x350
    vf 0x60 count > 0). The model helper's flags come from FUN_1807e9920: bit 4 = helper arg or model-block key
    `static` (0x1807e9920 lines 85-87 / 123-128), 0x10 = base class `PosableSkeleton` (line 120). CS2's
    prop_static (core/base.fgd) has `model { static = true }` and base(PosableSkeleton). **So a prop_static whose
    entity has no boneNames keys and whose model's +0x440 list is empty draws its overlay targets through the rigid
    path (b): the model's stored (bind-pose) vertices, which is what the port uses — no change.** When the skinned
    path does run with no pose source, FUN_18143b770 builds the bones with FUN_1810aace0 from the skeleton's parents
    (+0x50), local positions (+0x98) and rotations (+0xb0) under identity (lines 244-247), i.e. the skeleton's rest
    pose. (1) The model's +0x440 / +0x448 list is
    `m_vecNmSkeletonRefs` [D 2026-12-24: meshsystem.dll 20261124 0x18001bcf0 copies it from the resource, 0x18001cac7]:
    a model that names NM skeletons gets an anim instance even from a static helper (0x181435dd0), and plays nothing.
    **Such an instance is no projection target [D 2026-12-24]:** 0x181434000 returns before its first triangle when +0x2b0 or
    +0x2b8 is set or vf 0x170 is not null (0x181434066 / 0x181434074 / 0x181434082), so an overlay skips every model that has
    an animation controller, moving or not. FUN_18143a3d0 further down is therefore true only for an entity's own pose
    (base class PosableSkeleton with boneNames): without a deformer its triangles are skinned (FUN_181448760: B_i = matrix(pose) ·
    the mesh's inverse bind matrix, positions and normals the weighted sums, normals not normalised); with a deformer the rigid path runs
    and the pose does not count. The deformer branch of FUN_180c21270 is `deformers/lattice-vectors.ts`. Port: `model-triangles.ts`
    (`controlled`, `ownSkin`), `model-animation/skinned-vertices.ts`. A mesh target's triangles are
    FUN_180cc7fa0's (`lib/mesh/face-triangles.ts`, `overlay-triangles.ts`), not the display's.
  - **Box handle:** turned by the node's angles as read (`overlay.angles`), and pickable (a solid cube on
    the pick layer, as vf2's pick pass draws it).
- **Seen in headless Edge:** cache_zoo's overlay wall, with an overlay selected and SnapCameraToSelection
  run. Rust streaks, posters, number stencils and signs are projected onto the wall mesh, the box
  handles show, and Toggle Overlay Shapes adds the textured source mesh and its white wireframe.

**Not ported or not settled:**
- Which node classes world vf 0x718 gathers for each flag bit, beyond meshes and models, is not traced.
  An overlay adds no triangles of its own [D]: CMapNode::vf227 0x180855520 asks the node's vf191 (slot 0x5f8),
  and CMapStaticOverlay's slot 0x5f8 (vtable 0x18176f3e0) is the shared `ret` 0x180070df0 (CMapMesh's is
  CMapMeshBase::vf191 0x1808ee080). Its helpers (+0x180) would add triangles only through helper vf62 (slot
  0x1f0; CBaseHelper's is the same `ret`, CModelHelper::vf62 0x1807e91a0 adds model triangles), and an
  overlay never has a helper [D 2026-12-24]: a node's helpers come from AddHelpers (vf251 0x180856ee0), which entities call and, through
  0x18085fe90, the classes with a vf250 of their own; CMapStaticOverlay's vf250 is the empty 0x180070df0. The port never gathers overlays.
- A model entity counts only through its `model` key; a class whose FGD names the model is not a target.
- A concave polygon uses a fan, where Hammer uses its own triangulation at +0x3d0. A subdivided source
  mesh is not subdivided first.
- MaterialAdjustmentParams are kept, edited and copied; they change no picture in CS2 either (§6.1).
- The box frame is the node's angles from load; rotating an overlay in the browser bakes the turn into
  its vertices and leaves those angles behind.
- New overlays cannot be created: CToolStaticOverlay (tool 32, toolstaticoverlay.cpp;
  ConvertToStaticOverlay "Meshes To Overlays" 0x180902370 builds overlays from selected meshes) was not
  reversed in this pass.

### 1.8 Object Properties rows (2026-12-04) [D unless marked]

Hammer 20261124 shows these rows for a selected overlay (user's CS2 screenshot), after Transform:

| row | source | widget / format |
|---|---|---|
| Material | CMapStaticOverlay::vf0 0x1808fd6c0: a CMaterialVirtualAttribute (static 0x1821df388) when the mesh has one material (+0x3448 == 1), a CMaterialListVirtualAttribute (0x1821df448, one entry per index) for more | `AssetBrowse( vmat, *filterProcedural:overlay=1 )`; get FUN_180cc67c0(mesh, i); set "AssignMaterialToOverlay" FUN_180cdc780(mesh, i, mat) then FUN_1808eaac0(mesh, 2) |
| Color | rendercolor (serialization `tintColor`, allow_linking) | Color |
| Alpha | renderAmt | int slider 0..255 |
| Render Order | renderOrder +0x3c54 | Editbox |
| Disable In Low Quality Mode | disabledInLowQuality +0x3c58 (embedded, `EmbeddedProperty.CMapStaticOverlay.disabledInLowQuality`) | Checkbox |
| Lighting Origin | lightingOriginName, CUtlString +0x3b48 (setter FUN_1808fac10), serialization_disabled, fgd_type 1 | HammerEntityPicker (combo, eyedropper, mark) |
| Projection Distance | projectionFar, range 1..1000 | float slider |
| Project On Backfacing | projectOnBackFaces | Checkbox |
| Maximum projection angle | backFacingAngle, range 0..180, help text in AddToolAttrs; editable callback 0x1809087b0 = `projectOnBackFaces == 0` | float slider |
| Projection Mode | projectionMode: All / Only world geometry / Only models / Target Objects | combo |
| Projection Targets | serialization_disabled, default "0", `HammerObjectPicker( list: )`; get 0x180907140 (ids +0x3ca0, "%i" then " %i", FUN_1814bb0a0); set 0x18090aa90 (whitespace tokens → V_StringToInt32, FUN_1814bbac0; mode → 3 and instances dirtied if it was not 3; FUN_18090a620 stores the list) | ObjectPicker |

- **Accent labels.** Attr slot 33 compares the getter's value with the attr's default (a default getter
  when one was registered, else the stored default). The stored defaults are a new overlay's values
  (BuildRegistry, ENTITY_UI.md §3.4; element factory 0x1808fbc40: far 128, angle 90, mode All, white, 255). Material is a virtual
  attribute, which is never at its default and has no reset; Projection Targets (default "0") is always accent, Projection Mode
  once it is Target Objects.
- **ObjectPicker** (`CQAttributeEditor_ObjectPicker`, ctor 0x1801a9cf0, setup 0x1801aa410, 20261124): HBox
  of a combo, a QLineEdit, a CQEntityPickButton (+0x178; +0x40 = its IObjectListContainer at +0x150,
  +0x50 = 1 multi) and a QToolButton mark_entities.png (MarkObjects). Spec text after `list:` is a class filter;
  the combo is used only for a non-list spec with a class, so `list:` gives the line edit. MarkObjects
  (metacall 0x180075f80 slot 0): IObjectListContainer vf0 → FUN_180890cb0(selection, objects, 1, 1); no objects
  → status "No objects are currently selected" (level 3). IObjectListContainer vf1 0x1801aaa80 writes the node
  ids (+0x300, null → -1) back as the value.
- **Multi pick** (CQEntityPickButton::OnToggled 0x180077680 → FUN_18014f0c0 starts CToolPickEntity with
  +0xf8 = multi and the field's objects): Pick (LMouse, FUN_180365960) resolves the node (FUN_1803653d0; no
  class filter → node vf 0x2f0(1)), then FUN_180365e70(mode): 1 replace, 2 add (SelectionAddModifier, Shift),
  3 remove (SelectionRemoveModifier, Ctrl), and hands the list to the target (+0x110 vf0) at once. CancelTool
  Esc, FinishTool Enter. Picked nodes get FUN_18086bf10(node, 1) and vf 0x638(1) (a pick highlight).
- **AssetBrowse** (`CQAssetSelectionWidget`, assetbrowser.dll 0x18014be80): grid margins (2, 0, 0, 0), col 1 /
  row 0 stretched; thumbnail cell (0,0) with min size = thumb size, widget height thumb + 2; cell (0,1) a VBox of
  the line edit (fixed height 20) over an HBox (spacing 1) of [Clear, flag 2 only] stretch, Open Local Browser,
  Pull From Global Browser, Push To Global Browser, Open Containing Folder; icon buttons 18 × 18 ((flags & 4) | 0x12).
  The property editor's `CQAttributeEditor_AssetBrowseBase` (assetbrowser.dll 20261124 ctor 0x180139cd0) calls
  setFixedHeight(42) and builds it as `CQAssetSelectionWidget(this, 40, 0, 1)` in a margin-less QHBoxLayout: a
  **40 px** thumbnail and no Clear button.
- **Suppressed rows.** GetPropertyInfo (0x18149db70) returns no row for a tool attr whose IsSuppressed (attr vtable slot 18; CMapNode attrs
  0x18081b530, the material-adjust attr 0x180908410) is true. A row is suppressed when **any** of these holds:
  - the suppressed byte (+0x54) is set, or bit 0 of +0x80;
  - the dev-only byte is set and `Plat_IsRunningOnCustomerMachine()` is true (+0x1e8 in the CMapNode attr layout,
    +0x220 in the struct attr's);
  - the hidden callback returns true (+0xd8 / +0x110 by layout), or a second callback that also gets the attr
    (+0xe8 / +0x120);
  - either of two visibility functions returns 2 (+0x1f8 / +0x1f0; +0x230 / +0x228).
  Show Hidden Attributes (ENTITY_UI.md §3.2) does not list them: it is for the hidden ones (slot 17, byte +0x55).
  **Material Adjustment Params** registers the hidden callback FUN_1809075f0. It returns true unless one of the
  overlay's materials has the parameter hashed 0xee009e98, as a bool attribute. None of the 65 bool and int attributes CS2's
  shaders declare has that hash, and no name in the game's dlls gives it [D 2026-12-24]: the row never shows.
- **Combo magnifier.** Every `CQAttributeEditor_ComboBox` (propertyeditor.dll 20261124 ctor 0x180025910) has a
  QToolButton `common/browse.png`, tooltip "Click to browse choices", after its combo. Projection Mode's button is
  this one, not an attr command.
  - **Visibility.** The setup (vf51 0x180025d90) disables it with the row (+0xe8). It hides it when the row is
    read-only, or when the spec's KV3 options set `hide_browse_button`.
  - **Clicked** (`OnBrowseChoices` 0x1800269d0). The editor must be enabled. It reads the attr's choices
    (0x30-byte entries: +0 value, +8 caption, +0x10 hint, +0x18 description, +0x28 colour, +0x2c priority)
    and builds the dialog (ctor 0x18005c890) with "any choice has a description". Window flags end as
    `Qt::Popup` (setWindowFlags 0x800, then 9): no title bar, and a click outside closes it (reject).
    Each choice except separators is added (0x18005d1e0) with its caption, description, value (0x18005efd0),
    priority (0x18005eda0), colour (0x18005de10, only when non-zero) and hint (0x18005edb0, only when
    non-empty). A **separator** is a caption of only dashes (V_strspn "-" ≥ 3 and == strlen) with no value and
    no description. If none is left, nothing opens.
  - **Current row.** The combo's non-empty line-edit text is stored (0x18005ec50, picker +0x48). It is **not**
    the filter. On show (vf38 0x18005f4f0) the row whose caption equals it case-blind (V_stricmp_fast) becomes
    current, else the first row. Then the filter runs once with the empty filter text.
  - **Dialog** (0x18005c890). VBox: the picker, then a QDialogButtonBox OK | Cancel (0x400400). Size
    **450 × 500**, **900 × 500** with descriptions; size grip on. accepted → accept; rejected → reject, whose
    override 0x18005f4d0 clears the picked choice. OnBrowseChoices does not test exec's result: it commits
    when a non-group choice is picked (0x18005ea20), and only OK, Return or a double click leave one.
  - **Position.** move(cursor.x − the combo editor's width, cursor.y), then 0x18004abb0 moves the frame onto
    the screen under the cursor (left/top edge first, else right/bottom). exec (0x18005f020) focuses the filter.
  - **Picker** (`CQRichItemListPicker`, setup 0x18005d3a0). VBox:
    1. two hidden header labels;
    2. an HBox of QLabel "Filter type/description:" and the filter line edit;
    3. a QTreeWidget: 2 columns (column 1, the sort index, hidden), header hidden, SingleSelection, a custom
       delegate. With descriptions it shares a horizontal QSplitter (children not collapsible) with a
       description pane, which shows the current row's description (0x18005edd0).
  - **Order** (0x18005eca0, V_qsort with 0x18005dac0). Priority descending, then caption with
    QString::compare case-insensitive. The index goes into column 1 and the tree sorts by it ascending. So FGD
    choices list alphabetically, not in FGD order (Projection Mode: All, Only models, Only world geometry,
    Target Objects).
  - **Filter** (OnFilterTextChanged 0x18005dfb0). The text is split on ' ' (empty parts skipped). A row stays
    listed when every word is in the caption, or every word is in the hint, or every word is in the description
    (QString::indexOf, case-insensitive). Every occurrence of every word in the caption and hint is drawn
    black on QColor(255, 255, 0, 128) (0x18004acc0). A row listed but with no word highlighted gets item data
    UserRole+5, and the delegate draws `common/filter_match_in_text.png` in a square at its right end.
  - **Current row after filtering.** A current row that got hidden is deselected, then the first listed row
    becomes current. The picker's auto-select byte (+0x51, prefer a caption that starts with the text) is
    never set here.
  - **Tree look** (Qt 5.15.2, CQSource2Style → QWindowsStyle → QCommonStyle). Frame: qDrawWinPanel sunken, 2 px,
    over palette Base. Rows are **13 px**: the delegate has no sizeHint of its own and the item has no display text
    or decoration, so CT_ItemViewItem gives fontMetrics.height() (the hidden column is skipped). rootIsDecorated:
    a 20 px indentation (PM_TreeViewIndentation) where PE_IndicatorBranch draws, with QBrush(Dark,
    Dense4Pattern), the horizontal (mid_h … right, mid_v), the vertical below mid_v when a row follows and the
    vertical above it; the raster engine sets the pattern's pixels whose viewport x + y is odd. Column 0 is the
    last visible section, so it stretches over the viewport. ScrollPerItem; a wheel notch is 3 rows.
  - **Delegate** (paint 0x18005f190, option rect = the row right of the indentation, w × h). A selected row fills
    the option rect with palette Highlight (SH_ItemView_ShowDecorationSelected is off for a tree, so not the
    indentation); no focus rectangle. An icon (DecorationRole), if any, is painted in the rect and moves the
    text 20 px. The painter is translated to (left + icon offset, top − 4); the caption QTextDocument
    (UserRole+1) draws clipped to (0, 0, w + offset, h + 4), so with its document margin 4 the text starts 4 px
    in, at the row's top, in the default palette Text (never HighlightedText) or the choice colour; groups use
    gray. The hint document (UserRole+2, QTextOption AlignRight) gets setTextWidth(w + offset), or w + offset −
    h − 1 when the row has UserRole+5; then `common/filter_match_in_text.png` is drawn scaled into (right − h,
    top, h + 1, h).
  - **Keys.** In the filter: Down / Up step to the next / previous listed row (OnTextDownArrow 0x18005e8d0,
    OnTextUpArrow 0x18005e980; Up with no current row starts from the end). Return accepts if a row is current
    (AcceptIfItemPicked). In the list: Up on the first listed row focuses the filter and clears the selection
    (0x18005e810). A double click accepts (0x18005e770). Esc rejects.
  - **On OK** the picked caption goes through the combo's CommitText (vf47), which picks that item and commits.
  - **Description pane** (update 0x18005edd0, object at picker +0xb0). It is a CQHelpDisplayWidget from
    IHelpSystem vf 0x68 (helpsystem.dll 20261124 0x180007070, ctor 0x180008e30; interface vtable 0x180081170 at
    +0x30): a QWidget whose QVBoxLayout holds one read-only QTextBrowser (setOpenExternalLinks / setOpenLinks
    false; anchorClicked → OnAnchorClicked). An "Edit this help entry" button is only made when
    `Plat_IsRunningOnCustomerMachine()` is false. With a current row the picker calls vf 8 (page, rich help)
    when the choice has a rich help entry (+0x30), else vf 0x20 (0x1800099f0) with the description as UTF-8;
    then vf 0x18 (0x1800098d0) with the filter text split on " ". With none: vf 0x10 (vf 8 with no page: an empty
    text) and vf 0x18 with no words. Each setter ends in the refresh 0x180009a20: QTextEdit::setText (so
    Qt::mightBeRichText chooses HTML or plain text), then for each word QTextDocument::find from the start with
    no flags (case-blind, any part of a word, within one block) and mergeCharFormat of foreground Qt::black,
    background QColor(255, 255, 0, 128) on each hit, in one edit block. QTextBrowser look: the sunken win panel
    frame, Base viewport, document margin 4, app font, palette Text, WrapAtWordBoundaryOrAnywhere.
  - **Size grip.** setSizeGripEnabled(true) makes a QSizeGrip that QDialog::resizeEvent keeps at
    rect().bottomRight() − its rect().bottomRight(), raised: 13 × 13 (CT_SizeGrip of QSize(13, 13)). QWindowsStyle
    leaves CE_SizeGrip to QCommonStyle: four times (sx = sy = 0, 4, 8, 12) a Light line (sx − 1, 13)–(13, sy − 1)
    and Dark lines (sx, 13)–(13, sy) and (sx + 1, 13)–(13, sy + 1), i.e. Light pixels where x + y is 12, 16, 20,
    24 and Dark where it is 13, 14, 17, 18, 21, 22. Cursor SizeFDiagCursor. A drag sets the size to the size at
    the press plus the move, the move held so the bottom / right edge stays on the available screen, then
    QLayout::closestAcceptableSize; the top-left stays.
  - **Browser.** `components/dialogs/browse-choices.tsx` (the popup), `ChoiceRow.tsx` (a row), `rich-item-list.ts`
    (order, filter, current row; tested), `components/ui/HelpDisplay.tsx` (CQHelpDisplayWidget's text mode,
    `lib/qt/rich-text.ts` = Qt::mightBeRichText; tested), `components/ui/SizeGrip.tsx`, `components/ui/Marked.tsx`
    (the yellow highlight), `utils/qt-paint.ts` `branchPixels` (tested); opened from `PropertyValueEditor.tsx`.
    [E] The colours are the theme's for each palette role (`utils/qt-palette.ts`), and the HTML of a rich
    description is laid out by the browser with Qt's 12 px paragraph margins. [E] The window's minimum size is
    the browser's min-content size, not Qt's layout minimum. The filter line edit and OK / Cancel keep the
    app's own widgets. FGD choices have only value and caption, so the hint, colour, priority, description and
    rich help paths are not used by any row yet.
- **Pick highlight.** FUN_18086bf10(node, s) sets the node's selection state +0x1f0 and refreshes its renderables
  and helpers. The selection set uses 1 for selected and 2 while transforming (SELECTION.md vf57). The multi pick
  sets each picked node to 1, so picked objects draw as selected without being selected.
- **Popup title** "Object Properties: %1" (20261124 0x1801d939b) takes one node's GetDisplayName (node vf187 0x5d8),
  or "Multiple Objects":

  | class | vf187 (20261112) | name |
  |---|---|---|
  | CMapNode | 0x180854930 | the class's registered display name (FUN_18099d7d0), else the class name |
  | CMapEntity | 0x180897aa0 | "Entity: %s" (the GD class name, `""` with no class) + " <targetname>" + " (model file, no extension)" |
  | CMapPath | 0x18080f7b0 | "Path: %s" / "Generic Path", then " Length: %.2f", then " <targetname>" |
  | CMapPathNode | 0x180821c00 | "%s <node_name>" / "%s"; with no class "Path Node <node_name>" / "Path Node" |
  | CMapMesh | 0x1809a35b0 | "Mesh (%d faces)" (+0x520) |
  | CMapGroup | 0x1809ebb20 | "Group (%d objects)" (child count +0x1f8) |
  | CMapInstance | 0x18098cd20 | "Instance (%i objects)" (its target's child count), "Instance" with no target |
  | CMapPrefab | 0x1809922d0 | "Prefab (%s)" (+0x570, the path LoadTargetMap loads) |
  | constants | StaticOverlay 0x1808fd580 … | "Static Overlay", "World", "Cordon", "Locator", "Path Deformer" (registered as "Lattice Deformer"), "Start Target" … (`NODE_DISPLAY_NAMES`) |

  A path's length (FUN_180824370 per node) runs node to next node, wrapping to the first while the path is a
  closed loop with 2+ nodes and supports_loop. Interpolation 0 gives the straight distance. 1 or 2 measures the
  Bézier node, node + out tangent, next + in tangent, next with FUN_180823a10: a polyline of n = 2, 4, … 128
  samples, doubled while |L − L_prev| / L ≥ 1/100, all in float. Any other interpolation gives 0.
- **Header rows** (ENTITY_UI.md §2): an overlay shows neither the Class row nor any of the five key buttons.

Port: `features/static-overlays/overlay-properties.ts` + `components/OverlayProperties.tsx` (after Transform in
PropertyTree), shared pieces reused: PropertyRow `changed` (accent colour of the Transform header,
`entities/property-colors.ts`), `components/ui/SliderEdit.tsx` (EditWith*Slider, also used by PropertyValueEditor
for a ranged FgdVar), EntityPicker `objects` (ObjectPicker), `entity-pick.ts` startObjectPick (multi pick; its
`picked` list joins the views' selected set in Scene.tsx), `assets/components/AssetField.tsx` (AssetBrowse, 40 px)
with `assets/global-browser.ts` (shared with Active Material). The title is `entities/node-display-name.ts` with
`NODE_DISPLAY_NAMES` (config/map-node-classes.ts) and `paths/path-length.ts`.
`lightingOriginName` and `disabledInLowQuality` round-trip as element attributes; `projectionTargets` is written back.

Open:
- [D 2026-12-24] Use Normals From Base Polygons and the mesh rows (Mesh Name, Smoothing Angle, Lighting / Physics groups) show,
  as in the port, though one CS2 screenshot does not have them. A row is left out only by its attribute's slot 18 (0x18081b530): byte
  +0x54, bit 0 of +0x80, the dev-only byte +0x1e8, or a callback at +0xd8, +0xe8, +0x1f8, +0x1f0. The constructor 0x1808ff110 writes
  0 to the first two and to +0xd8 / +0xe8, no code writes any of them in the useBaseNormals attribute (0x1824d2000), and its memory is zero at start.
  - CMapStaticOverlay::vf29 0x1808fc180 adds CMapNode, CMapMeshBase (0x1808f4b60), CMapMesh (0x1809b1460) and then
    the overlay's own attrs (0x180904a50), in both builds. Color and Alpha come from the same CMapMesh table and are
    shown.
  - The useBaseNormals attr (`CAttr_m_UseBaseNormals`) has the same vtable code as disabledInLowQuality's. Neither
    AddToolAttrs nor the ctor 0x1808ff110 writes its hidden byte, dev-only byte or hidden callback.
- [D] Closed 2026-12-04: the choice-browse popup (OnBrowseChoices) is built and the magnifier is on every combo row
  (Combo magnifier above). Its three approximations (18 px rows, a plain-text description pane, a CSS resize
  corner) were replaced 2026-12-04 by the Qt row metrics, the CQHelpDisplayWidget text mode and QSizeGrip.
- [browser] Open Local Browser shows the docked Asset Browser; Open Containing Folder is disabled (no folder in a browser).
- [D 2026-12-11] The popup title's GetDisplayName overrides (vf187, slot 0x5d8 of each class's RTTI vtable) (was [I]:
  "overrides of classes the port does not have (CMapSmartProp, CMapProxy, CImagePlaneNode, CMapSavedCamera, the
  terrain elements, …) are not reversed; they fall back to the class name"): CMapSmartProp 0x1809bbb70
  `Smart Prop (%s)` (smartPropFilename +0x4a8); CMapSavedCamera 0x180a62020 cameraName (+0x498) else
  `Saved Camera`; CMapPhysicsPin 0x180b38ec0 `Physics Pin: %s\n` (targetBodyName +0x4a0) else `Physics Pin`;
  CImagePlaneNode 0x1809eeed0 `ImagePlane (%s)` (V_UnqualifiedFileName of m_ImageFileRelativePath +0x498);
  CMapProxy 0x180b1f1a0 `Proxy`, CMapGroupProxy 0x180b13ee0 → 0x180b20200 `Group Proxy`, each + ` <%s>` when
  proxyName (+0x4a0, 0x180b21ef0) is set (load.ts now reads it); CMapCable 0x18080f7b0 = CMapPath's;
  CMapNavLink / CMapChoreoAnchor 0x180897aa0 = CMapEntity's; Locator 0x180b66070, Workplane Marker 0x180a94ef0,
  the deformers, Cordon, NavData, World and ProxyInstance were already the constants the port had. The terrain
  elements have no node class in the port, so no title reaches them. Port: `node-display-name.ts`; test:
  `node-display-name.test.ts`. Perf (train_zoo, one title, 1,000 calls over 40 nodes): p95 0.2 ms, max 1.5 ms.

## 2. Nav

### 2.1 The two commands [D]

- `Cmd_ToggleNavAlwaysVisible` 0x18014beb0 → 0x180891300(doc+0x10, !+0xa5b).
- `Cmd_ToggleNavMarkupVisibility` 0x18014bee0 → 0x180891360(doc+0x10, !+0xa5c).

On a change, each setter stores the byte, sets +0x678 = 1, and fires `EventNavAlwaysVisibleChange_t` /
`EventNavMarkupVisibilityChange_t` (0x180870310 / 0x1808704a0) to the document's listeners and to
doc+0x18's. They post no status prompt and write no file.

The document constructor 0x180876760 writes `*(u32*)(+0xa5a) = 0x00010000`, so a fresh document has:
- +0xa5a (nav tool active) = 0;
- +0xa5b (Always Visible) = 0;
- +0xa5c (Markup) = **1**;
- +0xa5d = 0.

Writers of +0xa5a found by an instruction scan: `CToolNavMeshPolyclip::vf21` 0x180343320 (activate)
sets it. `vf26` 0x180343980 (deactivate) restores the markup flag it saved at tool+0x138, clears +0xa5a,
and calls 0x180894a90.

### 2.2 The readers: vf107 filter bits 0x80 and 0x100 (settled) [D]

`CMapDoc::IsNodeVisible` 0x180891cd0:
- `mask |= 0x80` when +0xa5c == 0;
- `mask |= 0x100` when `!FUN_18097d790(gameSettings, 0xd8)`, or when +0xa5a == 0 and +0xa5b == 0.

FUN_18097d790 tests the game-feature mask against `GameFeatureSet` (HammerGameSettings +0x994; table at
0x177bc00: Generic, Generic Internal, Dota, HalfLife, Left4Dead, RPG, Citadel, CounterStrike, Tf).
CS2's gameinfo says CounterStrike = 7, and bit 7 is in 0xd8, so CS2 supports nav.

- `CMapEntity::vf107` 0x180896930 (held by Entity, Cable, ChoreoAnchor, NavLink, Path, PathNode):
  `if (mask & 0x80) && !(mask & 4) && FUN_180b35c10(ent)` → hidden. FUN_180b35c10 is
  `FUN_1808336e0(ent, "func_nav_markup")`, a class test that **follows the FGD bases** [D]: with a GD class
  (+0x550) FUN_1806a67c0 lists the class name (+0x18) and recursively each base's (+0xd0 / +0xd8), and any
  `V_CompareNameWithWildcards(query, name, 0) == 0` matches; without one it compares the entity_properties
  classname (+0x538 → +0x98), empty = false. So CS2's `func_nav_gen_proj` (base func_nav_markup) hides too.
  Port: `features/entities/entity-class-test.ts` (`classIs` / `entityIs`, memoized per class and query),
  `nav-visibility.ts`; test `entity-class-test.test.ts`. Cost: 20 000 entities 1.12 ms median / 2.43 p95 (old
  string compare 0.46 / 0.85), 25 runs, only while Nav Markup is off. Selection does
  not matter. Children are hidden with the parent.
- `CMapNavData::vf107` 0x180b29f80: `mask & 0x100` → hidden. Else [D, capstone 0x180b29f9a..0x180b29ff8]:
  p = node+0x198 (0x180865200); if p, w = 0x180865210(p), which walks up from **p's** parent to the first node
  whose vf 0x100 (IsWorld) is true, or null; `w && p != w` → hidden (two IsKindOf calls, CMapWorld / CMapGroup,
  have their results dropped); otherwise the CMapNode filter 0x180851880. So nav data directly under the top
  world shows, and nav data under any other node (group, entity, a prefab's world) hides. Port:
  `nav-visibility.ts` (`parent !== null`: the browser's top world is no node); test `nav.test.ts`.
- No other CMap class overrides vf107 (vtable scan).

So: **Nav Markup off hides func_nav_markup volumes. The nav mesh shows only with the nav tool active or
Nav Always Visible on.** The gameinfo `NavMarkupEntity` key is read by 0x18097cb80, and CS2 sets it to
func_nav_markup.

### 2.3 What CMapNavData draws [D]

`CMapNavData::vf2` 0x180b2a010 runs in layer pass 5. When dirty (+0x431), it rebuilds its render data:
- FUN_180b2f960 frees the old buffers;
- FUN_180b2c180 builds "NavMeshAreas";
- FUN_180b2db90 builds NavMeshInternalEdges / ExternalEdges;
- FUN_180b2c820 builds connections.

It then draws (every draw in render layer 2, with FUN_180b9b750's depth bias DAT_1821e1f70; FUN_180b9a690 skips a
block without vertices or indices). Corrected 2026-12-16 from the full read (nav-wp1-draw): the line width is 2.0
(SetLineWidth 0x40000000), the 1.0 passed to FUN_180b9b590 is the OverrideColorFactor weight, and +0x538 always draws.
- Mode 0 (DAT_182504664): areas +0x438 in render mode 0x13 unless Draw Wireframe (DAT_182504661); with Draw Internal
  Edges (DAT_182504660) the internal edges +0x478 (mode 3, width 2, OverrideColor = settings + 0x16c, factor 1); the
  external edges +0x4b8 (same); with Draw Internal Edges the internal connections +0x4f8 (mode 3, width 2, white,
  factor 0); the external connections +0x538 (same).
- Mode 1: the debug stage DAT_1821e1f74's areas +0x578 (mode 0x13) unless Draw Wireframe; its edges +0x5b8 (mode 3,
  width 2, tinted).
- Mode 2: the Recast stage DAT_1821e1f78's triangles +0x5f8 (mode 0x13).
FUN_180b9b590(draw, colour, weight, alpha) sets OverrideColor (0xac31368b) and OverrideColorFactor (0x8c52b8a9);
FUN_180b9b750(draw, amount) sets D_DEPTH_BIAS (0xba10277b) and DepthBiasAmount (0xb6d7ef92) when amount > 0 (names
found by hashing candidates with the token hash).

The builders (all ported in `web/src/lib/navmesh/nav-draw-*.ts`, with the addresses):
- FUN_180b2db90 (edges): per area edge, the part each two-way connection's far edge projects onto is an internal line
  and is cut out of the edge's segments; what is left (longer than 0.001) is external. Built only when there is at
  least one two-way connection. White vertices.
- FUN_180b2c820 (connections): per connection an arrow (0x180b30300: shaft, head 2 units along the far side's
  perpendicular) between the middles (0x180b2fce0) of the two overlapping edge parts; two-way 0xff82e1be (internal when
  the middles are under 6 apart), one-way 0xffe682aa (external). Ladders: per ladder area slot an arrow from the
  ladder's top (slots 0..3) or bottom (4..6) to the edge facing it best, colours green / blue / red / grey by slot.
- 0x180b2a990 / 0x180b2aff0 (debug stage areas / edges): like the areas, coloured by the poly record's +0x31 byte and
  dimmed by +0x30; 0x180b2f160 copies the Recast vertices (float3 + colour dword) and triangles.

**Transform [D 2026-12-16]** (was [I] "the node's own transform does not move it"): vf2 pushes no transform (it is
not among the 73 callers of PushTransform 0x18141e940 / 0x18141e950) and every buffer goes through FUN_180b30de0 →
FUN_180b9a690 with the render context's matrix-stack top (ctx+0xcc + (ctx+0xc8 − 1)·0x30); the vertices are the
CNavMesh area corners as stored (FUN_180b2c180 ← FUN_18122cf00), no node origin added. So the mesh is in world
space in place, and through an instance it takes the path matrix only (§1.1 of INSTANCES_OVERLAYS.md). Port:
`features/nav/nav-path.ts navPathMatrix` (the copy's path, nested paths composed), applied by NavMeshNode; test
`nav-path.test.ts`. Debug modes 1 and 2 (DAT_182504664)
draw the generation stages.

FUN_180b2c180 fans each area polygon from its first corner, as triangles (first, k-1, k). One vertex
colour per area, alpha 100:

| area attribute word (+0x40, 64-bit, FUN_18122cb80) | state +0x48 & 0x2000 clear | state & 0x2000 set |
|---|---|---|
| neither bit | (40,80,240) | (20,80,140) |
| 0x10000 | (255,255,0) | (120,120,0) |
| 0x40000 (no 0x10000) | (255,0,0) | (120,0,0) |

FUN_18122cb80 returns area+0x40 (u64); FUN_18122c020(mesh, area, mask) tests area+0x48 (u32) [D].
The 64-bit word **is** the file's attribute word [D 2026-12-23] (was [I]): CNavArea::vf9 0x18124d1f0 → 0x18124e620 reads
the area id, then for file versions >= 0x16 a u64, and stores it `& 0x7f002` (0x18124e6d9; 0xd..0x15 a u32 with the
same mask, 9..0xc a u16 and < 9 a u8 unmasked). The +0x48 word is runtime state (ctor 0) [D 2026-12-23] (was [I]), but its
bit 0x2000 does follow from the file: from version 0x23 each polygon record ends with an int (0x181243c70; -1 in older
files), and the loader's last loop hands it with the area to CNavMesh::vf23 0x181232980, which sets 0x2000 when it is
not -1 (a movable mesh's area) and clears it otherwise. So the dim column is the movable meshes' areas, on load too.
Port: `lib/navmesh/nav-area-load.ts`, `nav-mesh-index.ts`, `nav-draw-areas.ts`. The area count (FUN_18122ccc0) is the whole
list of the loaded CNavMesh, and Hammer draws every area in it (no hull filter).

Settings colours (HammerSettings_SetDefaultColors 0x180847d60, table index 0x12 / 0x13 = +0x200 / +0x204):
- NavMeshSolid = 0xfff05028 = (40,80,240);
- NavMeshWireframe = 0xffffc878 = (120,200,255).

The nav mesh itself is a navlib `CNavMesh` at +0x4f8. CDmeNavData in the .vmap holds only the
generation settings [F].

**Where Hammer gets it (settled) [D]:** FUN_180345730, the nav mesh tool's loader (the only user of the
string ".nav"):
1. take the document's path (doc vf 0xd0) and swap its extension for `.vpk`;
2. check with the filesystem that it exists;
3. open it as a `CPackedStore`;
4. read `<map path relative to maps/>.nav` into the CNavMesh (FUN_18122e660);
5. also read a loose `.navdbg` file (debug data) if one exists.

So Hammer shows the nav from the map's own compiled .vpk, as the browser does. In hammer.dll 20261112 the reader (vf11 0x18124f1f0) refuses
sub-versions above vf14's 0, and the shipped .nav files are sub-version 1, so Hammer's own load gives an empty mesh
for them (docs/re/NAV_TOOL.md, Load Nav From VPK). Base CS2 ships
`maps/<map>.nav` inside `game/csgo/maps/<map>.vpk` (de_dust2: 2 242 areas). The one shipped vmap with a
compiled .vpk, `maps/editor/toolscene_lighting_de_dust_day`, has an empty .nav (0 areas) [F].
thumbsrv finds a map below maps/ by searching for `<name>.vpk`, because the browser knows only the file
name.

Nav links are in §2.5.

### 2.4 Browser port

- `features/nav/nav-commands.ts` registers both commands with document semantics. The store's
  `toggles` hold the active session's pair; the pairs of other sessions are parked and swapped when the
  session changes. A new session gets always 0, markup 1. There is no prompt and nothing is saved.
- `features/nav/nav-visibility.ts` holds bits 0x80 / 0x100. The nav tool counts as active when
  `activeTool === 22`. `viewport/view-filter.ts` applies the bits, so drawing, picking and vertex snap
  all agree.
- `features/nav/nav-mesh.ts` ports vf2's draw list; `components/NavMeshNode.tsx` draws it from the node's own
  CNavMesh in the nav tool store (`navMeshes`, filled by Load Nav From VPK), the `.navdbg` stages (`navDbgStages`) and
  the generator's Recast stages (`outputs`). The builders are `lib/navmesh/nav-draw-*.ts`; materials (shared, never
  disposed: translucent FrontSide fill, 2 px fat lines, one depth-bias uniform) in `features/nav/nav-materials.ts`.
  The old VRF drawing (thumbsrv `GET /nav?map=` JSON, hull 0 only) is gone; the route stays for `?raw=1`, which the
  loader reads.

**Open:** the generator's output is not a CNavMesh yet, so a generated mesh draws only once it is one (output[0]) with
its debug stages as 0x38-byte records (navsystem 0x180022200's mapping, `lib/navmesh/nav-debug-stages.ts`).

### 2.5 CMapNavLink [D]

**Data:** CMapNavLink is in the CMapEntity family (classname `ai_nav_link_area`). Its own attributes
(DOCUMENT.md schema row; tool attributes m_eType, m_flWidth, m_vLocatorOffset, m_vLocatorAngles):
- `locatoroffset` (node +0x185c);
- `navlink_type`;
- `width` (+0x1858);
- `locatorangles`;
- `nav_link_movement` / `_reverse`;
- `nav_link_preview` / `_reverse`.

**CMapNavLink::vf2** 0x180bcb33d (secondary vtable 0x181801b90) — nothing while ShowGameObjectsOnly;
otherwise:
- start = origin, end = origin + locatoroffset. The offset is added in **world axes** as read; it is
  not turned by the angles;
- the line: start -> end, width 3, layer 6. Colour (64,64,255,128) (0x80ff4040), or the selection
  colour when selected (layer 0xb then);
- the arrow: a cone at the midpoint from mid - 4*dir to mid + 4*dir, radius 4, 16 sides, layer 0xb,
  same colour;
- the handle: FUN_180bcdeb0(node, 8, 4), a white quad (FUN_181417290, both sides) in render mode 0x1f, as a pick
  target. FUN_180bcdeb0 builds a quad from start + dir*inset to end - dir*inset. Each end is widened by width/2
  along its left axis (column 1 of AngleMatrix 0x180bf5070): the node's angles for the start, angles +
  locatorangles for the end. **Corner order [D 2026-12-16]** (was [I]): s + L·h, s − L·h, e + L'·h, e − L'·h, where
  L' is **negated when it agrees with L** (dot (L'.z·L.z + L'.y·L.y) + L'.x·L.x > 0), so corners 2 and 3 lie on
  the −L and +L sides and 0-1-2-3 is a loop; FUN_181417290 draws triangles (0,1,2), (0,2,3) (and reversed with
  its flag 1), FUN_181417670 the outline 0-1, 1-2, 2-3, 3-0. All in float: dir = normalise(e − s) with
  |d| = sqrtss((dz² + dy²) + dx²), in [1e-17f, 1e17f] → ·(1/|d|), 0 → (0,0,0), else 0x180bfcdf0; h = width·0.5.
  Port: `nav-link-shape.ts linkQuad` (float, this order), test `nav-link.test.ts`;
- with ShowHelpers, the area: FUN_180bcdeb0(node, width, 0), drawn in layer 0x13 as a fill and an
  outline in (44,44,255):
  - unselected: fill alpha 15, outline 60;
  - selected (FUN_180bd1940: the link, or a node in its reference list at +0x1f8, is selected): fill
    140, outline 100;
  - selected with a child selected (child vf 0x1c0): fill 100, outline 60;
- FUN_180bd1020: the link's model preview (not traced).

**Nav flags:** CMapNavLink uses `CMapEntity::vf107`. Bit 0x80 hides only func_nav_markup, so the nav
toggles do not gate links. The "gated by the nav bits" premise does not hold in the decompile.

**Browser:**
- `lib/vmap/nav-link.ts` reads `node.navLink`. A nav link already loaded as an entity, and its element
  keeps every attribute, so files save byte-identical. The three Hammer-written nav link test maps
  (csgo_addons/s2c_rc_probe, format coverage only; base CS2 has none) all round-trip
  (`nav-link.test.ts`).
- `features/nav/nav-link-shape.ts` and `components/NavLinkShape.tsx`, drawn by NodeObject beside the
  entity's helper. Not done: the handle's picking, the selected-child alpha variant, and the model
  preview.

## 3. Grass / detail props: nothing to hide in CS2

Readers [D, TOOLBAR.md Appendix D §2]:
- `CDetailPropObjectManager` (0x180b7f1e0; `UpdateDirtyObjects` 0x180b7fb70 generates props per dirty
  node through FUN_180b80a40);
- the terrain grass tiles (`CMapGrassTile`, grasstilemgr.cpp, vf 0x608);
- `CTerrainGrassTileRenderable::Render` 0x180b5b800.

Evidence that CS2 has none:
- Detail prop types load from `scripts/detail_prop_types.vdata` (0x18006e4a0; toolutils2/detailprops.cpp
  `DetailProps:LoadModels`). Neither `csgo/pak01_dir.vpk` (145 191 files) nor `core/pak01_dir.vpk` has
  any `detail_prop*` file [F]. With no types there is nothing to generate [D 2026-12-23]: UpdateDirtyObjects
  hands each dirty node's faces and their materials to 0x1814b3400 (its only caller). 0x1814afdf0 → 0x1814b0990
  reads four string attributes of each material (tokens 0x41fb7d75, 0x7ba5b1e1, 0x0ab2ecec, 0x31d02c4a at
  0x182217f80; IMaterial2 vf 0x60) and looks each name up in the CDetailPropTypeVData (made empty by the
  CDetailPropManager ctor 0x1814ac210, filled from the vdata resource alone). A name it does not hold gives -1 and no
  entry; with no entry for any face 0x1814b3400 deletes the node's detail object, if it had one, and makes none.
- Terrain grass needs CMapTerrain / CMapTerrainGrass / CMapGrassTile elements. None of the 391 corpus
  .vmap files under content/csgo has a Terrain, Grass or Detail element [F]. CS2 Hammer has no tool that
  makes them (Source 1 detail foliage imports to CMapTerrain only through the S1 importer, 0x181536640).

So the toggle has no visible effect on CS2 content, and the browser's state, prompt and saved key are
exact parity.

## 4. LPV sample grid: ported (LIGHTS.md §15.4)

(An earlier reading said "not portable", from a compiled map's atlas. Hammer never reads that: it reads the bake beside the
.vmap, `<map>_bakeresourcecache.vpk`, and nine shipped maps have one with a light probe volume.)

- Hammer side [D, TOOLBAR.md Appendix D §5]: `CBakeResourceHelper::vf2` 0x1807d4cc0 sends
  `show_lpv_sample_grid` and `is_selected_in_hammer` in a KV3 to the game's light probe volume entity.
- Client side (client_20261124) [D]: `C_EnvLightProbeVolume` takes the tools KV3 in its +0x258
  interface, vf1 0x1802823a0:
  - `box_mins` / `box_maxs` (default ±72);
  - `moveable`, `handshake`, `indoor_outdoor_level`, `StartDisabled`;
  - `is_selected_in_hammer` → +0x69;
  - `voxel_size` → +0x6c;
  - `show_lpv_sample_grid` → +0x6a;
  - `light_probe_size_x/y/z` …

  FUN_1802813c0 sets the scene object's debug-grid flag (+0xfc) to
  **show_lpv_sample_grid && is_selected_in_hammer && tools mode**. **Only the selected volume shows its
  grid.** With the grid off and the volume selected, it substitutes a placeholder volume texture whose
  dimensions are ceil(size / max(voxel_size, 1)) per axis. They are scaled so the largest is ≤ 128, with
  a minimum of 4 on x and y and 1 on z.
- Scene system (scenesystem_20261124) [D: strings, call graph]: `CLightBinnerGPU::DebugLightProbeVolumeGrid`
  draws a `CSceneLPVSampleGridObject` (scenelpvdebuggrid.cpp, VB "SceneLPVDebugGridObjectVB").
  - Each probe sample is a sphere, material `materials/dev/lpv_debug_grid.vmat`.
  - Sphere radius: convar `r_light_probe_volume_debug_grid_samplesize`.
  - Shading: albedo, roughness and metalness convars ("for LPV debug grid"), lit by the volume's
    **baked** probe data (the LPV atlas, ResourceCompiler/BakedLighting/LPVAtlas).
  - The sample count comes from the baked texture's dimensions (+0x108).

## 5. DMX round trip (found while testing overlays)

cache_zoo.vmap used to come back with two differences, both outside the overlays. Both are fixed, and
cache_zoo now saves byte-identical (`static-overlay.test.ts`):
- **Entity angles** lost float bits through their 6-decimal `angles` prop. `save.ts` now keeps the
  element's exact floats while the prop still reads as load wrote it (`fmt`).
- **The string table** was 19 bytes short: Hammer's table lists `m_nFieldDataStates`, an attribute that
  every `CDmExtraVertexStream` creates last but never serializes. `dmx/binary.ts` adds it, as it already
  adds `$prefix_attribute$` and `name`.

All 14 binary .vmap files under content/csgo up to 60 MB round-trip byte for byte through
readDmx/writeBinary.

## 6. CToolStaticOverlay (the overlay tool) [coordinator pass 2026-12-01]

Handlers (build 20261112, tools/re/out/b_old.json; context ToolStaticOverlay) [D]:

| command | handler | does |
|---|---|---|
| LMouse / LMouseAdd / LMouseRemove | 0x1803b29a0 → 0x1803b1340 | nothing while the material is invalid (+0x23d); mode 0 Create: a new CMapStaticOverlay (0x1809020a0) copied from the brush node (vf 0x3d8), added where new nodes go (0x1808794d0), undo "Static Overlay Added"; mode 1 Delete: the overlay under the cursor (0x1803afcb0) deleted (0x18088efb0, flags 1); no undo group is opened, so CUndoHistory vf1 0x18152acf0 puts the removal into the last group: one Undo takes back the delete and the operation before it, and the redo list stays (only OpenGroup 0x18152b0c0 clears it). An empty history opens an unnamed group [D 2026-12-23]; mode 2 Localize: that overlay becomes the target (+0x180), the brush takes its frame (0x180bfb8e0), size and rotation, its material becomes the active one (0x180127970) |
| (the overlay under the cursor) | 0x1803afcb0 | [D 2026-12-23] a hidden overlay is never hit: SetVisible (vf193 0x1808fc2c0) queues it (0x1808873b0), the flush 0x180892d80 runs vf103 0x1808fd450 → 0x1809014a0 → 0x18090ac10, which keeps a projected instance per path of 0x180861040(…, 2), none with +0x370 clear. An instance is tested only when its gathering box (+0x90, 0x180b9df90) overlaps the segment's bounds strictly (0x18086d7d0). Port: `overlay-cursor.ts`, `overlay-under.ts` |
| CreateMode / DeleteMode / LocalizeMode | 0x1803b10a0 | mode +0x240; leaving Localize clears the selection; the mode buttons checked; entering Create re-poses the brush |
| BrushScaleUp/Dn | 0x1803b0400 | halfW (+0x150) ± 0.1·s, s = the middle of the three sizes of the node's local box (+0x14c, 0x1808fc740); then max(x, 0.001) (0x1815a1880) [D 2026-12-23] |
| BrushRotCW/CCW | 0x1803b0530 | rotation (+0x148) ± 5° |
| BrushDepthUp/Dn | 0x1803b05a0 | depth (+0x160) ± 0.05·s, then max(x, 0.001) |
| BrushAspectUp/Dn | 0x1803b06d0 | aspect multiplier (+0x15c) ± 0.05, or the scale (+0x158) when Invert Aspect (+0x23e) is on; then max(x, 0.001) |
| PosOffsetUp/Dn | 0x1803b07b0 | offset along the tangent (+0x14c) ± 0.1·s |
| ResetTransforms | 0x1803b08d0 | rotation 0, offset 0, halfW / scale / aspect / depth 1, then 0x1803b2d70 (the quad anew; no pose) |
| ToggleAspect | 0x1803b0c60 | +0x23e flips; the Invert Aspect box (+0x138) runs it too (UI metacall 0x180087c70 case 0x18) |
| Increment/DecrementRenderOrder | 0x1803b0db0 | Create: the brush's render order ±1 (not below 0); Localize: each selected overlay's, undo "Increment Render Order"; Delete: nothing |
| ApplyTool / ApplyAndCloseTool | 0x1803b0bc0 / 0x1803b0be0 | in Create, the click action; Close then drops the tool |
| CycleHotspotUp/Dn | 0x1803b0950 | the next / previous hotspot rect of the mesh's material; only for a mesh of 4 vertices (+0x6c0) and 1 material (+0x3448) |

Brush from the active material (0x1803b2d70) [D]: must be an overlay material ("Active Material must be of
type overlay!!!", status 4); World Mapping Width / Height ("Active Material does not have user-set World
Mapping Width!!!" / "... Height!!!", status 3); w = clamp(width, 8, 512), h = height (32 when unset); halfW =
w / 2, aspect = w / h; with a hotspot rect, w and h scale by its extent.

Pose (0x1803b3730) [D 2026-12-23; corrected]: X0 (+0x224) = the unit axis of the largest component of the view's up
vector (0x1801571f0; (1,0,0) when parallel to N), chosen only on a cursor move, the commands keep it;
T = normalize(X0 × N) turned by the rotation about N; frame (T, N × T, N); origin = hit + offset·T.

Apply (0x1803b4590) [D 2026-12-23]: the brush node, or in Localize the target, gets its mesh times
diag(scale / last scale · r, aspectMul / last aspectMul · r, r), r = halfW / last halfW (op+0xd0 = 1: texcoords stay),
projectionFar = 2 · depth, origin = pose origin + depth · N, angles = MatrixAngles(frame) (0x180bfc760). No undo record.

Localize (0x1803b1340 mode 2) [D 2026-12-23]: N = the target's up axis, hit = its origin − depth · N, rotation = the
signed angle from normalize(N × normalize((1,0,0) × N)) ((0,0,1) × N for N along x) to its forward axis + 90; halfW and
aspect from its local box; scale and aspect multiplier 1. X0 stays as the last cursor move left it. A target whose
adjustment params pack to 0 (0x180906d30) gets the defaults, outside the undo record "StaticOverlay Selection Changed".

**The overlay under the cursor, 0x1803afcb0 [D 2026-12-23].** Every CMapStaticOverlay under the world (0x1803b5d10, flags 0xd:
not in nested worlds or instance targets; a hidden one has no projected instance) whose origin is in front of the view and whose up axis points
against the view's forward: the segment 0x181420e60 against each triangle of its projected instances from the front
(0x180c38280, one-sided, −0.001 ≤ t ≤ 1.001 clamped to 0..1, then t > 0). The overlay whose hit is nearest to **its own origin** wins, not the nearest to the view, and
nothing in the scene covers one. Port `overlay-cursor.ts`, `overlay-under.ts` (it projects
the overlays itself, so one no view has drawn yet is hit too).

**The surface under the cursor, 0x1803af770 [D 2026-12-23].** Inside the viewport, HitTest (view vf 0x68, flags 0x80, radius 1), in
any view type; the first hit that is no CMapStaticOverlay gives the point and normal.
0x1803af870 loads the first record's testable for every record (`rcx` stays the array base) and calls its vf2: true
(0x180089680) on helpers, false (0x18009db60) on every map node; icon and model helpers record their owner node. HitTestMapObjects
0x18016f1e0 runs first (no flag 8): a pick shape of a selected object's helper under the cursor is the whole hit list,
so it makes the test miss even with a surface in front [D 2026-12-24]. Port: `viewport/manipulator-pick.ts` helperTakesPick
(Paint's trace 0x18034e1c0 too).

**Port** (`web/src/features/static-overlays/overlay-brush.ts`, `overlay-tool.ts`, `overlay-tool-commands.ts`,
`overlay-template.ts`, `components/OverlayBrushPreview.tsx`; hover hook in `viewport/components/Viewport.tsx`
[shared]; test `overlay-brush.test.ts`): the brush quad previews on the surface under the cursor,
a click creates a CMapStaticOverlay (a copy of the brush node: quad, the material, projectionFar = 2 · depth, the
brush's render order) with Hammer's class attribute set and order (values: the constructors' defaults
[D 2026-12-18], `overlay-template.ts`), Delete and Localize act on the overlay under the cursor, every brush command and
render order are ported. Saving: `writeOverlayProjection` (lib/vmap/static-overlay.ts, called from save.ts)
writes edited projection scalars of existing overlays back (unchanged values untouched).

Hotspot cycling [ported] (the face tool's hotspot apply, Alt+H, is docs/re/HOTSPOT.md; its .rect parser `lib/hotspot/hotspot-file.ts` keeps the inset / rotation / tiling fields this overlay path ignores): a material's SubrectDefinition names its hotspot file (materials/rect/*.rect, KV3
`RectangleSets[].rectangles[] { min, max }`, units of 32768 = the whole texture). The files are content-only
(not in the VPKs), so `/api/content` serves `materials/**/*.rect` read-only (writes stay .vmap-only). The
index steps ±1 with wrap; the brush quad takes the rect's UVs and its size from the rect's extent of the World
Mapping size (`hotspots.ts`, `withMaterial` / `withNextHotspot`; test in `overlay-brush.test.ts`).

**Tool Properties panel [ported]** (CToolStaticOverlay::vf14 0x1803af0d0 → panel builder 0x1802a3030) [D]:
groups **Modes** (Create / Delete / Localize, bindable actions 0x85a4ce72 / 0xa55c7637 / 0xdf658e44 = the mode
commands), **Tint** (Color button; Alpha slider 0..255, default 255, OnTintAlphaChangedBySlider), **Color**
(Brightness 0..14 = 7, Contrast 0..14 = 7, Alpha 0..14 = 14), **Shading** (Value Override checkbox, off;
Brightness 0..14 = 7, Roughness 0..14 = 12, Contrast 0..14 = 7, Metalness 0..14 = 2, Alpha 0..14 = 14),
**Normal** (Blend Override checkbox, on; Intensity 0..12 = 9), **Invert Aspect** (off), **Height Blend**. Every
slider has an edit box (…ChangedByEdit slots). Slider value / steps is the MaterialAdjustmentParamsStruct value:
the defaults reproduce base CS2's tool-made overlays exactly (ColorBrightness 0.5, ColorContrast 0.5, ColorAlpha
1, RoughnessBrightness 0.5, RoughnessContrast 0.5, ShadingAlpha 1, NormalIntensity 9/12 = 0.75,
RoughnessMetalnessOverride false, NormalBlendOverride true). Port: `overlay-panel.ts` (table),
`components/OverlayToolPanel.tsx` (tool 32 in ToolProperties), `setLook` in `overlay-tool.ts` (the brush's look
for new overlays; in Localize every selected static overlay's, undo "Copy Adjustment Params" (FUN_1803b5240 with no node [D]), the tint "Set Color Tint" (FUN_1803b4790 [D]), the alpha "Set Color Alpha" (FUN_1803b4a20 [D]), each writing only its own value; a brush command re-poses the Localize target through FUN_1803b4590, a CPolygonMeshOperation "ApplyTransform" with no undo record [D]; Localize loads the target's
values first, as the brush copy vf 0x3d8 does); `writeOverlayProjection` writes tint, renderAmt and the struct
members back. **Shading rows [D 2026-12-16]** (was [I] "Roughness / Metalness write members absent from shipped
structs"): Roughness shares the OnRoughnessBrightness* slots and writes RoughnessBrightness (+0x3c80, mode 4),
Metalness shares OnRoughnessContrast* and writes RoughnessContrast (+0x3c84, mode 5); they are shown instead of
Brightness / Contrast while Value Override is checked (OnOverrideChanged 0x1802aae20, which also rewrites both
overrides and the two shown edits' values; in Localize an edit first records the target, "MaterialAdjustParams Changed" (0x1802a8f60,
0x1802a8000), and an unchanged record is kept, so Undo has both); slider 9 / 12, released 10 / 13 (both read the shown Metalness / Contrast
edit: Hammer's own copy for the Brightness pair), edit 11 / 14; refresh FUN_1802abc00. Port and addresses:
`overlay-shading.ts`, test `overlay-shading.test.ts`. Invert Aspect
is +0x23e [D 2026-12-23]: its box connects to 0x180087c70 case 0x18 → 0x1803b0c60. **Height Blend** [D]: Subdivision
(1..5) → 0x1803b4cb0 (0x1808e67f0, level v − 1; Localize: "Set Subdivision Level"), Height Blend Offset (0..99) →
0x1803b5050 → 0x1803b4ef0, every corner's VertexPaintBlendParams = (v / 100, 0, 0, 0), samples of subdivided corners
included (0x180cdc1d0); pressing the slider in Localize opens the record "MaterialAdjustParams Changed", its steps open none.

**What the material enables** (0x1803b32a0) [D 2026-12-24, ported]: three bool attributes, a missing one false. A
`OverlayHeightBlendEnabled` (0xe57b56fb) and B `VertexPaintHeightBlend` (0x5ab80161): Subdivision and Height Blend Offset
need both. C 0xee009e98 (the one that also shows Material Adjustment Params, §1.8; its name is in none of the shipped
modules): the Color, Shading and Normal sliders with their edits, and Value Override; Blend Override needs A, B and C.
Tint, Invert Aspect and the Roughness / Metalness rows are never touched. Called when the panel is made (vf14 0x1803af0d0,
the active material), on a new active material that is an overlay (0x1803b2d70), by Localize with the target's material
(0x1803b1340) and for a reloaded material (vf1 0x1803af340; the browser has no such event). No shader of the game declares
A or C, so with the game's materials all of these widgets are grey in Hammer, and now here. Port: `overlay-enable.ts`,
`overlay-height.ts`, `hooks/use-panel-enabled.ts`, `components/HeightBlendGroup.tsx`; test `overlay-height.test.ts`.

Localize's re-pose of the target runs from the pose Localize itself read back (0x1803b1340, above) [D 2026-12-23]; port
`overlay-brush.ts`, `overlay-brush-node.ts`, tests `overlay-brush.test.ts`, `overlay-tool.test.ts`.

The brush node has adjustment params of its own beside the panel's [D 2026-12-24]: 0x1803b3bd0 (activation, a new material, Reset,
a hotspot step, Create without a target) writes +0x3c70 = 0.5, +0x3c74 = 0.5, +0x3c78 = 0, +0x3c7c = 1, +0x3c80 = 0.5, +0x3c84 = 0.5,
+0x3c88 = 1, +0x3c8c = 0.75, +0x3c90 = 1 on the node, no tint or alpha, and never calls the panel's refresh 0x1802abc00. A panel value
(0x1803b5240) goes to the node in Create, to the selected overlays in Localize, nowhere in Delete. Port: `look` (panel) and
`brushLook` (node) in `overlay-tool.ts`.
Not ported: the brush preview as a projected overlay (the browser previews the quad itself).

### 6.1 Where the adjustment values go [D 2026-12-23]

The struct is CMapDocMaterialAdjustStruct (embedded property group registered at 0x180903000, "ColorBrightness"
... "RoughnessMetalnessOverride"). It is not a material attribute (was [I]). CStaticOverlayInstanceUpdateJob::vf2
0x180908ac0 packs it into one u32: each float × 15.0f, truncated, 4 bits (low to high: +0x3c70, +0x3c74, the byte +0x3c78
as bit 8, the byte +0x3c90 as bit 9, bits 10-11 zero, +0x3c7c at 12, +0x3c80 at 16, +0x3c84 at 20, +0x3c88 at 24, +0x3c8c
at 28). FUN_180b9f5f0 / FUN_180b9fe50 store it at the surface's +0xa0 and FUN_180b9cd40 writes it to every vertex as the
stream **VertexGenericIntegerData**. The vertex layout keeps the streams the material's vertex program reads (0x181440e20,
0x180d3d6f0). No compiled vertex program of csgo_static_overlay (all 224 static combos, 104 with a program) or of
csgo_lightmappedgeneric (384, 168) has an integer input besides the instance index, and those two are the shaders of
every overlay material in ancient_zoo, cache_zoo, smartprop_zoo and train_zoo (1,618 overlays, 62 materials). **So the values change nothing in
Hammer's CS2 picture**, and the browser, which does not apply them, draws the same.
