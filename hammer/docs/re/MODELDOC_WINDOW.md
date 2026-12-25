# ModelDoc editor: application window, menus, toolbars, docks, status bar, commands, launch

Source: `game/bin/win64/tools/modeldoc_editor.dll` build 20261124, Ghidra program `/modeldoc_editor_20261124.dll`
(ReVa :8081), PE helpers in `tools/re`. Every address below is in that image (base 0x180000000). Command names
were matched from the imm32 hashes in the menu builders with `MurmurHash2(lower(name), seed 0x31415926 ^ len)`
(`tools/re/bindings.py murmur2`). Qt enum values decoded: DockWidgetArea Left=1 Right=2 Top=4 Bottom=8;
ToolBarArea Top=4; Qt::Orientation Horizontal=1 Vertical=2; QTabWidget::North=0.

Status legend: everything here is read from the decompile unless marked `[I: ...]` (not recovered, with what was tried).

---------------------------------------------------------------------------------------------------------------

## 1. Launch and application model

### 1.1 Tool registration
- `game/bin/sdkenginetools.txt`: `m_Name = "modeldoc_editor"`, `m_FriendlyName = "ModelDoc Editor"`,
  `m_Library = "tools/modeldoc_editor.dll"`, `m_ToolIcon = "game:tools/images/modeldoc_editor/appicon.ico"`,
  `m_InterfaceName = "ToolSystem2_ModelDoc"`, `m_AssetTypes = [ model_asset, modeldoc_template_asset, modeldoc_prefab_asset ]`.
- Exports: `CreateInterface` 0x180af2c80 (plus `InstallSchemaBindings`, `GetResourceManifests`).
- App class `CModelDocEditorApp` : `CBaseEditorSeparateWindowApp` : `CBaseEditorApp` : `CBaseToolSystem2`.
  Vtables 0x1813ed198 (10-slot secondary) and 0x1813ed1e8 (main). Main-vtable slots used below are relative to
  0x1813ed1e8 (vt.py listing from 0x1813ed198 minus 0x50).
- **Separate-window app**: every open document (session, `CModelDocEditorSession`, 0x1088 bytes, created by app vf 0xe0
  = 0x180201140) owns its **own top-level `CQModelDocEditorWnd`**. Session init 0x180224160 allocates the window
  (0x180215620), stores it at session+0x110, and calls the window init 0x1801278c0(wnd, app, session). There is no
  document tab bar inside a window; switching documents = switching windows (Ctrl+Tab session cycle popup, §5.1).
  Session init also loads `tools/modeldoc_editor_presets.txt` (GAME) into session+0x1038 (warns
  "Failed to load %s: %s" otherwise); it holds `game_preview_maps` / `game_preview_entities` lists for the game controls.

### 1.2 App init (app vf 0xc0 = 0x1802001e0)
In order:
1. `FUN_1805e14b0(1)`, settings struct at app+0x1f8 gets the outliner defaults (0x180244660).
2. Registers asset types `modeldoc_prefab_asset` and `model_asset` with the asset system (app+0x108 list).
3. Loads `tools/keybindings/modeldoc_editor_key_bindings.txt` (GAME). On parse failure:
   `QMessageBox::warning("Warning", "Failed to load key bindings.")`.
4. Loads the entity FGD (0x1804a2fd0 / 0x1804a54e0); on failure `QMessageBox::warning("Failed To Load Entity FGD", <error or "LoadEntityFGD failed">)`.
5. `FUN_180ba2530(app,"models")` (default content subdir for file dialogs).
6. File filters: open filter (app+0x48) `"All Model Files ( *.vmdl *.vmdl_prefab *.vmodel_template );;All Files (*)"`,
   save filter (app+0x80) `"Model Doc Files (*.vmdl *.vmdl_prefab *.vmodel_template );;"`. app+0x1a0 = 1.
7. Loads model archetypes (0x18020a280: `model_archetypes` / `archetype_list`, keys `friendly_name`, `description`,
   `wizard_list`, `check_list`, `default_entity`, `preview_commands`, `error_message`).
8. Registers 9 attribute-editor factories with the property editor system (fatal error if not connected).

### 1.3 First activation / no document (app vf 0x60 = 0x180200100)
`OnActivate(args)`:
- if `args[0] != 0` (files passed in) -> base 0x180ba0fe0 opens them.
- else if a session is active -> re-activate it (0x180ba2860).
- else shows the **"Open ModelDoc File" start dialog** with recent files (0x180201e00(app, 1, 1, &path)) and acts on its result:
  `0` -> open `path` (app vf 0x90 = 0x180ba0290 OpenFile(path, 1)); `1` -> Browse (FileOpen 0x180b9f6d0,
  `QFileDialog::getOpenFileName`, caption "Open"); `3` -> create a new document from the chosen file type
  (0x180b9f550: CreateSession, session vf 0x28 InitNew(name, template), add, mark new, SetActiveEditorSession).
  Cancel -> nothing (no window).

So on launch with no file, the user sees only the start dialog (no empty main window).

### 1.4 Start / New dialog (0x180201e00)
- Built from `tools/layout/modeldoc_editor/open_dialog.vqlayout` (base dialog class 0x180ba8790; widget names
  `RecentFilesGroup`, `RecentFilesTable`, `NewFileTypesGroup`, `NewFileTypesTable`, `BrowseButton`, `CancelButton`).
- Title "Open ModelDoc File", icon = app icon (app vf 0xa8). Size 900 x 500, or 900 x 700 when recents are shown.
- One "new file type" row: { extension (0x18076cc20(0)), "Model", "Generic Model Document" }.
- Recent files filled from the app's recent list (0x180b9ef30) only when `showRecents`.
- Layout (vqlayout): banner (64x64 `tools/images/modeldoc_editor/open_banner_icon.png` + "ModelDoc Editor",
  24px bold Arial Black, rgb 200,220,233); "Open Recent:" group (hidden unless filled) with "Double-click a file to open"
  and a 2-column table "Filename" | "Path" (min height 236, section 250, row 18); "Create New:" group with
  "Double-click a new file type to create" and table "File Type" | "Description" (row 16); buttons
  " Browse For File " (`tools/images/common/folder.png`) and " Cancel " (`tools/images/common/cancel.png`), 12px bold.
- Result codes: 0 = recent file chosen, 1 = Browse, 3 = new file type chosen (others = cancel).
- Callers: startup 0x180200100 (recents on, h 700), FileNew path app vf 0x88 = 0x180201bb0 (no recents, h 500,
  only result 3 acted on), NewEditorWindow 0x180201da0 (same as FileNew).

### 1.5 External open requests (app vf 0x80 = 0x180200ab0, KeyValues from asset browser / other tools)
- `convert_legacy_model` (string) -> legacy import 0x1802025b0(path, `import_boneflags`, 1, `automatic_quiet_import`).
- `select_anim` -> for every session (filtered by `model_name` vs session path, CONTENT then GAME relative, `.vmdl`)
  find the animation node by name and select it.
- `model_name` + `material_name` -> find/open the session for `model_name` (app vf 0x90 OpenFile), activate it,
  then select the material reference (0x18022ba20).

### 1.6 Window title
- Base window init 0x180b9ae20 first sets icon (app vf 0xa8) and title = app name (app vf 0xb0).
- `CQModelDocEditorWnd::UpdateTitle` 0x18012ab40: `"ModelDoc :: " + SessionDisplayName(mode 2)`;
  `SessionDisplayName` 0x180b83110: mode 2 = base filename (mode 1 unqualified, mode 0 content-relative path),
  then appends `" [ READ ONLY ]"` (session+0x10), VCS tags when P4 is on (`" [ NOT IN VERSION CONTROL ]"`,
  `" [ OPENED FOR ADD ]"`, `" [ CHECKED OUT ]"`, `" [ OPENED FOR DELETE ]"`, `" [ OPENED FOR INTEGRATE ]"`,
  `" [ NOT SYNCED TO LATEST REVISION ]"`), and `" *"` when modified (session vf 0x58). Empty path -> "ModelDoc :: ".
  Re-run on CommonToolEvent_DocumentModifiedFlagChanged_t (0x18012c3b0).

