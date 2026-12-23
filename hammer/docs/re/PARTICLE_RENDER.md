# The sprite renderer (C_OP_RenderSprites → spritecard)

Phase 2 of the Particle Editor port: how CS2 draws a sprite renderer, read from particles.dll build 20261124
(`tools/re/binaries/particles_20261124.dll`, MD5 9285afc401e4caff07fb0c6d52c4e3f6, Ghidra `/particles_20261124.dll`)
and rendersystemdx11.dll of the same install (`tools/re/binaries/rendersystemdx11_20261124.dll`, Ghidra
`/rendersystemdx11_20261124.dll`). The draw uses CS2's own `spritecard.vfx` programs, translated whole
(`web/src/lib/cs2-shader/`, SHADERS.md); everything below is what the C++ hands those programs. The browser code
is `web/src/features/particle-render/`.

Prior work this builds on (other builds, re-checked here against 20261124): ZE Browser
`web/src/fx/particles/render/{controls,flags,sprites}.js` (particles.dll 63babcbf…), source2-re-tools
`docs/game/spritecard.md` (b10c5654…), source2-compiler `docs/PARTICLE_RENDERING.md` (the shader side, VS0 / PS0
line references). Addresses in this build sit about −0xf0 from ZE's near 0x1802c….

Tags: **read** = from the decompile of this build; **[I]** = inferred, with the reason; **[O]** = open, the port's
stand-in stated.

## 0. Functions

| address | what |
| --- | --- |
| 0x18052f018 | C_OP_RenderSprites vtable; +0x110 render 0x1802c23a0, slot 68 (+0x220) 0x1802c9d90, 69 (+0x228) 0x1802c9f20, 70 (+0x230) 0x1802cb350 |
| 0x1802c4d00 | builds the layer list (+0x2ec0 count, +0x2ec8 pointers) from m_vecTexturesInput |
| 0x1802c0360 | load: material, texture slots, the layer words (§2), a first fill of both buffers |
| 0x1802c9580 | the flag word, every renderer (§3); 0x1802c9400 sets one feature |
| 0x1802c7510 | per draw: allocates SpritecardVertexControls_t (0x120) and SpriteCardPixelControls_t (0x140), sets defaults, fills them, copies the flag word, binds textures |
| 0x1802c31c0 | fills the pixel controls (§4.2) |
| 0x1802c9f20 / 0x1802c5880 | fill the vertex controls (§4.1) |
| 0x1803525e0 / 0x180351620 | TextureGroup_t / TextureControls_t constructors (the defaults) |
| rendersystemdx11 0x18002e9b0 / 0x18002ea80 | IRenderDevice ("RenderDevice003", particles DAT_180655ba0) vfn 0x3c0 / 0x3c8: a texture's sheet rows, the atlas size (§6) |

## 1. Vertex streams

The draw is slot 37 (+0x128) **0x1802ceb40** (slot 34, 0x1802c23a0, only returns layer 0's sheet data through
vfn 0x278). It is instanced: per vertex TEXCOORD0 (float2) from the static 17 × 17 grid `spritecardtessvb`
(0x180305ed0: vertex i·17 + j = (i/8 − 1, j/8 − 1)); the plain quad is index range [0, 6) of
`tes_sprite_index_buffer` = grid 0, 16, 272, 16, 272, 288, i.e. (−1,−1), (−1,1), (1,−1), (−1,1), (1,−1), (1,1).
A tessellated range k = clamp(int(m_flLightingTessellation), 0, 5) is used for lighting mode PER_VERTEX. Per
instance one record a particle, layout `spritecardparticlesfast` (0x1800b0d70, stride 0x4c) because DAT_18065b043
(= gameinfo `Particles/EnableParticleShaderFeatureBranching`, which CS2 sets to 1) is set:

| offset | semantic | value |
| --- | --- | --- |
| 0x00 | TEXCOORD1.x | `R[(col+0x914 seed + col+0x918 + 0xeb + PARTICLE_ID) & 0xfff]` (the random table 0x180598f60) |
| 0x04 / 0x0c | TEXCOORD1.y / .w | attribute 39 / 40 (SHADER_EXTRA_DATA_1 / 2) |
| 0x08 | TEXCOORD1.z | FIXED_RATE time − creation; FIT_LIFETIME that / lifetime (0 for lifetime ≤ 0); MANUAL_FRAMES attribute 38. The animation type is FIXED_RATE when the system's m_nBehaviorVersion < 10 |
| 0x10 / 0x14 | TEXCOORD2.xy | seq0 / seq1 = round(SEQUENCE_NUMBER / SEQUENCE_NUMBER1) through the sheet remap (§6.1) unless m_bSequenceNumbersAreRawSequenceIndices; m_nSequenceOverride (truncated, ≠ −1, with a sheet) replaces both, always remapped |
| 0x18 / 0x1c | TEXCOORD2.zw | never written (stack); the port writes 0 |
| 0x20 | COLOR0 RGBA8 unorm | below |
| 0x24 | POSITION0 | XYZ − (P − eye) · rsqrtps(dz² + (dy² + dx²)) · VisibilityInputs.m_flCameraBias, float32, the bare `rsqrtps` estimate with no Newton step (0x180029591). **[D]** (2026-12-16; was "the port is exact"): `rsqrtps.ts` carries the Zen 4 table measured on the machine (§1.1) |
| 0x30 | TEXCOORD3 | (ROLL · m_flRollScale, YAW (0 for orientation 3/4 without m_bUseYawWithNormalAligned), PITCH, RADIUS · visibility radius · m_flRadiusScale) |
| 0x40 | TEXCOORD4 | NORMAL raw for orientation 3/4, else (1, 1, 1) |

