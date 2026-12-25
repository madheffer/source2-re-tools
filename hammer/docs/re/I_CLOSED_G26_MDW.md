# G26 [I] items, batch MDW: ModelDoc widgets and documents (2026-12-23)

Addresses are modeldoc_editor.dll 20261124 unless another module is named. Marker lines are at c34be689, under
`web/src/features/modeldoc/` (`nw/` = `components/node-widgets/`). After the audit items 4, 5, 7, 8a, 9 and 11 to 15 are closed, 3, 6 and 10
narrowed, 8b, 1 and 2 not closed.

## Closed

| # | marker | read | answer | port |
|---|---|---|---|---|
| 3 | `nw/Blend1DEditor.tsx:9`, `nw/Blend2DEditor.tsx:17` typing filter of the weight edits | 1D: 0x180147100, validator made at 0x180147768, slot 0x1800499a0. 2D: delegate 0x180149050 (setValidator 0x1801491f6), 0x180149210, 0x1801493a0 | 1D: the validator is made and never set, any text goes in, every editingFinished is a step, those of the rebuild too. 2D: 2 decimals, standard notation, the number format of Windows (the port has the English one) | `DoubleEdit.tsx`, `use-rebuild-focus.ts`, `WeightCellEdit.tsx`, `AnimCellEdit.tsx`, `qt-double-edit.ts` |
| 4 | `nw/ClothChainTable.tsx:8` Settings dialog | 0x180aad320, opened by 0x180ab2a00; tree 0x180aad830 / 0x180aadae0, edits 0x180ab2400 / 0x180ab04f0, drop 0x180ab4f30, 0x180ab4e10, help 0x180ab1ce0 | "show", the implicit value and "ui_order" per attribute. A drop only renumbers "ui_order"; the dragged row then leaves the tree, as in Valve's | `ClothChainSettingsDialog.tsx`, `cloth-chain-ui.ts` |
| 5 | same, Replace text | 0x180ab3c10, tier0 0x1801a25f0 | string cells of the selection, locked ones too; the selection stays as it was; no change, no step | `quick-replace-dialog.tsx`, `cloth-chain-ops.ts` |
| 6 (narrowed, see Audit) | same, presets | strip 0x180aae7e0, file 0x180ab1560 / 0x180aaf490, slots 0x180ab1980, 0x180ab3160, 0x180ab3290, 0x180ab20c0, apply 0x180aaf9c0 / 0x180aaf7b0 | one KV3 file with "joints" and "attrs". The browser keeps the same text in its local storage, not in the content folder: a file made in Hammer is not read. It saves on each change, Valve's when the last strip goes | `ClothPresetBar.tsx`, `cloth-chain-presets.ts` |
| 7 | same, Extract sub-ClothChain | 0x18014f5c0 (slot 0x12 of 0x180ab6f30), 0x1805de1b0, 0x1809c09c0 | the selected rows go to a new ClothChain under this one; lost parents become ""; no step of its own | `cloth-chain-ops.ts` |
| 8a | same, column widths | 0x180ab21a0, table 0x181aacd90 | a width is remembered per column for every table | `cloth-chain-ui.ts` |
| 9 | `nw/ClothChainAttrEditor.tsx:8` OnUiSettingsChanged | 0x18004b490 case 1, 0x180ab42d0, 0x180ab1a60, 0x180ab2e10 | with "Sync UI" an editor reads the shared settings (session +0xe38, saved as Cloth.clothChainUi) when it is made and writes them on a change; an open editor does not follow another | `cloth-chain-ui.ts`, `quietChange` in `modeldoc-history.ts` |
| 10 (narrowed, see Audit) | `nw/ClothNodeListEditor.tsx:10` outliner drop | 0x180152fd0, 0x180152e20, 0x1800f7cc0, 0x180152c10, 0x1805e5520, 0x1801516a0, flags 0x1800f3ef0 | a dropped cloth node is renamed to a node name of its bone and added; the list change joins the step before, the renames are "Add Nodes to list". Order: the selection order of Qt's QItemSelectionModel | `outliner-drag.ts`, `outliner-selection.ts`, `dropClothNodes` |
| 11 | `node-placement.ts:15` | 0x1805e0ce0, 0x1805e13c0, 0x1805dc550, 0x180034df0, 0x1805dbca0, 0x1805e3df0, 0x1805e5750, 0x1805e21d0, 0x1805ddf80 | a new node is appended, a removed one is swapped with the last, a move changes nothing | `node-order.ts`, kept up to date by the history |
| 12 | `props/prop-choices.ts:24` | as 11 | as 11 | as 11 |
| 13 | `preview/md-attachment-camera.ts:19` | as 11 | as 11 | as 11 |
| 14 | `node-rename-members.ts:50` | load 0x180617b80, insert 0x1806145f0 / 0x1806149f0 / 0x180614800, remove 0x180614bf0, growth 0x1800d6610, copies 0x180616320 / 0x1807a1a90, fixups 0x180615c10 / 0x1807a1430 | the table is a hash; the fixup walks it by slot, in a table sized for the names before the rename | `bone-hash.ts` |
| 15 | `props/surface-prop-items.ts:4` `hidden` | vphysics2 0x180072a80 (caller 0x180bd8e10 passes 0), 0x1800aa470, 0x180346600 | hidden entries are left out | `GET /surfaces` marks them (`tools/thumbsrv/SurfaceList.cs`); `surface-registry.ts` |

