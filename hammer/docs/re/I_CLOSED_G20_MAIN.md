# [I] items closed by the main session (goal: 20 [I] items, 2026-12-11)

One line per item: doc, item, addresses (hammer.dll 20261112 unless noted), port change, test, perf.

1. DOCUMENT CDataModel vtable slot 4 (wipe + "enabled flag around the wipe"): IAppSystem::Shutdown 0x1805c32a0 read whole:
   WipeRedo, SetUndoEnabled(false) around the deferred-delete flush 0x1805bd970 (gated on +0x188 bit 0x10), restore,
   leak warning, element table cleared, WipeUndo. Doc-only (app shutdown has no browser counterpart); no runtime cost.
2. ENTITIES §8 DmxUpdate_GetKeyFloat 0x1806424f0 (20261124; 0x180642500 here): value string → V_StringToFloat32(str,
   default), missing attribute → default. Doc-only (the browser loads v40 maps, no update step runs); ADDRESSES.md too.
3. CUT_TOOL §4.2 vtable slot 59 "RTTI or next-table data": the RTTI Complete Object Locator of the next vtable
   (CToolEdgeCut::StaticBindableTargetDescriptor's local CBindableTargetDescriptorInstance); CToolEdgeCut has slots
   0–58. Bytes read from both builds. Doc-only.
4. BUILD_TONEMAP_MISC cordon draw: 0x18141ca40 closes the pick target opened by 0x18140eba0 (nesting count +0x284,
   type-5 batches' vf 0x38). Doc-only (render-context internals; the port's per-node pick ids are unchanged).
5. APP CHammerApp slot 19 GetMainWindow "cast to the main-window meta-object": a tail call to slot 49 0x180123590 =
   app+0x230 (CQHammerMainWnd), no cast. Doc-only.
6. DECALS / bind chain "PaneContainer [I: after the camera]": CollectFocusChainTargets 0x18130c5f0 (parents of the
   focus widget), CQHammerMapViewPane FUN_1801d6b40 (MapView, Camera, tool proxy via FUN_18130be80), parent set by
   Cmd_2D_Top_etc 0x1801ecb30 = the CQHammerPaneContainer. Port already matched (bind.ts viewportChain); comment
   replaced. No runtime change, so no new cost (the chain is a constant array per call).

Not counted: LIGHTS §12 sky map list order — read (append per type/name, entries never removed, type-1 pick ignores
users) but the port difference (Hammer keeps a deleted skybox_reference's entry) is logged [O], and the load attach
order is still [I].

## Port bugs fixed (2026-12-11, "not as Hammer does")

1. **Move Props to World / Convert Models enable state.** Hammer enables them when the selection has a CModelHelper whose
   editor-only byte (+0xb0, vf 0x170 0x180107080) is 0, found by FUN_1800cf2d0 (children first, then the node's own
   helpers). The port required a `prop_*` classname and a model key. Now `features/helpers/model-helper-find.ts`
   (model / editormodel / studio / studioprop, KV3 `editorobject`; editor_model_preview and dota_obstruction set
   +0xb0 to 1). Used by `edit/objects.ts` convertibleProps and `context-menu/selection-counts.ts`. Cost (node,
   50k nodes, 5k selected, real fgd.json, 30 runs): p95 3.1 ms, max 4.4 ms, plus a 1.8 ms children lookup; the
   first, cold call is p95 25 ms, max 41 ms.
2. **Mesh locator `faceIndex` under a non-mesh parent.** PreSave vf125 0x180b279e0 writes it only when the parent's
   vf 0x138 is non-null (CMapMesh, CMapStaticOverlay, CMapTileMesh). The port always wrote one. Now
   `lib/vmap/locator-data.ts` writeLocator(el, n, parent) drops it there. Cost: one Set lookup per locator per save.
3. **View segment (vf 0x40).** CMapView slot 8 0x18016b390 → 0x1814a45c0 → FUN_181420e60(flag 0). Perspective:
   the camera position plus the unit direction × 65536. Ortho: the unprojected point ± forward × 65536. 65536 is
   tier0 g_flToolsDefaultFarZ. The port used 1e6 (block, polygon, work plane fallback) or the three.js near/far
   planes (bridge, edge arc, entity tool). All six now use `features/viewport/view-segment.ts`. Cost: one ray, same
   as before.

Read but not fixed then:
- The no-shared-edge fallback of WrapFaceTextureParameters, 0x1808daa00. It finds the most parallel edge pair (|cos|
  ≥ 0.95) with the nearest closest points (0x180bf6800), and needs 0x1800bf220, 0x1808d8de0 and 0x180bf5cd0 ported
  float-exact. Ported since: `lib/mesh/wrap-planes.ts`.
- [D 2026-12-11, I_CLOSED_G20_STANDINS.md] The point helper pick quad (0x18141eb70): +0x44 is the 2D scale, and
  k·+0x78 = the viewport width in both projections, so the port's pixel test already matches. (was [O])
- The clipper's 1% bounds slack (0x180d23980). It is a function-static set by the first polygon the process ever
  tests, so it depends on the session's history.

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- 5: holds (0x180123590 returns app +0x230).
- Port bug 1: holds (0x1800cf2d0, 0x180107080). 2: holds (0x180b279e0). 3: holds (0x18016b390, 0x181420e60); the tier0 value
  65536 was not read again.
- Not checked: 1, 2, 3, 4, 6, and the "read but not fixed" notes.

## Independent check, 2026-12-24 (second reader)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted).

- 1: holds (0x1805c32a0). 2: holds (0x180642500). 4: holds (0x18140eba0, 0x18141ca40). 5: holds (0x180123590).
- 6: holds for the walk over the parents (0x18130c5f0); the widgets themselves were not read.
- Not checked: 3.

## Independent check, 2026-12-24 (third pass, the rest)

- 3: holds: CToolEdgeCut's vtable 0x181e35c10 has 0x18200a9b8, read-only data and no code, in slot 59, as its other two vtables have
  behind theirs.

The clipper's 1% slack is ported (`polygon-contains.ts`): see I_CLOSED_G44_OLD_ROWS.md.
