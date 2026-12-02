# Collision models, mesh subdivision, the UV2 channel

hammer.dll build **20261112** (Ghidra/ReVa) unless marked. Tags: [D] read in the decompile, [I] inferred,
[S] strings/tables, [F] read from base CS2 files. Starts from TOOLBAR.md Appendix D §7, Appendix B §6 and
Appendix C §3, and corrects them where noted.

## 1. Show Collision Models

### 1.1 The toggle [D]

- `Cmd_ToggleCollisionModels` (HammerEditorSession) 0x18013ff10 → `FUN_1808920b0(doc)`:
  `set(!get)` on settings +0x31 (getter 0x1808479f0, setter 0x18084bbc0), then `FUN_180886fd0(doc)`, which
  collects the doc's nodes (0x180871c40, flag 3) and calls `vf 0x200(1)` on each, then `vf 0x760(1)` on a
  second list. No status text.
- Saved key "Show Collision Models", but the saver writes 0, so every start begins off. "Show Collision Model
  Enclosed Mesh Debug" (+0x32, getter 0x1808479e0) defaults to 1 and the saver always writes 1.
- Readers of 0x1808479f0 (xrefs): CMapMeshBase::vf2 0x1808edabc, CMapPath::vf2 (0x18080e107), the rope/cable
  key handler 0x180a0ce10 (`static_collision` change → redraw), CMapEntity::vf267 (key change), vf44
  0x18035ecdf, vf123 0x180a06584, vf2 0x180a068c2, CMapLatticeControlPointLocator::vf2 0x180a26e7b (returns in
  the pick pass), SetPhysicsSimplificationError/Override 0x1809b8b17/b5e (redraw), the Qt property table
  0x181341c70, menus 0x1801c6760 / 0x1801c8ec0 / 0x1801d1ae0 / 0x1801d2d10, 0x180826d40, 0x180a11890,
  0x180a11ae0, 0x180983597. Only the mesh path was followed to the end.

### 1.2 CMapMeshBase::vf2 0x1808edabc [D] — correction

```
CMapNode::vf2(); if (pass != 5) return
if (ShowCollision) { FUN_1808f8940(mesh, ctx); if (isPickPass(ctx) /*0x18141e240*/) return }
... the normal draw continues (render-mesh build 0x1808faf20, outlines, selection) ...
```

So in the render pass the collision is drawn **in addition** to the normal draw; only the pick pass picks
the collision instead of the mesh. (TOOLBAR.md D §7 says the draw is replaced.)

### 1.3 FUN_1808f8940(mesh, ctx) [D]

- `enclosedDebug = FUN_1808649e0(mesh) /* first CMapEntity at or above */ && setting +0x32`.
- `FUN_180ab09f0(mesh, 0x20, …, ctx scene, FUN_180847b70(&settings) /* game collision cfg */, …, &debug)`
  fills the triangle list; each vertex gets colour **0x80ffc080 = RGBA (128,192,255,128)**.
- Not the pick pass: `PushRenderMode 5` (0x18141e850), triangles (0x18141b620), pop; again in mode **0x1a**.
  Then, if debug list +0x38 is non-empty: mode 5, colour 0xffffff40 = (64,255,255), line width 2.0, segment
  pairs (0x181415c20). With `enclosedDebug`: list +0x20 in mode 4, colour 0xff4040ff = (255,64,64), width 4.0,
  and list +0x08 as triangle edges, (255,64,255), width 3.0.
- Render-mode flags (table 0x181a3e230, `{mode, flags}` × 8 bytes) [D]: mode 4 = 0x11, 5 = 0x21, 0x1a = 0x26.
  `PushRenderMode` adds 0x100 (depth bias) only when bit 1 is set [D], so bit 1 is the depth-test bit [I];
  mode 0x1a lacks it (no depth test) [I]. What bits 2/4 mean is not settled.

### 1.4 What collides [D]

`FUN_180ab09f0` → `FUN_180aaf7c0(mesh, flags, …)`:
1. `type = mesh->vf208()` (0x680). **CMapMesh::vf208 0x1809a3620**: `t = vf 0x810()` (the stored
   `physicsType`); if `t == 1` (default): no entity above → **4**; entity with no FGD class (+0x550) → 3;
   class tags `PhysicsTypeOverride_Mesh` → 4, `PhysicsTypeOverride_MultiConvex` → 3,
   `PhysicsTypeOverride_SingleConvex` → 2, none → 3.
   `HammerMeshPhysicsType_t` strings (table 0x1821e00b0, stride 0x20) [S]: 0 `none`, 1 `default` ("Dependent
   on context, single convex if part of a…"), 2 `convex_single`, 3 `convex_multi` ("a convex hull for each
   connected group"), 4 `mesh` ("a physics mesh (polysoup)").
2. Parts: `FUN_180ab2510` triangulates the polymesh (0x180cc4600), applies node scales, and groups triangles
   by per-material records from `FUN_180aaea80` (one 0x60 record per mesh material, byte +0x2e preset to 1).
   `FUN_180aaec40` fills a material's record: surface property, collision group (+0x2e = group index, −1 →
   4), interacts-as/with. Its collision attributes come from `FUN_180ab3ce0`, which walks the table
   **0x1821e1300** (13 rows × 0x20: attr, collision group, interactsAs, bytes +0x18/+0x19/+0x1a):

   | attr | group | interactsAs | +0x18 | +0x19 | +0x1a |
   |---|---|---|---|---|---|
   | mapbuilder.nodraw | | | 1 | 0 | 0 |
   | mapbuilder.nonsolid | | | **0** | 0 | 0 |
   | mapbuilder.ladder | | ladder | 1 | 0 | 0 |
   | mapbuilder.blocklos / blocksound / passbullets / npcclip / playerclip / sky / teleportclip / navclip | conditionallysolid | same name | 1 | 0 | 0 |
   | mapbuilder.water | conditionallysolid | water | 1 | **1** | 0 |
   | translucent | conditionallysolid | window | 1 | 0 | **1** (only when a material flag is set) |

   A set attribute with +0x18 = 0 clears "collides" unless +0x19 (water) already forced it on. A material that
   does not collide is skipped unless `flags & 0x20` and the mesh's entity answers vf 0x6d8 ≠ 0.
