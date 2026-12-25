# [I] items closed by the G20 selection / cameras agent (2026-12-11)

One line per item: doc, item, addresses, port change, test, cost. Cost: cache_zoo (1542 nodes), own dev server :5194,
headless Edge through tools/edge/edge-slot.mjs, 1600x1000, 26 to 30 runs; "to frame" = op to the second rAF, idle 33.3.

1. SAVED_CAMERAS §9 view attach: per-render follow FUN_180178160 from CreateViewRenderPipeline 0x180184810 (target
   CMapView vf17 0x180172630, vf4 GetViewTransform, FUN_1814a70f0 / FUN_1814229b0, fov 0 kept per 0x180a66e70, gone →
   0x180178bc0). Port: view-attach.ts followViewAttach per frame instead of a store subscription. Test
   view-attach.test.ts. Own p95 1.7 / max 2.2 ms (steady follow p95 0), to frame p95 47.7 / max 49.1.
2. SAVED_CAMERAS §9 + UI.md "Active view frame": view manager +0x168 = focused Saved Cameras panels (FUN_1802420f0,
   0x18023f940, 0x18023e15d; lambda FUN_180242d00), only reader the HUD screen step 0x18016b520 (0x18016b5c5) drawing
   the red frame on the designated view. Port: camera-panel-focus.ts, view-slice camPanelFocus / frameView,
   active-frame.ts drawsFrame. Test active-frame.test.ts. Own p95 1.1 / max 1.4 ms, to frame p95 37.1 / max 39.
3. POLYGON_TOOL port notes + APP.md slot 34: vf34 FinishCurrentOperation's caller chain CMapDocSession vf3
   0x180163590 ← 0x180887990 ← edit scope stack apply 0x180931ee0 (entries dropped). Port: tools/finish-operation.ts,
   registered by polygon / mirror / texture projection, called on instance deactivate and prefab exit. Test
   polygon-tool.test.ts "vf34 FinishCurrentOperation". Dispatch < 0.01 ms.
4. APP.md CBindableCamera vf4 GetBindFlags 0x1814a5010: bit meaning (1 2D, 2 3D, 4 active, 8 not active, masks from
   descriptor 0x1814a1aa0); active = +0x12 drag or +0x28 Think moved (0x1814a6ebb / 0x1814a6ec8), only in 3D. Port:
   views.ts cameraBindFlags (Think's moved flag kept, 2D never active), camera-hud.ts uses it. Test
   camera-bind-flags.test.ts. Call < 0.01 ms.
5. TRANSFORM_PINS port notes "Commands as gestures" (+ the stale +0x3c8 / FUN_18092e0c0 / vf3 line): pin follow
   0x180b45d30 runs from CMapNode::OnTransformChanged 0x180851510 on every SetOrigin / SetAngles / SetScales. Port:
   every transform path writes through editNodesPinned (already so; doc was stale). Test pin-edit.test.ts. One-shot
   pinned write own p95 2.3 / max 2.4 ms, to frame p95 50.4 / max 54.6.

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- 5: the follow from OnTransformChanged holds (0x180851510, 0x180b45d30); **fixed**: the end of the gesture's edit scope
  runs the pins again (0x180934600). Commit 3b6ffb06.
- Not checked: 1, 2, 3, 4.

## Independent check, 2026-12-24 (second reader)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted).

- 1: holds for the per-render follow (0x180178160, most of it); view-attach.ts.
- 2: holds (0x18016b520); active-frame.ts. The writers of +0x168 were not read.
- 4: holds (0x1814a5010); views.ts cameraBindFlags.
- 3: started, no verdict (0x180887990: session vf3, then the selection is emptied).

## Independent check, 2026-12-24 (third pass, the rest)

- 3: holds (0x180163590 tail-calls vf34 of the active tool; its caller 0x180887990 is called only from 0x180931ee0, when the new stack
  drops entries; 0x180932950). Overrides: I_CLOSED_G20_STANDINS.md row 2.
