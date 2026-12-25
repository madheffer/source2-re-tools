# Notes in code comments closed on branch code-markers (2026-12-24)

hammer.dll 20261112 unless a module is named (the others are 20261124). Line numbers are those of with-g27 (bced03e0). Read in
the decompile or disassembly and checked with unit tests; nothing here was looked at in a browser or next to Hammer.

## Closed

| marker | read | answer | port |
| --- | --- | --- | --- |
| map-check/map-check-names.ts:9 [O] | 0x180aa9dc0, 0x1808833f0, 0x180993330, 0x180aa9d10, 0x180aa8cd0, 0x180aa8f70, 0x180aa9670 | a `target_source` variable of a prefab's map that the prefab overrides gives its value as a name | such a name is a valid target |
| map-check/map-check-outputs.ts:12 [O] | 0x18082aec0, 0x18082b150, 0x18082ad80, 0x18082b010, 0x180988ac0, 0x180988f10, 0x1809935a0, 0x180993650, 0x180828cb0, 0x180926970 | an entity's own relay plugs are inputs and outputs. Asset game data (+0x570) and point_pulse (+0x510) need FGD entries CS2 does not have | `lib/vmap/relay-plugs.ts` |
| static-overlays/overlay-tool.ts:14 [O] | 0x1803b3bd0, 0x1803b5240, 0x1803b10a0, 0x1802abc00, 0x1800baee0 | the brush node has its own adjustment params: a new quad resets them, the panel's sliders stay | `brushLook` |
| helpers/camera-path-node-helper.ts:5 [I] | 0x1800e5ef0, 0x180856ee0, 0x18083e430, 0x18084f8e0 | the angle is worked out when the node's FOV key comes and kept | `camera-path-node-fov.ts` |
| world-text/world-text-props.ts:41 [I] | client 0x180bf1700; tier0 0x1800345c0, 0x180030dc0 | half a character at the 511-byte cut is "?"; a last backslash is dropped | the same |
| decals/decal-keys.ts:31 [O] | 0x18097c300, 0x1809eaf30, 0x1809eae00, 0x1807f12b0 | no texture size: 128 units; no, missing or below-1 material: 1024 | the same; nothing is written while the server has not answered for the material |
| toolscene-post/tool-scene-pipeline.ts:60 [O] | modeldoc_editor 0x180b542f0; pet 0x1803efbfe, 0x1803e3490, 0x1803f2ea7; assetpreview 0x1806c51d0, 0x1806c1a67 | the linear target is cleared with bytes / 255, not decoded | `toolscene-post/clear-color.ts` |
| toolscene-lighting/scene-light.ts:46 [O] | toolscenenodes 0x180221590, 0x1802217b0, 0x180309540, 0x180221650; hammer 0x1807d2cf0, 0x180856ee0 | without `skyambientbounce` the value is (0, 0, 0, 0): no bounce weight | the same; a map's light keeps (0, 0, 0, 255) |
| map-particles/components/ViewModelMaterials.tsx:3 [O] | 0x180184810 (0x180184cb6, 0x180184cbe) | a wireframe view is not given the particle world | note only. PARTICLE_RENDER.md line 488 has the same marker (not edited here) |
| world-text/text-batches.ts:19 [I] | client 0x1811de9fe; scenesystem 0x1800ed4c0, 0x18010c950, 0x1801112a0 | drawn in the opaque layer, before the sky; that layer sorts by the address of the object's class, so text before or after meshes depends on how the DLLs were loaded | the background draws before the sky (it drew over it) |
| materials/engine-textures.ts:6 [O] | client 0x181202c70, 0x1811ce0f0, 0x1811ca6e9, 0x1811cbe52 | slot 124 frost.vtex, 132 fire.vtex, 136 InfernoInfluence, else well-known 1 | bound; 124 held snow_sparkle.vtex, the 20261015 build's |
| collision/components/ModelCollision.tsx:10 [O] | vphysics2 0x180052d80, 0x18012d350, 0x180130750, 0x180168a80, 0x18016c380, 0x18016ed30; hammer 0x181437600, 0x18141d1f0; rendersystemdx11 0x180047420 | back faces are culled, triangle order as the port exports it | front faces only (was both); test on the box tables |

