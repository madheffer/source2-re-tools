# G24 MD_PREVIEW: [I] items closed in the ModelDoc preview and the particle features

Builds: modeldoc_editor / modeldoc_utils / meshsystem / animationsystem / pet / particles 20261124, tier0 20261112. Every
address below is modeldoc_editor.dll 20261124 unless another dll is named. "Was" lines are those of d986b25.

## Closed

### 1. Attachment influence lines, blend and scale
- Was: `web/src/features/modeldoc/components/ModelDocHelpers.tsx:21`, docs/re/MODELDOC_PREVIEW.md:286 and :432.
- Read: 0x180055280 (lines), 0x180055460 (state), 0x1805d0710 (list and divisor), 0x1805cc5c0 (sort), 0x18091ed90 (blend, both
  the ignore_rotation and the rotation halves), 0x180054320 (render), 0x180054780 (target frame), 0x180054c00 (source get),
  0x180079fe0 (+0xd8), 0x180079fc0 (+0xcc), 0x1805d0f60 (+0xc0), 0x18007d510 (+0xb8), 0x1800859b0 (+0xe0), 0x180089590
  (ends with SetLineWidth(0)), 0x180b19a70, 0x180b117b0.
- Valve: up to three influences, weight / divisor (1 for a lone attachment), bone index −2 / −1 / own, blended with the
  identity as object transform. Lines run from the blended origin to each influence's bone in world space; red =
  (int)(weight · 191.0f) + 0x40, green and blue 0x60. Matrix columns times +0x20c when it is not 1, in the render and in the
  manipulator target; the source's angles come from the quaternion +0x210.
- Changed: new `preview/md-attachment-helper.ts`; `md-selected-helpers.ts`, `ModelDocHelpers.tsx`, `attachment-target.ts` use it.
- Second check (2026-12-23), four faults fixed: the blended quaternion (0x18052dd00) is sign-aligned and not normalised; a zero
  vector's log is (0, 0, 1); a disabled ancestor hides an attachment and Folder / Prefab children count (0x1805cbf60); the sort
  is the unstable std::sort. `preview/md-attachment-blend.test.ts` holds 31 results of 0x18091ed90 itself, called in the DLL.
- Test: `preview/md-attachment-helper.test.ts`; values worked by hand from the functions (191.0 = 0x1813fe18c, 5.0 = 0x1813fe114).

### 2. Helper state bit 0x80, the shapes tied to a selected joint or detail layer
- Was: `web/src/features/modeldoc/preview/md-selected-helpers.ts:12`.
- Read: 0x180233c20 (rebuild of +0xbb8; its callers 0x18022e7c0, 0x18022f0f0, 0x1802349f0, 0x180236d60), 0x1805f42d0 (document
  walk), vtable slot 0x240 of all 387 node classes (0x18004ff40 = 0; 0x1806963e0 on the 13 BasePhysicsShape classes), 0x18071ddb0,
  0x18007d510, 0x180059930, 0x18079d6f0, 0x1806196d0 (`shapes`, named by both descriptor builders 0x18079bb90 / 0x18079c570),
  0x1805f4a10 (vf 0xd0), 0x1801b5f50 and slot 0x1a0 (0x1801ba840) for the compiled parts, 0x18022f980 / 0x18020f000 (the bit).
- Valve: a shape gets 0x80 when a selected joint's parent_body or child_body equals its parent_bone (V_stricmp_fast; empty
  equals empty) or a selected detail layer's `shapes` holds its name (CUtlString ==). The bit alone draws the helper.
- Changed: `preview/md-helper-state.ts` relatedShapes, used by helperStates.
- Test: `preview/md-helpers.test.ts` "bit 0x80"; cases worked by hand from 0x1806963e0.

