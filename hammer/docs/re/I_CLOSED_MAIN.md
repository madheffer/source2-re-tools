# [I] items closed by the main session (goal: 100 [I] items, 2026-12-11)

One line per item: doc, item, addresses, port change, test.

1. OVERLAYS_NAV_DETAIL §1.5 step 4: corner score FUN_180d21a10 = (1 − |cos|)·|a|²·|b|², loop keeps old on <=, map
   (p − p_k)·gu + uv_k, failed fit defaults (1,0,0)/(0,1,0) (0x180d21cd0, 0x180d1de50). Port changed (overlay-uv.ts
   used the sine). Test overlay-uv.test.ts.
2. OVERLAYS_NAV_DETAIL §1.5 step 3: triangles = FUN_180d22840 (0x180bfb320 + 0x180d25020, polygon +0x3d0), test
   FUN_180bf9180 area ratios |1 − Σ| < 0.001; < 3 corners → (p.x, p.y). Port changed (fan + signed weights, (0,0)).
   Test overlay-uv.test.ts.
3. OVERLAYS_NAV_DETAIL §1.5 step 2: FUN_180c39070 inverse bilinear (+ FUN_180c398f0, FUN_180c37d90, FUN_18009f970)
   and FUN_180c39aa0 blend. Port changed (own solver) → lib/mesh/point-in-quad.ts, bit-exact vs 400 unicorn runs.
   Test point-in-quad.test.ts, overlay-uv.test.ts.
4. OVERLAYS_NAV_DETAIL §1.4: FUN_180d23780 convex test sign (−cross·N, collinear first corner negative) and its
   normal (Newell 0x180bfb320). Port changed (polygon-clip.ts isConvex). Test overlay-uv.test.ts.
5. OVERLAYS_NAV_DETAIL §1.4: FUN_180d20f40 concave clip per triangle of FUN_180d22840's triangulation (was a fan
   [I] in overlay-projection.ts). Port changed. Test overlay-uv.test.ts (trianglesOf shared with step 3).
6. HELPERS_LIGHTS §2.x arc range mode-4 lines: csgo_tools_wireframe has no alpha test (pixel program s0_d0, no
   discard) and blending off → the 0x20 alpha has no effect. Already matched. Test arc-range-helper.test.ts.
7. DISPLACEMENT_TERRAIN terrain tool Deactivate 0x1803b7bd0 = enable(+0x178, 0) only (disassembly). No port side
   (terrain tool not in the browser), so doc-only.
8. OVERLAYS_NAV_DETAIL §1.6 Overlay Shapes wireframe = the node's own polymesh edges (FUN_1808f9be0 → 0x1808f94c0,
   gate +0x520 > 0). Already matched. Test overlay-shapes.test.ts.
9. WORKPLANE CMapWorkplaneMarker attribute order: reorientCamera after the transform block (vf29 0x180a94e80 →
   0x180861b30, 0x180a95c40). Port changed (save.ts). Test marker-io.test.ts.
10. CMapPathLocator pathParameter place: vf29 0x180b70b40 = CMapNode embedded set, then 0x180b71340 (string lea
    0x180b71514). Already matched. Test locator-data.test.ts.
11. CMapSmartProp element: the full AddToolAttrs list after the transform block with ctor 0x1809c2ad0 defaults (was:
    only smartPropFilename, before the block). Port changed (smart-prop-element.ts); test. nodeData stays [I].
12. SAVED_CAMERAS view type written as int: embedded enum properties are ints (CMapSmartProp enums, 1219 corpus
    elements, same embedded-property path). Already matched (saved-camera.test.ts round-trips it).
13. DISPLACEMENT_TERRAIN: CS2 ships no vmap with terrain elements (corpus scan, 0 CMapTerrain* elements). Doc-only
    (strict parity: terrain tool absent).
14. DISPLACEMENT_TERRAIN: terrain class factories register in CRT initializers with no game check (5 initializers
    disassembled). Doc-only.
15. ENTITIES clipboard LoadKV3 missing members: null KV type 1 (initializer 0x18006c7d0) → "" / 0 / 0.0 / false per
    converter. Already matched. Test io-clipboard.test.ts.
16. MESH bridge preview without depth test: mode 4 (flags 0x11, 0x10 = no Z test) before layer 0xc. Already
    matched; ported the render-mode table 0x181a3e230 to config/render-modes.ts with a test.
17. TOOLBAR cordon draw: 0x18140eba0 is the pick target (not a label); modes 0xb / 0x1f from the table; the second
    pass is pick geometry. Port CordonBox draws no label and no width-8 outline (matched).
