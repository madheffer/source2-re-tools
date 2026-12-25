# Render notes: particles on glass, the meter, 2D views, texture arrays (branch close-render-notes, 2026-12-25)

Read a second time: see I_CLOSED_G42_NOTES_RECHECK.md.

Binaries are the 20261124 builds; hammer.dll addresses of the 2D view are 20261112. Base next-int a4de301b. Code paths are under `web/src/features/`.

## Closed

| item | read | answer | change |
| --- | --- | --- | --- |
| PARTICLE_RENDER.md: C_OP_RenderProjected on translucents | client 0x180b7f300 → 0x180b1e660 (g_pMeshSystem vf 0x80), 0x1811d7300, 0x1811d1510; the flag 0x1000000000 as an immediate in client, scenesystem, toolscenenodes, pet, modeldoc_editor, assetpreview, particles | A particle's decal is made by the call that makes an env_decal's, and one function builds both decal runs over them. So it draws on opaque surfaces first and on static translucent ones after the passes. No object of a tool scene is static but map nodes | `particle-render/projected-glass.ts`, `projected-renderer.ts`, `decal-surfaces.ts`, `decals/translucent-decal.ts` |
| PARTICLE_RENDER.md: the exposure meter's second draw | client 0x1811dd410 (the passes and "ToolsUtil Translucent" come before the post chain), 0x1811ec180 → 0x181215e80 (the histogram is of the finished scene colour) | The measured picture has the translucents of the moment-based passes | `tonemap/view-meter.ts`, `map-post/view-post.ts`, `materials/linear-view.ts` `sceneDepth` |
| PARTICLE_RENDER.md: a 2D view's near plane | hammer 0x18016e650, 0x181422890, 0x180171540, 0x180054150; client 0x181202c70 (+0x25c / +0x260) | near 10 (NearPlane), far 56755.84, the camera half of that behind the plane through the world origin | `workplane/view-orient.ts`, `viewport/components/ViewController.tsx` |
| LIGHTS.md: `simple_water`'s unset texture | the shader's variables (g_tReflection, an attribute) and modes; materialsystem2 0x18000b8d0, client 0x181204b40; three's WebGLState.js | No tool view draws the shader's colour (it has no ToolsVis mode). A read would be zeros on both sides | note only |
| csgo_customglove and csgo_customglove_preview without pattern paint in a map view; the six de_cache blends without fog | `sampler-plan.ts`; the files' sizes, formats and mips from the shared backend | Same-shaped material textures are read as layers of one array of their stored blocks, only where the plan without arrays leaves an engine texture out or does not exist. Counts: SHADERS.md §5.0 | `materials/fit-textures.ts`, `cs2-compressed.ts`, `sampler-plan.ts`, `texture-stream.ts`, `program-census.ts`, `lib/cs2-shader/fold.ts` |

Found on the way: the browser's 2D camera stood 20,000 units behind the work plane's origin with its near plane at 1, so geometry more than
20,000 units nearer than that plane was cut off. It has Hammer's range now. And csgo_customglove has no ToolsVis mode (`config/shader-layers.ts`): with its program, a map
view draws only its depth, as Hammer's does, where it showed the stand-in look.

## Confirmed (stale notes, no code change)

- PARTICLES.md, the SequencePicker popup: ported whole (`SequencePickerPopup.tsx`, `sequence-picker.ts`), the text conversion too.
- PARTICLES.md, `ParticleAssetPreview`'s grid and the thumbnails' framing and moment: read earlier in assetpreview (PARTICLE_SIM.md §11.8).

## Not closed

| item | why | what a mapper sees |
| --- | --- | --- |
| Multisampled depth of the passes (PARTICLE_RENDER.md) | WebGL2 cannot read one sample of a multisampled depth; a resolve gives sample 0 or the driver's choice, Hammer takes the farthest | a pixel's width at the edge of a solid in front of smoke or glass can differ |
| `distance-to-transform.ts`, lanes past the count | what they hold depends on every operator that wrote whole blocks before | with "additive" and "active range" on, one of the last three particles may not double when Hammer's does. None of the 55 uses in the game's particles has "additive" |
| `point-vector.ts`, a lone particle's block | the same | a system of one particle left may point another way. In the four systems of the game with the operator nothing else writes the field, so what is ported holds |
| Attribute 0x98bed7f6 (ASSETBROWSER.md) | its name is unknown and no shipped shader or material has it; the object flag it sets (8, as an `overlay` material's) has no reader found | nothing with shipped content |
