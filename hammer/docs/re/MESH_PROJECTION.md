# Mesh Projection Tool (CToolMeshProjection, tool 34)

Reversed from hammer.dll **20261112** (the Ghidra / ReVa build). The tool's own functions (0x18033bd70–0x18033f364)
and its panel (0x1802906d0–0x180292060) sit at the **same addresses in 20261124**; everything outside that range is
given as `1112 / 1124` (mapped with `tools/re/fnmap.py`). Tags: [D] decompiled and ported as read; [I] inferred, with
the reason given.

Port: `web/src/features/mesh-projection/` (store, `projection-trace.ts`, `projection-world.ts`, `projection-core.ts`,
`projection-apply.ts`, `mesh-projection-tool.ts`, `projection-slider.ts`, `mesh-projection-commands.ts`,
`components/MeshProjectionToolPanel.tsx`). Tests sit next to the code.

The tool moves the selected vertices (or every corner of the selected faces / mesh objects) along a direction until
they meet another mesh, live, while it is active. Nothing is drawn in the viewports: the tool has no render or mouse
slots; the meshes themselves change.

## 1. Registration, bindings, slots [D]

- Created in CreateTools 0x180337900 (alloc 0x1c8, RegisterTool id 0x22). Palette entry "Mesh Projection Tool",
  icon `game:tools/images/hammer/tool_projection.png`. Session command `ToolMeshProjection` (Shift+Y) =
  0x180137fb0 with 34 (SetActiveTool).
- Bind descriptor 0x18033c160 (context `ToolMeshProjection`): `Finish` (Enter, NumEnter) → Cmd_DropTool 0x1802ead40
  (`SetActiveTool(g_SelectionModeToToolId[selection mode], 0, 0, 1)`, shared with the displacement / paint / overlay /
  work plane tools), `Cancel` (Esc) → 0x18033d220, `UpdateProjection` (Space) → 0x18033d330.
- Vtable 1112 0x181e38550 / 1124 0x181e38570. Overridden slots: 0 dtor 0x18033c820, 5 descriptor 0x18033bd70,
  12 CanActivate 0x18033c990, 14 CreatePanel 0x18033d090, 15 DestroyPanel 0x18033d1e0, 21 Activate 0x18033cc90,
  22 PreActivate 0x18033cdb0, 23 EndCurrentOperation 0x18033d000, 24 Deactivate 0x18033ced0, 34 Finish 0x1802ead40.

## 2. State [D]

| offset | meaning |
|---|---|
| +0xf8 | listener holder (vtable 0x181e38790; only slot = detach 0x1800ba440) |
| +0x128 | CToolMeshProjectionState (vtable 1112 0x181e387a0 / 1124 0x181e387c0): vf0 snapshot 0x18033bf60, vf1 restore 0x18033c010 |
| +0x138 | direction mode (0 View Direction, 1 Surface Normal, 2 Worldspace Down, 3 Object Space Down) |
| +0x13c / +0x140 / +0x144 | surface offset / normal offset / start offset, all 0 |
| +0x148 | max distance, 10000 (0x461c4000) |
| +0x14c | hit backfaces, false |
| +0x150 | mesh list |
| +0x168 | face lists (per mesh, stride 0x18) |
| +0x180 | vertex lists (per mesh) |
| +0x198 | view direction |
| +0x1a8 | panel (CQToolMeshProjectionUI) |
| +0x1b0 / +0x1b8 | records (0x3578 bytes each: [0] the CMapMesh, [1..] a copy of its polymesh (0x1808b4080), +0x6a9·8 face list, +0x6ac·8 vertex list) |

The state element holds the settings, the mesh list and the vertex lists, **not** the face lists. vf1 copies them back,
runs a projection (§3.3) and refreshes the panel.

## 3. Flow [D]

### 3.1 Activation

1. **CanActivate** 0x18033c990: counts in the current selection set the objects whose vf 0x138 (GetMapMesh) is set,
   or the faces (set type 0x18091ece0), edges (0x180917f80), vertices (0x18090fe90); nothing → message
   "Mesh Project: Selection must contain at least one mesh or mesh component." (level 4) and the switch is vetoed.
2. **PreActivate** 0x18033cdb0 (not forced): `UndoRecordStateWithDesc(history, selection set, "Activate Projection
   Tool")`, MarkElement(tool manager state); mesh list and vertex lists cleared (the face lists are not).
