# G37: second reading of the light code (branch recheck-light, 2026-12-25)

What G33, G35 and G36 ported, read again from the binaries: scenesystem, client, particles, pet, toolscenenodes 20261124; hammer 20261112 unless noted.
"Vectors" says where a test's numbers come from.

## Wrong, and fixed

| claim or code | what was read | what is true | fix |
| --- | --- | --- | --- |
| a painted mesh draws with its paint in the CS2 programs (PaintOverlay.tsx, PAINT.md) | the port; hammer 0x1808ea6c0 (a stream is kept for the program input of its name) | the programs got zeros: every blend material on a map mesh showed its first layer and no tint | `tools-vis/mesh-streams.ts`, `world-chunk.ts`, `cs2-geometry.ts`, hidden faces, deformers. Vectors: written by hand |
| PET §7: the particles do not collide with the rig's map; pet-trace.ts: the world branch is never taken | pet 0x1803fda80, 0x1803fd490, 0x1803ec590, 0x1803eca70; toolscenenodes 0x18005f550, 0x18072c8e0, 0x18073cde0, 0x180735c10 | in Dust2 Environment they collide with the map, and not with the plane | `toolscene-map/rig-map-trace.ts`, `rig-map-world.ts`. Vectors: 80 rays run in the DLL (`tools/re/smartprops/trace_all_emu.py`) |
| a miss of PET's trace has the normal 0 | pet 0x1800a7480 | normalize(start - end); PlaceOnGround and SetToEndpoint read it | `particles/pet-trace.ts` |
| the traced worlds take a mesh's face materials | hammer 0x1808eaac0, 0x1808e7dc0 (+0x34e8) | a whole-mesh override material comes first (a nodraw brush was hit) | `smart-props/world-build.ts` |
| the world's volumes stand in creation order, so the first one made gives g_tLPV_Irradiance | scenesystem 0x1800cd300, 0x1800d08b0, 0x1801ba530, 0x1801aee60 | the newest object is first. Objects built together come from the thread pool (hammer 0x181443780): no fixed order | `light-probes/probe-order.ts`: newest first; document order for those built together |
| a StartDisabled volume has no object | client 0x1802813c0; hammer 0x1814209a0 | it has one, and its record; a hidden node has none | `probe-nodes.ts`, `probe-fill.ts` |
| the `handshake` key counts whenever it is set | hammer 0x1807d5140 | only with all four texture keys | `probe-textures.ts` |
| the baked handshake's name has the map path in it | hammer 0x1807d538a, 0x1807d3c40, hash run in unicorn | the map path in it is empty | `light-probe-record.ts`. Vectors: unicorn |
| prefab maps' volumes are in worlds of their own | hammer 0x180993b60 → 0x18088ce80 (CMapPrefab vf6); 0x180801a50, 0x180a25f10, 0x180a26320 (doc +0x6b8) | a prefab's nodes join the document that holds it, an open prefab's too: one world, one list. +0x6b8 holds the maps of reference_map, skybox_map and global_map entities; CS2 has only skybox_map, whose world a map view skips | `probe-order.ts` |
| the rig map trace gives the nearest hit | toolscenenodes 0x18005f550, 0x18073cde0, CRT qsort 0x18025efd0 (not stable) | every hit is listed, the environment's own twice, then sorted: of two triangles at one distance another may come first | `rig-map-trace.ts`, `env-trace.ts` |
| the 3D skybox list keeps a map that no entity names any more | hammer 0x180137e15 → 0x180883e70 → 0x180a260b0 | entries without users go every frame, the order stays | `fog/fog-entities.ts` |
| the projection tool, the smart prop world and the displacement hover ask a slot for its material | hammer 0x180cc67a0, 0x1808eaac0 (+0x34d0), 0x180d3b2d0 | the flags are the override material's; which faces are left out goes by the slot | `projection-world.ts`, `world-build.ts`, `disp-hover.ts` |
| every material slot of a mesh is a paint target | hammer 0x180194960 | not one without paint kind, colour and alpha: traces go through it, nothing paints it. The slot's own name counts, not the override | `paint/targets.ts`, `trace.ts` |
| LIGHTS.md §14.1: StartDisabled makes no environment map object | client 0x180212e25, 0x180230d50; scenesystem 0x1801be490 | a hidden object that nothing takes; only the list's cap of 0x400 counts it | note |
| MAP_PARTICLES_ANIMATION.md: cable shadows [O] in a map view | the port, `map-lights/moving-shadows.ts` | ported | note |

