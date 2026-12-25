# Hammer UI shell: menus, toolbars, docks, status bar, viewport panes

Build: hammer.dll 20261124, image base 0x180000000 (see `docs/REVERSING.md`). Static analysis only:
ReVa decompiles on :8081 plus PE disassembly (`hdis.py`, `disasm.py`, `strwho.py`).
Machine-readable result: `docs/data/ui_layout.json`. Names: `tools/re/names/manual_ui.json`.

Tags: **[D]** = read in the decompile/disassembly of that code; **[T]** = read from a data table in the
binary; **[I]** = inferred from context.

## 0. Mechanisms that everything below uses

**Command actions [D].** Almost every menu item and button is a `CQBindableCommandAction`. The constructor
is `0x18130af80(action, parent, IBindTarget*, cmdHash, label, textMode)`. It registers with the input bind
manager and calls `UpdateText` (`0x181312ff0`), which looks up the shortcut for `(target, hash)`:

- textMode 1: text = `label + "\t" + shortcut` (menus);
- textMode 2: text = label (toolbar buttons: the label shows as icon text);
- textMode 3: empty text (icon only);
- the tooltip is always set, by `0x18130ee50`, which appends `" ["`...`"]"` with the shortcut;
- with no target the text becomes `NO COMMAND TARGET`.

`cmdHash` is MurmurHash2 of the **lower-cased** command name, seed 0x31415926. The inlined hash
`0x1800a62e0` lower-cases each byte. Every hash in this document was resolved against `bindings.json`
and `hammer_commands.json`. A few names those files lack were recovered by hashing every identifier string
in the PE: `LoadVisClusters`, `LoadMapInEngine`, `CreateTestNode`, `ToggleLPVSampleVis`, `LockWorkplane`,
`3D_HighContrastLighting`, `3D_DirectLightingOnly`, `3D_IndirectLightingOnly`,
`3D_DirectPlusAmbientLighting` and `3D_TagVis`.

**Bind targets [D].** Two targets are used:

- `g_pHammerApp+0x30` is the HammerApp context.
- `g_pHammerApp+0x238` is the `CBindTargetProxy` that follows the active session, i.e. the
  HammerEditorSession context.

The menu helper `0x1801d02b0(menu, hash, label, bCheckable)` always uses the session proxy. Toolbar tables
carry a 0/1 field that picks app or session. Pane menus bind to the `CQHammerPaneContainer` itself
(context `PaneContainer`).

**Game feature gating [D].** `HammerGameSettings_IsFeatureEnabled` (`0x18097d780`) decides whether an
item exists:

```
mask & 1 -> true                                     (always)
id >= 2 && (mask & (1 << (id+9))) -> false           (exclude a game)
mask & 0x1ff -> (mask >> id) & 1                     (only these games)
else true
```

The id is game settings `+0x994`. `HammerGameSettings_LoadFromGameInfo` sets it from gameinfo
`Hammer.GameFeatureSet`, matched against the table at `0x18177bc00` [T]:

| id | name |
|---|---|
| 0 | Generic |
| 1 | Generic Internal |
| 2 | Dota |
| 3 | HalfLife |
| 4 | Left4Dead |
| 5 | RPG |
| 6 | Citadel |
| 7 | CounterStrike |
| 8 | Tf |

`csgo/gameinfo.gi` has `"GameFeatureSet" "CounterStrike"`, so CS2 runs with **id 7**. The masks that
occur in the UI code mean:

| mask | meaning | in CS2 |
|---|---|---|
| 0x2 | Generic Internal only | no |
| 0x4 | Dota only | no |
| 0x8 | HalfLife only | no |
| 0x40 | Citadel only | no |
| 0x80 | CounterStrike only | yes |
| 0xd8 | HL, L4D, Citadel, CS | yes |
| 0x800 | every game except Dota | yes |

`Plat_IsRunningOnCustomerMachine` is called for mask bit 1, but its result is discarded [D 0x18097d799].
Other gates read gameinfo `Hammer` keys directly:

| gate | key / field | CS2 value |
|---|---|---|
| `0x18097caf0` | UsesBakedLighting (+0x9ad) | 1 |
| `0x18097c8c0` | SteamAudioEnabled (+0x9c6) | 1 |
| `0x18097c260` | BakeOnlyCubemaps (+0x9cc) | unset, so 0 |
| `0x18097c340` | LatticeDeformerEnabled && ComputeShaderSkinning (+0x9e0) | both 1 |
| SupportsDisplacementMapping (+0x9d9) | | unset |
| tile helpers `0x18097c9e0`, `0x18097c950`, `0x18097cb10`, `0x18097c8e0` | | false for id 7 |

The `cs2` field in the JSON records the outcome of these gates: true, false, or `runtime` when it depends
on hardware or config.

**Icons [T].** Paths are `game:tools/images/...`, which is `game/core/tools/images/...` in the install
(spot-checked: the files exist). Every table adds the plain png as `QIcon::Off` and the `_activated` png
as `QIcon::On`, both Normal mode.

## 1. Main window and menu bar

`CQHammerMainWnd::SetupUi` (vf48, `0x1801cd120`) does the following, in order [D]:

1. `resize(1580, 900)`.
2. Creates the 11 dock widgets (§3).
3. Creates the toolbars: tools bar `+0x538`, select-mode `+0x560`, editing `+0x568`, view `+0x570`.
4. Creates two hidden popups: the Object Property Popup (`+0x5f0`, `0x1801d8690`) and `+0x5f8`
   (`0x1801f6e00`).
5. Calls `ApplyDefaultLayout` (`0x1801ce450`).
6. Sets the `CQHammerStatusBar` (`+0x578`).
7. Sets the central widget `CQMdiArea` (`+0x5e8`).
8. `menuBar()->addMenu(mdi->windowMenu)`.
9. `CreateMenus` (`0x1801ceee0`) and the seven `Build*Menu` functions.
10. Registers the window with the bind manager, with the session proxy as target.

**Menu bar order [D].** Window is added first. `CreateMenus` then inserts each menu *before* the Window
action, and Help is appended last. In CS2 the bar reads:

**File, Edit, Map, View, Tools, Prefabs, Preview Baked Lighting, Steam Audio, Window, Help**

Tiles is absent in CS2 (its gate is `0x18097c9e0 || 0x18097c950`, which is false for id 7).

Every menu except File, Window and Help is built once at startup. Its `aboutToShow` is connected to an
`Update*Menu()` slot, reached through CQHammerMainWnd's `qt_static_metacall` (20261112: `0x180078c50`,
22 methods; qt_metacall vf2 `0x1800792b0`). Case 2 is **UpdateEditMenu** (`0x1801d0d30`, traced, below);
cases 3-5 and 8/10 call `0x1801d18c0`, `0x1801d2d10`, `0x1801d3500`, `0x1801d53a0`, `0x1801d56e0` (not
yet read). File's `aboutToShow` is vf53 `0x1801ced40` (traced, below).

| menu | built by | items in CS2 (excluding separators; submenu headers count as 1) | notes |
|---|---|---|---|
| File | `0x18148bd70` → `CQBaseEditorWnd::BuildFileMenu 0x18148cf60` + `CQHammerMainWnd::BuildFileMenu 0x1801ce830` | 17 top-level (incl. &Recent Files and runtime &Version Control submenus) | the Hammer override *inserts* items: New From Template before &Open; Save Copy As Text and Save Active Prefab before &Close; Import File..., Export File..., Export Selected..., Reload .FGD Files and &Build map... before E&xit, with separators before &Build map and E&xit. "Asset" submenu suppressed (slot 56 `0x18009db60` returns 0). "&Version Control" (Add / Check Out / Check In... / Check In All... / Status..., `0x18148de30`) only when version control is available (runtime). Recent Files is rebuilt by vf54 `0x18148d930`: `&%1 - %2` per file or `<No recent files>`, then Clear Recent File List |
| Edit | `0x1801d03a0` | 17 | Undo/Redo/Repeat/Find/Cut/Copy/... via session; Disable Undo/Redo and Replace... via app |
| Map | `0x1801d11b0` | 11 | Map &Variables / Map Relays carry icons `hammer/map_variables_tab.png` / `hammer/map_relays_tab.png` |
| View | `0x1801d1ae0` | 28 top-level (incl. Toolbars submenu of 16) | Water Planes is HL-only (mask 8). Take Large Screenshot... is mask 0x800 (shown) |
| Tools | `0x1801d4260` | 21 top-level (incl. Deformer Creation Axis submenu of 7) | the deformer block depends on +0x9e0 (shown in CS2). Create Test Node / Create IsoSurface need mask 2 **and** a command-line switch (hashes 0x11207c9d / 0xe6f73aa1): hidden. Ends with &Options... (`ShowOptions()`) |
| Prefabs | `0x1801d3160` | 5 top-level (incl. Collapse prefabs submenu of 2) | Display Prefabs is checkable |
| Preview Baked Lighting | `0x1801d3cd0` | 7 | with BakeOnlyCubemaps the lighting items vanish and the Clear items are relabelled "Clear All Cubemaps" / "Clear Selected Cubemaps". What the items do: LIGHTS.md §15.5 |
| Steam Audio | inline in `0x1801ceee0` | 9 | Preview Scene is checkable |
| Window | `CQMdiArea` ctor `0x1813157e0`, rebuilt every time by `BuildWindowMenu 0x1813161a0` | 5 + one per session | Tabbed Mode (checkable), Cascade/Tile, Close All, `&%1 %2` per subwindow, &Windows... (CQMdiWindowsList) |
| Help | `0x18148c1e0` + insert in `0x1801ceee0` | 4 | Show &Key Bindings... (`ShowKeyBindings()`), &Help... (`OnDevHelp()`), About &Qt, &About |

**File and Edit item state [D]** (addresses build 20261112, the Ghidra project's build). File:
`CQBaseEditorWnd::vf53` `0x18148f2c0` enables Reload From Disk, Save, Save As and Close when a session
exists, &Recent Files while the MRU list (app +0x98, count +0xa0) is not empty, and &Version Control when
`0x181480200`; `CQHammerMainWnd::vf53` then enables Save Copy As Text, Import File..., Export File... and
&Build map... with a session, Export Selected... when the selection is not empty (`0x18089fca0`), and
Save Active Prefab when there is an active prefab (`0x180885620`) whose vf 0x108 is true. New, New From
Template, Open and Reload .FGD Files stay enabled. Hammer's action fields: +0x128 New From Template,
+0x110 Save Copy As Text, +0x118 Save Active Prefab, +0xf8 Import, +0x100 Export, +0x108 Export Selected,
+0x120 Reload .FGD Files, +0xf0 Build map (insertion order in `0x1801ce830`).

Edit (`UpdateEditMenu` `0x1801d0d30`; action fields +0x138 Undo ... +0x1b8 Insert New Image Plane in
menu order):
- Undo / Redo: text `&Undo: %s` / `&Redo: %s` with the newest group's description and enabled when the
  history has one, else "Undo" / "Redo", disabled.
- Disable Undo/Redo: text `&Enable Undo/Redo` while app +0x2c0 is false (its initial value), else
  "Disable Undo/Redo"; enabled with a session. `Cmd_ToggleDisableUndoRedo` `0x1801235a0` flips +0x2c0 and
  passes it to `CMapDoc::SetUndoDisabled` `0x180891bd0`, which calls `CUndoHistory::SetEnabled(flag)` on
  the root's and every prefab's histories (disabling destroys the stored groups).
- Repeat Command: the session's Command History (+0x170 count / +0x178 items, 100 deep,
  `0x18014a700`) is walked from newest to oldest, and the walk **stops** at the first repeatable entry
  (vf3 false). The text is `Repeat command: %s` with that entry's name, enabled; with none it is
  "Repeat Command", disabled. So the label names the command `RepeatCommand` `0x180148c80` runs (session
  +0x168 set meanwhile). This corrects an earlier note here that said the label named the oldest entry.
  - Entries are of five kinds: `CHammerBindableCommand`, `CPasteSpecialCommand`,
    `CHammerSelectionModeCommand` and the two gizmo commands.
  - Bound commands are recorded by the session's IBindableCommandListener `0x18014aa60` when the
    descriptor entry flags +0x2c have bit 0; bit 1 means not repeatable.
  - Full write-up: [REPEAT_COMMAND.md](REPEAT_COMMAND.md).
- Cut, Copy, Delete Selected: a session, a non-empty selection and `0x1808a00f0`.
- Paste, Paste Special...: the clipboard is not empty (`0x1809f2520`).
- Move Props to World: `0x18013a120` finds at least one convertible prop.
- Find entities..., Replace..., Clear Selection, Select All, Invert Selection, Select Parent, Insert New
  Image Plane: a session.

**File and Edit handlers [D]** (20261112): FileNew `0x181481460` (default name `untitled_%d` from
`0x181480840`, a global counter skipping names in use; InitNew appends `.vmap`), FileOpen `0x1814814b0`
("Open", filter app +0x48), FileReload `0x181481a60` (its message texts are quoted in `web/src/core/session.ts`),
FileSave `0x181481a70`, FileSaveAs `0x181481c10` -> `0x1814831d0`, SaveAsText `0x180125220` ("Save Map",
"Text File (*.vmap.txt);;", keyvalues2), FileClose `0x181481410` -> `0x1814804b0` (asks
`CBaseEditorSession::vf1` `0x18149ad30`: "Save changes?" / `<br>The file:<pre>"%1"</pre>has unsaved
changes. Save them?`, Yes/No/Cancel, default Yes), NewMapFromTemplate `0x180125030` ("Select Template",
"Template map files (*.vmap)"), ImportFile `0x180125590`, ExportFile/ExportSelected `0x1801258b0`,
ReloadFGDFiles `0x180124b80`, EditReplace `0x180124770` (modeless dialog `0x180243a30`: Find what, Replace
with, Whole words only, Case sensitive, Find in: radios Selection / Entire file and the check box Visible objects
only, Find Next, Replace, Replace All, Close; the search FUN_180244710 and its callees are ported 1:1 in
`features/edit/entity-replace.ts`, `entity-replace-walk.ts`, `find-replace.ts` [D 2026-12-16]). Session: Copy/Cut `0x180139360` (copy `0x180139420` also sets the system
clipboard text to "(TODO: Hammer clipboard data on the system clipboard.)"), Paste/PasteSpecial
`0x180139550` (Paste Special dialog `0x1802365f0`), DeleteSelection `0x1801392f0` ("Delete Selection"),
ClearSelection `0x180139120`, SelectAll `0x1801391d0`, InvertSelection `0x180139230`, SelectParent
`0x180139290` (each records its own undo group on the selection set), FindEntities `0x180140720`
("Find Entities" / "Targetname to find:"), MovePropsToWorld `0x18013b040`, InsertNewImagePlane
`0x18014b340` (CImagePlaneNode: `m_ImageFileRelativePath`, `m_flOpacityScale`; its size is the element's `scales`, 256 × 256 × 0
  when made; drawing, box and image formats: `web/src/features/image-plane/`).

**Toolbars submenu (`+0x230`, built in `0x1801ceee0`) [D].** It holds, in order:

1. Default Layout (ResetLayout).
2. Fullscreen Layout (ToggleFullscreenLayout, checkable).
3. Separator.
4. `QDockWidget::toggleViewAction` for Object Properties, Tool Properties, Outliner, Saved Cameras,
   Selection Sets, Auto Vis Groups, Undo History, Command History, Active Material, Cordons, Perf Stats.
5. Separator.
6. Floating Asset Browser and Floating Map View (session OpenAsset/OpenMapViewPaneDockWidget).
7. Separator.
8. Close Floating Windows.

The submenu is the first entry of View. `CreateMenus` also appends separator + Toolbars + separator to the
Window menu, but `BuildWindowMenu` begins with `QMenu::clear()` on every `aboutToShow`, so those entries
never show [D]. The toolbars themselves have no toggle entries.

The full item lists, with labels exactly as in the binary (including `&` mnemonics), bound
`{context, command}`, separators, submenus, checkable state, conditions and icons, are in
`ui_layout.json > menus`.

## 2. Toolbars

