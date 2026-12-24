# View context menu (right click)

hammer.dll **20261124**, read from `tools/re/binaries/hammer_20261124.dll` disassembly [D] unless marked.
Browser port: `web/src/features/context-menu/`.

## 1. Flow

1. `MapView/ShowContextMenu` is bound to **RMouse** (`hammer_key_bindings.txt`). `Camera/MouseControlCamera2D/3D`
   share the chord. Both begin; both are **held** because the chord holds a mouse button: the
   CActiveCommand ctor `0x181305ac0` sets `+0x38 = chordHasMouseButton(0x181343bd0: ButtonCodes 0x67..0x6b) ||
   (cmd+0x28 & 7)`, and `BeginCommand 0x18130c810` only executes at once when `+0x38 == 0`.
   So a click (no 5 px drag) executes ShowContextMenu on release, and a drag is a camera move.
2. `CMapView::Cmd_ShowContextMenu 0x180179860` (execute slot +0x180) calls the active tool's
   `ShowContextMenu(view)` (vf52, +0x1a0) and sets `view+0xd6 = 1`.
   - `CBaseSelectionTool::vf52 0x1800ce380` (CToolSelection, CToolPath, CToolPhysics):
     `SelectObjectsAtPoint(view, cursor, op 5, 1)` `0x18016fd50`. Op 5 replaces unless everything hit is
     already selected (SELECTION.md).
   - poly tools `0x18036b480`: tool vf60, then `SelectComponentAtCursor(5, view, cursor, bAlways 0)` (vf63):
     a hit component that is not selected becomes the selection; a miss changes nothing.
   - every other tool: nullsub `0x180070df0`.
3. After the view's next frame (`0x180183936`) the flag is cleared and `[view+0x60]->vf3` runs:
   `CQMapView::ShowContextMenu 0x180229da0` (the IMapViewWindow vtable of CQMapView).

## 2. ToolContextMenuItem_t (0x30) and the filler

Append: `0x1800f9be0` (CUtlVector, stride 0x30). Fields: `+0 kind`, `+8 IContextMenuOperation*`,
`+0x10 bind target`, `+0x18 command hash` (MurmurHash2, seed 0x31415926, of the lower-cased command name,
often computed inline via `0x1800a62e0`), `+0x20 label (CUtlString)`, `+0x28 checkable`, `+0x29 checked`,
`+0x2a enabled`.

`0x1814cacd0(menu, list)` (returns the item count):

| kind | QMenu result |
|---|---|
| 0 | `0x18130af80` CQBindableCommandAction(target, hash, label), setEnabled(+0x2a) |
| 1 | QAction(label) → `ExecuteOperation()`, setEnabled/setCheckable/setChecked |
| 2 | addAction(label) |
| 3 | addSeparator |
| 4 | addMenu(label) (setEnabled +0x2a), pushed |
| 5 | pop |

## 3. CQMapView::ShowContextMenu 0x180229da0

Nothing when the doc is missing or `view+0x528` is set.

**Game view** (`CMapView+0x84 == 4`): Reload Map (`ReloadMapInEngine`) or Load Map In Engine (by
`0x180149050`), Unpause Game / Pause Game (when the engine runs), an entity submenu (`0x1801b8f50`,
"No Engine Entity" when none), then All commands. The browser's Game pane is not a map view.

**Map views**, in order:
1. `activeTool->BuildContextMenu(tool, view, list)` (vf53 +0x1a8), filled by `0x1814cacd0`; a separator
   if it returned items.
2. Center view on selection: `Camera/SnapCameraToSelection` (target view+0x500).
3. Lift Material Under Cursor `MapView/MaterialTraceLift`, Lift Model Under Cursor `MapView/ModelTraceLift`.
4. "Assets under mouse" submenu (vtable `0x181e042a8`; `DoTraceAndPopulate 0x1801a3430` on aboutToShow):
   `GatherAssetsUnderCursor 0x180179fa0` at the opening position; one submenu per asset titled with its
   name, built by the Asset Browser (`[0x182737c08]->vf 0x68`, CQAssetMenuHelper, ASSETBROWSER.md §1.4)
   plus Hammer's `CHammerApp::vf0 0x180128120` operations: Select Objects Using Asset(s) (any asset),
   List Map Objects Using Asset and Assign To Selection (exactly one), Select Faces Using Material (one
   vmat). None: a disabled "(No assets under mouse)". Where Hammer's items sit in the asset menu [gap].
