# Asset browser and the material workflow

Builds: hammer.dll 20261124 and assetbrowser_20261112.dll, both with image base 0x180000000 (see
`docs/REVERSING.md`). hammer.dll was read in ReVa decompiles on :8081. assetbrowser.dll, assetsystem.dll and
met.dll were read as PE only: `hdis.py`, the `inv_*.json` string→function maps, raw capstone and data-table
reads. Nothing was run.

- Machine-readable result: `docs/data/asset_browser.json`.
- hammer.dll names: `tools/re/names/manual_assets.json`.
- An assetbrowser.dll address is marked `AB:`. An assetsystem.dll address is marked `AS:`.

Tags: **[D]** = read in decompile or disassembly. **[T]** = read from a data table or shipped file.
**[I]** = inferred from context.

## 0. Who owns what

| piece | lives in | created by |
|---|---|---|
| asset browser system `AssetBrowserSystem_001` (`CAssetBrowserToolSystem`) | assetbrowser.dll | hammer keeps it in `0x182737c08` [D] |
| embedded browser (`CQAssetBrowserWidget`, `IEmbeddedAssetBrowser`) | assetbrowser.dll | system vf18 (+0x90) `AB:0x180019e50` → `new 0xd8`, ctor `AB:0x18004cb80` [D] |
| embedded picker (`CQEmbeddedAssetPicker`, `IEmbeddedAssetPicker`) | assetbrowser.dll | system vf16 (+0x80) `AB:0x180019db0` → `new 0x168`, ctor `AB:0x18006e4c0` [D]; vf17 (+0x88) destroys it [D] |
| stand-alone browser window (`CQAssetBrowserMainWnd`, `ISemiModalAssetBrowser`) | assetbrowser.dll | `AB:0x18001a5b0` → `new 0x1a8`, ctor `AB:0x18003a3a0` [D] |
| Hammer asset pane (`CQHammerAssetPane`) | hammer.dll | ctor `0x1801bdd40`; it hosts an embedded browser |
| Active Material dock (`CQHammerActiveMaterialDockWidget`) | hammer.dll | ctor `0x1801bd110`; it hosts an embedded picker |
| asset list and metadata (mods, types, searchable keys) | assetsystem.dll (`g_pAssetSystem`) | — |
| Material Editor | `game/bin/win64/tools/met.dll` | tool registry `game/bin/sdkenginetools.txt` [T] |

Hammer draws no asset UI of its own. It hands filter descriptors to assetbrowser.dll and listens for
selection callbacks and Hammer events.

## 1. Asset browser UI (assetbrowser.dll)

### 1.1 Filter descriptor (one tab = one page)

`IEmbeddedAssetBrowser` vf3 (+0x18) is `AB:0x18004e370`. It calls `AB:0x18004e8a0(widget, desc, bSilent)`,
which reads the descriptor that Hammer fills on its stack [D]. The stand-alone window's Browse path
(`AB:0x18001a5b0`) uses the same function.

| off | type | use | read where |
|---|---|---|---|
| +0x00 | CUtlString | tab name | `AB:0x18004d240` creates the page/tab [D] |
| +0x10 | CUtlString | filter text (query syntax §1.3) | → page filter edit (page+0x78, `AB:0x18006ffa0`) [D] |
| +0x18 | int | view mode index: 0 List, 1 Grid | `setChecked(page+0x2b0[i])`, page vf(0x168)(i) [D] |
| +0x20/+0x28 | CUtlVector\<AssetType*\> | shown asset types | copied to page+0x2d8 [D] |
| +0x48 | IWorkingSet* | constraining set; null → the global "all assets" set (`AB:0x180364d78` vf 0x98) | [D] |
| +0x50 | const char* | extra filter string. Hammer sets `"props"` for Models | applied through the current page's filter bar `AB:0x18013c010` [D]. It is the "Additional filter from tool context (click to toggle)" chip [I] |
| +0x58 | object (vf 0x210 → int) | per-session context id → page+0x268 and the preview widget (+0x88/+0x90) [D]. Hammer passes `session+0x260` | role [I] |
| +0x62 | byte | flag passed to page creation | [D], meaning [I] |
| +0x64 | int (Hammer: -1) | → page+0x270 | [D] |
| +0x68 | ptr (Hammer: `g_pHammerApp+0x1e8`) | host / accept listener → page+0x328 | [D], role [I] |

### 1.2 Page layout (`CQAssetBrowserPage`, builder `AB:0x180042870`)

The top bar holds these toggles [D, strings at the builder]:

- **Toggle Folder Tree** (`tree.png`);
- **Type** selector (`CQAssetTypeSelectWidget`, `ToggleTypeSelector`);
- **Tags** selector (`CQAssetTagSelectWidget`: Include / Exclude / (Only), "Untagged Assets", "(Require All)"
  = "must have ALL include tags");
- **Mod** selector (`CQAssetModSelectWidget`, "%1/%2 Mod%3". Read-only mods get `read_only_mod.png`.
  Hidden mods get the tooltips "Mod '%1' is hidden by default." and "...not visible to asset '%2' (from mod '%3')");
- **Saved Search** dropdown (`CQAssetSavedSearchSelectWidget`; file `AssetBrowserSavedSearches.kv3`; keys
  `saved_search_name`, `saved_search_string`, `saved_search_data`, `saved_search_preview_image` PNG);
- the filter bar (`CQGenericFilterBar`, layout `tools/layout/common/generic_filter_bar.vqlayout`: widgets
  `filter_lineedit`, `clear_filter`, `edit_filter`, `filter_label`).

The filter is applied `assetbrowser_name_filter_delay` ms after typing stops (convar) [D].

The body is a splitter:

- left: the folder tree (`CQAssetDirTreeWidget`). Its context menu has Show Assets In Child Folders,
  Locate Selection In Tree, Expand All and Collapse All. Folder icons are `asset_dir`,
  `asset_dir_direct_selection` and `asset_dir_indirect_selection`. "(All)" is the root;
- right: a `QStackedLayout` with two views [D, loop at `AB:0x180043415`, name table `AB:0x180355080`]:
  - index 0 **List**: `CQAssetTable` (QTableView, ctor `AB:0x18002f560`). The columns are movable and
    resizable, and each width is saved as `column_%d_width`;
  - index 1 **Grid**: `CQAssetGridView` (ctor `AB:0x18002cec0`, poolable `CQAssetGridPanel` tiles). The
    stack starts on index 1, so **Grid is the default**.

  Both views share `CQAssetListModel` and its sort (`ModelSortOrderChanged`; the grid has its own sort
  indicator, `OnSortEdited` / `sortIndicatorChanged(int,Qt::SortOrder)`) [D].

