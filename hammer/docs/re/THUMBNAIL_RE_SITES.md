# Three code sites for the material-thumbnail port

Tags: [D] read in decompiled or disassembled code. [I] inferred.
"live" means the 2026-11-24 DLLs in `game/bin/win64` and `game/csgo/bin/win64`. "1015" means the
`*_20261015.dll` programs in the ReVa Ghidra project.
Read-only work: static decompilation only, no game code was run.

---

## 1. ClearColor read and gamma-to-linear conversion (client.dll, CRenderingPipelineCsgo)

**Site:** client_1015 `FUN_1811fc6c0` [D]. Its only direct caller is `FUN_1811d9d30` (call at 0x1811dac37);
it is also referenced from data at 0x1820ed3b8/3e8/404/41c and 0x182893210 (pipeline layer tables).
In live client.dll the same code is the pdata chunk at **0x18120032a** (the function starts a few
bytes earlier, around 0x181200310); the conversion calls are at 0x181200468/476/483.

Why earlier searches missed it: the code does not use the hash as an immediate operand. It compares
the hash with SIMD against a 16-byte constant that holds the hash four times
(`0x3bd56002 x4` at live `.rdata 0x181adc150`, 1015 `DAT_181ada370`). The constant is loaded with
`movdqa xmm1,[rip+...]` at live 0x181200370 and compared 4 slots at a time with `movmskps`. The
"ClearColor" string at 0x181ccaf90 really is unreferenced.

Decompile (1015 `FUN_1811fc6c0`, trimmed) [D]:

```c
FUN_18015a580(&local_a8, 0,0,0,0);          // default Vector4D = (0,0,0,0)
piVar6 = (int *)param_2[7];                 // view attribute container
... SIMD search of hash slots for DAT_181ada370 (= 0x3bd56002 x4) ...
LAB_1811fc913:  iStack_9c = piVar14[3];     // found: alpha = attr.w (raw)
LAB_1811fc808:
  local_a8  = FUN_18174a1c0();              // SrgbGammaToLinear(attr.x)
  uStack_a4 = FUN_18174a1c0();              // SrgbGammaToLinear(attr.y)
  uStack_a0 = FUN_18174a1c0();              // SrgbGammaToLinear(attr.z)
  iVar15 = FUN_180161a30(param_2[7] + 0x110, 0x1a3b70ea, 0);   // some int view attr
  if (iVar15 == 0) {
    lVar5 = AddLayer(plVar2, "Clear Color Depth Stencil", param_2 + 2, ...);
    *(ulonglong *)(lVar5 + 0x48) |= 0x80604;  *(undefined4 *)(lVar5 + 0x50) = 0x3ff;
  } else {
    lVar5 = AddLayer(plVar2, "ClearDepth Stencil", ...);
    *(ulonglong *)(lVar5 + 0x48) |= 0x80c04;  *(undefined4 *)(lVar5 + 0x50) = 0x300;
  }
  *(ulonglong *)(lVar5 + 0x5d4) = CONCAT44(uStack_a4, local_a8);   // layer clear colour RGBA
  *(ulonglong *)(lVar5 + 0x5dc) = CONCAT44(iStack_9c, uStack_a0);
```

Live disassembly of the found path and the conversion calls [D]:

```
0x181200563 movups xmm0,[rcx]          ; attribute value (x,y,z,w)
            xmm6=w, xmm7=z, xmm8=y (shufps 0xff/0xaa/0x55)
0x181200468 call 0x18174b5a0  (xmm0=x) -> [rbp-0x49]
0x181200476 call 0x18174b5a0  (xmm0=y) -> [rbp-0x45]
0x181200483 call 0x18174b5a0  (xmm0=z) -> [rbp-0x41]
            alpha (xmm6) stored unconverted
```

Converter: live `0x18174b5a0` (1015 `FUN_18174a1c0`) [D], with its constants read from the binary:

```
clamp x to [0, 1.0]
if x <= 0.04045: return x / 12.92
else:            return powf((x + 0.055) / 1.055, 2.4)
```

