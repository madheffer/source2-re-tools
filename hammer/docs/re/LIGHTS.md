# Map lights in Hammer's lit 3D views (barn lights, sun, shadows, cookies, fog)

How CS2 Hammer lights a map in the render modes Direct / Indirect / Direct + / All Lighting (UI.md: 3, 4, 5, 6),
from hammer.dll 20261112 (Ghidra project "hammer", ReVa :8081, `/hammer.dll`), scenesystem 20261124 (same
addresses as 20261015 for every function below; checked on each), client 20261124, and the forward-lit
programs of the game's shaders (thumbsrv `--shader-src`, `S_MODE_TOOLS_VIS=0`). Tags as everywhere: [D] read
from the binary, [I] inferred, [O] open, [W] waits on a file that cannot be read now (named with it; the shader
VPKs while the CS2 content lock holds). HELPERS_LIGHTS.md §3-§4 keeps the intensity rules (FUN_1807dc910,
already ported in `map-lights/light-units.ts`); this file is the path from a light entity to the pixel.

Approach of the port: the lit views draw map meshes and models with their material's **CsgoForward**
program (S_MODE_TOOLS_VIS=0; SHADERS.md §7.1), translated whole like the ToolsVis programs, and the browser
fills the engine buffers those programs read the way scenesystem fills them. The light sum, the falloffs,
the barn-door shape, the cookies, the shadow PCF, the sun, the sky ambient and the fog are then the
program's own statements; only the buffer contents are ported code.

## 1. The light record the forward program reads [D]

csgo_complex PS (static combo 5120 = `S_SHADER_QUALITY=1`, every feature 0, dynamic 0), `g_BarnLights`
record `_200`, 480 bytes (offsets from the SPIR-V, `lib/cs2-shader/spirv-layout.ts`):

| offset | member | what the program does with it |
|---|---|---|
| 0x000 | m0 mat4 (row major) | `p = m0 · (posWs, 1)`, `p.xyz /= p.w`: inside when `-1 < x, y < 1`, `0 < z < 1` |
| 0x040 | m1 mat4 | not read by the forward program |
| 0x080 | m2 vec4 | xyz light point (world), w = D: `w != 0` point light with `D / max(d², D)`; `w == 0` directional (xyz = direction to the light) |
| 0x090 | m3 vec4 | `smoothstep(0,1, m3.x + m3.y·d)` range fade; `m3.z > 0`: `smoothstep(0,1, z·m3.z)` near skirt; `m3.w > 0`: `smoothstep(0,1,(1-z)·m3.w)` far skirt |
| 0x0a0 | m4 vec4 | rgb colour; w = cookie: 0 none, > 0 2D cookie layer, < 0 the omni (lat-long) cookie layer -w |
| 0x0b0 | m5 vec4 | the light's world rotation quaternion (x, y, z, w): forward / left / up rebuilt in the program |
| 0x0c0 | m6 vec3 | `saturate(m6.x + m6.y · dot(forward, normalize(tube-closest point)))` the omni spot cone; m6.z tube half length (along left) |
| 0x0d0 | m8 vec4 | shadow atlas rect (offset xy, scale zw); `m8.z > 0` = shadowed |
| 0x0e0 | m9 vec4 | no cookie: barn edges x, y (smoothstep(1, m9.x, |x|) …) and z = the rounded-rectangle exponent (0 = plain); cookie: atlas rect |
| 0x0cc | m7 uint | the luminaire's shape (§2 "Luminaires"); 0 none. Only the ToolsVis programs read it and m16..m20 |
| 0x140 | m16..m20 | its centre and size, then four points (+0x150, +0x160, +0x170, +0x180); +0x15c scale, +0x16c radius, +0x18c 1 / size |
| 0x100 | m11 float | min roughness (max with the surface roughness) |
| 0x104 | m12 float | shadow strength: `mix(1, pcf, m12)` |
| 0x108 | m13 uint | flags: 1 = a Static light (attribute 0x13f3a172; ToolsVis programs only, TOOLS_VIS.md "Lit views"), 4 = shadow rect rotated (x, y swapped) |
| 0x110 | m15 mat4x3 | clip box: lit only where `|m15 · (p,1)| <= 1` (all zero = everywhere) |

The loop runs over the bits of `g_CullBits[tile] & g_CullBits[slice]` (lighting buffer 0x130-0x170), so a
light the binning leaves out of a cluster is skipped; every light the program would light is inside its own
m0 / m15 test, so a binning that puts every record in every cluster gives the same sum. The binning [D, scenesystem
20261124]: CLightBinnerGPU (vtable 0x1805fe6a8) fills the cull bits on the GPU. Its CPU half, ComputeCullBitsGPU
FUN_1801b2850, writes each record's screen rect, depth range and silhouette (FUN_1801ad810) for two compute kernels,
`compute_tile_cullbits` and `compute_depthbin_cullbits` (convars lb_enable_binning, lb_tile_pixels, lb_bin_slices).
A kernel only clears the bit of a record that no pixel of the tile / slice can reach, and every pixel then runs the
record's own m0 / m15 test, so the kernels change the work, never the sum. The port bins every record into one tile
and one depth slice. [D 2026-12-24: both kernels read, I_CLOSED_G26_ENGINE.md, round two]

**How many records** [D, scenesystem 20261124, 2026-12-24]. The buffer `barnlightconstants` has 0x140 = 320 records
(0x18019dd14). Before the upload (0x1801b2450) the gathered list is sorted (0x1801cc930) and cut to 0x13b = 315
(0x1801a9aa1..0x1801a9b11; the convar `lb_max_visible_barn_lights_override`, default -1, can only lower it). The order
(comparator 0x1801a9e70): +0x1bc down (1 for every light, 0x18019df0b); squared distance of the light's origin from the camera, up;
luma of its colour (0.2126, 0.7152, 0.0722), down; its transform's first column along the frustum's forward (+0x184: 0x1804a8450
multiplies it by the slice distances), up; the description's bytes (0x1804a2230). The sun's record leaves the list after the cut (0x1801a7fd0).
Port: a uniform block of WebGL2 holds 64 KiB, 136 records. A map with up to 136 records draws from one block, as before (it was 64).
A map with more draws its lit views with programs of three blocks, 136 + 136 + 43 = 315 records (`lib/cs2-shader/barn-blocks.ts`,
`materials/barn-view.ts`), and `map-lights/light-select.ts` keeps the engine's 315. Left: the port asks whether a light's bounding
sphere reaches the view where the engine's culler takes its box, and the sun always keeps its place (it takes one of the 315 in both; the engine's
sort could cut it). The gather (0x18019fe30) leaves out a light whose colour (+0x1a4..+0x1ac) is all 0; that colour, which the order
reads too, is the one the light style left there (§13), so `keptLights` sets the styles' colours before it cuts.

## 2. Hammer: the light entity → a 300-byte barn light description [D]

`CBarnLightHelper` (vtable 0x181759280; light_omni2, light_barn, light_rect):

- **Keys** (vf15 0x1808051a0, the per-key update): size_params +0x108, shear +0x100, enabled +0xec,
  rendertocubemaps +0xd4, bakespeculartocubemaps +0xd8, directlight +0x114, bouncelight +0x115,
  bouncescale +0x118, castshadows +0x11c, contactshadow +0x11d, forceshadowsenabled +0x11e, shadowmapsize
  +0x120, fog +0x124, fogshadows +0x12c, minroughness +0x130, fade_size_start/end +0x144/+0x148,
  shadowfade_size_start/end +0x14c/+0x150, targetname +0x198, altcolor +0x134, altcolorbrightness +0x140,
  range +0xf0, shape +0xf4 (0x180c310c0: `x > 0 ? saturate(x)·0.875 + 0.125 : 0`), skirt +0xfc (saturated),
  skirt_near +0xf8 (saturated), lightcookie +0xb8 (a "LightCookie" resource), light_style +0xc0 (a style
  object +0xc8), fogstrength +0x128 (stored as 2^x).
- **The description** FUN_1807d9a60(desc[], max, out, entity, …, flags) — the preview's light_barn (vf78
  0x1808063d0) calls it with max 1 and flags 0: one unsplit description. [D] 2026-12-18: light_omni2
  (COmniLightHelper vf78 0x18080b5f0) and light_rect (CRectLightHelper vf78 0x180808c80) build their own:
  FUN_180c2fb90 with split = castshadows (+0x11c) != 0, or fog (+0x124) with FUN_180804720 (fogshadows +0x12c,
  −1 → castshadows); split gives 1 / 5 / 6 frusta (omni) or 5 (rect), **each its own scene object** (light attribute
  0xfd982dcb = the piece count), else the one box description. `lib/lights/omni-split.ts` (unicorn vectors
  `omni-split.vectors.json`), `light-entity.ts` `barnLightDescs` / `splitsShadows`. Key types (vf15): castshadows and
  fog V_StringToUint8, fogshadows V_StringToInt32; ctor 0x180802750 defaults directlight 2, bouncelight 1, castshadows 1,
  fog 0, fogshadows −1 (CS2's FGD: castshadows 2, directlight 1).
  - shared: `size_params` default (16, 16, 0.0625), x, y clamped >= 1, z >= 0; `range` default 256 clamped
    [1, 2·maxcoord·√3]; `shear` (0,0); `skirt_near`, `skirt`; colour = `color` (colormode 0) or the blackbody
    of `colortemperature` (colormode 1, FUN_18009a650).
  - light_omni2: FUN_180c2fb90(desc, colour, split 0, range, outer, inner, tube length, skirt, 1). Shapes 0
    sphere / 3 → FUN_180c2e0e0, 1 / 2 tube → FUN_180c2e150(…, 2 == capped).
  - light_rect: FUN_180c2fb90 with outer 90, inner 0; shape 0 → FUN_180c2dd60 (rect), 1 → FUN_180c2db90 (disk).
  - light_barn: the frustum FUN_180c31270, apex FUN_180c2f8f0 (HELPERS_LIGHTS.md §4.1), skirts FUN_180c31100,
    soft edges `1 - soft_x/y` clamped [0, 0.9999999] at +0xa0/+0xa4, shape +0xa8, luminaire (FUN_180c2fa70).
- **The scene light** (vf78 0x1808063d0): `g_pSceneSystem` vf 0x128 (scenesystem 0x1800d05b0: object flags
  0x1008, description copied to object +0xf0), then the attributes (FUN_180806a60): bounce 0x266c41fb, direct
  0x89af0fd4 (1 / 0, HELPERS_LIGHTS.md §3), fog flag 0x1776771, fog scale 0xe615a6e8, castshadows 0xdee74b50,
  minroughness 0x230dbc02, contactshadow 0xc8c4099d, altcolor × brightness 0x64ea448f, the bake flags
  0xf69dd08a / 0xebbff45a / 0xf4cb136 / 0x13f3a172 / 0x68bf6d75 / 0x33c70d35, then in vf78 0xfd982dcb = 1,
  0x6076c0ed = fogshadows (castshadows when unset), 0xdf408d62 = forceshadowsenabled; transform at object
  +0x30 (3×4, FUN_180806e10); object +0x260 = fade_size_start, +0x264 = 1 / max(start − end, 0.0001),
  +0x268 / +0x26c the same for the shadow fade. A light_style draws a RandomFloat phase over its dimmer's domain
  (§13).

### Luminaires [D 2026-12-25]

The description's +0xec is a shape, +0xf0..+0x128 its data and +0xc0 a scale (× D when D ≠ 0). Port `lib/lights/luminaire.ts`, checked against both DLLs in unicorn (`tools/re/lights/luminaire_emu.py`).

| shape | hammer | data | scale |
| --- | --- | --- | --- |
| 1 rectangle | 0x180c2dd60 | corners (0, ∓x, ∓y) from the apex | π / 4xy |
| 2 disk | 0x180c2db90 | centre, half axes (0, x, 0) and (0, 0, y) | 1 / xy |
| 3 sphere | 0x180c2e0e0 | centre, radius | 1 / r² |
| 4 tube, 5 with caps | 0x180c2e150 | ends (0, ∓l, 0), radius | 1 / rl, 1 / (rl + r²/2) |

light_omni2 (0x18080b5f0): `shape` 0 a sphere, 1 a tube, 2 one with caps, of `size_params`; light_rect (0x180808c80): 1 a disk, else a rectangle; both on every piece of a split light. light_barn
(0x1807daa66): `luminaire_shape` 1 a disk, 2 a rectangle, its size from `luminaire_size` (1..90 degrees) and `luminaire_anisotropy` by 0x180c2fa70: tan(half) × (√D + 100). scenesystem 0x1804a65f0 moves
them to the world, 0x1801b14b0 writes them to the record. A light with D = 0 (a direction, no place) has its luminaire a million units along that direction from the **view's origin** (view +0x10),
not from the map's; `eye` in `barn-record.ts`.

## 3. scenesystem: the per-view light record and the GPU record [D]

- Gather (barn lights) FUN_18019fe30: skips objects whose colour (+0x1a4..+0x1ac) is zero, then builds a
  0x640-byte record: +0x18 the description, +0x144 the transform, +0x1b8 = 1 − saturate((fade_start −
  size)·inv) (size = the per-view object entry +0x1c [D]: the culler walker 0x1800f0460 builds the 0x20-byte visible
  entry, +0 the object, +0x18 the distance (sqrt at 0x1800f0f24), +0x1c the screen size 0x18004c390 of the
  object's world bounds (0x1800f0ac0 / 0x1800f0aef) × {1, 1.5, 2, 4}[(obj +0x9a >> 2) & 3] (1 for lights); the entry
  reaches FUN_18019fe30 through 0x1801c1e50. CLightBinnerGPU::GatherIndirectBounceLights lambda_2 0x1801a36f0 is the
  other producer: the same 0x18004c390 over the world AABB. Port: `lighting-images.ts` screenSize), +0x1c0 direct (0x89af0fd4),
  +0x1c4 fog scale, +0x1c8 bounce, +0x1e0 / +0x1e4 = 1 − the shadow fade, +0x1ea baked index (0xd59b1248),
  +0x210 the min roughness vec4 (0x230dbc02).
- Description → world, FUN_1804a65f0(desc, out, transform): out.m0 = desc.m0 · inverse(transform);
  out.m1 = transform · desc.m1; out +0x90 = transform(apex) (a direction when D = 0); the rotation
  quaternion out +0xd0 = transform rotation · desc +0xd0; the shape points transformed.
- GPU writer FUN_1801b14b0 (vf 0x70 of CLightBinnerGPU): m0 = out.m0; m2 = (out +0x90, D); m3 = (out +0xc8,
  +0xcc, +0xac, +0xb0); m4.rgb = out colour × record +0x1b8 × (+0x1c0, or +0x1c4 in the fog pass);
  m4.w = cookie (`(index + 0.5) / count`, negated for flag 2) with m9 = (0, 0, 1, 1), else 0 with
  m9 = (out +0xa0, +0xa4, +0xa8); m5 = out +0xd0; m6 = out +0xe0..+0xe8; m8 = the shadow rect; m11 =
  max(0.04, +0x210); m12 = +0x1e0 (+0x1e4 in the fog pass), zeroed without a shadow rect; m13 flags (1
  +0x206, 2 +0x203, 4 +0x208 rotated, 8 baked index set, 16, high 16 bits +0x1fc); m15 only with flag 0x100.

## 4. Hammer's view: attributes per render mode [D] (CMapView 0x1801773f0, SetupRenderLayers 0x180173d60)

Names found by MurmurHash2 (lower case, seed 0x31415926): `directlighting` 0x1f900c45 = 1 in every lit
mode; `indirectlighting` 0xdb409112 = 1 for view type 4, render modes 4, 6, 7, and GPU mode 9 sub-mode 2;
`rendersky` 0x987b4595 = 1 in view type 5, else (type 3, mode not 9 or sub-mode 2) the Draw Skybox option
(+0xcb); `rendertranslucent` 0xf820ab6c; `renderdecals` 0xa2fc1ab8 = 1. `rendersun` 0xd32ae2c4 = 1 for modes 3, 5, 6, 7, 9 (mask 0x2e8) or view type 4;
`drawshadows` 0x958fd22c from view +0xc8, `renderreflections` 0xa5629c23 and `EnvironmentMaps` 0xae401481 from +0xcd. `ClearColor` 0x3bd56002 = the
setting g_HammerSettings +0x140 (RGB bytes, alpha 255), which the settings constructor 0x180846f80 zeroes and
nothing else writes: **(0, 0, 0, 1)**. The lighting buffer's 0x120 (the flat ambient the program adds to the
diffuse sum) is view attribute 0xff90c40e (PET_LIGHTING.md §4): Hammer writes (0, 0, 0, 0) in lit views
(0x1801774c2) and (1, 1, 1, 1) only in wireframe and the fullbright unlit path.

