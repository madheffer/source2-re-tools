# Entity Object Properties UI: Properties page, Outputs / Inputs tabs, Markup

Build: hammer.dll 20261124 and propertyeditor.dll 20261124 (see `docs/REVERSING.md`). Every address is in
its own DLL's build. Addresses written `PE:0x...` are propertyeditor.dll, and `HS:0x...` are helpsystem.dll (the 20261124
install copy, read in place; it is not in `tools/re/binaries`). All others are hammer.dll. The
hammer.dll names are in `tools/re/names/manual_entities.json`; propertyeditor.dll addresses are kept here only.
Method: PE-only disassembly (capstone through `tools/re/hdis.py`, `strwho.py`, `ripref.py`, the inventories
`tools/re/out/inv_hammer.json` / `inv_propertyeditor.json`, `docs/data/bindings.json`, `keybindings.json`).
Ghidra was not used.

This document extends `docs/re/ENTITIES.md` §4 (I/O records, row icons, `Cmd_MakeRelay`) and §5.5 (what
each property widget writes). It does not repeat them.

Evidence legend: **D** = read in the disassembly or the data bytes; **S** = string / xref only; **I** =
inferred from call shape or usage, not read through.

---

## 1. Which widget is which

| what the user sees | class | built by | notes |
|---|---|---|---|
| Docked pane with a **"Properties"** selector at top right | `CQHammerPaneContainer` in pane mode 3 (`PANE_MODE_OBJECT_PROPERTY`), content `CQHammerObjectPropertyPane` | pane builder `0x1801ecfc6` | D. The selector is the pane container's **"Pane Type"** button (`docs/re/UI.md`, *Viewport panes*). It shows the row's short label. The pane-type row is `{hash 0xc5d75c4e, "Object Properties", "Properties", mode 3}` in the table at `0x18227fa20` [D]. Choosing another entry turns the pane into Top/Front/Side/3D/Game/Asset Browser/Entity I/O. The selector does **not** switch Properties / Outputs / Inputs. |
| Docked dock widget "Object Properties" | `CQHammerObjectPropertyDockWidget`, objectName `HammerObjectPropertyDockWidget` | `0x1801d7f70` | D. It holds one `CQHammerObjectPropertyWidget` ("Object Propery Dock Widget" [sic]). No tabs. |
| Both docked forms | `CQHammerObjectPropertyWidget` | `0x1801da470` | D. This is the Properties page only (§2). The pane inserts a 20 px `addSpacing` above it [D]. |
| Floating "Object Properties: …" window | `CQHammerObjectPropertyPopup` (a `QFrame`, objectName `HammerObjectPropertyDockWidget`) | `0x1801d8690` | D. It holds a `QTabWidget`, `resize(800, 600)`. It is created hidden at app start and kept in the app UI at `+0x5f0` (`docs/re/UI.md`, start-up step 4). |

**Popup tabs** (`0x1801d8690`, D), in `addTab` order:

| # | caption (tr) | widget |
|---|---|---|
| 0 | `Properties` | `CQHammerObjectPropertyWidget` (name "Object Property Popup") |
| 1 | `Outputs` | `CQHammerEntityOutputWidget` (`0x18020a960`) |
| 2 | `Inputs` | `CQHammerEntityInputWidget` (`0x1802032e0`) |
| – | `Tile Set Properties` / `Tile Set Materials` | `CQTileSetPropertyWidget` / `CQTileSetMaterialsWidget`. Both are built here. `UpdateTabs` (`0x1801d91a0`, D) appends them with `addTab` (after Markup) only when **exactly one** node is selected and it `IsKindOf(CMapTileSet)` (key `0x1821e14a8`); otherwise `removeTab` takes them out. CQTileSetPropertyWidget (`0x180262a30`) edits the tile set's own properties; CQTileSetMaterialsWidget (`0x18025c430`) lists its materials [D build, I contents]. |
| last | `Markup` | `CQMapDocObjectMarkupWidget` (§6) |

- **Signals.** Outputs and Inputs both emit `RequestPageChangeToOutput/Input(const CEntityConnectionList&)`. Both
  are connected to the popup's `ActivateAndSelectConnections(...)`. `currentChanged(int)` goes to
  `OnCurrentTabChanged(int)` [D].
