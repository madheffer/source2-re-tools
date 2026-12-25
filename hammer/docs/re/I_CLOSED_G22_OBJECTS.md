# G22 objects: `[I]` items closed (2026-12-16)

Area: objects (static overlays, decals, nav, paths, helpers, deformers, collision, cordons, instances, entities,
entity I/O, map check, quick hide, selection sets, find / replace, locator). hammer.dll build 20261112 addresses
(Ghidra / ReVa). Branch `i-items-g22-objects`.

Closed: **8 behaviour items** (§1–3 in 75a598a / cdeb85d, §5 in 7e6139d, §6 in d7a1523, §7 in 2c06bad, §8 in
0974ec9, §9 in c7d6d09) and **1 comment-only trace** (§4, cdeb85d; it changed no code and is not counted). The rest were tried and
are listed under "Tried, not closed" with what blocks each.

## 1. Nav link quad corner order — `web/src/features/nav/nav-link-shape.ts:28` (as it was)

- Was: `[I]` on the corner order of the link handle quad; the quad was built in doubles with the browser's own
  angle matrix and normalise.
- Decompiled: FUN_180bcdeb0 (the link quad), AngleMatrix 0x180bf5070, the normalise path (range constants
  0x181e51ab8 / 0x181e51e4c, double fallback 0x180bfcdf0), FUN_181417290 (filled quad: triangles (0,1,2), (0,2,3)),
  FUN_181417670 (outline loop), render mode 0x1f (pick only, FUN_18141cf60).
- Hammer: end e = origin + offset; d = normalise(e − origin) in float (in range → ·(1/len); 0 → zero; else the double
  normalise); start s = origin + d·inset, end t = e − d·inset; L = the node matrix's column 1, Le = column 1 of the
  matrix of (angles + locatorangles), negated when L·Le > 0; half width h = width·0.5; corners
  **[s + L·h, s − L·h, t + Le·h, t − Le·h]**, every step rounded to float in that order. The quad is white, drawn in
  render mode 0x1f (the pick target).
- Changed: `linkQuad` is a float port of FUN_180bcdeb0 (uses `lib/vmap/angles-f32.ts angleMatrixF`); the
  NavLinkShape triangles and outline already match FUN_181417290 / FUN_181417670.
- Tests: `nav-link.test.ts` (new corner order; a yaw-180 locatorangles case; every coordinate is a float; a
  zero-length link). Doc: OVERLAYS_NAV_DETAIL.md §2.5.

## 2. Cordon entity test — `web/src/features/cordons/cordon-visibility.ts:10` (as it was)

- Was: `[I]` "helper boxes": every entity was tested by its box against the cordon OBB.
- Decompiled: CMapEntity::vf132 0x180895370; every entity helper's vf 0x1e0 = 0x18009db60 (`xor al, al; ret`, read
  from each helper vtable's slot 60); GD class type table 0x1821b97c0; origin test 0x180c38fe0 (world → cordon local
  through 0x180bf4fa0 / 0x180bfde00 → 0x180bfcfe0, float, NaN passes through comiss).
- Hammer: entities whose GD class type is 4 (point), 6 (npc), 7 (filter), 8 (move), 9 (keyframe), 13 (navlink) or
  14 (choreoanchor) are inside when their **origin** is inside the cordon box (bounds inclusive); every other class
  uses the node bounds (+0x134) overlap; helpers add nothing through vf 0x1e0 (corrected 2026-12-24: `sweptplayerhull`
  does, 0x1802c1330 on +0x134).
- Changed: `originInCordon` (float port, exported), `ORIGIN_TYPES`, entity / light nodes with a class go through the
  origin test or the node-bounds test (`nodeBounds` with the FGD and model lookups); the cache is keyed on the FGD
  and the loaded models too. Callers unchanged.
- Tests: `cordon-visibility.test.ts` (point class at 140 hidden, at 128 kept; a path class kept by its default ±8
  bounds, hidden at 600; `originInCordon` on a yaw-45 cordon, NaN passes). Doc: BUILD_TONEMAP_MISC.md cordon section.

