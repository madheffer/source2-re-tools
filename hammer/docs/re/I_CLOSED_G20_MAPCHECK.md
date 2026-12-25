# [I] items closed by group 20 (map check / entity UI, 2026-12-11)

One line per item: doc, item, addresses, port change, test, perf.

1. MAP_CHECK Go To / row selection: row slot FUN_1801fdaf0 (issue vf5 0x180089680 / 0x18009db60, vf8 Duplicates
   0x180bb9df0, FUN_1808a3620 Objects mode, FUN_1808a3060 mode 1, FUN_180ace400 fix state), Go to FUN_1801fca20
   (FUN_1801fc170 first context group, scope 0x180ace470 → 0x180883a40 → 0x180890cd0), CenterViews 0x18013f0a0 →
   0x180147140 (0.001 at 0x181e51ad4, CameraTargetDistance DAT_1824c9550), title FUN_1801fbde0. Port changed: new
   map-check-goto.ts (row select also selects in the map, vf8 lists, button states, Fix text), HammerEditorSession
   CenterViews registered (FindEntities called a command that did not exist), setScopeStack split out of
   report-goto.ts, window title. Test map-check-goto.test.ts. Perf cache_zoo (24 runs): row select p95 37.4 / max
   42.1 ms sync (65.7 / 90.8 with the next frame), Go to p95 30.5 / max 32.5 ms sync (50.8 / 58.6 with the frame).
2. ENTITY_UI §@EntityGroup start_expanded consumer: CGameData::ParseEntityGroup 0x1806ae450 (no dedupe, KV3 GetBool
   0x1813ef2a0 default false), consumer FUN_18027f420 from CQToolEntityUI 0x18027f680. Port changed: new
   entity-tool/entity-tool-groups.ts used by EntityToolPanel (declaration order, case-blind merge, last flag wins,
   only boxes with buttons, start expanded by flag), kv3GetBool, sync-game keeps every group with its KV3 types.
   Test entity-tool-groups.test.ts. Perf (real fgd.json, 40 runs): p95 0.09 / max 0.37 ms.

Found but not closed (stays [I] or was corrected):

- MAP_CHECK "active map or prefab": FUN_180ace700 shows it is not a no-op (off = root + every loaded prefab world,
  deduped by path; on = active prefab world only). The doc line was corrected; the prefab-world part is not ported.
- MAP_CHECK missing references (per-class vf 0x538 lists): read for CMapNode 0x180853790, CMapGameDataNode
  0x18082b360, CMapMeshBase 0x1808f0270, CMapPrefab 0x180992870, CMapCable 0x180a085d0, CMapSmartProp 0x1809bd320,
  CModelHelper 0x1807e6fc0. Mesh materials register as kind 1 (Warning), where the port reports Error; the model
  helper's list needs the loaded model's materials. Not ported.
- SetParameterByEntity eyedropper / Raw Parameters: the slot is FUN_18007b3c0 (20261112) in the pulse typed
  parameter widget, which is not ported and is not reachable from the exported FGD.
- Map variable create picker, show_map_variables: map variables are not modelled in the port and the gutter
  commands are not ported; show_map_variables = the same as Cmd_ShowMapVariablesPopup 0x1801277a0.
- IAsset vf0 name form: CAsset vf0 0x180057ad0 → 0x180093a90 joins string-table parts packed in the asset id
  (bits 61, 52, 33, 10 with '/', bits 0 with '.'), so the name is a path with an extension; which strings the tables
  hold needs runtime data. Closed 2026-12-23 (I_CLOSED_G26_REST.md): counted from the mod's folder.

## Independent check, 2026-12-24

A second reader decompiled the functions named here (hammer.dll 20261112) and compared them with today's port code.
Only addresses that were read are listed. "Not checked" rows were not looked at, or not far enough for a verdict.

- 1: holds (0x1801fdaf0, 0x1801fca20, 0x1801fc170, 0x180ace400, 0x180bb9df0); CenterViews not read again.
- 2: holds (0x1806ae450, 0x18027f420); the button builder 0x18027f680 not read.
