# Nav Mesh tool (CToolNavMeshPolyclip, tool 22) and Place Walkable (CToolNavPlaceWalkable, tool 23)

Map for a 1:1 port (2026-12-16, reading pass only; no port code yet). hammer.dll **20261112** addresses (the Ghidra /
ReVa build, see memory "Ghidra build mismatch"); the generator lives in **navsystem.dll 20261124**
(`game/bin/win64/navsystem.dll`, 1,314,968 bytes, sha256 7d9b616a…6d77), imported this pass into the Ghidra project as
`/navsystem_20261124.dll` (analysed: 2,275 functions) and copied to `tools/re/binaries/navsystem_20261124.dll`.
Source files named in the binaries: `toolnavmeshpolyclip.cpp`, `mapnavdata.cpp` (hammer); navsystem has no file names.

Tags: **[D]** read from the decompile; **[O]** not read yet, with why; **[I]** a deliberate difference (none yet).
Related docs: UI.md "ToolNavMesh" (panel widget list), OVERLAYS_NAV_DETAIL.md §2 (CMapNavData drawing, .nav loader,
CMapNavLink), PHYSICS_TOOL.md §3 (the PhysicsDoc world, already ported in `web/src/lib/physics`).
Shared port types: `web/src/lib/navgen/navgen-types.ts` (committed with this doc).

## 1. Scale (honest)

| part | where | functions | bytes | state |
| --- | --- | ---: | ---: | --- |
| panel CQToolNavMeshPolyclipUI | hammer 0x180292480–0x1802953f0 | 14 | 11,562 | [D] (2026-12-16: BuildUI, Step_ProcessingParams, slots) |
| tools, commands, gen driver, .nav loader | hammer 0x180341c30–0x180347400 | 46 | 22,341 | [D] |
| CMapNavData node + its drawing | hammer 0x180b29cf0–0x180b31060 | 36 | 25,383 | storage [D], drawers partly (OVERLAYS_NAV_DETAIL §2) |
| input gathering from the document | hammer 0x180b312c0–0x180b3b830 | 116 | 48,263 | entry points [D], bodies partly |
| gravity / oriented volumes | hammer 0x180bc70f0–0x180bca280 | 13 | 12,581 | [D] (WP2: shift ctor 0x180bc70f0, gravity 0x180bc7660 / 0x180bc8150 / 0x180bc8ed0 / 0x180bc9550, contains 0x180bc8ad0, oriented 0x180bc84b0, path 0x180bc9ae0 …; the range's 39 .pdata entries are these functions and their chunks; `features/nav-tool/gather/orientation-shift.ts`, `gravity-*.ts`, `path-gravity.ts`) |
| navlib (CNavMesh, CNavArea, .nav I/O, CNavGenParams) | hammer 0x18122b000–0x181253000 | 284 | 160,975 | [D] what the nav paths reach (§1.1); the rest is game-side CNavMesh code no Hammer nav path calls |
| PhysicsDoc world builder (exclusive part) | hammer 0x180b3b830… | 22 | 24,887 | **ported** (`lib/physics`) |
| hammer closure of the 5 commands (excl. CMapDoc/Qt/tier0) | | 145 | 119,593 | |
| **navsystem.dll, generator code** (below 0x1800c0000) | navsystem | 1,147 | 734,620 | stage map [D], every stage S0–S4 ported (§5.2) [D] |
| of which skipped by Hammer's preview (space build S5) | | 214 | 97,720 | not needed |
| of which flow map / post (S6) | | 201 | 113,195 | not reachable: only for hulls with m_flowMapGenerationEnabled, and the browser's hulls are CS2's fixed vdata (none sets it) [D] |
| **navsystem total** (incl. CRT, KV3, tier0 above 0x1800c0000) | | 2,404 | 1,001,767 | |

### 1.1 navlib reachability (2026-12-19) [D]

A scan from the nav tool and commands (0x180341c30–0x180347400), CMapNavData (0x180b29cf0–0x180b31060), the gather
(0x180b312c0–0x180b3b830) and CNavMesh vf19 0x181232d80, following direct calls, jumps and every entry of each vtable
a reached function loads (.pdata function bounds), reaches 66 of navlib's 570 .pdata entries. 36 are ported and cited
by address. The other 30:
- CMapNavData::vf188 0x180b2a840 (ComputeLocalBounds) → 0x18122c1f0 / 0x18122c050: ported 2026-12-19
  (`lib/navmesh/nav-data-bounds.ts`, `helpers/selection-bounds.ts`).
- Teardown: the CNavMesh deleting destructor vf0 0x181232200 → 0x181231a60 and its frees (0x181231fc0, 0x1812316e0,
  0x181231820, 0x181237cc0, 0x1812424a0, 0x181242800, 0x181248fe0); the output destructor 0x18122c740 → 0x181242310.
  The browser has no counterpart (garbage collection).
- vf4 0x181234230 (remove an area: 0x181246460 "nav_validate" skipped while DAT_1826d9958 is set, 0x181249e90) and vf5
  0x181234310 (remove a ladder: 0x181241a60, 0x181248630): on the nav paths only from the clear vf7 0x181238d10, which
  sets DAT_1826d9958 and calls them on every ladder and area; `nav-mesh-new.ts` clearNavMesh empties the same lists.
- Ctor helpers: 0x1812427d0 (place directory → 0x181242ba0, ported), the callees of the ported 0x18124cec0
  (0x181249e20, 0x181249a20, 0x181249c20, 0x18124cd60) and 0x18124a1a0 (0x18124b950, 0x18124bb10), and 0x18124b410
  listing the movable tables (+0x230), empty right after 0x18124a1a0, so its loop over 0x181237940 (→ 0x18124c850 →
  0x181246920) does nothing at construction. 0x181233630 makes +0x420, a CNavHullVDataFileManager over
  scripts/nav_hulls.vdata: the port takes the same file's data as the job's `hullsFile` (nav-project-cs2.ts).

So the preview needs roughly **520 KB of navsystem machine code** (S0–S4: 732 functions) plus ~120 KB of hammer code,
of which Recast (S2d, 258 functions, 236 KB) is the largest single piece. Recast is open source (recastnavigation,
zlib licence): upstream was a reading aid only; the port is read from navsystem's decompile (§8, WP3 rounds 1–9), so
no diff against upstream is needed [D] (strings "Sparse voxels", "Compact Heightfield", "Distance Field", "Regions",
"Raw Contours", "Simplified Contours", "Tile Boundaries" match upstream's rcContext stages). About 107 KB of S2d (0x180088000–
0x1800a7e00) has no strings and is reached only from the oriented-mesh path (CNavOrientedMesh voxel tiles) [D 2026-12-16, WP3d: ported, §5.2].

External parts and how they are reached:

- **navsystem.dll**: Ghidra `/navsystem_20261124.dll` (this pass); interface `NavSystem001`, hammer global
  `g_pNavSystem` 0x182737de0. Hammer calls `vf[0x58/8 = 11]` 0x180009720.
- **vphysics2** (IVPhysics2World queries navsystem makes: world vf 0x1c0 body count, 0x1c8 body(i), 0x4b0 query
  filter; body vf 0x20 motion type, 0xf8 AABB, 0x38/0x40 shapes; shape → triangles 0x1800a32b0): Ghidra
  `/vphysics2_20261124.dll`. The browser side: `lib/navgen/input/tri-soup.ts` / `shape-tris.ts` (vf 0x1c0 / 0x1c8, motion vf 0x20, AABB
  vf 0xf8, shapes vf 0x38 / 0x40, filter vf 0x4b0, triangles 0x1800a32b0 → vf 0x3b0) and `lib/navgen/rn-query/` (the
  hull casts and distances ClipPolysToHullClearance and AddJumps run through the world, bit-exact in unicorn, §8.1) [D].
- **server.dll CustomNavBuild** (`customnavsystem001`, gameinfo): the map compiler's nav build may go through it; the
  Hammer preview does not [D: GenerateNavPolyclip calls g_pNavSystem only].
- **gameinfo.gi / scripts/nav_hulls.vdata / nav_hulls_presets.vdata** (pak01): project defaults (§4.2).

## 2. Tools and commands (hammer)

### 2.1 CToolNavMeshPolyclip (vtable 0x181e39280, render cb 0x181e39248, hit 0x181e39200)

Overridden slots [D] (others are CBaseTool's):

| slot | addr | role |
| --- | --- | --- |
| vf0 | 0x180342380 | dtor |
| vf5 | 0x180342310 | bind descriptor "ToolNavMesh" |
| vf9 | 0x1803430a0 | Init: builds the panel CQToolNavMeshPolyclipUI (0x180292670, group "Nav Mesh Editing", listens EventMapLoadStateChanged_t) |
| vf10 | 0x180343170 | Shutdown |
| vf12 | 0x1803431b0 | CanActivate |
| vf14 / vf15 | 0x180343f00 / 0x180343fb0 | show / hide the panel (vf14 → 0x180294d00 refresh) |
| vf21 | 0x1803431c0 | Activate: listeners; saves doc+0xa5c (markup visible) at tool+0x138 and forces doc+0xa5c=1, doc+0xa5a=1 (nav tool active), 0x180894a90; finds the CMapNavData (0x180344a90); new node → hammer defaults DAT_1821f3760.. into node+0x498..0x4f1, else reads the node; pushes params into the panel widgets +0x140..+0x1a8 |
| vf23 | 0x180343820 | Deactivate: 0x180344a90(tool,0,0,0) and 0x180b302c0 (frees the render object DAT_182504668); only when the tool manager's +0x68 == -1 (no remembered tool): restore doc+0xa5c from +0x138, clear +0xa5a, 0x180894a90; +0x140 = 0; listeners removed [D 2026-12-16] |
| vf26 | 0x180343940 | the release CToolManager::SetActiveTool 0x18033a210 calls on the remembered tool (+0x68) when a clearing switch empties it (and CreateWalkableSeed / CreateMarkupNode on the old one): the same restore. CTool's default slot 26 is the empty 0x180070df0 [D 2026-12-16] |
| vf29 | 0x1803439a0 | per-frame (session Think): status line from +0x158/+0x160; reads the panel (0x180295220) and when the 0x60-byte params differ (memcmp) from node+0x498, marks the doc modified (doc vf 0x60(1)) and writes them into the node (+0x498 bool, +0x49c..+0x4c4 numbers, +0x4c8/+0x4d0 strings, +0x4d8 hulls 0x180346d10, +0x4f0/+0x4f1). No undo record [D] |
| IToolNavListener vf0 | 0x180343fe0 | with a session: setEnabled(true) on the Create Markup Object button (panel +0xa8; nothing ever disables it) and the two draw checkboxes (+0xc8 / +0xc0) re-checked from DAT_182504660 / 61. The panel's own Update 0x180294d00 (EventMapLoadStateChanged_t and the document listener, ctor 0x180292670) is the same body. The browser panel binds those checkboxes to the globals, so the refresh has no state left to change [D 2026-12-16] |
| IToolBlockListener vf1 | 0x180344050 | (listener tool+0x100, vtable 0x181e391d8, slot 0 empty) a held markup (+0x140) not held by undo (+0x37a) takes the new block (AddChild vf 0x1c8); else a new entity (0x18089a920, toolnavmeshpolyclip.cpp 0x193), SetClass to game settings +0x564 = gameinfo NavMarkupEntity (0x18097c360 / 0x18097cb80; CS2 func_nav_markup), added to the world, SetOrigin(mesh +0xa0), AddChild(mesh), creation recorded; all marks join the block's record. vf21 and vf23 clear +0x140. Ported in `markup-node.ts` [D 2026-12-16] |

The tool has no viewport input of its own; everything is in the panel.

### 2.2 Commands (context ToolNavMesh; docs/data/bindings.json; no default keys)

| command | addr | what it does [D] |
| --- | --- | --- |
| LoadNavPolyclip "Load Nav From VPK" | 0x180344df0 | loader 0x180345730: the map's .vpk → `maps/<map>.nav` (+ `.navdbg`) into the CMapNavData (OVERLAYS_NAV_DETAIL §2) |
| GenerateNavPolyclip "Nav Preview" | 0x180344e80 | §3 |
| CreateWalkableSeed | 0x180344420 | SetActiveTool(0x17) |
| CreateMarkupNode | 0x1803441d0 | +0x68 released (vf26) when another, +0x68/+0x6c = this tool and mode, SetActiveTool(5 Block, mode or 0); tools[5]'s panel combo setCurrentIndex(1); tool+0x100 added to the block's listener list +0x3b8 (once); block +0x3b0 = `materials/tools/toolsnavattribute.vmat`. Block side: create 0x1802d49b0 calls every listener's slot 1 with the node, preview 0x1802d62c0 slot 0, vf23 0x1802d3770 purges +0x3b0 and zeroes the count; +0x3b0 wins over the active material when not empty [D 2026-12-16, ported] |
| ResetGenParams | 0x1803444b0 | the panel read 0x180295220 first, then hammer's defaults DAT_1821f3760..0x1821f37b9 into the widgets: preset, the spins, the hull file; the group +0x148 gets the read's own state back (checked = !read+0), so it is unchanged [D 2026-12-16; was described in the wrong order] |

### 2.3 CToolNavPlaceWalkable (vtable 0x181e37ef0)

- vf5 0x180337600 descriptor "ToolPlaceNavWalkable"; vf51 0x1803465e0 cursor
  `game:tools/images/hammer/navplacewalkable_tool_cursor.png` [D]. No other overrides: input goes through the bind
  target's commands.
- **Place** 0x180346670 [D]: ray under the cursor (view vf 0x70, flags 0x80); no hit → snap plane 0x1808b0750 with a
  CSnapContext on the grid. `UndoRecordStateWithDesc("Nav - Create point_nav_walkable")`; CMapDoc::CreateEntity
  ("point_nav_walkable", pos); select it (0x180890cb0); SetActiveTool(g_SelectionModeToToolId[current mode]).
- **CancelTool** = shared DropTool 0x1802ead40.
- Ported 2026-12-16 in `place-walkable.ts`: the view is the active view (vf 0x18), the point the view cursor (vf 0x50);
  the angles DAT_181dced00 are 16 zero bytes; vf 0x178 is CBaseTool::Invalidate 0x1800baee0 (a redraw); the select is
  0x180890cb0(doc, node, 1, 1) (component modes select nothing for an entity). [D]

## 3. Nav Preview, end to end (hammer)

`GenerateNavPolyclip` 0x180344e80 [D]:

1. `input = CNavGenInput()` 0x180341c30 (0x1b0 bytes; layout in navgen-types.ts `NavGenInput`).
2. `output = CNavGenOutput(factory 0x180342510)` 0x18122bd90: [0] CNavMesh (0x428, 0x1812310e0), [1]/[2] debug-stage
   vectors, [3] 0x40 block (+0x18 = -1.0f), [5] KV3 context 0x1200 bytes (0x1813e9390).
3. **Step 0x180344f30**: status "Generating Nav (running debug pipeline)..." (level 2); CMapNavData via
   0x180344a90(tool,1,1,0) (created by 0x180b30a20 if missing; handle at tool+0x168); none → status "No mesh to
   generate to (in a prefab?)" (level 4) and stop. Params: panel 0x180295220 → 0x18122d340 (preset string non-empty →
   project defaults) → 0x180342220 copy into input+0x130 → 0x18122f800 (hull heights < 10 → 10). Gatherers, in this
   order:

| gatherer | entities | writes |
| --- | --- | --- |
| 0x180b34e70 | point_nav_walkable | input+0x78 seeds |
| 0x180b34100 | func_nav_markup + `navProperty_*` keys (0x180b32680, 0x180b35480, 0x180b35a40) | +0x90 markup OBBs |
| 0x180b32f40 | prop_deformable with block_base_nav_mesh: isotropic remesh 0x180d5f380, one 0x50 OBB per triangle tagged NavGen / NONAV | +0x90 |
| 0x180b351d0 | info_gravity_shift / info_nav_oriented ("CreateProjectedNavMesh") | +0xa8 |
| 0x180b33ac0 | ai_nav_link_area | +0xc0 |
| 0x180b312c0 | func_ladder meshes | +0x60 / +0x68 (0x28-byte ladder records, FUN_18122f430 / FUN_18122f4b0) |
| 0x180b34610 | info_nav_space (DetailedGenerationForSmallNpcs / CoarseGenerationForLargeNpcs), info_node_air… | +0xd8..+0x120 (consts 15, 256) |
| 0x180b34550 | info_nav_oriented_mesh | +0x128 |
| 0x180b34380 | info_nav_oriented_mesh_debug_gen_clip / _render_clip | +0x00 / +0x18 |

4. **Run 0x180345c80** (input, saveDebug = panel +0x178, saveRecast = +0x179): QProgressDialog "Hammer", label
   "Polyclip : ", max 0x6e, centred on the main window. Movables 0x180b35d20 → 0x180b367c0 CreateMovableNavMesh
   (func_movelinear, func_mover, point_nav_movable_mesh, prop_deformable; keys navgen_on_ref_ent, ref_ent,
   GravityFollowsRotation, enable_map_generated_navmesh; cycle check 0x180b378e0 "NAVGEN: Cycle Detected").
   World 0x180b36270 → 0x180b3b830(world, 0x16, excluded set) "PhysicsDoc_World". Dynamic obstacles 0x180b37660
   (AABBs grown by ±18). AVOID markup 0x180b35f20. Per movable 0x180b377d0 into 0x78-byte entries. Then
   `g_pNavSystem->vf11(progress 0x180345c00, input, world, movables, saveDebug, saveRecast, skipSpace = 1, output)`.
   Progress: label text, value = min(99, step * 10 / total), ToolsStallMonitor_IndicateActivity.
5. **Finish 0x180345390**: 0x180b30020 stores params (node+0x498) and the output (node+0x4f8 holder, 0x18122c930);
   node dirty (+0x501 = 0x101, vf 0x760, DAT_1821e1f7c = 1). Panel: debug stage radios rebuilt (0x180294d70 per stage;
   count 0x18122d0e0, name 0x18122d0f0) and Recast stage radios (0x180294f70; 0x18122d630). Status "Generation
   complete. %d areas." (level 5, count 0x18122ccc0). Checkboxes from 0x180b30d90 / 0x180b30da0; tool vf 0x178 redraw.
6. Output dtor 0x18122c740, input dtor 0x180341da0.

**What the document keeps** [D]: only CMapNavData's generation settings (vf125 saves +0x498 into the external
`navData` element CDmeNavData, 0x1815e40a0; vf10 0x180b29cf0 adds the attribute at +0x708). The generated mesh is
not saved in the .vmap and Nav Preview records no undo; a param edit marks the document modified (vf29).

## 4. Settings

### 4.1 CNavGenParams and hulls

Field table, offsets and defaults: navgen-types.ts `NavGenParams` / `NavHull` [D]. Panel reader 0x180295220
(only when combo +0xb8 data == 0; sets +0x58 = 0): +0 = !group(+0x148).checked, +4..+0x2c from spin boxes
+0x150..+0x1a0 in field order, strings from +0x140 (preset) and +0x1a8 → 0x18122f190 builds the hull vector.
Panel combo 0x180295170 reads +0xb8 itemData into +0x130. .nav serialisation 0x18124d230 (versioned; versions < 5
default the new floats to -1.0).

### 4.2 Project defaults (navsystem 0x18001cdd0, once per process via vf12)

gameinfo `NavSystem` block (CS2 values: TileSize 128, CellSize 1.5, CellHeight 2.0, NavHullsPreset "default",
RegionMinSize 8, RegionMergeSize 20, EdgeMaxLen 1200, EdgeMaxError 45, VertsPerPoly 4, DetailSampleDistance 120,
DetailSampleMaxError 2, SmallAreaOnEdgeRemovalSize -1); deprecated `NavAgentNumHulls` / `NavAgent*_%d` 0x18001ca80;
presets 0x18001c220 from scripts/nav_hulls_presets.vdata + nav_hulls.vdata (CNavHullVData 0x180041770,
CNavHullPresetVData; capabilities m_bAllowLadders/m_bCanFly… 0x18003a6b0). gameinfo ConVars:
nav_gen_agent_radius_buffer 0.75, nav_gen_jump_connection_min_overlap_ratio 0.1.

### 4.3 navsystem convars

All 42 with defaults: navgen-types.ts `NavGenConVars` [D] (registration handles 0x1800349c8..0x180134c38; value =
handle+8 → +0x58). Each stage object reads its enable byte from one of them (§5).

## 5. Generator (navsystem)

### 5.1 Entry and driver

- **vf11 0x180009720** [D]: vf12 (settings once) → RunPolyclip 0x1800217b0 → if !skip, space build 0x18000b7c0 (S5)
  → flow map KV3 0x1800169a0 (nodes, connections, hulls, nav_ids; S6).
- **RunPolyclip 0x1800217b0** [D]: if seeds (+0x78) + markups (+0x90) == 0 and island removal is on → ">>NAVGEN:
  Skipped... no walkable seeds present". maxRadius = agent_radius_buffer + max hull radius. NONAV boxes = +0x90
  entries whose attribute name (0x18001ba90) is "NONAV". Triangles: 0x180048b20 walks world bodies (motion < 2, AABB
  inside input bounds +0x194, not inside a NONAV box), shapes → 0x1800a32b0, filter world vf 0x4b0; then 0x180049210
  [D] (input/tri-soup-filter.ts); the same per movable. CNavGenPolyProcessor 0x1800691f0; pipeline 0x180022b60; output 0x180022200.
- **Pipeline 0x180022b60** [D]: builds 31 stage objects (0x58 bytes; vtables 0x1800fd670 / 0x1800fd688), each with a
  name, a function and an enable convar, plus one trailing IslandRemoval (island_removal_all_hulls). Runner
  0x1800250e0: per hull, then projected (NAV_GEN_PROJ) and movable meshes; 0x1800260e0 ">>NAVGEN: pass %d/%d";
  0x180020820 logs ">>NAVGEN: stage %02d / %02d: %s", "took %0.3f sec, produced %d polys" and captures debug stages
  ("(Output drawable)") when saveDebug.
- **Output 0x180022200** [D 2026-12-16, `output.ts`]: 0x180039b60 only stores a tracer (vtable 0x1800fd5d0, +0x08 =
  the world) at mesh +0x50; mesh vf 0x98 = hammer CNavMesh vf19 0x181232d80 builds the mesh (`output-mesh.ts`);
  0x18001e130 clears output[1]; with saveDebug one 0x38-byte stage per capture.

### 5.2 Stages (order of 0x180022b60; enable convar; function; state)

| # | stage | enable / params | function | state |
| ---: | --- | --- | --- | --- |
| 1 | ValidateVertices | — | 0x1800776d0 | [D] (stages/weld-degens.ts) |
| 2,8,12,18,21 | WeldVertices | degen_limit | 0x180077930 | [D] (stages/weld-degens.ts) |
| 3,9,13,19,22 | RemoveDegens | — | 0x180074570 | [D] (stages/weld-degens.ts) |
| 4 / 10 | RemovePolysMarkedNoNav (flag 1 / 0) | markup_split_tol_nonav, agent_radius_buffer | 0x180074590 (4,962 B, "NONAV") | entry [D] |
| 5 / 7 | Transform / UnTransformRecastNonZup | join_nonzup | 0x180076980 / 0x180076b70 | [D] (recast/recast-non-zup.ts; join 0x180072b50 [D]) |
| 6 | Recast | recast_partitioning (default 0 watershed, registered at 0x180003d90), recast_mark_overhang (default 0, registered at 0x180003ce0), params | 0x180074330 → 0x180084da0 → chunky mesh 0x1800852a0, per tile 0x180081710 | flow [D]; rc* through the detail mesh, tile drivers, merge, debug capture, non-Z-up [D] 2026-12-16 (WP3 rounds 1–9); oriented voxel path 0x1800873b0 [D] 2026-12-16 (WP3d) |
| 11 / 17 | RemoveStrayVerticalPolys | remove_vertical_polys, vertical_limit | 0x180075b90 | [D] (stages/vertical.ts) |
| 14 | MergePolys | opt_to_quads + angle_limit, num_steps, planar_deviation_limit, se_limit_*, weld_limit_* | 0x180073ba0 | entry [D] |
| 15 | LimitMaxPolyEdges | vertsPerPoly | 0x180073ab0 | [D] |
| 16 | LimitMaxPolyEdgeLen | max_edge_len_do_clip, _split_tol, max_edge_len | 0x180073a90 | [D] |
| 20 | SplitPolysByMarkup | markup_split_tol_nonentity, _tol_base, _expand | 0x180075f40 (poly stride 0x88) | entry [D] |
| 23 | ClipPolysToHullClearance (needs world) | clip_polys_to_clearance, _debug | 0x18006c6b0 | [D 2026-12-18] `stages/hull-clearance*.ts`, bit-exact in unicorn (§8.1) |
| 24 | GenerateConnections | connect_allow_multiple, _overlap, _angle_ignore_z, _angle (deg→rad 0.017453292), _dist_z_mult, _dist_b, _dist_a | 0x18006ea50 ("FindOverlaps") | [D] `stages/connections.ts` |
| 25 | SplitBottleneckPolys | max_bottleneck_width_do_clip, max_bottleneck_width | 0x180075cc0 | [D] `stages/connection-splits.ts` |
| 26 | SplitPolysWithMultipleConnections | split_multi_connection_polys, _tol | 0x180076960 | [D] `stages/connection-splits.ts` |
| 27 | SplitBoundaryPolysWithConnections | split_boundary_polys | 0x180075f20 | [D] `stages/connection-splits.ts` |
| 28 | AddJumps (needs world) | add_jumps, jump_connection_min_overlap_ratio, hull jump limits | 0x18006b160 (consts 0.5, 32) | [D 2026-12-18] `stages/add-jumps*.ts`, bit-exact in unicorn (§8.1) |
| 29 | RemoveSmallAreasOnEdge | params +0x2c | 0x180075900 | [D] `stages/small-areas.ts` |
| 30 | LadderConnect | — | 0x1800732d0 | [D 2026-12-18] `stages/ladder-connect.ts`, bit-exact in unicorn (§8.1) |
| 31 (+extra) | IslandRemoval | island_removal (+ island_removal_all_hulls) | 0x180070780 (seeds "WALKABLESEED", nav links; consts 4, 32, 40) | [D] `stages/island-removal.ts` (2026-12-16) |

Recast stage 0x180081710 per tile captures "Compact Heightfield", "Distance Field", "Regions", "Raw Contours",
"Simplified Contours", "Tile Boundaries" when saveRecast [D strings]. Recast core 0x1800a7e00–0x1800bf000 (89
functions, 93,893 B); build/tiles/debug 0x18007f000–0x180088000 (34, 27,927 B); oriented voxel region
0x180088000–0x1800a7e00 (106, 107,503 B) [D] (the oriented voxel path, `lib/navgen/recast/oriented-*.ts`, stage 6 row).

### 5.3 Stage bodies

The first pass mapped the pipeline, its parameters and every stage's entry; the port packages (WP3–WP4d, §8) then read
and ported every stage body S0–S4 (table above). Function lists per stage are in Appendix A.

## 6. Drawing and debug views (hammer)