So the HDR forward target's clear is `SrgbGammaToLinear(c/255)` per RGB channel, alpha raw, set as the
pipeline layer's clear colour (layer +0x5d4). This matches the capture: 0.2235 -> 0.040915. [D]
If the attribute is missing the clear is (0,0,0,0) [D]. The other int attribute 0x1a3b70ea picks the
depth-only clear; its name is not recovered [I] (checked about 20 likely names, no match).

assetpreview has the same converter at `0x18022cde0` [D]. CLightingControlRig::ApplyRig
(`0x1806df1c0`, see site 3) uses it on rig light colours: `SrgbGammaToLinear(byte/255) * intensity`.

Ruled out: client_1015 `FUN_180e46150`/`180e49170`/`180e482f0` and live `0x180e56800` read or write a
KV3 key "clearcolor" (hash 0x3bd56002) for the econ inventory-image path. That path stores
`c/255` into +0x4dc and later writes ClearColor itself, so it is a writer, not a reader. [D]

---

## 2. Envmap normalization vector (envmap object +0x2d0), client.dll

**Writer:** live client.dll **`FUN_180230d50`** (CBaseCubemap / C_EnvCubemap -> CEnvMapSceneObject update) [D].
Signature (as recovered): `(cubemapData *p1, CEnvMapSceneObject *obj, float *xform3x4, float *sh27, bool)`.
Callers: `0x180212db0` (create path), plus the update lambdas `0x180233320` and `0x1802333e0` [D].

Background: scenesystem never writes +0x2d0. CEnvMapSceneObject is allocated by scenesystem
`0x1800ccac0` (size 0x2e0; RTTI `.?AVCEnvMapSceneObject@@`, vtable 0x1805ee068), and client.dll fills
in its fields directly. `FUN_1801b0fb0` (1015) only copies them to the GPU record. [D]

Where the SH comes from: `FUN_180228b00(p1, float out[27])` [D]
- The default is L0 = 2.0 per channel, every other coefficient 0.
- It calls `g_pRenderDevice->vtbl[0x2e8](texture = p1+0x10, slice = max(p1+0x48, 0), CUtlVector<float> cap 27)`.
  This is the texture's radiance-SH extra data. The exact vtable method name is [I].
- Layout: R = out[0..8], G = out[9..17], B = out[18..26].
- It rejects Inf/NaN (and logs the texture name).

The formula in `FUN_180230d50` [D]:

```c
tintR = p1[0x70]*0.2126; tintG = p1[0x74]*0.7152; tintB = p1[0x78]*0.0722;   // tint also -> obj+0x2a0
l0 = tintR*sh[0]  + tintG*sh[9]  + tintB*sh[18];
l1 = tintR*sh[1]  + tintG*sh[10] + tintB*sh[19];
l2 = tintR*sh[2]  + tintG*sh[11] + tintB*sh[20];
l3 = tintR*sh[3]  + tintG*sh[12] + tintB*sh[21];
// m = object 3x4 rotation (param_3); with identity this reduces to (-k*l3, -k*l1, k*l2)
x = -0.325735 * ( l1*m[1] - l2*m[2]  + l3*m[0] );
y = -0.325735 * ( l1*m[5] - l2*m[6]  + l3*m[4] );
z =  0.325735 * ( l2*m[10] - l1*m[9] - l3*m[8] );
w =  0.282095 * l0;
obj->v2d0 = (x, y, z, w);
if (w <= 0)                 obj->v2d0 = 0;                     // func 0x1801849d0(p,0,0)
else { len = length(x,y,z);                                     // func 0x180224750
       if (0.99*w < len) { s = 0.99*w/len; x*=s; y*=s; z*=s; } }
```

Constants, read from the binary's float pool at live 0x181adc06c..0x181adc08c [D]: 0.0722, 0.2126,
**0.282095** (Y00), **0.325735**, 0.7152. The loads are at 0x1802312c6 (`mulss xmm6,[0x181adc078]`)
and 0x180231314 (`[0x181adc080]`).

- **k = 0.325735 = 0.488603 x 2/3**: the Y1 constant times the cosine-lobe band-1 factor (Â1/π = 2/3).
- The fitted 0.319824 is 0.982 x 0.325735. That is consistent with the 0.99*w length clamp having
  triggered for the captured cubemap [I]: the clamp scales x, y and z together, which would look like
  a smaller k. Port: use 0.325735 and add the clamp.
