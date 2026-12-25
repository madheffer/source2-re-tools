# ModelDoc notes closed on branch modeldoc-markers (2026-12-24)

modeldoc_editor.dll 20261124 unless a file is named; PE = propertyeditor.dll 20261112, MU = modeldoc_utils.dll 20261124. Paths are under
`web/src/features/modeldoc/`; lines are those at bced03e0. The port was tested with unit tests only: tsc, a build and a browser were not run.

## Closed

| marker | read | answer | port |
| --- | --- | --- | --- |
| `components/NodeEditorDock.tsx:8` the node's messages | 0x1800dc670, 0x1800dada0, 0x1800dc260, 0x1801fdf10, 0x1801fcbe0, 0x1801fede0, 0x1800dbb20, 0x1800dbf20 | A box above the properties, four lines high (76 px), with the errors and warnings of the shown node; hidden when there are none | `NodeIssuesBox.tsx`, `nodeIssues` in `modeldoc-error-list.ts` |
| `props/prop-row-menu.ts:8` [O] Copy, Paste, group menus | PE 0x180017400, 0x180017880, 0x180017b50, 0x18001dd60, 0x18001d2d0, 0x18001d930, 0x18001dba0, 0x180015ad0, 0x180038a80, 0x180039a20, 0x1800365c0, 0x1800368c0, 0x180016180, 0x18001b090, 0x18001b1d0, 0x1800144e0, 0x180014790; 0x180aa5750, 0x180b892e0, 0x180b88930, 0x180aa5820 | Copy writes the row's value as KV3 text, Paste reads it back; a group header has its own menu; Shift on a toggle reaches the rows below | `props/row-clip.ts`, `props/group-open.ts`, `hooks/use-row-menu.ts`. The row selection is left, see "Not closed" |
| `props/prop-choices.ts:71`, the `select_meshids` third | 0x1806c9770, 0x180618fa0, 0x18054ffa0, 0x18054f7f0 | The mesh IDs of the mesh the op gets | `props/mesh-id-choices.ts` |
| `ModelDocEditor.tsx:44` [O] bounds in the status bar | 0x180109f30, 0x180109bf0, 0x1800ded30, 0x1800d59b0, 0x18022acf0, 0x1805e88d0, 0x1805eb850 | The size of the selected nodes' box, written when the selection or a node changes | `preview/md-bounds-label.ts`, `hooks/use-preview-helpers.ts` |
| `ModelDocAxisOrigin.tsx:3` [O] the turned model's axes | 0x18020b9a0, 0x180224c87, 0x180228410, 0x1801ef6d0, 0x1801ef040, 0x180b0e340 | With a Model Rotation the plain axes are half as long and a second set shows the model's own axes | `ModelDocAxisOrigin.tsx` |
| `node-widgets/widget-inputs.ts`, source mesh rows and messages of the import filter (note in the header, no tag) | 0x180159ee0; MU 0x180061ad0, 0x1800621e0 | The rows are the file's Mesh nodes; the box shows the loader's errors and warnings, also when the file fails | `node-widgets/source-imports.ts`, `ImportFilterEditor.tsx` |
| the same header, Replace Mesh Materials' rows | 0x18015e1e0, 0x18061ce80, 0x1806224c0, 0x180621a00, 0x18054f7c0, 0x18061b730, 0x18061b9f0 | The materials of the meshes the filter keeps, each once, then those of the appended files; one list for all files of a mesh list | `sourceMaterials`, `material-group.ts` |
| `components/SoundEventPreview.tsx:1`, "the browser has none loaded" (no tag) | 0x180107090, 0x180108550, 0x180107ed0, 0x180108e40 | The list is the game's sound events. "VSND Only" starts checked, Mod and Resource File are hidden, a header click sorts. The resource text is cut only at a leading "soundevents/", case-blind; the hide flag is case-blind | `SoundEventPreview.tsx`, `sound-event-model.ts` |

## Narrowed, marker kept

