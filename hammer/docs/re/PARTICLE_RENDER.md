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
end (far first); unsorted from the highest index down. The scene alpha at
render context +0x5c is 1; the fills between two steps are `drawnValues`.

### 1.0 The visibility record (VisibilityInputs) [D] (2026-12-24, 20261124)

One alpha and one radius factor a renderer and view (0x1802c2450; `visibility-inputs.ts`, 80 cases from the dll bit for bit).
237 renderers of the 2,676 shipped systems have a control point (m_nCPin ≥ 0).

- **Active** with m_nCPin ≥ 0 or m_flRadiusScaleFOVBase > 0; trails (0x1802d14e0) and ropes (0x1802d7be0) also want
  m_nBehaviorVersion ≥ 11; omni2 lights (0x1802f0d20) look at m_nCPin only. m_flRadiusScaleFOVBase does nothing else.
- v = 1, × each of the three whose ends differ: max(0, the proxy's visible fraction) × remap(m_flProxyRadius, m_flInputMin,
  m_flInputMax) (the radius, not the fraction: xmm8 is never reloaded, 0x1802c251c → 0x1802c266b); remap(dot of the camera's forward or
  the way from the eye, and the point's forward or the way to the eye, m_flDotInputMin, Max); remap(the distance, m_flDistanceInputMin,
  Max). Each remap is clamped to 0..1.
- alpha = (m_flAlphaScaleMax − Min) · v + Min, radius the same. Sprites: inside the alpha's clamp and on the radius before
  m_flRadiusScale; trails: inside the clamp and after the radius scale; ropes (0x180333300): on the two scales; omni2 lights: on the range and
  the colour (0x1802f10a0); models: on the alpha's byte, 254 at most, in the particles' pass (0x1802e6630).
- **The camera bias** is m_flCameraBias for sprites (0x18035093f), implicit surfaces and blobs (0x1802dbe9e). Trails and ropes start it at 0
  (0x1802d152f, 0x1802d7c40) and nothing writes it later: their m_flCameraBias moves nothing (the port moved trails until now).
- m_flInputPixelVisFade is not read (0.25 is a constant, 0x1802c2616); m_flNoPixelVisibilityFallback is taken for a −1 only, which the max
  with 0 before it rules out.