The bottom row has these controls [D]:

- the List / Grid radio buttons (`OnViewTypeRadio(int)` via QSignalMapper);
- **Live** checkbox: "Enable live grid preview for asset types that support it. (eg. particles)";
- grid zoom `QSlider`: horizontal, range **0..4**, tick interval 1, ticks below, step 1/1. Its value is grid
  view +0x78, which the grid ctor sets to **2**. The levels form the enum at `AB:0x180355090` [T]:
  0 Smaller, 1 Small, 2 Medium, 3 Large, 4 Extra Large. The level is saved as `grid_icon_scale`;
- **Lock Cam** checkbox: "Don't reset the preview camera when changing between asset types...".

The pixel size of each level was not found (gap).

Per-tab persisted keys [D, `AB:0x1800472a0`]: `hidden_types`, `shown_types`, `view_mode_name`,
`grid_icon_scale_name`, `filter_text`, `dir_tree_splitter`, `mod_selection`, `tag_selection`, `set_name`,
`user_tab_name`. Option `m_bModSpecificBrowserTabSettings` saves the tabs per mod.

Tabs (`CQAssetPageTabWidget`) offer Rename tab, Duplicate tab and Switch to 'All Assets'. Each tab is bound to
a working set. The Working Sets dock offers New Set, Clone Set, Rename Set, Delete Set, Copy Set To Clipboard,
Create Set From Clipboard, Open In Tools, Show Dependencies, Show Depending on Me and Include Sub-Folders.

**Favourites / recent [D by strings].** The asset browser has no favourites. The only favourite action is in
met.dll. It does keep an MRU: the list model draws `recently_used_asset.png` (`AB:0x1800779cb`), and the
selected-assets menu has "Remove From Most Recently Used" (`SelectedAssets_RemoveFromMRU`).

**Columns [I].** No column titles are literal strings, so the table columns come from asset properties.
"Show RefCount column" is an option, off by default, and is the same value as the `refby_count` property.

### 1.3 Filter query syntax (CGenericFilter)

The serializer `AB:0x180141a40` settles the syntax [D]. The parser is `AB:0x180140620..0x1801414cd`, whose
errors are "Unexpected trailing tokens", "Expected filter value", "Expected '%s'", "Expected closing ')'" and
"Expected filter term".

- A **term list** is joined by `" "` (AND) or `" | "` (OR, group type 1). A non-top-level OR group is
  wrapped in `( )`.
- `-` before a term negates it.
- **Name term** (node type 1): bare text, or `""` when it is empty. It matches part of the asset name (the
  "Name Contains" row).
- **Key/value term**: `key` + relation + value. The relation is an enum stored at +0x20:
  1 `=`, 2 `!=`, 3 `<`, 4 `>`, 5 `<=`, 6 `>=` (jump table at `AB:0x180141ebc`).
- The value kind comes from the key's domain (vf 0x10, jump table `AB:0x180141ed4`):
  - kinds 0, 1, 3, 4 and 6: string (quoted if needed by `AB:0x180140090`). A range is written `a:b`.
  - kind 2: number (double). A range is written `a:b`.
  - kind 5: timestamp `Y/M/D` (`AB:0x180140160`, "%d" + "/%d"). A range is written `a:b`.
  - A valueless key/value prints `""`.
- The editor (`CQGenericFilterEditor`) has row classes `CQGenericFilterRow_Name`, `_List` (AND/OR),
  `_KeyValue_String`, `_KeyValue_Number`, `_KeyValue_Asset`, `_KeyValue_Subasset` and
  `_KeyValue_Timestamp`. The timestamp relation labels are "= (During)", "!= (Not During)", "< (Before)",
  "> (After)", "<= (Before)" and ">= (After)", plus "Enable date range".
- The completer settings are Automatic Popup (Never / Values Only / Always) and Show All Keys.
- The keys are asset searchable keys (see §3). Hammer's examples: `decal!=1`, `shader!=unlit.vfx`,
  `tools.hide_in_hammer!=1`, `decal=1`, `overlay=1`, `/prefabs/` (a name term matched against the path).
- Attribute editors use `AssetBrowse( vmat, *filterProcedural:overlay=1 )`. Their options are
  `*showassetpreview`, `*requiredoubleclick`, `*extraFilterString`, `*initialFilterString` and
  `*filterProcedural:`.

### 1.4 Context menus

The asset menu is `CQAssetMenuHelper` `AB:0x1800654d0` [D, item strings in order]:

- Asset Info;
- Copy Asset Name / "Copy %1 Asset Names";
- **Asset Tools** ▸ Copy Asset..., Move Asset..., Delete Asset..., Replace Asset... (or the "%1 Assets..."
  plurals), Statistics..., Visualize References && Dependencies, Export Model to FBX...;
- Add Tag / Remove Tag ▸ (tag list, Remove All), and Copy/Paste Tags (Copy Tags, Paste Tags (append),
  Paste Tags (replace));
- Push To Global Browser.

Other contributions:

- the file helper `AB:0x180060f63`: Copy Path To Clipboard, Open Containing Folder;
- the revision submenu `AB:0x1800687d0`: History, Checkout, Revision Helper;
- **open-in-tool** `AB:0x1800698be`: "Open '%1' in %2", "Checkout and open '%1' in %2",
  "Open all %1 %2%3 in %4", and Related Files;
- **Recompile** ▸ Full / Shallow, Reload, and "Append to forcedirty.txt" (`AB:0x18006b150`).

The page's selected-assets menu `AB:0x1800487b1` adds:

- Create New Working Set;
- Remove From Working Set, or Add implicit assets to working set;
- Remove From Most Recently Used;
- External Tools ▸ Push Material to Blender (vmat) / Push Model to Blender (vmdl);
- Set Name Filter;
- Refresh Thumbnail(s).

Main-window menus [D, `AB:0x18003b750`/`0x18003ca50`/`0x18003d030`]:

- **File**: Options..., Show Rejected Assets, Show Hidden Assets, Asset Cleanup..., Import Loose FBX Files...,
  Asset Warning Scan, Reset All Tool Settings..., Exit Asset Browser (Ctrl+Q), Exit Tools;
- **Thumbnails**: Reload Thumbnail Config, Manage Thumbnail Cache..., Clear Thumbnail Cache, Prune Stale
  Thumbnails;
- **Tools**: VConsole, BuildWatch, and "Open the %1 tool" for each engine tool;
- **View**; **Help**.

Key binding [T, `core/tools/keybindings/assetbrowser_key_bindings.txt`]: `AssetBrowserMainWnd /
ExploreToSelectedAsset` = Ctrl+Shift+S.

### 1.5 Drag source

`CQAssetListModel` declares two MIME types, `text/plain` and `text/uri-list` (`AB:0x180077c30`). Its
mimeData (`AB:0x180078084`) sets three payloads:

- `application/x-source2-assetname`: the UTF-8 names;
- `setText`: the names;
- `setUrls`: `file:` URLs [D].

The grid starts a drag with `BeginDrag`/`DoDrag` [D].

## 2. Hammer's material workflow

### 2.1 Asset pane tabs (`CQHammerAssetPane::SetupFilterPresets` 0x1801be8c0) [D]

The pane ctor `0x1801bdd40` builds three objects:

- the embedded browser `IAssetBrowserSystem::vf18(this, 1)` → pane+0x60;
- `CProceduralWorkingSet_MapReferences` ("Map References: <map file base>") → +0xb0;
- `CProceduralWorkingSet_Selection` ("Hammer Selection: <map>", type vmat) → +0xb8.

Both working sets are registered with `g_pAssetSystem` vf 0x90/0x80. Every descriptor gets
+0x58 = `session+0x260` and +0x68 = `g_pHammerApp+0x1e8`. The tabs are added in this order:

| # | tab | types | query (+0x10) | extra (+0x50) | working set | handle |
|---|---|---|---|---|---|---|
| 1 | Materials | vmat | `decal!=1` [Dota only: ` shader!=hero.vfx shader!=projected_dota.vfx shader!=ui.vfx shader!=colorcorrection.vfx shader!=unlit.vfx`] ` tools.hide_in_hammer!=1` | — | all | +0x68 |
| 2 | Decals (feature mask 0xcc: Dota, HL, Citadel, CS) / Overlays (others) | vmat | `decal=1` / `overlay=1` | — | all | +0x78 |
| 3 | Models | vmdl | — | `props` | all | +0x70 |
| 4 | Particles | vpcf | — | — | all | +0x80 |
| 5 | Prefabs | vmap | `/prefabs/` | — | all | +0x88 |
| 6 | Smart Props (`0x18097c860`: mask 0x82 = Generic Internal, CS; and type vsmart exists) | vsmart | — | — | all | +0x90 |
| 7 | Used in Map (when the map working set exists) | vmat, vmdl, vpcf, vmap (+vsmart) | — | — | MapReferences | +0x98 |
| 8 | Selection (when the selection working set exists) | (none: all) | — | — | Selection | +0xa0 |

For CS2 (`GameFeatureSet CounterStrike`, id 7) the tabs are Materials, Decals, Models, Particles,
Prefabs, Smart Props, Used in Map and Selection. The ctor then selects **Used in Map**
(`vf4(+0x98)`) [D]. Every descriptor sets view mode +0x18 = 1 (`local_340`, `local_1f0`, …), so every
tab opens in **Grid** [D].

### 2.2 Active Material dock (`CQHammerActiveMaterialDockWidget` 0x1801bd110) [D]

The dock title is "Active Material" and its object name is `HammerActiveMaterialDockWidget`. Its whole
content is one embedded picker:

`IAssetBrowserSystem::vf16(parent=dock, &desc{name "Materials", types [vmat]}, "Hammer Active Material")`

The descriptor has **no query string**, so the picker's Browse window is not filtered by `decal!=1` or
`hide_in_hammer`. After creating it the dock does three things:

- calls picker vf10(1), which sets a flag byte (`AB:0x18006f020`; meaning [I]);
- installs the selection lambda `0x1801bd9e0` with vf3;
- connects `OnActiveSessionChanged` `0x1801bd6a0`. That handler sets the picker to the current active
  material, `g_pHammerApp+0x290` (vf2 = SetAsset), or to null.

**Picker layout** (`AB:0x18006e4c0`, a vbox):

1. the **preview**, created by `AB:0x180364d50` vf 0x58(parent, …, 1) → +0x40;
2. the **path label**, initially `[AssetName]` (`AB:0x1800e0c10`, size policy Ignored×Preferred) → +0x48.
   `SetAsset` (`AB:0x18006f084`) writes `V_UnqualifiedFileName` + `V_StripExtension` into it, so the
   label shows the bare file name. With no asset it shows `[None]`;
3. an hbox:
   - **Browse** (QPushButton, stretch 1, `OnBrowse`);
   - Remove (QToolButton, `remove_sm.png`, `OnClear`, **hidden**: vf 0x58 = setVisible(false));
   - **Pull From Global Browser** (`pull_asset.png`, 20×20, `OnPull`);
   - **Push To Global Browser** (`push_asset.png`, 20×20, `OnPush`);
   - Show Asset Menu (`dropdown_menu.png`, 20×20, `OnMenu`, **hidden**).

