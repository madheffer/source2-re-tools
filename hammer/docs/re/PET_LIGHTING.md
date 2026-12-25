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
L = LB[0x120].rgb            view attribute 0xff90c40e, not set by PET    (0, 0, 0)
  + LB[0x79a0].rgb           the sun's colour (no N·L)                    (1.6, 1.6, 1.6)
  + Σ barn lights            the fill light_environment, directional      (0.55, 0.55, 0.55)
  + (LB[0x7c], LB[0x8c], LB[0x9c])   the sky ambient's constant term      (0.6259, 0.7307, 0.9019)
pixel: colour × (L × m_flDiffuseAmount + m_flSelfIllumAmount)            (spritecard PS, PC c0.y / c0.x)
display: blended in linear HDR, then post_process's default curve (linear, white 2^1.5), exposure 1   (§6)
```

LB = PerViewLightingConstantBufferGpu_t. The vertex program's members: `_m4` = 0x70 (3 × vec4, .w read),
`_m5` = 0x120, `_m6` / `_m7` / `_m8` = 0x130 / 0x160 / 0x170 (binning), `_m9` = 0x79a0, `_m10` = 0x7a18; the
offsets follow from the translated block's `_pad` members (`lib/cs2-shader/std140.ts`).
[D 2026-12-25] The last line of the sum is what a sprite outside the rig map's light probe volume gets. Inside it the volume's baked
light takes its place, faded over the volume's edge (§9c).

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
  - [D] `skycolor` (+0xa0) and `skyambientbounce` (+0xb8) are read by 0x1802217b0 through 0x180309540, which
    calls tier0 V_StringToColor (IAT 0x1809c5740) as (str, &out, &ok, NULL, flags 0, ctx). V_StringToColor
    (0x180167560, same bytes in 20261112 / 20261124): length 6 / 8 without white space = strtoull base 16
    (0x1802c2cc8; partial reads count, e.g. `ff80zz` = 0x00ff80); otherwise up to four strtol base 10
    (0x1802c2c14): **three numbers give alpha 255**, a fourth sets it; fewer than 3, a value outside 0..255,
    an unread token (`1 2 3 `) or text after the fourth is an error = (0, 0, 0, 255). Port:
    `lib/tier0/string-to-color.ts` (42 vectors from the export under unicorn), used by `scene-light.ts` and
    `lib/vmap/entity-color.ts` (which took 4 of 5 numbers and rejected partial hex). Cost: 20 000 parses
    6.1 ms median / 6.7 p95 (old 5.6 / 7.4), 25 runs. A missing key leaves the field as
    the component's factory 0x180221590 (`bakeskylight`) makes it [D 2026-12-24]: +0xa0 and +0xb8 (0, 0, 0, 0), skyintensity 0,
    skytexturescale 1, brightnessscale 1, sunlightminbrightness 32, directlight and bouncelight 1, skybouncescale 1. So no
    `skyambientbounce` is bounce alpha 0 (ambient = sky), not 255.
  - It also writes 0x7506b3e2 (`skycolor`) and 0x871db7be (`skyambientbounce`), not read by the light sum.

## 3. scenesystem: the view's sun and lights [D]

- The view's light list (+0xe3b0, 0x640-byte records, count +0xe3a8): record +0x18 is the scene light's barn
  intermediate (0x1804a3ce0; record +0xa8 = direction, +0xcc = colour, below).
- Sun: the CSM setup (0x1801a5c00, "CSM%i") stores the shadowed sun's record at view +0xe590 and sets
  **+0xebd8**; 0x1801a7fd0 then makes it **+0xebd0** and removes it from the list. Without a CSM light the first
  record passing 0x1804a4ee0 (infinite bounds, ±262144) becomes +0xebd0. PET: the key (castshadows 1).
  Its CSM setup succeeds [D 2026-12-23]: 0x1801a3980 calls 0x1801a5c00 before any barn light takes a rect, for the first
  shadowed directional light of the list, and only a failed rect for cascade 0 leaves no CSM sun. A cascade is at most
  2048² and there are at most 4; the view's atlas is the factory's 6144² (attributes 0x6898c5d1 / 0x3997bddd, which PET
  does not set), last frame's dynamic rects are freed first, and no rig light but the key casts shadows. The view's own
  shadow flag +0x5736 (vf 0x178) is 1 from the ctor (0x18011d2fb) and PET never calls its setter (vf 0x180): the
  attribute drawshadows of PET's "Draw Shadows" is read only by the reflection / refraction view builder (scenesystem
  0x1800ebf80 at 0x1800ec0a5), so the checkbox changes neither the sun nor the sky ambient.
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
| 0x120 | attribute 0x8310aef1. client.dll's pipeline set-up (0x18120aa80 → 0x18121a310) gives the whole view the value of view attribute **0xff90c40e**, else **(0, 0, 0, 0)** (0x18015a0b0); the viewmodel layers (0x1811f3dd0) do the same. [D 2026-12-23] Until then this row described scenesystem's own Forward pipeline (0x1800babc0), whose default is the linear ClearColor; the "Tools" pipeline is an alias of "CSGO", so no tool view runs it |
| 0x7990 | sun: record +0xa8..+0xb0 (towards the light), max(0.04, +0x210); none: (0, 0, −1, 0.04) |
| 0x79a0 | sun: record +0xcc..+0xd4 (colour × brightness), +0x1c4 (0 for a toolscene sun, [D] 2026-12-16) |
| 0x130 / 0x160 / 0x170 | light binning (§7.2 of `SHADERS.md`) |

- **0xff90c40e**: Hammer writes (1,1,1,1) in fullbright (`SHADERS.md` §7.5), so unlit sprites there are lit by 1.
  PET writes it only from CToolScene::AddRenderLayers' flag (pet.dll 0x1803f2010 → 0x1803f2dc0 param 9) = scene
  float 0x660d3c06, which nothing in pet.dll sets: never in PET.
- **ClearColor** (0x3bd56002), what the view is cleared with (not part of the light sum) = CToolScene +0x104 (0x1803f2dc0 param 7). The ctor (0x1803efbfe) sets
  60/255 × 3, alpha 0; every frame the widget (0x1803e3490) sets it from `AssetPreviewSystem_001` vf 0xd8
  (assetpreview.dll CAssetPreviewSystem, vtable 0x182a77028: returns +0xd4; the default is 0x1806c33c0 =
  **0x003c3c3c**, R = G = B = 60, A = 0; "Pick Global Background" changes and saves it, vf 0xe0).
  [D 2026-12-23] A fresh install keeps the default: the settings read 0x180024570 takes `background_color` with 0x1806c33c0's
  value as the fallback and clears its alpha byte (0x180024606); with no settings block it stores the default (0x18002477f).

## 5. Browser (web/src/features/toolscene-lighting/)

| file | from |
| --- | --- |
| `background-map-entities.ts` | §1: `/game/maps/editor/toolscene_default.vmap` (copied by `scripts/sync-game.mjs`), lib/dmx + lib/vmap |
| `scene-light.ts` | §2 |
| `rig-lighting.ts`, `probe-light.ts`, `probe-textures.ts`, `probe-volume.ts` | §9c: one tool scene's lighting; PET's is `background-map.ts` PET_LIGHTING, ModelDoc's one per window |
| `lighting-images.ts` | §3, §4 into PET's own EngineView (`materials/engine-buffers.ts`); Hammer's views keep theirs ; the directional and point records are 0x1804a3ce0's descriptions (`lib/lights/scene-light-desc.ts`, unicorn-checked 2026-12-18) through `gpuRecord` |
| `particle-render/spritecard-material.ts` | binds PET's images; waits for the map before the first draw |

Simplifications, each marked in the code:
- Binning: one tile, one depth slice, every record in both (`map-lights/light-binning.ts`, as the map views; LIGHTS.md
  §1: the kernels only clear bits of records a cluster cannot reach, so the sum is the same). [D 2026-12-23; the
  preview had kept only the first 32 lights.]
- [D] The barn light's m0 is 0x1804a3ce0 type 2's own box (±262144 across, 524288 deep; `scene-light-desc.ts`
  `sunDesc`, bit-exact in unicorn). [was [I]]
- [D] 2026-12-16 record +0x1b8 = 1. A directional light reaches 0x1801a1460 through 0x18019f300 (from
  CDirectionalLightObjectDescGPU vf 0x30 0x1801c2000, or CLightBinnerGPU::GatherHammerLights' lambda 0x1801ca540 →
  0x1801a2e00 for lights with +0x1b0 & 0xa0), which passes its fade as record +0x1b8. The fade is 1 unless view vf 0xc8
  bit 7 is clear, the light's +0x1b0 & 0xa0 is 0 and its +0x70 < FLT_MAX. In that case the light is dropped when +0x70 <
  record +0x14, else the fade is 0x18004c330(+0x14, +0x70, +0x6c, 0, 1). toolscenenodes 0x180231f60 sets +0x6c / +0x70
  from fademindist / fademaxdist (−250 / 1250 in every toolscene_*.vmap except headlight). But the same lights carry
  +0x1b0 bit 0x20 (desc +0xd0, copied by 0x1800cc420): 0x180233d70 sets it when the bake description's directlight
  (0x180233630: the key, 2 by default, forced to 2 only when gameinfo WorldRenderer/DirectLightBaking < 1, absent in
  CS2 → 1) is 1, and every toolscene sun has directlight 1. A rig sun (pet 0x18040f7f0 → scenesystem vf 0x130) has no
  +0x6c / +0x70 write after the base init's FLT_MAX (CSceneSystem vf 0x328 0x1800d79a0). So the fade is 1 for both.
  +0x1c0 = light attribute 0x89af0fd4, 1 when absent (toolscene lights do not carry it); +0x1c4 = 0: the record's init
  0x18019de90 zeroes it and the gather 0x18019fe30 writes it only in its fog block (light attribute 0x1776771, which the
  toolscene light path 0x180235450 -> 0x1800cff50 never sets), so 0x79a0.w = 0.

## 6. Tone mapping [D]

The sprites blend in a linear HDR target (their output is linear, unclamped); post_process.vfx then maps it to
the display. materialsystem2.dll 20261124 (Ghidra `/materialsystem2_20261124.dll`, imported this pass) and the
post_process pixel program (thumbsrv `/shader?name=post_process`, D_COLORBUFFER_TONEMAPSPACE 0):

- **Which state applies [D 2026-12-25, corrects the port's earlier reading]: the default one, in every tool scene.** The background map's
  post_processing_volume does nothing there:
  - toolscenenodes 20261124, which loads the map, has no helper for the entity (no CPostProcessingVolumeHelper in its RTTI, no string
    `post_processing_volume` or `minexposure`), and no code in it reads its g_pPostProcessingSystem slot 0x180e39710. Only
    hammer.dll has the helper, for map views (BUILD_TONEMAP_MISC.md §2.8).
  - A tool scene's own state (CToolScene +0x638, attribute 0xdeff7e36) gets a resource from one place: the rig's
    `m_PostProcessing.m_hPostProcessing` (rig +0x78), when it is loaded: pet 0x1803fce54 → 0x1803f6810, assetpreview 0x1806df794 →
    0x1806c5300, modeldoc_editor 0x180b58041 → 0x180b54420, hammer's tool scenes 0x181460561 → 0x18145c970; each has that one caller.
  - No rig in the shipped `toolscenelightrigs.vdata` files (csgo and core) has `m_PostProcessing`. So the state is materialsystem2's default
    (0x180058620): the linear curve of LIGHTS.md §6, no bloom, no colour correction.
  - The cached thumbnails agree: the 57 background shows as 129 through that curve and would be 122 through the volume's.
- **The vpost the volume names** (not applied; kept for the curve's description): `postprocessing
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
  With the vpost's params, scene 1.0 → 0.559, 2.9 → 0.860, 16/2.8 = 5.71 → 1.
  - VRF (`ScenePostProcessVolume.cs` TonemapSettings) uploads the white point as `WhitePoint · 2.8`; the binary
    uploads `2^WhitePoint`. The port follows the binary.
