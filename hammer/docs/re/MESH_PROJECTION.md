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
- objects (0x180935470): each selected object that IsKindOf `CMapMesh` (vf 0x770) → the mesh and **all** its faces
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
- Else d = dir; mode 3: d = −(m02, m12, m22) of vf 0xa0 (the node's Z column, **not normalised**). Starts = P −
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
- BVH 0x181386600 / 0x1813865f0: an instance environment is skipped when its flags & 0x4000000 (0x181394970). The
  flags come from CMapMeshBase vf6 0x1808f08c0 → CMapNode::vf6 0x180855ce0: 0x20 not visible, 0x1000000, 0x2000000
  scope mode 1, **0x4000000 scope mode 2** (node+0x3c8). So the meshes being projected never hit themselves or each
  other; hidden meshes are hit. Only CMapMeshBase objects are in the world environment (entities and models are not).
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
- `projection-world.ts` caches each mesh's triangles by node object and the environment by the node array; a run
  carries the environment over to the array it produced (only skipped meshes changed), so a slider drag rebuilds
  nothing. Per tick the work is the projected corners' traces.
- The port's SetActiveTool has no veto: activate() undoes a switch CanActivate refuses (quietly).
- Undo restores the nodes, then the tool state ([I] the order of elements inside one Hammer record is not traced;
  the port restores the state element before the tool manager, as the other tool ports do). A forced activation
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
