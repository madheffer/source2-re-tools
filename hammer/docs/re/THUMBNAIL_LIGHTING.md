# Model thumbnail lighting: probe volume, envmap, specular (2026-12-04)

This is the full reversing log behind ASSETBROWSER.md §4.2: what was read from the binaries [D], what was
inferred [I] and why, what is still open [O], and the searches that found nothing.

- Binaries: scenesystem.dll, client.dll and assetpreview.dll from build 20261124 (`tools/re/binaries/`), read
  with `tools/re/disasm.py` / `hdis.py`, because ReVa (:8081) was down.
- Shaders: csgo_complex and csgo_vertexlitgeneric from thumbsrv `/shader` (SPIR-V → GLSL), CsgoForward mode
  (S_MODE_TOOLS_VIS 0).
- Code: `web/src/features/models/` (thumb-view.ts, thumb-probe-volume.ts, model-thumbnail-render.ts),
  `features/toolscene-lighting/` (probe-volume.ts, probe-light.ts: shared with the Particle Editor and ModelDoc, PET_LIGHTING.md §9c),
  `features/materials/cs2-material.ts` (`Cs2View`), `features/materials/cs2-textures.ts`, and
  `tools/thumbsrv/TextureData.cs` (`radianceSh`).

Tags: [D] read from a binary or a program; [I] inferred, with the reason given; [O] open; [C] compared with a picture.

## 1. The scene

- The `MaterialThumbnail` rig has the same background map and no lights either, so material thumbnails use this scene too
  (ASSETBROWSER.md §4.1).
- The THUMBNAIL rigs in `tools/toolscenelightrigs.vdata` (core and csgo) have no lights of their own. Their
  background map, `maps/editor/toolscene_thumbnail.vmap`, holds:
  - light_environment "key": colour 255 255 255, brightness 1.6, angles 50 219.71 0, castshadows 1.
    - Sky: skycolor 211 226 248, skyintensity 0.96, skyambientbounce 100 100 100 0.
    - directlight 1, baked_light_indexing 1.
  - light_environment "fill": brightness 0.4, angles 4.08 45.96 −22.93, castshadows 0, skycolor 0 0 0 255,
    skyintensity 0.
  - env_combined_light_probe_volume, node id 47: origin 0, angles 0, box ±2048, voxel_size 108,
    edge_fade_dists 0 0 0, cubemaptexture and lightprobetexture empty, bakenearz 2, bakefarz 4096 [D].
- The bake lives in `content/csgo/maps/editor/toolscene_thumbnail_bakeresourcecache.vpk`:
  - `_bakeresourcecache/maps/editor/toolscene_thumbnail_baked/env_light_probe_volume_47.vtex`:
    40 × 40 × 240 BC6H, one mip.
  - `…/env_cubemap_47.vtex`: 256², BC6H cube, 7 mips, reflectivity (0.12443, 0.11917, 0.10769).
  - No visibility (`_dli` / shadow) texture is baked [D, VPK listing].
  - The names are the FGD bakeresource helper's `<prefix>_<node id>`.
  - thumbsrv mounts `content/csgo/maps/editor/*_bakeresourcecache.vpk` after the game paks (Program.cs).

## 2. The light probe volume [D]

- Layout: the six faces are stacked along z in the order +x +y +z −x −y −z.
  - Face offsets: `mix((0, 1/6, 2/6), (1/2, 4/6, 5/6), step(n, 0))`.
  - The bake is one 8 × 8-block tile per face, repeated (384 distinct BC6H blocks), because the map is empty.
  - A TinyBC decode matches VRF's decode, so the repetition is in the bake, not a decoder bug.
- Encoding: `WorldRenderer/LightProbeVolumeAlgorithm` defaults to "None" and `.../ColorSpace` to "linear"
  (scenesystem `0x18019cd40`). gameinfo sets neither, so the texels are linear irradiance.
- Which object draws it [D 2026-12-23]: toolscenenodes `0x18023ac30` (the bakeresource helper) hands the entity's keys
  (KV3) to a client.dll tool object: `ToolObjects/LightProbeVolume` (CBaseLightProbeVolume, constructor `0x18023a740`,
  key parser `0x1802823a0`) and `ToolObjects/CubeMap` (CBaseCubemap, constructor `0x1801e5e40`, parser `0x180231540`).
  - Colour: +0x70 = (1, 1, 1) from both constructors; neither parser reads a colour or a brightness.
  - The volume's fade distances +0x50 stay (0, 0, 0): its parser has no edge_fade_dists. The cubemap's +0x54 is
    `edge_fade_dists` (default 0 0 0).
  - Boxes: `box_mins` / `box_maxs`, default ∓72. Projection type +0x6c = 1 (box) for env_cubemap_box,
    env_combined_light_probe_volume and func_combined_light_probe_volume, else 0 (sphere).