**The visible fraction** (scenesystem 0x18009f480 asks, 0x18009ed70 answers; `pixel-visibility.ts`, `proxy-shape.ts`): two occlusion queries
of a quad a radius before the point (0x18009e240; an omni2 light's is a box, 0x18009eba0), with and without the depth test (convars
r_dopixelvisibility 1, r_pixelvisibility_partial 1), in "OcclusionQueryIssueLayer" after the opaque layers (0x1800bbe57). The fraction, 1 from
0.95 on, is walked to by 4 a second from 0 and given × the quad's part inside the view. **Browser**: WebGL has no counting query, so a program
counts the proxy's pixels against the copy of the view's depth, one draw a view and frame for all its proxies, read back without waiting.
Thumbnails take the proxy as seen (assetpreview's answer hangs on the real time of its replayed frames).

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
`__procedural_colorgradient.vtex` in place of any texture it names, built from m_Gradient by 0x1802be660: 64 × 1 RGBA8888,
one mip, no flags (render device vf 0x198, rendersystemdx11 0x18002fef0); texel i is 0x180371b40's colour at i / 64: binary
search of the stops in their stored order, bytes interpolated and cut off, no stops = white, alpha always 255) and a type below 5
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
| 0x16 | F_FOG_PARTICLES | 0x80 | fog ENABLED, or GAME_DEFAULT and DAT_18065b047 (manager +0x167: gameinfo `Particles/ParticlesFoggedByDefault`, 0x1800b1541; "1" in CS2) |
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
| 4 | F_TEXTURE_LAYERS | – | count of layer 1–4 textures (& 7), capped by the convar r_particle_max_texture_layers (DAT_18065bdc0, 0x180007310; default -1: no cap) |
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
| c17 | m_vecLightingOverride for lighting modes 2–4, else the draw attribute 0xadc065ea (read 0x1802cb223; its only writer is the game's player view, client 0x180e582d8: 0 in the tools) | slot 69 |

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
| c3.xy | motion vector scale U/V × the motion texture's max distance / layer 0's width, height (0x1802c31c0; §5.1) |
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
| c13..c18 | the SH, normal and depth textures' crop rects: no program of the shipped spritecard.vfx has these features or reads the slots |
| c19 | (+0x2d10, +0x2d14, flag word) uint |

## 5. Material and render state

The material is `procedural_spritecard.vmat` with the features of §3 as its ints; the combo comes from
spritecard.vfx's StaticCombo lines (S_TEXTURE_LAYERS = F_TEXTURE_LAYERS, …). Render state from spritecard.vfx's
variables: blend ONE / INV_SRC_ALPHA (MOD2X: DEST_COLOR / SRC_COLOR; LIGHTEN: op MAX, dst ONE), alpha
INV_DEST_ALPHA / ONE (MOD2X: ZERO / ONE), no depth write, LESS_EQUAL (ALWAYS with F_DISABLE_DEPTHTEST). S_REVERSE_DEPTH 1
(F_REVERSE_DEPTH) stores its own depth state in spritecard_vulkan_50_ps.vcs: GREATER, no write (2026-12-23); with S_OPAQUE 1 too (a rope's
m_bDrawAsOpaque) GREATER with depth write.
Textures by name hash (0x1802c7510): base = layer 0, TextureLayer1–4, the slots, Particle sheet = the atlas.
A texture nobody set (base, motion vectors, TextureLayer1–4, normal) is the scene system's white 1×1: 0x1802c7510 asks its vf 0x198
(0x1800c07e0) for it. One renderer of the 2,676 game systems has no layer at all (ui_hud_kill_streaks_motion's ropes, its only entry off).
**PET's preview** (pet.dll 20261124, Ghidra `/pet_20261124.dll`): the shared tool-scene widget (0x1803dfd40 from
the preview constructor 0x180055890) with vis mode index 0 = "None" (`toolscenevismodes.txt`, 0x1803e22d0): the
forward lit programs, S_MODE_TOOLS_VIS = 0. Another entry's attributes (ToolsVisMode 0xc6767b23 among them) come from the
file through 0x1803e2a60, so the hash is absent from pet.dll; what they draw: TOOLS_VIS.md "Tool scenes".
Lighting comes from the light rig (`toolscenelightrigs.vdata`, csgo copy; 0x1803fb8c0 / 0x1803fd740): the default
"Dark" rig adds no light and loads `maps/editor/toolscene_default.vmap` — key light_environment (direction
(−0.4945, −0.4107, −0.766), white, 1.6, sky ambient 211 226 248 × 0.96), fill (0.6933, 0.7171, −0.0712) × 0.55,
env_sky `materials/editor/sky_default_grey.vmat` × 0.22, a baked light probe volume, and a
post-processing volume no tool scene reads (PET_LIGHTING.md §6). How those lights reach the vertex program's light sum
(the sun's colour + barn lights + the sky ambient) is `PET_LIGHTING.md`; the browser fills PET's own
buffers from the map (`features/toolscene-lighting/`). The sprites blend in a linear HDR target and
post_process's filmic curve maps it to the display (`PET_LIGHTING.md` §6, `features/toolscene-post/`).

Two platform changes in the translator for spritecard: `gl_ClipDistance` through WEBGL_clip_cull_distance, and the
vertex program's depth compare `textureLod(shadow, p, 0)` written as `textureGrad(shadow, p, 0, 0)` (the same
level; ANGLE's D3D11 backend cannot map the former to vs_5_0, X4532).

### 5.1 What a draw reads of its view [D] (2026-12-24)

- **Depth feathering** (g_tDepthTexture, attribute SceneDepth 0xbb095f48): the depth buffer of the layer itself. Every layer particles draw in
  gives it (layer +0x778, scenesystem 0x1800eef30 by flag 0x4000; client 0x1811da437, pet 0x1803f1a93, hammer 0x181458d03), so it is on in every
  view. Sprites 325, trails 81, ropes 18 systems.
- **Refraction** (m_bRefract, 51 systems): the colour behind the first refracting draw of a layer, one copy a layer (particles 0x1802c1760,
  client 0x1811f2e40, scenesystem 0x1800f7cf0), read with the taps of m_nRefractBlurRadius and -Type (FilterTaps_t 0x250e3b3a, 0x1802c7010 →
  scenesystem 0x1801681d0; `refract-taps.ts`).
- **[browser]** WebGL cannot read what it draws into: `view-copies.ts` resolves the depth at the first feathered draw and the colour at the first
  refracting one. A resolved depth is one sample where the dll reads the target's four.
- **Motion vectors** (F_ANIMMOTIONVEC; sprites 229, trails 57 systems): c3.xy = the scale × the texture's greatest distance / layer 0's size
  (end of 0x1802c31c0). The distance is the int16 at +6 of the vtex METADATA block (rendersystemdx11 0x18006aaba); the asset server gives it as
  `motionMaxDistance` (`TextureData.cs`). Layer 0's size is its own texture's (0x1802c4988), a texture override (+0x928) or not;
  a renderer without a layer writes no scale (0x1802c4938).
- **Particle shadows** (F_PARTICLE_SHADOWS, 96 systems): §5.2. Drawn in the lit map views; white elsewhere, what the client binds without a
  buffer (0x1811f35a1).

### 5.2 The particles' sun shadows [D] (2026-12-25, client 20261124)

Code: `lib/lights/particle-shadow.ts` (matrices, sizes, blocks), `features/particle-shadows/` (passes), `features/materials/particle-shadow-view.ts`
(the programs that read the buffer).

- **Gates** (0x1811dd410 @0x1811de31c → 0x18120c160): the view attribute ParticleShadows 0xd43f17b0 (default: on, 0x1811de2ff) and not 0xbad93cb2
  (default 0); a light of the view whose vf 0x70 gives a cascade record; r_shadows, r_particle_shadows (0x1825f0128) and one of
  r_particle_shadows_cast_on_particles (0x1825f0138) / _cast_on_world (0x1825f0168), all 1 by default; the pipeline struct's +0x1be, 1 from its
  constructor 0x1811d0086; view flag bit 1 off (+0x1c1, 0x18120aa80). So every view with a shadowed sun draws them.
- **Who takes part**: sprite renderers with flag 0x4000 (particles 0x1802c9e70, +0x41b8; layer attribute 0x64c11abf). Trails and ropes never set it. A
  renderer for the bloom only casts (the shadow layer has 0xbd6d9741) but is not collected; one for the water only does neither; an overlay does both.
- **Shadow map** (CParticleShadowRenderer 0x1811cf110, texture 0x181208070, draw 0x181216b40): "particledepthtarget", 1536 square
  (r_particle_shadow_map_texture_size 0x1825f0178), D16 (0x2e; 0x29 without gameinfo SceneSystem/ShadowTextureImageFormat_D16), cleared once to 1.
  Up to 3 cascades of the sun's own count, always in the 2×2 layout, each at most 768 texels at (0, 0), (0.5, 0), (0, 0.5). Depth 0..1, LessEqual.
  The light's place is pushed back by 1.42 × the diameter of the whole split range.
- **The light's view** (scenesystem 0x1804a7a60): PerViewConstantBuffer_t 0x1a0 / 0x1b0 / 0x1c0 are the shadow frustum's own place, up and direction, so the
  sprites face the light.
- **Programs**: spritecard with S_MODE_GBUFFER 1. D_SHADOW_MODE 1 (0x277433d2) writes the depth: no colour, no culling, each pixel kept where alpha × density
  passes textures/dev/blue_noise_256.vtex. D_SHADOW_MODE 0 collects: (shadow, 1, 0) · a, blended One / InvSrcAlpha, written to red and green, no depth.
  It reads g_tRandom (attribute RandomReflection 0x91d3d457), a 16³ texture of random directions made at start-up (0x181204200).
- **The buffer** (0x1811eac10, after the depth prepass, before ambient occlusion and the opaque layers): "ParticleShadowBuffer" RGBA8 at the view's size and
  "ParticleShadowBufferScaled" at size >> 2 (r_particle_shadows_cast_on_particles_scale 1).
  1. "ParticleShadowsCollectParticle": the scaled one, cleared to (1, 0, 1, 0), the renderers in their draw order.
  2. "Upscale Particle Shadow": upsample.vfx, linear, clamped.
  3. "ParticleShadowsCollectWorld": deferred_particle_shadows.vfx over the opaque depth, blue only.
  4. "ParticleShadowDenoiseBlurX" / "Y": denoise_blur, S_BOX_KERNEL 2, g_flBlurZThresh 0.002, through "ParticleShadowTemp". The client runs the compute
     program (r_particle_shadows_compute 0x1825f0158); the pixel program is the same sum.
- **Who reads it**: sprites `g_tParticleShadow.x`; the world's lit programs `min(sun shadow, buffer.z)` (PerViewConstantBufferCsgo_t +88, or
  g_tParticleShadowBuffer in csgo_water_fancy). csgo_static_overlay and csgo_unlitgeneric do not.
- **[browser]**
  - The opaque depth of step 3 is drawn from the map's kept Depth-mode draws (`drawPrepassDepth`), as this renderer has no prepass for all draws.
    It takes what the prepass takes: draws with flag 1 of IS_OPAQUE objects without NO_Z_PREPASS, casting shadows or not (client 0x181205430,
    0x1811d80a0; scenesystem 0x1800d2620, 0x1800d40f0). An object with csgo_weapon or csgo_character alpha-tested is not in the prepass, so in Hammer too
    it takes the particle shadow of what lies behind it. Alpha-tested draws use the shadow views' Depth program, not the prepass's own
    (D_ALPHA_TEST_PREPASS): the two may differ at the texels of the edge.
  - The targets hold their rows from the top, as Valve's memory does; the programs' y is not turned.
  - The random directions are not compressed (the client makes them DXT1).
  - The programs that read the buffer are a view mode of their own, on while the map has such a renderer and the view a shadowed sun. A program with 16
    samplers already gives the buffer up first (`sampler-plan.ts`): its surfaces take no particle shadow.
- **What a shadow view builds** [D 2026-12-25]: its own sprites. Slot 37 (0x1802ceb40) writes the instances inside the draw, for the view it is given
  (param_2[1], from 0x180042780); its cache is taken only for the same view and frame (0x1800371d0). So the camera bias and the sort go by that view's
  origin (view +0x10) and the visibility inputs by its origin and forward (+0x194, 0x1802c2450): the light's, per cascade. The proxy's visible fraction is the
  main view's: the shadow view copies its parent's query handle (+0x5148, scenesystem 0x1800eb360 @ line 184; 0x181216b40 passes -1, so no key is mixed in).
  Port: `SpriteRenderer.shadowInstances`. [browser] Without a bias and inputs only the sort differs, which a depth map does not show, so the main
  view's instances are drawn.
- **Size cull** [D 2026-12-25]: r_size_cull_threshold_shadow (0x1825f0628, 7) is read at 0x181216d7f for each shadow view and given to its vf 0x1f8 (scenesystem
  0x1801226f0: +0x5724 = 0.07, no fade). The object walker 0x1800f0460 has no exception for particles: the effect's one scene object (its root's
  box) is left out of a cascade when its box's diagonal is 7 % of the cascade's width or less. Port: `boxKept`.
- **Where they are missing**:
  - The Particle Editor's preview draws them (`features/toolscene-shadows`, PET_LIGHTING.md §9d), on the ground, the preview model and the effect's own models, cables and
    sprites. ModelDoc's preview shows no particles here. In Hammer both draw these shadows [D 2026-12-25]: both ask for the "Tools" pipeline, which gameinfo maps to "CSGO" (0x1811dd410), and
    nothing sets ParticleShadows 0xd43f17b0 (its only use in the modules here is the client's read, default on). PET's key light casts shadows
    (PET_LIGHTING.md §3); in ModelDoc it takes a preview map whose sun does. **Draw Shadows off does not
    stop them**: pet 0x1803f2dc0 and its twin modeldoc_editor 0x180b50ab0 set drawshadows (0x958fd22c) to 0, but the one reader is the reflection view builder (scenesystem 0x1800ec0a5 and
    0x1800ecbf0, one function), so the sun's cascades and the particle shadows stay.
  - The asset browser's particle preview draws them like the Particle Editor's (`particle-sim/components/ParticleSimScene.tsx`).
  - Thumbnails: `models/thumb-csm.ts` has the sun's cascades, but no particle shadow pass runs there.

### 5.3 Moment-based passes and mixed resolution [D] (2026-12-25, client and particles 20261124)

**Which views.** 0x18120aa80 fills the view's settings: +0x1cb = r_csgo_mboit (0x1825f0218, 1) and either (+0x1cc, attribute 0xaf8c0cb3, 1 when nothing
sets it, and not +0x1c7) or +0x1ca. +0x1cc falls to 0 with 0x9fa9a71, 0x525283e5 or 0x7de7125; hammer sets only the last, for view type 5 (0x18017493b), and no
other tool dll holds one of those attributes. So Hammer's 3D view, the Particle Editor, ModelDoc and the asset preview (all "Tools", which gameinfo
maps to "CSGO") draw their translucent layers as **moment-based order-independent transparency (MBOIT)**, near mixed-resolution particles at half size.
`bilateral_upsample`, the layer "Low Res Particles" (0x1811e8cf0) and D_MIXED_RESOLUTION_COLOR_SLICES belong to the branch taken only when
+0x1cb is 0 (0x1811e06fc..0x1811e0be2): never here. Orthographic views: below.