### 3. The sequence slot's slider and its write-back
- Was: `web/src/features/modeldoc/components/SequenceSlot.tsx:19`.
- Read: 0x180132500 (row), 0x1800481c0 (the four Qt slots), 0x180133170 (refresh), 0x180133090 (frame label), 0x1801ee230
  (weight), 0x1801ed4b0 + 0x1801eda00 (sequence), 0x1801ed6c0 + 0x180037840 / 0x1800378a0 (the subtract test), 0x1807a7f00 /
  0x1807a8000 / 0x1807567b0 (class names), 0x1801ee370, 0x1801eebe0, 0x180c12c90 (floorf), 0x180a46d50 / 0x180a46dc0 (palette).
- Valve: the slider is the slot's weight, range 0..100, not a frame range; "Current frame" is the tooltip of a separate label.
  Slider / 100.0f and the edit's toFloat are stored unclamped. A new sequence sets the slot's delta flag from the document
  and resets the playback window.
- Changed: new `preview/sequence-slot-model.ts`; `SequenceSlot.tsx` rebuilt on it.
- Second check (2026-12-23), fixed: the weight edit has a QDoubleValidator without decimals (invalid characters are taken back,
  editingFinished only when acceptable), a text toFloat refuses writes nothing, a slider value out of int range reads 0.
- Test: `preview/sequence-slot-model.test.ts`; values worked by hand from the functions.
- Not in the port's preview record (modeldoc-preview-data.ts, another package): a playing capture's cycle; no code fills that
  record yet.

