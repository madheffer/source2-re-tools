# G31: second reading of the shadows (2026-12-25)

Branch `recheck-shadows`, from 0cca4d35. DLLs of build 20261124. The first author's claims in PARTICLE_RENDER.md §5.2 and PET_LIGHTING.md §9d were read again
in the binaries.

## Wrong, fixed

| what | was | now |
|---|---|---|
| a cable that ends, is hidden or is removed while something else casts | its shadow stayed in the cascades until the camera or another caster changed | its going counts as a change (`cable-shadow.ts changed`) |
| a cable in a paused effect | the three cascades were drawn every frame | only when its buffers were filled again |
| the 32 MB atlas after a preview closed | stayed full size in the lighting, which outlives the view; the next view with that lighting got 32 MB too | a texel again (`rig-sun.ts shrinkAtlas`); a view whose atlas was taken away draws into a new one |
| the alpha of a caster (its tint) | not compared, so an alpha-tested caster that fades could keep its old shadow | compared (`cast-list.ts`) |
| a cable with m_bOnlyRenderInEffectsBloomPass | cast into the cascades | casts nothing (particles 0x180042060: flag 0x80 needs a layer with 0xbd6d9741; no code of scenesystem names it) |
| a map prop's alpha (`renderamt`) in the shadow views | drawn as 255, and a change was no change | goes with the caster, and a change draws the views it is in again (`shadow-casters.ts`) |
| asset browser's particle preview | no cascades, no particle shadows | both, like the Particle Editor's (assetpreview 0x1806c1c70, twin of pet 0x1803f30b0) |

## Confirmed

| claim | addresses |
|---|---|
| gates of the particles' shadows, the three convars, view flag, white without a buffer | client 0x1811de2ff, 0x18120c160, 0x18120c3b4, 0x1811f359b |
| nothing in a tool sets 0xd43f17b0, 0xbad93cb2 or 0xe2bb6229 (only the client has them) | constants searched in the DLLs here |
| map 1536 square, D16 or 0x29, at most 768 a cascade, 2 x 2 by the three asked for, splits, biases, matrices | client 0x181208070, 0x18173c140, 0x18173dcf0, 0x18228c820 |
| the shadow and collect layers: clears, attributes, blur order, size cull | client 0x181216b40, 0x1811eac10 |
| the cascades end at 1000 in a tool scene: 0x7b2a64e1 is in client, hammer and scenesystem only | scenesystem 0x180496ef0, client 0x18173c827 |
| orthographic slice: fov -1 takes the axes as they are | scenesystem 0x1804a8450 |
| object filter: bits 38 and 39 | scenesystem 0x1801aed30, 0x1801a67c1 |
| a tool scene's model node casts (+0x104 = 1) | pet 0x1803dba17, modeldoc_editor 0x180b42047 |
| the ground gets bit 39 from its material's flags | meshsystem 0x1800121c7 |
| flags of the three model renderers, m_bDisableShadows | particles 0x1802e5c23, 0x1802e8e40, 0x1802dba22 |
| slope bias 2.13 | scenesystem 0x1801a6869 |
| drawshadows 0x958fd22c is read by the reflection view alone | scenesystem 0x1800ec0a5, 0x1800ecbf0 |

## Settled

- **An in-pass model that is opaque and draws in the game overlay only** casts nothing. The same holds for the water and bloom ones. Particles 0x1802e5c3c gives the models'
  objects no flags in the pass; the renderer's own draw 0x1802e6630 wants 0x100000002 in the layer's flags, and the layers of a shadow view are made at scenesystem
  0x18018a5ab..0x18018a87d (PET_LIGHTING.md §9d). What the port did was right.

## Second round: what the first one left open

