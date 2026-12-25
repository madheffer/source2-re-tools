# G24 ModelDoc widgets and document: [I] items (2026-12-23)

Branch `i-items-g24-md-widgets`, based on d986b25. Unless said otherwise the addresses are modeldoc_editor_20261124.dll;
the Qt addresses are the installed game's Qt 5.15.2 DLLs (game/bin/win64). File:line is as it was at d986b25.

## Closed

### 1. components/node-widgets/MovementSpeedRow.tsx:10, UpdateSliderFromEdit
- Read: FUN_180a63970 (the slot), FUN_180a63320 (ctor: +0x68 = 0, a QDoubleValidator without setRange), FUN_180a63cd0
  (range: only +0x30 / +0x34), FUN_180a63ed0 (text = QString::number(v, 'f', validator decimals); clamps only when
  +0x68 is set; asm 0x180a63edc / 0x180a63f22), FUN_180a63c00, FUN_180a64060 (toFloat), FUN_180162dc0 (the cells),
  FUN_18004e190 cases 2, 4..11, FUN_1801628d0, FUN_180162a80; the refresh 0x1801622c0 (vf 0x180), FUN_1800dc920 (its
  caller on NodesModified), 0x1805e2910 / FUN_1805df5e0 (the queued notify). Qt5Widgets.dll QLineEdit::focusOutEvent
  0x18012a360, textEdited 0x180125540.
- Hammer: editingFinished comes from Return and from a focus loss, both whenever the text is acceptable. This Qt does have the
  edited flag (private +0x1dc bit 0x20), but setText sets it too (0x18012c740 -> 0x180127180), so the older note "typed or not
  (Qt 5.15)" was right (corrected by the second check, 2026-12-23; the first pass had it as "only when edited"). The slot emits valueChangedByEdit unclamped; the editor's slot compares toFloat of the text with the stored
  float, so Return on a cell that shows a rounded value stores the rounded value. The cells do not clamp what they
  show and the validator has no range: whole numbers in any notation it takes ("1e2", "-5"; "1,000" is acceptable and
  reads 0).
- Changed: `NumCell` (Return / focus-loss rule, Invalid input taken back, no clamp and no range check), new
  `node-widgets/qt-double-edit.ts`.
- Tests: `qt-double-edit.test.ts` over `qt-double-edit.vectors.json`, written by the installed Qt5Gui / Qt5Core run
  through ctypes (QDoubleValidator with setDecimals(0) under QLocale(English, UnitedStates), QString::toFloat,
  QString::number); `movement-settings.test.ts` "Return on an untouched cell".
