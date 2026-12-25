# ModelDoc notes answered on branch modeldoc-notes (2026-12-25)

modeldoc_editor.dll 20261124 unless a file is named. Base 66893efa; line numbers are those at that commit. "PT" is
MODELDOC_PREVIEW_TOOLS.md; code paths are under `web/src/features/modeldoc/`. Checked with unit tests only: no browser run, no build.

## Port changed

| marker | read | answer | port |
| --- | --- | --- | --- |
| PT:253, helper vf 0x48 of the cloth classes | 0x18006b830, 0x18005e5c0, 0x180b20db0, 0x180062130, 0x180b21980 | A cloth node tests a sphere; a ClothChain its rods as segments and its selected cells' spheres | `preview-tools/helper-lasso.ts`, `helper-lasso.test.ts` |
| found while reading PT:253, LassoApply | 0x180255f70 (0x18025613e, 0x1802560bd) | A helper with vf 0x40 = 0 is stepped over; a node with state 0 is not asked | `preview-tools/selection-tool.ts` |
| PT:62, "busy / popup test" | 0x180852b00; setters 0x180b96610, 0x180b96680, 0x180b96830, 0x180b968c0, 0x180b96a60, 0x180b97260, 0x180b97330; clear 0x180b963c0; 0x180b95844 | A camera command has moved since its press: no hover hits then, and the speed wheel needs a drag that has moved | `preview/md-camera.ts`, `hooks/use-preview-input.ts`, `hooks/use-preview-tools.ts` |
| PT:1554, selection bounds | 0x18022acf0, 0x1805e88d0, 0x1805eb850, 0x180056ca0 | A selected bone has a box. The old note (no bounds) had read another vtable | `preview/md-bone-pose.ts`, `md-selected-helpers.ts`, `md-helper-table.ts`, `md-bone.test.ts` |
| found with it, the bone of a helper | 0x180228af0, 0x1801e8ff0, 0x180228c80 | A DefineBone is placed from its own attributes before the next compile; an empty name is the object transform | `preview/md-bone-pose.ts`, `md-transform-block.ts`, `md-session-transform.ts`, `md-bone.test.ts` |
| `props/prop-choices.ts:73`, stream_name and from_name | 0x1808294f0, 0x1808295e0, 0x180822a40, 0x1808226a0, 0x1808381e0, 0x1808388a0, 0x180838f10, 0x180826420, 0x18008ab00, 0x18008b340, 0x180b7bd40 | The names of the streams of the mesh the modifier gets, before its own change; a disabled one: the final mesh; one directly in a list: the first sibling with streams; then the own value | `props/stream-choices.ts`, `stream-choices.test.ts`; `given` in `mesh-source/md-op-input.ts`, `md-view-mesh.ts` |

Limits of the last row: behind an op whose Apply is not on this branch the mesh is not known and only the own value shows. Hammer adds up
the names of several evaluations until the list is shown once; here it is always the state now. In a list, a sibling whose mesh is not
known is stepped over. On the merge with convert-export-next, `given` in `md-op-input.ts` must be set before the
modifier runs: there `held` is set after it. No vectors from the DLL: the test meshes are the port's own.

## Read, port was right

| marker | read | answer |
| --- | --- | --- |
| PT:67 | 0x180103c30 (0x180103e07) | The cursor is set every frame from the tool's vf 0x88; null → a default cursor |
| PT:81, 86 | 0x180255180, 0x180255260, 0x180b0b640, 0x180225160, 0x180253c40 | +0xc8 is the manipulation mode; the dtor |
| PT:193 | 0x1805e74e0, 0x1805e5aa0, 0x1805e5910 | The two selection events. Its end calls an empty function on the changed nodes (read 2026-12-25) |
| PT:246, 255, 257 | RTTI vtables; 0x18005ed60, 0x1800320f0 | The classes behind the pick draws; only ClothChain overrides vf 0x68; vf 0xa8 is empty everywhere |
| PT:391, 442, 443 | 0x180b46a00, 0x180b1b410, 0x180b1b3d0 | Pixel to ray; camera position and angles |
| PT:527, 532, 534, 568 | 0x18022f8e0, 0x1800f62c0, 0x180a5be00, 0x180139b90, 0x1800f9400, 0x18013fb90 | Deselect All; the outliner's answer to pick events |
| PT:600, 629 | field records at 0x181721b10; 0x18029e6d0 | The options' offsets; a member copy |
| PT:704 | 0x1802a1770; resourcesystem 0x180008220 (I_CLOSED_G26_HAM.md) | The byte is the resource's error flag |
| PT:796, 1335 | callers of 0x18069a320, 0x1806a2f70, 0x18061f4d0, 0x180698dd0, 0x18020bf30 | Who evaluates the mesh ops, and when |
| PT:798, 1336 | 0x1806c9910, 0x1806c78d0 | The revision is a content hash |
| PT:1224, 1228, 1337 | 0x180564ef0, 0x180b275f0 | The UV mesh; the special render states |
| PT:1235, 1251, 1340 | 0x1807063e0, 0x1806c5db0 | selection_mode is +0x360; +0x35c starts at (0, 0, 0) |
| PT:1266, 1267 | 0x180076f10, 0x180077e50 | The vertex map's edges and faces. The helper is not drawn in the browser |
| PT:1314, 1323, 1362 | 0x1807005f0, 0x180b1b980, 0x180b1b960, 0x180b4c640, 0x180b4c620 | Stream type 0xc; camera setters; the view's small slots |
| PT:1424, 1606 | 0x180b39c20, 0x180b1a750, 0x180b3d8b0, 0x180b516c0 | How a trace finds its handlers; the key of a hit |
| PT:1456, 1609 | 0x180b41ea0 and its eleven callers | The preview scene holds none of the CToolScene helper nodes, while no economy item is previewed (corrected 2026-12-25) |
| PT:1516, 1533, 1611 | 0x180b97d10; toolframework2 0x18004c300, 0x18004c2e0, 0x180046291, 0x1800462bd | g_pToolFramework2's two settings; ResetMoveSpeed |
| MODELDOC_PREVIEW.md:43 | 0x18024caa0, 0x1801ebc40 (0x1801ebf33) | Source Content View: the compiled model's mesh mask is 0 |