### 1.7 Settings files
- `game/_toolsettings/modeldoc_editor/settings.txt` (KV3). Top keys seen: `geometry`, `state` (QMainWindow
  saveState base64), `screen`, `floating`, `dockwidgetsvisibility`, `General` (autosave: "Closed Correctly",
  "Perforce Integration", "Custom Changelist", "Time Between Saves" 15, "Max Autosave Space 2" 2000,
  "Max Saves Per Map" 5, "Load Autosave On Crash", "Autosaves Enabled"), `RecentFiles` ("Filename N",
  "ClosedCorrectly N", "Autosaved N", "DisplayInList N"), `NewFiles`, `BaseEditor` (`LastLoadDirectory`,
  `LastSaveDirectory`), `EditorSettings` (§7).
- Window state keys (base 0x180b9c58b / 0x180b9d0a9): `geometry`, `screen`, `state`, `floating`, `forceVisible`.
  Restore: base 0x180b9c500 `restoreState(state, version = wnd vf 0x188)` at the end of DefaultLayout.
- ModelDoc window save/restore of `dockwidgetsvisibility` (the ToggleDockWidgets memory): restore 0x180126c00,
  save 0x180127640 — array of `{ objectName, isVisible }`.

---------------------------------------------------------------------------------------------------------------

## 2. Main window `CQModelDocEditorWnd` (qmodeldoc_editor_wnd.cpp)

RTTI: `CQModelDocEditorWnd` : `CQBaseEditorWnd` : `CQMainWindow` : `QMainWindow`; vtables 0x181395698 / 0x181395658 / 0x1813956e8.

### 2.1 Init 0x1801278c0(wnd, app, session)
1. base init 0x180b9ae20 (icon, app title, bind target, Asset/Version-control plumbing, base vf 0x180).
2. wnd+0x130 = session.
3. **CreateWidgets 0x180127ee0** (central widget, docks, toolbars, status bar — §3, §4).
4. **CreateMenus 0x180129b30** (§2.3).
5. **DefaultLayout 0x18012a910** (§4.2).
6. **UpdateTitle 0x18012ab40**.
7. Connects every dock's `dockLocationChanged(Qt::DockWidgetArea)` -> `MarkSettingsDirty()`; the "new window"
   actions of Outliner / Node Editor / Node Worksheet / Find&Replace docks (dock+0x38 `triggered()`) ->
   `OnNewNodeOutlinerWidget()`, `OnNewNodeEditorWidget()`, `OnNewNodeWorksheetWidget()`, `OnNewNodeFindAndReplaceEditor()`.
   Timeline widget `AnimCaptureDeselected()` -> anim capture toolbar `DeselectAnimCapture()`;
   `TimelineCycleChanged(float)` -> `StopRecording()`.
8. Event listeners on the session's doc (0x18012c090 etc.), bind-target registration (wnd+0xf0, session+0x68,
   session+0xd30, compile debugger).

### 2.2 Window bind target `ModelDocEditorWnd` (descriptor init 0x180126370, line 0x3c)
| command | handler | what |
| --- | --- | --- |
| ResetLayout | 0x18012ad60 | DefaultLayout(), then raise Node Editor and Animation Controls docks, clear the toggle map |
| ToggleDockWidgets (Shift+Alt+Z) | 0x18012ae10 | if no saved map: remember each dock's `isVisible()` by objectName (FNV-1a hash map at wnd+0x280) and hide all docks; else restore each dock's visibility from the map and clear it |
| NewNodeOutliner | 0x18012b200 | open an extra Source Content Outliner dock |
| NewNodeEditor | 0x18012b560 | open an extra Node Editor dock |
| NewNodeWorksheet | 0x18012b660 | open an extra Node Worksheet dock |

### 2.3 Menu bar (CreateMenus 0x180129b30), in order

**File** (base `CQBaseEditorWnd` menu, created 0x180b9a420; rebuilt on `aboutToShow` by 0x180b9b350, which ends
with wnd vf 0x1b0 and 0x180b9c210; ModelDoc's extra items are inserted by wnd override 0x180129690, which first calls
the base rebuild). Menu items bound to commands are `CQBindableAction` (0x180a4ba30: shortcut text comes from the
key binding of the command in the given bind context; the context for File items is the app (app+0x30)).

Items (command hash -> name): &New FileNew 0xe6163f8c; &Open FileOpen 0x507944f4; &Reload From Disk FileReload
0x124521cf; &Recent Files submenu (wnd+0x88, rebuilt on aboutToShow by wnd vf 0x1b0 = 0x180b9bd10: entries whose
file no longer exists (QFileInfo::exists) are dropped, then the first 10 as `"&%1 - %2"` (%2 = the path after the
content root + "\", V_StringAfterPrefix), then "Clear Recent File List" (ClearRecentFiles 0x3be0a4e0, wnd+0x98, icon
`game:tools/images/common/clear_list_sm.png`) only when the list is not empty; an empty list gives one disabled
`"<No recent files>"`; the list itself (app+0x98) keeps max(app vf 0x178 = 0x180209bd0 → 100, 10) = 100 entries,
Add FUN_180bb4210 moves a path to the front (case-blind match FUN_180bb4800) and skips `*_autosave` extensions);
optional "Asset" submenu (only when wnd vf 0x1c0 returns true; ModelDoc's window vtable 0x1813956e8 keeps the base
0x18004ff40, which returns 0, so the File menu has **no** Asset submenu); &Save FileSave 0xda0b9a3f; Save &As... FileSaveAs 0x28b041d8; &Close FileClose 0x627a5c10;
&Version Control submenu (only with P4: Check Out / Check In... / Check In All... / Status... / Add); E&xit
(`close()` slot of this window, no shortcut: closes its session only). ModelDoc adds: Save And Compile SaveAndCompileIfNeeded 0xb9d432dd; Save And
Force-Compile SaveAndForceCompile 0x493e469d; Import submenu; Export As... ExportAs 0x2d8ffa53.

Exact insertion order (0x180129690): both compile actions are `insertAction(before = wnd+0x68 = &Close)` after the
base rebuild, so the order is `&Save, Save &As..., Save And Compile,
Save And Force-Compile, &Close`. Then `sep = insertSeparator(before = E&xit)`, `insertMenu(before = sep, Import)`,
`insertAction(before = sep, Export As...)`. Final File menu:

```
&New                         Ctrl+N
&Open                        Ctrl+O
&Reload From Disk
&Recent Files              ▸ (&1 - … &10 - …, Clear Recent File List)
------------------------------
&Save                        Ctrl+S
Save &As...                  Ctrl+Shift+S
Save And Compile             Ctrl+Alt+S
Save And Force-Compile       F9
&Close
------------------------------
[&Version Control ▸ / ----]  (P4 only)
Import                     ▸
Export As...
------------------------------
E&xit
```

Import submenu (title "Import", parentless QMenu):
| text | command |
| --- | --- |
| Import and Convert Old VMDL | ImportFromVMDL (0x1433bb6d) |
| Import Loose FBX Files And Textures | ImportFromFBX (0x5f08a3b4) |
| Import Collision File | ImportCollision (0xf3594220) |
| Import Constraints File | ImportConstraints (0xaacc457) |

**Edit** (CQMenu "Edit", wnd+0x218, built by 0x18012a4d0; `aboutToShow` -> `UpdateEditMenu()` 0x18012a690).
Items are CQBindableActions in the window's own bind context (wnd+0x130 session +0x68):
| text | command | stored |
| --- | --- | --- |
| &Undo  (dynamic: `&Undo: %s`) | Undo (0xd813cf14) | wnd+0x220 |
| &Redo  (dynamic: `&Redo: %s`) | Redo (0x96fd9d15) | wnd+0x228 |
| ---- | | |
| Cu&t | CutSelectedNodes (0x67002625) | +0x230 |
| &Copy | CopySelectedNodes (0xa7e883d7) | +0x238 |
| &Paste | PasteNodes (0x41ef3e83) | +0x240 |
| Duplicate | DuplicateSelectedNodes (0xbe4732f7) | +0x248 |
| Find And Replace | FindAndReplaceStringAttrVals (0xf87d6a96) | +0x250 |
| ---- | | |
| &Delete Selected | DeleteSelectedNodes (0x26881c07) | +0x258 |

