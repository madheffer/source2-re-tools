# G22 core: [I] items closed from hammer.dll (2026-12-16)

Area: lib/mesh, lib/uv-unwrap, lib/hotspot, lib/vmap, lib/dmx, lib/keybind, sessions, view-slice, viewport, workplane,
menus, build-map, commands, paint, wire-overlay, mesh/texture projection, snap-to-grid, assets/components. Build
20261112 (hammer.dll, tier0.dll) unless noted. Branch `i-items-g22-core`.

Result (round 2, after the coordinator's review): **7 code closures** counted. Items 4 (dmx) and 7 (hotspot reference
edge) of round 1 changed comments only (the code already matched) and are **not counted**; they stay documented below.

## Round 1 (items 4 and 7 comment-only, not counted)

| # | item (file:line as it was) | commit |
| --- | --- | --- |
| 1 | `web/src/lib/mesh/quad-slice-faces.ts:36` V_cosf taken as Math.cos | 9cadd65 |
| 2 | `web/src/lib/uv-unwrap/rectangle-pins.ts:41` V_acosf taken as the correctly rounded acos | 9cadd65 |
| 3 | `web/src/lib/vmap/physics-pin-data.ts:4` place of the class attributes in the element | 5562f32 |
| 4 | `web/src/lib/dmx/dmx.ts:12` which elements are written at top level in keyvalues2 | 38cdb08 |
| 5 | `web/src/lib/keybind/double-click.ts:6` a quick third press "is a double-click again" | 8b2a31a |
| 6 | `web/src/features/build-map/build-console-commands.ts:51` when the map loads after a build | 13f95ce |
| 7 | `web/src/lib/hotspot/hotspot-ref-edge.ts:22` step 5's face never invalid (open-side branch) | 4568915 |

### 1. Quad Slice corner cosine (V_cosf)

- Read: 0x180caf320 (the corner test), at 0x180caf3e9 `maxss` 0, 0x180caf3f6 `minss` 180, 0x180caf409
  `call [0x18169d130]` = tier0 `V_cosf` 0x180007f50 → `jmp cosf` 0x1802e0ea0 (AMD libm FMA3 path).
- Hammer: cos(clamp(angle, 0, 180) · 0.017453292f) through tier0 cosf.
- Port: `cornerCos` (quad-slice-faces.ts) clamps like maxss / minss (NaN → 0 → 1) and calls the existing bit-exact
  `crtCosf` (lib/mesh-import/crt-sincosf.ts). MESH.md line for 0x180caf320 marked [D 2026-12-16].
- Check: crtCosf against the native tier0 V_cosf (ctypes on tier0_20261112.dll) for every float in [0, π]
  step: 2,062,199 inputs, 0 mismatches. Test: pinned bits incl. two inputs where fround(Math.cos) differs.

### 2. Square-mode corner angle (V_acosf)

- Read: 0x180d31878 `call [0x18169d1d0]` = tier0 `V_acosf` 0x180007e80 (maxss −1, minss 1, `jmp acosf`
  0x1802df314); constant 0x181e51da0 = 57.2957763671875f.
- Port: new `lib/uv-unwrap/crt-acosf.ts`, op-for-op port of acosf 0x1802df314 (float polynomial, double final sums,
  constants read from tier0); `cornerAngle` = f(crtAcosf(c) · 57.2957763671875f).
- Check: 2,191,081 inputs against native V_acosf, 0 mismatches (878 of them differ from fround(Math.acos)). Tests:
  `crt-acosf.test.ts` (8 differing pairs + specials), `rectangle-pins.test.ts`.

### 3. Physics pin element attribute order

- Read: CMapPhysicsPin vf10 0x180b38a60 (CMapNode_InitAttributes, then AddExternalAttribute ×4), vf29 0x180b38bd0
  (CMapNode::RegisterEmbeddedProperties + 0x180b39e90: "Offset", "Constrain Rotation", "Rigid Constraint" are
  serialization_disabled embedded props), PreSave CMapNode vf125 0x180851dd0.
- Hammer: base attributes, then targetBodyName / targetOffset / constrainRotation / rigidConstraint, then the
  transform block.
- Port: `physicsPinElement` = `[...base, pin attrs, ...xform]`. DOCUMENT.md paragraph. Test checks the order.

### 4. keyvalues2 shared elements

