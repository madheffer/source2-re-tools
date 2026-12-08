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
| Toggle LPV sample grid | settings +0x43, not saved, default 0 | sample spheres of the *selected* baked light probe volume | **not ported**: it needs baked probe data, which exists for one base map only (§4) |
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
     material** [D: loop shape; I: +0x3448 is the material count]. Each face then gets FUN_180d1d730
     (transform), FUN_180d24e40(face, 0.125) and FUN_180d24620 (prepare);
  2. FUN_180b9df90: the gathering box is the min / max over every corner `p` and `p - faceNormal * far`,
     expanded by 1 on every side;
  3. world vf 0x718(box, flags): gathers the candidate triangles in that box;
  4. per sub-instance (stride 0xf8): FUN_180d23ec0 = **ProjectPolygonsOntoTriangles**
     (meshutils/triangulatepolygon.cpp:1943), then the normals (from the target surface, or from the base
     polygons with useBaseNormals).

### 1.3 ProjectPolygonsOntoTriangles FUN_180d23ec0 [D]

- `n` = normalize(sum of the polygons' normals).
- `d` = n · mean over polygons of (sum of the polygon's first k corners / k). **k is the first polygon's
  corner count, used for every polygon** (a quirk; it is ported).
- A parallel job (lambda 0x180d24aa0 → FUN_180d1cd10) handles each polygon. It calls FUN_180d20f40(poly,
  dir = -n, far, cull = !projectOnBackFaces, angle, triangles…):
  - FUN_180d23780 tests convexity: every corner's cross(b-a, c-b)·normal has the same sign, with 1e-7
    slack. A convex polygon clips as a whole (FUN_180d1f8a0). A concave one clips once per triangle of
    its own triangulation (+0x3d0).
- Every output vertex is moved onto the plane: `p' = p - (p·n - d) n`. Its texcoords are FUN_180d21cd0(poly, p')
  (§1.5). Two vec4 attributes are blended at face+0x198 and face+0x2b0 (FUN_180d1c2a0); the browser does
  not use them.

### 1.4 Clipping FUN_180d1f8a0 / FUN_180d1e1c0 [D]

```
cull (unless projectOnBackFaces):
  lim = clamp(cos(clamp(angle,0,180)°) + 1e-5, -1, 0.99999)
  keep triangle t when lim < (-dir) · normalize(cross(t1-t0, t2-t0))
if far > 0:
  clip by plane (normal -dir,  through poly[0])               // behind the polygon
  clip by plane (normal  dir,  through poly[0] + dir * far)   // not beyond the reach
for each edge (prev -> cur): clip by plane (normalize(cross(dir, normalize(cur - prev))), through prev)
FUN_180d25610: fan the pieces into triangles
```

FUN_180d1e1c0 keeps `dot(n, p) + w <= 0`. A distance whose square is below
`clamp(maxSquaredEdge * 9.999999e-9, 1.4210855e-14, 1)` counts as 0.

### 1.5 Texcoords FUN_180d21cd0 [D, except where marked]

1. If the polygon has fewer texcoords than corners (+0x100 < +0x28): (0, 0).
2. A convex quad: inverse bilinear coordinates in the quad (FUN_180c39070 returns 1 on success), then a
   bilinear blend of the four texcoords (FUN_180c39aa0).
3. Otherwise the triangle of the polygon's triangulation that holds the point (FUN_180d211e0), blended
   barycentrically.
4. Otherwise a linear map through the corner with the best FUN_180d21a10 score and its two neighbours
   (FUN_180d1de50) [I: the score is taken as the corner's sine].

### 1.6 Drawing [D]

- `vf1` 0x1808fcde0 (IToolRenderCallbacks at +0xd0; not in the pick pass): for each instance,
  FUN_180b9e9c0 draws the projected mesh with its material. Tint = the node's tint (vf195) × the
  instance colour, plus the render alpha (FUN_1809b3bf0).
- `vf0` 0x1808fd4e7 builds the source mesh's scene objects only while Overlay Shapes is on.
- `vf2` 0x1808fd010, layer pass 5:
  - normal pass with Overlay Shapes on: `CMapMeshBase::vf2` (the source mesh), then in layer 0x1b
    FUN_1808f9be0(node, ctx, 1, 0xffffffff): the source wireframe in white [I: which mesh it draws];
  - pick pass: the source mesh, when the node is unselected or the pass flag 0x18141e220 is set;
  - the projection box: skipped in a +0x2e15 world, with ShowGameObjectsOnly, or when settings +0x47
    (getter 0x180847ae0) is off. +0x47 is unsaved; the loader writes u16 0x100 at +0x46, so its default
    is 1, and no button changes it. The box is a cube of OverlayBoxSize about the origin, in the node
    frame. Normal pass: layer 0x1f, then 0x1b in the node colour, and selected also 0x1c in the
    selection colour. Pick pass: solid, (97,255,211) unselected;
  - selected, outside the pick pass: FUN_180909290 draws each source polygon, the polygon moved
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
    decal material, blended, no depth write, polygon offset toward the camera, tint per instance.
  - Box handles are one LineSegments per view (`overlay-box-lines.ts`).
  - With shapes on, the overlay draws as a normal MeshNode plus the white wireframe. With shapes off, it
    draws only a pick-layer mesh. When selected, it also draws the projection volume.

- Second pass:
  - **Copy, paste and duplicate** keep the class: `save.ts createElement` -> `overlayElement` builds a
    CMapStaticOverlay. It has the cache_zoo attribute order and the source's class attributes, which load
    keeps in `overlay.classAttrs`, including MaterialAdjustmentParamsStruct. Its angles are the source's,
    and the mesh writer turns the display-space vertices back by them. Test: a pasted overlay reloads
    with identical attributes and texcoords.
  - **Model targets** (`model-triangles.ts`): an entity with a `model` key is a target in modes 0, 2 and
    3, but not in mode 1. Its triangles are the LOD 0 draws its bodygroups mask shows, posed by origin,
    angles and scales as EditorModel poses them. The overlay requests the model and re-projects once it
    has loaded. An unloaded model has no bounds, so a model entity is a candidate when its origin lies
    within 256 units of the gathering box [I].
  - **useBaseNormals:** each projected triangle takes its source polygon's normal (FUN_180b9fe50's
    param_10 branch). Otherwise it takes the target triangle's normal (flat; Hammer blends the target's
    vertex normals [I]).
  - **Box handle:** turned by the node's angles as read (`overlay.angles`), and pickable (a solid cube on
    the pick layer, as vf2's pick pass draws it).
- **Seen in headless Edge:** cache_zoo's overlay wall, with an overlay selected and SnapCameraToSelection
  run. Rust streaks, posters, number stencils and signs are projected onto the wall mesh, the box
  handles show, and Toggle Overlay Shapes adds the textured source mesh and its white wireframe.

**Not ported or not settled:**
- Which node classes world vf 0x718 gathers for each flag bit, beyond meshes and models, is not traced.
  Overlays never project onto overlays here [I].
- A model entity counts only through its `model` key; a class whose FGD names the model is not a target.
- A concave polygon uses a fan, where Hammer uses its own triangulation at +0x3d0. A subdivided source
  mesh is not subdivided first.
- MaterialAdjustmentParams (ColorBrightness / Contrast / Alpha, Roughness*, ShadingAlpha,
  NormalIntensity, the two overrides) are kept and copied, but their effect on the picture lives in
  csgo_static_overlay.vfx, whose code was not read, so they are not applied.
- The projected overlay draws only in shaded views [I].
- The box frame is the node's angles from load; rotating an overlay in the browser bakes the turn into
  its vertices and leaves those angles behind.
- New overlays cannot be created: CToolStaticOverlay (tool 32, toolstaticoverlay.cpp;
  ConvertToStaticOverlay "Meshes To Overlays" 0x180902370 builds overlays from selected meshes) was not
  reversed in this pass.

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
  `FUN_1808336e0(ent, "func_nav_markup")`, a class test [I: whether it follows FGD bases]. Selection does
  not matter. Children are hidden with the parent.
- `CMapNavData::vf107` 0x180b29f80: `mask & 0x100` → hidden. A nav data node whose parent is not its
  world is hidden as well; the decompile of that branch is garbled [I].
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

It then draws the areas translucent in layer 0x13 (unless the convar DAT_182504661 is set), and the edge
sets in the colour from settings index DAT_1824c95dc, width 1. Debug modes 1 and 2 (DAT_182504664)
draw the generation stages.

FUN_180b2c180 fans each area polygon from its first corner, as triangles (first, k-1, k). One vertex
colour per area, alpha 100:

| area attribute word (+0x40, 64-bit, FUN_18122cb80) | state +0x48 & 0x2000 clear | state & 0x2000 set |
|---|---|---|
| neither bit | (40,80,240) | (20,80,140) |
| 0x10000 | (255,255,0) | (120,120,0) |
| 0x40000 (no 0x10000) | (255,0,0) | (120,0,0) |

FUN_18122cb80 returns area+0x40 (u64); FUN_18122c020(mesh, area, mask) tests area+0x48 (u32) [D].
The 64-bit word matches the file's attribute flags, which VRF reads as `AttributeFlags` [I]. thumbsrv
splits it into `flags` / `flagsHi` so JSON keeps every bit. The +0x48 word is not in the .nav file
(runtime state [I]), so loaded meshes draw the left column. The area count (FUN_18122ccc0) is the whole
list of the loaded CNavMesh; whether that list holds one hull or all of them was not read, so the
browser draws hull 0.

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

So Hammer shows the nav from the map's own compiled .vpk, as the browser does. Base CS2 ships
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
- `features/nav/nav-mesh.ts` and `components/NavMeshNode.tsx` draw the areas of hull 0 and their outlines
  for a CMapNavData node.
- The data comes from thumbsrv `GET /nav?map=<name>` (`tools/thumbsrv/NavData.cs`, read with VRF's
  `NavMeshFile`; the vite proxy is `^/nav`). The map name is the active session's file name.
  `--nav de_dust2` returns 2 242 areas.

**Not settled:** whether CNavMesh's area list holds one hull; what the edge sets beyond the polygon
outlines look like (FUN_180b2db90 and FUN_180b2c820 were not read); the exact settings index of the edge
colour.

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
- the handle: FUN_180bcdeb0(node, 8, 4), outlined white in layer 0x1f, as a pick target. FUN_180bcdeb0
  builds a quad from start + dir*inset to end - dir*inset. Each end is widened by width/2 along its left
  axis: the node's angles for the start, angles + locatorangles for the end, the end's flipped to agree;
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
  any `detail_prop*` file [F]. With no types, there is nothing to generate [I: the manager needs a type
  per prop].
- Terrain grass needs CMapTerrain / CMapTerrainGrass / CMapGrassTile elements. None of the 391 corpus
  .vmap files under content/csgo has a Terrain, Grass or Detail element [F]. CS2 Hammer has no tool that
  makes them (Source 1 detail foliage imports to CMapTerrain only through the S1 importer, 0x181536640).

So the toggle has no visible effect on CS2 content, and the browser's state, prompt and saved key are
exact parity.

## 4. LPV sample grid: not portable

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

Feasibility for base CS2 content [F]:
- Exactly one shipped vmap has a compiled counterpart:
  `content/csgo/maps/editor/toolscene_lighting_de_dust_day.vmap` <-> `game/csgo/maps/editor/toolscene_lighting_de_dust_day.vpk`.
  That vpk holds `lightmaps/env_light_probe_volume_atlas.vtex_c` (plus `_dlshd`) and the compiled
  entities. The zoo and template maps ship no compiled map, and the game maps (de_*) ship no vmap.
- VRF reads the atlas texture (vtex_c) and the entity lump, so thumbsrv could serve them.

Not ported, because:
- (a) the spheres' shading samples the atlas the way CLightBinnerGPU and lpv_debug_grid.vmat do. That
  needs the probe encoding in the atlas and the sphere shader, neither of which was reversed;
- (b) the per-volume atlas placement and sample counts come from compiled keys the vmap does not have;
- (c) it would serve a single base map.

The toggle stays state and prompt only. (env_combined_light_probe_volume appears 13 times in the corpus.)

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
| LMouse / LMouseAdd / LMouseRemove | 0x1803b29a0 → 0x1803b1340 | nothing while the material is invalid (+0x23d); mode 0 Create: a new CMapStaticOverlay (0x1809020a0) copied from the brush node (vf 0x3d8), added where new nodes go (0x1808794d0), undo "Static Overlay Added"; mode 1 Delete: the overlay under the cursor (0x1803afcb0) deleted (0x18088efb0); mode 2 Localize: that overlay becomes the target (+0x180), the brush takes its frame (0x180bfb8e0) |
| CreateMode / DeleteMode / LocalizeMode | 0x1803b10a0 | mode +0x240; leaving Localize clears the selection; the mode buttons checked; entering Create re-poses the brush |
| BrushScaleUp/Dn | 0x1803b0400 | halfW (+0x150) ± 0.1·s, s = the middle of the brush node's three scales; rounded to 0.001 (0x1815a1880) |
| BrushRotCW/CCW | 0x1803b0530 | rotation (+0x148) ± 5° |
| BrushDepthUp/Dn | 0x1803b05a0 | depth (+0x160) ± 0.05·s, rounded |
| BrushAspectUp/Dn | 0x1803b06d0 | aspect multiplier (+0x15c) ± 0.05, or the scale (+0x158) when the aspect lock (+0x23e) is on; rounded |
| PosOffsetUp/Dn | 0x1803b07b0 | offset along the tangent (+0x14c) ± 0.1·s |
| ResetTransforms | 0x1803b08d0 | rotation 0, offset 0, scale / aspect / depth 1, then 0x1803b2d70 |
| ToggleAspect | 0x1803b0c60 | +0x23e flips (button checked) |
| Increment/DecrementRenderOrder | 0x1803b0db0 | Create: the brush's render order ±1 (not below 0); Localize: each selected overlay's, undo "Increment Render Order"; Delete: nothing |
| ApplyTool / ApplyAndCloseTool | 0x1803b0bc0 / 0x1803b0be0 | in Create, the click action; Close then drops the tool |
| CycleHotspotUp/Dn | 0x1803b0950 | the next / previous hotspot rect of the material under the cursor (only when the face uses hotspot mapping, +0x6c0 == 4) |

Brush from the active material (0x1803b2d70) [D]: must be an overlay material ("Active Material must be of
type overlay!!!", status 4); World Mapping Width / Height ("Active Material does not have user-set World
Mapping Width!!!" / "... Height!!!", status 3); w = clamp(width, 8, 512), h = height (32 when unset); halfW =
w / 2, aspect = w / h; with a hotspot rect, w and h scale by its extent.

Pose (0x1803b3730) [D]: X0 = the world axis of the hit normal's smallest component ((1,0,0) when parallel);
T = normalize(N × X0) turned by the rotation about N; frame (T, N × T, N); origin = hit + offset·T; sizes
(halfW·scale, halfW / aspect · aspectMul, depth).

**Port** (`web/src/features/static-overlays/overlay-brush.ts`, `overlay-tool.ts`, `overlay-tool-commands.ts`,
`overlay-template.ts`, `components/OverlayBrushPreview.tsx`; hover hook in `viewport/components/Viewport.tsx`
[shared]; test `overlay-brush.test.ts`): the brush quad previews on the surface under the cursor (3D views),
a click creates a CMapStaticOverlay (quad source polygon, UVs 0..1, the material, projectionFar = depth, the
brush's render order) with Hammer's class attribute set and order (taken from base CS2 cache_zoo overlays
[I for the values]), Delete and Localize act on the overlay under the cursor, every brush command and
render order are ported. Saving: `writeOverlayProjection` (lib/vmap/static-overlay.ts, called from save.ts)
writes edited projection scalars of existing overlays back (unchanged values untouched).

Hotspot cycling [ported] (the face tool's hotspot apply, Alt+H, is docs/re/HOTSPOT.md; its .rect parser `lib/hotspot/hotspot-file.ts` keeps the inset / rotation / tiling fields this overlay path ignores): a material's SubrectDefinition names its hotspot file (materials/rect/*.rect, KV3
`RectangleSets[].rectangles[] { min, max }`, units of 32768 = the whole texture). The files are content-only
(not in the VPKs), so `/api/content` serves `materials/**/*.rect` read-only (writes stay .vmap-only). The
index steps ±1 with wrap; the brush quad takes the rect's UVs and its size from the rect's extent of the World
Mapping size (`hotspots.ts`, `withHotspot`; test in `overlay-brush.test.ts`).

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
for new overlays; in Localize the target overlay's, undo "Static Overlay Changed"; Localize loads the target's
values first, as the brush copy vf 0x3d8 does); `writeOverlayProjection` writes tint, renderAmt and the struct
members back. [I: Shading Roughness / Metalness write members absent from shipped structs, kept as panel state;
Invert Aspect is taken as the aspect lock (+0x23e); Height Blend not bound.]

Not ported: the brush preview as a projected overlay (the
browser previews the quad itself), Localize's re-pose of the target from the brush is applied from the
brush's current surface pose [I].

### 6.1 Where the adjustment values go (partly traced)

The struct is CMapDocMaterialAdjustStruct (embedded property group registered at 0x180903000, "ColorBrightness"
... "RoughnessMetalnessOverride"). csgo_static_overlay's per-instance data (g_instanceBuffer: tint RGBA8 `_m0`,
transform index `_m1`, flags `_m5`, alpha `_m7`) carries no adjustment values, and the shader's material
variables are the artist ones (g_fTextureColorBrightness / Contrast, g_fTextureRoughnessBrightness / Contrast,
g_fTextureNormalContrast … default 1). [I: the editor likely applies the struct as a per-overlay material
override of those (0.5 ↔ 1); not traced.] The browser draws overlays with plain textured batches, not the CS2
overlay program, so the values are edited and saved but do not change the picture: this needs the CS2 program
path for map geometry (the same foundation as the Tools Visualization modes).
