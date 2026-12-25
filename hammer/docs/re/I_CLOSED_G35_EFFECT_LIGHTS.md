# The lights of particle effects in the map (branch effect-lights, 2026-12-25)

`ViewLights.tsx` is gone, and the modes without direct light drop these lights: see I_CLOSED_G42_NOTES_RECHECK.md.

hammer 20261112 (Ghidra) and 20261124 (disassembly); client, scenesystem, particles, pet 20261124. The full description: LIGHTS.md §16.

| marker | what was read (addresses) | answer | port change |
| --- | --- | --- | --- |
| PARTICLE_RENDER.md §9, §13, §17: "in a map view the lights light the particles only" | hammer 0x1807f6790, 0x1807f5e30 → client 0x180b7f5c0, 0x180b7edf0 → scenesystem vf 0x130 (0x1800cff50), vf 0x128 | they are scene lights of the map: meshes, models, overlays, sprites | `map-lights/effect-lights.ts`, `MapLights.tsx`, `ViewLights.tsx`, `map-particles/hooks/use-effect-lights.ts` |
| m_bCastShadows in a map view | scenesystem 0x1801a1460, 0x1804a3ce0 (type 1, param_4 not 0) | six shadowed pieces for a point light, one for a spot, none for FX; the casters of mode 0; no fade by size | `lib/lights/point-pieces.ts` with unicorn vectors (`light_desc_emu.py`), `barn-shadows.ts` |
| C_OP_UpdateLightSource's shadows | particles 0x1802733b0, 0x1801bf5c0 (+0x3c = 0xff010100) | the operator leaves the cast flag at its default, 1 | `light-source-renderer.ts` |
| does an effect out of sight move its lights? | particles 0x180048287 (vf 0x180 with a strength, vf 0x188 without), 0x1802ee480, 0x1802f0ee0 | yes: the step calls the draw, no view takes part; without a strength every light goes | the three light renderers |
| which views and modes | hammer 0x180184810, 0x180178040, 0x180886560 | every render mode of a 3D view but wireframe, with Draw Particles on; a prefab's effects are in the document's world (0x180993b60); an effect does not make a map lit | `ViewLights.tsx` |
| a moving light's shadow | scenesystem 0x180154560 | its cached rect is drawn when new or due, and read through the light's place now | `barn-shadows.ts` (`drawn`) |
| a map's sprites were lit from the Particle Editor's rig | client 0x181202c70, scenesystem 0x1801af7b0: the view's own buffers | the map's lights, shadows, cookies and fog | `particle-render/map-textures.ts`, `spritecard-material.ts`, `mboit/moment-pass.ts` |
| does an effect need the ToolsVis programs? | client 0x181204b40 (mode ToolsVis, value 0, in every lit view) | yes for an FX light, one without specular, a sphere or a beam: the CsgoForward programs read neither flag nor luminaire | `unlit-map.ts` `useLitWithToolsVis`: asked once per effect, through the swap gate |
| LightingOnly (G34) | hammer 0x1801773f0 (attribute 0x966348f2 from CMapView +0xc1), command 0x1801edee0; client 0x181204b40 | PaneContainer/ToggleLightingOnly. Its menu rows are for Dota and Citadel (game feature masks 0x4, 0x40) and it has no default key, so a CS2 user reaches it only through a key binding of their own. It sets `g_bLightingOnly`, which no csgo or core shader has: nothing changes on screen | none |

## Confirmed

- One list, one order and one cut (315) for the map's and the effects' lights (0x1801a991a, `light-select.ts`).
- The Particle Editor makes the same lights through the same client functions (pet 0x1803ed130, 0x1803ecff0).

## Not closed

- Shadows of an effect's light in the tool scenes: closed in I_CLOSED_G36_SPRITE_PROBES.md.
- Pictures and timing (2026-12-25, headless Edge, dev build): a point light, one with shadows, a moving one and an FX light light the room and the crates of a test map as expected, and smoke is lit by them; scripts a frame p95 0.9-1.5 ms (docs/PERFORMANCE.md). Not compared with a picture of Hammer.