- The game's own entity (C_EnvCombinedLightProbeVolume, not used by the tool scene): colour × brightness `0x18021a1d0`,
  defaults (255 255 255 255, 1.0) at `0x18022d980`.
- C_EnvCombinedLightProbeVolume schema [D]:
  - Color +0x718, Brightness +0x71c, box mins / maxs +0x768 / +0x774.
  - `m_Entity_nLightProbeSize*` +0x7a4, `m_Entity_nLightProbeAtlas*` +0x7b0.
  - Also present: m_Entity_flDiffuseScale, bCopyDiffuseFromDefaultCubemap, bDefaultEnvMap, hCubemapTexture,
    nEnvCubeMapArrayIndex, vBoxProjectMins / Maxs, flInfluenceRadius.
- The desc fill is client.dll `0x180205ea0` (desc at +0x680).
- Upload: `UploadLightProbeVolumeConstants` `0x1801ba530` → `0x1801baa00` copies `CSceneLightProbeVolumeObject`
  +0x130 into the record.

### 2.1 PerViewLightProbeVolumeConstantBuffer_t record (400 × 0x90) [D, SPIR-V offsets]

| member | offset | meaning |
| --- | --- | --- |
| `_m0` mat4x3, row-major | 0x00 | world → the volume's [0, 1]³ |
| `_m1` vec3 | 0x30 | clamp min (z already ÷ 6) |
| `_m2` vec3 | 0x40 | clamp max |
| `_m3` uint | 0x4c | irradiance texture (bindless 3D); engine slot `PerViewLightProbeVolumeConstantBuffer_t_76` |
| `_m4` vec4 | 0x50 | colour × brightness |
| `_m5` vec3 | 0x60 | atlas scale |
| `_m6` uint | 0x6c | visibility texture; slot `_108` |
| `_m7` vec3 | 0x70 | atlas bias |

Program: p′ = `_m0`(p, 1); z ÷ 6; clamp to `_m1` .. `_m2`; z × 6; × `_m5` + `_m7`; z ÷ 6; add the face's sixth;
take Σ n² × sample; multiply by `_m4`. The visibility sample is at saturate(p′) × `_m5` + `_m7`, so p′ ∈ [0, 1]³
is the volume.

- [D 2026-12-23] The writer is client.dll `0x1802813c0` (volume, CSceneLightProbeVolumeObject, entity matrix), which
  fills the object's +0x130 .. +0x1bf (`0x1802818f4` .. `0x180281cb5`):
  - `_m0`: 1 / (maxs − mins) and −mins × that, after world → entity.
  - Clamp: (0.5/w, 0.5/h, 0.5/d) .. (1 − 0.5/w, 1 − 0.5/h, 1/6 − 0.5/d) of the texture's own size (0 without one).
  - `_m5` = 1 and `_m7` = 0, unless light_probe_size_x/y/z (+0x80 .. +0x88) are above 0 and smaller than the texture:
    then size / texture and light_probe_atlas_* / texture (z × 6).
  - `_m4`.xyz = the colour; w = 1 only when is_selected_in_hammer without show_lpv_sample_grid.
  - The voxel_size / 128 factors are used only by the selected volume's sample grid.
  - gameinfo WorldRenderer/LPVEdgeBlending (csgo: 0) would grow the boxes by the fade distances (`0x180274fc0`).
- [D] Visibility: no visibility texture, so the slot stays the ZERO well-known texture. `_13140` is then 0, and
  `1 − dot(visibility, _m20)` is 1.

## 3. PerViewLightingConstantBufferGpu_t, as the csgo_complex probe combo reads it [D, SPIR-V offsets]

