# G24 MD3: [I] items closed in ModelDoc, third pass

Build: modeldoc_editor.dll 20261124 unless another dll is named; hammer.dll 20261112. "Was" lines are those of 7267850e.
Nothing here was looked at in a browser: the checks are tests, types and the layout check.

## Closed

### 1. The struct, array and curve attributes' loads and saves
- Was: `web/src/features/modeldoc/attr-types.ts:21` and MODELDOC_DOCUMENT.md "Value encoding".
- Read: the attribute helpers (slot 1 load / slot 0 save), found by RTTI among the 800 instances, and what they call.

| T | helper load / save | value load / save |
|---|---|---|
| CModelDocMeshSimplificationParams | 0x1808e27b0 / 0x1808e29c0 | 0x1808e5f50 / 0x1808e6280 |
| CModelDocTransformStruct | 0x1807bbb30 / 0x1807bbd40 | 0x18063fef0 / 0x1806400a0 |
| CModelDocAdditionalAnimFile array | 0x180630960 / 0x180630ce0 | 0x18062c840, 0x18062c650 / 0x18062ca20 |
| CModelDocLODMeshReference array | 0x1807b09a0 / 0x1807b0d90 | 0x1807ac840, 0x1807b87d0 / 0x1807aca10, 0x1807b8aa0 |
| CRenderMeshSimplifyParams | 0x180821260 / 0x180821470 | 0x180835440 (0x18081a080, 0x18081a3c0, 0x18081a220, 0x180819df0, default 0x180819b50) / 0x180835780 |
| CModelDocMorphIncrementalShape array | 0x1807c78c0 / 0x1807c8070 | 0x1807c0ff0, 0x1807c0e00 / 0x1807c1600 |
| CModelDocMorphSuppressedShape array | 0x1807c7aa0 / 0x1807c8200 | 0x1807c1190, 0x1807d2df0, 0x1807c1370 / 0x1807c1870, 0x1807d3060 |
| CModelDocRbfBoneStruct array | 0x1808a5ff0 / 0x1808a6300 | 0x1808a1550, 0x1808abe60, 0x1808a16d0 / 0x1808a1860, 0x1808a1a40 |
| CModelDocTestStruct, and its array | 0x18090cf70, 0x18090cbb0 / 0x18090d7b0, 0x18090d630 | 0x180916900, 0x1809011e0 / 0x180916cf0, 0x180901a90 |
| int array | 0x18090c7f0 / 0x18090d360 | 0x1803ad150, FUN_180ae5670 / 0x1809019b0, FUN_180aef1e0 |
| ModelDocTestEnum_t array | 0x18090cd90 / 0x18090d6f0 | 0x1809013b0, 0x180901510 / 0x180901c80, 0x180901890 |
| array of string arrays | 0x18090c9d0 / 0x18090d420 | 0x180901090, 0x1801dbe80 |
| CPiecewiseCurve | 0x180812b00 / 0x180812ef0 | 0x180ef9450, 0x180ef81f0, 0x180ef9790, 0x180ef8390, 0x180ef9ac0, 0x180ef8530, FUN_180efa0d0, FUN_180ef92f0 / 0x180ef9c90, 0x180ef87c0, 0x180ef9e10, 0x180ef89b0, 0x180ef8be0 |

  Also the GetForModify accessors 0x1801cadd0 / 0x1801cad40 and their callbacks per attribute (a plain pointer; the end
  callback is null), and the load context 0x180af0440 (+0x140 = 0, so the simplify defaults are used).
- Valve: a struct's save writes all its members in a fixed order, its load reads those members alone. A missing member, and
  every member of a value that is no table, loads from the null KV3 0x181aacde8: 0, "", false, an empty array.
  CRenderMeshSimplifyParams takes a missing member from its default object; one present as null still loads as 0 / false /
  "none". An array's load gives an empty array for any other type. Three structs use other key names in the file than their
  attributes have: `shape`, `name`, and the TestStruct's `m_…`; its MeshName and no_member_int_a / _b are not transferred.
  The curve cuts keys and tangents to the shorter count, keeps x ascending by 0.0001 and recomputes the slopes.
- Changed: `attr-scalars.ts` (moved out of attr-types.ts), `attr-structs.ts`, `attr-curve.ts`, `attr-types.ts`, `kvMember` in
  `props/fgd-kv3.ts`. The port had read and written `morph_shape` and `bone_name`, which Valve's editor ignores, and wrote a
  new node's curve with int numbers. The document keeps the attributes' names; `loadAttrs` and `savedAttr` translate.
