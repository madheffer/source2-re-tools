# [O] / [I] items closed by the G20 light handles agent (2026-12-11)

One line per item: doc, item, addresses, port change, test, perf (headless Edge via tools/edge/edge-slot.mjs, own vite
:5217, train_zoo, barn handle 13 and rect handle 2; 44 hovers, 240 drag ticks, 20 drag ends + undos each; "to the
next frame" = the event plus one rAF).

1. HELPERS_LIGHTS §2.6 light handles (was [O]: "The handles (+0x158, set by vf32 0x180805170 in the Select
   manipulation mode: barn 22 via FUN_180804760, omni 10 via FUN_18080b250, rect via FUN_1808088f0; 6 px and 10 px
   squares, hot 0xff00ffff, pick mode 0x1f) are not ported: they belong with the light handle drags."), now §2.6a [D]:
   - Shown / drawn: vf32 0x180805170 (+0x158 = mode 0), vf77 gate (selected, +0x158, ctx+0x80 null or byte 3),
     FUN_181415920(ctx, 6, square, colour, p, no z-test, border), hot +0x154 (FUN_180806de0) 0xff00ffff, pick 10 px
     square mode 0x1f.
   - Layout vf71 / vf72 / vf73: barn FUN_180804760 (22, corners FUN_180805850 e 0), rect FUN_180807b90 (10), omni
     FUN_18080a400 / FUN_18080b250 (10); jump tables of rect / omni vf72.
   - CBarnLightManipulator (vtable 0x181ddeb98): hover vf13 0x1800b0600, cursor vf12 0x1800b0450 (OpenHand /
     ClosedHand); Drag begin FUN_1800afc30 (undo "Modify Barn Light", vf74), tick FUN_1800afd20 (FUN_180bf6800 line,
     FUN_1808af460 grid crossing, FUN_180bfe2e0 plane, FUN_1808af860 SnapPointToGrid; snapping XOR ToggleSnapping),
     end FUN_1800afcf0 (vf75); modifiers ResizeNear (Shift) and ConstrainProportions (Alt).
   - vf76: barn 0x180803120 (no 5th parameter), rect 0x180806fc0, omni 0x180809b00; FUN_1807dc6e0 range clamp
     (lo 1.0 barn 0x181e51bb4, 2.0 rect / omni 0x181e51c70); keys through FUN_18086b9c0 ("%f %f %f") and
     FUN_18086b760 ("%g"), origin through vf 0x88.
   Port: map-lights/light-handle-layout.ts, light-handle-math.ts, barn-handle-apply.ts, light-handle-apply.ts,
   light-handle-drag.ts, components/LightHandles.tsx (mounted from SelectedHelperBodies in Select mode, one
   `editNodesPinned` chain per gesture, material LIGHT_HANDLE_MATERIAL linked ahead in gizmo-line-prewarm.ts);
   light-helper-lines.ts header. Test: light-handle.test.ts (15 cases: layouts, vf76 per class, drag point and snap).
   Function check in headless Edge: 20 / 20 drags changed the light, undo record "Modify Barn Light", undo restored
   the props and origin.
   Perf: hover to the next frame p95 18.1 / 19.2 ms, max 18.8 / 22.9 (base frame p95 17.5); drag tick to the next
   frame p95 125 / 141 ms, max 466 / 619; drag end p95 19 / 13 ms; undo p95 112 / 163 ms.
   Not met: the tick target (p95 < 40 ms). The handle code is ~5 ms per tick (profile); the rest is what any edit of
   a light costs on train_zoo today (a plain `editNodes` origin nudge of the same light, same harness: p95 188 /
   100 ms; EntityHelpers, helper-set build, shadow casters, MapLights). Lowering that is general light-edit work, not
   part of this port.
   Left [O]: whether the 10 px pick square also draws in the normal pass (read as pick-only, as §2.9); ortho-view pick
   distance follows point-handle.ts `pointHit` (its own open item). Omni handles were not driven in Edge (train_zoo
   has no light_omni2); covered by the unit tests only.

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- 1: holds (0x180803120, 0x180806fc0, 0x180809b00, 0x180804760, 0x180807b90, 0x18080a400, 0x180804d40, 0x180807df0,
  0x18080a690, 0x180804740, 0x180807b70, 0x1807dc6e0, 0x180802ff0, 0x180809a90, 0x1800afd20, 0x180805170, 0x180806de0,
  0x18080b250, 0x18086b9c0, 0x18086b760). The drag point is float32 on branch g27-all, still double here.