## Confirmed

- **An unbaked volume** still makes its object and reads black 2x2x2, so it takes the sky's ambient away: hammer 0x1807d4cc0, client 0x1802706d0, 0x180273fc0, scenesystem
  0x1800c07e0, 0x1801baa00, 0x18019f8b0 (its gate +0x65 is gameinfo GpuLightBinnerBinLPVs, 1). The pixel program's loop was not read again.
- LPV_Irradiance is black until a world with an entry gives it (0x1801aee60). The first volume entered keeps a handshake, 0 is never one, 400 at most (0x1801c90a0).
- Volumes: level, then the smaller box (0x1801cc400); over 0x80 the largest on the screen stay (0x1801cbc20).
- Render modes 4, 6, 7 and 9 only; the checker for a selected volume (0x180184810, client 0x1802813c0).
- D_BAKED_LIGHTING_FROM_PROBE for a draw with m_flDiffuseAmount > 0 (particles 0x1802bfcb0, scenesystem 0x1800fe760).
- Light sort and the cut at 315 over one list (0x1801a9e70, 0x1801a9410). Ties go by the description's bytes (0x1804a2230); the port keeps the map's order.
- A moving light's rect is drawn when new or due (0x180154560).
- Effect lights: hammer 20261124 0x1807f6790 and 0x1807f5e30 only pass on to the tool service (+0x138, +0x148); client 0x180b7f5c0, 0x180b7edf0 copy the description; a black one
  is left out and FLT_MAX is no fade (0x18019f300); pieces are culled one by one (0x1801a1460). m_bCastShadows is +0xc10, never for an FX light, whose specular is 0 (particles 0x1802ee500).
- Point light pieces: `light_desc_emu.py` run again, the same vectors as in the repository.
- Environment maps: order, volume and cap (0x1801c9f70, 0x1801c78e0), the choice for a lighting origin (0x1801bf6f0), LPVEdgeBlending "0" in csgo's gameinfo.gi, so no fade in the bounds.
- No planar reflection: of 120 DLLs only scenesystem.dll holds the two texture attributes.
- PARTICLE_RENDER.md §12 and §14: body groups by animation events, models in wireframe views, a decal sheet and decals on particles' own models have no code in the port. The [O] lines stand.

## Edge cases

- Cordon, quick-hide, view filters: a node or copy not drawn has no object (`viewport/drawn-hidden.ts`). Tests cover many volumes, hide and show, and objects made again.
- A switch of the open map keeps each map's probe atlas and environment map cubes (`materials/session-textures.ts`): nothing is loaded again. Tests only, no browser run.
- Read in the code only, not run: undo and delete of the entity, rotated and scaled volumes in an instance, a 2D view, the switch itself.

## Read since, nothing to change

- 0x180184810's other indirect world is the view's own scene (CMapView vf0 0x18016b350 returns view +0x4b0). No map node is in it.
- `paint/trace.ts`: 0x18034e1c0, 0x18034df20 and 0x180195440 compare node, mesh and slot index. The port compares the slot's name: two slots of one name get the same brush either way.
- VertexPaintBlendParams1 reaches no program: 0x1808eaac0 matches stream names with the material's `m_vsInputSignature`, and none of the 24,009 materials in csgo and core has that semantic.
  VertexPaintBlendParams is there for csgo_environment, csgo_environment_blend, csgo_lightmappedgeneric, csgo_simple_2way_blend and csgo_water_fancy.
- toolscenenodes 0x180735c10, 0x18072c8e0, 0x1807387e0 and 0x18073fa80: the instructions compared with `trace-lanes.ts`, the same arithmetic.

## Not settled

- A volume in a prefab counts as not selected. List order changes made while no lit view is mounted are seen as one.
