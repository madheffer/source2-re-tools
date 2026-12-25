# G24 MD2: [I] items closed in ModelDoc, second pass

Builds: modeldoc_editor / assetsystem / animationsystem / vphysics2 / soundsystem / resourcesystem 20261124, tier0 20261112.
Every address below is modeldoc_editor.dll 20261124 unless another dll is named. "Was" lines are those of d986b258. Nothing
here was looked at in a browser: the checks are tests, types and the layout check.

Checked again on 2026-12-23 by a second reader (every function re-read). "Second check" lines say what was wrong or left.

## Closed

### 1. The compiled cloth effects' parameters
- Was: `web/src/features/modeldoc/preview/compiled-cloth-more.ts:205`.
- Read: 0x18018b8d0 (jump table 0x18018bf64), 0x18018d2d0; tier0 0x1800d9910, 0x1800d7b10 (SaveKV3Text_NoHeader); vphysics2
  0x1801334f0, 0x180341770.
- Valve: one row per member of m_Params; the text of a leaf depends on its KV3 type and subtype.
- Changed: `preview/compiled-effect-params.ts` reads the typed KV3 from the file (`lib/kv3/resource-block.ts`);
  `md-compiled-store.ts` loads it. Notes: MODELDOC_PREVIEW_TOOLS.md §14.21.
- Test: `preview/compiled-effect-params.test.ts`, worked by hand from the functions. No installed model with m_Effects was run.
- Second check: a string "VertexMap" value goes through V_StringToInt32 with flags 0x200 (text left over: the low 32 bits of the
  number read, not range checked); the port used the checked reading. Fixed. The FE's first u16 is m_nNodeCount (0x1801334f0).

### 2. The Default Entity placeholder (narrowed)
- Was: `web/src/features/modeldoc/components/OutlinerArchetype.tsx:10` and its line in MODELDOC_OUTLINER.md.
- Read: 0x180b8b8d0, 0x1800f0a30, 0x1800f1a20, 0x1800f1b00, 0x1800ee760; assetsystem 0x180059b80, 0x180059d40 (the keys at
  0x1802dea15 and 0x1802dea87).
- Valve: the placeholder is guessed from the compiled asset's edit info; it is refreshed when the active document changes or
  the root is among the modified nodes, not on a compile.
- Changed: `asset-default-entity.ts`, `hooks/use-entity-placeholder.ts`.
- Test: `asset-default-entity.test.ts`, worked by hand. Two installed models read as prop_dynamic (ctm_fbi_varianta) and
  prop_static (glove_cloth_collision).
- Second check: the guess and the refresh events are right. Left: Hammer finds the asset by the document's path, so an opened
  model has a placeholder at once, and an asset without compiled data gives prop_static. The browser opens a loose file and
  knows no asset before its own first compile, so it shows nothing until the first refresh after that.
- Third pass (2026-12-23), still narrowed. Read: 0x18022aa50 (the one writer of +0xbf8 besides Save 0x180226560 and the
  destructor), its caller 0x180b83d60 (the path setter: load 0x180225970, new document 0x1802257e0, save), 0x180ad0eb0,
  assetsystem 0x180089990. Valve makes the path relative to CONTENT, else GAME, forces the extension to vmdl and calls
  FindAsset; a path under neither gives an empty name. The result may be null: 0x1800f0a30 then leaves the placeholder alone,
  and the constructor 0x1800ee760 sets none, so it stays empty. The port does the same for a document without an asset.
  Missing: the content path of a loose file. ModelDoc in the browser opens files only through the file picker, a recent handle
  or File > New; a picked file gives its name without a folder, and nothing opens a document from the game or the asset index
  (base CS2 ships no .vmdl source). So no open document has a path that could resolve; matching by bare file name would be a
  guess and is not done. With a path, the index row answers at once, and a row without compiled data gives prop_static.

