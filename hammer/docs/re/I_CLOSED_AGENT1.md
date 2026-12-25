# [I] items closed (agent 1)

One line per closed item: doc, item, addresses, port change or "already matched", test.

| # | doc | item | addresses | port | test |
|---|---|---|---|---|---|
| 1 | ENTITIES.md §9.3 | Tie session question: message-box type 2 = Yes/No | call 0x180141547 (edx=2) → 0x18089c2c0 → hook 0x180127420 (set by 0x18089c2d0 in AppInit) | icon question → information (`utils/hammer-message-box.ts`, `components/dialogs/hammer-message-box.ts`) | `utils/hammer-message-box.test.ts` |
| 2 | ENTITIES.md §9.3 | "no eligible selected objects": type 1 = OK box | 0x180888e9e (edx=1) → 0x180127420 | already matched (information + OK), now through `hammerMessageBox(text, 1)` | `utils/hammer-message-box.test.ts` |
| 3 | ENTITIES.md §9.4 | Untie: SelectNode(null, op 1) leaves the selection empty | 0x1808a2f10 → vf7 0x1809378a0 (r9=2) → 0x1801e0540 (op 1: vf 0xb8 clear) → 0x1801e15e0 → vf89 0x1809369b0 (null → false) | already matched; MoveToWorld split out to `features/entities/move-to-world.ts` | `move-to-world.test.ts` |
| 4 | ENTITIES.md §12.3 | Clone pass 1: which node is renamed | CloneObjects 0x18087cf50: vf77 call 0x18087d36a (rcx source, rdx clone); vf77 0x180897180 → 0x18092c310, clone vf 0x7e8 0x1808295f0; ctx +0x18 = clone table count (0x1800f7560, filled by 0x18085ff20) | ported: `features/entities/clone-fixups.ts`, `unique-entity-name.ts`, hooked in `viewport/gizmo-shift.ts` cloneObjects | `clone-fixups.test.ts` |
| 5 | ENTITIES.md §13.3 | Clone pass 2: this = original, other = clone | vf76 call 0x18087d5a2 (rcx source, rdx clone); vf76 0x180896d30 (0x1808373e0 get, 0x18083e430 set) | ported (same files): clone takes the next link, source points at clone; zip_line_node connection_1 | `clone-fixups.test.ts` |
| 6 | ENTITIES.md §15 | Report columns 2–9 hidden at start, shown with their filter | ctor 0x180107e90 setColumnHidden(2..9) after setHeaderLabels; fill 0x18010c190 | already matched; moved to `entity-report.ts` visibleColumns | `entity-report.test.ts` |
| 7 | ENTITIES.md §15 | Report QTimer = typing debounce, not incremental refresh | ctor 0x180107e90 timer +0x108 timeout → OnTimerUpdate; convar hammer_entity_report_refresh 300 (0x18004a3e0); §16.1 | already matched; `REPORT_REFRESH_MS` | `entity-report.test.ts` |
| 8 | ENTITIES.md §16.1 | Report first sort column / order | 0x180107e90 setSortingEnabled only (0x1801081f8); qtbase 5.15.2 QHeaderViewPrivate section 0, Descending | already matched; `DEFAULT_SORT` | `entity-report.test.ts` |
| 9 | ENTITIES.md §16.2 | I/O columns take the last matching connection | 0x18010cfc0 loop over 0x180987a70 list, no break, CUtlString::Set row +0x30..+0x48 | already matched | `entity-report.test.ts` |
| 10 | ENTITIES.md §16.3 | Does not contain = NOT Contains | tier0_20261124 0x18009c7fc (xor al,1 when op != 0) | already matched | `entity-report.test.ts` |
| 11 | ENTITIES.md §16.5 | Default sort [I: Qt default] | as #8 (qheaderview_p.h v5.15.2) | already matched | `entity-report.test.ts` |
| 12 | ENTITIES.md §13.1 | FGD metadata inherited from bases | 0x1806a5920 (from LoadFromGameInfo 0x1806ac5d0 / 0x1806ad050) → AddBase 0x1806a55f0 → FUN_1813f43b0(dst,src,0,0) absent-only; ParseBase 0x1806a8230 | flatMeta rule fixed (own, then first base wins): `lib/kv3/kv3-merge-absent.ts` used by `scripts/sync-game.mjs` | `kv3-merge-absent.test.ts` |
| 13 | ENTITY_UI.md §2.2 | Add New Key value starts empty | call 0x180140aef → 0x180832160: 0x1805c7dc0 has-key, 0x180831eb0 add, SetKeyValue(…, "" 0x181dce98c) at 0x1808321e6 | already matched; `features/entities/key-copy.ts` withNewKey | `key-copy.test.ts` |
| 14 | ENTITY_UI.md §2.3 | Paste Keys: transform stays, targetname copied | 0x180833fc0 value loop (SetKeyValue 0x18083e430, no name test); [F] 158 EditGameClassProps in maps/editor vmaps without origin/angles/scales | already matched; `key-copy.ts` copyKeysFrom | `key-copy.test.ts` |
| 15 | TRANSFORM_PINS.md §5 | pin needle radii | 0x180b43880 → 0x18141b690 (ring radius i/(n−1)·(r1−r0)+r0; calls return to 0x18141b9a1 / 0x18141ba91) | already matched (cylinder 0.33 head / 0.05 base); constants moved to `features/transform-pins/pin-marker.ts` | `pin-marker.test.ts` |
| 16 | MAP_CHECK.md §4 | Invalid Target GD types 1 / 2 | 0x180bbc9d0 (var +0x20 − 1 < 2); g_GDVariableTypeTable 0x1821b98f0 (FUN_1806b0eb0): target_destination 1, target_name_or_class 2, target_source 3 | already matched; comment in `map-check-rules.ts` | `map-check.test.ts` (target_source not checked) |
| 17 | ENTITY_UI.md §3 col 4 | Outputs Parameter text includes paramMap | 0x18020fa71 → 0x1809a00f0 → 0x18099fef0; 0x1813ef6b0, 0x1813ed540, 0x18128e0a0, 0x1813edba0, separator 0x181df5bdc | ported: `features/entity-io/io-param-display.ts` paramDisplay in OutputsPage; `lib/printf/printf-g.ts` (C %g, exact ties-to-even) | `io-param-display.test.ts`, `printf-g.test.ts` |
| 18 | ENTITY_UI.md §2.1 | class combo completer filter mode | 0x1801da717 → 0x181313950 (case 0, smart 1); textEdited → UpdateFilterModel (moc 6) → vf48 0x181314400 setFilterRegExp; completion mode 1; filterAcceptsRow 0x181314560 | already matched; filter moved to `features/entities/class-filter.ts` | `class-filter.test.ts` |
| 17b | ENTITY_UI.md §3 col 4 | item 17 finished: arrays, non-finite, blob/table, sort | 0x1813f35b0, 0x1813ee750, 0x1813ee540 (cvtss2sd after 0x180097f60), 0x1813ee3a0 flags 0xc → 0x1813edba0 cases 7/9/default; tier0 V_vsnprintf + LoadKV3Text run under unicorn (nan → 0x7ff8000000000000 → "nan", inf, -inf) | ported: io-param-display arrays / g(); compareRows param accessor; `lib/kv3/kv3-parse.ts` optional `word` hook | `io-param-display.test.ts`, `io-rows.test.ts` |
| 4b | ENTITIES.md §12.3 / §13.3 | item 4 finished: info_node nodeid counter + 0x18089b5b0 | vf77 0x1808974b3, base vf77 0x1808502e0 / vf76 0x1808500f0 (child pairs first), counter ctor 0x180925ad1, load pass FUN_18092a810 (0x18092acc5, FUN_18089b040 "nodeId"), vf76 → 0x18089b5b0 / FUN_18089b430 (node_dest = GD type 0x18); [F] no info_node / node_dest in CS2 data | ported: `info-node-id.ts`, `info-node-clone.ts`, `info-node-hooks.ts`; cloneFixups hook, addLoaded seed | `info-node-clone.test.ts` |
| 19p | SAVED_CAMERAS.md §5 (187) | PARTIAL: HUD pos 0 / 1 text alignment read; font size still [I] | vf0 0x1814a7d70 +0x68/+0x6c, .bss 0x182763e20..2c no writer (0x182763e10 = 0x10-byte toolhud_enable handle), AttachPos FUN_1814a8220, Draw call 0x1814a8c0f | ported: pos 1 text on the box centre (was below); `view-notice.ts` noticeAlign | `view-notice.test.ts` |

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- 1, 2: holds (0x180141450, 0x1808889b0, 0x18089c2c0, 0x180127420).
- 3: **fixed** (0x180141390, 0x180887490, 0x18088efb0, 0x18084f650, 0x180866bc0, 0x18087c950, 0x180883b30, 0x18089fd20).
  Tie to Entity / Untie: children go in AddChild order, an entity nested in another selected entity keeps its meshes, a
  parent left empty is removed, Untie without an entity still empties the selection (tree-moves.ts, move-to-world.ts,
  tie-to-entity.ts). Commit ec1db161. Not read again: 0x1808a2f10, 0x1809378a0, 0x1801e0540, 0x1801e15e0, 0x1809369b0.
