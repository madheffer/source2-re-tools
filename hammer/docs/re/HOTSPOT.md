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
- Port: `hotspot-settings.ts`, `hotspot-panel.ts`, `scale-validator.ts`, `components/HotspotScaleEdit.tsx`.
- **Number parsing [D, 2026-12-10]**:
  - 0x180283900 creates each validator as `QDoubleValidator(parent)` and then calls only `setRange(0.0001, 10000, 4)`
    (vtable +0x68). That leaves the default ScientificNotation and no setLocale call.
  - The validator therefore uses `QLocale()`, the default locale. No tool dll (hammer, toolframework2, tier0,
    assetsystem, propertyeditor, …) imports QLocale::setDefault, setNumberOptions or setLocale, so the default is
    the system locale with DefaultNumberOptions. On an English system (en-US, en-AU), the group separator is ','
    and it is not rejected.
  - Qt 5.15.2 validateWithLocale → validateChars (decDigits 4, DoubleScientificMode) accepts ',' after a digit
    and before the point. QLocale::toDouble (numberToCLocale) then requires groups of three.
  - The slots 0x1802871d0 / 0x180287230 call `QString::toFloat(text, nullptr)`. That is
    `QLocaleData::c()->stringToDouble(…, RejectGroupSeparator)`, and `ok` is ignored.
  - So "1,000" is Acceptable, but it reads as **0**, and Hammer stores a scale of 0 (then shows "0.0000").
    "1,0" and "1,0000" are Intermediate. ",1" and "1.0,0" are Invalid (the keystroke is refused). '.' is not
    reset by 'e', so "1.2e1.5" is Invalid.
  - **Port changed**, because the old regex refused every ','. `scale-validator.ts` now follows validateChars,
    numberToCLocale (English groups, whitespace trim), qt_asciiToDouble (double-conversion NO_FLAGS: overflow not
    ok, underflow not ok), and the C-locale toFloat (`scaleToFloat`). HotspotScaleEdit stores
    `scaleToFloat(text)`. Tests: `scale-validator.test.ts`.
  - Perf: validate + toFloat over 10 texts, 200 runs, p95 0.024 ms, max 0.081 ms (per keystroke).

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
  - Both flags go through KV3 GetBool 0x1813ef2a0 [D]: a missing member or a null value pointer gives the default
    (false); a bool its byte; a string V_StringToBool(s, false, null, null, 0); any other type 0x180655840 ≠ 0 (int64
    and uint64 as is, a double truncated by cvttsd2si, null / arrays / tables 0).
  - tier0 V_StringToBool 0x1801656a0 (20261112 export, disassembled) [D]: the empty string is false; A–Z-folded
    "true" / "1" true, "false" / "0" false, then (flags & 0x20 clear) "yes" true, "no" false; else the CRT strtol
    (radix 10 with flags 0) when it reads at least one character and stops at the NUL: the value ≠ 0; anything else
    logs "String '%s' can…" and returns the default (false). No CS2 file writes these flags as strings.
    Port: `lib/strtools/string-to-bool.ts`.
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
     - tx / ty [D]: 0x1808ddfd0 copies M to the generator's +0x10, so +0x1c / +0x2c are M[0][3] / M[1][3]. The
       to-local rows are MatrixInverseTR 0x180c00620 of the to-world rows (CWorkPlane +0x24 → +0x64):
       t.x = (X.y·(−o.y) + X.x·(−o.x)) + X.z·(−o.z), the same for Y, in float. A negated product and a sum of
       negated terms round exactly like the negation of the product and the sum, so the port's
       −((X.x·o.x + X.y·o.y) + X.z·o.z) is bit-identical.
     - The world mapping size there is read with the channel being initialized (InitializeFaceTextureParameters
       passes it, 0x1808de4d9), so channel 1 uses the UV2 size (below).
   - **else**: 0x180a67350(uvSet).

