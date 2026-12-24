# Map variables, choice groups, variable locators

hammer.dll build 20261112 (all addresses). Ported 2026-12-23. [D] = read in the decompile or disassembly, [E] = a
deliberate difference of the browser, [I] = not proven. Everything below is [D] unless marked.
Code: `web/src/features/map-variables/`, `web/src/lib/vmap/variable-set.ts`, `variable-locator.ts`.

**There is no "$name" syntax in the editor.** A key is linked by a binding stored on the node; Hammer writes the variable's value
into the key itself at every change, so drawing, property rows, saving and compiling read plain values. The only reader of a
leading `$` is the VMF importer (0x1815489d0, called by 0x181532125, `vmf_to_vmap`), which turns `"$x"` into a binding.

## 1. Data

`CMapVariableSet` (world +0x1b0): +0x10 the names of variables and groups in display order, +0x28 variables (stride 0x48: +8 name,
+0x10 group name, +0x18 type, +0x40 value), +0x40 choice groups (stride 0x50: +8 name, +0x10 group name, +0x18 driven variables,
+0x30 choices {name, values}, +0x48 current choice). It is the **root element's `mapVariables`**, not a world attribute.

| | hammer | port |
| --- | --- | --- |
| load / save | 0x180a906b0 / 0x180a92b10 (from CMapDoc PreSave 0x18088d120) | `lib/vmap/variable-set.ts` |
| attribute order | set 0x180b7ce70, group 0x180b7cc30, choice 0x180b7cae0 | same |
| a node's bindings | set 0x180a8a960, get 0x180a8bbe0, remove 0x180a8ad70 | `MapNode.varBind`, `bound-nodes.ts` |
| a prefab's values | +0x588 names, +0x5a8 values | `MapNode.varOverrides`, `prefab-overrides.ts` |

`variableAndChoiceOrder` holds a place in the shared order per item, groups first. Hammer does not check its length; the port
puts unplaced items last instead of reading past the end. The map upgrade step v22→v23 (0x18062b1f0, visitor 0x1806462a0) turns
the integer `variableTypes` / `variableSubTypes` into `variableTypeNames` (tables 0x1816d02f0, 0x1821b7b90); the port does it when it
reads the set (`upgrade-variable-types.ts`).

## 2. Types

`SetTypeFromString` 0x1806b40e0, text 0x1806b5130, equality 0x1806b08b0, may-link 0x180a90f00, choices of the references
0x180a8f300, choice list equality 0x180a8ff00, type of an attribute 0x180866e70 (table 0x181766d10). Port: `variable-types.ts`,
`node-attrs.ts`. The lexer keeps the quotes of an empty parameter: `resource:''` has the parameter `''`, so the Sub type row
cannot set one on such a type (it can on `stringmap` / `intmap`). In 0x180a90f00 the argument the decompiler drops from
0x1806b0920 is the wanted type (`mov ecx,[rdx]`, 0x180a90f25).

## 3. Edits of the set (`variable-set-ops.ts`)

Valid name 0x180a904c0, unique name 0x180a8efd0 (across both kinds, case-blind). Add variable 0x180a8e220 / group 0x180a8d690, rename
0x180a92430 / 0x180a92130 (bindings 0x180a8bd90), remove 0x180a91c60 / 0x180a91840 (bindings 0x180a8aef0), move 0x180a913a0, type
0x180a934e0, value 0x180a93770. Choice groups: add / remove driven 0x180a8d590 / 0x180a91aa0, add / remove / rename choice 0x180a8d980
/ 0x180a91570 / 0x180a93270, current 0x180a931b0, header 0x180a936a0, choice value 0x180a939d0 (applied whether or not the choice
is the current one).

## 4. Applying a value

