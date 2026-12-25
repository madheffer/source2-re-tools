# ModelDoc preview: pick / selection tools, manipulators, op mesh, trace-driven camera (RE)

modeldoc_editor.dll build 20261124 (Ghidra `/modeldoc_editor_20261124.dll`, ReVa :8081). Every address is in that
binary unless it says "hammer" (hammer.dll **20261124**; the Ghidra hammer program is 20261112, see memory "Ghidra
build mismatch") or another dll. [D] = decompiled and read, [O] = not read yet (the reason is given), [I] = not
recoverable from what was read (what was tried). Sizes: Ghidra body size where given as "size N", else the first PE
chunk (`.pdata`); split functions are larger than their first chunk.

"= hammer X" means byte-identical after masking relocations (pe_image.py `norm`, unique on both sides): the code is
the shared static library (toolframework / toolscene / mesh / parametric mesh ops) compiled into both dlls, so a
hammer port of X is a port of this function too.

Read in branch md-preview-tools-map (2026-12-16) for the 5-package port plan in §9. The existing preview port is
`web/src/features/modeldoc/{preview,hooks,components}`; the map editor's gizmo / camera / lasso ports in
`features/viewport`, `features/box-helper`, `lib/lasso`, `lib/mesh` are reusable where the code is shared (§10).

## 0. Map of the feature

```
session frame 0x180228410 (per frame)
  ├─ trace at the cursor, mask 0, all hits (0x180b4ae10 → 0x180b547d0)  ─────────── §3
  ├─ active tool (session +0xcf8[+0xcdc[+0xcd8]]) vf 0x78 hover(hits), vf 0x80 hovered node
  │    ├─ Tool_Selection (id 0)  select / box / lasso / gizmo drag / physics grab ── §2, §4
  │    ├─ Tool_Picker (id 1)     name picks, SCREEN_RAY, SCREEN_LASSO ──────────── §5
  │    └─ Tool_VertexAttachment (id 5)  Create Attachment From Vertex ─────────── §6
  └─ hovered node → session +0xce8, helper state bit 0x20 (0x18022f980 → helper vf)
bind manager (contexts Tool_Selection / Tool_Picker / Tool_VertexAttachment, Camera, ModelDocSceneWidget)
helpers (CModelDocHelper_*): draw (vf 0x88) incl. pick geometry under pick ids (mode 0x1f) ── §3.3
  └─ IToolManipulatorTarget → CToolManipulatorGizmo in the Selection tool's set (+0xd0) ── §4
mesh ops: op output mesh node +0xc0, component selection +0x2e0, evaluate chain ─────── §7
camera: pan trace, FocusCameraOnCursor, CameraLookAtSelection, fly keys, Z toggle ──────── §8
```

What the browser had before branch claude/md-preview-tools-70a5e8 (2026-12-18; what that branch ported is in §14): none of the tools; the selection is a node-id list (`modeldoc-store.ts` `selection`);
helpers draw (`ModelDocHelpers.tsx`, state 0x18022f980 in `md-helper-state.ts`, hover colours present but no hover);
no manipulation mode, no session settings toolbar, no gizmo; the pan trace returns null (`PreviewPane.tsx noTrace`);
the widget picks are disabled buttons; the node side of the two geometric picks is ported (`mesh-op-picks.ts`).

## 1. Tool host (session) [D]

- Tools are created by the session setup FUN_180224160 (vf 0x50 Init at 0x180224bc2 for each); array **session
  +0xcf8[id]** (8 bytes each, ids 0..5: +0xcf8 Selection, +0xd00 Picker, +0xd20 VertexAttachment).
- **Stack**: +0xcd8 index (< 2), +0xcdc[index] = active id (int). The active tool = `index < 2 && id < 6 ?
  +0xcf8[id] : null` (0x180228410).
- **SetActiveTool FUN_1802322a0(session, stackIdx, id)** (96 / Ghidra 302) [D]: id −1 → 0. stackIdx ≠ current →
  only +0xcdc[stackIdx] = id. Else when the id changes: write the slot **first**, old tool vf 0x60 (Deactivate); if a
  hovered helper is held (session +0xce8): clear the handle and refresh that helper's state
  (FUN_1805ec8d0(helper, FUN_18022f980(session, helper))); FUN_180a4b5c0(session+0xd30, tool) (the input manager's
  current tool = the bind target that gets the tool context); new tool vf 0x58 (Activate); FUN_180233400(session)
  (helper state refresh, 71 / Ghidra 1396, [D partial]); fire ModelDocEvent_ActiveToolChanged_t {old, new}
  (FUN_18023f640 on session+0xc0 and doc+8, only when session +0xb8 and session +0x108 < 1).
  BeginPick and the VertexAttachment entry inline the same body.
- **CBaseModelDocEditorTool** vtable 0x1813ee590 (20 slots; IBindTarget first): vf 0x28 GetDescriptor, vf 0x48 tool
  id, vf 0x50 Init (base 0x18020bbb0: +0x18 session, FUN_180b19ff0(+0x28, this+0x10, 0, scene widget +0x50 → +0x1820)
  registers the tool's IToolRenderCallbacks (+0x10) in the view's render registry, hidden), vf 0x58 Activate (base
  0x18020bc10: +0x20 = 1, FUN_180b1a550(+0x28, 1) shows the renderable), vf 0x60 Deactivate (0x18020bc20), vf 0x68
  (Selection: select hovered, below), vf 0x78 hover, vf 0x80 hovered node, vf 0x88 cursor, vf 0x90 IsPickable(node),
  vf 0x98 context menu items. Render iface at +0x10 (vtable 6 slots; slot 0x10 draws).
- **Per-frame hover**, session frame FUN_180228410 (1749) [D, hover part]: after the physics / game-preview updates
  and every helper's vf 0x80 (per-frame, list session +0xb68 / +0xb70): tool = active tool; hits = {} ; cursor =
  QCursor::pos mapped to the 3D widget (session +0x110 → +0x1e0 → +0x90); inside the widget rect and not
  FUN_180852b00(widget) (widget +0x102 = its camera controller's +0x12: a camera command has moved since its press, §14.23) → **0x180b4ae10(widget, cursor, mask 0, max −1, hits)**;
  then **tool vf 0x78(hits)** (always, also with no hits), hovered = tool vf 0x80; if hovered ≠ handle session +0xce8:
  store it, refresh the old and the new helper state (0x18022f980 sets bit 0x20 hovered for +0xce8). Then
  FUN_1805dfd00(doc, session +0xba4 ≠ 2) (doc updates allowed unless a gizmo drag runs without forced updates) and the
  error list rebuild when +0xba4 == 0.
- **Cursor**: the scene widget asks the active tool's vf 0x88: the preview widget's per-frame function
  0x180103c30 (call at 0x180103e07) calls QWidget::setCursor every frame with the result; null → a default QCursor.

## 2. Tool_Selection (CModelDocEditorTool_Selection) [D]

Vtables: main 0x1813f06d0 (20), IModelDocHelperListener @+0x90 0x1813f0688 (1 slot), render @+0x10 0x1813f0698.
Source `tools/modeldoc_editor/modeldoc_editor_tool_selection.cpp`.

### 2.1 Fields
+0x18 session; +0x20 active; +0x28 renderable registration (CLasso draw); +0x3c = 0x30; +0x90 helper listener
(+0x98 owner, +0xa0 / +0xb0 / +0xb8 event sources); **+0xd0 the manipulator set** (§4.1: +0xd8 mode, +0xdc space,
+0xe0 hovered manipulator, +0xe8 active manipulator, +0xf0 count / +0xf8 array); **+0x108 hover record** (a
SelectionEntry, 0x28 bytes: +0x108 type, +0x110 node handle, +0x118.., +0x128); **+0x130 hovered helper's node
handle**; +0x140 hovered helper (its +0x30 byte = hover flag, +0x38 = sub), +0x148 its sub; **+0x150 state** (0 idle,
1 gizmo drag, 2 physics grab, 3 box / lasso); **+0x160 CLasso** (hammer CLasso = `lib/lasso/lasso.ts`).
+0xc8 is compared with 4 in Select and Box / Lasso begin (= the manipulation mode; writer: the listener 0x180255180, then 0x180b0b640(set, mode)).

### 2.2 Slots
| vf | addr | size | what |
|---|---|---|---|
| 0x00 | 0x180225160 | 58 | dtor (FUN_180253c40: unsubscribes, removes the +0x90 helper listener from session +0xb80, frees the lasso, the manipulator set and the renderable) |
| 0x20 | 0x180253fe0 | 64 | busy: active manipulator, or physics sim (session +0xca8) has a world (+0x70) |
| 0x28 | 0x180220360 → 0x180253070 | 1465 | descriptor (2.3) |
| 0x50 | 0x180253940 | 753 | Init (2.4) |
| 0x58 | 0x180253ef0 | 37 | Activate: +0x20 = 1, show renderable, RebuildManipulators 0x180254e20 |
| 0x60 | 0x180253f20 | 41 | Deactivate: +0x20 = 0, hide, clear the manipulator set (0x180b0b0b0) |
| 0x68 | 0x180253f50 | 5 | jmp 0x180254e20 RebuildManipulators (2.5) |
| 0x70 | 0x180253f60 | 125 | select the hovered node (+0x130) unless it is selected (node vf 0x90): FUN_1805ea3b0(primary set, node, 1), no undo step (caller ShowContextMenu 0x180102550, §14.10) |
| 0x78 | 0x180254020 | 810 | hover (2.6) |
| 0x80 | 0x1802543f0 | 12 | hovered node = FUN_18074e740(+0x108) |
| 0x88 | 0x180254da0 | 121 | cursor (2.8) |
| 0x98 | 0x180254f80 | 92 | context menu: hovered helper vf 0xa8(menu); active manipulator's FUN_180b07c20 (its target vf 0x28(menu)) |
| render 0x10 | 0x180254350 | 145 | pass 4 only: CLasso::Draw(+0x160) colour by modifiers (2.9) |
| listener 0 | 0x180254fe0 | 41 | helper destroyed: clear +0x140 when it is that helper; remove helper+0x18 (its IToolManipulatorTarget) from the set (0x180b0b380) |

### 2.3 Commands FUN_180253070 [D] (context "Tool_Selection", hash 0xf626a341, cpp line 0x29)
| command | key | phase: handler | flags |
|---|---|---|---|
| SelectionAddModifier | Shift | modifier 0 | |
| SelectionRemoveModifier | Ctrl | modifier 1 | |
| DeselectAll | Esc | 5: 0x1802557a0 | |
| Select | LMouse | 6: 0x1802554d0 (on release) | |
| MoveManipulatorModifier | Ctrl | modifier 2 | |
| MoveManipulator | LMouse | 0: 0x180255860, 2: 0x1802559f0, 6: 0x180255a50 | +0x28 \|= 1 (capture), +0x20 = 1 (required bind flag) |
| BoxSelect | LMouse | 0: 0x180255bb0(mode 2), 2: 0x180255cb0, 6: 0x180255e10 | capture |
| LassoSelect | MMouse | 0: 0x180255bb0(mode 1), 2: 0x180255cb0, 6: 0x180255e10 | capture |
Select, MoveManipulator and BoxSelect share LMouse: all three run (each guards on its own state).

### 2.4 Init 0x180253940 [D]
+0x18 = session; renderable at +0x28 registered hidden, +0x3c = 0x30; manipulator set +0xd0 gets the scene widget's
render registry (FUN_180656110); register the helper listener (+0x90) on the helper manager (session +0xb58,
FUN_18025a260). With a document (session +0xb8): subscribe on session +0xc0 to selection-changed (LAB_180253f50 →
RebuildManipulators), ManipulationModeChanged (FUN_180255180 → set +0xd8 mode, FUN_180b0b640), ManipulationSpace
changed (LAB_180255260 → FUN_180b0b6a0), and a 4th event (LAB_180253f50). On session +0x130 (the helper manager's
bus, when +0x128): FUN_180255010 (helper created → add its manipulator target, 0x180b0ae70) and
ModelDocEvent_HelpersRecreated_t → RebuildManipulators.

### 2.5 RebuildManipulators 0x180254e20 [D]
Clear the set (0x180b0b0b0: every manipulator vf 0x40(1) (destroy), count 0, hovered / active null); set mode =
session +0xba8, space = +0xbac; for every node of the PrimarySelectionSet (FUN_1805e88c0 lists them) and every helper
of the node (FUN_1805ec3c0): add helper+0x18 (IToolManipulatorTarget) → 0x180b0ae70: target vf 0 (GetManipulators,
fills a list), each manipulator gets the set's registry / mode / space (0x180b07d00 / 0x180b07f00 / 0x180b07f60) and
is appended.

### 2.6 Hover vf 0x78 0x180254020 [D]
Arg: the hit list {n, entries 0x50}. Entry +0x38 = IHitTestable*, +0x28 / +0x30 sub data.
1. record = the first hit whose IHitTestable dynamic_casts (FUN_180bf75c0, IHitTestable 0x181842ca0 →
   CBaseModelDocHelper 0x181842c40) to a helper: helper vf 0x68(record, hit+0x28, hit+0x30) (base 0x180050090:
   {type 0, node = helper vf 0x30, 0, 0}); none → empty record. +0x130 = record's node (FUN_18074e740).
2. +0x108 record = empty. Unless FUN_180694760(FUN_180a4efc0()) (the bind manager is capturing: a command is
   active) or +0x150 == 3: walk the hits: the first helper hit sets +0x108 = helper vf 0x68 record (only while
   +0x108 is still empty, FUN_18074e870); the first hit that casts to **CToolManipulatorBase** (0x18172a5d8) is the
   hovered manipulator; the first helper hit's helper is the hovered helper with sub = hit+0x28. If +0x150 == 1
   (dragging) the hovered helper is null, else the set's hovered manipulator = that one (0x180b0b700, its +0x98 flag,
   vf 0x70, redraw).
3. Hovered helper change (+0x140 / +0x148): old helper +0x30 = 0, +0x38 = 0, redraw (FUN_180b1a040(helper+0x48,
   0, 0xff, 1)); new helper +0x30 = 1, +0x38 = sub, redraw.
4. Every manipulator's per-frame update 0x180b0b5e0 → 0x180b07a80 (§4.2).

### 2.7 Handlers [D]
- **Select** 0x1802554d0 (phase 6): tool +0xc8 ≠ 4; cursor (view vf 0x50) inside the view rect (vf 0x48).
  doc = session +0x120 else +0x118; preview = +0xbd8.
  1. A hovered manipulator (set +0xe0) → make it the active one (0x180b0b750: old vf 0x68 off, new +0x99 = 1); done.
  2. Hover record valid: node = record vf 0x50 (helper's node): node's document ≠ doc or no doc → return. If the
     primary set holds exactly one entry (FUN_180059920 == 1) and it equals the record (FUN_1805e85a0 /
     FUN_18074e6e0) → return (no undo step). Undo step **"Select"** (FUN_1805e2a30); mode = add modifier ? 2 :
     remove ? 3 : 1; **FUN_1805e9cc0(set, record, mode)** (one entry). Return.
     Record with a compiled-preview item instead (record vf 0x60): FUN_1801f0100(preview, &item, 1, !remove, !add)
     (2545, §14.17, `preview/compiled-selection.ts`; the compiled preview outliner's selection; selection-change event
     ModelDocEvent_PreviewPartSelectionChange).
  3. Nothing hovered: no active manipulator → **Deselect All** FUN_18022f8e0; else drop the active manipulator.
- **DeselectAll** 0x1802557a0 (Esc, phase 5): no active manipulator and mode +0xba8 == 0 → FUN_18022f8e0. Else drop
  the active manipulator, and if mode ≠ 0: +0xba8 = 0 written directly; if physics mode (+0xcb0): +0xcb0 = 0,
  SetManipulationMode(0) 0x180232680, restart sim 0x1802294d0; fire ManipulationModeChanged {0} (FUN_18023f7d0).
- **Deselect All** FUN_18022f8e0 (149): doc; set non-empty → undo **"Deselect All"** + clear (FUN_1805e9580);
  always FUN_1801f0100(preview, 0, 0, 1, 1) (clear the compiled-preview selection) and clear the input-skeleton doc's
  primary set (session +0x6d0).
- **MoveManipulator** begin 0x180255860 / drag 0x1802559f0 / end 0x180255a50:
  - Begin, no physics sim (+0xcb0 == 0 and +0xcb8 < 1): active manipulator m: +0x150 = 1; session **+0xba4 = 2** when
    m is a gizmo (m+0x20 == 1, FUN_180b08080) and **ToggleForceUpdatesDuringManipulation is off** (session +0xeb4 ==
    0), else 1; m+0xd5 = MoveManipulatorModifier (Ctrl); m begin (0x180b07da0: vf 0x98(view), +0x9a = 1).
    Physics sim on: FUN_18021cef0(sim) starts a mouse grab of a simulated body; +0x150 = 2 (§7.2; browser: no
    physics simulation, skipped and labelled).
  - Drag (phase 2): +0x150 == 1 → 0x180b07e30(m, view): first move → target vf 0x18 BeginManipulation(target, m
    vf 0x50 values, ctx) (+0x9b = 1); m vf 0xa0(view) (the drag); redraw.
  - End (phase 6): +0x150 == 2 → release the grab body / constraint. +0x150 == 1 → 0x180b07de0: m vf 0xa8 (end),
    +0x9a = 0, target vf 0x20 EndManipulation; m+0xd5 = 0. Then +0x150 = 0 and **FinishManipulation**: if +0xba4 ≠ 0:
    +0xba4 = 0 and, when an update is pending (+0xb50): FUN_18020c970(+0x1c0, doc), FUN_1805eee20(+0x1c8, +0xb10, 0),
    FUN_18020e380(+0x698, +0x1c0), +0xb50 = 0 (the deferred update: §14.15).
- **BoxSelect / LassoSelect** begin 0x180255bb0(mode): view exists, tool +0xc8 ≠ 4, cursor in rect → CLasso::Begin
  (+0x160, view, cursor, mode) (FUN_180b20440 = hammer 0x181427960), redraw. Drag 0x180255cb0: state 0 and the lasso
  has dragged (FUN_180b1ef80) → state 3 and FinishManipulation; in state 3: CLasso::AddPoint(cursor) (FUN_180b21f10 =
  hammer 0x181429190) (**no 4 px spacing and no simplification here**, unlike the picker), redraw. End 0x180255e10:
  lasso active → CLasso::End (FUN_180b1e970); state 3 → mode = (add ? (remove ? 4 : 2) : (remove ? 3 : 1)) →
  **LassoApply 0x180255f70(tool, mode, lasso)**; state 0, FinishManipulation.
- **LassoApply** 0x180255f70 (Ghidra 1074) [D]: doc, set. intersect = !session +0xd84 (ToggleLassoSelectIntersecting
  off → objects must be inside); flags = session +0xbb0 (ToggleSelectSubobjects) ? 0x7c : 1. Every document node of
  type "Node" (FUN_1805e0ce0 with the Node descriptor) in document order: skip unless its helper state
  (FUN_1800a2d80) ≠ 0; flags & 0x7c → every helper vf 0x50(flags, lasso, fullyInside, entries) (sub-objects:
  ClothChain 0x18005ea00, Mesh 0x18008a740; §3.4); flags & 1 → a helper with vf 0x40 (selectable) true and vf
  0x48(lasso, fullyInside) true selects the node (one entry {0, node}); with fullyInside, one selectable helper
  outside the lasso drops the node. Undo **"Lasso select"**, FUN_1805e9ce0(set, entries, n, mode).
  vf 0x40 / 0x48 per helper class: §3.4.
- **Selection set apply FUN_1805e9ce0** (Ghidra 1730) [D]: set +0x160 batch depth (pre-change FUN_1805f6b40 on the
  first); mode 5: if every entry is already in (FUN_1805e8390 ≥ 0) → no change, else as 1; mode 1: clear if non-empty
  (FUN_1805e9580), then add the entries not yet in (FUN_1805e6a80); 3 / 4: mark the present entries, remove them
  (FUN_1805e9790) keeping order; 2 / 4: add the absent ones. Entries live in +0xb8 count / +0xc0 array (0x28 each),
  index hash +0xd0. Change notifications after the batch, FUN_1805e74e0 when +0x160 is 0 and
  something was added (+0xf0) or removed (+0x128): ModelDocEvent_SelectionSetModified_t {set, added, removed}
  (0x1805e5aa0) on doc +0x18 and the session bus, then, for a set with vf 0x290 true (the primary set),
  ModelDocEvent_SelectionChanged_t (0x1805e5910). Last, the
  changed nodes with their descendants, each once (0x1800fa3f0), go to 0x1800320f0, which is empty (`ret 0`), and both lists
  are cleared. Go To and Create Attachment
  use FUN_1805ea3b0(set, node, 1) (one node, replace).

### 2.8 Cursor 0x180254da0 [D]
+0x150 == 2 (physics grab running) → QCursor(0x13 = Qt::DragCopyCursor, Qt 5 enum).
No physics (+0xcb0 == 0 and +0xcb8 < 1): the hovered manipulator's vf 0x48 (a Qt cursor shape) → QCursor(shape).
Physics on and the sim has a world: QCursor(0x12 = 18 ClosedHand). Else none (0). FUN_180254400(n) builds 22 static
QCursors 0..21 once.

### 2.9 Draw 0x180254350 [D]
Pass 4 (screen) only: CLasso::Draw(+0x150 + 0x10 = the lasso at tool +0x160, ctx, colour): add and remove → 0xff00ffff,
add → 0xff40ff40, remove → 0xffff4040, none → 0xff00ffff (bytes R,G,B,A as stored: read as 0xAABBGGRR).

## 3. Scene trace and helper hit geometry [D unless marked]

### 3.1 What the hover trace hits
The hover trace (session frame, mask 0, all hits) is 0x180b4ae10 → 0x180b547d0 (§8.2 has the full order). In
ModelDoc it returns hits from three sources:
1. **Helper pick geometry** (the render-tree pass 0x180b54db0 → 0x180b3d8b0 = hammer 0x1814478a0 → each
   hit-testable entry's vf0; CVertexListSceneObject vf0 **0x180b22940** (Ghidra 2338) = hammer 0x18143cac0 masked,
   the CPU ray-vs-triangle test over the vertex list, FUN_1805413c0 = hammer 0x180c38270 ray-tri, cull flag from ctx
   +0x14 bit 0, AABB pre-test FUN_180540a10 on the list's bounds ±1). The vertex lists are the triangles a helper
   draws between **begin pick id FUN_180b0c250(ctx, hitTestable, sub, 0)** (77) and **end pick id FUN_180b170b0**
   (61), normally after PushRenderMode(0x1f) (0x1f = flags 0x10, the pick-only pass: nothing visible). ModelDoc
   helpers pass helper+0x10 (their IHitTestable) and a sub-index. The hit's IHitTestable is entry +0x38.
2. **Manipulator pick geometry**: CToolManipulatorGizmo / CGizmo helpers draw their handles the same way, the
   IHitTestable being the manipulator (cast target CToolManipulatorBase 0x18172a5d8 in the Selection hover). Gizmo
   twins of hammer: features/viewport/gizmo-pick.ts already ports the handle shapes.
3. **Models**: CToolSceneModel adds its bounds box (trace mode +0x100 == 1) or its render triangles (mode 2, or mask
   0x10000) (§8.2.3). Mask 0 = hover: only mode-1/2 models. [D 2026-12-18: the ctor 0x180b41ea0 writes +0x100 = 0 and
   its only writer SetTraceMode 0x180b456a0 is called by the hand-pose helper 0x18007c150 alone, so the preview model
   stays mode 0: the hover trace never hits it, the pan / F trace (mask 0x10000) traces its triangles.]
Model hits do not cast to a helper or a manipulator, so the tools skip them; they only matter for the sort order.

### 3.2 Sort and raw entry
Raw entry 0x50: +0 t, +4 pos, +0x10 normal, +0x20 node, +0x28 sub data, +0x38 IHitTestable, +0x40 obj vf 0x20,
+0x48 int sort key (render-tree hits: hit+0x10, or (float) obj vf 0x28() when the object answers vf 0x20). Sorted
ascending by +0x48, then t. CBaseModelDocHelper's IHitTestable slots (vtable 0x181373cc0) are all empty / return 0, so
every helper hit has key 0 [D: slot dump]; manipulators' vf 0x20 is 0x180032100 → 0, so
their key is 0 too (§14.1).

### 3.3 Which helpers have pick geometry (callers of FUN_180b0c250) [D: xref list; the shapes: §14]
ModelDoc helper draws that begin a pick id (29): 0x180051860, 0x180051bf0, 0x180051ed0, 0x180052180, 0x1800523f0,
0x1800533c0 (shape helpers of CBaseModelDocHelperWithTransform), 0x180054347 (Attachment: three white prisms
FUN_180b10630(n = 3, radius len·0.25) along the axes, = hammer 0x1814146f0), 0x1800562a0 (Bone), 0x180057ed7 (Box),
0x18005b5ee (Capsule), 0x18005f353 / 0x18005f710 / 0x18005f87b (ClothChain), 0x180060d59, 0x180068530,
0x18006c2d0, 0x18006d540, 0x18006f09b, 0x180079049 (Cylinder), 0x18007a4b3, 0x18007d670, 0x18007ed07, 0x180089970
(LocatorAxis), 0x18008b4e0 (MeshFileReference), 0x180095ff0, 0x180099320, 0x18009b846, 0x18009c780 (Sphere), 0x1800a251a
(CToolManipulatorPoseParam, a manipulator). Gizmo-side (P3): 0x1804b4c20, 0x1804b5500, 0x1804b56c0, 0x180b05390, 0x180b054e0, 0x180b06540,
0x180b07470, 0x180b087c0, 0x180b09730, 0x180b0a2a0, 0x180edd630, 0x180edf050, 0x180edf6d0, 0x180edf8c0, 0x180edfd20,
0x180ee04b0. The mesh-op helpers (§7.3) begin none: they are never hit.
Browser shape: each helper's pick triangles are built from the same resolved helper data md-helper-geometry.ts uses
(the per-class pick parts are P2's reads; the classes of the rest, from the RTTI vtables: 0x180060d59
ClothChain, 0x180068530 ClothElement, 0x18006c2d0 ClothNodeDynamics, 0x18006d540 ClothNodeStatics, 0x18006f09b
ClothParticle, 0x18007a4b3 Foot, 0x18007d670 IKChain, 0x18007ed07 IKChainJoint, 0x180099320 PhysicsPreview,
0x18009b846 SkeletonFileReference; 0x180095ff0 is in no vtable: the joints' shared draw). Not drawn in the browser,
so not pickable: ClothElement, ClothParticle, Foot, MeshFileReference, PhysicsPreview, SkeletonFileReference (§14.23).

### 3.4 Helper slots the tools call (CBaseModelDocHelper main vtable 0x181373bc8; IToolManipulatorTarget @+0x18)
| slot | meaning | base | overrides |
|---|---|---|---|
| 0x30 | node | – | – |
| 0x40 | selectable by lasso | 0x18004ff40 (0) | WithTransform 0x1800514c0 (1), LocatorAxis 0x180089050 |
| 0x48 | inside lasso (lasso, fullyInside) | 0 | WithTransform 0x1800514d0 (origin point: CLasso::TestPoint FUN_180b1efd0 = hammer 0x181425f20), Attachment 0x180054910 (same, its origin), Box 0x1800588d0 (box from +0x15c mode: 0 dims → ±½dims, 1 mins / maxs keys; CLasso::TestOBB FUN_180b217d0(lasso, mins, maxs, xf, fullyInside, 0) = hammer 0x181428ae0), Capsule 0x18005bbe0, ClothChain 0x18005e5c0, ClothElement 0x1800694a0, ClothNode 0x18006b830, Cylinder 0x1800797e0, Line 0x180088f90, LocatorAxis 0x180089d30 (§14.5), Sphere 0x18009c970 (all read; `preview-tools/helper-lasso.ts`). ClothElement (its built edges and triangles) and Line are read but not drawn in the browser |
| 0x50 | sub-objects in lasso (flags, lasso, fullyInside, entries) | empty | ClothChain 0x18005ea00 (flags & 0x40: each joint row's sphere → {type 6, node, row}), Mesh 0x18008a740 [D]: flags & 4: every vertex of node vf 0x1c8's mesh (position stream type 0xc) inside (TestPoint) → entry {type 2, node, vertex handle} |
| 0x68 | fill a selection record from a hit | 0x180050090 {0, node, 0, 0} | ClothChain 0x18005ed60 only: sub 0 → {0, node}, else {6, node, row = sub − 1} when the node is a ClothChain with that row |
| 0x88 | draw (incl. pick geometry) | ret | every class |
| 0xa8 | add context-menu items | 0x1800320f0 (empty) | none (RTTI vtables) |
Manipulator target (helper+0x18) slots: 0x0 GetManipulators(list) (creates CToolManipulatorGizmo, FUN_180b04130(mem,
0, flags, 1, transformSource, extra): Attachment flags 6; LocatorAxis flags (origin key ? 2 : 0) | (angles key ? 4 : 0)),
0x10 current 3x4 transform (WithTransform 0x180051450 copies +0xe0; Attachment 0x180054780), 0x18 BeginManipulation
(Attachment 0x1800549e0 / base 0x1800502a0: FUN_180bdb400(doc's undo, ctx, 0) opens the document change, then caches
the start transform), 0x20 EndManipulation, 0x28 context menu. Per-class addresses: §4.4.

## 4. Manipulators (gizmo) [D; the manipulators' internals: §14.1, §14.13]

### 4.1 Manipulator set (Selection tool +0xd0)
+0 render registry; +8 mode; +0xc space; +0x10 hovered; +0x18 active; +0x20 count, +0x28 array of manipulators.
| fn | size | what |
|---|---|---|
| 0x180656110 | – | set the registry (Init) |
| 0x180b0ae70 | 239 (Ghidra 571) | add a target's manipulators: target vf 0(list); each: 0x180b07d00(registry), 0x180b07f00(mode), 0x180b07f60(space), append |
| 0x180b0b0b0 | 90 (701) | clear: each vf 0x40(1), count 0, hovered / active 0 |
| 0x180b0b380 | 199 | remove the manipulators of one target (helper destroyed) |
| 0x180b0b640 / 0x180b0b6a0 | 48 / 48 | set mode / space on all |
| 0x180b0b700 | 67 | set hovered (0x180b07fd0: +0x98 flag, vf 0x70, redraw) |
| 0x180b0b750 | 67 | set active (0x180b07f90: +0x99 flag, vf 0x68, redraw) |
| 0x180b0b5e0 | 93 | per frame: each 0x180b07a80(view) |
| 0x180b07a80 | 403 | rebuild if vf 0xc8 / vf 0x80; view vf 0x50 → vf 0x78; target vf 0x10 transform, compared with +0xa4 → vf 0x88; vf 0x90 |
| 0x180b07da0 | 56 | drag begin: vf 0x98(view), +0x9a = 1 |
| 0x180b07e30 | 144 | drag move: first time target vf 0x18(target, vf 0x50 values, ctx), +0x9b = 1; vf 0xa0(view) |
| 0x180b07de0 | 66 | drag end: vf 0xa8, +0x9a = 0, target vf 0x20 |
| 0x180b07f80 | – | +0xd5 = move modifier (Ctrl) |
| 0x180b08080 | – | +0x20 == 1 (is a gizmo) |
| 0x180b07c20 | – | context menu: target vf 0x28(menu) |
CToolManipulatorGizmo vtable 0x1812554a8, CToolManipulatorBase 0x181255b30 (no hammer twin by norm: 5 of the 133
functions in 0x180b04000–0x180b0c000 match). The gizmo it owns is CGizmo 0x181315390 with CTranslateGizmoHelper
0x181315710 / CRotate 0x181315a98 / CScale 0x1813158e8 / CBoxScale 0x181315530, which match hammer's CGizmo code
16–35 slots each (129 of 192 functions in 0x180ed2000–0x180ee1000 masked-identical): the map editor's port
(features/viewport gizmo-*.ts, translate- / rotate- / scale-drag.ts, box-drag.ts; docs/re/SELECTION.md §8) is the
base. CToolManipulatorGizmo's own slots (closed 2026-12-19): vf 0x48 cursor 0x180b045a0, 0x50 label 0x180b04630,
0x58 / 0x60 / 0x68 / 0x80 / 0x88 setup 0x180b052f0, 0x78 hover 0x180b05300, 0x98 / 0xa0 / 0xa8 begin / drag / end
(§14.x, manipulator-gizmo.ts); 0x70 and 0x90 are empty (0x1800320f0, in every manipulator class: direction 0x181255f98,
face 0x1812557a8, hinge angle 0x181255d50, radius 0x1812559d8, weight 0x181256140); vf 0xc8 0x180b043a0 compares
the source's {position, angles, scale} (source +0xd8 vf 0) with +0xe0..+0x100 and stores it when different. The per-frame
0x180b07a80 (base ctor 0x180b07970: +0x9c / +0xa0 = 0, +0xa4.. the identity): vf 0xc8 false → vf 0x80 and redraw; the
view's cursor ≠ +0x9c → store, vf 0x78; target vf 0x10 ≠ +0xa4 (memcmp 0x30) → store, redraw, vf 0x88; vf 0x90
(manipulator-set.ts update).

### 4.2 Session side
- Manipulation mode +0xba8 / space +0xbac: SetManipulationMode 0x180232680 (135) (mode → +0xba8, ManipulationMode
  changed event; mode ≠ 4 while physics is on ends the simulation), SetManipulationSpace 0x180232830 (89),
  ToggleManipulationSpace 0x1802327b0 (116), Shrink / EnlargeGizmo 0x180232710 / 0x180232760 → 0x1804b36e0 /
  0x1804b1e00 (gizmo scale, the gizmo helper base library) (max(size·0.6, 10) and min(size·1.4, 400), then
  0x1804b3400).
- +0xba4 manipulating (1 normal, 2 = gizmo without forced updates: the document's update is deferred,
  FUN_1805dfd00(doc, +0xba4 ≠ 2)), +0xb50 update pending, +0xeb4 ToggleForceUpdatesDuringManipulation.
- Settings Toolbar (MODELDOC_WINDOW.md §4.3, fill 0x180105f00, refresh 0x180106770) holds mode / space /
  lasso-intersecting (+0xd84) / select-subobjects (+0xbb0) / force-updates (+0xeb4) and four others: ported, §14.14.

### 4.3 Undo
A drag opens the document change in target vf 0x18 (FUN_180bdb400 on the doc's undo object, label from the
manipulator, §14.1) and closes it in vf 0x20; the node attribute writes happen in the gizmo's per-tick target writes
(§14.1). The browser records one `commit` per drag (modeldoc-store.ts) with the drag's
first tick sharing the document (docs/PERFORMANCE.md "ModelDoc docks", editNodes rule).

### 4.4 IToolManipulatorTarget per helper class (vtable survey) [D addresses; bodies: §14.1–§14.12]
WithTransform base: 0x10 = 0x180051450 [D]. Attachment: 0x0 0x180054960 [D: flags 6], 0x10 0x180054780, 0x18
0x1800549e0 [D]. Bone: 0x0 0x180056f00, 0x10 0x1800570c0, 0x18 0x180056f90. Box: 0x0 0x180057bf0, 0x18 0x1800585e0.
Capsule: 0x0 0x18005b130, 0x18 0x18005bdd0. ClothChainHinge: 0x0 0x180065800. ClothNodeDynamics / Statics: 0x0, 0x8.
Cylinder: 0x0 0x180078e70. HandPose: 0x0, 0x8, 0x10, 0x18, 0x30. IKJointConstraint_Hinge / _Plane: manip slots.
LocatorAxis (+ LocatorPhysicsHullPoint): 0x0 0x180089470 [D], 0x18 0x180089be0 [D: reads origin / angles keys into
+0x128 / +0x134]. NPCPhysicsHull: 0x0, 0x18. PhysicsJointConical: 0x0 0x1800979a0. Sphere: 0x0 0x18009c680.
WeightList: 0x0 0x1800a0da0, 0x28 0x1800a1440. JiggleBone, NodeName, PhysicsPreview, ClothEffectWind: base.

## 5. Tool_Picker, BeginPick and its consumers

Read for this map (parallel read of the picker area). Inside §5–§8, a bare "§n.m" refers to the numbering of that
section's own source notes (so in §5 "§1.4" is §5.1.4, in §6 "§3.4" is §6.4, in §7 "§4" is §7.4, in §8 "§2" is §8.2).

modeldoc_editor.dll 20261124. [D] = decompiled and read, [O] = not read (reason given). Sizes from cg.py (bytes).
"session" = CModelDocEditorSession; picker = *(session+0xd00) (CModelDocEditorTool_Picker, tool id 1);
vertex tool = *(session+0xd20) (CModelDocEditorTool_VertexAttachment, tool id 5).

### 5.0 Pick type enum (MODELDOC_PICK_TYPE_*, table 0x181721180, already in web pick-lists.ts PICK_TYPES)

0 NONE, 1 BONE, 2 RENDERMESH, 3 ATTACHMENT, 4 BODY_GROUP, 5 PHYSICS_BODY, 6 PHYSICS_JOINT, 7 PHYSICS_JOINT_PARENT,
8 ANIM, 9 POSE_PARAM, 10 WEIGHT_LIST, 11 IK_CHAIN, 12 FOOT, 13 MATERIAL, 14 PHYSICS_SHAPE, 15 PHYSICS_BODY_TAG,
16 BREAKPIECE, 17 MATERIAL_GROUP, 18 MORPH_CHANNEL, 19 MORPH_SHAPE, 20 CONFIG_NAME, 21 CLOTH_EFFECT_NAME,
22 CLOTH_VERTEX_MAP_NAME, 23 CLOTH_NODE_NAME, 24 RUNTIME_CLOTH_NODE_NAME, 25 CLOTH_NODE_GROUP_NAME,
26 (0x1a) SCREEN_RAY, 27 (0x1b) SCREEN_LASSO, 28 SCALE_SET, 29 ANIMGRAPH2_IDENTIFIER. FUN_180251d40 rejects > 0x1d.
Every non-screen type is a *name pick*: the answer is a node's vf 0xb0(type) string (pick-lists.ts has the per-class
table). Only 0x1a / 0x1b produce geometry (KV3).

### 5.1 Tool_Picker (vtable 0x1813f0778, 20 slots; render iface @+0x10 vtable 0x1813f0538)

#### Slots [D]
| vf | addr | size | what |
|---|---|---|---|
| 0x28 | 0x1802203d0 → 0x18024e470 | 5 / 529 | GetToolDescriptor (bind commands, below) |
| 0x48 | 0x1801261b0 | 6 | `return 1` = tool id (VertexAttachment's 0x1802203f0 returns 5 → vf 0x48 is the tool id) |
| 0x50 | 0x18024e8a0 | 1349 | Init(session) (below) |
| 0x58 | 0x18020bc10 (base) | – | Activate: +0x20 = 1, FUN_180b1a550(+0x28, 1) (renderable visible) |
| 0x60 | 0x18024f0f0 | 196 | Deactivate: if a pick runs (+0xc0 != 0) do the CancelPick body (§1.4) inline; then +0x20 = 0, FUN_180b1a550(+0x28, 0) |
| 0x78 | 0x18024f1c0 | 340 | hover update from the view's hit list (§1.2) |
| 0x80 | 0x18024f320 | 16 | thunk: FUN_1805ebf90(+0xd0) = the hovered node (handle deref) |
| 0x88 | 0x180251420 | 593 | GetCursor (§1.5) |
| 0x90 | 0x180251680 | 58 | IsPickable(node): node && +0xc0 != 0 && node vf 0xb0(+0xc0) != null |
| 0x98 | 0x1800320f0 | – | nop (context menu items: none) |
| render 0x10 | 0x1802512e0 | 318 | draw (§1.6) |

#### Picker fields
+0x18 session; +0x20 active byte; +0x28 renderable registration (FUN_180b19ff0 = hammer 0x181420460;
FUN_180b1a040 = hammer `ChangeNotify_MarkDirty` 0x1814204f0, used as "redraw": (+0x28, obj, 0xff or 0x10, 1)); +0x3c =
0x30 (set in Init); +0x90.. listener node (+0x98 owner, +0xa8 doc-event source, +0xb0 session-event source);
+0xc0 pick type (0 = none); +0xc8 listener (IModelDocPickListener*); +0xd0 hovered-node handle; +0xe0 saved tool-stack
index, +0xe4 saved tool id; +0x4a8 + t·0x18 per-type extra-name CUtlVector<CUtlString> (count, +8 mem, +0x10 alloc);
+0x778 30-bit "pick-name table dirty" bit set (FUN_180fc6020(+0x778, 1, 0x1e) sets all 30);
+0x798 ray origin vec3, +0x7a4 ray direction vec3 (NaN 0xffc00000 when invalid); +0x7b0 CLasso (hammer CLasso, lib/lasso/lasso.ts);
+0x860 lasso mode (1 free-hand, 2 box).

#### 5.1.1 Init FUN_18024e8a0 [D] (called from session setup FUN_180224160 via vf 0x50)
1. +0x18 = session. FUN_180b19ff0(+0x28, this+0x10, 0, sceneWidget(+0x110→+0x1e0→+0x90→+0x50)+0x1820); FUN_180b1a550(+0x28, 0); +0x3c = 0x30.
2. Listener node registers on session +0xc0 (when session +0xb8 doc set) and on session +0x130 (when +0x128 set):
   LAB_1802521e0 on ModelDocEvent_NodeRenamed_t (FUN_1800f9c30), _NodesModified_t (FUN_1800d59b0),
   _NodeAddedToDocument_t (FUN_1801fecc0), _NodeRemovedFromDocument_t (FUN_1800d5ad0), _NodesChildListChanged_t
   (FUN_1801fa6c0). LAB_1802521e0 = FUN_180fc6020(this+0x778, 1, 0x1e): mark all 30 pick-name tables dirty.
3. **Writes the extra pick names** (the extra-names list +0x4a8/+0x4b0 of pick-lists.ts):
   type 7 PHYSICS_JOINT_PARENT (+0x550) += "!fixed"; type 17 MATERIAL_GROUP (+0x640) += "default";
   type 29 ANIMGRAPH2_IDENTIFIER (+0x760) += "default". Then all 30 dirty bits set.
   (FUN_180251d40 reads +0x4a8+t·0x18 / +0x4b0+t·0x18 [D partial, lines 45-46].)

#### 5.1.2 Hover vf 0x78 FUN_18024f1c0 [D]
Arg = hit list {int n; entries*}, entry 0x50 bytes, entry+0x38 = IHitTestable*. For each entry in order: dynamic_cast
IHitTestable (0x181842ca0) → CBaseModelDocHelper (0x181842c40) (FUN_180bf75c0); helper vf 0x30 = node; stop at the
first node whose vf 0xb0(pickType) is non-null (pickType must be != 0). None → null.
If the result differs from handle +0xd0 (FUN_1805eb430): store it (FUN_1805eb050) and redraw (FUN_180b1a040(+0x28,0,0xff,1)).
Then if type == 0x1a: FUN_18022d220(session, +0x798, +0x7a4) = cursor ray; if it fails (or type != 0x1a) all six floats = NaN.
=> In the 3D view, name picks hit **node helpers only** (whatever the preview's helper hit test returns: attachments,
bones, hitboxes, physics shapes …, see MODELDOC_PREVIEW.md helpers); no mesh trace for name picks.

FUN_18022d220 (202) [D]: cursor (QCursor::pos → mapFromGlobal on the 3D widget) outside widget rect → zeros, false;
else FUN_180b46a00(widget, pt, origin, dir) (296, toolscene: ndc x = 2·px/w − 1, y = 1 − 2·py/h over the widget rect, then the camera's
unprojection 0x180541db0) and true.

#### 5.1.3 Bind commands FUN_18024e470 [D] (descriptor "Tool_Picker", class "CModelDocEditorTool_Picker",
modeldoc_editor_tool_picker.cpp line 0x1e, hash 0xb37cc88b; builder FUN_180252560(name) / FUN_1802527f0(cmd, phase, fn))
| command | phase | handler |
|---|---|---|
| Pick (LMouse) | 5 | FUN_18024f330 (827) |
| CancelPick (Esc) | 5 | FUN_18024f670 (178) |
| LassoPick (LMouse) | 0 begin | FUN_18024f730 (266) |
| LassoPick | 2 drag-move | FUN_18024f840 (252) |
| LassoPick | 6 end | FUN_18024f940 (167) |
LassoPick cmd+0x28 |= 1 (mouse capture, APP.md CBindableCommand).

#### 5.1.4 Completion / cancel
**Result struct** (stack, 0x20 bytes): +0 int type; +8 CUtlString name; +0x10 KV3 (FUN_180aded50(kv,1,8) = empty table).
Listener vtable (IModelDocPickListener, 2 slots): vf 0 OnPickCompleted(result*), vf 8 OnPickCancelled(type).

- **FUN_180250fe0(picker, type, name)** [D] (394) "complete a name pick": build {type, name, empty KV}; if picker+0xc0 ==
  type: listener vf 0(result); +0xc8 = 0; +0xc0 = 0; FUN_1802322a0(session, +0xe0, +0xe4) (restore tool); copy result and
  fire ModelDocEvent_PickCompleted_t FUN_180252d20 on session+0xc0 and doc(+0xb8)+8 (only if session+0xb8 && session+0x108 < 1);
  else (type mismatch) CancelPick. Callers: Pick handler, outliner mousePress FUN_1800f72d0, outliner OnItemActivated
  (metacall FUN_180040d80 case 3), compiled preview outliner mousePress FUN_18013de30 (§2.3).
- **Pick FUN_18024f330** [D]: type 0x1a: if all six ray floats are finite (exponent != 0x7f800000): KV via
  FUN_180252940 (580) writing {"position": vec3 (+0x798), "direction": vec3 (+0x7a4)} (KV3 float type 0xb, hashes 0x7f37b83b /
  0x3da61ec9), then the same completion as FUN_180250fe0 with name "" (listener vf 0, restore, PickCompleted event).
  NaN ray (cursor outside view) → falls through to the generic path (hovered node, which is null for 0x1a in practice).
  Type 0x1b: return (the lasso finishes on LassoPick end). Otherwise: hovered node (+0xd0) && type != 0 && node vf
  0xb0(type) non-null → FUN_180250fe0(type, name). No hovered node → nothing (pick stays running).
- **CancelPick FUN_18024f670** [D]: CLasso::Cancel(+0x7b0) (FUN_180b1e930 = hammer 0x1814256b0); listener vf 8(type);
  +0xc8 = 0, +0xc0 = 0; FUN_1802322a0(session, +0xe0, +0xe4); fire ModelDocEvent_PickCancelled_t FUN_180252eb0 (arg = old type).
  Deactivate (vf 0x60) runs the same body when a pick is still running, then hides the renderable.
- **Restore** FUN_1802322a0(session, stackIdx, toolId) [D] (302) = SetActiveTool: id −1 → 0. stackIdx != current
  (+0xcd8) → only +0xcdc[stackIdx] = id. Else if the slot's id changes: slot = new; old tool vf 0x60; if session+0xce8 hovered
  helper: clear handle, FUN_1805ec8d0(helper, FUN_18022f980(session, helper)) (refresh its state); new tool: FUN_180a4b5c0(session+0xd30, tool)
  (input manager's current tool) then vf 0x58; FUN_180233400(session) (helper state refresh for every helper +0xb68/+0xb70, [D partial]);
  fire ModelDocEvent_ActiveToolChanged_t FUN_18023f640 {old, new} on session+0xc0 / doc+8.
  Note [D]: the slot is written before old vf 0x60 runs, so an outside tool switch during a pick re-enters
  FUN_1802322a0 from the picker's vf 0x60 (restores the saved tool, then the outer call activates its tool). The
  browser runs the same order (tool-stack.ts, §5.5), so it ends in the same state.

#### 5.1.5 Lasso (type 0x1b) [D]
- Begin FUN_18024f730: type == 0x1b and view(+0x110→+0x1e0→+0x90→+0x2920) exists; view vf 0x50 cursor pos, vf 0x48 rect;
  x0 ≤ x < x1 and y0 ≤ y < y1 → CLasso::Cancel, CLasso::Begin(+0x7b0, view, pos, mode +0x860) (FUN_180b20440 = hammer
  0x181427960), redraw (view vf 8 → FUN_180b1a040(+0x28, obj, 0x10, 1)).
- Move FUN_18024f840: lasso active (FUN_180b1ef80); cursor pos; box mode (2) or count 0 or squared distance to the last point
  ≥ 16 (4 px) → CLasso::AddPoint (FUN_180b21f10 = hammer 0x181429190); redraw.
- End FUN_18024f940: lasso active → FUN_1802504f0; false → FUN_18022b3d0(session, 3, "Nothing selected."); CLasso::Cancel; redraw.
- **FUN_1802504f0** (2295) [D]: type must be 0x1b. View = the 3D tool-scene view (+0x2920 vf 0x30 → camera, +0x3c w, +0x40 h).
  Copies the lasso points (FUN_180b1ef50 per index) to a vec2 list; mode != 2 → **FUN_18024fb00(list, 2.0)** simplifies.
  Lasso data struct (serialised by FUN_18024e1c0): {int count; vec2* loop_points; …; +0x18 world_to_proj float[16];
  +0x58 view_position vec3; +0x64 view_angles vec3}. Default: count 0, matrix = DAT_181721880 (identity), pos/angles 0.
  If count ≥ 3 and w > 0 and h > 0: view_position = FUN_180b1b410(cam) (cam +0x50, the position), matrix = cam+0x2d8..0x318, view_angles =
  FUN_180b1b3d0(cam) (cam +0x5c, the angles); points to NDC: x' = 2x/w − 1, y' = 1 − 2y/h; return value true. Else the defaults, false.
  KV3 written through the schema writer (FUN_180af0630 / FUN_180af1410 / FUN_180af16f0): keys "loop_points" (array, each
  element FUN_180aeedf0(…, 2 floats)), "world_to_proj" (16 floats, type 0xb), "view_position" (3), "view_angles" (3).
  Then completion exactly like FUN_180250fe0 (listener vf 0 with name "", restore tool, PickCompleted event).
  The node side (FUN_1806f50e0 / SelectByLasso vf 0x178 FUN_1806f2ce0) is ported (mesh-op-picks.ts applyLassoPick); its
  "< 3 points → reset" matches this writer's degenerate case.
- **FUN_18024fb00 (2525) loop simplify** [D]: Douglas–Peucker on a closed loop, tolerance 2 px (compares squared
  distances against 2² = 4). n < 4 → unchanged. Pick far = the point farthest (squared) from p0 (first max wins, strict >);
  far == 0 → unchanged. Chain A = p0..p_far, chain B = p_far..p_{n−1}, p0. Each chain: max distance of interior points to the
  segment (first..last) via FUN_180528b90 (252: point–segment squared distance, t clamped [0,1], degenerate segment
  (len² < 1e−5) → t = 0); > 4 → recurse FUN_18024f9f0 (260: iterative right / recursive left split, emits the start point
  of each kept segment through FUN_180252350); else emit chain[0]. Output replaces the list (end points of the chains are not
  emitted twice: each chain emits only segment starts).

#### 5.1.6 Cursor / draw [D]
- GetCursor: type 0x1b: box mode → tools/images/modeldoc_editor/cursor_lasso_box.png, else cursor_lasso.png; type 0x1a →
  cursor_crosshair.png; else hovered node (+0xd0 non-null) → cursor_picker.png, none → cursor_picker_invalid.png.
  (Validity = a hovered helper's node answers vf 0xb0(type) non-null; hover vf 0x78 only stores such nodes.)
- Render 0x1802512e0 (this = picker+0x10): pass ctx+0x40 == 4 (screen pass): lasso active → CLasso::Draw(+0x7b0, ctx,
  colour 0xff28beff) (FUN_180b1f4d0 = hammer 0x1814269f0). Other passes: hovered node with name = vf 0xb0(type) and
  node vf 0x40(&bounds mins/maxs) true → FUN_180b16e80(ctx, name, centre (mins+maxs)·0.5, offset (16, 0), 0xffffffff, −1.0)
  (= hammer world-text 0x18141c800, 550).

#### 5.1.7 BeginPick FUN_180250df0 (481) [D] (matches the brief); detail
type == 0 && listener == 0 → nothing. Running pick → CancelPick first. type → +0xc0, listener → +0xc8, mode → +0x860
(0x1b with mode 0 → 1). Saves +0xe4 = active id of stack idx (−1 if idx ≥ 2), +0xe0 = idx. If the active id != 1: inline
SetActiveTool to 1 (same body as FUN_1802322a0, ActiveToolChanged {old, 1}). Focus 3D widget (+0x110→+0x1e0). Fire
ModelDocEvent_PickBegun_t FUN_180252b90(type) on session+0xc0 / doc+8 (same session+0x108 < 1 gate).

### 5.2 Callers of BeginPick, and the listeners

#### 5.2.1 CQModelDocPickerWidget (vtable 0x18138bd60; ctor FUN_1800fadc0 (1438) [D]; listener @+0x30 vtable 0x18138bed0)
Moc (FUN_180041290 static_metacall (799) [D]): 0 signal OnValueChanged(QString), 1 signal OnPickCompleted(),
2 SetValue(const char* pMeshName) (combo +0x60 vf 0x178(QString, 0)), 3 BeginPick(LassoMode_t), 4 BeginPick()
(mode 0), 5 OnGoTo. Ctor: +0x38 type 0 / +0x40 name / +0x48 KV3 = last result; +0x58 pick type; +0x60 combo; +0x68 pick
button: type 0x1b → icon outliner_icon_parametric_meshop_select_in_lasso.png, text " Lasso Select", ToolButtonTextBesideIcon;
else eio_eyedropper.png; +0x70 (only 0x1b) " Box Lasso Select" (…select_in_box.png) → lambda FUN_1800fb520 (160) [D]:
BeginPick(type, this+0x30, **2**) then combo palette role 9 (Base) = Qt::yellow (FUN_180a46d50(combo, 9, QColor(12))). +0x78 Go To
(goto_sm.png, "Go To"); +0x88 session. Pick button clicked → "1BeginPick()" (case 4).
- BeginPick (cases 3/4): combo +0x60 and session +0x88 set, else QApplication::beep; BeginPick(picker, +0x58, this+0x30, mode);
  combo Base colour yellow while picking.
- Listener vf 0 FUN_1800fb400 (200) [D]: widget+0x38 = type, +0x40 = name, +0x48 = KV3 copy (FUN_180adee30); name
  non-empty → combo text = name; reset palette role 9 (FUN_180a46dc0); emit OnPickCompleted() (signal 1).
  vf 8 FUN_1800fb4d0 [D]: reset palette role 9 only.
- GenericPicker / LassoPicker: OnPickCompleted → mapped(void*) → OnPickerChanged (FUN_18004be50 case 0) → node vf
  0x178(widget+0x38) (already in GenericPicker.tsx / LassoPicker.tsx notes). CQModelDocSkeletonMapWidget
  also has OnPickerChanged(pVoidItem).
- OnGoTo (case 5) [D]: text → FUN_180251ba0(picker, type, text) (413, ported: props/pick-lists.ts `pickNode`); null →
  FUN_18022b3d0(session, 4, "Could not go to '%s'"); obj vf 0x50 (document node) → FUN_18022af70(session, node, 0);
  else vf 0x60 (compiled item) → FUN_1801f0100(session+0xbd8, &item, 1, 1, 1) (2545, `preview/compiled-selection.ts`).
- FUN_18022af70 (506) [D]: focus arg && session+0x110 → FUN_18012b3f0 (357, `hooks/picker-go-to.ts`). Node of the current doc (+0x120 or
  +0x118) → undo "Go To Node: %s" (vf 0xd0 name) + FUN_1805ea3b0(primary set, node, 1). Node of the input-skeleton doc
  (session+0x6d0) that passes vf 0x118(FUN_18063bca0 class token) → undo "Go To Node: %s", FUN_1805e9580(primary set)
  (clear), skeleton selection (+0x698) = [node] via FUN_18020edd0. Else QApplication::beep (silent).

#### 5.2.2 Other BeginPick callers
- **FUN_18003c250 / FUN_18003c420** [D] = CQAttributeEditor_ModelDocPicker (property editor "ModelDocPicker( TYPE )"
  rows; static_metacall / qt_metacall; vtables 0x181382c60, listener @+0x150 vtable 0x181382e18). Slots: 0 SetValue(const char*
  pBoneName) (combo +0x158 vf 0x178), 1 BeginPick (needs +0x158 combo and +0x188 session else beep;
  BeginPick(picker, +0x190 type, this+0x150, 0); combo Base yellow), 2 OnSelectCurrent FUN_1800b4150(this, 0),
  3 OnOpenNewEditor FUN_1800b4150(this, 1), 4 OnBrowse FUN_1800b4230 (all three: §14.16).
  Listener vf 0 FUN_1800b40d0 (110) [D]: only if result type == +0x190: combo text = name ("" if null), reset palette.
  vf 8 FUN_1800b4140: reset palette.
- **FUN_1800fb520** = picker widget Box Lasso lambda (above, mode 2).
- **FUN_180041290** = picker widget metacall (above).
- **FUN_18004a0f0** (1908) [D] = CQNodeEditor_2DBlend static_metacall (vtables 0x18139a938, listener @+0x50 0x18139aad0).
  Case 10 OnPickAnim(int row, int col): +0xb8 = row, +0xbc = col, BeginPick(picker (session +0x30 → +0xd00), **8 ANIM**,
  this+0x50, 0). Listener vf 0 FUN_18014b900 (200) [D]: type == 8 and row/col (seen at listener+0x68/+0x6c) ≥ 0 and
  (row+1 < rowCount, col+1 < colCount) → table item (row+1, col+1) setText(name or ""); then row/col = −1. vf 8 = nop
  (0x1800320f0: a cancel leaves row/col set). The item text change then goes through OnItemChanged (case 0xb) → FUN_18014acb0
  (row, col) (§14.18, I_CLOSED_G26_MDW.md). Other cases (undo labels): "Removing row %d", "Insert row before row %d", "Append row after row %d",
  "Removing col %d", "Insert col before col %d", "Append col after col %d", "Expand By One", "Change 2DBlend Row Pose
  Param: %s", "Change 2DBlend Col Pose Param: %s".

#### 5.2.3 Name picks completed from the trees (no BeginPick)
- CQOutlinerTreeWidget mousePressEvent FUN_1800f72d0 (1055) [D] (vtable 0x18138b840 slot at 0x18138b900): picker +0xc0 != 0
  → item under the cursor, node = item+0x40, name = node vf 0xb0(type); non-empty → FUN_180250fe0(picker, type, name);
  the event is accepted either way (no selection change). Without a pick: button == 4 (middle) on an item whose vf 0xb0(8)
  is non-null → QDrag with mime "MODELDOC_PICK_TYPE_ANIM" = the anim name (row pixmap from the delegate); else base press.
- CQOutlinerTreeWidget metacall FUN_180040d80 [D partial]: moc order SetFlatView(0), OnTreeSelectionChanged(1),
  OnItemEdited(2), OnItemActivated(3), OnTreeMenuRequested(4), OnItemExpanded(5), OnItemCollapsed(6). Case 3 during a pick: same
  name test → FUN_180250fe0.
- CQPreviewOutlinerTreeWidget mousePressEvent FUN_18013de30 (244) [D] (vtable 0x1813981f0, compiled preview outliner):
  session = (this+0x38)+0x68; picker +0xc0 != 0 → item+0x48 (compiled item) vf 0xb0(type) non-null → FUN_180250fe0; accepted.
  No pick: QTreeView::mousePressEvent; click on empty space → FUN_18022f8e0(session) ("Deselect All": undo step + clear FUN_1805e9580 when the set FUN_180059920 is not empty; then always empties the
  compiled selection FUN_1801f0100 and the input skeleton's set).
- **Outliner go-to states** (delegate paint FUN_1800f4940 [D lines 137-145, 212-222]): state = 0 unless picker && +0xc0 != 0;
  then node vf 0xb0(type) null or "" → 2 else 1. State 2 → italic + grey pens; state 1 → green, brighter when the item is
  tree+0x30. Already ported exactly as outliner-view.ts rowLook (only the controller is missing). The tree also re-reads on
  PickBegun / PickCancelled / PickCompleted: FUN_1800f24e0 (1468) [D] (mode 2 registration) subscribes LAB_1800f62c0 to all
  three via FUN_1800f9d50 / FUN_1800f9e70 / FUN_1800f9f90 (unsubscribe 0x1800f9de0 / f00 / fa020); LAB_1800f62c0 →
  0x180a5be00: tree +0x30 = the item under the cursor, viewport update, vf 0x2e8, signal 0 (hooks/use-pick.ts, use-tree-hover.ts). FUN_180139b90 (compiled preview outliner) and FUN_1800f9400 / FUN_18013fb90 also
  (un)subscribe to the three pick events (listener lists only).

#### 5.2.4 CModelDocWizard_SetArrayAttrFromPickType (vtable 0x1813f8890) — not a pick
vf 8 FUN_18029c460 (1457) [D]: params KV3 "target_attribute" (string, empty → return 1) and "pick_type" (int, must be
1..0x1d). Per node (CModelDocAtom): attribute = FUN_1805ebcb0(node, name); attr vf 0x28 == 0xd (string array) → vf 0x50
array; array vf 0x30 (resizable). Names: pick_type 8 and compiled preview (+0xbd8)+0x100 anim list non-empty → each compiled
anim's vf 0xd0 in list order; else FUN_180251d40(picker, type) (the pick-name table, sorted FUN_1800b1ad0). Clear the array
(vf 0x18(0, count) when count > 0), append every name (vf 0x10(i) → element vf 0x48 → vf 0(name, 0)); if anything was
removed or added: FUN_1805f6bf0(node, 4) and the result becomes 0. Returns 1 when nothing changed. No undo label of its
own (the caller's).

### 5.4 Functions outside this area seen (sizes)
Called by the tools. Most are named with what they do next to the code or the section that uses them. [O: known only by how they are
called, bodies not read: the KV3 / schema writers FUN_180af0630, FUN_180af1410 (outline in MODELDOC_DOCUMENT.md), FUN_180af16f0; the
event bus FUN_180b7dca0, FUN_180b7e1a0, FUN_180b7e320, FUN_180b7e450; screen text FUN_180b147f0; FUN_18091d5a0; the handle and
attribute lookups FUN_1805ebcb0, FUN_1805ebf90. Nothing in the port waits on them.] FUN_18016b960 returns +0x48; FUN_1805eb430
compares a handle with a node's (+0x30 .. +0x38) and FUN_1805eb050 stores it.
toolscene / toolframework (hammer static-lib twins, match.json): FUN_180b19ff0 66 (=hammer 0x181420460), FUN_180b1a550 90,
FUN_180b1a040 625 (=0x1814204f0 ChangeNotify_MarkDirty), CLasso: FUN_180b1e930 Cancel 57, FUN_180b20440 Begin 324,
FUN_180b21f10 AddPoint 154, FUN_180b1ef80 active 9, FUN_180b1ef50 point 39, FUN_180b1f4d0 Draw 322 (ported lib/lasso),
FUN_180b16e80 world text 550 (=0x18141c800), FUN_180b147f0 screen text 323, FUN_180b117b0 points 143, FUN_180b11970 line 19,
FUN_180b46a00 screen→ray 296, FUN_180b1b410 21 / FUN_180b1b3d0 19 camera pos / angles, FUN_180b3a540 266 / FUN_180b356b0 71
scene trace, FUN_180b2fc30 143 bone matrices, FUN_180b34bb0 143, FUN_180b393d0 112, FUN_180b7e320 129 / FUN_180b7e1a0 /
FUN_180b7e450 / FUN_180b7dca0 event bus, FUN_180a4b5c0 100 [D], FUN_180a46d50 100 / FUN_180a46dc0 101 palette.
KV3 / schema: FUN_180aded50 146, FUN_180adee30 23, FUN_180af0630 227, FUN_180af1410 225, FUN_180af16f0 88, FUN_180aeedf0 45,
FUN_180ae29e0, FUN_180aee540, FUN_1800911a0 149. Model (meshsystem/modellib): FUN_18091d8f0 43, FUN_18091d800 21, FUN_18091d5a0 15,
FUN_18091d850 147, FUN_18091d100 35, FUN_18091b6c0 72, FUN_1801b2120 4, FUN_18016b960 4. Math: FUN_18052b040 471, FUN_18052cc10 527,
FUN_18052e970, FUN_180526f40, FUN_180526cd0, FUN_18052ea30, FUN_18052c6d0. Document (modeldoc_utils): FUN_1805e2a30 176,
FUN_1805e3ae0 64, FUN_1805e1440, FUN_1805ea3b0 33, FUN_1805e9580, FUN_1805e0f20 27, FUN_1805de1b0 435, FUN_1805ebcb0, FUN_1805f6bf0,
FUN_1805eb430 33, FUN_1805eb050 16, FUN_1805ebf90 113, FUN_1805ec8d0 72. Session: FUN_18022b3d0 195 status, FUN_18022f980 184
[D partial], FUN_180233400 1396 [D partial], FUN_18022f8e0 149 Deselect All, FUN_18012b3f0 357, FUN_1801f0100 2545,
FUN_180251ba0 413, FUN_180251d40 804 [D partial], FUN_1802519c0 200, FUN_1800ee0f0 838 options dialog,
FUN_1800a19d0 menu add, FUN_18014acb0, FUN_1800b4150 / FUN_1800b4230. RTTI dynamic_cast FUN_180bf75c0 358.

### 5.5 Open items
- Closed 2026-12-19 (§6.3a): +0xb4 = 4.0 from the inline constructor at 0x1802248dc; +0xac is read at 0x1802a0291. The
  0.05 rule is a facing factor clamp(−n·dir, 0, 1) of the skinned normal (FUN_18029eb70).
- Closed 2026-12-19 (§6.7): FUN_18029f1a0's preview-list part and distance factor, FUN_1802a0b50's relative-transform
  maths and setters, the options schema strings (field records at 0x181721b60..).
- Closed 2026-12-25 (I_CLOSED_G30_MODELDOC.md): LAB_1800f62c0, the three subscriptions, FUN_1801f0100, FUN_180251ba0,
  FUN_18012b3f0.
- Re-entrant restore during a pick: tool-stack.ts keeps Hammer's order (slot written, old tool's vf 0x60, which runs
  CancelPick's SetActiveTool inside the outer call), so the browser ends in the state Hammer ends in.
- Which helpers the session's hit list (vf 0x78 argument) holds is the selection tool agent's area (helper vf 0x40 etc.).

## 6. Tool_VertexAttachment and Create Attachment From Vertex
### 6.0 Tool_VertexAttachment (vtable 0x1813f0490; render @+0x10 vtable 0x1813f0458) + wizard + menu

### 6.1 Entry FUN_1802a1770(session, withOptions) (1226) [D]
Callers: wizard CModelDocWizard_CreateAttachmentFromVertex vf 0 = vf 8 = FUN_1802a1c40 (21): FUN_1802a1770(arg2 = session, 1),
returns 0; window metacall FUN_180046fe0 (Tools menu split action, FUN_180a6d740): main → FUN_1802a1770(wnd+0x130, 0),
"(Options...)" → (wnd+0x130, 1).
1. session null → return. doc +0x118 null → FUN_18022b3d0(s, 4, "No active model document.").
2. preview +0xbd8 null, or preview+0x288 obj with byte (+0x18) bit 1 set → (4, "No preview model to pick a vertex from.").
3. preview+0x288 null, its model (*obj) null, or bone count FUN_18016b960(model+0x130) ≤ 0 → (4, "This model has no bones  •
   creating an attachment from a vertex needs a skeleton to bind to.").
4. withOptions: dialog FUN_1800ee0f0 (838, MODELDOC_WINDOW.md, `VertexAttachOptionsDialog.tsx`) on the static options DAT_181ce5cf0 with schema
   "CreateAttachmentFromVertexOpts_t" (title from the schema's display name "Create Attachment From Vertex Options");
   exec != 1 → return.
5. tool = dynamic_cast(session+0xd20 → CModelDocEditorTool_VertexAttachment); copy options: tool+0x98 = (align == 1),
   +0xa0 name (empty → "attach"), +0xa8 max influences clamped to [1, 3], +0xac show-preview byte, +0xad hide-config byte.
   If not running (+0x90 == 0): +0xb8 = active id of the stack, +0xbc = stack index. +0x90 = 1, +0xc0 (hover valid) = 0.
6. Inline SetActiveTool(id 5) (same body as FUN_1802322a0, ActiveToolChanged {old, 5}); focus 3D widget.

Options (static, init FUN_18000a4e0 [D]): +0 title CUtlString, +8 m_Name = "attach", +0x10 m_eAlignMode = 0, +0x14
m_nMaxInfluences = 3, +0x18 = 1, +0x19 = 1. Schema strings: VertexAttachmentAlignModeSchema_t {VTX_ATTACH_ALIGN_NORMAL = 0
"Surface Normal" "Orient +X along the surface normal, using the mesh tangent for a secondary axis (world up as a
fallback).", VTX_ATTACH_ALIGN_MODEL = 1 "Use the identity orientation (model space, Z up)."} (values from the enum table at
0x1813faf18 / 0x1813f9170 in the wizard vtable's neighbourhood); fields m_AttachmentName{m_Name} "Attachment Name"
(flattened row), m_nMaxInfluences "Max Influences" (1-3), m_eAlignMode "Alignment", m_bHideConfigModels "Hide Config Models",
m_bShowPreview "Show Vertex Preview". +0x19 = hide-config (used by Activate); +0x18 = show-preview (copied to tool+0xac; read by
FUN_18029f1a0 at 0x1802a0291, §6.3a). Schema offsets (field records 0x181721b10…): m_AttachmentName +8,
m_eAlignMode +0x10, m_nMaxInfluences +0x14, m_bShowPreview +0x18, m_bHideConfigModels +0x19.

### 6.2 Slots
| vf | addr | size | what |
|---|---|---|---|
| 0x28 | 0x1802203e0 → 0x18029e200 | 335 | descriptor "Tool_VertexAttachment" (cpp line 0xa9, hash 0x93b8aff8): CreateAtVertex phase 5 → LAB_18029e940; Cancel phase 5 → FUN_18029e960 (phase from FUN_1802a8640 storing at cmd+0x180 = 0x40+5·0x40) |
| 0x48 | 0x1802203f0 | – | `return 5` (tool id) |
| 0x50 | 0x18020bbb0 (base Init) | 95 | +0x18 session, renderable +0x28 hidden |
| 0x58 | 0x18029e350 | 269 | Activate |
| 0x60 | 0x18029e460 | 162 | Deactivate |
| 0x78 | 0x18029e5e0 | 233 | hover (ignores the hit list, own trace) |
| 0x80 | 0x180032100 | – | none |
| 0x88 | 0x18029eae0 | 139 | cursor: always tools/images/modeldoc_editor/cursor_crosshair.png |
| 0x90 | 0x18004ff40 | – | return 0 |
| 0x98 | 0x18029ea20 | 178 | context menu: when running adds one item "Finish Placing Attachments" (FUN_1800a19d0, callback object vtable 0x1813f9398 vf 8 = FUN_1802a8ea0 = Finish) |
| render 0x10 | 0x1802a1060 | 1808 | draw |

- Activate [D]: +0x20 = 1, show renderable. If running: if hide-config (+0xad) and not yet hidden (+0xb0 == 0): +0xb1 =
  session+0xc0c bit 13 (0x2000, "Show Config"); if it was set: +0xb0 = 1, clear the bit, FUN_180b393d0(scene) (112, I_CLOSED_G26_MDP.md), fire
  ModelDocEvent_SessionRenderFlagsChanged_ FUN_18023dc80(flags). Then status FUN_18022b3d0(s, 2, "Click a vertex to create an
  attachment  •  Esc or right-click to finish").
- Restore config FUN_18029e510 (206) [D]: if +0xb0: +0xb0 = 0; preview exists → bit 13 = +0xb1; changed → same refresh + event.
- Deactivate [D]: +0x90 = 0, +0xc0 = 0, FUN_18029e510, fire CommonToolEvent_SessionStatusMessage_t FUN_18023dfa0 with "" (clears
  the status), +0x20 = 0, hide renderable.
- Finish = Cancel FUN_18029e960 (188) = FUN_1802a8ea0 (192) [D]: running only: +0x90 = 0, +0xc0 = 0, restore config, status "",
  FUN_1802322a0(session, +0xbc, +0xb8) (back to the saved tool). "Right-click to finish" = the context-menu item.
- CreateAtVertex LAB_18029e940 [D asm]: running && hover valid (+0xc0 byte) → FUN_1802a0b50(tool, tool+0xc0).

### 6.3 Hover FUN_18029e5e0 → FUN_18029f1a0 (6256) [D partial]
Hover struct (tool+0xc0, 0xa8 bytes, dtor FUN_180225270, copy FUN_18029e6d0 609, a member copy): +0 valid; +4 position vec3 (model
space); +0x10 normal; +0x1c tangent; +0x28 mesh name CUtlString (V_FileBase of the mesh's name, FUN_18091d850); +0x30 influence
count; +0x38 bone names CUtlString[3]; +0x50 weights float[3] (normalised to sum 1); +0x60 {n, +0x68 vec3*} preview points;
+0x78 {n, +0x80 float*} per point distance factor; +0x90 {n, +0x98 float*} per point weight.
FUN_18029f1a0 order: needs preview +0xbd8, model (preview+0x288 → *), instance preview+0x158 with +0xa8 (scene object) and the
cursor ray (FUN_18022d220); ray end = origin + dir·100000; instance transform at instance+0x60 (pos + quat);
FUN_180b3a540(query, view, ray, 0) (266) + FUN_180b356b0(sceneObj, query, 0, &xf, 0, −1) (71; both §6.3a, §14) trace the **compiled model's
render meshes** in the scene; nearest hit (0xd0-byte results, t at +0x14, point +0x18, normal +0x24, mesh +0x30) transformed into
model space; bone matrices FUN_180b2fc30(sceneObj, 1, &n) (143); then per mesh / draw (FUN_1801b2120 count, FUN_18091d8f0,
FUN_18091d5a0 mask, FUN_18091d800, FUN_180b34bb0 skinned positions) the vertices within radius tool+0xb4 (+0xb4 = 4.0,
§6.3a) are gathered, cap **400** points (FUN_1802a8780), candidates need weight ≥ **0.05**; the closest one is the
picked vertex. Skinning: 4 weights per vertex, 12 when the mesh's +0x128 > 4; mesh bone → model bone through the remap table;
same bone summed; top tool+0xa8 bones by weight (names FUN_18091d100(model+0x130, i)); weights renormalised. Leaf math: §6.3a, §6.7
(FUN_18029eb70 222 vertex fetch, distance factors).
After the call: valid → copy into +0xc0, else +0xc0 = 0; redraw (FUN_180b1a040(+0x28, 0, 0xff, 1)).

#### 6.3a Hover findings, 2026-12-19 (branch claude/md-preview-p3-p5-9747d9)
- **+0xb4 = 4.0**: written once by the tool's inline constructor in the session setup (FUN_180224160 at 0x1802248dc,
  `mov dword [rbx+0xb4], 0x40800000`), never again (dispscan 0x18029d000–0x1802a9000 finds no other writer). The same
  constructor sets +0xa8 = 3, +0xac = 1, +0xad = 1, +0xb0 = 0, +0xb1 = 1, +0xb8 = −1 (8 bytes), +0xc0 = 0. (Who writes +0xb4: closed.)
- **+0xac (show preview)** is read in FUN_18029f1a0 at 0x1802a0291 (`cmp byte [r15+0xac], 0`): it gates building the
  preview point lists. (Who reads +0xac: closed.)
- Hit: the nearest of the scene query's 0xd0-byte results by t (+0x14, strictly smaller wins; the first of equals
  kept), its point (+0x18) and normal (+0x24) taken into model space by the instance transform (preview+0x158 → +0x60,
  FUN_180064f90 → quaternion + position; point: q⁻¹·(p − pos), normal: q⁻¹·n, both normalised by FUN_180052f60), its
  draw (+0x30) located in the model's mesh list (FUN_1801b2120 count, FUN_18091d8f0(model, i) → draws of 0x70 bytes)
  to restrict the search to that mesh.
- Search per mesh (mesh-group mask FUN_18091d5a0 against the instance's LOD bit, plVar1 vf 0x20), per draw with
  skinning data (+8 vertex records of 0x48 bytes, +0x10, +4 count): FUN_180b34bb0 gives the draw's skinned positions;
  every vertex: d² to the hit point; the smallest d² is the fallback; a vertex with d² ≤ +0xb4² and
  |X·(v − hit)| ≤ +0xb4 · 0.5 (X = the hit normal in model space) joins the candidate list (cap 400; at the cap a
  closer one replaces the farthest).
- **The 0.05 test is a facing factor, not a weight**: per candidate FUN_18029eb70 skins the vertex's normal and tangent
  (bone matrices 0x20 each: quaternion, position +0xc scale; FUN_18052e8c0) and the factor is clamp(−(n · ray dir), 0, 1);
  the picked vertex is the closest candidate with factor ≥ 0.05.
- Influences: the vertex record's bone indices (ushort ×4, ×12 when mesh +0x128 > 4) through the mesh's remap table
  (FUN_18091d5b0, mesh +0xe0 count FUN_180466470) to model bones, weights at record +0x18 (> 0 only).
- Browser data (2026-12-19, branch claude/wizardly-stonebraker-ebe884): thumbsrv /modelanim's `skin` carries, besides the
  4-wide `bi` / `bw`, every influence when a vertex has more than 4 (`n`, `bix` u16 × n, `bwx` f32 × n: all BLENDINDICES /
  BLENDWEIGHT(S) fields in semantic-index order, ModelAnim.cs `Wide`); /model's meshes carry `index` (m_refMeshes) and
  `meshName`, its draws `vb` / `vc` (m_nBaseVertex / m_nVertexCount).

#### 6.7 Port (2026-12-19) [D]
- preview-tools/vertex-attach-skin.ts: bone matrices (QuaternionMatrix · scale, · inverse bind; FUN_18052e8c0 /
  FUN_180529d10), skinned positions FUN_180b34c40 (Σ w·(M·p), weights as stored), FUN_18029eb70 (VectorRotate
  FUN_18052c6d0 of the record normal / tangent, weighted, normalised), the frame FUN_18029dc80.
- preview-tools/vertex-attach-search.ts: FUN_18029f1a0 from the trace on (decompiled 2026-12-19: the hit's mesh restricts
  the search; nearest-overall fallback; candidates d² ≤ r², |N·(v − hit)| ≤ r·0.5, cap 400 with the farthest replaced
  (first of equal farthest); facing clamp(−(n·dir), 0, 1); pick = closest with facing ≥ 0.05 (strictly closer wins);
  influences w > 0 and a valid bone, same bone summed in first-seen order, the cap +0xa8 applied to the merged count,
  top by weight (strictly larger wins), renormalised; preview: max d² over facing ≥ 0.05 candidates (≤ 1e-6 or none →
  1), distance factor clamp(√d² / √max, 0, 1)).
- preview-tools/vertex-attach-create.ts: FUN_1802a0b50 (decompiled 2026-12-19; relative = ConcatTransforms(InvertTransform(
  bone), attachment), QuaternionAngles; setters parent_bone / weight / relative_origin / relative_angles; status text
  0x1813f8cd0 with "s" 0x181398f2c).
- preview-tools/vertex-attach-tool.ts: entry step 5–6, Activate / restore / Deactivate / Finish / CreateAtVertex, cursor,
  menu, render 0x1802a1060 (banner at (17, 17) 0xc8000000 and (16, 16) 0xffffc878; markers 0x180b117b0(2.5, shape 1,
  alpha (1 − dist)·220 + 20 | 0xffc850, b0 1, b1 0, b2 1); axes 0x180b11970 length 3; label 0x180b16e80 at (12, 0)).
- hooks/vertex-attach-session.ts: FUN_1802a1770 (checks 1–4, options dialog components/VertexAttachOptionsDialog.tsx with
  the schema strings at 0x181721bb0..c30: alignment labels "Surface Normal" / "Model"), the LMouse CreateAtVertex
  binding (selection-binds.ts VA_BINDS), Esc → Cancel, the tool's context menu; Tools menu split action (main, "...");
  wizard 0x18000a560 (vf 0 = vf 8 FUN_1802a1c40, wizards/vertex-attach-wizard.ts).
- Session +0xc0c bit 13 ("Show Config") is View Settings +0x90 mirrored by its setter 0x18024cf18 (`btr/bts 0xd`); the tool
  writes the session bit only. The port keeps the bit per session (no reader yet: config / spawn-config attached models are
  not drawn in the port).
- [D 2026-12-23] FUN_18091d8f0's per-draw CPU records (0x70 bytes: +0 triangles, +4 vertices, +8 vertices of 0x48, +0x10
  skin of 0x48, +0x18 indices, +0x20 each vertex's index in the buffer) are CRenderMesh +0x200 (CMeshSystem vf 0xf0 =
  meshsystem 0x1800119a0), made at load by FUN_180029ff0 (called by FUN_180022720 for the tools), one per triangle-list draw
  (FUN_18002af80 16-bit, FUN_18002d740 else). The vertices are those the indices use, once, in first-use order;
  m_nVertexCount only sizes a table (it differs from their number in 3063 of csgo's 18548 LOD 0 draws), nor m_nBaseVertex (always
  0). Meshlets with a vertex past the largest index are appended; no csgo model has meshlets. Skin: weights / 255 or
  / 65535, no weight field → 1 on the first index. `vertsOf` in vertex-attach-search.ts.
- [D 2026-12-23] The mesh's own inverse bind matrices (mesh +0xe8) come with /modelparts (refMeshes[].bones, with the model
  bone of the remap table); vertex-attach-skin.ts `skinMatrices` per mesh.
- Entry check 2's byte (preview+0x288 obj +0x18 bit 1) is the resource handle's error flag: a load that failed sets
  +0x18 |= 0x83 and points it at the error resource (I_CLOSED_G26_HAM.md, 0x180008220). The browser has no compiled model
  then, so the port's one test (a compiled model is loaded) covers both.
- Waits on thumbsrv (stopped for the CS2 content lock): the wide skin and the new /model fields checked on a real compiled
  model, the tool run in the app, perf (hover p95 on vector.vmdl).

### 6.4 Frame FUN_18029dc80(alignMode, normal, tangent, outX, outY, outZ) (1398) [D]
mode 1 (MODEL): X (1,0,0), Y (0,1,0), Z (0,0,1). Else X = normalise(normal) (length < 1e−4 → (0,0,1)); secondary = tangent unless
|t|² < 1e−6 or |X·t| > 0.999 → (0,0,1); still |X·s| > 0.999 → (1,0,0). Z = normalise(X × s), Y = normalise(Z × X).

### 6.5 Create FUN_1802a0b50 (1296) [D]
Needs hover valid and count > 0, doc +0x118, model, instance +0xa8 bone matrices (0x20 each: quat, pos). Frame from §3.4 with
hover normal/tangent, origin = hover position → matrix (FUN_18052b040, FUN_18052cc10; §6.7). Undo **"Create Attachment From
Vertex"** (FUN_1805e2a30). List node FUN_1805e0f20(doc, AttachmentList token FUN_180600e00); attachment = FUN_180031fe0(doc, name
+0xa0, list, 0) → FUN_1805de1b0(doc, Attachment token FUN_1805d3150, name, list, 0) (unique-name create, §6.7). Per influence i:
bone index FUN_18091b6c0(model, name) (−1 / out of range → identity DAT_1818d7fa0); transform relative to the bone
(FUN_180526f40 / FUN_180526cd0 / FUN_18052e970; §6.7); i == 0 sets on the attachment, i ≥ 1 on a new child
FUN_1805de1b0(doc, AttachmentInfluence token FUN_1805d34f0, "", attachment, 0): FUN_1800352a0 parent bone name,
FUN_1805d40b0 weight, FUN_1805d4040 relative origin, FUN_1805d4000 relative angles (setters, 41-53 bytes, §6.7). Then select it
(FUN_1805ea3b0(primary set, att, 1)), FUN_1805e3ae0(doc) (closes the step), status FUN_18022b3d0(s, 5, "Created attachment '%s'
(%d influence%s)  •  Esc or right-click to finish", name, count, count == 1 ? "" : "s"). The tool stays active (place more).
Create failure → FUN_1805e3ae0 only.

### 6.6 Render 0x1802a1060 [D] (this = tool+0x10)
Running only. Screen text "VERTEX ATTACHMENT   -   click to place   -   Esc / right-click to finish" twice via FUN_180b147f0:
at (17, 17) colour 0xc8000000, at (16, 16) colour 0xffffc878. If hover valid: transform xf = instance+0x60; each preview point i
with weight (+0x98)[i] > 0: point (2.5, mode 1) at xf·p, colour rgb(0x50,0xc8,0xff) alpha clamp((1 − dist(+0x80)[i])·220 + 20, 0, 255)
(FUN_180b117b0). Axes from §3.4 (tool+0x98 mode), length 3 units: X 0xff4040ff, Y 0xff40ff40, Z 0xffff8040 (FUN_180b11970). Label at
the point: "[mesh]\n" (when the mesh name is set) + per influence "%s%s (%.0f%%)" (sep "" first, then "\n"; weight·100), size
offset (12, 0), white, −1.0 (FUN_180b16e80).


## 7. Mesh-op side: op mesh, component selection, mesh-op helpers

modeldoc_editor.dll 20261124. [D] = decompiled and read, [O] = not read (reason given). Sizes are Ghidra function
sizes (cg.py chunk sizes differ for split functions). Colours are uint32 as stored; memory bytes are R,G,B,A
(0xAABBGGRR), same convention as MODELDOC_PREVIEW.md.

### 7.0 Where the code lives

- Everything here is **statically linked into modeldoc_editor.dll**. Its imports are tier0, embree3, Qt/CRT only: no
  meshsystem.dll, no modeldoc_utils.dll import. (meshsystem_20261124 and modeldoc_utils_20261124 are in the Ghidra
  project, but this path never calls them.)
- The half-edge mesh library (0x18054xxxx–0x18059xxxx) and the **parametric mesh-op library itself**
  (CModelDocBaseParametricMeshOp evaluate / apply / pick / selection sets, 0x1806cxxxx–0x18071xxxx) are byte-identical
  (masked) to code in **hammer.dll 20261124** and **toolframework2.dll 20261124** (match.json). The helpers
  (0x18006xxxx–0x18009xxxx) are modeldoc-only. hammer.dll in the Ghidra project is 20261112, so the hammer addresses
  below are for the 20261124 binary. No existing port in web/ or docs/ cites any of those hammer addresses (git grep).

| modeldoc_editor | hammer 20261124 | what |
|---|---|---|
| 0x18057c010 | 0x180c81800 | ray trace against a mesh (§4) |
| 0x180555a10 | 0x180c87040 | find stream by type id |
| 0x180567880 | 0x180c6f0f0 | mesh AABB from the position stream |
| 0x180551080 / 0x1805518e0 | 0x180c4f280 / 0x180c4fae0 | edge valid / vertex valid |
| 0x1805500d0 / 0x180550160 | 0x180c4e2e0 / 0x180c4e370 | edge → first / second vertex |
| 0x180548730 / 0x18054d390 | 0x180c469c0 / 0x180c4b620 | mesh ctor / mesh copy-assign |
| 0x1806c8e40 / 0x1806c8c10 / 0x1806f1790 | 0x180f4f020 / 0x180f4edf0 / 0x180f77750 | selection → face / edge / vertex list |
| 0x1806f59c0 / 0x1806f5d00 | 0x180f7bbe0 / 0x180f7bf20 | op Evaluate / MeshOpStack Evaluate |
| 0x180709980 / 0x1807063e0 | 0x180f8fba0 / 0x180f8c600 | FaceByTrace apply / ByLasso apply |
| 0x1806f32e0 / 0x1806f2ce0 / 0x1806f50e0 | 0x180f792a0 / 0x180f78ca0 / 0x180f7b300 | trace pick / lasso pick / lasso KV3 read |
| 0x180545f90 / 0x18055a0b0 | 0x180c44300 / 0x180c63260 | handle set insert / remove |
| 0x1805413c0 / 0x180540820 / 0x180597040 | 0x180c38270 / 0x180c38d80 / 0x180d24fa0 | ray-tri / ray-AABB / polygon triangulate |
| 0x18052a330 / 0x18052b940 | 0x180bf9700 / 0x180bfb7e0 | AngleVectors / VectorAngles |
| 0x180b18ea0 / 0x180b18c20 / 0x180b19a70 | 0x18141e840 / 0x18141e5b0 / 0x18141ff10 | Push/PopRenderMode, SetLineWidth |
| 0x180b11860 / 0x180b11480 / 0x180b164e0 | 0x181415c30 / 0x181415540 / 0x18141b3a0 | 2-colour line / point marker / 3-colour triangle |
| 0x180b75810 | 0x1814de910 | build a render mesh from a mesh (cached) |

### 7.1 The op mesh (+0xc0) and the component selection (+0x2e0) [D]

Layout of a CModelDocBaseParametricMeshOp (vtable 0x1810afc80, 87 slots):
- **+0xb8 = the input op**: the parent parametric op that evaluated it (written by the parent's Evaluate, below).
  FUN_1806c96f0 (97 B) [D] = `(+0xb8 IsA BaseParametricMeshOp) ? +0xb8 + 0x2e0 : null` (the input selection).
- **+0xc0 = the op's OUTPUT mesh**, an embedded half-edge mesh object of 0x220 bytes (+0xc0..+0x2e0; the same 0x220
  object the loaders keep in arrays, ctor FUN_180548730, dtor FUN_1800702c0, copy FUN_18054d390(dst, src)).
- **+0x2e0 = the component selection**, embedded, three hash sets of 16-byte handles:
  vertex set +0x2e0, edge set +0x300, face set +0x320. Each set (rel. offsets): +0x04 flags/capacity, +0x08 entry
  array (0x18 bytes per entry: int at +0 (< 0 = free slot), the 16-byte handle at +8), +0x10 count, +0x14 slot count.
  Handle word 0: index in bits 0..26 (0x7ffffff = invalid), generation in bits 27..31; validated against the mesh
  table at mesh+0x38's +0x20 (stride 0x18, +8 = handle) and its +0x18 count. Hash for insert/remove (FUN_180709980):
  `h = (x>>16 ^ x) * 0x85ebca6b; h = (h>>13 ^ h) * 0xc2b2ae35; h = h>>16 ^ h` with x = handle word 0.
  Readers (each 535 B, [D] shape): FUN_1806f1790 vertices (+0x00 set), FUN_1806c8c10 edges (+0x20), FUN_1806c8e40
  faces (+0x40): append every live entry's 16-byte handle to a CUtlVector.
- **+0x588 / +0x590** (MeshOpStack only): cached source id (FUN_18054c690(mesh)) and a revision sum; **+0x368** cached
  result mesh of the stack (FUN_1806f5d00). (+0x368.. are op-specific attrs in other classes, e.g. lasso_loop.)
- Not saved: +0xc0 / +0x2e0 / +0xb8 are runtime only. The class attribute tables (modeldoc_nodes.json) hold only
  node_name, disabled, position (+0x340), angle (+0x34c) plus the op's own keys; no attr covers +0xb8..+0x340.

#### Evaluation order [D]
- FUN_180826420 (1338 B) applies a mesh file node's BaseMeshModifier children (IsA type FUN_18082fef0) and walks the
  parents (FUN_1805f4b10); for each enabled one (FUN_1805f5ba0 = node or an ancestor has +0xa8 `disabled` set → skip)
  calls **vf 0x290(mesh, …)**. Callers: FUN_180698dd0 (1401 B; loads a RenderMeshFile through DAT_181aacfa8 vf 0x58,
  collects its BaseMeshModifier children, applies them per loaded mesh), FUN_18061f4d0, FUN_1806a2f70, FUN_18069a320
  Who runs them: 0x18069a320 ← PhysicsPreviewRenderMesh's vf 0x70 0x18009acb0, PhysicsMeshFromRender's vf 0x290 / 0x208
  (0x1808e7600, 0x1808e7710), 0x18086be20; 0x1806a2f70 ← 0x18008dc30 (called by MeshStreams' vf 0x70 0x18008c800) and VSNAPFile's vf 0x1f8
  0x1806a3260; 0x18061f4d0 ← FUN_18020bf30 (each RenderMeshFile's +0xb58 entry, from FUN_18020c970: session
  document changes and the end of a drag), 0x1806207d0, 0x180620880, 0x180666060, 0x180784570; FUN_180698dd0 ← the hull / mesh file
  nodes (0x180697e70, 0x180699350).
- **MeshOpStack vf 0x290 = FUN_1806f5d00** (335 B): rev = FUN_1806c9910(node,1) (+ the same for FUN_1806f14f0(node)
  if any). FUN_1806c9910 is a content hash, not a counter: the op and, with the 2nd argument 1, the ops before it
  (0x1806c78d0); seed 0x3501a674, each op's class name (vf 0x100) and each attribute's text (murmur2) mixed in, plus the
  count of parents and Σ vf 0x298;; src = FUN_18054c690(mesh). If +0x590 ≠ 0 and == rev and src == +0x588 and the cached
  mesh +0x368 is valid (FUN_180551810 == 0): copy +0x368 into the mesh, vf 0x100, DevMsg
  "  Top-level Mesh Op '%s' returning a cached result.\n", return. Else: if FUN_1806f14f0(node) set its +0xb8 =
  node and run its vf 0x290; then FUN_1806f59c0(node, …); copy the result to +0x368; +0x588 = src; +0x590 = rev.
- **Base op vf 0x290 = FUN_1806f59c0** (808 B): if not disabled (FUN_1805f5ba0):
  1. vf 0x2a0 (= FUN_1806f5e50 for every op: tail-calls **vf 0x2a8 = the op's Apply(mesh, …, errorList)**), which
     edits the running mesh in place;
  2. **FUN_18054d390(node+0xc0, mesh)**: +0xc0 = the mesh after this op (its output);
  3. collect the children (+0x78 count, +0x80 array) that IsA BaseParametricMeshOp, recursing through children whose
     vf 0x188 or vf 0x190 is true (FUN_180094e60(child, list, 0, 2));
  4. for each, in order: child+0xb8 = node; **FUN_180715760(child, node+0x2e0, mesh)** (800 B [D]: clears the child's
     three sets (FUN_1806bcb70) and copies the parent's vertex / edge / face handles that are still valid in the mesh,
     FUN_1805518e0 / FUN_180551080 / FUN_180551860); then child vf 0x290 (recursion).
  So a child op starts from its parent's output mesh and output selection; it edits +0x2e0 in its Apply, then stores
  its output mesh in +0xc0.

#### 7.1a The source meshes the chain starts from (2026-12-19, partial) [D]
Every function here has a masked-identical twin in hammer.dll 20261124 and toolframework2.dll 20261124 (match.json).
No branch has ported any of them (git grep of both addresses).

- FUN_180698dd0 (= hammer 0x180fd4ed0): loads the RenderMeshFile through DAT_181aacfa8 vf 0x58 into a loaded-file
  document, then runs FUN_1806225a0 (= 0x180db16d0) and FUN_180826420 per mesh.
- FUN_1806225a0 → FUN_180621a00 (= 0x180db0b30): collects the loaded document's nodes (doc +0x78 list) of the
  FUN_180786320 type. Each node holds a 0x220 half-edge mesh (node vf 0x1c8).
  - FUN_1806211c0 sets up the name filter: param_1 +8 / +0x10 is a list of names compared case-blind, and *param_1
    selects whether the list includes or excludes.
- FUN_180621350 / FUN_180622a90 (= 0x180db04b0 / 0x180db1bc0): the skinning checks.
- Per mesh, FUN_180623ed0 (= 0x180db2750):
  - a node whose name is in the symbol table (+6) and that is unskinned (FUN_180144080(…, 7)) or "__autoskinned" gets a
    copy of the mesh, rigid-skinned by FUN_18057adb0 to the bone named after the node ("boneIndicesAndWeights$0";
    corrected 2026-12-19: not a meshID rename, the meshIDs stay), then appended (FUN_180561ba0);
  - otherwise the error "Unexpected skinning defined on mesh %s".
- Then FUN_18052c030 (scale) and FUN_180563850.
- Face meshID: FUN_18054f750(face) = face table +0x170 entry +0x10 (the index); the name is FUN_18054f7f0(mesh, index),
  from +0x1e0 / +0x1e8 (entry +8).
- Done 2026-12-19, in order: the loader (§7.1b, ported §7.1c), FUN_18057adb0 (read: bone weights only), the trace
  FUN_18057c010, the op walk with the selection Applies (§7.1c), the content route (§7.1b).

#### 7.1b The source-file loader (modeldoc_utils.dll 20261124, 2026-12-19) [D]
- **DAT_181aacfa8 is ModelDocUtils001** (modeldoc_editor's interface table 0x1812538a0 / a8; modeldoc_utils
  registration 0x1800010b0, factory 0x180069690 → the singleton 0x180e59958, vtable 0x180c49c58).
  - Its vf 0x58 (0x180069800) returns +0x28, the **loaded-file cache**: created in Connect vf 0x18 (0x1800696a0,
    0xd0 bytes, vtable 0x180c49868), destroyed in vf 0x20 (0x1800697a0, FUN_180060840).
  - Cache vf 0x10 = **Load(path, type, errors, sourceNode, mode) 0x180061ad0**; vf 0x20 (0x180060cf0) = the entry's
    document (+0x18 table, stride 0x90, +0 = document).
- **Load 0x180061ad0**, in order:
  1. An absolute path → "Absolute paths forbidden: %s".
  2. FUN_180060f00 resolves the path through the file system's "CONTENT" search path (RelativePathToFullPath,
     FixupPathName '/'); an empty result → "Bad content path: %s".
  3. Type 1 with ".nocompile." in the path → "File is not a valid input; contains \".nocompile.\": %s".
  4. CRC32 of the file (FioGetFileCRC32, 1 MB) and the source node's id (FUN_1806de100).
  5. Listeners (+0xb8 / +0xc0) are told; FUN_180060d40 looks up a cached entry by (path, type, crc, id). A hit bumps its
     use count (+0x2c), re-reports its dependencies and replays its saved messages; return its index.
  6. Otherwise a new document (0x440 bytes, FUN_1801fd4e0(doc, 2, 0, 0)) is filled by type:
     - 1 (mesh source): **FUN_1800621e0**;
     - 2 and 6: FUN_180062620;
     - 3: FUN_180203fe0;
     - 4: geometry cache, `.abc` only (otherwise "Unsupported geometry cache file type extension :: %s").
  7. On success the entry is stored (+0 doc, +0x20 path, +0x28 type, +0x2c count 1, +0x30 crc, +0x34 id, +8
     dependencies, +0x40 messages). On failure the document is freed.
- **FUN_1800621e0 (type 1)**:
  1. **LoadModelFile 0x180015380**(path, scale 1.0, rotation DAT_180c49910 = (0, 0, 0), 1.0, deps, &err). It picks the
     reader by extension (V_stricmp_fast):
     - `smd` → LoadSMDModel FUN_18001c250;
     - `obj` → LoadOBJModel FUN_1800167a0;
     - `fbx` → LoadFBXModel FUN_1800164d0 (fbx2dmx ctor FUN_18017cd00 / convert FUN_18018da00: instruction for
       instruction hammer's 0x18068ef10 / 0x18069f840, so `lib/mesh-import/fbx-reader.ts` is the reader);
     - `dmx` → LoadDMXModel FUN_180015e50 (reads `model`, `skeleton`, `makefile`, `combinationOperator`);
     - anything else → "LoadModelFile( \"%s\" ) Failed: Unknown/unsupported geometry/model format in specified filename,
       Supported types: FBX, DMX, SMD, OBJ".
     A loaded model then goes through FUN_1805b9670(model, scale ×3, −rotation, 0, 1e-5).
  2. FUN_180140070(model, 0); FUN_180063970(model, doc, …) builds the document's nodes (one per mesh dag, names
     deduplicated with "%s_duplicate" / "%s_duplicate%d"); each skinned bone gets its node (FUN_180200280).
  3. **FUN_180064a00** converts each DmeMesh: for each mesh dag, the node (FUN_180200280 by name) gets its 0x220
     half-edge mesh (node vf 0x1d0) from **FUN_18014a2e0 → FUN_180149960**. A failure reports
     "%s (mesh %i/%i): Failed to load - %s". An auto-skinned mesh gets the key `__autoskinned` = "1".
  4. A failure overall → "Failed to load contents of input mesh file: %s". Then the `combinationOperator`
     (FUN_1800652e0 / FUN_180065510) and g_pDataModel vf 0x318 (unload).
- **FUN_180149960 is ModelDoc's own CDmeMesh → half-edge converter**; it is not hammer's 0x1815d83a0, and hammer has
  no copy of its error "Mesh '%s' missing position values".
  - It needs a position field (DmeVertexData +0xf0 ≥ 0), else that error.
  - The polygons come from FUN_180148ad0 and are built by FUN_1801a8370.
  - The **meshID table**: for each face-set name (local list), FUN_1801a8240 adds an entry, FUN_1801b2430 sets its
    name to the face-set name and FUN_1801b2460 to the mesh's name (+0x18). These are the names
    FUN_18054f7f0 reads.
  - Streams: FUN_180145db0 / 1461f0 / 1466d0 / 1469b0 / 145b10 / 146c70; the per-delta streams FUN_180144390 /
    1449b0 / 144ff0 / 1454f0 / 143d70; then FUN_18014ac50.
- The server serves the source files: `/api/content` takes `.fbx` / `.dmx` / `.smd` / `.obj` under the content tree,
  read-only, in the CONTENT search order (addon, then csgo).

#### 7.1c The input mesh, the op walk and SelectByMeshID's pick (ported 2026-12-19) [D]
Code: `web/src/features/modeldoc/mesh-source/` (md-source-model, md-dme-mesh, md-input-mesh, md-op-input, md-mesh-trace,
md-mesh-pick); tests next to them.
- **Loader** (md-source-model.ts): LoadModelFile's readers by extension: fbx → `importFbx` (fbx2dmx is hammer's); obj
  → `readObj` (FUN_1805bead0 is 60/60 instructions hammer's FUN_181147210); dmx → `readDmx`. The model pick FUN_180015890
  (root DmeModel, else "model", else "skeleton"). ConvertToAxisSystem FUN_1805b81f0(model, 0) (80/80 hammer's
  FUN_181141c60 = `convertToAxisSystem`). FUN_1805b9670 with scale 1 and no rotation only sets the "bind" base state.
- **FUN_180064a00 / FUN_1800646d0**: dags pre-order (the model, then "children"). Local = QuaternionMatrix FUN_180199630
  (orientation +0xb0, position +0x98, no scale); world = ConcatTransforms FUN_180194380(parent, local); a dag without
  a transform keeps the parent's; the root's parent is identity (DAT_180c46010).
  - A DmeMesh shape gets a Mesh node: FUN_180200280 → FUN_180200440 named by FUN_180202a60 (sanitize, empty → "Node",
    unique in scope 0, `node-names.ts`). When V_stristr_fast(shape, node name) is null, FUN_18008c220 keeps the shape
    name as the original (+0xc0).
  - Conversion FUN_18014a2e0 → FUN_180149960; unless MatricesAreEqual FUN_180195560(m, identity, 1e-5), FUN_1801bf4b0
    transforms the positions (VectorTransform FUN_180196ef0: (m3 + m1·y) + (m2·z + m0·x)). An error: "%s (mesh %i/%i):
    Failed to load - %s", 1-based.
- **Assembly FUN_1806225a0** (md-input-mesh.ts):
  - The filter FUN_180621a00 over the doc root's Mesh children, by IsIncluded (`import-filter.ts`):
    - exclude_by_default 0: without an original name, the name decides; with one, both must be included.
    - exclude_by_default 1: the original name, then the name.
    - The "Mesh Filter Affects Duplicate Input Mesh Names" lines go to the error list only.
  - The append FUN_180561ba0, also through FUN_180623ed0 (rigid skin, FUN_18057adb0):
    - an empty source does nothing; an empty target becomes a copy (FUN_1805492d0);
    - else FUN_1805602b0: entries are merged case-blind on (material, meshID) by FUN_180551c10; −1 stays −1.
  - Then the scale FUN_18052c030(s, s, s) + FUN_180563850, with s = import_scale (+0xc8, default 1).
  - None kept: "No meshes selected".
- **Op walk FUN_180826420(vf 0x290 = 1 for RenderMeshFile, …)** (md-op-input.ts):
  - The children that IsA BaseMeshModifier (FUN_18082fef0) run in order. A Folder (vf 0x188) or Prefab (vf 0x190) adds
    its own (FUN_180697540 → FUN_180697560 mode 0).
  - The parent walk FUN_1805f4b10 runs only for 0, which a RenderMeshFile never returns. Disabled ops (FUN_1805f5ba0,
    self or an ancestor) are skipped.
  - Base vf 0x290 FUN_1806f59c0: Apply (vf 0x2a0 → vf 0x2a8); the mesh copied to +0xc0; then the children that IsA
    BaseParametricMeshOp (FUN_1806ed360, folders through FUN_180094e60) with +0xb8 / the selection FUN_180715760.
  - The 16 selection Applies write only their +0x2e0 selection sets (FUN_1807175a0 / 716b60 / 716de0) and messages.
    Every function they hand the mesh to was read for stores through that argument: there are none. These are 25
    functions, FUN_180546d80 … FUN_1805768b0, and the 300-line ones were read to the 300-line decompile limit. So the
    mesh passes through them unchanged.
- **SelectByMeshID vf 0x178 FUN_1806f3060**:
  1. The KV3 {position, direction}; end = d·10000 + p per axis (float).
  2. FUN_18057c010(+0xc0, start, end, 0, cull 0).
  3. On a hit, the face's meshID (FUN_18054dbe0 → FUN_18054f750 / FUN_18054f7f0). Empty or already listed
     (IsEqual_FastCaseInsensitive) → nothing; else the undo step "Pick MeshID '%s'" (FUN_1805e2a30), PreChange, the
     append (FUN_18006a400), notify 4.
  4. Browser-only: the op's mesh is built when the pick needs it from `/api/content`, cached per path and per
     (path, filter, scale); the change lands once it is read.
- **Stream-only ops and the stack (2026-12-19):** UV Map Planar (0x180712580 → FUN_18057e8d0), UV Map Planar Custom
  (0x1807126c0) and Assign Vertex Pivot Data (0x1806f7a90) read positions from the vertex stream set (FUN_180555020,
  mesh +0x38) and write only their output stream in the corner set (FUN_18054dcb0, +0xb0; found V_stricmp_fast by
  FUN_180555a80 or added by FUN_180555310), so the mesh passes on. Mesh Operation Stack's vf 0x290 FUN_1806f5d00 first
  runs the op FUN_1806f14f0 names (stack_instance_name +0x360 in BaseParametricMeshOp's scope, IsA, not the stack),
  with no disabled check of its own, then FUN_1806f59c0 for itself; its Apply 0x18070fbf0 writes only its selection.
  An op holds its last run's mesh. A RenderMeshFile with no filename still runs the walk (empty source document
  FUN_1805db3e0, "No meshes selected", walk at 0x180620705). RenderMeshAppendRenderMesh adds a second walk over the
  named file's ops (0x180620698) [not ported].
- Census of CS2's content (every .vmdl source under content/ and sdk_content/): one file has mesh ops,
  content_examples/breakable_glass/breakable_glass_01.vmdl (two Stacks, Box Primitive, Voronoi Plane Primitive,
  Inflate, Select in Box, Vertex Sine Wave, Select All, two UV Map Planar Custom, Assign Vertex Pivot Data); no file
  uses Select by MeshID.
- The op mesh (ported 2026-12-19, web/src/features/modeldoc/mesh-source/md-handle-mesh.ts, md-op-*.ts) [D]: four handle
  tables (vertices +0, corners +0x78, edges +0xf0, faces +0x168; dense rows, slot table, FIFO free list, gen << 27 |
  slot handles, 0x7ffffff invalid) with their stream sets; alloc FUN_180549cd0 / 549980 / 5492f0 / 549640, free
  FUN_180552ac0 / 552ca0 / 552f60 / 553120 (last row swapped in, gen + 1); AddVertex FUN_18054b880, AddFace
  FUN_18054aa40 (a corner list per vertex, newest first, +0x50), find edge FUN_18054ddb0, find-or-add FUN_18054ed30,
  vertex edges FUN_180547180 (hash-table bucket order), vertex faces FUN_180548150, edge use count FUN_180547a00;
  removal: unlink FUN_18054d5e0, corner FUN_1805537e0, face FUN_1805532f0, vertex FUN_180553e90; merge FUN_180551f10 →
  FUN_180552320 → FUN_180554600 per face; the weld FUN_18057f090 (CVertexKDTree); copy FUN_18054d390; append
  FUN_180561ba0 → FUN_1805602b0 (an empty source does nothing, an empty target becomes a copy FUN_1805492d0; else
  each table's elements in dense order get new elements, free slots first (FUN_18055ec60), the source streams go to
  the same-named stream or a new one (FUN_180555510; a same-named stream of another type stops it), the handles are
  remapped and the entries merged by both names, FUN_180551c10); flip FUN_18054ee80 (each face from its first corner:
  the corner takes its previous corner's edge, next / prev swap); face complement FUN_180576250. Stream rows follow
  the class table 0x1810afbf0 (COUNT / CLASS per type, md-handle-mesh.ts); a stream name is unique, case-blind
  (FUN_180555310 returns −1 for a second one). Not reached by any ported caller, and so not ported: the face split
  FUN_18054a020 (the weld only ever joins a box vertex to an earlier one of another face; md-op-weld.test.ts runs boxes
  with each axis 0, 1e-5, 2e-4 or 10 and would throw if it were reached), the stream blend FUN_180550670 (t < 1) and
  the merge flags 1 / 2 (Inflate removes with flag 0 and appends with FUN_180561ba0; Voronoi does not weld).
  The reader's MdMesh is rebuilt from the tables after an op that changed them (md-op-convert.ts), with the vertex and
  corner streams (`vstreams`, `cstreams`: one row per corner of `faces`, loop order) and the bones an op added.
- Op selections (md-op-selection.ts) [D]: three CUtlHashtables at +0x2e0 / +0x300 / +0x320 (minimum 32, ctor
  0x1806bc3c5); set from a list FUN_1807175a0 / 716b60 / 716de0 (clear, keep capacity, insert), a child's assigned from
  its parent's FUN_180715760 (FUN_1806bcb70, then the parent's entries that are no longer elements removed,
  FUN_18055a0b0); modes add / subtract / invert FUN_1806be430 / 1806be190; faces' vertices / edges FUN_180570e30 /
  FUN_18056c2d0 (a table grown to trunc(32n/3), bucket order). An op's sets live on the op and stay between
  evaluations: the walk keeps them per op node (`kept`), so an Invert Select in Box without Pre-Clear flips again on
  each evaluation, as in Hammer.
- Select All FUN_1807061d0 [D]: select_vertices +0x358 / select_edges +0x359 / select_faces +0x35a each set that
  set to every element (FUN_180546d80 / FUN_18054f090 / FUN_18054f0b0, dense order); none flagged → "No component
  selection made; node will have no effect." The stack's own Apply 0x18070fbf0 [D]: select_all +0x358 → FUN_1807169b0
  (everything), else the three sets cleared. A stack's instance runs on the selection it holds (its last run's).
- The walk's skeleton (FUN_18061f4d0 local_2e0): the source's bones in FUN_1805eee20 order (each root, then its
  children, md-mesh-pick.ts `walkSkeleton`), then the bones the primitives add.
- Box Primitive FUN_1807005f0 (md-op-box.ts) [D]: corner table ±1 → (c + 1)·(d/2 + d/2)·0.5 − d/2, six faces (3 0 1 2,
  6 5 4 7, 2 1 5 6, 7 4 0 3, 6 7 3 2, 1 0 4 5) of four new vertices each at VectorTransform(AngleMatrix(angle,
  position)) FUN_18052c710, one new entry with the material, the 1e-4 weld, select_primitive → the selection. The bone
  (FUN_180924270; an empty name takes bone 0 of a non-empty skeleton and adds no stream; else "boneIndicesAndWeights"
  type 7 found or added and a missing bone added by FUN_180923830 at the transform's origin, MatrixQuaternion
  FUN_18052cc10, scale 1; each vertex [bone, 1]), the corner texcoords (0,0) (0,1) (1,1) (1,0), then the corner normals
  FUN_180567bf0 and tangents FUN_180568e10 (md-op-tangents.ts: FUN_180568180 corner frames with cos 1°, FUN_180529200
  triangle tangents, FUN_180596270 / FUN_180596fc0 handedness) are written into the mesh.
- Vertex Sine Wave FUN_1807133d0 (md-op-sine-wave.ts) [D]: the selected vertices (FUN_1806f1790, bucket order),
  x += A.x·sin((z + y)·L.x + O.x) etc., CRT sinf.
- Select in Box FUN_18070b490 (md-op-select-box.ts) [D]: clear, the inverse transform (FUN_180526f40 of AngleQuaternion
  FUN_18052c920 + position), vertices inside [−d/2, d/2] (only_open_edges: an edge used once), edges by the segment test
  FUN_180541790 (rcpps + Newton slabs), faces through the triangulator FUN_180572460 and the triangle–box test
  FUN_180ee3160 (md-op-triangulate.ts).
- Inflate FUN_1806fd450 (md-op-inflate.ts, md-op-inflate-side.ts, md-op-merge.ts) [D]: amount +0x35c, build_sides
  +0x358, build_backfaces +0x359, invert_normals +0x35a (setters 0x180716660 / 690 / 510 / 570). Needs the position
  (0xc) and corner normal (0xd) streams. The selected faces (bucket order; none → "Incoming selection was empty; no
  faces were inflated.", nothing changes) leave the mesh; a copy keeps only them; a flipped copy of that with negated
  normals is the back; each copy vertex moves along its normalised corner-normal sum (FUN_180052f60) by the amount; the
  back is appended; the copy's edges with one face (FUN_18054f190), front half i joined to back half i by a quad
  (FUN_18056f390 faces, FUN_18054f9f0 corners, the (E × M)·(D × S) winding test, FUN_180569170 reversal, AddFace with
  the front face's entry, FUN_180555910 corner-row copies a0 a1 b1 b0, FUN_180567bf0); without build_backfaces the back
  faces (second half of the face list) go; invert_normals (flipped by amount ≤ 0) turns the copy round; the copy is
  appended to the mesh, FUN_180568e10, and the op selects everything (FUN_1807169b0).
- Voronoi Plane Primitive FUN_1807027f0 (md-op-voronoi-cells.ts, md-op-voronoi.ts) [D]: members position +0x340,
  angle +0x34c, box_dimensions +0x358 (y, z), material +0x368, bone +0x370, select_primitive +0x378, weld_distance
  +0x37c, bias_to_center +0x380, shrink_pieces +0x384, num_points +0x388 (clamped 3 … 512), rnd_seed +0x38c,
  extra_border_points +0x390 (≤ 16), add_center_vert +0x394 (setters 0x180717800 / 1807166f0 / 180717490 / 180717360 /
  1807173d0 / 180716db0 / 1807164b0). A seeded CUniformRandomStream draws (y, x) per centre in ±0.49999·(dims.y,
  dims.z), biased b·0 + c·(1 − b); close centres are welded away (earlier wins); every cell starts as the rectangle and
  each pair clips both ways by the bisector (FUN_180717860 with the projection FUN_1805286d0; a cell the bisector misses
  is kept whole); centres become polygon averages; border points are inserted. Cells of three or more points become
  faces on the x = 0 plane (a centre-vertex fan, or one face; rim vertices last to first, shrunk towards the centre),
  then each vertex is transformed (FUN_18052ea30), weighted to the bone (Box Primitive's rule, its stream added before
  "position") and its corners get a texcoord from the untransformed (y, z) over the rectangle; FUN_180567bf0 over the
  new faces, FUN_180568e10, select_primitive. Its 512-point worst case clips O(n²) as Hammer does.
- An op the walk cannot run leaves the mesh or selection "not known" (null), never a guess.
- GenericPicker matched the KV3 class "SelectFaceByTrace", which does not exist (the KV3 name is "Select Face by
  Trace"), so the trace pick never fired. It now compares the C++ class names.
- An op that changes the mesh and is not among Box Primitive / Voronoi Plane Primitive / Inflate / Vertex Sine Wave
  is not ported (none other is used in CS2's content). A SelectByMeshID behind one that is enabled gets no mesh and its
  pick does nothing.
  SMD sources (§7.1d) and the skeleton nodes with the auto-skin pass before them (§7.1e) are ported.
- SMD reader map (modeldoc_utils 20261124, read 2026-12-19; it is not hammer's CDmSmdSerializer; ported, §7.1d):
  - LoadModel FUN_18001bf40: file into a CUtlBuffer (filesystem vf 200), context CSmdModelParseContext (vtable
    0x180c460e8, ctor part FUN_180019f60 on ctx +0x110), Parse FUN_180017de0, then ctx vf 0x10 FUN_180019280 =
    FUN_180017510 (material names out of the symbol table +0x20) + build FUN_18001ad80(ctx +0x110, model +0x108, file
    base); no UPAXIS comment (ctx +0x310 empty) → FUN_1805b9610(model, 1). Errors are Warning lines only (FUN_180017700).
  - Parse: lines via CUtlBuffer::GetLine (0x1000), trailing whitespace cut, leading skipped; states 1 preamble ("//"
    comments split on "=" (FUN_180018780): SCENE vf 0x20, UPAXIS vf 0x28 FUN_180018c10, TYPE vf 0x30 (1), FRAMERATE
    vf 0x38 (0: falls to the version check); "version %d"; more than 10 preamble errors → fail), 2 sections ("nodes"
    3, "skeleton" 4, "triangles" 5, "end" back to 2), node lines `%d "%512[^"]" %d` → vf 0x40 AddBone FUN_1800177c0
    (index must equal the count, parent < count, a case-blind duplicate name gets "_1", "_2" …), "time %d" → vf 0x50
    (frame 0 only), `%d %f %f %f %f %f %f` → vf 0x58 SetBoneMatrix FUN_180018fd0 (FUN_180017c80: AngleMatrix radians
    FUN_180193250, root bones with Z-up ctx +0x80 premultiplied by +0x84; then a "dmeModel" with a DmeJoint per bone,
    parented, rebuilt on every skeleton line), triangle material lines → vf 0x68 FUN_180019360, vertex lines FUN_180018960
    (`%d` + 8 floats; vf 0x70 AddVertex FUN_1800194d0 (Z-up rotates position and normal by FUN_180197100); tokens
    10, 12 … as (bone, weight) pairs → vf 0x78 FUN_180019670; vf 0x80 FUN_180019710 V_qsort by weight, descending;
    vf 0x88 EndVertex FUN_180019740; third vertex → vf 0x90 EndTriangle FUN_180019ae0).
  - EndVertex dedupes through CUtlHash tables: positions+weights (ctx +0x1a0, 0x10000 buckets, compare FUN_180019b70
    |d| ≤ 1e-5 per axis and the same weights, hash LAB_180019c40), normals (+0x1e8, 0x8000, compare 0x180019dd0,
    Murmur hash 0x180019e20), UVs (+0x230, 0x4000, 0x180019e90 / 0x180019ed0), vertex triples (+0x278, 0x10000, exact
    0x180019f20); a vertex already in the triangle gets a new position (FUN_18001ab00). No weights → (bone, 1.0).
  - Build FUN_18001ad80 (435 lines): name without "_mesh", a DmeDag + DmeMesh, base state "bind", position / normal /
    texcoord / joint weight + index fields (FUN_1805c5370 / FUN_1805c5390), then faces per material.

#### 7.1d ModelDoc's SMD reader (ported 2026-12-19) [D]
Code: `web/src/features/modeldoc/mesh-source/` md-smd-context.ts (CSmdModelParseContext slots), md-smd-parse.ts (Parse
FUN_180017de0, vertex line FUN_180018960), md-smd-tables.ts (the dedupe hashes), md-smd-build.ts (build FUN_18001ad80,
material path FUN_18001b9d0, LoadModel FUN_18001bf40 / LoadSMDModel FUN_18001c250); `readSourceTree` routes `.smd` there.
- Details beyond the map above:
  - Preamble "//" lines: strtok on "=", `// %511s` key and `%511s` value; a failing handler (FRAMERATE always: vf 0x38
    FUN_180015350 returns false; a FRAMERATE line must read one value > 0 first, else "Invalid FRAMERATE line") falls
    to the version test and counts as a preamble error. More than 10 errors abort; at the end, more than 9 fail.
  - Skeleton lines before any "time" line carry frame −1 and fail ("Unexpected frame"). SetBoneMatrix (frame 0 only)
    sets the bone's matrix (AngleMatrix FUN_180193040 of QAngle(y, z, x) in degrees from the radian rotation,
    V_sincosf = CRT sinf / cosf; a root bone of a Z-up file premultiplied by AngleMatrix(RadianEuler(−π/2, 0, 0))) and
    rebuilds "dmeModel": DmeJoints named after the bones, transforms named after them (SetTransform), parented to the
    parent joint when it is already in the joint list (else the warning "DmeJoint parent (%s) … not yet defined" and
    the model), AddJoint, CaptureJointsToBaseState "bind".
  - Material lines: the case-insensitive symbol table; each opens a triangle in the main list and under its symbol.
    EndVertex checks (model, bone ≥ 0, finite position / normal / uv) return before the vertex reset. EndTriangle drops
    a triangle with ≠ 3 vertices from the main list only: the build still writes it under its material.
  - Dedupe: MurmurHash2 over float / int words (normals 0x7fff buckets, UVs 0x3fff, triples 0xffff, |Δ| ≤ 1e-5 or
    exact; first match in bucket order). Positions: the hash covers the key's 48 bytes, among them the weight vector's
    heap pointer and allocation count and never-written stack padding; the port shares a position only between equal
    position bits under the same weight-vector allocation count (calcNewAllocationCount growth) with equal weights.
    [I: a 16-bit bucket collision between different position bits depends on those heap / stack bytes and is not
    reproduced; the tolerance compare then could merge two positions within 1e-5.]
  - Build: name = file base without a case-blind "_mesh" ending (longer than 5); positions with jointCount 3, the
    3 − n zero slots first, then the n heaviest weights divided by their sum ("Invalid 0 vertex weight at joint weight
    index %d" and sum 1 when it is 0); faces per material symbol, −1 after each triangle; DmeFaceSet named by the SMD
    material, DmeMaterial named and mtlName'd by FUN_18001b9d0 (strip extension, fix slashes, "materials/" + the folder
    unless "textures" / "materials", the last piece without "_color", then ".vmat" if in CONTENT else "_color.vmat";
    the browser runs the file-system test with none, as the other readers' hooks).
  - LoadModel without a model (no skeleton lines) would build through a null model in Hammer [crash avoided: the load
    fails with "Couldn't load SMD file"].
  - No UPAXIS comment → SetAxisSystem(model, 1); then the common path (findModel, ConvertToAxisSystem(model, 0)).

#### 7.1e Auto-skin and the skeleton nodes (ported 2026-12-19) [D]
Code: md-source-skin.ts (FUN_180140070 / FUN_180140390 / FUN_1801406f0), md-source-bones.ts (FUN_1800637b0 /
FUN_180063970); `buildSourceMeshes` runs both before the meshes, as FUN_1800621e0 does.
- Auto-skin: n = the largest jointCount among skinned meshes (FUN_1805c5d10: jointCount ≠ 0, weight and index fields
  with data), at least 1. Pre-order over the dags: a DmeMesh whose "bind" state is not skinned and whose attach joint
  (FUN_1801406f0: nearest DmeJoint ancestor of the first dag holding the mesh as "shape", added to the joint list when
  missing; else an ancestor in the list; else the dag itself) IsA DmeJoint gets jointCount n, every position weighted 1
  to that joint (FUN_1805c5390 makes missing fields only; FUN_1805c4a40 grows; FUN_1805c5e50 writes from 0) and
  "__autoskinned" = true. This changes the input mesh: a mesh with a jointCount but no weight fields now passes the
  joint check (§7.1b) instead of failing. [crash avoided: a mesh without a "bind" state whose joint was found calls
  through the null state in Hammer; it is skipped.] FUN_1805b98b0 (base-state transform lists to the joint count)
  writes nothing a later step reads and is not ported.
- Skeleton nodes: one Bone per DmeJoint and one MeshParentTransform (shape name at +0xe8) per unskinned or auto-skinned
  mesh dag with vertices, in pre-order; scope 3 (no effect on the scope-0 Mesh names: the document's other scope-0
  node is its unnamed Skeleton singleton, made at construction by FUN_1802000a0). A name taken by a Bone is renamed
  "%s_duplicate", "%s_duplicate%d"; the warning "Duplicate Bone: %s, Duplicates Renamed: …" per original name in
  V_stricmp_fast order. Parent: the nearest DmeJoint (or unskinned mesh dag) ancestor's node by joint index, else the
  Skeleton. Transform: MatrixInvert FUN_1801958e0 of the parent's matrix (indexed by node index, as the decompile does)
  · the dag's world matrix (absTransform = FUN_1805c72a0, instruction-identical to hammer's FUN_181151f20), split by
  FUN_1801955f0 into origin, MatrixAngles FUN_1801969f0 (V_atan2f) and the largest column length as the scale.
- The nodes are kept on the source file (`bones`, `warnings`); no browser view reads a source document's bones yet.

### 7.2 Session +0xca8 / +0xcb0 / +0xcb4 / +0xcb8: NOT a mesh-op object [D] (correction to the brief)

**[O: depends on Rubikon dynamics + FE softbody]** (2026-12-19, PORT_STATUS "Left"). What was read: the session step
FUN_1802294d0 → FUN_180216bb0 does no physics of its own; it calls the sim's vphysics2 world (+0x30: vf 0x18, 0x3d8,
0x6c0; CRnWorld::Solve in rubikon/world.cpp: broadphase QueryOverlappingPairs / FinalizeHierarchyUpdate, contact
building, parallel solver jobs, SolveTOIBodies) and its cloth (+0x68, CRnSoftbody / FeModel: vf 0x1b8, 0x48, 0x338,
0x268, "cloth_sim_on_tick"). The grab FUN_18021cef0 adds a body and a constraint to the same world (+0x70). Until that
engine is ported, Simulate All / Selected Physics, Toggle Cloth Sim and the grab stay disabled (AnimationControls.tsx,
selection-tool.ts), the ClothChain helper skips the sim's node transforms (§14.22), and is_cloth_collider (§9) never
re-parents. lib/navgen/rn-query covers queries and casts only.

- +0xca8 = **CModelDocEditorPhysicsSim** (0x2c0 bytes, new'd in FUN_180224160 at 0x1802243ce, ctor FUN_180215620,
  first vtable 0x1813ee8c8 = CToolEventMapRegistrationHelper<CModelDocEditorPhysicsSim>).
- +0xcb0 = physics simulation mode: 0 off, 1 Simulate All Physics, 2 Simulate Selected Physics. Setter FUN_1802379d0
  (116 B): new = (+0xcb0 == 0 ? arg : 0) (a second press turns it off); mode 2 needs FUN_180229b70() else the
  warning "No physics shapes selected. Must select one or more physics shapes to simulated selected physics."
  (FUN_18022b3d0 level 4); on change: +0xcb0 = new, **SetManipulationMode(new ? 4 : 0)** (FUN_180232680), then
  FUN_1802294d0. So manipulation mode 4 = "physics drag", and SetManipulationMode(≠4) ending +0xcb0 is the physics
  sim being stopped.
- +0xcb4 = cloth-sim toggle (writer FUN_180232d40 at 0x1802332f6), +0xcbc = a "restart sim" flag (0x180236bbd),
  +0xcb8 = sim step request (animation step handlers 0x180237620 / 0x180237811 set 1; 0x180e50403 decrements).
  Document change (FUN_1802372b0, FUN_180233980) stops everything: +0xcb0 = 0, +0xcb4 = 0, FUN_1802294d0.
- FUN_1802294d0 (1690 B) [D outline] = restart / update the sim: off → FUN_1802160a0(+0xca8), compiled-preview
  +0x178 vf 0xd8; on → builds the body list (FUN_180229090), mode 2 collects the selection (FUN_18021ab60),
  FUN_18021c020(sim, list, …), sim +0x1fc..+0x204 from DAT_181aad170 vf 0x110, Plat_FloatTime into +0xcc8, two
  FUN_180216bb0 steps, FUN_1802277f0; ends with FUN_180b1a040(+0xca0 +0x40) and the doc event FUN_18023cf80.
- FUN_18021cef0 (532 B) = start a **mouse grab of a simulated body**: when sim +0x70 (physics world) vf 0x20 == 2:
  +0xb8 = a new body from scene +0x30 vf 0x1e8, named "Mouse"; a constraint descriptor (type 6, 5.0 / 1.0, strength
  500 · |gravity| · world vf 0x128) → sim +0xc0 (scene vf 0x290). Called by Tool_Selection's MoveManipulator start
  (FUN_180255860) when +0xcb0 ≠ 0 or +0xcb8 ≥ 1; tool state +0x150 = 2; end FUN_180255a50 releases +0xc0 / +0xb8.
  Cursor id 0x12 while sim +0x70 exists (FUN_180254da0).
- The only helper that reads it: ClothVertexMap's draw uses sim +0x68 (cloth instance) for simulated positions (§3.6).
  There is no "mesh-op mode" object on the session.

### 7.3 The mesh-op helpers [D]

All six derive CBaseModelDocHelper (main vtable 0x181373bc8, 23 slots; render iface @+8 0x181373c88 (6), IHitTestable
@+16 0x181373cc0 (8), IToolManipulatorTarget @+24 0x181373d08 (7)). **Every one overrides only main slots**:

| main slot | base | Selection 0x181379868 | ByLasso 0x181379e20 | FaceByTrace 0x181379c88 | VertexTransform 0x181379a98 | ClothVertexMap 0x181376aa0 | FoliageVertexNormals 0x181376f08 |
|---|---|---|---|---|---|---|---|
| 0x00 dtor | 0x1800500d0 | 0x180093740 | . | . | . | 0x18006a660 | . |
| 0x18 invalidate | 0x180050210 | 0x1800937d0 | . | . | . | . | . |
| 0x20 node changed | ret | 0x180093800 | . | . | . | . | . |
| 0x60 helper type | purecall | 0x180093730 | 0x180092bf0 | 0x180092900 | 0x180091ef0 | 0x180076ad0 | 0x18007a130 |
| 0x70 init(KeyValues) | ret | 0x180093b00 | . | . | . | 0x180076ae0 | . |
| 0x80 per-frame | ret | 0x180094bb0 | . | . | . | 0x180050210 | . |
| 0x88 draw | ret | 0x180093c20 | 0x180092f10 | 0x180092910 | 0x180091f00 | 0x180076d10 | 0x18007a140 |

- Not overridden by any of them: vf 0x40 selectable (base 0x18004ff40 = return 0), vf 0x48 inside-lasso (return 0),
  vf 0x50 sub-object lasso (empty), vf 0x90 pass-4 draw (empty); all 8 IHitTestable slots (empty / return 0) and all
  7 IToolManipulatorTarget slots (base: slot 0x10 0x18004ff10 writes an identity 3x4, slot 0x18 0x1800502a0).
  So **these helpers are draw-only: never picked, never lasso-selected, no gizmo, no undo labels.**
- Render entry (base render slot 0x10 = 0x180050230, MODELDOC_PREVIEW.md §4.1): pass type 4 → vf 0x90 (empty for
  all six), else vf 0x88.
- Helper fields: +0x28 = the helper's owner entry: `vf 0x50()` → node, its +0x28 = the helper state
  (FUN_1800a2d80 = `*(p+0x28)`; bit value 2 = shown, md-helper-state.ts). Every draw below starts with "node IsA the
  op type (node vf 0x118 with the type key from FUN_1806ed360 BaseParametricMeshOp / FUN_1806ef160 SelectByLasso /
  FUN_1806ef5e0 SelectFaceByTrace / FUN_1806f1070 VertexTransform / FUN_180676c50 FoliageVertexNormals)".
- **The gizmo for mesh ops is a different helper**: the op's helper declaration (node vf 0xf0) adds a
  `locator_axis` helper (base FUN_1806c3a40: transform {origin_key "position", angles_key "angle",
  affect_child_origin_angles 1}, disable_update_during_drag 1) and/or a `box` helper (DAT_1813748b8 "box":
  transform + dimensions_key "box_dimensions", transform_gizmo / draw_surface / disable_update_during_drag /
  hide_if_child_selected per op). Those are CModelDocHelper_LocatorAxis / _Box (other agents' area).

#### 7.3.1 Which ops get which helper (node vf 0xf0, each builds a KeyValues and calls FUN_1805eb980(…, symbol, kv)) [D]
| vf 0xf0 | ops | helpers |
|---|---|---|
| 0x1806c3a40 | base, AddBone, AssignBoneParent, AssignRandomColorPerElement, AssignVertexPivotData, BakeTextureToVertexData, CenterVertices, RenameBone, TransformBindposeBone, UVMapPlanar, VertexSineWave, VertexWeld | locator_axis |
| 0x1800320f0 (none) | AssignFaceColor, ConvexHull, Inflate, ReplaceMaterial, ResetFaceNormals, RigidWeightToBone, SelectionAssertion, MeshOpStack, UVMapDuplicate, VertexNormalSmooth, TransferMorphs | none |
| 0x1806c3c40 | CapHoles, CollapseEdges, SelectAll, SelectByMeshID, SelectCoPositionalVertices, SelectEdgesByLength, SelectFacesByAngle, SelectFacesByMaterial, SelectFacesWithOverlappingUVs, SelectNone, SelectVerticesByWeight, SelectionConvert, SelectionGrowOrShrink, SelectionInvert, StripMorphs | meshopselection {} |
| 0x1806c3b90 | AssignMaterial | meshopselection {skip_vertex_rendering 1, skip_edge_rendering 1} |
| 0x1806c3c80 | Delete | meshopselection {show_input_selection 1} (no locator_axis) |
| 0x1806c3d10 | DuplicateFaces | locator_axis; meshopselection {transform…, skip_vertex 1, skip_edge 1} |
| 0x1806c4db0 | VertexTranslate | locator_axis; meshopselection {transform…, skip_edge 1, skip_face 1} |
| 0x1806c3eb0 | OffsetFaceUVs | meshopselection {show_uv_visualization 1, skip_vertex 1, skip_edge 1} |
| 0x1806c4a50 | UVMapPlanarCustom | locator_axis; box {transform, box_dimensions, show_uv_visualization 1, skip_vertex 1, skip_edge 1}; meshopselection {same kv} |
| 0x1806c4710 | UVMapBox | locator_axis; box {transform, box_dimensions, skip_vertex 1, skip_edge 1}; meshopselection {same kv} |
| 0x1806c40e0 | PrimitiveBox / Plane / VoronoiPlane | locator_axis; box {…, draw_surface 0, disable_update_during_drag 1}; meshopselection {} |
| 0x1806c4360 | SelectInBox | locator_axis; box {…, draw_surface 0, disable_update_during_drag 1, transform_gizmo 1, hide_if_child_selected 1}; meshopselection {} |
| 0x1806c4550 | Slice | locator_axis; slice; meshopselection {} |
| 0x1806c45c0 | SliceBox | locator_axis; box {…, disable_update_during_drag 1} |
| 0x1806c4280 | SelectByLasso | meshopselection {}; selectbylasso |
| 0x1806c42f0 | SelectFaceByTrace | meshopselection {}; selectfacebytrace |
| 0x1806c4c10 | VertexTransform | locator_axis; box {…, transform_gizmo 1, draw_surface 0}; MeshOpVertexTransform |
| 0x1806c3e60 | Mirror | locator_axis; mirrorplane |
| 0x1806c3f90 | PointBonesAtParentOrChild | locator_axis; box {…, draw_surface 0} |
| 0x1806c48b0 | UVMapCylinder | locator_axis; box {dimensions_key "scale", draw_surface 0, draw_wireframe 0, transform}; uvmapcylinder |
(The "same kv" rows pass the one KeyValues to both helpers, so the box helper sees the skip_* keys too.)

#### 7.3.2 CModelDocHelper_MeshOpSelection
Fields: +0xb0 show_input_selection, +0xb1 skip_vertex_rendering, +0xb2 skip_edge_rendering, +0xb3
skip_face_rendering, +0xb4 show_uv_visualization (bytes, vf 0x70 FUN_180093b00 (277 B) reads them from the KeyValues,
default 0; also clears the caches). +0xb8 cached face render mesh, +0x120 its valid flag; +0x128 cached UV render mesh,
+0x190 its valid flag; +0x194 last revision.
- vf 0x18 FUN_1800937d0: +0x120 = 0, +0x190 = 0, FUN_180b1a040(+0x48, 0, 0xff, 1) (redraw request).
- vf 0x20 FUN_180093800 (766 B): +0x120 = +0x190 = 0; then for every descendant op of the node (children IsA
  BaseParametricMeshOp, recursive FUN_180094e60 mode 2) and each helper of it (FUN_1805ec3c0) that dynamic_casts
  (FUN_180bf75c0) to MeshOpSelection: clear its +0x120 / +0x190.
- vf 0x80 FUN_180094bb0 (682 B), per frame, when shown and the node is an enabled op: list = FUN_1806c7c00(node)
  (787 B [D]: climbs to the first non-op ancestor, lists all ops under it in tree order, keeps the ones before
  `node`) + node; rev = -1 + Σ +0x590 over the list items that IsA FUN_1806f0480 ("Mesh Operation Stack" key);
  if rev ≠ +0x194: +0x194 = rev, clear both caches, redraw request.
- **vf 0x88 draw FUN_180093c20 (3983 B)**, in order:
  1. Bail unless node is an enabled (FUN_1805f5ba0 false) BaseParametricMeshOp and state bit 2 is set.
  2. mesh = show_input_selection ? (input op +0xb8, if IsA op) +0xc0 : node +0xc0; sel = show_input_selection ?
     FUN_1806c96f0(node) : node +0x2e0. pos = FUN_180555a10(mesh+0x38 accessor (FUN_180555020), **type 0xc**) (the
     position stream); bail if < 0.
  3. Faces (unless +0xb3): faces = FUN_1806c8e40(sel); if any: if !+0x120 build: tmp mesh (FUN_180548730), copy
     mesh into it (FUN_18054d390), FUN_180576250(tmp, faces, n, outList), FUN_180553ac0(tmp, out, n, 0)
     (keeps only the selected faces), FUN_180b75810(+0xb8, tmp, 1) render mesh, +0x120 = 1. Draw: SetColor
     **0x96ff00b4** (RGBA 180,0,255,150; FUN_180b19940), PushRenderMode **0x1d**, draw (FUN_180b78ea0), pop;
     PushRenderMode **7**, draw, pop.
  4. Edges (unless +0xb2): edges = FUN_1806c8c10(sel); mode **3**, width 1.0: for each valid edge (FUN_180551080):
     a = pos of vertex FUN_1805500d0(edge), b = pos of FUN_180550160(edge) (each through the handle table, stream
     element type must be 5 = float3 (DAT_181374030), FUN_180543a00 reads one value; invalid → (0,0,0)); line a→b
     colour **0x28ff9600** (RGBA 0,150,255,40) (FUN_180b11970); width 0, pop. Then mode **7**, width 1.0, the same lines
     again (endpoints in the other order), width 0, pop.
  5. Vertices (unless +0xb1): verts = FUN_1806f1790(sel); a point-marker descriptor {size 2.0, shape 1, colour
     **0x1400fff0** (RGBA 240,255,0,20), pos}; FUN_180b11480 per valid vertex (FUN_1805518e0); then the descriptor's
     bytes +0x28 and +0x2a = 1 and every vertex again (second pipeline variant, cf. CUT_TOOL.md §0.3 b0/b2).
  6. UV visualisation (only +0xb4): if !+0x190: source = the node if IsA UVMapPlanarCustom (FUN_1806f0d10) →
     matrix FUN_1806f15d0(node); else if IsA OffsetFaceUVs (FUN_1806ee620) → FUN_18052bea0 matrix with all nine
     entries ×10; stream = FUN_180555a80(FUN_18054dcb0(mesh), name = node +0x368 string or ""); FUN_180564ef0(mesh,
     tmp, stream, matrix) (each face's triangles become triangles of tmp at matrix · (u, v, 0) and keep
     their texcoords; a stream that is not float2 gives (0, 0)); FUN_180b75810(+0x128, tmp, 1); +0x190 = 1. Draw: FUN_180a60d50(ctx, 0xb), mode
     **0x1b** draw; colour **0x3c28c8ff** (RGBA 255,200,40,60), mode **0x1c** draw; mode **7** draw; FUN_180a60d50(ctx, 0).
  Render-mode flags (table 0x181256274, = hammer's, web/src/config/render-modes.ts): 3 = 0x1 wire depth-tested,
  6 = 0x3 wire translucent, 7 = 0x13 wire translucent no-z, 0xc = 0x10 no-z, 0x15 = 0xa, 0x19 = 0xe, 0x1b = 0;
  0x1c / 0x1d / 0x1e take a special state in PushRenderMode (0x180b275f0(dl=0) for 0x1c/0x1e, (dl=1) for 0x1d): 0x180b275f0 returns {ptr = dl ?
  [0x181acbd08] : [0x181acbd00], +8 = 7, +0x10 = 0}, the stored state object of that kind.

#### 7.3.3 CModelDocHelper_MeshOpSelectByLasso, vf 0x88 FUN_180092f10 (1686 B)
- Node fields (SelectByLasso): +0x340 position (view position), +0x34c angle, bools +0x358 clear_selection,
  +0x359 select_vertices, +0x35a select_edges, +0x35b select_faces, +0x35c require_entirely_inside,
  +0x35d ignore_backfaces, +0x35e expand_to_element, +0x35f expand_to_meshid (bool offsets from the apply's use and
  attribute order; +0x358 / 0x359 / 0x35a / 0x35c / 0x35e / 0x35f confirmed by use, 0x35b / 0x35d by order),
  selection_mode int +0x360 (0x1807063e0), **+0x368 lasso_loop count, +0x370 its Vector2D array**, **+0x380 lasso_world_to_proj**
  (4x4 floats, rows +0x380 / 0x390 / 0x3a0 / 0x3b0).
- Draw, when shown and the loop has > 2 points: inv = invert(+0x380) (thunk_FUN_180531810, 1031 B, fail → no draw).
  For each point p: FUN_180092c00 (774 B [D]) unprojects (p.x, p.y, z) for z = 0 and 1 with inv (FUN_180532250,
  |w| < 1.1920929e-7 → fail, the whole draw stops), dir = normalize(P1 − P0) (fail when |d| = 0), origin = whichever
  of P0 / P1 is nearer to +0x340, dir pointing away from it. near_i = origin + dir, far_i = origin + 1000·dir.
  PushRenderMode **0x19**; for each i (j = i+1 mod n): triangle (near_i, near_j, far_j) colours (c, c, f) and
  (near_i, far_j, far_i) colours (c, f, f) (FUN_180b164e0), c = **0x2828beff** (RGBA 255,190,40,40), f = **0x0028beff**
  (alpha 0); pop. Mode **7**, width 1.0: closed polyline over the far points, colour c; pop.

#### 7.3.4 CModelDocHelper_MeshOpSelectFaceByTrace, vf 0x88 FUN_180092910 (427 B)
- Node fields: +0x340 position (ray start), +0x34c angle (ray direction as angles), +0x358 expand_to_element,
  +0x359 expand_to_meshid, +0x368 selection_mode (all by use in the apply), **+0x35c = the last hit point**
  (runtime, written by the apply, §4).
- Draw when shown and all three floats of +0x35c are finite (exponent ≠ 0xff): mode **6**, width 3.0, line from
  +0x35c (colour **0xffc800a0**, RGBA 160,0,200,255) to +0x340 (colour 0x00c800a0, alpha 0) (FUN_180b11860); pop; mode
  **7**, width 1.0, the same line white 0xffffffff → 0x00ffffff; pop. The ctor
  0x1806c5db0 writes +0x35c = (0, 0, 0) (0x181373d40), so before the first apply the line goes to the origin.

#### 7.3.5 CModelDocHelper_MeshOpVertexTransform, vf 0x88 FUN_180091f00 (1374 B)
- When shown and node IsA VertexTransform and **parent = FUN_1805f47f0(node, VertexTransform)** (97 B [D]: nearest
  ancestor via +0x50 that IsA the type) exists: two boxes, each = position (+0x340), rotation AngleQuaternion
  (FUN_18052c920) of angle (+0x34c), half extents box_dimensions (+0x358, vec3) ·0.5. Mode **6**; for corner k = 0..7
  (bit 0 → +x, bit 1 → +y, bit 2 → +z, else −): line from this node's corner k to the parent's corner k, colour
  **0x19ffffff** (RGBA 255,255,255,25) (FUN_180b11970); pop. (The box and gizmo themselves are the `box` helper.)

#### 7.3.6 CModelDocHelper_ClothVertexMap (not a mesh op; ClothVertexMap node)
- vf 0x70 FUN_180076ae0 (554 B): resolve the node's vertex map (dynamic_cast FUN_180bf75c0 to one of two types);
  +0xd0 = the map data (ushort count at +0, vertices at +8 stride 0x20), +0xb0 / +0xb8 = per-vertex float weights
  (vf 0x1b8(i) of the map, or a summed table of the other type), +0xc8 = vf 0x1c0 result.
- vf 0x88 FUN_180076d10 (507 B): if state ≠ 0: positions = the map's own (xyz, w = 0), unless session +0xca8
  (physics sim) +0x68 (cloth instance) vf 0x28 == +0xd0, then its simulated positions (vf 0xc8(1)).
  FUN_180a60d50(ctx, 0); mode **7**, width **3.0 when state bit 2 else 2.0**, FUN_180076f10 (the edge and triangle sides with
  a weight > 0 at an end: line, rgb = the map's colour +0xc8 · 210/255, alpha = colour alpha · weight per end); mode **0x15**,
  FUN_180077e50 (triangles and quads with a weight > 0 at one of the first three corners: rgb · (64, 210, 64)/255, the
  alpha of all corners from the first corner's weight).

#### 7.3.7 CModelDocHelper_FoliageVertexNormals, vf 0x88 FUN_18007a140 (409 B)
- When state bit 2: mode **0xc**; node (FoliageVertexNormals) +0xb8 operator_mode must be 0; +0xc8 projected_primtive:
  0 → wire sphere FUN_180b15330(ctx, centre +0xcc, **radius 64.0 constant** (0x1813fe164; primitive_radius is not
  used), 32 segments, colour **0xff00ff00** (green, DAT_181720eb8)); 1 → capsule FUN_180b0fae0(ctx, bottom = centre −
  (0,0,height·0.5), top = centre + (0,0,height·0.5), radius +0xdc, 32, green) where height = +0xd8; pop.

### 7.4 Picks and the trace (what the preview hands over) [D]

- **Ray pick, type 0x1a (26)** → SelectFaceByTrace vf 0x178 FUN_1806f32e0 (333 B): result KV3 at pick+0x10 must be a
  table (type 9); FUN_18068b0f0 reads `position` (3 floats) and `direction` (3 floats) (missing → defaults
  DAT_181aacde8). On success: pre-change (FUN_1805f6b40), +0x340 = position; pre-change, +0x34c = VectorAngles
  (FUN_18052b940) of direction; return 1. Load error → Warning "LoadKV3ObjectInPlace error: %s\n".
  (SelectByMeshID vf 0x178 FUN_1806f3060 also calls the trace, §7.1c.)
- **Lasso pick, type 0x1b (27)** → SelectByLasso vf 0x178 FUN_1806f2ce0 → FUN_1806f50e0 (845 B): `loop_points`
  (array of Vector2D → +0), `world_to_proj` (16 floats → +0x18; missing → identity DAT_181721880), `view_position`
  (3 floats → +0x58), `view_angles` (3 floats → +0x64). Stored as lasso_loop / lasso_world_to_proj / position /
  angle (mesh-op-picks.ts applyLassoPick, already ported).
  **The loop is in projected (post-divide) space, not pixels**: the apply tests each vertex as
  (row0·p / row3·p, row1·p / row3·p) with row3·p > 1.1920929e-7 against the loop bounds and FUN_1806f4c80
  (point-in-polygon, 43 B), and the helper unprojects loop points with inv(world_to_proj) at z 0 / 1. So the pick tool
  must hand over NDC x/y matching world_to_proj. The pick tool does: §5.1.5, §14.16.
- **Trace apply** vf 0x2a8 FUN_180709980 (1240 B): start = +0x340; end = start + AngleVectors(+0x34c)·10000
  (FUN_18052a330); t = 1.0; face = **FUN_18057c010(mesh, start, end, &t, 0)**; invalid → return (no error).
  +0x35c = start + (end − start)·t. list = {face}; if +0x359: id = FUN_18054f750(face's meshID), ≥ 0 → list =
  FUN_18054e870(mesh, id) (all faces of that meshID); if +0x358: while FUN_180574840(mesh, list, n, list) (grow one
  ring; repeat until no change). Per face, selection_mode +0x368: 0 add (insert into the face set +0x320), 1 remove,
  2 toggle; changed = some face was added (0) / was present (1) / always (2). Nothing changed → error list
  FUN_180145200(errors, node, "No faces selected.").
- **FUN_18057c010 ray trace** (2541 B): returns the invalid face handle (DAT_1818de970) when |end − start| = 0, no
  position stream, or the stream is not float3. Else brute force over every face (FUN_18054ffc0 count,
  FUN_18054f820 i-th face): vertex loop (FUN_180550460) of ≥ 3 vertices → positions → face AABB → slab test
  (FUN_180540820, inverse dir with 1/d or FLT_MAX when |d| ≤ FLT_MIN) → 3 vertices: one triangle (0,1,2), more:
  FUN_180597040 triangulation (< 3 indices → skip) → ray-triangle FUN_1805413c0(ray, a, b, c, cull = arg 6) per
  triangle; keep 0 ≤ t < best (best starts 1.0); on a hit the ray delta is scaled by t (shorter AABB tests after).
  Out: face handle (16 bytes) and *t.
- Lasso apply vf 0x2a8 FUN_1807063e0 (6793 B) [D]: position stream; if +0x358 clear the three
  sets (FUN_1807175a0 / FUN_180716b60 / FUN_180716de0); if loop > 2 points: loop bounds; vertices (+0x359): every
  vertex (thunk_FUN_180546d80) projected (FUN_180715a80) inside bounds and polygon → candidate; edges (+0x35a):
  every edge (FUN_18054f090), both ends projected, require_entirely_inside (+0x35c) needs both inside, else either;
  faces with ignore_backfaces, expand_to_element / expand_to_meshid, selection_mode +0x360: read and ported on the branch
  convert-export-next (`mesh-source/md-op-select-lasso.ts`), not on this one.

### 7.5 Node-side consumers (mesh-op-buttons.ts / GenericButtons.tsx) [D]

- FUN_180555020 (15 B): `out = {mesh + 0x38, mesh}` (the stream container and the mesh).
- FUN_180555a10 (112 B): index of the stream whose type id (stream +0x28) == arg in container (+8 count, +0x10 array),
  else −1. Type 0xc = vertex position (every caller reads float3 positions from it; the primitive ops create it under the
  name "position").
- FUN_180555c80 (206 B): stream i or the static "InvalidStream".
- thunk_FUN_180546d80 → FUN_180546d80 (424 B): appends every vertex handle of the mesh (all entries of the vertex
  table, mesh +0 count, +2/+8 tables) to a CUtlVector of 16-byte handles; returns 1.
- FUN_180567880 (877 B): AABB {FLT_MAX ×3, −FLT_MAX ×3} over **every element of the raw position stream**
  (FUN_180543950 element count, stream must be float3), not only live vertices.
- FUN_1806a3850 (396 B): broadcasts **ModelDocEvent_MoveViewportCamera_t** to the listeners of an event bus and,
  recursively, its child buses. The session registers FUN_180236d00 for it (FUN_1802229e0): view =
  session+0x110 → +0x1e0 → +0x90 (CQModelDocToolSceneWidget); FUN_180b49dd0(view, &position, &angles) (71 B, =
  pet.dll 0x1803e3ff0) sets the camera. 0x180b1b980 sets the position (+0x50), 0x180b1b960 the angles
  (+0x5c) and rebuilds the matrix (0x180b1c140).
- SelectByLasso button vf 0x170 FUN_1806f2300 (206 B): entry id (+0x18) 0 and loop > 2 points: payload {position
  = +0x340, angles = VectorAngles(AngleVectors(+0x34c))} (12 + 12 bytes); doc = FUN_18045dbe0(node); if doc+0x10 and
  doc+0x60 < 1: FUN_1806a3850(doc+0x18, payload), FUN_1806a3850(doc+0x10 → +8, payload); return 1.
  **Correction to the mesh-op-buttons.ts header: lasso_world_to_proj is NOT sent**, only position and the
  normalised angles.
- So to make DuplicateFaces / VertexTranslate / UVMapBox / VertexTransform id 0/1 / AddBone work the port needs:
  the op's output mesh +0xc0 (vertex positions by handle, face → vertex loop, edge → 2 vertices, the 16-byte
  handles) and the selection +0x2e0 (three handle sets), produced by the Evaluate chain of §1 with the op Applies
  (each op's vf 0x2a8; ported on convert-export-next); the lasso button only needs the camera event.

### Open
- Closed 2026-12-25 (answers in place above, I_CLOSED_G30_MODELDOC.md): the trigger of the Evaluate chain,
  FUN_1806c9910, FUN_1806f14f0 (`md-op-input.ts`), FUN_180576250 / FUN_180553ac0 (`md-op-merge.ts`, `md-op-inflate.ts`),
  FUN_180564ef0, the special render states, FUN_180076f10 / FUN_180077e50, selection_mode, FaceByTrace +0x35c.
- **Not ported on this branch**: the mesh ops' Applies that only convert-export-next has, and the helpers of §7.3
  (§14.23).

## 8. Camera pieces that trace or use the selection, and the scene trace

Tags: [D] decompiled and read; [O] not read (reason given). Sizes: `cg.py` (first PE chunk) / ReVa body size where
they differ. "= hammer X" = byte-identical (masked) to hammer_20261124 function X per `$S/match.json`; hammer docs in
the repo partly use 20261112 addresses (CBindableCamera 0x1814a… are +0x10 there, docs/re/SAVED_CAMERAS.md header).

### 8.0 Object map (who is who)

- CQModelDocToolSceneWidget (W) = `*(session+0x110)+0x1e0 → +0x90`. Its IBindableCameraScene iface sits at W+0x30
  (vtable 0x18138d950). CBindableCamera = W+0xf0; its CToolCamera desc = cam+0x8b0 (= W+0x9a0); cam+0xd20 = the
  scene iface (W+0x30).
- Scene iface vf 0x88 = 0x1800fe250: `return *(iface+0x28f0)` = `*(W+0x2920)` = the **CToolSceneView** (vtable
  0x1812589d0, RTTI). vf 0x80 = 0x1800fe230: the HUD = `*(W+0x50)+0xa80` (iface+0x20; null → no HUD). [D]
- CToolSceneView vtable 0x1812589d0 [D]: +0x08 = desc (vf 0x30 0x1802070b0 returns it), +0x10 = cursor source,
  +0x18 (= view[3]) = the CToolScene.
  vf 0x40 0x180b4c600 (26) → 0x180b1ab60 (425/905; = hammer 0x181420e50, i.e. the "BuildRay" FUN_181420e60 of
  20261112 the hammer port already uses): pixel → (start, end): ndc = (2x/w − 1, 1 − 2y/h) with w/h = desc +0x3c/+0x40,
  unproject through desc+0x318; perspective: start = camera pos (+0x50), end = start + unit dir · g_flToolsDefaultFarZ;
  ortho (+0x68 fov == −1): start = unprojected point − forward·FarZ (flag bit0 clear), end = point + forward·FarZ.
  vf 0x48 0x180b4c650: rect (0, 0, (int)desc+0x3c, (int)desc+0x40). vf 0x50 0x180b4c670 (111): cursor from +0x10
  (vf 0 then vf 0x10), (0,0) when +0x10 null. vf 0x58 0x180b4c640, vf 0x60 0x180b4c620 (unused here: the
  desc's 0x180b1aef0, and the cursor source's vf 8, which without a source copies the point).
  **vf 0x68 0x180b4c810 (130/1146) = the multi-trace**, **vf 0x70 0x180b4c6e0 (300, = hammer 0x1814616b0) = the
  single trace**.

### 8.1 Pan sensitivity / cursor trace

#### 8.1.1 Drag begin 0x180b95f00 (147, = hammer 0x1814a53c0 CmdBegin_MouseControlCamera_etc) [D]
Phase 0 of MouseControlCamera, MouseControlCamera3D/2D, ZoomForwardBack3D/2D, PanCamera3D, RotateAboutTarget3D.
1. If scene (cam+0xd20) non-null AND scene vf 0x38 true (ModelDoc 0x1800514c0 = true) AND view = scene vf 0x88 non-null:
   ok = 0x180b95160(view, cam+0x14); then sens.x = min(sens.x, 8), sens.y = min(sens.y, 8) **always** (even when ok
   is false, on whatever +0x14/+0x18 held); if ok return.
2. Else sens (+0x14/+0x18, 8 bytes) = *scene vf 0x40() (ModelDoc 0x1800fe1c0 → (2, 2)).
Already ported: md-camera-drag.ts `beginDrag` (note: the port does not clamp the stale values on failure; harmless,
they are overwritten by step 2).

#### 8.1.2 Cursor sensitivity 0x180b95160 (551/1231, = hammer 0x1814a4950 = FUN_1814a4960 of 20261112) [D]
param_1 = the CToolSceneView, param_2 = out float[2]. Order:
1. c = view vf 0x50 (cursor); (s, e) = view vf 0x40(c); d = normalize(e − s) (|·| < 1e‑17 or > 1e17: 0x18052c520
   fallback, or zero when exactly 0).
2. result (0xd0 bytes, zeroed: 0x48 bytes + int) ; hit = view **vf 0x70(view, c, &result, mask 0x10000, 1, 0)**.
3. Hit → p = result+0x18 (position). Miss → t = 0x180540780(s, d, plane {n = (0,0,1), dist 0}) (ray/plane);
   t ≤ 0 → return 0; p = s + d·t.
4. (f, l, u) = 0x180b95870(view vf 0x30 = desc) (forward, left, up).
5. c2 = cursor + (1, 1); (s2, e2) = vf 0x40(c2); d2 = normalize(e2 − s2); t2 = 0x180540780(s2, d2, plane
   {n = −f, dist = −f·p}); q = s2 + d2·t2; Δ = q − p (no t2 sign check here).
6. out[0] = −(l·Δ), out[1] = −(u·Δ); return 1.
Already ported: md-camera-drag.ts `cursorSensitivity` / `cursorRay` (the ray there is built from the camera, not via
0x180b1ab60; equivalent for perspective; for ortho 0x180b1ab60 starts FarZ behind the view plane, which only shifts t).
**Gap for the port**: `PreviewInput.trace` must be the scene trace of §2 with mask 0x10000 and return the FIRST entry
after §2's sort (not simply the nearest triangle): see the sort key.

### 8.2 The scene trace

#### 8.2.1 Entry points [D]
- view vf 0x70 0x180b4c6e0(view, pixel, out0xd0, mask, p5, p6) → n = vf 0x68(view, pixel, list, mask, p5, p6); n ≠ 0 →
  copy list[0] (0xd0 bytes) to out; return n ≠ 0. (p5 = 1, p6 = 0 in 0x180b95160; vf 0x68 ignores them.)
- view vf 0x68 0x180b4c810(view, pixel, list0xd0, mask, …): (s, e) = vf 0x40(pixel); len = |e − s|; d = (e − s)/len;
  raw = 0x180b547d0(scene = view[3], view, s, d, mask, rawList, max −1); per raw entry append a 0xd0 entry:
  `+0x00 = raw+0x38 (8 B), +0x08 = raw+0x28 (8 B), +0x10 = raw+0x48 (int), +0x14 = raw.t / len (fraction),
  +0x18 = raw pos (12 B), +0x24 = raw normal (12 B)`, rest 0. Returns the count.
- 0x180b4ae10 (382, = hammer 0x18144e9e0) (W, QPoint pixel, mask, maxCount, rawList): ndc from the widget's
  QWidget rect (W+0x28: x/(w+1)·2 − 1, 1 − y/(h+1)·2; logical pixels), view-proj from 0x180b4d4b0(W+0x58 camera),
  unproject (0x180541db0) → origin, dir; 0x180b547d0(W+0x50 scene, W+0x2920 view, origin, dir, mask, rawList,
  maxCount). Callers: FocusCameraOnCursor (mask 0x10000, max −1), the session frame hover 0x180228410 (mask 0,
  max −1, results → active tool vf 0x78), 0x180b4b420 (mask 0, max 1: tool-scene hover, calls the hit object's
  vf 0 / vf 0x10 hover in/out), the debug view 0x180b46df0 (mask 0, max 0x80; when DAT_181acc300 it traces every
  pixel and shows a QLabel image, green when +0x48 ≥ 0, red otherwise; Msg "%d trace results").

#### 8.2.2 0x180b547d0 (1497, = hammer 0x18145ccf0) (scene, view, start, dir, mask, rawList, maxCount) [D]
1. If scene+0x1f0 (full) or +0x1f1 (partial) dirty: rebuild the triangle tree at scene+0x200:
   0x180b5b380(tree, !full); for each scene node (scene+0x98 count / +0xa0 array of 0x20-byte slots, slot+0x10 node,
   slot+0 = free-list index ≠ i) with node+0x92 set: node **vf 0x50(node, tree)** (adds its triangles), then
   0x180b5bad0(tree); finally 0x180b5c3f0(tree); clear both flags.
2. 0x180b5c470(tree, start, dir, rawList) (672/1281, = hammer 0x18146b1b0): ray vs the tree (0x180abf4b0); per hit a
   0x50 raw entry: `+0 t, +4 pos = start + dir·t, +0x10 normal (3 floats + 4 B at +0x1c), +0x20..+0x4f = the
   triangle's 0x30-byte owner record` (record set by 0x180b5bdf0 per adder: node at record+8, sub-index +0x10 …).
3. For each enabled node (+0x92) that dynamic_casts (CToolSceneNode → **IToolSceneCustomTrace**, TD 0x1817281e8):
   its vf 0(obj, start, dir, tmp, −1); tmp appended to rawList. RTTI lists no class implementing it in this dll [D:
   rtti.txt grep]; so this step is empty in ModelDoc.
4. 0x180b54db0(scene, scene+0x1820, view, start, dir, mask, rawList) (86/911, = hammer 0x18145d2d0):
   dir normalised; segment = start .. start + dir·g_flConfigMaxCoord; a trace context 0x180b3a540(ctx, view, ray,
   mask 0 for the root pass) walks the render tree scene+0x1820 (0x180b39c20 → per child 0x180b1a750 → per scene-
   object class handlers 0x180b3d8b0; the handler list +0xb8 / +0xc0 of the class, then the lists +0xd0 / +0xd8 whose key matches: the model
   instances and the CVertexListSceneObject of the helpers' pick geometry, §14) and
   0x180b516c0 converts ctx hits (0xd0 each at ctx+0x188, count +0x180) to raw entries: t = maxCoord·fraction(+0x14),
   pos +0x18, normal +0x24, raw+0x20 = node (0 in the root pass), +0x28 = hit+8, +0x38 = hit+0, +0x48 = hit+0x10
   (int); if hit+0 object: raw+0x40 = obj vf 0x20(), and when non-null raw+0x48 = (float) its vf 0x28().
   Then for each enabled node that casts to **IToolSceneCustomTraceInfo** (TD 0x181845d50): ctx2 =
   0x180b3a540(ctx2, view, ray, **mask**); info vf 0(info, ctx2); 0x180b516c0(ctx2, node, maxCoord, rawList).
5. count > 1 → V_qsort(rawList, 0x50, cmp 0x180b547a0): **ascending by the int at +0x48, then ascending t**.
6. 0 ≤ maxCount < count → truncate to maxCount. Returns the count.

#### 8.2.3 Which nodes are tested, with what geometry [D]
Tree adders (vf 0x50 of each CToolSceneNode class; vtables from rtti.txt, slot 10):
| class | vf 0x50 | geometry |
|---|---|---|
| CToolSceneModel (0x1812581b0) | 0x180b424c0 (259, = hammer 0x181467920) | only when node+0x100 == 1 and a model (+0xb0): the model's bounds (0x18091d6d0) transformed by the node's 3×4 (+0x60) to an AABB (0x18052c300) → one box (0x180b5b400: 12 triangles) |
| CToolSceneAxis (0x18125a890) | 0x180b6ec30 (337) | when +0x91 and +0xae: three boxes along X, Y, Z of length L = +0xa8, half-thickness L/16, in the node matrix (+0x60) |
| CToolSceneHitBoxes (0x18125ae98) | 0x180b72d00 (287) | each child hitbox (+0xc8 count, +0xd0 array) with +0x91: shape from mins +0xa8 / maxs +0xb4 and matrix +0x60 (0x180528550 → 0x180b5b920) |
| CToolSceneSkeleton (0x18125aa50) | 0x180b6f370 (88/236) | per bone of the model skeleton (+0xb0 vf 0x10 → +0xd0 count, bone matrices +0xd8 stride 0x30): a sphere at the bone origin, radius = float[+0x120][i] (0x180b5c000) |
| CToolSceneJointAxes (0x18125ac60) | 0x180b716a0 (254) | per joint (+0xa0 count, +0xa8 stride 0x10): sphere radius 1 at the joint matrix origin |
| all other classes | 0x1800320f0 (ret) | nothing |
CToolSceneModel's IToolSceneCustomTraceInfo (iface at node+0xa0, vtable 0x181258250) vf 0 = **0x180b456d0** (61, =
hammer 0x181469da0): if node+0x100 == 2 **or ctx mask bit 0x10000** (ctx+0x16 & 1): 0x180b356b0(model instance
node+0xa8, ctx, node+0x120, &DAT_18136d660, 0, −1).
- **So mask 0x10000 = "trace every CToolSceneModel's render triangles regardless of its trace mode (+0x100: 0 none,
  1 bounds box, 2 mesh)"**. Mask 0 (hover) traces meshes only of mode-2 models.
- 0x180b356b0 (71/1494, = hammer **0x18143af30**, the model triangle trace that docs/re/ENTITIES.md "Picking" cites)
  [D]: needs a model (+0x38); trace quality from ctx+0x14 bit0 → 0, bit1 → 1, else 2 (where it
  is consumed: kernel 0x180ac26b0, §14); ray into model space (instance vf 0x58 matrix, 0x180529d10). Common path (no +0x2b0/+0x2b8, vf
  0x170 null, no flag-bit-4 vf 0x78, param_5 0): the **posed** triangle cache (0x180b3f350 builds it from the model
  at the current pose / LOD / mesh-group mask when stale; 0x180b3f830 when flag 0x1000) traced by 0x180b2b140.
  Else: 0x180b40350(ctx, …, model, LOD bit `1 << lod` (vf 0x20, ≥ 0), mesh-group mask (+0x10d ? +0x10e :
  0x1809529a0(...)), …) = static render-mesh triangles. Then, if +0x125, every attached model in +0x3c0/+0x3c8 list
  recursively. Browser equivalent: ray vs the model's triangles at the drawn pose and body groups, in LOD 0 and no level (0x180b31140, I_CLOSED_G39).
- ModelDoc's preview scene holds no CToolSceneAxis / HitBoxes / Skeleton / JointAxes nodes: the CToolSceneModel ctor
  0x180b41ea0 makes them only for flag 1 (attachment nodes: flag 2), and the preview's calls (0x1801e7b07, c41, cb7, d2d,
  0x18005a77c, 0x18007c4e0, 0x1800b994d) pass 0. 3 is passed by the game preview's Spawn tool (vf 0x78 0x180259860), where they
  start hidden (+0x91 = 0), and by 0x180be4790 / 0x180be5600 / 0x180be58a0: methods of the economy item
  preview object (ctor 0x180bde650), which ModelDoc's preview makes each frame (0x1801e6970, from 0x1801efbc8) for the entries
  of its list +0x6d8 (-1 the open model, else an item definition). So "holds none" is true while no item is previewed; what
  fills the list was not followed, and the port has no item preview (ModelDoc draws helpers through CModelDocHelper_*, which are not tool-scene nodes and are NOT
  traced here). The CToolSceneModel's +0x100 writer: SetTraceMode 0x180b456a0, called only by 0x18007c150 (hand pose); ctor
  0x180b41ea0 writes 0 [D 2026-12-18].
- No ground plane / grid in the trace (CToolRenderableGroundPlane is a render callback, CToolSceneGrid's vf 0x50 is ret).

#### 8.2.4 Port shape (what a 1:1 trace needs)
Sorted raw hits from: model triangles (mask 0x10000 or mode 2), bounds boxes (mode 1), axis / hitbox / bone / joint
shapes if those nodes exist; sort by (+0x48 int asc, t asc). For a model triangle hit +0x48 comes from 0x180b516c0
(hit+0x10, or the hit object's vf 0x28 as float) [D 2026-12-23: 0x180b2b140 stores its 7th argument
at hit+0x10 and its 3rd at hit+0; both callers pass 0 as the 7th (0x180b356b0 at 0x180b35ac0, 0x180b40460 at
0x180b40afb), and the object is CToolSceneModel +0x120, null here]: the key of every model hit is 0, so the nearest hit
comes first.

### 8.3 Fly keys / Think

#### 8.3.1 Think 0x180b975c0 (175, = hammer 0x1814a67d0, ported as camera-motion.ts `think` for CMapView) [D]
Called per frame by 0x180b49bc0 (= hammer 0x18144ddd0) and by the session frame 0x180228410.
1. Ortho (desc+0x918 == −1) → skip to 4 (no timestamp update).
2. +0xd28 == 0 → +0xd28 = Plat_MSTime(). now = Plat_MSTime(); dt = (now − +0xd28)/1000 (unsigned ms); +0xd28 = now.
   dt > 0.3 → dt = 0.3. dt > 0 (after clamp) → PollMove(cam, dt) (0x180b97860). (dt == 0 → no poll.)
3. 0x180b98500 (speed HUD line).
4. 0x180b98230; if +0xd58: scene vf 0x10(); +0xd58 = 0.

#### 8.3.2 PollMove 0x180b97860 (1197, = hammer 0x1814a6a70 PollMoveCommands; port camera.ts `integrate`) [D]
v(h) = FUN_180a4aaa0(cam, hash) (IBindTarget_GetCommandValue, 0..1). Hashes (MurmurHash2 lc, seed 0x31415926):
F = v(MoveCameraForward3D 0x3dc1902d) − v(MoveCameraBackward3D 0x71b68dd4); R = v(Right3D 0xa52b77b2) −
v(Left3D 0xbc1e31df); U = v(Up3D 0x8a8f36f8) − v(Down3D 0x22978809); P = v(PitchCameraDown 0xfba94f0d) −
v(PitchCameraUp 0x6dfa984b); Y = v(YawCameraLeft 0xad2c7f04) − v(YawCameraRight 0xdd0036ba).
1. P ≠ 0 → pitch += P·dt·180 (0x180b1b910, clamped ±90); +0x10 = 1. Y ≠ 0 → yaw += Y·dt·180 (0x180b1c4e0, wrap
   [0,360)); +0x10 = 1.
2. If the bind manager says this target is active (0x180a4adf0 → 0x180a50200) and DAT_181aad088 exists: its vf 0x138
   fills 6 floats (translate xyz, rotate xyz: a 3D-input device) → 0x180b97670(cam, v6, dt·100, 1.0) (245/490, =
   hammer 0x1814a6880): if any non-zero: 3D: yaw += −r.z·k, pitch += −r.x·k, forward move m = −t.y·k (0x180b1b640),
   +0xd50 = clamp(+0xd50 − m, ±1e5), notify; always: left move −k·t.x, up move −k·t.z; +0x10 = +0xd58 = 1, scene
   vf 0(1). [browser: no such device; skip, labelled]
3. Velocities +0xd2c (fwd) / +0xd30 (side) / +0xd34 (up); max = mult(+0x20) × +0xd38 / +0xd3c / +0xd40; accel =
   mult × +0xd44 / +0xd48 / +0xd4c. Per axis with input a: a == 0 → 0; accel == 0 → max·a; else start = current
   if it points the same way as a (a > 0: max(cur,0); a < 0: min(cur,0)), + accel·a·dt, clamp ±max.
   ModelDoc constants (RefreshSceneSettings 0x180b968f0 from scene vf 0x50 / 0x58, both 0x1800fe1e0 = 1000): max
   fwd 1000, side / up 750; accel = max / (1000/1000) → 1000 / 750 per s² (md-camera.ts MD_SCENE has them).
4. z0 = position before moving (0x180b1b5f0). vF ≠ 0 → 0x180b95e30(cam, vF·dt) (118, = hammer 0x1814a52f0): move
   forward (0x180b1b640) and **+0xd50 (orbit distance) = clamp(+0xd50 − vF·dt, ±1e5)**, +0x10 = +0xd58 = 1, scene
   vf 0(1). vR ≠ 0 → move along left by −vR·dt (0x180b1b6e0). vU ≠ 0 → up by vU·dt (0x180b1b780). Each sets
   +0x10, +0xd58.
5. Lock height (+0xd7d) → position.z = z0 (0x180b1b980).
6. Any of P, Y, F, R, U non-zero → +0x28 = 1 and scene vf 0(scene, 1); else +0x28 = 0 (+0x28 feeds GetBindFlags
   bit 4 "active", see APP.md 0x1814a5010).
No Shift / speed key inside Think: speed only via +0x20 (Increase/Decrease/ResetMoveSpeed).
Keys: only W/A/S/D are bound (shared_tool_key_bindings Camera: Forward W, Left A, Backward S, Right D); Up/Down,
Pitch, Yaw have no default key in shared_tool_key_bindings or modeldoc_editor_key_bindings (docs/data/keybindings.json,
docs/data/modeldoc_nodes.json). They are polled, so held state = the bind manager's button state; they apply only
while their binding is active (the Camera target is active in the bind stack: in practice while a camera drag such
as RMouse MouseControlCamera3D or the Z fly toggle runs) — corrected in §14.1: no required flags, so they run while held.
Hammer port to reuse: features/viewport/camera-motion.ts + camera.ts (note: that port clamps pitch to ±89°; the
decompile's 0x180b1b910 clamps ±90 per md-camera.ts).

#### 8.3.3 0x180b98230 (167/712, = hammer 0x1814a7300) [D]
c = DAT_181aad088 ? vf 0x1a8() : 1. When c ≠ +0x2b: +0x2b = c; for the descriptor commands with hashes 0x311f8000
(ZoomForwardBack3D), 0x31708435 (PanCamera3D), 0xea16a5d8 (RotateAboutTarget3D): c → cmd+0x28 |= 6, else &= ~6
(capture-flag bits 1|2). Browser: DAT_181aad088 is g_pToolFramework2 (ToolFramework2_002); vf 0x1a8 (toolframework2 0x18004c300) is its
setting hide_cursor_during_camera_manipulation (default 1, 0x1800462bd); so c = 1 → the three drags keep flags 7.

#### 8.3.4 Speed HUD 0x180b98500 (141/383, = hammer 0x1814a75d0; ported camera-hud.ts) [D]
HUD = scene vf 0x80 (ModelDoc: W+0x50+0xa80, exists). Shown when +0x1d (speed changed) and GetBindFlags & 4 and
the value ≠ shown (+0x24): "Movement Speed: %0.*fx   [%s] to reset", precision clamp(1 − (int)log10(mult), 0, 3),
key of ResetMoveSpeed (0xbff7d439); Show(0, text, 1, 4, 0) → id +0xd9c. Not active → remove (+0xd9c, +0x24 = −1).

#### 8.3.5 MouseControlCamera3D_Toggle (Z) 0x180b963f0 (185/543, = hammer 0x1814a5600; ported camera-nav-commands.ts) [D]
Runs if +0x2a already on, or DAT_181aad088 null, or its vf 0x198() **true** (so turning ON needs vf 0x198 true or no
framework; docs/re/SAVED_CAMERAS.md says "while vf 0x198 is false or absent": the decompile says true — fix that note).
+0x2a ^= 1; on → bind manager begin command 0xad4656 (MouseControlCamera3D, 0x180a4e660), off → end (0x180a4e850).
HUD: on → "Fly [Toggle: %s]" (key of hash 0x5eefbdd9) with the fly icon → id +0xd94; off → remove +0xd94.
Phase 0 (bind slot 0x40), required flags 2 (3D).

#### 8.3.6 Move-speed state
+0x20 multiplier (×1.2 ≤ 10 / ×0.8 ≥ 0.001 via 0x180b95eb0 = hammer 0x1814a5370, both Increase/Decrease, phase 5,
required 4); ResetMoveSpeed phase 0 = LAB_180b97d10 (no hammer match; body: +0x20 = 1.0, +0x1d = 0, then 0x180b98500; hammer's is
0x1814a6f20 "→ 1, +0x1d = 0"). +0x1d changed flag, +0x24 shown value. md port: md-camera-drag.ts `stepMoveSpeed`.

### 8.4 Selection framing

#### 8.4.1 CameraLookAtSelection 0x180b95fa0 (367, = hammer 0x1814a5460; ported viewport/camera-frame.ts) [D]
Bound Ctrl+Alt+A (Camera), phase 5; also called by the View Settings "Lock Camera To Selection" slot 0x180043460.
1. ok = scene vf 0x28(&centre, &mins, &maxs) (ModelDoc 0x180103270, §4.3); false → nothing.
2. Ortho (+0x918 == −1): 0x180b94df0(cam, centre) (recentre, md-camera.ts `recentre`); +0xd58 = 1; return.
3. p = position (0x180b1b410); SetPosition(p) (0x180b1b980, same value); LookAt(centre) (0x180b1bcc0).
4. (perspective) +0xd50 = +0xd54 = min(|p − centre|, 1e5); ortho scale = 1 (0x180b1c0c0).
5. +0xd58 = 1.
Ported: preview/md-camera-focus.ts `cameraLookAtSelection`.

#### 8.4.2 SnapCameraToSelection 0x180b96ae0 (= hammer 0x1814a5cf0): already ported (md-camera.ts `frame`; §2.2 doc).

#### 8.4.3 Scene vf 0x28 = 0x180103270 (339) and selection bounds 0x18022acf0 (634) [D]
0x180103270: W+0x2940 (session) null → false. Else b = 0x18022acf0(session); if b.min > b.max on any axis →
b = 0x1801f0b00(session+0xbd8 compiled preview); centre = (min+max)/2; true.
0x18022acf0: b = (FLT_MAX ×3, −FLT_MAX ×3); doc = session+0x120 or +0x118; the active tool (0x1800be680 twice) vf 0x30
(b) true → return. Else union of vf 0x40 bounds over the selected helpers (0x1805e88d0 visitor over the
PrimarySelectionSet 0x1805e1440), **then union of vf 0x40 over the compiled preview's list (preview +0x470 count /
+0x478 array)**. Already ported: md-preview-model.ts `frameBounds`, md-selected-helpers.ts. The list is
the compiled preview's selection (`preview/compiled-selection.ts`). The items of both lists are nodes: vf 0x40 is
0x1805eb850, the union of the node's helpers' vf 0x28 (§14.23); the browser unions the document nodes only.

#### 8.4.4 FocusCameraOnCursor (F) 0x180102810 (884) [D, tail read]
param_1 = the ModelDocSceneWidget bind target (+0x80 session, +0x90 W). Order:
1. p = W.mapFromGlobal(QCursor::pos()); not inside W.rect() → return.
2. hit = (0, 0, 0) (all three start at 0).
3. g = session+0xc00 (game/physics preview). If g and 0x180257de0(g) [true when g+8's KeyValues
   "modeldoc_editor_preview_model" equals the document's name from 0x1802325a0] (called twice) and (g+8) vf 0x68()
   ≠ 0 (a physics world: simulation running) → **physics branch**: (o, d) = 0x180b46a00(W, p) (same unprojection as
   0x180b4ae10); end = o + d·(2·g_flConfigMaxCoord·1.7320508); (g+8) vf 0x18(&o, &end, &res {int −1, pos …});
   hit = res.pos when all three components are finite (exponent ≠ 0xff), else stays 0.
   **Otherwise**: n = 0x180b4ae10(W, p, mask 0x10000, max −1, list); n ≠ 0 → hit = list[0].pos (+4), the first entry
   after §2.2's sort.
4. pos = camera position (0x180b1b410(W+0x9a0)); 0x180b97e40(cam W+0xf0, pos, hit) = SetPosition(pos) +
   LookAt(hit) (the camera turns in place, also in ortho views).
5. 0x180b98100(cam, hit) (= hammer 0x1814a7120 = FUN_1814a7130 of 20261112): perspective only: +0xd50 = +0xd54 =
   min(|pos − hit|, 1e5), ortho scale 1.
**A miss (or a non-finite physics hit) makes the camera look at the world origin (0,0,0).**
Browser: the physics branch needs the game-preview simulation (not ported: skip, labelled).

### 8.5 Camera bind descriptor 0x180b922d0 (9956, = hammer 0x1814a1a90 = CBindTargetDescriptor_CBindableCamera::Init) [D via the hammer twin + match]
Context "Camera", class CBindableCamera, parent "SharedToolCommands", 31 commands. Slots: 0x40 phase 0 (begin),
0xc0 phase 2 (drag-move), 0x180 phase 5 (execute), 0x1c0 phase 6 (end). Keys from shared_tool_key_bindings.txt.
| command | key | handler(s) ModelDoc (hammer) | required flags | capture | ported in md? |
|---|---|---|---|---|---|
| MoveCameraForward3D / Backward / Left / Right | W / S / A / D | polled by 0x180b97860 | – | – | yes |
| MoveCameraUp3D / Down3D, PitchCameraUp / Down, YawCameraLeft / Right | (none) | polled | – | – | polled (unbound) |
| IncreaseMoveSpeed / DecreaseMoveSpeed | MWheelUp / MWheelDn | p5 0x180b95eb0 (0x1814a5370) | 4 | – | yes (wheel while dragging) |
| ResetMoveSpeed | MMouse | p0 LAB_180b97d10 (0x1814a6f20) | 4 | – | yes |
| ZoomCameraIn / Out | MWheelUp / Dn | p5 0x180b96fa0 (0x1814a61b0) | 8 | – | yes |
| ZoomAllCamerasIn / Out | Ctrl+MWheelUp / Dn | p5 0x180b96fa0 | – | – | as ZoomCamera (one view) |
| MouseControlCamera | (none) | p0 0x180b95f00, p2 0x180b96830 (0x1814a5a40), p6 0x180b963c0 | – | 7 | no (unbound) |
| MouseControlCamera3D | RMouse | p0 0x180b95f00, p2 0x180b96680, p6 0x180b963c0 | 2 | 7 | yes |
| MouseControlCamera2D | RMouse, Alt+MMouse | p0 0x180b95f00, p2 0x180b96610, p6 0x180b963c0 | 1 | 1 | yes |
| MouseControlCamera3D_Toggle | Z | p0 0x180b963f0 (0x1814a5600) | 2 | – | yes (no HUD line) |
| HorizontalStrafeCamera / VerticalStrafeCamera / MouseLook3D | Shift / LMouse / Shift | modifiers 0 / 1 / 2 | – | – | yes |
| ToggleLockCameraHeight | Ctrl+L | p5 0x180b94f90 (0x1814a4780; HUD "Lock Height [Toggle: %s]") | – | – | flag only, **no HUD line** |
| ZoomForwardBack3D | Alt+RMouse | p0 0x180b95f00, p2 0x180b97330 (0x1814a6540, inexact match), p6 0x180b963c0 | 2 | 7 | yes |
| ZoomForwardBack2D | Alt+RMouse | p0, p2 0x180b97260 (0x1814a6470), p6 | 1 | 7 | yes |
| PanCamera3D | Alt+MMouse | p0, p2 0x180b96a60 (0x1814a5c70), p6 | 2 | 7 | yes |
| RotateAboutTarget3D | Alt+LMouse | p0, p2 0x180b968c0 (0x1814a5ad0), p6 | 2 | 7 | yes |
| SnapCameraToSelection | Shift+A | p5 0x180b96ae0 (0x1814a5cf0) | – | – | yes |
| CameraLookAtSelection | Ctrl+Alt+A | p5 0x180b95fa0 (0x1814a5460) | – | – | **no** |
Required flags against GetBindFlags (APP.md 0x1814a5010: 2D → 9, 3D → 10, active 3D → 6). Capture 7 on the three
drags of §3.3 drops to 1 when DAT_181aad088 vf 0x1a8 is false.
Missing from use-preview-input.ts: fly keys (Think), Z toggle, CameraLookAtSelection, FocusCameraOnCursor (F,
ModelDocSceneWidget), Lock Height HUD, the speed HUD line, MouseControlCamera (unbound: nothing to wire).

### 8.6 Open items
- Closed 2026-12-25: the trace handlers, the scene's helper nodes, ResetMoveSpeed, DAT_181aad088 and the +0x470 list
  (answers in place above, I_CLOSED_G30_MODELDOC.md).
- The fly toggle's gate vf 0x198 is the setting allow_fly_mode_2 (toolframework2 0x18004c2e0, read at 0x180046291 with
  default 0; the Asset Browser's "Allow camera fly mode"). The browser has no such setting: the toggle always works.
- Doc fix: SAVED_CAMERAS.md 0x1814a5610 note on vf 0x198 (decompile: on needs vf 0x198 true or no framework).
- Repo doc inconsistency: ENTITIES.md calls 0x18143af30 the model trace (matches modeldoc 0x180b356b0 = hammer
  20261124 0x18143af30), PHYSICS_TOOL.md / physics-shapes.ts call FUN_18143af30 a flags test (likely a 20261112
  address); not checked further.


## 9. Port plan: five packages

All new code goes under `web/src/features/modeldoc/preview-tools/` (components in `preview-tools/components/`), kebab-case
modules, one component per `.tsx`, ≤ 300 lines, no barrels, relative imports naming the defining file. The shared
types are committed in **`preview-tools/preview-tool-types.ts`** (tool ids, phases, SelectMode, SelectionEntry,
SceneHit / HitOwner, SceneTrace, PickTriangles / PickSource, PickResult / PickKv / PickListener / PickState,
ManipulationMode / Space, ToolSettings, ManipulatorSet, PreviewTool, ToolInput, ToolCursor, ToolPrimitive,
PreviewToolEvent, OpSelection). A package that needs another interface changes that file only by adding to it, and
says so in its report.

Every package keeps the CLAUDE.md rules: the address next to each ported line; no invented defaults (the session
constructor values in §4.2 are read, not assumed); docks read sessions through `useWindowSessionPick`; nothing per
frame goes into a zustand store (hover, cursor and the lasso live in module state with `frame-demand` redraws);
helper pick triangles are cached per resolved helper (the "ModelDoc docks" rule) and rebuilt only when the helper
changes; ModelDoc ops p95 < 40 ms over ≥ 20 runs on a large real .vmdl (memory "ModelDoc perf 40 ms").

**Merge order** (the parent's job): P2 → P3 → P1 → P4 → P5. P2 and P3 only provide; P1 wires the host into the pane;
P4 and P5 plug into P1's host. Each package compiles and tests on its own against the types file (fixtures for the
other packages' functions); the wiring edits named below are the only cross-package touch points, and each file is
edited by exactly one package.

### P1: tool host + Tool_Selection (≈ 21 KB of code, ~1,150 TS lines, 8 new files)
Ports: SetActiveTool 0x1802322a0; the hover part of the session frame 0x180228410 (trace → vf 0x78 → vf 0x80 → +0xce8
→ helper state 0x20); FUN_180233400 helper state refresh; the bind dispatch of the three tool contexts (phases 0 / 2 /
5 / 6, modifiers, capture; LMouse shared by Select / MoveManipulator / BoxSelect); Tool_Selection whole (§2: Init,
Activate / Deactivate, hover 0x180254020, Select 0x1802554d0, DeselectAll 0x1802557a0, Box / Lasso 0x180255bb0 /
0x180255cb0 / 0x180255e10, LassoApply 0x180255f70, cursor 0x180254da0, draw 0x180254350, context menu 0x180254f80,
the selection / mode / space / helpers-recreated listeners, RebuildManipulators 0x180254e20 calling P3's set);
selection set apply FUN_1805e9ce0 (modes 1–5) and Deselect All FUN_18022f8e0; helper lasso tests (vf 0x40 / 0x48 /
0x50 of the 12 classes in §3.4); CLasso::TestPoint 0x181425f20 / TestOBB 0x181428ae0 (hammer twins of
0x180b1efd0 / 0x180b217d0) with End's raster (the lib port skipped it).
New files: `tool-host.ts` (stack, SetActiveTool, events, per-frame hover), `tool-binds.ts` (contexts Tool_Selection /
Tool_Picker / Tool_VertexAttachment from modeldoc_nodes.json `bindings`, phases, modifiers), `selection-tool.ts`,
`selection-tool-drag.ts` (MoveManipulator / Box / Lasso handlers), `selection-apply.ts` (FUN_1805e9ce0,
FUN_18022f8e0, LassoApply), `helper-lasso.ts` (vf 0x40 / 0x48 / 0x50 per class), `use-preview-tools.ts` (pointer / key
routing for the tool contexts, cursor), `components/PreviewToolLayer.tsx` (renders the active tool's
`ToolPrimitive`s: lasso, lines, points, world / screen text).
Edits (sole owner): `components/PreviewPane.tsx` (trace = P2's `traceScene`, mount PreviewToolLayer, P3's
`ManipulatorGizmos`, P5's `MeshOpHelpers`, the pointer routing before the camera's); `hooks/use-preview-helpers.ts` +
`preview/md-selected-helpers.ts` (hovered node → state 0x20); `modeldoc-store.ts` (selection entries with type / sub
for sub-object selection, the "Select" / "Lasso select" / "Deselect All" undo labels); `lib/lasso/lasso.ts`
(TestPoint / TestOBB / raster); `modeldoc-actions.ts` (one dispatch line into `tool-binds.ts` for the three tool
contexts, plus the command tables P3 / P4 export, listed in the types file as `ToolCommandTable`).
Tests: node:test for selection-apply (modes 1–5, order kept, already-selected early return), helper-lasso (point /
OBB inside / partial against hand-built lassos), tool-host (stack restore, ActiveToolChanged order), lasso raster vs
hammer cases. Headless Edge (tools/edge/edge-slot.mjs only, own dev server): open a large .vmdl, click an
attachment helper → selected, Shift / Ctrl clicks, box and lasso (MMouse) with the intersecting toggle, Esc, timing
of select p95 < 40 ms.

### P2: scene trace + helper pick geometry (≈ 18 KB, ~950 lines, 6 new files)
Ports: 0x180b4ae10 (widget pixel → ray; ndc x = 2x / w − 1 with the QRect width — "w + 1" was wrong, §14), 0x180b46a00 (screen → ray), view vf 0x40
0x180b1ab60 / vf 0x68 0x180b4c810 / vf 0x70 0x180b4c6e0, the trace 0x180b547d0 (tree adders that exist in ModelDoc,
custom traces (none), the render-tree pass 0x180b54db0 / 0x180b516c0, the sort 0x180b547a0, truncation), the
CVertexListSceneObject ray test 0x180b22940 (= hammer 0x18143cac0), the model triangle trace 0x180b356b0 (= hammer
0x18143af30) at the drawn pose / LOD / body groups, CToolSceneModel trace info 0x180b456d0 and the +0x100 mode, and
the pick geometry of the 29 ModelDoc helper draws in §3.3 (each one's pick-id part; prism FUN_180b10630 = hammer
0x1814146f0, reuse features/box-helper/handle-pick.ts `ringBasis` / `rayTri` where identical).
Reads first: raw +0x48 for each source (helpers 0 per §3.2, manipulators, model triangles: 0x180b2b140 hit+0x10).
New files: `scene-trace.ts` (`traceScene: SceneTrace`, sort, truncation), `trace-ray.ts` (pixel → ray both ways),
`vertex-list-trace.ts` (0x180b22940), `model-trace.ts` (0x180b356b0 path the preview hits), `helper-pick-shapes.ts`
+ `helper-pick-parts.ts` (per-class pick triangles from the resolved helpers, cached per resolved helper; a
`PickSource` registry per session that P3 also feeds with manipulator triangles).
Edits (sole owner): `components/ModelDocHelpers.tsx` (only its header note on the mode-0x1f prisms: now ported as pick
geometry, nothing visible), `preview/md-helper-geometry.ts` if a shape helper must be shared (read-only otherwise).
Tests: node:test on every pick shape vs hand-computed hits, sort order (key then t), max-count truncation, ray build
(perspective / ortho, the + 1 widget rect). Headless Edge: hover over each helper class on a large .vmdl, the hit
list per frame < 2 ms (trace runs every frame: no allocation per frame, triangles cached).

### P3: manipulators, gizmo, Settings Toolbar (≈ 32 KB own + reuse of the map gizmo, ~1,350 lines, 8 new files)
Ports: the manipulator set (§4.1, all rows), CToolManipulatorGizmo (vtable 0x1812554a8: its slots, the begin / drag /
end, values vf 0x50, cursor vf 0x48, context menu) over the map editor's CGizmo port (features/viewport gizmo-pick /
gizmo-hover / translate- / rotate- / scale-drag / box-drag: imported, not copied; a twin that differs gets its own
port with both addresses), every helper class's IToolManipulatorTarget (§4.4), the transform writes and their undo
(§4.3) with the +0xba4 / +0xb50 deferred update and Force Updates, SetManipulationMode / Space / ToggleSpace /
Shrink / EnlargeGizmo, ToggleLassoSelectIntersecting / ToggleSelectSubobjects / ToggleForceUpdatesDuringManipulation,
the Settings Toolbar (0x180105f00, all 13 entries, ids 6–8 / 11 calling their existing commands when ported, else
disabled with a note), and the session's initial values of +0xba8 / +0xbac / +0xbb0 / +0xd84 / +0xeb4 (session ctor
FUN_180224160 and the tool settings load / save).
New files: `manipulator-set.ts`, `manipulator-gizmo.ts`, `manipulator-drag.ts`, `manipulator-targets.ts` (+
`manipulator-targets-shapes.ts` if it passes 300 lines), `tool-settings-store.ts` (`ToolSettings` per session),
`manipulator-commands.ts` (a `ToolCommandTable`), `components/ManipulatorGizmos.tsx`, `components/SettingsToolbar.tsx`.
Edits (sole owner): `components/ModelDocEditor.tsx` or the toolbar row it renders (mount SettingsToolbar where §4.2 of
MODELDOC_WINDOW.md puts it), `hooks/use-modeldoc-keys.ts` only if Tab / Ctrl+NumSub need a key name it lacks.
Tests: node:test for the set's hover / active / rebuild, per-target transforms (attachment / bone / box / locator
axis) through begin / tick / end, undo records (one per drag, document shared), mode / space events. Headless Edge:
T / R / E drags on an attachment and a box on a large .vmdl, Tab, Esc back to Selection, drag tick p95 < 40 ms.

### P4: picker + its consumers + Tool_VertexAttachment (≈ 27 KB, ~1,300 lines, 9 new files)
Ports: Tool_Picker whole (§5.1: Init incl. the extra names, hover 0x18024f1c0, Pick / CancelPick / LassoPick,
completion 0x180250fe0, ray KV 0x180252940, lasso 0x1802504f0 with the 4 px spacing and Douglas–Peucker 0x18024fb00 /
0x18024f9f0 / 0x180528b90, cursors, world-text and lasso draw as ToolPrimitives, events), BeginPick 0x180250df0, the
consumers (§5.2: CQModelDocPickerWidget pick / box lasso / Go To with FUN_18022af70 "Go To Node: %s",
CQAttributeEditor_ModelDocPicker rows, CQNodeEditor_2DBlend OnPickAnim, outliner / compiled-outliner mouse press and
OnItemActivated name picks, the go-to state controller for outliner-view.ts rowLook, the trees' pick-event repaint),
Tool_VertexAttachment whole (§6: entry 0x1802a1770 with its three statuses and the options dialog, Activate /
Deactivate / Finish, hover 0x18029f1a0 on P2's model trace, frame 0x18029dc80, Create 0x1802a0b50 with its undo,
render 0x1802a1060 as ToolPrimitives, the "Finish Placing Attachments" menu item).
New files: `picker-tool.ts`, `picker-lasso.ts`, `loop-simplify.ts`, `pick-kv.ts`, `begin-pick.ts`,
`vertex-attachment-tool.ts`, `vertex-attachment-hover.ts`, `vertex-attachment-create.ts`, `vertex-attachment-commands.ts`
(+ `components/VertexAttachmentOptionsDialog.tsx` through components/dialogs).
Edits (sole owner): `components/node-widgets/GenericPicker.tsx`, `LassoPicker.tsx`, `NodePicker.tsx` (enable the
eyedropper / Lasso / Box Lasso, Go To through FUN_18022af70), the property-editor ModelDocPicker row
(`props/prop-widget.ts` or the row component that draws it), the 2DBlend node widget, `components/OutlinerPane.tsx` /
`OutlinerRow.tsx`, `components/CompiledPreviewOutliner.tsx`, `outliner-view.ts` (controller input only),
`components/ModelDocMenuBar.tsx` (Tools menu Create Attachment From Vertex and (Options...)), `props/pick-lists.ts`
(the extra names' writer = Picker Init).
Tests: node:test for loop-simplify (tolerance 2 px, closed loop, n < 4), lasso NDC conversion and degenerate case,
ray KV, completion / cancel / restore order, the VA frame and the influence top-N / renormalise. Headless Edge: pick a
bone into a ModelDocPicker row, SCREEN_RAY into SelectFaceByTrace, SCREEN_LASSO into SelectByLasso, outliner pick,
Create Attachment From Vertex on a skinned model; p95 < 40 ms for each completion.

### P5: camera commands + mesh-op runtime (≈ 24 KB, ~1,250 lines, 8 new files)
Camera (§8): fly keys through Think 0x180b975c0 / PollMove 0x180b97860 (reuse viewport camera-motion.ts `think` /
camera.ts `integrate` with the ModelDoc constants and pitch ±90), the Z toggle 0x180b963f0 with its HUD line,
CameraLookAtSelection 0x180b95fa0 (Ctrl+Alt+A), FocusCameraOnCursor 0x180102810 (F, mask 0x10000 on P2's trace, miss
→ origin), the Lock Height and speed HUD lines, the pan trace (md-camera-drag.ts takes P2's trace, first entry after
the sort), the selection bounds' compiled-preview union (+0x470 / +0x478, read it first).
Mesh-op runtime (§7): the evaluate chain (0x1806f59c0 / 0x1806f5d00 / 0x180715760 and the preview trigger, read
first) producing the op output mesh +0xc0 and selection +0x2e0 for the ops whose Apply is ported (SelectFaceByTrace
0x180709980 with the mesh ray trace 0x18057c010 = hammer 0x180c81800; SelectByLasso 0x1807063e0 read in full);
an op whose Apply is not ported stops the chain there (no output for it and its children, labelled in code); the
draw-only helpers MeshOpSelection 0x180093c20, SelectByLasso 0x180092f10 / 0x180092c00, FaceByTrace 0x180092910,
VertexTransform 0x180091f00 (ClothVertexMap / FoliageVertexNormals only if their state is reachable); the
mesh-op button consumers (0x1806f2300 MoveViewportCamera, the notes of mesh-op-buttons.ts / GenericButtons.tsx
that need +0xc0 / +0x2e0).
New files: `camera-fly.ts`, `camera-focus.ts` (LookAtSelection + FocusCameraOnCursor), `mesh-op-eval.ts`,
`mesh-op-selection.ts` (three handle sets + readers), `mesh-ray-trace.ts`, `mesh-op-select-applies.ts`,
`components/MeshOpHelpers.tsx` (+ `mesh-op-helper-geometry.ts`).
Edits (sole owner): `hooks/use-preview-input.ts` (fly keys, Z, Ctrl+Alt+A, F, HUD), `preview/md-camera-drag.ts` (trace
source), `preview/md-helper-table.ts` (meshopselection / selectbylasso / selectfacebytrace / MeshOpVertexTransform
declarations), `node-widgets/mesh-op-buttons.ts` + `components/node-widgets/GenericButtons.tsx` (header correction:
lasso_world_to_proj is not sent; the clicks that need the op mesh), `docs/re/SAVED_CAMERAS.md` (the vf 0x198 note).
Tests: node:test for Think / PollMove with ModelDoc constants (dt cap 0.3, ±90 pitch), Focus miss → origin, mesh ray
trace on hand-built meshes (AABB slab, fan / triangulated faces, t < best), FaceByTrace modes 0 / 1 / 2 and expand,
handle-set copy to children. Headless Edge: WASD fly while RMouse is held and with Z, F on a model, Ctrl+Alt+A; a
SelectFaceByTrace op picked by ray shows its faces in 0x96ff00b4; p95 < 40 ms.

### Totals
| package | own binary code (bytes, approx.) | new files | est. lines | existing files edited |
|---|---|---|---|---|
| P1 | 21 K | 8 | 1,150 | 6 |
| P2 | 18 K | 6 | 950 | 1–2 |
| P3 | 32 K (+ reuse) | 8–9 | 1,350 | 1–2 |
| P4 | 27 K | 9–10 | 1,300 | 9–10 |
| P5 | 24 K | 8 | 1,250 | 6 |
| all | ≈ 122 K | ≈ 40 | ≈ 6,000 | ≈ 25 |
No existing file is edited by two packages. Disjointness check list: PreviewPane.tsx P1; use-preview-input.ts P5;
use-preview-helpers.ts / md-selected-helpers.ts P1; md-helper-table.ts P5; ModelDocHelpers.tsx P2; modeldoc-store.ts
P1; modeldoc-actions.ts P1; lib/lasso/lasso.ts P1; ModelDocMenuBar.tsx P4; outliner files P4; node-widget pickers P4;
mesh-op-buttons.ts / GenericButtons.tsx P5; md-camera-drag.ts P5; ModelDocEditor.tsx (toolbar mount) P3;
use-modeldoc-keys.ts P3; SAVED_CAMERAS.md P5; pick-lists.ts P4.

### Not portable / unreachable
- Game-preview tools 2–4 (Grab / Shoot / Spawn) and the physics branches (mouse grab 0x18021cef0, FocusCameraOnCursor's
  physics trace, cursor 0x12 / 0x13): they need the running game / physics simulation; the browser keeps the
  non-physics branch, labelled.
- The 3D-input device (DAT_181aad088 vf 0x138) in PollMove; the debug trace view 0x180b46df0 (DAT_181acc300).
- Mesh-op Applies other than the two selection ops (≈ 70 op classes, each its own vf 0x2a8): outside this feature.
- hammer.dll 20261124 is not in Ghidra (only 20261112): twin addresses come from match.json; read hammer bodies in
  the 20261112 program at the documented offset (memory "Ghidra build mismatch").

## 10. Outside modeldoc_editor's own code

modeldoc_editor.dll imports only tier0, embree3, Qt and the CRT. Everything else the feature runs is statically linked
into it:
| library code (in modeldoc_editor) | hammer 20261124 twin | in Ghidra | port in web |
|---|---|---|---|
| toolscene trace / views 0x180b46000–0x180b5d000 | 0x18144e9e0, 0x18145ccf0, 0x18145d2d0, 0x18146b1b0, 0x1814616b0 | modeldoc program yes; hammer only as 20261112 | none (P2) |
| render tree / pick ids 0x180b0c250, 0x180b170b0, 0x180b3d8b0, 0x180b22940 | 0x1814478a0, 0x18143cac0 | same | box-helper/handle-pick.ts (the map's helper handles) |
| CLasso 0x180b1e900–0x180b22000 | 0x181425xxx–0x181429xxx (16 of 33 match) | same | lib/lasso/lasso.ts (Begin / AddPoint / End / IsActive; TestPoint / TestOBB missing) |
| world / screen text, prisms, lines 0x180b10630, 0x180b16e80, 0x180b147f0, 0x180b117b0, 0x180b11970 | 0x1814146f0, 0x18141c800 … | same | viewport text (UI.md), helper drawing |
| tool manipulators 0x180b04000–0x180b0c000 | (5 of 133 match) | modeldoc yes | none (P3) |
| CGizmo + helpers 0x180ed2000–0x180ee1000, 0x1804b1800–0x1804b6000 | 129 / 65 functions match | same | features/viewport gizmo ports |
| CBindableCamera 0x180b92000–0x180b99000 | 0x1814a1a90 … 0x1814a75d0 | same | viewport camera-motion.ts / camera.ts / camera-frame.ts / camera-hud.ts; md-camera*.ts |
| half-edge mesh / parametric mesh ops 0x18054xxxx–0x18071xxxx | 0x180c3xxxx–0x180f9xxxx (and toolframework2.dll 20261124) | modeldoc yes; toolframework2 20261124 in project | lib/mesh (map mesh), none of the op library |
| document / selection sets 0x1805dxxxx–0x1805fxxxx (modeldoc_utils code linked in) | – | modeldoc yes (modeldoc_utils.dll is in the project but not called) | modeldoc-store.ts |
| KV3 / schema 0x180adxxxx–0x180afxxxx | – | yes | lib/kv3 |
| meshsystem / modellib 0x18091xxxx | – | yes (meshsystem.dll in the project is not called) | model readers |
| Qt 5.15.2 (QCursor shapes, palette roles) | – | no (Qt source) | – |

## 11. Function inventory (this feature, sizes in bytes)

Tool host / session: 0x180224160 setup, 0x1802322a0 SetActiveTool 96/302, 0x180228410 frame 1749 (hover part),
0x180233400 helper state refresh 71/1396, 0x18022f980 helper state 184, 0x18023f640 ActiveToolChanged, 0x18022b3d0
status 195, 0x18022d220 cursor ray 202, 0x18022acf0 selection bounds 634, 0x180103270 scene bounds 339,
0x180232680 SetManipulationMode 135, 0x180232830 SetSpace 89, 0x1802327b0 ToggleSpace 116, 0x180232710 /
0x180232760 gizmo size, 0x180239a80 169, 0x180239b30 116, 0x1802379d0 physics mode 116.
Tool_Selection: 0x180253070 1465, 0x180253940 753, 0x180253ef0 37, 0x180253f20 41, 0x180253f50 5, 0x180253f60 125,
0x180253fe0 64, 0x180254020 810, 0x1802543f0 12, 0x180254350 145, 0x180254400 2460 (static cursors), 0x180254da0 121,
0x180254e20 227, 0x180254f80 92, 0x180254fe0 41, 0x180255010 366, 0x180255180 219, 0x1802554d0 305 (Ghidra 709),
0x1802557a0 189, 0x180255860 397, 0x1802559f0 86, 0x180255a50 347, 0x180255bb0 247, 0x180255cb0 111, 0x180255e10
338, 0x180255f70 481 (1074), 0x180253c40 dtor.
Selection set: 0x1805e1440 41, 0x1805e9cc0 14, 0x1805e9ce0 105 (1730), 0x1805e9580 527, 0x1805ea3b0 33, 0x1805ea3f0
675 (by names), 0x1805e88c0 / 0x1805e88d0 visitors, 0x1805e8390 find, 0x1805e6a80 add, 0x1805e9790 remove,
0x1805e2a30 undo begin 176, 0x1805e3ae0 end 64, 0x1801f0100 compiled-preview select 2545.
Trace: 0x180b4ae10 382, 0x180b46a00 296, 0x180b547d0 1497, 0x180b54db0 86/911, 0x180b516c0, 0x180b5c470 672/1281,
0x180b3d8b0 385, 0x180b22940 358/2338, 0x180b356b0 71/1494, 0x180b456d0 61, 0x180b424c0 259, 0x180b4c810 130/1146,
0x180b4c6e0 300, 0x180b1ab60 425/905, 0x180b0c250 77, 0x180b170b0 61, 0x180b10630 3652.
Helpers (lasso / record / targets): 0x1800514c0, 0x1800514d0 67, 0x180054910 76, 0x1800588d0 574, 0x18008a740 690,
0x180050090 49, 0x180051450 1, 0x180054960 125, 0x180054780 178/400, 0x1800549e0 118/535, 0x1800502a0 96,
0x180089470 273, 0x180089be0 323; other classes' slots §3.4 / §4.4.
Manipulators: §4.1 table; CLasso: 0x180b20440 324, 0x180b21f10 154, 0x180b1e970, 0x180b1e930 57, 0x180b1ef80 9,
0x180b1ef50 39, 0x180b1efd0 48, 0x180b217d0 429, 0x180b1f4d0 322.
Picker, VertexAttachment: §5 / §6 tables (sizes there). Mesh op: §7. Camera: §8.
Group totals (cg.py chunk sizes over the address ranges): selection tool 39 functions 12,937 B; picker 57 / 20,180 B;
vertex attachment 138 / 51,415 B; tool manipulators 133 / 31,976 B; gizmo helpers 192 / 59,447 B (129 hammer twins);
gizmo helper base 93 / 17,196 B (65 twins); CLasso 33 / 13,955 B (16 twins); ModelDoc helpers (all draws, the
pick parts are a fraction) 1,089 / 332,892 B.

## 12. Corrections to existing notes (from the decompile)
- `node-widgets/mesh-op-buttons.ts` header: SelectByLasso's button sends only position + angles
  (0x1806f2300), **not** lasso_world_to_proj.
- `props/pick-lists.ts` (extra-names list +0x4a8): the writer is Picker Init 0x18024e8a0
  ("!fixed" for type 7, "default" for 17 and 29).
- docs/re/SAVED_CAMERAS.md Z toggle: turning fly on needs DAT_181aad088 vf 0x198 **true** (or no framework).
- features/viewport fly port clamps pitch ±89°; the decompile (0x180b1b910) clamps ±90° (ModelDoc keeps ±90).
- Session +0xca8 is CModelDocEditorPhysicsSim, +0xcb0 the physics simulation mode; manipulation mode 4 = physics
  drag (not a mesh-op mode).
- notes on the trace: ModelDoc helpers are not tool-scene nodes, but they **are** traced, through their pick-id
  geometry in the render-tree pass (§3.1).
- `components/ModelDocHelpers.tsx`, the attachment's mode-0x1f prisms: they are its pick geometry (§3.3).

## 13. Open items (by package)
This list is of the first map. §14 and I_CLOSED_G30_MODELDOC.md close it; what is left is in §14.23.
- P1: Tool_Selection +0xc8 writer; vf 0x70's caller; the helper vf 0x48 bodies of Capsule / ClothChain /
  ClothElement / ClothNode / Cylinder / Line / LocatorAxis / Sphere, ClothChain vf 0x50; FUN_1805e9ce0's
  notification tail; FinishManipulation's three update calls (FUN_18020c970 / FUN_1805eee20 / FUN_18020e380).
- P2: raw +0x48 for manipulators (P3); which CToolScene* nodes the preview scene holds; the per-class pick parts of the
  29 draws beyond the shapes and attachments drawn today; the four unnamed helper classes in §3.3. (+0x100 and the
  model-triangle key: closed, §14.)
- P3: per-class target slots other than Attachment (§4.4; read since, §14.1–§14.12); Settings Toolbar ids 6–8 / 11 targets; which of
  BoxSelect / MoveManipulator the bind manager ends first (closed, §14.2). (Gizmo slots, the drag's undo label, the session
  ctor values and Shrink / EnlargeGizmo: closed, §14.1.)
- P4: §5 / §6 open lists (tool+0xac / +0xb4, LAB_1800f62c0, FUN_1801f0100, FUN_180251ba0, VA leaf maths).
- P5: §7 / §8 open lists (evaluate trigger, Lasso apply rest, ResetMoveSpeed body, preview +0x470 list).

## 14. Port status (branch claude/md-preview-tools-70a5e8, 2026-12-18)

Ported (each address named in a comment next to its code):
- **P2 scene trace** (`preview-tools/scene-trace.ts`, `vertex-list-trace.ts`, `ray-triangle.ts`, `helper-pick.ts`,
  `model-trace.ts`): 0x180b4ae10 pixel → ray (perspective: camera position, normalized direction; ortho: the near-plane
  point, forward), 0x180b547d0 with the render-tree pass 0x180b54db0 (segment origin → origin + dir·16384,
  g_flConfigMaxCoord), 0x180b516c0 (t = 16384·fraction, key +0x48), sort 0x180b547a0 (signed int key, then t),
  truncation; CVertexListSceneObject 0x180b22940 + IntersectRayWithTriangle 0x1805413c0 (Ray_t start / delta / extents /
  isRay; every crossed triangle is a hit; normal = n(b − a) × n(c − b); helper key 0). The cull bit (ctx +0x14 bit 0x20)
  has no setter on the ModelDoc path, so pick geometry is hit from both sides. Model triangles: 0x180b456d0 →
  0x180b356b0, quality from ctx +0x14 (mask 0x10000 → 2) → kernel 0x180ac26b0 (via 0x180acf2a0 / 0x180acf8c0, field
  +0x420), Source CacheOptimizedTriangle (0x180ac9490 add, 0x180ac9c70 ChangeIntoIntersectionFormat): |n·d| > 1e-10,
  n·d < 0 unless flag bit 2, 0 < t < best, barycentrics ≥ 0 summing ≤ 1 — the kernel Hammer's mesh projection already
  ports (`features/mesh-projection/projection-trace.ts` MeshTris, reused). Material flags 0x180b3eaf0 (MurmurHash2 of
  the lowercase name, seed 0x31415926): 0x4adb6806 translucent → bit 1, 0x9aaf2527 renderbackfaces → bit 2,
  0x3b7a60ad mapbuilder.sky → 0x1000, 0x906b8955 mapbuilder.nodraw → 0x20, 0xaacfcf0b mapbuilder.blocklight → 0x40,
  0xed93bc73 tools.toolsmaterial → 0x100, tools.reference_notrace → 0x200. The pan trace and F use it (mask 0x10000).
- **P1 host + Tool_Selection** (`preview-tools/selection-tool.ts`, `selection-apply.ts`, `helper-lasso.ts`,
  `hover-store.ts`, `tool-settings.ts`, `hooks/use-preview-tools.ts`, `components/PreviewToolLayer.tsx`,
  `lib/lasso/lasso-raster.ts`): the per-frame hover (trace mask 0 → vf 0x78 0x180254020 → vf 0x80 → +0xce8 → helper
  state 0x20, `md-helper-state.ts`), Select 0x1802554d0 (the sole selection again is no step; nothing hovered → Deselect
  All), DeselectAll (Esc) 0x1802557a0, BoxSelect (LMouse) / LassoSelect (MMouse) 0x180255bb0 / cb0 / e10, LassoApply
  0x180255f70 (intersect flag session +0xd84; flags +0xbb0 ? 0x7c : 1; per node, one selectable helper outside drops
  the node when fully inside is asked; "Lasso select" undo), FUN_1805e9ce0 modes 1–5, draw 0x180254350 (colours
  0xff00ffff / 0xff40ff40 / 0xffff4040; CLasso::Draw 0x180b1f4d0 box mode 2 → render mode 9, free-hand mode 3 width
  2.0), CLasso's End raster and tests (span 0x180b21300, TestPoint 0x180b1efd0, TestPolygon 0x180b209d0 with clip
  0x180b1f2f0 / walker 0x180b1fa20 / edges 0x180b1f8c0 / pixel 0x180b1f620, TestOBB 0x180b217d0, sphere faces 0x180b0cdb0
  12×12, capsule faces 0x180b0cfc0 at 0x18). Helper tests: sphere, capsule, cylinder (OBB), box (OBB), attachment
  (TestPoint of its origin).
  - The "capturing" argument of the hover (bind manager +0x140, capture begin 0x180a4e3d0 from command flag bit 2) is
    a hidden-cursor capture: the camera drags. BoxSelect's capture does not hide the cursor.
  - Select vs BoxSelect on one LMouse release: the bind manager (CQInputBindManager, ported for Hammer in
    `lib/keybind/bind-manager.ts` / `drag-drop.ts`) drops the held click command (Select, no phase-2 callback) once
    the drag command (BoxSelect) moves 5 px; so Select ends only after a click.
  - Session +0xd84 has no writer but the toggle 0x180239a80; its first value is the settings' lassoSelectIntersecting
    (+0x24, default 1). +0xbac (select sub-objects) is zeroed at 0x180222fb2.
- **Camera** (`preview/md-camera-focus.ts`): FocusCameraOnCursor F 0x180102810 (first hit of the mask 0x10000 trace at
  the cursor, (0,0,0) on a miss; SetPosition + LookAt 0x180b97e40; 0x180b98100: perspective only, +0xd50 = +0xd54 =
  min(|pos − point|, 1e5), ortho scale 1) and CameraLookAtSelection Ctrl+Alt+A 0x180b95fa0 (§8.4.1).

Corrections: 0x180b4ae10's ndc is 2x / w − 1 (not w + 1); the cull bit 0x20 is never set on this path.

Perf (vector.vmdl, 233 nodes, 16 helpers shown with Show All, headless Edge, dev build, own vite :5193, 25 runs,
cs2.exe running; thumbsrv stopped, so the compiled model did not load: model triangles not traced). Event → second
painted frame, p50 / p95 ms; the empty two-frame floor is 32.6 / 32.7:

| op | p50 | p95 |
| --- | --- | --- |
| hover (pointer move, trace + state 0x20 recolour) | 34.0 | 35.1 |
| select click on a helper | 32.3 | 35.7 |
| box select of the whole view (16 helpers, apply + commit) | 32.7 | 40.8 |
| box drag tick | 32.5 | 32.6 |
| orbit tick (hover re-run on the camera change) | 32.4 | 32.7 |
| JS: hover trace (16 helpers) | 0.0 | 0.1 |
| JS: box apply (raster + 16 tests, fully / partial alternating) | 2.5 | 4.3 |
| JS: free-hand lasso apply (65 points) | 2.8 | 4.6 |

Box apply was 11.0 / 18.1 ms before two browser-only caches with identical results: a row's sorted crossings in
`LassoRaster` (span depended on the row only and re-sorted every lasso edge per call) and the capsule / sphere faces
per resolved helper, plus a clip fast path for polygons inside all six planes. Left to measure once thumbsrv is back:
the pan / F trace through the compiled model's triangles on a large model.

### 14.1 P3 core and the camera keys (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)

Ported (`preview-tools/manipulator-set.ts`, `manipulator-gizmo.ts`, `gizmo-helper.ts`, `gizmo-shapes.ts`,
`manip-math.ts`, `attachment-target.ts`, `manip-session.ts`, `manipulator-draw.ts`, `view-project.ts`; wired in
`selection-tool.ts`, `hooks/use-preview-tools.ts`, `components/PreviewToolLayer.tsx`, `modeldoc-actions.ts`):
- **Manipulator set** (tool +0xd0, §4.1): add / clear / mode / space / hovered 0x180b0b700 / active 0x180b0b750 / per
  frame 0x180b0b5e0, drag begin 0x180b07da0 / move 0x180b07e30 (target begin on the first move) / end 0x180b07de0.
  RebuildManipulators 0x180254e20 on a selection change: one gizmo per selected Attachment helper.
- **Tool_Selection with manipulators**: hover 0x180254020 (the first manipulator hit becomes hovered; while state is 1
  the hovered helper is null), Select (a hovered manipulator → active, return; nothing hovered → Deselect All only when
  no manipulator is active, else drop the active one), DeselectAll (Esc: no active and mode 0 → Deselect All; else drop
  the active one and, mode ≠ 0, +0xba8 = 0 directly, physics off, ManipulationModeChanged {0}), MoveManipulator 0x180255860
  / 0x1802559f0 / 0x180255a50 (state +0x150: 1 gizmo drag; +0xba4 = 2 for a gizmo without +0xeb4, else 1; Ctrl modifier
  0x180b07f80; end: any state ≠ 0 → 0 and FinishManipulation, state 3 included).
- **CToolManipulatorGizmo** vtable 0x1812554a8: ctor 0x180b04130 (+0x1124 gizmo on, +0x1178 / +0x1179 = 0), setup
  0x180b05930, cursor vf 0x48 (dragging 0x13, hovered 0x12), begin 0x180b04d00 (pos 0 / angles 0 / scale 1, source get,
  +0x1148 target frame 0x180b07c30, offset = cursor − view vf 0x38 of the source position; modes 1–3 with the gizmo: CGizmo
  vf 0xe8 pick → 0xb0 set → 0x98 begin), drag 0x180b04fc0 (CGizmo vf 0xa0 → apply 0x180b04990; else the point drag on the
  plane through the start position facing the camera, 0x180b1b5d0 / 0x180b1a980 / FUN_180540780), end 0x180b04f00.
  The scene-trace key of a manipulator is 0 (vf 0x20 = 0x180032100 `return 0`, read at 0x1812554a8 + 0x20); its pick takes
  the smallest fraction over its own pick triangles (listener vf 0x18 0x180b04660).
- **CGizmo** (hammer's, no snapper in ModelDoc): translate (axis strips, plane quads 0.5–0.75 L, centre quad ±4 px; the
  centre takes the mask 0x8888 trace hit in perspective, else the plane through the origin) and rotate (rings and
  trackball; edge-on 0.5°/px). Frame = local ? target frame : identity.
- **Attachment target / source** (§4.4): GetManipulators 0x180054960 (gizmo id 0, flags 6), get 0x180054c00 (pos 0,
  angles = QuaternionAngles of helper +0x160), set 0x180054c50 (AngleMatrix + scale + start frame; influences
  FUN_1805d0710 (node + AttachmentInfluence children, insertion sort on weight +0xd8 descending, ≤ 3, weight sum 0 → the
  node); per influence index +0x104 (writer 0x180055460: no parent_bone −2, unknown −1, else the bone): −2 world, bone →
  inverse bone · world, −1 identity; values with |v| ≤ max(1, |v|)·1.8e-5 → 0; relative_origin / relative_angles written
  through FUN_1805d4040 / FUN_1805d4000). Undo: the first write of a drag is "Transform", the rest join it.
- **Session commands** (§4.2): SetManipulationMode_* 0x180232680 (store on change; mode ≠ 4 with physics on → physics
  off, restart; fire), SetManipulationSpace_* 0x180232830 (change only), ToggleManipulationSpace 0x1802327b0 (always
  fires), Shrink / EnlargeGizmo 0x180232710 / 0x180232760 → 0x1804b36e0 / 0x1804b1e00 + view redraw 0x180b393d0. The
  session ctor 0x180222d60 zeroes +0xba4..+0xbb3: mode 0, space 0.
- **Fly keys and Z** (`preview/md-camera-fly.ts`, `hooks/use-preview-input.ts`, §8.3): Think 0x180b975c0 (ortho skips;
  first call stamps; dt clamp 0.3) → PollMove 0x180b97860 (pitch / yaw ±180°/s; per-axis integrate of the hammer twin;
  max 1000 / 750 / 750 × mult, accel = max; forward eats +0xd50; Lock Height keeps z; +0x28 = any input). W / A / S / D
  begin their polled commands unless a longer chord of the focus chain matches (Shift+A, Ctrl+S, Ctrl+D …). Z
  MouseControlCamera3D_Toggle 0x180b963f0 (3D only) begins MouseControlCamera3D with no button at the last cursor and
  ends it on the second Z. The wheel / MMouse step the move speed while the last Think moved (GetBindFlags bit 4).

Corrections: MoveManipulator acts on the **hovered** manipulator (FUN_1800be690 returns set +0x10), not the active one;
ModelDoc's CGizmo has no snapper; SetManipulationSpace fires only on a change; §8.3.2's old "apply only while a camera
drag runs" is wrong: the MoveCamera* commands have no required flags (§8.5), so they run whenever their key is held in
the view (the bind manager's held commands); §4.1's bodies are read.

The order BoxSelect / MoveManipulator end in on the release: closed in §14.2 (only one of them ever begins).
Browser-only: Think runs only
while a move key is held or the last Think moved (frames are on demand), and its timestamp is reset at the key press.

Perf (vector.vmdl + one parentless attachment, headless Edge, own vite :5194, 25 runs; event → second painted frame,
p50 / p95 ms; the floor is 32.6 / 32.7): SetManipulationMode 32.6 / 32.8, Tab 32.6 / 32.8, gizmo hover 32.5 / 33.0,
translate drag tick 30.6 / 32.8, rotate drag tick 31.9 / 32.8, drag end 32.3, orbit tick with the gizmo 32.3 / 32.7,
W press 33.0 / 33.5, W held frame 31.4 / 32.3, Z toggle 32.1 / 32.6, fly mouse tick 32.6 / 32.9. thumbsrv was stopped:
bone-parented attachments have no bone frame without the compiled model, so only a parentless one was dragged; a drag
of a bone-parented attachment on the compiled model is left to measure.

Not ported yet: superseded by §14.2.

### 14.2 Bind dispatch, HUD, box / round helpers, point markers (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)

- **Bind dispatch** (`preview-tools/selection-binds.ts`): modeldoc_editor's own CInputBindManager. Bindings per
  descriptor command in registration order (0x180a4ce10; Tool_Selection 0x180253070: Select, MoveManipulatorModifier,
  MoveManipulator, BoxSelect, LassoSelect); FindMatchingBindings 0x180a50c60 keeps a binding only when the command's
  required flags (cmd +0x20) are in GetBindFlags (Tool_Selection 0x180253fe0: 1 while a manipulator is hovered or the
  physics world exists); HandleInputCode 0x180a4f9a0 begins at most one drag command per press, so LMouse begins Select
  and either MoveManipulator or BoxSelect, never both. **This closes the open point of §14.1**: the release ends one drag only.
  Suppression 0x180a4d300 / FUN_180a52820, drag start at 5 px (0x180a4ab80), release order 0x180a4fba0.
- **HUD** (`preview/md-camera-hud.ts`): the Fly, Lock Height and move-speed lines (0x180b98500 twin of hammer 0x1814a75d0).
- **Box helper** (`box-target.ts`, `manipulator-face.ts`): target vtable 0x1813749a0 (GetManipulators 0x180057bf0: with
  transform_gizmo a gizmo of flags 0xe, or 10 in min / max mode, then six faces), face source 0x181374928 (get
  0x180059130, set 0x180059360), gizmo source 0x181374940 (get 0x180058b10, set 0x180058ce0), begin 0x1800585e0.
  CToolManipulatorBoxFace (vtable 0x1812557a8, ctor 0x180b05bb0): visible in mode 0, "Move point", hit 0x180b05e50,
  begin / drag / end 0x180b06170 / 0x180b06300 / 0x180b062e0, draw 0x180b067b0 → 0x180b06540 (tube + cone 0x180b0fe90,
  24 px; mode 0xb then layer 0xc mode 0x13 alpha 0x40; `components/PreviewToolSolids.tsx`).
- **Radius** (`manipulator-radius.ts`, vtable 0x1812559d8, ctor 0x180b06920: the base's disable flag is always 0, colour
  0xffffff00): circle frame 0x180b06d60 (planes 0–3), hit 0x180b06bd0, begin / drag / end 0x180b07140 / 0x180b07260 /
  0x180b07210 ("Adjust Radius"), draw 0x180b07470 (pick tube + annulus 0x180b131f0, circle 0x180b0fb10 in mode 4).
- **Sphere / Cylinder / Capsule** (`round-targets.ts`, `helper-node-target.ts`): GetManipulators 0x18009c680 /
  0x180078e70 / 0x18005b130 and every source slot (addresses in the file header). The capsule's gizmos 1 / 2 carry the
  labels "Point 0" / "Point 1" and the second marker (FUN_180b05900: size 8, colours 0xff99f7bc / 0xffeca29f).
- **Point markers** (`preview/md-handle-sprite.ts`, `components/PreviewToolMarkers.tsx`): 0x180b11480 picks
  table 0x181acbb80[b2 + 2·shape] (filled by 0x180b278f0 from 0x180b23c30's names: 1 square … 6 edged_circle, 7 diamond,
  8 edged_diamond, each then _translucent; 0x181acbb70 / 0x181acbb78 handle_generic(_translucent) for image sprites
  0x180b271c0). The gizmo's mode-0 point is shape 6 translucent with no z-test (0x180b117b0(ctx, 8, 6, colour, pos, 1, 0,
  1)); in modes 1–3 without the gizmo the proxy icon 0x180b05390 (tools/images/modeldoc_editor/gizmo_proxy_<mode>
  [_active].tga, size 16 at 0x1816f1be8, white). The pick quad FUN_180b191c0(ctx, pos, 2·size, 2·size) spans ±size
  pixels (the port had ±size/2). **Correction**: the point was a plain square; it is the handle sprite.
- **Gizmo point drag fix**: the begin offset projects frame · position (0x180b04d00) and the drag ray goes through
  the inverse start frame (0x180b1a980 with FUN_180540780).
- Perf (vector.vmdl + one parentless PhysicsShapeBox 20³: gizmo + six faces with their solids; headless Edge, own vite
  :5194, 25 runs; event → second painted frame, p50 / p95 ms, floor 32.7 / 32.8): select 32.7 / 38.0, deselect 30.4 /
  30.8, face hover 32.5 / 32.9, face drag tick 32.5 / 32.8, drag end 33.2, orbit tick with the solids 32.4 / 32.9.
- Waiting on thumbsrv (stopped for the CS2 content lock): the handle textures and alpha-test references come from the
  compiled materials (/material, /texture), so the markers draw nothing until it answers; that 0xc4a1f8f7 is the
  texture handle_generic's tools_sprite program samples (the proxy icon's binding) needs the shader dump.

### 14.3 Bone helper and the document skeleton (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- Which nodes: BONE_HELPERS (md-helper-table.ts) from the builders: 0x18063b360 (Bone, DriverBone, MeshParentTransform)
  is_bone_node 1; 0x18063c310 (DefineBone) is_bone_node 1 + bone_key parent_bone; 0x1808f5fa0 (FingerBone) bone_key
  "bone" then a capsule (capsulepos1 / capsulepos2 / radius, transform bone_key "bone"); 0x1801b6350 is
  CModelPreviewBone (bone_key bone_name), one per compiled bone (FUN_1801f1b10, ctor 0x1801b6010).
- Pose 0x180055ec0 (preview/md-bone-pose.ts): non-bone nodes → compiled bone through the scene object's transform
  (FUN_180b43000 → FUN_180b2fb80) when Source Content View is off and a compiled preview exists, else the input skeleton
  document's bone (FUN_1805e0b10: Bone's scope, case-insensitive murmur2 of the lowercased name) → FUN_18063b4a0;
  DefineBone → FUN_180228af0(parent_bone) · (origin, AngleQuaternion(angles), scale 1.0 = 0x1813fe064), always a parent;
  other bones → FUN_18063b4a0 (vf 0x2a0: nearest Bone ancestor, or DefineBone's parent_bone with the cycle test).
- The document skeleton is closed: FUN_1805ef110 gives each session bone origin +0xb8 and AngleQuaternion(+0xc4)
  (scale +0xd0 = 1.0), FUN_180924470 copies them into the skeleton document (origin, QuaternionAngles); outliner-skeleton.ts.
  The transform block's bone (useBoneLookup) takes the skeleton document in Source Content View.
- Draw 0x1800562a0 (preview/md-bone-draw.ts, components/ModelDocBones.tsx): colours, switches, cloth / filter tests,
  markers, end spheres, axes, lines and labels as the header of md-bone-draw.ts lists; label colour = the text colour
  (bytes recombined at 0x180056ad2..0x180056b0a / 0x180056bc2..0x180056bfd); "(%.2f, %.2f, %.2f)" at 0x181374808; the
  label step 15.0 (0x1813fe138) is also the pick marker's size; hover marker 5.0 (0x1813fe114).
- Labels (and the attachments' label, closed): 0x180b16e80's descriptor is materialsystem2's CTextLayout one
  (0x18005fca0 initialises it the same way); mode +8 = 0 skips the alignment block of 0x1800603d0, and 0x180060830 starts
  the line at the point (justification +0x28 = 0) with −lineHeight·scale / 2 vertically: left edge at the point, line box
  centred on it.
- Pick (helper-pick.ts): the mode-0x1f marker's quad ±15 px; the compiled preview's bones have none (not document nodes).
  Lasso: Bone's vf 0x40 is the base 0x18004ff40 (0). Selection bounds: the same slot → no bounds.
- Target (preview-tools/bone-target.ts): GetManipulators 0x180056f00 (is_bone_node → gizmo 0, flags 6), frame
  0x1800570c0, begin 0x180056f90, source 0x1800572a0 / 0x180057340.
- Not here: the compiled preview's document has no selection or hover in the browser (its bones always state 0).

### 14.4 The helpers' transform block (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- `preview/md-transform-block.ts`: init FUN_180050300 (bone_key, attachment_key, is_cloth_collider, transform_chain,
  origin_key, angles_key, true_worldspace, translation_only_key, affect_child_origin_angles, to_camera_key); the parent
  FUN_180050590 (object transform, bone, transform_chain walk, attachment, true_worldspace, translation_only); the world
  FUN_180050b00 = parent · AngleMatrix(angles, origin). Closes §14.3's open point.
- `preview/md-session-transform.ts`: the attachment lookup FUN_180228e60 (document attachment by name, case-insensitive,
  first IsA Attachment; the compiled one FUN_1801e94a0 unless session +0xf84 bit 0, set by an enabled DisableMorph /
  RenameBone / Translate / ScaleAndMirror modifier in the compile FUN_180232d40); `preview/md-attachment-blend.ts` the
  influence blend FUN_18091ed90 with the quaternion log average FUN_18052cff0 (positions and scale summed by weight).
- The −2 influence index (closed 2026-12-19): the model's attachment entries (+0x2d0 / +0x2d8, 0x30 bytes: +8 the
  CAttachment, +0x10 index[3], +0x1c weights[3]; FUN_18091fb60 → the blend FUN_18091ed90, whose −2 branch takes the
  object transform param_7) carry −2 for an influence whose CAttachment +0x80 m_bInfluenceRootTransform[i] is set
  (schema FUN_180979c20: +8 names, +0x20 rotations, +0x50 offsets, +0x80 root flags, +0x83 count, +0x84
  ignore-rotation), the only per-influence flag naming the root transform. [D 2026-12-23] The table's filler is
  meshsystem.dll 20261124 0x18001b620 (per mesh, from 0x18001bcf0): first attachment of a lower-case name wins; −2 for the flag,
  else the bone by name or −1; a −1 weighs 0 and the weights are divided by their sum when it is above 0. The vmdl_c data: md-compiled-parts.ts reads it, and md-session-transform.ts
  maps it to −2. A name that is not a compiled bone takes −1.
- Not here: is_cloth_collider changes the parent only with the cloth simulation [O: depends on Rubikon dynamics + FE
  softbody, §7.2].

### 14.5 LocatorAxis (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- Which nodes: `preview/md-locator-table.ts`, each class's builder (vtable slot 30) read for its "locator_axis" blocks:
  Foot, StickerMarkupPolygonNode, TextureGenerator_PointOcclusionMap, ClothShapeBox, PhysicsBodyMarkup, VSNAPParticle,
  AnimConstraint{AttachmentInput, BoneInput, Slave}, AnimBoneOffset, AnimAnchorBonePosition, AnimForceBonePosition(Range),
  BreakPieceExternal (three, one per placement mode), ClothNode, ClothEffectWind, KeychainMarkupLocator (four corners,
  to_camera_key, draw_axis 0), ConfigElement_AttachedModel, RenderPrimitive(Box / Sphere), FingerChain, the parametric
  mesh ops (base 0x1806c3a40 and its 14 derived builders: affect_child_origin_angles, disable_update_during_drag) and the
  seven PhysicsJoint_* (base 0x18071b8b0).
- Init 0x1800892e0: enabled_key +0x130, draw_parent +0x138, disable_update_during_drag +0x13c, draw_axis +0x158 (1),
  axis_size +0x15c (2.0). World transform vf 0xc0 0x1800513c0 → FUN_180050b00.
- Draw 0x180089900 (`preview/md-locator-draw.ts`, `components/ModelDocLocators.tsx`): state 0 or enabled_key false →
  nothing; intensity / alpha / width 0xe0 / 0x30 / 1, selected 0xff / 0x30 / 2, hovered 0xff / 0x80 / 2; axes
  FUN_180089590 in mode 7 at the alpha then mode 3 at 0xff; draw_parent and selected: FUN_1800896f0 line to the parent
  origin (inverse of AngleMatrix(angles, origin)) in mode 7 0x40ffffff and mode 6 0x80ffffff, marker 0x180b117b0(5,
  circle, 0x60ffffff, no z-test, translucent).
- Pick (`helper-pick.ts`): the mode-0x1f prisms 0x180b10630 to (2,0,0) / (0,2,0) / (0,0,2), radius 0.5, 3 sides
  (length 2 whatever axis_size). Lasso (`helper-lasso.ts`): vf 0x40 0x180089050 = enabled; vf 0x48 0x180089d30 the
  three segments through CLasso::TestSegment 0x180b20db0 (`lib/lasso/lasso-segment.ts`, plane clips 0x180b1d920 /
  0x180b1d2c0 / 0x180b1d450 / 0x180b1d780 / 0x180b1d5f0): fully → all (0x180b1ef90), else any (0x180b1efb0). The
  segment test returns 1 for a row whose bit 1 is clear in the non-fully mode (0x180b21156), ported as is. Selection
  bounds vf 0x28 0x180089b90: the origin.
- Target (`preview-tools/locator-target.ts`): GetManipulators 0x180089470 (enabled → gizmo 0, flags (origin ? 2) |
  (angles ? 4), disable_update_during_drag), frame 0x180051450, begin 0x180089be0, source get 0x180089f10, set
  0x180089fc0 through FUN_180051180 (to_camera = the view camera's position − origin when the attribute exists) and
  FUN_180050d70 (affect_child_origin_angles: delta · each descendant with both attributes).
- Waits on thumbsrv: the compiled preview's own locators (builders 0x18018c810, 0x180192dd0, 0x1801ba1e0,
  0x1801bac80, 0x1801baf30, 0x1801bb100, 0x1801bb360: mass centres, cloth, joints of the compiled model) need physics and
  cloth in the compiled parts export.

### 14.6 Physics joints (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)

- Table (`preview/md-joint-table.ts`): the seven CModelDocPhysicsJoint_* builders (Conical 0x18075b140, Revolute
  0x1807fe450, Spherical 0x1807ff3b0, Weld 0x1807ffc30, Null 0x1808eb1a0, Prismatic 0x1808ebd50, Wheel 0x1808ed3a0) run
  the base locator (0x18071b8b0, §14.5) then FUN_18071a190: the "transform" block {bone_key parent_body, origin_key
  anchor_origin, angles_key anchor_angles} and the helper's own keys (init 0x1800977b0 / 0x1800986a0 / 0x1800981f0 /
  0x180065f50). vf 0xc8: Conical 0x180097490 = AngleMatrix(swing_offset_angle), the others 0x180097460 the identity.
- vf 0x80 0x180095410: +0x130 = inverse(world · vf 0xc8) · FUN_180097120 (the child body frame: Y · C⁻¹ · P · A, bodies
  through FUN_180228d40 = the compiled preview's CModelPreviewBone +0xa0 (FUN_18091c690 model-space bind) or the
  skeleton document's bone; `TransformCtx.body`, md-session-transform.ts).
- Draws (`preview/md-joint-draw.ts`, primitives `preview/md-joint-prims.ts`, renderer `components/ModelDocJoints.tsx`),
  only while selected: Spherical 0x180096890, Weld 0x180096d70, Conical 0x180097a20 → 0x180095a80, Revolute 0x1800987f0
  → 0x180095550, Prismatic 0x180098340 → 0x180095ff0; Null / Wheel 0x180097fa0 nothing. The pieces: ring / disc
  0x180051bf0, ball 0x1800523f0, tube 0x180051ed0 (basis 0x18052a650), cone 0x180052180, band 0x180051860, sector
  0x180b12100; alphas 0.1 / 0.2 selected / +0.05 hovered, 0x32 lines and 10 solids in the translucent passes. The
  hovered flag (+0x30) is the Selection tool's hovered helper: a hit now names the helper by its index among its node's
  helpers (`StatedHelper.slot`, hover-store.ts `hoveredHelper`).
- Pick: what the draw puts in mode 0x13 with the pick target (helper-pick.ts `jointPick`); lasso: WithTransform's vf
  0x40 0x1800514c0 (1) and vf 0x48 0x1800514d0 (TestPoint of the world origin).
- Conical manipulator (`preview-tools/manipulator-direction.ts`, `joint-target.ts`): GetManipulators 0x1800979a0 →
  "Set Direction" 0x180b08bf0 (vtable 0x181255f98, the CGizmo at +0x110), source get 0x180097cf0 / set 0x180097db0
  (swing_offset_angle). Setup 0x180b09b20 (rotate gizmo at the frame's origin, mode 0 and active), begin 0x180b094a0,
  drag 0x180b09640 → record 0x180b09220 (Δ · q, unlike 0x180b04990's q · Δ), end 0x180b095b0, draw 0x180b09730 (sort
  layer 0xb, mode 0xb tube + cone along AngleMatrix(angles)·(0, 0, 1), 50 px; under the pick id when not active).
- Unreachable from documents: HandPose (factory 0x18007bd20 is the only reference to "hand_pose" 0x1813776b0) and
  NPCPhysicsHull (factory the only reference to "npcphysicshull" 0x1813793e8): no catalog class and no builder names
  either, so no document node makes them.
- Waits on thumbsrv: the compiled preview's joints (their CModelPreviewBone bodies come from the compiled parts export,
  which carries no physics yet).

### 14.7 IK chain helpers (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)

- Builders: CModelDocIKChain 0x18060e100 "ikchain"; CModelDocIKChainJoint 0x180612780 "ikchainjoint" then "ikchain"
  (whose chain node is the nearest IKChain ancestor, FUN_1805f47f0). Both draw-only (vf 0x40 0, no manipulators), on
  the compiled preview's posed bones (`preview/md-ik-draw.ts`, `TransformCtx.compiledPose`): IKChain vf 0x88
  0x18007d670 (chain = the IKChainJoint descendants in preorder without disabled subtrees, FUN_18007e8e0(…, 2, 6); green
  lines / 0.25 spheres / names from the end bone up to the start, the end cyan), IKChainJoint 0x18007ecc0 (r 0.35 purple
  sphere); state exactly 2 (FUN_1800a2d80); mode 7 under the pick id; bounds vf 0x28 0x18007e080 / 0x18007f0e0.
- Line width: closed 2026-12-19. Each helper owns its render registration (+0x48, FUN_180b19b60 in the ctor
  FUN_18007d5b0), and the scene's draw of a registration (FUN_180b39df0) builds a fresh context for it (FUN_180b0be70:
  +0xc0 = 0). The IK draws never call SetLineWidth 0x180b19a70, so their lines are always width 0, as ported.
- Waits on thumbsrv: everything visible (no compiled preview → nothing drawn).

### 14.8 IK hinge constraint (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)

- Node (ctor FUN_180681490): +0xb8 constrained_joint, +0xc0 hinge_axis enum (vf 0x38 0x180922350: Left (0,1,0), Right
  (−0,−1,−0), Up (0,0,1) default, Down (−0,−0,−1)), +0xcc / +0xd0 the limits in radians (∓π/2), set through
  FUN_180682b50 / FUN_180682b10 → FUN_180682b70 (wrap into (−180, 180], max ≥ min).
- Frame FUN_18007fc80 (`preview/md-ik-hinge.ts` `hingeFrame`): needs an IKChainJoint ancestor, state bit 2, the joint's
  IKChain (chain joints FUN_18007e8e0 flags 0: disabled ones count), the last joint's and the constrained bone; origin
  P7 = the constrained bone's parent, axis = rotate(W7.q, local axis), ref = rotate(W8.q, normalize((W8⁻¹·W7).p))
  (FUN_180526f40 / FUN_180526cd0), length |P9 − P7|, b = normalize(axis × ref). With a context: mode 0xc/10 the axis
  line (yellow, red plus "Axis and bones aren't orthogonal" when |A·(P7−P8)| > 0.1·max(1,|·|) **or |A·(P9−P7)| ≤
  0.1·max(1,|·|)**, as the disassembly at 0x180080250 / 0x180080270 branches), then in the base mode 0x1b
  (CToolSceneView vf 0x10 0x180b4c660) the ref line ×100 (blue), P7→P9 (purple), P7→clamp (yellow); clamp
  FUN_1809223c0 with FUN_1809658a0; bit 4 when normalize(P9) and normalize(clamp) differ by > 0.001.
- Draw 0x180080950: band 0x180051860 (white / yellow bit 2 / red bit 4, n 0x40) under the pick id, labels "%.2f".
  Bounds 0x180081290: grandparent, parent, bone positions (origin when missing). Lasso vf 0x40 0.
- Manipulators 0x18007fa50: two "Adjust DegreesMinMax" (vtable 0x181255d50, ctor 0x180b080a0, drag 0x180b08350, draw
  0x180b087c0, cache 0x180b081a0), source 0x180080f90 / 0x1800810f0, target frame identity (0x18004ff10):
  `preview-tools/manipulator-hinge-angle.ts`, `hinge-target.ts`.
- The pose (closed 2026-12-19, preview/md-neutral-pose.ts): FUN_18007fb20 (callers: the hinge FUN_18007fc80 /
  FUN_180081430 / 790 / b00 and the plane FUN_180083170 / 4e0 / 840) takes the activity id of "ACT_NEUTRAL_REF_POSE" from
  DAT_181aace98 = AnimationSystem_001 (connect table 0x1812535a0 / a8) vf 0xe0 (animationsystem.dll 0x180067910: the
  activity tree compared with V_stricmp_fast, 0x180088440), the model's activity → sequence list (FUN_180920a40 /
  FUN_180920ae0, murmur2), and when the list is non-empty its first sequence; FUN_180264770 samples it at cycle 0 (0.0 /
  (count − 1)) under the movement over cycle 0 → 0 (none); no sequence → the bind pose FUN_18091ca20. The compiled
  store fetches /modelanim with /model and /modelparts and that sequence's frames before publishing
  (md-compiled-store.ts); TransformCtx.neutralPose feeds the hinge and plane helpers and targets.
  [D 2026-12-23] The table is built here, 0x180920a40 → 0x180920bf0: the sequences in index order, each in the list of
  its activity 0 only (vf 0xf0(0); vf 0xe8(0) the weight). A sequence backed by an animation answers the CAnimDesc's
  m_activityArray (animationsystem 0x180082930 / 950 / 9b0 / 9f0), any other S1 sequence its own (0x18007eed0 …), a
  CBindPoseSequence none; the ids come from the names (0x180921930). /modelanim serves them by those rules
  (thumbsrv ModelSequences.cs `Activities`).
- Line width 0 (a fresh context per helper, §14.7). Where Hammer returns 0 with unset outputs (no IKChain over the
  joint, empty chain) the port draws nothing.
- Waits on thumbsrv: all of it (compiled pose).

### 14.9 IK plane constraint (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)

CModelDocIKJointConstraint_Plane (ctor FUN_1806834b0) keeps a plane besides its attributes: +0xc8 normal (ctor
(0, 0, 1)), +0xd4 distance (0), saved as the class key "plane" (save FUN_180684040, load FUN_180683f00: read after the
attributes, normal normalised in place by FUN_180052f60, (0, 0, 1) when zero). The attribute setters registered by
FUN_180683650 move it: angles FUN_180684110 → normal = AngleVectors forward (FUN_18052a330), distance kept; position
FUN_180684170 → distance = normal · position. The port keeps the plane in the node's `plane` field
(preview/md-ik-plane-math.ts `nodePlane`) and runs the two setters from `setField` (node-setters.ts), so every write
(property editor, paste, gizmo) updates it as Hammer's setters do; a load reads the saved key.

Helper (vtables helpers_vt.txt 0x181377ea8 …), preview/md-ik-plane.ts:
- bones: FUN_180083840 the constrained bone (vf 0x290 name, case-insensitive compiled lookup), FUN_1800834e0 its
  parent, FUN_180083170 the grandparent; identity when missing.
- frame F (target vf 0x10 0x180083ca0, FUN_180923530): parent position, grandparent rotation, scale 1; the plane's
  world W = F · {position, AngleQuaternion(angles)} (FUN_180083040); the world plane FUN_180526b90(F, plane).
- draw vf 0x88 0x180082150 (hovered or state bit 2; no pick entry): mode 0x14 grandparent → parent (green);
  mode 10 the arrow from W's origin along the world normal, a third of the grandparent → parent distance, its two head
  lines rotated ±45° (quaternion of half-angle π/8, 0x1813fe03c) about normalize(e × normalize(c × e)) with e = origin
  − tip and c = camera (FUN_180b1b410, desc +0x50) − tip, a quarter of the shaft long; mode 0x14 the parent → bone
  segment against the plane (FUN_1809230b0 with the ray-sphere FUN_180ee2a00: a bone behind the plane lands on it at
  the parent distance): no crossing → parent → bone (green); a crossing → parent → the plane hit along it (green),
  that → the crossing (red 0x181377bfc), yellow (0x181377398) parent → crossing and a sphere r 2.0 (0x1813fe0b8),
  20 × 20; then under W's matrix (FUN_180052e90) the double-sided solid box (0, ±1.5d, ±1.5d) (0x180b14940) in
  0x0affffff, 0x0a0000ff on a crossing.
- bounds vf 0x28 0x180082e20: the grandparent, parent, bone and W's origin.
- GetManipulators 0x180054960 (the attachment gizmo, flags 6) on preview-tools/plane-target.ts: source get
  0x180083e80 (position; QuaternionAngles(AngleQuaternion(angles)); zeros without a node), set 0x180083f90 (angles
  setter, then position setter).
- Tests: preview/md-ik-plane.test.ts.

Closed 2026-12-19:
- The arrow's three lines (FUN_180b11840) take the context's colour +0xc4. Each helper gets a fresh context
  (FUN_180b39df0 → FUN_180b0be70, 0xffffffff at 0x180b0bf3c), and nothing the plane draw calls before the arrows writes
  +0xc4 (its only writers FUN_180b0ded0 / FUN_180b0e670 are reached from FUN_18025a820 / FUN_180b0e970): white.
- The sphere's colour argument points at the helper itself (`rsi` = this at 0x180082cb6), so its colour is the low
  dword of the helper's vtable address: red and green (0xa8, 0x7e) at any load address, blue and alpha from the
  ASLR load address, so Hammer's colour varies per run (a Valve bug, nothing left to recover). The port uses the
  preferred base's 0x81377ea8.
- The pose is the compiled bind pose (as §14.8).

### 14.10 WeightList and the preview context menu (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)

CModelDocHelper_WeightList (vtables 0x18137c560 / +0x18 0x18137c508 / +0xb0 0x18137c548; preview/md-weight-list.ts,
preview-tools/weight-list-target.ts, preview-tools/manipulator-weight.ts):
- bone list (helper +0xb8), filled by GetManipulators 0x1800a0da0: without Source Content View and with a compiled
  preview, the compiled skeleton (FUN_1805eeb50); else the skeleton document (FUN_1805edb30: the first Skeleton's enabled
  Bones in pre-order, each with its parent bone's index among the earlier entries, case-blind). Weights FUN_180616a60:
  own entry, else the parent entry's, else default_weight.
- draw 0x1800a0f30 when the state has a bit outside 0x4c: width 5, mode 0xb then 7, per parented entry the line bone →
  parent in ((1 − w)·255, w·255, 0, 0xff), w the parent's weight. Bounds 0x1800a1890: the entries' positions
  (FLT_MAX / −FLT_MAX with none). The prim helpers' filter now draws every helper with a non-zero state; each look gates
  itself (the hovered-only IK chain draws again).
- one weight manipulator (vtable 0x181256140, ctor 0x180b09ce0) per entry: cursor 0x13 / 6 / 0, label
  "Manipulation", mode 0 only; the drag 0x180b09f70 sets (start y − y)/64 + the start weight, clamped to [0, 1], through
  the source's set 0x1800a16c0 (FUN_180617fd0: clamped, added or replaced); the sphere 0x180b0a2a0 (world size of 12 px,
  8 × 8, mode 0xc: no z-test, PreviewToolSolids' NO_ZTEST) in yellow when hovered, else the weight colour, and the
  "%s: %.2f" / "%s: ( %.2f )" label when hovered; the screen pass vf 0xb8 0x180b0a030 while dragging: the 64 px slider
  ('screenLine' primitives, drawn by PreviewToolLayer from the new optional Manipulator.drawScreen).
- target vf 0x28 0x1800a1440 (the only helper target with one; every other helper's vf 0x28 and every helper's vf
  0xa8 are empty, surveyed over all helper vtables): "Include Bone" (undo "Include Bone (%s)", weight 1), "Exclude Bone"
  (undo "Include Bone (%s)" as Hammer labels it, weight 0), "Include Children" / "Exclude Children" (undo "Include Bone
  Children (%s)" / "Exclude Bone Children (%s)", FUN_1806180a0: the list's immediate children of the bone, clamped).

The preview context menu (hooks/preview-context-menu.ts, preview-tools/preview-menu.ts, components/PreviewContextMenu.tsx):
- ShowContextMenu (ModelDocSceneWidget, RMouse) 0x180102550: the active tool's vf 0x70 (Selection 0x180253f60: the
  hovered node +0x130 replaces the selection through FUN_1805ea3b0(set, node, 1) unless it is selected (node vf 0x90),
  no undo step: the caller opens none — this is the caller the vf 0x70 row lacked), then scene widget +0xa0 = 1.
  It shares RMouse with MouseControlCamera3D / 2D, so it runs only on a release after less than 5 px of moves
  (use-preview-input.ts); Alt / Ctrl / L + RMouse are longer chords that win.
- the session frame 0x180228410 (0x1802288cc) clears +0xa0 and calls FUN_180102200: the node menu FUN_1800df630 over
  the primary selection set's nodes with +0x30 = 3 (every ctx test there is == 0 or == 1: no Enable/Disable bone rule,
  no Add Folder, no prefab items, no bone child types); the active tool's vf 0x98 (Selection 0x180254f80: the hovered
  helper's vf 0xa8, then the hovered manipulator (set +0x10 = tool +0xe0) through FUN_180b07c20 → its target's vf
  0x28(menu, manipulator)); when the tool added items, a separator and the filler FUN_180b987a0; QMenu::exec at
  QCursor::pos when the menu has actions.
- Tests: preview/md-weight-list.test.ts, preview-tools/selection-tool.test.ts.

- The bone list's lifetime (closed 2026-12-19, preview/md-weight-holders.ts): a node's helpers are destroyed and rebuilt
  (FUN_1805ec640: each helper's vf 0, then the node's vf 0xf0) only:
  - when the node enters a document (AddNode FUN_1805dc550, unless doc +0x3b8 bit 0);
  - when the dirty flush FUN_1805df5e0 finds bit 0x20 on it. MarkDirty FUN_1805e2910 / FUN_1805f6bf0 gets 0x20 only
    from typed setters (0x24 / 0x20); the attribute path FUN_1805f2ce0 / FUN_1805f8ce0 raises 2 / 8 / 0x10, and flags
    2..0x10 only call the helpers' vf 0x18 / 0x20 (FUN_1805ec530). No WeightList setter raises 0x20;
  - when every helper of the document is rebuilt (FUN_180232ab0 → FUN_1805de160): the helper document changed
    (FUN_180233980 / FUN_1802372b0), or forced by Import FUN_1802025b0, a new document FUN_1802257e0, or the session
    teardown FUN_180223cc0.
  The port keeps one holder per (session, node id) while the node is in the document, and drops the session's holders
  when it closes (TransformCtx.weightHolder). This also fixes the old global per-id map, which could collide across
  sessions.

### 14.11 ClothChainHinge (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- Helper type "ClothChainHinge" from CModelDocClothChainHinge's builder 0x180657150 (vtable slot 30 of 0x181083048);
  vtables 0x181375340 / +0x18 0x181375498 / +0xb0 0x181375480. Port: preview/md-cloth-hinge.ts,
  preview-tools/cloth-hinge-target.ts.
- draw vf 0x88 0x1800652f0, state ≠ 0: T = the constrained bone's (constrained_bone +0xb8) parent-relative bind
  transforms of the compiled model composed from the bone up (0x180526cd0 per step, FUN_18091ff10), then the preview
  object's transform: the game-preview entity's (+0x6c8) or the root-motion transform +0x340 (identity from the ctor
  0x1801e49eb, moved only by the animation tick FUN_1801ef040, not run in the port). The Model Rotation is not in T. No
  model or no such bone → T = that object transform. v = hinge_vector (+0xc0); colour 0xffc0c080, 0xffffff00 selected;
  mode 0xb, layer 0: tube 0x180b10630(T(0), T(0.85v), |v|·0.03, 8, caps, shaded) and cone 0x180b0fe90(T(0.85v),
  T(v), |v|·0.06, 8, caps). No bounds (vf 0x28 0x18004ff40), no pick id. vf 0x18 0x180065c50 invalidates the render
  object and the ClothChain helpers (the browser redraws from the document).
- GetManipulators 0x180065800: FUN_180b04130(mem, 0, flags 2, gizmo off, +0xb0, 0); frame 0x180065950 (the bone's
  FUN_180228af0 matrix, scaled; identity without it); begin 0x180065880 (the change open, then helper +0xb8 =
  hinge_vector, unread); source get 0x180065b70 (position = hinge_vector, angles untouched) / set 0x180065be0
  (FUN_1805d4040).
- Tests: preview/md-cloth-hinge.test.ts. The compiled pose waits on thumbsrv.

### 14.12 ClothNode helpers (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- CModelDocClothNode's builder 0x180659a60: "locator_axis" over {origin, angles, cloth_node_root_bone}, then
  "ClothNodeStatics" (vtable 0x181375da0), "ClothNodeDynamics" (0x181375bd0) and "ClothNodeTrajectory" (0x181375f80)
  over the same block plus has_world_collision. Port: preview/md-cloth-node.ts, preview-tools/cloth-node-target.ts,
  wired through md-extra-helpers.ts / md-prim-look.ts / helper-manipulators.ts.
- World (vf 0xc0 0x18006ce50): the preview's cloth instance (session +0xca8 +0x68) particle's simulated transform
  (FUN_18006b930 names it "$cloth_node_<name>", or cloth_node_root_bone when origin and angles are both shorter than
  0.001, FUN_180659990; FUN_180219ba0), else the transform block's world. The browser runs no cloth simulation: the
  block's world. Transform_alignment's base lines (FUN_18006d090) and Trajectory's trails (0x18006dbc0, settings
  +0xe07, model +0x2a8 / +0x2b0) read that instance too, so they draw nothing here.
- Draws: Statics 0x18006d540, Dynamics 0x18006c2d0 and its screen pass vf 0x90 0x18006bfe0 (the header of
  md-cloth-node.ts has every step). Settings: +0xdf5 Show All Cloth Shapes (Dynamics' marker at state 0), +0xe04
  Show Particle Collision Spheres, +0xe05 Show Particle Stray Radii (session +0xd60 settings +0x95 / +0xa4 / +0xa5).
  Mode 0x1f is the pick pass (helper-pick.ts takes its triangles and the markers' ±size px pick quads). The camera-facing
  quad 0x180b13b70 takes the camera's +0x228 / +0x238 (0x180b1b780 moves along +0x238: up); its corners are symmetric
  and both faces drawn, so the sign of +0x228 does not change the drawing.
- Bounds vf 0x28 0x180051480: the world origin; lasso vf 0x48 0x18006b830: TestSphere(origin, collision_radius).
- Manipulators (cloth-node-target.ts): radius 0x180b06920(0, source h+0x128, plane 0), Dynamics with +0xe04
  (collision_radius, enabled by vf 0xc8 0x18006d210: not static and r > 0.25), Statics with +0xe05 (stray_radius,
  colour 0xff4040a8, vf 0xc8 0x18006d940: has_stray_radius, not static, r > 0.25).
- The visible markers' b1 (D_BORDER, docs/re/CUT_TOOL.md "b0 / b1") [D 2026-12-23]: tools_sprite's pixel program
  (thumbsrv --shader-src, D_BORDER 1) replaces colour × texture by g_vBorderColor within g_flBorderWidthPx of the sprite's
  rectangle, then runs the alpha test. modeldoc_editor.dll holds neither attribute token, so 1 px and (0, 0, 0, 0): on
  the textured handles that pixel ring is discarded, there is no frame (md-handle-sprite.ts withBorder). b1 is 1 at the
  bone (0x1800565d8, 0x180056673), joint, IK and cloth markers, 0 at the tool markers, attachments and locators.
- Tests: preview/md-cloth-node.test.ts, preview-tools/cloth-node-target.test.ts.

### 14.13 The scale gizmo (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- CToolManipulatorGizmo mode 3 sets the CGizmo up as type 3, always local (0x180b05930). The ModelDoc
  CScaleGizmoHelper (vtable 0x1813158e8) has the same bodies as hammer.dll's 0x1816dbaa0. Its begin is vf43
  0x180ed9590 and its drag is vf44 0x180ed9660; the scale from a point is FUN_180ed8b10 and the snap is FUN_180ed9b60.
  The end vf 0x180ed9370 sets the scale back to (1, 1, 1), and the flags (vf46 0x180ed9310) are 0x10, 0x30 for
  uniform, and | 8 local.
- The helper is made with snapper 0, so FUN_180ed9b60 returns s unchanged and FUN_180ed8b10's minimum-size clamp is
  skipped. preview-tools/gizmo-scale.ts uses features/viewport/scale-drag.ts with `drag = null`, and its shapes and
  pick are those of viewport ScaleGizmo.tsx; ModelDoc's pick takes the smallest fraction.
- The record's scale reaches the source through listener 2 vf 8 (manip-math.ts applyRecord). The box target
  (dimensions_key, flags 0xe) reads it.
- Tests: preview-tools/gizmo-scale.test.ts.

### 14.14 The Settings Toolbar (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- Fill 0x180105f00: 13 checkable actions and 6 separators (MODELDOC_WINDOW.md §4.3), each with Off / On pixmaps;
  the image names are the dll's strings. Port: settings-toolbar-model.ts (table and refresh) and
  components/SettingsToolbar.tsx, the first toolbar of the top row before the Preview Toolbar (ModelDocDocks.tsx).
- Refresh 0x180106770:
  - Every action is enabled iff the session's document (+0x120, else +0x118) exists and is not read-only
    (FUN_1805e21c0: doc +0x3ec & 1).
  - World / Local also need mode 1 or 2.
  - AbsFrames is always enabled, and its tooltip follows +0xd85.
  - AnimEvents / LimitPlayback are checked by +0xd87 / +0xd88.
  - ShowModifierWarnings / ForceUpdates are enabled with any session.
- The toggles (settings-toggles.ts) flip their field of the settings struct (session +0xd60), fire the setting's
  event, and save the tool settings for the active session (FUN_180b9f470):
  - ToggleLassoSelectIntersecting 0x180239a80: +0x24.
  - ToggleAbsoluteFrameNumbers 0x180239bb0: +0x25, read by the Timeline's range offset.
  - TogglePreviewAnimEvents 0x180239c60 → FUN_18024b7e0: +0x27 and the preview's p+0x4cc.
  - ToggleLimitPlayback 0x180239c80: +0x28 and p+0x4d1.
  - ToggleShowModifierWarnings 0x18023b670: +0x152.
  - ToggleForceUpdatesDuringManipulation 0x18023b6d0: +0x154. It has no saved key; the ctor zeroes it.
- ToggleSelectSubobjects 0x180239b30 flips session +0xbb0 (zeroed by the ctor FUN_180222d60), now in manip-session.ts
  per session, with its event FUN_18023faf0. tool-settings.ts is gone: the Selection tool reads the store and the
  session state.
- FUN_1801ea7a0 (anim events off) and FUN_1801edea0 (a time outside the limited window) act on the compiled
  preview's playback runtime. Limit Playback is ported with it (I_CLOSED_G38_MODELDOC_PLAYBACK.md); of the
  events only those that choose a body group play (I_CLOSED_G39_PLAYBACK_RECHECK.md), while CompiledPreview.animEvents is on.
- Tests: settings-toolbar-model.test.ts.

### 14.15 The deferred document update, +0xba4 (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- MoveManipulator begin 0x180255860 sets +0xba4 when tool +0x150 goes to 1: 2 for a manipulator with
  disable_update_during_drag (FUN_180b08080: m+0x20 == 1) while ToggleForceUpdatesDuringManipulation is off
  (+0xeb4 == 0), else 1. The physics branch (+0x150 = 2) clears it.
- The session think FUN_180228410 calls FUN_1805dfd00(doc, +0xba4 ≠ 2). That runs FUN_1805e3910 and, unless held,
  the flush FUN_1805df5e0.
  - The flush walks the doc's dirty-node table +0x3a0 (flags 2 / 4 / 8 / 0x10, then 0x20) and fires
    ModelDocEvent_NodesModified_t (FUN_1805da1b0) and _HelpersRecreated_t (FUN_1805d99e0) on doc +0x18 and the
    session.
  - Their listeners are registered through FUN_1800d59b0 (≈ 20 callers): outliner, property editor, node editor,
    timeline, status bar, error list, compiled preview, and the session.
  - The session's handler FUN_180236640 sets +0xb50 for a changed Bone (flag 2) and for flags 0x40 / 8 / 0x12 on
    their classes. With +0xb50 and +0xba4 ≠ 1 it does the full rebuild FUN_18020c970(+0x1c0, doc) /
    FUN_1805eee20(+0x1c8, +0xb10) / FUN_18020e380(+0x698, +0x1c0). Otherwise it updates the changed bones in +0xb10
    (FUN_180925a60) and rebuilds the input skeleton.
- FinishManipulation sets +0xba4 back to 0 (and runs the full rebuild when +0xb50 is set). The next think flushes
  the held events.
- Browser (preview-tools/drag-hold.ts): with +0xba4 == 2, the target writes stay on a live root and are not
  committed, so every store subscriber (the event listeners) keeps the document from the start of the drag.
  - The helpers' drawing (use-preview-helpers.ts) and the manipulator targets' node reads use the live root.
  - The transform block and bone poses (the session skeleton) use the stored document.
  - FinishManipulation (SelectionTool.moveEnd, and the lasso paths, as in Hammer) commits the live root as one undo
    step with the drag's first label.
  - With +0xba4 == 1 every tick commits, as before. For transform-only changes the incremental bone update gives
    the same skeleton as the browser's per-root rebuild.
- Tests: preview-tools/drag-hold.test.ts.

### 14.16 Tool_Picker, the tool stack and the pick consumers (branch claude/md-preview-p3-p5-9747d9, 2026-12-18)
- Tool stack (preview-tools/tool-stack.ts): +0xcd8 / +0xcdc and SetActiveTool FUN_1802322a0 as in §5.1.4 (slot written
  before the old tool's vf 0x60; the hovered node +0xce8 dropped; ActiveToolChanged). Selection's Activate 0x180253ef0
  rebuilds the manipulators, its Deactivate 0x180253f20 clears them; each tool draws only while active (+0x20).
- Picker (preview-tools/picker-tool.ts, hooks/picker-session.ts): BeginPick FUN_180250df0, hover FUN_18024f1c0 (the
  first helper hit whose node answers vf 0xb0(type), "" included), Pick FUN_18024f330, the completion FUN_180250fe0,
  CancelPick FUN_18024f670 (Esc), Deactivate 0x18024f0f0, LassoPick 0x18024f730 / f840 (4 px spacing, box by +0x860) /
  f940 ("Nothing selected." at level 3; the pick completes with the empty data either way), the lasso data
  FUN_1802504f0 (NDC x' = 2x/w − 1, y' = 1 − 2y/h, world_to_proj, view position / angles) and the simplification
  FUN_18024fb00 / FUN_18024f9f0 / FUN_180528b90 (preview-tools/loop-simplify.ts), GetCursor 0x180251420 and draw
  0x1802512e0 (lasso 0xff28beff; the hovered name at the centre of node vf 0x40 0x1805eb850 = the union of the node's
  helpers' vf 0x28 bounds, md-helper-table.ts helperBounds, offset (16, 0)).
- The cursor images go through modeldoc's cursor factory (DAT 0x1816e7e18 vf 0x20 0x180a48650 → FUN_180a888e0): it
  stops at the FIRST marker pixel (asm 0x180a889a3: `cmp ebx, -1; jne` exits with x ≥ 0), recolours only that pixel
  and makes it the hotspot; none → the image centre (QCursor −1). Hammer's 0x1813434a0 does the same (re-read
  2026-12-19: `if (iVar5 != -1) goto LAB_181343580` right after the first setPixel); utils/tool-cursor.ts had read it
  as recolour-all and now stops at the first marker for every caller (block, displacement, nav walkable, physics
  selection cursors, modeldoc).
- Bindings: Pick (LMouse, phase 5) and LassoPick (LMouse 0 / 2 / 6) through the same bind dispatch as Selection
  (selection-binds.ts PICKER_BINDS); the hover runs the picker's vf 0x78 / vf 0x80 while it is the active tool.
- Extra pick names: Init FUN_18024e8a0 writes "!fixed" (type 7) and "default" (types 17, 29); FUN_180251d40 lists them
  after the table names, FUN_180251af0 accepts them (props/pick-lists.ts EXTRA_PICK_NAMES; node-widgets/pick-names.ts
  already had them).
- Consumers: NodePicker (listener FUN_1800fb400: a non-empty name becomes the text), the property row MdPickerRow
  (FUN_18003c250 slot 1, listener FUN_1800b40d0: same type only, "" kept), GenericPicker (SelectFaceByTrace
  FUN_1806f32e0: position / VectorAngles(direction); StickerMarkupPolygon FUN_180691ae0: a StickerMarkupPolygonNode
  child at the ray's z = 0 hit; SelectByMeshID: see below), LassoPicker (SelectByLasso, modes 0 → 1 and 2), the
  outliner (press FUN_1800f72d0 completes a running pick with the row's name; go-to look from FUN_1800f4940). A
  running pick's combo has the yellow Base (hooks/use-pick.ts).
- Tests: preview-tools/picker-tool.test.ts, node-widgets/mesh-op-picks.test.ts, props/pick-lists.test.ts.
- SelectByMeshID traces its op mesh (FUN_18057c010 on +0xc0): ported with the input mesh and the selection-op walk (§7.1c).
- The compiled preview outliner's press (FUN_18013de30) answers through the compiled items' vf 0xb0 (§14.17).
- The 2DBlend editor's OnPickAnim (FUN_18004a0f0 case 10) is ported with the editor (§14.18).
- MdPickerRow's Browse and Go To (2026-12-19): ctor FUN_1800b3400 connects Pick +0x160 → BeginPick, Browse +0x168 →
  OnBrowse FUN_1800b4230, Go To +0x170 clicked → OnSelectCurrent (slot 2), its DelayedPopup QMenu "New Editor" (+0x180
  → OnOpenNewEditor, slot 3) / "Select" (+0x178 → slot 2). Both slots: FUN_1800b4150 → FUN_180251210(picker, type,
  text, newEditor): FUN_180251ba0's node; none → status 4 "Could not go to '%s'"; a document node → FUN_18022af70:
  newEditor with the window → FUN_18012b3f0 (a Node Editor locked to the node, moved to QCursor::pos); else undo step
  "Go To Node: %s" selecting it (hooks/picker-go-to.ts). Browse: the dialog of FUN_1802758c0("Browse", "", filter) with
  the Ok / Cancel box FUN_180275ba0, rows FUN_180276280 → FUN_180275ff0 + the extras FUN_180252070, pre-selection
  FUN_1802348e0, result FUN_1802764c0 (picker-browse-dialog.tsx, props/picker-browse-rows.ts + test).

Not ported yet: physics grab (the ClothChain helper is §14.22; HandPose is unreachable from documents, §7) (state 2) and the game-preview simulation (they need a rigid-body world, §7.2);
Tool_VertexAttachment (§6); P5 mesh-op component selection (the op Evaluate chain of §7.1 with every op's Apply).

### 14.17 The compiled preview tree (branch claude/wizardly-stonebraker-ebe884, 2026-12-19)

CModelPreviewRoot (session +0xbd8): ctor FUN_1801e4740, filled by FUN_1801f1b10(root, model), made by the session rebuild
FUN_180232d40. `preview/compiled-tree.ts` builds it from the compiled model export (thumbsrv `/modelparts`, now with
`refMeshes`, `materialGroups`, `meshGroups`, `defaultMeshGroupMask`, `hitboxSets`); `preview/compiled-tree-of.ts` keeps
one tree per loaded model, so the outliner, the pick lists and Browse walk the same items.

- Categories root +0xb0..+0x140 in ctor order (Meshes … Feet, 19); the ctor resets the expanded byte +0x68 on Skeleton,
  Hitbox Sets, Sequences, Morph Channels, Morph Shapes, IK Data, Weightlists, Feet.
- Outliner fill FUN_18013c240 / item setup FUN_18013c6f0: vf 0x1a8 category, vf 0x128 root, vf 0xf8 icon, vf 0xd0 name
  (+0x60), vf 0x110 prefix "", vf 0x108 tooltip none, vf 0x90 selected (root +0x488), vf 0x100 filter text, vf 0x130
  expanded, vf 0x118 always shown (false everywhere).
- vf 0xb0 per class: Bone 1, Mesh 2, Attachment / 2 / 3 3, BodyGroup 4, PhysicsBody 5/7, PhysicsShape 5/7/0xe, Sequence
  8, PoseParameter 9, Weightlist 0xa, IKChain 0xb, Foot 0xc, Material 0xd (+0x80 path), MorphController 0x12,
  MorphShape 0x13, ClothEffect 0x15, ClothVertexMap 0x16, ClothParticle / AntiTunnelProbe 0x17 / 0x18. Compiled items
  answer vf 0x50 = 0 (never disabled in FUN_180251af0's pick state); vf 0x120 is a no-op for every class.
- Built: Skeleton (bones by parent, FUN_18091d100 / dca0), Meshes (V_FileBase of CRenderMesh +0x218; icon 0x1801b8d50
  from root +0x2f8 = FUN_1801ebc40), Hitbox Sets (mesh 0, d560 / d500), Material Groups (_active = config group, root
  +0x510 "default"), Body Groups + choices (cf90 naming, FUN_180952e60 choice), Attachments (influence count 1..3).
- Picks: the outliner press FUN_18013de30 (picker +0xc0 set → FUN_180250fe0(picker, type, vf 0xb0)); the pick lists
  FUN_1802519c0 walk the compiled tree before the document; Browse FUN_180276280 adds compiled rows; Go To on a
  compiled item runs FUN_1801f0100(root, item, 1, 1, 1) (`preview/compiled-selection.ts`, with FUN_18022e7c0's
  "Deselect Nodes" step and the +0x6d0 clear).
- Materials, Sequences, Pose Parameters, Model KeyValues, Morph Channels / Shapes, IK Data, Weightlists, Feet and the
  root's LOD Levels are built (§14.19), the physics categories (§14.20) and Cloth (§14.21) too. FUN_18022e7c0 lines 64-365 (per-item walk, FUN_1801ed4b0, listeners) not ported. Go To with a new
  editor on a compiled item (FUN_18012b3f0) opens a Node Editor locked to it [D 2026-12-23]: rows in `preview/compiled-attrs.ts`,
  which also names the classes whose values the browser lacks. The outliner's own press (selection without a pick) is not
  traced. Browse / pick-nodes pre-selection of a compiled item (FUN_1802348e0) not applied.
- Waits on thumbsrv (stopped for the CS2 content lock): checking the new `/modelparts` fields against a real vmdl_c, the
  tree in the app, and the perf runs with the compiled model loaded.

### 14.18 The 2DBlend editor (branch claude/wizardly-stonebraker-ebe884, 2026-12-19)

CQNodeEditor_2DBlend: ctor FUN_180149ae0, rebuild vf 0x188 FUN_18014b9d0, metacall FUN_18004a0f0, delegate vtable
0x18139ab58 (createEditor 0x180149050, setEditorData 0x180149210, setModelData 0x1801493a0, paint 0x180149600), context
menu FUN_18014ae80, anim-pick listener FUN_18014b900. Ported in `components/node-widgets/Blend2DEditor.tsx`,
`node-widgets/blend-2d.ts` (data) and `node-widgets/blend-2d-actions.ts` (slots, menu).

- Data (CModelDoc2DBlend, KV3 save FUN_180765b30 / load FUN_180765730 + FUN_180762fb0): +0xf0 row_pose_param_name,
  +0xf8 col_pose_param_name, +0x100 / +0x118 row / col weights (float arrays), +0x130 blend_anim_list (array of string
  arrays). Ops: row / col count FUN_180767040 / FUN_180766970 (grow with the last weight), insert FUN_180765570 /
  FUN_180765410 (first weight at 0, midpoint inside, grow past the end), remove FUN_180766490 / FUN_180766290, weight
  setters FUN_1807673c0 / FUN_180766bc0 (keep the weights sorted, moving the row / cells; the row setter writes before
  its scan, the column setter after), cell FUN_1807668d0, pose params FUN_180692720 / FUN_180620af0.
- Undo labels: "Removing row %d", "Insert row before row %d", "Append row after row %d" (and col), "Expand By One",
  "Change row %d weight, %.2f -> %.2f" (and col), "Change anim @ %d, %d, %s -> %s" (case-blind compare), "Change
  2DBlend Row / Col Pose Param: %s".
- The delegate's tint latches Qt red or yellow on the first cell painted with a pick state other than 1
  (DAT_181d1aa68), as Hammer does.
- Match Frame Counts (FUN_180145550) is ported for both blend editors (2026-12-23, `match-frame-counts.ts`); the source
  files' frame counts come from `node-widgets/source-anims.ts` (`match-frame-dialog.ts` loads them first). The weight
  editors' typing filter is in: 2 decimals for the 2DBlend, none for the 1DBlend (its validator is never set).

### 14.19 The compiled tree's material and list categories (branch claude/wizardly-stonebraker-ebe884, 2026-12-19)

Materials (`preview/compiled-materials.ts`, loader `compiled-materials-load.ts`, rule engine `lib/vfx/combo-rules.ts`):
- List FUN_18091bbd0 = FUN_18091bd60 (every ref mesh's scene objects' draw-call materials, +0x118, deduped by handle)
  then each material group's materials not yet listed.
- Per material: AssetSystem001 (DAT_181aacf08) vf 0xc0 FindAsset (assetsystem 0x180089990): an absolute path → none,
  else FixSlashes and FUN_180092250 with find-only 1 (CUtlSymbolTable::Find on every part; a miss → none). No asset →
  no item. Browser: the asset index row (`rowOf`) or a /material answer for an addon file the index does not list.
- Name = asset vf 0x10 (CAsset 0x180050e20: the string-table part at id bits 10..32, which 0x180093a90 joins last before
  '.' + extension): the file base name. vf 0xb0 type 0xd answers +0x80 = asset vf 0 (the path with its extension).
- Flags FUN_1801bba30 through VMaterialSystem2_001 (DAT_181aacf48) vf 0x70 → CMaterial2 (materialsystem2 vtable
  0x180129ae0): +0x78 skinning = an input-signature element (vf 0x98 0x18000c450, semantic at +0x40 of the 0xc4-byte
  record) "BlendIndices", else vf 0x130 "D_BLEND_WEIGHT_COUNT" or "D_CS_VERTEX_ANIMATION"; +0x79 morph = "MorphIndex"
  or vf 0x130 "D_MORPH" / "D_CS_VERTEX_ANIMATION", and vf 0xf8 (0x180011550, int params case-blind, else the default)
  "F_MORPH_SUPPORTED" (default 1) ≠ 0. Icon FUN_1801bb6c0 (_skinning / _morph variants).
- vf 0x130 = 0x18000c720: the first mode with a shader (below); FUN_1800ac5e0 finds the name case-blind in the VS program block
  (shader +0x580: per-program blocks at +0x368 + k·0x218; table +0x680 / +0x688, 0xb0 records, +0x86 min / +0x87 max,
  written by the parser FUN_1800b3190 at 0x1800b43df / 0x1800b43ea); max 0 → false; else zeros with [idx] = max and
  FUN_1800a5bd0 → FUN_1800a59f0 over the VS dynamic rules (+0x698; 0x1e8 records: +0 method, +4 type, +8 condition
  sets, +0x48 indices, +0x68 values, +0xa8 threshold, +0xac count), sets [null, features (layer +0x1442), VS static
  (+0x1443), dynamic]; true when dyn[idx] survives. Methods (VRF VfxRuleMethod): 1 / 2 the first condition holds and
  fewer than threshold of the rest → clear; 3 AllowNum past the threshold clears the rule type's holding conditions;
  up to 100 passes. Checked against VRF dumps of csgo_complex / csgo_character.
- thumbsrv `/shaderinfo` adds `features` and `vertex.dynamicRules` (answer version 2).
- [D 2026-12-23] The "layer" of 0x18000c720 is a mode of the material (+0x410, in the global mode order: the first with a
  shader and byte +0xb 0, else the first with a shader). Its static values (0x180014800 → 0x180013cb0): a combo with no
  feature takes the value the shader's mode of that name lists (shader +0x350, S_MODE_*), a feature combo the material's
  feature, kinds 8 / 9 a comparison with a feature, the others FUN_18002a7b0 (1 S_TOOLS_ENABLED, 2 S_SHADER_QUALITY …).
  The port leaves the mode and system ones 0: in all 237 shaders of csgo and core no dynamic rule that names one of the
  three asked combos reads them, so the flags are the same in every mode.

List categories (`preview/compiled-tree-lists.ts`; thumbsrv `ModelPreviewLists.cs` adds `poseParams`, `weightlists`,
`lodMasks` and per-ref-mesh `morphControllers` / `morphShapes` to `/modelparts`; the loader reads `/modelkv`):
- Sequences +0x100: the container's sequences (+0x348, FUN_18091bb90 / ecf0 / e0d0), CModelPreviewSequence type 8.
- Pose Parameters +0x108: container +0x98 / +0xa0, built per sequence group by animationsystem FUN_1800769a0 (each
  group's m_localPoseParamArray, a name already taken by V_stricmp_fast widens min / max instead), type 9.
- Model KeyValues +0x118: the model keyvalues' (+0x60) top-level members in order, CModelPreviewKV3 (FUN_1801bbc30);
  only "break_list" gets children, a CModelPreviewBreakPiece per element named by "piece_name" or "{unnamed}".
- Morph Channels +0x120: CModel +0x320 (FUN_18091ed60 / d470), filled by meshsystem FUN_18001b2f0 from every ref
  mesh's CMorphSet controllers (MorphSetData_t m_FlexControllers via FUN_180091450), once per lower-case hash; type 0x12.
- Morph Shapes +0x128: every ref mesh's CMorphSet +0x20 / +0x28 records (m_FlexDesc m_szFacs), once per exact name
  (FNV + strcmp); type 0x13.
- IK Data +0x130: container +0xf0, FUN_180079400 reads the keyvalue "ikdata" (m_IKChains: m_Name, m_Joints[].m_Bone
  .m_Name; joint bones resolved by FUN_18052ac20 through the case-blind lookup 0x1804ac7f0); the chain keeps its joints'
  bone names (FUN_18091fed0: "root" out of range, "" when it has none); type 0xb.
- Weightlists +0x138: container +0x270, FUN_180077000 per group (m_localBoneMaskArray m_sName; a name in the table
  +0x248 is reused, not added: the branch at 0x1800771d0 Ghidra drops), FUN_1800750a0 adds "default" when none; type 0xa.
  FUN_1800750a0 and FUN_180079400 run only when the container has animations or sequences (+0x68 / +0x348).
- Feet +0x140: keyvalue "FeetSettings" (FUN_18091d4a0 / d270), CFootDefinition per element (schema PTR_DAT_1816f0cc8),
  item named m_name, type 0xc.
- LOD Levels: when FUN_18091b470 (highest bit of the largest m_refLODGroupMasks byte, -1 when all are 0xff) > 0, a
  CModelPreviewLODGroupList on the root after the categories with "LOD 0".."LOD n" (CModelPreviewLODLevel, +0x68 the
  level; icon _active when root +0x4dc equals it). Root +0x4dc starts at (gameinfo ModelDoc feature default_lod_0 ?
  1 : 0) - 1 (FUN_1805e14b0 mask 0x400); CS2's feature list does not name it, so -1.
- No CS2 model's keyvalues have "ikdata" or "FeetSettings" (census of 14,007 vmdl_c); the morph lists were checked
  offline on agents/models/ctm_diver (6 controllers, 3 shapes) and the pose list on models/weapons/pedestal_workshop.
- Waits on thumbsrv: the new `/modelparts` and `/shaderinfo` fields served live, and the tree in the app.

### 14.20 Physics categories (FUN_1801f1b10 lines 540-1046, 2026-12-19)

`preview/compiled-physics.ts`, `preview/compiled-physics-mass.ts`; data: GET /modelrn's first aggregate (CModel +0xd0,
the same one /modelphys and the Nav world read), fetched by `md-compiled-store.ts`.
- The runtime data at CModel +0xd0 is vphysics2's aggregate data (0xe0 bytes, refcounted FUN_18012a950 / FUN_18012b1a0,
  registry DAT_1805595e0), built by the loader FUN_180074070 (callers FUN_180073f90 / 0x1800747e0 / 0x1800751e0, ctor
  FUN_18012a380) from the schema's VPhysXAggregateData_t: +0x10 m_boneNames (count + pointers), +0x18 / +0x20 m_bonesHash,
  +0x28 m_indexNames, +0x38 m_indexHash, +0x48 m_boneParents, +0x58 / +0x60 m_bindPose, +0x68 m_shapeMarkups,
  +0x78 / +0x80 the parts (&m_parts[i], 0x98 each), +0x88 m_constraints2, +0x90 &m_joints[i] (0xd0), +0x98 the FE model,
  +0xa0 the collision attribute palette, +0xa8 m_surfacePropertyHashes. Nav's `lib/navgen/input/model-aggregate.ts`
  already reads it this way.
- Temporary world: IVPhysics2 vf 0x60(8) (world 0x180058200, flags 8), name "Temp_ModelPreviewMassCalculation", world
  vf 0x418 (0x1800614f0 → 0x180042ba0) with DAT_1818d7fa0 (CRT initialisers 0x18000dd70 then 0x18000dd30: position 0,
  w 1.0, rotation identity), 0, motion argument 1. Motion type (0x180044bc0): part flag bit 0 static, bit 1 keyframed,
  else dynamic. Mass: m_flMass > 0 → SetMass 0x1801bbb60 (min(m, 1e6), 500 when ≤ 0), else the mass pass (0x1801c0880:
  the shapes' sum clamped the same way); both rerun the centre from the shapes; m_bOverrideMassCenter → vf 0x108.
  Body vf 0x128 0x1800118c0 = +0xa0, vf 0x148 0x180011d60 = +0xfc; massInv +0xd4 = (1 / mass) · (+0x9c · +0x8c / s³)
  for dynamic bodies, else 0; aggregate vf 0x148 0x1800465d0 = Σ 1 / massInv over dynamic bodies, vf 0x140 0x180044a40
  their weighted centre. The world is freed (vf 0x420, IVPhysics2 vf 0x68).
- Rows: body (FUN_1801bc010, vtable 0x1813e6b48, vf 0xb0 0x1801ba9e0 types 5 / 7), named by instance vf 0xd0
  0x180045af0 (m_boneNames[i] while i < the m_bonesHash count) else "undefined" / "%d shapes"; shapes per desc list
  (FUN_1801ba6a0; compound inline) named by FUN_1801f4850 (friendly name from CPhysicsShape vf 0x178 = +0x18, set by
  vf 0x170 0x180040870 from m_UserFriendlyName; else "<Unnamed %i %s>", vf 0x1c0 Sphere / Capsule / Hull / Mesh /
  Compound; the index runs across the model), vf 0xb0 0x1801ba7e0; joints (FUN_1801b6410) "%s:%s" / "undefined" with
  the m_nType icon. Detail layers: the OR of the shapes' runtime +0x22 (shape vf 0x50 0x18003f500) is 0 for every CS2
  model (aggregate-attrs.ts: the detail table is empty; 3,000 compiled models have no m_DetailLayers), so no layer
  group; a shape whose effective mask (complemented unless +0x24 == 1) is 0 goes under "<no_detail_layers_found>"
  (vtable 0x1813e6498, child 0x1813d1a48).
- Read by the Node Editor's rows (`compiled-attrs-physics.ts`, 2026-12-23): body row +0x78 / +0x84 (vf 0xf0 0x1800117d0 →
  0x1801b1da0, the union of the shapes' vf 0x88 boxes; `compiled-physics-box.ts`), shape row +0x68 / +0x6c (shape vf
  0xb0, unit scale) and +0x80 (the surface's name: shape vf 0x40 gives its hash, surface manager vf 8 the surface). A
  desc row past the body's shapes (a refused hull) reads a null shape in Hammer: the port gives it no detail entry.
- Waits on thumbsrv: the tree on a real model with physics, and the perf runs.

### 14.21 Cloth category (FUN_18018e090, 2026-12-19)

`preview/compiled-cloth.ts`, `compiled-cloth-more.ts`, `compiled-cloth-rows.ts`, `compiled-cloth-fe.ts`. FUN_1801f1b10
line 1047 calls FUN_18018e090(root +0xf8, model, aggregate); the category keeps the aggregate (+0x78) and its FE model
(+0x80 = aggregate +0x98) and adds nothing without one. Hammer reads vphysics2's runtime FE model built by FUN_1801334f0
from PhysFeModelDesc_t; the runtime offset → desc field map is in `compiled-cloth-fe.ts` (node names +0x3e8 =
m_CtrlName for i < the m_CtrlHash count). The port reads the desc from GET /modelrn's m_pFeModel.
- Order: Twists ("(%s)" / "%s->%s"), Hinge Limits ("%s-%s %s %s"), Follow Bones ("%s->%s"), the binding's three groups (CModel +0xd8, below),
  Joints (nodes or ropes: a ClothParticle per node, the "$" ones under "%d generated nodes"; NodeBase, Lock To Goal,
  Lock To Parent, Rev offset, Ctrl offset, Ctrl Soft Offset and fit rows under their node; "Rope %u" with its nodes;
  "Planes[%d]" on the category with each "Plane %d %s->%s" also under its child node), SDF ("[%d] %s"), Simd Rods
  (whenever there are nodes or ropes), Animated Simd Rods, Rods, Axial Edge Bends, Stiff Hinge, Tris, Quads, Prisms,
  Simd Prisms (rows "%d"), Effects (sorted by V_stricmp_fast; icon by nType 1 wind4 / 3 stiffen4 / 6 dampen / else
  unknown; type 0x15), Vertex Maps (type 0x16; "Nodes" with "[%d] %s %d%%" per non-zero value, then its rigids),
  Anti-Tunnel (probes "Probe[%u] %s", type 0x17 / 0x18, aim icon when an earlier probe targets its node; bytecode
  "Group @%d" + "edge %d" / "Unknown bytecode %d"), Stray Boxes, Self-Collision Layers ("%s [%d] %s%s%s" V / F / " CCD";
  Parent / Child Nodes, Parent / Child Tris with (n - 2) / 3 rows), the category's rigids (FUN_18018ca60 hash 0:
  Boxes / Spheres / Capsules "%s, vm%d=%s [%d]"), "Friction [%.2f-%.2f]" (FUN_18018d950), goal strength
  (FUN_18018dba0, dynamic flags bit 7: flAnimationForceAttraction range over the m_GoalDampedSpringIntegrators nodes,
  each end ≥ 1e-7 to the power 1/3 by V_powf), Morphs ("%s (%d/%u)", Positions / Gravity), Bone Merges (groups per model
  bone found by lower-case MurmurHash2 in CModel +0x130), Follow Bones (a group per parent node).
- Particles: icon cloth_node_connected below m_nStaticNodes, else _filled_connected; types 0x17 / 0x18 answer the name.
  Class icons and the collapsed groups are listed in `compiled-cloth.ts`.
- [D 2026-12-23] CModel +0xd8, the cloth binding (0x118 bytes): made by meshsystem FUN_18001de10, the last step of the
  CModel post-load FUN_18001d0d0, when the first aggregate has an FE model; FUN_1800d2040(binding, model, fe) fills it.
  `compiled-cloth-binding.ts`: +0x30 Missing Bones (FUN_1800d0170: controls whose m_CtrlHash is no model bone and that are
  no offset's child; with m_SkelParents, ancestors first), +0x40 Animated Children (FUN_1800d1cd0: from
  m_nRotLockStaticNodes on), +0x68 the input bones (FUN_1800d08a0, FUN_1800cf930), +0xa0 Input Constraints (the
  constraints that write an input bone or a bone above one). The constraint list +0x360 (FUN_18001d270, vf 0x48 per class):
  `compiled-constraints.ts`. Rows: `compiled-cloth-binding-rows.ts`; FUN_180192a20 names a constraint "[%d] %s" with the
  type table 0x18017e330; its two attributes `inputs` and `outputs` (0x18016ba20) both show "Outputs".
- [D 2026-12-23] FE +0x440, the morph set, is null for every loaded model: the ctor FUN_180114c80 zeroes it and no module
  writes it. So there are never MorphSet rows, and a morph layer is valid through CModel +0x300 (FUN_18001b2f0).
- [D 2026-12-23] Effect parameters (FUN_18018b8d0; `compiled-effect-params.ts`): an array's elements under "[%d]", a
  table's members under their key, a "VertexMap" member (V_stricmp_fast) as "%s = %s [%d-%d/%d verts]" (non-zero values,
  nVertexCount, m_nNodeCount) with FUN_18018d2d0's children or "%s = %u (not found)", any other value as one row of its
  SaveKV3Text_NoHeader text. The value types come from the .vmdl_c's PHYS block, not from GET /modelrn's JSON.
- Waits on thumbsrv: the category on a real cloth model (agents, characters).

### 14.22 The ClothChain helper (2026-12-19)

CModelDocHelper_ClothChain (vtable 0x181375270: vf 0x28 bounds 0x18005efc0, vf 0x50 sub-object select 0x18005ea00,
vf 0x68 hit record 0x18005ed60, vf 0x88 draw 0x180060d00) over the chain's authoring cloth model FUN_180061cd0.
- **Model** (`cloth-build/`): FUN_180062c50 (`cloth-chain-preamble.ts`: KV copy, parent-chain joint borrowing
  FUN_1809bc990 with kv3Equal FUN_180aea190, joint transforms FUN_180062780 on the skeleton document, hinge table
  FUN_180655a00 and FUN_180655dd0), then FUN_1809c0de0's stages in order (`cloth-chain-build.ts`): name tables
  FUN_1809befa0, rings FUN_1809c1ac0 (+ FUN_1809bce00), joint quads FUN_1809c2720 / FUN_1809c8830, skin links
  FUN_1809bdba0 / FUN_1809c3110 / FUN_1809c7900, rods and quads FUN_1809bf560 / FUN_1809c13a0, hinge anchors "$ha_%s"
  FUN_1809be550 (`cloth-ha-nodes.ts`). Quaternion and matrix helpers were checked lane by lane in the asm (f32-math
  quaternionMult / matrixDecompose / matrixQuaternion, mirror-xform rotate).
- [D] Not built because the helper never reads them: rope alignment FUN_1809c29d0 (node +0x3d and errors), twist
  relaxation FUN_1809c0280 and the +0x48 weight clamp, bend quads' solver data, the +0x168 pairs, the +0x60 hinge-angle
  list FUN_1809bb6e0, the +0x210 list, the vertex map list FUN_180654f50, the collision mask FUN_180654500, the builder's
  error list (discarded by the helper) and FUN_180062c50's dead loop.
- **Draw** (`preview/md-cloth-chain-draw.ts`, `md-cloth-chain-world.ts`): the quads 0x18005f710 / 0x18005fc80, the joint
  links and tubes, the joint markers and skin-weight lines 0x18005f2e0, the selected list FUN_180062130 (from the joint
  table's cells, session +0x1048, `node-widgets/chain-cell-selection.ts` written by the table as FUN_180ab1e20 does),
  per-node axes, rods coloured by type with the stretch / squash fade, and the radius spheres. Node transforms
  FUN_180061ad0 (parent route, else the bone by name). State 0 draws the quads only with Show All Cloth Shapes (+0x95);
  bend rods show with Show Cloth Bend Constraints (+0xa8). Bounds: every node transform found (vf 0x28).
- **Not ported**: row selection: a click on a joint (pick sub = row + 1) records a selection element {6, node, row} (vf 0x68), and
  the sub-object box select adds them (vf 0x50). The browser's PrimarySelectionSet holds nodes only, so no row reads as
  selected (FUN_1805e8ce0) and the joint markers draw unselected. It needs selection entries
  {type, node, row} in the set, the undo steps and every reader of FUN_18074e860 (ClothChainAttrEditor 0x18014ff77, 0x1800dbfcc,
  0x1800e4da0 … 0x1800e8db7, 0x1800ebdb8, 0x1800ec394, session 0x18022f123, 0x1802349f0).
- The cloth simulation's node transforms (session +0xca8 → +0x68) are skipped: the browser runs no cloth sim (package 6).
- Waits on thumbsrv: a real cloth model's chain on its compiled bones.

### 14.23 Notes answered on 2026-12-25 (branch modeldoc-notes; rows in I_CLOSED_G30_MODELDOC.md)
- **Camera moving, widget +0x102** (0x180852b00): the camera controller's +0x12, set by phase 2 of every camera command
  (0x180b96610, 0x180b96680, 0x180b96830, 0x180b968c0, 0x180b96a60, 0x180b97260, 0x180b97330), cleared by phase 6 0x180b963c0. While
  set the tool gets no hits, and GetBindFlags reports active (`md-camera.ts` `moving`).
- **Lasso** (`preview-tools/helper-lasso.ts`): the cloth nodes test a sphere (collision_radius), a ClothChain its rods as
  segments and the selected cells' spheres; helpers with vf 0x40 = 0 (bone, IK, weight list) are stepped over, a node with
  state 0 is not asked.
- **Selection bounds** (0x18022acf0): node vf 0x40 0x1805eb850 = the union of its helpers' vf 0x28. The bone helper has one
  (0x180056ca0, `md-bone-pose.ts` `boneBounds`): the bone its bone_key names, position and (1, 1, 1) point, ∓3. A Bone
  node has no bone_key: its box is at the object's origin.
- **0x1801e8ff0** (`previewBone`): a DefineBone of the document is placed from its own attributes when session +0xf84 bit 0
  is clear, so an edit shows before the next compile; an empty name is the object transform.
- **Not ported: helper classes with no drawing in the browser** (so no pick, lasso or bounds either): Anim,
  AnimFileReference, BodyLocations, ClothElement, ClothMorphLayer, ClothNodeBase, ClothNodeTrajectory, ClothParticle,
  ClothPlane, ClothShapeSDF, ClothSimdRod, ClothVertexMap, FoliageVertexNormals, Foot, FootCycleOverride, HandPose, JiggleBone,
  Line, Mesh, MeshFileReference, MeshOpSelection, MeshOpSelectByLasso, MeshOpSelectFaceByTrace, MeshOpVertexTransform,
  MirrorPlane, NodeName, PhysicsPreview, PhysicsPreviewRenderMesh, PrimitiveList, SkeletonFileReference, Slice, StickerMarkup,
  TextureGenerator, UVMapCylinder, UnitQueryCapsule. ClothEffectWind, BreakPieceExternal and KeychainMarkup have their locator only.
  Each needs its vf 0x70 / 0x80 / 0x88 read (the §7.3 ones are read; they also need the ops' output mesh in the preview).
- **Not ported: the compiled preview's own helpers** (CModelPreview* builders at vf 0xf0) beyond its bones, and their part in the
  selection bounds.
