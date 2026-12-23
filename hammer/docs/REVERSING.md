# Reversing Hammer (CS2)

Goal: a browser Hammer with 1:1 behavioural parity with Valve's. Every rule we port is
settled by a decompile, a trace, or a capture, never by guessing from output.

## Build under study

The current build of every tracked DLL is recorded in `tools/re/builds.json`; after a CS2 update run
`python tools/re/update_build.py run --apply` (see `docs/UPDATING.md`).


| file | build | SHA-256 |
|---|---|---|
| `game/bin/win64/tools/hammer.dll` | 20261124 (39,615,128 bytes) | `32c72c7a62b6719e646e6ec7aa29d630c58ec2db1b03f49179cad33c2acdbe40` |

Supporting DLLs archived alongside (see `tools/re/builds.json` for each one's build): toolframework2, toolscenenodes, meshsystem,
propertyeditor, assetbrowser, assetsystem, smartprops, worldrenderer, scenesystem.
All load at `0x180000000`; an address means nothing without its build.

## Layout

- `tools/re/binaries/` (gitignored) — copies of Valve builds, `<dll>_<yyyymmdd>.dll`;
  `staging/` holds the copy Ghidra imported under its original name.
- `tools/re/out/` (gitignored) — tool output, logs, inventories.
- `tools/re/names/` — name lists.
  - `hammer_<build>.json` — harvested from the PE (`harvest_names.py`).
  - `manual_<area>.json` — names established by reading, `{"functions":[{"addr","name","kind","note"}]}`,
    `kind` `f` function / `l` data label. **This is where addresses are kept.**
  - `make_names.py` merges everything → `hammer_<build>.merged.json` and `.apply.tsv`.
- `tools/ghidra_scripts/ApplyNamesNs.java` — applies the TSV with C++ namespaces.
- `docs/data/` — machine-readable extracts (commands, bindings, element types, classes).
- `docs/re/` — one document per subsystem.

## Ghidra

Project `hammer` in `D:\tools\ghidra_projects` (separate from source2-compiler's `cs2`).
`tools/re/reva_serve.py` serves it over ReVa on **port 8081** (cs2's server owns 8080) and locks it.

    D:/tools/reva-venv/Scripts/python -u tools/re/reva_serve.py > tools/re/out/reva_serve.log 2>&1
    python tools/re/reva_call.py get-decompilation '{"programPath":"/hammer.dll","functionNameOrAddress":"0x180124b50","limit":200}'

Programs in the project: `/hammer.dll` (20261112), `/particles_20261124.dll`, `/pet_20261124.dll`,
`/rendersystemdx11_20261124.dll` (imported 2026-11-30 with ReVa's import-file + analyze-program; the binaries are
copies in `tools/re/binaries/`). `docs/re/PARTICLE_RENDER.md` was read from the last three.
`/scenesystem_20261124.dll` and `/toolscenenodes_20261124.dll` were imported the same way for
`docs/re/PET_LIGHTING.md` (with pet.dll; assetpreview.dll read with capstone from the install).
`/materialsystem2_20261124.dll` (the install's materialsystem2.dll, unchanged in that build) was imported the same
way for PET_LIGHTING's tone mapping (§6).
client.dll (install, 20261124) was read as raw machine code for PET_LIGHTING §8 (the Csgo per-view buffer) and §10
(bloom); its copy is tools/re/binaries/client_20261124.dll. The bloom programs came from thumbsrv `--shader-src`
dumps (thumbsrv `/shader` returns wrong programs for some shaders with dynamic combo rules).
The PET_LIGHTING port is committed in cs2-hammer-browser as bf81ac7 (web/src/features/toolscene-lighting,
toolscene-post, toolscene-sky).
PARTICLE_RENDER §8 (trails: draw 0x1802d60a0, writer 0x18032b180, builder 0x18034b340) and §10 (ropes: draw
0x1802d9a50, writers 0x180333300 / 0x18032e030) were read from `/particles_20261124.dll` in Ghidra (2026-12-01).
§9 (C_OP_RenderStandardLight) and PARTICLE_SIM §11 (about 45 more function classes, child systems, preview control
points, sequential paths) are ported from ZE Browser's reverse of an older particles.dll and marked [O] where not
re-read against 20261124: Ghidra has no functions at the standard light's vtable slots in this build.

Re-applying names (stop the ReVa server first; headless needs the lock):

    python tools/re/names/make_names.py
    analyzeHeadless D:\tools\ghidra_projects hammer -process hammer.dll -noanalysis ^
        -scriptPath tools\ghidra_scripts -postScript ApplyNamesNs.java tools\re\names\hammer_20261124.apply.tsv

## PE-only tools (no Ghidra needed)

| script | does |
|---|---|
| `inventory.py <dll> --out <json>` | exports, imports, RTTI classes (bases, vtables, slot counts), every code-referenced string with its functions |
| `inv_summary.py <inv.json>` | static libraries / source files and RTTI class families |
| `rtti_families.py <inv.json> <dir>` | element types, tools, manipulators, map nodes, Qt widgets, ToolAttr owners |
| `harvest_names.py <dll> --out` | names from asserts, strings, RTTI slots (from source2-compiler) |
| `bindings.py <dll> --out` | every bind-target descriptor, its commands and handler functions |
| `hdis.py <dll> <addr>` | disassemble the containing function, imports/strings/names annotated |
| `strwho.py <dll> <string>...` | code and data users of an exact string |
| `vt.py`, `vtname.py`, `rtti_vtable.py`, `callers.py`, `findptr.py`, `xrefs.py` | from source2-compiler |
| `pe_image.py` | function chunks (.pdata + leaves), references, build-independent fingerprints; used by the tools below |
| `fnmap.py <old.dll> <new.dll>` | maps every function and data address of one build onto the next (see `docs/UPDATING.md`) |
| `update_build.py status\|run [--apply]` | carries names, docs and extracts over to a new CS2 build, with an RTTI check (`docs/UPDATING.md`) |
| `verify_names.py [--report docs/VERIFY.md]` | checks every hand-kept address (function starts, data labels, vtables, note evidence, duplicates) and every doc citation |
| `names/reconcile.py` | gives each address one name across the manual files (`manual_00_resolved.json` decides) |
| `ui_buttons.py` | hammer.dll's static toolbar/palette button tables and the view/render-mode menu → `docs/data/ui_buttons.json` |
| `keybindings.py` | the three key-binding files Hammer loads, macros applied → `docs/data/keybindings.json` |
| `schema_dump.py <dll> --out` | a module's schema from its CSchemaRegistration tables: classes, fields, enums, metadata; types and defaults by emulating the module's own code (`schema_types.py`, `schema_defaults.py`, unicorn) |
| `particle_schema.py` | particles.dll's schema + function names + pet.dll's commands and keys → `docs/data/particle_schema.json` (`docs/re/PARTICLES.md`) |
| `modeldoc_attrs.py` | runs modeldoc_editor.dll's node attribute builders (vtable slot 7) and type-descriptor getters (slot 31 + every caller of the descriptor ctor 0x1807511e0) under unicorn → `out/modeldoc_attrs.json` (`docs/re/MODELDOC.md` §3) |
| `modeldoc_nodes.py` | compacts that into `docs/data/modeldoc_nodes.json`: 425 classes and abstract bases, 1,307 attributes, inherited allowed parents (FUN_180751c40), CS2's feature-mask registry filter, modeldoc_editor_key_bindings.txt |
| `modeldoc_defaults.py` | every attribute default as modeldoc_editor.dll captures it (registry FUN_1805e1930, capture vf35 per attribute) under unicorn (`docs/re/MODELDOC.md` §8) |
| `modeldoc_enums.py` | the choice list of every edit-kind-3 attribute (value slot 9 → GetChoices, array slot 10 → element GetChoices), run in the emulator → `out/modeldoc_enums.json` (`docs/re/MODELDOC.md` §7) |
| `modeldoc_extras.py` | the keys each node class's own save (vf 52) writes for a fresh node, by running the dll's save code |
| `modeldoc_namespaces.py` | each node class's name namespace (vf 0x108 → descriptor +0x48) for the name rule FUN_1805e1060 |
| `modeldoc_structs.py` | struct attribute tables (CDefaultToolAttrTableForStruct<T> slot 0), their members' choices and new array elements → `out/modeldoc_structs.json` |

## Established mechanisms

- **Bind targets / commands.** Every `IBindTarget` (app, session, each tool, manipulators, widgets)
  has a `CBindTargetDescriptor<T>`. Most are static. `CBindableCamera`, `CQToolSceneWidget`,
  `CQSessionCycleWidget`, `C2DCanvasCamera` and `CGlobalHotkeyCommands` build theirs in a
  constructor.
  - Descriptor: `+0` vtbl, `+8` context hash, `+0x10` "<Context>", `+0x18` "<Class>", `+0x20` file,
    `+0x28` line, `+0x40/+0x48` entry vector.
  - Entry (0x240 bytes, `CBindableCommand<T>`): `+8` name, `+0x10` hash. The hash is
    `MurmurHash2(lower(name), len, 0x31415926)`; `0x180098160` lower-cases via `ToLowerFast`, and
    `0x18009d730` is a strlen wrapper.
  - Entry flags: `+0x20` required target bind flags, `+0x24` modifier index (-1 = none), `+0x28`
    capture flags, `+0x2c` flags (consumer unknown), `+0x30` small-drag flag, `+0x38` enable
    predicate.
  - Callbacks: eight `std::function` phase slots (0x40 bytes, impl at +0x38) at
    `+0x40+0x40·phase`. Phases are listed in `docs/re/APP.md`.

  An entry is found by hash or created, so a command appears once per callback or flag store.
  `tools/re/bindings.py` merges those per descriptor. It reads the registration runs with register,
  stack, frame and xmm tracking, so each callback lands on the entry it is stored into.

  Entry lookup takes one of two forms:
  - **A:** inline. `HASH_FN`, HashString or inlined MurmurHash2, then search, alloc 0x240, and store
    the name at `[E+8]`.
  - **B:** a small FindOrAdd helper that returns E. Some helpers have the name built in.

  Callback stores take one of five forms:
  - **S:** `SWAP_FN(&{vtbl, PMF[, args]}, E+slot)` (`0x1800ba840`).
  - **I:** the same move inlined, so the impl pointer is written at `E+slot+0x38`.
  - **O:** an out-of-line `slot = &pmf`.
  - **K:** `Set(E, phase=edx, pmf)`. The setter does `movsxd/inc/shl 6/add`.
  - **F:** `Set(E, &pmf, args in r9/stack)` into one fixed slot.

  Setters and helpers are recognized by reading the callee. Bound arguments (`std::bind`) come from
  the setter's arguments, or, for S/I, from the offsets the `_Func_impl` `_Do_call` (vtbl[2]) reads.
  That is how `PauseGame`/`UnpauseGame` and `NextSession`/`PreviousSession` share one handler.

  A command with no callback is handled in one of three ways:
  - **Modifier** (`+0x24 != -1`): the manager starts it as an active command (`EXEC-BEGIN-MODIFIER`),
    and the target polls `IBindTarget_IsModifierActive(id, idx)` (`0x1813069c0` → `0x18130fcb0`).
  - **Polled:** the target calls `IBindTarget_GetCommandValue(target, hash)` (`0x181306470` →
    `0x18130eb20`), which returns 0/0.25/0.5/1.0 from the active command's state. The 10 camera
    move/turn keys work this way, read in `0x1814a6a70`.
  - **Declared only:** the entry carries flags and runs no code (5 `CToolDotaTileEditor` object
    commands).

  Keybindings (`core/tools/keybindings/hammer_key_bindings.txt`, KV3) map `m_Context` +
  `m_Command` to inputs. See `docs/data/bindings.json`, whose fields are documented in the
  `bindings.py` docstring.
- **Never attach to cs2.exe.** Dynamic traces run against the workshop tools process (`cs2.exe -tools`)
  only after asking, with `-insecure`.
- **Material thumbnails (2026-11-29 … 12-01).** assetpreview / scenesystem / client / materialsystem2 sites for the
  thumbnail render, the light rig's background map, ClearColor, the envmap normalization and the `time()` clock:
  `docs/re/THUMBNAIL_RE_SITES.md`, summarized with every rule, the captures and the open items in
  `docs/re/LIT_THUMBNAILS.md` (rules in `SHADERS.md` §7.10-7.12, pipeline in `ASSETBROWSER.md` §4.1). RenderDoc
  captures of Hammer's own render are taken only in cubehost (`--renderdoc-thumbnails`), CS2 and Steam closed, caches
  and console.log backed up and restored byte for byte; scripts in `tools/thumbcap/`. Browser: cs2hammer-web branch
  claude/affectionate-hofstadter-8996b3 (b2ccef8).
- **Face tool texture widget (2026-12-01).** CQTextureParametersWidget's moc table, the face-record cache, the
  Texture State display rules, the scale / shift / rotate functors, every slot's value, undo text and refresh, and
  the signal-mapper bools of the Modify Texture buttons (Shift Left / Right and Rotate CW added to
  `docs/data/tool_panels.json`): `docs/re/UI.md` "CQTextureParametersWidget", summary in `MESH.md` §6. Shift+T
  (ApplyMaterialToSelection) does not change the panel. PE-only (capstone) on hammer_20261124.dll; the ReVa
  server was serving another project. The §6 UV formula was checked on base-CS2 templates and editor/zoo maps.
- **Face tool Modify Texture commands (2026-12-01).** Justify (bound modes, Treat as one, the six-extreme-point
  bounds, JustifyTextureParameters), the widget's Fit slots, Align World / Face (texture init flags 0xf, the work
  plane matrices at doc+0xdcc / +0xe0c), Align View, Align Cylinder (CRemapCylinderAroundZ, a UV generator writing
  texcoords), Flip Texture and Flip UVs: `docs/re/UI.md` "Modify Texture commands". Open: which camera basis
  vectors 0x1814223c0 / 0x1814223f0 return. PE-only on hammer_20261124.dll.
- **Texture Rescale dialog and Lightmap Resolution (2026-12-01).** CQTextureScalePopup (layout, statics, lock,
  slots, the multiply functor and undo text) and the widget's lightmap slider (fill, label format, face attr 22
  write): `docs/re/UI.md` "Scale dialog and Lightmap Resolution". PE-only on hammer_20261124.dll.
- **Translate gizmo and selection transform (2026-12-01).** CTranslateGizmoHelper's drag start (vf43, the drag-plane
  choice) and update (vf53): constrained delta, pivot + delta through the snapper with the axis / plane constraint,
  re-constrained, so only the dragged axis or plane snaps, absolutely; CObjectSelectionSet begin / per-tick / end
  (vf57 / vf58 / vf62), which touch the selected nodes only: `docs/re/SELECTION.md` §8. The browser's per-tick cost
  rules that follow from it: `docs/PERFORMANCE.md`. Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Editing and View toolbars (2026-12-01).** Every button's handler, settings field, loader default, saved key and
  status prompt (CHammerSettings loader 0x180848e30 / saver 0x18084c2a0), and what reads each setting: gizmo
  transform space (world = work plane axes, local = object matrix; TAB tap), transform pins, the work plane (tool,
  reset, lock), texture locks (the mask is built but bits 1/2/4 are never read), UV set, select backfacing, the
  per-node view filter (vf107 mask bits: editor-only, helpers, vis preview), per-material face hiding (tools
  materials, vis contributors; attribute hashes resolved), the COverlayRenderable selection / instance tints
  (correcting ENTITIES.md and BUILD_RENDER.md), mesh subdivision, cordons (CCordonMgr, IsNodeInsideCordons, New
  Cordon's box, drawing), view distance (BackPlane table, far plane), tonemap scale, force lights on, grass,
  particles restart, model animation, LPV grid, light overlap colours, collision draw, overlay shapes and the nav
  flags: `docs/re/TOOLBAR.md` (port status and gaps in §4-5, the five passes as appendices A-E). Ghidra (ReVa
  :8081) on hammer.dll 20261112.
- **Status bar snapping and vertex snapping (2026-12-01).** The Grid / Angle combos are plain QComboBoxes (no
  subclass or event filter), so Qt's wheel stepping applies; vertex snapping end to end: the drag-start candidate
  gather (snap helper 0x18090b570, mask 9 = meshes + locators, CMapMesh vf151 vertex points), CSnapContext::SnapPoint's
  vertex branch (screen gather radius VertexSnapRadius + 28 px, eye trace occlusion, nearest on screen, accept under
  VertexSnapRadius, constrained to the handle), VertexSnapRadius = settings +0x28, default 8: `docs/re/APP.md`
  "Grid snapping" and `docs/re/UI.md` status bar. Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Vertex snapping gaps closed, snap settings (2026-12-01).** Locator snap points (all CMapLocator classes,
  vf151 0x180b65f10: the node origin), the mesh point list (per-vertex position stream), the occlusion trace's
  origin (near-plane point under the cursor, view vf 0x58 = 0x1814211f0, every view type) and occluders (only
  CMapMeshBase fills IRaytraceEnvironmentOwner), the NDC form of the gather radius, which tools pass which mask,
  and the snap settings' loader defaults and saver keys (grid 64, every snap toggle on): `docs/re/APP.md`
  "Vertex snapping". Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Translate gizmo centre handle (2026-12-01).** Handle id classes (axes 3-5 / 9-11, planes 6-8 / 12-20, the rest the
  centre), the centre handle's drag plane (reverse view direction in 2D views, where the camera FOV +0x68 is -1, else
  the gizmo frame's third axis = the work plane normal) and its plane-constrained snapping: `docs/re/APP.md`
  "Vertex snapping". Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Hammer Options dialog (2026-12-01).** Tools > &Options... (ShowOptions() 0x1801d56e0, modeless, WA_DeleteOnClose),
  CQHammerOptions' layout (120 px page list of 7 pages, Apply / Ok / Cancel), its slots, the six property-editor
  pages' EditableData_t structs, and the General page in full: GeneralOptionsEditableData_t's 16 attributes (labels,
  types, struct and g_HammerSettings offsets, no ranges), copy-in 0x1801e5690 / write-back 0x1801e4e50, the entity
  class getters / setters and gameinfo defaults, loader / saver keys and defaults, and the saver's mismatched key for
  "Save changes when building map": `docs/re/UI.md` §6. Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Hammer Options dialog (2026-12-01).** CQHammerOptions end to end: ShowOptions single instance, the page table,
  the six property pages' structs and attribute tables (display names, types, edit kind 0, enum friendly names),
  copy-in / Apply field mapping to CHammerSettings with the loader keys, defaults and quirks (bool-read SSAO scales,
  Apply clamps), and the Key Bindings page's table, filter and initial sort: `docs/re/UI.md` "Hammer Options".
  Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Options: saver key mismatch, default entity classes (2026-12-01).** Restores the first pass's UI.md §6 (General page)
  that the all-pages log overwrote, keeping both; adds the saver/loader key comparison for every Options row (only
  "Save changes when building map" differs) and the entity-class getters/setters to the all-pages section.
- **Entities, I/O and the object-properties UI (2026-12-01).** `docs/re/ENTITY_UI.md` (new): the docked Properties
  page vs the Object Properties popup (tabs, 800×600, keys), class combo, Add New Key, Copy/Paste Keys, the property
  editor's filter / gear menu / group rows / map-variable link icons / help pane (helpsystem.dll), the Outputs tab
  (columns, edit form, multi-select, undo texts, KV3 clipboard, Show hidden / as broken, target-name styling and
  ToolsStyle colours), the Inputs tab, the Pulse parameter widget and the Markup tab. `docs/re/ENTITY_RUNTIME.md`
  (new, server.dll 20261105 plus engine2/vphysics2/tier0): the I/O core (FireOutput, event queue, target resolution,
  input dispatch, AddOutput, ent_fire), trigger filters and every trigger/func/point/logic/filter class's keys,
  inputs, outputs and handlers. `docs/re/ENTITIES.md` §9–§17: Tie to Entity / Move to World (with
  auto_apply_material), CS2's entity helpers, I/O in the viewport, names on paste/clone, the Entity I/O pane, Map
  Relays, the Entity Report and the Map Properties popup. Also the key-dispatch rule of HandleInputCode 0x18130f050
  (one drag-kind and one plain command per press, innermost bind target first) behind Alt+Enter. PE tools on
  hammer.dll / propertyeditor.dll 20261124; ReVa on server_20261105 / engine2_20261015 / vphysics2_20260924.
- **Toolbar gap pass (2026-12-01).** Everything the Editing / View toolbar entries need, reversed and ported:
  the work plane and pivot picker (`docs/re/WORKPLANE.md`), transform pins (`TRANSFORM_PINS.md`), entity
  helpers, map lights, Force lights on and Light Overlap with the baked shadow channel assignment
  (`HELPERS_LIGHTS.md`), particles / model animation / paths / ropes / snapshots in the map views
  (`MAP_PARTICLES_ANIMATION.md`), collision models, mesh subdivision and the UV2 channel
  (`COLLISION_SUBDIV_UV.md`), instances, prefabs (editing in place, every prefab command,
  TogglePrefabVisibility → CMapPrefab::vf107) and the overlay stencil layers (`INSTANCES_OVERLAYS.md`), static
  overlays and the overlay tool, nav and nav links, grass and the LPV grid (`OVERLAYS_NAV_DETAIL.md`), the
  Build Map dialog, tonemap scale and auto exposure, view distance, cordon extras (`BUILD_TONEMAP_MISC.md`),
  the map check (`MAP_CHECK.md`). Status table and remaining gaps: `TOOLBAR.md` §4-5. Ghidra (ReVa :8081) on
  hammer.dll 20261112, plus client / scenesystem / particles / toolscenenodes 20261124 and compiled shaders.
- **Entities: follow-up closes (2026-12-01).** ENTITY_RUNTIME.md: every remaining handler (func_button,
  func_door_rotating, trigger_teleport maths, point_template `&0000` / `[PR#]` fixup, filters, env_entity_maker),
  layer and collision-group names, and the client command filter (engine2 0x180080480: FCVAR_SERVER_CAN_EXECUTE,
  all bits required, aliases never consulted). ENTITIES.md §16.5 / §17.1: Entity Report sort, animation-event and
  asset matching, "Does not contain" (tier0), the Map Variables tab layout. ENTITY_UI.md: port status table.
- **Quick hide (2026-12-02).** SELECTION.md §8.4: H / Ctrl+H / U through CMapDoc 0x18088e3f0 / e4f0 / e530 into the
  selection manager's per-type quick-hide sets (+0x90/+0x98), undo labels, the open-instance fallback and the
  component passes of Ctrl+H; quick hide never writes force_hidden (sole writer 0x18086bc00). TOOLBAR.md §3: the
  world flag +0x2e15 that forces tools materials hidden is set only by CMapTileObject::vf6, not by prefabs.
  hammer.dll 20261124 (PE disassembly; ReVa was serving the runtime-DLL project).
- **Selection sets (2026-12-02).** SELECTION.md §8.5: the set manager (doc +0x250, 0x180a2xxxx), the file format
  (`rootSelectionSet` CMapSelectionSet tree; CObject/CFace/CEdge/CVertexSelectionSetDataElement with
  `selectedObjects` or handle arrays parallel to `meshes`), hiding through the world CVisibilityMgr `hiddenFlags`
  (0x180b76510: hide ORs 1, show clears 3 up the parent chain) and face flag 2 (CMapMesh::SetFaceFlags), Show All
  (doc +0xa5f) in IsNodeVisible 0x180891cd0, the Create selection set dialog 0x180244fa0, unique names 0x180a23c10,
  every SelectionSetEditor handler and its undo text, the tree's columns and icons (0x18024bda0 / vf84 0x18024c3e0),
  and the two quick-hide bridges: SelectionSetFromQuickHide (Shift+R, 0x18088e180, "Quick Hidden %s" sets) and
  HideUnselected (Ctrl+Shift+R, 0x18013ec10: invert, new set, invert back, hide). Ghidra (ReVa :8081) on hammer.dll
  20261112.
- **Selection set tree drag and drop (2026-12-02).** SELECTION.md §8.5 "Tree drag and drop and expanding":
  CQSelectionSetTreeWidget::dropEvent vf37 0x18024c600 (Ctrl copy 0x180a22a20 "_copy", Shift merge 0x180a24da0
  then delete, above / below reorder 0x180a24e00, on reparent 0x180a251a0), the same-type rule with the "invalid"
  type of sets without data (so typed sets cannot move to the root), and the expanded-set list (+0x80, 0x180247780).
  Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Rotation snapping and the scale gizmo (2026-12-02).** SELECTION.md §8.1 / §8.1b: rotation snapping is snapper
  vf2 0x18035bc20 = the selection tool's vf54 0x1800ce470 (SnappingEnabled +0x68 XOR its ToggleSnapping modifier,
  Ctrl) and RotationSnappingEnabled +0x6b, GridSnappingEnabled not involved; snapper vf3 0x18035bcb0 is the minimum
  size (grid, else 0.125). CScaleGizmoHelper 0x1816dbaa0 (gizmo type 3): start vf43 0x1806c18a0, update vf44
  0x1806c1970, handle points 0x1806c0b50, drag plane 0x1806c12b0, scale from the cursor 0x1806c0e20, bounds snap
  0x1806c1e70, typed values vf34 0x1806c0620, render data 0x1816dbfd8 / 0x1806c7370 (cubes, plane squares
  0x181416b70), colour table 0x1816db5b0, ConVar hammer_gizmo_axis_scale 1.5. Application: CMapMesh vf26 0x1809a28e0
  / DoTransform 0x1809a2710 (origin by CMapPoint vf25 0x1809eb380, the rest baked by ApplyTransform), CMapEntity vf26
  0x180895df0 / vf25 0x180895c10 (SolidClass never scales, path / pathnode take the matrix, others scale their
  `scales` in their own axes, 0x180b1d720 / 0x180b1d9c0 / 0x180bffc30). Status bar readouts 0x1801f41b0 / 4320 / 4490:
  colour names and plain text. The scale constructors clear +0x238, so only translate / rotate take a leading '-'.
  Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Rotate / scale, second pass (2026-12-02).** SELECTION.md §8.1c / §8.1d: the selection pivot (CObjectSelectionSet
  vf47 0x1809353d0 → the first node's origin, copied by vf38 0x180935500), frames for several objects (FUN_1800cefd0),
  the bounds the object tool passes (0x1803a9f80), children through node vf26, flag 8 (rotate vf46 0x1806c2b40, scale /
  box vf46: each node about its own origin), capabilities and transformLocked (CObjectSelectionSet vf26 0x180933820,
  node vf144, +0x367), the component frames (0x1808c45d0 faces, 0x1808c3d20 edges with the border loop 0x1808c6380,
  0x1808c4eb0 vertices), CBoxScaleGizmoHelper 0x1816db720 (handles 0x1806c63f0, pivot vf16, plane 0x1806bc840, update
  vf44 0x1806bd430 / 0x1806bbbb0, render 0x1806c5b20, typed vf34 0x1806bb4c0; only the six face handles are live, +0x556
  is never set), and the GizmoManipulator commands (AbortDrag = Drag's release 0x18011ea90; K / J / Alt / Ctrl).
  Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Edge smoothing modes and corner normals (2026-12-02).** MESH.md §4.19: ToolEdgeSelection SetNormalsDefault /
  Hard / Soft (K / H / J) = CToolPolyEdgeSelection 0x18036f1b0 with mode 0 / 1 / 2 (undo "Set edge normals …",
  per mesh MarkElement + CMapMesh::AssignSmoothingModeToEdges 0x1809a86b0 → CHammerPolyMesh 0x1808bb750: flags
  hard `&~2|1`, soft `&~1|2`, default `&~3`, vertex change flag 8). Corner normals 0x180ca27e0 (the sector between
  the last and first non-smooth edge round the vertex, unit Newell face normals summed and normalised) and
  IsEdgeSmooth 0x180cce420 (open → hard; flag bits; else dot > cos + 1e-5 with cos at polymesh+0x3470, 0.99999 /
  1e-5 extremes). Checked against Hammer's stored normal:0 on Valve's zoo maps: 7 of 248 391 corners differ on
  train_zoo, 34 of 66 289 on cache_zoo, all stale or zero normals in the file. hammer.dll 20261124 (PE
  disassembly; ReVa was serving the runtime-DLL project).
- **Instancing 1:1 (2026-12-02).** INSTANCES_OVERLAYS.md §1.1 / §3.1 / §5 / §6: lights, particles and helpers
  exist once per instance path (CBarnLightHelper::vf2 0x180805960 → vf78 0x1808063d0, CLightSceneObjectContainer
  FUN_180a344f0 keyed by the path ids, transform = top of the context matrix stack; CParticleHelper slots from
  0x180861040; only model helpers implement vf62); the path tint 0x1808a4020 (product of instance tintColor
  +0x564) times CMapMesh::vf195 0x1809a1b70 in mesh render data 0x180901920 / CMapStaticOverlay::vf1; the
  instance's ToolAttrs (Tint Color, Not a Vis Contributor, CMapInstance::AddToolAttrs 0x18098e970); the path
  record 0x1808a4610 (p[0] selected path instance with +0x380, p[1] +0x384 = Dota tile sets only, p[2] scope) and
  the +0x380 writers CObjectSelectionSet vf94 / vf82, so a selected instance's content draws in
  PrefabSelectionStencil; CreateInstanceFromSelection's origin = the selection set pivot (vf 0x238 +0xc0: placed,
  else vf47 / vf48 = the first selected object's origin) and the work plane's angles (FUN_180924bb0);
  CMapPrefab::vf268 0x180990db0 with the entity name fixup (CMapGameDataNode::vf157 0x1808296f0,
  CMapEntityIONode::ApplyNameFixup 0x180984ea0, param fixup 0x1809a0ca0); New Cordon / Tie to Entity / Import add
  through 0x1808794d0 with parent 0. Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Prefabs menu, prefab file dialogs and QMenu drawing (2026-12-02).** UpdatePrefabsMenu 0x1801d3500
  (qt_static_metacall 0x180078c50 slot 5; the slot table is in `docs/re/UI.md` "`Update*Menu()` slots"): enable
  and check rules for Import / New Prefab ×2 / Collapse Selected / Collapse All / Display Prefabs (doc+0xac8, set
  by the CMapDoc constructor 0x180876750). ImportPrefab 0x180141ff0 (beep without a document or on cancel,
  remembered import folder session+0x1e0, CONTENT-relative path 0x18099c060) and the prefab save / open dialog
  0x1801423c0 ("Create Prefab Map" / "Open Prefab Map"): `docs/re/INSTANCES_OVERLAYS.md` §7. Menu drawing:
  toolframework2's CQSource2Style 0x180540070 is a QProxyStyle over "windows" that leaves drawControl /
  drawPrimitive to Qt, with no QMenu stylesheet, so menus are QWindowsStyle CE_MenuItem (12 px check column,
  text at 17, 7x7 PE_IndicatorMenuCheckMark at x + 3): `docs/re/UI.md` "Menu item drawing". PE-only on
  hammer_20261124.dll / toolframework2_20261124.dll; UpdatePrefabsMenu cross-checked in Ghidra (ReVa :8081) on
  hammer.dll 20261112.
- **Quick hide and lights (2026-12-02).** SELECTION.md §8.4: IsNodeVisible 0x180891cd0 checks the quick-hide sets
  (0x1808a01a0), so a quick-hidden node goes through SetVisibilityState(false) like a force_hidden one and its
  scene light goes off.
- **Decals (2026-12-02).** `docs/re/DECALS.md`, names in `tools/re/names/manual_decals.json`: env_decal's FGD
  helper `overlay` is COverlayHelper (vf70 0x1807f0300 bounds w·cu / h·cv / d/2; vf2 0x1807f1420 green box in 2D
  views when selected and in the pick pass; CreateProjectedDecal 0x1807f0570: width / height / depth 64 when missing,
  rendercolor, RenderOrder, 3x4 transform X·w, Y·h, (X×Y)·d, centre w(0.5 − cu), h(0.5 − cv); vf15 0x1807f12a0 the
  width −1 rule). csgo_projected_decals' pixel program: depth reconstruction through PerView 0x138 / 0x13c / 0x150,
  box growth with client PerViewConstantBufferCsgo_t +0x248 (= 1.0 outside the game, writer 0x181202c70 word
  0x92), cutoff angle, blend per F_BLEND_MODE read from each combo's output. The view drop: CreateDragObjects
  0x180180170, CreateStaticOverlayFromMaterial 0x1801813c0 (overlay materials only; grid snap, the 90° turned
  surface frame, quad at local z 16, CMapStaticOverlay factory defaults projectionFar 128), the material drop's
  refusal of decal / overlay materials (0x1809eb0d0 / 0x1809eb130). Ghidra (ReVa :8081) on hammer.dll 20261112 and
  client.dll 20261124; shader data through thumbsrv.
- **Decals in Wireframe and Fullbright (2026-12-02).** `docs/re/DECALS.md` §5: CMapView 0x1801773f0 writes
  `renderdecals` (0xa2fc1ab8) = 0 in draw mode 0 (3d Wire) and 1 otherwise; draw modes 1 / 2 set ToolsVisMode 1
  (worklight off) like an unlit map; SetupRenderLayers clears GlobalLight (0x4351aa6e) / GlobalLightOverride
  (0x667006ab) and sets the pipeline-variant string 0xe3bf15cd ("FullBright" / "HighContrast"; pet.dll uses
  "HeroViewer"; no CS2 DLL reads it). ToggleWireframeOverlay 0x1801ede70 cycles view +0xbc 0..2; non-zero adds the
  ToolsWireframe layers Opaque / Translucent / Decal / Reflective ("wireframecolor", "shadervar_wireframedepthenable");
  the decal layer draws CProjectedDecalSceneObjectDesc's unit-box mesh (scenesystem 0x180076980, indices
  0x18066f4d0) with csgo_tools_wireframe (wireframe fill, cull back, no depth, instance colour). Ghidra on hammer.dll
  20261112 and scenesystem.dll 20261124.
- **AnimGraph2 on placed models (2026-12-02).** `docs/re/MAP_PARTICLES_ANIMATION.md` §16, names in
  `tools/re/names/manual_model_animation.json`. The animlib runtime is linked into hammer.dll, animationsystem.dll and
  client.dll; Hammer creates an AnimGraph2 instance on a model (+0x298, AnimationSystem_001 vf 0x1a0) only in
  0x18142d250, called only by CMapNavLink::SetModelPreview (FGD `navlinkclass`, absent from CS2), so CS2 Hammer never
  evaluates a placed model's graph. The +0x2b0 controller is animationsystem's CAnimationHelper (sequences / legacy
  AnimGraph1). `use_animgraph` (0x1807ebe50) tests the legacy graph from the model keyvalue `anim_graph_resource`
  (meshsystem 0x18001bcf0 / 0x180039900): no base CS2 model has one. The sequence container (CAnimContainer_Imp vf0
  0x180070d30): S1 sequences, then every animation not named by a sequence (so `@` animations are sequences), never
  `.vnmclip` clips; sequence vf 0x70 (skipped by the default sequence 0x1810a9e20) is delta, not hidden. Ghidra
  (ReVa :8081) on hammer.dll 20261112 (cross-checked 20261124), animationsystem.dll and meshsystem.dll 20261124.
- **Rotate / scale, third pass (2026-12-02).** SELECTION.md §8.1c–§8.1e: node vf144 by class via RTTI (CMapNode 0x180852b00
  0xf minus instance-variable bindings and AND helper vf51; instances / prefabs / physics pins 0x18093e600 & 3; proxy
  instance 0; CMapTransform 0x180a1fc30 for smart props / workplane markers), helper vf51 values through the
  HelperRegistry_Register table 0x18080c820 (3 for light / particle / box-type helpers, 7 axisrotator), the pick-pass draw
  order of every gizmo, the component frame's half-edge direction (0x180ccb3f0 / 0x180ccb7f0) and border-loop fit
  (0x180bfb320), and CTranslateGizmoRenderData (0x1806ba530: arrows, plane squares, the 4 px centre; typed length vf34
  0x1806be150). Ghidra (ReVa :8081) and RTTI on hammer.dll 20261112.
- **Rotate / scale capabilities, fourth pass (2026-12-02).** SELECTION.md §8.1c–§8.1d: an instance-variable binding
  counts only for a variable of the map's CMapVariableSet (FUN_180a8ef40 via CMapWorld vf160); the workplane marker's
  factory 0x180a95710 clears +0x498 / +0x4a0 (its vf 0x498 getter 0x180a1afe0 → 0, so one marker translates only);
  CEditBoxHelper +0xb4 is the box_* helper block's `allow_scale` (KeyValues GetBool, default false; vf51 3 → 0xf); a
  half-edge's +0x00 is its head vertex (MESH.md §2), fixing the component frame's edge direction sign.
- **Component frame half-edge choices (2026-12-02).** SELECTION.md §8.1d, MESH.md §3.4: the vertex frame's edge is the
  vertex record's stored outgoing half-edge (+0x00, 0x180cc3ce0) turned into its edge, the lower index of the pair
  (0x1800c50a0); GetFacesConnectedToEdge 0x180cc3bc0 gives (face(canonical half), face(twin)). FlipAllFaces (0x180cbfb50)
  swaps each pair's vertices and points every vertex at its twin: the neighbour stays, the canonical half reverses on the
  same face. Base template_defuse.vmap: all 15 meshes' file order differs from a naive writer's. Face texture default:
  InitializeFaceTextureParameters world alignment through the node frame, stored mesh-local.
- **Clipping Tool (2026-12-02).** `docs/re/CLIPPER.md`: CToolClipper / CBaseToolPlane (vtables 0x181e33548 /
  0x181de1dd8, CreateTools defaults: handle radius 6, keep Front, caps off), the bindings (DoClip 0x1802e30f0(0) stays
  for the next cut, FinishClip (1) returns to the selection tool), SetActiveTool's OnReselected for the tool key
  (keep-mode cycle), PreActivate's capture and selection clear, the line pick 0x1800d1ac0 (2D work plane, 3D trace
  with the preview pieces, the surface plane while dragging) and the plane snap 0x1800cfaf0 (vertex snap with a plane
  constraint, else 0x1808afd30's 12 grid lines), SplitByPlane 0x1809b9e60 with the per-face clipper and caps, the
  three apply paths, and the render (mode table 0x181a3e230, colours, line widths 3 / 2, handles). Ghidra (ReVa
  :8081) and capstone on hammer.dll 20261112.
- **Asset drag onto a view, selection bounds, decal blends (2026-12-02).** `docs/re/DECALS.md` §6, names in
  `tools/re/names/manual_asset_drop.json`: CQMapView vf34..vf37 into CMapViewDropTarget (DragEnter 0x18017f770,
  CreateDragObjects 0x180180170, BeginDropDrag 0x1801793f0, DragLeave 0x18017fd30, Drop 0x18017faa0 "Drag and Drop
  Object"); vmdl class (model_primary_associated_entity, else prop_data / anim → ragdoll / physics / dynamic /
  static; ForceStaticPropsForModelDrags), vpcf → info_particle_system, vsmart → CMapSmartProp; the drop angles
  0x1809392a0; the gizmo's external drag and CTranslateGizmoHelper vf52 (vertex, trace with HitTest 0x8888 dropping
  selected nodes, snap in the hit plane 0x1808afd20's 12 grid lines). `docs/re/SELECTION.md` §8.6: the status bar's
  bounds are CObjectSelectionSet +0x60 = the union of node +0x134 from CMapNode's bounds update 0x18085eb10; entity
  boxes come only from helpers' vf61 (vtable scan of every C*Helper, slots 0x160 / 0x1e8), the default ±8
  CAlignedBoxHelper from CreateHelpers 0x1808991d0. DECALS.md §3 Browser: Mod2X / Liquid blended in linear space by
  decoding a resolved copy of the destination. Ghidra (ReVa :8081) and pefile/capstone on hammer.dll 20261112.
- **Clipping Tool, second pass (2026-12-02).** `docs/re/CLIPPER.md`: the split test 0x180cce8d0 in full (side
  crossings against the plane through the cut, 0.01 from both ends; the 1/3 and 2/3 points against the triangulated
  face, 0x180d1c750 / 0x180d23980 / 0x180d22c20 with its function-static 1% bounds slack), the snap helper's fields
  and drawing (0x18090b150, Snap 0x18090b5f0, 0x18090b430), and CQInputBindManager's capture flag word
  (StartActiveCommand 0x18130d900, per-frame 0x181312e00, end 0x18130d480: bit 2 BlankCursor, bit 4 warp per frame,
  bit 8 restore; flag words 1 / 7 / 11 in the bindings). Ghidra (ReVa :8081) and capstone on hammer.dll 20261112.
- **Mesh subdivision, sample blocks and topology (2026-12-02).** `docs/re/COLLISION_SUBDIV_UV.md` §2.6 / §2.7: the
  level bytes and subdivision blocks are face-vertex row data (store polymesh+0xb20; CopyRow 0x180ca6410 copies
  both, SplitEdge's new corner keeps the head corner's); 0x180cdad50 resamples blocks on a level change
  (0x1808c92a0 family: copy / subsample / bilinear); 0x180d08150 sets a face's level and, from level 0, writes the
  bound streams' patch lerp (0x180cf3810 … round trip of Get/SetFaceVertexStreamData); 0x1808c7020 rebuilds a
  corner's texcoord block by displaced arc length (0x1808c6ae0 patch UVs); the level tools 0x1808e6460 / 0x1808e67f0;
  the displacement refresh 0x1808d5810 (face seams 0x1808d51c0, vertex average 0x1808d5af0, edge halves
  0x1808bbd20 + 0x180d08500) run by vf10 0x1808e2c30 on faces flagged & 5 (TransformPositions flags 4); PostLoad
  0x180d02ed0; the ops that write levels (BevelFaces sides ← cap, BevelEdges strips ← 0, BridgeEdges, DissolveEdge,
  ExtendEdges' wrapper, the bake core 0x180cf5100). Open: 0x180d04e90, the bake core, the per-op & 5 flag map,
  the Subdivision Wireframe consumer. Ghidra (ReVa :8081) and capstone on hammer.dll 20261112.
- **Half-edge state and handle bookkeeping (2026-12-02).** `docs/re/MESH.md` §2 "Half-edge state": CHalfEdgeMesh's
  stores (alloc 0x180c8c480: dense append + FIFO free-list head; free 0x180cc0790 / 0x180cd7320: swap-delete, handle to
  the free tail), vmap load 0x1815e1250 → 0x180cd5d20 → 0x180cd5590 (index = handle = dense, empty free lists; then
  RemoveInvalidComponents 0x180cd8220, RemoveIsolatedVertices 0x180cd88d0) and save 0x1815e0a60 → 0x180ce3ad0 →
  0x180ce3550 (dense order, references as dense indices); AddEdge 0x180c92190, AddFace 0x180c8e7c0 + AttachEdgesToFace
  0x180c95e70 (first half-edge = the last one), RemoveFace 0x180cd7550, RemoveHalfEdgePair 0x180cd7cf0 (pair freed h
  first, 0x180cc0990), DetachEdgeFromVertex 0x180ca8b10, RemoveVertex 0x180cd8f60 / ReplaceFaceEdges 0x180cd9610,
  RemoveEdge (dissolve) 0x180ca9060, CollapseEdge core 0x180c9e450 (called on the lower half), FlipAllFaces topology
  0x180cbfb50; ring walks 0x180323100 / 0x180323770 / 0x1808b2140 / 0x180cc3bd0 / 0x180cb9a40 / 0x180cb8620;
  FUN_1808eb3f0 (weld) on an open edge reads face-vertex row −1 (0x180cc1130). Facepunch's s&box HalfEdgeMesh.cs used
  as a reading map (it differs on the container and the pair free order). Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Data rows, load repair, overlay faces (2026-12-02).** `docs/re/MESH.md` §2 "Half-edge state": the data stores are
  dense rows with owner back-pointers; CPolygonMesh's listener (vtable 0x181769ed8 in 20261112) appends rows
  (OnVertexAdded 0x180ce2ab0, OnEdgeAdded 0x180ce1340: corner rows h0, h1, then the edge row; OnFaceAdded 0x180ce2410)
  and swap-deletes them (0x180cd61e0 / 0x180cd64d0; OnVertexRemoved 0x180ce2d80, OnEdgeRemoved 0x180ce1940 on the
  lower half before FreeHalfEdgePair frees the records, OnFaceRemoved 0x180ce2750); FlipAllFaces 0x180cc03b0 hands
  each half-edge its new next's corner row; save writes record rows raw and the data arrays in row order.
  RemoveInvalidComponents 0x180cd8220 (CheckFaceIntegrity 0x180c9b270 → RemoveFace(f, 1); CheckEdgeIntegrity
  0x180c9ab70 → MergeOverlappingEdges 0x180cd0d00 for a two-sided loop with FindOverlappingEdge 0x180cbd240, else
  RemoveHalfEdgePair(lower, 1); repeated until stable) and RemoveIsolatedVertices 0x180cd88d0. Overlay quads:
  CreateFaceLocalFromPoints 0x180902150 / 0x1809022a0 → CHammerPolyMesh::CreateFace (AddVertices + AddFace).
- **Open-side corner rows, no-edge MergeVertices, block weld (2026-12-02).** `docs/re/MESH.md` §2, §4.8a, §5: corner
  rows of faceless half-edges keep their values (AddEdge source copies, AddFace reuse vf 0x38 0x180ce1220 in the first
  pass, ReplaceFaceEdges vf 0x38 / vf 0x40 0x180ce1190, SplitEdge lerps); CHalfEdgeMesh::MergeVertices 0x180cd1860
  (one open half-edge each via 0x180ca3920 / 0x180cb8ba0, triangle + collapse for a shared boundary, else splice at a
  new vertex with 0x180cd5e70 ×2); MergeVerticesWithinDistance 0x180cd26f0 runs its merge rounds over all clusters
  at once. Replaying the block tool (CreateFace ×6 + weld) gives exactly the half-edge arrays of every untouched base-map
  box. DmeMesh import (0x1815d83a0) not ported.
- **Open-row normals (2026-12-02).** `docs/re/MESH.md` §2: a removed face's open rows keep the corner normal Hammer held
  (ComputeNormalsForFaces 0x1808c8e10 recomputes changed faces at the end of every operation, so an op starts from the
  current corner normals; copies and lerps carry the normal stream).
- **Mesh subdivision, second pass (2026-12-02).** `docs/re/COLLISION_SUBDIV_UV.md` §2.5 / §2.8–§2.11: the bake core
  0x180cf5100 + recursive split 0x180d08df0 (arc-length side splits 0x180cf4c30, CollapseFace, slot grids, 1e-6 weld,
  soft inner edges); the quad fix 0x180d04e90 and its four callers; the operation face flags (listener vf4 7, vf6 6,
  0x180ccf9e0 4, outermost op only) and vf10's refresh; hammer.dll's own normal grid 0x180cff740 / vertex fan
  0x180d02330 / triangle order 0x180b97600 and the node transform; the Display flags tool+0x258 consumed by
  CMapMeshBase::vf2 0x1808eda80 (subdivision wireframe = cache+0x78 lines), ShowMeshSubdivision a bool.
  Ghidra (ReVa :8081) and capstone on hammer.dll 20261112.
- **Corner-normal fan walk, op face hash order (2026-12-02).** `docs/re/MESH.md` §4.19: ComputeNormalsForFaces
  0x1808c8e20 → vertices of the faces → 0x1808c8bf0 (every half-edge into each vertex, open halves included) →
  0x180ca27f0, whose opposite(next(h)) walk runs on the half-edge table, so at a vertex with several open sides it
  crosses each gap as AttachEdgesToFace spliced it. `docs/re/COLLISION_SUBDIV_UV.md` §2.10: the op's face hash
  (op+0x68) slot for slot: murmur3 fmix32 of the face handle dword (index | generation << 22; FreeFace bumps the
  generation), 0x28-byte slots with bit 31 empty / bit 30 last-of-chain, insert 0x180c880a0 (home slot, occupant
  moved by 0x180155fe0), growth at cap*3 < count*4+4 (0x180834a70: min 32, power of two, re-placed from the last
  slot), remove 0x180c88500, walk 0x180cc6b10 in slot order; FindFacesConnectedToVertices 0x180cb7dd0 first-met
  order. Ghidra (ReVa :8081) on hammer.dll 20261112.
- **CToolBridge, the interpolated Bridge tool (2026-12-03).** `docs/re/MESH.md` §4.21: Alt+B / Bridge Edges / Bridge
  Faces → tool 19; CanActivate's messages; Activate's working copy, face deletion (0x180caebb0 closed faces), chain
  grouping 0x180cbb560, classifier 0x180c9b450, pairing 0x180ca7f70 with the quad metric 0x180ca1be0; side frames
  0x1802ddbc0 / 0x1802ddf80 / 0x1808c3750 and the control points 0x1802db230; UpdateBridgeParameters 0x1802dd8e0 →
  BridgeEdgesInterpolated 0x1808bd840: plan 0x1808bdc70 (Bézier rails 0x180313770), BuildSegments 0x1808d68e0
  (ExtendEdges 0x180cacd70 rows, CPolygonMesh::BridgeEdges 0x180c9a140), positions 0x1808bb320, Automatic UVs
  0x1808d6ea0 / 0x1808c0120 and U / V Axis 0x1808d7df0; the control-point drag 0x1802dbb70, steps drag
  (hammer_bridge_drag_pixels_per_step 16), panel slots 0x1800821d0, render 0x1802d9de0, drop selection (SelectEdges
  mode 1 = replace). Ghidra (ReVa :8081) on hammer.dll 20261112.
- **The Bridge command (B) and float32 bridge math (2026-12-03).** `docs/re/MESH.md` §4.22: ToolEdgeSelection/Bridge
  0x18036cbe0 → 0x180b19370 → 0x180b18a70 (connected sets 0x180cb0da0, two-edge fallback), CMapMesh::BridgeEdgeLists
  0x1809aa8f0, CMapMesh::BridgeEdges 0x1809aad70 (wrap 0x1809bad30 with flags 0), selection replace (IsEmpty vf 0xd8);
  ToolFaceSelection/Bridge 0x180381c40 → 0x180b19460 (backup, boundary edges, closed-face delete, restore on failure).
  §4.21: the float order of 0x180bfb320, 0x180cc3290's face point order, 0x180d21700 / 0x180bf6790 / 0x180bf5f00 and the
  1.01 mulss in 0x180d25020's quad split. Ghidra (ReVa :8081) on hammer.dll 20261112.
- **Bridge's undo step (2026-12-03).** `docs/re/MESH.md` §4.22: UndoRecordStateWithDesc 0x18086e500 →
  BeginGroupIfIdle 0x18152b070 → OpenGroup 0x18152b0c0 merges only when a merge descriptor is passed, so B (passing
  none) always opens a new group on CSelection; a failed bridge leaves a step whose undo restores the cleared edge
  selection. Ghidra (ReVa :8081) on hammer.dll 20261112.
- **MergeMesh and the two-mesh bridge (2026-12-03).** `docs/re/MESH.md` §4.23: CMapMesh::MergeMesh 0x1809a18b0
  (dynamic-reflection check 0x1808dd1d0, inverse(this) · other matrix, flag 1 weld 0x1808e0690), CHammerPolyMesh::MergeMesh
  0x1808e0750 (TransformPositions 0x1808e9800 on the new vertices only, material remap by name 0x180cba990),
  CPolygonMesh merge 0x180c93c60 (stream checks 0x180ccbef0, rows 0x180c927f0 / 0x180c92a80, row offsets and owners,
  materials 0x180c90010), CHalfEdgeMesh merge 0x180c92db0 (alloc 0x180c8cb20 per store in the other's dense order,
  handle remap; param 8 half-edges back as lower halves). §4.21: the tool's two-mesh set-up 0x1802dca20 / 0x1802dc3c0 and
  the hide / delete. §4.22: 0x180b18a70's two-mesh branch (backup 0x1808b4080, 0x180b1af90, restore 0x1808fac20, delete
  0x180880d70). Ghidra (ReVa :8081) on hammer.dll 20261112.
- **bNeedsDynamicReflectionMap and Merge Meshes (2026-12-03).** `docs/re/MESH.md` §4.23: MergeMesh's token 0xb63029bd =
  MurmurHash2(lower("bNeedsDynamicReflectionMap"), 0x31415926), found by hashing the names in every CS2 shader's
  reconstructed .vfx (VRF ShaderExtract over game/csgo|core/shaders_vulkan_dir.vpk): BoolAttribute true in simple_water,
  false in csgo_water / csgo_water_fancy; 0xe00077ef = flWaterDepth. Not in any vmat_c m_intAttributes (shader
  attributes are not baked into compiled materials), nor as plain text in any binary. Cmd_MergeMeshes 0x180384e80
  (0x180b1af90 flags 1 / delete 1 per extra mesh, face reselect 0x180922b70 mode 1, "Successfully Merged %i meshes"
  with the mesh count, level 5). WeldAllVertices' vertex list 0x1802ca760 walks the dense records. Ghidra (ReVa :8081)
  on hammer.dll 20261112.
- 2026-12-03 Bridge tool, refused merge (MESH.md §4.23): 0x1802dca20 / 0x1802dc3c0 never test vf 0x808's result and
  append the second mesh's edge / face list after the call, remapped or not, so a refused MergeMesh leaves the working
  copy unmerged and the second mesh's handles read in the first (live: index < table size, entry not free, serials
  equal; 0x180cbb560 swaps a dead one for the invalid handle and skips it). The commit 0x1802dd8e0 (param 4) deletes
  state[1] whenever it is set, so the second node goes even then. Merge Meshes keeps its face selection as handles
  through every merge and weld (the weld edits the merged table in place; freeing bumps the serial, so a stale handle
  never resolves to a reused slot). Ghidra (ReVa :8081) on hammer.dll 20261112.
- 2026-12-03 Pasting an instance inside of itself (INSTANCES_OVERLAYS.md §2.1): CMapDoc_PasteNodes 0x18088ad30 (string
  xref 0x18088b0ff; 0x18088ad20 in 20261124) leaves out each clipboard root that IsA CMapInstance (CMapPrefab too) whose
  target (0x18098f1f0) is reached by 0x1808667c0(parent, target): walk up +0x198, recursing first through every
  `target` referrer (0x180864c00(node, 3)) of each node. Parent = caller's, else the active instance's target, else the
  world. Fewer pasted than the clipboard holds → 0x18089c2e0("Cannot paste an instance inside of itself.", 3); the rest
  is pasted. Only roots are checked. Paste Special runs it once per copy. Ghidra (ReVa :8081) on hammer.dll 20261112.
- 2026-12-03 The Block Tool, CToolBlock (docs/re/BLOCK_TOOL.md): the press / drag / release 0x1802d3d30 / 0x1802d4720 /
  0x1802d4210 with the drag plane 0x1802d3870 (2D: work-plane axes nearest the view; 3D: trace, FrameFromHit with
  AlignToSurface), minimum size 0x1802d40d0, create 0x1802d49b0 (selection set vf7 replace, CPolyFaceSelectionSet
  selects every face), Finish / Apply 0x1802d6930, CancelCreate 0x1802d6800, vf21 / vf23, CToolBlockState restore
  0x1802d6d00, the status-bar text 0x1802d59d0; the box scale gizmo listener and snap provider (min size max(grid, x));
  render vf2 0x1802d4f20 (box dimensions 0x1814125e0 / 0x1814122e0 / 0x181415d70 "%i" or "%.2f", drag rectangle in
  render mode 10, "w:%g" / "l:%g" labels 0x1802d51e0); the cursor vf51 0x1802d5f80 → CBoxScaleGizmoHelper vf28
  0x1806b7f90 handle-direction tables and the cursor image's colour-key hotspot 0x1813434a0; CQToolBlockUI and
  UpdateTool 0x18026dc40; CQStatusWidget 0x181308730 / 0x181308910 with its style table 0x1821ff040. MESH.md §5
  corrections: the overlay path translates by (0, 0, 16) (not a scale), the sphere's band angle accumulates, polyMake's
  float order, the quad's plane choice. Ghidra (ReVa :8081) on hammer.dll 20261112.
- 2026-12-03 Block Tool inferred details closed (docs/re/BLOCK_TOOL.md §2, §5.1, §5.2; WORKPLANE.md §3.2): the
  render-mode pipeline table 0x181440eb0 keys named by hashing tools_wireframe's names with MakeStringToken
  0x18009d960 (lower-case MurmurHash2, seed 0x31415926): flag 0x80 = attribute PatternType; the tools_wireframe pixel
  program (core shaders_vulkan, zstd with materialsystem2.dll's dictionary, SPIR-V via spirv-cross) discards where
  the pixel distance to the segment's first point (vertex 0x181415c40's third vec3) mod 2p > p, p = 16 (type 1) or 3
  (type 2). Tool text: FUN_18143f7a0 → CTextSceneObject → TextLayout_001 (materialsystem2 CTextLayout vf15 / vf18):
  the 3 / 3 alignment fields are read only with a screen rect; text is left-aligned and vertically centred on its
  point. CPolyVertexSelectionSet / CPolyEdgeSelectionSet::vf7 (0x180911f60 / 0x180919e80) match the face set (clear,
  add all; edge collector 0x180913570). DmFileId: 0x1805c9750 = SetFileId (depth 3), id = root +0x58 (0x180885d20).
  FrameFromHit IsA order mesh / entity / locator, else 0 with the block tool's axes uninitialised. Ghidra (ReVa :8081)
  on hammer.dll 20261112; materialsystem2 20261124 disassembled with disasm.py.
- 2026-12-03 Repeat Command, Shift+G (docs/re/REPEAT_COMMAND.md):
  - The Command History and its five IHammerCommand kinds: AddCommand 0x18014a700 (100 deep), RepeatCommand
    0x180148c80, and the bound-command listener 0x18014aa60. The listener records at phases 0 / 5 with
    descriptor flags bit 0 and runs off InvokeCommand 0x18130d840's callback test.
  - Bind-target id replay: 0x18130f800 / 0x18130f890. A tool command replays only while its tool is active.
  - UpdateEditMenu 0x1801d0d30 names the NEWEST repeatable entry (corrects UI.md).
  - Paste Special 0x180139c00, and the selection-mode handler 0x180138f70 with conversion kinds and
    CmdCb6(session, 0).
  - The 0x110-byte gizmo transform record: fields and flags, helper vf46 flags, the texture-lock mask
    0x18011c9c0.
  - CToolSelection / CBaseMeshSelectionTool listener vf2 (0x1803a7cb0 / 0x1800b3640), the typed-value merge
    0x1803a7f90, and both gizmo commands' Execute (0x180396fe0 needs CToolSelection's set +0xf8: vf21 0x1800cd4f0 /
    vf23 0x18039b470; 0x1800b0fa0 runs on the tool's own set +0x230).
  - CMapMesh vf26 0x1809a28e0 branches. AddCommand's five call sites.
  - Unported hookups listed (§8).
  - Ghidra (ReVa :8081) on hammer.dll 20261112; addresses mapped to 20261124 in §9.
- 2026-12-03 Command History pane (docs/re/COMMAND_HISTORY.md):
  - CQCommandHistoryDockWidget 0x1801cc700, build 0x1801b3a50, refresh 0x1801b3fe0, slots (qt_metacall 0x180076850):
    repeat once / multiple in one undo group "Repeat commands" with no vf3 (not repeatable) test, delete 0x18014a7b0,
    clear 0x18014a610, selection-changed enables; selected rows 0x1801b4250; context menu vf31 0x1801b4500;
    EventCommandHistoryChanged_t 0x1801552e0 and the session re-subscribe 0x1801b3f60 / 0x1801b3800; session +0x100
    only ever 0 (byte scan). Undo helpers FUN_18086e570 / 0x18152b630 / 0x18152b5e0 (depth 8, outermost opens).
  - toolframework2: app font 0x18052a700 (8.25 pt unless the switch hashed 0xf57528b6, name not found), palette
    0x18052c5b0 / 0x18052c240 (qtabbedstyle_colors.vsc), CQSource2Style 0x1805a68c0 / 0x1805a6de0, QT_QPA_PLATFORM
    "windows:nowmpointer". tools/re/qt_font.py reads GDI's MS Shell Dlg 2 11 px metrics.
  - Everything Qt draws or decides read from qtbase v5.15.2 (spin box, tool bar layout and extension, item view
    selection / keys / scrolling, item delegate, focus rect, generatedIconPixmap).
  - Ghidra (ReVa :8081) on hammer.dll 20261112; three helpers moved −0x10 in 20261124 (§10).
- 2026-12-04 Ten [I] items closed (editor first), Ghidra (ReVa :8081) on hammer.dll 20261112 unless noted:
  - Workplane marker glyph: primitive 0x181419bd0 id 1 = render-context model table (+0x2b8, 0x181446b00) entry 1,
    filled by 0x18006d2e0 (0 axis_helper_thick.vmdl, 1 camera.vmdl); CMapSavedCamera vf2 0x180a62050 draws it too.
  - FrameFromHit 0x1803ca930 entity ties go to the later axis (U > L > F); mesh branch 0x1803ca550 keeps the
    first equally near half-edge head from FUN_1803344d0's order (from the face's first half-edge).
  - selectionRoot / vf94 captures; CMapDeformer +0x4b0 = IMapEditScope (+0x498) state, set by vf5 0x1809dbc60,
    cleared at 0x1809dbd41 (20261124 bytes).
  - CMapMeshBase ctor 0x1808ff430 writes smoothingAngle 40.0f at +0x3bb0.
  - GetMaterialTextureSizes 0x1808c6200: world mapping size (FUN_1809eaf30 / FUN_1809eae00) / DefaultTextureScale;
    FUN_18097c300 = 128 / scale; CMaterial2 vf 0xb0 / 0xa8 (materialsystem2 0x18000b700 / 0x18000b660).
  - GameDefaultFarZ: GetInt default -1 → +0x9e4 (getter 0x18097c340); base CS2 gameinfo.gi has none.
  - "FindEntityByClass" 0x1808862e0 searches FGD global() groups (LoadFGDFile 0x1806ad470, gamedata +0xa8/+0xb0).
  - CQHotkeyTable add-row 0x18133de60 → 0x18130ea60 first bind record in +0x38 list (ParseBindingsKV3 0x18130ff50
    appends in file order), 0x1813436e0 chord text; no row when unbound; "[%s+%s]" suffix; key colour (225,145,60).
  - Unwrap Finish 0x1803315d0 remaps from the UV minimum on every path (FUN_180d37f00), so the Quads W constant
    cancels.