### 3. The node picker's Go To on a compiled item (narrowed)
- Was: `web/src/features/modeldoc/components/node-widgets/NodePicker.tsx:11`.
- Read: 0x1800413f1, 0x18022af70, 0x1801f0100.
- Valve: a compiled item is selected in the compiled preview; a document node is selected in a "Go To Node" step.
- Changed: `NodePicker.tsx`, `hooks/picker-go-to.ts`.
- Second check: the decision is now `node-widgets/go-to-plan.ts` with a test. The step went to the active session, not to the
  picker's (0x18022af70 works on its own session); fixed. Left, as before: the new Node Editor on a compiled item, and nodes
  of the input skeleton document (0x18022af70's second branch, +0x6d0).
- Third pass (2026-12-23). Read: 0x180251210, 0x18012b3f0, 0x1800dbf30, 0x1800dc260, 0x1800dd7e0, 0x180100be0, 0x180b875a0,
  slots 16 / 18 / 33 of the attributes, vf 0x38 / 0x160 / 0xe0 of the 81 classes, 0x1801b6010, 0x1801b6180, 0x1801dc6b0,
  0x1801bc310, 0x18091c690, 0x18091fed0, 0x180167df0.
  - New Node Editor on a compiled item: ported. It opens locked to the item; an unlocked editor also shows the compiled
    selection. Class label, read-only name, Add Note, read-only rows (`preview/compiled-attrs.ts`) for Bone, Attachment 1 / 2 / 3,
    Hitbox, Material, Foot, IKChain and Physics Bodies, the KV3 text widget; the 32 classes without attributes show none.
  - Left: the rows of PhysicsBody (bounds, vphysics2 body vf 0xf0), the physics shapes (surface name; mass, shape vf 0xb0), Mesh
    (triangle and vertex counts, draw calls), PoseParameter (min / max), Sequence and the cloth classes. The browser does not hold
    these values in full; such an item opens with its label and name and an empty property list. BreakPiecePreview was
    not ported (it is a button, not a 3D view; see I_CLOSED_G26_MDP.md).
  - Input skeleton bones: the plan and the step are ported. No text reaches them yet: the browser's input skeleton only copies
    the document's own bones, and the document is walked last (0x1802519c0). It needs the skeletons of imported source files.
    Two gaps stay for that day: a new editor cannot hold such a bone, and the Outliner's highlight does not follow the selection.
  - Also fixed: 0x18091fed0 gives "" for a bone without a name; the port wrote "<unknown>". Physics joints had the class
    PartSimple; they are PhysicsJoint (vtable 0x1813e6f28).
  - Test: `props/compiled-roots.test.ts`, `node-widgets/go-to-plan.test.ts`, worked by hand from the functions.

### 4. The compiled outliner's second column and delegate
- Was: `web/src/features/modeldoc/compiled-outliner-model.ts:72`; the same pass answers MODELDOC_OUTLINER.md:467 (go-to states
  1 / 2), counted once here.
- Read: 0x18013c6f0, 0x18013ca70, 0x1801bb590, 0x1801b9f30, 0x1801b9a60, 0x1801b6740, 0x1801bac10, 0x1801b6680, 0x180a5b5d0,
  0x180a5baf0, 0x180a5d000, DAT_181398ba0 = (248, 219, 84); animationsystem 0x180082930, 0x180082950.
- Valve: three classes override vf 0x100 and give the text; every other row shows the prefix.
- Changed: `compiled-outliner-model.ts`, `CompiledPreviewOutliner.tsx`, `OutlinerPane.tsx`, `hooks/use-tree-hover.ts`.
- Test: `compiled-outliner-model.test.ts`, worked by hand from the functions.
- Second check: no difference. The vtables of all 81 classes were read again: vf 0x100 has three overrides, vf 0x148 three
  (LODLevel, BodyGroupChoice, MaterialGroup), vf 0x168 / 0x170 / 0x180 none. Outside this marker: a press on an item without a
  running pick selects it, and one on empty space runs Deselect All (0x18013de30); the browser's tree does neither.

### 5. The undo step labels and merge keys
- Was: `docs/re/MODELDOC_DOCUMENT.md:254` and `docs/re/MODELDOC.md:206`, one question.
- Read: the 189 call sites of 0x1805e2a30; 0x180bdb400 (its ten callers pass key 0), 0x180bdb450, 0x180bdb080, 0x180bdb270,
  0x180bdaf30, 0x180bdbe50; 0x18003f5b0 case 0xc.
- Valve: no step merges by key. "Select Nodes In Set" is a step.
- Changed: `node-menu-actions.ts:39` opens that step, which it did not. The other labels were already the same.
- Test: `modeldoc-history.test.ts`; the history is now `modeldoc-history.ts`, which the store uses.
- Second check: 0x1805e2a30 adds the step before the command works, so a command that changes nothing still leaves its step and
  empties redo. The node menu, Delete, Duplicate, Paste, Add %s, Replace nodes and Change node subtype dropped it; fixed. "Select
  Nodes In Set" on the PrimarySelectionSet read the file's list; it has just been emptied, so nothing is selected. Fixed.
  "Edit note" steps for an unchanged text too: the note box is a CQSmartTextEdit (0x180a45fd0) whose focusOutEvent 0x180a47050
  emits OnFocusOut without a test, and 0x18003eec0 case 1 and 0x1805f8a80 do not compare. The port did; fixed (`node-note.ts`,
  `node-note.test.ts`).

### 6. The error list during a manipulator drag
- Was: `web/src/features/modeldoc/modeldoc-error-list.ts:13`.
- Read: 0x180228410, 0x180255860, 0x180255a50, 0x180255e10.
- Valve: +0xba4 is the manipulator drag's state, not a playback state as noted before. The list is rebuilt only while it is 0.
- Changed: `sessionBlocks` (modeldoc-error-list.ts), `useManipulating` (preview-tools/drag-hold.ts), `hooks/use-issue-blocks.ts`.
- Test: `modeldoc-error-list.test.ts`, `preview-tools/drag-hold.test.ts`, worked by hand from 0x180228410.
- Second check: no difference. Every access to +0xba4 in the dll was listed: only the drag's begin and its ends write it.

### 7. Pick Shapes: the compiled items and equal texts
- Was: `web/src/features/modeldoc/node-widgets/detail-layers.ts:122`.
- Read: 0x1802974e0, 0x180278c60, 0x180275ff0, 0x1802756b0, 0x180299b50, 0x1802971c0; vtable slot 0x48 of all 81 CModelPreview
  classes (0x180032100 = 0).
- Valve: the compiled tree is walked first but its items have no document node, so they give no rows. A node takes an existing
  item of the same text, at its parent item or anywhere below it, before a new one is made.
- Changed: `node-widgets/pick-tree.ts`, used by `detail-layers.ts` shapeRows and `pick-rows.ts`. Before, equal texts gave
  several rows (Pick Shapes) or merged among siblings only (Pick nodes).
- Test: `node-widgets/pick-tree.test.ts`, worked by hand from 0x1802756b0.
- Second check: Pick Shapes is right (it has no "(None)" row: dialog +0x5c is 0). In Pick nodes "(None)" is made first (0x180278c60),
  so a node of that name takes that row; the port listed it twice. Fixed.

## Confirmed, no code change

- `web/src/features/modeldoc/node-widgets/detail-layers.ts:5`, the layer dictionary: vphysics2 0x180297f70 fills it from
  scripts/collision_detail_layers.vdata (0x18006d940), every root member but "default"; 0x180296f70, 0x180296d40. The base game's
  file holds only generic_data_type, which resourcesystem 0x180028dc0 strips (0x180043e20). The empty list is right.
- `web/src/features/modeldoc/props/model-gamedata.ts`, @OverrideClass: gameinfo.gi names models_gamedata.fgd; it and its two
  includes were searched and hold none.

## Narrowed

- `docs/re/MODELDOC_DOCUMENT.md:209`, the value types on load and save. The 800 CConcreteToolAttrSaveLoadHelper instances were
  enumerated by RTTI (int 0x180199960 / 0x1801a6030, uint 0x18079e630 / 0x1803aad10, float 0x180195a50 / 0x1801a5e00, vectors
  0x180193700 / 0x180ae50d0, Color 0x1805cf830 / 0x180ae5020, string, bool, string arrays; 50 enum save tables equal the
  catalog, 51 load fallbacks equal enum-fallbacks.ts). Ported in `attr-types.ts` (+ test, worked by hand), run on open, paste and
  the Bone Merge Tool; the 1,742 installed .vmdl / .vmdl_prefab files are written the same with and without it. Left: structs,
  int / vector / struct arrays and the curve keep the file's values.
  Second check: members and classes are found case-blind (hash of the lower-cased name) and written in Valve's spelling; 64-bit
  integers lost their low bits; name and note load as text; a string attribute given an array or table is "". Fixed
  (MODELDOC_DOCUMENT.md). Also left: Valve writes every attribute in list order, drops unknown keys and omits flag-8 values at
  their default, where the port keeps the file's keys and order; and an unknown or abstract _class fails Valve's whole load
  (0x1805db020), where the port keeps the node.
- `web/src/features/modeldoc/modeldoc-error-list.ts:52`, vf 0x1b0. Of 81 classes only CModelPreviewMaterial has one (0x1801bb7e0):
  a warning for a material without skinning on a model with bones and sequences. Ported as `compiledIssues` (+ test). Left:
  whether the rebuild after a compile already sees the reloaded resource; the browser rebuilds when its tree arrives.
- `web/src/features/modeldoc/node-widgets/pick-names.ts:22`, `pick-nodes-dialog.tsx:9`, `node-widgets/widget-inputs-load.ts:5`. Read:
  0x1802516c0, 0x180251d40, 0x180251ba0, 0x180251af0, 0x1802519c0, 0x180275ff0, 0x1802348e0, 0x18014f820. The widgets now read the
  compiled tree, the pre-selection is ported, and the last node of a name takes the entry (a defect found on the way).
  Left: bones and materials of imported source files (0x18020d740, 0x18020d3b0).
- `web/src/features/modeldoc/props/sound-events-data.ts:13`. Read: soundsystem 0x1801dad30, assetsystem 0x180089990, 0x180056340,
  0x18008a350, 0x180078fe0. Left: with an addon mounted, path 0 is the addon's; the generated file knows the base game only.

## Read, not closed

- `web/src/features/modeldoc/components/node-widgets/WeightRow.tsx`, CQSlider: the wheel 0x180a74d50, keys 0x180a73e70 / 0x180a74110 and
  focus-out 0x180a73e30 were read. The rest was read and ported later: I_CLOSED_G24_MD3.md item 2.
- `web/src/features/modeldoc/components/TimelinePane.tsx` and MODELDOC_PREVIEW.md's item frames: the vf 0x290 outputs (0x1807a5c30,
  0x180815190, 0x180855690, 0x1808452c0, 0x1808bc4d0, 0x1808c30f0, 0x1808d4820, 0x1807be4e0), the offset (0x180634f10) and the paints
  0x180a945a0, 0x180a97ed0, 0x180a96690 were read. The widget's layout and input were not, and the port has no item widget.