5. Asset tag view only (`[0x182737c28]->vf 0x2a8` and draw mode `+0x88 == 8`): separator + `0x1801a38e0`.
6. Unless the selection mode (`0x180089690`) is 3 Vertices or 4 Edges: separator, Cut / Copy (enabled
   when `CSelection::IsActiveSetEmpty 0x1808a0110` is false), Paste / Paste Special (enabled when the
   clipboard is not empty, `0x1809f2510`), all on `HammerEditorSession`.
7. Separator, "All commands" (CQInputBindMenu, `0x18130c7c0` → ctor `0x181346df0`: icon
   bind_command_list.png, a filter line edit, a toolbar with Visit Developer Help URL / Show Key Bindings /
   About..., `UpdateMenu` on aboutToShow: one submenu per active bind target (`0x1813478e0`, icon
   bind_command_target.png), or with filter text a flat "%1: %2" list filtered with `V_stristr_fast`
   on target and command).
8. `move(cursor)` (`0x18130ec40`), `exec()`.

## 4. CToolSelection::BuildContextMenu 0x18039caf0

### 4.1 Counters (one pass over the selected objects)

| counter | rule |
|---|---|
| +0x28 objects | list size |
| +0x20 meshes | vf 0x138 non-null; overlay flag `+0x1068` (starts 1) cleared when a face material is not an overlay (`0x1809eb130`); +0x50 meshes with `0x1809dcab0` (deformers) |
| +0x5c entities | vf 0x770 CMapEntity; +0x30 classname light_spot / light_ortho / light_omni; +0x24 entities with a model (`0x1800cf2d0`) that vf 0x170 does not exclude |
| +0x44 / +0x54 | vf 0x110 true: CMapPrefab → +0x54 (+0x2c under version control `0x18149be10`, +0x58 savable `0x18097f990`), else instance +0x44 |
| +0x6c / +0x38 / +0x48 | CMapTileMesh / CMapSmartProp / vf 0x118 groups |
| +0x60 / +0x64 / +0x68 | CMapPath / classname path_particle_rope / CMapCable (inside the path branch) |
| +0x34 / +0x3c | CMapPathNode / a helper that is an IViewAttachTarget (`0x18017bd50`: frustum, wirefrustum, camera_path, camera_path_node, savedcamera_frustum) |
| +0x4c / +0x40 | any pose data (`0x180863f20`) / any particle system (vf 0x580) |
| r15b | any paint data (`0x180193120` list, `0x180192ca0`) |

### 4.2 Items (S = HammerEditorSession, T = ToolSelection)

Game gates for CS2 (id 7): `0x18097c860` smart props true; `0x1808480a0` (feature mask 2) false;
UsesBakedLighting 1; BakeOnlyCubemaps 0; `0x18097c9e0` tiles false.

- **Selected objects** (enabled objects > 0): Show Object Properties T, Create Selection Set S, Select Similar
  Objects S, Replace Objects With Instances T (n>0), [smart props] Replace Objects With Smart Props T (n>0);
  [view given] sep, Attach Object To View S (n==1, view type > 2), Attach View To Object S (n==1,
  view-attachable==1, view type > 2); sep, Create Model From Selection S (n>0), Create Bounding Mesh Around
  Selection S (n>0), [mask 2] Create Smart Prop From Selection S (models>0 || smart props>0), Export
  Particle Snapshot S (n==1 && particles); sep, New Prefab From Selection (Maintain World Offset) S, (Center
  On Origin) S, Convert Instance To Prefab S (instances==1), Replace Instance With Prefab S (instances==1),
  Create Instance S, Collapse Instances S (instances>=1); sep, Group Selected Objects S (n>1), Ungroup
  Selected Groups S (groups>=1), Convert To Weighted Group S (groups>=1); sep, Remove Paint Data S (paint),
  Reset To Bind Pose S (pose); [baked lighting] sep, [!cubemaps only] Bake Lighting S, Bake Cubemaps S,
  Clear Baked Lighting / Clear Cubemaps S (`ClearLightingOnSelection`).
- **Selected meshes** (meshes>0): Merge Selected Meshes T (>1), Separate Mesh Components T (>0), Bake Mesh
  Deformers T (deformers>0), Set Origin To Pivot T, Set Origin To Center T, Tie To Entity S, Untie From
  Entity S (`MoveToWorld`), Convert To Overlay S (overlay flag), [tiles] Create Tile Meshes S.