All four toolbars are built in `SetupUi` and placed by `ApplyDefaultLayout` [D]:

- `addToolBar(Left, Tools Bar)`;
- `addToolBar(Top, Select Mode Bar)`, `(Top, Editing bar)`, `(Top, View bar)`, in that order.

| field | title / objectName | class | builder | data table | look |
|---|---|---|---|---|---|
| +0x538 | "Hammer Tools Bar" / HammerToolsBar | CQHammerToolsBar | `0x1801f58f0` with list `0x1801f5650` | `0x18227fbf0` 26 x 0x30 | vertical, 32x32 icons, `QToolBar {  border: 0px; }`, exclusive group, all checkable, disabled until a session exists |
| +0x560 | "Hammer Select Mode Bar" / HammerSelectModeBar | CQHammerSelectModeBar | `0x1801f0a90` | `0x18227fab0` 8 x 0x28 | 24x24, TextBesideIcon, label "Select:", exclusive group, disabled initially |
| +0x568 | "Hammer Global Mode Bar" / HammerGlobalModeBar | CQHammerGlobalModeBar | inline + `0x1801c4720` | `0x18227eb00` 15 x 0x30 | 24x24, IconOnly, label "Editing: " |
| +0x570 | "Hammer Global Mode Bar" / HammerGlobalModeBar | CQHammerGlobalViewBar | `0x1801c6760` + `0x1801c7560` | `0x18227edd0` 29 x 0x38 | 24x24, IconOnly, label "View: " |

The view bar really reuses the editing bar's window title and objectName in this build [D].

**Tool palette [T].** The table has 26 rows: 21 buttons and 5 separators. 3 buttons are hidden in CS2, leaving 18. Order:

- Selection Tool, Translate Tool, Rotate Tool, Scale Tool, Pivot Tool. These are the
  ManipulationMode* commands, manipulation modes 0–4.
- Three consecutive separators (exactly as in the table).
- Entity Tool (6), Block Tool (5), Path Tool (29), Polygon Tool (26), Clipping Tool (8), Mirror Tool (16),
  Texture Projection Tool (9), Paint Tool (11), Displacement Tool (13), Mesh Projection Tool (34),
  Physics Tool (28), Place Locator Tool (35), Asset Spray Tool (14). Numbers are tool ids, matching
  `CreateTools` in APP.md.
- Hidden in CS2: Tile Editor (25, `0x18097c950`) and Static Overlay Tool (32, mask 2).
- Separator.
- Vertex Normal Paint (30), hidden in CS2 (`0x18097cb10`).
- Separator.

Labels are exact strings such as "Selection Tool". The label is used as icon text and tooltip.

**Select Mode Bar [T].** "Select:", then:

| button | command | selection mode |
|---|---|---|
| Vertices | SelectionModeVertices | 3 |
| Edges | SelectionModeEdges | 4 |
| Faces | SelectionModeFaces | 5 |
| Meshes | SelectionModeMeshes | 2 |
| Objects | SelectionModeObjects | 1 |
| Groups | SelectionModeGroups | 0 |
| Navigation | SelectionModeNav | 6 (mask 0xd8, shown) |

The selection-mode numbers agree with the mode→tool table in APP.md. Icons are
`hammer/selection_mode_*.png`.

**Editing bar [T + D].** In order:

- "Editing: "
- Use world space axes for gizmo
- Use selection's local space axes for gizmo (these first two are in their own exclusive group, set up in
  `0x1801c57a0`)
- Pick workplane from objects and surfaces
- Reset the workplane
- Lock the workplane
- Enable Transform Pins
- separator
- Texture lock
- Texture lock scale
- Texture lock component manipulations
- **UV Set:** QPushButton with a menu: All / UV1 / UV2 (SetEditUVSet_ALL/UV1/UV2). The button and a
  separator are inserted before id 10.
- separator
- Enable lasso select through
- Enable lasso select partial intersection
- Enable backface selection
- separator
- Run map (BuildMap)

**View bar [T + D].** In order:

- "View: "
- Show helpers
- Show editor only objects
- Show tools materials
- Force all lights on (mask 0x800)
- Vis preview
- **Show collision models** (bindable tool button, 32x32, inserted before id 4)
- Toggle selection overlay
- Gray out objects outside instance
- Toggle displacement mapping (hidden: SupportsDisplacementMapping not set)
- Toggle mesh subdivision
- Hidden: Toggle mesh tiles in 3D views / in 2D views
- Toggle model animation
- Restart particles
- Toggle particles
- Hidden (Dota): Toggle grid navigation preview
- Toggle grass / detail props
- Toggle LPV sample grid
- Toggle Light Overlap
- Toggle Overlay Shapes
- Toggle Nav Always Visible
- Toggle Nav Markup
- Hidden (Dota): Lock Lighting Preview
- two separators
- Toggle Cordoning
- Set Cordons Visible
- Create New Cordon
- two separators
- Show fog entity far Z
- **Cycle View Distance** (icon from the current distance, fallback `hammer/view_distance_other.png`)
- **Tonemap Scale: Auto** push button, shown unless the app config KV `tonemapping` is 0

The bar also owns a QFrame with the "Enclosed Mesh Debug" checkbox. It is not added to the toolbar in the
constructor. **[gap]** Where it is shown was not traced.

## 3. Dock panes and the default layout

All dock widgets are created in `SetupUi` and parented to the main window. Each connects
`dockLocationChanged` → `MarkSettingsDirty()` [D].

| field | title | objectName | class | ctor |
|---|---|---|---|---|
| +0x540 | Tool Properties | ToolPropertyBar | CQToolPropertyBar (QScrollArea, min width 300) | inline |
| +0x548 | Selection Sets | SelectionSetEditorDockWidget | CQSelectionSetEditorDockWidget / CQSelectionSetEditor | `0x1801cc900` |
| +0x550 | Auto Vis Groups | AutoVisGroupDockWidget | CQAutoVisGroupDockWidget | inline |
| +0x558 | Cordons | CordonEditorDockWidget | CQCordonEditorDockWidget / CQCordonEditor | inline |
| +0x598 | Object Properties | HammerObjectPropertyDockWidget | CQHammerObjectPropertyDockWidget | `0x1801d7f70` |
| +0x5a0 | Undo History | HammerUndoHistoryyDockWidget (sic) | CQHammerUndoHistoryDockWidget | `0x1801f6680` |
| +0x5a8 | Command History | CommandHistoryDockWidget | CQCommandHistoryDockWidget / CQCommandHistoryWidget | `0x1801cc700` (ported: COMMAND_HISTORY.md) |
| +0x5b0 | Active Material | HammerActiveMaterialDockWidget | CQHammerActiveMaterialDockWidget | `0x1801bd110` |
| +0x5b8 | Perf Stats | HammerPerfDockWidget | CQHammerPerfDockWidget | `0x1801efcf0` |
| +0x5c0 | Outliner | HammerMapOutlineDockWidget | CQOutlinerDockWidget | inline |
| +0x5c8 | Saved Cameras | HammerSavedCamerasDockWidget | CQSavedCameraDockWidget | inline |

There is no "Asset Browser" dock. The asset browser is a **viewport pane type** (§4), and it can also be
floated with Floating Asset Browser.

**Default layout is built in code** by `ApplyDefaultLayout` (`0x1801ce450`) [D]:

```
Left : Tool Properties
       Active Material                                   (split vertical)
Right: [Auto Vis Groups | Cordons*]  [Command History* | Undo History | Outliner | Saved Cameras]
       [Selection Sets]
       [Object Properties | Perf Stats*]                 (spans both columns)
* hidden after tabify
```

Qt's `QDockAreaLayoutInfo::split` inserts a sibling when the orientation matches and otherwise nests a
new split in that one item's slot. Object Properties is split below Auto Vis first, so the later
Horizontal split (Command History) and Vertical split (Selection Sets) of Auto Vis nest inside the top
item: Object Properties spans the whole right area under both columns (verified 20261124 disassembly).

The calls, in order:

1. `addDockWidget(Left, ToolProps)`, `split(ToolProps, ActiveMaterial, Vertical)`.
2. `addDockWidget(Right, AutoVis)`, `split(AutoVis, ObjProps, V)`, `split(AutoVis, CmdHistory, Horizontal)`,
   `split(AutoVis, SelSets, V)`.
3. `tabify(CmdHistory, Undo)`, `tabify(Undo, Outliner)`, `tabify(Outliner, SavedCams)`,
   `tabify(AutoVis, Cordons)`, `tabify(ObjProps, Perf)`.
4. Hide CmdHistory, Cordons and Perf. Close floating pane docks (`0x1801ce750`).
5. Add the toolbars.

**Which tab is in front.** `QDockAreaLayoutInfo::tab` makes the added dock the current tab, so Saved
Cameras is in front (Cordons and Perf Stats are raised and then hidden, leaving Auto Vis and Object Properties). The saved
state normally overrides this anyway.

**Default Layout and saved settings [D].** `CQBaseEditorWnd::RestoreSettings` (`0x18148e170`) first stores
`saveState()` of this code-built layout in `+0xe8`, then restores the user's `geometry`, `state` and
`floating` settings. Default Layout (`Cmd_ResetLayout 0x1801233c0`) re-runs `ApplyDefaultLayout`, then
`restoreState(+0xe8)` (`0x18148e120`). The Hammer override (`0x1801ce0a0`) also restores
`PaneDockWidgets` (floating panes) and `MdiArea.tabbedMode`. No layout file ships with the game: only
keybinding files exist under `core/tools`.

## 4. Status bar and viewport panes

### Status bar

`CQHammerStatusBar` ctor is `0x1801f30d0` [D]. Every field is an `addPermanentWidget`, in this order:

1. `+0x60` prompt label (stretch 1). Fed by `EventStatusBarPrompt_t` (`0x1801f4140`): the text is
   replaced by priority, expires after 10 s, and level 4 calls beep.
2. `+0x70` 250x32 plain-text label: the selection description, or the active tool's `GetStatusText`
   (`0x1801f4f30`).
3. `+0x78` 100x32 label: hovered-view cursor `xy@% 4d, % 4d` / `xz@...` / `yz@...`, with
   `   [dist: %.1f]` added in 3D views (`0x1801f48b0`).
4. `+0x80` (min 200): selection bounds ` %dw %dl %dh @(%.0f %.0f %.0f)`.
5. `+0x88` (min 100): gizmo readout ` Length: ` / ` Angle: ` / ` Scale: ` with Red/Green/Blue values.
6. `+0x90` (min 60): `%i fps`.
7. Grid group (min 240):
   - "Grid:";
   - a combo with **0.125, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512** (table `0x181e115b0`,
     `QString::number(v,'g')`);
   - "Snap:";
   - a 16px toolbar: Enable Snapping (ToggleSnapping), Grid Snapping (ToggleSnapToGrid), Vertex Snapping
     (ToggleSnapToVertices), Rotation Snapping (ToggleSnapRotation), all checkable, icons
     `hammer/toggle_snap*.png`.
8. Angle group (min 100): "Angle:" and a combo with **0.25°, 0.5°, 1°, 5°, 5.625°, 11.25°, 15°, 22.5°,
   30°, 45°, 90°** (`0x181761f80`, `"%1%2"` with U+00B0, 11 visible).

Both combos are plain `QComboBox`es (QComboBox vftable, no subclass, no event filter, no focus-policy
change in the ctor, 20261112 `0x1801f30d0`), so Qt's default wheel handling applies: hovering a combo
and turning the wheel steps its selection, up = previous entry, down = next, one entry per event,
clamped, and the change fires `currentIndexChanged` -> `OnGridComboChanged()` / `OnSnapAngleComboChanged()`
like a pick from the list [D for the widgets; the wheel behaviour is Qt's]. Port: `web/src/hooks/use-wheel-step.ts`
(also used by the browser-only Autosave combo, marked custom there). The Snap toolbar's buttons take no
wheel input.

The combos are disabled while no session is active. `Update` (`0x1801f4c00`) runs every frame from the
main-window frame function `0x1801d63d0`.

### Active view frame [D]

Addresses are 20261124; decompiled in Ghidra on 20261112, where these functions are byte-identical (the
20261112 address is given in brackets where it differs).

Each map view's HUD (`CMapViewHUD`, an IToolRenderCallbacks made in `CMapView::Init 0x18016df20`, view at
HUD+0x70) runs a screen-space step (`0x18016b520`) that draws a red frame with `0x181410fa0`
[`0x181410fb0`] `(ctx, min, max, colour)`: `(3,3)-(w-3,h-3)` and `(4,4)-(w-4,h-4)`, colour `0xff0000ff`
(opaque red), so a 2 px red frame inset 3 px (`0x18016b694`). The view draws it when:

1. its IToolRenderableViewHost slot 3 (`0x18016b360`, `view+0x80 != 0`) is true. [2026-12-11: the ~40 callers of
   SetActiveView are tool panel setters that re-activate the MRU head (bevel / bridge / arc / extrude / overlay /
   mesh projection …), `CQMapView vf37` (drop), the asset drag-place `0x18017faa0`, `Cmd_ToggleSingleView` and GPU
   test hooks; no hover, click or mouse capture calls it. `Cmd_CycleViews_etc 0x18013fd90` targets the first view with
   +0x80 set and does nothing without one.] The ctor
   (`0x18016d3b0`) zeroes +0x80; its only writer is **CMapViewMgr::SetActiveView `0x180182270`**(mgr, view, on)
   (20261112, read 2026-12-06, TOOLBAR.md Appendix G §5), which sets it on that view and clears it on the others,
   called from tool mouse handlers, the drop (`CQMapView` vf37), ToggleSingleView and others; or
2. the manager's `+0x168` is non-zero and the view is the manager's designated view. `+0x168` counts the Saved
   Cameras panels that hold focus (FUN_1802420f0 / 0x18023f940, SAVED_CAMERAS.md §9; its only reader is this
   step, 0x18016b5c5) [D 2026-12-11; was gap: what it counts]. The designated view is
   the first entry of `+0x40/+0x48`. `CMapViewMgr::CreateView 0x180181fb0` appends every new view to both
   `+0x58/+0x60` and `+0x40/+0x48`; the only removal is the pane container re-attaching to another manager
   (`0x1801d77d0`, memmove and count-1, then a new CreateView at the end). SetActiveView with `on` moves the
   view to the front, so `+0x40/+0x48` is in most-recently-activated order and its first entry is the last view
   made active (before any activation, slot 0: pane containers create theirs in `0x1801d6b40`). [Correction
   2026-12-06: this said "nothing reorders it".]
   Only an empty list or a null first entry falls back to a scan of `+0x58/+0x60`: the first visible 3D
   view (type > 2, `+0xd8` set, non-zero size) whose render mode `+0x88` is **not** 9, else the first
   visible 3D view in mode 9, else the first 3D view that is not visible.

The manager's hot view (`+0x38`) is **not** read by the frame. Hovering, right-clicking or a camera drag
in another view never moves it.

**What the hot view is.** Only mouse capture sets it. CMapView's IBindTarget (vtable `0x181dfd6d0`)
slot 2 `0x180179310` writes `mgr+0x38 = view`; slot 3 `0x180179320` writes `mgr+0x38 = 0`. Their only
caller is the bind manager's `0x18130c9e0` [`0x18130c9f0`] `(mgr, QWidget*, on)`, which runs slot 2 (on)
or slot 3 (off) on each bind target registered for that widget that is still in the active list
(`0x18130fdd0` [`0x18130fde0`] on `mgr+0x68`). It is called from:
- `CQInputBindManager::StartActiveCommand 0x18130d8f0` [`0x18130d900`], phase 0 of a command whose
  descriptor flags (`+0x28`) have bit 0 ("Begin mouse capture [%i]: %s"): on the first push onto the capture
  stack (`mgr+0x110/+0x118`) it sets the Qt::BlankCursor (10) override when bit 1 is set, stores capture
  mode `+0x144` (1 for bit 2, 2 for bit 3), then calls it with on=1. Phase 6 calls `0x18130d470`;
- `0x18130d470` [`0x18130d480`] (end capture): pops; when the stack is empty calls it with on=0 and
  restores the cursor;
