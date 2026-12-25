# [I] items closed by agent 3 (2026-12-11)

One line per closed item: doc, item, addresses (hammer.dll 20261112 unless noted), port change or "already matched",
test. Items tried and still blocked are listed at the end with what blocks them.

| # | doc | item | addresses | port | test |
|---|---|---|---|---|---|
| 1 | DISPLACEMENT_TERRAIN §1.5.1 | brush point mapped by the full inverse matrix | 0x180186d51 → 0x180bfde00 → 0x180bfcfe0 (blendps lane 3 = 1.0) | already matched (disp-space.ts toLocal) | features/displacement/disp-space.test.ts |
| 2 | DISPLACEMENT_TERRAIN §1.5.1 | brush normal back through Mw, w = 0, not renormalised | 0x18018778c..0x1801877f5, 0x180bfcfa0 | already matched (disp-space.ts dirToWorld) | features/displacement/disp-space.test.ts |
| 3 | SELECTION §3.3 | cull mode 1 = front faces culled (and the renderbackfaces exception) | 0x1808e9520, 0x181386600, 0x18138a6ff..0x18138a723, 0x18138e12f, 0x180d3b2d0, 0x1808eaac0, 0x1808dbb20 | hit-test.ts: unit-normal side test with \|n·d\| > 1e-10 and the material renderbackfaces bit (`faceSideOk`, `meshTwoSided`) | features/viewport/hit-test.test.ts |
| 4 | SELECTION §2.5 | double-click on nothing closes the top edit scope | 0x1803a6d50, 0x180931b80, 0x18088bc60 (1124: 0x18088bc50), 0x180143e00 | already matched (instance-commands.ts exitActiveScope) | features/instances/active-instance.test.ts |
| 5 | MESH §4.29 Extract | doc+0x98 = the active edit-scope stack (the new node's parent) | 0x180931a60, 0x180931b80, 0x18088bc60, 0x180143e00 | already matched (face-ops.ts extract → newNodeParentOf) | features/instances/instance-index.test.ts |
| 6 | PAINT §1 targets | Selected Objects' 0x180866d90 = selection state, written down the subtree | 0x180866d90 (+0x1f0), 0x18086bf10, 0x18086bf80, 0x18034ae00, 0x180351df0 | targets.ts `inSelectedObjects` (map lookup instead of a scan per ancestor); flood.ts removePaint: same filter (was selection only) and the target-count guard tool+0x148 | features/paint/targets.test.ts |
| 7 | TOOLBAR §2.3 | FUN_180866be0 (pins forced on) = an ancestor world in a load pass | 0x180866be0, 0x18009db60 / 0x180089680 (IsWorld), 0x18092e0c0, 0x180926840, 0x18092e1a0, 0x18088bf20, 0x18088c530 | already matched (pin-follow.ts treats it as false; no edit runs in a load pass) | features/transform-pins/pin-follow.test.ts |
| 8 | TOOLBAR §1.4 (IsNodeVisible) | doc+0x88 is the node always kept = the root CMapWorld | 0x18088bf20 → 0x18092e1a0(doc+0x88), 0x18092e0c0, 0x180089680, 0x1808794d0 | already matched (no world node in the browser document) | features/cordons/cordon-visibility.test.ts |
| 9 | TOOLBAR App. B notes | the same doc+0x88 note in the field list | as 8 | as 8 | as 8 |
| 10 | TOOLBAR §1.4 cordons | consumer of doc+0x678 (visibility dirty) | 0x180883e70 (document frame) → 0x18088db30: full world walk 0x180860620(doc+0x88, 0x180894b60), 0x18085eb20, flag cleared; else the doc+0x660 queue | already matched (visibility derived from the store each render) | features/cordons/cordon-visibility.test.ts |
| 11 | TOOLBAR App. A notes | ShowHelpers' doc+0x678 triggers the full pass | as 10 | already matched | features/helpers/helper-set.test.ts |
| 13 | DISPLACEMENT_TERRAIN port notes | the tool's face set per selection mode (CPolyFaceSelectionSet vf29) | 0x1802e9f40, 0x18091cc80, 0x180cb7dd0, 0x180cb7150, 0x180ca3af0, 0x180922b70, 0x180935350, 0x180923280 | displacement-commands.ts selectionFaces: vertex / edge modes keep fully enclosed faces, object modes only selected meshes, faces filtered by 0x1808dfac0 (edit/selection.ts faceSelectTest) | features/displacement/disp-face-set.test.ts |
| 14 | ASSETBROWSER §2.8 | material drop's +0x160 = selection mode saved at DragEnter, 5 = Faces | 0x180180b60 line 84, 0x18017f770 lines 31–36, 0x180089690 | assign-material.ts noteMaterialDragEnter / materialDropOnFace (was: the mode at drop time) | features/materials/assign-material.test.ts |
| 15 | LOCATOR_TOOL §3.2 | face world plane distance sign for the mesh hover grid snap | 0x180cc2c40, 0x180bfb320, 0x1808afd30 line 121 / 130–133 | already matched (meshHoverPoint passes −d) | features/locator/locator-snap.test.ts (face at z = 40) |
| 16 | CUT_TOOL helpers | rotL (0x180925340) has no translation term | 0x180c01720–0x180c017ba (disassembly) | already matched; now shared as work-plane.ts dirToLocal | features/workplane/work-plane.test.ts |
| 17 | WORKPLANE §4 pivot picker | SnapPoint result 1 = grid, 2 = snap point; picker keep rule | 0x1808af070 lines 53 / 123, 0x1808dbed0, 0x180929510, 0x180b65f10, 0x180366d98–0x180366db8 | already matched; rule shared as pivot-snap-result.ts | features/workplane/pivot-snap-result.test.ts |
| 18 | TOOLBAR App. E §3 | edge set vf58 read line by line; component pivot carry per record flags | 0x180914560, 0x180917a70, 0x1809a8380, vf61 0x18090d340 / 0x180914120 / 0x18091bed0, 0x1800bcfd0 | gizmo-target.ts: the component pivot is carried only by a world translation (not rotate / scale / flag 8) | features/viewport/comp-pivot-carry.test.ts |
| 19 | MESH 0x1808dfac0 face flags | set+0x60 == 1 marks the face quick-hide set (bit 0 writer) | ctor 0x18091b830, 14 direct call sites with edx = 0, vf5 0x18091da60, 0x18089dc60, 0x1808a2a50 | already matched (quickHide.f keys) | features/edit/select-all.test.ts |
| 20 | FAST_TEXTURE §6 window | closing the popup is Finish (the [I] said no close handler) | vtable 0x181e274c8 slot 30 = 0x180289cb0 → 0x18032fbb0 | FastTexturePopup close → popupCloseEvent = finish (was: hide only, tool stayed) | features/fast-texture/fast-texture.test.ts |
| 21 | MESH §4.23 merge tail | quick-hidden faces re-registered after every merge (0x180b1af90 → 0x1809b3ad0 / 0x18089dc60) | 0x180b1af90 lines 44–52, 0x1808d9f50, 0x18089dc60, 0x1808a2a50 | bridge-merge.ts: bit-0 carrier through the merge + ops, commitMerged re-registers (was: the merged-in node's quick-hidden faces showed again) | features/mesh/merge-meshes.test.ts, features/bridge/bridge-merge.test.ts |
| 22 | DISPLACEMENT_TERRAIN §1.5.3 | ring projection: cull mode 2, origin + startOffset, sorted hits, hidden-slot skip | 0x1808e9520, 0x181386600, 0x18138e12f, 0x180d3c670 lines 119–343, 0x1813991e0 (V_qsort 0x180930b10), 0x180cc67a0 | sculpt-brush.ts rayFraction(faceOk, twoSided) from disp-hover (was: both sides, every face) | lib/mesh/sculpt-brush.test.ts |
| 23 | TOOLBAR §2.3 pins | owner+0x3c8 = transform-scope mode, set on the selection and every descendant | BeginScope 0x180850af0 / EndScope 0x180850bc0 (vtable 0x18175bb98), vf57 0x180933760 | already matched for gestures (moving = withChildren(selection)); cascade-scope case noted | features/transform-pins/pin-scope.test.ts |
| 24 | DISPLACEMENT_TERRAIN §1.5.1 | average normal's per-face byte = subdivision level of the first half-edge's corner (loop[1]) | 0x180d03b60, 0x180cc4210, 0x180cc1130, pm+0x1b38 | already matched | lib/mesh/sculpt-brush.test.ts (loop-rotation test) |
| 25 | DISPLACEMENT_TERRAIN smooth helpers | vertex valence counts open edges (ring next(twin(h)) from the vertex's half-edge) | 0x180ca38e0 → 0x180ca3750 | already matched (HalfEdgeMesh.ring) | lib/mesh/vertex-valence.test.ts |
| 26 | DEFORMERS §6 | Path target must share the deformer's root (nearest world / instance-target ancestor) | 0x180a33ce0 lines 51–59, 0x1808651b0, 0x180864c00 | path-follow.ts nodeRoot in fitPathDeformer (was: no test) | features/deformers/path-follow.test.ts |
| 27 | TRANSFORM_PINS §1.2 | +0x3c8 (second marker of row 23) | as 23 | as 23 | pin-scope.test.ts |
| 28 | TRANSFORM_PINS §1.2 | FUN_180866be0 (second marker of row 7) | as 7 | as 7 | as 7 |
| 29 | TRANSFORM_PINS Pin Objects | handle link → vf3(0) re-base only when the resolved node changes | 0x180868070, 0x180b707a0, 0x18092e780, 0x180b6fb90, vtable 0x18175a600 slot 3 = 0x180b45cd0 | already matched | features/transform-pins/pin-objects.test.ts |
| 30 | MISC_COMMANDS §6.2 | a reparented node becomes the new parent's last child (vf62 GetChildInsertIndex −1 for every class but CMapPath) | 0x18084f650, SetParent 0x18084f8e0, 0x1805db370, vf62 0x18009db80 (57 vtables + 8 classes checked), CMapPath 0x18080e620 | hierarchy-edit.ts appendMoved (was: array place kept) | features/hierarchy/hierarchy-order.test.ts |
| 31 | DEFORMERS §3 | a bend under 0.1° resets the handles too (no per-session state) | 0x180c24c20 lines 74–114, 0x180c28240 → jmp 0x180c248e0 at 0x180c285b8, 0x180c248e0 | already matched (rest lattice); the doc's "handles kept" reading was wrong | lib/deform/lattice.test.ts |
| 12 | TOOLBAR App. D nav | nav setters' doc+0x678 = the visibility-dirty flag | as 10 | already matched | features/nav/nav.test.ts |

## Blocked / partly read

- PAINT port notes (0x1808ea6c0 streams on material assign): the function is read (material input names vs the
  stream table, indices 0..2, remove / add); the port's `asks` uses paint attributes instead of 0x181440e20's input
  list, which the browser does not receive. Blocked on a thumbsrv field for that list and on reading 0x181440e20.
- TOOLBAR (line ~885, "gray out" comparison direction): needs the render-system DLL's stencil / blend comparison.
- TOOLBAR §2.2 (vf 0xa0 = world matrix): read as CMapPoint::GetLocalTransform 0x1809eb280 (angles +0xac, origin
  +0xa0) for every node class; whether +0xa0 is parent-relative needs the browser to model parent frames
  (TRANSFORM_PINS.md "Frames"), so the doc's claim is left marked.
- DEFORMERS §7 (local box +0x14c): browser differences that need
  per-session lattice state and per-node local boxes; not started.

Count: rows 1–31 = 31 doc markers turned [D]; rows 9, 11, 12, 27 and 28 are second markers of facts read for rows 8,
10, 23 and 7, so 26 distinct findings. Port changes: rows 3, 6, 13, 14, 18, 20, 21 (quick-hidden faces across
merges), 22 (ring projection cull), 26 (path deformer root), 30 (reparent child order) and the shared helpers of rows
16 and 17. Rows 23–25, 29 and 31 matched already and gained tests.

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- 3: holds (0x1808e9520, 0x18138a6ff, 0x18138e10f, 0x1808dbb20, start of 0x1808eaac0); 0x180d3b2d0 not read.
- 4: holds (0x1803a6d50, 0x180931b80, 0x18088bc60, 0x180143e00).
- 5: holds (0x180931a60: the top of the stack, or null when it is empty); face-ops.ts itself was not opened.
- 20: holds (0x180289cb0, 0x18032fbb0).
- 7, 28: holds (0x180866be0); the other addresses of these rows, 0x18092e0c0 among them, not read.
- 17: holds (0x1808af070); that the gatherers write type 2 was not read again.
- 19: Hammer's side read (0x18091b830, 0x18091da60, 0x18089dc60, 0x1808a2a50) and it agrees with the row; the port's
  quickHide code was not opened, so not checked as a port.
- 23, 27: BeginScope holds; **fixed**: EndScope was missing. When a drag ends the pins run again and store the new offset
  (0x180850af0, 0x180850bc0, 0x180933760, 0x180934600, 0x180851510; pin-scope-end.ts). Commit 3b6ffb06.
- 25: holds (0x180ca38e0, 0x180ca3750).
- 26: holds (0x180a33ce0, 0x1808651b0, 0x180864c00).
- 29: **fixed**: the pin matrices are float32 (0x180bf88a0); the rest holds (0x180868070, 0x180b707a0, 0x18092e780,
  0x180b6fb90, 0x180b45cd0, 0x180b45d30, 0x180b45ec0, 0x180b470d0, 0x180b46fd0, 0x180b43800, 0x180bfa9b0, 0x180bfc760,
  0x180bf51f0, 0x1809eb280, 0x1809eb2c0).
- 31: holds (0x180c24c20, 0x180c28240, 0x180c248e0) for bend-f32.ts; the display version bend.ts was not opened.
- Not checked: 1, 2, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 21, 22, 24, 30 (of 30 only 0x18084f650 was read).

## Independent check, 2026-12-24 (second reader)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted).

- 6: the selection rule holds (0x180866d90, 0x18086bf10, 0x18086bf80, 0x180351df0, part of 0x18034ae00, 0x180193060). On this
  branch Remove skips hidden meshes, which Hammer does not; g27-all already has that right (remove-paint-data.ts).
- 10: holds (0x180883e70, 0x18088db30). 11, 12: hold for the reader of the flag; their setters were not read.
- 14: holds (0x18017f770, 0x180180b60); assign-material.ts, Viewport.tsx.
- 30: holds (0x18084f8e0, 0x18080e620); hierarchy-edit.ts.
- Started, no verdict: 13 (0x1802e9f40, 0x180922b70, 0x180ca3af0 and the first part of 0x180cb7dd0 and 0x180cb7150; nothing
  against the row), 18 (0x180914560 only).
- Not checked: 1, 2, 8, 9, 15, 16, 21, 22, 24, and the port side of 19.

## Independent check, 2026-12-24 (third pass, the rest)

Only addresses read for this check are listed. This replaces the "Not checked" lines above.

- 1, 2: hold (0x180186d2b..0x180186d70, 0x180bfde00, 0x180bfcfe0; 0x18018778c..0x1801877f5, 0x180bfcfa0: columns times x, y, z, no
  fourth, nothing normalised after).
- 8, 9: hold (0x18088c530 passes doc+0x88 to 0x18092e1a0 = "worldspawn"; 0x18092e0c0, 0x180089680, 0x1808794d0, and the end of
  0x180891cd0: a node that fails the cordon test is kept only when it is doc+0x88).
- 13: holds in structure (0x1802e9f40, 0x18091cc80: modes 0 and 3 only for the enclosed test, 0x180ca3af0 = the loop's corner count,
  0x180935350, 0x180923280, first half of 0x180922b70: 0x1808dfac0(face, 3, 1)). The two face collectors 0x180cb7dd0 and
  0x180cb7150 were read only in part.
- 15: holds (0x180cc2c40 stores the distance with its sign flipped, 0x180bfb320 whole, 0x1808afd30 subtracts it).
- 16: holds (0x180925340, 0x180c01720 whole: no +0xc / +0x1c / +0x2c read).
- 18: holds (0x180914560, 0x180914120 whole, 0x1809a8380, 0x1800bcfd0; first parts of 0x180917a70, 0x18090d340, 0x18091bed0).
- 19, port side: holds: quickHide.f plays the quick-hide set, `docHiddenComp` joins it with the flag bit 1 and `faceSelectTest`
  adds the slot test (0x1808dfac0 read to 0x180ccf5b0). 0x18089dc60 read too (adds the faces to the quick-hide set, mode 2).
- 21: holds (0x180b1af90 whole, 0x1808d9f50, 0x18089dc60; 0x1809b3ad0 and most of 0x1808a2a50 not read). bridge-merge.ts drops the
  merged-in node's keys and adds bit 0's faces under the kept node.
- 22: holds (0x1808e9520, 0x180d3c670: cull 2, first kept hit unless flag 8, t over the ray's length, miss FLT_MAX). The skip there tests
  the material slot only (0x180cc67a0 & 5); quick-hidden and set-hidden faces are missing already because the trace's builder
  0x180d3b2d0 leaves out faces with flags & 3, so the port's one test gives the same hits. 0x18138e12f not read again.
- 24: holds (0x180d03b60, 0x180cc4210, 0x180cc1130 whole).