Colour (templates 0x180029060 …, 0x1800a0630 / 0x1800a0720): bytes c = low byte of round-to-even(255·TINT)
(wrapping, no clamp), A = round(255·clamp(ALPHA · attribute[m_nAlpha2Field] · visibility alpha, 0, 1)); the
renderer's m_vecColorScale s pre-processed (MULTIPLY2X / MOD2X 2s; ADD, SUBTRACT, MAX, MIN, REPLACE, AVERAGE 255s;
SCREEN 1 − s) then MULTIPLY c·s, DIVIDE c/s, ADD c + s, SUBTRACT c − s, SCREEN 255 − (255 − c)s, MAX, MIN, REPLACE
s, AVERAGE (c + s)/2, NEGATE 255 − c·s, LUMINANCE c·lum709(raw s); alpha A · m_flAlphaScale; packed round-to-even,
saturating (≥ 32768 reads back as 0). No gamma on the CPU (VC c4.z bit 0x100 tells the program).

The renderer scalars (radius, alpha, roll, colour scale, sequence override) are evaluated once per renderer. The
renderer is skipped when the radius or alpha scale is exactly 0; no particle is culled. Sort: only
PARTICLE_SORTING_NEAREST (and gameinfo DisableSorting off), heap sort on |P − eye|² before the bias, written from the
end (far first); unsorted from the highest index down. **[O]**: the visibility record's active byte (taken
inactive: alpha and radius 1), the scene alpha at render context +0x5c (1), the interpolated fills (a browser step
is one step), the gate in 0x1802c7510.

### 1.1 The camera bias's rsqrtps [D] (2026-12-16)

The sprite templates (0x180029591 and the other `rsqrtps` sites 0x18002a172 … 0x18002e69e) and the trail builder
(0x18034b936) compute the bias as d = P − eye, r = `rsqrtps`(dz² + (dy² + dx²)), P − (d·r)·bias, all float32 and with
no Newton–Raphson step, so the hardware estimate is what reaches POSITION0. RSQRTPS is implementation-defined (Intel
and AMD tables differ). Measured on this machine's AMD Ryzen 7 7800X3D (Zen 4) by running the instruction from
executable memory over all 2^24 floats in [1, 4): the result depends only on the exponent's parity and the top 12
mantissa bits, scales exactly by 4^−k (every 7th positive normal float checked, 3.0·10^8 inputs, 0 mismatches), and
its mantissa has 12 significant bits; zero / denormal → ±inf, negative → default NaN, +inf → 0. `rsqrtps.ts` stores
that table (8192 entries as 2-bit decrements, 2.7 KB base64) and `cameraBiased` (sprite-vertices.ts) runs the float32
sequence; trail-vertices.ts uses the same. On an Intel CPU Hammer's own result differs in the last bits.

## 2. Layers and texture slots

**TextureGroup_t defaults** (constructor 0x1803525e0: m_hTexture `materials/particle/base_sprite.vtex`, so an entry that names no
texture draws that sprite, 69 game files; an entry that names an empty one has none; the schema dump could not run MGetKV3ClassDefaults
0x1803539c0): m_bEnabled 1, m_bReplaceTextureWithGradient 0, type DIFFUSE, m_nTextureChannels 1
(RGBA), m_nTextureBlendMode 0, m_flTextureBlend literal 1. **TextureControls_t** (0x180351620): scale U/V 1,
offset U/V 0, rotation 0, zoom 1, distortion 1, bools 0, every per-particle selector 0 (NONE). (ZE took these from
the stock corpus; they agree.)

**Layer list** (0x1802c4d00): the groups in order that are enabled, have a texture (a gradient group gets
`__procedural_colorgradient.vtex` built from m_Gradient, 0x1802be660 — **[O]** not ported) and a type below 5
(NORMALMAP); at most 5 (with a low-end flag DAT_18065b046 and refraction or a non-DIFFUSE type, 3).

**Slots** (0x1802c0360): the first enabled group with a texture of type 5 → +0x2c60, 6 (ANIMMOTIONVEC) → +0x2c68,
7/8/9 (SPHERICAL_HARMONICS_A/B/C) → +0x2c70/78/80, 11 (ILLUMINATION_GRADIENT) → +0x2c88, 10 (DEPTH) → +0x2c90.
Layers 1–4's textures → +0x2c98..+0x2cb0.

**Words** (0x1802c11e0..0x1802c1588), layer i:

| word | content | goes to |
| --- | --- | --- |
| +0x2d10 (+0x2d14 for i = 4) | byte i: channels \| blend mode << 4 | PC c19.x (c19.y low byte) |
| +0x2d14 | type << (16 + 3i) | PC c19.y |
| +0x2d18 | bit i m_bClampUVs; bit 12+i type < 3 and no sheet | PC c3.z (as float, \| 0x800 when add-self > 0) |
| +0x2d1c, +0x2d20, +0x2d24 | 16 bits a layer: rotation sel << 4 \| scale sel, \| zoom sel << 8 (types 1, 4), \| distortion sel << 12 (types 3, 4) | VC c16.xyz (uint) |
| +0x2d24 \|= +0x2d0c | 1D_COLOR_LOOKUP layers << 16 \| UVDISTORTION* layers << 21 | VC c16.z |
| +0x2d28 | 5 bits a layer: offset U sel \| randomize << 4 | VC c4.x (float) |
| +0x2d2c | 4 bits: offset V sel | VC c4.y |
| +0x2d30 | 4 bits: blend sel | VC c4.z bits 12+ |

