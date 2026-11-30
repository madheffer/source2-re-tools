# CS2 material shaders in the browser (whole-program translation)

Sources: CS2's compiled shaders in `game/csgo/shaders_vulkan_dir.vpk` (`*_vulkan_*_features.vcs` + `_vs` /
`_ps`), decompiled with VRF 20.1 (`ShaderSpirvReflection.ReflectSpirv`, SPIRV-Cross GLSL backend) by
`tools/thumbsrv --shader-src` (ShaderDump.cs), and the SPIR-V itself. Tags as in the other files: [D] read
from the binaries, [I] inferred, [O] open.

## 1. Approach

The editor draws a model material with CS2's own vertex and pixel programs, translated **whole** to GLSL ES
3.00 by `web/src/lib/cs2-shader/` (translate.ts): every statement runs, the lighting and the engine's per-view
work included. Only the bindings change. ZE Browser's generator (`D:\ze browser\tools\cs2mat`) cut out the
material half and handed it to three's lighting; that is not done here.

- `thumbsrv /shaderinfo?name=` (combo arrays, the .vfx combo / rule lines, the variable table) and
  `/shader?name=&combo=[&vcombo=]` (the programs of one combo: GLSL + SPIR-V base64) serve the programs;
  `/material?path=` serves every parameter of a material (ShaderService.cs, MaterialData.cs). The vite dev
  server proxies the three.

## 2. Buffer layouts [D]

- VRF names unnamed struct types `_<SPIR-V id>` and members `_m<index>`. The compiler **strips members a
  program does not read and renumbers the rest**, in top-level buffers and in nested record structs alike
  (csgo_complex PS s5120: the envmap record `_1753` skips one member between `_m5` and `_m6`). So `_m3` of
  PerViewConstantBuffer_t is a different value per program.
- The SPIR-V keeps each member's `Offset`, `RowMajor` and the arrays' `ArrayStride` decorations
  (spirv-layout.ts). The GLSL text loses RowMajor: the `mat4x3` members of the envmap / probe / light records
  are row-major (48 bytes), `mat4` members of the barn light record and PerViewConstantBufferCsgo_t too.
- Every engine buffer seen is std140 at those offsets; std140.ts inserts float / vec4 pad members so the
  WebGL2 block's std140 layout lands each member on its SPIR-V offset, and pads a record's tail to its array
  stride. One byte image per engine buffer then serves every program.
