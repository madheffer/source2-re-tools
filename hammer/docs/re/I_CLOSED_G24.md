# G24 [I] items (2026-12-22 / 23)

Closed by reading the binary; the port does what was read. Five groups have their own index: `I_CLOSED_G24_MD_WIDGETS.md`
(ModelDoc widgets and documents), `I_CLOSED_G24_MD_PREVIEW.md` (ModelDoc preview, particles), `I_CLOSED_G24_MD2.md` and
`I_CLOSED_G24_MD3.md` (ModelDoc, second and third round) and `I_CLOSED_G24_GEOMETRY.md` (meshes, helpers, overlays). Addresses are
hammer.dll 20261112 unless another module is named.

What counts: the marker's question is answered by code that was read, the port does exactly that, and nothing of the
question is left. An item whose answer needed no code change is marked "confirmed". Anything short of that is under
"Not closed".

Count of closed items whose code changed, each read a second time by someone who had not written it:

| list | closed | listed there but not counted |
|---|---|---|
| this file, 1 to 18 | 18 | |
| this file, 19 to 22 | 4 | |
| `_MD_WIDGETS` | 8 | 4: integers past 2^53 and integer-like keys |
| `_MD_PREVIEW` | 8 | 5: the scale set line |
| `_MD2` | 5 | 2 and 3, narrowed |
| `_GEOMETRY` | 9 | 8: confirmed, the behaviour was the same |
| total | 52 | |

## 1. Binary KV3, LZ4 and zstd (tier0 20261112)

| # | marker (at d986b258) | answer | port |
|---|---|---|---|
| 1 | `kv3/kv3-binary-typed-array.ts:52` init of an element tier0 never overwrites | 0x180220470 -> 0x1802200b0 stores the created value: null of the basic type. It is reached by sound input too (a type byte 0), not "only on errors" | `newKv3Node`; untouched elements and members get it |
| 2 | `lz4/lz4-block.ts:5` 0x1801f07c0 not walked | the decoder's end conditions differ from the format's text; blobs decode in a ring (0x1801f0e00, 0x1801f1790, 0x1801f2010) whose chunked stores can overwrite the oldest history | `lz4-block.ts` rewritten, `lz4-ring-block.ts`, `lz4-stream.ts` |
| 3 | `lz4/lz4-block.ts:61` match offset 0 "is rejected too" | wrong: tier0 accepts offset 0 and writes zeros | ported |
| 4 | `zstd/zstd-frame.ts:5` skippable frames not handled | one call consumes the frame and gives 0 bytes, so it fails a blob (`output 0/300 bytes, input 13/327 bytes`) and a value buffer that is not empty | `zstd-frame-header.ts`, `zstd-dstream.ts` |
| 5 | `kv3/kv3-binary-blobs.ts:62` input position after a frame that does not decode | a failing call leaves the position where the call began; an input under 5 bytes is taken whole (0x18029f61e) | `ZstdDStream.inPos` |
| 6 | `kv3/kv3-binary-blobs.ts:81` hint and position of a frame longer than the blobs | the hint of 0x18029fe38 is printed as `ret=%zx` with the current input position | `ZstdDStream.decompress().ret` |

Also changed because the reading showed it: a blob keeps the bytes of a too long LZ4 chunk that fit (0x1800c3587; tier0
writes the rest behind its allocation), and a damaged 4-stream Huffman block decodes as in tier0's fast decoder, which has
no end-of-stream check (0x18022f990, 0x180233bf0, 0x1802361a0; `zstd-huffman-fast.ts`).

Checks, all against tier0.dll loaded in-process, never against the port's own output:

- LZ4: 90,000 single blocks and 126,000 stream blocks, sound and damaged: no difference.
- zstd: 265,000 generated inputs (sound, damaged, spliced, cut short, skippable frames), call by call: hint, bytes, input
  position and failure agree.
- Real data: the 162 KV3 blocks of three CS2 nav files and 150 `.vsmart_c` files (methods 0, 1 and 2): same end
  position, every value equal (floats as float32).
- Vectors from those runs are in `kv3-binary.vectors.json`, `lz4.vectors.json` and `zstd-dstream.vectors.json`.

Known difference, not covered by a marker: in a corrupt zstd frame whose content is longer than the window buffer, a match
that reaches further back than the frame's window reads the frame's own older bytes here; tier0 reads what its window
buffer then holds. Position, hints and errors are the same.

## 2. Entities, Entity I/O, Object Properties, map check

