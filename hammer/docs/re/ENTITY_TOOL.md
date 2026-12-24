# Entity tool (CToolEntity, Shift+E, tool id 6)

Reversed from hammer.dll **20261112** (Ghidra / ReVa). `tools/re/fnmap.py hammer_20261124.dll hammer_20261112.dll`
puts every function below at the **same address in 20261124** ("fn-same"); only the vtables moved. Names are in
`tools/re/names/manual_entity_tool.json`. Tags: [D] read in the decompile or disassembly. No [I] or [O] is left.

| object | 20261112 | 20261124 |
|---|---|---|
| CToolEntity vtable | 0x181e36138 | 0x181e36158 |
| CBaseTool3D vtable | 0x181de1b58 | 0x181de1b78 |
| IToolRenderCallbacks vtable (tool +0x10) | 0x181e36100 | 0x181e36120 |
| every function in this file | address as given | same address |

## 1. Object

CreateTools 0x180337900 allocates 0x178 bytes, runs the CBaseTool3D constructor 0x1800cfef0, sets the three vtables,
`+0x95 = 1` (no point), `+0x160 = 0`, `+0x170 = 0` (panel), then registers it as tool 6 [D].

| offset | meaning |
|---|---|
| +0x95 | no pending point (base getter vf 0x88; ClearSelection vf 0x90 sets it and invalidates) |
| +0x128 | drag delta |
| +0x134 | drag start (ray ∩ drag plane) |
| +0x140 | dragging (base getter vf 0x80) |
| +0x141 / +0x143 | press flags (written by press / release, read by nothing in the tool) |
| +0x148 / +0x158 | mouse at press / release |
| +0xf8 / +0x104 / +0x110 / +0x11c | drag plane: origin, normal f, axis l, axis u |
| +0x160 | the pending point |
| +0x170 | the panel CQToolEntityUI |

## 2. Overrides [D]

| slot | address | what |
|---|---|---|
| vf5 | 0x1803260b0 | descriptor; FUN_180326120 builds context `ToolEntity` |
| vf9 | 0x180327010 | Init: panel CQToolEntityUI 0x18027ece0 into +0x170, +0x94 = 0 |
| vf10 | 0x1803270e0 | deleteLater of the panel |
| vf14 / vf15 | 0x180328c80 / 0x180328d20 | show / hide the panel |
| vf51 | 0x180328e60 | cursor: QCursor(2) = Qt::CrossCursor |
| vf54 | 0x1802e1080 | snapping = setting XOR the ToggleSnapping modifier |
| vf59 | 0x180327110 | over the point: +0x95 == 0 and \|cursor − projected point\| ≤ 8 px on both axes |
| vf60 | 0x180327220 | set delta: unchanged → return 0; store, invalidate; snapping → snap(point + delta) − point |
| vf61 | 0x1800d00b0 | point + delta |
| vf62 | 0x1803271a0 | end drag: param → point += delta, +0x95 = 0; then +0x140 = 0 |
| render vf2 | 0x180328990 | §7 |

There is no mouse-move override: base vf44 records the mouse and applies the 2 px drag threshold. Hover does nothing,
and there is no placement ghost in 3D [D].

## 3. DragCreatePoint [LMouse] — 2D views only (capture flags 1)

- Press 0x180327360: +0x148 = +0x158 = mouse, +0x141 = 1, +0x143 = 0. Only when view +0x84 ≤ 2:
  vf59 true → begin drag (FUN_180327600) of the existing point; else point = ScreenToWorkplane 0x180170f00, then
  CSnapContext → FUN_1808af860 = CWorkPlane::SnapPointToGrid with GetGridSize (1 without a document), **whatever
  the snapping toggle**; +0x95 = 0; begin drag [D].
- Begin drag FUN_180327600: GetWorkPlaneAxesForView(view, f, l, u, …, adjust 0); plane origin = f·dot(point, f),
  normal f, axes l, u; delta = 0; start = FUN_1800d0360 (view vf 0x40 segment ∩ plane; denominator exactly 0 →
  (0,0,0)); +0x140 = 1; invalidate [D].