## 5. The lit-mode attributes in client.dll [D] / the object type flags [D]

- client.dll 20261124 "LightBinnerCsgo" layer (0x18121d4c0, the CS2 pipeline Hammer's views run: gameinfo maps
  "Tools" to "CSGO"): required object flags 0x1000 (every light: scenesystem creates them with 0x1008, vf 0x128
  0x1800d05b0 / vf 0x130 0x1800cff50); excluded: 0x40000 without `directlighting` (and the ToolsVis mode's own
  flag), 0x80000 without `indirectlighting`, 0x2000 without 0xd32ae2c4, 0x20000 without `EnvironmentMaps`,
  0x4000 without 0x4c6efa09. scenesystem's own "ForwardLightSetup" (0x1800babc0) builds the same choice from
  the same attributes.
- Which objects carry them [D, scenesystem 20261124]: the description allocators OR the type into the object's
  +0x78. Lights, directional and spot lights (0x1800cc930) and barn lights (0x1800cd8c0): 0x41000 (direct). Env
  maps (0x1800ccac0): 0xa1000 (indirect | env map). Light-probe volumes (0x1800cd300): 0x85000 (indirect | probe
  volume). 0x1000 is every light (creation flags 0x1008, vf 0x58 → vf 0x240 0x1800d5260). Hammer's helpers add
  0x1000 / 0x1200 (env map / probe helpers 0x18080b5e0 / 0x180808c70). No writer sets 0x2000: `rendersun` (0xd32ae2c4)
  is read only by the binner layer (excludes 0x2000) and ForwardLightSetup; the client's other sites (0x180e56b75,
  0x180e5f637, 0x18079796a, 0x180e56e05, 0x180e58f0c) write it. ForwardLightSetup's choice: indirect 0 + direct 1 →
  required 0x1000, excluded 0x4000; indirect 1 + direct 0 → required 0x5000; both → 0x1000; neither → none
  ([0x91] = −1); `rendersun` 0 → excluded 0x2000. The client layer takes the ToolsVis table 0x182251c80 (16-byte rows:
  name, mode, +0xc direct, +0xd indirect; 0x29 rows, e.g. CSM_CASCADE / CSM_SHADOWS direct 1 indirect 0,
  CUBEMAP_REFLECTIONS 0 / 1).
- Hammer's attributes (0x1801773f0): mode 0 zeroes them all; otherwise `directlighting` = 1 always (line 132),
  `indirectlighting` = 1 for view type 4 and modes 4, 6, 7 and 9 (sub-mode 2), `rendersun` for the mask 0x2e8
  (modes 3, 5, 6, 7, 9) or view type 4. **But the light objects are only there in some modes** [D 2026-12-24]:
  the view build 0x180184810 (at 0x180184c50) adds the document's AllViewsDirectLight world (0x181442440, every light)
  only for render modes 3, 5, 6, 7, 9 (the mask 0x2e8) and view type ≠ 4, and the AllViewsIndirectLight world
  (0x181442450) for 4, 6, 7 and 9 sub-mode 2; external maps (reference_map, skybox_map, global_map entities; not prefabs) follow through 0x180178040 (0x08 direct, 0x10 indirect, 0x20
  particles, 0x40 sky, 0x04 main). So **Indirect Only (4) has no light and no sun** (mode 5 never reaches the lit path: 0x1801773f0 sends it through the fullbright block,
  UI.md "Render-mode attributes", 2026-12-11). Port: `MapLights.tsx` (`NO_LIGHTS` in Indirect).
- **Draw Shadows** (F10, view +0xc8) [D 2026-12-24]: the attribute `drawshadows` is read by the reflection views only.
  The switch is SetupRenderLayers (0x1801748c4..0x180174962): scene view vf 0x180 (scenesystem 0x180122180 → view
  +0x5736) with view type 3+, mode > 2 and ≠ 5, and +0xc8. The light binner 0x1801a8150 copies it (vf 0x178) to +0xe539:
  off → no cascades and no barn shadow rectangles (0x1801a3980), no atlas (0x18019eea0). With no CSM light the sun is the
  first directional light and has no sky ambient (PET_LIGHTING.md §3). Port: `unshadowed()` in `scene-lights.ts`.
- **The sky ambient does not depend on `indirectlighting`** [D 2026-12-25]: scenesystem 0x1801af7b0 writes LB 0x70-0xa0 from the CSM sun's light
  object (view +0xebd8) whenever there is one. So **Direct** has it, and has no light probe volume to replace it: a map whose
  strong skyintensity is held back by a volume (cache_zoo, 8.25) is close to white there, in Hammer's arithmetic too. `indirectlighting` and `rendersun`
  only choose the objects of the binner layer (0x18121d4c0, §5).

## 6. Hammer's view post-processing [D]

- The CS2 pipeline (client 0x1811ec180) takes the view's blended post-processing state from view attribute
  0xdeff7e36 (BUILD_TONEMAP_MISC.md §2.8 has the volume's part; Hammer sets it from the map's post_processing_volume when the Post Processing option is on,
  SetupRenderLayers 0x180173d60 at 0x180174589); without one it asks CPostProcessingSystem vf 0x68
  (materialsystem2 0x180057360) for the default, whose tonemap is 0x180056df0. CS2's gameinfo.gi sets
  Engine2/RenderingPipeline `Tonemapping_DefaultFilmicLinear 1`, which picks shoulder 0, linear strength 0.001,
  linear angle 0.001, toe 1 / 1 / 1, white point 1.5 stops: normalised at 2^1.5 the curve is linear, so the
  display is min(2.8 · c · g_flToneMapScalarLinear, 2^1.5) / 2^1.5 before the sRGB encode. g_flToneMapScalarLinear
  is the Tonemap Scale (BUILD_TONEMAP_MISC.md §2; CS2's default auto exposure range is 1..1).
- The ToolsVis views go through the same pass [D, 2026-12-23]. The post layer (0x181205b60, called at 0x1811ecbdc) sets
  D_COLORBUFFER_TONEMAPSPACE (0x3f381de8) = 0 with r_csgo_no_shader_resolve (default 0), else 1 +
  r_csgo_msaa_resolve_apply_exposure_scale (default 1) = 2, for every g_nToolsVisMode: that program has the curve and the
  sRGB encode and no exposure. The resolve before it (0x18120c680; msaa_resolve D_TONEMAP_BLEND 0x077994dc) applies
  g_flToneMapScalarLinear · 2^bias (blend 3) when the pipeline's g_nToolsVisMode (+0x1b8, from 0x50e7f81d) is 0, 2, 3 or 4
  and r_csgo_postprocess_enable is on (0x1811ec5fc, 0x1811fa6fc), and not otherwise (blend 2). The same flag gates the
  colour correction LUT (D_COLOR_CORRECTION_LUT 0xea0b4e62). So 3d Fullbright shows min(2.8 · c, 2^1.5) / 2^1.5 (white is
  0.98995, one step under 255), without the Tonemap Scale. Port: `view-encode.ts` `viewExposure`.
- The pass ends with the full-screen gamma, `pow(rgb, r_fullscreen_gamma · 0.45454544)`, in every mode (2.2: identity; SHADERS.md §7.8). The
  tool layers come after it (BUILD_TONEMAP_MISC.md §2.7).
- 0x7202b8dc (= !Post Processing option) switches the bloom chain off (line 533 of 0x1811ec180).

## 7. Port notes

Built (web/):

| part | where | check |
|---|---|---|
| light math (row-major 4×4, quaternion, nextafterf) | `src/lib/lights/light-math.ts` | |
| the description: omni2 / rect box (FUN_180c2fb90 split 0), barn frustum (FUN_180c31270), apex + D (FUN_180c2f8f0), skirt fades (FUN_180c31100), near plane (0x180c2a910), shape exponent (0x180c310c0), frustum solid angle (FUN_180c29520) | `src/lib/lights/barn-desc.ts` | `barn-desc.test.ts` against hammer.dll run in unicorn (`barn-desc.vectors.json`): exact to float32; float32 steps reproduced where hammer cancels (the cone of a narrow omni, the far skirt, the float32 degree constant) |
| light units FUN_1807dc910 and the area helpers (0x180c2acb0..ace0, checked in unicorn), barn P (0x180c311f0) | `src/lib/lights/light-units.ts` | |
| entity keys → description and transform (FUN_1807d9a60), light_environment (FUN_1807dcac0) | `src/lib/lights/light-entity.ts` | |
| description → world (FUN_1804a65f0), the 480-byte GPU record (FUN_1801b14b0) | `src/lib/lights/barn-record.ts` | `barn-record.test.ts` against scenesystem.dll run in unicorn |
| the map's scene lights (sun pick, the gather's direct test, the box bounds) | `features/map-lights/scene-lights.ts` | |
| the engine buffers of a lit view: LB 0x70-0xa0 sky ambient, 0x120 ClearColor (0), 0x130-0x170 binning, 0x7990 / 0x79a0 sun; g_BarnLights; g_CullBits; screen-size fade (0x18004c390) | `features/map-lights/lighting-images.ts`, `components/MapLights.tsx` | |
| lit modes draw meshes and models through the CsgoForward programs (`S_MODE_TOOLS_VIS=0`); unlit maps in modes 3 / 4 / 6 through the ToolsVis fullbright programs (meshes too, no stand-in rig any more) | `features/viewport/components/Scene.tsx`, `features/materials/shader-programs.ts` (`LIT_SYSTEM`, `CSGO_FORWARD`) | headless Edge, cs_office_d: meshes and the character / prop / helper models lit by the map's light_environment and light_omni2 |
| the forward pass's post_process with the default tonemap (§6) and the view's tonemap scale | `features/materials/cs2-material.ts` (`forwardEncode`), `toolscene-post/tonemap.ts` (`CS2_DEFAULT_TONEMAP`), `materials/engine-buffers.ts` (`setToneMapScalar`) | |
| the sun's cascades: split distances (FUN_180496ef0), the texel-snapped fit (FUN_180494b40), the LB CSM members (FUN_1801af7b0) | `src/lib/lights/csm.ts`, `features/map-lights/csm-pass.ts` | `csm.test.ts` against scenesystem.dll run in unicorn (`csm.vectors.json`); headless Edge cs_office_d: pillar, sphere and character shadows; a receiver's depth checked against the atlas on the CPU |
| the shadow atlas and its views (one D16 target, the casters through their shaders' Depth programs) | `features/map-lights/shadow-atlas.ts`, `shadow-casters.ts`, `depth-streams.ts`; `materials/shader-programs.ts` (`CSGO_DEPTH`) | atlas read back in headless Edge |
| barn light shadows (which lights and objects: §9): m0 as the shadow projection, the m8 rect, the m12 strength | `features/map-lights/barn-shadows.ts`, `lighting-images.ts` | headless Edge: a light_barn over cs_office_d's pillar and blocks |

Fixed on the way:
- HELPERS_LIGHTS.md §4.1 said the barn's F is Ω · 0.007957747; FUN_180c29520 returns Ω · D · 0.007957747, so the
  FGD defaults agree for barn lights too (224 lm and EV 0 both give S = 52.6). The old three.js rig's `S *= D`
  compensated for the missing D.
- A material whose vertex program has no quality-1 combo outside the ToolsVis mode (csgo_vertexlitgeneric:
  VS `Requires(S_SHADER_QUALITY, S_MODE_TOOLS_VIS)`, PS `Requires(S_MODE_TOOLS_VIS, S_SHADER_QUALITY)`) [D,
  materialsystem2 20261124, 2026-12-18]: ComputeWorkItemsToSetupStaticCombosForMode 0x180014800 → FUN_180013cb0
  sets each program's static values, the system ones from FUN_18002a7b0 (S_SHADER_QUALITY: 1 in ToolsVis, else
  `setting.shaderquality`, default 1, clamped 0..1), then FUN_1800a5bd0 → FUN_1800a59f0 resolves that program's own
  rule array (program +0xe8; ChildOf / Requires zero the subject when it is set and its conditions fail, AllowNum
  zeroes the extras, repeated until stable): the VS rule's subject is its quality, so the VS drops to quality 0;
  the PS rule's subject is S_MODE_TOOLS_VIS (0): the PS keeps quality 1 (`shader-programs.ts`; until 2026-12-18 both
  took 0). [W: that the pair links in WebGL, thumbsrv (stopped for the lock).] A quality-0 pixel program reads the LowShaderQualityFallbackCubemap
  (`materials/dev/custom_cubemap_001.vtex`) as a cube-map array: loaded with every mip (`cs2-textures.ts`).
  Until 2026-12-04 only mip 0 reached the GPU (three 0.187 uploads level 0 of a DataArrayTexture), so every
  roughness lod above 0 read black; it is a CompressedArrayTexture in RGBA now (ASSETBROWSER.md §4.2).