- `0x18130cef0` [`0x18130cf00`]: the same teardown when the captured widget has become hidden.

`CQInputBindManager::BeginCommand` (`0x18130c810` [`0x18130c820`]) starts a command with phase 0 unless
`0x1813126f0` [`0x181312700`] suppresses it: a command whose descriptor `+0x30 != 1` and vf1(2) is true is
suppressed while another such command is active. MapView/ShowContextMenu and Camera/MouseControlCamera2D are
both bound to RMouse in a 2D view, so a right-click begins the camera capture on press and ends it on
release; that changes `mgr+0x38` but not the frame.

**What the hot view does.** `CMapViewMgr::PaintViews 0x180183720` (not forced): when the hot view is
visible, sized and dirty (camera moved `0x181442460(view+0x4b0)`, `+0x512`, or `+0xa0` camera-active), it
paints the hot view plus every other visible view with `+0xa0` set, and stops. Otherwise it paints every
visible 3D view and every 2D view that is dirty, and a view with `+0xd6` (context menu request) then runs
`IMapViewWindow vf3` (`CQMapView::ShowContextMenu`).

The same pass also prints "Loading map" (with up to 10 dots) / "Map not loaded" / "Wrong map loaded" in
red at (10, 15) for game views (`+0x84 == 4`).

### Viewport panes

**Pane container.** Each pane is a `CQHammerPaneContainer` (ctor `0x1801e7ff0`, bind context
`PaneContainer`). Its header is a single **"Pane Type"** QPushButton: 150x21, 10px font, holding a QMenu
whose `aboutToShow` is `UpdatePaneTypeMenu()`.

**Pane menu [T + D].** The first part comes from the table `0x18227f470` (33 x 0x30, `0x1801e9480`).
Each row is `{paneMode, viewType, drawMode, featureMask, hash, label, shortLabel, predicate}`. Rows with
hash 0 receive `MurmurHash2("separator")` (0x4d31b9b0) from the static initialiser at `0x18004bbf0`
[D] and become separators. Rows with hashes 0xb1c46c36, 0xf968fa8d, 0x6b11ae64, 0x3a047633, 0xdc2e8937 and
0xc3b2308b are placeholders where `insertMenu` places a submenu. Each sub-builder compares for its own
hash, which was confirmed in disassembly.

In CS2 the menu reads:

- 2d Top (x/y), 2d Front(y/z), 2d Side(x/z)
- **2D View Shading** ▸ Wireframe, Fullbright
- separator
- 3d Wire, 3d Fullbright, 3d Direct Only, 3d Indirect Only, 3d Direct + Ambient, 3d All Lighting.
  3d High Contrast is Dota-only.
- separator
- 3d Tools Visualization
- **Tools Visualization Mode** ▸ (runtime list)
- separator
- 3d Asset Tag View
- **Asset Tag View Mode** ▸ (runtime)
- separator
- GPU Reference Path Tracer, GPU Path Tracing Options ▸, GPU Preview Lighting, GPU Preview Lighting Debug
  Mode ▸, separator, GPU Ray Tracing Visualization, GPU Ray Tracing Visualization Mode ▸, separator.
  All of these need ray-tracing support (render device vf 0x620; runtime).
- separator
- Game, Asset Browser, Object Properties, Entity I/O. Terrain Graph is hidden by `0x18097c8e0`.
- separator
- Open Floating Window (CreateFloatingCopy)
- RenderDoc Capture, only when RenderDoc is loaded
- separator
- **Wireframe Overlay** ▸ None / With depth / Without depth
- **Display Options** ▸ Draw Shadows, Draw Mesh Edges, Draw Particles, Draw Reflections, Draw Fog,
  Draw Skybox, Draw 3D Skybox (CS only), SSAO, Show Worklight, Highlight Deprecated, Draw Hair,
  Show Shadow Atlas, Show CachedFog Atlas, Show Resolution Gate, Show Grid Of Thirds.
  Dota/Citadel-only options are listed in the JSON.

**Menu build and checks [D, 2026-12-11].** `0x1801e9480` adds a table row only when its feature mask passes, ray
tracing is supported (render device vf 0x620) or the draw mode is not 9, and its predicate passes, so without ray tracing
the GPU rows and their submenus are absent (QMenu collapses the separators left around them). The tail after the table
(ctor `0x1801e7ff0`): separator, Open Floating Window, the RenderDoc block (only with RenderDoc loaded), separator,
"Wireframe Overlay\t" + the F8 binding (`0x1801e9600`, checkable None / With depth / Without depth → view +0xbc), Display
Options. A new view's Display Options (CMapView ctor `0x18016d3b0`, settings loader `0x180848e30`): Shadows +0xc8 1, Mesh
Edges +0xd1 = DrawMeshEdges 0, Particles +0xc9 1, Reflections +0xcd 1, Fog +0xca 1, Skybox +0xcb 1, 3D Skybox +0xcc 1,
SSAO +0xc0 = EnableSSAO 0, Worklight +0xc5 0, Highlight Deprecated +0xce 1, Hair +0xd2 1, Shadow Atlas +0xd3 0, CachedFog
Atlas +0xd4 0, Resolution Gate +0xc6 0, Grid Of Thirds +0xc7 0.

