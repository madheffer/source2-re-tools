# Mesh import (File > Import): DMX, OBJ, SMD, FBX

hammer.dll 20261112 (Ghidra / ReVa; addresses from `tools/re/out/b_old.json`). Names are in
`tools/re/names/manual_import.json`. D = decompiled and ported. Port: `web/src/lib/mesh-import/`,
`web/src/features/sessions/{import-export,import-readers,model-import}.ts`.

## 1. Command and model walk [D]

- **CHammerApp::Cmd_ImportFile** `0x180125590`:
  - Opens QFileDialog "Import" with the filter `Mesh formats (*.dmx *.obj *.fbx);;Datamodel (*.dmx);;Wavefront OBJ (*.obj);;FBX (*.fbx);;All Files (*.*)`.
  - The start directory is app+0x268. When that is empty: the content root (FUN_181480b20) + `models\` if
    g_pFullFileSystem vf 400 finds it, else the content root. After a pick (before loading), the field is set to the
    picked file's directory.
  - Cancel, or no active session: `QApplication::beep`. The port beeps in both cases.
  - Browser: the picker's `id` (`hammer-import`) keeps the last directory. A page cannot name a file-system path, so
    the first pick starts wherever the browser's picker starts.
  - The walk's return value (any mesh) is not used.
  - Then the loader `0x180136fb0`, `0x1809fa870(root, doc+0x10)`, and g_pDataModel vf 0x318 (unload).
  - **No undo scope** here or in AddNodeToWorld `0x1808794d0`, and no selection change. The port adds the nodes with
    `useHammer.setState` and no undo record.
- **Loader** `0x180136fb0`, by extension:
  - `fbx`: FUN_18068ef10, FUN_18069f840(path).
  - `obj`: CDmObjSerializer, FUN_181147210(path, 0, true, 1).
  - `smd`: CDmSmdSerializer (+0x10 = 1, +0x14 = 30.0f), FUN_1811408f0(2), FUN_181140320(path, 0).
  - Anything else: datamodel RestoreFromFile.
  - Port: `import-readers.ts`.
- **Model walk** `0x1809fa870` (`dme-model-import.ts`):
  1. Find the model: the root's `model` element if it IsA DmeModel, else the root; otherwise return false.
  2. FUN_181141c60(model, 0): ConvertToAxisSystem (§9).
  3. Collect the meshes:
     - If the root has a `meshes` element array, take its entries, cast to DmeMesh.
     - Otherwise run FUN_1809fa430 from the root. It visits each element handle once and adds every DmeMesh. Then it
       goes through the attribute list (the datamodel's list order, reverse creation): an element attribute recurses
       into its target; an element-array attribute recurses over **this element's `children`** array.
  4. If there is more than one mesh, create a CMapGroup (0x1809ec5f0) and AddNodeToWorld(doc, group, 0).
  5. For each mesh:
     - V_sscanf(name, "hammermesh-%s") / "%x". The result is unused.
     - CMapMesh_Create, ConstructFromDmeMesh(mesh, dme, 0, 0), then AddNodeToWorld. A null parent means the active
       instance target, else the world (`newNodeParentOf`).
     - The first referrer (newest first) that IsA DmeDag through attribute `shape` gives the transform: its absolute
       matrix (§8) → vf 0x88 SetOrigin(translation). Then normalize the columns (FUN_180bfb080, which drops scale),
       go to a quaternion and back (FUN_180c040c0), take MatrixAngles, and call vf 0x90 SetAngles.
     - FUN_1808670d0(mesh, 0); then group vf 0x1c8(mesh) reparents the mesh into the group.
  6. The node name is empty.
  - A mesh with no faces (no base state, or every face dropped) still becomes an empty CMapMesh.
  - A null (non-DmeMesh) `meshes` entry still counts toward the group test. Hammer then reads its name through the
    null pointer (`*(entry + 0x18)`) and crashes, with the group and the earlier meshes already added. The port
    skips such an entry. This is the one place it cannot follow Hammer.

**Readers.**
- OBJ and SMD: `lib/mesh-import/obj-reader.ts` and `smd-reader.ts`, including delta / combination OBJ files, the MSVC
  stable_sort and tier0's own number parsing and `sinf` / `cosf`. Notes in [MESH_IMPORT_OBJ_SMD.md](MESH_IMPORT_OBJ_SMD.md),
  names in `tools/re/names/manual_import_objsmd.json`.
- FBX (fbx2dmx 0x180695840; the SDK is CS2's `libfbxsdk_2020_3_1.dll`, with its own statically linked libm):
  `lib/mesh-import/fbx-reader.ts`, FBX 6 and 7. Notes and the three items that stay [U] (heap-address order, datamodel
  name spelling, a crash on duplicate edge pairs) are in [MESH_IMPORT_FBX.md](MESH_IMPORT_FBX.md), names in
  `tools/re/names/manual_import_fbx.json`.

**Browser hooks** (`features/sessions/`). The readers take the file system as injected calls:
- `import-folder.ts`: for an OBJ delta base, the user grants the file's folder once. It serves the delta glob (Win32
  wildcard, NTFS name order) and the side files (mtllib, delta files). For other OBJs no side file is read; the mtllib
  only adds `$DiffuseColor` / `$TransparentColor`, which the import ignores.
- `import-asset-host.ts`: the FBX material lookup's CONTENT / GAME existence tests come from the asset index (base
  game only).
- Not provided, because a page has no paths and the server does not expose the install roots: the FBX search paths,
  working folder, folder and file tests. The FBX texture-path and vmat-from-texture searches then see empty roots and
  no files, and the DmeSource is named from the file name; the import does not read DmeSources.

## 2. ConstructFromDmeMesh `0x1809accf0` [D]

`dme-to-polymesh.ts`:
- Operation label "ConstructFromDmeMesh".
- FUN_1815d8320 takes the base state: the `baseStates` entry named `bind` (V_stricmp) that IsA DmeVertexData. It
  calls its vf 0x18 Resolve, then the converter `0x1815d83a0(mesh, dme, vd, 0, warn 1, null)`. Without a base state
  the converter returns 0x3c00 and the mesh stays empty.
- FUN_1808b5eb0 (§6), then FUN_1808eaac0(mesh, 2) (§7).
- param_4 is 0, so SetSmoothingAngle `0x180cdc9c0` uses the node's 40 (CMapMesh+0x3bb0). It stores the cosine and
  marks normals dirty, so **the file's normals are not kept**: the writer computes them.
- MarkAllFacesChanged `0x180ccf9c0(0x14)`; vf 0x88 SetOrigin(0, 0, 0). No pivot recentering.

## 3. CDmeVertexData [D]

`dme-vertex-data.ts`:
- **OnConstruction** `0x18114db50` creates these attributes: `vertexFormat` (string array +0x98/+0xa0), `jointCount`,
  `flipVCoordinates` (+200). The 13 standard slots +0xf0..+0x120 start at −1; the vertex count is +0x124.
- **ResolveFields** `0x18114f1c0`, for each vertexFormat entry:
  - The attribute must be an array (type & 0x3f in 0x21..0x30).
  - `<name>Indices` must be an int array, except for `blendweights$0` / `blendindices$0`.
  - An entry with the same name (stricmp) reuses that field; otherwise the field is appended.
  - The standard table, as (name, type): position$0 v3, normal$0 v3, tangent$0 v4, texcoord$0/$1 v2, color$0 color,
    blendweights$0 float, blendindices$0 int, balance$0, speed$0, wrinkle$0, weight$0, cloth_enable$0 (float).
- **Resolve** `0x18114dc10`: the vertex count is the smallest indices count over the fields that have indices.
- **GetFieldBaseName** `0x18114fd70` and **GetFieldSemanticIndex** `0x18114fcc0` read **vertexFormat[i]**, i being the
  field index: the base is the text before `$` (63 characters at most), the channel is V_atoi of what follows.
  - Nothing after the `$` warns "Malformed fieldName in mesh: %s".
  - A value ≥ 0x80 warns "…, bad semantic index %i".

## 4. The converter `0x1815d83a0` [D]

**Vertex table** (`dme-corner-streams.ts`):
- Position registers as group 2, flags 3, std 0.
- Its rows are the position **data** array as is: one vertex per value, no welding.

**Face-vertex table:**
- FUN_1815d8140 runs for each other field:
  - The group comes from the element type (DAT_181d73890): v3 → 2, v4 → 3, v2 → 1, float → 0, int → 4, color → 3.
    Other types are skipped. The data must not be empty.
  - The standard id comes from a (name, channel) lookup in DAT_181d73920. Its 17 entries: position0 0, normal0 1,
    texcoord0 4, texcoord1 5, tangent0 2, blendweight0..3 / blendweights0..3 7..10, blendindices0..3 11..14.
  - Flags come from DAT_18181a4f0.
  - A field with no standard id: if `__ignoreInvalidAttributes` is false, it registers with flags 0 and std −1;
    otherwise it is dropped.
- The table count is the vertex count.
- **Register** FUN_1808b6440 (`dme-attr-table.ts`):
  - A row with the same name and channel (stricmp, any group) is returned as it is.
  - Otherwise the row takes the first free slot 0..5 of its group. This fails when the std id is already mapped.
- **Fill** passes, in this order: float 6db0, vec2 71d0, vec3 7480, vec4 7790, int 6ae0, color 7a40 (÷255).
  - For each used slot, find the field `name$ch`, or the bare name for channel 0.
  - The field must have the slot's type, indices, an indices count equal to the vertex count, and data.
  - value[i] = data[idx], using data[0] for idx < 0. A slot with no matching field keeps zeros.
- **flipV** FUN_1815dac00 runs when param_4 is 0 and flipVCoordinates is set. For the texcoord$0 and texcoord$1
  standard fields, the group-1 row of the same name and channel gets v = 1 − v.

**Faces** (`dme-face-sets.ts`), for each `faceSets` entry that IsA DmeFaceSet:
- **Material:**
  - With no material, the name is `materials/error.vmat`.
  - Otherwise FixupResourceNameExt(mtlName, "vmat") (FUN_18139f080 → 0x18139f140,
    `lib/strtools/resource-name-ext.ts`). A rejected name becomes "".
  - Names are deduplicated exactly (CUtlString ==), in first-seen order, before the set's faces are read.
- **Polygons:** runs of `faces` ended by −1 (FUN_181151110). Runs shorter than 3 are dropped.
- Each face stores its material index, corner count, face-set index, and start offset.
- Each corner stores `positionIndices[v]` (−1 when there is no position field) and v, the face-vertex table row.

**Face table:** materialindex (FUN_1808b4550 group 4, std 6) holds each record's material index.

## 5. Build `0x180ca5010` → `0x180ca5260` [D]

`polymesh-from-streams.ts`. The listener is detached while this runs.
1. Clear; set the material list; AddVertices(n). The vertex store copies the vertex table.
2. Run up to 10 passes, until a pass adds nothing or every face is in. For each face still pending:
   - Build the vertex list: skip negative indices and vertices already in the list.
   - Call AddFace `0x180c8e7c0`.
   - On success: append a face row (a copy of the record's face-table row). FUN_180cafdd0 finds the face's half-edge
     whose head is the first list vertex. From that half-edge, along next, for k < list length, append a corner row
     copying face-vertex row `cornerValue[start + k]`, where start counts the corners of every earlier record. The
     walk stops when it returns to its start.
3. Go over every half-edge in store order:
   - A missing corner row is appended (zeros), first for h, then for twin(h).
   - A missing edge row is appended with owner h.
4. Return the face count. The converter then warns "Conversion from DmeMesh to PolygonMesh removed %i of %i faces."
   and, for each failed record, " Failed to add face %i: %s" with the AddFace message (0x180cc28b0;
   `ADD_FACE_ERRORS` in `half-edge-mesh.ts`).
5. The wrapper runs RemoveInvalidComponents `0x180cd8220`. It has nothing to remove after AddFace.
6. RemoveIsolatedVertices runs with the listener active: in handle order, with swap-delete rows.

## 6. EnsureStandardStreams `0x1808b5eb0` [D]

`ensure-streams.ts`. Missing rows are added in this order, all with zero values:
- vertex position;
- corner normal, tangent, texcoord;
- edge flags;
- face materialindex (its flags are then set to 8), textureAxisU, textureAxisV, textureScale, flags.

Then the table at DAT_181769da8 sets flags 1 and vbloc 1 on these corner rows when they exist: VertexPaintTintColor,
VertexPaintBlendParams, VertexPaintBlendParams1, PerVertexLighting, VertexPaintDetailWeight.

Last, face lightmapScaleBias.

As a result, imported faces have zero texture axes and zero scale, and tangents are zero unless the file has them.

## 7. Materials and texture channel 1 — FUN_1808eaac0(mesh, 2) [D]

`uv2-rule.ts`:
- The material list is refreshed by FUN_1808e4960:
  - It counts faces per material. A face index past the list is reset to 0 and not counted.
  - It collects the unused names in list order, then removes each one by name (FUN_180cba990, first match) with
    FUN_180cd8d80. That is a **FastRemove**: the last entry moves into the freed slot.
  - Faces are re-pointed by name.
  - Port: `compactMaterials` in `dme-to-polymesh.ts`. The result is kept as `PolyMesh.materialOrder`. The writer lists
    those names first (only names a face still uses), then any other face material by first use.
- The UV2 rule below sees the compacted list, so an unused material cannot keep channel 1.
- FUN_1808dc410 builds each material's layout from FUN_181440e20 (material vf 0x98). A material that does not load has
  none.
- Each entry's semantic name goes to FUN_180d3e6e0, a stricmp lookup in the table at **0x1821e4e50**. Each row is
  (name, semantic, semantic index): posxyz, normal, …, `lowprecisionuv` 0, `lowprecisionuv1` 1, `uv` 0, `uv1` 1, …
  (all 31 rows are in `LAYOUT_SEMANTICS`). A row with semantic `texcoord` whose name starts with `lowprecisionuv` or
  `uv` adds its semantic index.
- If any material lists index 1, add corner texcoord:1 (std 5) and face textureAxisU:1, textureAxisV:1,
  textureScale:1 (16, 18, 20). **Otherwise remove them**, together with the file's texcoord:1.
- The browser reads the layout from thumbsrv `/material` `inputSignature` (VRF `Material.InputSignature`, element
  `Semantic`). A thumbsrv build without that field behaves like a material that does not load: no channel 1.

## 8. DmeDag transforms [D]

`dme-dag.ts`, `dme-math.ts`:
- **OnConstruction** `0x181152c20` creates `transform` +0xb8, `shape` +0xd0, `visible` +0x98, `children` +0xe8 and
  `disableOverride` +0xa8.
- **Local matrix** `0x1811539d0`, the first match of:
  1. a vector3 `vscale` scales the columns;
  2. a float `scale` scales them uniformly;
  3. otherwise QuaternionMatrix(orientation +0xb0, position +0x98).
- **Parent** `0x1811521b0`: the first referrer, newest first, that IsA DmeDag and refers through `children`.
- **Absolute matrix** `0x181151f20`:
  - Unless disableOverride is set, `overridePos` / `overrideRot` together with an `overrideParent` choose the
    position / rotation parent. The override parent must IsA DmeDag (FUN_1811435a0, using the same type symbol
    DAT_1826d3350 as the parent lookup).
  - If both parents are the same: abs(parent) · local.
  - Otherwise (from the disassembly at 0x181152023–0x1811520dd): abs(rotation parent) · local (FUN_180bf88a0), then
    the translation column is replaced by FUN_180bfde00(abs(position parent), local translation). That is
    FUN_180bfcfe0, a row dot with w = 1, so the position goes through the position parent's full transform.

## 9. Axis system `0x181141c60` [D]

`dme-axis-system.ts`:
- The predefined table DAT_1821f23e0[0] is (up 3, forward 1, cs 0).
- The model needs an `axisSystem` element (+0x170), and the target must pass IsValid `0x1811535f0`. If the model is
  already in that system, nothing changes.
- The conversion is `0x1811533f0`: M(target) · M(model)⁻¹, where M is `0x1811532c0` with columns forward, left, up.
  The tables DAT_181a025ac / 025c0 / 025e8 index the axis vectors DAT_181a02620 (−X +X −Y +Y −Z +Z).
  M(model)⁻¹ is FUN_180bfb2d0; M is orthonormal with 0 / ±1 entries, so the transpose is exact.
- Only the target is validated (0x181141d0e), never the model's own system. An invalid model system indexes the
  tables out of range. The neighbouring words (0x181a02500–0x181a025b7, and 0x181a02668 on) are relocated 64-bit
  pointers, so the result depends on where the DLL loads and cannot be reproduced. The port converts nothing in
  that case.
- `0x181142900` changes **only the top-level `children` dags**: position' = R·position and
  orientation' = q·orientation. Vertices are not changed.
- For each top-level dag, the same function also:
  - turns the bind-pose transform the same way. That is the model's `baseStates` entry named `bind`
    (FUN_181141e70, stricmp; a non-DmeTransformList entry compares as ""), entry *i* of its `transforms`, where *i*
    is the dag's first index in `jointList`. It applies only when *i* < the count and the entry IsA DmeTransform.
  - runs FUN_181142200, which turns the dag's animation. Every DmeChannel whose `toElement` is the dag's transform
    (same file id) has each layer of its `log`'s `layers` turned:
    - DmeVector3LogLayer: v' = FUN_180bfde00(R, v);
    - DmeQuaternionLogLayer: q' = MatrixQuaternion(normalized columns of R · QuaternionMatrix(q)) (FUN_1812126c0,
      pre-multiply flag 1).
  - The import reads only the dag transforms, but the port turns all three, as Hammer does (`convertToAxisSystem`
    takes the file's referrers).
- The axisSystem is then reset to the target.

## 10. Writing an imported mesh

`PolyMesh.cornerLayout` keeps the face-vertex table in save order (group 0..4, slot 0..5; FUN_1815dcab0).
`lib/vmap/corner-layout-writer.ts` writes one stream per row:
- name `%s:%i`;
- standardAttributeName g_PolygonMeshStandardAttributeNames[std], or "" when there is none;
- the row's semantic, vbloc and flags.

Rows other than texcoord:0/1, normal:0 and tangent:0 are kept in `PolyMesh.streams["name:ch"]`.
