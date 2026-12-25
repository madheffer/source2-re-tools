# Lit views, layers, water, moving materials and particle lights: second reading (branch recheck-lit, 2026-12-25)

Second reader of I_CLOSED_G32_TOOLSVIS_LIT.md. client, scenesystem, materialsystem2, meshsystem, worldrenderer, assetpreview, pet, modeldoc_editor, toolscenenodes, particles 20261124; hammer 20261112
where Ghidra was used, 20261124 for byte searches. The browser check and the two full program comparisons are queued and have not run: "Not closed".

## Wrong or missing, fixed

| item | what was read (addresses) | answer | port change |
| --- | --- | --- | --- |
| "an omni light's area light at the light itself (distance 0)" | scenesystem 0x1801b14b0, view +0x10 | the case is D = 0, a light with a direction and no place: its luminaire is a million units along the direction from the view's origin | `lights/luminaire.ts`, `barn-record.ts` (`eye`), `map-lights/lighting-images.ts`; the unicorn vectors have such a light |
| "tool scenes have no scene copy, water there refracts nothing" | client 0x1811d94f0, 0x1811da48b (attribute 0x7cc6c504 is 1 when absent, while +0x1c8 is 0); only client.dll names the two attributes | they have the copies, through the same pipeline | `materials/linear-view.ts` (`drawToolScene`), `scene-copy.ts`, `toolscene-post/tool-scene-pipeline.ts`, `models/thumb-canvas.ts` |
| "a shader is in the forward layers or in ToolsUtil" | client 0x1811dea8b (opaque), 0x1811e1c9c (translucent); the modes of the 264 shipped shaders, dumped again | tools_grid, tools_wireframe and visualize_cloth have both modes and draw in both | `config/shader-layers.ts` (`alsoUtil`), `cs2-material.ts`, `mboit/moment-pass.ts` |
| decals on translucent surfaces: a rule was missing | client 0x181204770 (attribute "AcceptsDecals" 0x934b97e4 false: flag 0x200000000), 0x1811d1510 (+0x488 \|= 0x2000200000000) | an object with such a material (csgo_effects) takes no decal in the second run | `decals/translucent-faces.ts`, `ProjectedDecal.tsx` |
| the vertex programs differ "in the tangent" | csgo_complex's vertex programs of both modes | also in the UV scale by the object's size (g_bTexCoordScaleByModel), ToolsVis alone; 171 of 23,431 csgo materials ask for it. The port draws the ToolsVis vertex program on every map, so it was right; the note was not | a test with the shader's expressions (`material-values.test.ts`); TOOLS_VIS.md |
| the lightmap branch (G32 "Not closed") | scenesystem writes D_BAKED_LIGHTING_FROM_LIGHTMAP (0xf09b8bf7) in five places: 0x180079ec0, 0x180039e20, 0x180077340 (decals), 0x1800fe760, 0x1801aee60 (light binner, its byte +0xf350 from 0x1801a8e4b). The first three and the binner need the object's lighting data (scene object +0xb0 → +0x20) with byte 0 set, or present at all; 0x1800fe760 needs it present. Its writers: worldrenderer 0x18001d58b, 0x18001ee28, 0x180020144 and meshsystem 0x180011140, which passes on what its caller gives. hammer uses WorldRendererMgr001 in 0x1801733a0 (wind), CTerrainGrassTileRenderable::vf2 and CMapGrassTile::vf2 (vf 0x160), toolscenenodes in the two grass classes; assetpreview, pet, modeldoc_editor and particles never | the lightmap textures' names are in worldrenderer.dll alone: the data comes with a compiled world, and no tool loads one. No Hammer or tool view draws these combos | none |

## Confirmed

- **Lit views draw ToolsVis with mode 0** (client 0x181204b40, 0x181202c70). hammer 0x180806a60 has three callers, the barn (0x1808064ff), rect (0x180809082) and omni2 (0x18080b72e) lights: a
  light_environment is never Static. `needsToolsVis` asks for the same lights. View attributes: the port writes multiscattering and cubemap normalization 1 for both program sets.
  On a map without a Static or area light no difference is known beyond what the port already draws with ToolsVis (the vertex programs and the three static combos).
- **HighlightDeprecated** 0x181204770: "Deprecated" (0xa01de040) → 0xb5438c5e.
- **No layer**: GetMode 0x18000b8d0 → 0x18000a150 has no fallback, 0x180037400 returns false, scenesystem 0x180080c50 leaves the draw out; error.vfx 0x180010122. Both lists match the dump. The depth
  prepass (0x181205430, 0x1811d80a0) takes static and dynamic opaque objects, so "only depth" holds.
- **time() and random()**: 0x1800188c0 kind 0, 0x180016950, 0x1800264a0, 0x180017b80: evaluated at every draw, per stage, nothing kept for static objects. The clock 0x1800fc550 is written before the views; FLT_MAX is
  passed by hammer 0x1801850fa, 0x18145c67d, 0x18164b812, assetpreview 0x1806c4afd, pet 0x1803f606d, modeldoc_editor 0x180b53c2d. One exception to "drawn one by one": sc_allow_dynamic_constant_batching with
  a draw call's flag 0x20 (SHADERS.md §7.11.0), on none of 7,533 shipped models read. The port does not have it: an addon's model with it would share one random() in Hammer.
- **Water after the composite**: 0x1811e5280, 0x1811e6020, 0x1811e0606, 0x1811f5d80, in the port's order.
- **Particle lights**: 0x1802ee500 (FX lights: no specular), 0x180379e60, 0x180379ed0, scenesystem 0x1801a1460; C_OP_UpdateLightSource 0x1802733b0 sets no luminaire. The rigs (toolscenenodes 0x180235450, pet
  0x18040f7f0) have radius 0. So the rigs, ModelDoc and the model thumbnails never need the ToolsVis programs; an effect can. No shipped csgo effect read has a SPHERE omni2 light or a light beam.

## Not closed

- **csgo_character and csgo_projected_decals, every static pair**, and more inputs for the other shaders: queued, no result. Until then "the same picture" is a sample for these two (120 of 1,440, about 100 of 1,016).
- **No picture, no timing, no tsc**: the Edge check (water, moving materials, lights, tool scenes, before and after) is queued. Whether the translator takes every program of tools_wireframe (some
  combos have a geometry program) shows there first.
- **Particle lights on map meshes** and **LightingOnly**: closed in I_CLOSED_G35_EFFECT_LIGHTS.md.