- Known duplicate: features/hotspot/scale-validator.ts holds the same validator with fixed decimals and range (another
  package's file); worth joining later.

### 2. components/node-widgets/CapabilitiesField.tsx:6, SelectionChanged / EditorClosed
- Read: FUN_180a768d0 (connects: 0x181243878 "ToggleFlyout()", 0x181243888 "OnSelectionChanged()", 0x1812438b8
  "OnEditorClosed()"), metacall FUN_180a75e50, FUN_180a77160, FUN_180a77020, FUN_180a77aa0, FUN_180a77f20 (Hide restarts
  the timer), popup FUN_180a76420 (window flags 9 = Popup; dataChanged → SelectionChanged), metacall FUN_180a75fa0,
  FUN_180a770a0 (Clear), FUN_180a77060 (filter), FUN_180a76e40 (Repair), FUN_180a77180 (items), FUN_180a77c70 (text),
  FUN_180a76e80 (names), FUN_180162440 (the editor's slot: a step every time).
- Hammer: FlagsChanged fires per check, not when the list closes; OnEditorClosed only restores the button icon. Clear
  fires once per item it unchecks and once more. The queued notify then rebuilds the table, which removes the popup.
- Changed: the popup's Clear, name filter, open icon and 200 ms toggle guard, and it closes after a change.
- Test: `movement-settings.test.ts` "the capability popup's Clear" (derived from the loop at FUN_180a770a0).

### 3. docs/re/MODELDOC_DOCUMENT.md:222, the WeightList save order (FUN_180615460)
- Read: FUN_180616e20 (flattens the hash), FUN_180615460 (std::sort; every compare is an inlined strcmp over unsigned
  bytes, `strcmp(a, b) < 0`), FUN_1806175b0 (writer), FUN_180617b80 (the hash load: an element whose name is no string is
  skipped, a name already in, case-blind, keeps the first), FUN_1806173a0.
- Hammer: ascending byte order of the UTF-8 names; the names are distinct, so the order does not depend on the sort.
- Second check (2026-12-23), fixed: names fold ASCII case only; an entry's value converts by FUN_180065020 (bool, string);
  the rename drops entries without a string name. An untouched node is still written as read, where Hammer sorts every save.
- Changed: `strcmpUtf8` / `hashEntries` (node-widgets/widget-edit.ts) in weight-list.ts, scale-set.ts (the same
  functions, FUN_1807a2840 / FUN_1807a2890) and node-rename-members.ts. Before: UTF-16 order, and repeated names were
  written back.
- Test: `weight-list.test.ts` "strcmp is over the UTF-8 bytes" (expected order from the UTF-8 bytes, first entry from
  the 0x180617f88 skip).

### 4. docs/re/MODELDOC_DOCUMENT.md:51, tier0's KV3 text writer
- Read (tier0_20261112.dll, byte-identical to the 20261124 file): FUN_1800d7b10 (values), FUN_1800d9470 (header line),
  FUN_1800d79d0 and FUN_180225020 (bare keys), FUN_180225330 (escapes), V_FloatToString_NoExponent 0x18001f4a0,
  V_DoubleToString_NoExponent 0x18001f570, FUN_18021ac30 / FUN_18021e050 (format metadata). modeldoc_editor:
  FUN_1805e51c0, FUN_1805e4db0, FUN_180ade8d0, FUN_180ae6980, FUN_180aeb5a0, FUN_180753370, FUN_1809c76c0.
- Hammer: the measured rule was right for float members, and incomplete: an array of 5 or more scalars is written 4 to a
  line; a double that is no float32 keeps its digits; "\n" is escaped (never """), as is `importer_notes`; at some powers
  of two the shortest float32 text is not the correctly rounded one of its length (0x0f800000, 0x6b000000, 0x6c800000).
- Second check (2026-12-23): 5,686 of 5,687 random documents equal the DLL's text (tables, flags, blobs, all scalar kinds).
  Fixed in `vmdl-document.ts`: numbers inside a `subclass:` table were written as `{ value dbl }` tables; inf / nan / TRUE
  words were read as strings, any other bare word now fails the load as in tier0. Integers past 2^53 keep their digits since
  kv3-exact.ts. [I: integer-like keys ("12") move to the front, a limit of the plain-object KV3 values; the shared reader
  lib/kv3/kv3-parse.ts reads "\r" as a CR, tier0 as "r".]
- Changed: new `kv3-text.ts`; `vmdl-document.ts` saves with it and rounds only float members to float32 (`KV3_MEMBERS`);
  `import-filter.ts` copyText uses it too (string arrays one to a line, no newline after the last brace).
- Tests: `kv3-text.test.ts` over `kv3-text.vectors.json`, written by tier0_20261124.dll through ctypes
  (LoadKV3Text_NoHeader → SaveKV3Text_ToString, the two ToString functions); outside the repo 20,692 floats (every power
  of two and its neighbours) and 14,410 doubles compared. The installed content's modeldoc41 files still re-save
  byte for byte (1,737 of 1,738; the exception was one before); none of them has a scalar array of 5 or more, so that
  rule rests on the DLL alone. The expected text of `vmdl-document.test.ts`'s 5-float array was the port's own and was
  corrected to the DLL's form.

### 5. node-widgets/cloth-chain.ts:78, the cell text of arrays and tables
- Read: FUN_180ab48e0 (types 7, 8, 9: SaveKV3Text_ToString with the generic id 0x18124ffe8, flags 0; its error string is
  ignored), the writer of item 4.
- Hammer: the text with the `<!-- kv3 … -->` line first.
- Changed: `cellText` returns `kv3GenericText`; the table cell shows the first line, the editor the whole text.
- Tests: `cloth-chain.test.ts` (the DLL's output for `[1,2,3]` and `["a"]`).

### 6. props/fgd-value.ts:26, struct subtype bits and typed arrays
- Read: tier0 FUN_1800d3de0 → FUN_1800d4ae0 → FUN_1800d5ed0 → FUN_1800d63d0 (text arrays), FUN_1800d51d0; modeldoc_editor
  FUN_180ed14a0, FUN_180aeee20, FUN_180aef210, FUN_180aeecb0, FUN_180aed470, FUN_180ae3040, FUN_180ae4680.
- Hammer: the text reader and every setter of these values make generic arrays (type 8, element storage 8), so
  FUN_180ae3040's packed-array text is never reached and a generic array prints "". A struct whose class metadata has
  IsEmbeddedSubClass gets `*kv & 0xfffffffffffc17ff | 0x1400`, subtype 5, saved as `subclass:` + the table.
- Changed: `gdFromString` takes the struct's class; `Kv` tables carry the subtype through kvRead / kvToDoc / kvEqual.
- Tests: `prop-fgd.test.ts` "a struct of an IsEmbeddedSubClass class" (text form from the DLL). No installed FGD uses the
  key, so only a synthetic class exercises it.

### 7. docs/re/MODELDOC_DOCUMENT.md:281, the text of a new document
- Read: FUN_1805ddf80, FUN_1805e0540, 0x1805f6420 (node save), 0x180752830 (RootNode attributes: model_archetype and
  primary_associated_entity flags 0, anim_graph_name flag 8), FUN_1805e4db0, vf74 overrides 0x1806046d0, 0x180604700,
  0x180604740, 0x18091b080.
- Hammer: every singleton is empty, so none is written, and `children` is made at the first child written: no key.
- Changed: `vmdl-document.ts` writeNode; it wrote `children = [  ]`.
- Test: `modeldoc-singletons.test.ts`, the new document's text by hand from those functions.

### 8. docs/re/MODELDOC_DOCUMENT.md:164, who uses `extra_data`
- Read: FUN_1805e4db0 ("IModelDocExtraDataSave", hash 0x43ea55f0), FUN_1805e24a0 ("IModelDocExtraDataLoad"),
  0x1805dc860. The hash occurs once in modeldoc_editor and the strings have only those references; the other DLLs that
  hold them (hammer, modeldoc_utils, toolframework2, resourcecompiler, assetrename; 163 files scanned) have the same counts.
- Hammer: nothing asks for the interface, so the key is never written and one in a file is lost on save.
- Changed: `vmdl-document.ts` writeVmdl writes `rootNode` alone; it wrote the file's array back.
- Test: `modeldoc-singletons.test.ts` (extra_data, empty children, key order after note).

### 9. node-checks.ts:157, the AE_FOOTSTEP override sound check
- Read: FUN_1807bfe20, FUN_1805d7fe0 → FUN_1804a4940 (case-blind class lookup in DAT_1818e17e0), FUN_180ae4b20 →
  FUN_180064ca0 (int32 reads: metadata default -1, `foot` default 0), FUN_180ae4ce0, FUN_180145170.
- Hammer: with the class known and foot equal to the class metadata's verify_override_sound_foot_choice, an empty
  overridesound is the error "Override sound is invalid.".
- Second check (2026-12-23), fixed: a KV3 table finds a member by the hash of its lower-cased name alone (FUN_180ae2a90,
  FUN_1800392c0), so `Foot` is `foot`. `kvRead` / `memberKey` (props/fgd-kv3.ts) are case-blind now, for the FGD rows'
  read, write and remove, the class change and the class metadata too. Before, editing `health` beside a stored `Health` wrote
  both, a file tier0 refuses ("Found duplicate member"). Node attribute keys are still read by exact case (not in this item).
- Changed: `node-checks-gamedata.ts` footstepCheck, `props/model-class-meta.ts` (typed class metadata, now also used by
  fgd-value.ts), `modeldoc-error-list.ts` (the cache follows the game data load, which in the browser can be later).
- Test: `node-checks.test.ts` "AE_FOOTSTEP …": the metadata value 2 (int64) is the installed core/models_base.fgd's, the
  results follow from FUN_1807bfe20.

## Confirmed, no code change

- docs/re/MODELDOC_DOCUMENT.md:89, IKChain 36→37: tier0 FUN_1800f9ee0 with table 0x180320aa0 writes "None"
  (0x1803201a0), not null, for Perlin, TwoBone, DogLeg3Bone and CCD. Doc corrected. The port has no upgraders.
- docs/re/MODELDOC_DOCUMENT.md:277, ChildDocument / ChildDocumentList: vtables 0x18111e0d8, 0x181059f90 against
  0x181055ac0; own functions 0x1807694d0, 0x180768e40, 0x180768fb0; save and load are the base's, no own key.
- Stale notes, not counted: MODELDOC_DOCUMENT.md:186 and :190 were already answered by tools/re/modeldoc_defaults.py.

## Narrowed

### N1. props/fgd-row-info.ts:112, a type text FUN_1804affe0 fails on
- Read: FUN_1804affe0, FUN_1804ae070 ("'%s' is not a valid variable type" 0x181028350, returns 0), FUN_1804ac0f0
  (returns 0), FUN_1804aa020 (0), FUN_1804a7030 (skips to the next '@' 0x181026b48, "WARNING: Failed to parse class
  '%s'.\n", goes on), FUN_1804abb90, FUN_1804aac40 ("Undefined base class").
- Hammer: the whole class is dropped, not the variable, and every class with that base with it.
- Changed: `props/model-gamedata.ts` parsedClasses; `typesOf` has no string fallback any more.
- Test: `prop-fgd.test.ts` "a class with an invalid variable type is not loaded" (derived from the return paths above).
- Left [I]: a bad type inside an @OverrideClass drops only the override; modeldoc_gamedata.json holds it merged
  (web/scripts, outside this package). No @OverrideClass is in the installed models_gamedata tree's own types.

### N2. node-checks.ts:149, the destructible part's hit group
- Read: FUN_1805d9560, FUN_1805d7160, FUN_1805d4140 → FUN_1805d4940 and FUN_1805d4100 (argument 2 = every level;
  disabled nodes stay in), FUN_180809550 (HitboxBase), FUN_180696080 (BasePhysicsShape), FUN_1807efeb0 (+0xcc group_id),
  FUN_180694660 (+0x138 hitgroupname), 0x1805f4a10 (vf 0xd0 = the name), FUN_180145170 / FUN_180145200.
- Changed: `node-checks-gamedata.ts` hitGroupCheck (one error, two warnings). Test: `node-checks.test.ts` "FUN_1805d7160".
- Left [I]: the name / id list (props/prop-choices.ts HIT_GROUPS) is the installed server.dll's, a later build.

### N3. pick-nodes-dialog.tsx:9, the pre-selection
- Read: FUN_1802348e0, FUN_1805e88c0, FUN_180275ff0, FUN_180278c60.
- Changed: the one selected document node starts selected (new `node-widgets/pick-rows.ts`). Test: `pick-rows.test.ts`.
- Left [I]: compiled cloth particles are not served; mode 1 lists the compiled skeleton, not the input skeleton document's.

### N4. node-widgets/pick-names.ts:22 and props/pick-lists.ts:31, the "Skeleton" tree
- Read: FUN_1805e0f20 → FUN_1805e0f40, FUN_180602ef0, FUN_18020e380, FUN_1805f0930, FUN_1802519c0.
- It is the Skeleton singleton of the input skeleton document (session+0x6d0). Comments only.
- Left [I]: its bones from imported source files. Read whole (2026-12-24): 0x1805e0f20, 0x1805e0f40, 0x180602ef0, 0x18020e380,
  0x1805f0930, 0x1802519c0, 0x180278c60. The bones of the document come first (source "document"), then for each entry of the input
  model's list (+0x448 count, +0x450) the skeleton of the imported file (+0x28), with the file's unqualified name as source.

### N5. clip-preview-model.ts:19, the clip filter
- Read: FUN_1800fbc70 (the first DefaultAnimGraph2Reference ends the search, an empty file name included),
  FUN_180bf75c0, FUN_180a41370, FUN_180a40cf0, assetsystem 0x180053860 → FUN_18005c430.
- Changed: `initialSkeleton` stops at that first node. Test: `clip-preview-model.test.ts`.
- Left [I]: the asset relation list the filter uses; the port compares each clip's own skeleton.

### N6. node-widgets/weight-show-values.ts:6, the start value
- Read: FUN_180201140, FUN_180245d00, FUN_1802440b0, 0x180247e30, 0x1802498d0, 0x180201c20, 0x180201ce0, 0x18016ad90,
  FUN_180b9f470, 0x180ba29f0.
- A session copies the application's saved settings; the note that it starts at 0 was wrong. Comment only.
- Closed later: when the tool saves them, and the port of the application's copy, are I_CLOSED_G24.md item 20.

### N7. docs/re/MODELDOC_DOCUMENT.md:210, the IsDefault byte
- Read: 0x180199110, 0x180198140, the attribute constructors (0x18019bac0 stores 0). A scan of the byte stores at +0x178 /
  +0x180 found none that sets it on an attribute; the source register of 0x18013998e was not resolved.
- Closed (2026-12-24): the byte is never set. All 766 attribute constructors store 0; every other nonzero store at +0x178 / +0x180 /
  +0x188 / +0x190 / +0x198 is on another class (node setters, widgets, scene objects); 0x18013998e and 0x180139a9e clear a member of a
  widget; the attributes' vtables are written by their constructors alone, so no copy makes one. The port never treats one as set.

## Read, not closed

- node-placement.ts:15, props/prop-choices.ts:24 (node array order): FUN_1805dc550 appends on registration, FUN_1805e0ce0
  walks it; after a removal or undo the order depends on the session's history, which the port does not keep.
- node-rename-members.ts:46: the hash slot order depends on the edit history.
- MODELDOC_DOCUMENT.md:293 (compile mode values): asset vf 0x88 (assetsystem 0x1800cf210) hands the mode to the resource
  compiler interface (DAT_180586058 vf 0x58), whose side was not read.
- MODELDOC_DOCUMENT.md:276 (.vmodel_template): two filter strings and one attribute editor string; the reader was not read.
- cloth-chain table bundle (Settings FUN_180aad320, Replace FUN_180ab3c10, presets FUN_180aae7e0): not ported.
- node-widgets/detail-layers.ts:5: looked at only. components/MdTreeRow.tsx:9 was closed later: I_CLOSED_G24.md item 21.

## Independent check, second part (2026-12-24, branch `bugcheck-modeldoc2`)

Read again in the binary, all hold: 3's sort (0x180615460), 4 (tier0 0x1800d7b10 whole, 0x1800d79d0, 0x180225020, 0x180225330), 5 (0x180ab48e0),
6 (0x180ed14a0, 0x180aeee20, 0x180ae3040), 7 (tier0 run: "79.2231"), N1 (0x1804affe0, 0x1804a7030), N2 (0x1805d9560, 0x1805d7160), N3 (0x1802348e0,
0x180275ff0, 0x180278c60), N5 (0x1800fbc70), N6 (0x180201c20, 0x180201ce0) and IKChain 36 to 37 (tier0 0x1800f9ee0 with its table).
Read in part: N4 (only through its caller 0x180278c60) and N7 (0x180199110: the byte answers "default"; its writer not searched again).
ChildDocument's own functions (0x1807694d0, 0x180768e40, 0x180768fb0) hold: viewer name, free, copy of the child document. The two vtables were
not compared again.

## Third part (2026-12-24, branch `modeldoc-rest`)

- **The Qt selection rule of the cloth chain table holds.** Read in the Qt5Widgets.dll CS2 ships (FileVersion 5.15.2.0), not in the source: the
  addresses are in the headers of `lib/qt/item-selection.ts` and `item-keys.ts`.
- **Integers of the game data past 2^53, fixed.** 0x180aef460 keeps 64 bits (int64 below 2^63, else uint64), 0x1800ede90 reads and 0x180aea190
  compares them. `intOf` went through a number: 9007199254740993 typed into an integer row became ...992, 9223372036854775807 became
  an unsigned 2^63, and two such values compared equal. `props/fgd-kv3.ts`, `props/fgd-value.ts`, test `fgd-value.test.ts`.
- **The selection's undo interface, right as ported.** vf 0x38 of the PrimarySelectionSet's (vtable +0x40: 0x181054d10) and of the SelectionSet's
  (0x1810549a8) is 0x1800514c0, always true, so 0x180bdaf30 records the set like any node. Track Selection 0x180152090 has one caller, the slot
  of the "Track Selection" button's toggled(true) (0x18004b97d); it goes through 0x180144530 and 0x1805e9ce0 with no BeginUndo and joins the
  newest step (`joinSelection`). The browser runs it at the toggle alone as well.

## Recheck, 2026-12-24 (branch `recheck-g24`)

Second reader, every function read again in the decompile against the port. Browser not run.

- 1: **holds** (0x180a63970, 0x180a63ed0, 0x180a64060, 0x1801622c0, 0x1800dc920).
- 2: **wrong in one point, fixed** in b3beaf5e: neither ToggleFlyout 0x180a77aa0 nor the Hide handler 0x180a77f20 clears the "(Name Filter)"
  text; it goes with the cell, when the node changes. The port cleared it at every opening. No test (component code). The rest holds
  (0x180a77160, 0x180a77020, 0x180a770a0, 0x180a77180, 0x180a77c70, 0x180162440, 0x180a76420, 0x180a77060).
- 8: **holds** (0x1805e4db0, 0x1805e24a0, 0x1805db230). The scan of the other DLLs was not repeated.
- 9: **holds** (0x1807bfe20, 0x1807c08c0, 0x1805f5ba0).
- N4: 0x1805e0f20 and 0x1805e0f40 hold (a look-up of the singleton by type id); its [I] stays.
