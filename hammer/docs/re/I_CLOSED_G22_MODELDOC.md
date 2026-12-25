# G22 ModelDoc: [I] items closed (2026-12-16)

Branch `i-items-g22-modeldoc`. Binaries: modeldoc_editor_20261124.dll (ModelDoc addresses), tier0_20261112.dll
(CSplitString, an export of the same name in the 20261124 build), Qt5Widgets.dll / tools stylesheets of the installed
game for the QMenu tooltip question. Sixteen items closed (10 in the first pass, 11 and 12 in the follow-up, which also
read item 10's save / load key from the code, 13 to 16 in the second follow-up); each code + comment now carries no
`[I]`.

## Closed

### 1. node-checks.ts:54, MorphIncrementalControl peak sort for more than 32 shapes
- Decompiled: FUN_1807d4570 (the check), FUN_1807c2150 (std::sort `_Sort_unchecked`), FUN_1807c1a60 (median guess),
  FUN_1807c1d70 (make_heap), FUN_1807c1f90 (pop hole); the comparison is `comiss` / `ja`, i.e. `a.peak < b.peak`
  (a NaN peak compares false both ways).
- Hammer: copies {morph_shape, peak} into 16-byte records in file order, sorts with MSVC std::sort (insertion sort up to
  32 elements, introsort above with ideal = count), then reports out-of-range peaks and equal neighbour pairs.
- Changed: `shapes.sort(...)` (stable) → `msvcSort(shapes, (a, b) => a.peak < b.peak)` (lib/tier0/msvc-sort.ts, the
  existing bit-exact port of FUN_180a36bd0).
- Tests: `node-checks.test.ts` — 68 vector cases (1..257 records, ties, sorted / reversed / all-equal inputs) produced
  by running FUN_1807c2150 itself in unicorn (`node-checks-sort.vectors.json`, script below); a 40-shape check whose
  equal-pair messages come out in the binary's order (differs from a stable sort).

### 2. node-widgets/cloth-node-list.ts:49, Track Selection lookup (FUN_1805e0b70, flag 0x10)
- Decompiled: FUN_180152090 (Track Selection), FUN_1805e0b10 → FUN_18005a9e0 (MurmurHash2 of the ToLowerFast name,
  seed 0x31415926) → FUN_1805e0b70 (per-scope hash table, one node per hash), FUN_1805dc220 (registration: a held hash
  is never replaced), thunk_FUN_180144530 (selection set).
- Hammer: for each selected item (selectedItems order) one lookup in name scope 0x10 (ClothNode's scope), case-blind by
  hash, the first registered node of a name; hits appended (duplicates kept); a non-empty list replaces the selection.
- Changed: `namedNodes(root, names, catalog)` uses `findInScope` (node-check-context.ts), which now keys the scope
  table by `murmurHash2Lower(name, 0x31415926)` (was a JS-lower-cased string map); previously every node of any class
  with the exact name was taken.
- Tests: `cloth-node-list.test.ts` (case-blind hit, first of two same-hash names, non-ClothNode ignored, item order).

### 3. node-widgets/detail-layers.ts:53, the layer label's +0xd0
- Decompiled: FUN_18079b8b0 (vf 0x238), FUN_18079d5e0 (PhysicsDetailLayer type), factories 0x18079b470 / 0x18079b4f0,
  getter 0x18079b700, setter FUN_18079dda0; the override's attributes (vf 0x2a0 0x18074c000 → +0x109, LAB_18074bff0 →
  +0x108). Every writer of byte +0xd0 in 0x180798000..0x1807a0000: the two factories (zero) and that setter.
- Hammer: +0xd0 is PhysicsDetailLayer's empty_detail_layer_allowed; an override always reads 0, so " { IGNORED }".
  The "{ <class> }" prefix is dropped only when the node IsA PhysicsDetailLayer.
- Changed: one label, `detailLayerLabel` (node-row-label-misc.ts), used by both the outliner and the detail-layer
  pickers (`layerLabel(n, c)`). The outliner's copy had the prefix rule inverted ("{ PhysicsDetailLayer }" on layers,
  none on overrides) and read +0xd0 on overrides; both fixed.
- Tests: `detail-layers.test.ts`, `node-row-label.test.ts`.