- Read: CDmSerializerKeyValues2 vf5 0x1806112e0, dictionary 0x18061a710, writers 0x1806123c0 / 0x180612980 /
  0x1806132f0, inline test 0x18061dd90, iteration 0x18061b3d0 / 0x18061ccd0; mode +0xa0 (vf0 0x180611280).
- Hammer: an element referenced more than once is written at top level and referenced by id; attribute lists are
  walked in creation order (the linked list is newest-first and is reversed).
- Port: the writer already did this; the [I] header in dmx.ts became the [D] description, keyvalues2.ts comment
  updated. DOCUMENT.md §3 paragraph. Test: shared element tree, top-level lines and inline / referenced elements.

### 5. Double-click tracker

- Read: Qt 5.15.2 `QGuiApplicationPrivate::processMouseEvent` (qtbase v5.15.2 qguiapplication.cpp): after a
  double-click the press button is cleared, so the third press is a plain press.
- The old [I] note ("a third quick press is a double-click again") was wrong. Port: `press()` sets `button = -1`
  after a double-click. Test: 0 → plain, 200 → double, 400 → plain, 600 → double. APP.md note.

### 6. Build Map: load in engine after building

- Read: ShouldLoadInEngine 0x1800e14f0, BuildMapCommand 0x1800dfff0, BuildPostLoadCommands 0x1800e0570,
  UpdateConsoleCommandsPreview 0x1800dc8d0, LoadMapInEngine 0x1800e15a0, Build 0x1800dda10, CopyOutCompiledMap
  0x1800df640, qt_static_metacall 0x180073fd0 (slot 6 RunWithoutBuild = LoadMapInEngine(false)), map usage
  0x18092d680.
- Hammer: loads when usage is 1 or 3 or the "load in engine" box is on; usage 1 / 3 prepend
  `map_enable_portrait_worlds 1`; for usage ≠ 0 the command stops unless post-build, load and cubemaps; Run (Skip
  Build) passes postBuild false (no buildcubemaps).
- Port: `shouldLoadInEngine`, `buildMapCommand`, `postLoadCommands(postBuild)`, build-run.ts and the runner hook use
  them. BUILD_RENDER.md §1.5 block. 4 tests.

### 7. Hotspot reference edge, step 5's face

