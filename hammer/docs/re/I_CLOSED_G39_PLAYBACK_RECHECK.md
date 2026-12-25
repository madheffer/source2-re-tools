# ModelDoc playback and Timeline, read a second time (branch recheck-playback, 2026-12-25)

A second reader's check of I_CLOSED_G38_MODELDOC_PLAYBACK.md (merge 124d0acc). modeldoc_editor.dll 20261124 unless a file is named;
"as" is animationsystem.dll 20261124. Code paths are under `web/src/features/modeldoc/`. p = the compiled preview.

Read again in I_CLOSED_G43_PLAYBACK_THIRD.md; the rows it found wrong are changed below and marked (G43).

## 1. Wrong, now fixed

| claim | what was read | verdict | change |
| --- | --- | --- | --- |
| Skinning takes the model's bind pose for the inverse | 0x180b34c40 (ModelDoc's own skinning) takes the mesh's stored matrices | wrong for a mesh bound in another pose | `preview/posed-model.ts`: per mesh, the bind pose only where a mesh stores none. The scene system draws with the same matrices (scenesystem 0x1800fa430, 0x18049a0a0) and a mesh with an empty skeleton takes only the object's transform (0x180b3f910) |
| Selecting an item of the compiled outliner plays its sequence | itemSelectionChanged 0x18013d4a0 → 0x1801f0100(items, 1, 1); setSelectionMode 3 in 0x18013a940 | the tree never selected on a click, so this could not happen | `hooks/use-compiled-select.ts`, `tree-selection-ids.ts` |
| Which block a frame is in (thumbsrv `animated`) | as 0x18047e670: the last frame of an animation longer than one block is in block n / m_nFramesPerBlock + 1 | wrong for the last frame | `tools/thumbsrv/ModelAnim.cs` |
| A frame that writes no channel | as 0x18047e670: no segment writes → channel empty | such an answer was taken for that of an old server, so the layer replaced the pose | `ModelAnim.cs` sends `writes`; `../model-animation/pose-fetch.ts` |
| A timeline handle stops at its neighbours | 0x180a5efd0: it stops at the start and the end of its item | wrong | `timeline/timeline-drag.ts` |
| Text beside an item | 0x180a945a0: centred between y and (int)(y + h) at the right, between 0 and (int)(y + h) at the left | the left text stood too low | `timeline/timeline-paint.ts` |
| The ease line under the cursor | 0x180a93210: float32 sums, QLineF::length a double | same formula in doubles | `timeline/item-geometry.ts` |
| A pick is answered by the left button | 0x18013de30 does not ask for the button | wrong | `components/CompiledPreviewOutliner.tsx` |
| Framing without bone spheres | 0x1801f0b00: the scene object's box, made in the current mesh-group mask | took the default mask | `components/ModelDocModel.tsx` |
| "Rows scrolled by dragging in the tool window's grid (0x180b469e0)" | It slides the viewport's CToolSceneGrid (+0x2960) by the treadmill's way, modulo its spacing. ModelDoc turns that grid off when it makes its viewport (0x180102f54: 0x180b49f00(…, 0)) | the note was wrong; nothing to draw | note only |

## 2. Was missing, now ported

