# CSkyboxHelper (env_sky) and the view's sky

hammer.dll **20261112** (Ghidra "hammer" project on ReVa :8081, and `tools/re/binaries/hammer_20261112.dll`),
scenesystem / client **20261124**, tier0 **20261124** exports. [D] = read in the decompile or the binary,
[O] = open. Browser code: `web/src/features/helpers/skybox-helper.ts` (the helper), `view-sky.ts` and
`components/SkyboxSky.tsx` (the view's sky), `web/src/lib/strtools/` (tier0 parsers), `features/materials/view-encode.ts`.

## 1. The class [D]

- Factory `HelperFactory_skybox` **0x1807f6940**, registered at 0x1800523a7 for the FGD helper `skybox`, tier 2,
  flags 0. 0xf0 bytes, CBaseHelper ctor 0x18081f5f0 (+0x98 node handle −1, +0x9c visible = 1, +0x9d = 0).
- Vtables: 0x181753bc0 (71 slots) and +8 / +0x10 / +0x18 / +0x20 / +0x28. Against CBaseHelper (0x18175f148 …)
  only these differ: **vf2 0x1807f71b0** (scene objects), **vf15 0x1807f6b20** (keyvalue changed), **slot 70
  0x1807f6a50** (`CUtlString::Set(out, "Sky Box")`), and slot 0 of the +0x18 table (0x1807f6808, the destructor's
  adjustor thunk). So the hit test, bounds (vf61), vf 0x160 (0x180089680 `return 1`) and the visibility flags
  (vf45 / vf46 false) are CBaseHelper's: the helper picks nothing, and env_sky is picked through its iconsprite.
  With vf 0x160 true, CreateHelpers adds no CAlignedBoxHelper, so env_sky has no origin box (SELECTION.md §8.6).

| field | key | factory | vf15 read |
|---|---|---|---|
| +0xa0 | `skyname` | null | resource name buffer → `GetSkyMaterialHandle` (resource system vf 0x140), only a `.vmat` |
| +0xa8 | `sky_lightingonly_name` | null | same |
| +0xb0 | `tint_color` | 1 1 1 | FUN_180837a90 colour, fallback (0, 0, 0) (DAT_181dced00) |
| +0xbc | `lighting_only_tint_color` | 1 1 1 | same |
| +0xc8 | `brightnessscale` | 1 | FUN_1808378e0 V_atofloat32, fallback 0 |
| +0xcc | `fog_type` | 1 | FUN_1808379c0 V_atoi, fallback 0 |
| +0xd0 / d4 / d8 / dc | `angular_fog_min_start` / `_min_end` / `_max_start` / `_max_end` | −25 / −35 / 25 / 35 | V_atofloat32, fallback 0 |
| +0xe0 | `StartDisabled` | 0 | V_atoi ≠ 0 |
| +0xe8 | `targetname` | null | the value (CUtlString::Set), and vf15 returns without vf 0x200 |

- The key names: vf15 compares MurmurHash2 (lower case, seed 0x31415926, `MurmurHash2_Bind`) of the key with
  compile-time hashes (FUN_18009d960 finishes a hash from the remaining bytes); each one checked against the
  full name. Every handled key except targetname ends with vf 0x200(1) (FUN_180820220, invalidate).
- The getters look the key up on the node by name (case blind, V_stricmp_fast); a missing key gives the
  getter's fallback. FUN_180837a90: V_sscanf "%d %d %d" into ints (0 if unread), each kept as a byte, alpha 255,
  then **FUN_180bfdbe0**: × 0.003921569 (float), clamp 0..1, `v ≤ 0.04045 ? v / 12.92 : pow((v + 0.055) / 1.055,
  2.4)`, in float.
- **When vf15 runs.** `CMapNode::vf251` 0x180856ee0 (AddHelpers) calls each new helper's vf 0x1f8, 0x38, 0x48
  (CBaseHelper::vf9: +0x9d = node+0x67c bit 3), 0x60, 0x68, 0x70, then **vf15 for every attribute of the node in
  order** (name, string value), then FUN_180820d20. A later change comes through `CMapEntity::vf267`
  0x180898bb0. FillMissingKeysWithDefaults gives env_sky its FGD keys (skyname
  `materials/dev/default_sky.vmat`, tint 255 255 255, brightnessscale 1.0, StartDisabled 0); the other keys are
  not in CS2's FGD and keep the factory values.

## 2. tier0 parsers and the resource name [D]

`lib/strtools/valve-number.ts`, `resource-name.ts`; each function disassembled from tier0 20261124:

- **V_atoi** (0x18000a8e0 → 0x18000a730): skips ' ' and '\t', one '-' / '+', "0x"/"0X" hex, a `'c` literal, else
  decimal; stops at the first other byte; 64-bit, the caller keeps eax.
- **V_atof** (0x180018bf0), **V_atofloat32** (0x180018bd0, cvtsd2ss): skips 9..13 and ' ', one sign, hex, `'c`,
  decimal digits with each '.' moving the fraction mark, then 'e'/'E' + V_atoi of the rest multiplies by
  10^exp (exp ≠ 0), and only then the value is divided by 10 per digit after the mark.
- **V_GetFileExtension** 0x180013780, **V_IsAbsolutePath** 0x180014830 (a letter + ':', two leading slashes,
  leading "vpk:" prefixes not followed by "ugc:").
- hammer **FUN_18139f930** (resource name): FixupResourceName FUN_18139ed20 (illegal: absolute, leading '/', no
  extension; else lower case A–Z, '\' → '/', repeated '/' dropped, V_RemoveDotSlashes when a '.' or ':' comes
  before the extension's dot) and the extension token FUN_18139ebd0 (lowered, cut at the first '_', ≤ 8 bytes).
  vf15 takes the handle only when the name is non-empty and the token is `vmat` (0x74616d76).
- **V_RemoveDotSlashes** (tier0 0x1800137f0, `lib/strtools/remove-dot-slashes.ts`), in place:
  1. Repeated separators collapse; a leading one stays and the scan starts after it.
  2. "./" goes at the start or after ':', '\' or '/'; a trailing "/." is cut when the string is longer than 2.
  3. ".." walks back over the segment before it. A separator is '/', ':' or '\' (bit mask 0x200000000801).
     A ':' just before the ".." fails the call, and the buffer is left as it was.
  4. A ".." that cannot collapse becomes the new base, and so do variable segments: `$(…)`, `${…}` (nested; a
     NUL inside ends the pass), `$name` and `%name%`. Nothing before the base is eaten.
  5. Every separator becomes the one given (FixupResourceName passes '/').

## 3. vf2: the scene objects [D]

`CSkyboxHelper::vf2` 0x1807f71b0, per render pass, only while +0x9c (CBaseHelper vf16 keeps it equal to vf43):

1. The sky object: `g_pSceneSystem` vf 0x138 (material +0xa0, the helper's world) → a scenesystem
   `CSceneSkyBoxObject` (CSkyBoxObjectDesc vf23 0x1801557e0: 0x110 bytes, tag +0xc4 = **0xe5fd3c88 =
   murmur2("SkyBox")**, defaults tint 1 1 1, fog type 1, angles −25 −35 25 35). It gets +0xd0 = the material
   (null releases it), **+0xe8 = tint × brightnessscale** (float), +0xf4 = fog type, +0xf8..+0x104 = the four
   angles; flag 0x1000000000000000 (hidden, as the grid toggle uses it) set by StartDisabled, cleared otherwise;
   **flag 0x100000 (SelectionStencil) when the node is selected** (node+0x1f0 ≠ 0, FUN_18081fe90 →
   FUN_180865560). Its transform: the render context's matrix stack top × the node's world transform (vf 0xa0);
   FUN_18143f1a0(…, 1) wraps it in a render-list entry that owns it.
2. With a +0xa8 material, a second object: the same values with the lighting-only tint, no selection flag, and
   **tag +0xc4 = 0x881ee9e = murmur2("SkyBox_LightingOnly")** (client's C_EnvSky sets the same at 0x18028217e).
3. A non-empty targetname is copied to +0x108 of the second object when there is one, else of the first.

## 4. Which views draw it [D]

- `CMapView::SetupRenderLayers` attribute `rendersky` (0x987b4595) in 0x1801773f0: render mode 0 → 0 (the early
  branch zeroes every attribute); view type 5 → 1; view type 3 when vf 0x20 (0x18016b370 `render mode == 0`) is
  false and (render mode ≠ 9 or sub-mode 2) → the view's **Draw Skybox** byte +0xcb; else 0. The ctor 0x18016d3b0
  writes 0x01010101 at +0xc8, so Draw Skybox starts on.
- The **"Sky"** and **"HammerSelectedSky"** layers (client.dll 0x1811d63e0, §5) filter on tag 0xe5fd3c88; no layer
  Hammer's views get takes 0x881ee9e, so a Hammer view draws only the first object.
- **ToggleSkybox** (PaneContainer, label "Draw Skybox", Display Options submenu): handler 0x1801ee010 flips the
  byte, `view(+0x58 → +0x48)+0xcb = !+0xcb`; the QAction's slot is OnToggleSkybox(bool) 0x181464d50, and the next
  handler, 0x1801ee040, does the same for +0xcc. Browser: `ViewState.drawSkybox` (unset = on),
  `draw-skybox-commands.ts`, and the checkable item in `DisplayOptionsMenu.tsx`. The submenu lists the other CS2
  items from hammer.json but leaves them disabled.

## 5. The draw: CSkyBoxObjectDesc vf1 and sky.vfx [D]

scenesystem 0x180154fb0: nothing without a material (or the view's override at view+0x6e0, which only its constructor 0x1800c6f90 and its release
0x1800c6d70 write in scenesystem, both null [D 2026-12-24]).
Attributes: **SkyWsToOs** 0xfba7d427 = FUN_18049b6d0, the transpose of the object's world 3×3 (columns as rows),
row 4 (0, 0, 0, 1); **SkyTint** 0x99e6002a = (+0xe8, 0). Dynamic combo **D_FOG_TYPE** 0x83cb90d6 = +0xf4 & 0xff.
Fog type 2 only: **D_MIN_ANGULAR_FOG** 0x85e23571 = 1 with `g_flFogMinDotStart` / `End` (0x901d9b63 / 0x511bf777)
= sin(+0xf8°) / sin(+0xfc°) when both angles are above −90; always `g_flFogMaxDotStart` / `End` (0xd827d47a /
0x1fa29672) = sin(+0x100°) / sin(+0x104°) (× 0.017453292, V_sinf). Names resolved by MurmurHash2.

sky.vfx (thumbsrv `/shaderinfo?name=sky`, `/shader?name=sky&combo=…`; offsets from the SPIR-V):

- Combos: VS S_LIGHTING_ONLY; PS S_MODE_TOOLS_SHADING_COMPLEXITY, S_TEXTURE_FORMAT, D_FOG_TYPE 0..2,
  D_MIN_ANGULAR_FOG (requires D_FOG_TYPE == 2), D_QUAD_OVERDRAW. Variables: g_flBrightnessExposureBias and
  g_flRenderOnlyExposureBias are `pow(2, x)` expressions, g_flRotation, g_flHorizonOffset (defaults 0),
  g_vTint and g_matSkyWsToOs attributes.
- VS: position = camera + vPositionOs × (PerView 0x178 + 0x17c), out = normalize(SkyWsToOs · (vPositionOs, 0)).
- PS: n = normalize(in); r = g_flRotation × 2π; c = cube(normalize(n.x cos r − n.y sin r, n.x sin r + n.y cos r,
  n.z + g_flHorizonOffset)); c = max(c × both biases × g_vTint, 0); then
  - D_FOG_TYPE 1: mix(c, g_vFogColor (0x1f0), saturate(min(g_flFogMaxDensity 0x204,
    pow(saturate(|n × g_flFarPlane 0x17c| × g_flInvFogRange 0x200 + g_flNegFogStartOverFogRange 0x1fc),
    g_flFogExponent 0x208)))).
  - D_FOG_TYPE 2: mix(c, g_vFogColor, 1 − saturate((n.z − maxStart) / max(0.001, maxEnd − maxStart))), and with
    D_MIN_ANGULAR_FOG the min of that and saturate((n.z − minEnd) / max(1e−4, minStart − minEnd)).

**The mesh** (scenesystem 20261124): CSceneSystem init 0x1800c07e0 → CreateStaticShape 0x1800be870
("scenesysBox") fills CSceneSystem +0x19b8 = 0x1809214d8 (vertex / index counts), +0x19c0 (vertex buffer) and
+0x19c8 (index buffer), which vf1 draws.
- The 8 float3 corners are at 0x1805ec900: ±0.5. The 7th argument, the scale flag (r12b = 0), is clear.
- The 36 u32 indices are at 0x1805ec960, 1-based: 1 3 2, 1 4 3, 1 5 8, 1 8 4, 2 3 7, 2 7 6, 1 2 6, 1 6 5,
  3 4 8, 3 8 7, 5 6 7, 5 7 8.
- The VS scales the box by near + far around the camera, and the direction is normalised per corner.

**Render state** (VRF VfxRenderStateInfoPixelShader, the same for every pixel combo): cull none, depth test
LessEqual, no depth write, no blending.

**The sky layers** [D 2026-12-23, client.dll 20261124]. Hammer's views do not run scenesystem's own pipeline
(CRenderingPipelineForward 0x1800babc0): csgo's gameinfo has `RenderPipelineAliases { "Tools" "CSGO" }`, so they run
client.dll's CRenderingPipelineCsgo, AddLayersToView 0x1811dd410. (Until 2026-12-23 this section described the Forward
pipeline's "Sky" layer, with a camera of its own at near 1 / far 1000. No Hammer view has that layer.)
- Gate: `rendersky` ≠ 0 (0x1811dd857 → [rbp-0x5f], tested at 0x1811dedeb) and view attribute 0x72d3f5e0 = 0 (hammer and
  scenesystem never name it). Both layers come after the opaque layers, before the decals and the water (SHADERS.md §7.10).
- **"Sky"** (0x1811dee8e): only when the 3D skybox layer 0x1811d21a0 drew nothing (its return value, `sil`). Excluded
  flags +0x488 |= 0x100000 (SelectionStencil), so the selected skies are left out. Its material override (+0x6e0) is the
  view's attribute 0x8208b76f, which hammer never sets.
- **"HammerSelectedSky"** (0x1811def2e): only with view flag 0x10 (view vf 0xc8). Hammer's SetupRenderLayers sets that
  flag on both of its views (0x180173df6: 0x12, or 0x212 in render mode 0, plus 0x100 for view types 0..2). Required
  flags +0x480 |= 0x100000: it draws exactly the selected skies, over the others, also when a 3D skybox drew.
- Both through **0x1811d63e0**: the view's viewport is copied and its min depth (+0x14) and max depth (+0x18) are both
  set to 1.0; layer +0x48 |= 0x403801; tag +0x6dc = 0xe5fd3c88; colour and depth targets are the main layer's.
- No frustum override (layer vf4) is set, so the box uses the **view's camera**: g_flNearPlane + g_flFarPlane of the view
  around the eye, and fog type 1 measures with the view's far plane.
- **Result:** every sky pixel has depth 1.0. LessEqual against the cleared 1.0 lets it show only where nothing wrote depth.
  It never covers world geometry, whatever its distance. sky.vfx's rasterizer state has DepthClipEnable, so the box is
  still clipped by the view's planes first.

The gather 0x1800f3b10 compares the object's tag +0xc4 with +0x6dc only while layer bit 26 (0x4000000) is clear, checks
the required flags at +0x480 and the excluded flags at +0x488, and ORs 0x1000000000000000 (hidden) into the view's
exclusion mask (0x1800f5496). CSkyBoxObjectDesc's vtable is 0x1805f6508; its sort key vf 0x60 (0x1800369a0) returns the
key unchanged.

**Selection:** Hammer's stencil-layer helper 0x180173970(name, ref, flag, tag) ORs 0x1000000 into +0x48 and the
flag into +0x480. Tag 0 sets +0x48 bit 0x4000000, which means any tag. SelectionStencil (ref 5) and
SelectionStencilNoDepth (ref 6) pass tag 0 (r9d = edi = 0), so a selected sky object (flag 0x100000) is drawn into
both stencils whether or not the view draws the sky. The outline then tints the sky like any selected object.

**Several skies** (`sky-order.ts`) [D 2026-12-23]:
- **Sort.** Flags 0x403801 have bit 0, so FUN_1800ed4c0 picks **Fullsort** (0x18010c730; leaf 0x18010f4e0), which compares
  the int key at +0x58 first, ascending.
- **Key.** The gather computes it because layer bit 1 is clear and +0xb48 is 0: (√distSq + the object's extra +0x440) ×
  100, capped to int. It is inverted (0x7fffffff − k) only when layer bit 36, layer +0x480 bit 1, or the object's flag
  bit 1 without bit 0 is set; none is here (CreateSkyBoxObject passes flags 0). vf 0x60 returns it unchanged.
- **distSq is the same for every sky.** CreateSkyBoxObject (CSceneSystem vf 0x138 = 0x180155aa0) writes the world bounds
  ±100000 (0x1805f64e0 / 0x1805f64f0) into the cull record (vf 0xe0 = 0x1800d5410). Hammer's container sets the
  transform (0x1814420b0) and calls the desc's vf 0x70 to follow it, which is empty (0x18001c240) for skies.
- **The creation counter** therefore decides: a global float, + 1 per CreateSkyBoxObject (0x180923edc), stored at extra
  +0x440. The sky object made last is drawn last, and the last one shows (same depth, no depth write).
- **When an env_sky gets a new object.** Every rebuild of the helper's render registration runs vf2, which creates one.
  The helper's vf 0x200 (0x180820210) marks it dirty. CMapNode::vf236 InvalidateRender 0x180855eb0 calls that on
  every helper: after a selection change (0x18086bf70), a transform change (vf16 0x180851500), a visibility change (vf193
  0x180854980), a changed `rendercolor` or `renderamt` (CMapEntity::vf267 0x180898ba0). vf15 calls it itself for each key it
  handles, `targetname` left out. SetKeyValue notifies only when the value differs case blind (0x18083e420).
- So selecting and deselecting an env_sky, or editing it, makes it the one that shows.
- **Hammer's side.** CSkyboxHelper::vf2 hands its objects to the binding's CSimpleSceneObjectContainer list
  (0x18143f1a0 → 0x1814470d0). Destroying a container deletes its object (container vf4 0x18143f370 → scenesystem
  vf 0x80).
- **Browser.** A counter per session; an env_sky takes the next number whenever one of the changes above happens to it.
  Several made in one update take node order.
  Hammer's load updates the bindings in parallel, so in Hammer the order among them is a race [D 2026-12-10]:
  CToolScene::UpdateDirtySceneObjects 0x181444750 runs the dirty bindings one by one (0x181444220) only when
  CToolScene +0xe0 is 0; else the CParallelProcessor job 0x181443d50 (thread pool vf 0x98, the main thread joining,
  one binding per claim when there are few) runs 0x181444010 on each: a binding whose registration flags (+0x18)
  have bit 2 is pushed onto a list for afterwards (the bakeresource helper 0x1807d2ee0 and the ortho volume helpers
  0x180b675e0 set it; CSkyboxHelper's registration keeps the CBaseHelper ctor's 1, 0x18081f5f0 → 0x18141fff0), the
  rest run 0x181444220 → the renderable's vf0 (CSkyboxHelper vf2, which creates the sky object) on whichever thread
  claims them. +0xe0 is the ctor's third argument (0x181442520); the map document's scene (0x180876bc0) passes
  CommandLine()->vf 0x50(token 0x6a97085a, 1) != 0, so the job is parallel unless that parameter turns it off.
  The port's node order is one possible outcome and stays.

**Browser** (`SkyboxSky.tsx`, `view-sky.ts`):
- It draws the SkyBox object that shows (above) on the scenesysBox mesh (`SKY_BOX_VERTICES` / `SKY_BOX_INDICES`), with
  sky.vfx's VS and render state and the view's camera: world matrix = translation to the eye × scale near + far of the
  view, g_flFarPlane = the view's far plane. The draw runs under `gl.depthRange(1, 1)` (`SKY_DEPTH_RANGE`), the layer's
  viewport.
- The draw order is renderOrder 0.25: after the opaque world, before the grid and the tool layers.
- The pixel program is the one above, with all fog combos as uniforms (one program, linked through compileAsync),
  and the view's own encode (view-encode.ts: tonemapped in the lit modes, sRGB otherwise).
- An edit asks the 3D views for a whole redraw only when a value that draws the sky changed (`skyLook`): a rename, a move or a
  hide elsewhere gives the node new objects and the same image.
- The per-view fog block is 0, because no fog controller is ported. So fog type 1 leaves the colour, and type 2
  blends toward black.
- When the env_sky is selected, a colour-less copy of the box sits on the pick layer under its node group, so the
  selection outline's stencil passes take it.

**The selection stencils** draw the same object in Hammer's own stencil layers (hammer 0x180173970), with the view's
camera and viewport [D 2026-12-23]: the function and its callees 0x1801733a0 / 0x1801730f0 never call the layer's vf4 (the
frustum override, 0x1800c72a0) or write +0x8b0, SetupRenderLayers 0x180173d60 does not either on the four layers it
gets back, and the viewport it passes is the [rbp-0x20] of all its layers. So the stencil box is near + far of the view
around the eye, at its own depth.

**No reversed depth.** CSceneSystem +0x2a50 comes from IRenderDevice ("RenderDevice003") vf 0x540 (0x1800e5eb4). In
CRenderDeviceDx11 that is 0x180039400, which returns +8. The device's vf 0x7d8 (0x18003af90) sets +8 at 0x18003d047:
GetGameInfoBool("RenderSystem/UseReverseDepth"), default the value of "RenderSystem/Use32BitDepthBuffer", whose own default
is 0. Neither key is in game/csgo/gameinfo.gi (or in core's), so the depth is the plain [0, 1] one, cleared to 1.0
(+0x1688, 0x1803fceb4).

- An orthographic view gets no sky: `rendersky` is 1 only in view types 3 and 5.
- Render mode 8 (Asset Tag View) sets rendersky and draws it here too (`viewRendersSky`, Scene.tsx). The GPU modes set it as well,
  but their menu items are disabled in CS2's Hammer.

## 6. The 3D skybox layer: not in the port, what has to be built [D] (2026-12-24)

Draw 3D Skybox (0x1801ee040, view +0xcc, on by default) only switches this layer, so its menu item stays disabled until the
layer exists. Hammer side, SetupRenderLayers 0x180173d60 at 0x180174fa5–0x1801751eb:

1. Condition: view field +0x84 == 5; or +0x84 == 3, vf 0x20 false and (+0x88 != 9 or +0x90 == 2), with
   Draw Skybox (+0xcb); then +0xcc and a map document.
2. The skybox map: 0x180a26020(world + 0x6b8) walks the CExternalMap list and takes the first of type 1 (`skybox_map`
   helper of skybox_reference) or one 0x180a9d1f0 accepts; nothing when the game setting 0x18097c230 is set.
   `sessionSkyMap` (LIGHTS.md §12) already finds this map for the fog. CExternalMap vf1 0x180a9cf20 loads it.
3. The placement: origin 0x180a9cd60 (+0x16c0), angles 0x180a9cbf0 (+0x16d0), sky_camera origin +0x16e0, scale +0x16ec →
   SceneUtils vf 0x178 makes the sky view; 0x180a9cda0 lists the map's scene worlds for the view.
4. View attributes, only with at least one world: 0x8cd2032 = 1, 0xaa7a6a35 the sky view, 0x1e961ef the world count,
   0x821e2402 the worlds, 0x64a9813a = sky_camera origin − origin / scale, 0xadf5a2d2 the angles; then the fog 0x1808862e0
   with the sky flag (LIGHTS.md §12).

Client side: 0x1811d21a0 (20261124) reads those six and draws the layers before the map's; its return value stops the 2D
"Sky" layer (§4). It scales the view's matrix by the sky view's scale (+0x408) about 0x64a9813a turned by 0xadf5a2d2.

In the port this is a feature of its own: load a second .vmap as a read-only document with its own scene (nodes, lights,
probes, instances), draw that scene per 3D view with the camera of step 3 and its own depth range before the map, feed it
the Sky* fog values that LIGHTS.md §12 computes, and stop the 2D sky as §4 says.
