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
- `+0x28` an int (`n28` in particle_schema.json), read by the Add dialog (pet 0x1800525a0): −2 Generic, −1
  Singleton (a class the system already holds is listed but not pickable, compared case-blind), ≥ 0 an index into
  the group names at 0x180740720 (Position, Radius, Alpha, Tint, Rotation, Yaw). The "%s: Only one allowed" and
  "%s (%s used by '%s')" texts are built into a CUtlString that is never shown in this build.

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

Toolbar, in order **[D 2026-12-25]** (`PetPreviewToolbar.tsx`), 16 px icons:

| button | what it does |
| --- | --- |
| play / pause (checkable) | stops the scene's clock (scene widget +0xb8): neither the effect nor its restarts run |
| Restart Sim (control_first_sm) | RestartPreview 0x180024360: a **new** effect (node vf 0x80 0x1803dacd0), its points set again, the most seen again |
| Restart Across All Tools (pet/restart_global) | RestartGlobal 0x1800243e0 → particles 0x1800b1f30: every collection of the definition, also as a child in another effect, stops with a kill and starts again in place (0x18003ff10). `restart-definition.ts` |
| Stop Sim, Stop Sim With Endcap | 0x180024470, 0x1800244a0: plain actions, never shown as pressed. They turn the auto restart off (+0xe0 = 0, 0x1803db660) though its button stays down |
| AutoRestart (checkable, on) | 0x1800168d0 case 5: turned on it starts a new effect; writes +0xe0 |
| Reset Camera, Move Camera To Origin | the camera |
| Visualize, Profile (checkable, with text) | the debug visualizer and the profiler (§4.3b). A click turns them over; only a click changes the button's own look, so a window closed or opened from the menu leaves it as it was |
| "Detail Level : %s" | a menu at the cursor, Low / Medium / High / Ultra (0x180057b60); writes r_particle_max_detail_level (0x180057dc0), 3 at the start. Running effects' PARTICLE_DETAIL_LEVEL inputs follow at once; the children an effect has are chosen when it is made, and the choice restarts nothing |
| Auto-Restart Time, Forced-Restart Time | 40 px edits, QDoubleValidator 0 to 600 with 3 decimals, "0.00" |
| Forced-Restart Play Endcap (on) | node +0x160 |

The effect's own restart, each frame of the tool scene (0x1803db6b0, `pet-auto-restart.ts`):

- forced: past the time (> 0, strictly past, the effect's own clock) it is stopped once, with the endcap or with a kill, and a new one starts when it
  is finished. AutoRestart does not matter;
- else, with +0xe0 set, a finished effect starts anew once the auto time has passed since a frame first saw it finished; at 0 at once.

+0xe0 is set again by the preview's update 0x180058690: a Controls dock change, another active session, a save under a new name. With Loop
off and a frame in "Frame" it leaves +0xe0 clear.

**The preview model's sequence starts the effect** (0x180059880, every frame, paused or not; `pet-sequence-start.ts`): with Loop off (session +0x214), a
finished effect puts the sequence back to cycle 0 (0x1803c3f40). With a frame in "Frame" (+0x1d8, not 0) the preview then waits (+0x56d) until
the sequence's frame (its last frame's number times the cycle, 0x1803c02b0) has reached it, starts a new effect and clears +0xe0.

**The preview model's settings** are the session's (ctor 0x18002d0c0), like all of the Controls dock's: every open file has its own
(`pet-dock-settings.ts`). `pet-model-choice.ts`:

- sequence (+0x1d0): the list has the model's sequences without delta (vf 0x70) and hidden ones (vf 0x78), sorted without case (0x1803ef1f0,
  0x1800716c0); it is enabled with two or more. Any change in the dock starts the sequence again at cycle 0 (0x180058690 → 0x18005ba50);
- Play sets the playback speed +0x208 to 1 or 0 (it scales the node's time, 0x1803bc890); Loop off is the controller's mode 2: the cycle stops at 0 and 1
  whatever the sequence says, Loop on wraps every sequence (animationsystem 0x18006e8c0). The widget's slider and frame number are made hidden
  (0x1803ed170 calls setVisible(false) on +0x60) and nothing shows them;
- the "Body Part:" list is made again by a full refresh (0x180061c20: another model, configuration or previewed session) and is back on its first part;
- skin (+0x1e8, `%d: "%s"`): the material group by name; body parts (+0x1f0): name and value, 0 for a part not in the list (0x1800bc9a0). Every part
  is applied, so without a choice each part shows its first one, over the model's default mask;
- another model (0x180030000) keeps the sequence and the skin it has by name, else takes its default sequence and first skin; body parts it lacks
  leave the list;
- "Item:" is always empty in CS2, so no loadout comes in: 0x1800305d0 and 0x180062490 ask ToolService_001 vf 0x1c8 (engine2 0x1801f9e50), that
  asks Source2Server001 vf 0x178, and server.dll 0x180dd0970 returns null. "Display Set" is a bit nothing reads then. The model's scale (ToolService
  vf 0x180, engine2 0x1801fa130 → client.dll 0x180b68fb0) is the constant 1.

**The configuration row** [D 2026-12-25] (`pet-config.ts`, `pet-config-state.ts`): the session keeps the name of the control point configuration in
use (+0x170; names compare without case, 0x18011e490).
- A file opens (0x18002e240) with its first configuration applied. One without any gets a new one, "preview", then "game", then "Config N": no undo
  step, the document stays unmodified, and a later save writes it. A document that lost the one in use (undo, reload: 0x180034280) goes to its first.
- A new configuration (0x18002f130) has a driver for each point the system reads and does not write itself; one with an initial value sits there
  (world origin, "self"), the others keep the constructor's values (0x180125050). Its preview state is the constructor's (0x18011e600).
- Apply (0x180032bc0): the whole preview state (ground, model and its choices, rates, gravity, wind, the draw flags), then for each listed point
  with a driver the attachment, and position and angles unless it is locked. The model's follow-ups run as for a new model.
- Commit (0x1800178a1) writes the listed points and the state into the one in use (0x1800325b0), drivers of other points stay; Reset (0x180017913)
  applies it again. Copy (0x180031fb0) puts KV3 text (generic) with a member "ControlPointConfiguration" on the clipboard, every member written;
  Paste (0x180032260) applies such text to the session only, and beeps for text that is none.
