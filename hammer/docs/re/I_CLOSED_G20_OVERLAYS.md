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

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- Not checked: 1, 2, 3, 4.

## Independent check, 2026-12-24 (second reader)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted).

- 2: the eight overrides hold (0x1809bbb70, 0x180b38ec0, 0x1809eeed0, 0x180b1f1a0, 0x180b20200, 0x180b21ef0, 0x18080f7b0,
  0x180897aa0; also 0x180821c00). **One bug, fixed since** (`node-display-name.ts` className): the class in "Entity:
  %s", "Path: %s" and a path node's name is the classname string of entity_properties (+0x98), not the FGD class's name, so
  an entity whose class is not in the FGD reads "Entity: my_class" in Hammer and "Entity: " in the port. Change:
  `const className = (n: MapNode) => getKey(n.props, 'classname') ?? ''`.
- Not checked: 1, 3, 4.

## Independent check, 2026-12-24 (third pass, the rest)

This replaces the "Not checked" lines above.

- 1: holds (0x180855520 whole, 0x18086d7d0, 0x180bfc8d0, 0x180864c00, the flags and modes in 0x180908ac0; the loops at the start of
  0x180b9fe50 and 0x180b9f5f0). A rotated mesh's box is tighter in the port (its vertices, not the rotated local box): a mesh only
  Hammer's box reaches gives no triangle inside the volume, so nothing differs.
- 3: holds (0x18080ab80, 0x180808110, 0x180805a60 and their callees 0x1808040a0, 0x180804420, 0x18080a9f0, 0x181413be0, 0x181417670,
  0x180c2fa70 whole; 0x18141c250 its points only; 0x18081fe90's callee, 0x1807dca20, 0x180bfda50 and 0x1807d9a60 not read).
  **Fixed**: five float constants were rounded decimals (0.571199, 0.024737, 0.333333, 0.3490658, 0.17453292) and not the binary's
  bits (0x3f123a14, 0x3ccaa525, 0x3eaaaaab, 0x3eb2b8c3, 0x3e32b8c3). Nothing visible; the new test fails on the old code.
- 4: holds: light-shapes.ts is gone; only the first line of EntityHelpers.tsx still names it (a comment, file changed on other branches); the lines are item 3's.
