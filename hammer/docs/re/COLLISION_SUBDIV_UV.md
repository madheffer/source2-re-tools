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
if (ShowCollision) { FUN_1808f8940(mesh, ctx); if (isWireframeView(ctx) /*0x18141e240*/) return }
// [2026-12-11 correction, I_CLOSED_G21_BACKUPS.md §2: 0x18141e240 is the view host's vf 0x20 = CMapView
//  0x18016b370 `+0x88 == 0` (render mode 0, wireframe), false with no view; not a pick-pass test. The text below
//  and the browser's collision port still read it as the pick pass: open.]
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
- **What the bits do [D, 2026-12-10]** (disasm 0x18141e850 PushRenderMode, 0x181440ce0 the state builder,
  0x18143dd40 the tool material table, 0x181440eb0 the pipeline table; BLOCK_TOOL.md §5.1):
  - PushRenderMode adds two bits only when bit 1 (value 1) is set: 0x40 (D_SNAP_TO_SCREEN_PIXELS) unless the
    view camera's +0x68 equals the constant at 0x181e51e80 (the orthographic marker), and 0x100 (D_THICK_LINES)
    when ctx+0xc0 (the line width) is not 0. 0x100 is not a depth bias (that is 0x20, D_DEPTH_BIAS).
  - 0x181440ce0: value 1 picks `wireframe_vertex_color.vmat` (F_WIREFRAME 1: FillMode Wireframe, CullMode None),
    1|2 `wireframe_vertex_color_translucent.vmat`, 2 alone `vertex_color_translucent.vmat` (F_TRANSLUCENT 1),
    neither `fill_vertex_color.vmat` (values from thumbsrv `/material`); value 4 picks the second pipeline table
    0x1827472c0 = combo D_SHADED; 8 D_NO_CULLING, 0x10 D_NO_ZTEST, 0x20 D_DEPTH_BIAS, 0x80 PatternType.
  - tools_wireframe's compiled states: depth test off only with D_NO_ZTEST; S_TRANSLUCENT turns depth writes off;
    CullMode `F_WIREFRAME || F_NO_CULLING ? None : Back`.
  - So mode 5 (0x21) is the opaque wireframe, depth tested and written, with depth bias; mode **0x1a** (0x26) is a
    translucent fill that **is depth tested**, writes no depth, culls back faces, has depth bias and D_SHADED.
  - D_SHADED (tools_wireframe pixel program S_TRANSLUCENT + D_SHADED, shader file 1 of the dynamic combos 8..15)
    multiplies the colour by saturate((dot(normalize(−(M·[p,1]).xyz), (M·[n,0]).xyz) + max(0, n·(0.5819, 0.3637,
    0.7274)) + max(0, n·(−0.572, −0.6674, −0.4767))) · 0.5), with p the world position, n the world normal and M
    the PerViewConstantBuffer_t matrix at offset 0x80 (SPIR-V member offset). The collision vertex normals are
    flat: the polysoup builder FUN_181263a40 writes cross(b − a, c − a) per triangle, the hull builder
    FUN_18125feb0 the face plane normal, and FUN_1808f8940 turns them by the node matrix (0x180bfcfa0).
  - **M = g_matWorldToView [D 2026-12-10, port changed]** (scenesystem_20261124 in Ghidra): the view constant
    buffer writer 0x1800e8e40 (param_2 = PerViewConstantBuffer_t) stores at +0x80 the transpose (0x1804997f0 is a
    4x4 transpose) of the view's CFrustum +0x1d8 3x4 matrix with the row (0, 0, 0, 1) appended (lines 53-73), at
    +0xc0 CFrustum +0x208 (the projection), at +0x40 the transpose of +0x2c8 and at +0x0 0x1800e8c90's product. The
    CFrustum +0x1d8 matrix is set by 0x1804a7a60 (view 3x4, projection 4x4); its caller 0x1804a6420 passes
    0x18049ae20(camera transform), which is the rigid inverse (rotation transposed, translation −Rᵀt, a 1/scale²
    fix-up); the CFrustum ctor 0x1804a6d80 defaults +0x1d8 to the axis swap rows (0,−1,0,0), (0,0,1,0), (−1,0,0,0)
    and stores +0x388 = (+0x308 projection) × (+0x1d8) (0x1804983c0 multiply). So +0x80 is world → view, which is
    what the browser's `engine-buffers.ts` already writes there (camera.matrixWorldInverse). With it the term is
    dot(normalize(eye − p), n) (a rigid M keeps dot products). Thumbsrv check: `--shader-src tools_wireframe
    --combo S_TRANSLUCENT=1,D_SHADED=1`, SPIR-V member offsets of the PS PerViewConstantBuffer_t: 0x80 (mat4) and
    0x150 (vec2); VS: 0x0 (mat4, the clip transform) and 0x180 (vec4); VS output_4 = the world position, output_0 =
    the normalized world normal.
    Port: `collision-materials.ts` `collisionShadedFillMaterial` (MeshBasicMaterial + the shader lines, three's
    viewMatrix for M, alpha kept) and `flatNormals` (cross(b − a, c − a) per triangle; the port's hull triangles are
    wound counter-clockwise from outside, so this is the outward plane normal too); `CollisionModels.tsx` gives the
    geometry the normals. Tests: `collision-materials.test.ts`.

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
are loaded and saved but drawn by nobody. No whole-table copy hands them out either [D 2026-12-23]: every rip-relative
reference in .text to the active table (0x1824c9590..) and the custom one (0x1824c962c..) is a 4-byte or byte access to one
entry, none a `lea` or a 16-byte move; of the 124 functions that get the settings object as `this`, only the constructor
(0x180846f80) and the settings apply (0x180848220: defaults, then custom → active) touch +0x1a8 / +0x1ac.

### 1.6 Port

- `web/src/features/collision/collision-commands.ts`: registers ToggleCollisionModels (flip, no prompt, not
  saved); called from `app/register-commands.ts` before the toolbar fallback.
- `collision-geometry.ts`: vf208 (`physicsTypeOf`, `entityOf`), per-material parts, polysoup / one hull /
  hull per connected group. `collision-material.ts`: mapbuilder.nonsolid / water from the asset index.