- 2026-12-04 (later) Follow-ups found while checking the ten in headless Edge:
  - CMapEntity::CreateHelpers 0x1808991d0 (20261124 bytes): the default ±8 box guard is `!anyVf160 &&
    [vf 0x4f8() + 0x680] == 3 && vf 0x888()`; CMapEntity vtable 0x18175bd00 slot 273 = 0x180089680 `mov al, 1`, so
    solid entities get the box as well. +0x680 there is the helper-creation mode, not the class type
    (class type = [+0x550] + 0xc, CMapEntity::vf219 0x1808989a0).
  - CQHotkeyTable ctor 0x18133dcc0: NoFocus, NoSelection, no signal connected, so rows are not clickable;
    CQToolWorkplaneUI 0x1802b39b0: setFixedHeight 0x104, key column 0x5a, inside vf14 0x1803c9c70's
    "Workplane Tool" QGroupBox.
  - Solid-entity origin box (viewport): createsAlignedBox = size() or no vf 0x160-true helper; boxless solid
    entities draw/pick no origin box (cache_zoo post_processing_volume 30932: Meshes → mesh 30933 at its origin).
  - Verification record for the ten (headless Edge = cache_zoo on an own dev server via tools/edge/edge-slot.mjs):
    1 marker camera glyph: screenshot with / without reorientCamera. 2 FrameFromHit ties: surface-pick tests.
    3 selectionRoot (click + region): 4 tests + Edge picks (Objects → entity, Meshes → mesh, Groups → group).
    4 viewport texture sizes (128/scale, world mapping): tests. 5 vmap writer UV fallback 1024: vmap test.
    6 far Z through FGD global() groups: tests. 7 hotkey key text (first binding, [%s+%s], no row): Edge rows.
    8 CQHotkeyTable widget (colour, font, 20 px, fixed heights / key widths, no row click): Edge, 3 tables.
    9 default ±8 box for solid entities in bounds (vf 0x888): tests. 10 solid-entity origin box: test + Edge.
    Evidence only (code already matched): smoothingAngle 40, GameDefaultFarZ -1, Unwrap Quads W constant.