**Which layer** (particles 0x1802be8d0, called at 0x1802c7534). With m_bUseMixedResolutionRendering (+0x23f2): the middle of the collection's bounds
(+0x210..+0x224), its distance along the view direction. Beyond r_particle_mixed_resolution_viewstart (0x18065bc38, **500**) the slice is -1, else
distance / (500 / slices) as an integer, 0..slices - 1. Slices: gameinfo "Particles/MixedResoluion/Slices" (its spelling), which csgo's has not: **8**.
Layer attribute 0x2789d38a (0x1811e6690) 1, the full-size layer, draws only slice -1; 2, the half-size one, only the others. So **near** effects draw
at half size and far ones at full size; the number of the slice is not used otherwise. Without the option: the full-size layer.

**Targets** (0x1811f70b0; formats 0x181d279d8 by rendersystemdx11's 0x18042d470, whose first row is format -1): B0 R32F, B RG32F, B_EXTRA RGBA32F, OUTPUT RGBA16F, all
cleared to 0, at the view's size and at half of it (r_csgo_mixed_resolution_particles_scale 2, integer division).

| step | client | what |
| --- | --- | --- |
| depth | 0x1811ef150, 0x1811e8fb0 | the scene's depth to one sample (farthest), then the farthest of 2 x 2 for the half size |
| pass 1, full then half | 0x1811df2d7.. | D_MBOIT_PASS1: absorbance -ln(1 - alpha), and its products with z..z^6, z = the log depth from near to far in -1..1; One / One |
| Upscale (2), Downsample | 0x1811e6920, 0x1811e4e10 | the half moments added to the full ones (joint bilateral by depth), the sum copied back (bilinear) |
| pass 2, full then half | | D_MBOIT_PASS2: colour times what the moments let through to that depth; One / One |
| Upscale (2) | 0x1811e3a60 | the half output added to the full one, same filter |
| final | 0x1811e5280 | rgb = C (1 - e^-B0) / (A + 1e-5), alpha 1 - e^-B0; One / InvSrcAlpha over the scene, no depth test |

- So the composite comes **after all translucent draws**, not between sorted ones. Every renderer's own blend is gone: both combos store One / One.
- PerViewConstantBufferCsgo_t (0x181202c70): 0x24c the scale (1 / 2), 0x250 r_csgo_mboit_overestimation 0.01, 0x254 r_csgo_mboit_bias 5e-6, 0x258 1 / scale, 0x25c and
  0x260 ln of near and far.
- Fog is in the spritecard programs of both passes; tone mapping and bloom follow in the post chain. Depth feathering reads the depth of the layer (half size there).
- "GameOverlay Particles" draw after the composite; bloom-only and water-only renderers have layers of their own (§22).
- spritecard allows neither combo with S_OPAQUE.

**What goes into the passes** [D] (client 20261124; 2026-12-25). The full-size layers "Static / Dynamic - MBOIT Pass %d" (0x1811f35f0, 0x1811e80d0, built by 0x1811f2e40)
want the object flag 2 (translucent), leave out 0x6000000000400 (0x400: "GameOverlay Particles"; the other two: player entities), and take the static flag
0x1000000000 or its absence. They set D_OPAQUE_FADE 1. Nothing asks whether the material's program knows D_MBOIT_*, but the shader must have the layers' **mode** (below). The half-size layer (0x1811e6690) wants 0x1002, and only particles.dll 0x18001d26c sets 0x1000.

| kind | where | how |
|---|---|---|
| csgo_glass, csgo_effects, csgo_complex, csgo_character, csgo_vertexlitgeneric, csgo_lightmappedgeneric (S_TRANSLUCENT), csgo_simple (opaque fade), csgo_unlitgeneric (S_BLEND_MODE 1, 4), generic, luminaire, spritecard (not S_OPAQUE) | in the passes | D_MBOIT_PASS1 / PASS2, One / One |
| csgo_beachfoam, csgo_weapon, cables, grasstile, csgo_unlitgeneric Mod2x / Multiply / ModThenAdd (their rule clears the combos) | in the passes | the ordinary program with its own blend state: its red goes into the absorbance in pass 1, its colour into the colours in pass 2. The targets start at 0, so a multiplying material shows nothing |
| csgo_refract, core's refract | in no layer | modes CsgoForward / Forward and Refractions, no ToolsVis: not drawn in a tool view. solidcolor, visualize_nav and simple_water have no ToolsVis either |
| tools_generic, tools_textured_unlit, texture_generator_render_unlit, csgo_volume_viewer | "ToolsUtil Translucent" | mode ToolsUtil only: own program and blend over the picture, after the composite, the water, the decals on translucents and "GameOverlay Particles", before the bloom |
| tools_grid, tools_wireframe, visualize_cloth | in the passes and in "ToolsUtil Translucent" | modes ToolsVis and ToolsUtil both (materials/tools/tools_navarea.vmat) |
| C_OP_RenderModels, mixed resolution or not | full-size layer | 0x1802be8d0, the mixed gate, is called by the sprite type's draw only |
| map overlays | before (0x1811f27c0) | opaque list |
| projected decals | before (0x1811d94f0 -> 0x1811d7300), on the opaque depth; again after the composite on translucent **static** surfaces: "Decals Translucent Depth" 0x1811d1510 wants 0x1000000002, D_MBOIT_PASS2 with the moments (0x18121b0e0), r_csgo_render_decals_on_translucent 1 | |
| water | its depth before (0x1811f5b40), its colour after, with the composite over it in its own program (0x1811f5d80) | drawing it first and the composite over it gives the same image |
| helpers, gizmos, grid, tool draws | after the post chain (0x181444fc0, 0x181444970, 0x181444c20) | |
| tool-material brushes (toolsclip, toolstrigger ...: generic.vfx) | in the passes, they are translucent objects of the world | D_MBOIT_PASS1 / PASS2 |

**The mode** [D]. A layer names one mode. CMaterial2::GetMode (materialsystem2 0x18000b8d0) gives null for a mode the shader has not, SetRenderStateForMode (0x180037400) then returns false, and the
draw is left out (scenesystem 0x180080d00). Client 0x181204b40 picks the mode of the forward and MBOIT layers: **ToolsVis** when the view flags have bit 1, whatever the vis mode. Hammer sets 0x12 on
its views (0x180173d60, vf 0xc0; scenesystem 0x18011cda0), assetpreview and toolscenenodes set 2. The same bit (view settings +0x1c1) adds the ToolsUtil layers of 0x1811dd410. Port: `config/shader-layers.ts`.

Static: scene object flag 0x1000000000 from the node's vf116 (hammer 20261124 0x18085f635, 0x1808f95f1): a mesh unless its parent is an entity whose class is no SolidClass
(CMapMesh::vf116 20261112 0x1809a35d0), an entity whose class has has_static_mesh, a smart prop.

**The path is on in Hammer, second route** [D]. 0x18120aa80 writes the view settings: +0x1cc = attribute 0xaf8c0cb3, 1 when absent, off with +0x1c9 (0x525283e5), +0x1c8 (0x9fa9a71) or
+0x1bd (0x7de7125, or convar 0x1825f0028); +0x1cb = r_csgo_mboit (0x1825f0218, default 1) under them. As an immediate 0xaf8c0cb3 is in client.dll only, among all DLLs of tools/re/binaries; 0x7de7125 in client,
scenesystem 0x1800bad2f and hammer 0x18017493b, there for draw mode 5 only. The string r_csgo_mboit is in client.dll only. hammer 0x1801773f0, which writes the view attributes, sets none of them; the only shipped
file that names the convar is `cfg/perftest.cfg`, run by hand.

**2D views** [D]: SetupRenderLayers 0x180173d60 runs the same pipeline for them, so they have the passes. The log depth is the distance along the view direction, which an orthographic camera has too.

**Overdraw** [D]: 0x181204b40 gives the layers the ToolsShadingComplexity mode (attribute 0x7014d059), the passes' too. Its programs have no D_MBOIT_*, so each surface adds 0.075 to the absorbance
and its (0.075, 0.15, 0.3) to the colours.

**Port** (`features/mboit`): `moment-pass.ts` keeps back a view's translucent draws and runs the steps at the end of its scene (`map-post/view-post.ts`,
`toolscene-post/tool-scene-pipeline.ts`, `models/thumb-post.ts`) or before its first overlay draw, then the ToolsUtil draws; `mixed-layers.ts` the slice, `moment-looks.ts` spritecard's two programs, `surface-twins.ts` those of the CS2
materials, `moment-quads.ts` the full-screen steps. `map-post/translucent-watch.ts` turns a map view's linear target on while it shows a translucent. `decals/translucent-faces.ts` splits a decal's surfaces. A browser without
EXT_float_blend keeps the sorted draws, as does a material until its two programs have linked.

