# Hotspot texturing on faces (ToolFaceSelection)

hammer.dll **20261112** (the Ghidra build; tools/re/out/b_old.json). [D] = read in the decompile or the disassembly,
[I] = inferred. Port: `web/src/lib/hotspot/` (framework-free), `web/src/features/hotspot/` (commands, settings,
panel, data loading). The overlay tool's CycleHotspotUp/Dn is separate (OVERLAYS_NAV_DETAIL.md §6).

## 1. Commands, settings and panel

| Command | Default key | Handler | What it does |
| --- | --- | --- | --- |
| ApplyMaterialByHotspot | Alt+H | 0x180381e40(tool, 0) | §3 |
| ApplyMaterialByHotspotPerFace | (unbound) | 0x180381e40(tool, 1) | §3, every face its own group |
| ToggleHotspotApplyMaterial | Shift+Alt+G | 0x18038b8a0 | flips DAT_1824c96f8 |
| ToggleHotspotTilingMode | Shift+Alt+T | 0x18038b8d0 | DAT_1824c96fc 0 → 1 → 2 → 0 |
| ToggleHotspotAllowRandom | Shift+Alt+R | 0x18038b920 | flips DAT_1824c9700 |
| ToggleHotspotPerFace | Shift+Alt+F | 0x18038b950 | flips DAT_1824c9703 |
| ToggleHotspotMappingMode | Shift+Alt+D | 0x18038b980 | DAT_1824c9704 0 → 1 → 2 → 0 |
| NextTile / PreviousTile / RandomTile | Alt+F / Alt+V / Alt+G | 0x180385850(tool, 3 / 4 / 1) | §6, tile meshes only |

[D] Every toggle then calls UpdateFromSelection 0x180287290, which resyncs the panel.

Settings [D]: all are zero-initialised BSS globals and are never saved. The defaults are everything off, tiling "No
tiling", mapping Conforming.
- DAT_1824c9701 / 9702 (Allow Mirror Horizontal / Vertical) are panel checkboxes only (slots 0x180287030 /
  0x180287060). They are enabled only while Allow randomization is on.
- Mapping scale X / Y live in the face tool at +0x4b0 / +0x4b4. They are 1.0 from the constructor (0x1803383f5).

The panel group "Hotspot texturing" (CQToolFaceSelectionUI 0x180283900, sync 0x180287290; tool_panels.json) [D]:
- Labels "Apply active material  [%s]", "Allow randomization  [%s]", "Apply to face individually  [%s]",
  " Tiling Mode [%s]", " Mapping Mode [%s]". The %s is the toggle's first binding, empty when unbound.
- Combo item data: Tiling No 0, Allow 1, Only 2; Mapping Automatic 2, Square 1, Conforming 0. The slots 0x180287090
  (tiling) and 0x180287130 (mapping) read currentData, store it, then resync.
- Mapping scale line edits: QDoubleValidator(0.0001, 10000, 4 decimals) in scientific notation, width 70, text "1"
  until the first resync, then QString::number(v, 'f', 4).
  - editingFinished (Enter or focus loss, Acceptable input only) runs 0x1802871d0 (X) / 0x180287230 (Y): toFloat,
    and if the value differs, store it and resync.
  - returnPressed 0x180287920 gives the focus back to the active view.
- Port: `hotspot-settings.ts`, `hotspot-panel.ts`, `scale-validator.ts` (Qt 5.15.2 validateWithLocale, C locale;
  group separators are not accepted [I]), `components/HotspotScaleEdit.tsx`.

## 2. Hotspot data (0x180b273e0 → 0x180b26d20)

