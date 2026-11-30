# Particle Editor (PET)

Valve's Particle Editor ("pet") is a separate engine tool, not part of Hammer. This document is phase 0
of the browser Particle Editor: where the tool lives, how it is enabled, the schema it edits, the
file format, and its window, as read from the binaries. Every address is build 20261124
(`tools/re/builds.json` does not track pet.dll / particles.dll yet; their copies are
`tools/re/binaries/pet_20261124.dll` and `particles_20261124.dll`).

| file | size | role |
| --- | --- | --- |
| `game/bin/win64/tools/pet.dll` | 9,319,576 | the editor: CPetApp, CPetSession, CQPetMainWnd and the Qt widgets |
| `game/bin/win64/particles.dll` | 6,459,544 | the particle system: every function class, its schema, defaults, KV3 format |
| `game/bin/win64/schemasystem.dll` | | the schema system the two install their bindings into |

Ghidra: pet.dll is imported into the `hammer` project as `/pet_20261124.dll` (full auto-analysis,
18,646 functions). particles.dll is read from the PE (tools below) and by emulation.

## 1. Enabling

`game/bin/sdkenginetools.txt` lists the engine tools. The pet entry is

    m_Name = "pet"  m_FriendlyName = "Particle Editor"  m_Library = "tools/pet.dll"
    m_ToolIcon = "game:tools/images/pet/appicon.ico"  m_AssetTypes = [ "particle_asset" ]
    m_ExcludeFromMods = [ "csgo" ]

so CS2 (mod `csgo`) hides it, and it has to be enabled by hand there. The browser lists it in the
Tools menu, enabled.

## 2. Schema (particles.dll)

The editor builds every property row from the schema that particles.dll installs. It is read in
three steps by `tools/re/schema_dump.py` (records) + `schema_types.py` (types, by emulation) +
`schema_defaults.py` (defaults, by emulation) → `tools/re/out/schema_particles.json`, then
compacted by `tools/re/particle_schema.py` → `docs/data/particle_schema.json`.

### 2.1 Registration

`InstallSchemaBindings` (export, 0x180429a60) stores the schema system and calls 0x1804298e0. That
walks a registrar list (head 0x180656630) in four phases. Each registrar is a
`CSchemaRegistration_<lib>` (RTTI) with one virtual `fn(this, system, phase, err)`:

| lib | virtual | phase 0 builder | common table | enum table | class table |
| --- | --- | --- | --- | --- | --- |
| particles | 0x1800de340 | 0x1800ddf30 | 0x18065a5f0 | 0x1804e19f0 (81) | 0x1804e1c90 (435) |
| particleslib | 0x18038b460 | 0x18038b580 | 0x1805f0b10 | 0x18046d8f0 (19) | 0x18046d990 (22) |
| pulse_runtime_lib | 0x1803a5540 | 0x1803a5660 | 0x1805fda40 | 0x180470540 (11) | 0x1804705a0 (98) |

- Phase 0 builds the lib's *common-type table*: handles for builtins, atomics (Vector, Color,
  CUtlString …), resource handles and a few classes. The handles are stored in .data.
- Phase 1 calls `system->vtbl[0x108](dll, lib, common table, 0x76, enum table)`.
- Phase 2 calls `vtbl[0x110](…, class table)`.
- Phase 3 calls `vtbl[0x118](class table)`.

Tables are null-terminated arrays of record pointers.

### 2.2 Records

Class record (0x70 bytes):

| offset | field |
| --- | --- |
| +0x08 | name |
| +0x10 | module (filled at runtime) |
| +0x20 | i32 size, i16 nFields, i16 nStaticMetadata |
| +0x28 | u8 align (0xff = computed), u8 nBases, i16 MI depth, i16 SI depth |
| +0x30 | fields |
| +0x38 | bases `{i32 offset, record*}` (0x10 each) |
| +0x40 | field metadata overrides |
| +0x48 | static metadata |
| +0x50 | type scope (filled at runtime) |
| +0x60 | flags |
| +0x68 | setup fn |