| # | marker (at d986b258) | answer | port |
|---|---|---|---|
| 7 | ENTITY_UI.md, class change "[I callee internals]" | 0x18087cad0: a node class that still fits goes through 0x180840d20 (old defaults out, spawnflags by bit and label 0x180833d50); another one is a new node that takes over children, sets and flags (0x18085fa50) | `set-class.ts`, `set-class-command.ts` |
| 8 | ENTITY_UI.md, when the class combo shows `<multiple>` | 0x1801dbc10; the class mask from the selection 0x1801dce30, 0x1801dca60 | `class-bar-info.ts` |
| 9 | ENTITY_UI.md, Mark "same connections selected [I slot body]" (Outputs and Inputs) | 0x18007ace0 method 1 -> TryToSelectConnections 0x180206ba0; names looked up as they are (0x1809885d0), so `!self` finds nothing | `page-jump.ts`, `io-edit.ts` |
| 10 | ENTITY_UI.md, "[I which entity" the input list comes from | 0x180212890: the intersection over every connection's targets; colours 0x1801ba8a0, 0x1801bb010 | `io-combo.ts`, `IoCombo.tsx` |
| 11 | ENTITY_UI.md, SetCurrentParameterValue "[I verbatim]" | 0x1809a11e0 takes the text as it is and also empties the parameter map, for the same text too | `io-edit.ts` |
| 12 | MAP_CHECK.md, Duplicate Objects' fix "[I from the description]" | 0x180bb9e90 -> 0x180880d80 (RemoveNode flag 3), then the selection is emptied; the other fixes and the driver 0x1801fcfa0 were read with it | `map-check-fixes.ts` |
| 13 | ENTITY_UI.md, `autoexpand_self` "[I link]" | wrong: it sets a row's own expand flag; a group opens by its `+` prefix or KV3 `autoexpand` (0x18149db70, PE 0x180012420, 0x180013000) | `group-path.ts`, `property-rows.ts` |
| 14 | ENTITY_UI.md, the help pane "[I trigger]" | PE 0x180035cc0: focused row, selected row, hovered row, then the common entry; row selection PE 0x180038240 | `row-select.ts`, `use-row-events.ts`, `HelpPane.tsx` |
| 15 | `entities/key-clipboard.ts:4` Integer / Float key types "[I: not ported]" | 0x180831eb0 writes `ELEM_NAME__ENT_ATTR_TYPES`; read by 0x180837250 alone | `lib/vmap/key-types.ts`, `key-copy.ts` |

Second check of 7 to 15 (branch `i-items-g24-verify-ui`): errors found and fixed in the class change, Paste Keys, the label colour
and the map check notes (d0fdd4fc, 164138f6, f70d208c, 028ae83e).

## 3. Collision overlay and the Reflect menu

| # | marker | answer | port |
|---|---|---|---|
| 16 | `collision/collision-geometry.ts:98` the weld | the physics part build 0x180aaf7c0 / 0x180aaec40 makes the mesh with RnMeshCreate (vphysics2 0x180072660) | `collision-parts.ts`, `collision-build.ts`, `lib/rnbuild` |
| 17 | `collision/collision-debug.ts:9` which pairs the overlap test counts | 0x181263640's walk, `touchingPairs`; cyan and red lists 0x180d357b0, 0x181264630 | `collision-debug.ts` |
| 18 | SELECTION.md 645, the face tool's square "[I: a fast-texture cursor]" | wrong: the corner ReflectPie (0x18038a930) found under the cursor | the whole command: `reflect-pie.ts`, `lib/mesh/reflect-faces.ts`, `stepped-mesh.ts`, `ReflectMarker.tsx` (MISC_COMMANDS.md §8.5) |

Second check of 16 to 18: the welding, the pair test and the Reflect menu hold. The collision overlay's wireframe view modes still
draw the old way (COLLISION_SUBDIV_UV.md §1.7): the fix belongs in `viewport/`, which another session was editing.

## 4. Tool scene lighting and ModelDoc, by the parent session

