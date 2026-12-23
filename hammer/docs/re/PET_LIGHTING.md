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
  - [D] `skycolor` (+0xa0) and `skyambientbounce` (+0xb8) are read by 0x1802217b0 through 0x180309540, which
    calls tier0 V_StringToColor (IAT 0x1809c5740) as (str, &out, &ok, NULL, flags 0, ctx). V_StringToColor
    (0x180167560, same bytes in 20261112 / 20261124): length 6 / 8 without white space = strtoull base 16
    (0x1802c2cc8; partial reads count, e.g. `ff80zz` = 0x00ff80); otherwise up to four strtol base 10
    (0x1802c2c14): **three numbers give alpha 255**, a fourth sets it; fewer than 3, a value outside 0..255,
    an unread token (`1 2 3 `) or text after the fourth is an error = (0, 0, 0, 255). Port:
    `lib/tier0/string-to-color.ts` (42 vectors from the export under unicorn), used by `scene-light.ts` and
    `lib/vmap/entity-color.ts` (which took 4 of 5 numbers and rejected partial hex). Cost: 20 000 parses
    6.1 ms median / 6.7 p95 (old 5.6 / 7.4), 25 runs. [O] a missing key leaves +0xa0 / +0xb8 at the sky
    component's constructor value, not read (the port keeps (0, 0, 0, 255)).
  - It also writes 0x7506b3e2 and 0x871db7be (not read by the light sum).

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
| `background-map.ts` | §1: `/game/maps/editor/toolscene_default.vmap` (copied by `scripts/sync-game.mjs`), lib/dmx + lib/vmap |
| `scene-light.ts` | §2 |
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
  exposed colour as c / (1 + max c), and post_process decodes c / (1 − max c) without the exposure multiply. Per
  pixel that is the identity, so the browser's plain linear target × exposure gives the same sum as space 0. The
  bloom bright pass (§10) averages before decoding, and the port encodes each texel first to match.

## 7. Light rigs and the headlight [D]