### 4. components/BoneMergeTool.tsx:17, the "Load Failed" box's icon
- Decompiled: FUN_1800bd400 (load / merge), FUN_1800bcf40 (save).
- Hammer: every box of the tool is `QMessageBox::warning(parent, title, text, Ok 0x400)`.
- Changed: comment only (the code already used `warning`).

### 5. components/BoneMergeTool.tsx:53, Save As Editor Config
- Decompiled: FUN_1800bcf40, FUN_1805db3e0 / FUN_1805dd590 (document copy), FUN_18074bdc0 (EditorDynamicConfig
  descriptor), FUN_1805e0b10, FUN_1805f8960 → FUN_1805e5500 (thunk_FUN_1805e5520 with "keep as is" 1),
  FUN_1805f5c10, FUN_1805f6c10, FUN_1805dc220, FUN_1805e51c0 (save, its three error strings).
- Hammer: +0x508 empty → the session document's folder; getSaveFileName(tr("Open"), +0x508, "VMDL Prefab Files
  (*.vmdl_prefab);;All Files (*)"), no file name suggested; on a file: +0x508 = its folder; the private document is
  copied, its "@bonemerge" (EditorDynamicConfig scope, case-blind hash) renamed to QFileInfo::baseName(file) when it
  IsA EditorDynamicConfig — same name stays, a byte outside [0-9A-Za-z@_] or a hash another scope node holds leaves the
  name, an empty base name is allowed — then saved; failure → warning "Save Failed" / "Failed to save ModelDoc
  prefab\n\n%s\n\n%s" (path, FUN_1805e51c0's error, here "Failed to write file: %s\n").
- Changed: `prefabForSave` + `qtBaseName` (bone-merge-model.ts); the save writes that copy and shows the box. The tool's
  dialogs share one picker id (the shared +0x508 folder). Browser-only, labelled in the file: the File System Access
  pickers take no start path and show no caption, so the first Save cannot start in the session document's folder.
- Tests: `bone-merge-model.test.ts`.

### 6. props/fgd-value.ts:14, CSplitString::Split
- Decompiled: tier0 20261112 export `CSplitString::Split` 0x180163130 (and FUN_18015af30, an EnsureCapacity),
  callers FUN_180ed14a0 / FUN_180aeee20 (Split(s, -1, {" "}, 1, false)).
- Hammer: the text copied; each round cuts at the earliest case-blind separator match; a piece is kept only when
  non-empty (bIncludeEmpty false), the tail too.
- Changed: comment (the port's `split(' ').filter(non-empty)` is that rule).
- Tests: `props/fgd-value.test.ts` (runs of spaces, leading / trailing spaces, spaces only).

### 7. components/popups/SkeletonPopup.tsx:3, the "IK Display" section
- Decompiled: build 0x18011bc90 (to its end), refresh 0x18011ccf0, the popup vtable 0x181394180.
- Hammer: after "Show Cloth Bones" a QFrame (setFrameStyle 4 = HLine, fixed height 20) and the "IK Display" label; no
  widget follows; the layout is a local of the build, and the vtable has only the build and the refresh.
- Changed: the HLine before the header (`PopupSeparator.tsx`, now shared with ComponentDisplayPopup); comment.

### 8. model-archetypes.ts:103, a favourites wizard's tooltip (+0x20)
- Decompiled: OnAddFavoritesAboutToShow FUN_1800f1bb0 (QAction::setToolTip(+0x20)), the Outliner ctor 0x1800eee50
  (the menu: a plain QMenu, vtable 0x18123cb50 whose event slot is QMenu::event).
- Hammer: Qt 5.15 QMenu::event shows an action's tooltip only with toolTipsVisible; modeldoc_editor imports no
  QMenu::setToolTipsVisible, and no tools stylesheet or binary of the game names `toolTipsVisible` (only Qt5Widgets
  itself). So no tooltip is shown.
- Changed: comment; the menu keeps showing no tooltip.

### 9. components/AnimationControls.tsx:80, Reset Pose Params
- Decompiled: metacall 0x180047f20 (slot 0 OnResetParams), FUN_1801b9f60, FUN_1801db3c0
  (ModelDocEvent_PreviewPartsModified_t), the dock's registration FUN_18012f4f0 → listener 0x1801315b0 →
  FUN_180131f20 per row; the test is `ucomiss` + `jp` (a NaN value is reset too).
- Hammer: each pose row whose value (+0x68) is not 0.0 gets the value 0.0 (unclamped), the parts event (rows refresh)
  and the model's pose parameter.
- Changed: `resetPoseParams` (anim-controls-model.ts) and the button's click.
- Tests: `anim-controls-model.test.ts`.

### 10. node-row-label.ts:154, AnimConstraintPoseSpaceBone label
- Decompiled: 0x18089b810, FUN_1804660f0 (+0x38 count), FUN_180947280 (0x50-byte entries, +0x28 string),
  FUN_18089b4a0 / FUN_18089b520 (the other readers / copy); schema records CBaseConstraint (m_slaves at +0x38,
  CUtlLeanVector<CConstraintSlave>), CConstraintSlave (size 0x50, m_sName +0x28) from schema_modeldoc_editor.json;
  the save / load key read from the code (follow-up): the class save vf 52 0x18089c8c0 calls the base 0x1805f6420
  and then the +0xb8 constraint's vf +8 with the same save context (vtable 0x18122bc78: FUN_180963b70 →
  FUN_180963ee0), which writes `m_name` (+0x20), `m_vUpVector`, `m_slaves` (+0x38, FUN_18095eba0) and `m_targets`
  into the node's own table; the load vf 53 0x18089c890 → vf +0x10 FUN_180961bd0 → FUN_180961610 reads `m_slaves`
  through FUN_18095e030 (0x50-byte entries) → FUN_180962780, which reads each slave's `m_sName` into +0x28
  (FUN_1802a8890). So the label's list is the node's `m_slaves` key and each name its entries' `m_sName`.