Differences left, each to be known when a picture is compared:

- [I: the depth is sample 0 or the driver's choice, not the farthest sample: WebGL has no read of a multisampled depth]. Edges of solids only.
- [browser] A decal shows on every translucent pane in its box, weighed by what lies before each; Hammer's depth pass keeps the nearest pane alone.

**C_OP_RenderProjected on translucents** [D]: 0x180b7f300 gives its decal to 0x180b1e660, which makes it with g_pMeshSystem vf 0x80, the call that makes an env_decal's; 0x1811d7300 builds both decal
runs from one function and one list, so a particle's decal takes part in the second run too. Port: `particle-render/projected-glass.ts` (a second object on the static translucent surfaces of a map
view); the first object leaves translucent surfaces out. In a tool scene no object is static (pet, modeldoc_editor and assetpreview have no immediate 0x1000000000; toolscenenodes sets it by a map node's
vf116 only, 0x1801c65f7, 0x180293527), so its translucent surfaces take none.

**The exposure meter** (browser only: Hammer measures the picture it has) runs the passes in its second draw when the view's post chain runs (`tonemap/view-meter.ts`).

**The planes of a 2D view** [D]: near = NearPlane (10), far = 56755.84, the camera half of that behind the plane through the world origin (hammer 0x18016e650, 0x181422890, 0x180171540). The port's 2D
camera is that one now (`workplane/view-orient.ts`, `viewport/components/ViewController.tsx`): the log depth, the direction to the eye and the clip range follow. It stood 20,000 units behind the work
plane's origin before, with planes at 1 and 100,000: geometry more than 20,000 units nearer than that plane was cut off.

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
- A sequence without frames reads memory nobody wrote: 0x180065e70 takes 1024 × 0x48 bytes from the heap and writes none of them, 0x1800668f0
  reads them. The port gives zeros and a total time of 1. A frame without images reads through a null pointer (a crash): a zero box here.
- All of this is rendersystemdx11, what Hammer runs.

### 6.1 Sequence remap

The sheet data vfn 0x278 returns (rendersystemdx11 0x180031c40) is built by the texture loader 0x180067c00
(texturebase.cpp) from the SHEET extra data (type 2): +0 int count, +8 int* remap, then a copy of the SHEET block at
+0x38. Ids first (0x180067c00): a sequence not named "CDmeSheetSequence" (stricmp) gets atoi(name) if the name is all
digits, else −1. Then 0x180067810, in array order skipping −1: grow to id + 1 with −1 holes, remap[id] = array index
(last duplicate wins). particles.dll maps `(uint)v < count ? max(remap[v], 0) : 0`; the index is the atlas'
sequence index. An empty name counts as all digits (V_isdigit_str, tier0 0x18000c4d0) and V_atoi (0x18000a8e0) gives 0.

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
| 0x7c / 0x88 | TEXCOORD9 / 10 | the particle's NORMAL in both with m_nOrientationType 3 (the writer 0x18032a570, 0x18032ab29; the same layout otherwise; 8 shipped systems); not written by the fast writer |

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

**The bytes [D]** (2026-12-24, 20261124). A colour byte is the low byte of (value · 255 + 2^23) (0x18034b984): to the
nearest, wrapping, no clamp. The alpha is clamp(ALPHA · alpha2 · visibility alpha, 0, 1) · 255 the same way. A crop
field's byte is trunc(clamp(value · **0.5**, 0, 1) · 255) (0x18034bf3d, 0x18032b89a), 0 without the field. 1 / |d| is
`rcpps` alone, no Newton step (0x18034bda2). A radius scale below 0 counts as 1 (0x1802d60a0).
The other builders: 0x18034d200 and 0x18034f100 differ in the animation time; 0x180345570, 0x1803474b0 and 0x180349430 add the sort
key; 0x18034a290 and its five siblings read between the last two steps (the port gives them `drawnValues`). TRAIL_LENGTH starts at 0.1
(0x18003b690, `constant-defaults.ts`).
Check: `trail-records.test.ts`, builder and writer run in unicorn, every record byte equal for all 13 blend types.

## 9. Standard lights (C_OP_RenderStandardLight)

Draw 0x1802ee500, slots vf 0x128 0x1802f0020; the light goes to the query's vf 0x110 (PET 0x1803ed130, Hammer 0x1807f6790 → client
0x180b7f5c0 → scenesystem vf 0x130). `standard-light.ts`, `light-renderer.ts`. **[D]** (2026-12-24, 20261124; was ZE Browser's reverse of
older dlls.)

- Every live particle with intensity > 0, a radius and an alpha is a light, up to m_nMaxAllowed, in a slot that goes by the particle's id; a
  slot keeps its light while its particle lives. Colour = the blended bytes, sRGB-decoded, × intensity × alpha × the light style's
  colour (query vf 0x308 / 0x310: Hammer 0x1807f2d20 the style of light_styles.vdata, PET 0x1803ea130 always 1, 1, 1); range = radius ×
  m_flRadiusMultiplier.
- OLD attenuation: q = 1 − linearity, l = linearity, colour × (q·10000 + l·100 + c), FX lights at linearity 1 and diffuse only; NEW: fitted
  through the 50% and 0% distances. Without a constant term the range is cut where lum709(colour) · atten = 0.001.
- It becomes a barn light (scenesystem 0x1801a1460 → 0x1804a3ce0): 1/d² falloff matched at m = 0.15 R (k = m² / (q m² + l m + c), colour × k),
  faded over the last quarter (fade = (R / (R − s), 1 / (s − R)), s = 0.75 R).
- A spot light has its cones. A capsule draws as a point light: its segment and flag (description +0xb0, +0x7b) reach only the object's
  bounds (0x1803773c0), the conversion reads neither. Specular off sets bit 0 of m13 (0x1801b1b8a).

**The barn record** (480 bytes, `g_BarnLights`, read by spritecard's light loop): m0 = world → box (x / y in −1..1,
z in 0..1 for the inside test), m2 = (position, w = size² = 1; the falloff is w / max(d², w)), m3 = (fade x, fade y,
near fade, far fade), m4 = colour (w 0: the barn-door mask from m9), m5 = orientation quaternion, m6 = (cone
offset, cone scale, capsule length: the cone term saturate(m6.x + m6.y · dot) is 1 for (1, 0)), m9 = the mask's
edges, m15 (mat4x3) = an extra box (zero passes). m0 for a point light [D]: 0x1804a3ce0 type 1's box, ±R across and
2R deep round the light (`lib/lights/scene-light-desc.ts` `pointDesc`, bit-exact in unicorn).

**Browser**: `light-renderer.ts` hands each frame's lights to `toolscene-lighting/background-map.ts`
(setParticleLights); `lighting-images.ts` writes them after the rig's directional barns (64 records in all, the
browser's block; `map-lights/light-binning.ts`). The cookie, fog and bounce fields of this
class change nothing there: no fog volume, no traced bounce. The shadows of m_bCastShadows: PET_LIGHTING.md §9e. In a map view
the lights are the map scene's, shadows included: LIGHTS.md §16.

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

## 11. Lights at control points (C_OP_ControlpointLight)

An operator, not a renderer: up to four lights at control points write the particles' colour (`particle-sim/`
control-point-light, falloff-light; the light 0x180376e70). It lights only its own particles, in every view that shows
them. Checked against the dll in unicorn: `tools/re/particles/cp_light_emu.py`, bit for bit.

## 12. Models (C_OP_RenderModels)

Update 0x1802e16e0, per-particle block 0x1802e2b20, new particles 0x1802e5aa0, context init 0x1802e0670. `model-draws.ts`
gives each particle's model, transform, colour and animation values (`render_models_emu.py`, bit for bit);
`model-renderer.ts` makes one object per particle and model draw, on the model's shared geometry, with the tool scene's or
the map view's materials (`model-materials.ts`).