| marker | read | done | left |
| --- | --- | --- | --- |
| `node-widgets/material-group.ts:119` Replace Materials' names | 0x1807043f0, 0x18015e1e0 | The names are the used entries of the mesh the op gets (`node-widgets/op-materials.ts`) | With an op before it that is not ported the mesh is not known: every remap shows "Unused" |
| `node-widgets/widget-inputs-load.ts:5` default material list | 0x18020d740, 0x18020d3b0, 0x18020bf30, 0x1800b1ad0 | What builds the list is known: the entries of each input file's mesh after its ops, unique, sorted by V_stricmp_fast | The final mesh of a file, the names at +0x480 (writer not found) and which nodes become input files (+0x448) |
| `components/SoundEventPreview.tsx:21` the selected row | 0x180107d50, 0x1801094a0, 0x1801ed4b0, 0x1801eda00 (not read), 0x1802374f0 | A selected row puts "vsnd:<path>" in the preview's sequence slot and restarts playback | The preview plays no sequence. The arrow keys (0x180106ef0 for Space) are left too |
| `node-widgets/mesh-op-buttons.ts:15`, `components/node-widgets/GenericButtons.tsx:6` | 0x1806f22f0, 0x1806f2cd0, 0x1806f23d0, 0x1806f2a20, 0x1806c7390, 0x1806f1a70 (first part), 0x1806c8e40, 0x1806f1790, 0x180567880 | Formulas below | The Applies of these ops are on branch convert-export; without them the op's mesh and selection are not known |
| `components/node-widgets/ImportFilterEditor.tsx:9` hovered mesh | 0x180159c60, 0x18008b4e0 | The name goes to the RenderMeshFile's preview helper, which draws that mesh marked | The browser has no helper that draws a file's source meshes  (closed later: I_CLOSED_G41_MODELDOC_NOTES.md) |

The fit buttons, with lo / hi the box of the vertices:

- Duplicate Faces: the selected faces' vertices, all vertices when no face is selected. Vertex Translate: the selected vertices, none → nothing.
  Both: d = (lo + hi) · 0.5 − position (+0x340); translation_pivot (+0x358) += d, then position += d.
- UV Map Box: the selected faces' vertices, none → nothing. lo − 0.01, hi + 0.01. Button 1 also grows every axis to the longest: centre ± half of the longest
  side, never smaller than the box. angle = 0, position = the centre, box_dimensions = hi − lo.
- Vertex Transform with no Vertex Transform above: button 0 every row of the position stream, button 1 the selected vertices; ± 0.01; angle = 0, position =
  the centre, box_dimensions = hi − lo.
- Each does nothing when the mesh has no position stream (type 0xc).

## Not closed

| marker | what is missing |
| --- | --- |
| `props/prop-choices.ts:71` stream_name, from_name | 0x1808295e0 and 0x180822a40 are read; 0x1808226a0 is not, and the source mesh here keeps no stream names. Since 2026-12-24 a source mesh read with streams keeps them named (`mesh-source/md-dme-streams.ts`); these lists do not read them yet |
| `props/row-clip.ts` [O], new | A click selects rows in Hammer (PE 0x180038240), and Copy / Paste take all of them; here they take the clicked row. The middle double click on a label (raw names, editor +0x100) is not ported |
| `sound-event-model.ts` [I], new | An event with several files shows its first one in Hammer (vf 0x198 with index 0). The generated file names a file only for one-file events, so 437 events are hidden by "VSND Only". `tools/thumbsrv/ModelDocData.cs` must write the first name; soundsystem.dll was not read |
| source-file skeletons: `outliner-skeleton.ts:75`, `props/pick-lists.ts:31`, `node-widgets/pick-names.ts:25`, `pick-nodes-dialog.tsx:13`, `hooks/picker-go-to.ts:12` | 0x18020e380, 0x1805f0930 and 0x18020bf30 are read. The skeleton comes out of the file's walk (0x18061f4d0); its bone part is on branch convert-export |
| `components/MdValueEditor.tsx:12` several asset types | 0x180aaadb0 read: every type of the list is allowed. The asset list here holds no source files (dmx, smd, fbx), so there is nothing to pick. The related-file line was not read |
| `node-widgets/source-imports.ts`, behaviour named in its header | Geometry caches (`.abc`) are not read: a groom or geometry-cache file shows no rows. A source file is read once per page |
| all other notes of the batch | Not examined past their text: no function was read for them here. They need a source animation loader, animation playback, a compile dependency route, local programs, or are descriptive |
| physics and cloth notes | Not touched |