- **PV._m0, g_flToneMapScalarLinear** (pet.dll 0x1803e1d40, the tool scene's tonemap): CToolScene +0x10c8 is the
  mode of the "Tonemapping" popup (0x180401810: None / Auto / Override; the ctor 0x1803ef9a0 sets 0 = None,
  +0x10cc = 1.0). None sets CTonemapSystem (scenesystem vtable 0x1805f9d08) vf 0x28 with vf 0x30's value, which
  is a constant 1.0 (0x18018d230). Override uses +0x10cc (slider −3..6 in stops, 0x1803e1780 = log2). Auto
  returns the system's scalar (vf 8 = +0x10), clamped to CS2's own 1..1: the rig hands it unset limits (0x1803fcded: −1, −1, 1, −1,
  −1, 100) unless its m_Exposure is enabled, which no shipped rig's is. **Scalar 1** in every mode at
  defaults. [D 2026-12-23] The mode is never saved: +0x10c8 / +0x10cc are written by
  the ctor and by 0x1803f6940 / 0x1803f6950 only, whose only callers (through 0x1803e4220 / 0x1803e4230) are the popup's slots
  0x180403170 / 0x1804031d0.

Browser: `web/src/features/toolscene-post/` (`tonemap.ts` = 0x18005ad60 and the program's curve;
`components/ToolScenePost.tsx` renders PET's scene into an RGBA16F target, 4× MSAA, and draws the curve to the
canvas). The spritecard material no longer encodes its output.
- What sits behind and around the sprites (the sky, the grid and ground plane in the curve, the axes after it) is
  §9.
- D_COLORBUFFER_TONEMAPSPACE is **2** by default (client.dll FUN_1811ec180 ~0x1811ed6f9..0x1811ed80c:
  `r_csgo_no_shader_resolve` 0 → 1 + `r_csgo_msaa_resolve_apply_exposure_scale` 1). The MSAA resolve writes the
  exposed colour as c / (1 + max c), and post_process decodes c / (1 − max c) without the exposure multiply; its blur
  term B · n.z has none either, its screen term has (both read from the program of space 2, 2026-12-24). Per pixel the encode
  is the identity, so the browser multiplies its plain linear target by the exposure. The bloom bright pass (§10) averages
  before decoding, and the port exposes and encodes each texel first to match.

## 7. Light rigs and the headlight [D]

`toolscenelightrigs.vdata` (`game/csgo/`, not `tools/`; CToolSceneLightRig, KV3): PET lists the DEFAULT-type rigs, in file order
(the THUMBNAIL / MATERIAL_THUMBNAIL ones are the asset thumbnails'). CLightingControlRig (ctor 0x1803fb8c0) starts
at index 0 (+0x1904 = 0) = "Dark". The rest: "Dark + Headlight", "Light" / "+ Headlight"
(`toolscene_default_light.vmap`), "Nuke Basic" / "+ Headlight", "Nuke Basic Mono" / "+ Headlight", "Dust2 Basic" /
"+ Headlight", "Dust2 Environment". Every one of these maps points its post_processing_volume at the same
`toolsscene_default.vpost`, which no tool scene reads (§6).

- Applying a rig (0x1803fc880): each m_Suns entry (0x54 bytes) goes through 0x1803fcf30 (position = m_vPosition,
  plus the scene centre with m_bRelativePositioning; direction = m_vDirection, or m_vLookAt − position when it is
  zero; normalised) and 0x1803fc1f0, which parents the light to the camera node (CToolScene +0x58, via the rig's
  +0x30) when m_bParentToCamera. The light gets colour = linear(m_Color byte / 255, 0x18056df60) × m_flBrightness
  and type 2 = directional (0x18040fe90: +0xb8 = 1 + 1). 0x18040f7f0 hands it to the scene system as a light whose
  directional colour is that colour as is (point and spot lights scale it by 100 × radius).
- The sun element's defaults (vector growth 0x18040a9e0): position, direction, look-at 0; colour 255 255 255 255;
  axis scale 1; radius 10000; brightness 1; light source radius 0; distance 1.5; relative positioning and
  parent-to-camera false; cascade distances 0; **m_bCastShadows false**. Field names and offsets come from the
  parsers 0x18040aff0 / 0x18040c6b0.
- The headlight (`m_vDirection -1 0 0`, `m_Color 245 250 255`, `m_flBrightness 0.75`, `m_flRadius 500`,
  `m_bParentToCamera`) is therefore an unshadowed directional light: not the CSM sun (the map's key keeps that,
  §3) but one more barn light. It adds linear(245, 250, 255) × 0.75 = (0.685, 0.718, 0.75) to the sprite light sum.
  - [D] (2026-12-23; was [I] "read as towards the light") m_vDirection points at the light. The light is made with no
    direction (desc +0xa4 = 0). CToolSceneLight (vtable 0x1806a0058) vf 0x68 0x18040fd70 runs on every move of the node
    (0x1803e6fc0) and writes the first column of its world matrix to object +0x184 = desc +0xa4, which scenesystem
    0x1804a3ce0 takes as the direction towards the light (the light_environments of §2 store their negated forward
    there). The node's matrix: angles of the normalised m_vDirection (0x1800a97f0), quaternion (0x1800aa510), matrix
    (0x1800ab140). Its parent, rig +0x50, is an identity node under rig +0x30 = the camera node (0x1803fd490,
    called by 0x1803fc5a0), set to AngleMatrix of the view's angles (0x1803e56b0), x forward. So (−1, 0, 0) lights from the camera.
    A sun without m_bParentToCamera hangs under rig +0x48, below the rig's root +0x38 (made unturned at the scene
    centre; 0x1803fc650 turns the root by the pair at +0x138 of 0x180322c60's object x 0.01 rad, added to +0x18fc /
    +0x1900: not ported, no DEFAULT rig has such a sun). Checked against the game's file: every m_Suns entry sets m_vDirection, none m_vLookAt.
    The sprite sum adds a directional barn light's colour whatever its direction.
- m_Background, m_Grid and m_Exposure: stored, not read (§9).

Browser: `toolscene-lighting/light-rigs.ts` (the rig table, `rigSunLight`), `background-map.ts` (`applyPetRig`,
one map per rig, `followPetCamera` re-aims camera-parented suns each frame), `components/PetRigLights.tsx`, and
the rig list in the preview toolbar (PET's pLightRigButton; its menu look is not ported). `scripts/sync-game.mjs`
copies every rig map.

**What of the map draws** [D 2026-12-25, toolscenenodes 20261124]. The map node (factory vf 0x58, 0x1800602a0) loads the whole document (0x18005f130)
and 0x18005ef80 adds its scene worlds (AllViews, AllViewsDirectLight, AllViewsIndirectLight, the view's own) to the tool scene. So the map's meshes and
models are objects of the scene. The DLL's own copy of Hammer's settings has "only game objects" on (0x180060270 sets +0x2d). So:
- faces of tools materials are hidden (0x180294750). This hides the post processing volume's cube, which is the only mesh of every other rig's map;
- a helper with vf46 is hidden (0x1802ec8d0). For a model helper that is its byte +0xb0: `editormodel`, or a block with `editorobject`. So the player start,
  the icons and the probe box do not show, and a prop_static does (0x1801f0e90).
- The 3D skybox is drawn when the rig sets m_bRender3DSkybox (+0x168) and the map has a skybox_reference. No rig sets it, and the one map with a reference names
  `maps/prefabs/de_dust2/de_dust2_skybox.vmap`, which is not in the install.
- The shipped maps give: Dust2 Environment 111 props (81 cast), 3 meshes, 2 static overlays; every other rig nothing.

Browser: `features/toolscene-map` (`rig-map.ts` what shows, `rig-map-content.ts` the load, `rig-map-objects.ts` the objects), mounted by PET's preview, the asset
browser's particle preview and ModelDoc's window. The map is lit by the rig and casts into its cascades. Cost: PERFORMANCE.md "Shadows of the tool scenes".
A mesh's vertex paint (VertexPaintTintColor, VertexPaintBlendParams) goes to its programs here and in the map views since 2026-12-25 (`tools-vis/mesh-streams.ts`); before,
the blend materials showed their first layer everywhere.
**m_bParticlesTraceAgainstMap** [D 2026-12-25] (Dust2 Environment alone sets it): pet 0x1803fda80 reads it (element +0x169 → rig +0x1908), 0x1803fd490 casts the rig's map node
to IToolSceneCustomTrace and hands it to the particle query (0x1803f6800 → 0x1803ec590, +0x20). The query's trace 0x1803eca70 then asks the map only, not the ground plane:
toolscenenodes 0x18005f550, the map's raytrace world, mask 0x70, all hits sorted by distance, those at or past the ray's length dropped. A miss answers the normal
VectorNormalize(start - end) (0x1800a7480). The asset browser's preview has the same code (assetpreview 0x1806e0200, 0x1806eb950).
The list holds every hit, the environment's own twice (0x18073cde0 is called by 0x180735c10 and by 0x18005f550), and the CRT's qsort is not stable: of
two triangles at one distance another may come first. The port sorts the same list the same way (`msvcQsort`); vectors: 80 rays run in the DLL (`trace_all_emu.py`).
Port: `toolscene-map/rig-map-trace.ts`, `rig-map-world.ts`, `particles/pet-trace.ts`. [browser] The plane stands in until the map has loaded.

## 8. PerViewConstantBufferCsgo_t [D]

Written only by client.dll 20261124 (renderingpipeline_csgo.cpp): AddLayersToView 0x1811dd410 calls the writer
0x181202c70 (0x290 bytes) for the main layer (gameinfo.gi maps the "Tools" pipeline to "CSGO").
spritecard reads 0x04 / 0x08 (gradient / cubemap fog on), 0x20 (cluster-position switch), 0x230 (the view origin
subtracted before the barn matrices), 0x24c (the light-cluster pixel scale) and, inside the fog branches, 0x170..0x220.

- Fog is off in PET: the gradient fill 0x18121c7a0 needs view attribute 0x6e0fad7e (or the scene view's fog byte,
  cleared by scenesystem's view ctor 0x18011d1cf), and the cubemap fill 0x18121bca0 needs `r_csgo_enable_cubemap_fog`
  and attribute 0x765c7d3c. Only hammer.dll's fog-entity helpers (0x18011fb7c, 0x18017eb34) set them, and none of
  pet.dll, toolscenenodes.dll or particles.dll does. Every fog member is read inside those branches, so zero is
  exactly PET's result.
- 0x20 = 0 (flag bit 4, main layer).
- 0x230 = the camera origin when HighPrecisionLighting is on (attribute 0xc5cc03cf, 0x18120abdc), and scenesystem
  then builds the barn matrices camera-relative (0x1801b15d6..0x1801b164d). The browser keeps both absolute (0 and
  world matrices): the same sum.
- **0x24c = 1.0**, 2 in the half-size layer of the moment-based passes (`mboit/moment-view.ts`, PARTICLE_RENDER.md §5.3).
- Which layer a sprite draws in [D 2026-12-25]: the draw's gate (particles 0x1802c7534 → 0x1802be8d0) takes the renderer's
  `m_bUseMixedResolutionRendering` (+0x23f2, default false). Without it: the full-size layer. With it: the half-size one up to
  500 units along the view direction, the full-size one beyond (PARTICLE_RENDER.md §5.3, which corrects the earlier note here:
  the slices are no layers of their own).

## 9. Sky, ground and axes [D]

Render order (pet 0x1803f3b00 → 0x1803f2010): the "tools" render pipeline (SceneUtils vf 0xd0 with
murmur2("tools") 0x785be7a7, falling back to "forward") into scratchColor, with its post passes; an "UnlitPostPass"
layer (only objects with flag 0x20000); wireframe and debug overlays; "BackBufferBlit" to the output.

- **Sky, always on.** The widget (0x1803e3490) sets scene attribute 0x987b4595 = murmur2("rendersky") from widget
  +0x296a, which the ctor 0x1803dfd40 and init 0x1803e17c0 set to 1; nothing else writes it (only the inset view
  turns it off) [corrected 2026-12-19: the popup's Show Skybox 0x1803e4120 writes +0x296a too, and the tick
  0x1803e361e sets the attribute from it every frame; `particles/pet-scene-settings.ts`]. toolscenenodes' CSkyboxHelper reads env_sky (0x1802455d0) and builds the sky object (0x180245c60),
  whose tint +0xe8 = tint_color × brightnessscale: 0.22 for "Dark", 1 for "Light", 1.05 / 1 / 1 for Nuke and Dust2.
  sky.vfx's pixel program (`/shader?name=sky`, every combo 0): `max(cube(rotZ(g_flRotation) · dir + (0, 0,
  g_flHorizonOffset)) × 2^g_flBrightnessExposureBias × 2^g_flRenderOnlyExposureBias × g_vTint, 0)`, dir = the view
  ray in the sky's object space (g_matSkyWsToOs). `sky_default_grey.vmat`: a 512² BC6H cube, R = G = B, linear zenith
  0.090, horizon 0.252, nadir 0.138; × 0.22 through the curve it displays 38 at the zenith, 66 at the horizon, 47 at
  the nadir. It covers the clear colour everywhere.
  - ClearColor reaches the pipeline as 60/255 raw (0x1803f66e0 does not linearise; attribute 0x3bd56002), as
    ModelDoc's (0x180b542f0) and the thumbnails' (0x1806c51d0) do, and the pipeline clears with it raw [D 2026-12-24]: Hammer's cached
    thumbnails show a 57 background as 129 (ASSETBROWSER.md). Port `toolscene-post/clear-color.ts`. The sky hides it in PET.
- **The rig's m_Background, m_Grid, m_Exposure** (parse 0x18040b8e0: +0x58 / +0x60 {m_bEnabled, m_Color},
  +0x68 {m_bEnabled, m_flMinEV, m_flMaxEV}, +0x80 m_Sky; class defaults 0x18040f420: Background off, Grid on,
  Exposure off with −2 / +2). The apply (0x1803fc880) stores Background / Grid at rig +0x1910 / +0x190c, but a
  displacement scan of pet.dll finds no reader. So neither changes ClearColor or the grid. m_Exposure, when enabled,
  hands {2^minEV, 2^maxEV, 1, −1, −1, 100} to the scene's tonemap controller (0x1803f6920 → vf 0x20); all of PET's
  rigs leave it off.
- **Ground** (the Controls dock's None / Grid / Plane, ParticlePreviewState_t m_groundType at document +0x1cc,
  default Grid; 0x180058690):
  - Grid = the widget's CToolSceneGrid (ctor 0x1804000f0, draw 0x1803ff5f0, colour 0x1804002d0(grid, 0xffffffff)):
    spacing 20, half-count 5 → 11 lines each way over −100..100, white; each centre line's positive half red /
    green (0xff0000ff / 0xff00ff00). [D] (2026-12-16; was [I]) Red along +X, green along +Y: the first block
    (0x1803ff837) passes (i·spacing − E + offset.x, (int)±E, 0) to the transform 0x1800aba40 (xmm0 = x, xmm1 = y), its
    centre line's 0 → E half in 0xff00ff00; the second (0x1803ffadd) passes ((int)±E, i·spacing − E + offset.y, 0),
    its half in 0xff0000ff. The vertex layout ("position" DXGI 6, "color" DXGI 28 R8G8B8A8_UNORM at +0x14) makes
    0xff0000ff red and 0xff00ff00 green. The last line (i = 2·half) is skipped only when |offset| ≥ 0.1. An ordinary scene object (flags 1 |
    0x840000000000), so tone-mapped; white displays as 254.
  - Plane = CToolRenderableGroundPlane (ctor 0x1803b9430 from the preview ctor 0x1800575fd, draw 0x1803b9a90):
    one 200 × 200 quad at z = 0, uv = pos / 10 + 0.5, `materials/tools/hlmv_ground.vmat` (generic.vfx,
    F_RENDER_BACKFACES; grey with a black cross, so a line every 10 units). Lit and tone-mapped.
- **Control-point axes** = CToolSceneAxis (object ctor 0x1803df420: flag 0x20000, length +0xd0 = 1, set to 12 by PET;
  CToolAxisObjectDesc::DrawArray X red, Y green, Z blue along the control point's transform). The UnlitPostPass
  layer draws them, after the pipeline's post: untonemapped primaries.

Browser: `toolscene-sky/` (`sky.ts`: env_sky, the sky's rotation, the program; `sky-texture.ts`: the cube from
thumbsrv `/texture f32` as a 6-layer RGBA16F array), drawn first into ToolScenePost's HDR target;
`particles/components/PetGrid.tsx`, `PetGroundPlane.tsx`; the axes on three.js layer 1, drawn after post_process.
- The ground plane is drawn by generic.vfx's own forward lit program in PET's view (`PetGroundPlane.tsx`, 2026-12-19), without the
  rig's light probe volume (§9c).
- [D 2026-12-19] The axes' length: FUN_18005c0a0 (from the per-frame FUN_180059880) creates one CToolSceneAxis node
  (ctor 0x1803df4d0, length +0xa8 = 1) per listed point the simulation uses (collection vf 0xe8 = particles 0x180036330,
  the +0x148 used-CP mask) whose usage is 0, 2, 4 or 9, then SetLength 0x1803df8e0(12.0, keep-rotation 0); FUN_1803df750
  copies +0xa8 to the object's +0xd0. Placed every frame at the simulation's point and frame, scale 1. Browser:
  `particles/cp-axes.ts`, `components/PetCpAxes.tsx`.
- **The UnlitPostPass tests against the scene's depth** [D 2026-12-23]. The axes draw with built-in material slot 3 =
  `materials/dev/debug_wireframe.vmat` (SceneSystem_002 vf 0x1a0 → CSceneSystem +0x1c40 = 0x180921760, table
  0x1800bf0e0), tools_wireframe static 0: depth test on, write on, LessEqual (no D_NO_ZTEST on this draw). The layer binds
  scratchColor / scratchDepth without a clear (layer +0x50 = 0), and scratchDepth holds the scene's depth: AddLayersToView
  makes its own intermediate_depth_rt only when its multisample type differs from the output's (client
  0x1811dd635..0x1811dd645; with attribute 0x525283e5 also when the sizes differ, 0x1811dd5a5). That type is attribute
  0x4cf0d039, else the output's own (0x18120abe9..0x18120ac19); only engine2 (0x18024080d, the game view) sets the
  attribute, and nothing in pet sets 0x525283e5. PET makes both scratch targets with one type (0x1803f3b00: its MSAA
  setting when the pipeline's vf 0x30 takes it, else none), so MSAA does not change this. modeldoc_editor has the same
  code (its ToolScene strings at 0x181258c00..0x181258de8). Port: `tool-scene-pipeline.ts` copies the scene's depth into
  the canvas before the layer draws. [browser: the scene's four depth samples are resolved to one per pixel]
- [D 2026-12-19] "Groundplane is Water" has no look: it sets the convar pet_preview_underwater, read only by
  CParticleSystemQuery_ToolScene's water query (vf 0x260 0x1803ebcd0) and trace (0x1803eca70); the plane draws as it
  does without it (PARTICLES.md §6).
- [D] Built-in material #3 (the grid's, also the axes') = `materials/dev/debug_wireframe.vmat` (CSceneSystem +0x1c40 slot 3,
  table 0x1800bf0e0; 2026-12-16); its 0 / 1 vertex colours decode the same either way.

## 9b. Which pipeline a tool view runs [D 2026-12-23]

Every view asks g_pSceneSystem vf 0xd0 for a pipeline by name hash: 0x785be7a7 "tools", and the tool scenes take
0x1afdd6d2 "forward" only when that returns null (pet 0x1803f2ddd / 0x1803f2e0a, assetpreview 0x1806c199e, modeldoc_editor
0x180b50ace, hammer's own tool scene 0x18145a04e; the map views 0x1801746f3). game/csgo/gameinfo.gi has
`RenderPipelineAliases { "Tools" "CSGO" }` (core's maps it to "Forward"), so all of them run client.dll's
CRenderingPipelineCsgo. A note taken from scenesystem's 0x1800babc0 (Forward) does not describe a tool view.

## 10. Bloom [D]

client.dll 20261124's CS2 pipeline (CRenderingPipelineCsgo; PET asks for "Tools", pet 0x1803f2dc0, which
gameinfo.gi aliases to "CSGO") runs it; neither scenesystem nor materialsystem2 does. Attribute and combo names are
MurmurHash2 hashes (seed 0x31415926). The path PET takes with default convars (compute bloom off): bright pass →
Gaussian pyramid → post_process D_BLOOM 1, D_BLOOM_MODE 0.

- **Constants** (FUN_1811ec180, 0x1811ed982..0x1811edad2): m = max(add, screen, blur) (0x1801b9730 is max). When
  m ≥ 1e-5 and the view qualifies: g_vNormalizedBloomStrengths = (add, screen, blur) / m,
  g_vUnNormalizedBloomStrengths = (add, screen, blur); otherwise (1, 0, 0) and (1, 0, 0). g_flBloomScale = m.
  Blur weights are normalised by their sum (enum ADD 0, SCREEN 1, BLUR 2: materialsystem2 0x180130430..470).
  Toolscene: scale 0.0368, normalised (0, 1, 0), unnormalised (0, 0.0368, 0). The screen strength sets the bloom's
  amplitude in the bright pass; post_process gets the share, 1.
- **Bright pass** (FUN_181205b60, downsample_bloomthreshold, "QuarterRes" = view >> 2). [D 2026-12-24] The 13-tap program
  (D_THRESHOLD_ALL_SAMPLES 0x506086cf and D_DOWNSAMPLE_JIMENEZ 0x927fca04, both 1; was: four bilinear taps, one threshold): each tap
  is a bilinear read on a texel corner of the resolved colour, decoded c / (1 − max c) and × saturate(g_flToneMapScalarLinear ·
  dot(c, (.3, .59, .11)) / W − T / W) by itself; the four taps at ±1 weigh 1/2 together, the four boxes of the taps at −2, 0, 2 1/8
  each; then × g_flBloomScale, + g_tQuarterResEffectsColor. g_vThresholdParams = (−T/W, 1/W, skybox), W ≥ 1e-4.
  The two combos are the convars r_csgo_bloom_threshold_all_samples and r_csgo_bloom_threshold_downsample_jimenez (0x180121a20,
  0x180121ad0: default on), and 0 while the pipeline's +0x108 is 0. That field is 1 from the constructor (0x1811cf726), then
  VMaterialSystem2_001 vf 0xf8 (0x1812002d0 → materialsystem2 0x18003bb40): the video setting `setting.shaderquality`, clamped to 0..1,
  1 without one. The browser takes 1. The luminance takes the scalar though the resolve has exposed the colour already: the
  program of tone-map space 2 with a threshold per sample is the one of space 1.
  m_flSkyboxBloomStrength and m_flBloomStartValue are read by no program on this path.
- **Pyramid** (CGaussianBloomBlurRenderer vtable 0x181d2afb0; down FUN_1811fb1f0, up FUN_181200c50): the 4x flag
  (+0x90) is 1, so 4 levels: L0 = quarter res, L1..L3 each a 2×2 bilinear downsample of the previous. Every level is
  blurred horizontally then vertically: offsets (−2.196197, −0.430063, 1, 2.196197) px, weights (0.121597, 0.529213,
  0.227595, 0.121597), clamped to the last texel centre.
  Every read of these programs has the sampler AddressU / V BORDER with the border colour 0 [D 2026-12-24], and the clamps are at the
  right and the bottom only, so the blur and the tent take in black from beyond the left and the top edge (was: clamped to the edge).
  The port keeps all levels top row first, so the rows a height that is no multiple of 4 leaves over are the bottom ones, as there.
- **Upsample**: L2' = tent(L3) · w4t4 + L2 · w3t3; L1' = tent(L2') + L1 · w2t2 (3×3 tent, `r_bloom_tent_filter_radius`
  3.1 px); "BloomBuffer" (quarter res) = 0.25 · box4(L1' at ±1 px) + L0 · (w0t0 + w1t1). Tints at
  0x1812014ae..0x181201752. The middle steps add the current level through a dual-source blend; the port sums in
  the shader.
- **post_process**: B = g_tBloom at min(uv, clamp) (g_vBloomUvScaleClamp, 0x181214b82). Blur term
  c·(1 − u.z) + B·n.z·e; additive c + B·n.x; then the curve and the sRGB encode; screen term
  s = saturate(B·e / (B·e + 0.187) · 1.035) · n.y, blended in display space: t + s − t·s.
- **PET runs it**: its only switch is view attribute 0x7202b8dc = (CToolScene +0xa70 == 0), and the ctor
  (0x1803efe01) writes 1 there with no other writer in pet.dll. It hands the chain its own blended vpost (attribute
  0xdeff7e36 = CToolScene +0x7a8). That vpost is the default state (§6), whose strengths are all 0: the scene's bright pass is scaled by 0
  and only the effects-bloom particles' buffer is added, additively at 1.
- VRF sets g_flBloomScale = the additive strength only, so it shows no bloom for this vpost; the binary uses the max.

Browser: `toolscene-post/bloom.ts` (constants, the five programs' maths), `bloom-chain.ts` (render targets and
passes, RGBA16F), and post_process's terms in `tonemap.ts`. Checked numerically: an HDR 10 square gives
quarter res 0.368 (with the vpost's strengths, as a map view has them) = 10 · saturate((10 − 1.974)/2.364) · 0.0368.
- View +0x1b8 is g_nToolsVisMode [D 2026-12-23] (client 0x1811ec180): outside {0, 2, 3, 4}, or with r_csgo_postprocess_enable
  off, no exposure and no colour correction apply and the strengths fall back to additive 1; g_flBloomScale, set by the
  threshold pass, stays the maximum strength (`bloom.ts bloomConstants`, `tool-scene-pipeline.ts setMode`).
- g_tQuarterResEffectsColor [D 2026-12-24] is the target "QuarterResEffectsColor" (client 0x1811d47d0): the layers EffectsOpaque and
  EffectsBloom draw the objects with flag 0x200 into it, the renderers with m_bOnlyRenderInEffectsBloomPass (323 shipped
  effects; `toolscene-post/effects-pass.ts`, PARTICLE_RENDER.md §22). Without the layers it is the device's default texture 1, black.

## 9c. The baked light: which draws read it [D 2026-12-25]

Every background map of the rigs holds one env_combined_light_probe_volume with a baked volume and cubemap; the records are
THUMBNAIL_LIGHTING.md §2 and §4. What a draw reads follows from its dynamic combos:

| draw | D_BAKED_LIGHTING_FROM_PROBE | why |
|---|---|---|
| preview model | 1 | scenesystem 0x180079ec0 sets it from primitive bit 6 = object flag bit 41 (0x180078170), which 0x1800d40f0 sets for a material with NeedsLightProbe. That callback runs from vf 0x3f8 (0x1800d4be0), called by every scene object maker (0x1800d5aa0, 0x1800d5b60, 0x1800d5f40, 0x180062970, meshsystem 0x180028210) |
| particle models (C_OP_RenderModels and its kin) | 1 | the same maker: particles 0x1802e2b20 → scenesystem 0x18017c190 → meshsystem vf 0xa0 |
| sprites, trails, ropes | 1 while m_flDiffuseAmount > 0 | 0x1802bfcb0 calls scenesystem vf 0x388 (0x1800fe760) with 1 when the particle manager's byte 0x18065b041 is set: gameinfo SceneSystem/PerObjectLightingSetup, 1 in csgo (read at 0x1800b1477). spritecard's vertex program then adds the volume's light in place of the sky rows |
| cables, blobs, GPU implicit | 1 | vf 0x388 with 1 at 0x1800c4422, 0x1802dc4cf (blobs) and 0x1802dde0a (implicit) |
| projected decals | 1 | [D 2026-12-25] client 0x180b1e660 has the mesh system make the object (MeshSystem001 vf 0x80, meshsystem 0x180011140): it calls vf 0x3f8 and also sets bit 41 itself for a material with NeedsLightProbe (0x9885dce5), which csgo_projected_decals always declares; the descriptor 0x180077340 turns primitive bit 6 into the combo. csgo_decalmodulate declares none: 0, and it is unlit |
| points, lights as points | 0 | 0x1802beb80 has no vf 0x388 call |
| ground plane | 0 | CVertexListSceneObject draws itself (0x1803cdee0 → 0x1803d0950) with its own attributes only; GeneratePrimitives 0x1803cc7c0 is a stub, so 0x180079ec0 never runs, and nothing in pet.dll names the combo (0x64d12e5f). Its indirect light is the sky rows; that program has no environment map |

D_SPECULAR_CUBE_MAP_STATIC is 0 for all: object bit 40 needs a lighting origin, and the tools' models have none (pet 0x1803dde40). The decals' maker
sets it for an `environmentmapped` material that is not `environmentmappeddynamic`; csgo_projected_decals declares both together.

Browser: `toolscene-lighting/rig-lighting.ts` (a scene's lighting: its engine buffers, a view with the volume and one without),
`probe-light.ts` (the records and their bits, shared with the thumbnails), `probe-textures.ts` (a rig change swaps what two kept
texture objects hold, so no material is made again). The volume's and the envmap's words in g_CullBits follow the barn lights'
and are written after each refill. A map view's particles read the map's
volumes (LIGHTS.md §15.3).
[browser] A program that would need more than 16 samplers with the volume draws without it (`tool-material.ts`).

## 9d. The sun's shadows [D 2026-12-25]

The Particle Editor's, ModelDoc's and the asset browser's particle preview draw the cascades of their rig map's light_environment, as a map view does (LIGHTS.md §8).

- **The light**: the toolscene light reaches scenesystem vf 0x130 (0x1800cff50) with castshadows; the view picks its cascade light at 0x1801a5c00. Every rig's
  map has one with castshadows 1, directlight 1, cascadecrossfade .1, cascadedistancefade .05 and no other cascade key: three cascades of 2048 texels at most.
- **How far**: no tool scene sets the attribute 0x7b2a64e1, so they end at min(the view's far plane, 1000) (scenesystem 0x180496ef0). The client's cascades for the
  particles' own shadows read it with the default 1000 too (0x18173c811).
- **Orthographic views** (ModelDoc): 0x1804a8450 takes the axes as they are when the frustum's fov is -1, without the tangent, the distance and the aspect; the
  window +0x170 has the extents. Port: `lib/lights/csm.ts sliceCorners`, `csm-pass.ts viewFrustum`.
- **Draw Shadows changes none of it** (ModelDoc +0x31; apply 0x180245d00 → 0x180b49f40 → the scene's float "shadows" 0x1c79b032, 0x180b54360). It has two readers:
  0x180b50ab0 (pet 0x1803f2dc0) sets the view attribute drawshadows 0x958fd22c, which only the reflection view builder reads (scenesystem 0x1800ec0a5,
  0x1800ecbf0); CToolSceneLight 0x180b6de40 → 0x180b6e0a0 (pet 0x18040fd40) lets a rig's own light cast when its m_bCastShadows is set too, and no shipped rig sets that.
  The attribute 0x912d8f6e of 0x180b49eb0 is another setting's (popup slot 0x180b61970).

What casts. A shadow view takes the objects with the flag bits 38 and 39 (0x1801aed30), then the draws their materials let in (LIGHTS.md §8):

| object | in the cascades | why |
|---|---|---|
| preview model | yes | the node's +0x104 is 1 (pet 0x1803db870, modeldoc 0x180b41ea0): into every light |
| ground plane | yes | meshsystem 0x180012150 gives it bits 38 and 39; it draws itself (0x1803cdee0 → 0x1803d0950, modeldoc 0x180b37640) with the material's program for the layer's mode (materialsystem2 0x18000b8d0), here generic.vfx's Depth. In wireframe and in an orthographic view it is lines |
| C_OP_RenderModels, C_OP_RenderSimpleModelCollection | unless m_bDisableShadows | 0x1802e5c23: 0xc100000001 or 0x100000001; 0x1802e8e40: 0x4100000001 or 0x100000001 (bit 39 from the material). Models that draw in the particles' pass are not opaque any more (0x1802dfa10) |
| C_OP_RenderAsModels | yes | 0x1802dba22, always 0xc100000001 |
| cables | unless translucent, donotcastshadows or m_bOnlyRenderInEffectsBloomPass | 0x1800c2fb0: flag 2 (opaque), 0x100 (no shadow); r_particle_cables_cast_shadows (0x18065b5c0) is 1. The effect's object gets the bits from its renderers (0x18001d250), and the layer asks each again (0x180042060). One for the effects' bloom only (0x80) needs a layer with the attribute 0xbd6d9741, and scenesystem, which makes the shadow layers, never sets it |
| sprites, trails | no | never opaque (0x1802c9e70, 0x1802c23e0) |
| ropes with m_bDrawAsOpaque, blobs, GPU implicit | no | opaque (0x1802d7b60), but their shaders have no Depth mode |

What takes them: every lit program: the models', generic.vfx's for the ground (its pixel program compares with the cascades and takes the smaller of that and the particles' buffer), cables.vfx's,
and the lit sprites', in their vertex program.

Browser: `features/toolscene-shadows` (`caster-rules.ts` the table, `scene-shadows.ts` a view's cascades), `rig-sun.ts`, `RigLighting.atlas`. A view fits and draws them
only when its camera, the sun or a caster changed (PERFORMANCE.md "Shadows of the tool scenes"). ModelDoc's attachment camera inset has cascades of its own.
- [browser] The depth texture is only as large as the cascades. A view in which nothing casts has none, which looks the same.
- [browser] The size cull takes a particle model's stored bounds, also when it plays a sequence. The ground's is its quad, as there: its object's
  box is that of its vertices (0x1803cdf20 → 0x1803d11d0).
- A model in the particles' pass casts nothing, whatever m_bOnlyRenderIn... it has [D 2026-12-25]. C_OP_RenderModels gives the scene objects of its models no flags at all in
  the pass (0x1802e5c3c, `+0x69`). The renderer's own draw (0x1802e6630) wants 0x100000002 in the layer's flags +0x480. The depth layers of a shadow view
  are made at 0x18018a5ab..0x18018a87d: "Opaque" (1, not alpha-tested), "NeedsDynamic", "AlphaTest" (1) and, when the view asks for it, "Translucent" (2), all with 0x8000000000. So
  only "Translucent" has a bit of it, and a renderer that is not translucent does not get in there (0x180042060). The attribute 0x54f1c17f is set by the client alone (0x180e582b6).
- The Dust2 Environment rig's map (§7) casts too: its props without `disableshadows`, and its meshes.
- **In every view mode** [D 2026-12-25]. Whether a view has shadows is its byte +0x5736 (read by vf 0x178, copied by the light binner at 0x1801a81dd). The constructor sets it to 1
  (0x18011d2fb) and only vf 0x180 writes it. No tool scene calls that on its view (pet 0x1803e3d50, 0x1803e3e81, 0x1803e62d5, 0x18040000d and modeldoc's twins are other
  classes' slots). So the cascades are made in the unlit modes too, and the port does the same. Hammer's map views do call it (LIGHTS.md §5, Draw Shadows).
- The asset browser's particle preview is the same tool scene (assetpreview's scene view 0x1806c1980 is pet's 0x1803f2dc0, instruction by instruction: I_CLOSED_G31_SHADOWS.md), so it has the cascades and the particles' own
  shadows too. It has no ground and no preview model: only the effect's models and cables cast, and only the effect takes the shadow.
- Map views: a particle effect's models and cables cast into the sun's and the barn lights' shadow views by the same filter (LIGHTS.md §8,
  `map-lights/moving-shadows.ts`).

## 9e. The shadows of an effect's lights [D 2026-12-25]

The Particle Editor, ModelDoc and the asset preview have one particle query, `CParticleSystemQuery_ToolScene` (vtables pet 0x18069d540, modeldoc_editor 0x181259fa8,
assetpreview 0x180c20b00). Its light calls are the same code in the three: vf 0x110 (pet 0x1803ed130, modeldoc 0x180b66320, assetpreview 0x1806ec010) goes to ToolService vf 0x358,
vf 0x120 (0x1803ecff0, 0x180b661e0, 0x1806ebed0) to vf 0x368, the client functions Hammer's query calls too (LIGHTS.md §16). So the light objects, the six pieces of a point light with
m_bCastShadows, their resolution, rects and time slices, and the object filter (mode 0: without the only-baked casters) are a map view's. An FX light never casts. Of the shipped systems one light casts there:
`ui/hud/ui_mvp_model_lighting` (3 particles at most); `critters/chicken/chicken_tased_electricity` sets the flag on an FX light.

Browser: `features/toolscene-shadows/light-shadows.ts`, with `map-lights/barn-shadows.ts` and `effect-lights.ts`. ModelDoc's preview plays no particles in the port.
- [browser] The view's atlas is the cascades' 4096 x 4096 until a light casts, then gameinfo's 6144 x 6144 with an atlas manager that gives the cascades their rects too. It stays so until the view closes.
- [browser] A rect is drawn again in its time slice only when a caster or the light changed since.
- [browser] A view holds 136 light records, not 315 (LIGHTS.md §1). A view with a casting light sorts and cuts as scenesystem does; without one the lights past 136 are left out in the order of the renderers.

## 11. Open [O]

- Tooling: `thumbsrv --shader-src --combo` of a build before 2026-12-24 numbers its files by program, not by combo, and can write the
  wrong one (dynamic combos share programs); `/shader` finds the combo's own.
