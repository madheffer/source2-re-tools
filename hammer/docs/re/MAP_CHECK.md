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
| 0x180bbad60 | Duplicate Objects | Warning | KD tree on origins (CVertexKDTree, radius 0.03125), angles within 0.1 each, node vf 0x4a8(other, 1) equal | %d duplicate objects (others + 1) | deletes the copies [I from the description] |
| 0x180bbb530 | Empty Entity | Warning | entity whose class metadata `should_have_children` is set and has no children | Empty entity of class type "%s" | deletes the entity |
| 0x180bbb6d0 | Invalid Material | Error | per mesh face material that does not resolve | Invalid Material "%s" | assigns the current material |
| 0x180bbb8b0 | Invalid Output | Error | CMapEntityIONode connections that resolve to nothing (0x180aaa530 / 0x18099f7b0) | Output connection "%s" to the input "%s" of entity "%s" is invalid. | deletes the connection |
| 0x180bbbd10 | Invalid Parent | Error | game data node whose parent rule fails (0x18083b130) | (vf4 0x180bb9b90, not read) | — |
| 0x180bbbdc0 → 0x180bbbe40 | KeyValue Parse Problem (FixedStrings) | Warning / Info | a key's value fails GD_CheckValueForType for its FGD type; attribute types 2 / 3 always; an integral type with a fractional value → Info "Non-integral value '%s' will be truncated" | Key '%s', value '%s' | — |
| 0x180bbc170 | Missing reference | Warning or Error (+0xe8 == 2) | file references (0x180865530) that do not exist | %s missing asset %s ("Depenency on" / "Referenece To") | — |
| 0x180bbc3d0 | Missing Required Entity (FixedStrings, Error) | gameinfo RequiredGameEntities / Required3dSkyboxEntities groups not present | map '%s' is missing a required entity; "An entity using one of these classes must be present: a, b" | — |
| 0x180bbc650 → 0x180bbc9d0 | Invalid Target | Error | FGD keys of GD types 1 / 2 (no class: `target`) whose value is not special (0x180aab800) and names no entity (0x180aa9d10) | Invalid target: key "%s" is set to value "%s". | clears the key |
| 0x180bbcbd0 | Movable Nav Mesh | Error | point_nav_movable_mesh: no ref_ent / ref_ent not unique / no entity parented to it and navgen_on_ref_ent off | No reference entity is set; Reference entity "%s" matches %d entities; it must be unique; Reference entity "%s" has no entities parented to it and 'Generate Nav on Reference Entity' is unchecked | — |
| 0x180bbcec0 | Nav Links | Warning | CMapNavLink with no valid target (0x180bd09c0 == 0) | Target out of range | — |
| 0x180bbcfa0 → 0x180bbd020 | Path Node Is Not Path Node Class | Error | a path child whose class differs from the class the parent path names for its nodes | parent path specifies '%s' as the class for its path nodes but this path child has class '%s' | yes (vf7 0x180bba0e0, not read) |
| 0x180bbd220 | No Player start | Error | main world only (context vf 0x20); no visible entity of class info_player_start | No player start. | — |
| 0x180bbd310 | Proxy Target Cycle | Error | CMapGroupProxy whose target is an ancestor | Proxy Target Cycle | — |
| 0x180bbd3f0 | Unused Keyvalues | Info | entity keys (except classname) its GD class does not declare | Unused keyvalue: "%s". | removes the key |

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
  loaded), Invalid Output, Invalid Parent ([I] class metadata `required_parent_class`), KeyValue Parse
  Problem ([I] integer / float / boolean / color255 / vector checks), Invalid Target ([I] GD types 1 / 2 =
  target_destination / target_name_or_class; special names = a leading '!'; a trailing '*' matches a
  prefix), Movable Nav Mesh, No Player start, Unused Keyvalues (origin / angles / scales skipped
  [browser]: the browser keeps transforms in props).
- [I] Duplicates' equality (vf 0x4a8) is class, keys and mesh compared; Go To selects the issues' nodes and
  runs CenterViews; the Fix undo text "Fix Map Problems" is not Hammer's (not traced); "Visible parts"
  = not hidden and not cordoned out; "active map or prefab" changes nothing in the browser.
- **Ported later (coordinator pass 2026-12-01):**
  - Path Node Is Not Path Node Class (`map-check-paths.ts`): the path's node class is its game data
    metadata `path_node_class` (0x18081a580), used only when that names a path-node class (GD type 0xb),
    else "path_node_generic"; each game-data child with another class is an Error. Fix =
    CMapCheckIssue_NonPathNodePathClass::vf7 0x180bba0e0: SetClass (0x180840d20) to that class [D].
  - Missing reference (`map-check-references.ts`): the loop is [D] (asset-system lookup of every
    registered reference; Error when the reference kind +0xe8 == 2, else Warning; "%s missing asset %s" with
    Hammer's "Depenency on" / "Referenece To"). The per-class reference lists (node vf 0x538 with a
    CMapResourceRegistrationProxy) were not traced: the port takes a mesh's materials as dependencies and an
    entity's resource-typed game data keys as references [I].
  - Proxy Target Cycle (`map-check-proxies.ts`) [D 0x180bbd310]: a CMapGroupProxy whose `targetGroup` is one of
    its ancestors; the loader keeps the reference as `props.proxyTarget`.
- Not ported: Nav Links (0x180bbcec0 → 0x180bd09c0 reads the link type's vdata `m_baseMetrics` /
  `m_horizontalRange` / `m_verticalRange`; the browser has no nav link type data), Missing Required Entity (empty
  in CS2), the engine-side check list (0x182737e30). The progress dialog (CMapCheckProgresDialog under a 5000 ms
  stall-monitor scope) never appears in the browser: the check runs synchronously in one pass, far below the
  stall threshold.
- Test: `map-check.test.ts`.