**0x180a67350(doc, faceSel, material, settings, channel)**, per mesh in GetSelectedFacesByMesh order [D]
1. Opens CPolygonMeshOperation "ApplyMaterialByHotspot" with op+0xd0 = 1 (0x180cdcaa0), then MarkElement.
2. With applyMaterial and a valid material: AssignMaterialToFaces 0x1809a8540 (face flag 0x80).
3. Groups the faces by material with 0x1808dc760: material order of first appearance, faces in selection order.
4. Per group:
   - Skips the group if the material asset is not found.
   - Loads the hotspot data (§2).
   - Reads the texcoord attribute of the channel (0x180cc4160) [D]: the requested channel when it is 0 or 1 and the
     mesh has it, else channel 0 when UV1 exists, else 1 when UV2 exists. Its index goes out too. The hotspot file
     was chosen by the requested set (0x1809eac40: uvSet == 1), and 0x180a683f0 writes the requested set only
     when the mesh has it; the resolved attribute is what it reads. So UV set 2 on a mesh without UV2 reads UV1,
     draws and reports as usual, and writes nothing.
   - texW = 0x1809eaf30, texH = 0x1809eae00 with that index [D]: CMaterial2 vf 0xb0 (materialsystem2 20261124
     0x18000b700) gets `index == 1` as its UV2 flag. It reads the int params WorldMappingWidth / WorldMappingHeight
     (default 0, MurmurHash2 of the lower-case names, seed 0x31415926), then with the flag WorldMappingWidth2 /
     WorldMappingHeight2, each defaulting to its UV1 value. 45 base CS2 materials set them. The texture-size fallback
     (vf 0xa8) takes no channel. Port: `materialMapping(path, uv2)` in decals/decal-keys.ts,
     `worldMappingSize(vmat, uv2)` in material-texture.ts.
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
7. **Solver speed.** `lib/uv-unwrap/lscm-solve.ts` builds its rows into the Fast Texture solver's containers and
   runs its CG (`lib/mesh/unwrap-linear.ts`, `unwrap-cg-wasm.ts`; docs/PERFORMANCE.md "Float solvers"):
   compressed typed-array rows, a sparse Aᵀ·A and the WebAssembly SIMD CG instead of row objects, a densified A and
   a dense B. It keeps the hotspot's own frame, right-angle corner and edge flags (`tri-frame.ts`). B keeps only
   its set entries: a dense zero cell adds 0·x_L = ±0 to a sum that is never −0, so it changes nothing. The one
   exception is a non-finite x_L, which turns every row of b into NaN, and the port keeps that case.
   `sparse-matrix.ts` is gone. `unwrap-patch-pin.test.ts` pins the exact uvs of 35 cases (5 patches × mappings
   0/1/2 × align modes 0/1/2, pinned / unpinned). It was printed before the change and passes unchanged.
   Perf (node, 4096-quad 64×64 grid, 8446 unknowns; the conforming CG is ~85 ms of each call, the pinned
   rectangle / snap solve ~12 ms), p95 / max:

   | case | before (20 runs) | after |
   | --- | --- | --- |
   | `unwrapPatch`, jittered bent grid, Conforming, align +U (40 runs) | 879 / 965 ms | 127 / 137 ms |
   | `unwrapPatch`, same, Square, align +U (40 runs) | 1159 / 1179 ms | 159 / 160 ms |
   | `unwrapPatch`, same, Automatic, align +U (40 runs) | 2330 / 2637 ms | 158 / 172 ms |
   | `unwrapPatch`, same, Automatic, no align (40 runs) | 1371 / 1500 ms | 164 / 184 ms |
   | `unwrapGroup` (chart + solver), flat grid, mappings 0 / 1 / 2 (25 runs) | — | 118–139 / 121–151 ms |
   | `unwrapGroup`, jittered bent grid, Conforming / Automatic no align (25 runs) | — | 168 / 236, 197 / 222 ms |
   | `unwrapGroup`, jittered bent grid, Automatic / Square, align +U (30 runs, 10 warm-up) | — | 175 / 191, 193 / 206 ms |

   Other sessions held the CPU at 45–100 % during every run, so these numbers are upper bounds. Per-run CPU time
   matched wall time (~140–185 ms of work per group call) except for runs where the process was descheduled.
   Those runs, at 100 % load, took 0.3–3 s and pushed some 30-run p95s to 0.3–1.3 s. The first calls in a fresh
   page run on baseline code (330 → 140 ms per call), mostly the JS around the kernel; `app/solver-prewarm.ts` warms
   both solvers behind the first load screen (docs/PERFORMANCE.md "Float solvers"). Margin under the 200 ms
   budget is thin, and the conforming CG (~85 ms) is two thirds of it.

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

RandomInt / RandomFloat are tier0 exports on one process-wide stream (tier0 20261112, disassembled) [D]:
- CUniformRandomStreamImpl at 0x1803cc328: GenerateRandomNumber_Locked 0x18015e2f0 is Numerical Recipes' ran1
  (16807 · idum mod 2^31 − 1, a 32-entry Bays–Durham shuffle, NDIV 2^26, 40 warm-up steps). SetSeed 0x18015e8c0:
  idum = −|seed|, iy = 0.
- RandomFloat 0x18015d360: min(0x3f7ffffe, (float)n · 2^-31) · (hi − lo) + lo in float. RandomInt 0x18015d570:
  n = hi − lo + 1; n ≤ 1 or a range over 2^31 returns lo without drawing; else draws until ≤ 0x7fffffff −
  (2^31 mod n) and returns lo + r mod n.
- The static initializer 0x1800057e0 seeds it with GetCurrentThreadId() ^ _time64() ^ bits(Plat_FloatTime()),
  folded hi32 ^ lo32 (GenerateDefaultRandomSeed 0x18015d6c0). Hammer reseeds it only in CMapTerrainDetail::vf9
  0x180beb980 and the Dota tile editor; CS2 maps have no terrain detail (OVERLAYS_NAV_DETAIL.md §3).
- Every Hammer RandomInt / RandomFloat caller shares that stream, e.g. CMapGroup colours on every load and
  creation, and Random Yaw.

Port: `lib/tier0/uniform-random.ts` (`tier0Random`, the same seed formula; a page has no thread id, so 0). The
hotspot choice, `groupColor` and Random Yaw draw from it, so draws interleave as in Hammer. A run's exact numbers
still depend on the start time, as Hammer's do.

## 6. Tiles (0x180385850) [D]

The command takes the selected faces by mesh, or, with no selection, the hovered face (tool +0x488, with its hit
data at +0x490). With any faces it records undo "Change Tiles". Inside the record only CMapTileMesh nodes (vf 0x770)
are marked and changed (0x1809fecb0 → 0x180af64b0, mode 1 random, 3 next, 4 previous).

On a CMapMesh the record changes nothing. CS2 maps carry no tile meshes and the browser has none, so the port makes
the same empty record (`hotspot-commands.ts`).