- 2026-12-04 (last) Origin boxes and icon picking; UI checks against Valve data:
  - CIconHelper hit test 0x1807d8290 → 0x1807d74e0 (camera-facing square of side g_flUniformPointSize, helper
    +0xb4; SetMaterialByName fallback 1.0 for a missing / <= 0 value). Point entities draw no origin box when
    CreateHelpers makes none and their vf 0x160-true helpers are drawn (icons, models); a drawn box is the size() box.
  - Texture sizes vs Hammer's own texcoords in cache_zoo.vmap: 2778 of 2798 face axes on WorldMapping materials
    give the same texture width (texW = Δdot(p, U) / su / Δu); the other 20 are hand-unwrapped faces.
  - Headless Edge: far Z 3000 from env_gradient_fog farz through its gradient_fog global group, back to 25000 at
    -1; status bar bounds of post_processing_volume 30932 = its mesh only (' 22w 22l 16h @(1025 -353 8)');
    Pick Workplane From Surface near a face corner → origin that corner, X to the next loop vertex, Y = n × X.
  - Headless Edge: a world mesh tied to a new trigger_multiple (Tie to Entity) shows ' 587w 16l 177h @(3329 -1375 81)'
    in the status bar: the mesh (579w 4l 169h) plus the default ±8 box, as CreateHelpers (vf 0x888 true) makes it.
  - Headless Edge with thumbsrv up: env_player_visibility's sprite draws at g_flUniformPointSize 16 with no origin
    box and picks at centre / inside the edge, not outside.
