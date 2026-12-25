# ModelDoc: the preview plays an animation (branch modeldoc-playback, 2026-12-25)

Read a second time in I_CLOSED_G39_PLAYBACK_RECHECK.md, which corrects this file; the points it closes are marked below.

modeldoc_editor.dll 20261124 unless a file is named; "as" is animationsystem.dll 20261124. Base next-int 279f1e3a. Code paths are under
`web/src/features/modeldoc/`. p = the compiled preview (session +0xbd8), S = the session. Checked with unit tests and the layout
check only: no browser run, no timing, no thumbsrv build.

## 1. What the preview plays

| read | answer | port |
| --- | --- | --- |
| ctor 0x1801e4749, load 0x1801e7960, 0x18091b880 | Always the compiled model's sequences. Slot 0 without a name takes the default sequence at weight 1: the neutral pose activity or `tools_preview`, else ACT_IDLE, the last `idle`, the first with "idle" in its name, the first. Not playing, loop on, speed 1.0 | `preview/preview-build.ts` |
| reload 0x1801f0e60, 0x1801eda00 | The new preview takes over playing, loop, bind pose, speed, slots and pose parameters; the slots are set again by name at the cycle they kept, the playback window is 0..1 again | `preview/preview-build.ts`, `preview-rebuild.ts` |
| 0x1801eda00 and its callers | Selecting an animation node puts its sequence into the active slot by the selection rule that was there | `preview/selection-sequence.ts` |
| as 0x1804ab9c0, 0x180474870, 0x180487fb0, 0x1804820d0, 0x18047e670, 0x1804919e0, 0x1804806f0 | The layers' order: fetch at weight 1, slerp, add for a delta slot, then the autoplay sequences | `../model-animation/pose-blend.ts`, `pose-fetch.ts` |

## 2. Time, controls, ground

| read | answer | port |
| --- | --- | --- |
| think 0x180228410, 0x1802277f0 | dt from Plat_FloatTime as a double, no upper limit; the step is (float)(dt · speed), 0 while paused | `preview/preview-player.ts` |
| as 0x18006e8c0, 0x18006f3f0 | cycle = rate · dt + cycle in float32; Loop on wraps every sequence, Loop off stops at 0 / 1 (mode +0x88 = 2) | `preview/preview-controller.ts` |
| 0x1801ef6d0, 0x1801edea0 | Limit Playback seeks the active layer back into the window by what it is over; a seek keeps its motion for the treadmill | `preview-controller.ts`, `preview-seek.ts` |
| as 0x18007d190, 0x1800833f0, 0x18048ed90 | The root motion between two cycles, blended by the layer's weight; treadmill: the tick's motion goes to the ground, else the node stands at it (with Initial Offset in front) | `lib/vmdl/extracted-motion.ts`, `preview-controller.ts` |
| 0x180b37f40, 0x180b37640 | The ground's [I] "v stays 0" is closed: it moves and turns with the tick's motion | `preview/md-ground.ts` |
| speed 0x180133d50, keys, 0x180237460 .. 0x180237940 | .1 .25 .5 1.0 1.5 2.0, default 1.0; Faster / Slower do nothing in this build | `preview/playback-actions.ts`, `components/AnimSpeed.tsx` |
| 0x180b43000, 0x180b42640, 0x180b2fc30, 0x180b3eaf0, 0x18020f960 | Bones, attachments, hit boxes, the transform block, skinned snapshots, Create Attachment From Vertex, the picking triangles and the sequence box read the pose on screen | `preview/md-live-pose.ts`, `posed-model.ts`, `md-bone-pose.ts`, `md-bounds-box.ts`, `hooks/use-snapshot-draws.ts`, `hooks/vertex-attach-session.ts` |

## 3. The Timeline dock

| read | answer | port (`timeline/`) |
| --- | --- | --- |
| node vf 0x290 / 0x298 | A node has 0, 1, 2 or 4 frames; events by their class's length and ease keys (0x1807be4e0, 0x1807c0330) | `item-frames.ts`, `event-frames.ts`, `curve-remap.ts` |
| rebuild 0x18010b230, update 0x18010db50 / 0x18010bdf0 | Frames = last frame + 1, length 0x1801ee9d0 in seconds (the port had called it fps), the window as viewport; an edit keeps the rows | `timeline-build.ts`, `components/TimelinePane.tsx` |
| 0x180a5ec20 .. 0x180a61fc0 | Drag moves the selected items; a handle one time, an ease two; Ctrl leaves the frame grid; the preview goes to the dragged time unless N is held | `timeline-widget.ts`, `timeline-drag.ts`, `timeline-mouse.ts` |
| 0x18010ce50, 0x18010d3c0, 0x1805e2a30 | Steps "Select From Timeline", "Timeline Edit" (one for each selected item), "Timeline Activate" | `timeline-session.ts` |
| 0x18010d590, 0x18010de90 | Right click on items: the node menu; elsewhere: add below the playing animation | `timeline-menu.ts` |
| 0x180a93dd0, 0x180a938d0, 0x180a97ed0, 0x180a61300 | Item shapes, ruler steps (30 px a number), footer | `item-geometry.ts`, `timeline-scale.ts`, `timeline-paint.ts` |

## Confirmed with vectors from the binary (unicorn)

0x180efa470 (curve), 0x18052e860 (box), as 0x18048ed90, 0x1804919e0, 0x1800833f0: bit for bit. The first run found the slerp's
correction summed in another order than the binary; it is fixed. Unicorn adds DPPS left to right, a CPU in pairs: the scripts
replace that instruction.

## Hammer behaviour left out on purpose

- A curve node (AnimForceBoneScaleLerp / Set) dragged by more than its length in one mouse move: Hammer writes after each single time, so the
  curve is turned around, and when its ends meet it is lost without a message. The port writes once per move from the node as the
  drag found it. A curve domain without height gives NaN slopes in Hammer; here the slopes stay.
- A seek with no preview crashes Hammer; here it does nothing.

## Not closed

- Scope props of animation events are not made. [G39: body groups, sounds, effects, blended sequences, morphs and bone-merged models are done.]
- Animation captures and the .vnmclip preview (p+0x6c8) do not play: nothing in the browser makes or loads them here.
- Source animations (.fbx, .dmx) are never played by this preview, so no loader was written: an edited AnimFile shows after the next compile.
- [G39: closed] Skinning took the model's bind pose for the inverse; it takes the matrix stored with each mesh.
- The channels a frame writes are exact only with this branch's thumbsrv (`ModelAnim.cs`). With an older one a delta animation's
  bone that stands exactly at the reference pose counts as not written.
- [G39: wrong] 0x180b469e0 scrolls no rows: it slides the viewport's scene grid, which ModelDoc never shows. The dock remembers no
  layout (0x18010c0f0, 0x18010c550).
- [G39: closed] The view draws the chosen LOD, material group and body groups.
