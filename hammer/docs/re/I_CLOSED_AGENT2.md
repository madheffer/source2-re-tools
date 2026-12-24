# [I] items closed by agent 2 (2026-12-11)

One line per closed item: doc, item, addresses, port change, test.

1. MAP_PARTICLES_ANIMATION.md §14, entity CP target lookup: FindEntityByName 0x18092b9e0, MurmurHash2_Bind
   0x180098160 (+ ToLowerFast tier0 0x1800544c0), buckets 0x18092aef0 / 0x18092b0b0, match 0x180989fb0,
   V_CompareNameWithWildcards tier0 0x18000d4d0, vf 0x7e0 0x180829430 / 0x180993280 / 0x18009f710. Port: wildcards,
   bucket rule and IO-node classes (was: CMapEntity only, toLowerCase equality). Tests:
   `lib/tier0/name-wildcards.test.ts` (unicorn vectors), `map-particles/cp-target.test.ts`.
2. PET_LIGHTING.md §2, V_StringToColor alpha with three numbers: tier0 0x180167560 (strtoull 0x1802c2cc8, strtol
   0x1802c2c14), toolscenenodes 0x1802217b0 → 0x180309540 (IAT 0x1809c5740, flags 0). Port: `lib/tier0/string-to-color.ts`
   (scene-light color4 and lib/vmap stringToColor now use it; fixes 5-number and partial-hex strings). Test:
   `lib/tier0/string-to-color.test.ts` (42 unicorn vectors).
3. TOOLS_VIS.md Port, the switch to render mode 7: metacall 0x180079ba0 case 4, Cmd_2D_Top_etc(pane, 0, 3, 7),
   0x1801ec110, list 0x18144d450 / 0x18144abf0, ctor 0x1801e7ff0 (+0x198 = 1). Port: re-selecting the current
   entry is a no-op; default entry 1 (was 0). Test: `features/tools-vis/tools-vis-select.test.ts`.
4. BUILD_TONEMAP_MISC.md §1.1 / §1.3, `doc+0x88 && 0x18092d680()` (both marks, one fact): map usage type from world
   +0x2bb8 `mapUsageType` (vf10 0x180925a50), table 0x1821df550, V_stricmp_fast tier0 0x180009060; UpdateButtons
   0x1800dc170, BuildPostLoadCommands 0x1800e0570. Port: Run disabled and post-load early return for non-standard
   maps (`config/map-usage-types.ts`, world.ts, build-console-commands.ts, build-run.ts). Tests:
   `config/map-usage-types.test.ts`, `build-map/build-console-commands.test.ts`.
5. BUILD_TONEMAP_MISC.md §1.6, the Abort box title: 0x1800de870 (QMessageBox::question "Abort", Ok / default Cancel),
   SetStatus 0x1800dc260 ("Aborted", Qt::red), KillProcess 0x1800dcb40. Port: one OK button, red "Aborted", no
   End-build line after an abort. Test: `build-map/build-console-commands.test.ts` (Abort).
6. BUILD_TONEMAP_MISC.md §3, ShowEntityFarZ start value: .bss g_HammerSettings 0x1824c9470, ctor 0x180846f80,
   loader 0x180848e30, setter 0x18084bc40 ← 0x180124740; store scans (disp 0x103, RIP-relative). Already matched (0).
   Test: `config/hammer-settings.test.ts`.
7. WIRE_OVERLAY.md §5 wire-material, the slope-bias sign: no reversed depth (SKYBOX.md, RenderDevice vf 0x7d8
   0x18003af90, clear 0x1803fceb4) + csgo_tools_wireframe / solidcolor / simple_water RenderState vars from ShaderDump.
   Port: constant bias 0 (was −1), bias only on csgo_tools_wireframe. Test: `wire-overlay/wire-programs.test.ts`.