**What each Display Option does [D, 2026-12-24]** (handlers 0x1801edeb0..0x1801ee270 flip the active pane's view byte):

- **Draw Shadows** (F10): LIGHTS.md §4. **Draw Particles**: the view build 0x180184810 (at 0x180184cdb) gives the view the
  AllViewsParticles world (0x181442420, where CParticlesLibHost_MapDocLib vf19 0x180b81ce0 makes the systems) only for view
  type 3 with +0xc9 that does not draw wireframe (vf 0x20 0x18016b370 at 0x180184cbe). So 2D views and 3d Wire draw no
  particles at all (`ViewParticles.tsx`).
- **Highlight Deprecated**: client 0x181204b40 copies the attribute to `g_bHighlightDeprecated` while ToolsVisMode ≤ 1; 27
  CS2 pixel shaders read it. The setting HighlightDeprecated is a new view's value.
- **Draw Hair** (`renderhair` 0x3b0db299), **SSAO** (`renderssao` 0xd5333930, and 0xce9ccc93): no CS2 pipeline code and no CS2
  shader reads them (`renderssao`: only ForwardLightSetup, scenesystem 0x1800babc0, which the CSGO pipeline does not run).
  Only the check mark changes; EnableSSAO is saved as a new view's value.
- **Show Resolution Gate** 0x18016bca0 and **Show Grid Of Thirds** 0x18016bfe0, drawn by the screen pass 0x18016b520:
  `composition-guides.ts`. The gate is the setting ResolutionGate (0x18016ba90: "W x H", "a : b" or a ratio).
- **Show Worklight** (+0xc5, 0x180176c20, 3D views only): the light record 0x1804a3ce0 of type 3 (spot) 128 units behind the
  camera, brightness 1000, range 32000, cone 60 / 60, casting shadows; it puts the fullbright modes on the lit programs.
  Port: `map-lights/worklight.ts`, `lib/lights/spot-light-desc.ts` (checked against the dll run in unicorn).
- **Show Shadow Atlas** (+0xd3) and **Show CachedFog Atlas** (+0xd4), scenesystem 20261124 0x1801b8f70: the atlas square
  with the allocator tree (0x1801c8d10), one hashed colour per rect and the manager's counters: `lib/lights/
  shadow-atlas-overlay.ts`. The fog square never shows in CS2: 0x1801c2630 makes that atlas only with gameinfo
  FogCachedShadowAtlasWidth / Height / TileSize, whose default is 0 and which no CS2 gameinfo sets. [Browser-only: the
  views share one atlas, so the square shows every view's rects, and a serial stands for the light's address in the hash.]
- **Draw 3D Skybox** (+0xcc): SKYBOX.md §6. It needs a layer the port lacks. **Reflections** (+0xcd): the environment maps, ported (LIGHTS.md §14).
- **Lighting Only** (+0xc1) is not in CS2's menu; client 0x181204b40 turns it into `g_bLightingOnly`, which no csgo or core
  shader has. **HammerApp/ToggleFog** 0x1801237d0 flips the setting FogEnabled (+0xf9), which nothing else reads.

**Render-mode attributes [D, `0x1801773f0` lines 70-88, 2026-12-11].** Modes 1 and 2 and **5 (Direct + Ambient)** always
take the fullbright block (ToolsVisMode 1, 0xff90c40e = (1,1,1,1), worklight off); modes 3, 4, 6 take it only with
"Render unlit maps as fullbright" on and no light in the map; 7 and 8 never. Mode 5 differs from 3d Fullbright only by
0xd32ae2c4 = 1 and `directlighting` 1 (fog: mode > 2 and != 5). Mode 8 sets ToolsVisMode 0x3c and "FLAT_OVERLAY_COLOR"
on 0xb7e0208c. Mode 0 zeroes every lighting attribute, rendersky and renderdecals. The 3D clear is ClearColor
0x3bd56002 = (0, 0, 0, 1). The HUD step `0x18016b520` draws only the active frame, the game view's "Loading map" text
and, while the camera is dragged (view +0x512), a crosshair at (int(w/2)+0.5, int(h/2)+0.5): black c±4..c±8, white
c..c±4; there is no view-type label.

**View types and render modes.**

- View type: 0 Top, 1 Front, 2 Side, 3 = 3D, 4 = Game.
- 3D draw modes (exact long / short labels):

  | draw mode | long label | short label |
  |---|---|---|
  | 0 | 3d Wire | Wireframe |
  | 1 | 3d Fullbright | Fullbright |
  | 2 | 3d High Contrast | High Contrast |
  | 3 | 3d Direct Only | Direct |
  | 4 | 3d Indirect Only | Indirect |
  | 5 | 3d Direct + Ambient | Direct + |
  | 6 | 3d All Lighting | All Lighting |
  | 7 | 3d Tools Visualization | Tools Visualization |
  | 8 | 3d Asset Tag View | Asset Tag View |
  | 9 | GPU modes | |

- The commands are the PaneContainer ones: 2D_Top ... 3D_AllLighting, 3D_ToolsVis, 3D_TagVis,
  Rtx_*, EngineView, AssetView, ObjectProperties, EntityIO, TerrainGraph.
- Pane modes: PANE_MODE_MAP_VIEW, ASSET_VIEW, OBJECT_PROPERTY, ENTITY_IO, TERRAIN_GRAPH.
- Every entry and command goes through SetPaneMode `0x1801ecb30` [D]: a 2D type ignores the passed mode and
  uses the pane's 2D View Shading (`+0xcc8`, 0 Wireframe from the ctor); the shading action `0x180079c93` stores
  `+0xcc8` and re-applies it only to a pane showing a 2D view, so the setting survives a switch to 3D. Browser:
  `features/viewport/pane-mode.ts`, `commands/pane-mode-commands.ts` (F2–F7 on the active view's pane;
  3D_HighContrastLighting, EngineView, TerrainGraph and Rtx_* stay unregistered, as the menu disables them).

**Pane windows [D, 20261112, ported 2026-12-24].** `CQHammerPaneDockWidget`: a dock of the main window with one pane container.
- "Floating Map View" / "Floating Asset Browser" (View > Toolbars, `0x180137c60`, arg 0 / 1): a 3D Fullbright view / the Asset
  Browser. "Open Floating Window" (`0x1801ec2a0`): a copy of the pane's mode, view type and render mode; a 2D copy takes the new
  container's own shading, Wireframe. A window's own pane menu has neither this item nor the separator before it.
- `0x1801d5fb0` makes the dock on the right, 320 wide, then floats it; `0x1801eeb80` makes it 1024 x 768 around the middle of
  the main window. The title is the pane mode's name and follows it (`+0xd10` → `0x1801eec60`).
- "Close Floating Windows" (`0x1801233e0`) and Default Layout delete every one (`0x1801ce750`).
- Another active session (`0x180126000` → `0x1801e9270` → `0x1801d77d0`): the window stays; its CMapView is deleted and a new
  one of the same type and render mode is made in that session, with a new view's camera and options. No session: no view.
- Saved with the window state as "PaneDockWidgets" (`0x1801ce234` → `0x1801ee2a0`; loaded by `0x1801ce10b` → `0x1801ee5a0`).
- They are map views like the frame's: in the MRU, active on SetActiveView, stepped by CycleViews (never "alone":
  `0x1813173a0` returns 4), but ToggleSingleView does nothing for them, and the fullscreen layout keeps them.
- Browser: view indices from 4 (`stores/editor/pane-window-state.ts`), a dockview panel each
  (`features/workspace/pane-windows.ts`, `components/PaneWindow.tsx`). The window opens inside the page.

**Layouts [T + D].** `CQSplittableMdiFrame`: `SetLayout 0x1813186c0`, `ApplyLayout 0x181317c20`,
`ShowLayoutMenu 0x1813187b0` (popup at the cursor). Names and icons come from `0x1821ff150`; the slot
visibility of the 4 pane slots comes from `0x1821ff128`:

| id | layout | slots |
|---|---|---|
| 0 | Single View | 0 |
| 1 | Two-View Horizontal | 0, 2 |
| 2 | Two-View Vertical | 0, 1 |
| 3 | Three-View Primary Right | 0, 1, 2 |
| 4 | Three-View Primary Left | 0, 2, 3 |
| 5 | Three-View Primary Bottom | 0, 1, 2 |
| 6 | Three-View Primary Top | 0, 1, 3 |
| 7 | Four-View Quad | all |

The icons are `qcontrols/split_*.png`.

**Arrangements [D, 20261112 `ApplyLayout 0x181317c30`, read 2026-12-11].** `+0xa4 = -1`, then every slot the table
hides loses its pane (deleted) and a shown slot with none gets `CreatePane` (3D All Lighting). The new pane's CMapView
starts with no per-type camera saves (ctor 0x18016d3b0) and its 3D camera at the root's `defaultcamera` [D 2026-12-16]:
SetViewType 0x18016e650 → FUN_180886bc0 → SetOrigin(position), FUN_181422b90(lookat) (direction normalised, through
the camera frame's transpose, VectorAngles 0x180bfb7f0; pitch > 90 → −360, clamped ±90; yaw fmodf 360); the same for
every new session's views. Port: `lib/vmap/default-camera.ts`, `features/viewport/default-camera.ts`, view-slice
`paneGen`. Each split is a
`CQLinkableSplitter` from `FUN_181317270(frame, out, orientation, sizes, a, b)`: handle width 4, orientation 1 =
Qt::Horizontal (side by side, sizes width/2), 2 = Qt::Vertical (stacked, sizes height/2). Slots 0..3 are frame
`+0x58/+0x60/+0x68/+0x70`.

| id | arrangement |
|---|---|
| 0 | slot 0 alone |
| 1 | H(0 \| 2) |
| 2 | V(0 / 1) |
| 3 | H(V(0 / 1) \| 2) |
| 4 | H(0 \| V(2 / 3)) |
| 5 | V(H(0 \| 2) / 1) |
| 6 | V(0 / H(1 \| 3)) |
| 7 | V(H(0 \| 2) / H(1 \| 3)): 0 top-left, 2 top-right, 1 bottom-left, 3 bottom-right |

`SetLayout 0x1813186d0` (20261124 `0x1813186c0`): `+0x50 = id`, the Layout action's icon, then ApplyLayout. The frame
toolbar (`0x181316dc0`) holds only a "Layout:" label and the "Layout" action (tooltip "Splitter Layout",
ShowModeMenu: 8 icon + label actions at the cursor, no checks). The splitters are non-opaque (`FUN_1813185d0(frame, 0)`
in the ctor `0x1801f1690`): a drag shows a rubber band and resizes on release [browser: live resize].

**Maximized pane: ToggleSingleView (Shift+Z) [D, `Cmd_ToggleSingleView 0x18013f930`].** For each of the session's
frames: when `+0xa4 == -1` (`FUN_181317550`), the slot whose pane is under the mouse (`FUN_1813173d0`,
QWidget::underMouse over the 4 slots), else the slot of the first view with `+0x80` set (`FUN_18013faa0` +
`FUN_1813173a0`); `FUN_181317a60(frame, slot)` hides and reparents the others, puts that pane alone in the box layout,
sets `+0xa4 = slot` and focuses it. When maximized: ApplyLayout (`thunk 0x181317c30`), which restores the layout with
splitters at halves. Then the slot's pane, if it shows a map view, is `SetActiveView(mgr, view, 2)` and focused. The
layout id never changes; choosing a layout un-maximizes. With no pane under the mouse and no `+0x80` view,
`FUN_18013faa0(session, 0)` returns 0 and `FUN_1813173a0(frame, 0)` picks the first slot with a null pane (a slot the
layout hides), which is then maximized empty; a layout showing all four slots has none, so nothing happens [D,
closed G21: [I_CLOSED_G21_VIEWS_PINS.md](I_CLOSED_G21_VIEWS_PINS.md) item 1]. "Shows alone" (`FUN_181317530`, CycleViews' 3D step) is
`+0xa4 != -1 || +0x50 == 0`.

**Fullscreen Layout (Shift+Alt+Z) [D, `CHammerApp::Cmd_ToggleFullscreenLayout 0x180123410`].** Main window `+0x608`
flips. On: `+0x610 = saveState()`, then `setVisible(false)` on the 11 docks (`+0x540 … +0x5c8`) and the 4 toolbars
(`+0x538`, `+0x560`, `+0x568`, `+0x570`); the menu bar, status bar and the MDI area stay. Off: `restoreState(+0x610)`,
then cleared. UpdateViewMenu checks the item by `+0x608`. Saved with the window (CQHammerMainWnd vf51 0x1801d6800:
"fullscreenLayout", "preFullscreenState"; read back by vf50 0x1801d6670), so it survives a restart ([G21 §5](I_CLOSED_G21_MISC.md)).
Browser: `features/workspace/fullscreen-layout.ts`.

**Default session layout [D].** `0x1801f1970` sets layout 6, Three-View Primary Top:

- slot 0 = 3D All Lighting, on top;
- slot 1 = 2d Top, bottom-left;
- slot 3 = Asset Browser, bottom-right;
- the nesting is `vertical[ slot0 | horizontal[ slot1 | slot3 ] ]`, both splits at 1/2.

A newly created pane defaults to 3D All Lighting (`CreatePane 0x1801f1820`: `Cmd_2D_Top_etc(pane, 0, 3, 6)`). Slot 2
has no pane in a new session; a layout that shows it creates one, 3D All Lighting.

## 5. Session / document windows [D]

- **One window per session.** Each open map is a `CQHammerSplitterFrame` (`QMdiSubWindow`, ctor
  `0x1801f1690`; it also owns a `CQHammerInstancePathToolbar`), added to the central `CQMdiArea` by
  `0x1801d5b20`.
- **Placement.** Each new window is offset 30 px from existing ones. Its size is (mdi width / 2,
  mdi height * 3/4). The first one is `showMaximized`.
- **View mode.** The default is QMdiArea's SubWindowView. Window > Tabbed Mode toggles TabbedView
  (`0x181316910`). The choice is saved as `MdiArea.tabbedMode`.
- **Tab options.** hammer.dll never calls `setTabsClosable`, `setTabsMovable` or `setDocumentMode`, so
  tabs use Qt defaults.
- **Switching.** Ctrl+Tab / Ctrl+Shift+Tab (NextSession/PreviousSession) open the session switcher
  `0x18148b480`. The Window menu lists the subwindows as `&N title`.
- **[gap]** The window title format of a subwindow was not traced. The setWindowTitle callers are
  `0x1801d9010`, `0x1801d939b` and `0x1801d946f`.

## Not determinable statically, or not traced

- **`Update*Menu()` slots.** Enable and check state at show time, behind `qt_static_metacall`
  0x180078c50 (slots: 0 UpdateFileMenu, 1 SubWindowActivated, 2 UpdateEditMenu 0x1801d0d30, 3 UpdateMapMenu
  0x1801d18c0, 4 UpdateViewMenu 0x1801d2d10, 5 UpdatePrefabsMenu 0x1801d3500). UpdateEditMenu and
  UpdatePrefabsMenu are ported (`features/menus/menu-state.ts`); the others were not followed.
  UpdatePrefabsMenu [D, Ghidra + disassembly]: Import Prefab (+0x400) enabled with a session; both New Prefab
  items (+0x408/+0x410) with a non-empty selection (selection set vf 0xd8); Collapse Selected (+0x420) when
  0x1808796e0 finds a selected prefab; Collapse All (+0x428) when 0x180879660 finds a CMapPrefab in the world
  tree; Display Prefabs (+0x430) checked = doc+0xac8 (set to 1 by the CMapDoc constructor 0x180876750, so
  checked by default; 0 → filter bit 0x40 hides prefabs).
- **Menu item drawing.** The app style is CQSource2Style (toolframework2 0x180540070): a QProxyStyle over
  QStyleFactory::create("windows") (QCommonStyle fallback) whose drawControl / drawPrimitive are
  QProxyStyle's own, and no QMenu stylesheet is set, so menus draw as QWindowsStyle CE_MenuItem: a check
  column of windowsCheckMarkWidth 12 on every item, text at frame 2 + 12 + hmargin 3 = 17 from the item's
  left, and a checked item's PE_IndicatorMenuCheckMark (a 7x7 tick of 1x3 strokes at item x + 3, centred
  vertically, text colour). Ported in `features/menus/components/MenuBarItem.tsx`.
- **Asset Tag View [D, 2026-12-23].** The list is `hammer_asset_tag_visualizations.txt` (KV3, "GAME", loader `0x180a9db60`:
  name, fallback_color, match_all_rejected_assets, rejected_color, tags {tag, color}). CS2 ships no such file, so the list
  is empty, and `0x1801ed5a0` hides both the "3d Asset Tag View" row and the "Asset Tag View Mode" submenu
  (`setVisible(count > 0)`). The command 3D_TagVis (no key) still sets draw mode 8: with no entry the lookup `0x180a9d980`
  answers 0xffff00ff for every asset (magenta), also the default (1, 0, 1) of the programs' `g_vFlatOverlayColor`.
  With an addon's list each mesh part has its material's colour and each model its asset's (`materials/tag-view-color.ts`).
- **Runtime lists.** Tools Visualization modes and the GPU/RTX submenus come from
  scenesystem or the render device at runtime. RTX availability is hardware-dependent.
- **Version Control submenu.** Depends on P4/VCS availability at runtime.
- **Tonemap button.** Depends on the app config KV `tonemapping`.
- **Command-line gated items.** Create Test Node and Create IsoSurface also need command-line switches
  whose names are only stored as hashes. They are hidden in CS2 anyway, through mask 2.
- **Unplaced widgets.** Where the "Enclosed Mesh Debug" frame and the layout-button action
  (`frame+0x98`) are placed on screen.
- **Front tab after the first start.** Which tab of each tabified group is in front comes from the
  restored settings.

## Tool Properties panels

Machine-readable result: `docs/data/tool_panels.json`, keyed by bind context. Names: `tools/re/names/manual_ui.json`.

### How the dock fills [D]

The Tool Properties dock (`CQToolPropertyBar`, objectName `ToolPropertyBar`) holds a `QScrollArea` at `+0x68`
and remembers the tool whose panel it shows at `+0x70`. `0x1802a1630` subscribes it to the session dispatcher
and to the tool manager:

- **Active tool changes** (`0x1802a1850` and `EventActiveToolChange_t` `0x1802a19a0`):
  1. `takeWidget()`;
  2. the old tool's vf15 `DestroyToolPropertiesPanel(widget)`;
  3. a new empty `QWidget`;
  4. the new tool's vf14 `CreateToolPropertiesPanel(widget)`;
  5. `setWidget`, `show`, and the old widget is deleted.
- **Manipulation mode changes** (`EventManipulationModeChange_t` `0x1802a1ab0`): when the old and new modes differ,
  the same rebuild runs for the current tool. So a panel that reads the manipulation mode in vf14 is re-evaluated
  on every Selection/Translate/Rotate/Scale/Pivot switch.
- **Tools without a panel.** When vf14 is the CBaseTool nullsub `0x180070df0`, the dock shows an empty widget.
  This is the case for Polygon (26), Mirror (16) and Place Locator (35).

Two patterns occur:

- The tool keeps one UI widget for its whole life, built in Init or the ctor. vf14 reparents and shows it; vf15
  does `setParent(0)` and `hide`.
  - Selection, Face/Edge/Vertex selection, Nav, Block, Entity, Texture Projection.
- vf14 builds a new widget every time.
  - Clipper, Path, Physics, Paint, Displacement, Mesh Projection, Asset Spray.

**Key/Operation tables** are `CQHotkeyTable` (`0x18133dcb0`). The table is a `QTableWidget` with these properties:

- NoFocus, NoSelection, alternating rows;
- the vertical header is hidden and rows are 20 px;
- 2 columns, `tr("Key")` / `tr("Operation")`, with the last section stretched.

`CQHotkeyTable::AddRow(table, IBindTarget*, command, modifierText, description)` (`0x18133de50`) works like this:

1. It hashes the lower-cased command (MurmurHash2, seed 0x31415926).
2. It asks `0x18130ea50` for the binding text. That function takes the target's descriptor context hash and returns
   the **first** entry of the bind manager list (`mgr+0x40`) with that context and command. `0x1813436d0`
   formats it, joining key names from `0x1822024a0` with `+`.
3. **No binding, no row.**
4. Key = `[%s]`, or `[%s+%s]` with modifierText, drawn in colour (225,145,60). Operation = the description.

So the rows a user sees depend on the keybinding file. The JSON's `key` fields come from the shipped
`hammer_key_bindings.txt`.

The constructor connects no signal and NoSelection is set, so **clicking a row does nothing** (the Work Plane
table once ran its command on click; that was ours and is gone). Port: one component,
`web/src/components/ui/HotkeyTable.tsx`, used by the generic `ToolPanel`, Clipper, Path, Work Plane (fixed height
0x104 = 260, key column 0x5a = 90; `CQToolWorkplaneUI` 0x1802b39b0 inside vf14's "Workplane Tool" `QGroupBox`)
and the fallback `CommandTable`. Each caller gives the key text (`[%s]` / `[%s+modifier]` from the first
binding, or null for no row), the fixed height and the key width. Checked in headless Edge on 2026-12-04: key
cells (225,145,60) in the app font, 20 px rows, heights 180 / 260 / 200 and key columns 140 / 90 / 120. The
earlier Path, Work Plane and fallback tables used the accent colour, a 10.5 px mono font and a hardcoded key.

**Buttons** are `QToolButton` + `CQBindableCommandAction` (textMode 2, §0). Their visibility never follows the
command. Only `setEnabled` calls in each UI's update function change them.

### Selection Tool (ToolSelection, tool 0): CQToolSelectionUI

Selection modes Groups, Objects and Meshes all map to tool 0 (`0x181e37980`), so they share this panel [D].

**Construction.** `CToolSelection::Init` (vf9 `0x18039b020`) builds the panel once [D]:

- It creates `CQToolSelectionUI` (a `QGroupBox` titled **"Object Editing"**, vtable `0x181e2aa58`, `+0x30` = tool).
- It runs `CQToolSelectionUI::Build` (`0x1802a1d60`) and stores the result at `tool+0x4a8`.

**vf14 (`0x1803a8ea0`)** [D]:

1. Creates a `QVBoxLayout(panel)`.
2. `mode = CBaseTool::GetManipulationMode` (`0x1800cf900`, `toolMgr+0x64`).
3. If the mode differs from `transformUI+0x30`, it stores it and sets the checkboxes:
   - "Align To Surface" `setVisible(mode == 1)`;
   - "Snap to BBox" `setVisible(mode == 4)`.
4. `transformUI->setVisible(mode is 1, 2 or 4)`.
5. Reparents and shows the group, `addWidget`, `addStretch`.

vf15 (`0x18039b640`) does `setParent(0)` and `hide`.

**Content in order** (`0x1802a1d60`) [D]:

1. **Key/Operation table** (`+0x38`): fixed height 280, Key column 80. It is filled by
   `CQToolSelectionUI::FillHotkeyTable(ui, smartPropFlags)` (`0x1802a29a0`), with the tool as bind target unless
   noted.

   Rows always attempted:
   - Set origin to pivot position (SetOriginToPivot)
   - Set origin to object center (SetOriginToCenter)
   - Set origin to target under cursor (AlignOriginToObject)
   - Align to target under cursor (AlignObjects)
   - Rotate to target under cursor (AlignObjectsRotation)
   - Pin to target under cursor (PinToObject)

   When `smartPropFlags == 0`:
   - Snap position to last selected object (SnapToObjectPosition)
   - Align to last selected object (SnapToObject)
   - Align selected objects to workplane (AlignObjectsToWorkplane)
   - Align workplane to selected object (AlignWorkplaneToObject)
   - Move object down by tracing (MoveObjectDownByTrace)

   Otherwise, per bit, in this order:
   - `&4` Randomize choices (RandomizeChoices). Its target is the session (`session+0x58`), because the binding
     lives in HammerEditorSession.
   - `&1` Reset configuration (ResetConfiguration)
   - `&8` Next choice (NextVariation) and Previous choice (PreviousVariation)
   - `&0x10` Hide active element (HideElement)
   - `&2` Re-Evaluate selected (ReevaluateConfiguration)

   Finally:
   - Toggle show deformation (ToggleDeformation) appears when the last entry of the document list at `doc+0x98`
     (`0x180885ca0` → `0x180931a50`) has a vf0 object that `IsClassName("CMapDeformer")`. This is the lookup
     `Cmd_ToggleDeformation` (`0x1803a1e40`) uses. The entry is **the innermost open edit scope**, not a selection [D]
     (2026-12-10, 20261112 0x180885cb0 returns doc+0x98, 0x180931a60 its last element (count +0x10, array +0x18));
     doc+0x98 is the edit-scope stack that ActivateNode pushes and ExitActiveEditScope 0x180143e00 pops
     (INSTANCES_OVERLAYS.md). Port already matched: `deformers/deformer-counts.ts` tests the top of the active stack.

   `smartPropFlags` is the OR of `GetSmartPropFlags` (node vf179) over the selection: CMapSmartProp gives 0x1f, so
   every smart-prop row shows; CMapSmartPropLocator gives 1, so only Reset configuration shows. At build time the
   flags are 0.
2. Spacing 12.
3. **Twelve command buttons** (size policy Minimum/Fixed). Enable state comes from
   `CQToolSelectionUI::UpdateFromSelection` (`0x1802a2cf0`), counted over the selection set:

   | label | command | enabled when |
   |---|---|---|
   | Set Origin To Pivot | SetOriginToPivot | any node HasEditableBounds (vf138) |
   | Center Origin | SetOriginToCenter | same |
   | Freeze Transform | BakeTransform | any node CanBakeTransform (vf142) |
   | Freeze Rotation | SetOrientationToWorld | same |
   | Clear Rotation and Scale | ClearRotationAndScale | selection count > 0 |
   | Pin Selected | PinSelectedObjects | selection count > 1 |
   | Unpin Selected | UnpinSelectedObjects | a node has a transform pin (`0x180865580`, node+0x1a0 → +0x28) |
   | Clear Pin Offset | ClearPinOffset | same |
   | Merge Meshes | MergeSelectedMeshes | nodes with a map mesh (vf39) > 1 |
   | Merge Meshes by Edge | MergeMeshesByEdge | meshes > 1 |
   | Separate Mesh Components | SeparateMeshComponents | meshes > 0 |
   | Bake Mesh Deformers | BakeMeshDeformers | meshes under an active deformer (`0x1809dcab0`) > 0 |

   - The two Freeze buttons carry tooltips: "Reset the transform (origin, rotation, scale) to identity without
     modifying the contents of the object." and "Reset the rotation of the object to match the rotation of the
     active workplane without modifying the contents of the object.".
   - `0x1809dcab0` also requires the lattice-deformer gameinfo gate (`0x18097c340`, true in CS2).
   - The update runs on selection changes and when the Translate gizmo is set up (`0x1803a9d80`). It refills the
     table and sets enable states only. No code path hides any of these buttons: no `setVisible`/`hide` on fields
     `+0x40..+0x98` and no `QAction::setVisible` in the bindable-action code.
4. Spacing 8.
5. **`CQToolTransformUI`** (`+0xa0`, build `0x1802b1a00`), visible only in Translate, Rotate and Pivot. It holds:
   - a "Pivot" group with Next (NextPivotCycle), Previous (PrevPivotCycle), Clear (ClearPivot), View Center
     (CenterPivotInView), World Origin (SetPivotToWorldOrigin) and Selection Center (SetPivotToSelectionCenter),
     each at least 70x22;
   - the checkbox "Align To Surface" (tool+0x3b6, slot `SetShouldTranslateAlignToSurface(bool)`), visible in
     Translate only;
   - the checkbox "Snap to BBox" (tool+0x3b9, slot `SetShouldPivotSnapToBBox(bool)`), visible in Pivot only.

   `SyncFromTool` (`0x1802b21f0`) re-checks both checkboxes with signals blocked.
6. Stretch.

So in Selection (0) and Scale (3) modes the panel is only the Object Editing box. Translate adds Pivot + Align To
Surface, Rotate adds Pivot, and Pivot adds Pivot + Snap to BBox.

**Comparison with the reported live panel.** The panel described from real CS2 Hammer does not match this build in
three places:

- **Rows.** It has no "Pin to target under cursor" row and has an extra "[Ctrl+Num0] Clear rotation and scale" row.
  This build has no table row for ClearRotationAndScale; its only text is the button label "Clear Rotation and
  Scale".
- **Wording.** It reads "Align workplane to object", while the binary string is "Align workplane to selected object".
- **Buttons.** It lacks the Clear Rotation and Scale, Pin Selected, Unpin Selected and Clear Pin Offset buttons.

The binary has neither the lower-case "Clear rotation and scale" nor "Align workplane to object". This was checked
in 20261112, in 20261124 and in the hammer.dll currently installed (which is 20261124). PinToObject is bound
(Alt+X) in the shipped keybindings, so its row is built. The description therefore does not match this code. It may
come from another build, from a user keybinding file, or from recall. It is not reproduced here.

### Mesh sub-object selection tools (Faces / Edges / Vertices) and Navigation

Selection modes 5 / 4 / 3 / 6 map to tools 1 / 2 / 3 / 22 (table `0x181e37980`). Each tool owns one persistent UI
widget, built once by the UI constructor. vf14 reparents it into the Tool Properties page and vf15
(`setParent(0)`, `hide`) takes it out again [D]. None of these vf14s reads the manipulation mode. The mesh
tools' vf32 (`0x1800b2110`) only stores `+0x25c` and rebuilds the gizmo frame, so **the panel is the same in the
Translate/Rotate/Scale/Pivot modes** [D]. Buttons are `QToolButton` + `CQBindableCommandAction` with textMode 2:
the label is the text and the tooltip is `label [binding]`. The bind target is the tool, so the shortcut comes
from the tool's context [D]. Enable state follows the selection: the update functions run on the document's
selection-changed events, which the UI constructors register [D].

### ToolFaceSelection (CToolPolyFaceSelection, id 1): CQToolFaceSelectionUI

- `ctor 0x1802834a0`, `BuildUI 0x180283900`, `UpdateFromSelection 0x180287290`, held at tool+0x4d8.
- Top-level order [D]:
  1. `CQTextureParametersWidget` (`0x180253110`, UI+0x198), with three collapsible
     `CQStylizedGroupBoxControllable` sections:
     - **Texture State**: a grid of Scale X/Y, Shift X/Y and Rotate.
     - **Modify Texture**: Align, Scale, Shift, Rotate/Flip, Fit, Justify and Treat as one.
     - **Lightmap Resolution**: only when `HammerGameSettings_IsBuilderEnabled(6)` (bakedlighting, true in CS2).
       It starts collapsed.
  2. Section **Operations**: 16 command buttons plus the "Quad Slice" group.
  3. Section **Subdivision**.
  4. Section **Settings**: Contiguous Selection, Filtered Selection, Combine Faces, Hotspot texturing and Display.
- There is no Key/Operation table. The hotspot labels embed their key with `"... [%s]"` from
  `0x18130ea50(bindMgr, tool, hash)`, which gives `"[]"` when the command is unbound [D]. The Hotspot texturing controls
  (checkboxes, combos by item data, the mapping-scale QDoubleValidator edits) are in docs/re/HOTSPOT.md §1.
- Enable rules, from `0x180287290` [D]:
  - Slice, Extract, Detach, Clear Pivot, Bevel, Thicken, Radial Align, Collapse and all six Subdivision buttons
    need at least 1 face.
  - Merge Meshes, Bridge Faces and Combine Faces need at least 2 faces.
  - Apply Current Material, Find / Replace Materials, Fast Texture Tool, Apply Material By Hotspot, Remove Bad
    Faces and Edge Cut Tool are never disabled.
  - The normal-threshold spin box needs Use Normal (tool+0x4ac).
  - Allow Mirror H/V need Allow randomization.
  - Every texture-widget control needs a non-empty face set. Otherwise the spin boxes show the special value
    `--` [D 0x180256660].
- **The panel does not change when a material is applied** [D]. Shift+T in face mode is
  `ToolFaceSelection/ApplyMaterialToSelection` (ASSETBROWSER.md); it assigns the material and nothing else. The
  per-face scale/shift/rotate editor is this panel's Texture State section, which is always shown in the face tool.

#### CQTextureParametersWidget: Texture State and the Modify Texture slots [D]

hammer.dll 20261124. staticMetaObject `0x18227d5d8`, moc data `0x181dd2fa0`, qt_static_metacall `0x18007e340`
(jump table `0x18007ec10`). Slots by index: 4 DoApplyMaterial, 5 OnRotationChanged, 6/7 OnScaleX/YChanged,
8/9 OnShiftX/YChanged, 10/11 DoShiftX/Y(bool), 12/13 DoScaleX/Y(bool), 14 DoRotate(bool), 15–17 DoFit/X/Y,
20 DoScaleDialog.

- **Cache.** `GetSelectedFaceTextureParameters 0x1802567e0` fills the widget's array at +0xe0 with one 44-byte
  record per selected face: `U` (vec4) +0, `V` (vec4) +0x10, `scale` (vec2) +0x24. The update `0x180256660`
  re-reads it: empty set → every spin box to its minimum (`--`) and Rotate to 0; else `0x180256a10`.
- **Display `0x180256a10`.** Scale X/Y show the first record's scale when every record's scale is the same
  (exact float compare), else the minimum (-1024 → `--`). Shift X shows the first record's `U.w` when every record's
  `U.w` truncates (`cvttss2si`) to the same integer, else -1048576 (`--`). Shift Y is a slip of Valve's [D 2026-12-23,
  0x180256c33..c48 and the unrolled loop]: the other records' **`U.w`** is what is compared with the first `V.w`. **Rotate is always set to 0.**
  The valueChanged signals are reconnected afterwards.
- **Apply `0x180256e50(undo, doc, records, functor, writeBack)`.** Per mesh (`0x18091ecc0` groups the face set),
  per face: run the functor (vf 0x10) on a copy of the record; when `writeBack`, store the copy into the cache;
  then `CMapMesh::SetFaceTextureParameters` (`0x1809b8760` → `CHammerPolyMesh 0x1808e6c50`) with the
  settings' channel. 0x1808e6c50 writes face attrs 15/17/19 + channel and flags the faces; it writes no UV.
- **Functors.**

  | functor (vtable) | invoke | effect |
  |---|---|---|
  | scale `0x181e1e138` | `0x180258590` | `{abs, axisY, value}`: abs → `scale[axis] = value`, else `scale[axis] *= value` |
  | shift `0x181e1e1a8` | `0x180258610` | abs → `W = value`, else `W += value / scale[axis]` (W = `U.w` or `V.w`) |
  | rotate `0x181e1e170` / `0x181e1e1e0` | `0x180258690` | `RotateTextureParameters 0x180ae4ad0(rec, deg)`: axis = normalize(V × U), `MatrixBuildRotationAboutAxis 0x180bfffa0` (degrees, right-handed), U' = normalize(R·U), V' = normalize(R·V); offsets kept |

- **Slots.**

  | slot | value | undo text | writeBack | refresh |
  |---|---|---|---|---|
  | OnScaleX/YChanged | spin value, absolute (`0x1802576d0`) | `Set Texture X Scale: %.2f` | yes | no |
  | OnShiftX/YChanged | spin value, absolute; ignored when it equals -1048576 (`0x180257340`) | `Set Texture X Shift: %d` | yes | no |
  | OnRotationChanged | spin value | `Rotate Texture` | **no**: the cached records turn, so the value is the angle since the last refresh | no |
  | DoScaleX/Y(up) | ×2.0 (up) / ×0.5 | `Texture X Scale: %.2f` | yes | before and after |
  | DoShiftX/Y(b) | `(b ? +1 : -1) × GetGridSize()` (settings+0x6c) | `Texture X Shift: %d` | yes | before and after |
  | DoRotate(cw) | `(cw ? +1 : -1) ×` settings+0x70 (`0x180886280`; the angle that `CSnapContext 0x1808ae600` takes next to the grid size) | `Texture Rotate: %d` | yes | before and after |

  The signal mapper's bools come from the build function `0x180253110` (button helper `0x180255da0`, arg byte
  at [rsp+0x40]): Scale X/Y Up = true, Down = false; Shift Left = true, Right = false; Shift Up = true,
  Down = false; Rotate CW = true, CCW = false. Each valueChanged opens its own undo record (keyboard tracking on).
- **UVs after an edit [D]** (2026-12-05, 20261112; was [I]). SetFaceTextureParameters 0x1808e6c60 writes the
  faces' textureAxisU/V and textureScale, then ORs the channel flag (0x180cc7ec0: 0x20 / 0x40 / 0x60) into the op face
  flags (0x180ccfa80). At the op's end the CMapMesh listener vf1 0x1809a48d0 takes, per channel, the faces with that
  flag and without 0x10 (0x180cc6d60(op, out, any, none)) and rewrites their corner UVs from the parameters
  (0x1808c1e90(polymesh, faces, channel, node transform, DefaultTextureScale), then 0x1808c7d50). So a hand-unwrapped
  face does snap to its parameter mapping when its parameters are edited. The edited faces' corner UVs follow MESH.md §6's formula from the new parameters.
  Checked on base-CS2 maps (templates, editor/zoo): parameter-driven faces match that formula with world
  positions to whole tiles, rotated and scaled mesh nodes included once the axes are taken into node space.

#### Scale dialog and Lightmap Resolution [D]

- **Scale... (slot 20 DoScaleDialog).** `CQTextureScalePopup` (staticMetaObject `0x18227d608`, built by
  `0x180257c70`, qt_static_metacall `0x18007edd0`), title "Texture Rescale", a QGridLayout:
  - "X:" (0,0) and its QLineEdit (0,1), "Y:" (1,0) and its QLineEdit (1,1), each with a QDoubleValidator; texts
    from the statics `0x18227b748` / `0x18227b74c` (1.0 at start) formatted `%1` with 'g';
  - the lock QToolButton (0,2), rowspan 2, AlignLeft|AlignVCenter, checkable, tooltip "Lock X and Y", icons
    `game:tools/images/common/unlock.png` / `lock.png`; checked at the end of the build, then X gets selectAll;
  - "Scale Up" (2,0), "Scale Down" (3,0), "Cancel" (4,0), each 1×3.
  - Slots: OnScaleUp stores `toFloat(X)`, `toFloat(Y)` in the statics and accepts with `(X, Y)`; OnScaleDn the same
    with `(1/X, 1/Y)`; OnCancel rejects; OnLockXYToggled(checked) copies X's text to Y and disables Y (lock icon),
    unchecked enables Y (unlock icon); OnXChanged copies X to Y while locked.
  - On accept the widget runs the multiply functor (vtable `0x181e1e100`, invoke `0x180258540`:
    `scale *= (sx, sy)`) over the cached records with writeBack, undo `Scale Texture (%.3f,%.3f)`; no refresh.
- **Lightmap Resolution** (built only when `HammerGameSettings_IsBuilderEnabled(6)`): value QLabel (+0x78, Box frame,
  AlignHCenter|AlignVCenter) at (1,1); `QSliderNoMouseWheel` (+0x70) at (2,0) 1×3, range -4..4, TicksBothSides, tick
  interval 1, single step 1, NoFocus; captions "-4 (lower)" (3,0), "0" (3,0) 1×3, "(higher) +4" (3,2) AlignRight.
  - Fill `0x1802557c0` (signals blocked): `0x180a6a5d0(faces, &v)` true → slider = v and the label from it;
    false → label "<multiple values>", slider 0; no document → label "-". The empty-set update only re-labels
    from the slider (`0x1802559c0`) and disables the widget.
  - Label `0x1802559c0`: v < 0 → ` Bias= ` + v + ` ( scale down by ` + number(pow(2, -v), 'g', 6) + `x ) `;
    v > 0 → ` Bias= ` + `+` + v + ` ( scale up by ` + pow(2, v) + `x ) `; v = 0 → ` Bias= 0 ( default ) `.
  - UpdateEditFromSlider (slot 3, slider valueChanged): re-label, emit valueChangedBySlider(float), undo
    `Set Lightmap Scale Bias`, `0x180a6ccf0(faces, v)` → per mesh `0x1809b8770` → `SetLightmapScaleBias 0x1808e77f0`,
    which writes v (int) to face attr 22 (`faceData lightmapScaleBias:0`). One undo record per slider step.

#### Modify Texture commands: Justify, Fit, Align, Flip [D]

ToolFaceSelection commands (handlers and bound args from `docs/data/bindings.json`). Every one first asks the face
set's vf 0xd8 (empty → nothing), except the two flips, which take the hovered face (tool+0x488) when none is selected,
and AlignView, which records first and lets 0x180a66f70 ask; then it opens one undo record, runs a doc op over the face set grouped per mesh
(`0x18091ecc0`), then refreshes the panel (`0x180287290`).

| command (arg) | handler | undo | doc op |
|---|---|---|---|
| JustifyTop 1, Bottom 2, Left 3, Center 4, Right 5, Fit 6 | `0x180382890` | `Justify texture` | `0x180a6a700(faces, mode, treatAsOne = tool+0x4a9)` |
| AlignWorld 1, AlignFace 2 | `0x180382c40` | `Align Texture: World` / `Face` | `0x180a671c0(faces, alignMode, workPlaneToLocal = doc+0xe0c, channel)` → per mesh `0x1809b4b40` → `0x1808ddfc0(…, alignMode, flags 0xf)` |
| AlignView | `0x180383320` | `Align to view` | first doc view whose vf 0x18 is true; `0x180a66f60(faces, view)` |
| AlignCylinderU 0, V 1 | `0x180383430` | `Align Texture To Cylinder` | `0x180a6ac40(faces, workPlaneToWorld = doc+0xdcc, mode)` |
| FlipTextureHorizontal 0, Vertical 1 | `0x1803839c0` | `Flip face textures` | per mesh `0x1809b1430` → `FlipFaceTextureParmeters 0x1808d6010` |
| FlipUVsHorizontal 0, Vertical 1 | `0x180383d60` | `Flip face uvs` | per mesh `0x1809b1440` → `FlipFaceUVs 0x1808d6420` |

- **Justify `0x180a6a700`.** With Treat as one, one extremes record (six points: min x, max x, min y, max y,
  min z, max z, initialised to ±FLT_MAX) is folded over every selected face of every mesh in world space
  (`0x1808e9fe0`: a point replaces an extreme only when strictly beyond it). Then per mesh `0x1809b54f0` →
  `JustifyFaceTextureParmeters 0x1808dfeb0`: per face, the shared record or the face's own, the face material's
  texture size, and `JustifyTextureParameters 0x180ae4890(mode, extremes, size, U, V, scale)`.
- **`0x180ae4890`.** A zero scale becomes the default. Mode 0: both offsets 0. Modes 6/7 set su = 1, 6/8 set
  sv = 1. Bounds `0x180ae4450`: min/max of `(dot(p, U)/su, dot(p, V)/sv)` over **the six extreme points only**
  (offsets not included). Then: 1 `V.w = -min.v`; 2 `V.w = h - max.v`; 3 `U.w = -min.u`;
  4 `U.w = w/2 - (min.u+max.u)/2`, `V.w = h/2 - (min.v+max.v)/2`; 5 `U.w = w - max.u`;
  6/7/8: `sv = (max.v-min.v)/h·sv` unless 7, `su = (max.u-min.u)/w·su` unless 8, then mode 1, then mode 3.
- **Fit (widget slots 15–17 → `0x180257a60(xRepeats, yRepeats)`).** DoFit passes both repeat spin boxes
  (+0x80, +0x88: range 1..128, never set, so 1), DoFitX `(x, -1)`, DoFitY `(-1, y)`. Undo `Fit Texture`:
  justify mode 6, 7 (y = -1) or 8 (x = -1) with the Treat as one checkbox (+0x90); `0x180a6b540` scales by
  `(1/max(x,1), 1/max(y,1))` (ScaleFaceTextureParmeters: scale only); then justify 3 unless x = -1 and justify 1
  unless y = -1. The checkbox's stateChanged lambda `0x180257c50` writes tool+0x4a9 = (state == 2).
- **Align World / Face.** `CInitializeUsingComputeTextureAxes` with flags 0xf, run by InitializeFaceTextureParameters
  0x1808de040 in the **work plane's space**: M = doc+0xe0c, the face normal through concat(M, node frame), axes from it
  (MESH.md §6 tables; face: V = TV, U = normalize(n × V), V = normalize(U × n)), both turned back to the world by M's
  inverse (0x180bfa9b0) [D 2026-12-23; the port ignored M before]; offsets 0, then
  the offsets from the frame translation (`+0x1c`, `+0x2c` of doc+0xe0c, the work plane's to-local matrix next to
  its to-world at doc+0xdcc; zero for the default plane), and the default scale.
- **Align View `0x180a66f60`** (20261112: `0x180a66f70`, A/B/C = `0x1814223d0` / `0x181422400` / `0x1814223e0`).
  `cam = view vf 0x30`; A = `0x1814223c0` (cam+0x50 → +0x1d8), B = `0x1814223f0`
  (+0x1e8), C = `0x1814223d0` (the origin, +0x50); forward is `0x1814223b0` (+0x1f8). U = -A with
  `U.w = dot(-A, C)` (float, z·z + y·y + x·x order), V = B with `V.w = dot(B, C)` (y, z, x order), scale = default
  on both; SetFaceTextureParameters on every face.
  **Settled [D] 2026-12-05** (was open): A's thunk jumps to 0x180156fc0, which normalises row +0x1d8 (view x) and
  negates it (`xorps` with 0x80000000 at 0x181e52190/0x181e521b0, both builds), so A = −right = left; B's thunk
  jumps to 0x1801570e0, which normalises row +0x1e8 (view y) as is: B = up (the row SELECTION.md §8.3's nudges and
  2D pan use as up). So **U = view right, V = view up**. The port had taken V = screen down; it now takes the
  camera's up (texture-align.ts viewTex, float32 in these orders).
- **Align Cylinder `0x180a6ac40`.** Builds `CRemapCylinderAroundZ` (vtable `0x1817b3120`, `{1.0, 1.0, mode}`), a UV
  generator, and per mesh `0x1809b4ee0` → `InitializeTextureUVs 0x1808de750`: it writes **corner UVs** (texcoords),
  not parameters. Generator vf0 `0x180a68fd0`: groups = faces; each corner's position through concat(doc+0xdcc, node frame): the work plane's **to-world**, not to-local, as Valve has it;
  angle `a = atan2(y, x)`, `r = hypot(x, y)`, `maxR` over every corner; per face `[lo, hi]` of a. Per corner,
  in degrees: `d = AngleDiff(hi, lo)` (`0x180bf4d90`: `fmod(a-b, 360)`, then ∓360 past ±180); outside ±180 it is
  re-wrapped, `d<0 → +360`, `d = |d|`; `ang = d > 90 ? hi - AngleDiff(hi, a) : lo + AngleDiff(a, lo)` (radians);
  `arc = ang·maxR`; mode 0 (Z = U axis) `(z, arc)`, mode 1 (Z = V axis) `(arc, -z)`; / default scale / texture
  size. The size is GetMaterialTextureSizes indexed by the material of the **first face in the list**: InitializeTextureUVs
  (20261112 `0x1808de760`) reads that face's material index once, for face 0 only [D] (TEXTURE_PROJECTION.md §4).
  Align Cylinder and Flip UVs flag their faces 0x10, so the op's end refits the face parameters to the new UVs
  (0x1808c2770, TOOLBAR.md Appendix E §8); Weld UVs and Texture Projection the same.
- **Flip Texture `0x1808d6010`.** Negates U (horizontal) or V (vertical), all four components.
- **Flip UVs `0x1808d6420`.** The selected faces' corners of the mesh (`0x180cb5bd0`), their UVs' min/max
  (`0x180d36680`), then `u' = min.u + max.u - u` (horizontal) or the same in v.

### ToolEdgeSelection (CToolPolyEdgeSelection, id 2): CQToolEdgeSelectionUI

- The UI is a QGroupBox titled "Edge Editing". `ctor 0x18027bec0`, `BuildUI 0x18027c2c0`,
  `UpdateFromSelection 0x18027e280`, held at tool+0x4b8.
- Contents, in order [D]:
  1. 24 command buttons.
  2. Group "Extrude Along Edges": the button, Profile Origin: Absolute / Object Local (tool+0x4a8 0/1, with
     tooltips), and Delete Profile Object (tool+0x4ac).
  3. Group "Display".
  4. 12 px of spacing.
  5. Group "UV Peel": U/V Axis, World Space, U/V Repeats, U/V Offset and the UV Peel button.
- Enable rules, by edge count n, from `0x18027e280` [D]:
  - n > 0: Dissolve, Collapse, Bevel, Extrude, Smooth, Split, the three Normals buttons, Weld UVs, the three
    Select buttons, Clear Pivot, Radial Align, Extrude Along Edges and the UV Peel group.
  - n > 1: Connect and Merge.
  - n == 2: Snap Edge To Edge and Snap Edges to Corner.
  - Extend and Fill Hole need at least one edge that passes `0x180925650` (counted by `0x180916b90`).
  - Bridge and Edge Arc Tool need n > 0 and every edge passing that test.
  - The test is CPolygonMesh::IsEdgeOpen [D] (2026-12-10, 20261112: 0x180925660 → 0x180cce330; counter 0x180916ba0
    counts edges passing it): no mesh or an invalid half-edge → false; true when the half-edge's face (+0x30) or its
    twin's (+0x10 → +0x30) is invalid. Port already matched: `context-menu/mesh-menus.ts openEdgeCount` (an edge
    with one face), which the tool panel reads too (`tools/panel-enable.ts`, 2026-12-23).
  - Edge Cut Tool is always enabled.