| member | offset | use |
| --- | --- | --- |
| `_m4` vec4 | 0x60 | cubemap normalization: (`lb_cubemap_normalization_max` − 1) / (1 − `_roughness_begin`), max − that; defaults 32 and 0.1 |
| `_m5` vec4[3] | 0x70 | sky ambient rows (dot with (N, 1)); weighted by 1 − probe weight |
| 0xa0 | | their lumas |
| 0x120 | | view attribute 0xff90c40e, else 0: 0 here (PET_LIGHTING.md §4) |
| `_m10` uvec4 | 0x130 | barn cluster header: slice word base, tile word base, words per cluster |
| `_m11` uvec4 | 0x140 | envmap cluster header |
| `_m12` uvec4 | 0x150 | probe-volume cluster header |
| `_m13` uvec4 | 0x160 | tile shift, tiles per row |
| `_m14` vec4 | 0x170 | depth-slice scale, max |
| `_m15` vec4 | 0x180 | `.y`: the reflection's mip scale, lod = `_m15.y` × sqrt(roughness) |
| `_m16[128]` | 0x190, 0x90 each | envmap records (§4) |
| `_m17[128]` | 0x4990, 0x60 each | probe box records |
| `_m18` vec4 | 0x7990 | sun: direction towards it, .w = min roughness 0.04 |
| `_m19` vec4 | 0x79a0 | sun colour |
| `_m20` vec4 | | visibility weights of the sun |
| `_m21` int | | cascade count: 0 means shadow = 1, so no atlas read |
| `_m23`..`_m29` | | cascades: bounds, fade, matrices, atlas rects |
| 0x7cc0 / 0x7cc4 | | shadow atlas / light cookie texture indices |

### 3.1 Clustering [D]

- tile = (fragcoord − PerViewConstantBuffer_t.`_m0`.xy) >> `_m13.x`, index = tile.y × `_m13.y` + tile.x.
- slice = uint(clamp(viewDepth × `_m14.x`, 0, `_m14.y`)).
- For each category header h (`_m10` / `_m11` / `_m12`), word k covers records k × 32 .. k × 32 + 31:
  `bits = cull[h.y + index × h.z + k] & cull[h.x + slice × h.z + k]`.
- All three categories index the same `g_CullBits` buffer.
- In the browser (one cluster, one word each): barns use words 0/1 (header (1, 0, 1)), envmaps 2/3 (3, 2, 1),
  probes 4/5 (5, 4, 1). Tile shift 31 and slice scale 0 put every pixel in cluster 0.

### 3.2 Probe box records `_m17[i]` [D]

`_m0` mat4x3 world → box, `_m1` mins at +0x30, `_m2` maxs at +0x40, `_m3` fade vec3 at +0x50, `_m4` uint at +0x5c
(index of the PerViewLightProbeVolumeConstantBuffer_t record).

- The weight loop starts at 0 and adds:
  - t = min(saturate((q − mins) · fade), saturate((maxs − q) · fade)), where q is the box-space position;
  - w = smoothstep(t) × (1 − accumulated);
  - it stops once the total passes 0.99.
- Irradiance = Σ w × probe sample + (sky rows · (N, 1)) × (1 − total) when total < 0.99.

## 4. Envmap records `_m16[i]` and the reflection [D]

| member | offset | meaning |
| --- | --- | --- |
| `_m0` mat4x3 | 0x00 | world → box |
| `_m1` vec3 | 0x30 | box mins |
| `_m2` uint | 0x3c | cube-array layer |
| `_m3` vec3 | 0x40 | box maxs |
| `_m4` uint | 0x4c | cube-array texture; engine slot `PerViewLightingConstantBufferGpu_t_476` (0x190 + 0x4c) |
| `_m5` vec4 | 0x50 | fade scale (xyz) |
| `_m6` vec3 | 0x70 | tint |
| `_m7` vec4 | 0x80 | the cubemap's own diffuse light as a linear function of (N, 1) |

Program (csgo_complex, D_SPECULAR_CUBE_MAP_STATIC 0):

1. Roughness: r = (rx + ry) / 2 after the geometric widening.
2. Reflection direction: R = normalize(mix(N, reflect(V, N), s(√s + r²))), with s = saturate(1 − r²).
3. Weight: as for the probe boxes (smoothstep of the box distance × fade, accumulated from 0.01, stopping
   above 0.99).
4. Box projection: q = `_m0`(p, 1), d = `_m0`(R, 0), t = min over the axes of max((maxs − q)/d, (mins − q)/d),
   and the lookup direction is mix(q + d·|t|, d, r).
5. Sample: textureLod(cubeArray[`_m4`], (dir, `_m2`), `_m15.y` × √r) × `_m6` × w. The weighted `_m7` is summed
   as well.
6. The result is (Σ sample / W) × min(luma(irradiance) / dot((N, 1), Σ`_m7` / W), max(r × `_m4.x` + `_m4.y`, 1))
   × (envBRDF + multiscatter) × AO. Luma uses (0.2125, 0.7154, 0.0721).
