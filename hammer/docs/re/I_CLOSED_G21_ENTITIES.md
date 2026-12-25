# G21 [I] items, group ENTITIES (2026-12-11)

All addresses are hammer.dll 20261112 (the Ghidra build served by ReVa) unless marked tier0. tier0_20261112.dll was
imported into the Ghidra project for item 4 (`/tier0_20261112.dll`, analysed, not versioned).

| # | item | result |
|---|---|---|
| 1 | entities/markup-edit.ts:3 — Markup widget's node set | CLOSED |
| 2 | entities/key-clipboard.ts:4 — Integer / Float key types | closed in G24 (`lib/vmap/key-types.ts`, ENTITY_UI.md §2.2) |
| 3 | entity-io/components/InputsPage.tsx:34 — hidden sources on the Inputs tab | CLOSED; round 2 (§3b): vf 0x7f8 records reversed, none with base CS2 game data; Source / Only Once cells fixed; round 3 (§3c): Source / Output colours, Delay text, record order, sorting, row height; prefab target worlds closed 2026-12-24 (§3c) |
| 4 | map-check/map-check-rules.ts:153 — tier0 V_CheckStringTo* grammar | CLOSED |
| 5 | map-check/map-check-references.ts:7 — per-class reference lists | NOT closed (partly reversed, listed below) |
| 6 | outliner/components/Outliner.tsx:16 — the description strings | CLOSED; round 2 (§6b): which rows Hammer relabels on which change, ported (stale where Hammer is stale) |
| backup | selection-sets/components/SelectionSets.tsx:48 — tree selection, drop marker, header captions | narrowed: selection and header closed, drop marker's look still [I] |

---

## 1. Markup tab: which node (CLOSED)

**Was** (`markup-edit.ts:3`): "They act on the first selected node [I: the widget's node set was not read]".

**Functions read**
- `CQMapDocObjectMarkupWidget` vtables 0x181e154a0 (listener) / 0x181e154b8 (QWidget). Ctor inlined in the popup
  build 0x1801d8690.
- vf38 showEvent 0x180216f20 and the refresh slot 0x180216fd0: when visible, `node = FUN_18089f410(session+0x138 →
  +0x130)`; with a node `0x180864e30(node, 0, 0, attrs)`; then `0x1814ca470(editor +0x70, attrs)` (an empty table
  without a node).
- listener vf0 0x180217050: same node; `UndoRecordStateWithDesc(doc, desc)` + `CUndoManager_MarkElement(node+200)`.
  listener vf1 0x1802170e0: same node; `0x18086bc80(node, editor attrs)` (copy into node+0x460 when different, then
  vf 0x590).
- `FUN_18089f410(sel)`: `sel+0x10 < 8 ? sets[+0x50 + 8·mode]->vf13() : …`.
- vf13 (+0x68) of each set: CObjectSelectionSet (0x181777258, modes 0 Groups / 1 Objects / 2 Meshes)
  0x180935150 = `vf27 IsEmpty (0x1800ba420, count +8 == 0) ? 0 : *(set+0x10)[0]`; CPolyVertex/Edge/Face sets
  (0x181774c50 / 0x1817750d8 / 0x181775568), the mixed set 0x1817f4c88 and the Dota tile set 0x1817da0e0:
  0x180070e00 = `return 0`.
- `0x180864e30(node, 0, 0, out)`: copies node+0x460 only (mode 1 would add the parents', a list arg extra nodes).

**Hammer behaviour.** The tab shows and edits one node: element 0 of the current object selection set in modes
0–2; nothing in vertex / edge / face / nav / tile modes.

**Changed.** `markup-edit.ts` `markupNode(selectionMode, selection, byId)`; `MarkupPage.tsx` reads it from the store
(an id lookup through `instanceIndex(nodes).byId`, no map walk) instead of `nodes[0]`; `PropertyPageBody.tsx`.
Test `markup-edit.test.ts`. Perf: one Map lookup per store write while the tab is shown.

**Round 2: the set's element order.** Element 0 is only right if the browser's selection array is in the same order
as the CObjectSelectionSet array. It was not: the browser's `select` treated the array as a set. Read now:
`CObjectSelectionSet` vf7 0x1809378a0 is `mov r9d, 2; jmp 0x1801e0540` (object sets always pass flags 2);
SelectItems 0x1801e0540: op 1 → vf27 IsEmpty, else vf23 Clear, then op 2; 0x1801e15e0(set, list, n, op, flags):
- op 3 with n = 1: the item's slot takes the array's last item, count − 1 (lines 44–75 of the decompile);
- op 3 / 4: a byte per slot marks the listed items that are in the set (lines 87–126);
- op 2 / 4 (`(op − 2) & ~2 == 0`): per item, vf89 CanSelect (unless flag 1), then the lookup; an item in the set is
  skipped, except op 2, n = 1, flags & 2, index > 0: `memmove` the tail down, `memmove` the array up one, item at
  [0] (lines 160–182); otherwise appended at `count` and indexed (lines 186–221);
- the marked slots are dropped, the rest copied in order (lines 255–346).
Ported 1:1 as `stores/editor/object-set-op.ts` (`objectSetOp`) and used by `selection-slice.ts` `select` for every
object selection (set 1, add 2, remove 3, toggle 4); test `object-set-op.test.ts`. `pick-candidates.test.ts`'s
cycle with Shift now expects [1, 9, 2]: re-applying candidate 1 with op 2 moves it to index 0. Perf: O(set + list)
per selection write, as before; an op that changes nothing returns the same array (no store change).
vf89 CanSelect 0x1809369b0 was left open here and is ported since (`stores/editor/can-select.ts`): ancestor in the set, a parentless
non-world node, the editing scope via FUN_180881d60 / FUN_180885620 unless set +0x50 is 1). It decides which items enter the set, not their order.

## 2. Add New Key's Integer / Float types (NOT closed)

**Was** (`key-clipboard.ts:4`): "Keyvalues are strings here, so the Integer / Float attribute types are stored as
string keys [I: 0x180832160 creates a typed attribute]".

**Functions read**
- `Cmd_AddNewKey` 0x180140870: dialog 0x1801a2de0, name (UTF-8) and combo `itemData` → `type`; empty name → nothing;
  one undo `Add new key '%s'`; per selected entity (0x1801523a0) `MarkElement(ent+200)`, `0x180832160(ent, name,
  type)`, then the session's change list (0x180154be0).
- `0x180832160(ent, name, type)`: empty name → return; key already there (0x1805c7dc0 on the entity_properties
  element, handle +0x538) → return; else `0x180831eb0(props, name, type)` and `SetKeyValue 0x18083e430(ent, name, "")`.
- `0x180831eb0(props, name, type)`: returns when a case-insensitive attribute of that name exists; adds `name` as
  AT_STRING (5) with ""; clears the element cache (+0xb0/+0xb8); for `type != 0`: finds or creates the AT_ELEMENT (1)
  attribute `ELEM_NAME__ENT_ATTR_TYPES` (a new element of type DAT_1824bc0c8, same file id), and in that element
  adds an attribute named `name` of DM type `type` (2 = AT_INT, 3 = AT_FLOAT).
- `SetKeyValue 0x18083e430`: string attribute write, then vf 0x858, targetname → name index refresh (0x180892bb0,
  vf 0x870), dirty marks.
