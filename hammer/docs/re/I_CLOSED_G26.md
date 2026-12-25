# G26 [I] items (2026-12-23)

Closed by reading the binary; every row was read a second time by an agent that had not written it, and a third
reader audited what was left open there; only what stood after both counts. Rules as in `I_CLOSED_G24.md`: the marker's question is answered by code or data that was read, the
port does exactly that, nothing of the question is left. Counted in rows; one row can stand for several markers.

| list | area | closed | listed there, not counted |
|---|---|---|---|
| `I_CLOSED_G26_ENGINE.md` | engine buffers, light, materials, particles, text | 28 | E8, E19 (were [O]), E20 (was [D] and wrong), E32 to E34 and E41 (closed, but never tagged), E35 (left: the instance order of trace mode 1 on an edited map); narrowed by the audit: E2, E11, E16, E21, E26 |
| `I_CLOSED_G26_MDW.md` | ModelDoc widgets and documents | 10 | row 3: the number format of the user's Windows cannot be read by a page; rows 6 and 10, narrowed by the audit |
| `I_CLOSED_G26_HAM.md` | meshes, overlays, views, tools | 8 | row 1, narrowed; rows 9 and 15, narrowed by the audit; 8 and 13, confirmed |
| `I_CLOSED_G26_MDP.md` | ModelDoc preview | 5 | narrowed by the audit: cloth binding, vertex records, sequence bounds, clip browser, GroomGroup; confirmed: Materials combos, hit groups |
| `I_CLOSED_G26_REST.md` | physics tool, Fast Texture, bind chains, prefab content | 5 | row 6: thumbnails are still approximate; PAINT.md:742: shaders an addon compiled itself |
| `I_CLOSED_G26_DOC.md` | slots of the map node vtable | 30 | 131, 132 (answered earlier) |
| total | | **86** | |

The 30 of `_DOC` are notes about Hammer's classes, not port features. Four of them (50, 51, 75, 92) showed that the port did
something else, and it was changed. The other 56 are questions about what the port does.

Not in the count:
- **Confirmed** (read, the port already did it): 40 engine rows, 3 HAM, 3 MDP, 7 REST.
- **Stale notes** removed: listed in each file.
- **Narrowed or not closed:** listed in each file with what is left.

Fixed on the way, without an [I] marker: Check for Problems looks names up in the whole map, not in the checked nodes
(MAP_CHECK.md, "Where names are looked up"); Convert Instance To Prefab copies the target itself. Both were read
again in the audit, and both were wrong in part (below).

Closed later (2026-12-24, `I_CLOSED_G28_*.md` and the rechecks), not in the 86: ENGINE E16 (mesh bounds of a scaled mesh), HAM 6, 9, 12
and 15. ENGINE E2 and E21 are settled too. Still open: E11 above 315 lights,
E26 (17 of 57 font sizes, CJK font linking), E35, MDW 6 and 10, DOC 7, and three MDP rows.

## State of the checks

- `npm test`, both tsc configs, the layout check and the production bundle pass on the branch.
- Not looked at in a browser: CS2 was running, so no Edge was started. That covers every change to what is drawn or clicked.
- No frame or edit timings were taken. The ambient occlusion bake traces about 40% slower than before (Hammer's packet walk). New work on edit paths: the live-node hook before an undo record (`write-hooks.ts`), empty
  unless a physics simulation runs.
- The shared thumbsrv was restarted with this code (2026-12-24): `/shaderinfo` needs `staticRules` (AnswerVersion 4), and the model
  sequence routes are new.

## Audit (2026-12-23)

Every counted row was checked against its own list for something inferred, unread, approximate or different from Hammer. Each list has
an "Audit" section with the reasons; this is the outcome.

| list | before | after | moved out |
|---|---|---|---|
| ENGINE | 33 | 28 | E2, E11, E16, E21, E26 narrowed |
| MDW | 12 | 10 | 6, 10 narrowed |
| HAM | 12 | 8 | 9, 15 narrowed; 8, 13 confirmed (no port change) |
| MDP | 12 | 5 | cloth binding, vertex records, sequence bounds, clip browser, GroomGroup narrowed; Materials combos, hit groups confirmed |
| REST | 4 | 4 | |
| DOC | 30 | 30 | notes, not port features |
| total | **103** | **85** | 55 of them about what the port does |

Reservations of the second check that were read and hold (nothing left): E1 and C2 (sampler slots, from the shader files), E3, E6, E7 (client
0x18023a740, 0x1802823a0), E12 (hammer 0x180808c80, 0x18080b5f0, 0x180a9cda0), E31 (particles 0x180208070, 0x1800ed480), E36 (the shader's
state variables), MDW 7 (0x180ab1070), REST 5 (tools_selection_overlay's blend state), DOC 7 (0x1806112e0), DOC 16 (0x18164c073), and in MDP
0x1801b3150, animationsystem 0x180082550 / 0x180082840, meshsystem 0x18002c916.

Wrong and fixed:
- **HAM 16:** the overlay pick accepted a hit up to 0.001 past the segment's ends (0x180c38538, 0x1803afe06), and ran in doubles.
- **Check for Problems:** outputs find visible nodes only and need the source's output; class names count for both target checks;
  prefab worlds are searched too (0x180aaa530, 0x180aa9670, 0x180bbc9d0, 0x1808833f0; MAP_CHECK.md). Left [O] there: overridden map
  variables' names, the I/O of asset game data, an entity's own relay plugs, point_pulse relays.
- **Create Prefab and Convert Instance To Prefab:** the clone hooks were not run on the prefab's nodes (0x18087cf50). A closed instance target
  sits at the world origin (0x18098f980), so "moves nothing" is right.
- **E16's reason:** a mesh's scales have a second reader, CMapPoint vf 0xb0 0x1809eb2d0.

A row counts here when the binary was read and the port does the same. It does not mean the result was looked at: no browser was started.

## Narrowed rows, second round (2026-12-24)

Four narrowed rows were worked on again and then read by another agent. One counts now, so the total is **86** (56 about the port):
- **REST 2** (an instance inside a copied target): closed. One difference from Hammer, by the user's decision: the open map keeps its own copy of
  the inner target, which Hammer moves into the prefab's file (INSTANCES_OVERLAYS.md).
- **E35** (ambient occlusion bake): equal to the dll bit for bit in trace mode 0 and on a map as loaded; trace mode 1 on an edited map is still [I].
- **PAINT.md:742**: answered as Hammer does for every shader CS2 ships and for a missing one; a shader an addon compiled itself is still [I].
- **REST 6** (material thumbnails): most materials draw with their own program; the rest are listed in ASSETBROWSER.md §4.1.
