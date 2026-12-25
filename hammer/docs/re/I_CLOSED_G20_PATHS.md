# [I] items closed by the G20 paths / particle helpers agent (2026-12-11)

One line per item: doc, item, addresses, port change, test, perf (headless Edge, own vite :5191, cache_zoo, 25 runs;
"click" = the call plus two frames).

1. MAP_PARTICLES_ANIMATION §1.1 CParticleHelper seed +0x2f8: every writer in hammer.dll = base ctor 0x1807f1dd0 (1),
   factory 0x1807f2600 (1), CEnvParticleGlowHelper refresh 0x180112a10 (2, only for type +0x348 = 1 = `helper_env_sun`,
   factory 0x180112520; no CS2 FGD class uses it). Port already matched (seed 1, now `HELPER_SEED` in
   particle-helper.ts). Test particle-helper.test.ts. No runtime change, no perf check.
2. MAP_PARTICLES_ANIMATION §7.2 missing interpolationType + loop tangents: factory 0x18080cb00 (+0x1858 = 1), PostLoad
   CMapEntity::vf127 0x180895490 → CMapPath::vf268 0x18080de00 (no class change on load), FUN_180824930 →
   FUN_18081a610 / FUN_18081a2f0 wrap (closedLoop +0x1864, > 1 node, class +0x550 metadata `supports_loop`). Port
   changed: path-data.ts / path-like.ts default 1, loop neighbours, `pathMeta` (flatMeta) for every path caller.
   Test path-like.test.ts. Perf: `pathLikes` over the whole document p95 0.1 / max 0.1 ms.
3. MAP_PARTICLES_ANIMATION §12 path node sphere size: FUN_180826d40 → FUN_181419250(ctx, pos, FUN_1814219b0(view,
   pos, 16), 5, 5, white); FUN_1814219b0 = world length of 16 px at pos (mirror in front, ±8 px, FUN_181421bb0 at |pos −
   eye|). Port changed: spheres out of the world line batch into PathNodeSpheres.tsx (per-view shader sized by
   sphere-size.ts, program linked by compileAsync at mount / after load), pick sphere with the same radius. Test
   sphere-size.test.ts. Perf: path select / deselect (spheres appear) p95 62 / max 63 ms.
4. MAP_PARTICLES_ANIMATION §12 Path tool combo default class: CToolPath +0x3c0 zeroed (0x18033932d), set only by
   OnValueChanged (0x180087910); combo mask 0x14 (0x18029f500), Populate(1) 0x1801b9830 (first class equal to a
   default point / solid / path entity, else item 0). Port changed: `pathClass`. Test path-tool.test.ts. Perf: click
   that starts a path p95 68 / max 184 ms (call alone p95 1.6 / max 4.8 ms).
5. MAP_PARTICLES_ANIMATION §12 new path interpolationType / particleSnapshotSpacing: factory 0x18080cb00 (1, 16.0 at
   +0x185c, getter 0x18081a4a0), SetClass vf268 0x18080de00 `default_interpolation` linear/spline/bezier. Port changed:
   `newPathInterpolation` (was 0). Test path-tool.test.ts. Perf: as 4.
6. MAP_PARTICLES_ANIMATION §12 node class fallback: AddNode vf275 0x180810140 (`node_entity_class` after add), child
   added vf83 0x18080e980 / 0x18081a580 (`path_node_class`, path_node_generic when absent or not a GD type 11 class),
   merged metadata. Port changed: `nodeClass` (was own metadata + a name rule). Test path-tool.test.ts. Perf: click
   that appends a node p95 71 / max 83 ms. Also: placePathNode recorded through `edit()` (a deep copy of every node, ~1.9 s
   per click on cache_zoo); now a shared record (recordAux with `before`) and an edit trail. Undo p95 72 / max 80 ms, redo
   p95 50 / max 52 ms.

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- 2: holds (0x18080cb00, 0x18080de00, 0x180824930, 0x18081a610, 0x18081a2f0); 0x180c182c0 not read.
- 3: holds (0x1814219b0, 0x181421bb0, start of 0x180826d40). 4: holds (0x1801b9830).
- 5: holds (0x18080cb00, 0x18080de00). 6: holds (0x180810140, 0x18080e980, 0x18081a580, 0x180840d20).
- Not checked: 1.

## Independent check, 2026-12-24 (second reader)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted).

- 1: holds (0x1807f1dd0, 0x1807f2600; of 0x180112a10 only the first part, not the seed write).

Row 1's seed write read 2026-12-25 (0x180112a10), holds: see I_CLOSED_G44_OLD_ROWS.md.
