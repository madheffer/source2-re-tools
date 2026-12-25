# G21 backups: class combo recent list, decal box picking (2026-12-11)

hammer.dll 20261112 in Ghidra (ReVa :8081); a byte scan of `tools/re/binaries/hammer_20261112.dll` (capstone).
Branch `g21-backups`. Both items closed. Neither one left anything approximated: item 1 is "the list is empty,
always", item 2 is "lines are never hit-tested". Both come straight from the code below.

## 1. CQEntityClassComboBox recent classes: CLOSED

**[I] as it was**: `web/src/features/paths/components/PathToolPanel.tsx:5`:
`[I: the combo's recent-classes section is not kept.]`

### Functions read

- **Path tool panel build 0x18029f500**: allocates 0x90 bytes and runs the inline constructor:
  `FUN_181313950(combo, parent, 0, 1)` (CQSmartComboBox), `+0x70 = 0x14` (mask), the CQEntityClassComboBox
  vtables (0x181e08040, +0x10 0x181e081d0), then **`+0x80 = 0; +0x88 = 0; +0x78 = 0`** (an empty
  `CUtlVector<CUtlString>`: count +0x78, memory +0x80, allocation / grow +0x88 / +0x8c), `FUN_1813141d0(combo, 1)`,
  `Populate(combo, 1)`. Then `setMinimumContentsLength(20)`, `OnValueChanged(QString)`, "Path Type:", a second
  `Populate(1)`, and the CQHotkeyTable.
- **The other two builders**: the entity tool panel 0x18027ece0 (`+0x70 = 1`) and Object Properties 0x1801da470
  (`+0x70 = 0x1f`) run the same inline constructor, with the same three zero stores. The only references to
  vtable 0x181e08040 are these three builders (0x1801da723/72a, 0x18027eeb3/eba, 0x18029f553/55a).