CMapNavData::vf2 0x180b2a010 [D] (draws only when the pass type +0x40 == 5): rebuilds area meshes when +0x431
(0x180b2f960, areas 0x180b2c180, edges 0x180b2db90, connections 0x180b2c820) and debug data when +0x432
(0x180b2f730; mode DAT_182504664 == 1 → debug stage DAT_1821e1f74 areas 0x180b2a990 "NavMeshDebugStageAreas" and
edges 0x180b2aff0 "NavMeshDebugStageEdges"; == 2 → Recast stage DAT_1821e1f78, 0x180b2f160 "RecastDebugData").
Mode 0: area fill (unless DAT_182504661 wireframe) with depth bias DAT_1821e1f70 (panel), internal edges when
DAT_182504660, edges, connections. Colours and flags: OVERLAYS_NAV_DETAIL §2. Index setters 0x180b30ed0 / 0x180b30f10.
Panel slots, Depth Bias range 0..1 step 0.005: UI.md "ToolNavMesh". The debug data format of navsystem's captures
is WP4's (NavGenOutput). **Ported** 2026-12-16 (nav-wp1-draw): every builder above in `lib/navmesh/nav-draw-*.ts`, the
draw list in `features/nav/nav-mesh.ts`, drawn by `components/NavMeshNode.tsx` from the store's CNavMesh; the full
draw order, colours and styles are in OVERLAYS_NAV_DETAIL §2.3. Debug stage poly records (0x38): +0x0 count, +0x4
indices, +0x18 three doubles, +0x30 byte (dims the fill), +0x31 byte (1 yellow, 2 red, else blue). navsystem's
0x180022200 (navsystem_20261124) fills them from CNavGenPoly: count < 5 only (else 0), +0x30 = (poly +0x04 != -1),
+0x31 = poly +0x40, the doubles = poly +0x48 (normal). The .navdbg reader (0x18122b210 / 0x18122f580) never writes
+0x30 / +0x31, so Hammer draws a loaded file's stages with whatever the heap held there; the browser reads 0 (blue,
not dimmed).

### 6.1 Panel and params, WP1 port (2026-12-16, hammer 20261112) [D]

- **BuildUI 0x180292be0**: untitled group with the status widget +0x68 (width 0xb4, "Ready", 0) and the bindable
  actions (0x180292ad0 → CQBindableCommandAction 0x18130af90 with the MurmurHash2 command hash): Load Nav From VPK
  0xcc88ca4a, Nav Preview 0xabf8f141 (GenerateNavPolyclip), Create Walkable Seed 0x9567c7f2, Create Markup Object
  0x908861fe; "Generation Settings" (Save Debug Stages / Save Recast Debug Stages: slots 0 / 1 flip tool+0x178 /
  +0x179), the settings widget +0x130; "Draw Settings" (Draw Internal Edges +0xc8 slot 2, Draw Wireframe +0xc0 slot 4,
  "Depth Bias:" 0..1 step 0.005, value set while decimals are Qt's 2 (float 0.005 → 0.00) then setDecimals(4), slot 3);
  "Debug draw" radios None / Stages / Recast (+0xe0, slot 5); "Generation stats" +0x70 "No Nav Generated"; "Debug
  Stages" (+0xf0 / radios +0x100, 0x180294d70, slot 6 → 0x180344890) and "Recast debug Stages" (+0xf8 / +0x118,
  0x180294f70, slot 7 → 0x180344990); the first radio of a list is checked and selects index 0. The combo +0xb8 is
  never built (ctor 0x180292670 nulls it), so 0x180295170 shows the one settings widget and 0x180295220 always reads.
- **Step_ProcessingParams 0x180293950**: "Agent Hull Preset:" CQVDataChoicePicker +0x140 (0x180294a50: entries of
  scripts/nav_hulls_presets.vdata, sorted, after an empty item); checkable "Use Custom Generation Params" +0x148
  (unchecked; toggled shows +0x138, slot 9) holding Reset to Game Defaults (0x471bd211), "Debug Agent Hull" with the
  asset picker +0x1a8 (vdata, `generic_data_type=CNavHullVData`), Tiles (tile size 128, 1..1000), Rasterization
  (cell size / height 2, 0.05..10, step 0.01), Region (8 / 20, 0..150), Polygonization (max edge length 1200,
  0..5000; max edge error 51, 0.1..120 step 0.1; verts per poly 4, 3..12), Detail Mesh (sample distance 120, 0..1000
  step 2; max sample error 2, 0..200 step 1), Processing params (small area -1, -1..1000 step 1), and "Generate Nav
  Debug" (hash 0xd2e8ef07, which none of the 937 bound commands has: it runs nothing).
- **Params** (`lib/navgen/nav-gen-params.ts`): hammer defaults = .data DAT_1821f3760 + the hull template
  DAT_1821f37c0 (the dynamic initializer 0x180066d70 puts one template hull in), then CreateTools 0x180337900 →
  0x18122e680 reads gameinfo NavSystem and the NavHullsPreset ("default" → scripts/nav_hulls.vdata "player").
  params +0x38 = settingsAgentHullsVDataOverride, a CNavHullVData file whose every entry becomes a hull named after
  the path (0x18122e240), used only with custom params (0x18122f190). +0x58 is zeroed by every reader; +0x59 is
  copied only. NavHull +0x34 / +0x38 = m_flowMapGenerationEnabled / m_flowMapNodeMaxRadius (0x18122f390).
- **CDmeNavData** (`lib/navgen/nav-data-dmx.ts`): attribute order of OnConstruction 0x1815e3ab0
  (settingsVertsPerPoly before settingsEdgeMaxLen); CMapNavData vf127 reads and destroys it, vf125 makes a new one
  each save, so its element id changes per save and older files' attribute sets are rewritten.

### 6.2 WP1 round 3 (2026-12-16, hammer 20261112)

- **NavGenInput** (shared types): +0x128 is a bool (0x180b34550: an info_nav_oriented_mesh exists), +0x190 the
  current hull byte, +0xa8 `NavGenOrientedVolume[]`, movables `NavGenMovableSource[]` (0x78-byte entries); the
  types are WP4's (`pipeline-types.ts`).
- **Progress dialog** of 0x180345c80: parent the main window, setCancelButtonText(null) removes the button, title
  "Hammer", label "Polyclip : ", moved by main-window centre − rect().center() before it is shown (a parented
  widget's rect is (0,0,100,30), centre (49,14)), maximum 0x6e, setValue(0). 0x180345c00 sets the label then
  setValue(min(99, step*10/total)); a zero total is an int division by zero in Hammer (not ported: the value stays).
  When it shows is Qt 5.15.2's rule (`lib/qt/qprogress-dialog.ts`: force timer 4000 ms, estimate after 50 ms).
- **Hull file picker** (+0x1a8) is CQAssetSelectionWidget 0x1814d0cd0(parent, thumb 0x2a, 0, flags 2): Clear button,
  no Open Containing Folder; filter vdata + `generic_data_type=CNavHullVData` (0x1814d1d80). It has no validity
  colouring. Hull files load through g_pResourceSystem vf 0x140(path, "CNavHullVData") (resourcesystem.dll, not read:
  what it does with a vdata of another type is unknown); the browser fetches thumbsrv `GET /vdata?path=`.
- **Load Nav From VPK** 0x180344df0: input and output made, Step 0x180344f30, with a node the loader 0x180345730 then
  Finish 0x180345390. The loader: output cleared (0x18122f120); the session's map path (vf 0xd0) mapped from
  CONTENTROOT to GAMEROOT (0x181404a10, "Failed to map from %s to game-path"), extension `.vpk`, must exist; the entry
  is that path below its mod folder (0x181404b50: past the first separator, and past `<x>_addons/<addon>/`), `/`
  slashes, extension `.nav`, read from the CPackedStore into output[0] CNavMesh vf11 0x18124f1f0(path, data, size);
  then `<map path>.navdbg` (loose, through the filesystem) into 0x18122e660 → 0x18122b4e0. thumbsrv
  `GET /nav?map=&raw=1` serves the entry's bytes. **Ported** in `lib/navmesh/` (nav-mesh-load.ts vf11, nav-load-from-vpk.ts,
  nav-debug-stages.ts) and `features/nav-tool/nav-load.ts`. **vf14 (0x180070e00, `xor eax, eax; ret`) returns 0 in this build, so Hammer
  refuses every sub-version above 0**: the shipped de_dust2.nav (v36, sub-version 1) gives "Unknown sub-version
  number", return 2, and Load Nav From VPK leaves an empty mesh ("Generation complete. 0 areas."). Read past that
  check (tests only), vf11 consumes 235,603 of its 481,872 bytes and loads 2,242 areas for 1 hull; the rest is a
  further KV3 block (format GUID 29f00073…, `{arealist: [2242 × {hidingspotdata, spotencounterdata, approachdata,
  earliestoccupytime}]}`), the game's sub-version 1 data, which this Hammer build has no reader for. The overlap pass vf12 runs last (thunk 0x181238590,
  nav-overlap.ts) removes the farther of two two-way connections whose portals overlap along an edge (edges within
  DAT_1821f3848 = 18.0f, never written); it removes nothing on de_dust2. The .navdbg is output[1] (the debug stage list: 0x38-byte
  records of name, 3-double points, polygon records of u32 count + indices + 3 doubles).

## 7. References and test approach

- Shipped `maps/<map>.vpk` hold `.nav` files (de_dust2: 2,242 areas) built by the map compiler (resourcecompiler
  -nav), but their .vmap sources are not shipped, so they cannot check a port's output; they check the **.nav reader
  and area drawing** only (already ported in `features/nav`).
- Reproducible references need the user: (a) Hammer "Nav Preview" on `content/csgo/maps/editor/zoo/*.vmap` in
  `cs2 -tools` (never while CS2 is played; no PC control while cs2.exe runs), then "Save Debug Stages" gives the poly
  set after every stage; (b) `resourcecompiler -nav` on the same .vmap (CLI); (c) a native harness that loads
  navsystem.dll and calls vf11 with a recorded input (needs a vphysics2 world: hardest).
- Determinism: stages run in fixed order; Recast tiles may run on several threads, but each tile's result depends only
  on its own input. [D 2026-12-16, WP3] 0x180081710 creates one job per tile row by row, submits them all, then waits
  for and merges each (0x180082280) strictly in creation order, so the result does not depend on thread timing.
  [D 2026-12-16, WP3] The oriented voxel path does not: 0x180086790 submits its jobs last-first while fewer are in
  flight than the pool has threads (0x180087c00) and merges each as it completes (0x180087df0 -> 0x180087170), so
  Hammer's oriented output order depends on timing. The port runs the one-worker schedule (reverse creation order).
- Unit level: each package ports its functions with tests built from small hand-made inputs whose expected output is
  traced through the decompile, and checks against the per-stage dumps once (a) exists.

## 8. Port plan: 5 work packages (disjoint files)

Interfaces: `web/src/lib/navgen/navgen-types.ts` only (WP owners extend their own sections by agreement with the
parent; nobody else edits it). Each package reads every function it ports first (CLAUDE.md "Decompile fidelity").

**WP1 — tool, panel, commands, node, drawing** (hammer, ~60 KB: 14 UI + 46 tool funcs + CMapNavData 36)
- Files: `web/src/features/nav-tool/` `nav-tool-commands.ts`, `nav-tool-store.ts`, `place-walkable.ts`,
  `markup-node.ts`, `nav-preview.ts` (the §3 driver; calls WP2 `gatherNavGenInput` and WP4 `runNavGen`),
  `nav-data-node.ts` (CMapNavData params + CDmeNavData I/O), `nav-debug-draw.ts`,
  `components/NavMeshPanel.tsx`, `components/NavGenSettings.tsx`, `components/NavDebugStages.tsx`; registration in
  `src/app/register-commands.ts`; `web/src/lib/navgen/nav-gen-params.ts` (defaults, .nav/DMX param read-write, clamp
  0x18122f800, preset resolve 0x18122d340).
- Ports: §2 (all), §3 steps 1–6 except gathering and the generator, §4.1, §6, vf29.
- Tests: params round-trip through .vmap and .nav; command behaviour against the decompile; panel on the zoo maps.

**WP2 — input gathering** (hammer 116 + 13 funcs, ~61 KB; world builder reused from `lib/physics`)
- Files: `web/src/features/nav-tool/gather/` `gather-input.ts` (order of §3), `gather-markup.ts`
  (func_nav_markup, navProperty_, prop_deformable remesh), `gather-links-ladders.ts`, `gather-oriented.ts`
  (gravity / oriented / nav space), `gather-movables.ts` (incl. cycle check, dynamic obstacles, AVOID);
  `web/src/lib/navgen/input/tri-soup.ts` (world bodies → triangles, NONAV box rejection, 0x180048b20 / 0x1800a32b0).
- Ports: the §3 gatherers, 0x180345c80's input half, navsystem S1 input prep (55 of S1's 121 funcs, ~18 KB).
- Tests: per-entity unit tests; zoo maps produce the expected seeds / OBB counts (compare with Hammer once reference
  (a) exists).

WP2 state (2026-12-16, round 1, branch nav-wp2) [D]:
- Ported: entity walk FUN_18092b4e0 (thunks 0x18092b200 mode 2 / 0x18092b220 mode 4, document world only),
  0x180b32680, instance paths 0x180861040 mode 0 + path matrix 0x1808a4400 (float, vf 0xa0 = CMapPoint
  0x1809eb280, no scale), seeds 0x180b34e70, markup 0x180b34100 / 0x180b35480 / 0x180b35a40 / 0x180b33e30 (only
  the first navProperty pair that adds boxes gets boxes: 0x180b341fb), attribute table 0x18122c9a0 (group + tag,
  `NavGenAttribute` in the WP2 types section), tag-list parser 0x180835e00 → tier1 parser 0x1813fbc70 /
  0x1813fdaf0 / 0x1813fcdb0 / 0x1813fc4f0 / 0x1813fc5d0, mesh local box CMapMeshBase::vf188 0x1808ed9a0 →
  0x1808f3140 / 0x1808bfb10. Key order: AddAttribute 0x1805c70f0 prepends (all three add paths, disassembly), so
  Hammer walks entity keys newest first.
- Not yet: prop_deformable 0x180b32f40 (world builder 0x180b3b6a0 + remesh 0x180d5f380 + 0x18123ee60), gravity /
  oriented 0x180b351d0, nav links 0x180b33ac0, ladders 0x180b312c0, nav space 0x180b34610, oriented meshes
  0x180b34550, debug clips 0x180b34380, the 0x180345c80 input half (movables, world, obstacles, AVOID), navsystem
  S1 prep (0x180048b20 / 0x1800a32b0); prefab child worlds (world +0x2df0, added by CMapWorld vf 0x180925ec0 →
  0x18092ec90); the order of `target` referrers (datamodel vf 0x3b8 / 0x3c0) and of the world entity list after
  deletions (FastRemove 0x18092ef20) — both done 2026-12-19, see the WP2 list's end.

WP2 state (2026-12-16, round 2, branch nav-wp2):
- [D] Ported: movables FUN_180b35d20 → FUN_180b367c0 (func_movelinear: first child IsA CMapMesh, disassembly
  0x180b368ca; func_mover; point_nav_movable_mesh with ref_ent by targetname wildcard, FUN_18092b4e0 mode 1 =
  0x180989fb0; prop_deformable with enable_map_generated_navmesh; prop_deformable classes dropped from the lists by
  FUN_1806a6d30), entries FUN_180b36120 (ctor identity matrix, empty id path) as FUN_180b377d0 copies them;
  parentname descendants FUN_180b378e0 / FUN_180b38280 (cycle → the Warning lines, then Hammer's Plat_FatalError:
  the port throws `NavGenCycleError` instead of crashing); entity key reads FUN_1808373e0 / 0x1808379c0 /
  0x1808374c0 (`gather/entity-keys.ts`). Files: `gather/gather-movables.ts`, `movable-descendants.ts`.
- [D] Id path of a node (+0x310 inline ≤ 6 ints, +0x330 vector): the document world's own path is set by
  0x180865760 from 0x18092a810 ← 0x18092e1a0, called by the doc load 0x18088c582 with no parent → inline [world
  nodeID], vector [world nodeID]; a node's FUN_1808658a0 copies both, pops one (vector first), pushes its nodeID →
  inline [world nodeID, nodeID], vector []. The movable source's `ids` / `ids2` are these. `GatherDoc.worldNodeId`
  must be the .vmap root `world` element's nodeID (the browser does not keep it yet: the caller reads it from
  VmapDoc.file).
- [D, read; port next] World of the run, FUN_180b36270(list): excluded set = every movable entry's nodes (hash set);
  world = FUN_180b3b830(doc world, 0x16, excluded) ("PhysicsDoc_World", g_pPhysics vf 0x60; FUN_180b3c030 walks
  from the world node through children +0x1f8 / +0x200, skipping an excluded node and its subtree, adding each node
  FUN_180b3de10 accepts; FUN_180b3d5d0 then makes one physics object (0xa8 bytes, FUN_180aac4b0) per instance path
  of the node, FUN_180861040 mode 2, and builds it with FUN_180ab5ce0); each movable's own world =
  FUN_180b3b6a0(entry nodes, 0x10, null). FUN_180b378c0 = the world's vphysics handle (builder +8 → +8).
  FUN_180b3de10(flags, node): entity = first IsA CMapEntity at or above (FUN_1808649e0, parent +0x198); flags & 0x10
  and GenerateNav → accept; CMapSmartProp with +0x688 (`collisionMode`, below) == 0 → reject; CMapPhysicsPin → reject; with an
  entity: flags & 2 → a non-mesh needs a GD class whose metadata has_static_mesh (FUN_1806a6a40, KV3 GetBool
  0x1813ef2a0 on class +0xc0), a mesh needs solidity (default 1) == 2 and (flags & 0x10) not AlwaysSolidIgnoreNav;
  flags & 4 → solid (default -1) == 0 rejects; then FUN_180b3c7d0: CMapMesh with physics type ≠ 0 (vf 0x680 =
  vf208 0x1809a3620), CMapPath with static_collision > 0 and radius > 0 (vf208 0x18080f790 → vf276 0x1808103a0),
  any CMapSmartProp → accept; else the first CModelHelper (dynamic_cast CBaseHelper → CModelHelper) with a model
  (+0xb8): +0x5c0 ≥ 0 (FUN_1807e9830; written by 0x1807ea6e0 from the class's `model` variable metadata
  skinned_physics_mesh_key_name) → accept; aggregate part count (FUN_181433b20) 1, or > 1 with
  FLAG_MODEL_PART_CHILD (FUN_18143af30) → accept when helper +0xb0 (editormodel / editorobject) is 0 or the flag is
  set; second test: the first model helper's model has FLAG_MODEL_PART_CHILD and phys +0x98 (FUN_181435d90).
  Physics object build FUN_180ab5ce0: mesh / path → FUN_180ab7110 (body vf 0x18 type 0 = static, shapes from
  FUN_180aaf7c0(node, flags, path · vf 0xa0, deformer FUN_1809dcac0) parts: hull (vf 0x68) or mesh (vf 0x70, scale
  1) with the part's collision attributes); other nodes → node vf 0x6f8 parts + FUN_180ab7580 (model physics
  aggregate +0x78 parts; < 2 parts and no joints → one body vf 0x1e8, else vf 0x418 aggregate; FUN_180ab6820 sets
  the collision attributes). Not ported yet: FUN_180aaf7c0's simplification path (collision-geometry.ts leaves
  FUN_180ab5440 and FUN_181261600 out), FUN_180ab7580 / FUN_180ab6a00 / FUN_180ab6820, CMapSmartProp +0x688.
- [D, read; port next] Dynamic obstacles FUN_180b37660 → 0x180b3bba0(world builder, out): for each physics object
  of the world (builder +0x18 node map, hash-slot order), its node's first CModelHelper; its model (helper +0xb8 →
  +0x38) keyvalues block "nav_data" (FUN_1810aa0c0) GetBool "nav_attribute_avoid" (0x5bd259e0, default 0) → an
  obstacle 0x48: node local box +0x14c (0x180864de0) shrunk by 18 on x / y (constant 0x181e51d68), 0 on z, and
  node vf 0xa0 (local transform, not the path). One per object, so one per instance path. AVOID FUN_180b35f20:
  each obstacle → a +0x90 volume (min, max, matrix, attribute "NavGen" / "AVOID", flag byte 0). The browser has no
  model keyvalues: the obstacle gatherer needs the model's `nav_data` from thumbsrv (vmdl_c m_keyValues).
- [D, read; port next] navsystem 0x180048b20(verts, tris, world, bounds, nonav, nonavCount, maxRadius): clears
  both; bounds active unless min all FLT_MAX or max all -FLT_MAX; per body (vf 0x1c0 / 0x1c8): motion type vf 0x20
  < 2, AABB vf 0xf8 overlapping bounds; skipped when its AABB lies inside a NONAV box grown by maxRadius
  (0x1800ed7d0 = the box's world AABB); per shape (vf 0x38 / 0x40) passing world vf 0x4b0 (filter built by
  0x180028ae0): 0x1800a32b0 = IVPhysics2 (VPhysics2_Interface_001, CVPhysics2Interface vtable 0x1803fbf50) vf
  0x3b0 → a 0x10-byte collector (vtable 0x1803fb098: vf1 0x18000ae70 takes the shape's +8, vf3 0x18000bf60 →
  vphysics2 0x1802661f0): type 0 sphere FUN_18016c9b0(…, 5, 12), 1 capsule 0x18016f5d0, 2 hull 0x180130e60, 3 mesh
  0x1802643e0, other 0x1802605d0; then 0x180265cf0. New vertices are moved by the body transform vf 0x1b0
  (position, uniform scale at +0xc, quaternion at +0x10: p' = (p + w·t + q×t)·s + pos with t = 2·(q×p)), then
  clipped to bounds 0x180046fc0; after all bodies 0x180049210. Not ported yet; `lib/navgen/input/tri-soup.ts` waits
  on the vphysics2 triangulators above and the world content (the builder items above).
- Open from the round-2 list: prop_deformable + remesh 0x180d5f380, the remaining gatherers (0x180b351d0,
  0x180b33ac0, 0x180b312c0, 0x180b34610, 0x180b34550, 0x180b34380), handle +0x530, the 0x180925ec0 caller
  (callers.py finds no direct call: a vtable slot of CMapWorld; its own thunk at 0x180925ec9 is the only caller
  of 0x18092ec90), the referrer order.
- World entity list (for the coordinator): world +0x1828 count / +0x1830 array holds every CMapEntityIONode
  attached to the world, appended by FUN_18092dfd0 on attach (also hashed by name into +0x1840, 200 buckets,
  MurmurHash2 seed 0x3501a674). FUN_18092ef20 removes one: its index (FUN_1809892f0); when the entry there is the
  node and it is not last, the last entry is copied into its slot; count − 1; FUN_180989f40 stores the moved
  entry's new index; the removed node's index becomes −1; then its name-hash bucket entry is removed. So a delete
  moves the list's last entity into the deleted one's place.

WP2 state (2026-12-16, round 3, branch nav-wp2; nav-wp4 merged in):
- [D] Ported: obstacles 0x180b3bba0 and AVOID 0x180b35f20 (`gather/gather-obstacles.ts`); model keyvalues
  (FUN_1810aa0c0: KV3 member of model +0x60, exact-name hash; GetBool 0x1813ef2a0) in `gather/model-keyvalues.ts`,
  fed by the new thumbsrv route GET /modelkv (tools/thumbsrv/ModelKeyValues.cs: m_modelInfo.m_keyValueText as
  text; vite proxy entry). The obstacle gatherer takes the world's object nodes as input until the world builder
  is ported; obstacle order follows the builder walk (Hammer's follows node-pointer hashes).
- `GatherDoc.worldNodeId`: no GatherDoc is built in WP2's files yet. Whoever builds it (the nav tool's run, WP1/WP5)
  sets it to the `.vmap` root's `world` element's `nodeID` (`get(get(vmapDoc.file.root, 'world'), 'nodeID')`,
  lib/vmap/load.ts keeps the file in `VmapDoc.file`).
- [D, read] More of the world filter: CMapSmartProp +0x688 is an int the ctor 0x1809c2ad0 sets to -1 and the copy
  0x1809bb790 copies; also read by 0x180b0a110 (same reject rule) and 0x1809e9495; its writer is the `collisionMode` setter 0x1809d4d80
  (below). CModelHelper +0x5c0 = the skinned physics mesh index:
  0x1807ea6e0 sets -1, then, when the class's `model` variable metadata has skinned_physics_mesh_key_name, splits
  it on '.' and walks the model keyvalues (0x1813ed540 per part, 0x1813efa40 last) to a string; the first ... last
  render mesh (FUN_1806ac150 count, FUN_1810ab940) with +0x200 ≠ 0 whose name (0x1810b29a0) matches
  (0x181593968) stores its index. CMapPath physics type: vf208 0x18080f790 = 4 when vf276 0x1808103a0
  (static_collision int > 0 and radius float > 0), else 0. CModelHelper vf 0x170 = 0x180107080 (+0xb0 editor
  model byte).

WP2 state (2026-12-16, round 4, branch nav-wp2b):
- [D] CMapSmartProp +0x688 = the tool attribute `collisionMode` (GetAttributeTable_CMapSmartProp 0x1809d0e5b,
  CAttr_m_nPropCollisionMode; getter 0x1809d4cb0, setter 0x1809d4d80 `mov [rcx+0x688], edx`, a leaf without .pdata,
  which is why the displacement scan missed it; choices Default -1 / Not Solid 0 / Use VPhysics 6). Neighbours:
  +0x674 bakedLigthtingMode, +0x678 lightmapScaleBias, +0x67c / +0x67d bake double-sided / emissive, +0x680 emissive
  boost, +0x684 emissive mode, +0x690 collisionPropertyOverride (setters 0x1809d4d50..0x1809d4dc0). The filter reads
  `props.collisionMode`; lib/vmap/load.ts does not keep it yet (outside WP2's files: one attribute to copy next to
  smartPropFilename).
- [D] Aggregate +0x98 (FUN_181435d90) = the FE model (PhysFeModelDesc_t*): 0x180ab7580 passes it to world vf 0x208 =
  CVPhys2World 0x180064460 → 0x1801f0840 → CRnSoftbody ctor 0x18026ea20 (+0x60), whose SetLinkParent 0x1802795e8
  reads +0x2a0 / +0x2a8 = m_FollowNodes. Closes PHYSICS_TOOL.md §2.3's +0x98 item.
- [D] Ported: world node walk and filter (`gather/world-filter.ts`, `gather/world-builder.ts`): 0x180b3b830,
  0x180b3b6a0, 0x180b3c030 (excluded subtrees), 0x180b3d5d0 (sort + unique by node pointer: the port keeps first-visit
  order; one object per instance path), FUN_180861040 mode 2 (node and referrers must be shown), 0x180b3de10,
  0x180b3c7d0 (CMapPath vf208 0x18080f790 / vf276 0x1808103a0, CMapStaticOverlay vf 0x680 = 0x180070e00),
  0x1807ea6e0 (+0x5c0: no CS2 class has skinned_physics_mesh_key_name, so -1). Model facts come in through
  `WorldModels` (parts +0x78, m_nFlags, FE model); the thumbsrv route that serves them is not written yet.
- [D] Ported: vphysics2 triangulators (`lib/navgen/input/shape-tris.ts`): 0x1802661f0's types 0 / 2 / 3: sphere
  0x18016c9b0 → 0x18016c380 (n 5, m 12: 5 columns at −2π·i/5, 12 rings at j·π/13 − π/2, poles on ±x; tier0 V_sinf /
  V_cosf = crtSinf / crtCosf), hull 0x180130e60 (positions × scale, one fan per face), mesh 0x1802643e0 / 0x180260f50
  (flags & 8: leaf nodes in order; corners scaled per axis, three new vertices per triangle). 0x180265cf0 does nothing
  with navsystem's null user list.
- Read, not ported yet: capsule 0x18016f5d0 → 0x18016ed50(capsule, out, tris, 12, 2) (asm read to 0x18016f468; its
  frame 0x18008d5b0 and the per-vertex transforms 0x18008d6d0 / 0x18008d690 are leaves hdis cannot bound: read them
  with --end); compound 0x1802605d0 (shape +0xc0: +0x110 spheres → 0x18016c9b0(5, 12) with the scale +0xb8, +0x100
  capsules (0x1c bytes) → 0x18016f5d0, then hulls +0xf0 (0xf8 bytes) …); 0x180048b20's body loop (bounds test is x / y
  only: min.x ≤ body max.x, body min.x ≤ max.x, min.y ≤ body max.y, body min.y ≤ max.y).