- `web/src/features/modeldoc/node-placement.ts`, `props/prop-choices.ts`, node array order: 0x1805e0ce0, 0x1805dc550, 0x1805f8040,
  0x1805e3df0 (removal swaps the last node in, undo appends). The port keeps no such array.
- `web/src/features/modeldoc/node-widgets/weight-show-values.ts`: closed later, I_CLOSED_G24.md item 20.
- `web/src/features/modeldoc/preview/compiled-cloth-fe.ts`: the writer of FE +0x440 was not found.
- `web/src/features/modeldoc/hooks/picker-go-to.ts` newEditor: 0x18012b3f0, 0x1800dc260, 0x1800dbf30, 0x1800dd7e0. Ported later, see item 3.

## Independent check, second part (2026-12-24, branch `bugcheck-modeldoc2`)

Read again in the binary, all hold: 4 (0x18013c6f0, 0x18013ca70, 0x1801bb590, 0x1801b9f30, 0x1801b9a60, 0x180a5b5d0, 0x180952e60), 6's writers of
+0xba4 (0x180222fac, 0x1802558fc, 0x18025598e, 0x180255b44, 0x180255f01, no others) and the detail layers (vphysics2 0x180297f70, 0x180296f70).
@OverrideClass holds: gameinfo.gi names models_gamedata.fgd, and neither it nor its two includes has one.
Not read again: 0x180a5baf0, 0x180a5d000 and the layer file's own content.

## Recheck, 2026-12-24 (branch `recheck-g24`)

Second reader, every function read again in the decompile against the port. Browser not run.

- 1: **holds** (0x18018b8d0, 0x18018d2d0).
- 2: **holds** (0x180b8b8d0, 0x1800f0a30, 0x1800f1a20, 0x1800f1b00, 0x1800ee760).
- 3: **holds** (0x180251210, 0x18022af70, 0x18012b3f0, 0x1801f0100, 0x180251ba0, 0x1800b4150).
- 4, the rest: **holds** (0x180a5baf0, 0x180a5d000).
- 5: **wrong in one point, fixed** in b3beaf5e: a step's label is copied into 0x80 bytes (0x180bdb450, `_V_strncpy`), so 127 bytes of it
  remain; the port showed all of it. The rest holds (0x1805e2a30, 0x180bdb400, 0x180bdb080, 0x180bdb270, 0x180bdaad0, 0x180bdbe50).
- 7: **holds** (0x1802974e0, 0x180278c60, 0x180275ff0, 0x1802756b0, 0x180299b50, 0x1802971c0).
