# PET preview lighting (light rig → scene lights → the spritecard light sum)

How Valve's Particle Editor lights its preview, from the binaries of build 20261124: pet.dll (the tool-scene
widget is linked into it), toolscenenodes.dll (loads the background map), scenesystem.dll (fills the view's
buffers), assetpreview.dll (the background colour), materialsystem2.dll (the post-processing constants, §6). Ghidra project "hammer" (ReVa :8081):
`/pet_20261124.dll`, `/toolscenenodes_20261124.dll`, `/scenesystem_20261124.dll` (imported and analysed this
pass); assetpreview.dll read with capstone (`tools/re/disasm.py`, `rtti_vtable.py`) from the install.
Tags: [D] decompiled / read, [I] inferred, [O] open. The view mode and rig selection are in
`PARTICLE_RENDER.md` §5; this file starts at the rig's background map.

## 0. Result

What spritecard's vertex program sums per vertex (forward lit combo, `PARTICLE_RENDER.md` §5), with the values
PET's default rig "Dark" produces:

```
L = LB[0x120].rgb            ClearColor, linear                           (0.0452, 0.0452, 0.0452)
  + LB[0x79a0].rgb           the sun's colour (no N·L)                    (1.6, 1.6, 1.6)
  + Σ barn lights            the fill light_environment, directional      (0.55, 0.55, 0.55)
  + (LB[0x7c], LB[0x8c], LB[0x9c])   the sky ambient's constant term      (0.6259, 0.7307, 0.9019)
pixel: colour × (L × m_flDiffuseAmount + m_flSelfIllumAmount)            (spritecard PS, PC c0.y / c0.x)
display: blended in linear HDR, then post_process's filmic curve, exposure 1, white 2^4   (§6)
```

LB = PerViewLightingConstantBufferGpu_t. The vertex program's members: `_m4` = 0x70 (3 × vec4, .w read),
`_m5` = 0x120, `_m6` / `_m7` / `_m8` = 0x130 / 0x160 / 0x170 (binning), `_m9` = 0x79a0, `_m10` = 0x7a18; the
offsets follow from the translated block's `_pad` members (`lib/cs2-shader/std140.ts`).

## 1. Background map [D]

- pet.dll 0x1803fda80 (CLightingControlRig, `lightingcontrolrig.cpp`): the rig's `m_MapName` goes to
  `g_pToolSceneNodeFactory` (toolscenenodes) vf 0x58 (create a map node) then node vf 8 (load: path, 1, rig
  +0x168, 0). There is no compiled `toolscene_default.vpk`; the content `.vmap` is read
  (`content/csgo/maps/editor/toolscene_default.vmap`, with `toolscene_default_bakeresourcecache.vpk`).
- The map's light_environments (DMX, in file order): key `angles 50 219.713 0`, `color 255 255 255`,
  `brightness 1.6`, `castshadows 1`, `skycolor 211 226 248`, `skyintensity 0.960784`,
  `skyambientbounce "100 100 100 0"`; fill `angles 4.083 45.965 -22.932`, `brightness 0.55`, `castshadows 0`,
  `skycolor 0 0 0`, `skyintensity 0`.

## 2. toolscenenodes: a light_environment becomes a scene light [D]

- 0x180233d70 (the CMapEntity light description): type 2 for `light_directional` / `light_environment`;
  colour = `color` ("%d %d %d" → 0x1804e9d00: byte/255, clamp, sRGB EOTF; 0x1801a5630) × `brightness` ×
  `brightnessscale` (desc +0x04); direction = the angles' forward (desc +0xa4..+0xac), **negated for type 2**
  (towards the light); numcascades default 3 for light_environment; `castshadows`, cascades, `directlight`,
  `bouncelight`, `baked_light_indexing` as listed there.
- 0x180235450 (the entity → light object): after creating the light object (0x180231f60) it takes the light's
  sky component (0x18022ffe0) and writes three vec4 attributes on the object:
  `0xe3e2f785` (R), `0xa9844f8b` (G), `0xbf7a0f9a` (B), each `(0, 0, z, w)`.
  - sky (0x1802216f0) = linear(`skycolor`) × `skyintensity` × `brightnessscale` (component +0xa0 / +0xa4 / +0xb4,
    parsed by 0x1802217b0);
  - bounce, s (0x180221650) = linear(`skyambientbounce`), its alpha byte / 255;
  - X = the light's colour, q = the direction's z (towards the light);
  - `w = sky·(1 − s/2) + sky·bounce·s/2 + X·|q|·bounce·s/2`,
    `z = sky·s/2 − sky·bounce·s/2 − sign(q)·X·|q|·bounce·s/2`: up (n.z = 1) = sky, down = sky·(1 − s) +
    bounce·s·(sky + X·q). With the key's bounce alpha 0, **ambient = sky**.
  - [I] V_StringToColor gives alpha 255 when the string has three numbers.
  - It also writes 0x7506b3e2 and 0x871db7be (not read by the light sum).

