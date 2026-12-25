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
| +0x10 | CUtlString | filter text (query syntax §1.3) | → the page's asset model (page+0x78, `AB:0x18006ffa0`): text +0x98, parsed into its own `CQFilteredWorkingSet` +0x90, applied beside the filter line (two sets, each parsed by itself: an `|` in the line does not reach into this one) while +0xa0 = 1 (the ctor's value). The page shows it as the checkable button page+0x68 after the filter line, visible while the text is not empty (`AB:0x180045fb0`, `AB:0x180048012`): tooltip `Additional filter from tool context:<pre> "%1" </pre>(Click to toggle)`, unchecked = applied = `external_filter_active.png`, checked = `external_filter_inactive.png`; slot `AB:0x180048d30` [D 2026-12-23] |
| +0x18 | int | view mode index: 0 List, 1 Grid | `setChecked(page+0x2b0[i])`, page vf(0x168)(i) [D] |
| +0x20/+0x28 | CUtlVector\<AssetType*\> | shown asset types | copied to page+0x2d8 [D] |
| +0x48 | IWorkingSet* | constraining set; null → the global "all assets" set (`AB:0x180364d78` vf 0x98) | [D] |
| +0x50 | const char* | extra filter string. Hammer sets `"props"` for Models | `AB:0x18013c010`: `QLineEdit::setText` on the current page's filter line (page+0x48, edit +0x148), then the parse and its error look. The current page is the new one (`addTab`, `setCurrentIndex` in `AB:0x18004d240`) [D 2026-12-23] (was "the 'Additional filter from tool context' chip": that is +0x10) |
| +0x58 | IAsset* (vf 0x210 → its mod's id) | the context asset: Hammer passes the map's (`session+0x260`). page+0x268 = the mod id, mod selector page+0x1b0 +0x88 / +0x90. `AB:0x180028590` builds the mask of mods that can be seen: every mod for -1, else those with an id >= it (the selector's tooltip for the others: "...not visible to asset '%2' (from mod '%3')") | [D 2026-12-23] |
| +0x62 | byte | page+0x2d1: show the mod that is hidden by default, as the browser's own setting (byte 0 of `AB:0x180355780` vf 0xb8) does. That mod is "core", and only when gameinfo has ToolsEnvironment / HideCoreMod and the machine is a customer's (`AB:0x180028795`); CS2's gameinfo.gi has no HideCoreMod, so no mod is hidden | [D 2026-12-23] |
| +0x64 | int (Hammer: -1) | → page+0x270 | [D] |
| +0x68 | IAssetMenuCustomCommandContext* (Hammer: `g_pHammerApp+0x1e8`, that base of CHammerApp) | page+0x328, whose one reader is the right-click slot OpenMenuForSelectedAssets (`AB:0x180048530`, at `AB:0x1800485fa`): handed to the asset menu's maker (`AB:0x180355780` vf 0x68) for the tool's own commands. Not an accept listener | [D 2026-12-23] |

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

**Columns [D 2026-12-23]** (`CQAssetListModel`: columnCount `AB:0x1800776d0` = 6, headerData `AB:0x180077720`, titles
`AB:0x1802d74e8`, data `AB:0x180077770`; the note said they come from asset properties): Name (asset vf 0), Type (type's
vf 0), Tags (no text; decoration = the tag icons), Mod (vf 0x48), Size (vf 0x2e0 as a float through tier0's size
printer), Refs (vf 0x128, the option below). The browser's own list view keeps its layout ("Browser layout").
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
- Copy Asset Name / "Copy %1 Asset Names" (one name per line, `AB:0x180015bfa`); without an asset the menu is a disabled "(No Assets)" (`AB:0x180065729`);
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

### 1.4.1 CS2 20261124 menus, as the shipped window shows them [C, screenshots 2026-11-30]

The live window's menu bar is File, Working Sets, Tools, View, Help. Against the 20261112 strings in §1.4,
the File items moved into **Tools**:

- **Working Sets**: Open In Tools (`openintools.png`) | New Set, Clone Set, Delete Set, Rename Set
  (`newworkingset`, `cloneworkingset`, `deleteworkingset`, `renameworkingset`) | Duplicate Tab | Create Set
  From Clipboard, Copy Set To Clipboard (`create_set_from_clipboard`, `copy_list_to_clipboard`) | Show
  Dependencies, Show Depending on Me (`showdependencies`, `showdependingonme`). With no set selected, only
  Open In Tools, New Set, Duplicate Tab, the two clipboard items are enabled.
- **Tools**: Tools ▸ | Thumbnails ▸ (Clear Thumbnail Cache, Prune Stale Thumbnails, Reload Thumbnail
  Config) | Asset Cleanup..., Import Loose FBX Files..., Asset Warning Scan ▸, Reset All Tool Settings... |
  Show Rejected Assets ✓, Show Hidden Assets ✓ | Options....

The tab strip starts with a home button, then **All Assets** and **Most Recently Used Assets** (the MRU
working set; assetsystem.dll string "Most Recently Used Assets"). The Preview dock sits right of the
page: the preview above a splitter, the info text below, "(No Info)" with nothing selected.

### 1.5 Drag source

`CQAssetListModel` declares two MIME types, `text/plain` and `text/uri-list` (`AB:0x180077c30`). Its
mimeData (`AB:0x180078084`) sets three payloads:

- `application/x-source2-assetname`: the UTF-8 names;
- `setText`: the names;
- `setUrls`: `file:` URLs [D].

The grid starts a drag with `BeginDrag`/`DoDrag` [D].

### 1.6 Asset tags and tile badges [T, D]

Tags are data, not code: `scripts/tools/core_asset_tags.vdata` (core pak01, `CAssetTagInfo`; CS2's
`game_asset_tags.vdata` is empty). Each tag has `m_TagName`, `m_TagDescription`, `m_TagIcon` and optionally
`m_AutoFilterTag` (a searchable-key filter), `m_RestrictAutoTagToAssetType`, `m_bTagHidesAssetByDefault`,
`m_TagColor`, `m_ThumbnailOverlayImage`. The grid draws each applying tag's icon in a column right of the
thumbnail; the option "Display small asset icons over certain preview thumbnails" adds the overlay image.

| tag | name | icon (`assetbrowser/asset_badges/`) | rule |
|---|---|---|---|
| `@overridden_asset` | Overridden Asset | `asset_involves_override` | in several search paths |
| `@inherited_asset` | Inherited Asset | `asset_not_in_leaf_mod` (orange arrow) | from a lower search path than the leaf mod |
| `@child_asset` | Child Asset | `asset_is_trivial_child` | hides by default |
| `@readonly_asset` | Read-Only Asset | `asset_from_read_only_searchpath` (blue lock) | read-only search path |
| `@no_content_asset` | Asset Without Content | `asset_with_no_content` (gold lock) | compiled only |
| `@fused_asset` | Fused Child Asset | `asset_is_fused_child` | `parent+child` |
| `@vmat_decal` | Decal Material | `vmat_decal` | `decal=1` |
| `@vmat_translucent` | Translucent Material | `vmat_translucent` | `translucent=1` |
| `@vmat_alphatest` | Alpha-Tested Material | `vmat_alphatest` | `alphatest=1` |
| `@vmat_tools_nodraw` | Tools Nodraw Material | `vmat_tools_nodraw` | `mapbuilder.nodraw=1` |
| `@vmat_material_layer_preset` | Material Layer | — | `MaterialLayerType!=""` |
| `@vmat_layered` | Layered Material | `vmat_blend` | `MaterialLayerCount>1` |
| `@compiled_with_warnings` | Compiled with Warnings | `common/compile_warnings` | vmdl, `compile_warnings>0` |
| `@animgraph_1_model` | Animgraph1 | `common/tag_animgraph1` | vmdl |

Every shipped asset (`metal_door.vmat` in the screenshot) shows Inherited, Read-Only and Without Content.

The browser computes the system tags from the asset index (read-only = no writable game search path,
without content = no content search path, overridden = several game search paths, child =
`IsChildResource=1`, fused = `+` in the name; inherited = every install asset, as the leaf mod is the
addon) and the auto tags by running each `m_AutoFilterTag` through the filter. Its badge icons are this
project's redraw (`web/src/assets/badges/`): Valve's colour per tag on a flat chip with a white glyph.
`@vmat_material_layer_preset`, which Valve leaves without an icon, gets one there (an extension).
The fourth badge in that screenshot, a white "M" in a dark circle, is in neither tag table nor any
`core/tools/images` folder (gap).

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

- calls picker vf10(1) (`AB:0x18006f020`, picker +0x119): Browse then selects all of the opened window's filter text (window vf1 `AB:0x18003e270` → `QLineEdit::selectAll`), so typing replaces it [D 2026-12-23] (port: `browseMaterials`, `AssetBrowser.tsx`; the press is used up by the window it opens, a later Tools > Asset Browser starts with an empty line);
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
   type vmat. The picker keeps a QPointer to the window (+0x108/+0x110) and puts its filter text +0x100 into the
   window's filter line (window vf0 `AB:0x18003e160`): the text the last asset was accepted with, empty at first [D]
   (2026-12-23; the note said "selects its current asset").
2. Accepting an asset in that window fires the picker's `IAssetSelectionListener` slot 0 (`AB:0x18006f560`).
   Plumbing [D 2026-12-23]: page signal `AssetDoubleClicked(IAsset*)` of the view → page signal `PageAssetAccepted`
   (`AB:0x180043574`) → widget slot `OnPageAssetAccepted` `AB:0x18004da70`, which, when the widget has a listener
   (+0xb0), emits `WidgetAssetAcceptedByListener` (→ window slot 25, which hides a semi-modal window, mode +0x190 = 1 or 2:
   `QWidget::hide`, `AB:0x180011d18`) and then calls the listener (+0xa8) vf 0x10 with the assets and the current page's
   filter text (`AB:0x18013be60`). Slot 0 stores that text in the picker's +0x100, then calls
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
2. `CMapView::GatherAssetsUnderCursor` `0x180179fa0` lists the assets, in this order, nothing removed as a repeat:
   - first trace, mask 0x98 (8 no tool handles, 0x80 unselectable nodes too, 0x10 the inner node of an instance or
     prefab, CMapInstance vf225 `0x18098a910`), the **first** hit only:
     1. `0x1807e8000` the material of the hit draw call of the node's CModelHelper, as drawn (`0x1807e7d60`:
        materialoverride, else the override table, else the skin's); a hit on no draw gives the materialoverride alone;
     2. the node's vf 0x4c8: CMapMesh `0x1809a3410` the hit face's material (vf 0x4c0 `0x1809a3290`); CMapSmartProp
        `0x1809bc470` the hit part's material, the part's model, the .vsmart; empty for the other classes;
     3. `0x1807f3450` the effect of the first CParticleHelper of the subtree (children first, `0x1807f1650`);
     4. `0x1807f1190` the material of the first COverlayHelper of the subtree (`0x1807f0030`);
     5. `0x1807e8a20` the model of the node's first shown CModelHelper, for a hit on a draw call;
   - second trace, mask 0 (tool handles too; a hit inside an instance is the outermost instance's): a CMapPrefab adds
     its target map `0x180999f50`.
3. It takes the first asset of the requested type and fires **EventHammerAssetSelected_t**
   (`0x18017c5b0`) at the session (+0xb8) and the document (+8). Suppression rules as above.
4. If nothing matches it beeps.

The pane's `0x1801bff80` selects in the tab without switching to it (browser vf7, `AB:0x18004eb10`: the preset's type
filter, then the selection; no setCurrentIndex). Port: `assets/assets-under-cursor.ts` (the list), `viewport/draw-hits.ts`
(the hits with their draw), `assets/asset-selected.ts` (the event), `viewport/commands/material-commands.ts` (both lifts
and the face tool's), `context-menu/asset-items.ts`. The cursor is the bind manager's (`+0x120`), also for a key or a
menu item (`BindManager.cursor`, which a key press used to reset to 0, 0). The browser has no asset system lookup here: a name no asset has is listed too.

The session handler turns a vmat into `SetActiveMaterial`, which in turn moves the browser selection (§2.5).

Two tools have their own lift command. Their chord (Shift+RMouse) ties with MapView/MaterialTraceLift, and every equal-length match runs (APP.md §5), so in those tools both lifts fire. The middle mouse button is never a material action: MMouse is LassoSelect in the selection tools. Both call `SetActiveMaterial` directly, through
`CMapView::FindAssetUnderCursorOfType` `0x180179c40`:

- `ToolFaceSelection/TraceAndLiftMaterial` (Shift+RMouse, `0x1803848e0`). It also copies the tile-mesh
  state when the hit is a `CMapTileMesh`.
- `ToolPainting/TraceAndLiftMaterial` (`0x18034a2a0`).

`ToolFaceSelection/LiftMaterialFromSelection` (`0x180382810`) lifts the hovered face's material (tool+0x488), else the one all
selected faces share (`0x18038b620`; different names → nothing). The merged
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
   `0x1809eb0d0` and `0x1809eb130` [D] (2026-12-10; 20261112 0x1809eb0e0 / 0x1809eb140, called at
   0x180180b60 decompile line 66–67): each takes the material resource (null, empty handle or handle
   flag +0x18 bit 1 → false), reads an int attribute through the material's vf 0x50 with hash
   0x39d2c674 resp. 0xbae2eddf (absent → 0) and returns `value == 1`. The hashes are the case-folded
   MurmurHash2 of `decal` and `overlay` (`bindHash`, lib/keybind/murmur.ts, the hash the paint
   attributes use; checked: `decal` → 0x39d2c674, `overlay` → 0xbae2eddf). So the drop refuses decal and
   overlay materials. Port already matched: `refusesFaceDrop` (features/static-overlays/overlay-drop.ts),
   called by Viewport's drop before `dropMaterial`; hash test in overlay-drop.test.ts.
4. Unless this is a preview it records undo "Drag and Drop Material" and marks the mesh.
5. If the selection mode saved at DragEnter (+0x160) is **5** (Faces), the hit face gets the material
   (`CHammerPolyMesh::AssignMaterialToFaces` with one face). Otherwise the **whole mesh** does. [D] (2026-12-11; was
   [I: face mode]): param_1 is the session's CMapViewDropTarget; DragEnter 0x18017f770 writes +0x160 =
   0x180089690(doc+0x120) = selection manager +0x10, the selection mode (the value ActivateObject passes to
   GetSelectionRoot; 5 = Faces in the mode table), and saves the selection for modes < 3. The drop reads the saved
   value, so a mode change during the drag does not count. Port: assign-material.ts noteMaterialDragEnter /
   materialDropOnFace, called by Viewport's dragenter and drop (test assign-material.test.ts).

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

   **Format (version 16)** [D: loader `AS:0x180063520`, tables and handles `AS:0x180099240`; T: the
   user's csgo file]:
   - header: magic `0xC4CCACE9`, version `16` (11..16 accepted), asset count (csgo: 142,264), `1`;
   - eight string tables, each `u32 count` + NUL-terminated strings: mods (`csgo`, `core`,
     `csgo_addons/...`), folders (16,979), file names (183,555), extensions (76), searchable key names (361),
     string values (9,533), subasset types (8: `surface_prop`, `model_key`, ...), subasset names (22,542);
   - one u64 **asset handle** per asset: bits 0-9 extension, 10-32 name, 33-51 folder, 52-60 mod
     (`0x1ff` = none), 61-63 content or game (its own string table, `AS:0x180093a90`); an all-ones field means "none".
     The last two are "none" in every asset's handle and set in the handles of its files (`AS:0x18008e480`);
   - a binary KV3 block (`asset_ext_versions`), then each asset's record: search paths (game and content
     roots with size, CRC, writability, time), input dependencies, external references, child resources,
     special dependencies, **searchable keys**, subasset definitions and references;
   - trailer `0x049A48B2`.

   The assetsystem string "CAssetStringTable16 is overflowing 16 bits" names the tables [D].
   ValveResourceFormat's `ToolsAssetInfo` reads the whole file (all 142,264 records in about 1 s), so the
   browser index uses it instead of a second parser.
4. **Searchable keys** are written at compile time: resourcecompiler.dll has `AddSearchableData_*`, and
   assettypes_common.txt uses `m_RequireSearchableIntKey` [D strings]. The filter keys `shader`, `decal`,
   `overlay` and `tools.*` are therefore metadata emitted by the material compiler from the vmat (its shader
   and its attributes).

   The csgo file has 361 keys and 881,735 key/value pairs [T]. Material counts with the key set to a
   non-zero value: `translucent` 1,551, `alphatest` 609, `decal` 266, `overlay` 818, `MaterialLayerCount`
   3,026, `MaterialLayerType` 1,057, `mapbuilder.nodraw` 9 (core adds 49). `IsChildResource=1` marks 75,323
   assets (mostly the compiled `.vtex` children of materials), which `@child_asset` hides. Neither shipped
   file contains the key `hide_in_hammer` [T].
   **`tools.hide_in_hammer`** is a vmat attribute surfaced as a searchable key [D 2026-12-23]: the material compiler
   (resourcecompiler.dll, installed build, function part from `0x18010f602`) adds the members of the vmat's attribute groups as
   searchable data under the member's own name, an int with context vf 0x90 (`0x180168540`), a float with vf 0x88, text with vf
   0x98 (`0x1801685d0`). A `ToolAttributes` group does so member by member and stores nothing in the compiled material (loop `0x180110420`-`0x18011054b`).
   `Attributes`, `DecalAttributes` and `SystemAttributes` first fill the compiled material's int, float, vector and string lists
   (`0x1801106df`); the lists are then added (ints `0x180111ba0`, floats `0x180111ca4`, strings `0x180111fd6`; no such call for the vectors). No shipped CS2 material sets it [T: absent].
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
  (`AB:0x1800698be`, slot OpenRoot). The tool [D 2026-12-23]: toolframework2 vf 0x210 `0x18004c5f0` = the first
  engine tool of enginetools.txt / sdkenginetools.txt that is available (`0x1805a5790`) and lists the asset type's name in
  its asset types (met for vmat); without one, vf 0x218 `0x18004c810` = the first external tool whose file pattern takes
  the asset's path. With neither there is no item; a missing name shows "UNKNOWN TOOL".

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

### 4.1 Material thumbnails (2026-11-29, rewritten 2026-12-24)

The Active Material preview and the asset browser tiles show the asset system's thumbnail of the material.
Addresses: assetpreview.dll 20261124 unless named.

- **One path with the models** [D]: `0x180025f20` (256 x 256) builds the scene (`0x180025860` -> `0x18001b230`), sets the camera
  (`0x180025a50`) and renders (`0x1806c4810`) for both. The material draws with its own CS2 programs in the CSGO pipeline.
- **Rig** [D]: `MaterialThumbnail` (MATERIAL_THUMBNAIL) of csgo's `toolscenelightrigs.vdata`: no suns, no point lights, grid and
  exposure off, background (57, 57, 57), background map `maps/editor/toolscene_thumbnail.vmap`, the map that lights the model
  thumbnails (§4.2). core's file of the same name still has a sun, two point lights, (60, 60, 60) and EV -6..6; this section
  described that one before.
- **Background** [D]: `0x1806c51d0` stores the bytes / 255 without decoding them and they reach the pipeline as ClearColor, so 57
  is 0.2235 in the linear target and displays as 129..130. Every thumbnail with background in the user's caches of csgo and
  dkr_remix holds 129 [C]. What an old cache holds (ze_doom_p2: 65) says nothing about this build (below, "Caches that disagree").
- **What is drawn** (`0x18001b230`) [D]:
  - shader attribute `Sky` (0xf6c4aab0; sky.vfx, 64 materials): a CToolSceneSky (`0x1806d4030`), FOV 120, looking along +x;
  - `bPreviewAsCableParticleSystem` (0x59200c29; cables.vfx, 8 materials): `particles/dev/dev_cables_preview.vpcf`;
  - else a CToolSceneMaterialPreview (`0x1806d04a0`). String attribute `PreviewModel` (0x5eec6431, `0x1806d2200`; 407 shipped
    materials) naming a .vmdl: that model with the material on every part, framed by all its vertices (framing mode 1). Otherwise a
    plane (shape 2).
- **Plane** (`0x1806d2590`, mesh `0x1806d1590`) [D]: from (0, 0) to (32, 32) at z 1; the shorter side is 32 x its share of the
  representative texture (IMaterial2 vf 0xa8, materialsystem2 `0x18000b660`: the shader's texture attribute
  `RepresentativeTexture`, 128 x 128 without one). Attributes MaterialEditorPreviewUMin / VMin / UMax / VMax, RectangleWidth /
  Height and Centered change it; no shipped shader or material has one. 20 x 20 quads. VertexPaintBlendParams go up in five
  bands of v (none, x, y, z, w), so **a blend material shows its layers one above another**. Tint and colour are 1.
  The layout 0x182c67e40 also has LowPrecisionUv1 (the uv again) and VertexPaintBlendParams1 (the first three band weights): no
  vertex program of the 237 shipped shaders takes the latter (their input signatures read, 2026-12-24), so the port leaves it out.
  MaterialEditorPreviewYSwingAmount / YSwingPeriod (default 2) turn the plane by amount · sin(2πt / period) only while the object's
  +0x140 is set (0x1806d30de); the ctor 0x1806d04a0 clears it, and no direct write to it was found in 0x1806c0000..0x1806e0000.
- **Camera** (`0x1806da5a0` mode 2) [D]: straight down, +y up, FOV 30, so high that the longer side fills the view; the other axis
  sits at the left / top edge, the rest is background.
- **Port**: `assets/material-plane.ts` (all 441 vertices, 2,400 indices and 8 cameras equal the dll's own code run in unicorn,
  `tools/re/assetpreview/plane_emu.py`), `models/material-thumbnail-render.ts` in the model thumbnails' worker,
  `shader-attributes.ts representativeTexture`. Cached per path in this browser until Clear Thumbnail Cache; A tile
  is drawn again when the asset's fingerprint changes (below).
- **Which materials it reaches** (2026-12-24, 6 shipped materials of each shader through the program selection, translation and
  constants; nothing was drawn): all six of character, complex, unlitgeneric, simple, textile_layer, water_fancy, lightmappedgeneric,
  vertexlitgeneric, 2way_blend, foliage, static_overlay, environment, environment_blend, 3layer_parallax, decalmodulate, weapon_sticker;
  part of glass, water, effects, simple_liquid, projected_decals, generic (its F_UNLIT combo has no program with the probe) and weapon.
- **The tile of each kind** [D, ported 2026-12-24, `models/material-thumb-modes.ts`]:
  - `Sky` (CToolSceneSky 0x1806d4030, 0x1806d41c0): scenesystem's sky object (0x180155aa0) alone, tint 1, fog type 1 (0x1801557e0)
    with the density 0 of a scene without fog; FOV 120 along +x.
  - `ui` (mode 3, 0x1806d2a7a, 0x1806c0d99..0x1806c1059): the material draws one quad (0x1806ced80) over a 2048 x 2048 RGBA8888
    target cleared to 0; the plane shows it through materials/tools/ui_material_preview_on_model.vmat.
  - decals (mode 1, 0x1806d2736, 0x1806d3571..0x1806d3737): the plane is materials/dev/gray_50.vmat and the material a projected decal
    over it, box (width, height, 32). The mode asks for the attribute `decal`, not the shader, so csgo_decalmodulate (26 materials) and
    aoproxy_splat have it too [D 2026-12-25]: their program draws the decal object's own mesh, a unit cube with a position stream only
    (scenesystem 0x180076980, indices 0x18066f4d0, draw 0x180076f80). Every other stream reads 0, so the whole cube has the texel at uv 0
    and the tile is the gray plane, as a rule unchanged. An addon's cached tiles of blood3, bloodstain_002 and bloodstain_101 show
    that: flat 199 / 200, no picture [C]. Port: `decalMesh` (`models/material-thumb-modes.ts`).
  - mode 2 (bool attribute 0x98bed7f6): no attribute name of any CS2 shader or shipped material has this hash (2026-12-25), so nothing
    shipped is drawn that way; its name is unknown and it is not ported [O]. Tried: every identifier in the 38 DLLs of tools/re/binaries (162,308) and three-word compounds.
    The mode reads g_vLayerHeightRangeOffset1 and g_vLayerBlendParams1.w (0x1806d38aa..0x1806d392a). scenesystem tests the attribute twice: 0x1800d4723 gives
    the mesh object flag 8 and skips the `overlay` test, 0x180098ab8 classes the material before its `translucent` / `alphatest` tests [D].
    Flag 8 (object +0x80) is the one an `overlay` material gives (0x1800d4863 for both); that one also gets the match id "StaticOverlayLayer" (0x1800d4ac5..0x1800d4b03), which
    this attribute does not give. A search of scenesystem, meshsystem and client's pipeline (0x1811c0000..0x181230000) found no test of the flag alone and no layer
    that puts it into its required or excluded flags (+0x480 / +0x488) as an immediate [D 2026-12-25].
- **Render and post** (0x1806c4810, view "ScenePreview" 0x1806c2b00) [D]: a linear HDR target with 4 samples, the resolve
  c / (1 + max c), the default tone curve, read back. Port: `models/thumb-post.ts`; a scene with a blend resolves plain averages
  [browser]. The background map's post_processing_volume does not apply: no tool scene reads it (PET_LIGHTING.md §6) [D 2026-12-25]; the cached
  pictures show the default curve [C].
- **Combos and expressions** [D, materialsystem2]: a shader's draw-time rules (0x180016090, 0x1800a59f0, 0x1800a5e90) choose the
  dynamic combos (`lib/vfx/combos.ts`); `time` 0x18009b630, `random` 0x18009b7a0 and the other functions 0x18009a760..0x18009ba50.
  Programs with more than 16 textures read same-sized ones as layers of one array [browser] (`lib/cs2-shader/array-pack.ts`).
- **Fingerprint** [D, 0x1807039d0, 0x180706820; assetsystem 0x18006ccf0]: over the asset and what it refers to. The port's number is made
  of the CRC-32s of the compiled files (`tools/thumbsrv/Fingerprint.cs`, `/fingerprint`), checked when a kept tile is shown.
- **What still has the look below** (2026-12-25, programs, sampler plan and constants of all 23,994 shipped vmat paths run outside a browser;
  cables, 8, are a particle system and were left out): 417 fail, 308 of them for reasons that remain. No `$NAME`, `ATTRIBUTE[hash]` or DamageSize
  is left among them.
  - 109 are generic.vfx with F_UNLIT: the running asset server is older than `pixel.dynamicRules` in `/shaderinfo`, without which the client
    applies no dynamic rules; with them D_BAKED_LIGHTING_FROM_PROBE is cleared and the program exists. They draw once the server is rebuilt.
  - 145 tools_sprite (the editor icons and handles), 14 wireframe, 5 visualize_physics, lpv_debug_grid: their pixel programs take inputs no vertex program writes, or
    streams the plane lacks (tools_sprite: a geometry shader, HELPERS_LIGHTS.md §2.1, which WebGL does not have). 
    Their tile in Hammer is the graphics driver's choice: tools_sprite's geometry shader takes points and the plane is a triangle list, which Direct3D 11 leaves
    undefined. Tried 2026-12-25 with a shader of that shape: this PC's GPU draws a sprite at each triangle's first corner, Microsoft's software
    renderer draws nothing. The port shows the icon itself [browser].
  - 28 csgo_weapon with 18 textures (souvenir crates; the browser's compiler does not finish the packed program) and 11 glove previews with
    pattern paint (29 to 34 textures; one packed program drew black, cause unknown [O]).
  - the rest are dev, compute and ray-tracing shaders with no program or no vertex stream for a plane.
- **Seen in a browser** (2026-12-24): character, environment, environment_blend, customweapon, composite_inputs, customglove, a glove preview,
  sticker, lightmappedgeneric, static_overlay, foliage, ui, sky and the tools materials draw. A program with 16 textures that also reads the
  barn lights lost the WebGL context until commit d95acc76 (branch fix-shader-slot-crash) was applied; with it both materials tried drew.
- **Caches that disagree are old** [D 2026-12-25]: reflectivity_30 is 171 in the base game's capture, 177 in ze_doom_p2 and 212 in other
  addons. The rig's diffuse light alone (1.373) gives 170. assetpreview writes the cache through Windows' winsqlite3.dll, and a SQLite file
  names the version that wrote it last (byte 96). Every addon cache that holds this material (dkr_remix, s2c_rc_probe, s2port_doom,
  ze_doom_p2) says 3.51.1; Windows has 3.53.4 here since 2026-10-14, and the base game's cache says so. So the pictures that disagree are from
  Hammer builds before that day, not from the one the port follows. Compare with caches of 3.53.4 only.
- **Cache** [D, assetpreview.dll strings, `toolutils2/assetthumbnailcache.cpp`]: thumbnails are stored in
  `game/<mod>/tools_thumbnail_cache.sqlite3`, `CREATE TABLE Thumbnails (AssetPath TEXT PRIMARY KEY,
  Fingerprint INTEGER, PNGData BLOB)`.

**The look for a material the worker cannot draw** (a fit, not Hammer's picture; its background and light are those of core's rig):

- **Picture** [C, refitted 2026-11-30 on an 80-material capture of the base game's thumbnails, compared
  with the colour textures]:
  - Each thumbnail is a 256×256 RGB PNG; the material's tile fills the frame and is lit evenly.
  - The frame is sRGB-encoded **once**: `out = srgb(mix(bg, L · tint · albedo, cover))` with L = 1.375
    (least squares over the generic.vfx captures; RMS 0.7–5 levels) and bg = linear(60/255), the rig
    background, with no exposure on it.
    - reflectivity_30 148 → 171; toolsnodraw (252, 217, 36) → (255, 250, 42); toolsblocklight
      (152, 194, 74) → (175, 224, 86).
    - Translucent (toolsclip, toolstrigger, toolsplayerclip): least squares give the background term as
      60–69, so alpha blends over the rig background unexposed. Alpha-tested pixels below the reference
      show the background.
    - `F_UNLIT` (toolsskybox) passes the texture through unchanged.
  - The toolsnodraw text is the 64² texture magnified bilinearly (RMS 6.7 against Hammer's, the best of
    nearest, bilinear, bicubic and Lanczos).
  - Across 72 captures the rule halves the error of the previous one (mean RMS 63.5 → 39.7; generic.vfx
    40 → 3.8, csgo_lightmappedgeneric → 5.8). What remains is the shaders listed under "Not reproduced".
  - **Correction.** The 2026-11-29 fit ("sRGB-encoded twice", E = 0.8746, L = 1.5208) came from one
    addon's cache (`csgo_addons/dkr_remix`). That cache is washed out for every material it shares with
    the base game (reflectivity_30 211 against 169, toolsnodraw pale yellow (251, 248, 109) against
    (248, 241, 40)), so it is not the picture Hammer draws for base content. Fit thumbnails on base-game
    captures, and check a saturated material before trusting a fit made on greys.
- **Tint** [D, `/shaderinfo` variable tables, and the pixel programs of each shader through `/shader`, 2026-12-23]:
  - csgo_* shaders give `g_vColorTint` the expression `SrgbGammaToLinear(g_vColorTint)`.
  - generic.vfx gives it no expression.
  - It multiplies the linear albedo, most often by a weight: `mix(albedo, albedo * tint, w)`. In the csgo_* shaders it
    arrives through the vertex program (vertex colour x g_vColorTint).
    - w = `g_tTintMask.x` with F_TINT_MASK, else 1: csgo_complex, csgo_vertexlitgeneric, csgo_foliage, csgo_character,
      csgo_weapon, csgo_effects, csgo_simple_3layer_parallax; csgo_static_overlay when lit (unlit: always 1);
      csgo_simple_2way_blend's first layer with F_ENABLE_TINT_MASKS (the second reads .y). generic.vfx reads `.y`.
    - csgo_vertexlitgeneric adds g_flInverseBlendTint (`F_NOTINT ? -1 : 1-(F_TINT_MASK ? 1 : 0)`): F_NOTINT gives 0.
    - csgo_environment: `g_tHeight1.y`, always; with F_MATERIAL_REFERENCE (also a lit overlay that is one)
      `saturate((g_fTintMaskContrast1 * (y - 0.5) + 0.5) * g_fTintMaskBrightness1)` of it. csgo_environment_blend's first layer
      has that always, under g_nVertexColorMode1 (0 mask, 1 everywhere, 2 nowhere).
    - w = 1: csgo_lightmappedgeneric (its F_TINT_MASK has no program; g_vLayer1Tint multiplies in as well), csgo_simple,
      csgo_unlitgeneric, csgo_eyeball, simple.
  - Before the tint the environment shaders adjust the first layer's colour [D, the same programs, 2026-12-23]:
    csgo_environment `a = mix(a, M a, saturate(g_tHeight1.y))` with M = g_mTextureColorAdjust1 (g_vTextureColorTint1 and the
    contrast / saturation / brightness, around the texture's average); csgo_environment_blend first `a = g_mTextureAdjust1 a`
    with g_bAdjustBaseColor1, then the same mix by the contrasted mask. The recolouring by the model tint after it is
    weighted by `g_flModelTintAmount * (1 - min(tint))`, 0 for the white a thumbnail draws with.
  - Blend materials, csgo_liquid, refract, water, decalmodulate, weapon_sticker, textile_layer and solidcolor have no rule here and need
    none: every shipped material of those shaders draws with its own program (the count above, 2026-12-25), so none comes to this look.
    Should a program ever fail to load, the look shows the first layer, tinted everywhere [browser].
  - Port: `thumbnail-tint.ts` (the weight), `thumbnail-mask.ts` (the mask, read as stored floats: the height texture's alpha is
    near 0 and a 2D canvas would wipe its colour).
- **Not reproduced by the look**: shaders whose output is more than albedo × light: metalness (`metal_door`), transmissive foliage (RMS 16
  after alpha test), `csgo_customweapon` paints (Hammer draws the composited paint, 2:1, in the top half) and `csgo_composite_inputs`.
  They draw with their own programs under the rig now (above), not with this look.

Look: `web/src/features/assets/lit-thumbnail.ts` (the rule above) and `thumbnail-look.ts` (tint and
alpha mode from `/material` and `/shaderinfo`).

### 4.2 Model thumbnails (2026-12-04)

The asset browser's Models tiles show the asset system's render of the model (assetpreview.dll 20261124,
`tools/re/binaries/assetpreview_20261124.dll`; disassembled with hdis.py / disasm.py, ReVa was down).

- **Camera** [D, `0x180025a50`, called from the thumbnail render `0x180025f20` after the scene is built by
  `0x180025860` and advanced twice by 0.1 s (`0x1806c6420`)]:
  - FOV 30 (`0x182a79d28`); 120 when the scene holds a `CToolSceneSky` (`0x182a79d38`).
  - A `CToolSceneModel` whose model keyvalues have `editor_camera` (ModelDoc's EditorCamera node, "Authored
    camera used by the asset browser when generating this model's thumbnail") supplies `angles`, `fov`, and,
    with `auto_frame_position` false, `origin`; with it true the framing below runs with those angles (mode 4).
    Defaults: auto_frame_position true, angles and origin 0 0 0, fov the 30 (120) above. The table is found with any case
    (`0x18057e270`). GetVector `0x18068cb00` takes an array, or a string split at spaces, of exactly 3 values.
  - Otherwise the framing mode comes from the scene's bounds query (`vf +0x28`, mode 4 asked; out param).
    Framing `0x1806da5a0`, modes 0/1: r = half the bounds' diagonal (10 before the halving if not finite), distance =
    r / sin(fov / 2) (`tier0!V_sinf`), view vector (-1, -1, -1) / sqrt 3 (`0x1809ec25c` = -1, `0x1809edb0c` = 3),
    camera = centre - view x distance, angles = VectorAngles(view) (no roll); far = max(2 (distance + r), 10000)
    (`0x1809fbe24`), near = far x 1e-4 (`0x182a79cd4`). Mode 4 instead rotates (1, 0, 0) (static init
    `0x180004770` from `0x180a243f0`) by the given angles. A camera nearer to the world origin than r + near (not on it) is
    then moved out along its own direction to r + near (`0x1806da928`-`0x1806da9ee`); the angles stay.
  - Bounds [D, 2026-12-23]: CToolSceneModel's query is `0x1806cb700`. Bit 4 (asked here) -> `0x1806a06d0` (pet.dll twin
    `0x1803bdf40`): the box of every vertex of every triangle-list draw of every scene object of every render mesh of the
    model (CModel +0x70 / +0x78: all LODs, whatever the mesh group), from the mesh system's CPU copy (mesh +0x200, filled
    by meshsystem `0x180029ff0` because toolframework2 `0x180045ca0` turns it on, vf 0xc0), skinned by the instance's pose
    (the bind pose: the thumbnail sets no sequence), leaving out vertices with a squared length of 1e12 or more; the box is
    then moved by the node's transform. Without any vertex: the instance's own box (+0x18 / +0x24). The query answers mode 1.
    The averaging of two boxes (factor 0.5, `0x182a79cec`) needs the two last arguments, which the thumbnail's call
    `0x1800260d6` passes as 0.
    A model with cloth is framed the same way [D, 2026-12-24]: the pose `0x1806a8dd0` that skins the vertices never reads the
    cloth simulation (instance +0x3e0). Without a sequence (+0x2b8 empty, vf 0x78 returns 0) it takes the bind pose
    (`0x1806a9359`, `0x18057ee00`); the branch that treats cloth bones apart (`0x1806a91eb`) runs only with a sequence. The
    step's update `0x1806cda30` -> `0x1806cc5d0` -> `0x18069f000` passes 0 as "simulate" (r8b), so the cloth's own update
    `0x1806a8310` is skipped. [O] the picture, not the framing: `0x18069f000` still makes the cloth object (`0x1806a3e20`), the
    preview's physics world steps at up to 1/60 s (`0x1806c6617`..`0x1806c6714`) and the draw gets the cloth object
    (`0x1806a9ff0`). Whether vphysics2 moves it in those 0.2 s without `0x1806a8310` is not read; the port draws the bind pose.
  - `preview_model_vertex_framing_enabled` is a KeyValues key (hash 0x4a669af8) of the preview's saved settings, written from
    vf 0x170 (`0x180024534`) and read back at `0x180024756` into setter vf 0x178. The control is the check box "Preview Model
    Vertex Framing" of the Asset Browser's settings dialog ("Frame preview models using the bounding box of the vertices
    only. ..."; made at assetbrowser `0x18004153c`, applied at `0x180041f38` -> vf 0x178). It frames the interactive preview
    (`0x18002b797`), not thumbnails. The port has no settings dialog.
  - Port: thumbsrv `ModelFrame.cs` (GET /modelframe), `models/thumb-camera.ts`, `lib/geometry/fit-bounds.ts`.
  - Camera ctor `0x1806da540`: fov 45, aspect 1, near 5, far 20000 (overwritten as above); no parent.
- **Background / grid** [D, `0x180025860`]: the rig's background colour; the grid is that colour +-30 per channel.
- **Light** [D, `toolscenelightrigs.vdata`]: the THUMBNAIL rigs have no suns; their map
  `maps/editor/toolscene_thumbnail.vmap` has a key light_environment (brightness 1.6, angles 50 219.7, sky
  211 226 248 x 0.96) and a fill (0.4, angles 4.1 46.0 -22.9), plus a baked light probe volume and env_sky
  (toolscene_nuke_environment). The cached model thumbnails' background is 129 [C]: what (57, 57, 57), "Dark (Thumbnail)",
  displays as, for the bytes are not decoded (§4.1); "Light (Thumbnail)"'s 128 would display as 187.
- **Indirect light: the map's light probe volume** [D unless marked; csgo_complex D_BAKED_LIGHTING_FROM_PROBE
  pixel shader, scenesystem / client.dll 20261124]:
  - Texture: the env_combined_light_probe_volume (node 47, box +-2048, voxel 108, no edge fade) bakes to
    `_bakeresourcecache/maps/editor/toolscene_thumbnail_baked/env_light_probe_volume_47.vtex` in
    `content/csgo/maps/editor/toolscene_thumbnail_bakeresourcecache.vpk` (name: the FGD's bakeresource helper,
    `<prefix>_<node id>`). 40 x 40 x 240 BC6H: 40^3 probes per face, the six faces stacked along z as +x, +y, +z,
    -x, -y, -z (the shader's face offsets `mix((0, 1/6, 2/6), (1/2, 4/6, 5/6), step(n, 0))`). This bake holds one
    8 x 8-block tile per face repeated over the whole volume (384 distinct blocks): the empty map lights every
    probe alike. At the origin the faces are about +x 0.119, +y 0.103, +z 0.119, -x 0.116, -y 0.132, -z 0.144
    (linear, slightly warm).
  - Encoding: `WorldRenderer/LightProbeVolumeAlgorithm` "None" (vs "EncodeRGBM") and `.../ColorSpace` "linear"
    (vs "srgb") by default (`0x18019cd40`); gameinfo sets neither, so the texels are linear irradiance.
  - Sampling, per `PerViewLightProbeVolumeConstantBuffer_t` record (400 x 0x90; `UploadLightProbeVolumeConstants`
    `0x1801ba530` → `0x1801baa00` copies `CSceneLightProbeVolumeObject` +0x130): p' = _m0 (p, 1); z / 6;
    clamp to _m1 .. _m2; z x 6; x _m5 + _m7; z / 6; + the face's sixth; sum over axes n^2 x sample; x _m4. The
    visibility texture _m6 is read at saturate(p') x _m5 + _m7, so p' is the box as [0, 1]^3. The volume's weight is
    a smoothstep box fade; the light_environment's sky term gets 1 - weight, so a model inside the box has no sky
    ambient.
  - _m4 = the tool object's colour, 1 1 1 from its constructor (client.dll `0x18023a740`; its key parser reads none).
  - [D 2026-12-23] The record is written by client.dll `0x1802813c0`: _m5 / _m7 are 1 / 0 for this volume and the clamp
    is half a texel inside a face (THUMBNAIL_LIGHTING.md §2.1).
  - Diffuse = albedo x (1 - metalness) x (sum of light colour x N.L + probe irradiance x AO), with no 1/pi.
- Which THUMBNAIL rig the browser picks [D, assetpreview 20261124]: the scene builder `0x18001b230` gives back 1 for a .vmdl (`0x18001b366`; a
  .vmat overwrites it with 2, `0x18001b43c`), and `0x180025860` then applies the rig at +0xf0, made by `0x180024030` as type 1 (THUMBNAIL),
  index 0: the first one of that type in the file, "Dark (Thumbnail)". Nothing sets another index. Its background agrees with the pictures [C].
- **Specular: the parts draw with their own CS2 programs** (2026-12-04). The full reversing log, every [I] with its reason, and the dead ends are in THUMBNAIL_LIGHTING.md. Each part is drawn with its material's
  CsgoForward programs (`features/materials/cs2-material.ts`), through an engine view of the thumbnail scene's own
  (`features/models/thumb-view.ts`), so normal maps, metalness and the cubemap reflection are the shaders' own:
  - Lights: the shadowed light_environment is the view's sun and the other one a directional barn light, as in PET's
    preview. The model casts shadows on itself through the sun's cascades (THUMBNAIL_LIGHTING.md §6.2).
  - Probe and envmap: the combined volume is one probe volume and one envmap, binned into the view's one cluster, with
    D_BAKED_LIGHTING_FROM_PROBE 1 and D_SPECULAR_CUBE_MAP_STATIC 0 [D: THUMBNAIL_LIGHTING.md §6].
  - Record offsets in PerViewLightingConstantBufferGpu_t (from the probe combo's SPIR-V):
    - +0x140 / +0x150: the envmap and probe cluster headers (slice word base, tile word base, words). The barns use
      cull words 0/1, envmaps 2/3 and probes 4/5.
    - +0x190 `_m16[i]` (0x90 each): world → box mat4x3, mins, cube-array layer, maxs, texture, fade, tint, `_m7`.
    - +0x4990 `_m17[i]` (0x60 each): world → box, mins, maxs, fade, the probe record's index.
    - +0x184 `_m15.y`: the reflection's mip scale, lod = it × sqrt(roughness).
  - The probe record (PerViewLightProbeVolumeConstantBuffer_t, 0x90 each) is laid out as in "Indirect light" above.
  - `_m7` is the cubemap's own diffuse light as a linear function of the normal. The reflection is scaled by
    min(luma(probe light) / dot((N, 1), `_m7`), max(r·lb_norm.x + lb_norm.y, 1)). The browser builds `_m7` from the
    cubemap's stored VTEX_EXTRA_DATA_CUBEMAP_RADIANCE_SH (27 floats, L2 per channel; thumbsrv `radianceSh`; VRF keeps
    only the entry's array header, so thumbsrv follows it into the file), as client.dll `0x180230d50` does [D]: the
    tinted luma of L00 and of the linear terms as irradiance / π, turned by the entity and scaled to stay positive.
  - Fade is 1 / edge_fade_dists, FLT_MAX for 0; the boxes are grown by 0.1; tint 1; `_m15.y` = log2(256) − 3 = 5
    (THUMBNAIL_LIGHTING.md §4.1) [D].
  - csgo_vertexlitgeneric has only quality-0 programs outside ToolsVis (LIGHTS.md). These reflect the
    LowShaderQualityFallbackCubemap scaled by the diffuse light, not the envmap, and read the same `_m15.y`.
  - The worker binds its own compare-depth texture (its cascades', THUMBNAIL_LIGHTING.md §6.2) and 1×1×1 cookie set. The editor-rendered shadow atlas and
    cookie set are never drawn there, and a sampler2DShadow on a texture with no compare mode fails the draw.
  - A part whose programs cannot be had keeps the colour-texture look, lit by three's lights and the probe volume.
  - **Bug found on the way, which also affects the viewport's lit modes:** three 0.187 uploads only level 0 of a
    `DataArrayTexture`. Every cube-map array (`cs2-textures.ts` cubeArrayTexture) therefore read black at any
    roughness lod above 0. It is now a `CompressedArrayTexture` in RGBA, which uploads every level.
  - Measured against Hammer's tools_thumbnail_cache.sqlite3:
    - nuke_sign_arrow_down: mean 227, Hammer 234 (220 with the look material).
    - The map tokens: (167, 143, 89), Hammer (159, 145, 107); they were (199, 171, 104), diffuse.
  - Ours shade the coins' rims with a little more contrast than Hammer's [O].

Browser: `web/src/features/models/model-thumbnail-render.ts` (worker; queue in `features/assets/thumbnail-queue.ts`).

## 5. Gaps

- The "M" circle badge under the three tag badges on shipped assets (§1.6): source not found.

- The grid tile pixel size for each zoom level (0..4) was not found. Only the level names and the default
  (Medium) are known.
- The meaning of the two material tests in the drop path is unknown.
- The exact accept gesture in the stand-alone window that reaches the picker listener is not settled
  (double-click and the Accept button both exist).
- The MIME payload separator for several assets is not settled.

## Browser layout (decided 2026-11-30)

The browser Asset Browser keeps **its own layout** (scope sidebar with folders, type strip, search row,
grid, footer actions). The user judged it better than Valve's window; that is a recorded decision, not
drift. Valve's pieces are ported into it: the Working Sets and Tools menus (§1.4.1), the tag badges (§1.6),
Most Recently Used Assets, and the Preview dock. Show Dependencies / Show Depending on Me list the picked
asset's references from the index (Valve lists a working set's). The viewport asset pane
(`AssetPane.tsx`) follows §2.1 and §2.5 on the same index. Favourites, My Uploads and Public Repository are this
project's extensions.

**Why it had drifted.** This doc was written from strings and disassembly only ("Nothing was run"). Strings
give item names, not layout, and the port notes above said "choose freely" for sizes and offered
extensions. The first browser version was then laid out by taste with lucide icons, and the shipped
`assetbrowser` image folder was never copied by `sync-game.mjs`, so Valve's own icons were not even
available. No one compared it with a screenshot of the real window until 2026-11-30. Rule from now on: a UI
port starts from a screenshot of the shipped tool next to the decompile, and anything not taken from either
is marked as an extension in the code comment and here.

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
- **Data pipeline (built 2026-11-30).** Valve's file is never shipped or committed. `npm run gen`
  (`web/scripts/sync-asset-index.mjs`) runs `thumbsrv --asset-index` (`tools/thumbsrv/AssetIndex.cs`) over
  the user's own `readonly_tools_asset_info.bin` files and pak01 listings and writes
  `web/public/game/asset_index.json` (gitignored): 147,247 assets with mod, size, flags (content, overridden,
  child, writable), every searchable key, subasset references as `ref:<type>` keys, and references as row
  indices. It is rebuilt only when an input is newer. The browser filter (`web/src/lib/asset-filter.ts`)
  implements §1.3 over it; the tags of §1.6 are evaluated from their own `m_AutoFilterTag` strings.
