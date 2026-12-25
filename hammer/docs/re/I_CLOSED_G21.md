# G21: [I] items closed from hammer.dll (2026-12-11)

Goal: close at least 20 [I] items 1:1 from hammer.dll build 20261112 (plus tier0 / scenesystem where the behaviour
lives there), leaving nothing approximated, stood in or inferred, and document each one in full. Files that the
large-map-load perf branch is editing were left alone: materials, models, world-meshes, sessions, lib/dmx, the mesh
half-edge files, lib/vmap/load.ts, document-slice and the viewport Scene / Viewport / hit-test files.

Result: **20 items closed with nothing left approximated, stood in or inferred** (round 1 + round 2, below), plus
4 items ported further but **not** counted because something in them is still not exact, 4 narrowed, and 5 left open.
Branch `i-items-g21`.

Round 2 (after a review of round 1): every doubt an agent had left inside a "closed" item was either removed by a
further port or the item was taken off the closed list. Round-2 fixes: the view MRU (no hidden slots), the object
selection set's array order (0x1801e15e0), tier0's tanf / powf bit-exact (light cone and all tonemap powf calls),
the cubemap-fog shown / world filter, the lattice control-point gizmo frame (vf184 0x180a27310).

## Where each item is written up

| file | items |
| --- | --- |
| [I_CLOSED_G21_FOG_HELPERS.md](I_CLOSED_G21_FOG_HELPERS.md) | fog curve, cubemap-fog pick (§2, §2b), sky record insert, frustum colour, light cone (§5b + round 2 tanf / powf), tonemap slider clamp, tonemap key ↔ field (+ round 2 powf) |
| [I_CLOSED_G21_VIEWS_PINS.md](I_CLOSED_G21_VIEWS_PINS.md) | ToggleSingleView (+ round 2 MRU), PinToObject's view, local snap frame origin (§6, §6b lattice frame), pin follow, pin helpers, instance-lock, entity-name offset |
| [I_CLOSED_G21_MISC.md](I_CLOSED_G21_MISC.md) | new map defaults + editor version stamp, physics hover max coord, fullscreen, locator component sets; deformer (§7, §7b float port, not counted) |
| [I_CLOSED_G21_ENTITIES.md](I_CLOSED_G21_ENTITIES.md) | Markup node (+ round 2 set order), Inputs (§3, §3b, §3c, not counted), map check grammar (not counted), outliner (not counted) |
| [I_CLOSED_G21_BACKUPS.md](I_CLOSED_G21_BACKUPS.md) | path-tool class combo recent list, decal box picking, nav mesh edge colour |

## Closed, nothing left inexact (20)