### ToolVertexSelection (CToolPolyVertexSelection, id 3): CQToolVertexSelectionUI

- `ctor 0x1802b24f0`, `BuildUI 0x1802b2730`, `FillHotkeyTable 0x1802b33b0`, `SyncFromTool 0x1802b3640`
  (called by vf14), `UpdateFromSelection 0x1802b35a0`, held at tool+0x4b0.
- This is the only mesh panel with a **Key/Operation table**: a `CQHotkeyTable` 300 px high with a Key column of
  100 px. Its 13 rows are all bound in the shipped keybindings [D + T].
- Then come:
  1. Group "Merge":
     - Range: Infinite/Grid/Fixed (tool+0x4b8).
     - Distance: 0.01..10000 (tool+0x4bc), enabled only when Fixed.
     - Merge to Target (checked).
     - The Merge button.
  2. The buttons Snap To Vertex, Weld UVs, Bevel, Connect (command CreateNewEdge), Clear Pivot and Edge Cut Tool.
  3. Group "Display".
- Enable rules, by vertex count, from `0x1802b35a0` [D]:
  - At least 1: Merge, Weld UVs, Bevel, Connect and Clear Pivot.
  - At least 2: Snap To Vertex.
  - Edge Cut Tool is always enabled.

### ToolNavMesh (CToolNavMeshPolyclip, id 22, selection mode "Navigation"): CQToolNavMeshPolyclipUI

