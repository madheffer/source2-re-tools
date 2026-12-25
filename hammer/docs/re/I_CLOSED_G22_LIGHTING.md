# G22 lighting: [I] items closed (2026-12-16)

Area: lighting (materials, map-lights, toolscene-lighting, lib/lights and their docs). Branch `i-items-g22-lighting`.
Binaries: scenesystem_20261124.dll, rendersystemdx11_20261124.dll, client_20261124.dll, pet_20261124.dll,
hammer.dll 20261112 (Ghidra / ReVa), csgo_complex's compiled programs (shaders_vulkan_dir.vpk, through thumbsrv
`--shader-src` and VRF).

Result: **9 items closed with nothing left inexact** (1–5 in ac1d4ee / 6c12762, 6–7 in dd5d5d4, 8 in 74e277f + 3702d64, 9 in 2dc17fa). The goal was 10.
The items that were tried and not closed are listed below with the reason for each.

## Closed (9)

| # | item (file:line as it was) | result |
| --- | --- | --- |
| 1 | `features/materials/engine-textures.ts:71` wellknown_one_16bit_1x1 `[I: R16, so G, B read 0 and A 1]` | D16 texel at depth 1.0; the one reader gathers red only |
| 2 | `features/toolscene-lighting/lighting-images.ts:39` 0x79a0.w = record +0x1c4 `[I: 1]` | 0 |
| 3 | `lib/lights/barn-record.ts:51` m1 `[I] the inverse projection` | inverse projection × identity, exactly |
| 4 | `features/map-lights/barn-shadows.ts:22` alignment 4 `[I: view +0xef9c]` | quantization 64, min max(0x2c, 64) = 64 |
| 5 | `features/map-lights/csm-pass.ts:22` barn shadow views' raster bias `[I: description fields read for the CSM views only]` | the same 0 units / slope 2.13 / clamp 0, from the description constructor |
| 6 | `config/tools-vis-modes.ts:5` the attribute names of the extra keys `[I]` | they bind no shader variable: the programs keep 8 / 1 / 0.9; the dead names are gone |
| 8 | `features/map-lights/barn-shadows.ts:29` per-light resolution hysteresis (not ported, first-frame size) | ported: 3x jump, 0.85 s delay, ±0.33 band; Hammer's dynamic path proven |
| 9 | `features/toolscene-lighting/lighting-images.ts:73` m4 record +0x1b8 `[I: 1]` | 1, proven for map suns (+0x1b0 bit 0x20) and rig suns (+0x70 FLT_MAX); PET_LIGHTING.md §5 |
| 7 | `features/materials/material-values.ts:26` g_bHighlightDeprecated `[I: default]` | map views: ToolsVisMode <= 1 && HighlightDeprecated (1); other views 0 |

### 1. wellknown_one_16bit_1x1

- Functions: scenesystem 0x1800c07e0 (well-known texture setup, line 940: `FUN_1800bff60(…, "wellknown_one_16bit_1x1")`),
  0x1800bff60 (data `(short)(value * 65535)`, a 1 × 1 × 1 description with one mip, image format dword = 40, flags 9;
  device vf 0x198), 0x1800bfce0 (the RGBA8888 textures put 0 in the same slot); rendersystemdx11 format table
  0x18042d470 (0x18-byte entries indexed by format + 1, 0x180090b52 `lea r15, [fmt*24 + 0x18]`): entry 41 is "D16"
  (2 bytes, 16 depth bits).
- Hammer: the texture is a D16 depth texel at 1.0. Its one reader is PerViewConstantBufferCsgo_t slot +80
  (DynamicAmbientOcclusionDepth). In csgo_complex's forward pixel program that slot (SPIR-V member offset 0x50,
  `_m5`) is only `textureGather(…)` (HLSL `GatherRed`) against g_sCookieSampler, so only the red channel is read.
- Port: the value `[1, 0, 0, 1]` was right; the comment now names the format and the reader. Test
  `features/materials/engine-textures.test.ts`.

### 2. Toolscene sun 0x79a0.w