The picker also calls `setAcceptDrops(true)`. The "two small buttons next to Browse" are therefore **Pull**
(take the global browser's selection) and **Push** (select this asset in the global browser).

### 2.3 Browse → filtered window → pick

1. `OnBrowse` (`AB:0x18006f3b0`) calls `AB:0x18001a5b0(this+0xf8 title, this, &desc at this+0x88, 1)`.
   That function creates a **new `CQAssetBrowserMainWnd`** (a semi-modal stand-alone browser). It applies
   the picker's descriptor with `AB:0x18004e8a0`, so the window opens with one tab, "Materials", showing
   type vmat. The picker keeps a QPointer to the window (+0x108/+0x110) and selects its current asset
   (+0x100) in the window [D].
2. Accepting an asset in that window fires the picker's `IAssetSelectionListener` slot 0 (`AB:0x18006f560`).
   The window's signals are `PageAssetAccepted` / `AssetDoubleClicked` / `WidgetAssetAcceptedByListener`,
   and the plumbing between them is [I]. Slot 0 stores the name, then calls
   `SetAsset(first asset, notify=true)` [D].
3. With notify set, the picker invokes Hammer's lambda `0x1801bd9e0`. When a session is active, the lambda
   calls `CHammerApp::SetActiveMaterial(picker->GetAsset())` [D].
4. Drops also land on the picker. `AB:0x18006f740` is dragEnter: it accepts `text/plain` and tints the
   picker `background-color: #22b14c`. `AB:0x18006f960` is the drop handler and `AB:0x18006f920` resets the
   tint. A drop sets the asset by name [D].

### 2.4 `CHammerApp::SetActiveMaterial` 0x180127970 [D]

1. Return if any of these holds:
   - the re-entrancy guard +0x298 is set;
   - the asset is null;
   - the asset type (vf 0x50) is not `'vmat'` (0x74616d76);
   - the asset is already active.
2. Release the old asset at +0x290 (vf 0xa8), store the new one, and add a reference (vf 0xa0).
3. Set the guard. For every session (+0x58/+0x60) that has a document and no suppress count
   (`+0x100 < 1`), fire **EventSessionActiveMaterialChanged_t** `{old, new}` to the session (+0xb8) and to
   its document (+8). Then clear the guard.

The other callers of `SetActiveMaterial` are:

- AppInit, which loads the default material from the setting string `0x1824c9588`;
- the asset pane selection slot;
- the session's EventHammerAssetSelected handler `0x18014bc90` (vmat only);
- ToolPainting and FaceSelection TraceAndLift;
- FaceSelection LiftMaterialFromSelection;
- the static overlay tool (`0x1803b1340`, from a picked overlay's material).

### 2.5 Picking in the asset pane

The pane connects the browser's `AssetSelectionChanged()` to `OnAssetSelectionChanged`. That slot is
inlined in qt_static_metacall `0x1800779f0` and qt_metacall `0x180077ba0`. It sets the guard pane+0xc0,
takes the selected assets (browser vf1), and makes **the first vmat active**. A simple selection is enough:
no double-click and no Accept is needed [D].

The pane also listens to two events:

- `EventHammerAssetSelected_t` (`0x1801bff80`): a vpcf is selected in the Particles tab, a vmdl in the
  Models tab (browser vf7 = select asset in preset) [D];
- `EventSessionActiveMaterialChanged_t` (`0x1801bffe0`): unless the guard is set, the new material is
  selected in the **Materials** tab (preset +0x68) [D].

A material change made anywhere therefore makes the browser jump to that material.

### 2.6 Eyedropper: `MapView/MaterialTraceLift` (Shift+RMouse, Ctrl+M) [D]

`CMapView::Cmd_MaterialTraceLift` `0x180179ab0` also handles ModelTraceLift. Its bound argument is the asset
type (`'vmat'` or `'vmdl'`).

1. It gets the cursor (vf 0x50).
2. `CMapView::GatherAssetsUnderCursor` `0x180179fa0` collects the hit assets. It traces with mask 0x98 and
   collects:
   - the hit surface's material resource → asset;
   - the hit object's asset names (vf 0x4c8);
   - the model;
   - the particle;
   - the result of a second trace.
3. It takes the first asset of the requested type and fires **EventHammerAssetSelected_t**
   (`0x18017c5b0`) at the session (+0xb8) and the document (+8). Suppression rules as above.
4. If nothing matches it beeps.

The session handler turns a vmat into `SetActiveMaterial`, which in turn moves the browser selection (§2.5).

Two tools have their own lift command. Their chord (Shift+RMouse) ties with MapView/MaterialTraceLift, and every equal-length match runs (APP.md §5), so in those tools both lifts fire. The middle mouse button is never a material action: MMouse is LassoSelect in the selection tools. Both call `SetActiveMaterial` directly, through
`CMapView::FindAssetUnderCursorOfType` `0x180179c40`:

- `ToolFaceSelection/TraceAndLiftMaterial` (Shift+RMouse, `0x1803848e0`). It also copies the tile-mesh
  state when the hit is a `CMapTileMesh`.
- `ToolPainting/TraceAndLiftMaterial` (`0x18034a2a0`).

`ToolFaceSelection/LiftMaterialFromSelection` (`0x180382810`) lifts from the selected face. The merged
bindings name of this function, `Cmd_ApplyMaterialToSelection`, is wrong: bindings.json lists it as the
LiftMaterialFromSelection callback.

### 2.7 Applying the material [D]

| command | key | handler | undo text | effect |
|---|---|---|---|---|
| `ToolSelection/ApplyMaterial` | Shift+T | `0x1803a1100` | "Apply Material To Selected Objects" | each selected object that IsA `CMapMesh`: mark undo, `CMapMesh::AssignMaterialToFaces(mesh, name)` `0x1809a8550`; recurse into children `0x1803a1000` |
| `ToolFaceSelection/ApplyMaterialToSelection` | Shift+T | `0x180381d20` | "Apply Material To Selection" | beep if the face set is empty (vf 0xd8); `0x180a67960(doc, faceSet, name)` → per mesh `GetSelectedFacesByMesh` → assign |
| `ToolFaceSelection/PaintMaterial` | Ctrl+RMouse | `0x1803824c0` | "Paint Material" | the hovered face only (tool+0x488 → `0x180a67810`, a one-face list); the face selection is ignored; an invalid hover (`0x1809253f0`) beeps |
| `ToolFaceSelection/ApplyMaterialByHotspot(PerFace)` | Alt+H | `0x180381e40` | — | see `docs/re/MESH.md` |

The material name is always the active material's name, `g_pHammerApp+0x290` vf0.

### 2.8 Drag-and-drop onto the viewport [D]

`0x180180b60(view, cursor, bPreview)` is called from the view's drop path `0x18017faa0` ("Drag and Drop
Object") and from vf35 `0x18022b04e`.

1. It first undoes any previous preview (`0x1801800b0`).
2. It takes the first dragged vmat, whose resource must load as vmat. The view must be 3D (+0x84 > 2).
3. It traces under the cursor for a `CMapMesh`. Two tests on the material must both be false:
   `0x1809eb0d0` and `0x1809eb130` (meaning [I]).
4. Unless this is a preview it records undo "Drag and Drop Material" and marks the mesh.
5. If the view's selection mode (+0x160) is **5** [I: face mode], the hit face gets the material
   (`CHammerPolyMesh::AssignMaterialToFaces` with one face). Otherwise the **whole mesh** does.

The drop does not change the active material [D: no SetActiveMaterial call].

## 3. Where the material list comes from

1. **Asset types.** `AS` loads `game/bin/assettypes_common.txt` plus `assettypes_internal.txt`, the
   latter when present [D strings `AS:0x180326cf0`; T file]. `material_asset` is ext `vmat`, compiler
   `CompileMaterial`, and has blocks `DATA` and `INSG`. Types with `m_bHideTypeByDefault` (mesh, ...) are not
   shown until the Type selector enables them [T].
2. **Mods and search paths.** `AS:0x18008a350` registers each mod as a "Game (%s)" and "Content (%s)" pair,
   including `_addons` and `_imported`. Read-only mods are logged "AssetSystem: Mod '%s' set to read-only".
   The convar `disable_readonly_assets` turns this off [D strings].
3. **Persistent asset info.** `AS:0x180062440` and `AS:0x180064826` build the cache file name: prefix
   `readonly_` or `publiccontent_`, possibly behind `vpk:` (`:readonly_`), then `tools_asset_info.bin`.
   They load it per mod. If a read-only file cannot be loaded the log says "unable to load read-only
   persistent info from '%s', forcing full filesystem scan" [D strings]. Shipped files [T]:
   - `game/core/readonly_tools_asset_info.bin` (425,739 bytes);
   - `game/csgo/readonly_tools_asset_info.bin` (53.7 MB);
   - `readonly_…` in shipped addons, and writable `tools_asset_info.bin` in user addons.

   The format starts with a magic and a count, then a deduplicated string table (mod names such as `core`,
   then paths). It holds the asset list, dependencies and **searchable keys**. The assetsystem string
   "CAssetStringTable16 is overflowing 16 bits" names the table [D].
4. **Searchable keys** are written at compile time: resourcecompiler.dll has `AddSearchableData_*`, and
   assettypes_common.txt uses `m_RequireSearchableIntKey` [D strings]. The filter keys `shader`, `decal`,
   `overlay` and `tools.*` are therefore metadata emitted by the material compiler from the vmat (its shader
   and its attributes).

   The csgo cache holds `tools.toolsmaterial`, `decal`, `overlay` and `shader` once each, as string-table
   entries [T]. Neither shipped cache contains the string `hide_in_hammer` [T].
   **`tools.hide_in_hammer`** is therefore a vmat attribute (`Attributes { "tools.hide_in_hammer" 1 }` style)
   surfaced as a searchable int key [I]. No shipped CS2 material sets it [T: absent].
5. Hammer's Materials tab runs over the global "all assets" working set and filters by type `vmat` and its
   query. The Used in Map tab uses `CProceduralWorkingSet_MapReferences`, refreshed on
   `EventDocumentAssetReferencesChanged_t` (`0x1801c0420`) [D].

## 4. Material Editor (outline)

The Material Editor is a separate tool DLL, `game/bin/win64/tools/met.dll` (4.8 MB). It is registered in
`game/bin/sdkenginetools.txt` with `m_Name "met"`, `m_FriendlyName "Material Editor"`,
`m_Library "tools/met.dll"` and `m_AssetTypes [material_asset]` [T]. toolframework2 reads `bin/enginetools.txt`
and `bin/sdkenginetools.txt` (`0x1805a78e0` in toolframework2) [D string].

**Launching from Hammer [D/I].** Hammer has no direct "open in Material Editor" path for materials. The
route is the asset menu:

- the picker's hidden Show Asset Menu button;
- or right-click in the asset pane → `CQAssetMenuHelper` → **"Open '%1' in %2"** / "Checkout and open"
  (`AB:0x1800698be`). That item launches the tool registered for the asset type (met for vmat) [I].

The "Load Source Asset in Associated Editor" buttons in hammer.dll (`0x180203d80`, `0x180211a20`,
`gotoexternal_sm.png`) belong to the Entity I/O tables, not to materials [D].

**Panels [D strings, met.dll].**

- **Menus.** File: New, Open From File..., Open Using Material Browser.., Save, Save As..., Recent, Close.
  The rest are Tools, View and Help.
- **Shader selection**: Shaders..., Show Core Shaders, Show Dev Shaders, Show Preferred Shaders,
  ShaderSelectionChanged.
- **Material layers** (tabs, LayerShiftPrev/Next, layer name edit).
- **Features / Variables**: a splitter (`OnFeaturesVariablesSplitterMoved`) between feature checkboxes
  and combos, and grouped variables. The variables support:
  - Copy/Paste/Export/Import group variables;
  - Reset To Default, and Inherit/Detach/Save Into Reference;
  - dynamic expressions;
  - per-texture Texture Settings, a resolution warning, and Auto Fill.
- **Attributes** (Show Shader Attributes, user attributes).
- **Preview** (render modes, Show Compiled Textures, Texture Browser, Actual Size, mip view).
- Options: Show Full Paths, Show Raw Output, Show Original Contents, Show Debug Feature/Variable/Aggregate
  States, Sanitize Materials, Suppress Compilation, Force Compile, Auto Reload Shaders.

### 4.1 Material thumbnails (2026-11-29)

The whole record (RE sites, captures, chronology, open items): LIT_THUMBNAILS.md.

The Active Material preview and the asset browser tiles show the asset system's thumbnail of the material.
assetpreview.dll is the 20261124 build (scratch Ghidra decompiles); scenesystem is 20261015 (ReVa) or 20261124.

- **Cache** [D, assetpreview strings, `toolutils2/assetthumbnailcache.cpp`]: `game/<mod>/tools_thumbnail_cache.sqlite3`,
  `Thumbnails (AssetPath TEXT PRIMARY KEY, Fingerprint INTEGER, PNGData BLOB)`. The same material can be cached with
  different pixels under the same fingerprint (`reflectivity_30`: 212 in three caches, 177 in `ze_doom_p2`): an
  older build or another source (thumbnails can also come from Valve's server, `asset_thumbnails_server_download`).
- **Pipeline** [D]: `FUN_180706490` per asset type. A vcompmat returns the PNG stored in the file
  (`m_KVthumbnail.vcompmat_thumbnail`); an econ item uses the image named by its `asset_thumbnail` attribute; every
  other asset (vmat, vmdl, …) is rendered. The renderer is `FUN_180025f20(gen, asset, 256, 256, RGB888)`:
  - it builds a CToolScene and creates the node and rig (`FUN_180025860`);
  - it ticks the scene twice by 0.1 s, fits the camera (`FUN_180025a50`), and renders **one** frame with readback
    (`FUN_1806c4810`);
  - QImage(RGB888) → QPixmap → PNG.
- **Scene for a vmat** [D, `FUN_18001b230`]: a CToolSceneMaterialPreview (`FUN_1806d04a0`) with rig type 2
  (MATERIAL_THUMBNAIL; enum PREVIEW 0, THUMBNAIL 1, MATERIAL_THUMBNAIL 2) and no grid. Exceptions:
  - material int `Sky` → a sky node and no rig;
  - attribute 0x59200c29 → a particle preview;
  - string attribute `PreviewModel` ending in `.vmdl` → shape 3, the material on that model (this is why
    `csgo_composite_inputs` thumbnails show the AK-47), camera fitted to the model bounds.
  - Mode (`FUN_1806d37a0`): `Decal` 1 → projected onto a gray_50 plane; `UI` 1 → rendered to a texture and shown
    through `materials/tools/ui_material_preview_on_model.vmat` (`ui_texture_on_model.vfx`: unlit
    `texture(g_tCodeSuppliedColor) × g_vColorTint`); bool 0x98bed7f6 (layer blend) → over gray_50; else plain.
- **Plane** [D, `FUN_1806d3b80` → `FUN_1806d2590` / `FUN_1806d1590`]: built while the node is created, before the
  rig. Bounds (0, 0, −1)–(32, 32·h/w, 1) for a wide representative texture (x shrinks for a tall one); a 21 × 21
  grid in z = 0, u along +x, v = 1 − t along +y (v = 0 on the top edge). Material attributes
  `MaterialEditorPreviewRectangleWidth/Height/UMin/UMax/VMin/VMax` override size and UVs.
- **Camera** [D, `FUN_1806da5a0` fit mode 2]: perspective, FOV 30° horizontal (tanV = tanH·h/w), near 5,
  far 20000, angles (90, 90, 0) (down −Z, right +X, up +Y), distance d = max(halfX/tanH, halfY/tanV) above
  maxs.z. The limiting axis is centred; the other puts the plane's top (or left) edge on the frame edge, so a 2:1
  texture fills the top half. [I] the plane fills the frame edge to edge in the captures, which a top of z = 0 gives
  (the decompile adds maxs.z, 1 in the build bounds).
- **Light rig** [D, `core/toolscenelightrigs.vdata` `MaterialThumbnail`; its lights are built but do not reach the
  thumbnail's buffers, see the capture below; placement `CLightingControlRig::
  ReloadLightRigConfig` 0x1806e02aa → `FUN_1806df1c0` / `FUN_1806df870` / `FUN_1806deab0` / `FUN_1806f9f50`]:
  - class defaults (`FUN_1806f1000`, `FUN_1806f1960`): colour white, brightness 1, radius 10000, distance 1.5;
  - bounds from the preview node's GetBounds (its 0xd8..0xec, the plane's), c = centre, r = half the diagonal
    (22.65 for the square plane); the rig root sits at c with no rotation;
  - sun: direction (1, 0, 0.3), colour SrgbGammaToLinear(white) × 1, shadows, source radius 0.5°;
  - relative point lights at c + r·2·normalize(m_vPosition): (16, 61.3, 0) and (16, 16, 45.3); brightness
    rescaled to 0.5·(D² + 1) (D = 2r), quadratic falloff, no shadows;
  - every light reaches the scene system (the node base constructor sets +0x91, the creation gate) and gets
    object flag 0x1000 (+0x78);
  - background (60, 60, 60) passed as c/255 (ClearColor 0x3bd56002); exposure {2^−6, 2^6, …} on the controller.
- **Capture of Hammer's own thumbnail render** [C, 2026-11-29]: reflectivity_30 rendered by assetpreview in cubehost
  (CS2's engine and Workshop Tools in our own process, CS2 and Steam closed, D3D11), with the development-only
  `r_renderdoc_capture_thumbnail_rendering` set by the host (cs2-map-compiler tools/cubehost `--renderdoc-thumbnails-when`;
  assetpreview 20261124 global RVA 0x3023ce0, value at +0x58). It shows:
  - the view: camera (16, 16, 60.71) looking down −Z, 256 × 256, projection 1/tan 15°, near 5, far 20000; the plane
    drawn twice (2400 indices: depth prepass, then the lit pass into an RGBA16F HDR target cleared to 0.040915);
  - **the scene is lit by `maps/editor/toolscene_thumbnail.vmap`**, not by the MaterialThumbnail rig's own lights
    (no rig light is in the buffers):
    - its light_environment, brightness 1.6, shadows, angles (50, 219.71, 0), is the view's sun (0x7990 = (0.49446,
      0.41071, 0.76604, 0.04), 0x79a0 = 1.6);
    - its second light_environment, brightness 0.4, angles (4.08, 45.96, −22.93), is the only barn record. Its edge
      mask is (1, 1), so the programs' `smoothstep(1, mask, |x|)` is 0 and it adds nothing;
    - its env_sky (toolscene_nuke_environment, 0.75) and a baked env_combined_light_probe_volume are bound as an
      envmap and a 3D probe texture (bake in `toolscene_thumbnail_bakeresourcecache.vpk`);
  - the lit pass is uniform: HDR 0.410 everywhere = 0.2961 (albedo) × (1.6 × 0.766 + 0.159), the 0.159 being the
    baked indirect;
  - post: g_flToneMapScalarLinear 1.0; the post pass writes through a B8G8R8A8_UNORM view: 0.410 → byte 171 (the
    tonemap and one sRGB encode). The cache holds 212–213 = sRGB(171/255): the readback to the RGB888 image encodes
    again [I]. The clear 0.040915 gives 130 (cache 129).
- **Correction (2026-11-30): the scene and the post chain** [D: csgo/pak01 `toolscenelightrigs.vdata`, which overrides
  core's; C: the RenderDoc pixel debugger on the capture]:
  - CS2's own MaterialThumbnail rig has **no suns and no point lights**, background **(57, 57, 57)**, exposure off and
    `m_BackgroundMap = maps/editor/toolscene_thumbnail.vmap`: the map is the whole light. Which code loads it [D]:
    `CLightingControlRig::UpdateBackgroundMap` (assetpreview 0x1806e05b0, from ApplyRig 0x1806df1c0 ←
    ReloadLightRigConfig 0x1806e0270) reads m_MapName of rig+0x88 (`m_BackgroundMap`; m_bRender3DSkybox at +0xe0 of
    it), compares it with the loaded name (this+0x58), creates a node with `g_pToolSceneNodeFactory` (0x182f9a148)
    vf 0x58, loads the map with the node's vf 1 (name, 1, m_bRender3DSkybox, 0), adds it to the tool scene (vf 2) and
    keeps it at this+0x18f0. The map name lives only in the vdata. The browser reads the map file (`server/src/api/routes/toolscenes.mjs`,
    `features/assets/toolscene.ts`).
  - Lighting at a reflectivity_30 pixel: sun 1.226178 + the 0.4 fill light 0.028519 (its barn edge mask is 0x3f7ffffe =
    0.9999998, so `smoothstep(1, mask, |x|)` is 1) + baked probe 0.126221 = 1.380918, × albedo 0.296875 = 0.40996, the
    target's value. The probe is the volume bake `_bakeresourcecache/maps/editor/toolscene_thumbnail_baked/
    env_light_probe_volume_47.vtex` (47 = the volume's nodeID; 40 × 40 × 240 BC6H, six direction slabs; the decoded
    texels equal the GPU's), read through `D_BAKED_LIGHTING_FROM_PROBE = 1`. SHADERS.md §7.11.
  - The plane lies at z = 1 (the bounds' maxs.z), the eye at (16, 16, 60.7128) [C].
  - HDR clear = SrgbGammaToLinear(57 / 255) = 0.0409152 (capture 0.040915199): assetpreview stores the rig colour as
    c / 255 (`FUN_1806c51d0`) and passes it as ClearColor 0x3bd56002 (`FUN_1806c1980`); the Tools pipeline clears with
    its linear value: client.dll `FUN_1811fc6c0` (layer setup `FUN_1811d9d30`) finds the attribute by a SIMD hash
    compare and applies SrgbGammaToLinear (clamped) to x, y, z into the "Clear Color Depth Stencil" layer's clear
    (+0x5d4); without ClearColor the clear is 0 [D].
  - Cache bytes: the interactive path (asset browser, `FUN_180706490` → RGB888 readback) stores
    round(255·(b/255)^(1/2.2)) of the post byte b (every pixel of the capture against the caches: 11 → 61, 58 → 130,
    171 → 212/213). `AssetPreviewSystem_001` GenerateThumbnails (vtable slot 0x1b8, `FUN_180024890`; the batch path)
    stores the post byte itself for plane materials (reflectivity_30 171, metal_door 249, background 57) and uses
    fingerprint style 2 (`FUN_180701a30`).
- **Reference data.** dkr_remix is a community port that ships its own compiled `metal_door` and
  `urban_trees_branches03`: its cache is not base-CS2 data (the earlier 16-19 levels on those two were that). Base
  references: 59 materials rendered by Hammer's own code through the batch path (cs2-map-compiler cubehost
  `--thumbnail-batch`, addon s2c_cubeprobe, which overrides no material; every cache restored byte for byte after the
  run, hash checked) and the 21 weapon materials of `game/csgo`'s interactive cache.
- **Captures (2026-11-30)** [C]: 22 materials rendered by Hammer's own thumbnail code in cubehost with RenderDoc
  (`--renderdoc-thumbnails`; CS2 and Steam closed; every cache and console.log restored byte for byte, hash checked):
  runs 09.05 (aa_fade, default_composite_inputs, urban_trees_branches03, metal_door), 14.33 (ten: routeboard, star
  brick, pano_alpha, motorcycle glove, glass_lvl1, overpass_fountain, ancient blend wall, decals/89, aa_vertigo,
  crystal_internal) and 19.34 (eight: both tropical foliages, bronze, mp3_detail, overpass_fountain, chicken, negev
  composite inputs, pillow). Each capture's final 8-bit frame is the thumbnail the batch stores, and its
  PerViewConstantBuffer_t holds the clocks the render used (g_flRealTime +296, g_flGameTime +300). The rules these
  captures settled are in SHADERS.md §7.12.
- **Clocks.** A time-dependent thumbnail (csgo_foliage's sway on g_flGameTime, water scroll, `time()` expressions)
  depends on Hammer's uptime at the render: g_flRealTime is the uptime, g_flGameTime the real time of the render
  before. The browser renders with its own uptime; `setThumbnailClock(real, game)` (thumbnail-scene.ts) pins both, and
  with a capture's clocks the render equals that capture's. A cached thumbnail of such a material without a capture
  cannot be reproduced exactly (its clock is not stored).
- **Lit render vs the captures, at their clocks** (RMS levels over RGB; batch frames compared at the post byte,
  composites byte for byte):

  | material | shader | RMS |
  |---|---|---|
  | aa_vertigo / aa_fade | csgo_customweapon (composite) | 0.13 / 0.16 |
  | mach_negev_composite_inputs | csgo_composite_inputs (on its PreviewModel) | 0.20 |
  | glass_lvl1 / crystal_internal | csgo_glass (OIT / opaque refraction) | 0.20 / 0.27 |
  | decals/89 | csgo_lightmappedgeneric (overlay) | 0.38 |
  | pano_alpha | panorama_alpha (no CsgoForward mode: nothing drawn) | 0.00 |
  | train_logo_station_routeboard / star_style brick | csgo_static_overlay | 0.99 / 2.30 |
  | metal_door | csgo_vertexlitgeneric | 1.21 |
  | bronze | csgo_complex (metal) | 1.41 |
  | hr_ancient / hr_aztec tropical foliage | csgo_foliage (sway) | 2.26 / 2.72 |
  | mp3_detail | csgo_unlitgeneric (OIT, `time()` scroll) | 2.36 |
  | motorcycle_basic_black | csgo_customglove (composite) | 2.65 |
  | urban_trees_branches03 | csgo_foliage | 2.81 |
  | default_composite_inputs | csgo_composite_inputs | 3.08 |
  | ancient blend wall | csgo_environment_blend | 4.40 |
  | chicken_silkie_purple | csgo_character (on its PreviewModel) | 4.48 |
  | interior_bed_pillow_1_a | csgo_complex (detail, specular cube) | 6.76 |
  | overpass_fountain (14.33 / 19.34) | csgo_water_fancy | 17.3 / 17.6 |

  overpass_fountain: bands, debris and foam land where Hammer's do; the colour is 0.62 × Hammer's in HDR at the traced
  water pixel (60, 200) (0.0117 against 0.0188), stone and water alike. The term carrying it is not yet found.
- **Lit render vs the base references (whole set, 2026-11-30 evening)**: 80 references (59 batch, 21 interactive),
  rendered with the page's own clock: 76 drawn, ≤ 1 level 50, ≤ 3 66, ≤ 6 70, ≤ 12 73, > 12 3 (median 0.70). Above 12:
  hr_aztec / hr_ancient tropical foliage (61.7 / 48.6: their sway follows the clock; 2.7 / 2.3 at a capture's
  clocks) and overpass_fountain (22.4). Not drawn (4): crate_cph2024_promo_de_vertigo and sig_lekro_gold (a
  texture-array slot read another way: the packer refuses it), sig_kyousuke_gold (20 samplers, 17 after packing,
  over WebGL2's 16 units), kc_sticker_display_case (the render times out).
- **Weapon paints and composites** [C: aa_fade, aa_vertigo, motorcycle glove]: a screen-space program whose shader sets
  `BoolAttribute(ui, true)`, drawn straight into the 8-bit target, no lit pass, no post; textures with their authored
  mips; the pattern coordinates come from the RGBA16F position map (default_pos_pfm) read as half floats.
- **csgo_composite_inputs** [C]: the composite into the 2048 × 2048 UI target, then the PreviewModel's default mesh
  group through ui_material_preview_on_model, through the post chain.

Browser: `material-thumbnail.ts` (`LIT_THUMBNAILS` on; `lit-thumbnail.ts`, the captured rule over the colour texture,
stands in only when a program cannot be drawn), `thumbnail-camera.ts` (plane, blend bands),
`thumbnail-scene.ts` (rig, bindings, clocks), `thumbnail-view.ts` (captured view constants), `thumbnail-render.ts`
(prepass, OIT, composites, preview models), `thumbnail-model.ts`, `thumbnail-composite.ts`, `thumbnail-post.ts`.

## 5. Gaps

- The grid tile pixel size for each zoom level (0..4) was not found. Only the level names and the default
  (Medium) are known.
- The table column set is built at runtime from asset properties. It is not static.
- These meanings are unknown: descriptor +0x58/+0x62/+0x64/+0x68, picker vf10's flag, and the two
  material tests in the drop path.
- The exact accept gesture in the stand-alone window that reaches the picker listener is not settled
  (double-click and the Accept button both exist).
- The MIME payload separator for several assets is not settled.
- The on-disk format of `tools_asset_info.bin` was not reversed beyond its header and string table.

## Browser port notes

- **One component, three hosts.** Build a single `AssetBrowser` component driven by a descriptor
  `{name, types[], query, extraFilter, workingSet, viewMode}` (§1.1). Mount it in:
  - a viewport pane (pane mode 1);
  - a floating/dockable window (the Floating Asset Browser);
  - a modal "Browse" window created per picker (§2.3).

  Tabs are descriptors. Seed the Hammer set of §2.1 in that order, open each in Grid, and select
  **Used in Map** first.
- **Selection = activation.** Selecting a vmat in any tab sets the active material at once (§2.5). Mirror
  the two event loops:
  - `activeMaterialChanged` makes the browser select that material in the Materials tab;
  - `assetSelected` (eyedropper) switches the Models/Particles tab.

  Use one re-entrancy guard per side, the equivalent of pane+0xc0 and app+0x298.
- **Active Material panel.** The panel holds:
  - a preview tile;
  - the file name without extension, or `[None]`;
  - a stretching **Browse** button;
  - two 20×20 icon buttons, Pull from browser and Push to browser;
  - Remove and the asset menu, built but hidden;
  - drop acceptance with a green (#22b14c) hover tint.

  Browse opens the modal browser filtered only by type vmat (Valve passes no query here).
- **Query language.** Implement the §1.3 grammar exactly:
  - space = AND, ` | ` = OR, `( )` groups, `-` negation;
  - a bare word matches the name/path;
  - `key op value` with `= != < > <= >=`, and `a:b` ranges for numbers and dates.

  Keys come from per-asset searchable metadata. Precompute it server-side from compiled `_c` files
  (shader, attributes such as `decal`, `overlay`, `tools.*`) rather than from source vmats. Treat a
  missing key as not equal, so `tools.hide_in_hammer!=1` passes every shipped material.
- **Views.** List (sortable, resizable columns with saved widths) and Grid (zoom 0..4: Smaller, Small,
  Medium = default, Large, Extra Large). Choose pixel sizes freely until the gap is settled.
  - Keep per-tab state: types, view mode, zoom, filter text, splitter, mods and tags.
  - Add Saved Searches and an MRU. Valve has no favourites, so favourites would be an extension.
- **Folder tree + mod/tag/type selectors** sit above the list. Mods have read-only and hidden states.
  Tags support include, exclude, untagged and require-all.
- **Context menu.** Offer the browser-meaningful subset: Asset Info, Copy Name/Path, Open Containing Folder
  → download, Push to Browser, Set Name Filter, Refresh Thumbnails, Add/Remove from working set, and
  Open in Material Editor for vmat. Drop P4, recompile and Blender items, or route them to the server.
- **Apply paths.**
  - Shift+T on object selection: whole mesh, undo "Apply Material To Selected Objects".
  - Shift+T on face selection: selected faces, undo "Apply Material To Selection"; beep when empty.
  - Ctrl+RMouse paint.
  - Drag-drop onto the 3D view: the face under the cursor in face mode, else the whole mesh. Preview while
    hovering, commit with undo "Drag and Drop Material" on drop. The drop does not change the active
    material.
- **Eyedropper.** Shift+RMouse / Ctrl+M in the MapView picks the first vmat under the cursor from the
  trace (surface material first) and beeps on a miss. Inside the face tool the same key lifts the material
  directly.
- **Data pipeline.** Do not ship Valve's `readonly_tools_asset_info.bin`. Generate an equivalent index
  (paths, types, mods, searchable keys, dependencies, thumbnails) server-side from the user's install and
  addons, and stream it to the client.