- 2026-12-04 Model thumbnail lighting (docs/re/THUMBNAIL_LIGHTING.md, ASSETBROWSER.md §4.2):
  - Probe volume: env_light_probe_volume_47 (40x40x240 BC6H, faces +x +y +z -x -y -z along z, linear, "None"
    algorithm at scenesystem 0x18019cd40); colour x brightness from client.dll 0x18021a1d0 / defaults 0x18022d980;
    PerViewLightProbeVolumeConstantBuffer_t record layout from SPIR-V; record writer (+0x130..) not found [I].
  - PerViewLightingConstantBufferGpu_t offsets for the probe combo: cluster headers 0x130/0x140/0x150, tile 0x160,
    slices 0x170, _m15.y mip scale 0x184, envmap records 0x190 (0x90), probe boxes 0x4990 (0x60), sun 0x7990/0x79a0.
  - AddEnvironmentMapsForView lambda (vtable 0x1805fdb90, _Do_call 0x1801c9f70): CEnvMapSceneObject fields copied
    into view +0xe3e8 via 0x1801c78e0; GPU record writer not followed [O].
  - VTEX_EXTRA_DATA_CUBEMAP_RADIANCE_SH layout in vtex_c (array header, 27 floats); _m7 from it [I: no SH constants
    in scenesystem / worldrenderer; Rec.709 luma users 0x18008ce05 (light colour normalisation), 0x18015e650,
    0x1801a9ebd, 0x1801b02dc (not examined)].
  - csgo_vertexlitgeneric quality-0: fallback-cubemap reflection, block layout (_m9 = 0x180).
  - Browser: three 0.187 uploads only mip 0 of DataArrayTexture (cube arrays black above lod 0); worker draws need
    own shadow-atlas / cookie textures. Results: sign 227 vs Hammer 234, tokens (167,143,89) vs (159,145,107).
