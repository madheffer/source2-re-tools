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
  vBlendIndices), `_m7` an alpha scale. **`_m7` is the LOD cross-fade factor** [D, scenesystem 20261124, 2026-12-23]: the
  record writer 0x18007eb00 copies it from the draw primitive's +0x54 (its colour from +0x50, `_m6` = the object's
  +0x90); GeneratePrimitives 0x180078170 fills +0x54 from its context's +0x3c, or 1.0 for a mesh part with flag bit 11;
  the gather loop 0x1800f3e28 sets the context's +0x3c to 1.0 (0x1800f4181) and only while an object fades between two LODs
  (0x1804aff30 gives both LODs and the fraction, the object not fading out itself) draws the second LOD with −f
  (0x1800f432c) and the first with +f (0x1800f433d). The viewport draws LOD 0 only, so it writes 1 [O: LOD selection].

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

### 5.0 The 16 shader resource registers of a D3D11 stage (2026-12-24)

ANGLE's D3D11 backend declares a std140 block whose only member is an array of 50 or more elements as a structured buffer
(`RecordUniformBlocksWithLargeArrayMember.cpp`, `kMinArraySizeUseStructuredBuffer`). That buffer takes a shader resource register
after the program's samplers, and nothing checks that both fit in 16. `g_BarnLights_1` has 64 elements, so a lit pixel program
with 16 samplers asked for register 16 of 0..15: Edge's GPU process trapped at the first draw (0xC000001D, msedge.dll
159.0.4402.78 +0x3a4c8ad) and every WebGL context of the page was lost. Of 717 program pairs in the cache, 378 could go over.

`sampler-plan.ts` counts such blocks (`structuredBlocks`, `lib/cs2-shader/buffers.ts`); where samplers and blocks together are
over 16, `plainBlocks` gives each block a second member that nothing reads, which keeps it a constant buffer.
Checked on cache_zoo in one queue job, CS2 closed: the build with the fix kept its context, master 4bee292d without it lost it twice.
Cost: ANGLE logs "Uniform block 'g_BarnLights_1_ps' will be slow to compile" for these programs (about 9 in a load of cache_zoo);
how much longer they link is not measured.

### 5.1 Added with the smart props (2026-12-22)

- `nInstanceIdx` is `gl_InstanceID`: equal draws go out as one, their transforms and tints in the instance and transform buffers
  (`lib/cs2-shader/translate.ts`, docs/PERFORMANCE.md "Instanced CS2 draws").
- The vfx expression MatrixColorTint2 is ported (`lib/vfx/color-matrix.ts`), as are the pivot and foliage vertex streams.
- An expression's matrix is transposed before it goes into the constant buffer [D 2026-12-23: materialsystem2 20261124 0x18002cb00
  evaluates types 0x11..0x13 with 0x18009ca80 (four slots), then 0x18002d845 -> 0x180082d00 swaps rows and columns, then copies].
  Without it (2026-12-22 to 12-23) every material with a Saturation other than 1 had a green cast. Port: `material-values.ts stored`.
- csgo_water_fancy draws, with its refraction and reflection (§7.10); alpha-tested csgo_environment casters draw in the shadow
  views with their shader's own Depth programs (§7.1).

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

- The Depth mode differs per shader (tools/re/shader_attrs, `depth` in data/shader_attributes.json; 47 shaders): csgo_complex,
  csgo_simple, csgo_vertexlitgeneric, csgo_lightmappedgeneric, csgo_static_overlay … name `csgo_depth_only.vfx`, csgo_black_unlit
  and simple_water `depth_only.vfx`; csgo_environment, _blend, csgo_foliage, csgo_glass, csgo_character, csgo_weapon,
  csgo_unlitgeneric and the csgo waters have `Depth( S_MODE_DEPTH )`: their own programs with S_MODE_DEPTH 1. The combo's rules
  then drop what the mode does not allow (`Allow1( S_MODE_DEPTH, S_SHADER_QUALITY )`, `Requires( S_STICKERS, S_MODE_DEPTH==0 )`;
  materialsystem2 FUN_1800a59f0, `lib/vfx/combos.ts resolveStatics`, with the rule records
  of the compiled program: a Requires with several conditions keeps its subject when its stored threshold of them hold, 1 for most,
  which the .vfx text does not say). An opaque csgo_environment has no pixel program there
  (depth alone); the alpha-tested one discards by its own g_tColor. A shader without the mode, or a material with
  DoNotCastShadows (0xe0be7b6e; scenesystem 0x1800d40f0 / 0x1800d5de0), casts nothing.