3. Per part: skipped if byte +0x2e == 1 (unless flags & 0x40), fewer than 1 triangle or 3 vertices, or
   rejected by the game collision cfg (`FUN_181261600`). `physicsSimplificationError` (vf 0x6c0) > 0
   simplifies first (`FUN_180ab5440`; sets the debug flag when the result changed).
   type 2 → one convex hull from the physics interface (vf 0x1f8); type 3 → `FUN_180c3f820` (hulls per
   connected group); otherwise the triangle soup (`FUN_181263a40` / `FUN_18125feb0`).

### 1.5 CollisionWireframe colours — settled [D]

Loader 0x180848450 reads `CollisionWireframe` / `CollisionWireframeDisabled` into the Custom2DColors table
(+0x1bc) at +0x244 / +0x248 = table index 0x22 / 0x23; defaults (`HammerSettings_SetDefaultColors`
0x180847d60) 0xff00ffff = (255,255,0) and 0xffdc1edc = (220,30,220). The active table copy is settings
+0x1a8 / +0x1ac (0x1824c9618 / 0x1824c961c). Colour readers in this build address settings fields
absolutely (e.g. 0x1824c95bc has 40 xrefs); **0x1824c9618 and 0x1824c961c have none**, and neither has the
custom-table pair (0x1824c96b4/b8). The mesh drawer uses its own constants. So in 20261112 the two colours
are loaded and saved but drawn by nobody, except possibly through a whole-table copy (as
`CMapView::UpdateGridColors` copies the grid entries) [I].

### 1.6 Port

- `web/src/features/collision/collision-commands.ts`: registers ToggleCollisionModels (flip, no prompt, not
  saved); called from `app/register-commands.ts` before the toolbar fallback.
- `collision-geometry.ts`: vf208 (`physicsTypeOf`, `entityOf`), per-material parts, polysoup / one hull /
  hull per connected group. `collision-material.ts`: mapbuilder.nonsolid / water from the asset index.