- Hammer: no slave → false (the fallback label); else the class name after "AnimConstraint" + " :: " + the non-empty
  slave names joined by ", ".
- Changed: `poseSpaceBoneLabel` (node-row-label-misc.ts).
- Tests: `node-row-label.test.ts`.

### 11. node-widgets/movement-settings.ts:53, the CRange reader's other forms (FUN_180afe510)
- Decompiled: FUN_180afe510, FUN_180065020, FUN_180afe2a0, FUN_18093b6f0, FUN_18093c2f0, FUN_18093c7e0,
  FUN_18093b3c0, FUN_18093deb0, FUN_18093bbe0 (+ table DAT_1816de3b0 read from the file), FUN_18093b5c0,
  FUN_1801a5e00, FUN_180ae4f60, FUN_180ae29e0.
- Hammer: FUN_180afe510(kv, 2, p) writes one float per array element (FUN_180065020's conversion: bool, int,
  uint, double, string V_StringToFloat32, else 0) or one float for any other value, then p[i] = p[i − 1] for i from
  the count to 1. So [x] gives (x, x), [] copies the member before the range (stop: the entry's old speed hi; hop:
  the new stop hi; speed_range: the speed), and an array of more than 2 writes on into the members after the range
  (stop → hop …, speed_range, read last, → stop / hop / start / turn, the uses_range byte (float bits) and the
  capabilities bits, then the next entry). Standard entries sit 0x2c apart in one block, speeds 0x38 apart in a
  vector resized (100 / 100 / 100, capabilities 2) before the first is read, so a long array runs into the next
  entry and an empty one can read a value the entry before wrote.
- Also found while reading the load: with enable_crouch_speeds on and `<Gait>_crouch` missing, Hammer copies the
  gait's entry into the crouch slot (LAB_18093cb6b; the port left the slot as it was); the bools are FUN_180ae4f60
  (string V_StringToBool, else FUN_1800ede90 ≠ 0, so 0.5 is false) and the floats FUN_1801a5e00 (strings parsed); the
  crouch flag is re-read from the struct on every gait. All fixed.
- Changed: new `movement-settings-read.ts` (the load run over the struct's 0x190 bytes and the speeds' storage);
  `kvBool` / `kvOf` in props/fgd-kv3.ts. Writes onto the speeds vector's own fields (+0x160..+0x178) or past the
  struct or the speeds' storage corrupt Hammer's heap / vector; the port drops them (the crash rule).
- Tests: `movement-settings-read.test.ts` (forms, overflow into the next members, the flags and scalars after the
  vector, speeds running into the next element, the crouch copy, bool / float conversions).