- `lib/mesh/convex-hull.ts`: incremental hull (not the physics interface's builder).
- `components/CollisionModels.tsx` (mounted in `viewport/components/Scene.tsx`): per mesh node, element-cached;
  the two passes of §1.3 with `collision-materials.ts` [D, 2026-12-10; was a depth-tested fill plus a no-depth
  wireframe]: mode 5 an opaque (128,192,255) wireframe, depth tested and written, both sides, D_DEPTH_BIAS; mode
  0x1a the same triangles as a translucent fill (α 128/255), depth tested, no depth write, back faces culled,
  D_DEPTH_BIAS, shaded with D_SHADED (§1.3, [D]). Test: `collision-materials.test.ts`. Same draw count as before,
  two shared materials. The normal mesh draw stays. `lib/vmap/load.ts` keeps a non-default `physicsType` in the
  mesh's props.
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
- The instance flag bit 5 setter [D] (2026-12-11, was [I] "taken as set"): the flags are CHammerModelInstance's
  ctor argument (0x180983250 → 0x181435dd0 stores it at +0x40); for model helpers FUN_1807e9920 (HelperFactory_model
  → 0x1807e9ed0 with helper+0x140) starts at 3 and ORs 0x20 unless the helper is `editormodel` or its parameters hold
  `editorobject` (0x1813ef2a0), which clear bits 0-1 instead (ENTITIES.md "Model helpers"). The other creators pass 0
  or 3 (no bit 5). So editor-object models never draw physics; the port skips them (`CollisionModels.tsx`,
  `modelIsEditorObject`).
- **Port:** `tools/thumbsrv/ModelPhys.cs` + `GET /modelphys` (Program.cs; vite proxy) export the PHYS
  aggregate through VRF as triangles: hulls (faces fanned from the half-edge loops), meshes, spheres and
  capsules (12×8 shells, not Valve's tessellation), each part through its bind pose.
  `features/collision/model-phys-store.ts` fetches it. `components/ModelCollision.tsx` draws entities with a
  model helper (`modelHelperOf`), unless `solid` is 0, in the two colours, with the same two passes as meshes.
  Checked against a scratch build of thumbsrv on another port (dev_cube, a dust crate); the running thumbsrv
  needs a restart to serve it.
- **Model fill culling [D 2026-12-24]** (mode 0x16 = flags 0x22: vertex_color_translucent, CullMode Back, no D_SHADED). Back faces are
  culled, as in the mesh collision fill (mode 0x1a), which has the same state. The debug mesh is vphysics2 vf 0x460 0x180052d80 →
  0x18012d350: a hull's face is the fan (first, i, i + 1) along its half-edges from the face's edge (0x180130750), a mesh's triangles keep
  their stored order (0x180168a80), spheres 0x18016c380, capsules 0x18016ed30. ModelPhys.cs exports hulls and meshes in the same order;
  hull loops run counter-clockwise seen from outside (`collision-winding.test.ts`: the box tables of RnHullCreateBox). hammer 0x181437600
  asks for the reversed front face (flag 4, 0x18141d1f0) only for a flipped deformer; rendersystemdx11 0x180047420 applies it. An open
  collision mesh therefore shows its fill from one side only. The port drew both sides until 2026-12-24.
  Not Valve's: the port's sphere and capsule tessellation (ModelPhys.cs `Shell`, 12 x 8), outward as well.

**Debug lists [D].** The polysoup builder keeps triangles (+0x50, 3 indices) and per-triangle neighbours
(+0x68). FUN_180ab09f0 fills three lists for every polysoup part (the mesh drawer always passes the debug
record):

| list | source | drawn |
|---|---|---|
| +0x38 | FUN_180d357b0(triangles): each edge (min, max index) counted in a hash; the edges used **once** | (64,255,255) width 2, mode 5, every polysoup |
| +0x20 | FUN_181264630: triangle sides with a negative neighbour (the open sides) | (255,64,64) width 4, mode 4, only with `enclosedDebug` |
| +0x08 | FUN_1812649f0 → 0x181262c10: the soup's AABB tree walked against itself; triangles that intersect another | (255,64,255) triangle edges width 3, mode 4, only with `enclosedDebug` |

`enclosedDebug` means a mesh under an entity, with setting +0x32 on (default 1).

The soup is the part's RnMesh, so the lists come after RnMeshCreate's weld (1/32 per axis, vphysics2 0x1801ad8a0).
Neighbours are -1 on an edge one triangle uses and -2 on one three or more share (0x180165750), so the red list has the
second kind too and the cyan one does not. The pair test 0x181263640 passes over triangles that share a vertex index
and keeps both triangles of a pair whose GJK distance (0x181273cf0) is below 1.1920929e-07: touching counts, not only
crossing. The walk goes on after a hit (it returns 1 with a list to fill).

**Port [D 2026-12-23]:** `features/collision/collision-parts.ts` (the parts from `nav-tool/gather/mesh-physics.ts` =
0x180aaf7c0 with flags 0x20 and the active deformer: records merged, simplification, RnMeshCreate / RnHullCreate; hull
faces as fans, 0x18125feb0) and `collision-debug.ts` (`onceUsedEdges`, `openSides`, `touchingTriangleEdges`), drawn in
`CollisionModels.tsx`. Quick-hidden faces (flag bit 0, 0x180ccb9e0's & 7) make no part: `withQuickFaces`. The
collision filter (0x180847b70: settings +0xdf8, null while +0xdf2 is 1, its start value,
0x180847173) is set only by the list 0x1801c8f00 of collision classes, which is not ported: no filter. A build costs
~0.4 ms a box and ~0.2 s for 4,096 quads (node), so `collision-build.ts` keeps each mesh's result for all views and
builds 8 ms a frame.

**Simplification [D].** The part step simplifies when `CMapMesh::vf216` 0x1809a3850 is > 0:
- with physicsSimplificationOverride (+0x3c18) it is physicsSimplificationError (+0x3c1c) squared;
- otherwise, unless a material sets attribute hash 0x184fc5, it is the game settings' default
  (0x18097c2c0).

FUN_180ab5440 rebuilds the soup, welds at 0.03125 (0x3d000000), and runs the meshutils simplifier
(0x180d3f6c0) to that error. Port: `lib/meshutils/physics-simplify.ts`, run by the shared part build.

**Entity exception [D].** FUN_180aaec40 keeps a non-colliding material when `flags & 0x20` (the drawer
passes it) and the mesh's entity answers vf 0x6d8 ≠ 0. **CMapEntity::vf219** 0x1808989a0:
- FGD class type 5 (SolidClass): 2 when the class meta `render_as_world_but_physics_as_entity` is set, else 1;
- otherwise 1 when one of the nodes in its +0x1f8 id list is a visible mesh (+0x370 set, vf 0x138), else 0.

+0x1f8 is CMapNode's `children` element array (DOCUMENT.md §InitAttributes), so only **direct** children count, and the entity is the first CMapEntity at or above the mesh (FUN_1808649e0, parent +0x198) [D 2026-12-11; was [I], and the port kept every mesh under any entity]: a point entity whose mesh sits in a group keeps nothing extra. Ported (entityKeepsNonSolid)
in `CollisionModels.tsx`.

**Asset index late:** the shapes rebuild when the asset index arrives (`useMaterials` assets).

**Read 2026-12-18 (hammer.dll 20261112, ReVa; byte matches with `pe_image.py` norm against vphysics2_20261124)** — the
exact path (ported for Show Collision Models 2026-12-23; `physics-shapes.ts` still uses `collisionTriangles`):
- 0x180aaf7c0(node, flags, path, deformer, groupCfg, &parts, &changed): type = vf 0x680; CMapMesh → 0x180ab2510 and
  error = vf 0x6c0; per merged part (skip: +0x2e == 1 without flags & 0x40, no triangles, ≤ 2 indices; groupCfg →
  0x181261600): error > 0 → 0x180ab5440, then type 2 → IVPhysics2 vf 0x1f8 (count, verts), type 3 → 0x180c3f820
  (groups) + 0x1812651f0 (hulls), type 4 → vf 0x238 (tris/3, idx, 0, nverts, verts) = RnMeshCreate. Each output part
  (0x70) copies the 0x60 record and holds the hull (+0x60) or mesh (+0x68).
- 0x180ab2510: FUN_180cc4600(poly, **1**, 0, &pos, &idx, 0, 0, &lerp, &faceMat): mode 1 lists faces whose face-flag
  word (+0x2fda) & 7 is 0 (quick-hidden, hidden by a set, bit 2) and tests no material slot flags; the triangulator
  0x180cc46f0 (the polygon / subdivided paths of `nav-tool/gather/gravity-mesh.ts`) also writes per corner a lerp
  record {a, b, t} (param 9) and per triangle the face's material index (param 10, the stream picked at line 245).
  0x180aae640(mesh, path, lerp, idx, pos): when the mesh has a deformed copy for `path` (0x1808f7670: mesh +0x3b80
  map keyed by the path, entry +0x60), pos[idx[k]] = lerp of that copy's position stream (same stream id +0x688).
  Then node scale +0xb8 / +0xc0 per position when not (1,1,1); 0x180aaea80 one 0x60 record per material slot
  (+0x3448; +0x2e preset 1; 0x180aaec40 with vf 0x690 / 0x698 / 0x6a0 / 0x6a8 only for a slot with a material);
  0x180ab0050 merges records that are equal in every field (string at +0, +8/+0x10/+0x18, +0x20/+0x24, shorts
  +0x28/+0x2a, bytes +0x2c..+0x2f, floats +0x30..+0x4c, +0x54, +0x58) into parts in first-seen order (the hash only
  speeds the lookup) and maps material → part; each triangle goes to its material's part, its corners deduped per
  part by original vertex (0x1800ba990 appends; part vertices in first-use order).
- Byte-identical shared code: the simplifier 0x180d3f6c0 = vphysics2 0x180386200 (`lib/rnbuild/mesh-decimate*.ts`);
  0x180c3d8c0 = vphysics2 0x1803826d0, 0x180c3e380 = 0x180382ee0, 0x180c43380 = 0x180383b00 (the meshutils weld,
  `lib/meshutils`); the debug soup builder 0x181263a40 = vphysics2 0x180168a80, the hull debug builder 0x18125feb0 =
  0x180130750, the self-intersection walk 0x181262c10 = 0x180164000 (`lib/rnbuild/mesh-flags.ts`). 0x180ab5440's weld
  0x180c3ee00 has no byte twin (read it on its own).
- Not yet read: 0x180aaec40's full record (surface property, masks, floats), 0x180c3f820, 0x1812651f0, 0x180c3ee00,
  IVPhysics2 vf 0x1f8 → which RnHullCreate parameters.

**Still not ported:**
- the pick pass on collision;
- the collision filter FUN_181261600 and the list that sets it (0x1801c8f00);
- the draw in a wireframe view (0x18141e240: 3d Wire and the 2D views' Wireframe shading) [D 2026-12-23]: after it vf2
  returns, so the mesh's own wire is not drawn; no debug list is drawn. Type 4 with the parts' last simplification
  unchanged (record +0x50 = 0, which it is without one): mode 3 (flags 1: opaque wire, no bias), the outline 0x1808f94c0
  mode 2 in (128,192,255) and, with subdivision, mode 3 in (64,96,127). Else the parts' triangles, mode 3. The port draws
  the 3D form over the mesh's wire: the gate belongs in `NodeObject.tsx` and a `wire` prop from `Scene.tsx`;
- a mesh's own detail layer lists (vf 0x6b0 0x1809a37f0: +0x3be8 / +0x3c00 non-empty replace the material's lists): they
  reach only the record's layer mask and type, the same for every slot, so they merge no part differently unless a
  material carries lists of its own;
- cables (CMapCable::vf2 0x180a068c2: the collision filter on the material, then FUN_18081cef0; no view draws a CMapCable
  yet) and the other readers in §1.1. CMapPath is ported (HELPERS_LIGHTS.md §2.6, `path-collision.ts`);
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
  corner patch, 0x1813bcc40 grid, 0x1813c7b90 displace). hammer.dll's own copies were read (2026-12-02, §2.5):
  the patch helpers and the normal grid are the same code; the render mesh does not use the resourcecompiler
  stitch 0x1813c26a0 but its own patch emitter 0x180b97600 (the same triangles in another order, §2.5).
  0x180d3ef80, named here before, only sizes an array. **Not Catmull-Clark:**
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
  Hammer's patch emitter and polygon path, §2.5), stored texcoord samples or a bilinear corner-UV grid.
- `features/subdivision/subdivision-parts.ts` + two lines in `viewport/components/MeshNode.tsx`: with
  ToggleMeshSubdivision on, a mesh with data draws its subdivided parts; picking maps triangles back to the
  source faces. Off, or without data: the cage.
- Unedited maps keep their subdivision bytes (the element is not rewritten). Edits keep the subdivision as Hammer
  does (§2.6, §2.7); the writer rewrites it when it changed.
- Tests: `lib/mesh/subdivision.test.ts`, `lib/mesh/subdivision-normals.test.ts`, `lib/vmap/mesh-extras.test.ts`
  (cache_zoo).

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
- Bake (`bakeSubdivision`, `lib/mesh/subdivision-bake.ts`): BakeSubdivisionForFaces read and ported, §2.8.
- Saving: `lib/vmap/subdivision-writer.ts` writes `subdivisionLevels` per face-vertex row and every
  subdivision stream's blocks. It creates displacement:0 / texcoord:0 and their bindings when missing, and it
  runs only when the mesh's subdivision changed (save.ts), also after a topology rebuild (bake).

**Topology edits:** §2.7.

### 2.5 Normals, triangle order and the node transform [D] (hammer.dll 20261112, read 2026-12-02)

**Path.** 0x180b934c0 walks each face (in its material batches). A face whose first half-edge head has a level
(the byte at polymesh+0x1b38) goes to **0x180b97600**; any other face takes the polygon path below. 0x180b97600
lists the face's half-edges from its first one (0x180cf6740, which also reads, per corner, the level of the
neighbour's corner at this vertex across the next edge: p = max(1, 2^level / 2^faceLevel)). Per corner it builds
every vertex stream's grid through **0x180cfd710** (0x1813c1cc0 in resourcecompiler): stream mode 1 positions
(0x180d03d80), mode 2 normals (**0x180cff740**), mode 3 tangents (0x180cfdae0). A vertex attribute is the corner
attributes lerped, times the stream weight, plus the grid value; a stream with a grid has weight 0, so the normal
is the normal grid's value.

**The patch normal grid, 0x180cff740** (the same code as resourcecompiler 0x1813c3cf0; cs2-map-compiler's
`SubdivisionNormalGrid` port of it was checked bit for bit against Valve's grids). With n = 2^(level − 1),
g = n + 1, h the corner's half-edge (the patch is the corner at its head), c = the smoothing cosine
(polymesh+0x3470) and threshold = c + 1e-5:
1. every point its position normal from the displaced position grid (0x180cfa070 = 0x1813be620): a grid corner
   one triangle's unit normal, every other point the normalised sum of two unit cross products;
2. row n averaged with the previous corner's column n, column n with the next corner's row n, each from
   **0x180cfc3b0** (one border line rebuilt from the control points and the displacement with the line beside it:
   its ends one triangle, the points between two, signed by side and index; the (side, index) branches confirmed
   in the disassembly), each sum normalised;
3. the centre (n, n): the sum over the loop of each corner patch's corner-3 normal (**0x180cf8d70**), normalised;
4. the vertex corner (0, 0), **0x180d02330**: walk the half-edges into the vertex by t = twin(next(cur))
   (0x180cc7220: record +0x20 next, +0x10 twin) back to h; the first t is the end, every t whose edge is not
   smooth for the patches (**0x180d06f60**) a new start; then sum the corner-0 normals (0x180cf8d70) from the
   start up to the end. If a fan half-edge has no face or its corner no level, the result is the cage corner
   normal of h instead (0x180ca27f0); normalised either way;
5. row 0 (the edge of next(h)) and column 0 (the edge of h), each skipped when the edge is open
   (CPolygonMesh::IsEdgeOpen) or hard (flags bit 0); soft = flags bit 1. The neighbour line is 0x180cfc3b0 of
   twin(next(h)) side 1 index 0 (row side) or of prev(twin(h)) side 0 index 0 (column side):
   - none (the neighbour face is not subdivided): the cage corner normals of twin and prev(twin) (row side; the
     column side prev(twin) then twin) lerped by i·0.5/n for i = 1..n, written unnormalised where soft or where
     threshold < dot(current, unit(lerp));
   - else the far end: unit(far + nb[n2]) with far = 0x180cf8d70(prev(twin), 1) (row) or (twin, 2) (column);
     where soft or threshold < dot, point n and nb[n2] become unit(that + point n); then nb[0] = point (0, 0);
   - a coarser neighbour (n2 < n): per neighbour segment the two ends averaged with nb (same test) and the points
     between lerped (not normalised); a finer or equal one: point k averaged with nb[k·n2/n] for k = 1..n−1.

- 0x180cf8d70: P = the displaced control point k, Q1 one grid step towards a neighbour control, Q2 the diagonal
  step (table **0x181818fc0**, 4 × 11 ints, the same values as resourcecompiler's 0x18243e8a0);
  unit((Q1 − P) × (Q2 − P)); zero for a face-less half-edge, the frame normal for a corner without a level.
- Controls and frame, **0x180cf9470**: c0 = the corner, c1 = mid(corner, next), c2 = mid(corner, previous),
  c3 = the loop's mean; the frame from 0x180cf6d50 (the face's first half-edge heads, §2.2). Cached per corner in
  a 0x58-byte record.
- Edge flags (the edge data stream at polymesh+0x258a, type 4, read by edge index 0x180cc1230): bit 0 hard, bit 1
  soft. 0x180d06f60 (patches): flags first, then c > 0.99999 hard, c < 1e-5 smooth, else threshold < dot of the
  two patches' corner-0 normals; it does **not** test for an open edge. 0x180cce430 (the cage, used by
  0x180ca27f0): open → not smooth, then the flags, then the same cosine rules against the two faces' Newell
  normals (0x180ca2550).
- 0x180ca27f0, the cage corner normal: the same t = twin(next) walk with 0x180cce430 on t's edge (its lower-handle
  half), the faces' normals summed from the start up to the end, normalised.
- The smoothing cosine: CMapMesh smoothingAngle, cosf(min(angle, 180) · 0.017453292) at +0x3470 (SetSmoothingAngle
  0x180cdc9c0; the attribute's setter 0x1809b8bc0 flags every vertex 8 when it changes); a node without the
  attribute has the CMapMeshBase constructor's 40 (0x1808ff430, MESH.md §4.11d).
- Normalising (the inlined VectorNormalize): the reciprocal of the length times each axis for lengths between
  1e-17 and 1e17, zero at zero (0x180bfcdf0 beyond).
- A corner with a level and no displacement block is not handled by Hammer (0x180cf8d70 reads it unchecked, so
  what it finds is not defined); the port reads zeros.

**Triangle order, 0x180b97600.** Patches in loop order from the face's first half-edge (corner 1, 2, …, 0 in
PolyMesh numbering). Per patch the vertices are emitted as (a, b, t) records, every attribute lerped between two
grid points and **not renormalised** (normals included): row 0 as n cells of p points lerp(G(0,c), G(0,c+1), k/p),
then G(0,n); then for each row r = 1..n the q − 1 points between G(r−1,0) and G(r,0) (q = the previous corner's
p), then G(r,0..n). Triangles: the first cell's p segments fan to G(1,1); later row-0 segments j to G(1, j+1)
(p = 1) or G(1, ⌊(j + p/2)/p⌋); the bridges (row0[c·p + p/2], G(1,c+1), G(1,c)); the corner
(G(0,0), G(1,1), C1[1]) and column 0's segments to G(1,1); per row r ≥ 2 the column-0 strip (q = 1:
(G(r−1,0), G(r−1,1), G(r,1)), (G(r,0), G(r−1,0), G(r,1)); else the middle triangle first, then the segments below
q/2 to G(r−1,1), the rest to G(r,1)); then the inner cells (G(r,c), G(r,c+1), G(r+1,c+1)),
(G(r,c), G(r+1,c+1), G(r+1,c)). These are the resourcecompiler stitch's triangles in another order and rotation.