- The luminance weights are pre-multiplied by the cubemap tint (p1+0x70..0x78) [D]. With the default
  tint of 1 this is plain Rec.709.

Related: client convar `r_csgo_cubemap_normalization` (ref `DAT_1825f62b8`, read in client_1015
`FUN_181200d80`) gates the shader-side normalization. scenesystem has `lb_cubemap_normalization_max`
and `lb_cubemap_normalization_roughness_begin` [D: strings and reference].

---

## 3. Loader for maps/editor/toolscene_thumbnail.vmap (assetpreview.dll)

**Site:** live assetpreview **`0x1806e05b0`**, CLightingControlRig::UpdateBackgroundMap [D].
The assert strings say "CLightingControlRig::DestroyBackgroundMap", which is inlined into it. The
sibling `0x1806e04d0` is DestroyBackgroundMap on its own.
It is called at the end of CLightingControlRig::ApplyRig, `0x1806df1c0` [D], which is reached from
`0x1806dffc0` <- ReloadLightRigConfig `0x1806e0270`.

```c
void UpdateBackgroundMap(CLightingControlRig *this) {
  this->m_bParticlesTraceAgainstMap /*+0x1908*/ = 0;
  rig = g_LightRigs[this->type /*+0x10*/][this->rigIndex /*+0x1904*/];
  mapName = rig ? rig->m_BackgroundMap.m_MapName /*rig+0x88 CBufferString, data at +0x90*/ : "";
  bSkybox = rig->m_BackgroundMap.m_bRender3DSkybox;                    // rig+0x168
  this->+0x1908 = rig->m_BackgroundMap.m_bParticlesTraceAgainstMap;    // rig+0x169
  if (V_stricmp_fast(mapName, this->m_LoadedMapName /*+0x58*/) != 0) {
    // DestroyBackgroundMap: node->vtbl[3](node, this->scene /*+0x20*/); factory->vtbl[0x60/8](node)
    if (mapName && *mapName && g_pToolSceneNodeFactory /*0x182f9a148*/) {
      node = g_pToolSceneNodeFactory->vtbl[0x58/8](factory, this + 0x60, 0);   // create map node
      this->m_pBackgroundMapNode /*+0x18f0*/ = node;
      if (node->vtbl[1](node, mapName, 1, bSkybox, 0))        // load the .vmap
        { node->vtbl[2](node, this->scene); this->m_LoadedMapName = mapName; }   // add to tool scene
      else  DestroyBackgroundMap();
    }
  }
}
```

ApplyRig then sets `scene+0x10d0 = (envmap/background resource loaded || map name non-empty)` [D].
This flag likely makes the scene use the map's lighting/envmap [I].

Rig KV3 layout [D]:
- Rig loader `0x1806f2860` reads m_nRigType, m_Suns, m_PointLights, m_SpotLights, m_Background,
  m_Grid, m_Exposure, m_PostProcessing, m_Sky, m_BackgroundMap.
- m_BackgroundMap sub-loader `0x1806f25d0`:
  - m_MapName is a resource name of type 'vmap' (0x70616d76), at struct+0.
  - m_bRender3DSkybox is at struct +0xe0.
  - m_bParticlesTraceAgainstMap is at struct +0xe1.
- So m_BackgroundMap sits at **rig+0x88** (not +0x80). The bools are at rig+0x168 and rig+0x169, and
  the string data at rig+0x90.
- In ApplyRig, rig+0x78 and rig+0x80 are separate resource handles (load state 3 = loaded).
  - +0x78 goes to `0x1806c5300(scene, h)`.
  - +0x80 is used by a node built with `0x1806d4030` and `0x1806d41c0`.

  These are probably m_Sky and an envmap [I], and are separate from the background map.

Which node class the factory makes, and which vmap loader runs inside node->vtbl[1], were not followed
further [I] (it is a CToolSceneNodeFactory map node).

---

## Search notes
- ReVa `find-constant-uses` on client_1015 reports `instructionLimitReached:true`, so it is incomplete
  there. Byte and RIP-relative scans of the live DLLs found the SIMD constant and the float pool.
