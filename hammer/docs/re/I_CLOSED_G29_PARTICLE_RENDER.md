# G29: particle renderer notes (2026-12-24)

Dlls of 20261124: particles, scenesystem, client, rendersystemdx11, pet. "Uses" counts the game's 2,676 `.vpcf` files. File and line as in
`with-g27`; R = `web/src/features/particle-render/`, D = `docs/re/PARTICLE_RENDER.md`. The simulation's notes are in
`I_CLOSED_G29_PARTICLES.md`.

## Closed

| Note | Read | Answer | Port |
| --- | --- | --- | --- |
| R light-renderer:5, standard-light:5, D 370: spot, capsule, slots, styles, desaturation | 0x1802ee500, 0x1802f0020, 0x1801a1460, 0x1804a3ce0, 0x1803773c0, 0x1807f2d20, pet 0x1803ea130 | spot lights have cones; a capsule draws as a point; slots go by particle id; Hammer's styles are light_styles.vdata's, PET's always 1 | ported (30 systems) |
| R omni2-light-renderer:5, D 499: the cookie | 0x1802f0668, 0x1802f1a2f, scenesystem 0x1800c53b0 | the light's own, read as a sphere unless switched off or a barn | ported (`tool-cookies.ts`; 4 systems) |
| R light-beam-renderer:4, D 647 | 0x1802f4950 | as the omni2 lights | styles ported (0 systems) |
| R spritecard-looks:37: depth feathering | 0x1802c7510, scenesystem 0x1800eef30, client 0x1811da437, pet 0x1803f1a93 | on in every view, against the layer's own depth | ported (`view-copies.ts`; about 420 systems) |
| R pixel-controls:59, D 197: motion vector scale | 0x1802c31c0, rendersystemdx11 0x18006aaba | the int16 at +6 of the texture's METADATA | ported; the asset server gives it (286 systems) |
| R spritecard-material:8: the engine's other textures | 0x1802c7510, 0x1800c07e0, 0x1802c1760, 0x1802c7010, 0x1801681d0, client 0x1811f35a1 | unset ones are white; the refraction copy and its blur taps; the particle shadow is white without a buffer | ported (refraction 51 systems) |
| R pixel-controls:68, D 209: SH crop rects | shipped spritecard.vfx | no program has the feature or reads the slots | note |
| R vertex-controls:43, D 183: 0xadc065ea | 0x1802cb223, client 0x180e582d8 | written by the game's player view only | 0, was right |
| D 221: a renderer without a layer | 0x1802c7510, 0x1800c07e0 | white | ported (1 system) |
| D 64: the visibility record | 0x1802c2450, 0x18009ed70, 0x18009f480 | three factors, one of them how much of a quad a view sees | ported (237 renderers; `visibility-inputs.ts`, 80 cases of the dll's code) |
| D 345: the trails' open items | 0x18034b340, 0x18032b180, 0x18032a570, 0x1802d152f | crop bytes at half, colour bytes wrap, `rcpps` alone; m_flCameraBias moves nothing | ported, builder and writer checked in unicorn |
| R sequence-times:5: a projected renderer's sheet | 0x1802ea4a0 | its last material's SheetTexture | ported (0 systems) |
| D 268: an empty sequence name | tier0 0x18000c4d0, 0x18000a8e0 | all digits, 0 | was right |
| R model-object:31: a bone nobody asks for | scenesystem 0x18017c190, meshsystem 0x18003a2e0 | stays on the matrix the object was made with | ported, vectors of the dll's code |
| R model-object:22: a static model's boxes | 0x18017ce00, 0x1802e1080, 0x18004e6c0, 0x18004dab0, scenesystem 0x18004dc80 | the renderer never asks for them; a child system's point does | ported, `static-object.ts` |
| D 488: m_nLOD, m_modelInput, approximate transforms | 0x1802e2b20, 0x1800a1200, 0x1802e4c10, scenesystem 0x18017c070 | see D §12 | ported (1, 5 and 1 systems) |
| D 488: an opaque material with an alpha below 1 | client 0x1811f302a, 0x1802e6630, scenesystem 0x18049c8d0, rendersystemdx11 0x18001f873 | dropped samples and alpha to coverage, read-only depth | ported (`translucent-layer.ts`) |
| pet-cp-attach: where an attached point goes | pet 0x1803e9700, 0x1800ba660 | by the attachment type | ported (`pet-attach-place.ts`) |
| effects-only passes (new) | 0x180042060, client 0x1811d47d0, 0x1811d8bf0, 0x181205b60, 0x1811e1ab7 | bloom-only renderers show as glow only, water-only ones in the water's shader only, the overlay's last | ported for the tool scenes (`effects-pass.ts`; 323, 58 and 2 systems) |
| particle-sim create-on-model:8: m_bUseMesh | 0x18012b550, 0x180129da0, 0x180123050, 0x18037d230, meshsystem 0x18002d740 | sixteen random triangles, one by its area, skinned by four bones; false (also a corner with weights in a model without a remap table) sends all particles to the boxes | ported (`create-on-mesh.ts`; 0 of 10 uses), compared with the dll's code (`mesh_emu.py`) |

## Confirmed

- D 647: no shipped system uses a light beam. D 499: none of the 5 omni2 systems sets shadows, fog or bounce.
- An alpha-tested particle model shows nothing in the particles' pass: it gets no depth prepass there (client 0x181205430).

## Proven undefined

| Note | Who writes, who reads | Here |
| --- | --- | --- |
| R points-renderer:5, D 715: the texture coordinate | 0x1802beb80 takes 0x40 heap bytes; the constructor writes from +0x14 on, the loop +0..+8 and +0x14; 0x1802bf1d9 copies +0xc and +0x10 too | 0 |
| R omni2-light:110: a barn without an inverse | 0x18036a0a0 returns before it writes; 0x180378840 uses the caller's stack (0x1802f10a0, +0x40) | no light |
| D 258: a sequence without frames | 0x180065e70 takes 1024 × 0x48 heap bytes and writes none; 0x1800668f0 reads them | 0 |
| D 258: a frame without images | a null pointer is read: a crash, not ported | a zero box |
| R implicit-field:5, D 609: last bits of mad, div, rsq, dp3 | the graphics card; D3D11 leaves them open | mad rounds once |
| R implicit-mesher:12, D 611: indices of a cell left out | counted, never written (0x180012cf0); an earlier draw's stay in the shared buffer | 0 |

## Not closed

- **Map views have no bloom**: bloom-only renderers draw there as ordinary ones, water-only ones not at all. What is needed: D §22.
- **Mixed resolution**: ported since (I_CLOSED_G31_MIXED.md).
- **Particle shadows** (96 systems): the buffer is a renderer of its own (client 0x1811cf110, 0x181216b40, 0x1811eac10). White here.
- **Shadows of the particles' lights** in the tool scenes (m_bCastShadows, 2 systems) and **of particle models** (map-lights).
- **Sound in the Particle Editor** (R silent-renderer:3; 4 systems): needs soundsystem.dll's operator stack.
- **The preview model's sequence, skin and loadout** (pet 0x18002f720, 0x1800305d0): its default sequence plays and it answers the
  simulation (`pet-preview-host.ts`); picking a sequence, the skin and the loadout are open.
- **Body groups by animation events** (scenesystem 0x18017c4b0): 0 systems. Size cull and motion blur: closed 2026-12-25, Hammer's views have neither (PARTICLE_RENDER.md §12, §19).
- D 528, the projected decals' project-on flags: closed 2026-12-25, nothing reads them (PARTICLE_RENDER.md §14).
- **A draw record's own alpha** (scenesystem 0x18049c8d0): the asset server does not give it; taken as 1.
- **The combo 0x6c3d5113** from collection +0x84: no shader text names it.
- **The wireframe convar of the implicit surfaces.**
