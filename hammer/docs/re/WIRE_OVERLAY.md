# Wireframe overlay (F8, ToggleWireframeOverlay): the object layers

Sources: hammer.dll 20261112 in Ghidra (ReVa :8081; CMapView::SetupRenderLayers 0x180173d60, same address in
20261124), scenesystem 20261124 (Ghidra), `csgo_tools_wireframe` read back through thumbsrv `/shader` and
`/shaderinfo` (VRF over `game/csgo/shaders_vulkan_dir.vpk`, 20261124). Tags as in docs/REVERSING.md:
[D] decompiled / read, [I] inferred, [O] open. The decal layer is docs/re/DECALS.md §5.

## 1. The layers [D]

`ToggleWireframeOverlay` (PaneContainer, F8; 0x1801ede70) cycles view +0xbc 0 → 1 → 2. SetupRenderLayers reads
+0xbc only when the draw mode (+0x88) is not 0 (3d Wire, and the 2D views' Wireframe shading), and when it is
non-zero adds four layers right after `GpuCullToolsSelection`, each through the view's vf 0x8 (AddRenderLayer) with
the shader mode "ToolsWireframe" (MurmurHash2 seed 0x31415926):

| layer | "wireframecolor" 0xd8f8986e | shadervar_wireframedepthenable 0xe75c960c | object filter |
| --- | --- | --- | --- |
| Wireframe Opaque | (1,1,1,1) | +0xbc == 1 | layer +0x480 \|= 1 |
| Wireframe Translucent | (1,1,1,1) | 0 | layer +0x480 \|= 2 |
| Wireframe Decal | (1,1,1,1) | 0 | layer +0x490 \|= 0x8000, +0x498 \|= 0x10000 |
| Wireframe Reflective | (0,1,0,1) | 0 | layer +0x480 \|= 0x80000000 |

The attributes go into the layer's attribute set (layer +0xe0 `RenderAttributes_SetVec4` 0x180120180, +0x1f0
`RenderAttributes_SetInt` 0x18011fcd0). The Reflective layer's vf 0x18 is called with 1, the others with none.

## 2. What the filter bits select [D]

Layer +0x480 is the layer's required scene-object flags. scenesystem's own pipeline builder (0x1800babc0) fills the
same field for its layers: Forward `|= 0x1000000001`, "ToolsUtil Opaque" `|= 1`, Translucent and "ToolsUtil
Translucent" `|= 2`, OcclusionQueryIssueLayer `|= 0x800000000`, PostDecalForwardNoDecals `|= 0x200000001`; +0x488
holds the excluded flags (PostDecalForwardDynamic `|= 0x1200000100`). The flag names come from scenesystem's flag
printer 0x1800c7c30: 1 IS_OPAQUE, 2 IS_TRANSLUCENT, 4 ALPHA_TESTED, 8 HAS_OVERLAY, 0x100 VIEWMODEL_LAYER,
0x10000 TOOLSCENE_OVERLAY_LAYER, 0x20000 TOOLS_UNLIT_LAYER, 0x80000 / 0x100000 / 0x200000 HAMMER_PREFAB /
SELECTION / ENABLED_STENCIL_LAYER, 0x80000000 NEEDS_DYNAMIC_REFLECTION_OR_REFRACTION, 1<<32 REFLECTS,
1<<33 DOES_NOT_ACCEPT_DECALS, 1<<36 STATIC_OBJECT, 1<<38 CAST_SHADOWS_ENABLED, 1<<39 MATERIAL_SUPPORTS_SHADOWS, …

So the three object layers draw:

- **Opaque**: every scene object with IS_OPAQUE (map meshes, models with opaque materials);
- **Translucent**: every scene object with IS_TRANSLUCENT;
- **Reflective**: every scene object with NEEDS_DYNAMIC_REFLECTION_OR_REFRACTION. scenesystem 0x1800d40f0 sets
  that bit from the object's materials: for each material, BoolAttribute `bNeedsDynamicReflectionMap`, then
  `bNeedsDynamicRefractionMap` (token 0xa8dd60ee = murmur2 of the lower-cased name; absent → the reflection value),
  cleared by IntAttribute `bDisableDynamicRefractionMap`; either sets 0x80000000 (and reads flWaterDepth /
  flWaterStart for the reflection setup). Shaders: simple_water declares bNeedsDynamicReflectionMap true,
  csgo_water / csgo_water_fancy false (docs/re/MESH.md §4.23). simple_water draws its own wireframe program (§3):
  blue, in Reflective alone (corrected 2026-12-24): a reflective object's draw goes through scenesystem 0x1800ebf80, which
  returns without drawing where the layer has no reflection targets, unless the layer's vf 0x18
  (m_bDisableReflectionsAndRefractions) was called with 1, and of the four only Reflective does that (LIGHTS.md §14.3).

