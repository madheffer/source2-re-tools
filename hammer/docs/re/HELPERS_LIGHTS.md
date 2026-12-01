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
| CVDataModelHelper | F | 0x1803ccbc0 (not read) | |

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
hidden; `vf48() && entity+0x380 == 0` (0x180864bf0, not traced: taken as 0) → hidden. vf47 is true for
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
- Port: `helper-shapes.ts sphere` ([I] half alpha drawn as half intensity; singleSelect not applied).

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
- CSweptPlayerHullHelper: the 32 × 32 × 72 hull (ENTITIES.md). Port: box.
- CEditBoxHelper vf2 0x180104a10: +0xac 0 = world-aligned, 1 = the entity's rotation; the rest (FUN_180104630,
  handles) not read. Port: min/max keyvalue box, entity colour / selection colour [I].
- **CFrustumHelper** (frustum / wirefrustum; factory 0x1807d5de0, vf15 0x1807d64e0, CFrustumHelperBase::vf2
  0x1807d66e0) [D]: keyvalue names from the args (defaults `_fov`, `_NearPlane`, `_FarPlane`, `_color`, arg 5
  `aspectRatio`), values 90 / 10 / 10000 / 0x80808080 / 1; a `VerticalFOV` first arg converts by the aspect.
  Drawn unless the view's camera is this helper: near and far quads and 4 sides, each by FUN_1807d6100 (layer
  0x13): the helper colour (vf 0x250, `_color`) with its alpha × 0.5 (+0.5), filled (FUN_1814175c0) and outlined
  white; for `wirefrustum` (vf 0x258) the outline only, in the colour. Then a white line from the origin to
  (near, 0, 0). [I] the corner layout of FUN_1807d5cb0 (horizontal fov). Port: `helper-shapes-extra.ts frustum`
  (fills and outlines).
- **CCapsuleHelper** (vf15 0x1807d5750, vf2 0x1807d5820) [D]: only while selected; `capsule_radius`,
  `capsule_height`; capsule from the origin to (height, 0, 0) in the entity frame, 8 sides, colour (0,255,255).
- **CRectangleHelper** (factory 0x1802b5fa0, vf15 0x1802b7270, vf2 0x1802b6ad0) [D]: KV3 widthKey ("width"),
  heightKey ("height"), plane "xy" / "xz" / "yz" (axis tables 0x181e2e378 / 0x181e2e350); a full width x height
  rectangle centred on the entity; unselected only while Show helpers (+0x37), in the entity colour; selected:
  translucent fills (alpha 8 in layer 0x14, 0x20 in layer 0x13) plus outline. Port: both fills, one over the
  other, + outline ([I] whether layer 0x14 ignores depth).
- **CArcRangeHelper** (factory 0x18009fa50, vf15 0x1800a0a30, vf2 0x18009fe60) [D]: enabled-key bool +0xc8, min /
  max angle keys, a total-angle key (fov >= 0 gives ±fov/2, else 180 ∓ fov/2), an axis key (vector, or two points
  "%f %f %f, %f %f %f" with the local flag), radius +0xf4 (default 20); drawn only when Show helpers and (not
  ShowGameObjectsOnly or selected), not when the range is 360 or min > max. [I] the plane construction past
  line 150 of vf2, the colour (entity colour; selection colour when selected), 10° arc steps.
- **CTextHelper** (text / text_local; factory 0x1802c3ef0, vf2 0x1802c4320, visibility FUN_18019e240) [D]: args
  key, label, r, g, b, flags (hideifzero, draw_unselected, requires_breakable_model); white screen text at the
  point; visible when selected or draw_unselected; hideifzero hides a zero point; requires_breakable_model needs
  a `break_list` in the model's keyvalues: FUN_18019e240 walks the entity's helpers (+0x180/+0x188), takes the
  first CModelHelper, its model (FUN_1807e89f0) and `FUN_1810aa0c0(model, "break_list") != 0`; no model: hidden.
  Port: `text-labels.ts`, `components/TextLabels.tsx` (drei Html labels); thumbsrv `/model` now returns
  `breakList` (ModelExport.cs: `m_modelInfo.m_keyValueText` contains "break_list" [I: the field name]; built and
  compiled, takes effect when thumbsrv is next rebuilt and restarted; until then the flag is absent and the label
  shows). `lib/vmdl/model-json.ts` carries it.