Each class's `GetSchemaBinding` virtual is `lea rdx, record; call 0x18040f900` (741 thunks).

Field (0x20 bytes): name, type, i32 offset, i32 nMetadata, metadata*. The type is one of:
- `0xf000000000000000 | i`: entry *i* of the lib's common table. Examples: int32 = 10, float32 = 14,
  bool = 16, Vector = 0x12, CPerParticleFloatInput = 0x63.
- `0`: the setup fn fills the type in.

Enum record (0x50 bytes):
- +0x08 name
- +0x18 u8 size, u8 align, u16 flags, u16 nItems, u16 nMetadata
- +0x20 items `{name, i64 value, i64 nMetadata, metadata*}`
- +0x28 metadata

Metadata entry: `{name, value*}`.
- String-valued keys (`MPropertyFriendlyName`, `MPropertyStartGroup`, `MPropertySuppressExpr`,
  `MPropertyAttributeEditor`, `MPropertyAttributeChoiceName`, `MPropertyAttributeRange`,
  `MPropertyDescription` …) point at a `char*`.
- `MPropertySortPriority` and `MParticleMin/MaxVersion` point at an i32.
- `MGetKV3ClassDefaults` points at a function.

### 2.3 Types

A setup fn (`op` in ecx, record in rdx) handles op 0 by asking the type scope (`[rdx+0x50]`) for
each non-common type and storing the handle at `[[rdx+0x30] + 0x20·i + 8]`. The scope slots, read
from the call sites:

| slot | call |
| --- | --- |
| 0x28 | builtin(index into schemasystem's table at 0x18004ba80: `<invalid>`, void, char, int8 … float64, bool) |
| 0x30 | ptr(T) |
| 0x38 | atomic(name, size, align) |
| 0x40 | atomic_t(name, size, align, T) |
| 0x48 | collection(name, size, align, elem size, T, 0, fn) |
| 0x50 | atomic_tt(name, size, align, T1, T2) |
| 0x60 | declared class(name) |
| 0x68 | declared enum(name) |
| 0x70 | fixed array(T, count, …) |
| 0x80 | bitfield(bits) |

`schema_types.py` runs phase 0 and every setup fn in unicorn against a recording scope. Each call
returns a handle that remembers its slot and arguments. All 555 classes get a full type, for
example `CUtlVector<CParticleFunctionOperator*>`, `CStrongHandle<InfoForResourceTypeIMaterial2>`
or `char[128]`.

### 2.4 Defaults

`MGetKV3ClassDefaults` functions use a thread-safe static (`_Init_thread_header` 0x180429e80,
footer 0x180429e14). They construct a default instance on the stack and serialize it through one
helper:
- 0x180100ae0(kv, &object, class info) for most classes;
- 0x1800e31c0 for CParticleSystemDefinition;
- 0x1800ddb80 for some.

`schema_defaults.py` runs each one with a fake TEB, so every guarded static initialises, and a
bump-heap `g_pMemAlloc` (slots 0x00/0x08 Alloc, 0x10 Realloc, 0x68 Alloc(tag, n), 0x88 GetSize).
It stops at the serializer and reads the object through the schema.

Results: 430 of 520 classes decode, including 392 of 397 C_OP_/C_INIT_ functions and
CParticleSystemDefinition (max particles 1000, bounding box ±10, radius 5, lifetime 1, max time
step 0.1, …). The remaining 90 build their KV3 without an instance (CParticleInput and the input
classes, ParticleNamedValue*, the abstract function bases, a few structs). Their values come from
the classes that hold them (`input_defaults`: the value most functions construct each input class
with).

### 2.5 Function definitions

Each function class has a static `CParticleFunctionDefinitionTyped<T>` instance (376):
- `+0` vtbl, whose slot 2 is the class's GetSchemaBinding;
- `+0x20` the name PET lists it as ("Alpha fade and decay" = C_OP_FadeAndKill);
- `+0x28` an int: −2 for most; −1/0/1/3 for a few. **Not read yet.**

The system list a function goes into follows from its base class:

| base class | list |
| --- | --- |
| CParticleFunctionPreEmission | m_PreEmissionOperators (49) |
| CParticleFunctionEmitter | m_Emitters (4) |
| CParticleFunctionInitializer | m_Initializers (98) |
| CParticleFunctionOperator | m_Operators (161) |
| CParticleFunctionForce | m_ForceGenerators (16) |
| CParticleFunctionConstraint | m_Constraints (13) |
| CParticleFunctionRenderer | m_Renderers (35) |

## 3. File format (.vpcf)

- A `.vpcf` is KV3 text whose root is `_class = "CParticleSystemDefinition"`. Every function is an
  object with `_class`.
- Only values that differ from the class defaults are written.
- particles.dll registers the format as `vpcf66`, GUID `{dd571be4-586e-4f41-8b2d-5bbc969e1c53}`
  (record 0x1804d86e8: name pointer, then the 16 GUID bytes).
- The compiled game files (`vpcf_c`) carry the format they were saved with, e.g.
  `particles/ambient_fx/ambient_smokestack.vpcf_c` has `format:vpcf54:version{326b1595-45e8-4004-aa5a-3e08655ff51f}`.
- The compiled DATA block is the same KV3. `tools/thumbsrv` returns it as text:
  `GET /particle?path=particles/….vpcf`, or `thumbsrv --particle <path>`.

Open/save dialog filter (0x180022a50):
`Particle System Definition (*.vpcf);;Particle System Definition Autosave (*.vpcf_autosave);;All Files (*)`.
New files are named `untitled_particle_<n>`.

## 4. Window (CQPetMainWnd)

### 4.1 Construction

The constructor 0x1800831e0:

1. `setDockNestingEnabled(true)`, `setAnimated(false)`.
2. Adds a toolbar to the top area (0x18008bc20, CQPetStaleVersionToolBar).
3. Sets the central widget: **CQParticlePreview** (0x180055890).
4. Creates five docks:

| dock (object name) | title | widget | initial size |
| --- | --- | --- | --- |
| PET2_PropertyDock | Properties | property editor host (splitter + property tree) | 300×500 |
| PET2_AssetPaneDock | Current assets | CQPetAssetPane 0x180081bb0 | 500×500 |
| PET2_FunctionDock | Functions | 0x18004e0e0 | 300×500 |
| PET2_PreviewControlsDock | Controls | CQParticlePreviewControls 0x18005e2a0 | 500×500 |
| PET2_UndoDock | Undo | undo view 0x180359a80 | 300×500 |

Every dock's minimum size is 100×100.

Default layout (0x180082430, also the View → Default Layout action):
- `addDockWidget(Left, Functions)`
- `addDockWidget(Bottom, Current assets)`
- `splitDockWidget(Functions, Properties, Horizontal)`
- `addDockWidget(Right, Controls)`
- `splitDockWidget(Controls, Undo, Vertical)`

So, from left to right: Functions | Properties, then the preview, then Controls over Undo, with
Current assets along the bottom. No `setCorner` call is made, so Qt's default corners apply and the
bottom area spans the full width.

"&Toggle Window Lock" (checked by default) sets every dock's features to 0: not closable, movable or
floatable.

Menu bar:

| menu | contents |
| --- | --- |
| File (0x180413a80) | &New, &Open, &Reload From Disk, &Save, Save &All, &Close, Close All, Open All In &Directory…, &Recent Files, &Recent Directories, &Version Control, Copy System Definition… |
| Edit | &Undo / &Redo (text "Undo %1" / "Cannot Undo"), Cut/Copy/Paste/Delete via the PetSession commands |
| View | Default Layout; the toggle actions of Properties, Functions, Controls, Undo, Current assets; &Display System Information (checked); &Toggle Window Lock (checked); Show Screenspace Overlay (only when enabled); Show Debug Visualizer; Show Profiler; Show Reference Navigator |
| the base editor window's menu (0x1801053b0) | |
| Help (0x180413ef0) | &Help…, &About |

The window title is "Particle Editor".

### 4.2 Functions dock (0x18004e0e0)

A QVBoxLayout, refreshed by 0x18004ee30 → 0x18004eca0 (header text, visibility) and 0x1800507d0
(the list):

1. A row:
   - "Previous System" and "Next System" tool buttons, 24×24, disabled until there is history. Their
     icons are `valve_style/arrow_left_disabled.png` / `arrow_right_disabled.png`, which the install does
     not ship, so Qt draws them without an icon;
   - the parent/child breadcrumb (0x180347af0, signals ParentChildAssetSelected / Hovered);
   - an elided label (0x180347840, min width 32, stretch) with `"Now editing: " + <the asset's CONTENT
     path>` (0x18004eca0; empty with no system);
   - "Show Asset Menu", 20×20, `common/dropdown_menu.png`.
2. A row with three command buttons (0x18031f8d0, each bound to a command id, stretch 1):
   - **Add Function** (`common/add_sm.png`, blue);
   - **Add Existing Child** (`common/add_sm_green.png`, green);
   - **Add New Child** (`common/add_new_sm.png`, green).

   Their stylesheets, verbatim:

       QPushButton { background-color : rgb( 49, 69, 80 ); border: 2px solid rgb( 143, 171, 187 ); border-radius: 5px; min-height : 18px; font: bold 11px; } QPushButton:hover:!pressed { background-color : rgb( 100, 140, 160 ); } QPushButton:disabled { background-color : rgb( 40, 44, 46 ); border: 2px solid rgb( 106, 111, 114 ); }

   The two child buttons use rgb(57,80,49) / border rgb(157,187,143), hover rgb(110,160,100) and
   disabled rgb(41,46,40) / rgb(107,114,106).
3. The **Base Properties** row: the row button below with no function (slot SelectBaseProperties).
4. The function list (0x180346c20): a QScrollArea, widget resizable, a QVBoxLayout with spacing 0,
   accepts drops (mime `application/x-pet-particle-function`).

Rows 2 and 3 are hidden (vtable slot 0x58, setVisible) while no system is open (0x18004eca0).

**The list (0x1800507d0).** For each ParticleFunctionType_t in the order **8, 0, 1, 2, 3, 4, 5, 6**,
it adds:
- a header (0x18004d980);
- one row per function of that type;
- 4 px of spacing.

Type 8 is included only while the system's `m_bEnableNamedValues` is set (FUN_18011f990). After the
types it adds the Children header (type 7, a subclass with AddNewChild), one row per child
(0x18004cb10), and a stretch.

The type names come from the table at 0x180816e00 (FUN_18011a090):

| type | name |
| --- | --- |
| 0 | Pre Emission Operator |
| 1 | Emitter |
| 2 | Initializer |
| 3 | Operator |
| 4 | ForceGenerator |
| 5 | Constraint |
| 6 | Renderer |
| 7 | Children |
| 8 | Variables |

**Header (0x18004d980).** An HBox with an add tool button and a QLabel with the name (12 px bold).
- Every type gets `common/add_sm.png`, tooltip "Add New %1", which emits AddFunctionOfType.
- Children instead gets `common/add_sm_green.png` "Add Existing Particle System" and
  `common/add_new_sm.png` "Add New Particle System", and accepts drops.

**Row button (PET_EditFunctionButton, 0x18004b520; texts 0x18004bb80).** A checkable QPushButton
(property `bCurrentActiveFunction`, no focus) holding an HBox:

| order | widget | details |
| --- | --- | --- |
| 1 | checkbox (function rows only, after 2 px) | PET_FunctionToggleEnabledCheckbox: 16×16, tooltip "Disable", checked = enabled |
| 2 | name label | 14 px bold, rgb(142,197,224), right aligned |
| 3 | second label | 12 px, rgb(165,152,138) |
| 4 | notes label (stretch) | elided, 10 px italic, rgb(145,145,145); `m_Notes` QString::simplified, with a trailing space; tooltip = the notes |
| 5 | fourth label | 10 px, hidden |
| 6 | drag handle (rows with a function) | 0x180346b20: `propertyeditor/array_drag_handle.png`, Qt::OpenHandCursor, tooltip "Drag To Reorder" |
| 7 | 2 px spacing | |

The font helper 0x1803281a0 sets the pixel size and bold. The name, second label and tooltip come
from the function node's vtable +0x108 (three strings; what the second string holds is not read).
With no function the name is "Base Properties", tooltip "Edit global system properties".

**Function row (CQParticleFunctionWidget, 0x18004c450).** [row button (stretch)] [remove tool button:
PET_FunctionRemoveButton, `common/remove_sm.png`, tooltip "Remove"], vertically centred.
- 0x1800504d0 checks rows of types 2–6 against the attributes other functions write. Under a condition
  not fully read, the name turns Qt::red (QColor(7)). This is the "Other functions write to the same
  attribute(s)" warning.

**Child row (CQParticleChildWidget, 0x18004cb10).** The row button with a checkbox (`m_bDisableChild`).
It shows "Delay(%.2f)" (`m_flDelay`) and "Endcap" (`m_bEndCap`).

### 4.3 Preview (CQParticlePreview 0x180055890)

Toolbar actions:
- Restart Sim (control_first_sm);
- play/pause (control_play_sm / control_pause_sm);
- Stop Sim (control_stop_sm);
- Stop Sim With Endcap (pet/stop_with_endcap);
- Restart Across All Tools (pet/restart_global);
- AutoRestart, with "Auto-Restart Time:" and "Forced-Restart Time:";
- Forced-Restart Play Endcap;
- Reset Camera (pet/reset_cam);
- Move Camera To Origin;
- Set Detail Level (pet/detail_level_{low,medium,high,ultra}, ParticleDetailLevel_t, label
  "Detail Level : %s");
- Toggle Profiler ("Profile");
- Toggle Debug Visualizer ("Visualize").

Overlay messages:
- "Must Save to Build Asset Resource to Preview!"
- "System will not end on stop!"
- "(Cannot preview - no valid asset / resource name.)"
- the system-information text "Current System: Active/Max/Allocated: …".

Gizmo commands: GizmoTranslate (T), GizmoRotate (R), HideGizmo (Esc).

The preview is the main window's central widget, so it has no dock title.

### 4.4 Controls dock (CQParticlePreviewControls 0x18005e2a0)

A QVBoxLayout, top to bottom:

1. A row:
   - an editable QComboBox of the control point configurations, disabled until there are any;
     renames commit on Return / editingFinished (OnConfigurationNameChanged);
   - QPushButtons with icons only:

     | icon | tooltip |
     | --- | --- |
     | `common/add_sm.png` | Add Config |
     | `common/remove_sm.png` | Remove Config |
     | `common/reload_sm.png` | Reset Preview State |
     | `common/save_sm.png` | Commit Preview State |
     | `common/copy_sm.png` | Copy Preview State |
     | `common/paste_sm.png` | Paste Preview State |

   The undo texts are "Add/Remove Control Point Configuration '%s'".
2. QGroupBox **"Control Points"** (minimum 325×100, stretch 1): a scroll area (widget resizable, aligned
   top-left) whose VBox holds the point widgets, then a spacer. Each point is "Point #%1", with:
   - Position / Orientation / Color;
   - Attach mode: Self / Parent / Self With Wearables;
   - "Lock this position when switching between systems";
   - "Convert Control Point #%d to Variable…".
3. QGroupBox **"Preview"**:
   - QGroupBox "Preview System": a read-only, disabled QLineEdit and a checkable lock tool button
     (`common/lock_sm.png` off / `unlock_sm.png` on, unchecked; OnLockPreviewSystemToggled);
   - an asset picker (DAT_180939778 vf 0x80: types "Models", label "Pet Preview Model");
   - "Item:" combo (min width 100, 40 visible) and "Display Set" checkbox (checked);
   - "Skin:" combo, "Body Part:" combo and a 64 px QLineEdit (int 0–1000).
4. "Simulation rate:" QLineEdit (QDoubleValidator 0–100, 3 decimals, stretch), then "Ground:" combo
   (None = 0, Grid = 1, Plane = 2), then the "Draw Control Point Axes" checkbox.
5. "World Gravity:" vector widget (0x180346380, starts at 0 0 -800, EditingFinished(Vector)), then the
   "Groundplane is Water" checkbox (unchecked).
6. "World Wind:   " (the label has three trailing spaces), a spacer, a vector widget (starts at 0 0 0),
   then a 141 px spacer.
7. The animation widget (0x1803ed170: SelectedAnimationChanged, SelectedPreviewAnimationClipChanged,
   PlaybackSpeedChanged, AnimationLoopingChanged).
8. "Frame", a 32 px int field (0–1000, disabled), then "Hit Boxes", "Set:" combo, and a "Draw" checkbox.
9. "Attachments", then the "Draw Axes" and "Draw Names" checkboxes.
10. A stretch.

The convars are pet_preview_gravity, pet_preview_wind and pet_preview_underwater.

### 4.4b Undo dock (0x180359a80)

A QVBoxLayout with spacing 0 and margins 0:
- a QToolBar with 16 px icons:
  - "Undo", `common/undo_sm.png` (PerformSingleUndo);
  - "Redo", `common/redo_sm.png` (PerformSingleRedo);
  - both are disabled at start;
- a QTableWidget with 2 columns:
  - no headers, no grid, no selection, no editing, a pointing-hand cursor;
  - column 0 is 12 px, for the `common/undo_list_item.png` / `undo_list_active.png` icon;
  - the last column stretches;
  - RowClicked(int) jumps to that step.

### 4.4c Current assets dock (CQPetAssetPane 0x180081bb0)

An embedded asset browser from assetbrowser.dll (DAT_180939778 vf 0x90), with two pages:
- "Browse All Particle Systems";
- "Open Particle Systems", the working set of open sessions. This page is the current one.

Signals: AssetSelectionChanged, CurrentWorkingSetChanged, ParentChildAssetSelected / Hovered.

### 4.4d Properties dock host

PET builds a QWidget with a VBox holding a vertical QSplitter. Into it goes the property editor from
the property editor system (DAT_1809397a8 vf 0x58, flags 4), with a minimum size of 100×100.

The editor is propertyeditor.dll CQPropertyEditor 0x180034ee0 (build 20261124, Ghidra
`/propertyeditor_20261124.dll`). With flags 4:
- **toolbar** (0x18003a760, 16 px icons): a QLineEdit with the placeholder "(Property Name Filter)", then
  a settings tool button (`common/toolscene_settings_button.png`, instant popup) with this menu:
  - Show Hidden Attributes (`propertyeditor/show_hidden_sm.png`, checkable);
  - Raw Edit Mode (`propertyeditor/raw_edit_mode.png`, checkable);
  - separator;
  - Show Groups (checked);
  - separator;
  - Multiselect: Show Common (Intersection);
  - separator;
  - Expand All, Collapse All, Default Expand/Collapse.

  Flag bit 0 drops the filter edit and bit 1 drops the menu.
- **title labels**: an HBox with a bold title label and a second label, both hidden by flag 4.
- **splitter**: a vertical splitter holding the row list (a custom QAbstractScrollArea), then the help
  widget (help system vf 0x68), which flag 8 leaves out.

Hammer's Object Properties uses the same property editor.

### 4.5 Property editors

pet.dll registers attribute-editor factories with the property editor, keyed by the schema's
`MPropertyCustomEditor` / `MPropertyAttributeEditor`:

| editor | class |
| --- | --- |
| PerParticleFloatInput() and friends | CQParticleFloatInputEditor family |
| vector inputs | CQParticleVecInputEditor family |
| transform input | CQParticleTransformInputEditor |
| model input | CQParticleModelInputEditor |
| variable ref | CQParticleVariableRefEditor |
| SequencePicker( n ) | CQAttributeEditor_SequencePicker |
| control point | CQControlPointEditor |
| named value | CQNamedValueEditor |
| curve | CQParticleCurveEditor, plus CQBiasEditor / CQBiasCurveView |

The float input editor (0x180040670) changes its rows with `m_nType` / `m_nMapType`. Its labels:
- random: Random:, Random Seed:, Constant / Varying, Randomly Flip Sign;
- mapping: Input Range:, Output Range:, Reverse Input / Output Range, Multiply By:, Clamped / Looping;
- notched: Notched Range:, Value Inside / Outside Range:;
- rounding: Round Type: (Round Nearest / Down / Up);
- noise:
  - Noise Type: Perlin / Simplex / Worley;
  - Noise Modifier: … / Contrast / Loopy / Sparse / Zebra / Blobby / Highlight / Alternate / Feedback;
  - Noise Octaves:, Noise Frequency:, Noise Offset:, Noise Change Rate:, Noise Range:;
  - Noise Turbulence:, Turbulence Freq Scale:, Turbulence Mix:;
  - Static / Live Preview, Preview Scale:;
- detail levels: Detail Level: Low/Medium/High/Ultra;
- other: CP#, Subset, No Camera Fallback Value, Use BBox Center, not CP, Compare To:;
- bias: Bias: / Exponent: / Gain:.

The icons are the `tools/images/pet/float_*.png` set (one per PF_TYPE_/PF_MAP_TYPE_).

### 4.6 Commands and keys

`core/tools/keybindings/pet_key_bindings.txt` holds the default keys. The descriptors (bindings.py
→ `tools/re/out/bindings_pet.json`) are:

| context | commands |
| --- | --- |
| PetApp | FileNew, FileOpen, FileSave, FileSaveAs, FileClose, FileReload, ClearRecentFiles, VersionControl*, Activate{Next,Previous}EditorSession, {Next,Previous}Session, FileOpenDir, FileSaveAll, FileCloseAll, ResetLayout, RestartPreview (Ctrl+R), RestartGlobal (Ctrl+Shift+R), StopSim (Ctrl+T), StopSimWithEndcap (Ctrl+Shift+T) |
| PetSession | Undo 0x18002f110, Redo 0x18002f120, Cut 0x1800319a0, Copy 0x180031a00, Paste 0x180031da0, Delete 0x180031f60, Toggle 0x180033050 (Shift+Space), AddFunction 0x18002e4d0 (Ctrl+Shift+A, Tab), AddChild 0x18002e7a0 (Ctrl+Shift+C), AddNewChild 0x18002eaa0 (Ctrl+Shift+N) |
| ParticlePreview | GizmoRotate, GizmoTranslate, HideGizmo |

Session events (PetEvent_*_t):

| | |
| --- | --- |
| documents | DocumentModified, DocumentReplaced, NodesModified |
| functions | FunctionListChanged, FunctionEnableDisableChanged, SelectionChanged |
| preview | PreviewSessionChanged, PreviewStateChanged, PreviewConfigSelectionChanged |
| control points | ControlPointListChanged, ControlPointValueChanged |
| values and tools | NamedValueChanged, ProfilerActiveChanged, VisualizerActiveChanged |

Child rules (0x18002e8a0 … 0x18002ef80):
- "Save this particle system before creating a new child for it."
- "This asset is cannot be a child because it is already a parent!"
- a warning when parent and child are in different directories.

## 5. Browser Particle Editor (web/src/features/particles)

The tool opens from Hammer's Tools menu ("Particle Editor", enabled). It opens as a floating, dockable panel of the
main window, like the Asset Browser (`workspace-api.ts` openParticleEditor), with its own menus, docks
and keys. The keys are taken only while focus is inside the panel (`[data-engine-tool]`); Hammer's
keyboard routing skips events from there. The pieces map to this document as follows:

| piece | from |
| --- | --- |
| `src/lib/kv3/` | KV3 text read/write in the layout Valve saves (tabs, `key = ` with the value on the next line, objects in arrays end with `,`, `[  ]`) |
| `particle-schema.ts`, `src/data/particle_schema.json` | §2: classes, fields, metadata, defaults, function names and lists |
| `vpcf-document.ts` | §3: `vpcf66` header; doubles from the schema types; `trimDefaults` (members equal to the class or containing-class default) |
| `particle-edit.ts` | the PetSession commands: AddFunction, Delete, Toggle (m_bDisableOperator), drag reorder; a value set back to its default is removed |
| `pet-layout.ts`, `components/PetDocks.tsx` | §4.1: the docks, their default layout and sizes, the window lock |
| `function-types.ts`, `components/FunctionsPane.tsx`, `FunctionTypeHeader.tsx`, `FunctionButton.tsx`, `FunctionRow.tsx`, `ChildRow.tsx`, `PetCommandButton.tsx` | §4.2: header row, command buttons (styles verbatim), Base Properties, per-type headers in pet.dll's order, row buttons (fonts and colours), remove buttons, drag handle |
| `components/PreviewPane.tsx` | §4.3: the toolbar, with the tool scene's light rig list; the view runs the active system through `features/particle-sim` (`PARTICLE_SIM.md`) at the Controls dock's simulation rate, lit by the rig (`features/toolscene-lighting`), over the rig map's sky, in a linear HDR target that is bloomed and tone-mapped (`features/toolscene-sky`, `features/toolscene-post`); the overlay shows the simulation's Active/Max/Allocated; functions it does not run yet are listed under the view (`PET_LIGHTING.md`) |
| `components/PetGrid.tsx`, `components/PetGroundPlane.tsx` | the ground (None / Grid / Plane): the widget's CToolSceneGrid and CToolRenderableGroundPlane; Draw Control Point Axes draws CToolSceneAxis after post-processing (`PET_LIGHTING.md` §9) |
| `components/ControlsPane.tsx`, `PreviewSettings.tsx` | §4.4: the configuration row and its six icon buttons, Control Points, Preview, simulation rate / ground / gravity (0 0 -800) / wind. The model controls stay disabled until the preview loads a model |
| `components/UndoPane.tsx` | §4.4b |
| `components/PropertiesPane.tsx`, `PropertyFilterBar.tsx`, `property-view.ts` | §4.4d: "(Property Name Filter)", the settings menu (Show Hidden Attributes, Raw Edit Mode, Show Groups, Expand / Collapse All), rows over a help panel |
| `components/ObjectFields.tsx` | the property editor's rules: base fields first, MPropertyStartGroup (`+` = collapsed), MPropertyFriendlyName, MPropertySuppressField / MPropertySuppressExpr (`suppress-expr.ts`), MParticleAdvancedField |
| `hooks/use-pet-keys.ts` | §4.6: pet_key_bindings.txt |
| `tools/thumbsrv` `/particle` | game particles (vpcf_c) as KV3 text |

## 6. Not read yet (next phases)

- The float input editor's row visibility per `m_nType` / `m_nMapType` (constructor 0x180040670;
  the update slot is not found yet). The browser shows every member of an input under its
  expanded row.
- The `m_nBehaviorVersion` a new system gets (PET's FileNew path). New browser systems leave it at
  the constructor default 0.
- Add Child / Add New Child (0x18002e7a0 / 0x18002eaa0), and the asset menu.
- The preview camera's bindings (CQParticlePreview, IBindTarget). The browser view orbits.

- The function picker (CQPickParticleFunctionUI 0x180016250): its grouping, search, and the
  "Only one allowed" / "Singleton" / version filters. It reads MObsoleteParticleFunction,
  MGPUParticleFunction and MParticleMin/MaxVersion (strings at 0x1800525a0).
- `+0x28` of the function definitions.
- The asset pane's two views ("Open Particle Systems" / "Browse All Particle Systems").
- The exact KV3 the save writes: whether nested input objects are trimmed to their non-default
  members. Check it against a file saved by the real tool.
- The simulation itself (particles.dll's operators) for the preview and for maps.