- csgo_complex's `MODES` block: `CsgoForward(); RayTrace(); Depth("csgo_depth_only.vfx");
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
| 0x120 | [_m9] | attribute 0x8310aef1 (16 bytes) = view attribute 0xff90c40e, else 0 (PET_LIGHTING.md §4) |
| 0x130-0x15c | [_m10]-[_m12] | light binning: words per tile `[param_1+0xf398]` (= _m12.z), tile / slice word bases (`*0xf380`, `0xf38c`, `0xf390`, `0xf394`) |
| 0x160 | [_m13] | tile shift and tiles per row (`param_1+0xf374..0xf37c`) |
| 0x170 | [_m14] | depth slice scale 1 / (FUN_1801b5410 / slices), slices - 1 |
| 0x180 | [_m15] | envmap count (FUN_18019c5d0), log2(size) - 3, log2(size) |
| 0x190 | [_m16] | envmap records, 144 bytes, one per bit of the two envmap bitsets `param_1+0xe498` / `+0xe4b0` (FUN_1801b0fb0: [O]) |
| 0x4990 | [_m17] | light probe volume boxes (≤ 128, `param_1+0xe520`): world-to-box mat4x3, min - 0.1, max + 0.1, 1 / fade edges, the volume's index into PerViewLightProbeVolumeConstantBuffer_t |
| 0x7990 | [_m18] | sun (`[param_1+0xebd0]`): direction +0xa8..0xb0, max(0.04, +0x210); without a sun **(0, 0, -1, 0.04)** |
| 0x79a0 | [_m19] | sun +0xcc..+0xd4, +0x1c4 (colour; w = +0x1c4, 0 unless the light has attribute 0x1776771, [D] 2026-12-16); 0 without one |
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
  nothing sets those, so they keep the variable table's defaults [D 2026-12-23: their tokens (e.g. BloodDefaultColor
  0x33d19ae8) occur only in client.dll, in game entity code (0x180358310, 0x18082879c, 0x180c99ddf, 0x180c99f70,
  0x180d43450, 0x180e6d061, 0x180e6de9d); no tool DLL holds a token or a name].
- `BlueNoise` (0x88243422) is a view attribute (read by scenesystem 0x1801afec9 live). client.dll's
  precache table pairs `textures/dev/blue_noise_256.vtex` (0x181d2b608) with the handle 0x1825efa80
  (0x1811ce180..0x1811ce195), and 0x1811ca379..0x1811ca3ac sets that handle as the attribute [D 2026-12-23].

### 7.4 AO proxy defaults: lighting buffer 0xb0-0x114 [D] (scenesystem 20261015 FUN_180050830)

Called from FUN_1801af7b0 with the stack slots for 0xb0 (4 × vec4), 0xf0, 0x100, 0x110. Each value is a
convar (value at handle + 0x58), then replaced by a view attribute when the view has it:

| offset | convar (init fn) | default | view attribute |
|---|---|---|---|
| 0xb0 | r_aoproxy_default_light_position_0 (0x180002d40) | normalize(0.816497, 0, 0.57735), w 0 | 0x88efe6bf |
| 0xc0 | _position_1 (0x180002e20) | normalize(-0.408248, 0.707107, 0.57735) | 0xa27ce389 |
| 0xd0 | _position_2 (0x180002f00) | normalize(-0.408248, -0.707107, 0.57735) | 0x6f6213fd |
| 0xe0 | _position_3 (0x180002fe0) | (0, 0, 1) | 0xd5ecef27 |
| 0xf0 | r_aoproxy_default_light_cone_angles (0x1800030c0) | (0.3, 0.3, 0.3, 1.0) | 0x80b6e6a5 |
| 0x100 | r_aoproxy_default_light_cone_strengths (0x180003180) | (3, 8, 1, 4) | 0x0ae9489c |
| 0x110 | r_aoproxy_default_ambient_strength (0x180003240) | 1.0, max(0.01, ·) | 0x4c9f9d2f |

The positions are normalised (a zero vector stays zero). No Hammer view has these attributes
[D 2026-12-23]: hammer.dll holds none of the tokens, and their one writer, client 0x1801df000 (from AddLayersToView at
0x1811ddef1), runs only while the entity handle 0x1821bb590 is valid (0x1803728d0). A game entity component writes that
handle (0x1801bee85 in 0x1801bec60; cleared at 0x1801e3a48), and a tool has no game entities.

### 7.5 What Hammer's 3D view draws [D] (hammer 20261112, ReVa :8081)

- **Unlit maps are drawn fullbright through the ToolsVis mode.** CMapView `0x1801773f0` (called from
  SetupRenderLayers `0x180173d60`) takes, for render mode `+0x88` not in {1, 2, 5, 7, 8} (so the default
  "3d All Lighting", 6), the fullbright path when the General option **"Render unlit maps as fullbright"**
  (`bRenderFullyUnlitAsFullbright`, g_HammerSettings+0x17 = `0x1824c9487`; loader `0x180848e30` gives it
  the default **true**) is set and the document's and its external maps' direct-light worlds (`0x180886560`, `doc+0x6b8`) hold no
  scene light (BUILD_TONEMAP_MISC.md §2.4). With the worklight off (view `+0xc5` == 0) it sets view attributes `0xff90c40e` = (1,1,1,1),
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
  program, `S_MODE_TOOLS_VIS=1`. The port runs that program with the engine's lighting buffers bound
  (`engine-buffers.ts`), so whether a branch before mode 1 reads them changes nothing.
- The same function sets, every frame, `HighlightDeprecated` (0x3a2b6e77) = view `+0xce`,
  `EnvironmentMaps` (0xae401481), `ClearColor` (0x3bd56002) and further unresolved flags.