- In the particles' own pass (context +0x69): never with m_bDoNotDrawInParticlePass; from the start with
  m_bForceDrawInterlevedWithSiblings, the bloom or water pass flags, VisibilityInputs.m_nCPin ≥ 0 or
  m_flRadiusScaleFOVBase > 0; else for good once one of the first four particles' alphas is below 1.
- m_ActivityName names nothing: the map view's query has none (0x180664c60), a tool scene's (0x1803ea170) only with the gameinfo's
  ToolsEnvironment / SupportsActivities, which CS2 has not.
- m_modelInput (0x1800a1200, 5 systems) gives a model only on a point that carries an object (entry +0x60) or a model handle (+0x88): a
  particle's, or PET's preview model on an attached point (vf 0xe8 0x1803eba80 names that object). In a map view no point has one.
- m_nLOD (1 system): the wrapper's +0x54 (scenesystem 0x18017c070), used below 8 (0x18017c43d). m_bAllowApproximateTransforms 0x1802e4c10
  (`approx-transform.ts`).
- **In the particles' pass** the draws belong to the layer "Translucent Forward" (client 0x1811f2e40; `materials/translucent-layer.ts`): it sets
  D_OPAQUE_FADE 1 (0x1811f302a), so an opaque material fades by dropped samples, not by blending; its depth is read-only (0x180125394 →
  scenesystem 0x1800eef30 → rendersystemdx11 0x18001f873); an alpha-tested material has no depth prepass there (object flag bit 29, client
  0x181205430) and shows nothing. Order (0x1802e6630): the opaque draws, the depth copies, the translucent ones.
- The draw's alpha byte is round(alpha · 255), half to even, × the draw record's own alpha (scenesystem 0x18007d7c0, 0x18049c8d0). The asset
  server does not give a record's own alpha; the port takes 1.

**The points models carry** (`model-points.ts`) **[D]**. A renderer's update (vf 0x180) is part of every step (0x1800474a0: after the
operators, before the children's frames and before the points are saved), so it runs in the simulation, drawn or not. With an operator
that answers vf 0x128 (collection +0x8c0 bit 0x20) each particle, hidden ones too, goes through 0x1802e1080: for each point of the
operator that this collection set to this particle's id, first the record of boxes (0x18004eaf0, the bones with m_bSkin), then with
m_bAttachment the point's place and axes from the attachment (0x18037ca30, 0x18037e890).

- The object is made at the end of the particle's first step, so that step's operator puts none on the point: the boxes come from the
  host, but the attachment moves the point already.
- The particle's model (attribute 25) is the first C_OP_RenderModels' object.
- An attachment's matrix is 0x18037e180 (`attachment-matrix.ts`; a model's record holds three bones), the weights meshsystem 0x18001b620's.
- The bones (scenesystem 0x18017d6d0, 0x1804b4890) are worked out for flags in 0x538 and their parents; every other bone keeps the
  bind pose on the matrix the scene object was **made** with, and does not follow it. The making (0x18017c190 → mesh system vf 0xa0 →
  meshsystem 0x1800265d0, 0x18003a2e0, 0x18003a190) fills all bones; later only the bones asked for are written (0x1804b5080). The object is
  made in the first update, after the particle's matrix was set (particles 0x1802e2b20: vf 0x88, then vf 0xa8; the wrapper's own creation
  0x1802e5aa0 runs no update), and again when its model, its type or one of the wrapper's +0x120, +0x128, +0x138 changes (0x18017afd0,
  byte +0x142). `model-object.ts` `bindWorld`; `bind-world.vectors.json` is 0x18003a2e0 run in unicorn.
- An object that is not animated answers no bones (vf 0xb8, 0x18017ce00), so 0x1802e1080 leaves its points alone. A child
  system's point is answered by it: PARTICLE_SIM.md, "An unanimated particle model's boxes".
- The hitbox set is 0x18004d7f0's: the
  first of that name in the meshes shown, no name the first of all, else "default".
- Render bounds: the sequence's (0x1804afd00), turned (0x18049bfb0) and out to whole units (0x1800d5410), about the object's place.

Checks: `model_points_emu.py` with `scene_model_emu.py` (scenesystem's own code for the bones and bounds): 6,400 cases over 4 seeds, every
bit equal (1,600 attachment matrices, 1,600 bounds, 3,200 particles with 3,982 points filled and 1,407 moved);
`model-points.vectors.json` keeps a few. The order in the step: `model-steps.test.ts`.

[browser] The views' renderers of one system share the step's values and objects: the first that has its models in runs it. No point is
written before the models, their parts (`/modelparts`) and the sequences the particles can play (`shown-sequences.ts`) are in.

m_MaterialVars are float4 attributes on the model's draw, by name (`material-variables.ts`), read by the material's dynamic
expressions (materialsystem2_20261124.dll 0x18009cae0, op 0x19: the draw's vectors, then its integers, then textures). An
expression that asks for a name nobody set fails, and the parameter keeps its stored value (0x18009ddce, 0x18002c0d9). A
shader variable with an expression of its own (sources `__Expression__`, `__SetByArtistAndExpression__`, 0x18002d6b1) works on
the parameter's dynamic value (0x18009dd6e), not instead of it. Of the 32 shipped systems with variables one draws with a
material that reads its own: `ui_annotation_stand_here` (`annotate_feet.vmat`, `g_vColorTint = $COLOR`); the `$ALPHA` of the
others is read by none of their materials.

**[D] The size cull does nothing in Hammer's views.** m_nSizeCullBloat goes into bits 2-3 of the object's byte +0x9a (0x1802dbb37) and picks 1, 1.5, 2 or 4
(scenesystem 0x1805ee870), by which 0x1800f0748 multiplies the object's size on the screen before it compares it with the view's threshold (+0x5724, +0x572c).
That threshold is 0 in every view of Hammer and its tool scenes (SMART_PROPS_HAMMER.md, "Size thresholds"; no call of the setters vf 0x1f8 / 0x200 with a
float in toolscenenodes, pet, modeldoc_editor or modeldoc_utils is on a view). Only a sun cascade has one, so it counts for the shadows below. m_bAcceptsDecals
off sets DOES_NOT_ACCEPT_DECALS (bit 33, 0x1802e0e49), m_bDisableShadows leaves CAST_SHADOWS_ENABLED (bit 38) out (0x1802e5c23).

Their shadows: PET_LIGHTING.md §9d in a tool scene, LIGHTS.md §8 in a map view. **[O]** body
groups set by animation events (scenesystem 0x18017c4b0: AE_CL_ENABLE_BODYGROUP, AE_CL_DISABLE_BODYGROUP, AE_BODYGROUP_SET_VALUE; none of the
25 animated particle models has one); wireframe views show no particle models. [browser] animated models are never frustum-culled.

## 13. Omni2 lights (C_OP_RenderOmni2Light)

Draw 0x1802f10a0: every particle is a light of the scene, given to the query's vf 0x120 (PET 0x1803ecff0, Hammer
0x1807f5e30, both to client 0x180b7edf0). m_nBrightnessUnit 0 = candelas, 1 = lumens (over the solid angle).
`omni2-light.ts` builds the 300-byte light descriptions, `omni2-inputs.ts` the slots by particle id. Checked with
`omni2_light_emu.py`: bit for bit, a barn's matrices and solid angle in float (`barn-light-f32.ts`: 0x18037aac0, 0x18036a0a0, 0x180378de0).

- The cookie (4 systems, `c4_bomb_led_cookie`) is the light's own (0x1802f0668, vf 0x1f8 0x1800c53b0), read as a sphere unless m_bSphericalCookie is
  off or the light is a barn (0x1802f1a2f; `toolscene-lighting/tool-cookies.ts`).
- A barn whose matrix has no inverse (a range or a near size past 1e6): 0x18036a0a0 returns 0 before it writes, 0x180378840 goes on with
  the caller's stack (0x1802f10a0's local +0x40). No light here.
- The styles as in §9. The sphere's radius is its luminaire's (0x180379e60), which the ToolsVis programs draw (`tools-vis-lights.ts`, TOOLS_VIS.md "Lit views").

m_bCastShadows, m_bFog and m_bDynamicBounce are set by none of the 5 shipped systems; the last two draw nothing more in a tool scene, the first gives shadows (PET_LIGHTING.md §9e). In a map view the lights
are the map scene's (LIGHTS.md §16). At most 64 lights fit the preview's cull words.

## 14. Projected decals (C_OP_RenderProjected)

Update 0x1802ea5e0. Hammer's and PET's queries (vf 0xf0: 0x1807f6640, 0x1803ed100) pass each description to the client
(ToolService 0x1801f9e70 → client 0x180b7f300, deleted by 0x180b618e0), which keeps a projected decal in the view's own
scene world: it **does draw** in Hammer and in PET, on whatever is opaque in its box.