- 2026-12-04 Fog helpers (docs/re/HELPERS_LIGHTS.md §2.10, SELECTION.md noOriginBox):
  - CCubemapFogHelper (vtable 0x181deafc0, ctor 0x1800f8380) and CGradientFogHelper (0x181df1f98, factory
    0x18011f380) are CBaseHelper (0x18175f148, ctor 0x18081f5e0) with one main slot each overridden (0x218 =
    0x1800f8400 / 0x78 = 0x18011f4e0). vf2 is CBaseHelper's `ret 0`: they draw nothing. The +0x18 sub-object
    writes GradientFogParams/2/3 / GradientFogTexture (Sky* variants) and CubemapFogTexture render attributes.
  - Hit test (sub-object +8) vf0 0x180820cf0 → renderable +0x30 0x181420b90, which hits only scene objects in its
    table (+0x50/+0x58). The fog helpers add none, so they never hit; both entities pick through their iconsprite.
    vf 0x160 true: no default ±8 box.
  - Headless Edge, cache_zoo: env_cubemap_fog 30938 / env_gradient_fog 30939 have no box. They pick at the sprite
    plane (200.0 from 200 units) and inside its edge, and miss 40 units off.
- 2026-12-04 CLightHelper / light_environment (docs/re/HELPERS_LIGHTS.md §2.11, SELECTION.md noOriginBox). ReVa
  was down: reversed from hammer_20261124.dll with tools/re rtti_vtable.py / hdis.py --end:
  - Vtables 0x18174f990 (main) / 0x18174fbd0 (IHitTestable, +8, all CBaseHelper). Own slots vf2 0x1807dde50,
    0x18 0x1807db1a0 (sky lookup), 0x78 0x1807ddaf0, 0x1d8 0x1807dc860, 0x1e8 0x1807deb10, 0x230 0x1807deaf0.
  - Description 0x1807dcab0 type: omni / capsule 1, spot 3, directional / light_environment 2, ortho 4.
  - vf2 pass 1 (0x1807de180): 0x1807dacd0 makes a CLightSceneObjectContainer per path (0x180a344e0, vtable
    0x1817a6e58, scene light +0x68) and adds it to the context list (0x18140eb80 → ctx+0x78 → 0x1814470c0,
    list +0xa0); light attributes written by token. Other passes (0x1807dde60): "Truncation Error / Ideal Range"
    text, only for types 1 / 3, selected, setting *(0x1824c58f8)+0x58.
  - Hit test 0x180820cf0 → 0x181420b90 → 0x1814478a0 calls vf0 of each list entry; the container's vf0 is
    0x180070df0 (`ret 0`), so CLightHelper never hits. vf 0x160 true: no default ±8 box.
  - Headless Edge, cache_zoo (thumbsrv up): light_environment 30937 draws its editor model and sprites, no box,
    picks at its origin (200.0 from 200 units), misses 40 units off.