- A part waiting for its CS2 program in a lit view drew the three.js lit look, black without the old rig: the
  lit look is used only outside the CS2 programs' views now (NodeObject `shaded`).
- No barn light ever lit a view that is not at the canvas origin: PerViewConstantBuffer_t 0x140 held the view's
  offset in the canvas, and the programs compute the light-cluster tile as `(fragcoord.xy - 0x140) >> shift`.
  The translator's cs2FragCoord is already relative to the view (as if it drew to a target of its own), so the
  difference went negative, the unsigned shift gave tile 1 and the loop read no cull bits. 0x140 is 0 now
  (`materials/engine-buffers.ts`).
- csgo_complex declares some engine textures by name instead of reading an index from an engine buffer
  (`g_tShadowDepthBufferDepth`, `g_tLightCookieTexture`, `g_tParticleShadowBuffer`, `g_tSsao`,
  `g_tDynamicAmbientOcclusion(Depth)`); they were taken for material textures and bound to nothing. They map to
  their engine slots now (`engine-textures.ts` `NAMED_ENGINE_TEXTURES`).

Former open / inferred items (each closed, or waiting [W]):
- the binning is one tile and one depth slice holding every record (§1: both kernels are read); the number of records: §1.
- closed: the screen-size fade's FOV is the frustum's +0x18, which is horizontal (FUN_1804a8450 builds the slice
  corners from tan(+0x18 / 2) along left and tan / aspect along up): K = 1 / tan(fovX / 2).
- closed 2026-12-18 [D]: the directional record (scenesystem 0x1804a3ce0 type 2, run in unicorn by
  tools/re/lights/light_desc_emu.py): a constant light-space box (the static default frustum 0x1804a7160 / 0x1804a6d80,
  ±262144 × 524288 through 0x1804a9a10, never the light), the identity transform, apex = the direction, quat =
  AngleQuaternion 0x18049d1d0 of VectorAngles 0x18049b940(−direction); written by 0x1801b14b0 like the others
  (`lib/lights/scene-light-desc.ts`). The browser's direction-built basis, its missing m1 and its identity quaternion are gone.
- closed 2026-12-16 [D]: m1 = FUN_1804983c0(the inverse projection, C), C = DAT_1805fe7b0 (reverse z) when
  CSceneSystem +0x2a50 (DAT_180922570, set at 0x1800e5ec3 from render device vf 0x540 = rendersystemdx11 device +8,
  0x18003af90: gameinfo RenderSystem/UseReverseDepth, default RenderSystem/Use32BitDepthBuffer, default false), else
  DAT_18066f400 = identity (every reference reads it). CS2's gameinfo sets neither key: m1 is the inverse projection
  (0x1801b14b0; I_CLOSED_G22_LIGHTING.md).
- static overlays draw with their own programs in every CS2 mode (SHADERS.md §7.11.2).

## 8. The sun's cascaded shadow maps [D unless tagged]