- The UI is a QGroupBox titled "Nav Mesh Editing". `ctor 0x180292670`, `BuildUI 0x180292be0`,
  `Update 0x180294d00` (vf14 and EventMapLoadStateChanged_t), held at tool+0x150.
- Contents, in order [D]:
  1. An untitled group holding a CQStatusWidget "Ready".
  2. The buttons Load Nav From VPK (LoadNavPolyclip), Nav Preview (GenerateNavPolyclip), Create Walkable Seed
     and Create Markup Object (CreateMarkupNode).
  3. Group "Generation Settings": Save Debug Stages (+0x178), Save Recast Debug Stages (+0x179) and a hidden
     step-parameter widget.
  4. Group "Draw Settings": Draw Internal Edges, Draw Wireframe, and Depth Bias: 0..1, step 0.005, 4 decimals.
  5. Group "Debug draw": radio buttons None (checked), Stages and Recast.
  6. Group "Generation stats": status "No Nav Generated".
  7. The empty groups "Debug Stages" and "Recast debug Stages", which are filled at runtime.
- The context ToolNavMesh has no keybindings.

Builders in this address range that belong to other panels:
- `0x180281840` is CQToolFaceBevelUI.
- `0x18027b290` is CQToolEdgeCutUI.
- `0x1802908b0` is called only from the CQToolMeshProjectionUI ctor `0x18033d0a0`, so it belongs to the Mesh
  Projection panel [D callers].

### Block Tool (CToolBlock, CQToolBlockUI)

The widget is persistent at tool+0x2a0. `CToolBlock::Init` (vf9 `0x1802d32e0`) creates it with the `CQToolBlockUI` ctor `0x18026cf10`, and vf14 `0x1802d6730` only reparents and shows it [D]. There is no Key/Operation table. Content in order [D]:

1. **Status box.** An untitled QGroupBox with a `CQStatusWidget` (`0x181308720`, min 180x36, word wrap), set by `SetStatus(text, level)` `0x181308900`. Its texts:
   - "Drag out a rectangle to create the geometry." (level 0, on Activate and after create or cancel);
   - "Press %s to complete the %s." (level 2). The first %s is the first binding of ToolBlock/Finish; the second is "overlay" or "geometry";
   - "Active material is an overlay, drag out a rectangle to create an overlay." (level 2).
2. **"Geometry Type:" QComboBox.** Items: quad, block, cylinder, spike, sphere (table `0x18227afa0`). Item data is the index; the default is index 1 (block).
   - `currentIndexChanged(int)` -> `UpdateTool()` (`0x18026dc40`), which sets tool+0x29a = (index == 0) and rebuilds the pending block.
   - When the active material is an overlay (`0x1809eb130`), `0x1802d6150` forces index 0 and disables the combo.
3. **Orient checkbox.** QCheckBox "Orient to the 2D view plane direction.", bound to the file-static bool `0x1824c94f3` (BSS, unchecked by default) through `OrientPrimitivesChanged( int )`.
4. **Per-type options** (`0x18026d5a0`). Only the current type's widget is visible. Cylinder, spike and sphere each get "Number of sides:" + a QLineEdit "16" (`editingFinished()` -> `UpdateTool()`). Quad and block have none.

`UpdateTool` also runs on `EventSessionActiveMaterialChanged_t`.

Ported 1:1: `web/src/features/block/components/BlockToolPanel.tsx`, with the status widget as
`web/src/components/ui/StatusWidget.tsx` (CQStatusWidget's style table: docs/re/BLOCK_TOOL.md §6, 20261112 addresses).

### Entity Tool (CToolEntity, CQToolEntityUI)

Confirmed [D]. The widget is persistent at tool+0x170 (`CToolEntity::Init` `0x180327010`, ctor `0x18027ece0`). In order:

1. Spacing 32.
2. "Entity Class:" + a `CQEntityClassComboBox` (type mask 1, min contents 20, 20 visible items, completer 20).
3. Spacing 8.
4. A "Random Yaw" checkbox (unchecked, NoFocus). `CreateEntity` `0x180328730` reads it and randomises the yaw in -180..180.
5. Spacing 8, the entity-group layout, then a stretch.

**Combo contents.** Built by `CQEntityClassComboBox::Populate` `0x1801b9830`:

- The combo's recent list comes first, then all `g_pGameData` class names, sorted.
- The mask filters by FGD class type. baseclass is always dropped; bit 0 keeps point/npc/filter/move/keyframe/navlink/choreoanchor; bit 1 solid; bit 2 path; bit 3 pathnode; bit 4 cable. Other kinds are never filtered.
- `Populate(1)` selects the first name that matches one of the three HammerSettings default-entity names. `Populate(0)` keeps the current class.
- EventGameConfigChange_t -> Populate(0) + rebuild. EventDefaultEntityChange_t -> Populate(1).

**Groups** (`0x18027f420`). One `CQStylizedGroupBoxControllable` per FGD `@EntityGroup`, in game-data order. Each has a minimize button and no options button, is expanded according to its start flag, and stays hidden until it gets a button.

**Buttons** (`0x18027f680`):

- One for every class whose metadata has a non-empty `entity_tool_name` and `entity_tool_group`, sorted by `entity_tool_sortname` (byte-wise, `0x180280000`).
- Each is a QPushButton labelled `entity_tool_name` with tooltip `entity_tool_tip`, placed in the group whose title stricmp-equals `entity_tool_group`.
- Clicking selects that class in the combo (`OnEntityButtonPressed( QString )`).

### Clipping Tool (CToolClipper, CQToolClipperUI)

A new widget is built for each panel: vf14 `0x1802e3cf0` calls the ctor `0x18026ebb0` and stores the result at tool+0x1a0; vf15 clears it [D]. In order:

1. **`CQHotkeyTable`** (`setFixedHeight(200)`, so blank space below the rows; Key column 120; rows 20 px, row header hidden, alternating rows; re-checked in 20261124 `0x18026ebb0` / `0x18133dcb0` [D]), one row per command:
   - Finish Clip (FinishClip);
   - Apply Clip (DoClip);
   - Cancel Clip (CancelClip);
   - Cycle Clipping Side (HammerEditorSession/ToolClipper, i.e. the tool key; `OnReselected` `0x1802e0e80` checks the next Keep button);
   - Toggle Create Caps (ToggleCreateCaps);
   - Rotate Plane CW (RotatePlaneCW);
   - Rotate Plane CCW (RotatePlaneCCW).

   All seven are bound in CS2, so the keys read [Enter] [Space] [Esc] [Shift+X] [Ctrl+Shift+X] [G] [F]. Each key is the first binding in file order [D, 2026-12-04]: the add-row 0x18133de60 asks 0x18130ea60, which returns the first record of the bind manager's +0x38 list matching the context and command hashes; ParseBindingsKV3 0x18130ff50 appends one record per `m_Bindings` entry in file order and nothing re-sorts it; 0x1813436e0 joins the chord's keys with `+`. A command with no binding gets no row. Text `[%s]`, or `[%s+%s]` with the row's suffix (ToolPath's "Adjust radius": `[MMouse+Mouse Drag]`), foreground (225,145,60).
2. **QGroupBox "Keep Mode".** Three exclusive, checkable QToolButtons:
   - icons `game:tools/images/hammer/clipper_keep_{front,back,both}.png` (14×14), no `setIconSize`, so Qt's 16 px small-icon size. The port draws them as vectors (`KeepModeIcon.tsx`, same design) [extension];
   - tooltips "Keep Front", "Keep Back", "Keep Both" (names at `0x181e22560`);
   - checked from tool+0x178 (default 0 = Front); `toggled(bool)` -> `UpdateClipModeFromUI()` (undo "Set Clip Mode").