`toolscenelightrigs.vdata` (`game/csgo/`, not `tools/`; CToolSceneLightRig, KV3): PET lists the DEFAULT-type rigs, in file order
(the THUMBNAIL / MATERIAL_THUMBNAIL ones are the asset thumbnails'). CLightingControlRig (ctor 0x1803fb8c0) starts
at index 0 (+0x1904 = 0) = "Dark". The rest: "Dark + Headlight", "Light" / "+ Headlight"
(`toolscene_default_light.vmap`), "Nuke Basic" / "+ Headlight", "Nuke Basic Mono" / "+ Headlight", "Dust2 Basic" /
"+ Headlight", "Dust2 Environment". Every one of these maps points its post_processing_volume at the same
`toolsscene_default.vpost` (exposure 1..1, except Dust2 Environment's 0.9..1.1, which only Auto mode reads).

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
    The sprite sum adds a directional barn light's colour whatever its direction; ModelDoc's ground uses it.
- m_Background, m_Grid and m_Exposure: stored, not read (§9).

Browser: `toolscene-lighting/light-rigs.ts` (the rig table, `rigSunLight`), `background-map.ts` (`applyPetRig`,
one map per rig, `followPetCamera` re-aims camera-parented suns each frame), `components/PetRigLights.tsx`, and
the rig list in the preview toolbar (PET's pLightRigButton; its menu look is not ported). `scripts/sync-game.mjs`
copies every rig map. Not drawn: Dust2 Environment's map geometry (props, skybox reference), only its lights.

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
- **0x24c = 1.0** (`r_csgo_mboit_force_mixed_resolution` off; 2 = `r_csgo_mixed_resolution_particles_scale` only
  in the Low Res Particles layer). The browser writes it (`lighting-images.ts`).
- Which layer a sprite draws in [D 2026-12-23]: the draw's gate (particles 0x1802c7534 → 0x1802be8d0) takes the
  renderer's `m_bUseMixedResolutionRendering` (+0x23f2, default false). Without it the renderer is refused only by a
  layer with attribute 0xcb062846 = 1 (Low Res Particles, client 0x1811e8cf0) or 0x2789d38a = 2, so it draws in the main
  layer. With it, it also draws in the slices of the "Mixed Resolution Particles" layers (client 0x1811e8fb0), which run
  in a view with no attributes set (view +0x1cb: r_csgo_mboit 1; r_csgo_mixed_resolution_particles 1): not ported, the
  browser draws such a renderer in the main layer [O].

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
  - ClearColor reaches the pipeline as 60/255 raw (0x1803f66e0 does not linearise; attribute 0x3bd56002). [O]
    Whether the pipeline clears with it raw or decoded. The sky hides it.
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
    0x840000000000), so tone-mapped; white displays as about 197.
  - Plane = CToolRenderableGroundPlane (ctor 0x1803b9430 from the preview ctor 0x1800575fd, draw 0x1803b9a90):
    one 200 × 200 quad at z = 0, uv = pos / 10 + 0.5, `materials/tools/hlmv_ground.vmat` (generic.vfx,
    F_RENDER_BACKFACES; grey with a black cross, so a line every 10 units). Lit and tone-mapped.
- **Control-point axes** = CToolSceneAxis (object ctor 0x1803df420: flag 0x20000, length +0xd0 = 1, set to 12 by PET;
  CToolAxisObjectDesc::DrawArray X red, Y green, Z blue along the control point's transform). The UnlitPostPass
  layer draws them, after the pipeline's post: untonemapped primaries.

Browser: `toolscene-sky/` (`sky.ts`: env_sky, the sky's rotation, the program; `sky-texture.ts`: the cube from
thumbsrv `/texture f32` as a 6-layer RGBA16F array), drawn first into ToolScenePost's HDR target;
`particles/components/PetGrid.tsx`, `PetGroundPlane.tsx`; the axes on three.js layer 1, drawn after post_process.
- The ground plane is drawn by generic.vfx's own forward lit program in PET's view (`PetGroundPlane.tsx`, 2026-12-19).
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
- **Bright pass** (FUN_181205b60, downsample_bloomthreshold, "QuarterRes" = view >> 2): four bilinear taps over each
  4×4 block of the resolved colour, decoded c / (1 − max c), × saturate(dot(c, (.3, .59, .11)) / W − T / W) ×
  g_flBloomScale, + g_tQuarterResEffectsColor. g_vThresholdParams = (−T/W, 1/W, skybox), W ≥ 1e-4.
  m_flSkyboxBloomStrength and m_flBloomStartValue are read by no program on this path.
- **Pyramid** (CGaussianBloomBlurRenderer vtable 0x181d2afb0; down FUN_1811fb1f0, up FUN_181200c50): the 4x flag
  (+0x90) is 1, so 4 levels: L0 = quarter res, L1..L3 each a 2×2 bilinear downsample of the previous. Every level is
  blurred horizontally then vertically: offsets (−2.196197, −0.430063, 1, 2.196197) px, weights (0.121597, 0.529213,
  0.227595, 0.121597), clamped to the last texel centre.
- **Upsample**: L2' = tent(L3) · w4t4 + L2 · w3t3; L1' = tent(L2') + L1 · w2t2 (3×3 tent, `r_bloom_tent_filter_radius`
  3.1 px); "BloomBuffer" (quarter res) = 0.25 · box4(L1' at ±1 px) + L0 · (w0t0 + w1t1). Tints at
  0x1812014ae..0x181201752. The middle steps add the current level through a dual-source blend; the port sums in
  the shader.
- **post_process**: B = g_tBloom at min(uv, clamp) (g_vBloomUvScaleClamp, 0x181214b82). Blur term
  c·(1 − u.z) + B·n.z·e; additive c + B·n.x; then the curve and the sRGB encode; screen term
  s = saturate(B·e / (B·e + 0.187) · 1.035) · n.y, blended in display space: t + s − t·s.
- **PET runs it**: its only switch is view attribute 0x7202b8dc = (CToolScene +0xa70 == 0), and the ctor
  (0x1803efe01) writes 1 there with no other writer in pet.dll. It hands the chain its own blended vpost (attribute
  0xdeff7e36 = CToolScene +0x7a8).
- VRF sets g_flBloomScale = the additive strength only, so it shows no bloom for this vpost; the binary uses the max.

Browser: `toolscene-post/bloom.ts` (constants, the five programs' maths), `bloom-chain.ts` (render targets and
passes, RGBA16F), and post_process's terms in `tonemap.ts`. Checked numerically: an HDR 10 square gives
quarter res 0.368 = 10 · saturate((10 − 1.974)/2.364) · 0.0368.
- [O] The box vs Jimenez 13-tap bright pass depends on renderer +0x108 (not traced); the port uses the box.
- View +0x1b8 is g_nToolsVisMode [D 2026-12-23] (client 0x1811ec180): outside {0, 2, 3, 4}, or with r_csgo_postprocess_enable
  off, no exposure and no colour correction apply and the strengths fall back to additive 1; g_flBloomScale, set by the
  threshold pass, stays the maximum strength (`bloom.ts bloomConstants`, `tool-scene-pipeline.ts setMode`).
- [O] g_tQuarterResEffectsColor is taken as black (PET's wireframe-only effects buffer).

## 11. Open [O]

- Light probe volume / baked cubemap: the sprite light sum does not read them (D_BAKED_LIGHTING_FROM_PROBE not
  in the combo); other materials in PET's preview would.
- 0x7506b3e2, 0x871db7be (§2) and the light object scales (§5).
- The open items of §9 (axes depth test, the ground plane's real lit program) and
  §10 (box vs Jimenez bright pass, PET's view type, the effects buffer).
- Tooling: thumbsrv `/shader` returns the wrong program for some shaders with dynamic combo rules (found on
  gaussian_bloom_blur, where BLUR_PASS 3 + tent came back as the 4x Karis downsample). The programs used here are
  unaffected: spritecard and sky are requested with every dynamic combo 0 (index 0 whatever the rules), and
  post_process came back as asked. The bloom maths came from thumbsrv `--shader-src` dumps.