## Stale notes

- `node-widgets/widget-inputs.ts` header: "nor imports FBX / DMX scenes into ModelDoc yet". The source loader exists (`mesh-source/`).
- `modeldoc-preview-data.ts`, `useSoundEvents`: "the browser has no soundevents source yet". `props/sound-events-data.ts` loads them.

## Second pass (branch modeldoc-markers-2, 2026-12-24)

MU = modeldoc_utils.dll 20261124, PE = propertyeditor.dll 20261112, others modeldoc_editor.dll 20261124. Unit tests only: tsc, a build and a
browser were not run. This section replaces the rows above on stream names, `row-clip.ts`, `sound-event-model.ts` and several asset types.

### Closed

| marker | read | answer | port |
| --- | --- | --- | --- |
| `AnimFileReferenceEditor.tsx:9`, `Blend1DEditor.tsx:11`, `Blend2DEditor.tsx:17`, `anim-file-ref.ts:119`, `anim-file-ref.ts:129`, `props/prop-values.ts:14` (6) | MU 0x180062620, 0x18013d500, 0x18013f030, 0x18013f350, 0x1805d42a0, 0x1805d4b00, 0x18013e9a0, 0x18001f2a0, 0x180020550, 0x18006c320; 0x18021f1a0 | Frame count and rate come from the source file | `mesh-source/md-source-anim.ts`, `md-smd-anim.ts`, `lib/mesh-import/fbx-anim-range.ts`, `node-widgets/source-anims.ts`. FBX rounding was compared with the SDK's DLL on 388 boundary values. Messages name the content path, not the disk path |
| `sound-event-model.ts:3` | 0x180108550; soundsystem.dll 0x1800520a0, 0x180051e00 | An event with several files shows the first | `tools/thumbsrv/ModelDocData.cs`; the generated JSON has to be rebuilt |
| `props/sound-events-data.ts:15` | 0x180bb2590 | With an addon the base game's events are outside the mod | `props/sound-picker-model.ts` |
| `components/SoundEventPreview.tsx:10` | 0x180106ef0 | Qt's item keys; Space is swallowed | `soundKey` |
| `props/row-clip.ts:12` | PE 0x180038240, 0x180017880, 0x180017b50, 0x18001d2d0, 0x180039a20, 0x180038990, 0x180038e60, 0x1800388f0, 0x180036e50 | Click, Ctrl and Shift select rows; Copy / Paste take all of them; Esc, Ctrl+A, Ctrl+C, Ctrl+V | `props/row-tree.ts`, `hooks/use-row-menu.ts`, `entities/row-select.ts` |
| `components/MdValueEditor.tsx:60` Pick New Target | 0x1800b44f0, 0x1800b4f40, 0x1800b4d20 | A save dialog; the file must lie in the mod's game folder under `particles/`, else "Bad VSNAP Output"; Cancel empties the row | `props/vsnap-output.ts`, `components/VsnapOutput.tsx`. The path is typed: a browser's save dialog gives no folder |
| `mesh-source/md-smd-tables.ts:15` | MU 0x180019c40, 0x180019b70, 0x18001c7e0 | Undefined memory: the hash covers a heap address and stack bytes never written | tag removed |
| `node-widgets/TextureGenerator.tsx:11` | 0x18016a3a0 | Starts a local image editor, which a browser cannot | tag removed |
| `components/ClipPreview.tsx:32` | 0x1800fcbd0; toolframework2 0x1800481f0, 0x1800483f0 | CS2 registers no vnmclip type: the list is always empty | tag removed |

### Narrowed, marker kept