Effective value 0x180a8f830: the prefab's own value, else the current choice's for a driven variable, else the variable's.
0x180a94aa0 (one variable), 0x180a94930 (a group), 0x180a94730 (all: post-load 0x18088c530, prefab load 0x18099ccb0) walk the
world's nodes (0x180860300) into ApplyValue 0x180a8bf80, which sets the attribute through its string provider. Type 0x24 / 0x25 /
0x26 values go through the prefab's transform (0x180a93ae0; to the world 0x180a94160, back 0x180a94360). Port: `variable-apply.ts`,
`variable-value.ts`, `variable-fixup.ts`, `load-variables.ts`. The port walks only the bound nodes (kept along the edit trail).

## 5. Prefabs

Each CMapPrefab has its own copy of its map in Hammer, with its values written in. Set 0x18099c3a0, clear 0x18099a4c0, a linked
transform's move 0x18099add0; after its map loads, values naming nothing are dropped (0x18099ccb0). The browser has one copy per
map and works the values out per prefab on demand (`prefab-values.ts`), with the same result. Property rows 0x1809975f0: one per
variable no group drives and one per group, in the set's order, under the group headers, linkable (`PrefabVariables.tsx`).
**Select Locator** (`map_variable_select_node`, found by 0x1801579e0, click in 0x180158b80, undo "Select locator for '%s'").
CMapPrefab vf254 0x180993330 gives its non-empty own `target_source` values to the entity I/O name set: such a target name draws dark
cyan, "Entity name is specified by map variable" (`prefab-target-names.ts`).

**Randomize Choices** (Alt+G, 0x180140be0; 2026-12-24): one record for the selected nodes (0x18089fca0). A prefab draws
RandomInt(0, n − 1) for each choice group with choices (0x18099a410) and sets it through 0x18099c3a0; an entity draws one for
each key with the FGD metadata `randomizable` (0x18083ba40, 0x1806b27f0), which no .fgd under game/ has, then its helpers
are made again (0x18089a9d0); a smart prop runs vf180(2) 0x1809bd600. Port: `map-variables/randomize-choices.ts`.

## 6. Linking a key

Row state 0x180157d60, button 0x180157560, click 0x180158b80, text of a linked row 0x1801586d0, linked editor 0x1801f8c40 (Create
0x1801fa280), link 0x180227c70, chooser 0x1801b1dc0 / 0x180228840, name prompt 0x180228500. Undo texts: "Connect key '%s' to new
variable '%s'", "Connect key '%s' to '%s'", "Disconnect variable from to key '%s'" (sic), "Create new variable '%s'". Pasted nodes
lose bindings that name no variable of the map (0x18088ad30 → 0x1808695f0 → 0x180a8b2b0). Port: `link-edit.ts`, `link-state.ts`,
`LinkButton.tsx`, `LinkedProperty.tsx`, `choose-variable-dialog.tsx`.

A key is linked only while its name is a variable of the set the node belongs to (0x180a8bbe0): a pair whose name has no variable is
kept, shows no link, and is a link again once the variable exists. Read 0x180a8ab60: every pair, a key given twice (case-blind) takes
the last name. Write 0x18086a310: all pairs, sorted by key with V_stricmp_fast. The linked combo 0x1801586d0 goes node by node: a
linked node gets the new link, any other gets the typed text as the key's value.

A variable that writes an entity's name renames what refers to it (0x18082a890): the I/O connections, and through vf158 (nodes
0x180829c40, world 0x180852ee7) every FGD key that names an entity (GDIV 1, 2, 0x11, 0x17) whose value is the old name case-blind,
unless that name is an FGD class. CS2 declares the nested KV3 keys of that walk (+0x570) only in core/ai_basenpc.fgd, no map entity.

Collapsing a prefab (`instances/instance-build.ts`): the names are fixed up first, then every variable is written again
(`prefabValues`), last the links are cleared. So a target name given by a variable keeps no prefix, and what names it follows.

## 7. The tab