UpdateEditMenu 0x18012a690: undo stack = session doc (session+0x120, else +0x118). If the stack is not disabled
(0x1805e21c0 false): Undo enabled iff the current undo entry is valid (vf 0x18) and its text becomes
`"&Undo: <description>"` (0x180bdacd0); Redo likewise from the next entry, `"&Redo: <description>"`. Otherwise
"Undo"/"Redo" disabled. Cut/Copy/Delete/Paste/Duplicate enabled iff the doc's selection set exists and is non-empty
(0x1805e1440 / 0x1805e8cd0 == false). Find And Replace has no enable rule. (Strings "Disable Undo/Redo" and
"Repeat Command" are built but unused in this build.)

**Asset** (base 0x180b9a2e0, title "Asset", `aboutToShow` -> `UpdateAssetMenu(QObject*)`) — added right after Edit.
UpdateAssetMenu FUN_180b9d4c0: the session's asset (AssetSystem vf 0xb8 by the session's name) gets the Asset
Browser's asset menu (AssetBrowserSystem vf 0x70(menu, [asset], 0)); no asset → one disabled "(No Asset)". The
browser keeps Copy Asset Name of it (ASSETBROWSER.md "browser subset").

**Tools** (title "Tools"):
| text | target |
| --- | --- |
| Show Error List | slot 10 `ShowErrorList()` FUN_18012ad00: popup wnd+0x208 visible → refresh FUN_1800c82f0, else show; then raise + activate (never hides) |
| Debug Compile Steps... | slot 0xb `ShowCompileDebugger()`: wnd+0x210 show / raise / activate + FUN_1800c2810 |
| Copy/Rename... | slot 9 `ShowRenameDialog()`: active session (app+0x50) path → AssetSystem vf 0xb8 → AssetRenameSystem_001 (DAT_181aaced8) vf 0x68([asset]); no asset → QApplication::beep |
| ---- | |
| Create Attachment from Vertex | `CreateAttachmentFromVertex()`; tooltip "Create an attachment from a picked mesh vertex, using the last-used options." |
| Create Attachment from Vertex (Options...) | `CreateAttachmentFromVertexOptions()`; tooltip "Create an attachment from a picked mesh vertex, with options (name, alignment, influences, preview)." |
|  | both actions are wrapped in an option-box widget action 0x180a6d740 (main action + "options" button in one row) |
| ---- | |
| Check Compile State | SanityCheckCompileState (0x1ba82f43) |
| List File References | ListFileReferences (0x84150cfe) |
| Create One of Every Node | CreateOneOfEveryNode (0x41477b94) |
| Convert Animations to NmClips | CreateNmClips (0x7127d85a) |
| Create Default AnimGraph2 | CreateNewAnimGraph2 (0xe90f66b1) |
(The five command items use 0x18012a350 = CQBindableAction in the session context wnd+0x130 +0x68.)

**View** (title "View", wnd+0x260), contents in order:
- **New ▸**: Node Outliner -> NewNodeOutliner (0x4433810c); Node Editor -> NewNodeEditor (0xb8a4338e);
  Node Worksheet -> NewNodeWorksheet (0xa01321b6); **Preview Window ▸** (0x18012b8d0, below).
- **Toolbars ▸** (wnd+0x268, added to View last):
  - Default Layout -> ResetLayout (0x8b32346d)
  - Toggle Layout -> ToggleDockWidgets (0xdf76ca97, Shift+Alt+Z)
  - separator
  - each dock's `toggleViewAction()` (text = dock title, checkable) in creation order (§4.1 list wnd+0x138)
  - the In-Game Animation Capture toolbar's `toggleViewAction()` (the Settings and Preview toolbars get **no** entry)
All five View commands are CQBindableActions (0x18012a420) in the window's own bind context (wnd+0xf0); confirmed
from the disassembly at 0x18012a1a0..0x18012a2a6 (rdx = wnd+0x268 for the two layout items, the New submenu for the rest).

Preview Window ▸ (0x18012b8d0): one entry per view mode in the table 0x181721550 whose id passes
`(id & ~9) != 0 || id == 1`: **Perspective, 2D Top, 2D Bottom, 2D Front, 2D Back, 2D Right, 2D Left** (ids 1..7;
Invalid 0, Attachment 8, UV Map 9 excluded); each `triggered` -> 0x18012ca20(id) opens a new
`CQModelDocEditorPreviewWindow` dock ("Preview Window " + n, objectName "ModelDocEditorPreviewWindow_" + n) in that
mode. Then a separator (wnd+0x270) and **Attachment Camera ▸** (wnd+0x278), refilled on aboutToShow (0x18012bb50,
one entry per attachment `"Attachment Camera: %1"`).

No Help menu in this build (no "&Help"/"About" in the window; base `About...` string 0x181248ec0 belongs to the
global hotkey/CQMainWindow helper, not added here).

---------------------------------------------------------------------------------------------------------------

## 3. Central widget, popups

- Central widget: `CQModelDocEditorSceneWidget` (0xa8 bytes, wnd+0x1e0), `setMinimumSize(10,10)`, init 0x180102cb0
  (creates the viewport and the in-viewport game controls toolbar 0x1800d7b70 and view controls). One viewport,
  no document tabs. Bind context `ModelDocSceneWidget`.
