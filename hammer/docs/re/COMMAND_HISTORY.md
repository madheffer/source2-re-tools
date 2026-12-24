# Command History pane

Reversed from hammer.dll **20261112** (Ghidra / ReVa) and toolframework2.dll **20261124** (the installed build; its
functions here are byte-identical in 20261112). The widgets are Qt 5.15.2 (Qt5Widgets.dll FileVersion), so what
the dll leaves to Qt was read from the qtbase v5.15.2 sources. Tags: [D] decompiled / read and ported as read;
[E] a browser extension or a decision for the browser, with the reason. Nothing in this pane is inferred.

The history itself, what records into it and how an entry replays are in REPEAT_COMMAND.md. This file is the dock.

Port (`web/src/`):
- `features/command-history/components/CommandHistory.tsx`: the widget, its tool bar and slots;
- `components/CommandTable.tsx`, `components/CommandRow.tsx`: CQCommandListWidget and one row;
- `components/QtToolButton.tsx`, `components/QtSpinBox.tsx`: the tool buttons and the Repeats spin box;
- `history-toolbar-layout.ts` (QToolBarLayout), `cell-layout.ts` (the item delegate), `table-scroll.ts`
  (ScrollPerItem), `spin-box.ts` (QSpinBox rules), `command-history-menu.ts` (vf31), `history-view-store.ts`
  (the widget's selection model and spin value), `command-history-icons.ts`, `hooks/use-qt-pixmap.ts`;
- `config/qt-font.ts`, `utils/qt-palette.ts`, `utils/qt-paint.ts`: the Qt font, palette and panel shading, shared
  with the other ported Qt widgets;
- `lib/qt/item-selection.ts`, `lib/qt/item-keys.ts`: QItemSelectionModel and QAbstractItemView / QTableView;
- `utils/qt-icon-modes.ts`: QCommonStyle::generatedIconPixmap;
- `features/edit/command-history.ts`: `deleteCommands`, `clearCommands`, `repeatCommands`, the refresh counter;
- `stores/editor/document-slice.ts`: `openUndoGroup` / `closeUndoGroup` (named undo groups);
- `features/workspace/workspace-api.ts`: where the dock comes back when shown;
- `tools/re/qt_font.py` → `data/qt-font/ms-shell-dlg-2-11.json`.

Tests: `features/command-history/command-history-pane.test.ts`, `features/edit/command-history-ops.test.ts`,
`lib/qt/item-selection.test.ts`, `lib/qt/item-keys.test.ts`, `utils/qt-icon-modes.test.ts`.

## 1. Dock and widget [D]

CQCommandHistoryDockWidget ctor **0x1801cc700**: title "Command History", objectName "CommandHistoryDockWidget"
(main window +0x5a8, UI.md). It makes a CQCommandHistoryWidget (0xa0 bytes, objectName "CommandHistoryWidget"):
+0x60 the session, +0x68 the tool bar, +0x70 the table, +0x78 the spin box, +0x80 / +0x88 / +0x90 the three
actions, +0x98 the row icon `game:tools/images/common/undo_list_item.png`.

It subscribes to the app's active-session event (FUN_180885d40()+8, callback **0x1801b3f60**), which re-subscribes
to the new session's +0xb8 for "EventCommandHistoryChanged_t" (**0x1801b3800**, handler LAB_1801b3fd0 → refresh).
Port: the refill key is `${active}:${cmdHistoryRev}` (session-slice `cmdHistoryRev` counts the event).

The default layout tabs it in front of Undo History and hides it (UI.md). Shown again from View > Toolbars or the
main window menu, Qt puts it back in its tab group as the first tab and keeps the group's current tab
(QDockAreaLayoutInfo::updateTabBar restores oldCurrentId): `showPane` adds it there, inactive.

## 2. Build, 0x1801b3a50 [D]

- QToolBar, icon size 16 x 16, in order: QAction "Clear All" (`common/remove.png`, slot ClearAllCommands(),
  disabled); a separator; "Repeat Commands Once" (`common/repeat.png`, RepeatSelectedCommandsOnce(), disabled);
  "Repeat Commands Multiple" (`common/repeat_multiple.png`, RepeatSelectedCommandsMultiple(), disabled);
  addWidget(QLabel "  Repeats: "); addWidget(QSpinBox) minimum 1, maximum 999, value 1.
- CQCommandListWidget (QTableWidget): 2 columns; vertical header hidden, minimum section 16; horizontal header
  minimum section 12, resize mode Fixed, section 0 = 12 px, hidden, default section 12, stretch last section;
  no grid; edit triggers none; itemSelectionChanged → slot 4. Selection mode and behaviour stay Qt's defaults for
  a QTableView: ExtendedSelection, SelectItems.
- QVBoxLayout, spacing 0, margins 0: the tool bar (stretch 0), the table (stretch 1).

## 3. Refresh, 0x1801b3fe0 [D]

QTableWidget::clear() (a model reset: no selection, no current index), setRowCount(0); for each non-null entry i:
insertRow, setRowHeight 16, an item in column 1 with text vf2 (`commandName`), the icon, flags 0x23
(selectable, enabled, user-checkable bit unused), Qt::UserRole = i. Then scrollToItem(last item,
PositionAtCenter). Clear All is enabled when the count > 0; with no session all three actions are disabled.
clear() drops the selection, so selectionChanged leaves the repeat actions disabled. A typed value that merges
into the newest entry (mergeTypedRecord) fires no event, so the row keeps its old name until the next refresh.

## 4. Slots, qt_metacall 0x180076850 [D]

- 0 RepeatSelectedCommandsOnce: the selected rows (**0x1801b4250**: selectedItems → UserRole ints ≥ 0,
  std::sort ascending). None selected: nothing (no undo group). Otherwise session +0x168 = 1;
  FUN_18086e570(GetActiveUndoHistory, document CSelection (+0x138 → +0x130), "Repeat commands"); vf1 of each entry
  in order, with **no vf3 (not repeatable) test**; FUN_18152b5e0; +0x168 = 0.
- 1 RepeatSelectedCommandsMultiple: the same with the spin value as the number of passes, all in the one group
  (and nothing when the value is < 1, which the spin box never allows).
- 2 DeleteSelectedCommands → **0x18014a7b0**(session, rows): destroys those entries (vf0(1)), compacts, fires
  the event.
- 3 ClearAllCommands → **0x18014a610**: destroys every entry, fires the event.
- 4 on itemSelectionChanged: the two repeat actions enabled iff selectedItems() is not empty (only column-1
  cells hold items, so a selection of column-0 cells alone leaves them disabled).

Event (**0x1801552e0**, EventCommandHistoryChanged_t) on session +0xb8 and (+0xb0)+8 when +0xb0 is set and +0x100
< 1. A byte scan of the session code finds +0x100 written only by the CHammerEditorSession ctor (0), so the event
always goes out.

Undo helpers: FUN_18086e570: if CUndoHistory::IsRecording, FUN_18152b630(history, desc) pushes the name when the
depth (+0x94) < 8 and opens a group (CUndoHistory::OpenGroup) only at depth 0, returning true then; on true it
records the state (RecordState of the CSelection) and posts desc to the status bar (FUN_18089c2e0(desc, 0)).
FUN_18152b5e0 pops one name if the depth is > 0 (it is called even when nothing was opened). Port:
`openUndoGroup(desc, selectionAux())` / `closeUndoGroup()`; while a group is open every record merges into it.

## 5. Context menu, CQCommandListWidget vf31 0x1801b4500 [D]

QMenu with "Clear All"; when itemAt(pos) is an item (column 1 of a row) also "Repeat Commands Once", "Repeat
Commands %1 Times" (%1 = the spin value) and "Delete Selected Commands", every action enabled; move(globalPos),
exec, then QAbstractScrollArea::contextMenuEvent (ignore). The right press before it selects per QAbstractItemView.
The popup does not take the focus widget (QApplicationPrivate::openPopup sends FocusOut with PopupFocusReason
only), so the view keeps drawing its focus rectangle while the menu is open and has the focus back after.

## 6. Look [D]

Style: CQSource2Style (toolframework2 vtable 0x1809966d0), a QProxyStyle over QStyleFactory "windows"
(QWindowsStyle). It overrides only pixelMetric 0x1805a68c0 (layout margins PM 78–81 → 2, spacing PM 82–83 → 5)
and subControlRect 0x1805a6de0 (CC_ComboBox / SC_ComboBoxEditField). No application stylesheet.
QT_QPA_PLATFORM is "windows:nowmpointer" (toolframework2), so Qt's dark-mode style stays off and
SH_EtchDisabledText is on.

Font: toolframework2 **0x18052a700** (called from 0x1800478d3): without the command-line switch hashed 0xf57528b6
(MurmurHash2, seed 0x31415926, the same hash that gives "-tools" 0x0bc4f1a2; the switch's name is not in any
binary) it sets QApplication::setFont(QApplication::font() with point size 8.25). QApplication::font() is Qt 5's
systemDefaultFont, the stock DEFAULT_GUI_FONT's "MS Shell Dlg" renamed "MS Shell Dlg 2" (GDI maps it to Tahoma).
8.25 pt at 96 dpi is 11 px. (With the switch: the NONCLIENTMETRICS message font's face at 8 · message pt / 9.)
`tools/re/qt_font.py` asks GDI for that font as Qt's Windows engine does: ascent 11, descent 2 (height 13) and
each character's hinted advance.

Palette: `core/tools/stylesheets/qtabbedstyle_colors.vsc` (toolframework2 0x18052c5b0 → 0x18052c240):
Window 54, Base 38/38/39, Button 73, Light 110, Midlight 91, Dark 42, Mid 58, Shadow 0, Text 182/182/183,
Highlight 79/82/89, HighlightedText 255. [E] The pane draws each role with the browser theme colour that plays
the same part (`utils/qt-palette.ts`), as every ported pane does; Inactive and Active groups are the same there.

Geometry (QWindowsStyle → QCommonStyle, Qt 5.15.2):
- Tool bar: margins PM_ToolBarItemMargin 1 + PM_ToolBarFrameWidth 1 = 2, spacing PM_ToolBarItemSpacing 0, no
  handle (not in a QMainWindow), CE_ToolBar draws nothing. Height 22 + 4 = 26.
- Tool button (autoRaise, Qt::NoFocus): icon + (7, 6) = 23 x 22; the icon centred in the button less
  PM_DefaultFrameWidth 2 (at 3, 3). Hovered: qDrawShadePanel raised (Light / Dark, line 1) filled with Button;
  pressed over it: sunken (Dark / Light), the icon moved by PM_ButtonShift (1, 1); disabled: no panel, the icon in
  QIcon::Disabled mode. Triggers on the release over it.
- Separator: PM_ToolBarSeparatorExtent 6; a Dark line at x + 3 and a Light line at x + 4 from 2 px below the top to
  2 px above the bottom.
- Label: its text's advance (53) x the row; text AlignLeft | AlignVCenter.
- Spin box: advance of "999 " (the longer of "1 " and "999 ") + 2 + 16 + 2 · PM_SpinBoxFrameWidth 2 = 43; height
  max(13, 14) + 2 + 4 = 20, centred in the row (y 3). Frame: qDrawWinPanel sunken with Midlight taken as Button,
  filled with Base. Buttons 16 x 8 at (w − 18, 2) and (w − 18, 10), qDrawWinButton with Button / Light swapped;
  arrows (PE_IndicatorSpinUp / Down) a 3 px base and 1 px tip in ButtonText, (+1, +1) when sunken, etched (a Light
  copy at (+1, +1)) in Disabled ButtonText when that step is disabled. The line edit: frameless, from x 2 to the
  buttons, text 2 px in, vertically centred ((16 − 13 + 1) / 2).
- Extension (when the items do not fit): QToolBarLayout::layoutActions keeps items while they fit, always the
  first; when one does not fit and there were more than one, the previous goes too if the 12 px extension would
  not fit after it. The extension (PM_ToolBarExtensionExtent 12) sits at right − 2 − 12 + 2, the row's height;
  a popup menu of the hidden actions (a hidden separator included, the label and spin box never); disabled when
  only widget actions are hidden. Its icon is Qt's toolbar-ext-h (8 x 5).
- Table: a 2 px sunken qDrawWinPanel frame round the Base viewport; rows 16; column 0 12 px, column 1 the rest.
- Cell (QStyledItemDelegate, CE_ItemViewItem, showDecorationSelected false): decoration 16 + 2 · 3 wide, the icon
  centred (x 3); text rectangle from x 22, (advance + 6) x 13, bounded by the cell, vertically centred (y 1); text
  drawn 3 px in, ElideRight. Selected: Highlight fills only the text rectangle, text in HighlightedText, icon in
  QIcon::Selected mode; an empty column-0 cell has a 0-wide text rectangle and shows nothing. Focus (the current
  index of the focused view): PE_FrameFocusRect (always drawn: CE_ItemViewItem sets State_KeyboardFocusChange)
  round the text rectangle, Dense4Pattern inverted (every other pixel, not the top-left one), colour = each
  channel of the background (Highlight if selected, else Window) ^ 0xff, clipped to the cell (column 0: its left
  edge only).
- Icon modes (QCommonStyle::generatedIconPixmap): Disabled maps each pixel's qGray through a black → Disabled
  Window → white table shifted by Window's intensity; Selected draws Normal Highlight at 30 % with SourceAtop.

## 7. Behaviour from Qt [D]

- Selection (QItemSelectionModel, QAbstractItemView::mousePress/Move/ReleaseEvent, extendedSelectionCommand):
  click selects the cell alone; Ctrl toggles (a Ctrl drag selects or deselects by the pressed cell's state);
  Shift selects the rectangle from currentSelectionStartIndex and replaces the previous Shift range; a press on a
  selected cell waits for the release; a right press on a selected cell keeps the selection, with Shift / Ctrl it
  changes nothing; a press below the rows clears. A drag selects from the pressed cell to the one under the
  pointer and moves the current index; off the cells nothing changes. A double click's second press on the pressed
  cell is not a press. Every cell of the model (column 0 too) is a selectable index.
- Delayed scroll: after a press on a cell, doubleClickInterval + 100 ms later the cell scrolls into view if it is
  still current. Drag scroll: within autoScrollMargin 16 of the top / bottom, every 50 ms, a count of rows growing
  by one per tick up to a page, then the drag selection again.
- Keys (QAbstractItemView::keyPressEvent, QTableView::moveCursor): arrows, Home / End (Ctrl: first / last row),
  PageUp / PageDown (rowAt a viewport away), Tab / Shift+Tab (tabKeyNavigation: wrap through the cells), Space,
  Ctrl+A, Ctrl+C (the current index's text to the clipboard; the event goes on); Shift extends, Ctrl moves the
  current index only (SH_ItemView_MovementWithoutUpdatingSelection). Printable text: keyboardSearch
  (MatchStartsWith | MatchWrap from the row after the current one, the typed text kept for
  KeyboardInputInterval 400 ms; a run of one repeated letter starts a row later). A key the view does not take goes
  on to the parent widgets; Tab that moves nothing moves the focus. Focus not given by the mouse with no current
  index makes (0, 0) current.
- Scrolling: ScrollPerItem (SH_ItemView_ScrollMode), so the scroll bar counts rows and the top is a row's top;
  scrollTo EnsureVisible / PositionAtCenter as QTableView::scrollTo; the wheel moves wheelScrollLines 3 rows a notch.
- Spin box (QAbstractSpinBox / QSpinBox): a press on a button steps at once, after
  SH_SpinBox_ClickAutoRepeatThreshold 500 ms again and then every SH_SpinBox_ClickAutoRepeatRate 150 ms; Up / Down
  (Ctrl x 10, SH_SpinBox_StepModifier) and PageUp / PageDown (10); a held key: its first auto-repeat starts the same
  timer at keyboardAutoRepeatRate; wheel notches step (WheelFocus); every step selects the text; the validator
  refuses a keystroke that makes the text Invalid (above 999, not a number), keeps Intermediate (empty, 0) and
  takes Acceptable at once (keyboard tracking); Enter interprets, selects all and goes on; focus out interprets;
  a text that is not acceptable goes back to the value (CorrectToPreviousValue).

## 8. Browser decisions [E]

- Icons: the four images and Qt's extension arrow are redrawn as vectors on the images' shapes and colours (HD
  remake, `command-history-icons.ts`), so they stay sharp at any pixel ratio; Disabled / Selected modes are made
  from them by Qt's algorithm at the screen's ratio.
- Colours: the theme mapping above.
- Scroll bar: the browser's own, as in every pane; its scrolling lands on rows (ScrollPerItem), the wheel is Qt's.
- Text: drawn by the browser in the same font; every width and position comes from GDI's advances.
- The spin box's text is a browser `<input>` for its caret and selection, as every ported line edit.
- Windows settings the browser cannot read take Windows' defaults: GetDoubleClickTime 500 ms, keyboard speed 31
  (Qt: 1000 / 31 = 32 ms). A DOM wheel event's pixels are converted at 100 px a notch (120 units), what Chromium
  reports for one notch at Windows' default 3 lines.
- Dock sizes are dockview's (a group is at least 100 px wide); Qt's minimum size hints are not enforced.

## 9. What uses the pane and is not ported yet

The pane lists and replays whatever the history holds, so these show up in it once they land (REPEAT_COMMAND.md
§8 has the details):
- the flagged commands with no browser handler yet (§8.6): each records itself, and appears as a row, as soon as
  it is registered;
- local per-component application and helper type 5 (§8.2): repeated face / edge moves apply in one frame;
- surface-snap translate drags (§8.3), selection conversion kinds 1–3 (§8.4), the texture-lock bits and the
  record's second frame (§8.5);
- Nudge with Shift's clone arming (§8.8);
- one listener per session (§8.9): the browser records into the active session only.
Elsewhere in the workspace: a dock other than this one shown from the menus floats instead of going back to its
last place (`showPane` knows only this dock's and the Cordons dock's homes, CORDON_EDITOR.md); the Perf Stats dock is
not ported.

## 10. Addresses

hammer.dll, 20261112 → 20261124: 0x1801cc700, 0x1801b3a50, 0x1801b3fe0, 0x180076850, 0x1801b4500, 0x1801b4250,
0x1801b3f60, 0x1801b3800, 0x18014a7b0, 0x18014a610, 0x1801552e0 are the same in both; 0x18086e570 → 0x18086e560,
0x18152b630 → 0x18152b620, 0x18152b5e0 → 0x18152b5d0 (fnmap.py, all byte-identical).
toolframework2.dll: 0x18052a700, 0x1800478d3, 0x18052c5b0, 0x18052c240, 0x1805a68c0, 0x1805a6de0 are the same in
20261112 and 20261124.