- **Populate 0x1801b9830** (callers: UpdateClassBar 0x1801dca60, 0x1801dbc10, the three builders, the event
  handler 0x18027f3d0 and the path panel's handlers): blocks signals, reads the default point / solid / path entity
  settings (0x180847820 / 0x180847840 / 0x180847800), keeps the current item's data. It filters and sorts the FGD
  classes (class-combo-list.ts). Then:
  ```
  QComboBox::clear(combo);
  n = *(int *)(combo + 0x78);
  for (i = 0; i < n; i++)                       // the recent list, first
      addItem(QString(rec[i] ?: ""), QVariant(rec[i] ?: ""));   // rec = *(char ***)(combo + 0x80)
  for each sorted class c (index counted from n)
      addItem(QString(c), QVariant(c)); pick the first match ...
  if (0 < match) setCurrentIndex(match);
  ```
  The recent entries are plain items, with no separator and no header, and they come before the classes.
- **Destructor 0x1801b9700** (vtable slot 3): frees the `+0x78` strings, zeroes the count, frees the memory, then
  `~QComboBox`.
- **The class's own code**: the 0x181e08040 vtable differs from CQSmartComboBox's (0x181a252c0) only in slots 0–2
  (metaObject 0x1800773d0, qt_metacast 0x1800773f0, qt_metacall 0x180077440) and slot 3 (the destructor).
  qt_metacall is `CQSmartComboBox::vf2()` alone, so the class declares no slots or signals of its own.
- **Writers**: a scan of every .pdata function for a dword write to `[reg+0x78]` (non-stack) that also touches
  `[reg+0x80]` and calls a CUtlString / UtlVectorMemory import finds 42 functions. Apart from the destructor and
  Object Properties' constructor, none of them is a combo: ParseGenericHelper 0x1806a8620,
  CMapSmartPropParameter::InitializeParameter 0x1809d33a0, 0x180ab2510, the unrelated combo widget 0x180107e90, and
  so on. **Settings**: the hammer.dll strings hold no recent-class key. The only "Recent" strings are the Recent
  Files menu and the autosave text.

### Hammer behaviour

The recent list of every CQEntityClassComboBox (entity tool mask 1, path tool 0x14, Object Properties 0x1f) is
created empty. It is read by Populate and freed by the destructor, and nothing ever adds to it. Every combo
therefore lists the filtered, sorted classes alone. There is no recent section, separator, header, count limit,
order or persistence to port.

### What changed

- `web/src/features/paths/components/PathToolPanel.tsx`: the [I] is replaced by the reversed fact.
- `web/src/features/entities/class-combo-list.ts`: a header naming the recent vector, the constructors, the
  destructor, the vtable diff and the missing writers.
- `web/src/features/entities/components/ClassCombo.tsx` (Object Properties): the same note.
  `EntityToolPanel.tsx` and `entity-tool/default-entity-class.ts` already said the list is empty.
- `docs/re/ENTITY_UI.md` §2.1 and `docs/re/ENTITY_TOOL.md` §8: notes with links here.

Behaviour is unchanged (the port already listed the classes alone). Tests: `class-combo-list.test.ts` already pins
the list to exactly the masked, case-blind-sorted classes. Perf: comments only.

## 2. Decal box picking: CLOSED (the box never picks)

**[I] as it was**: `web/src/features/decals/components/DecalBox.tsx:6`: "… and always in the pick pass, so the decal
is picked by its box edges (radius 1, SELECTION.md §2: a 3 px line here [I])".

### Functions read

- **COverlayHelper::vf2 0x1807f1430** (20261124: 0x1807f1420):
  ```
  if (ctx+0x40 == 5) {
    FUN_1807f0580();                       // the projected decal
    sel  = FUN_18081fe90(helper);          // entity selected
    mode = FUN_18141d1d0(ctx);             // ctx+0x30 ? host->vf 0x10 : 1
    if (FUN_18141e240(ctx) /* ctx+0x30 ? host->vf 0x20 : false */ || (sel && mode != 3)) {
      FUN_180b67dc0(helper, corners);      // 8 corners through GetLocalTransform
      PushRenderMode(ctx, 3); colour 0xff00ff00;
      FUN_180b68170(helper, ctx, corners); // FUN_1814170f0 x2 (closed quads), FUN_181415c20 x4 (edges)
      PopRenderMode(ctx);
    }
  }
  ```
  No pick target is set here (no 0x18140eba0), and no line width (ctx+0xc0 keeps 0).
- **ctx+0x30 is the view's IToolRenderableViewHost**: `CMapView::CMapView` 0x18016d3b0 puts the
  IToolRenderableViewHost vtable 0x181dfd618 at +0. Its slot 2 (vf 0x10) 0x18016e4d0 is `+0x88 == 0 ? 3 : 0x1b`.
  Its slot 4 (vf 0x20) 0x18016b370 is `+0x88 == 0`. CMapView +0x88 is the render mode (APP.md: 0 = wireframe, the
  3D "3d Wire" mode and the 2D views' Wireframe shading). So **FUN_18141e240 is "the view draws wireframe", not
  "pick pass"**, and FUN_18141d1d0 is the base render mode, not the view kind. The gate is
  `wireframe || (selected && !wireframe)`, which reduces to `wireframe || selected` (with no view: `selected`).
- **The line draws pick a lines builder**: FUN_1814170f0 and FUN_181415c40 (FUN_181415c20 is a thunk to it) both
  call `FUN_18141cf60(ctx, &ctx+0x88 state, 0, 1)`. Their primitive type is 1, so they get a lines builder, and
  FUN_18143f990 sets its +0x4e0 to 2.
- **Only triangle builders get pick batches**:
  - FUN_18141cf60 calls the new builder's vf7 only `if (ctx+0x288 != 0 && type == 5)`.
  - Begin pick id 0x18140eba0 calls vf7 only on tree entries whose `+0x10` (the key's primitive type) `== 5`.
  - End pick id 0x18141ca40 does the same with (0, 0, 0).

  CVertexListSceneObject::vf7 0x18143d6f0 is the only writer of the batch count +0x418.
- **The hit test**: COverlayHelper's IHitTestable is vtable 0x181752dc0 (from HelperFactory_overlay 0x1807f0490).
  Its slot 0 is 0x180820d00, which is `FUN_181420ba0(helper + 0x28)` → the view's renderable → FUN_1814478b0. That
  calls vf0 of each hit-test object, which is CVertexListSceneObject::vf0 0x18143cad0. That function returns at
  once when `+0x418 == 0`, skips batches without a target, and tests triangles only (vertex index `i·3 + 1`, ray vs
  triangle 0x180c38280).
- **What "radius 1" means**: PickObjectsAtPoint 0x18016f600 casts `radius·4 − 3` rays: the cursor ray, then
  (0, ±k) and (±k, 0) for k < radius. SelectObjectsAtPoint passes radius 1, so it casts one ray. The hit test has no
  pixel width anywhere: rays meet triangles. A line has no pick width, because a line is never hit-tested.

### Hammer behaviour

- The box shows in any wireframe view (3d Wire, 2D Wireframe shading), selected or not. In every other view mode
  (3D lit modes, 2D Fullbright) it shows only while the env_decal is selected. It is drawn as 1 px green lines,
  render mode 3.
- The box is never picked. An env_decal is picked through its `editormodel` (axis_helper_thick, `nobounds`: the
  model's triangles, ENTITIES.md CModelHelper picking).

### What changed

- `web/src/features/decals/components/DecalBox.tsx`: the pick-layer drei `<Line>` (3 px) is removed. The visible
  box draws when `decalBoxShown(selected, wire)`: before, it drew only when selected in 2D views. Its geometry is
  built only while shown.
- `web/src/features/decals/decal-box.ts`: `decalBoxShown`, with the host slots in a comment.
- `web/src/features/decals/components/DecalHelper.tsx`, `ProjectedDecal.tsx`: comments; DecalHelper passes `wire`
  instead of `is2D`. `web/src/features/viewport/components/NodeObject.tsx`: the DecalHelper props.
- `docs/re/DECALS.md` §2 is corrected. `docs/re/COLLISION_SUBDIV_UV.md` §1.2: 0x18141e240 is relabelled (it was
  read as "isPickPass").
- Test: `decal-box.test.ts` "vf2 box gate".

The browser's `wire` is `mode === 'Wireframe' || (is2D && mode !== 'Fullbright')`. That is Hammer's render mode 0:
the 2D views take only the Wireframe / Fullbright shadings (UI.md, SetPaneMode).

Perf: no per-frame or per-move work was added. The pick line (one drei Line2 per decal per view, linked on mount)
is gone. In wireframe views, each env_decal now draws one 24-vertex `lineSegments`, built once per origin / props
change.

### Not changed, but flagged by the same reading

- **CLineHelper's pick line** (`features/helpers/components/LineHelperPick.tsx`, width 2) and **the cordon's
  width-8 pick box** (`features/cordons/components/CordonBox.tsx`) are line draws too. Under the rule above, Hammer
  never hit-tests them; only the cordon's solid mode-0x1f box (triangles) picks. They were not touched here.
- **Collision**: the collision port (`features/collision`) follows the "pick pass" reading of 0x18141e240. With
  the reading above, the mesh's normal draw stops after the collision draw in wireframe views. This is left open in
  COLLISION_SUBDIV_UV.md.


## 3. Nav mesh edge colour: CLOSED (settings table slot 0x4c)

**[I] as it was**: `web/src/features/nav/nav-mesh.ts:7`: "the edge sets in the settings colour (NavMeshWireframe
(120,200,255) [I: which colour index]) width 1".

### Functions read

- **CMapNavData::vf2 0x180b2a010**:
  - Its first step after `CMapNode::vf2` is `FUN_180847530(&g_HammerSettings, out, *(u32*)0x1824c95dc)`.
    `0x180b2a029: mov r8d, [rip+0x199f5ac]` → 0x1824c95dc; `0x180b2a038: lea rcx, [rip+0x199f431]` →
    g_HammerSettings = 0x1824c9470. So the colour is the dword at settings + 0x16c.
  - FUN_180847530 copies bytes 0–2 and sets byte 3 to 0xff.
- **The colour table**:
  - FUN_180848450 (`mov rsi, rcx` at 0x18084846d) calls HammerSettings_SetDefaultColors 0x180847d60 twice: with
    `rdx = rsi + 0x120` (0x18084849f, the active table) and `rdx = rsi + 0x1bc` (0x1808484b8, Custom2DColors).
  - 0x180847d60 stores `0xfff05028` at `[rdx+0x48]` (0x180847dd7) and `0xffffc878` at `[rdx+0x4c]` (0x180847de4).
  - Settings + 0x16c = (+0x120) + 0x4c, the NavMeshWireframe slot (the loader's names: TOOLBAR.md).
- **Which sets draw**: the draw mode 0x182504664, the solid toggle 0x182504661 and the extra-sets toggle 0x182504660
  are .data bytes, all 0 at start (read-memory), and only change through FUN_180b30f50 / FUN_180b30fe0.
  - With mode 0: the areas +0x438 draw in layer 0x13 (toggle 61 clear).
  - The edge set +0x4b8 draws in render mode 3 with the settings colour and width 1.0 (FUN_180b9b590(set, colour,
    1.0f, 0xff)).
  - The sets +0x478 / +0x4f8 / +0x538 (the last in white, width 0) draw only with toggle 60.
  - Corrected 2026-12-16 (nav-wp1-draw, OVERLAYS_NAV_DETAIL.md §2.3): the 1.0 is the OverrideColorFactor weight, not
    a width; every line draw sets width 2.0; +0x478 and +0x4f8 need toggle 60, +0x538 (white, factor 0) always draws.

### What changed

- `config/hammer-colors.ts`: the shared table gains `navMeshSolid` (slot 0x48) and `navMeshWireframe` (slot 0x4c).
- `types/colors.ts`: the two fields.
- `features/nav/nav-mesh.ts`: `NAV_WIREFRAME` is read from that slot instead of a literal. The values are unchanged
  (120, 200, 255), so nothing draws differently.
- Test: `nav.test.ts`.
- Perf: a module constant, read once.

## Independent check, 2026-12-24

Branch recheck-g21. Every row was read again by a second person against hammer.dll 20261112; the addresses are the ones that
person read in this check. "Not read" names what the row cites and this check did not open.

| row | verdict | read |
| --- | --- | --- |
| 1 class combo recent list | holds | 0x18029f500, 0x1801b9830, 0x1801b9700, jump table 0x1801b9dfc, parts of 0x18027ece0 and 0x1801da470. The scan for writers of +0x78 was not repeated |
| 2 decal box picking | holds | 0x1807f1430, 0x18141cf60, 0x18140eba0, 0x18141ca40, 0x18141e240, 0x18141d1d0, 0x18016e4d0, 0x18016b370, 0x18143cad0 (first part) |
| 3 nav mesh edge colour | holds | 0x180b2a010, 0x180847530, 0x180847d60 (slot 0x4c = 0xffffc878) |
