# G44: second reading of old rows (2026-12-25, branch `recheck-old-rows`)

Addresses are hammer.dll 20261112. The session was cut short: the last section lists every row that was not reached. No browser run.

## Wrong and fixed

| row | read | what was wrong | port |
| --- | --- | --- | --- |
| the edit box's −0 (single finding) | 0x180101df0, 0x18086b9c0, 0x18082ed40 (V_vsnprintf); tier0's V_vsnprintf called natively | `toFixed` is not Hammer's "%f": an exact tie goes to the even digit (0.0078125 → 0.007812, not 0.007813) and −0 prints as "-0.000000". Constrain To Origin gives 0, never −0 (`0 <= min` takes 0) | `box-helper/edit-box.ts` `fmt` and the clamps; `decals/decal-keys.ts` (its "%f" format was not read again) |
| the same rule in private copies of "%g" and "%.2f" | the native run, 250 vectors (`tools/re/printf_g_native.py`, `printf-g.vectors.json`) | six private copies rounded ties up: a light's range of 100.0625 was written as 100.063, Hammer writes 100.062; a 12.125 unit edge read 12.13, Hammer shows 12.12 | `box-fades.ts` `cG`, `gizmo-readout.ts`, `goto-coords.ts`, `edge-arc-slider.ts`, `nav-ladder.ts`, `block-dims.ts`, `bounds-dims.ts`, `edge-measure.ts`, `scale-drag.ts` use `lib/printf` |
| `printfG` itself | as above | rounded ties away from zero here. Already fixed as 004cf0b6 on the convert-export branches: that commit is taken over (06cd182f) | `lib/printf/printf-g.ts` |
| wirebox with one key (single finding) | factory 0x1807d1af0, 0x1807d1e90, 0x18084f2f0, 0x1807d1ea0 | the box was not drawn when a key was missing. Hammer's corners start at 0 0 0 and only keys that exist are read; fewer than two params make no helper. No CS2 class uses wirebox | `helpers/helper-shapes.ts` |
| G21 ENTITIES 5, registration order | 0x180853790, 0x18082b360 | the node's helpers register first, then the class's keys; the port had them last. Only the order of several missing references whose table slots collide can differ | `map-check/map-check-references.ts` |

Notes corrected: CLIPPER.md §5 and its list of differences (the 1% slack is ported, see below), LIGHTS.md §1 (the kernels) and §14 (the give-up order).

## Confirmed

| row | read |
| --- | --- |
| G21 ENTITIES 5, CModelHelper part | 0x1807e6fc0 (first 200 lines), 0x1807e7460: the materials with override and skin, then the override; the two tables are empty in CS2 (G26 HAM 6) |
| G21 ENTITIES 5, proxy slots | table 0x181766be0: 0x180112210, 0x1806b70d0, 0x1806b6990, 0x1808685c0, 0x1808685e0. 0 → vf0, 1 → vf1, 2 → vf2, 3 → vf0 and false, 4 → vf1 and false |
| G21 ENTITIES 6b, the other posters | mesh 0x1809b8c80, 0x1809a48d0, 0x1809a1660; prefab 0x18099c070; camera 0x180a668f0; proxy 0x180b229d0; layer 0x180b7c9f0; terrain 0x180add740. Camera, proxy, layer and terrain names compare case-sensitively, the prefab's path case-blind, as in `outliner-relabel.ts` |
| G20 PATHS 1, the unread seed write | 0x180112a10: +0x2f8 = 2 only for type 1 |
| `line-writer.ts` wire sphere | 0x18141c250 (0x18141c365: stacks − 1): it divides by 11 for 12 rows, like PET's. The code already does |
| AttachEdgesToFace (the "AddFace" finding) | 0x180c95e70, 0x180cbc760, 0x180cbcda0 = `half-edge-mesh.ts` `attach`, `openOpposite`, `oppositeWithNext`, `first` = the last edge given |

## Already answered elsewhere

- G21 ENTITIES 6b, "doc +0x68 < 1": it is the bus at doc +0x18, its int +0x50, which nothing writes (I_CLOSED_G26_HAM.md 8).
- Selection Sets drop marker: I_CLOSED_G22_OBJECTS.md 8 (answered there; not read a second time).
- G21 MISC 3: PHYSICS_TOOL.md §4.1 (physics, off limits here).
- The clipper's 1% slack: `polygon-contains.ts` keeps Hammer's function static (0x180d23980, read again). Both take it from the first polygon tested.
- ViewSegment's ortho depth: `view-segment.ts` (ecaaa399), the near plane.
- I_CLOSED_G26_HAM.md 4: closed there in round two (not read a second time).
- G20 MAIN, OVERLAYS, PATHS, SELECTION and STANDINS: every "Not checked" row has a later section in its own file; LIGHTHANDLES has none.
- G22 CORE "Read, not closed": the bus int (G26 HAM 8), the material error flag (G26 HAM 10).

## Not closed

- G21 MISC 6, polyMake with n < 0: Hammer copies uninitialised stack memory. Not recoverable.
- "-nan(ind)": tier0 prints it for a negative NaN. JavaScript cannot tell the sign of a NaN, so the port prints "nan".
- Doubles where Hammer has floats: the box corners of `volume-meshes.ts` (0x180bf9580 → 0x180c010b0 meets three planes each; the planes come from
  0x180c30f70 → 0x180c32850, not read), `light-entity.ts` (units, solid angle) and `csm.ts` after the tangent. Differences are in the last bits.
- The pass after a property edit (0x180158550, read): with +0x130 of the session 0x1801831a0(…, 0) runs after every property edit. The port does not call it; it
  shows only after Align Camera To Selection on a camera with its own fov (I_CLOSED_G20_STANDINS.md 1).
- `goto-coords.ts` writes a zero as "0" where "%g" prints "-0" for −0. Whether Hammer's own angles can be −0 there was not read.
- G21 ENTITIES 6b: that every change of a mesh's face count moves a bit-2 counter is still not proven counter by counter.
- Other `toFixed` texts were not compared with their function: undo labels of `face-texture-ops.ts`, `node-display-name.ts` (a path's length), `cursor-dist.ts`, `camera-speed.ts`,
  `composition-guides.ts`, `selection-bounds.ts` (status bar), PET's `two`, ModelDoc's labels. Those that go through tier0's printf need `printfF`; Qt's own number text was not measured.

## Not checked (not reached)

- G21 FOG_HELPERS 3 (load order: 0x180801a50, 0x180864a30, 0x180864f00).
- G23 rows 2 and 3.
- G22 CORE 5 (double click in Qt5Gui / Qt5Widgets); in the G22 lists: `polygon-mesh-writer.ts` texcoord:1 rows, prefab files released into Recent Files, and the
  "Tried, not closed" rows of LIGHTING, PARTICLES, MODELDOC and OBJECTS, which were not compared one by one with later lists.
- G24 row 19; G26 MDW 3, 6, 8a, 10, E26, E35; G26 ENGINE C1's blend blocks, C6, C7 (that list has verdicts of 2026-12-24 for the three; not read again).
- A deleted skybox_reference (its code is on branch skybox-3d).
- The inner try / catch in `fitView`: read, it is what gives up the particles' shadows before the environment maps; whether it can go was not decided.
- LIGHTS.md [W] near line 241 (does the pair link in WebGL): needs a browser run.
