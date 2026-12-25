# ModelDoc playback, read a third time (branch recheck-playback-2, 2026-12-25)

A second reader's check of the second round in I_CLOSED_G39_PLAYBACK_RECHECK.md (22976c52..71394200) and of the merges f1cce1a6 and 5ba136bf.
modeldoc_editor.dll 20261124 unless a file is named; "as" is animationsystem.dll 20261124, "Qt" the Qt5Widgets.dll CS2 ships. The work was
stopped early: "Not checked" and "Not closed" are long for that reason. Compared by eye; no emulator run.

## Wrong and fixed

| Claim | What was read | Change |
| --- | --- | --- |
| Typing a name in the compiled outliner searches down the rows | Qt 0x1802901d0: QTreeView has its own search. It looks once per list of siblings (at each row deeper than the row above it), takes the topmost hit from the start row down, else the topmost above it. One letter repeated searches for that letter | `lib/qt/tree-keys.ts` |
| Space, + - * end at the tree | Qt 0x180290120 calls the base for + - * as well, which searches for them. Base 0x18022faf0: Space selects, then goes into the search (0x1802303a5), so a name with a space can be typed | `lib/qt/tree-keys.ts`, `command-history/components/CommandTable.tsx` |
| The box of Highlight Material names `skin.vmat` | 0x18022ba20: V_UnqualifiedFileName, then StripExtension: `skin` | `preview/material-blink.ts` |
| The blink ends at 3.0 s and always starts green | 0x180228410 looks at the clock only when the slot is not the last one shown (DAT_181d19ec0, a static in zeroed data, written only here and in 0x18022ba20). It ends with the slot after the tenth, at 3.3 s. The first highlight after a start has slot 0 = the static, so it shows from the second slot on, purple first | `preview/material-highlight.ts`, `material-blink.ts` |
| AE_CL_STOP_PARTICLE_EFFECT with stop_instantly removes the particles at once | 0x1801eacc0 passes the flag, 0x180b5a7d0 overwrites it with 0 before 0x180f2e530. Only play_endcap counts | `preview/preview-effects.ts`, `components/ModelDocEffect.tsx` |
| Flex rules run in the file's order | scenesystem 0x1804b36a0 goes over the flexes by index. It matters for a rule that reads another flex (op 3) | `lib/vmdl/morph-set.ts` |
| G39 5.5: the vertex attachment tool does not search meshes of no level | 0x18029f8d3: a mesh whose level byte is 0 is searched | the code had it right, the note is changed |

## Newly ported

Nothing of G39 section 6.

## Confirmed

- Blends: as 0x1800806b0, 0x18007f330, 0x180067e30, 0x18007fd80, 0x18007fb10, 0x18007fbf0, 0x18007fca0, 0x180080500, 0x180083150, 0x1800219e0;
  0x180080020 but for the gaps under "Not closed"; 0x180482df0 (the lerp of the cells ignores the weight list).
- Which events a step fires, the wrap and the heap sort: as 0x18006e2c0.
- Event consumer 0x1801eacc0: types, members, defaults; 0x1809b91b0, 0x1801e99e0, 0x1801e9b00, 0x1801e9d50, 0x1801eab00.
- Merged models: 0x180923d40, 0x180924300.
- Outliner: menu start 0x18013d710; group choice and selection of 0x18022ba20. Enter: Qt 0x18022faf0.
- Vertex attachment tool: the level test 0x18029f756..0x18029f8e1, 0x18091d5a0.
- Flex rules: every operation of scenesystem 0x1804b36a0.
- The merges lost nothing. f1cce1a6: BoneMergeTool.tsx, PreviewPane.tsx and md-compiled-parts.ts hold both sides; next-int's one line in
  preview-player.ts (an unused name) is in the rewritten line too. 5ba136bf changes nothing in preview-player.ts.

## Not checked

- Read from the 5.15.2 source only, not in the DLL: QTreeView::moveCursor (Qt 0x180291f80). Left on an open row without children (Qt closes it).
- Decompiled, not compared: the driven morph lists in 0x1801e60f0, the menu 0x18013f1e0, 0x180b36080 beyond its order of calls, the bone table
  0x180925ac0 / 0x1809244b0 (it is keyed on a hash of the name, so a second bone of one name replaces the first; the port was not compared), 0x1801e6320.
- Not read: 0x180924890, 0x1801ec290; scenesystem 0x1800fa430, 0x18049a0a0, 0x1800f8140; the box of the Auto level; `tools/thumbsrv/ModelMorphs.cs`
  and the atlas; as 0x180487fb0, 0x1804820d0, 0x18006e8c0, 0x18007f6e0.
- Whether 0x18023c540(…, 2) skips disabled material groups.
- How a file stores two rules of one flex. The port runs both, in the file's order.
- "No shipped model uses them": the scans behind these limits were not repeated.

## Not closed

| Item | State |
| --- | --- |
| Scope props | Read, not ported. 0x1801ea4a0: one per "name:activity", case-blind, filled by the first event; members attachment, activity, materialgroup; start +0x40 = the event's cycle; p+0x410 = 1. 0x1801ece80: end +0x44 = the prop sequence's vf 0x180 / the main one's + start. 0x1801ed250: shown from the start on, cycle = clamped (cycle − start) / (end − start). 0x1801ed0e0: the material group, stopping at the first prop without one. 0x1801ec4a0: the lists "Preview Props" and "Attachment Preview Props" |
| Preview State, Re-Roll | 0x180955760, 0x180ba3590 decompiled and skimmed only: a configuration found by name, its body groups, material group and tint put on the render state. Not ported |
| Realtime sequences | as 0x180080020: cycle = frac(vf 0x88 time × rate). Not ported |
| World-space blends | as 0x180080020: with worldrelative vf 0x38 runs before the slerp, m_bLegacyWorldspace takes vf 0x38 alone; as 0x1804890c0 not studied. Not ported |
| IK locks of a sequence | as 0x180080020 calls vf 0x58 for each entry of the list at +0x78 / +0x80 and vf 0x60 at the end. Not ported, and G39 did not name it |
| Events of weighted cells | as 0x18006e8c0, 0x18007f6e0 not read |
| The rest of G39 section 6 | not started: effects on a control point's model, the lagged flex weight, wrinkles, the atlas texture's precision, lip sync, driven morph lists, Morph Explorer sliders, bone wizards, animation captures |
| Cloth events | belong to the physics branch |
| `archetype-checks.ts` (last row of G42) | not started: the checks and fixes stand as G42 lists them |

## Checks

Unit tests of the ModelDoc, model-animation, command history, Qt and vmdl folders (1,127 pass, 2 skipped), layout check, oxlint on the changed files. Not run: the type
check, the full test run, a browser run, timings.