- Read: FindBoundaryEdgesOfFaces 0x180caeba0 → 0x180cae930 (keeps edges whose count is not 2) → 0x180cb8da0 (counts
  every half-edge of every group face per canonical edge); 0x180cb5ba0 → 0x180cafdd0 (vertex ring walk matching the
  twin's face handle).
- Hammer: a boundary edge of the group has exactly one face in the group and step 5 takes that face, so the
  faceless-half match in 0x180cafdd0 is never reached. The port's code already did exactly this; the [I] comment
  became the [D] proof (comment-only change). 100 hotspot + uv-unwrap tests pass.

## Round 2: code closures

| # | item (file:line as it was) | commit |
| --- | --- | --- |
| 8 | `web/src/stores/editor/view-slice.ts:15` a recreated pane keeps the slot's camera; no `defaultcamera` | e416caf |
| 9 | `web/src/lib/mesh/collapse-faces.ts:19` corner / edge rows after the collapse core | ef3833f |
| 10 | `web/src/lib/mesh/edit-mesh-full.ts` collapse (CollapseEdge / MergeVertices): the same row bug, no [I] marker | a2313c9 |
| 11 | `web/src/features/viewport/components/ViewNotice.tsx:4` HUD text size (was height / 480 · 12 px) | 20b0331 |

Counted code closures: items 1, 2, 3, 5, 6, 8, 9, 10, 11 (**9**). Ported further but not counted: load-session MRU (1b2f6af).

### 8. New 3D views start at the map's `defaultcamera`

- Read: SetViewType 0x18016e650 → FUN_180886bc0 (root +0x150 `defaultcamera`, SetOrigin FUN_181422850 with +0x98
  position, FUN_181422b90 with +0xb0 lookat for a perspective camera), FUN_181422b90 (direction, length test
  [1e-17, 1e17], 0x180bfcdf0 double normalize, transpose of the camera frame +0xc..+0x34, VectorAngles 0x180bfb7f0,
  pitch > 90 → −360 and ±90 clamp, yaw / roll V_fmodf 360 (+360 when negative); the disassembly at 0x181422d2d..
  0x181422dd3 confirms the operand order and that yaw is angles[1]), CCamera ctor 0x181420d00 (identity frame),
  CMapView ctor 0x18016d3b0 (per-type saves zeroed).
- Port: `lib/vmap/default-camera.ts` (float op order; V_atan2f = fround(Math.atan2) as in angles-f32.ts), used by
  `features/viewport/default-camera.ts` for ViewController's first mount and `restoreCameras` for a new session's
  views (was a hard-coded (−620, −560, 420), yaw 45°, pitch −28° with no source). view-slice `paneGen` marks a slot
  ApplyLayout gave a new pane; ViewController drops that slot's four saved poses and starts from `defaultcamera`.
- Tests: `lib/vmap/default-camera.test.ts` (new-map pose, wrap / clamp / zero-length cases, the file's own element),
  view-slice paneGen test. UI.md "Arrangements" note.
- Not part of this item: who writes `defaultcamera` (the browser saves the loaded value back unchanged).

### 9. Collapse: rows after the core

- Read: core 0x180c9e450 (all callees, see collapse-faces.ts header; the triangle test next³(h) = h at
  0x180c9e6b0.. picks a = next h, b = next next h, the same for twin(h)), merge 0x180cd0d00 (a, b must form the 2-gon;
  AddEdge 0x180c92190(src twin(a), twin(b)); n0 / n1 take twin(a) / twin(b)'s head, next and face), OnEdgeAdded
  (MESH.md "Data rows": corner of n0 ← twin(a), n1 ← twin(b), edge row ← twin(a) then twin(b)).
- Hammer: the core itself writes no row; in each triangle face of the collapsed edge the merged edge keeps the row of
  b, the edge from the tail of the collapsed edge's half in that face to the third vertex.
- Port change: the old code kept (cur, w) whenever it had data and otherwise moved (v, w); now in the face of v→cur
  the (v, w') row wins (a missing row reads 0), in the face of cur→v the (cur, w) row wins even when it is 0.
- Test: grid with two triangles across the collapsed edges; the old code gave the other row. MESH.md note updated.
- Note: CollapseEdge / MergeVertices (collapse-edges.ts, other owners' callers) use the same core and were not
  checked against this rule.

### 10. CollapseEdge / MergeVertices edge rows

- Same core, same rule as item 9: FullEditMesh.collapse kept keep's (keep, w) row whenever it had one, so in the
  triangle across gone→keep the wrong row survived (and in the face of keep→gone gone's row moved in when keep's was
  0). `edgeTriangles` / `moveEdgeRows` (edit-mesh-full.ts) now hold the rule once; collapse-faces.ts uses them too.
- Test: collapse-edges.test.ts (fails on the old code, passes now). MESH.md note.

### 11. HUD text size

- Read (materialsystem2_20261124): TextLayout vf 0x78 FUN_1800603d0 (font 0 → MaterialUtils 0x18014bd30 vf 0x58(1) =
  FUN_180064150 → +0x2c, the outline font), FUN_180063d20 (debug fonts: debug_font_name default "" (FUN_180003410) →
  "Courier New"; debug_font_size default 14 (FUN_180003350); weight 400; outline flags 0x200 at +0x2c, plain 0 at
  +0x28), FUN_180060830 (scale = rect height / param 480 only with a rect; AttachPos FUN_1814a8220 passes none and
  sets descriptor +0x2c = 0, so the scale is 1), tall FUN_18004aa20 → font +0x18 set by FUN_180054c00 = tmHeight +
  2·outline + shadow after CreateFontA(14, …, weight 400, "Courier New"); draw vf 0x80 FUN_1800611a0 → MaterialUtils
  vf 0xc0 FUN_18006b850 renders the laid-out glyph list.
- Hammer: the HUD text is the same pixel size in every view: Courier New at cell height 14 (a positive CreateFontA
  height is the cell height: em = 14 · 2048 / (1705 + 615) px from cour.ttf's unitsPerEm and win metrics), line 16 px.
- Port: was `calc(100cqh / 480 * 12)` (scaled with the view; 12 px was a guess). Now Courier New at that em, line
  height 16 px, in every view. The outline itself is still drawn by the existing CSS text shadow (not part of this
  item).

## Read, not closed

- `features/sessions/load-session.ts:65` MRU at load: **ported further, not counted** (commit below). Recent Files
  gets no entry on a successful open (0x181498bc0's only callers: the close path 0x1814804b0 and the
  EventMapFileClosed_t listener 0x1801275c0). AppInit 0x180126230 registers that listener on the bus DAT_1824cc980 + 8
  (0x180885d40), the same object CMapFileManager::OpenReference 0x18097faa0 posts on (FUN_18097d8e0) when LoadFile
  fails, so the port now adds a file that fails to load. Left [I]: the post is guarded by the bus's int +0x50 < 1; the
  ctor 0x180886800 zeroes it, none of the 107 functions that fetch the bus writes it (scanned), but the copies of the
  pointer in CMapDoc +0x18 and the root +0x98 were not followed. Also open: file releases (0x180980310 /
  0x1809803e0, refcount 0) post the same event, so released prefab files would enter Recent Files too.
- `features/build-map/build-map-state.ts:41` threads: GetCPUInformation +4 comes from
  GetLogicalProcessorInformationEx topology, which the browser cannot read.
- `features/viewport/material-texture.ts:34` material error flag (+0x18 bit 1): who sets it was not found.
- `lib/vmap/polygon-mesh-writer.ts:71` texcoord:1 rows without stored UV2: how Hammer creates channel-1 rows not read.
- Browser-only or undefined behaviour, not items: GotoCoordsDialog, AssetField, LocalWorkplaneButton placement,
  menu-state Tabbed Mode, session-switch tool reset, wire-layers DEFAULT_CLASS, paint material-info / PaintOverlay
  (need thumbsrv shader data), scene-render-modes tag colour (runtime data), subdivision-node shader normal,
  stock-solids n < 0 (uninitialised stack), lscm-solve / hotspot-unwrap-chart (out-of-bounds reads), smart-prop
  PostLoad (.vsmart evaluation), subdivision writer / patch-normals zero rows.

## Independent check, 2026-12-24

Second check of every row by another agent (branch `recheck-g22`), reading the decompile again (hammer.dll 20261112;
materialsystem2_20261124). "Read" names what this check read itself; "not read" names what it did not.

| # | verdict | read / not read |
| --- | --- | --- |
| 1 | holds | 0x180caf320, 0x1808e2db0, 0x1803817f0, part of 0x180cbd530. Not read: V_cosf's body, 0x180cd4840 |
| 2 | holds | 0x180d316d0 with the disassembly 0x180d31811..0x180d318b8, 0x180d33b50. Not read: V_acosf's body (tier0 0x1802df314) |
| 3 | holds | 0x180b38a60, 0x180b38bd0, 0x180b39e90 (to the third attribute), the start of 0x180851dd0. Not read: 0x1809eb730's body, 0x18085de40 |
| 4 | holds | 0x18061a710 (walk, root flag, attribute flag bits 7 and 17, file id), 0x18061dd90, 0x1806112e0, 0x1806123c0, 0x1806132f0. Not read: 0x180612980, 0x18061b3d0, 0x18061ccd0, 0x18061b490 |
| 5 | not checked | The code matches Qt 5.15's double-click rule as known; neither the Qt source nor Qt5Gui.dll was read |
| 6 | holds | 0x1800e14f0, 0x1800dfff0, 0x1800e0570, 0x1800dc8d0, 0x1800e15a0, 0x1800dda10, 0x18097c380, 0x18097d0c7..0x18097d103. Not read: 0x1800df640, 0x180073fd0, 0x18092d680. `recheck-g20` has a fix in the same file (`printfG` for `fmtG`) |
| 7 | holds | 0x180cae930, 0x180cb8da0 (most), 0x180cafdd0 |
| 8 | holds | 0x18016e650, 0x180886bc0, 0x181422850, 0x181422b90, 0x180bfb7f0. `g27-all` changes the atan2 call |
| 9, 10 | holds | 0x180c9e450 (most), 0x180cd0d00, 0x180c92190. Not read: the OnEdgeAdded listener. `g27-all` has the float blend and the refused-collapse fix |
| 11 | holds | materialsystem2 0x180063d20, 0x180054c00, 0x1800603d0, 0x180003350 (default 14), 0x180003410; cour.ttf's 2048 / 1705 / 615. The default of `debug_font_name` is "Courier New" itself, not "" as written above; the font is the same. Not read: 0x180060830, 0x18006b850, 0x1814a8220 |

Note to row 6: the post-load commands (BuildPostLoadCommands) end with gameinfo's Hammer key `PostMapLoadCommands`
(HammerGameSettings +0x978, 0x18097c380). CS2's gameinfo has no such key, so nothing changes.

The rows under "Read, not closed" were not checked.

Row 5 and the texcoord:1 row are still without a second reading: see I_CLOSED_G44_OLD_ROWS.md.
