# What is still open (2026-12-25, end of the [I] rounds G20 to G44)

One list over all `I_CLOSED_*.md` files. Each line names the file that holds the addresses and what was read. "Closed" there means:
answered from the decompile or the data, ported, and read a second time unless the list says otherwise.

## Whole features not ported

| Feature | Read so far |
| --- | --- |
| Physics and cloth (the Physics tool's engine, cloth in ModelDoc and thumbnails) | another session's branches `rubikon`, `physics-on-playback`; PHYSICS_TOOL.md §6, §11, §12 |
| ModelDoc: scope props of animation events, Preview State / Re-Roll, realtime sequences, world-space blends, IK locks of a sequence | G39 §6, G43 |
| ModelDoc: source-file skeletons in the pickers and the outliner, the last four mesh op buttons, Replace Materials names, hull after ops (11 rows) | G41, last table; the code is on the convert-export branches |
| ModelDoc: `needsCompile`, prefab clones in the error list, eleven archetype checks, the archetype wizards | G41, G42 |
| ModelDoc: autosave, Export dialog, import of old .vmdl files, Copy/Rename (assetrename.dll), Debug Compile Steps | G28_REST, G41, G42 |
| ModelDoc: groom statistics, impostor capture, precomputed transmission, ChildDocument nodes (the finalize step) | G41 |
| Sound events with several files; sound in the Particle Editor | soundsystem.dll's operator stack: G42, PARTICLE_RENDER.md |
| Bake and Clear of the baked lighting preview | G33: Valve's GPU ray tracer |
| Bloom of particles in map views; the ambient occlusion proxy pass; the model thumbnails' sun shadow | G29_PARTICLE_RENDER, G29_CODE |

## Drawn differently

- Materials that keep the fitted look: csgo_weapon with more than 16 textures (62), glove previews with pattern paint (11), csgo_glass with
  DamageSize (9), 21 single ones: G28_VIEW. 28 souvenir crates with three stickers draw without the cubemap fog: G28_REST.
- Solid edges under half-resolution particles: WebGL cannot read the farthest sample of a multisampled depth (G31_MIXED, G40).
- More than 315 light records or 340 baked cubes in one map (G28_VIEW row 5, LIGHTS.md §14).
- `_dlshd` textures of a user's own bake are not bound (G33).
- The coins' rims in thumbnails have more contrast than Hammer's (THUMBNAIL_LIGHTING.md).

## Small differences

- Texts printed with JavaScript's `toFixed` round an exact tie the other way than tier0's printf (panel labels of the sprayer, the sliders, ModelDoc and the
  Particle Editor; G44). The texts of the texture tools, path length, cursor distance and camera speed are right since 2026-12-25; so are saved values.
- Doubles where Hammer has floats in `csm.ts`, `light-entity.ts`, `volume-meshes.ts`: the last bit (G44).
- The pass after a property edit (0x180158550): seen after Align Camera To Selection on a camera with its own fov (G44).

## No answer possible

Uninitialised stack or heap memory, heap addresses as an order, and the timing of Hammer's threads: the camera path's first position, a stock solid
with a negative side count, the order of cut meshes and of equal ambient occlusion boxes, lanes past the last particle, when a resource reload
lands, the sign of a NaN (G29_CODE, G29_PARTICLES, G40, G41, G44).

## Closed once, not read a second time

G21 FOG_HELPERS 3; G22 CORE 5 and the rows under "Tried, not closed" of the G22 lists; G23 2 and 3; G24 19; MDW 3, 6, 8a, 10; E26, E35;
ENGINE C1's blend blocks, C6, C7 (G44 "Not checked"). In ModelDoc playback: the merge table of bones, the morph atlas, the Auto LOD box and the
functions under "Not checked" of G43.