- Nothing without materials. Material = m_vecProjectedMaterials[clamp((int)m_flMaterialSelection)]; 12 of the 26 game
  records still say m_hProjectedMaterial, a name this dll does not contain, so they draw nothing in the game either.
- radius = particle radius · m_flRadiusScale; ≤ 0 deletes the decal. Turn = −(roll · m_flRollScale).
- Angles (0, −180, 0), or with m_bOrientToNormal 0x18035d720 of (normalize(ref × n), n), ref (0,1,0), or (1,0,0) when
  n.y > 0.99.
- Colour: the cables' blend on the bytes (0x1800a0720), alpha2 · alpha a byte before m_flAlphaScale.
- The box (client 0x180b1e660): columns of angles · turn about Z; X and Y by 2 · radius, Z by max − min depth, **centred on
  the particle**: only the depths' difference counts (∓radius without m_bEnableProjectedDepthControls).
- m_MaterialVars become attributes of the decal, scalars then vectors. csgo_projected_decals reads one,
  `$particle_age` (0x38c7fbae → g_flDecalAgeTimer, F_BLOOD_AGING). It reads neither 0x9f9fe13a (attribute 13) nor
  0x2238ea95, which the client and the update also set.

`projected-draws.ts` is bit-exact with both dlls (`projected_emu.py`); `projected-renderer.ts` draws the material's program on
the surfaces clipped to the box, as DECALS.md §3 does for env_decal. `decal-surfaces.ts` gives the surfaces: a map's meshes
and models, PET's ground plane and preview model, nothing in a thumbnail. In PET's linear target Mod2X and Liquid blend
directly. The geometry is cut again only when the box or a surface in it changes: a decal whose radius grows is cut every
frame.

The project on world / characters / water flags do nothing in CS2 **[D]**: 0x180b7f300 stores them with the setters 0x180b15d70,
0x180b15d50 and 0x180b15d60 at the decal's +0x58..+0x5a (object 0x180ae3ef0, 0x88 bytes); the description 0x180b1e660 hands the scene
system leaves them out, and no code of the class (0x180ad0000..0x180b90000, every byte access scanned) reads +0x59 or +0x5a. 24 of
the 26 game records set m_bProjectWater to false; water takes no decal all the same, as it is not opaque.

**[O]** sheet animation (no CS2 decal material has a sheet); decals on particles' own models.

## 15. Nothing in the picture, and what is not drawn

- C_OP_RenderSound (0x1802f7970, stop 0x1802f7880): the query's vf 0x160, a bare `ret` in Hammer (0x180070df0). Listed as
  handled (`silent-renderer.ts`). PET's query (0x1803ed120 → 0x1805c4160) queues the sound event; 0x1805c3c90 starts it, gives it "position" and
  "control_point" each frame and stops it (vf 0x78) unless m_bSuppressStopSoundEvent; 0x1805c3b10 stops all. The renderer keeps 16 slots by particle
  id (0x1802f7970). **[O]** So Hammer's Particle Editor plays these sounds and this preview does not. What it would need:

| system | event | stack |
| --- | --- | --- |
| ambient_fx/ambient_sparks_core | overpass.Inside.Sparks (one of 7 files) | csgo_mega |
| explosions_fx/c4_timer_light_dropped | C4.LightFlash | csgo_mega |
| explosions_fx/explosion_hegrenade_water_column | Water.HEGrenade.Splash (one of 3 files) | csgo_mega |
| ui/hud/ui_mvp_winner_alt_c | Music.MVPAnthem.juelz_01 (one file) | csgo_music |

  (all of the 2,622 shipped systems that have the class). From soundsystem.dll (the game folder's, 2026-12-17; disassembled, not in the Ghidra
  project) pet.dll calls the interface SoundOpSystem001, table 0x1804ab408: start vf 0x68 0x1801d23a0 → 0x1801c1fc0 (finds the event, "Unable to find
  soundevent" when there is none), parameters vf 0x110 0x1801d2ae0 → 0x1801c41e0 (into the stack's "public" operator), stop vf 0x78 0x1801d2430, stop
  all vf 0x90 0x1801d2510 → 0x1801c30a0, each frame vf 0x310 0x1801db220 and vf 0x318 0x1801db1e0. What is heard is then decided by the stack
  (soundstacks/soundstacks_csgo_mega.vsndstck: 198 operators of 57 kinds; soundstacks_csgo_music.vsndstck: 93 of 34): the file picked, volume and pitch
  with their random part, the distance, time and fade curves, delay, blocking and instance limits, occlusion and reverb (Steam Audio), the mix
  groups and the voice graph. None of these operators is read or ported, and a file at full volume without them would be another sound than
  Hammer's, so nothing plays.

The query is the host's (IParticleSystemQuery): Hammer's map view 0x181753638, Hammer's tool scenes 0x181a42b10, assetpreview.dll 0x180c20b00,
PET 0x18069d540 (vtables, dlls of 20261124). In all four these renderers draw nothing. **[D]**

| class | draw | asks for | answer |
| --- | --- | --- | --- |
| C_OP_RenderScreenShake | 0x1802f6ce0 | vf 0x180, 0x188 | bare `ret`: Hammer 0x180070df0, assetpreview 0x180018460, PET 0x180012510 |
| C_OP_RenderPostProcessing | 0x1802f70b0 | vf 0x130, 0x138, 0x140 | returns 0 (0x180070e00, 0x18001a100, 0x18001bf70) and bare `ret`s |
| C_OP_GameLiquidSpill | 0x1802f6a40 | vf 0x1e8 | the same |
| C_OP_RenderDeferredLight | 0x1802ecbd0 | vf 0x100, 0x108 | engine2 CToolService vf 0x128 (0x1801f9eb0) → CSource2Client vf 0x348 (client.dll 0x180b7f0b0), which returns 0: there is never a light |
| C_OP_RenderVolumetricEmitter | 0x1802fa640, events 0x1802f8240 | vf 0x148, 0x150, 0x2c8 | map view: `ret`, and 0x1807f2b50 answers no. Tool scenes pass both on to a smoke object that vf 0x2c8 (0x18146c6d0) asks of the client's tool simulation API: CSource2Client vf 0x470 (0x180b6b790) → CToolClientSimulationAPI vf 0x30 (0x180bf3070), which gives a null pointer |
| C_OP_CreateParticleSystemRenderer | event 0x1803049d0 | vf 0x2d8 | bare `ret` |
| C_OP_GameDecalRenderer | event 0x180301930 | vf 0x2d0 | bare `ret` |
| C_OP_WaterImpulseRenderer | event 0x180303070 | vf 0x2e8 | bare `ret` |
| C_OP_RenderClientPhysicsImpulse | new particles 0x1803007e0 | vf 0x2c0 | bare `ret` |
| C_OP_RenderClothForce | 0x1802f6720 | vf 0x170, 0x178 | bare `ret` |
| C_OP_RenderTreeShake | 0x1802fe140 | vf 0x1d8, 60 times a second at most | bare `ret`; it writes no particle |
| C_OP_RenderFlattenGrass | 0x1802fdab0 | vf 0x1d0 | bare `ret` |
| C_OP_RenderVRHapticEvent | 0x1802ff410 | nobody: it evaluates m_flAmplitude and drops it | |
| C_OP_RenderText | 0x1802fe6c0, 0x1802fe7d0 | the root collection's text (+0x938, +0x940) | empty: only collection vf 0x2d0 (0x1800472b0) sets it, and no host calls that; the draw returns at 0x1802fe7f8 |
| C_OP_RenderStatusEffect, -Citadel, -Tf | vf 0x168, 0x170: 0x1802fbb60, 0x1802fbca0; 0x1802fc680, 0x1802fc7c0; 0x1802fd070, 0x1802fd1b0 | attributes for a model the host draws | asked for through collection vf 0x1a0, 0x1a8 (0x18003f170, 0x18003f240), which no host calls (§18) |

All of these are in `SILENT_RENDERERS` (`renderer-classes.ts`): handled, no object is made. The query's bare `ret`s are 0x180070df0 in
both of Hammer's, 0x180018460 in assetpreview and 0x180012510 in PET. An input that varies at random still takes numbers of the thread's stream there; the port draws none.

Two leave something behind that other functions can read, so that part is ported, in the step (vf 0x180 runs after the operators, 0x180048287; `renderer-parts.ts`).
C_OP_RenderFlattenGrass (`flatten-grass.ts`) adds the square of each step's way to the scratch float and starts at 0 again from 256 on (`grass_emu.py`,
300 cases on each of three seeds). ScreenShake writes 1
into the scratch float (attribute 18) of each particle it has shaken, if amplitude, frequency and radius are not 0 (the duration is not
asked), and a particle with 1 there is not shaken again (`screen-shake.ts`).

