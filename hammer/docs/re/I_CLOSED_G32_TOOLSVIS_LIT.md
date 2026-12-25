# Lit views and the ToolsVis mode, closed on branch toolsvis-lit (2026-12-25)

client, scenesystem, materialsystem2, assetpreview, pet, modeldoc_editor, toolscenenodes, particles 20261124; hammer 20261112. Read in the decompile and in the shipped programs; nothing here was looked at
in a browser or next to Hammer. What it means for the port: TOOLS_VIS.md "Lit views".
Read again by a second reader: see I_CLOSED_G34_LIT_RECHECK.md for what was wrong or missing here.

## Closed

| item | read (addresses) | answer | port change |
| --- | --- | --- | --- |
| TOOLS_VIS.md: lit views draw CsgoForward [O] | client 0x181204b40, 0x181202c70, 0x1812051dd; hammer 0x180806a60; scenesystem 0x18019fe30, 0x1801b14b0, 0x1804a65f0 | the pictures are not equal: lights with a luminaire, Static lights, the tangent of unevenly scaled objects, multiscattering, cubemap normalization, three shaders in one combo each (table below) | `materials/lit-programs.ts`, `lib/lights/luminaire.ts`, `material-values.ts`, `engine-buffers.ts` |
| HighlightDeprecated in lit views | client 0x181204770, 0x18120a82a, 0x181204b40; scenesystem 0x1800d4c50 | the material's int attribute "Deprecated" marks the whole object, red, one pulse in 2 s; the map views alone switch it on. No shipped material has the attribute | `materials/deprecated.ts` |
| TOOLS_VIS.md: an opaque material without ToolsVis still shows [O] | materialsystem2 0x18000b8d0, 0x180037400, 0x180010122; scenesystem 0x180080d00; client 0x181205430, 0x1811d80a0, 0x1811dea21, 0x1811dea8b, 0x1811e1c9c | nothing, or its depth alone; error.vfx draws in every mode | `config/shader-layers.ts`, `materials/no-layer.ts` |
| view flag 2 in the other tools | assetpreview 0x1806c2bd7, 0x1806c4a97, 0x180029a4d, 0x18002a275, 0x18002a637; pet 0x1803f4017, 0x1803f6007; modeldoc_editor 0x180b51d07, 0x180b53bc7; hammer 0x18145b287, 0x18145c607, 0x18164b747; toolscenenodes 0x18098c167; scenesystem 0x18011cda0 | every one sets it through vf 0xc0, on the view and on the screen space view | none: the port's layers held for them already |
| fog in both moment passes | the programs of csgo_glass, csgo_complex, spritecard, csgo_effects with D_MBOIT_PASS1 and _PASS2; client 0x18121b0e0, 0x18121ce90 set no fog attribute | the second pass has the material's own fog. In the first, spritecard has it too and csgo_glass dims its absorption by it; csgo_complex and csgo_effects have none | none: the port draws these programs with the view's own fog values |
| the farthest-sample depth | client 0x1811ef150 (D_RESOLVE, D_MAX), 0x1811e8fb0 (r_csgo_mixed_resolution_particles_minmax 0) | confirmed, the farthest | none |
| the static flag 0x1000000000 | hammer 0x18085f5a0 (0x18085f663..0x18085f676: node vf 0x3a0), CMapMesh 0x1809a35d0 | confirmed: vf116 true sets it | none |
| what sets the translucent flag | scenesystem 0x1800d5de0; meshsystem 0x180010b9c, 0x180027186 | the material's int attribute "translucent" (0x4adb6806): flag 2, else 1 | none |
| water against the composite order | client 0x1811f5d80, 0x1811e6020, 0x1811e0320..0x1811e064f; the programs of csgo_water_fancy and csgo_water | the water's colour comes after the composite, and what it refracts has the translucents' sum over it. csgo_water shows them only refracted, csgo_water_fancy also lays the sum over itself. An earlier version of this row said that csgo_water hides them and that the fancy one looks the same either way: both were wrong, 0x1811e6020 had not been read | `mboit/water-draws.ts`, SHADERS.md §7.10 |
| lights without specular or with a luminaire in the tool scenes | toolscenenodes 0x18024cbc0 (the only place with 0x13f3a172; called for barn, omni2 and rect lights), 0x180235450, 0x180231f60; particles 0x1802f10a0 → 0x180379e60, 0x1802f4950 → 0x180379ed0, 0x1802ee500; client 0x180b7edf0 | the rigs' maps hold light_environments alone, which never have the flag: ModelDoc and the model thumbnails are right with the CsgoForward programs. Particle lights do: FX lights, m_bRenderSpecular off, a SPHERE omni2 light (its luminaire radius), every light beam (a tube). The port had dropped the last two luminaires | `particle-render/tools-vis-lights.ts`; the Particle Editor and the particle thumbnails draw the ToolsVis programs for an effect with such a light |

## Shaders without a layer

Drawn in no layer or in ToolsUtil: the two lists of `config/shader-layers.ts` (110 and 12 names of the shipped shaders; 60 have ToolsVis). Shipped materials of such shaders: csgo_customweapon 1,102, tools_sprite 145
(ToolsUtil), csgo_composite_inputs 94, csgo_customglove 75, error 27 (drawn), ui 27, unlit 8, copytexture 7, tools_generic 6 (ToolsUtil), general_filter 5, tools_visualize_collision_mesh 5 (ToolsUtil), solidcolor 2
(dev/glowproperty), visualize_nav 2 (dev/debug_nav, dev/debug_nav_translucent), refract 1, simple_water 1 (dev/mirrortest). Shipped models and particles use three of them: materials/error.vmat (drawn),
error.vfx under models/weapons/pedestal_ground_shadow_plane.vmdl (drawn) and dev/visualize_implicit.vmat (ToolsUtil). None of the 590 materials of the zoo maps (ancient 216, cache 110, smartprop 5, train 259) is one.

