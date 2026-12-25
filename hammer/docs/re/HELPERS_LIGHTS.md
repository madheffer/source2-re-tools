# Entity helpers, map lights, Force all lights on, Light Overlap

hammer.dll build **20261112** (Ghidra/ReVa, and the archived binary `tools/re/binaries/hammer_20261112.dll` for
vtable scans). [D] = read in the decompile or the binary, [I] = inferred. Continues TOOLBAR.md Appendix B §4 and
Appendix D §1 / §6.

Browser code: `web/src/features/helpers/` and `web/src/features/map-lights/` (new), wired into
`features/viewport/components/Scene.tsx` (EntityHelpers, LightOverlap) and `Viewport.tsx` (MapLights) with small edits.

---

## 1. Which helpers the View toggles hide [D]

`CBaseHelper::vf43` 0x180820c00 (unchanged from TOOLBAR.md B §4): vf45 true → hidden while Show helpers is off;
vf46 true → hidden while Show editor only objects is off (ShowGameObjectsOnly) unless the entity is selected;
`helper+0x9d` hides both.

**Complete table.** Every `C*Helper` RTTI class was scanned in the binary (script
`scratchpad/hl/helpers_vt.py`: COL → vtable, slots 0x158 / 0x168 / 0x170 / 0x178 / 0x180, function bytes
`b0 01 c3` = return true, `32 c0 c3` = return false). 108 vtables. Classes with at least one `true`:

| class | vf45 (Show helpers) | vf46 (editor-only) | vf47 / vf48 |
|---|---|---|---|
| CAccompanyHelper, CAnglesHelper, CAnglesLocalHelper, CCameraPathHelper, CConveyorHelper, CHLXBaseProjectileEmitterHelper, CHLXCoverPreviewHelper, CLavaStreamHelper, CLineHelper, CPathVehicleHelper, CProjectileBarrageHelper, CProjectileEmitterHelper, CPulseHelper, CRangerTrapCableHelper | T | T | (CLineHelper vf47 0x1807df7f0, CPulseHelper 0x1801a19f0, CHLXCoverPreview 0x1800f00f0, CRangerTrapCable 0x1802b3c50) |
| CAxisHelper, CCameraPathNodeHelper, CCapsuleHelper, CDoorHelper, CFrustumHelper, CFrustumHelperBase, CLeanSphereHelper, CLightConeHelper, CLightOrthoHelper, CPointDeformerHelper, CPointHelper, CProxySelectionHelper, CSavedCameraFrustumHelper, CSmartPropConfigurationHelper, CSphereHelper, CTextHelper, CTileHeightHelper, CTileShapeHelper, CTileToggleHelper, CVDataSphereHelper, CWaterPlaneHelper, CWaterfallHelper | T | F | frustum / tile / proxy / smart-prop: vf47 T |
| CAlignedBoxHelper, CAreaFootprintHelper, CAxisRotatorHelper, CEditBoxHelper, CErrorIndicatorHelper, CIconHelper, COrientedWidthHeightHelper, CRectangleHelper, CSweptPlayerHullHelper | F | T | CAxisRotator vf47/48 T; CEditBox vf48 0x180100c60 |
| CModelHelper, CEditorModelPreviewHelper, CGameItemModelHelper, CGameUnitModelHelper, CNavLinkAnimPreviewHelper, CDotaObstructionHelper | F | **0x180107080 = `return byte this+0xb0`** | |
| CVDataModelHelper | F | 0x1803ccbc0 = `return byte this+0x898` | the factory 0x1803ccf50 sets it from the `editor_model` arg (0 from the ctor 0x1803cd1d0); no class of CS2's FGD has this helper |

Everything else (all light helpers, bake helpers, cubemaps, fog, overlay, particles, skybox …) is F / F.
Own vf43 overrides (base called first, then extra): CLineHelper 0x1807dfc20 (`&& targetCount(+0x1e0) != 0`),
CCameraPathNodeHelper 0x1800e5c30, CEnvParticleGlow / CParticle / CParticleRope 0x1807f5b60, CErrorIndicator
0x1801133e0, CPathPositionHelper 0x18019aa90, the gizmo helpers (not FGD helpers).

Factory → class (from factory bodies and vtable neighbours): `box_oriented` and the other box_* names
(0x180100c70) → CEditBoxHelper; `wirebox` (0x1807d1af0) → CAlignedBoxHelper; `point` / `vecline` /
`vecline_local` → CPointHelper; `line` / `selected_line` / `nodelink` → CLineHelper; `sphere` → CSphereHelper.

**Ported:** `features/helpers/helper-classes.ts` (`HELPER_CLASS`, the flag table, `helperVisible`,
`extrasVisible`).

**vf47 / vf48 [D]** (missed in the first pass, the cause of an always-drawn point_camera frustum): CBaseHelper::vf43
continues, while the entity is visible (+0x370): `vf47() && entity+0x1f0 == 0` (not selected, 0x180865560) →
hidden; `vf48() && entity+0x380 == 0` (0x180864bf0; +0x380 = 1 while the node is selected with the Selection tool in an object mode, vf199, port `helpers/highlight-enabled.ts`) → hidden. vf47 is true for
CFrustumHelper / CFrustumHelperBase / CSavedCameraFrustumHelper, CBaseTileHelper, CAxisRotatorHelper,
CCameraPathNodeHelper, CProxySelectionHelper, CSmartPropConfigurationHelper, CTileHeightHelper,
CTileToggleHelper; CLineHelper's vf47 (0x1807df7f0) returns its selected_line flag; vf48 is true for
CAxisRotatorHelper and CSmartPropConfigurationHelper. So **frustums draw only while their entity is selected**
(then in every view, 2D included: CFrustumHelperBase::vf2 has no pass test). Port: `helper-classes.ts`
(`onlyWhenSelected`, `helperVisible`); test with the sample map's point_camera (FOV 90, ZNear 4, ZFar 10000,
rendercolor 128 128 128 from the FGD defaults).

**helper+0x9d [D].** Written only by 0x180820240 (a CBaseHelper vfunc that attaches the helper to a world):
`+0x9d = (world+0x67c >> 3) & 1`, the world flag that also hides editor helpers and editor-only nodes in
CMapNode::vf107 (filter bit 0x2, TOOLBAR.md B §2.1). The browser has no such world, so it is always 0.

**CModelHelper +0xb0 [D].** Written by the model factory 0x1807e46e0 at 0x1807e4ca4: `esi =
V_stricmp_fast(name, "editormodel")` (kept in [rbp+0x77]); `+0xb0 = esi == 0 ? 1 : KV3 bool "editorobject"
(default 0)`. So every `editormodel` helper (and a model helper with `editorobject`) is hidden with Show
editor only objects off unless the entity is selected. Port: `helpers/model-visibility.ts`; the Scene leaves
such entities out of the view (the browser draws the model as the node itself).

## 2. What each helper draws (vf2, pass `ctx+0x40 == 5`) [D unless marked]

Shared: `FUN_18081fd60(helper)` = the entity; `FUN_18081fe90(helper)` = the entity's selection state
(`FUN_180865560`); `FUN_180820170` = selected and the only selected object.

### 2.1 CIconHelper (iconsprite)
- Factory 0x1807d7320: material = KV3 `image`, else the first positional arg; KV3 `tintKey` stored at +0xb8;
  tint +0xc0 = 0xffffffff; flags +0xc4 = 0, +0xc5 = 1.
- vf15 0x1807d7a30: when the tintKey keyvalue changes, +0xc0 = that colour with its HSV value raised to ≥ 0.3.
- SetMaterialByName 0x1807d7e40: +0xb4 = the material's float 0x48a19b9 (sprite scale), ≤ 0 → 1.
- vf2 0x1807d7c40: selected (and +0xc5) → first the selection sprite (material DAT_1824c58a0); then the icon at
  the entity origin with colour +0xc0 (with +0xc4 == 0 the entity's render colour is set on the context first).
- **Size [D].** FUN_181418df0 emits one vertex (position, colour); the sprite material does the rest: every
  editor icon is `tools_sprite.vfx` with `F_WORLD_SPACE_SIZE 1` and `g_flUniformPointSize` (light_omni 12,
  env_soundscape / ambient_generic 16, light_environment 22). SetMaterialByName's float 0x48a19b9 (+0xb4) is
  that value.
- **Picking [D] (20261124).** CIconHelper's IHitTestable (sub-object +8, vtable 0x18174ec20) vf0 0x1807d8290: skipped
  unless +0x9c; a ray / sphere test (0x180bfdfd0, radius 2·size) and then 0x1807d74e0, the camera-facing square
  centre ± right·size/2 ± up·size/2 (camera +0x1d8 / +0x1e8, 0.5 at 0x181e51b7c) traced as two triangles
  (0x180c38270); the hit's normal is the camera's back vector. size = helper +0xb4: SetMaterialByName 0x1807d7e40
  reads g_flUniformPointSize (0x48a19b9), else 0, and a size <= 0 becomes 1.0. Port: `spriteRayHit`
  (icon-sprites.ts), IconSprites' raycast (one proxy mesh per sprite carrying the nodeId).
- **Selection sprite [D].** DAT_1824c58a0 is set by the static initialiser 0x180051f20 to
  `materials/editor/iconhelper_border.vmat` (tools_sprite, translucent, point size 18), drawn first, with the
  same tint.
- Port: `helpers/icon-sprites.ts`, `components/IconSprites.tsx`: THREE.Points per material, tinted per point,
  sized from thumbsrv `/material` (`g_flUniformPointSize` world units), the border points under selected icons.
- **Full width, world space, also in 2D [D].** tools_sprite's geometry shader (dumped with VRF from
  shaders_vulkan_dir.vpk; thumbsrv serves only vertex / pixel programs): the vertex program passes
  `g_flUniformPointSize` through; with S_WORLD_SPACE_SIZE 1 (static combo 2) the GS emits the corners at
  `position ± 0.5·size·cross(viewUp, viewForward)` and `± 0.5·size·viewUp`, so the size is the full width in
  world units, independent of the projection: 2D views draw the same world size. (S_WORLD_SPACE_SIZE 0 would size
  in pixels: `±viewportScale·size·w`.)

### 2.2 CSphereHelper (sphere)
- Factory 0x1807f79a0: selected colour +0xb8 = 0xff00ffff, unselected +0xbc = 0xff808080, then 0x1807f7a90:
  KV3 `radius` (default "radius"), `edge_fade`, `color`, `unselectedColor`, `singleSelect` (+0xc0),
  `alwaysRender` (+0xc1); positional: arg 0 = radius key ("radius"), args 1-3 = colour.
- vf15 0x1807f7e40 reads the radius keyvalue (+0xb0), the edge-fade value (+0xb4) and an optional centre (+0xd0).
- vf2 0x1807f80c0: draws only when radius > 0 and (alwaysRender or (selected and (!singleSelect or sole
  selection))); colour selected / unselected; `FUN_18141c210(ctx, centre, r, 12, 12)`; with edge_fade a second
  sphere of radius max(0, r − fade) at half alpha.
- 2026-12-05 [D]: the KV3 defaults are `color` 0xffffffff, `unselectedColor` 0xff808080; positional args 1-3 are
  each 255 when missing, then by name `singleSelect`, `alwaysRender` and `originKey` (its value two args on → the
  centre key +0xc8; KV3 has no centre key). `edge_fade` exists only in KV3. singleSelect: FUN_180820170 = the
  document's current-mode set (FUN_18089dc40) holds one item and it is this entity. Pass 5 only; picking draws
  vf 0x238. The fade sphere's colour is the **selected** colour's RGB with half its alpha
  (`CONCAT13(+0xbb >> 1, +0xb8)`), also when unselected (alwaysRender). In CS2's FGD only
  `grass_exclusion_radius … singleSelect` uses a flag.
- Port: `helper-shapes.ts sphere` (`sole` from `helper-set.ts`, cached per entry). The helper line batch carries
  an alpha per vertex (LineWriter `alpha`, RGBA colour attribute, blended LineBasicMaterial), so the fade sphere is
  drawn at alpha 0x7f. originKey [D]: the key name is the arg two past it (`[args + i·8 + 0x10]`, scan resumes at
  i + 3) → +0xc8; vf15 parses that keyvalue raw (FUN_18084f2f0 → V_StringToVector) into the centre +0xd0, which vf2
  uses for both spheres unless it is still FLT_MAX (then the origin). FUN_180820170's set is the object selection.
  Checked in headless Edge with test classes patched into the FGD store: unselected alwaysRender outer sphere
  (0,0,255,255) ×552, fade sphere (255,0,0,127) ×552; originKey sphere at the keyvalue's point, none at the origin.