- `web/src/lib/curve/piecewise-curve.ts`: a SINE tangent with a NaN y step took the upward slope. `comiss dy, 0; jbe` sends it
  downward (hammer 0x180c128de, 0x180c12971; the constants xmm11..14 0x3fcd30be, 0x3d2951b8, 0xbd2951b8, 0xbfcd30be).
- Test: `attr-structs.test.ts` (11), worked by hand from the functions; one NaN case in `piecewise-curve.test.ts`.
- Files: 1,742 .vmdl under content/ (2 in csgo, 1,740 in addons; a round trip only, no reference for Valve's output) come out
  byte for byte as before the change; 5 differ from their file, in the header's line end, spacing and older keys, as before.
  Of these types they hold only `additional_anim_files`. No real file covers the other structs or the curve.
- Not changed: the load's messages ("Class data is a '%s', not a table", "Cast of %s loses value information") are not shown,
  and the depth limit of 64 nested values is not applied, as for the attributes ported before.
- Verified a second time (same day) against the value functions and the asm of the conversions; no error found. The port's other
  readers of these members (node-checks.ts, node-row-label.ts, anim-file-ref.ts, the rows) all read the document's names, and every
  readVmdl / writeVmdl outside tests goes through loadAttrs / savedAttr.

### 2. The weight list's slider (CQSlider)
- Was: `web/src/features/modeldoc/components/node-widgets/WeightRow.tsx:14`.
- Read, CQSlider (ctor 0x180a706e0, vtable 0x181242178): press 0x180a74390, release 0x180a74430, move 0x180a74330, wheel
  0x180a74d50, keys 0x180a73e70 / 0x180a74110, focus-out 0x180a73e30, enter 0x180a73da0, leave 0x180a74260; left 0x180a715b0,
  0x180a70f50, 0x180a71ae0; middle 0x180a71950, 0x180a70b70, 0x180a712a0, 0x180a71ce0, 0x180a70b00; right 0x180a71a50,
  0x180a713d0, 0x180a71cf0, 0x180a70e40; hover 0x180a713e0; Offset 0x180a71d50, SetValue 0x180a74a40, 0x180a73cc0, emit
  0x180a70d50, EndWheelSequence 0x180a70e50 (500 ms, 0x1816ea470); paint 0x180a74460 with 0x180a732f0, 0x180a73780, 0x180a71ee0,
  0x180a72110, 0x180a723c0, 0x180a72ec0, 0x180a730e0, 0x180a72740, 0x180a72270, 0x180a73a30, text 0x180a70ec0.
- Read, around it: CQSimplifiedSliderLineEditFloat 0x180aa5e30, UpdateEditFromSlider 0x180aa9cd0 (clamps in float32, asm
  0x180aa9de9..0x180aa9e12), 0x180aaa1a0, 0x180aaa930; the weight widget 0x180aa9370, 0x180aa9410, 0x180aaa400, SetWeight
  0x180617fd0; the refresh 0x18016ab90, 0x180aaa5a0, 0x180aa9ed0 from FUN_1800dc920; qwindows.dll (the installed one) 0x18001cf26.
- Valve:
  - Left: the value jumps to the mouse, then follows it. Middle: a relative drag, cursor hidden and going round the edges.
    Right or Escape during a drag takes it back. Shift alone makes the value follow the mouse with no button and go back
    when Shift goes up or the mouse leaves; adding Alt keeps it. Moving over the slider with a modifier down focuses it.
  - Wheel, only with the focus (Ctrl gives it): one pixel a step, up to 8 times that within 500 ms of the last step; Shift × 3,
    Alt × 0.25, Ctrl+Alt nothing. Qt's Windows plugin turns a step with Alt into a horizontal one, so Alt+wheel goes up both ways.
  - Arrows 1 px, with Shift 4; Page Up / Down 12 px, with Ctrl 24, not scaled by the range.
  - Only a slider release ends the "Modify Weight" step, so wheel and key edits after one share a step.
  - After an edit the document's value, rounded to 3 decimals, comes back to the slider: the next step starts from it.
  - Paint: a 4 px groove of one colour (nothing filled up to the value), a focus frame, the value text at x = 10 (not centred), the
    tab. With t = value · (width − 4): at rest 4 px from floor(t), rows 1..h−3 (0x180a72270); inherited, 2 px of 0x767676 from
    round(t) + 1, rows 4..h−5; moving, an antialiased 3.2 px from t + 0.05, rows 1.5..h−1.5 (0x180a72740). The colour (0x180a73a30)
    asks +0x86 (moving) before the cancelled state, and a cancelled drag leaves +0x86 set, so its red is not seen after one.
  - EndWheelSequence also sets the state to 0: a Shift track or a drag begun within the 500 ms ends there (the drag's button still
    moves the value). A Ctrl+Alt step does not restart the wheel clock (0x180a74ea9 jumps past the start at 0x180a74edd).
  - The start value (+0x38) is 0 until an event sets it: the ctor leaves 0 and SetValue does not write it. A slider first entered
    without the focus and with Shift down goes back to 0.
- Changed: new `web/src/lib/qt/cq-slider.ts` (input) and `slider-line-edit.ts`, `components/node-widgets/CqSliderBar.tsx` (the app's
  colours, Valve's positions), `WeightRow.tsx`. No CQSlider input existed in the port: SpraySlider, PaintSlider and
  projection-slider.ts are browser ranges or value mappings, from hammer.dll, and were left alone.
- Also changed: the row's number field takes the line edit's own rules, as MovementSpeedRow's cells do. `DoubleEdit.tsx` is that cell
  moved out of MovementSpeedRow. Return and every focus loss commit, typed in or not, and the text is not clamped (SetWeight
  clamps bones and morphs, not the master).
- Test: `web/src/lib/qt/cq-slider.test.ts` (13), worked by hand from the functions. The components have no test.
- Browser: the middle drag uses the pointer lock, because a page cannot move the cursor; Escape ends the lock and counts as the key.
  If the browser refuses the lock, the drag stops at the screen's edge. A Shift+wheel step comes as a horizontal
  one in Chromium on Windows and is taken from deltaX (known behaviour, not tried here).
- The first wheel step: the ctor does not start the timer (+0x70 / +0x78 = 0x8000000000000000). Qt5Core's elapsed() (0x180217030) does
  not check that; its ticks → ns product is mod 2^64, and with the 10 MHz performance counter the 2^63 falls out, so it gives the
  machine's uptime in ms, which CQSlider cuts to int32 and compares with 500. So the step is a slow one, as in the port. Not
  ported, because a page cannot read the uptime: while the cut value is below 500 (an uptime of 24.9 to 49.7 days, and again every
  49.7 days, or under half a second) Valve's first step is quick, in the first case so large that the value goes to an end.
- Verified a second time (same day): the last three "Valve" points, the tab's colour order and shape and the Shift+wheel axis were
  wrong or missing in the first port and are fixed. Alt's horizontal wheel (qwindows.dll 0x18001cf26) and QKeyEvent::modifiers
  (Qt5Gui.dll 0x1800579f0: the key's own bit flipped, so a press has it and a release has not) were read in the dlls.
- Not ported: a mouse button past the third (Valve focuses the slider and does nothing else).

## Independent check, second part (2026-12-24, branch `bugcheck-modeldoc2`)

Read again in the binary, both hold. 1: the struct functions, the simplify defaults 0x180819b50 and the curve's load (0x180ef9450, 0x180ef81f0,
0x180ef9790, 0x180ef8390, 0x180ef9ac0, 0x180ef8530, 0x180efa0d0, 0x180ef92f0) against attr-structs.ts, attr-curve.ts and piecewise-curve.ts.
2: every input function of CQSlider and UpdateEditFromSlider 0x180aa9cd0 against cq-slider.ts and slider-line-edit.ts.
The curve's save (0x180ef9c90, 0x180ef9e10, 0x180ef89b0) holds too. Not read again: the array helpers and the slider's paint.

## Recheck, 2026-12-24 (branch `recheck-g24`)

Second reader, every function read again in the decompile against the port. Browser not run.

- 1, the array helpers: **hold** (0x180630960, 0x18062c840, 0x1807b09a0, 0x1807ac840, 0x1807b87d0, 0x1803ad150, 0x1809013b0, 0x180901510,
  0x180901090, 0x1801dbe80, 0x1809019b0, 0x180901c80, 0x180901890, 0x1808a16d0, 0x1807c0ff0, 0x1807c1190, 0x1807c1370).
- 2, the paint: **holds** (0x180a74460, 0x180a732f0, 0x180a73780, 0x180a71ee0, 0x180a72110, 0x180a723c0, 0x180a72ec0, 0x180a730e0); the
  colours are the app's on purpose.
