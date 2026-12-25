# Stand-ins closed after the G20 [I] rounds (2026-12-11)

These were left inside items closed earlier the same day (I_CLOSED_G20_SELECTION.md, I_CLOSED_G20_MAIN.md). Each line gives
the doc, the item, the addresses (hammer.dll 20261112), the port change, the test and the cost. Cost: cache_zoo (1542 nodes),
own dev server :5196, headless Edge through tools/edge/edge-slot.mjs, 1600x1000, 26 runs (the first 4 dropped). "To frame"
means the op to the second rAF; an idle frame is 33.3 ms.

1. **SAVED_CAMERAS §9: the fov on view attach and detach** (was a stand-in: three's vertical fov was 70 at mount, and
   detaching gave the previous fov back).
   - What Hammer does: CMapView 0x18016dcc0 (and its all-views inline 0x1801831a0) sets the fov from view +0xdc, else
     from the FOV setting (+0xc8 0x1824c9538, loader 0x180848e30 default 90) clamped to [5, 170], then calls
     SetPerspective 0x1814229b0. The fov is horizontal (0x180c33240), and the resize 0x181422e20 keeps it.
   - Callers: SetActiveView 0x180182270 (every view, on every call), SetViewType via 0x180171b90, Undo / Redo
     (CmdCb6_UndoRedo 0x18013eec0 → 0x1801831a0(mgr, 1)), AlignCameraToSelection 0x18014c150 (writes +0xdc first; it
     converts VerticalFOV with FUN_180c34470), GotoCoords 0x18013f310, FUN_180182520 and SnapCameraToTargetUnderMouse
     0x180172e60.
   - Detach: FUN_180172490(view, 0) does not touch the camera.
   - The follow FUN_180178160 passes the camera's own fov to the target's vf4. A saved camera overwrites it only when
     its own fov is not 0.
   - The +0xa8 time clamp has no effect here: CSavedCameraFrustumHelper's vf0 / vf1 / vf2 are 0x1800c60c0 (return 0.0)
     and its vf4 0x180a66e70 never reads the time.
   - Port: `viewport/view-perspective.ts` (`ViewCtl.hfov`, the per-slot `viewFov` = +0xdc, setPerspective / syncFov),
     `viewport/activate-view.ts` (every setActiveView call site), and `view-attach.ts` (the follow sets hfov, detach
     leaves it). Also changed: ViewController (mount, resize, settings path), camera-frame, AlignCameraToSelection,
     session-frame (per-session hfov and +0xdc), and `edit/undo-redo.ts`.
   - Test: `view-attach.test.ts`.
   - Cost: SetActiveView with a fov to reset, own p95 0.6 / max 0.6 ms, to frame p95 50 / max 50.1 ms. Same view
     again: own p95 0.1 ms. Attach to a fov-40 camera, to frame p95 33.8 / max 33.9 ms. Detach + SetActiveView, to
     frame p95 34.5 / max 36.5 ms. Steady follow: 0 ms.
   - Out of scope: the window's attach bar, a separate Qt widget.