3. **Activate** 0x18033cc90: view direction 0x18033dd20 (default (−0, −0, −1); the first view of CMapViewMgr
   +0x58/+0x60 whose vf 0x18 is true, the active view: its camera's forward 0x1814223c0 / 0x1814223b0 =
   normalised −row 2 of the view matrix); gather 0x18033d370; listeners registered (no handler: nothing to port).

### 3.2 Gather 0x18033d370

Records cleared (0x18033eec0). When the mesh list is not empty (a forced activation after undo restored it) nothing is
gathered. Else face and vertex lists are cleared and, by the current set's type:
- objects (0x180935470): each selected object that IsKindOf `CMapMesh` (vf 0x770; a static overlay too, 0x1808fc0f0) → the mesh and **all** its faces
  (polymesh+0x88 face handles, handle order);
- vertices: GetSelectedVerticesByMesh;
- edges: GetSelectedEdgesByMesh, then CPolygonMesh::GetVerticesOfEdges per mesh into the vertex lists;
- faces: GetSelectedFacesByMesh.

Then one record per mesh: face records when there is a face list per mesh, else vertex records when there is a vertex
list per mesh, else none. Then a projection run.

### 3.3 Projection run 0x18033dab0

1. Nothing without the active view (as above) or the world.
2. dir = mode 0 ? +0x198 : −(work plane normal) (0x1800cf7b0 → doc+0xda8, normal at +0xa4).
3. Every record's mesh: `mesh+0xe0 vf0 BeginScope(2, mask)`, mask = settings loaded (+0xdf0) ? texture lock 1 | scale
   lock 2 | component lock 4 : 0 (port: `lockMask()`).
4. The world trace environment is flushed (0x1809312e0 / 0x1809312d0) so it sees the scope flags.
5. Every record: 0x18033e910 (§3.4).
6. Every record: EndScope (vf1, the texture pass) and 0x1808670d0(mesh, 0).

### 3.4 One record 0x18033e910

MarkElement(mesh+200); the polymesh restored from the record's copy (every run starts from the gathered mesh). Then:
- **face list** (object and face selections): M = the node's 3x4 (vf 0xa0), M⁻¹ (0x180bfa9b0);
  0x1808db960 / 0x1808db950 gives the corners of the faces (0x180cba4f0 / 0x180cba4e0, face order, each loop from its
  first half-edge) through vf12 0x1808db0b0 / 0x1808db0a0: plain corners their world position and corner normal,
  subdivided corners their displaced grids and patch normals (the paint elements, `paint-elements.ts`); projected
  (§4); written back by 0x1808e7cf0 → 0x1808e7990: first every plain corner (level < 1, 0x180d046f0) writes its vertex
  = M⁻¹·p (a shared vertex takes its last corner), then every subdivided corner's grid against the new cage
  (0x180d082f0); then AdaptFacesToDisplacement 0x180cf4480 / 0x180cf4470 on the faces.
- **vertex list** 0x18033e650: positions 0x180ccb220 / 0x180ccb210 (world), normals 0x1808bf0a0 / 0x1808bf090 (the
  normalised sum over the faces round the vertex of the unit Newell normal of their world loops, 0x180cc2c40 →
  0x180bfb320); projected; SetVertexPositions 0x180cdcbf0 / 0x180cdcbe0 with M⁻¹ for every listed vertex.

### 3.5 Leaving

- **EndCurrentOperation** 0x18033d000: listeners off, records deleted, Invalidate. The meshes keep their state.
- **Deactivate** 0x18033ced0 (not forced): `UndoRecordStateWithDesc(selection set, "Drop Projection Tool")`,
  MarkElement(tool manager), MarkElement(state element); mesh and vertex lists cleared.