- [D] 2026-12-16, **how view attributes reach material variables**: a variable binds to the token of its own
  `m_pSourceString` (materialsystem2 0x1800b0310: +0xc8 = MurmurHash2-lowercase(m_pSourceString); the lookup
  0x18002b224 uses it), and csgo_complex's (vulkan and pc vcs alike) are the full names (`g_nToolsVisMode` 0x50e7f81d,
  `g_bHighlightDeprecated` 0x1aafb06b). The CS2 pipeline copies them (client 0x18120508e .. 0x1812053d5, when gameinfo
  Engine2/RenderingPipeline/ToolsVisModes is 1, as in CS2): g_nToolsVisMode = ToolsVisMode (0xc6767b23, default 0);
  g_bHighlightDeprecated = (ToolsVisMode <= 1 and HighlightDeprecated != 0). HighlightDeprecated is
  g_HammerSettings +0x102 "HighlightDeprecated", default 1 (0x180848e30), through view +0xce (ctor 0x18016d3b0). Views
  that do not set it (ModelDoc, PET) get 0. The toolscenevismodes extra keys (0x18144abf0: attributes under
  MurmurHash2-lowercase(key)) bind no variable: g_fToolsVisMaxLightingComplexity / g_fToolsVisMaxHeightRange /
  g_fToolsVisHeightTint (0x740d2c5b / 0x34fef503 / 0xe2362faf) are written by no binary, so they keep 8 / 1 / 0.9.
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
  argument the writer gets [D]. **The writer** is scenesystem 20261124 0x1800e8e40 (called by 0x1800e9750 with view
  +0x8c0) [D, read to its end 2026-12-23]:
  0x100 = the inverse projection's [2][2], [2][3], [3][2], [3][3]; 0x130 = viewport size / target size; 0x138 =
  1 / (MaxZ − MinZ), −MinZ / (MaxZ − MinZ); 0x140 = the viewport's corner; 0x148 = its size; 0x150 = 1 / its size; 0x158 = the
  target's size; 0x160 = 1 / that; 0x1d0 = near · far, far − near, −far (view z of a depth d = x / (y · d + z)); 0x124 =
  1 / 0x120; 0x1cc = 1 / samples, 0x1dc = samples (int); 0x180 and 0x220 = four zeros; 0x190 = the view angles in
  radians and 0x1e0 / 0x1e8 = a noise texture's size and index; 0x110 = the clip plane; 0x230 = the previous view's world-to-projection.
  Its caller 0x1800e9750 adds 0x210 / 0x218 = `g_vFrameBufferCopyInvSizeAndUvScale` and 0x270 = `g_vWireframeColor`, view
  attribute 0xd8f8986e "wireframecolor", else (1, 1, 1, 1). The port writes 0x270 and leaves out 0x110, 0x190, 0x1e0 / 0x1e8, 0x210 /
  0x218 and 0x230 (0x210 is read by spritecard's refraction, whose frame copy the port does not bind; 0x1e0 by generic's vertex program).
  The matrix at 0xc0 is copied as it is, the other three are transposed, so a program reads
  `M * p` there and `p * M` elsewhere. The four matrices before 0x100 are
  `g_matWorldToProjection`, `g_matProjectionToWorld`, `g_matWorldToView`, `g_matViewToProjection` in
  materialsystem2's reflection table order (live 0x103a33), at 0, 0x40, 0x80 and 0xc0 [D: the writer's stores
  param_2[0..7], [8..0xf], [0x10..0x17], [0x18..0x1f]]. The programs read 0x140 as the viewport offset (light tile =
  fragcoord - it), 0x148 for a clamp to size - 1 and 0x160 for screen texture UVs. VS 0x180, added to the world
  position before the projection, is zero.
- **Clip space** [D]: every vertex program ends with `gl_Position.y = -gl_Position.y` (Vulkan's NDC is
  y-down). The browser runs the program unchanged and turns the clip position back after it (WebGL is
  y-up): the same picture. The projection the browser writes is three's (GL clip z −1..1, window depth 0..1). Hammer's
  is 0..1 in both and not reversed [D 2026-12-23: rendersystemdx11 0x18003d047, SKYBOX.md §4 "No reversed depth"], so a surface's
  depth value is the same number, f·(z − n) / (z·(f − n)); a program that turns a depth back into clip space reads the scale and
  bias at 0x138 (Hammer 1, 0; here 2, −1), and 0x100 / 0x1d0 take the depth itself.