**Polygon faces** (no level, in a mesh with subdivision data), 0x180b934c0: the corner streams are copied as they
are (the normal stream is the cage's corner normals); from the first half-edge's head on, each edge gets 2^level
points (0x180d03cd0: the level of the twin's corner, the neighbour's corner at the edge's start; one point when
there is no neighbour), every stream lerped by i/count. The loop is triangulated by **0x180d25020** against the
corners' Newell normal (0x180bfb320); a result of another count than points − 2 zeroes the indices.

**Meshes without subdivision data take the same path** [D, 2026-12-24, disassembly 0x180b94423..0x180b94a19]: per face the
corners from the first half-edge's head on through the node matrix, 0x180bfb320 (call 0x180b945b0), 0x180d25020 with
room for (n − 2)·3 indices (call 0x180b94600), the indices zeroed when the count differs (0x180b949c7). So no face is a
fan: a concave face is cut into ears, a quad splits along its shorter diagonal (corner 1 to corner 3 on a tie). The port
drew fans from corner 0 (a concave face covered its notch, a bent quad folded the other way); now
`lib/mesh/render-triangles.ts`, used by the world cells, the per-node parts, the CS2 streams, paint colours and picking.
The gatherers for overlays (0x180cc7fa0, call 0x180cc88d7) and collision (0x180cc46f0) cut the same way in mesh space.
Cost: ~0.4 µs a quad, once per mesh (90,000 quads 30–55 ms), kept while vertices, faces and place stay.

**Node transform.** The vertex buffer is the polymesh's streams and the patch grids in mesh space. The node
transform (CMapMesh vf 0xa0 = 0x1809eb280: origin and angles, no scales; the caller 0x1808faf20 passes it in) is applied only to the
positions handed to the triangulator and its normal (0x180bfde00 per point); the scene object draws the mesh with
that matrix (0x1808f8cb6 → PushTransform 0x18141e940 → 0x180b9ac90). A mesh node's own scales (+0xb8) reach only
the collision build 0x180ab2510: SetScales 0x1809a2670 scales the vertices and stores nothing, PostLoad 0x1809a2aa0 /
0x1808f0750 leaves the file's value, and none of 138,192 meshes in the 432 maps under 90 MB installed here
has one but for 20 in five hand-made probe maps. So a displacement lives in the mesh-space face frame.

**Port.** `lib/mesh/subdivision-patch-normals.ts` (0x180cf9470, 0x180cf8d70, 0x180cfc3b0, 0x180d06f60,
0x180d02330, 0x180cce430, 0x180ca27f0, on the mesh's half-edge table from `half-edge-order.ts`),
`lib/mesh/subdivision-normals.ts` (0x180cfa070, 0x180cff740), `lib/mesh/subdivision-tessellate.ts` (0x180b97600's
vertex records and triangles), `lib/mesh/subdivision.ts` (`subdividedMesh`: patches in loop order, the polygon
path with the triangulator, three normals per triangle), `lib/mesh/subdivision-node.ts` (the display vertices
taken back to mesh space by the node's angles, the surface built there and turned back, normals with it: the vertex
shader takes a normal through the same matrix, normalize(vec4(vNormalOs, 0) · transform) in csgo_complex),
`features/subdivision/subdivision-parts.ts` (memoised per mesh and node transform). Checked against
cs2-map-compiler's SubdivisionNormalGrid on every subdivided patch of cache_zoo, ancient_zoo and train_zoo (5188
patches, all within 3.5e-5: float32 against double); the ridge-mesh expectations in `subdivision-normals.test.ts`
come from it. corner-normals.ts (the cage's own normals) walks its own ring and takes another fan at a vertex with
two open sides (two ancient_zoo patches differed through it); the subdivision path uses the table walk.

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

**The stream table in the file [D 2026-12-23, 20261112].** Subdivision streams sit in five type groups (float, float2,
float3, float4, int) of six slots. The loader 0x1815dec30 puts each list entry in its group's first free slot
(0x1808b6670), sets the levels, then copies the blocks; the saver 0x1815dd550 writes group by group, slot by slot. A
face-vertex stream's `subdivisionBinding` is (group, slot in that group, source) (0x1815dcab0): in cache_zoo TintColor is
(3, 0) and BlendParams (3, 1) with the list [texcoord, displacement, TintColor, BlendParams, PerVertexLighting]. The port
read the slot as a list index, so tint samples came from the texcoord stream. A corner with a level has a block in every
bound stream: 0x1808b5a80 makes them for a stream bound later (the table default 0x181769da0), 0x180cdad50 for a level
change. Port: `lib/vmap/subdivision-streams.ts`; PerVertexLighting is kept like the paint streams (key 'PerVertexLighting:0', 2026-12-23); a stream outside the table is carried through
a level change in the file's own rows. (After a merge the second mesh's corners can lack a block: MESH.md §4.23.)

**0x1808c7020(corner)** is UpdateSubdivisionUVs per corner, and also runs after every level change through
0x1808c7d50. It needs the texcoord face-vertex stream (+0x10e0) and the texcoord subdivision stream (+0x1b1a,
type 1). It writes only that stream's block, and only when its sample count matches:
- **Float32 and flat blocks** [D 2026-12-23]: `Subdivision.disp` holds one Float32Array per corner (3 floats a sample,
  row by row, as the stream's block), replaced and never written in place. The displaced grids (0x180d03d80), their
  normals (0x180cfa070), the smoothed target (0x180cf7760), the refresh (0x1808d5810), the quad fix (0x180d04e90) and
  AdaptFacesToDisplacement (0x180cf4480) equal hammer.dll's own results bit for bit on 5 meshes
  (`tools/re/paint/subdiv_emu.py` runs the dll, `lib/mesh/subdivision-f32.test.ts` compares; −0 and 0 count as equal).
  The vertex target 0x180d01d30 sums the faces of the half-edges **into** the vertex, from twin(out(v)) by
  twin(next(h)) (0x180cc3fb0, 0x180cc7220): GetFacesConnectedToVertex's order turned by one.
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
  from the topology listener (added faces 7, changed faces 6): every flag source is in §2.10.

Port: `refreshAfterMove` for TransformPositions. It runs on every gizmo tick of a component move
(`features/viewport/gizmo-target.ts`), on the mesh as the previous tick left it, so the ticks chain as Hammer's do.
Topology ops end with the same refresh through `operation` (§2.10).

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
- `mesh-flip.ts`: records stay on their corner; 0x180d031c0 transposes every block, the displacement as the displaced
  grid written back against the reversed frame (was "copied untransposed": wrong, fixed 2026-12-23).

**Faces with mixed corner levels [D, 2026-12-03].** A face AddFace builds over *free* half-edges takes, per reused
half-edge, its twin's corner row: CPolygonMesh listener vf7 0x180ce1220 → 0x180ca6590(corner store +0xb20, dst, src),
which copies the five streams, the level byte at store+0x1018 (= polymesh+0x1b38, through 0x180cdad50, blocks
resampled) and the subdivision streams. Nothing resets it: 0x180d08150 and 0x180cdad50 have no caller in
ClipFacesByPlane 0x180c9db20 / CreateFaceInEdgeLoop 0x180c8fbf0 or ExtendVertices 0x180cad6a0 (callers listed above
and: BevelFaces, 0x180ca6410, 0x1815dec30, 0x180c9cf70, 0x180cd64d0). So Hammer itself makes mixed-level faces:
- **clip caps** (Clipping Tool with caps): each cap corner holds the level of the face across that cut edge (a box
  clipped through faces at levels 1, 2, 0, 5 gives the cap [5, 0, 2, 1]); on an open sheet the cap over its outer
  boundary loop too;
- **a lone vertex extend** (ExtrudeVertices on a vertex with two open edges): AddFace([a, v, b, w]) gives corner v
  the level of the face across a–v, corner b that of the face across v–b, and the corners at w level 0.
Bake takes faces by face level (0x180d03b60, corner 1), so a mixed face whose corner 1 is 0 is not baked. The patch
code then reads such a face through each corner's own level: a coarser neighbour's border line is shorter than the
patch, and Hammer reads past its end (undefined memory, as in the bake, §2.8). The port reads 0 there (`subdivision-normals.ts`
patchNormalGrid seams; it used to throw on `undefined`, which broke drawing a clipped subdivided mesh with caps).
Every other op keeps faces uniform. `lib/mesh/subdivision-uniform.test.ts` checks every op over every face, edge and
vertex of a mixed-level box and a 3 × 3 grid, a seeded 300-op chain and cache_zoo, and the two cases above against the
copy rule, a finite surface, bake and save.

`subdivision-carry.ts` (loop matching, "reshaped faces get 0") is gone.

The Display group's "Subdivision Wireframe" (formerly open here) is settled in §2.11.

### 2.8 Bake [D]

Build 20261112, read 2026-12-02. The command 0x180387990 ("Bake subdivision") clears the face selection (vf 0xb8),
then per mesh runs CMapMesh::BakeSubdivisionForFaces 0x1809aa250(faces, **triangulate 0**, outFaces) and selects
outFaces (0x180922b70(…, 2, 0)).

**CHammerPolyMesh::BakeSubdivisionForFaces 0x1808bd070** (op "BakeSubdivisionForFaces"):
1. the core 0x180cf5100(faces, triangulate, outFaces, outEdges);
2. MergeVerticesWithinDistance(vertices of outFaces (0x180cbef90), 1e-6 (0x358637bd), connect 0, average 1);
3. AssignSmoothingModeToEdges(outEdges, 2): soft;
4. with a normal stream, the corner normals round those vertices are recomputed (0x1808c8bf0). The port stores no
   corner normals (they come from the edge flags), so this step has nothing to write.

**Core 0x180cf5100:**
1. The listed faces whose level (0x180d03c30 on the face's first half-edge, the corner at its head) is 1, then 2,
   … 5, each pass in input order. So coarser faces bake first.
2. Per face, before anything changes, a 0x68-byte record: the level; the vertices from the head of the first
   half-edge on (0x1800bf5a0); the vertex-stream grids (0x180cf1e10 over the +0xd0 store) and the face-vertex-stream
   grids (0x180cf29b0 over +0xb20). Both run per corner from that same head (0x1803344d0), (N+1)² points each,
   N = 2^(level−1): the corner values from 0x180cf9d70 (corner, 0.5 midpoints towards next and previous, mean of
   the loop) lerped as in §2.2, each float then `lerp·w + sample` from 0x180cfd710 (displacement for positions,
   bound subdivision samples for texcoord / paint). The weights are 0x180d04a50's: an unbound stream w = 1 with the
   corner lerp, a bound subdivision stream (texcoord, paint) w = 0 with the corner's own block read at the grid index
   g (stride = the stream's component count, 0x180cfd710), positions w = 0 with 0x180d03d80 → 0x180cf8690: the
   corner's grid at its **own** level, displaced by its own block, written into one buffer (cf1e10's local_2d98) that
   the face's corners share in patch order; a corner without a level writes nothing. All are read with the **face's**
   indices g < (N+1)². So a corner whose level differs from the face's gets its own grid's entry g (scrambled when
   the grid is coarser, the previous corner's buffer entries past its own count), and its blocks past their end are
   undefined memory (the port reads 0, as it does for a buffer entry no corner wrote; a null block reads the zero
   dummy 0x181818fa8).
3. 0x180d08150(face, 0) on every listed face: their corners drop to level 0 and lose their blocks.
4. Per face, **0x180d08df0(face, level, depth 0, vertices, slots, (2N)²·n, 0)** (recursive; runs for n > 2, depth
   < level, and only quads below depth 0):
   1. per side v[i−1] → v[i], i = 0 first (so the side into v[0] first): mid[i−1] = **0x180cf4c30(face, v[i−1],
      v[i], 0.5)**. It walks the face boundary from v[i−1] forward to v[i] (FindHalfEdgeIntoVertexInFace, next,
      head), takes the polyline length L (every segment 0 long → the segment count, each counted 1), and in the
      segment holding L/2, u = (L/2 − before)/length: u < 0.01 → the segment's start vertex, u > 0.99 → its end
      vertex, else SplitEdge(start, end, u) 0x180c916a0. A side a neighbour already split is reused. Everything is
      float32 (disassembly: subss / mulss, |d|² = (dz² + dy²) + dx², sqrtss, addss sums, `whole·t` once, then
      `(whole·t − before) / length`, comiss against 1.0f, 0.01f, 0.99f), and the split vertex's position is the
      vertex stream lerp (b − a)·u + a in float32 (0x180ccce00).
   2. per i: the face holding mid[i−1] and mid[i] (0x180cb5b60 → 0x180cb53a0), AddEdgeToFace(it, mid[i−1], mid[i])
      0x180c8d5e0 (cuts corner v[i] off), c[i] = SplitEdge(mid[i−1], mid[i], 0.5);
   3. per i: AddEdgeToFace(face holding c[i−1], c[i]; c[i−1], c[i]) → e[i];
   4. the face on both e[0] and e[1] (GetFacesConnectedToEdge ×2, f1 tried before f2) is the polygon of the c's:
      **CollapseFace 0x180ca0f50** → 0x180ca0b40: its vertices from the first half-edge's head; the first is collapsed
      with each later one it has an edge to (FindHalfEdge, the full edge, 0x180c9e450), stopping at the first
      refusal; the survivor gets the averaged vertex data (0x180c962d0 / 0x180cdcab0). It is the centre, and each
      corner face is now the quad (v[i], mid[i], centre, mid[i−1]).
   5. Depth 0: per corner i, the quad found from (centre, v[i]) owns slot block i·W² (W = 2N, a W×W row-major slot
      grid): slot 0 ← the half-edge into v[i] (0x180cb5ba0), W−1 ← into mid[i], W²−1 ← into centre, W(W−1) ← into
      mid[i−1]; then the quad recurses at depth 1. Depth d ≥ 1, quad (q0..q3), mids m0..m3 (m_k on q_k → q_k+1),
      centre c: the sub-quads (q0, m0, c, m3) at offset 0, (m0, q1, m1, c) at w, (m3, c, m2, q3) at w·W, (c, m1, q2,
      m2) at (W+1)·w (w = 2^(level−d)), in that order; each is found from (its corner q_k, c), written at its block's
      slots 0, w−1, (W+1)(w−1), (w−1)·W and recursed into before the next. Checked in the disassembly
      (0x180d0938f … 0x180d099d3): the recursion's vertex array [rbp+0x50..0x80] is (q0, m0, c, m3), (m0, q1, m1, c),
      (m3, c, m2, q3), (c, m1, q2, m2), with m_k = mids[k] at [rsi + 16k]; the slot offsets are 0, 2<<(L−d−1),
      (N << (L−d−1))·4 and (4N+2) << (L−d−1). The leaf writes come last, so slot
      (2r+a, 2c+b) ends as leaf cell (r, c)'s half-edge into its corner (a, b).
5. The faces of the slots (0x180d026c0: half-edges → faces, each once) give through 0x180cb3e10 (→ 0x180cb8da0) the
   edges with both faces among them, appended to outEdges: the grid's inner edges, not the baked face's border.
6. Per slot i: patch p = i / (2N)², row R and column C in the patch's 2N×2N slot grid, grid point
   g = (N+1)·⌊(R+1)/2⌋ + ⌊(C+1)/2⌋ + p·(N+1)². The slot's head vertex (0x180ccae80) is noted for g, and its corner
   row (0x180cc1130) is written with the face-vertex grid's g (0x180d07c20 on +0xb20). With triangulate, every cell
   (r, c) then gets AddEdgeToFace(face of slot (2r, 2c), point (r, c), point (r+1, c+1)), appended to outEdges.
7. After every face: per face in the same order, per grid point g, the noted vertex's row is written with the vertex
   grid's g (0x180d07c20 on +0xd0). A vertex two baked faces share ends with the later face's point.
8. outFaces = the faces of every slot, each once, ascending by face handle (a sorted tree), written to the caller's
   list.

Not modelled: what undefined memory holds (block reads past the end, buffer entries no corner wrote: read as 0);
corner-stream lerps of SplitEdge on unbaked neighbours stay in double precision.

Port: `lib/mesh/subdivision-bake.ts` (core and wrapper), `lib/mesh/subdivision-bake-split.ts` (0x180cf4c30,
0x180cb5b60, CollapseFace, 0x180d08df0) on FullEditMesh, so handles, free lists and face starts follow the half-edge
table; `features/subdivision/subdivision-commands.ts`. Tests: `lib/mesh/subdivision-bake.test.ts` (element order of
a level-1 face, a displaced level-2 face, coarser-first neighbours, triangulate, a mixed-level corner, the float32
reuse test).

### 2.9 Quad fix 0x180d04e90 [D]

Build 20261112, read 2026-12-02 in full (decompile and disassembly; 20261124 0x180d04e80). Both arguments are
**edges**, not (edge, face).

**Callers** (every xref):
- CHammerPolyMesh::ExtendEdges 0x1808cdd80, per pair after the vertex move and the material copy: (old edge, new
  edge). The new face already has the old face's level (wrapper 0x180cacd70).
- BridgeEdges 0x180c9a61c, when the bridge face got a level > 0: (edge 1, edge 2).
- The edge tool's FinishExtrude 0x18036c64e (ExtendEdges route), per (new face, old face): E = 0x180cb0410(new face,
  old face), the edge they share; E' = 0x180cbca00(new face, E), the edge across; then (E, E').
- The face tool's FinishExtrude 0x1803816af, per (side face, base edge) left after the stale-face purge:
  (0x180cbca00(side, base), base). The base edges are CHammerPolyMesh::ExtrudeFaces' last output (0x1808ce7e0): per
  side face, 0x180cbca00(side, 0x180cb0410(side, its cap)), the edge across the side from the one it shares with its
  cap. So both FinishExtrudes pass (cap or old-face edge, outer edge).

0x180cbca00(face, edge) = 0x180cbd050(the edge's half in the face, −1): in an even face with more than 2 vertices,
n/2 half-edges on; otherwise invalid.

**Steps:**
1. F = 0x180cb40b0(A, B): A's canonical half's face, else its twin's, whichever is also one of B's faces. None: return.
2. Return unless F's level (the corner of its first half-edge, +0x1b38) is > 0 and F has 4 vertices (0x180ca3af0).
3. oA, oB = the faces across A and B from F (0x180cc7710). Neither has a level (0x180d03b60): return. oA has none:
   A and B swap (in the caller's variables; no caller reads them afterwards).
4. (a0, a1) and (b0, b1) = tail and head of A's and B's halves in F (0x180ccb3f0 → 0x180ccb7f0). n = 2^(level − 1),
   w = n + 1.
5. The half-edges into a0, a1, b0, b1 in F, oA and oB (0x180cb5ba0 ×8). Four lines from 0x180d04280(h, side, 0, …, w):
   A0 = column 0 of a0 in oA, A1 = row 0 of a1 in oA, B0 = column 0 of b0 in oB, B1 = row 0 of b1 in oB.
   - 0x180d04280 takes 0x180d04070's line (0x180cfb9d0's undisplaced line at the **face's** level, plus frame · the
     corner's block when there is one) and resamples it to w points: equal counts are copied; with more points every
     ((count − 1)/(w − 1))-th is taken; with fewer each segment is lerped in (w − 1)/(count − 1) steps (`i · (1/r)`)
     and the last point copied. A line of fewer than 2 points (no level, no face) returns 0 and leaves the output
     alone.
6. B lines:
   - oB invalid (B open): B0 = A1 + (b0 − a1), B1 = A0 + (b1 − a0);
   - otherwise a B line that returned 0: point i = lerp(b, (b0 + b1)/2, i/n).
7. Four passes, i = 0 … n, t = (i · 0.5)/n, line[j] = lerp(from[j], to[j], t):
   - a0 row i (A0 → B1); a1 column i (A1 → B0); b0 row i (B0 → A1); b1 column i (B1 → A0);
   - 0x180cfb9d0(the half-edge into the corner, side, i) gives the undisplaced line and F's frame, 0x180bfa9b0
     inverts the frame; with a displacement stream bound and the corner's block present, sample i·c + j (rows) or
     j·c + i (columns), j < min(w, c), becomes inverse · (line[j] − undisplaced[j]) (0x180bfcfa0). The stream is
     locked and unlocked round each write (0x1808e04d0 / 0x1808ea4e0).
   Every corner is overwritten completely: F becomes the ruled surface between A's and B's boundary lines, halfway at
   the centre. The function flags nothing itself.

**0x180bfa9b0** (checked here): the transpose, then the whole matrix (translation included) divided by the squared
length of its first column (the frame's B axis) when that differs from 1 by ≥ 0.001 and is not 0. B is normalised, so
only a degenerate face's zero frame is special, and it stays zero. A zero-width quad (SetupForExtrude's ExtendEdges at
distance 0) has a zero frame, so the fix writes 0 there; FinishExtrude's call rebuilds it after the drag.

Port: `lib/mesh/subdivision-quad-fix.ts` (`quadFix` on a host over an EditMesh or a PolyMesh, `quadFixMesh`,
`resampleLine`, `oppositeEdge`, `sharedEdge`, `sideBaseEdges`, `finishSideFaces`, `finishExtendedFaces`).
`extend-edges.ts` runs it per pair after the move; the wrapper's level writes now happen on the EditMesh first
(`editFaceLevel`), and `newFaces` / `oldFaces` are output face indices. `features/viewport/comp-extrude.ts` keeps the
side faces' base edges at SetupForExtrude and runs both FinishExtrude steps before the texture step. `toFrame`
(`subdivision-frame.ts`) uses 0x180bfa9b0's single scale. BridgeEdges is ported with the Bridge tool (MESH.md §4.21, `lib/mesh/bridge-edges.ts`).
Not modelled: a corner block smaller than the face's level (Hammer writes past its end; the port skips those samples).
Tests: `lib/mesh/subdivision-quad-fix.test.ts`.

### 2.10 Operation face flags and the end-of-operation refresh [D]

Build 20261112, read 2026-12-02 (20261124 addresses in ADDRESSES.md through manual_mesh.json).

**Recording.** The CPolygonMeshOperation ctor 0x180c898f0(name, flag, bRecord) stores bRecord at +0x40, the flag at
+0xc0 (displacement capture) and 1 at +0xc1. BeginOperation 0x180c96d80 takes the op as polymesh+0x3478 only when none
is open and sets op+0x41 = 1 for a recording op; a nested op is not stored, and its EndOperation returns at once. So
only the **outermost** op records and refreshes. EndOperation 0x180caa260 clears +0x41, sets the op's change summary
(+0x44), re-adapts displacement captured in op+200 (only ops built with the flag; AdaptFacesToDisplacement), then calls
vf10 0x1808e2c30 and clears +0x3478.

The flags live in the op's hash +0x68 (face handle → bits; layout below under **Hash**). Writers:
- **0x180cae780(op, face, bits)** ORs the bits in (only while +0x41). The listener (CPolygonMesh, vtable 0x1818173d0)
  calls it:
  - vf4 0x180ce2410 OnFaceAdded: **7**. Fired by AddFace 0x180c8e7c0 and by SplitFace's new face 0x180c91fa0 (and by
    0x180ce5b00, a mesh-copy path no ported op reaches). It also records new face → source face in the second hash
    +0x88 (0x180cae5d0, which BevelFaces, BridgeEdges and 0x180cacd70 call too; no flags).
  - vf6 0x180ce2270 OnFaceTopologyChanging: **6**. Fired by SplitEdge 0x180c91090 (the face of h, then of its twin),
    SplitFace 0x180c8ce70 (the face), RemoveEdge 0x180ca9060 (both faces, after its checks), RemoveFace 0x180cd7550
    (per half-edge, the face across when there is one; a faceless twin is removed instead), ReplaceFaceEdges
    0x180cd9610 (the face), 0x180cd5e70 (the faces round a vertex: CollapseEdge 0x180c9e450 for both ends,
    MergeUnconnectedVertices), the FlipAllFaces topology 0x180cbfb50 (every face) and 0x180cdf030 (a weld path no
    ported op reaches).
  - vf5 0x180ce2750 OnFaceRemoved (from FreeFace 0x180cc0790): the face leaves both hashes, so a removed face is never
    refreshed.
- **0x180ccfa80(faces, bits)** directly, and **0x180ccf9e0(verts, bits)** on the faces round the vertices:
  - 4: TransformPositions, OffsetFacesAlongNormal, ApplyTransformsToVertices, 0x180cdcbf0 (a vertex position setter:
    SmoothEdges and tool code), 0x180cf4480 (AdaptFaces), every face on ApplyTransform; 0x14: PostLoadFromFile,
    ConstructFromDmeMesh, ConstructFromTexturePlanePolygons, 0x180cd3ef0;
  - 8: AssignSmoothingModeToEdges, 0x1808e73f0, 0x180cdc9c0;
  - texture, UV and material ops: InitializeTextureUVs, edge peel, Fast Texture, QuadSliceFaces, AverageVertexUVs,
    FlipFaceUVs and BridgeEdgesInterpolated 0x10; the texture-parameter ops 0x20 / 0x40 / 0x60 by channel
    (0x180cc7ec0); AssignMaterialToFaces, SetFaceMaterialIndex, BakeWholeMeshOverrideMaterial and 0x180ca7c10 0x80;
    SetFaceFlags 0x100. Of all these only the 4s are & 5.

**vf10** (CHammerPolyMesh 0x1808e2c30): faces & 0xd → corner normals (0x1808c8e20); with subdivision (0x180d04a30),
the faces & 5 from 0x180cc6b10 (hash slot order) → 0x1808d5810(faces, n, op+0xc1), and the bounds reset. Nothing but
the ctor writes +0xc1 (a scan of every `mov byte [reg + 0xc1]` in hammer.dll finds no other writer on an op), so
withNeighbours is always 1.

**Hash** (op+0x68, read 2026-12-02 from the insert, remove, rehash and walk code) [D]:
- Header (offsets from op+0x68): +0x00 slot vector size, +0x04 its allocation count (bit 31: external memory),
  +0x08 slots, +0x10 count, +0x14 capacity (a power of two; mask = capacity − 1), +0x18 minimum capacity
  (0x20, set by the ctor at op+0x80), +0x1c no-grow flag (0 from the ctor). The ctor leaves everything else 0.
- Slot, 0x28 bytes: +0x00 word (0x80000000 = empty; bit 30 = last member of its chain; bits 0..29 the hash),
  +0x08 key = the face handle's first dword, +0x10 the 16-byte handle, +0x20 the flags.
- Key and hash: the face handle dword is index (bits 0..21) | generation << 22. The generation is the handle
  table entry's high 10 bits: FreeFace 0x180cc0790 sets the entry to (entry | 0x3fffff) + 0x400000, a handle
  taken from the free list (0x180c8c480) keeps it, a new table entry and a loaded file (0x180cd5590) start at 0.
  hash = murmur3 fmix32(key): h = (x >> 16 ^ x) · 0x85ebca6b; h = (h >> 13 ^ h) · 0xc2b2ae35; h ^= h >> 16
  (0x180ccfa80, 0x180cae780, vf5). An entry's home is hash & mask.
- Lookup (inlined in 0x180cae780 / 0x180ccfa80): no entry when the home slot holds no member of that home's
  chain; else probe forward, stepping over other chains and empty slots, until the key (hash bits 0..29 and the
  key dword) is met or a member with bit 30 ends the chain.
- Insert 0x180c880a0 (slot size 0x28; 0x180c87eb0 is the same code for the +0x88 hash, slot 0x30): when
  capacity · 3 < count · 4 + 4, rehash((count · 4 + 4) / 3) first; count + 1; the new entry takes its home slot.
  An occupant moves out (0x180155fe0); the new word has bit 30 unless the occupant belonged to its own chain.
- 0x180155fe0(p): walking from the occupant's own home to the first empty slot, the chain's bit 30 moves onto the
  moving entry; if p still has bit 30 after that walk, the walk back from p gives it to the chain member before p
  (when one sits between the empty slot and p). The occupant is copied to the empty slot, p is emptied.
- Rehash 0x180834a70(n): n is raised to the minimum (32), then to a power of two v; the slot vector is
  allocated for v slots (0x1800bf810 mode 1, no doubling), and the capacity is v doubled while 2v fits the
  allocated count. The allocated count is the allocator's block size (g_pMemAlloc GetSize) / 0x28, so the
  capacity is v unless the allocator hands back at least twice the bytes asked for; the port takes v [D
  2026-12-23: measured on tier0 20261112 and 20261124 loaded in-process: g_pMemAlloc vf 0x8 / 0x10 then GetSize (vf 0x88
  0x1801342f0) give exactly the asked size for slots of 0x28 and 0x30 at every power of two 32…4,194,304]. All slots are
  emptied and the old entries re-placed from the **last** old slot to the first (0x1808348b0: the insert's
  placement without lookup or growth check). So the first insert makes 32 slots, the 25th key 64, the 49th 128.
- Remove 0x180c88500 (vf5): the slot is emptied and count − 1; nothing shifts back, except that an entry that
  was at its home and not last has the next member of its chain moved into the home slot, and a last member not
  at its home hands bit 30 to the chain member before it.
- Walk 0x180cc6b10(op, list, mask): slots 0 … capacity − 1 in order, every non-empty slot whose flags & mask, its
  16-byte handle appended. vf10 calls it with 0xd (normals) and 5 (subdivision), so both lists are in slot order.
- FindFacesConnectedToVertices 0x180cb7dd0 (under 0x180ccf9e0): per listed vertex, GetFacesConnectedToVertex
  0x180323100's faces, deduplicated by face index in a red-black tree whose node array is copied out in node
  order, i.e. each face once in first-met order; 0x180ccfa80 then flags them in that order.

So an op refreshes the faces it added, the faces whose loops it changed (split, dissolved into, round a collapsed
edge, flipped, next to a removed face) and the faces round vertices it moved, but not faces whose corners it only
copied (AddFace does not flag the faces next to the new one).

Port: `lib/mesh/op-face-flags.ts`. `FaceFlags` keeps the hash as `lib/mesh/op-face-hash.ts` (slot for slot, as
above), keyed by the packed face handle (`HeStore.handle`: index | generation << 22; `HeStore` keeps the
generations and carries them in `StoreState.gen`). `HalfEdgeMesh.listener` gets the three
listener calls (`faceAdded`, `faceChanging`, `faceFreed`) at the same places in `half-edge-mesh.ts`,
`half-edge-split.ts` and `half-edge-remove.ts`; `EditTable` attaches the open operation to its table, so every EditMesh
made inside an op records. `operation(fn)` is BeginOperation / EndOperation: the outermost call ends with
`refreshSubdivision(result, faces & 5, true)`, a nested call just runs. The op entry points run inside it:
`extendEdges`, `extrudeFaces`, `extrudeEdges`, `extrudeEdgesForDrag`, `extrudeVertices`, `bevelEdges`, `connectEdges`,
`combineFaces`, `clipFaces`, `cutEdges`, each `splitByPlane` piece, `bakeSubdivision`, `flipAllFaces`, `extrudeFacesBy`
(which flags the faces round the offset caps' vertices with 4) and `bevelFaces`. Component moves keep
`refreshAfterMove`. The refresh visits the faces in the hash's slot order (`FaceFlags.faces`). Not modelled: the
op+200 displacement capture (no ported op builds its op with the flag). Tests: `lib/mesh/op-face-flags.test.ts`,
`lib/mesh/op-face-hash.test.ts`.

### 2.11 Display: ShowMeshSubdivision modes and Subdivision Wireframe [D]

Build 20261112, read 2026-12-02 (addresses 20261112; the 20261124 ones are in tools/re/names/manual_mesh.json and
manual_ui.json).

**ShowMeshSubdivision has two values.** It is a bool, settings+0x33: getter 0x180847aa0 returns the byte, setter
0x18084be70 stores it and on a change posts the change event (0x180845810). Its only writers are that setter (called by
Cmd_ToggleMeshSubdivision 0x1801241d0 with `!get`) and the settings loader; its readers are the toggle, the menu check
state (0x1801c78e0, action id 7) and the render-mesh build 0x1808faf20, which passes `byte − 1` (so 0 or −1) to
0x180b994d0 → cache+0x50. The only reader of cache+0x50 is 0x180b934c0's `!= −1` test: no level offset, no cap. So
the two modes are: on = meshes with subdivision data render their tessellated surface and build the two line lists
below; off = the cage, and no subdivision wireframe exists. Both are ported (`toggles.ToggleMeshSubdivision`,
`features/subdivision/subdivision-parts.ts`, `mesh-display/components/MeshDisplay.tsx`).

**The draw flags.** The three tool panels' Display checkboxes are moc slots of CQToolFaceSelectionUI (0x180084bc0:
1 ToggleDrawNormals, 2 ToggleDrawWireframe, 3 ToggleDrawSubdivisionWireframe), CQToolEdgeSelectionUI (0x1800844d0:
0 ToggleDrawEdgeSmoothing, 1–3 the same, 4 ToggleDrawEdgeLength → DAT 0x1824c96cc, 5 DoPerformPeel) and
CQToolVertexSelectionUI (0x180088f40: 2 ToggleDrawNormals, 4 ToggleDrawWireframe, 5 ToggleDrawSubdivisionWireframe).
Each slot sets the bit when the checkbox state is 2, else clears it, in tool+0x258 (Draw Wireframe 1, Show Normals 4,
Show Hard / Soft Edges 8, Subdivision Wireframe 0x10); on a change it calls 0x1808facd0(mesh, flags) for every mesh in
tool+0x248, which stores mesh+0x39d8 and calls vf 0x760(1). The list is rebuilt by 0x1800b3ae0 (the tool's component
selection meshes, slot 66, plus the hover mesh +0x238; a mesh leaving it gets 0), and every mesh gets 0 when the tool
deactivates (vf23 0x1800b1f8d). Defaults: CBaseMeshSelectionTool's constructor 0x1800b1620 writes 0x11; CreateTools
0x180337900 ORs 2 into the vertex tool's (0x13). Nothing saves them.

**The consumer** is CMapMeshBase::vf2 0x1808eda80 (the `this` there is mesh+0xd0, so it reads +0x3908 = mesh+0x39d8;
a displacement scan for 0x39d8 finds only the setter, the getter 0x1808f7ee0 and two constructors). In pass 5:
- 2D views (view vf 0x20): `0x1808fa900(mesh, cache, ctx, colour 0x1808655a0, mode 3, subdiv 1)`, and bit 2 points.
- 3D: the faces (0x1808f94c0 mode 0), then with `flags & 1` (or the node selected with node+0x380 & 2): the wireframe
  draw in SelectionWireframe (settings +0x15c, alpha forced 255; 0x80c0c0c0 when ctx has an override, 0x18141d1f0),
  mode 8 (mode 5 under depth bias then 7 at alpha 0x40 for tile meshes, mesh+0x39e1); otherwise, with the view's
  DrawMeshEdges ("viewport" property), 0x30000000 in mode 8 under depth bias. Both pass `flags & 0x10` as `subdiv`.
  Then `flags & 2` → 0x1808fa230 (unless an override), `& 4` → 0x1808f9c50, `& 8` → 0x1808f9880.
- **0x1808fa900(mesh, cache, ctx, colour, mode, subdiv)**: push `mode`, draw 0x1808f94c0 mode 2; if `subdiv` and the
  polymesh has subdivision (0x180d04a30), 0x1808f94c0 mode 3 in the colour with R, G and B shifted right by one
  (alpha kept); pop.
- 0x1808f94c0 → 0x180b9ac90: mode 2 and 3 are 0x180b96540(cache, …, subdiv = mode == 3), a line scene object over the
  cache's vertex buffer (+0x68, count +0x54) with index buffer +0x70 / count +0x58 ("Polymesh wireframe") or +0x78 /
  +0x5c (the subdivision wireframe, allocated only when its count is positive). With no subdivision data handed to
  0x180b934c0 the +0x5c count is 0, so mode 3 draws nothing while ShowMeshSubdivision is off.
- The lines (0x180b97600 params 11 and 13, per corner patch of n cells with edge ratios p, q, the vertex layout of
  §2.5): **outline** = row 0 (n·p segments through the stitched points) and column 0 (n·q segments: G(r−1,0), the
  q − 1 column points of row r, G(r,0)), i.e. the face boundary on the displaced surface; a face without a level gives
  its polygon loop with the neighbours' points (0x180b934c0). **Subdivision wireframe** = rows 1..n (G(r,0)→G(r,n))
  then columns 1..n (G(0,c)→G(n,c)), one cell a segment: the inner grid and the seams between the face's patches.
- **Show Normals** 0x1808f9c50: positions, normals and tangents of every face-vertex row (0x1808db0b0); lines
  p → p + 8·normal (0xffff2020) and p → p + 8·normalize(tangent.xyz) (0xff2020ff), mode 5 under depth bias. A row with
  subdivision samples (0x180d046f0 > 0, independent of ShowMeshSubdivision) gives every sample position (0x180d03d80)
  and patch normal (0x180cff740) and no tangent row.
- **Points** 0x1808fa230: every vertex passing 0x1808dfcf0(v, 7), size 3, the wireframe colour.
- **Hard / soft edges** 0x1808f9880: mode 4 under depth bias, edges of smoothing mode 1 (0x1808d8d40: flags bit 0) in
  MeshHardEdges, then mode 2 (bit 1) in MeshSoftEdges.
- The tile mesh adds its own normals renderable (CMapTileMesh::vf2 → 0x180af0db0, the only caller of the getter).

**Port.** `features/mesh-display/mesh-draw-flags.ts` (the flags per tool with Hammer's defaults, the panel binding
for every "tool+0x258 & bit" checkbox, the mesh list = meshes owning selected components plus the hovered mesh),
`lib/mesh/subdivision-wire.ts` (both line lists from `patchLayout`), `lib/mesh/mesh-display-lines.ts` (normals,
hard / soft edges), `mesh-display/components/MeshDisplay.tsx` (the vf2 rules above, from `viewport/components/
MeshNode.tsx`). The port's old component-mode edges (#9aa3ad) and vertex dots (#c9d1da, size 6) had no source and
are replaced by these. Tests: `subdivision-wire.test.ts`, `mesh-display-lines.test.ts`, `mesh-draw-flags.test.ts`.
[D, 2026-12-11] (was [I]: hover mesh, node+0x380 & 2 and the ctx override):
- Hover mesh: slot 62 of the three tools (0x180392210, UpdateHoverComponent 0x18036b020, 0x18037f264) stores the hit's
  mesh at +0x238 only when the hit has one and it differs, then rebuilds the list; a miss keeps it. It is cleared by
  vf23 (0x1800b1f62) and by the EventActiveEditScopeChanged_t handler 0x1800b5dd0 when the mesh is no longer
  selectable (+0x371). Port: `mesh-display/hover-mesh.ts`, read in `Scene.tsx`.
- node+0x380: written only through vf 0x638 with 0 / 1 (CObjectSelectionSet vf82 0x1809381a0 and vf94; the slot-82
  callers pass 0 or 1) or Dota's tile instance set (0x18094782e…), so bit 2 (and the bit-4 bounds box) never fires in
  CS2: nothing to model.
- The override (0x18141d1f0, top of ctx+0x250): pushed by 0x18141e7e0 from the path record +0x98, which 0x1808a4610
  fills with GetActiveDeformer(node) 0x1809dcac0 (also 0x1808fa040 for face sets). So a mesh under a shown deformer
  draws its flag-1 wireframe in 0x80c0c0c0 and no flag-2 points in 3D. Port: `MeshDisplay.tsx` `override`.
- 2D views also draw the flag-2 points in the 2D colour (0x1808fa230(…, colour, 3, 1)); the port had none there.
[D, 2026-12-10] The points: 0x1808fa230 calls 0x181415920 (disasm 0x1808fa372..0x1808fa39c) with the three flag bytes
[rsp+0x28] = [rsp+0x30] = [rsp+0x38] = 0, i.e. b0 D_NO_ZTEST off, b1 D_BORDER off, b2 opaque (CUT_TOOL.md "b0 / b1"):
depth tested and written, no frame. Port already matched (`MeshDisplay.tsx` POINT = markerMaterial(…, false, false)).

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
The other readers listed in TOOLBAR.md C §3 [D] (2026-12-11, re-read; was [I]): each passes the value down to a
CHammerPolyMesh op that takes 0x180ccae10 for 3 and 0x180ccc220 for 0 / 1: AverageEdgeUVs 0x1808bb9f0, AverageVertexUVs
0x1808bc610, InitializeFaceTextureParameters 0x1808de750 (via 0x1808ddfd0, the world-align init of 0x180a671d0 /
0x180382c40), InitializeTextureUVs 0x1808de760 (0x1809b4ef0, from 0x180a6ac50 / 0x180a6a960), RotateFaceTextureParmeters
0x1808e58e0 (0x1809b7860, from 0x180383620 / 9c0 / d60), ComputeEdgePeelTextureCoordinates 0x1808c0920 (0x1809ac030, from
0x180a69a90), and 0x1809bad30 / 0x180a6d300 / 0x180a66f70 directly or through SetFaceTextureParameters. So the port's
`editChannels` covers them all. Weld UVs (vertex, 0x180395d70) opens no undo record: its MarkElement finds nothing
recording and only marks the document modified (vf 0x58 → 0x180891230), so the port's weld records no undo entry
(`editNodes(null, …)`; it was an invented "Weld UVs" entry).

### 3.3 Port

- `lib/mesh/polymesh.ts` `uvs1` / `tex1`; read by `lib/vmap/mesh-extras.ts` (display-space axes in
  `load.ts`), written by `lib/vmap/texture-writer.ts` (same topology, into existing streams) and
  `polygon-mesh-writer.ts` (new topology: each stream the mesh has, `texcoord:1` from `uvs1`, the face streams from
  `tex1`) [D 2026-12-23, 20261112]: 0x1815dc010 writes one data stream per mapped slot (`+0x30 != 0`) and nothing for
  an unmapped one. A channel exists when its texcoord attribute is mapped (0x180ccae10 / 0x180ccc220 test mesh+0x10d8
  + 2·{4, 5} from the table 0x181817af8); the face parameters are not looked at (`hasChannel`).
  `save.ts` compares and converts `tex1` like `tex`.
  The face-vertex rows go by half-edge (`edgeVertexDataIndices`), so a face that passes a vertex twice writes both
  corners' own values (`loopPositions`, 2026-12-24: the second pass had got the first one's UVs).
- After a load, a material assignment and every other run of 0x1808eaac0 (the list is in PAINT.md, "The streams follow the
  materials") the four channel-1 attributes are added at zero when a material's vertex layout takes texcoord index 1
  (0x1808dc410) and removed when none does [D 2026-12-23]. Port: `lib/mesh/material-refresh.ts`; the writer adds and drops
  the element's streams (`matchChannel1`).
- `lib/mesh/uv-channels.ts`: `editChannels`, `readChannel`, `setFaceTexOn`, `setFaceUVsOn`. The face tool
  (`features/face-texture/face-texture-ops.ts`, `face-texture-align.ts`) reads `readChannel(uvSet)` and
  writes `editChannels(mesh, uvSet)`; the widget cache refreshes when the UV set changes. Align Cylinder
  (0x180a6ac50 → InitializeTextureUVs 0x1808de760) and Flip UVs (FlipFaceUVs 0x1808d6430) open with the same block and
  write each listed channel's corner UVs [D 2026-12-23]. Justify 0x1808dfec0, Flip Texture 0x1808d6020 and the Fit scale
  0x1808e5cc0 start from each channel's own parameters (`mapFaceTexOn`), not from the channel the widget reads.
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
- [Closed 2026-12-23, D, 20261112] Channel-1 corner UVs follow the parameters after a parameter edit: the listener vf1
  0x1809a48d0 runs 0x1808c1e90 per present channel on the faces flagged 0x180cc7ec0(channel) = 0x20 / 0x40, and that
  divides by GetMaterialTextureSizes 0x1808c6210(channel), whose 0x1809eaf30 / 0x1809eae00 pass `channel == 1` as the
  UV2 flag of the material's world mapping size (`face-texture/channel-texture-size.ts`; the port used UV1's size).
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