- Functions: scenesystem 0x1801af7b0 (line 278: `uStack_100c0 = CONCAT44(rec + 0x1c4, rec + 0xd4)`, rec = view
  +0xebd0); record init 0x18019de90 (+0x1b8 1, +0x1bc 1, +0x1c0 1, **+0x1c4 0**, +0x1c8 1); gather 0x18019fe30 (writes
  +0x1c4 only in the fog block, which needs view +0xe53b and light attribute 0x1776771 ≠ 0); the toolscene light path
  toolscenenodes 0x180235450 → 0x180231f60 → scenesystem vf 0x130 0x1800cff50 case 2 writes 0x230dbc02, 0x68bf6d75,
  0x33c70d35, the sky attributes, 0x7506b3e2, 0x871db7be, 0x5a65b71 and never 0x1776771 (0x18024cbc0, which does, is
  reached only from the component paths 0x180223d40 / 0x1802410a0 / 0x18024c530). The sun's record is a gathered list
  record (0x1801a7fd0 → 0x1801a7b10 and the CSM 0x1801a5c00 line 1528 copy one into +0xe590).
- Port: `b.vec(0x79a0, [...l.sun.color, 0])` (was 1). The map view already wrote 0. Test: `scene-light.test.ts`
  asserts w = 0.

### 3. Barn record m1

- Functions: scenesystem 0x1801b14b0 (`FUN_1804983c0(out + 0x40, dest, C)` → param_3[8..15]); C = DAT_1805fe7b0
  (reverse-z: row 3 z = −1, w 1) when DAT_180922570 ≠ 0, else DAT_18066f400 = identity (read from the image; all
  10 references read it, none writes). DAT_180922570 = CSceneSystem +0x2a50, zeroed in the ctor 0x1800e2d30, set at
  0x1800e5ec3 from render device vf 0x540 (rendersystemdx11 0x180039400 returns device +8). Device +8 is written in
  rendersystemdx11 0x18003af90: `GetGameInfoBool("RenderSystem/UseReverseDepth", GetGameInfoBool("RenderSystem/Use32BitDepthBuffer", false))`.
  CS2's csgo/gameinfo.gi RenderSystem block has neither key.