- **CLightConeHelper** (factory 0x1807d8590, vf15 0x1807d8800, vf2 0x1807d8a50) [D]: only when selected; keys
  innerconeangle (45), outerconeangle, range (+0xac, default -1), attenuation0/1/2, falloff, `color`; translucent
  (alpha 0xb4) fans every 24° and 6° rings. Port: the cone's side fans at 0xb4 plus outline, nothing for range
  <= 0. No CS2 FGD class uses it.
- **COrientedWidthHeightHelper** (orientedwidthheight / orientedwidthheightfixed; factory 0x180192380, vf15
  0x180192b00, vf2 0x1801928f0) [D]: args = the width and height key names (values default 8); a box from
  (0, 0, -0.1) to (width, height, 0) in the entity frame drawn by FUN_180820480: its 6 faces in the entity colour
  with alpha `SelectionOverlayAlpha` (g_HammerSettings+0xfc, default 0.18) in layer 0x1f / 0xb (shaded by the
  face normal, FUN_18141e270), and when selected in the colour table's +0x30 (0xff2db7ff) with a second pass of
  face outlines (layer 3). Shading FUN_18141e270 [D]: `dot(n, L)·0.35 + 0.65` with L = the static
  DAT_182215a38 (1, 2, 3), normalised on first use, and n the face normal under the entity matrix. Port:
  `helper-shapes-extra.ts orientedWidthHeight` (six shaded faces).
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
!ShowGameObjectsOnly (FUN_18081d4f0; with neither, only for KV3 `always_hit_test`); each node also draws its
helper (FUN_180826d40: a point in the table's +0x2c colour and a white 5-px sphere). FUN_18081d2d0 draws
FUN_18081d620 for each pair of consecutive nodes, and last → first when the path loops (+0x1864) and the class has
KV3 `supports_loop`. FUN_18081d620: a cubic Bézier of 24 points (FUN_180313770) through node A, A + its out
tangent, B + its in tangent, B (FUN_180824930); colour 0xc0ffffff, or the table's +0x2c at alpha 0.753
(FUN_180847550) when the path or either end is selected; a 4-px black line, then a 2-px coloured one.
Port: `helpers/path-lines.ts` against `PathLike` / `PathNodeLike` (no CMapPath nodes exist in the browser yet).
**Hookup:** once a paths feature models CMapPath + CMapPathNode, map each path to `PathLike` (nodes in path order,
`selected` from the selection, tangents if modelled, `loop` from +0x1864, `supportsLoop` from the class KV3) and
call `writePath(w, path, view)` from `helper-set.ts` (as the line helpers are: rebuilt each document change).

### 2.7 The helper colours (settled) [D]
DAT_1824c9600 / DAT_1824c95bc / DAT_1824c95c4 are not run-time indices: they are fields of `g_HammerSettings`
(0x1824c9470), +0x190, +0x14c and +0x154, inside the active colour table at settings+0x120, and
`FUN_180847530(settings, out, colour)` only copies the colour with alpha 255. `HammerSettings_SetDefaultColors`
(0x180847d60 in 20261112) fills the table: +0x2c = 0xff00ffff (selection, (255,255,0)), +0x34 = 0xff40ff40
(selection add, (64,255,64)), +0x70 = 0xffffffff with WhiteOnBlack (default) and 0xff000000 without. Ported in
`helper-shapes.ts` (angles white, line single-target yellow, point yellow).

### 2.6 Light helpers' own drawing (vf77 / vf78)
`CBarnLightHelper::vf2` 0x180805960 (shared by the three CS2 lights): pass 1 → vf 0x270, else vf 0x268 (vf77)
with flag 0x200000 set unless the view is in a special state. vf77/vf78 draw only when
`ShowHelpers && !ShowGameObjectsOnly`, or the entity is selected (TOOLBAR.md B §4). [I] what they draw: the port
draws the luminaire (omni sphere radius size_params.x, barn / rect rectangle) and, when selected, the influence
volume (`map-lights/light-shapes.ts`).

## 3. Force all lights on (+0x40)

- Rules (TOOLBAR.md D §1, [D]): CS2 lights `on = enabled || Force`; direct 1 for directlight 1, 0 for 0, else
  on; bounce 0 for bouncelight 0, else on ? bouncescale : 0; fog likewise; the scene light exists only when one is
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

Hammer renders lights through scenesystem (clustered / deferred, shadow maps, baked lighting, auto exposure);
none of that is in hammer.dll's helper code beyond the parameters above. The port is a forward three.js
approximation (`map-lights/light-rig.ts`, `components/MapLights.tsx`, Viewport adds it in modes Direct /
Indirect / Direct + / All Lighting). Approximations, all [I]:
- **Intensity [D]** (§4.1): the description's scale S from FUN_1807dc910, relative to 100² (`light-units.ts`).
  The colour is `color` (sRGB bytes to linear, FUN_180bfdbe0) or, colormode 1, FUN_18009a650's blackbody fit
  (ported exactly). light_environment: colour x brightness x brightnessscale (FUN_1807dcac0).
- **Exposure.** S / d² with S = 100² for EV 0 gives 1 at 100 units; three.js intensity π·S. The view's tonemap
  scale is applied by the tonemap agent's `TonemapExposure` (renderer exposure; the browser's auto scale is 1),
  so the lights follow the Tonemap Scale popup. [I] how scenesystem's auto exposure would meter the scene.