| # | item (file as it was) | result |
| --- | --- | --- |
| 1 | fog/fog-curve.ts:56 | FUN_180216690's typed KV3 float read (null / bool / int64 / double / string through V_StringToFloat32); any error gives the default keys |
| 2 | helpers/sky-order.ts:11 | scenesystem inserts at `count` (0x1801497e0, 0x1800d50ef) |
| 3 | helpers/helper-shapes-extra.ts:39 | frustum colour through V_StringToColor: black / alpha 255 when unparsable, a 4th number sets alpha |
| 4 | helpers/helper-shapes-extra.ts:136 | light cone vf2 0x1807d8a50 ported op for op: no range test; tanf / powf the tier0 AMD libm routines, bit-exact (checked natively on 600k / 315k inputs); the frame is the float AngleMatrix 0x180c001f0 → 0x180c01500 (angleMatrixF, crtSinf / crtCosf) with the origin column |
| 5 | tonemap/tonemap-controls.ts:15 | sqrtf NaN → 0x80000000 → QSlider bound to 0 |
| 6 | tonemap/tonemap-params.ts:11 | key ↔ field map from vf63 0x1801a02d0; missing keys read 0; 0x180177b60's powf(2, x) through the exact V_powf |
| 7 | stores/editor/view-slice.ts:87 | FUN_18013faa0 → 0 maximizes the first empty slot; hidden panes' views deleted and out of the MRU |
| 8 | transform-pins/pin-commands.ts:41 | vtable slot 3 0x18016b360 (`+0x80 != 0`): the active view, with the global cursor |
| 9 | transform-pins/pin-follow.ts:11 | +0x3c8 is the transform-scope mode (0x180850af0) |
| 10 | transform-pins/components/PinHelpers.tsx:3 | ctx+0x40 is the render list kind; 4 = screen-space list |
| 11 | workplane/instance-lock.ts:26 | EventActiveInstanceChanged_t posted {before, after} (0x180887820) |
| 12 | view-toggles/components/EntityNames.tsx:10 | offset copied as screen pixels, y down (0x18141c810) |
| 13 | lib/vmap/new-file.ts:7 | new-map camera (0, −1000, 1000) → origin; editorversion 400 / editorbuild (FUN_180097700 = 10970) written by PreSave on every save |
| 14 | physics/physics-hover.ts:26 | g_flConfigMaxCoord 16384 (tier0; csgo gameinfo sets none) |
| 15 | workspace/fullscreen-layout.ts:11 | the fullscreen flag and the pre-fullscreen layout are saved (vf51 0x1801d6800 / vf50 0x1801d6670) |
| 16 | locator/locator-tool.ts:123 | component sets keep mesh nodes and children only: placed locators leave the set empty |
| 17 | viewport/gizmo-snap.ts:30 | local snap plane = CGizmo +0x18 (FUN_1800cefd0: vf 0x5c0 override for lattice control points, else vf 0xa0), fixed for the drag |
| 18 | paths/components/PathToolPanel.tsx:5 | CQEntityClassComboBox's recent list (+0x78) is never filled: no recent section |
| 19 | decals/components/DecalBox.tsx:6 | lines are never hit-tested (pick batches only for primitive type 5); box drawn in wireframe views or when selected |
| 20 | nav/nav-mesh.ts:7 | the edge colour is g_HammerSettings + 0x16c = active colour table (+0x120) slot 0x4c, NavMeshWireframe 0xffffc878 (0x180847dda); default draw mode draws areas + edge set +0x4b8 only |

## Ported further, not counted (something is still not exact)

- fog/fog-entities.ts:6 — FUN_1808826d0's walk and filters are ported (§2, §2b), but the list's order is that of a
  hash table keyed on node heap addresses (FUN_180894580, fmix64), and FUN_1808842a0 takes the first enabled entry:
  with two or more enabled env_cubemap_fog, Hammer's pick changes from run to run. The port's document order is one
  of those outcomes, not a reproduction of a given run, so the item is not counted.

- entities/markup-edit.ts:3 — element 0 of the set in modes 0–2 (vf13 0x180935150) and the set's array order
  (0x1801e15e0) are exact, but what enters the set is filtered by CObjectSelectionSet vf89 CanSelect 0x1809369b0
  (ancestor already in the set, parentless non-world nodes, the editing scope unless set+0x50 == 1), which is not
  ported, so element 0 can differ.

- deformers/deformer-create.ts:9 — the ±32 dead store is exact and creation now runs in float in Hammer's order
  (§7b), but path-node spacing (the deformer's own bounds after SetSize), meshes under an active deformer and a
  selected deformer's vf91 are not ported.
- entity-io/components/InputsPage.tsx:34 — the fill 0x180204760 is ported (colours, order, sort, Delay printf, Only
  Once); entities inside prefab target worlds (world +0x2df0) are too since 2026-12-24 (I_CLOSED_G21_ENTITIES.md §3c); sort collation is ICU, not CompareStringEx.
- map-check/map-check-rules.ts:153 — tier0 V_CheckStringTo* ported; Hammer's typed Integer / Float keys (attribute
  types 2 / 3) need the load-time type table (lib/vmap/load.ts, perf branch).