| # | marker | answer | port |
|---|---|---|---|
| 19 | the rig suns' direction (tool scene light rigs) | 0x1803fd490 over `toolscenelightrigs.vdata`; the parent product is always applied | `toolscene-lighting/` |
| 20 | `ClothChainAttrEditor.tsx:9` the spring migrations on read "not decompiled" | 0x1809c8da0 and the loads around it. The port was wrong beyond the migration: a missing version is -1 (not 2), min / max / locks are written over on every load, a definition without a default gets one, the clusters fill nothing in, the rigid one never reads version, `twist_back_relax` goes, and a new ClothChain starts with all 41 definitions. Second reading: the rigid cluster's struct parent_node is the attribute's string (0x18064a530, 0x18064f1d0; +0xc0 + 0x58), so it falls back to the attribute, overrides it and follows its setter; Clear edited data (0x180ab02c0) and the parent borrow (0x1809bc990) lost the doubles' type, the borrow skipped attributes ours does not define; cells hold full doubles and a rejected text changes nothing (0x180ab04f0; "-=5" is one, run on the game's Qt5Core.dll); every reader finds members case-blind | `cloth-chain-load.ts`, `cloth-chain-attrs.ts`, `attr-types.ts`, `modeldoc-edit.ts`, `node-setters.ts`, `cloth-chain.ts`, `cloth-build/` |
| 21 | `MdTreeRow.tsx:9` indent, flattened spacing, sub-rows' reset (also MODELDOC.md 373) | propertyeditor 0x18003ce40, 0x18003dd80, 0x18003c880, 0x180032140, 0x180032dd0, 0x180033ae0; IsDefault / Reset FUN_180b01ed0, FUN_180b01ca0, FUN_180b02ad0. The label came after its editor and an element read "[0]"; struct rows compared their members' order; the handle and its drag were missing. Second check: Reset is a context menu entry, not a button (0x180b88087, PE FUN_180017400); labels elide in the middle (0x1800325ad); the group's changed colour (0x180022dd0); the handle's top (0x180032dd0) and the drag pixmap's offset | `MdTreeRow.tsx`, `TreeIndent.tsx`, `ArrayDragHandle.tsx`, `props/prop-default.ts`, `props/prop-array.ts`, `props/prop-row-menu.ts`, the catalog's member defaults |
| 22 | `attr-types.ts:21` the struct, array and curve attributes' loads and saves | I_CLOSED_G24_MD3.md §1 (second check: edc8f6ee, no error) | `attr-structs.ts`, `attr-scalars.ts`, `attr-curve.ts` |

## Confirmed, no code change

- `build-map-state.ts` Steam Audio threads: tier0 0x180063a70 counts logical processors, which is `hardwareConcurrency`.
- ENTITY_UI.md: keyword type 1 is `@BaseClass` (table 0x1821b97b8); the tint bytes are r, g, b, a (PE 0x1800324c5).
- PAINT.md: "modifier n held" (0x18130fcc0); elements are corners (0x180cb5bf0); element kinds and the stream table's fields
  (0x1808b49a0).
- SAVED_CAMERAS.md 196: stale, the font was known.

## Narrowed

- Cloth chain table (outside item 20): a cell that holds an array, a table or a blob takes KV3 text in Hammer (0x180ab04f0, LoadKV3);
  here it is not edited. A column's min / max that is not a number does not clamp here; Hammer converts it.

- Entity Report's asset filter (0x18010cfc0, 0x180865530): mesh materials and entity keys match; what is left is in ENTITY_UI.md.
- MODELDOC.md 447, the weight list's Show Values: the application's saved copy (0x180ba29f0, 0x180ba1dd0, 0x180201ce0,
  0x180201140) is in, checked and corrected in 6072ae5b; some actions that save the settings in ModelDoc have no port
  (autosave, dragging the outliners' top lists, Export options, Import's Recent Files entry), and the time between a window's
  closing and the next one's activation differs.
- `WeightRow.tsx:14` the weight slider's input (CQSlider, I_CLOSED_G24_MD3.md §2; second check edc8f6ee): in, but for the first
  wheel step after a PC uptime of 24.9 to 49.7 days (or under 0.5 s), which Valve takes as a quick one: a page cannot read the uptime.
- `map-check-references.ts:17`: a prefab's map (0x180992870) is in; the model helper's materials, a smart prop's inner objects
  and a mesh's scene-object containers (0x1808f0270) are not.
- Merge Meshes (MESH.md §4.23): materials, stream rows and samples are in; the refresh 0x1808ea6c0 after it, which removes
  the Tint / BlendParams streams no material asks for, is not.
- `MdValueEditor.tsx:9` the surface property row: the names, their order, the read-only state and Reveal (CS2 has no
  "surfacepropertyeditor" tool: a log line and a beep, 0x18004d390) are in; entries with `hidden` set are not left out, because
  `GET /surfaces` does not say which they are (none in the base game's list).

## Read, not closed

- `paint/material-info.ts:30` `asks`: 0x1808ea6c0 compares each material's input names (0x181440e20, the element's +0x40) with the
  stream table, adds streams 0 to 2 a material lists and removes those none does; 0x1808eaac0 runs it after a load (0x1809a2aa0)
  and in AssignMaterialToFaces (0x1808bb5a0). thumbsrv `/material` now sends the list (`inputSignature`). The port still derives it
  from the paint attributes and adds or removes nothing on assign.
- `WORKPLANE.md` 86: the Work Plane tool's gizmo is still drei's; it needs the ported translate / rotate gizmos (`viewport/`) to
  take a target other than the selection.
- Post process volumes: which of several tonemap volumes wins depends on the scene system's list order, which was not settled.
- ModelDoc's node array order (`node-placement.ts:15`, `prop-choices.ts:24`, `md-attachment-camera.ts:19`): undo and redo register
  nodes again (0x1805f8040, 0x1805f2060), so the order depends on the edit history; those functions were not all read.
- `session-switch.ts:24`: Deactivate calls the tool's vf 0xb8 and Activate its vf 0xa8 with the tool kept; needs both per tool.
