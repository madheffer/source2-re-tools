# Check For Problems (map check), hammer.dll 20261112

Tags: [D] decompiled or read from the PE (capstone on tools/re/binaries/hammer_20261112.dll), [I] inferred,
[browser] browser-only. Port: `web/src/features/map-check/`.

## 1. Entry points [D]

- **HammerApp/CheckMapForProblems** (menu Map > "Check Map For &Problems", menu builder 0x1801d11b0),
  `CHammerApp::Cmd_CheckMapForProblems` 0x1801247f0: options word = (static 0x1824c947f ? 1 : 0) |
  (0x1824c9480 ? 2 : 0); creates the singleton window (0x18677bbc0, ctor 0x1801fa810, parent the main
  window) if needed, stores the options (+0x68), syncs the two checkboxes (0x1801fbee0, signals blocked),
  runs (0x1801fe5c0(window, document, 0)) and shows / raises it.
- **0x1801fe5c0** run: the document goes to +0x60 (a new document resets the window, 0x1801fbde0); wait
  cursor; with no progress object passed, a CMapCheckProgresDialog under a stall-monitor scope "Check For
  Problems" (5000 ms); the checker **0x180acd7b0**(window+0x70, document, options, progress); then the table
  is refilled when visible (0x1801ff0c0).
- The rows belong to the document at +0x60: an issue finds its node in its own context's world (0x180ace110). When that
  document closes (0x180200080) the list is emptied, the title reset and the window hidden. Port: `checked-map.ts`;
  [browser] with another map active the rows, Go to error and Fix do nothing (ids name other nodes there), and Refresh
  checks the active map.
