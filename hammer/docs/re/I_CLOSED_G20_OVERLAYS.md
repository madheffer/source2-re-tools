# [I] items closed by sub-agent G20 (projected overlays, instance overlays, light helpers; 2026-12-11)

One line per item: doc, item, addresses, port change, test, perf (own dev server, headless Edge, train_zoo, 20 runs).

1. OVERLAYS_NAV_DETAIL §1 "Model targets" (256-unit rule): CMapNode::vf227 0x180855520 gates (+0x370, vf 0x150,
   bit 7 → vf 0x440 / +0x365), local-box overlap FUN_180bfc8d0 + FUN_18086d7d0 unless bit 3, children not into
   instance targets (0x180864c00); flags 0xb7 / 0xb1 / 0xb6 (FUN_180b9fe50), mode 3 FUN_180b9f5f0 0xb7 / 0xbf. Port
   changed: overlay-gather.ts (new), overlay-targets.ts (box test, descendant re-test, model wakes), 256 rule gone.
   Test overlay-gather.test.ts. Perf: prop move edit p95 6.1 ms / max 6.1, all 776 lists after it p95 0.2 / max 0.2,
   during model loads p95 0.1 / max 0.1.
2. OVERLAYS_NAV_DETAIL §1 popup title GetDisplayName overrides: vf187 (slot 0x5d8) of CMapSmartProp 0x1809bbb70,
   CMapSavedCamera 0x180a62020, CMapPhysicsPin 0x180b38ec0, CImagePlaneNode 0x1809eeed0, CMapProxy 0x180b1f1a0,
   CMapGroupProxy 0x180b20200 (+ proxyName 0x180b21ef0), CMapCable 0x18080f7b0, CMapNavLink / CMapChoreoAnchor
   0x180897aa0. Port changed: node-display-name.ts, load.ts reads proxyName. Test node-display-name.test.ts. Perf:
   one title p95 0.2 ms / max 1.5 (1,000 calls).
3. HELPERS_LIGHTS §2.6 light helpers vf77 "what they draw": gate selected (FUN_18081fe90) && ShowHelpers &&
   !ShowGameObjectsOnly; omni 0x18080ab80, rect 0x180808110, barn 0x180805a60 lines (FUN_1808040a0, FUN_180804420,
   FUN_18141c250, FUN_181413be0, FUN_18080a9f0, luminaire FUN_180c2fa70 / FUN_180c2db90 / FUN_180c2dd60). Port
   changed: light-helper-prims.ts, light-helper-lines.ts, barn-helper-lines.ts, LightHelperBody.tsx, materials
   prewarmed; unselected luminaire removed. Handles split off as [O]. Test light-helper-lines.test.ts. Perf: one
   light's lines p95 0.7 ms / max 0.7; select a light p95 142 ms to two frames, same as a prop (142).
4. HELPERS_LIGHTS §4 light-shapes.ts selected-volume lines: replaced by the vf77 lines above (light-shapes.ts
   deleted; omni range sphere / barn box / rect half-space box were not Hammer's). Test and perf as item 3.