- Drag 0x1803278d0: base vf44, then if dragging vf60(ray ∩ plane − start) [D].
- Release 0x180327800: +0x158 = mouse; +0x141 = +0x143 = 0; dragging → vf62(1) [D].
- Snap FUN_1800d0100(plane, p, out, snap): snap 0 projects p onto the plane. Snap 1: (p − origin) in the (l, u, f)
  basis by FUN_180939c80 (rows l, u, f inverted by 0x180c00210; singular → (0,0,0)); the l and u coordinates are
  rounded with rintf 0x1815a17a0 (current rounding mode: half to even) to the grid; out = origin + l·a + u·b [D].

## 4. TraceAndCreate [LMouse] / TraceAndCreateOriented [Alt+LMouse] — 3D views only

Cmd 0x180327b60(arg 0 / 1), Execute phase [D]:
1. The view under the cursor (view list +0x58/+0x60, vf 0x18); nothing when view +0x84 < 3.
2. Trace view vf 0x70 (flags 0x80) → point and normal. On a miss FUN_1808b0750(snap context, ray start, end):
   direction = normalize(end − start); t = FUN_180c37d00 against the work plane (normal wp.z, distance
   dot(wp.z, wp.origin)), t = 0 when parallel; point = SnapPointToGrid(start + dir·t, grid) (always), normal = wp.z;
   **fails (nothing is made) when t < 0 or t > |end − start|**.
3. If vf54 (snapping): n = normalize(normal), d = dot(point, n); FUN_1808afd30(ctx, point, (n, d), 1) — the grid
   line / plane crossing snap (clipper/tool-plane.ts `snapOnPlane`, no 0.01 rounding).
4. Class = the combo's current item data.
5. Orientation: FGD metadata `entity_tool_set_orientation` (FUN_1813ed540 present → FUN_1813ef2a0 GetBool) decides;
   without it no orientation when the name starts with `logic_` or `math_` (V_stristr_fast == the name start,
   case-blind); else orient. CS2: `entity_tool_set_orientation false` on snd_opvar_set_aabb, snd_opvar_set_obb,
   visibility_hint.