**Who sets IS_OPAQUE / IS_TRANSLUCENT [D].** meshsystem builds each draw's flags from its material (0x180027160,
material vf 0x50 IntAttribute / vf 0x48 BoolAttribute): IntAttribute `translucent` (0x4adb6806) → 4, else
BoolAttribute `bShaderBlended` → 8, else 1; BoolAttribute `overlay` → `flags & ~5 | 0x10`; `alphatest`
(0xf25a4e33) → |2 (draw-level). 0x180027830 ORs every draw's flags and 0x1800279d0 calls the object's vtable
slot 0xd0 = 0x180012150, which maps `union & 5`: 4 → IS_TRANSLUCENT, 1 → IS_OPAQUE, 5 → both, 0 → unchanged (an
object of only overlay or shader-blended draws is in neither set); bit 0x4000 clears the draw bits. Single-material
scene objects (scenesystem 0x1800d5de0): translucent → 2, else 0xc000000001 (1 when bool 0xe0be7b6e is set).
Projected decals are created with 0x300000000 (neither).

**The filter is per draw [D].** After the object passes the layer's flags, each draw passes a draw mask
(scenesystem 0x180078170 → 0x1800d2620 / 0x180076f80): required = layer +0x4a0 | (layer requires IS_TRANSLUCENT ?
4 : layer requires IS_OPAQUE ? 1 : 0), drawn iff `(drawFlags & required) == required`. So Opaque draws the opaque
draws, Translucent the translucent draws, and Reflective every draw (overlay ones too) of an object that has any
reflective material. Two exceptions do not reach the editor's map objects (alpha 1): an object with flag
0x20000000 and view alpha < 1 drops the 4 requirement; the view object's +0x65 clears both.

**The attributes come from the shader [D].** IntAttribute / BoolAttribute read one store: the material's own
m_intAttributes (materialsystem2 20261124 0x18000cb40), written over by its shader's (0x18000fa90 → 0x18000e690, stages in the order
vs, ps, gs, cs, psrs, rtx, ms of the table 0x180148f48; the render state program alone has csgo_complex's `overlay`, F_DEPTH_BIAS &&
F_TRANSLUCENT, and csgo_beachfoam's `translucent`: `renderState` in the table): each static combo carries an attribute list (VRF
`VfxStaticComboData.Attributes`), constants or dynamic expressions over the features. `tools/re/shader_attrs`
(VRF over shaders_vulkan_dir.vpk, csgo before core as the search path) dumps them for every CS2 shader (since 2026-12-24
the vertex programs too, `vertex`, and the defaults of the parameters the expressions read, `defaults`) and
`compress.mjs` keeps the combos each value depends on → `web/src/data/shader_attributes.json`. Every such combo
is a material feature (StaticCombo( S_X, F_X )). The attributes found: `translucent` (31 shaders: true under
S_TRANSLUCENT, F_BLEND_MODE 1/3–6 for csgo_static_overlay / csgo_unlitgeneric, csgo_glass unless
F_OPAQUE_CUBEMAP_REFRACTION, always for water, refract, effects, spritecard …; generic / visualize_*
`F_TRANSLUCENT ? 1 : 0`), `overlay` (csgo_static_overlay true; csgo_decalmodulate, csgo_lightmappedgeneric,
generic `F_OVERLAY ? 1 : 0`; csgo_vertexlitgeneric `(F_TRANSLUCENT && F_DEPTH_BIAS) ? 1 : 0`); no shader declares
bShaderBlended. bNeedsDynamicReflectionMap: simple_water true, csgo_water / csgo_water_fancy false;
bNeedsDynamicRefractionMap: csgo_water false; bDisableDynamicRefractionMap: csgo_water_fancy false. No other
shader declares the three, so in CS2 only simple_water (or a material setting them itself) is reflective.