18. TOOLBAR model-animation byte default 0: zero-filled .data tail, only writer the toggle.
19. TOOLBAR nav flags per document, defaults 0 / 1: CMapDoc ctor 0x180876760 dword 0x10000 at +0xa5a. Port matched.
20. COLLISION entity exception: +0x1f8 = direct `children`; the port kept non-solid materials for any mesh under
    any entity. Fixed (entityKeepsNonSolid, entitiesWithMeshChild once per node array); test.
21. ENTITIES line-helper pick parameter 2.0 = line width (setter 0x18141ff20, ctx+0xc0, flag 0x100 on wire modes).
    Pick ported: LineHelperPick (width 2, pick layer,
    segNodes by faceIndex in ViewController); test.
22. ENTITIES TieToEntity ExpandGroups recursion confirmed (0x180878c20 calls itself per child). Port matched;
    extracted expandTieGroups with a nested-group test.
23. ENTITIES RemoveNode flag bits 1 / 2 / 4 / 8 read (Ghidra 0x18088efb0). Cascade ported (tieRemovals: emptied untargeted
    groups and solid entities above go too); test.
24. APP hit-result comparator: priority, class, distance (re-read 0x18017ecf0; matches SELECTION.md §4.1).
25. APP 0x1821b6968 = g_pDataModel (file value 0x1824bbdc0, RTTI CDataModel vtable 0x1816c4648).
26. TOOLBAR ActiveInstanceOverlay stencil GREATER direction: API definition (ref FUNC stored). Port matched.
27. TOOLBAR CS2 NavMarkupEntity = func_nav_markup (gameinfo.gi line 748).
28. TOOLBAR bakeresource users from game/core/lights.fgd (env_cubemap / _box added; func_combined_light_probe_volume absent in CS2).
29. CUT_TOOL width at the cut preview lines: fresh context zeroes ctx+0xc0 (0x18140e9c5).
30. CUT_TOOL fallback work plane static: zero (zero-filled, only the guarded ctor and readers touch it).
31. TOOLBAR default work plane = identity, set in CMapDocSession ctor (FromOriginAxes at 0x180163219).
32. TOOLBAR baked-shadow trigger view: mode 9 GPU modes with +0x90 = 2 = Rtx_PreviewLighting (bindings + 0x180177f10).
33. TOOLBAR collision draw: modes 5 / 0x1a (not layers); debug lines mode 5 (biased) and mode 4 (no Z test). Port fixed (CollisionModels lines); test.
34. TOOLBAR transform-space event refresh 0x1808a0260: redraws the selected nodes and their dependents (doc).
35. TOOLBAR ToggleCordoning not undoable: datamodel undo disabled (0x1805d0250 gate; Open items). Port matched.
36. TOOLBAR Cordon Name embedded property = node name (getter +0x18, setter SetName). Ported the missing Object Properties row; test.
37. TOOLBAR local gizmo axes: vf 0xa0 = CMapPoint::GetLocalTransform (origin + own angles, no parent). Doc corrected; port matched.
38. TOOLBAR mesh gizmo vf9 bounds: two contiguous {min,max} boxes (work plane +0x30, frame +0x38) at call 0x1800b62da.
39. TOOLBAR gizmo single-node bounds = node local box +0x14c/+0x158 (GetBounds, 0x18085eb20).
40. TOOLBAR selection-set cached box +0x60/+0x6c = union of node +0x134 world boxes (vf44 → vf93 0x1809338b0).
41. TOOLBAR world+0x2e15 = tile-editor world: writers ctor 0x180925a50 and leaf setter 0x18092f910 (caller CMapTileObject::vf6 0x180b4178c); 0 tile objects in corpus; port = 0.
42. TOOLBAR baked shadow channels = 4: FUN_180a3ccd0 free mask 0x01010101, slot < 4, else −1 (red). Port matched (shadow-assignment.ts).
43. HELPERS_LIGHTS shadow work-list sort above 32 lights: FUN_180a36bd0 = MSVC std::sort; ported lib/tier0/msvc-sort.ts, bit-exact vs unicorn (600 inputs); shadow-assignment uses it. Test msvc-sort.test.ts + vectors.
44. HELPERS_LIGHTS / light-overlap [I] outline box: Hammer's box is the light's precomputed OBB (precomputedfieldsvalid keys), which also gates the shadow overlap graph (FUN_180c0d070 / FUN_180c0c1e0), and the builders' own spheres (origin+radius; centroid+max). Ported light-obb.ts + light-obb-sat.ts bit-exact vs unicorn (6700 cases); assignment, spheres and overlay fixed. Tests light-obb.test.ts, shadow-obb.test.ts.
45. TOOLBAR checked transform-space button click flips: builder 0x1801c4720 (command action per row, exclusive QActionGroup ids 0/1) + Qt5Widgets 5.15.2 QAction::activate emits triggered(true) for the checked exclusive action. Port matched (press).
46. TOOLBAR UV Set All: 0x1808e6c60 → 0x180ccae10 (channels 0/1 present) / 0x180ccc220; reads uvSet<2?uvSet:0 (0x1802567e0). Port matched (uv-channels.ts, tested).
47. TOOLBAR ForceLightsOn listeners: EventForceLightsOnChange_t → doc 0x18013ea50 (entities vf 0x200, views 0x900) + menu check 0x1801c5640. Port reactive selectors match.
48. TOOLBAR/WORKPLANE SetWorkPlane re-centre: active set (by mode) not empty → bounds centre (0x18089f310 → vf 0x158 → FUN_18086d750, float32), else plane origin. FIXED: port used object boxes (origin±size/2) only; now activeSetBounds (selection-centre.ts, test).
49. TOOLBAR nav flags readers: IsNodeVisible 0x180891cd0 bits 0x80/0x100; nav tool vf21/vf26 hold Markup. FIXED: port lacked the tool's force-on/restore of Markup (nav-doc-flags.ts navToolChanged, test).
50. TOOLBAR FUN_180140590: visibility pass 0x180894aa0 → 0x180894ca0 (IsNodeVisible) + redraw; the per-node loop is CMapDotaTileGrid only (none in CS2). Port reactive filter matches.
51. TOOLBAR ShowMeshSubdivision rebuild: EventShowMeshSubdivisionChange_t → doc 0x1801480b0 (every CMapMesh vf 0x760(1)) + menu 0x1801c5550. Port MeshNode selector matches.
52. TOOLBAR ShowParticles vf43 classes: RTTI → CParticleHelper / CEnvParticleGlowHelper / CParticleRopeHelper. Port MapParticles hides all three.
53. TOOLBAR AnimateModels sequence choice: already traced (MAP_PARTICLES_ANIMATION.md, CModelHelper::vf15 / SetAnimation 0x181439910); port sequence-choice.ts tested. Stale marker removed.
54. TOOLBAR LPV sample grid owner: client.dll 0x1802823a0 stores show_lpv_sample_grid at +0x6a with the probe-volume keys (game client draws it). Inference settled; port gap logged as [O] (grid draw not ported).
55. SELECTION §9.1 LMouse release order: release loop 0x18130f260 ends in begin order; a drag move drops the other held click commands (0x18130cc70 → 0x181312310, phase 7). FIXED: port lacked the drop (lib/keybind/drag-drop.ts, test).
56. SELECTION §9.5 tool+0x108: CBaseSelectionTool::vf29 cycles pick candidates every 500 ms while the click is held; held phase 4 = bind manager timer (ctor 0x181305ad0 / vf2 0x181310ddb, 0.2 s). Port gap logged [O] (no held timer; click/PgUp wiring on unmerged branch claude/beautiful-merkle-3c7aee). §9.6 and §9.9 were stale (settled earlier).
57. ENTITIES point helper hit square: 0x181415550 pick quad (size+size)² via 0x18141eb70 in mode 0x1f, size 10 → 20 px. Port PointHandles 2·10 px matches.
58. ENTITIES renderable refresh 'returns 4': list kind 4 = '%s View ScreenSpace' scene world (list ctor 0x1814482e0, kinds 0-7 named in 0x181442ff8 / 0x1814421f0); 0x1800ba410 is a folded +8 getter.
59. ENTITIES iconsprite '+0xc0 NaN size': +0xc0 is the vertex tint Color, init 0xffffffff (white = NaN as float), vf15 writes the tintKey colour; size is +0xb4 from SetMaterialByName. Port icon-sprites.ts already matches.
60. ENTITIES unregistered FGD helpers (cylinder/keyframe/animator): absent from all 194 Register calls; Create returns 0 and warns once per name in mode 3 (seen list 0x1824c72d0); CMapDocSession builds its CMapDoc with mode 3.
61. ENTITIES vf82 game-data test: CMapMesh::vf82 IsKindOf CMapGameDataNode (7 classes by RTTI); PORT FIX auto-material.ts kept clearing the override under a plain group, now unchanged there; test.
62. ENTITIES SelectAndGotoEntity prefab context + report scope walk (0x1808607c0, vf171 0x180853990 / 0x18098c650, Map Name file#id path): PORTED entity-report-collect.ts + report-goto.ts, tests, browser check (instance open/close via double-click).
63. ENTITIES I/O element slots vf125/126/127 roles: CMapDoc slot 0 (mapVersion 400, vf125 on roots = pre-save), slot 1 (vf126 = post-save), load setup 0x18088bf20 (vf127 = post-load); CMapNode::vf126 recurses.
64. ENTITIES relayed pulse IO '(from ...)': 0x180928800 builds origin-2 copies (plugType 4, desc + origin entity name, relay_origin_entity, pulse params). Port gap [O]: relayed pulse I/O not ported.
65. MESH IsFaceShapeValid / polygon triangulation port note: the port ran a double-precision copy of 0x180d25020; now the float-exact one (mesh-import/polygon-triangulate.ts) for every caller. PORT FIX + allocation-free PointInTriangle (perf back to within 5%); regression test.
66. MESH wrap-face fit port notes: 0x180cc3290 order settled (head of each half-edge from the first); singular frame = 0x180c00210 pivot <= 1e-6 → fail. PORT: lib/mesh/uv-gradients.ts (0x180d1de50 + 0x180c00210 in float) replaces the cross-product inverses in wrap-face-textures and face-uv-fit; tests.
67. MESH ClipFacesByPlane: which half of SplitFace is new — derived [D] from SplitFace's h0 rule (CUT_TOOL §2.2) and L = n × fn: the kept face is the d > 0 side; port matches.
68. MESH chain classifier code 4: read 0x180c9b450 (Ghidra 20261112): bVar3 = succ(twin(succ(h))) != twin(h) at a step whose successor is not twin(h); port bridge-chains.ts classifyChain matches.
69. MESH face texture: spin boxes after the Scale dialog — port showed new values; now as Hammer (redisplay only on refresh 0x180256a10; a box keeps its own value). PORT FIX, checked in the app.
70. MAP_PARTICLES rope: curve length FUN_180823a10 (was a 64-step polyline guess), FUN_180313770 points, lerp, sRGB both ways 0x180bfdbe0/0x180bfdda0, ctor defaults — all read and ported in float (lib/mathlib). Residual [O]: V_powf (tier0 not on disk), path-local transform order.
71. COLLISION props: instance flag bit 5 traced (FUN_1807e9920: not editormodel / editorobject); PORT FIX: editor-object model helpers no longer draw collision.
72. COLLISION_SUBDIV_UV UV-set readers: all re-read, same channel block (editChannels). PORT FIX: vertex Weld UVs records no undo entry (Hammer opens none; MarkElement only marks modified); Weld UVs moved from edit() to editNodes (no whole-document copy).
73. COLLISION_SUBDIV_UV mesh display [I] (hover mesh, node+0x380&2, ctx override): PORT FIXES: sticky hover mesh (hover-mesh.ts), deformer override wire 0x80c0c0c0 + no points, 2D flag-2 points; +0x380 bit 2 unreachable in CS2. Also active-deformer.ts stale gate [I] removed (DEFORMERS.md §2 had it [D]).
74. MESH.md 'Open [port]' (edgeFlags through EditMesh ops, subdivision normals reading flags): both already ported (edit-mesh-full.ts splitEdge/splitFaceAt, subdivision-normals.ts step 5); note corrected. The non-uniform-scale normals [I] stays open (needs the shader's normal transform).
75. deformer-scope.ts [I] (Activate/Deactivate Deformer descriptions, toggle without record): already [D] in DEFORMERS.md §2 (GetName 0x1809dbd80); code matches, marker replaced.
76. DEFORMERS §7 creation bounds [I]: PORT FIX: non-mesh nodes give their local box (+0x14c, FUN_18085eb20: children in frame + helper local boxes) through their frame (vf91 0x180850ec0), selection set unions selected nodes only; shared helpers/node-local-box.ts (also pivot-points.ts).
77. map-check-rules.ts [I] ('!' targets taken as resolved for Invalid Output): PORT FIX per 0x180aaa530: only the five special names pass (!self from a prefab needs AllowsSelfTarget), other names are looked up and every match must have the input (vf 0x830); prefabRuntimeEntity now loaded from the vmap. map-check-outputs.ts.
78. io-targets.ts approximation ('prefabs are not modelled, !self allowed'): I/O pane now applies EntityIO_IsSelfTargetAllowed 0x180aaac10 (self-target.ts, shared with map-check-outputs.ts); a refused !self is looked up as a name (IsTargetResolvable 0x180aab730).
79. edit-box.ts [I] (double compare, 'float noise Hammer does not see'): PORT FIX: FUN_180101df0 arithmetic in float (angleMatrixF 0x180bf51f0, MatrixInvertTR 0x180bfa9b0, transform 0x180bfcfe0; centre = (M·hi + M·lo)·0.5) and per-component float compares against the keys' floats (+0xe8/+0xf4/+0x100), read from the disassembly.
80. edit-box key text: FUN_18086b9c0 formats the vector with sprintf "%%f %%f %%f" (6 decimals); the port's trimmed fmt replaced in edit-box writes. Checked in the app with snd_event_alignedbox (box_oriented), ~5 us per tick.
81. box-fades applyFade: FUN_180101df0 fade branch (+0x110 = 1) read from the disassembly: float point via the begin frame inverse, depth max(...,0), min(half); written every tick with no compare; edge_fades as %%f %%f %%f, else single_edge_fade via FUN_18086b760 (%%g, format 0x181de2030). Port had compared text and had no single-fade write.
82. helper-shapes.ts box colours [I] (wirebox): CAlignedBoxHelper factory 0x1807d1af0 / vf2 0x1807d1ea0 read: 'wirebox' keys are world points, 'wirebox_local' adds the origin, no rotation; FUN_1808655a0 colour, alpha 0xff, mode 3. Port had rotated _local and offset both.
83. map-check-rules.ts duplicates [I] (vf 0x4a8 'class, keys and mesh compared'): FUN_180bbad60 and the seven vf149 bodies read; port in map-check-duplicates.ts (parent skip, strict float sphere, per-class equality). Checked in the app: 18 copies flagged; whole map check 748 ms over 54k nodes.
84. map-check-store.ts checkedNodes [I] ('Visible parts = not hidden, not cordoned out'): 0x180acc940 → 0x180860300 flags 0x1d/0x3d read; pre-order walk skipping worlds, instance targets and (visible parts) nodes whose +0x370 visibility state is clear, with their subtrees; visibleTest split from selectableTest. Checked in the app.
85. SELECTION.md §9.5 [O] (Select's 4 / 6 / 7 state machine and the vf29 held-click cycling, 'needs the unmerged branch'): ported from the decompile (0x1800ce830, 0x1800cea30, 0x1800cea70, 0x1800ce930) in features/viewport/select-click.ts with the click / PgUp / PgDn wiring and BoxSelect's state gate; no merge needed. Tested; checked in the app (6 -> 15 -> 1 -> 6 while held).

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- 1: holds (0x180d21a10, 0x180d21cd0, 0x180d1de50).
- 2: holds for the steps of 0x180d21cd0; 0x180d211e0, 0x180bf9180, 0x180d22840 not read.
- 3: holds (0x180c39070, 0x180c398f0, 0x180c37d90, 0x180c39aa0). 4: holds (0x180d23780).
- 9: Hammer's order read (0x180a94e80, 0x180a95c40: reorientCamera after the embedded set); node-element.ts writes it there.
  Holds.
- 10: holds (0x180b70b40, 0x180b71340: float, 0..1, default 0, after the CMapNode set).
- 11: holds (0x1809c2ad0, 0x1809ce390); the nodeData part not read.
- 15: the null initializer holds (0x18006c7d0); the converters were not read.
- 20: holds (0x1808989a0: a solid class, or a visible direct child that is a mesh).
- 22: holds (0x180883b30). 23: **fixed** (0x18088efb0) with AGENT1 row 3, commit ec1db161.
- 24: holds (0x18017ecf0: higher priority, lower class, nearer).
- 34: holds (0x1808a0260). 40: holds (0x1809338b0, 0x180865690, 0x18085eb20).
- 41: the setter holds (0x18092f910); its caller and the constructor were not read.
- 42: holds (0x180a3ccd0). 43: holds for its use there; the sort 0x180a36bd0 itself not read.
- 44: the gate in the overlap graph holds (0x180a3c870); the boxes' builders and tests (0x180c0d070, 0x180c0c1e0) not read.
- 46: channel part holds (0x1808e6c60); 0x1802567e0 not read.
- 48: holds (0x180182dd0, 0x1808a0120, 0x18089f310, 0x18086d750).
- 49: holds (0x180891cd0, 0x1803431c0, 0x180343820, 0x180343940). 55: holds (0x18130cc70, 0x181312310).
- 50: holds (0x180894aa0, 0x180894ca0); 0x180140590 itself not read.
- 61: holds (0x1809a2100, 0x1809a1c00, 0x1808e7dc0). 66: holds (0x180d1de50, 0x180c00210, 0x180cc3290).
- 68: holds (0x180c9b450); 0x180caeff0 not read.
- 71: bit 5 (0x20) is set only without `editormodel` and `editorobject` (0x1807e9920), as the row says; the port's
  collision drawing was not opened.
- 76: holds (0x18085eb20, 0x180850ec0); the shared matrix helpers were not read for this row.
- 77: holds (0x180aaa530, 0x180bbb8b0, 0x180aa9670, 0x18099f890, 0x1809a04f0, 0x18099fac0, 0x1809a0240, 0x1809a0350,
  0x18099fa00, 0x18099a0d0). 78: holds (0x180aaac10, 0x18099a0d0); 0x180aab730 not read.
- 79, 80, 81: holds (0x180101df0, 0x18086b9c0, 0x18086b760); 0x180101550, 0x1801015e0 not compared.
- 82: holds (0x1807d1af0, 0x1807d1ea0, 0x1808655a0).
- 83: holds (0x180bbad60, 0x180897870, 0x1809ebb50, 0x1809a30f0, 0x1808fd5e0, 0x1808da9c0, 0x1808dfca0).
- 84: holds (0x180acc940, 0x180860300).
- 85: holds (0x1800ce830, 0x1800cea30, 0x1800cea70, 0x1800ce930); 0x1800cead0, 0x1800ceba0, 0x1800cecf0, 0x18016fd50 not
  read.
- Not checked: 5, 6, 7, 8, 12, 13, 14, 16 to 19, 21, 25 to 33, 35 to 39, 45, 47, 51 to 54, 56 to 60, 62, 63, 64, 65, 67, 69, 70, 72, 73, 74, 75.

## Independent check, 2026-12-24 (second reader)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted).

- 62: holds (0x1808607c0, 0x180853990, 0x18098c650, 0x18010f130, 0x18010ea80, 0x180890cd0, 0x180932710, 0x1808a3c70,
  0x1808a3cf0, 0x1800ae000, 0x1808a2f10, 0x180147140, the first part of 0x18010cfc0). When the node is not found Hammer
  clears the report list's selection; the port leaves it.
- 65: holds (0x180d25020, 0x180d25fa0, 0x180d21700, 0x180bf6790, 0x180bf5f00, 0x180bf6190, 0x180bfb320); 0x180d22c20 not read.
- 2: holds (0x180d211e0, 0x180bf9180, 0x180d22840, 0x180d21cd0). 5: holds (0x180d20f40).
- 6: holds (0x18009fe60, 0x1800a0a30, 0x18009fc10, 0x181416480, 0x181440ce0); the shader dump was not repeated.
- 7: holds (0x1803b7bd0, 0x1814209a0).
- 8: holds for the white wireframe (0x1808f9be0, 0x1808f94c0, 0x180b9ac90, 0x1808fd010); 0x1808faf20 not read. Beside it,
  **fixed**: a selected overlay's projection volume (0x180909290) is drawn twice, mode 3 at width 2, then mode 10 (dashed,
  no depth test); the port drew one thin depth-tested set (overlay-volume-lines.ts, commit "A selected overlay's projection
  volume ..."). The same text belongs in OVERLAYS_NAV_DETAIL.md §1.6, which other branches change. Fixed later the same day
  (`overlay-box-solids.ts`):
  - the box handle in a wireframe view (0x1808fd010, 0x181412b60 in mode 3) is 0xffd3ff61 = (97,255,211) when not selected;
    StaticOverlayNode.tsx draws MESH_2D_COLOR;
  - in a shaded view Hammer draws a solid cube (0x181418eb0, mode 0x1b) with materials/tools/static_overlay_helper.vmat
    (0x1824d3698, set in 0x1800536f0), and when selected a second one in mode 0x1c in the selection colour; the port draws
    only the box lines.
- 12: holds (0x180a638e0; the enum's type getter 0x18009db90 returns 1 = int, as the int property's does; float's 0x1800c60b0
  returns 3, string's 0x1800f4f90 0xb, bool's 0x180070e00 0). Port saved-camera.ts.
- 14: the conclusion holds, **the evidence named was wrong**: 0x180055ae0 (hammer_analytic_grid_transparent), 0x180055ed0
  (hammer_parallel_terrain_update) and 0x180057f80 (hammer_vis_opacity) register convars, 0x180056b80 fills a vertex format,
  0x1800567f0 sets up the axis helper model. The class names are referenced by 0x180055eb0 (CMapTerrain, disassembled:
  straight to the registration 0x180619940, no branch) and by code at 0x180055e4a (Element), 0x180055fca (Prefab),
  0x18005606a (Layer), 0x180056a8a (Feature), 0x180056afa, 0x180056b6a, 0x180056e9a, 0x180056f0a, 0x180056faa, 0x18005701a,
  0x18005831a, 0x18005835a, 0x1800583aa, 0x1800583da, 0x18005883a (seen as references only). DISPLACEMENT_TERRAIN.md
  has the correction.
- 16: **fixed**: mode 4 (table 0x181a3e230: 0x11, no depth test) covers all lines of 0x1802d9de0, also the normal, tangent and
  side-plane lines, which the port still depth-tested (BridgeOverlay.tsx). No automatic test: it is one JSX prop.
- 17: holds (0x180aa7300, 0x18140eba0, 0x18141ca40, 0x181413630, colours 0x1817c1f20 / 24); CordonBox.tsx.
- 18: holds (0x180123720, 0x18142e3e0, 0x181438ae0, references of 0x18273899c). 19: holds (0x180876760 line +0xa5a);
  nav-doc-flags.ts.
- 25: holds for the pointer (0x1821b6968 = 0x1824bbdc0). 27: holds (gameinfo.gi, now line 752). 28: holds (core/lights.fgd).
- 29: holds (0x18140e9c5). 31: holds (0x180163120, 0x180924b90, 0x180924ce0); the three vectors were not decoded.
- 32: holds (0x1801ec3a0, 0x180177f10 stores the index at view +0x90).
- 41: holds (0x180925a50 writes +0x2e15 = 0; the call at 0x180b4178c passes 1).
- 46: holds (0x1802567e0). 47: holds (0x18013ea50, 0x180886e90); the menu check 0x1801c5640 not read.
- 51: holds (0x1801480b0, 0x180867270). 57: holds (0x181415550, 0x18141eb70: half size 10 px); point-handle.ts.
- 70: holds (0x180823a10, 0x180313770, 0x180c17ec0, 0x180813ca0, 0x1801994a0, 0x1808260c0, 0x1808379c0, 0x180bfdda0);
  path-samples.ts, cubic-f32.ts, srgb-f32.ts. 0x1808260c0 reads pin_enabled with default 0, the port treats a missing key as
  1; SetClass fills the FGD default 1 on load, so it differs only after the key itself is removed.
  **Wrong, fixed** in d1dc6a67: a node without the key is not pinned (0x1808260c0 -> 0x1808379c0, V_atoi, default 0).
- 75: holds (0x1809dbd80; the Deactivate call 0x18088bd9d passes 0 = "Deformer"; the Activate call's argument not decoded).
- Started, no verdict: 35 (0x1805d0250 records undo only when CDataModel vf 0x208 says so; who turns it off was not read), 38
  (call 0x1800b62da only), 39 (the row's 0x18085eb10 is inside another function; 0x18085eb20 is probably meant), 64 (first
  part of 0x180928800), 69 (first part of 0x180256a10).
- Not checked: 13, 21, 26, 30, 33, 36, 37, 45, 52, 53, 54, 56, 58, 59, 60, 63, 67, 72, 73, 74; and 15, 43, 44, 71 are still open
  where the first reader left them.

## Independent check, 2026-12-24 (third pass, the rest)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted). This replaces the "Not checked" lines above.

- 21: holds (0x1807ded90, 0x1807df800: pick id, mode 3, width 2 around the lines; 0x18141ff20); LineHelperPick.tsx.
- 26: holds. The func numbers are 0-based NEVER, LESS, EQUAL, LESS_EQUAL, GREATER … (0x1801730f0 swaps 1 / 4 and 3 / 6 for a
  reversed depth); 0x180173260(layer, 2, 4) in 0x180173d60; selection-outline.ts tints stored < 2. The render-system DLL
  itself was not read.
- 30: holds: no instruction writes into 0x18677c960..0x18677ca10 (every rip-relative reference disassembled: loads and address
  loads), the constructor 0x180924b90 only zeroes, and the range lies past .data's raw end. The functions that take the
  address were not all read.
- 33: holds (0x1808f8940 whole: modes 5 and 0x1a, cyan width 2 in mode 5, red width 4 and magenta width 3 in mode 4; table
  0x181a3e230); CollisionModels.tsx.
- 35: holds (0x18014bf70, 0x180a6e530, 0x1805d0250, 0x1805c3530, 0x1805c0660, the call at 0x180126515).
- 36: holds (0x180aa7f30, 0x1800ccc00, 0x180aa86c0 = the node's vf 0xf8); the setter behind vf 0xf8 was not read.
- 37: holds (0x1809eb280, 0x180bf51f0); gizmo-frame.ts.
- 38: holds (0x1800b6020 whole).
- 39: holds; the address is 0x18085eb20 (0x18085eb10 is the 20261124 one). Read: 0x18085eb20, 0x180864df0, 0x1803a9f80. This
  branch's port still used 16 units about the origin for groups and entities; g27-all aa391bf5 (frame-box.ts) has it right.
- 45: holds for the bar (0x1801c4720, 0x18130af90); Qt's source was not read again.
- 52: holds (0x1807f5b60 in slot 43 of the three vtables and nowhere else; every caller of 0x180847af0).
- 53: holds (0x1807eb300, 0x1807e3eb0, 0x181439910, 0x1810bb7b0, 0x1810bbba0, 0x1810a9e20, the first part of 0x1807e9920).
- 54: holds (client_20261124 0x1802823a0).
- 56: holds (0x181305ad0 with its 0.2, 0x181310ca0, 0x1800ce930); select-click.ts.
- 58: holds (0x1814482e0, 0x1814421f0, 0x181442ff8, 0x1800ba410).
- 64: holds for the inputs; **note wrong for the outputs**: 0x180928800 gives a relayed input plugType 4 and a relayed output
  plugType 5 (ENTITIES.md §"origin" says 4 for both; other branches change that file).
- 69: holds for the row (0x180256a10, 0x180256660 and its callers, 0x18007e340 case 20 has no refresh). **One bug beside it, not
  fixed** (other branches change lib/mesh/texture-params.ts): the Shift Y box's "same value" test compares the other faces'
  shift **X** (+0xc) with the first face's shift Y (0x180256b27, 0x180256c46: one cvttss2si of +0xc against both). So with
  several faces Shift Y shows "--" unless their X offsets truncate to the first face's Y offset. Change in commonTexState:
  `shiftY: recs.every((t, i) => !i || Math.trunc(t.u[3]) === Math.trunc(f.v[3])) ? f.v[3] : null`.
- 59: holds for the field (0x1807d7320, 0x1807d7a30, 0x1807d7c40, 0x1807d7e40: +0xc0 is the vertex colour, +0xb4 the size). "Port
  already matches" was wrong in small things, **fixed** (icon-sprites.ts, icon-sprites.test.ts fails on the old code): the tint
  goes through HSV in float and back to truncated bytes (0x180bfbb90, 0x180bf9ae0), the value is read with sscanf "%d %d %d" as
  bytes (0x1808375d0, 0x18083a5f0), `materials/` is put in front of an `editor/` path only.
- 60: holds (0x18080c5f0 whole, 0x18085fed0, 0x1808991e0, 0x180163120 with mode 3 into 0x180876760; all 110 references to
  HelperRegistry_Register 0x18080c820 read with their name argument: none is cylinder, keyframe or animator). The "194 calls"
  of the note is not this build's number: 110 registrations, 110 names.
- 63: holds (0x18088d120, 0x18088c250, 0x18088bf20, 0x180852150 whole).
- 67: holds (0x180c9db20, 0x180d703e0, 0x180d70720, 0x180d6fc30, 0x180c8ce80; 0x180c8d5e0 read in its first part); clip-plane.ts and
  half-edge-split.ts take the same order, flags and h0 side.
- 72: the reader list holds (0x18036f4a0, 0x180395d70, 0x1808e6c60 read; every caller of 0x180ccae10 also calls 0x180ccc220). **The undo
  part was read wrong**: recording is on outside an undo / redo (IsRecording 0x18152ab40), and RecordState 0x18152aba0 without a
  BeginUndo puts the mesh into the newest undo group (0x18152b8c0, once per group), or opens a group without a name when the history
  is empty; there is no "closed" group. So Hammer's vertex Weld UVs is undone together with the entry before it. The port's
  `editNodes(null, …)` does the same through that entry's document, except with an empty history, where it cannot be undone.
  Fixed 2026-12-24 (weld-uv-commands.ts): with an empty history the weld opens a record without a name.
- 73: holds in the parts read: slot 62 of the three tools (0x180392360, 0x18036b020, 0x18037f200; 0x180392210 is the vertex pick, not
  the slot), vf23 0x1800b1f20, 0x1800b5dd0, 0x1800b3ae0; the override 0x18141d1f0, 0x18141e7e0, 0x1808a4610, 0x1809dcac0, 0x1808fa040;
  hover-mesh.ts, active-deformer.ts. Not read: who writes node +0x380. **Beside it, fixed 2026-12-24 (`viewport/component-pick.ts`)**: all three slots drop the component of a
  mesh under an active deformer (0x180925500) but keep the mesh as hover mesh; ViewController's `pickComp` (on other branches too)
  still returns the component, so the port lights and picks components on deformed meshes. Change: in Viewport's hover write
  `hover: null` for a key whose node passes underActiveDeformer (deformer-counts.ts), and hand that node to hoverMesh.
- 74: holds (0x180c8ce80 passes hB then hA as the row sources of AddEdge 0x180c92190 → listener 0x180ce1340; 0x180cff740 up to its
  two borders: flag bit 0 skips the border, bit 1 drops the cosine test); edit-mesh-full.ts, subdivision-normals.ts.
- 13: holds: the byte search over every .vmap under the game's content folder (445 files today) finds no `CMapTerrain` / `CTerrain`.
- 15: holds for missing members (0x1802072d0 whole, 0x18006c7d0, 0x1813ee3a0, 0x1813edba0, 0x180215940, 0x1802163a0, 0x180216690,
  0x1813efd40). **Fixed** beside it: a member of another type (param = 5, ioTargetType = 7, delay = "1.5") is converted, the port
  read "" / 0 (io-clipboard.ts; the new test in io-clipboard.test.ts fails on the old code).
- 43: holds: 0x180a36bd0 read up to its heap branch (32-element limit, insertion, predicate saturation then degree, heap), the
  partition part only through the vectors test.
- 44: holds (0x180a3c870 whole, 0x180a3ccd0 to the slot choice, 0x180c0d070, 0x180c0bea0; 0x180c0c1e0 in its first part, the rest
  through its vectors). The port compares the spheres in double, Hammer in float (a tie at the last bit only).
- 71: holds (0x1807e9920: 3, then bit 5 unless the helper is `editormodel` or has `editorobject`, which clears bits 0-1; its only
  caller 0x1807e46e0). The draw's test of the flag was not read.