CQMapVariablesWidget: build 0x180224f40, binds 0x180223770, fill 0x180225c70, row 0x180226090 / 0x1802262d0, value item 0x180226f90,
edits 0x180226bb0, selection 0x1802278d0, references 0x1802229b0 (double click 0x18007bf00), add 0x180224340 / 0x1802244d0, delete
0x1802245a0, move 0x180224c00. Two nested splitters, each `setSizes(1, 1)`. The fifth header is "Override" only while a prefab is
open; its items are filled either way, so a colour variable shows a black swatch there. Del is DeleteSelected.
Variable Properties (CMapVariableToolAttrs): ctor 0x180166e00, rows 0x180165730, name 0x1801670d0, type 0x1801673e0, sub type 0x180167930,
value 0x180167e40 / 0x180167f80. "Group name (header)" is only the header the row stands under in a prefab's properties; it is
not a choice group. Choice group editor: build 0x1802012a0, fill 0x180201fd0, cells 0x180201d00, header 0x180203160.
Window title 0x1801f7b30.

The widgets make their undo record before they ask the set, so an edit it turns down, or one that changes nothing, still leaves a
record (0x180226bb0, 0x180201d00, 0x180202a10, 0x180202c30, 0x180202b60, 0x180202d40, 0x180203160, 0x18007a770, 0x180167cb0,
0x1801673e0); so does leaving the Group Name box unchanged (`editingFinished`). The Name and Value rows ask first.
Removing a choice (0x180a91570): the list closes up, then the current choice is looked for. Not found, or found at the place of the
removed one, the first choice becomes current. So removing the choice just before the current one also goes back to the first.

## 8. Variable locators

CMapPrefabVariableLocator (vtable 0x1817bd4c8): an axis model for each point, angle and transform variable no group drives, under
the world ("Variable: x") and under each closed prefab ("Override: x"). UpdateLocators 0x180a88850, created by 0x180b66740, removed by
0x180a88590. Moving one sets the value: world 0x180926430, prefab 0x180992fd0, text 0x180a883d0. Enabled: 0x180931660, 0x18099cde0.
Port: `locator-nodes.ts`, `locator-update.ts`, `locator-helper.ts`.

## 9. A prefab's own rows and the rows of every node

CMapPrefab::AddToolAttrs 0x180998470, in this order: Map File (get +0x570, set 0x18099bff0 → 0x18099c070; the only linkable one),
Target Name (0x18099c380), Fixup entity names (0x18099bf00), Prefix with Target Name (get 0x180999fc0, set 0x18099c390, `readonly_expr`
fixupEntityNames == false || targetName == ""), Load if nested (0x18099bf70), Create Prefab Runtime Entity (0x18099bfe0, default
0x180999d20, left out by 0x18099c6b0), Load at runtime (0x18099bf10, hidden attribute). Port: `instances/prefab-properties.ts`,
`PrefabProperties.tsx`, saved by `lib/vmap/prefab-element.ts`. The byte +0x5d0 is set by 0x18099c070 when Map File
was empty, and by the command that makes a prefab; when the map is loaded 0x180993f20 reads it, takes Fixup entity names from the
map's world (`fixupEntityNames` +0x2ba8, default true, 0x180925a50) and Create Prefab Runtime Entity from its worldspawn, and clears
it. Port: `MapNode.mapFlags`, `withMapFlags`.
CS2's game data has neither `point_prefab` nor `point_pulse`: Create Prefab Runtime Entity is never shown there, and the two
"procedural relay" alerts (0x18099cc30, 0x18099ac90) cannot appear, so the port has only the class name alert.

Transform Locked, Force Hidden, Editor Only and a mesh's Color (vf195 0x1809a1b70 / vf196 0x1809a1b10) have rows with the link button
(`entities/base-attrs.ts`, `lib/vmap/node-flags.ts`). What is under a force-hidden node is hidden too (0x180891cd0).

`enabled { function }` of an FGD key (0x180840460 → vf271 0x180898ab0, table 0x1821df230): `entities/fgd-conditions.ts` has all six.
DoesParentHaveMetadata 0x18089ab00 is true for a linked `parentname`; else a candidate parent's class metadata must hold every
parameter (KV3 equality 0x1813f3850, `lib/kv3/kv3-equal.ts`: the types with their flags, `resource:"…"`, must be the same). ModelHasAnimgraph2 0x18089b2e0 needs `animGraph2` from thumbsrv's
`/modelanim`; until it is known the row stays enabled.