3. **QCheckBox "Cap new surfaces"** (NoFocus), bound to tool+0x180 (default false) through `SetCreateCaps(bool)` (undo "Toggle create caps").

**Enable condition.** The Keep buttons and the checkbox are enabled only while the clip type (tool+0x17c) is below 2. The state is applied by vf14, Activate and vf60. `0x1802dffe0` sets the clip type from the selection-set class:

| clip type | selection set |
|---|---|
| -1 | none (ctor default) |
| 0 | CObjectSelectionSet |
| 1 | CPolyFaceSelectionSet |
| 2 | CPolyEdgeSelectionSet |

So the controls are disabled for edge clips and until something is selected [D].

The rest of the tool (plane, picking, snapping, preview, apply, render) and the port: CLIPPER.md.

### Path Tool (CToolPath, CQToolPathUI)

vf14 `0x18035a0c0` creates a `CQToolPathUI` QGroupBox "Path Tool" (tool+0x3b0), built by `0x18029f500` [D]. In order:

1. **"Path Type:" + a `CQEntityClassComboBox`** (mask 0x14: pathclass and cableclass, plus the unfiltered kinds; min contents 20).
   - The selection follows tool+0x3c0, the current path class, re-applied after build; otherwise a default entity.
   - `OnValueChanged(QString)` -> `OnPathTypeChanged( QString )` sets tool+0x3c0.
2. **`CQHotkeyTable`** (height 180, Key column 140) with one row: "Adjust radius" / AdjustRadiusScale, modifier "Mouse Drag". The key format is `[%s+%s]`, so the cell reads [MMouse+Mouse Drag].

### Physics Tool (CToolPhysics, CQToolPhysicsUI)

vf14 `0x18035df30` creates a `CQToolPhysicsUI` QGroupBox "Physics Simulation" (tool+0x408), built by `0x18029fa60`, then runs `Update` `0x1802a0c50` [D]. In order:

1. **Status box.** An untitled QGroupBox with a `CQStatusWidget` (min width 180):
   - "Select objects to simulate." (level 3) with no selection;
   - otherwise "Press [%s] to start simulation." (level 2), or "Simulating, press [%s] to stop." (level 4) while simulating. %s is the first binding of ToolPhysics/ToggleSimulation.
2. **Command buttons.** `CQBindableCommandPushButton`s (`0x18130b180`, textMode 2):
   - ToggleSimulation, labelled "Start Simulation" or "Stop Simulation", enabled while simulating or with a selection;
   - "Snapshot Simulation State" (SnapshotSimulation), enabled only while simulating;
   - "Reset To Bind Pose" (ResetToBindPose), enabled with a selection.
3. **QGroupBox "Set Initial Pose"** (grid):
   - "Animation:" combo with `<bind-pose>` plus the animations of the selected models (`0x180362d00`);
   - "Frame:" `CQSliderInt`, range 0..frames-1 of the chosen animation, disabled at build and for `<bind-pose>`;
   - "Reapply" QPushButton at (2,1), enabled with a selection (undo "Re-apply Pose").
4. **"Place Pin"** (BeginPinPlacement), always enabled.
5. **QCheckBox "Workplane defines gravity"**, bound to tool+0x3b9 through `OnWorkplaneGravityChanged()`.

### Texture Projection Tool (ToolTextureProjection, tool 9)

- **Widget [D].** `CQToolTextureProjectionUI` (plain QWidget, 0x90 bytes, `+0x30` = tool). `Init` (vf9 `0x1803bbf30`) creates it once and keeps it in `tool+0x148`. `CreateToolPropertiesPanel` (vf14 `0x1803bc1d0`) reparents it into the panel and shows it; vf15 `0x1803bc270` unparents and hides it. Build `0x1802aecb0`, refresh `0x1802aff40`.
- **No Key/Operation table.** `0x1802b0ba0` is `CQToolThickenUI`, not this tool [D].
- **Content, in order [D]:**
  1. Command buttons, made by `0x1802afe30` (QToolButton + CQBindableCommandAction textMode 2 on the tool):
     - Reset Gizmo to Workplane (TakeWorkplane)
     - Reset Gizmo to Selection (TakeSelectionSpace)
     - Translate
     - Rotate
     - 5 px spacing, then Finish, then 5 px spacing.
  2. `Projection:` combo with Plane (0) and Cylinder (1) (`0x181e2be00`), bound to `tool+0x300`.
  3. Group **Axis Mapping**: radios `Primary = U` and `Primary = V`. `tool+0x304` = 0 for U and 1 for V.
  4. Group **Settings**:
     - radios `Auto` and `Manual` (`tool+0x2fc`, slot `SetAutoSettings(bool)`);
     - `Size` and `Offset` as CQVector3Editor (three line edits with red, dark-green and blue strips), bound to `+0x31c..+0x324` and `+0x310..+0x318`. Both are **enabled only in Manual**.
  5. Group **Mapping**:
     - `U Axis Repeats` and `V Axis Repeats`: QLineEdit with QDoubleValidator, bound to `+0x308` and `+0x30c`;
     - each has a `World` checkbox. World is checked when the value is 0. While World is checked the edit is disabled and shows `1`.
  6. Stretch.
- **Defaults [D] (ctor inlined in CreateTools):**
  - Auto (+0x2fc = 1);
  - Primary = V (+0x304 = 1);
  - projection 1 = **Cylinder** (+0x300 = 1);
  - size 1,1,1 and offset 0.
  - `+0x308` and `+0x30c` are not written there, but both are 1 (World unchecked) once the panel is built [D 2026-12-24]:
    the build's refresh `0x1802aff40` moves the combo from Plane to Cylinder with its signals live, and
    `UpdateToolOperationFromUI` then reads the new widgets (World unchecked, text "1"). TEXTURE_PROJECTION.md §1.
- **Conditions [D].** No visibility conditions. The bound commands are std::function commands with no enable predicate, so every button is always enabled. Size / Offset are enabled only in Manual (refresh); a repeat edit is disabled while its World box is checked.
- **Behaviour [D].** Slots, refresh semantics (refresh runs only from the build and the slots), the vector editors' middle-button scrub (the only path that applies Size / Offset), the commands, the gizmo, the projection maths and the render are in `TEXTURE_PROJECTION.md`.
- **Port [D].** `web/src/features/texture-projection/` (`components/TextureProjectionToolPanel.tsx`).

### Displacement Tool (ToolMeshDisplacement, tool 13)

- **Widget [D].** `CQToolMeshDisplacementUI` (QWidget, 0x148 bytes). It is created fresh by vf14 `0x1802ea120` (stored in `tool+0x1128`), built by `0x18026f340` and filled by `0x180270d00`. vf15 `0x1802ea2d0` only clears the pointer.
- **Mode buttons.** Group **Displacement tool** holds two rows of four 24x24 auto-raise icon-only checkable buttons, from the table `0x182280230`. Each row is gated by `HammerGameSettings_IsFeatureEnabled(mask)`, and mask 1 means all games:
  - Push Pull (ModePushPull, mode 0), Flatten (1), Move (2), Inflate (7);
  - Clay (3), Pinch (6), Erase (5), Smooth (4).
  - The 9th row, Paint Terrain (mask 4, Dota), lies outside both 4-item loops and is never built.
  - The checked button is the one whose mode id equals `tool+0xf8` (`0x180270b10`).
- **Group Sculpt.** Labels are 120 px wide.

  | control | type | range | bound to |
  |---|---|---|---|
  | Radius | CQSliderLineEditFloat | 4..1000 | per mode |
  | Strength | slider | 1..100 | per mode, shown x100 |
  | Offset | slider | 0..100 | per mode, x100 |
  | Smooth amount | slider | 1..100 | shared `+0x108`, x100 |
  | Normal mode | combo: Average, Screen, Mouse down, X, Y, Z | | per mode |
  | Flatten mode | combo: Center(0), Lower(2), Raise(1) | | shared `+0x104` |
  | Update Plane | checkbox | | per mode |
  | Save Radius | checkbox | | per mode |
  | Exclude Backfaces | checkbox | | per mode |

  The per-mode block is `tool + 0x28*mode + 0x110..0x136`.
- **Group Brush.**
  - `Preset` combo: Smooth, Linear, Sharp, Round, Hard (`0x181e33dd0`).
  - `In Weight`, `Out Weight`, `In Slope`, `Out Slope`: CQSpinBoxDouble 0..1, step 0.01.
  - A falloff-curve QLabel image.
- **Group Apply Displacement To.** Radios `Everything` (default) and `Selected Objects` (`tool+0x17a4`). Then the checkbox `Highlight Selected Objects` (default on, `+0x17a5`), which is enabled only while Selected Objects is checked.
- **Enable rules [D] (`0x180270d00`), where mode = `tool+0xf8`:**
  - Flatten mode and Update Plane: mode == 1;
  - Strength: mode != 4 (Smooth);
  - Offset: mode is 3, 6 or 7 (Clay, Pinch, Inflate).
- **Defaults [D] (ctor `0x1802e9300`, mode-0 block):**
  - radius 64, strength 0.5, offset 0.5, weights 0.5, slopes 0;
  - Update Plane 1, Exclude Backfaces 1;
  - smooth amount 0.5.
  - `+0xf8` is written as 9, so the starting mode is not settled. Activation may set it.

### Mesh Projection Tool (ToolMeshProjection, tool 34)

- **Widget [D].** `CQToolMeshProjectionUI`, a QGroupBox **Project Mesh** (0x78 bytes, `+0x30` = tool). It is created fresh by vf14 `0x18033d090` (stored in `tool+0x1a8`), built by `0x1802908b0` and filled by `0x180292060` from the settings at `tool+0x138`. vf15 `0x18033d1e0` clears the pointer. The hotkey table in `0x1802908b0` belongs to this tool.
- **Content, in order [D].** Each slider is a right-aligned 80 px label with a tooltip, plus a CQSliderLineEditFloat (`0x1802906d0`):

  | slider | range | bound to | tooltip |
  |---|---|---|---|
  | `Surface Offset: ` | 0..10 | `+0x13c` | "Distance to offset the final position back along the projection direction" |
  | `Normal Offset: ` | 0..10 | `+0x140` | "Distance to offset the final position along the surface normal at the point of intersection" |
  | `Start Offset: ` | 0..1000 | `+0x144` | "Distance to offset the trace starting location backwards along the projection direction" |
  | `Max Distance: ` | 0..10000 | `+0x148` | "Maximum distance the new positions can be from the original position" |

  - The last two also get `0x181326530` with 2.0 and 4.0: slider `+0x38`, the exponent of the slider curve (value = min + (pos/10000)^exp·(max − min), docs/re/MESH_PROJECTION.md §7). Ported: `features/mesh-projection/components/MeshProjectionToolPanel.tsx`.
  - Each slider edits through undoable `Adjust …` / `Set …` slots.
  - Then `Direction:` combo: View Direction, Surface Normal, Worldspace Down, Object Space Down (`0x18227b7c0`, `+0x138`).
  - Then `Hit Backfaces: ` label plus a text-less QCheckBox (`+0x14c`).
- **Key/Operation table.** CQHotkeyTable, height 180, key column 140:

  | key | operation | command |
  |---|---|---|
  | [Space] | Update Projection | UpdateProjection |
  | [Enter] | Apply and close tool | Finish |
  | [Esc] | Cancel | Cancel |

  The keys come from the first ToolMeshProjection binding of each command. Finish also has NumEnter.
- **Defaults [D].** Direction 0, offsets 0, max distance 10000, Hit Backfaces off.

### Asset Spray Tool (ToolAssetSpray, tool 14)

- **Widget [D].** vf14 `0x1802cbd50` builds a fresh `CQAssetSprayUI` each time. It is a QGroupBox **Asset Sprayer** (`0x18026b820`), stored in `tool+0x128`, and edits the brush from `0x1802ccb20`. vf15 is a nullsub.
- **Content, in order [D]:**
  1. `CQAssetSprayCommonUI` (`0x180266fd0`):
     - **Reproject All**: CQBindableCommandPushButton for ToolAssetSpray/ReprojectAll. The command has no binding, so the button has no key;
     - **Select Sprayed Objects**;
     - row with **Load Preset**, **Save Preset**, **Clear Brush Settings** (`*.spray` file dialogs);
     - group **Spray**, four label + CQSlider rows, labels set by the slots (`0x180080a80`):

       | label | range |
       |---|---|
       | `Count Min: %d` | 0..50 |
       | `Count Max: %d` | 0..50 |
       | `Spacing: %.2f` | 0..256 |
       | `Brush Radius: %.2f` | 0..1024 |

     - checkboxes `Constant density` and `Do not place on models` (slot SetOnlyHitMeshes);
     - group **Erase**: `%d%%` + slider 0..100 (stored /100).
  2. `CQSprayedAssetsListUI`: a scroll area with one `CQSprayedAssetElementUI` (`0x180268980`, QGroupBox, max width 360) per brush element. Each element has:
     - thumbnail, browse button (tooltip `Open Local Browser`), collapse arrow;
     - asset name, then min/max headers;
     - slider pairs:

       | label | range |
       |---|---|
       | `count mul (%.1f,%.1f)` | 0..500, x100 |
       | `scale (%.1f,%.1f)` | 0..500, x100 |
       | `pitch (%.0f,%.0f)` | 0..360 |
       | `yaw (%.0f,%.0f)` | 0..360 |
       | `roll (%.0f,%.0f)` | 0..360 |

     - `spacing mul (%.1f)` 0..500;
     - `Master Up`: three `%.2f` line edits;
     - `Up Influence: %.2f` 0..100;
     - a red bold `Disabled` label when the element is disabled;
     - context menu `elementcontextmenu`: Remove / Disable / Enable.

     The list always ends with a placeholder element (thumbnail, browse button, `Drag asset here to add a new element`).
  3. `CQSprayedAssetPreviewUI`, a QGroupBox **preview** (max height 300) with a tool-scene preview.
- **Unsettled.** The initial text of the Spray/Erase value labels. The ctor gives them `empty`, and they are replaced only when the slot runs. It depends on whether `CQSlider::SetValue` (`0x18133d4d0`, called with flag 0) emits valueChanged. Brush default values were not traced.

### Paint Tool (ToolPainting, CToolPainting, tool 11)

`vf14` (`0x18034bd00`) builds a new `CQPaintToolUI` (`0x1802984a0`, 0x140 bytes) into the panel every time, stores it at `tool+0x218`, then runs `UpdateFromSettings` (`0x180299da0`) with the settings block `tool+0x254` and `RebuildPaintTargets` (`0x18034ae00`). `vf15` only clears `tool+0x218` [D]. Settings defaults come from `0x180347c70` [D]. No game-feature gates in any of this code [D].

Panel, top to bottom [D]:

1. **Untitled group** (`+0x118`, hidden at build). `CToolPainting::vf29` (`0x180352db0`) shows it when `0x180a1cb50(tool+0x248,0)` reports that painted models changed. Inside: a `CQStatusWidget` with "Models have been modified, vertex paint data may appear incorrect until remapped.", then **Remap Vertex Paint Data** (`HammerEditorSession/ShowRemapVertexDataDialog`) and **Ignore**. Ignore sets `tool+0x251` and hides the message and itself.
2. **Paint On**: five radios whose text is set on every update: "Everything", "Selected Objects (%d)", "Selected Faces (%d)", "Selected Edges (%d)", "Selected Vertices (%d)" (limit mode 0-4, default 1). Then **Back-Facing Surfaces** (off), **Limit To Active Material** (on), **Trace Against Bounding Box** (off).
3. **Visualization**: **Show Verts**, **Highlight Paintable Selection**, then a row with **Debug Mode** and a channel combo "Channel 0 (R)".."Channel 3 (A)". The combo is enabled only while Debug Mode is checked.
4. **Painting**:
   - Buttons **Flood Fill**, **Reset to Default**, **Invert** and **Remove Paint Data** (`ToolPainting` FloodFill / FloodDefault / Invert / Remove). Remove Paint Data is enabled only for limit mode < 2.
   - **Paint Mode:** combo.
   - The panel for the current mode.