- 4, 5: holds (0x18087cf50, 0x18085ff20, 0x180897180, 0x180896d30, 0x18092c310, 0x1808295f0, 0x1808373e0, 0x18083e430,
  0x180989fb0).
- 4b: holds (0x1808502e0, 0x1808500f0, 0x18089b5b0, 0x18089b430, 0x18092a810, 0x18089b040).
- 12: holds (0x1806a5920, 0x1806a55f0, the top-level loop of 0x1813f43b0: own keys first, then each base in order, only
  absent keys; fgd-merge.ts); ParseBase 0x1806a8230 not compared.
- 13: holds (0x180832160).
- 14: **fixed** with row 3 (0x180833fc0, 0x18083e430); Paste Keys copies nestedKeys since d1dc6a67 (0x1808346ef).
- 17, 17b: 0x18099fef0 and 0x1809a00f0 hold; **fixed**: `%g` rounds an exact tie away from zero (tier0 V_vsnprintf run in
  unicorn, 123456.5 → 123457; printf-g.ts). Commit 3436d650. Not read: 0x18128e0a0, 0x1813ee750, 0x1813ee540.
- Not checked: 6, 7, 8, 9, 10, 11, 15, 16, 18, 19p.

## Independent check, 2026-12-24 (second reader)

Only addresses decompiled or disassembled for this check are listed (hammer.dll 20261112 unless noted).

