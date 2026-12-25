# Open maps and session switching (CBaseEditorApp / CHammerApp, CHammerEditorSession, CQSessionCycleWidget)

Reversed from hammer.dll **20261112** (Ghidra "hammer" project, ReVa :8081); the 20261124 address follows in
brackets where it differs (functions in 0x1814xxxxx sit 0x10 lower in 20261124, those in 0x1801xxxxx at the same
address; checked against the 20261124 binding descriptors in `docs/data/bindings.json`). [D] = decompiled,
[browser] = the browser has it another way, [E] = an extension, [O] = open. Names:
`tools/re/names/manual_sessions.json` (Activate / Deactivate / OnActiveEditorSessionChanged / DestroyEditorSession are
in `manual_app.json`). Port: `web/src/features/session-switch/`, `web/src/features/sessions/sessions.ts`,
`web/src/stores/editor/session-gate.ts`. Open: none. Browser choices: §8.

## 1. Objects [D]

- `CBaseEditorApp` (g_pHammerApp, base 0x18677f400): `+0x50` active session, `+0x58` the open sessions in **open
  order** (CUtlVector), `+0x1b8` / `+0x1b0` / `+0x1c8` the **navigation history** (data / count / cursor),
  `+0x2c0` the undo-enabled flag (word, the app ctor 0x180122f50 writes 1), `+0x2d8` / `+0x2e0` the **activation
  list** (most recently activated last), `+0x238` the session bind proxy.
- One `CHammerEditorSession` per open map, each with its own CToolManager (+0x120: active tool, manipulation mode
  +0x64), CManipulatorManager (+0x128), CMapViewMgr (+0x130: views, layout, cameras; the selection mode at +0x10 of
  it), CMapDoc (+0x138 → +0x10: nodes, selection, undo histories, worlds, the work plane doc+0xda8, cordons
  doc+0x6e0), and its own session window (a CQHammerSplitterFrame in an MDI subwindow).