- **Shapes.** omni2 → PointLight (sphere/tube shapes and outer_angle only in the intensity); barn → SpotLight from
  its frustum apex (1/size_params.z behind the near plane),
  half-angle atan(size_params.x·z) (the spread the v37→v38 conversion writes, ENTITIES.md §8.1), penumbra 0.25,
  no rectangle / shear / cookie; rect → hemisphere SpotLight (penumbra 1); light_environment → DirectionalLight
  along its forward axis, intensity π·brightness. Range → three's distance window (stands in for range + skirt).
- **Modes.** Direct: direct lights only. Indirect: only a sky ambient (light_environment skycolor × skyintensity
  × bouncescale; no baked bounce exists in the browser). Direct +: direct + that ambient (a constant 0.08 grey
  when there is no light_environment). All Lighting: direct + ambient.
- **Count.** Pools of 16 point and 8 spot lights (no shader recompiles); the lights nearest the camera (distance
  minus range) are chosen, re-chosen every 0.5 s. No shadows.
- **Unlit maps.** A map with no light entity keeps the old fixed rig; NodeObject's "Render unlit maps as
  fullbright" path is untouched.
- **Default keys and exposure (checked on the sample map).** Missing keys are filled with the FGD defaults on load
  (FillMissingKeysWithDefaults, as Hammer does), so a bare light_environment is brightness 1, colour white:
  scene light = colour × 1 (FUN_1807dcac0), i.e. a white surface facing the sun reflects its albedo; the
  light_omni2 defaults (1000 lm) give 1 at 100 units. The view's exposure is the tonemap agent's: in Auto its
  CTonemapSystem measures the scene and scales the view's lights (0.18 / mean luminance), so the defaults no
  longer saturate (headless Edge, All Lighting: floor ≈ 154/255, sky-facing and side faces distinct). [I] the
  sky ambient (π·0.25 × skycolor × skyintensity × bouncescale): Hammer's unbaked indirect was not reversed.