## Confirmed

None.

## Not closed

- **1, 2. `nw/Blend1DEditor.tsx:9`, `nw/Blend2DEditor.tsx:17` Match Frame Counts.** The command is ported
  (`match-frame-counts.ts`, `match-frame-dialog.ts`): FUN_180145550 with the names (vf 0x298: 0x180761490, 0x180764200, base
  0x180754360), the frames of an AnimFile (0x180632090, 0x180634e80, 0x180631d70, 0x1805919f0), the hold changes, the
  step "Match Frame Counts On %s(%s) Animations", the check after it and every box. The button is always enabled. Left: the frames and
  the rate come from the source .dmx / .fbx / .smd through IModelDocLoaderUtils (0x180632300), and the browser has no
  such loader. With a valid AnimFile the "Cannot Determine Frame Information" warning is what shows. `/modelanim` gives the
  compiled count, which has the slice and the holds in it, so it is not used.
  Two things Valve does and the port keeps: "Added %d frames to end hold" always prints 0 (0x180146b4c), and the table prints
  a removal as a negative number.
- **8b. `nw/ClothChainTable.tsx:8` cell messages.** 0x180ab48e0 asks the struct (vf 8, 0x1809bcd20). ClothChain is built from a
  copy (0x1806562a0) and ImportedCloth writes none, so those never show one. ClothSelfCollisionCluster is built from the node
  itself (0x1809bad80, 0x1809c0f70): the messages appear after the viewport helper's build, and that helper is not ported.
- Also open in `ClothChainTable.tsx`: Qt's smallest section width, moving a header, a double click on a divider.

## Fixed on the way

- `anim-file-ref.ts` `animFrames`: an additional file that does not load fails the whole (0x18063270d); it was skipped.

## Second check (2026-12-23, branch `i-items-g26-mdw-verify`)

A second reader read the functions again. "Run" means: Valve's Qt 5.15.2 DLLs, or the dll's own code, run in a script outside the game.
None of the UI changes was tried in a browser.