- 2D views and radius drag [D 2026-12-05] (ENTITIES.md §10.4): vf2 hands a 2D view to vf71 0x1807f8290: a
  32-segment circle in the view plane at the origin, fade circle (fade > 0) in the same colour, and when selected
  four white 4.0 points at ∓right·r, ±up·r. Hit test 0x1807f86b0 (6 px top, 4 px others) and CSphereManipulator
  ("Modify Radius", grid-snapped cursor distance, rintf, `%g`). Port: `sphere-helper.ts`, `helper-shapes.ts
  sphere` (HelperView.plane), `components/SphereRadiusHandles.tsx`. Checked in headless Edge on our own dev server:
  the Top view draws 64 vertices (32 segments) of the grass_exclusion circle while the 3D view keeps its 552;
  4 handle points at ±160; hovering the right handle gives `ew-resize`; dragging it 40 px (2 units/px) out wrote
  256 (240 snapped to the 64 grid) with undo "Modify Radius".

### 2.3 CAnglesHelper (drawangles, drawangles_local) — vf2 0x1807f9840
Forward axis of the entity angles, or of the `angles_key` keyvalue (rotated by the entity for _local). Line
origin → origin + 32·fwd; selected: a cone 32 → 48, radius 4 (0x40800000), 16 sides; +0xbd adds red / green /
blue 16-unit axes. Colour: helper +0xb8 if +0xbe, else **the colour table's +0x70** (see §2.7).

### 2.4 CLineHelper (line, selected_line, nodelink)
- Factory 0x1807ded90: args r, g, b (+0x250..0x252), arg 3 → +0xf0 (key on the targets), arg 4 → +0xa0 (this
  entity's value key), optional args 5/6 → +0x190/+0x140 (the source pair); `selected_line` sets +0x254.
- vf2 0x1807df800 (any pass but 4): selected_line draws only while the entity is selected. Colour: the entity's
  colour (`FUN_1808655a0`); selected: 0xff2db7ff, or with one target **the colour table's +0x2c** (the
  selection colour 0xff00ffff, §2.7); selected_line outside picking: the arg colour. One line per
  (source, target) pair, target origin → source origin, only for visible nodes (+0x370).
- Port: `helper-shapes.ts line` (rebuilt each document change, an index per key in `helper-set.ts`).

### 2.5 Others
- CPointHelper (point / vecline / vecline_local) vf2 0x18019e360: a 10-unit point (0x41200000) at the keyvalue
  position, alpha 0x80 unselected / 0xff selected; colour the table's +0x2c (DAT_1824c95bc) when +0xc4 == 0, the
  table's +0x34 (DAT_1824c95c4, selection-add green 0xff40ff40) when +0xc4 && !+0xc0, else the helper's +0xfc;
  selected: a line from the entity to it. Port: a 10-unit cross, yellow (half intensity unselected).
  **Corrected 2026-12-05 [D]:** the condition is `+0xc4 == 0 → +0x2c; else +0xc0 == 0 → +0x34; else +0xfc`, where
  +0xc4 is the active handle (CBasePointGizmoHelper, set by FUN_1800c5370 when the point is picked for dragging;
  −1 from the ctor) and +0xc0 the other handle state (−1 from the ctor). So the marker is normally the FGD colour
  +0xfc (factory 0x18019dba0: args 1-3 when there are four or more args, else 0xffffffff). The line (FUN_181415d50,
  depth modes 3 and 10 width 2 when selected, mode 6 otherwise) is drawn **in every state** and for `point` too
  (vf2 never reads +0xe8, the vecline flag), in +0xfc with the same alpha. Visibility FUN_18019e240: selected or
  draw_unselected; `hideifzero` hides only a `vecline_local` (+0xf9) point at 0 0 0; requires_breakable_model
  needs the model helper's model to have `break_list`. Port: `helper-shapes.ts point` (FGD colour, line always,
  the visibility rules, alpha 0x80 / 0xff in the RGBA line batch; requires_breakable_model through the model
  store's thumbsrv `breakList`, `EntityHelpers.tsx` rebuilding when such a model's state changes). Point handle
  [D 2026-12-05] (ENTITIES.md §10.3): +0xc0 = the hovered handle (CPointManipulator vf13), +0xc4 = the active one
  (SelectPoint, LMouse → FUN_1800c5370, gizmo on the point, world axes); the gizmo writes the key ("Transform
  point", vf73, "%g %g %g", entity space for vecline_local). Port: `point-handle.ts`, `point-handle-store.ts`,
  `components/PointHandles.tsx` (hover / SelectPoint in every view, the TranslateGizmo in the active one; the
  marker colour states in `helper-shapes.ts point`, the cache keyed on them in `helper-set.ts`). Checked in headless
  Edge: snd_opvar_set_point's marker (200,255,200) turns (64,255,64) on hover and (255,255,0) after a click, a
  gizmo appears at the point, dragging its X axis wrote `181 0 120` (world x snapped to −64) with undo "Transform
  point", deselecting clears the handle. Checked in headless Edge on our own dev server: grass_exclusion
  sphere 552 vertices as sole selection, 0 with a second object; snd_opvar_set_point line (200,255,200,255) only
  when selected; path_corner zero `arrival_direction_vector` hidden; prop_physics burstlocation hidden until the
  model reports a break_list.
- **CTextHelper** factory 0x1802c3ef0 [D 2026-12-05]: passes `text_local` as +0xf9 to the CPointHelper ctor, so
  FUN_18019e240's `hideifzero` hides only a text_local label at 0 0 0; every flag is a scan of the whole arg list.
  Port: `text-labels.ts`.
- **CSweptPlayerHullHelper** (a CBasePointGizmoHelper) [D 2026-12-24, was "box"]: vf2 0x1802c0ec0, pass 5, draws no 32 × 32 × 72 box
  (that is only its bounds, vf61 0x1802c09c0, at both ends, nothing local): at the origin and at `point1` (through vf 0xa0) a
  capped 16-sided cylinder 0x181414700, radius 22.627199, height 72, 0xffff00ff shaded, in the base render mode and under the
  entity's pick target; an unpicked line between them (200, 180, 0), selected (255, 0, 0); selected, `point1`'s handle:
  marker 0x181415920(6, shape 2, white / hovered SelectionAdd, b 0,1,0). vf72 0x1802c0ca0, vf73 0x1802c0dc0 writes `point1`.
  vf60 0x1802c1330: the cordon test on +0x134. Port: `swept-hull-helper.ts`, `components/SolidHelpers.tsx`, `point-handle.ts`.
- CEditBoxHelper (box_*): §2.9.
- **CFrustumHelper** (frustum / wirefrustum; factory 0x1807d5de0, vf15 0x1807d64e0, CFrustumHelperBase::vf2
  0x1807d66e0) [D]: keyvalue names from the args (defaults `_fov`, `_NearPlane`, `_FarPlane`, `_color`, arg 5
  `aspectRatio`), values 90 / 10 / 10000 / 0x80808080 / 1; a `VerticalFOV` first arg converts by the aspect.
  Fields (vf15 / getters 0x1800e4c00..50 in CFrustumHelper's vtable 0x18174e468, slots 70–75): +0x110 fov (vf
  0x230), +0x114 near (0x238), +0x118 far (0x240), +0x11c aspect (0x248), +0x108 colour (0x250), +0x10c wire (0x258).
  Drawn unless the view's camera is this helper, under render layer 7 (SetRenderLayer 0x1812194d0 → ctx+0xa0) and
  **render mode 0x13** (PushRenderMode, not a layer): near quad (n0, n1, n2, n3), far quad (f3, f2, f1, f0), sides
  (nᵢ, fᵢ, fᵢ₊₁, nᵢ₊₁), each by FUN_1807d6100: the helper colour with alpha `(int)(a·0.5 + 0.5)`, a polygon fill
  (FUN_1814175c0: triangles (0,1,2), (0,2,3), single-sided) and the outline in render mode 3 (white; for
  `wirefrustum` the outline only, in the colour). Then a white line from the origin to **(far, 0, 0)** (vf 0x240,
  not the near plane).
  - **FUN_1807d5cb0 corners [D 2026-12-10], port changed to match**: half = fov·0.5 clamped to [0.01, 89] (below 0.01
    or NaN → 0.01), t = tan(half·0.017453292); for d = near and far: (d, −t·d, −t·d/aspect), (d, −t·d, t·d/aspect),
    (d, t·d, t·d/aspect), (d, t·d, −t·d/aspect) (x forward, y left, z up). So the fov is horizontal (across y) and the
    vertical half-size is that / aspect, as the port had; the port's corner order was the reverse orientation, the
    half fov unclamped, the alpha rounding missing and the origin line went to the near plane.
  - Culling [D]: mode 0x13's flags are 0x02 (no D_NO_CULLING, bit 8), so back faces are culled; with this order every
    face winds outward (near normal −x, far +x, sides outward), so only the faces towards the camera show. The port
    drew both sides (two layers of alpha where Hammer has one).
  - Port: `helper-shapes-extra.ts` `frustumCorners`, `frustum` (fills through `LineWriter.quadFront`, drawn by
    EntityHelpers' FrontSide fill mesh; front = counter-clockwise from the viewer as ASSET_SPRAY.md's disc winding).
    An aspect of 0 stays 1 in the port (Hammer divides by it).
- **CCapsuleHelper** (vf15 0x1807d5750, vf2 0x1807d5820) [D]: only while selected; `capsule_radius`,
  `capsule_height`; capsule from the origin to (height, 0, 0) in the entity frame, 8 sides, colour (0,255,255).
- **CRectangleHelper** (factory 0x1802b5fa0, vf15 0x1802b7270, vf2 0x1802b6ad0) [D]: KV3 widthKey ("width"),
  heightKey ("height"), plane "xy" / "xz" / "yz" (axis tables 0x181e2e378 / 0x181e2e350); a full width x height
  rectangle centred on the entity (the box ±(w/2·W + h/2·H), drawn as a flat box). Colour: the node's render colour
  FUN_1808655a0 (selected → SelectionWireframe (80,200,255); else (220,220,220) or the group colour), alpha 0xff.
  **0x13 / 0x14 are render modes, not layers [D 2026-12-10]**: vf2 calls PushRenderMode 0x18141e850, whose table
  0x181a3e230 (`{mode, flags}`, read from the binary) gives 3 = 0x01, 5 = 0x21, 7 = 0x13, 0x13 = **0x02**, 0x14 =
  **0x12**, 0x1f = 0x10 (flags: 1 wire material, 2 translucent, 0x10 D_NO_ZTEST, 0x20 D_DEPTH_BIAS, 8 D_NO_CULLING;
  BLOCK_TOOL.md §5.1). The layer (ctx+0xa0) only picks the ToolsRenderLayer hash in 0x18141cf60.
  - Unselected (FUN_18081fe90 == 0): with Show helpers (FUN_180847a60) the wire box (FUN_181412b60) in mode 3
    (depth tested).
  - Selected: the pick box in mode 0x1f (pick pass only), then the faces (FUN_181418eb0, flat box: one of its two
    coincident faces survives culling) in **mode 0x14 at alpha 8: no depth test** and in **mode 0x13 at alpha 0x20:
    depth tested, no bias**; the outline in mode 5 (2 px, alpha 0xff, depth tested with bias) and mode 7 (alpha
    0x40, no depth test). Then, when +0xc4, the edge handles (FUN_1802b6240,
    0xff00ffff for the active one, else table 0x181e2e0d0). Never drawn [D 2026-12-24]: the class's code (0x1802b6000..0x1802b8a00)
    writes +0xc4 once, the factory's `mov word ptr [rbx+0xc4], di` 0x1802b6055 (0), and no class of CS2's FGD has the helper.
  - Port changed to match: unselected `helper-shapes-extra.ts rectangle` (render colour, was the entity colour);
    selected `components/RectangleBody.tsx` (the four passes with EditBoxBody's materials and order: layers 4, 6,
    9), mounted by `components/SelectedHelperBodies.tsx`. Before, both fills were depth tested in the shared fill
    mesh and the outline was a 1 px depth-tested line in the entity colour.
- **CArcRangeHelper** (factory 0x18009fa50, KV3 FUN_18009fc10, vf15 0x1800a0a30, vf2 0x18009fe60) [D 2026-12-10]:
  - KV3: is_enabled_key ("is_enabled"), axis_key ("axis"), min_angle_key ("min_angle"), max_angle_key
    ("max_angle"), fov_key ("fov") by GetString 0x1813efa40 (a non-string value gives the default, so base.fgd's
    `is_enabled_key = true` keeps "is_enabled"); is_local_axis +0xc9 (1), align_pie_to_local_forward +0xcb (0),
    align_pie_to_local_up +0xcc (0), draw_triangle +0xcd (1) by GetBool 0x1813ef2a0; radius +0xf4 (20) by GetFloat
    0x1813ef6d0 (strings through V_StringToFloat32). Factory defaults: enabled +0xc8 = 1, A = (0,0,0), B = (0,0,1).
  - vf15 (per keyvalue): the enabled key by V_StringToBool (default: current), min / max / fov by V_StringToFloat32;
    a fov ≠ 0 sets min / max (fov ≥ 0: ∓fov/2; else 180 + fov/2, 180 − fov/2) on every keyvalue, so it wins; fov 0
    leaves the min / max keys. The axis key: is_local_axis → sscanf "%f %f %f, %f %f %f" into A, B; else
    V_StringToVector into A (a world point).
  - vf2: returns unless enabled, pass 5, Show helpers, (not Show game objects only, or selected), fov ≠ 360 and
    max ≥ min. Under the entity matrix (FUN_18141e840). Centre / axis d: is_local_axis → A, normalize(B − A); else
    0, normalize(Rᵀ(A − origin)). Pie axes (u, v), point(θ) = c + (u cos θ + v sin θ)·r:
    align_pie_to_local_forward: e = (1,0,0) (or (0,0,1) when d.x > 0.99), u = normalize(e − (e·d)d), v = d × u;
    else align_pie_to_local_up: u = (0,0,1), v = (0,−1,0), d := (1,0,0); else p = FUN_180bfcec0(d) (p₀ = normalize(
    (1 − d.z)·d.y² + d.z, 0, −d.x), p = normalize(p₀ − (p₀·d)d)), u = p × d, v = p.
  - Arcs (FUN_181416480(ctx, c, u, v, r, **64**, a0, a1, colour, lines, faces)): **64 steps** across the span
    (step (a1 − a0)/64 in degrees · 0.017453292, not 10° steps); lines: the segments, then centre → first and
    centre → last; else a fan (c, prev, next), faces 1 = both windings (under culling: one face from either side).
  - **Colours are fixed, not the entity's**: unselected, mode 0x13 (translucent, depth tested), the pie min..max at
    **half the radius**, filled, 0x10ffffff = (255,255,255,16). Selected: mode 4 (opaque wire, no depth test) at
    width 2.0: the arc max(0, min)..max(0, max) in 0x2080ffff (255,255,128), a line c → c + u·1.2r and the arc
    min(min, 0)..min(max, 0) in 0x2080c8ff (255,200,128), each with its radii; then mode 0x14 (translucent, no depth
    test): the same two pies filled at alpha 0x20, and with draw_triangle the triangle (c + d·r/2, c + u·r,
    c − d·r/2) in 0x40c8c840 (64,200,200,64) (FUN_18141b2f0 mode 1, both sides). The port draws the mode-4 lines
    opaque: mode 4 has no translucent bit, so the colour's 0x20 alpha does not blend [D 2026-12-11: csgo_tools_wireframe
    has no alpha test: its pixel program (ShaderDump, the only static/dynamic combo s0_d0) writes g_flOverrideColor
    when .w >= 0, else the vertex colour, with no discard; with BlendEnable 0 in every dynamic state (§7) the alpha
    has no effect. Port already matched (opaque RGB `Line`s); test `arc-range-helper.test.ts`].
  - Port changed to match: `arc-range-helper.ts` (keys, frame, 64-step arcs; unselected fill into the helper batch),
    `components/ArcRangeBody.tsx` (selected: 2 px no-depth-test lines, no-depth-test fills). Before: lines only, 10°
    steps, the entity / selection colour, a plane from the entity's forward axis, the KV3 booleans never read
    (compared as strings), no default key names, and draw_triangle drew the two radii.