**The program has to exist [D].** CMaterial2::GetMode (materialsystem2 0x18000b8d0) returns null for a mode the
shader lacks ("is requesting a bad mode"), so a draw whose shader has no ToolsWireframe mode draws nothing. The
MODES blocks (same dump): 33 csgo shaders and core generic / simple / luminaire use csgo_tools_wireframe; cables,
grasstile, simple_water, solidcolor, spritecard, visualize_* and tools_modelviewer_wireframe /
tools_visualize_tangent_frame have their own S_MODE_TOOLS_WIREFRAME combo; every other shader (csgo_skybox …) none.

Static world overlays are not in these lists: scenesystem draws "Static World Overlays" through a layer callback
(vf 0x58, 0x1800bc700), not by object flags [D]; the browser's static overlays draw no overlay wireframe.

## 3. The program: csgo_tools_wireframe [D]

The csgo materials' ToolsWireframe mode (SHADERS.md: ToolsWireframe("csgo_tools_wireframe.vfx")). Render state
(from `/shaderinfo` vars): FillMode 1 (wireframe), CullMode `F_RENDER_BACKFACES ? 0 : 1`, DepthEnable
`exists(shadervar_wireframedepthenable) ? … : 1`, DepthWriteEnable `… : 0`, BlendEnable `… : 0`,
SlopeScaleDepthBias −0.5, DepthBiasClamp −0.0005, StencilEnable 1, StencilFunc 5, StencilRef 1 (the raw var
table; VRF's .vfx printer shows float states as 0).

**Rasterizer state [D].** rendersystemdx11 20261124 0x180047420 builds the D3D11 state (device vf 0xb0) from a 0x10-byte
description, one for each handedness (FrontCounterClockwise 1, then 0): FillMode +0 (0 → solid 3, 1 → wireframe 2;
table 0x1803f3870), CullMode +1 (0 → none, 1 → back, 2 → front; 0x1803f3860), DepthClipEnable +2, MultisampleEnable +3,
DepthBias +4, DepthBiasClamp +8, SlopeScaledDepthBias +0xc, ScissorEnable 1, AntialiasedLineEnable 0. materialsystem2
0x18000a250 and 0x1800a2fc0 start the description as solid, back, depth clip on, multisample on, biases 0; the program
sets none of the last two switches. The browser sets the same through `materials/line-fill.ts`: WEBGL_polygon_mode's
line mode, POLYGON_OFFSET_LINE and EXT_polygon_offset_clamp.

**Stencil [D].** Source 2 comparison enum 0 Never, 1 Less, 2 Equal, 3 LessEqual, 4 Greater, 5 NotEqual,
6 GreaterEqual, 7 Always; op 0 Keep, 1 Zero, 2 Replace, 3 IncrSat, 4 DecrSat, 5 Invert, 6 Incr, 7 Decr; masks
default 0xff, ops Keep. So a line draws where the stencil is not exactly 1. The wireframe layers run before
SetupRenderLayers' ClearStencil (line 835; then the selection_stencil target and the selection stencils), so the
scene's own stencil writes count. Writers among the CS2 shaders (all var tables): only csgo/solidcolor
(StencilEnable `F_DISABLE_STENCIL_WRITE ? 0 : 1`, PassOp 2 Replace, Ref 1); core generic / solidcolor write too but
are shadowed by the csgo shaders. Most csgo shaders test (StencilFunc 5, Ref 3, ReadMask 1, WriteMask 254) and
write nothing. So the overlay skips the pixels of solidcolor surfaces. core generic's own wireframe program
(blended, writes 1) is not used in CS2 (csgo/generic shadows it).

**Own ToolsWireframe programs [D].** A shader's MODES block can name its own S_MODE_TOOLS_WIREFRAME combo instead
of csgo_tools_wireframe. Their state is the static combo's stored RasterizerStateDesc / DepthStencilStateDesc
(VRF over the vcs, S_MODE_TOOLS_WIREFRAME = 1), which also holds what the engine's common wireframe defines add
to the .vfx (simple_water's .vfx declares only StencilRef, yet its combo stores FillMode Wireframe and slope −0.5):
- solidcolor: FillMode Wireframe, CullMode Back, slope −0.5; pixel = vertex output = linear instance colour ×
  PerViewConstantBuffer_t._m3 (generic's layout, g_vWireframeColor); BlendEnable, SrcBlend One, DstBlend One,
  SrcBlendAlpha Zero, ColorWriteEnable0 R|G|B; DepthFunc F_IGNOREZ ? Always : LessEqual, DepthWriteEnable
  !F_DISABLE_Z_WRITE (the layer's depth shadervar is not read); StencilEnable !F_DISABLE_STENCIL_WRITE, PassOp
  Replace, Ref 1.
- simple_water: FillMode Wireframe, CullMode Back, slope −0.5; pixel = (0, 0, 1, 1), the layer colour unused;
  DepthTestEnable, LessEqual, no depth write; StencilEnable, Always, ReadMask 255, WriteMask 1, PassOp DecrSat;
  no blend.
- cables (lit cable shading), grasstile (a per-view colour), spritecard, visualize_*, tools_modelviewer_wireframe,
  tools_visualize_tangent_frame: shaders of ropes, grass tiles, particles and debug visualisers, which are not
  map-object parts of the overlay in the editor.
Base CS2 materials on them (VRF scan of csgo and core pak01, 23 982 vmat_c): solidcolor
`materials/dev/glowproperty.vmat` (runtime glow) and simple_water `materials/dev/mirrortest.vmat` (core).


Vertex program: instance colour from g_instanceBuffer `_m0` (RGBA8), RGB sRGB → linear, times
`PerViewConstantBuffer_t._m2.xyz`, alpha kept; position through g_transformBuffer. Pixel program:
`g_flOverrideColor.w >= 0 ? g_flOverrideColor : colour`, g_flOverrideColor =
`exists(shadervar_wireframeoverridecolor) ? … : float4(1,1,1,-1)` (no layer sets it).

[D] The layer colour reaches the program through PerViewConstantBuffer_t +0x270: scenesystem 0x1800e9750 (the
per-view constant fill) looks up hash 0xd8f8986e ("wireframecolor") in the layer's attribute set (layer +0xe0, where
SetupRenderLayers' FUN_180120180(layer + 0x1c * 8, 0xd8f8986e, colour) stores it; an SSE match against the sorted
token table at 0x1806011b0) and writes it, default (1, 1, 1, 1), to +0x270 / +0x278. The same function writes
g_vFrameBufferCopyInvSizeAndUvScale at +0x210, and g_vWireframeColor is the field after it in materialsystem2's
PerViewConstantBuffer_t name table (0x18010d485). csgo_tools_wireframe's vertex SPIR-V reads its colour factor
(`_m2`) at member offset 0x270 (`_m0` 0x0 g_matWorldToProjection, `_m1` 0x180 g_vWorldToCameraOffset), solidcolor's
(`_m3`) too. So a reflective object's lines are its instance colour with red and blue zeroed.

## 4. Browser

`web/src/features/wire-overlay/`:

- `wire-layers.ts`: the layer table (colour, required flag, depth from +0xbc), `drawFlags` / `reflectiveOf` /
  `wireClassOf` (material → draw flags, reflective, cull, ToolsWireframe mode, stencil) through
  `materials/shader-attributes.ts`, and `layersOf(class, objectReflective)`; `wire-class-cache.ts` learns each
  material from thumbsrv `/material` once (and an own-mode shader's stencil from `/shaderinfo`).
  A material that is missing is the error material (resourcesystem 0x180008220 gives a failed load the type's error
  resource; materialsystem2 0x1800022f0 names it "VMatError", `materials/error.vmat`), whose shader `error.vfx` has the
  Default mode only (csgo and core, by their features files): its draws have no lines [D 2026-12-23]. [browser] One not
  fetched yet draws none either, until its parameters arrive.
- `wire-batches.ts`: per view, one BatchedMesh per layer and cull mode (at most 6 draws whatever the map). A part is
  its render triangles (position only, unindexed; model draws unindexed once per model + body-group mask + draw and
  shared by every placement), its transform and instance colour. Owner keys are `<object>:<part>`: an object counts
  its reflective parts, and its first (last) one puts (takes) every part of it in (out of) Reflective. Reservations are multiples of 3 vertices, so
  `gl_VertexID % 3` is the corner.
- `wire-material.ts`: csgo_tools_wireframe's state: the rasterizer's wireframe fill (`line-fill.ts`, §3
  "Rasterizer state"; [browser] barycentric edges within a pixel where WebGL has no polygon mode), cull back unless F_RENDER_BACKFACES, depth test from the layer, no depth write, no blend, slope
  bias −0.5 toward the camera [D: plain [0, 1] depth in Hammer (SKYBOX.md "No reversed depth": UseReverseDepth 0,
  clear 1.0), so D3D11's SlopeScaledDepthBias −0.5 lowers depth like GL's polygon offset factor −0.5; the program's
  RenderState vars (ShaderDump 2026-12-11: BlendEnable, CullMode, DepthBiasClamp, DepthEnable, DepthWriteEnable,
  FillMode, SlopeScaleDepthBias, StencilEnable, StencilFunc, StencilRef) hold no DepthBias, so the constant bias is
  0 (the port's units −1 had no source, now 0); solidcolor's and simple_water's wireframe programs declare no bias
  state at all (now none in the port; `WireProgram.slopeBias`, test `wire-programs.test.ts`). DepthBiasClamp
  −0.0005 is EXT_polygon_offset_clamp's], stencil NotEqual 1 (`CSGO_WIRE_STENCIL`), colour = instance colour × layer colour; drawn
  after the scene (render order 1e6 + layer). `wire-programs.ts` holds the reachable programs' states
  (csgo_tools_wireframe, solidcolor, simple_water); a non-csgo program gets its own batch with its colour, blend,
  depth and stencil, and the overlay value moves only csgo_tools_wireframe's depth test.
- `materials/stencil-state.ts`: a program's stencil state from its var table, applied to every CS2 material in
  `cs2-material.ts` (solidcolor writes 1, the csgo shaders test bit 0); `models/selection-outline.ts` clears the
  stencil first, as ClearStencil. One stencil state for both faces is exact [D]: across every shader's tables the
  only Back* state is BackStencilFunc, `F_RENDER_BACKFACES ? 5 : 7` in the csgo shaders (back faces culled unless
  F_RENDER_BACKFACES, then equal to StencilFunc) and csgo_projected_decals' copy of its StencilFunc.
  The csgo shaders keep their render state in the Features table only, so `stencilVars` reads PixelShader then Features.
- `hooks/use-wire-parts.ts` + `WireOverlayContext`: MeshNode (its shown parts, any shaded mode) and EditorModel
  feed the batches only while the view's overlay draws (Scene.tsx: +0xbc != 0 and not Wireframe); off, they do
  no work. Changes re-place only the part that changed; a material's parts move when its class arrives.

Cost (cache_zoo, 1542 nodes, headless Edge, Fullbright): overlay on adds 3 draws (306 → 309 calls; 893 opaque +
73 two-sided + 3 translucent instances); the toggle's frame is ~280 ms the first time (programs link, ~970 parts
placed, model draws unindexed), 1 → 2 is a depth-state flip (no frame over 17 ms), off ~150 ms (parts removed).

Cost after the per-draw / stencil port (same map): overlay 1 adds 3 draws (597 → 600 calls; 887 opaque + 73
two-sided opaque + 8 translucent instances), 1 → 2 no frame over 33 ms; the class table is a 6 KB JSON read once.

Live check of the Reflective layer and simple_water's program (same map, three meshes given
`materials/dev/mirrortest.vmat`): their 3 parts drew in Opaque and Reflective (now Reflective alone, see §2) with the constant blue, stencil Always /
DecrSat, depth test kept at overlay 2; the csgo batches NotEqual / Keep; 601 calls.

**Which objects reach the layers [D].** A layer copies its flag masks from its view when created (scenesystem
0x180120440: layer +0x480..+0x4ac = view +0x3ce8..+0x3d14, set through the view's vf 0xf8 / 0x100 / 0x118 / 0x120 /
0x140); the view constructor leaves them 0 except +0x3d00 = 0x100 (VIEWMODEL_LAYER excluded, layer +0x498, the field
the Decal layer ORs 0x10000 into). Hammer's RenderView and SetupRenderLayers call none of those setters, so the
wireframe layers exclude only view-model objects: every object of the view's world with the layer's flag draws, helpers
included. What decides is the program: Hammer's own helper materials are tools_wireframe (wireframe_vertex_color*,
fill_vertex_color*), tools_sprite (handle_*, the 124 materials/editor sprites), tools_selection_overlay and tools_grid,
none with a ToolsWireframe mode, so lines, boxes, handles, sprites and the grid draw nothing; sky helpers (sky.vfx)
neither. The helpers with a program are the model helpers (models/editor/*: generic → csgo_tools_wireframe; Hammer
references only models/editor/cordon_helper.vmdl itself, the rest come from FGD editormodel / studio entries), which
the browser draws through EditorModel and so feeds to the batches.