- `_Globals_` (the material's constants) is **not** std140: csgo_complex VS has `g_vTexCoordXform0` (vec4) at
  offset 156. It becomes plain uniforms by member name (they are named).
- Sizes in csgo_complex PS s5120 d2: PerViewLightingConstantBufferGpu_t 31,952 bytes (envmap records
  128 × 144, probe-volume refs 128 × 96), PerViewLightProbeVolumeConstantBuffer_t 57,600 (400 × 144),
  FireConstantBufferCsgo_t 5,776, PerViewConstantBufferCsgo_t 576, PerViewConstantBuffer_t 432 (PS) / 400 (VS).
  All fit WebGL2's MAX_UNIFORM_BLOCK_SIZE 65,536 (ANGLE D3D11).
- Storage buffers (`g_BarnLights` 480-byte records, `g_CullBits` uint words, `g_instanceBuffer` 32-byte
  records, `g_transformBuffer` mat3x4) become fixed-size uniform blocks (buffers.ts STORAGE_COUNTS).
- Instance record (VS) [D]: `_m0` RGBA8 colour (decoded sRGB -> linear per channel in the VS: the entity's
  rendercolor, alpha = renderamt), `_m1` transform index, `_m5` flags (bits 16-19: 1 = skinned by
  vBlendIndices), `_m7` an alpha scale.

## 3. Textures [D]

Every texture is read through bindless arrays indexed by a constant. Material textures are `_Globals_.g_t*`;
engine textures are indices held in engine buffers (csgo_complex PS: PerViewConstantBufferCsgo_t +68 2D array,
+72 cube, +76/+80/+84/+88/+132/+136 2D; PerViewLightingConstantBufferGpu_t +476 cube array (envmaps),
+31936 shadow depth (compare sampler), +31940 3D; probe volume record +76/+108 3D). textures.ts names them by
buffer and byte offset. Some shaders (generic, csgo_eyeball, csgo_black_unlit) bind named textures instead
(`g_tSsao`, `g_tBRDFLookup`, `g_tLPV_Irradiance`, `g_tEnvironmentMap`, ...).

## 4. Combos [D]

- Static combos map 1:1 to features (`StaticCombo( S_X, F_X )`) except S_SHADER_QUALITY and S_MODE_TOOLS_VIS
  (0..1, the engine's). All 19 model shaders' StaticCombo lines are of these two forms.
- csgo_vertexlitgeneric VS: `StaticComboRule( Requires( S_SHADER_QUALITY, S_MODE_TOOLS_VIS ) )`, PS:
  `Requires( S_MODE_TOOLS_VIS, S_SHADER_QUALITY )`: the quality-1 vertex program exists only with the tools
  visualisation combo. With `S_MODE_TOOLS_VIS=1,S_SHADER_QUALITY=1` every model shader has a vertex program.
  Hammer draws unlit maps with S_MODE_TOOLS_VIS=1 (ToolsVis mode, ToolsVisMode 1 = fullbright), §7.5.
- Census (`thumbsrv --material-census`, 23,967 materials): the 19 shaders model materials use come to 353
  static combos; under materials/models/: vertexlitgeneric 1,865, customweapon 1,082, complex 554,
  environment 335, unlitgeneric 264, environment_blend 131, foliage 88, character 63, weapon 41,
  composite_inputs 36, glass 33, generic 23, simple 10, effects 6, static_overlay 6, simple_liquid 4.

## 5. WebGL2 checks (ANGLE D3D11, RTX 4070) [D]

With `S_MODE_TOOLS_VIS=1,S_SHADER_QUALITY=1,D_BAKED_LIGHTING_FROM_PROBE=1`:
- link: csgo_complex, csgo_simple, csgo_foliage, csgo_glass (csgo_complex: 11 blocks, 16 samplers, first link
  7.3 s: FXC, X3595 "gradient instruction in a loop" warnings);
- over MAX_TEXTURE_IMAGE_UNITS 16: csgo_character, csgo_environment, csgo_environment_blend,
  csgo_simple_2way_blend, csgo_vertexlitgeneric (17-18 samplers);
- not yet: csgo_customweapon and csgo_composite_inputs (screen-space programs, `vPositionSs`: a compositing
  pass, not a model draw), csgo_effects and csgo_static_overlay (the vertex program of the same dynamic
  combo does not feed every pixel input), csgo_simple_liquid and csgo_unlitgeneric (no pixel program for the
  probe combo), csgo_weapon (`layout(early_fragment_tests)`: no WebGL2 equivalent; a discard there keeps
  the depth write).

## 6. Open [O]

- What Hammer's view puts in the engine buffers (unbuilt map: dynamic combo, ambient / probes / cubemaps,
  light entities -> g_BarnLights, the render modes, the worklight, blue noise and BRDF lookup textures,
  fire and wetness state). Needed both for the picture and to know which engine branches (and their
  samplers) the editor never takes: the only exact way under the 16-unit limit.
- The view's post-processing in Hammer (tonemap, exposure) after the forward pass.

## 7. What the engine puts in the buffers (tracing, 2026-11-29)

Tools: the source2-compiler Ghidra project (ReVa) holds `scenesystem_20261015.dll` and `client_20261015.dll`
analysed; addresses below are those builds unless marked live (the installed client.dll, copied to
`tools/re/binaries/staging/client_live.dll`, and `scenesystem_20261124.dll`). Hashed names are
MurmurHash2, seed 0x31415926 (checked: `CsgoForward` in client 0x1801285e0 hashes with that seed).

### 7.1 Material modes [D]

- Every model shader's `MODES` block: `CsgoForward(); RayTrace(); Depth("csgo_depth_only.vfx");
  ToolsVis(S_MODE_TOOLS_VIS); ToolsWireframe("csgo_tools_wireframe.vfx");
  ToolsShadingComplexity("csgo_tools_shading_complexity.vfx");`. So `S_MODE_TOOLS_VIS=1` is the
  **ToolsVis mode**, not every tools draw: the normal lit draw is the `CsgoForward` mode (S_MODE_TOOLS_VIS=0).
  This corrects §4's [I].
- client.dll registers the mode tokens as statics: `CsgoForward` (live 0x1801285e0, hash stored at live
  0x182252690), `ToolsVis` (live 0x180128fb0, hash at 0x1822526c0). The ToolsVis pipeline node
  ("Engine2/RenderingPipeline/ToolsVisModes", 20261015 FUN_181200d80 / live 0x181204b40) returns early
  unless the engine's tools interface (DAT_18279cd50 vf 0xb0 or vf 0xc8) says so; its layer reads view
  attributes 0x7014d059, 0x9c913d36 (names unresolved).
- materialsystem2 sets the system combos itself (string table beside `__SET_BY_FEATURE__`):
  `S_TOOLS_ENABLED`, `S_SHADER_QUALITY`, `S_VR`, `S_MOLTEN_VK`, `S_REVERSE_DEPTH_BUFFER`,
  `S_SUPPORTS_CLIP_DISTANCE`, `S_SUBGROUP_WAVE_OPS`, `S_EXECUTION_REORDERING`, `S_SUPPORTS_DX_11_1`,
  `S_GPU_VENDOR_ID`, `S_GPU_DEVICE_ID`. [O] the value of S_SHADER_QUALITY in Hammer, and how a mode whose
  vertex combo the rules forbid (csgo_vertexlitgeneric VS S_SHADER_QUALITY=1 without S_MODE_TOOLS_VIS) is
  resolved by the material system.

### 7.2 PerViewLightingConstantBufferGpu_t [D] (scenesystem 20261015 FUN_1801af7b0)

The function builds the buffer on its stack (`auStack_17a68`, 0x7de0 bytes per view, 2 views, 3 with
the VR flag at `[param_1+0xf3e8]+0x66`) and uploads it with `param_2` vf 0xf8 (`count, blocks, 0x7de0`).
A member at buffer offset o is Ghidra's stack variable at -(0x17a68 - o). Offsets are the SPIR-V ones of
§2 (csgo_complex PS ToolsVis combo naming in brackets).

| offset | member | value |
|---|---|---|
| 0x00 / 0x10 | [_m0] [_m1] | constants (0.003746, 0.026217, 0.014984, 0.074905), (0.123596, 0.205992, 0, 0) |
| 0x20 / 0x30 | [_m2] [_m3] | shadow atlas texel offsets: (-2u, -u, u, 2u), (-2v, -v, v, 2v), u/v = 1 / the atlas (`[param_1+0xef80]` +0x98 / +0x9c) size, 0 without one |
| 0x40 | (stripped) | 1.0, or 0 when cvar DAT_180923c48 is set |
| 0x50 | (stripped) | RandomFloat(), RandomFloat() per frame |
| 0x58 | (stripped) | 1 / BlueNoise size (view attribute `BlueNoise` = 0x88243422; 256 without one), cvar DAT_1809236c0 / 255 |
| 0x60 | [_m4].xy | cubemap normalisation: (max - 1) / (1 - begin), max - that (lb_cubemap_normalization_max 32, _roughness_begin 0.1) |
| 0x70-0xa0 | [_m5] | sun object (`[param_1+0xebd8]`) attributes 0xe3e2f785, 0xa9844f8b, 0xbf7a0f9a summed (+ a debug flash when cvar DAT_180923c88), then their Rec.709 lumas at 0xa0 (min(a, 0.95 b)). Zero without the object |
| 0xb0-0x120 | [_m6] [_m7] [_m8] | FUN_180050830(view): [O] |
| 0x120 | [_m9] | view attribute 0x8310aef1 (16 bytes) |
| 0x130-0x15c | [_m10]-[_m12] | light binning: words per tile `[param_1+0xf398]` (= _m12.z), tile / slice word bases (`*0xf380`, `0xf38c`, `0xf390`, `0xf394`) |
| 0x160 | [_m13] | tile shift and tiles per row (`param_1+0xf374..0xf37c`) |
| 0x170 | [_m14] | depth slice scale 1 / (FUN_1801b5410 / slices), slices - 1 |
| 0x180 | [_m15] | envmap count (FUN_18019c5d0), log2(size) - 3, log2(size) |
| 0x190 | [_m16] | envmap records, 144 bytes, one per bit of the two envmap bitsets `param_1+0xe498` / `+0xe4b0` (FUN_1801b0fb0: [O]) |
| 0x4990 | [_m17] | light probe volume boxes (≤ 128, `param_1+0xe520`): world-to-box mat4x3, min - 0.1, max + 0.1, 1 / fade edges, the volume's index into PerViewLightProbeVolumeConstantBuffer_t |
| 0x7990 | [_m18] | sun (`[param_1+0xebd0]`): direction +0xa8..0xb0, max(0.04, +0x210); without a sun **(0, 0, -1, 0.04)** |
| 0x79a0 | [_m19] | sun +0xcc..+0xd4, +0x1c4 (colour, [I]); 0 without one |
| 0x79b0 | [_m20] | 16 bytes from table 0x1805fe770 by the sun's +0x1ea |
| 0x7cc0 | [_m30] | bindless index: shadow atlas depth (`[param_1+0xef80]+0x10`, else default texture 0xb) |
| 0x7cc4 | [_m31] | bindless index: a 3D texture (DAT_180925ba8, else default texture 2) |
| 0x7cc8-0x7cd8 | | `[param_1+0xefa0]` (else default 8), `[param_1+0xef88]` (else default 0xb), `param_1+0xe3a8`, FUN_1801c5cf0(envmaps), probe volume count |

So in a map with no light_environment, no light probe volumes and no envmaps the lighting buffer has no
sun (direction (0,0,-1), zero colour), no probes and no envmaps; what light a model then gets is the
barn lights (g_BarnLights, [O]) and whatever FUN_180050830 puts at 0xb0-0x120 [O].

### 7.3 Textures and attributes [D unless marked]

- Engine-bound variables are named by attribute strings in the shader (VRF `StringData`): for csgo_character
  `BarnLights`, `CullBits`, `InstanceBuffer`, `TransformBuffer`, `PerViewConstantBuffer_t`,
  `PerViewConstantBufferCsgo_t`, `PerViewLightingConstantBufferGpu_t`,
  `PerViewLightProbeVolumeConstantBuffer_t`, `BakedLightingConstantBuffer_t`, and object attributes the
  game sets on players (`BloodDefaultColor`, `LastDecalTime`, `FrostState`, `RainExposureToSkyWetness`,
  `SpawnInvulnerability`, `HighlightTimePatch0-2`, `WeaponOcclusion*`, `PlayerOcclusion*`, ...). In Hammer
  nothing sets those, so they keep the variable table's defaults [I].
- `BlueNoise` (0x88243422) is a view attribute (read by scenesystem 0x1801afec9 live). client.dll's
  precache table (live 0x1811ce0f0) lists `textures/dev/blue_noise_256.vtex` [I: the texture bound to it].

### 7.4 AO proxy defaults: lighting buffer 0xb0-0x114 [D] (scenesystem 20261015 FUN_180050830)

Called from FUN_1801af7b0 with the stack slots for 0xb0 (4 × vec4), 0xf0, 0x100, 0x110. Each value is a
convar (value at handle + 0x58), then replaced by a view attribute when the view has it:

| offset | convar (init fn) | default | view attribute |
|---|---|---|---|
| 0xb0 | r_aoproxy_default_light_position_0 (0x180002d40) | normalize(0.816497, 0, 0.57735), w 0 | 0x88efe6bf |
| 0xc0 | _position_1 (0x180002e20) | normalize(-0.408248, 0.707107, 0.57735) | 0xa27ce389 |
| 0xd0 | _position_2 (0x180002f00) | normalize(-0.408248, -0.707107, 0.57735) | (constant at 0x180600cc0) |
| 0xe0 | _position_3 (0x180002fe0) | (0, 0, 1) | 0xd5ecef27 |
| 0xf0 | r_aoproxy_default_light_cone_angles (0x1800030c0) | (0.3, 0.3, 0.3, 1.0) | 0x80b6e6a5 |
| 0x100 | r_aoproxy_default_light_cone_strengths (0x180003180) | (3, 8, 1, 4) | 0x0ae9489c |
| 0x110 | r_aoproxy_default_ambient_strength (0x180003240) | 1.0, max(0.01, ·) | 0x4c9f9d2f |

The positions are normalised (a zero vector stays zero). Hammer sets none of these attributes [I: no
reference in hammer.dll to the hashes].

### 7.5 What Hammer's 3D view draws [D] (hammer 20261112, ReVa :8081)

- **Unlit maps are drawn fullbright through the ToolsVis mode.** CMapView `0x1801773f0` (called from
  SetupRenderLayers `0x180173d60`) takes, for render mode `+0x88` not in {1, 2, 5, 7, 8} (so the default
  "3d All Lighting", 6), the fullbright path when the General option **"Render unlit maps as fullbright"**
  (`bRenderFullyUnlitAsFullbright`, g_HammerSettings+0x17 = `0x1824c9487`; loader `0x180848e30` gives it
  the default **true**) is set and the document's lighting worlds (`doc+0x6b8`, `0x180886560`) hold no
  light. With the worklight off (view `+0xc5` == 0) it sets view attributes `0xff90c40e` = (1,1,1,1),
  **`ToolsVisMode` (0xc6767b23) = 1**, `0xce9ccc93` = view `+0xc0` && convar `0x18677ac48`,
  `ToolsVisSSAORadiusScale` (0x399352ff) = settings `0x1824c9578` ×4, `ToolsVisSSAOPowerScale`
  (0xe270fa24) = settings `0x1824c957c` ×4. With the worklight on: `0xff90c40e` = 0 and the lit path.
  `0x18016e5f0` is the same test as a predicate.
- client.dll's mode table (live 0x182251c80, name / value pairs): `TOOLS_VIS_MODE_FULLBRIGHT` **1**,
  DIFFUSE_LIGHTING 2, SPECULAR_LIGHTING 3, TRANSMISSIVE_LIGHTING 4, LIGHTING_COMPLEXITY 5, SHOW_UVS 6,
  REFLECTION_COMPLEXITY 8, ALBEDO 10, REFLECTIVITY 11, ROUGHNESS 12, REFLECTANCE 13, DIFFUSE_AO 14,
  SPECULAR_AO 15, SHADER_ID_COLOR 16, CUBEMAP_REFLECTIONS 17, METALNESS 18, ALBEDO_NAN_INF_NEGATIVE 19,
  NORMAL_TS 20, NORMAL_WS 21, TANGENT_U_WS 22, TANGENT_V_WS 23, GEOMETRIC_NORMAL_WS 24,
  GEOMETRIC_ROUGHNESS 30, CURVATURE 31, BAKED_LIGHT_* 40-49, FLAT_OVERLAY_COLOR 60 (Hammer's asset tag
  view, render mode 8, sets ToolsVisMode 0x3c), CSM_CASCADE 65, CSM_SHADOWS 66, TEXTURE_MIP_USAGE 70,
  MATERIAL_LAYERS 80, _HEIGHT 81, VERTEX_COLOR 82, VERTEX_BLEND 83.
- In the ToolsVis pixel programs `g_nToolsVisMode` is a `_Globals_` member bound by attribute; mode 1
  (csgo_complex PS s5121 d2) writes `albedo * (dot((0.6,0.4,1), sat(N)²) + dot((0.6,0.4,0.2), sat(-N)²)) *
  mix(0.3, 1, sat(dot(N, V))) + 0.05 * pow(sat(dot(V, reflect(-V, N))), 4)`, after every non-zero mode set
  the colour to 0.1 first. So Hammer's default picture of an unlit map is the material's own ToolsVis
  program, `S_MODE_TOOLS_VIS=1`, whose lighting buffers do not reach the output in mode 1 [I: the
  branches before it are overwritten; checked for csgo_complex only].
- The same function sets, every frame, `HighlightDeprecated` (0x3a2b6e77) = view `+0xce`,
  `EnvironmentMaps` (0xae401481), `ClearColor` (0x3bd56002) and further unresolved flags.
- **Worklight** (CMapView `0x180176c20`, called from SetupRenderLayers for 3D views): a scenesystem light
  (type 3; g_pSceneSystem vf 0x130 creates it, vf 0xe0 moves it) 128 units behind the camera, aimed along
  the view direction, colour = `hammer_worklight_brightness` (default **1000**) in all channels, range
  `hammer_worklight_range` (default **32000**), cone 60° / 60°, 5.0 at +0x20. Hidden (object flag
  0x1000000000000000) unless view `+0xc5` (Show Worklight, toggled by `0x1801ee0a0`) is set.

### 7.6 PerViewConstantBuffer_t, clip space, engine textures

- **PerViewConstantBuffer_t** [D names and offsets]: scenesystem's view dump (20261015 `FUN_1800c8490`)
  prints `m_viewConstantBufferData.<member>` from the view at +0x8c0 + offset: `g_vInvProjLowerRight2x2`
  0x100, `g_vClipPlane0` 0x110, `g_flToneMapScalarLinear` 0x120, `g_flRealTime` 0x128, `g_flGameTime` 0x12c,
  `g_flViewportMinZ` 0x170, `_MaxZ` 0x174, `g_flNearPlane` 0x178, `g_flFarPlane` 0x17c, `g_vCameraPositionWs`
  0x1a0, `g_vCameraUpDirWs` 0x1b0, `g_vCameraDirWs` 0x1c0, `g_vFogColor` 0x1f0, `g_flNegFogStartOverFogRange`
  0x1fc, `g_flInvFogRange` 0x200, `g_flFogMaxDensity` 0x204, `g_flFogExponent` 0x208. The base 0x8c0 is the
  one that makes the programs' reads agree (PS 0x128 float = the time the deprecated-highlight pulse uses,
  PS 0x1a0 vec3 = the camera for V, VS 0x0 mat4 = the projection) [I]. The four matrices before 0x100 are
  `g_matWorldToProjection`, `g_matProjectionToWorld`, `g_matWorldToView`, `g_matViewToProjection` in
  materialsystem2's reflection table order (live 0x103a33) [I: offsets 0, 0x40, 0x80, 0xc0]. 0x140 vec2,
  0x148 vec2, 0x160 vec4 are read as the viewport offset (light tile = fragcoord - it), the viewport size
  (clamp to size - 1) and 1 / render-target size (screen texture UVs) [I from the code], VS 0x180 vec4 is
  added to the world position before the projection [O: zero in the browser].
- **Clip space** [D]: every vertex program ends with `gl_Position.y = -gl_Position.y` (Vulkan's NDC is
  y-down). The browser runs the program unchanged and turns the clip position back after it (WebGL is
  y-up): the same picture. The projection the browser writes is three's (GL depth -1..1) [I: CS2's depth
  convention (S_REVERSE_DEPTH_BUFFER) is not reproduced; nothing in the fullbright output reads depth].
- **Well-known textures** [D names, O indices]: the engine's fallback textures (`[DAT_180897be0] vf
  0x198(index)`: 2, 8 and 0xb in the lighting buffer, §7.2) are scenesystem's `wellknown_*` set created by
  20261015 `FUN_1800c07e0` (`wellknown_grey_1x1`, `_black_1x1`, `_white_1x1`, `_white_array_1x1x1`,
  `_transparent_black_1x1(x1)`, `_grey_1x1x1`, `_one_16bit_1x1`, `_opaque_black_2x2x2`, `_black_cube_1x1`,
  `_black_2x2x2`, `_transparent_black_array_1x1`, `_black_cube_array_1x1x1`, `_white_1x1x1`,
  `_one_array_16bit_1x1x1`, `_depth_d32_white`, `_depth_d32_black`, `_checker_2x2`, `_zero_1x1_uint`). Which
  index is which is not traced; the browser leaves every engine texture unbound (WebGL's incomplete-texture
  (0,0,0,1)), which the fullbright output does not read [I, csgo_complex].

### 7.7 The browser runtime (web/src/features/materials/)

- `shader-programs.ts`: /shaderinfo + the combo (lib/vfx/combos.ts: `StaticCombo(S_X, F_X)` from the
  material's features, `S_MODE_TOOLS_VIS=1`, `S_SHADER_QUALITY=1` [O], dynamic combos 0) + /shader +
  translate.
- `material-values.ts`: each material constant from the variable table (artist value, the shader's or the
  material's expression via lib/vfx/vfx-expr.ts, attribute: `g_nToolsVisMode` 1, `g_bHighlightDeprecated`
  0). Features the compiled material does not list are 0.
- `cs2-textures.ts` + thumbsrv `/texture` (TextureData.cs): every authored mip, raw texels
  (TextureCodec.None), an sRGB view where the variable says `srgb`.
- `engine-buffers.ts`: the byte images (§7.2, §7.4, §7.6 values; instance tint RGBA8 from rendercolor /
  renderamt; transform = the entity's pose).
- `cs2-material.ts`: RawShaderMaterial (GLSL3), blocks bound by hand at binding 12+ with each block's
  driver size (UNIFORM_BLOCK_DATA_SIZE), the Vulkan clip fix above, and the output encoded linear -> sRGB
  [I: Hammer's post-processing in this mode, §7.8].
- `cs2-geometry.ts` + /model `tan` / `uv1` / `col`: the streams the vertex program declares
  (D_COMPRESSED_NORMALS_AND_TANGENTS=0: VRF's decoded normal and tangent [I]); a missing stream is zeros.
- EditorModel uses it in render modes Direct / Indirect / All Lighting when the map has no light entity
  (§7.5); otherwise, and for a part whose material cannot be drawn exactly (logged), the colour-texture
  look stays.
- Checked in the browser (cs_office_d sample, lights removed): csgo_vertexlitgeneric
  (chair_office, nuke_office_desk) draws through the ToolsVis program. Refused, logged: csgo_character (17-19
  samplers; `TextureAverageColor` not ported), csgo_weapon (43 samplers), bare_arm (stream
  `flSSSCurvature`). Not compared with a Hammer screenshot yet.

### 7.9 Engine textures, TextureAverageColor, characters (2026-11-29, third pass)

- **Well-known textures** [D] (scenesystem 20261015): `CSceneSystem` (`SceneSystem_002`, the global the
  lighting fill calls) vf 0x198 = `0x1800c3ab0`, `*out = this[0x19e8 + index * 8]`; FUN_1800c07e0 fills the
  slots: 0 `wellknown_white_1x1` (1,1,1,1), 1 `_black_1x1` (RGBA8 0xff000000 = 0,0,0,1), 2
  `_transparent_black_1x1` (0), 3 `_transparent_black_1x1x1`, 4 `_white_array_1x1x1`, 5 `_checker_2x2`,
  6 `_black_2x2x2` (0), 7 `_black_cube_1x1` (0), 8 `_black_cube_array_1x1x1` (0), 9
  `_transparent_black_array_1x1`, 10 `_opaque_black_2x2x2` (0,0,0,1), 11 `_one_16bit_1x1` (one 16-bit
  channel = value * 65535, FUN_1800bff60), 12 `_one_array_16bit_1x1x1`, 13 `_white_1x1x1`, 14
  `_zero_1x1_uint`, 16 `_depth_d32_black`, 20 `_grey_1x1` (0xff7f7f7f), 21 `_grey_1x1x1`.
- **PerViewConstantBufferCsgo_t texture slots** [D] (client 20261015 FUN_1811fef80, word index * 4): +64
  BlueNoise, +68 BRDFLookup, +104 LowShaderQualityFallbackCubemap, +112 WetnessDroplets, +116 / +120 /
  +124 / +128 (0x8c245200 / 0xe0c148f2 / 0xa140598b / 0x10a32789): client globals loaded by FUN_1811cba30
  from `textures/dev/blue_noise_256.vtex`, `textures/dev/brdf_lut.vtex` (64x64x3 RGBA16F array),
  `materials/dev/custom_cubemap_001.vtex` (BC6H cube), `materials/dev/water_droplets.vtex`,
  `water_waves.vtex`, `water_flowing.vtex`, `snow_sparkle.vtex`, `rain_ripples.vtex`. +72 a view cube, else
  well-known 7. +76 / +80 / +84 / +88 the view attributes DynamicAmbientOcclusion / ...Depth /
  SsaoOcclusionFactor / ParticleShadowBuffer, defaults well-known 0 / 11 / 0 / 0 (FUN_1811c9aa0 sets the
  same defaults). +92..+100 well-known 2 unless set, +108 well-known 1. +132 / +136 are not written there
  [O].
- The browser (features/materials/engine-textures.ts) folds every slot that holds a well-known 1x1 texture
  into its texel (lib/cs2-shader/fold.ts: any filtered or fetched read of a one-texel texture is that texel,
  its size 1), binds the file textures, and leaves the shadow compare (+31936) and +132 / +136 unbound [O].
  Records read only inside the envmap / probe-volume loops (0 iterations without them) fold to 0. That
  brings csgo_character's ToolsVis programs from 17-19 samplers to at most 12.
- **TextureAverageColor** [D] (materialsystem2 20261015 expression table 0x1800fa100: name, arg count,
  function): `0x18009bb70` asks RenderDevice003 vf 0x2d8 for the texture's colour, w = 1, and gives 0 for a
  non-texture argument. rendersystemvulkan (live) vf 0x2d8 `0x18008b090` -> `0x180101870` reads a
  per-texture 16-byte value that texture creation copies from the description at +0x3c (`0x1800f523e`)
  [I: the vtex's stored reflectivity, VRF `Texture.Reflectivity`; thumbsrv /texture info `reflectivity`].
- **SrgbGammaToLinear** [D] (`0x18009b580` -> `0x180082e60`): x, y, z each clamped to 0..1, then
  c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055)^2.4; w unchanged.
- **Vertex streams by semantic** [D] (the .vfx inputs): csgo_character `flSSSCurvature : TEXCOORD2`
  (Semantic Curvature), `vBlendColorTint : COLOR0` (VertexPaintTintColor; the program skips an all-zero
  tint, so a model without the stream reads zeros). /model exports TEXCOORD2+ as `tcN`.
- Checked in the browser (cs_office_d, lights removed): the CT and T player models (ctm_sas body, legs,
  gasmask, lenses, gloves, bare arms; tm_phoenix) draw through csgo_character's ToolsVis program.
  Weapons (csgo_weapon) still need 36 samplers after folding.

- **Weapons** (csgo_weapon, 43 samplers): the material binds one file to several slots (the five sticker
  slots all take the default sticker, holo spectrum, SFX mask, glitter normal and normal-roughness
  textures). Bindless, that is one texture read through several indices; the browser reads such slots
  through one sampler (lib/cs2-shader/fold.ts aliasTexture; same file, colour space and kind). With the
  engine folds the AK-47 / M4A1-S programs need 11 material + 5 engine = 16 units.
- **Linking**: the weapon pixel program (~11,500 lines) lost the WebGL context twice at its first draw in
  the browser pane (ANGLE D3D11) [I: Chrome's GPU watchdog during the synchronous link]. Materials are now
  linked with three's compileAsync (KHR_parallel_shader_compile) before any part uses them
  (features/materials/hooks/use-cs2-materials.ts). Not yet verified: the pane then blocked WebGL for its
  process after the crashes.

#### 7.9.1 The weapon stall (measured 2026-11-29; ANGLE D3D11, RTX 4070, Edge/Chrome)

- In the user's Chrome the CT model and its M4A1-S drew through the CS2 programs with no errors and no
  context loss for about a minute. Then all of Chrome froze (every tab and the window) [D: observed].
- **D3D compile cost** [D: measured; scratchpad tools cdp-hlsl.mjs, fxc-time.mjs]: ANGLE's pre-link HLSL
  was taken from headless Edge (WEBGL_debug_shaders, with linkProgram stubbed). Its link-time
  placeholders were filled with plain TEXCOORD inputs, and it was compiled with fxc 10.0.26100 ps_5_0
  `/O1 /Gis /D ANGLE_ENABLE_LOOP_FLATTEN`. That is the translator's own `#ifdef` for `LOOP [loop]` and
  its `ANGLE_REQUIRES_IEEE_STRICT_COMPILING`; the same X3595 warnings as Chrome's info log appear.
  - csgo_weapon pixel program: 88 s, about 400 MB peak.
  - csgo_character: 12-16 s each.
  - the other model programs: 5-16 s.
  - Without the macro, every program fails with X3511 ("unable to unroll loop") after 5-12 s. ANGLE's
    HLSLCompiler retries without the macros only for X3531, X4014 and X3504.
  - [I] ANGLE's exact optimisation flags are not in the files read (ANGLE_COMPILE_OPTIMIZATION_LEVEL).
- **Where it stalls** [D: measured; scratchpad cdp-stall.mjs, headless Edge with its own profile, real
  links]:
  - The links themselves run in parallel off the GPU process's main thread. All 11 programs link with
    no stall: GPU round trips from a second canvas stay at 1-10 ms, and the page's thread shows no gap.
    The weapon link took 133-158 s, alongside the others.
  - The stall comes at the weapon program's **first use, right after its link completes**.
    - In one run the page stopped answering for good.
    - In another the GPU process was lost within 3 s (two `webglcontextlost`; the page's thread was
      blocked only 2.2 s).
  - After the context restore, three relinks everything one program at a time and reaches the weapon
    again: a crash loop.
  - So the freeze is synchronous work in the GPU process at the first draw. That process draws every
    tab and Chrome's own window, so all of Chrome freezes.
- [O] What that work is. Candidates:
  - ANGLE D3D11 building a new shader variant at draw time, because the input layout or output signature
    differs from the one assumed at link.
  - The driver's own compile of the 88 s program when the D3D shader object is created or first bound.
- Not a cause [D: code read]: textures and translated programs are cached per file / shader, and three
  shares one program between materials with the same source.
- **Fix (exact): material constants are program constants** (lib/cs2-shader/fold.ts `foldUniform`,
  cs2-material.ts).
  - Each non-array material uniform is written into the program as `const T name = value;`, stored the
    way glUniform* stores it: float32, ints truncated, uints wrapped.
  - CS2 keeps these in the material's buffer, unchanged for the material's life, so every read returns the
    same value. The D3D compiler can then delete what the constants switch off: the lit path under
    `g_nToolsVisMode = 1`, the feature switches, the sticker slots left unused.
  - Each material now has its own program: 17 in the sample map, up from 11.
  - fxc times: csgo_weapon 88 s → 5 s; csgo_character 12-16 s → 4 s; every program 2-5 s.
  - Headless Edge with real links: all 17 link in about 13 s, in parallel. The first draw no longer stalls:
    no context loss, and no GPU round trip over 120 ms.
- **Load screen** (features/materials/warmup-store.ts, components/LoadScreen.tsx).
  - Counts every model fetch and every CS2 material (fetch, translation, link) started while a map loads.
  - Each model draws once with frustum culling off when its CS2 materials arrive, so its first draw also
    happens behind the screen.
  - Closes 1.5 s after the last piece of work; Skip closes it early.
  - Sample map unlit, measured from navigation: the editor boots and loads its models in 3 s; the screen
    closes at about 24.5 s (21-24 s with thumbsrv freshly started).
- **Texture transfer** (thumbsrv TextureData.cs). The materials asked for 692 `/texture` requests, one per
  mip plus a repeated info request, queued 6 at a time by the browser.
  - `mip=all` returns every mip in one response (uint32 count, then length + PNG per mip): 159 requests.
  - Its PNGs use zlib level 1. That is still lossless (pixel-identical to the float decode) and encodes
    about 2.5x faster; encoding was about 80% of a request's cost.

### 7.10 The CsgoForward lit path (material thumbnails, 2026-11-29)

Used by the material thumbnail renderer (ASSETBROWSER.md §4.1; `web/src/features/assets/thumbnail-*.ts`).

- **Program** [D]: `S_MODE_TOOLS_VIS = 0`. Combo rules decide the rest:
  - csgo_vertexlitgeneric's vertex program allows `S_SHADER_QUALITY = 1` only with ToolsVis (`Requires(
    S_SHADER_QUALITY, S_MODE_TOOLS_VIS )`), so its lit draw is quality 0; lib/vfx/combos.ts drops an engine value
    a Requires rule forbids [I: what the material system does];
  - a set mode combo wins an `Allow1` rule (csgo_foliage's depth mode zeroes S_TRANSMISSIVE_BACKFACE_NDOTL and
    S_SHADER_QUALITY) [I].
- **Depth prepass** [D: the variable tables]: csgo_foliage's lit program has no discard; its render state is
  DepthFunc 2 = EQUAL (RenderComparisonFunc NEVER 0, LESS 1, EQUAL 2 … ALWAYS 7, from ui_texture_on_model's
  `F_DISABLE_DEPTH_TEST ? 7 : 1`) with depth writes off. The alpha test is the S_MODE_DEPTH program's
  `if (a < g_flAlphaTestReference) discard;`. The browser draws the depth program first, then the lit one with
  depth EQUAL.
- **Sun** [D, scenesystem 20261124 FUN_1801a7fd0, 20261015 FUN_1801af7b0]: without a cascaded-shadow sun the first
  directional light whose bounds cover ±262144 leaves the barn list and becomes the view's sun: 0x7990 =
  direction (toward the light, as the desc holds it), w = max(0.04, source radius term); 0x79a0 = colour, no extra
  scale. Sun shadows: cascade count 0x7a10; with 0 the programs take shadow 1.
- **Barn records** [D, SS24 FUN_1804a3ce0 (point, type 1), SS15 FUN_1801b14b0]: 480 bytes.
  - 0x00: world → light clip of an **axis-aligned** box of ±range around the light (identity rotation, desc +0x98
    position; depth −range..range → z 0..1).
  - 0x80 position, w 1.
  - 0x90 (R'/(R'−0.75R'), 1/(0.75R'−R'), …): distance window `smoothstep(0, 1, x + y·d)`, R' =
    max(range, FUN_1804e8e64()) [O: that minimum].
  - 0xa0 colour × fade × 1.
  - 0xb0 quaternion (0, 0, 0, 1); 0xc0 (1, 0, 0) spot terms.
  - 0xe0 edge mask 0.9999998; 0x10c cookie −1; 0x140 centre and range.
  - 0x110 (mat4x3, generic `_m15`) is a second box test; zero passes it.
- **Binning** [D, SS24 0x1801b0972 and the programs]: lighting buffer 0x130 = (slice word base, tile word base,
  words per tile) for the light list, 0x160 = (tile shift, tiles per row), 0x170 = (slice scale, slices − 1). The
  view's words per list come from the light, envmap and probe-volume counts (view +0xf390 / +0xf394 / +0xf398,
  SS24 0x1801a9b70). The browser puts every light in one word for one tile and slice [I: same lights visited].
- **Gather filter** [D, SS24 0x18019f5f9, 0x18019faef]: a light joins the view only if its object flags (+0x78)
  hold the layer's required mask (`view+0xe1f0` +0x490) and none of its excluded mask (+0x498).
- **Ambient** [D]: 0x120 is view attribute 0x8310aef1 (0 without it); 0x70–0xa0 are attributes 0xe3e2f785 /
  0xa9844f8b / 0xbf7a0f9a of the cascaded sun's light object. Neither assetpreview nor scenesystem writes them;
  toolscenenodes (Hammer's map lights), hammer.dll and client.dll do.
- **Thumbnail capture** [C, ASSETBROWSER.md §4.1]: the lights come from toolscene_thumbnail.vmap (sun 1.6 in the sun
  slot; a 0.4 directional barn record with edge mask (1, 1), which the programs' `smoothstep(1, 1, |x|)` zeroes); the
  binning is 8-pixel tiles (0x160 = (3, 32, 32, 8)), 0x130/0x140/0x150 = (0, 24576, 1) / (8192, 25600, 1) /
  (16384, 26624, 1); the AO proxy is set by the view (0xb0 ± (0.5547, 0, 0.83205) …, cone 0.3, strength 1, ambient
  0.2) with PerViewConstantBufferCsgo_t _m0.x = 1; one envmap (0x180 = (256, 5, 8)) and the probe-volume buffer.
- **Post** [D, client CRenderingPipelineCsgo; gameinfo `RenderPipelineAliases { "Tools" "CSGO" }`]:
  - HDR forward → resolve (c / (max + 1), undone later) → luminance histogram → bloom → post_process.vfx;
  - post_process: c × g_flToneMapScalarLinear (PerViewConstantBuffer +0x120) × 2^ExposureBias;
    y = min(2.8c, 2^W); t = f(y)/f(2^W) (Hable form);
  - defaults (materialsystem2 0x180056df0, `Tonemapping_DefaultFilmicLinear 1`): A 0, B 0.001, C 0.001, D E F 1,
    W 1.5, so t ≈ 0.99275c / (1 + 0.0028c);
  - then sRGB encode in shader math (D_OUTPUT_LINEAR = 0 for 8-bit targets, client 0x181213a50), then
    pow(g, g_flFullScreenGamma · 0.4545) [O: the gamma];
  - the exposure controller (scenesystem CSceneUtils vf 0x98, histogram auto-exposure, target 0.18/lum) is reset to
    1.0 before every tools-scene render that uses mode 0;
  - layers may override it (`m_flTonemapScaleOveride`) [O: who sets it].

### 7.11 Baked light, envmaps and combos for the lit path (2026-11-30)

- **Dynamic combo D_BAKED_LIGHTING_FROM_PROBE** [C]: an object inside a probe volume draws with it (the captured
  program reads the 57600-byte PerViewLightProbeVolumeConstantBuffer_t). The scene sets it (`Cs2Scene.dynamic`).
- **Probe volume** [C, SPIR-V offsets]: lighting buffer 0x4990 boxes (stride 96): world → box rows, min − 0.1,
  max + 0.1, 1 / edge_fade (0 → FLT_MAX), record index (+0x5c). Record (PerViewLightProbeVolumeConstantBuffer_t,
  stride 144): world → [0, 1]³ rows (the box), clamp min / max half a texel in (z divided by 6), scale (1, 1, 1, 0),
  atlas scale / offset. The texture holds six directions as six depth slabs; light = Σ N² · texture(t + slab(sign N))
  · scale. generic reads it as `g_tLPV_Irradiance` / `g_tLPV_Shadows`; the csgo programs through the record's
  bindless slots (+0x4c, +0x6c: `PerViewLightProbeVolumeConstantBuffer_t_76/_108`). Baked shadows:
  wellknown_black_2x2x2.
- **Envmap record** (lighting 0x190, stride 144; scenesystem `FUN_1801b0fb0` [D] for the layout): world → box rows,
  min − 0.1 (+0x3c cube array layer), max + 0.1 (+0x4c bindless texture), 1 / fade, colour +0x70, +0x80 the
  normalization term (−k·l3, −k·l1, k·l2, 0.282095·l0) from the cubemap's CUBEMAP_RADIANCE_SH (VTEX extra data,
  9 coefficients per channel; l = Rec. 709 luminance × the cubemap tint; k = 0.325735 = Y1 · 2/3); then xyz ×
  0.99·w / |v| with |v| the 4D length, which always applies (w ≤ 0: (0, 0, 0, 0.01)) [D: client.dll
  `FUN_180230d50` writes the envmap object's +0x2d0, `FUN_180224750` the length; for a rotated envmap the l1..l3
  vector goes through AngleMatrix(absAngles)]. Matches the capture to every digit. Lighting
  0x180 = (size, log2 size − 3, log2 size). The programs divide the cube sample by dot((N, 1), +0x80) times the diffuse
  luminance. The browser's cube array is a 2D array of 6 faces with every authored mip (`uploadArrayMips`).
- **Barn edge mask** [C]: scenesystem writes 0.9999998 (0x3f7ffffe), never 1: `smoothstep(1, mask, |x|)` is then 1
  inside the light's box. Writing 1 makes it 0 (D3D) and drops the light.
- **Static combo rules are per program** [D: VCS static combo rules]: csgo_vertexlitgeneric's vertex program has
  Requires(S_SHADER_QUALITY, S_MODE_TOOLS_VIS), its pixel program Requires(S_MODE_TOOLS_VIS, S_SHADER_QUALITY), so the
  lit pixel program keeps quality 1. thumbsrv `/shaderinfo` gives each program's `rules`.
- **Dynamic combo → shader file** [D: VRF data]: the static combo's DynamicCombos entry names the file (ShaderFileId);
  several combos share one (generic's vertex program for PROBE 0 and 1). thumbsrv picked files by entry index before.

### 7.12 The thumbnail pass in full (2026-11-30, captures of 21 materials)

The whole record of the thumbnail work, with the open items: LIT_THUMBNAILS.md.

- **Target** [C: foliage capture]: R16G16B16A16_FLOAT with 4× MSAA and a D24S8 4× depth target; the prepass and the
  lit draw run with alpha to coverage; the resolve program (`ld_ms` 0..3 summed × 0.25) averages the samples in
  linear HDR before the post chain.
- **Row order** [C: event 360 ddx at (101, 106) = a(101, 106) − a(100, 106)]: coarse derivatives come from the 2 × 2
  quad's top-left pixel (D3D / Vulkan). The browser draws in Vulkan's row order (`Cs2Scene.flipY`: gl_Position.y
  kept, gl_FragCoord.y from the top, front face swapped) so the same pixel feeds dFdx / dFdy.
- **View constants** [C]: PerViewConstantBufferCsgo_t's bools at +0, +24 (g_bOtherFxEnabled.z: the alpha-tested
  prepass sharpens coverage by fwidth), +28, +36, +44; rain / puddle / wetness 1; wind direction (0.7071, 0.7071)
  at +272 and strength (0.4, 0.03, 0.003, 0.4) at +288; PerViewConstantBuffer_t g_flInvMSAASampleCount 0.25 (+460),
  g_nMSAASampleCount 4 (+476). g_flRealTime is the process uptime, so csgo_foliage's sway (its vertex program
  reads PerView time × speed) differs from run to run in Hammer too.
- **Plane vertices** [C]: COLOR (RGBA8) 255, normal (0, 0, 1), tangent (1, 0, 0, −1) (V sign −1), and TEXCOORD4 blend
  weights (the blend shaders' vColorBlendValues) in five bands along y: rows 0-3 none, then (1,0,0,0), (0,1,0,0),
  (0,0,1,0), (0,0,0,1) for rows 4-7, 8-11, 12-15, 16-20 [C: ancient blend wall, event 464].
- **Modes** [D: the .vcs MODES block]: the Depth mode names the prepass shader (`Depth("csgo_depth_only.vfx")` for
  csgo_complex and csgo_static_overlay, `Depth(S_MODE_DEPTH)` for foliage, glass, environment_blend, water). The
  prepass takes D_ALPHA_TEST_PREPASS [C: its program is that combo's]. A shader without a CsgoForward mode draws
  nothing in the lit layer: pano_alpha (panorama_alpha, `Default()` only) leaves the flat clear [C: no mesh draw].
- **Composites are the ui layer** [C: aa_fade, vertigo event 1011]: a screen-space program whose shader sets
  `BoolAttribute(ui, true)` (csgo_customweapon, customglove, composite_inputs) is drawn after the post pass into the
  8-bit target; panorama_alpha's program is screen-space too but sets no ui attribute.
- **PreviewModel** [C: chicken_silkie_purple]: any material with a `PreviewModel` .vmdl is drawn on that model's
  default mesh group, lit by the rig, the camera fitted to the model; a composite goes through
  ui_material_preview_on_model instead.
- **Per-combo variable entries** [D: VRF VfxStaticComboData.VariablesFromStaticCombo]: a variable table lists a name
  once per combo block (csgo_static_overlay's g_tColor four times; the first is S_BLEND_MODE 3's `SrgbRead(false)`).
  The static combo's own variable indices pick the entry (thumbsrv `/shader` `vars`); the routeboard's colour is
  then read through its sRGB view [C: the BC1_SRGB binding, albedo 0.198 at (20, 20)].
- **Float4x4 constants** [C: ancient blend wall cb0 +576, +896]: the colour-adjust expressions build the binary's
  row-major M (applied M·v, translation in m3, m7, m11); the constant buffer holds Mᵀ row by row, the program reading
  it as `v · M`.
- **Translucency** [C: glass_lvl1 events 534 / 568 / 599 / 629; decals/89 event 446]:
  - a material whose shader allows D_MBOIT_PASS2 (csgo_complex / lightmappedgeneric / vertexlitgeneric / character
    S_TRANSLUCENT, csgo_glass S_OPAQUE_CUBEMAP_REFRACTION 0, unlitgeneric blend modes 1 and 4) goes through
    moment-based OIT: pass 1 adds the moments (R32 b0, RG32, RGBA32, blend One/One), pass 2 adds the lit colour
    premultiplied by its coverage into its own single-sample target, the resolve composites
    `rgb · (1 − e^−b0) / (a + 1e‑5)`, alpha `1 − e^−b0` (1 at ≥ 0.9999), blend One / InvSrcAlpha into the 4×
    target. With one layer, b0 = −ln(1 − a) and pass 2 reads empty moments ahead (b0 < 0.0010005 → transmittance
    1): the resolve equals pass 2's output composited premultiplied over the clear (the captured transmittance at the
    layer's own depth, 0.9995, is below a byte);
  - an overlay (S_OVERLAY) never takes OIT: its forward program draws straight into the HDR target, SrcAlpha /
    InvSrcAlpha, colour writes only, LessEqual without depth writes;
  - translucent draws take no depth prepass; the variable table's DepthFunc 2 (EQUAL) is the opaque block's.
- **Dynamic Requires rules take any of their conditions** [D: the rule lines]: csgo_unlitgeneric's
  `Requires( D_MBOIT_PASS1, S_BLEND_MODE==1, S_BLEND_MODE==4 )` (one combo, two values), csgo_glass's
  `Requires( D_MBOIT_4_MOMENTS, D_MBOIT_PASS1, D_MBOIT_PASS2 )` with the passes Allow1-exclusive [C: mp3_detail,
  F_BLEND_MODE 4, draws through OIT, events 532 / 599].
- **Clocks** [C: every capture's PerViewConstantBuffer_t]: g_flRealTime (+296) is the process uptime; g_flGameTime
  (+300) the real time of the render before. csgo_foliage's sway runs on g_flGameTime; its amplitude is a 3D noise
  volume (g_tNoiseMap, perlin RGBA8, read by the vertex program through g_sTrilinearWrap).
- **Object attributes** [C: chicken_silkie_purple cb0]: a dynamic expression on a `$attribute` the scene does not set
  keeps the material's static value (g_flIridescentStrength 1.5, not `$ChickenIridescence*3` = 0).
- **Composites** [C: aa_vertigo event 1011, motorcycle glove event 1011]: textures are sampled with their authored mips
  (one-mip files are one mip); the pattern's dynamic sampler (Filter 21) is anisotropic at 4; the pattern coordinates
  come from default_pos_pfm (RGBA16F) as half floats.
- **Water** [C: overpass_fountain events 663, 709]: opaque, LessEqual, no blending, drawn after the OIT resolve. It
  reads g_tRefractionMap (the resolved HDR scene: the clear), g_tSceneDepth (the full-screen pass 663 writes 0.95,
  Hammer's viewport MaxZ: the far plane), g_tWaterEffectsMap (the half-size effects target, fill 32767/65535),
  g_tZerothMoment / g_tMoitFinal (OIT targets, empty), g_tBlueNoise and the envmap array (g_tEnvironmentMap), all by
  name. Hammer's view matrices are camera relative (g_matWorldToProjection's translation row (0, 0, −5, 0)) with
  g_vWorldToCameraOffset = −eye; the browser's are absolute with the offset 0. Its depth conversions:
  g_vInvProjLowerRight2x2 (0, −1, 1/B, A/B), g_vDepthPsToVsConversion (n·f, f−n, −f) with A = f/(n−f),
  B = n·f/(n−f) (n 5, f 20000).
- **Translator** [C]: a named texture read without a sampler (`texelFetch(g_tZerothMoment, …)`) is its own sampler
  uniform; the water's program did not compile before.
- **thumbsrv float textures**: `/texture f32` converts RGBA16161616F (half), RGBA8 / BGRA8 and 16-bit bitmaps itself;
  Skia's CopyTo to RgbaF32 returned zeros for them (the position map, the noise volume).

### 7.8 Still to trace [O]

The barn light record writer and the CsgoForward lit path (maps with lights, the worklight), envmap records
(FUN_1801b0fb0), PerViewConstantBufferCsgo_t +132 / +136, the shadow compare state, `MatrixColorCorrect2` /
`MatrixColorTint2` / `MatrixMultiply` (materialsystem2 0x18009c090 / 0x18009c3c0 / 0x18009bf90;
environment and foliage expressions), what the GPU process does at the weapon program's first draw (§7.9.1), S_SHADER_QUALITY in Hammer, the default of view `+0xc5` (worklight), render modes 1, 2, 5
(the `FullBright` / `HighContrast` layer string at SetupRenderLayers), Hammer's post-processing after the
forward pass, the 16-unit limit (character, weapon, environment), sampler states per texture use, and
D_COMPRESSED_NORMALS_AND_TANGENTS=1 with the raw packed stream. Material thumbnails: §7.10-7.12 and ASSETBROWSER.md §4.1 (open: csgo_water_fancy's colour, 0.62 × Hammer's at the traced pixel).