- **Selected prefabs** (prefabs>0): Edit In Place S (==1), Open In New Session S, Collapse S, Reload From
  Disk S, Save S (+0x58>0), Add To Version Control S (+0x2c < prefabs), Check Out S (+0x2c>0).
- **Selected entities** (entities>0): Convert Models To Editable Mesh S (`MovePropsToWorld`, models>0); the
  helpers' items (§4.3); [legacy lights>0] Convert to Barn Door Lights... S; sep, Update Local Offset T,
  Reposition To Match Local Offset T (entities>0).
- **Selected paths** (paths>0 || path nodes>0): Split Into Path Per-Segment, Merge Paths, Reverse Paths
  (paths>0), Split By Selected Nodes (nodes>0); sep, Convert To Static Cables (paths == ropes), Convert To
  Editable Mesh (paths == cables). All S. The equality tests enable both with nothing selected.
- [tiles] **Selected tile meshes**: Convert To Standard Meshes, Collapse Tiles, Randomize Tiles, Select
  Invalid Tile Faces.
- [smart props] **Selected smart props** (smart props>0): Collapse Smart Props T, Randomize Choices S, Reset
  Configuration T, Re-evaluate T.

### 4.3 Entity helpers: CBaseHelper vf59 GetCustomCommands

`0x18039c570` calls it once per helper class among the selected entities. Overrides:

| FGD helper → class | items (kind 1 operations) |
|---|---|
| `light` → CLightHelper `0x1807dc860` | Estimate Lighting From HDR Skybox... |
| `cubemap` → CCubemapHelper `0x1800f99f0` | Add Edge Fade to Environment Probe... (an entity has edge_fade_dists, box_mins, box_maxs); Write Custom Cubemap... (one node) |
| `mover_helper` → CMoverHelper `0x18018fc30` | Create Mover Path, Create Linear Mover Path |
| `ranger_trap_cables` → CRangerTrapCableHelper `0x1802b4fb0` | Toggle Trap Cable On/Off, Reset Trap Cable Attach Points |

Helper names come from the static registrations `jmp 0x18080c810` (name, factory).

## 5. Component tools

All bind commands on the tool (Invert Selection / Select All are HammerEditorSession commands).

- **Edge** `0x18036b4f0` (n = selected edges, open = `0x180916b90`: edges with a side without a face,
  `0x180925650` → `0x180cce320`): Merge Edges `Merge` (open>1), Split Edges `Split` (n>0), Bridge Edges
  `BridgeTool` (open>1), Fill Hole `CreatePolygonFromEdges` (open>0), Connect Edges `Connect` (n>1), Bevel
  Edges `BevelTool`, Dissolve Edges, Collapse Edges (n>0); sep; Select Loop, Select Ring, Select Ribs,
  Invert Selection, Select All (n>0), Move To Furthest `MoveToFurthestEdge`.
- **Vertex** `0x180391b00`: Merge Vertices `Merge` (n>1), Connect Vertices `CreateNewEdge` (n>1), Bevel
  Vertices `Bevel` (n>0); sep; Select Loop (n>1), Invert Selection, Select All (n>0), Move To Furthest.
- **Face** `0x18037e090`: [selected CMapTileMesh] a "Tiles" submenu (Select Tile Faces ▸ Matching tileset /
  Matching properties, Show Tile In Set, Collapse Tiles, Pick Next/Previous/Random Tile) and a separator;
  Bridge Faces `BridgeTool` (n==2), Thicken Faces (n>=1), Combine Faces (n>1), Collapse Faces, Detach Faces,
  Extract Faces (n>0), Merge Meshes (n>1), Apply Material `ApplyMaterialToSelection` (n>0), Move To
  Furthest, Screen Reflect `ReflectPie`; sep; Select Loop, Invert Selection, Select All; sep; Invert Mesh
  `FlipNormals`, Remove Bad Faces, Replace Textures.

The Outliner's `OnShowContextMenu(QPoint)` (`0x1802308cf`) reuses the active tool's builder with no view
(so no Attach items), fills a QMenu the same way and execs it if it has items.

## 6. Every other right click (QMenu::exec sites in hammer.dll)

All 25 `QMenu::exec` call sites of 20261124, found by import references [D]:

| site (function) | widget | menu | browser |
|---|---|---|---|
| `0x180229da0` CQMapView vf3 | map view | §3 | `view-menu.ts` |
| `0x1802308b0` | Outliner | §5 note; tree is ExtendedSelection, CustomContextMenu (`0x18022da10`) | `Outliner.tsx` |
| `0x1801b1960` CQAutoVisGroupTreeWidget vf31 | Auto Vis Groups | All Visible `SetAllVisible`, All Hidden `SetAllHidden`, Show Empty Groups `ToggleShowEmpty` (checkable), sep, Select %1 Active Objects `SelectObjectsInGroup` (enabled %1 > 0). %1 is the active objects of the selected items [D]: `0x1801b1570` gathers their objects into a hash set (`0x180aa5fb0`) and keeps those that pass `FUN_180866ba0`, node+0x371 (visible && in the editing scope, INSTANCES_OVERLAYS.md §3). `Cmd_SelectObjectsInGroup 0x1801af2a0` takes the same list. When it is not empty, it records the undo "Select Objects" and replaces the selection.. No itemAt test | `vis-group-commands.ts` |
| `0x18024c7b0` CQSelectionSetTreeWidget vf31 | Selection Sets | Add / Remove selected items, Delete selection set, [Rename set], sep, Select / Delete hidden objects (all need a set under the cursor, column 0), sep, New selection set, Remove selected from all sets, Delete empty sets, Show All (checkable, doc `+0xa5f`) (need a session) | `features/selection-sets/selection-set-menu.ts` |
| `0x1802413d0` | Saved Cameras | only on a camera item (itemAt → camera): Move View To Camera, Move Camera To View, Look Through / Lock View To Camera, Use For Asset Browser Thumbnail | none: no saved cameras in the browser |
| `0x181325df0` CQMainWindow vf31 | main window | QMainWindow::contextMenuEvent only when `widgetAt(pos)` is a QDockWidget (title bar) or the QMenuBar; createPopupMenu is Qt's (CQHammerMainWnd slot 45 = Qt import): every dock's toggleViewAction in creation order, sep, every toolbar's | `main-window-menu.ts` |
| `0x1801b4500` CQCommandListWidget vf31 | Command History | Clear All, Repeat Commands Once / %1 Times, Delete Selected Commands | no pane |
| `0x1801b7bb0` CQCordonTreeWidget vf31 | Cordons | Rename '%1', Delete | no pane |
| `0x18026abf0` | asset spray element | Remove / Disable / Enable | no tool |
| `0x18021e0b0` | map manifest | only with a row selected: the asset menu of the selected maps (titled with the file name, or "%1 maps"), sep, Select In Current Session (enabled when one of the rows' prefabs is in the edited map), sep, Edit In New Session, sep, Copy VMAP File Path, Copy VPK File Path (one row; the second only when the file exists) | `features/map-manifest/manifest-actions.ts` |
| `0x18014b640` | HammerEditorSession lambda | Unique Pane Layout (checkable), Reset to default layout | not reached from a click [gap: which command] |
| `0x1813187b0` CQSplittableMdiFrame::ShowLayoutMenu | session frame | the 8 layouts | `Viewports.tsx` Layout button |
| `0x181332740` CQSplitter vf45 | CQSplitter handles | ActionsContextMenu: Layout Top To Bottom / Side To Side. The view splitters are plain QSplitters (`0x181317260`), so the session frame has none | none |
| `0x181351070` CQPropertyWidget vf31 | CQSpinBox / CQSlider | vf75: [&Edit], sep, &Copy, &Paste '<clipboard>' (=), sep | [gap: where Hammer uses these] |
| `0x18135c470`, `0x18135cbf0`, `0x181337570/0x181338030` | colour grid / colour widget / swatch | Pick, Copy, Paste (Overwrite)... / Copy, Paste | [gap] |
| `0x181349510` | GlobalHotkeys ShowAllCommandsPopup | F1 popup | command palette |
| `0x18135fdd0`, `0x181361710` | Widget Debugger | debug only | none |

Qt defaults the browser copies where no Hammer code runs: a text field shows
`QLineEdit::createStandardContextMenu` (`edit-menu.ts`; spin boxes add Step up / Step down); a right press
on an item view row selects it first (ExtendedSelection: an unselected row without Ctrl/Shift becomes the
selection, a selected row or empty space changes nothing; a left press on empty space clears). Anything
else (toolbars, tool buttons, the status bar, the MDI area, pane headers) gets no menu. The browser's own
mouse behaviour (context menu, autoscroll, back/forward, Ctrl+wheel zoom, image/text drags) is removed
in `web/src/app/hooks/use-mouse-guard.ts`.