- live scenesystem.dll matches scenesystem_1015 at the addresses checked (same function addresses).

---

## 2b. Follow-up: the 0.98186 factor. Which matrix the callers pass

### Corrections to section 2
- The length clamp is real but does not fire for env_cubemap_47. I withdraw that explanation.
- The zero branch is not "all zero". If w <= 0 the vector becomes **(0, 0, 0, 0.01)**:
  live 0x1802313ba loads 0.01 from 0x181adc060, then calls 0x1801849d0(p, 0, 0, 0, 0.01) [D].

### Disassembly constants in `FUN_180230d50` [D]
Read from the binary; the loads are at 0x180231261..0x180231388.
- Luminance weights: R 0.2126 @0x181adc074, G 0.7152 @0x181adc088, B 0.0722 @0x181adc068.
- Band 0: Y00 0.282095 @0x181adc078.
- Band 1: +0.325735 @0x181adc080 (used for z) and -0.325735 @0x181adc114 (used for x and y).
- Clamp factor: 0.99 @0x181adc090.
- The SH is read as three 4-float loads: [sh+0x00] (R0..R3), [sh+0x24] (G0..G3), [sh+0x48] (B0..B3).
- Only the 3x3 part of the matrix is used: [m+0,4,8,0x10,0x14,0x18,0x20,0x24,0x28].
- The tint multiplies each luminance weight, so it would also change w.

### What each path passes as the matrix [D]
**(a) env_combined_light_probe_volume: lambda 0x180233320**
- Built in `0x180227600`, vtable 0x181adbfb8. This one updates both the light probe (+0x680) and the cubemap (+0x600).
- `m = FUN_18173e340(node+0xd4, node+0xc8)`, where node = entity+0x330 (CGameSceneNode):
  - node+0xd4 is the absolute angles.
  - node+0xc8 is the absolute origin.
- `FUN_18173e340` is AngleMatrix (`FUN_18173e0f0`, sincos of the angles × 0.017453292) with the origin put in column 3. This is a pure rotation with no scale term.

**(b) Plain cubemap: lambda 0x1802333e0**
- Built in `0x180227830`, vtable 0x181adbff0.
- It builds a CTransform with `0x1802033a0(out, origin=node+0xc8, angles=node+0xd4, scale)`:
  - pos.w is the scale; the passed value is 1.0, from the float at 0x181ac7ef4.
  - The quaternion comes from `0x1817459c0` (half-angles × 0.008726646).
- The lambda then computes `m = QuaternionMatrix(q) (0x1817476d0)` with the origin as the translation.
- If the scale field (+0xac) is not 1.0, it multiplies the 3x3 part by it. Here it is 1.0.

**(c) Create path 0x180212db0** (CBaseCubemap vtable slot 3)
- It passes on the caller's matrix (param_2) unchanged.
- I could not find the caller statically, because it is a virtual call through `[rax+0x18]`.

**Result:** with angles 0, every client path passes the identity rotation. The clamp does not fire and the tint would change w as well. **No 0.98186 factor enters through the matrix** on paths (a) and (b) [D]. Path (c) is the one open question [I].

### The factor is not in the matrix
- Recomputing at full precision with the SH values supplied, the identity formula gives
  (0.0017288, -0.01503116, -0.00072651, 0.11733777).
- capture / formula = (0.981852, 0.981853, 0.981852, 1.000002). This is one uniform factor on band 1
  only, to 6 digits. The earlier spread of 0.31974..0.31982 was rounding.
- A rotation cannot shrink all three axes by the same amount without mixing them. Only a uniform
  scale on the 3x3 part could, and neither client path applies one.
- A per-channel tint does not fit either. The best least-squares tint, (1.29, 0.84, 1.74), still
  misses by 7%.

### The SH source passes the data through
- Client `FUN_180228b00` calls `CRenderDeviceDx11` vtbl+0x2e8, which is rendersystemdx11
  `0x1800307a0` [D].
- That function copies `texture->sh[+0x68]` (count `+0x60`) verbatim. For an array texture it
  returns the slice `count/arraySize` floats starting at `slice*` that count. It does not scale.