## 3. Nav mesh transform — `web/src/features/nav/components/NavMeshNode.tsx:28` (as it was)

- Was: "the nav mesh is in world space; the node's own transform does not move it [I]".
- Decompiled: CMapNavData::vf2 0x180b2a010, FUN_180b30de0, FUN_180b9a690, the area writer FUN_180b2c180 (corners from
  FUN_18122cf00); xrefs to PushTransform 0x18141e940 / 0x18141e950 (73 / 9 callers; vf2 is not one of them).
- Hammer: vf2 pushes no transform of its own; each buffer is drawn with the render context's matrix-stack top
  (ctx+0xcc + (ctx+0xc8 − 1)·0x30), and the corners are the CNavMesh's as stored, with no node origin added. So in
  place the mesh is in world space and the node's origin / angles never move it; drawn through an instance it takes
  the path matrix (the stack top there, INSTANCES_OVERLAYS.md §1.1).
- Changed: `features/nav/nav-path.ts navPathMatrix` (a copy's path matrix, nested paths composed; null in place),
  applied as the group's matrix by NavMeshNode. Before, an instance copy of a CMapNavData drew the mesh in place.
- Tests: `nav-path.test.ts` (no matrix in place; a copy's matrix is its path, not its origin). Doc:
  OVERLAYS_NAV_DETAIL.md §2 "Transform".

## 4. (comment-only) Overlay drop selection — `web/src/features/static-overlays/overlay-drop.ts:11` (as it was)

- Was: an `[I]`-style note that the drop's selection / undo path was untraced ("0x18086e390").
- Decompiled: drag start FUN_1801793f0 → FUN_180890cc0(set, list, 1, 1) → 0x1808a3060 mode 1 (vf 0xb8 clear,
  vf 0x38 add); drop 0x18017faa0 ("Drag and Drop Object"); 0x18086e390(history, list, 1) and its walk
  0x180864a30 / 0x180864f00 over the +0x1f8 children.
- Hammer: the created nodes are selected by the drag start (clear, then add each); 0x18086e390 only hands each
  created node and its descendants to the open undo record (or the node's vf 0x58 when not recording).
- Changed: the comment in overlay-drop.ts and DECALS.md. The behaviour was already right (asset-drop's
  drop-session.ts, outside this area); no code changed, so this is not counted as a behaviour item.

## 5. Overlay panel Shading Roughness / Metalness — `web/src/features/static-overlays/overlay-panel.ts:8` (as it was)

- Was: "[I: which struct member the Shading Roughness / Metalness sliders write (RoughnessValue / MetalnessValue are
  not in shipped overlays' structs); kept as panel state.]"
- Decompiled: panel ctor 0x1802a3030 (rows, connects, initial values: 0.875 / 0.125 at 0x181e51c58 / 0x181e51c30,
  setHidden at 0x1802a4d0f / 0x1802a5437), the moc slot table (0x180087c70 and the method-name string table),
  slots 9–14 0x1802a8890 / 0x1802a8ba0 / 0x1802a8f60 / 0x1802a7930 / 0x1802a7c40 / 0x1802a8000, OnOverrideChanged
  0x1802aae20 (connected to stateChanged(int) of both check boxes), FUN_1803b5240 (mode → member), the refresh
  FUN_1802abc00 and its callers 0x1803b1340 / FUN_1802a6790 / FUN_1803b34e0.
- Hammer: Roughness shares the OnRoughnessBrightness* slots and writes RoughnessBrightness (+0x3c80); Metalness
  shares OnRoughnessContrast* and writes RoughnessContrast (+0x3c84). They replace Brightness / Contrast while
  Value Override is checked; OnOverrideChanged writes both overrides and then the shown edits' values. Slider →
  float(v)/14 and the shown edit gets number(v,'f',2); editingFinished → toFloat(shown edit), the shown slider gets
  (int)(v·14f); slider release reads the shown Metalness / Contrast edit for both pairs (Hammer's own copy for the
  Brightness pair). Writes go to the brush in Create, to each selected overlay with its own "Copy Adjustment Params"
  record in Localize, nowhere in Delete. The refresh sets the check boxes (their change runs OnOverrideChanged) and
  only the Brightness / Contrast widgets.
- Changed: new `overlay-shading.ts` (widget state, the six slots, OnOverrideChanged, refresh cases 2 / 8 / 4 / 5);
  `overlay-panel.ts` rows map Roughness / Metalness to their members; `OverlayToolPanel.tsx` draws the shown rows;
  Localize pick refreshes after selecting (0x1803b1340 order).
- Tests: `overlay-shading.test.ts` (Qt number / toFloat / slider truncation; initial widgets; override writes;
  slider, release and edit; refresh). Doc: OVERLAYS_NAV_DETAIL.md §6 "Shading rows".

## 6. Overlay model targets — `web/src/features/static-overlays/model-triangles.ts:11` (as it was)

- Was: "The model an entity shows, by its `model` key [I: Hammer asks the class's model helper; a class that names
  its model in the FGD is not a projection target here]".
- Decompiled: CMapNode::vf227 0x180855520 (helpers' vf62 at +0x1f0), the slot 62 of every model helper class
  (CModelHelper / CDotaObstructionHelper / CVDataModelHelper 0x1807e91a0; CGameItemModelHelper 0x18009db60),
  CModelHelper::vf62 0x1807e91a0 (+0xb0, +0xb8, +0x9c), FUN_181434000 (flag tests), the +0x9c writers (binary scan:
  only vf42 0x180820bf0, called from 0x180820290 / 0x180820d20 with vf43 0x180820c00's result), CMapEntity vf 0x738
  = 0x180089680 (true).
- Hammer: an entity gives triangles only through its CModelHelper (factory of editormodel / studio / studioprop /
  model) when +0xb0 is clear (not `editormodel`, no KV3 `editorobject`) and its model instance exists; +0x9c is the
  helper's vf43 visibility, which for such a helper is the entity's own visibility (already required by vf227).
  The model is the helper's: its named argument, else the `model` key.
- Changed: `projectionModel(n, classOf)` (modelHelperOf + modelIsEditorObject); overlay-gather `isTarget`,
  overlay-targets (lists rebuilt when the FGD changes), `projectOverlay(…, classOf)`, OverlayProjection's model
  requests. `entityModel` stays for the decals' depth stand-in (decal-targets.ts).
- Tests: `overlay-projection.test.ts` (a `model()` class projects; a class naming its model without a `model` key
  projects; an `editormodel` class does not), `overlay-gather.test.ts` (no class → no target).

## 7. Overlay target box tests — `web/src/features/static-overlays/overlay-projection.ts:173` (as it was)

**Was:** "in mode 3 … the box is not applied when projectionFar <= 0 [I]", and every target triangle was kept when
its bounds met the box.

**Read:** CStaticOverlayInstanceUpdateJob::vf2 0x180908ac0 passes 0xbf (bit 3) only in mode 3 with far <= 0. Bit 3
skips CMapNode::vf227's node box test and CMapMeshBase::vf191's face filter; models are box-tested in every mode.
- FUN_1808d1940 (mesh face filter, disasm 0x1808d1940..0x1808d1e30): per face from its first half-edge, each head
  vertex through the node matrix (0x180bfde00 → 0x180bfcfe0); one inside the box (0x18086d6c0, inclusive) passes
  the face; with a subdivision level (+0x1b38 of the first corner) each corner's displaced grid (0x180d03d80, 0x121)
  too; else the points' bounds (minss / maxss from ±FLT_MAX) must overlap the box strictly (0x18086d7d0).
- FUN_181434000: centre = (min + max)·0.5, half = max − centre; valid box (max >= min) → FUN_180bfe8d0(centre, half,
  a, b, c, 0) per triangle; an invalid box keeps them all.
- FUN_180bfe8d0 (disasm 0x180bfe8d0..0x180bff47a): float SAT — per-axis extents, 9 edge-cross axes on edges
  normalised with the 1e-17 / 1e17 window (0x180bfcdf0 beyond, zero stays zero), the plane of e0 × e2.

**Changed:** `tri-box.ts` (FUN_180bfe8d0, boxCentreHalf), `face-filter.ts` (FUN_1808d1940, 0x18086d6c0,
0x18086d7d0), `gatherTargets(…, filterMeshes)`; projectOverlay always builds the box. OVERLAYS_NAV_DETAIL.md §1.2
"Box tests". **Tests:** `tri-box.test.ts`, `face-filter.test.ts`. **Perf:** per face a few float ops; no change in kind.
Note: the model triangles' positions (model-triangles.ts) and the mesh fan triangles are still built in double and
by the port's own fan; those are other items (vf191's triangle output, FUN_181448760), not this box test.

## 8. Selection set drop marker — `web/src/features/selection-sets/components/SelectionSets.tsx:50` (as it was)

**Was:** "[I] the drop marker's look: the style's PE_IndicatorItemViewItemDrop drawing in Hammer's tools style was not
read."

**Read:** Hammer's only drop-indicator override, CQHighlightDropProxyStyle::drawPrimitive 0x18022c1e0 (PE 0x2b: a
white 1 px box across the whole row, nothing for lines), is set only on the Outliner's tree view (0x18022da10). The
selection set tree uses the application style CQSource2Style (QProxyStyle over QWindowsStyle, no drawPrimitive), so
Qt 5.15.2 QCommonStyle draws it: height 0 → drawLine(topLeft, topRight), else drawRect. The pen is the viewport
painter's initial one (QWidget::initPainter: QPen(palette brush of foregroundRole(), 1); viewport background Base →
foreground Text). The rect is QAbstractItemView::dragMoveEvent's: above QRect(left, top, w, 0), below
QRect(left, bottom + 1, w, 0), on the cell's visualRect (the tree column without its indentation); position margin
qBound(2, qRound(h / 5.5), 12), `on` needs QRect::contains(pos, true), else the viewport.

**Changed:** `selection-sets/drop-indicator.ts` (position, indicator pixels), SelectionSets.tsx (per-cell rect, the
marker in the palette's Text role). SELECTION.md §8.5. **Tests:** `drop-indicator.test.ts`. **Perf:** none (drag only).

## 9. Edit > Replace — `web/src/features/edit/find-replace.ts:24` (as it was)

**Was:** "HammerApp/EditReplace 0x180124770: the modeless Replace dialog over entity key values [I]" (a regex
search over every key but classname, cycling the entity list; "Visible objects only" a third radio).

**Read:** Cmd_EditReplace 0x180124770 (dialog made once at app window +0x590, vf 0x190, raise); CQSearchReplaceDialog
ctor 0x180243a30 (widgets +0x30..+0x60, nothing checked), vf 0x190 0x1802445b0 (radio by 0x1808a0120, restart flag
+0x68), qt_metacall 0x18007d4a0 (slots → FUN_180244710(0 / 1 / 2)); FUN_180244710 (static search state, restart on a
changed find text, the root test then the walk, "Replace Text" records, the two messages through 0x18089c2c0 →
0x180127420 information box); FUN_180244620; FUN_180243170 (match); FUN_180243640 (replace); FUN_180242f70
(disassembled: whole-word equality incl. the stricmp fall-through, else the first occurrence); the iterator
0x180864f00 (mode 0 post-order, flag 1, 0x20 levels) and 0x18089fca0 / FUN_180860300 (selection list); connection
accessors 0x1809a04f0 / 0x1809a0350 / 0x18099fb80 and setters 0x1809a15b0 / 0x1809a11e0; edit root 0x180885640;
selection 0x180890cb0 → 0x1808a2f10 (object set vf89 refuses the world); CenterViews 0x180147140;
EventGameDataKeysReplaced_t (0x180244e10, the browser's store subscriptions do its work).

**Changed:** `edit/entity-replace.ts`, `edit/entity-replace-walk.ts`, `edit/find-replace.ts`,
`edit/components/replace-dialog.tsx`; `entities/entity-keys.ts` (keySet / classSet / reapplyAutoMaterials shared
with the Properties pane). UI.md. **Tests:** `entity-replace.test.ts`. **Perf:** per click one O(nodes) child map,
then the walk; edits touch only the replaced nodes. Note: with a prefab open the walk's root is the edit root, a
CMapGroup stand-in (prefab-content.ts) that carries no worldspawn keys, so the prefab world's own keys are not
searched; that is the prefab data model's gap, not this port's.

## Tried, not closed

- **path-nodes.ts selected look** (closed 2026-12-24: ported, HELPERS_LIGHTS.md §2.8) (FUN_180826d40, fully decompiled and disassembled). Finding: the existing `[D]`
  header is wrong. Hammer draws two point markers (0x181415920, **shape 6 = handle_edged_circle**): first colour =
  node selected (+0x1f0 ≠ 0) ? the settings colour DAT_1824c95bc : 0xffffffff, size (ortho ? 4 : 5) + selected, flags
  (b0 = selected or [parent is a CMapPath and (FUN_1808656c0: a child selected, or FUN_18085d3a0: an entry of the
  path's +0x2e8 / +0x2f0 list selected)], 0, 1), in layer 0xb when ortho and FUN_18141e240; then a black point size
  (ortho ? 3 : 4) + selected, flags (0, 0, 0); the 5×5 sphere is drawn in **render mode 0x1f (pick only)**, so it is
  invisible. The whole is skipped when FUN_1808479f0(settings) and FUN_18141e240(ctx). Not closed: the port draws
  the spheres visibly and a yellow point. Read since: handle_edged_circle(_translucent).vmat = tools_sprite,
  F_TEXTURED, F_ALPHA_TEST 2, F_PER_POINT_SIZE, alpha reference 0.3 (translucent: 0.01, F_TRANSLUCENT), g_tColorC
  `materials/tools/handle_edged_circle_tga_27051ad6.vtex` (32×32 DXT5, 4 mips, sRGB read: a white disc with a dark
  rim); its pixel program is vertex colour × texture, discard below the reference, alpha 1 when opaque. The path's
  +0x2e8 / +0x2f0 list holds the CMapNodeReference objects that resolve to it (FUN_180b6fb90 → FUN_18085c990), and
  "GetClassName" returns the reference's owner (+0x18): b0 is set when a node pinned to the path (transform pin), a
  CMapDeformerPath targeting it or a smart prop referencing it is selected. FUN_18141e240 is "the view draws
  wireframe" (I_CLOSED_G21_BACKUPS.md §2), FUN_1808479f0 Show Collision Models. Still open: the draw order of the
  translucent first marker against the opaque black one (they go to different pipelines; the tool builders' flush
  order and the ToolsRenderLayer of layer 0xb were not read), and the view's render mode is not handed to the
  helper layer (Scene.tsx, outside this area).
- **overlay-projection.ts grouping (FUN_180b9c8e0)**: read: one sub-instance per material slot in slot order
  (+0x3448), each FUN_180cc99d0(mesh, 1, …, i): faces of material i in handle order, skipping faces whose flags
  (+0x2fda) & 7 or whose slot flag word & 5 (UpdateMaterialVisibility) is set; material FUN_1808da9c0(mesh, i),
  replaced by FUN_180b9c010(param_3, i) when set; the subdivided mesh first when FUN_180d04a30. Not closed: the slot
  flags of a CMapStaticOverlay are set only on add (CMapMeshBase::vf69; SetMaterialFilter skips it, vf39 = 0), so the
  port would need that history. Read since: FUN_180b9c010(p, i) = FUN_180bf3370(p+0x170): entry i of a pointer
  list (count +0x188, data +0x190), null past its end; vf69 0x1808ed8a0 sets the mask (bit 0 hideTools or a tile
  world without Vis preview, bit 1 Vis preview) and runs UpdateMaterialVisibility, which vtable slot 181
  (0x1808f07e0) runs again; the overlay's mask is never rewritten after its add.
- **nav-mesh.ts hull / source**: FUN_180b2c180 draws every area of the CNavMesh it holds (no hull test;
  FUN_18122ccc0 / FUN_18122cd20 / FUN_18122cf00 read the area list as is), so which hulls are drawn depends on what
  that CNavMesh holds; its writer was not found (scan for stores to +0x9f0 near CMapNavData found none). The tool's
  debug pipeline loads `<map>.nav` from the map's own vpk (FUN_180345730), which is not CMapNavData's load.
- **map-check references**: still blocked on CModelHelper's material registrations (I_CLOSED_G21_ENTITIES.md §5).
- **deformer-commands.ts texcoords / deformer-create.ts +0x14c / node-bounds-f32.ts deformer branch**: the first is
  the browser's no-stored-UV state (Hammer always stores texcoords; ApplyDeformer 0x1808b9670 leaves them), the other
  two need the lattice point space (FUN_180c23cb0 / FUN_180c286f0), not read.
- **decal-targets.ts MODEL_REACH**: browser machinery (the engine decal reads the depth buffer); not an RE item.
- **decal-material.ts blend states**: csgo_projected_decals has no blend RenderState (its .vfx sets only the stencil
  and depth states); every compiled combo of S_BLEND_MODE 0..3 has blending off (thumbsrv --shader-src --states:
  BlendEnable word 0, Src/Dest words SrcAlpha / InvSrcAlpha unused). The blend comes from the engine's decal layer,
  outside hammer.dll and the shader; not closable here. **Closed 2026-12-23, and this was wrong**: the _psrs program has a
  BlendStateDesc per S_BLEND_MODE (DECALS.md §3); `--states` shows the default block only.
- **overlay-template.ts**: CMapStaticOverlay's factory 0x1808fbc40 gives +0x3c40 = 128.0, +0x3c4c = 90.0, the
  adjust struct 0.5 / 0.5 / false / 1.0 / 0.5 / 0.5 / 1.0 / 0.75 / true (matching the template); the mesh attributes
  (FUN_1808ff430 and its bases) were not mapped to their names, so not closed.
- **collision welding** (collision-geometry.ts openEdges): the polysoup is built outside hammer.dll:
  FUN_180aaf7c0 calls `VPhysics2_Interface_001` (hammer 0x182737dd0, table 0x181a3c1b0) vf 0x238 → vphysics2
  0x180072610 → RnMeshCreate (export, vphysics2_20261124 0x1ad8a0). Default options (no options pointer): weld on,
  tolerance −1 → 0.03125, no simplification; the chain is FUN_180382dc0 (import, 3 floats, index stride 3),
  FUN_180383b00 (weld, 347 lines with FUN_180383300 / FUN_180382ee0 / FUN_1803868a0), degenerate removal, then the
  RnMesh build whose neighbour table FUN_181264630 reads. Not ported (several long functions in another DLL).
- **overlay-template.ts**: the attributes are tool attrs: CMapStaticOverlay::AddToolAttrs 0x180904a50 (static
  CConcreteToolAttr objects with getter / setter functions, e.g. projectionFar FUN_180906fa0), the mesh ones in
  FUN_1809b1460 (smoothingAngle, renderAmt, physicsType, tintColor) and FUN_1808f4b60 (bakelighting, disableShadows,
  fademindist). Mapping each getter to its member and the factory / FUN_1808ff430 defaults was not finished.
- **EntityReportDialog asset filter**: needs the asset-type filter widget and the models' material registrations
  (CModelHelper, blocked as map-check references). **quick-hide R**: needs per-prefab selection-set lists (the
  browser keeps one list per session). Not started.

## Independent check, 2026-12-24

Second check of every row by another agent (branch `recheck-g22`), reading the decompile again (hammer.dll 20261112).

| item | verdict | read / not read |
| --- | --- | --- |
| Nav link quad | holds | 0x180bcdeb0 |
| Cordon entity test | holds | 0x180895370, 0x180c38fe0, 0x180bf4fa0, 0x180bfcfe0. `g27-all` fixes a hole for CSweptPlayerHullHelper (0x1802c1330, not read) |
| Nav mesh transform | holds | 0x180b2a010, 0x180b30de0, 0x180b9a690, 0x180b2c180 (vertices stored without a transform) |
| Overlay drop selection | holds | 0x1801793f0, 0x18017faa0, 0x18086e390 |
| Overlay panel shading rows | **fixed** (73173e0a) | 0x1802a8890, 0x1802a8ba0, 0x1802a8f60, 0x1802a7930, 0x1802a7c40, 0x1802a8000, 0x1802aae20, 0x1803b5240, key lines of 0x1803b1340 and 0x1802abc00, 0x18086dd10, 0x18086e390, 0x18152b0b0, 0x18152b060 |
| Overlay model targets | holds | 0x180855520, 0x1807e91a0, 0x181434000 (most), 0x180820bf0, 0x180820c00 |
| Overlay target box tests | holds | 0x180908ac0, 0x1808d1940, 0x180bfe8d0 whole, compared line by line. Not read: 0x180bfcdf0. No emulator run was made |
| Drop marker | holds | 0x18022c1e0. The Qt 5.15 part from knowledge, not from its source or binary |
| Edit > Replace | **not closed**, two bugs | 0x180124770, 0x180243a30, 0x1802445b0, 0x180244710 (most), 0x180243170, 0x180243640, 0x180242f70, 0x180864f00, 0x18089fca0, 0x180860300 (most), 0x1808a0120, 0x1809a15b0, 0x1809a11e0, 0x180147140, tier0 0x180008e50 |

**Shading rows.** An edit in Localize mode (0x1802a8f60) records the target overlay first, as its own undo step
"MaterialAdjustParams Changed" (0x1802a8000), before "Copy Adjustment Params". The port made only the second. For
OVERLAYS_NAV_DETAIL.md §6 "Shading rows" (changed on `g28-rest`, so not edited here): "In Localize an edit first records
the target, 'MaterialAdjustParams Changed' (0x1802a8f60, 0x1802a8000); an unchanged record is kept, so Undo has both."

**Edit > Replace**, both fixed since on `with-g27` (`entity-replace.ts` findAt, `find-replace.ts` replaceOne):

- A (damages content): an empty "Find what" with "Case sensitive" off matches nothing in Hammer: V_stristr_fast(text, "")
  returns null (tier0 0x180008e50 compares each letter with the terminator). The port's `includes('')` matches every
  string, so Replace All puts the replacement in front of every value, name, target and parameter. In
  `features/edit/entity-replace.ts` (fold = `lower`, `asciiFold` on `g27-all`): `textMatches` must end with
  `return o.caseSensitive ? v.includes(o.find) : o.find !== '' && fold(v).includes(fold(o.find))`, and `replaceText` must
  use `const i = o.caseSensitive ? v.indexOf(o.find) : o.find === '' ? -1 : fold(v).indexOf(fold(o.find))`. Test: with
  `find: ''` and `caseSensitive: false`, `textMatches('abc', …)` is false and `replaceText` gives null. With Case
  sensitive on, strstr matches "" in Hammer too (0x181593968 is strstr; its body was not read).
- B: Replace All after Find Next opens no record; MarkElement joins the last undo group, or opens one without a name when
  the history is empty. The port's `editNodes(null, …)` cannot be undone with an empty history. In `find-replace.ts`
  `replaceOne`: `const desc = recorded ? 'Replace Text' : S().undo.length ? null : ''`, and for the world
  `if (desc !== null) S().editWorld(desc, next)`.

The rows under "Tried, not closed" were not checked.