- 6: holds (0x180107e90 hides columns 2 to 9). 10: holds (tier0_20261124 0x18009c7fc).
- 8, 11: the constructor only turns sorting on (0x1801081f8); the Qt source was not read again.
- 15: holds for the ring radius (0x18141b690); the caller's constants (0x180b43880) not read.
- 16: holds (0x180bbc9d0; table 0x1821b98f0: target_destination 1, target_name_or_class 2, target_source 3).
- 18: holds for the filter (0x181314560); 0x1801da717, 0x181313950, 0x181314400 not read.
- 19p: no code writes 0x182763e20..2c (references scanned; 0x18006e259 writes 0x182763e30); 0x1814a8220 not read.
- Not checked: 7, 9.

## Independent check, 2026-12-24 (third pass, the rest)

This replaces the "Not checked" lines above.

- 7: the rule holds (0x180107e90: one QTimer +0x108 → OnTimerUpdate; 0x18004a3e0: default 300). **Bug beside it, open**: every slot
  stores its field and the one timer refreshes with all of them; the port keeps only the field typed last, so a Key and a Value typed
  within 300 ms of each other lose the Key from the filter. report-refresh.ts (with test) has the rule, not used yet:
  EntityReportDialog.tsx is changed on other branches. There: `const [refresh] = useState(() => reportRefresh(DEFAULT_FILTER, setF))`,
  `typed` / `now` call `setText` and then `refresh.typed(p)` / `refresh.now(p)`, the unmount effect returns `refresh.stop`, the `timer` ref
  goes. The slots themselves (0x1800742e0) were not read again: taken from ENTITIES.md §16.1.
- 9: holds (0x18010cfc0 lines 340 to 395; 0x180987a70, 0x18099f520, 0x18099fac0, 0x1809a0350, 0x18099fa00). The list holds more than the
  node's own connections: after them come its class's records (0x18082dad0) and those of entities that target it (0x18082dd80). By
  I_CLOSED_G21_ENTITIES.md §3b only a `point_pulse` prefab relay has such records, so the port's own-connections list is right without one.