- **Build Map**: HammerBuild_RunMapCheck 0x1800e32c0 (pre-build and the panel's Check Now 0x1800e3a20)
  forces options = 1 (visible parts only), runs, counts severity 2 / 1 (0x180acdd20) and sets the panel's
  notice: "Map check found %i errors and %i warnings" / "… %i errors" / "… %i warnings" (no issues: the
  default notice); View Issues is enabled when there were issues. With the log flag (+0x78) the log gets
  "Checking map for problems", "Done.\n", then "Map check found no issues.\n" or "Map check found %i errors
  and %i warnings.\n". Check Now shows and raises the window when the result is > 0.

## 2. The checker [D]

0x180acd7b0: clears the issue list; 0x180ace700 collects the nodes to check (options: 1 = only visible,
2 = only the active map or prefab); world visibility is refreshed around the run (doc +0x67c); context
CMapWorldCheckContext (0x180b01ef0, vtable 0x1817c50b8: vf 0x20 = "the checked world is the document's
main world"). Two lists of check functions run: one from an engine interface (0x182737e30 vf 0x78) and
hammer's own static list at **0x182514878** (16 functions registered by the stubs 0x180058030..0x180058210,
read by 0x180bbab50). Progress = done / (functions × worlds).

Issue classes (vtable slots, read from the PE): 0 dtor, 8 severity (0 Info, 1 Warning, 2 Error: table
0x181e13030), 0x10 type name, 0x18 description, 0x20 info for the row, 0x28 can Go To, 0x30 can Fix,
0x38 Fix, 0x40 merge. CMapCheckIssue_FixedStrings (0x180acc8e0) carries its own severity, type and info
and has no Go To / Fix.

| fn | issue | severity | detection | info | fix |
|---|---|---|---|---|---|
| 0x180bbac70 | Bounding Boxes | Error | the node's bounds (0x180864de0 / 0x180864010, 0x18086d820) invalid or its origin not finite | Invalid bounding box | — |
| 0x180bbad60 | Duplicate Objects | Warning | KD tree on origins (CVertexKDTree, radius 0.03125), angles within 0.1 each, node vf 0x4a8(other, 1) equal | %d duplicate objects (others + 1) | 0x180bb9e90 → 0x180880d80: RemoveNode(copy, 3) on each copy, then the selection is emptied (0x1808a0a50) [D] |
| 0x180bbb530 | Empty Entity | Warning | CMapEntity without children whose GD class type is 5 (solid) or 10 (path), or whose class metadata `should_have_children` is set; +0x1f8 counts every child, hidden ones too, as Duplicate Objects does | Empty entity of class type "%s" | 0x180bba790 → 0x180880d70: RemoveNode(node, 3); flag 2 also takes a parent it leaves empty (an untargeted group, a solid entity), and so on up [D] |
| 0x180bbb6d0 | Invalid Material | Error | per mesh face material that does not resolve | Invalid Material "%s" | 0x180bba410: AssignMaterialToFaces on the faces of that material index, with the options' default material (`Textures/m_DefaultMaterialName`, DAT_1824c9588), not the active one the description names [D] |
| 0x180bbb8b0 | Invalid Output | Error | CMapEntityIONode connections that resolve to nothing (0x180aaa530 / 0x18099f7b0) | Output connection "%s" to the input "%s" of entity "%s" is invalid. | 0x180bba8c0: removes the node's first connection equal to the issue's copy (0x180987900: strings case-blind, delay, times to fire; not the target type) [D] |
| 0x180bbbd10 | Invalid Parent | Error | game data node whose parent rule fails (0x18083b130) | (vf4 0x180bb9b90, not read) | — |
| 0x180bbbdc0 → 0x180bbbe40 | KeyValue Parse Problem (FixedStrings) | Warning / Info | a key's value fails GD_CheckValueForType for its FGD type; attribute types 2 / 3 always; an integral type with a fractional value → Info "Non-integral value '%s' will be truncated" | Key '%s', value '%s' | — |
| 0x180bbc170 | Missing reference | Warning or Error (+0xe8 == 2) | file references (0x180865530) that do not exist | %s missing asset %s ("Depenency on" / "Referenece To") | — |
| 0x180bbc3d0 | Missing Required Entity (FixedStrings, Error) | gameinfo RequiredGameEntities / Required3dSkyboxEntities groups not present | map '%s' is missing a required entity; "An entity using one of these classes must be present: a, b" | — |
| 0x180bbc650 → 0x180bbc9d0 | Invalid Target | Error | FGD keys of GD types 1 / 2 (no class: `target`) whose value is not special (0x180aab800) and names no entity (0x180aa9d10) | Invalid target: key "%s" is set to value "%s". | 0x180bba300: SetKeyValue(key, "") [D] |
| 0x180bbcbd0 | Movable Nav Mesh | Error | point_nav_movable_mesh: no ref_ent / ref_ent not unique / no entity parented to it and navgen_on_ref_ent off | No reference entity is set; Reference entity "%s" matches %d entities; it must be unique; Reference entity "%s" has no entities parented to it and 'Generate Nav on Reference Entity' is unchecked | — |
| 0x180bbcec0 | Nav Links | Warning | CMapNavLink with no valid target (0x180bd09c0 == 0) | Target out of range | — |
| 0x180bbcfa0 → 0x180bbd020 | Path Node Is Not Path Node Class | Error | a path child whose class differs from the class the parent path names for its nodes | parent path specifies '%s' as the class for its path nodes but this path child has class '%s' | 0x180bba0e0: 0x180840d20 to that class [D] |
| 0x180bbd220 | No Player start | Error | main world only (context vf 0x20); no visible entity of class info_player_start | No player start. | — |
| 0x180bbd310 | Proxy Target Cycle | Error | CMapGroupProxy whose target is an ancestor | Proxy Target Cycle | — |
| 0x180bbd3f0 | Unused Keyvalues | Info | entity keys (except classname) its GD class does not declare | Unused keyvalue: "%s". | 0x180bba650: while the key exists, SetKeyValue "" and every attribute of that name in any case removed (0x180834850) [D] |

CS2 sets neither RequiredGameEntities nor Required3dSkyboxEntities, so that rule never fires in CS2.

## 3. The window [D]

Ctor 0x1801fa810 (margins 4): a label (+0xf0) "%1 Issues Found:"; a QTableWidget (+0x100) with 7
columns from 0x18227b640: Error Type, Severity, Node ID, Class, Entity, Error Info, Map (whole rows,
extended selection, last section stretches, min section 90); "Filter by issue type" with a QListWidget
(+0xf8; items "%s (%i)"); checkboxes "Check only visible parts of the map" (+0x108) and "Check only active
map or prefab" (+0x110); the "Issue Description" group (fixed height 100, read-only text +0x118); buttons
"&Refresh", "Go to error" (+0x120), "Fix" (+0x128), "Fix All (of type)" (+0x130), all without focus. Rows
(0x1801fe900): severity via CQTableWidgetItem_SeverityEnum, "[fixed] %s" once fixed; Node ID "[none]"
for map-level issues.

## 4. Browser port

- `map-check-issues.ts` (types, severities, texts), `map-check-rules.ts` (rules), `map-check-fixes.ts`
  (Fix), `map-check-store.ts` (run, options, Fix / Fix All), `map-check-build.ts` (Build Map's run),
  `open-map-check.tsx` (singleton window), `components/CheckForProblemsWindow.tsx`,
  `map-check-commands.ts` (HammerApp/CheckMapForProblems, registered in app/register-commands.ts).
  Build Map's Check Now, View Issues and the pre-build check use it (features/build-map).
- Ported rules: Bounding Boxes, Duplicate Objects, Empty Entity, Invalid Material (with the asset index
  loaded), Invalid Output, Invalid Parent ([D] FUN_18083b130: class metadata `required_parent_class` found
  with CGameData::FindClass into node +0x17d8 (FUN_180842a00), an unknown class never fires, the parent's class
  must be it or derive from it (FUN_1806a6dc0); info "Entity class %s requires its parent to be of class %s",
  vf4 0x180bb9b90), KeyValue Parse Problem ([D] the checked GDIVTypes and their tier0 V_CheckStringTo* from
  GD_CheckValueForType 0x1806b05e0; [D 2026-12-11] the checkers' grammar from tier0 20261112, lib/tier0/check-string.ts, [I_CLOSED_G21_ENTITIES.md](I_CLOSED_G21_ENTITIES.md) item 4), Invalid Target ([D] 0x180bbc9d0 tests variable +0x20 − 1 < 2; g_GDVariableTypeTable 0x1821b98f0
  ({type u32, name, kind} × 0x5d, read by FUN_1806b0eb0) has target_destination = 1, target_name_or_class = 2,
  target_source = 3, so types 1 / 2 = target_destination / target_name_or_class; test `map-check.test.ts`; [D] special names = the five of FUN_180aab800's table 0x1821e1240,
  case-blind; [D] a value with '*' or '?' globs every targetname, FUN_180aa8f70 → V_CompareNameWithWildcards), Movable Nav Mesh, No Player start, Unused Keyvalues (origin / angles / scales skipped
  [browser]: the browser keeps transforms in props).
- [D 2026-12-11] Duplicates (map-check-duplicates.ts): FUN_180bbad60 read in full: list order, a node whose
  parent is already reported is skipped, tier0 FindVertsInSphere 0x18017f740 is strict (r² > d², float), hits'
  slots are cleared; vf 0x4a8 bodies per class from the RTTI hierarchy (CMapEntity 0x180897870: GD class, mode-1
  targetname, model key, solid children; CMapGroup 0x1809ebb50 children pairwise; CMapMesh 0x1809a30f0 face count,
  local bounds within 0.1, material slots; CMapStaticOverlay 0x1808fd5e0 materials; prefabs / instances false).
- [D 2026-12-11] Go To / row selection (map-check-goto.ts; was [I]: "Go To selects the issues' nodes and runs
  CenterViews"). Row selection slot FUN_1801fdaf0: the first selected row's issue, when its vf5 (0x28; 0x180089680
  true for every CMapCheckIssue, 0x18009db60 false for FixedStrings) holds and its node exists, sets the selection
  mode to Objects (FUN_1808a3620(set, 1, 0), only when it is not already) and selects (FUN_1808a3060 mode 1, clear
  then add) the node plus vf8's list (0x40; CMapCheckIssue_Duplicates 0x180bb9df0 = the other copies, empty
  0x180070df0 elsewhere); Go to is enabled iff the first row has a node, Fix iff FUN_180ace400's state is 1, Fix All
  iff it is not 0; the Fix button text ("Can't fix" / "Fix" / "(fixed)") changes only while a row is selected.
  Go to error FUN_1801fca20 (also the row double-click): SetActiveTool(selection); the rows grouped by context
  (FUN_1801fc170, first group only); each row's node plus vf8's list; when any → set the scope path
  (0x180ace470 → 0x180883a40 → 0x180890cd0, `setScopeStack`), select them, CenterViews (Cmd_CenterViews 0x18013f0a0
  → 0x180147140: centre the 2D views; frame the 3D views on the selection box at len / tan(hfov·π/360) when its
  diagonal is over 0.001 (0x181e51ad4), else at CameraTargetDistance DAT_1824c9550, now ported as HammerEditorSession
  CenterViews). The window title is "Check Map For Problems" + ": <file>" for a saved map (FUN_1801fbde0).
  Tests: map-check-goto.test.ts. Perf (cache_zoo, 1542 nodes, headless Edge, 24 runs): row select sync p95 37.4 /
  max 42.1 ms (with the next frame p95 65.7 / max 90.8), Go to sync p95 30.5 / max 32.5 ms (with the frame p95 50.8 /
  max 58.6); runMapCheck itself (unchanged) p95 60–95 ms.
  A Fix that removes an instance also removes its target when no other instance names it (RemoveNode 0x18088efb0 ->
  0x180887ef0) [D 2026-12-24].
  The Fix undo text is the button's, "Fix Selected Errors" / "Fix All Errors Of Type" (FUN_1801fcfa0's argument [D]).