- **Cancel** 0x18033d220: every record MarkElement(mesh+200) into the current record, polymesh restored from the copy,
  0x1808670d0; then SetActiveTool(selection mode's tool).
- **UpdateProjection** 0x18033d330: `UndoRecordStateWithDesc(0, "Update Projection")`, view direction captured again,
  a run.

## 4. The point projection 0x18033de10 [D]

`(mesh, positions, normals, world, dir, settings)`, float32:
- cull = hit backfaces ? 0 : 2; maxTravel = startOffset + maxDistance.
- Mode 1: per point d = −normal, start = P − d·startOffset, one single trace.
- Else d = dir; mode 3: d = −(m02, m12, m22) of vf 0xa0 (the node's Z column; CMapMesh's vf 0xa0 is
  CMapPoint::GetLocalTransform 0x1809eb280, angles and origin without scales [D 2026-12-23], so the port reads the
  rotation's column). Starts = P −
  d·startOffset, one batch trace.
- Hit count > 0: hit 0 (record floats [0..2] normal, [4] t): travel = t − surfaceOffset, replaced by maxTravel when
  maxTravel ≤ travel; P' = (d·travel + start) + normalOffset·n. No hit: P unchanged.

## 5. The trace 0x18092f9f0 / 0x18092f9e0 [D]

`(world, dir, starts, n, 0.0625, mask 0x4000000, cull, results)`:
- dir normalised; ray length 2·g_flConfigMaxCoord (32768).
- Convar `hammer_world_trace_multisample` (default 1, 0x1824d3840): each start casts 4 rays from start + u, start + v,
  start − u, start − v, with 0x18092a300 / 0x18092a2f0: A = the axis of d's smallest component (Y; X when |d.y| > |d.x|;
  Z when |d.z| ≤ that), a = normalize(d × A), b = normalize(d × a), u = normalize(a + b)·0.0625, v = normalize(b −
  a)·0.0625. All hits of the 4 rays are merged and V_qsort'ed by t (comparator 0x180930b10 / 0x180930b00) → hit 0 is
  the nearest. `hammer_world_trace_pack_rays` (default 0) only changes batching.
- Walk 0x181386600: the env's own triangles through its kd-tree (every hit kept), then its instances (0x181394970), each
  traced in its own space and its hits taken back (0x18139bf60); an environment whose flags & 0x4000000 is skipped. The
  flags come from CMapMeshBase vf6 0x1808f08c0 → CMapNode::vf6 0x180855ce0: 0x20 not visible, 0x1000000, 0x2000000
  scope mode 1, **0x4000000 scope mode 2** (node+0x3c8). So the meshes being projected never hit themselves or each other.
- The environment (world+0x2bd0) holds every raytrace provider: meshes, model helpers, cables, prefab worlds, smart prop
  parts; a node that does not show has no placement (0x180b69520 over vf3 0x180855c90), so it is not hit. (An earlier
  version of this section said meshes only, hidden ones included: wrong.)
- The own walk ends by spreading its records over the lanes' lists (0x1813991e0), and 0x18092f9f0 does it again, so a hit
  on the traced env's own triangle is listed twice (`laneHits`); the world's environment has instances only.
- Port: `env-trace.ts` (vectors from the dll, 40 cases / 240 rays, `tools/re/smartprops/projection_emu.py`),
  `projection-env.ts`.
- Leaf (cull 2: 0x18138dc20, cull 1: 0x18138a210, cull 0: 0x181391560): |n·d| > 1e-10, t > 0, both edge weights ≥ 0
  with sum ≤ 1; cull 2 needs n·d < 0 unless the triangle has flag 2 (MaterialFlags 0x1808dbb20 bit 2, `renderbackfaces`).
- Triangles: the mesh raytrace data 0x180d3b2d0 (`raytrace-triangles.ts`).

## 6. Undo [D]

| record | elements |
|---|---|
| Activate Projection Tool | selection set, tool manager; the first run's meshes |
| Drop Projection Tool | selection set, tool manager, state element |
| Update Projection | the run's meshes |
| Adjust / Set Surface Offset, Normal Offset, Start Offset, Max Distance | state element; the run's meshes |
| Set Direction Mode, Change Trace Backfacing | state element; the run's meshes |

A slider drag runs with no record of its own: its meshes join the "Adjust …" record its press opened.

## 7. Tool Properties (CQToolMeshProjectionUI) [D]

vf14 0x18033d090 builds a fresh QGroupBox "Project Mesh" (0x78 bytes, +0x30 tool) in a QVBoxLayout with a stretch;
build 0x1802908b0, refresh 0x180292060 (signals blocked). Rows (0x1802906d0): an 80 px right-aligned label with a
tooltip and a CQSliderLineEditFloat (1112 0x181326170 / 1124 0x181326160): setFocusPolicy(NoFocus) on it and its
slider (0x181326620), range, line edit fixed width 60 (0x181326ae0), 2 decimals (0x181326ad0), exponent (0x181326540,
slider +0x38): Start Offset 2.0, Max Distance 4.0, the others 1.0.

CQSliderLineEditFloat: int slider 0..10000; slider → text (UpdateEditFromSlider 0x181326650): `number(clamp(min +
powf(pos/10000, exp)·(max − min), min, max), 'f', 2)`, then signals 0 and 1 with the text's float; text → slider
(UpdateSliderFromEdit 0x181326840, editingFinished): the slider set with signals blocked, then signal 2; the clamp
flag +0x68 stays 0, so typed values are not clamped; SetValue 0x181326d50: slider = (int)(powf((v − min)/(max − min),
1/exp)·10000). Signal 3 is the slider's press (LAB_181340430, qt_static_metacall 0x181340240).

| row | range | field | press (signal 3) | value (signal 1) | commit (signal 2) |
|---|---|---|---|---|---|
| `Surface Offset: ` | 0..10 | +0x13c | 0x180291680 "Adjust Surface Offset" | 0x1802916d0 | 0x180291780 "Set Surface Offset" |
| `Normal Offset: ` | 0..10 | +0x140 | 0x180291870 | 0x1802918c0 | 0x180291970 |
| `Start Offset: ` | 0..1000 | +0x144 | 0x180291a60 | 0x180291ab0 | 0x180291b70 |
| `Max Distance: ` | 0..10000 | +0x148 | 0x180291c60 | 0x180291cb0 | 0x180291d70 |

Every setter first focuses the most recently activated view (CMapViewMgr +0x40/+0x48 [0], IMapViewWindow vf2
0x18022b270: setFocus on its pane) and makes it active (SetActiveView 0x180182270(mgr, view, 2)); then, only when the
value differs: set, a run, the panel refresh. Then "Direction:" (80 px label, combo stretch 1; items 0x18227b7c0) →
0x180291e60 "Set Direction Mode"; "Hit Backfaces: " (80 px) and a text-less QCheckBox (stretch 1) → 0x180291f70
"Change Trace Backfacing" (checked = state 2). Then a CQHotkeyTable (0x18133dcc0) in the group, height 180, key column
140: UpdateProjection "Update Projection", Finish "Apply and close tool", Cancel "Cancel".

## 8. Port notes

- The document keeps meshes in display space (R·S applied); the face path works in the node's local space
  (`nodeSpace`) as Hammer does, and only the vertices it wrote go back through R·S.
- `projection-env.ts` keeps each provider (its environment is made when a ray first reaches its bounds) and the whole by the node array; a run
  carries the environment over to the array it produced (only skipped meshes changed), so a slider drag rebuilds
  nothing. Per tick the work is the projected corners' traces.
- The port's SetActiveTool has no veto: activate() undoes a switch CanActivate refuses (quietly).
- Element order inside one record [D, 2026-12-10, build 20261124]:
  - CUndoHistory::vf2 PopAndApply 0x18152bca0 applies the group's entries from last to first: the loop at
    0x18152bd90 runs `rbp = count − 1 … 0` over UndoEntry::Apply 0x18152bb40. A second pass, also last to first,
    calls vf 0x30 on the type-0 entries.
  - Redo is the same function on the redo history. Its group was filled in apply order (Apply records the inverse
    into the opposite history), so redo replays in the original mark order.
  - This tool marks the state element or the tool manager first and the run's meshes after it (§6). So:
    - Hammer undo: meshes, then state element, then tool manager, then selection set. The port matches (nodes,
      then aux; inside the aux the state element before the tool manager).
    - Hammer redo: selection set, tool manager / state element, then meshes. The port restores nodes first and
      the aux second.
  - The final state is the same: the port's aux run re-projects the records held at record time with the
    restored settings and records nothing, giving the recorded meshes. Hammer's meshes element overwrites
    whatever its forced activation did.
  - The nodes-then-aux order of `stores/editor/document-slice.ts` doRedo is every tool's. Of all the tools' aux runs only two
    write nodes of the map: Mirror's (its temporary copies, which no record holds) and this one (a prefab replace writes the
    nodes of other maps). Both leave the recorded result in either order. A forced activation
  (undo / redo bringing the tool back) takes the records the tool held when the record was made, so a redo re-projects
  from the gathered meshes, not from their projected state. Runs inside undo / redo record nothing (Hammer's
  MarkElement does not record while undoing).