## 10. Differences and gaps

- No variable locator is saved, the world's or a prefab's: vf51 (0x198) is `return 0` (0x18009db60) in the class' vtable, and
  CMapNode's PreSave 0x180851dd0 puts back only the children for which it is true (lib/vmap/saved-children.ts). The load makes
  them again (UpdateLocators). A CMapPrefabVariableLocator in a file all the same is taken over by its place among the
  world's children (0x180a88850).
- Locators of a prefab inside another closed prefab are not drawn: that is Hammer's behaviour (CMapLocator vf2 0x180b65900, vf258
  0x180089680).
- A selected prefab's locators are hit first (vf7, 0x180a87de0 = 10; comparator 0x18017ecf0): `viewport/hit-priority.ts`.
- A name added or renamed to one that keys are already bound to writes its value into them (0x180a8e220, 0x180a92430 → 0x180a94aa0).
- A save writes each type as its canonical text with the parameter in it and leaves `variableTypeParameters` empty (0x180a92b10,
  0x1806b5130): `savedWorld`.
- The upgrade step v22→v23 (`lib/vmap/upgrade-variable-types.ts`) is the only one of the 39 upgrade steps ported (list: DOCUMENT.md).
- Entities in the prefabs' own maps count in the I/O lists (cyan, "Some entities in prefabs"): `entity-io/io-worlds.ts`,
  I_CLOSED_G21_ENTITIES.md §3c.
- Of a mesh's rows (ENTITY_UI.md §3.4) only `rendercolor` (0x1809b1460) and origin, angles, scale,
  Transform Locked, Force Hidden and Editor Only (0x180861b30) carry `allow_linking`.

## 11. Cost

cache_zoo (1,542 nodes, models drawn), production build, headless Edge, 24 runs per operation, 39–40 variables, 1 choice group, 20 props
linked per variable, the tab open. Time = the call plus the frame that draws it, in ms; the edits go through the functions the
controls call. The undo / redo column has the worse of the two. cache_zoo has only 9 entities with a name, so "name" writes 9.

| operation | p50 | p95 | max | undo / redo p95 | undo / redo max |
| --- | --- | --- | --- | --- | --- |
| close and open the tab | 12.3 | 15.6 | 15.8 | – | – |
| select a variable | 8.3 | 16.0 | 18.8 | – | – |
| select the linked variable | 9.8 | 14.4 | 16.2 | – | – |
| select the choice group | 8.8 | 14.7 | 14.9 | – | – |
| sort by a column | 10.3 | 15.4 | 23.7 | – | – |
| add variable | 12.9 | 23.1 | 23.2 | 20.3 | 22.6 |
| add choice group | 12.8 | 21.0 | 22.1 | 20.6 | 21.1 |
| delete a variable (unlinked) | 10.9 | 17.7 | 20.0 | 18.4 | 27.8 |
| delete the variable of 20 props | 20.6 | 31.2 | 31.6 | 27.4 | 32.6 |
| rename the variable of 20 props | 22.8 | 30.9 | 36.6 | 31.5 | 33.0 |
| set type | 19.6 | 24.7 | 27.5 | 25.3 | 27.5 |
| set value: move 20 props | 18.0 | 27.7 | 29.9 | 26.3 | 26.9 |
| set value: name 9 entities | 8.3 | 12.3 | 12.7 | 11.2 | 13.4 |
| set value: tint 20 props | 7.1 | 13.6 | 14.0 | 12.8 | 13.6 |
| apply a choice | 18.9 | 29.1 | 32.1 | 28.5 | 29.8 |
| add a choice | 8.2 | 14.4 | 14.7 | 14.0 | 16.9 |
| remove a choice | 18.8 | 24.7 | 26.4 | 30.8 | 36.0 |
| add a driven variable | 9.1 | 15.9 | 17.2 | 12.8 | 18.2 |
| set a choice value | 21.0 | 26.2 | 29.7 | 29.0 | 33.1 |
| move a row | 9.9 | 15.3 | 18.8 | 14.1 | 15.5 |
| link a key of one entity | 15.7 | 25.2 | 31.1 | 22.1 | 23.5 |
| link a key of 20 props to a new variable | 24.2 | 28.3 | 31.4 | 28.3 | 30.9 |
| break the link of one entity | 11.5 | 16.8 | 18.8 | 16.1 | 19.3 |
| set a prefab value (tint) | 17.5 | 25.5 | 30.3 | 23.9 | 26.3 |
| set a prefab value (point) | 19.8 | 30.8 | 31.6 | 29.2 | 31.7 |
| move the world locator | 22.8 | 30.1 | 30.5 | 27.7 | 28.4 |
| select the prefab (Object Properties) | 12.2 | 15.6 | 27.6 | – | – |