- Readers of the type table: `0x180bbbe40` (map check, attribute types 2 / 3 report through 0x180acdbc0 /
  0x180acdaf0), CopyKeysFrom 0x180833fb0 (copies the table), RemoveKeyAttribute 0x18083d3c0.

**Closed 2026-12-23 (G24, ENTITY_UI.md §2.2); the map check does not read the table.** Before that: the browser keeps keyvalues as `props: Record<string,string>` with no per-key type. Porting
needs a node field for the type table, reading it on load (`lib/vmap/load.ts`, which this round may not touch),
writing it on save, and the Paste Keys / Remove Key / map check readers. The comment now states the reversed
behaviour.

## 3. Inputs tab: hidden sources (CLOSED)

**Was** (`InputsPage.tsx:34`): "a connection from a hidden source is listed only with Show hidden (italic) [I: the
Outputs rule mirrored]".

**Functions read**
- `CQHammerEntityInputWidget::vf47` 0x180203b10 (rebuild): clears the table and records (+0x80/+0x88); with the
  widget enabled (+0x61) collects candidate sources from the world (0x1808833f0), then per selected entity with a
  targetname (vf 0x7e0) `0x180204340`, then `0x180204760` (fill) and `0x180203d80` (icons); Show hidden checkbox
  = 0x1824c9483.
- `0x180204340`: records {source, target, connection}: for each candidate source, each of its connections whose
  target matches the name (V_CompareNameWithWildcards); then the target's own vf 0x7f8 list (source resolved by
  0x180989fb0, or a record with no source).
- `0x180204760` (fill), per record: `shown = source == null || source+0x370 != 0`; the row is inserted only when
  `0x1824c9483 || shown`; when `!shown` every cell gets `QFont::setItalic(true)`. No selection test (the Outputs
  fill keeps rows selected before the rebuild; this one does not).

**Changed.** `io-rows.ts` `inputRowLook(source, showHidden)`; `InputsPage.tsx` uses it (the selected-row exception
removed). Test in `io-rows.test.ts`. The record with no source (vf 0x7f8 path) has no browser counterpart (rows are
built from source connections only); `inputRowLook(undefined)` lists it as Hammer would.

### 3b. Round 2: the target's own vf 0x7f8 records (reversed; no such record exists for base CS2 game data)