- Remove needs two or more; the other buttons only a session that is not locked (0x1800615e0). Renaming to a name in use picks that one.
- Hammer tries "Config N" with one N for ever when it is taken; the port counts on.
- An attachment's name is kept only by the types point and point_follow (`pet-cp-attach-edit.ts`: 0x18002af90, 0x18002b4a0).

**Hit boxes and attachments on the model** [D 2026-12-25] (`pet-model-helpers.ts`, `PetModelHelpers.tsx`, `PetAttachmentNames.tsx`): the model's node keeps
three helpers (0x1803db870), switched by 0x180058690 and moved with its bones each tick (0x1803dd4b0). The "Set:" combo lists the sets of the first mesh
(0x180062150).
- Hit Boxes "Draw" (CToolSceneHitBoxes 0x1804063c0): the set's boxes of every mesh (0x1804066e0), a sphere or capsule as the box between its two
  corners. White at alpha 0x40: faces with `materials/tools/show_hitboxes.vmat` (over everything, alpha × 0.9 = 57; tools_solid.vfx takes the vertex
  colour as linear), then each face's edges with debug_wireframe.vmat (opaque, in the scene's depth, sRGB colour). Each face is shaded 0.65 + 0.35 ×
  dot(normal, (1, 2, 3) as a unit) (0x18042f550).
- "Draw Axes" (0x1803fa080): red, green and blue lines of length 2 in the attachment's matrix, scale included.
- "Draw Names" (0x1803f9990): a white scene text 10 pixels right of the attachment, in the debug font (14).

**Lock Preview System** [D 2026-12-25]. The application keeps the active session (+0x50) and the previewed one (+0x220). With the lock off the previewed
one follows (0x180026500 → 0x1800241d0); on (+0x218, slot 0x1800175f9), it stays while other files are activated, until it closes (0x180021360: the
preview is empty then). Turned off, the preview goes to the active session. The preview, its settings, the configuration row and the control points (with
their conversion) belong to the previewed session; functions, properties, variables and undo to the active one. While it is locked the whole
configuration row is disabled (0x1800615e0). The field shows the previewed file's resource name, "-" while it has none (0x180063a90), and keeps its text
when the last session closes. A change of the previewed session carries the locked points over and, when the selected one is locked, the
selection and its edit mode (`pet-cp-manager.ts` previewCps).

**Open Clip** [D 2026-12-25] (0x1803edd10): a file dialog for `*.vnmclip` in the content folders; Cancel does nothing. The clip's path becomes the
sequence name with "is a clip" set, and the combo shows it. Another model, configuration or session fills the combo again and
leaves it on its first item (0x180061f10, 0x1803ef1f0), so a clip a configuration brings plays under that name. The combo can be typed in (CQSmartComboBox 0x180331ec0,
`smart-combo-commit.ts`), and the item it stood on before a clip only shows again: the clip plays on. Details: I_CLOSED_G32_PET_RECHECK.md.

- The model plays it through the NM skeleton it shares with the clip (0x18007c3b0, 0x1804ac9e0 over m_vecNmSkeletonRefs). With no such skeleton the model is
  not posed at all: it stands still. Each bone takes the clip bone of its name, else its bind pose; an additive clip adds to the bind pose (0x180491d70).
- The playback speed counts twice for a clip: the node's (0x1803bc890) and the controller's (+0x244, vf 0x140 from 0x180058690). At 0.5 it runs at a quarter.
- Time runs on without wrapping (0x18006f3f0); the cycle is its fraction with Loop, else held in 0..1 (0x18038eee0). Between two frames: straight for
  places and scales, the approximate slerp for turns (0x18039a890), bones of m_modelSpaceSamplingChain in the model's space (0x180399090).
- Root motion (0x18007bc70) carries the bones without a parent; so does a sequence's extracted motion here (movement mode 2).
  Its frame comes from the root motion's own m_nNumFrames (+0x188), which the server sends as `rootFrames`.
- Port: `pet-open-clip.ts`, `pet-clip-choice.ts`, `pet-clip-pose.ts`, `lib/vmdl/clip-frames.ts`; thumbsrv `/modelanim?path=&clip=` (`ModelClip.cs`);
  `/api/content?list=vnmclip`. [browser] The dialog is the choices window over the addon's and csgo's content files; the pose from before
  plays until the clip's frames are here, and goes on when the clip cannot be read.
- Checked: the decoder 0x180398e90 written again against ValveResourceFormat's ReadFrame, which the server uses, on 72 of the game's 2,841 clips
  (5,823 frames, 441,332 bones): places and scales equal, turns within 2.4e-7. Then the function itself in unicorn on 71 others (6,333 frames): turns within
  1.8e-7. The server decodes with `ModelClipPose.cs` since, a port of the function.