## 16. Implicit surfaces (C_OP_RenderGpuImplicit)

Vtable 0x18052a088, draw 0x1802ddb70: one surface round all the particles, meshed on the GPU every frame. Each particle adds
1 − 22/9 u + 17/9 u² − 4/9 u³ to a field (u = squared distance / squared radius, nothing past the radius); the surface is
where the field is the threshold. The manager (0x18065b3b8, set up by 0x180010d80) holds the buffers and the lookup tables.

| step | dll | port |
| --- | --- | --- |
| inputs, order, radii | 0x1802ddb70, 0x1800238b0 | `implicit-inputs.ts` |
| columns and bricks | 0x1800151b0 (a radius each), 0x180012cf0 (one for all) | `implicit-columns.ts`, `column-hash.ts` |
| triangles | implicit_surface.vfx compute, D3D11 programs 12 and 4 | `implicit-mesher.ts`, `implicit-field.ts`, `implicit-wasm.ts` |
| tables | 0x180010d80 (Transvoxel, 0x1804d0a50, repacked) | `data/implicit-tables.ts` (generated) |
| draw | m_hMaterial's own program | `implicit-renderer.ts` |

- Grid, threshold and radius scale are evaluated in that order, then with m_nScaleCP ≥ 0 multiplied by the point's x, z and
  y. The threshold is held in 0.05..0.95 after that, the grid at 0.15 at least. The cells are the surface's size over its count
  of cells, not the grid size.
- **Radii all alike** (max − min < 0.01, so one particle too) leave the per-particle path, and the radius is then
  **m_fRadiusScale itself, not the particles' radius times it**: with the default 1 the surface all but vanishes. The
  shipped system clamps its radii to 40..75, so small parents end there.
- Without m_bUsePerParticleRadius the particles' radii are never read. A negative radius takes away from the field.
- A column is 7 × 7 cells (8 × 8 threads), a brick 4 layers high under 192 columns and 8 from there on. The columns go out in
  the order of the dll's hash table. A column's particles are sorted by their lowest point (one radius: by their middle).
- The particles come farthest first, keyed before VisibilityInputs.m_flCameraBias moves them.
- The buffers belong to all implicit renderers: 192 KB and 256 KB, grown to m_nVertexCountKb / m_nIndexCountKb, at most 1 MB and
  2 MB. A vertex takes 16 bytes. The shader's limits are the **bytes** less 12 and 15 though it counts vertices and indices,
  so a surface can run past the buffer (12,288 vertices at 192 KB): those vertices read 0, 0, 0 and stray triangles show. The
  shipped system does so from about 130 overlapping particles.
- Material: only a place and a packed frame (1 | x << 12 | y << 22, octahedral) are given; any other stream reads zeros.
  `dev/visualize_implicit.vmat`, the one shipped, puts out g_vColor (attribute TintColor), which the draw sets only for its
  wireframe pass (r_particle_gpu_implicit_debug_wireframe, 0x18065bc80): the surface is **flat black**, and casts no shadow (no Depth mode).
- One game system has the class, incendiary_groundfire_filler_napalm; no other system names it as a child. On its own it is
  empty: it emits per parent particle, and kills what finds no ground under it.

Checked: `implicit_emu.py` runs the whole draw up to its two uploads; the bricks, particle lists, constants and random
numbers are the same bit for bit. `implicit_dxbc.mjs` turns the D3D11 bytecode into JavaScript one instruction at a time and
runs it on those bricks; vertices (with their use) and triangles are the same bit for bit, as sets.

[browser] The surface is made on the CPU, whole (the dll leaves out columns outside the view), and again only when a
particle, an input or, with a camera bias, the camera changed: between those the order of the particles, which can turn a last
bit, stays. The sums run in WebAssembly with the same bits (docs/PERFORMANCE.md "Float solvers"). Mesh cost on the shipped system
(radii 40..75, parents spread over a radius of 110) for each step that moves it, median in node: 134 particles 16 → 6 ms,
338 29 → 11 ms, 656 52 → 19 ms (p95 79 → 23); in Edge now 6, 10 and 16 ms (p95 9, 11, 18); nothing while they rest.

The last bits are the GPU's own: D3D11 lets it round a mad's product or not and leaves the last bit of div and rsq and the order in dp3 open (here
mad rounds once, div and rsq to nearest, x, y, z in turn). The order of vertices and triangles comes from atomic counters; past the buffers'
end it decides which are lost. A cell left out at the limits (0x180012cf0) never writes the indices it counted: they keep what an
earlier draw left in the shared buffer; 0 here. The visibility record's radius scale: §1.0. The wireframe and the bricks are debug
convars, default 0 and for development only (flag 2; 0x180007624, 0x180007570), so Hammer never draws them **[D]**.

### 16.1 C_OP_RenderBlobs

Draw 0x1802dc1d0 (`blob-inputs.ts`), the same manager, mesher and object with a field of its own: (r² / 2c² − ½)² up to the
radius c = m_cutoffRadius, and as threshold the field's value at m_renderRadius, so one particle alone is a ball of m_renderRadius
(0x180011b70: g_vBlobulatorConstants = c², (1 / (c · √2))², 0, c).

- Cube width, cutoff and render radius are evaluated in that order; m_nScaleCP's x, y, z multiply cube, cutoff and render radius
  (held to 63 at most by 0x1802dbef0). The render radius is at most 0.999 of the cutoff. A cutoff or render radius under 0.01 draws nothing.
- Always the path with one radius for all (0x180012cf0); bricks are cut with the cutoff + 0.01 cubes. Radius, colour and alpha of the particles
  are not read.
- m_MaterialVars go to the draw from the first particle (0x1802dc3f0). m_hMaterial empty: nothing (vf 0x1d8 0x1802dc1b0).

Systems to look at, for §17 and §18 too: `tools/re/particles/pictures/*.vpcf`, opened in the Particle Editor.

Checked with `blobs_emu.py` (the whole draw) and compute program 0 through `implicit_dxbc.mjs`: seeds 1 (60 cases, 31 meshes) and 77 (150
cases, 72 meshes, 86,652 triangles), every bit equal. No case has bricks of 8 layers (192 columns or more).

## 17. Light beams (C_OP_RenderLightBeam)

Vtable 0x180526840, draw 0x1802f4950 (`light-beam.ts`, `principal-axes.ts`, `light-beam-renderer.ts`). Nothing is drawn; the particles are cut
into m_flNumberOfLightsToCreate runs in their order and each run is one tube light. **[D]**

- One particle or none makes no light. A run is floor(i · share) .. ceil((i + 1) · share), two at least; past the last particle it takes that one again.
- The tube lies along the longest principal axis of the run's points (covariance, Jacobi), through the box along the axes; its length is the box's.
  Power = length · m_flBrightnessLumensPerMeter · 0.0254 / (0.0079577 · 4π), spread evenly over the run's colours · alpha.
- A slot (vf 0x190 0x1802f48a0, m_nMaxAllowed at most) goes by the id of the i-th particle. A light that is skipped (range or thickness ≤ 0, a filtered
  particle, no length, no power) leaves the slot's last light on. No light to create at all leaves every slot as it is. A restart starts without lights.
- The query's vf 0x120 makes the light: Hammer 0x1807f5e30 → CToolService vf 0x148 → client.dll 0x180b7edf0.

Checked with `light_beam_emu.py`, seeds 1, 7, 8, 9 (531 to 3,001 lights): transforms and colours bit for bit, the descriptions' matrices within
float noise (`lib/lights` builds them in double). Not reached: 0x1802f4a9c, runs of more than 256 points (0x1802f50ff), light styles
(0x1802f5468), m_bDebugOrientation's lines (0x1802f57d1), the arc's fallback 0x180360c8c, allocator paths.

As for the omni2 lights (§13): no fog or bounce, no shadows in a tool scene, the styles as in §9, and in a map view the lights are the map scene's (LIGHTS.md §16). No
shipped system uses the class.

## 18. Material proxies (C_OP_RenderMaterialProxy)

Vtable 0x18052d260, draw 0x1802e97d0 (`material-proxy.ts`). It draws nothing: it changes the model on m_nMaterialControlPoint. **[D]**

