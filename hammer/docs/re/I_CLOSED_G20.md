# G20: 20 [I] items closed + perf to 40 ms (2026-12-11)

Goal: close 20 [I] items 1:1 from hammer.dll (build 20261112), with nothing inferred or approximated. Measure the perf of
each item. p95 should be at most 40 ms per action; load and save are exempt.

Result: **23 items closed**. The stand-ins those items left were removed. The CS2 light handles were ported. Two perf
passes were run.

## Where each piece is logged

| file | contents | commit |
| --- | --- | --- |
| [I_CLOSED_G20_MAIN.md](I_CLOSED_G20_MAIN.md) | 6 items from the main session + 3 port bugs (convertible props, locator faceIndex, view segment) | dae9bba, d3849e4 |
| [I_CLOSED_G20_MAPCHECK.md](I_CLOSED_G20_MAPCHECK.md) | 2 items: map check / entity UI | 299d157 |
| [I_CLOSED_G20_PATHS.md](I_CLOSED_G20_PATHS.md) | 6 items: paths / particles | c061206 |
| [I_CLOSED_G20_OVERLAYS.md](I_CLOSED_G20_OVERLAYS.md) | 4 items: overlay gather, popup names, light helper vf77 lines | 4851ba3 |
| [I_CLOSED_G20_SELECTION.md](I_CLOSED_G20_SELECTION.md) | 5 items: per-render view attach, panel focus frame, vf34 caller, camera bind flags, pin follow | faf20ae |
| [I_CLOSED_G20_STANDINS.md](I_CLOSED_G20_STANDINS.md) | stand-ins removed: fov via 0x18016dcc0 (horizontal 90), all 11 vf34 overrides + undo/redo, ortho pick (+0x44 = 2D scale) | c4b4774 |
| [I_CLOSED_G20_LIGHTHANDLES.md](I_CLOSED_G20_LIGHTHANDLES.md) | CS2 light handles 1:1 (barn 22, rect 10, omni 10): draw, pick, drag, snap, undo | 347a18f |
| docs/PERFORMANCE.md "Selection changes (2026-12-11, perf-sel40)" | scene items along the edit trail, rechunk, O(selection) caps / pin / counts | 1474e16, 19ebc33 |
| docs/PERFORMANCE.md "Light and instance edits, store-wide selectors (2026-12-11, perf-tz40)" | train_zoo select / light edit / instance edits | bb83837, 877d77d, 33779b6 |

## Perf (input to the second rAF, dev build)

cache_zoo, after perf-sel40: every action measured is under 40 ms p95.

| action | p95 (ms) |
| --- | --- |
| select prop | 30.7 |
| select light | 33.8 |
| map check row | 32.3 |
| Go to | 32.7 |
| path clicks | 31.6–31.9 |
| camera attach | 31.5 |
| pin edit | 39.8 (max 41.7) |

train_zoo, after perf-tz40 (33779b6): **not under 40 ms yet.** Other sessions' Edge jobs loaded the machine, so the
synchronous part (the store write plus React render, p50) is the reliable measure:

| action | sync p50 (ms) | after p95 total (ms) |
| --- | --- | --- |
| select prop | 32 → 19 | 77.8 |
| select light | 36 → 25 | 98.8 |
| light nudge | 42 → 20 | 84.4 |
| light undo | 39 → 16 | 116, measured before the last fix |
| light inside an instance target | 168–192 → 28 | 108, measured before the last fix |

What sets p95 now is the frame that draws the edit, 19–53 ms on its own: the CS2 material binds, three's
projectObject, and cullNodes across 4 views, plus the shadow redraw after a light moves. Also left:
- PropertyTree / GroupRow re-render on select;
- cullNodes, about 6–8 ms;
- the dev build's React cost.

Not measured: the production build (scratchpad harness `tz40/prod.mjs` unfinished), the light handle drag tick, and a
cache_zoo re-run after perf-tz40.

## Left open

- train_zoo actions above 40 ms p95 (the table above). Next: the draw frame (material binds, projectObject, cullNodes)
  and the Properties panel re-render.

- The [O] logged in I_CLOSED_G20_MAIN.md:
  - LIGHTS §12: Hammer keeps a deleted skybox_reference's entry in the sky map list.
  - The 0x1808daa00 wrap fallback.
  - The clipper's 1% slack, a function-static that depends on session history.
- ViewSegment ortho: the depth of the unprojected point is [O].
- On master, lint fails on `model-thumbnail-render.ts:102` (rules-of-hooks). This was already there and is not from
  G20.

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

This file is the index of the G20 lists and has no rows of its own; the verdicts are in each list. The timings were not
measured again (CS2 was running).

The clipper's slack and ViewSegment's ortho depth above are answered: see I_CLOSED_G44_OLD_ROWS.md.