5. A red error label and a "does not support vertex painting" label, both hidden by default.

**Paint Mode items** (`0x18029a750`, from the active material's compiled vmat) [D]:

| item | data | offered when |
|---|---|---|
| Color | 0 | int attr hash 0x643bc8aa is set |
| Alpha | 1 | int attr hash 0x405db7ef is set |
| Detail Density | 5 | any string attr in the 4-hash table `0x182217f80` is set |
| Blend | 2 | kind 1: `VertexPaintHeightBlend` (0x5ab80161, name verified by hash) is unset, and exactly one of `VertexPaintUI2Layer`..`UI5Layer` is 1 (that gives 2-5 layers). `VertexPaintUILayerOrderBGRA` swaps the labels. Also kind 1 when attr 0x27952524 is set, which adds an extra layer "Wetness" at channel 3. |
| Height Offset | 4 | kind 2: `VertexPaintHeightBlend` is set and `VertexPaintLayerCount` is 1-4; the layer mask comes from `VertexPaintHeightBlend_Layer%i` (default 1) |

Visibility of the Painting group and the two labels [D]:

- The Painting group is hidden, and "The active material does not support vertex painting." shows, when the blend kind is 0xff, or when it is 0 with neither Color nor Alpha (so Detail Density alone is not enough).
- The red "ERROR: The painting material reported multiple blend states - this is probably a shader bug." label shows for kind 0xff: more than one UI<N>Layer set, or LayerCount out of range.

`RefreshActiveMaterial` (`0x180353060`, run on Activate) keeps the current mode while it is still offered. Otherwise it picks Blend/Height Offset first, then Color, then Alpha, then Detail Density [D]. Only the selected mode's sub-panel is visible (`0x18029a410`). Slot 3 (`+0x60`) is never created [D].

**Sub-panels.** Each is a `CQBaseMaterialPaintParameters`. Brush rows are **Radius:** 10..1000 (default 200), **Strength:** 0..1 (1), **Hardness:** 0..1 (0.5). The labels' tooltips are "[%s] Drag (horizontal)" / "[%s] Drag (vertical)" with the ScaleBrush key, and "[%s + %s] Drag" with AdjustHardness + ScaleBrush [D].

| mode | group title | own controls | brush | Noise | Bake AO |
|---|---|---|---|---|---|
| Color | Color Painting | Color: swatch (default black, alpha 1) | yes | yes | yes |
| Alpha | Alpha Painting | Alpha Value: 0..1 (1) + preview swatch | yes | yes | yes |
| Blend | (none) | HLine, then channel rows 4..0: checkbox (label from `0x181e29bd0`, RGBA or BGRA, or the extra-layer name), 0..255 slider (hidden for channel 0), 50x50 preview (click = enable this channel only, right-click = disable it). A row is visible when channel < layer count or an extra layer uses it | yes | no | yes |
| Height Offset | Height Offset | Allow lowering heights (on); four 50x50 previews "Layer 1".."Layer 4", layer i visible when i < LayerCount and its mask bit is set | yes | yes | yes |
| Detail Density | Detail Density | Value: 0..1 (1) | yes | yes | no |

**Noise** group (`0x180296530`):

| control | range / items | default |
|---|---|---|
| Noise Type: | None, Fractal | None |
| Brush Relative: | checkbox | on |
| Seed: | -100..100, 0 decimals | 0 |
| Octaves: | int 1..4 | 1 |
| Intensity: | 0..3 | 2 |
| Scale: | 0.1..5, 1 decimal | stored 0.03, shown as -log10 |

A noise preview sits beside these controls.

**Bake Ambient Occlusion** group (`0x180297310`):

| control | range / items | default |
|---|---|---|
| Trace Mode: | Trace against selection, Trace against world | first item |
| Trace Distance: | 16..2048 | 1024 |
| Trace Offset: | 0.001..1 | 0.01 (0x3c23d70a) |
| AO Strength: | 0..1 | 0x3e124925 (the float nearest 1/7) |
| Auto Ground Plane: | checkbox | off |
| "Sqrt Trace Samples: %d" | int 2..25 | 10 |

The group ends with the **Bake Ambient Occlusion** button (`ToolPainting/BakeAmbientOcclusion`). The defaults [D] are written per paint mode by the CToolPaintingSettings constructor `0x180347d40` (6 blocks at settings+0x8, +0x58, +0xa8, +0x108, +0x168, +0x1b0; within a block +0x24 trace mode 0, +0x28 sqrt samples 10, +0x2c distance 1024.0, +0x30 offset 0.01, +0x34 strength 0x3e124925, +0x38 0, +0x3c ground plane = 0). The slots (qt_static_metacall `0x180086620`, cases 3..8) write the active mode's block (settings+0x4 = mode) and call `0x180299da0` to refresh the panel from it.

### Tools without a panel

Polygon (`CToolPolygon`, vtable `0x181e3d468`), Mirror (`CToolMirror`, `0x181e38ac0`) and Place Locator
(`CToolLocator`, `0x181e370f8`) keep the CBaseTool nullsub in slots 14 and 15. Their Tool Properties page is an
empty widget [D].

## Viewport text [D]

Build 20261112. Every screen-pass text of the map views (tool labels, dimensions, measurements: FUN_181418ca0 and
FUN_181415d70 → a CTextSceneObject) is drawn with the view's font, which CMapViewMgr::RenderView (0x180184810)
makes through FontManager_001 vf 0xb8 whenever nViewportFontSize (DAT_1824c9494; Options "Font size for text in
2d and 3d viewports", key `ViewportFontSize`, default 14) changed since the last paint:
- name "HammerViewportFont%i", face **Courier New**, tall = the size clamped to 8 … 64;
- weight from the unclamped size: 400 below 16, 500 below 24, 550 (0x226) below 32, else 600;
- flags 0x200.
FontManager_001 and TextLayout_001 live in materialsystem2.dll. Its CWin32Font::Create (0x180054c00, game build of
2026-12) reads the flags as Source's FONTFLAG_*: bit 0 italic, 1 underline, 2 strikeout, 3 symbol charset, 4
antialias (+0x3b), 6 rotary, 7 drop shadow, 8 additive, 9 outline (+0x34). It calls CreateFontA(tall, 0, 0, 0,
weight, italic, underline, strikeout, charset, 0, 0, quality = 3 + antialias, 0, face): without 0x10 the glyphs are
NONANTIALIASED_QUALITY (aliased), and tall goes in positive, so it is the cell height (ascent + descent) in the
view's own pixels. Nothing scales it with the view size or the display scale: a resize changes only where the
text is. Layout (TextLayout_001 vf15 0x1800603d0): without a screen rect (descriptor +8 = 0) the alignment fields
are not read; ScreenText.tsx has the placement.
A character above 0x20 has a quad; one that V_iswcntrl takes (0x7f .. 0x9f, 0xad, the zero-width and direction marks) has
no advance (0x180060830, 0x18004aba0, tier0 0x18000a630), so the next one lies on it. A text is drawn only when its
top-left corner (x, y - h/2) or the bottom-right corner of its measured size is strictly inside the viewport (hammer
0x18143c7d0). The measured size (0x180060200, 0x180060290) is the longest line's characters times the advance of 'W', and
the lines times the height. Port: `gdi-font.ts`, `viewport-font.ts` `textInView`.

Glyphs (CWin32Font, materialsystem2 0x180054c00 / 0x180055b00 / 0x180055150; the same code as Source's vgui
CWin32Font): GetCharABCWidthsW then a −= outline, b += 2 · outline, c −= outline; the font's height is tmHeight +
2 · outline. Aliased, GetCharRGBA moves to (−a, 0) (text align TA_UPDATECP), ExtTextOutW's the one character white
on black into the DIB, copies its texels [outline, b − outline) × [outline, height − outline) into the b × height
texture with alpha from luminance (0.34 r + 0.55 g + 0.11 b; a tab blank), then ApplyOutlineToTexture makes every
empty texel with a glyph texel among its 8 neighbours opaque black. GDI (measured on Windows 11): weights 400 … 550
get Courier New's regular face, 600 the bold one (courbd); tmHeight snaps to the font's hinted sizes (9 … 11 → 8,
13 → 12, 64 → 63, …); advances are whole pixels (7 at 14).

Port: `tools/re/viewport_font.py` runs that GDI path for tall 8 … 64 and characters 32 … 126 and writes
`web/src/data/viewport-font/courier-new-<tall>.json` (each glyph's adjusted a, b, c and texture bits; regenerate on
Windows). `features/viewport/gdi-font.ts` adds the outline per glyph and lays the quads out at pen + a, advancing a +
b + c, later quads covering earlier ones; `viewport-font-data.ts` loads a size's file when first needed;
`components/ScreenText.tsx` shows the texels a device pixel each, at device-pixel positions, the line top half the
font's height above the point. The other characters are in a second file per size, `viewport-<tall>.bin`, loaded
when a text first has one: the font manager gives 0 .. 0x52f to Courier New and 0x530 .. 0x10ffff to **Tahoma** at the same
tall, weight and flags (end of 0x180054c00: 0x180055043, 0x180055084; lookup 0x1800476f0). A Tahoma glyph's texture has
Tahoma's cell height and the quad Courier New's (0x180061580), so it is stretched where they differ (17 of the 57 sizes,
not at the default 14) and filtered linearly between two rows: 0x18006ba45 sets
sampler 0 to filter 0xff, wrap (rendersystemdx11 0x18001b4c0), the user's `r_texturefilteringquality` (SHADERS.md), on a 1024 × 1024 page of one
level (0x18004fa90) with one white, empty texel between glyphs (packer 0x180080b20): `gdi-font.ts` `stretched`; the browser's
own layering mixes such a half covered pixel with the view in coded values [browser]. Characters neither
font has draw as the font's box; Windows may link another font in for them (Chinese, Japanese, Korean), which is a setting
of the machine, not of Hammer. The line code
(0x180060830, quads 0x180061580) puts each quad at pen + a, the pen advancing by a + b + c (0 for a control character),
in string order; characters up to 0x20 have no quad; '\n' starts the next line one font height down, '\r' is nothing [D
2026-12-23]. The draw 0x18006b850 rounds every corner once, floor(viewport origin + position + corner + 0.5), so an odd
font height does not shift the line by a pixel (the port rounded position and half height apart; fixed, `textTopLeft`).
The texture page is white with alpha 0, a glyph's texels have alpha 0 or 1 (aliased) and the shader is `ui.vfx`
(materials `renderui.vmat`), depth test off: an opaque texel covers what is under it. ui.vfx's file has
BlendEnable 1, SrcBlend 4 and DstBlend 5 without F_ADDITIVE (source alpha, inverse source alpha) [D 2026-12-25].

## Hammer Options [D]

Build 20261112. `CQHammerOptions` (ctor `0x1801e3fd0`, vtable `0x181e0ec00`), opened by Tools > `&Options...`
(slot `ShowOptions()`, `0x1801d56e0`): one instance (a QPointer at main window +0x580/+0x588), built only when
none is alive, then `show()` + `raise()`; modeless; `WA_DeleteOnClose`, so it copies the settings in again
the next time it opens.

- Title "Hammer Options". A QListWidget of the pages, fixed width 120, beside the current page; below, a row
  with a stretch, Apply, 20 px, Ok (`setDefault`), Cancel.
- Size: the show handler (vf38 `0x1801e4da0`) resizes to 800 x 700 and moves the dialog to the centre of its
  parent when `g_pSourceControl` is set. That pointer is the VP4003 interface from the connect table at
  `0x181a3bb40` ({name, pointer} pairs); CS2 ships `bin/win64/p4lib.dll`, which provides VP4003, so it is set.
- Pages (table `0x18227b4e0`, 7 records `{char name[40]; int flags}`, all flags 1 so all shown via
  `0x18097d790`): General, Textures, View 2D, View 3D, Tools, Import / Export, Key Bindings.
- Metacall `0x1800799b0`: 1 = show page 6 (Help > Show &Key Bindings...), 2 ApplyClicked = `0x1801e4e50`,
  3 CancelClicked = reject, 4 OkClicked = `0x1801e4e50` then accept, 5 SelectionChanged(row) = show that page
  (`0x1801e5590`).
- Pages 0-5 (`0x1801e4680`): the tool property editor bound to one struct each:
  `GeneralOptionsEditableData_t` (dialog +0xd8, attribute table `0x1803d6f90`), `TexturesOptionsEditableData_t`
  (+0x110, `0x1803d93d0`), `View2DOptionsEditableData_t` (+0x138, `0x1803db370`), `View3DOptionsEditableData_t`
  (+0x148, `0x1803dc080`), `ToolsOptionsEditableData_t` (+0x1a0, `0x1803de560`),
  `ImportExportOptionsEditableData_t` (+0x1ac, `0x1803dff70`). `ColorOptionsEditableData_t` (+0x118,
  `0x1803d99e0`) is copied in and out but has no page.
- Rows: attribute-table order; label = the attribute's display name (+0x38, vf19). Every attribute is edit kind
  0 (+0x28) with no range, so bool = check box, int / float = plain field, string = text field. The export ints
  are enums with `MPropertyFriendlyName` items (FBX unit Centimeters 0 / Inches 1, `0x181e51a50`; default
  format DMX 0 / OBJ 1 / FBX 2, `0x181e51910`; encoding Text 0 / Binary 1, `0x181e51990`). Default Material
  Name has metadata `AssetBrowse( vmat )`.
- Copy in `0x1801e5690` / back `0x1801e4e50` map each row to its CHammerSettings field; keys and defaults are
  the loader's (`0x180848e30`, sections General, 2D Views, 3D Views, Tools, BuildMap, Export). The full table
  with keys, defaults and conversions is `web/src/features/options/options-fields.ts`. Quirks kept: FOV is an
  int row over the float setting; the loader reads both SSAO scales as bools (default 1) and stores `(float)b`;
  Apply turns a zoom-sensitivity-by-mouse-move of 0 into 1 (also in the dialog) and clamps the selection
  overlay alpha to [0.003960784, 1] (the setting only); FBX unit and encoding are stored as `(0 < v)`, the
  default format clamped to [0, 2]. Apply then refreshes the app (`0x181481320`) and posts settings-changed
  events (`0x180848220` 4 and 0x1b). The settings reach disk when the saver runs (app exit).
- Saver keys (`0x18084c2c6`) equal the loader's except "Save changes when building map" (loader: "Save changes
  when building the map"), so that row never loads back and starts off after a restart.
- Solid / Point / Path Entity: copy-in goes through getters (`0x180847840 / 820 / 800`) that return the game's
  class when the setting is empty (game settings from gameinfo's Hammer block, `0x18097cb80`; base CS2:
  trigger_multiple, info_player_start, and the loader's fallback path_generic); Apply goes through setters
  (`0x18084b5c0 / 4f0 / 420`) that store "" for a class equal to the game's (`V_stricmp_fast`). (Both found
  first by the General-page session, branch `claude/cranky-haslett-ca8ed0`.)
- Key Bindings (`0x181326f20`): "Find:" and a line edit over a read-only QTableView (edit triggers 0, whole
  rows, alternating colours, vertical header hidden, rows 22 px, sections 200 px, last stretched) through a
  QSortFilterProxyModel (filter column -1, case-insensitive, `setFilterWildcard` from the line edit). Columns
  Context / Command Name / Input Sequence (`0x1813273e0`), one row per binding of the input bind manager.
  Sorting is enabled before the rows go in, so they come sorted by the header's default indicator (column 0,
  descending; the proxy's string compare is case-sensitive, not locale-aware).

Port: `web/src/features/options` (Tools > Options..., Help > Show Key Bindings...). The browser keeps the
settings in `utils/saved-settings.ts` under Hammer's keys (loads by the loader's, saves by the saver's; the two
GridIntensity keys carry their section), saved on Apply / Ok since a browser tab has no exit;
VertexSnapRadius and BackPlane also go into the editor store on Apply. The browse button of Default Material
Name opens the Asset Browser on materials and a dragged material replaces the text [browser stand-in for the
asset picker].