- [D 20261112, 2026-12-24] **Which maps are checked** (`map-check-contexts.ts`; was: only the document's own). 0x180ace700 makes one
  check context (0x180acc940) for the document's world and one for each loaded prefab map; 0x180acd7b0 runs all 16 checks on
  each, so a row belongs to a map. The names a check looks up are those of its map and of the prefab maps below it.
  - The prefabs: 0x18012a040 → 0x180860300(world, CMapPrefab, flags 0xa, 1), pre-order over the whole tree: those in other prefabs
    and in instance targets too; with "Check only visible parts" (0x2a) not the hidden ones. Tile-editor worlds (+0x2e15) are left out.
  - One context per file (0x18097f410): the world of the first prefab that has it, replaced by that of a prefab being edited
    (+0x55f). They follow in the slot order of a hash table over the file's path (FNV-1a, h << 17 ^ h, + h >> 21). That path is
    the full one on disk in lower case (0x18097e2c0), so the order depends on where CS2 is installed; the browser has no such
    path and keeps the order found.
  - "Check only active map or prefab" with a prefab open: the open prefab's map alone (+0x5c8 against 0x180931a90); with none
    open: the document's alone.
  - "No Player start" is asked of the document's own world only (context vf 0x20).
- [D 20261112, 2026-12-24] **The table** (`map-check-rows.ts`): the texts 0x1801fe900 (Node ID is the id path, `5.3.7`; Class the game data class,
  empty when unknown; Entity a node's name or a smart prop's file; Map the context's file), the background 0x1801fe760 (fixed
  dark green, Error dark red, Warning dark yellow), the count of all issues, an unticked type's too. The fill 0x1801ff0c0 turns
  sorting off, inserts, turns it on (a sort by the header's indicator: column 0, descending, the first time), then
  sortItems(1, descending). Severity compares by number (role 0x101, 0x1801fa600). A click on the header sorts.
- [D 20261112, 2026-12-24] **Rows of prefab maps** (`map-check-goto.ts`, `map-check-fix-run.ts`): Go to error takes the rows of the first row's map
  (0x1801fc170) and sets the scope to it (0x180883a40), which opens the prefabs. A row selection leaves the scope alone, so vf89
  0x1809369b0 → 0x180881d60 refuses a node of another map and the selection is empty. Fix 0x1801fcfa0: rows of one map are fixed in
  its scope with a record in its history; rows of several after a warning (flags 0x402), with undo off, map by map, each prefab's copy
  then the newest of its file (0x180981750). Fix All (0x1801fd719) takes the types of every selected row.
  An open prefab is checked as it stands: its edits go into its map first (`flushOpen`), and a node made in it keeps its file id.
  Tests: `map-check-nodes.test.ts`, `map-check-rows.test.ts`, `map-check-prefabs.test.ts`.
- [D 20261112, 2026-12-23, G26 audit] **Where names are looked up**: never in the checked list. 0x180aa9dc0(context, world,
  bVisibleOnly) → 0x1808833f0 collects the entity I/O lists (+0x1828: every CMapEntityIONode, prefabs and instances too, the
  content of instance targets as well) of the map's world and of every loaded prefab world under it (tile-editor worlds
  skipped). With the flag the world and the node must be visible (+0x370). Behind a prefab with fixupEntityNames, on any level,
  an entity counts only when its name is empty or starts with one of ! * ? @ (0x180989f50), or when its `targetname`
  is bound to an existing map variable (0x180a8bbe0). A node's name is vf 0x7e0: a prefab's is its targetName.
  Port: `map-check-names.ts` over the prefab worlds of the nav gather (`navGatherDoc`); the check waits for their files.
  - Invalid Target (0x180bbc650) passes 1. A class name counts for **both** target types (0x180bbcb36), not for a node without a
    game data class (0x180bbca53). The port had it for target_name_or_class only.
  - Invalid Outputs (0x180bbb8b0) passes 0, but 0x180aaa530 then looks a target up with bVisibleOnly 1 (0x180aaa7cd,
    0x180aaa848): **an output to a hidden entity is invalid**. The note before this audit said the opposite, and the port did
    that. The same function also reports an output the source does not have (vf 0x840), an empty target unless every
    visible node has the input, and `!self` from a prefab that may not use it. A class name is never a target here.
  - Movable nav mesh (0x180bbcbd0) reads the visible CMapEntity nodes (0x18092b4e0 / 0x18092b240, flags 3) of the map and of
    shown prefabs, without the name rule: `ref_ent` with wildcards, **no match reports nothing**, `navgen_on_ref_ent` "true" or
    atoi ≠ 0.
  - No Player Start (0x180bbd220) walks the whole world (0x180860620, no flags), instance targets too, for a visible node.
  - [D 2026-12-24] The names a prefab gives through a map variable count (0x180993330, 0x180aa9dc0), and an entity's own relay plugs
    are inputs and outputs (0x18082aec0, 0x180988ac0). Asset game data (+0x570) needs the FGD metadata
    `asset_specific_keys_destination` (0x180828cb0) and +0x510 the class point_pulse (0x180926970): CS2's FGDs have neither.
    See I_CLOSED_G29_CODE.md.
- [D 2026-12-11] The node list (map-check-contexts.ts): CMapWorldCheckContext 0x180acc940 →
  0x180860300(world, list, 0, 0x1d or 0x3d, 1): pre-order; flag 1 skips worlds, 4 instance targets, 0x10 generated
  nodes (vf 0x188), 0x20 ("Check only visible parts", static 0x1824c947f) nodes whose visibility state +0x370
  (IsNodeVisible) is clear; a skipped node's subtree goes with it.
- **Ported later (coordinator pass 2026-12-01):**
  - Path Node Is Not Path Node Class (`map-check-paths.ts`): the path's node class is its game data
    metadata `path_node_class` (0x18081a580), used only when that names a path-node class (GD type 0xb),
    else "path_node_generic"; each game-data child with another class is an Error. Fix =
    CMapCheckIssue_NonPathNodePathClass::vf7 0x180bba0e0: SetClass (0x180840d20) to that class [D].
  - Missing reference, order of a node's issues [D 2026-12-23]: the checker walks the registration table's slots
    (0x180bbc170 over the table of 0x18099da00 / 0x18099eef0 / 0x18099d7f0), not the order of registration. Port:
    `resource-table.ts`, checked against the binary's code run in unicorn (2 to 130 names, three growths).
  - Missing reference (`map-check-references.ts`): the loop is [D] (asset-system lookup of every
    registered reference; Error when the reference kind +0xe8 == 2, else Warning; "%s missing asset %s" with
    Hammer's "Depenency on" / "Referenece To"). The per-class reference lists (node vf 0x538 with a
    CMapResourceRegistrationProxy, [I_CLOSED_G21_ENTITIES.md](I_CLOSED_G21_ENTITIES.md) item 5) are ported for meshes,
    game data keys, smart prop files and cables, all kind 1 (Warning), the paths as resource names (0x18139ed20)
    [D 2026-12-23]. A prefab's map (CMapPrefab vf167 0x180992870) is kind 2 (Error) when loadIfNested (+0x582) is set
    or the node's id path has fewer than two entries, else kind 0 (left out) [D 2026-12-23]. The
    materials of models (all kind 1) [D 2026-12-23], `features/models/model-materials.ts` (the lists, from `/modelparts`),
    `map-check-models.ts`, `features/smart-props/smart-prop-models.ts`; the check waits for the lists:
    - CModelHelper vf52 0x1807e6fc0 (nothing for an editor-only helper, +0xb0: `editormodel` or the FGD key
      `editorobject`, factory 0x1807e46e0; the model itself comes from the `model` key as game data). For each material
      of the model (0x1810aa360: the draw calls of every reference mesh, so every LOD, each once): the
      `materialoverride` (+0x510), else the entry of the override table +0x518, else, when that leaves the model's own
      material (also when the override is that same material), the `skin` group's (0x1810ab340, 0x1810ab630); then the `materialoverride` itself and the replacements of
      the per-path tables (+0x54c / +0x550, each +0xf8). Only a tile mesh (CMapTileMesh vf1 0x1809fb520 → 0x180b6c4d0)
      fills those tables, and CS2 maps have none.
    - 0x1807ef0f0 keeps every `materialoverride` with the extension .vmat, one that does not load too: it asks the
      binding for the state 3 (handle utils vf 0x30 → resourcesystem.dll 0x180017330: loaded bit 1 set, 0x400 clear), and
      a failed load sets bit 1 with the error bits (0x180008220, flags 0x83). So a missing override is a missing
      reference, and the model's own materials are not registered (the earlier note "only one that loads" was wrong).
    - CMapSmartProp's instances (0x1809e8060) give, per output part with a model (0x1809e5410), CSmartPropResourceModel
      vf8 0x1809e80c0: the model's name (the binding keeps the asked name when the load fails; 0x1809e2a20), then the same
      material list as it is, without the part's override set or material group.
    - A model that does not load has the data of models/dev/error.vmdl (meshsystem.dll 0x18000125a), so that model's list.
    - A mesh's scene-object containers (+0x3b80, one per instance path, made by 0x1808f43b0) register, per slot, the
      replacement in their list +0x170 (0x180b9c010 → 0x180bf3370). Its only writer 0x180bf3ce0 is reached through
      0x180b9bfa0 from a tile mesh's instances (0x180ae7d50) and CMapDotaTileGrid's cells (0x1809740b0): in a CS2 map the
      lists are empty and the containers add nothing.
  - Proxy Target Cycle (`map-check-proxies.ts`) [D 0x180bbd310]: a CMapGroupProxy whose `targetGroup` is one of
    its ancestors; the loader keeps the reference as `props.proxyTarget`.
- Not ported: Nav Links (0x180bbcec0 → 0x180bd09c0 reads the link type's vdata `m_baseMetrics` /
  `m_horizontalRange` / `m_verticalRange`; the browser has no nav link type data), Missing Required Entity (empty
  in CS2), the engine-side check list (0x182737e30). The progress dialog (CMapCheckProgresDialog under a 5000 ms
  stall-monitor scope) never appears in the browser: the check runs synchronously in one pass, far below the
  stall threshold.
- **The fix driver** 0x1801fcfa0 [D 2026-12-23, `map-check-fixes.ts`, `fixIssues`]: the rows grouped by context; one
  context sets the scope to its path and opens one undo record with the button's text, several ask " Attempting to fix
  issues across multiple prefabs..." and disable undo. Each row goes through 0x180acd750: an already fixed one stays,
  else vf7's return value is its fixed state (false when its node is gone). Then the row selection's slot runs again.
- Tests: `map-check.test.ts`, `map-check-fixes.test.ts`.