- Global (the app's or g_HammerSettings): grid and snap settings, the view toggles, the clipboard, Recent Files, the
  undo flag, key bindings.

## 2. SetActiveEditorSession and the three orders [D]

`SetActiveEditorSession(app, s, bNoHistory, bRaise)` 0x181484170 [0x181484160]: with bRaise the session window is
shown and raised; asserts `s` is in +0x58; if `s` is not already active: `+0x50 = s`; unless bNoHistory the history
is cut after the cursor (FUN_180153060), `s` appended and the cursor put on it; then vf 0xf0
`OnActiveEditorSessionChanged(old, new)` 0x180126000: `old->Deactivate()`, the app's bind proxy (+0x238) points at
the new session (+0x58), `new->Activate()`, the new session leaves the activation list and is appended
(AddToTail), `+0x2bc = +0x2a0`.

| caller | bNoHistory, bRaise |
|---|---|
| NewDocument 0x1814813d0, OpenFileInternal (3 calls) | 0, — |
| CQHammerMainWnd subWindowActivated slot (qt_static_metacall 0x180078c50 case 1, when FUN_181482f10 allows) | 0, 0 |
| a press in another session's view (CMapView 0x1801793f0) | 0, 1 |
| the close path (§6) | 0, 0 |
| the cycle widget's closeEvent 0x18148f7b0 | 0, 1 |
| ActivateNextEditorSession 0x181480180 [0x181480170] / ActivatePreviousEditorSession 0x1814801c0 [0x1814801b0] | 1, — |

ActivateNext / ActivatePrevious (HammerApp, no default keys) walk the history: next when `cursor < count − 1`
(cursor + 1), previous when `cursor > 0` (cursor − 1), then SetActiveEditorSession(history[cursor], bNoHistory 1).

## 3. Deactivate / Activate: what a switch keeps per session [D]

- `Deactivate` 0x180137890: unregisters the tool bind proxy; the active tool (toolmgr +0x38[+0x60]) gets vf 0xb8
  (vf23, EndCurrentOperation) and `+0x94 = 0`; EventActiveToolChange / EventManipulationModeChange go out; the
  session's floating widget +0x208 is hidden. **The tool stays the session's active tool.**
- `Activate` 0x180137350: the active tool gets flag `|0x10`, vf 0x178 (vf47 Invalidate), vf 0xa8 (vf21 Activate) and
  `+0x94 = 1`; the events; `FUN_1808786a0(doc, app+0x2c0)` passes the app's undo flag to every history of the
  document (CUndoHistory::SetEnabled 0x18152b760; disabling destroys the stored groups); "Updating References" when
  assets changed while it was inactive; its bind targets are registered.
- So per session: document (nodes, selection, components, quick hide, selection sets, visibility, undo / redo,
  command history, cordons, world), views (layout, view types and modes, cameras, active view), tool manager
  (active tool, manipulation mode, selection mode), work plane, instance edit, nav state. Global: grid, snap,
  toggles, clipboard, MRU, undo flag.
- Port: `sessions.ts` parks the document in the session record (as before) and the session layer
  (`session-switch.ts`, `session-frame.ts`) parks the frame (layout, views, active view, selection and manipulation
  mode, the tool, each view's camera) by session key; the work plane, prefab edit, nav and spray stores were
  already keyed by session. `undoToggle` now starts **true** (it used to start false) and each activation applies
  it (`underUndoFlag`). Deactivate's vf23 and Activate's vf21 run alone, and every tool's store is kept per map (§3.1).

### 3.1 The tools' slots [D 2026-12-23]; ported 2026-12-24

A tool has four slots: vf21 (0xa8) Activate, vf22 (0xb0) before it, vf23 (0xb8) end, vf24 (0xc0) after it. A tool change
runs all four; a **session switch runs vf23 of the outgoing session's tool and vf47 + vf21 of the incoming one's, never
vf22 or vf24**. The undo records and the commit or drop of a mesh tool's work are in vf22 / vf24, so a switch adds no
record and commits nothing. Every session has its own tool manager and tool objects: what a tool holds stays with its
session. The manipulators are cleared too (0x18090b150, 0x18090b3d0). Base (CBaseTool): all four empty (0x180070df0).

| tool (vtable) | vf21 | vf22 | vf23 | vf24 |
|---|---|---|---|---|
| Selection 0x181e3f240 | 0x18039b3f0 | | 0x18039b470 | |
| Face 0x181e3cff8 | 0x18037bb70 | | 0x18037bb90 (quad slice back to 1 / 1) | |
| Edge 0x181e3b578 | 0x1800b1d60 | | 0x18036a530 → 0x1800b1f20 | |
| Vertex 0x181e3da60 | 0x1800b1d60 | | 0x1800b1f20 | |
| Block 0x181e32a30 | 0x1802d35a0 (hint text, box cleared) | | 0x1802d3770 (→ 0x1802d49b0 when a box is drawn) | |
| Clipper 0x181e33548 | 0x1802e0c90 | 0x1802e0a50 | 0x1800d0e10 (drag state only) | 0x1802e0d10 |
| Texture Projection 0x181e3ffb0 | 0x1803bc2a0 | | 0x1803bc300 | |
| Pick Entity 0x181e3ab88 | | | 0x180365320 | |
| Painting 0x181e395f0 | 0x18034be20 | | 0x18034c1d0 | |
| Work Plane 0x181e40d88 | 0x1803c9dc0 | | 0x1803c9e30 | |
| Mesh Displacement 0x181e33b28 | 0x1802e9f40 | | 0x1802ea0a0 | |
| Asset Spray 0x181e31e90 | 0x1802cbbf0 | | 0x1802cbe30 (+0x128 = 0) | |
| Mirror 0x181e38aa0 | | 0x180340aa0 | 0x180340bc0 (0x180341110, drag reset) | |
| Edge Cut 0x181e35c10 | 0x180316320 | | 0x180316360 | |
| Edge Arc 0x181e35558 | 0x18030fbf0 | | 0x18030fe60 | |
| Bridge 0x181e33138 | 0x1802d99a0 | 0x1802d9a70 | 0x1802d9d50 | 0x1802d9bd0 |
| Bevel 0x181e32298 | 0x1802cee40 | 0x1802cefa0 | 0x1802cf240 | 0x1802cf100 |
| Face Bevel 0x181e36598 | 0x18032aac0 | 0x18032ac20 | 0x18032afd0 | 0x18032ad80 |
| Nav Mesh Polyclip 0x181e39280 | 0x1803431c0 | | 0x180343820 | |
| Pivot Picker 0x181e3af60 | 0x1803668a0 | | 0x180366990 | |
| Fast Texture 0x181e36c78 | 0x18032fa40 | 0x18032f5a0 | 0x18032fad0 | |
| Physics 0x181e37a90 | 0x18035e1e0 | | 0x18035e5b0 | |
| Path 0x181e374a0 | 0x18035a2c0 | | 0x18035a560 | |
| Vertex Normal Paint 0x181e40938 | 0x1803c7be0 | | 0x1803c7be0 | |
| Static Overlay 0x181e3f900 | 0x1803ae960 | | 0x1803aefa0 | |
| Thicken 0x181e404d8 | 0x1803bedb0 | 0x1803bef10 | 0x1803bf1c0 | 0x1803bf080 |
| Mesh Projection 0x181e38550 | 0x18033cc90 | 0x18033cdb0 | 0x18033d000 | 0x18033ced0 |
| Locator 0x181e370d8 | 0x180335760 | | 0x180335910 | |
| Dota Tile 0x181e34f18 | 0x1802f28f0 | | 0x1802f2cc0 | |

Entity, Polygon and Nav Place Walkable have none of the four. The port (`features/session-switch/session-tools.ts`): a switch
parks every tool store under its map's key and puts the incoming map's back; Clipper, Mirror, Fast Texture and Static Overlay
run their vf23 and vf21 apart, and the tool changes by a quiet write (`quietToolWrite`), so no undo record and no commit.
The tools without vf22 / vf24 use the store's tool change, which runs exactly vf23 and vf21.

Bridge, Bevel, Face Bevel, Thicken and Mesh Projection do so too since g27-all was merged (`session-mesh-tools.test.ts`).

## 4. The cycle widget: NextSession / PreviousSession [D]

Bindings (`docs/data/keybindings.json`): HammerApp/NextSession `Ctrl+Tab`, PreviousSession `Ctrl+Shift+Tab` →
0x181480660 [0x181480650] (arg 1 / 0); context **SessionCycleWidget** (descriptors 0x18148ab70 [0x18148ab60]):
KeepActive `Ctrl` (modifier, slots 0x40 and 0x1c0 → 0x18148c4c0 [0x18148c4b0]), NextSession / PreviousSession
`Ctrl+Tab` / `Ctrl+Shift+Tab` → 0x18148c560 [0x18148c550] (arg 1 / 0).

- CmdPress 0x181480660: `new CQSessionCycleWidget(active ? active->vf0xb0() : 0, app)` (0xa0 bytes), then
  `Show(w, app+0x50, dir)`.
- ctor 0x18148b490: a QFrame with window flags 0x80b (Qt::Tool | FramelessWindowHint), WA_DeleteOnClose, frame style
  Box, line width 1; a bind target; a QVBoxLayout with a bold (weight 0x4b) "Active Sessions:" label (AlignHCenter),
  an inner QVBoxLayout (stretch 1), a stretch and a bottom QLabel; selected (+0x98) = 0.
- Show 0x18148bb30: nothing without a parent (no active session); selected = active; the list (0x18148d580: one
  QPushButton per session of +0x58 in **open order**, icon `game:tools/images/common/document.png`, clicked →
  CloseAndSetActiveSession(index)); then `selected = list[(i + dir·2 − 1 + n) % n]`; Refresh; 400 × 300, moved to
  `parent->mapToGlobal(((w − 400)/2, (h − 300)/2))`; show, raise, activateWindow, setFocus; a repeating 100 ms QTimer
  → 0x18148c4c0.
- Refresh 0x18148f380: each button `GetBaseFilename(path)` (no folder, no extension) + `" *"` when modified; the
  selected one bold (75), the others 50; the bottom label the selected session's path, or "(No Active Session)".
- 0x18148c560 (the widget's Next / Previous): the same step from the selected entry, Refresh; nothing is activated.
- 0x18148c4c0 (KeepActive and the timer): `!IsModifierActive(0)` (0x1813069d0) → unregister, close().
- CloseAndSetActiveSession 0x18148c510: selected = list[index], unregister, close(). event 0x18148f7f0: QEvent 0x19
  (WindowDeactivate) → unregister, close(). closeEvent 0x18148f7b0: `SetActiveEditorSession(app, selected, 0, 1)`
  (every close activates the selected entry, so Ctrl up on the first entry after the active one is a plain
  "go to the next session").
- Port: `session-cycle.ts` (store, step, timer, close), `components/SessionCycleWidget.tsx` (ui kit look: Box frame,
  bold centred title, buttons with HIcon document.png, bottom label; `data-bind-target="SessionCycleWidget"` so the
  focus chain has the widget first; blur = WindowDeactivate), `session-switch-commands.ts`. The session's "path" is
  its file name in the browser [browser]. Ctrl+Tab reaches the page only in fullscreen with Keyboard Lock
  (FullscreenButton) [browser].

## 5. Several maps, one set of views: the session layer (port) [browser]

Hammer gives each session its own window and render views. The browser has one set of view canvases (they are never
remounted, docs/PERFORMANCE.md "View modes and layouts"), so every view draws **one scene per open map**
(`SessionScenes.tsx` → `SessionScene.tsx`):

- Each session's objects sit under a THREE group that is in the view's scene only while the session is active
  (picks, `cullNodes`, passes and the render see the active map alone). Its batches, materials, element cache,
  geometry and CS2 programs stay alive while it is hidden.
- The session's components read the editor store through the session's **gate** (`stores/editor/session-gate.ts`,
  `GateContext`): live while active (it forwards the store's writes), frozen at the state the session was left in
  while hidden: no selector runs and nothing re-renders. `useHammer` is wrapped (`gatedHook`), and
  `useNodeSelector` / `sharedSelector` read the gate (shared values per gate). Tool stores read by `Scene.tsx` go
  through `useGated`. Outside the session scenes (panels, menus) `LIVE_GATE` is the plain store.
- Engine textures made from a map's entities (the probe atlas, the environment map cubes) are kept per open map
  (`materials/session-textures.ts`), freed when it closes; a view binds those of the map it shows.
- The R3F store the session's components see (`fiber-scope.ts`) skips their frame callbacks while hidden (no
  particle simulation, no second SelectionOutlinePass render, no label moves) and gives them their own DOM layer
  (`events.connected`, hidden with the session) for drei `Html` labels and EntityNames' canvas. The static-overlay
  batches go under the session's group (`SessionRootContext`), not the view's scene.
- A switch (`activateSession`): end the outgoing tool operation and park its frame (`leave`), freeze its gate on the
  current state, park its document, thaw the incoming gate, one store write with the incoming document + frame +
  undo flag, restore its cameras and tool, record history / activation order (`enter`). The node-subscription
  dispatcher ignores the switch write: the incoming readers last saw that same document.
- A session's scene is built in a view the first time the session is active while the view exists (a new map's
  load) and dropped when the session closes.

## 6. Closing a session [D]

Close path 0x1814804c0 [0x1814804b0] (FileClose 0x181481410 → it; also the MDI tab's close button and Close All):
guard +0x1a3; app vf 0x160 (true); session vf 0xa8 → **QueryClose** vf1 0x18149ad30: not modified → may close;
modified (its map or a prefab map it references, INSTANCES_OVERLAYS.md §7) → the session window is shown normal, raised and activated (subWindowActivated makes it the active
session), then "Save changes?" `<br>The file:<pre>"%1"</pre>has unsaved changes. Save them?` Yes / No / Cancel
(default Yes): Yes saves (FUN_181483e40), Cancel refuses, No closes. If the closing session is active, vf 0x168
0x180125fc0 picks **the last activation-list entry other than it** and SetActiveEditorSession(next, 0, 0) runs
first; then it leaves +0x58, every history entry of it goes (0x181483b50: the cursor steps back once per removed
entry at or before it), DestroyEditorSession vf 0xe8 0x180125df0 hides its widgets, drops it from the activation
list and closes the Build Map dialog if it was for it; its file goes into Recent Files unless another open session
has the same path. Window ▸ Close All = QMdiArea::closeAllSubWindows: each subwindow is asked in turn; a refused
one stays open. Port: `file-commands.ts` (`closeSession`, `fileClose`), `sessions.ts` (`removeSession`),
`close-all.ts`, SessionPane's tab close.

## 7. Window menu [D]

`docs/data/ui_layout.json` "Window": Tabbed Mode, Cascade, Tile, Close All, one checkable action per subwindow
(`&%1 %2`: 1-based index and the window title, the current one checked, → ActivateSubWindow → §2), Windows....
The window title is FUN_18149a810(session, &s, 1): `V_UnqualifiedFileName` + `" [ READ ONLY ]"` + version-control
tags + `" *"` while modified (vf11: its map or a prefab map it references, `prefab-modified.ts`) (+ `" --> <prefab>.vmap"` while a prefab is edited in place). Port:
`components/WindowMenuSessions.tsx`, `session-title.ts`, menu-state (Close All enabled with sessions; the browser's
MDI area is always tabbed, so Tabbed Mode stays checked and Cascade / Tile / Windows... are disabled [browser]).

## 8. Browser choices

1. One set of views shows every session (§5); Hammer has one window per session. A slot whose view type differs
   between two sessions remounts its canvas on the switch (the `<Canvas key={type}>` rule); new sessions get the
   default frame, so this happens only after the user changed a slot's type in one session.
2. The cycle widget's bottom label and the Window menu show the file name, not a full path (§4).
3. Tabbed Mode / Cascade / Tile / Windows... disabled (§7).

## 9. Cost (cache_zoo + train_zoo + smartprop_zoo, headless Edge, own dev server)

`web/scripts/perf-sessions.mjs` (docs/PERFORMANCE.md "Session switches"); time from the call to the second frame.

| op | cost | note |
|---|---|---|
| switch, 2 maps (cache_zoo ↔ train_zoo), 24 runs | p50 71 ms, p95 123 ms, max 126 ms (quiet); p95 175 ms with other Edges running | was p95 1,980 ms before the fixes (PERFORMANCE.md) |
| switch, 3 maps (+ smartprop_zoo), 24 runs | p50 101 ms, p95 171 ms, max 182 ms | ancient_zoo does not fit next to train_zoo in a 4 GB JS heap |
| Ctrl+Tab / Ctrl+Shift+Tab, widget step | one small store write | the widget lists names only |
| Ctrl up / click in the widget | one switch | |
| close a hidden session | its scenes unmount (dispose) | no switch |
| close the active session | one switch, then the unmount | |
| open a map | a load (exempt) | its scenes are built in every mounted view |
| memory per open map | its own load footprint (JS heap after GC: 0.2 → 1.0 GB cache_zoo → 3.9 GB + train_zoo → 4.3 GB + smartprop_zoo, dev build) | the session layer adds one frozen state sharing the document's arrays |

Port map: `stores/editor/session-gate.ts` (gates, `gatedHook`, `useGated`), `stores/editor/node-subscriptions.ts`
(gated per-node / shared selectors, switch writes wake nobody), `features/sessions/sessions.ts` (park / enter,
`activateSession`, `addSession`, `removeSession`, switch hooks), `features/sessions/file-commands.ts` (`closeSession`,
QueryClose), `features/session-switch/` (`session-order.ts`, `session-switch.ts`, `session-frame.ts`,
`session-cycle.ts`, `session-title.ts`, `close-all.ts`, `fiber-scope.ts`, `session-root.ts`,
`session-switch-commands.ts`, components `SessionScenes`, `SessionScene`, `SessionCycleWidget`,
`WindowMenuSessions`), `features/materials/components/LoadScreen.tsx` (a switch is not a load).