- **Well-known textures** [D names, O indices]: the engine's fallback textures (`[DAT_180897be0] vf
  0x198(index)`: 2, 8 and 0xb in the lighting buffer, §7.2) are scenesystem's `wellknown_*` set created by
  20261015 `FUN_1800c07e0` (`wellknown_grey_1x1`, `_black_1x1`, `_white_1x1`, `_white_array_1x1x1`,
  `_transparent_black_1x1(x1)`, `_grey_1x1x1`, `_one_16bit_1x1`, `_opaque_black_2x2x2`, `_black_cube_1x1`,
  `_black_2x2x2`, `_transparent_black_array_1x1`, `_black_cube_array_1x1x1`, `_white_1x1x1`,
  `_one_array_16bit_1x1x1`, `_depth_d32_white`, `_depth_d32_black`, `_checker_2x2`, `_zero_1x1_uint`). Which
  index is which is not traced [O]. The browser binds the engine textures the programs declare (`engine-textures.ts`).

### 7.7 The browser runtime (web/src/features/materials/)

- `shader-programs.ts`: /shaderinfo + the combo (lib/vfx/combos.ts: `StaticCombo(S_X, F_X)` from the
  material's features, `S_MODE_TOOLS_VIS=1`, `S_SHADER_QUALITY=1` [O], dynamic combos 0) + /shader +
  translate.
- `material-values.ts`: each material constant from the variable table (artist value, the shader's or the
  material's expression via lib/vfx/vfx-expr.ts, attribute: `g_nToolsVisMode` 1, `g_bHighlightDeprecated`
  0 for a view without HighlightDeprecated; map views pass `mapViewToolsVis(mode)`, config/tools-vis-modes.ts). Features the compiled material does not list are 0.
- `cs2-textures.ts` + thumbsrv `/texture` (TextureData.cs): every authored mip, raw texels
  (TextureCodec.None), an sRGB view where the variable says `srgb`.
- `engine-buffers.ts`: the byte images (§7.2, §7.4, §7.6 values; instance tint RGBA8 from rendercolor /
  renderamt; transform = the entity's pose).
- `cs2-material.ts`: RawShaderMaterial (GLSL3), blocks bound by hand at binding 12+ with each block's
  driver size (UNIFORM_BLOCK_DATA_SIZE), the Vulkan clip fix above, and the output through the pipeline's post
  step (LIGHTS.md §6: one program for every view; ToolsVis modes 1 and 5 up take no exposure) [D].
- `cs2-geometry.ts` + /model `tan` / `uv1` / `col`: the streams the vertex program declares
  (D_COMPRESSED_NORMALS_AND_TANGENTS=0: the normal and tangent VRF decodes, equal to the D_...=1 vertex program's own
  unpacking within 8e-7 over every packed normal, 2^21 frames, no sign differs [D, 2026-12-23]); a missing stream is zeros.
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
  channel = value * 65535, FUN_1800bff60: image format 40 = D16 by rendersystemdx11's table 0x18042d470, so depth
  1.0; its reader, the DynamicAmbientOcclusionDepth slot +80, is gathered for red only, [D] 2026-12-16), 12 `_one_array_16bit_1x1x1`, 13 `_white_1x1x1`, 14
  `_zero_1x1_uint`, 16 `_depth_d32_black`, 20 `_grey_1x1` (0xff7f7f7f), 21 `_grey_1x1x1`.
- **PerViewConstantBufferCsgo_t texture slots** [D] (client 20261015 FUN_1811fef80, word index * 4): +64
  BlueNoise, +68 BRDFLookup, +104 LowShaderQualityFallbackCubemap, +112 WetnessDroplets, +116 / +120 /
  +124 / +128 (0x8c245200 / 0xe0c148f2 / 0xa140598b / 0x10a32789): client globals loaded by FUN_1811cba30
  from `textures/dev/blue_noise_256.vtex`, `textures/dev/brdf_lut.vtex` (64x64x3 RGBA16F array),
  `materials/dev/custom_cubemap_001.vtex` (BC6H cube), `materials/dev/water_droplets.vtex`,
  `water_waves.vtex`, `water_flowing.vtex`, `snow_sparkle.vtex`, `rain_ripples.vtex`. +72 a view cube, else
  well-known 7. +76 / +80 / +84 / +88 the view attributes DynamicAmbientOcclusion / ...Depth /
  SsaoOcclusionFactor / ParticleShadowBuffer, defaults well-known 0 / 11 / 0 / 0 (FUN_1811c9aa0 sets the
  same defaults). **DynamicAmbientOcclusion is the AO proxy pass** [D, 2026-12-23], not an SSAO: AddLayersToView
  0x1811dd410 runs 0x1811d3e50 ("Ambient Occlusion Proxies Downsample Depth", then the proxies' splats) when the view attribute
  0x89b86670 is on, its default being gameinfo `Engine2/RenderingPipeline/AmbientOcclusionProxies` (csgo: 1), r_aoproxy_enable,
  and a view that sets neither 0x09fa9a71 nor 0xbad93cb2; hammer.dll writes none of the three, so its views run it. The proxies come
  from models with `ao_proxy_capsule_list` / `ao_proxy_box_list` key values (scenesystem ambientocclusionproxy.cpp);
  without one the target stays white, the browser's constant. The browser draws no proxies [O]. +92..+100 well-known 2 unless set, +108 well-known 1. +132 / +136 are not written there
  [O].
- The browser (features/materials/engine-textures.ts) folds every slot that holds a well-known 1x1 texture
  into its texel (lib/cs2-shader/fold.ts: any filtered or fetched read of a one-texel texture is that texel,
  its size 1), binds the file textures, and leaves the shadow compare (+31936) and +132 / +136 unbound [O].
  Records read only inside the envmap / probe-volume loops (0 iterations without them) fold to 0. That
  brings csgo_character's ToolsVis programs from 17-19 samplers to at most 12.
- **TextureAverageColor** [D] (materialsystem2 20261015 expression table 0x1800fa100: name, arg count,
  function): `0x18009bb70` asks RenderDevice003 vf 0x2d8 for the texture's colour, w = 1, and gives 0 for a
  non-texture argument. rendersystemvulkan (live) vf 0x2d8 `0x18008b090` -> `0x180101870` reads a
  per-texture 16-byte value that texture creation copies from the description at +0x3c (`0x1800f523e`).
  [D 2026-12-23, rendersystemdx11 20261124] It is the vtex's stored reflectivity: the vtex loader 0x18006bf90 fills the
  description from the DATA block with 0x18006a7b0, which copies the header's four floats at +4 to +0x3c (0x18006a8f9),
  and passes it to texture creation 0x180067c00 (stored at 0x180068171..0x180068199; read by vf 0x2d8 0x180030750 ->
  0x180074ab0, (1, 1, 1) for a handle that is not loaded). VRF `Texture.Reflectivity`, thumbsrv `reflectivity`.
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
  the browser pane (ANGLE D3D11). Materials are now
  linked with three's compileAsync (KHR_parallel_shader_compile) before any part uses them
  (features/materials/hooks/use-cs2-materials.ts); what stalled was measured afterwards, §7.9.1.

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
  - ANGLE's own level is /O2: `Renderer11::compileToExecutable` starts from D3DCOMPILE_OPTIMIZATION_LEVEL2 [D: ANGLE
    source, main, read 2026-12-23]. The times above were taken with /O1.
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

### 7.10 The water layer [D] (client 20261124; Hammer's "Tools" pipeline shares the CSGO one, 0x1811dd410) (2026-12-22)

Order in the frame: opaque layers, "Sky" (0x1811d63e0), then 0x1811d94f0: the dynamic and character layers, the decals
(0x1811d7300), and, with view attribute 0x7cc6c504 and r_csgo_water_refraction, "water_refract_color_resolve" and
"water_refract_depth_resolve": copies of the finished opaque colour and depth. Then WriteWaterDepth (0x1811f5b40), the
translucent layers as moment-based transparency (MBOIT), and **Water Forward** (0x1811f5d80, layer id 0x596e5326): the objects
whose material has bCsgoWater (0x181204770), no blending, LessEqual, depth written. The tool layers come later.

| attribute | variable | bound | browser |
| --- | --- | --- | --- |
| FramebufferColorTexture 0x2de612b9 | g_tRefractionMap | the colour copy, else well-known 1 (black) | `scene-copy.ts` |
| FramebufferDepthTexture 0x16d441c0 | g_tSceneDepth | the depth copy, else well-known 0 (white) | `scene-copy.ts` |
| WaterEffectsTexture 0x8f87c249 | g_tWaterEffectsMap | a target cleared to (0.5, 0.5, 0.5, 0) that particles of the game draw into | that constant |
| zeroth_moment 0x8c3871a3, MoitFinalTex 0x75966d29 | g_tZerothMoment, g_tMoitFinal | the MBOIT targets, else well-known 2 (0x1811ca270) | constant 0: full transmittance |
| ViewportExtents 0x1b0404d7 | g_vViewportExtentsTs | the viewport in the target, half a pixel in | per draw |
| ForceMixResolutionScale 0xc71a9efc | g_flForceMixResolutionScale | 1 (0.5 with r_csgo_mboit_force_mixed_resolution) | 1 |
| BlueNoise | g_tBlueNoise | blue_noise_256; PerViewConstantBufferCsgo_t +0xb0 / +0xb4 = its size − 1 (0x181202c70) | same |

- F_REFLECTION_TYPE 2 marches the reflection through the depth copy (g_nSSRMaxForwardSteps) and reads the colour copy where it hits;
  the environment map under it has no records in the editor, as for every other shader.
- ToolsVis mode 1 (3d Fullbright) of this shader is 0.5 × a hemisphere term with no albedo: the water is plain grey there.
- Browser-only, `layer-order.ts`: decals and water draw in three's opaque list, after the world and the sky and before the
  tool layers. The editor has no MBOIT targets, so the translucent draws blend over the finished water, tested against its depth;
  in Hammer the water program composites them. Helper boxes drawn with the world show in the refraction.
- The views hold display-encoded 8-bit colour, so the copy is decoded; a value past the tonemap's white point is lost.
- An expression's scalar result fills a vector variable (`.x` is xxxx): g_vRoughness (Float2) = `max(.01,1-g_flGlossiness).x`.
  One value failed the uniform's upload, and the roughness stayed 0, in every shader with such a variable.

### 7.11 Material volume textures; the foliage noise [D] (2026-12-23)

csgo_foliage's g_tNoiseMap is a Texture3D (perlin_a_z000: 64 x 64 x 256, RGBA8888, 9 mips), read in the vertex program only,
always `textureLod(…, 0.0)` with g_sTrilinearWrap (45 reads over the animation, depth and ToolsVis combos).
`materials/volume-texture.ts` uploads its top level as a WebGL 3D texture. Before, it went up as a flat texture, which WebGL
refuses for a sampler3D (~250 errors per train_zoo session).

**The wind [D]** (2026-12-23; the DLLs installed 2026-12-17, whose addresses differ from the archived 20261124 build's). Every
sway and flutter term is multiplied by PerViewConstantBufferCsgo_t +0x120.x and uses the direction at +0x110.
- **Source.** worldrenderer.dll `CWorldRendererMgr` (interface WorldRendererMgr001, vtable 0x1801a6178), vf 0x198 0x180028660
  GetWind(world, strengthFreq, offset, dir). A world has a wind of its own only as a record of the manager's (count +0x200, array
  +0x208, 0x40 bytes: +0x08 target direction, +0x14 target strength, +0x20 / +0x2c the current ones, +0x30 offset), made by
  vf 0x188 0x1800284f0 SetWind and moved by vf 0x150 0x18002a960 (r_world_wind_smooth_time 2). With no record: strength
  r_world_wind_strength 40 / 100, frequencies r_world_wind_frequency_grass 0.03 and _trees 0.003, direction r_world_wind_dir
  (0.707, 0.707, 0) normalised (0x18002c6d0), offset r_world_wind_offset_speed (0.25, 0.3, 0.2) x time.
  Convar constructors: 0x180001a50, 0x180001be0, 0x180001c90, 0x180001d40, 0x180001b00, 0x180001e20. No .gi or .cfg of the game sets them.
- **Hammer never calls SetWind**: its uses of the interface are vf 0x198 (0x1801733a0) and vf 0x160 (grass, 0x180b5b7f0,
  0x180be3520). So every Hammer view has the default wind, constant, with no gusts, **with or without a wind_controller**.
- **wind_controller** is another system: scenesystem's volumetric wind (compute programs wind_update_cs, wind_noise_cs, written at
  0x1801754e0), gated by the gameinfo key `WindController`, which no CS2 .gi has; the entity is not in CS2's FGDs. No foliage program
  reads it.
- **Who writes the constants.** client.dll `CRenderingPipelineCsgo::AddLayersToView` 0x1811de870 -> 0x18120bee0 -> 0x18121c9f0 sets the
  view attributes WindStrengthFreq (0xeb0d997e: strength, grass, trees, max(strength, 0.25)), WindDir (0x0bb9ee08, w 0) and WindOffset
  (0xcde54581); 0x1812040d0 copies WindDir to +0x110 (0x18120482e) and WindStrengthFreq to +0x120 (0x181204865). The views of the
  Particle Editor take the same pipeline (PET_LIGHTING.md §10); with no world they get the same defaults. hammer.dll 0x1801733a0
  sets them for its selection stencil layers only (six calls from SetupRenderLayers 0x180173d60).
- **Shadow views too.** `CRenderingPipelineCS2Shadows` 0x1811f23f0 chains the shadow view's attributes to its parent view's before
  it fills the buffer. csgo_foliage's Depth programs sway the same with S_ANIMATED_SHADOWS 0 and 1 (the texts are equal for both
  S_VERTEX_ANIMATION values), so foliage shadows move whatever F_ANIMATED_SHADOWS says. That switch also sets the attribute
  DoNotRenderIntoSST, a name found in none of the game's win64 DLLs, client.dll or hammer.dll.
- **Readers.** +0x110 and +0x120 are read by the vertex programs of `csgo_foliage` (all 22 animated static combos: S_VERTEX_ANIMATION
  1 / 2, S_FOLIAGE_ANIMATION 1; forward, Depth and ToolsVis) and `grasstile`. csgo_foliage reads +0x110.xyz and +0x120.x only.
  WindOffset is read by `grasstile` alone, as its variable g_vWindOffset, not from the buffer. All vertex and compute programs were
  scanned; of the pixel programs 16 static combos a shader, with no reader among them. The browser draws no grass tiles.

Port: `materials/view-wind.ts` (the values), `engine-buffers.ts` fillPerView. A still view and its shadow views draw what sways in
ticks: PERFORMANCE.md "Foliage in the wind" [browser-only: Hammer repaints every frame].

**Model thumbnails** take the same wind, in Hammer and in the port: a plant's thumbnail holds the wind-bent pose of the moment it
was drawn [D] (20261124; client.dll as installed 2026-12-17). Not compared with a picture of Valve's thumbnail cache.
- assetpreview's render (0x180025f20) draws its CToolScene (0x1806c4810): 0x1806c2b00 makes the view "ScenePreview", and 0x1806c1980 adds
  the layers of the pipeline "tools" (0x785be7a7), the client's CSGO one that Hammer's views use.
- That pipeline sets the wind of the view's first world without a condition (0x1811de870 → 0x18120bee0 → 0x18121c9f0). A world has
  a wind of its own only after SetWind (vf 0x188): assetpreview, assetbrowser and assetsystem never use WorldRendererMgr001, and
  toolscene_thumbnail.vmap holds lights, a probe volume, a post-processing volume and a sky. So it is the convars' defaults.
- Time: scenesystem 0x1800e8e40 writes +0x128 RealTime and +0x12c GameTime (what csgo_foliage reads). RealTime is CSceneSystem +0x1364,
  set by FinishRenderingViews 0x1800fc550 to Plat_FloatTime() when its argument is FLT_MAX, which the tool scene passes
  (0x1806c4afd). GameTime is set by the pipeline (client 0x18120af45), for a world without client entities to the same +0x1364
  (scenesystem vf 0x468 0x1800fbf90). The tool scene's own two 0.1 s steps (0x1806c6420) move its simulation clock, not this one.

#### 7.11.1 The depth prepass of alpha-tested materials [D] (client, scenesystem 20261124)

The forward programs of csgo_foliage, csgo_complex, csgo_environment, csgo_environment_blend and csgo_vertexlitgeneric have no
alpha test in S_ALPHA_TEST 1 (0 discards, CsgoForward and ToolsVis). csgo_lightmappedgeneric's has the prepass's own test. A
depth prepass cuts the shape out, and the forward draw keeps the pixels of equal depth. Before the port these materials drew whole quads in every CS2 view; only their shadows were cut out.

Who sets D_ALPHA_TEST_PREPASS (token 0xf23adf41, in client.dll only):
- `AddLayersToView` 0x1811dd410 (Hammer's "Tools" pipeline shares it, §7.10) calls the prepass builder 0x181205430 at 0x1811de504
  (world) and 0x1811de71d (view model). Gate 0x1811de4d0: convar `r_csgo_depth_prepass` (0x180122620, default 1), byte +0x1c7 of the
  pipeline struct 0 (0x18120aa80 copies view attribute 0xbad93cb2 there) and view attribute 0x72d3f5e0 0. Neither attribute's
  token occurs in hammer.dll, toolscenenodes, toolframework2 or scenesystem, so Hammer's views have the prepass. [O] their names.
- The builder makes three layers through 0x1811d80a0: material mode "Depth", no colour target, the forward layers' depth
  target, layer attribute D_DISABLE_DEPTH_BIAS (0x6432a6a2) 1. "Depth Prepass Large" and "Depth Prepass Small" exclude object
  flag bit 29. "Depth Prepass AlphaTested" requires it and sets D_ALPHA_TEST_PREPASS 1.
- Bit 29 is ALPHA_TEST_ZPREPASS (names: 0x1800c7c30). scenesystem 0x1800d40f0 sets it for a material with the attributes NoZPrepass
  (0xf9f526f8) and AlphaTestZPrepass (0x42e422cc): F_ALPHA_TEST 1 of the five shaders above and csgo_lightmappedgeneric. NoZPrepass
  alone sets bit 42, NO_Z_PREPASS (csgo_weapon, csgo_character, cables): the "Alpha Test" forward layers (0x1811d3830) take those, and
  their forward programs discard by themselves.

Render state (each shader's _psrs program, D_OPAQUE_FADE 0):

| | DepthFunc | depth write | alpha to coverage | bias |
| --- | --- | --- | --- | --- |
| prepass (S_MODE_DEPTH 1 or csgo_depth_only, S_ALPHA_TEST 1, D_DISABLE_DEPTH_BIAS 1) | LessEqual | yes | on | none (slope 5 without the attribute) |
| forward, S_ALPHA_TEST 1 | Equal | no | on (the program's alpha is 1) | |
| forward, csgo_lightmappedgeneric S_OVERLAY 1 | LessEqual | no | on | -64, slope -2, clamp -0.0005 |

Depth bias [D] (each _psrs program's render state variables per static and dynamic combo; all csgo and core shaders read). Every bias
below is DepthBias -64, SlopeScaleDepthBias -2, DepthBiasClamp -0.0005, and D_DISABLE_DEPTH_BIAS changes none of them:

| shader | combos |
| --- | --- |
| csgo_lightmappedgeneric | S_OVERLAY 1, alpha-tested or translucent (literals) |
| generic (csgo) | S_OVERLAY 1 (literals) |
| csgo_static_overlay, csgo_decalmodulate | all (literals) |
| csgo_complex, csgo_vertexlitgeneric, csgo_environment_blend | all, `F_DEPTH_BIAS ? … : 0`; environment_blend's S_MODE_DEPTH 1 too |
| csgo_depth_only | S_ALPHA_TEST 1, `F_DEPTH_BIAS ? … : 0` |

So the prepass of an alpha-tested F_DEPTH_BIAS material is biased like its forward draw (which tests Equal), and the prepass of a
csgo_lightmappedgeneric overlay is not: that shader has no F_DEPTH_BIAS. Users in the base game: 542 csgo_lightmappedgeneric
materials with F_OVERLAY (5 of them alpha-tested), 20 csgo_complex and 1 csgo_vertexlitgeneric with F_DEPTH_BIAS (on 56 model
references: the dust_kasbah trims, vertigo's sign_number).

Port: `materials/depth-bias.ts`, on every material built from a recipe but the shadow views' (their bias is the view's). The numbers go
to polygonOffset as they are: Hammer's depth is D24S8 (rendersystemdx11 0x18003eb80: R24G8_TYPELESS unless gameinfo sets
RenderSystem/Use32BitDepthBuffer, which CS2's does not), not reversed, as the views' canvas; measured in Edge (D3D11): units -64 =
-64 / 2^24 at any depth, factor -2 = -2 × the depth slope per pixel, and with EXT_polygon_offset_clamp never past -0.0005.
[I] The format was read for the render system's own depth buffer; the scene view's multisampled target was not traced to its
creation. Were it D32F, the constant part would be the same for window depth 0.5 to 1 and smaller nearer than that.
Map overlays (CMapStaticOverlay) [D 2026-12-23]: vf1 0x1808fcde0 -> FUN_180b9e9c0 adds a render order (FUN_180b9bc70, attribute
0x4b753e21), the tint (FUN_180b9b590), object flags and a lighting origin to each draw, and no depth bias, so an overlay has its
material's: `materials/material-depth-bias.ts`, read by `static-overlays/overlay-batches.ts` (a batch draws once it is read). All 62
overlay materials of train_zoo, cache_zoo and ancient_zoo (csgo_static_overlay, two csgo_lightmappedgeneric with F_OVERLAY) have
-64 / -2 / -0.0005; the browser's own (-1, -4) is gone.

### 7.11.2 Map overlays: blend modes [D 2026-12-23]

BlendStateDesc and render states of the _psrs programs (static combos and expressions on the features), D_OPAQUE_FADE 0. All: no
depth write, the bias above, stencil NotEqual 3, cull off only with F_RENDER_BACKFACES.

| csgo_static_overlay S_BLEND_MODE | source, destination | the program writes |
|---|---|---|
| 0 Opaque | no blending | rgb |
| 1 Translucent | SrcAlpha, InvSrcAlpha | rgb, a |
| 2 Alpha Test | no blending, alpha to coverage | rgb, a |
| 3 Mod2x | DestColor, SrcColor | mix(0.5, rgb, a) |
| 4 Additive | SrcAlpha, InvSrcAlpha | rgb, a |
| 5 Multiply | Zero, SrcColor | mix(1, rgb, a) |
| 6 ModThenAdd | DestColor, InvSrcAlpha | mix(0, rgb, a), a |

"Additive" draws as Translucent: its DstBlend is `F_BLEND_MODE == 3 ? One : InvSrcAlpha`, and 3 is Mod2x. csgo_decalmodulate is always
DestColor, SrcColor. csgo_lightmappedgeneric with S_OVERLAY: SrcAlpha, InvSrcAlpha when translucent; alpha to coverage and LessEqual,
with a test of its own, when alpha-tested.

Port: `materials/overlay-draw.ts` (state, and a vertex program that reads the tint from the batch's vertices), `static-overlays/`
(`overlay-looks.ts` materials per view mode, `overlay-batches.ts`). Mod2x, Multiply and ModThenAdd are multiplied in linear space
through a copy of the image (`materials/destination-blend.ts`, as env_decal's Mod2X); Translucent and Additive blend the encoded
colours, as every translucent CS2 surface of the views does (browser-only: the views have no linear target).
[I] The order of overlays with the same Render Order was not read; the browser keeps the order their batches were made in.

The stencil state is the same in both. The prepass program: with a multisampled target c = saturate(0.5 + (alpha - g_flAlphaTestReference) /
max(fwidth(alpha), 1e-6)), else c = alpha - reference; it discards for c < 0.001 and writes c (or 1) as its alpha, which becomes the
coverage. "Multisampled" is PerViewConstantBufferCsgo_t +0x18 (word 6), param_8 of the writer 0x181202c70; 0x1811d3830 passes whether the
pipeline's sample type (+0x198) is not 0.

csgo_environment and csgo_environment_blend compile one Depth pixel program for both values of the combo: dynamic combos share compiled
files. thumbsrv took a combo's index for its file's, and so called these missing (fixed in ShaderService.cs). The same fault served
csgo_depth_only's opaque combo (static 0, dynamic 0: ShaderFileId -1, no pixel program) the D_OPAQUE_FADE program: LIGHTS.md §8's
"Depth-only programs" note was read from that wrong pair.

**Depth mode pairs [D 2026-12-23].** `tools/re/shader_interface` compares the stages of every Depth mode program of the csgo and
core shaders: each vertex program with each pixel program that has the same value for every combo both have. Of 583 pairs of
interfaces, 565 give every pixel input a vertex output of the same location and type. The other 18 are in tools_wireframe,
lpv_debug_grid, visualize_physics, visualize_cloth, tools_sprite and test, whose shaders have a geometry program between the two.
So a draw without one never lacks an input, and `translate.ts` treats a pair that does as an error (it used to draw depth alone).

Port: `materials/alpha-prepass.ts`. The prepass is drawn right before each forward draw of the same objects instead of in a layer of
its own (browser-only: the nearest surface wins at each sample either way). The Large and Small layers are not drawn: they change no image.
Checked on train_zoo (RTX 4070, D3D11): drawing the prepass in colour changes no pixel by more than 8/255 among ~920,000 covered ones in
30 views, for all five program pairs of the map (15 pixels differ at all; 121 do between two equal draws), so the two programs' depths
are equal. Cost: docs/PERFORMANCE.md "Alpha-tested prepass".

### 7.8 Still to trace [O]

**Fullbright brightness [D, 2026-12-24]** (was [O]). Hammer's 3D Fullbright view, measured 2026-12-23 (build 2026-12-17), was
brighter than ours: 44 / 64 / 84 / 104 / 124 / 144 / 224 of 255 are 115 / 136 / 152 / 167 / 184 / 194 / 239 there. It is not a
second sRGB encode but CS2's Brightness setting, **`r_fullscreen_gamma`**, which was 1 on the PC measured:

- `post_process.vfx` ends, after the sRGB encode, with `pow(rgb, g_flFullScreenGamma · 0.45454544)`. The variable reads the
  attribute FullScreenGamma, token 0x24470a87, which the pipeline's post pass (client 20261124 0x1811ec180) writes from the
  convar at 0x1811edf1f..0x1811edf48 with no condition. AddLayersToView 0x1811dd410 calls that pass for every view
  (0x1811e323a), so **every render mode, 2D and 3D, takes it**, and PET's and ModelDoc's scenes, which run the same pipeline.
- The convar (rendersystemdx11 20261124 0x180006a50): default 2.2 (the identity), 1..4, archived in the user's
  `cs2_machine_convars.vcfg`. gameinfo.gi has `UseHardwareGammaRamp 0`, so the pass is the only place it acts. Hammer has no
  control for it: it takes what the game's video settings saved.
- pow(1 / 2.2) of our values is 115 / 136 / 154 / 170 / 184 / 197 / 240: mean error 1.3 against 2.3 for an sRGB encode.
- The rest of the chain adds no encode: SetupRenderLayers (hammer 20261112 0x180173d60) renders into `scratchcolor` (image
  format 9) and BackBufferBlit (0x180176760) copies it to the swap chain with sRGB write off (0x1801767d2).
- **What takes it**: what is drawn before the post chain (world, models, overlays, sky). The grid, helpers, gizmos, tools, F8
  wireframe, selection outline and HUD are drawn after it and take neither it nor the tonemap (BUILD_TONEMAP_MISC.md §2.7).

Port: `features/materials/fullscreen-gamma.ts`, used by `view-encode.ts`, `destination-blend.ts` (its inverse too),
`view-tonemapping.ts` and `toolscene-post/tonemap.ts`. The value is the saved setting `r_fullscreen_gamma` (local storage
`hammer.settings`), read at start-up, 2.2 when unsaved. At 2.2 the CS2 and sky programs' text is what it was. To compare with a running
Hammer, give both the same value. Limits: the programs encode before they blend, so a translucent draw blends in encoded
colour where Hammer blends in linear light first (as with the sRGB encode itself), and the Overdraw mode's additive draws take
no post step. Thumbnails are drawn in a worker, which has no saved settings: 2.2.

The barn light record writer and the CsgoForward lit path (maps with lights, the worklight), envmap records
(FUN_1801b0fb0), PerViewConstantBufferCsgo_t +132 / +136, the shadow compare state, `MatrixColorCorrect2` /
`MatrixColorTint2` / `MatrixMultiply` (materialsystem2 0x18009c090 / 0x18009c3c0 / 0x18009bf90;
environment and foliage expressions), what the GPU process does at the weapon program's first draw (§7.9.1), S_SHADER_QUALITY in Hammer, the default of view `+0xc5` (worklight), render modes 1, 2, 5
(the `FullBright` / `HighContrast` layer string at SetupRenderLayers), Hammer's post-processing after the
forward pass, the 16-unit limit (character, weapon, environment), sampler states per texture use, and
D_COMPRESSED_NORMALS_AND_TANGENTS=1 with the raw packed stream. Material thumbnails draw with the material's program since 2026-12-24 (ASSETBROWSER.md §4.1).
