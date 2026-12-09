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
  csgo_water / csgo_water_fancy false (docs/re/MESH.md §4.23). Water draws white (Opaque) and then green.

[I] IS_OPAQUE / IS_TRANSLUCENT follow the material's translucency (F_TRANSLUCENT): 0x1800d40f0 keeps bits 0..2 as
they are, the setter was not traced. [I] The filter is per object; the browser applies it per draw (one draw =
one material), which differs only for an object mixing opaque and translucent materials.
[O] Which shaders declare bNeedsDynamicRefractionMap / bDisableDynamicRefractionMap: their `_features.vcs` blocks
are compressed and the thumbsrv shader dump was not usable this session; a material's own attributes are honoured.

Static world overlays are not in these lists: scenesystem draws "Static World Overlays" through a layer callback
(vf 0x58, 0x1800bc700), not by object flags [D]; the browser's static overlays draw no overlay wireframe.

## 3. The program: csgo_tools_wireframe [D]

The csgo materials' ToolsWireframe mode (SHADERS.md: ToolsWireframe("csgo_tools_wireframe.vfx")). Render state
(from `/shaderinfo` vars): FillMode 1 (wireframe), CullMode `F_RENDER_BACKFACES ? 0 : 1`, DepthEnable
`exists(shadervar_wireframedepthenable) ? … : 1`, DepthWriteEnable `… : 0`, BlendEnable `… : 0`,
SlopeScaleDepthBias −0.5, DepthBiasClamp −0.0005, StencilEnable 1, StencilFunc 5, StencilRef 1.

Vertex program: instance colour from g_instanceBuffer `_m0` (RGBA8), RGB sRGB → linear, times
`PerViewConstantBuffer_t._m2.xyz`, alpha kept; position through g_transformBuffer. Pixel program:
`g_flOverrideColor.w >= 0 ? g_flOverrideColor : colour`, g_flOverrideColor =
`exists(shadervar_wireframeoverridecolor) ? … : float4(1,1,1,-1)` (no layer sets it).

[I] `PerViewConstantBuffer_t._m2` is g_vWireframeColor (the name is in materialsystem2's per-view buffer field
table, 0x18010d485) filled from the layer's "wireframecolor": no DLL reads 0xd8f8986e as an immediate, and the
layer colour is the only per-layer colour SetupRenderLayers sets. So a reflective object's lines are its instance
colour with red and blue zeroed.

## 4. Browser

`web/src/features/wire-overlay/`:

- `wire-layers.ts`: the layer table (colour, required flag, depth from +0xbc) and `wireClassOf` (material →
  flags + cull); `wire-class-cache.ts` learns each material from thumbsrv `/material` once.
- `wire-batches.ts`: per view, one BatchedMesh per layer and cull mode (at most 6 draws whatever the map). A part is
  its render triangles (position only, unindexed; model draws unindexed once per model + body-group mask + draw and
  shared by every placement), its transform and instance colour. Reservations are multiples of 3 vertices, so
  `gl_VertexID % 3` is the corner.
- `wire-material.ts`: csgo_tools_wireframe's state: barycentric edges within a pixel (≈ the rasteriser's lines, as
  decal-wire.ts), cull back unless F_RENDER_BACKFACES, depth test from the layer, no depth write, no blend, slope
  bias −0.5 [I: sign], colour = instance colour × layer colour; drawn after the scene (render order 1e6 + layer).
- `hooks/use-wire-parts.ts` + `WireOverlayContext`: MeshNode (its shown parts, any shaded mode) and EditorModel
  feed the batches only while the view's overlay draws (Scene.tsx: +0xbc != 0 and not Wireframe); off, they do
  no work. Changes re-place only the part that changed; a material's parts move when its class arrives.

Cost (cache_zoo, 1542 nodes, headless Edge, Fullbright): overlay on adds 3 draws (306 → 309 calls; 893 opaque +
73 two-sided + 3 translucent instances); the toggle's frame is ~280 ms the first time (programs link, ~970 parts
placed, model draws unindexed), 1 → 2 is a depth-state flip (no frame over 17 ms), off ~150 ms (parts removed).

Not ported [O]: the stencil test (StencilFunc 5, ref 1); the per-object (rather than per-draw) filter; tool-scene
objects (entity helpers) are not map scene objects with these flags and draw no overlay [I].