**vf 0x7f8** on every entity class is `CMapGameDataNode::vf255` 0x18082bc10 (CMapEntity vtable 0x18175bd00 and
CMapWorld 0x181775920 slot 0x7f8): for kind 1 or 2 it calls **FUN_18082dad0**(node, {&count, node, out, kind}),
which appends a 16-byte handle `{serial, short kind, short index, node}` (FUN_18099f520: serial = vf 0x820
`HashIOEntry` of vf 0x800's entry) for every entry of, in order: the GD class at node+0x550, each nested
asset-gamedata class in node+0x570 / +0x578 (skipped when its byte +0xd8 is set unless 0x180879650(doc); the class
from `g_pToolFramework2` vf 0x2f0 on FUN_180839390's name), then the class at node+0x1788. Kind 2 reads class
+0xf0 / +0xf8 (FUN_1806a6990), kind 1 +0x108 / +0x110 (FUN_1806a69b0). The Inputs collector 0x180204340 asks kind 2.

**What the entries are.** Not FGD declarations: ParseBody 0x1806a96e0 keeps FGD inputs at class +0x48 / +0x50
(FUN_1806a6980; append FUN_1802162a0) and outputs at +0x60 / +0x68 (FUN_1806a69a0; append FUN_1802161a0). The
+0xf0 / +0x108 entries are 0x28-byte connection-shaped records {+0 source name, +8 output, +0x10 target, +0x18
input, +0x20 param}: the accessors used by the fill read them so (FUN_1809a0240 source +0, FUN_18099fac0 output +8,
FUN_18099fa00 input +0x18, FUN_1809a00f0 param +0x20; delay FUN_18099f800 → 0.0, timesToFire FUN_1809a0460 → -1 for
kinds 1 / 2). In hammer.dll the only appends are FUN_1806a4fd0 (+0xf0) and FUN_1806a4ff0 (+0x108), called only from
FUN_1808314e0 and FUN_18082e630, both into node+0x1788, and a store scan for +0xf0 / +0xf8 in the GD code
(0x1806a0000-0x1806c0000) finds only the GDclass ctor 0x1806a4980 and its clear 0x1806a4aa0.

**Who builds node+0x1788.** `CMapGameDataNode::vf265` 0x18082c4c0: when the entity's `classname` is `point_pulse`,
its `prefab_relay_interface` key is true and its parent world has a name (world vf 0x7e0 = CMapGameDataNode::vf252
0x180829430: worldspawn's `targetname`), it creates a GDclass named `m_pInstanceProceduralConnectionsClass` there and
runs FUN_18082e630: for the GD class (+0x550) and each nested class, every input whose origin (+0x28, getter
0x1800897a0) is 2 (relayed) gives an incoming record {world name, name, "", name, ""} (+0xf0), every such output an
outgoing record {"", name, world name, name, ""} (+0x108), each name once (FUN_1802a14e0 / FUN_180831890 sets).
Origin 2 is set (0x18008d090 with edx 2) only by EntityIO_CollectRelayedPulseIO 0x180928800, which writes into the
plug list CMapWorld::vf265 0x180926970 hands it, not into a class; FGD plugs get origin 1 (ParseInputOutput
0x1806a8a40 → 0x18008d090(…, 1)). Nested classes exist only for FGD keys whose metadata has
`asset_specific_keys_destination` (vf268 0x180828cb0: one CNestedGameClassInfo per such key appended to +0x570;
`asset_keys_mapcompile_opaque` → +0xd8).

**The record with no source.** 0x180204340: for each kind-2 handle, the source candidates whose name matches its
source name (0x180989fb0: V_CompareNameWithWildcards(record +0, source vf 0x7e0)) each get a record; none → one
record with source 0. The fill 0x180204760 draws it: Source cell = FUN_1809a0240 (record +0: the world's name),
coloured by the entity-name rule 0x1801bb520; Output in (200, 200, 0) (kinds 1 / 2; kind 0 uses style colour 6,
0x181308b90); My Input, Parameter "" , Delay "%.2f" of 0.0, Only Once "No"; a null source is "shown", so the row is
always listed and never italic.

**In the browser.** csgo.fgd and its includes (`fgd.json`, 354 classes, metadata kept) have no key with
`asset_specific_keys_destination` and no `point_pulse` class, so no entity has a nested class and the only class
the +0x1788 builder reads, the FGD one, has origin-1 plugs only: with base CS2 game data the kind-2 list is empty
for every entity and Hammer shows no such row. The browser matches by having none. A game data set that declares
such keys would need what the browser does not have: the asset's game-data class (`g_pToolFramework2` vf 0x2f0, a
reader for the referenced asset's gamedata, outside hammer.dll; whether those classes can carry origin-2 plugs is
decided there and was not reversed). `lib/vmap/load.ts` is not involved (the keys are entity_properties it already
reads).

**Fill fixes made on the way** (`InputsPage.tsx`, `io-rows.ts`): the Source cell is the source's vf 0x7e0
(its targetname, "" when unnamed; the port showed "(classname)"); Only Once is "No" only for timesToFire -1
(`inputOnceText`; the port said "Yes" only for 1), and sorts on that text. Test `io-rows.test.ts`. Not ported: the
Source cell's entity-name colouring (0x1801bb520) and the Output colour (style colour 6) [O] — ported in §3c.

### 3c. Round 3: the fill's cells, colours, order and sorting (branch g21-inputs-colours)

**Was**: "Not ported: the Source cell's entity-name colouring (0x1801bb520) and the Output colour (style colour 6)".

**The fill, cell by cell** (`0x180204760`, per record, rows inserted with sorting off, `setSortingEnabled(true)` at
the end):

| col | item | text | look |
|---|---|---|---|
| 0 | plain | `""`, record pointer in UserRole (0x100) | icon later (0x180203d80) |
| 1 | plain | source ? source vf 0x7e0 : FUN_1809a0240(record) | font, foreground, tooltip from 0x1801bb520 |
| 2 | plain | FUN_18099fac0 (output) | foreground: record kind (+0x14) 1 / 2 → QColor(200,200,0,255); else FUN_181308b90(6) |
| 3 | plain | FUN_18099fa00 (input) | — |
| 4 | plain | FUN_1809a00f0 (param) | — |
| 5 | plain | FUN_1800728b0(buf, "%.2f" 0x181ddf0e0, (double)(float)FUN_18099f800) | — |
| 6 | plain | FUN_1809a0460 == -1 ? "No" : "Yes" | — |

then `setRowHeight(row, 0x12)` (18 px) and, when the source is not shown, every item's font italic.

**0x1801bb520 call** (`&ctx, name, FUN_180aaac20(record +0x18 = the handle's node, the source), PTR 0x1821e12f8 →
0x1817c2520 "'!self' is not allowed by default on Prefabs. If you give this Prefab a name and use 'Create Prefab
Runtime Entity', you could use !self", &font, &colour, &tooltip)`; the context is FUN_180aa9dc0(&ctx, FUN_180885640(
session world), 0), the same one the Outputs fill 0x18020f150 builds. FUN_180aaac20: null → true; a CMapPrefab →
FUN_18099a0d0 (point_prefab class, name, loaded target, +0x584); anything else → true (self-target.ts).

**0x1801bb520** (read in full): FUN_180aa8f70 first; font bold / italic off; colour = FUN_181308b90(6); tooltip "".
Then: CGameData::FindClass(name) → QColor::fromRgb(0x93,0x70,0xdb), bold, "This is a class name …"; else
`!selfAllowed && V_stricmp_fast(name, "!self") == 0` → Qt::red (GlobalColor 7), the caller's text (or "!self not
allowed in this context"); else FUN_180aab800(name) != -1 (V_stricmp_fast against the 0x24-byte records at
0x1821e1240: !self 0, !activator 1, !caller 2, !player 3, !game_mode 4) → Qt::green (8), "This is a proxy entity
name …"; else total == 0 → mapVar ? Qt::darkCyan (16) "Entity name is specified by map variable" (+ "Match using wild
cards" when wild) : Qt::red "No matching entities"; else total > 1 → bold, FUN_181308b90(0x2f), "Multiple matching
entities (%i)"; wild → Qt::yellow (12) "Match using wild cards"; prefab > 0 → Qt::cyan (10) "Some entities in
prefabs"; visible == 0 → setAlpha(0x80), italic, "Entity is hidden" / (total > 1) "All matching entities are hidden".
Every tooltip line after the first is preceded by "<br>".

**CountMatchingEntities 0x180aa8f70** (read in full): without `*` / `?` (FUN_1815938ec = strchr): the name's bucket in
the ctx hash (+0x30; FNV-1a over the name with ASCII upper → lower, `(h<<17 ^ h) + (h>>21)`; FUN_180aa8e20), each
CMapEntityIONode entry compared with V_CompareNameWithWildcards(name, vf 0x7e0) → total++, visible++ when +0x370,
prefab++ when FUN_180865260(node) (its own world) != ctx world; mapVar = FUN_180aa8cd0(+0x50 set, name) != -1; `wild`
is not written (the caller's 0 stays). With one: every ctx node the same way; mapVar = a +0x58 list entry matching the
pattern; wild = total ≥ 1 || mapVar. **The ctx** (FUN_180aa9dc0): nodes from the world collector 0x1808833f0(file,
world, 0, 0, out) (all, hidden too), each named one hashed into +0x30, each vf 0x7f0 string into the map-variable set,
each CMapGameDataNode's class name into a third set. vf 0x7f0 is the stub 0x180070df0 (ret) for CMapEntity,
CMapEntityIONode, CMapGameDataNode, CMapWorld, CMapPath, CMapInstance, … (primary vtables via RTTI); CMapPrefab::vf254
0x180993330 adds its target map's type-3 variables (target world +0x5c8 → +0x1b0) bound by the prefab (+0x590 keys →
+0x5b0 values).

**Style colours.** FUN_181308b90 reads the style's table at style+0x130 when the style's property
`__IsValveCQTabbedStyle` (0x181a24728) is true, else hammer's default table 0x182731e80; index < 0x42, set 0. The Valve
style (toolframework2 ctor 0x180540070, made by 0x18052c5b0 unless a command-line switch is set) sets that property and
copies a 198-colour table that 0x18052c240 loads from `core/tools/stylesheets/qtabbedstyle_colors.vsc` (KV3
`m_Items`, 66 entries; 0x18052b710 reads `Active` / `Inactive` / `Disabled` into +0 / +4 / +8 of the entry,
0x180546180 writes them to sets 0 / 2 / 1 = the QPalette groups Active / Inactive / Disabled). The ctor also copies
entries 0..20 (< 0x15) of every set into its QPalette as roles. So colour 6 = the file's 7th entry `Text`, Active
(182, 182, 183) = **QPalette::Text** (hammer's default table has the same value, ENTITY_UI.md §4.4); colour 47 =
`ToolButtonActiveBorder` (191, 119, 59), no palette role.

**Item colours in the view.** QStyledItemDelegate::initStyleOption sets the item's foreground as the option's Text
brush; QCommonStyle CE_ItemViewItem draws text in Text, or HighlightedText when selected (Qt 5.15). The Valve style's
drawControl (vtable 0x180926980 slot 22, 0x180546390) sends CE_ItemViewItem (45) to QProxyStyle::drawControl.

**Delay text.** tier0's V_vsnprintf (export 0x9b80) runs its static CRT formatter 0x1802aff10 (no imports). Called in the
loaded dll on 623 float values (tools/re/printf_f_native.py): an exact tie rounds to even (0.125 → "0.12", %.0f of 2.5 →
"2"; corrected 2026-12-24: the first run, in unicorn without the dll's start-up code, missed the standard rounding bit
0x20 that the start-up sets in the print options, and rounded ties away from zero), zero keeps the
sign ("-0.00"), large values print every digit, inf / -inf / nan / -nan(ind). The port's `toFixed` printed the double
(0.005 → "0.01"; the float is 0.00499999988 → "0.00") and "0.00" for -0.

**Where the rounding is set** (2026-12-25, for %g and %f alike) [D]. Each module links its own CRT statically, and its entry point
sets that CRT's print options before anything prints: `__scrt_initialize_default_local_stdio_options`, `*options |= 0x24`.

| module | entry point → … → the setter | options word |
| --- | --- | --- |
| tier0 20261112 and 20261124 | 0x1802a269c → 0x1802a2574 → 0x1802a238c → 0x1802a23dc → 0x1802a2a94 | 0x1803ab290 (getter 0x1800070a0) |
| hammer 20261112 | 0x181593010 → 0x181592ee8 → 0x181592d00 → 0x181592d50 → 0x181593810 | 0x1823c0780 (getter 0x180425680) |

- propertyeditor (0x1800cfc04), smartprops (0x1800acdf8), modeldoc_editor (0x180bf6b5c), modeldoc_utils (0x18071cec4) and navsystem
  (0x1800d6d24) have the same function on the same way from their entry points. No other code after a call of the getter writes
  the word (65 calls in tier0, 11 in hammer.dll).
- Hammer prints with tier0's: its "%g" texts go to CUtlString::Format, CBufferString::Format / AppendFormat(V), V_snprintf,
  V_vsnprintf and CUtlBuffer::Printf (the .obj writer 0x180a1ea10), all imports; the KV3 text of 0x18099fef0 to
  CBufferString::AppendFormat (0x1813ee630). Two message helpers (0x18078f550, 0x180c84e50) were not followed to their printer;
  hammer.dll's own CRT has the same option.
- Measured in the loaded dll of both builds (`tools/re/printf_options.py`): options 0x24, 123456.5 → "123456", 1234565 → "1.23456e+06",
  -1249.125 → "-1249.12", %.2g of 0.125 → "0.12". With only the bit 0x20 cleared by hand: "123457", "1.23457e+06", "-1249.13", "0.13".
- The emulator run behind export-hammer.vectors.json.gz executes both setters itself (`fbx_hammer_emu.py` calls 0x1802a2a94, at
  tier0's base 0x1a0000000 there, and 0x181593810), not the entry points.

**Record order** (vf47 0x180203b10 → 0x180204340): per selected entity (FUN_180206010 order) whose vf 0x7e0 is not
empty, per candidate source (collector order), per connection (FUN_180987a70; FUN_1809a04f0 keeps kinds < 3 with a
valid index) whose target V_CompareNameWithWildcards(target, name, 0) == 0. So `!self` / special / class-name targets
never list, and with several selected entities the records are grouped by target. The port resolved targets
(`resolveTargets`, `!self` → the source) and interleaved them by source.

**Sorting.** Every Inputs item is a plain QTableWidgetItem (the Outputs Delay is a CQTableWidgetItemSortNumeric), so
QTableWidget sorts every column on its text: QTableModel::sort = std::stable_sort of the rows, ascending itemLessThan /
descending itemGreaterThan, QTableWidgetItem::operator< = variantLessThan = QString::localeAwareCompare. The base ctor
0x180205ea0 enables sorting on an empty table; the header's indicator starts at section 0, descending
(QHeaderViewPrivate), so a fresh table shows the record order; a click on another section is ascending (no
InitialSortOrderRole), on the same one flips. The port sorted by default on Delay, numerically, with lower-cased text.

**Changed**
- `io-style.ts`: `countMatches` and `targetNameStyle` ported in full (the `!self` rule with `selfAllowed` / the caller's
  text; "" is red "No matching entities" — the port returned the start state; wild comes from the count; darkCyan /
  cyan branches; colour 6 = `qc('Text')`, the theme's Text like every ported Qt role, utils/qt-palette.ts).
- `io-rows.ts`: `inputRows` in Hammer's order and matching; `delayText` = `printfF(Math.fround(d), 2)`
  (`lib/printf/printf-f.ts`, vectors `printf-f.vectors.json`; corrected 2026-12-24: tier0 loaded natively rounds exact ties to even,
  0.125 → "0.12", the unicorn run without the CRT's start-up had them away from zero); `onceText` -1 → "No" for both tables (the Outputs fill
  0x18020f150 lines `FUN_1809a0460 == -1 ? "No" : "Yes"` too; the port's Outputs said "Yes" only for 1);
  `compareRows('once')` on that text; `inputCellTexts`, `sortInputRows`; `inputOnceText` removed.
- `InputsPage.tsx`: Source styled by 0x1801bb520 with its tooltip, Output in Text, default sort section 0 descending.
- `ConnectionTable.tsx`: 18 px rows (both fills), cell text in Text / HighlightedText, a selected cell drops its
  foreground and alpha, the icon header sorts when `iconSort`.
- `io-targets.ts`: `allowsSelf` exported.

**Tests**: `io-style.test.ts` (count paths, every rule reachable in the browser), `io-rows.test.ts` (record order,
pattern matching, sort, Only Once, Delay), `lib/printf/printf-f.test.ts` (623 vectors). **Perf**: the Source
style is a bucket lookup per row (a wildcard name scans the named entities, as Hammer does); the page now re-renders on
an undo-group change as the Outputs page does; nothing per frame.

**Prefab target worlds (CLOSED 2026-12-24, branch claude/g25-with-g24)**
- The collector 0x1808833f0 walks the file's root world and, recursively, every world in
  world +0x2df0 (FUN_18092dab0 → FUN_18092c780), skips worlds with +0x2e15, and takes a nested world's entities as the
  root's unless a CMapPrefab on the way up (FUN_180999bb0, the referrer through the "target" attribute) has
  fixupEntityNames (+0x580); behind such a prefab an entity counts only if its name is not plain (FUN_180989f50:
  empty, or starting with `!`, `*`, `?`, `@`) or its targetname is bound to a map variable of its **own** world's file
  (FUN_180a8bbe0 on node +0x3d0 → 0x180865260 → 0x18092d710 → 0x180a8ef40; an earlier note said the top world). Those entities are Inputs sources too, count in the Source style (total, visible,
  "Some entities in prefabs" cyan) and fill the map-variable set through CMapPrefab::vf254. Read in G26 [D 2026-12-23]:
  - World +0x2df0 is appended by CMapWorld vf69 0x180925ec0 → 0x18092ec90 (each world once) when a prefab's map has
    loaded (CMapPrefab vf6 0x180993b60, vf 0x228 of its world), and swap-removed by vf70 0x180925ed0. Every prefab has a
    world of its own (a copy of the file's), so two prefabs of one map give two entries.
  - Order: the document's root world, then 0x18092c780: a world's whole list, then each of those worlds in turn.
  - Which world is the context's: 0x180885640, the innermost open prefab's world, else the document's. Both it and every
    walked world climb to their parent world while the referrer prefab (0x180999bb0) has fixupEntityNames clear
    (0x18099a140); equal tops take every entity, unequal ones only the names above. With a prefab open, the document's
    own entities are filtered the same way.
  - +0x2e15 is set by 0x18092f910 only, from vf6 0x180b41740.
  - The nodes are the CMapEntityIONode ones: a CMapPrefab is one too, its name (vf 0x7e0 0x180993280) is +0x578.
  - vf 0x7f0 of a CMapPrefab (0x180993330): each variable of its map's set (+0x1b0, 0x48 bytes each) of type 3
    (`target_source`) whose name is in the prefab's override list (+0x588 / +0x590, case-blind) with a value (+0x5b0)
    that is not empty.
  - The name combo (0x1801bbcf0) also lists the map-variable names (0x180aa9ab0).
    The combo's set compares names with case (0x1801bcbb0), so `Door` and `door` are two items.
  - A prefab's inputs and outputs (vf261 0x180993550, vf262 0x1809935a0, vf263 0x180993600 → 0x180988f10, 0x180988ac0) are
    its map's relay plugs: directions 3 and 4 in, 3 and 5 out.
  - Mark (0x180212560, 0x1802037b0): 0x180206f60 makes the first entity's first instance path (0x180861040 mode 0) the
    scope stack when it differs (0x1808a3cf0 → 0x180890cd0), so the prefab opens, or an open one closes for an entity of
    the document. Then the undo record, the selection and Center2DViews (0x1801472f0). CObjectSelectionSet vf89
    0x1809369b0 takes a node only when no ancestor is in the set and 0x180881d60 allows it: entities of other maps stay
    out. Mark Input Sources goes to Objects mode first (0x1808a3620).
  - The Name row's mark button (0x180883140 → 0x18092b4e0 on the edited world) searches that one map alone.
  Port: `entity-io/io-worlds.ts` (the worlds and their entities), `io-targets.ts` `findEntries`, `io-rows.ts`, `io-style.ts`,
  `io-validity.ts`, `io-mark.ts`; tests `io-worlds.test.ts`. [E] the prefabs of one world are taken in map order, Hammer's
  in the order their maps finished loading.

**Not closed**
- **Text order.** localeAwareCompare is Windows CompareStringEx (LOCALE_NAME_USER_DEFAULT, flags 0) in a non-ICU Qt
  build; the port uses `String.localeCompare` (ICU). Both are locale collations, but their tables differ on some
  punctuation and symbols, so ties of such names may sort differently. Not portable without the OS's sort tables.
- **Names with non-ASCII capitals.** Hammer lower-cases only A–Z in the hash and V_CompareNameWithWildcards; the
  browser's index and `matchWildcard` use `toLowerCase`.
- Not part of the fill, seen in the base ctor 0x180205ea0 and left as they are: alternating row colours
  (AlternateBase 55), stretch-last-section column widths, hidden vertical header.

## 4. KeyValue Parse Problem: the tier0 checkers (CLOSED)

**Was** (`map-check-rules.ts:153`): "The checkers' own grammar (tier0 0x1801656a0) is not ported: a plain number /
tuple test stands in [I]".

**Functions read** (tier0 20261112 exports unless noted)
- hammer `GD_CheckValueForType` 0x1806b05e0: type+1 switch → Int32 (integer/int 4, intchoices 8, node_dest 0x18,
  node_id 0x1f, lod_level 0x2f), Float32 (floatchoices 9, float 0x12), Uint32 (flags 0xa), Color (0xb, 0xc), Vector
  (0xe, 0x15, 0x24, 0x27), QAngle (angle 0, world_angle 0x25), Bool (0x1e), Vector2D (0x4d), Vector4D (0x4e), every
  other type valid; all called with flags 0.
- `V_CheckStringToInt32` 0x180167c30 → `V_CheckStringToInt64Limit` 0x180168180 (−2^31 .. 2^31−1): base 10 (flags &
  0x100 would make 16); `strtoll` 0x1802c2c14 must move and stop at NUL; then the range test.
- `V_CheckStringToUint32` 0x180167c80 → `V_CheckStringToUint64Limit` 0x180168430 (0 .. 0xffffffff) with `strtoull`
  0x1802c2cc8.
- UCRT `parse_integer` 0x1802c21c0: skips isspace (FUN_1802bdcc4 mask 8), one '+'/'-', base-16 "0x" prefix, digits;
  no digit → end = start; overflow → INT64_MAX/MIN (signed) or UINT64_MAX; an unsigned '-' value is negated.
- `V_CheckStringToFloat32` 0x1801686d0: skip \t\n\v\f\r and space, one '+', fast_float 0x180019930 (options
  {format 5 = general, '.'}) over the rest; success = errc 0, moved, stopped at NUL. fast_float: optional '-', which
  needs a digit or '.' after it; digits, '.', digits (≥ 1 digit in all); `e`/`E` with optional sign and digits
  (without digits the number ends before the `e`); else `parse_infnan` 0x18001a6a0: optional '-', "nan" (any case,
  optional "(…)" of [A-Za-z0-9_]) or "inf"/"infinity". No range error (1e999 is +inf, valid).
- `V_CheckStringToBool` 0x180167960 → `V_StringToBool` 0x1801656a0: empty → valid; ASCII-case-insensitive "true",
  "1", "false", "0", "yes", "no"; else strtoll base 10 that moves and stops at NUL.
- `V_CheckStringToVector` 0x1801691d0 / `Vector2D` 0x180169010 / `Vector4D` 0x180169390 / `QAngle` 0x1801696e0 →
  `V_StringToFloatArray` 0x180166d40 (3 / 2 / 4 / 3): per value: stop when at NUL, skip space, one '+', fast_float
  to the end of the string must succeed and move; fewer values than asked → fail; with no end pointer anything
  left after the last value → fail ("1 2 3 " fails, "1-2 3" reads three values).
- `V_CheckStringToColor` 0x180169a60 → `V_StringToColor` 0x180167560 (already ported in string-to-color.ts; its
  success flag is now exposed as `parseColor`).
- hammer 0x180bbbe40 after a failed check: only for GDIVType 4 / 8 (`lea eax,[rbx-4]; test eax,0xfffffffb`) it calls
  `V_StringToFloat32` 0x180018ff0(v, 0.0, &ok, NULL, 10, NULL) (same float grammar); `ok` → Info "Non-integral …"
  only when `cvttss2si`/`cvtdq2ps` round-trip differs (NaN and |f| ≥ 2^31 always differ), and no Warning; `!ok` →
  the Warning.

**Changed.** New `lib/tier0/check-string.ts` (+ test `check-string.test.ts`); `string-to-color.ts` `parseColor`;
`map-check-rules.ts` `checkValueForType` / `parseProblem` (the non-integral test now only for integer / int /
intchoices). Perf: map check only (on demand).

## 5. Missing Reference: per-class reference lists (NOT closed)

**Was** (`map-check-references.ts:7`): "the browser takes a mesh's face materials as dependencies (kind 2) and an
entity's resource-typed game data keys as references [I]".

**Read so far**
- `0x180bbc170`: per node `CMapResourceRegistrationTable` (ctor 0x18099da00(t, 1): +8 = 1) through
  `0x180865530` (proxy vtable 0x181766be0 → node vf 0x538); every entry of the first set (stride 0xf0, path
  CBufferString at +8, kind +0xe8) is asked of `g_pAssetSystem` vf 0xc0.
- Proxy slots: 0 → table vf0 (kind, path); 1 / 4 → table vf1 (type, name) (a second set, not checked); 2 → table
  vf2 0x18099f290 (`+8 & 1`, true here); 3 → table vf0, returns false (no replacement).
- Table vf0 0x18099eef0: ignores kind 0 and an empty path; inserts by the path's 128-bit hash (+0xd0/+0xd8,
  0x18099d7f0 keeps the first kind), and sets kind 2 when the call's kind is 2.
- Paths are built by 0x18139f930 → 0x18139ed20 (resource-name normalizer: rejects absolute paths, a leading '/',
  names without an extension; lowercases, '\\' → '/', collapses '//', …) — not finished.
- CMapNode vf167 0x180853790: each helper (+0x180/+0x188) vf52 (+0x1a0). CBaseHelper's is empty
  (0x180070df0); only CModelHelper 0x1807e6fc0 (7 classes) registers: the model's materials (with the helper's
  remap +0x518), +0x510, 0x1807e7460, the +0x550 table's per-entry lists — all kind 1, when +0xb0 is clear.
- CMapGameDataNode vf167 0x18082b360: base, then per GD variable (value = the key, case-insensitive): 0x0d sound →
  slot 4 ("soundevent", second set); 0x19 script / 0x1a scriptlist → 0x18083c2a0: split on ' ', each token gets
  "scripts/vscripts/" prefixed unless it contains it (strstr 0x181593968, string 0x1816d2720), extension set to
  ".lua", kind 1; 0x1b instance_file, 0x20 resource (aliases decal / sprite / material / studio / particlesystem,
  `GD_InitTypeAliases` 0x180051320), 0x54 animgraph, 0x58 animgraph2_clip, 0x59 animgraph2_graph → kind 1 (type
  names checked in g_GDVariableTypeTable 0x1821b98f0, stride 0x18).
- CMapMeshBase vf167 0x1808f0270: each material slot of the poly mesh (count +0x38e0, 0x1808da9c0) kind 1, then each
  scene-object container's (+0x3b88, CMeshSceneObjectContainer +0x170) material of that slot, kind 1.
- CMapPrefab vf167 0x180992870: target map (+0x570), kind 2 when +0x582 == 1 or (+0x330 + +0x310) < 2, else 0 (not registered).
- CMapSmartProp 0x1809bd320: +0x4a0 file kind 1, then its children (+0x728, 0x1809e8060). CMapCable 0x180a085d0:
  GameDataNode's, then +0x18b8 material kind 1.
- Not read: CMapTileMesh 0x1809fc990, CMapTileSet 0x180abbba0, CMapTerrainDetail 0x180beb430, CMapDotaTileGrid
  0x18094b780, 0x1809e8060, the normalizer's tail, the prefab fields +0x582 / +0x310 / +0x330, the model helper's
  material sources.

**Why not closed.** The model helper's registrations need the compiled model's material lists and remap, and the
remaining classes and the normalizer are unread. The code is unchanged (one known difference recorded in the
comment: mesh materials are kind 1 in Hammer, Warning not Error).

## 6. Outliner descriptions (CLOSED)

**Was** (`Outliner.tsx:16`): "The description strings themselves are [I]".

**Functions read.** `FUN_180232030` (row label): `node->vf 0x5d8(&desc)` (GetDisplayName, slot 187); with Show node
ids (+0xc1) "(%s) %s" with the id path (0x1800ae000, '.'); then name (node+0x18) empty → desc; desc empty → name;
else "%s - %s". Slot 187 is the function `entities/node-display-name.ts` already ports for the Object Properties
title (CMapNode 0x180854930, CMapEntity 0x180897aa0, CMapPath 0x18080f7b0, CMapPathNode 0x180821c00, CMapMesh,
CMapGroup, CMapInstance, CMapPrefab, CMapSmartProp, CImagePlaneNode, proxies, … listed there).

**Changed.** `Outliner.tsx` labels through `nodeDisplayName`; `node-display-name.ts` counts children and finds path
nodes through `childrenOf(nodes)` / `instanceIndex(nodes).byId` (cached on the node array) instead of a walk over
all nodes, so a full outliner build stays O(map) and not O(groups × map). The edit-trail patch now also re-labels the
changed nodes' parents (before and after, from `instanceIndex(trail.from)`) and the instances targeting them
(group / instance counts, path lengths). Tests: `node-display-name.test.ts` (unchanged, passes).
Perf: per edit O(changed nodes + their parents' children for groups / paths); no per-frame cost.

### 6b. Round 2: when a row's label is refreshed (CLOSED, g21-outliner-refresh)

**Was.** Round 1 relabelled the changed nodes, their old and new parents and the instances targeting them along the
edit trail, and rebuilt every label on any other change. When Hammer rewrites a row was not known.

**Where a row's text is written.** Only two functions set it:
- the item builder **0x1802322b0** (an item per node: `FUN_180232030(node)` → `new CQOutlinerItem(text)`, the node in
  `Qt::UserRole` (0x100), map node → item in the tree at outliner+0xc8 / +0xd0, `setDropEnabled(vf 0x1d8)`, italic when
  `node[0x6e]` is 0). 0x1802329b0 runs it over a node's children (handles +0x1f8 / +0x200, IsA `DAT_1824ca300`),
  recursively, so a built item's whole subtree gets fresh text;
- **0x180231f00**(item): reads the node from the item's UserRole, `FUN_180232030(node)` and `QStandardItem::setText`.
  Its callers: 0x180232820 (Renamed), 0x180232890 (DescriptionChanged), 0x180231d30 (Reparented, the old parent),
  0x180230680 (the inline rename, EditorClosed: undo "Rename node", node vf 0xf8 SetName, own row), 0x18007c700
  case 6 + 0x180231e90 (the Show node ids option +0xc1: every row).

**The listeners.** The ctor 0x18022da10 registers the outliner (+0x30) with the session manager `DAT_1824cc980`
(0x180ba0720); 0x18022d0e0(outliner, doc events, slot 1, add) subscribes to the session document's events
(registration helpers named by the event strings they intern):

| event | handler | rows written |
|---|---|---|
| EventSelectionChange_t (0x1800bd6b0), EventSelectionModeChange_t (0x18017b990) | 0x180231770 | none (selection sync) |
| EventObjectAddedToDocument_t (0x180111080) | 0x180231a20 | returns when the node's item already sits under its parent's item; else builds the node's item (and subtree) under the parent's item (parent = `CMapNode_GetParent(node)` or the event's world) |
| EventObjectRemovedFromDocument_t (0x1800bda10) | 0x180231b60 | none: the item (0x1802325c0 drops the subtree from the map) and its row go |
| EventMapNodeRenamed_t (0x1801b6100) | 0x180232820 | the node's row (poster 0x18082ca90, called by SetName at 0x18084f604, by 0x180841440, 0x180929110, 0x180a88850) |
| EventMapNodeDescriptionChanged_t | 0x180232890 | the node's row (+ setDropEnabled) |
| EventMapNodeChildrenReordered_t | 0x180232940 | the node's children rebuilt (0x1802329b0), fresh labels; posted by Cmd_ReversePaths 0x18081df80 and CMapPath vf6 only (not ported in the browser) |
| EventMapNodeReparented_t (0x180233b60; posted by CMapNode::SetParent 0x18084f8e0) | 0x180231d30 | returns for no new parent; the node's subtree rebuilt under the new parent (0x180232230 → 0x1802322b0 / 0x1802329b0, fresh labels); then 0x180231f00 on the node's OLD parent item, whatever its class |
| EventSelectionCopy_t | 0x1802335a0 | none |
| EventNodeVisibilityChange_t (0x1801c0300) | 0x180233070 | none (icons; 0x18022fd60 filter) |
| EventInstanceTargetChanged_t, EventActiveInstanceChanged_t (0x180150410) | 0x180233430 → 0x18022fd60 | none (re-applies the filter only) |
| EventInstanceActivationChange_t | 0x180233440 | the instance's target subtree moved under the instance item (or back), fresh labels (browser outliner is flat: no counterpart) |
| EventDocumentLoaded_t (0x1801afd60) | 0x180231c40 → 0x180232a70 | everything ("Hammer Outliner Initialization": clear, world item, 0x1802329b0 over the world) |
| EventDocumentUnloaded_t (0x1801afe80) | 0x180231c50 | the world's item removed |

There is no generic node-changed listener: a row is never relabelled because "the node changed".

**Each session has its own outliner.** 0x180235c50 walks the outliner list (+0x68 count / +0x70 data) and builds the
one whose session (+0x68) matches, once (+0x60); 0x180232ec0 likewise. A session switch rebuilds nothing; each
session's rows keep their own text.

**Who posts EventMapNodeDescriptionChanged_t.** The event id `DAT_18677bc40` is read only by 0x180810a90 (the
poster: dispatch to the doc source +0x20 and the parent source +0x18). Its direct callers, each guarded by
`doc+0x18 != 0 && doc+0x68 < 1`:
- **group family** AddChild vf57 0x1809eba50 (+0x1c8) and RemoveChild vf58 0x1809ebac0 (+0x1d0) → the group. Held by
  CMapGroup, CMapTileSet, CMapTile, CMapWeightedGroup, CMapTileMeshGroup, CMapWorldLayer, CMapSpawnGroup (RTTI of the 7
  vtables). The document's add (0x1808794d0, 0x18088ad30, 0x180879780: `parent->vf 0x1c8(node)` before
  EventObjectAddedToDocument), its delete 0x18088efb0 (flags 3: `parent->vf 0x1d0(node, 1)`) and the reparent commands
  (Cmd_UnparentSelection 0x180139f50: `world->vf 0x1c8`) all go through these virtuals. CMapNode::SetParent itself
  removes the handle directly (0x1805f3d60) and calls only the parents' OnChildRemoved / OnChildAdded (+0x2a0 / +0x298).
- **CMapEntity vf269** 0x1808967a0 (+0x868; after SetClass vf268 0x1808966f0 when not loading, which returns when the
  class name is unchanged, V_stricmp) and **vf270** 0x180898ff0 (+0x870; SetKeyValue 0x18083e420 calls it for
  `targetname` when the value differs case-blind). Shared by CMapEntity, CMapPath, CMapPathNode, CMapCable,
  CMapNavLink, CManifestInstance, CMapChoreoAnchor (RTTI). CMapEntity::vf267 0x180898bb0 (any key, incl. `model`)
  rebuilds the model and posts 0x180154d70, not the description: **a model change leaves the label stale.**
- **CMapPathNode vf267** 0x180821d90: `node_name` → the node. Every key change also calls the parent path's vf274
  0x180810070 (→ vf279 0x1808107d0: dirty +0x1865, queued with the doc 0x18088e880).
- **CMapPath vf74** 0x18080fac0 on a dirty path → the path. +0x1865 is set by vf279 and vf73 0x18080dbf0 only; vf279
  runs from OnChildAdded vf83 0x18080e940, OnChildRemoved vf84 0x18080ea50, MirrorByPlane vf174 0x18080ea70, SetClass
  0x18080de00, interpolation 0x18081ec40 (compares +0x1858), closedLoop 0x18081ec00 (compares +0x1864), and vf274 from
  the nodes: vf267 (keys), vf16 0x180821d20 with 3 (end of a transform scope: CMapNode scope vf1 0x180850bc0 calls
  vf 0x80(3)), CMapPathNode vf6, the tangent setters 0x1808275d0 / 0x180827870.
- **CMapMesh 0x1809b8c80** when node+0x3c8 (scope mode) is 0: from the op listener's end vf1 0x1809a48d0 when the
  op's flags (op+0x44, FUN_180cc19e0) have bit 2, set by CPolygonMesh::EndOperation 0x180caa2ae when the topology
  sums changed (bit 1: [0x600], [0x4b6], [0x225], [0xdb], [0xd7], [0x5fc], [0x4b2], [0x221], [0x18], [0x68d], [0x68c]; bit 2: the paired topology versions [0xdc], [0x226], [0x4b7],
  [0x601] plus [0xd7], [0x18], [0x5fc], [0x4b2], [0x221]; bit 4: [0x18] alone); from the mesh's scope end vf1
  0x1809a1660 when the mode was 2 (component gesture) or the mask has 0x30; from vf123 (restore). The face count is
  the label's only input; the port relabels when it changes. The bit-2 counters are bumped in pairs by the topology
  ops (BevelFaces 0x180c981a0, CollapseEdges 0x180ca04c0, 0x180c9f8e0, 0x180ccdf40, 0x180ccdcd0, 0x180cdcab0) and by
  CPolygonMesh vf0 0x180ce2ab0 / vf2 0x180ce1340 / vf4 0x180ce2410; which counter belongs to which element table was
  not traced one by one (see the doubt below).
- **CMapPrefab** 0x18099c070 (target map, +0x570, compared case-blind after FixSlashes / Trim) — **CMapSavedCamera**
  cameraName 0x180a668f0 (+0x498, AddToolAttrs 0x180a638e0) — **CMapProxy** proxyName 0x180b229d0 (+0x4a0, "Proxy
  Name", AddToolAttrs 0x180b20340; CMapGroupProxy derives from CMapProxy, RTTI) — CMapWorldLayer name 0x180b7c9f0 and
  CMapTerrain 0x180add740 (no browser rows).
- Not posters: the smart prop file setter 0x1809d64a0 (posts 0x1809bf530), CMapInstance's target (EventInstanceTarget
  Changed: filter only), CMapPhysicsPin's body and CImagePlaneNode's file (no poster in their code).

**Hammer's behaviour (and the port's).** For one change, the rows whose text is rewritten are:
1. a new node and its subtree (fresh); its parent when the parent is a group-family node or a path;
2. a removed node: none, except its parent when that is a group-family node or a path;
3. a renamed node;
4. a reparented node and its subtree (fresh), its old parent (any class), and its new parent when that is a group-family
   node or a path;
5. a node whose own description poster fires: entity-family class or targetname change (case-blind), path-node
   `node_name`, a path's interpolation / closed loop / class / transform, a mesh's face count, a prefab's target, a saved
   camera's name, a proxy's name;
6. a path, when one of its nodes changes keys, transform or tangents.

Every other row keeps its text. So these stay stale until the row is rebuilt (rename, reparent, reload): an
instance's object count when its target gains or loses children or it gets a new target, an entity's model, a smart
prop's file, a physics pin's body, an image plane's file. A session switch keeps each session's rows; only a (re)load
of the session's document (a new `vmap`, EventDocumentLoaded) rebuilds them.

**Doubts left (not closed):**
- `doc+0x68 < 1` guards every poster (and the add / remove events, 0x18088efb0). An inc/dec scan for `+0x68` found no
  CMapDoc writer (0x180947490 is a tile instance set's own counter; 0x180235da0 / 0x18023e280 are other objects), so
  when Hammer holds it is unknown. The port always posts. If Hammer holds it during some batch, the rows that batch
  touches would stay stale in Hammer and not in the port.
- The mesh rule assumes every face-count change moves one of the bit-2 counters (above). Not proven counter by
  counter.

**Changed.**
- `features/outliner/outliner-relabel.ts` (new): `relabelIds(changes, byId, childrenOf)`, the rules above.
- `features/outliner/outliner-rows.ts` (new, out of `Outliner.tsx`): rows per session document (WeakMap keyed on the
  session's `vmap`), patched along the edit trail (`changedSince`) or by an identity diff off the trail (removals
  included); a node keeps its label unless it is new or in `relabelIds`. The row's other fields (icon kind, hidden,
  filter text) stay live.
- `features/outliner/components/Outliner.tsx`: selects `outlinerRows(s.nodes, session.key, session.vmap)`.

**Tests.** `outliner-relabel.test.ts` (8: group add / remove, entity parent, reparent, rename, entity keys incl.
case-only and model, paths, meshes, prefab / proxy / smart prop / instance / image plane), `outliner-rows.test.ts` (3:
stale instance count through a trail append and an off-trail removal, rename refreshes, reload rebuilds, identity kept).

**Perf** (node, 13,000 nodes: 1,000 groups × 12 meshes). Build 7.9 ms (once per session document). A move along the
trail 0.016 ms p50 / 0.029 ms p95 (O(changed)). An append into a group 1.4 / 4.3 ms (the children table and instance
index rebuild on a new id; shared with their other readers). A removal (off the trail) 2.8 / 7.5 ms: one identity
compare per node and labels only for the changed and relabelled nodes; round 1 rebuilt every label there. No per-frame
cost.

## Backup: Selection Sets tree (narrowed)

**Was** (`SelectionSets.tsx:48`): "[I] the tree's selection is Ctrl-toggle, the drop marker and the header captions
are the browser's".

**Read.** `CQSelectionSetTreeWidget` ctor 0x18024ae30: `setColumnCount(7)`, `setSelectionMode(3)` Extended,
`setDragDropMode(3)` DragDrop, `setDropIndicatorShown(true)`, alternating rows, `setIndentation(10)`,
`setSelectionBehavior(0)` items, `setEditTriggers(4)` EditKeyPressed; header item: icon col 1
`selection_set_select_all.png`, col 2 `selection_mode_objects.png`, col 3 `selection_set_vis_all.png`, text col 0
"Selection Set", 4 "Num", 5 "Sel", 6 "Vis"; header: no stretch-last, min section 24, col 0 Stretch, 1–3 Fixed 24,
4–6 Fixed 36, `swapSections(0, 3)`.

**Changed.** Header and row columns in Hammer's visual order (vis | select | type | Selection Set | Num | Sel |
Vis), widths 24 / 36 px, indentation 10. The selection model was already Extended. Still [I]: the drop marker's
look (the tools style's PE_IndicatorItemViewItemDrop was not read).

## Independent check, 2026-12-24

Branch recheck-g21. Every row was read again by a second person against hammer.dll 20261112; the addresses are the ones that
person read in this check. "Not read" names what the row cites and this check did not open.

| row | verdict | read |
| --- | --- | --- |
| 1 Markup tab node | holds | 0x1801e0540, 0x1801e15e0, 0x1809378a0, 0x1809369b0, 0x180935150, 0x18089f410, 0x180217050, 0x1802170e0, 0x18086bc80, 0x180216f20, 0x180216fd0 |
| 2 Integer / Float key types | holds for Add New Key (closed in G24) | 0x180140870, 0x180832160, 0x180831eb0, 0x18083e430 (first part). Not read: 0x18083d3c0, 0x180833fb0 |
| 3, 3b, 3c Inputs tab | was not closed (the hidden test read only the node's own flag); closed 2026-12-24: `entity-io/io-shown.ts` reads +0x370 as 0x180894ca0 stores it, for the fill, the counts and the "as broken" search (0x180aa9660); the list is not filled again when something is hidden (vf 0x178 0x180203b10 runs on EntityIOListChanged_t, not on the visibility event 0x180881230) | 0x180203b10, 0x180204340, 0x180204760, 0x1801bb520, 0x180aa8f70, 0x180894ca0 |
| 4 tier0 checkers | holds | 0x1806b05e0, 0x180bbbe40; all nine V_CheckStringTo* run natively on 12,070 strings each, no difference |
| 5 Missing Reference | closed later; the class lists hold, the model helper part not checked | 0x180bbc170, 0x18099eef0, 0x1808f0270, 0x18082b360, 0x180992870, 0x1809bd320, 0x180a085d0, 0x18083c2a0. Not read: CModelHelper 0x1807e6fc0, 0x1810ab340, 0x1809e8060, 0x1809e80c0 |
| 6 outliner label | holds | 0x180232030 |
| 6b relabel listeners | holds for the listeners and the group, entity and path posters; the other posters not checked | 0x18022d0e0, 0x180231a20, 0x180231b60, 0x180231d30, 0x180232820, 0x180232890, 0x180231f00, 0x1809eba50, 0x1809ebac0, 0x1808967a0, 0x180898ff0, 0x180810a90, 0x180821d90, 0x18080fac0, 0x1808107d0, 0x180821d20, 0x1808275d0; first or last part of 0x18080e940, 0x180810070, 0x180827870. Not read: the other path writers, and the mesh, prefab, camera, proxy, layer and terrain posters |
| Selection Sets tree | constructor, columns and widths hold; the drop marker (closed 2026-12-16 from Qt) not checked | 0x18024ae30 |

Row 3: `+0x370` is the node's IsNodeVisible result (0x180894ca0: ancestors, quick hide, hidden sets, cordons, filters), not
the node's own hidden flag. `io-rows.ts` `inputRowLook`, `io-style.ts` `countMatches` and `io-targets.ts` (`visibleOnly`) test
`node.hidden` only, so a source hidden by quick hide, a selection set or a hidden parent is listed as a visible one. The
change: `shownTest(st, instanceIndex(st.nodes).byId)`. The files belong to other branches, so it is not made here.

## Recheck, 2026-12-24 (branch `recheck-g24`)

Second reader, every function read again in the decompile against the port. Browser not run.

- Outliner rows: **wrong, fixed** in ef289e02. A row is italic when the visibility state +0x370 is 0 (0x1802322b0, 0x180233070), a hidden parent
  included, and "Include hidden objects" filters by the same state (0x18022ccc0). Ported after it: the "Show node ids" check box (0x18022f720,
  0x18007c700 case 6, 0x180232030), the row icons with the hidden overlay (table 0x1822800e0, 0x180232f20, 0x18022eea0; `outliner-icon.ts`) and
  the double click (case 1 → ActivateNode 0x180138b20). Not ported in this dock: the tree's drag and drop, F2 renaming (0x180230680) and the filter bar.
- Entity Report: **wrong, fixed** in ef289e02: the list drops its selection when the node is gone (0x18010f130). No test (component code).

Rows 5 (model helper, proxy slots) and 6b (the other posters) read again 2026-12-25: see I_CLOSED_G44_OLD_ROWS.md.