Second pass (24 runs, the same map; "open" = with a prefab of 100 props open, 20 of them linked per variable):

| operation | p50 | p95 | max | undo / redo p95 | undo / redo max |
| --- | --- | --- | --- | --- | --- |
| rename a choice | 10.2 | 14.5 | 15.2 | 15.3 | 16.8 |
| remove a driven variable | 15.0 | 21.3 | 31.3 | 18.8 | 20.9 |
| Editor Only on 20 props | 21.4 | 26.1 | 30.0 | 25.1 | 26.1 |
| Force Hidden on 20 props | 11.4 | 13.2 | 14.1 | 17.7 | 18.7 |
| Transform Locked on 20 props | 19.2 | 23.9 | 27.2 | 23.3 | 25.0 |
| prefab: Target Name | 17.4 | 25.4 | 32.0 | 21.1 | 22.1 |
| prefab: Load if nested | 17.0 | 25.8 | 27.3 | 25.7 | 29.8 |
| prefab: Map File, to a map of one prop | 11.0 | 12.2 | 13.1 | 10.5 | 11.5 |
| prefab: Map File, from one prop to 100 | 28.2 | 32.7 | 45.1 | 32.8 | 35.4 |
| open: add variable | 6.3 | 8.5 | 11.3 | 8.2 | 11.8 |
| open: add choice group | 6.8 | 8.6 | 9.4 | 9.4 | 14.6 |
| open: set value, move 20 props | 14.5 | 16.4 | 19.2 | 13.0 | 17.9 |
| open: set value, tint 20 props | 13.0 | 14.3 | 16.6 | 13.4 | 14.7 |
| open: rename the variable of 20 props | 10.5 | 12.0 | 13.0 | 9.2 | 10.1 |
| open: delete the variable of 20 props | 19.3 | 25.1 | 27.1 | 20.7 | 22.4 |
| open: link a key of one entity | 6.3 | 8.2 | 8.7 | 6.2 | 6.5 |

The Force Hidden and Map File rows were taken again with V_stricmp_fast comparing ASCII text without encoding it (`stricmp-fast.ts`)
and the table's rows kept until the set, the prefab or the sort changes: Map File to 100 props was 76.3 ms, moving 20 props through
a variable 27.7 (now 16.5).

The final build with G24 and the other two features of 2026-12-23, after the audit's fixes, on a quiet machine: Map File to 100 props
p95 30.6, max 32.9; every other row p95 18.4 or less. In both tables "name" and "tint" set the own value of a driven variable, which
writes no node; "apply a choice" (names 9 entities, tints 20 props: p95 16.2) and "open: tint" have the full cost.

Single frames of 45 to 83 ms between operations were not the operations': a trace showed the translation of CS2 shader programs
that arrive in the background after a load (docs/PERFORMANCE.md "Memory and background load"). With that fixed, 240 traced Add Choice
Group / undo / redo steps had no later frame over 30 ms; longer untraced runs still had one of 43 and one of 50 ms.
