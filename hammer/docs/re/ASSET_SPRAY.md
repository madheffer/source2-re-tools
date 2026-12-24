# Asset Spray tool (CToolAssetSpray, tool 14)

All addresses are hammer.dll **20261112** (the ReVa build). [D] = read from the decompile or the disassembly;
[I] = inferred. The port lives in `web/src/features/asset-spray/`. The port notes are in §11.

## 1. Tool, commands, render

| rule | address | |
|---|---|---|
| vtable `0x181e31e90`. vf1 `0x1802cc2c0`: on a mouse move, unless a ScaleBrush drag is running (+0x14c), runs the handler with bSpray 0 | 0x1802cc2c0 | [D] |
| vf14 `0x1802cbd50`: QVBoxLayout (+0x168), CQAssetSprayUI (0x60 bytes) at +0x128. vf23 `0x1802cbe30` clears it | | [D] |
| vf21 Activate `0x1802cbbf0`: two document listeners. `0x1802cbe40` rebuilds the UI; `0x1802cbf60` runs the brush Refresh when a CMapEntity with isProceduralEntity is added. Then the brush Refresh | | [D] |
| Bindings `0x1802cab76`: Spray LMouse (capture flags 1), Erase Alt+LMouse, ScaleBrush MMouse, ReprojectAll (no key; the panel's bindable button, hash 0xe73aa119) | | [D] |
| Spray press `0x1802cc2f0`: needs a view with focus. `UndoRecordStateWithDesc("Spray Tool Stroke")`, BeginStroke, then the handler (bSpray 1). Drag-move `0x1802cc3e0` runs the handler (bSpray 1) | | [D] |
| Erase press `0x1802cc410`: undo `"Spray Tool Erase"`, +0x131 = 1, handler (bSpray 0). Drag-move `0x1802cc500` | | [D] |
| ScaleBrush press `0x1802cc530`: cursor x → +0x150, +0x14c = 1, radius → +0x158. Drag `0x1802cc6a0`: d = int(startX − x); delta = abs(d) > 29 ? −d : 0; v = max(0, delta·0.5 + start); the radius slider gets SetValue(int v), and its slot sets the brush; then the preview refreshes and the views redraw | | [D] |
| End `0x1802cc5f0` (all three): clears +0x14c and +0x131, Invalidate, redraw | | [D] |
| ReprojectAll `0x1802cc7d0`: undo `"Reproject All"`, then brush Reproject | | [D] |
| Handler `0x1802cc880(view, bSpray)`: valid = 0. View HitTest at the cursor, radius 1, flags 0x80 (0xc0 with Do not place on models). The first hit that is not a procedural entity sets pos (+0x134) and normal (+0x140), valid = 1. Without flag 8 a selected object's helper under the cursor is the only hit (0x18016f1e0), and it is no procedural entity: its record's point and normal are used (0x18143cad0: point = start + t·delta, normal = the triangle's; the helpers that test on the screen, sphere radius and smart prop configuration handles, write zeros through 0x1801a0c30). Erasing → Erase(pos, radius); else with bSpray → Spray(pos, normal, view). Then redraw | | [D] |
| Render `0x1802cbff0` (tool+0x10 slot 2). In pass 5, mode 0xb, when valid, scaling or erasing: a line pos+n·9 → pos of width 3; discs `FUN_181417710` (0x30 segments) at pos+n·4.5 facing n, radii r..r+2 and r+2..r+4; colour (0,255,0), or (255,0,0) while erasing | | [D] |

## 2. Schema (read from the PE schema records)

| class | fields | |
|---|---|---|
| CSprayedDataPreset (0x30) | m_nCounterMin 0, m_nCounterMax 4, m_flSpacing 8, m_flRadius 0xc, m_flEraseAmount 0x10, m_bConstantDensity 0x14, m_bOnlyHitMeshes 0x15, m_bRadialFalloff 0x16, m_elements 0x18 | [D] |
| CSprayedDataPresetElement (0x90) | m_assetName 0 (name, resource id +8, type fourcc +0x10), m_vBoundsMin 0x18, m_vBoundsMax 0x24, m_settings 0x30 | [D] |
| CSprayedDataSettingsBlock (0x5c) | m_flMinDensity, m_flMaxDensity, m_flMinScale, m_flMaxScale, m_vMinAngle, m_vMaxAngle, m_vMinColor, m_vMaxColor, m_flSpacingMul, m_flSlopeThreshold, m_vMasterDirection, m_flMasterDirectionInfluence, m_bEnabled | [D] |

## 3. Brush (CSprayedDataBrush, 0x80)

| rule | address | |
|---|---|---|
| One per world, at world+0x2e18, created on first use (`0x18092d810`, ctor `0x180af7740`). Layout: +8 groups {resource, records}; a record is {pos, normal, stroke +0x18, entity +0x1c}; +0x28 the preset; +0x58 the stroke counter; +0x60 the last point per element; +0x78 the lock count | 0x180af7740 | [D] |
| Defaults (also Clear Brush Settings `0x180af8070`): count 4/4, spacing 64, radius 128, erase 1.0, constant density 1, only meshes 0, radial falloff 1, no elements | | [D] |
| AddElement `0x180af7ec0`: name empty, id 0, type 0; bounds ±FLT_MAX; density 1/1; scale 0.5/1; angles (0,0,0)/(0,360,0); colours white; spacing mul 1; slope 100000; master dir (0,0,1), influence 0; enabled | | [D] |
| BeginStroke `0x180af9430`: stroke++, then one last point per element, each −FLT_MAX | | [D] |
| Spacing `0x180af8ac0`: returns 0 if there are fewer last points than elements. For each element, if abs(last − pos)² > (mul·spacing)², last = pos, and an enabled element is marked | | [D] |
| Refresh `0x180afab60` (skipped while locked): drops records whose entity is gone or is not a CMapEntity; re-reads origin and hitNormal; adds every procedural `prop_static` not yet held (via `0x18089a0e0` "model", `0x180af7b70`; group find-or-append `0x180af8730`) | | [D] |

## 4. Math

| rule | address | |
|---|---|---|
| RandomInUnitDisc: r = sqrt(u), a = u·6.2831855, V_sincosf, result (cos·r, sin·r) | 0x180bfbc60 | [D] |
| RandomInUnitBall: R = powf(u, 0x3eaaaaab), z = 2u − 1, q = sqrt(1 − z²), φ = u·2π. SSE parabolic sin/cos of φ/π (round-to-even via 2²³ and mask 0xfffffffe; y = (4 − 4r)r; s = (y² − y)·0.225 + y; cos = ±sqrt(1 − s²)). Result (cos·q·R, sin·q·R, z·R) | 0x180bfbd10 | [D] |
| Basis: n is normalised when its length > 1e-5. If abs(nx) or abs(ny) ≥ 0.001: u = normalize(−ny, nx, 0), v = normalize(n × u). Otherwise u = (0,1,0), v = (−nz,0,0) | 0x180bfd030 | [D] |
| IntersectRayWithSphere gives t0 and t1. Spray ignores its result: the stack slots are reused | 0x180bfdfe0 | [D] |
| Angles `0x180af88a0`: draws pitch, yaw, roll in that order. up = normalize(n + (master − n)·influence). base = VectorAngles(up), pitch + 90. Result = MatrixAngles(ConcatRotations(AngleMatrix(base), AngleMatrix(rand))) | 0x180af88a0 | [D] |

## 5. Spray `0x180af94a0` (brush, pos, normal, view, scene, bPreview, list) [D, disassembly]
1. Return if the spacing check marks nothing.
2. max = counterMax. With constant density, max = int(max·radius·0.0078125). N = RandomFloat(counterMin, max).
3. For each marked element, n = int(RandomFloat(minDensity, maxDensity)·N).
   - If n == 1 and there is exactly one element: one prop at pos, with the brush normal.
   - Otherwise, n times:
     - Pick a sample. Radial falloff: pos + Ball·radius. Otherwise: pos + u·x + v·y, with Disc (x, y) **not scaled by radius**.
     - Find the chord along −normal (ray-sphere) and trace segment start → end (flags 0x80, or 0xc0). The world walk is `0x18092f920`; hits are sorted by `0x18017ecf0`.
     - The first hit that is not procedural places a prop there, with that hit's normal.
     - With no scene trace (the preview brush): a single hit at the segment start, with the brush normal.
4. For each prop: angles (§4), then s = RandomFloat(minScale, maxScale), giving scales (s, s, s).
5. Colours and the slope threshold are never read here.

**CreateEntity `0x180af82f0`** [D]:
1. FUN_18089a920 ("assetspray.cpp", 0x338).
2. SetOrigin, hitNormal (`0x18089b7b0`), SetAngles, SetScales, isProceduralEntity = 1 (`0x18089b830`).
3. SetClassname("prop_static"). `model` = the name if the type is 'vmdl', else "models/dev/error.vmdl".
4. Add to world (`0x1808794d0`) and record the creation for undo.

## 6. Erase `0x180af8670` → `0x180af8450` [D]
- The brush is locked while it runs.
- For each group, walk the records last → first. A record is erased when all of these hold:
  - abs(rec − pos)² < r²;
  - then RandomFloat(0, 0.99) < eraseAmount (drawn only inside the radius);
  - its entity exists as a CMapEntity.
- An erased record's entity is deleted (`0x18088efb0`) and the record removed.
- Unlock, then Refresh.

## 7. Reproject `0x180afa880` → `0x180afa2b0` [D]
- For each record, last → first, trace pos + n·1024 → pos − n·1024 (view null, flags 0) and take the hit nearest the record, skipping procedural entities.
- No hit: the entity is deleted and the record removed.
- A hit farther than 1 unit (dist² > 1): the record takes the hit point and normal, and the entity is moved there with SetOrigin (vf 0x88).
- hitNormal is not updated, so the next Refresh reads the old normal back into the record.

## 8. Presets
- **Save** `0x180afaa30`: schema KV3 writer `0x180af74d0` (encoding text, format generic {7412167c-…}).
- **Load** `0x180afafc0`: LoadKV3Object `0x180af72f0` (prints `"LoadKV3Object error: %s\n"`), then copy `0x180af8140`, then a UI rebuild.
- **Dialogs**: "Save a spray preset file" / "Choose a spray preset file", filter `*.spray`. [D]
- **m_assetName** [D]: the field writer `0x180bab910` writes the name string only, KV3 subtype 0x1a (STRING, no
  `resource_name:` flag). The reader `0x180baae40` → `0x1813ee3a0` reads the string only: resource id and type stay 0,
  so an element loaded from a file sprays error.vmdl until an asset is chosen again (as a placeholder drop does).
- **Missing fields** [D]: the loader fills them from the default instance, built by the default constructors
  `0x180af77a0` (preset), `0x180af77e0` (element), `0x180af78a0` (settings); the values equal the brush / AddElement
  defaults (§3).

## 9. Select Sprayed Objects `0x180afa900` [D]
- Selection begin `0x18087bb00`.
- Each record's existing entity is selected via `0x180890cb0` → `0x1808a2f10`: the first in mode 1 (replace), the rest in mode 2 (add).
- No selection-mode switch: `0x1808a2f10` calls the current mode's selection set (`+0x50 + mode·8`) vf 0x38. The object
  sets select the entities; the poly sets (faces `0x180923280`, edges `0x180919e80`, vertices `0x180911f60`) clear
  themselves for mode 1 (vf 0xb8) and add only CMapMesh elements, so in a component mode the set ends empty.
- No Refresh before it.
- Selection end `0x180881f90`.
- With no records, the selection is untouched.

## 10. UI [D]
- **CQAssetSprayUI** `0x18026b820`: group "Asset Sprayer" containing:
  - the common UI;
  - rebuild `0x18026b960`, which runs UpdateFromBrush `0x180267e30` and recreates the list and the preview.
- **Common UI** `0x180266fd0`, slots in metacall `0x180080a80`:

  | slot | action |
  |---|---|
  | 0 | Count Min (%d, 0..50) |
  | 1 | Count Max (%d, 0..50) |
  | 2 | Spacing (%.2f, 0..256) |
  | 3 | Brush Radius (%.2f, 0..1024) |
  | 4 | Constant density |
  | 5 | Do not place on models |
  | 6 | radialFalloff (no widget) |
  | 7 | erase %d%% (/100) |
  | 8 | select sprayed |
  | 9 | load |
  | 10 | save |
  | 11 | clear |

  Buttons: Reproject All, Select Sprayed Objects, Load Preset / Save Preset / Clear Brush Settings.
- **List** `0x18026adb0`: scroll area with the vertical bar always on, the elements, then a placeholder.
- **Element UI** `0x180268980`, metacall `0x180080fc0`:

  | slot | action |
  |---|---|
  | 0 | Browse `0x18026a820`: config types = `g_pAssetSystem` vf 0xf0("vmdl" `0x181dceb90`), title "Models"; `DAT_182737c08` vf 0xa0(callback vtable `0x181def578` → element +0x30, element, config, "Hammer Browser", 0): the modal asset picker |
  | 1/2 | count mul |
  | 3/4 | scale (/100, 0..500) |
  | 5/6 | roll (0..360) |
  | 7/8 | yaw (0..360) |
  | 9/10 | pitch (0..360) |
  | 11 | spacing mul |
  | 12 | master direction (3 edits), label "Master Up" |
  | 13 | Up Influence (/100) |
  | 14 | asset chosen `0x18026aae0` |
  | 15 | context menu `0x18026abf0` (Remove, Enable/Disable) |
  | 16–18 | Remove, Disable, Enable |
  | 19 | collapse (20 / 200 px) |

  A disabled element shows "Disabled" in red, bold 18 px (`* { color : red; font: bold 18px; }`). Other strings from
  the ctor: "min" / "max", arrow icons `game:tools/images/valve_style/arrow_down.png`; the list placeholder reads
  "Drag asset here to add a new element".
- **Preview widget drop** `0x180268700`:
  - takes the first vmdl/vmat from text/plain;
  - on the placeholder: AddElement with the name only (type 0, so it sprays error.vmdl);
  - drag-enter colour #333333.
- **Preview** `0x18026b250` / `0x18026b5d0`:
  - group "preview", max 300 px, with its own brush;
  - BeginStroke, then Spray((0,0,0), (0,0,1), view 0, scene, preview 1);
  - frames (−r, −r, −10)..(r, r, 10): r = brush +0x34 (the radius, `0x180af8ab0`); the scene widget's frame
    `0x18144e320`(target (0,0,0) `0x181dced00`, mins, maxs, mode 0) → fit `0x181463290` mode 0: h = half the box
    diagonal (10 if not finite), distance = h / sin(fov/2), view (−1,−1,−1)/√3 from the centre; far = max(2·(distance
    + h), 10000), near = far·1e-4. FOV 90: the widget's camera (+0x9a0, built by `0x181420d00`) sets +0x68 = 90.
  - the scene clears to the asset preview grey (60, 60, 60).

## 11. Port notes
| rule | file |
|---|---|
| §2 schema, §3 defaults, RemoveElement | `spray-preset.ts` |
| §3 brush, BeginStroke, spacing, records, Refresh, Select list | `spray-brush.ts` |
| §4 math (float32) | `spray-math.ts`, `spray-angles.ts` |
| §5 Spray | `spray-place.ts` |
| CreateEntity | `spray-entity.ts`; `hitNormal` / `isProceduralEntity` on MapNode, read and written in `lib/vmap/load.ts` / `save.ts` |
| §6–7 Erase, Reproject | `spray-erase.ts` |
| §8 presets | `spray-preset-io.ts` |
| strokes, undo, document changes, §9 | `spray-doc.ts` |
| segment trace | `spray-trace.ts` |
| §1 commands, handler | `asset-spray-commands.ts` (registered from `app/register-commands.ts`) |
| §1 render | `components/AssetSprayOverlay.tsx` (mounted in viewport `Scene.tsx`) |
| §10 UI | `components/AssetSprayPanel.tsx`, `SprayCommonPanel.tsx`, `SprayElementList.tsx`, `SprayElementPanel.tsx`, `SprayAssetSlot.tsx`, `SpraySlider.tsx`, `SprayPreview.tsx`, `SprayPreviewProp.tsx`, `spray-ui.ts`, `spray-preview.ts` |

### Closed items (2026-12-10) [D]
- **Hit ordering.** Comparator `0x18017ecf0`: priority (IHitTestable vf7) desc, class (+0x10) asc, distance asc. vf7 is
  `0x180070e00` (returns 0) on CMapMesh (`0x18176f1c0`), CMapEntity (`0x18175c638`) and CModelHelper (`0x181751e90`).
  Class: meshes write 0 (`0x1808e8c30`); the render-mesh path `0x18142a350` stores IHitTestable vf6 (`0x18009db60`:
  returns false, the default 0 stays). So map objects sort by distance alone; three's raycast order is the same.
  (`0x18142a6d0`'s fourth argument is the cull mode, flags&1 → 0, flags&2 → 1, else 2, not a class.)
- **Hover back faces.** Flags 0x80 (& 3 == 0) cull back faces; the hover handler skips hits whose normal faces along
  the ray (`asset-spray-commands.ts`).
- **Refresh timing.** The node-added listener `0x1802cbf60` runs Refresh on each added node. The port subscribes to
  document changes while the tool is active (`nodesChanged`, `spray-doc.ts`): an editNodes-style append (edit trail)
  appends records for its new procedural prop_statics (Refresh's whole effect when nothing went away); any other change
  (undo, redo, paste) runs the full Refresh when a procedural prop_static lacks a record. The stroke no longer adds
  records itself, and Select no longer refreshes. Record order after undo/redo matches (checked: the record id list is
  identical after undo + redo of a stroke).
- **Browse.** `components/asset-picker-dialog.tsx` (`pickAsset`): a modal dialog with the Asset Browser's tile list,
  filtered to vmdl, title "Models - Hammer Browser"; OK or double-click sets the element's asset.
- **Preview look.** Props draw with their materials' CS2 programs through `useCs2Materials` (the viewport's pool), grey
  until ready; camera per `0x181463290` above (FOV 90).
- **Master Up** label, placeholder string: from the element ctor.
- **Undo merging.** The press calls `UndoRecordStateWithDesc(hist, obj, "Spray Tool Stroke", 0)` `0x18086e500` →
  OpenGroup `0x18152b0c0`; with merge key 0 it never merges: one group per press. Entity creations / deletions record
  into that group. The port's one record per stroke (one chain id) matches.
- **Disc winding.** `0x181417710`: frame `0x180bf5770` (a = (1,0,0), or (0,1,0) when |n·x| > 0.999; b = n × a; a = b × n;
  normalized), vertex k at a·cos θ + b·sin θ, θ = k·2π/0x30; triangles (Iₖ, Oₖ, Iₖ₊₁), (Oₖ, Oₖ₊₁, Iₖ₊₁) wind
  counter-clockwise seen from +n. Mode 0xb culls back faces, so the discs show from the normal's side: FrontSide with
  that frame.
- **Mouse capture.** Spray binds with capture flags 1. The port registers `capture: 1`: the bind manager's plain grab
  (camera-commands onCapture): the hot view keeps the moves, the cursor stays visible and absolute, and window
  listeners follow it outside the view. No pointer lock (that is only for flags 2 / 4). Difference: a browser cannot
  confine the OS cursor; the view keeps receiving moves outside its rectangle as Hammer's GetCursorPos does.
- **Remaining [I].** None in the tool. Trace candidates are cached (below) and dropped on every model-store write and
  again a frame later, so a model whose meshes arrive mid-stroke is hittable at once, as Hammer's live trace.

### Performance (cache_zoo, 1542 nodes, headless Edge, own `vite build` + `vite preview` on :5193)
Medians; ranges over runs (the machine was shared). Start = phase 1; after = both perf passes (docs/PERFORMANCE.md
"Document edits", "Store subscriptions").

| operation | start | after |
|---|---|---|
| hover (view ray pick) | 0.5–6.7 ms | 0.5–0.7 ms |
| spray tick that places props (sync) | 13.5–25 ms | 7.3–9.1 ms |
| — the Spray call (placement + the append write) | — | 4.4–5.6 ms |
| — placement compute (candidates + traces + Spray) | 2–5 ms | 0.1 ms |
| tick to the next task (incl. React commit) | 87–197 ms | 37–51 ms |
| erase tick | 9.7–17 ms | 8–9 ms |
| Reproject All (37 props) | 60–73 ms | 12–16 ms |
| Select | 6–8 ms | 3–4 ms |
| undo of a stroke | 97–282 ms | 3.3–4.6 ms (next frame 36–48 ms) |
| redo of a stroke | 106–167 ms | 8–12 ms |

The stroke's record shares the document (`recordAux(…, before)`): undo restores the array from before the press with
every node's identity, so only the stroke's props go away. What is left in a tick: the view's ray pick over the scene
(~3 ms, the hover hit test) and the store write's subscribers (~2.5 ms floor).

## 11. Port notes
| rule | file |
|---|---|
| §2 schema, §3 defaults, RemoveElement | `spray-preset.ts` |
| §3 brush, BeginStroke, spacing, records, Refresh, Select list | `spray-brush.ts` |
| §4 math (float32) | `spray-math.ts`, `spray-angles.ts` |
| §5 Spray | `spray-place.ts` |
| CreateEntity | `spray-entity.ts`; `hitNormal` / `isProceduralEntity` on MapNode, read and written in `lib/vmap/load.ts` / `save.ts` |
| §6–7 Erase, Reproject | `spray-erase.ts` |
| §8 presets | `spray-preset-io.ts` |
| strokes, undo, document changes, §9 | `spray-doc.ts` |
| segment trace | `spray-trace.ts` |
| §1 commands, handler | `asset-spray-commands.ts` (registered from `app/register-commands.ts`) |
| §1 render | `components/AssetSprayOverlay.tsx` (mounted in viewport `Scene.tsx`) |
| §10 UI | `components/AssetSprayPanel.tsx`, `SprayCommonPanel.tsx`, `SprayElementList.tsx`, `SprayElementPanel.tsx`, `SprayAssetSlot.tsx`, `SpraySlider.tsx`, `SprayPreview.tsx`, `SprayPreviewProp.tsx`, `spray-ui.ts`, `spray-preview.ts` |

### Closed items (2026-12-10) [D]
- **Hit ordering.** Comparator `0x18017ecf0`: priority (IHitTestable vf7) desc, class (+0x10) asc, distance asc. vf7 is
  `0x180070e00` (returns 0) on CMapMesh (`0x18176f1c0`), CMapEntity (`0x18175c638`) and CModelHelper (`0x181751e90`).
  Class: meshes write 0 (`0x1808e8c30`); the render-mesh path `0x18142a350` stores IHitTestable vf6 (`0x18009db60`:
  returns false, the default 0 stays). So map objects sort by distance alone; three's raycast order is the same.
  (`0x18142a6d0`'s fourth argument is the cull mode, flags&1 → 0, flags&2 → 1, else 2, not a class.)
- **Hover back faces.** Flags 0x80 (& 3 == 0) cull back faces; the hover handler skips hits whose normal faces along
  the ray (`asset-spray-commands.ts`).
- **Refresh timing.** The node-added listener `0x1802cbf60` runs Refresh on each added node. The port subscribes to
  document changes while the tool is active (`nodesChanged`, `spray-doc.ts`): an editNodes-style append (edit trail)
  appends records for its new procedural prop_statics (Refresh's whole effect when nothing went away); any other change
  (undo, redo, paste) runs the full Refresh when a procedural prop_static lacks a record. The stroke no longer adds
  records itself, and Select no longer refreshes. Record order after undo/redo matches (checked: the record id list is
  identical after undo + redo of a stroke).
- **Browse.** `components/asset-picker-dialog.tsx` (`pickAsset`): a modal dialog with the Asset Browser's tile list,
  filtered to vmdl, title "Models - Hammer Browser"; OK or double-click sets the element's asset.
- **Preview look.** Props draw with their materials' CS2 programs through `useCs2Materials` (the viewport's pool), grey
  until ready; camera per `0x181463290` above (FOV 90).
- **Master Up** label, placeholder string: from the element ctor.
- **Undo merging.** The press calls `UndoRecordStateWithDesc(hist, obj, "Spray Tool Stroke", 0)` `0x18086e500` →
  OpenGroup `0x18152b0c0`; with merge key 0 it never merges: one group per press. Entity creations / deletions record
  into that group. The port's one record per stroke (one chain id) matches.
- **Disc winding.** `0x181417710`: frame `0x180bf5770` (a = (1,0,0), or (0,1,0) when |n·x| > 0.999; b = n × a; a = b × n;
  normalized), vertex k at a·cos θ + b·sin θ, θ = k·2π/0x30; triangles (Iₖ, Oₖ, Iₖ₊₁), (Oₖ, Oₖ₊₁, Iₖ₊₁) wind
  counter-clockwise seen from +n. Mode 0xb culls back faces, so the discs show from the normal's side: FrontSide with
  that frame.
- **Mouse capture.** Spray binds with capture flags 1. The port registers `capture: 1`: the bind manager's plain grab
  (camera-commands onCapture): the hot view keeps the moves, the cursor stays visible and absolute, and window
  listeners follow it outside the view. No pointer lock (that is only for flags 2 / 4). Difference: a browser cannot
  confine the OS cursor; the view keeps receiving moves outside its rectangle as Hammer's GetCursorPos does.
- **Remaining [I].** None in the tool. Trace candidates are cached (below) and dropped on every model-store write and
  again a frame later, so a model whose meshes arrive mid-stroke is hittable at once, as Hammer's live trace.

### Performance (cache_zoo, 1542 nodes, headless Edge, own `vite build` + `vite preview` on :5193)
Medians; ranges over runs (the machine was shared, so p90s vary).

| operation | before | after |
|---|---|---|
| hover (view ray pick) | 0.5–6.7 ms | 0.4–0.6 ms |
| spray tick that places props (sync) | 13.5–25 ms | 8.4–9.1 ms |
| — of it: placement compute (objectsNear + traces + Spray) | 2–5 ms | 0.1 ms (p90 1.6) |
| — of it: the store write that appends the props | 7 ms | 7 ms (React renders of 4 views' Scene) |
| tick to the next task (incl. React commit) | 87–197 ms | 38 ms |
| erase tick | 9.7–17 ms | 8.9–9.6 ms |
| Reproject All (37 props) | 60–73 ms | 39 ms |
| Select | 6–8 ms | 4.5–6 ms |
| undo of a stroke | 97–282 ms | 83 ms |
| redo of a stroke | 106–167 ms | 91 ms |

What changed: the stroke appends with an edit trail; fog entity scans, the outliner rows and the trace candidates
work from the trail; outliner rows are memoized. What is left in the write: viewport `Scene.tsx` recomputes its
per-node sets (notShown, noModel, boxless) and loops every node per view on each document change (O(map), shared by
every node-adding operation; not changed here because other sessions have uncommitted edits in that file).


- **Placing tick.** The placement itself is ~0.1 ms (trace candidates cached, `spray-trace.ts`). The rest is the hover ray pick and the store write that appends the nodes (performance table above).
- **Erase tick.** Same cost: the store write that removes the nodes.
- **Undo.** The record shares the document, so undo restores the pre-stroke array without a copy.
- **Undo records.** One undo record per stroke (chain id per stroke). The document is recorded once, at the press, shared (no copy).