## 3. scenesystem: the view's sun and lights [D]

- The view's light list (+0xe3b0, 0x640-byte records, count +0xe3a8): record +0x18 is the scene light's barn
  intermediate (0x1804a3ce0; record +0xa8 = direction, +0xcc = colour, below).
- Sun: the CSM setup (0x1801a5c00, "CSM%i") stores the shadowed sun's record at view +0xe590 and sets
  **+0xebd8**; 0x1801a7fd0 then makes it **+0xebd0** and removes it from the list. Without a CSM light the first
  record passing 0x1804a4ee0 (infinite bounds, ±262144) becomes +0xebd0. PET: the key (castshadows 1) [I: its
  CSM allocation succeeds].
- 0x1804a3ce0 type 2 (directional): intermediate +0x90 = desc direction (towards the light), +0x9c = 0
  (directional), +0xb4 = desc colour (no falloff match, unlike point lights), +0xa0 / +0xa4 = 0x3f7ffffe (the
  barn-door edges), +0xc8 = 1 / +0xac = +0xb0 = 0 (fades), projection box ±262144 × 524288.
- Every other record becomes one g_BarnLights entry (480 bytes) through the GPU writer 0x1801b14b0 (vf 0x70 of
  CLightBinnerGPU, vtable 0x1805fe6a8; uploaded by 0x1801b2450): m0 = world → box (0x1804a65f0), m2 (0x80) =
  intermediate +0x90 (w 0 = directional), m3 (0x90) = +0xc8, +0xcc, +0xac, +0xb0, m4 (0xa0) = colour × record
  +0x1b8 × (+0x1c0 or +0x1c4 by a view flag), m8 (0xd0) = shadow atlas rect (0 without shadows), m9 (0xe0) =
  +0xa0 / +0xa4 / +0xa8 without a cookie, m13 (0x108) = flags, m15 (0x110) only with flag 0x100.

## 4. PerViewLightingConstantBufferGpu_t, the members the light sum reads [D] (0x1801af7b0)

| offset | value |
| --- | --- |
| 0x70 / 0x80 / 0x90 | the sum of attributes 0xe3e2f785 / 0xa9844f8b / 0xbf7a0f9a on `**(view+0xebd8)` (the CSM sun's light object, attribute table +0xa8); zero without a CSM sun |
| 0xa0 | Rec.709 lumas of the x, y columns, min(luma z, 0.95 luma w), luma w |
| 0x120 | the layer attribute 0x8310aef1, set by 0x1800babc0 on the forward layers: view attribute **0xff90c40e** if set, else **(linear(ClearColor.rgb), ClearColor.a)** (0x18049cbe0 is the sRGB EOTF) |
| 0x7990 | sun: record +0xa8..+0xb0 (towards the light), max(0.04, +0x210); none: (0, 0, −1, 0.04) |
| 0x79a0 | sun: record +0xcc..+0xd4 (colour × brightness), +0x1c4 |
| 0x130 / 0x160 / 0x170 | light binning (§7.2 of `SHADERS.md`) |

- **0xff90c40e**: Hammer writes (1,1,1,1) in fullbright (`SHADERS.md` §7.5), so unlit sprites there are lit by 1.
  PET writes it only from CToolScene::AddRenderLayers' flag (pet.dll 0x1803f2010 → 0x1803f2dc0 param 9) = scene
  float 0x660d3c06, which nothing in pet.dll sets: never in PET.
- **ClearColor** (0x3bd56002) = CToolScene +0x104 (0x1803f2dc0 param 7). The ctor (0x1803efbfe) sets
  60/255 × 3, alpha 0; every frame the widget (0x1803e3490) sets it from `AssetPreviewSystem_001` vf 0xd8
  (assetpreview.dll CAssetPreviewSystem, vtable 0x182a77028: returns +0xd4; the default is 0x1806c33c0 =
  **0x003c3c3c**, R = G = B = 60, A = 0; "Pick Global Background" changes and saves it, vf 0xe0).
  [I] a fresh install keeps the default.

## 5. Browser (web/src/features/toolscene-lighting/)

| file | from |
| --- | --- |
| `background-map.ts` | §1: `/game/maps/editor/toolscene_default.vmap` (copied by `scripts/sync-game.mjs`), lib/dmx + lib/vmap |
| `scene-light.ts` | §2 |
| `lighting-images.ts` | §3, §4 into PET's own EngineView (`materials/engine-buffers.ts`); Hammer's views keep theirs |
| `particle-render/spritecard-material.ts` | binds PET's images; waits for the map before the first draw |

Simplifications, each marked in the code:
- [I] binning: one tile, one depth slice (_m6 = (1, 0, 1), _m7 = (31, 1), _m8 = 0), every light in both words.
  Same sum as the engine for directional lights, which cover every cluster.
- [I] the barn light's m0: an orthographic box spanning ±262144 (not FUN_1804a65f0's matrix); only the inside
  test reads it for a directional light without fades.