- **Which file** [D]: the material's SubrectDefinition, or SubrectDefinitionUV2 first when the edited channel is UV2
  (0x1809eac40(uvSet) = uvSet == 1). The file is a KV3 file on the content search path (materials/rect/*.rect).
  - The cache is emptied (0x180628650) before every load, so a failed load leaves no rects.
  - 0x180a67350 reloads only when the material differs from the last one loaded successfully.
  - Port: `features/hotspot/hotspot-data.ts` fetches through /api/content before the apply runs.
- **Records** [D]: RectangleSets[].rectangles[] become 32-byte records:
  - min (+0), max (+8), inset (+0x10): each is an `[x, y]` array of exactly two KV3 ints. Each component is
    (float)(uint32)v · 1/32768. A double, a missing key or another length leaves 0, 0.
  - allowRotation (+0x18): properties.allowRotation (KV3 GetBool, default false).
  - tiling (+0x1c): with allowTiling, 2 when max.x − min.x < max.y − min.y (tall), else 1; 0 without allowTiling.
  - A file without RectangleSets fails to load.
  - [I] V_StringToBool on a string value is modelled as true / yes / 1 (no CS2 file uses a string).
- Port: `lib/hotspot/hotspot-file.ts` (`parseKv3` with typed numbers, so doubles stay distinguishable).

## 3. Apply (0x180381e40 → 0x180a67350 → 0x180a683f0)

**0x180381e40** [D]
1. No document: return. No selected face: status "Apply Material By Hotspot: Must have one or more faces selected."
   (level 4).
2. Builds the settings struct:

   | Offset | Field |
   | --- | --- |
   | +0 | applyMaterial |
   | +4 | random: 0, or 1, \| 2 with mirror H, \| 4 with mirror V |
   | +8 | perFace = arg \|\| DAT_9703 |
   | +0xc | tilingMode |
   | +0x10 | mappingMode |
   | +0x14 / +0x18 | mapping scale X / Y |

3. The active material counts only when its resource type is 'vmat' (0x74616d76). **When the asset is not found (or
   the material is not a vmat) the command returns before the undo record.**
4. Undo "Apply Material By Hotspot".
5. UV set (settings+0x74, FUN_180847870):
   - **== 3**: per channel, the active material asset's int "UVSet1FastTextureOp" / "UVSet2FastTextureOp" (asset
     vf 0x198, default 1) == 2 runs the "fast texture" op on that channel, else 0x180a67350 on that channel
     (channel 0, then channel 1).
     - The fast texture op 0x180a671d0(doc, faceSel, 1, M, channel) MarkElements each mesh and calls CMapMesh
       0x1809b4b50 → 0x1808ddfd0(faces, channel, node frame, M, align 1, flags 0xf). M is doc+0xe0c..0xe38, the
       work plane's to-local rows (CUT_TOOL.md).
     - CInitializeUsingComputeTextureAxes vf0 0x1808c8570 computes the axes as World Align does (0x180ae3c00). With
       flags & 2 it then sets the offsets from M's translation (+0x1c, +0x2c) modulo the face material's world mapping
       size: U.w = (tx − (int)(tx / w)·w) / scale.u, V.w = −(ty − (int)(ty / h)·h) / scale.v.
     - With the default work plane this is plain World Align. No material is assigned on this path.
     - **This is common**: in base CS2, 64 materials set UVSet1FastTextureOp 2 and 41 set UVSet2FastTextureOp 2. 16
       of them have a SubrectDefinition, e.g. de_cache/floor/ch2_floor_busstation_01.vmat. These keys come from the
       compiled asset info, not the .vmat text.
     - So with UV set All such a material gets World Align on UV1 and the hotspot fit only on UV2. Pick UV set 1 to
       hotspot-map UV1.
     - Port: `texture-init.ts alignFacesWithMatrix`, `hotspot-apply.ts fastTextureOnChannel`.
     - [I] tx / ty are computed as −(X·origin), −(Y·origin) in float (z, y, x order not checked against the work
       plane's inverse).
   - **else**: 0x180a67350(uvSet).

**0x180a67350(doc, faceSel, material, settings, channel)**, per mesh in GetSelectedFacesByMesh order [D]
1. Opens CPolygonMeshOperation "ApplyMaterialByHotspot" with op+0xd0 = 1 (0x180cdcaa0), then MarkElement.
2. With applyMaterial and a valid material: AssignMaterialToFaces 0x1809a8540 (face flag 0x80).
3. Groups the faces by material with 0x1808dc760: material order of first appearance, faces in selection order.
4. Per group:
   - Skips the group if the material asset is not found.
   - Loads the hotspot data (§2).
   - Reads the texcoord attribute of the channel (0x180cc4160).
   - texW = 0x1809eaf30, texH = 0x1809eae00: the world mapping size (`worldMappingSize` in material-texture.ts).
     [I] The UV2 texture flag 0x180cc4160 returns is passed to them; the port uses the material's one size.
   - Calls 0x180a683f0.
5. The op ends with mode 1: keep = true, so the new UVs stay and the face parameters are refitted.

**0x180a683f0 "Apply Hotspot UVs"(polymesh, xform, faces, data, attr, texW, texH, settings, uvSet, out)** [D]
1. Groups: each face alone with perFace, else 0x180a6cfe0 (§4.4).
2. W = texW · scaleX, H = texH · scaleY.
3. Per group:
   1. 0x180a69d00 → mode, A, B (§4.1).
   2. Unwrap 0x180d2a590(mesh, faces, mappingMode, mode, A, B) → corners and UVs (§4.2).
   3. 0x180a6b840 scales the UVs to the reference edges' lengths (§4.3).
   4. Copies the UVs and scales the copy by (1/W, 1/H).
   5. current = the bounds of the corners' present UVs in the read attribute (0x180d2cdb0, 0x180d320a0), shifted by
      the whole tile under the minimum. The floor is `(int)x`, minus 1 when x < 0, so −1.0 gives −2. With no UVs (a
      missing channel) the ±FLT_MAX start values go through cvttss2si's 0x80000000.
   6. 0x180b261f0(data, copy, current, random & 1, tiling, W, H) → min, max, rotated, tile (§5).
   7. If rotated: 0x180d30210 turns the **unscaled** UVs about index(A) so A → B runs along +V (mode 1) or +U
      (otherwise). Then the copy is made again and re-scaled by (1/W, 1/H).
   8. 0x180d37f00 fits the copy into [min, max] with the tile flag, k = 1.
   9. Mirror: H when (random & 2) and RandomFloat(0, 1) < 0.5, then V likewise with & 4 (one draw per enabled
      axis). 0x180d36690(h, v).
   10. Writes the copy (0x180d27220) to uvSet 3's every existing channel (0x180ccae10), else to uvSet when the mesh
       has it (0x180ccc220). The write to attribute 4 is dead code (that list is cleared first).
4. Flags every face 0x10 (0x180ccfa80).
5. Status message:
   - if a rect was found, or the data has no sets (*data == 0): "Updated uvs for %i faces" (the material group's
     face count);
   - else "Could not find any valid hotspot rectangles for the selected faces with the current hotspot settings.
     Falling back to mapping the whole texture." (level 3). The fallback rect is 0..1 with tile 0.

Port: `lib/hotspot/hotspot-apply-uvs.ts` (0x180a683f0) and `features/hotspot/hotspot-apply.ts` (0x180381e40,
0x180a67350). The uvSet-3 pass runs both channels in one undo record (one chain).

## 4. Per-group geometry

### 4.1 Reference edge 0x180a69d00 (`hotspot-ref-edge.ts`) [D]

**World positions.** The 3×4 node matrix (0x180bfde00) gives f(origin + p) for the port's translation-only nodes.

**Boundary edge directions (0x180a67d30).** For each boundary edge (FindBoundaryEdgesOfFaces 0x180caeba0, first-met
order), with d = head − tail and l = √((y² + z²) + x²):
- 1e-17f ≤ l ≤ 1e17f: d / l;
- otherwise: the double normalise 0x180bfcdf0.

**Scores (0x180a68090).** score_i = Σ_j |2·clamp(dot², 0, 1) − 1| · l_j / Σl. The threshold is mean · 0.875.

**Scan.** With z' = 1.01·|z|, the dominant axis is:
- x when |x| > |y| and |x| > z';
- otherwise y when |y| > z';
- otherwise z.

The x and y axes are skipped when threshold > score. **Axis z is never checked against the threshold** (Valve
quirk). An edge wins on value > best, so on a tie the first edge stays.

**A and B.**
- They are the face-vertices of the edge's tail and head on the group face, swapped so that A → B runs +X for an
  X edge but −Y / −Z for a Y / Z edge.
- mode = 1 for an X edge, 2 otherwise; 0 when there is no boundary edge or a vertex is missing.

### 4.2 Unwrap 0x180d2a590 (`hotspot-unwrap.ts`, `hotspot-unwrap-chart.ts`; solver `lib/uv-unwrap/`) [D]

The unwrap works in mesh-local space.
1. **Triangles (0x180cc46f0 with param 1, so no subdivision).** Each face, in input order, is triangulated by
   0x180d25020 against its float Newell normal. The triangle corners are half-edge handles; faceIds are face handle
   dwords.
2. **Face set (0x180d26c50).** A CUtlHashtable (min 32 buckets, fmix32).
3. **Walk (0x180d29990).** Two queues: smooth edges are read before hard ones. When both are empty, the next state-1
   face in bucket order starts a new island.
   - A neighbour across an edge goes onto Q1 when the edge is smooth (0x180cce430), else onto Q2.
   - Across the entry edge or a smooth edge, the corners of the two faces at each of the edge's vertices merge into
     one unwrap vertex (0x180d284e0).
   - A last pass gives every corner still without a vertex its own.
4. **Smooth edge (0x180cce430), all in float.**
   - An open edge is not smooth.
   - Edge flag bit 0 means hard; bit 1 means smooth.
   - Otherwise, with the smoothing cosine c: c > 0.99999 → hard; c < 1e-5 → smooth; else smooth when
     c + 1e-5 < n0·n1.
5. **Solver.** FUN_180d36df0(n, positions, nTris, tris, faceIds, mapping, mode, idx(A), idx(B)): Conforming (LSCM),
   Square, or Automatic. Its rows (0x180d2fe10) pair conj(W) with u + iv, so the conforming result reverses the
   triangles' winding (a CCW quad about +z comes out as (x, −y)). Nothing later undoes it, and the port keeps it.
6. **Output.** The corners in the corner hashtable's bucket order.

The earlier port of this function in `lib/mesh/unwrap-chart.ts` (Fast Texture work) uses one queue. The binary keeps
two (0x180d29f3d–f4f), and the difference moves seams.

### 4.3 Orient 0x180a6b840 (`hotspot-orient.ts`) [D]

Positions are local.
1. **First pass, 0x180a6b6c0(mode, iA, iB).** It scales U (mode 1) or V (mode 2) so the A–B edge's UV length matches
   its 3D length: k = √(l² − dv²) / |du|, or with du and dv swapped for mode 2.
2. **Second pass.** It then does the same for the other axis, on the face edge whose normalised UV delta is most
   along that axis (best > 0.01).
3. NaN or infinity results are kept, as Hammer keeps them.

### 4.4 Face groups 0x180a6cfe0 (`hotspot-groups*.ts`) [D]

**Islands.** FindFaceIslands 0x180cb4bc0 (pending list, swap-remove). The islands are then visited from last to
first.

**Split rule.** An island is split by 0x180d2d390 when:
- its boundary edges form a number of chains (0x180cb04b0) other than 1; or
- the chain count is 1 and 0x180d279f0 finds an inner hard edge.

A split island is removed, and its parts are appended to the end of the list; appended parts are not visited again.

**0x180d2d390, growing.** Groups grow breadth first from seeds taken in face-set bucket order. A face joins a group
when:
- it has the same signed dominant normal axis as the seed; and
- the edge to it is smooth.

**0x180d2d390, merging.** Then, repeatedly, it merges the pair with the smallest (min, max) face counts that
0x180d27550 allows. A pair may merge when:
- their normals are within 60°: 1 − n·n ≤ 1 − cosf(1.0471976f) = 0.5f;
- they share a smooth edge; and
- they share no hard edge.

## 5. Choosing the rect (`lib/hotspot/hotspot-match.ts`) [D]

**0x180b25f20.** Lists every rect whose texel size floorf(extent · texSize + 0.5) is positive on either axis.

**0x180b26780.** Scores the rects against the group's texel size (at least 1 per axis), unturned and, if the rect
allows rotation, turned.
- **Tiling** (tiling mode ≠ 0): a rect of tiling 1 with B ≤ A gets flag 4 and is scored on V only; tiling 2 with
  B ≥ A gets flag 3 and is scored on U only; both use aspect 0.95.
  - With "Only tiling", an orientation that cannot tile is skipped, but the turned one is still tried.
- **Other rects**: size = min of the per-axis min/max ratios; aspect = the smaller of the two aspect-ratio
  agreements.
- **Kept list**: a better size replaces the list; an equal size with a better aspect replaces it; an equal size and
  aspect appends, once per rect.
- **Valve quirk**: the texel size is a pair of **function statics** (0x182504504 / 0x18250450c) set on the first
  call of the process and never again. Every later apply measures in the first apply's W × H.

**0x180b261f0.**
- **here**: the kept rect the faces' current UVs sit in, by toroidal distance 0x180b27680 under 1/512. A tiling rect
  ignores the axis it tiles along.
- **No randomization**: the first kept rect.
- **Randomization**: RandomInt over the kept rects other than *here*, modulo n. Only when *here* exists does a tiling
  pick also slide by RandomFloat(0, 1) along its tiling axis.
- **Nothing kept**: not found.

**Steps on the UVs** (`hotspot-uv.ts`):

| Address | Step |
| --- | --- |
| 0x180d38260 | scale |
| 0x180d30210 | align |
| 0x180d37f00 | fit, with tile flags 1–4 |
| 0x180d36690 | mirror about the bounds' centre |

All of these are float, in the decompile's operation order.

[I] RandomInt / RandomFloat are tier0's uniform stream. The port draws from Math.random in the same call order. The
stream itself (seed and generator) is not reproduced, so a randomized result matches Hammer's distribution but not
its exact draws.

## 6. Tiles (0x180385850) [D]

The command takes the selected faces by mesh, or, with no selection, the hovered face (tool +0x488, with its hit
data at +0x490). With any faces it records undo "Change Tiles". Inside the record only CMapTileMesh nodes (vf 0x770)
are marked and changed (0x1809fecb0 → 0x180af64b0, mode 1 random, 3 next, 4 previous).

On a CMapMesh the record changes nothing. CS2 maps carry no tile meshes and the browser has none, so the port makes
the same empty record (`hotspot-commands.ts`).