### 4.1 The light description's intensity (FUN_1807d9a60 → FUN_1807dc910) [D]
`FUN_1807dc910(entity, P, F, A, Ω)` by `brightness_units` (missing → 0): 0 EV `2^brightness · P`; 1 Lumens
`brightness_lumens / F`; 2 Nits `brightness_nits · A · π · 0.00064516 / F` (0.00064516 = in² to m²); 3 Legacy
`brightness_legacy · P`; 4 Candelas `brightness_candelas · Ω / F`; then x brightnessscale, and the colour x S.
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
  normalised direction and D = 0 (then P = 1). Port: `light-units.ts barnApexOffset / barnD`; the three.js spot
  sits at the apex including the shear's sideways shift (light-space y, z taken as left, up [I]) and aims through
  the near-plane centre.
- **The D factor in the renderer.** One look at csgo_complex's compiled pixel program (thumbsrv `/shader`): the
  barn loop over `g_BarnLights[i]` scales the light by `_m2.w / max(dot(v, v), _m2.w)` (v the vector to the light's
  point), i.e. D / max(d², D): 1 within the apex distance, D/d² beyond [D shader]. That `_m2` is the description's
  +0x90 (apex, D) is inferred from the layout [I]. The port uses D/d² from the apex (without the max clamp).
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
  (nothing in that function writes +0x154, so after the first 0.5 s it may run every update [not settled]).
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
- Port: `map-lights/shadow-assignment.ts` (exact algorithm; stable sort, so exact up to 32 lights),
  `gjk.ts` (hull distance ≤ 1 by GJK with a 1-unit margin), `light-volumes.ts` [I: omni icosahedron scaled by
  range, barn frustum, rect half-space box], `use-shadow-assignment.ts` (shared by the views, re-run at most
  every 0.5 s while the overlay is on, dropped when off). Open: `castshadows` as the shadow flag [I], the exact
  hull shapes (FUN_180a3de10 returns the cached +0x2a8 mesh and +0x2d0 frame, built elsewhere).

## 6. CLightOverlapRenderable [D]

- `Cmd_ToggleShowLightOverlap` 0x18013ff30: invalidates every node, flips +0x44, no status text (the browser's
  plain flip is equivalent).
- vf2 0x180a9f640, layer 0x13. **No selection:** `FUN_180a41230` walks every light and calls lambda_1 of
  DebugDrawFailedLights 0x180aa0340: only channel −1 lights, `FUN_180a9ecf0(light, focus = +0x320, fill
  0xff0000ff, outline 0xffe22b8a, faces 0)`. **Selection:** selected entities whose classname starts with
  `light_` (state 1) and their overlaps (state 2), fill = table 0x1817c0618 by channel (0 cyan, 1 (152,251,152),
  2 (128,0,128), 3 (255,192,203)), −1 red; outline (138,43,226) / (69,21,113). [I] focus 1 for state 1, 0 for
  state 2; faces on; overlaps taken from the assignment's graph.
- `FUN_180a9ecf0`: focus 0 → fill lightened halfway to white; an oriented box in the outline colour when the
  volume has a frame offset; the volume mesh edges in the fill colour (`FUN_181415c40`); faces at alpha 0x40
  when asked; no volume → a 12-unit, 16-side sphere and lines of 480 / 240 units.
- Port: `map-lights/light-overlap.ts`, `components/LightOverlap.tsx` (lines drawn without depth test [I]). The GPU
  view-mode trigger (+0x88 == 9) is not ported (no GPU modes in the browser).

## 7. Not ported / not settled
- Light rendering is an approximation (§4): no shadows, cookies, area shapes, baked / bounce lighting, fog,
  light styles, metered auto exposure; the barn falloff's max(d², D) clamp near the apex.
- area_footprint (unused by CS2), nav-link lines (no CMapNavLink nodes), path lines until CMapPath nodes exist
  (builder ready, §2.8; the particles agent hooks it up).