- [I] record +0x1b8, +0x1c0, +0x1c4 taken as 1 (light object scales not traced).

## 6. Tone mapping [D]

The sprites blend in a linear HDR target (their output is linear, unclamped); post_process.vfx then maps it to
the display. materialsystem2.dll 20261124 (Ghidra `/materialsystem2_20261124.dll`, imported this pass) and the
post_process pixel program (thumbsrv `/shader?name=post_process`, D_COLORBUFFER_TONEMAPSPACE 0):

- **The vpost.** The background map's post_processing_volume: `postprocessing
  lighting/postprocessing/editor/toolsscene_default.vpost`, `enableexposure 1`, `minexposure 1`,
  `maxexposure 1`. The compiled `toolsscene_default.vpost_c` (game/csgo) holds `m_toneMapParams`: exposure bias
  0, shoulder 0.15, linear strength 0.5, linear angle 0.1, toe strength 0.2, toe num 0.02, toe denom 0.3,
  white point 4. `m_bHasColorCorrection = false` (its 32³ LUT is the identity), no vignette, no local
  contrast, screen bloom 0.0368. PostProcessingTonemapParameters_t (schema field records 0x18014a9a0..) puts
  those at +0x00..+0x1c.
- **Blend.** A CPostProcessingSystem virtual, 0x180057960, blends the volumes' blocks; the tonemap block goes through 0x18005a3b0 (weighted sum, normalised when the weights pass
  1) into the state (+0xec..+0x124).
- **PostProcessingConstantBuffer_t** (0x48 bytes) is written by 0x18005ad60:

  | member | value |
  | --- | --- |
  | _m0 | `V_powf(2, exposureBias)` |
  | _m1.._m6 | shoulder, linear strength, linear angle, toe strength, toe num, toe denom |
  | _m7 | `V_powf(2, whitePoint)`: the white point is in stops (4 → 16) |
  | _m8 | 1 / curve(_m7), curve below |
  | _m9.._m17 | the shadow / highlight terms, only with the state flag (+0x128); not read by this combo |

- **The pixel program**: `x = min(c · PV._m0 · PP._m0 · 2.8, PP._m7)`;
  `t = ((x(Ax + CB) + DE) / (x(Ax + B) + DF) − E/F) · PP._m8` with A..F = _m1.._m6; exact sRGB encode;
  `pow(c, FullScreenGamma / 2.2)` (2.2: identity). **2.8 is a literal in the program**, not a CPU value.
  With these params, scene 1.0 → 0.559, 2.9 → 0.860, 16/2.8 = 5.71 → 1.
  - VRF (`ScenePostProcessVolume.cs` TonemapSettings) uploads the white point as `WhitePoint · 2.8`; the binary
    uploads `2^WhitePoint`. The port follows the binary.
- **PV._m0, g_flToneMapScalarLinear** (pet.dll 0x1803e1d40, the tool scene's tonemap): CToolScene +0x10c8 is the
  mode of the "Tonemapping" popup (0x180401810: None / Auto / Override; the ctor 0x1803ef9a0 sets 0 = None,
  +0x10cc = 1.0). None sets CTonemapSystem (scenesystem vtable 0x1805f9d08) vf 0x28 with vf 0x30's value, which
  is a constant 1.0 (0x18018d230). Override uses +0x10cc (slider −3..6 in stops, 0x1803e1780 = log2). Auto
  returns the system's scalar (vf 8 = +0x10), clamped by the volume's 1..1. **Scalar 1** in every mode at
  defaults. [I] a fresh install has no saved mode.

Browser: `web/src/features/toolscene-post/` (`tonemap.ts` = 0x18005ad60 and the program's curve;
`components/ToolScenePost.tsx` renders PET's scene into an RGBA16F target, 4× MSAA, and draws the curve to the
canvas). The spritecard material no longer encodes its output.
- [I] The empty view is cleared to the HDR value the curve maps to the pane's `#2e2e2e`. PET's own background
  (ClearColor 60 60 60, or the env_sky `sky_default_grey` × 0.22) is not settled.
- [I] The grid, plane and axes (three.js helpers, not PET's) go through the curve too; at their values the
  curve is close to the identity.
- [I] D_COLORBUFFER_TONEMAPSPACE 0 (the forward target holds plain linear colour).

## 7. Open [O]

- Screen bloom (`m_flScreenBloomStrength` 0.0368, BLOOM_BLEND_SCREEN): needs the bloom pyramid; not ported.
- PerViewConstantBufferCsgo_t fog: left zero (the background map has no fog entity; what tools mode writes is
  not traced).
- The "+ Headlight" rigs (a camera-parented sun, (−1,0,0) view space, 245 250 255 × 0.75): not ported; with
  "Dark" it does not apply.
- Light probe volume / baked cubemap: the sprite light sum does not read them (D_BAKED_LIGHTING_FROM_PROBE not
  in the combo); other materials in PET's preview would.
- 0x7506b3e2, 0x871db7be (§2) and the light object scales (§5).