| query | does | tool scenes (PET; hammer.dll; assetpreview.dll) |
| --- | --- | --- |
| vf 0x240 | the colour under the tint: 1, 1, 1, 1 | 0x1803ebc70; 0x18146e330; 0x1806eab70 |
| vf 0x238 | tint, four bytes | 0x1803ec720; 0x18146ecf0; 0x1806eb600 |
| vf 0x230 | one material for every mesh, or their own again | 0x1803ec510; 0x18146eaf0; 0x1806eb3f0 |
| vf 0x220, 0x228 | an attribute by the name's hash: a float in all four, or a vector | 0x1803ec5a0, 0x1803ec660; 0x18146eb70, ec30; 0x1806eb480, eb540 |

- Hammer's **map view** answers the first with ones and the rest with a bare `ret` (0x180070df0): a proxy never shows on a map.
- A tool scene takes the CToolSceneModel on the point (vf 0xd0), else its own preview model (+0x10 → +0xe8). Without either, nothing.
- With no particle nothing happens. The tint is always sent, but for MULTIPLY by exactly 1, 1, 1, whatever the alpha is. m_flAlpha is evaluated for
  every particle and the first one's taken (0x1800e7250), so a varying random input takes a number per block of four.
- MATERIAL_PROXY_TINT stops there. Otherwise the material goes on when m_flMaterialOverrideEnabled is above 0 and off when it is not, each only when the
  context says it is not so yet (+4, −1 at the start), and then every variable from the first particle.
- Nothing takes any of it back when the system ends: it stays on the model.

In the Particle Editor the preview model takes it (`pet-model-proxy.ts`, `PetPreviewModel.tsx`): the material by a new CS2 material, tint and attributes in
place through the meshes' userData (§12's `material-variables.ts`). No other view here has such a model.

Checked with `proxy_emu.py`, ScreenShake too: 1,008 cases with 2,496 draws and 252 shakes (seeds 20261224, 1, 77, 4242, 90125), every value told the query equal. Not reached: a collection
whose host is its parent's (0x1802e983c) or that the debug filter hides (0x1802e987b), a blend type past the last (0x1802e9c45), allocator paths.

The class also answers vf 0x168, 0x170 and 0x178 (attributes and material for one draw), which the collection offers its host (vf 0x1a0 0x18003f170,
0x1a8 0x18003f240). No virtual call at those two slots in hammer, PET, assetpreview, scenesystem, meshsystem or animationsystem is one on a collection.

## 19. Models without animation (C_OP_RenderAsModels, C_OP_RenderSimpleModelCollection)

Both draw through `model-renderer.ts` (§12) with a transform of their own; no skin, no body group, no variables: the model's default mesh groups. **[D]**

**C_OP_RenderAsModels** (`as-models.ts`): a new particle's model by weight (0x1802db960), and in every step (0x1802db730) scenesystem's 0x1800d7a50 places the objects.

- Roll, yaw and pitch through a sine of scenesystem's own (0x1800d8f70, a parabola bent once; the cosine is a root), so a turn is off by up to a
  thousandth. Times m_flModelScale and the radius. Yaw, pitch and radius count only when a function of the system writes them (§12, strides).
- m_bNonUniformScaling: each column times an attribute. m_bFitToModelSize is read nowhere. Colour and alpha do not count.

**C_OP_RenderSimpleModelCollection** (`simple-models.ts`, 0x1802e7b60): instances of one scene object (CInstancedMeshSceneObject, scenesystem 0x180062970),
at most eight draws of the first mesh.

- The model is taken at the first draw and kept: m_modelInput's (0x1800a1200), else m_hModel. In Hammer only a model that C_OP_SetControlPointsToModelParticles
  has put on the point answers.
- m_bCenterOffset puts the model's middle on the particle, without the scale. The radius counts only when written.
- Colours and alpha become bytes, a value below 0 wrapped round. A particle with m_fDrawFilter below 1 is left out.
- Two more ways to draw (0x1803388b0 ff.) are behind the console variables r_particle_model_new and r_particle_model_new8, off.

With no strength neither is updated and both stay as they were (vf 0x188 is empty). Checks: `as_models_emu.py`, `simple_models_emu.py`, 300 cases on each
of four and five seeds, every bit equal.

**[D] No motion blur in Hammer's views.** The matrix of the frame before (m_nAngularVelocityField, m_bDisableMotionBlur) is read only where the view's flags have
bit 11 (scenesystem 0x1800683f1, vf 0xc8 → +0x3c80), and hammer, client, toolscenenodes, pet, modeldoc_editor and modeldoc_utils never give a view that bit (vf
0xc0 with an immediate that has it: none). m_fSizeCullScale is the instances' size for the size cull, which no view of Hammer has (§12). m_bDisableShadows leaves
CAST_SHADOWS_ENABLED out (0x1802e7b60); m_bAcceptsDecals is read nowhere for this class.

The models' shadows are as in §12.

## 20. The way across the screen (C_OP_RenderScreenVelocityRotate)

Draw 0x1802de790 (`screen-velocity-rotate.ts`, run by `silent-renderer.ts`). It draws nothing: each view that draws the system gives every particle the
roll atan2(up, right) + m_flForwardDegrees of its last step's way in the camera's axes, for the renderers behind it in the list and the next step. **[D]**
Without perspective; particles behind the camera too; m_flRotateRateDegrees is read nowhere. A second view turns them again: with several views the last one
drawn stays. `screen_rotate_emu.py`, 300 cases on each of two seeds, every bit equal.

## 21. Points (C_OP_RenderPoints, C_OP_RenderLights)

One draw for both, 0x1802beb80 (`points-renderer.ts`): a point list with m_hMaterial, one white point of one pixel per particle, from the farthest (or, without
the system's m_bShouldSort, from the last). No material, or none for the view: nothing. Alpha, radius and colour do not count, nor do C_OP_RenderLights' own members. **[D]**

- The vertices' texture coordinate is memory nobody wrote: the vertex builder is 0x40 fresh heap bytes, its constructor writes from +0x14 on,
  the loop +0..+8 and +0x14, and 0x1802bf1d9 copies all 24 bytes, +0xc and +0x10 with them. Zeros here.
- [browser] WebGL draws no points with a program that does not write their size; the material's program gets one line more (`point-size.ts`).

Systems to look at, for §19 to §21: `tools/re/particles/pictures/{as_models,simple_models,screen_velocity_rotate,points}.vpcf`.

## 22. Effects-only passes [D] (2026-12-24)

A renderer's flags (vf 0x120) are tested per layer by 0x180042060 (`particle-pass.ts`). Shipped: m_bOnlyRenderInEffectsBloomPass 323 systems (sprites
260, trails 102, ropes 22, models 7), m_bOnlyRenderInEffectsWaterPass 58, m_bOnlyRenderInEffecsGameOverlay 2.

- **Bloom only** (0x80): drawn only in a layer with the attribute 0xbd6d9741. Client 0x1811d47d0 (from AddLayersToView 0x1811dd410, convar
  r_csgo_effects_bloom, default 1) makes them: "EffectsOpaque" (required 0x201) and "EffectsBloom" (0x202, read-only depth) into
  "QuarterResEffectsColor", RGBA16F, a quarter of the view, cleared to 0; none for a view under 4 pixels. They test and feather against "QuarterResDepth"
  (0x1811d8bf0: of each 4 × 4 pixels the nearest of the upper left 2 × 2, every sample). The bright pass (0x181205b60) adds the target after its
  threshold and scale, so they show as glow only, at full strength whatever the bloom's threshold.
- **Water only** (0x1000): needs 0xa562c702, set only on the layer into the water's effects texture (client 0x1811f65b3 in 0x1811f5d80). The water
  shader reads that; nothing else shows it.
- **Game overlay** (0x2000 → object flag 0x400): left out of "Translucent Forward", drawn by "GameOverlay Particles" (0x1811e1ab7) in the same colour
  and depth after all the other translucent draws.

With two of the flags a sprite, trail or rope has to pass both tests; a model has only the first of bloom, water, overlay (0x1802dfa10).

**Tool scenes** (the Particle Editor, thumbnails): `toolscene-post/effects-pass.ts`, between the scene's draws and the bloom. A pass runs only while such
a renderer is mounted: one clear, one depth quad and one more render of those renderers. View attribute 0xe049fa53 (default 1; its name
was not found) could switch it off; the tools do not write it.

**Map views** run the same chain (client 0x1811ec180, attribute 0x7202b8dc = the Post Processing option off): bloom-only renderers are in the
image as bloom alone, with the map's volume in effect or without one (then strengths 0, the fallback additive 1, blur weights 0.2, white
tints), and nowhere with the option off. `features/map-post/view-post.ts` runs it, only while such a renderer or a volume shows
(BUILD_TONEMAP_MISC.md §2.8); water-only renderers are not drawn, the overlay's come last.

**Mixed resolution** (m_bUseMixedResolutionRendering, 160 systems): ported, §5.3.