### 12. props/prop-rows.ts:63, the group string's KV3 form (PE:0x180011ee0)
- Decompiled: propertyeditor FUN_180011ee0, FUN_180012e90, FUN_180012420, FUN_180b875a0 (modeldoc's copy of the
  domain's GetPropertyInfo: info+0x73 = domain slot 32 at +0x100), FUN_180aa3bc0, FUN_180100860 (the Property
  Editor makes CModelDocEditorPropertyDomain, vtable 0x1813ee938), FUN_180aa3920; RTTI of the three domain vtables
  (CToolAttrPropertyDomain 0x18125cf80, CBaseModelDocPropertyDomain 0x18124dc48 slot 32 = true,
  CModelDocEditorPropertyDomain 0x1813ee938 slot 32 = 0x18004ff40 false).
- Hammer: LoadKV3Text_NoHeader first; every ModelDoc attribute group (19 in the catalog) fails that load (bare words
  that are no KV3 value), so the plain form always runs: split on "/" (empty pieces dropped), autoexpand = info+0x73
  (false for the Property Editor's domain) or a leading '+', then split on ":" (one piece → the whole rest is name
  and label; else pieces 0 and 1).
- Changed: `parseGroupPath` follows the ":" split exactly ("a:" keeps "a:", "b:c:d" is b / c).
- Tests: `prop-rows.test.ts` (the split cases; every catalog group throws in parseKv3 with TYPED_KV3).

### 13. components/ModelDocGround.tsx:4, the ortho pass grid matrix
- Decompiled: 0x180b37640 (the draw), FUN_180b18890 (ortho: camera desc +0x68 == −1), FUN_180b1b3d0 (camera desc
  +0x5c..+0x64, the angles FUN_180b1b9c0 stores and FUN_180543150 builds the view matrix from), FUN_1805282b0 /
  0x180528020 (AngleMatrix with scale 1, origin 0), FUN_180529d10 (ConcatTransforms), DAT_1816f20a8 (rows (0,0,−1),
  (0,−1,0), (−1,0,0)), FUN_180b18e90 → FUN_180b18fa0 mode 0 (PushTransform copies the matrix to the stack top, no
  multiply; mode 1 would concatenate).
