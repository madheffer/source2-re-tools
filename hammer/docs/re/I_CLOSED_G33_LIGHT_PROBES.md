# G33: light probe volumes in the map views (2026-12-25)

Branch `light-probes`, from `g27-notes` with `reflections` (b9061a18) merged first. The behaviour is in LIGHTS.md §15.
Addresses are build 20261124; hammer.dll ones are 20261112.

| marker | what was read | answer | port change |
| --- | --- | --- | --- |
| materials/shader-programs.ts LIT_SYSTEM [O], I_CLOSED_G26_ENGINE.md:134, I_CLOSED_G29_CODE.md:45: a map's baked light probe volumes are not drawn | hammer 0x1807d4cc0, 0x1807d3f80, 0x1807d3c40, 0x1808a7030, 0x180184810, 0x181442450; client 0x1802823a0, 0x180273fc0, 0x1802813c0, 0x180274020; scenesystem 0x1801ba530, 0x1801c90a0, 0x18019f8b0, 0x1801a9410, 0x1801cc400, 0x1800cd300, 0x1800d40f0, 0x180079ec0 | drawn in Indirect and All Lighting: baked irradiance, black without a bake, a checker while selected | `features/light-probes/`, `materials/probe-view.ts`, `lib/lights/light-probe-record.ts` |
| LIGHTS.md §14.2 [O]: the volumes' irradiance is not bound, so Indirect shows no reflection | the same; the lit programs' probe loop | reflections show in Indirect inside volumes | the same |
| LIGHTS.md §14.2 [I: no way to reach the file from the page] (a user's own map's bake) | 0x1808a7030; thumbsrv's `/vis` | not true for a map in the install's content tree: the server can find it by name, size and time | thumbsrv `/bakes` (`BakeCaches.cs`), `env-maps/bake-source.ts`; cubemaps and volumes both use it |
| OVERLAYS_NAV_DETAIL.md §4 and TOOLBAR.md App. D §5: the LPV sample grid is "not portable", "one base map only" | scenesystem 0x1801bdc80, 0x1801bdf70, 0x1801bb4e0, 0x1800d1590, 0x1800d17c0, 0x1800d1e00; shader lpv_debug_grid (VS, GS, PS) | wrong: Hammer reads the bake beside the .vmap, and nine shipped maps have one | `light-probes/probe-grids.ts`, `ProbeGrids.tsx`, `lib/lights/probe-grid.ts`, `lib/cs2-shader/lpv-grid-vertex.ts` |
| menu-state.ts: "Show LPV Sample Vis" never showed a check | hammer 0x1801d1ae0, 0x1801d277d, 0x180847a80 | it shows the setting +0x43; its own command has no handler | `menus/menu-state.ts` |

## Confirmed

- The record fill: client 0x1802813c0 run in unicorn on 28 cases, every byte equal (`light-probe-record.vectors.json`).
- 0x85000 are the volumes' type flags, and the render mode changes only their count, never the program (LIGHTS.md render modes).
- With the switch off the grid is destroyed: the lambda 0x1805fdc70 (0x1801ca370) queues 0x1801ca230, as for a volume no longer selected (0x1805fdbc8).
- No CS2 FGD declares func_combined_light_probe_volume.
- The shipped maps with a baked volume: the nine in LIGHTS.md §15.1. None has a `_dlshd` or `_sh2_*` file.
- PET's and ModelDoc's own rig volumes (PET_LIGHTING.md §9c) are unchanged.

## Not closed

- **Particles in a map view.** Closed in I_CLOSED_G36_SPRITE_PROBES.md. Before: the volumes did not light them in the port. features/particle-render was outside this task.
- **Bake and Clear** (menu Preview Baked Lighting, 0x180144a40, 0x180144be0): the bake is Valve's GPU ray tracer; both write the
  .vpk beside the map, which the page cannot.
- **`_dlshd` (visibility of the direct light)** of a user's own bake is not bound: no shipped bake has one, so there was nothing to
  check it against. The programs read black there, as with every shipped bake.
- **A map outside the install's content tree** shows no bake: a file input gives the page no folder.
- **The handshake's hash** was read (0x1807d4cc0); run in the emulator since (I_CLOSED_G37_LIGHT_RECHECK.md), with its rules corrected.
- **A volume inside a prefab** counts as not selected: its node belongs to another map.