- Cancel's restore joins the tool's last record when it is still the last one; otherwise it opens a "Cancel" record
  (the port has no "current record" to join).
- `renderbackfaces` is read from the asset index (key `renderbackfaces`); without an index nothing is two-sided.

## 9. Verification (2026-12-10, headless Edge, own dev server, cache_zoo)

- A 32-unit box over a flat cache_zoo floor, Worldspace Down, object selection: activation 84 ms (the first world
  build of the whole map, 789 meshes, is 137–225 ms and is cached by mesh after that); every vertex landed where an
  independent trace from its own start lands (z 8, 8 of 8). Surface Offset 0 → 10 in 20 ticks inside one "Adjust
  Surface Offset" record: 2.3 ms mean, 4.1 ms worst per tick, the box 10 units back up; undo → offset 0, box on the
  floor again; undo list "Activate Projection Tool", "Adjust Surface Offset".
- A 444-vertex / 370-face map mesh: activation 32 ms; Normal Offset ticks 28 ms mean, 30 ms worst (21 ms of it
  the record's projection: ~1500 corners × 4 sample rays; the rest the document write); Cancel 9 ms, the mesh
  object restored as it was.
- The panel renders as §7 (screenshot checked). No console errors from the tool.

## 10. Performance pass (2026-12-10, train_zoo, headless Edge, own dev server)

Every user operation, 20 repeats (the first activation once), development build, ms to the end of the second animation
frame after the operation (p95; max equals p95 at 20 repeats). Selection: 1 mesh, or 10 meshes (20-400 vertices
each). The first activation used to build the trace world eagerly, every mesh's triangles: 130 ms for train_zoo's
3,007 meshes (137-225 ms on cache_zoo). The world is now lazy (`projection-trace.ts` `LazyMesh`, boxes from the
display vertices, `projection-env.ts`): a provider's environment is made by the first cast that reaches its bounds.

| operation (p95 to frame) | 1 mesh | 10 meshes |
| --- | --- | --- |
| first activation | 410 | 452 |
| activate | 352 | 765 |
| slider tick | 303 | 560 |
| direction change | 311 | 616 |
| Space (re-project) | 415 | 347 |
| undo | 289 | 301 |
| redo | 284 | 297 |
| Enter | 510 | 438 |
| Esc | 614 | 710 |

These were measured before the app-wide trail and chunking fixes (docs/PERFORMANCE.md "Idle frames and per-edit
costs"): every row was dominated by the ~165 ms of synchronous work each editor store write cost on train_zoo then
(every keyed subscriber woken, `Scene` re-reconciling 13,000 children), times the writes an operation makes (Enter
and Esc: the record, the tool state, the tool switch). Still over the 200 ms limit as measured; the re-measure after
those fixes, and cache_zoo, were cut short when CS2 started (no Edge runs while it is open).

Second pass (2026-12-11, docs/PERFORMANCE.md "Second pass"): the preview's quiet write is one store write
(`editNodes(…, unrecorded)`, was three with the `historyEnabled` toggle), the trace prunes boxes beyond the nearest hit
so far (`projection-trace.ts` `nearest`, same answer), and the app-wide per-view lists patch along the edit trail.
Before = commit 7f623e7, same harness, machine and hour; after, development and production build. p95 to frame, 20
repeats; "GC" = one rep in a major collection of ~1 GB (the other 19 in brackets where known).

| operation (p95 to frame, ms) | 1 mesh before / dev / prod | 10 meshes before / dev / prod |
| --- | --- | --- |
| first activation | 278 / 190 / 142 | 369 / 220 / 159 |
| activate | 255 / 232 / 116 | 422 / 265 / 220 |
| slider tick | 196 / 197 / 98 | 313 / 261 / 146 |
| direction change | 217 / 931 (one rep, 234 the rest) / 111 | 365 / 432 / 688 GC (224) |
| Space (re-project) | 201 / 218 / 99 | 347 / 1441 (one rep, 336 the rest) / 158 |
| undo | 201 / 155 / 102 | 760 GC / 237 / 131 |
| redo | 205 / 115 / 80 | 264 / 196 / 131 |
| Enter | 416 / 134 / 113 | 357 / 155 / 110 |
| Esc | 485 / 306 GC (≤ 200) / 109 | 515 / 815 (one rep, 222 the rest) / 154 |

The production build keeps every operation at or under 200 ms but the 10-mesh activation (220, one rep) and reps in a
major GC. The development build stays over with 10 meshes (activate, slider, direction, Space): ~130-200 ms of
synchronous work (React rendering of the 10 changed meshes and their geometry in development, the trace) plus two
frames of ~40 ms each on train_zoo. The development MP rows ran while the shared machine was loaded again (the 1-mesh
direction / Space outliers have no program link, table read or GC behind them).