- 2026-12-04 The Sky layer's camera (docs/re/SKYBOX.md §5), scenesystem_20261124 / rendersystemdx11_20261124:
  - SetupRenderLayers 0x1800babc0 fills a CFrustum before "Sky" (0x1800bbeae): origin 0 (0x1805e4770), the view's
    angles / FOV / aspect (view +0x1c..+0x2f; the view's CFrustum is at +0x10), near 1 / far 1000 / ortho −1, −1
    (0x180601050), window (−1, −1, 1, 1) at +0x170 (0x180600ae0). FUN_1804a9a10 → FUN_1804a94d0 →
    FUN_1804a9000 builds a [0, 1] projection (z row f/(n−f), nf/(n−f)); the far = ∞ copy × 0x1805acd60
    (z' = w − z) is the reverse-Z one.
  - CSceneLayer vf4 0x1800c72a0 copies 0x420 bytes to layer +0x8b0 ("Frustum Override Count" in 0x1800c8490).
    FUN_1800e9750 (from 0x1801004c0, buffer at layer +0x8c0) uses it in place of view +0x10; 0x1800e8e40 writes
    g_flNearPlane 0x178 = 1, g_flFarPlane 0x17c = 1000, g_vCameraPositionWs 0x1a0 = 0, projection +0x208.
  - Reverse depth: CSceneSystem +0x2a50 = RenderDevice003 vf 0x540 (CRenderDeviceDx11 0x180039400 → +8), set in
    vf 0x7d8 0x18003af90 from GetGameInfoBool("RenderSystem/UseReverseDepth", default Use32BitDepthBuffer, default
    0). CS2's gameinfo.gi sets neither, so depth is plain [0, 1], cleared to 1.0 (+0x1688, 0x1803fceb4).
  - Result: the sky box spans ±500.5 around its own camera, so its depth sits at 0.999–0.99985. Against the view
    (near 10, far 25000) it covers world surfaces past ~7150 units straight at a box face (~18050 toward a corner).
    Seen in headless Edge on cache_zoo from 3000 / 6000 / 14000 units.
- 2026-12-04 Lit-view fog (docs/re/LIGHTS.md §12), hammer_20261124 / client_20261124 (own ReVa on the hammer
  project; client.dll not auto-analysed, functions found from the exception table and decompiled at their starts):
  - Gates in CMapView::SetupRenderLayers 0x180173d60: gradient FUN_180177db0 / cubemap FUN_18017e800 on view type
    +0x84, render mode +0x88 (≥ 3, ≠ 5) and the Fog byte +0xca (PaneContainer ToggleFog, handler 0x1801edfe0; ctor
    writes 0x01010101 at +0xc8). Entities: 0x1808862e0(world, "gradient_fog") = FGD global group (csgo.fgd
    `global( gradient_fog )`); FUN_1808842a0 = first selected env_cubemap_fog, else first with StartDisabled 0.
  - Keyvalue reads and defaults from CGradientFogHelper 0x18011f600 and CCubemapFogHelper 0x1800f8400 (sources 0 / 1
    / 2, sky entity FUN_18092b8c0, exposure biases, AngleMatrix transform 0x180c01500). Attribute tokens by
    MurmurHash2(lower, 0x31415926): 0x74a6158f, 0xd0dd9453, 0xa54c33b2, 0xdd89c81b, 0xb197bf5f, 0x30e7184f, flags
    0x6e0fad7e / 0x765c7d3c.
  - Client writer 0x181202c70 (PerViewConstantBufferCsgo_t, 0x290 bytes): gradient fill 0x18121c7a0 → 0x170..0x1ac,
    cubemap fill 0x18121bca0 → 0x1b0..0x22c (matrix transposed by 0x1817491f0, lod = log2(width) − 3), flags 0x04 /
    0x08, cube bindless index at 0x48 (FUN_181209bd0; default well-known 7). Formulas and off values in §12.
  - Programs: csgo_complex reads the cube through the +0x48 index; csgo_environment-style programs declare it by
    name, `g_tFogCubeTexture`, in the same block (found when the browser left that name unbound and the fog
    sampled black).
  - Headless Edge, train_zoo, All Lighting: buffer words match; forced red gradient and forced sky-cube fog visible
    with distance; Fog off restores the frame. No Hammer reference render compared.
- 2026-12-04 Cubemap fog curves, the missing cube, unlit maps (docs/re/LIGHTS.md §12), hammer 20261112 in Ghidra
  (the helper and FUN_18017e800 are the same bytes as 20261124 but for rip offsets), client / scenesystem /
  rendersystemdx11 20261124:
  - CCubemapFogHelper 0x1800f8400: `cubemapfogdistancetype` 1 / `cubemapfogheighttype` 2 take the x range of the
    curve keys. FUN_1800f9210 does LoadKV3, then LoadKV3Text_NoHeader, into a CPiecewiseCurve (FUN_180c11ac0:
    m_spline {x, y, m_flSlopeIncoming, m_flSlopeOutgoing}, m_tangents, m_vDomainMins/Maxs). FUN_180c118f0 cuts
    both arrays to the shorter one and makes x increase by at least 0.0001f. FUN_180c11a30 is the default
    ((0,0),(1,1)) for an empty key or a parse failure. FUN_180c119c0 gives the first / last key x, or (0, 1) with
    no keys. The baked 2048 × 1 curve textures (FUN_1800f8fd0) and 0xa54c33b2.yzw / 0x3cb1d913 / 0xa227d91a /
    0x96f5cad7 reach no reader. A byte search of the client / scenesystem / rendersystem / materialsystem DLLs
    finds only the writers; client.dll's fill writes 0x220 = (brightness, 0, 0, 0); the programs' GLSL samples no
    curve.
  - Texture name: FUN_18139f930 / FUN_18139ebd0 take the extension, lower case, cut at '_'; it must be 'vtex'.
  - A missing cube: rendersystemdx11 CTextureManagerDx11::GetResourceView 0x1800187c0 returns the error texture of
    the wanted dimension (+0x6a0 + dim × 8). FUN_18006b010 makes those: 32² RGBA8 magenta 0xffff00ff / black
    0xff000000 checker, (x ^ y ^ z) & 4, cube faces = layers 0..5. The width query FUN_180074860 falls back to the
    2D error texture (+0x6a8), 32 wide. Found by scanning for writers of +0x6a8 (capstone) and from the strings
    "returning error texture" and "Falling back to error texture". `fallback*.vtex` (FUN_18006b2e0) are the
    streaming placeholders.
  - Unlit maps: the ToolsVis programs (S_MODE_TOOLS_VIS=1, from thumbsrv /shader) run the fog block, then
    overwrite the colour for ToolsVisMode ≠ 0. Exception: csgo_unlitgeneric (fog kept). FUN_180177db0's second
    call writes SkyGradientFog* (the sky's fog, open).
- 2026-12-04 Fog: the sky's gradient fog, scenesystem vf 0x4b0, scenesystem's cubemap-fog copy (docs/re/LIGHTS.md §12),
  hammer 20261112 / client, scenesystem 20261124 in Ghidra (reva_serve :8081), byte searches with pefile / capstone
  - FUN_180177db0's second call: rendersky's gate (type 5, or type 3 with Draw Skybox +0xcb outside GPU mode 9 /
    sub-mode 2); doc+0x6b8 = CExternalMap list, FUN_180a26020 = first type 1 (skybox_map helper → skybox_reference
    targetMapName; Skybox3dInMainView game setting off in CS2); 0x18011f600(…, 1) writes SkyGradientFogParams /2 /3
    / Texture (0x0685674b, 0x3a8e0763, 0xab3df747, 0x0815eb76) and the same flag 0x6e0fad7e. client.dll reads the Sky
    names only in the 3D-skybox layer FUN_1811d21a0 (copies them over GradientFog*, scales by the sky scale, offsets
    the heights); the main fill 0x18121c7a0 reads missing GradientFogParams* as (0,0,0,0): sky fog alone → flag 1 and
    NaN / +inf words. Ported in cs2-hammer-browser (viewGradientFog), checked in headless Edge.
  - scenesystem vf 0x4b0 (vtable 0x1805f17c0) = +0x2a4c = GetGameInfoBool("SceneSystem/CubemapFog"), "1" in CS2.
  - FUN_180036370 copies the cubemap attributes for fog culling (CPU 0x1800f0460, GPU attributes 0x18003db20), active
    only for finite 0x3cb1d913.y/.z; Hammer leaves them +inf (CMapView ctor 0x18016d3b0, view +0x1a48/+0x1a4c), the
    helper writes only blend mode / coordinate space bytes → Hammer never fog-culls.
- 2026-12-05 Ten inferred items settled. Sources: hammer / tier0 20261112, Ghidra (reva_serve :8081), capstone, unicorn emulation (`tools/re/emu_call.py`).
  - Bake AO (docs/re/PAINT.md):
    - CToolPaintingSettings defaults 0x180347d40;
    - the raytrace environment 0x180d3b2d0 / 0x181397a90, with flags 0x8070 and the mapbuilder visblocker / nodraw / blocklight attributes;
    - the solver 0x180d3a7c0 in float32;
    - the ground plane, including its bit-pattern quirk.
  - Paint elements, FUN_180d046f0: a subdivided corner is (2^(l−1)+1)² grid elements. vf12 / vf14 / vf15 and the bound subdivision stream.
  - Texture Projection (UI.md): +0x308 / +0x30c are never written; the 0x328-byte g_pMemAlloc block is not zeroed.
  - Brush noise, bit-exact:
    - fbm3 FUN_180c05100 and noise3 FUN_180c07c00: Perlin-style gradient noise with hash constants 1285434705 / 461845907 / 78818869;
    - its corner and weight tables are .bss, filled by the static initializers 0x180058b20..0x180058c60;
    - checked against the binary run under unicorn.
  - Pen pressure: CQInputBindManager+0x14c tablet state.
    - eventFilter 0x1813134f0 sends QEvent 87 / 92 / 93 to 0x181314b30;
    - FUN_181314b10 returns the pressure while active, else 1.0.
  - Brush scale: FUN_1806b79f0 → 0x1806b95d0 = unitsPerPx · clamp(px, 10, 400), with px = hammer_gizmo_axis_length.
  - Auto Vis Groups "Select %1 Active Objects": node+0x371 (FUN_180866ba0). Cmd_SelectObjectsInGroup records "Select Objects".
  - Default sequence 0x1810a9e20:
    - the ConVar model_default_preview_sequence_name (0x18265bb50, default "") wins first;
    - the lost compare string is "idle" (0x1819f76c8).
  - preview_animation_priority: KV3 GetInt default 0 and the 0x180097eb0 type conversion; tier0 V_StringToInt32 with flags 0x200 run under unicorn.
- 2026-12-05 Two of the ten items closed fully. Sources: hammer / tier0 20261112, capstone, unicorn (`tools/re/kv3_text_emu.py`).
  - FGD metadata types (docs/re/MAP_PARTICLES_ANIMATION.md "Model animation"). The parser loads `{ }` blocks with tier0 LoadKV3Text_NoHeader (calls at 0x1806a857d / 0x1806ae5f0). Run under unicorn, the loader types unquoted words like this:
    - true / false / null in any case are bool / null;
    - inf, -inf, nan in any case are doubles (not -nan or infinity);
    - only digits, `+ - . e E` make a number; any other word fails the load;
    - an optional sign plus digits is an int64, clamped below; above the int64 range it is a uint64 of subtype 0x17, clamped to 2^64 − 1;
    - any other number is a double, which must parse whole.
    GetInt gives a uint64 from text its low 32 bits (the 0x1b-subtype → 0 case never arises from text).
  - Height Offset arrow (docs/re/PAINT.md §1):
    - cylinder 0x181414700: side quads with lagging per-face shade (each vertex takes the previous face's or its own face's colour); caps shaded ±axis;
    - cone 0x181413f60: flat sides (ring in the cap colour, apex in the side colour), base cap shaded;
    - basis 0x180bf5770; face normal 0x18141e3e0 = cross(v2 − v0, v1 − v0);
    - render-mode flags → shader combos by MakeStringToken hash (state builder 0x181440ce0, states 0x181440eb0): 4 D_SHADED, 8 D_NO_CULLING, 0x10 D_NO_ZTEST, 0x20 D_DEPTH_BIAS, 0x40 token 0x0f870c38. Mode 0xb (flags 0) is depth-tested and culled. This corrects CLIPPER.md's "bit 2 translucent".
- 2026-12-05 Texture Projection Tool (CToolTextureProjection, tool 9) reversed whole (docs/re/TEXTURE_PROJECTION.md, UI.md). Sources: hammer / tier0 20261112, Ghidra decompiles (ReVa :8081 through `reva_call.py`), capstone, unicorn (`tools/re/emu_call.py`'s loader and call).
  - State and lifecycle: the ctor in CreateTools 0x180337e70, Init vf9 0x1803bbf30 (gizmo, panel, settings-changed callback = the gizmo setup 0x1803bcb60, misnamed CmdPress_ToggleSnapping), Activate 0x1803bc4c0, Deactivate vf23, preview 0x1803bc740, apply 0x1803bca20 (undo "Texture Projection"), cancel 0x1803bc8e0, TakeWorkplane / TakeSelectionSpace, the gizmo listener 0x1803bcdc0 / 0x1803bcdf0 / 0x1803bce80; +0x110 is CGizmoBasedTool's gizmo-enabled byte (base ctor 1, vf56 SetGizmoEnabled).
  - ConvertFrom kind 1 into faces (vf29 0x18091cc80, FindFacesConnectedToVertices / Edges with the swap-remove 0x180ca3af0) and the selection sets' vf47 point.
  - Auto-fit 0x180a697b0, apply 0x180a6a960 → InitializeTextureUVs 0x1808de760 (the texture size is the first listed face's material), op init 0x180b656a0, CTextureProjectOpPlane::vf0 0x180b64fd0, CTextureProjectOpCylinder::vf0 0x180b64950, AngleDiff 0x180bf4da0, ConcatTransforms 0x180bf88a0, MatrixInvertTR 0x180bfa9b0, the SIMD point transform 0x180bfcfe0.
  - Bit-exact checks under unicorn: both op vf0s with 0x180ccaf60 hooked to return given frame-space points, GetDefaultTextureScale 0x18097c320 hooked to 0.125 and the V_fmodf / V_atan2f IAT slots (0x18169d1e0 / 0x18169d710) pointed at Python stubs: 141 of 141 UVs identical to the port; ConcatTransforms / MatrixInvertTR on 200 matrix pairs identical; tier0 V_atan2f 0x180007f10 (static CRT atan2f in double) on 30 000 float pairs identical to fround(Math.atan2).
  - CQToolTextureProjectionUI: build 0x1802aecb0, refresh 0x1802aff40 (only from the build and the slots), slots 0x1802b04f0 and the rest; CQVector3Editor 0x1802b0690 forwards only the CQSmartLineEdit scrub's signal 3, so typed Size / Offset values apply at the next middle-button scrub; the scrub speed (vf16 0x181342de0) uses the widget width x2 − x1 + 1.
  - Render vf2 0x1803bc3e0: plane rectangle 0x180b65430 (magenta), cylinder circles 0x180b65190 (white, 32 segments), in the context's base mode (CMapView GetRenderFlags 3 / 0x1b, table 0x181a3e230: depth-tested, opaque).
  - Ported in cs2-hammer-browser `web/src/features/texture-projection/`, checked in the app on its own dev server.
- 2026-12-05 Tool overlays and post-processing (docs/re/BUILD_TONEMAP_MISC.md §2.7). Sources: client.dll 20261124 (capstone, pdata function ranges), core shaders_vulkan_dir.vpk `tools_wireframe` (thumbsrv `--shader-src`, SPIR-V → GLSL).
  - CRenderingPipelineCsgo::AddLayersToView 0x1811dd410 adds Tools_Opaque, Tools_PreTranslucent, ToolsUtil Opaque/Translucent and Tools_Translucent with intermediate_color_rt / intermediate_depth_rt as their targets, like the forward layers. Pipeline 0x1811ec180 then post-processes that target (Histogram, Bloom, PostProcessing, "After PostProcess -> Output"). So Hammer's tool geometry is tonemapped with the world.
  - The render context's materials (vertex_color_solid / _translucent, wireframe_vertex_color(_translucent)) use tools_wireframe.vfx. It linearises the vertex colour and tint and writes them unchanged.
- 2026-12-05 Align Cylinder's texture size settled [D] (docs/re/TEXTURE_PROJECTION.md §9, UI.md, MESH.md port notes). 20261112 0x180a6ac50 builds CRemapCylinderAroundZ (vtable 0x1817b3110, vf0 0x180a68fe0; found by its lea of the vtable at 0x180a6ac86) and calls 0x1809b4ef0 → InitializeTextureUVs 0x1808de760, which indexes GetMaterialTextureSizes by the material of the first face in the list (its material index is read for face 0 only). cs2-hammer-browser's port already used the first selected face's material; its [I] tag is now [D].
- 2026-12-05 Five inferred items settled (sources: hammer.dll 20261112, Ghidra decompiles through `reva_call.py` on :8081, capstone).
  - Entity eyedroppers (ENTITY_UI.md): SetTargetnameByEntity 0x180211440 / SetParameterNameByEntity 0x180211730 write vf 0x7e0 (`targetname`); CToolPickEntity with class filter CMapEntityIONode walks up the parents (FUN_1803653d0), skips the world and classes without `targetname`; an unnamed pick asks for a name (FUN_180365960, `(Entity Picker) Assign entity name`).
  - Object pivot (WORKPLANE.md §7): CObjectSelectionSet vf58 0x1809336d0 carries +0xc0 by M unless the flags have 0x50; vf38 0x180935500 re-derives it on a selection change.
  - Selection sets (SELECTION.md §8.5): ModifyItems vf31 of all four set types ignores a source of another type hash (vf 0x250). Alt+H (0x1803a5dc0) is the configuration command family, arg → mask table 0x181763ab0.
  - CSphereHelper (HELPERS_LIGHTS.md §2.2, ENTITIES.md §10.4): positional colour defaults to white, singleSelect = FUN_180820170, the fade sphere uses the selected colour at half alpha.
  - CPointHelper (HELPERS_LIGHTS.md §2.5, ENTITIES.md §10.3): marker and line in the FGD colour unless a handle is active (+0xc4, FUN_1800c5370) or +0xc0 == 0; line in every state; hideifzero only for vecline_local.
  - Ported in cs2-hammer-browser (pick-target.ts, entity-pick.ts, pivot-store.ts, helper-shapes.ts), unit-tested.
  - Follow-up: CTextHelper factory 0x1802c3ef0 passes text_local as +0xf9, so hideifzero hides only text_local labels; the helper line batch now draws the render context's alpha (sphere fade 0x7f, point helpers 0x80 unselected); requires_breakable_model checked for point helpers. Verified in headless Edge on a private dev server (cs2-hammer-browser 930c309).
  - CSphereHelper originKey settled (key = arg two past it; vf15 raw vector → +0xd0 centre, FLT_MAX → origin); fade alpha, originKey and the breakable redraw checked in headless Edge (cs2-hammer-browser 87d70db).
- 2026-12-05 CSphereHelper 2D view and CPointHelper handles [D] (HELPERS_LIGHTS.md §2.2 / §2.5, ENTITIES.md §10.3 / §10.4; hammer.dll 20261112).
  - vf2 0x1807f80c0 hands a 2D view (0x18141e220) to vf71 0x1807f8290 past its gate: a 32-segment circle (0x181413be0) in the camera's right/up plane at the origin, fade circle (fade > 0) in the same colour; when selected four white 0x181415920 points (size 4.0) at ∓right·r, ±up·r.
  - Radius hit test (sub-object vf0 0x1807f86b0, ortho only): (s.x, s.y − d) within 6 px, then the other three within 4 px, d = (int)|screen(origin + right·r).x − s.x|. CSphereManipulator (0x1802bdb40; LMouse Drag): "Modify Radius"; tick 0x1802bdda0 snaps the cursor point with CWorkPlane::SnapPointToGrid (grid size, no toggle), radius = |p − o|, 0x1807f8620 rintf + "%g".
  - CPointManipulator: vf13 0x18019eb10 hover → helper +0xc0; SelectPoint (LMouse, 0x18019ea00) → FUN_1800c5370 → +0xc4 and the helper's gizmo (world axes); vf16 → −1. Gizmo listener 0x1800c5cb0 "Transform point", ticks → vf73 0x18019e620 ("%g %g %g", entity space for vecline_local).
  - Ported in cs2-hammer-browser fa9ab90 (sphere-helper.ts, SphereRadiusHandles.tsx, point-handle.ts, PointHandles.tsx) and checked in headless Edge on a private dev server.
- 2026-12-05 Displacement tool (13) open items settled [D] (docs/re/DISPLACEMENT_TERRAIN.md "Open items"; hammer.dll 20261112, Ghidra decompiles through `reva_call.py` on :8081, capstone for the render-context ctor stores).
  - Flood FUN_1808d40e0: the start face enters the visited RB tree as {handle, local_6a8 = 0}; FUN_1800c12d0 copies 24 bytes into the 0x28-byte node (key +0x10, value +0x20) and the distance list reads +0x20, so its distance is 0.
  - Mesh pick FUN_1802eb040: FUN_180860620(world, FUN_18087f050 (append only), list, "CMapMesh", 4) recursive; flag 4 skips nodes with instance-target referrers (0x180864c00(n, 0) ≥ 1) and their subtrees; only those meshes join the trace; FUN_181429f90 std::sorts hits ascending by hit+0x14.
  - Move+Reverse fallback axis FUN_181422400 = camera up (SELECTION.md §8). FUN_1814a7130(camera, p): perspective only (+0x918 ≠ −1), d = min(|camPos − p|, 1e5) into +0xd50 (orbit distance) and +0xd54 (wheel dolly step), then FUN_181422f90(cam, 1.0).
  - Arrow render mode: nothing pushed; the CToolRenderContext ctor FUN_18140e900 sets the base +0x264 from the view host's vf 0x10 (CMapView GetRenderFlags, 0x1b in 3D: flags 0); PushRenderMode 0x18141e850 keeps depth at +0x260, modes at +0x264[], at most 7.
  - Ported in cs2-hammer-browser fb44e85 (disp-hover.ts pickMesh, DisplacementOverlay.tsx cone via coneTris), earlier 9ec54b4 (per-frame brush size, 16 px ring dashes, highlight); checked in the app on a private dev server.
- 2026-12-06 The Polygon Tool, CToolPolygon (tool 26; docs/re/POLYGON_TOOL.md, names tools/re/names/manual_polygon.json; hammer.dll 20261112, same addresses in 20261124) [D].
  - Overrides only vf0, vf5, vf29 OnFrame 0x18038da50 (Invalidate while points), vf34 0x18038da40 → ApplyPolygon(0), render 0x18038d790; no Activate / Deactivate, so a pending polygon survives tool switches; vf54 = the base SnappingEnabled (no ToggleSnapping).
  - CUndoablePolygonData embedded at tool+0xf8 (points +0x100, triangulated count +0x118, indices +0x120, flipped +0x138; vf0/1/2 0x18038e7a0/e840/e950), marked by every record ("Start New Polygon", "Add Point To Polygon", "Create Polygon"); auto work plane flag +0x148 not undoable.
  - GetPointUnderCursor 0x18038e270(view, out, bPreview): first point = PickObjectAtPoint (CMapView vf 0x70, flags 0, 1 ray); in 3D (not preview) SetWorkPlane(FromOriginAxes(hit, −l, u)) from CMapView::GetWorkPlaneAxesForView 0x1801707e0; later points on the work plane (3D) or the 2D view plane through point 0; grid snap 0x1800cfaf0 (snap helper idle).
  - 0x1801707e0 in full: u/l snapped to plane axes (0x180170be0), f = l × u (or snapped forward when |u·l| > 0.1); 3D adjust by ConVar hammer_rotate_up_dot (0x18677ac10, default 0.2, init 0x18004b1d0).
  - AddPoint 0x18038da70: Newell normal vs work-plane normal → flipped; triangulate 0x180d25020 (retry with −N, else keep the old triangles); flipped → index list reversed. ApplyPolygon 0x18038de50: CMapMesh_Create + InitializeFromPolygonGroup(points reversed when flipped, active material, alignMode 2, 0), selection untouched, default work plane back when auto; Finish → +0x68 or the selection tool. Cancel 0x18038e170.
  - Render: pass 5, fill 0x80ffffff mode 0x13, open polyline (0x1814170f0 closed 0) + rubber band in mode 4 white; CQInputBindManager +0x120 = QCursor::pos() at press (global cursor, mapped per view).
  - Input: CQInputBindManager::eventFilter 0x181313500 sends a MouseButtonDblClick (type 4) as HandleInputCode action 2 with no held state and no press of its own (Qt 5 drops the press that made the double-click, QTBUG-25831): a double-click is one AddPoint then Apply.
- 2026-12-06 The Cut tool, CToolEdgeCut (tool 17, C; docs/re/CUT_TOOL.md, MESH.md §4.32, names tools/re/names/manual_edge_cut.json; hammer.dll 20261112) [D]. ReVa went down partway; the rest from `tools/re/disasm.py`.
  - Hover 0x1803172f0: PickNoSnap 0x180318f20 (face filter from Selection only or the last point, HitTest radius 8 flags 0x68 / 0x4068, corner within 9 px, edge, face point) or PickSnap 0x18031a520 (candidates 0x18031b010: corners, edge grid crossings 0x1808af460 and midpoints 0x18031b750, face points 0x18031cdd0; AlignedSnap filter; dedup max(g/8, 1/32); nearest wins 0x18031ab60). Snapping = SnappingEnabled XOR Ctrl; the snap helper is never fed.
  - CutDirection 0x180317760 (edge: N = edge dir, B = n × N; face: B = unit(L − prev.L); vertex: true with zero outputs on a straight corner, read from the disassembly), AutoCutEnd 0x180318430, band alignment 0x180320800.
  - Loop preview 0x180316940: quad ring via EdgeAcross 0x180cbca00 (returns the full edge), Uniform Offset / Flip.
  - Apply 0x180321dd0 → ApplyCut 0x18031ed70: CutToPoint 0x1808ca9f0 with a CUtlRBTree of new edges keyed by handle index (node indices LIFO), EdgePointToVertex 0x180320080, pending tail dissolve + RemoveColinearVertex 5°, ops ended last first; SelectResult 0x18031e3c0 keeps only the last mesh's elements.
  - Bindings: CutEdge press 0x180321b70 / drag nullsub / release 0x180321ba0; Finish / Apply 0x180321eb0, Cancel 0x180321f10, PlaceCut 0x180321dc0; toggles 0x180322000..30; StartNewCut / AlignedSnap press + release 0x180321f50. CEdgeCutToolState restores points, mode, even, flip, not the selection flag. Deactivate 0x180316360 unhighlights and applies in path mode.
  - Render 0x1803207b0 pass 5 (DrawCut 0x180320ea0, DrawPoints 0x180321930), colour slots 0x14..0x1a EdgeCut*; panel CQToolEdgeCutUI 0x18027b290 / refresh 0x18027bb20.
  - Ported in cs2-hammer-browser (uncommitted at the time of logging): web/src/features/edge-cut/, lib/mesh/cut-tree.ts, lib/mesh/cut-walk.ts, viewport/hit-test.ts; checked in headless Edge on a private dev server (path cut, Enter, undo, loop cut).
- 2026-12-06 The Cut tool's open items settled (docs/re/CUT_TOOL.md status table, MESH.md §4.32.10, ENTITIES.md §10.4; hammer.dll 20261112, ReVa on :8081) [D].
  - AddEdgeToFace 0x180c8d5e0 spur branch: IsVertexSpurInFace 0x180ccf5e0 at both ends → refuse; one spur end s: D = unit(P(o) − P(s)), N = Newell; incoming half-edges into s in the face (0x1808b19a0), max D·(N × unit(P(s) − P(tail))) strict takes s's corner; then SplitFace.
  - Subdivided edges: GetEdgePolyline 0x180cc1d20 (higher-level face, twin on ties; row 0 of the a corner via 0x180d04070 + column 0 of the b corner reversed, max 34, reversed when the face runs b → a); ClosestPointOnEdgePolyline 0x180ca13f0 (outClosest, outArcT by length, outParamT by sample index, strict <); EdgeLength 0x1808f35f0; arc point 0x180ca3b10. UpdateCutPointLocal lerps the straight edge at outParamT; the "(a : b)" text uses outArcT from the tail (0x180ccb3d0 → 0x180ccb7f0).
  - Point marker: 0x181440c40 / 0x181440eb0 / 0x18143dd40 → handle_square.vmat (tools_sprite, F_PER_POINT_SIZE 1); the vertex holds 2·size and the GS emits ±invViewportSize·s·w, so the square is 2·size px.
  - HitTest 0x4000: CMapMeshBase tracer 0x1808e8c30 maps it to raytrace option 8, which 0x180d3c670 never reads (no effect). poly+4 = Newell / (|n| + eps) from 0x180d22840. listA order = heap order (not reproducible).
  - Ported in cs2-hammer-browser: features/edge-cut/cut-edge-line.ts, subdivision-frame.ts faceLine, cut-walk.ts addEdgeToFace + EditMesh.splitFaceAt, gizmo-screen.ts markerPx (Cut, Clipper, sphere handles, Paint hover).
- 2026-12-06 The Thicken tool, CToolThicken (tool 33, G), and Cmd_Thicken ("Thicken Faces") (docs/re/MESH.md §4.2 / §4.31, names tools/re/names/manual_thicken.json; hammer.dll 20261112) [D]. Ghidra decompiles through `reva_call.py` on :8081 until ReVa went down, then capstone.
  - CHammerPolyMesh::ThickenFaces 0x1808e85d0 re-read whole: islands, open-boundary skip (also with no boundary edge), From Center offset, temp mesh CopyFaces 0x1808ca450 (full copy, RemoveFace(f, 1) outside the island in handle order) → FlipAllFaces(null) → ExtrudeFaces with the per-side base-edge list (0x180cb0150 + 0x180cbd050) → MergeMesh 0x1808e0750 mapping edges and faces, 1e-6 weld (connect 0, average 1); outNewFaces holds the last island's sides only (BevelFaces resets its side list). CMapMesh::ThickenFaces 0x1809ba650 world-aligns them when t != 0.
  - Cmd_Thicken 0x180387d40: grid thickness, undo "Thicken Faces", per-mesh MarkElement, the open-edge log message.
  - CToolThicken (vtable 0x181e404d8, CToolThickenState 0x181e403b8 at +0x128): CanActivate, PreActivate (thickness grid or 0.25, lists cleared, parameter element not marked), Activate (records 0x1803bf710 / 0x1803bff60: hidden real mesh, RemoveUnmodifiedFaces / RemoveModifiedFaces clones, bbox diagonal), UpdateThickenParameters 0x1803c0830 (op+0xd0 = 1, t' = sign·max(0.01, |t|)), render (tool draw flag 1), Deactivate apply 0x1803bfb90 (saved copy thickened, new faces selected through the visibility filter), Cancel, ToggleFromCenter, setThickness, AdjustThickness's relative drag (step 0.125 doubled to the diagonal, acc += dx / width, QCursor::setPos back), state restore vf1.
  - CQToolThickenUI 0x1802b0ba0 / refresh 0x1802b1130 (range R doubling rule, slider trunc((t+R)/2R·64), bevel text precision), slots 0x180088bd0 ("Set thickness", slider, "Adjust thickness", "Toggle thicken from center").
  - Ported in cs2-hammer-browser: web/src/lib/mesh/thicken-faces.ts, web/src/features/thicken/; checked in the app on a private dev server (preview, apply, cancel, undo / redo, the command, the drag numbers).
- 2026-12-07 The edge tool's remaining operations (docs/re/MESH.md §4.33–§4.36 and the edge-tool catalogue rows, names tools/re/names/manual_edge_ops.json; hammer.dll 20261112, Ghidra through `reva_call.py` on :8081) [D].
  - SmoothEdges 0x1809b8d50 (Smooth, Ctrl+D 0x18036dff0; Connect Smooth, Alt+V, through ConnectEdges 0x1809acbb0 when a pair connected): per-edge quad plane 0x1809ac280 (Newell of the across-edges' ends; neighbour-face normals added for P1 / P2), projection, then the mean of the samples 0x1809ac830 ((3p + n0·a + n0·b)/3).
  - Radial Align (Alt+S; edge 0x18036f6f0, face 0x180388010 through the faces' boundary edges): closed connected sets only, ordered by 0x180c9b450 (twins reversed when they touch fewer faces); 0x1809b6350: corners at ≥ 0.1°, Σ prev × d normal, mean radius, 360°/n rotation, then the reference edge (the best work-plane axis) turned back.
  - Snap Edge To Edge (I) 0x18036d820, Snap Edges To Corner (Alt+L) 0x180374710 (four messages, corner = midpoint of the side lines' closest points, invert check 0x180375900, merge driver 0x180b1bd60 on one mesh), Extend (N) 0x18036e5a0 (grid distance, textures wrapped, new outer edges selected).
  - CToolEdgeArc (tool 18, Y; vtable 0x181e35558): CanActivate (all open), records with hidden originals, UpdateArcParameters 0x180313140 (subdivide head → tail 0x180312660, cubic Bézier with 4/3 h, 4/3 w clamped at −L), handles (¾ of the control vectors, 4 px), handle drag on the face plane, CBaseToolSlider's two screen sliders (rects, ±10 px hit, span / ranges / drag 0x1800d2ec0 / 0x1800d3080 / 0x1800d3250, draw 0x1800d2990), F / V power-of-two steps 2…128, apply / cancel, vf59 / vf60 undo, the cursor, CQToolEdgeArcUI 0x18027ac70 and its grid-setter quirk 0x18027b1a0.
  - Ported in cs2-hammer-browser: web/src/lib/mesh/smooth-edges.ts, radial-align.ts, snap-edges.ts, edge-arc.ts, he-queries.ts; web/src/features/mesh/edge-snap-commands.ts, radial-align-commands.ts; web/src/features/edge-arc/. The Arc tool was checked in headless Edge on a private dev server (steps, both sliders, handle drag, undo records).
  - MESH.md here also carries the 20261124 FindEdgeLoops / TrimEdgeLoopToSelection read (§4.15, from another session's pass), with its names in manual_mesh.json.
- 2026-12-08 The Fast Texture tool, CToolFastTexture (tool 27, Ctrl+G) with its popup and UV editor (docs/re/FAST_TEXTURE.md, names tools/re/names/manual_fast_texture.json; hammer.dll 20261112, Ghidra decompiles through a scratch `dec.py` on :8081 while the ReVa MCP was down) [D].
  - Activation 0x18032f170 / vf22 0x18032f5a0 (checks and messages, one island via FindFaceIslands 0x180cb4bc0, boundary edges 0x180cae930, "Begin Fast Texturing" with AssignMaterialToFaces, session ← persistent, hotspot document 0x180b273e0), Finish 0x18032fbb0 / Cancel 0x18032fc90 (snapshot restore), every edit command's record + Apply 0x180331d00.
  - Compute 0x180331190 per mode: Unwrap Square / Conforming (the chart: meshutils triangulation, the conformal least-squares solve, SquareRefine 0x180d37240 with boundary loops, corners and rectangle pins), Follow Quads, Planar (−left / −up), Use Existing (tile nearest the origin); pins 0x180330350 (largest normalized screen dx boundary edge, camera facing); post-process 0x1803315d0 (align to pins, Fit / World / Tile U / Tile V, Maintain Aspect / Repeat, inset in texels, flips).
  - PickRectangle 0x180332980 (hotspot rect 0x180b26560 with the allowRotation aspect test, inset = (int)(W·inset)), SetMappingMode 0x1803300c0, SetInset 0x180333030, grid level.
  - CQToolFastTexturePopup 0x180287cc0 / ShowAt 0x180289cc0 / Sync 0x18028a100: groups, command buttons as CQBindableActions identified by MurmurHash2(lower-case name, 0x31415926 ^ len) — Grid − = SmallerGrid, Pick Edge = BeginPickEdge (never shown checked: QToolButton with a default action does not toggle), the repeat slider never disabled (the enable goes to the edit twice), the Display combo only with > 1 preview mode, the Layer combo's tools-vis table.
  - CQUVWidget: hit test 0x18028dc40, hover 0x18028da20, drags 0x18028dea0 / df30 / dff0 / e710 with grid snap, nudge 0x18028e800, Pick Edge 0x18028ea70, anchor 0x18028f2b0, nearest edge 0x18028f830 (point–segment 0x180bf62e0 / 0x180bf6690), preview 0x18028fac0 (aspect d), paint vf27 0x18028d180 layer by layer; C2DCanvasCamera pan / wheel / mouse zoom / frame.
  - Ported in cs2-hammer-browser (uncommitted at the time of logging): web/src/lib/mesh/{utl-hash,unwrap-*,fast-texture-uvs,face-set-raw,point-segment}.ts, web/src/features/fast-texture/; checked in headless Edge on a private dev server (open, mapping, flip, inset, rect drag, wheel zoom, Pick Edge, Finish, Cancel restoring the mesh, undo descriptions). Open: the material preview render modes / layer mask (the browser shows the colour texture).
- 2026-12-08 Apply Material By Hotspot, the Shift+Alt hotspot toggles and the tile commands (docs/re/HOTSPOT.md, MESH.md face-tool row, cross-references in UI.md §face tool and OVERLAYS_NAV_DETAIL.md; names tools/re/names/manual_hotspot.json; hammer.dll 20261112, Ghidra decompiles through a scratch `dec.py` on :8081, call arguments checked in capstone disassembly) [D].
  - ToolFaceSelection/ApplyMaterialByHotspot(PerFace) 0x180381e40 → CMapMesh "ApplyMaterialByHotspot" 0x180a67350 → per material group "Apply Hotspot UVs" 0x180a683f0; op+0xd0 = 1 at the end, so the face texture parameters are fitted to the new UVs.
  - .rect parse 0x180b26d20 (RectangleSets, units of 32768, inset / rotation / tiling fields), rect scoring 0x180b26780 with its function-static texel scale, choice 0x180b261f0 (randomization, tiling slide; function statics kept across calls).
  - Face groups 0x180a6cfe0, reference edge 0x180a69d00, unwrap 0x180d2a590 with the Conforming / Square / Automatic solver 0x180d36df0 (initial projection, conformal least squares, boundary loop, rectangle pins, square refine), orient 0x180a6b840, scale 1/W, 1/H, rotate / fit / mirror, the per-channel writes.
  - UV set All: a material whose compiled asset info has UVSet1FastTextureOp / UVSet2FastTextureOp = 2 (64 / 41 base CS2 materials) gets 0x180a671d0 → CMapMesh 0x1809b4b50 → 0x1808ddfd0 on that channel (work-plane to-local doc+0xe0c, align 1), the world-mapping offsets from generator vf0 0x1808c8570, instead of the hotspot fit.
  - The five Shift+Alt toggles (ApplyMaterial / AllowRandom / PerFace / TilingMode / MappingMode), the panel group (labels "[%s]" from the binding, mirror enable rule, combos by item data, QDoubleValidator(0.0001, 10000, 4) mapping-scale edits); Next / Previous / Random Tile 0x180385850 act on CMapTileMesh only and leave an empty "Change Tiles" record on a CMapMesh.
  - Ported in cs2-hammer-browser (commit 1c12c0a): web/src/lib/hotspot/, web/src/lib/uv-unwrap/, web/src/features/hotspot/; checked in the app on a private dev server (UV set All world align, UV set 1 rect fit, trim decal rect, panel labels, scale edit, empty tile record). Open [I]: the RNG stream (Math.random), V_StringToBool, the UV2 texture flag passed to the world-mapping size, the work-plane translation's operation order.
- 2026-12-08 Fast Texture popup widget details (docs/re/FAST_TEXTURE.md §6.1): command buttons are ToolButtonTextOnly (default action with text, no icon), layout minimum width 779 so resize(735, 880) opens 779 wide, inherited sub-layout spacing (qSmartSpacing), "Layer:" top-aligned text, CQSource2Style::subControlRect 0x1805a6de0 (toolframework2 vf26) growing the combo edit field 1 px up / 2 px down (disassembly), QSlider sliderPressed only on handle / middle presses [D]. The browser port draws the popup with the app's own dialog controls.
- 2026-12-08 The hotspot port's open items settled (docs/re/HOTSPOT.md §2, §3, §5; names tools/re/names/manual_hotspot.json; hammer.dll 20261112, tier0 20261112, materialsystem2 20261124; capstone disassembly, ReVa down) [D].
  - tier0's process-wide CUniformRandomStreamImpl (0x1803cc328): GenerateRandomNumber_Locked 0x18015e2f0 = Numerical Recipes ran1 (16807 mod 2^31 − 1, 32-entry shuffle, NDIV 2^26, 40 warm-up steps), SetSeed 0x18015e8c0, RandomFloat 0x18015d360 (min(0x3f7ffffe, n·2^-31)·(hi − lo) + lo in float), RandomInt 0x18015d570 (rejection above 0x7fffffff − 2^31 mod n), static seed 0x1800057e0 / GenerateDefaultRandomSeed 0x18015d6c0 (threadId ^ _time64 ^ bits(Plat_FloatTime), hi ^ lo). Hammer reseeds only in CMapTerrainDetail::vf9 0x180beb980 and the Dota tile editor.
  - KV3 GetMemberBool 0x1813ef2a0 (string → V_StringToBool, else 0x180655840 ≠ 0) and tier0 V_StringToBool 0x1801656a0 (empty false; true/1, false/0, yes/no A–Z folded; else whole strtol base 10 ≠ 0; else default).
  - 0x180cc4160 resolves the texcoord read (requested channel if present, else UV1, else UV2); its index is the UV2 flag of 0x1809eaf30 / 0x1809eae00 → CMaterial2 vf 0xb0 (materialsystem2 0x18000b700): WorldMappingWidth2 / WorldMappingHeight2 (lower-case MurmurHash2 0x27c4d552 / 0x26342598) defaulting to the UV1 values; 0x180a683f0 writes only the requested channel. InitializeFaceTextureParameters passes its channel to the fast-texture generator 0x1808c8570 too.
  - Work-plane to-local = MatrixInverseTR 0x180c00620 ((x + y) + z per row); 0x1808ddfd0 copies M to the generator's +0x10, so +0x1c / +0x2c are M[0][3] / M[1][3].
  - Ported in cs2-hammer-browser (commit b36b7c3): web/src/lib/tier0/uniform-random.ts, web/src/lib/strtools/string-to-bool.ts, decals/decal-keys.ts materialMapping(path, uv2), hotspot-apply.ts; checked on a private dev server.
- **Wireframe overlay object layers (2026-12-10).** `docs/re/WIRE_OVERLAY.md`, note on CMapView::SetupRenderLayers
  0x180173d60 in `tools/re/names/manual_build.json`: the ToolsWireframe layers Opaque / Translucent / Reflective
  require scene-object flags (layer +0x480) IS_OPAQUE 1 / IS_TRANSLUCENT 2 / NEEDS_DYNAMIC_REFLECTION_OR_REFRACTION
  0x80000000 (scenesystem 20261124 flag printer 0x1800c7c30; the same field in scenesystem's own pipeline builder
  0x1800babc0, +0x488 the excluded flags); wireframecolor (1,1,1,1) / (0,1,0,1), depth = (+0xbc == 1) for Opaque only.
  The reflection bit comes from the materials (scenesystem 0x1800d40f0): bNeedsDynamicReflectionMap, or
  bNeedsDynamicRefractionMap (0xa8dd60ee, defaults to the reflection value) unless bDisableDynamicRefractionMap.
  csgo_tools_wireframe (thumbsrv /shader): colour = linear instance colour × PerViewConstantBuffer_t._m2 (named
  g_vWireframeColor in materialsystem2's table) unless g_flOverrideColor.w ≥ 0; slope bias −0.5, stencil func 5
  ref 1. Static world overlays draw through a layer callback (0x1800bc700), not object flags. Ported in
  cs2-hammer-browser web/src/features/wire-overlay (uncommitted there); checked in headless Edge on cache_zoo.
- **Wireframe overlay open items closed (2026-12-10).** `docs/re/WIRE_OVERLAY.md` §2–3. Draw flags: meshsystem
  20261124 0x180027160 (IntAttribute translucent → 4, else bShaderBlended → 8, else 1; overlay → `& ~5 | 0x10`;
  alphatest |2), ORed by 0x180027830 and mapped to IS_OPAQUE / IS_TRANSLUCENT by vtable slot 0xd0 = 0x180012150
  (`union & 5`); scenesystem 0x1800d5de0 for single-material objects. The layer filter is per draw (scenesystem
  0x180078170 → 0x1800d2620 / 0x180076f80): required draw bits = layer +0x4a0 | 4 (needs IS_TRANSLUCENT) or 1
  (needs IS_OPAQUE); Reflective has none, so every draw of a reflective object. Material attributes come from the
  shader's per-static-combo attribute lists: new `tools/re/shader_attrs` (VRF over shaders_vulkan_dir.vpk) +
  `compress.mjs`; only simple_water / csgo_water / csgo_water_fancy declare the reflection / refraction
  attributes. CMaterial2::GetMode (materialsystem2 0x18000b8d0) gives null without a ToolsWireframe mode (MODES
  block in the same dump). Stencil: Source 2 comparison / op enums; csgo_tools_wireframe NotEqual ref 1; only
  csgo/solidcolor writes (Replace 1); the wire layers precede ClearStencil in SetupRenderLayers.
  Own ToolsWireframe programs from the static combos' stored Rasterizer / DepthStencil descs (VRF): solidcolor
  additive One/One, LessEqual + depth write, Replace 1, colour = instance × g_vWireframeColor; simple_water constant
  blue, LessEqual, Always / DecrSat on bit 0. Back-face stencil: the only Back* state is BackStencilFunc
  `F_RENDER_BACKFACES ? 5 : 7`, so one state is exact. The csgo shaders' render state is in the Features table only.
  No shader writes stencil bit 2 (the decal test always passes). Base CS2 vmats on them: dev/glowproperty
  (solidcolor), core dev/mirrortest (simple_water); live-checked on cache_zoo.
  Last two [I] closed: scenesystem 0x1800e9750 copies the layer's 0xd8f8986e (wireframecolor, default 1,1,1,1)
  from layer +0xe0 to PerViewConstantBuffer_t +0x270 = g_vWireframeColor (csgo_tools_wireframe's SPIR-V member
  offset 0x270). Layers copy their flag masks from the view (0x180120440, view +0x3ce8..+0x3d14, setters vf
  0xf8..0x140); Hammer sets none, so the wireframe layers exclude only VIEWMODEL_LAYER (0x100). Helper materials
  (tools_wireframe / tools_sprite / tools_selection_overlay / tools_grid) have no ToolsWireframe mode; model helpers
  (generic) do and draw.
- **Mesh Projection tool (2026-12-10).** `docs/re/MESH_PROJECTION.md`, names in `tools/re/names/manual_mesh.json`.
  CToolMeshProjection (tool 34, Shift+Y; own functions 0x18033bd70–0x18033f364 and panel 0x1802906d0–0x180292060 at
  the same addresses in 20261112 and 20261124). Moves the selected vertices / edge vertices / face corners (subdivision
  grids included, displacement re-fit after) along View Direction (camera forward captured on activate and Space),
  Surface Normal (−normal), Worldspace Down (−work-plane normal) or Object Space Down (−node Z column, unnormalised)
  until they hit a map mesh: 4 rays offset by 0.0625, nearest hit, projected meshes excluded, hidden ones included,
  back faces culled unless Hit Backfaces or the material renders back faces. Surface / Normal / Start offsets, Max
  Distance 10000. Each run starts from the activation copy. Undo records Activate / Drop Projection Tool, Update
  Projection, Adjust / Set per slider, Set Direction Mode, Change Trace Backfacing. UI.md: the slider's +0x38 is the
  curve exponent (2 Start Offset, 4 Max Distance). One [I]: element restore order inside one undo record. Ported in
  cs2-hammer-browser web/src/features/mesh-projection (uncommitted there); checked in headless Edge on cache_zoo.
- **Locator tool and mesh / path locators (2026-12-10).** `docs/re/LOCATOR_TOOL.md`, names in
  `tools/re/names/manual_locator.json`. CToolLocator (tool 35, Shift+L, vtable 0x181e370d8 / 0x181e370f8): hover per
  hit (CMapPath through its hit-pass tube: 4-sided, 24-point Bézier per segment, radius max(1/32, world size of 8 px,
  path+0x1860 = −1); CMapMesh face, with corner / edge-grid / face-grid snapping), preview
  `models/editor/axis_helper_thick.vmdl` at max(1, world size of 32 px / 16) with the SelectionStencil outline and the
  face highlight; PlaceLocator one "Place Locator" record per click; Finish / Cancel select the placed locators and
  return to the selection-mode tool. CMapMeshLocator: faceIndex, face handle + vertex handles, mean-value weights,
  frame X = first edge, Z = Newell normal; a dead face handle drops it to the mesh origin with angles 0. CMapPathLocator:
  pathParameter t on the Bézier curve, VectorAngles of the tangent, constructor t = 0 so SetPathParameter(0) is a no-op.
  vf26: translate adopts the gizmo's surface-hit face; rotate / scale / box clamp to the face polygon (0x180b28bc0 →
  0x180d1eb70). vf 0x808 = 10 is the CMapLocator pick-sphere radius; vf117 is read only by the Pinned To attribute's
  hidden callback. Open [I]: the tube quads' diagonal, the faceIndex saved for a dead handle. Ported in
  cs2-hammer-browser web/src/features/locator + lib/mesh (uncommitted there); checked in headless Edge on cache_zoo.
- **ModelDoc error list node class checks (2026-12-14, modeldoc_editor.dll 20261124).** FUN_1801fcfd0 calls node vf
  0x120(node, &collection, 0) after the parent / name checks; the collection (vtable 0x1810541f0) keeps errors (vf 0x10
  FUN_180624610) and warnings (vf 0x18 FUN_180624770), deduplicated on node + case-blind text, errors sunk first. All 31
  overrides of the empty 0x1800320f0 read: anim base FUN_180756a60 (Delta/WorldSpace, animgraph_incompatible metadata
  token 0xa783c0f5 gated by FUN_18075d0b0 feature bits and FUN_18075d190 archetype "animgraph_attribute"), the AnimGraph
  node warnings, mesh refs, bones, distance field, morph peaks, break pieces, destructible parts, events, VSNAP; which
  branches are mode 1 only; no vf 0x120 message carries a fix (fixes come from the archetype checks: 15 registered
  check_* entries, FUN_1801fe2f0, list DAT_181d19e88). Table with [I] / [O]: docs/re/MODELDOC.md §8 "Node class checks".
  Ported in cs2-hammer-browser, merged to master 20c30df.
- 2026-12-22 Smart Prop system closed, no [I] / [O] left: the runtime (smartprops.dll: elements, operators, choices, expressions,
  traces; docs/re/SMART_PROPS_RUNTIME.md, GENERIC_EXPR.md) and Hammer's side (hammer.dll 20261112: CMapSmartProp, update job,
  drawing, locators, configuration helper, Collapse, bounds, trace providers; docs/re/SMART_PROPS_HAMMER.md). Emulation
  harnesses and vector generators in tools/re/smartprops/. Ported in cs2-hammer-browser, branch claude/smart-props.
- 2026-12-23 Map Variables, Compiled Vis Data and the missing mesh commands (hammer.dll 20261112): docs/re/MAP_VARIABLES.md,
  VIS_DATA.md, MESH_COMMANDS_G25.md. `allow_linking` is set per attribute: on a mesh only `rendercolor` (0x1809b1460), on every node
  origin, angles, scale, Transform Locked, Force Hidden and Editor Only (0x180861b30). CMapVisCluster::SetBoxes 0x180bb24a0 builds
  the faces and edges. Move Object Down by Trace passes the selected objects (flag 0x800, 0x18142a280). The Rescale checkbox of
  Replace Textures is read by nothing. A real `.los` was read: only resourcecompiler
  `-oldvis` writes one (visbuilder 0x18004abb4); CS2's DeterministicBuild takes 0x180019760, which hands the writer no rays. Tool layers
  (0x181444d80): layer flag 2 = opaque, unsorted, object order (scenesystem 0x1800ed4c0); flag 1 = sorted far to near. Each port was read a second time against the decompile by
  another agent. Ported in cs2-hammer-browser, branch claude/g25-with-g24 (not merged).
- 2026-12-23 Particle simulation inputs and frame (particles.dll 20261124): docs/re/PARTICLE_SIM.md §1-3, §6, §11.1-11.2. The float
  inputs' types and maps (0x18005b350, 0x18005ad30), how a run of new particles is split and reads its inputs (0x1800a0e60),
  the frame, seeds and seed slots, stop / endcap, removal order, transform inputs at a particle's time (0x1800bad20 / 0x1800bb470), and
  InitVec, PositionOffset, VelocityRandom, CreateWithinSphereTransform (0x18012ffe0, blocks 0x180131110), CreateWithinBox (0x180136e60)
  and InitialVelocityNoise (0x18013f030, blocks 0x18013e1d0). Checked bit for bit under unicorn with tools/re/particles/
  (`float_input_emu.py`, `init_emu.py`, `shape_emu.py` on `emu_base.py`): unicorn's dpps adds in turn where the processor adds in
  pairs, so the harness runs it natively, and the dll's constant initializers (table 0x180467a08) must run in their order. Open items: §10.
  Ported in cs2-hammer-browser, branch particle-float-inputs (not merged).
- 2026-12-23 G26: [I] items of the browser port closed from the binaries, each read by two agents (docs/re/I_CLOSED_G26.md and its six lists):
  engine buffers, the tool scene's light and sky camera, decals, ropes and trails, viewport text (materialsystem2), asset thumbnails,
  ModelDoc widgets and preview, the physics tool, instance and prefab copies, bind chains, Check for Problems' name lookups, and 30 slots of
  the map node vtable (DOCUMENT.md). Hammer's views run client.dll's CSGO pipeline, not scenesystem's Forward one.
  PARTICLE_SIM.md of that branch is not copied here: it conflicts with the particle inputs entry above and waits for the merge.
  Ported in cs2-hammer-browser, branch i-items-g26 (not merged).