- Changed: `md-ground.ts` orthoGridMatrix (float AngleMatrix of the sign-flipped angles, then the concat in the
  binary's summation order); the component sets the line object's matrix from it (it used the camera's left / up
  axes).
- Tests: `md-ground.test.ts` (identity angles give the fixed rows; columns = −col2, −col1, −col0 of AngleMatrix).

### 14. components/ModelDocHelpers.tsx:16, the attachment's three prisms (0x180b10630)
- Decompiled: FUN_180054320 (args of the three calls: origin DAT_181373d40, end (len,0,0) / (0,len,0) / (0,0,len),
  radius len·0.25, 3 sides, caps 1, colour DAT_181374250 = 0xffffffff, shaded 1, mode 0), FUN_180b10630 (param 6 caps,
  8 shading, as the existing solidTube port), PushRenderMode 0x180b18ea0 with table 0x181256270 (0x1f → 0x10),
  FUN_180b27620 (bits 1 / 2 pick the material: neither → DAT_181acbc60), FUN_180b23c30 (DAT_181acbc60 =
  materials/tools/fill_vertex_color.vmat), the pipeline offsets (0x10 → +0x3a00 = D_NO_ZTEST, 8 → D_NO_CULLING, 4 →
  D_SHADED, as BLOCK_TOOL.md §5.1 / COLLISION_SUBDIV_UV.md for hammer.dll's copy of the same table).
- Hammer: the prisms are visible: opaque white, no depth test, back faces culled, the tube's own per-vertex shade,
  built in the attachment's (pushed) matrix space and drawn after the axes. Mode 0x1f was taken for a pick pass; the
  pick target 0x180b0c250 / 0x180b170b0 only tags the draws.
- Changed: `md-helper-geometry.ts` attachmentPrisms (the tube in local space, placed by the frame);
  `ModelDocHelpers.tsx` draws it per attachment with a FrontSide, depthTest-off material, ordered after the triad's
  two axis passes (renderOrder; the pass-2 axis material moved to the transparent list at alpha 0xff so the order
  holds).
- Tests: `md-helpers.test.ts` (3 × 8 triangles, each vertex = the local tube's vertex placed by the frame, shades
  unchanged).
- Still `[I]` in the same header, as separate items: the influence lines (0x180055460's blend 0x18091ed90 and the
  matrix scale +0x20c, not ported; their colour field +0xfc is now traced to the ctor 0x1800540f0, 0x806060ff) and the
  label alignment (3, 3 handed to the scene system's text object).

### 15. node-create.ts:17, the default parent when the singleton is missing
- Decompiled: FUN_1805e0540 (allowed-parent types over the base chain; FUN_1807522d0 = descriptor +0x134 == 1;
  FUN_1805e0f40(doc, type), else doc+0x3c0 the root), FUN_1805e0f40 (the singleton hash at doc+0x378), FUN_1805dc550
  (registers a node only when no singleton of its type is registered: one per type), FUN_1805de370 (with no parent
  the node is registered by FUN_1805dbca0 but FUN_1805f22a0 is not called: unattached).
- Hammer: a missing singleton gives no parent, not the root. Unreachable after FUN_1805ddf80, since singletons are
  never deleted and every class in every document kind finds its type.
- Changed: `defaultParent` returns null on that path and `createNode` then makes nothing (the browser keeps no
  unattached nodes); the root is returned only when no type matches.
- Tests: `node-create.test.ts` (every class of every document kind finds the expected parent after ensureSingletons;
  a root without singletons gives null).

### 16. timeline-model.ts:36, the timeline row text under a proxy parent (vf 0x188)
- Decompiled: FUN_18010b230 (per target child: AnimMarkupBase test, then FUN_18010eda0(child, list, 2) with r8 = r9 = 2
  from the disassembly at 0x18010b794), FUN_18010edc0 (collects AnimMarkupBase, walks every child at depth 2),
  FUN_18010b930 (vf 0x290 == 0 → no item; parent vf 0x188 → the parent's vf 0xd0 name; vf 0x100 = the node type,
  +8 its registered name, e.g. "AnimEvent" from FUN_1807bf6a0; FUN_18007d510 / FUN_180059930 never return null;
  FUN_1805f5ba0 walks up the ancestors' +0xa8), FUN_180a5fe00 (row by strcmp of the text), FUN_180b98e20 (the
  colour); slot 0x188 and 0x290 of every node vtable via RTTI (0x188: only CModelDocFolder 0x1800514c0; 0x290: 12
  AnimMarkupBase classes nonzero, 22 at 0x180032100 = return 0).
- Hammer vs the old port: rows are only the AnimMarkupBase nodes with an item (vf 0x290), their text is the type name
  (not the node name), a Folder parent gives its name, disabled is inherited, equal texts share one row.
- Changed: `timelineRows(root, targets, catalog)` returns {label, nodes, color}; `stringColor` = FUN_180b98e20
  (lib/keybind/murmur.ts murmur2 with seed 0x3501a674); TimelinePane keys rows by text and selects their nodes.
- Tests: `timeline-model.test.ts` (pre-order, no-item classes walked through, Folder text, inherited disabled, row
  merge by exact text, colours checked against a Python transcription of the decompile).
- TimelinePane's own `[I]` (item frames from vf 0x290's outputs, the item widget FUN_180a5e0c0) stays.

## Tried, not closed
- MovementSpeedRow UpdateSliderFromEdit (FUN_180a63970 = slot 10 of CQSliderLineEditFloat, connected to the line
  edit's editingFinished in FUN_180a63320): it reads toFloat, clamps with +0x68 (re-setting the text), then emits
  valueChanged (0, FUN_180a75bc0) and valueChangedByEdit (2, FUN_180a75c00) every time, so with Qt 5.15's
  editingFinished (Return or focus loss with acceptable input) a focus-out without typing emits the shown value;
  closing needs an exact QDoubleValidator::validate / QString::toFloat port, which the repo does not have.
- CapabilitiesField slots: decompiled (OnSelectionChanged FUN_180a77160 emits FlagsChanged per change; OnEditorClosed
  only swaps the icon); the flyout FUN_180a76420 has a "(Name Filter)" edit, Clear, Repair and a filtered tree view the
  port lacks, so the cell is not exact yet.
- TimelinePane items: vf 0x290's frame outputs (AnimEvent 0x1807be4e0 reads the event class's duration_info and the
  ease keys) and the item widget FUN_180a5e0c0 (toolframework) are not ported.
- WeightRow slider +0x8c / +0x94: they are not steps. CQSlider's moc slots (0x180a6fe02..) set +0x90 BackGroundStyle
  (SetBackStyleSlot / Capsule / Area = 0 / 1 / 2), +0x8c BackGroundFill (Empty 0, Standard 1, Subtle 2, Ramp 4,
  Hill 5), +0x94 TabStyle (None, Line, Bar, Brick, Arrows = 0..4), +0x98 LabelPos; the ctor's 1 / 2 are Standard fill
  and Bar tab. Its paint and input: closed 2026-12-23, I_CLOSED_G24_MD3.md item 2.
- node-rename-members hash slot order: decompiled the table (FUN_1806149f0 insert: open addressing, power-of-two
  size, linear probe with displacement FUN_180064a00; FUN_1800d6610 resize; FNV-1a of the ASCII-lowered name with
  the (h << 17 ^ h) + (h >> 21) finish); the slot order depends on the table's size and insert / remove history,
  which the document does not keep.
- prop-choices / node-placement doc node array order: needs a registration-order array (FUN_1805dc550 appends;
  the load ids are post-order, so ids cannot stand in; the single-node removal path was not found).
- pick-names tree (b): it is the session's skeleton document (FUN_180602ef0 = the "Skeleton" type), but that document
  still lacks source-file skeletons (outliner-skeleton.ts [I]).
- md-selection-view %s texts: the formatters are simple (V_UnqualifiedFileName of +0xc0, vf 0x100's type name and
  +0x140's count), but the HUD FUN_18025ad10 that shows them (Physics / Game Preview, View-Only, ScaleSet, …) is not
  ported.
- Fly keys (Think 0x180b975c0 → 0x180b97860): binding hashes, gamepad, per-axis acceleration fields +0xd2c..+0xd4c;
  not ported.
- weight-show-values persistence: the setter 0x18016ad90 writes session+0xf78 and marks the settings dirty
  (FUN_180b9f470) only when the session's settings are the app's current ones; each session has its own copy, and
  the browser's ModelDoc settings store is one global copy, so the field cannot move there 1:1.
- modeldoc-layout sizes, AnimSpeed, SequenceSlot: preview playback / Qt layout code not ported (SequenceSlot and
  AnimSpeed need the compiled sequences' frame counts and a playback rate the browser preview does not have).

## FUN_1807c2150 vector script (unicorn)
```python
import json, random, struct, sys, pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import *
DLL = "tools/re/binaries/modeldoc_editor_20261124.dll"
pe = pefile.PE(DLL); base = pe.OPTIONAL_HEADER.ImageBase; img = pe.get_memory_mapped_image()
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(base, (len(img) + 0xFFFF) & ~0xFFFF, UC_PROT_ALL); u.mem_write(base, img)
STUB, STACK, RET, DATA = 0x70000000000, 0x72000000000, 0x73000000000, 0x74000000000
u.mem_map(STUB, 0x1000, UC_PROT_ALL); u.mem_write(STUB, b"\xc3" * 0x1000)
u.mem_map(STACK, 0x100000, UC_PROT_ALL); u.mem_map(RET, 0x1000, UC_PROT_ALL); u.mem_write(RET, b"\xf4")
u.mem_map(DATA, 0x100000, UC_PROT_ALL)
for d in pe.DIRECTORY_ENTRY_IMPORT:
    for i in d.imports: u.mem_write(i.address, struct.pack('<Q', STUB))
def run(peaks):  # records {CUtlString* = identity + 1, float peak}, 16 bytes
    n = len(peaks)
    u.mem_write(DATA, b"".join(struct.pack('<Qf4x', i + 1, p) for i, p in enumerate(peaks)))
    sp = STACK + 0x80000; u.mem_write(sp, struct.pack('<Q', RET)); u.reg_write(UC_X86_REG_RSP, sp)
    u.reg_write(UC_X86_REG_RCX, DATA); u.reg_write(UC_X86_REG_RDX, DATA + 16 * n); u.reg_write(UC_X86_REG_R8, n)
    u.emu_start(0x1807c2150, RET)
    out = u.mem_read(DATA, 16 * n)
    return [struct.unpack_from('<Q', out, 16 * k)[0] - 1 for k in range(n)]
random.seed(7); cases = []
for n in [1, 2, 5, 31, 32, 33, 34, 40, 41, 50, 64, 100, 150, 257]:
    for kinds in (2, 3, 7, 40):
        peaks = [random.randint(0, kinds - 1) / 4 for _ in range(n)]
        cases.append({'p': peaks, 'o': run(peaks)})
for n in (33, 80, 200):
    for peaks in ([0.25 * (i % 5) for i in range(n)], [float(n - i) for i in range(n)], [0.5] * n, [float(i) for i in range(n)]):
        cases.append({'p': peaks, 'o': run(peaks)})
print(json.dumps(cases))
```

## Independent check, 2026-12-24

Second check of every closed row by another agent (branch `recheck-g22`), reading the decompile again
(modeldoc_editor_20261124.dll unless named otherwise).

| # | verdict | read / not read |
| --- | --- | --- |
| 1 | holds | 0x1807d4570 whole, 0x1807c2150 (the insertion sort for up to 32, the loop's start). Not read: 0x1807c1a60, 0x1807c1d70, 0x1807c1f90; the vectors were not made again |
| 2 | holds | 0x180152090, 0x1805e0b10, 0x1805e0b70, 0x1805dc220 (most) |
| 3 | holds | 0x18079b8b0, 0x18079d5e0, 0x18079b700 (+0xd0). Not read: the factories, 0x18079dda0, the override's attributes |
| 4 | holds | 0x1800bd400: its boxes are `QMessageBox::warning` with 0x400 |
| 5 | holds | 0x1800bcf40, 0x1805e5520, 0x1805dc220. Not read: 0x1805db3e0, 0x1805dd590, 0x1805e51c0, 0x1805f6c10, 0x1805f5e20 |
| 6 | holds | tier0 20261112 0x180163130 whole. Not read: the callers |
| 7 | holds | the end of 0x18011bc90 (from "Bone End Radius" on). Not read: 0x18011ccf0 |
| 8 | holds | 0x1800f1bb0; modeldoc_editor holds no `setToolTipsVisible` string. Not read: Qt, the other tool files |
| 9 | holds for what was read | 0x1801b9f60 (value stored unclamped, parts event, pose parameter). Not read: the click slot in 0x180047f20 with the `!= 0` test |
| 10 | holds | 0x18089b810. Not read: 0x18095e030, 0x180962780, the save and load of `m_slaves` |
| 11 | holds | 0x180afe510, 0x180065020, 0x180afe2a0, 0x18093b6f0, 0x18093c2f0, 0x18093c7e0, 0x18093b3c0, 0x18093deb0, 0x18093bbe0, 0x18093b5c0, the table 0x1816de3b0 from the file. Not read: 0x1801a5e00, 0x180ae4f60 |
| 12 | holds | propertyeditor 0x180011ee0 (both forms), tier0 0x180163130. Not read: 0x180012e90, 0x1813ee938's slot 32; the 19 group strings were not listed again |
| 13 | holds | 0x180b37640 (the ortho branch), 0x180b1b3d0, 0x1805282b0, 0x180528020, 0x180529d10, the matrix 0x1816f20a8 from the file. Not read: 0x180b18890, 0x180b18fa0 |
| 14 | holds for the calls | the end of 0x180054320 (three calls, radius len · 0.25, 3 sides, mode 0x1f). 0x180b10630 only to its ring loop; the pipeline table was not read |
| 15 | holds | 0x1805e0540, 0x1805e0f40. Not read: 0x1805dc550, 0x1805de370 |
| 16 | holds | 0x18010b230, 0x18010eda0, 0x18010edc0, 0x18010b930, 0x180b98e20. Not read: 0x180a5fe00, the vtables behind the list of classes with an item |

The rows under "Tried, not closed" were not checked.

## Recheck, 2026-12-24 (branch `recheck-g24`)

Second reader, every function read again in the decompile against the port. Browser not run.

- 9, its gap: the click slot in 0x180047f20 **holds** (`resetPoseParams`, `anim-controls-model.ts`).