- `lib/mesh/convex-hull.ts`: incremental hull (not the physics interface's builder).
- `components/CollisionModels.tsx` (mounted in `viewport/components/Scene.tsx`): per mesh node, element-cached;
  fill (128,192,255) α 128/255 depth-tested, plus a no-depth wireframe for mode 0x1a [I]. The normal mesh draw
  stays. `lib/vmap/load.ts` keeps a non-default `physicsType` in the mesh's props.
- Tests: `features/collision/collision-geometry.test.ts`, `lib/mesh/convex-hull.test.ts`.

### 1.7 Second pass: props, enclosed-mesh debug, the entity exception [D]

**Props.** No model helper reads 0x1808479f0 directly. `CHammerModelInstance` (vtable 0x18177ca58) slot 41
(0x180983590, a Ghidra-unlabelled stub, now a function) returns the setting. The model instance draw
**FUN_181437b00** (pass 5):

```
if (instance+0x40 & 0x20 /* draws physics */ && vf41() /* ShowCollision */ && !vf7() && !params+0x21)
    { FUN_181437600(instance, ctx, params); if (isPickPass) return }
... normal model draw ...
```

- `vf7` 0x180983840: the instance's node is a CMapEntity and its `solid` key (int, default −1) is **0**, so
  `solid 0` hides the collision.
- **FUN_181437600**: needs the physics interface and a model with physics (0x1810abef0). The colour is
  `vf34() ? 0x80ffc080 : 0x80c8e080`. vf34 0x1809838c0 → 0x18089b2b0 = the entity's class is **prop_static**,
  so prop_static is (128,192,255,128) and every other entity is (128,224,200,128). The physics interface
  (vf 0x460) builds a debug render mesh of the model's physics aggregate (model+0x130) from a descriptor
  (line width 4.0, colour words 0xffffffc0). It is drawn in render mode 0x16 then 5 (pick pass: mode 3).
- The instance flag bit 5 setter was not traced; the port takes it as set for map entities [I].
- **Port:** `tools/thumbsrv/ModelPhys.cs` + `GET /modelphys` (Program.cs; vite proxy) export the PHYS
  aggregate through VRF as triangles: hulls (faces fanned from the half-edge loops), meshes, spheres and
  capsules (12×8 shells, not Valve's tessellation), each part through its bind pose.
  `features/collision/model-phys-store.ts` fetches it. `components/ModelCollision.tsx` draws entities with a
  model helper (`modelHelperOf`), unless `solid` is 0, in the two colours, with the same two passes as meshes.
  Checked against a scratch build of thumbsrv on another port (dev_cube, a dust crate); the running thumbsrv
  needs a restart to serve it.

**Debug lists [D].** The polysoup builder keeps triangles (+0x50, 3 indices) and per-triangle neighbours
(+0x68). FUN_180ab09f0 fills three lists for every polysoup part (the mesh drawer always passes the debug
record):

| list | source | drawn |
|---|---|---|
| +0x38 | FUN_180d357b0(triangles): each edge (min, max index) counted in a hash; the edges used **once** | (64,255,255) width 2, mode 5, every polysoup |
| +0x20 | FUN_181264630: triangle sides with a negative neighbour (the open sides) | (255,64,64) width 4, mode 4, only with `enclosedDebug` |
| +0x08 | FUN_1812649f0 → 0x181262c10: the soup's AABB tree walked against itself; triangles that intersect another | (255,64,255) triangle edges width 3, mode 4, only with `enclosedDebug` |

`enclosedDebug` means a mesh under an entity, with setting +0x32 on (default 1).

**Port:** `features/collision/collision-debug.ts` (`onceUsedEdges`, `intersectingTriangleEdges`),
`openEdges` in `collision-geometry.ts`, drawn as drei `Line` segments in `CollisionModels.tsx`. The
triangles are welded by exact position. The intersection test is all pairs with an AABB prefilter (Möller
segment tests, open bounds; triangles that share a vertex are skipped), and a soup over 3000 triangles is
not tested. Which pairs the engine's overlap test counts is [I].

**Simplification [D].** The part step simplifies when `CMapMesh::vf216` 0x1809a3850 is > 0:
- with physicsSimplificationOverride (+0x3c18) it is physicsSimplificationError (+0x3c1c) squared;
- otherwise, unless a material sets attribute hash 0x184fc5, it is the game settings' default
  (0x18097c2c0).

FUN_180ab5440 rebuilds the soup, welds at 0.03125 (0x3d000000), and runs the meshutils simplifier
(0x180d3f6c0) to that error. The simplifier is not ported, so the display shows unsimplified collision.

**Entity exception [D].** FUN_180aaec40 keeps a non-colliding material when `flags & 0x20` (the drawer
passes it) and the mesh's entity answers vf 0x6d8 ≠ 0. **CMapEntity::vf219** 0x1808989a0:
- FGD class type 5 (SolidClass): 2 when the class meta `render_as_world_but_physics_as_entity` is set, else 1;
- otherwise 1 when one of the nodes in its +0x1f8 id list is a mesh (+0x370 set, vf 0x138), else 0.

Read as "any mesh under an entity keeps its non-solid materials" [I: +0x1f8 taken as the child list]. Ported
in `CollisionModels.tsx`.

**Asset index late:** the shapes rebuild when the asset index arrives (`useMaterials` assets).

**Still not ported:**
- the pick pass on collision;
- physics simplification (the meshutils simplifier, see above);
- the collision-group / game-config filter. Part byte +0x2e == 1 skips a part unless flags & 0x40;
  FUN_181261600 checks the part against the game's collision config. The group index comes from the physics
  interface's collision-group table, which the browser does not have;
- paths and cables (FUN_18081cef0) and the other readers in §1.1;
- grouping hulls per surface property (the port groups per material);
- the debug mesh the physics interface builds for props (the port draws plain triangle shells).

## 2. Mesh subdivision

### 2.1 Storage [F][D]

- `CDmePolygonMesh.subdivisionData` (`CDmePolygonMeshSubdivisionData`): `subdivisionLevels` int array, one
  level per **face-vertex data row** (a corner's row is `edgeVertexDataIndices[h]`), and `streams`. For each
  row with level L > 0, every stream holds a block of (2^(L−1)+1)² samples, blocks in row order. Checked on
  every subdivided mesh of base CS2 ancient_zoo (320), train_zoo (185), cache_zoo (2),
  toolscene_lighting_de_dust_day (3): sample counts always equal the level sum.
- Streams seen: `displacement:0` (vec3), `texcoord:0`, `VertexPaintTintColor:0`, `VertexPaintBlendParams:0`,
  `PerVertexLighting:0`. The face-vertex streams name theirs through `subdivisionBinding`
  (`CDmePolygonMeshSubdivisiondataBinding`): texcoord:0 → type 1, index 0; paint → type 3, index n;
  position (−1, −1, src 1), normal (src 2), tangent (src 3) are computed. texcoord:1 has no binding.
- In memory this is polymesh+0x1b30 (face-vertex store; the level bytes at +0x1b38, MESH.md §4.17). Edge
  flags 2 appear on the open edges of a subdivided plane [F].

### 2.2 Builder [D]

- 0x1808faf20 passes `ShowMeshSubdivision − 1` to 0x180b994d0 (→ cache+0x50). **0x180b934c0**:
  `subdiv = (FUN_180d04a30(polymesh) && cache+0x50 != −1) ? polymesh+0x1b30 : null`; 0x180b90000 counts
  per corner `(1 << (level−1)) + 1` squared vertices (or 1 without a level); 0x180d3ef80 tessellates.
- The tessellation is the shared CPolygonMesh library's. Its patch code was decompiled in resourcecompiler
  20260923 (cs2-map-compiler `MeshTessellation.cs`, docs/addresses/geometry/subdivision.md: 0x1813bda20
  corner patch, 0x1813bcc40 grid, 0x1813c7b90 displace, 0x1813c26a0 stitch); the hammer.dll copies were not
  re-read [I: same library]. **Not Catmull-Clark:**
  - a face is subdivided when the corner at `faceEdgeIndices[f]`'s head has a level;
  - one quad patch per corner: corner p0, c1 = mid(p0, next), centre = mean of the loop, c2 = mid(p0, prev);
    grid point (r, c) = lerp(lerp(p0, c2, r/n), lerp(c1, centre, r/n), c/n), n = 2^(level−1);
  - displacement in the face frame: N = Newell normal (÷ (|n| + FLT_EPSILON)), d = centre − mid(head(first),
    head(next(first))), T = unit(N × d), B = unit(T × N); p += d.x·B + d.y·T + d.z·N;
  - a patch edge meeting a finer neighbour is stitched (p, q = neighbour/face level ratios);
  - a face without a level is a polygon with 2^level(neighbour) points on each shared edge.

### 2.3 Port

- `lib/mesh/polymesh.ts`: `subdiv: { levels, disp, uv }` per corner; `lib/vmap/mesh-extras.ts` reads it
  (texcoord samples through the binding). `lib/mesh/subdivision.ts`: the surface above (patches, displacement,
  stitch, edge points), stored texcoord samples or a bilinear corner-UV grid.
- `features/subdivision/subdivision-parts.ts` + two lines in `viewport/components/MeshNode.tsx`: with
  ToggleMeshSubdivision on, a mesh with data draws its subdivided parts; picking maps triangles back to the
  source faces. Off, or without data: the cage.
- Unedited maps keep their subdivision bytes (the element is not rewritten). Edits keep the subdivision as Hammer
  does (§2.6, §2.7); the writer rewrites it when it changed.
- Tests: `lib/mesh/subdivision.test.ts`, `lib/vmap/mesh-extras.test.ts` (cache_zoo).

### 2.4 Second pass: paint, tools, topology edits [D unless marked]

**Paint.**
- The subdivision streams bound with type 3 (VertexPaintTintColor / BlendParams / PerVertexLighting) are read
  per corner (`Subdivision.paint`, mesh-extras.ts).
- `subdividedMesh` carries every per-corner paint stream through the patches: stored samples, else the
  corner values lerped like the positions (0x1813b82f0).
- `subdivision-parts.ts` colours the surface with `paintColors` of the subdivided mesh. The loader reads the
  face-vertex paint streams (mesh-extras.ts `PAINT_STREAMS`), so loaded subdivided meshes draw their paint.

**Tools.** The handler addresses are from tools/re/out/b_old.json. Each does nothing with no selected
faces, else makes one undo record:

| command | handler | undo | per mesh |
|---|---|---|---|
| Increase/DecreaseSubdivisionLevel (±1) | 0x180387470 | Change sub-division level | 0x1809b4a20 → 0x1808dd260(faces, ±1, min 2): increase → max(cur+1, 2) capped at 5; decrease → cur−1, or 0 below 2; then 0x1808e6460 per face |
| SetSubdivisionLevel0..5 | 0x180387700 (Ghidra calls it Cmd_BakeSubdivision) | Change sub-division level | 0x1809b8730 → 0x1808e67f0: per face whose level (0x180d03b60) differs: ensure subdivision (0x1808b6ab0), every corner's level (0x180d08150), every corner's samples rebuilt (0x1808c7020), faces refreshed (0x1808d5810); none left → subdivision streams cleared (0x1808e3730) |
| UpdateSubdivisionUVs | 0x180383560 | Recompute subdivision texture coordinates | 0x180a6ab10 → 0x1809acb70 → 0x1808c7d50: 0x1808c7020 on every corner of the selected faces |
| BakeSubdivision | 0x180387990 | Bake subdivision | CMapMesh::BakeSubdivisionForFaces 0x1809aa250 → 0x1808bd070, then the new faces are selected (0x180922b70(…, 2, 0)) |

- 0x1808c7020 rebuilds a corner's texcoord samples only (displacement and paint are untouched), read to the end
  in §2.6. The level tools do more (resample, stream round trip, refresh): §2.6.
- Port: `lib/mesh/subdivision-edit.ts`, `subdivision-level.ts`, `subdivision-samples.ts`, `subdivision-refresh.ts`,
  `features/subdivision/subdivision-commands.ts`.
- Bake (`bakeSubdivision`): each patch cell becomes a quad. Vertices are shared on equal positions (4
  decimals), and UVs, paint and face parameters come from the source face. **Not 1:1 [open]:** Hammer's bake
  core is 0x180cf5100 (called from BakeSubdivisionForFaces at 0x1808bd127), a CPolygonMesh implementation of
  its own: it gathers the patch grids (0x180cf1e10 displacement, 0x180cf29b0 face-vertex streams), splits the
  faces' edges (0x180cb3e10 edge list), adds the grid edges with AddEdgeToFace 0x180c8d5e0 and ends with
  0x180d08150(face, 0) on every result. resourcecompiler's 1813baa40 (cs2-map-compiler `SubdivisionBake.cs`:
  recursive quad split, cells cut on the diagonal, 1e-6 merge) is different code, so it is no reference for
  Hammer's element order or weld; 0x180cf5100 (832 lines) still has to be read.
- Saving: `lib/vmap/subdivision-writer.ts` writes `subdivisionLevels` per face-vertex row and every
  subdivision stream's blocks. It creates displacement:0 / texcoord:0 and their bindings when missing, and it
  runs only when the mesh's subdivision changed (save.ts), also after a topology rebuild (bake).

**Topology edits:** §2.7.

### 2.5 Normals

`lib/mesh/subdivision-normals.ts`:
- `positionNormals` is 0x1813be620 ported exactly: a grid corner's normal is one triangle's, every other
  point's is the normalised sum of two unit cross products.
- The seams between a face's own patches are always averaged.
- The face centre is the normalised sum of its patches' centre normals.
- Border points shared with other faces are averaged when the normals pass the smoothing cosine + 1e-5
  (0x1813c8830's test). The smoothing cosine comes from the mesh's `smoothingAngle` (load.ts keeps it), 40°
  when absent [I].
- Edge flags (hard/soft) are not modelled. The library's exact walk is not reproduced: the vertex fan
  0x1813c6140, the border resampling against finer neighbours 0x1813c0960, and the corner normals
  0x1813bd320 from control points and displacement.
- `subdividedMesh` returns per-corner normals (lerped and normalised over stitched points; polygon faces
  take their Newell normal), and `subdivision-parts.ts` replaces the part normals with them.

**Still not ported:**
- the exact library normal walk (above);
- Hammer's triangle order;
- displacement under non-uniform node scales.

### 2.6 Sample blocks, level changes and the displacement refresh [D] (build 20261112, read 2026-12-02)

This section uses 20261112 addresses (the Ghidra build). MESH.md's 0x180d08140 / 0x1808d5800 / 0x1808e2c20 are
the 20261124 addresses of **0x180d08150**, **0x1808d5810** and **CHammerPolyMesh::vf10 0x1808e2c30**; the names
are in ADDRESSES.md (manual_mesh.json, 20261124 addresses with the 20261112 one in the note).

**Where the data lives.** The level bytes belong to the face-vertex store (`store = polymesh+0xb20`, levels at
store+0x1018 = polymesh+0x1b38). Each subdivision stream keeps one block pointer per face-vertex row
(polymesh+0x1d58 for the displacement stream, type 2), sized by the level. So the level and the blocks are row
data. CopyFaceVertexRow 0x180ca6410 copies the level (through 0x180cdad50) and every block (0x180ca7220 …
0x180ca6f80). The streams' lerp 0x180ccdcd0 touches neither.

**0x180cdad50(store, row, level)** (level < 6):
- It counts the subdivided rows (store+0x1008).
- For every subdivision stream (the store+0xa50 list; types 0–4 = float, float2, float3, float4, int) it makes a
  new block of the level's size, filled with the stream default (0x1808b77d0 / 0x1808b7c70 / 0x1808b82f0 /
  0x1808b8d70 / 0x1808b7370).
- 0x1808c92a0 / 0x1808c95f0 / 0x1808c9a70 / 0x1808ca060 / 0x1808c9000 then fill it from the old block. Same
  level: copied. Old finer: every (n_old/n_new)-th sample. Old coarser: each old cell lerped bilinearly.
- Level 0 frees the block.

Port: `resampleBlock`.

**0x180d08150(face, level)**:
- Per corner it takes the old level (minimum over the face, capped at 5) and calls 0x180cdad50.
- When the level is > 0 and some corner had 0, 0x1803344d0 lists the face's corners. Every face-vertex stream
  type then goes through 0x180cf3810 / 0x180cf3ad0 / 0x180cf3d90 / 0x180cf4050 / 0x180cf3550:
  - GetFaceVertexStreamData (0x180bf2090 …). For a subdivided corner, 0x180bf24f0 with flag 0 returns the patch
    grid of the corner values from 0x180cf9d70 (the corner, the 0.5 midpoints towards the next and previous
    corners, the mean of the loop), lerped like the positions.
  - SetFaceVertexStreamData 0x180cdc1d0 (op scope "SetFaceVertexStreamData") writes that grid into the bound
    subdivision block (texcoord, paint).
- Displacement is not a face-vertex stream, so its new blocks are 0.

Port: `setCornerLevels` / `editFaceLevel` (`lib/mesh/subdivision-level.ts`).

**0x1808b6ab0 (ensure)**:
- It creates the `displacement` (type 2, 3 floats) and `texcoord` (type 1) subdivision streams when they are
  missing. A new texcoord stream runs 0x1808c7d50 over every face.
- It adds an extra attribute stream (AddExtraAttributeStream 0x1808b49a0) for each face-vertex stream named
  VertexPaintTintColor, VertexPaintBlendParams, VertexPaintBlendParams1, PerVertexLighting or
  VertexPaintDetailWeight.

**0x1808c7020(corner)** is UpdateSubdivisionUVs per corner, and also runs after every level change through
0x1808c7d50. It needs the texcoord face-vertex stream (+0x10e0) and the texcoord subdivision stream (+0x1b1a,
type 1). It writes only that stream's block, and only when its sample count matches:
- 0x180d03d80 → 0x180cf8690 gives the corner's grid (corners and frame from 0x180cf9470, displacement added
  through 0x180bfcfa0).
- 0x1808c6ae0 gives the patch texcoords:
  - uv0 = the corner's texcoord.
  - uv1 = lerp(uv0, uv(next), A/(A+B)). A = length of the corner's row 0, B = length of the next corner's
    column 0. 0x180cfc120 is the polyline length of 0x180d04070's line (side 0 = row i, side 1 = column i,
    displaced).
  - uv2: likewise, with the corner's column 0 and the previous corner's row 0.
  - uv3 = the edge-midpoint texcoords (each found like uv1), weighted by 1 / length of that corner's column n
    (midpoint → centre). A zero length takes that midpoint alone. The loop first walks every corner once; those
    results are unused.