| what | what was read | port |
| --- | --- | --- |
| Levels of detail | p+0x4dc, 0x1801ed5b0, combo 0x1800fd590 ("Auto LOD", "LOD 0" .. count), kept over a reload 0x1801f0e60 | `preview/md-model-level.ts`, `hooks/use-model-level.ts` (Auto uses the map views' `models/lod-picker.ts`), `components/CompiledModelParts.tsx` |
| Material groups | render state p+0x4e8 (+0x28), 0x180953130, 0x1801e6770, combo 0x180b91420 (enabled with two or more) | `preview/render-state.ts`, `components/PreviewToolbar.tsx` |
| Body groups, forced meshes | 0x1801e6870, 0x180952e60, mask 0x1801ebc40, mesh item +0x7c (0x1801b8f50 / 0x1801b90a0; taken over on a reload by the mesh's name, 0x1801f0e60) | `preview/compiled-tree.ts`, `render-state.ts` |
| Outliner: double click and menu | itemActivated 0x180048dc0 case 3; menu 0x18013f1e0, its slot 0x180049380; items' vf 0x140 / 0x150 / 0x188 / 0x198 | `compiled-item-menu.ts` |
| Scene trace | 0x180b31140: meshes of LOD 0 and of no level, whatever shows | `preview-tools/level-trace.ts` |
| Animation events that choose a body group | as 0x18006e2c0 (which events a step fires), consumer 0x1801eacc0, texts as 0x18007d870 / 0x1804b1d20 / 0x1804affa0 | `lib/vmdl/body-group-events.ts`, `tools/thumbsrv/ModelEvents.cs`, `preview/preview-player.ts` |

The two points that stood here as [I] (the Auto level's box, the event order) are closed: section 5, item 7.

## 3. Confirmed: the port does what the function does

- Playback: 0x18091b880, 0x1801e4749, 0x1801e7960, 0x1801eda00, 0x1801f0e60, 0x1801ef6d0, 0x1801edea0, 0x1801ef040, 0x18022b240,
  0x180228410; as 0x18006e8c0, 0x18007d190, 0x1800833f0, 0x180474870, 0x180083080, 0x1804781c0, 0x180486de0, 0x180474ec0, 0x1804a62a0,
  0x180476800, 0x180477210.
- Commands: 0x180237460, 0x1802374f0, 0x180237570, 0x180237620, 0x180237740, 0x180237880, 0x180237890, 0x180237940, 0x18010d190,
  0x18010d300, 0x18010d360, 0x1801eed80, 0x1801eebe0, 0x1801ee230, the speeds 0x180133d50.
- Ground: 0x180b37f40, 0x180b37640, 0x180b37f00, 0x180b37f30.
- Timeline: 0x180042c10, 0x18010ce50, 0x18010d3c0, 0x18010d590, 0x18010de90, 0x18010b230, 0x18010b930, 0x18010c0f0, 0x18010c550,
  0x1801ee9d0, 0x1805e2a30; the widget 0x180a5ec20, 0x180a5edc0, 0x180a61fc0, 0x180a61e00, 0x180a5ea80, 0x180a5f4e0, 0x180a5f710,
  0x180a5fa10, 0x180a60810, 0x180a60d90, 0x180a60730, 0x180a5fd40, 0x180a5fdc0, 0x180a938d0, 0x180a933d0, 0x180a93ad0, 0x180a94200,
  0x180a93dd0, 0x180a944f0, 0x180a96690, 0x180a97ed0; the nodes' frames 0x1807be4e0, 0x1807c0330, 0x180815190, 0x180816a20, 0x180855690,
  0x180857a80, 0x1808c30f0, 0x1808d4820.
- Compared in the second round: 0x180b43000, 0x180b42640, 0x180b2fc30, 0x18020f960, 0x180b3eaf0, the footer 0x180a61300 (item 7).
- 0x180efa470 compared with `timeline/curve-remap.ts`: the same, apart from the labelled NaN slopes.
- Not read again: 0x18052e860 (it has vectors from the binary).
- Emulator: the replacement of DPPS, (x0y0 + x1y1) + (x2y2 + x3y3) in float32 steps, is what a CPU does. The add, slerp and motion
  vectors in the tests are the emulator's output byte for byte. New random inputs: add 1500, slerp 1500, as 0x1804806f0 1800, motion 1500
  cases, no difference. The box vectors are the emulator's output too, and the
  curve vectors apart from NaN, which is written as null.
- The two deliberate differences are labelled: the curve item (`timeline/timeline-session.ts`), the seek (`preview/preview-seek.ts`).

## 4. Costs

- A playing preview renders no React and rebuilds no material or model per frame. The bones, skinning matrices and streams are written
  in place. Per tick a handful of small objects is still made (layers, cycles, the sampled frame, the ground's velocities).
- The drawn bone and attachment helpers are written in place (section 5, item 6).
- A paused preview asks for no frame. The node's transform is written only when the pose or the Model Rotation changed.
- A level, group or mask change keeps what shows until the new set has its materials.
- Nothing of this was timed.

## 5. Second round, per item

1. **Pose parameters on blended sequences: ported.** The server gives each cell's frames and the blend's layout
   (`tools/thumbsrv/ModelSequenceBlend.cs`), the browser blends them (as 0x1800806b0, 0x18007fd80) in `../model-animation/`: moving a
   parameter changes the pose in the next frame. Shipped example: `models/weapons/pedestal_workshop.vmdl`, `inspect_blend`.
   A delta sequence in a layer of mode 0 is added, not slerped (as 0x180083150); a bind-pose sequence writes nothing (as 0x1800219e0).
2. **Animation events: sounds and particle effects ported** (0x1801eacc0; `lib/vmdl/`, `preview/preview-effects.ts`, `played-effects`), through
   the particle code as it is. The body group events were there. "stop_instantly" does nothing in Hammer (0x180b5a7d0) (G43).
3. **Models merged by the Bone Merge Tool: drawn on the preview's bones** (0x180b36080, 0x180923d40, 0x180924300, 0x180924890;
   `preview/merged-models.ts`, `components/ModelDocMerged.tsx`).
4. **The compiled outliner:**
   - Highlight Material (0x18022ba20, tick 0x180228410): switches to the material group that brings the material in, with Hammer's box,
     selects both items, then blinks in slots of 0.33 s until 3.3 s, `highlight_green` in even ones, `color_purple` in odd ones; a slot equal
     to the last one shown changes nothing (G43)
     (`preview/material-highlight.ts`, `material-blink.ts`).
   - A material can be activated too (vf 0x140, 0x1801bb7c0): Hammer opens its editor; the browser has no Material Editor and says so.
   - The submenu with one material selected is the Asset Browser's menu of its asset (0x1801bb700); the browser's subset of it is used.
   - Enable / Disable never show: vf 0x168 is 0x18004ff40 (false) in the vtable of every item class. There is nothing to port.
   - The menu starts with "Reset Expanded Categories" and "Reset Category Order" (0x18013d710, 0x180048dc0 cases 8 and 9). They were missing.
   - Keyboard: the tree's class (vtable 0x1813981f0) overrides no key event, so it is Qt's QTreeView: arrows, Home / End, pages, + - *,
     Space, Enter, Ctrl+A, typing a name, with QTreeView's own search (Qt5Widgets 0x1802901d0) (G43) (`lib/qt/tree-keys.ts`, `hooks/use-compiled-keys.ts`).
5. **Vertex attachment tool: searches the level that shows** (0x18029f8d3). A mesh of no level is searched too (G43).
6. **Helpers are written in place at every pose.** Still made per pose: the look's decoding (`md-selected-helpers.ts`) and the tessellation of
   shapes and triads.
7. **The three [I] are closed.** The bone matrices: scenesystem 0x1800fa430, 0x18049a0a0. The Auto level's box starts anew with each pose.
   Two layers of one sequence fire in the heap sort's order (as 0x18006e2c0). Of the functions listed in section 3 only the
   footer had an error: both tooltips are on the zoom-in button (0x180a61b82).
8. **Morphs: ported.** A `.vmdl_c` holds them in MRPH: controllers, rules (FlexOpCode_t), an atlas of rects. The controllers come from the
   sequence (0x1801e60f0), the rules make the weights in the order of the flexes (scenesystem 0x1804b36a0) (G43), the rects are summed and move the vertices (0x1800f8140;
   threshold 1e-5). 81 of 14,062 shipped models have MRPH: 80 agents and `models/chicken_feed/chicken_feed.vmdl`; 48 of them have an
   atlas. Code: `tools/thumbsrv/ModelMorphs.cs`, `lib/vmdl/flex-rules.ts`, `morph-composite.ts`, `../model-animation/pose-flex.ts`, `preview/mesh-morphs.ts`.

Taken over from physics-on-playback (c342fe81) after reading the functions: scenesystem 0x1800fa430, 0x180528020 (float32 instance matrix),
0x1801ef040, 0x1801e6320 / 0x180b44ca0, 0x1802277f0, the resets of p+0x340 in 0x18022b240 and 0x18024b9e0, 0x180b3f910, 0x180b34c40.
Both clocks at 0 after a rebuild (0x180232d40) is what a new player has here. Nothing of physics or cloth was taken.

Checks: unit tests of the ModelDoc, animation and Qt folders, layout check, oxlint. The type check, the thumbsrv build and the browser run (pictures,
console errors, times) wait in the queue; until they ran, no time and no picture of this round exists, and the C# has never been compiled.

## 6. Not closed, because ...

- **Scope props** (AE_CL_CREATE_ANIM_SCOPE_PROP, 0x1801ea4a0, 0x1801ec4a0, 0x1801ece80, 0x1801ed0e0, 0x1801ed250) are not ported: no
  animation of a shipped CS2 model has the event (scan of the ANIM blocks in csgo's pak), so nothing could be compared; an own model with it shows no prop. When one is made it
  ends a running simulation (p+0x410 → 0x1801ec290): the place is named in `preview/preview-player.ts`.
- **Preview State and Re-Roll** (0x180955760, 0x180ba3590) are not ported and were only skimmed (G43): m_pModelConfigList is null in all 14,001 shipped
  models that could be read.
- **Cloth events** (AE_CL_CLOTH_ATTR, _GROUND_OFFSET, _STIFFEN, _EFFECT; 0x1801e3e50, 0x1801e3c80) belong to the physics branch.
- **Event effects**: one that creates its particles on the model of a control point, and "self_with_wearables" with an attachment on a
  child model, are not handled. AE_CL_EJECT_MAG has no consumer in 0x1801eacc0.
- **Blends**: a realtime sequence's own time, the world-space blend (as 0x1804890c0) and the events of weighted cells (as
  0x18006e8c0, 0x18007f6e0) are not made; no shipped model uses them. Map views show the pose the server sends.
- **Morphs**: the lagged second weight (scenesystem 0x18005b530) is left out, its speed is 0 in every shipped model; wrinkle weights are not used; the
  precision of the atlas texture Hammer sums in (0x180053cb0) was not decoded, the browser sums in float32; lip sync (0x1801e6cf0), the
  driven morph lists of body and material groups (0 of 81 models) and the sliders of the Morph Explorer dock (0x180048940) are not made.
- **Bone wizards in the outliner's menu** (0x180006380, 0x180006670, 0x180006b20): the port has none of the three, so they are left out there as in the node menu.
- **Animation captures**: nothing in the browser makes one. **.vnmclip**: Hammer's browser lists none on base CS2.
- **"The remembered layout of the dock"**: 0x18010c0f0 and 0x18010c550 neither store nor restore one.