- Port: m1 = the inverse projection (a product with the identity is exact). Comment names the chain; the header no
  longer calls m1 unwritten. Test: `barn-record.test.ts` (m1 bit-equal to the description's inverse).

### 4. Barn shadow resolution: quantization and minimum

- Functions: scenesystem 0x1801a1030 (`uVar7 = max(0x2c, view +0xef9c)`, size = `ROUND(s · (k · base − uVar7) +
  uVar7) & −(+0xef9c)`, then max with uVar7); 0x18019ef41 (+0xef9c = `FUN_18004d390(view attrs, 0xd2a43f53,
  convar)`, rounded up to a power of two); convar registration 0x1800106b0
  (`lb_dynamic_shadow_resolution_quantization`, type 4 int, default 0x40); base 0x1800105f0 (float 1024).
  0xd2a43f53 occurs as an immediate only at its reader (searched every dll in tools/re/binaries), and no key of
  csgo / core / csgo_lv gameinfo*.gi hashes to it (the gameinfo keys that become view attributes do:
  ShadowAtlasWidth 0x6898c5d1, ShadowAtlasHeight 0x3997bddd).
- Also from the same read: k = 1 when record +0x1cd == 1, else 0.5. +0x1cd = light attribute 0xfd982dcb (gather
  0x18019fe30 line 253, default 1), which Hammer sets to the light's piece count: CBarnLightHelper vf78 0x1808067f8
  sets 1; CRectLightHelper (0x18080954c) and COmniLightHelper (0x18080c0a3) set their split count.
- Port: `shadowResolution(size, pieces = 1)`: float32, min 64, `& −64`, k from the piece count. Only light_barn
  reaches it in the port (the frustum test; light_rect / light_omni2 keep the unsplit box description and are drawn
  unshadowed, the omni [I] of LIGHTS.md §9), so pieces = 1, CBarnLightHelper's value. Test `features/map-lights/barn-shadows.test.ts`.
- Not part of the item and still open ([O] in LIGHTS.md §9): the function's per-light hysteresis
  (`lb_dynamic_shadow_resolution_hysteresis` / `_delay`, the per-light cache) is not ported. The port uses the size
  a light gets on its first frame.

### 5. Barn shadow views' raster bias

- Functions: scenesystem 0x1801a5030 (the barn light's shadow description, from the light list 0x1801a3980) builds
  `local_728` with the description constructor 0x1801585f0 (+0x65c = 0, `param_1[0xcc] = 0x400851ec` = +0x660 2.13
  and +0x664 0) and never writes those offsets; 0x1801a4ea0 copies the 0x6d0-byte description into the view list
  (0x180569120); FUN_1801a5690 (the OBB planes, under a convar and flag 0x100) writes only +0x470..+0x5e4. The CSM
  path 0x1801a5c00 sets the same values inline (line 804) and copies its 0x6d0 bytes the same way (line 1397).
- Port: unchanged values (`slope: SLOPE_BIAS`, `units: 0`); comment cites the chain. Test in `barn-shadows.test.ts`.
### 6. Tools Visualization extra keys (dd5d5d4)

- Binding rule: materialsystem2 0x1800b0310 reads each variable's `m_pSourceString` into the record (+0x88) and stores
  its token MurmurHash2-lowercase(m_pSourceString) (0x180007f20, seed 0x31415926) at +0xc8; the attribute lookup
  0x18002b224 matches on +0xc8. csgo_complex's KV3 variable table (pc and vulkan vcs, dumped raw) has
  m_pSourceString = the variable's own name for every `__Attribute__` variable. No prefix stripping exists.
- Hammer 0x18144abf0 sets each toolscenevismodes key under MurmurHash2-lowercase(key) (toolsVisMaxLightingComplexity
  0xb43d0b6d, toolsVisHeightTint 0x6a2421bb …). The shader's tokens (g_fToolsVisMaxLightingComplexity 0x740d2c5b,
  g_fToolsVisMaxHeightRange 0x34fef503, g_fToolsVisHeightTint 0xe2362faf) occur as an immediate in no dll of
  tools/re/binaries, game/bin/win64 or csgo/bin/win64, and the names occur as strings in none. The CS2 pipeline's copy
  (client 0x18120508e .. 0x1812053d5, taken when gameinfo RenderingPipeline ToolsVisModes is 1) writes only
  g_nToolsVisMode 0x50e7f81d = ToolsVisMode 0xc6767b23 and g_bHighlightDeprecated 0x1aafb06b. So in Hammer the extra
  keys reach no material and the programs read their defaults (8, 1, 0.9; the ToolsVis PS uses them at
  `saturate(n / g_fToolsVisMaxLightingComplexity)` and the height ramp).
- Port: `attrs` stays as data (the menu); `toolsVisAttributes` no longer hands them to materials. The old names
  (`g_nToolsVisMaxLightingComplexity` …) existed in no shader, so the picture is unchanged; the code now says why.
  Tests: `config/tools-vis-modes.test.ts`, `features/tools-vis/mesh-streams.test.ts`.
- Note to the coordinator: the brief's premise (a separate attribute field per variable) does not hold for this
  build; the values were already doing nothing, and doing nothing is what Hammer does.

### 7. g_bHighlightDeprecated (dd5d5d4)

- client 0x18120508e reads view attribute HighlightDeprecated 0x3a2b6e77 into [rsp+0x78]; at 0x1812053b8:
  `g_bHighlightDeprecated = (ToolsVisMode <= 1 && HighlightDeprecated != 0) ? 1 : 0`.
- Hammer's map view sets HighlightDeprecated = view +0xce every frame (0x1801773f0), +0xce from g_HammerSettings
  +0x102 "HighlightDeprecated", default 1 (0x180848e30). ModelDoc / PET views don't set it, so they get 0.
- Port: `mapViewToolsVis(mode)` in config/tools-vis-modes.ts gives both variables; TOOLS_VIS_FULLBRIGHT (map views'
  fullbright and unlit-map path) and every map ToolsVis mode use it. VIEW_ATTRIBUTES keeps 0 for the views without the
  attribute (ModelDoc files untouched). The Display Options toggle (outside this area) is unported, so the setting's
  default 1 applies. Test: `config/tools-vis-modes.test.ts`.

### 8. Barn shadow resolution hysteresis (74e277f)

- The gate: FUN_1801a1030 runs the dynamic size when !view +0xe53f, or when [view +0xf3e8] +0x67 and
  lb_timesliced_shadows_dynamic_size (1). +0xf3e8 is the view's factory (ctor 0x18019cd40 `param_1[0x1e7d] =
  param_2`), the CLightBinnerGPUFactory (RTTI, vtable 0x1805fe320) created by 0x1800e5a00 when gameinfo
  SceneSystem/GpuLightBinner is 1; its ctor 0x1801c2030 sets +0x67 = GetGameInfoBool("SceneSystem/
  DynamicShadowResolution"), "1" in CS2's gameinfo. So Hammer runs the dynamic size (the port's formula is right) and
  its hysteresis. (+0xe53f is set in Hammer too: gameinfo Hammer TimeSlicedShadowMapRendering 1 → g_HammerSettings
  +0x3b8 +0x9c4 (0x18097d300) → view attribute 0x5afedc1f (0x180174ed0) && lb_time_sliced_shadow_map_rendering_enable
  1, 0x1801a82b5; it only selects which test applies.)
- The hysteresis (0x1801a132d..0x1801a140e): entry {stored, current, time} at the light scene object +0xe0 (the
  per-frame set view +0xe218 holds keys only, FUN_1801d2a90; the entry lives with the object). Time = view +0xef48 =
  Plat_FloatTime() at view begin (0x1801a81cc). A fresh entry stores the size. If time differs from the entry's: over
  3x or under 1/3 → replace; else after lb_dynamic_shadow_resolution_delay (0.85, 0x180010830) when outside
  ±lb_dynamic_shadow_resolution_hysteresis (0.33, 0x180010770) → replace; replacing writes the time. Current = the new
  size. The light draws at the stored size.
- Port: `settleResolution` in `barn-shadows.ts`; MapLights passes `performance.now() / 1000` per frame. The entry
  lives as long as Hammer's scene object. Hammer rebuilds that object when the helper's node is invalidated (vf78
  0x1808063d0 → g_pSceneSystem vf 0x128): when the node changes, or for every node on ForceLightsOn (FUN_18013ea50 →
  FUN_180886e90, vf 0x200). A quick-hide or set-hide only turns the object off (SetVisibilityState). So the entry is
  keyed on the record's source node (`MapBarnLight.node`; nodes and instance copies keep their identity while
  unchanged) together with the force flag. A record rebuilt from the same node, as a quick-hide's full rebuild does,
  keeps it (fixed in the follow-up commit; 74e277f keyed it on the record). Tests in `barn-shadows.test.ts`.

## Tried, not closed

| item | why not |
| --- | --- |
| ~~extra keys~~ (closed, item 6; first-pass note kept) | Found: Hammer (0x18144abf0) sets each key of toolscenevismodes.txt as an int (`%d`) and as a float vector (`%f %f %f %f`) attribute under MurmurHash2-lowercase(key). csgo_complex declares `g_fToolsVisMaxLightingComplexity` (default 8), `g_fToolsVisMaxHeightRange` (1), `g_fToolsVisHeightTint` (0.9), all `__Attribute__` floats. The port's names (`g_nToolsVisMaxLightingComplexity`, `g_flToolsVisMaxHeightRange`, `g_bToolsVisHeightTint`) do not exist in the shader, so today those values are dead. Not closed: the engine rule that binds a variable to the attribute named after it without its type prefix (g_nToolsVisMode ↔ ToolsVisMode 0xc6767b23) was not found in materialsystem2; VRF's TypePrefixes list is VRF's own. |
| ~~g_bHighlightDeprecated~~ (closed, item 7; first-pass note kept) | Hammer's map view sets 0x3a2b6e77 = view +0xce every frame (0x1801773f0 line 169), which comes from g_HammerSettings +0x102, "HighlightDeprecated", default 1 (loader 0x180848e30 line 433). ModelDoc and PET don't set it. VIEW_ATTRIBUTES serves every cs2Material, ModelDoc's included (outside this area), and the binding rule above is also unproven. |
| `engine-buffers.ts` 0x148 / 0x160 / alpha scale | The member names (g_vViewportSize, g_vInvGBufferSize …) are in materialsystem2's shader blobs; the writer of these members was not found. |
| ~~toolscene m4 +0x1b8, second pass~~ (closed, item 9: the fade path is skipped for these lights; no bug) | First-pass note kept: The sun is a CDirectionalLightObjectDescGPU (factory vf 0x48): desc vf 0x30 0x1801c2000 sets record +0x1c = 1000 and calls view vf 0x18 = 0x18019f300, which passes 0x1801a1460 the fade as +0x1b8. That fade is 1 unless the light's +0x70 < FLT_MAX. toolscenenodes 0x180231f60 sets +0x6c / +0x70 from fademindist / fademaxdist, and every toolscene_*.vmap light_environment except headlight has −250 / 1250. So the PET sun fades between 1000 and 1250 units of record +0x14 and is dropped beyond. +0x14 for this path (the culler calling desc vf 0x30) was not found. 0x1801a3430 / 0x1801a36f0 put the squared camera-to-origin distance there, but they are different paths. The view's vf 0xc8 bit 7 and the light's +0x1b0 & 0xa0 gate were not settled either. Details: PET_LIGHTING.md §5. |
| toolscene `lighting-images.ts` m4 record +0x1b8 (first pass) | +0x1c0 is closed ([D], attribute 0x89af0fd4 absent → 1). +0x1b8 = 1 − saturate((obj +0x260 − size) · obj +0x264) with +0x260 / +0x264 = 0 (ctor 0x1800cc670). That needs the directional light's screen size to be finite, and it was not proven for an unbounded light. The gate on view vf 0xc8 bit 7, and the 0xf4cb136 / 0xebbff45a overrides in 0x18019fe30, were also not followed through. |
| `tool-scene-pipeline.ts:124` UnlitPostPass depth test, second pass | Traced (2026-12-16), not closed. **The material:** the axes' draw (CToolAxisObjectDesc vf1 pet 0x1803deb80) takes SceneSystem_002 vf 0x1a0 (0x1800c3ad0) slot 3 = CSceneSystem +0x1c40 + 3·8; the system is the static at 0x18091fb20 (ctor 0x1800e2d30, `lea rbp` at 0x1800e2e94), so the slot is 0x180921778, which the built-in material table 0x1800bf0e0 fills from `materials/dev/debug_wireframe.vmat` (slots 0..6: copy_to_backbuffer, downsample, debug_solid, debug_wireframe, debug_wireframe_2d, debug_show_texture, debug_ui). That vmat is tools_wireframe.vfx with F_WIREFRAME 1 (F_UNLIT is not a tools_wireframe feature); the draw asks for mode 0 (vf 0x28 with 0) and sets no attributes. tools_wireframe's static combos follow the features (S_NO_ZTEST ← F_NO_ZTEST, S_TRANSLUCENT ← F_TRANSLUCENT, S_ALPHA_TEST ← F_ALPHA_TEST), so static 0; its pixel render state there (core shaders_vulkan tools_wireframe_vulkan_50_ps.vcs, VRF): depth test on, depth write on, LessEqual, unless dynamic D_NO_ZTEST, which only PET's ToolRender pipeline table (0x1803d14d9 / 0x1803d1b52 / 0x1803d27c0, its own attribute sets) sets. **The layer:** +0x60 / +0xa8 = scratchColor / scratchDepth (0x1803f3b00 → 0x1803f2010 param_4 / param_5); +0x48 / +0x50 (layer flags / clear flags, read in 0x18014a1f0) keep the base ctor's 0 (0x1800c6f90), so no clear. **The gap:** whether scratchDepth holds the scene's depth. The CS2 pipeline gets it as `outputdepth` (0x7052a413, pet 0x1803f2dc0) and AddLayersToView (client 0x1811dd53c..0x1811dd6b0) renders into it only when the view has no MSAA and the sizes match; otherwise it makes intermediate_depth_rt, and what reaches scratchDepth then was not traced. PET's MSAA is ToolFramework2_002 vf 0x108 (or widget +0x630), a tools setting (pet 0x1803f5d80). So the axes depth-test in at least the no-MSAA case; the browser still draws them on top. |
| `engine-textures.ts` compare / cookie sampler states | Global sampler states are bindless indices (`_Globals_.g_sCookieSampler`, `__SetByArtist__` SamplerStateIndex). Their states are not in the vcs variable table, and the engine's table was not found. |
| ~~hysteresis~~ (closed, item 8; first-pass note kept) | Read fully (scenesystem 0x1801a1030): a per-view, per-light entry (view +0xe218 map, entry +0xe0: {stored, current, time}) with time view +0xef48 = Plat_FloatTime() at view begin (0x1801a81cc); a new size replaces the stored one when it is > 3x or < 1/3 of it, or after lb_dynamic_shadow_resolution_delay (0.85 s) when it leaves ±lb_dynamic_shadow_resolution_hysteresis (0.33). Gates: the dynamic path runs when !view +0xe53f, or when [view +0xf3e8] +0x67 and lb_timesliced_shadows_dynamic_size (1); +0xe53f = view attribute 0x5afedc1f (Hammer 0x180174ed0 sets 1 when g_HammerSettings +0x3b8 +0x9c4 = gameinfo Hammer TimeSlicedShadowMapRendering, "1" in CS2, read at 0x18097d300) && lb_time_sliced_shadow_map_rendering_enable (1). So in Hammer the dynamic size (and the port's whole formula) depends on [view +0xf3e8] +0x67, whose writer was not found (ReVa went down; one dword write at 0x18019d303). Not closed. |
| `csm-pass.ts` size cull, second and third pass | The value's reader is still not found. Searched: the description class (ctor 0x1801585f0, +0x18 = 0 by default), the readers of its +0x660 (0x1800ca2e0, 0x1800ca840, 0x1800eea20, 0x1800f62d9), every reference to the 100.0 / 0.01 constants in scenesystem, and the culler-like functions that call 0x18004c390 (0x18008ed90 and others). |
| `csm-pass.ts` size cull, second pass | FUN_1801a5c00 line 1009: description (+0 = local_29d8) +0x18 = sqrt(2 / res²) · 100 · lb_sun_csm_size_cull_threshold_texels, a percentage of the cascade. The port's world diameter equals it if the culler compares 100 · diameter / cascade width; that reader was not found. |
| `csm-pass.ts` atlas rects, size-cull threshold; barn atlas allocator; omni shadows | engine allocator / CFrustum chains (0x1804a9a10, 0x1804a6d80 …) not ported. |
| `scene-lights.ts:35` light bounds | the barn object's bounds come from FUN_18008c5b0 / 0x18008ed90 (FUN_1804a65f0 then the object's AABB); not followed to the end. |
| `light-rigs.ts:54` rig sun direction | pet 0x1803fc880 → 0x18040fe90 → 0x18040f7f0 read in part; the type-2 orientation from m_vDirection not reached. |
| `thumbnail-look.ts` tint | csgo_complex applies g_vColorTint in the vertex program (`mix(1, vertex colour, g_flModelTintAmount) · g_vColorTint`). The PS multiplies the albedo by that. But the thumbnail is the port's own lit-quad stand-in, so closing the tint alone would not make it exact. |

## Checks

- `node --test` on the changed tests: barn-record, scene-light, engine-textures, barn-shadows, tools-vis-modes,
  tools-vis mesh-streams / overdraw-material, materials/*, map-lights/* (71): all pass.
- `npx tsc -p . --noEmit`: clean. `node scripts/check-layout.mjs`: ok.

## Independent check, 2026-12-24

Second check of the closed rows by another agent (branch `recheck-g22`), reading the decompile again.

| # | verdict | read / not read |
| --- | --- | --- |
| 1 | holds | scenesystem 0x1800bff60 (value · 65535, format 40, flags 9), the call in 0x1800c07e0. Not read: the DX11 format table 0x18042d470, the shader's reader |
| 2 | holds | 0x18019de90 (+0x1c4 = 0), the fog block of 0x18019fe30 (attribute 0x1776771 behind view +0xe53b). Not read: 0x1801af7b0, 0x1801a2640, the attribute writers |
| 3 | holds | 0x1801b14b0 to the product. Not read: the writer of DAT_180922570 |
| 4 | holds | 0x1801a1030. Not read: 0x18019ef41, the convar registrations |
| 5 | holds | 0x1801585f0 (+0x65c = 0, +0x660 = 2.13, +0x664 = 0), 0x1801a5030 (no write to them seen). Not read: 0x1801a4ea0, 0x1801a5690 |
| 6 | holds | materialsystem2 0x1800b0310 (token of m_pSourceString at +0xc8), 0x180007f20; hammer 0x18144abf0 (most). All eight hashes named above were computed again and match. Not repeated: the search of the dlls |
| 7 | holds | client 0x1812053b8..0x1812053d5, hammer 0x1801773f0 (view +0xce), 0x180848e30 (default 1) |
| 8 | holds | 0x1801a1030, 0x1801c2030 (+0x67 = DynamicShadowResolution). Not read: 0x1801d2a90 |
| 9 | holds for what was read | 0x18019f300 (fade 1 when +0x1b0 & 0xa0, or +0x70 = FLT_MAX), 0x180231f60 (fademaxdist ≤ 0 gives FLT_MAX), 0x18019de90. Not read: 0x180233d70 and 0x1800cc420, which set the map sun's bit 0x20 |

The rows under "Tried, not closed" were not checked.
