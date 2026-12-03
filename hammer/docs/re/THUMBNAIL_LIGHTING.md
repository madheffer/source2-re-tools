# Model thumbnail lighting: probe volume, envmap, specular (2026-12-04)

This is the full reversing log behind ASSETBROWSER.md §4.2: what was read from the binaries [D], what was
inferred [I] and why, what is still open [O], and the searches that found nothing.

- Binaries: scenesystem.dll, client.dll and assetpreview.dll from build 20261124 (`tools/re/binaries/`), read
  with `tools/re/disasm.py` / `hdis.py`, because ReVa (:8081) was down.
- Shaders: csgo_complex and csgo_vertexlitgeneric from thumbsrv `/shader` (SPIR-V → GLSL), CsgoForward mode
  (S_MODE_TOOLS_VIS 0).
- Code: `web/src/features/models/` (thumb-view.ts, thumb-probe-volume.ts, model-thumbnail-render.ts),
  `features/materials/cs2-material.ts` (`Cs2View`), `features/materials/cs2-textures.ts`, and
  `tools/thumbsrv/TextureData.cs` (`radianceSh`).

Tags: [D] read from a binary or a program; [I] inferred, with the reason given; [O] open; [C] compared with a picture.

## 1. The scene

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
- Entity colour × brightness: client.dll `0x18021a1d0`. The defaults (255 255 255 255, 1.0) are at `0x18022d980`.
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

- [I] Atlas: `_m5` = 1, `_m7` = 0, because the texture holds one volume. The clamp is half a texel inside a face:
  (0.5/w, 0.5/h, 0.5/d) .. (1 − 0.5/w, 1 − 0.5/h, 1/6 − 0.5/d).
  - Why [I]: scenesystem's writer for +0x130 .. +0x1bf was not found. The search scripts (sweep*.py: immediate
    and displacement scans for the record offsets around 0x1801baa00) found no store.
- [D] Visibility: no visibility texture, so the slot stays the ZERO well-known texture. `_13140` is then 0, and
  `1 − dot(visibility, _m20)` is 1.

## 3. PerViewLightingConstantBufferGpu_t, as the csgo_complex probe combo reads it [D, SPIR-V offsets]

| member | offset | use |
| --- | --- | --- |
| `_m4` vec4 | 0x60 | cubemap normalization: (`lb_cubemap_normalization_max` − 1) / (1 − `_roughness_begin`), max − that; defaults 32 and 0.1 |
| `_m5` vec4[3] | 0x70 | sky ambient rows (dot with (N, 1)); weighted by 1 − probe weight |
| 0xa0 | | their lumas |
| 0x120 | | ClearColor, linear |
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

### 4.1 Where the record comes from [D, partly]

- `AddEnvironmentMapsForView` lambda: vtable `0x1805fdb90`, `_Do_call` `0x1801c9f70`. It copies from each
  CEnvMapSceneObject:
  - the matrix at +0x30 .. +0x5f, the texture at +0x270, the projection type at +0x280, +0x284;
  - mins at +0x288, maxs at +0x294, +0x2a0 .. +0x2b4, a flag at +0x2cc, a vec4 at +0x2d0 (likely `_m7`'s source).
- It pushes the entry through `0x1801c78e0` into the view's list at view +0xe3e8 (at most 0x400 entries).
- [O] The GPU writer that turns these entries into `_m16[i]` was not followed, so `_m5`, `_m6` and `_m7` are
  inferred (§6).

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
| `_m4` | 0x120 | ClearColor |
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

## 6. What the browser fills that is inferred [I]

| value | filled with | why it is inferred |
| --- | --- | --- |
| dynamic combos | D_BAKED_LIGHTING_FROM_PROBE 1, D_SPECULAR_CUBE_MAP_STATIC 0 | the combo selection for the tool scene's objects is not traced; STATIC 1 would read a per-object cube (`_m15._m0[input_6]`) instead of the binned records |
| probe atlas `_m5` / `_m7` | 1 / 0 | the record writer was not found (§2.1) |
| probe clamp | half a texel inside a face | same |
| envmap box | the volume entity's box_mins / maxs in entity space | combined volume, same entity; the copy reads mins / maxs at +0x288 / +0x294, their source not followed |
| envmap fade `_m5`, probe fade `_m3` | 1 / max(edge_fade_dist, 1e-6) | the entity's edge_fade_dists are 0; 1e6 stands for "no fade" |
| envmap tint `_m6` | (1, 1, 1) | CEnvMapSceneObject +0x2a0.. → record not followed |
| envmap `_m7` | luma of the SH convolved to irradiance / π: (⅔Y1·L11, ⅔Y1·L1−1, ⅔Y1·L10, Y0·L00), Y0 = 0.282095, Y1 = 0.488603 | no SH constant (0.282095, 0.488603, 0.886227, 1.0233 …) exists in scenesystem or worldrenderer; the probe light is irradiance / π (albedo × probe, no 1/π), so the cubemap's term must be in the same units |
| `_m15.y` | the cubemap's mip count − 1 (6) | its writer was not found |
| sun / barns | toolscene-lighting's PET fill (pickSun, directional barn records) | PET_LIGHTING.md [D] for PET's view; assumed the same for the thumbnail view |
| cascade count | 0 | Hammer's thumbnail CSM pass is not ported [O] |
| visibility textures | ZERO well-known (folded) | none is baked |

## 7. Searches that found nothing

- The scenesystem record writer for the probe `_m5` / `_m7` / clamp: scripts sweep130.py, sweep18c.py,
  sweep190.py, sweep718.py, sweepm5.py and sweeprec.py over the 20261124 binaries. No store to those offsets was
  found next to 0x1801baa00.
- SH constants: shconst.py found none in scenesystem or worldrenderer.
- Rec.709 luma (0.2126 / 0.7152 / 0.0722) is referenced together at scenesystem `0x18008ce05`, `0x18015e650`,
  `0x1801a9ebd` and `0x1801b02dc`:
  - `0x18008ce05` was disassembled. It computes luma(+0x134..) / max(ε, luma(other)) × a colour, stores the
    result at +0xc0, writes attributes through vf 0xf0 into +0x150 / +0x160, and sets flags at +0x1d8 (8; | 0x10
    from bit 23 of +0x78). That is a light object's colour normalisation, not the envmap record.
  - The other three were not examined [O]. They are the candidates for the SH → `_m7` conversion.
- 0.299 / 0.587 luma appears in many render functions and was not followed.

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
  - Fix: the thumbnail view binds its own 1 × 1 compare depth texture and 1 × 1 × 1 cookie set (`Cs2View.textures`).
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

- [O] The coins' rims shade with more contrast than Hammer's.
- [O] Thumbnail shadows.
- [O] The three luma candidates in §7.
- [O] The envmap GPU record writer.
- [O] `editor_camera` keyvalues and the bounds query (ASSETBROWSER.md §4.2).
