# Cordons dock (CQCordonEditor / CQCordonTreeWidget)

hammer.dll 20261112 (Ghidra/ReVa), every item [D] (read in the decompile) unless marked. Port:
`web/src/features/cordons/` — `cordon-order.ts` (CCordonMgr list), `cordon-tree.ts` (fill, item looks, rows),
`cordon-editor-model.ts` (state + listeners), `cordon-editor-actions.ts` (slots and events that change the document),
`components/CordonEditor.tsx` (the dock).

## 1. Construction

- `CQHammerMainWnd::SetupUi` (vf48 0x1801cd120) makes the dock "Cordons" (objectName `CordonEditorDockWidget`) at
  start-up, shown or not. Default layout 0x1801ce450: `tabifyDockWidget(Auto Vis Groups, Cordons)`, then hidden
  (browser: `HOMES.cordons = { group: ['autoVis'], index: 1 }`, opened from Window / the dock menu).
- `CQCordonEditor` UI 0x1801b51d0: QVBoxLayout; QToolBar (icon size 16 x 16) with three CQBindableCommandActions on
  HammerEditorSession: Toggle Cordoning (`ToggleCordoning`, checkable, toggle_enable_cordoning.png), Set Cordons
  Visible (`ToggleCordonsVisible`, checkable, toggle_show_cordons.png), Create New Cordon (`NewCordon`,
  new_cordon.png). The tree: dragEnabled, DragDropMode 3 (DragDrop), viewport accepts drops, drop indicator shown,
  edit triggers 4 (EditKeyPressed: F2 only), one column, header hidden, `itemChanged` → slot 2. Then
  `SetSession(0)` and an EventActiveSessionChange_t listener.

## 2. Session and events

- SetSession 0x1801b5620 (stub 0x1801b5610): with a document the actions are enabled and the toggles take
  IsCordoning 0x180a6e2f0 / AreCordonsVisible 0x180a6e2d0; cordon listeners registered (0x1801b4e60); the info map
  cleared (0x1801b7e30) and filled (§3); refresh with every item expanded 0x1801b7150(tree, 1); selection sync
  0x1801b7680. Without one: actions disabled, tree cleared.
- EventCordoningEnabledChange 0x1801b5bd0 / EventCordonsVisibleChange 0x1801b5be0 → the toggles' check marks.
- EventCordonChange 0x1801b5bf0: type 2 (CMapCordon::vf193 0x180aa7a00, visibility state) or 3 (transform / resize)
  → refresh 0x1801b7150(tree, 0); 0 (AddCordon 0x180a6e5d0; CMapCordon::SetParent vf63 0x180aa7a50, sent even when
  the parent stays) and 1 (RemoveCordon 0x180a6eb70) → fill again (no current item, all expanded).
- EventMapNodeRenamed 0x1801b5c20: a CMapCordon only → refresh.
- EventSelectionChange 0x1801b5c60 → 0x1801b7680: an item is selected iff its node is in the selection's object list
  (0x18089fd20).

The browser derives the visibility state (+0x370) from the store, so it refreshes when one of its inputs changes
(visibility rows, quick hide, Show All, view filters, cordoning, cordons visible, an edit of a node in the tree).

## 3. The tree

- CCordonMgr list (doc +0x6e0; count 0x1802c3810, GetCordon 0x180a6e2c0): AddCordon appends if absent (called from
  CMapCordon::OnAddedToDocument vf71 0x180aa7750), RemoveCordon erases (vf72 0x180aa79a0). A load attaches in
  pre-order (CMapDoc_AttachLoadedNodes 0x18088c530, FUN_180864a30 / f00) = the browser's node array order.
- Fill 0x1801b6740, info 0x1801b6600, items 0x1801b6be0, item refresh 0x1801b6e30: see the header of
  `cordon-tree.ts` (cordon list / group list per info, top list, IsGroup vf 0x118 vs IsA CMapGroup vf 0x770, flags
  0x3f / 0x37, "(unnamed)" in italics, icons cordoneditor_icon_group / _cordon, check state 2 / 1 / 0 from +0x370 and
  0x180885fc0(doc, node, 3)).
- [D] A group list entry that is not a CMapGroup (a cordon under a prefab / instance / deformer / tile object / iso
  surface below a group) is null; 0x1801b6be0 finds no info for it (FUN_1801b81b0 → -1), recurses with a null info and
  writes info +0x40: Hammer crashes. The crash is not ported (user decision 2026-12-12: Hammer crashes are avoided, never
  ported; output stays 1:1): that entry gets no row, the rest of the tree is Hammer's. The dock writes nothing for it.

## 4. Slots and view overrides

qt_metacall vf2 0x180077050 → 0x180076e20: 0 RenameCurrentItem (editItem(currentItem)), 1 DeleteCurrentItem,
2 itemChanged → 0x1801b6330.