2. **APP.md slot 34 / POLYGON_TOOL: vf34 FinishCurrentOperation** (was a stand-in: only 3 of the 11 overrides were
   registered, and undo / redo did not call it).
   - The 11 overrides, read from slot 34 of every CTool* vtable:
     - 0x1802cf2e0: Bevel, Bridge, FaceBevel and Thicken. Finish: back to the previous tool.
     - 0x1802d60b0: Block. Unless vf17 (no block), and only when a view has +0x80 set, create the box with a record.
     - 0x1802e0ed0: Clipper, FinishClip.
     - 0x18030ffe0: EdgeArc, Finish.
     - 0x1803163b0: EdgeCut, the same as Finish 0x180321eb0(1).
     - 0x18032fba0: FastTexture, Finish.
     - 0x18035a860: Path. +0x3b8 = 0.
     - 0x1802ead40: MeshProjection, DropTool.
     - Mirror, Polygon and TextureProjection were already registered.
   - The undo path: CEditScopeStack (an IUndoable) vf1 CopyFrom 0x180932950 → 0x180931ee0. It reaches 0x180887990 when
     the restored stack drops an entry. PopAndApply 0x18152bcb0 holds +0x8c = 1, so IsRecording is false and the
     tool's edit takes no undo record.
   - Port: the registrations in each tool's *-commands.ts, `block-tool.ts` finishOperation, and `edit/undo-redo.ts`
     (scopeDrops, the finish with history off, carryUnrecorded).
   - Tests: `tools/finish-operation.test.ts`, `edit/undo-redo.test.ts`.
   - Cost: Undo own p95 1.5 / max 1.7 ms, against 1.2 / 1.9 for the store's doUndo alone. Undo to frame p95 34.2 /
     max 38.6 ms, against 34.0 / 34.4. Redo own p95 1.3 ms. The scope test and the vf34 dispatch are < 0.05 ms.
   - Not settled from hammer.dll: the order in which PopAndApply restores its undoables, so whether the tool's edit
     or the record wins on a node both touch. The port lets the record win; the tool's changes to other nodes are
     kept. Only instance / prefab scopes are on the browser's stack.
3. **I_CLOSED_G20_MAIN "Read but not fixed": the point helper pick quad in ortho views** (was [O]).
   - Camera +0x44 is the 2D scale (device px per unit). Writers: SetOrtho 0x181422890 and SetScale 0x181422f90 (both
     set +0x78 = +0x3c / +0x44) and SetPerspective 0x1814229b0 (+0x44 = 1, +0x78 = +0x3c). The resize 0x181422e20
     (+0x3c width, +0x40 height) keeps the ratio. Reader: the getter 0x181422420.
   - So 0x18141eb70's step 2 / (k·+0x78) is 2 / width in both projections, and the pick quad is device pixels at any
     zoom.
   - The port's `point-handle.ts` pointHit already tests in Hammer px in every view, so there is no runtime change.
     Only the comment changed.
   - Test: `point-handle.test.ts`. No cost.

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- Not checked: 1, 2, 3.

## Independent check, 2026-12-24 (second reader)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted).

- Not checked: 1, 2, 3.

## Independent check, 2026-12-24 (third pass, the rest)

This replaces the "Not checked" lines above.

- 1: the rule holds (0x18016dcc0, 0x1801831a0, 0x1814229b0, 0x181422e20, 0x180172490, 0x180171b90). **Fixed**: SAVED_CAMERAS §9 said
  no caller passes the 0x100 flag that zeroes +0xdc. The flags of the listed call sites of both functions were read: the settings events registered in
  0x18012d0e0 pass it (handlers 0x18013e940..0x18013eb00). So after Align Camera To Selection on a camera with its own fov, a new
  grid size, angle snap, view distance or overlay toggle puts the view back on the FOV setting; the port kept the camera's fov.
  New viewport/view-settings-events.ts (also the tool change, 0x1800cf720 flags 0); its test fails without the registration. Not ported: the
  same reset in the maps of the other open sessions (session-frame.ts `cams[i].viewFov`, changed on other branches), and the plain
  pass after a property edit (0x180158550), which shows only right after a detach.
- 2: holds (0x1802cf2e0, 0x1802d60b0, 0x1802e0ed0, 0x18030ffe0, 0x1803163b0, 0x180321eb0, 0x18032fba0, 0x18035a860, 0x1802ead40; chain
  0x180932950, 0x180931ee0 to line 145, 0x180887990, 0x180163590). "Not settled" is half settled: 0x18152bcb0 applies the group's
  undoables from the last marked to the first. So the tool's edit wins only on a node marked after the scope stack; the mark order
  of the records that open a scope was not read.
- 3: holds (0x181422890, 0x181422f90, 0x181422420, 0x18141eb70 whole).

The pass after a property edit (0x180158550) is read, not ported: see I_CLOSED_G44_OLD_ROWS.md.