## The two modes, shader by shader

`tools/re/tools_vis` runs the shipped programs of both modes on the CPU with the same inputs: any constants, textures and lights, the view attributes as the client sets them, mode 0. The pairs are the static combos
that the shipped materials ask for. Every pixel program pair of a shader was compared, csgo_complex's among them, but for two **samples**: csgo_character (120 of 1,440) and csgo_projected_decals (about 100 of 1,016), spread evenly (a run over all of them was stopped before it had a result); of the dynamic combos
all for the small shaders and up to 20 for the large ones. 4 inputs that reach the end of the program each, 12 for the small shaders. So a branch that these inputs never took is not covered. "-": no difference seen.
The CsgoForward pixel program runs behind the ToolsVis vertex program here, as the port draws it. The combos with D_BAKED_LIGHTING_FROM_LIGHTMAP differ in most lit shaders and are left out.

| shader | program pairs compared | same with no Static and no area light | Static light | area light | port |
| --- | --- | --- | --- | --- | --- |
| cables | 29 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_beachfoam | 3 | yes | - | - | the same picture either way |
| csgo_black_unlit | 3 | yes | - | - | the same picture either way |
| csgo_character | 140 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_complex | 435 | yes | differs | differs | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_customglove_preview | 8 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_decalmodulate | 3 | yes | - | - | the same picture either way |
| csgo_effects | 30 | yes | - | - | the same picture either way |
| csgo_environment | 25 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_environment_blend | 303 | no: S_SHARED_COLOR_OVERLAY (part of the inputs) | differs | differs | ToolsVis for that combo |
| csgo_eyeball | 6 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_flashbang_overlay | 4 | yes | - | - | the same picture either way |
| csgo_foliage | 74 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_glass | 30 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_legs_prepass | 5 | yes | - | - | the same picture either way |
| csgo_lightmapped_4wayblend | 10 | yes | differs | differs | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_lightmappedgeneric | 183 | yes | differs | differs | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_moondome | 4 | yes | - | - | the same picture either way |
| csgo_projected_decals | 85 | no: S_BLOOD_AGING | differs | differs | ToolsVis for that combo |
| csgo_simple | 28 | yes | differs | differs | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_simple_2way_blend | 49 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_simple_3layer_parallax | 74 | yes | differs | differs | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_simple_liquid | 33 | no: S_FOAM | differs | differs | ToolsVis always |
| csgo_static_overlay | 39 | drops alpha < 0.001 (blended): nothing to see | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_textile_layer | 12 | yes | differs | - | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_unlitgeneric | 34 | yes | - | - | the same picture either way |
| csgo_vertexlitgeneric | 264 | yes | differs | differs | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_water | 30 | yes | - | - | the same picture either way |
| csgo_water_fancy | 97 | yes | - | - | the same picture either way |
| csgo_weapon | 114 | yes | - | differs | as the map (CsgoForward, ToolsVis with such a light) |
| csgo_weapon_sticker | 5 | yes | differs | differs | as the map (CsgoForward, ToolsVis with such a light) |
| generic | 39 | yes | - | - | the same picture either way |
| grasstile | 6 | yes | - | - | the same picture either way |
| lpv_debug_grid | 0 | not compared: its inputs do not match between the modes; no map draws it | - | - | the same picture either way |
| luminaire | 4 | yes | - | - | the same picture either way |
| simple | 5 | yes | differs | differs | as the map (CsgoForward, ToolsVis with such a light) |
| spritecard | 86 | yes | - | - | the same picture either way |

One program for both modes, or a pixel program in neither: bilateral_upsample, csgo_panolayer_rt, depthtolineardepth, mboit_mixed_combine, mboitfinal, screen_texture_with_depth, screenparticlescombine, sfm_volumetrics_frustum, sky, sky_occluder, texture_generator_facevertexcolor, texture_generator_objectspacenormal, texture_generator_positionmap, tools_grid, tools_terrain_composite_blend, tools_terrain_composite_remap, tools_terrain_composite_slope, tools_terrain_composite_test, tools_texture_preview, tools_wireframe, visualize_aggregate, visualize_cloth, visualize_physics.

Render state: `draw` depends on the mode for sky_occluder alone (colour and depth written in ToolsVis; both modes lack a program in some combos, and its materials are sky occluders). ToolsVis sets
"environment mapped" for csgo_lightmapped_4wayblend, csgo_lightmappedgeneric, csgo_static_overlay and csgo_vertexlitgeneric (scenesystem 0x1800d40f0), which only the D_SPECULAR_CUBE_MAP_STATIC path reads: never on in
the port. Quality is 1 in ToolsVis (materialsystem2 0x18002a7b0), as in the port's forward draws. The depth prepass and the shadow maps use the mode Depth in both cases: nothing changes there.

## Not closed

See I_CLOSED_G34_LIT_RECHECK.md: the first two are closed there.

- **Maps with lightmaps.** The port has no such draw, so the lightmap branch of the ToolsVis programs is not compared.
- **An omni light's area light at the light itself** (distance 0): the offset by the view origin that 0x1801b14b0 adds is left out; the light saturates there. (Wrongly described: it is a light with D = 0.)
- Pictures (2026-12-25, cache_zoo in headless Edge): Diffuse Lighting, Specular Lighting, Cubemap Reflections and CSM Cascades draw. The other modes were not reached: a cold link of each new set takes minutes.