After the loop the non-procedural path ORs renderer bits 0x20..0x400 into +0x2d18; CS2 takes the procedural one
(§3), so c3.z carries only the bits above. (ZE's layerFlags adds them: that is the other branch.)

## 3. The flag word and the features

0x1802c9400(index, on): feature names `PTR_s_UNUSED_18052aa40[i]`, bit positions `DAT_18052c3a0[i]`. On the
procedural path (DAT_18065b043 set) index < 0x12 sets the material feature (F_…), index ≥ 0x11 sets bit
`DAT_18052c3a0[i] − 0x13` of +0x2cc8, which 0x1802c7510 copies to PC c19.z and VC c16.w.
**Procedural [D]** (2026-12-23; was [I] "set by the host"): DAT_18065b043 is byte +0x163 of the particle system manager
0x18065aee0 (static ctor 0x1800b05e0, which clears it). 0x1800b1460 writes it at 0x1800b14e6: gameinfo
`Particles/EnableParticleShaderFeatureBranching` != 0, "1" in CS2's gameinfo.gi. The shipped spritecard.vfx
declares none of the index ≥ 0x12 features (F_PARTICLE_ORIENTATION, F_ADDSELF, …), and its programs read them
from the word; the material is `procedural_spritecard.vmat` (0x1802c0360).

| idx | feature | bit | set when (0x1802c9580 / slot 70 0x1802cb350) |
| --- | --- | --- | --- |
| 0xe | F_LIGHTEN_MODE | – | output LIGHTEN; then MOD2X and the depth features are skipped |
| 0x11 | F_MOD2X | 0x1 | output MOD2X |
| 0xd / 0xc | F_DISABLE_DEPTHTEST / F_REVERSE_DEPTH | – | m_bDisableZBuffering, else m_bReverseZBuffering |
| 7 | F_HSV_SHIFT | – | m_nHSVShiftControlPoint ≥ 0 |
| 0x15 | F_TINT_BY_FOW | 0x40 | |
| 0x16 | F_FOG_PARTICLES | 0x80 | fog ENABLED, or GAME_DEFAULT and DAT_18065b047 (**[O]** host-set; taken as on) |
| 0x17 | F_GLOBAL_LIGHT | 0x100 | |
| 0x18 | F_SELF_ILLUM_OVER_1 | 0x200 | self-illum literal (1.1 if not literal) > 1 |
| 5 / 6 | F_REFRACT / F_REFRACT_BLUR | – | m_bRefract; and blur radius ≥ 1 |
| 0x1e | F_NUM_SEQUENCES_PER_PARTICLE | 0x8000 | +0x2c70's texture or any layer's has a sheet |
| 3 | F_MOTION_VECTORS | – | an ANIMMOTIONVEC slot |
| 9 | F_SPHERICAL_HARMONIC_LIGHTING | – | all three SH slots |
| 0xb | F_DEPTH_MAP | – | a DEPTH slot |
| 0x22 / 0x23 | F_REFRACT_SOLID / _2_PASSES | 0x80000 / 0x100000 | |
| 0x14 | F_SATURATE_COLOR_PRE_ALPHA_BLEND | 0x20 | m_bSaturateColorPreAlphaBlend |
| 0x21 | F_ALPHA_REFERENCE | 0x40000 | m_nPerParticleAlphaReference ≠ NONE |
| 0x19 | F_BLENDFRAMES_SEQ0 | 0x400 | |
| 0x1f | F_MAXLUMINANCE_BLENDING | 0x10000 | |
| 0x1b | F_ANIMATE_IN_FPS | 0x1000 | |
| 0x13 | F_ADDSELF | 0x10 | add-self literal (1 if not literal) > 0 |
| 4 | F_TEXTURE_LAYERS | – | count of layer 1–4 textures (& 7), capped by DAT_18065bdc0+0x58 (**[O]** no cap) |
| 0x12 | F_PARTICLE_ORIENTATION | value << 1 | orientation 1..5 (slot 70) |
| 0x1c | F_HAS_NO_NORMAL_FOR_LIGHTING | 0x2000 | orientation ≠ ALIGN_TO_PARTICLE_NORMAL |
| 2 / 8 | F_NORMAL_MAP / F_PARTICLE_SHADOWS | – | a NORMALMAP slot / m_bParticleShadows |
| 0x1a | F_PER_PIXEL_LIGHTING | 0x800 | lighting mode PER_PIXEL and diffuse literal > 0.001 |
| 0xa | F_DIRECTIONAL_LIGHTING | – | directionality literal ≠ 0 and diffuse > 0.001 |

Same table as ZE's flags.js; the depth / lighten / directional rows are new.

## 4. The constant buffers

Both are allocated per draw (0x1802c7510), zeroed, given defaults, filled, and the flag word written last.
Renderer float inputs are evaluated at the collection (0x1803849d0 static, 0x1802bded0 with the collection).

### 4.1 SpritecardVertexControls_t (0x120 bytes)

Defaults: c2.w, c3.y, c3.w = 1; each layer's scale c5..c9 .zw = 1.

| slot | value | source |
| --- | --- | --- |
| c0 | (MinSize, StartFadeSize, EndFadeSize, MaxSize) | slot 69 |
| c1.x | −m_flDepthBias | slot 69 |
| c1.yz | m_flCenterXOffset / YOffset | 0x1802c5880 |
| c1.w | m_flAnimationRate, 1 for MANUAL_FRAMES | slot 69 |
| c2 | (StartFadeDot, EndFadeDot, 1 or 0, SubPixelAAScale × (bloom-pass-only ? 2 : 1)) | slot 69; c2.z is 0 when the system definition's vfn 0x50 is true: **[D]** (2026-12-16; was [I]) `**(collection+0x18)` is the CParticleSystemDefinition (vtable 0x1804d5278), slot 0x50 = 0x1800a9ad0 returns def+0x360 = m_bScreenSpaceEffect (schema offset 864); 1 without a definition |
| c3.x | m_flLightingDirectionality | slot 69 |
| c3.y / c3.w | layer 0 / layer 1 zoom | 0x1802c5880 |
| c4.xyz | floats of +0x2d28, +0x2d2c, ((+0x2d30 << 8 \| gamma ? 0x10 \| alpha-ref window) << 4 \| alpha-ref) | 0x1802c5880 |
| c4.w, c10 | layer 0, layers 1–4 UV rotation: degrees × 0.017453292 unless the texture has a sheet | 0x1802c5880 |
| c5..c9 | layer i (offset U, offset V, scale U, scale V) | 0x1802c5880 |
| c11.xy | atlas (W, 1/H) | §6 |
| c11.zw, c12, c13 | layers 0–4 (rowV, sequence count) | §6 |
| c14.xy / c14.zw / c15.xy | ANIMMOTIONVEC / NORMALMAP (else DEPTH) / SH_A (rowV, count) | |
| c16.xyz | +0x2d1c / +0x2d20 / +0x2d24 (uint) | |
| c16.w | flag word | 0x1802c7510 |
| c17 | m_vecLightingOverride for lighting modes 2–4, else the draw attribute 0xadc065ea (**[O]** 0) | slot 69 |

### 4.2 SpriteCardPixelControls_t (0x140 bytes)

Defaults: c0.zw = (−1000, 1000), c1.z = 1, c6 = (1000, 0, 0, −1000), c8..c12 .yzw = 1.

| slot | value |
| --- | --- |
| c0.xy | (SelfIllum, Diffuse) |
| c0.zw | m_bDistanceAlpha: soft edges ? (EdgeSoftnessStart, End) : (0.499, 1000); with an alpha reference (window ? s/2 : 0, window ? s/2 : s), s = AlphaReferenceSoftness |
| c1.xy | feathering ? (FeatheringMinDist, MaxDist) : (1, 1) |
| c1.z | MOD2X ? 1 : 1 + AddSelf |
| c1.w | DAT_180526f60[output]: 1, 0, −1, 0.5, −0.5, 1, 1 |
| c2 | (RefractAmount, feathering filter, FogAmount (0 for fog DISABLED), BumpStrength) |
| c3.xy | motion vector scale U/V × the motion texture's max distance / layer 0's width, height (**[O]** 0) |
| c3.z | float(+0x2d18 \| 0x800 if add-self > 0) |
| c3.w | m_nLightingMode (float) |
| c4 | (tint × Overbright, 1 / (ToOne − ToZero)); tint = the draw's (param_2+0x50), 1 by default |
| c5 | outline: sRGB→linear(m_OutlineColor / 255) (0x18035f1f0: saturate, exact sRGB curve), alpha / 255 |
| c6 | outline (Start0, End0, Start1, End1); with an alpha reference (type ∈ {1,3}, type ∈ {2,3}) |
| c7 | HSV shift CP (x, y+1, z+1) when the CP ≥ 0; c7.w m_flShadowDensity |
| c8.x | −ToZero |
| c8..c12 .yzw | layer i (TextureBlend, frac(zoom/10)·10, Distortion) |
| c9.x | saturate(Desaturation + the draw's desaturation (0)) |
| c10.x | DiffuseClamp, FLT_MAX when < 0 (ZE had 0) |
| c11.x | FeatheringDepthMapFilter when feathering |
| c13..c18 | the SH textures' crop rects (**[O]**: SH lighting not ported) |
| c19 | (+0x2d10, +0x2d14, flag word) uint |

## 5. Material and render state

The material is `procedural_spritecard.vmat` with the features of §3 as its ints; the combo comes from
spritecard.vfx's StaticCombo lines (S_TEXTURE_LAYERS = F_TEXTURE_LAYERS, …). Render state from spritecard.vfx's
variables: blend ONE / INV_SRC_ALPHA (MOD2X: DEST_COLOR / SRC_COLOR; LIGHTEN: op MAX, dst ONE), alpha
INV_DEST_ALPHA / ONE (MOD2X: ZERO / ONE), no depth write, LESS_EQUAL (ALWAYS with F_DISABLE_DEPTHTEST). S_REVERSE_DEPTH 1
(F_REVERSE_DEPTH) stores its own depth state in spritecard_vulkan_50_ps.vcs: GREATER, no write (2026-12-23); with S_OPAQUE 1 too (a rope's
m_bDrawAsOpaque) GREATER with depth write.
Textures by name hash (0x1802c7510): base = layer 0, TextureLayer1–4, the slots, Particle sheet = the atlas.
**PET's preview** (pet.dll 20261124, Ghidra `/pet_20261124.dll`): the shared tool-scene widget (0x1803dfd40 from
the preview constructor 0x180055890) with vis mode index 0 = "None" (`toolscenevismodes.txt`, 0x1803e22d0): the
forward lit programs, S_MODE_TOOLS_VIS = 0. Another entry's attributes (ToolsVisMode 0xc6767b23 among them) come from the
file through 0x1803e2a60, so the hash is absent from pet.dll; what they draw: TOOLS_VIS.md "Tool scenes".
Lighting comes from the light rig (`toolscenelightrigs.vdata`, csgo copy; 0x1803fb8c0 / 0x1803fd740): the default
"Dark" rig adds no light and loads `maps/editor/toolscene_default.vmap` — key light_environment (direction
(−0.4945, −0.4107, −0.766), white, 1.6, sky ambient 211 226 248 × 0.96), fill (0.6933, 0.7171, −0.0712) × 0.55,
env_sky `materials/editor/sky_default_grey.vmat` × 0.22, a baked light probe volume, post processing
`toolsscene_default.vpost` (exposure 1, filmic tonemap). How those lights reach the vertex program's light sum
(the sun's colour + barn lights + the sky ambient) is `PET_LIGHTING.md`; the browser fills PET's own
buffers from the map (`features/toolscene-lighting/`). The sprites blend in a linear HDR target and
post_process's filmic curve maps it to the display (`PET_LIGHTING.md` §6, `features/toolscene-post/`).

Two platform changes in the translator for spritecard: `gl_ClipDistance` through WEBGL_clip_cull_distance, and the
vertex program's depth compare `textureLod(shadow, p, 0)` written as `textureGrad(shadow, p, 0, 0)` (the same
level; ANGLE's D3D11 backend cannot map the former to vs_5_0, X4532).

## 6. The sheet atlas (g_tParticleSheetTexture)

rendersystemdx11 CSheetDataTextureCache (static at 0x180497280), created by 0x180066630:
- W × H = 512 × 3072 (`Rendersystem/SheetCacheTextureCols` 0x200, 3 × `SheetCacheTextureRows` 0x400; CS2's
  gameinfo sets neither); never grows. RGBA16 unorm, or RGBA32F holding u16/65535 without it.
- A texture is uploaded once, at its first vfn 0x3c0 request (0x18002e9b0 → 0x1800668f0): 3 rows per sequence from a
  running cursor; out = (0, (cursor + 0.5)/H) and the sequence count. On overflow the cursor restarts at 0 and the
  cache is purged next frame (vfn 0x3d0, 0x18002eab0).
- The sample table (0x180065e70, sampler 0x180158ab0), float32: span = totalTime or 1; N = clamp ? 1023 : 1024;
  start[j] = (Σ display times before j / span)·N; 1024 samples (1 for one frame): the first start > x gives
  (A, B, blend); past the end, wrap to frame 0 over (N − start[n−1]) + start[0], or (clamped) the last pair, blend 1.
  seqTime = Σ display times. Only image 0 of a frame; sequences by array index.
- The rows (W/2 = 256 samples across, sample i at texel 2i, picked as trunc((1/256)·i·1024), clamped or & 1023;
  q(v) = trunc(v·65535)): row 0 (blend, trunc(seqTime·16), clamp ? 0xffff : 0, next sample's blend when it shows the
  same frame A, else 0xffff); row 1 texel 2i frame A's uncropped box narrowed to the union crop of A and B, texel
  2i+1 that union crop; row 2 texel 2i frame B's. Odd texels of rows 0 and 2 are never written (heap; the port
  writes 0).
- **[O]**: a sequence with no frames, a frame with no images; the Vulkan DLL assumed identical (shared
  CRenderDeviceBase).

### 6.1 Sequence remap

The sheet data vfn 0x278 returns (rendersystemdx11 0x180031c40) is built by the texture loader 0x180067c00
(texturebase.cpp) from the SHEET extra data (type 2): +0 int count, +8 int* remap, then a copy of the SHEET block at
+0x38. Ids first (0x180067c00): a sequence not named "CDmeSheetSequence" (stricmp) gets atoi(name) if the name is all
digits, else −1. Then 0x180067810, in array order skipping −1: grow to id + 1 with −1 holes, remap[id] = array index
(last duplicate wins). particles.dll maps `(uint)v < count ? max(remap[v], 0) : 0`; the index is the atlas'
sequence index. **[O]** an empty name (taken as all digits: id 0).

## 7. Browser mapping

| file | from |
| --- | --- |
| `renderer-inputs.ts` | §2 the layer list, slots, defaults; collection-level inputs |
| `spritecard-layers.ts` | §2 words |
| `spritecard-flags.ts` | §3 |
| `vertex-controls.ts`, `pixel-controls.ts` | §4 |
| `render-state.ts`, `spritecard-material.ts` | §5 |
| `sheet-atlas.ts` | §6 (and thumbsrv `/texture?info=1` `sheet`: VRF's SHEET, image 0, with id and name) |
| `sequence-remap.ts` | §6.1 |
| `sprite-vertices.ts` | §1 |
| `sprite-renderer.ts` | ties them per renderer and frame; `particle-sim/components/ParticleSimScene.tsx` mounts one per C_OP_RenderSprites |
| `shared-atlas.ts` | §6: the one sheet atlas every spritecard renderer uses |
| `trail-vertices.ts`, `trail-renderer.ts` | §8; the renderer also draws ropes (§10) |
| `rope-vertices.ts` | §10 |
| `standard-light.ts`, `light-renderer.ts` | §9; the barn records in `toolscene-lighting/lighting-images.ts` |
| `particle-renderer.ts` | one interface over the three, `createParticleRenderer` |
| `lib/cs2-shader/translate.ts` | semantic-named streams (`input_TEXCOORD1` → `cs2_TEXCOORD1`), the two platform changes of §5 |

## 8. Trails (C_OP_RenderTrails)

Read from particles.dll 20261124 (2026-12-01). Vtable 0x180529a20; the draw is slot 37 (+0x128) **0x1802d60a0**,
slot 69 (+0x228) **0x1802d35a0** the vertex controls, slot 70 (+0x230) **0x1802d7440** the flags.

**Program.** spritecard with `F_DRAW_AS_TRAIL` = 1, so the static combo `S_DRAW_AS_TRAIL` in both programs (the
pixel controls, layers, sheets and render state are the sprites', §2–§6).

**Flags** (0x1802d7440): the shared word and features (0x1802c9580), then `F_DRAW_AS_TRAIL`, bit 0x4000
(ADDRESS_V_CLAMP) when `m_bClampV` (+0x3350), the trail's own `m_nOrientationType` (+0x2ed8, 1..5) << 1, and last
FUN_1802c9400(0x1c, orientation != 3): HAS_NO_NORMAL_FOR_LIGHTING (0x2000) unless aligned to the particle normal
(corrected 2026-12-16: an earlier note said it is never set). Unlike the sprites' slot 70 (0x1802cb350) it sets none
of F_NORMAL_MAP, F_PARTICLE_SHADOWS, F_PER_PIXEL_LIGHTING, F_DIRECTIONAL_LIGHTING (the port's trailFlags had them
through spritecardFlags; fixed).

**Vertex controls** (0x1802d35a0), written before the shared fill 0x1802c5880: c0 = (m_flMinSize,
m_flStartFadeSize, m_flEndFadeSize, m_flMaxSize), c1.x = −depth bias, c1.w = the animation rate (1 for
MANUAL_FRAMES), c2 = (m_flStartFadeDot, m_flEndFadeDot, m_bEnableFadingAndClamping as 0 / 1, sub-pixel AA scale ×
(bloom-only ? 2 : 1)); c3.x is not written; after the shared fill c3.w = 0 (the program's trail V mode off).
m_flMinSize and m_flMaxSize are plain float32 fields of CBaseTrailRenderer (default 0 and 2000), the fade sizes
collection inputs; on the sprites all four are inputs. (2026-12-23: the port read all four as inputs, so a trail's
maximum was 0.)

**Geometry.** One quad per particle: `spritecardtessvb` (0x180305700, 128 rows of two vertices,
(±1, row/127·2 − 1)) drawn with the one-segment range of `tes_index_buffer` [DAT_18065c740, DAT_18065c744):
vertices 0, 1, 254, 255, indices 0 1 254, 1 254 255. The program reads t = y·0.5 + 0.5.

**Instance layout** `spritecardparticlesfasttrail` (0x1800b0d70, table 0x1805c93f0, 13 fields of 0x4c bytes:
name, semantic index, format, u16 offset, slot, slot type), stride 0x94:

| offset | semantic | value (writer 0x18032b180 from the record builder 0x18034b340) |
| --- | --- | --- |
| 0x00 | TEXCOORD1 | (random, attribute 39, animation time, attribute 40), as the sprites |
| 0x10 | TEXCOORD2 | (seq0 through the sheet remap, 0, 0, 0): the second sequence is not passed |
| 0x20 | COLOR0 (RGBA8) | the tail: the particle's bytes through the renderer colour blend (alpha × m_flAlphaScale), × (m_vecTailColorScale, m_flTailAlphaScale); every product through cvtps2dq (nearest, ties to even) and the two packs |
| 0x24 / 0x34 / 0x44 / 0x54 | TEXCOORD3..6 | four points on the streak's line with their radii (below) |
| 0x64 | TEXCOORD7 | 0 (not written) |
| 0x74 | COLOR1 (RGBA8) | the head: × (m_vecHeadColorScale, m_flHeadAlphaScale) |
| 0x78 | TEXCOORD8 (RGBA8) | (crop U field, crop V field, flip U, flip V): the flips are 0xff, 0 when m_bFlipUVBasedOnPitchYaw and yaw / pitch ≥ π |
| 0x7c / 0x88 | TEXCOORD9 / 10 | not written by the fast writer (the normal-aligned writer 0x18032a570 has its own layout) |

**The streak** (builder 0x18034b340; FIXED_RATE, 0x18034d200 / 0x18034f100 for the other animation types, picked by
0x18032a230 on renderer +0x1094): P = the position (after the visibility camera bias), Q = attribute
m_nPrevPntSource, d = P − Q, dir = d / max(|d|, ε), ε = FLT_EPSILON (0x18034bd9b).
`len = max(m_flMinLength, min(m_flMaxLength, TRAIL_LENGTH · S · max(|d|, ε) · min(1, age / m_flLengthFadeInTime)))`
(the minimum wins, 0x18034bdbb / 0x18034bdc1) with
S = m_flLengthScale, ÷ dt when the anchor is PREV_XYZ and not m_bIgnoreDT (0x1802d60a0, param block `local_4a0`:
[0] = 1 / max(fade-in, 1e−9), [4] = S, [8] = min, [12] = max, [16] = m_flConstrainRadiusToLengthRatio,
[20] = the radius scale, [24] = m_flForwardShift; offsets confirmed against the schema order, +0x3364 …
+0x3378). With v = dir · len and s = m_flForwardShift: TEXCOORD3 = P + v(s − 2), TEXCOORD4 (tail) = P + v(s − 1),
TEXCOORD5 (head) = P + v·s, TEXCOORD6 = P + v(s + 1). The radius is min(RADIUS · radius scale, len · ratio); the
tail's .w = r · m_flRadiusTaper (A), the head's r · m_flRadiusHeadTaper (B), TEXCOORD3.w = A − (B − A),
TEXCOORD6.w = B + (B − A). The program runs a Catmull-Rom spline over the four points and radii from TEXCOORD4
(t = 0) to TEXCOORD5 (t = 1), and mixes COLOR0 → COLOR1 by t.

**[O]**: the TRAIL_LENGTH constant 0.1 (ZE Browser's read of the constant table builder, older build); the crop
fields' scale (taken as value × 255); the builder→writer byte conversion of the colour (value × 255 + 0.5,
clamped); the sorted builders (0x1803444a0 …) and the control-point interpolation variants (0x18034a290 …).

## 9. Standard lights (C_OP_RenderStandardLight)

Vtable 0x1805297d8. Not re-read in this build: Ghidra has no functions at its render slots (0x118 → 0x1800ed9d0,
0x120 → 0x1800f0370). The port follows ZE Browser's reverse of particles.dll 63babcbf… and scenesystem 243931a0…
(`render/lights.js`, `render/barn.js`): every live particle with intensity > 0, a radius and an alpha becomes a
light, up to m_nMaxAllowed; its description (colour = the blended bytes, sRGB-decoded, × intensity × alpha;
range = radius × m_flRadiusMultiplier; OLD attenuation q = 1 − linearity, l = linearity, colour × (q·10000 + l·100
+ c), FX lights forced to linearity 1, diffuse only; NEW fitted through 50% / 0% distances; without a constant term
the range is cut where lum709(colour) · atten = 0.001) becomes a barn light (scenesystem 0x1804a3ce0): 1/d²
falloff matched at m = 0.15 R (k = m² / (q m² + l m + c), colour × k), faded by smoothstep over the last quarter
(fade = (R / (R − s), 1 / (s − R)), s = 0.75 R).

**The barn record** (480 bytes, `g_BarnLights`, read by spritecard's light loop): m0 = world → box (x / y in −1..1,
z in 0..1 for the inside test), m2 = (position, w = size² = 1; the falloff is w / max(d², w)), m3 = (fade x, fade y,
near fade, far fade), m4 = colour (w 0: the barn-door mask from m9), m5 = orientation quaternion, m6 = (cone
offset, cone scale, capsule length: the cone term saturate(m6.x + m6.y · dot) is 1 for (1, 0)), m9 = the mask's
edges, m15 (mat4x3) = an extra box (zero passes). m0 for a point light [D]: 0x1804a3ce0 type 1's box, ±R across and
2R deep round the light (`lib/lights/scene-light-desc.ts` `pointDesc`, bit-exact in unicorn).

**Browser**: `light-renderer.ts` hands each frame's lights to `toolscene-lighting/background-map.ts`
(setParticleLights); `lighting-images.ts` writes them after the rig's directional barns (64 records in all, the
browser's block; `map-lights/light-binning.ts`). **[O]**: SPOT / CAPSULE lights drawn as points, light styles, cookies, shadows, fog lighting, the slot table
by particle id, desaturation / style / renderer tint (taken as 0 / 1 / 1).

## 10. Ropes (C_OP_RenderRopes)

Read from particles.dll 20261124 (2026-12-01). Vtable 0x180527e88; the draw is slot 37 (+0x128) **0x1802d9a50**,
slot 69 (+0x228) **0x1802d8c70** the vertex controls, slot 70 (+0x230) **0x1802db1f0** the flags. **[D]** (2026-12-16;
was [I] "the rest taken as the trail's"): the shared part 0x1802c9580, `F_DRAW_AS_TRAIL`, ADDRESS_V_CLAMP for the
rope's m_bClampV (+0x34ec), its m_nOrientationType (+0x351c) << 1, then FUN_1802c9400(0x1c, !m_bGenerateNormals
(+0x3525)) = HAS_NO_NORMAL_FOR_LIGHTING and FUN_1802c9400(0xf, m_bDrawAsOpaque (+0x3524)) = the material feature
`F_OPAQUE` (name table 0x18052aa40[0xf]). Port: `ropeFlags`. Ropes use the trail program and the
`spritecardparticlesfasttrail` layout (§8), but one instance per **segment** between consecutive particles.

**Writers.** 0x180333300 (screen-aligned and the other non-normal orientations) and 0x18032e030 (orientations 3 / 4,
normal-aligned); 0x180335aa0 / 0x18032f4e0 / … are the non-procedural and per-particle-alpha2 variants. Segment s
reads particles s−1, s, s+1, s+2, clamped to [0, n−1] for an open rope and wrapped for `m_bClosedLoop` (n − 1
segments, or n), mirrored with `m_bReverseOrder`; `m_nSplitField` (19 = none) breaks the rope where it changes.

| field | value |
| --- | --- |
| TEXCOORD1 | (0, attribute 39 of s, the collection's time (+0x50), attribute 40 of s) |
| TEXCOORD2 | (0, 0, V at the start, 0) |
| COLOR0 / COLOR1 | particle s / s+1: bytes trunc(tint · 255) & 0xff, alpha trunc(clamp(alpha scale · 255 · ALPHA)); then the colour blend for r, g, b and × the alpha scale once more for the alpha (every blend type, 0x180334153 / 0x180334350), each through cvtps2dq (nearest, ties to even) and the two packs (≥ 32768 → 0); alpha 0 at both ends across a split or for a zero-length segment |
| TEXCOORD3..6 | the four particles' positions, .w = RADIUS · the radius scale |
| TEXCOORD7 | (V at the end, roll, yaw, pitch of s) |
| TEXCOORD8 | 0 |
| TEXCOORD9 / 10 | normal writer only: `m_nVectorFieldForOrientation` (+0x3520) of s / s+1; else not written |

**V** [D]. The draw: 1 / max(`m_flTextureVWorldSize`, ε), the scroll rate and the offset, or `m_nTextureVParamsCP`'s
x, y, z; else, with a scale above 0 and `m_nScaleCP1` / `m_nScaleCP2` ≥ 0 (+0x3504, 0x1802d8940), each of the three whose
`m_flScaleV…ByControlPointDistance` is above 0 gets that times the distance between the two points added. V starts at
scroll rate × time + the state's carry (+0x4) and grows by each segment's world length. When the first particle's id is
not the last draw's (+0xc, −1 at first), carry = fmodf(the last draw's +0x8 + carry, the world size); +0x8 is the length
of the last segment of the draw's first batch. With `m_bUseScalarForTextureCoordinate` V = attribute ×
`m_flScalarAttributeTextureCoordScale`; with a sheet on the first texture layer both are 0. An open rope's segment that
ends at particle 0 (reversed) closes with V 0. The vertex controls take c3.z = the offset and c3.w = 1 / the world size,
and the program uses (V + c3.z) · c3.w. Port: `rope-size.ts`, `rope-vertices.ts`.

**Alpha.** trunc(255 · alpha scale · ALPHA) · alpha scale (the scale counts twice), and the attribute `m_nAlpha2Field` names when the collection stores it per particle
(the writers 0x180331ee0 / 0x18032cb30, chosen by its stride byte).

**Splits** [D] (`m_nSplitField`, 19 = none; `rope-state.ts`). The state's +0x40 counts 3 extra instances per pair of
consecutive rope particles with different ids (raw 32 bits). The recount 0x1802d7da0 runs from vf 0x180 (after a step's
operators) when vf 0x198 marked the state: event 1, a step's emission made a living particle, or event 2, a kill, and
only while the split attribute has a stream of its own (`attribute-writes.ts`: some function of the definition writes it,
vf 0xf0); particles made by the start-up count at the next event. With `m_bSortBySegmentID` it also groups the particles
by id in first-seen order (the writers then index that list) and writes attribute 48 = (index in the group, that over the
size − 1, the size − 1). The writer, per instance (batches of 441, `after` 0 at each), with B, C, D the ids of s, s+1, s+2:
- after = 0: B = C ≠ D: the far neighbour is s+1 itself. B ≠ C = D: the instance crosses the change: alpha 0, after = 3,
  the index stays. B, C, D with C ≠ D and B ≠ C: a one-particle group, alpha 0.
- after > 0: the near neighbour is s itself; B ≠ C hides it; B = C ≠ D doubles s+1.
- alpha 0 also while after > 1 and for a zero length; then after −= 1 and the index moves on when after < 2.

**Vertex controls** (0x1802d8c70): c0 = the rope's plain floats (m_flMinSize, m_flStartFadeSize, m_flEndFadeSize,
m_flMaxSize: a rope fades out once it is that large on screen), c1.x / c1.w as the sprites, c2 = (StartFadeDot,
EndFadeDot, m_bEnableFadingAndClamping, sub-pixel AA scale), c3.x not written, the shared fill, then c3.z / c3.w.

**Tessellation.** k = the smallest with 2^k ≥ clamp(size · m_flTessScale · 0.1, m_nMinTesselation,
m_nMaxTesselation) (at most 128): the draw uses `tes_index_buffer` level k (§8: 2^k sub-segments, segment j from
row ⌊127j/2^k⌋ to ⌊127(j+1)/2^k⌋ of `spritecardtessvb`), so the program evaluates the spline at 2^k + 1 rows.
size = √p · 1024 / the particle count, p = FUN_1800c2460 of the collection's radius-padded box (+0x210 / +0x21c): the
screen fraction in [0, 1] of the box's diagonal as a radius at its centre (`cable-tess.ts` screenFraction; 1 with the
centre inside it) [D]. n = (int)(size · m_flTessScale · 0.1), at most the maximum, then at least the minimum.

**Browser**: zero-length segments, and trails of particles that did not move from their anchor (§8), are not submitted: their equal points give the
program's tangent a NaN, which a D3D rasteriser drops but which reaches the browser's HDR target and turns the frame
black through bloom. They draw nothing in the game either: a rope's have alpha 0; a
trail's length and radius can be above 0 (`m_flMinLength`, ε), but its four points are equal.