7. envBRDF is a BRDF LUT 2D array (PerViewConstantBufferCsgo_t +0x44, `textures/dev/brdf_lut.vtex`), layer 1, at
   (r, √(1 − N·V)) × 0.984375 + 0.0078125.
   - A = mix(lut.x, lut.y, F0).
   - Multiscatter: F′ = F0 + (1 − F0)/21, ms = A·F′/(1 − F′(1 − lut.y)) × (1 − lut.y).
8. Diffuse = (Σ direct + irradiance × (1 − (A + ms)) × AO) × albedo × (1 − metalness).
9. Direct specular is GGX with Schlick Fresnel. The sun term is skipped when N·L ≤ 0 or the visibility is 0.

### 4.1 Where the record comes from [D 2026-12-23]

- `AddEnvironmentMapsForView` lambda: vtable `0x1805fdb90`, `_Do_call` `0x1801c9f70`. It pushes each
  CEnvMapSceneObject through `0x1801c78e0` into the view's list at view +0xe3e8 (at most 0x400 entries).
- The writer is scenesystem `0x1801b0fb0`, called by the lighting writer `0x1801af7b0` for the record at 0x190 + i · 0x90:
  - +0x00 world → box from the object's matrix +0x30; +0x3c the layer (+0x2b0); +0x4c the texture (+0x270).
  - Box projection (type +0x280 = 1): mins (+0x288) − 0.1, maxs (+0x294) + 0.1; +0x50 .. +0x58 = 1 / fade distance
    (+0x2bc ..), FLT_MAX for a 0 distance; +0x5c = 0.
  - +0x60 .. +0x68 the object's position; +0x70 the tint (+0x2a0); +0x80 the vec4 +0x2d0.
- Probe box records (same function, 0x4990 + i · 0x60): mins (+0xd0) − 0.1, maxs (+0xdc) + 0.1, 1 / (+0xe8 ..) or FLT_MAX.
- `_m15` (0x180) = (face size, log2(face size) − 3, log2(face size), 0), face size = gameinfo
  WorldRenderer/EnvironmentMapFaceSize (`0x18019c5d0`; csgo 256): **`_m15`.y = 5**, in every view.
- `_m7` is made by client.dll `0x180230d50` (`0x180231256` .. `0x1802313d6`) from the stored radiance SH (§4.2, read by
  `0x180228b00`; a cubemap without it gets L00 = 2 per channel and an error log):
  - L = 0.2126 · tint.r · R + 0.7152 · tint.g · G + 0.0722 · tint.b · B for L00, L1−1, L10, L11;
  - M = the entity's rotation, v = 0.325735 (⅔ Y1) · M · (−L11, −L1−1, L10), w = 0.282095 (Y0) · L00;
  - w > 0: v × 0.99 w / |(v, w)| (when that length is above 0.99 w, i.e. always); else (0, 0, 0, 0.01).

### 4.2 The stored radiance SH [D]

- `env_cubemap_47.vtex_c` carries VTEX_EXTRA_DATA_CUBEMAP_RADIANCE_SH.
- Extra-data table at 0x424: count 1, then the entry (type 5, offset 8 relative to the field, size 8).
- The entry's 8 bytes at 0x434 are an array header (relative offset 8, count 27), so the floats start at 0x43c:
  27 floats, L2 SH per channel R, G, B, each in the order L00, L1−1, L10, L11, L2….
- VRF's `Texture.ExtraData` keeps only the 8-byte header. thumbsrv `TextureData.RadianceSh` finds that header in
  the file after the data block's start and reads the floats it points to.
- Values: R = 0.43364, 0.05451, −0.01718, −0.00826, …; G L00 = 0.41490; B L00 = 0.37430.
- Check: L00 × Y0 (0.282095) = 0.1223 matches the reflectivity's 0.1244, so the SH is a plain radiance
  projection with no pre-convolution.

## 5. csgo_vertexlitgeneric in CsgoForward [D]

- The rules VS `Requires(S_SHADER_QUALITY, S_MODE_TOOLS_VIS)` and PS `Requires(S_MODE_TOOLS_VIS,
  S_SHADER_QUALITY)` leave only quality-0 programs outside ToolsVis (LIGHTS.md; the materials code already takes
  quality 0).
- Its PerViewLightingConstantBufferGpu_t block (SPIR-V offsets):