Note corrected against the code: SAVED_CAMERAS.md had the fly toggle's gate the wrong way round (hammer.dll 20261112 0x1814a5610,
ModelDoc 0x180b963f0): turning on is refused while the setting allow_fly_mode_2 is off, and off is its default.

## Stale, answered elsewhere

PT:154, 185, 231, 254, 303, 311, 312, 376, 429, 488–493, 503, 513, 546–561 (all but the functions named there), 569, 585, 618, 635–641, 649,
651, 715–721, 1209, 1289, 1310, 1450, 1681, 1695, 1724, 1739, 1742, 1813, 1819, 1831, 1839, 1848, 1849, 1887, 1958, 1960, 1982, 2023,
2030, 2044, 2233, 2463; MODELDOC.md:215, 230, 266, 513 (and most of 512); MODELDOC_PREVIEW.md:301, 484; `components/SoundPicker.tsx:11`. Each line now names where.

## Not closed

Whole features that are not ported:

| feature | markers | needs |
| --- | --- | --- |
| Animation playback | `AnimSpeed.tsx`, `md-ground.ts`, `SoundEventPreview.tsx`, MODELDOC.md | A sequence player on the compiled model, with root motion; then the sound and mouth of a sequence |
| Timeline items | `TimelinePane.tsx`, MODELDOC_PREVIEW.md:400 | The vf 0x290 outputs of 12 classes and the item widget 0x180a5e0c0, not read |
| Compiled preview and its config system | `PreviewToolbar.tsx`, `BoneMergeTool.tsx` | The model config rolls (0x180ba3aa0, 0x180ba3cc0, 0x180955760) and attached models |
| Selection of parts of a node | PT:2619, `md-cloth-chain-helper.ts` | Entries {type, node, row} in the selection, undo and all readers of 0x18074e860 (PT §14.22) |
| Helper classes with no drawing | PT §14.23 (list) | Their vf 0x70 / 0x80 / 0x88; for the mesh op ones also the op's output mesh in the preview |
| The compiled preview's own helpers | PT §14.23 | The CModelPreview* builders beyond the bones, and their part in the framing |
| Compile debugger | `ModelDocMenuBar.tsx:168`, MODELDOC.md:517 | An in-process compiler: not possible with resourcecompiler.exe |
| Asset rename dialog | `ModelDocMenuBar.tsx:171`, MODELDOC.md:518 | assetrename.dll, not reversed |
| Sound operators, Duplicate soundevent | `sound-play.ts`, `sound-event-picker-dialog.tsx` | soundsystem.dll 0x1801dac20; a write into the addon's content |
| BreakPiecePreview, ChildDocumentViewer, ImpostorEditor | their `.tsx` | Opening a model from content; the finalize step (loader utils vf 0x60) and a capture render |
| GroomInfo, PrecomputedTransmissionEditor | their `.tsx` | An alembic reader (the writer of node +0x170 is not found); the source loader's vf 0x58 path and the SH bake |
| PhysicsShapeEditor's mass preview | its `.tsx` | A one-node physics compile (resource compiler vf 0x68) |
| The other 65 wizards | `model-archetypes.ts`, MODELDOC_OUTLINER.md:423, MODELDOC.md:219, 488 | One run each |
| Prefab instancing | `modeldoc-error-list.ts`, MODELDOC_DOCUMENT.md:340, MODELDOC_OUTLINER.md:473 | The prefab's evaluate and clone rules 0x180750f00 |