- Not started this round: the object build 0x180ab5ce0 / 0x180ab7110 / 0x180ab7580 / 0x180ab6a00 / 0x180ab6820,
  0x180ab5440, 0x181261600, the thumbsrv route with raw shapes (hull half-edges, mesh nodes / flags, sphere /
  capsule descs, collision attributes, FE model flag), the CRenderMesh +0x200 vector's source (0x70-byte entries
  freed with four buffers by the CRenderMesh dtor 0x1810afe10; no writer found by displacement; only reached for a
  class with skinned_physics_mesh_key_name), smart prop evaluation (CMapSmartProp's physics parts come from node vf
  0x6f8 of the evaluated smart prop, which the browser does not evaluate), and all of item 4 (gravity / links /
  ladders / nav space / oriented meshes / debug clips, prop_deformable, handle +0x530, referrer order, prefab child
  worlds).

WP2 state (2026-12-16, round 5, branch nav-wp2b):
- Done: `lib/vmap/load.ts` keeps CMapSmartProp `collisionMode` (+0x688) in props (`smartPropCollision`). Capsule
  0x18016f5d0 / 0x18016ed50 (`input/capsule-tris.ts`; frame 0x18008d5b0, normalize 0x180088f50 / 0x18008d4e0, the
  SIMD transforms 0x18008d6d0 / 0x18008d690 read from the disassembly), compound 0x1802605d0 and the type dispatch
  0x1802661f0 (`input/shape-tris.ts`). Gatherer 0x180048b20 (`input/tri-soup.ts`, `navGenGatherTris` for WP4's
  hook), bounds clip 0x180046fc0 and NONAV removal 0x180049210 (`input/tri-soup-filter.ts`).
- Findings: the NONAV boxes in 0x180048b20 (body skip) and 0x180049210 are **shrunk** by maxRadius (lo = min + r,
  hi = max − r), not grown. The query 0x180028ae0 (= hammer 0x18123b9e0) adds the layer of hash 0xdd7f7e69 =
  "navclip" (MurmurHash2 seed 0x31415926). The base registration (vphysics2 0x180296fa0; client C_CSGameRules
  0x180767a20 adds csgo_team1 … csgo_dropped_hostage only) has no navclip, but Hammer's world build registers it:
  the layer-mask parser 0x180299370 calls 0x180299500, which adds an unknown name at the lowest free bit, and the
  record build 0x180aaec40 parses the mapbuilder.navclip layer (table 0x1821e1300). So after a build with a navclip
  material the lookup finds it and interactsWith = 0xc3021 | 1 << index (corrected 2026-12-18; the earlier note said
  no registry registers it); object set 3,
  group 3 (ConditionallySolid). World vf 0x4b0 = CVPhys2World 0x180065b80 → 0x1801ff7b0: body motion type (+0x54)
  against the object set bits, then 0x1802facf0 (WP5b `rnShouldQueryShape`). `tri-soup.ts` takes that as the
  world's `shouldQueryShape` (WP5b is not merged here; its RnQueryAttr matches `NavSoupQuery` field for field).
- Simplification 0x180ab5440 is not a small port: it welds at 1/32 and calls the meshutils simplifier 0x180d3f6c0
  (double precision, FUN_181375fe0 … 0x18137b3a0, ~24 KB of code). Every mesh with a physics type goes through it
  (default error from the game settings, COLLISION_SUBDIV_UV.md). Needs its own work package; the object build
  (0x180ab5ce0 / 0x180ab7110 → 0x180aaf7c0) depends on it. Group filter 0x181261600 = group-name lookup
  0x18022bc50 != -1.