- So the band-1 factor is either:
  - in the SH stored on the loaded texture object (whatever fills texture+0x60/+0x68 at texture
    load, which I did not trace), or
  - the captured envmap uses a different SH than the CUBEMAP_RADIANCE_SH block that was read, for
    example another array slice (p1+0x48 is the slice index) or the map's compiled cubemap rather
    than the source VTEX [I].

  Band 0 matching exactly favours "same data, band 1 scaled" [I].
- Closed-form guesses, none confirmed: 0.981852 = 1/1.018483. As exp(-l(l+1)s) with l=1, s=0.00916.
  As a sinc window sin(x)/x, x=0.3305.

### Next targets
1. rendersystemdx11: who writes texture+0x60/+0x68, the extra-data parse at VTEX load. Look for a
   per-band scale or windowing there.
2. The caller of CBaseCubemap vfunc 3 (`0x180212db0`) in tools scenes, to see whether it passes a
   scaled matrix.

### Matrix formula for the port
`m = AngleMatrix(absAngles)` (Source convention: pitch, yaw, roll in degrees; rows as in
`FUN_18173e0f0`). With the volume at angles 0 this is the identity, so:

```
(x, y, z, w) = (-k·l3, -k·l1, k·l2, 0.282095·l0),  k = 0.325735
```

followed by the 0.99·w clamp and the w<=0 -> (0, 0, 0, 0.01) rule.
Until the source of 0.981852 is found, matching the capture needs that extra band-1 factor applied
on top as an empirical constant.

---

## 2c. Found: 0.981852 is the clamp. Its length is the 4D length, including w

### What the clamp actually computes [D]
`func 0x180224750` in live client.dll is **Vector4D length**, not a 3D length:

```
movss xmm0,[rcx+4]; movss xmm3,[rcx]; movss xmm1,[rcx+8]; movss xmm2,[rcx+0xc]
x²+y²+z²+w²  ->  sqrtss  ->  ret
```

It is called with rcx = obj+0x2d0, the vector (x, y, z, w). So the rule is:

```
L = sqrt(x² + y² + z² + w²)             // includes w
if (w <= 0)          v = (0, 0, 0, 0.01)
else if (0.99*w < L) { s = 0.99*w / L;  x*=s; y*=s; z*=s; }   // w unchanged
```

Because w is part of L, L >= w > 0.99·w for every w > 0. So the clamp condition is always true,
and band 1 is always rescaled:

```
s = 0.99·w / sqrt(w² + |xyz|²)
```

For a weak band 1 this is close to 0.99. For env_cubemap_47 it is 0.98185.

### Check against env_cubemap_47
The SH comes from core/_bakeresourcecache/maps/editor/toolscene_thumbnail_baked/env_cubemap_47.vtex_c.
- The VTEX DATA block has a single extra-data entry: type 5, 27 floats. The 11 addon copies of this
  file are byte-identical (md5 8c6b38d6).
- Unclamped, the formula gives (0.0017288, -0.01503116, -0.00072651, 0.11733777).
- L = 0.1183115, so s = 0.99 × 0.11733777 / 0.1183115 = **0.9818523**.
- That gives (0.00169743, -0.01475838, -0.00071333, 0.11733777), matching the capture
  (0.00169743, -0.0147584, -0.000713324, 0.117338) to every printed digit.

### The SH path is verbatim; no band windowing [D]
- rendersystemdx11 `0x1800307a0` (CRenderDeviceDx11 vtbl+0x2e8) copies texture+0x68 (count +0x60)
  as is.
- No SH constants or 0.98-ish constants exist in rendersystemdx11.
- Client `FUN_180228b00` copies the 27 floats and only checks for NaN/Inf.
- The lambdas and `0x180212db0` pass the floats through unchanged.
- scenesystem `0x1801b0fb0` (live) copies obj+0x2d0..0x2df to the GPU record +0x80..0x8f unchanged.
- Band 2 is never used for this vector: only coefficients 0..3 are read.

### Final formula for every band (per envmap, identity orientation)