| member | offset | meaning |
| --- | --- | --- |
| `_m0` | 0x70 | sky rows |
| `_m1` | 0xb0 | AO-proxy lights |
| `_m2` | 0x100 | cone strengths |
| `_m3` | 0x110 | ambient strength |
| `_m4` | 0x120 | 0 (PET_LIGHTING.md §4) |
| `_m5` | 0x130 | barn header |
| `_m6` | 0x150 | probe header |
| `_m7` | 0x160 | tile |
| `_m8` | 0x170 | slices |
| `_m9` | 0x180 | `_m15` in the complex layout |

  This program reads no envmap records.
- Reflection: cube(LowShaderQualityFallbackCubemap, PerViewConstantBufferCsgo_t +104 =
  `materials/dev/custom_cubemap_001.vtex`, R, lod `_m9.y` × √r).
  - The sample is multiplied by the analytic env BRDF (Karis' polynomial, 1.04 / −9.28 constants).
  - Then by normalize(L + 0.001) × clamp(|L|, 0, 1.75), with L = direct diffuse + probe irradiance.
  - Then by (1 + normalize(irradiance + 0.001) × 0.5) × AO.

## 6. What the browser fills

| value | filled with | source |
| --- | --- | --- |
| dynamic combos | D_BAKED_LIGHTING_FROM_PROBE 1, D_SPECULAR_CUBE_MAP_STATIC 0 | [D] scenesystem `0x180079ec0`, below |
| probe and envmap records | §2.1, §4.1 | [D] |
| sun / barns | toolscene-lighting's PET fill (pickSun, directional barn records) | PET_LIGHTING.md [D]: the same toolscenenodes map node |
| cascade count | 3, or 0 on the preview plane | the key light's cascades, §6.2 |
| visibility textures | ZERO well-known (folded) | none is baked |

The combos [D 2026-12-23], from the draw primitive's flags (+0x62):

- FROM_PROBE = bit 6 = the object's flag bit 41 (`0x180078b29`), set by `0x1800d41a9` when a material has
  `NeedsLightProbe` and its mesh has no lightmap or vertex light (draw flags 0x18). Every lit CS2 shader declares it.
- CUBE_MAP_STATIC = bit 12 = the object's flag bit 40, with gameinfo
  `ResourceCompiler/WorldRendererBuilder/UseStaticEnvMapForObjectsWithLightingOrigin` (csgo: 1). `0x1800d41a9` sets
  bit 40 for an `environmentmapped` material that is not `environmentmappeddynamic`; every CS2 shader with the first
  has the second. Otherwise the bit comes from the model helper, for a model with a lighting origin
  (assetpreview `0x1806a1380`, hammer `0x181430410`: the origin is not FLT_MAX). A thumbnail's model has none.

### 6.1 The rig map's env_sky: hidden in the file [D 2026-12-25]

`toolscene_thumbnail.vmap` holds an env_sky (node 50, `materials/editor/toolscene_nuke_environment.vmat`, brightnessscale .75, StartDisabled 0),
and every cached picture has a flat background. The map itself says why: its `visbility` element (CVisibilityMgr) lists one node, 50, with
`hiddenFlags` 1, the flag Hammer's quick hide sets (SELECTION.md). `toolscene_default.vmap`, whose sky PET does show, hides nothing.

- toolscenenodes 20261124 reads `nodes` and `hiddenFlags` (0x1802ed1f0) into the manager's table (0x1802eef20). The document's visibility
  test 0x18020b3e0 asks the world's manager for flags 0xb (0x1802eee80) unless Show All (doc +0xa5f) is on; 0x18020dc50 gives the answer to the node's
  vf 0x608 (0x1801b5ea0: +0x370, then 0x1807c1350 takes the node's objects out of the scene).
- So no sky is drawn, as the pictures show, and the port draws none.

What was ruled out before that was found [D]:

- The attribute `rendersky` (0x987b4595): assetpreview clears it at 0x1800259d0 only when the rig's `m_bRender3DSkybox` is off; its default is on
  (0x1806ee949, also in the defaults the loader falls back on, 0x1806f615e), and no shipped rig sets it. Client's own default is 1 (0x1811dd842).
- The Sky layer's other gate, attribute 0x72d3f5e0 = 0 (0x1811dedf8): nothing in assetpreview or pet sets it.
- The helper: toolscenenodes' CSkyboxHelper makes the object (0x180245c60) while its enabled byte +0x9c is set, which its base constructor does
  (0x1802eb8c0). The map is added to each thumbnail's scene with all its worlds (toolscenenodes 0x18005ef80).
- The rig's own `m_Sky` (+0x80, 0x1806df7cd) only adds a sky when it is loaded. With a background map or such a sky the scene's +0x10d0 is 1;
  that goes to `renderssao` (0x1806c1a87), which the CSGO pipeline does not read (UI.md), so it does not hold the sky back either.

### 6.2 Shadows (2026-12-25)

- **They are on** [D, assetpreview 20261124]. `0x1806c0bd0` hands the view builder `0x1806c1980` the scene's floats
  `0xfc61280c` (default 1) and `0x660d3c06` (default 0), which nothing in the module writes. `drawshadows` (`0x958fd22c`) is
  then 1, unless the scene attribute `0x1c79b032` is 0: only the 3D widget's Shadows switch writes that one (`0x1806d6c9d`,
  `0x1806d884d`). A view's own shadow flag +0x5736 is 1 from its constructor (scenesystem `0x18011d2fb`: the dword 0x000100ff at +0x5734).
- **The model casts into every light** [D]. `0x18069faf0` runs the switch of hammer's `0x18142eb00` (LIGHTS.md §9) on the
  byte of the instance's vf 0x48 (`0x1806cb500`: node +0x104 == 0). The node's constructor sets +0x104 to 1 (`0x1806cad77`):
  byte 0.
- **The light** [D]: the map's key has castshadows 1, directlight 1, cascadecrossfade .1, cascadedistancefade .05 and no
  cascade counts or distances: 3 cascades of 2048 with the light's own split (LIGHTS.md §8). The fill has castshadows 0.
- **How far** [D]: no tool scene sets the view attribute `0x7b2a64e1` (Hammer's ShadowFarPlane), so the split ends at
  scenesystem's default 1000 or at the camera's far plane.
- **Picture** [C]: the cached tile of a railing (hotel_railing001) has a dark band on its panels right under the cap.
- **Port**: `models/thumb-csm.ts`, drawn with each part's Depth program right before the picture (three more draws of the
  model per tile; one 4096 x 4096 D16 texture for the worker, 32 MB, and 16 MB for the colour WebGL wants beside it). The
  preview plane is flat and alone, so no shadow on it can show: it draws with 0 cascades [browser].
- PET's and ModelDoc's previews draw the cascades as well: PET_LIGHTING.md §9d.

## 7. Searches that found nothing

- The record writers were looked for in scenesystem only; the probe record and `_m7` are made in client.dll (§2.1, §4.1),
  which also holds the SH constants (0.282095, ±0.325735).
- Rec.709 luma at scenesystem `0x18008ce05` is a light object's colour normalisation, not the envmap record.
- 0.299 / 0.587 luma appears in many render functions; the records take the Rec.709 weights (§4.1), so none of them is theirs.

## 8. Browser engineering found on the way

- **three 0.187 uploads only level 0 of a `DataArrayTexture`** (WebGLTextures.js: texStorage3D with all levels,
  then texSubImage3D for level 0 only).
  - Every cube-map array (the translator's cube arrays are 2D arrays of six faces) therefore read black at any
    lod above 0. That hit the viewport's lit metals too.
  - Fix: `CompressedArrayTexture` in RGBAFormat / HalfFloatType, whose path uploads each mip with texSubImage3D.
- **The worker's draws failed with GL_INVALID_OPERATION.**
  - Cause: the shadow atlas (a DepthTexture the viewport's CSM pass renders) and the light cookie render target
    are never initialised in the thumbnail worker. three bound its empty texture (no compare mode) to the
    `sampler2DShadow`, which WebGL rejects at draw time.
  - Fix: the thumbnail view binds a compare depth texture (§6.2) and a 1 × 1 × 1 cookie set of its own (`Cs2View.textures`).
- `cs2Material(path, tint, view, own?: Cs2View)` takes a view of its own:
  - its own EngineView images, dynamic combos and engine-texture slot overrides;
  - the recipe key carries `@name`;
  - `dropRecipe` frees a recipe's material textures that no other built recipe holds (`dropCs2Texture`).

## 9. Results [C]

Means of the non-grey pixels, against the base game's `tools_thumbnail_cache.sqlite3`:

| model | look material + probe | CS2 programs | Hammer |
| --- | --- | --- | --- |
| nuke_sign_arrow_down | 220 | 227 | 234 |
| maptoken_chinatown / downtown / overgrown | (199, 171, 104) | (167, 143, 89) | (159, 145, 107) |

Wind: a plant is drawn wind-bent, at the clock of the moment, as in Hammer's (SHADERS.md §7.11 "Model thumbnails").

- [O] The coins' rims shade with more contrast than Hammer's.