- **Which sun**: the view's CSM light (+0xebd0) is the first shadowed light_environment. Shadowed [D, corrected
  2026-12-24]: with directlight 1 or 3 (the bake info's, HELPERS_LIGHTS.md §4.1) hammer sets the description's flag 0x80
  (0x1807de190), and scenesystem 0x1801a1460 then shadows it whatever castshadows says, in object filter mode 1, or 3 when
  castshadows is 1; with directlight 2 only castshadows 1 does, in mode 0 (the modes: §9 "Which objects"). Its
  cascades exist with `r_shadows` 1 (scenesystem 0x180922dd8). Keys: `numcascades` (default 3, clamped 1..4),
  `shadowcascadedistance0..3` (0 = automatic), `shadowcascaderesolution0..3` (0 = CSMCascadeResolution),
  `cascadecrossfade` (0.1), `cascadedistancefade` (0.05).
- **Split distances** FUN_180496ef0: the keys while > 0; with at least one, each missing distance is twice the one before
  (0x1804973d0) and all are sorted [D 2026-12-25]. With none: `(near * (far / near)^t - lin) * 0.85
  + lin + 0.1` with `lin = near + (far - near) * t`, t = (i + 1) / n, never below the previous. near =
  max(0.125, view near); far = min(view far, attribute 0x7b2a64e1, default 1000) unless
  `csm_max_shadow_dist_override` (-1) is > 0. Hammer's SetupRenderLayers (0x180173d60) sets 0x7b2a64e1 to
  max(1, `g_HammerSettings` +0xac = 0x1824c951c), the Options "View 3D" row **Default light_environment draw
  distance** (`ShadowFarPlane`, default 5000; FUN_1801e5690 copies it to the dialog's +0x170).
- **The fit** FUN_180494b40 (`lib/lights/csm.ts fitCascades`, checked in unicorn): slice corners FUN_1804969e0 /
  FUN_1804a8450 (horizontal FOV; the axes as they are when it is -1, an orthographic view), the light view FUN_180156120 (rows right, up, forward = -toLight), the z range
  pushed towards the light by max(1.42 x the whole slice's diameter, csm_max_visible_dist 7500, the last split,
  csm_max_dist_between_caster_and_receiver 15000), the x / y box squared to the slice diameter and snapped to
  texels, FUN_180498af0 ortho (x mirrored: left = max x). A cascade whose near is past 7500 is dropped.
- **Resolution**: gameinfo CSMCascadeResolution 2048, or the key when > 0 (capped; csm_res_override 0).
- **Which draws are in a shadow view** [D 2026-12-25]: the client's shadow pipeline (client 20261124 0x1811f05b0, from 0x1811f0f90) makes
  depth layers for opaque, alpha-tested and translucent draws; the translucent one takes every IS_TRANSLUCENT object while the view
  description's +0x34 is set (its constructor, scenesystem 0x1801585f0, sets it; 0x1801a5030 writes only its neighbours). All of
  them ask for MATERIAL_SUPPORTS_SHADOWS on the object and 0x20 on the draw (0x1800d2620). meshsystem 0x180027160 gives a draw 0x20
  unless its material has DoNotCastShadows, and 0x180012150 gives the object the flag when a draw has 0x20 and not all of its draws
  are translucent. So a glass pane casts nothing, and the glass parts of a model with an opaque frame cast with it. Overlay and
  shader-blended draws are in no layer. Port: `materials/draw-flags.ts drawCasts`.
- **The shadow views**: each cascade draws the map's casters with their material's Depth mode (every model
  shader's Depth mode: csgo_depth_only, or its own S_MODE_DEPTH programs, SHADERS.md §7.1) into its atlas rect, cull Back (F_RENDER_BACKFACES: none;
  D_FRONT_FACE_CULL is set only by client.dll's own passes), raster bias 0 units / slope 2.13 / no clamp
  (FUN_1801a5c00 view description +0x65c..+0x664; `sc_shadow_*` only with sc_shadow_depth_bias_state_override,
  off). Casters below `lb_sun_csm_size_cull_threshold_texels` (10) are culled: the view's size-cull minimum is
  sqrt(2) / res x 100 x threshold [D]. The cull [D, 2026-12-18]: FUN_1801a5c00 writes the minimum at view +0x18
  (sqrt(2 / res²) · 100 · t); 0x1800f4ce0 copies it into the request (+0x64 / +0x71), and the walker 0x1800f0460
  (0x1800f0a4b..0x1800f0b57) drops an object whose screen size is below it. The screen size 0x18004c390 of an
  orthographic view (view vf 0x1f8 / 0x200) is saturate(2 · (diagonal · 0.5) / width), the width the view's
  (`lib/lights/size-cull.ts`; the lit views' screen-size fade takes the same ortho branch, `lighting-images.ts`).
- **The atlas**: gameinfo ShadowAtlasWidth / Height 6144, D16 (`DefaultShadowTextureWidth/Height` 4096 is the
  non-atlas shadow texture). [D] 2026-12-18: each cascade takes a dynamic rect of the view's atlas manager
  (FUN_180153e90, §9) for this frame, keyed by the cascade (light, its +0x198 / +0x1a0, cascade index; the same key
  again in the frame gets the same rect flagged as drawn, and the cascade's draw is skipped: 0x1801a6928 →
  0x1801a7736); a cascade that gets no rect clamps the cascade count
  (no shrink: the shrink path needs view flag 0x80000 of +0x3c80, which only 0x18014da70 sets and Hammer's views never
  do; ctor 0x18011ced0 0, copy ctor 0x18011ebe0). `features/map-lights/csm-pass.ts` `cascadeRects`.
- **The lighting buffer** FUN_1801af7b0: 0x7a10 cascade count; 0x7a18 the receiver-plane bias
  `lb_csm_receiver_plane_depth_bias` 1.5e-5, negated without reverse depth; 0x7a20 the per-cascade extents (1, 1,
  1, 1); 0x7a30 / 0x7a34 the cross fade -(1 - f) / f, 1 / f with f = clamp(cascadecrossfade, 0.001, 0.5)
  (`csm_cross_fade_override` -1); 0x7a38 / 0x7a3c the distance fade -(1 - f2) * D / (D * f2), 1 / (D * f2) with
  f2 = clamp(cascadedistancefade, 0.001, 0.5) and D the last split; 0x7a40 + 64 i the cascade's world -> clip
  matrix (FUN_1804997f0 transposes; the program reads `p * m`); 0x7c40 + 16 i the rect (x / W + w / 2W,
  y / H + h / 2H, w / 2W, -h / 2H); 0x20 / 0x30 the PCF texel offsets (-2u, -u, u, 2u) of the atlas; 0x00 / 0x10
  the PCF weights (already in the defaults); 0x7cc0 the atlas (`g_tShadowDepthBufferDepth`).
- **The program** (csgo_complex): the first cascade with `max(|x|, |y|) < extent`, the 12-tap PCF at
  `saturate(z + 0x7a18)` against the atlas (LessEqual compare), crossfaded into the next cascade at its edges and
  faded out by distance; the sun term is multiplied by it, the sky ambient is not.
- **Depth-only programs**: csgo_depth_only's opaque combo (static 0, dynamic 0) has no pixel program: its dynamic combo names
  ShaderFileId -1 [D, csgo_depth_only_vulkan_50, 2026-12-23]. The engine's pipeline then has a fragment library without a
  shader [D, rendersystemvulkan 20261124: FUN_180056220 links the vertex-input library (FUN_180055080), the fragment-output
  library (FUN_180055910), the vertex / mesh program (+0x258 / +0x240) and the pixel program (+0x238) when one is bound;
  with none FUN_180054ba0, 0x180056426], so it writes depth alone, as the port does (`translate(vertex, null)`). An earlier
  note here paired it with a pixel program that reads the opaque-fade varying: that was D_OPAQUE_FADE's (dynamic 2), which
  thumbsrv served for it by mistake (SHADERS.md §7.11.1).

- **Particle models and cables** [D 2026-12-25]. A shadow view takes the objects of every world of its parent view (scenesystem 0x1801a70cf, vf 0x80) by the same object
  filter (0x1801aed30), the particles' included. The model renderers' objects have cast kind 0, so no light's mode leaves them out; a cable is drawn for the light's own view:
  its width is measured with that view's frustum (0x1804a7a60: field of view, or the orthographic width; +0x410 stays 1), read by particles 0x1800c71f0. Barn lights take them
  too. Browser: `map-lights/moving-shadows.ts`. [browser] While drawing them costs much, their shadows move in steps (PERFORMANCE.md).

## 9. Barn light shadows [D unless tagged]

- **Which lights** [D, corrected 2026-12-24: the port shadowed castshadows 1 only]. The gather (scenesystem 20261124
  0x1801a036e..0x1801a0547) reads three attributes hammer sets (0x180806a60, called at 0x1808067eb, 0x180809535,
  0x18080c093): 0xdee74b50 = castshadows; when directlight is not 2, 0xebbff45a = 1 and 0xf4cb136 = (directlight == 3).

  | directlight | shadowed (+0x1fe, with a direct share) | object filter mode (+0x1fa) | shadow fade (+0x1e0 / +0x1e4) | light fade (+0x1b8) |
  | --- | --- | --- | --- | --- |
  | 1 Static (FGD default) | castshadows != 0 | 1 | always 1 | always 1 |
  | 3 Stationary | castshadows != 0 | 2 when castshadows is 2, else 3 | always 1 | by screen size |
  | 2 Dynamic | castshadows == 1 | 0 | by screen size | by screen size |

  So a light with the FGD defaults (Static, castshadows 2 Baked Only) casts shadows in the lit view. The fades are
  1 - saturate((start - size) / max(start - end, 0.0001)) (object +0x260.. / +0x268..; FGD 0.05 / 0.025 and 0.1 / 0.05); a
  light with strength 0 or no rect gets m8 = 0, m12 = 0 (FUN_1801b14b0). View flag +0xf351 (view attribute 0x55ee1c90), which
  skips the static lights, is set by the RTX pane commands only (hammer 0x1801ecacc).
- **Which objects** [D, 2026-12-24]. A shadow view's object filter 0x1801aed30 (0x1801a3d4d for a barn record, the record's
  +0x198 / +0x1a0 for the sun's cascades) asks for MATERIAL_SUPPORTS_SHADOWS and CAST_SHADOWS_ENABLED (0xc000000000) and
  leaves out, by mode: 0 the only-baked objects (0x1000000; unless record +0x214 bit 0x20), 1 the only-realtime ones
  (0x2000000), 2 both, 3 none (0x1000000000 only with a baked shadow index, which Hammer never sets).
  - A map mesh (0x1808f94c0), byte `disableShadows`: 1 clears CAST_SHADOWS_ENABLED, 2 sets 0x2000000, 3 sets 0x1000000,
    anything else casts into every light.
  - A model instance (0x18142eb00): the same switch. An entity's value (vf9 0x180983460) is `disableshadows` (+0x129); with
    `lightmapstatic` (+0x128) 2, Bounce Only, 0 / 2 / 4 become 2 and everything else 1.
  - A smart prop's part (0x1809e8d30): the node's `disableShadows` (+0x670), or 1 when the part's `castShadows`
    (0x1813aae80, default true) is off. A detail part's clutter object casts whatever they say (0x1809e1680 sets
    CAST_SHADOWS_ENABLED and neither other flag).
  - A static overlay never casts (CMapStaticOverlay vf2 0x1808fd129).
  - Port: `lib/lights/shadow-casting.ts` (the kinds, `barnCast`, `sunCast`), a kind per caster (`shadow-casters.ts`),
    `ShadowView.excludes` (`shadow-atlas.ts`).
- **Lights out of view**: the walker 0x1800f0460 hands a view only the light objects whose world box meets its frustum, so
  only those get a shadow view (`lighting-images.ts` visibleBarns `sees`).
- **The program** reads the shadow at the light's own clip position: uv = m0-clip.xy * m8.zw + m8.xy (x, y
  swapped for flag 4), compare `saturate(m0-clip.z + 0x7a18)` with the sun's PCF, `mix(1, pcf, m12)`. So the
  shadow view's world -> clip matrix is the record's m0 itself.
- **Resolution** FUN_1801a1030: round(s * (k * base - min) + min) aligned, min = max(0x2c, view +0xef9c), base =
  `lb_dynamic_shadow_resolution_base` 1024 (`..._cmp_shadowmapsize` 0: the light's shadowmapsize does not cap it),
  s = the screen size; k = 1 when the record's +0x1cd is 1, else 0.5 ([D] 2026-12-16: +0x1cd = light attribute
  0xfd982dcb, the light's piece count: CBarnLightHelper vf78 0x1808067f8 sets 1, CRectLightHelper /
  COmniLightHelper vf78 their split count); alignment and min from view +0xef9c ([D] 2026-12-16, 0x18019ef41: view
  attribute 0xd2a43f53, else `lb_dynamic_shadow_resolution_quantization` int 64 (0x1800106b0), rounded up to a power of
  two; nothing writes 0xd2a43f53 and no gameinfo key hashes to it), so min = 64 and sizes are multiples of 64.
  [D] 2026-12-16 the per-light hysteresis (FUN_1801a1030 0x1801a132d): an entry on the light scene object (+0xe0:
  stored, current, time); time = view +0xef48, Plat_FloatTime() at the view's begin (0x1801a81cc). The stored size
  takes the new one when it is over 3x or under 1/3 of it, or after lb_dynamic_shadow_resolution_delay (0.85 s since
  the last change) when it leaves ±lb_dynamic_shadow_resolution_hysteresis (0.33); the light draws at the stored
  size. Hammer runs this dynamic path: view +0xe53f is set (gameinfo Hammer TimeSlicedShadowMapRendering 1 →
  attribute 0x5afedc1f, hammer 0x180174ed0, && lb_time_sliced_shadow_map_rendering_enable 1), and then
  [view +0xf3e8] +0x67 decides: +0xf3e8 is the CLightBinnerGPUFactory (GpuLightBinner 1, 0x1800e5ef0), +0x67 =
  gameinfo SceneSystem/DynamicShadowResolution (ctor 0x1801c2030), "1" in CS2, with lb_timesliced_shadows_dynamic_size
  1. A rebuilt helper is a new scene object (vf78 0x1808063d0 → vf 0x128) with no entry: the port keys the entry on
  the light's record (`barn-shadows.ts` settleResolution).
- **Placement** [D] 2026-12-18: the view's shadow atlas manager (scenesystem; Hammer's views take atlas id "hammer"
  0xa2860b27 at 0x180174f29, and the pool FUN_1801528d0 is called from FUN_18019eea0 with shared 0, so each view has
  its own manager and atlas). The allocator (FUN_180083610 ctor, 0x1800834e0 Morton rect, 0x180083d20 node alloc,
  0x180083b00 update, 0x1800849c0 fix-up, 0x180084df0 straddle scan, 0x180084320 mark used, 0x1800846d0 /
  0x180084040 free, 0x1800850d0 / 0x180085440 handles, cell bitmap 0x1800838f0 / 0x180084ba0) is a KD tree over
  32-texel blocks with a bitmap for the straddling case: `lib/lights/shadow-alloc.ts`, `shadow-alloc-cells.ts`,
  checked step by step against scenesystem run in unicorn (`tools/re/lights/shadow_alloc_emu.py`,
  `shadow-alloc.vectors.json`: 4 seeded sequences of allocate / frame / touch / free). The manager
  (`lib/lights/shadow-atlas-cache.ts`): FUN_180153590 / 153470 begin a frame (frame + 1, ages, last frame's dynamic
  rects freed; no cached entry → full clear and reset); FUN_180154170 allocates (w, h rounded up to 32, the LRU
  cached entry with used < frame − 1 evicted, up to 6 tries); FUN_180154560 a cached rect per (light piece, view):
  reallocated on a size or rotation change, or when due and not drawn this frame and older than 0.7 of the age range
  with RandomFloat < 0.2; redrawn when new or due; FUN_180153e90 a dynamic rect for this frame (clamped to [32,
  atlas]). FUN_180154af0 (free an object's entries, manager vf1) has no caller: a deleted or rebuilt light's
  entries leave by LRU eviction only.
- **Rect size** FUN_1804a3690 (`lib/lights/shadow-rect-size.ts` `rectSize`, exact float32 order, unicorn vectors):
  size u16 = ROUND(resolution × lb_barnlight_shadowmap_scale 1 × attribute 0x70644345 1.0) (FUN_1801a3980), the
  border +0x1cc or the factory's +0x8c (32); quantized to the view's 64 when +0x67; rotated (w < h,
  lb_allow_shadow_rotation 1) with record flag 4. The draw matrix is S·R·m0 (FUN_1804983c0 is a·b), S = ((w − 2b) / w,
  (h − 2b) / h) inside the border; the record's m8 is the rect's uv inside the border (FUN_1801a5030 writes +0x174
  whenever the rect is valid).
- **Time slicing** FUN_1801a5030 (`features/map-lights/barn-shadows.ts`): the lights sorted by stored resolution
  (descending, stable), each piece due on frame f when its slice comes round (a murmur2 mix of the light's address
  and index into a power of two above the count; browser-only: a serial per piece stands in for the address); due
  and not yet drawn this frame → FUN_180154560 with "TimeSlicedShadow"; a redraw clears the rect and draws the
  casters (FUN_1804a6420). Between slices a caster change waits for the light's slice (`shadow-atlas.ts` keeps the
  view drawing until then). The views take
  the CSM views' raster bias ([D] 2026-12-16: FUN_1801a5030 builds the description with the constructor 0x1801585f0,
  +0x65c 0 / +0x660 2.13 / +0x664 0, never writes those three, and FUN_1801a4ea0 copies the 0x6d0 bytes into the
  view list; FUN_1801a5690 writes only +0x470..+0x5e4).
- **Omni and rect lights** [D] 2026-12-18: a shadowed light_omni2 / light_rect is split into barn frusta (§2), one
  scene object per piece, so each piece is shadowed exactly as a barn light: its own m0 is its shadow projection and
  it takes its own cached rect. The resolution uses k = 0.5 for a light of more than one piece (+0x1cd != 1). An
  unshadowed omni stays one box record and draws no shadow (attribute 0xdee74b50 != 1).
- `lb_dynamic_shadow_penumbra` 1 makes FUN_1801a2720 compute the record's penumbra scale (+0x1dc -> GPU +0x19c),
  which the forward program does not read.

## 10. Light cookies [D unless tagged]