- Smart prop interface the world builder needs (for the smart prop evaluation package): FUN_180ab5ce0 calls node vf
  0x6f8(node, object +0x48, &list) for every node that is not CMapMesh / CMapPath; the list holds 0xc0-byte parts,
  each built by FUN_180ab7580: +0x00 the model (its +0x38 handle, vf 0x38 a byte compared with the object's +0x70),
  +0x08 the GD class (+0x18 name, +0xc0 metadata read by 0x180ab6820 for BasePhysicsSimulated / collision_group),
  +0x10..+0x3c the part transform (two 16-byte vectors and a scale vec3, compared with the object's +0x30..+0x58),
  +0x40 data tested by FUN_180c268c0. For a CMapSmartProp the evaluated output must give this list.
- Oriented volumes (coordinator request; read, not ported): 0x180b351d0 clears input +0xa8, then for
  info_gravity_shift with CreateProjectedNavMesh and every info_nav_oriented calls 0x180b35040: class check
  0x180bc9a00, 0x180bc84b0 builds 0x258-byte shift objects (0x180bc70f0) per instance path from the entity's
  `trigger_area` targets and the CMapMesh children of its `mesh_gravity` targets; each becomes a 0x78-byte
  CNavGenNonZUpVolumeInfoOrientationShift (vtable 0x1817dc100: vf0 0x180b35450 → contains 0x180bc8ad0, vf8
  0x180b35460 → gravity 0x180bc9550, vf 0x10 dtor), +0x08 / +0x14 the shift's local box, +0x20..+0x4c its matrix,
  +0x50 priority (shift +0x48), +0x54 / +0x60 two vec3s (0x18122f7a0, shift +0x50 / +0x5c), +0x70 the shift.
  Shapes by shift +0x4c: 0 box + second box (0x180bfde00), 4/5/0x10/0x11 box, 2/3 box + sphere (+0xb8, r² +0xd0),
  6/7 box + cylinder (axis 0x180bc8ed0 +0xc4); gravity: 0 constant +0xc4, 0xe −0x180bc9030, 0x11 0x180bc9660, else
  0x180bc8150 normalized. Left: 0x180bc70f0 and its callees (0x180bc7660, 0x180bc9ae0, 0x180b32af0), the remaining
  cluster (0x180bc70f0–0x180bca280); then replace `orientedVolumes: unknown[]` with WP3b's `OrientedVolumeRef`.
- Not started: object build + thumbsrv model-physics route (waits on the simplifier decision), the remaining item 4
  gatherers.

WP2 state (2026-12-16, round 6, branch nav-wp2c; nav-wp4b and nav-wp3b merged in):
- [D] Oriented volumes (`gather/gather-oriented.ts`, `gather/orientation-shift.ts`): 0x180b351d0, 0x180b35040,
  class test 0x180bc9a00 (entity_properties +0x538 → +0x98 = classname, strcmp), 0x180bc84b0 (trigger_area /
  mesh_gravity by targetname, flags 3; a trigger path pairs with the entity path when FUN_1808a4150's hashes match:
  MurmurHash2 seed 0x3501a674 over the path record's node pointers, inline ≤ 7 at +0x00 / count +0x50 and the
  overflow vector +0x38 / +0x40 (0x1808a3d80), i.e. the same instance chain), ctor 0x180bc70f0 (layout in the file
  header; +0x88 MatrixInvertTR, +0xb8 origin, +0xc4 the entity placement's first column, +0xd0 r²), contains
  0x180bc8ad0 (box types are the bit mask 0x24030 = 4, 5, 0xe, 0x11, not 0x10; 0x180bfde00 → 0x180bfcfe0 for type 0),
  gravity 0x180bc9550 / 0x180bc8150 / 0x180bc8ed0, wrapper vf0 0x180b35450 / vf8 0x180b35460. `gravity_type` −1 falls
  back to `orientation_type` (default 0), so an entity without keys is a type 0 box. One type for the +0xa8 objects:
  `NavGenOrientedVolume` (pipeline-types.ts) with box, matrix, priority, world bounds, contains, gravity; the runner
  0x1800250e0 calls vf0 / vf8 with 0x1800fc900 = (0, 0, 0) (read from the disassembly at 0x1800255e7), WP3b's
  `OrientedVolumeRef` is a Pick of it, `NavGenInput.orientedVolumes` is typed.
- Not ported yet (they throw `NavGenNotPortedError`): type 0xe with gravity meshes (0x180bc7660: polymesh triangles
  0x180cc4600, normals 0x180ccae80 / 0x1808bf0a0, a threaded tree build 0x181409c70 and its query 0x180bc6880;
  gravity 0x180bc9030) and type 0x11 (path_gravity: 0x180bc9ae0 builds a 0xa0-byte spline of the CMapPath's nodes,
  0x180c1b520 / 0x180c1d740 / 0x180c1aeb0, query 0x180bc9660 with 0x180c1aa50 / 0x180bf6060). Type 0xe without meshes
  is ported (the two warnings; gravity (−0, −0, 1)). Type 0x11 with no path target leaves +0x68 null and 0x180bc9660
  dereferences it (a Hammer crash: avoid it, never port it).
- [D] Nav links 0x180b33ac0 (`gather/gather-links-ladders.ts`: start = placement origin, end = start +
  locatoroffset +0x185c, not rotated), nav space 0x180b34610, oriented mesh flag 0x180b34550 (input +0x128 is a bool:
  `NavGenInput.orientedMesh`), debug clips 0x180b34380 (`gather/gather-nav-space.ts`; the clip box is the node's
  +0x134 through `helpers/selection-bounds.ts nodeBounds`). FUN_18092b4e0's flag 4 = append to the list (no clear);
  mode is a bit mask (4 class, 2 classname, 1 targetname).
- Next, in order: ladders 0x180b312c0 (read: func_ladder entities of the world list and child worlds 0x180b31060
  flags 7; each top-level world child that is no ladder: a mesh (vf 0x138) whose first face with material attribute
  0x1a382654 (vf 0x50) set → 0x180b31ed0, else its children through 0x180b32510; then every ladder's children's vf
  0x130 → 0x180b31ed0; records 0x28 bytes → 0x18122f430 / 0x18122f4b0 on the first argument), prop_deformable
  0x180b32f40, gravity meshes / paths above, handle +0x530, referrer order, prefab child worlds, then item 3.
- Branch note: `recast/recast-stage.ts` (WP3) still builds the old `NavGenRecastDebugStage` (`lines` / `tris` /
  `colors`) after nav-wp4b changed the record to the dll layout (`verts` / `indices`): tsc fails there until WP3
  follows (not a WP2 file).

WP2 state (2026-12-16, round 7, branch nav-wp2d; nav-wp4d and nav-wp6-simplify merged in):
- [D] Debug clip boxes (0x180b34380) read the node's +0x134 as the bounds update FUN_18085eb20 writes it, in float
  (`gather/node-world-box.ts`): a mesh's vf188 0x1808ed9a0 → FUN_1808f3140(mesh, identity, +0x134, +0x14c) puts the
  positions through vf 0xa0 into +0x134 (0x1808bfb10's fourth / fifth outputs, widened to ±0.0005 about the centre);
  each shown child adds its own +0x134 (FUN_18086daa0, no frame change); helper vf61: CAlignedBoxHelper 0x1807d23e0
  (mins / maxs + origin, float), CIconHelper / CErrorIndicatorHelper 0x1807d84f0 (origin), CModelHelper family
  0x1807ef910 (origin + +0xd8 unless nobounds), CBaseOrthoVolumeHelper 0x180b68200 / FUN_180b67730 (eight corners of
  the decal box through vf 0xa0, a flat axis ±0.5); empty → the origin. The model helper's +0xd8 is written by its
  bounds update 0x1807eeb40 (20261124 0x1807eeb30): fixed bounds = the model's instance box (FUN_181432780); default
  bounds = the posed box 0x181430060 → 0x18142e520 (bone poses) or the turned box; the caller hands that box in
  (`WorldBoxContext.posedModelBox`), the browser has no bone poses. The old double `selection-bounds.ts nodeBounds`
  (no rotation, no widening) is no longer used here.
- [D] Gravity type 0x11 (`gather/path-gravity.ts`): 0x180bc9ae0, spline 0x180c1b520 mode 1 (tangents 0x180c182c0
  mode 1), AngleQuaternion 0x180c01a00 (map-lights/light-obb.ts), samples 0x180c1aeb0 → 0x180c1aa50 (float Bernstein
  order from 0x180c1ad06), query 0x180bc9660 (closest sample segment 0x180bf6060, 0x180c1cf50 / 0x180c1af00, the fast
  slerp, normalise with the (0, 0, 0, 1) fallback 0x18677c0d0, −(q rotating (0, 0, 1)) 0x18251ce50; both bss values
  from their initialisers 0x180048a80 / 0x180058a60). Bit for bit against the dll in unicorn
  (`tools/re/navgen/gravity_path_emu.py`, `path-gravity.vectors.json`: records, knots, length, quaternions, samples,
  queries). No path (key missing, 0 or 2+ targets, not a CMapPath, no children) leaves +0x68 null: Hammer crashes at
  the first gravity query there; the port throws `NavGenNoGravityPathError` at that query instead. A one-child path
  builds no records and its query reads quat[−1]: treated as no path.
- Not done yet (round 8 below: done but the subdivided faces): type 0xe with gravity meshes still throws `NavGenNotPortedError`. Read: 0x180bc7660 (per 0x38-byte
  entry: GetPolygonMesh, FUN_180cc4600(poly, 2, 0, &pos, &idx, 0, &corners, 0, 0) = 0x180ccb9e0(poly, 2) faces +
  0x180cc46f0 with param 2 = 0, i.e. the subdivided triangulation for faces with a level (0x180d03b60 /
  0x180cf6740 / 0x180cfe0f0; hotspot-unwrap-chart.ts ports only param 2 = 1); positions through the entry matrix;
  per vertex the unique corner half-edges (FUN_1800c1060 sizes the per-vertex lists), normal = 0x1808bf0a0(poly,
  0x180ccae80(first corner), matrix); appended to +0x108 / +0xf0 (16-byte) / +0xd8 (indices + base) / +0x120; then
  the tree 0x181409c70(+0x138, verts16, idx, tris) = 0x18140ae00, then single-thread 0x181408960(tree, 0, 0) or, with
  tree +0xc8 set, the threaded 0x181409cc0 (~2,000 decompiled lines in all); query 0x180bc6880 (stack walk of 0x20-byte
  nodes +0xb0: min, child / first +0xc, max, count +0x1c; leaf triangles through +0x88 / +0x80 / FUN_181408950,
  closest point 0x180bf8050, box distance 0x180bf6d80, radius 500); gravity 0x180bc9030 (barycentric normal blend).
  prop_deformable 0x180b32f40 and the object build (0x180ab5ce0 …) not started this round.
- [D] Ladders (`gather/gather-ladders.ts`): FUN_180b312c0 (shown func_ladder entities by the class test, child worlds
  0x180b31060; the world's children walked with 0x180b32510, GetMapMesh vf 0x138 / 0x130, first material slot whose
  int attribute "mapbuilder.ladder" (vf 0x50, hash 0x1a382654) is set; the func_ladder children after), per placement
  the best face of 0x180b31ed0 (largest |top − bottom| · width, strict), the face record FUN_180b318f0 (corner bounds
  0x1808cd090 through 0x180bfde00, Newell normal 0x180ca2550 / 0x180bfb320 rotated by 0x180bfcfa0, s = (0,0,1) × n,
  u = n × s), output 0x18122f430 / 0x18122f4b0 into input +0x60 / +0x68 (`NavGenLadder`, WP2 section). The face record
  is bit for bit against the dll in unicorn (`tools/re/navgen/ladder_face_emu.py`, the polymesh reads fed with the
  corners, `gather-ladders.vectors.json`). The polymesh slot order: PolyMesh.materialOrder then first use; the .vmap
  reader (lib/vmap/polygon-mesh-reader.ts, not WP2's) does not keep the file's `materials` list, which matters only
  for a mesh with two different ladder materials. NavGenInput.ladders (WP1's field) is still typed `unknown[]`.

WP2 state (2026-12-16, round 8, branch nav-wp2e; nav-wp3d merged in):
- [D] PolyMesh.materialOrder is the .vmap's `materials` list (lib/vmap/polygon-mesh-reader.ts, test
  material-order.test.ts); NavGenInput.ladders is `NavGenLadder[]`.
- [D] Gravity mesh tree and query (`lib/navgen/input/tiny-bvh.ts`, `gravity-mesh-query.ts`): tinybvh PrepareBuild
  0x18140ae00 and the single-worker build 0x181408960 (binned SAH, 16 bins, node 1 left empty); query 0x180bc6880 (box
  distance 0x180bf6d80, closest point 0x180bf8050, radius 500, nearer child first, a tie replaces); gravity 0x180bc9030
  (barycentric normal blend, the 1e-8 guard, its two once-warnings). Threads: the shift ctor sets tree +0xc8 = 0 and
  +0xc9 = 1, so 0x181409cc0 runs worker threads only from 50,000 triangles; their node numbering then depends on
  timing but the tree's boxes and leaves do not, and the query reads only those, so its result is the single-worker
  one. Bit for bit in unicorn (`tools/re/navgen/gravity_mesh_emu.py`, `gravity_mesh_cases.py`, 13 cases up to 9,800
  triangles; 8 committed in `gravity-mesh-query.vectors.json`, the rest with GRAVITY_MESH_VECTORS).
- [D] Gravity mesh build 0x180bc7660 (`gather/gravity-mesh.ts`): FUN_180cc4600(poly, 2, 0, …): every face in face
  data row order (0x180ccb9e0 mode 2); 0x180cc46f0's polygon path (points from the first half-edge's head, each edge
  in 2^L steps, L = 0x180d03cd0(next(h)) = the level across the edge, Newell 0x180bfb320 + TriangulatePolygon
  0x180d25020 with the 0x180ca4080 cap); weld 0x180ca2fe0 (float-bit hash plus ==, first-use order; bit for bit in
  unicorn, `tools/re/navgen/weld_positions_emu.py`, `gravity-mesh-weld.vectors.json`); positions through the entry
  matrix 0x180bfde00; per vertex the first corner's head; normal 0x1808bf0a0 (unit Newell normal of each face round
  the vertex through the matrix, summed, VectorNormalize); then the tree. Type 0xe gravity = −0x180bc9030.
  `NavGenNotPortedError` is gone.
- Done in round 9: a gravity mesh face with a subdivision level (0x180d03b60 ≠ 0) takes 0x180cf6740 / 0x180cfe0f0 /
  0x180d03d80.
  0x180bc7660 as a whole was not run in unicorn (the polymesh would have to be built in emulated memory); its parts
  (weld, tree, query, gravity) are. Items 3–5 of the round (posed model box 0x1807eeb40 → 0x181430060 / 0x18142e520,
  prop_deformable 0x180b32f40 with remesh / clip / +0x530 / referrer order / prefab worlds, object build 0x180ab5ce0 …)
  not started.

WP2 state (2026-12-16, round 9, branch nav-wp2f):
- [D] Subdivided gravity mesh faces (`gather/gravity-subdiv.ts`, `gravity-mesh.ts`): 0x180cc46f0's param 2 = 0 path
  for a face whose level 0x180d03b60 ≠ 0: 0x180cf6740 (per half-edge from the first: level of the corner of
  twin(next(h)) when it has a face, ratio max(1, 2^L / 2^faceLevel) by int division); per h_i 0x180cfe0f0(poly, h_i, …,
  p = ratio_i, q = ratio_(i−1), out, 0x600) (records (a, b, t) into the (n+1)² grid of h_i's own corner, n =
  2^(level−1); level 0 or n·n·6 > 0x600 → none; the dll's 4× unrolled loops rolled up) and 0x180d03d80(poly, h_i, 0,
  0, grid, 0, 0, 0x121) = 0x180cf8690 (corners 0x180cf9470: head(h_i), the midpoints towards the next and previous
  heads, the centre summed from h_i on as inv·p + c; frame 0x180cf6d50: Newell 0x180bfb320 of the loop from h_i, d =
  centre − mid(heads of the first half-edge and its next), T = unit(N × d), B = unit(T × N), rows (B, T, N)) plus
  the corner's displacement block (+0x1b18 stream, +0x1d58 per corner) through 0x180bfcfa0; each record's position
  (g[b] − g[a])·t + g[a]; all three corners of a patch triangle are h_i. The polygon cap 0x180ca4080 counts only
  polygon-path faces (subdivided faces add 0x180cf7510 to the total, which only gates an empty result).
  `NavGenSubdividedGravityError` is gone. Bit for bit against the dll in unicorn (`tools/re/navgen/gravity_subdiv_emu.py`,
  `gravity-subdiv.vectors.json`: 36 record cases levels 0–5, 30 grids with and without displacement); the existing
  double-precision `lib/mesh/subdivision-frame.ts` grid (0x180cf8690) is the same function without the float order,
  so the gravity mesh uses the float port.

- Read this round, not ported (what items 2–4 of the round still need, in dependency order):
  - Object build for meshes / paths (item 4, the root of items 3 and 4): 0x180ab7110(object, node, path, flags,
    builder flags, name): body = world vf 0x1e8 (motion type 0 via vf 0x18; vf 0x2f0 / 0x2c0 / 0x300 / 0x2d0 cleared;
    name vf 0x4a8); flags & 1: M = 0x1808a4550(path, node) → 0x180bfb080 (column scales, unit columns, translation
    kept) → 0x180c01f50 quaternion, uniform scale = the largest |column scale| (|sx|, then |sy| when |sx| ≤ |sy|,
    then |sz| when that ≤ |sz|), body +0x30 position, +0x3c scale, +0x40 quaternion, +0x50 (1, 1, 1), vf 0x1b8
    (lib/mesh-import/f32-math.ts matrixDecompose has both pieces); flags & 2: parts = 0x180aaf7c0(node, builder
    flags, 0x1808a4290(path, node), deformer 0x1809dcac0, **group filter 0**, &parts, 0) — so 0x181261600 /
    0x18022bc50 (FNV-1a + (h << 17 ^ h) + (h >> 21) open-addressing lookup of the group name) is **not reached on
    the nav path**; each 0x70-byte part: +0x60 hull → body vf 0x68, else +0x68 mesh → vf 0x70 with scale (1, 1, 1);
    then shape vf 0x60 / 0x48 with the part's attributes (+0x08) and vf 0x28 when +0x58 is set.
    0x180aaf7c0: physics type vf 0x680; CMapMesh (vf 0x130) → parts 0x180ab2510 (per material, 0x90-byte soups;
    the collision display's `collisionTriangles` is not this function: it needs its own 1:1 read of 0x180ab2510 /
    0x180aaea80 / 0x180aaec40) and error = vf 0x6c0 (= vf216, `meshSimplifyError`); CMapPath with vf 0x8a0 → one part
    from vf 0x8a8 (+ CMapCable 0x180a10da0, `surface_properties`) through 0x180aaec40; with a deformer each part's
    vertices go through 0x180c1fde0 and, when deformer +0x70 is set, every part's index list is reversed; a part is
    skipped when non-solid (+0x2e == 1) without flag 0x40, empty, or ≤ 2 indices; error > 0 → 0x180ab5440
    (`simplifyPhysicsSoup`); then type 2 → IVPhysics2 vf 0x1f8 = vphysics2 `RnHullCreate`, type 3 → 0x180c3f820
    groups + 0x1812651f0 hulls, type 4 → vf 0x238 = vphysics2 `RnMeshCreate` 0x1801ad8a0 (weld, BVH 0x1801a4070, …).
    **Blocker:** the nav triangles of a map mesh are the RnHull / RnMesh these vphysics2 builders make (shape-tris.ts
    reads hull faces and the mesh BVH's leaf order); neither builder is ported in the repo (lib/mesh/convex-hull.ts and
    lib/physics/hull.ts are browser stand-ins). That is a vphysics2 package of its own (RnHullCreate, RnMeshCreate and
    their callees), verifiable by running vphysics2_20261124.dll in unicorn like the meshutils simplifier.
  - Model parts (item 4): 0x180ab7580 (1,227 decompiled lines), 0x180ab6a00 (CRenderMesh +0x200 parts: transform
    compare, vf 0x1b8, 0x181432150 bone pose, 0x1800f8230), 0x180ab6820 (attributes: a fresh part when param 3
    (`0, 0, 0, 0xffffffff00000000, 0x0700000000000000`, +0x26 = 1); else interacts-with |= 0xc3001 when the class's
    +0xc ≠ 5 and (0x1806a6e60 false or flags & 8), or the class derives from BasePhysicsSimulated; metadata
    `collision_group` → IVPhysics2 vf 0xd8 → vf 0x40 → vf 0x28 (MurmurHash2 seed 0x31415926) ≥ 0 → +0x26; with
    0x1806a6e60 false bit 10 of +0 is cleared). The model physics data (aggregate parts, hulls, meshes, spheres,
    capsules, attributes, joints, FE model) are compiled in the vmdl_c, so the thumbsrv route can serve them raw;
    not written this round.
  - prop_deformable 0x180b32f40 (item 3): prop_deformable entities of the document world (0x18092b220 flags 3) with
    `block_base_nav_mesh` → attribute NavGen / NONAV (0x18122c9a0); world = 0x180b3b6a0(list, 0x10, null) (needs the
    object build above); triangles 0x18123ee60(world +8, bounds input +0x194 / +0x19c / +0x1a4, …) (hammer's copy of
    navsystem 0x180048b20, `tri-soup.ts`); remesh 0x180d5f380(out, verts, nverts, idx, ntris, params {100.0f, 5, 10 (8 bytes), 0 (8 bytes),
    1.0f, 0.9f, 40.0f, 0, 1, 0, 0, 0}); then per output triangle the unit normal (inline normalise) and, when any
    component is outside ±0.01, a frame 0x180bfd330(normal) and an oriented box of the triangle about its centroid
    (sum · 0.33333334). [D] Ported 2026-12-19 (27246c1): `gather/gather-deformable.ts` (Step order, NONAV registered
    there), the world built first in `prepare`, the soup / remesh / boxes in the worker (`input/deformable-boxes.ts`,
    disassembly 0x180b33140..0x180b33879: normal (ny² + nz²) + nx², boxes unless every component is inside
    (−0.01, 0.01), projections (dy·Y + dx·X) + dz·Z packed, minss / maxss; 0x180bfd330 = 0x180bfd030(n, B, A) then
    A · −1, bit-exact in unicorn on 309 normals). Only the CNavGenInput ctor 0x180341d0b writes +0x194 (scan of
    0x180340000–0x180350000, 0x180b30000–0x180b40000, 0x181228000–0x181245000), so the soup is unclipped.
  - Posed model box (item 2): 0x1807eeb40 mode 1: model box 0x181432780 (+0x18 / +0x24); R = 0x180bf5070(instance
    angles 0x1809833e0), S = 0x180bfc280(instance scale 0x180983790, or +0x100 × 3), turned box 0x180bfc8d0(R·S, box);
    deformer (0x1809dcac0 of the owner) → both boxes through 0x180c1f750 (12 box edges × 16 points 0x180c27ea0, the
    lattice 0x180c1fe90, bounds); +0xc0 / +0xd8 cleared; posed = 0x181430060(instance, R·S, …) (boxes reset to
    ±FLT_MAX, then 0x18142e520); posed → +0xc0 ∪= bone box, ∪= model box + offset; +0xd8 ∪= posed box, ∪= turned box +
    0x180bfde00(R, offset); else +0xc0 ∪= model box, +0xd8 ∪= turned box; +0xc0 scaled by S (0x18086d890).
    0x18142e520: skeleton bones (model +0x178) > 0; gate: instance vf 0x160 (CHammerModelInstance: 0), else anim
    instance +0x2b0 with (posed-skeleton count vf 0x80 > 0 or a sequence 0x1810aa190 ≠ −1), else +0x3e8, vf 0x78
    (entity posed skeleton), +0x2b8, vf 0x170 (0): none → no posed box; then 0x18143b770 builds the pose (+0x390 bone
    overrides; AnimGraph2 +0x298 → 0x18142d420; vf 0x170 parent pose; +0x2b8 / vf 0x78 entity skeleton →
    0x1810b7600 / 0x1810b68b0 / 0x1810b6eb0; else the rest pose 0x1810aace0 and, with an anim instance, its sampled
    pose vf 0x90 → 0x1810bc0c0); offset = translation of pose[0] · inverse(bind of bone 0, 0x1810aae30); each bone
    with flags (skeleton +0x80) & 0x4a0 == 0x480 and & 0x400008 ≠ 0x400000 adds its pose position (+0x328, 32-byte
    entries) to the local box and R·S · it (0x180bfde00) to the posed box; then each child instance (+0x3c8, count
    +0x3c0) with 0x18142fae0(child, 1) recursively. **Blocker:** the pose is the animation runtime's (time-dependent
    sampled sequence, entity skeleton keys, AnimGraph2), and when the anim instance exists is itself still open in
    OVERLAYS_NAV_DETAIL.md (+0x440 list); the browser has no 1:1 sampler on this branch (i-items-g22-particles has
    one, not merged) and no bone flags in /modelanim. `WorldBoxContext.posedModelBox` stays the caller's input; it is
    read only for the oriented-mesh debug clip boxes.

**WP3 — Recast** (navsystem S2c + S2d: 260 funcs, ~237 KB; the largest)
- Files: `web/src/lib/navgen/recast/` one file per Recast unit (`rasterize.ts`, `filter.ts`, `compact.ts`,
  `area.ts`, `region-watershed.ts`, `region-monotone.ts`, `region-layers.ts`, `contour.ts`, `poly-mesh.ts`,
  `poly-mesh-detail.ts`, `chunky-mesh.ts`, `tiles.ts`, `recast-stage.ts`, `non-zup.ts`, `oriented-voxels*.ts`),
  plus `recast-debug.ts` (capture records).
- Ports: 0x180074330, 0x180084da0, 0x1800852a0, 0x180081710, rc* 0x1800a7e00–0x1800bf000, 0x180076980 / 0x180076b70;
  the oriented voxel region only if WP2 finds maps that use info_nav_oriented_mesh.
- Tests: upstream recastnavigation's own test cases as a first check (only where the decompile matches), then
  per-tile dumps from reference (a); float32 order kept (`Math.fround`), CLAUDE.md "Float solvers" for speed.
- Status 2026-12-16 (branch nav-wp3): [D] heightfield 0x1800a7f30 / 0x1800a88b0 / addSpan 0x1800a8d60 (Valve's area
  merge) / 0x1800a8af0, rasterize 0x1800a8fc0 / 0x1800a9230 / 0x1800a9780, mark walkable 0x1800a8b70, chunky mesh
  0x1800bedb0 / 0x1800bf0f0 / 0x1800beb00 / 0x1800bf020, filters 0x1800a9f50 / 0x1800a9a70 / 0x1800a9910 (three
  agent heights: areas 0x3c / 0x3d / 0x3e), compact 0x1800a7ff0, Valve's erode 0x1800aa900 (+ 0x1800aab30, abb50,
  aace0, ab460, aa740, ab1d0, aa060, aa390, aaff0), distance field 0x1800afdc0 / ac5d0 / ac260, watershed regions
  0x1800b05a0 (+ b1460, acd10, ad3d0, ae7a0, b1720, acbd0, af6d0), contours 0x1800b2a10 (+ b4930, b1ba0, b3880,
  b3700, b20f0, b1ec0, b1b40, b1b60), mark overhang 0x1800ab780 (Valve's median filter), monotone 0x1800b0de0,
  layers 0x1800aff50 (+ ad880), poly mesh 0x1800b5ce0 (+ b8130, b4e50, b5120, b5780, b6b50, b53e0, b5570, b5a50,
  b5b90; removeVertex keeps the first vertex's region, no RC_MULTIPLE_REGS), detail mesh 0x1800bd2e0 (+ bb7a0,
  bc070, b84c0, bb450, bce00, baa30, bb000, bdf70, ba500, b9f50, b9d40, bcc50, bb260; Recast 1.5's height patch
  and getHeight, triangulateHull's dmin starts at 0 so the fan always starts at hull[0]). Valve's departures from
  upstream are named in each file's header. [D 2026-12-16, rounds 8–9] stage 0x180074330 (`recast-stage.ts`), driver
  0x180084da0 (poly +0x62 = hull), builder input 0x1800852a0 (`recast-input.ts`: Source -> Recast through the 3x4 rows
  (0,-0.0254,0,0) (0,0,0.0254,0) (-0.0254,0,0,0) and VectorTransform 0x1800ee160, fan tris, bounds clip, chunky mesh,
  build config), job loop 0x180081710 / single job 0x180081210 (params +0x58) / per-job build 0x180082090 / 0x1800814b0
  / 0x1800850a0 (`recast-tiles.ts`; grid 0x1800a8870 x outer, z inner; origins from the unshrunk bmin), merge
  0x180082280 (`recast-merge.ts`: MatrixInvert 0x1800ed380, one poly per detail triangle via 0x18004fe30, area 0x20 ->
  +0x44 = 4, '=' / '>' -> +0x40 = 1 / 2) and its debug capture (`recast-debug-capture.ts`: six 0x38-byte records
  name / 16-byte vertex vector / index vector; WP4's NavGenRecastDebugStage gets the triangles expanded), non-Z-up
  0x180076980 / 0x180076b70 (`recast-non-zup.ts`). Hammer crashes avoided (output otherwise 1:1): detailSampleDist is
  0 when NavDetailSampleDistance * 0.0254 < cs, and buildPolyDetail with nhull 0 loops forever in triangulateHull (the
  port leaves such a polygon without detail triangles); the Distance Field capture reads chf +0x58 unchecked, null
  with recast_partitioning 1 / 2 (the port skips that stage). Not yet ported: the oriented voxel region
  0x180088000–0x1800a7e00 (reachable: 0x180074330 takes it when the input bounds are empty and input +0x128 is set).
  Oriented path state: [D] input 0x180087530 (`oriented-input.ts`), tile jobs 0x180086790 (`oriented-jobs.ts`).
  [D 2026-12-16, WP3b] the column CUtlHashtable<int, int> (`oriented-hashtable.ts`: find 0x1800885e0 (fmix32 key
  hash), insert 0x1800881c0, remove 0x180088390, displace 0x18008d6a0, rehash 0x18008eca0 / 0x18008ebc0), the voxel
  field 0x18008bdc0 (0x150 bytes; columns are 0x20-byte hashtables z -> cell, -1 solid, -2 cleared; cells 0x1b8
  bytes, append 0x18008d4b0 + face links 0x18008c060, compaction 0x180099d50; `oriented-field.ts`), the gravity
  callback 0x18006f5a0 (`oriented-gravity.ts`; the volumes' vf 0x00 contains / vf 0x08 gravity / +0x50 priority are
  called through an interface, their classes are WP2's info_nav_oriented / info_gravity_shift), ClipPolyToPlane
  0x180097640 and the voxel walk 0x18009e650 (`oriented-clip.ts`), the rasterizer 0x1800966d0 + 0x1800970c0 (+
  0x1800f2fb0; `oriented-rasterize.ts`), the climb clear 0x180093030 (+ visitor 0x18008d210) and the height filter
  0x180093350 (+ 0x180095990, visitor 0x1800a25a0; `oriented-filter.ts`). [D 2026-12-16, WP3c] the erode 0x180091df0 (`oriented-erode.ts`: links 0x18008db40, distance from failed-link cells (+0x1a0) and from open links (+0x1a1, link +0x0c clear), radius / radius-2 solidify (column insert 0x1800881c0 of -1), height-class spread 0x180095290 for class 2 then 1 (`oriented-erode-height.ts`), tile-edge border pairs sorted by 0x18008b600 (MSVC std::sort, predicate 0x180088810: distance then cell; cells are unique so there are no ties; `lib/tier0/msvc-sort.ts`), link reset after compaction that keeps link +0x0d (the disassembly reloads the byte around the 16-byte store, 0x1800924e3..0x1800925aa), removal of cells with no flagged face (0x180088390), compact, link again), the distance spread 0x18008dee0 (+ int std::sort 0x18008b200) and CUtlVector<ushort> insert 0x180014000 (`oriented-erode-distance.ts`); the pair vector insert 0x180095500 is the same template for 8-byte elements. [D 2026-12-16, WP3c] regions 0x180098140 (`oriented-regions.ts`: level stacks by distance / 2 (0x180030560), expand 0x180098e10 and flood 0x1800996e0 (`oriented-regions-grow.ts`; a cell joins a region when its up is within nav_gen_oriented_max_region_range (ConVar data 0x1801386c8 +0x58) of the region's direction, tier0 V_acosf, 0.01 per-component shortcut, same height class), 0x1800950b0 neighbour gather, border-region merge over 0x28-byte records (0x180095800 / 0x18008c0f0) sorted by 0x18008bb70 (MSVC std::sort on +0x24), renumbering 1..n; the record past the last region id is numbered too), the contour walk 0x18009e1b0 (`oriented-polys-walk.ts`; face corner table and tile-border corner classes 0..5). Done in WP3d (below): 0x18008d7c0, the polygon builder 0x18009d630 and its subtree, the merge 0x180087170 and the job body 0x180085fd0.
  [D 2026-12-16, WP3d] the oriented path end to end, every piece checked against the dll in unicorn (`tools/re/navgen/oriented_*_cases.py`, `oriented_emu.py` lays the field out; vectors next to the tests): field members +0xe0 max distance, +0xe8 0x50-byte region records (ctor 0x180095650: outer -1; dtor 0x18008c540), +0x100 region class bytes, +0x118 per-region 0x18-byte vertex vectors; the region pass 0x18008d7c0 (`oriented-regions-pass.ts`: seeds at +0x1a1 cells, else one tier0 RandomInt(0, n - 1) cell; spread 0x18008dee0 and seed the first unreached cell until none; regions 0x180098140; +0x1a2 / +0xe0 / +0x1a4 / link +0x08); the polygon builder 0x18009d630 (`oriented-polys-build.ts`: one contour walk per flagged face's first link with +0x0e clear and another region, class = max +0x1b4; simplify 0x18009b150 (`oriented-polys-simplify.ts`, a failed one cleared), winding 0x180095ca0 into outer / holes, hole merge 0x18009c720 (`oriented-polys-holes.ts`), ear clipping 0x1800a0da0 with the ear test lambda 0x18008c650 (vtable 0x180100590, call 0x1800a2740; `oriented-polys-ears.ts`), corner positions 0x1800a2330, frames 0x1800edf20 / 0x1800ed970 and segment helpers 0x1800ebad0 / 0x1800ebeb0 / 0x1800eb990 / 0x1800ec160 (`oriented-polys-frame.ts`, `oriented-polys-math.ts`), voxel snap 0x180097c50 with the voxel-line lambda 0x1800a2650 (vtable 0x1801005c8 via 0x18009e650; `oriented-polys-snap.ts`), then per triangle the edge detail 0x18009ec80 (edge samples 0x180099fa0, std::sort 0x18008b0a0 by distance from the edge start, smallest-perimeter hull zig-zag; `oriented-detail-edges.ts`) and, when the triangle's smallest vertex-edge distance is at least 4 x detailSampleDist^2, the inner samples 0x18009a880 (tangents 0x1800eb060, inside test 0x1800963d0, closest point 0x1800f2af0, barycentric 0x1800eced0) and their insertion 0x1800a04a0 (farthest sample 0x180094310; `oriented-detail-inner.ts`); a triangle whose detail has more than one triangle is replaced); the job body 0x180085fd0 (`oriented-job-run.ts`); the merge 0x180087170: 0x1800926f0 (`oriented-merge.ts`: three new vertices per triangle, record gravity = -up flagged default when (0, 0, -1), +0x40 = region class, normal 0x18004d9a0) and the debug lambdas 0x180087d40 / 0x180087ed0 / 0x180087f90 / 0x180088010 / 0x1800880c0 over the walks 0x180094ac0 / 0x1800945d0 -> 0x1800945e0 / 0x1800947f0 / 0x180094950, quads 0x180094c60, append 0x180086170 (`oriented-debug.ts`); the driver 0x1800873b0 and tile loop 0x180086790 (`oriented-navigation.ts`: poly set cleared, five debug stages, jobs merged in the one-worker completion order, "Oriented Mesh: %d / %d" every 500 jobs, +0x62 = input +0x190). The Recast stage 0x180074330 now takes this path instead of throwing. The erode 0x180091df0 with both link passes matches the dll on 10 generated fields (`oriented-erode-dll.test.ts`).
  [D 2026-12-16, WP3c links] the face linking 0x18008db40 (`oriented-links.ts`, export `linkOrientedFaces`): pass 1
  0x18008f090 and pass 2 0x1800913b0 (`oriented-links-step.ts`: walk against the face normal to a cell to step onto,
  fill the walked voxels with new cells), pass 3 0x180093610 (`oriented-links-neighbour.ts`: the corner neighbour,
  link records written both ways), pass 4 the +0x1a1 open-link flag. The three functions' stack tables (a 96-byte
  corner table and a 24 x 9 int step table built from .rdata xmm constants) were read by tracking the stores in the
  disassembly; every indexed read sees the same table. Face link record (0x10 bytes at face +4): +0 neighbour cell,
  +4 face, +5 link, +8 int, +0xc byte (0x180093610's out-of-bounds flag when the link stays -1), +0xd byte (erode),
  +0xe byte. Cell +0x1a0 byte = a pass 1 / 2 fill failed, +0x1a1 byte = a set face has a -1 link, +0x1a2 u16 0xffff
  (0x18008d4b0 writes the three as one u32 0xffff0000). Passes 1 / 2 hold the cell vector pointer per cell: a fill
  whose append grows the vector (UtlVectorMemory_CalcNewAllocationCount 0x1801a7290: 1, 2, 4, ...; tier0 Realloc ->
  mi_realloc 0x1801ffdc0 moves any block that outgrows its usable size, which a doubled 0x1b8 x n block always does)
  leaves the loop on the freed block for the rest of that cell: its +0x1a0 writes are lost (ported: field
  `cellsCap`, `tier0/utl-vector-memory.ts`); its face flag reads decide the same as the live ones (only a face a that
  was clear changes, to flag + flag1). 0x1800913b0 / 0x18008f090 read the target's up through a pointer taken before
  their appends: the freed block still holds it.
  Hashtable slot order [D 2026-12-16, WP3b]: of the oriented subtree only the debug capture 0x1800945e0 ("Dense
  voxels", from the merge 0x180087170 via 0x1800945d0) walks a column's slots (0 .. buckets-1); the other stages only
  find / insert / remove, the destructors 0x18008bdc0 (error path) / 0x18008c210 walk them to free. The bucket count
  is not allocator-dependent: a rehash asks CUtlMemory 0x180010ea0 for pow2(max(n, 0x20)) 12-byte slots and doubles
  the buckets only while 2 x buckets <= GetSize / 12. tier0 (20261112 = 20261124 here) runs mimalloc: GetSize vf 0x88
  0x1801342f0 -> mi_usable_size 0x180200090 (page block size +0x28; the aligned path 0x1801fffd0 gives the same for
  a block start), Realloc vf 0x10 0x180134a60 -> mi_malloc 0x1801fff50; sizes <= 64 KiB use _mi_bin 0x180203540
  (MI_ALIGN2W; block sizes read from _mi_heap_empty 0x1802f1e00 + 0x500: 8, 16, 24, ..., 48, 64, 80, 96, 112, 128,
  160, ...), larger ones _mi_os_good_alloc_size 0x180205950 (page size 0x1000 from GetSystemInfo 0x1801fe9c0 below
  512 KiB, then 64 KiB / 256 KiB / 1 MiB / 4 MiB). 12 x 2^k bytes (k >= 5) is a bin size up to 49,152 and a multiple
  of every larger step, so GetSize == the request and buckets == pow2(max(n, 0x20)) always; the port sizes it so.
  One binary UB kept visible: mergeRegionHoles reads diags[holeIndex] (upstream's slip); a slot no hole wrote is
  uninitialised heap in the dll, taken as -1 in the port.

**WP4 — pipeline driver and polygon stages A** (navsystem S0, S1 driver, S2a/b/e/f/g/h, S3, S4: ~330 funcs, ~170 KB)
- Files: `web/src/lib/navgen/` `run-nav-gen.ts` (vf11 / 0x1800217b0), `pipeline.ts` (0x180022b60 + runner
  0x1800250e0 + logging), `convars.ts`, `project-settings.ts` (gameinfo / vdata, S0), `poly-set.ts`
  (CNavGenPoly / vertex data), `stages/weld-degens.ts`, `stages/no-nav.ts`, `stages/vertical.ts`,
  `stages/merge-polys*.ts`, `stages/edge-limits.ts`, `stages/markup-split.ts`, `projected-meshes.ts`,
  `output.ts` (0x180022200 → NavLoadOutput: CNavMesh + debug stages).
- Ports: stages 1–5, 7–22 and the shared poly utilities; calls WP3's Recast stage and WP5's stages through the
  `NavGenStageName` table.
- Tests: per-stage unit tests; whole-pipeline run on the zoo maps against reference (a) stage dumps.

**WP5 — polygon stages B** (navsystem S2i–S2o: ~111 funcs, ~89 KB)
- Files: `web/src/lib/navgen/stages/` `clip-clearance.ts`, `connections.ts`, `bottleneck-splits.ts`,
  `connection-splits.ts`, `jumps.ts`, `small-areas.ts`, `ladders.ts`, `islands.ts`, and
  `web/src/lib/navgen/hull-query.ts` (the world queries ClipPolysToHullClearance / AddJumps make, on `lib/physics`).
- Ports: stages 23–31 + the extra IslandRemoval.
- Tests: hand-made poly sets with known connections; reference (a) stage dumps.

- WP4 state (2026-12-16, branch nav-wp4):
  - [D] `convars.ts`: all 44 navsystem ConVars (42 generator + nav_gen_true / nav_gen_false), handle, default,
    registration address; CS2 gameinfo overrides (nav_gen_agent_radius_buffer 0.75, jump min overlap 0.1).
  - [D] `project-settings.ts`: S0 0x18001cdd0 (load once, preset lookup 0x18001c220, deprecated hulls 0x18001ca80),
    CNavHullVData 0x180041770 with defaults 0x18007d370, hull 0x18001e880, params resolve 0x18001b7a0; template
    hull 0x180129070 and project globals 0x180129010 from .data.
  - [D] `poly-set.ts` (CNavGenPoly 0x88 layout, vertex records 0x180044f90 / 0x1800775e0), `poly-geom.ts`
    (0x1800808f0, 0x18004d9a0, 0x18005af00, 0x18005b120 / 0x18005b290).
  - [D] stages ValidateVertices 0x1800776d0, RemoveDegens 0x18005b5f0, WeldVertices 0x180062410
    (`stages/weld-degens.ts`), RemoveStrayVerticalPolys 0x180075b90 (`stages/vertical.ts`; input +0x128 is the
    "info_nav_oriented_mesh present" bool written by hammer 0x180b34550; V_cosd = tier0 static CRT cos
    0x1802e0920, instruction-identical to `crtCos`).
  - [D] `pipeline-types.ts` (WP4's shared types; navgen-types.ts is at the 300-line limit): CNavGenPolyProcessor
    (ctor 0x1800691f0: +0x10 world, +0x18 vertex data, +0x48 polys, +0x60 / +0x61 pass flags, +0x64 record,
    +0x78 / +0x80 projected point maps, +0x88 ladder vector), WP2's gatherer 0x180048b20, WP3's Recast stages, WP5's
    stages B with their bound arguments, the +0x80 connection list as 0x18006bee0 rebases it, movable / oriented
    volume inputs.
  - [D] CNavGenPoly +0x10..+0x3f = bounds doubles (minX, maxX, minY, maxY, minZ, maxZ; writer 0x180076d40);
    vertex record = gravity direction + "default" flag (+0x0c); grown records / polys leave the other bytes unwritten.
  - [D] stage table 0x180022b60 (`pipeline-stages.ts`), stage loop 0x180020820 + capture 0x180069570
    (`pipeline-run.ts`), hull passes 0x1800260e0 with 0x18004e4d0 / 0x180022720 / 0x18006bee0 / 0x18004fdb0
    (`pipeline-pass.ts`), runner 0x1800250e0 with 0x180073ef0 / 0x180020cc0 (`runner.ts`), the projected-mesh math
    0x18001f7c0 / 0x1800ee160 / 0x1800edfd0 / 0x1800278b0 / 0x180027990 / 0x180027a00 / 0x180027b10
    (`navgen-math.ts`), vf11 0x180009720 + RunPolyclip 0x1800217b0 (`run-nav-gen.ts`; the space build and the flow
    map throw instead of running).
  - [D] LimitMaxPolyEdges 0x180073ab0 / 0x180059240 + fan area 0x18004d060 (`stages/edge-limits.ts`, `poly-geom.ts`),
    triangulator 0x1800f3780 with 0x1800f30b0 / 0x1800f3d70 / 0x1800f33c0 / 0x1800ebd60 / 0x1800ec0f0
    (`lib/meshutils/triangulate-polygon.ts`, `lib/mathlib/f32-ops.ts`; the same machine code as hammer 0x180d25020,
    so `lib/mesh-import/polygon-triangulate.ts` now calls it: its ear score 1/s + (om+om) and NaN cases follow the
    binary); LimitMaxPolyEdgeLen 0x180073a90 / 0x180057b90 / 0x180057de0 (`stages/edge-len.ts`),
    winding clip 0x18004fe60 + 0x180080820 and winding to polys 0x18004c280 / 0x18004bbe0 (`winding.ts`),
    clipped-point records 0x18004f450 / 0x1800802b0 / 0x1800eced0 / 0x18004ecb0 (`vert-records.ts`).
  - [D] RemovePolysMarkedNoNav 0x180074590 (`stages/no-nav.ts`; stages 4 / 10) with the quantized poly tree
    0x180069a40 / 0x18004a070 / 0x180048980 (keys 0x180047aa0 / 0x180044fb0, sort 0x1800ee980, 0x18004aff0,
    0x180047fb0; queries 0x180060a60 / 0x1800610c0 / 0x18005f110; `quant-tree.ts`; a count-0 poly's leaf index stays
    −1 and is skipped, where the dll would read an unwritten slot), SplitPolysByMarkup 0x180075f40
    (`stages/markup-split.ts`; predicate 0x180077cf0 → 0x18004fa40 / 0x180078360), shared markup box 0x1800ed7d0,
    planes and clip functor 0x18006a000 (`markup-clip.ts`) (2026-12-16).
  - SplitPolysByMarkup's predicate calls IVPhysics2 (VPhysics2_Interface_001, navsystem 0x180138960) vf 0x190 =
    vphysics2 0x180073970 → 0x18029b6f0 → GJK 0x1802ec220 (hull distance of two float point sets, <= 0.125 → 0).
    WP4 takes it as `NavGenHullDistance` (`pipeline-types.ts`, `NavGenStageBodies.hullDistance`); WP5 ports it with
    the GJK code.
  - [D] stages 4 / 10 bind tuple re-verified (2026-12-16): thunk 0x180027cf0 calls 0x180074590(proc, out, inp, params,
    nav_gen_agent_radius_buffer (handle 0x180134b08), nav_gen_markup_split_tol_nonav (0x180134b48) twice, flag 1 / 0);
    the table's mapping was right. MergePolys' thunk 0x180027dc0 binds (angle_limit, planar_deviation_limit,
    se_limit_start, se_limit_end, weld_limit_start, weld_limit_end, num_steps), as the table has it.
  - [D] MergePolys parts (2026-12-16): 0x168-byte polys (capacity 0x40; 0x180055e30 / 0x180056020 through 0x18004de90,
    which caps the count at the target's +0x60: 5 for the 0x88 poly; `stages/merge-big-poly.ts`); the weld 0x180061730,
    move 0x180059f10, incidence 0x18005eb40 and degens 0x18005b3b0 are the 0x168-stride instantiations of 0x180062410 /
    0x18005a240 / 0x18005ee30 / 0x18005b5f0 (diffed: only the stride differs; weld-degens.ts serves both); edge list
    0x180056540 (static 0xfceb-bucket table keyed lo % 0xfceb, std::sort 0x180066b80 by (lo, hi), a third poly on an
    edge clears it, then std::sort 0x180067200 longest first; `stages/merge-edges.ts`); edge merge pass 0x18005a570
    (`stages/merge-pass.ts`; DAT_180129428 = 200.0, read only there); centroid 0x18004ef30, radius 0x18004cd50, plane
    fit 0x1800ee9a0 (via 0x1800eeec0), deviation 0x1800541a0 (`poly-fit.ts`); 0x18001f7c0's return value
    (`vectorNormalizeLen`).
  - [D] projected pass 0x180026740 (`projected-meshes.ts`): keeps the world triangles whose local bounds meet the volume
    box grown by 0.5, runs the hull passes 0x1800260e0 with the volume's point maps in proc +0x78 / +0x80 and every
    stage but the last, recomputes normals, clips to the box with 0x18006c7f0 (`box-clip.ts`: six inward planes,
    0x180051270 splits, centroid test with tolerance 0.5), sets +0x44 |= 8 and +0x64 = index. The CNavGenPoly +0x80
    connection list (0x4a8 bytes: 8-inline vector of 0x68-byte entries at +0x000, entry slots at +0x358, five per-edge
    index lists at +0x390 + e·0x38) is decoded in `pipeline-types.ts` with its writers; helpers 0x18004b820,
    0x18001ff70, 0x18004c780, 0x180050240, 0x18004db20, 0x18004e040, 0x180050400 (`poly-connections.ts`); edge overlap
    0x180053170 with 0x1800787d0 / 0x1800789c0 / 0x1800ed2d0 / 0x18004eba0 (`conn-overlap.ts`); splits 0x1800521d0 /
    0x180051cb0 / 0x1800507e0, 0x18004c650, 0x18004b990 + 0x18004ca90 (`poly-splits.ts`). WP5's GenerateConnections
    (0x18006ea50 / 0x18004dd20) builds on this layout. Valve's out-of-object writes (a connection on edge >= 5, a 7th
    corner in 0x1800507e0) throw instead (crash rule).
  - [D] MergePolys complete (2026-12-16, branch nav-wp4c): stage body 0x180073ba0 (`stages/merge-polys.ts`; oriented-mesh
    copy path, step loop weld 0x180061730 / degens 0x18005b3b0 / edge merge 0x18005a570 / weld / degens / vertex merge
    while either merge joined anything, limits stepped by (end - start) / num_steps); vertex pass 0x18005ca90
    (`stages/merge-vertex.ts`; control flow from the disassembly: the ebx (uVar27) loop over the two corner sets
    (v, A.prev, B.next) / (v, A.next, B.prev), the `and ebx, 0x80000001` parity picking local_444 / local_450 and the
    pair order, poly 1 from C / pair[0] / cut / B, poly 2 from B, both reversed when the walk runs backwards); callees
    0x18005e8f0, 0x18005dfa0, 0x18005e510 (`stages/merge-vertex-pick.ts`), 0x180081050, 0x180080c10, 0x180080750,
    0x18004fb30, 0x180050750 (`stages/merge-vertex-geom.ts`), incidence 0x18005eb40 = 0x18005ee30's 0x168 twin; split
    0x1800584f0 (bound 4, DAT_1800ff8a8 unread) = 0x180059240 on 0x168-byte polys. Verified against the dll itself:
    tools/re/navgen/nav_emu.py runs navsystem + tier0 in unicorn (merge_emu.py); 37 stage cases (every vertex-pass
    branch hit: keep / swap pair, collinear cut, new cut vertex, pick swap) and 18 split cases (triangulator fallback
    included) match bit for bit (`stages/merge-polys.test.ts`, vectors next to it). Two dll reads of unwritten memory
    (0x180081050 / 0x180080c10 with three equal points) need a poly RemoveDegens would have dropped: the port throws
    there. Valve marks the three polys through pointers taken before appending to the vector; a grow that moves the
    block would leave the marks in freed memory (heap-dependent): the port marks them, as an in-place grow does.
  - [D] non-z-up join 0x180072b50 (2026-12-16, branch nav-wp4d; `join-nonzup.ts`, the runner calls it directly): poly
    bounds 0x180076d40 (`poly-geom.ts` polySetBounds), 2D grid hash 0x180046720 / 0x180030560, insert 0x180046c80 +
    0x180046ec0, query 0x1800475e0 → 0x180046870 (0x1800306e0), get 0x180046a40, next 0x180046a80, done 0x180048960,
    free 0x180069670 (`grid-hash.ts`); open-edge test 0x18004fd70 (`poly-connections.ts`); bridge quads 0x1800574d0 with
    the swept box 0x180057940, the quad 0x180056b80 (records 0x18004f450 → 0x18006b7e0, quad 0x18004bbe0) and the
    two-way connect 0x18004dc50 (`join-bridge.ts`); markup-face edge test 0x180071e60 (0x18004fa40, 0x18004faf0,
    0x1800ee160) and the edge cut 0x1800722b0 with the segment split 0x1800510e0 (`join-cut.ts`); the float 2D tests
    0x1800ebf10, 0x1800ebff0, 0x1800eb8c0, 0x1800796b0, 0x180032b60, 0x1800794d0, 0x18006c4a0 (`seg-poly-2d.ts`).
    Checked bit for bit against the dll in unicorn (merge_emu.py fn "join", cases tools/re/navgen/join_cases.py: 12
    bridge and 16 cut scenes over connected floors, every path hit; `join-nonzup.test.ts`, vectors gzipped next to it;
    nav_emu.py packs / unpacks the 0x4a8-byte connection lists, vertex records and 0x50-byte markups). Valve walks poly
    i's edges through a pointer taken before the cuts append polys; poly i is neither moved nor resized by a cut and only
    edge e's entries decide edge e's test, so reading the poly afresh gives the same result.
  - [D] output 0x180022200 (2026-12-16, branch nav-wp4d; `output.ts`, `output-mesh.ts`, `output-table.ts`): the mesh
    is hammer's CNavMesh (vtable 0x181a0e4c0) in nav-wp1's reader shape (lib/navmesh NavLoadOutput); its vf 0x98 is
    vf19 0x181232d80: params 0x18122d340 → +0x138, vf7 clear 0x181238d10, record check 0x181242420, table build
    0x181243880 (vertices as floats, records, ref counts, extras: a copy of vd's records when one is not default,
    else default entries; flags bit 0 = that), movables 0x18124acb0 (+0x28 ids, +0x50 records: matrix at +0x04 and
    +0x34, flags bit 3), CreateArea vf3 0x181234140 per poly, area from poly 0x181245510 (outgoing lists from the
    poly's edge lists, entries with +0x60 = 0 to another area id; attributes 0x8000 / 0x20000 / 0x10000 / 0x40000 from
    +0x44 bits 3, 4 and +0x40 = 1 / 2; hull = +0x62), grid extents inline (0x1812315f0 + 0x181232c40's math), vf23
    0x181232980 (key = poly +0x04), vf12 0x181250740, hull records 0x181233380 (input markups with +0x4c = 0), the
    nav_analyze warning 0x181252e40; debug stages as 0x38-byte records (count < 5 only, +0x18 = poly +0x48,
    +0x30 = poly +0x04 != -1, +0x31 = poly +0x40). Hand-built scenes (`output.test.ts`) and, 2026-12-19, vf19 run in
    unicorn (`tools/re/navgen/nav_output_emu.py`: the factory's ctor 0x1812310e0 with the place loader 0x181242ba0
    returned and a resource system whose calls return 0, __chkstk returned; polys connected by navsystem's
    GenerateConnections): 40 cases in `output-mesh.vectors.json.gz` (areas with all eight lists, the poly table,
    grid, hull records, warnings) identical. The +0x48 hull record field is an int: 0x181233380 copies the markup's
    attribute index whole, vf11 0x18124f1f0 writes a dword 0xffff (the port had kept its low 16 bits). The port's
    CNavMesh has no +0x420 (the ctor's CNavHullVData manager, 0x181233630); vf19 does not read it.
    Stops (throw): a CNavGenPoly with more than 4 corners (0x181243880 copies count * 4 bytes into a 0x14-byte stack
    record: the fifth corner overwrites the count byte, a sixth runs past it). Input ladders (input +0x60 count /
    +0x68 0x28-byte entries, read by 0x18122d280: top, bottom, normal, width) are built by 0x181238f80 (see the ladder
    linker entry below). Unwritten bytes kept narrow: the movable record's flags keep bit 3 only (the rest is a
    stack dword 0x18124acb0 never writes); a grown vertex record's xyz (heap) are 0 in the extras.
  - [D] poly splits checked against the dll (2026-12-16, branch nav-wp4d): 0x1800521d0, 0x180051cb0 and 0x1800507e0
    (`poly-splits.ts`) in unicorn (merge_emu.py fns "corners" / "cornerEdge" / "twoEdges", cases
    tools/re/navgen/split_cases.py: 42 scenes, a convex 3..6-corner poly ringed by connected triangles, with and
    without the index list, splits, refusals and a twoEdges re-split; `poly-splits.test.ts`, vectors gzipped next to
    it). The index list the three take is a count followed by its ints in place (param_6[count + 1] = index, no grow).
  - [D] vf11 0x180009720 reachability (2026-12-16): the space build 0x18000b7c0 runs only for param_8 = 0 and Hammer's
    only call (0x180345c80) passes 1: no branch in the port. The flow map 0x1800169a0 sets DAT_1801290d0 = input hull
    count and runs its body only for hulls with +0x34 set (none in CS2, S6 below); the body (0x180011970, KV3
    "flow_map") is not ported and cannot be reached: the generator's hulls are CS2's fixed nav_hulls.vdata through the
    gameinfo NavHullsPreset "default" (nav-backend.ts `hullsFile`), and none sets +0x34; the port throws if one did [D].
  - Needs from WP1: input +0x128 is a bool (hammer 0x180b34550), not a list; input +0x190 (current hull byte) and
    the movable / oriented-volume fields pipeline-types.ts names are missing from NavGenInput.

S6 flow map settled (2026-12-16): CS2 gameinfo NavHullsPreset is "default"; nav_hulls_presets.vdata default =
["player"]; nav_hulls.vdata player sets no m_flowMapGenerationEnabled, so the CNavHullVData default (0, 0x18007d370)
holds and 0x1800169a0 emits nothing for CS2. Not planned: S5 space build (Hammer passes skip = 1), S6 flow map.

### 8.1 WP5 state (2026-12-16, round 2 of several)

The plan's `lib/physics` basis is withdrawn: `lib/physics` is a stand-in solver, so the queries are ported from
vphysics2.dll 20261124 (Ghidra `/vphysics2_20261124.dll`) into `lib/navgen/rn-query/` + `lib/navgen/hull-query.ts`.

**World calls the WP5 stages make** [D] (scan of all 111 S2i–S2o functions for indirect calls):

| caller (navsystem) | call | vphysics2 | what |
| --- | --- | --- | --- |
| 0x18004b370 hull box trace, 0x18004b580 step probe (ClipPolysToHullClearance via 0x18005c130) | world vf 0x558 | CVPhys2World 0x180065360 → CRnWorld::TraceShape 0x1801f5080 | shape cast: type 2 AABB → 0x1801f29e0; type 0 sphere → ray 0x1801f4ad0 (only for a zero-radius box with height == maxClimb) |
| 0x180072ef0 (AddJumps, per jump arc segment pair, both directions) | world vf 0x580 | 0x180065410 → 0x180202b00 | shape sweep between two transforms; type byte +0x28: 1 → 0x180202e70, 3 → 0x180201280, 4 → 0x180201b00, else fraction 1. navsystem passes type 4 with a hull made by IPhysics2 (DAT_180138960) vf 0x1e8 (0,0,maxClimb)–(0,0,h·0.5+maxClimb), radius r, per height class (normal / short / crawl, poly +0x40), freed by vf 0x220. vf 0x1e8 is 0x180071d70 → RnHullCreateCylinder 0x1801ad370 (a 16-sided cylinder hull, 32 points through V_cosf / V_sinf and quaternion 0x180089a30, then RnHullCreate 0x1801ac5c0; hull +0xa0 \|= 4 when the axis is vertical), not a capsule [D 2026-12-16]; vf 0x220 = 0x180072290 → 0x1801ad860 |

World vf 0x1c0 / 0x1c8 (body count / body) are 0x180064150 / 0x180064160 (CRnWorld +0x678 / +0x680, body +0x78);
vf 0x4b0 is 0x180065b80 → 0x1801ff7b0 (WP2's tri-soup reader).

**TraceShape box path, ported** [D] (`rn-query/`): dispatch 0x1801f5080 (box centre added to the start, half extents,
hit point = start + delta·fraction when < 1); 0x1801f29e0 (trees of the CBroadphase at world +0x110, count +0x268,
0x58 each, selected by the query's object set byte +0x2f against tree +0x50; stop at a zero hit; fraction remapped
by the clip); clip 0x1801c4370 (casts longer than tier0 `g_flConfigMaxCoord` 16384 clipped to ±2·M); tree walk
0x1801d64a0 (nodes 0x30: min/child1, max/child2, leaf shape +0x28; child1 first; cull by the swept box up to the best
fraction and a 3-axis line SAT on node bounds grown by the half extents; leaf: body motion type +0x54 against object
set bits 1/2/4, filter, body transform from quaternion +0x120 / COM +0xfc / local COM +0xc8 × +0x88, shape vf 0x40;
replace only when best > fraction > 0; a zero hit ends the walk and returns 0); query filter 0x1802facf0 with
0x1802facb0 (hierarchy) and 0x1802fac70 (world +0x790 disabled pairs). navsystem side (`hull-query.ts`): 0x18004b370
(box (-r,-r,maxClimb)–(r,r,height), degenerate → sphere; both ends lifted by the step) and 0x18004b580 (4 probes at
i/3f, box half width r/2 height 1, dropped from minss(h − r/2, maxClimb + 5), step = max (1 − f)·probe). The query
attributes navsystem builds (0x18004b3f7 / 0x18004b61e / 0x180072ef0): with 0xc3021, exclude 0x400000, as 0x80000,
object set 1 (static), group 4, flags (stack & 0xc9) | 0x49 (bit 7 is uninitialised stack; no reader tests it).
World +0x8ac bit 1 makes 0x1801f29e0 also record the cast for the physics debug overlay (0x1801c6ae0): no effect on
the result, not ported (no overlay in the browser).

Why the tree's shape does not change what navsystem reads: every WP5 caller reads only the fraction (0x18004b370 /
0x18004b580 result +0x34, 0x180072ef0 result +0x10); the walk replaces a hit only when strictly nearer and culls only
nodes that cannot hold a nearer hit, so the minimum is the same for any valid tree over the same leaf bounds. The
**leaf bounds** must still be Valve's (shape AABB plus the broadphase margin): not read yet.

**Collision pair table [D, 2026-12-16]** (`rn-query/collision-pairs.ts`, indices `rn-query/collision-registry.ts`).
The table is one process-wide object, 0x18045b320 (vtable 0x1803e2f98: 0x1802d76f0 set, 0x1802d7720 or,
0x1802d7750 and-not), flags at +8. Every rip reference to it and every caller of its setters was checked. The
static ctor 0x1802f95e0 zeroes it and runs 0x1802fa8e0(table, 0, 0x15), which sets the pairs of group 0 with groups
1, 3 and 4..32 (not 0, 2 or 33+; the earlier note "row and column except trigger" was wrong). CVPhysics2Interface
(vtable 0x1803fbf50) Init 0x18006d940 then runs 0x1802d79a0: 0x1802d7cd0 (pairs of a group with groups 4..24),
0x1802d7780 (copy a group's pairs) and direct stores. vf 0xc0 0x18006e1d0 resets and re-runs it, and vf 0xe0 / 0xe8
hand the object out. hammer.dll and navsystem.dll call only vf 0xd0 / 0xd8 (the name registry). client.dll
0x1803b4b20 calls vf 0xc0, then the game rules' vf 0x108 (C_CSGameRules 0x180767c20 sets five pairs; the
C_GameRules base 0x180ba5710 is empty), then sets pair (1, g) = 0 for g = 4..24. None of these client writes touch
group 4, the group navsystem queries as. So the nav queries read the same row whether or not the client ran (test).
Group and interaction-layer indices come from 0x180296fa0 (Default 4, ConditionallySolid 3, …). Hammer resolves the
names its shapes get through vf 0xd0 (0x180aaed69 for mesh materials, COLLISION_SUBDIV_UV.md §1.4). Filling a
shape's RnCollisionAttr from those names is WP2's builder.

**Round 3 (2026-12-16, branch nav-wp5b) [D]: narrow phases (shape vf 0x40), ported from the disassembly.**
- Mesh (`rn-query/mesh-cast.ts`, `mesh-cast-xform.ts`, `tri-sweep.ts`, `rn-mesh.ts`): 0x1802421c0 (identity test of
  xform [0]/[4]/[8] = 1, [9..11] = 0 and shape +0xd1; surface = material entry shape +0xe0 + mesh +0x98[tri]·0x30 when
  mesh +0x90 == +0x48 and the byte < shape +0xd8, else the shape's block +0x20), 0x180245a10 (identity walk: nodes
  grown by the extents, triangles by extents + 1/32, 3-axis line SAT, the first child first when its max lies ahead of
  the start on the split axis), 0x180244dc0 (walk in the mesh frame, triangles taken to the world by 0x180241820, world
  bounds following the best fraction, adjacency 0x180243110), sweeps 0x180244380 / 0x180243770 (20-axis SAT in 5×4
  lanes, rsqrtps + Newton on the edge×direction axes, 1/32 skin ×0.875 for the separation test, the first still-outside
  axis when the entry is < 0, the neighbour / face normal swap across edges, threshold 0.001), ray cast 0x18023fe00,
  start inside 0x180248a30 (identity) / 0x18024ac40 (transformed), 0x18016f710, 0x18008d4e0. CRnMesh layout
  (`RnMesh`): +0x00 / +0x0c box, +0x20 nodes (0x20 bytes: min, axis:2|count-or-offset:30, max, first triangle), +0x38
  vertices, +0x50 triangles, +0x68 adjacency (vertex across each edge), +0x98 material bytes, +0xb4 flags (bit 0
  closed, bit 1 no inside test).
- Hull / sphere / capsule (`hull-cast.ts`, `sphere-cast.ts`, `gjk-*.ts`, dispatch `shape-cast.ts`
  `rnShapeBoxCast`): 0x180250540 → 0x180251800, 0x18024bc00, 0x18024e6b0 through the GJK cast 0x1802e2b90 /
  0x1802e2c30 / 0x1802e2ce0 / 0x1802e7fc0 / 0x1802e8060 (casts longer than 512 split) / 0x1802eacc0 / 0x1802e7840 /
  0x1802e7120 / 0x1802e6ed0 (+ 0x1802e8750 / 0x1802e8cc0) / 0x1802e4cd0 / 0x1802e4900 / 0x1802e52c0 / 0x1802e4570 /
  0x1802e5ab0 / 0x1802e4200 / 0x1802e5c80 / 0x1802e2e80 / 0x1802e3460 / 0x1802e6780 / 0x1802eb5e0 / 0x1802e6e60,
  supports 0x1802ea210 / 0x1802eaa40 / 0x18006d110 / 0x18006d070, 0x180088f50, 0x18037cd90 / 0x18037d090, capsule
  sweep 0x18016caf0 with 0x18016b0e0 / 0x18016b2f0 / 0x18008d5b0.
- [D] Emulation check (round 4, 2026-12-16): `tools/re/rnquery/rn_emu.py` runs vphysics2.dll's own code in unicorn
  (rsqrtps / rsqrtss hooked to the AMD Zen 4 table of `lib/tier0/rsqrtps.ts`; an rcp raises). A capsule (0,0,±5),
  r 1, centred on the cast (-10,0,0)+(20,0,0) with a unit box: 0x18024e6b0 itself returns fraction 0.28458380699157715,
  point (-4.308323860168457, 0, 0), normal (-0.47885215, 0, -0.87789559): the dll ends on that simplex too (the
  geometric 0.4 is not what Hammer computes), bit-identical to the port. 123 seeded cases (`shape_cast_cases.py`:
  sphere / capsule / hull / mesh, identity and rotated transforms, casts > 512, max fraction < 1, starts inside,
  closed meshes with adjacency, scaled meshes, material tables) run through 0x18024bc00 / 0x18024e6b0 / 0x180250540 /
  0x1802421c0 match the port bit for bit (`rn-query/shape-cast.vectors.json`, `shape-cast-emu.test.ts`).

- [D] IVPhysics2 vf 0x190 hull distance (round 4, 2026-12-16; `rn-query/hull-distance.ts` `navGenHullDistance`, WP4's
  `NavGenHullDistance`): 0x180073970 (matrix3x4 rows -> column-major on its stack; a distance <= 0.125 (0x1803fdd14)
  returns 0) -> 0x18029b6f0 (point proxies: count +0, points +8, scale 1.0 +0x10, box byte 0 +0x14) -> 0x1802eca10
  (cache count +0x04 = 0, direction +0x20 = 0, 0x20 iterations) -> GJK distance 0x1802ec220 (support 0x1802eb9e0:
  only a strictly larger dot replaces the best, as comiss + jbe / cmovbe; start 0x1802ebd20; a failed solve or no
  progress restores the simplex copied before the last add) with the simplex 0x180315aa0 / 0x180315ab0 (a pair the
  last solve started from is refused; indices kept as bytes) / 0x180318460 / 0x180316df0 / 0x1803174c0 / 0x180315fa0 /
  0x180315bb0 / 0x180316670 / 0x180316930 / 0x180316270 / 0x180316b70 (`gjk-dist-simplex.ts`, `gjk-dist-solve.ts`).
  163 emulated cases (`tools/re/rnquery/hull_distance_emu.py`: 1..40 and 300 points, rotated transforms, separated /
  touching / overlapping / flat / repeated sets) match bit for bit, the vf 0x190 result and 0x1802ec220's distance,
  witness points and cache metric / count (`hull-distance.test.ts`).

- [D] TraceShape type 0 (round 4, 2026-12-16; `rn-query/trace-shape.ts` `rnCastRay`, `tree-ray.ts`, `ray-cast.ts`,
  `hull-ray.ts`): 0x1801f5296 casts a ray from start + the sphere's centre (the radius is not read) through
  0x1801f4ad0 (laid out as 0x1801f29e0: object set mask, clip 0x1801c4370, the broadphase's trees, stop at a zero
  hit, fraction mapped back) and the ray walk 0x1801d8580 (no extents; leaves get R^T (start - origin) and R^T delta)
  into the shapes' vf 0x10: sphere 0x18024bdc0 (0x18016b0e0), capsule 0x18024e9b0 (0x18016caf0), hull 0x1802505c0 ->
  0x180251dc0 (face planes at CRnHull +0x88 / +0x90 clipped by 0x1802544a0 with a 1/32 skin; a start inside every
  plane hits at 0 facing back along the ray), mesh 0x180242360 -> 0x1802406c0 (0x18023fe00's walk and normal with a
  front-face-only triangle test, then the closed-mesh test 0x18024ac40); 0x1801c7c70 takes the hit to the world
  (point R p + t, normal R n, plane distance). The body transform's origin groups as cross + (c + w t) in both walks
  (0x1801d69c7 / 0x1801d69f4, 0x1801d8a30 / 0x1801d8a73): `rnBodyTransform` had (cross + c) + w t, fixed. 96 more
  emulated vf 0x10 cases join `shape-cast.vectors.json`, and 80 seeded worlds (`tools/re/rnquery/trace_shape_emu.py`:
  1-6 shapes of every class on rotated bodies, keyframed bodies the object set leaves out, an unselected second
  tree, casts clipped to the world; types 0 and 2) run through 0x1801f5080 itself match bit for bit: fraction,
  point, normal, plane distance, body, user, surface, feature, start-solid (`trace-shape-emu.test.ts`; the collision
  filter 0x1802facf0 is hooked to pass there, it has its own tests).

**Not done yet (round 4 onwards), in order:** items 3–5 below (items 1 and 2 are done).

**Plan of round 2 (kept for its notes):**
1. Narrow phases, shape vf 0x40 (box) per class: mesh 0x1802421c0 → 0x180245a10 (identity transform; mesh BVH nodes
   0x20: min / axis+count +0xc (top 2 bits 3 = leaf), max / first triangle +0x1c; triangles +0x50, vertices +0x38,
   adjacency +0x60/+0x68, skin 0.03125) or 0x180244dc0 (transformed), triangle sweeps 0x180244380 (13-axis SAT, 4
   lanes per step) / 0x180243770 (with adjacency), start-inside 0x180248a30; hull 0x180250540 → 0x180251800; sphere
   0x18024bc00 and capsule 0x18024e6b0 → GJK cast 0x1802e2ce0 / 0x1802e7fc0 (0x1802e2b90–0x1802ec220). Closure of
   all query code ≈ 126 functions / 132 KB (direct calls from 0x1801f5080, 0x180202b00 and the shape slots).
   0x180244380 normalises its SAT axes with `rsqrtps` + one Newton step: decided 2026-12-16 to use the AMD Zen 4
   table (`lib/tier0/rsqrtps.ts`, a copy of the particle port's; the Newton step goes on top as the dll does it).
2. Sphere cast 0x1801f4ad0 + ray walk 0x1801d8580 (shape vf 0x10) for the degenerate-box case.
3. The vf 0x580 sweep 0x180202b00 (type 4 → 0x180201b00) and IPhysics2 vf 0x1e8 capsule creation (AddJumps).
   [D 2026-12-16, nav-wp5d] The sweep motions and the time of impact, bit-exact against the dll in unicorn
   (`tools/re/rnquery/sweep_emu.py motion|toi`, rn_emu with a dpps hook that sums as the hardware does, (p0+p1)+(p2+p3)):
   `rn-query/sweep-motion.ts` — 0x1801e85a0 (sweep from two matrices), 0x1801b5620, 0x1801b5840 (transform at t),
   0x180128ff0 (point-set bounds); `toi.ts` — 0x1802dddd0 (target max(1/32, rA+rB-3/32), tolerance 1/128, GJK
   0x1802ec220 with 32 iterations, root finder of 64 steps alternating bisection / secant to 0.00078125);
   `toi-sep.ts` — 0x1802d85c0 with 0x180321560 (closest points of segments) and 0x1802daf90; `toi-eval.ts` —
   0x1802dbcf0, 0x1802db190, 0x1802dccb0; `toi-math.ts` — 0x1802dcf10, support 0x18012e6a0. 2000 vectors reach every
   set-up type (1–4, counts 1–3), the axis flip and 0x1802dccb0.
   [D 2026-12-18] The world walk and the cylinder hull are ported too (§8.1 WP5 entries for stage 28).
4. Leaf bounds (shape AABB + broadphase margin) and the CRnMesh / CRnHull data the narrow phases read: which part is
   WP2's world builder and which is vphysics2's shape creation is to be settled with WP2.
5. The stages 23–31 + IslandRemoval themselves (all 111 functions decompiled, none ported). They work on CNavGenPoly
   (0x88 bytes: +0x00 vertex count, +0x10..+0x28 doubles, +0x40 height class byte, +0x48 normal (3 doubles), +0x68
   vertex indices (int, inline), +0x80 owned connection list (dtor 0x18001ff70); vertices are 3 doubles, stride
   0x18, vertex data +0x08): WP4's `poly-set.ts` must expose this layout first.
   [D 2026-12-16, nav-wp5e] Ported and checked bit for bit against the dll in unicorn (`tools/re/navgen/stageb_emu.py`
   with a fake thread pool: g_pThreadPool vf 0x80 AddJob is a no-op, vf 0x68 runs the job's Execute 0x18006d230 in
   place; `conn_cases.py <out> <n> <seed> [then]` builds the scenes, every follow-up stage runs after 0x18006ea50):
   - 24 GenerateConnections 0x18006ea50 (`stages/connections.ts`, `connection-tests.ts`): radial bounds 0x180077130,
     std::sort 0x180067920, pair scan 0x18006f350, pair test 0x18006a6c0 with 0x18006d260 / 0x18006d550 /
     0x18006d750 / 0x1800369e0 / 0x180077760, records 0x18006aec0. The 12-chunk job split is not kept (browser-only): the chunks
     write disjoint pairs and the records are merged in chunk order, so one serial loop gives the same lists.
   - 25 SplitBottleneckPolys 0x180075cc0, 26 0x180076960 → 0x18005be20 (corner pick 0x180056260 with std::sort
     0x180068680, directional split 0x180051990), 27 0x180075f20 → 0x18005b840 (std::sort 0x1800668b0, split
     0x1800507b0 → 0x1800525d0, `stages/edge-point-split.ts`) in `stages/connection-splits.ts`. 0x180075cc0 tests only
     corner k = 1 of its loop (the loop exits after one pass), as ported.
   - 29 RemoveSmallAreasOnEdge 0x180075900 + mark-and-compact 0x18006cb10 (`stages/small-areas.ts`).
   Vectors: connections 100, bottleneck 100, multi 200 (all split paths, one corner split), boundary 100, small 100.
   - [D 2026-12-16, nav-wp5f] NavGenParams +0x58: every writer stores 0 or copies (navgen-types.ts lists them); two
     readers, 0x180075900 and 0x180070780. Poly-connection entry +0x61: written 0 by 0x18006cb10, read by nothing.
   - [D 2026-12-16] 31 IslandRemoval 0x180070780 (`stages/island-removal.ts`, `stages/island-seeds.ts`): poly finder
     0x18006e460, box test 0x180078490 (IVPhysics2 vf 0x190), flood 0x18006e5f0, seeds in order nav links (input
     +0xc0, Warning when no poly is near), WALKABLESEED markups (z ± 40, 0x180078360), walkable seeds (±40,
     DAT_180129420), ladder links (DevMsg when +0x88 is short); allHulls pass with 0x18006d260 (tol 0) and navsystem's
     own GJK distance <= 4; compaction with connection and ladder link renumbering. navsystem's GJK 0x1800a3060 →
     0x1800f09d0 / 0x1800eff20 (solves 0x1800f14b0 / 0x1800f1b80, triangle barycentrics 0x1800ef850 sums in its own
     order, tetrahedron 0x1800ef460 = vphysics2's) in `nav-gjk.ts` / `nav-gjk-solve.ts`, bit-exact against the dll in
     unicorn (`tools/re/navgen/navdist_emu.py`, 400 cases, triangle and tetrahedron paths). DAT_180139ed0 is the
     identity CTransform (initializers 0x180004240 / 0x180004200, leaf code without .pdata).
     [D 2026-12-19] IslandRemoval 0x180070780 against the dll in unicorn (`tools/re/navgen/island_emu.py`, 80 cases
     in `stages/island-removal.vectors.json.gz`: out polys, links, log kinds; IVPhysics2 vf 0x190 of DAT_180138960
     stubbed as the f32 AABB gap of the transformed set, the same stub in the test). +0x88 is never shorter than the
     input's ladder count: LadderConnect always runs before stage 31 (`world && nav_gen_true`, the world always exists)
     and sizes it to that count. The oriented tile merge 0x1800926f0 likewise (`tools/re/navgen/oriented_merge_emu.py`,
     60 cases in `recast/oriented-merge.vectors.json`).
   - [D 2026-12-16, 2026-12-18] The `NavGenStagesB` adapter `stages/stages-b.ts`
     (`navGenStagesB(hullDistance, log, hullTrace, rayCast, jumps)`) binds every stage 23–31 to its port; none throws.
     The world calls come in as functions: `hullTrace` (hull-query.ts `navTraceHullBox`, vf 0x558), `rayCast`
     (rn-query `rnCastRay`, vf 0x4f8), `jumps` (jump-calls.ts `NAV_JUMP_CALLS`: the cylinder and the vf 0x580 sweep).
   - [D 2026-12-18, branch claude/nav-stages-23-28-30-237c90] 23 ClipPolysToHullClearance 0x18006c6b0
     (`stages/hull-clearance.ts`, `hull-clearance-probe.ts`, `hull-clearance-mid.ts`): passes 0x1800544e0, per poly
     0x180054ae0, probes 0x18004f120 / 0x180052f40 / 0x18004f280 / 0x180052b10 / 0x18004ea70, section length
     0x180053e40, midpoint 0x18005c130; 80 cases bit-exact against the dll in unicorn (`tools/re/navgen/
     clearance_emu.py`, the trace 0x18004b370 stubbed alike on both sides).
   - [D 2026-12-18] 30 LadderConnect 0x1800732d0 (`stages/ladder-connect.ts`): finder 0x18006e170 (step 25/6, 7 rows,
     3 steps of 16 along the direction, world ray vf 0x4f8 with the query 0x3021 / object set 1 / group 4 / flags
     0x49), nearest poly 0x18006de40 (fan distance 0x18004cc30, DevMsg "ERROR: Unable to compute distance …"), the
     prune of bottoms more than 71 below and the "Unconnected ladder top / bottom" DevMsgs; 80 cases bit-exact
     (`tools/re/navgen/ladder_emu.py`, the ray stubbed alike, its query bytes checked). The sideways directions are
     (−ny, −nx, −0) and (ny, nx, 0) as the code builds them.
   - [D 2026-12-18] 28 AddJumps 0x18006b160 (`stages/add-jumps.ts`, `add-jumps-find.ts`): open edges 0x18006fcf0 with
     edge length 0x18004e9e0, grid lookup 0x18006cf00, candidates 0x18006bfc0 (overlap 0x180053170 with
     nav_gen_jump_connection_min_overlap_ratio · radius, the climb / drop / horizontal limits, the height class rule),
     jump sweep 0x180072ef0 (points 0x18004d540, arc 0x180077e40, each segment swept there and back), std::sort
     0x180068080 by 0x180073a20, connect 0x18004dd20 with the reverse entry; 120 cases bit-exact
     (`tools/re/navgen/addjumps_emu.py` on polys connected by the dll's own GenerateConnections; IPhysics2 vf 0x1e8 and
     world vf 0x580 stubbed alike on both sides, the transforms, shape, query and last argument checked).
   - [D 2026-12-18] IPhysics2 vf 0x1e8 → RnHullCreateCylinder 0x1801ad370 (`lib/rnbuild/rn-hull-cylinder.ts`:
     rotation 0x180089a30 from +z, 16 steps of π/8 through tier0's sinf / cosf, RnHullCreate, flags |= 4 for a
     vertical axis); 49 cases bit-exact (`tools/re/rnbuild/cylinder_cases.py`).
   - [D 2026-12-18] The vf 0x580 world walk (`rn-query/sweep-world.ts`, `sweep-mesh.ts`): 0x180202b00 type 4 →
     0x180201b00 (bounds of the points under both transforms joined by minss / maxss, sweep 0x1801e85a0 with a zero
     centre, proxy radius 0.0625), 0x1802023d0 (object set = query +0x2f & 7), broadphase 0x1801dea00 (plain AABB
     overlap, child1 next, child2 pushed), leaf 0x1801ecb30 (object set, filter 0x1802facf0, the body's sweep from its
     transform to itself around comScale · localCenterOfMass), class dispatch 0x1801e23b0 (sphere 0x18012e650 /
     capsule 0x18012e600: maxss(r, 0.0625); hull 0x18012e550: a box proxy when flags & 3 == 3, radius 0.0625; mesh
     0x1801ee7b0: the swept bounds taken into the body frame and grown by 0.0625, BVH query 0x18024a4a0 with the SAT
     0x18024b230, each triangle a 3-point proxy), the time of impact 0x1802dddd0 recorded by 0x1801ebc00 (t < 1 and
     nearer; with the last argument set an overlap ends a mesh's triangle loop). 120 seeded worlds bit-exact
     (`tools/re/rnquery/sweep_world_emu.py`: every shape class hit, box hulls, rotated bodies, turning sweeps, object
     sets, the overlap flag; the collision filter hooked to pass, as trace_shape_emu.py does). Shape class 4 (a
     compound's child BVH, 0x1801ebf70 / 0x1801eda00 / 0x1801ed850) has no RnShapeGeometry kind: the browser world never
     holds one. The debug overlay part of 0x1802023d0 (world +0x8ac bit 1) only draws and is not ported.
   - [D 2026-12-18] Leaf bounds + broadphase margin: `rn-query/rn-broadphase.ts` / `rn-shape-aabb.ts` (tree build,
     shape bounds through the body matrix, static tree 0), bit-exact in unicorn (`tools/re/rnquery/broadphase_emu.py`).
   - [D 2026-12-19] The output ladder linker (`lib/navgen/output-ladders.ts`): vf19 makes one CNavLadder (0x181241760)
     per input ladder and runs 0x181238f80(mesh, ladder, top, bottom, width, normal, 0, processor +0x88 entry i):
     nothing without the +0x50 tracer; the facing from the normal (|x| <= |y|: y > 0 → 2 else 0; else x > 0 → 1 else
     3) through 0x181241fa0 (axis normal, a trace from (top + bottom)/2 + 5n back 32: a hit on contents bit 8 takes the
     hit normal); the unit axis (outside 1e-17..1e17 the double normalise 0x180bfcdf0); the bottom and the top walked
     towards each other in 10-unit steps until the 32-unit probe along the normal is clear and not start-solid; length
     [6]; the facing again; the area pointers zeroed; 0x1812417a0 (link order bottom 4/5/6, top 3/0/1/2; per area
     0x181245120: out of both of its ladder lists 0x181246790 (+0x68 += 1), lists made by 0x181245220 (+0x48 | 0x100),
     appended to list 0 (bottom) or 1 (top)), then the top raised to the highest closest point (0x18123ad90 over the
     fan, 0x180c387a0) of the top areas above bottom + 5 (param 0: no cap). 0x180c387a0 / 0x18123ad90 bit-exact against
     hammer.dll in unicorn (300 cases, `tools/re/navgen/ladder_top_emu.py`); the build order by a scripted-tracer test.
     The tracer is navsystem 0x180079160 (sphere radius f(0.1)) → 0x180079230 (query: interacts-with 0x3021, group
     4, object set 1, flags 0x49, layers 0xffff) → 0x1800785c0 (the last record below FLT_MAX; contents = the shape's
     interacts-as | 1) → vphysics2 0x1801f4e40 → 0x1801f5360 (`rn-query/tree-sphere.ts`): tree walk 0x1801da640
     (static bodies keep the nearest record, the others append), shape vf 0x20 (`sphere-shape-cast.ts`: sphere
     0x18024c210, capsule 0x18024f080, hull 0x180250b20 → GJK 0x180253ac0, mesh 0x180242750 → walk 0x180247c30 →
     triangle sweep 0x1803157c0 / 0x180315820 and its vertex / edge / face stages, `tri-sphere-*.ts`); 283 casts
     bit-exact (`tools/re/rnquery/sphere_cast_emu.py`, the identity DAT_18055e8c0 set by its initialiser 0x1800010b0).
   - [D 2026-12-18] The world the stages query (`lib/navgen/input/rn-world.ts`, `features/nav-tool/gather/
     physics-objects.ts`, `mesh-physics.ts`, `collision-record.ts`): per object 0x180ab7110 (M = path · vf 0xa0,
     0x180bfb080 column scales, scale = maxss over |s|, 0x180c01f50 on the normalised matrix, body vf 0x1b8 → pose
     setter 0x1801bcf70 with its 1.4210855e-14 thresholds, vf 0x1b0 read back with scale 1; 200 cases bit-exact,
     `tools/re/rnquery/body_pose_emu.py`); parts 0x180aaf7c0 (skip group 1 / no vertices / ≤ 2 indices; vf 0x6c0
     simplification; type 2 RnHullCreate(count, pts, null); type 3 0x180c3f820 union-find groups (rank, path halving,
     numbered in vertex order) and 0x1812651f0 counting sort + one hull per group with {5, 0, 256, 256, 256, 0, 0, 1,
     1, 0} = RN_HULL_DEFAULTS; type 4 RnMeshCreate); soups 0x180ab2510 (faces with flags & 7 clear, welded, node scale,
     one record per material slot 0x180aaea80, equal records merged 0x180ab0050); records 0x180ab3ce0 (table
     0x1821e1300, mapbuilder.collisionproperties, "water" removed) / 0x180aaec40 / 0x180ab6820. The layer registry
     (`rn-query/name-registry.ts`): 0x180299370 tokenises on " \t\n\r,;|" and 0x180299500 registers an unknown name
     at the lowest free bit, so the world build registers navclip and the soup query's navclip lookup (registry vf 0 →
     vf 0x28) then finds it. Main world excluded set = every movable entry's nodes (0x180b36270's hash set over
     +0x70 / +0x78); movable worlds FUN_180b3b6a0(nodes, 0x10) (0x180b3671c). The pair table is client.dll's vf 0xc0
     state without game rules. Which of the three tables a -tools process holds does not matter to the generator: its
     queries read rows 3 and 4 only, and those are the same in all three (`rn-query/collision-pairs.ts` header) [D].

### 8.2 WP7 Rubikon builders (2026-12-17, branches claude/rn-shape-builders-1f6148, claude/rn-simplify-gjk-61cb8b) [D]

vphysics2.dll 20261124's shape builders, ported 1:1 into `web/src/lib/rnbuild/` and checked bit for bit against the dll
run in unicorn (`tools/re/rnbuild/rb_emu.py`: vphysics2 + relocated tier0, fake allocator, images and heap restored
after the static initializers on every reset). Case scripts: `qh_cases.py` (builder), `hull_cases.py` (build entry),
`rnhull_cases.py` (RnHullCreate), `mesh_cases.py` (RnMeshCreate), `qem_cases.py` / `plane_cases.py` / `ivr_cases.py` /
`ifr_cases.py` (the three simplify algorithms), `tri_gjk_cases.py` (the closed-mesh GJK). tier0's V_logf, V_tanf,
V_powf, V_sinf and V_cosf run natively (ctypes) so the FMA3 paths match; Warning() lines are captured.

**RnHullCreate 0x1801ac5c0** (`rn-hull-create.ts`; 30 clouds, every CRnHull field equal):

- 8..36 points: bounds 0x1801303b0 (`if (p <= min)` / `if (max <= p)`), half extents and centre ((max ∓ min)·0.5);
  every point within 1/32 of a corner on all three axes adds bit `movmskps(p − centre) & 7`; mask 0xff →
  RnHullCreateBox 0x1801ac890 (fixed topology from .rdata 0x18045ae50 edges, 0x18045aeb0 faces, 0x18045aeb8
  vertex edges; volume ((hx·8)·hy)·hz, inertia diagonal (·volume/3), flags +0xa0 |= 3, ortho areas 1).
- Otherwise the caller's 0x20 bytes of parameters or the defaults (5.0, 0.0, 256, 256, 256, 0, 0, bytes 1, 1, 0),
  then always +0x20 = 0, +0x24 = 1.0, +0x28 = 0.01, +0x2c = 0 (`RnHullParams`, `qh-hull.ts`).
- **Build entry 0x1803843f0** (`qh-hull.ts`, 26 clouds): minps / maxps bounds, c = (min·s + s·max)·0.5,
  V_frexpf(maxss of |s·max − c|) → scale 2^max(e − 6, 0); points (s·p − c)·(1/scale). **Correction of the earlier
  note:** +0x04 is divided by the scale unless byte +0x1d (relative weld) is set, +0x20 always; +0x00 is never
  scaled. construct 0x1803c5650(n, q, maxss(1.1920929e-5, +0x04), byte +0x1d); validate 0x1803c6300; on failure the
  extrusion fallback 0x180384ab0 (returns at once unless +0x20 > 0, which RnHullCreate never passes), else error =
  builder +0x168 + 5. Simplify driver 0x180385370: (+0x14 + 1) passes, each stops when faces ≤ +0x08, half-edges ≤
  +0x0c, vertices ≤ +0x10 and 0x180390040 finds no edge whose faces bend less than +0x00 degrees (tier0 V_tanf,
  `crtTanf`) and none shorter than +0x04. With +0x1c: cleanup 0x1803c3710(1e-4, 0.01), then more than 256
  faces / half-edges / vertices is error 2. Checks 0x180385100 (+0x2c spread, error 3; +0x28 centroid depth, error
  4), scale 0x1803c7020, translate 0x1803c70c0(c).
- **Quickhull** 0x1803c5650 and callees (`qh-*.ts`, 14 clouds incl. weld, flat, degenerate): the builder's lists in
  the dll's order. Half-edges keep their pool slot: the edge pool (+0x128, LIFO free list head +0x130, built 0, 1, 2 …
  by 0x1803c3d40) is followed exactly (pops in newFace 0x1803c6010; frees in connectFaces 0x1803c4e30, fixTopology
  0x1803c69a0, resolveFaces 0x1803c6b60), because the cleanup 0x1803c3710 visits each edge pair from its lower
  address. The slots are compared against the dll in every case.
- **Writer 0x1801a7310** (`hull-writer.ts`): null past 256 vertices / faces / half-edges; half-edges face by face from
  face.edge, then each even slot's twin swapped into the next slot; byte tables (next, twin, origin, face), vertex
  edges (last edge wins), face edges, planes (n, d); point = vertex mean, radius, bounds; mass 0x180292700 (fans about
  the point, inertia constant 0.008333334), areas 0x18012ffd0 (positive half-space projections), inner radius
  0x1801302f0.
- **Simplify algorithms** (`hull-simplify.ts` drives them; each returns a new builder or null):
  - method 0 0x180396180 (`plane-hull.ts` `qemPlaneSimplify`): the quadric pass 0x1803b7d40 (`qem-hull-*.ts`,
    context 0x1803b55e0, quadrics + heap 0x1803b65a0, cost 0x1803b87d0 with Cholesky 0x180379b70 / e50 / ea0,
    collapse 0x1803b5da0 / 0x1803b7a80, flip test 0x1803b76a0), then the hull from planes 0x180396330
    (CDualHullAgglomerator 0x180387a50, dual mesh 0x180390240, merge loop 0x180380050, lazy rows 0x18038f2a0, cost
    0x18038c500, selection 0x18038c8e0 / 0x1803937c0, dual construct 0x1803c51f0); tier0 logf 0x1802e37c0 (FMA3).
  - method 1 0x1803a3280 (`ivr-*.ts`, Incremental Vertex Reduction): build 0x1803972b0 / 0x1803974f0, passes
    0x18039eef0, heap 0x18039ac80 / 0x18039e530 / 0x18039e830, metric 0x1803a1730 (fan 0x1803a4df0, hinge
    0x18039a1d0), removal 0x18039ea60 with the dll's own RemoveVertex 0x1803a01b0 / ReplaceFaceEdges 0x1803a0800,
    output 0x18039b010; tier0 V_asinf 0x1802df7c4 / V_atan2f 0x1802e02b4 (native-checked on 4.4M / 2M inputs).
  - method 2 0x1803b39f0 (`ifr-*.ts`, Incremental Face Reduction): context 0x1803a5750, build 0x1803a59e0, face add
    0x1803afbe0 (area moments 0x1803a6030, merge 0x1803a6860, double normalise 0x18008d4e0), candidate plane
    0x1803a9490 with the range 0x1803ac8d0, heap 0x1803a9330 / 0x1803af990 / 0x1803af680 / 0x1803b05d0 / 0x1803b1170
    / 0x1803aca60, loop 0x1803b35b0 (V_sinf of the angle), merge 0x1803b3bb0 through the shared RemoveEdge, output
    0x1803b4ab0 (planes about the centroid → dual construct).
  - the extrusion fallback 0x180384ab0 (each point + 3 offsets by +0x20, construct with maxss(1.1920929e-5, +0x04),
    "ExtrudeReplaceHull failed to build new convex hull with extrusion %f") and the driver's "Simplify algorithm
    '%s' could not simplify hull" (names from the .rdata table, "(null)" past 2) are returned as `warnings`.
  Checked: 27 clouds per algorithm (bit-exact builders, slot orders included), 114 build-entry runs (every cloud under
  the three methods, cylinders of 96 / 128 sides, spheres of 400 / 1,200 points with limits and two passes, flat /
  line / point extrusion, the failure warnings) and 90 RnHullCreate runs (default, method 1, method 2).

**RnMeshCreate 0x1801ad8a0** (`mesh-create.ts`, `mesh-bvh.ts`, `mesh-adjacency.ts`, `mesh-flags.ts`; 18 meshes
incl. a 3,200-triangle terrain, weld, unused vertices, degenerate and non-manifold input, materials; bounds, nodes,
vertices, triangles, adjacency, materials, areas equal):

- Weld through meshutils 0x180383b00 → 0x180383300 (the CVertexKDTree cluster already ported for hammer,
  `lib/meshutils/weld-positions.ts` `cluster`), tolerance 1/32 by default; records for triangles whose cross product
  passes 1e-10, boxes padded by ±1/32; unused vertices compacted; binned SAH BVH 0x1801a4070 (32 bins, scale
  31.999996, min half extent 1/32, Lomuto partition, leaf < 5, no split and < 9 → leaf, else the half split
  0x1801a93e0); nodes in 0x1801a3a70's layout; triangles rotated so the longest edge is V1V2; leaf order 0x1801a8960;
  adjacency 0x180165750 (−1 border, −2 non-manifold); areas 0x180166ff0.
- Closed / inside-out flags 0x1801673a0: with > 3 triangles and no border or non-manifold edge, the self test
  0x180164000 / 0x180165350 (pairs sharing no vertex with overlapping boxes, distance < FLT_EPSILON → +0xb8 bit 0),
  else +0xb4 bit 0 and, with a negative signed volume about the bounds' centre (0x18008d0b0), bit 1.
- The pair distance 0x180129800 runs its own GJK copy 0x18037a1c0 (`tri-gjk.ts`; 32 iterations, solves 0x18037b750 /
  0x18037be20, barycentrics 0x180379ef0, direction 0x18037acc0, metric 0x18037b210, support 0x18037af20, start
  0x18037b4a0) on point proxies 0x180129c50 with identity transforms, ported from the disassembly (its helpers return
  packed vectors the decompile truncates). The closed / inside-out / touching flags match the dll on all meshes.
- **SimplifyMesh 0x180386200** (`mesh-decimate*.ts`), run when option +0x08 > 0 and +0x0c ≠ 0 on the welded mesh
  (0x180383160 clears the target first; under 4 vertices, 6 indices or a threshold ≤ 0 it copies, 0x180382b40):
  meshutils' double-precision edge-collapse decimator. Init 0x1803bf6a0: positions widened, per triangle a unit
  normal and an area-weighted plane quadric on each corner, edges in first-use order (pushed to both ends), then
  every open edge (one triangle, or two with normals dot < −0.99999, 0x1803c3370) adds a perpendicular plane weighted
  1000 · length² (area += length²), and every edge is costed into a min-heap. Cost 0x1803be130: invalid (DBL_MAX,
  target 0) for an edge with no or > 2 triangles, two open ends on an inner edge, a flipped neighbour edge
  (0x1803c28a0), or more than two common neighbours (0x1803c2990 marks); else the 3×3 solve by cofactors (det ≤
  2.2250738585072014e-305 → the cheaper end), or with an open end the ends that may move (0x1803c2600: open edges
  collinear, dot ≥ 0.99999); cost / summed weight; 0x1803c1e50 per remaining triangle of each end: invalid when the
  moved normal is shorter than 5e-5 or turns ≥ 60°, + (new − old shape ratio 0x1803c2f20) · 0.05 · t when it gets
  thinner; + (valence − 6) · 0.05 · t past 6. Driver 0x1803c1dd0: up to +0x0c collapses (negative: vertex count − 4)
  while the cheapest costs ≤ t. Collapse 0x1803bd920: re-cost list of both ends' 2-rings (0x1803c2240), v1 takes the
  target, quadric and weight, the edge's triangles die (swap-with-last removals), edges / triangles move
  (0x1803c2b00 / 0x1803c2d10), std::sort 0x1803bd000 (`lib/tier0/msvc-sort.ts`) then duplicate edges merge, heap
  slots re-sift. Output 0x1803be970: used vertices and live triangles in order, positions narrowed to float.
  Checked in `mesh_cases.py`: 65 runs with options (thresholds 0.5 / 50 / 1e6 / 0 / −3, targets −1 / 25 / 300 / 0,
  weld off, a 1,472-triangle sphere, a degree-48 fan, a hub, open tubes, degenerate and non-manifold input) besides the
  18 plain meshes; the decimator state (positions, quadrics, heap slots) matched step by step on bicone / sphere /
  tube. Two products in the init's face quadric associate differently from the decompile (w · (nz · nx), w · (nx ·
  −d)), and the TINY tests / end choice follow the comisd / minsd NaN behaviour, all from the disassembly.

## 9. Open items (audited 2026-12-21: none left)

1. ~~Stage bodies (Appendix A)~~: every stage S0–S4 ported (§5, table and Appendix A).
2. ~~vphysics2 semantics for 0x180048b20, ClipPolysToHullClearance, AddJumps~~ [D §8.1]. The leaf bounds are ported
   too: CRnBody::AddShape 0x1801b9650 with the hull / mesh vf 0x80 bounds grown by 1/16 (`rn-query/rn-shape-aabb.ts`)
   and the tree build (`rn-broadphase.ts`), checked against vphysics2 in tools/re/rnquery/broadphase_emu.py.
3. ~~0x180b3b830 flags 0x16~~ [D]: the bits FUN_180b3de10 tests (`gather/world-filter.ts`: 0x10 GenerateNav /
   AlwaysSolidIgnoreNav, 2 the GD class test, 4 solidity); 0x16 = 2 | 4 | 0x10.
4. ~~Ladder target and the nav space / oriented / nav link input layouts~~ [D]: §3 table (+0x60 / +0x68, +0xa8, +0xc0,
   +0xd8..+0x120, +0x128), ported in `gather/gather-ladders.ts`, `gather-oriented.ts`, `gather-links-ladders.ts`,
   `gather-nav-space.ts`.
5. ~~params +0x38 string, +0x58 / +0x59; hull +0x34 / +0x38 offsets~~ [D 2026-12-16, §6.1].
6. ~~BuildUI 0x180292be0 layout of the settings group~~ [D 2026-12-16, §6.1]; debug capture formats (WP4).
7. ~~CNavMesh area / connection layout produced by 0x180022200 vs the .nav reader the browser already has~~ [D
   2026-12-16: 0x180022200 calls hammer's CNavMesh vf19 0x181232d80, which fills the same CNavMesh the .nav reader
   fills; `output.ts` writes nav-wp1's NavLoadOutput]
8. Smart props in the nav world [D, ported 2026-12-21]: CMapSmartProp vf223 0x1809bd410 → 0x1809e3270 per instance
   path (`gather/physics-objects.ts`, `gather/smart-prop-parts.ts`: part world transforms 0x1813aace0, entity class
   0x1813ab150, the rigid / deformable deformer); SMART_PROPS_HAMMER.md §6.
9. A comparison against a .nav that real Hammer wrote for the same map is a check, not an open item: it needs the user
   to run Hammer (§7).

## Appendix A. navsystem function inventory by stage

Reachability from vf11 0x180009720 through calls and vtables in referenced data, each function owned by the first
stage that reaches it (stage roots in the order S2*, S3, S4, S5, S6, S1, S0); functions with more than 8 callers
are "shared utilities". Format `offset:size`, offset from 0x180000000. 74 small functions (8,164 B) below
0x1800c0000 are reached from no root, through calls or the vtables of referenced data: they sit only in vtables no
generator path references, so vf11 cannot run them and the port has none [D].

**S0 entry + project settings (gameinfo NavSystem, nav_hulls vdata)** (56 functions, 24,775 bytes)

```
097b0:42 099d0:8 19880:467 19cc0:325 19e10:242 19f10:351 1a3e0:225 1a6e0:204 1a7b0:265 1aa50:703 1ad10:561 1b430:344
1b590:15 1b5a0:416 1bc90:1080 1c0d0:321 1c220:2129 1ca80:847 1cdd0:620 1d040:417 1d1f0:370 1d370:1283 1d880:1298
1dda0:475 1df80:300 1e0b0:120 1e310:574 1e550:577 1e880:129 1e920:107 1e990:107 40bf0:408 40d90:306 40ed0:573
41110:208 411e0:352 41340:288 41460:288 41580:12 41590:12 415a0:461 41770:1355 41cc0:978 420a0:603 42300:681 7d370:166
bf3b0:11 bf3c0:50 bf400:342 bf560:333 bf6b0:750 bf9a0:506 bfba0:283 bfcc0:305 bfe00:404 bffa0:178
```

**S1 RunPolyclip driver + input prep (seeds, NONAV boxes, hull list, poly processor)** (121 functions, 36,559 bytes)

```
09720:129 0dd60:83 1a5c0:279 1b7a0:739 1bab0:226 1e7a0:211 1ea00:55 1ea40:281 1eb60:297 1ec90:323 1ede0:330 1ef30:294
1f060:65 1f0b0:75 1f100:294 1f230:48 1f260:71 1f2b0:75 1f300:271 1f410:371 1f590:282 1f6b0:58 1f6f0:65 1f740:120
1f8a0:67 1f8f0:70 1f940:90 1f9a0:71 1f9f0:27 1fa10:37 1fa40:37 1fa70:67 1fac0:138 1fb50:27 1fb70:161 1fc20:161
1fcd0:275 1fed0:44 1ff00:75 1ff50:19 203c0:282 20510:117 20590:74 207c0:36 207f0:40 210d0:325 21220:485 217b0:2639
22b60:9587 26f70:44 26fa0:109 27010:115 27090:141 27120:148 271c0:112 27230:54 27270:64 272b0:131 27340:122 273c0:37
273f0:60 27430:64 27470:96 274d0:162 27580:100 275f0:47 27620:54 27660:37 276a0:53 276e0:53 27720:53 27770:53 277b0:53
277f0:53 27830:53 27890:20 27c40:11 27c50:18 27c70:40 27ca0:68 27cf0:77 27d40:35 27d70:19 27d90:41 27dc0:105 27e30:33
27e60:37 27e90:15 27ea0:107 27f10:22 27f30:19 27f50:46 27fc0:8 27fd0:8 27fe0:8 27ff0:8 28000:8 28010:8 28020:8 28030:8
28040:8 28050:8 28060:8 28070:8 28080:8 28090:8 280a0:8 280b0:8 280c0:8 280d0:8 280e0:8 28ae0:175 45430:3208
460c0:1619 46b30:328 46fc0:1557 48b20:1768 49210:3676 691f0:884 69860:350 a32b0:68
```

**S2a ValidateVertices / WeldVertices / RemoveDegens** (23 functions, 12,215 bytes)

```
09900:3 1bba0:226 204e0:33 27870:17 5a240:807 5af00:529 5b120:358 5b290:275 5b5f0:581 5ee30:721 62410:3466 63e50:226
65720:1611 665b0:360 68c60:1142 6ba70:283 74570:21 775e0:228 776d0:129 77820:260 77930:21 77b90:132 808f0:786
```

**S2b RemovePolysMarkedNoNav** (40 functions, 36,294 bytes)

```
098f0:3 0ce50:5 1ba90:29 27690:14 44fa0:8 44fb0:1147 46ec0:248 47610:1153 47aa0:1294 47fb0:1226 48480:1242 48980:405
4a070:502 4a270:3456 4aff0:892 4bbe0:1683 4c280:611 4ecb0:632 4f450:1507 4fe60:981 5f110:3236 5fdc0:3220 60a60:1627
610c0:1640 69a40:1471 6a000:836 6a350:343 6a4b0:357 74590:4972 77970:22 77990:67 77a50:14 77a90:14 77c70:15 77c80:11
77de0:8 77df0:8 77e20:8 802b0:1180 80820:207
```

**S2c TransformRecastNonZup / UnTransform** (2 functions, 953 bytes)

```
76980:492 76b70:461
```

**S2d Recast (rasterize..polymesh detail, per tile)** (258 functions, 236,488 bytes)

```
0a3d0:101 0a520:13 0a910:19 0b0b0:391 0c540:45 0c570:50 0c990:14 0c9b0:14 0eb00:249 10ea0:382 13f10:226 14000:322
20610:72 20fc0:272 27760:14 2cb20:287 30560:380 306e0:312 444d0:218 4fe30:33 6b7e0:254 6f5a0:1868 74330:565 77a60:44
77db0:31 77e30:8 7c690:149 81210:397 813a0:213 81480:43 814b0:584 81700:5 81710:2427 82090:486 82280:11040 84da0:758
850a0:511 852a0:2885 85df0:6 85e00:17 85e20:282 85f40:144 85fd0:410 86170:1553 86790:2524 87170:570 873b0:370
87530:1487 87b00:32 87b20:22 87b40:40 87b70:22 87b90:22 87bb0:32 87bd0:22 87bf0:14 87c00:310 87d40:166 87df0:222
87ed0:191 87f90:120 88010:174 880c0:134 88150:8 88160:8 88170:8 88180:8 88190:8 881a0:8 881b0:8 881c0:458 88390:584
886c0:323 88810:726 88af0:462 88cc0:708 88f90:658 89230:567 89470:835 897c0:541 899e0:1830 8a110:2394 8aa70:534
8ac90:609 8af00:410 8b0a0:351 8b200:1016 8b600:1377 8bb70:316 8bcb0:267 8bdc0:665 8c060:33 8c090:96 8c0f0:288
8c210:314 8c350:486 8c540:258 8c650:2997 8d210:374 8d390:279 8d4b0:483 8d6a0:282 8d7c0:891 8db40:914 8dee0:3286
8ebc0:209 8eca0:653 8ef30:350 8f090:8978 913b0:2614 91df0:2300 926f0:2358 93030:791 93350:701 93610:3328 94310:690
945d0:12 945e0:526 947f0:338 94950:355 94ac0:412 94c60:1100 950b0:480 95290:476 95470:144 95500:325 95650:432
95800:394 95990:780 95ca0:1827 963d0:768 966d0:2534 970c0:1403 97640:1537 97c50:902 97fe0:342 98140:3271 98e10:2256
996e0:1643 99d50:586 99fa0:2266 9a880:2241 9b150:5576 9c720:3851 9d630:2941 9e1b0:1170 9e650:1569 9ec80:6163
a04a0:2302 a0da0:5513 a2330:298 a2460:32 a2480:22 a24a0:32 a24c0:30 a24e0:90 a2540:88 a25a0:174 a2650:236 a2740:17
a2760:9 a2770:52 a27b0:8 a27c0:8 a27d0:8 a27e0:8 a27f0:8 a7e90:86 a7ef0:62 a7f30:63 a7f70:79 a7fc0:37 a7ff0:2172
a8870:49 a88b0:152 a8950:72 a89a0:100 a8a10:75 a8a60:71 a8ab0:53 a8af0:122 a8b70:444 a8d30:13 a8d60:608 a8fc0:617
a9230:1352 a9780:388 a9910:352 a9a70:1240 a9f50:259 aa060:813 aa390:942 aa740:433 aa900:560 aab30:418 aace0:783
aaff0:473 ab1d0:655 ab460:789 ab780:969 abb50:1136 abfc0:236 ac0b0:429 ac260:870 ac5d0:1536 acbd0:319 acd10:1727
ad3d0:1193 ad880:3861 ae7a0:3879 af6d0:1308 afbf0:194 afcc0:253 afdc0:396 aff50:1606 b05a0:2107 b0de0:1654 b1460:692
b1720:1055 b1b40:18 b1b60:26 b1ba0:791 b1ec0:548 b20f0:2325 b2a10:3298 b3700:375 b3880:4266 b4930:1306 b4e50:710
b5120:694 b53e0:400 b5570:517 b5780:709 b5a50:320 b5b90:327 b5ce0:3682 b6b50:5596 b8130:912 b84c0:6268 b9d40:516
b9f50:1451 ba500:1327 baa30:1483 bb000:598 bb260:484 bb450:839 bb7a0:2242 bc070:3026 bcc50:418 bce00:1233 bd2e0:3202
bdf70:2956 beb00:621 bed70:19 bed90:21 bedb0:617 bf020:206 bf0f0:626
```

**S2e RemoveStrayVerticalPolys** (4 functions, 1,113 bytes)

```
20ee0:224 4c4f0:343 53d40:242 75b90:304
```

**S2f MergePolys (opt to quads)** (36 functions, 35,092 bytes)

```
1b2d0:346 4ca90:412 4cd50:771 4d060:1240 4de90:157 4ef30:495 4fb30:47 50750:91 541a0:832 55e30:481 56020:571
56540:1598 584f0:3397 59f10:807 5a570:2441 5b3b0:562 5ca90:5387 5dfa0:1389 5e510:980 5e8f0:589 5eb40:737 61730:3282
63500:577 63741:113 637b1:1 639d0:204 65d70:351 66b80:1649 67200:1814 6b8e0:397 6ff70:224 70490:749 73ba0:836 80750:58
80c10:1074 81050:433
```

**S2g LimitMaxPolyEdges / LimitMaxPolyEdgeLen** (5 functions, 5,910 bytes)

```
57b90:588 57de0:1796 59240:3277 73a90:21 73ab0:228
```

**S2h SplitPolysByMarkup** (6 functions, 3,275 bytes)

```
4fa40:176 75f40:2590 77a30:30 77cf0:179 77e10:8 78360:292
```

**S2i ClipPolysToHullClearance** (12 functions, 13,918 bytes)

```
4b370:528 4b580:657 4ea70:300 4f120:340 4f280:450 52b10:1059 52f40:553 53e40:862 544e0:1523 54ae0:4937 5c130:2389
6c6b0:320
```

**S2j GenerateConnections** (28 functions, 22,703 bytes)

```
369e0:860 4c780:770 4eba0:263 4fb70:58 4fdb0:122 53170:3017 637c0:513 64310:2045 65ed0:694 67920:1874 690e0:271
6a620:151 6a6c0:2048 6aec0:659 6d230:33 6d260:742 6d550:511 6d750:1770 6ea50:2300 6f350:583 77130:1195 77760:185
779e0:75 77aa0:14 77c90:86 77e00:8 787d0:491 789c0:1365
```

**S2k SplitBottleneckPolys / SplitPolysWithMultipleConnections / SplitBoundaryPolysWithConnections** (32 functions, 21,514 bytes)

```
4b820:368 4b990:578 4c650:299 4db20:304 4e040:745 4fbb0:216 4fc90:218 4fd70:51 50240:433 50400:837 507b0:41 507e0:2294
51990:795 51cb0:1297 521d0:1017 525d0:1331 56260:734 5b840:1493 5be20:773 631a0:714 6346a:135 634f0:1 63c80:459
63f40:975 650e0:1591 66380:557 66720:386 668b0:717 68680:1502 75cc0:605 75f20:21 76960:27
```

**S2l AddJumps** (23 functions, 15,222 bytes)

```
46720:323 46870:457 46a40:58 46a80:91 46c80:575 475e0:41 48960:15 4d540:1105 4dd20:366 4e9e0:126 63aa0:467 64b10:1475
66190:487 68080:1522 69670:356 6b160:1662 6bfc0:1247 6cf00:816 6fcf0:635 72ef0:982 73a20:108 76d40:1007 77e40:1301
```

**S2m RemoveSmallAreasOnEdge** (2 functions, 1,651 bytes)

```
6cb10:996 75900:655
```

**S2n LadderConnect** (6 functions, 4,111 bytes)

```
1b740:89 4cc30:274 6de40:809 6e170:747 70340:329 732d0:1863
```

**S2o IslandRemoval** (15 functions, 9,502 bytes)

```
26e30:181 69600:112 697e0:113 6e460:400 6e5f0:1117 70780:5854 77950:22 77c50:29 77dd0:8 78490:297 a2800:79 a2961:22
a2973:4 a29c0:683 a3060:581
```

**S3 per-hull runner, projected / oriented / movable meshes** (48 functions, 30,673 bytes)

```
1f7c0:212 1fdf0:223 20660:349 20820:1181 20cc0:319 22720:801 22a50:267 250e0:4089 260e0:1625 26740:1761 26ef0:22
26f10:22 26f30:22 26f50:22 278b0:214 27990:99 27a00:263 27b10:289 27f80:8 27f90:8 27fa0:8 27fb0:8 32b60:753 4dc50:207
4df30:262 4e330:407 4e4d0:1285 510e0:398 51270:1823 56b80:2378 574d0:1129 57940:591 69570:137 699c0:127 6bb90:397
6bd20:444 6bee0:218 6c4a0:518 6c7f0:786 70050:750 71e60:1098 722b0:2198 72b50:913 73ef0:1084 77ab0:221 77c20:47
794d0:471 796b0:219
```

**S4 output to CNavMesh + debug stage capture** (11 functions, 3,573 bytes)

```
11960:3 1e130:305 205e0:33 22200:1302 39b60:5 785c0:513 78f20:466 79100:90 79160:131 791f0:63 79230:662
```

**S5 nav space build (skipped by Hammer preview)** (214 functions, 97,720 bytes)

```
0a090:438 0a290:314 0a440:141 0a530:278 0a650:698 0a930:19 0a950:207 0aa20:756 0ad20:224 0ae00:325 0af50:345 0b240:723
0b520:669 0b7c0:3443 0c5b0:350 0c710:395 0c8a0:32 0c8c0:69 0c910:69 0c960:40 0c9a0:14 0c9c0:85 0ca20:331 0cb70:318
0ccb0:410 0ce60:8 0ce70:8 0ce80:8 0ce90:8 19a60:601 1a070:43 1a8c0:87 1a920:291 1af50:209 1b030:662 280f0:463
282c0:812 285f0:404 28790:220 28b90:175 28c40:297 28d70:114 28df0:281 28f10:182 28fd0:130 29060:333 291b0:350 29310:54
29350:129 293e0:1581 29a10:421 29bc0:813 29ef0:669 2a18d:140 2a218:1 2a220:631 2a4a0:1080 2a8e0:347 2aa40:943
2adf0:987 2b1d0:336 2b320:427 2b4d0:342 2b630:876 2b9a0:767 2bca0:862 2c000:1630 2c660:420 2c810:771 2cc40:206
2cd10:333 2ce60:202 2cf30:1123 2d3a0:1372 2d900:170 2d9b0:169 2da60:2311 2e370:391 2e500:439 2e6c0:941 2ea70:2563
2f480:1008 2f870:319 2f9b0:922 2fd50:1454 30300:598 30820:360 30990:553 30bc0:842 30f10:213 30ff0:2258 318d0:841
31c20:334 31d70:627 31ff0:120 3210f:6 32114:1 32120:839 32470:32 32490:102 32500:88 32560:9 32570:119 325f0:8 32600:8
34eb0:216 3e1d0:196 3e2a0:459 3e470:240 3e860:607 3ebd0:283 3ecf0:26 3ffe0:5 402b0:8 402c0:220 403a0:308 404e0:339
40640:169 406f0:13 40700:13 407f0:201 425b0:459 42780:601 429e0:367 42b50:237 42c40:983 43020:52 43060:509 43260:1669
438f0:816 43c20:414 43dc0:542 43fe0:1260 445b0:549 447e0:461 449b0:26 449d0:423 44b80:388 44d10:245 44e10:9 44e20:14
44e30:37 44e60:22 44e80:22 44ea0:77 44ef0:115 44f70:8 44f80:8 7d240:69 7d290:9 7d2f0:108 7d420:984 7d800:922 7dba0:656
7de30:686 7e0e0:1296 7e5f0:1314 7eb20:141 7ebb0:101 7ec20:153 7ecc0:402 7ee60:459 7f030:16 7f040:189 7f100:650
7f390:224 7f470:124 7f4f0:570 7f730:841 7fa80:384 7fc00:309 7fd40:581 7ff90:135 80020:67 80070:67 800c0:219 801a0:225
80290:8 802a0:8 a2980:53 a2d60:652 a2ff0:110 a3300:193 a33d0:506 a35d0:412 a3770:562 a39b0:458 a3b80:1953 a4330:900
a46c0:956 a4a80:1113 a4ee0:2486 a58a0:738 a5b90:638 a5e10:610 a6080:198 a6150:224 a6230:446 a63f0:499 a65f0:689
a68b0:1557 a6ed0:884 a7250:1055 a7670:947 a7a30:7 a7a40:7 a7a50:10 a7a60:7 a7a70:72 a7ac0:117 a7b40:35 a7b70:56
a7bb0:522 a7dc0:28
```

**S6 post: hull/area data, flow map** (201 functions, 113,195 bytes)

```
0cec0:325 0d010:880 0d380:296 0d4b0:1351 0da00:280 0db20:380 0dca0:43 0dcd0:43 0dd00:43 0dd30:43 0ddc0:963 0e190:419
0e340:419 0e4f0:419 0e6a0:419 0e850:685 0ec00:1194 0f0b0:2080 0f8d0:800 0fbf0:1293 10100:559 10330:1909 10ab0:200
10b80:412 11020:346 11180:382 11300:346 11460:442 11620:459 117f0:163 118a0:163 11950:4 11970:4389 12aa0:1144
12f20:1837 13650:6 13660:1392 13bd0:603 14150:1076 14590:1053 149b0:1314 14ee0:1435 15480:1391 159f0:1314 15f20:5
15f30:1556 16550:8 16560:8 16570:320 166b0:321 16800:411 169a0:1673 17030:472 17210:472 173f0:524 17600:501 17800:1741
17ed0:1763 185c0:564 18800:574 18a40:569 18c80:577 18ed0:117 18f50:38 18f80:38 18fb0:110 19020:1095 19470:1037
32610:1348 32e60:107 32ed0:661 33170:363 332e0:315 33420:289 33550:252 33650:599 338b0:213 33990:1455 33f40:163
33ff0:851 34350:9 34360:540 346a0:892 34ba0:83 34c00:124 34c80:116 34d00:116 34d80:241 34e80:40 34f90:433 35150:514
35650:553 35a50:199 35b20:22 35b40:330 35c90:43 35cc0:254 35dc0:669 3605d:135 360e3:1 360f0:987 364d0:423 36680:787
369a0:58 36d40:355 36eb0:1161 37340:302 37470:9961 39dc0:784 3a0d0:305 3a210:357 3a380:223 3a460:213 3a540:323
3a690:12 3a6a0:12 3a6b0:1256 3aba0:355 3ad10:5 3ad20:5 3ad30:795 3b050:414 3b1f0:546 3b420:333 3b570:57 3b5b0:26
3b5d0:22 3b5f0:23 3b620:15 3b640:159 3b6e0:219 3b7c0:276 3b8e0:938 3bc90:348 3bdf0:8829 3e070:346 3eac0:265 3ed50:4742
3fff0:324 40140:367 40710:32 40780:32 408c0:22 408e0:22 40900:22 40920:77 40970:78 409c0:8 409d0:8 409e0:8 409f0:508
79790:17 797c0:17 797f0:13 79820:59 79860:5 79870:5 79880:5 79890:17 798c0:429 79a70:304 79ba0:302 79cd0:542
79ef0:1039 7a300:5 7a310:1067 7a740:201 7a810:765 7ab10:911 7aea0:764 7b1a0:658 7b440:1731 7bb10:352 7bc70:1243
7c150:35 7c180:292 7c2b0:22 7c2d0:5 7c2e0:17 7c300:57 7c340:15 7c360:42 7c3d0:22 7c3f0:312 7c530:22 7c550:45 7c580:270
7c730:265 7c840:155 7c8e0:151 7c980:37 7c9b0:370 7cb30:79 7cb80:40 7cbb0:276 7ccd0:531 7cef0:314 7d030:239 7d120:18
7d140:33 7d170:197
```

**shared utilities** (19 functions, 4,332 bytes)

```
09910:3 09c60:20 09c80:20 10d20:382 13e30:218 1a300:221 1a4d0:232 1e270:149 1ff70:1095 20e00:218 21410:924 44f90:8
4d9a0:371 4faf0:56 885e0:224 a7de0:161 a8d50:8 bf370:10 bf390:12
```

## WP6 simplifier

hammer.dll 20261112 (Ghidra /hammer.dll), tier0.dll 20261112. Port: `web/src/lib/meshutils/` (framework-free),
every ported piece carries its address. Status: all functions below ported 1:1 and bit-exact against the dll run
in unicorn (tests next to the code); nothing open.

### W6.1 Entry: FUN_180ab5440(soup, float error, outVerts, outIdx)

The nav world builder's physics-mesh simplify step. Soup: +0x60 vertex count, +0x68 float3 vertices, +0x78 index
count, +0x80 int indices.

1. Two meshutils meshes (FUN_180c3d8c0); FUN_180c3e380(mesh, nv, ni, 3, 0, 0): one attribute "position"
   (DAT_1825264f8, 3 floats, flag 0, type 0x2a, set by FUN_18005d140). Vertices and indices copied in.
2. FUN_180c3ee00(mesh, 0x3d000000 = 1/32, 0): weld (W6.2).
3. FUN_180d3f6c0(out, mesh, error, -1): simplify (W6.3).
4. The result's vertices and indices are copied to outVerts / outIdx.

Port: `simplifyPhysicsSoup(verts, tris, error)` in `physics-simplify.ts`.

### W6.2 Weld: FUN_180c3ee00 → FUN_180c43380 → FUN_180c3ff50

- **FUN_180c3ee00**: per-component tolerance = the parameter, with overrides for texcoord (0x3a000000), lightmap
  (0), tangent (0x3a83126f), attribute flag +0x1c (1e9) and type 0x22 (0); none apply to "position".
- **FUN_180c43380**: the zero-position subset pass runs only for more than 100 zero vertices and more than 5
  floats per vertex (never for position-only). Builds a tier0 `CVertexKDTree` (`BuildMidpoint` over every vertex,
  stride 3; tree state as FUN_180b0c160 leaves it) and calls **FUN_180c41c30**: in vertex order, an unmapped
  vertex queries `FindVertsInBox(p − t, p + t)` (float32); the first hit j < i (tree order) whose cluster
  representative is within t on every component (`t < |p − rep|` fails; t = 0 compares exactly) gives the cluster,
  else the vertex starts a cluster and is its representative. Output vertex k = representative k, indices remapped.
- **FUN_180c3ff50**: drops triangles with a repeated corner; vertices renumbered by first use (corner order).

tier0 `CVertexKDTree`: BuildMidpoint 0x1801809b0, BuildNode 0x180180130 (bounds 0x18017feb0 by minss / maxss,
axis = widest extent with ties to z then y, split = (min + max) · 0.5 in float32, partition 0x18017ee70, a node is
allocated (0x180180c30) before its children; more than 8 points split unless a side is empty), FindVertsInBox
(growable) 0x18017f1e0. Port: `vertex-kd-tree.ts`, `weld-positions.ts`.

### W6.3 Simplifier: FUN_180d3f6c0 (double precision Garland-Heckbert edge collapse)

- **FUN_180d3f6c0**: fewer than 4 vertices, fewer than 6 indices or error ≤ 0 → copy (FUN_180c3dfe0). Else
  FUN_181375fe0 / FUN_181376020 / FUN_1813760b0 (mesh, float → double), FUN_181376dc0 (simplifier init),
  FUN_18137b3a0(simp, (double)error, −1), FUN_181377f40 (used vertices in order, valid faces), floats out.
- **FUN_18137b3a0**: error at +0x68; count −1 → vertices − 4; FUN_181378c70 build; then up to count times: stop
  on an empty heap or when error < top cost; FUN_181376ef0 collapses the top edge.
- **FUN_181378c70** build: per triangle the face normal (FUN_18137c6e0) and the area-weighted plane quadric, edges
  found or made per side; border edges add a perpendicular plane weighted 1000 · length²; each edge costed
  (FUN_181377700) and pushed on the binary min-heap. The decompile prints two products reassociated
  (0x1813793b8 w·(c·a), 0x181379431 w·(a·d)); the port follows the disassembly.
- **FUN_181377700** cost: interior solve by cofactors when det > DBL_MIN guard (0x181377973), else the endpoints
  (min of both, FUN_18137bbd0 slide checks); rejects flips (FUN_18137b420), shape term by radius ratio
  (FUN_18137c4f0), a valence penalty (combined valence − 6, when above 6) · constant · error added (0x181377eac).
- **FUN_181376ef0** collapse: ring collect (FUN_18137b810), link condition, edge and face moves, the edge list
  sorted by MSVC introsort (FUN_1813765d0 / FUN_181376350 = `msvcSort`, `web/src/lib/tier0/msvc-sort.ts`),
  duplicates dropped from the back, heap remove / update (FUN_181376e00 and the inlined sift-up), neighbours
  re-costed.
- Constants 0x1827330b8–0x182733118 are zero (read-only xrefs): invalid target (0,0,0), quadric init 0.
- Every float compare is the dll's comisd / ucomisd + jump; where the jump sends NaN the other way than the
  decompile's `<=` suggests, the port writes `!(a > b)` (degenerate zero-area faces reach these).

Port: `qem-topology.ts`, `qem-heap.ts`, `qem-build.ts`, `qem-cost.ts`, `qem-collapse.ts`, `qem-simplify.ts`
(`simplifyFloatMesh`).

### W6.4 Error: CMapMesh::vf216 0x1809a3850

`override (+0x3c18) ? err(+0x3c1c)² : (some face material has the bool attribute of hash 0x184fc5 → 0) : default²`,
float32. The default is HammerGameSettings +0x9c8 (FUN_18097c2c0), written by HammerGameSettings_LoadFromGameInfo
0x18097cb80 from gameinfo `ResourceCompiler/PhysicsBuilder/DefaultHammerMeshSimplification` (GetFloat, default
0.0; string 0x18177c180). Base CS2 gameinfo.gi sets it to "0.0", so only meshes with the override simplify.
Port: `meshSimplifyError` in `physics-simplify.ts` (the caller looks up the material attribute).

### W6.5 Test vectors

`tools/re/meshutils/`: `qem_emu.py` (simplifier in hammer.dll; cases `qem_cases1.py` / `qem_cases2.py`),
`kd_emu.py` (tier0 tree; `kd_cases.py`), `weld_emu.py` (FUN_180ab5440's steps with tier0 relocated next to hammer;
`weld_cases.py`). They read the dlls from `tools/re/binaries/`. Outputs are the `*.vectors.json` files next to the
tests: 38 simplifier meshes, 13 tree clouds, 9 weld + simplify soups, all equal bit for bit.


## Round 3 (2026-12-18): registry masks, model physics, progress

- [D] Registry filler 0x180296fa0: +0x218 = 0, +0x220 = CONTENTS_SOLID 0x4c1 (init 1), +0x228 = 0x1bdf9, +0x230 = 0, and
  the content aliases +0x200/+0x208 (0x180298b30; CONTENTS_SOLID, CONTENTS_SOLID_NO_BLOCK_LOS, window). The earlier
  note that +0x220 is never written was wrong. Shape setters vf 0x60 0x180256c80 / vf 0x48 0x180256d00 ported
  (`rn-query/shape-attrs.ts`) and used for every world shape.
- [D] navsystem per-stage progress: vf11 0x180009720 passes 0 to RunPolyclip and the global 0x1801385e8 is never read:
  nothing to port. Collision pair table, material detail layers, collision_properties.txt, 0x184fc5: [D] (a37e5b3).
- [D] Sphere / capsule world shapes: adders 0x1801b0fa0 / 0x1801b07f0, ctors 0x18024b920 / 0x18024d610, bounds
  0x18024ba70 / 0x18024d770 (no pad); hull adder test 0x1802549a0; hull / mesh ctor scale rules 0x180250030 /
  0x1802416f0 (`rn-world.ts`, `rn-shape-aabb.ts`).
- [D] Compiled physics from the backend: thumbsrv `GET /modelrn` (ModelRn.cs; CLI `--modelrn <vmdl>`) sends the PHYS
  KV3 field for field; 404 / a null aggregate = failed, `aggregates: []` = no physics (`model-rn-store.ts`).
  Loaders: RnHull_t 0x1801314f0 (`rnbuild/rn-hull-load.ts`: old layout, vertex edges rebuilt, areas 0x18012ffd0, inner
  radius), RnMesh_t 0x180169580 (`rnbuild/rn-mesh-load.ts`: wings 0x180165750 under gameinfo BuildMeshWings = 1,
  absent fields from the zero default instance 0x18015bb70, area pass; it overwrites the compiler's stored projected
  areas when no surface area is stored). Attributes 0x180298790 / 0x180294110 / 0x180299500 by hash
  (`rn-query/aggregate-attrs.ts`).
- [D] Model bodies (`gather/model-body.ts`): 0x180897d20 (part fill) and 0x180ab7580's single-body path: model vf 0x38
  = CHammerModelInstance 0x180983820 (`solid` key 0), the CModelHelper +0x5c0 branch 0x180ab6a00 never taken in CS2,
  uniform scale unless static_prop, identity shape matrix, sphere / capsule / hull / mesh builders 0x180aadf70 /
  0x180aad110 / 0x180aad620 / 0x180aadc70, per-shape attributes and surfaces. Aggregate layout from the loader
  0x180074070: +0x18 m_bonesHash, +0x58 m_bindPose.
- [D] Model body pose: ConcatTransforms 0x180c04370 (vectorcall: a = object +0x30 / +0x40, b = the local transform;
  instruction for instruction modeldoc's 0x180526cd0, `concatXf`, which normalises the quaternion, so the no-bones pose
  is not the object transform bit for bit) with the identity 0x18251cf10 (static init 0x180058ac0) or, with bones,
  0x180ab5c40(bindPose[0]) (0x180bfb080 scales, largest |s|, translation, 0x180c01f50). Bones without bind poses pass
  null to 0x180bfb080, which dereferences it: Hammer crashes, the browser refuses the model.
- [D] Transformed shape builders (`gather/model-body.ts`): installed 0x180ab7dfd–0x180ab7f1b pick the shape matrix —
  bind poses matching the parts: M = invert34(bindPose[0]) · (diag(s) · bindPose[part]) (0x180bfc270, 0x180bf8890,
  0x180bfa9a0); a non-uniform s (static_prop): M = diag(s); either sets the builders' flag. Spheres 0x180aadf70: centre
  M · c always, radius m · r; capsules 0x180aad110: centres M · c with the flag (× m without), radius m · r; hulls
  0x180aad620: M · vertices → IVPhysics2 vf 0x1f8 = 0x1801ac5c0 RnHullCreate (`rn-hull-create.ts`, no params) → vf
  0x68 scale 1, nothing when it fails; meshes 0x180aadc70: M · vertices → vf 0x238 = 0x1801ad8a0 RnMeshCreate
  (`mesh-create.ts`, the mesh's triangles and +0x98 materials) → vf 0x70 (1, 1, 1).
- [D 2026-12-19] Models under an active lattice deformer (`gather/model-deform-shapes.ts`): 0x180ab7580 passes the
  part's +0x40 lattice copy (0x1809dcb80 → 0x1809dc900, null unless IsValid 0x180c268c0) to the builders and forces the
  flag with M = diag(s) (0x180bfc280) unless the bind poses match. With a lattice every shape becomes a triangle mesh:
  spheres 0x181262110 → 0x181261ae0(…, 5, 12), capsules 0x181262ad0 → 0x181262250(…, 12, 2), hulls 0x1812605c0 (the
  vertices × 1.0, a fan per face over its half-edges), meshes their own triangles and +0x98 materials; each vertex
  M · v, the deformation 0x180c1fde0(lattice, 0x1800f8230(part +0x10), …), RnMeshCreate (vf 0x238), the flip
  (lattice +0x70) swapping each built triangle's first and third index, body vf 0x70 (1, 1, 1). The lattice:
  CMapDeformer vf16 mode 3 0x1809db660 (origin, scale 1, AngleQuaternion 0x180c01a00); CMapDeformerLattice its saved
  points with rest handles (0x180c28240 → 0x180c248e0), CMapDeformerSimple the bend 0x180c24c20. All in float, bit-exact
  in unicorn: tessellation 80 shapes (`tools/re/navgen/shape_tess_emu.py`), deformation 160 lattices × 24 points
  (`lattice_deform_emu.py`, hardware dpps), rest grid / handles / bend 160 lattices (`bend_lattice_emu.py`).
- [D 2026-12-19] Models under a CMapDeformerPath: its fitted lattice in float (`lib/deform/path-lattice-f32.ts`,
  `bezier-fit-f32.ts`, `path-frames-f32.ts`, the input in `features/deformers/path-follow.ts`), with the centred
  transform of 0x1809db660 (pos = origin − rotate(q, size·½), the SIMD rotate). Bit-exact in unicorn
  (`tools/re/navgen/path_lattice_emu.py`): 160 lattices of 0x180c25ac0 (0x180c27300, 0x180c1d060, 0x180c1d4a0 with
  0x180c18650 / 0x180c18a10 / 0x180c18f50 / 0x180c1dab0, the frames 0x180c19cd0 / 0x180c19690, 0x180c042c0) and 7015
  tier0 V_acosd 0x180007e60 values (AMD libm acos, `lib/uv-unwrap/crt-acosd.ts`). Two groupings Ghidra hides:
  0x180c18a10 adds each point's ((z + y) + x) sum to its accumulator; 0x180c1dab0's denominator is
  (Q''·D) + |Q'|², both grouped, and its clamps are minss / maxss (a NaN passes). The path tangents 0x180c182c0 are
  now in float too (`features/paths/path-like.ts`, VectorNormalize 0x180bfcdf0 outside [1e-17, 1e17]); 0x180a33ce0
  resets the lattice to its rest grid (0x180c28240) before the target check, so a lost target leaves the rest box.
- [D 2026-12-19] Multi-body aggregates (first aggregate with parts ≥ 2 or joints ≥ 1; `gather/model-agg-body.ts`,
  `gather/agg-start-pose.ts`, `input/rn-agg-world.ts`). hammer.dll 20261112 0x180ab7580 calls world vf 0x418(aggregate,
  object +0x30, -1, 3); vphysics2 20261124 vf 0x418 = 0x1800614f0 (no parts → nothing) → ctor 0x180042ba0 (+0x28 =
  transform scale when > 0, else 1) → 0x180045630, 0x180046ea0, 0x180047600.
  - Bodies, 0x180045630: one per part through 0x1801ef120 (init 0x1801b5c40: com = position, rotation, comScale
    +0x28, mass 500). With bones the start pose is transform · bindPose[i] (translation × +0x28): 0x18008a630 (the
    transform's scale lane cleared, so the rescale is skipped), 0x18008bbe0, 0x18008c990, 0x180089160 (not
    normalised); position = the product's translation. Without bones the transform itself. 150 cases bit-exact
    (`tools/re/rnquery/agg_pose_emu.py` → `agg-start-pose.vectors.json`).
  - Shapes, 0x180044bc0: keyframed (motion 1), spheres / capsules / hulls / meshes / compounds at scale +0x28; per-shape
    attributes from m_CollisionAttributeIndices (palette +0xa0, entityId -1, vf 0x60 incl. +0x72 / +0x74 from attr
    +0x22 / +0x24, by disasm 0x180256cec / 0x180256cf4), else part +0x70 body-wide; mass ≤ 0 → wrapper vf 0xb8(0),
    else 0x1801bbb60 (min(m, 1e6); the 0x13 pass only when ≠ 500); vf 0x108 for m_bOverrideMassCenter. Joints and
    constraints (0x180046ea0 / 0x180047600 → 0x1801ef300 / 0x1801f03e0 / 0x1801f08d0) write joint fields only.
  - Hammer after vf 0x418: attribute {vf 0xe8(0) = 0x180046280's pick, owner -1, group 4, fmask 7} → 0x180ab6820 →
    vf 0xf0 (shape vf 0x48 on every shape). With flags & 1 per body: vf 0xd0(i) (m_boneNames[i] while i < bones)
    looked up (0x1810b71c0: MurmurHash2_Bind, lower case, seed 0x31415926) in 0x1814324e0's table of instance +0x310;
    found → the bone, else bindPose[i] decomposed (0x180bfb080 / 0x180c01f50); position × m, scale 1;
    ConcatTransforms 0x180c04380 (instruction for instruction modeldoc_editor 0x180526cd0) with the object transform →
    body vf 0x1b8 (0x1801bcf70 then 0x1801bca60); then vf 0x98(m) (0x180044700: 0x1801bca60 on every body).
  - Instance +0x310 (0x18143b770, 0x181432150(…, 0)): the skeleton's rest pose 0x1810aace0 (identity root
    DAT_18251ce90). The animation helper +0x2b0 writes +0x328 only. A PosableSkeleton entity (model helper flag 0x10)
    with boneNames / bonePositions / boneRotations (0x18086cdf0: typed attributes 0x25 / 0x2a / 0x2d; a missing
    position (0, 0, 0), rotation (0, 0, 0, 1), scale 1) replaces those bones: 0x1810b7600 copies the model's bones
    (+0x168 names, +0x180 parents, +0x1c8 / +0x1e0 / +0x1f8), 0x1810b68b0 turns each table hit into a local
    (0x180c045f0, the inverse of the parent's model transform: instruction for instruction modeldoc_editor
    0x180526f40 / invertXf; the one differing RIP operand is a ucomiss whose low float is 1.0 in both), 0x1810b6eb0 chains them (parent == -1 → the root). /modelparts sends the
    skeleton (`model-rn-store.ts`); the entity attributes come from the loaded vmap element.
  - Body setters re-read by disasm: 0x1801bcf70 origin com − ((c·y − b·z) + (s·L + w·a)) and new com
    p + ((c·y − b·z) + (s·L + a·w)); 0x1801c0880 flag 4 / 8 ((c·y − b·z) + (s·L + w·a))·1 + p. The earlier
    "(((c·y − b·z) + lx) + w·a)" grouping was a misread that L = 0 hid. 150 cases with a local centre bit-exact
    (`rn-body-pose.vectors.json`).
  - In the nav world the bodies are keyframed: the gatherer 0x180048b20 (motion < 2) takes their triangles, the query
    trees (object set 1) do not.
- [D 2026-12-19] FE models: 0x180ab7580 makes object +0xa8 through world vf 0x208 (0x180064460): a CPhysicsSoftbody
  (vtable 0x1803f7df0, RTTI) around a CRnSoftbody (0x1801f0840 → ctor 0x18026ea20, appended to world +0x688). The
  query trees' leaves are CRnShapes (the walks call the leaf's vf 0x10 / 0x20), and the shape vtables are written only
  by 0x18024b920 / 0x18024ba30, 0x18024d610 / 0x18024d730, 0x180250030 and 0x1802416f0, none of which softbody code
  calls (callers: the aggregate instance, body and compound builders). So the FE object adds nothing to the trace
  world; Hammer's later uses of +0xa8 (0x180ab56a0 node positions, 0x180ab5ce0 enable / reset) are simulation only.
  The stop is removed; the parts build as usual.
- [D 2026-12-19] Part +0x48 is not m_CollisionAttributeIndices: vphysics2 20261124's schema (schema_dump.py) puts
  VPhysics2ShapeDef_t at part +0x08 with m_spheres / m_capsules / m_hulls / m_meshes / m_compounds (+0x40) /
  m_CollisionAttributeIndices (+0x50), so +0x48 is m_compounds (RnCompoundDesc_t, 0x178 bytes: RnShapeDesc_t + an
  RnCompound_t at +0x18). 0x180ab7580 runs, after the part's own lists, each compound's m_Spheres (+0x128),
  m_Capsules (+0x118), m_Hulls (+0x108, 0xf8 each), m_Meshes (+0x40, fixed-growable, 0xc0 each) through the same
  builders 0x180aadf70 / 0x180aad110 / 0x180aad620 / 0x180aadc70 with the desc's +0x00 / +0x04 as attr and surface;
  m_CollisionAttributeIndices is not read. Ported (`model-aggregate.ts` compounds, `model-body.ts`), the stop removed.
- [D] Model body mass pass (`input/rn-body-mass.ts`, run by `rn-world.ts`). The earlier "0x1803fa9f0 / 0x1802649b0"
  was a stale read of the Ghidra copy: in the installed vphysics2 IVPhysics2 vf 0x3e0 (0x180073e20) builds a
  CFnPhysicsBodyImpl (vtable 0x1803fa880), whose vf 0xb8 (0x180008940) with 0 calls 0x1801c0880(body, 0x10, {com −
  R·(s·local), rotation}, 1): 0x1801b2c30 sums shape vf 0x78 (sphere 0x180292590, capsule 0x180291d80, hull 0x1802513b0
  → 0x180292350 on hull +0x38 / +0x68 / +0x6c, mesh 0x180242cc0 = none), the weighted centre goes to +0xc8 and flag 4
  moves +0xfc. Map meshes 0x180ab7110 make the same call: no mass, centre unchanged bit for bit. Body vf 0x108
  (CPhysicsBody 0x180011dc0 → 0x1801bb9a0) for one part with m_bOverrideMassCenter: sets +0x4a | 0x400 and the centre.
  Material per shape: 0x180ab7580 resolves the shape's surface index (+0xc of the shape list entry) through the
  aggregate's +0xa8 table, surface manager (IVPhysics2 vf 0xb8 → +0xb8, CVPhysics2SurfacePropertyManager) vf 0x38
  (0x180072c70: density = surface +0x30 × 1.6387063e-5, thickness = +0x34; CPhysSurfacePropertiesPhysics at +0x28 by
  the schema), wrapper vf 0x28 (0x18003f250) copies the 0x30 bytes to shape +0x20. Out of range: the ctor default
  0x18045afe0, which 0x180073760 fills from "default" (0x75de364e); a hash the table lacks resolves to "default"
  (0x1800729f0). `/modelrn` sends `surfaces` (ModelRn.cs, base chain as ModelPhys.Surface).
- [D 2026-12-19] An unset m_thickness (the surface and its bases set none, e.g. the crate's wood) is the class
  default 0.1f. vphysics2's schema record for CPhysSurfacePropertiesPhysics carries MGetKV3ClassDefaults (0x1800a9140
  → 0x1800ace40), which serialises an object filled from the constant 0x1803d2cb0 = {0, 0, 0, 0.1f} plus zeros:
  friction 0, elasticity 0, density 0, thickness 0x3dcccccd, soft contact 0 / 0. 0x1800ace40 is that constant's only
  reader, so earlier scans for stores of +0x34 found none. The surface list is a KV3 resource (0x180073760 loads
  surfaceproperties.vsurf through the resource system), and a missing key takes the class default whether bases are
  resolved by copying or by the server's walk. So the wood weighs as a 0.1 shell (mass = scale² · area · thickness ·
  density), not as a solid. `rn-body-mass.ts` rnSurfaceMaterial; an unset density is 0 by the same default.
- [D 2026-12-19] The hull sphere cast with a region SVM (hull +0xa8, which compiled model hulls carry;
  `rn-query/hull-svm-*.ts`): 0x180257420 (start, delta and radii over the scale, radii + 1/32 and + 0.028125) → the
  region walk 0x180257690 (SVM point location 0x18019e900; vertex / edge / face regions 0x180257dd0 / 0x180257a80 /
  0x180257ce0 stepping t by ((dist - r) / (dist - end dist)) (1 - t)) or, for an SVM without nodes, the plane walk
  0x180257fa0 (entry / exit planes, then the entry face's edges); feature solvers 0x180258e40 (vertex), 0x1802584c0
  (edge), 0x180258c90 (face) with its exit pick 0x180257540 (second vector = the delta, from the asm). A failed walk
  (+0x82, or a fraction below 0) falls back to GJK as 0x180250b20 does. The fallback normal DAT_180469be0 is
  (0, 0, 1, 0) from the static initialiser 0x180001bf0. 560 casts against the crate's compiled hull (54 SVM planes,
  53 nodes; a quarter with the SVM emptied for the plane walk) bit-exact in `sphere_cast_emu.py`, which skips the
  plane walk's debug-name CBufferString calls (0x1802581b8 / 0x1802581c4).
  Start-inside cases (2026-12-19): 360 starts touching a face at (r + 1/32) / scale (± 1e-6, ± 0.0015 between the
  two radii, on edges and corners) and 160 starts off an edge inside r[1] but outside r[0], SVM kept and emptied:
  1363 casts bit-exact. Two solver branches stay unhit, and by their callers only rounding reaches them: 0x1802584c0's
  flag-0 "start inside r[0] at t = 0" (its flag-0 callers come at t > 0 from a region step, whose l > r[0] makes the
  step non-zero, or from the plane walk at t = entry fraction, where the start lies r[0] off the entry plane and
  outside the edge, so the edge distance is at least r[0]) and 0x180258c90's flag-0 "face hit before its exit edge"
  (from an edge with flag 0 the edge cylinder is met before the neighbour face's region). Both are ported as read.
- [D 2026-12-19] The ray path of the world sphere cast (radius <= 1e-6, and shape type 0: 0x1801f4e40 → 0x1801f4750):
  the list walk 0x1801d9500 is 0x1801da640 with the node boxes not inflated and the shapes' ray cast (vf 0x10) at the
  leaves; records, clipping 0x1801c4370 and the fraction map-back as the sphere path (`rn-query/tree-sphere.ts`).
  120 world casts (types 1 and 0, radii 0 / 5e-7 / 1e-6 / 0.1 / 0.5 / 2, offset centres, clipped casts) bit-exact in
  `sphere_world_emu.py` (every record of the list).
- [D 2026-12-19] Hulls built at run time have no region SVM: the writer 0x1801a7310 zero-fills its 0xf8 bytes
  (0x1803caa00(out, 0, 0xf8)) and neither it nor 0x180292700 / 0x18012ffd0 / 0x1801302f0 writes +0xa8. Only the
  compiled hulls of /modelrn carry one.
- [D 2026-12-19] Path and cable collision for the nav world (`lib/mesh/tube-f32.ts`, `features/nav-tool/gather/
  path-physics.ts`, wired in `physics-objects.ts` and the world filter). 0x180aaf7c0 takes a node with no mesh (vf 0x130
  = 0x180070e00) that IsA CMapPath when its vf276 (slot 0x8a0) holds: CMapPath 0x1808103a0 static_collision > 0 and
  radius > 0, CMapCable 0x180a086c0 collisionEnabled (+0x18a0; the world filter used the CMapPath rule for cables
  before). FUN_180aae390's soup record starts at group 0 / mask 7 / owner -1 (no 0x180aaea80 preset), then vf277:
  - CMapPath 0x180810410: FUN_180813ca0(path, 1, 5.0f) (path-samples.ts gained FUN_180c17ec0's count mode and
    FUN_1808260e0's radius pair: radius_scale / radius_scale_height by the class's variables). The mode reaches only
    FUN_180c17ec0 (r8d 0x180813d57; FUN_1808138a0 is always called with 0, xor edx 0x180813d12): mode 0 max(4,
    ceil(length / spacing)), 2 max(2, V_roundf(spacing)), 1 the point count FUN_180823a10(curve, spacing, &n) settles on
    (0x180c181ce). Pairs × "radius" (default 1), FUN_180814510 with 6 sides, no flip, closedLoop.
    FUN_180813ca0's 7th argument (a per-point float, 0x18081401f) is null at all nine call sites (0x18019956f,
    0x18080e509, 0x18080eb3d, 0x18081048a, 0x180a07c8a, 0x180a08773, 0x180a0d19a, 0x180a0db54, 0x180a10e2e): unported.
  - CMapCable 0x180a086d0: numSides 8 for 9..17, n / 2 for 18..31, 16 from 32; FUN_180813ca0(cable, 0,
    tessellationSpacing), pairs × (radius · 1.025f), flipFaces, and physicsSimplificationError > 0 → FUN_180a11e40,
    the weld at 1/32 and FUN_180d3f6c0 of 0x180ab5440 (simplifyPhysicsSoup) with error². The vmap loader reads the
    cable's embedded properties with the factory 0x180a091d0's defaults (8, 16, 16, false, true, 2; getters of
    CMapCable::AddToolAttrs 0x180a0e6d0 give the offsets).
  - FUN_180814510 (with the ring builder FUN_180816e20, read in disasm): side table a += 2π / sides (0x181e51d30) of
    (V_sinf, V_cosf); frames 0x180c19cd0 from (0, 0, 1); closed copies frame 0 over the last; W = normalize(N × T);
    vertex ((s·W)·r0 + (c·N)·r1) + P for k = 0..sides; two triangles a side and ring, reversed by the flip. 240 cases
    (flip, closed, vertical, repeated points, tiny steps, fewer than 2 points / 3 sides) bit-exact in
    `tools/re/navgen/tube_emu.py` (V_sinf / V_cosf / V_sincosf hooked from crt-sincosf.ts, __chkstk 0x181593210
    returned).
  - Record 0x180aaec40(node, flags, cable material +0x18b8 or null, "surface_properties", null × 4): no material skips
    the material block (0x180aac520 on a non-colliding material frees its lists only, the record keeps the soup's
    group 0); vf 0x6b0 is 0x180070df0 for both classes; the tail (strings, entity masks) is `recordTail`.
  - The soup is path-local for both (FUN_1808138a0(path, 0)), and 0x180ab7110 poses it by path · vf 0xa0 as a mesh.
  - [D 2026-12-19] The surface name (0x180aaec40 lines 55-97, `gather/surface-registry.ts`, `collision-record.ts`
    `resolveSurface`): a set name the registry knows is taken; else the material's surface (FUN_1809eabf0, attribute
    0xe9d2548e, "" without one) through the same lookup, whose miss gives the default (vphysics2 vf 8 0x1800729f0,
    open-addressed MurmurHash2 0x1800186a0 of the lowercased name, seed 0x31415926; the table 0x180072d10 fills in
    list order and 0x18007e9d0 keeps the first of equal names; the default is "default", 0x180073875). The names come
    from thumbsrv GET /surfaces (surfaceproperties.vsurf_c's list in order); a run stops while they cannot be read.
- [Dependency: the Smart Prop system, PORT_STATUS.md "Left"] Smart props (read 2026-12-19): CMapSmartProp (vtable 0x1817858f0; vf 0x680 / 0x130 = 0x180070e00) gives its
  parts through vf 0x6f8 = 0x1809bd410: 0x1809cd7c0 finds the evaluated instance by the MurmurHash2 of its instance
  path (0x1808a4290, seed 0x3501a674), 0x1809e3270 walks the instance's generated model instances. The browser does
  not evaluate smart props at all (no vsmart reading, elements, choices or generated children). The nav run stops on
  one with "smart props need the unported Smart Prop system" until that system exists (coordinator's decision).
- [D] prop_deformable's remesher 0x180d5f380 (2026-12-19, `lib/navgen/remesh/`): front stages (soup 0x180d62e80, weld
  0x180d63620, degenerate drop, fan splits 0x180d5fd90 / 0x180d616d0, pieces 0x180d4dbf0), the half-edge core
  0x180d5dee0 (build, classify 0x180d574f0, features 0x180d47c50, corners 0x180d597b0, regions 0x180d4a110, polylines
  0x180d52c10; × 5: split 0x180d69900, collapse 0x180d4c610, flip 0x180d553f0, smooth 0x180d5fb00; projection), the
  output (slivers 0x180d4aab0, corner triangles 0x180d560b0, (vertex, triangle) records, 0x180d4d230) and the
  concatenation. Bit-exact against `tools/re/navgen/remesh_emu.py` (the dll in unicorn; its fake thread pool runs jobs
  inline as tier0 0x1800a6e80 does without threads): per pass 1540 stage checks, whole output 32 committed cases
  (`remesh.test.ts`) + 40 more. Paths only feature edges reach (0x180d560b0's polyline branch, 0x180d67ba0's walk)
  throw: 0x180b32f40 is the only code caller and passes none; params +0x18 / +0x1c are read by no callee.
- [D 2026-12-19] Settled from the old open list: prefab child worlds (`gather/prefab-worlds.ts`), the `target`
  referrer order (`instances/referrer-order.ts`), the world entity list order (FUN_18092b4e0 walks +0x1828, the
  entity I/O list `entities/world-io-lists.ts`: appended pre-order on load / add, swap-removed by FastRemove
  0x18092ef20; `GatherDoc.ioList`), meshes and path tubes under an active deformer (0x180aaf7c0, `deformPart`), the
  +0x530 handle (no reader), dll vectors for IslandRemoval, the oriented merge and the output builder (above).
- [Dependency: the animation runtime] Posed model boxes: a default-bounds model helper's +0xd8 is the bone-pose box
  of 0x1807eeb40 (read in full above, "Posed model box"); its pose builder 0x18143b770 needs the sampled sequence,
  entity skeleton and AnimGraph2, which the browser does not have. Only the oriented mesh debug clips read node boxes;
  a run that reaches such a model stops with that reason (`nav-backend.ts` `noPosedBox`) instead of taking another box.
- Real-map checks waiting on thumbsrv (stopped, CS2 content lock): `/modelrn` served by the running server (only the
  CLI was run, on models/cs_italy/crate/italy_wood_crate_1.vmdl and the italy bikeshop sign), a Nav Preview run on
  cache_zoo / train_zoo through `prepare` (models load, which reasons stop the run), the p95 of `prepare`'s model parse.