Waiting on the unmerged branch convert-export-next, which has the mesh ops' Applies and the skeleton they build: PT:1308, 1332;
`mesh-op-buttons.ts`, `GenericButtons.tsx`, `material-group.ts`, `widget-inputs-load.ts`, `replace-node-dialog.ts`, `outliner-skeleton.ts`,
`pick-lists.ts`, `pick-names.ts`, `pick-nodes-dialog.tsx`, `picker-go-to.ts`; MODELDOC.md:236, 264; MODELDOC_OUTLINER.md:478. That branch
still has to use them in these files.

Single points:

| marker | left |
| --- | --- |
| PT:1066 | The result depends on heap and stack bytes that are never written: unanswerable |
| PT:558 (§5.4) | Eleven helper functions known only by their use; nothing waits on them |
| MODELDOC_DOCUMENT.md:365, compile mode | Followed to the resource compiler's context +0x60 (assetsystem 0x1800cf210, resourcecompiler 0x1801897c0). 0 and 1 also unpack a map's VPK; the other readers were not traced |
| MODELDOC_DOCUMENT.md:343 | No loader for .vmodel_template was found |
| MODELDOC_COMPILE_SOURCES.md:51, 102, 124 | No function read in this pass |
| `modeldoc-compile.ts` | The asset's compiled state: no route serves the dependency fingerprints |
| `compiled-attrs.ts` | Mesh (0x1801b11d0) and 26 cloth classes. See I_CLOSED_G41_MODELDOC_NOTES.md |
| `ClothChainTable.tsx` | Cell messages, and Qt's header behaviour |
| `ImportFilterEditor.tsx` | The marked mesh needs the MeshFileReference helper |
| `archetype-checks.ts` | Eleven checks CS2's model_archetypes.txt does not name |
| `node-rename-refs.ts` | The count of updated nodes misses source file members |
| `md-mesh-pick.ts`, `use-issue-blocks.ts` | How often Hammer evaluates between two picks; when a reload lands (thread timing) |
| `modeldoc-layout.ts` | Qt's size hint pass |
| the other tagged lines of MODELDOC.md and MODELDOC_OUTLINER.md | Looked at, no function read |

Physics and cloth simulation markers were not touched: PT:1102, 2057, `AnimationControls.tsx:61`, `md-transform-block.ts:19`,
`selection-tool.ts:13`.

## Counts

By tagged line at the base, legends (7) and physics (5) left out. Documents (MODELDOC*.md, 171 lines) and code (46 lines):

| kind | PT | other docs | code |
| --- | --- | --- | --- |
| stale, answered elsewhere | 66 | 6 | 1 |
| read, port was right | 40 | 1 | 0 |
| port changed | 3 | 0 | 1 |
| not closed | 5 | 41 | 41 |

The port changed in six places; two of them had no tag of their own.

## Independent check, 2026-12-25 (second reader, branch recheck-g29)

The functions were decompiled again and compared with the port.

Corrected:

| row | functions | what was wrong |
| --- | --- | --- |
| stream_name, from_name | 0x1808294f0, 0x1808295e0, 0x180822a40, 0x1808226a0, 0x1806a0650, 0x1806a3160, 0x1806a2f70 | An empty list after the evaluation takes the final mesh's names; the parent is not one of the nodes looked at; a modifier below a VSNAPFile reads that file's mesh. Below a VSNAPList Hammer reads the MeshStreams helper's snapshot (0x18008dc30, 0x1806a33a0): ported, I_CLOSED_G28_VSNAP.md |
| PT:1554 selection bounds | 0x18022acf0, 0x1805e88d0, 0x1805eb850, 0x180056ca0 | A selected bone without a drawing had no bounds and no gizmo. Left: the compiled preview's selected nodes (+0x470) in the union |
| PT:527, 532, 534, 568 Deselect All | 0x18022f8e0, 0x1800f62c0, 0x180a5be00, 0x180139b90, 0x1800f9400, 0x18013fb90, 0x18013de30 | Deselect All also empties the compiled preview's and the input skeleton's selection; a press on the compiled outliner's empty area is Deselect All |
| MODELDOC_PREVIEW.md:43 | 0x18024caa0, 0x18024cb20 | Switching Source Content View on empties the compiled selection. Left: it also stops preview physics (0x1801ea7a0) |
| PT:1456, 1609 | 0x180b41ea0, 0x180be4790, 0x180be5600, 0x180be58a0, 0x1801e6970 | Note only: the callers with flag 3 belong to the economy item preview |
| PT:193 | 0x1805e74e0, 0x1800320f0 | Note only: the end is read and does nothing |

Confirmed in full: PT:253, PT:62 (the busy camera; not settled: whether a camera command's drag starts at 5 px or at the first
move), the helper bone (0x180228af0, 0x1801e8ff0, 0x180228c80), PT:67, 81, 86.

Confirmed by a spot read of the named functions: PT:391, 442, 443, 600, 629, 798, 1224, 1228, 1235, 1251, 1314, 1323, 1336, 1340,
1362, 1424, 1606.

Not read again: PT:246, 255, 257, 704, 796, 1266, 1267, 1335, the toolframework2 part of 1516, 1533 and 1611, and the rows
that are answered by another document.