| marker | read | left |
| --- | --- | --- |
| `components/MdValueEditor.tsx:12` | 0x180aaadb0, 0x180aab4f0; MU 0x180061610 | The field takes every type of its list. The read-only line with the source file named by a .dmx or .fbx is not shown; MU 0x180192010 was not read |
| `props/prop-choices.ts:73` stream names | 0x1808295e0, 0x180822a40, 0x1808226a0 | The rule is known; the source meshes here keep no named streams. Since 2026-12-24 a source mesh read with streams keeps them named (`mesh-source/md-dme-streams.ts`); these lists do not read them yet |
| `node-menu-model.ts:156` file submenus | 0x1800e10a0, 0x1800e1450 | The menu is known and not made; the loaders keep no list of the files they read. The slots behind its items were not read |

### New markers

| marker | what is missing |
| --- | --- |
| `mesh-source/md-source-anim.ts:12` | `.rts` motion capture files (MU 0x180021f80, 0x180022250) are not read |
| `mesh-source/md-source-anim.ts:66` | what sets a layer's vf 0x1a8 (MU 0x180651490) was not read |
| `hooks/use-row-menu.ts:6` | the middle drag over selected rows (PE 0x1800395f0, 0x180039650), and the middle double click that shows raw names |

All other markers of the batch are unchanged. For them no function was read in this pass unless a row above says so.

## Third pass (branch modeldoc-markers-3, 2026-12-24)

ME = modeldoc_editor.dll 20261124, MU = modeldoc_utils.dll 20261124, PE = propertyeditor.dll 20261112. Unit tests only: tsc, a build and a
browser were not run. This section replaces the rows above it speaks of.

### Closed

| marker | read | port |
| --- | --- | --- |
| `mesh-source/md-source-anim.ts` `.rts` files and the layer's vf 0x1a8 | MU 0x180021f80, 0x180022250, 0x180651490 | `.rts` gives its frames and rate; compressed DMX logs read as off |
| `hooks/use-row-menu.ts` middle drag, raw names | PE 0x1800395f0, 0x180039650, 0x180035cc0 | the drag over the selected rows, the property editor's debug mode |
| `components/MdValueEditor.tsx` related file line | ME 0x180aab4f0, 0x180aac350, 0x180aaaba0; MU 0x180061610, 0x180192010, 0x180192700 | `mesh-source/md-related-files.ts`, `props/related-line.ts` |
| `node-menu-model.ts` file submenus | ME 0x1800e10a0, 0x1800e1450; MU 0x18013c9f0, 0x180190ce0 | `node-widgets/node-files.ts`, `components/NodeFileMenus.tsx`. Open and Open Containing Folder are disabled |
| `replace-overrides.ts` PhysicsHullFromPoints | ME 0x180724840, 0x1807faf40, 0x180698dd0, 0x1805818a0, 0x18056daa0, 0x180720170, 0x1805811e0 | `mesh-source/md-hull-file.ts`, `hull-file-points.ts`. The hull build was compared with vphysics2 0x1803843f0 over 322 function pairs. Left: no points when a mesh op below the file has no ported Apply (a status line says so) |

### Real limits, tag removed

| marker | why |
| --- | --- |
| `modeldoc-error-list.ts` compile messages | ME 0x1802268a0 hands the compiler the sink in process; resourcecompiler.exe runs apart and only prints |
| `hooks/use-entity-placeholder.ts` | a picked file has a name and no folder, so FindAsset (ME 0x18022aa50) cannot be asked |

### Narrowed, marker kept