- **CTextHelper** (text / text_local; factory 0x1802c3ef0, vf2 0x1802c4320, visibility FUN_18019e240) [D]: args
  key, label, r, g, b, flags (hideifzero, draw_unselected, requires_breakable_model); white screen text at the
  point; visible when selected or draw_unselected; hideifzero hides a zero point; requires_breakable_model needs
  a `break_list` in the model's keyvalues: FUN_18019e240 walks the entity's helpers (+0x180/+0x188), takes the
  first CModelHelper, its model (FUN_1807e89f0) and `FUN_1810aa0c0(model, "break_list") != 0`; no model: hidden.
  Port: `text-labels.ts`, `components/TextLabels.tsx` (drei Html labels); thumbsrv `/model` now returns
  `breakList` (`ModelKeyValues.HasMember`: the parsed `m_modelInfo.m_keyValueText`, model +0x60, has a top-level
  member "break_list", its name matched with A-Z folded: FUN_1810aa0c0 → 0x18009d960, 0x1813ed540; built and
  compiled, takes effect when thumbsrv is next rebuilt and restarted; until then the flag is absent and the label
  shows). `lib/vmdl/model-json.ts` carries it.
- **CLightConeHelper** (factory 0x1807d8590, vf15 0x1807d8800, vf2 0x1807d8a50) [D]: only when selected; keys
  innerconeangle (45), outerconeangle, range (+0xac, default -1), attenuation0/1/2, falloff, `color`; fans every 24°
  and 6° rings in render mode 3 (flags 0x01: opaque, so the colour's 0xb4 alpha has no effect), no range test; tanf /
  powf are tier0's CRT routines (crt-tanf.ts / crt-powf.ts). Port: `light-cone-helper.ts`, 1:1 (I_CLOSED_G21_FOG_HELPERS.md
  §5b). No CS2 FGD class uses it. CFrustumHelper's colour key: V_StringToColor (§5a there).
- **COrientedWidthHeightHelper** (orientedwidthheight / orientedwidthheightfixed; factory 0x180192380, vf15
  0x180192b00, vf2 0x1801928f0) [D]: args = the width and height key names (values default 8); a box from
  (0, 0, -0.1) to (width, height, 0) in the entity frame. 2D views: the wire box 0x181412b60 in the render colour. 3D views
  FUN_180820480: its 6 faces in the render colour, mode 0xb (flags 0: opaque, so the colour's `SelectionOverlayAlpha` does not
  show; corrected 2026-12-24), shaded by the face normal (FUN_18141e270), and when selected in the colour table's +0x30
  (0xff2db7ff) with a second pass of face outlines (mode 3); a wireframe view draws the outlines only. It sets no pick
  target. vf61 0x180192670: the box, local as it is. Shading FUN_18141e270 [D]: `dot(n, L)·0.35 + 0.65` with L = the static
  DAT_182215a38 (1, 2, 3), normalised on first use, and n the face normal under the entity matrix. Port:
  `oriented-box-helper.ts`, `components/SolidHelpers.tsx`.