| # | verdict | what was found |
|---|---|---|
| 1, 2 | not closed, stated truly | The ported part of FUN_180145550 matches. Without frames the button shows the warning box of the dll's own branch and changes nothing. Closing it needs the source animation loader of modeldoc_utils (IModelDocLoaderUtils +0xe4 frames, +0xe0 rate), which is not read, and the content file in the browser. `web/src/lib/dmx` reads the .dmx container only |
| 3 | WRONG, fixed; one browser limit | See below |
| 4 | HOLDS, small fixes | The dragged row does leave the tree (Qt 0x180236610, 0x18022b5a0). Fixed: the next row, else the one before, becomes current (run); an edit that leaves the text as it is makes no step; a preset shows all rows again (0x180aaf9c0) and leaves the help page (0x180ab1ce0) |
| 5 | WRONG, fixed | The selection stays. 0x180ab3c10 selects the changed cells with the signals blocked, so the stored selection (+0x1048) is the old one, and the refresh selects that again (0x1801506b0, 0x180ab20a0, 0x180ab3410) |
| 6 | HOLDS, one part was missing | Return, blur and delete are right (run). Added: the combo fills up what is typed from the first match. The storage is a difference a user sees (row 6) |
| 7 | HOLDS | The order of the rows from 0x180ab1070 was not read |
| 8a | HOLDS | |
| 8b | not closed, stated truly | 0x180ab48e0, 0x1809bcd20, 0x1806562a0, 0x1809c0f70, 0x1809befa0 and 0x1809c40c0 read. That ImportedCloth has no messages was not read again |
| 9 | HOLDS | |
| 10 | drop HOLDS, order WRONG, fixed | Ctrl acts at the press, Ctrl+Shift always selects, Shift replaces only the last range, an empty press clears. 5,600 random steps against Qt: no difference. The order when one change selects several nodes follows pointers in Valve's and stays open (`syncSelection`). The Outliner's own drops (0x1800f8c90) are not ported, now marked in `OutlinerPane.tsx` |
| 11 to 13 | HOLDS | |
| 14 | WRONG, fixed | The fixup makes its table for the names before two became one; 6 of 40 renames of 25 names came out in another order. Insert, remove and copy are right (40 + 40 runs of the dll's code) |
| 15 | HOLDS | A string `hidden` goes through V_StringToBool, which is ported. The shared thumbsrv gives the marks only after a restart with this code |

Item 3:

- **Number format.** No module of the game sets a default locale, so the validator has QLocale(), the user's Windows format (run). The
  page cannot read that setting, so the port keeps the English one. This is a browser limit, not closed.
- **1D, Return.** The rebuild 0x180147100 hides the old widgets first (FUN_180155380). Qt passes the focus of a hidden widget on to the
  next, and each weight edit it leaves sends editingFinished, which is a step. Return in weight 0 of three gives four steps. The
  focus walk was run on the same widgets in a test window, not in Hammer. Ported: `use-rebuild-focus.ts`.
  Left out there: a menu undo that selects another node while the focus is still inside.
- **2D, keys (run).** Tab and Shift+Tab commit and open the next or previous cell, round the end; the head cell has no editor. Return
  commits once and closes. All three leave a text that is not acceptable open. Escape closes. Ported.
- **2D, text.** A text that gives the same float, or the same name in another case, makes no step and stays shown until the next
  rebuild (0x18014a9d0, 0x18014ab40, 0x18014acb0). Ported.
- The Outliner now takes the focus before its press, as Qt does. Before, a weight edit left by a click on another node committed
  to that node.

## Audit (2026-12-23)

**10 closed.** 3, 6 and 10 are narrowed:

- **6:** the presets live in the browser's storage, not in the content file Hammer reads and writes; a preset made in Hammer is not seen.
- **10:** the order of nodes that one change selects together is not Hammer's (`syncSelection`).
- **7 settled:** 0x180ab1070 puts the rows of the selected cells into a sorted list without repeats, so the new chain has them in
  ascending order, as `extractSubChain` does.
- **15** holds. The marks need the shared thumbsrv restarted with this code.

## Independent check (2026-12-24, branch `bugcheck-modeldoc`)

Read again: 5 (0x180ab3c10), 7 (0x18014f5c0, 0x180ab1070), 9 (0x180ab42d0, 0x180ab1a60, 0x180ab2e10), 10's drop (0x180152e20,
0x1801516a0, 0x180152c10), 11 to 13 (0x1805dc550, 0x1805e3df0, 0x1805e0ce0, 0x1805e13c0, 0x1805e5750), 14 (0x180615c10) and 15
(vphysics2 0x180072a80, 0x1800aa470): they hold. Not run in a browser.

- **4, fixed.** The functions are as stated, but the Settings dialog showed every attribute name blank and any filter text hid all
  rows: the display name was tested as a string while `kvRead` gives a typed value (`displayOf`).