| marker | read | left |
| --- | --- | --- |
| `components/popups/UvMapPopup.tsx` | ME 0x1801237d0, 0x180123e10, 0x1801231a0, 0x180123540, 0x180124b80, 0x1800465e0, draw 0x180263440, layout 0x1802620e0 / 0x1802612b0 | Ported 2026-12-24: the draw, the two combos, the snapshot (`MODELDOC_PREVIEW.md` §4c, with what is not closed there) |
| `components/popups/StreamVisualizerPopup.tsx`, `modeldoc-view-toggles.ts` | ME 0x18011f840, 0x1801205e0, 0x1801215f0, 0x1801260e0, 0x1802362c0, 0x180239e70, provider 0x1802324c0, draw 0x180b7da80 | Ported 2026-12-24 (`MODELDOC_PREVIEW.md` §4c, with what is not closed there) |
| `components/PreviewToolbar.tsx` | the config lists, named in the file | the model config system; nothing makes a compiled preview |
| `components/BoneMergeTool.tsx` | ME 0x1800baff0, 0x1800bdb00, 0x1800bdb40, 0x1800bccb0, 0x1800bd950, 0x18003d400 | the old note was wrong: the tool has Undo, Redo and Delete. Not ported, the tool is never live without a compiled preview. See I_CLOSED_G41_MODELDOC_NOTES.md |
| `components/TimelinePane.tsx` | ME 0x18010c550 | the item widget 0x180a5e0c0 was not read; the pane is empty without a compiled preview |
| `hooks/use-issue-blocks.ts` | ME 0x180228410, 0x180232d40 | when a reload lands is thread timing |
| `node-rename-refs.ts` | ME 0x180785db0, 0x180629520, 0x1807ea180, 0x18069f6e0 | the count of updated nodes misses nodes whose loaded data changed |
| `modeldoc-compile.ts` | assetsystem 0x180052b30, 0x18006f6f0 | the check itself: no route serves the asset info |
| `archetype-checks.ts` | the eleven checks, named in the file | not ported; CS2's model_archetypes.txt names none |

### Not closed, unchanged

`modeldoc-layout.ts` (Qt's size hint pass), `mesh-source/md-mesh-pick.ts` (how often Hammer evaluates between two picks),
`preview/compiled-attrs.ts` Mesh (ME 0x1801b11d0: the input layout comes from meshsystem), `modeldoc-error-list.ts` Prefab clone rules (the Mesh is closed: I_CLOSED_G41_MODELDOC_NOTES.md)
(ME 0x180750f00: prefab sources are not instanced).

## Independent check, 2026-12-25 (second reader, branch recheck-g29)

Corrected: `props/row-clip.ts`, Paste without a selected row: a member goes to the group whose path ends in its name (PE
0x180013810, 0x180038e60), not only to one with the same shown title (`props/row-tree.ts`). Stream names: see
I_CLOSED_G30_MODELDOC.md, same section.

Confirmed: the node's messages, status bar bounds, `select_meshids`, SoundEventPreview and its keys, row selection, copy and
paste, Pick New Target, the turned model's axes (0x18020b9a0, 0x180b0e340), the Replace Mesh Materials rows (0x18061ce80,
0x1806224c0, 0x18061b9f0), Replace Materials' names (0x1807043f0), the loader's errors and their order (MU 0x180061ad0, 0x1800621e0).

Confirmed in part:

| row | read again | not read again |
| --- | --- | --- |
| source mesh rows of the import filter | the start of 0x180159ee0 | the rows and texts it builds |
| source animations | MU 0x18013d500 (start), 0x18013f030, 0x18013f350, 0x1805d42a0, 0x1805d4b00, 0x18013e9a0, 0x180651490, 0x180024740, 0x180021f80 | the FBX range; the `.rts` body 0x180022250 past its start; the end of 0x180062620 |
| hulls of a PhysicsHullFile | 0x180724840, 0x1807faf40 (parameters, points), 0x180720170 (box), 0x18056daa0 (start) | 0x1805818a0, 0x1805811e0, the point shapes tetra and cylinder |
| file submenus, related file line | 0x1800e10a0, 0x1800e1450, 0x180aab4f0 | MU 0x18013c9f0, 0x180190ce0, 0x180061610, 0x180192010, 0x180192700 |
| sound picker rows | 0x180bb2590 (rows) | its end (colours) |
| middle drag | PE 0x1800395f0, 0x180039650 read | not compared with `row-scrub.ts` line by line |

Not read again: TextureGenerator, ClipPreview, `md-smd-tables.ts`, the "Real limits" rows, UvMapPopup, StreamVisualizerPopup,
PreviewToolbar, BoneMergeTool, TimelinePane, the rename and compile rows, and soundsystem.dll.