- itemChanged 0x1801b6330 (ignored while refreshing, tree +0x30, or column ≠ 0): text ≠ node name → undo "Rename From
  Cordon Editor", SetName (vf 0xf8), item refresh (puts the check state back). Then check ≠ stored (+0x48) → undo
  "Set Visibility From Cordon Editor"; checked: CMapDoc 0x180891410(doc, p, 3, show) for the node and each parent up,
  then the node again; else 0x180891410(doc, node, 1, hide); refresh. 0x180891410 → the node's world (0x180865260) →
  CVisibilityMgr 0x180b76510 (show clears, hide sets; a changed row updates the subtree, 0x180894e00). So the check
  box of an unnamed item renames it "(unnamed)" and leaves visibility alone.
- DeleteCurrentItem: undo "Delete From Cordon Editor" (no selection state), MarkElement, 0x180880d70 →
  CMapDoc_RemoveNode(doc, node, 3): subtree, and bit 2 removes an emptied parent that is a group no instance targets
  or a solid entity, upwards. DetachNode 0x180887ef0 → 0x1808a2520 → each selection set's vf9 (object set
  0x1801dd940): the matching members, in set order, through the set op 0x1801e15e0 mode 3.
- selectionCommand vf84 0x1801b74d0: always NoUpdate; on a release (event type 3) over an item: mode 1; left button
  with Shift 2, else Ctrl 3; undo "Select From Cordon Editor" (selection doc +0x120); 0x180890cb0 → 0x1808a2f10.
  QAbstractItemView::mouseReleaseEvent runs it before the delegate's check toggle, so a check box click also selects.
- dragMoveEvent vf35 0x1801b7940: source this tree; target 0x1801b77e0: the item's node if its info is a group, else
  its parent's (an info must exist), kept only if IsA CMapGroup; accepted as Copy with Ctrl else Move; otherwise
  ignored.
- dropEvent vf37 0x1801b79d0: source this tree; moves the current item's node; the target's parents walked: the node
  itself → QApplication::beep, nothing else; undo "Reparent From Cordon Editor", MarkElement, SetParent(target, or
  CMapNode_GetParentWorld). A drag needs a pressed item and a non-empty selectedIndexes() (QAbstractItemView).
- contextMenuEvent vf31 0x1801b7bb0: needs a current item; "Rename '%1'" (raw name) → slot 0, "Delete" → slot 1, at
  the event's global position.

QApplication::beep is Qt's Windows platform beep (MessageBeep(MB_OK), the user's system sound), which a page cannot
call: the shared `beep()` (entity-io/io-clipboard.ts) is silent by decision (no substitute sound) and says in code that
Hammer plays a sound there.

## 5. Performance

The dock's listener does work in proportion to what changed: the CCordonMgr list patches from the edit trail
(`cordon-order.ts`), refill only on a cordon list or cordon parent change, item looks keep their identity when
unchanged and rows are memoized. Create New Cordon now appends with `appendNodes` (it used `edit()`).

cache_zoo (1 542 nodes) with five cordons, one in a map group, dock shown; dev server, headless Edge, 25 runs after 6
warm-up runs, from the call to the second animation frame, no profiler; two runs, before and after the move trail and
the Undo History rows (`docs/PERFORMANCE.md` "Reparents and the undo list"):

| op | p95 before | p95 after (two runs) |
| --- | --- | --- |
| check box toggle | 33.6 | 33.4 / 33.3 |
| rename | 40.8 | 33.0 / 33.3 |
| reparent (drop) | 55.8 | 36.5 / 35.9 |
| delete + undo (two ops) | 38.8 | 40.2 / 39.1 |
| select (release) | 42.8 | 43.3 / 43.9 |
| baseline: a mesh moved (no cordon code) | 48.0 | 36.0 / 34.2 |
| baseline: a plain select (no undo record) | 33.5 | 33.7 / 33.8 |

Those were measured with CS2, a slicer and Fusion 360 running. On a quiet machine (CS2 closed, CPU ~11 % idle),
same harness, two runs, p95 to the second frame (two 60 Hz frames are ~33 ms; `work` = the op's own synchronous work):

| op | run 1 | run 2 | work p95 (run 2) |
| --- | --- | --- | --- |
| select click (replace) | 33.2 | 33.7 | 14.5 |
| select, every other click Shift-add | 33.3 | 33.4 | 22.6 |
| check box toggle | 33.2 | 33.3 | 3.5 |
| rename | 33.3 | 33.4 | 13.4 |
| reparent (drop) | 35.5 | 34.8 | 18.3 |
| delete + undo (two ops) | 37.1 | 36.7 | 12.7 |
| baseline: a mesh moved | 33.9 | 33.4 | 13.3 |
| baseline: a plain select | 33.4 | 33.4 | 14.3 |

The dock's own code is 0.1–2.3 ms of each op (sampling profile).