- **The set**: scenesystem FUN_1800c0130 reads gameinfo `SceneSystem/WellKnownLightCookies` (CS2: blank, flashlight,
  muzzleflash under `materials/effects/lightcookies/`) into the "Light Cookies" set in their listed order; a
  light's own `lightcookie` takes a further layer. FUN_1800c45f0 creates the set as "scenetextureset_%d": 512 x 512
  (0x02000200) x one layer per cookie (`LightCookieAllocGranularity` 1, `LightCookieMinAllocSize` 0 in CS2's
  gameinfo, so exactly its cookies), a 3D texture, bound at LB 0x7cc4 (`g_tLightCookieTexture`, DAT_180925ba8).
  AddTextureToSet (CSceneSystem vf 60, 0x1800c4ba0) [D, 2026-12-18]: FUN_1800c4050 reads the on-disk description
  and refuses a texture of depth ≥ 2 ("is not a 2D texture"), of a format other than 9 = BGRA8888 ("wrong format %s
  - expected %s", names via 0x18027aa90) or with no mip of exactly 512 × 512 (FUN_18027a9b0's mip size; "has no
  mip levels of size 512x512"); a refused file logs "Unable to AddTextureToSet( %s ): %s" and takes no layer. A
  layer reuses the first slot with refcount 0, else appends (FUN_1800c45f0 grows the set). FUN_1800c4280 copies the
  512 mip as stored (the GPU path ctx vf 0x2b0 per mip ≤ 512; the CPU path FUN_1800c3ef0 loads "<path>_c",
  FUN_18027a680(0x200, 0x200, 1, 1, 9, 0)): no scaling. Hammer's light helper (hammer 0x180805594..0x180805759)
  loads `lightcookie` (a .vtex only, "LightCookie"), calls vf 60 and drops its handle when the set refuses it: the
  light draws with no cookie. Port: `lib/lights/cookie-mip.ts`, `light-cookies.ts` (`acceptedCookies`). The
  samplers are declared by the program [D, 2026-12-23; was W]: a SamplerIndex variable names a sampler-state slot,
  and the slot's state variables give filter, address modes and border. All lit shaders (csgo_complex, environment,
  environment_blend, character, weapon, foliage, glass, simple, static_overlay, vertexlitgeneric, water_fancy,
  projected_decals) declare the same: a 2D cookie is read through `g_sCookieSampler` = AddressU / V / W 3 (Border),
  BorderColor 0, Filter 20 (min and mag linear); a spherical one through `g_sTrilinearWrap` = AddressU / V 0 (Wrap),
  Filter 21. So a 2D cookie ends its light at the frustum's sides, and the lat-long u (-0.5 to 0.5) wraps. The port
  clamped both until then. It now stores each layer in a frame of one texel (black, or the opposite side's texel) and
  gives m9 the rect inside it (`lib/lights/cookie-layer.ts`); a cookie an omni reads has a layer of its own. The shadow
  atlas's `g_tShadowDepthBufferCmpSampler`: ComparisonFunc 3 (LessEqual), Filter 149 (comparison, linear), Clamp.
- **The record**: m4.w = (layer + 0.5) / layers (negated for flag 2, the spherical cookie of a light_omni2,
  m_bSphericalCookie), m9 = (0, 0, 1, 1) (in the port the rect inside the frame); without a cookie m4.w = 0 and m9 holds the barn edges (FUN_1801b14b0).
- **The program**: a 2D cookie at (clip.xy * (0.5, -0.5) + 0.5) * m9.zw + m9.xy, z = m4.w; a spherical one at the
  lat-long of the light-space direction (atan2 / 2pi, acos / pi), z = -m4.w; the light's colour is multiplied by
  the cookie's rgb.
- Port: `features/map-lights/light-cookies.ts` (the layers, the 3D render target filled from the files),
  `materials/engine-textures.ts` (`lightCookies`), `scene-lights.ts` (`cookie`, `sphericalCookie`),
  `lighting-images.ts`. Checked in headless Edge: the flashlight cookie's rings on cs_office_d's floor under a
  light_barn (difference against the same light without a cookie).

## 11. Status of the former open items

- **Fog**: ported (§12); its open items are listed there.
- **Light styles**: ported 2026-12-18 (§13).
- **Omni / rect light shadows** (§2, §9) and **the atlas allocator and manager** (§8, §9): ported 2026-12-18.
- Browser-only (no Hammer counterpart, labelled in the code): one atlas manager and texture for every view (one
  atlas texture is bound; Hammer has one per view), a per-piece serial for the time slice's address hash, the styles
  file through thumbsrv `/vdata` (a style made before it arrives is filled when it does, and the lights rebuild so
  their phases come from the loaded domain).

## 12. Fog (env_gradient_fog, env_cubemap_fog) [D] (hammer.dll / client.dll 20261124)

Hammer writes the view's fog as render attributes; the client's per-view writer turns them into
PerViewConstantBufferCsgo_t words that the CsgoForward programs read (when the material's `g_bFogEnabled`, default 1).
Port: `web/src/features/fog/` (`gradient-fog.ts`, `cubemap-fog.ts`, `fog-curve.ts`, `fog-entities.ts`, `fog-cube.ts`,
`components/MapFog.tsx`, `fog-commands.ts`), `materials/engine-textures.ts` (`cubemapFog`).

- **Gates** (CMapView::SetupRenderLayers 0x180173d60): gradient FUN_180177db0 when view type (+0x84) ≥ 3, render
  mode (+0x88) ≥ 3 and ≠ 5 (Direct + has no fog) and the view's Fog byte +0xca; cubemap FUN_18017e800 for view
  types 3 / 5 with the same mode / +0xca checks and scenesystem vf 0x4b0 (below: true in CS2). +0xca is the PaneContainer
  command ToggleFog (handler 0x1801edfe0); the view ctor writes 0x01010101 at +0xc8, so Fog starts on. Port:
  ViewState `drawFog` (Display options → Fog).
- **Which entity**: gradient 0x1808862e0(world, "gradient_fog") = the first entity whose FGD class is in the global
  group `gradient_fog` (csgo.fgd: `global( gradient_fog )` on env_gradient_fog; StartDisabled not read). Cubemap
  FUN_1808842a0: the first selected env_cubemap_fog (node +0x1f0), else the first with StartDisabled 0. "First" is the
  doc +0x160 node hash table's slot order, keyed by node address, so run-dependent (I_CLOSED_G21_FOG_HELPERS.md §2).
  FUN_1808826d0 lists only nodes that are shown (+0x370 = IsNodeVisible through the parents and the world) and in the
  session's document (I_CLOSED_G21_FOG_HELPERS.md §2b; port `listedCubemaps`).
  The curve keys' KV3 float read FUN_180216690 and its errors: I_CLOSED_G21_FOG_HELPERS.md §1.
- **Gradient keyvalues** (CGradientFogHelper 0x18011f600, defaults): fogstart 0, fogend 4000, heightfog 1,
  fogstartheight 0, fogendheight 200 (both 0 without heightfog), fogmaxopacity 200 [sic], fogfalloffexponent 2,
  fogverticalexponent 1 (0 without heightfog), fogstrength 1, fogcolor white (sRGB → linear, FUN_180bfdbe0) →
  GradientFogParams (start, end, startH, endH), Params2 (maxop, falloff, vexp, 0), Params3 (rgb × strength, 0),
  GradientFogTexture (not read by the programs), flag 0x6e0fad7e.
- **Cubemap keyvalues** (CCubemapFogHelper 0x1800f8400): cubemapfoglodbiase 0.5, startdistance 0, enddistance 6000,
  falloffexponent 2, heightstart 2000, heightexponent 2, maxopacity 1; height width = heightend − heightstart when
  `cubemapfogheightend` is present, else `cubemapfogheightwidth`, 0 without height fog (cubemapheightfog, or
  heighttype 1). Source (cubemapfogsource): 0 `cubemapfogtexture`; 1 the entity named `cubemapfogskyentity`
  (FUN_18092b8c0): its skyname material's g_tSkyTexture, brightness = brightnessscale × 2^g_flBrightnessExposureBias
  × 2^g_flRenderOnlyExposureBias, tint_color, and the sky entity's origin / angles as the transform; 2
  `cubemapfogskymaterial` (g_tSkyTexture, its g_vTint). Transform = AngleMatrix(angles) + origin (0x180c01500).
  Written by FUN_18017e800: 0x74a6158f (start, end, lodbias, falloff), 0xd0dd9453 (hw, hs, hexp, maxop), 0xa54c33b2
  (brightness, curve flags), 0xdd89c81b tint, 0xb197bf5f transform, CubemapFogTexture 0x30e7184f, flag 0x765c7d3c.
- **Client words** (writer 0x181202c70; 0x04 = gradient on, 0x08 = cubemap on, 0x48 = the cube's bindless index,
  else well-known 7, the black cube; `r_csgo_enable_cubemap_fog` 1):
  - gradient fill 0x18121c7a0, 0x170..0x1ac: (−s/(e−s), −eH/(sH−eH), 1/(e−s), 1/(sH−eH)); with sH == eH: 0x174 = 1,
    0x17c = 1e-7, vexp 0, sign 1. 0x180 = (falloff, vexp, 0, 0), 0x190 = (rgb, maxop), 0x1a0 = s², 0x1a4 = vexp ? sign
    × eH : +inf, 0x1a8 = sign (eH > sH ? 1 : −1). Off: 0x1a0 = +inf, 0x1a4 = −inf, 0x1a8 = 0x1ac = 0.
  - cubemap fill 0x18121bca0, 0x1b0..0x22c: (−s/(e−s), 1/(e−s), lodbias, falloff); he = hs + hw; 0x1c0 = (−he/(hs−he),
    1/(hs−he), hexp, log2(cube width) − 3) (with hs == he: (1, 1e-7, 0, ·), 0x218 = 1); 0x1d0 the transform,
    transposed by 0x1817491f0; 0x210 = (s², sign × he or +inf, sign, maxop); 0x220 = brightness. The tint is not
    read. Off: 0x210 = +inf, 0x214 = −inf, 0x218 = 1, 0x21c = 0.
- **The program** (csgo_complex …): gradient t = saturate(0x170.xy + 0x170.zw × (dist, z)), opacity
  t.x^falloff × t.y^vexp × maxop, colour 0x190; cubemap f = saturate(max(0, dist × 0x1b4 + 0x1b0)^0x1bc) ×
  saturate(max(0, z × 0x1c4 + 0x1c0)^0x1c8), colour = cube(0x1d0 × (pos − camera), lod 0x1cc × saturate(1 − f ×
  0x1b8)) × 0x220, opacity f × 0x21c; each only where dist² > s² and sign × z < the height limit. Some programs
  (csgo_environment-style) read the cube by name, `g_tFogCubeTexture`, in the same block: the same slot (+0x48).
- **Port check** (headless Edge, train_zoo, All Lighting): the buffer words match the formulas for the map's
  entities; a forced red gradient (0 → 3000) reddens the floor with distance; a forced cubemap fog (0 → 3000,
  sky1's sky_overcast_01) blends the floor into the sky cube's colour; Fog off restores the unfogged frame.
  Not compared against a Hammer render.
- **Cost**: per lit view frame two Float32Array copies (16 + 32 floats) and two words, no allocation; constants
  rebuilt only on the fog entity's / selection's change. A fog cube loads once per file: every mip as float32 from
  thumbsrv (sky_overcast_01: ~134 MB, ~9.7 s, main-thread tasks ≤ ~0.4 s for the response and the one GPU upload)
  into the one cube every program binds (no recompile). Over WebGL2's 16 samplers the fog cube is folded to black
  first (browser-only: WebGL's limit, which Hammer does not have; `cs2-material.ts`).
- **Curve modes** [D] (helper 0x1800f8400, the same bytes in 20261112 and 20261124 but for rip offsets):
  `cubemapfogdistancetype` (int, default 0) == 1 replaces start / end, `cubemapfogheighttype` (default −1) == 2 the
  height start / width (width = hi − lo; height type 2 counts as height fog off before that, so the width is 0
  until the curve sets it). The helper reads both types first and the curves last (`cubemapfogdistancecurve`,
  `cubemapfogheightcurve`, after the texture). FUN_1800f9210 loads the key's text into a CPiecewiseCurve: LoadKV3
  (with header), else LoadKV3Text_NoHeader, deserialized by FUN_180c11ac0 (`m_spline` = [{ x, y,
  m_flSlopeIncoming, m_flSlopeOutgoing }] via FUN_180c108f0 / FUN_180c11e00, `m_tangents`, m_vDomainMins /
  Maxs). Then FUN_180c12740 → FUN_180c118f0 cuts both arrays to the shorter one and lifts every x to at least the
  previous x + 0.0001f. An empty key, or a text that neither parses nor deserializes cleanly ("Failed to parse
  cubemap fog curve"), gets FUN_180c11a30 on top of what was read: AddKey (0, 0) and (1, 1) (FUN_180c11490,
  replacing a key at the same x). The range is FUN_180c119c0(curve, &lo, &hi, 0, count): the first and last key's
  x, or (0, 1) for no keys. The helper also bakes the curve into a 2048 × 1 float texture (FUN_1800f8fd0,
  `cubemap_distance_fog_curve.vtex` / `cubemap_height_fog_curve.vtex`), and FUN_18017e800 binds it (0xa227d91a /
  0x96f5cad7) with flags in 0xa54c33b2.yz (= has the curve) and .w (cubemapfogheightblendmode), plus 0x3cb1d913 =
  (cubemapfogheightcoordinatespace, data +0x38, +0x3c, 0). client.dll's fill keeps only 0xa54c33b2.x: word 0x220
  = (brightness, 0, 0, 0) (0x18121c305..: FUN_1801849d0 with 0, 0, 0). No client / scenesystem / rendersystem /
  materialsystem code reads the curve hashes (byte search of the 20261124 DLLs). scenesystem FUN_180036370 reads
  0x3cb1d913 back into its own copy of the data (fog culling, below), and the CsgoForward / ToolsVis programs read no curve texture
  (csgo_complex, csgo_environment, csgo_unlitgeneric GLSL). So only the range reaches the picture. csgo.fgd does
  not list these keys, so they come only from raw keyvalues. Port: `fog/fog-curve.ts`, `cubemapFogData`.
- **Texture name** [D]: FUN_18139f930 + FUN_18139e8c0(name, 'vtex'): the extension, lower case, cut at its first
  `_` (FUN_18139ebd0), must be `vtex`, else no handle and the fog stays off (FUN_1808842a0 clears data +0x36 first).
  Port: `isVtexName`.
- **A cube that does not load** [D, rendersystemdx11 20261124]: the resource system still returns a handle, so +0x36
  = 1 and the fog stays on. The cube slot is bound through CTextureManagerDx11::GetResourceView 0x1800187c0. A
  handle without data, or of another dimension ("Bad texture dimension type … returning error texture"), gets the
  error texture of the wanted dimension, +0x6a0 + dim × 8 (cube = 4 → +0x6c0). FUN_18006b010 makes those textures:
  32 × 32 RGBA8, one mip, texel (x, y) of layer z = 0xffff00ff where (x ^ y ^ z) & 4, else 0xff000000. The cube's
  faces are layers 0..5, so faces 4 and 5 are the inverse checker. The fill's width (vf 0x2d0 → FUN_180074860)
  falls back to the 2D error texture (+0x6a8, 32 wide) for a missing file, so 0x1cc = log2(32) − 3 = 2; for a
  texture that is not a cube it is that file's own width. (FUN_18006b2e0's `fallback*.vtex` are the streaming
  placeholders, 16 grey levels, not the error textures.) Port: `fog/fog-cube.ts` (`errorCube`, test `fog-cube.test.ts`). [D] Hammer
  draws through rendersystemdx11: engine2 (20261124) 0x180197fd0 reads gameinfo `DefaultToolsRenderSystem` in tools
  mode (else `DefaultRenderSystem`), mapped by 0x180197550 (`-vulkan` / `-dx11` / `-empty`), default
  rendersystemdx11.dll (0x1801980cc); game/csgo/gameinfo.gi sets both keys to `-dx11`, and the Vulkan A/B branch
  (`RenderSystem/VulkanOnlyTestProbability`, 0x1801980df) has no key there or in core's, so it never fires. (The
  Vulkan bindless index of a missing texture, 0x180035020 with dimension −1, would be the 2D error texture.)
- **Views outside the gates, and unlit maps** [D]: a view that fails SetupRenderLayers' gates writes no fog
  attributes, and its scene view is made each frame, so the client writes the off words. The port writes them in
  every view (`MapFog` → `NoFog`, 2D views too), because its views share the buffer. Lit modes (3 / 4 / 6) of a map
  without lights draw through the ToolsVis programs (ToolsVisMode 1) under the same gate, so the fog attributes are
  written. Every ToolsVis program checked (csgo_complex, environment, environment_blend, simple, vertexlitgeneric,
  foliage, character, weapon, glass, water_fancy, static_overlay, effects, black_unlit, projected_decals, moondome,
  generic) runs the fog block and then, for ToolsVisMode ≠ 0, sets the colour to 0.1 and to mode 1's shading, so the
  fog never shows. csgo_unlitgeneric's ToolsVis program has no mode branches after the fog, so unlit materials do
  show fog there. So meshes in Direct / Indirect / All Lighting of an unlit map draw fullbright without fog, as the
  port did; the port now also writes the gated words there, so csgo_unlitgeneric gets its fog (headless Edge,
  train_zoo without its lights: the emissive panels take the fog, Fullbright clears it).
- **Port check, 2026-12-04** (headless Edge, train_zoo, All Lighting; buffer words read back): distance curve
  200..3000 → 0x1b0 = (−200/2800, 1/2800); missing `…/does_not_exist_fog.vtex` → 0x08 = 1, 0x1cc = 2, the floor
  fades into the magenta / black checker past 200 units; `materials/fog.tga` → 0x08 = 0; height curve −100..700 →
  0x1c0 = (0.875, −0.00125), 0x214 = 700; lights removed → still gated; Fullbright → off words.
- **scenesystem vf 0x4b0** [D, scenesystem 20261124]: CSceneSystem (ISceneSystem vtable 0x1805f17c0; vf 0xa0 =
  0x1800e9cb0 "Begin has already been called…") slot 0x4b0 = 0x1800e2c30, `return this[+0x2a4c]`. The only write is
  the init 0x1800e5a00 (0x1800e5dfa): +0x2a4c = tier0 GetGameInfoBool("SceneSystem/CubemapFog", false). Its
  neighbours: +0x2a49 = Hammer/UsesBakedLighting && !Hammer/BakeOnlyCubemaps, +0x2a4a SceneSystem/VolumetricFog,
  +0x2a4b SceneSystem/NonTexturedGradientFog, +0x2a4e SceneSystem/WindController. csgo/gameinfo.gi `SceneSystem {
  "CubemapFog" "1" }`, so the cubemap gate is true in CS2. Port: no test (always on).
- **The sky's gradient fog** [D] (FUN_180177db0 0x180177db0, the same instructions in 20261112 / 20261124 but for rip / call offsets): after the map's
  own gradient_fog (the first call, flag argument 0) it runs a second call for view type 5, or view type 3 when the
  view is not 2D wireframe (vf 0x20 0x18016b370, false behind the mode gate), not GPU mode 9 outside sub-mode 2, and
  Draw Skybox (+0xcb) is on: `rendersky`'s gate (SKYBOX.md). It takes doc+0x6b8, the document's CExternalMap list,
  through FUN_180a26020: with the game setting Skybox3dInMainView (+0x990, HammerGameSettings_LoadFromGameInfo
  0x18097cb80; not in CS2's gameinfo) off, the first entry of type 1 (+0x10), else (types 0 / 2) the first one
  that loaded (+0x16b0) with a child whose vf 8 is true (FUN_180a9d1f0). Then FUN_1808862e0(entry +0x40,
  "gradient_fog") → FUN_18017bef0 → CGradientFogHelper 0x18011f600(helper, view attributes, 1). With the flag it
  writes `SkyGradientFogParams` 0x0685674b, `…2` 0x3a8e0763, `…3` 0xab3df747, `SkyGradientFogTexture` 0x0815eb76,
  with the same values as the map call, and **the same flag 0x6e0fad7e = 1**.
  - The CExternalMap list: CExternalMapHelper (HelperFactory_reference_map 0x180800ee0: helper `skybox_map` → type
    1, `global_map` → 2, else 0; map name from the `targetMapName` key) registers its map paths there (vf9 0x1808018c0
    → 0x180801a50, FUN_180800b40; one CExternalMap per path, shared). csgo.fgd: `skybox_map()` on
    skybox_reference (targetMapName, worldGroupID "skyboxWorldGroup0"). CExternalMap vf1 0x180a9cf20 loads the map
    (+0x40) and, for type 1, takes sky_camera's origin (+0x16e0) and `scale` (+0x16ec, default 1) when the map's type
    is 2 ('3D Skybox'), else logs "The selected skybox map is not marked as a skybox map" and clears +0x16b0; the
    type-1 pick does not check +0x16b0. The same entry drives Hammer's 3D-skybox layer in SetupRenderLayers
    (0x180174ffe, +0xcb and +0xcc; SceneUtils vf 0x178; attributes 0x8cd2032 (from the sky scale), 0x64a9813a, 0xadf5a2d2,
    0xaa7a6a35, 0x1e961ef, 0x821e2402). The world's `skyboxMapPath0..3` (CMapWorld 0x18096c880) do not feed it.
  - client.dll 20261124: the Sky* hashes occur only in FUN_1811d21a0 (0x1811d2b17..0x1811d2c09), the 3D-skybox scene
    layer (gated by 0x8cd2032 from the view's attributes): if the view has SkyGradientFogParams (FUN_181209110) it
    copies the four Sky* attributes into the sky layer's GradientFogParams / 2 / 3 / Texture, else the map's four;
    the flag is copied from the view. With the flag it then scales GradientFogParams by the sky scale
    (FUN_1811d16b0) and adds the sky origin's offset (z) to the two heights. The main view's fill 0x18121c7a0 reads
    only GradientFogParams*: with the flag and no map fog, each is FUN_18015a0b0(0, 0, 0, 0), so 0x170 = −0 / 0 =
    NaN, 0x178 = +inf, 0x174 = 1, 0x17c = 1e-7, 0x180..0x18c = 0, 0x190..0x19c = 0, 0x1a0 = 0, 0x1a4 = +inf, 0x1a8 =
    1, 0x1ac = 0, and 0x04 = 1. (Without the flag the fill uses the scene view's own fog, vf 0xe8 +0x5c, which
    Hammer's views leave off.)
  - Port: `fog-entities.ts` (`skyMaps`: the skybox_map-helper entities with a targetMapName in node order;
    `sessionSkyMap`: the session's list)
  - The list's order, read 2026-12-11 (20261112) [D]: CExternalMapHelper vf9 0x1808018c0 (attach to a document whose
    +0x67c bit 4 is clear) → 0x180801a50 → FUN_180a25f10(doc+0x6b8, type, name, instance): an entry of the same type
    and name (V_stricmp_fast) is reused only when it has no users (+0x20 == 0, FUN_180a9cf10) or the type is 2; else a
    new CExternalMap is appended (FUN_1800ad590). vf10 (detach, FUN_180801030) only drops the helper's instances from
    their maps (FUN_18060f950). Every frame of the session starts by removing the entries without users (0x180137e15 →
    0x180883e70 → 0x180a260b0, no condition; corrected 2026-12-25), the others keep their order. FUN_180a26020 returns the first entry of type 1 whether or not it has users, else the first loaded one with
    a user whose vf 8 (CExternalMapInstance vf3 0x180801830) is true. The attach order on load [D, 20261112, 2026-12-18]: a
    helper's vf9 runs when it is made in a document: CMapNode vf251 (0x180856ee0, the helpers' add) calls each new
    helper's vf 0x48 with the document; CreateHelpers (0x1808991e0) runs from OnAddedToDocument (0x18084ffc0 → vf
    0x7d0) and on a keyvalue edit (vf267). The load (0x18088c530) adds the world, then every node of a preorder walk
    over the children in their order (FUN_180864a30 / FUN_180864f00, +0x204 = 1, no filter flags): the loader's
    node order (`lib/vmap/load.ts` pushes a node, then visits its children). The port keeps each open session's
    list (`sessionSkyMap`): a deleted skybox_reference is gone, a retargeted one goes to the end,
    as in Hammer
    (I_CLOSED_G21_FOG_HELPERS.md §3 is closed by this)., loaded through `instances/prefab-maps.ts`; `gradient-fog.ts` `viewGradientFog`; `MapFog.tsx` gates the
    second call with `viewRendersSky`. The port does not draw a 3D skybox, so the Sky* values reach nothing; only
    the flag changes the main view. Check (headless Edge, own dev server, train_zoo without its fog entities, one
    3D view, All Lighting, buffer read back): no fog → off words; a skybox_reference to a map holding an
    env_gradient_fog → 0x04 = 1, 0x170.. = (NaN, 1, +inf, 1e-7, 0 …, 0x1a0 = 0, +inf, 1, 0); Draw Skybox off →
    off words; with a map env_gradient_fog too → the map's words.
- **scenesystem's copy of the cubemap data** [D, scenesystem 20261124]: FUN_180036370(attributes, data) reads
  0x74a6158f, 0xd0dd9453, 0xa54c33b2 (.x brightness → +0x20, (byte).w → +0x34), 0x3cb1d913 ((byte).x → +0x35, .y →
  +0x38, .z → +0x3c), 0xdd89c81b and 0xb197bf5f back into Hammer's data layout, and sets +0x36 (with the flag
  0x765c7d3c, FUN_18004d390). Its two callers run fog culling, only when +0x38 or +0x3c is finite (blend mode
  +0x34 == 1: either, else both): 0x1800f0460, the per-object CPU cull (counter +0x130), drops an object whose AABB's
  nearest point is at distance² ≥ +0x38 and/or (coordinate space +0x35 == 0) whose AABB lies past the height +0x3c
  (+0x3c ≥ 0: min z ≥ +0x3c; else −max z ≥ +0x3c); 0x18003db20 writes the GPU cull's
  attributes 0x1f230e81 = 1, 0xc8a407a3 = +0x38 ×4, 0x3700f805 = +0x3c ×4, 0x176ea83d = (space == 0), 0x8fcd4a1f =
  (blend == 1), 0xf2927a77 = 1. Both also need view vf 0x340 and the convar `sc_fog_cull` (DAT_180922c40 is its value; registered at
  0x180007df3, flags 0x4000, default 1) [D].
  In Hammer the helper (vf67 0x1800f8400, end) writes only +0x34 = (byte)`cubemapfogheightblendmode` and +0x35 =
  (byte)`cubemapfogheightcoordinatespace` (both default 0); +0x38 / +0x3c keep the CMapView ctor's +inf
  (0x18016d3b0: view +0x1a48 / +0x1a4c = 0x7f800000, data = view +0x1a10; the only writes in hammer.dll 20261112).
  FUN_18017e800 writes 0x3cb1d913 = (space, +inf, +inf, 0), or (0, +inf, +inf, 0) without a texture. So Hammer's
  views never fog-cull, and the port, which draws every object, matches.
- **Fog cube upload**: a fog cube that is not a full mip chain is uploaded with its own levels (texStorage), as the
  engine does.
- **CGradientFogHelper's early-out** [D, 20261124]: 18011f600 returns before writing anything when helper +0xa0 is set
  and +0xa8 is null. +0xa0 is the helper's `textureRequired` argument (factory 0x18011f380: KV3 bool through
  0x1813ef290, default 0) and +0xa8 the loaded `gradientfogtexture` (vf15 0x18011f4e0, a .vtex only). CS2's FGD
  declares `gradientfog()` with no arguments, so the early-out never fires for env_gradient_fog; the port has no
  branch for it.
- **The 3D skybox layer** (the CExternalMap list above) is not drawn by the port, so the Sky* fog values reach no
  object. That is the skybox feature, not lighting: PORT_STATUS.md lists it.

## 13. Light styles [D] (hammer.dll 20261112, 2026-12-18)

- **Key**: `light_style` (vf15 0x1808051a0 → +0xc0; the FGD type is `vdata_choice:scripts/light_styles.vdata`, default
  ""). The helper's style +0xc8 = FUN_18009a1d0(name): a registry CUtlMap by name compared with V_stricmp_fast
  (FUN_18009b260); a new name makes a CLightStyle (0x88 bytes: +8 name, +0x10 the dimmer CPiecewiseCurve, +0x50 the tint
  gradient, +0x68 the events) and fills it with FUN_180099930; "" gives none.
- **FUN_180099930**: `scripts/light_styles.vdata` from the resource system; nothing loaded or no root entry of that name
  (KV3 key hash, case blind) leaves the empty curve and gradient. Else "dimmer" (FUN_18009d840 → FUN_180c11ac0;
  an error or no keys → the default FUN_180c11a30: domain (0, 0)–(1, 1), spline keys (0, 0), (1, 1)), "tint"
  (FUN_180c13a30; an error clears it), "events" (each `event` name, non-empty, kept as MurmurHash2(name, 0x31415926)
  with `fire_time`; nothing in the light path reads them).
- **CPiecewiseCurve** (`lib/curve/piecewise-curve.ts`): load FUN_180c11ac0 (`m_spline` keys x, y,
  m_flSlopeIncoming / Outgoing; `m_tangents` m_nIncomingTangent / m_nOutgoingTangent by FUN_180c10c30, names from
  the table 0x1821e48a0: LINEAR, SPLINE, FREE, MIRROR, SINE, FLAT, an unknown name SPLINE; `m_vDomainMins / Maxs`),
  FUN_180c12740 (FUN_180c118f0 cuts both arrays to the shorter and pushes each x to at least the previous + 0.0001
  with maxss; then per key the slopes: LINEAR the one-sided secant, SPLINE the centred one, FREE kept, MIRROR in =
  out, SINE ±1.60305 / ±0.0413377 over dx (0xbfcd30be, 0xbd2951b8, 0x3d2951b8, 0x3fcd30be), FLAT 0), evaluate
  FUN_180c117a0 (binary search, Hermite ((c3·s + c2·dx) + 3dy)·s + m0·dx, ·s + y0 in float, s clamped to [0, 1];
  fewer than two keys: t itself; clamped to the domain's y with maxss / minss).
- **Gradient**: stops {m_flPosition, m_Color} (FUN_180c13b80; colour FUN_1813efe00: four ints RGBA, else three with
  alpha 255, else black), positions clamped to [0, 1] and sorted (FUN_180c13380, MSVC std::sort); evaluate
  FUN_180c13900 (binary search; no stops: white; Δ ≥ 1e-5: FUN_180c13e60 byte lerp truncated, else the stop's colour).
- **FUN_18009a0a0(style, t)**: no dimmer keys: dimmer 1, tint at 0.5; else t wrapped into the domain [x0, x1) (k =
  ceilf((t − x0) / span − 1)), the dimmer there and the tint at the fraction (span ≤ 0: the dimmer at x0, tint at 0.5);
  rgb = FUN_180bfdbe0(tint) × dimmer (`lib/lights/light-style.ts`, powf = tier0's CRT powf, `lib/mathlib/srgb-f32.ts`).
- **The clock**: the light helper ctor 0x180802750 registers a CThinkableHelper (FUN_180981cc0); FUN_180981ff0 runs from
  the main loop each app frame (0x180137d27 → FUN_180883e70 with think 1) and calls vf70 0x180806e70 on each: +0xd0 +=
  dt, then FUN_180802b70. dt = (float)Plat_FloatTime() − the last (−1.0 at start, so the first dt is 0.1; the gate
  0x1821dfe78 is a static 1 nobody writes).
- **FUN_180802b70**: when directlight (+0x114, V_StringToUint8) > 1 and a style exists, each scene object i of the
  helper gets colour_i × FUN_18009a0a0(style, +0xd0 − phase_i) as its colour (+0x1a4, FUN_180800280).
- **The phase**: RandomFloat(dimmer x0, x1) (tier0's stream, `lib/tier0/uniform-random.ts`) when the helper builds its
  scene objects: omni2 FUN_180805140 inside the |colour| ≥ 0.01 test before the split, rect FUN_180805140 after it,
  barn inline at 0x18080665e; one phase for all pieces (FUN_180a344f0 stores it per piece).
- Port: `features/map-lights/light-styles.ts` (registry, clock per light node, `styledColor`), `scene-lights.ts`
  (`style` only with directlight > 1, `phase` kept per node object and ForceLightsOn, as Hammer rebuilds on
  invalidation), `MapLights.tsx` (ticks the clock, writes each styled piece's colour into its record each frame, and
  a view with a moving style keeps drawing: `invalidate()` per frame). Checks: `piecewise-curve.test.ts` and
  `light-style.test.ts` against hammer.dll in unicorn (`tools/re/lights/light_style_emu.py`: 300 curves, 200
  gradients, 200 styles with tier0's V_powf and ucrtbase's ceilf, bit for bit).
- Waiting on thumbsrv (stopped for a CS2 content lock): the real `scripts/light_styles.vdata` (only in the VPK), so
  the shipped styles have not been looked at in a view; the perf run injected a style through `setLightStylesRoot`.

## 14. Reflections (view +0xcd) [D] (2026-12-24, builds 20261124)

ToggleReflections 0x1801ee070 (Display Options > Draw Reflections) flips the view's +0xcd and redraws. On in a new view; not
in a saved setting. The view build 0x1801773f0 hands it on as two attributes, both 1 only in a 3D view whose render mode is
3 or more and not 5, with +0xcd set: `renderreflections` 0xa5629c23 (§14.3) and `EnvironmentMaps` 0xae401481 (§14.1). The
environment map objects sit in the AllViewsIndirectLight world (0x181442450), which 0x180184810 adds to a view for modes 4
and 6 (7 / 9) only: so the switch shows in All Lighting and Indirect, and nowhere else.

### 14.1 Which environment maps a map has

- **Entity**: every class whose FGD entry has the helper `bakeresource( cubemaptexture, vtex, env_cubemap,
  "ToolObjects/CubeMap" )` (CBakeResourceHelper::vf2 0x1807d4cc0), one object per instance path. In CS2's FGD that is
  env_cubemap_box and env_combined_light_probe_volume (csgo.fgd excludes env_cubemap).
- **Keys** (client 0x180231540): `influenceradius` 512, `box_mins` / `box_maxs` ∓72, `edge_fade_dist` 256,
  `edge_fade_dists` 0, `indoor_outdoor_level`; `StartDisabled` makes the object hidden (0x180212e25 → 0x180230d50, flag bit 60): the list
  0x1801be490 keeps it out of the maps an object may take, so nothing of it shows; the port leaves it out. It counts for the 0x400 of the list only. env_cubemap_box and the two
  combined probe volumes are boxes, any other class a sphere. The tint is (1, 1, 1). `default_env_map` /
  `default_spec_env_map` (+0x65 / +0x66: no bounds) are in none of CS2's FGD classes: not ported.
- **Texture**: the `cubemaptexture` key, else `_bakeresourcecache/<map path>_baked/env_cubemap_<ids>.vtex`, `<ids>` the id
  path (0x1800ae170). Hammer takes those files out of `<map>_bakeresourcecache.vpk` beside the .vmap (0x1808a7030). With no
  texture, or one without its 27 radiance SH floats, there is **no object**: a map that was never baked shows no environment
  map, and no sky cubemap stands in.
- **Object** (client 0x180230d50): `+0x2d0`, the normalization: luma of SH L0 and L1 as irradiance / π, turned into the
  world, its xyz held under 0.99 of w.
- **Array** (0x1801be1c0): 340 cubes of 256², BC6H, 7 mips, for all views.

### 14.2 A view's records

- The world lists them (0x1801c78e0) by `indoor_outdoor_level`, highest first, then by volume (0x1801c9f70), smallest first;
  0x400 at most. The programs walk the list in this order and stop when the weight is used up.
- **More than 128 visible** (0x1801a9410): the ones *largest on the screen* stay. The size is what the culling 0x1800f0460
  stores for each visible object (draw entry +0x1c): 0x18004c390 of the sphere round the world bounds, radius ·
  (1 / tan(half the horizontal fov)) · rsqrtss(distance²), held to 0..1, 1 from inside. The sort is a binary insertion that
  stops at the first equal one. The bounds leave out the fades and are whole units (SetBounds 0x1800d5410).
- **Record** (0x1801b0fb0): 0x90 bytes at PerViewLightingConstantBufferGpu_t +0x190; count and bits as the barn lights'
  (+0x140..0x148, g_CullBits). The binner only clears the bits of records a tile cannot reach, and the programs test each
  record's box or sphere themselves, so the port sets every bit in one tile and one slice: the same image.

Port: `lib/lights/env-map-record.ts` (record, order, size and choice, bit for bit against the dll in unicorn:
`tools/re/lights/env_map_record_emu.py`, `env_map_view_emu.py`), `features/env-maps/`, `materials/env-view.ts`. Browser
limits, not Hammer's:

- a map opened from the user's own disk has no handle on the .vpk beside it. The asset server finds it in the install's
  content tree by the map's name, size and time (`/bakes`, `tools/thumbsrv/BakeCaches.cs`, as Load Compiled Vis Data does): a
  map under `content/csgo` or an addon shows its own bake. One kept elsewhere cannot: a file input gives the page no
  folder, and the server reads the install only;
- a `cubemaptexture` whose cube is not 256² is left out. 0x1801be1c0 copies face by face, mip m to mip m, when the formats
  are the same: a smaller cube fills a corner of each face and the rest keeps what the slot held before; of another format
  nothing is copied. Neither is a picture to reproduce;
- 340 cubes for the map; Hammer gives a full array's slots to the visible ones in turn (0x1801c7eb0 finds none free: the
  first one not visible loses its slot). A map with more distinct cubes misses the rest here;
- a material whose lit program needs more than 16 textures gives up the particles' sun shadows, then the fog cube, then the environment
  maps, then the light probe volumes (`sampler-plan.ts`, `fitView`, `fitPlan`; §15);
- the programs multiply a reflection by luma(ambient) / luma(the record's normalization, +0x2d0). Inside a light probe volume
  that ambient is the volume's (§15); in **Indirect**, where the view has no light object, reflections show inside volumes only;

#### 14.2.1 An object with a map of its own ("Explicit Cubemap")

- **The name** (vf206): `lightingorigin` of a CMapEntity / CMapPath (0x180898890), +0x3b48 of a mesh (`cubeMapName`,
  0x1808f4b60) and of a static overlay (`lightingOriginName`, 0x180904a50), +0x668 of a smart prop (`lightingOriginName`,
  0x1809bdb20), +0x1870 of a CMapCable (the port draws no cable). The entity is found by name in the object's own world
  (0x18092b9e0); its origin +0xa0 is the point, as it stands there. No entity: FLT_MAX, and the object stays with the binned maps.
- **When**: with the object's own scene objects (a model helper 0x1807eb170 on spawn, a model change, its own move, turn, scale
  or key; a mesh 0x1808f94c0; an overlay 0x1808fcde0; a smart prop's draw 0x1809e8d30). A move of the named entity alone
  changes nothing.
- **Space**: scenesystem 0x1800538e0 takes the point through the object's matrix unless +0x44a is set. A mesh and an overlay
  set it: the point is the world's, whatever instance path draws them. A model has the point in the entity's own space
  (inverse 0x180bfabf0 of angles and origin, no scale) and an object matrix with the scale (vf11 0x1809831a0) and the path: a
  scaled prop looks from a point s times as far from it. A smart prop part has Mᵀ(p - t) with M the matrix on top of the
  render context, the part's draw matrix (0x1809e8810 pushes it alone, 0x18141e950 with 0; CSmartPropModelInstance vf11 is
  the identity), and M takes it back: s² times the distance. A detail part goes into the clutter batch before that and has none.
- **Choice** 0x1801bf6f0, per visible object of flag bit 40 (0x1801b9e60): `chooseEnvMap`, checked in unicorn. A map the
  point lies in before one it does not; of two it lies in, the higher `indoor_outdoor_level`; else the nearer. The result is
  kept while the point and the list stay (`sc_cache_envmap_lpv_lookup`). The other branch there, objects sharing one lookup by
  the word at *(object +0xb0), is never taken: no function of scenesystem, meshsystem, hammer.dll or client.dll
  loads that pointer and stores to the word (a scan of every function for `mov [reg], x` on a pointer read from +0xb0).
- **Room** 0x1801a9410: the 0x80 records less the number of chosen maps go to the visible ones (the largest on the screen);
  chosen maps not among those follow, outside the count and the bits.
- **Program**: D_SPECULAR_CUBE_MAP_STATIC 1 (gameinfo `UseStaticEnvMapForObjectsWithLightingOrigin` 1), which reads the one
  record at the low 16 bits of the instance flags: its box or sphere for the parallax, no fade, no sky under it. Shaders
  without the combo (csgo_static_overlay, csgo_character, csgo_glass, csgo_water ...) keep the binned maps.
- **Switched off**: `EnvironmentMaps` 0 sets the type exclusion 0x20000 at the client view's +0x498 (0x18121d7b0); no map is
  valid (0x1801be490), the index is 0 and record 0 is all zero, so the reflection goes here too.

Port: `lib/lights/env-map-choose.ts` (`tools/re/lights/env_map_choose_emu.py`), `env-maps/lighting-origin.ts`,
`env-maps/env-map-explicit.ts`, `materials/env-origin.ts`. No map installed with CS2 sets one of the keys.

**Programs without indirect specular.** The pixel program's own dynamic rules clear the combo where it has no meaning
(materialsystem2 0x1800a59f0): `csgo_lightmappedgeneric` has `D_SPECULAR_CUBE_MAP_STATIC` REQUIRES its static combo 12, so a
material without indirect specular draws with the program it has without a lighting origin. Read from the `_ps.vcs` files
(DATA block, `m_dynamicComboRuleArray`); the static rules read the same way equal thumbsrv's for all 160 shaders asked. The browser gets these
rules from thumbsrv's `/shaderinfo` (`pixel.dynamicRules`): **a thumbsrv built before that field asks for a program that does not exist,
and such a mesh with a lighting origin is not drawn**.

### 14.3 Planar reflections: Hammer draws none

`renderreflections` makes the client (AddLayersToView 0x1811dd410) allocate the targets "CsgoReflectionColor" and
"CsgoReflectionDepth" (0x1811de181 → view vf 0x2c0 0x18011fb00) and hand them to 0x1811d94f0. That function never reads the
two parameters, and the targets are freed again (vf 0x2d0). So the attribute switches nothing that shows:

- scenesystem has the feature: 0x1800d40f0 marks an object whose material has `bNeedsDynamicReflectionMap` /
  `bNeedsDynamicRefractionMap` and fills its plane (normal (0, 0, 1), height = the top of its bounds), and 0x1800ebf80 makes
  the mirrored view. It returns without one unless the layer has the texture attributes 0x2b20988a (colour) and 0xf0988c2
  (depth). No DLL in `bin/win64` sets them: the four bytes stand only at scenesystem's own reads in all 157.
- 0x1800a34c0 also skips it for a layer with `m_bDisableReflectionsAndRefractions` (+0x2088 bit 0, vf 0x18 0x1800c7280),
  which every opaque object layer of the client sets.
- One installed material asks for a planar view at all: core `materials/dev/mirrortest.vmat` (`simple_water`). No
  csgo_water or csgo_water_fancy material does. `dynamic-reflection.ts` keeps the object flag, which the wire overlay reads
  (docs/re/WIRE_OVERLAY.md §2). What `simple_water` samples with the texture unset (g_tReflection, `__Attribute__`) shows in no tool view
  [D 2026-12-25]: the shader has no ToolsVis mode, so none of their layers draws it (`config/shader-layers.ts`; materialsystem2 0x18000b8d0,
  client 0x181204b40), only its depth. Were it drawn, both would read zeros: Direct3D 11 defines a read of an unbound slot so, and three binds a
  1 x 1 texture of (0, 0, 0, 0) for a null sampler (WebGLState.js createTexture, bindTexture).

What CS2's water reflects is in its own program: with F_REFLECTION_TYPE 2 a march through the depth copy, which reads the
colour copy where it hits, and under it the environment maps of §14.1 (docs/re/SHADERS.md §7.10). "Water Forward"
0x1811f5d80 binds those copies whatever +0xcd is; the switch takes away only the environment maps. There is no mirrored view,
so also none that would have to draw a 3D skybox.

## 15. Light probe volumes in a map view [D] (2026-12-25, builds 20261124; hammer.dll 20261112)

A volume replaces the sky's ambient light inside its box with baked irradiance: six colours per sample, one for each side of
a cube. It shows in **Indirect and All Lighting** (and modes 7 and 9, sub-mode 2) and in no other mode: its scene object is in
the AllViewsIndirectLight world (0x181442450), which 0x180184810 adds in those modes only, and its type flags 0x85000
(0x1800cd300) need `indirectlighting`. Draw Reflections does not touch it.

### 15.1 Files

- **Entity**: every class with the FGD helper `bakeresource( lightprobetexture, vtex, env_light_probe_volume,
  "ToolObjects/LightProbeVolume" )`: env_light_probe_volume and env_combined_light_probe_volume (lights.fgd:70, :130). One
  object per instance path (hammer 0x1807d4cc0).
- **Texture**: the `lightprobetexture` key, else `_bakeresourcecache/<map path>_baked/env_light_probe_volume_<ids>.vtex`
  (0x1807d3f80, folder 0x1807d3c40). Hammer takes the files out of `<map>_bakeresourcecache.vpk` beside the .vmap when it
  opens the map (0x1808a7030). BC6H, w × h × 6d: the slabs of +x, +y, +z, −x, −y, −z in z.
- **Handshake**: the helper has four texture keys (`lightprobetexture`, `_dlshd`, `_sh2_dc`, `_sh2_l1`). When any of them is
  empty, 0x1807d4cc0 writes MurmurHash2 (seed 0x3501a674) of `_bakeresourcecache/_baked/handshake_<ids>.` over the entity's
  `handshake`. The map's path is not part of it (0x1807d538a passes an empty one). Only with all four set does the key count.
- **Shipped bakes with a volume** (`content/csgo/maps`, node id, size): editor/toolscene_default (47) 40×40×240,
  toolscene_default_light (47) 40×40×240, toolscene_headlight (16) 40×40×240, toolscene_lighting_dark (16) 40×40×240,
  toolscene_lighting_de_dust_day (1065) 24×24×96, toolscene_lighting_de_dust_day_basic (1065) 88×88×528,
  toolscene_lighting_de_nuke_basic_mono (1072) 40×40×240, toolscene_lighting_de_nuke_day_basic (1072) 40×40×240,
  toolscene_thumbnail (47) 40×40×240; templates/de_template (11) 12×12×48, whose .vmap is not shipped. None has the direct
  light files (`_dlshd`) or the SH ones (`_sh2_*`). The zoo maps have volumes and no bake.

### 15.2 What a volume becomes

- **Keys** (client 0x1802823a0): `box_mins` / `box_maxs` ∓72, `voxel_size` 0, `indoor_outdoor_level`, `StartDisabled`,
  `light_probe_size_*` / `light_probe_atlas_*`.
- **Without its texture the object is still there** (0x180273fc0, unlike an environment map) and reads the well-known
  black texture: **an unbaked map has no sky ambient inside its volumes**. StartDisabled hides the object.
- **Record** (0x1802813c0, 0x90 bytes, PerViewLightProbeVolumeConstantBuffer_t, 400 at most, 0x1801ba530): the world into
  [0, 1]³, half a texel of clamp on each side, colour 1, the part of a larger texture.
  The hidden bit (0x1000000000000000) is all it sets: the object keeps its record and its place in the list. A node that is
  not drawn (hidden, cordoned off) has no object (0x1814209a0).
- **The list's order**: the newest object first. 0x1800cd300 adds each new object at the head (0x1800d08b0 with 0xffff), and
  0x1801ba530 walks from there, taking the view's worlds only (+0xe1d8, tools mode). A node's object is made again when its keys
  or place change, when it is shown again and when its selection state changes (0x181420500 → 0x181444220). Objects made in one
  pass come from the thread pool (CToolScene +0xe0, set by default at 0x180876b94), so Hammer itself has no fixed order among them.
- **Which record** (0x1801c90a0): by handshake, the first of that list. 0 is never entered: a volume with all four texture keys
  and no handshake is not drawn. Two of one handshake read the first one's record, each in its own box.
- **Which volume a pixel takes**: the visible ones (at most 0x80, the largest on the screen: 0x1801a9410), ordered by
  0x1801cc400: `indoor_outdoor_level` highest first, then the smaller box. The programs add them up in that order until the
  weight passes 0.99; what is left is the sky's ambient. The box is grown by 0.1 and has no fade
  (`WorldRenderer/LPVEdgeBlending` 0), so in fact the first volume a point lies in takes it.
- **A selected volume** (`is_selected_in_hammer`: node +0x1f0, also set by a selected group, 0x18086bf80), grid off, reads
  a checker in place of its texture: "LightProbeVolumeToolsSelection_AmbientCube" (0x180274020), cells of `voxel_size`, at
  most 128 an axis, (0, 113, 113) and (140, 140, 140) of 255.

### 15.3 The programs

`D_BAKED_LIGHTING_FROM_PROBE` is on for every lit draw (0x1800d40f0 NeedsLightProbe → object flag bit 41 → 0x180079ec0):
meshes, models, overlays, projected decals. csgo_character reads the volumes without a combo. The render mode only changes
the count in the buffer (+0x158), never the program.

**Sprites, trails, ropes** [D 2026-12-25]: particles 0x1802bfcb0 sets the combo through scenesystem vf 0x388 (0x1800fe760) for a renderer
with m_flDiffuseAmount (+0x1508) > 0 in every layer whose view has a light binner, but for the particles' shadow layers (layer flag
bit 24: client 0x1811eac8e, 0x181216bca). It does not ask for a tool or a map view, nor for the render mode. The vertex program reads
the volumes. No program of spritecard.vfx (562 pixel, 51 vertex) has a cube array texture: a sprite reads no environment map.

**Which texture** [D 2026-12-25]: most lit programs read a volume's own texture through its record (+0x4c). Those that declare
`g_tLPV_Irradiance` (spritecard, generic, cables, csgo_projected_decals, csgo_eyeball, csgo_water, csgo_simple_liquid, csgo_weapon_sticker,
csgo_lightmapped_4wayblend, grasstile, simple, lpv_debug_grid) read the attribute LPV_Irradiance (0x1dc23829). scenesystem 0x1801aee60 sets it
per layer: black (well-known 6), then, with gameinfo's LPVAtlas (1 in csgo), the texture of the first volume of the first
of the view's worlds that has one (table +0x88, 0x1801baa00; so the newest object, §15.2; no frustum, no handshake, StartDisabled
counts). A prefab's nodes are in the document's world (CMapPrefab vf6 0x180993b60 → 0x18088ce80), so its volumes are in the same list. A compiled map has one texture for all volumes; in Hammer
each has its own, so there these programs read the first volume's texture in every volume, each with its own record's place and size.

### 15.4 The LPV sample grid (+0x43, not saved)

A **selected** volume with a baked texture shows a sphere at each sample (scenesystem 0x1801bdc80 → 0x1801bdf70), and reads
its own texture in place of the checker. Points 0x1800d1590 / 0x1800d17c0: one per texel (128 an axis, `light_probe_size`
when set), none past 0x200000. Draw 0x1800d1e00: `materials/dev/lpv_debug_grid.vmat`, point size 4, roughness 0.5,
metalness 0, albedo 0x808080, lit by the volumes. The View menu's "Show LPV Sample Vis" shows the setting's state; its
command `ToggleLPVSampleVis` has no handler in hammer.dll (the name's one reference is the menu builder 0x1801d277d).

### 15.5 Preview Baked Lighting (menu 0x1801d3cd0)

The Bake items (0x180144a40) run Valve's GPU ray tracer and write the .vpk. Clear All Lighting / Clear Lighting On
Selection (0x180144be0) drop the baked files and write the .vpk again (HammerBake_WriteBakeResourcesPackage). Neither is ported: the
page cannot write beside the map.

### 15.6 Port

`lib/lights/light-probe-record.ts` (record bit for bit against client.dll in unicorn:
`tools/re/lights/light_probe_record_emu.py`), `lib/lights/probe-grid.ts`, `features/light-probes/`,
`materials/probe-view.ts`, `lib/cs2-shader/lpv-grid-vertex.ts`. Browser-only, with the same image:

- one 3D texture for all volumes of the map (half floats), each a part of it by the record's own scale and bias, with a
  border of one texel for the linear reads past an edge;
- a second buffer of records whose scale and bias lead to the first volume's part, for the programs that read the texture by name
  (`materials/probe-block.ts`, at the same binding point; the same bytes when all volumes share a texture);
- the checker, one black texel and the bits of one tile and one slice are there from the start;
- a map without volumes keeps the programs without the combo;
- the grid's points are instances of four corners: WebGL2 has no geometry stage.

Limits, not Hammer's: a material whose program has no texture unit left gives up the particles' sun shadows, the fog cube, the environment
maps, then the volumes; more volumes than one 3D texture of 2048³ holds read black (a console warning); a `_dlshd` texture of a
user's own bake is not read.

## 16. The lights of particle effects [D] (hammer.dll 20261112 / 20261124, client, scenesystem, particles 20261124; 2026-12-25)

An effect in the map lights the map. Hammer's particle query `CParticleSystemQueryHammerMapDoc` (vtable 0x181753638) hands the lights on:

| class | query | then |
| --- | --- | --- |
| C_OP_RenderStandardLight (particles 0x1802ee500) | vf 0x110, 0x1807f6790 | ToolService vf 0x138 → client 0x180b7f5c0 → scenesystem vf 0x130 (0x1800cff50) |
| C_OP_RenderOmni2Light (0x1802f10a0), C_OP_RenderLightBeam (0x1802f4950) | vf 0x120, 0x1807f5e30 | ToolService vf 0x148 → client 0x180b7edf0 → scenesystem vf 0x128 |
| C_OP_UpdateLightSource (0x1802733b0) | none: scenesystem vf 0x130 itself, in the world of the root collection | |

- **When.** The step calls a renderer's draw (vf 0x180) while it has a strength, else vf 0x188, which frees every light (0x180048287; 0x1802ee480, 0x1802f0ee0). No view takes part: an effect
  out of sight moves its lights on. A slot goes by the particle's id and keeps its light object; the end of a draw frees the slots without a light (0x1802ee3f0 → query vf 0x118).
- **Where.** The effect's world is AllViewsParticles. A 3D view takes it in every render mode but wireframe, while Draw Particles is on (0x180184cdb), so Indirect Only shows these lights too. A prefab's
  effects are in the document's own world (0x180993b60). AllViewsDirectLight alone decides whether a map is unlit (0x180886560): an effect does not make it lit.
- **Hidden, deleted.** A node that is not drawn, or Show Particles off, destroys the instances (0x1807f5b60, 0x180820290, 0x180820d20), and their lights. One instance per instance path (0x1807f5f80).
- **Description.** A point light with m_bCastShadows is six barn lights, one per side of a cube (0x1804a3ce0 type 1, `lib/lights/point-pieces.ts`, checked in unicorn), a spot light stays one. An FX light has no shadow
  and no specular. C_OP_UpdateLightSource never writes the cast flag, whose default is 1 (0x1801bf5f2): it always casts. Omni2 and beam lights are as a light entity with directlight 2.
- **Gather** (0x18019f300, 0x1801a1460): black ones left out; no fade by screen size, of the light or of its shadow; the shadow views leave out the casters of mode 0. Then one list with the map's lights, sorted and
  cut to 315 (`light-select.ts`). Of a standard light the draw reads neither m_nPriority nor m_lightCookie (no
  access to +0x1670 / +0x1678 in 0x1802ee500), and nothing in scenesystem.dll reads the bounce flag or the fog mode of its object (+0x155, +0x157) or m_bRenderDiffuse (+0x158: neither 0x1801a1460 nor 0x1804a3ce0 reads it, so a light with it off still lights) (no byte read; client.dll copies them, 0x180b7f5c0).
- **Shadows** need Draw Shadows and a render mode over 2 that is not 5, as the map's. A light that moves keeps its cached rect: it is drawn again when it is new or due (0x180154560) and read through where the light is now.
- **Tool scenes** go through the same client functions (PET 0x1803ed130, 0x1803ecff0), shadows included (PET_LIGHTING.md §9e).

**Port.** `map-lights/effect-lights.ts`: the renderers of a view (`map-particles/hooks/use-effect-lights.ts`) are its sources; `MapLights` adds their lights to the view's. A record lives as long as its light object, so
nothing is rebuilt while an effect plays. In a view whose ToolsVisMode has no direct light in client.dll's table 0x182251c80 (fullbright 1, the Asset Tag View 0x3c, Cubemap Reflections 17) the binner layer drops them, as the worklight: the light objects have the direct flag whatever world they are in. Until 2026-12-25 `MapLights` also ran in those views for the sprites; spritecard.vfx's ToolsVis program shows the light in mode 2 (Diffuse Lighting) alone. A map view's sprites read the view's own buffers, atlas, cookies
and fog (`particle-render/map-textures.ts`), no longer the Particle Editor's rig. An effect whose definition has an FX light, one without specular, a sphere or a beam asks for the ToolsVis programs
(`materials/lit-programs.ts`) once, when it is loaded; the swap gate keeps the old picture until they have linked.