8. LIGHTS.md §12 fog error cube, "Hammer draws through rendersystemdx11": engine2 0x180197fd0 / 0x180197550 /
   0x1801980cc / 0x1801980df + game/csgo/gameinfo.gi DefaultToolsRenderSystem "-dx11". Already matched. Test:
   `fog/fog-cube.test.ts` (errorCube exported).
9. BUILD_TONEMAP_MISC.md §2.2, the Scale box text: 0x181325640 / 0x1813251d0 disassembly (mapped float value),
   QString::number 'g' precision 3 at every widget call site. Port: `qNumberG(v, 3)` for all boxes, float slider
   mapping. Test: `tonemap/tonemap-controls.test.ts`.
10. OVERLAYS_NAV_DETAIL.md §2.2 nav markup class test follows FGD bases: FUN_1808336e0 / FUN_1806a67c0 (+0x550,
   +0x18, +0xd0/+0xd8). Port: `entities/entity-class-test.ts`, nav-visibility (func_nav_gen_proj now hidden). Test:
   `entities/entity-class-test.test.ts`.
11. OVERLAYS_NAV_DETAIL.md §2.2 CMapNavData::vf107 garbled branch: capstone 0x180b29f80, 0x180865200 /
   0x180865210 (walk to IsWorld vf 0x100). Port: nav data with a parent is hidden. Test: `nav/nav.test.ts`.

## Tried, not closed (still marked in their docs)

- MAP_PARTICLES_ANIMATION.md §1.1 seed +0x2f8: 54 dword stores at disp 0x2f8 in hammer.dll; only the factory
  0x1807f2600 and 0x1807f1dd0 are particle-helper code, but proving the other ~50 functions never get a helper needs
  per-function typing (heap objects, no global to anchor a scan as for ShowEntityFarZ).
- DECALS.md §2 blend per F_BLEND_MODE: ShaderDump `--states --combo S_BLEND_MODE=0..3` gives the same compiled state
  block for all four modes (it even says DepthWriteEnable True, against the vfx's false), so the per-combo blend is
  not in what VRF exposes; the raw words still have to be found. **Closed 2026-12-23**: they are in the _psrs program
  (BlendStateDesc per static combo, with expressions on the features), DECALS.md §3 and SHADERS.md §7.11.2.
- PARTICLE_RENDER.md c2.z: the object whose vf 0x50 is called (particles 0x1802c9f87, `**(coll+0x48)+0x18`) is not
  typed by static reading; naming it m_bScreenSpaceEffect needs the object's vtable.
- BUILD_TONEMAP_MISC.md §2.4 0x180886560 "map has baked lighting": the objects are scene-system objects, not map
  nodes: 0x181442440 returns `*(*(doc+0x90 +0x18) +0x10)` (the document's lit-mode layer group, BUILD_RENDER.md) and
  0x180a26320 gathers type 8 from each lighting world of doc+0x6b8 (0x180a9d250 / 0x180a9cda0); their vf 0x48 is in
  scenesystem.dll (vf 9 of CMapNode is the deleting destructor, so it is not a node method). Needs scenesystem.
- OVERLAYS_NAV_DETAIL.md §2.3 area state +0x48 bit 0x2000: set by CNavMesh::vf23 0x181232b00 (AddArea) when its
  third argument != −1 (0x181232bc3 bts / 0x181232bcc btr), and the load CNavMesh::vf19 0x181232d80 passes each
  loaded 0x88-byte area record's +4 field (0x1812331c2). Which .nav field fills record +4 (so whether loaded meshes
  draw the right column) is not read yet: the record parser is the next step.
- HELPERS_LIGHTS.md §2.6 light helpers' own drawing: vf77 / vf78 are CBarnLightHelper 0x180805a60 / 0x1808063d0,
  vtable 0x1817598c8 0x180808110 / 0x180808c80, vtable 0x181759e08 0x18080ab80 / 0x18080b5f0 (≈2100 decompiled
  lines together: frustum with shear / bevel, colours 0x20ffffc0, 0x184000ff, 0x180040ff, arcs FUN_180804420). Too
  large for the rest of this pass; addresses recorded for the next one.