- **Window title** [D strings, I selection]:
  - `Object Properties: %1` (`0x1801d939b`), where %1 is the selected node's description, e.g. `Entity:
    info_player_start`; `<NULL>` when there is none;
  - `Object Properties: Multiple Objects` for two or more nodes (`0x1801d9353`);
  - plain `Object Properties` otherwise.
- **Keys** (`keybindings.json`): context `HammerObjectPropertyPopup`, command `HidePropertyWindow` on
  `Alt+Enter`, `Alt+NumEnter`, `Esc`. `ToolSelection.ShowObjectProperties` is `Alt+Enter` (`0x1800ce7a0`: set
  the tab, `show`, `raise`) [D].
- **The Outputs / Inputs buttons** on the Properties page are the app commands `ShowOutputsPopup` /
  `ShowInputsPopup` (`0x180127700` / `0x180127750`). Each one does
  `popup->tabs->setCurrentWidget(Outputs or Inputs); popup->show(); popup->raise()` [D]. They open the
  floating window at that tab, also from the docked pane.

## 2. Properties page (`CQHammerObjectPropertyWidget`, `0x1801da470`, D)

Layout: a QVBoxLayout of three rows, then the property editor.

1. **Class row** (QHBoxLayout):
   - `QLabel("Class:")` with stylesheet `* { font: 14px; }`;
   - `CQEntityClassComboBox` (0x90 bytes, a `CQSmartComboBox` subclass, class-type mask `+0x70 = 0x1f`), same
     stylesheet, stretch 1. `currentIndexChanged(int)` goes to `SetClassFromCombo()`.
2. **Button row** (QHBoxLayout). Every button is a `QToolButton` with
   `setToolButtonStyle(Qt::ToolButtonTextBesideIcon)` and `setDefaultAction` of a bound command action
   (`0x18130af80`, which takes the command hash). That is why narrow panes elide the text to "Ad…ey":

   | caption | icon | command (context) | hash |
   |---|---|---|---|
   | Add Key | `game:tools/images/hammer/new_key.png` | `AddNewKey` (HammerEditorSession) | 0xefc3653e |
   | Copy Keys | `game:tools/images/common/copy.png` | `Copy` (HammerEditorSession), the normal selection copy | 0x3d61888d |
   | Paste Keys | `game:tools/images/common/paste.png` | `PasteKeys` (HammerEditorSession) | 0x81583c76 |
   | *(stretch)* | | | |
   | Outputs | (action icon) | `ShowOutputsPopup` (HammerApp) | 0x9c277300 |
   | Inputs | (action icon) | `ShowInputsPopup` (HammerApp) | 0xf905aed3 |

   The hashes are `MurmurHash2(lower(name), 0x31415926)`, checked against `bindings.json` [D].
3. **Context row**. Tool buttons with size policy 7 (Expanding), visible only when they apply [D build, I
   visibility rule]:
   - `Tie Selected Meshes to Entity` / `Tie Static Objects to Entity` (TieToEntity);
   - `Randomize Choices` (RandomizeChoices, `randomize_choices.png`, text beside icon);
   - `Untie From entity` (MoveToWorld);
   - `Update To Current Version` (UpdateToCurrentVersion, `version_update.png`).
4. **Property editor**: a `CHammerObjectPropertyDomain` (`0x181e0e710`, which derives from
   CHammerSessionPropertyDomain / CToolAttrPropertyDomain) and a `CQPropertyEditor` from the propertyeditor
   factory (`0x182737c38` vf 0x58, flags 4), added with stretch 1, then a stretch [D]. §3 covers the editor.

**Header rows by selection** (update slot 20261124 0x1801dca60, selection info FUN_1801dce30, D):
- The `Class:` label, the class combo, and Add Key / Copy Keys / Paste Keys are shown (setVisible, not enabled)
  only while the selection has a CMapGameDataNode (+0 mask).
- Outputs / Inputs are shown only while it has a CMapEntityIONode (+4): entities, instances, prefabs.
- So a mesh or a static overlay shows neither row. Port: `PropertiesPage.tsx`.

### 2.1 Class combo (`CQEntityClassComboBox::Populate` 0x1801b9830, D)

- **Which classes.** It iterates every FGD class (`0x1806abb60`) and filters on `GDclass+0x0c` (class type)
  against the mask:
  - type 1 is never listed (that is `@BaseClass` [D 2026-12-23: the keyword table 0x1821b97b8.. pairs each keyword with its
    type: overrideclass, 4 pointclass, 5 solidclass, 6 npcclass, 7 filterclass, 8 moveclass, 9 keyframeclass, 10
    pathclass, 11 pathnodeclass, 12 cableclass, 13 navlinkclass, 14 choreoanchorclass]);
  - type 5 (solid) needs mask bit 1;
  - types 4, 6, 7, 8, 9, 13, 14 (point, npc, filter, move, keyframe, navlink …) need bit 0;
  - type 10 (path) needs bit 2, type 11 (pathnode) bit 3, type 12 (cable) bit 4;
  - every other type passes (jump table `0x1801b9dfc`).

  The Properties page starts with mask 0x1f; its update slot 0x1801dca60 then sets the mask from the selection [D
  2026-12-23, port `class-bar-info.ts`]. 0x1801dce30 gives each node a bit by its class's type (solid 4; point, npc,
  filter, move, keyframe, navlink, choreoanchor 2; path and cable 0x28; an unknown class: a path node none, a path 0x28,
  else 1), and the bits make the mask: 1 → 0x1f, 2 → 1, 4 → 2, 8 and 0x20 → 0x14, 0x10 → 8. No bit at all hides the
  Class row and the Add / Copy / Paste Key buttons.
- **Order.** Names are sorted with `V_stricmp_fast(a,b) < 0` (`0x1801ba7c0`, case-blind ascending). The
  combo is cleared and filled with item text = data = class name. Signals are blocked while it fills. The
  combo's recent list (+0x78 / +0x80) would come first, with no separator or header, but nothing fills it, so
  no recent section is ever shown [D] ([I_CLOSED_G21_BACKUPS.md](I_CLOSED_G21_BACKUPS.md) §1).
- **Current item.** It is picked by a case-blind compare with the selection's class. With a mixed selection
  the combo shows `<multiple>` [D 2026-12-23, 0x1801dbc10 at 0x1801dbe7c: for more than one game data node of which one's
  class is unknown or its FGD name differs; one node shows the FGD class's own name, the stored one if unknown].
- **Autocomplete.** This is `CQSmartComboBox` behaviour (ENTITIES.md §5.5): editable, `NoInsert`, case-blind
  completion, and Return falls back to the completer's current completion or the first row of the filter
  model. The popup lists the classes containing every space-separated word of the typed text, case-blind [D]:
  0x1801da717 builds the combo (0x181313950) with Qt::CaseInsensitive and smart filtering (proxy +0x10 = 1);
  textEdited → `UpdateFilterModel` (moc method 6 → vf48 0x181314400, also CQEntityClassComboBox's slot 48:
  `setFilterRegExp(text)`); the completer is UnfilteredPopupCompletion (1) over the proxy; the proxy's
  filterAcceptsRow 0x181314560 splits the pattern on " " (SkipEmptyParts; no word keeps the row) and needs every
  word in column 0's text (QString::indexOf with the filter case sensitivity). Port `class-filter.ts`, test
  `class-filter.test.ts`.
- **Commit** (`SetClassFromCombo`, the code at `0x1801db6ed`; D):
  - the value comes from `QComboBox::currentText()`;
  - the selected nodes that are entities are collected;
  - one undo is opened, named **`Set Class to '%s'`**;
  - then `0x18087cad0(doc, node, class)` runs on each node [D 2026-12-23, 20261112; port `set-class.ts`,
    `set-class-command.ts`, test `set-class.test.ts`]:
    - The node class that fits the FGD class (the map node factory by GD class type, ENTITIES.md §1) stays: `0x180840d20`.
      It removes every key of the old class whose value still is the old default (0x1806b0b10, strcmp) and that the new
      class lacks (both classes known; a key the new class has stays, whatever its default there), then calls SetClass (vf 0x860) and carries the spawnflags over
      (`0x180833d50`: an item with the same bit and the same label keeps its state, every other item takes its default).
      CMapPath's SetClass 0x18080de00 also sets the interpolation from the class's `default_interpolation` and gives
      every CMapPathNode child the class's `path_node_class` through `0x180840d20`.
    - Another node class: a new node of that class copies the old one (vf 0x3d8: transform, seed, flags, name, markup,
      variable bindings, pin), gets the class, takes the children, replaces the old one in its parent, and `0x18085fa50`
      copies the selection set membership and the visibility flags. A node that was selected hands its selection to the
      new one, which is added last (`0x1808a3060`).

### 2.2 Add Key (`Cmd_AddNewKey` 0x180140870, dialog `CQAddPropertyDialog` 0x1801a2de0, D)

- **The dialog.** A modal `QDialog` titled **`Add New Key`**:
  - `QLabel("New key name?")` and an empty `QLineEdit`;
  - `QLabel("Type:")` and a `QComboBox` with items **`String Property`** (data 0), **`Integer Attribute`** (2)
    and **`Float Attribute`** (3);
  - a row with a stretch, then `&Ok` / `&Cancel` QPushButtons (`OkClicked` / `CancelClicked`).
- **On accept.** It reads the line-edit text (UTF-8) and the combo's `itemData(UserRole)`. An empty name does
  nothing. Otherwise it opens one undo named **`Add new key '%s'`**, then calls `0x180832150(entity, name,
  type)` for every selected entity [D]. The value starts empty [D]: the callee (0x180832160 in the file;
  call at 0x180140aef) returns for an empty name or a key the element already has (0x1805c7dc0), else adds
  the key (0x180831eb0) and calls `SetKeyValue(entity, name, "")` (0x1808321e6, r8 = the empty string
  0x181dce98c). Port `key-copy.ts` `withNewKey`, test `key-copy.test.ts`.
- **The type** [D 2026-12-23]. 0x180831eb0 adds the key itself as a string. For Integer (2) and Float (3) it also adds an attribute
  of that DM type, named after the key, to the element `entity_properties.ELEM_NAME__ENT_ATTR_TYPES` (0x18083a420), a `DmElement`
  without a name that it makes when there is none. Every entry goes with its key (0x18083d3d0, case-blind; the class change
  0x180840d20 too); the element stays when it is empty. `ze_ffvii_mako_reactor_v6_p.vmap` (an addon map saved by Hammer) has four such
  empty elements, after the keys that were there when they were made [F]. The type is read by one function, 0x180837250 (string
  without an entry), called only by `CMapEntity::vf217` 0x1808984d0, which hands an int (V_atoi) or float (V_atofloat32)
  instead of a string to the compile. The map check 0x180bbbe40 tests the type of the key's own attribute, not this table, so a
  key added here is never checked as a number. Port: `lib/vmap/key-types.ts`, `MapNode.keyTypes`, tests `key-types.test.ts`, `key-copy.test.ts`.

### 2.3 Copy Keys / Paste Keys

- **Copy Keys is the session `Copy` command** (`0x180139360`, D). It copies the *selection* to Hammer's
  internal clipboard (the same as Ctrl+C in the viewport). The system clipboard receives only the literal text
  `(TODO: Hammer clipboard data on the system clipboard.)`. Nothing key-specific is copied.
- **Paste Keys** goes `0x180139e50` → `CMapDoc::PasteKeys` `0x18088aad0` (D):
  - the internal clipboard must hold exactly one object (0x18088ab1e, its top-level nodes without those an instance
    targets, 0x1809f22d0 / 0x180866bc0) and it must be a `CMapGameDataNode` (IsKindOf `0x1821ded40`), else
    nothing happens. The command has no enable callback (0x18012eedf sets only the execute one), so the button is always enabled;
  - one undo is opened, named **`Paste Keys`**;
  - each selected `CMapGameDataNode` is marked for undo and gets `CMapGameDataNode_CopyKeysFrom`
    (`0x180833fb0`, flags 0). That routine makes the destination's key set an **exact copy** of the source's.
    No key name is special-cased: there is no skip list in the routine (D). In order:
    1. **Class.** The classnames of the two keyvalue elements (`g_pDataModel` element at node `+0x538`, name at
       `+0x98`) are compared with `V_stricmp_fast`. If they differ it calls **`vf 0x860 SetClass(dst,
       srcClass, 0, 0)`**, gives the child meshes the class's auto_apply_material (`0x180841a60`) and sets `+0x560` during the copy (D).
    2. **Key types.** It copies the `ELEM_NAME__ENT_ATTR_TYPES` table, the per-key type overrides (D). From a source without one, a table
       the destination has keeps its attribute but loses its element (0x1808341e2).
    3. **Values.** It walks every attribute of the source element and copies it onto the destination. It
       collects every destination attribute whose name (case-blind) is absent from the source, and removes it
       through `0x18083d3c0` [D: 0x18083d3d0, the key and its type]. A key the destination has keeps its place and
       spelling, a new one is put in front (0x18083e430); the class name is not one of them.
    4. **KV3 data.** It copies the node's KV3 block at `+0x588` (D), saved as `nestedKeys` (vf125 0x18082ba70, vf127
       0x18082b9a0). `lib/vmap/nested-keys.ts`: the editor keeps it as it is and copies it here.
    5. **Undo.** If the class changed and flags & 5 == 0, it marks the node's helpers or visuals dirty
       (`vf 0x4f8`, `0x180154d70`) [D call, I purpose].

    Origin, angles and scale are node transform attributes, not keyvalues (ENTITIES.md §5.1), so they stay
    [D]: 0x180833fc0 writes only the keyvalue element (SetClass, the type table, SetKeyValue per source
    attribute, the removals) and the KV3 block, and none of the 158 `EditGameClassProps` elements in Valve's
    `maps/editor/*.vmap` (game/csgo) has an `origin`, `angles` or `scales` key [F]. Targetname is a keyvalue
    and **is** overwritten [D]: the value loop (0x180833fc0, after the type table) calls
    `SetKeyValue(dst, name, value)` (0x18083e430) for every source attribute with a non-empty name except
    the `ELEM_NAME__ENT_ATTR_TYPES` table, with no name test. Port `key-copy.ts` `copyKeysFrom`, test
    `key-copy.test.ts`.

## 3. Property editor (propertyeditor.dll `CQPropertyEditor`)

### 3.1 Toolbar (`CQPropertyEditorToolbar` build `PE:0x18003a760`, D)

- **Icon size.** A `QToolBar` with icon size 16×16.
- **Filter box.** `QLineEdit`, placeholder (tr) **`(Property Name Filter)`**. `textChanged` goes to
  `HandleFilterChanged()`.
- **Gear.** A `QToolButton`, icon `game:tools/images/common/toolscene_settings_button.png`, popup mode 2
  (InstantPopup), with a `QMenu`. Menu items in order:

  | item | icon | checkable / default | slot |
  |---|---|---|---|
  | Show Hidden Attributes | `propertyeditor/show_hidden_sm.png` | yes / off | HandleFilterChanged |
  | Raw Edit Mode | `propertyeditor/raw_edit_mode.png` | yes / off | OnRawModeChanged (every row becomes an Editbox, ENTITIES.md §5.5) |
  | — separator — | | | |
  | Show Groups | | yes / **on** | (filter refresh) |
  | — separator — | | | |
  | Multiselect: Show Common (Intersection) | | yes / editor state `+0x10c` | OnIntersectionModeChanged |
  | — separator — | | | |
  | Expand All | | no shortcut | ExpandAllGroups |
  | Collapse All | | no shortcut | CollapseAllGroups |
  | Default Expand/Collapse | | no shortcut | ResetAllExpansionState |

### 3.2 Filter rule (D)

**Tokenising.** `PE:0x18003af60` takes `text().simplified().split(' ', SkipEmptyParts)` and stores the
token list.

**Row test** (`PE:0x180012af0`). A row passes when **every** token is a case-blind substring
(`V_stristr_fast`, UTF-8) of one candidate. The candidates are tried in order, and the result is kept in
`row+0x1f8`:

| state | rule |
|---|---|
| 6 | empty token list: no filter |
| 3 | all tokens are in the **display label** (`PE:0x180015ec0`) |
| 5 | else, unless editor flag bit 6 is set: all tokens are in the row's own value test (`vf 0x68`, the attribute value) |
| 4 | else, unless flag bit 5 is set: all tokens are in the **raw key name** (`row+0x28`), and every token is at least **2 characters** (`PE:0x180012a50`) |
| 2 | else, a row above it matched (3, 4 or 5): it shows, its label darker |
| 1 | else, a row under it matched: it shows and is forced open (`hierarchy_force_expanded.png`, PE:0x180013dd0), its label darker |
| 0 | otherwise the row is hidden |

The label of a match marks the found text yellow (PE:0x18004acc0); state 4 shows the raw name instead of the label, state 5 an icon
`filter_match_in_text.png` (PE:0x1800326e0, 0x180032140). Port [2026-12-24]: `features/entities/row-filter.ts` (states, tests),
`RowLabel.tsx`; ModelDoc's grid uses the same (`modeldoc/props/prop-filter.ts`).

- **Hidden attributes.** A row flagged hidden (`+0x130` set, `+0x131` clear) is shown only while Show Hidden
  Attributes is checked.
- **Tooltips.** The row tooltip (`PE:0x180015bc0`) appends one of:
  - `<br><font color='yellow'>(Filter matched display name)</font>`, or `… raw name`, `… attribute value`,
    `… a parent`, `… a child`;
  - `<br><font color='red'>This field is required and should not be empty!</font>`;
  - read-only rows show `<font color='#FFFF44'><b>[READ-ONLY]</b></font>` (`PE:0x180037173`).

### 3.3 Other editor behaviour

- **Commands** [D 2026-12-24, 20261112]. The bind context `PropertyEditor` (`PE:0x180033fb0`), its inputs from
  `tools/keybindings/propertyeditor_key_bindings.txt`. The row context menu's `Copy` / `Paste` (`PE:0x180017400`): §3.4.

  | command | input | what it does |
  |---|---|---|
  | ClearSelection `PE:0x1800388f0` | Esc, LMouse | empties the row selection, then the help update |
  | SelectionMultipleModifier / SelectionAddToggleModifier | Shift / Ctrl | modifiers of a row click (§3.6) |
  | SelectAll `PE:0x180038980` | Ctrl+A | `QApplication::beep()`, nothing else |
  | CopySelectedAttributes `PE:0x180038990` | Ctrl+C | the menu's Copy on the selected rows; a beep without one |
  | PasteSelectedAttributes `PE:0x180038a20` → `PE:0x180038e60` | Ctrl+V | the menu's Paste on the selected rows; without one, on every row whose name is a member's to the letter (the menu's match folds case); a beep when nothing is set |
  | PropertyManipulation `PE:0x1800395f0` / `0x180039650` / `0x180039770` | MMouse | drag: below; `_Fast` Shift, `_Slow` Ctrl |

  - **The drag.** Mouse capture 7 (hidden, warped back). The press opens one undo step "Change: <name>" (`<MIXED>` for
    several names) when a row is selected, the release closes it. Per move: pixels ×10 with Shift, ×0.1 with Ctrl; they add up,
    and past 10 in size the sum gives trunc(sum / 10) steps and keeps fmodf(sum, 10). Every selected attribute (groups have
    none) on every node, from that node's own text (`PE:0x180013a40`): choices and suggestions move `steps` items from the
    one whose value the text is (any case, else the first), held to the list; float takes `%g` of the value + pixels, int
    `%d` of the value + steps, both held to the range; other types stay. A range comes before choices (GetEditKind).
    An empty choice list reads before its first item there; the port changes nothing.
  - **Who gets the input.** The bind manager's filter (`PE:0x180054840`) sits on the nearest widget with bind targets above
    the focus or the mouse, not on the field itself, so a widget keeps what it accepts: a line edit its text keys and
    presses, a button the left press, a row every press (`PE:0x18003be20`), the help page Ctrl+A / Ctrl+C and the left press.
    The drag and the clearing click so begin beside the rows. Esc is accepted by no field: in the property editor it
    clears the row selection and does not hide the popup (the innermost target's binding wins).
  - **Focus.** A press on a row or on the empty area gives the focus to the row list (QAbstractScrollArea, StrongFocus).
  - Port: `config/property-editor-bindings.ts`, `property-editor-commands.ts`, `row-scrub.ts`, `editor-press.ts`,
    `row-lists.ts`; the values of one move are one store write (`stores/editor/write-batch.ts`).
- **Mixed values.** Placeholders `(Mixed values)` (checkbox), `Mixed` (vectors), `<Mixed Types>` and
  `<Mixed Names>` [S; widgets in ENTITIES.md §5.5].
- **Splitter.** The name/value column boundary is a `CQPropRowSplitterHandle` that you can drag
  (`StartDraggingLabelWidthColumn` / `UpdateDraggingLabelWidthColumn`, `PE:0x18003e1c9` / `0x18003e44f`). The
  column width is automatic (`autoLabelColumnSize`) until dragged [S]. The vertical help splitter is §3.6.
- **Row background** (`CQPropRow::paintEvent` `PE:0x18003bba0`, D):
  - normal rows are transparent (Qt::transparent brush);
  - **group rows** (row data `+8` set), and rows with editor flag bit 9, fill with `palette().alternateBase()`;
  - selected rows fill with `palette().highlight()` and get a 1 px outline in Qt::white (`PE:0x1800767d0`);
  - the focus row (`+0x90`) gets an outline in the highlight colour.

### 3.4 Group rows (D unless marked)

- **Where the group comes from.** Each row takes its group from the attribute (domain slot 21, ENTITIES.md
  §5.3):
  - FGD keys use the variable's `group` metadata (`[ group="Misc" ]`);
  - `spawnflags` / `flags` item rows use the key's long name;
  - the base CMapNode attributes `origin` / `angles` / `scale` carry the literal group **`Transform`**
    (`0x180861b20`).
- **Keys with no group are not put in a group.** An empty group string yields no segment (the empty-segment
  test at `PE:0x18001212c`), so the row stays at top level with no header. The **"Misc"** header in the
  info_player_start screenshot is a real FGD group: base.fgd puts `vscripts`, `globalname`, `damagefilter`,
  `NoInterpolate` and `clientSideEntity` in `group="Misc"`. Name (targetname) and Start Disabled have no group
  and sit at top level.
- **Parsing the group string** (`PE:0x180011ee0`):
  1. First the whole string is tried as KV3 text (`LoadKV3Text_NoHeader`). A table (or an array of tables for
     nested groups) is read by `PE:0x180012e90` with these keys:

     | key | meaning |
     |---|---|
     | `name` | group name |
     | `friendlyname` | label |
     | `autoexpand` | bool |
     | `color` | rgba |
     | `icon` | path |
  2. Otherwise the string is split on **`/`** into nested groups. A segment starting with **`+`** is
     auto-expanded and loses the `+`. Each segment is split on **`:`** into `name:friendlyname`.
- **Default expansion** [D 2026-12-23] (was: "from the row's autoexpand flag `row+0x73` … `autoexpand_self` [I link]", which
  is wrong). A group starts open only by its `+` prefix or KV3 `autoexpand`. The default is info +0x73, which
  GetPropertyInfo (0x18149db70) takes from domain slot 32: 0x18009db60 = false for CHammerObjectPropertyDomain (vtable
  0x181e0e6f0). `autoexpand_self` / `autoexpand_self_class` (`CStringFGDToolAttr` vf20 0x180a99600) go to info +0x72, the
  row's own expand flag (a struct / array row's children); only models_gamedata.fgd sets them. PE:0x180012420 walks the
  path; PE:0x180013000 takes the child of the same name (IsEqual_FastCaseInsensitive), kind and scope or makes it, and
  ORs the expand flag. A remembered state (PE:0x1800409e0: 3 opened, 2 closed by hand) wins over it. Port:
  `group-path.ts`, `property-rows.ts`. The menu's Expand All / Collapse All / Default Expand/Collapse override it.
- **`@EntityGroup "X" { start_expanded = true }` is a different thing.** The FGD parser stores it in a
  name→bool map (`0x1806ae495`, `0x1803d42e0`). csgo.fgd declares Player, Lighting, "Fog & Sky" and Content;
  these are Entity tool / gallery categories. [D 2026-12-11] (was [I]: "their consumer lives in the tool code
  (`0x1803d4…`)"): CGameData::ParseEntityGroup 0x1806ae450 appends {name, KV3 GetBool(start_expanded, false)
  (0x1813ef2a0)} at +0x58 with no dedupe; the consumer is FUN_18027f420, called from CQToolEntityUI 0x18027f680: one
  box per group in declaration order, names matched case-blind (the last entry's flag wins), gallery items go to the
  first matching box, a box is shown only when it gets buttons, and it starts expanded by its flag. Port:
  `features/entity-tool/entity-tool-groups.ts` (EntityToolPanel), `kv3GetBool` in lib/kv3/kv3-scalar.ts, sync-game
  keeps every @EntityGroup. Test: entity-tool-groups.test.ts. Perf (real fgd.json, 40 runs): p95 0.09 / max 0.37 ms.
- **Expander icons** (`PE:0x180031ef0`): `propertyeditor/hierarchy_expanded.png`, `hierarchy_collapsed.png`,
  their `_hover` variants, and `hierarchy_force_expanded.png` (a forced-open group). The tree gutter
  (`CQPropHierarchyGutter`) draws `hierarchy_child.png` / `hierarchy_lastchild.png` (`PE:0x180035cfb`).
- **Group colour.** The only source in the code is KV3 `color` (`PE:0x180012f69`). Neither hammer.dll nor the
  shipped FGDs contain a KV3 group string; every group is a plain name.
- **Label colour** [D 2026-12-23] (the painter PE:0x180032140; the "cyan Transform header" was open). In order: palette text;
  QColor(0x3c, 0xcc, 0xe1) when the item's vf 0x50 is true; the selected rows' highlighted text; `darker` for kinds 1 / 2 of
  +0x1f8; then vf 0x38's colour (a group's KV3 `color`) or the row's info +0x60; last (255,0,0) for a required empty row
  (+0x16a and +0x16b). vf 0x50 is the row's info +0x71 (PE:0x180014780), and for a group also +0x2e8 (PE:0x180022dd0): any
  row under it has +0x71 (0x180022d60, 0x1800139e0). A multi-selection merges +0x71 as "differs in any root"
  (PE:0x1800106d0). GetPropertyInfo sets it when attr vf33 (IsDefault) is false and root table vf6 is false (0x18009db60 for
  a map node). An FGD key asks provider slot 3 (0x1808400e0). An attribute compares with its stored
  default (0x180826550, 0x18081ae90, …).
- **Stored defaults** [D 2026-12-24; replaces "0 from the constructors, a Scale of 1 always counts as changed"]:
  `CMapNodeFactory::BuildRegistry` (0x18099d070 in 20261112) makes one node of every class at start-up ("populateDefaultValues"; the
  descriptor's +0x40, so the element factory without the node factory's extra steps) and every attribute takes that node's value
  (slot 35). So Scale's default is 1, Pin Angles' is on, a prefab's Fixup entity names / Load If Nested are on, and a lattice's
  divisions are 0 (its node factory makes them 1 later, so those rows always show as changed). An attribute several classes share has the value
  of the class visited last (CMapPath for CMapNode's). Attributes on no node class keep 0 / "".
- A virtual attribute (a static overlay's Material: `CMaterialVirtualAttribute`, `CMaterialListVirtualAttribute`; vf33 0x18009f700)
  is never at its default and has no reset. An array (Input Shapes) is at its default while empty (0x1809d3e00); an element of it while each of its
  attributes is, hidden ones too (0x18140bc10), so a named shape reference always shows as changed.
- **Row menu** [D 2026-12-24] (PE:0x180017400): the row's buttons marked for the menu ("Reset to Default" while vf33 is false, the
  row is editable and the attribute lacks `disable_reset_to_default`; "Spurious value …"; "Show All Map Variables"), Expand All / Collapse
  All / Default Expand/Collapse on a row with children, Copy, Paste. Copy writes a KV3 table of the selected rows (PE:0x180017880,
  0x18001dd60); Paste (PE:0x18001d2d0) sets the members by name in one undo step.
  Port: `row-default.ts`, `property-colors.ts`, `row-menu.ts`, `row-clipboard.ts`, `row-data.ts`, `RowHost.tsx`.
- **Scale rows** [D 2026-12-24]: `scales` (three numbers, "Scale", setter 0x18085dd40 → vf19) is suppressed only by vf109 or
  vf113 (0x18086c8d0). vf113 is false for every class but the CMapTransform family (0x180a1fbf0: vf147 != 2), so an entity, mesh,
  group, path, instance, prefab, cordon, deformer and saved camera show it; `uniformScale` (vf112) is the smart props'. vf19
  (`object-align/node-scales.ts`): CMapNode 0x180851760 stores (a cordon's box is its scales); CMapMesh 0x1809a2670 scales the
  vertices on the mesh's own axes and stores nothing, so the row reads 1 1 1 again; CMapEntity 0x180895b20 of a SolidClass
  hands F·diag(s)·F⁻¹ to its children (vf25, flags 0x50) and keeps 1 1 1, any other class stores; CMapTransform 0x180a21290 stores
  what vf147 allows and scales every descendant by new / old.
- **Mesh and overlay rows** [D 2026-12-24] (CMapMeshBase 0x1808f4b60, CMapMesh 0x1809b1460, CMapStaticOverlay 0x180904a50; one
  attribute object each, ordered by sort priority, then registration). Priority 2: Mesh Name, Smoothing Angle, Color, Alpha.
  Then an overlay's Material (a virtual attribute, added before the node's own), Transform, Visibility, Random Seed (hidden, always
  default), Lighting, Acoustic Properties, Build, the fade distances and Disable Height Displacement, Physics, and an overlay's
  own rows. Keep Vertices is there for a mesh in an entity only (0x1808fad30). Bake Lighting off drops the
  PerVertexLighting stream (0x1808faa30). The two detail layer lists are string arrays whose elements are picked from
  `scripts/collision_detail_layers.vdata` (CQVDataChoicePicker 0x1814d54e0; base CS2's has no entry). An overlay's Lighting Origin is
  the mesh's `cubeMapName`. Port: `mesh-attrs.ts`, `mesh-layers.ts`, `MeshProperties.tsx`, `lib/vmap/mesh-props.ts`.

### 3.5 Per-row link / command icons (hammer.dll `CHammerObjectPropertyDomain`, D)

- **Builder.** `CHammerObjectPropertyDomain::GetPropertyInfo` (`0x180157d60`) builds the small icon buttons between the name and the
  value. Each command record holds an id, icon, hover icon and tooltip. The map-variable link icon is chosen by
  `AddMapVariableButtons(state)` (`0x180157560`):

  | state | when | id | icon (hover = `…_hover.png`) | tooltip | extra |
  |---|---|---|---|---|---|
  | 0 | the node supports map variables (node `vf 0x790`), the attribute's metadata **`allow_linking`** is true, and it is not linked | `map_variable_link_create` | `hammer/create_property_link.png` | `Create Map Variable Link` | – |
  | 1 | same, and the attribute is linked (`0x180a8bc90` returns a non-empty variable name) | `map_variable_link_break` | `hammer/break_property_link.png` | `Break Map Variable Link` | row tint Color (225,145,60) (dword 0xff3c91e1); value editor replaced by **`HammerEditLinkedProperty()`** (`CQAttributeEditor_LinkedProperty`); row flag `+0x74 = 1`; the `reset_attr` command is removed |
  | 2 | **not** linkable but linked anyway | `map_variable_link_break` | `hammer/property_linked_but_not_allowed.png` | `Broken: Property is linked to map variable but the property is not supposed to be linkable. Click to break link.` | row tint Color (255,81,80) (0xff5051ff) |
  | – | not linkable, not linked | – (no icon) | | | |

  The tint bytes are r,g,b,a, low byte first: QColor::setRgb(dword & 0xff, byte +1, +2, +3) at PE:0x1800324c5 [D 2026-12-23].
- **Other commands** in the same list:
  - `show_map_variables` "Show All Map Variables";
  - `map_variable_select_node` "Select Locator" (`displacement_tool_move.png`);
  - `reset_attr`, `remove_attr`, `remove_key`.
- **Clicking** runs `ExecuteAttributeCommand` (`0x180158be6`), one undo each (D):
  - create: asks for the variable in `QChooseMapVariableDialog` (0x180228840), then undo `Connect key '%s' to
    new variable '%s'` or `Connect key '%s' to '%s'` (an existing one). The name `<key>_var` (`0x1801fa2eb`)
    belongs to the linked editor's own Create button, not to this one (MAP_VARIABLES.md §6);
  - break: undo `Disconnect variable from to key '%s'` [sic];
  - show: opens the world popup at its Map Variables tab (`setCurrentWidget`, `show`, `raise`);
  - select locator: undo `Select locator for '%s'`;
  - reset: undo `Reset '%s' to default`;
  - remove: undo `Remove attribute '%s'` / `Remove key '%s'`.

  Which create path is taken (new vs existing variable) depends on the argument the editor passes; the picker
  is QChooseMapVariableDialog 0x180228840 (MAP_VARIABLES.md §6).

### 3.6 Help pane (helpsystem.dll `CQHelpDisplayWidget`)

- **Not in the archived DLLs.** The help pane under the rows comes from **`helpsystem.dll`** (interface
  `HelpSystem_001`). It was read in place from the install: `game/bin/win64/helpsystem.dll`, 755,864 bytes,
  SHA-256 `65360759…f765c8`, build date 20261124. Addresses below are prefixed `HS:`.
- **Mounting** (`CQPropertyEditor` ctor `PE:0x180034ee0`, D):
  - the editor builds a **vertical `CQSplitter`** (`PE:0x1800752c0` with orientation 2) and adds the row list
    (`#rowlist{ border: 0px }`) as its first pane;
  - unless editor flag bit 3 is set, it calls `IHelpSystem vf 0x68(splitter)` to create the help display and
    adds it as the second pane (stored at `+0xd8`);
  - `vf 0x78` registers the editor (`+0x48`, an `IHelpChangeListener`);
  - the splitter state is saved / restored as **`splitter_state`** (`PE:0x180035720` / `0x1800357b0`), a
    base64 `QSplitter::saveState` blob in the editor's settings KV3.
- **Default height.** The ctor never calls `setSizes` or `setStretchFactor`. Both panes get size policy
  Expanding/Expanding (7,7) and the splitter's own flag `+0x31` is cleared after construction. So the first-run
  split is Qt's default distribution by size hints, until a saved `splitter_state` is restored (D).
- **The widget** (`CQHelpDisplayWidget`, ctor around `HS:0x1800072fa`, title "Help Display",
  `icon_info_sm.png`): a QTextBrowser (`anchorClicked` → `OnAnchorClicked`, `helpsystem:` links) plus an
  `Edit this help entry` button (`edit_pencil.png`). That button refuses with "Help Editing Disabled!" /
  "Cannot Edit Help" when editing is off [D strings / slots].
- **Page HTML** (`HS:0x180009b08`, D): a breadcrumb of `<a href='helpsystem:%s'>%s</a> &gt; ` links, then
  **`<h2>` title `</h2>`** (the large bold class name in the screenshot), then the text.
  - Stale entries get `<font color='#ff0000'><u>STALE HELP:</u><br>`.
  - The footer is `<p align=right><font>(Help: …)` / `(<b>More Help:</b> …)` / `(Help: [Not Bound])`.
  - Bindable commands render as `<table width='100%'><tr><td><b>%s</b></td><td align='right'><font
    color=#rrggbb><b>[%s]</b></font></td></tr></table>`.
- **Which help id.** The property editor passes the help id of the row or element (D):
  - the class is **`Element.<classname>`** (`0x180828940`);
  - an FGD key is **`Attribute.<class>.<key>`** in the class's help context (`CStringFGDToolAttr::GetHelpInfo`
    `0x180a99a80`), unless overridden by `override_help_context_name` / `override_help_id`;
  - embedded base attributes use `EmbeddedProperty.<Class>.<name>` in context `hammer_embedded_properties`
    (ENTITIES.md §5.1).
- **Text and timing** (see Open):
  - the help system looks entries up in `resource/toolhelp_<context>_<language>.txt` (`shorthelp`, `help`,
    `*_ref` keys, `HS:` strings);
- **What the page shows, and when it changes** [D 2026-12-23] (was "[I trigger]"). `OnAppFocusChanged` (slot 1 of
  `PE:0x18000b3b0` → `PE:0x180035cc0`) runs on `QApplication::focusChanged`, on a row's enterEvent `PE:0x18003bdd0` and
  leaveEvent `PE:0x18003bd70` (CQPropRow vtable `PE:0x18010f900` slots 25 / 26; they keep the hovered item in the row list's
  +0x90), after a selection change (`PE:0x180038240`, `PE:0x1800388f0`) and at the end of a rebuild (`PE:0x180036e50`). In order:
  1. the row that holds the focus widget (`PE:0x180038c70`);
  2. several selected rows (+0xe8): an empty page; one: that row;
  3. the hovered row;
  4. the elements' own entry when all have the same context and id (IsEqual_FastCaseInsensitive), else an empty page.

  An entry without an id is an empty page (`HS:0x180009a20`), so a group row empties the pane.
- **Row selection** [D 2026-12-23] (`PE:0x180038240`). A left press on the label (not on its box or drag handle:
  CQPropertyAttributeLabel `PE:0x180032f20` ignores the event) or on the bare row selects on release (`PE:0x18003be30`); Ctrl
  toggles; Shift takes the range to the last selected row when both have the same parent, and that anchor stays last. A
  Shift click on the row just above the anchor selects that row alone (`PE:0x180038486`). A rebuild empties the selection. The box
  toggles a group, a double click on the label too (`PE:0x180032fa0`), and Shift takes every group below along (`PE:0x180014790`).
  Port: `row-select.ts`, `use-row-events.ts`. The range is one of the parent's child list as `PE:0x180011730` builds it, with the
  rows that the filter or Show Hidden Attributes hides (`PE:0x180013dd0`) and the groups. The right-click menu: §3.4.

### 3.7 Name row

- **Name row (`HammerEntityPicker`, `CQAttributeEditor_EntityPicker` 0x1801a8470, D).** QHBoxLayout of:
  - `CQEntityNameCombo` (the coloured target combo, §4.4);
  - `CQEntityPickButton` (the eyedropper, tooltip **`Pick an entity from the view.`**). `OnObjectPicked`
    goes to `SetTargetnameByEntity`;
  - a QToolButton with `game:tools/images/hammer/mark_entities.png` (the yellow button), tooltip **`Select and
    focus view on target entity.\nHold [Alt] to disable view change.`**, slot `MarkEntities()`, NoFocus.

## 4. Outputs tab (`CQHammerEntityOutputWidget`)

### 4.1 Layout (`0x18020a960`, D)

**Table.** QVBoxLayout → `QTableWidget` (`+0x70`, 7 columns). Header labels come from the table at
`0x181e15370`:

| col | header | content (RebuildTable `0x18020f150`, D) |
|---|---|---|
| 0 | `" "` | icon item (vtable `0x181e153b0`; icon rules ENTITIES.md §4) |
| 1 | `My Output` | output name |
| 2 | `Target Entity` | target name; font, colour and tooltip from `EntityIO_GetTargetNameStyle` (§4.4) |
| 3 | `Target Input` | input name |
| 4 | `Parameter` | `0x1809a00f0(handle, true)` (call `0x18020fa71`) → `0x18099fef0` [D]: a null m_paramMap (KV3 type 1) shows the plain parameter; else each table member's `value` text (`0x1813ed540`, `0x18128e0a0` → `0x1813edba0`: null "", bool true / false, int64 %lld, uint64 %llu, double %g, string, blob → "") joined by ", " (`0x181df5bdc`), a member without `value` adds `(data)` once. Arrays: all int64 / all uint64 (`0x1813f35b0(a, t, -1, 8)`, empty passes) → `0x1813ee750` joined by " " (%llu / %lld), all doubles → `0x1813ee540` as floats in %g, else ""; flags 0xc make blob / table / unknown ""; tier0 V_vsnprintf prints inf / -inf / nan (LoadKV3Text stores nan as 0x7ff8000000000000), measured under unicorn. The column sorts on this text. Port `entity-io/io-param-display.ts` (%g: `lib/printf/printf-g.ts`; tier0 word typing through `kv3-parse.ts` `word`), tests `io-param-display.test.ts`, `io-rows.test.ts` |
| 5 | `Delay` | `"%.2f"` of `delay`, in a numeric-sort item (vtable `0x181e14f18`, own `operator<` `0x180207b60`) |
| 6 | `Only Once` | **`No` when `timesToFire == -1`, else `Yes`** |

- **Header.** `setMinimumSectionSize(24)`, `resizeSection(0, 25)`, section 0 `Fixed`.
- **Initial sort.** `sortItems(5, Qt::AscendingOrder)`, i.e. by Delay, ascending.
- **Table signals.** `cellDoubleClicked` → `OnTableCellDoubleClicked(int,int)`; `itemSelectionChanged` →
  `OnTableSelectionChanged()`.
- **Double-click = Mark, any column** (D). In `qt_static_metacall` (`0x18007ae80`, method 2) the slot ignores
  `nRow` / `nCol` and runs the Mark command:
  - with no selected row, `QApplication::beep()`;
  - otherwise `MarkOutputTargets` (`0x180212560`). That selects the target entities (undo `Mark Output
    Targets`) and emits `RequestPageChangeToInput(connections)` (activate at `0x1802126bb`). The Mark button and the
    SelectTargets command run the same function (0x18020c910). The names are looked up as they are (0x1809885d0), so
    `!self` finds nothing; no match shows the "No entities found" box and changes no page.

  The Inputs table's `ActivateAndSelectConnections` [D 2026-12-23: 0x18007ace0 method 1; port `page-jump.ts`] walks up
  to the nearest QTabWidget, makes itself the current page (setCurrentWidget) and runs TryToSelectConnections
  0x180206ba0: every listed row that stands for one of the connections (vf46; Outputs 0x1802127a0; same kind, index and
  node, 0x18099f710) is selected (ClearAndSelect).
- **Slot table** (method index → function, D):

  | idx | method | function |
  |---|---|---|
  | 0 | signal RequestPageChangeToInput | – |
  | 1 | UpdateConnectionList | `0x18020c820` |
  | 2 | OnTableCellDoubleClicked | inline, described above |
  | 3 | OnTableSelectionChanged | inline: re-selects, rebuilds if hidden rows were forced visible (`+0x15b`), then UpdateEditForm |
  | 4 | SetCurrentOutputName | `0x1802102d0` |
  | 5 | SetCurrentTargetName | `0x1802105c0` |
  | 6 | SetCurrentInputName | `0x1802108c0` |
  | 7 | SetCurrentParameterValue | `0x180210bb0` |
  | 8 | SetCurrentDelayValue | `0x180210ea0` |
  | 9 | SetFireOnceFromUI | `0x1802111a0` |
  | 10 | SetTargetnameByEntity | `0x180211440` |
  | 11 | SetParameterNameByEntity | `0x180211730` |
  | 12 | SetParameterValueDirty | `+0x159 = 1` |
  | 13 | SetDelayValueDirty | `+0x15a = 1` |
  | 14 | OnShowHiddenClicked | §4.2 |
- **Hidden rows are italic.** A row is hidden when its target name matches ≥1 entity and **none** of them is
  visible (`CountMatchingEntities` 0x180aa8f60: total > 0 and visible == 0). It is added only when **Show
  hidden** is checked or the row was selected before the rebuild. All its cells are then italic [D].
- **Grouping.** One row stands for one *record*. A record groups identical connections across the selected
  entities (handle lists at `+0x90/+0x98`, type `COutputConnectionRecord*` stored in the row's data) [D shape].

**Edit form.** A `QGroupBox` with a `QGridLayout`. Column minimum widths: col0 150, col1 250, col3 150.
Labels are `tr()` strings:

| row | col 0 | col 1 | col 2–3 |
|---|---|---|---|
| 0 | `My output named` | `CQEntityInputOutputCombo` outputs (`+0xa8`, mode 2) | output description `QLabel` (`+0xf8`), rows 0–1 × cols 2–3 |
| 1 | `Target entities named` | HBox: `CQEntityNameCombo` (`+0xb0`, stretch 1) + eyedropper `CQEntityPickButton` (`+0xb8`) + stretch | |
| 2 | 1 px line widget (`0x181332350`), hidden, cols 0–3 | | |
| 3 | `Via this input` | `CQEntityInputOutputCombo` inputs (`+0xc0`, mode 1) | input description `QLabel` (`+0x100`), cols 2–3 |
| 4 | `With a parameter override of` (QLabel kept at `+0xc8`) | HBox: `QLineEdit` (`+0xd0`, stretch 1) + eyedropper (`+0xd8`) + stretch | |
| 5 | `CQPulseParameterMapWidget` (`+0xe0`, command `Hammer_EntityIOParameterInfoCommand`), cols 0–3 | | |
| 6 | 1 px line widget, hidden, cols 0–3 | | |
| 7 | `After a delay in seconds of` | HBox: `QLineEdit` (`+0xe8`) + stretch + `QCheckBox("Fire once only")` (`+0xf0`) + stretch | |

- **Spacer.** A `QSpacerItem(1,1, MinimumExpanding, Minimum)` sits at row 0, col 2, spanning 8 rows.
- **Description labels.** Word wrap on, font pixel size **9**, alignment `0x21` (Left|Top). Minimum sizes:
  50×50 for the output label, 50×25 for the input label.
- **Eyedroppers.** Both use `eio_eyedropper.png`. They are checkable, NoFocus, and disabled while the widget
  has no document (`+0x78`). `OnObjectPicked` goes to `SetTargetnameByEntity` (target) or
  `SetParameterNameByEntity` (parameter).
- **Combo signals.** `currentIndexChanged` and `editTextChanged` both drive `UpdateColor()` on each combo. The
  commit signals are:
  - output combo `currentIndexChanged` → `SetCurrentOutputName()`;
  - target combo → `SetCurrentTargetName()`;
  - input combo → `SetCurrentInputName()`.
- **Edit signals.** Parameter: `textChanged` → `SetParameterValueDirty()`, `editingFinished` →
  `SetCurrentParameterValue()`. Delay: `textChanged` → `SetDelayValueDirty()`, `editingFinished` →
  `SetCurrentDelayValue()`. Fire once: `clicked` → `SetFireOnceFromUI()`.

**Bottom row** (QHBoxLayout). The buttons are command buttons (`0x18130b180`, style 2) bound to the
`EntityOutputWidget` bind target at `this+0x80`:

| caption | command | hash | key (keybindings.json) |
|---|---|---|---|
| Mark | SelectTargets | 0xbaf18ff6 | – |
| Add | CreateNew | 0xf5a62bd7 | Ctrl+N |
| Copy | Copy | 0x3d61888d | Ctrl+C |
| Paste | Paste | 0xa02f5c97 | Ctrl+V |
| Delete | Delete | 0xb6be6be2 | Del |
| *(stretch)* | | | |
| Insert logic_relay | MakeRelay | 0x50963130 | – |
| *(stretch)* | | | |
| `QGroupBox("")` → HBox: `QCheckBox("Show hidden")` (`+0x148`), `QCheckBox("as broken")` (`+0x150`) | | | |

### 4.2 Show hidden / as broken (D)

- **Storage.** Both are process-wide bools: Show hidden = `0x1824c9483`, as broken = `0x1824c9484`. They are
  shared by the output and input widgets. Each widget reads them at build time.
- **Click.** `OnShowHiddenClicked` (Outputs: metacall `0x18007b139`) stores both checkbox states into the
  globals and calls `vf 0x178` (refresh). The Inputs tab's slot (`0x18007aa02` / `0x18007abba`) stores only
  Show hidden.
- **Initial value and lifetime.** Both bytes lie in the zero-filled tail of `.data`: the section's raw size is
  0x216600 and these are at offset 0x31f483/4. So both start **false** at every launch. The only writers are the
  three metacall slots above; no settings or registry code reads or writes them (raw disp32 scan of `.text`).
  They are **not persisted**: they last for the process, are shared by every Outputs / Inputs widget, and reset
  when Hammer restarts (D).
- **Refresh** (code at `0x18020c51f`):
  - `ShowHidden.setChecked(g483)`;
  - **`AsBroken.setEnabled(g483)`**, so "as broken" works only while Show hidden is on;
  - `AsBroken.setChecked(g484)`.
- **Meaning of Show hidden.** Show rows whose targets are all hidden. Those rows are italic, §4.1.
- **Meaning of as broken.** The validity check (`IsRowValid` 0x1802130d0) passes `g484` as the
  "visible entities only" flag to:
  - `IsTargetResolvable` 0x180aab730;
  - `TargetHasInput` 0x180aaac50;
  - `FindEntitiesByName` 0x180aa9660, which with the flag skips entities whose `+0x370` (visibility) is 0.

  So with "as broken" on, a connection whose targets are all hidden gets the **broken** icon.

### 4.3 Edit-form behaviour (`UpdateEditForm` 0x18020e7c0, D)

**No selection.** Every form widget is disabled, and so are the Mark, Copy and Delete buttons. Fire once is
set tri-state. Texts are cleared.

**Filling.** The first selected connection fills every field. The combo edit text is set through
`setEditText`, and an empty pointer becomes `""`. The fields are:
- delay `"%.2f"`;
- param = the parameter string;
- Fire once checked iff `timesToFire != -1`.

Each further selected connection is compared field by field (output, target, input, parameter, delay text):
- **a field that differs shows `<multiple>` and is disabled (`setDisabled(true)`)**;
- Fire once becomes PartiallyChecked and disabled.

**Insert logic_relay** is enabled only when every selected row has the same output on one entity. Its tooltip
is then `Redirect the selected outputs through a new 'logic_relay' entity`; otherwise it is disabled with the
tooltip `Can only make a relay for outputs from a single output on a single entity`. Command:
ENTITIES.md §4 `Cmd_MakeRelay`.

**Descriptions.**
- The output label gets `BuildOutputDescription` (0x18020dea0): the FGD output description, plus `.` unless it
  already ends with `.`, then ` Data: a, b, …` from the output's `pulse_outparams` (`friendly_name` else
  `name`). The format is `%s%s %s`.
- The input label gets `GetCommonInputDescription` (`0x18020e190`, D). For every selected connection it
  resolves the target:
  - a special `!name` uses the source node, otherwise `0x1809885c0` finds the target entities by name;
  - it looks up the input on each target (`0x180988830`) and takes its description (`+0x30`);
  - when all of them agree it returns that text, and `""` as soon as two differ.

**Parameter area** (`UpdateParameterWidgets` `0x18020e4d0`, D). It first asks the `CQPulseParameterMapWidget`
(`+0xe0`) to rebuild for the current selection (`CQPulseParameterMapWidget::Rebuild` `0x180213a10`).

- **When the rebuild yields typed parameters:**
  - the "With a parameter override of" label, the line edit and its eyedropper are **hidden and disabled**;
  - the pulse widget and the two 1 px separator lines (rows 2 and 6) are **shown**;
  - the tab order becomes input combo → pulse widget → delay edit.
- **Otherwise:** the label, line edit and eyedropper are shown and enabled, the pulse widget and separators are
  hidden, and the line edit receives the parameter text (or `<multiple>`).
- **What the rebuild does** (`0x180213a10`, D shape, I semantics):
  - it builds a schema object **`CEditableIOParameterTable`** (`0x180ad0610`) from the parameter list of the
    target input's I/O type. These are the typed / pulse inputs (`pulse_inparams`, as in ENTITIES.md §4 relayed
    plugs);
  - it returns true when that list is non-empty;
  - the table is shown through an embedded property editor (factory `0x182737c38 vf 0x58`, flags 0x78f) on a
    `CHammerSessionPropertyDomain`, with root `outer_editable_parameter` (`0x1802137c0`);
  - edits write the connection's `m_paramMap` (ENTITIES.md §4.1).
- **Layout of `CQPulseParameterMapWidget`** (ctor inline in `0x18020a960`, D): a QWidget with a QVBoxLayout
  holding that property editor. A stealthy tool button **`Show KV3`** (`CQTabbedStyle_ToolButton_Stealthy`,
  icon `common/icon_question.png`, `0x1802135c7`) runs the bindable command
  `Hammer_EntityIOParameterInfoCommand` (`0x18021378a`). That shows the raw parameters (title `Raw Parameters`,
  text adds `\nOld Param: %s\nSingle Compat Param: %s`, `0x180214f23`) [D strings, I dialog form].
- **Parameter eyedropper** (`CQPulseSingleParameterCommandWidget::SetParameterByEntity`, `0x180213350`):
  picking an entity writes its targetname into a single typed parameter [D 2026-12-23]: the slot 0x18007b3c0 takes a
  CMapEntityIONode, its vf 0x7e0 targetname ("" when missing) as a KV3 string (0x1813e9810 / 0x1813f9210) and calls
  0x180ad2200(param, value), undo "Set '%s' to Value '%s'". The picker is hidden unless 0x180ad0360 (ctor 0x180213350):
  the parameter's kind (+0xa8) is 1, set by 0x18128e010 for a type outside 0…8, 0xb, 0xd, 0x12, 0x19 and by 0x180ad0620 /
  0x180acf480 when the targets' types differ. The widget itself needs an input with `pulse_inparams` on every target that has
  the input (0x180ad0620); no installed .fgd has the key, nor the class `point_pulse`, whose graph is the other source.
- **The eyedroppers' pick** (2026-12-05, [D], 20261112). `SetTargetnameByEntity` (0x180211440) and
  `SetParameterNameByEntity` (0x180211730) take only a `CMapEntityIONode` and write node vf 0x7e0
  (CMapGameDataNode::vf252 0x180829430: the `targetname` keyvalue, "" when missing) through
  0x1809a15b0 / 0x1809a11e0 on every selected connection, one undo (`Pick IO Target: %s` /
  `Pick IO Parameter: %s`), then set the combo / line edit text (also when no connection is selected) and
  rebuild. The pick itself (CToolPickEntity, class filter `CMapEntityIONode` from
  CQAttributeEditor_EntityPicker 0x1801a8470 → FUN_1801bcda0): FUN_1803653d0 walks from the clicked node up
  its parents to the first node of the class; the world (vf 0x100) and an entity whose GD class is unknown or has
  no `targetname` variable are not picked. FUN_180365960: a picked entity with an empty targetname opens the
  text dialog 0x1813198d0 (`Unnamed Entity Selected`, `The entity you picked does not have a targetname. Would
  you like to give it one?`); Cancel keeps the tool waiting; OK records `(Entity Picker) Assign entity name`,
  sets the name (vf253 0x1808295f0 → SetKeyValue `targetname`) and completes the pick with it. Port:
  `features/entities/pick-target.ts`, `entity-pick.ts` (test `pick-target.test.ts`). Checked in headless Edge: a
  mesh under an unnamed func_brush opens the dialog, Cancel keeps the tool, OK names it under that undo text and
  completes; a named one completes at once; a world mesh is not picked.

**Commits** (each is one undo over all selected connections of all selected entities, followed by a rebuild):

| slot | undo text | stored value |
|---|---|---|
| SetCurrentOutputName | `Set Output Name: %s` | combo text |
| SetCurrentTargetName | `Set Target Name: %s` | combo text |
| SetCurrentInputName | `Set Input Name: %s` | combo text |
| SetCurrentParameterValue (only if dirty) | `Set IO Parameter: %s` | line-edit text as it is [D 2026-12-23: QLineEdit::text → toUtf8 → 0x1809a11e0, which also empties the parameter map, also for the same text] |
| SetCurrentDelayValue (only if dirty, not while filling `+0x158`) | `Set IO Delay: %.2f` | **`V_atofloat32(text)`** (D) |
| SetFireOnceFromUI | `Set Times To Fire: %d` | **`checked ? 1 : -1`** (`isChecked*2-1`, D) |
| SetTargetnameByEntity (eyedropper) | `Pick IO Target: %s` | picked entity's targetname (vf 0x7e0) [D] |
| SetParameterNameByEntity (eyedropper) | `Pick IO Parameter: %s` | picked entity's targetname (vf 0x7e0) [D] |

**Combo contents** (`CQEntityInputOutputCombo` fill, `0x1801babd4…`, D shape):
- the combo is cleared;
- the first entity's I/O list is added (`0x1801bb010`);
- for every further entity, each item it lacks is removed (`vf 0x830` FindInput / `vf 0x840` FindOutput).

So "My output named" is the **intersection of the outputs of the selected source entities**, and "Via this
input" is the intersection of the inputs of these entities [D 2026-12-23, 0x180212890; port `io-combo.ts`]: for every
selected connection in turn the selected entities for `!self`, else those its target name matches, each once. Typed text stays allowed (editable smart combo). `UpdateColor` (0x1801ba8a0) colours the edit text by
whether it exactly matches an item (`findText`, MatchCaseSensitive) and by the item's `EntityIOPlugSource_t`
data [D 2026-12-23: no item Qt::red (static init 0x18004bae0), the class's own plugs (source 1) the palette's text
colour, relayed and user relay plugs (2, 3) Qt::darkYellow (0x18004bb00), which their list entries have too
(0x1801bb010)]. An empty entity set empties the list and leaves the colour the text got from the old items.

**Buttons.**
- **Add** (`Cmd_CreateNew` 0x18020c9c0, D):
  - per selected entity, one undo **`Add New Output`** and `AddConnection` of a default
    `EntityIOConnection_t`: all strings empty, `ioTargetType 7`, delay 0, **timesToFire -1**, a fresh serial;
  - then the new rows are selected, the table is rebuilt, and the **output combo gets focus**.
- **Delete** (0x18020cd20): undo **`Delete Output`**, `RemoveConnection` (0x180987e40) for each selected
  handle, rebuild, then select the row at the old position [D].
- **Copy** (0x18020cfe0): the selected connections are serialised by `EntityIOClipboard_SaveKV3Text`
  (0x180214a00) as **KV3 text** (encoding `text` 0x181e15100, format `generic` 0x181e153e8). The root table is
  `{ connections = [ … ] }`, each element in the KV3 form of ENTITIES.md §4.1 (sourceEntity, output,
  targetEntity, input, param, ioTargetType, delay, timesToFire, relayConnection, m_paramMap). It goes to the
  system clipboard with `QClipboard::setText` [D].
- **Paste** (0x18020d220):
  - the clipboard text (UTF-8) is parsed by `LoadKV3` (0x180214c20), reading `connections`. A parse failure
    calls `QApplication::beep()`;
  - otherwise, per selected entity, one undo **`Add New Output`** and `AddConnection` of every pasted
    connection, then a rebuild [D].
  - Missing members load as 0 / "" (ENTITIES.md §4.1).
- **Mark** (`Cmd_SelectTargets` 0x18020c910 → `MarkOutputTargets` 0x180212560, D):
  - no selected row → beep;
  - otherwise it gathers the entities named by the selected rows' targets. If any are found: undo **`Mark
    Output Targets`**, select them (replacing the selection), and emit a signal. If none:
    `QMessageBox::warning("No entities found", "No entities were found with that targetname.")`, OK.

### 4.4 Target-name styling (`EntityIO_GetTargetNameStyle` 0x1801bb520, D)

- **Use.** The Target Entity column and every `CQEntityNameCombo` (Name rows, "Target entities named").
- **Inputs.** It calls `CountMatchingEntities(name)`, which returns total matches, matches in another world
  (prefab), visible matches, a map-variable flag and a wildcard flag.
- **Start state.** Not bold, not italic, colour = style colour #6 = **rgb(182,182,183)**, empty tooltip.
- **Style colours.** `ToolsStyle_GetColor` (0x181308b80) indexes a 66-entry table of 16-byte QColors. It uses
  the style's own table (`style+0x130`) when the style's `__IsValveCQTabbedStyle` property is set, else the
  default table `0x182731e80`. The default table is built at static-init time by `ToolsStyle_InitColors`
  (`0x181308c40`, called from `0x180069750`), which fills three sets (`+0`, `+0x420`, `+0x840`). The getter
  reads set 0 (D). Values in set 0 (D, from the immediate QColor arguments):
  - #6 = (182,182,183), with (120,120,121) and (152,152,153) in sets 1 and 2;
  - #47 = **(191,119,59)**, an orange, with (158,104,59) in sets 1 and 2.

  The Valve tabbed style fills `style+0x130` from `core/tools/stylesheets/qtabbedstyle_colors.vsc` (Active colours
  in set 0; #6 is the `Text` entry, #47 `ToolButtonActiveBorder`): [D 2026-12-11]
  [I_CLOSED_G21_ENTITIES.md](I_CLOSED_G21_ENTITIES.md) §3c.
- **Rules.** Applied in order; *return* stops; tooltip lines are joined with `<br>`:

  1. FGD class name (`0x1806ab1e0` finds it): colour **rgb(147,112,219)**, bold, tooltip `This is a class name
     and will resolve to all entities of this class`. *return*.
  2. `!self` when the source may not target itself (ENTITIES.md §4, `EntityIO_IsSelfTargetAllowed`):
     **red** (Qt::red), tooltip = the caller's text or `!self not allowed in this context`. *return*.
  3. Any other special name (`!activator`, `!caller`, `!player`, `!game_mode`, or `!self` when allowed):
     **green** (Qt::green), tooltip `This is a proxy entity name that will be resolved to an actual entity at
     runtime`. *return*.
  4. 0 matches:
     - if it is a map-variable name: **darkCyan**, tooltip `Entity name is specified by map variable`, plus
       `Match using wild cards` when it has a wildcard;
     - otherwise **red**, tooltip `No matching entities`.

     *return*.
  5. More than 1 match: bold, style colour #47 = rgb(191,119,59), tooltip `Multiple matching entities (%i)`.
  6. Wildcard (`*`/`?`): **yellow**, tooltip `Match using wild cards`.
  7. Some matches in another world/prefab: **cyan**, tooltip `Some entities in prefabs`.
  8. No visible match: alpha **128**, italic, tooltip `Entity is hidden` (1 match) or `All matching entities are
     hidden` (more).

## 5. Inputs tab (`CQHammerEntityInputWidget`, `0x1802032e0`, D)

- **Table.** QVBoxLayout → `QTableWidget`, 7 columns, headers from `0x181e13c20`: `""`, **`Source`**,
  **`Output`**, **`My Input`**, `Parameter`, `Delay`, `Only Once`. Same header setup as Outputs (min section
  24, col 0 = 25 px Fixed). `cellDoubleClicked` → `OnTableCellDoubleClicked`.
- **Double-click = Mark, any column** (D). `qt_static_metacall` (`0x18007a9d0` / `0x18007ab30`) has these
  methods: 0 signal RequestPageChangeToOutput, 1 OnTableCellDoubleClicked, 2 OnShowHiddenClicked,
  3 MarkSelectedConnections.
  - Methods 1 and 3 both jump to **`MarkInputSources` (`0x1802037b0`)**, and the row and column are ignored.
  - That function selects the source entities of the selected rows (undo `Mark Input Sources`) and emits
    `RequestPageChangeToOutput` (activate at `0x180203a4f`).
  - The Outputs table's `ActivateAndSelectConnections` then shows its tab with those connections selected (§4) [D].
- **Rows.** Each row is a connection *from another entity* whose target resolves to the selected entity
  (record type `CInputConnectionRecord*`). Delay is `%.2f`, Only Once `Yes`/`No` (strings at `0x18020482f`),
  icons per ENTITIES.md §4 (`0x180203d80`) [D strings, I same rule as Outputs].
  [D 2026-12-11] The fill (0x180204760) lists a row whose source entity is hidden (+0x370 clear) only with Show
  hidden, every cell italic; no exception for selected rows ([I_CLOSED_G21_ENTITIES.md](I_CLOSED_G21_ENTITIES.md) item 3).
  [D 2026-12-11] The target's own records (vf 0x7f8 kind 2, procedural relay connections; a row with no source shows
  the record's source name) exist only for a relay point_pulse with asset-gamedata classes: none with base CS2 game
  data (item 3b). Only Once reads "No" only for timesToFire -1; Source is the source's targetname.
  [D 2026-12-11] Source styled by 0x1801bb520, Output in ToolsStyle colour 6 = QPalette::Text, Delay tier0 "%.2f" of
  the float, rows 18 px, records grouped per selected entity and matched by V_CompareNameWithWildcards(target, name),
  every column sorted on its text, default indicator section 0 descending (record order)
  ([I_CLOSED_G21_ENTITIES.md](I_CLOSED_G21_ENTITIES.md) §3c, with the entities of the prefabs' maps).
- **No edit form.** The bottom row is a `QPushButton("Mark")` (`MarkSelectedConnections()`, which selects the
  source entities under the undo label **`Mark Input Sources`**), a stretch, and `QCheckBox("Show hidden")`
  (the shared global `0x1824c9483`, `OnShowHiddenClicked`). There is no "as broken" here and no
  Add/Copy/Paste/Delete.
- **Shared code.** The base class `CQHammerEntityIOSharedBase` (ctor 0x180205ea0) holds the shared parts. The
  Entity I/O pane (`CQHammerEntityIOWidget` 0x1802058c0) re-emits `RequestPageChangeToInput/Output`.

## 6. Markup tab (`CQMapDocObjectMarkupWidget`, D build, I purpose)

- **Structure.** A `QWidget` (vtables `0x181e154c0`/`0x181e154d8`, `IMarkupAttributeEditorListener`
  `0x181e15688`) with a QVBoxLayout holding a `CQMarkupAttributeEditor` (0x80 bytes, ctor `0x1814c7e60`, a
  QScrollArea of `CQMarkupAttributeItemList` / `CQMarkupAttributeItem`).
- **What it edits.** The selected node's free-form **`markupAttributes`** KV3 table. [D 2026-12-11] The node is the
  current mode's selection set's vf13: element 0 of a CObjectSelectionSet (modes 0–2), none in the component,
  mixed and tile modes ([I_CLOSED_G21_ENTITIES.md](I_CLOSED_G21_ENTITIES.md) item 1). That table is saved and
  loaded for every CMapNode by `CMapNode::SaveMarkupAttributes` / `LoadMarkupAttributes` (0x1808568a0 /
  0x180856a40, DOCUMENT.md).
- **Saved form** [D 2026-12-21] (vf245 0x1808568b0 / vf246 0x180856a50, build 20261112): `markupAttributes =
  { m_Attributes: [ { m_Name, m_DataType, m_Data } ] }`, nothing when the list is empty. m_DataType is saved as its
  name (table 0x182207440: INVALID, STRING, BOOL, INTEGER, FLOAT, VECTOR2, VECTOR3, VECTOR4, COLOR, ANGLES) and read
  by 0x1813b4840 (names case-insensitively, an unknown name STRING, numbers truncated, null 0); m_Data is the KV3 value
  as it is. Port: `lib/vmap/markup.ts` (the earlier flat-scalar form was not Hammer's; files the browser saved in it
  load with no markup, as in Hammer).
- **Rows** (CQMarkupAttributeEditor 0x1814c7e70 → CQMarkupAttributeItemList; CQMarkupAttributeItem 0x1814c8040 = a
  CQMarkupAttributeWidget 0x1814c8a50 with flags 7 plus a Remove button shown when named). The list is rebuilt
  (0x1814ca160) as one row per entry plus an empty row. Widget: the name (editable combo, min width 120), a type
  combo (STRING … ANGLES, data = type, width 60), the type's CQSmartLineEdits (0x182218080: count and mode — STRING
  1 text, INTEGER 1 int, FLOAT 1 float, VECTOR2/3/4 2/3/4 float, ANGLES 3 float, BOOL / COLOR none), a False / True
  combo for BOOL (flag bit 4 clear), a colour button for COLOR; all but the name enabled only when named.
- **Edits** (CQMarkupAttributeItem 0x1814c9910 and the widget slots), each one undo record:
  - the empty row named: a name that is non-empty and not in the list (case-insensitive, 0x1813add90) adds
    {STRING, null} (`Add markup attribute`); else QApplication::beep;
  - a named row renamed: 0x1813ae9e0 under the same test (`Rename markup attribute`), else beep and the old name;
  - Remove (0x1813ae900, `Remove markup attribute`);
  - type combo 0x1814c9e40 → 0x1813b58f0 (a different type clears the data); line edits (editingFinished and the
    scrub tick) → 0x1814c9f70 → 0x1813b54c0 per edit (STRING text; INTEGER sscanf %i; FLOAT and vectors sscanf %f
    into a float, vectors as packed float arrays; COLOR %i bytes); bool combo → 0x1813b5920; colour button →
    0x1813b5990 (SetColor: 3 bytes when alpha is 255). Each change: 0x1814c9eb0 sets {type, data} by name as
    `Modify markup value`; a middle-button scrub opens one record (0x1814c98a0) for its ticks.
  - Shown text 0x1813b4b90: STRING the string, INTEGER %i, FLOAT / vectors %g, COLOR %i bytes; empty when the type is
    0 or the data null.
  Port: `features/entities/markup-value.ts`, `markup-edit.ts`, `components/MarkupRow.tsx` / `MarkupPage.tsx`. Open
  (UI only): the CQSmartLineEdit middle-button scrub in the numeric markup edits (int mode not reversed; float mode
  is `texture-projection/components/SmartLineEdit.tsx`), and the colour button's dialog (a browser colour input
  keeps the alpha).

---

## Browser port notes (what to build)

1. **Two hosts, one Properties page.** The docked Object Properties (dock or pane) shows *only* the
   Properties page. The pane's top-right "Properties" control is the pane-type selector, not a tab switch.
   The floating window is an 800×600 frame with tabs Properties | Outputs | Inputs | Markup (plus Tile Set
   tabs for tile objects).
   - Title: `Object Properties: <node description>` / `Object Properties: Multiple Objects`.
   - Esc and Alt+Enter hide it; Alt+Enter (selection tool) shows it.
2. **Properties page.**
   - `Class:` label (14 px) + editable class combo (14 px) listing every FGD class except base classes,
     sorted case-blind, point and solid together. Commit uses the combo *text*, one undo `Set Class to '%s'`.
   - Buttons with icon + text, elided when narrow: Add Key, Copy Keys, Paste Keys, stretch, Outputs, Inputs.
     - Add Key opens the "Add New Key" dialog (name; type String Property / Integer Attribute / Float
       Attribute), undo `Add new key '%s'`.
     - Copy Keys is the normal selection Copy.
     - Paste Keys makes each selected entity's keys an exact copy of the first clipboard entity's: class first
       (SetClass if it differs), every key copied, keys the source lacks removed. Undo `Paste Keys`.
     - Outputs / Inputs open the floating window at that tab.
3. **Property editor toolbar.**
   - `(Property Name Filter)` box: whitespace-split tokens; all tokens case-blind substrings of the display
     name, else the value, else the raw key (tokens ≥ 2 characters). Matching-reason tooltips as in §3.2.
   - Gear menu exactly as §3.1: Show Groups on by default, the others off.
   - Groups (§3.4): header rows take the `alternateBase` background with expander icons. The group comes from
     FGD `group` metadata, the flags key's long name, or `Transform` for origin/angles/scale. Ungrouped keys
     stay at top level. Group strings `a/b` nest; a leading `+` auto-expands; `name:label` sets the label.
   - Link icon column (§3.5): create link / break link / broken-link icon by `allow_linking` and link state.
     Linked rows are tinted orange (225,145,60) and edited with a variable picker.
   - Help pane (§3.6): a vertical splitter under the rows with a rich-text browser: `<h2>` class or key title,
     then the help text, for `Element.<class>` / `Attribute.<class>.<key>`.
4. **Name row.** Coloured entity-name combo + eyedropper ("Pick an entity from the view.") + yellow mark
   button ("Select and focus view on target entity.\nHold [Alt] to disable view change."). Apply the §4.4
   styling to the combo text.
5. **Outputs tab.**
   - Table columns `[icon] | My Output | Target Entity | Target Input | Parameter | Delay | Only Once`. Col 0 is
     25 px fixed. Default sort Delay ascending (numeric). Delay `%.2f`. Only Once `No` iff timesToFire == -1.
     Target cell styled per §4.4. Rows group identical connections across the selected entities.
   - Edit grid exactly as §4.1: label column ≥150, field ≥250. Descriptions at right in 9 px wrapped text; the
     output description gets the `.`/`Data:` suffix rule.
   - Multi-select: fields that differ show `<multiple>` and are disabled; Fire once becomes tri-state.
   - Commits per field with the undo texts in §4.3. Delay parses with atof. Fire once stores 1 / -1.
   - Buttons Mark / Add / Copy / Paste / Delete, Insert logic_relay (enabled only for one output on one
     entity), and a framed `Show hidden` + `as broken` pair. "as broken" is disabled unless Show hidden is on;
     both are global across tabs and widgets.
   - Keys Ctrl+N / Ctrl+C / Ctrl+V / Del.
   - Clipboard: KV3 text `{ connections = [ … ] }` on the system clipboard; beep on a bad paste. New rows:
     empty strings, delay 0, timesToFire -1, target type 7, focus moves to "My output named".
   - Combos: intersection of the I/O lists.
   - Double-click any cell = Mark: select the targets, then show their Inputs tab with these connections
     selected.
   - Typed / pulse inputs: hide the parameter line edit and show the parameter-map property editor with the
     "Show KV3" button between the two separator lines.
6. **Hidden handling.** A connection whose target matches only hidden entities is omitted unless Show hidden
   is on (then drawn italic). With "as broken" it also gets the broken icon. Both toggles start off at every
   launch and are not saved.
7. **Inputs tab.** The same 7-column table with `Source | Output | My Input`, the Mark button (undo `Mark Input
   Sources`) and Show hidden only. Read-only. Double-click any cell = Mark: select the sources, then show their
   Outputs tab.
   - Target text colours: default (182,182,183); several matches bold orange (191,119,59); the rest per §4.4.
   - Tile Set Properties / Materials tabs only when exactly one CMapTileSet is selected.
8. **Markup tab.** A key/value list editor over the node's `markupAttributes` table, with Add / Rename /
   Remove / Modify undo labels.

## Browser port status (2026-12-01)

Built in `web/src/features/entities/` and `web/src/features/entity-io/`, checked in the browser:

| part | where | notes |
|---|---|---|
| Docked Object Properties (dock widget; view slot in pane mode "Object Properties") | `ObjectProperties.tsx`, `PropertiesPage.tsx`, `Viewport.tsx` | Properties page only; in a view slot the "Properties" control is the slot's Pane Type button |
| Object Properties popup (TogglePropertiesPopup / ShowObjectProperties / HidePropertyWindow / ShowOutputsPopup / ShowInputsPopup) | `ObjectPropertiesWindow.tsx`, `entity-commands.ts` | 800×600, tabs Properties / Outputs / Inputs / Markup, status tab icons |
| Class combo, Add New Key, Copy / Paste Keys, class bar (Tie / Untie) | `ClassCombo.tsx`, `add-key-dialog.tsx`, `key-clipboard.ts`, `ClassBar.tsx`, `tie-to-entity.ts` | combo filtered by the selection's class types (ENTITIES.md §9.6) |
| Property tree: groups (`a/b`, `+`, `name:label`), filter tokens, gear menu, enabled / hidden rows, extra keys, flags rows, link icon, Name row picker + eyedropper + mark | `property-rows.ts`, `PropertyTree.tsx`, `PropertyOptionsMenu.tsx`, `EntityPicker.tsx`, `entity-pick.ts` | map-variable link icon shown, linking not modelled |
| Outputs tab: table, edit form, `<multiple>`, undo texts, KV3 clipboard, keys, Mark, Insert logic_relay, Show hidden / as broken, target styling, double-click | `OutputsPage.tsx`, `OutputForm.tsx`, `io-edit.ts`, `io-clipboard.ts`, `io-style.ts`, `output-widget.ts` | |
| Inputs tab, Entity I/O view pane | `InputsPage.tsx`, `EntityIoPane.tsx`, `io-rows.ts`, `io-status.ts` | |
| Markup tab | `MarkupPage.tsx`, `markup-edit.ts`, `lib/vmap/markup.ts` | saved in `nodeData.markupAttributes` |
| Map Properties popup (worldspawn Properties / Outputs / Inputs, Map Relays) | `MapPropertiesWindow.tsx`, `RelaysPage.tsx`, `world-entity.ts`, `lib/vmap/world.ts` | worldspawn lives in the document's `world`, undoable, saved to the world element |
| Entity Report | `EntityReportDialog.tsx`, `entity-report.ts` | CFilterString rules, 300 ms debounce |
| Connections load / save | `lib/vmap/connections.ts` | DmeConnectionData as Valve writes it |
| auto_apply_material on tied meshes | `auto-material.ts`, `MeshNode.tsx`, `sync-game.mjs` (flatMeta) | |
| Alt+Enter and every shared chord | `lib/keybind/bind-manager.ts` | HandleInputCode 0x18130f050: one drag-kind and one plain command per press, innermost target first; `drags: false` marks held execute-only commands |

Not built: the Pulse parameter-map widget (FGD inputs carry no typed parameters in fgd.json), the Tile Set tabs
(tile sets are not modelled), the
Entity Report's Animation Events (no model animation events in the browser) and its asset-type picker (a path
field stands in). Map variables: MAP_VARIABLES.md.

## Open

These stay open because the binaries cannot settle them statically.

- **Help text source and trigger.**
  - Settled: the help ids (`Element.<class>`, `Attribute.<class>.<key>`), the widget and the page HTML.
  - Open: whether helpsystem.dll falls back to the FGD class or key description when the context's
    `resource/toolhelp_<ctx>_<lang>.txt` has no entry, which is what the shipped pane shows.
  - Why: both sit behind the IHelpSystem vtable (`vf 0x78` / `0x80`, `HS:` CHelpSystem `0x180080b70`) and in
    data files. Settling them needs a full pass over helpsystem.dll's lookup path (not archived), or a run of
    the tools.
- **Help pane first-run height.** There is no explicit size: it depends on `CQHelpDisplayWidget::sizeHint`
  inside helpsystem.dll and on Qt layout at runtime.
- **Group header label font** (bold in the screenshot). It is drawn by the row's label widget, whose font
  setup was not located among CQPropRow's paths.
- **Mode 2 vs 1** in `CQEntityInputOutputCombo`, and the exact entity set for "Via this input" (all name
  matches vs first). The fill shape was read; the caller arguments were not.