- outliner/components/Outliner.tsx:16 — labels are GetDisplayName, and the rows Hammer relabels (its listeners
  0x18022d0e0, the description poster 0x180810a90's callers) are the ones the port relabels, stale where Hammer is
  stale (ENTITIES §6b). Not counted: the posters' `doc+0x68 < 1` guard's writer is unknown, and the mesh relabel
  keys on face count where Hammer keys on its topology counters.

## Narrowed (an [I] remains, smaller)

- quick-hide/quick-hide-sets.ts:6 — kept items are the edited map's (prefab or document); quick hide is no longer
  cleared by Shift+R. Left: Hammer puts the sets in the open prefab's own set list.
- tonemap/tonemap-params.ts:12 — list rules ported (first master, then containing volumes, last enabled wins). Left:
  local box under each instance frame, the +0x9c gate, FUN_180884700.
- selection-sets/components/SelectionSets.tsx:48 — header captions, icons, column order, widths, indentation from the
  tree ctor 0x18024ae30. Left: the drop marker's look.
- lib/mesh/stock-solids.ts:46 — 0 points is exact (refused); a negative count reads uninitialised stack data.

## Open, with the reason

- fog/fog-entities.ts:14 — the load-time caller of CExternalMapHelper vf9 not found; FUN_180892d80 runs jobs on workers.
- stores/editor/view-slice.ts:11 — reversed (a new view starts at `defaultcamera` looking at `lookat`), not ported:
  needs lib/vmap/load.ts (perf branch).
- entities/key-clipboard.ts:4 — reversed (0x180831eb0 typed attribute child element), needs a load-time type table in
  lib/vmap/load.ts (perf branch).
- map-check/map-check-references.ts:7 — partly reversed; needs compiled models' material lists. Known bug recorded:
  mesh materials are kind 1 (Warning) in Hammer.
- physics/physics-hover.ts:7 — Hammer casts against the whole map's physics (vphysics2); needs a per-node physics query.

## Behaviour changes to know

- Local-mode translate snapping measures the grid from the node origin (the first node's for several), not the pivot.

- Every save writes `editorversion` 400 and `editorbuild` 10970 on the root (Hammer's PreSave), so an unedited map
  is no longer byte-identical after a save.
- Shift+R no longer clears quick hide.
- ToggleSingleView with no active view maximizes an empty slot (blank frame), as Hammer does.
- Missing tonemap keys read 0 (a volume without `enableexposure` is off).
- Hidden-source input rows no longer stay listed because they were selected.
- Object selection order follows Hammer: re-adding one selected object moves it to the front, removing one swaps the
  last into its place (affects which node the Markup tab shows and Shift+PgUp/PgDn cycling).
- The decal box no longer picks; it shows in every wireframe view.
- Deformer creation widens a flat mesh's bounds by ±0.0005 per axis (Hammer's vf91).

## Checks

Merged branch: `npm test` 2513 pass / 0 fail, `tsc --noEmit` clean, `check-layout` ok. Perf: none of the changes runs
per frame or per move; the outliner label patch replaced an O(N) child count with the cached tables, and the save stamp
is two attribute writes.

## Found on the way (new open items)

- Lattice control points: `CMapLatticeControlPointLocator::vf184 0x180a27310` overrides the gizmo frame (vf 0x5c0);
  gizmo-frame.ts does not port it. [closed round 2, I_CLOSED_G21_VIEWS_PINS.md §6b]
- cubemap fog: Hammer also filters on "shown" (+0x370) and a world visibility test (FUN_1808826d0). [closed round 2,
  I_CLOSED_G21_FOG_HELPERS.md §2b]
- Light frustum number keys: vf15 parses `_fov`, near, far, aspect through V_StringToFloat32 (unparsable → 0).
- Map check references: mesh materials are kind 1 (Warning) in Hammer, 2 (Error) in the port.

## Independent check, 2026-12-24

Branch recheck-g21. Every row was read again by a second person against hammer.dll 20261112; the addresses are the ones that
person read in this check. "Not read" names what the row cites and this check did not open.

| # | verdict | where the detail is |
| --- | --- | --- |
| 1, 2, 3, 6 | holds | I_CLOSED_G21_FOG_HELPERS.md |
| 4 | fixed (e5e491ee): the draw test had attenuation0 and attenuation2 exchanged | same |
| 5 | the clamp holds; fixed next to it (3fdd3653): typed FStops did not change the scale | same |
| 7, 8, 9, 10, 17 | holds | I_CLOSED_G21_VIEWS_PINS.md |
| 11 | fixed (cd19e703): undo / redo of Activate and an open prefab post the event too | same |
| 12 | the offset holds; lights got no name (fixed since: `EntityNames.tsx` takes every CMapEntity) | same |
| 13, 14, 15, 16 | holds | I_CLOSED_G21_MISC.md |
| 18, 19, 20 | holds | I_CLOSED_G21_BACKUPS.md |

Found on the way and fixed: a mesh reparented below a light kept the class material of its old entity (766707bb,
`hierarchy-edit.ts` `withParent`; CMapMesh vf82 0x1809a2120 acts for every CMapGameDataNode parent).
