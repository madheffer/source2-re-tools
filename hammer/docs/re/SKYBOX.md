# CSkyboxHelper (env_sky) and the view's sky

hammer.dll **20261112** (Ghidra "hammer" project on ReVa :8081, and `tools/re/binaries/hammer_20261112.dll`),
scenesystem / client **20261124**, tier0 **20261124** exports. [D] = read in the decompile or the binary,
[O] = open. Browser code: `web/src/features/helpers/skybox-helper.ts` (the helper), `view-sky.ts` and
`components/SkyboxSky.tsx` (the view's sky), `web/src/lib/strtools/` (tier0 parsers), `features/materials/view-encode.ts`.

## 1. The class [D]

- Factory `HelperFactory_skybox` **0x1807f6940**, registered at 0x1800523a7 for the FGD helper `skybox`, tier 2,
  flags 0. 0xf0 bytes, CBaseHelper ctor 0x18081f5f0 (+0x98 node handle −1, +0x9c visible = 1, +0x9d = 0).
- Vtables: 0x181753bc0 (71 slots) and +8 / +0x10 / +0x18 / +0x20 / +0x28. Against CBaseHelper (0x18175f148 …)
  only these differ: **vf2 0x1807f71b0** (scene objects), **vf15 0x1807f6b20** (keyvalue changed), **slot 70
  0x1807f6a50** (`CUtlString::Set(out, "Sky Box")`), and slot 0 of the +0x18 table (0x1807f6808, the destructor's
  adjustor thunk). So the hit test, bounds (vf61), vf 0x160 (0x180089680 `return 1`) and the visibility flags
  (vf45 / vf46 false) are CBaseHelper's: the helper picks nothing, and env_sky is picked through its iconsprite.
  With vf 0x160 true, CreateHelpers adds no CAlignedBoxHelper, so env_sky has no origin box (SELECTION.md §8.6).

| field | key | factory | vf15 read |
|---|---|---|---|
| +0xa0 | `skyname` | null | resource name buffer → `GetSkyMaterialHandle` (resource system vf 0x140), only a `.vmat` |
| +0xa8 | `sky_lightingonly_name` | null | same |
| +0xb0 | `tint_color` | 1 1 1 | FUN_180837a90 colour, fallback (0, 0, 0) (DAT_181dced00) |
| +0xbc | `lighting_only_tint_color` | 1 1 1 | same |
| +0xc8 | `brightnessscale` | 1 | FUN_1808378e0 V_atofloat32, fallback 0 |
| +0xcc | `fog_type` | 1 | FUN_1808379c0 V_atoi, fallback 0 |
| +0xd0 / d4 / d8 / dc | `angular_fog_min_start` / `_min_end` / `_max_start` / `_max_end` | −25 / −35 / 25 / 35 | V_atofloat32, fallback 0 |
| +0xe0 | `StartDisabled` | 0 | V_atoi ≠ 0 |
| +0xe8 | `targetname` | null | the value (CUtlString::Set), and vf15 returns without vf 0x200 |

- The key names: vf15 compares MurmurHash2 (lower case, seed 0x31415926, `MurmurHash2_Bind`) of the key with
  compile-time hashes (FUN_18009d960 finishes a hash from the remaining bytes); each one checked against the
  full name. Every handled key except targetname ends with vf 0x200(1) (FUN_180820220, invalidate).
- The getters look the key up on the node by name (case blind, V_stricmp_fast); a missing key gives the
  getter's fallback. FUN_180837a90: V_sscanf "%d %d %d" into ints (0 if unread), each kept as a byte, alpha 255,
  then **FUN_180bfdbe0**: × 0.003921569 (float), clamp 0..1, `v ≤ 0.04045 ? v / 12.92 : pow((v + 0.055) / 1.055,
  2.4)`, in float.
- **When vf15 runs.** `CMapNode::vf251` 0x180856ee0 (AddHelpers) calls each new helper's vf 0x1f8, 0x38, 0x48
  (CBaseHelper::vf9: +0x9d = node+0x67c bit 3), 0x60, 0x68, 0x70, then **vf15 for every attribute of the node in
  order** (name, string value), then FUN_180820d20. A later change comes through `CMapEntity::vf267`
  0x180898bb0. FillMissingKeysWithDefaults gives env_sky its FGD keys (skyname
  `materials/dev/default_sky.vmat`, tint 255 255 255, brightnessscale 1.0, StartDisabled 0); the other keys are
  not in CS2's FGD and keep the factory values.

## 2. tier0 parsers and the resource name [D]

`lib/strtools/valve-number.ts`, `resource-name.ts`; each function disassembled from tier0 20261124:

- **V_atoi** (0x18000a8e0 → 0x18000a730): skips ' ' and '\t', one '-' / '+', "0x"/"0X" hex, a `'c` literal, else
  decimal; stops at the first other byte; 64-bit, the caller keeps eax.
- **V_atof** (0x180018bf0), **V_atofloat32** (0x180018bd0, cvtsd2ss): skips 9..13 and ' ', one sign, hex, `'c`,
  decimal digits with each '.' moving the fraction mark, then 'e'/'E' + V_atoi of the rest multiplies by
  10^exp (exp ≠ 0), and only then the value is divided by 10 per digit after the mark.
- **V_GetFileExtension** 0x180013780, **V_IsAbsolutePath** 0x180014830 (a letter + ':', two leading slashes,
  leading "vpk:" prefixes not followed by "ugc:").
- hammer **FUN_18139f930** (resource name): FixupResourceName FUN_18139ed20 (illegal: absolute, leading '/', no
  extension; else lower case A–Z, '\' → '/', repeated '/' dropped, V_RemoveDotSlashes when a '.' or ':' comes
  before the extension's dot) and the extension token FUN_18139ebd0 (lowered, cut at the first '_', ≤ 8 bytes).
  vf15 takes the handle only when the name is non-empty and the token is `vmat` (0x74616d76).
- **V_RemoveDotSlashes** (tier0 0x1800137f0, `lib/strtools/remove-dot-slashes.ts`), in place:
  1. Repeated separators collapse; a leading one stays and the scan starts after it.
  2. "./" goes at the start or after ':', '\' or '/'; a trailing "/." is cut when the string is longer than 2.
  3. ".." walks back over the segment before it. A separator is '/', ':' or '\' (bit mask 0x200000000801).
     A ':' just before the ".." fails the call, and the buffer is left as it was.
  4. A ".." that cannot collapse becomes the new base, and so do variable segments: `$(…)`, `${…}` (nested; a
     NUL inside ends the pass), `$name` and `%name%`. Nothing before the base is eaten.
  5. Every separator becomes the one given (FixupResourceName passes '/').

## 3. vf2: the scene objects [D]

`CSkyboxHelper::vf2` 0x1807f71b0, per render pass, only while +0x9c (CBaseHelper vf16 keeps it equal to vf43):

1. The sky object: `g_pSceneSystem` vf 0x138 (material +0xa0, the helper's world) → a scenesystem
   `CSceneSkyBoxObject` (CSkyBoxObjectDesc vf23 0x1801557e0: 0x110 bytes, tag +0xc4 = **0xe5fd3c88 =
   murmur2("SkyBox")**, defaults tint 1 1 1, fog type 1, angles −25 −35 25 35). It gets +0xd0 = the material
   (null releases it), **+0xe8 = tint × brightnessscale** (float), +0xf4 = fog type, +0xf8..+0x104 = the four
   angles; flag 0x1000000000000000 (hidden, as the grid toggle uses it) set by StartDisabled, cleared otherwise;
   **flag 0x100000 (SelectionStencil) when the node is selected** (node+0x1f0 ≠ 0, FUN_18081fe90 →
   FUN_180865560). Its transform: the render context's matrix stack top × the node's world transform (vf 0xa0);
   FUN_18143f1a0(…, 1) wraps it in a render-list entry that owns it.
2. With a +0xa8 material, a second object: the same values with the lighting-only tint, no selection flag, and
   **tag +0xc4 = 0x881ee9e = murmur2("SkyBox_LightingOnly")** (client's C_EnvSky sets the same at 0x18028217e).
3. A non-empty targetname is copied to +0x108 of the second object when there is one, else of the first.

## 4. Which views draw it [D]

- `CMapView::SetupRenderLayers` attribute `rendersky` (0x987b4595) in 0x1801773f0: render mode 0 → 0 (the early
  branch zeroes every attribute); view type 5 → 1; view type 3 when vf 0x20 (0x18016b370 `render mode == 0`) is
  false and (render mode ≠ 9 or sub-mode 2) → the view's **Draw Skybox** byte +0xcb; else 0. The ctor 0x18016d3b0
  writes 0x01010101 at +0xc8, so Draw Skybox starts on.
- scenesystem's **"Sky"** layer (0x1800bbf2a) filters on tag 0xe5fd3c88; no layer in hammer or scenesystem takes
  0x881ee9e, so a Hammer view draws only the first object.
- **ToggleSkybox** (PaneContainer, label "Draw Skybox", Display Options submenu): handler 0x1801ee010 flips the
  byte, `view(+0x58 → +0x48)+0xcb = !+0xcb`; the QAction's slot is OnToggleSkybox(bool) 0x181464d50, and the next
  handler, 0x1801ee040, does the same for +0xcc. Browser: `ViewState.drawSkybox` (unset = on),
  `draw-skybox-commands.ts`, and the checkable item in `DisplayOptionsMenu.tsx`. The submenu lists the other CS2
  items from hammer.json but leaves them disabled.

## 5. The draw: CSkyBoxObjectDesc vf1 and sky.vfx [D]

scenesystem 0x180154fb0: nothing without a material (or the view's override at view+0x6e0 [O: when it is set]).
Attributes: **SkyWsToOs** 0xfba7d427 = FUN_18049b6d0, the transpose of the object's world 3×3 (columns as rows),
row 4 (0, 0, 0, 1); **SkyTint** 0x99e6002a = (+0xe8, 0). Dynamic combo **D_FOG_TYPE** 0x83cb90d6 = +0xf4 & 0xff.
Fog type 2 only: **D_MIN_ANGULAR_FOG** 0x85e23571 = 1 with `g_flFogMinDotStart` / `End` (0x901d9b63 / 0x511bf777)
= sin(+0xf8°) / sin(+0xfc°) when both angles are above −90; always `g_flFogMaxDotStart` / `End` (0xd827d47a /
0x1fa29672) = sin(+0x100°) / sin(+0x104°) (× 0.017453292, V_sinf). Names resolved by MurmurHash2.

sky.vfx (thumbsrv `/shaderinfo?name=sky`, `/shader?name=sky&combo=…`; offsets from the SPIR-V):

- Combos: VS S_LIGHTING_ONLY; PS S_MODE_TOOLS_SHADING_COMPLEXITY, S_TEXTURE_FORMAT, D_FOG_TYPE 0..2,
  D_MIN_ANGULAR_FOG (requires D_FOG_TYPE == 2), D_QUAD_OVERDRAW. Variables: g_flBrightnessExposureBias and
  g_flRenderOnlyExposureBias are `pow(2, x)` expressions, g_flRotation, g_flHorizonOffset (defaults 0),
  g_vTint and g_matSkyWsToOs attributes.
- VS: position = camera + vPositionOs × (PerView 0x178 + 0x17c), out = normalize(SkyWsToOs · (vPositionOs, 0)).
- PS: n = normalize(in); r = g_flRotation × 2π; c = cube(normalize(n.x cos r − n.y sin r, n.x sin r + n.y cos r,
  n.z + g_flHorizonOffset)); c = max(c × both biases × g_vTint, 0); then
  - D_FOG_TYPE 1: mix(c, g_vFogColor (0x1f0), saturate(min(g_flFogMaxDensity 0x204,
    pow(saturate(|n × g_flFarPlane 0x17c| × g_flInvFogRange 0x200 + g_flNegFogStartOverFogRange 0x1fc),
    g_flFogExponent 0x208)))).
  - D_FOG_TYPE 2: mix(c, g_vFogColor, 1 − saturate((n.z − maxStart) / max(0.001, maxEnd − maxStart))), and with
    D_MIN_ANGULAR_FOG the min of that and saturate((n.z − minEnd) / max(1e−4, minStart − minEnd)).

**The mesh** (scenesystem 20261124): CSceneSystem init 0x1800c07e0 → CreateStaticShape 0x1800be870
("scenesysBox") fills CSceneSystem +0x19b8 = 0x1809214d8 (vertex / index counts), +0x19c0 (vertex buffer) and
+0x19c8 (index buffer), which vf1 draws.
- The 8 float3 corners are at 0x1805ec900: ±0.5. The 7th argument, the scale flag (r12b = 0), is clear.
- The 36 u32 indices are at 0x1805ec960, 1-based: 1 3 2, 1 4 3, 1 5 8, 1 8 4, 2 3 7, 2 7 6, 1 2 6, 1 6 5,
  3 4 8, 3 8 7, 5 6 7, 5 7 8.
- The VS scales the box by near + far around the camera, and the direction is normalised per corner.

**Render state** (VRF VfxRenderStateInfoPixelShader, the same for every pixel combo): cull none, depth test
LessEqual, no depth write, no blending.

**Layer order:** SetupRenderLayers (scenesystem 0x1800babc0) makes "Sky" only when rendersky ≠ 0
(`cmp [rbp+0x10], 0` at 0x1800bbea5). It comes after Forward, Decals, PostDecal and OcclusionQueryIssueLayer, with
layer flags |= 0x1804 and tag +0x6dc = 0xe5fd3c88. The gather 0x1800f3b10 compares the object's tag +0xc4 with
+0x6dc only while layer bit 26 (0x4000000) is clear, checks the required flags at +0x480 and the excluded flags at
+0x488, and ORs 0x1000000000000000 (hidden) into the view's exclusion mask (0x1800f5496). CSkyBoxObjectDesc's
vtable is 0x1805f6508; its sort key vf 0x60 (0x1800369a0) returns the key unchanged.

**Selection:** Hammer's stencil-layer helper 0x180173970(name, ref, flag, tag) ORs 0x1000000 into +0x48 and the
flag into +0x480. Tag 0 sets +0x48 bit 0x4000000, which means any tag. SelectionStencil (ref 5) and
SelectionStencilNoDepth (ref 6) pass tag 0 (r9d = edi = 0), so a selected sky object (flag 0x100000) is drawn into
both stencils whether or not the view draws the sky. The outline then tints the sky like any selected object.

**Several skies** (`sky-order.ts`) [D unless marked]:
- **Sort.** The Sky layer's +0x48 starts at 0 (CSceneLayer base ctor 0x1800c6f90) and gets 0x1804. So
  FUN_1800ed4c0 (per 256-record chunk) picks Batchsort, 0x18010c950 (std::sort). Layer bit 0 would pick
  Fullsort (0x18010c730); bit 1 would skip the sort.
- **Comparator.** Batchsort's comparator (insertion leaf 0x1801112a0) checks, in order:
  1. the object's desc (record +0x18 → +0x18);
  2. record flag bits 3 and 10 (+0x62);
  3. the record's +0x08 resource (null when +0x00 is null), compared as pointers when either is null;
  4. then +0x28, flags & 0x1344, +0x48, +0x20, flags & 0xecbb, the resource's +0x64, and last the int key at +0x58.
- **Sky records compare equal.** CSkyBoxObjectDesc vf4 (0x180036c00) writes 0 at +0x00 and +0x08 (and +0x20,
  +0x28, +0x38), so step 3 returns "not less" for any two sky records. Below 33 records (0xe70 bytes) std::sort is
  only the insertion sort, which keeps equal records in place.
- **The key never decides here.** The gather's key (0x1800f3b10) is computed only while layer bit 1 is clear and
  +0xb48 is 0. It is (√distSq + the object's extra +0x440) × 100, capped to int, and inverted (0x7fffffff − k)
  unless layer bit 36, layer +0x480 bit 1 and object flag bit 1 (without bit 0) are all clear. vf 0x60 returns
  it unchanged.
- **The creation counter.** CreateSkyBoxObject (CSceneSystem vf 0x138 = 0x180155aa0) gives each sky object bounds
  ±100000 (0x1805f64e0 / 0x1805f64f0) and flag 0x2000000000000000. It also stores a global counter, +1.0 per
  object (0x180923edc), at extra +0x440. That counter only matters in a Fullsort layer.
- **Gather order.** Thread_CullView (0x1800ef980) splits each world partition (view +0x1e0 count / +0x1e8
  entries) into blocks of 96 cull records. 0x1800f0130 culls block b into slot b (0xc18 bytes each), and the
  results are joined by index. So the gather sees the partition's 0x30-byte cull records in array order: bounds,
  flags at +0x20, object at +0x28, and the object's +0x20 points back at its record.
- **Array upkeep.** Each world keeps two such arrays: +0xa0 for objects with flag 0x4000000, +0xc0 for the rest
  (records at +0x18, count at +0xc). DeleteObjectForReal (0x1800d6350) removes a record by copying the last one
  into its slot, fixing that object's +0x20, and lowering the count. DeleteSceneObject (0x1800d7250) defers
  objects that have a record (the CSceneSystem +0xf00 list, processed in order by 0x1800d6a40). The array is
  dense over [0, count), so a new record goes at the end [I: the insert site is not traced].
- **Hammer's side.** CSkyboxHelper::vf2 hands its objects to the binding's CSimpleSceneObjectContainer list
  (0x18143f1a0 → 0x1814470d0). Destroying a container deletes its object (container vf4 0x18143f370 → scenesystem
  vf 0x80). On an update, the new objects are appended, then the deferred delete moves them into the old slots.
  So an env_sky keeps its place from its first scene objects on, and a new one goes last.
- **Result.** Every sky covers the view at the same depth and writes none, so the last in cull-record order is
  the one seen.
- **Browser.** The order is kept per session. env_skys present when the document is first drawn take node order.
  Hammer's load updates the bindings in parallel (CToolScene::UpdateDirtySceneObjects 0x181444750), so in Hammer
  the order among them is a race [I]. An env_sky that appears later (created, pasted or undeleted) goes after all
  present ones.
- [O] Deleting any scene object of the world moves the array's last record into its slot. When that record is a
  sky's, the sky jumps ahead of the others. That depends on every scene object of the map, which the browser does
  not keep.

**Browser** (`SkyboxSky.tsx`, `view-sky.ts`):
- It draws the SkyBox object of the drawn env_sky that is last in creation order (above) on the scenesysBox mesh
  (`SKY_BOX_VERTICES` / `SKY_BOX_INDICES`), with sky.vfx's VS and render state, through the Sky layer's camera
  (below): world matrix = translation to the eye × scale 1001 (`SKY_NEAR` + `SKY_FAR`). Its projection
  (`uSkyProjection`) is the view's, with the z row of near 1 / far 1000. g_flFarPlane = 1000 and
  g_vCameraPositionWs = 0. The view's depth is three.js's standard one, which maps to the same [0, 1] window depth
  as Hammer's. `view-sky.test.ts` checks the cover distances below.
- The draw order is renderOrder 0.25: after the opaque world, before the grid and the tool layers.
- The pixel program is the one above, with all fog combos as uniforms (one program, linked through compileAsync),
  and the view's own encode (view-encode.ts: tonemapped in the lit modes, sRGB otherwise).
- The per-view fog block is 0, because no fog controller is ported. So fog type 1 leaves the colour, and type 2
  blends toward black.
- When the env_sky is selected, a colour-less copy of the box sits on the pick layer under its node group, so the
  selection outline's stencil passes take it.

**The Sky layer's camera** (scenesystem 20261124, rendersystemdx11 20261124) [D unless marked]:
- **The frustum.** SetupRenderLayers (0x1800babc0) builds a CFrustum at rbp+0x20 just before it makes "Sky"
  (0x1800bbeae–0x1800bbf17). It starts from the default frustum (FUN_1804a7160, a copy of the static at
  0x180897470). Then it sets these fields (float offsets):
  - +0x00 origin = (0, 0, 0) (0x1805e4770).
  - +0x0c angles, +0x18 FOV and +0x1c aspect, copied from the view's own CFrustum at view +0x10 (+0x1c..+0x2f).
  - +0x20 zNear = 1, +0x24 zFar = 1000, +0x28 / +0x2c = −1, −1 (0x180601050: 1.0, 1000.0, −1.0, −1.0). The last
    two are the ortho sizes, unused while FOV ≠ −1.
  - +0x170 = (−1, −1, 1, 1) (0x180600ae0): the projection window in NDC, i.e. the whole viewport.
- **The matrices.** FUN_1804a9a10 makes the view matrix from origin and angles (FUN_180499c20 → +0x1a8). Then
  FUN_1804a94d0 builds the projection, with FUN_1804a9000(near, far, fov, aspect, window).
  - Its z row is f / (n − f), n·f / (n − f), with w = −z. That is [0, 1] depth: 0 at near, 1 at far.
  - A second copy with far = ∞, times the reverse-Z matrix at 0x1805acd60 (z' = w − z), goes to +0x308. Byte
    +0x181 = 1 marks a perspective frustum.
- **Handing it to the layer.** The view's vf1 AddRenderLayer("Sky") returns the layer, and the layer's vf4
  (0x1800c72a0) copies the 0x420 bytes into a new block at layer +0x8b0. The layer report (0x1800c8490) prints that
  block as "Frustum Override Count".
- **The layer's per-view buffer.** FUN_1801004c0 calls FUN_1800e9750(layer + 0x8c0, view, layer, …). It uses
  layer +0x8b0 instead of view +0x10 when the override is set. It rebuilds the matrices only when layer +0x48 bit 38
  is set; the Sky layer's flags are 0x1804, so it is not. 0x1800e8e40 then fills PerViewConstantBuffer_t from the
  frustum:
  - g_vCameraPositionWs 0x1a0 = origin = 0.
  - g_flNearPlane 0x178 = +0x20 = 1.
  - g_flFarPlane 0x17c = +0x24 = 1000.
  - World-to-projection (0x1800e8c90) = +0x288, and the projection = +0x208.
  - The 0x1d0 depth-linearisation terms = n·f, f − n, −f.
  - The infinite reverse-Z copies (+0x388, +0x308, far = ∞) are used only when CSceneSystem +0x2a50 is set.
- **No reversed depth.** CSceneSystem +0x2a50 comes from IRenderDevice ("RenderDevice003") vf 0x540 (0x1800e5eb4).
  In CRenderDeviceDx11 that is 0x180039400, which returns +8. The device's vf 0x7d8 (0x18003af90) sets +8 at
  0x18003d047:
  - The value is GetGameInfoBool("RenderSystem/UseReverseDepth"), and its default is the value of
    "RenderSystem/Use32BitDepthBuffer", whose own default is 0.
  - Neither key is in game/csgo/gameinfo.gi (or in core's), so both are 0.
  - The depth clear value +0x1688 is then 1.0 (0x1803fceb4); it would be 0 with reversed depth.
  So the world and the sky both use plain [0, 1] depth.
- **The viewport.** The Sky layer gets the same viewport arguments (rbp−0x20 / rbp−0x40) as the other layers
  (ToolsUtil Opaque at 0x1800bbfe6). [I: the viewport's depth range is not read; it is the one the world's layers
  use.]
- **Depth clamp.** Not needed. The box spans 500.5 to 866.9 units from its camera, inside near 1 and far 1000, so
  no visible part is clipped.

**What that does to the picture.** sky.vfx's VS places the box at 0 + corner × (1 + 1000), so it spans ±500.5
around the sky camera. It projects the box with the view's rotation, FOV and aspect, so every pixel shows the same
direction as in the view. Its depth is the sky camera's: d_s = 1000·(z − 1) / (999·z), where z is the box point's view
depth. LessEqual against the world's depth d_w = f·(D − n) / (D·(f − n)) (view near n = 10, far = BackPlane) means
the sky covers any world surface where d_s ≤ d_w.
- With the default BackPlane (25000), looking straight at a box face (z = 500.5), the sky covers surfaces past
  D ≈ 7150. Toward a box corner (z = 866.9) it covers them past ≈ 18050.
- With BackPlane 1000 the face threshold is ≈ 910.
- So it is not (near + far) / 2 of the view, which the view's own camera would give: distant map geometry is cut
  off by the sky, in a box-shaped pattern.
- Fog type 1 measures |n × g_flFarPlane| with the sky's far (1000), not the view's.

**The selection stencils** draw the same object in Hammer's own stencil layers (0x180173970). No frustum override
is set on them [I: not traced beyond SetupRenderLayers], so they use the view's camera: the box is near + far of
the view around the eye.

- [O] An orthographic view (FOV −1 copied into the sky frustum) would get FUN_1804a94d0's ortho branch, with sizes
  −1, −1. It is not ported, because the sky draws only in view types 3 and 5. The browser uses the view's camera
  there.
- [O] Render mode 8 (Asset Tag View) and the GPU modes set rendersky, but the browser has no CS2 rendering for
  them, so there is no sky in those modes.
