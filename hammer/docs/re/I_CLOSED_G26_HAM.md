# G26 [I] items, batch HAM (2026-12-23)

Closed by reading the binary; the port does what was read. Addresses are hammer.dll 20261112 unless another module is named.

| # | marker (at c34be689) | read | answer | port |
|---|---|---|---|---|
| 1 (narrowed, see Second check) | `paint/material-info.ts:30` `asks`, PAINT.md 23-28 | 0x1808ea6c0, 0x181440e20, 0x1808b49a0, 0x1808e4440, 0x1808b5a80, 0x1808eaac0 and its 13 call sites, 0x1808e2c30, 0x180ce2750 | the material's vertex input semantics decide, for table rows 0..2; the refresh also runs at the end of any operation that removed a face, and for every mesh made or copied | `lib/mesh/material-refresh.ts`, `materials/material-inputs.ts`, `stores/editor/made-nodes.ts`, `op-face-flags.ts`, the assign, hotspot, clip, overlay, import, merge and load paths; the texture channel 1 rule with it ([O] in COLLISION_SUBDIV_UV.md §3.3) |
| 2 | MESH.md §4.23, the refresh after Merge Meshes | 0x1808e0750 (0x1808e0a0f); other callers of 0x1808ea6c0: 0x180192e90, 0x1808ea910 | the same refresh, before the weld | `merge-mesh.ts`, `flood.ts` |
| 14 | MESH.md:3448 Fill Hole's enable rule | 0x1803686b2 (command entry), 0x18027e280, 0x18036b500, 0x180916ba0, 0x180925660, 0x180287290, 0x1802b35a0 | no enable callback on the command; button and menu item need one open selected edge | the menu was right; the tool panels' buttons counted objects instead of the tool's own components: `tools/panel-enable.ts` (edges, open edges, faces, vertices) |
| 7 | `quick-hide/quick-hide-sets.ts:11` R = the open prefab's own root | 0x18088e180, 0x180885690, 0x180931a90, 0x1808786a0, 0x180249890, 0x18086f370 | R's sets are the prefab map's, for every set command and the pane, not only this one | an open prefab's sets and flags are read from its map, shown, changed and saved there; the session's come back on exit: `instances/prefab-sets.ts` |
| 8 (confirmed, see Audit) | `sessions/load-session.ts:72` the bus's int +0x50 | ctor 0x180886800; every store of the pointer (0x180132cc7 session +0xb0, 0x180876af2 doc +0x18, 0x180888247 root +0x98, 0x18012635a → global 0x1824c2060, getter 0x1806bb030); every dword write at +0x50 in .text through a pointer loaded from those places, and every inc / dec / add / sub / load-change-store at +0x50 | no writer: it stays 0 and the post always runs | none (the port already posts always) |
| 10 | `viewport/material-texture.ts:34` the material handle's error flag | resourcesystem.dll (installed build): 0x180008220 (failed load: flags +0x18 \|= 0x83, data = the type's error resource; callers 0x1800073fa, 0x180007a17, 0x180007a3b, 0x180008161), 0x1800081d6 (loaded: bit 1 cleared); hammer 0x1808c6200, 0x1809eaf30, 0x1809eae00 | set when the material's file is missing or fails to load; the world size is then trunc(128 / scale) = 1024 and the texture size 8192 | a material the server answers 404 for takes that size; mesh copies use the same size as the views (they fell back to 512) |
| 9 (narrowed, see Audit) | `viewport/scene-render-modes.ts:18` the Asset Tag View's colours | 0x1801773f0, 0x180b9b1a0, 0x181437b00 (0x181438332), 0x180a9d980, 0x180a9db60, 0x180a9e620, 0x1801ed5a0; the ToolsVis pixel programs' branch `g_nToolsVisMode == 60`; the shader variable table (g_vFlatOverlayColor default 1, 0, 1) | the list is hammer_asset_tag_visualizations.txt, which CS2 does not ship; every colour is then 0xffff00ff (magenta), and the menu row and submenu are hidden | the drawing was right (the programs' default); the menu row is hidden now (`viewport/view-menu.ts` `HIDDEN_ROW`) |
| 13 (confirmed, see Audit) | DISPLACEMENT_TERRAIN.md 638, 886, 887, 921, 1024, 1040, 1062 | 0x1802ea760 (Paint end), 0x1803b8f70, 0x1803b9070, 0x1803b9180, 0x1803b87f0, 0x180106e00, 0x180258d70, 0x180258d80, 0x180b47770, 0x180b47d60, 0x180afec30, 0x180ae1340, 0x180ae0230, 0x180ae1f70, 0x180added0; also 0x1803ba920 | the stroke ends in 0x1802ea760; brush +0x1c / +0x20 are never read; the preview is a 512 square; a paintable layer has 1 float per sample and 256 x 256 samples by default; the terrain grid's sizes and colours | none: `paintEnd` already does 0x1802ea760, and the terrain tool does not exist in CS2 (so there is no port side) |
| 16 | OVERLAYS_NAV_DETAIL.md 282, 594, 596, 854 | 0x1808fcde0, 0x1808fd010, 0x1808fd4d0, 0x18141e240 → 0x18016b370, 0x18141e220, 0x181420ba0, 0x1803b1340, 0x1803afcb0, 0x1803b5d10, 0x180860300, 0x180c38280, 0x181420e60; 0x18124e620, 0x181243c70, 0x18124f1f0, 0x181232980, 0x181244e10; 0x180908ac0, 0x180b9fe50, 0x180b9cd40, csgo_static_overlay's and csgo_lightmappedgeneric's vertex programs | 282: every view but a wireframe one; a wireframe view draws the source mesh; the hit test takes the source mesh only with Overlay Shapes. 594 / 596: +0x40 is the file's word & 0x7f002; +0x48 is runtime state whose 0x2000 comes from the polygon's movable mesh int. 854: a packed u32 in a vertex stream no overlay shader reads: no visible effect | `static-overlays/overlay-drawing.ts`, `StaticOverlayNode.tsx` (wire views, picking, volume not in 2D), `overlay-cursor.ts` (the tool's own pick); tests `overlay-drawing.test.ts`, `overlay-cursor.test.ts`. Nav and 854: the port was right, the notes corrected |
| 15 (narrowed, see Audit) | SELECTION.md 458 the lasso's depth buffer (0x18015d140) | 0x18015ccb0, 0x18015d140, 0x180cc7fa0, 0x180ccf5b0, 0x18015d610, 0x181425700, 0x180c33e40, 0x180c33240, 0x180c336a0, 0x180bff510, 0x181426810, 0x180bfb320, 0x181426270 (0x181425130, 0x181425360, 0x181424850, 0x181424a90, 0x181424f00, 0x181424cd0 and their sorters), 0x181426b50, 0x181426f50, 0x181426df0, 0x181426450, 0x1814284f0, 0x181428620, 0x181425f30, 0x181428ca0, 0x1814280d0, 0x181425da0; vf64 0x1803925b0, 0x18036a8b0, 0x18037f510 | rasteriser, clip, compare and occluders as in SELECTION.md §3.5; models occlude too | the component box / lasso is a new port of all of it (it cast rays at centres). Checked bit for bit against the binary's code in unicorn: 52 depth buffers, 6,240 point / segment / polygon / box tests, 0 different. ModelDoc's shared `lasso-raster.ts` had the same three misreadings (edge start, z ≥ 0, distances divided by w) and is corrected after 0x180b1f8c0, 0x180b1efd0, 0x180b1d060 |
| 5 | WORKPLANE.md 86 the Work Plane tool's gizmo (drei's, snapping "equivalence argued") | 0x1803cba40, 0x1803cb9b0, 0x1803cb190, 0x1803cb2b0, 0x1803cb360, 0x1806b6ea0, 0x1800b3940, 0x1800b3960, 0x1800cfcb0, 0x1800cfaf0, 0x1800cf970, 0x18090b5f0, 0x1808af070, 0x180925000, 0x1806bfbd0, 0x1806bf6c0 | the same translate / rotate helpers as every tool, on the plane's to-world; the grid is the document's plane as the last tick left it (local space: the gizmo's matrix of the press), so the drei equivalence was wrong for snapping switched mid-drag, for turns (truncate, not round) and for the handles | `work-plane-gizmo.ts` target on the ported gizmos; TranslateGizmo and move-selected snap on the plane's origin with world axes too, the centre handle on the gizmo's matrix in local space |
| 11 | LocalWorkplaneButton.tsx:3 the button's placement | 0x1801f1690, 0x181316dc0, 0x1801cbbd0, 0x1801cba20, 0x1801cb0c0, 0x1801cb2b0, 0x1801cc3a0, 0x1801cc460, 0x1801cc4f0, 0x1801cc5c0, 0x1801cc650, 0x180138510, 0x180138ad0, 0x180147d90, 0x180890e70, 0x18098cea0, 0x18098ced0, 0x180994280, 0x180994310, 0x1809dbd80, 0x1809dbdb0, 0x180a2e090, 0x180a2e670, 0x180a29d50, 0x180a271b0, 0x180a27230 | it sits at the end of the instance path bar, a 28 px bar under the "Layout:" bar that shows while a scope is open; the bar holds the path buttons, and other tools when a deformer is open | the whole bar ported (`InstancePathBar.tsx`, `DeformerPathTools.tsx`), with the lattice's cage flag; the old button removed; the scope stack keeps an open deformer's current node (Alt+D read an old one) |
| 6 | `map-check/map-check-references.ts:17` the model helper's materials, a smart prop's parts, a mesh's scene-object containers | 0x1807e6fc0, 0x1810aa360, 0x180b6ace0, 0x1810ab340, 0x1810ab630, 0x1807ef0f0, 0x1809e8060, 0x1809e80c0, 0x1809e5410, 0x1809e2a20, 0x1808f0270, 0x1808f43b0, 0x180b9c010, 0x180bf3370, 0x180bf3ce0, 0x180b9bfa0, 0x180ae7d50, 0x1809740b0; resourcesystem.dll (installed build) 0x180017310, 0x180017330, 0x180016540; meshsystem.dll 0x18000125a | every material of every LOD, each once: the `materialoverride` for all, else the `skin` group's, else its own; a smart prop part gives its model name and that model's own list; a `materialoverride` that does not load is kept (the old note was wrong); a mesh's containers hold replacements only for Dota tile meshes and tile grids, so nothing in CS2 | `models/model-materials.ts`, `smart-props/smart-prop-models.ts`, `map-check/map-check-models.ts`; the check and the Entity Report's asset filter register them; the check waits for the lists |

## Confirmed

The port already did this; the note is now read, not inferred.

| # | marker (at c34be689) | read | answer |
|---|---|---|---|
| 17 | PAINT.md ~814, the link to `g_nToolsVisMode` | 0x1801773f0, 0x1801774e7, 0x18017757a, 0x18144abf0, 0x1801ec110, 0x1801ee520, 0x1801ee5a0, 0x1803529f0, 0x18034be20 | none: only the view's attribute writer and the Tools Visualization Mode list set ToolsVisMode; Highlight Paintable Selection writes the tool's flags +0x220..+0x223 and asks for a redraw |

## Not closed

| # | marker | what is read or ported | what is left |
|---|---|---|---|
| 4 | `tonemap/tonemap-params.ts:33`, BUILD_TONEMAP_MISC.md 336 | the volume list's order is followed through load, add, delete, class change, reparent and undo (`tonemap/volume-order.ts`; 0x18019fc10, 0x18019fae0, 0x18088c530, 0x18084ffc0, 0x1808991e0, 0x180887da0, 0x1808967a0, 0x180898bb0, 0x18084f8e0, 0x18152bcb0, 0x18152bb50) | the order among several volumes one undo step restores (the reverse of the record order, which the port's undo record does not hold), and a volume recorded in a group without a change |
| 3 | `session-switch/session-switch.ts:24`, SESSIONS.md §8 item 2 | the four slots of every tool (SESSIONS.md §3.1); a switch calls vf23, then vf47 and vf21, with no undo record and no commit. The note "the effect is the same" was wrong | the port: the browser still changes the tool at a switch. It needs vf21 / vf23 as functions of each tool, tool state per session, and quiet `activeTool` subscribers |
| 12 | `entity-io/io-style.ts:34` | the collector, the world list and its writers, the name filter, the context's world and the map-variable set (I_CLOSED_G21_ENTITIES.md §3c); two notes corrected (own world, one world per prefab) | the port, on top of the map variables of the unmerged branch claude/g25-with-g24; what Mark does with a node of a prefab's world is not read |

## Second check (branch i-items-g26-ham-verify)

A second agent opened the functions again and tried to refute each row. Counts after it: 12 closed, 1 confirmed, 1
narrowed (1), 3 not closed (3, 4, 12); the audit below changes them. Nothing of it was tried in a browser.

| # | verdict | what was wrong, and what stays open |
|---|---|---|
| 1 | incomplete, fixed; **narrowed** | the whole-mesh override material (+0x34e8), the refresh after undo / redo (0x1809a1cc0) and a removed stream's open sides (0x1808e4440) were missing. Left: PAINT.md, "Second check" |
| 2 | holds | 0x1808e0750 |
| 5 | holds | the Work Plane tool's gizmo is right. The pivot gizmo (0x1806c49c0, 0x1806c4480, 0x1806c4850) and MoveSelected (0x18035bd30) next to it were not, fixed. Outside the marker: scale / box gizmos on a plane that is only moved (WORKPLANE.md [O]) |
| 6 | incomplete, fixed; holds | several missing references of one node came in registration order; Hammer walks the table's slots (0x180bbc170, 0x18099d7f0): `map-check/resource-table.ts`, compared with the binary's code in unicorn |
| 7 | incomplete, fixed; holds | a closed prefab's copies showed what its map's selection sets hide (0x180891cd0 asks the node's own world, 0x18092da70) |
| 8 | holds | an independent byte scan of every add / inc / dec / xadd at a dword +0x50 found no writer; plain stores were covered by the first scan only |
| 9 | holds | no VPK or loose file of the install has the list. An addon that ships hammer_asset_tag_visualizations.txt would not be read by the port; see I_CLOSED_G28_VIEW.md |
| 10 | wrong when the server is unreachable, fixed; holds | a network failure counted as a missing material. The error flag was read in the installed resourcesystem.dll, not in the 20261112 build, which is not at hand |
| 11 | holds | label colour confirmed in Qt5Widgets.dll (QToolBar 0x1801a5f40 background role Button → ButtonText). Outside the marker: the same bar in the Map Properties popup (0x1801f6e00), and picking a closed lattice's points (DEFORMERS.md [O]) |
| 13 | holds, notes only | writer of +0x1f0 found (0x18086bf80). The CMapTerrain grid is documented, not drawn: only a map made by another game's Hammer can hold one |
| 14 | holds | 0x1803686b2, 0x18036b500 |
| 15 | wrong off devicePixelRatio 1, fixed; holds | polygon, padding, depth buffer and 2D scale are in device pixels (0x181422e20, 0x181425700); the camera's jitter is always 0 (0x180c31b70). Displaced grids are computed in doubles and rounded |
| 16 | wrong, fixed; holds | the cursor found hidden overlays (0x1808fc2c0 → 0x18090ac10 drops their surface), had no gathering box test (0x18086d7d0) and used three's 2D camera. The segment test ran in doubles: fixed in the audit |
| 17 | confirmed | 0xc6767b23 is used at four places in the binary, none in the paint code; 0x50e7f81d at none |
| 3 | not closed (**closed in round two**) | the tool table was compared with the binary's vtables: 29 rows, 0 different; 0x180137350 calls vf47 and vf21 |
| 4 | not closed | not checked again |
| 12 | not closed | the corrected notes hold (0x18092c780, 0x180885640, 0x180993330) |

## Audit (2026-12-23)

**8 closed** (2, 5, 6, 7, 10, 11, 14, 16), 3 confirmed (8, 13, 17), 3 narrowed (1, 9, 15), 3 not closed (3, 4, 12).

- **16, fixed:** 0x180c38280 was ported with a tolerance of 0.001 past both ends. That is only for a swept box: 0x1803afcb0 sets the
  segment's thin flag (+0x40 = 1, at 0x1803afe06), and the pad is then 0 (0x180c38538). So a hit past the far end counted.
  The segment test, the segment's bounds and the distance now run in float32 in the binary's order. The overlay's projected surface
  itself (`overlay-projection.ts`) is computed in doubles; that is not this row's question.
- **15, narrowed:** the depth buffer is bit-exact, but the displaced corners that go into it are computed in doubles
  (`subdivision-frame.ts`) and then rounded, so an occluder's vertex can be one float off. Closed with g27-all
  (2026-12-24): the grids are float32 in the dll's order, compared bit for bit (`subdivision-f32.test.ts`).
- **9, narrowed:** the colours of an addon's own hammer_asset_tag_visualizations.txt are not read.
- **8 and 13, confirmed:** the port changed nothing for them.

## Recheck (2026-12-24, branch recheck-g26)

| # | verdict | read in this check | what is left |
|---|---|---|---|
| 3 | not closed | the list and SESSIONS.md only; no function was opened | the port itself: vf21 / vf23 as functions of each tool, tool state per session |
| 4 | not closed; the rule holds (**closed in round two**) | 0x1808967a0, 0x180898bb0, 0x18084f8e0, 0x18152bcb0, 0x18152bb50, the start of 0x1808991e0 | see below |
| 6 | the port holds, **the row's wording is wrong** | 0x1808f0270, 0x1807e6fc0 (first 200 lines), 0x180b9c010, 0x180bf3370, 0x180b9bfa0, 0x180bf3ce0, 0x180bbc170, 0x1807ef0f0, 0x180865530, 0x180112210, 0x1806b70d0, 0x1806b6990, 0x1808685c0 | one detail, below |
| 8 | holds | ctor 0x180886800 sets +0x50 to 0. Every inc / dec / add 1 / sub 1 on a dword at +0x50 was listed again, and those at +0x48 as well, since the list object inside the bus starts at +8 (0x181484d00) and the first scan did not cover that form. Of the +0x48 hits only 0x1808a3580, in the document code's range, was opened: a selection cycle, not the bus | the other hits were not opened; the row's claim that none reaches the bus through a loaded pointer rests on the earlier scans |
| 9 | holds, stays narrowed (**answered in round two**) | 0x180a9d980: without a list the colour is -0xff01 = 0xffff00ff | an addon's own hammer_asset_tag_visualizations.txt |
| 12 | not closed | the list only | the port, on top of the map variables of `claude/g25-with-g24`; Mark with a prefab's world |

**4.** Undo applies the group's entries last to first; then a second loop, also last to first, calls slot +0x30 on each entry's object, and that is where the
volumes join the list again. So several volumes one step restores come back in the reverse of the record order. `tonemap/volume-order.ts` takes document
order. An exact port needs the undo record to hold the recorded nodes in order, with those recorded without a change. The undo record is part of
`stores/editor`, which other branches change.

**6, the wording that is right:** per material the `materialoverride` when there is one, else the material itself. When the result still is the model's own
material (also when the override names that same one), the `skin` group's replacement is taken. Then the `materialoverride` itself. The row says "the
`materialoverride` for all, else the `skin` group's, else its own", which is wrong for an override equal to the model's own material. The code does it
right (eb411b49).
Open detail: Hammer registers every slot of a mesh's material table (+0x38e0), the port only the slots a face uses. 0x1808e4960 (one direct
caller, in 0x1808eaac0) drops unused slots; whether an unused slot of a loaded file lives until the check: it does not, see round two.

## Recheck, round two (2026-12-24, branch recheck-g26)

| # | verdict | read | port |
|---|---|---|---|
| 3 | **closed** on g28-rest (d77eb314) | 0x180137890 (Deactivate: the tool's vf 0xb8, manipulators cleared, events with -1), 0x180137350 (Activate: +0x3c \|= 0x10, vf 0x178, vf 0xa8, events, reference update when 0x18097e020) | `session-switch/session-tools.ts` |
| 4 | **closed** | 0x18152b8c0, 0x18152aba0, 0x18152ad00, 0x18086e270, 0x18086e0a0, 0x18084f8e0, 0x18152bcb0, 0x18152bb50, 0x1808561a0, 0x180880d70, 0x18088efb0, 0x180887ef0, 0x18084f760 | ac0a23cf: `tonemap/volume-record.ts`, `volume-order.ts`. Entries last to first, a removed root with its children, then the state entries; work follows the edit trail |
| 6 | **closed**, the order was wrong | 0x1809a2aa0 → 0x1808eaac0 on both of its ways → 0x1808e4960 → 0x180cd8d80; 0x180cba990, 0x1808f0270 | 12204005: `lib/mesh/material-slots.ts` |
| 9 | **closed** (list, lookup, menu, the per-object colour) | 0x180135cf9 → 0x180a9db60, 0x180a9d980, 0x180a9e4a0, 0x1801ed5a0, 0x180079e40 → 0x180a9e590 | a8a0e9e0: `viewport/asset-tag-view.ts`, `view-menu.ts`, `ViewHeader.tsx`, `tools/thumbsrv/GameText.cs` (not built, the shared server not restarted) |
| 12 | **closed** | the port on the map variables: `io-worlds.ts`, `prefab-target-names.ts`, `io-style.ts`; Mark: `io-mark.ts` (0x180212560, 0x1802037b0) | in master since 67994eee, I_CLOSED_G21_ENTITIES.md §3c |

**6.** A load removes the slots no face uses, and the last slot takes the removed one's place, so the order changes. With an unused slot in a file, the nav build's and
the duplicate check's slot order differed from Hammer's. Done everywhere 2026-12-24: the reader compacts the table at load
(`polygon-mesh-reader.ts`), every refresh keeps it compact (`material-refresh.ts` `withCompactSlots`), the writer and Map Check take it from
`material-slots.ts`; `overlayFaces` (overlay-projection.ts) then reads a compact table. A face with material index -1 is not cleaned up by
0x1808e4960 (a signed compare: it counts at index -1, outside the array), so Hammer cannot hold one safely and the port needs no form for it.

**9.** The list is `hammer_asset_tag_visualizations.txt`, read with path id GAME, so an addon's copy comes before the game's. Format: `tag_visualizations` [{name,
fallback_color (0x808080), match_all_rejected_assets, rejected_color (ff, 80, 80), tags [{tag, color (black)}]}]. The last matching tag gives the colour, else the fallback;
0xffff00ff with no visualization chosen or no tags. Each object has its own g_vFlatOverlayColor (attribute 0x996c7f1e), **ported 2026-12-24**
(`materials/tag-view-color.ts`, `viewport/tag-visualizations.ts`): a model instance its model asset's colour (vf39 0x180983de0 → 0x180a9d8c0); a map mesh
its material's. 0x180b9b1a0 asks for exactly one material per scene object, and 0x180b9ac90 → 0x180b9a300 makes one scene object per entry of the render
data (0x180b92bc0, stride 0x170, one material each), so every part of a mesh with several materials has its own colour, not magenta as this row said
before. The objects 0x180b9a690 and 0x180b9a9f0 make are lines, points and pushed-material draws, not the shaded map. Without a list nothing changes.
Not ported, a feature of the Asset Browser and not of this view: tags a user gives an asset (assetsystem, files under `tools/assettags`, tag definitions in
`scripts/tools/game_asset_tags.vdata`). The port knows the automatic and system tags, so a list that names a user's own tag shows the fallback for it.