### 4. The rest of the compiled selection's handler, FUN_18022e7c0
- Was: `web/src/features/modeldoc/preview/compiled-selection.ts:7`.
- Read: 0x18022e7c0 whole, 0x1802349f0 (the document selection's handler, same end), 0x1801ed4b0, 0x1801eda00, 0x1801eed80,
  0x1801fb8e0, 0x18022f980, 0x1805e8600, 0x18075fde0 (AnimBase), RTTI 0x18172a028 / 0x18172a050 (CModelPreviewPart /
  CModelPreviewSequence), 0x180133170 (the reader of +0x4aa).
- Valve: the hash walk only refreshes helper states. Then a selection of one item with a CModelPreviewSequence at or above it
  puts that sequence in the active slot (+0x4ab = 1), or takes the slot back to cycle 0 when it holds it already; +0x4aa follows
  and disables the slot's combo. A document selection of one node at or below an AnimBase does the same (+0x4ab = 0), and one that
  adds nodes empties the compiled selection first.
- Changed: `preview/selection-sequence.ts` (new), `preview/sequence-slot-model.ts`, `compiled-selection.ts`, `ModelDocModel.tsx`,
  `SequenceSlot.tsx` (this also closes the +0x4aa / +0x4ab remark of item 3).
- Test: `preview/sequence-slot-model.test.ts` "the selection drives the active slot"; worked by hand from the functions.

### 5. The selection's %s texts and the line that shows them
- Was: `web/src/features/modeldoc/preview/md-selection-view.ts:8`.
- Read: 0x1802349f0 (loop over the selection), 0x1807a0f90, 0x180620b20, 0x18069b870 (+ accessor 0x18069b120), 0x1806997c0,
  0x1808e7280, 0x1807ac4f0, 0x180729dd0, 0x18062c040, 0x18066bd40 (+ accessor 0x180668f60), 0x18025ad10 (HUD), 0x18025a820
  (frame and text).
- Valve: file texts take V_UnqualifiedFileName; the input texts count renderMeshList, 0 = "(all inputs)". The last true answer
  of the last selected node shows. The HUD puts "Viewing Source Content (no modifiers)", "Physics Preview" and "Bind Pose" before it.
- Changed: `md-selection-view.ts` selectionViewText, new `preview/md-state-text.ts` and `components/ModelDocStateHud.tsx` (mounted by
  `ModelDocModel.tsx`), which also shows "Model Rotation: %0.1f".
- Test: `preview/md-helpers.test.ts` "+0xd48"; texts from the format strings. The drawing itself was not looked at in a browser.
- Narrowed (second check): "ScaleSet %s Active For Preview" does show in Valve after a ScaleSet is selected (0x1802349f0's tail sets
  +0x6d0 and the compiled model's scale set, 0x18091ea10). [I: the browser's compiled preview has no scale sets, so the line
  is never shown.]
- Other parts of 0x18025ad10 stay unported and were never tagged: "Compile Error" (inset 16), the modifiers warning (inset 48),
  the statistics lines 0x18025b490 / 0x18025b700 / 0x18025bfe0.

### 6. Model bounds: colours, dimensions, the turned box
- Was: `docs/re/MODELDOC_PREVIEW.md:251` ("colours not read").
- Read: 0x18020f960 (render), 0x18052e860 → 0x18052e4f0, 0x180b0eef0, 0x180b0e970, 0x180b0e670, 0x180b119f0.
- Valve: hull 0xff6496ff, view 0xffff6464, sequence 0xffffffff (the port had these). The sequence box is the world AABB of the
  turned box, and every box also gets its three dimension lines and lengths.
- Changed: `components/ModelDocBounds.tsx` (it drew an oriented box and no dimensions), new `preview/md-bounds-box.ts` and
  `components/BoundsDimensions.tsx`. The bounds of a playing sequence (0x18091df20) stay the open [I] in ModelDocBounds.tsx.
- Test: `preview/md-bounds-box.test.ts` (corners worked out by hand). The dimension drawing was not looked at in a browser.
- Second check (2026-12-23), fixed: the sequence box goes through the root-motion transform (session +0x340 / +0x350, identity
  until root motion plays: 0x1801e49eb, 0x180233224), not the Model Rotation (+0xd80), which reaches the scene objects only
  (0x1802277f0). Its fallback 0x18091df20 is the union of every mesh, from +-FLT_MAX, without the origin or a mesh group mask.

### 7. PET sequence picker: the camera's projection
- Was: `web/src/features/particles/components/SequencePickerScene.tsx:5`, `docs/re/PARTICLES.md:623`.
- Read (pet.dll 20261124): popup ctor 0x18042d6e0 (0x18042d8bc), CToolSceneCamera ctor 0x1803febb0, 0x1803e4c90, 0x1803e56b0
  (its camera part 0x1803e5d20..0x1803e5ddd), 0x1803ff570, 0x1803d3950, 0x1803ff2c0, 0x1803d3ee0, 0x1803e3490, 0x1803f5d80.
- Valve: orthographic by an explicit byte, scale 1.0, near 5.0 (0x40a00000), far 20000.0 (0x469c4000).
- Changed: the view already drew one unit per pixel; it had three.js's near 0.1 and far 1000, now 5 and 20000.
- Test: none (three constants on a `<Canvas>`); type-checked only.

### 8. The compiled attachment's records: −2, missing bones, weights
- Was: `web/src/features/modeldoc/preview/md-session-transform.ts:14`.
- Read (meshsystem.dll 20261124): 0x18001b620 whole, its caller 0x18001bcf0 (0x18001be24, once per mesh), 0x180009c20 (lower-case
  murmur2, seed 0x31415926), 0x1800397e0 (bone by hash).
- Valve: per mesh, per attachment not already in the table by lower-case name hash: a 0x30-byte record; index −2 when
  m_bInfluenceRootTransform[i] is set (0x18001b8d9), else the bone's index or −1 (with a log line); a −1 weighs 0; the float32
  sum in order; when it is above 0 each weight is divided by it.
- Changed: `recordWeights` in `preview/md-attachment-blend.ts`, used by `md-session-transform.ts` (the port took the raw weights,
  so a missing bone still pulled); `md-compiled-parts.ts` skips later attachments case-blind (it compared exactly). Names and
  bones go through the same hash (`murmurHash2Lower`).
- Test: `preview/md-compiled-parts.test.ts`, values by hand from the function (0.25 / (0.25 + 0.25) = 0.5).

### 9. The asset browser's particle preview: which points it sets
- Was: `web/src/features/particle-sim/system-group.ts:62`, `docs/re/PARTICLE_SIM.md:427`.
- Read (assetpreview.dll 20261124): CToolSceneParticleSystem's ctor 0x1806c6760 (+0xe0 / +0xe1 = 1), its restart 0x1806c7220 whole
  (vf 0x80), tick 0x1806c7e00, 0x1808f4f30 → 0x1808f4d40 (the table's keys), 0x1808f4f40 / 0x1808f4c20 (a point's value),
  0x1808f1cd0; CParticlesLibHost_ToolScene vf 0xb0 0x1800410e0 (returns 1). particles.dll 20261124: definition vf 0x30 0x1800aad90
  (builds 0x1800aa960's table), collection vf 0xe8 0x180036330, vf 0x88 0x180036560 → 0x180036480.
- Valve: after making the collection, each point of the definition's usage table that is not −1 and that the collection uses is set
  to its initial value (per component: the slot's value when the slot is used, else 0) unless that is 0, 0, 0.
  m_controlPointConfigurations is not read.
- Changed: new `particles/tree-cp-usage.ts` (`assetPreviewCps`, over the existing usage table, initial value and used mask), used by
  `ParticleSimScene.tsx` and `particle-thumbnail-render.ts`; `previewControlPoints`, which placed points from the drivers'
  m_vecOffset, is gone; THUMB_VERSION 3 → 4, so the pre-rendered thumbnails have to be made again. PET keeps its own manager.
- Test: `particles/tree-cp-usage.test.ts`; the values are 0x18038c810's defaults (usage 7 → 1, 1, 1; 4 → 0).

## Confirmed, no code change

- `docs/re/MODELDOC_WINDOW.md:648` Export settings: writer 0x180bba900 and reader 0x180bb9e30 on settings +0x108 (0x180249209),
  exportAnimSettings +0x140 (0x18024933d), defaults 0x1802440b0. Table in MODELDOC_WINDOW.md §7.2. Not ported: no export dialog.
- `docs/re/MODELDOC_WINDOW.md:655` Asset menu: 0x180b9d4c0 (session asset through vf 0x68, AssetBrowserSystem vf 0x70, else a
  disabled "(No Asset)"); it was already described in §4.2, the open item was stale.
- `docs/re/MODELDOC_PREVIEW.md:108` FocusCameraOnCursor tail: 0x180102810 whole; `preview/md-camera-focus.ts` does it.
- `docs/re/MODELDOC_PREVIEW.md:317` and `:434` pick ranking and the pan trace: 0x180b547a0 (key, then t), 0x180b516c0,
  0x180b456d0; `preview-tools/scene-trace.ts` does it.
- `docs/re/MODELDOC_PREVIEW_TOOLS.md:1462` the model hit's sort key: 0x180b2b140, 0x180b356b0 (0x180b35ac0), 0x180b40460
  (0x180b40afb): 0, as `scene-trace.ts` has it.
- `docs/re/MODELDOC_PREVIEW_TOOLS.md:600`, `:639`, `:1539`: stale tags; answered in §6.3a (tool +0xac, +0xb4) and ported
  (`cameraLookAtSelection`, 0x180b95fa0).

- `docs/re/PARTICLE_SIM.md:412` the preview dock's grid: assetpreview.dll 20261124 0x180021430 (+0x5a = 1 at 0x1800214ae, handed on at
  0x1800218b4), 0x1806d8800, 0x1806d8770, 0x180021be0 (0x180021d24), 0x18001b230 (0x18001b35d, 0x18001b42e, the vpcf branch
  0x18001ba5e), 0x1806d6700, 0x1806dcaf0 (CToolSceneGrid). Shown for a vpcf, as ported; the comment in
  `ParticleAssetPreview.tsx` had +0x2968 the wrong way round (it suppresses the grid) and is corrected.

- `docs/re/PET_LIGHTING.md:104` the background of a fresh install: assetpreview.dll 20261124 0x180024570 (read, fallback
  0x1806c33c0 = 0x003c3c3c, alpha byte cleared), 0x18002477f (no settings), 0x1800243e0 (write). The default stays.
- `docs/re/PET_LIGHTING.md:170` the saved tone mapping mode: pet.dll 20261124 +0x10c8 / +0x10cc written in 0x1803ef9a0 and
  0x1803f6940 / 0x1803f6950, reached only from 0x180403170 / 0x1804031d0. Nothing saves it; every scene starts at None.
- `docs/re/MODELDOC_PREVIEW.md:221` stale tag: the ground draw (0x180b37640 / 0x180b37130) was ported in an earlier pass.

## Narrowed

- `web/src/features/modeldoc/components/AnimationControls.tsx:38`, the playback commands. Read: 0x180237620 StepBack, 0x180237740
  StepForward, 0x180237880 / 0x180237890 jumps, 0x180237460 / 0x1802374f0 / 0x180237570 play, pause, toggle, 0x180237940 Restart,
  0x180237a80 bind pose, 0x180237af0 loop, 0x180237b80 → 0x1801e65a0 delta, 0x1801eebe0 cycle, 0x1801ee370 last frame, 0x1801eed80
  seek. Ported in `preview/playback-commands.ts` (+ test, frames worked out by hand); the dock's buttons run them. Left: the keys
  (Space, Shift+Left / Right, Home, End, …) must be registered in `modeldoc-actions.ts`, outside this package; the steps' one
  simulation step (session +0xcb8 = 1) and TogglePhysics* / ToggleCloth need Rubikon and the FE softbody.

- `web/src/features/modeldoc/preview/md-neutral-pose.ts:14`, `docs/re/MODELDOC_PREVIEW_TOOLS.md:2151`: the activity list's order.
  Read: 0x180920a40, 0x180920bf0, 0x18091bb90, 0x18091ecf0, 0x1809200d0, 0x180921930; animationsystem.dll 20261124 0x18007ef70,
  0x1800829f0. The table is built in modeldoc_editor.dll, in index order, from each sequence's activity 0 alone. The port took any
  of a sequence's activities; fixed, with a test case. Left: /modelanim (thumbsrv) serves no activities for an animation that has no
  sequence of its own.
- `web/src/features/modeldoc/preview/md-ground.ts:47`: the treadmill velocity. Read: 0x180228410, 0x1802277f0, 0x180b37f00. The
  source is known (the anim tick's root motion, zeroed at the start of each think). Left: the browser preview plays no animation.
- `web/src/features/modeldoc/components/ClipPreview.tsx:23`: clip activation. Read: 0x1800fcbd0, toolframework2.dll 20261124
  0x1800481f0, 0x1800483f0. It opens the asset in its type's registered tool, else a console warning. Left: no such tool here.

## Read, not closed

- `web/src/features/modeldoc/components/AnimSpeed.tsx:11`: 0x1801344f0, 0x1801345d0 (the combo and slider slots: clamp to
  +0x34..+0x38, store +0x30, emit) were read, and 0x1802277f0 multiplies by preview +0x4e0. The path from the signal to +0x4e0
  was not traced, and the browser plays no animation the rate could drive.
- `docs/re/PARTICLE_RENDER.md:117` DAT_18065b043: every rip-relative reference in particles.dll 20261124 is a compare; no store.
  What sets it is still unknown.
- `docs/re/PET_LIGHTING.md:205` m_vDirection's sense: 0x1803fcf30 puts a relatively positioned light at centre − direction ·
  distance, which speaks for "the way the light shines", against the note's reading "towards the light". The node transform and
  the scene system's use of the descriptor (0x18040f7f0, 0x1804a3ce0) were read only in part, and the code
  (`toolscene-lighting/light-rigs.ts:54`) is outside this package. Closed later: I_CLOSED_G24.md item 19 (0x1803fd490).
- Not read, so not listed as answered: MODELDOC_PREVIEW.md's stream / UV popups and auto exposure, `TimelinePane.tsx:20`,
  `pet-scene-settings.ts:26`, `PreviewToolbar.tsx:20`, `ModelDocPrimHelpers.tsx:9`, `vertex-attach-*.ts`, `compiled-cloth*.ts`.

## Independent check, second part (2026-12-24, branch `bugcheck-modeldoc2`)

Read again in the binary, all hold: 1, 4 to 9 (the main functions of each) and of the confirmed rows the export settings (0x180bba900,
0x1802440b0), the Asset menu (0x180b9d4c0), FocusCameraOnCursor (0x180102810), the pick ranking (0x180b547a0, 0x180b516c0, 0x180b456d0), the model
hit's key 0 (0x180b356b0), 0x180b95fa0, the PET background (assetpreview 0x180024570) and the grid flag (0x1800214ae).
Read in part: the ground draw (0x180b37640) and the tone mapping mode (pet 0x1803f6940, 0x180403170, 0x1804031d0; that nothing saves it was not
searched again).
Not read again: 0x18091ed90, pet 0x1803febb0 and 0x1803f5d80, the reader 0x180bb9e30, 0x180b40460, the grid past its flag.

## Third part (2026-12-24, branch `modeldoc-rest`)

Read whole, all hold: the ground draw (0x180b37640, 0x180b37130, 0x180b37f40), 0x18091ed90, pet 0x1803febb0 and 0x1803f5d80, 0x180bb9e30 with
0x180bba900, 0x180b40460 (it passes the hit key 0).
- **The grid past its flag.** assetpreview 0x180021be0 starts its flag at 1, 0x18001b230 clears it on a vmat (0x18001b42e), at 0x18001bb3c and for an
  unknown type (0x18001bbc4); the vpcf branch leaves it. The object (0x1806dca10) and its draw (0x1806dbf82, 600 instructions) are the same code as
  pet's 0x1804000f0 and 0x1803ff5f0, which `PetGrid.tsx` ports: spacing 20, half count 5, white.
- **The tone mapping mode.** The only writers of pet's scene +0x10c8 / +0x10cc are the ctor 0x1803ef9a0 (0 and 1.0) and 0x1803f6940 / 0x1803f6950, reached
  through 0x1803e4220 / 0x1803e4230 from the popup's two slots 0x180403170 / 0x1804031d0. The popup (0x180401810) reads and writes no setting. Nothing
  saves it.

## Recheck, 2026-12-24 (branch `recheck-g24`)

Second reader, every function read again in the decompile against the port. Browser not run.

- 2: **holds** for the shape test (0x1806963e0, 0x18071ddb0), the rebuild 0x180233c20, the walks 0x1805f42d0 and 0x1801b5f50, and 0x1801ba840.
- 3: **wrong in three points, fixed** in b3beaf5e; the rest holds (0x180132500, 0x1800481c0, 0x180133170, 0x180133090, 0x1801ed6c0).
  - The cycle belongs to the slot, not to the sequence: 0x1801eed80 writes all four layers and +0x534 of the active slot only. A new
    sequence (0x1801eda00) goes on at the slot's own +0x534, where the port showed frame 0.
  - A weight (0x1801ee230) gives the slot's layer the +0x534 of the *active* slot.
  - A name the model does not have, "" too, is index -1, which 0x1809200d0 turns into the model's first sequence; names compare case-blind.
  With it the "[I]" of `node-widgets/extract-motion.ts` on a playing capture is gone. No code fills this preview record yet, so nothing of
  row 3 shows in the browser today.