## Confirmed

| marker | read | answer |
| --- | --- | --- |
| static-overlays/overlay-batches.ts:110 [I] | scenesystem 0x1800babc0, 0x1800bc700, 0x1800ed4c0, 0x18010c730, 0x18010f4e0; hammer 0x180b9e9c0, 0x180b9bc70 | equal Render Orders are ordered by memory addresses: the map does not decide it, the port's order stays |
| materials/cs2-textures.ts:128 and :152 [O], and SHADERS.md §7.7.1 | materialsystem2 0x180032ae0, 0x180008730, 0x18000a250, 0x18002e2e0, 0x18002eb70, 0x180031e90; rendersystemdx11 0x1800482a0, 0x1800069a0 | a sampler without a stored state has the user's filter setting (trilinear or anisotropic) and wraps; the BRDF table and the fog cube have clamped samplers of their own |
| materials/overlay-draw.ts:26 [I] | scenesystem 0x1800d40f0 (0x1800d4ac5..0x1800d4b03), 0x1800f3b10, 0x1800d2620; client 0x1811f27c0; meshsystem 0x180027160, 0x180012150 | an object with an `overlay` material gets the match id "StaticOverlayLayer" and draws in the overlays' layer, where the port has it |

## Not closed

| marker | what is left |
| --- | --- |
| camera-path/camera-path.ts:11 [I] | the position is uninitialised stack (0x1800e9900 local_18, which 0x1800e4f50 does not write): no value to port |
| lib/mesh/stock-solids.ts:64 [I] | a negative side count copies uninitialised stack: no value to port |
| edge-cut/cut-apply.ts:12 [O] | the order is by CMapMesh address, which a browser does not have |
| paint/ao-environment.ts:12 [I] | the order of equal boxes follows the edit history and heap addresses |
| materials/destination-blend.ts:8 [I] | the views' target is 8-bit; needs a linear HDR target for every view |
| instances/prefab-commands.ts:32, prefab-files.ts:8 [I] | files are the account's maps: no folders to remember |
| assets/components/AssetField.tsx:9 [I] | no folder to open from a browser tab |
| menus/menu-state.ts:82 [I] | the session area is always tabbed, by this editor's design |
| materials/cs2-view.ts:55 [O] | why glove_driver_knit_argyle_green draws black: needs renders |
| materials/engine-textures.ts:95 [O] | the ambient occlusion proxy pass (client 0x1811d3e50) is not ported |
| materials/shader-programs.ts:35 | closed 2026-12-25: a map's baked cubemaps and light probe volumes are drawn (LIGHTS.md §14, §15) |
| models/thumb-view.ts:7 [O] | the model thumbnails' sun shadow pass is not ported |

## Stale notes

- entities/key-clipboard.ts: no marker left, its header is right (nestedKeys +0x588, ENTITY_UI.md line 186).
- paint/components/PaintOverlay.tsx:4 [I]: painted meshes draw with their own CS2 programs; the average colours show only until a program is
  linked, or where the browser cannot draw it. Note rewritten.
- sessions/sessions.ts:2: explained a tag the file no longer has. Removed.
- history only, left as they are: static-overlays/model-triangles.ts:27, overlay-shading.ts:2, helpers/light-cone-helper.test.ts:28.

## Doubts

- A model with a negative scale: the browser turns the front face with the matrix's sign. Hammer was read to do so only for a flipped
  deformer, so its collision fill may show the inner side there.
- The port's collision spheres and capsules have another tessellation than Valve's (0x18016c380, 0x18016ed30).
- An opaque world text with a background draws after all meshes here; Hammer may draw it before them. No CS2 FGD key sets a background.
- A decal whose material the server has not answered for yet gets its size at the next edit.
- `node.plugs` has no test that loads a real map.