```
l_i = 0.2126·tR·R_i + 0.7152·tG·G_i + 0.0722·tB·B_i      (i = 0..3; tint t = 1 by default)
v   = (-0.325735·l3, -0.325735·l1, 0.325735·l2, 0.282095·l0)
      (general orientation: x = -k(l1·m1 - l2·m2 + l3·m0), y = -k(l1·m5 - l2·m6 + l3·m4),
       z = k(l2·m10 - l1·m9 - l3·m8), with m = AngleMatrix(absAngles))
if v.w <= 0: v = (0, 0, 0, 0.01)
else: L = |v| (4D);  if 0.99·v.w < L: v.xyz *= 0.99·v.w / L
GPU envmap record +0x80 = v
```

---

## 4. VfxEval `time()` and which clock it reads during a thumbnail render

**Answer: wall-clock time, so it is not deterministic.** During assetpreview's thumbnail render,
`time()` evaluates to `(float)Plat_FloatTime()`: seconds since tier0 started, which differs on
every run. It does not read the tool scene's own clock (scene+0xd4, which the thumbnail code
advances by 0.1 twice).

### The function [D] (live materialsystem2.dll, 2026-11-24)
VfxEval function table at 0x1800f9d40. Each entry is 0x18 bytes: {name, (minArgs, maxArgs), fn}.
The names run from sin, cos, … through time, min, max, … MatrixAxisToAxis.
The `time` entry is at 0x1800f9fc8: name at 0x1800fa3ac, 0 arguments, fn **0x18009b630**.

```
0x18009b640 mov rcx,[0x180154d40]        ; g_pSceneSystem ("SceneSystem_002" in the dependency list at 0x1800f8608)
            test rcx,rcx ; je fallback
0x18009b64f call [rax+0x468]             ; ISceneSystem::GetTime-like -> float
            jmp store
fallback:
0x18009b657 call [0x1800f6498]           ; tier0!Plat_FloatTime -> double
0x18009b65d cvtsd2ss xmm0,xmm0
store:      result.xyzw = xmm0           ; time() splats the value to all 4 lanes
```

### Scene-system side [D] (live scenesystem.dll)
- The CSceneSystem vtable is at 0x1805f17c0. Slot 0x468 is 0x1800fbf90:
  `movss xmm0,[rcx+0x1364]; ret`.
- Byte scan: +0x1364 has exactly one writer, 0x1800fc865, inside CSceneSystem vtbl slot 0xc8
  (`FUN_1800fc550(this, float flTime)`):

```c
if (flTime == FLT_MAX) flTime = (float)Plat_FloatTime();
g_dLastFrameRealTime = Plat_FloatTime();
... (fatal if the frame is not begun: +0x1ea6)
this->m_flPrevTime /*+0x1360*/ = this->m_flTime;
this->m_flTime     /*+0x1364*/ = flTime;   // what time() returns
... renders the queued views
```

### Caller in the thumbnail path [D] (live assetpreview.dll)
- Thumbnail render `FUN_180025f20`:
  - It first calls `FUN_1806c6420(scene, 0.1, 1.0)` twice (on the non-'vpcf' branch). This
    advances only the tool scene's own clock.
  - It then renders through `FUN_1806c4810`.
- Inside that, at 0x1806c4afd/0x1806c4b08:
  `movss xmm1,[0x182a79d48]` (0x7f7fffff = FLT_MAX), then `g_pSceneSystem(0x182f9a2e0)->vtbl[0xc8]`.
  Passing FLT_MAX means "use Plat_FloatTime()".
- The other tool render path, `0x18002aab9`, calls slot 0xc8 with the same FLT_MAX constant
  (0x18002aaf4 and 0x18002ab0e).
- I found no other writer of the scene-system time, and nothing in this path sets it to the tool
  scene time.

So for the scarlxrd_02 mp3_detail.vmat example:

```
g_vTexCoordOffset = f(frac(T*0.08)),   T = Plat_FloatTime() at the slot-0xc8 call of that render
```

- T is the process uptime in seconds (float).
- frac(T*0.08) cycles every 12.5 s, so the offset in a given thumbnail depends on when the
  thumbnail was rendered.
- That the dynamic parameters are evaluated during the views rendered by that same slot-0xc8 call,
  after +0x1364 is written, is [I].
- Port: there is no fixed value to reproduce. Pick a constant T (for example 0) for deterministic
  output, or accept that per-run differences are expected.