| what | answer | addresses |
|---|---|---|
| Particle models and cables in the map views' sun and barn light shadows | ported (`map-lights/moving-shadows.ts`, PERFORMANCE.md "Particle models and cables in a map view's shadows") | scenesystem 0x1801a70cf, 0x1804a7a60, 0x1804a6d80; particles 0x1800c71f0 |
| Props, meshes and overlays of the Dust2 Environment rig's map | Hammer draws them; ported, casting and lit (`features/toolscene-map`, PET_LIGHTING.md §7) | toolscenenodes 0x1800602a0, 0x18005f130, 0x18005ef80, 0x1802ec8d0; pet 0x1803fda80 |
| 0xe169a900 | the dynamic combo `D_MSAA_DEPTH_BUFFER`: the depth the pass reads has several samples. The port's has one, so 0 is right | client 0x1811eac10, scenesystem 0x180181ceb; the names of all shaders' combos were hashed |
| `fillSunLight`'s zeros | no program reads them. deferred_particle_shadows and the 10 compiled spritecard programs of D_SHADOW_MODE 0 read +0x28, +0x2c, +0x38, +0x3c, +0x40, +0x44, +0x50, +0x150 and +0x1d0; those of D_SHADOW_MODE 1 read one vector, the direction at +0x10. generic.vfx and cables.vfx name the block, but none of the 309 of their programs looked at (one to three combos on) reads it | offsets from the SPIR-V |
| Whether a Depth program reads the tint's alpha | csgo_character, csgo_weapon, csgo_glass and cables do, in what they discard by. csgo_depth_only (with alpha test, for most materials), csgo_foliage and csgo_environment_blend do not | the programs' text, instance record's first word |
| The rest of a cable's flags | 1 translucent or 2 opaque; 0x100 donotcastshadows, or r_particle_cables_cast_shadows off; 0x200 `nozprepass` (always, for cables.vfx); 0x400 the attribute 0x52010974 (its name is not among the shaders' attributes); 0x40 m_bCannotBeRefracted; 0x80 m_bOnlyRenderInEffectsBloomPass. No flag has to do with caps or bounds | particles 0x1800c2fb0, 0x18001d250 |
| The size cull's table | 1, 1.5, 2, 4 (the bytes), as ported | scenesystem 0x1805ee870, 0x1800f0460 |
| The ground's own draw | joins the vertex lists of one material, state and constants, transforms them, asks the material for its mode in the layer (vf 0x28 with the layer's +0x30) and draws; without that mode nothing. generic.vfx's Depth mode is csgo_depth_only | pet 0x1803d0950, 0x1803cdf20, 0x1803d11d0 |
| Unlit view modes | tool scenes make their cascades in every mode, so the port's are right. Map views make none in modes 0, 1, 2 and 5 or with Draw Shadows off, and the port makes none there | scenesystem 0x18011d2fb, 0x18012217f, 0x1801a81dd; hammer 0x1801748c4..0x180174962 |
| assetpreview against pet | the same code, see below | |

**assetpreview and pet.** Both link the same tool scene. The functions were compared by instruction, with calls paired, strings and constants compared by content and addresses left out:

- the scene view 0x1806c1980 (its middle is 0x1806c1c70) and pet 0x1803f2dc0 (0x1803f30b0): all 647 instructions are the same;
- so are its caller 0x1806c0bd0 / 0x1803f2010, the layers 0x1806c0220 / 0x1803f1660, the widget's draw 0x1806c4810 / 0x1803f5d80 and 0x1806d7860 / 0x1803e3490, the scene's constructor
  0x1806be6f0 / 0x1803ef9a0, the rig 0x1806e05b0 / 0x1803fda80, a rig's light 0x1806f9e00 / 0x18040fd40, the model node 0x1806cabd0 / 0x1803db870 and the ground 0x1806ad2c0 / 0x1803d0950;
- 141 pairs of the functions they call, four calls deep: what differs is how the attribute lists get their memory, and jump tables' addresses.

So what the asset browser's preview takes from the Particle Editor's holds. The Preview dock's own settings (grid, camera, background) are in ASSETBROWSER.md and I_CLOSED_G24_MD_PREVIEW.md.

## Not ported, and why

- [browser] A material's changed file under the same path reaches nothing in the port: a material's parameters are fetched once for the life of the page (`material-params.ts`), so the
  look does not change either and the shadow agrees with it. A reload of changed assets would be a feature of its own; it would have to empty `DepthMaterials` too.
- [browser] A caster's index and other streams are not compared, because nothing changes them in place: a changed mesh or model is a new geometry, and only a posed model writes into
  one, its positions and normals together (`model-pose.ts`), which the positions' version tells.
- Mesh blend paint is not read for the rig map's meshes, as in the port's map views.
- Nothing here was measured or looked at in a browser when this was written.