- Error list popup `CQModelDocEditorErrorListPopup` (wnd+0x208): QWidget with window flags 0xb (Qt::Tool),
  800 x 1000 at (400,400), popup+0x60 = session; shown by Tools > Show Error List / ShowErrors (0x180238840; the
  Compiled Preview Outliner's errors button, hash 0xa02dc382). UI FUN_1800c8030: QTableWidget, 5 columns "Category",
  "Message", "Node", "", "" (150 / stretch / 150 / 44 / 44), no vertical header, no edit triggers, NoSelection.
  Refresh FUN_1800c82f0: title "Error List: <base file name>"; per message of every issue block (session +0xff8 /
  +0x1000): Category "Warning" (icon_warning_sm.png, Qt::yellow) when byte 0 is 0 else "Error" (icon_error_sm.png,
  Qt::red); Message (role 0x100 id, 0x101 fixed); with a node: Node `"%s: %s"` (class: name; no name → class; no
  class → "<UNKNOWN>"), "Go To" (FUN_18022af70(session, node, 0): undo step "Go To Node: %s", node selected; a node
  not in the document → beep) and, with a fix, "Fix" (FUN_1800c8e50; "Re-Apply Fix?" when already fixed); fixed ids
  (+0x70 / +0x78) drawn lightGray, struck out, no icon (FUN_1800c8cc0). Browser: `modeldoc-error-list.ts`,
  `ErrorListPopup.tsx` (MODELDOC.md §8 "Error list").
- Compile debugger `CQModelDocEditorCompileDebugger` (wnd+0x210): QScrollArea 300 x 500 (title "Compile Debugger"),
  bind context `ModelDocEditorDebugger` (ToggleDebugging Ctrl+Shift+F11, StepForward F11, StepBack Shift+F11,
  StartDebugging, EndDebugging).

---------------------------------------------------------------------------------------------------------------

## 4. Docks and toolbars

### 4.1 Created in CreateWidgets 0x180127ee0 (order = wnd+0x138 dock list order = Toolbars-menu order)
| wnd field | class (ctor) | objectName | window title | initial |
| --- | --- | --- | --- | --- |
| +0x168 | CQModelDocEditorOutliner_DockWidget (0x1800ee530) | `ModelDocOutliner` + suffix | `Source Content Outliner ` + suffix | shown |
| +0x178 | CQModelDocEditorNodeEditor (0x1800dada0) | `ModelDocNodeEditor` + suffix | `Node Editor ` + suffix | shown |
| +0x180 | CQModelDocEditorNodeWorksheetEditor (0x1800e4080) | `ModelDocNodeWorksheet` + suffix | `Node Worksheet ` + suffix | `hide()` |
| +0x188 | CQModelDocEditorFindAndReplaceEditor (0x1800cc2b0) | `ModelDocFindAndReplace` + suffix | `Find & Replace` (no suffix) | `hide()` |
| +0x190 | QDockWidget + CQModelDocEditorUndoHistory | `ModelDocUndoHistory` | `Undo History` | |
| +0x1a0 | CQModelDocPreviewAnimControls_DockWidget | `ModelDocPreviewSequenceList` | `Animation Controls` | 500x400 |
| +0x1a8 | CQModelDocPreviewAnimDetails_DockWidget | `ModelDocPreviewSequenceList` (**same name as Animation Controls — Valve's**) | `Animation Details` | 500x400 |
| +0x1b0 | CQModelDocPreviewMorphExplorer_DockWidget (0x180135e00) | `ModelDocPreviewMoprhExplorer` (sic) | `Morph Explorer` | 500x400 |
| +0x198 | CQModelDocEditorTimeline_DockWidget (0x18010a3f0) | `ModelDocTimeline` | `Timeline` | |
| +0x170 | CQModelPreviewOutliner_DockWidget (0x1801398d0) | `ModelPreviewOutliner` | `Compiled Preview Outliner` | |
| +0x1b8 | CQModelDocEditorBoneMergeTool_DockWidget | `ModelDocBoneMergeTool` | `Bone Merge Tool` | |
| +0x1c0 | CQModelDocEditorSoundEventPreviewTool_DockWidget | `ModelDocSoundEventPreviewTool_DockWidget` | `Sound Event Preview Tool` | |
| +0x1c8 | CQModelDocEditorPreviewClipBrowser_DockWidget (widget 0x1800fbc70 "Clip Browser") | `ModelDocEditorPreviewClipBrowser_DockWidget` | `Clip Preview` | |

Suffix = the QString argument; the default docks pass an empty QString, so the default titles have a trailing
space ("Source Content Outliner ", "Node Editor ", "Node Worksheet "). Extra docks from View > New pass a number.
Dock base `CQModelDocEditorDockWindowBase` 0x1800c77e0: has a "Prevent Docking" option and a
"new window" action at +0x38 (Node Editor's is "Open New Editor..." with
`tools/images/modeldoc_editor/outliner_icon_duplicatedockwindow.png`; Node Editor also has "Lock Selection";
Worksheet has "Track Selection", "Track with children", "Node Type Filter").

Corrections from the secondary-dock port (re2_docks.md, 2026-12-12; port in web/src/features/modeldoc):
- Find & Replace ctor 0x1800cc2b0 appends the suffix to the **objectName only**; the window title stays
  `Find & Replace` for every instance (the table said otherwise before).
- The dock base actions: +0x30 "Prevent Docking" (checkable, `game:tools/images/modeldoc_editor/outliner_icon_floatingdockwindow.png`)
  and +0x38 "Make New Instance" (`game:tools/images/modeldoc_editor/outliner_icon_duplicatedockwindow.png`); the icons
  are `game:` paths. Node Editor relabels +0x38 "Open New Editor...".
- View > New counters on the window: +0x1d0 outliner, +0x1d8 worksheet (0x18012b660), +0x1dc Find & Replace (window
  metacall 0x180046fe0). Each is pre-incremented and passed as the suffix; 0x18012be50 floats and shows the new dock,
  adds its toggleViewAction and sets WA_DeleteOnClose.
- Session +0xde8, which the docks test (Compiled Preview Outliner disables its tree on Base (64,64,64), Animation Controls
  checks Force Bind Pose and disables every action), is **Source Content View** (re2_pipeline.md §7.3), not "compiling"
  as re2_docks.md first read it.
- Worksheet value types (IBaseToolAttr slot 5, vf 0x28): bool 0x180032100 → 0; int / uint 0x1801261b0 → 1; float
  0x180135ad0 → 3; Vector / DegreeEuler 0x1801953b0 → 4; Vector2D → 5; QAngle 0x180194930 → 7; Color 0x1804732c0 → 9;
  CUtlString and every enum 0x180198480 → 0xb; CUtlVector 0x1801bd9f0 → 0xd; structs 0x1801ce440 → 0xe;
  CPiecewiseCurve 0x180814410 → 0x12. Extra KV3 keys: null 0x13, bool 0, int 1, double 3, else 0xb.
- Worksheet number edits (FUN_1800ecf50 float, FUN_1800ed110 int with floor(x + 0.5)) match the QRegExp
  `\s*([+-*/])\s*=\s*([\-0-9.e]*)`. Qt 5.15.2 `QRegExpCharClass::addRange` swaps a reversed range, so `+-*` is the
  range `*`..`+` and the class is {`*`, `+`, `/`}: `-= n` never matches (Valve's). `/` applies only when |n| > 1.1920929e-07.
- Bone Merge Tool enables (0x1800bbcc0): no document or no compiled preview (session +0xbd8) → list cleared and
  read-only (+0x4c0 = 1), all six buttons disabled; otherwise Remove iff a selection, Clear and Save iff items. Attach
  type names: `MODEL_CONFIG_ATTACHMENT_INVALID`, `_BONE_OR_ATTACHMENT`, `_ROOT_RELATIVE`, `_BONEMERGE` (2), `_COUNT`. Those are the
  compiled model's names; the prefab the tool writes has `bonemerge` (0x180745890, `bone-merge-model.ts`).
- Sound Event Preview filter 0x180107ed0: words split on `\s+` (empty parts skipped); every word must occur
  (QString::contains, Qt::CaseInsensitive) in the text or the UserRole data (r8d = 0x100) of column 1, 0 or 2
  (DAT_18138ed20 = {1, 0, 2}); the list is sorted with V_stricmp_fast (0x180108e40). Animation Controls sequence combos
  sort with V_stricmp_fast too (0x1801329d0); the speed combo starts at index 3 ("1.0", 0x180133d50).

Toolbars (created after the docks):
| wnd field | class | objectName | title |
| --- | --- | --- | --- |
| +0x1e8 | CQModelDocEditorSessionSettingsToolbar (fill 0x180105f00) | `ModelDocEditorSessionSettingsToolbar` | `Settings Toolbar` |
| +0x1f0 | CQModelDocEditorPreviewToolbar (fill 0x1800fd190) | `ModelDocEditorPreviewToolbar` | `Preview Toolbar` |
| +0x1f8 | CQModelDocEditorAnimCaptureToolbar (0x1800b7480) | `ModelDocEditorAnimCaptureToolbar` | `In-Game Animation Capture` |
| +0x200 | CQModelDocEditorStatusBar (0x180a5d0f0 + 0x180109bf0) | – | set with `setStatusBar` |

### 4.2 Default layout (DefaultLayout 0x18012a910, also run by ResetLayout)
```
for each dock: setFloating(false)
for each dock: show()
addToolBar(Top, SettingsToolbar); addToolBar(Top, PreviewToolbar); addToolBar(Top, AnimCaptureToolbar)
addDockWidget(Bottom, Timeline)
addDockWidget(Left,   Outliner)
addDockWidget(Right,  CompiledPreviewOutliner)
splitDockWidget(Outliner, NodeEditor, Horizontal)          // Node Editor to the right of the outliner, left area
tabifyDockWidget(NodeEditor, UndoHistory)
splitDockWidget(Timeline, AnimationControls, Horizontal)   // bottom area: Timeline | Animation Controls
setTabPosition(Bottom, North)
tabifyDockWidget(AnimationControls, AnimationDetails)
tabifyDockWidget(AnimationDetails, MorphExplorer)
tabifyDockWidget(AnimationDetails, BoneMergeTool)
tabifyDockWidget(AnimationDetails, NodeWorksheet)
tabifyDockWidget(AnimationDetails, FindAndReplace)
tabifyDockWidget(AnimationDetails, SoundEventPreviewTool)
tabifyDockWidget(AnimationDetails, ClipPreview)
if (!isMaximized()) resize(1920, 1200)
restoreState(saved state)   // 0x180b9c500, only if a saved state exists
```
Note DefaultLayout shows every dock (including Node Worksheet / Find & Replace hidden in CreateWidgets).
ResetLayout additionally `raise()`s Node Editor and Animation Controls (so they are the visible tabs).
The user's saved `state` in settings.txt decodes to the same set of objectNames (left: ModelDocOutliner |
ModelDocNodeEditor+ModelDocUndoHistory; right: ModelPreviewOutliner; bottom: ModelDocTimeline | tab group of
the 8 bottom docks; toolbars in one top row), which agrees with the code.

### 4.3 Settings Toolbar (0x180105f00) — table of 18 entries {id, name(iconText), command hash, icon off, icon on, text}
Each action is a checkable CQBindableAction (mode 3) in the session context, icon = Off pixmap + On (active) pixmap.
id -1 = separator. In order:
| id | iconText | command | icon / active icon (tools/images/…) | text (tooltip) |
| --- | --- | --- | --- | --- |
| 0 | (Selection) | SetManipulationMode_Selection | modeldoc_editor/manipulation_none(.png / _active.png) | Selection |
| 1 | Translation | SetManipulationMode_Translate | modeldoc_editor/manipulation_translate | Translate |
| 2 | Rotation | SetManipulationMode_Rotate | modeldoc_editor/manipulation_rotate | Rotate |
| 3 | Scale | SetManipulationMode_Scale | modeldoc_editor/manipulation_scale | Scale |
| – | separator | | | |
| 4 | Worldspace | SetManipulationSpace_World | modeldoc_editor/manipulation_space_world | Manipulate in world space |
| 5 | Localspace | SetManipulationSpace_Local | modeldoc_editor/manipulation_space_local | Manipulate in local space |
| – | separator | | | |
| 9 | SelectIntersecting | ToggleLassoSelectIntersecting | common/toggle_select_intersecting(.png / _activated.png) | Enable lasso select partial intersection |
| 10 | SelectSubobjects | ToggleSelectSubobjects | common/toggle_select_subobjects(.png / _activated.png) | Select SubObject |
| – | separator | | | |
| 6 | AbsFrames | ToggleAbsoluteFrameNumbers | modeldoc_editor/frame_numbers_relative.png / frame_numbers_absolute.png | set by 0x180106770: "Showing Absolute Frame Numbers" / "Showing Relative Frame Numbers" |
| 7 | AnimEvents | TogglePreviewAnimEvents | modeldoc_editor/preview_anim_events | Animation Event Preview |
| 8 | LimitPlayback | ToggleLimitPlayback | modeldoc_editor/limit_playback | Limit Anim Playback to Timeline Viewport |
| – | separator | | | |
| 11 | ShowModifierWarnings | ToggleShowModifierWarnings | modeldoc_editor/show_modifier_warnings | Show/Hide Model Modifier Warnings |
| – | separator | | | |
| 12 | ForceUpdatesDuringManipulation | ToggleForceUpdatesDuringManipulation | modeldoc_editor/force_updates_during_manipulation | Force updates during gizmo manipulation [WARNING: SLOW] |
(ids from the disassembly 0x180105ff5..0x1801064e8; the id indexes the action array at toolbar+0x70.) State listeners: ModelDocEvent_ManipulationModeChanged_t,
ManipulationSpaceChanged_t, LimitPlaybackChanged_t (0x180106ca0 …).

### 4.4 Preview Toolbar (0x1800fd190)
In order: model-config/preview-state widget 0x180b8bbe0(flags 7) (base lib: "Preview State" button
`game:tools/images/common/model_config_icon.png` -> OnShowConfigSettings, "MatGrp:" combo, "Re-Roll Random Config
Choices" `game:tools/images/common/model_config_reroll.png`; Render State / Dynamic Configs popups); label "LOD:"
(tooltip "Preview LOD"); LOD combo (items "Auto LOD", "LOD %d"; `currentIndexChanged(int)` -> `OnSelectLOD(int)`);
then only if game feature 4 (econ items, 0x1805e2ae0(4)): spacer label + push button "Econ Preview"
(`game:tools/images/modeldoc_editor/econitem_preview.png`, `OnShowEconItemPreview()`, menu: "No Set",
"Enable Item Cloth", "Include Item Particles", bundle list `SetBundlePreview(int)`).

### 4.5 In-Game Animation Capture toolbar (0x1800b7480 ctor, 0x1800b7b80 fill)
Order: "Load Animation Capture" (`game:tools/images/common/open.png`, OnLoadAnimation); "Save Animation Capture"
(`common/save.png`, OnSaveAnimation, initially disabled); label; "Capture Animation in Game"
(`common/control_record.png`, checkable, `toggled` -> OnRecord(bool)); status label (green/red circle
`game:tools/images/animgraph_editor/greencircle.png` / `redcircle.png`, "(%d/%d)", "%.1fM"/"%.2fG"); captured-anim combo
(OnCapturedAnimChanged(int)); "Insert Tweens" (`game:tools/images/snooper/substep_sampling.png`); "Recompute Cloth
Simluation" (sic, `common/control_simulate.png`); "Follow Game Camera" (checkable,
`game:tools/images/modeldoc_editor/view_controls_camera.png`); expand button (`common/collapse_left_med.png`,
flat); label; "Play Animation Capture in World Space" (checkable, OnPlaybackOptionsChanged); "Trim Animation Capture
Left" (`snooper/cut_left.png`, disabled); "Trim Animation Capture Right" (`snooper/cut_right.png`, disabled).
Visibility of the tween/cloth/follow actions follows the expand state.

### 4.6 Game controls (in the viewport, 0x1800d7b70 / fill 0x1800d7db0)
"Preview Map:" choice (from presets `game_preview_maps`), "Entity:" choice (`game_preview_entities`, filtered by
FGD `model` key), "Launch Game Preview" (`tools/images/common/control_play.png`, PlayGame), map dropdown
(`dropdown_menu_gray.png`, 16 px, ShowMapMenu), "Stop Game Preview" (`control_stop.png`, StopLoading while loading
with `game:tools/images/common/busy.gif`, StopGame), separator, "Quicksave Game State"
(`tools/images/modeldoc_editor/game_quicksave.png`), "Quickload Game State" (`game_quickload.png`), separator,
game preview tool buttons (checkable, `SetGamePreviewTool(int)`: Grab/Shoot/Spawn tools) with dropdowns.

### 4.7 View controls (viewport side strip, CQModelDocEditorViewControls 0x180110040)
Buttons (id, title, icon base `tools/images/modeldoc_editor/<base>.png` with `_enabled`, `_hover`, `_enabled_hover`;
optional visibility toggle command + tooltip, using `view_controls_vis_toggle*.png`), in order:
1 "View Settings" view_controls_camera; 2 "Lighting Mode" view_controls_lighting; 3 "Visualization Mode"
view_controls_vismode; 4 "Hud Settings" view_controls_hud; 6 "Mesh Display" view_controls_mesh; 7 "Component Display"
view_controls_components; 0xb "Source Content View" view_controls_source (toggle ToggleDocumentPreview);
9 "Cloth Settings" view_controls_cloth (ToggleClothDisplay, "Toggle Cloth Display"); 5 "Ground Settings"
view_controls_grid (ToggleGroundAndAxis, "Toggle Ground"); 8 "Skeleton Settings" view_controls_skeleton
(ToggleSkeletonDisplay, "Toggle Skeleton"); 0xc "UV Map View" view_controls_uvmap (ToggleUVMapView,
"Toggle UV Map View"); 10 "Stream Visualizer" view_controls_streams (ToggleStreamVisualization,
"Toggle Stream Visualization"). Each opens a flyout panel (0x180111ec0 view/camera, 0x1801149a0 lighting,
0x1801152d0 vis mode, 0x180118830 HUD, 0x180118ee0 mesh, 0x180119d90 components + "Behavior", 0x180116990 ground,
0x18011bc90 skeleton, 0x18011d8a0 cloth, 0x18011f840 streams, 0x180121db0 UV map). These panels are where the
EditorSettings (§7) are edited.

### 4.8 Camera menu (CQModelDocEditorCameraMenu 0x1800fe2d0, used by Preview Windows 0x1800ff5b0)
QMenu "Camera": exclusive checkable view-mode actions (QActionGroup), separator, "Attachment Camera ▸" with one
checkable action per attachment.

---------------------------------------------------------------------------------------------------------------

## 5. Commands

### 5.1 ModelDocEditorApp (descriptor 0x1801ff170, modeldoc_editor_app.cpp line 0x49); slot 0x180 unless noted
| command | default key | handler | what |
| --- | --- | --- | --- |
| FileNew | Ctrl+N | 0x180b9f680 | wait cursor; app vf 0x88 = 0x180201bb0: start dialog without recents; result 3 -> create new doc (0x180b9f550) |
| FileOpen | Ctrl+O | 0x180b9f6d0 | `QFileDialog::getOpenFileName(parent, "Open", LastLoadDirectory, filter)` (or getOpenFileNames when app+0x1a2); remember dir; if not already open (0x180ba2a70) -> OpenFile(path) (vf 0x90) |
| FileSave | Ctrl+S | 0x180b9fc90 | focus the active window; CanSave (vf 0xf8); if the path is not writable/needs a new location ("Save session" / "A new location must be selected in order to save the file.") or P4 checkout fails -> SaveAs path 0x180ba13c0; else wait cursor, session vf 0x90 Save(path), session vf 0x60 SetModified(false) |
| FileSaveAs | Ctrl+Shift+S | 0x180b9fe30 | Save As dialog ("Save Session"/"Save File", LastSaveDirectory, save filter; refuses a path that is open in another session: "There is already another open editor session with this pathname." / "Unable to save"; warns when outside the game content dir) |
| FileClose | – | 0x180b9f630 | close the active session (QueryClose, §5.4) |
| FileReload | – | 0x180b9fc80 | reload active document from disk |
| ClearRecentFiles | – | 0x180b9f620 | clear recent list |
| VersionControlAdd / CheckIn / CheckOut / CheckInAll / Status | – | 0x180b9fe80 / 0x180b9fe90 / 0x180b9ff10 / 0x180b9fed0 / 0x180b9ff20 | P4 ops (dialogs CQBaseEditorSessionCheckin / Status) |
| ActivateNextEditorSession / ActivatePreviousEditorSession | – | 0x180b9e2a0 / 0x180b9e2e0 | cycle active session |
| NextSession | Ctrl+Tab | 0x180b9e780(true), slot 0x40 (press) | opens the CQSessionCycleWidget popup (context `SessionCycleWidget`: KeepActive Ctrl, NextSession Ctrl+Tab, PreviousSession Ctrl+Shift+Tab) |
| PreviousSession | – (Ctrl+Shift+Tab in SessionCycleWidget) | 0x180b9e780(false), slot 0x40 | same, backwards |
| NewEditorWindow | Ctrl+Shift+N | 0x180201da0 | start dialog (no recents); result 3 -> new document (= new window) |
| ImportFromVMDL | – | 0x180202230(false) | "Open" dialog `Old VMDL Files ( *.vmdl );;All Files (*)` then legacy import 0x1802025b0 |
| ImportFromVMDLWithBoneFlags | – | 0x180202230(true) | same with bone flags |
| ImportFromFBX | – | 0x1802023f0 | "Open" `FBX Files ( *.fbx );;All Files (*)` |
| ImportCollision | – | 0x180202f70 | "Open" `Collision Files ( *.collision );;All Files (*)` |
| ImportConstraints | – | 0x1802031f0 | "Open" `Constraint Files ( *.constraint );;All Files (*)` |
| SaveAndForceCompile | F9 | 0x180203470 | active session: Save (0x180ba2010) then Compile (0x1802268a0) |
| SaveAndCompileIfNeeded | Ctrl+Alt+S | 0x1802034b0 | if the session has a compile asset (session[0x17f]): refresh its fingerprint (asset system vf 0x130) and ask status (vf 0x98); status != 0 -> Save + Compile. Else if modified -> Save + Compile; if not modified -> Save only |
| ExportAs | – | 0x180203590 | export dialog (base 0x180ba98b0: "Export Model", `Model Files ( *.fbx *.obj )`, FBX/OBJ, Export Type, Use Current Pose, Export Materials, Embed Textures, LOD, units, scale, bone-flag filters; persisted in EditorSettings/Export) |
| OpenSelectedPrefabs | – | 0x180203da0 | open the selected prefab references' files |

### 5.2 ModelDocEditorSession (descriptor 0x180220490, modeldoc_editor_session.cpp line 0x6b); slot 0x180 unless noted
Bound args are the std::function bound values read from the descriptor init (e.g. `SetManipulationMode(n)`).
| command | default key | handler | what (from the handler's calls / strings) |
| --- | --- | --- | --- |
| Undo | Ctrl+Z, Alt+Backspace | 0x18022fb60 | document undo |
| Redo | Ctrl+Y, Ctrl+Shift+Z, Shift+Alt+Backspace | 0x18022fb80 | document redo |
| SetManipulationMode_Selection / _Translate / _Rotate / _Scale | Q / T / R / E | 0x180232680(0/1/2/3) | set ToolManipulationMode_t, fires ManipulationModeChanged |
| SetManipulationSpace_World / _Local | – | 0x180232830(0/1) | set ToolManipulationSpace_t |
| ToggleManipulationSpace | Tab | 0x1802327b0 | world <-> local |
| ShrinkGizmo / EnlargeGizmo | Ctrl+NumSub / Ctrl+NumAdd | 0x180232710 / 0x180232760 | gizmo scale down / up (0x1804b36e0 / 0x1804b1e00) |
| CutSelectedNodes | Ctrl+X | 0x180230040 | if not read-only: Copy then delete selected |
| CopySelectedNodes | Ctrl+C | 0x180230090 | KV3 of the selection to the clipboard; status "Cannot copy - no selected nodes" |
| PasteNodes | Ctrl+V | 0x1802306b0 | if not read-only: parse clipboard text, paste nodes |
| DeleteSelectedNodes | Del | 0x180230f50 | delete selection (undoable) |
| DuplicateSelectedNodes | Ctrl+D | 0x180230260 | duplicate; status "Cannot Duplicate - no nodes selected" |
| FindAndReplaceStringAttrVals | Ctrl+F | 0x180230620 | show + raise + activate + focus the Find & Replace dock |
| SanityCheckCompileState | – | 0x180237ba0 | compares compile state; no asset -> warning "No Asset" / "Cannot sanity-check: no asset" |
| ListFileReferences | – | 0x180237e40 | read-only Courier QPlainTextEdit window listing the document's file references |
| CreateOneOfEveryNode | – | 0x180238260 | debug: adds one node of every type ("Test_%s"), confirmation "Create One of Every Node" |
| CreateNmClips | – | 0x180238d70 | convert animations to NmClips ("Failed to get Model Doc from Session", "Model Doc is read only!", "Model Doc has no animations to convert") |
| CreateNewAnimGraph2 | – | 0x180238ed0 | feature-gated ("Feature disabled"); creates a default AnimGraph2 |
| AddPrefabReference | – | 0x180231400 | asset picker, adds a prefab reference node (undo "Add Prefab Reference") |
| CreatePrefabFromSelection | – | 0x1802315d0 | saves the selection as a prefab ("Saved selection as prefab model '%s'") |
| CollapseSelectedPrefabs | – | 0x180231d50 | flattens selected prefabs (undo "Flatten Prefab") |
| Playback_Play / _Pause / _Toggle | – / – / Space | 0x180237460 / 0x1802374f0 / 0x180237570 | preview playback state |
| Playback_StepBack / _StepForward | Shift+Left / Shift+Right | 0x180237620 / 0x180237740 (slots 0x100 and 0x180) | step one frame (repeat while held) |
| Playback_JumpToStart / _JumpToEnd | Ctrl+Shift+Left, Home / Ctrl+Shift+Right, End | 0x180237880 / 0x180237890 | first / last frame |
| Playback_Restart | – | 0x180237940 | restart cycle and play |
| Playback_Faster / Playback_Slower | – | `_guard_check_icall` (empty) | declared, do nothing in this build |
| TogglePhysics / TogglePhysicsSelected | Shift+P / Ctrl+Shift+P | 0x1802379d0(1 / 2) | PhysicsSimulationMode_t toggle (all / selected) |
| ToggleCloth | Shift+C | 0x180237a50 | cloth sim on/off |
| ToggleForceBindPose | – | 0x180237a80 | |
| ToggleLoopAnimation | – | 0x180237af0 | |
| ToggleDeltaAnimOverBindPose | – | 0x180237b80 | EditorSettings Behavior.deltaAnimPreviewOverBindPose |
| ShowErrors | – | 0x180238840 | toggle the error list popup (show/raise/activate) |
| ToggleRenderNormals / Tangents / BentNormals | – | 0x1802399e0(1 / 2 / 4) | render-flag bits |
| UnlockEventFromPreviewCycle | N | – | modifier 0 (polled by the timeline) |
| ShowAnimGraphEditor | – | 0x1802398a0 | feature-gated; open the anim graph in its editor |
| CreateNewAnimGraph | – | 0x180238890 | feature-gated; "untitled" `.vanmgrph` in `/animgraphs/` |
| ShowAnimGraph2Editor | – | 0x180239950 | feature-gated |
| ShowAddNodeDialog | Ctrl+Shift+A | 0x180239890 | add-node dialog |
| ToggleLassoSelectIntersecting | – | 0x180239a80 | setting + save tool settings |
| ToggleSelectSubobjects | – | 0x180239b30 | |
| ToggleAbsoluteFrameNumbers | – | 0x180239bb0 | setting |
| TogglePreviewAnimEvents | – | 0x180239c60 | setting |
| ToggleLimitPlayback | – | 0x180239c80 | setting |
| ToggleGroundAndAxis | F8 | 0x180239da0 | setting drawGroundAndAxis |
| ToggleStreamVisualization | – | 0x180239e70 | session +0xeb5 (settings +0x155); no saved key: the save 0x180247e30 and the copy (0x180247ca0..d6f) read +0x150..+0x153 only, so it starts off (ctor 0x1802440b0) |
| ToggleClothDisplay | – | 0x18023afe0 | setting showCloth |
| ToggleSkeletonDisplay | F6 | 0x18023b090 | setting showSkeleton |
| ToggleDocumentPreview | F7 | 0x180239f80 | Source Content View on/off |
| ToggleUVMapView | – | 0x180239fb0 | UV map view on/off |
| ViewMode_Perspective / Top / Bottom / Front / Back / Right / Left | F5 / F2 / Shift+F2 / F3 / Shift+F3 / F4 / Shift+F4 | 0x180239fa0(1 / 2 / 3 / 4 / 5 / 6 / 7) | ModelDocViewMode_t |
| DefaultLightingMode | L+Home | 0x18023b0b0 | light rig "Default" (wait cursor) |
| NextLightingMode / PrevLightingMode | L+Up / L+Down | 0x18023b240(true / false) | cycle light rigs |
| DisableToolsVisMode | M+Home | 0x18023b3d0 | status "Visualization mode '%s' selected" |
| NextToolsVisMode / PrevtoolsVisMode (sic) | M+Up / M+Down | 0x18023b510(true / false) | cycle tools vis modes; same status text |
| ToggleShowModifierWarnings | – | 0x18023b670 | setting |
| ToggleForceUpdatesDuringManipulation | – | 0x18023b6d0 | |
| SetCameraDistanceBasedOnLODSwitchThreshold | – | 0x18022dca0 | |
| SetLODSwitchThresholdFromCameraDistance | – | 0x18022df20 | |
| SetEditorCameraFromViewport / SetViewportFromEditorCamera | – | 0x18022e3e0 / 0x18022e4d0 | |
| SetEditorCameraPreset_n1n1 / _p1n1 / _p1p1 / _n1p1 | – | 0x18022e500 / 0x18022e5b0 / 0x18022e660 / 0x18022e710 (slot via setter 0x18023c330 phase 5) | editor camera presets |
Rows with "–" have no default key in modeldoc_editor_key_bindings.txt (declared in the dll only).

### 5.3 Other contexts in this dll (names only; owners are other RE areas)
`ModelDocSceneWidget` (ShowContextMenu RMouse, PropertyManipulation MMouse (+_Fast Shift/_Slow Ctrl modifiers),
RotateModel Ctrl+RMouse / L+RMouse, ResetModelRotation Ctrl+RMouseDoubleClick, FocusCameraOnCursor F),
`ModelDocPreviewToolSceneWidget` (ShowContextMenu, ViewMode_* F2..F5 / Shift+F2..F4), `ModelDocEditorTimeline`
(ScrubOneFrameLeft/Right, ScrubHome/End), `ModelDocOutliner` (RenameSelectedNode F2, DebugRefreshOutliner Shift+F5),
`ModelDocBoneMergeTool` (Undo/Redo/Delete), `ModelDocEditorDebugger` (§3), `Tool_Selection`, `Tool_Picker`,
`Tool_VertexAttachment`, `GamePreviewTool_Grab/Shoot/Spawn`, `MultiTimeline`, `MultiTimelineHeader`,
`MutliTimelineGroupHeader` (sic), `GlobalHotkeys`, `SessionCycleWidget`. Full list with hashes: the RE session's scratchpad
`md_bindings.json` (bindings.py run with `--hash/--hashstr 0x18005ab00`; its handler column is incomplete because the
std::function swap helper differs from Hammer's — the handlers above were read from the decompile instead).

### 5.4 Save / compile / close flow
- Save (0x180ba2010 / FileSave 0x180b9fc90): CanSave (app vf 0xf8) -> path check 0x180bb9580 ("Save session",
  "A new location must be selected in order to save the file.") -> if the session is under P4 and not writable
  (session vf 0x88) check out (0x180b82de0) -> session vf 0x90 Save(path, path, 0, 0) with wait cursor -> vf 0x60
  SetModified(false). Failing path/checkout -> Save As flow 0x180ba13c0.
- Compile (0x1802268a0(session)): wait cursor; needs compile asset (session[0x17f]) and document (session[0x23]).
  If 0x1805e13b0 (a pre-compile check is enabled): validate 0x180225f60; on failure with an error message stop.
  Reset the compile progress listener (session[0x1ab]) and the error list (session[0x202], flag session[0x205]=1);
  KeyValues `compiler_hints` { `_ModelDocCompileProgressListener` ptr, `_ModelDocEditorDocument` ptr,
  `SuppressVNotifyMessages` 1 }; asset vf 0x88(2, hints, 0, &errors, 1). Failure -> error "Compile Failed" added,
  status message level 4 "Compile failed" (beep); success -> level 5 "Compile succeeded", clears session+0xd51.
  Then fires ModelDocEvent_DocumentCompiled_t (0x18023cad0) when no batch is pending.
- Close (session QueryClose override 0x180227510, session vtable 0x1813f0308): base QueryClose (save-changes prompt:
  "Save changes?" / `<br>The file:<pre>"%1"</pre>has unsaved changes. Save them?`) — if that returns 0 stop. Then if
  the compile asset status says not compiled: QMessageBox "Compile?" with
  `<br>The file:<pre>"%1"</pre>\n hasn't been compiled. Compile now?`, buttons Compile (default, 0x4000) /
  Leave Uncompiled (0x10000) / Cancel (0x400000). Compile -> Compile(); Cancel -> abort close. Finally, if
  asset system vf 400 -> 0x180226d40.

---------------------------------------------------------------------------------------------------------------

## 6. Status bar

`CQModelDocEditorStatusBar` = `CQStatusBar` (base ctor 0x180a5d0f0) + ModelDoc init 0x180109bf0:
- Base: a message widget (0x180a91fe0, arg 50) added as a **permanent widget with stretch 1**, plus a QTimer.
  `ShowMessage(level, fmt, …)` 0x180a5d290 formats the text, shows it with its level, (re)starts the timer for
  **10000 ms** (`OnStatusTimeout()` clears), and `QApplication::beep()` when level == 4 (error).
- ModelDoc adds two permanent labels (after the message widget):
  - label +0x90: fixed 200 x 32 (min/max height 0x20, min/max width 200), PlainText; always set to "" in this build.
  - label +0x98: min width 200; shows the **selection bounds** text from 0x180109f30:
    `" %dw %dl %dh @(%.0f %.0f %.0f)"` = |max-min| rounded (+0.5) for x/y/z and the bounds centre, when the bounds
    are valid (min <= max on all axes), else "". Both cleared when there is no session doc.
- Listeners: session `CommonToolEvent_SessionStatusMessage_t` -> ShowMessage(msg.level, "%s", msg.text)
  (0x180109f10); selection / node-changed events -> refresh bounds (0x180109f00 -> 0x180109f30).

---------------------------------------------------------------------------------------------------------------

## 7. Options

### 7.1 There is no application Options dialog
`CQModelDocEditorOptionsDialog` (ctor 0x1800ee0f0, vtables 0x18138a140/0x18138a100) is a **generic per-command
options dialog**, not editor preferences: QDialog, QVBoxLayout with a QMenuBar, a property-editor widget
(0x180b86fa0) and a `QDialogButtonBox(Ok | Cancel)`, min width 350. Used only by
"Create Attachment From Vertex Options" (0x1802a1770; "Options for creating an attachment from a mesh vertex.") and
"Duplicate And Mirror Attachment Options" (0x1802b4670; "Options for duplicating and mirroring attachments.").
Searched: xrefs to both vtables (only these two users + its own ctor/dtor).

### 7.2 Editor settings (`EditorSettings` in `_toolsettings/modeldoc_editor/settings.txt`)
Stored per app at app+0x1f8, copied to each session at session+0xd60. Save: app vf 0x158 = 0x180201ce0
("AppSaveToolSettings": active session's settings -> app -> KV `EditorSettings`, writer 0x180247e30); restore: app vf
0x150 = 0x180201c20 ("AppRestoreToolSettings": KV -> app (reader 0x1802498d0) -> every session 0x180245d00).
Defaults = settings ctor 0x1802440b0 (also used as the "default instance" DAT_181d1c9b0 for write-if-changed).
Edited through the view-control flyouts (§4.7), the settings toolbar (§4.3) and the session toggle commands.

| group / key | offset | default |
| --- | --- | --- |
| GroundPlane.drawGroundAndAxis | +0x08 | true |
| GroundPlane.groundPlaneEnabled | +0x09 | true |
| GroundPlane.groundPlaneWireframe | +0x0a | false |
| GroundPlane.treadmillEnabled | +0x0b | true |
| GroundPlane.initialOffsetEnabled | +0x0c | true |
| GroundPlane.axisOriginEnabled | +0x0d | true |
| GroundPlane.groundSize | +0x10 | 200.0 |
| GroundPlane.groundGridScale | +0x14 | 10.0 |
| GroundPlane.groundHeight | +0x18 | 0.0 |
| GroundPlane.axisOriginSize | +0x1c | 10.0 |
| Selection.lassoSelectIntersecting | +0x24 | true (written only when different from the default instance) |
| Animation.showAbsoluteFrameNumbers | +0x25 | false |
| Animation.showAnimationHUD | +0x26 | false |
| Animation.previewAnimationEvents | +0x27 | true |
| Animation.limitPlayback | +0x28 | true |
| Rendering.renderWireframe | +0x30 | false |
| Rendering.drawShadows | +0x31 | true |
| Rendering.drawSkybox | +0x32 | true |
| Rendering.smoothToolCamera / spaceWalkCamera | +0x33 / +0x34 | false / false |
| Rendering.showFPS / showRenderingInfo / showPhysicsInfo | +0x38..0x3a | false |
| Rendering.showNormals / showTangents / showBentNormals | +0x3b / +0x3c / +0x3d | false |
| Rendering.normalSize | +0x40 | 1.0 |
| Rendering.wireframeBackfaces | +0x44 | false |
| Rendering.wireframeColor | +0x48 | 0xff00ff00 (green, saved as [0,255,0]) |
| Rendering.lightRig / toolsVisMode | strings | "" (the user file shows toolsVisMode "None") |
| Rendering.tonemappingMode / tonemappingScale | +0x60 / +0x64 | 0 / 0.0 |
| Rendering.cameraFOV | +0x68 | 60 |
| Rendering.showModelConfig | +0x90 | true |
| Rendering.showAllAttachments … showAllPhysicsShapes | +0x91..0x97 | false |
| Rendering.physicsHighlightSilhouette / physicsHideSourceMesh | +0x98 / +0x99 | false |
| Skeleton.showSkeleton | +0xf0 | false |
| Skeleton.showBoneLines | +0xf1 | true |
| Skeleton.showBoneNames, showClothBones, showBonePositionsLabels, showBoneOrientationLabels, boneLabelsParentSpace, showBoneEnds, showAxisOnAllBones | +0xf2..0xf8 | false |
| Skeleton.boneAxisSize / boneEndSize / boneLineThickness | +0xfc / +0x100 / +0x104 | 1.0 / 0.3 / 1.0 |
| UVMap.channelName / materialFilter | strings | "" |
| UVMap.drawGrid / drawTileGuides / drawTextureBackdrop | +0x198..0x19a | true |
| UVMap.textureTiling / textureOnUVs | +0x19b / +0x19c | false |
| UVMap.shadeReversedFaces | +0x19d | true |
| UVMap.gridSubdivisions / wireframeOpacity / snapshotImageSize | +0x1a0 / +0x1a4 / +0x1a8 | 16 / 255 / 1024 |
| UVMap.interiorLineColor / borderLineColor / reversedFaceColor | +0x1ac / +0x1b0 / +0x1b4 | 0xffdcdcdc / 0xff00ff00 / 0xff00dcdc |
| Cloth.physicsSelfCollision, showCloth, showSimulatedCloth | +0x9a..0x9c | false |
| Cloth.simulatedClothColorRenderChannel | +0xa0 | 0 |
| Cloth.showParticleCollisionSpheres | +0xa4 | true |
| Cloth.showParticleStrayRadii, showGoalCloth, showTrajectoryTrails, showClothBendConstraints, showClothWireframe | +0xa5..0xa9 | false |
| Cloth.clothXRay / clothPressureForceScale / clothGoalTween | +0xac / +0xb0 / +0xb4 | 0.0 |
| Cloth.showClothNormals … clothHideRenderTriangles | +0xb8..0xbc | false |
| Cloth.clothColor / clothCollider0Color / clothCollider1Color | +0xc0 / +0xc4 / +0xc8 | 0xffdcdcc8 / 0xff508ce6 / 0xff2864aa |
| Cloth.clothIgnoreTreadmill, clothGroundCollision, clothSDFGradientLines, clothWobblePreview, clothPreviewRealtimeUpdate, restoreClothSimStateOnReload | +0xcc..0xd2 | false |
| Behavior.autoRecompileOnExternalChange | +0x150 | false |
| Behavior.autoPropertyEditorLabelColumnSize | +0x151 | false |
| Behavior.showModelModifierWarnings | +0x152 | true |
| Behavior.deltaAnimPreviewOverBindPose | +0x153 | true |
| `exportOptions` table = one struct at +0x108 (writer 0x180bba900, reader 0x180bb9e30) [D 2026-12-23] | | |
| exportOptions.exportType | +0x108 | 0 "mesh_and_skeleton" (saved as text, 1 = "skeleton_only", table 0x1816f4280) |
| exportOptions.exportInverseModelDocScale | +0x10c | false |
| exportOptions.exportExcludeBones / exportExcludeBonesExact | +0x110 / +0x114 | 0 / 0 (ints) |
| exportOptions.exportUseCurrentPose / exportMaterials / exportEmbedTextures | +0x118 / +0x119 / +0x11a | true |
| exportOptions.exportUnit / exportCustomScale | +0x11c / +0x120 | 0 / 1.0 |
| exportOptions.exportBinary / exportLOD | +0x124 / +0x128 | true / 0 |
| exportOptions.exportNameFilter / exportLastDir | +0x130 / +0x138 | "" |
| exportOptions.exportSettings | – | read only: an older sub-table (export_type, inverse_modeldoc_scale, export_exclude_bones, export_exclude_bones_exact) into +0x108..+0x114 |
| exportAnimSettings (its own KV) | +0x140 | empty |
| Outliner.singletonOrder / expandedTypes, CompiledOutliner | lists | outliner defaults from 0x180244660 (RootNode, ModelContentDataList, ModelModifierList, …) |
Key -> offset map from the writer 0x180247e30; defaults from the ctor 0x1802440b0.

---------------------------------------------------------------------------------------------------------------

## 8. Open items / gaps
- Recent-files count, autosave dialogs (CQBaseEditorSessionCheckin/Status) and the Version Control submenu internals
  are base toolutils2 code, not read here.
- Wnd slots ShowErrorList / ShowCompileDebugger / ShowRenameDialog bodies not read (CreateAttachmentFromVertex*: FUN_1802a1770,
  MODELDOC_PREVIEW_TOOLS.md §6.1 / §6.7)
  (located through the moc string table only).