- Sample (r, c) = lerp(lerp(uv0, uv2, t), lerp(uv1, uv3, t), s):
  - s = arc length along row r up to column c, over the row's length;
  - t = arc length down column c up to row r, over the column's length;
  - either is 0 when the length is 0.

Port: `cornerUVSamples` (`lib/mesh/subdivision-samples.ts`).

**Level tools.** Increase/Decrease run 0x1808dd260 → **0x1808e6460(face, level)** per face. Set runs
**0x1808e67f0** per face. Both act only when the face's level differs:
1. a level > 0 runs 0x1808b6ab0;
2. 0x180d08150;
3. 0x1808c7020 on every corner;
4. 0x1808d5810(faces round the face's vertices (0x1800bf5a0 + 0x180cb8610), 1);
5. when no subdivision is left (0x180d04a30), the subdivision stores are cleared: 0x1808e3730 on +0xd0 / +0xb20
   / +0x1fa8 / +0x29f8, the 30 subdivision stream slots at +0x1570 reset, +0x1b18 / +0x1b1a unbound, and the
   bounds reset.

Port: `setFaceLevels`.

**0x1808d5810(faces, n, withNeighbours)** is the displacement refresh:
1. Per face, 0x1808d51c0. With a level and blocks on every corner, each corner's column n (r = 0…n−1) is
   averaged sample by sample with the next corner's row n (c = 0…n−1): the seam from the edge midpoint to the
   centre. Every corner's centre sample (the last) becomes the mean of the corners' centre samples. These are raw
   frame offsets: one face, one frame.
2. With withNeighbours, per vertex of the faces (0x180cbef90), 0x1808d5af0. It walks the half-edges into the
   vertex (0x1808b19a0) and skips open ones.
   - If every face has a block, the sample 0 world offsets (frame 0x180ca2020 · d) are averaged and written back
     as inverse(frame) · mean. 0x180bfa9b0 is that inverse: the transpose, with a row divided by its axis'
     squared length when that differs from 1 by ≥ 0.001.
   - Otherwise every corner with a block gets sample 0 zeroed.
3. Per edge of the faces (0x180cb3e10) with a face on both sides and a displacement stream:
   - 0x180cc3bb0 gives (h1, h2). 0x1808bbd20(prev(h1), h2) and 0x1808bbd20(prev(h2), h1) each take the first
     corner's row 0 and the second corner's column 0: the two faces' half-lines from the same vertex to the edge
     midpoint, as displaced world points (0x180d04070).
   - Equal counts: the points are averaged one by one.
   - Unequal counts: the coarser points are averaged with every ratio-th finer point, and the finer points
     between are lerped between those averages.
   - A side without a level zeroes the other side's line.
   - 0x180d08500 writes the points back as inverse(frame) · (p − undisplaced p).

Port: `refreshSubdivision` (`lib/mesh/subdivision-refresh.ts`).

**vf10 0x1808e2c30**:
- Faces flagged & 0xd get their corner normals (0x1808c8e20).
- With subdivision, faces flagged & 5 go to 0x1808d5810(faces, n, op+0xc1). CPolygonMeshOperation's ctor
  0x180c898f0 sets op[0xc1] = 1.
- Flag 4 comes from TransformPositions (0x1808e9f77 → 0x180ccf9e0(verts, 4): the faces of the vertices) and
  from the SplitEdge pre-change hook (flags 6).

Port: `refreshAfterMove`. It runs on every gizmo tick of a component move (`features/viewport/gizmo-target.ts`),
on the mesh as the previous tick left it, so the ticks chain as Hammer's do.

**PostLoadFromFile → 0x180d02ed0**: every face gets 0x180d08150(face, the level of its first half-edge's
corner). Port: `postLoadMesh` (`lib/vmap/mesh-extras.ts`, called by `readPolygonMesh`).

### 2.7 Topology ops [D]

The explicit level writes are the callers of 0x180d08150:
- BevelFaces 0x180c9914e: each side face across a cap edge ← the cap's level (0x180d03b60 of the cap). So
  extruded and bevelled side faces are subdivided like their cap.
- BevelEdges 0x180d0ed67: the strip faces ← 0 (Phase 4 step 1).
- BridgeEdges 0x180c9a5f2: the max of the two faces.
- DissolveEdge 0x180ca9610: the max when both faces are subdivided, else 0.
- ExtendEdges' wrapper 0x180cacd70: new face ← old face.
- BakeSubdivisionForFaces' core 0x180cf5100: 0.
- PostLoadFromFile 0x180d02ed0, and the level tools.

Everything else rides on row copies. A corner copy (0x180ca6410) carries the level and blocks; a fresh row
(AddEdge 0x180c90c70) has level 0. SplitEdge: AddEdge copies h's row into n0 and t's into n1 (0x180ca6410), then
0x180ccdcd0 lerps only the streams. So **a split corner keeps the level and blocks of the corner at the head of
the split half-edge in that face**.

Port: every EditMesh carries the corner record (`Corner.sub`, `lib/mesh/edit-mesh.ts`). `splitEdge` gives the
new corner the head corner's record, `defaultCorner` has level 0, and `toPolyMesh` writes `subdiv`. Per op:
- `extrude-faces.ts`: the corner records are copied like the other corner streams, then sides ← cap through
  `applyFaceLevels`;
- `extrude-edges.ts` / `bevel-edges.ts`: strip faces ← 0 (`clearFaceLevels`);
- `extend-edges.ts`: new face ← old face;
- `dissolve-edges.ts`: max-or-0 (`editFaceLevel`, blocks resampled);
- `connect-edges.ts`, `extrude-vertices.ts`, clip, quad slice, combine: corner copies only;
- `mesh-flip.ts`: records stay on their corner, blocks copied untransposed.

`subdivision-carry.ts` (loop matching, "reshaped faces get 0") is gone.

**Still open [open]:**
- 0x180d04e90(old edge, new face) (ExtendEdges step 4; SetupForExtrude per (side, cap edge)). On a quad whose
  corner has a level it rebuilds the quad's displacement from the neighbouring faces' boundary lines (0x180ccb3f0,
  0x180cb5ba0 ×8, 0x180d04280 ×4, then a 0x180cfb9d0 / 0x180bfa9b0 write-back; 816 lines). It has been read only
  to its structure and is not ported.
- The vf10 refresh after topology ops: which faces each op flags & 5 is not mapped (TransformPositions' 4 and
  SplitEdge's 6 are). The port refreshes after component moves only.
- The Display group's "Subdivision Wireframe" (tool+0x258 & 0x10, beside Show Normals & 4 and Draw Wireframe &
  1). Its render consumer is not located: only the panel builders 0x18027c2c0 / 0x180283900 / 0x1802b2730 test
  the bit. The checkbox has no effect in the port.

## 3. The UV2 channel

### 3.1 Storage [F]

Channel 1 is face attrs 16/18/20 + texcoord1 (5) (`GetTextureChannelAttributes` 0x180cc7d40: entries
`{texcoord id, U id, V id, Scale id}` per channel, 0x10 bytes [D]). In files: faceVertexData `texcoord:1`
(standardAttributeName `texcoord1`, semanticIndex 1, flags 1) after texcoord:0; faceData `textureScale:1`
after textureScale:0 and `textureAxisU:1`, `textureAxisV:1` after the channel-0 axes (std names
`textureScale1`, `textureAxisU1`, `textureAxisV1`, flags 0). 2555 of 3839 meshes of the 16 base CS2 vmaps
carry it.

### 3.2 How ops pick channels [D]

`SetFaceTextureParameters` 0x1808e6c60, `AverageEdgeUVs` 0x1808bb9f0 and `JustifyFaceTextureParmeters`
0x1808dfec0 open with the same block:

```
if (uvSet == 3) channels = every present channel (0x180ccae10)
else if (hasChannel(mesh, uvSet) /*0x180ccc220*/) channels = [uvSet]
for each channel: write the same values to that channel's attributes
```

The face tool reads one channel: `GetSelectedFaceTextureParameters` 0x1802567e0 passes
`uvSet < 2 ? uvSet : 0` to 0x1808b9330 (returns nothing when that channel is absent); the functor apply
0x180256e50 calls `CMapMesh::SetFaceTextureParameters(…, uvSet, …)` and, writing back, re-reads with
`uvSet < 3 ? uvSet : 0` (0x1808d9af0). So **All** reads channel 0 and writes every channel.
Fast Texture (0x180331d00) writes "the channel(s) from settings, 3 = all present" (MESH.md §4.16) [D outline].
The other readers listed in TOOLBAR.md C §3 were not re-read; the port assumes the same block [I].

### 3.3 Port

- `lib/mesh/polymesh.ts` `uvs1` / `tex1`; read by `lib/vmap/mesh-extras.ts` (display-space axes in
  `load.ts`), written by `lib/vmap/texture-writer.ts` (same topology, into existing streams) and
  `polygon-mesh-writer.ts` (new topology: channel-1 streams when the mesh has `tex1`; corner UVs its own, else
  channel 0's [I]). `save.ts` compares and converts `tex1` like `tex`.
- `lib/mesh/uv-channels.ts`: `editChannels`, `readChannel`, `setFaceTexOn`, `setFaceUVsOn`. The face tool
  (`features/face-texture/face-texture-ops.ts`, `face-texture-align.ts`) reads `readChannel(uvSet)` and
  writes `editChannels(mesh, uvSet)`; the widget cache refreshes when the UV set changes. Align Cylinder and
  Flip UVs write each listed channel's corner UVs [I: same block].
- Unedited maps: byte-identical (template_defuse, vmap.test.ts); on cache_zoo every mesh element stays as
  loaded and UV2 / subdivision read back equal (mesh-extras.test.ts).
- Tests: `lib/mesh/uv-channels.test.ts`, `lib/vmap/mesh-extras.test.ts`.

### 3.4 Weld UVs [D]

`CToolPolyEdgeSelection::Cmd_WeldUVs` 0x18036f4a0: undo "Weld Edge UVs", then per mesh with selected edges
`AverageEdgeUVs(mesh, edges, uvSet)` 0x1808bb9f0, on the channel list of §3.2. Per edge (FUN_1808eb3f0,
anchor face invalid):
- A and B are the edge's two faces (GetFacesConnectedToEdge 0x180cc3bd0: A the face of the edge's canonical,
  lower-handle half, B its twin's; an anchor equal to B swaps them); aX/aY and bX/bY are their corners at the
  edge's ends.
- `d = mid(aX,aY) − mid(bX,bY)`, each component rounded half away from zero (`(int)(x ± 0.5)`).
- Every corner of face B moves by d (FUN_1808b9dc0 lists B's own corners; the island is not followed).
- Then `aX = bX = (aX+bX)/2` and `aY = bY = (aY+bY)/2`; both faces are flagged 0x10.

- An open edge has no B: FUN_1808eb3f0 runs on, and the invalid face's corner rows resolve to index −1 (0x180cb5ba0 →
  0x180cc1130 returns 0xffffffff), so Hammer reads and writes outside the UV stream; the port leaves such an edge
  alone.

Port: `lib/mesh/average-edge-uvs.ts` (A / B from the mesh's half-edge table, `lib/mesh/half-edge-order.ts`),
`features/uv-sets/weld-uv-commands.ts` (ToolEdgeSelection/WeldUVs).

**Vertex variant [D].** `CToolPolyVertexSelection::Cmd_WeldUVs` 0x180395d70 calls `AverageVertexUVs`
0x1808bc610(mesh, vertices, uvSet, anchor = invalid) per mesh. Per vertex:
- the faces round it (0x180323100) and their corners at it; an anchor face would be moved to the front;
- every face after the first moves by round(c0 − ci), whole tiles (its own corners only);
- every corner at the vertex then takes the anchor corner's UV, or without an anchor the mean;
- the faces are flagged 0x10.

Port: `lib/mesh/average-vertex-uvs.ts` (the faces in GetFacesConnectedToVertex order: the ring from the vertex's
outgoing half-edge, from the mesh's half-edge table) and the ToolVertexSelection command in
`features/uv-sets/weld-uv-commands.ts`.

**Open:**
- **Where Hammer shows UV2.** The render-mesh build writes texcoord1 into the vertex buffer as the
  lightmap UV (strings LightmapUV / lightmapuv, 0x180d3cf00 / 0x180d3d6f0).
  - The only views that could show it are the material shaders' ToolsVis modes. The "Tools Visualization
    Mode" submenu is a runtime list (UI.md); client.dll's table has TOOLS_VIS_MODE_SHOW_UVS 6 and the
    BAKED_LIGHT_* 40–49 modes.
  - Hammer's own render-mode table (docs/data/ui_buttons.json "views") has no UV mode.
  - The browser draws the CS2 shaders with `g_nToolsVisMode` folded to 1
    (features/materials/material-values.ts) and feeds no lightmap-UV vertex stream.
  - Showing UV2 would need: the Tools Visualization submenu and a per-view `g_nToolsVisMode`, texcoord1 in
    cs2-geometry's vertex streams, and a check in the decompiled shader of which mode reads it. Left open
    (materials area).
- Channel-1 corner UVs follow the parameters after a parameter edit [I, as for channel 0].
- Fast Texture is not ported.

## 5. Vertex paint in the vmap (load and save)

Paint was not loaded from or saved to the .vmap at all before this pass.
- `lib/vmap/mesh-extras.ts` reads the face-vertex streams VertexPaintTintColor / VertexPaintBlendParams /
  VertexPaintBlendParams1 (float4) and VertexPaintDetailWeight (float, kept as [x,0,0,0]) per corner
  (PAINT.md §3).
- `lib/vmap/paint-writer.ts` writes them back only when the mesh's `streams` changed (save.ts compares
  identity), also into rebuilt meshes. A missing stream is appended the way base CS2 maps write paint
  streams (standardAttributeName "", vertexBufferLocation 1, dataStateFlags 1); rows no corner owns get the
  descriptor default.
- PerVertexLighting is left as it is in the file.
- template_defuse still saves byte-identical. On cache_zoo, an edited VertexPaintBlendParams reads back and
  the other streams are unchanged (mesh-extras.test.ts).
- Painted meshes now show their paint (paint-colors.ts), and subdivided ones through the patches.

## 4. Other findings

- Whole-file byte identity on cache_zoo fails **before these changes too** (checked with the HEAD versions
  of load/save): the string table loses the unused string `m_nFieldDataStates` (19 bytes). Not in this area.
- ancient_zoo (280 MB) runs node out of memory in a test; cache_zoo is used instead.
- Failing tests from other agents' in-progress work were seen during this pass and checked against copies
  without these changes:
  - extend-edges.test.ts / extrude-edges.test.ts: two tests;
  - static-overlay.test.ts: "pasted overlay".


**Update (coordinator, 2026-12-01):** CS2's toolscenevismodes.txt has no baked-light / lightmap-UV mode, so CS2
Hammer never draws texcoord 1; the browser's Tools Visualization port (TOOLS_VIS.md) passes UV2 to the programs
anyway (mesh-streams.ts). Not drawing UV2 is parity.