6. Orient: arg 0 → FUN_180924bb0(work plane) (planeAngles); arg 1 → FUN_1809392b0(normal, wp.x, wp.z): Z = n,
   b = −wp.z, or wp.x when |dot(b, n)| > 0.99; Y = normalize(n × b); X = normalize(Y × n); MatrixAngles([X Y Z]).
   (Asset drop's dropAngles uses a different reference; not changed here.) No orientation → angles 0.
7. CreateEntity(class, point, angles, normal).

## 5. Create [Enter, NumEnter] / CancelCreate [Esc] / ToggleSnapping [Ctrl]

- Create 0x180328d50: +0x95 → QApplication::beep; else CreateEntity(class, +0x160, angles 0, normal null). The point
  stays [D].
- CancelCreate 0x180327ad0: +0x95 → SetActiveTool(g_SelectionModeToToolId[mode], 0, 0, 1); else +0x95 = 1 [D].
- ToggleSnapping: no callbacks, a modifier read by vf54 [D].

## 6. CreateEntity 0x180328730

1. Class non-null → undo "New Entity" [D].
2. CMapDoc::CreateEntity 0x18087f700(doc, class, origin, angles): MapNodeFactory_ForGDClassType 0x18099cfa0 (filled
   only by CMapPath 10, CMapCable 12, CMapNavLink 13, CMapChoreoAnchor 14; every mask-1 class falls back to
   CMapEntity), vf 0x350 origin / angles, SetClass, add to the world 0x1808794d0, record the creation [D].
3. Normal non-null and FUN_18089b2d0 (node +0x1820) == 0 → FUN_18089a460 surface offset [D].
   - +0x1820 is written by CreateHelpers 0x1808991e0 (0x18089a015): 1 when it made the **default ±8**
     CAlignedBoxHelper (no FGD `size`, no created helper whose vf 0x160 is true, class type 3), 0 otherwise;
     cleared by 0x18089b3a0 [D].
   - Offset: B = node +0x14c (FUN_180864de0; the node bounds update 0x18085eb20 adds DAT_181dced00 (0,0,0) when it is
     invalid, so an empty box is the zero box), M = node transform (vf 0xa0). Six points M·(mins.x,0,0),
     M·(0,mins.y,0), M·(0,0,mins.z), M·(maxs.x,0,0), M·(0,maxs.y,0), M·(0,0,maxs.z); n = normalize(normal),
     d0 = dot(n, O), best = 0; each point with dot(p, n) − d0 < best becomes best, offset = O − p; SetOrigin(O + offset).
4. Metadata `default_pitch` / `default_yaw` (FUN_1813ef6d0 float, default = the current angle) → SetAngles. CS2:
   light_environment 45/45, light_omni2 pitch 90 [D].
5. Metadata `create_entity` → ApplyCreateEntityMetadata 0x1803280b0 (§6.3) [D].
6. Random Yaw → yaw = RandomInt(−180, 180) [D].
7. Select (FUN_180890cb0 → FUN_1808a2f10(sel, node, 1, 1)); invalidate [D].

### 6.3 create_entity (dead in CS2 data)

Keys: `class_name`, `subclass_name`, `target_field_name`, `entity_name`, `offset` (vec3), `is_parent` (bool),
`path_node_count` (int, default 1). Companion at origin + offset: a path class (GD type 10) → a CMapPath (vf 0x860
SetClass, vf 0x88 origin) plus `path_node_count` nodes (vf 0x898) stepping by offset; otherwise CMapDoc::CreateEntity
(angles 0). `entity_name` → unique name (CMapWorld 0x18092c640: the name without trailing digits, FUN_1805ca0a0,
then "%s%d" with an increasing number until unused) set as name and targetname; `target_field_name` on the new
entity = that name; `subclass_name` key on the companion; `is_parent` → companion vf 0x1c8(entity); else the two are
selected, GroupSelection (FUN_1808895c0) runs, and the selection is restored [D]. **No CS2 FGD class has
`create_entity`**, so the browser does not port it (nothing would ever reach it).

## 7. Render 0x180328990 [D]

- Point = +0x160, plus the delta while dragging (vf 0x1e8); nothing when not dragging and +0x95.
- Pass 4, ortho view only (FUN_18141e220: camera +0x68 == −1): colour 0xff4bff23 = RGB(35, 255, 75),
  FUN_181411500(ctx, p, p, 0, 6) → a 2D rectangle ±6 px around the projected point, outline (fill 0).
- Pass 5, every view: colour 0xff00ff00; three lines through the point along work plane X (+0xc), Y (+0x18) and
  normal (+0xa4), each ±L, L = DAT_1824d7460 = MaxCoord·2·1.7320508 = 56755.84 (FUN_18097d610).
- State: a fresh CToolRenderContext (0x18140e900): render state FUN_181440ce0(0) = fill_vertex_color, depth tested
  and written, line width 0 (1 px), empty mode stack; line 0x181415c20 uses that state.

## 8. Panel CQToolEntityUI 0x18027ece0 [D]

- Spacing 32; "Entity Class:" + CQEntityClassComboBox (mask 1, minimum contents 20, 20 visible, completer 20) +
  stretch; spacing 8; Random Yaw (Qt::NoFocus); spacing 8; the groups layout; stretch.
- Populate 0x1801b9830: type filter (1 base dropped; 5 solid with bit 1; 4, 6, 7, 8, 9, 0xd, 0xe with bit 0; 10 bit 2;
  11 bit 3; 12 bit 4), case-blind sort, cleared, the recent list (+0x78/+0x80) first, then the classes.
  - Populate(0) re-selects the previous class; Populate(1) selects the first listed class equal to any of the
    default point (0x180847820), solid (0x180847840) or path (0x180847800) entity settings; no match → item 0.
  - **The recent list is never filled** in this build (only the constructor, the destructor 0x1801b9700 and
    Populate touch it), so there are no recent classes. Verified for all three combos (entity tool, path tool,
    Object Properties): [I_CLOSED_G21_BACKUPS.md](I_CLOSED_G21_BACKUPS.md) §1.
- Events: EventGameConfigChange → Populate(0) and the group buttons rebuilt; EventDefaultEntityChange (fired by the
  setters 0x18084b420 / 0x18084b4f0 / 0x18084b5c0 only when the stored value changes, FUN_180842f70) → Populate(1).
- OnEntityButtonPressed (qt_metacall 0x180084910): findText(name, MatchFixedString), set when found. A solid class is
  never listed (mask 1), so **brush-entity classes cannot be placed with this tool**.

## 9. Undo names

Only "New Entity". The pending point and its drag are tool state; no undo record [D].

## 10. Port map

| Hammer | browser |
|---|---|
| tool state (+0x95, +0x160, drag) | `web/src/features/entity-tool/entity-tool-state.ts` (`ET`, no editor-store writes) |
| §3 drag plane, snap, rintf; §4 miss, orientation, oriented angles; §6 surface offset | `entity-tool/entity-tool-math.ts` |
| press / drag / release, TraceAndCreate(Oriented), Create, CancelCreate, vf59 | `entity-tool/entity-tool.ts` |
| bindings, vf54, vf51 cursor | `entity-tool/entity-tool-commands.ts` (called from `app/register-commands.ts`) |
| CreateEntity (node append + edit trail + shared undo record), +0x1820, default pitch/yaw, Random Yaw | `entity-tool/entity-create.ts` |
| render vf2 | `entity-tool/components/EntityToolOverlay.tsx` — **not mounted yet**: it needs `<EntityToolOverlay />` in `viewport/components/Scene.tsx` (a 2-line hunk, left to the merge because another agent owns Scene.tsx) |
| Populate(1), EventDefaultEntityChange | `entity-tool/default-entity-class.ts`, hook in `options/options-state.ts` |
| panel | `tools/components/EntityToolPanel.tsx` + `entities/components/ClassCombo.tsx` (`classes` = mask-1 list) |

Replaced: `viewport/commands/entity-commands.ts` (TraceAndCreate only, `v.hit` + grid snap in every view) and
`entities/create-entity.ts` (`edit()`, no normal / orientation / offset).

## 11. Op cost (cache_zoo, headless Edge, own vite, 1600×1000)

See the table at the end of this file (§12); every op is one store write (append + edit trail + shared record), the
trace raycasts only map-node meshes (`nodeMeshHits` through `ViewCtl.trace`), a hover tick does no work, and a
drag tick writes three numbers into `ET` and redraws the views (no store write, no allocation in the overlay).

## 12. p95 pass (cache_zoo, 2026-12-11)

Headless Edge (one slot), own vite :5201 from the worktree, dev build, 1600×1000, layout 3D + Top. An "op" runs from the
input event to the second rAF after the store change, so it includes the frame that draws the result.

| op | n | median ms | p95 ms | max ms |
|---|---|---|---|---|
| hover tick in 3D (pointermove handlers) | 60 | 0.6 | 1.0 | 5.1 |
| Alt+click create (TraceAndCreateOriented) | 21 | 41.7 | 48.9 | 149.7 (first: model programs) |
| click create (TraceAndCreate) | 25 | 36.1 | 46.2 | 48.8 |
| 2D drag tick (DragCreatePoint) | 175 | 1.8 | 2.5 | 3.2 |
| Enter create in 2D (Create) | 30 | 83.1 | 164.6 | 183.3 |
| undo "New Entity" | 25 | 34.9 | 46.3 | 46.5 |
| redo | 25 | 35.7 | 47.6 | 47.9 |

Enter create costs more than a click because a profile of it is mostly React dev-mode element creation
(`jsxDEV`), EditorModel and first-use shader work (std140 layout, program info logs) for the model drawn in both
views. The tool's own code does not show in the profile; `nodeMeshHits` is about 1 ms per click. 4 of the 25
Alt+clicks hit no surface and their work-plane miss fails (t < 0), so they make nothing, as in Hammer.
