# Map sprites and the light probe volumes; an effect's shadows in the tool scenes (branch sprite-probes, 2026-12-25)

particles, client, scenesystem, pet, modeldoc_editor, assetpreview 20261124; hammer 20261112.

| marker | what was read (addresses) | answer | port change |
| --- | --- | --- | --- |
| G33 "Particles in a map view", PET_LIGHTING.md §9c "a map view's particles keep 0" | particles 0x1802bfcb0 -> scenesystem vf 0x388 (0x1800fe760); layer flag bit 24: client 0x1811eac8e, 0x181216bca | a sprite, trail or rope with m_flDiffuseAmount > 0 has D_BAKED_LIGHTING_FROM_PROBE in every layer but the particles' shadow layers, in a map view as in a tool one, whatever the render mode. The volumes are in the view in modes 4, 6, 7 and 9 only | `spritecard-looks.ts` (looks `probed`, `probedMany`), `map-textures.ts mapProgram`, `use-layer-looks.ts` |
| the same for the environment maps | all 562 pixel and 51 vertex programs of spritecard.vfx | none has a cube array texture: a sprite reads no environment map | none |
| (new) which volume's texture `g_tLPV_Irradiance` is | scenesystem 0x1801aee60, 0x1801baa00, 0x1801ba530, 0x1801bb4e0, 0x18019cd40; gameinfo LPVAtlas 1 | the attribute LPV_Irradiance holds the texture of the world's first volume. Twelve shaders read it by name (LIGHTS.md §15.3), so in Hammer they show the first volume's light in every volume | `materials/probe-block.ts`, `probe-view.ts namedProbes`, `probe-fill.ts` |
| LIGHTS.md §16, PARTICLE_RENDER.md §9 [O]: shadows of an effect's light in the tool scenes | pet 0x1803ed130, 0x1803ecff0; modeldoc_editor 0x180b66320, 0x180b661e0; assetpreview 0x1806ec010, 0x1806ebed0 | the same client calls in all three, so the same shadows as in a map view | `toolscene-shadows/light-shadows.ts`, `scene-shadows.ts`; the casters carry their kind (`CastKind`) |

## Confirmed

- The combo is in spritecard's vertex program only. With it that program reads at most five textures and eight buffers (ten in a map with many lights), so it fits.
- "Two shipped systems ask for shadows" was wrong: one of the two sets the flag on an FX light, which never casts.

## Not closed

- **A volume's visibility texture (`_dlshd`)** stays unread, as in G33: no shipped bake has one.
- Pictures and timing (2026-12-25, headless Edge, dev build): smoke in and outside a baked probe volume draws, lit by it; scripts a frame p95 about 2 ms. The first run drew no sprite in a lit map: more buffer names than the browser has binding points (`uniform-bindings.ts`, fixed). Not compared with a picture of Hammer.