- **The table, fixed.** A press on a selected cell dropped the other selected cells, so an edit never reached more than one
  (0x180ab2680 writes them all). An open editor now writes before the press elsewhere changes the selection.
- **10, fixed.** A rename in the list to a name it already has, or to none, changes nothing (0x180aec9b0).
- **14, fixed beside it.** A weight list entry whose name key is spelled in another case ("Bone") was dropped by a rename
  (FUN_180617b80 reads members without case).
- 3, 6 and 8a: the port's code only; the functions were not read again.

## Independent check, second part (2026-12-24, branch `bugcheck-modeldoc2`)

Read again in the binary: 3 (0x180147100, 0x180149050, 0x18014a9d0, 0x180761220, 0x180155380), 4's Settings edit (0x180ab04f0), 6 as narrowed
(0x180aae7e0, 0x180ab1560, 0x180ab1980, 0x180ab3160, 0x180aee170) and 8a (0x180ab21a0, 0x180ab3620): they hold. The cell writes 0x180ab2680 hold.
4, fixed in one point: a "min" or "max" that is no number is converted (0x180064ca0, 0x1809c6ae0), where the port ignored it.

- **The table's selection, fixed.** Shift started at the wrong cell and dropped earlier Ctrl ranges; drag, the arrow keys and the context menu were
  not Valve's (0x180aadd20, 0x180ab4840, 0x180ab3410; `use-chain-selection.ts`, `chain-cell-press.ts`).
- **Undo, fixed.** A selection made without a step (find results, preview right-click, Track Selection) joins the newest step, and a step without a
  selection leaves the selection alone (0x1805f6b40, 0x180bdaf30, 0x180bdbe50).
- **Weight lists and scale sets, fixed.** The save wrote a name key as the file had spelled it; Valve writes `bone` / `morph` and a missing weight as
  0 (0x1806175b0, 0x1807a2890).
- **Names, fixed.** Name lookups ignore case (0x1805e0b70, 0x18005a9e0), and a load gives the second of two equal names a free one
  (0x1805dbca0, 0x1805e1060).

Run in headless Edge on smoker.vmdl (497 nodes) with one made ClothChain, since no installed file has one: presses with Ctrl and Shift, drag,
arrow keys, one edit into three selected cells, the context menu, the Settings names (41, none blank), a selection without a step and its undo, a
bone rename with its weight lists. All as the functions say. Timings: docs/PERFORMANCE.md "ModelDoc docks".

## Third part (2026-12-24, branch `modeldoc-rest`)

What is still open in the rows above, after reading what answers it. None of the five closes.

- **1, 2 Match Frame Counts: read, open.** 0x180632300 (IModelDocLoaderUtils vf 0x58 loads the base file and each additional one; frames 0x18062bc00, rate
  0x18062bc10; another rate stops with "Cannot Merge: Frame Rate %d..."; the count is the largest of base and offset + frames), 0x180632090 (start at least 0,
  end -1 is frames - 1, "Invalid Start Frame %d > End Frame %d, Empty Animation", then the holds 0x180631d70 / 0x1805919f0; a framerate below 0 is the
  file's), modeldoc_utils 0x18007d59b (frames at least 1, rate an int of at least 1). Left: the count itself, which is in the source .dmx / .fbx / .smd; the
  browser reads no animation from those files.
- **6 presets: the file is known, open.** `clothchain_presets.txt` in one CONTENT search path: the list split at ";", its entry before the last when there are
  two or more (0x180ab1560), read with LoadKV3FromFile, written with SaveKV3ToFile when the last preset strip goes (0x180aaf490, "Cannot save %s: %s"). The
  browser stores the same KV3 text. The change that closes it: `web/server/src/api/routes/content.mjs` (the convert-export branches change that file) reads and
  writes this one name in that folder, and `cloth-chain-presets.ts` uses it instead of the local storage.
- **8b cell messages: open.** The texts are made while the ClothSelfCollisionCluster viewport helper is built (0x1809bad80, 0x1809c0f70); that helper is not ported.
- **10 order of nodes one change selects together: cannot be reproduced.** It is the slot order of a hash table keyed by node addresses, another one per run.