**Named points** [D 2026-12-25]. A control point's id is {int point, int kind, name}. A string in the file (particles 0x18038ad70, pet 0x1800f7950)
gives {−1, the name's hash without case, name}, an empty one or another type {−1, 0}; the writer 0x1800f7ab0 puts the string back. A point
with a name is no place: it is a named value of the engine (PARTICLE_SIM.md "Named values").

- Reports (particles 0x1800a9b90, 0x18038cb70): each enabled function's inputs that read a named value report it with the input's type, whatever the class
  reports itself and whether or not m_bEnableNamedValues is set; m_NamedValueLocals are not asked. A name twice in one function: the first input's type
  (0x180381400). Over functions and children: the last one's (0x18038bc80), with the first spelling.
- The dock lists them after the numbered points, by name without case (0x180038030), with CQNamedValueEditor (0x18003d970, refresh 0x18003e1e0): a slider
  from 0 to 2000 for a float, three lines for a vector and a transform's place (scale 1, no rotation), nothing for a model or an entity.
  No lock button and no attachment.
- Every time the usage table is made (0x180033a20) each listed point takes its type from the table and the type's default as its value, edited or not.
  The frame (0x1800240c0) makes it for every open session whose table has another serial (0x1800f86f0), and every reload of any .vpcf raises the serial
  (particles 0x1800bbee0, 0x1800aad90): an edit in one file resets the named values of all open ones (`pet-cp-manager.ts` followTable).
- The preview's collection gets every value when it starts (0x18002a3f0; also of names no longer listed), an edited one at once (0x180059790), through
  SetNamedValue. That writes one store, once: after an edit the running effect reads the new and the previous value in turn, frame by frame, until it starts
  again.
- The gizmo (0x1800581a0, 0x18005ac70, 0x18005a630) only moves: a vector or a transform. For any other type it stands at the origin and writes nothing.
- Configurations: Commit (0x1800325b0) writes a driver with the name as m_iControlPoint and the entry's attachment, place and angles, which an apply
  (0x180032bc0) puts back into the entry. The value is in neither. A new configuration (0x18002f130) has the constructor's driver.
- Bindings: with named values enabled and a domain (0x18011eac0) a combo offers "None" and the domain's MParticleNamedValueDeclaration entries
  (0x1800869d0). The tool makes the entries itself when it starts (0x180117a20): one domain for each "particle_domain_internal_name" of a Pulse hook in
  the modules' "pulse_bindings" (0x180135b70). No module or exe that writes such bindings (pulse_system, client, server) holds that key, so CS2 declares none.
- None of the game's .vpcf names a point by a string. Port: `cp-key.ts`, `pet-named-points.ts`, `NamedValueEditor.tsx`, `cp-usage-system.ts` functionNamed.

**An edit** (session +0x2b9) compiles the definition in memory and reloads the resource (0x1800240c0 → 0x1800347a0; assetsystem 0x1800d0170 … 0x18009b040, at its next
update, children included, not after a failed compile): the preview makes a new effect
(0x1800236d0). So a stopped effect runs again; its auto restart stays off.

**A session without an asset** (never saved, +0x230 null) previews nothing (0x180058430).

Messages: three lines of the tool scene's HUD, added when the preview is made, shown or hidden each frame (0x180059880, `pet-hud.ts`):

- the GPU's icon (pet/gpu_particles_on) for an effect whose definition runs on the GPU, gpu_particles_on_unsupported when the load filter dropped a
  function because the GPU cannot run it (def +0x3bc);
- "System will not end on stop!" when nothing of the tree ends it: no system without both initial particles and emitters, no operator
  that kills (particles vf 0x390 0x18003fd00, `particle-sim/ends-on-stop.ts` lists the classes);
- "Must Save to Build Asset Resource to Preview!" in the middle, for a session without an asset.

Text of the scene: "(Cannot preview - no valid asset / resource name.)" in red at (30, 30), for a session without an asset (0x18005bf50), and the
system information "Current System: Active/Max/Allocated: …".

Gizmo commands: GizmoTranslate (T), GizmoRotate (R), HideGizmo (Esc).

The preview is the main window's central widget, so it has no dock title.

### 4.3b Debug visualizer and profiler [D]

One of each for the editor, not one per file. The windows are made once and hidden (0x1800831e0), so their place, size, columns, "Include Child Times" and the closed rows stay.
The attribute names and the bold profiler row are the active file's (0x18007ee40, 0x18007d310), also with the preview locked. "Visualize Attribute" does not
change what is enabled until an attribute is picked, the window shows again or another file becomes active (0x180019e80, 0x18007eb00). View > Show Debug Visualizer / Show Profiler only turn them on (0x18001a710 cases 2, 4); closing a
window turns it off (0x18007ea90, 0x18007c980).

**Particle Visualizer** (window 0x18007de30, what is enabled 0x18007eb00; drawing 0x18001eb80 → 0x18001f0c0 per system). Port:
`pet-visualizer.ts` (settings), `pet-attribute-names.ts` (list 0x18007ee40, a definition's own names 0x18011e020), `pet-visualizer-draw.ts`,
`pet-visualizer-scene.ts`, `pet-visualizer-overlay.ts`, `components/PetVisualizer.tsx`, `components/PetVisualizerWindow.tsx`.

| checkbox | draws |
| --- | --- |
| Visualize Attribute (on) | by kind (0x18001edd0): integers as text; position a point; previous position a line white to black; vectors a line times "Vector Length" (5); colours a point of the colour; Radius three rings; Roll, Yaw, Pitch a dial of 15 pixels; other floats a point coloured by the map |
| Show Values | the value as text, angles in degrees modulo 360 (0x18001ee70) |
| Show Particle Indices, Show Speed | the index; the way since the last frame over its length |
| Show Control Points | root only: the listed points the effect uses, "CP#n" and axes of 16 units (0x18001e270) |
| Show System Bounds, Track Largest System Bounds | the box and its two corners; the largest of all systems since the box was checked (0x18001ea20) |
| Include Child Systems (on) | children too, in paler colours |
| Show Function Visualizations | Constrain Distance only (particles 0x1800e8740): the least distance filled, the most as wire. The centre offset is added unturned |

Float Min / Max: Hammer writes **both** fields into the bottom of the range (0x18001e948, 0x18001e965), so Max replaces Min and the top stays 25 (1 for
Alpha and Alpha Alternate). Kept. With equal ends Hammer reads outside its table; the port shows the first colour. The colour maps and the label
font (Arial 20 bold, drop shadow) come from `tools/re/pet_visualizer_data.py`.

**Particle Profiler** (window 0x18007bee0, refresh 0x18007d310 every 0.2 s, cells 0x18007cca0, history 0x18007d850, colours 0x180359740; collection
0x180059880 → 0x18001b510; header `pet-profiler-columns.ts`). Port: `particle-sim/sim-profile.ts` (a collection's record, vf 0x3d8 / 0x3e0 / 0x3e8), `pet-profiler.ts`,
`pet-profile-colors.ts`, `components/PetProfilerWindow.tsx`. A value is the simulation time plus "Simulated Trace Cost (US)" (15) for each trace. Kept
from Hammer: a system's own (Max) leaves the trace cost out, the Total row's (Max) with "Include Child Times" is never written and shows 0, and
Pnt 1 to 4 are always empty (particles.dll has no writer). [browser: the times are of this simulation, not of particles.dll, in steps of 100 microseconds, the page's clock.]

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
     (`common/lock_sm.png` on / `unlock_sm.png` off, unchecked; OnLockPreviewSystemToggled, §4.3);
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

The convars are pet_preview_gravity, pet_preview_wind and pet_preview_underwater. The effect reads them (0x1803eb4c0, 0x1803ebf60, 0x1803ebcd0),
not the session's gravity and wind. Return or leaving a gravity or wind field writes its convar, also with an unchanged value, and the session's
value when it differs (0x180017797, 0x180017866). A dock refresh fills the fields with their signals blocked (0x180063386, 0x180063431): another
session or a configuration changes what the fields show, and the effect falls as before until a field is confirmed. Water is the convar alone
(0x180064670): no session, configuration or preview update has it (`pet-store.ts` `world`, `WorldVector.tsx`).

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
| `vpcf-document.ts`, `vpcf-save.ts` | §3: `vpcf66` header; doubles from the schema types; `trimDefaults` (the stored form); Save's rule (§6) |
| `particle-edit.ts` | the PetSession commands: AddFunction, Delete, Toggle (m_bDisableOperator), drag reorder; a value set back to its default is removed |
| `pet-layout.ts`, `components/PetDocks.tsx` | §4.1: the docks, their default layout and sizes, the window lock |
| `function-types.ts`, `components/FunctionsPane.tsx`, `FunctionTypeHeader.tsx`, `FunctionButton.tsx`, `FunctionRow.tsx`, `ChildRow.tsx`, `PetCommandButton.tsx` | §4.2: header row, command buttons (styles verbatim), Base Properties, per-type headers in pet.dll's order, row buttons (fonts and colours), remove buttons, drag handle |
| `components/PreviewPane.tsx` | §4.3: the toolbar, with the tool scene's light rig list; the view runs the active system through `features/particle-sim` (`PARTICLE_SIM.md`) at the Controls dock's simulation rate, lit by the rig (`features/toolscene-lighting`), over the rig map's sky, in a linear HDR target that is bloomed and tone-mapped (`features/toolscene-sky`, `features/toolscene-post`); the overlay shows the simulation's Active/Max/Allocated; functions it does not run yet are listed under the view (`PET_LIGHTING.md`) |
| `components/PetGrid.tsx`, `components/PetGroundPlane.tsx` | the ground (None / Grid / Plane): the widget's CToolSceneGrid and CToolRenderableGroundPlane; Draw Control Point Axes draws CToolSceneAxis after post-processing (`PET_LIGHTING.md` §9) |
| `components/ControlsPane.tsx`, `PreviewSettings.tsx` | §4.4: the configuration row and its six icon buttons, Control Points, Preview, simulation rate / ground / gravity (0 0 -800) / wind. The model controls stay disabled until the preview loads a model |
| `components/UndoPane.tsx` | §4.4b |
| `components/PropertiesPane.tsx`, `PropertyFilterBar.tsx`, `property-view.ts` | §4.4d: "(Property Name Filter)", the settings menu (Show Hidden Attributes, Raw Edit Mode, Show Groups, Expand / Collapse All), rows over a help panel |
| `components/ObjectFields.tsx` | the property editor's rules: base fields first, MPropertyStartGroup (`+` = auto-expanded, PE:0x180011ee0; without it the domain's +0x73 default, false for PET (pet vf 0x100 0x180020ed0), so the group starts collapsed: state 0x1800409e0 is 1 / 0 with no remembered choice and the layout 0x180013dd0 opens states 1 and 3 only; [D] 2026-12-16; `a/b` paths, `name:label` and reuse by name 0x180013000, 2026-12-18; `start-group.ts` + test), MPropertyFriendlyName, MPropertySuppressField / MPropertySuppressExpr (`suppress-expr.ts`), MParticleAdvancedField |
| `hooks/use-pet-keys.ts` | §4.6: pet_key_bindings.txt |
| `tools/thumbsrv` `/particle` | game particles (vpcf_c) as KV3 text |

## 6. Status (2026-12-18)

Read and ported 2026-12-18 (branch `claude/pet-editor-27115a`), each with its addresses in the code:

| item | where |
| --- | --- |
| Add dialog: presets (0x18083e440), help context "particles" (Element.<class>), obsolete / GPU / version / dota filters, singletons, sort by +0x5c then name, word search over the help entry | `function-picker.ts`, `function-presets.ts`, `pet-help.ts`, `add-function-dialog.tsx` |
| New systems at behaviour version 12 (FUN_18011a290 → FUN_18011d330, ParticleSystemMgr vf 0x198) | `vpcf-document.ts` newSystem |
| Add Existing / New Child (0x18002e7a0, 0x18002eaa0, checks FUN_18002ef80 / FUN_18002e8a0, add FUN_180119140) and the session asset menu (CQParticleFunctionList slot 3, 0x180015e70) | `child-edit.ts`, `child-commands.ts` |
| Current assets dock selection (CQPetAssetPane 0x18001a3e0; ConVar pet_disable_test_mode gates the activate) | `components/AssetsPane.tsx` |
| Float input editor rows per m_nType / m_nMapType (FUN_180046e30, from read-from-data 0x180049320) | `float-input-rows.ts` |
| Save: FGD trim (FUN_1804e7df0), float inputs written whole (particles 0x180388690) or dropped by CParticleFloatInputDefaultTestFunc (0x1800f9a00) | `vpcf-save.ts` |
| Group paths: `a/b` nesting, `name:label`, `+` autoexpand, reuse by name (propertyeditor 0x180011ee0, 0x180013000) | `start-group.ts` |
| Reload From Disk (0x18042c9f0), Open All In Directory (0x1800244d0, 0x180024610), Recent Files (0x180414de0; CPetApp vf 0x178 0x180020f00 = 100 kept, 10 shown) + Clear | `pet-reload.ts`, `pet-recent.ts` |
| Ctrl+Tab session cycle widget (FUN_18041f4e0 → CQSessionCycleWidget, context FUN_1804125b0) | `pet-session-cycle.ts`, `components/PetSessionCycle.tsx` |
| Save: vec / transform / model input default tests (FUN_180104e40 → 0x180105910 jump table 0x180105ed0, FUN_1801028c0, FUN_180101380); a skip-trim input that differs is written whole | `vpcf-input-tests.ts`, `vpcf-save.ts` |
| Control points: the system's CP list (FUN_180033a20), the preview CP manager (FUN_180029ac0 set, FUN_18002b750 mode, lock table DAT_18083e420 via FUN_180033830 / FUN_180032f10), CQControlPointEditor (0x18003b620, refresh 0x18003c5b0, moc 0x180012630: OnToggleControlPointEditor, colour mode 0x18003d3e0), preview CPs (FUN_180059240 → FUN_18002a750), the gizmo (FUN_1800581a0, FUN_18005ac70) and ParticlePreview T / R / Esc (FUN_180055420) | `pet-cp-manager.ts`, `pet-cp-commands.ts`, `components/ControlPointEditor.tsx`, `components/PetCpGizmo.tsx`, `components/PetSimScene.tsx` |
| Custom editors: factory table 0x18083e280 (vtable, name, custom flag); TransformInput (0x180069d40, 0x18006adb0 / 0x18006b0a0, moc 0x180018270, types 0x18083dc50), ModelInput (0x180053900, 0x180054210 / 0x180054420, moc 0x180016340, types 0x18083dc10), ParticleVariableRef (0x18006b9d0, 0x18006c010, FUN_18006c390, 0x18006c650), SequencePicker (0x18003a3a0, 0x18003a830); named-value combo FUN_180088bc0 / FUN_180088eb0 with the type filter FUN_180086f20 | `components/TransformInputEditor.tsx`, `ModelInputEditor.tsx`, `VariableRefEditor.tsx`, `SequencePickerEditor.tsx`, `named-value-match.ts` |
| Preview camera: CBindableCamera with the shared Camera context (scene vtable 0x18069c628 = ModelDoc's constants), Reset Camera auto-framing (0x1803e4c40, 0x1803e5060, fit 0x1803fec50 mode 0, bounds CToolSceneParticleSystem vf 0x28 0x1803da670, scene vf 0 0x1803e0cb0 ends it), Move Camera To Origin (0x1803e3ff0, 0x1803e4040) | `pet-camera.ts`, `hooks/use-pet-camera-input.ts`, `components/PetCameraSync.tsx` |

Commands and docks against the decompile (✓ ported, ✗ not yet):

| command / dock | status |
| --- | --- |
| PetApp FileNew, FileOpen, FileSave, FileSaveAs, FileSaveAll, FileClose, FileCloseAll | ✓ (7) |
| PetApp FileOpenDir (Open All In Directory), FileReload (Reload From Disk), ClearRecentFiles | ✓ (3) |
| PetApp Next/PreviousSession, Activate{Next,Previous}EditorSession, ResetLayout | ✓ (3) |
| PetApp RestartPreview, RestartGlobal, StopSim, StopSimWithEndcap | ✓ (2 rows) |
| PetSession Undo, Redo, Cut, Copy, Paste, Delete, Toggle | ✓ (5 rows) |
| PetSession AddFunction, AddChild, AddNewChild | ✓ (3) |
| SessionCycleWidget (Ctrl+Tab popup: KeepActive) | ✓ |
| ParticlePreview GizmoRotate, GizmoTranslate, HideGizmo (control point gizmos) | ✓ |
| Functions dock (rows, headers, children, asset menu) | ✓ (2) |
| Functions dock: Variables add (0x18007f580 → FUN_1801196c0, PulseValueType_t from DAT_180817a50) | ✓ |
| Properties dock: filter, settings menu, groups, float input rows | ✓ |
| Properties dock: TransformInput(), ModelInput(), ParticleVariableRef(), SequencePicker( n ) editors | ✓ |
| Properties dock: vec input editor (CQParticleVecInputEditor 0x18006ca30) | ✓ |
| Properties dock: float input type / map buttons and menus (metacall 0x180013700 cases 1-4) | ✓ |
| Properties dock: float input bias row (CQBiasEditor FUN_180049ff0, CQBiasCurveView) | ✓ |
| Properties dock: float input curve row (CQParticleCurveEditor / CQCurveEditorWidget) and the Curve range remap | ✓ |
| Properties dock: float input noise image preview (FUN_180040460 → FUN_1800b0ce0) | ✓ |
| Controls dock: Convert Control Point #n to Variable (right-click menu, FUN_18003fcb0) | ✓ |
| Preview: view, toolbar, overlay | ✓ |
| Preview camera: the shared tools Camera context, Reset Camera (auto-framing), Move Camera To Origin | ✓ |
| Controls dock, Undo dock, Current assets dock | ✓ (3) |
| Save format: float inputs | ✓ |
| Save format: vec / transform / model input test functions (FUN_180104e40, FUN_1801028c0, FUN_180101380) | ✓ |

42 of 42 rows: **100%**. VersionControl* has no browser counterpart and is not counted.

Perf (2026-12-18, headless Edge through edge-slot, dev build, a 72-function system simulating, 25 runs, the action plus
React's flush; in brackets until the next frame): select function p95 19 ms (23), property edit 27 (39), add function
33 (37), undo 29 (36), delete 37 (38), toggle 32 (35), CP drag tick 12 (22), CP select 9 (21), gizmo T / R 16 (26).
Before this pass: select 51, edit 45, add 51, undo 59, delete 48, toggle 45. The fixes: panes select the session fields
they draw (a selection change re-renders none of the preview, menu or Controls panes), memoized function rows with one
actions object, schema defaults built once per class and frozen (callers get their own top level), CP usage reports
kept per function object. In node on a 300-function system: picker build 0.6 ms, keystroke 0.4 ms, add 0.35 ms,
delete 0.04 ms, edit 0.15 ms, save 13.5 ms (p95 of 20). A large game vpcf needs the shared backend (stopped).

Perf (2026-12-19, same harness, 25 runs). Production build (`vite build` + `vite preview`): select function p95 8.8 ms
(18.4 to the next frame), property edit 7.9 (19.0), add function 13.2 (18.8), undo 11.9 (18.5), delete 13.8 (19.5),
toggle 8.8 (18.1), CP drag tick 1.0 (16.5), CP select 3.8 (17.3), gizmo T / R 11.6 (23.1). Dev build, after the
fixes below: select 18.6 (22.1), edit 19.2 (23.3), add 24.2 (31.9), undo 23.7 (32.6), delete 32.9 (35.3), toggle 28.9
(38.6), CP drag tick 8.8 (21.5), CP select 10.9 (22.1), gizmo 14.9 (22.4); before them delete was 47–53 and add 41.
Dev ops come out two-level with a ~1.1 s period. That is React 19's dev owner stacks: `jsxDEV` captures an
`Error("react-stack-top-frame")` for each element until 10,000 a second, and the counter resets after 1,000 ms
(`recentlyCreatedOwnerStacks`), so the first ops in each second pay a stack capture per element. A trace puts the slow
runs' extra time in `jsxDEV` self time with the same fibers committed, and a forced GC before each run leaves the
pattern. React's dev `performance.measure` / `console.timeStamp` per component add more with an inspector attached. So
the dev cost scales with the JSX elements an op creates, and the fixes cut those: the Functions dock keyed its rows by
index with the index a memoized prop, so an add or a delete re-rendered every later row (~55 rows); rows are now keyed
per function object (an edited function's new object takes over its key) and read their index from a slot updated in
place (`function-row-keys.ts`). The menu bar subscribed to undo / redo / selection, so every edit re-rendered all four
menus (~290 fibers); each menu's items now subscribe in their own component, mounted only while the menu is open. Fixes in this pass: the preview keeps the last loaded system tree until the edited one has loaded, so an edit
builds the simulation group and its renderers once instead of twice (`PetSimScene`); the Active/Max/Allocated counts go
through a channel to their own overlay (`preview-stats.ts`, `SystemInfoOverlay`), so the per-frame count changes no
longer re-render the preview pane and its Canvas children.

Closed 2026-12-19 (branch claude/pet-closeout-b642ef):
- m_LiteralColor: always written. pet.dll's writer ctors (FUN_1803a2af0 / FUN_1803a2bf0 / FUN_1803a2ce0) clear the save
  context (+0x140) and nothing in pet.dll sets it, so vf 0xb0's skip (FUN_1804259f0) never runs (`vpcf-save.ts`).
- The variable list's order: unsorted until the Add Variable dialog sorts it (MSVC std::sort FUN_180089a30, comparator
  0x180089c70; `sortVariables`). The related-file walk keys files by asset pointer, so Hammer's order follows heap
  addresses (labelled [browser:]).
- The input editors' highlighted help: case 7 passes the item's tooltip (itemData role 3, "" for the named-value combo's
  items, FUN_180088bc0) to host vf 0xe0 (propertyeditor 0x1800391c0: CQPropertyEditor +0x110, FUN_180035cc0), which
  overrides the help area while non-empty (`PropertiesPane`, `NamedValueCombo`, `ComboEdit` onHighlight).
- The model input's named-value combo: FUN_180086f20's switch is ported as is (cases 2, 5 / 9, 0xd / 0x1e, −1; no case
  for a resource variable), so it lists none: settled.
- Paste Curve's enable test: LooksLikeKV3TextData (tier0 0x1800d37c0) ported in `lib/kv3/kv3-text-sniff.ts`.
- Draw Control Point Axes: FUN_180059880 → FUN_18005c0a0, one CToolSceneAxis per listed point the simulation uses and of
  usage 0 / 2 / 4 / 9, length 12 (SetLength 0x1803df8e0), at the simulation's point and frame (`cp-axes.ts`,
  `PetCpAxes.tsx`; PET_LIGHTING.md §9).
- The camera drag's cursor-depth trace (`pet-camera-trace.ts`): the scene's triangle tree (0x1803f6dc0; every rendered frame marks it changed,
  0x1803f5290) holds the boxes of the shown axis nodes, control points' and attachments' (vf 0x50 0x1803df5a0), and the drawn hit boxes
  (0x180407010); then the preview model's triangles (0x1803de6c0, mask 0x10000).
- The fly keys W / A / S / D (Think / PollMove, ModelDoc 0x180b975c0 / 0x180b97860 copies) and Z
  (MouseControlCamera3D_Toggle 0x180b963f0) (`pet-camera-think.ts`, `use-pet-camera-input.ts`).
- The CP gizmo's snapping: none. The preview ctor builds the gizmo helper FUN_1803e8370 with a null snapper (args 4–5
  = 0 → each gizmo's +0x18), so vf 0x178 (0x1804eada0) is false.
- The convert dialog: one kept modeless instance (FUN_18003fcb0: app +0x228, raise, refill by FUN_18008f500); the scan
  takes numbered points only (+4 word 0, FUN_18008ec20); an applied fixup pushes no undo record (FUN_18008d790 copies
  the converted KV3 into the node, FUN_18039f160).

Two items that stood here as open, both answered and ported (looked through again 2026-12-25):
- The SequencePicker popup: ShowPickerPopup (metacall 0x180012070 case 1) finds the renderer's sheet (FUN_18002dee0,
  document list 6) and opens CQSequencePickerPopup (FUN_18042d6e0, a CQSequencePickerToolScene inside; FUN_18042dbc0
  fills it) under the widget; SequencePicked(QString) sets the text and commits (slot 0). The cells are ported
  (fifth pass, below); the picker camera is orthographic, one unit per pixel, near 5, far 20000 ([D 2026-12-23] 0x18042d8bc, 0x1803febb0; `SequencePickerScene.tsx`). The text conversion: the editor's
  text goes out as a CUtlString (vf 0x1a0 0x18003a910) through propertyeditor FUN_1800cdf00 to the domain's vf 0x48
  (CPetKV3PropertyDomain 0x180434470), which hands it to the attribute's value interface (0x180434370 the CKV3FGDToolAttr, its vf 0x48
  0x18043df10, vf 0 0x18043da70) and that to the integer reader 0x1803a2150 (`fgd-int-text.ts`): a sequence with a name of its own sends
  the name and stores 0. Port: `SequencePickerPopup.tsx`, `SequencePickerEditor.tsx`, `sequence-picker.ts`.
- `ParticleAssetPreview`'s grid and the thumbnail renderer's framing / capture time: read in assetpreview.dll, PARTICLE_SIM.md §11.8 (the grid
  0x180021430 / 0x1806d8800 / 0x1806d8770; the moment 0x180025500, the bounds 0x1806c6bf0, the frame 0x1806da5a0).

Closed 2026-12-19 (second pass):
- Vector elements register their inputs (`cp-usage-inputs.ts`): texture groups (FUN_1802c4fe0, +0x2ec0, 8 inputs
  each), cable material variables (0x1800c3300, +0x1568 / +0x1588), CP assignments (0x180304890, +0x240).
- The used-CP mask (`cp-used-mask.ts`): cull CP when m_flCullRadius > 0, snapshot CP with a snapshot, the sort
  override, each kept function's numbered reports with flags & 0xc = 0 (FUN_1800abe10 / FUN_1800ae210); children OR'd
  (FUN_180038bc0); `usesCp` 0x180036330. The axes take only points in it.
- The axis boxes are one-sided entry faces: FUN_1805de3c0 passes flags word 0 (0x1805de3cb), the converter
  FUN_1805debd0 copies it to the triangle's +0x2e (0x1805dec92), and the triangle test (0x1805d860c) needs n·d > 0;
  a ray from inside a box misses it.
- The modified flag: CPetSession +0x60 (vf 0x58 0x18042cf50, setter vf 0x60 0x1800341e0 → 0x18042d020), set by
  LAB_18002e4c0 on PetEvent_DocumentModified (fired by document ops, FUN_1801185b0), cleared by save FUN_18002e200 and
  load FUN_18002e240. The convert's copy fires no PetEvent_DocumentModified, so in Hammer a convert leaves the document
  unmodified (`pet-store.ts` `modified`, `writeDirect`).
- The tool scene settings popup (`PetSceneGear.tsx`, `PetSceneSettingsPopup.tsx`, `pet-scene-settings.ts`): the gear
  (0x1803e22d0, kept at width − w − 1, 1 by 0x1803e6370; toggle 0x1803e4dc0 with its 201 ms re-open guard), the
  popup FUN_180400530 / layout FUN_180401f30 (pages 175 wide, a vertical line, a selector column of 165 px buttons with
  arrow_left.png on the current one), Render Options (Render Wireframe "wireframe", Draw Shadows "shadows", Show FPS
  +0xeac, Show Grid +0x2969, Show Skybox +0x296a → "rendersky", Smooth Camera +0xead, SpaceWalk Camera +0xeaf, Pick
  Global Background), Lighting Preview (the rig: PET has no other rig control; pLightRigButton is the slot's parameter
  name), ToolsVis Modes (toolscenevismodes.txt, +0x2940) and Tone Mapping (CToolScene +0x10c8 / +0x10cc; Auto clamped
  to 1). A Controls dock change resets Show Grid to ground type 1 (FUN_180058690). The FPS text ("%.2f FPS
  (%.2fms%s)", 10-frame mean, (4, h − 8), 0xffe6e6e6) and "ToolsVisMode: %s" ((4, 8), 0xff50e6e6) (`PetViewText.tsx`);
  their font is the outlined debug font (fifth pass, below). Wireframe, shadows and the ToolsVis mode: fifth pass.
- "Groundplane is Water" draws nothing: its slot (FUN_180016eb0 case 0x14) sets pet_preview_underwater, which only
  CParticleSystemQuery_ToolScene reads (water query vf 0x260 0x1803ebcd0: water plane z = 0 within ±16384, points
  below it underwater; trace 0x1803eca70: without a collision world the z = 0 plane stops a trace unless water is on
  and the mask lacks 0x18000). Both are the simulation's (features/particle-sim).

Closed 2026-12-19 (fifth pass, branch claude/pet-closeout-b642ef):
- IsFinished (particles.dll FUN_18004c3a0 / FUN_18004c2e0, emitters' MayCreateMore 0x180106ae0 / 0x180103730):
  `particle-sim/system-finished.ts`; the dock loops and the thumbnail capture stops on it. `group.bounds()` is the root
  collection's +0x210 / +0x21c (valid +0x8c2 & 8).
- PET's TraceLine (CParticleSystemQuery_ToolScene vf 0x20 0x1803eca70: plane z = 0 via FUN_180579120, water gate mask
  0x18000), `pet-trace.ts`; TraceLine takes the caller's contents mask (0x1800fc108). The world branch is never taken
  [D]: one query (0x1803efe1b, widget +0x1e0), its ctor clears +0x20, no vtable slot or +0x1e0 load writes it.
- Wireframe: FUN_1803f2010 → FUN_1803f1660 adds four green ToolsWireframe layers (`wire-overlay/pet-wire-layers.ts`;
  colour (0, 1, 0, 1) from the CToolScene ctor 0x1803efddb). Shadows: FUN_1803f2dc0 sets drawshadows (0x958fd22c) to 0
  for "shadows" 0.0. ToolsVis: the tick FUN_1803e3490 hands the entry's attributes to the view (FUN_1803e2a60). What
  the particles draw in the layers and in the ToolsVis modes: closed 2026-12-23 (E40), `particle-render/spritecard-looks.ts`,
  `pet-view-mode.ts`, `use-particle-looks.ts`; TOOLS_VIS.md "Tool scenes".
- SequencePicker cells (FUN_1805e4df0): `sequence-picker-cells.ts`, `SequencePickerScene.tsx`; effects by the record's
  NoAlpha / NoColor bytes (handles named at 0x18001170d), sequence number (9) and radius (3) through the collection's
  starting-value table (vf 0x310 = particles 0x1800363d0, `particle-sim/constant-table.ts`), the sheet as the texture
  override (vf 0x318). thumbsrv's sheet JSON gains noColor / noAlpha.
- Ground plane: generic.vfx's forward program in PET's view (`PetCs2Part.tsx`, `Cs2View.linear`); preview model: the
  picker → SetModel FUN_180030000's head → its LOD 0 draws with the chosen skin and body parts (`PetPreviewModel.tsx`) in the pose of its sequence
  (`pet-preview-pose.ts`); what is left of its settings is in §4.3 (`pet-preview-parts.ts`). Both [W: thumbsrv].
- The view texts' font: descriptor font 0 → MaterialUtils_001 (not the font manager) vf 0x58(1) = 0x180064150, the
  outlined debug font: debug_font_name "Courier New", debug_font_size 14, weight 400, flags 0x200 (0x180063d20).
- Dock camera: allocation-free per tick (`asset-frame.ts`; PERFORMANCE.md "Particle Editor preview").

Curve row (2026-12-19, `curve-key-ops.ts`, `curve-editor-view.ts`, `curve-editor-state.ts`, `curve-editor-drag.ts`,
`curve-editor-menu.tsx`, `curve-editor-paint.ts`, `components/CurveEditor.tsx`): CQCurveEditorWidget with PET's settings
(ctor FUN_18033a030 + 0x180040670: key radius 4, handle radius 12, line 2, margins 5, zoom 1.01, 140 px; pan / zoom both
axes, domain rect, drawn curve held to the domain, editable, tangent menu, no Set All). Commands from
curveeditor_key_bindings.txt (FrameCurve F, DeleteSelection Del / Backspace, SelectPoint + MovePoint LMouse, ShowMenu +
PanView RMouse, EditPoint double-click, ZoomIn / ZoomOut wheel; Shift insert, Alt axis lock, Ctrl toggle). Map type
Curve shows the curve's domain in the input / output range rows and an edit remaps the curve (FUN_180049b00 →
FUN_180049df0 → FUN_1800afd10), as the editor does instead of writing m_flInput0 …. Paste Curve's enable test is
LooksLikeKV3TextData (tier0 0x1800d37c0, `lib/kv3/kv3-text-sniff.ts`); a clipboard read the browser refuses (or holds
past 200 ms) leaves Paste disabled [browser:]. Undo label: the row's "Change <field>", as the other input rows.

Noise preview (✓, `pet-noise.ts`, `pet-noise-kernels.ts`, `pet-noise-tables.ts`, `components/NoisePreview.tsx`; the
kernels read from their disassembly, Ghidra does not follow the SSE):
- Fields: the editor's input copy is at +0x428; its slot setters give +0xac output min, +0xb0 output max, +0xb4 scale
  (min 0.001), +0xb8 change rate (vec3), +0xc4 offset (max 360), +0xc8 octaves (min 1), +0xcc turbulence, +0xd0 type,
  +0xd4 modifier, +0xd8 turbulence scale, +0xdc turbulence mix, +0xe0 preview scale, +0xe4 live preview. Params
  FUN_1800fa0e0 copies them (defaults max 1, scale 0.1, octaves 1, turbulence scale 1.25, mix 0.5; an empty wave list).
- Widgets (ctor FUN_180040670): row 14 the Static / Live Preview combo (+0x290), "Preview Scale:" and its edit (+0x298,
  range 0.1–4, 2 decimals, 160 px); row 15 the image label (+0x2a8, 48 px high, first a 288 × 48 (128, 128, 128) pixmap);
  a 33 ms timer (+0x2b0). FUN_180049930 (after every noise edit, slot 0x1e) sets t = 0, redraws at the editor's width and
  runs the timer only while the change rate is non-zero; the tick (slot 0x1d) adds interval / 1000 to t while Live.
- Image FUN_1800b0ce0 / FUN_180040460: o = rate · t · 0.1 + offset, step = scale · 0.1 · preview scale, pixel (c, r) at
  ((c + 1) step + o.x, 2 step + o.y, (r + 1) step + o.z); lo / hi = the output range sorted (equal → hi = lo + 1);
  grey = trunc(clamp((v − lo) / (hi − lo), 0, 1) · 255).
- Setup FUN_1800b09f0: octaves clamped to 1–4 (1 for type 4); divisor 0x180617bf8 [1, 1.5, 1.75, 1.875]; Worley jitter
  clamp(remainderf(offset + 1.7234, 0.648326), 0, 1) · 0.2 + 0.75 (tier0 V_remainderf → the CRT remainderf).
- Sum FUN_1800b0640: octave i samples the kernel at p · 2^i, summed unweighted, / divisor; + Σ sin(2π(b·x + a)) · w over
  the wave list; turbulence FUN_1800b0110; modifier: none v/2 + ½, lines sin²(3π v), clumps −½ + Σ |v| / k (k = 0.75, 1.5,
  3, 6), rings clamp(|sin π v|, −¼, 1) remapped from [−¼, 1], other 1; clamp [0, 1] → output range.
- Turbulence FUN_1800b0110 (scale s, mix m, out = r · m + (1 − m) · v): highlight 1 − 2|k(p s + (2.804, 1.98, 2.43))|;
  feedback k(p s + v (1.804, 2.98, 1.43)); loopy k(p s + w (1.244, −1.15, 2.37)), w = (4 − 4 fr) fr of |v|'s fraction,
  negative when trunc|v| is odd xor v < 0; contrast clamp(2 k(p s + (2 − v)(2.93, 2.734, 2.13)), −1, 1); alternate
  1 − (1 − v k'(p s + v (3.393, 3.734, 3.313))) with Worley (jitter 0.97, seed bits of 22.0), Perlin when the type is
  Worley. The other modes' Worley takes jitter 0.9 and the bits of 132.0 (324.0 for feedback); FUN_1800b0570 is the
  shared kernel switch.
- Kernels (type 4 gives 0, an unknown type the type-0 kernel): 0 FUN_18056b690 value noise (murmur3-style hash of (iz << 20) + (iy << 10) + ix with
  · 5 + 0xe6546b64, (h ^ h >> 16) & 0xffff / 65535, trilinear on the raw fractions, (v − ½) · 2); 1 FUN_18056acb0
  gradient noise (the hash & 15 → Perlin's gradients, quintic fade: the same kernel as hammer.dll's brush noise
  FUN_180c07c00, the test checks them against each other); 2 FUN_18056bc60 Worley (27 cells, the seed xored into the
  hash, feature point bytes · 1/255 · jitter, nearest squared distance clamped to [0, 1] · 2 − 1); 3 FUN_18056bf20 curl
  over the table noise FUN_18056c010 (cell / fraction from the bits of x + 32768, permutations 0x1806e2cb0 /
  0x1806e30b0 / 0x1806e34b0, gradients 0x1806e20b0, trilinear) at p, p + (43.256, −67.89, 1338.2) and that +
  (−129.856, −967.23, 2338.98); the sum reads its x (D.y − C.z), so the port evaluates those two components only.
- FUN_1800ab990 is a 4-wide sine estimate (quadrant fold at π/2, odd polynomial −0.16666 / 0.008314062 / −0.0001842).
- Cost: one redraw at 300 × 48 p95 8–23 ms (node, 25 runs; worst Worley with 4 octaves and turbulence).
- The runtime noise input ✓ (`particle-sim/float-noise.ts`, wired into `float-input.ts`): particles.dll evaluates
  PF_TYPE_PARTICLE_NOISE (0x12) per map type through 0x18005ad30 → DIRECT 0x18006f4b0 → 0x18008f860, MULT 0x18006fff0 →
  0x1800901a0, REMAP 0x180070bf0 → 0x180090b90; the three differ only in the map applied after the noise. Each reads
  the input's fields with 0x180384580 (the offsets of pet.dll's FUN_1800fa0e0, no waves), sets up with 0x180370d20,
  offsets with 0x180370cd0 (o = collection time +0x50 · rate · 0.1 + offset), and samples at (p + 1) · scale · 0.1 + o,
  where p is the input's m_nNoiseInputVectorAttribute (+0xa8) of each particle (a scalar attribute's stride byte / 12
  is 0, so every block reads the first block's lanes) or, per collection, its control point's position ((0, 0, 0) for
  a control point < 0). The rest is pet.dll's sample, 4-wide. A function compare across the two DLLs (instructions,
  constants by value, tables by content, callees recursively; the CRT memcpy and the V_remainderf import aside) finds
  the kernels 0x1803666a0 / 0x180362a20 / 0x180367ef0 / 0x180368670 (+ table noise 0x180368760), sine 0x180361860,
  turbulence 0x180081840 and setup 0x180370d20 identical to pet.dll's, so the PET code is reused. Check: 0x18008f860
  run under unicorn on 128 parameter sets (every type × turbulence × modifier, random octaves, out-of-range enums,
  position and scalar attributes, control point or none): 672 outputs, all bit-identical to the port
  (`float-noise.test.ts`). Cost: 1,000 particles, 4 octaves with turbulence, ~1.1 ms per evaluation (node).

Still to read: the simulation itself (particles.dll's operators) for the
preview and for maps.