- **cylinder** is not a registered helper [D]: the 110 registrations (ENTITIES.md §2) have no `cylinder`, and the
  only "cylinder" string reference is a mesh-tool vfunc (0x180ff6b50). HelperRegistry_Create warns once ("Can't
  find helper 'cylinder' - fgd error?") and path_track gets no such helper; nothing to port.
- **particle_rope** (factory 0x180198680 → CParticleRopeHelper 0x180198700) [D]: its vf2 is CParticleHelper::vf2
  0x1807f4a40, which only updates the particle system's scene objects (render flags); there are no helper lines.
  The rope effect is the particles agent's.
- **area_footprint** (CAreaFootprintHelper, factory 0x1807f9e50: exactly 6 args or "Invalid helper arguments for
  area_footprint (got %d, expected %d)"; vf15 0x1807fa050; vf2 0x1807fa340 → the footprint drawer 0x1807fa540 and
  a sprite) [D]: no CS2 FGD class uses it (Dota); not ported.
- **Nav-link lines**: `features/nav` now exists (nav meshes) but loads no CMapNavLink nodes; skipped (the nav
  agent's).

### 2.8 Path / connection lines [D]
`CMapPath::vf2` 0x18080e1dc: drawn when the path or any of its nodes is selected, else only when ShowHelpers &&
!ShowGameObjectsOnly (FUN_18081d4f0; with neither, only for KV3 `always_hit_test`). First each node's helper
(FUN_180826d40, corrected 2026-12-24): two point markers 0x181415920 of shape 6 (handle_edged_circle): size (ortho ? 4 : 5)
+ selected, white or the table's +0x2c when the node is selected, flags (front, 0, 1), front = the node selected, or its
path has a selected child (0x1808656c0) or is referred to by a selected node (0x18085d3a0); then size (ortho ? 3 : 4) +
selected, black, flags (0, 0, 0), which 0x181440c40 puts in layer 4, below the white one's 6 or 9. The 5 × 5 sphere of 16 px
is in render mode 0x1f, drawn by the pick pass only: the port drew it in white, and the comparison with a running Hammer
showed it (SMART_PROPS_HAMMER.md §8.4). Then FUN_18081d2d0 draws
FUN_18081d620 for each pair of consecutive nodes, and last → first when the path loops (+0x1864) and the class has
KV3 `supports_loop`. FUN_18081d620: a cubic Bézier of 24 points (FUN_180313770) through node A, A + its out
tangent, B + its in tangent, B (FUN_180824930); colour 0xc0ffffff, or the table's +0x2c at alpha 0.753
(FUN_180847550) when the path or either end is selected. Passes: 4 px black, mode 3 (opaque); 2 px coloured, mode 8
(translucent, depth bias); and when the path or one of its nodes is selected or a selected node refers to it, 2 px coloured at
alpha 0x80, mode 7 (no depth test).
Port: `helpers/path-lines.ts`, `paths/path-nodes.ts` into `paths/path-writer.ts`, drawn by `paths/components/PathShapes.tsx`.
With Show Collision Models on, a path with static_collision > 0 and radius > 0 (vf276 0x1808103a0) draws its collision
tube first (FUN_18081cef0, whether or not its lines are visible): render modes 5 and 0x1a, in a view that draws
wireframe (0x18141e240) mode 3 alone and then none of its lines (0x18080e141). Such a view also leaves out the nodes'
markers of every path (0x180826dba). Port: `collision/path-collision.ts`, `PathCollision.tsx`, `HelperView.collisionWire`.

### 2.7 The helper colours (settled) [D]
DAT_1824c9600 / DAT_1824c95bc / DAT_1824c95c4 are not run-time indices: they are fields of `g_HammerSettings`
(0x1824c9470), +0x190, +0x14c and +0x154, inside the active colour table at settings+0x120, and
`FUN_180847530(settings, out, colour)` only copies the colour with alpha 255. `HammerSettings_SetDefaultColors`
(0x180847d60 in 20261112) fills the table: +0x2c = 0xff00ffff (selection, (255,255,0)), +0x34 = 0xff40ff40
(selection add, (64,255,64)), +0x70 = 0xffffffff with WhiteOnBlack (default) and 0xff000000 without. Ported in
`helper-shapes.ts` (angles white, line single-target yellow, point yellow).

### 2.6 Light helpers' own drawing (vf77 / vf78)
`CBarnLightHelper::vf2` 0x180805960 (shared by the three CS2 lights): pass 1 → vf 0x270, else vf 0x268 (vf77)
with flag 0x200000 set unless the view is in a special state. vf78 is the scene light.

**What vf77 draws [D 2026-12-11]** (was [I]: "what they draw: the port draws the luminaire (omni sphere radius
size_params.x, barn / rect rectangle) and, when selected, the influence volume"; and the gate was written as
`ShowHelpers && !ShowGameObjectsOnly`, *or* selected). vf77 of CBarnLightHelper 0x180805a60, CRectLightHelper
0x180808110 and COmniLightHelper 0x18080ab80 returns unless the entity is a CMapEntity, not held by the undo history
(+0x37a) and **selected** (FUN_18081fe90); the lines then need ShowHelpers (FUN_180847a60) **and** not Show game
objects only (FUN_180847a30). An unselected light draws nothing of its own. Modes (0x181a3e230): 3 opaque wire, 6
translucent wire depth tested, 7 translucent wire without depth test; colour words A B G R.
- Primitives: FUN_1808040a0 superellipse (t += 0.1308997 while t < 2π, point (c.x, c.y + sgn(sin)|sin|^e·sx,
  c.z + sgn(cos)|cos|^e·sy), closed); FUN_180804420 lines between two superellipses (start, step); FUN_18141c250
  sphere band (rows φ0..φ1, slices + 1 columns, meridians and rings of every row but the last; FUN_18141c210 = 0..π);
  FUN_181413be0 ellipse (n segments from c − X); FUN_1814170f0 polyline (open / closed).
- Omni (fields +0x1a4 shape int, +0x1a8 inner, +0x1ac outer from vf15 0x18080a8e0): modes 3 and 7 in 0x20ffffc0 —
  shape 0 / 3 a 12 × 12 sphere of radius size.x; else two 12-point rings (step 0.571199) at y = ±size.y and 12
  lines, shape 2 adds 6 diameters on each ring. Mode 6: outer [1, 180], inner [0, outer]; with the rows (0,0,−1),
  (0,1,0), (1,0,0) pushed, bands of the range sphere (16 slices, max(2, ceilf(angle / 15°)) rows) from π − inner to π
  (0xff0080ff) and π − outer to π − inner (0xffffff00); then FUN_18080a9f0 16 spokes at the inner (0xff0080ff /
  0xff0000ff) and outer (0xffffff00 / 0xffff0000) angle, split at skirt·range.
- Rect (+0x1a4 = the shape key rounded, vf15 0x180808030): modes 3 and 7 the superellipse of size (e = shape 1 ? 1 :
  0) in 0x20ffffc0; mode 7 three lobe sets in the light colour (FUN_1807dca20 / max channel → FUN_180bfda50) at alpha
  0x40 / 0x20 / 0x10: four planes about x at 45° steps (+22.5° for the second set), 128 points (s R, 0, cos t·R·k),
  s = max(0, sin t), k = s^(1/3) (1 for the second set), radius range ((1 − skirt)·range for the third); the second
  set adds each plane's diameter and the 128-point circle in the yz plane; shape 1 adds the bounding rectangle
  (0x1000ffff).
- Barn: modes 3 and 7: without a cookie the soft-edge rectangles (size × desc +0xa0 / +0xa4, 0x20ffff00) near and at
  (range, shear) × (range·size.z + 1) with 4 corner lines (from 45°, step 90°); the same for the size (0x20ffffc0);
  skirt_near (0x184000ff) and skirt (0x180040ff) rectangles with lines every 20°; shape > 0 adds the bounding
  rectangles (mode 7, 0x1000ffff); desc D ≠ 0 the luminaire (mode 7, 0x8000ffff): FUN_1807d9a60 with flags 2 makes
  luminaire_shape 0 a 1; 1 → FUN_180c2db90 (type 2: the 32-segment ellipse at the apex, axes (0, x, 0), (0, 0, y)),
  2 → FUN_180c2dd60 (type 1: the rectangle, 0x2000ffff), else a 6 × 6 sphere of radius 3; x, y from FUN_180c2fa70
  (luminaire_size clamped [1, 90]°, anisotropy, × (√D + 100) for D > 0).
- Port: `map-lights/light-helper-prims.ts`, `light-helper-lines.ts`, `barn-helper-lines.ts`,
  `components/LightHelperBody.tsx` (from SelectedHelperBodies; materials `light-helper-materials.ts`, linked ahead in
  `gizmo-line-prewarm.ts`); `light-shapes.ts` and the batch's unselected luminaire are gone. Test:
  `light-helper-lines.test.ts`. Perf (train_zoo, own dev server, 20 runs): the lines of one light p95 0.7 ms (max
  0.7); select a light to two frames p95 142 ms against 142 ms for a prop (baseline two frames 33-53 ms).
- The handles: **[D 2026-12-11]**, §2.6a (was [O]: "The handles (+0x158, set by vf32 0x180805170 in the Select
  manipulation mode: barn 22 via FUN_180804760, omni 10 via FUN_18080b250, rect via FUN_1808088f0; 6 px and 10 px
  squares, hot 0xff00ffff, pick mode 0x1f) are not ported: they belong with the light handle drags.").

### 2.6a Light handles (CBarnLightManipulator, vf71–vf77) [D 2026-12-11]

Phases [D] (2026-12-23), sphere radius (0x1802bdc70, 0x1802bdda0) and light handles (0x1800afc30, 0x1800afd20) alike: the undo state is
recorded at the press, so a click on a handle leaves a record; the ticks start with the command's 5 px. A point handle
(SelectPoint 0x18019ea00) takes the gizmo at the release, not when a gizmo drag began there. Port: `viewport/handle-drag.ts`.
Vtables CBarnLightHelper 0x181759280, CRectLightHelper 0x1817598c8, COmniLightHelper 0x181759e08; one manipulator
for all three, CBarnLightManipulator (vtable 0x181ddeb98, bindings context `BarnLightManipulator`: Drag LMouse,
ToggleSnapping Ctrl, ResizeNear Shift, ConstrainProportions Alt).
- **Shown**: vf32 0x180805170 sets +0x158 = (manipulation mode == 0). vf77 draws them when the light is selected,
  +0x158, and ctx+0x80 is null or its byte 3 is set (the real node, not an instance copy). ShowHelpers does not gate
  them. Each handle: FUN_181415920(ctx, 6.0, square, colour, p, no z-test, border) in white, 0xff00ffff when it is
  the hot handle (+0x154, FUN_180806de0); the pick is a 10 px square in mode 0x1f with id (helper + 8, handle k).
- **Hover / cursor**: vf13 0x1800b0600 picks the handle under the cursor (hot), vf12 0x1800b0450 sets OpenHand over a
  handle, ClosedHand while dragging.
- **Layout** (light frame x forward, y left, z up; vf71 position, vf72 direction, vf73 1 = drags in a plane):
  - Barn 22 (FUN_180804760): 0 far centre (R, shear); 1–4 far edges ±y / ±z at shear + (R·size.z + 1)·size;
    5–8 shear handles at ±min(sx, sy)·(R·sz + 1)·0.25; 9–12 far corners (FUN_180805850, e 0: π/4 (+,+), 3π/4 (+,−),
    5π/4 (−,−), 7π/4 (−,+)), direction (0, ±.707, ±.707); 13 origin, direction normalize(R, shear); 14–17 near edges
    (0, ±sx, 0), (0, 0, ±sy); 18–21 near corners, plane drag, normal (1, 0, 0).
  - Rect 10 (FUN_180807b90): 0–3 edges (+y, −y, +z, −z), 4–7 corners (plane drag), 8 (range, 0, 0), 9
    ((1 − skirt)·range, 0, 16); directions 4–9 +x.
  - Omni 10 (FUN_18080a400, draw FUN_18080b250): 0 / 1 (0, ±r, 0) with r = size.x for shape 0 / 3, else size.y; 2 / 3
    (0, 0, ±size.x); 4 / 5 (∓size.x, 0, 0); 6 range; 7 skirt ((1 − skirt)·range, 0, 16); 8 (cos(outer)·100 − 15, 0,
    100); 9 (cos(inner)·95 + 15, 0, 95). Directions 0 +y, 1 −y, 2 +z, 3 −z, 4 −x, 5–9 +x; vf73 always 0.
- **Drag** (LMouse): begin FUN_1800afc30 (undo "Modify Barn Light" + MarkElement, start = vf71, vf74 keeps the
  begin state); tick FUN_1800afd20: line handles ray vs line FUN_180bf6800 (none when the ray parameter < 0), snapped
  when session snapping XOR ToggleSnapping (parameter rounded to the grid, or the grid crossing FUN_1808af460 if
  nearer, as CEditBoxHelper); plane handles ray-plane FUN_180bfe2e0 (none when t < 0) then
  CWorkPlane::SnapPointToGrid FUN_1808af860; then vf76(handle, point, ResizeNear, ConstrainProportions); end
  FUN_1800afcf0 (vf75).
- **vf76** (barn 0x180803120, rect 0x180806fc0, omni 0x180809b00), point taken into the begin frame (0x180bfde00):
  sizes clamp to ≥ 1; range = FUN_1807dc6e0(r, lo) = min(max(r, lo), 2·16384·√3), lo 1.0 for the barn (0x181e51bb4),
  2.0 for rect and omni (0x181e51c70); skirts [0, 1]; rect / omni skirt = (R0 − x) / R0; omni cone angles from acos
  (× 57.295776), the inner angle scaled with the outer one; edges one-sided with ResizeNear (the origin moves by half
  the change); rect corners keep the begin aspect with ConstrainProportions; the barn reads no 5th parameter. Barn 0
  scales shear and keeps the skirt distances; 13 slides the light along the frustum axis keeping the far rectangle.
  Keys written: vectors "%f %f %f" (FUN_18086b9c0), floats "%g" (FUN_18086b760), origin through vf 0x88; only the
  keys that change.
- Port: `map-lights/light-handle-layout.ts`, `light-handle-math.ts`, `barn-handle-apply.ts`, `light-handle-apply.ts`,
  `light-handle-drag.ts`, `components/LightHandles.tsx` (one THREE.Points per view, mounted from SelectedHelperBodies in
  Select mode; hot colour written in place; one `editNodesPinned` chain per gesture; the material is linked ahead in
  `gizmo-line-prewarm.ts`). Test: `light-handle.test.ts`. Perf (train_zoo, own vite, headless Edge; barn handle 13
  and rect handle 2, 44 hovers / 240 ticks / 20 ends and undos each): hover to the next frame p95 18.1 / 19.2 ms (max
  18.8 / 22.9; base frame 17.5); the occlusion ray stops at the handle (bounded `traceRay`: hover p95 104 → 18 ms on
  the barn). Drag tick to the next frame p95 125 / 141 ms (max 466 / 619), drag end p95 19 / 13 ms, undo p95 112 /
  163 ms. The tick is the cost of any light edit on train_zoo (a plain `editNodes` origin nudge of the same light:
  p95 188 / 100 ms; entity helpers, helper set, shadow casters); the handle code is ~5 ms of it.
- (settled 2026-12-24) The 10 px pick square is mode 0x1f, which no colour view shows (0x18141cf60 keys the batch with
  `mode == 0x1f`; compared with a running Hammer, §2.6). In a 2D view it is the same device px square (0x18141eb70,
  `point-handle.ts pointHit`).

### 2.9 CEditBoxHelper (box_world_aligned / box_oriented / centered_box_* / size_box_*) [D]
- **Factory** HelperFactory_box_oriented 0x180100c70 → constructor 0x180101280 (+0x10c hot face −1, +0x114 /
  +0x115 0). Mode +0xa8: 0 for box_*, KV3 `box_min` / `box_max` key names (default args 0 / 1, else "Box helper %s
  reqires a min and max key"); 1 for centered_box_*, 2 for size_box_*, KV3 `box_size` (default arg 0, else
  "Extents helper %s requires a size key"). +0xac 1 for *_oriented. Block flags: auto_center +0xb0 (default arg 2
  == "AutoCenter"), constrain_to_origin +0xb1 (1), draw_unselected_box +0xb2 (1), only_visible_highlight_enabled
  +0xb3, allow_scale +0xb4, is_light_probe_volume +0xb5, toggle_faces_with_selection_overlay +0xb6,
  always_draw_handles +0xb7, enable_handle_min_x … max_z +0xb8..+0xbd (1), edge_fades +0xd8 / single_edge_fade
  +0xe0.
- **Box** (vf15 0x180105240 reads the keys into +0xe8 / +0xf4 or +0x100; FUN_180101760 lays it out): mode 0
  min..max, mode 1 ±size/2, mode 2 0..size, in the entity frame (FUN_180101930: origin + angles when oriented,
  the origin only otherwise). Handle k = lerp(min, max, table 0x181deddc0): the centres of faces −x −y −z +x +y +z;
  normals table 0x181dedd20, turned by the entity (FUN_180101a10). CanScale (vf53) is `return 1`.
- **vf2** 0x180104a10. Colour: the node's render colour FUN_1808655a0 (ENTITIES.md §9: selected → SelectionWireframe
  (80,200,255), settings +0x15c; not selectable → (100,100,100); else (220,220,220) or the outermost group's colour).
  - Unselected: with Show Helpers (settings +0x37) and draw_unselected_box, the wire box (FUN_181412b60) in mode 3.
  - Selected, the pick pass: the solid box in mode 0x1f with the entity's pick id.
  - Selected, otherwise:
    - Faces, unless is_light_probe_volume with Show LPV Sample Grid (+0x43) on, or toggle_faces_with_selection_overlay
      with the selection overlay (+0xe8) off. Fades (FUN_180101690): the edge_fades vector key, or the
      single_edge_fade float key on all axes while that is zero. No fade: the six faces (FUN_181418eb0) in mode 0x14 at
      alpha 8, then mode 0x16 at alpha 0x20. A fade: FUN_180102ac0 in mode 0x16. With gameinfo
      WorldRenderer/LPVEdgeBlending off (CS2's gameinfo.gi: "0") the outer box is the box and the inner one the box
      shrunk by min(fade, half size) per axis (on: the box grown by the fade, and the box). Each outer face gets the
      inner rectangle at alpha 0x20 (FUN_181417290), then ⌈max fade / 24⌉ bands from the inner rectangle to the outer
      one (FUN_18141b3b0), alpha round(32 − 28 t).
    - The outline (FUN_181412b60): mode 5, line width 2.0, alpha 0xff; then mode 7, alpha 0x40.
    - The handles while +0x114; the dimension label (below).
  - Render-mode flags (table 0x181a3e230): 3 = 0x01, 5 = 0x21, 7 = 0x13, 0xb = 0x00, 0xc = 0x10, 0x13 = 0x02,
    0x14 = 0x12, 0x16 = 0x22, 0x1f = 0x10. ToolRender_PipelineForFlags 0x181440ce0: bit 0 the wire material, bit 1
    the translucent one (materials/tools/wireframe_vertex_color(_translucent), fill_vertex_color,
    vertex_color_translucent: all tools_wireframe.vfx, g_DepthBiasAmount 0.005), the other bits tools_wireframe
    combos (BLOCK_TOOL.md §5.1: 0x10 D_NO_ZTEST, 0x20 D_DEPTH_BIAS, 8 D_NO_CULLING, 0x40 D_SNAP_TO_SCREEN_PIXELS,
    0x80 PatternType, 0x100 D_THICK_LINES, 4 D_SHADED), and a layer: 4 opaque, 6 translucent, 8 / 9 with 0x10.
  - Render states [D] (tools_wireframe's compiled states, `thumbsrv --shader-src tools_wireframe <dir> --states`):
    D_NO_ZTEST turns the depth test off; S_TRANSLUCENT turns depth writes off; the opaque materials test and write
    depth (LessEqual). D_DEPTH_BIAS is the vertex program's z −= mix(g_DepthBiasAmount, 1e-6, saturate(z / w)) · w.
    Fill materials cull back faces (F_NO_CULLING off); wire ones cull none. So: 3 opaque wire; 5 opaque wire with
    depth bias; 7 translucent wire over everything; 0x14 translucent fill over everything; 0x16 translucent fill,
    depth tested, with depth bias; 0x1f opaque fill over everything (it still writes depth).
- **Handles shown** (vf32 0x180102a50): +0x114 = always_draw_handles || mode == 0, called by FUN_1803aa500 with the
  session's manipulation mode, for selected entities only: Select mode shows them.
- **Handles** (FUN_180104f50 → FUN_18081f810), per enabled face: hidden in an ortho view when |normal · view| >
  0.75; s = the world size of 32 px (FUN_1806b79f0); shaft cylinder p + n·0.01s → p + n·0.5s (radius 0.1s, 8
  sides), cone p + n·0.5s → p + n·s (radius 0.25s); pick: cylinder p → p + n·s, radius 0.5s, mode 0x1f, sub-id k.
  Colour: hot (k == +0x10c) 0xff00ffff, else table 0x181dedd68 (x red, y green, z blue). Perspective: mode 0xb, then
  mode 0x13 at alpha 0x80 (behind geometry); ortho: mode 0xc. The shaft's faces and the cone's cap are shaded
  (FUN_18141e270). Port: `box-helper/helper-arrow.ts`, shared with CPathPositionHelper.
- **CEditBoxManipulator** (vtable 0x181dee338, "BoxManipulator": Drag LMouse, ToggleSnapping Ctrl,
  ToggleEditEdgeFades Shift). Hover vf13 0x180106a90: not dragging, the pick sub-id → helper +0x10c. Begin
  FUN_180106070, at the press (slot 0x40; the tick is slot 0xc0, from 5 px): undo "Modify Box Size", the world face centre, helper FUN_180101b20 (+0x115 = 1, keeps origin
  +0x118, angles +0x124, min +0x130, max +0x13c; snap helper on, mask 9). Tick FUN_180106250: the cursor ray against
  the line (start, start + n), nothing when the ray parameter is < 0; with snapping (session XOR Ctrl) t rounded to
  the grid, then the vertex snap (FUN_18090baf0) replaces the point when it snaps; otherwise FUN_1808af460 on a
  CSnapContext (FUN_180147ed0: grid size, the work plane): in work-plane space, from the raw point along the axis
  (± g_flConfigMaxCoord), RayNextGridCrossing (0x1808aedb0: the first plane floor(p/g)·g or that + g crossed at
  t in (0, 1]) towards each end, the nearer of the two back in world space, (0, 0, 0) when there is none; the tick
  keeps it when it is nearer the raw point than the grid-rounded one. Then FUN_180101df0. End FUN_180106150:
  +0x115 = 0.
- **ToggleEditEdgeFades** (Shift): press (stage 0) and release (stage 6) both run FUN_180106ae0: mode = the chord
  held, set as +0x110 when it changed and either is off or edge_fades (+0xd8) is set; then helper vf 0x200(1).
- **Apply** FUN_180101df0 (+0x110 == 0): the point into the begin frame; k < 3: min[k] = min(p[k], max[k]), else
  max[k−3] = max(p[k−3], min[k−3]). Modes 1 / 2: box_size = max − min when changed, origin = world centre (1) or
  world min (2). Mode 0: origin = the start origin, or the world centre with auto_center; min / max re-expressed at
  the new origin; constrain_to_origin keeps min ≤ 0 ≤ max; each changed key written; the origin set when changed.
  +0x110 == 1, the edge-fade edit: axis a = k % 3 (table 0x181dee298) of the fades the drag began with (+0x148,
  read as above by FUN_180101b20) becomes p[a] − min[a] (min face) or max[a] − p[a] (max face) of the current box,
  clamped to 0 … half its size on a, written to the edge_fades key (FUN_18086b9c0); the box is untouched.
- **Label** FUN_180104630, while +0x115: axis a = +0x10c % 3, a line between face centres a and a + 3, white alpha
  0x40, mode 7; in the screen pass its length in white at the midpoint, "%i" within 0.01 of an integer, else "%.2f",
  nothing under 0.0625.
- Port: `features/box-helper/` (`edit-box.ts`, `box-fades.ts`, `grid-crossing.ts`, pure and tested; `box-snap.ts`;
  `components/EditBoxBody.tsx` the selected box, `EditBoxHandles.tsx`, `EditBoxLayer.tsx`); helper-shapes.ts draws
  the unselected box. `features/viewport/tool-depth-bias.ts` is D_DEPTH_BIAS (modes 5 and 0x16). The body's pick
  box (mode 0x1f, target node+0xd8) is drawn only when IsOrtho FUN_18141e220 (camera +0x68 == −1) is true: vf2
  0x180104a10 lines 145–152 [D]. The port's `userData.pickOver` box applies in every view (not changed here); the
  outermost group's colour is cached with the entity's helper lines.
- **Handle picking [D], port changed to a ray test** (2026-12-10). FUN_18081f810 draws each handle's pick geometry:
  FUN_18140eba0(ctx, helper+8 (the IHitTestable, set in FUN_180104f50 line 102), sub-id k, 0), mode 0x1f, then
  FUN_181414700(p, p + n·s, radius 0.5s, 8 sides, caps 1): a capped octagonal prism. Ring basis FUN_180bf5770(n):
  a = (1,0,0), or (0,1,0) when |a·n| > 0.999; u = normalize(n × a), w = normalize(u × n); vertex i =
  c + r·(cos(i·2π/8)·u + sin(i·2π/8)·w) (2π at 0x181e51d30); caps are fans from vertex 0. The test is CPU
  ray-vs-triangle: CVertexListSceneObject::vf0 0x18143cad0 → FUN_180c38280, hit +0x14 = t, +0x10 = the target's
  vf0x30. CBaseHelper's IHitTestable (vtable 0x181dee048) has vf0x30 = 0x18009db60 (`xor al,al`) and vf0x38 =
  0x180070e00 (`xor eax,eax`), the same pair as every map node's +0xd8 vtable (87 checked), so FUN_18017ecf0's sort
  (vf0x38 desc, +0x10 asc, t asc) orders by t alone. The hover: CMapView::vf1 0x180178f90 → vf 0x68 =
  PickObjectsAtPoint 0x18016f600(pos, list, 0, 1, 0) (one ray) → UpdateHoverManipulator 0x180178db0 takes the first
  hit. So a handle is hot only when no map object is nearer along the ray. Port: `box-helper/handle-pick.ts`
  (prism, ring basis, ray test, `pickHandle` against the nearest other hit; tested in `handle-pick.test.ts`);
  `EditBoxHandles.tsx` passes the view's trace (`vc.trace`, the node itself skipped) and, in ortho, the body box's
  entry t. Perf (node, 30 runs × 1000 calls, 6 handles): pickHandle p95 0.021 ms per pointer move, plus the view's
  existing trace.

### 2.10 CCubemapFogHelper (cubemap_fog) / CGradientFogHelper (gradientfog) [D] (20261124)
- RTTI: CCubemapFogHelper main vtable 0x181deafc0 (ctor 0x1800f8380), CGradientFogHelper 0x181df1f98
  (factory 0x18011f380, 0xb0 bytes). Both are CBaseHelper (vtable 0x18175f148, ctor 0x18081f5e0) with one main-vtable slot
  overridden: cubemap fog 0x218 = 0x1800f8400, gradient fog 0x78 = 0x18011f4e0 (keyvalue change: loads
  `gradientfogtexture` into +0xa8). Every other slot, and the IHitTestable sub-object (+8, vtables 0x181deb208 /
  0x181df1f50), is CBaseHelper's.
- **Drawing: nothing in the viewport.** vf2 (slot 0x10) is CBaseHelper's `ret 0` (0x180070df0). What they produce is
  render attributes, through the sub-object at +0x18 (slot 0: cubemap 0x1800f8f38 → 0x1800f8400, gradient
  0x18011fbbc → 0x18011f600): `GradientFogParams` / `Params2` / `Params3` / `GradientFogTexture` (the `Sky*` names
  when the flag argument is set) from the entity's keyvalues, and `CubemapFogTexture` plus its parameters. That is
  the lit views' fog, ported in LIGHTS.md §12.
- **Picking: nothing.** IHitTestable vf0 0x180820cf0 forwards to the renderable at +0x30 (0x181420b90). It hits only
  a scene object held in the renderable's table (+0x50 count / +0x58 array). Neither helper adds a scene object, so
  the helper never hits. Both FGD classes also have an `iconsprite`, and the entity picks through it (§2.1).
- vf 0x160 = 0x180089680 (`mov al, 1`): CreateHelpers makes no default ±8 box for either class (SELECTION.md,
  noOriginBox). Port: `DRAWN` in helper-bounds.ts (nothing to draw or pick). Checked in headless Edge on cache_zoo:
  env_cubemap_fog 30938 and env_gradient_fog 30939 carry no box mesh. A ray at the sprite centre and one just
  inside its edge pick the entity at the origin plane (200.0 from 200 units, not 192 for a ±8 box). A ray 40 units
  off misses.

### 2.11 CLightHelper (`light`, used only by light_environment) [D] (20261124)
- RTTI: main vtable 0x18174f990 (bases CLightHelperBase, CThinkableHelper, CBaseHelper …), IHitTestable sub-object
  (+8) 0x18174fbd0. Own slots: vf2 0x1807dde50, 0x18 0x1807db1a0 (sky / `sky_lightingonly_name` lookup,
  "Skybox entity not found: %s."), vf15 0x78 0x1807ddaf0 (keyvalues, TOOLBAR.md §1b), 0x1d8 0x1807dc860 (context
  menu, CONTEXT_MENU.md), 0x1e8 0x1807deb10 (the ±4096 culling box), 0x230 0x1807deaf0. Every IHitTestable slot is
  CBaseHelper's.
- **vf2, pass `ctx+0x40 == 1` (0x1807de180): the scene light only.** The light description 0x1807dcab0 (type: omni /
  capsule 1, spot 3, directional / **light_environment 2**, ortho 4, else 0 and no light), directlight 1 / 3 → 2,
  then 0x1807dacd0: per instance path a CLightSceneObjectContainer (0x180a344e0, 0x80 bytes, vtable 0x1817a6e58,
  the scene light at +0x68) handed to the context's list (0x18140eb80 → `ctx+0x78`, 0x1814470c0 appends it at
  list +0xa0), and the light's attributes written by token. That light is the view's sun (LIGHTS.md); nothing is
  drawn as helper geometry.
- **vf2, other passes (0x1807dde60): a debug label, never for light_environment.** Only when
  `*(0x1824c58f8)+0x58` is set, the entity is selected (0x180866d80) and the description's type is 1 or 3: text
  "Truncation Error %.4f\nIdeal Range %d" (0x181750018) at the light in 0xff8080ff (0x18141c800).
- **Picking: nothing.** IHitTestable vf0 0x180820cf0 = CBaseHelper's (`add rcx, 0x28; jmp 0x181420b90`): the view's
  list in the renderable at +0x30 (index 0x181448480 into +0x50 / +0x58), walked by 0x1814478a0, which calls vf0
  of each hit-testable entry (list +0xc0, and child lists' +0xa0). The only entry CLightHelper adds is the
  CLightSceneObjectContainer, whose vf0 is 0x180070df0 (`ret 0`). light_environment picks through its
  `editormodel` (model family triangles) and its two iconsprites (§2.1).
- vf 0x160 = 0x180089680 (true): no default ±8 box. Port: `DRAWN` in helper-bounds.ts. Checked in headless Edge on
  cache_zoo: light_environment 30937 draws `models/editor/light_environment` and its sprites, carries no box or
  stand-in mesh, and picks at its origin (200.0 from 200 units) and just beside it; a ray 40 units off misses. While
  the editor model is still loading, or thumbsrv is down, NodeObject's placeholder octahedron stands in for it
  (a browser extension for the model family, not this helper).

### 2.12 CAxisRotatorHelper (`axisrotator`) [D, ported 2026-12-22] (20261112)
No CS2 FGD class names it: only smart prop rotator locators make one (SMART_PROPS_HAMMER.md §5.1). vf47 / vf48 true: it
shows only for a node that is selected and has +0x380 (`helpers/highlight-enabled.ts`). Port: `features/axis-rotator/`.
- Factory 0x1800a22d0, ctor 0x1800a2310: `radius`, `snapAngle`, `hasLimits` and the keys `angle_key`, `radius_key`,
  `color_key`, `snapangle_key`, `limit_min_key`, `limit_max_key`; vf15 0x1800a2760 reads the keys' values.
- Frame 0x1800a2cc0: x = node · (0,0,1), axis z = node · (1,0,0), y = z × x, at the origin. R = node scale (+0xb8) · radius,
  ring width w = max(R / 10, 0.125), half height w / 8.
- Draw vf2 0x1800a3410. Manipulation mode Select (+0x114 == 0): ring 0x1814159b0 (64 segments, pick id 1) in modes 0xb and
  0x14, helper colour at alpha 0x20 (hot: channels × 1.3, alpha 0x60); the pointer line at the angle (3 and 7) and the box
  at its end (0xb, 0x14; pick id 0, ×1.3) in (200,200,0) alpha 0x40, hot (255,255,40) alpha 0x60; the limits 0x1800a3250
  in 3D views (5 and 7, 3 px, (28,215,224) alpha 0x20); the zero mark R ± w (4). In a drag: the start line, ticks per snap
  step from 5 degrees up (6), the pie (0x14, 0x181416480), angle and turn as "%0.2f", a cross and a 3 px dashed line to
  the point on the plane (0xa). Other modes, Show Helpers on: circle, zero mark and pointer in (78,189,240) alpha 0x40.
- Triangle order: 0x181414700, 0x181417710 and 0x181413140 all emit counter-clockwise from outside, so that is the front
  face. The shade normal is (c − a) × (b − a): outward for the box, inward for the ring's outer wall.
- Manipulator: begin 0x1800a55c0, tick 0x1800a5990, angle under a ray 0x1800a4f60 (none when |axis · d| < 0.01), edge-on
  test 0x1800a2b00 (|axis · view| < 0.175: half a degree per pixel across the axis, and no undo record), limits 0x180bfde50.
  The ring keeps the grab offset, the box follows the cursor. Undo "Rotate Axis".

## 3. Force all lights on (+0x40)

- Rules (TOOLBAR.md D §1, [D]): CS2 lights `on = enabled || Force`; direct 1 for directlight 1, 0 for 0, else
  on; bounce 0 for bouncelight 0, else on ? bouncescale : 0; fog likewise (`fog`, default 0; × 2^`fogstrength`); the scene light exists only when one is
  non-zero. Legacy CLightHelper (`light_environment`): directlight 1/3 → 2, light only when directlight 2 && on.
- **The listener, settled [D].** The setter 0x18084b750 dispatches `EventForceLightsOnChange_t` through
  0x180843740. Registered by `FUN_18012d0e0` (called from the CHammerEditorSession constructor 0x180132a90) via
  0x180150bf0: handler **FUN_18013ea50** → `FUN_180886e90(doc)`: gathers every node of the world
  (`FUN_180871850(root, …, 3)`) and calls `vf 0x200(1)` (invalidate render) on each; then
  `FUN_1801831a0(session+0x130, 0x900)` refreshes the views. Each light helper then rebuilds its scene light
  with the new flag.
- Port: `map-lights/light-params.ts` (rules, tests), `use-light-list.ts` recomputes every light when the toggle
  or the document changes (the equivalent of invalidating all nodes). The command itself stays the generic
  toolbar flip with its status text (no per-session refresh in `Cmd_ToggleForceLightsOn`).

## 4. Map lights in the lit render modes

The lit views draw through the materials' CsgoForward programs, with the engine buffers filled as scenesystem fills
them: docs/re/LIGHTS.md (descriptions, records, shadows, sun, sky ambient, binning) and BUILD_TONEMAP_MISC.md §2
(exposure). The three.js light rig this section described (`map-lights/light-rig.ts`, 2026-12-01) and its approximations
were removed. Missing keys are filled with the FGD defaults on load (FillMissingKeysWithDefaults), so a bare
light_environment is brightness 1, colour white: scene light = colour × 1 (FUN_1807dcac0).

### 4.1 The light description's intensity (FUN_1807d9a60 → FUN_1807dc910) [D]
`FUN_1807dc910(entity, P, F, A, Ω)` by `brightness_units` (missing → 0): 0 EV `2^brightness · P`; 1 Lumens
`brightness_lumens / F`; 2 Nits `brightness_nits · A · π · 0.00064516 / F` (0.00064516 = in² to m²); 3 Legacy
`brightness_legacy · P`; 4 Candelas `brightness_candelas · Ω / F`; the colour x S. FUN_1807d9a60 multiplies by brightnessscale too, but only light_barn's vf78 takes
its scene light from there: light_omni2 (0x18080b5f0) and light_rect (0x180808c80) make theirs from the colour (0x1807dca20) x S,
so the key does not change them in the views; an omni with every channel of that within 0.01 of 0 makes no scene light.
size_params x, y are clamped to >= 1 (z >= 0) first.
- light_omni2: P = 100² (FUN_180c311e0 = x²); Ω = 2π(1 - (cos outer + cos inner)/2) with outer_angle in [1, 180],
  inner_angle in [0, outer]; F = Ω · 0.007957747; A = 4πr² for shape 0 / 3 (FUN_180c2acd0), else the tube
  4πr·L (+ 2πr² for shape 2, FUN_180c2ace0).
- light_rect: P = 100²; F = 0.025; Ω = π; A = π·x·y for shape 1 (disk, FUN_180c2acb0), else 4·x·y (FUN_180c2acc0).
- light_barn: P = FUN_180c311f0(desc+0x90, 100) = (√D + 100)² / D (1 when D <= 0), D = desc+0x9c; F =
  FUN_180c29520(frustum, apex, 0.007957747) = the frustum's solid angle seen from the apex (spherical-triangle
  sums) x 0.007957747; A = Ω = 0.
- **Apex and D [D]** (FUN_180c2f8f0(size, range, shear), stored at desc+0x90..0x9c): with z = size_params.z > 0,
  +0x90 = −(1/z)·(1, shear.x/range, shear.y/range) in light space (x forward) — the apex 1/z behind the near
  plane, shifted by the shear — and D = +0x9c = its squared length, (1/z)²(1 + (shear/range)²); with z <= 0 the
  normalised direction and D = 0 (then P = 1). **Light space [D]:** CBarnLightHelper::vf2 0x180805960 pushes the
  node's vf 0xa0 = CMapPoint::GetLocalTransform 0x1809eb280 = FUN_180bf51f0(angles +0xac, origin +0xa0), i.e.
  AngleMatrix 0x180bf5070 (columns forward, left, up), through 0x18141e940 (concatenated with the stack top), and
  vf78 0x1808063d0 copies the stack top (ctx+0xcc+(n−1)·0x30) into the scene light's transform (FUN_180806e10).
  So light-space x, y, z = forward, left, up. Port already matched: the lit path (`lib/lights/barn-record.ts`
  `descToWorld` with `lightTransform` = angleMatrix columns + origin). `light-units.ts barnApexOffset` keeps the
  same frame (comment fixed).
- **The D factor in the renderer.** One look at csgo_complex's compiled pixel program (thumbsrv `/shader`): the
  barn loop over `g_BarnLights[i]` scales the light by `_m2.w / max(dot(v, v), _m2.w)` (v the vector to the light's
  point), i.e. D / max(d², D): 1 within the apex distance, D/d² beyond [D shader]. `_m2` is the description's
  +0x90 (apex, D) [D]: scenesystem_20261124 FUN_1801b14b0 transforms the description (FUN_1804a65f0(desc rdi+0x18,
  out rbp−0xb0, transform)) and copies the 16 bytes at out+0x90..+0x9c (apex xyz, D) to record +0x80 (m2). Port
  already matched: the lit views run CsgoForward with this clamp from the record `barn-record.ts gpuRecord`
  writes; `light-units.ts sceneScale`'s S·D is a preview scale no render path reads (comment fixed).
  Then EV 0 lights 100 units in front of the near plane to 2^0.
- **Why 224 lm ≠ EV 0 [D].** Only the EV and Legacy branches of FUN_1807dc910 carry P = (√D + 100)²/D; the
  lumens branch is lm / F with no D term. For the defaults (16, 16, 0.0625; D = 256): EV 0 gives S = 116²/256 =
  52.6, 224 lm gives S = 224 / (2.094 · 0.007957747) = 13442, 255.6× (≈ D, 8 stops) brighter; the FGD defaults
  are simply not equivalent for barn lights (for omni2 and rect P = 100² and they agree).
With these, the FGD defaults agree for omni2 (1000 lm = 80 cd = 9816 nit = EV 0) and rect (250 lm = 80 cd =
120 nit = EV 0).

## 5. CComputeBakedShadowAssignment (mapdoclib/bakedshadowassignment.cpp) [D]

- Created by the per-view update `FUN_1801834b0` when Light Overlap is on or a view is in GPU mode
  (+0x88 == 9 && +0x90 == 2) and `session+0x150`; constructor 0x180a376b0 (0x68 bytes) builds a unit
  icosahedron (12 vertices ±0.5257311 / ±0.8506508, 20 faces from DAT_1817a6f00) as the omni volume.
  `FUN_180a41710` binds it to the world; IncrementalUpdate runs when `docClock(+0xac4) > session+0x154 + 0.5`
  (+0x154's writers are the session ctor, 0x180135cc6, and this function when it makes the object, 0x180183625: both 0. So it
  runs on every update once the document clock is past 0.5 s) [D 2026-12-24].
- `IncrementalUpdate` 0x180a3df60 / 0x180a3db10: `FUN_180a417e0` re-gathers the lights (`FUN_180bb6a50`) and
  keeps a cached entry only when `FUN_180a40e30` finds it unchanged — that check requires bake type 3
  (**directlight 3, Stationary**) and a shadow flag; on a change: optionally a parallel job, then
  `FUN_180a3c870` (graph) and `FUN_180a3ccd0` (colouring).
- Graph `FUN_180a3c870`: for i < j: if either light is directional (+0x20c) → edge; else if the bounding spheres
  (+0x228 centre, +0x234 radius) are apart → none; else (with the precise flag, frustum tests FUN_180c0d070 /
  FUN_180c0c1e0) the hull distance `FUN_180c0e660(...)` +0x18 ≤ 1.0 → edge. Neighbour lists +0x338, degree +0x330.
- Colouring `FUN_180a3ccd0` (DSatur): the first three directional lights get channels 0, 1, 2 and +0x320 = 1;
  every other light → work list with channel −1. Each round: saturation +0x324 = neighbours with a channel ≠ −1;
  sort `FUN_180a36bd0` by (saturation, degree) descending (insertion sort ≤ 32 entries, else introsort);
  take the first, move the last into its slot; lowest free channel of 0..3 (`0x01010101` byte mask), else −1
  and the warning "Unable to assign light (%s) <%i> [%s @ %.1f %.1f %.1f] a baked shadow index: has %i overlaps
  (%i without slots), no available shadow slots". Summary "Assigned %d Light Shadow Slots, %i failed (max slot %i)."
- Port: `map-lights/shadow-assignment.ts` (exact algorithm; the sort is MSVC std::sort ported as `lib/tier0/msvc-sort.ts`, order bit-exact with FUN_180a36bd0 run in unicorn on 600 tie-heavy inputs up to 598 lights [D 2026-12-11; was exact only up to 32]),
  `gjk.ts` (hull distance ≤ 1 by GJK with a 1-unit margin), `light-volumes.ts` + `lib/lights/volume-meshes.ts`
  (every volume as FUN_180a3d3c0 builds it, "Volume builders" below), `use-shadow-assignment.ts` (shared by the views, re-run
  at most every 0.5 s while the overlay is on, dropped when off).
- **Who takes part [D], port changed** (2026-12-10). FUN_1807dc3b0 (light info) reads `directlight` default 2 → +0,
  `bouncelight` −1 → +1, `bouncescale` 1.0 → +4, `castshadows` default 0 → +8, `bakedshadowindex` −1 → +9,
  `shadowpriority` −1 → +0xc; gameinfo WorldRenderer/DirectLightBaking (DAT_1821dea90, starts 1) < 1 would rewrite
  directlight ≠ 0 to 2, but CS2's gameinfo.gi has no such key. FUN_180a40e30 / FUN_180a417e0 (via FUN_180bb6a50,
  FUN_180a3d3c0): barn path (FUN_1807dd530 false: light_omni2, light_barn, light_rect) requires info directlight
  == 3 and info+8 (castshadows) ≠ 0 (FUN_180a40e30 lines 81–91); legacy path (FUN_1807dcac0 true for light_omni,
  light_capsule, light_spot, light_directional, light_environment, light_ortho) requires the rewritten directlight
  == 3 and desc+0x3d ≠ 0 (lines 94–99), +0x3d = castshadows, 0 for light_capsule (FUN_1807dcac0 lines 120–205).
  The legacy rewrite (0x1807dd1d7..0x1807dd247): when the `directlight` key (default −1) is not 3 and
  `baked_light_indexing` (default −1) is set, directlight 1 with indexing 1 → 3, directlight 3 with indexing ≠ 1 → 1.
  Port: `light-params.ts bakeInfo` (Hammer's defaults 2 / 0, the legacy rewrite for light_environment) feeds
  `shadow-assignment.ts isShadowed`; before, the port defaulted directlight 1 (3 for light_environment) and
  castshadows 2 (1). Tests: `shadow-assignment.test.ts` "bake info".
- **Precomputed box and spheres [D], port changed** (2026-12-11). FUN_1807dc3b0 reads `precomputedfieldsvalid` (int,
  default 0) into info+0x10; when set it reads `precomputedobbangles` (→ AngleQuaternion FUN_180c01a00, V_sincosf),
  `precomputedobborigin`, `precomputedobbextent` (+0x20 quat, +0x30 centre, +0x3c half extents) and the bounds / ranges.
  FUN_180a3d3c0 line 322 copies the flag and box to the light shape (+0x2c8, +0x2d0..+0x2ff) when the assignment's +8
  is set; the per-view update 0x1801834b0 stores 1 in +8 and +9 (r15d = 1 at 0x1801834d7, stores 0x180183616/21).
  FUN_180a3c870, after the sphere test: with either box, box vs the other's sphere (FUN_180c0d070: closest point
  FUN_180c0bea0 within the radius) or box vs box (FUN_180c0c1e0: 15 axes in b's frame, eps 0) must hit, else no edge.
  FUN_180a3de10 hands FUN_180a9ecf0 that box (identity and zero extent without +0x2c8); a non-zero extent draws the wire
  box FUN_181412b60 in the outline colour (for directional lights too); there is no other outline box. Spheres
  (+0x228/+0x234): FUN_180a40ae0 = (light origin, radius); FUN_180a403b0 and FUN_180a3b140 (frustum) = the centroid
  of the frame-transformed vertices and the farthest vertex from it. Port: `map-lights/light-obb.ts` +
  `light-obb-sat.ts` (float32 in the binary's order; the centre rotation is q×t + (v + w·t), 0x180c0c2db..2e6),
  bit-exact against unicorn on 200 quaternions, 4000 box pairs and 2500 box/sphere cases bisected to the touching
  distance (`light-obb.test.ts` + vectors); `light-params.ts obb`, `shadow-assignment.ts overlaps`, `light-volumes.ts
  shadowLights` (was the AABB centre for every volume), `light-overlap.ts` (was a box around every volume [I]).
  Tests `shadow-obb.test.ts`. 9 corpus vmaps carry the keys. Perf (node, 25 runs, fresh light objects, half with boxes): assignment
  p95 8.7 / 34.7 / 138.5 ms for 100 / 300 / 600 stationary shadowed lights, overlay build ≤ 1.1 ms; it runs only with Show Light Overlap on.
- **Omni hull [D], port changed** (2026-12-10). The constructor 0x180a376b0 builds the 12 icosahedron vertices and
  the 20 triangles of DAT_1817a6f00 (60 shorts, all wound outward, right-handed), then subdivides once: per
  triangle (a, b, c) the midpoints ab, bc, ca (normalised onto the unit sphere; looked up among the vertices so far
  with squared distance < 1e-6, else appended by FUN_1800ba990) give (a, ab, ca) (b, bc, ab) (c, ca, bc)
  (ab, bc, ca), keeping the winding; then every vertex is divided by the length of the first triangle's centroid,
  the triangles are stored at mesh +0x30/+0x38 and FUN_180a412b0 builds the edges (+0x18). 42 vertices, 80
  triangles, 120 edges. Port: `light-volumes.ts OMNI_MESH` (was the 12-vertex icosahedron); tests in
  `light-overlap.test.ts`.
- **Volume builders [D], port changed** (2026-12-10, hammer.dll 20261112; every mesh below also checked by running
  the functions in unicorn: `lib/lights/volume-meshes.test.ts` against `volume-meshes.vectors.json`, which holds the
  constructor's cap table and FUN_180a3d3c0's dispatch run on 15 descriptions from `barnLightDesc`).
  - **Dispatch** FUN_180a3d3c0 lines 141-198 (barn path: light_omni2, light_barn, light_rect): FUN_1807d9a60(desc, 1,
    info, entity, node, flags 0) (the 6th argument is the literal 0 at 0x180a3d81d and 0x180a3d873), then on the
    description: desc+0xa8 (the rounded-rectangle exponent: 0 for omni2 / rect, `shape` → 0x180c310c0 for barns,
    default `shape` 1.0 at 0x1807da87d) > 0.05 → **FUN_180a3e050** (rounded frustum). Else radius = FUN_180c2b570 =
    (D +0x9c ≠ 0 and the range fade's b +0xcc ≠ 0) ? −a/b (+0xc8 / +0xcc: the fade's end, max(range,
    nextUp((1 − skirt)·range))) : FLT_MAX. FLT_MAX (every barn: its fade is (1, 0)) → FUN_180c31f50 + FUN_180c30f70 +
    **FUN_180a403b0** (box); finite (omni2 and rect: D = 1) → **FUN_180a40ae0**(this, frame, radius, entry, cut) with
    cut = FUN_180c2ad10 = (+0xe4 = 0 ? (+0xe0 > 0 ? −1.1 : 1.1) : +0xe0 / +0xe4) (the cone's cos(outer); −1.1 with no
    cone), set to 0 when the tube length +0xe8 > 0 and cut ≥ 0. So light_rect takes FUN_180a40ae0 with cos 90°, not
    the box: the earlier "single-matrix rect lights" in the box paragraph below was wrong. FUN_180c2fb90's param_3 is
    FUN_1807d9a60's `param_6 & 1` (bVar31 at 0x1807d9aa5; the calls at 0x1807da4fc / 0x1807da54c / 0x1807da735 /
    0x1807da780 pass it), so with flags 0 its **param_3 != 0 branch is never reached from the volume builder** (closed:
    nothing to port there for this path).
  - **FUN_180a40ae0** (omni2, rect): entry +0x20c = 0, sphere +0x228 = (frame origin, radius), bounds ±radius, frame
    +0x274 = the light frame with its three axes × radius, mesh +0x2a8 = the omni mesh (this+0x30), then walks the
    cap table (this+0x48 count, +0x50 entries of 0x78 bytes): for each entry, return if cut < entry threshold, else
    take its mesh. The table (constructor 0x180a376b0, 0x180a38dd8..0x180a39088 and 0x180a3908e): FUN_180a392b0 for
    3°, 6° … 180° (k · 0.017453292 as float32) and for π/2 (0x3fc90fdb), sorted ascending by threshold
    (FUN_180a371b0): 61 entries, two at cos 90° = −4.371139e-08. (this+0x40 holds one more FUN_180a392b0 built with
    90.0 as the angle, 0x180a39121; FUN_180a40ae0 does not read it.)
  - **Cap FUN_180a392b0**(entry, angle): threshold = cos(angle) at +0; step = min(angle · 0.3, 0.17453292); ring k at
    polar min(k · step, angle) (minss order), 24 points at φ = (j/24) · 2π (0x40c90fdb), point (cos p, cos φ · sin p,
    sin φ · sin p), each looked up among all points by exact float equality (ring 0 is the single point (1,0,0));
    consecutive rings a, b (closed by their first index) give triangles (a[q], b[q], b[q+1]) (a[q], b[q+1], a[q+1]) and
    edges (a[q], b[q]) (b[q], b[q+1]); stop after the ring whose polar ≥ angle − 1.1920929e-07; then the apex (0,0,0)
    (FUN_1800ba990 with DAT_181dced00), triangles (apex, last[q+1], last[q]), edges (apex, last[q]); triangles to mesh
    +0x30, edges to +0x18, +0x58 = 1. 98 vertices at 3° up to 434 at 180°; ring 0's second triangles are degenerate.
  - **Rounded frustum FUN_180a3e050**(this, desc, frame, entry): 12 points P[i] = 1.01 · (sgn s · |s|^e, sgn c · |c|^e)
    with (s, c) = V_sincosf(i/12 · 2π), e = desc+0xa8 (V_powf exponent xmm10 = [rbx+0xa8], 0x180a3e1c0); tangents
    FUN_180a3ae20 = (P(t + 0.01) − P(t − 0.01)) · 50, normalised; Q[i] = the meet of the tangent lines at P[i−1] and
    P[i] (i−1 = 11 for i = 0; lines 157-181); 24 vertices: (Q.x, Q.y, z, 1) for z = 0 then 1 through desc+0x40 (the
    inverse projection, rows, ÷ w; lines 190-217); triangles (p, j, j+12) (j+12, p+12, p) and edges (j, p)
    (j+12, p+12) (j, j+12) for j = 0..11, p = j−1: the side walls only, no near or far cap (72 + 72 shorts, lines
    234-453). Sphere +0x228 from FUN_180a3b140, frame +0x274 = the light frame (unscaled), mesh +0x2a8 (+0x58 = 1).
  - **Box FUN_180a403b0**: corner k = clip (k&1 ? 1 : −1, k&2 ? 1 : −1, k&4 ? 1 : 0) through the description's
    inverse projection (the unicorn run of FUN_180c31f50 + FUN_180c30f70 + FUN_180a403b0 gives exactly desc.inv of
    those corners, shear included), triangles DAT_1817a6f80, edges DAT_1817a6fc8 (below), frame unscaled.
  - **Winding**: in light space every stored triangle of all four builders faces out of the volume (checked for the
    omni mesh, caps, rounded frustum, box; degenerate cap triangles aside), and the frames are a rotation (× a
    positive radius), so the overlay draws the stored order. Port: `lib/lights/volume-meshes.ts` (capMesh, capFor,
    frustumMesh, boxMesh, volumeRadius, volumeCut, lightVolume), `light-params.ts` (`desc` = barnLightDesc),
    `light-volumes.ts worldVolume` (frame: forward, left, up, origin; axes × the radius), `light-overlap.ts` draws the
    volume's edges and stored triangles. **Port changed:** omni2 was the omni mesh × range for every cone (now ×
    radius, and the cap for outer < 180°: a 45° light gets the 48° cap), barns were a straight frustum box without
    shear (now the rounded frustum for shape > 0.05, the shear-correct box for shape ≤ 0.05), light_rect was a
    half-space box (now the 90° cap). The helper's own selected lines (was [I]: "`light-shapes.ts` (the helper's own
    selected-volume lines, still [I]) keeps its old box") are [D 2026-12-11]: §2.6 (vf77; `light-helper-lines.ts`). Tests: `volume-meshes.test.ts`, `light-overlap.test.ts`.
  - **The legacy spot builder FUN_180a3f2c0 [D], no port consumer** (2026-12-11, hammer.dll 20261112, read whole, 755
    lines, and run in unicorn: `docs/data/light_spot_volume.vectors.json`, 12 cone angles 1° .. 120°). Called from
    FUN_180a3d3c0 line 293 (legacy path, `light_spot`) as (this, cone degrees · 0.017453292, range, frame, entry).
    The angle is clamped to 1.5707954 (line 77). **From 0.2617994 (15°) up** (lines 95-435): walk the cap table
    (this+0x50, count +0x48, 0x78-byte entries) `while thr <= cos(angle)` and take the last entry passed (so 15.1°
    takes the 18° entry, as omni2 does); copy its inline arrays: vertices (entry+0x18, 12 bytes), triangles
    (entry+0x30, shorts) and edges (entry+0x48, shorts) — these hold the cap without its apex (the 15° entry: 97
    vertices, 192 triangles, 192 edges; the refcounted mesh at entry+8 is the one with the apex that FUN_180a40ae0
    uses); scale every vertex by range · 1.01 (line 184); append the apex (0,0,0) at index = vertex count (lines
    227-231); then for every index of the entry's rim list (entry+0x60 count, +0x68 shorts; 25 entries, the last
    repeating the first) with prev starting at the list's last index (line 232): triangle (apex, rim[q], prev)
    (line 277 / 314 / 355) and edge (apex, rim[q]) (lines 389 / 428), prev = rim[q]. So the first apex triangle is
    degenerate and edge (apex, rim[0]) is stored twice: 15° gives 98 vertices, 217 triangles, 217 edges.
    **Below 15°** (lines 436-588): r = tan(angle) · range, widened to r · r / |chord midpoint| = r / cos(π/32)
    (V_cosf / V_sinf of 0 and 0x3e490fdb = π/16, lines 448-462) so the 32-gon circumscribes the cone's circle;
    vertex 0 = apex (0,0,0) and vertex 1 = (range, 0, 0) through FUN_1800ba990 (lookup-or-append); then 33 ring
    points k = 0..32 at φ = k · 0.03125 · 2π (lines 470-471), (range, cos φ · r', sin φ · r') appended without lookup
    (k = 32 repeats k = 0); for k > 0 triangles (apex, cur, prev) (centre, prev, cur) and edges (apex, cur)
    (centre, cur) (lines 489-574): 35 vertices, 64 triangles, 64 edges; no 1.01 here. **Both** (lines 591-686):
    entry +0x20c = 0, sphere +0x228 = FUN_180a3b140(vertices, frame), bounds +0x210 = min / max of the vertices
    through the frame (FUN_180bfde00), frame +0x274 = the frame unscaled (lines 647-659), a new refcounted mesh
    (FUN_1803d42e0, vtable 0x1817a7198, scale +0x58 = 1.0) at +0x2a8 / +0x2b0 with the vertices, edges (+0x18) and
    triangles (+0x30). **No port consumer**: the port has no light_spot (CS2's FGD has the barn-path lights and
    light_environment), so nothing is ported; the vectors stay for when one appears.
  Box builder read 2026-12-10 (20261112): FUN_180a3d3c0 calls FUN_180a403b0 with the light's frustum (FUN_180c30f70
  → FUN_180c32850 from a view and a projection matrix). The 8 corners come from FUN_180bf9580, each the meet of three
  frustum planes (FUN_180c010b0): corner k = (plane 0 if k&1 else 1, plane 2 if k&2 else 3, plane 5 if k&4 else 4).
  Triangles: the 36 shorts at DAT_1817a6f80, (0,3,2)(0,1,3)(4,6,7)(4,7,5)(4,2,6)(4,0,2)(1,7,3)(1,5,7)(2,7,6)(2,3,7)
  (0,5,1)(0,4,5), a consistently oriented closed mesh; edges: the 24 shorts at DAT_1817a6fc8, (0,1)(1,3)(3,2)(0,2)
  (4,5)(5,7)(7,6)(4,6)(0,4)(1,5)(2,6)(3,7).
  **Box winding [D] (2026-12-10, 20261112), for barn lights with shape ≤ 0.05 (light_rect takes FUN_180a40ae0, see
  "Volume builders").**
  The planes: FUN_180c32850 ends with M = proj (+0x208) x view (+0x1d8, param_1[0x3b]) x a translation
  (FUN_180c001b0), FUN_180bff670(M, planes, 1) with M row-major, clip = M p: plane 0 = row3 - row0 (x <= w),
  1 = row3 + row0 (x >= -w), 2 = row3 - row1, 3 = row3 + row1, 4 = row2 (z >= 0, the flag-1 near plane),
  5 = row3 - row2 (z <= w), normals inward, then normalized; FUN_180bfc120 stores planes 0..3 as columns at
  [0..0xf] and planes 4, 5 at [0x28 / 0x2c / 0x30 / 0x34] (+1 for plane 5), exactly the slots FUN_180bf9580 reads.
  So corner k sits at clip (x, y) = (k&1 ? +1 : -1, k&2 ? +1 : -1), z = k&4 ? far : near, and every one of the 12
  DAT_1817a6f80 triangles has its (b-a)x(c-a) normal pointing into the box in clip space (checked for all 12).
  Since p -> (Mp)_xyz / w has Jacobian det(M) / w^4, the faces point out of the volume in world space exactly when
  det(M) < 0. det(M): view = FUN_180bfa9b0(rigid inverse) of DAT_181dcecd0 = identity (det 1); FUN_180c30f70's scale
  is DAT_181e271c8 = (1, 1) with the rotate flag clear (FUN_180a3d3c0 passes uVar12 & ~0xff); the translation has
  det 1; proj = that diag x the light matrix (light +0x00..+0x3c, from FUN_1807d9a60):
  - light_barn (FUN_1807d9a60's else branch, 0x1807da937): FUN_180c31270 = A x B x C with C the transpose
    (FUN_180c00fe0) of rows (0,0,1)(-1,0,0)(0,1,0) (det -1), B a shear of the z column (det 1), A diag(1/size_x,
    1/size_y, skirt_z + 1/range) with (0,0,skirt_z,1) as row 3 (det (skirt_z + 1/range) / (size_x size_y) > 0; size
    clamped >= 1, size_params z clamped >= 0, range >= 1). det(M) < 0.
  So Hammer's box faces face out of the volume, the side back-face culling hides from inside; the light-space
  vertices of the unicorn run confirm it (all 12 outward).

## 6. CLightOverlapRenderable [D]

- `Cmd_ToggleShowLightOverlap` 0x18013ff30: invalidates every node, flips +0x44, no status text (the browser's
  plain flip is equivalent).
- vf2 0x180a9f640, render mode 0x13 (PushRenderMode at 0x180a9f640 lines 88 and 347, popped after each branch). **No selection:** `FUN_180a41230` walks every light and calls lambda_1 of
  DebugDrawFailedLights 0x180aa0340: only channel −1 lights, `FUN_180a9ecf0(light, focus = +0x320, fill
  0xff0000ff, outline 0xffe22b8a, faces 0)`. **Selection:** selected entities whose classname starts with
  `light_` (state 1) and their overlaps (state 2), fill = table 0x1817c0618 by channel (0 cyan, 1 (152,251,152),
  2 (128,0,128), 3 (255,192,203)), −1 red; outline (138,43,226) / (69,21,113); faces on; overlaps taken from the
  assignment's graph. **Focus [D], port changed** (2026-12-10): the selection branch's FUN_180a41230 runs the
  lambda (vtable 0x1817c0688, slot 2 0x180aa0380 → FUN_180a9e900), which passes each light's entry byte +0x320 as
  focus and int +0x328 as the channel to FUN_180a9ecf0 (lines 347–370). +0x320 is 0 at construction (FUN_180a3a2c0
  line 55), set to 1 only by the colouring FUN_180a3ccd0 (line 108) for the first three directional lights
  (+0x20c), and copied when the cache is kept. So focus is 1 only for those lights, in both states. Port:
  `light-overlap.ts` focus = `a.fixed.has(id)` (was state 1); test "focus is the +0x320 byte".
- **Hull faces [D] for omni.** FUN_180a9ecf0 draws the volume mesh's triangles (+0x30 count, +0x38 shorts) in stored
  order through FUN_18141b620 at alpha 0x40 in mode 0x13 (back faces culled). The omni mesh's order is outward,
  right-handed (§5); port changed to draw OMNI_MESH's triangles in that order (`light-overlap.ts writeOverlap`).
  The culled side [D 2026-12-24]: the tools context draws the
  counter-clockwise-from-outside solids of 0x181414700, 0x181417710 and 0x181413140 with the same back-face culling (§ "Triangle
  order"), and the front face is one setting for every pipeline of a view (COLLISION_SUBDIV_UV.md), so counter-clockwise is the
  front here too; the box hulls' order is outward (§5 "Box winding"). The port keeps three.js FrontSide (counter-clockwise front) and winds
  box faces outward. Perf (node, 30 runs, 200 omni lights with faces): writeOverlap p95 13.5 ms, once per overlay
  rebuild (the assignment re-runs at most every 0.5 s).
- `FUN_180a9ecf0`: focus 0 → fill lightened halfway to white; an oriented box in the outline colour when the
  volume has a frame offset; the volume mesh edges in the fill colour (`FUN_181415c40`); faces at alpha 0x40
  when asked; no volume → a 12-unit, 16-side sphere and lines of 480 / 240 units.
- **Depth [D 2026-12-10], port changed to match**: every line (FUN_181415c40, the box FUN_181412b60, FUN_181415d50)
  and the faces (FUN_18141b620) are drawn inside that mode-0x13 push, flags 0x02 (table 0x181a3e230): translucent,
  **depth tested**, no bias, no depth writes, back faces culled (no D_NO_CULLING); FUN_180a9ecf0 pushes no mode of its
  own. So the overlay lines are hidden behind geometry, and the faces show only towards the camera. Port: the lines'
  LineBasicMaterial now depth tests (was `depthTest: false`), the faces are FrontSide (were DoubleSide) with each hull
  triangle wound outward in `writeOverlap` (omni: 0x180a376b0's outward icosphere [D]; box hulls: §5 "Box
  winding", outward for barn and single-matrix rect lights [D]), lines submitted before the faces (renderOrder 9 /
  10, one translucent layer).
- Port: `map-lights/light-overlap.ts`, `components/LightOverlap.tsx`. The GPU
  view-mode trigger (+0x88 == 9) is not ported (no GPU modes in the browser).

## 7. Not ported / not settled
- Light rendering: see docs/re/LIGHTS.md (the forward programs; shadows, cookies and fog as listed there).
- area_footprint: unused by CS2.
- CRectangleHelper: the 2D views' mode-0x1f pick box (§2.5; no class of CS2's FGD has the helper).
- CArcRangeHelper's selected mode-4 lines at alpha 0x20: **alpha test / alpha-to-coverage [D], port already matched**
  (drawn, opaque). Mode 4 = flags 0x11 (table 0x181a3e230: wire + D_NO_ZTEST) → material wireframe_vertex_color,
  whose compiled ints are only {F_WIREFRAME: 1}, so S_ALPHA_TEST = 0. Its pixel programs for static combo 0 (dynamic
  ids 0 and 1, the only ones present) hold only the line-pattern discard (g_flPatternType); the alpha test exists
  only in static combo 2 (S_ALPHA_TEST). AlphaToCoverageEnable is False in all 16 pixel dynamic states of static 0
  (static 0 dynamic 1: DepthTestEnable False, DepthWriteEnable True). So the 0x20 alpha is not tested away. Blend
  enable [D 2026-12-10, port already matched]: the null lines are VRF's per-target `Item` views; the raw words the
  same dump prints (`--shader-src tools_wireframe --combo S_TRANSLUCENT=0 --states`) are BlendEnable word 0 (one bit
  per target, none on) in all 16 pixel dynamic states of static 0, against 0xff with SrcBlend 0x44444444 (SrcAlpha)
  / DestBlend 0x55555555 (InvSrcAlpha) in the translucent static 8. So mode 4 does not blend: the 0x20 alpha has no
  effect and the lines draw opaque, as the port does.
- (ported 2026-12-24) CFrustumHelper: vf15 0x1807d64e0 converts a VerticalFOV with the aspect the helper has when the key
  comes: 1 at creation (point_camera_vertical_fov's VerticalFOV stands before aspectRatio), the current one when the key is
  edited; a new aspect alone leaves the angle. `frustum-fov.ts`, test `frustum-fov.test.ts`.

### Perf of the 2026-12-10 helper changes (node, this PC, 6000 helpers: 2000 each of arc_range, frustum, rectangle)
- `HelperSet.build` with one node changed (a drag tick), 40 runs: p50 6.0 ms, p95 10.8, max 12.3 (before: p50 13.4,
  p95 22.0, max 22.1). The per-node writer output is now packed into Float32Arrays once and the build copies them
  with `TypedArray.set` instead of pushing every value (docs/PERFORMANCE.md "Helper batch").
- Cold build (load / toggle), 20 runs: none selected p50 65 ms, p95 87, max 87 (before 29 / 48 / 48: each unselected
  arc_range now draws Hammer's 64-triangle pie instead of ~12 lines); all selected p50 42, p95 69, max 69 (before
  65 / 93 / 93).
- Selected bodies: arc geometry (arcRangeOf, lines, fans) p50 0.02 ms, p95 0.03, max 1.05 (200 runs); rectangle
  corners < 0.1 ms. `writeOverlap`, 300 lights with faces, 20 runs: p50 4.7 ms, p95 8.3, max 8.3 (before p95 13.6).
- No per-frame work: the bodies build on selection / node change; materials are module-level and shared. No headless
  Edge check this pass: CS2 was running (docs rule), so the views were not measured or looked at.
