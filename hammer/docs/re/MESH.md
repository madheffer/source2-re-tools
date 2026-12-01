# Mesh editing (hammer.dll 20261124)

What this covers: CMapMesh and its polygon mesh, the half-edge storage, the mesh operations,
the selection model, texture parameters and justify, and the primitive generators.
Names are in `tools/re/names/manual_mesh.json` (313 entries).

Evidence tags:
- **[D]** decompiled (ReVa) or disassembled and read.
- **[S]** placed by a string: an operation label, an assert path or an undo label.
- **[I]** inferred from callers, argument use or alphabetical position. Not read.

All addresses are hammer.dll 20261124 (image base 0x180000000).

## 1. Where the code lives

- **No meshsystem.dll import.** hammer.dll imports only USER32, GDI32, fbxsdk, Qt5, tier0,
  KERNEL32, ADVAPI32, embree3 and WS2_32. The polygon mesh and half-edge library is
  statically linked, the same code resourcecompiler links (source2-compiler's rc names
  `HalfEdge_*` and `HammerMesh_*` describe the same functions under other addresses).
- **Correction to the store bases below [D]:** the slot-word base is `store + 0x5b8` with the
  vertex store at polymesh+0xd0 (position slot word at +0x688: TransformPositions 0x1808e97f0,
  ExtrudeEdges) and the edge store at +0x1fa8 (flags slot word at +0x258a: 0x1808e73e0). The
  face store at +0x29f8 (slot words +0x2fb0) is as listed.
- **Three layers, each in its own address band:**

| layer | band | what it is |
|---|---|---|
| `CMapMesh` (mapdoclib/mapmesh.cpp) | 0x18099fff0-0x1809baff0 | map node. Every op is `this+0x498` plus a call down. |
| `CHammerPolyMesh : CPolygonMesh` | 0x1808afff0-0x1808efff0 | attribute-aware ops (materials, UVs, flags). |
| `CPolygonMesh` / `CHalfEdgeMesh<int,EdgeDataPair_t,int>` | 0x180c7fff0-0x180d6fff0 | the generic core: topology, data streams, bevel, collapse, merge, triangulate (meshutils remesh.cpp and triangulatepolygon.cpp sit here too). |

- **Names within each band are alphabetical**, MSVC's emission order. Every op opens a
  `CPolygonMeshOperation` with a literal label, which pins most addresses:
  - `CHammerPolyMesh` runs AddExtraAttributeStream 0x1808b4990 … ApplyTransform* …
    BridgeEdges 0x1808bd650 … WrapFaceTextureParameters 0x1808ebe00.
  - `CMapMesh` runs BevelEdges 0x1809aa270 … MergeVertices 0x1809b5d40.
  - Unlabelled functions are named [I] from their slot in that order.

### The operation bracket [D]

Every op, at every layer:

```
CPolygonMeshOperation op;            // 0x180c898e0(op, "Label", flag, bRecord=1): strncpy name[0x40]
mesh->BeginOperation(&op);           // 0x180c96d70: if mesh+0x3478 == 0, store op and snapshot the
                                     //   modification counters of every element and data store
... work ...
mesh->EndOperation(&op);             // 0x180caa250
op.~CPolygonMeshOperation();         // 0x180c89ea0
```

- **Nested ops:** an op called from inside another sees `+0x3478` already set and does not
  start a second record.
- **RAII form:** `0x180157490(scope, mesh, "FlipAllFaces"/"BevelFaces", 0, 1)`.

### Undo bracket at the tool level [D]/[I]

This shape repeats in every Cmd handler (Cmd_FlipNormals 0x180384100, Cmd_Collapse 0x18036ee40):

```
if (selectionSet->vf_0xd8()) return;                     // empty selection: no-op
undo = GetUndoManager();                                 // 0x18086dca0
CUndoManager_BeginUndo(undo, doc, "Flip faces", 0);      // 0x18086e4f0
selectionSet->GetSelectedFacesByMesh(&lists, &meshes);   // 0x18091ecc0 / 0x180917a50 / 0x18090f660
for each mesh: CUndoManager_MarkElement(undo, mesh+200, 1); CMapMesh::Op(mesh, list)
tool->vf_0x178();                                        // refresh the selection display
```

Undo labels seen in this pattern: "Flip faces", "Collapse edges", "Select edge rings",
"Select edge ribs", "Select loop", "Bake subdivision" and "Recompute subdivision texture
coordinates".

## 2. Data layout

### CMapMesh (RTTI `CMapMesh : CMapMeshBase : CMapNode`, vtable 0x18176e8e0, 263 slots)

| offset | field | evidence |
|---|---|---|
| +0xc8 (200) | element passed to `CUndoManager_MarkElement` (the DmElement part) | [D] every Cmd |
| +0x498 | `CHammerPolyMesh` (about 0x3480 bytes) | [D] `GetPolygonMesh` 0x1808f7cc0 returns `this+0x498`; wrappers add 0x498 |
| +0x3bac | bool, gates vf 0x820/0x828 (0x1809b6070/0x1809b60a0) | [D] |
| +0x3bb8 | byte set by 0x1809b8b80 | [D] |
| +0x3c18 | physicsSimplificationOverride (bool) | [D] 0x1809b8b30, same offset in rc |
| +0x3c1c | physicsSimplificationError (float) | [D] 0x1809b8ae0 |
| +0x3b50…+0x3b76 | fade, renderwithdynamic, keep_vertices and other embedded properties | rc CMapMesh_Ctor; layout matches |

CMapMesh vtable slots established here [D]: vf19 SetScales, vf25 DoTransform, vf127 PostLoadFromFile,
vf140 SetPivotPosition, vf143 BakeTransform and vf257 MergeMesh. CMapMeshBase vf200 is
ConvertMeshForBuilder.

### CPolygonMesh / CHammerPolyMesh (polymesh = CMapMesh+0x498)

The topology `CHalfEdgeMesh` sits at polymesh+8; topology functions take `polymesh+8`.
Offsets below are relative to the polymesh.

**Handles [D].** A handle is 16 bytes:
- dword 0 packs `index (bits 0-21, 0x3fffff = invalid) | serial (bits 22-31)`. The rest is
  padding or cache.
- **Resolving:** `index < tableCount`, then `table[index]` (0x18-byte entries) gives
  `{int dense @+0, uint check @+8}`. The handle is live when `(check & 0x3fffff) == index`,
  the serials match (`(check ^ h) & 0xffc00000 == 0`) and `dense != -1`.
- **Stores:** dense arrays plus handle tables, as the rc port (`HalfEdgeMesh.Container`). A
  new element takes the FIFO free-list head; a removal swap-deletes and appends its handle
  to the free list. **Dense order is what every "for each face" walks, so the order of new
  elements is parity-critical.**

| polymesh offset | store | record |
|---|---|---|
| +0x20 dense / +0x30 count / +0x38 table | vertices | 0x20 bytes: +0x00 outgoing half-edge handle, +0x10 vertex-data index |
| +0x58 / +0x68 / +0x70 | half-edges | 0x50 bytes (below) |
| +0x90 / +0xa0 / +0xa8 | faces | 0x20 bytes: +0x00 first half-edge handle, +0x10 face-data index |

The half-edge record (0x50 bytes) [D] (IsEdgeOpen 0x180cce320, GetFacesConnectedToEdge 0x180cc3bc0,
FlipAllFaces 0x180cc03a0, BevelFaces 0x180c98190):

| off | field |
|---|---|
| +0x00 | vertex handle (the vertex the half-edge points to, per the rc port) |
| +0x10 | twin (opposite) handle. The edge's canonical half is the lower index of the pair (BevelFaces picks `min(h, twin)`) |
| +0x20 | next handle |
| +0x30 | face handle (invalid = the open side) |
| +0x40 | int edge-data row (shared by both halves of the edge); +0x44 int face-vertex (corner) row: its UV, normal, tangent and paint row. [D] OnEdgeAdded 0x180ce1330, InterpolateFaceVertexData 0x180ccdcc0. The corner sits at the head vertex [I] (§4.17) |

**Data stores [D]** (BevelFaces snapshots each, CollapseEdges lerps the vertex ones).

- Each store holds typed stream arrays; the five element types have their own copy helpers
  (0x180ca66c0, 0x180ca68c0, 0x180ca6b00, 0x180ca6da0, and 0x180ca66c0 again).

| store | base | count | streams | counters |
|---|---|---|---|---|
| vertex data | +0xe0 | +0x6c0 | +0x6f8, +0x7b0, +0x880, +0x968, +0xa68 | +0x6d8/+0x6e0 |
| face-vertex (corner) data | +0xb20/+0xb30 (with +0x1570) | | | |
| edge data | +0x1fb8 | +0x2598 | +0x25d0, +0x2688, +0x2758, +0x2840, +0x2940 | |
| face data | +0x29f8 (+0x2a08) | +0x2fe8 | +0x3020, +0x30d8, +0x31a8, +0x3290, +0x3390 | |

- **Attribute slot words:** a standard attribute's slot word sits at `store + 0x5b8 + 2*id`,
  two bytes `{streamType, streamIndex}` (0xff = none). For the face store that is
  `+0x2fb0 + 2*id`:
  - materialindex (id 6) is at +0x2fbc;
  - flags (21) is at +0x2fda;
  - textureAxisU (15) is at +0x2fce.
- Elsewhere: current op at +0x3478; material count at +0x34a0 (BridgeEdges bounds-checks the
  index against it); smoothing cosine at +0x3470 (rc).
- `sizeof(CHammerPolyMesh)` is 0x3480 or a little more: ThickenFaces builds one in a
  0x3480-byte stack buffer.

**Standard attribute ids [D]** (name table 0x1821e5250, semantics 0x1821e5310):

```
0 position  1 normal  2 tangent  3 color  4 texcoord  5 texcoord1  6 materialindex
7-10 blendweight0-3  11-14 blendindex0-3  15 textureAxisU  16 textureAxisU1
17 textureAxisV  18 textureAxisV1  19 textureScale  20 textureScale1  21 flags
22 lightmapScaleBias  (23 displacement, semantic table only)
```

- **Texture channel n** (0 or 1; 3 = all) maps through `GetTextureChannelAttributes`
  0x180cc7d30 to `{U id, V id, Scale id}` = {15+n, 17+n, 19+n}.
- **Storage [D]** (SetFaceTextureParameters 0x1808e6c50):
  - U and V are Vec4 (xyz axis, w offset in texels);
  - Scale is Vec2.

### CDmePolygonMesh (the .vmap form) [D]

`CDmePolygonMesh::OnConstruction` 0x1815e05d0 declares, in order:

| offset | attribute | type |
|---|---|---|
| +0x98 | vertexEdgeIndices | int[] |
| +0xb8 | vertexDataIndices | int[] |
| +0xd8 | edgeVertexIndices | int[] |
| +0xf8 | edgeOppositeIndices | int[] |
| +0x118 | edgeNextIndices | int[] |
| +0x138 | edgeFaceIndices | int[] |
| +0x158 | edgeDataIndices | int[] |
| +0x178 | edgeVertexDataIndices | int[] |
| +0x198 | faceEdgeIndices | int[] |
| +0x1b8 | faceDataIndices | int[] |
| +0x1d8 | materials | string[] |
| +0x208 | vertexData | element `CDmePolygonMeshDataArray`; flag 0x1000 set on the attribute |
| +0x220 | faceVertexData | element |
| +0x238 | edgeData | element |
| +0x250 | faceData | element |
| +0x268 | subdivisionData | element `CDmePolygonMeshSubdivisionData` |

- **"edge" here means half-edge.** edgeVertexIndices, edgeOppositeIndices (twin),
  edgeNextIndices and edgeFaceIndices map 1:1 onto record +0x00/+0x10/+0x20/+0x30 above.
  edgeDataIndices is the full-edge data row; edgeVertexDataIndices is the corner (+0x44).
- **Each data array** holds `CDmePolygonMeshDataStream` elements:
  - name/semanticName, semanticIndex, vertexBufferLocation, dataStateFlags, data (0x1815db800);
  - subdivisionBinding is a `CDmePolygonMeshSubdivisiondataBinding` with targetDataType,
    targetStreamIndex and streamSourceType (0x1815db6e0);
  - subdivisionLevels (0x1815dbc30).
- **Load:** "Conversion from DmeMesh to PolygonMesh removed %i of %i faces" (0x1815d83f9)
  marks the DmeMesh → CPolygonMesh path; `CMapMesh::ConstructFromDmeMesh` 0x1809acce0 is the
  node side.

## 3. Operation catalogue (command → handler → op)

Handler addresses are the bound functions from `docs/data/bindings.json` (`Class::Cmd_*`).
A missing handler means the command has no direct callback (routed through the base class
or UI).

**Edge tool (`CToolPolyEdgeSelection`)**

| command | handler | CMapMesh op | polymesh op | tag |
|---|---|---|---|---|
| Collapse | 0x18036ee40 | CollapseEdges 0x1809ab3f0 | CPolygonMesh::CollapseEdges 0x180ca04b0 | D |
| Dissolve / DissolveAgressive | 0x18036c7f0 | DissolveEdges 0x1809af970 | CHammerPolyMesh::DissolveEdges 0x1808cbce0 | D |
| Bevel | 0x18036e920 | BevelEdges 0x1809aa270 | CPolygonMesh::BevelEdges 0x180d0d7f0 (§4.10) | D |
| BevelTool | 0x18036edb0 | → CToolBevel (UpdateBevelParameters 0x1802d1690 → 0x180d0d7f0) | | D |
| Bridge | 0x18036cbe0 | BridgeEdges 0x1809aad60 / BridgeEdgeLists 0x1809aa8e0 | CHammerPolyMesh::BridgeEdges 0x1808bd650 | S/D |
| BridgeTool | 0x18036cfb0 | → CToolBridge (UpdateBridgeParameters 0x1802dd8e0) | BridgeEdgesInterpolated 0x1808bd830 | S |
| Merge | 0x18036d040 | MergeEdges 0x1809b5570 / MergeOpenEdges 0x1809b5b50 | | S |
| Connect / ConnectSmooth | 0x18036dcc0 | ConnectEdges 0x1809acba0 | CPolygonMesh::ConnectEdges 0x180ca4380 (§4.13) | D |
| Smooth | 0x18036dff0 | SmoothEdges 0x1809b8d40 | | I |
| CreatePolygonFromEdges | 0x18036bda0 | CreateFaceInEdgeLoop 0x1809af1d0 | | S |
| SetNormalsDefault / Hard / Soft | 0x18036f1b0 | AssignSmoothingModeToEdges 0x1809a86b0 | 0x1808bb750 | D |
| WeldUVs | 0x18036f4a0 | | AverageEdgeUVs 0x1808bb9e0 | D |
| Extrude (drag) | gizmo | vf69 SetupForExtrude 0x18036c060, vf70 FinishExtrude 0x18036c530 | ExtrudeEdges 0x1808ce0b0 (§4.11) | D |
| ExtrudeAlongEdges | | "ExtrudeEdgeLoopsAlongEdges" 0x180373eb0 ("The profile edge loop(s) must only contain open edges.") | | S |
| Extend | | ExtendEdges 0x1809afe40 | 0x1808cd420 | S |
| CutTool / ArcTool | | → CToolEdgeCut / CToolEdgeArc (UpdateArcParameters 0x180313140) | | S |
| SelectRing / SelectRibs | 0x18036f0b0 / 0x18036f130 | CPolyEdgeSelectionSet::SelectRings 0x180919280 / SelectRibs 0x180919040 | | D |

**Face tool (`CToolPolyFaceSelection`)**

| command | handler | CMapMesh op | polymesh op | tag |
|---|---|---|---|---|
| FlipNormals | 0x180384100 | FlipAllFaces 0x1809b1420 | CPolygonMesh::FlipAllFaces 0x180cc03a0 | D |
| Collapse | 0x1803830b0 | CollapseFaces 0x1809ab470 | | S |
| Combine | 0x180382e00 | CombineFaces 0x1809ab680 | DissolveEdges (CombineFaces calls 0x1808cbce0) | D |
| QuadSlice | 0x1803817f0 | QuadSliceFaces 0x1809b6330 | 0x1808e2da0 | D |
| RemoveBadFaces | 0x180385440 | RemoveBadFaces 0x1809b75e0 | 0x1808e3f10 | D |
| Thicken / ThickenTool | 0x180387d40 / 0x18038b500 | ThickenFaces 0x1809ba640; CToolThicken UpdateThickenParameters 0x1803c0830 | 0x1808e85c0 | D |
| FaceBevelTool | 0x18038b590 | → CToolFaceBevel (UpdateBevelParameters 0x18032cdd0 → ExtrudeFaces 0x1808ce7d0) | | D |
| Extrude (drag) | gizmo | vf69 SetupForExtrude 0x180380e40 | ExtrudeFaces 0x1808ce7d0 | S |
| Bridge | 0x180381c40 | (face bridge) | | |
| MergeMeshes / Extract / Detach | 0x180384e80 / 0x180384de0 | MergeMesh 0x1809a18a0; "MergeFaces" 0x1803898b0 | CopyFaces 0x1808ca440 | S |
| Mirror | 0x180385670 | | | |
| ApplyMaterialToSelection / PaintMaterial | 0x180381d20 / 0x1803824c0 | | AssignMaterialToFaces 0x1808bb590 | S |
| ApplyMaterialByHotspot(PerFace) | 0x180381e40 | "ApplyMaterialByHotspot" 0x180a67340, "Apply Hotspot UVs" 0x180a683e0 | | S |
| WrapTexture / WrapTextureToSelection | 0x180382960 / 0x180382ad0 | | WrapFaceTextureParameters 0x1808ebe00 | S |
| Justify* / Align* / Nudge* / Rotate* / Flip* | via the UI | | Justify 0x1808dfeb0, Rotate 0x1808e58d0, Scale 0x1808e5cb0, Flip 0x1808d6010, FlipFaceUVs 0x1808d6420 | S |
| BakeSubdivision | 0x180387700 | BakeSubdivisionForFaces 0x1809aa240 | 0x1808bd060 | D |
| Inc/DecreaseSubdivisionLevel, SetSubdivisionLevel0-5 | "Set Subdivision Level" 0x1803b4d24 | | | S |
| UpdateSubdivisionUVs | "Recompute subdivision texture coordinates" 0x180383581 | | | S |

**Vertex tool (`CToolPolyVertexSelection`)**

| command | handler | CMapMesh op | polymesh op | tag |
|---|---|---|---|---|
| Merge / MergeTarget / MergeFixed | 0x180393d60 | MergeVertices 0x1809b5d40 | MergeVerticesWithinDistance 0x180cd26e0 | D |
| CreateNewEdge | 0x180393450 | "ConnectVertices" | | S |
| WeldUVs | 0x180395d70 | | AverageVertexUVs 0x1808bc600 | D |
| Bevel | | BevelVertices 0x1809aa450 | | S |
| Extrude / Extend | | ExtrudeVertices / ExtendVertices 0x1809b0630 | ExtrudeVertex 0x1808cee20 | S |

**Other tools and object-level ops**

| command | handler | op | tag |
|---|---|---|---|
| Clipper DoClip (0x1802e34c0) | | preview 0x1802e16b0: mode 0 → CMapMesh::SplitByPlane 0x1809b9e50 → ClipFacesByPlane 0x180c9db10; mode 2 → CMapMesh::CutEdgeByPlane 0x1809af4b0 → CHammerPolyMesh::CutEdgeByPlane 0x1808cb920 (§4.14) | D |
| Mirror tool, Selection MergeSelectedMeshes / MergeMeshesByEdge | | MergeMesh 0x1809fb840; "MergeOpenEdgesAndMeshes" 0x180b1b940 | S |
| Displacement | | "AdaptFacesToDisplacement" 0x180cf4470 | S |

The modal tools (Bevel, Bridge, EdgeArc, EdgeCut, FaceBevel, Thicken) share one pattern.
They keep a working copy and re-run on every parameter change: "Update*Parameters". The
`RemoveModifiedFaces` / `RemoveUnmodifiedFaces` scopes (0x1802d0e60, 0x1802dcf00, 0x180311c40,
0x18032c500, 0x1803bff60) roll back the last preview before the op re-runs.

## 4. Algorithms (port-grade where marked [D])

### 4.1 ExtrudeFaces [D] (CHammerPolyMesh 0x1808ce7d0, core CPolygonMesh::BevelFaces 0x180c98190)

`ExtrudeFaces(faces[], dist, inset, outNewFaces?, outPairs?, outCaps?)`:
1. **Snapshot.** BevelFaces snapshots:
   - per face corner, the vertex data (all 5 vertex streams) and the face-vertex data;
   - per corner, the edge data, and per face, the face data.
   - Corner numbering is cumulative: face k's corners start at `sum_{j<k} valence(j)`, walked
     from the face's first half-edge through `next`.
2. **Topology.** `CHalfEdgeMesh::BevelFaces` 0x180c96ed0 detaches each selected face and
   inserts one side quad per boundary half-edge. It returns the side faces, plus
   (oldFace, newFace) pairs for cap/side correspondence.
3. **Data.** BevelFaces writes the snapshot back: each new element takes its source corner's
   data.
4. **Face attributes.** Every new face copies **materialindex** and **flags** from its source
   face (`pair.second ← pair.first`).
5. **Caps (optional).** When the caller asks for outCaps, each cap is resolved through
   0x180cb0400/0x180cbc9f0 (the face across the paired half-edge).
6. **Offset.** `OffsetFacesAlongNormal(faces, dist, inset, 0)` 0x1808e12e0 runs **only if
   dist ≠ 0 or inset ≠ 0**. A zero-distance extrude (the drag start) leaves coincident
   geometry.

Face-tool drag extrude calls SetupForExtrude, which runs ExtrudeFaces with 0 distance and
then moves the caps with the gizmo. CToolFaceBevel calls ExtrudeFaces twice per update with
(extrude, inset).

### 4.2 ThickenFaces [D] (0x1808e85c0)

`ThickenFaces(faces, thickness, bFromCenter, outNewFaces)`:
1. **Islands.** `FindFaceIslands` 0x180cb5380 splits the faces into connected islands.
2. **Open-boundary check.** For each island, `FindBoundaryEdgesOfFaces` 0x180caeb90 lists
   its boundary edges. If any of them is **not open** (`IsEdgeOpen`), the island is skipped.
3. **From centre.** If bFromCenter: `OffsetFacesAlongNormal(island, thickness*0.5, 0)`.
4. **Build the other side.** In a temporary `CHammerPolyMesh` (0x3480 bytes, settings: ints
   1,2 and an empty bbox):
   1. CopyFaces(island → temp);
   2. FlipAllFaces(temp);
   3. ExtrudeFaces(temp, island, thickness, 0, …, outPairs);
   4. MergeMesh(this ← temp, identity) with outPairs mapped.
5. **Weld.** Concatenate the original boundary edges and the new ones, take
   GetVerticesOfEdges, then `MergeVerticesWithinDistance(verts, 1e-6 (0x358637bd), 0, 1, 0)`.

### 4.3 FlipAllFaces [D] (CPolygonMesh 0x180cc03a0; Cmd_FlipNormals)

- **Whole mesh.** The CMapMesh wrapper passes a **null list**, so FlipNormals reverses
  **every face of each mesh that has a selected face**, not only the selected faces (wrapper
  0x1809b1420: `xor edx,edx`).
- With a null list, all faces are collected (0x180d03910).
- For every half-edge, the face-vertex data index of `next` (+0x44 of the next record) is
  saved and written back onto the half-edge. Corner data therefore stays on the same corner
  after reversal. Then the loops are reversed (0x180d031b0).

### 4.4 CollapseEdges [D] (0x180ca04b0)

1. **Group.** Edges are grouped into connected sets (0x180cb04a0 on the topology).
2. **Collapse.** For each set, a per-set data accumulator is created (0x180c962c0 over the
   set's vertices). Each edge is collapsed with `0x180c9f8d0(mesh, edge, t=0.5, &newVertex,
   &renames)`. Renamed handles are patched into the remaining list.
3. **Data.** The surviving vertex gets the set's averaged vertex data, all 5 streams
   (0x180cdbb60 … 0x180cdba50), so the result is the midpoint for one edge and the average
   for a connected set.

### 4.5 DissolveEdges [D] (0x1808cbce0)

`DissolveEdges(edges, bFacesMustBeCoplanar, removeCondition)`:
1. **Vertex snapshot** (only if removeCondition ≠ 0): gather the edges' vertices
   (0x180cb62b0 → 0x180cbef80) and store each vertex's edge count (0x180ca38d0).
2. **Per edge:**
   1. Skip the edge unless both sides have faces (open edges are not dissolved).
   2. If bFacesMustBeCoplanar, require `dot(n0, n1) ≥ 0.99`, with the face normals from
      0x180cc2c30.
   3. Dissolve (0x180ccb3c0) and collect the two end vertices (0x180ca9600).
   4. For each end vertex left with exactly **2** edges, `AreEdgesColinear(e0, e1, 5°)`
      decides removal:
      - 1 = remove if colinear;
      - 2 = remove if colinear, or if the vertex is not open;
      - 3 = always remove.
   5. Queued vertices are removed afterwards (RemoveColinearVertex).

The same conditions appear in the s&box/VRF PolygonMesh port (`DissolveRemoveVertexCondition`),
which agrees with this read. Cmd_Dissolve vs DissolveAgressive pick the flag values; not
traced.

### 4.6 BridgeEdges (pair) [D] (0x1808bd650)

1. Find the face of edge A: `GetFacesConnectedToEdge` gives its two sides; the valid one is
   kept.
2. The core `CPolygonMesh::BridgeEdges(A, B, &newFace)` 0x180c9a130 adds the quad.
3. The new face gets A's face's **materialindex**: `SetFaceMaterialIndex`, validated against
   the material count at +0x34a0, else -1.
4. Lists of edges (`BridgeEdgeLists` 0x1809aa8e0) require equal counts ("The two sets of
   selected edges do not contain the same number of edges: %i != %i").

### 4.7 QuadSliceFaces [D] (0x1808e2da0)

- **Reserve:** `(cutsU+1)*(cutsV+1)*faceCount` output faces.
- **Per face:**
  - with 4 corners (0x1800bf5a0 counts them), slice directly with
    `0x180cd4830(face, corners, cutsU, cutsV, out)`;
  - otherwise derive 4 corners with `0x180caf310(face, cornerAngleThreshold, &corners)` and
    slice only if that yields 4.
- Afterwards the new faces are marked (0x180ccfa70 with flag 0x10) and returned.

**QuadSliceFace [D]** (0x180cd4830(face, corners, cutsU, cutsV, …), op scope "QuadSliceFace";
also used by the bevel profile):
1. **Sides.** 0x180cb5da0 splits the face boundary at the four corner vertices into
   c0..c3, in face order from the first corner. Four side chains are built (0x180d6d960), each
   a vertex list plus normalized cumulative arc length in [0,1] (0x180d6dc70):
   - `S_A = c0→c3` (built c3→c0, then reversed with 0x180d6e490, which flips the params
     `p → 1-p`);
   - `S_B = c1→c2`;
   - `S_C = c0→c1`;
   - `S_D = c3→c2` (built c2→c3, then reversed).
2. **Pass 1:** `Slice([S_C, S_D], cutsU)`. **Pass 2:** `Slice([S_A, cut chains of pass 1…,
   S_B], cutsV)`.
3. **Slice(chains, cuts)** (0x180c8e060) needs ≥ 2 chains in one mesh.
   1. **Cut points, chain by chain in list order** (0x180d6d360), for k = 1..cuts:
      - the target is `u = k/(cuts+1)`;
      - search the chain segment `[p_i, p_i+1]` containing u, continuing from the previous k;
      - snap tolerance `tol = (1/(cuts+1))/100 · max(1, |u|, |p|)`: within tol of p_i use v_i,
        else within tol of p_i+1 use v_i+1;
      - otherwise `SplitEdge(v_i, v_i+1, clamp((u-p_i)/(p_i+1-p_i), 0, 1))`, inserting the new
        vertex into the chain at i+1 with param u.

      All cut vertices of all chains are created **before** any face split.
   2. **Splits:** for k = 1..cuts, for each chain i = 1..n-1: in the face shared with the
      previous chain's k-th vertex (0x180cb40e0), `SplitFaceBetweenVertices(prev_k, cur_k)`
      (0x180c8d5d0). The new edge is appended to the edge output, and the k-th points form a
      new cross chain, which is output when it spans all chains.
4. New faces are reported through the edge/face outputs (0x18017d180, 0x180c8bcc0).

### 4.8 MergeVertices [D] (CMapMesh 0x1809b5d40)

- **Fewer than 2 vertices:** copies the input to the output and returns false.
- **Otherwise:** `MergeVerticesWithinDistance(verts, distance, 1, bAveragePositions?,
  &out)` 0x180cd26e0.
- The cluster rule is in §4.8a (read in hammer.dll).

### 4.8a MergeVerticesWithinDistance [D] (CPolygonMesh 0x180cd26e0)

`MergeVerticesWithinDistance(verts, dist, bConnect, bAverage, out)` runs inside op scope
"MergeVerticesWithinDistance". The callers are:
- the primitive weld 0x1808e0680: `(0.001, 0, 1)`;
- ThickenFaces: `(1e-6, 0, 1)`;
- CMapMesh::MergeVertices: `(dist, 1, avg)`;
- BakeSubdivisionForFaces and the bevel profile.

1. **Candidates.** V = the input vertices that resolve, in input order. If |V| < 2, return 0.
   The tolerance is `d² = dist²`. A negative dist means every vertex goes into one cluster
   seeded by V[0].
2. **Passes.** Up to **10** passes, each while |V| ≥ 2:
   1. **Cluster (greedy, seed-centred, not transitive).**
      1. `P` = the positions of V. Build a KD-tree (`CVertexKDTree::BuildMidpoint(P, n, 3)`).
         Set `cluster[i] = -1` for all i.
      2. For i = 0..n-1 with `cluster[i] < 0`, open a new cluster c seeded by V[i] and query
         the box `[P_i - dist, P_i + dist]` (`FindVertsInBox`).
      3. Sort the hits by address, which is their index in V (0x1806af6c0).
      4. In that order, each j with `|P_j - P_i|² <= d²` (inclusive) and `cluster[j] < 0`
         joins c. Members are compared with the **seed only**.
   2. **Merge.** For each cluster: `rep` = the seed, `sum = pos(seed)`, `count = 1`. Rounds
      repeat while a round both merged something and left a failure, at most |V| rounds. In
      each round, for every member m still pending, in member order:
      1. if bConnect and the two share a face (0x180cb5390), split that face between them
         first (0x180c8d5d0);
      2. `rep = CPolygonMesh::MergeVertices(rep, m, t = bAverage ? 0.5 : 1.0)` (§ topology
         table);
      3. on success: `sum += pos(m)` (read before the merge), `count++`, m is done; on failure
         m stays pending.
   3. **Average.** If bAverage, `pos(rep) = sum / count`.
   4. **Output and next pass.** out += every live rep. The result adds `count` for clusters
      with count > 1. The next pass's V is the members that never merged, in member order.
3. After the last pass, the leftover V is appended to out. Returns the total merged count.

**What survives [D]** (0x180cd2390 → 0x180cd1850):
- **Two vertices not joined by an edge** (the primitive case: each polygon has its own
  vertices):
  1. a **new** vertex is allocated (`AddVertex`, FIFO free list);
  2. both vertices' half-edges are re-pointed to it (0x180cd5e60 ×2) and the boundary loops
     are spliced;
  3. `RemoveVertex(a)`, then `RemoveVertex(b)` (swap-with-last; their handles go to the free
     list).

  The returned vertex is the new one, and it becomes `rep` for the next member. Vertex data
  goes to the new vertex blended at t: `a + t(b-a)`, by the stream lerp 0x180cccb60 [D for
  floats; the accumulator 0x180ccc540 is assumed to use it, I]. Integer streams take the
  nearer endpoint.
- **Same boundary loop through a third vertex:** a temporary triangle (AddFace of 3), then the
  edge collapse 0x180c9e440.
- **Joined by an edge:** collapse that edge (0x180c9f8d0, t).
- **Refusals:** sharing a face without bConnect, or not being on a boundary (no open half-edge),
  make the merge fail (return 0). The member then stays pending.

**Primitive consequence.** A block is welded 24 → 8 by 16 pairwise merges, in cluster order
(seeds in vertex dense order). Each merge allocates one vertex and frees two, so the final
vertex handles and dense order are those of the FIFO free list and swap-last removal (§2)
replayed over this sequence. A port that keeps those container rules reproduces the indices
exactly.

### 4.9 Ring and ribs selection [D]

- **SelectRings** (0x180919280) walks a copy of the selected edges. For each edge not yet in
  the visited set (+0x20), it calls `FindEdgeRing` 0x180cb3de0 and adds the ring with
  `SelectEdges(mode 2)`.
- **SelectRibs** (0x180919040):
  1. Group the edges per mesh into chains (0x180cb0d90).
  2. For each chain, get the ribs on both sides (0x180cb2950 → two lists).
  3. Add both with mode 2.

### Topology helpers used below [D]

All take the topology (polymesh+8), where the stores sit 8 lower: vertices dense +0x18 /
count +0x28 / table +0x30, half-edges +0x50 / +0x60 / +0x68, faces +0x88 / +0x98 / +0xa0.

| addr | name | does |
|---|---|---|
| 0x180cc27c0 | GetHalfEdgeVertex | record +0x00 (the head vertex) |
| 0x180cc70a0 | GetNextHalfEdgeAroundVertex | `next(twin(h))` |
| 0x180cbd520 | GetPreviousHalfEdge | walks `next` round the face until it returns to h |
| 0x180cba250 | FindHalfEdge(a→b) | the half-edge from vertex a whose head is b, else invalid |
| 0x1808b2130 | GetVerticesConnectedToVertex | from the vertex's outgoing half-edge h: push head(h), `h = next(twin(h))`, until back |
| 0x1802ca760 | GetAllElements | every live handle of a store **in dense order** (used on the vertex and face stores) |
| 0x180cbe4a0 | GetVerticesOfFaces | unique vertices, first occurrence in (face order, corner order from the face's first half-edge) |
| 0x180c91be0 / 0x180c92600 | AddVertices(n) / AddVertex | allocate from the vertex store (FIFO free list) |
| 0x180c92180 | AddEdge(&h0, &h1, …) | [D] allocates h0 then h1 from the half-edge store (0x180c8c7c0 ×2). Each is the other's twin, `next` points to the twin (an isolated edge) and the face is invalid. AddFace makes h0 point to v_{i+1} and h1 to v_i. Fails above 0x3fffff half-edges and logs "Failed to allocate mesh edges for mesh, maximum edge count %i has been reached." |
| 0x180c8e7b0 | AddFace(verts, n) | for i = 0..n-1: reuse FindHalfEdge(v_i→v_{i+1}) when it exists and is free, else AddEdge; then the face (0x180c8c470) and the links (0x180c95e60). Fails (returns 0) on a non-manifold request. CPolygonMesh::AddFace 0x180c8f8a0 wraps it in an op scope |
| 0x180c8ce60 | SplitFace(hA, hB) | hA and hB in the same face: new edge pair between their heads; one side keeps the face, the other gets a new face (0x180c91f90) and its half-edges are re-pointed (which side: [I]) |
| 0x180c91690 | SplitEdge(a, b, t, &v) | [D] `CHalfEdgeMesh::SplitEdge` 0x180c91080 inserts v. Vertex data: `InterpolateVertexData(v, a, b, t)` 0x180ccdf30 over the five vertex streams, each `d[a] + (d[b]-d[a])·t` (float streams 0x180cccb60; integer streams take the nearer end). Both corner pairs are interpolated with 0x180ccdcc0. Handle reuse and allocation order: §4.17 (h stays P→A, new n0 = A→Q, new n1 = Q→A, twin stays A→P) |
| 0x180cd7540 | RemoveFace(face, bFreeEdges) | [D] walks the face's half-edges (0x180cd7ce0 per half-edge, freeing edges left with no face when bFreeEdges), then frees the face (0x180cc0780) |
| 0x180cd2390 | CPolygonMesh::MergeVertices(a, b, t, &v) | op "MergeVertices". a–b joined by an edge: collapse it (0x180c9f8d0, t). Otherwise merge the two (0x180cd1850) with data blended at t |

### 4.10 BevelEdges [D driver, topology, shape curve; corner placement partial] (CPolygonMesh 0x180d0d7f0)

`BevelEdges(mesh, edges, n, mode, segments, width, shape, outA, outB, outFaces, outD, distStream)`
(args 4..12 from the disassembly at the three call sites):

| caller | mode | segments | width | shape | outputs |
|---|---|---|---|---|---|
| CMapMesh::BevelEdges 0x1809aa270 (Cmd_Bevel) | 2, or 0 when the global flag `*(0x1824d9668)+0x58` is set | its arg | its arg | its arg | outA = arg6, outFaces = arg7, outD → world-align texture init (0x1808ddfc0, align 1, flags 0xf) |
| CToolBevel::UpdateBevelParameters 0x1802d1690 | 2 | `max(1, 2*steps)` | params+0 | params+4 | outB → AssignSmoothingModeToEdges(outB, params+0xc ? 2 : 0); outFaces → tool+0x6ab0; outA+outB → tool+0x6ac8 |
| CHammerPolyMesh::ExtrudeEdges 0x1808ce0b0 | 0 | 1 | arg4 | 0 | outFaces = arg5 |

The tool's parameter block is `{float width, float shape, int steps, bool hardNormals}`; the
profile always gets an even number of segments from the tool. `distStream` is 0 (position) at
every call site.

**Phase 1 — UV capture.**
1. `verts = GetVerticesOfEdges(edges)`, `faces = GetFacesConnectedToVertices(verts)` (0x180cb8600).
2. Per face and per present texture channel (0, 1), the corner positions and UVs are fitted
   to a linear projection (0x180d22680 → 0x180d212e0) into a 0x50-byte record: U[ch] Vec4 at
   +0x10·ch, V[ch] Vec4 at +0x20+0x10·ch, a Vec2 at +0x40+8·ch (0x180d14390). 0x180d1bba0 then
   post-processes the records (not read).
3. Records go into a hash map face → record (insert 0x180d0abb0): open addressing, 0x68-byte
   buckets, hash = murmur3 fmix32 of the handle dword (`*0x85ebca6b`, `*0xc2b2ae35`), capacity
   from `8·faces/3`.

**Phase 2 — per half-edge data.** `H = [e0, twin(e0), e1, twin(e1), …]` in input order. For each
H[i]:
- `normal[i]` = its face normal (0x180ca2540), (0,0,1) when it has no face;
- `maxInset[i]` = 0x180d0d1c0(H[i], width, 0.99999976): the face polygon from H[i], the inward
  perpendicular `normalize(cross(edgeDir, faceNormal))` from the edge midpoint, a segment of
  length `width/0.99999976` clipped against the polygon (0x180d1eb60); returns
  `clippedLength · 0.99999976`, 0 for an open side.
- The selected-edge set is built by 0x180d1a330.

**Phase 3 — cut (topology) [D]** (loop body 0x180d0df40…0x180d0ecc0, walk label 0x180d0e5a0;
settled from the disassembly, the decompile loses the stack slots here). Half-edge record
fields used: +0x00 head vertex, +0x10 twin, +0x20 next, +0x30 face. `IVAD(a, b)` below is
InsertVertexAtDistance 0x180c91a20(a, b, width, distStream, 0.99999976): it measures
`d = |b-a|` in the stream, takes `t = d > 1e-6 ? min(width/d, 0.99999976) : 0.99999976` and
calls `SplitEdge(b, a, 1-t)`, so the new vertex sits `width` from a on edge a–b (with t ≥ 1 it
would return b unchanged, which the cap prevents).

Loop until H has no half-edge with a face:
1. `h` = the first half-edge of H, scanning from index 0, whose face is valid; none → Phase 4.
   The consumed list starts as `K = [h]`.
2. `p = prev(h)` (P→V0), `nx = next(h)` (V1→N); `V0 = head(p)`, `V1 = head(h)`,
   `P = head(twin(p))`, `N = head(nx)`.
3. `A = IVAD(V0, P)`, `B = IVAD(V1, N)`.
4. `SplitFace(FindHalfEdge(V1→B), p)`. This cuts the strip A-V0-V1-B off the face [D].
   - `IVAD(V0, P)` is `SplitEdge(P, V0, ·)`, which splits `FindHalfEdge(P→V0) = p`. By §4.17 p
     keeps its handle as P→A, so `head(p) = A`. The new A→V0 half-edge is in h's face, and the
     new V0→A is in the face across p.
   - Likewise, `IVAD(V1, N)` splits `twin(nx)` (N→V1). nx keeps its handle as B→N, and
     `FindHalfEdge(V1→B)` is the new half-edge in h's face, between h and nx.
   - So the cut runs between B and A inside h's face.
5. If p ∈ H: `A2 = IVAD(A, B)` (on the new cut, `width` from A), then
   `V0 = MergeVertices(V0, A, 0)` (A collapses onto V0 and keeps V0's data), then `A = A2`
   (0x180d0e356 / 0x180d0e38f).
6. If nx ∈ H: `B2 = IVAD(B, A)` (A as left by step 5), `V1 = MergeVertices(V1, B, 0)`, `B = B2`
   (0x180d0e444 / 0x180d0e47d).
7. Cut list `C = [A, B]`. Walk start `g = FindHalfEdge(B→V1)`, stop half-edge
   `S = FindHalfEdge(V0→A)`. Both lie in the faces next to h's face (across nx and across p).
8. The walk (`IntoV(g, x)` = FindHalfEdgeIntoVertexInFace 0x180cbd9a0: the half-edge of g's face
   whose head is x):

   ```
   outer: if g == S: goto close                       // 0x180d0e5a0
          v = head(g); arrivedSel = (g in H); g = next(g)
   inner: if g == S: goto tail                        // 0x180d0e6c0
          if g in H and (!arrivedSel or face(g) invalid): goto tail   // walk along g, no cut
          corner = (g in H)                           // i.e. arrivedSel and face valid
          n = IVAD(v, head(g))                        // on g, width from v
          if face(g) valid: SplitFace(FindHalfEdge(v→n), IntoV(g, C.last))
          if corner: m = IVAD(n, C.last); MergeVertices(v, n, 0); C.push(m); goto tail
          C.push(n); arrivedSel = false
          g = next(twin(g)); goto inner               // rotate round v (0x180cc70a0)
   tail:  if g != S: K.push(g)                        // 0x180d0ea8e
          goto outer
   close: if |C| > 2: SplitFace(S, IntoV(S, C.last))  // 0x180d0eae7
   ```

   **The only exit is `g == S`**, tested before `next(g)` in `outer` and on every half-edge of the
   rotation. There is no step limit and no other stop condition. Around each vertex the walk
   cuts every unselected edge leaving it, from the incoming side, until it meets a selected
   half-edge. It then walks along that half-edge to its far vertex and goes on there. So
   one outer iteration traces the whole outline of a connected group of bevelled edges, both
   sides included. For a single edge e it returns with `K = [e, twin(e)]`. A selected
   half-edge reached right after another selected one (`arrivedSel`) is a corner inside a
   face. It gets the same cut-then-merge treatment as steps 5–6. A selected half-edge without
   a face (open side) is walked along without a cut.
9. Every half-edge of K leaves H: find it in H, overwrite with the last entry, count − 1.
10. Strip list: for `j = 0 … |C|-1`, `FindHalfEdge(C[j] → C[(j-1) mod |C|])` is appended when
    it exists (the first pair is C[0]→C[last]). The list is reserved at 6n.

**Phase 4 — fix-up.**
1. Strip faces = 0x180d026b0(strip half-edges). Each gets 0x180d08140(face, 0), which resets
   the corners' subdivision byte.
2. 0x180d18f30(mesh, H, normal, maxInset, width) re-places the inset vertices (not read).
3. UVs: on the canonical edges (`min(h, twin)`), `while (0x180d1b040(...)) {}`, then
   0x180d1b720 writes every captured face's UVs from its fitted projection.

**Phase 5 — profile.**
- **mode 0** (extrude): outFaces = the faces of H (0x180d026b0). No profile is built.
- **mode ≠ 0:**
  1. 0x180d13b40(state, mesh, edges).
  2. Edge list: mode 2 keeps only input edges that have faces on **both** sides, so open edges
     get the cut but no profile; other modes keep every edge.
  3. 0x180d101b0(mesh, list, cutEdges, distStream, state, &rails, &rings), then the profile
     builder 0x180d14f00(mesh, rails, rings, segments, shape, distStream, &newFaces, outD):
     - returns at once if `segments ≤ 1` or there is no position stream;
     - an odd count is rounded up to even, and the centre ring is dissolved afterwards
       (0x180cd9570 on its vertices, then 0x180d134c0);
     - `half = (even-1)/2` rings are built from each side (0x180d13880 twice), 0x180d0c580
       applies `shape`, and 0x180d13160 finishes.
  4. The new faces are removed from the UV map (same hash), and 0x180d1b720 re-projects the
     remaining faces.

**Phase 6 — outputs.** 0x180d19820(mesh, newFaces, outB, outA) fills the two edge lists, and
outFaces receives newFaces.

Thresholds: inset fraction cap 0.99999976 (0x3f7ffffc), minimum edge length 1e-6, profile
segments even.

**Profile construction [D]** (inside BuildProfile 0x180d14f00):
1. **Patches.** Each cut strip and corner region becomes a 0xf8-byte patch record
   `{int kind @+0, face @+8, 4 corner half-edges @+0x18…, flat corner positions, round corner
   positions, per-channel UV corners}`. Kind 0 is a quad strip; kinds 1 and 2 are corner
   patches.
2. **Subdivision.** 0x180d13880 turns each patch into a 0x140-byte grid record:
   - kind 0 calls the same quad-slicer QuadSliceFaces uses, `0x180cd4830(face, corners,
     cutsU, cutsV, …)`, recording the new vertices (+0xf8), their (s, t) parameters (+0x130)
     and the faces;
   - kinds 1/2 use 0x180d0b930 (kind 2 passes 1).

   Strips get `(cutsU 0, cutsV half)`; corner patches get `(half, half)`, with
   `half = (evenSegments-1)/2`. The original edge stays as the middle ring, so a strip
   contributes `half+1` faces on each side. With the tool's `segments = 2·steps` that is
   **steps faces per side, 2·steps in total**. An odd request is rounded up and the middle ring
   is dissolved.
3. **Shape** (0x180d0c580(mesh, grids, shape)). For each grid vertex with parameters (s, t):
   - `L` = the bilinear point of the 4 flat corners (record+0x58/+0x64/+0x70/+0x7c):
     `a = c0 + (c1-c0)s`, `b = c3 + (c2-c3)s`, `L = a + (b-a)t`;
   - `R` = the same bilinear form over the 4 round corners (+0x88/+0x94/+0xa0/+0xac);
   - the result by shape:
     - `shape > 0.99` → `R`;
     - `shape < 0.01` → `L`;
     - otherwise `r = kind == 2 ? sqrt(s²+t²) / (min(s,t)·0.41421354 + 1) : t`, clamped to
       [0,1]; `k = min(2·shape, 1)`; `w = 1 - pow((k/6 + 1/3)·r, 6·shape³)`;
       `pos = L + (R-L)·w`.
   - The UV of every corner of that vertex whose face is in the patch's face set (+0xf8 hash)
     is set to the same bilinear form over the patch's per-channel UV corners
     (record+0xb8 + 0x10·i + 8·ch). This does not depend on the shape.
4. 0x180d13160 then finishes the grid records, and the face lists become newFaces.

**Inset placement [D]** (0x180d18f30 → 0x180d18280; fallback 0x180d17b90, used only when the
first returns false, i.e. there is no position stream):
1. **Partner.** For each H[i] whose face is a quad after the cut, partner j is the index in H
   of `next(twin(next(h_i)))`: the selected half-edge continuing round the corner in the
   neighbouring strip.
2. For each i with a partner:
   - `w_i = min(width, maxInset[i])` and `d_i = normalize(cross(a1-a0, normal_i))`. Offset
     segment i is the edge moved by `d_i·w_i`; the same for j.
   - If `dot(normal_i, normal_j) >= cos(1°)` (0.99985), the corner vertex `head(next(h_i))` is
     placed:
     - at the offset endpoint when the two offset directions are within 5° of parallel
       (`|dot| >= cos 5°` = 0.99619), or when the closest-point solve (0x180bf67f0) fails;
     - otherwise at the **midpoint of the closest points of the two offset lines**: the miter.
   - Otherwise the vertex keeps the InsertVertexAtDistance position.

   Both thresholds are function statics, `V_cosf(1°)` and `V_cosf(5°)`.

**UV keep [D].**
- The fitted per-face projections from Phase 1 are written back at once by 0x180d1bba0, and
  again at the end through 0x180d1b720. 0x180d1b720 flattens the hash map in bucket order and
  calls 0x180d1bba0. Per face in the map, per channel, every corner gets
  `u = dot(p, U.xyz)/scale.x + U.w`, `v = dot(p, V.xyz)/scale.y + V.w`
  (the record's U/V/scale, fitted with scale (1,1)). This is the face texture formula without
  the texture-size division, i.e. in UV space.
- 0x180d1b040 runs in a loop until it returns false. It inserts faces that are not yet in the
  map (0x180d0abb0) with the record of a neighbour across the given edges, so the new strip
  faces inherit the projection of the face they were cut from.

**Corner patches at multi-edge vertices [D-partial]** (0x180d101b0). Per vertex of the input
edges, a ring of 0xb0-byte sector records is built (0x180d19c60 per side of each edge,
GetFacesConnectedToEdge). Between consecutive ring sectors i and i+1 the patch corners are the
**midpoints** of the two sectors' points and UVs (all the `·0.5` averages). Then
0x180d1b3d0(prev, cur, next sector, …) emits the corner patch.

- **Sector record [D]** (0x180d19c60, for strip faces only; face valence must be 4). Four
  corner entries at +0x00 / +0x2c / +0x58 / +0x84, each `{Vec3 position, Vec2 uv[2]}`:
  - the two vertices of the strip's selected-edge side and the two cut vertices, found with
    GetEdgeVerticesOnFaceSide on the edge and on the opposite edge of the quad (0x180cbc9f0);
  - each corner's per-channel UV comes from its face-vertex corner (0x180cb5b90).

  The entry at +100 takes the value stored in the edge-pair hash (param+0x18, key = the
  murmur3 mix of both handles).
- **Joining strips at the corner [D]** (0x180d1b3d0 → 0x180d14d20):
  1. For the ring neighbour whose quad holds the shared half-edge, take its end segment A–B
     (sector +0x58 → +0x84).
  2. Project the two midpoints M1, M2 onto that segment (closest point on segment,
     0x180bf5ef0), getting t1, t2.
  3. Keep the projection whose t is nearer **0.5** (ties go to M2).
  4. Its position, with UVs `A.uv + (B.uv - A.uv)·t`, overwrites that sector's end corner:
     +0x84 if the shared half-edge is the quad's first, +0x58 if it is the second.
  5. This is done only when the neighbour's patch kind is 4.

  The patch corners at a vertex where several bevelled edges meet are therefore the
  segment-projected midpoints of adjacent strips.

**Phase 3 walk [D]:** the exact walk after the first corner, including its stop condition
(`g == S` only), is step 8 of Phase 3 above. It replaces the earlier outline, whose "stops at
a half-edge that is not selected and has no partner" was wrong.

### 4.11 ExtrudeEdges [D] (CHammerPolyMesh 0x1808ce0b0)

`ExtrudeEdges(edges, dist, width, outFaces)` inside op "ExtrudeEdges":
1. `BevelEdges(edges, mode 0, segments 1, width, shape 0, …, outFaces)`. Each edge gets a
   two-sided cut strip, and the edge stays in the middle. If the bevel fails, the result is
   false.
2. Only if `dist ≠ 0`, for each vertex v of GetVerticesOfEdges(edges):
   1. `nrm = Σ` over the half-edges round v (0x180323770) that are **in the input list**, of
      both adjacent face normals (0x180cc2c30), the missing side skipped;
   2. normalize it (zero when degenerate);
   3. move `pos(v) += dist · nrm`.
3. The position stream is marked dirty (0x180333b40).

The middle edge is pulled out of the surface, leaving a ridge with sides `width` wide. The
edge tool's drag extrude (SetupForExtrude) calls it with dist 0 and moves the vertices
afterwards.

### 4.12 CHalfEdgeMesh::BevelFaces topology order [D] (0x180c96ed0)

`BevelFaces(faces, n, bSides, outCaps, outSides, outSideCaps, outNeighbourHE)`. It is the
topology half of ExtrudeFaces/Thicken (§4.1).
1. **Validate.** Any invalid face → return false; nothing changes.
2. **Shared vertices.** `U = GetVerticesOfFaces(faces)`, then `N = AddVertices(|U|)`: one new
   vertex per unique vertex, **allocated first**, in U order.
3. **Caps, in input order.** For face k, walk its half-edges from the first one. Each corner
   is `v = head(h)`:
   - if v is used by fewer than 2 selected faces, or the face across h or across next(h) is
     selected, the corner uses `N[index of v in U]`;
   - otherwise (selected faces touch only at v) it gets a **fresh** `AddVertex`.

   `cap[k] = AddFace(corners)`.
4. **Remove originals.** For each k with a valid cap, in input order: save the original's
   vertex list (0x1800bf5a0), then `RemoveFace(face k)` (0x180cd7540; swap-with-last in the
   dense face array).
5. **Sides (if bSides),** for each k in input order, `c = GetFaceVertices(cap[k])`,
   `o = saved list`. For i = 0..n-1 with j = i-1 (cyclic, so the first pair is (n-1, 0)):
   - `side = AddFace([o[j], o[i], c[i], c[j]])`. Between two selected faces this fails,
     because the cap already owns that half-edge, so internal edges get no sides;
   - on success: outSides += side, outSideCaps += cap[k],
     outNeighbourHE += FindHalfEdge(o[i]→o[j]) (the outside neighbour's half-edge).
6. **Clean up.** Remove vertices left with no edges (0x180ca3740 == 0, RemoveVertex
   0x180cd8f50): first those in U (in U order), then the unused ones in N.
7. Returns `capsCreated == n`.

Element order, for a port: new vertices (N, then the fresh corner vertices as met), then cap
faces in input order with their half-edges per AddFace, then removal of the originals, then side
quads per cap in corner order starting at the (n-1, 0) pair.

### 4.13 ConnectEdges [D] (CMapMesh 0x1809acba0 → CPolygonMesh 0x180ca4380)

1. **Filter (op scope "ConnectEdges").** Keep edge i only if some other selected edge j shares
   a face with it (0x180cb40e0). Kept edges stay in input order.
2. **Midpoints.** For each kept edge, `(v0, v1) = GetEdgeVertices` (0x180ccb7e0) and
   `m = SplitEdge(v0, v1, 0.5)`. The new vertices are collected in that order.
3. **Connect.** `ConnectVertices(m[], outEdges)` 0x180ca4870 (op "ConnectVertices") takes
   pairs i < j in lexicographic order. For each pair:
   1. faces shared by m_i and m_j (0x180cb8610);
   2. the first face for which 0x180cce8c0 allows a cut is split with 0x180c8d5d0(face, m_i,
      m_j) → the new edge is appended.

   Later pairs see the faces already split.
4. **ConnectSmooth** (bool arg): `CMapMesh::SmoothEdges(newEdges)` 0x1809b8d40 on the
   result.

### 4.14 CutEdgeByPlane and the clipper [D]

**CutEdgeByPlane** (CHammerPolyMesh 0x1808cb920). The plane is `{n.xyz, d}` with `dot(p,n) = d`.
CMapMesh::CutEdgeByPlane 0x1809af4b0 transforms the world plane into mesh space first. For each
edge in order:
1. `(v0, v1) = GetEdgeVertices`, `o = pos(v0)`, `dir = pos(v1) - pos(v0)`;
2. `t = IntersectRayPlane(o, dir, plane)` 0x180c38c90: `dot(dir,n) == 0 → 0`, else
   `(d - dot(o,n)) / dot(dir,n)`;
3. if `0.001 < t < 0.999`: `SplitEdge(v0, v1, t)` and the new vertex is appended to the output.

Its only caller is the clipper's mode 2.

**Clipper preview** 0x1802e16b0 (toolclipper.cpp). Per selected object, by tool+0x17c:
- **mode 0**, 0x1802e10e0 → CMapMesh::SplitByPlane 0x1809b9e50:
  1. The plane goes into mesh space.
  2. 0x1808e81f0 → 0x180ce0b50 counts the vertices on each side, eps 0.001. With one side
     empty, the whole mesh is copied to that side.
  3. **Front:** clone the mesh, then `ClipByPlane(plane, eps 0.001, keepCaps)` 0x1808bece0 →
     0x180c9d520 → ClipFacesByPlane 0x180c9db10 over every face in dense order.
  4. If faces remain: 0x1809b5fb0, the cap faces get the material arg
     (AssignMaterialToFaces), and world-align texture init (flags 0xe).
  5. **Back:** the same with the plane negated, `(-n, -d)`.
- **mode 1**: 0x1802e1350 (not read).
- **mode 2**: 0x1802e1540 → CutEdgeByPlane on a new mesh.

**ClipFacesByPlane** (op "ClipFacesByPlane"):
1. Per face in order, a polygon clipper object is set up (0x180d6fad0(face, plane, eps,
   &cutEdges)) and run (0x180d703d0(…, 1)).
2. If caps are wanted, then per cut edge in collected order (scope "CreateFaceInEdgeLoop"):
   take its open half and `CreateFaceInEdgeLoop` 0x180ca7c00 fills that boundary loop. Edges
   already closed by an earlier cap have no open side and are skipped.
3. Caps → outCaps.

**Per-face clipper [D]** (setup 0x180d6fad0, run 0x180d703d0):
1. **Classify.** Take the face normal `fn` and the corner vertices from the face's first
   half-edge (0x1800bf5a0) with their positions. For each corner,
   `d_i = dot(p_i, n) - planeD` and the class is
   `d > eps → 0 (kept side)`, `d < -eps → 1`, otherwise `2 (on the plane)`.
2. **Decide:**
   - **no class-0 corner:** remove the face (RemoveFace(face, 1)), except that a face entirely
     on the plane is removed only if `dot(fn, n) > 0`;
   - **class 0 and class 1 both present:** split (below), returns 2;
   - **otherwise:** keep the face unchanged.
3. **Crossings** (0x180d70710), for corner i = 0..n-1 with j = i+1 (cyclic):
   - an on-plane corner is a crossing itself;
   - if `class_i ≠ class_j` and neither is on the plane, `SplitEdge(v_i, v_j, d_i/(d_i-d_j))`.
     If the edge was already split by the neighbouring face, the existing crossing is reused
     (0x180cb0440).

   Each crossing gets a key along `L = normalize(cross(planeN, faceN))` (0x18009f970):
   `key = dot(p, L) - dot(p_first, L)`. They are sorted **ascending** by key (V_qsort,
   comparator 0x180d703a0).
4. **Split** (0x180d6fc20), for consecutive crossings (k, k+1):
   1. find the face of the working list containing both (0x180cb4b80);
   2. if 0x180cce8c0 allows, `SplitFaceBetweenVertices` (0x180c8d5d0) cuts it. The other face
      of the new edge (GetFacesConnectedToEdge) is appended to the list. The face that was split
      is flagged keep and the appended face remove (which half is "new" follows SplitFace's
      orientation along L, [I]);
   3. if the split is refused, the existing edge between them is used.

   Cut edges are recorded with a "new" flag. Faces flagged remove are deleted
   (RemoveFace(face, 1)) when the run's bRemove is set.

**Clipper mode 1** (0x1802e1350 → CMapMesh 0x1809af5e0 → CHammerPolyMesh 0x1808bed40):
1. Clone the object, then `ClipFacesByPlane(selectedFaces, plane in mesh space, eps,
   bRemove, keepCaps, …)` on the clone.
2. The tool's side setting picks the plane: 0 = as is, 1 = negated, 2 = no removal (cut
   only, bRemove = 0).

### 4.15 Edge and face loops [D] (CHammerPolyMesh::FindEdgeLoops 0x1808cfe20)

**Loop step** `GetNextEdgeInLoop(h, maxValence)` 0x180cbb130:
1. `v = head(h)`, `k = edgeCount(v)` (0x180ca3740). Requires `k ≥ 2`, k **even**, and
   (`maxValence ≤ 0` or `k ≤ maxValence`).
2. `g = next(h)`, then `g = next(twin(g))` repeated `k/2 - 1` times. This is the edge straight
   across the vertex.
3. g must have a face, its twin must have a face, and g ≠ h. Otherwise the loop ends there.

**FindEdgeLoop(e, -1)** 0x180cb1580 → 0x180cb0da0: walks forward from e (0x180cb15a0 with that
step). If the step from the last edge returns to the first, the loop is closed. Otherwise it also
walks from twin(e). The result is the backward walk reversed (without e), then the forward walk,
each half-edge stored as its canonical half `min(h, twin)`.

**FindEdgeLoops(selected, out)**:
1. Group the selection into chains (0x180cb0d90). A chain that 0x180c9c820 classifies as 3 is
   taken whole.

   **Chain classifier [D]** 0x180c9c820 → 0x180c9b440(edges, n, &ordered). Starting from each
   edge in turn, it walks successors inside the set (0x180caefe0) until it returns to the
   start, counting steps, and outputs the edges in walk order. Codes:

   | code | condition |
   |---|---|
   | 0 | empty |
   | 2 | n < 2; or the first start's walk took 2n steps (both sides: an open chain) |
   | 3 | the walk took n steps, never through the start edge's twin: a closed loop |
   | 4 | as 2, but a successor's twin check (bVar3) failed during the walk (a branch, [I]) |
   | 1 | anything else |

   When a walk is ≤ 2 steps long, the next start is tried.
2. Every other selected edge e gets
   - FindEdgeLoop(e) if e is not open,
   - otherwise the open-boundary walk 0x180cbc240.

   A result with > 1 edges that 0x1808d2010 does not reject is appended.
3. Leftover chains fall back to a face boundary: for a 1-edge chain, the smaller of its two
   faces (face valence 0x180ca3ae0); for longer chains, the face shared by the chain's edges
   (0x180cb40a0). That face's half-edges (0x1800bf220) form the loop.
4. Edge "SelectLoop" (set vf42 0x1809194a0) selects the result with the requested mode. Vertex
   SelectLoop 0x1809114c0 turns selected vertex pairs into their connecting edges (0x180cb0440),
   runs FindEdgeLoops, and selects the loops' vertices.
5. **Face SelectLoop** 0x180921f20, per mesh [D outline]:
   1. For each selected face, its half-edges (0x1800bf220) are tested against the faces across
      them (GetFacesConnectedToEdge). Pairs of adjacent selected faces seed a strip direction.
   2. **Ring walk [D]** 0x18091de70(mesh, faceA, edge, out), from faceA across `edge`:
      1. take the face on the other side (GetFacesConnectedToEdge);
      2. step to the edge **opposite** the entry edge in that face (0x180cbc9f0 →
         0x180cbd040(h, -1), the face counterpart of the loop step);
      3. repeat, in both directions from the start, until an open edge or the start face
         comes back.
   3. **Trim to the selection [D]** (0x1808d2b50(mesh, ring, selected, out)). It is skipped
      when the selected faces form one island (FindFaceIslands == 1) or fewer than 2 are
      selected; the whole ring is then returned.
      - **Open ring** (the first and last faces do not share an edge, 0x180cb0400): the output
        is ring[first selected … last selected].
      - **Closed ring,** unless the global flag `*(0x1824ccbf0)+0x58` is set:
        1. walk the ring summing the distances between consecutive face centres (0x1808c1bd0);
        2. find the **longest run between two consecutive selected faces**, wrap-around
           included;
        3. return the ring with that run removed, i.e. the shorter way round that covers every
           selected face.
   4. **Opposite edge [D]** (0x180cbd040(h, max)): the face valence k must be **even and > 2**
      (and ≤ max when max > 0). The result is h advanced by `next` k/2 times. Odd-sided faces
      and triangles return invalid, so the ring stops at them.
   5. The results are selected with the requested mode (0x180922b60 twice).

### 4.16 Fast-texture edge peel [D] (ComputeEdgePeelTextureCoordinates 0x1808c0910)

`(mesh, edges, channel, outFaces, su, sv, offU, offV, bFit, swap, texSize{w,h})`, inside op
"ComputeEdgePeelTextureCoordinates", caller CMapMesh 0x1809ac020:
1. 0x180cb1750(edges) builds the face strip along the edge path: two rail edge lists and the
   faces (rail walk below).
2. **Lengths [D].** `L = Σ |pos(v1) - pos(v0)|` over the input edges. There are `2m` ribs for
   an m-edge path, two per path edge (rib r sits at the tail of P[r/2] for even r, at its head
   for odd r). Each rib has two rails, A_r (one side) and B_r (the other side).
   - `rib_r = len(A_r) + len(B_r)`, where len is the polyline length (0x1808c7b30). It is only
     `len(A_r)` when both are non-empty and A's first corner half-edge equals B's last (the
     two rails are one closed chain).
   - `W = max_r rib_r`.
3. **Scales [D].** With `swap = 0` the path runs along U; with `swap = 1` it runs along V.
   - `swap = 0`: `along = L`, `across = W`, `offAlong = offU/tex.w`, `offAcross = offV/tex.h`.
   - `swap = 1`: `along = W`, `across = L`, `offAlong = offV/tex.h`, `offAcross = offU/tex.w`.
   - `!bFit`: `su /= along`, `sv /= across`.
   - `bFit`: `su = 1/(GetDefaultTextureScale()·tex.w·su)`,
     `sv = 1/(GetDefaultTextureScale()·tex.h·sv)`.

   The path scale is then `sAlong = swap ? su : sv` and the rib scale `sAcross` the other one.
4. **Per channel and rib r [D].**
   - `s_r` = the cumulative path length at the rib's vertex. It is computed from the path
     output entries `r>>1` and `(r>>1)+1`, and |P[r>>1]| is added only for odd r. So an even r
     gets the length up to tail(P[r/2]), an odd r up to head(P[r>>1]).
   - `c = s_r·sAlong + offAlong`;
   - `ribScale = sAcross·W / rib_r`, so every rib is stretched to the same UV width.
   - The rail writer 0x1808e8210 sets, for each half-edge corner on A_r, the UV
     `(c, ρ·ribScale + offAcross)` (components swapped when `swap`), where ρ is the cumulative
     rail length from the path vertex. B_r uses `-ribScale`.

   **Strip builder and rail walk [D]** (BuildEdgePeelStrip 0x180cb1750 → BuildEdgePeelRails
   0x180cb1c50; half-edge record +0x10 twin, +0x20 next, +0x30 face):
   1. Path: ClassifyEdgeChain 0x180c9b440 (§4.15) orders the edges as half-edges P[0..m-1].
      Only codes 2 (open) and 3 (closed) go on; any other code builds nothing (0 ribs).
   2. For each P[j], walk side A from `h = P[j]` and side B from `h = twin(P[j])`, starting
      with `start = h`:

      ```
      loop: f = face(h)
            if f invalid, or valence(f) is odd or < 3 (0x1808c66f0): stop
            o = valence(f) == 4 ? next(next(h)) : invalid   // valence >= 6: 0x1800c4f60 = invalid handle
            if o invalid: stop
            side A: A[2j] += prev(h);  A[2j+1] += next(h)
            side B: B[2j] += next(h);  B[2j+1] += prev(h)
            h = twin(o)
            if h == start: stop                            // closed ring
      ```

      So the walk crosses **quads only**, straight through to the opposite edge. It stops at
      the first non-quad, at an open side, or back at the start. It does not stop at other
      selected edges or where the other side's walk is. On a closed ring both sides go all
      the way round, which is the "one chain" case of step 2 above. `A[2j]`/`B[2j]` are the
      rails at tail(P[j]), `A[2j+1]`/`B[2j+1]` those at head(P[j]).
   3. Output (0x180cb1750). Every rail half-edge e becomes the corner pair `(e, prev(e))`
      (their heads are e's two ends). The pair is taken in that order when
      `(side + r) & 1 == 0` and reversed otherwise, so each pair is (inner corner, outer
      corner) and the list runs outwards from the path. The path output is
      `[twin(P[0]), P[0], P[1], …]`: m+1 half-edges whose heads are the path vertices in
      order. The return value is 2m.
5. **Remaining faces.** A BFS over the remaining faces (bit queue 0x1800f6840/0x1800f7410,
   neighbour UV propagation 0x180cc28f0) fills them.
6. Touched faces are marked with flag 0x10 and returned.

**Fast Texture apply [D outline]** (0x180331d00, op "FastTextureTool"):
1. The UVs are computed by 0x1803315d0.
2. They are written to the face-vertex UV stream of the channel(s) from settings (3 = all
   present).
3. The faces are flagged 0x10.

**Commands [D].** `Cmd_MappingUnwrapSquare_etc` 0x1803300c0 takes the command's bound
argument and stores it as the mode at tool+0x174:

| command | mode |
|---|---|
| MappingUnwrapSquare | 0 |
| MappingUnwrapConforming | 1 |
| MappingUnwrapQuads | 2 |
| MappingPlanar | 3 |
| MappingUseExisting | 4 |

It acts when the mode changes, or always for Planar:
1. undo "Change Mapping";
2. leaving mode 4 resets the offset and scale (+0x158 = 0, +0x160 = (1,1)); entering mode 4
   sets +0x178 = 0;
3. compute (0x180331190) and apply (0x180331d00).

**Compute (0x180331190) [D].** For modes ≠ 4, 0x180330350 first derives the two pin vertices
and the align axis `(+0x178 != 0) + 1`.

| mode | call |
|---|---|
| Square | 0x180d2a580(faces, **1**, axis, pins, out corners +0x1a8, out uvs +0x1c0) |
| Conforming | 0x180d2a580(…, **0**, …) |
| Quads | 0x180d2b0b0(faces, corners, uvs): the quad grid layout below |
| Planar | 0x180330a00: projection on the active view's axes (U = −view right, V = −view up from 0x1814223c0 / 0x1814223f0) |
| UseExisting | 0x180330c50 reads the current UVs; 0x180331090 takes their bounds into offset/scale |

**Square / Conforming solver [D]** (0x180d2a580 → UnwrapChart_Solve 0x180d36de0). All
arithmetic is float32 (SSE, no FMA). The order of operations below is the compiled one, so a
port that keeps it reproduces the UVs to float rounding.

*Chart input (0x180d2a580).*
- The faces are triangulated (0x180cc46e0). Each triangle carries the 16-byte record of its
  source face, and `triFace[t]` is that record's first dword (the face handle).
- Chart vertices are numbered through a hash map (0x180d26c40 / 0x180d29980), giving `pos[n]`
  and the triangle list `tri[3t..3t+2]`. The tool pins become `pinA` and `pinB`: their map
  index, or −1.
- Output: the map's buckets in bucket order, a corner record and a uv each.

*Driver 0x180d36de0(n, pos, nTri, tri, triFace, mode, axis, pinA, pinB, out).*
1. **Initial projection** (0x180d369f0). Take the bbox extents ex, ey, ez of pos and drop the
   smallest axis:
   - ey ≤ ex: (x, z) if ey < ez, else (x, y);
   - ey > ex: (y, z) if ex < ez, else (x, y).

   Then `uv[v] = (pos[v].a, pos[v].b)`.
2. **Base pins** (0x180d36420). `flags[iMin] = flags[iMax] = 3`; bit 1 means U fixed, bit 2
   means V fixed.
   - iMin = the first index of the smallest uv.x (strict <).
   - iMax: start at candidate n−1 and scan 0..n−1, replacing on strict >. That is the first
     maximum, unless vertex n−1 is itself a maximum.
3. `SolveBase(square = 0, flags, triFlags = none, uv)`, then `Align(uv, pinA, pinB, axis)`.
4. Mode 1 (Square) runs `SquareRefine` into `out2`, then `Align(out2)` again. Mode 0 (Conforming)
   returns uv. Mode 2 compares both (0x180d32190, the 0.95 test 0x180d30900); no tool mode
   reaches it, and it was not read.

   The tool pins only drive Align. The solve is pinned by the base pins or by the boundary
   (below).

*SolveBase 0x180d304b0(square, nTri, tri, n, pos, flags, triFlags, uv).*
1. **Unknown numbering.** Each vertex gets `{fixU, fixV, idxU, idxV}`. Pass 1 over the
   vertices assigns idxU: the next fixed index if `flags & 1`, else the next free index.
   Pass 2 assigns idxV the same way with `flags & 2`, and both counters carry on. So the free
   unknowns are `[free U in vertex order, free V in vertex order]`, and the fixed ones are
   ordered the same way. nFixed is the count.
2. Build the system (0x180d38350, below) into `M, rhs, x0`.
3. `CG(M, rhs, x0, tol = 1e-8, maxIter = max(5n, 200))` (0x180d2e5b0).
4. Write back (0x180d3a220): every free component takes `x[idx]`; fixed components keep
   their input value.

*System 0x180d38350 (the energy).*
- **Storage.** A is sparse, 2·nTri × (2n−4). The width assumes exactly 4 fixed DOFs; with more,
  the trailing columns stay empty and their x entries never move. B is dense,
  2·nTri × nFixed, zero-filled.
- **Triangle order.** Triangles are taken in order, with corners `(i0,i1,i2) = tri[3t..]`. In
  the square solve, `r = PickRightAngleCorner(p, triFlags[3t..3t+2])` (0x180d35100):
  - r < 0: no rotation, and the conformal frame;
  - r ≥ 0: corners `(tri[3t+r], tri[3t+(r+1)%3], tri[3t+(r+2)%3])` and the square frame.
- **Local frame** (0x180d31c60) of `p0, p1, p2`:
  - `e1 = p1−p0`, `e2 = p2−p0`, `X = normalize(e1)`, `N = cross(X, e2)`,
    `Y = normalize(cross(N, X))`, `q0 = (0, 0)`;
  - conformal: `q1 = (dot(e1,X), 0)`, `q2 = (dot(e2,X), dot(e2,Y))`;
  - square: `L = (|e2| + |e1|)/2`, `q1 = (L, 0)`, `q2 = (0, L)` (a right isosceles target,
    right angle at corner 0);
  - normalize multiplies by `1/len` for 1e-17 ≤ len ≤ 1e17, gives 0 for len = 0, and uses
    the double-precision normalize 0x180bfcde0 otherwise.
- **Rows** (0x180d2fe00):
  - `d = (q1.x·q2.y − q2.x·q1.y) + (q0.x·q1.y − q0.y·q1.x) + (q0.y·q2.x − q0.x·q2.y)`. Only if
    d > 0 and `s = sqrt(d) ≥ 1.1920929e-7` does the triangle contribute; otherwise its two
    rows stay empty.
  - `(a0,b0) = (q2−q1)/s`, `(a1,b1) = (q0−q2)/s`, `(a2,b2) = (q1−q0)/s`.
  - The entries, by corner j:

    ```
    row t        : +b_j at column U(i_j),  −a_j at column V(i_j)
    row t + nTri : +a_j at column U(i_j),  +b_j at column V(i_j)
    ```

  - Each entry goes to A (free component, the set 0x180c0a6f0: kept sorted by column, an
    exact 0 not stored) or to B at its fixed index.
  - Energy: `E = Σ_t (Σ_j b_j u_j − a_j v_j)² + (Σ_j a_j u_j + b_j v_j)²`. This is LSCM
    (least-squares conformal maps), with the 1/(2·area) weight folded into s. Its value is
    `‖A x + B x_f‖²`.
- **Right-hand side.**
  - `x_f[idx]` = the uv of the fixed components.
  - `b = B·x_f`, dense: per row, `acc += B[r][c]·x_f[c]` over c ascending.
  - `b = −b` (ScaleMatrix with −1.0).
- **Normal matrix.**
  - Aᵀ comes from 0x180c0a290: each row's entries in ascending original-row order.
  - dense(A) comes from 0x180d2efd0.
  - `M = AᵀA` (0x180d2fa20): for each row i and every column j of 0..2n−5,
    `acc = 0; for (k, a) in Aᵀ row i: acc = dense(A)[k][j]·a + acc`. Non-zero results are
    appended in (i, j) order (0x180c0a4c0).
  - `rhs = Aᵀ·b`: sparse times dense, each row summed sequentially over its stored entries.
- **Start.** `x0[idx]` = the current uv of the free components.

*CG 0x180d2e5b0 [D]:*

```
r = (−(M·x)) + rhs                    // MatrixMultiply, ScaleMatrix(−1), AddMatrixToMatrix
p = r;  rr = dot(r, r)
if (rr > tol)
  for it = 0 .. maxIter−1:
    Ap = M·p
    alpha = rr / dot(Ap, p)
    x = p·alpha + x;  r = Ap·(−alpha) + r      // SAXPY2 0x180c09f00
    rrNew = dot(r, r)
    if (rrNew < tol) break                       // tol is on the squared residual
    p = p·(rrNew/rr);  p = r + p                 // ScaleMatrix, AddMatrixToMatrix
    rr = rrNew
```

- The sparse matvec sums each row sequentially over its stored entries.
- `dot` (0x180c09b60):
  - with `q = ⌊n/4⌋`, the first 4q elements are cut into chunks of ≤ 0x8000 groups of four;
  - in each chunk, four lane sums (lane l = Σ_g a[4g+l]·b[4g+l], in g order) combine as
    `(l2+l3) + (l0+l1)` (haddps);
  - the chunk sums are added in order starting from 0;
  - then the ≤ 3 tail elements are added one by one.

*PickRightAngleCorner 0x180d35100(p[3], f[3]).*
- `f[e]` belongs to edge (corner e → corner e+1) and comes from TriEdgeFlags 0x180d32550. It
  is 0 when that undirected edge is used by exactly two triangles, both from the same source
  face, i.e. a triangulation diagonal. Otherwise it is 1.
- The test angle is `c45 = V_cosf(π/4)` (a function static), and
  `|cos|(c) = |dot(normalize(p[c+1]−p[c]), normalize(p[c+2]−p[c]))|`.
- Two or more zero flags → −1.
- Exactly one zero, at e → `c = (e+2) % 3`, the corner opposite the diagonal. Return c if
  `|cos|(c) < c45`, else −1.
- No zero → over c = 0..2, the corner with the smallest `|cos|` below c45 (replaced only on
  strictly smaller, so ties keep the earlier); −1 if none.

*SquareRefine 0x180d37230(n, pos, nTri, tri, triFace, axis, pinA, pinB, base, baseFlags, out).*
`base` is the aligned base solution.
1. `out = base`.
2. **Outer boundary** (0x180d34c20).
   - Loops (0x180d33e80): an undirected edge used by one triangle only is a boundary edge.
     For its directed copy a→b in that triangle, `next[a] = b` and `tag[a] = triFace[t]`.
   - For s = 0..maxIndex with next[s] set, walk s, next[s], … and clear as it goes. Each loop
     starts at its smallest vertex index and follows the triangle winding; entries are
     `{vertex, tag}`.
   - Per loop, the Newell normal of `(uv[v_i] − uv[v_0], 0)` (0x180bfb310):
     `z = Σ (x_i − x_{i+1})(y_i + y_{i+1})`, divided by `|N| + 1.1920929e-7`.
   - The loop with z < 0 (clockwise in UV) is chosen. A second such loop gives no loop.
3. **Rectangle pins** (0x180d37680), into `flags2` (zeroed):
   - Sides (0x180d39e10): the loop needs ≥ 4 entries. The corners are
     FindBoundaryCorners(mode 1), or, if that fails, FindBoundaryCorners(mode 0); exactly 4
     are required. Side s runs over the loop entries from corner s to corner s+1, both
     included, wrapping.
   - FindBoundaryCorners 0x180d33b40. The score of loop index i is 0x180d316c0, with
     `q = uv[prev]`, `p = uv[i]`, `a = uv[next]`:
     - 0 in mode 1 if `tag[i] ≠ tag[prev]` (the two boundary edges come from different
       faces);
     - 0 if `cross(a,p) + cross(p,q) + cross(q,a) < 0` (a reflex turn for the clockwise loop);
     - otherwise `acos(clamp(dot(normalize(p−q), normalize(a−p)), 0, 1)) · 57.29578`, the
       turning angle in degrees (a zero-length vector normalizes to 0).

     Candidates are scores > 0:
     - fewer than 4: fail;
     - exactly 4: taken in loop order;
     - more than 4: sorted by score descending (V_qsort), fail if `s[3] − s[4] < 10°`, keep
       the top 4 and re-sort them by loop index.
   - Fail if any triangle has all three vertices on one side (one bit per side, AND of the
     three).
   - Take the bbox of all n uvs. k is the side whose first vertex is nearest (strict <) to
     (minU, minV). PlaceSideOnSegment (0x180d39870) then places the sides:
     - side k: (minU,minV) → (minU,maxV), flag 1;
     - side k+1: (minU,maxV) → (maxU,maxV), flag 2;
     - side k+2: (maxU,maxV) → (maxU,minV), flag 1;
     - side k+3: (maxU,minV) → (minU,minV), flag 2.
   - PlaceSideOnSegment. `t_0 = 0`, `t_i = t_{i−1} + |uv[s_i] − uv[s_{i−1}]|` on the current
     uv. Then `t_i /= t_total` for i ≥ 1 (a division) and `t_last = 1`. Each component gets
     `(end − start)·t_i + start`, and `flags2[s_i] |= flag`.
4. Success → `SolveBase(0, flags2, out)`. This is a conformal solve with the boundary sliding
   along the rectangle: U pinned on the vertical sides, V on the horizontal ones, both at the
   corners.
5. Failure → `triFlags = TriEdgeFlags(nTri, tri, triFace)`, then
   `SolveBase(1, baseFlags, triFlags, out)`. Each triangle of a quad targets a right-isosceles
   half square. Then, only if axis ≠ 0:
   1. `Align(out)`;
   2. SnapBoundaryToBounds (0x180d391a0, below) into flags2;
   3. if that returns true, `SolveBase(0, flags2, out)`.
   - SnapBoundaryToBounds. Take the bbox of all n uv and
     `eps = 0.25·sqrt(min |uv[l_i] − uv[l_{i+1}]|²)` over the loop edges (wrapping). For each
     loop vertex:
     - u < minU+eps → u = minU, bit 1; else u > maxU−eps → u = maxU, bit 1;
     - v likewise, with bit 2;
     - `flags2[v] = bits` (assigned, not OR'd).
   - The snapped values stay in `out` even when it returns false.
   - It returns `cU > 3 && cV > 3 && cBoth > 1 && cBoth ≠ n`.

So "Square" means: map the chart's outer boundary onto its bounding rectangle when it has
four clear corners. Otherwise solve for half-square triangles, snap the boundary to the
bounds, and re-solve conformally when enough of it snapped.

**Quads layout [D]** (UnwrapFacesQuads 0x180d2b0b0(mesh, faces, outCorners, outUVs)).
1. **Records** (0xa0 bytes):
   - +0x00 face;
   - edges in slots 0..3 at +0x10 / +0x20 / +0x30 / +0x40;
   - corner vertices at +0x50 / +0x60 / +0x70 / +0x80;
   - cell `(int i, int j)` at +0x90 / +0x94;
   - width +0x98 and height +0x9c.
2. **Seed.** In input order, faces of valence 4 (0x180ca3ae0) go into a face → record map.
   - The first becomes record 0 at cell (0,0). Its edges come from 0x1800bf220: the face's
     edges in half-edge order from its first half-edge, each as the canonical half
     `min(h, twin)`.
   - Every other quad is entered as −1 (unplaced). Non-quads are not entered and get no UVs.
3. **Breadth-first walk** in record order, with records appended while it runs. For record r
   and slot k = 0..3:
   - F' = the face across edge k (0x180cc7700). Only an F' mapped to −1 is taken.
   - j = the index of that edge in F''s edge list.
   - The new record has face F', `cell = cell(r) + d[k]`, and slot `(k+2+m) & 3 =
     F'.edge[(j+m) & 3]` for m = 0..3 (the shared edge lands in the opposite slot).
     `map[F']` = its index.
   - `d` (0x181819238) = `(0,+1), (−1,0), (0,−1), (+1,0)`.
   - Nothing checks for two quads landing in the same cell; such quads overlap.
4. **Measure** (0x180d2cec0). The corners are the vertex shared by two edges (0x180cbdc30):
   c0 = slots 3 and 0, c1 = slots 0 and 1, c2 = slots 1 and 2, c3 = slots 2 and 3. With their
   positions P0..P3:
   - `width = (|P0−P1| + |P2−P3|)/2` (slots 0 and 2);
   - `height = (|P0−P3| + |P1−P2|)/2` (slots 3 and 1).
5. **Grid.**
   - Cells are shifted so the minimum i and j are 0, giving ni × nj.
   - `colW[i]` = the sum of widths in column i divided by the (int → float) count;
     `rowH[j]` likewise with heights.
   - `W = Σ colW` and `H = Σ rowH`, summed sequentially.
   - `colPos[0] = 0`, `colPos[i+1] = colPos[i] + colW[i]` (`colPos[ni] = W`); rowPos the same.
6. **Output**, in record order, 4 corners each. The corner handle is 0x180cb5b90(vertex,
   face):

   | corner | uv |
   |---|---|
   | c0 | (colPos[i+1], W − rowPos[j+1]) |
   | c1 | (colPos[i], W − rowPos[j+1]) |
   | c2 | (colPos[i], W − rowPos[j]) |
   | c3 | (colPos[i+1], W − rowPos[j]) |

   The V flip subtracts from **W**, the column total, not H. That is how it is compiled (the
   same in disassembly). A port must keep W. The constant should cancel in Finish's remap of
   the UV bounds [I]; the remap itself was not re-read here.

**Align [D]** (0x180d30200(n, uvs, pinA, pinB, axis); only when axis ≠ 0 and both pins are
valid). With `d = uv[B] - uv[A]`, `L = |d|`, `c = d.x/L`, `s = d.y/L`, and A moved to the
origin:
- axis 1: `uv' = (x·c + y·s, y·c − x·s)`, putting A→B along +U;
- axis 2: `uv' = (x·s − y·c, x·c + y·s)`, putting A→B along +V.

**Finish (0x1803315d0).**
- With pins valid, align by axis.
- In UseExisting with +0x178 = 1, rotate 90° with 0x180d3a160: `(u,v) → (−v, u)`.
- Then remap the UV bounds to offset +0x158/+0x15c and size +0x184, using the material's
  texture size (0x1809eaf20 / 0x1809eadf0), or keep 1:1 in UseExisting.

### 4.17 SplitEdge: handle reuse and allocation order [D] (CHalfEdgeMesh 0x180c91080, CPolygonMesh 0x180c91690)

Settled from the decompile and the disassembly of both functions; the decompile of
0x180c91690 mislabels two stack slots, the disassembly does not.

In this section `t` is the twin and `u` the split parameter (the `t` of `SplitEdge(a, b, t)`
elsewhere in this file).

**Wrapper `CPolygonMesh::SplitEdge(a, b, u, &v)`** (0x180c91690, op scope "AddVertexToEdge"):
1. `h = FindHalfEdge(a→b)`; invalid → return false. So **P = a, Q = b**.
2. Before the split: `ph = prev(h)` (into P, h's face f), `t = twin(h)`, `pt = prev(t)` (into Q,
   t's face g). It also calls 0x1800c50a0(h) into a slot that is overwritten unused.
3. `CHalfEdgeMesh::SplitEdge(h, &A)`.
4. `InterpolateVertexData(A, a, b, u)` (0x180ccdf30): `A = a + (b−a)·u` on every vertex stream.
5. Corners, by `InterpolateFaceVertexData(dst, s0, s1, u)` 0x180ccdcc0 (`dst = s0 + (s1−s0)·u`
   on every corner stream, row = record+0x44), with the half-edges re-found by FindHalfEdge:
   - `FindHalfEdge(a→A)` (= h) ← lerp(`ph`, `FindHalfEdge(A→b)` (= n0), u);
   - `FindHalfEdge(b→A)` (= n1) ← lerp(`FindHalfEdge(A→a)` (= t), `pt`, u).
6. `v = A`.

A half-edge's corner is the corner at its **head** vertex [I]. That is the only reading under
which these lerps are P-to-Q interpolations.

**Core `CHalfEdgeMesh::SplitEdge(h, &A)`** (0x180c91080), with h = P→Q and t = twin(h) = Q→P:
1. `(P, Q) = GetEdgeVertices(h)` (0x180ccb7e0: `head(twin(h))`, `head(h)`).
2. `t = twin(h)`; `pt = GetPreviousHalfEdge(t)`.
3. If the listener (topology+0xc0, which is the CPolygonMesh itself, set by its constructor)
   exists: listener vf 0x30 (0x180ce2260) on `face(h)`, then on `face(t)`. This is a pre-change
   hook. When an operation is recording (polymesh+0x3478), it enters the face into the
   operation's change map with flags 6 (0x180cae770). If the face's first corner has a non-zero
   subdivision byte (polymesh+0x1b38 via 0x180d03b50), it also snapshots the face into the
   operation's side store (op+200, created on demand, 0x9a0 bytes; 0x180d08720). It allocates
   nothing in this mesh.
4. `AddEdge(&n0, &n1, src0 = h, src1 = t)` (0x180c92180): half-edge **n0, then n1**, from the
   half-edge store, twins of each other. Then the listener's vf 0x10, OnEdgeAdded (0x180ce1330),
   runs in this order:
   1. a corner row for n0, then one for n1 (0x180c90c70: appended at the end of the
      face-vertex store, with subdivision byte 0);
   2. one **edge-data row**, appended at the end of the edge store (+0x1fb8, count +0x2598). It
      stores the canonical half `min(n0, n1)` by index;
   3. `n0+0x40 = {edgeRow, corner0}`, `n1+0x40 = {edgeRow, corner1}`;
   4. corner0 ← copy of h's corner (0x180ca6580), edgeRow ← copy of h's edge row (5 streams);
   5. corner1 ← copy of t's corner, edgeRow ← copy of t's edge row. This is the same row as
      h's, so the copy is repeated with the same data.

   So **the new edge inherits the old edge's attributes**, smoothing and flags included.
5. `AddVertex(&A, src = invalid)` (0x180c92600): one vertex from the vertex store. The
   listener's vf 0x00, OnVertexAdded (0x180ce2aa0), appends a vertex-data row and stores the row
   in A+0x10. With an invalid source it copies nothing; the wrapper's step 4 fills the row.
6. Rewire (record fields +0x00 head, +0x10 twin, +0x20 next, +0x30 face):

   ```
   head(h)  = A                                   // h:  P→A  (keeps its handle)
   head(n0) = Q; next(n0) = old next(h); face(n0) = face(h)     // n0: A→Q (new)
   outgoing(A) = n0
   head(n1) = A; next(n1) = t;           face(n1) = face(t)     // n1: Q→A (new)
   outgoing(Q) = n1
   next(h)  = n0
   next(pt) = n1                                  // t:  A→P  (keeps handle, head P unchanged)
   ```

   The twins stay h↔t and n0↔n1. P's outgoing half-edge is not touched; **Q's is moved to n1**.
   This matters for vertex-ring walks that start from the outgoing half-edge
   (GetVerticesConnectedToVertex, GetNextHalfEdgeAroundVertex).
7. Out `A`; return true. It fails, with nothing allocated, only when h is invalid or AddEdge
   fails (above 0x3fffff half-edges). If AddVertex then fails, the edge pair is left allocated.

**Result for an edge P→Q split at A:**

| half-edge | handle | face | corner data |
|---|---|---|---|
| P→A | **h** (old) | f | lerp(P_f, Q_f, u) |
| A→Q | **n0** (new, first allocated) | f | Q_f (copied from h) |
| Q→A | **n1** (new, second allocated) | g | lerp(P_g, Q_g, u) |
| A→P | **t** (old) | g | P_g (unchanged) |

- Edge data: {h, t} keep their row; {n0, n1} get a new row that copies it.
- Allocation order: half-edge n0, half-edge n1, corner row n0, corner row n1, edge row, then
  vertex A and its vertex-data row. Handles come from the stores' FIFO free lists; data rows
  are appended to the dense ends.

## 5. Primitive creation (block tool) [D]

`CToolBlock` (toolblock.cpp) drags a box and calls `GenerateGeometry_Create` 0x18011c6c0
(also used by `Cmd_CreateBoundingMesh`).

**Type table** `g_GeometryTypes` 0x18227afa0, five rows of 0x18 bytes
`{const char* name, int defaultSides, int minSides, int maxSides, bool clamp}`:

| id | name | default | min | max | clamp |
|---|---|---|---|---|---|
| 0 | quad | 0 | 6 | 6 | no |
| 1 | block | 0 | 6 | 6 | no |
| 2 | cylinder | 8 | 3 | 512 | yes |
| 3 | spike | 4 | 3 | 64 | yes |
| 4 | sphere | 8 | 3 | 64 | yes |

- **Clamping:** with clamp set, an out-of-range count is clamped and reported: "The face
  count for a %s must be in the range of %d to %d."
- **No other primitives in this build.** The UI ("Geometry Type:", "Number of sides:",
  "Orient to the 2D view plane direction") offers only these five. There are no stairs, arch
  or torus generators.
- **Flow** (0x18011c430):
  1. Construct `StockX`.
  2. `StockSolid::SetFromBox(box)` 0x1809edc90 stores:
     - centre +0x08;
     - +0x18 = dx;
     - **+0x1c = dz**;
     - **+0x20 = dy**.
     - Sides count at +0x24.
  3. `CreatePolygons(polyGroupList)`.
  4. One group gives one mesh (`GenerateGeometry_CreateMeshFromPolygons` 0x18011c1f0 →
     CMapMesh_Create → `CMapMesh::InitializeFromPolygonGroup`). Several groups give a group
     node (0x1809ec5e0) with one mesh each.
  5. An overlay material takes the overlay path (0x180902090, then scale 16 via ApplyTransform).

**Helpers [D]:**

```
PolygonList_AddPolygon(list, pts, n)   // 0x180ba91b0: n>0 copy in order, n<0 copy |n| points reversed
polyMake(x1,y1,x2,y2,n,startDeg,out)   // 0x180939dc0
  rx=(x2-x1)/2, ry=(y2-y1)/2; a=startDeg
  for i<n: if a>360: a-=360; out[i].x = sin(a*0.017453292)*rx + rx + x1
                             out[i].y = cos(a*0.017453292)*ry + ry + y1;  a += 360/(float)n
  out[n].xy = out[0].xy                // z is left for the caller
```

Let `x0=cx-hx, x1=cx+hx, y0=cy-hy, y1=cy+hy, z0=cz-hz, z1=cz+hz` (h = half extents).

**Block** (0x1809ed140), six quads in this order. The sign is the count passed to AddPolygon;
a negative count means the points are reversed.

1. `-4 [(x0,y1,z1),(x1,y1,z1),(x1,y0,z1),(x0,y0,z1)]`: top
2. `+4` the same points at z0: bottom
3. `-4 [(x0,y1,z1),(x0,y0,z1),(x0,y0,z0),(x0,y1,z0)]`: -x
4. `+4` the same with x1: +x
5. `-4 [(x1,y1,z1),(x0,y1,z1),(x0,y1,z0),(x1,y1,z0)]`: +y
6. `+4` the same with y0: -y

**Cylinder** (0x1809ed3a0), with `n = min(sides, 512)` and `ring = polyMake(x0,y0,x1,y1,n,0)`:
1. Bottom: ring at z0, `+n`.
2. Top: ring at z1, `-n`.
3. For i < n: `-4 [(r_i,z0),(r_{i+1},z0),(r_{i+1},z1),(r_i,z1)]`.

**Spike** (0x1809edb20), with `n = min(sides, 64)`:
1. Base: ring at z0, `+n`.
2. For i < n: `-3 [apex, r_i, r_{i+1}]` with `apex = (cx, cy, z1)`.

**Sphere** (0x1809ed730), with `n = min(sides, 64)` and step = 180/n degrees:
1. For band j < n: a0 = j·step, a1 = a0 + step.
   - Ring A = `polyMake(cx - sin(a0)hx, cy - sin(a0)hy, cx + sin(a0)hx, cy + sin(a0)hy, n, 0)` at
     `zA = cos(a0)·hz + cz`.
   - Ring B is the same with a1, at zB.
2. Band 0: `-3 [(A_i,zA),(B_i,zB),(B_{i+1},zB)]`.
3. Other bands: `[(A_{i+1},zA),(A_i,zA),(B_i,zB),(B_{i+1},zB)]` with count `-4`. The last band
   (j = n-1) uses count `-3`, which drops the 4th (pole) point.

Note that n is both the ring count and the band count. Sides = 8 gives 8 bands of 22.5°.

**Quad** (0x1809ed5a0): one quad in the box's z-centre plane. The winding is picked from the
signs of the x and y extents.

The texture scale, alignment and material are applied by `InitializeFromPolygonGroup` and
the face texture initialisation (§6).

**InitializeFromPolygonGroup [D]** (CMapMesh 0x1809b4bc0, op "InitializeFromPolygonGroup";
args `(polys, material, alignMode, outFaces)`):
1. **Reset the mesh.** 0x1808b5ea0 on the polymesh (also the first step of ConstructFromDmeMesh).
2. **One face per polygon.** For each polygon entry (0x18 bytes: `{int count, …, Vec3* pts}`) in
   list order: `CHammerPolyMesh::CreateFace(pts, uvs = null, count)` 0x1808cb1e0 (op
   "CreateFace"). It does nothing for count < 3. Otherwise it calls `AddVertices(count)`
   (0x180c91f10), so **every polygon gets its own vertices**, then
   `CPolygonMesh::AddFace(newVerts, count)` (0x180c8f8a0), and writes `pos[newVerts[i]] = pts[i]`
   in point order.
3. `faces = GetAllElements(face store)`, in dense order, then
   `AssignMaterialToFaces(faces, material)`.
4. **Weld** (0x1808e0680):
   `MergeVerticesWithinDistance(GetAllElements(vertex store), 0.001, 0, 1, null)`. The candidate
   order is the vertex dense order, which is the creation order (polygon by polygon, point by
   point). Arguments: bConnect 0, bAverage 1. Every cluster is merged pairwise into a **fresh
   vertex** and its position set to the cluster average (§4.8a).
5. `SetSmoothingAngle(mesh, CMapMesh+0x3bb0, 1)` (0x180cdc9b0).
6. **Texture init.** 0x1808ddfc0(faces, channel 3, node bounds, identity, alignMode, flags 0xf):
   the CInitializeUsingComputeTextureAxes generator (§6).
7. **Pivot.** `vf 0x88(identity)`, then the face bounds (0x1808bfb00). Their centre becomes the
   pivot (`vf 0x460`), followed by 0x1808670c0. outFaces receives the face list.

For a block, 24 vertices are created (6 quads × 4, in the §5 face and point order) and welded
to 8. No input vertex survives: every corner ends as a vertex allocated by the last merge of
its cluster. Clusters are seeded in dense order, and members join in dense order. The final
indices follow from replaying that sequence on the FIFO / swap-last containers (§4.8a).

## 6. Texture mapping

**Face parameters [D].**
- Per face and channel: `textureAxisU = (u.xyz, uOffset)`, `textureAxisV = (v.xyz, vOffset)`,
  `textureScale = (su, sv)`.
- The UV of a corner at world position p:

```
u = (dot(p, U.xyz) / su + U.w) / texWidth
v = (dot(p, V.xyz) / sv + V.w) / texHeight
```

- **Sources.** The formula and the default scale 0.125 are stated in the VRF/s&box
  PolygonMesh port, which matches the stored fields above. Hammer's own UV writer was not
  decompiled; candidates are InitializeTextureUVs 0x1808de750 and ComputeUVsForFacesFromNeighbors.
- **Zero scale:** a scale of 0 is replaced by `GetDefaultTextureScale()` 0x18097c310 (an
  option; "DefaultTextureScale" lives beside it).
- **Default scale, settled:** `GetDefaultTextureScale` returns gameinfo `Hammer/DefaultTextureScale`
  (loader default 0.25); CS2's gameinfo sets 0.125. The stored corner UVs of the installed template
  map follow the formula above with world positions (docs/re/BUILD_RENDER.md §3.4).
- **World/face alignment** is generated through a callback object. InitializeFaceTextureParameters
  0x1808de030:
  1. transforms U/V into the mesh frame (0x180bf8890, 0x180bfa9a0 with the node matrix);
  2. calls `generator->vf0(mesh, face, frame, channel, &U, &V, &offsets, &scale)`;
  3. transforms the result back.
- **Generators [D]** (RTTI: the `IPolyMeshTextureAlgorithmAxes` / `…UV` interfaces, one slot
  each):
  - CInitializeUsingComputeTextureAxes (vtable 0x18176a148, vf0 0x1808c8560);
  - CShiftTexturesByWorldDistanceAlgorithm (0x1817b3130);
  - CTextureProjectOpPlane (0x1817b3100) and CTextureProjectOpCylinder (0x1817b3110);
  - CRemapCylinderAroundZ (0x1817b3120).
- **Default init wrapper** 0x1808ddfc0(mesh, faces, channel, bounds, matrix, alignMode, flags)
  builds the generator `{vtbl, int alignMode @+8, int flags @+0xc, matrix @+0x10}` on the stack.
  Callers:
  - InitializeFromPolygonGroup: its alignMode, flags 0xf;
  - BevelEdges and SplitByPlane caps: align 1, flags 0xf / 0xe.
- **CInitializeUsingComputeTextureAxes::vf0 [D]**:
  1. `n` = the face normal in the frame (0x180cc2c30), `axis = GetTextureAxisIndex(n)`;
  2. `ComputeTextureAxes(&U, &V, &scale, n, alignMode, axis, flags)`;
  3. if `flags & 2`: offsets from the frame translation (+0x1c, +0x2c) and the material's
     texture size (0x1809eaf20 width, 0x1809eadf0 height):
     `U.w = (tx - trunc(tx/w)·w) / su`, `V.w = -(ty - trunc(ty/h)·h) / sv`.
- **GetTextureAxisIndex(n)** 0x180ae41b0: zero normal → 6. Otherwise, over the table at
  0x1821e18c0 (`0:+z 1:-z 2:-y 3:+y 4:-x 5:+x`):
  1. `best = max(0, dot(n̂, T0))`, index 0 (6 if dot0 < 0);
  2. for i = 1..5, `if (best <= dot(n̂, Ti))` take i, so **ties go to the later entry**.
- **ComputeTextureAxes** 0x180ae3bf0 acts only when `flags & 1` or U and V are both zero:

  | flag | effect |
  |---|---|
  | `& 4` | `U.w = V.w = 0` |
  | `& 8` | `scale = (GetDefaultTextureScale(), GetDefaultTextureScale())` |
  | `& 2` | recompute the axes (below); axis 6 leaves them zero |

  `alignMode` 1 (world) and 2 (face) take V from the table at 0x1821e1960 first:
  - **alignMode 1 (world):** `U = TU[axis]`, `V = TV[axis]`;
  - **alignMode 2 (face):** `V = TV[axis]`, `U = normalize(cross(n, V))`,
    `V = normalize(cross(U, n))`;
  - **otherwise (0):** a second dominant-axis pick over the `{normal, U, V}` rows at 0x1821e17e0
    (stride 0x24). It starts at `best = max(0, dot0)`, uses **strict >**, so ties go to the
    earlier row, and returns that row's U, V.

| axis (normal) | TU 0x1821e1910 | TV 0x1821e1960 | mode-0 row (normal → U, V) |
|---|---|---|---|
| 0 (+z) | (1,0,0) | (0,-1,0) | +z → (1,0,0), (0,-1,0) |
| 1 (-z) | (1,0,0) | (0,-1,0) | -z → (1,0,0), (0,-1,0) |
| 2 (-y) | (1,0,0) | (0,0,-1) | +x → (0,1,0), (0,0,-1) |
| 3 (+y) | (1,0,0) | (0,0,-1) | -x → (0,1,0), (0,0,-1) |
| 4 (-x) | (0,1,0) | (0,0,-1) | +y → (1,0,0), (0,0,-1) |
| 5 (+x) | (0,1,0) | (0,0,-1) | -y → (1,0,0), (0,0,-1) |

  Both tables give U = x and V = -y on z faces, U = y and V = -z on x faces, U = x and V = -z on
  y faces. The two differ only in tie-breaking and in which index order the normals are tried.
- **InitializeFaceTextureParameters** 0x1808de030, per channel (3 = every present channel) and
  per face in list order:
  1. U, V go into the frame (0x180bfcf90 with the matrix);
  2. the generator runs;
  3. the result comes back through the inverse;
  4. `U`, `V` (Vec4) and `scale` (Vec2) are written to face attrs 15+ch / 17+ch / 19+ch.

  The faces are then marked dirty with the channel's flag (0x180cc7eb0).

**Justify [D]** (`JustifyTextureParameters` 0x180ae4890, called per face by
JustifyFaceTextureParmeters 0x1808dfeb0):
- **Inputs:** `bounds` is the min/max of `(dot(p,U)/su, dot(p,V)/sv)`-like texel
  coordinates from 0x180ae4450. The faces' own bounds come from 0x1808e9fe0, or shared
  selection bounds for "justify to selection". `tex` is the texture size from the material.
- **Before:** each zero scale component becomes the default scale.

```
mode 0 (none)  : U.w = 0, V.w = 0
mode 1 (top)   : V.w = -min.v
mode 2 (bottom): V.w = tex.h - max.v
mode 3 (left)  : U.w = -min.u
mode 4 (center): U.w = tex.w/2 - (min.u+max.u)/2 ; V.w = tex.h/2 - (min.v+max.v)/2
mode 5 (right) : U.w = tex.w - max.u
mode 6 (fit)   : su = 1, sv = 1; bounds; sv = (max.v-min.v)/tex.h * sv; su = (max.u-min.u)/tex.w * su;
                 then mode 1, then mode 3
mode 7         : as 6 but only su (sv untouched)
mode 8         : as 6 but only sv
```

**Command mapping [D]** (bound args, bindings.json): JustifyTop=1, JustifyBottom=2, JustifyLeft=3, JustifyCenter=4,
JustifyRight=5, JustifyFit=6. Modes 7 and 8 are fit-U and fit-V.

**Face tool texture widget [D].** The Tool Properties Texture State / Modify Texture controls edit these
parameters through per-face functors (scale set/multiply, shift set / add `value/scale`, rotate U and V about
normalize(V × U) via RotateTextureParameters 0x180ae4ad0) and SetFaceTextureParameters 0x1808e6c50, which
writes face attrs 15/17/19 + channel and no UV. Full table: UI.md "CQTextureParametersWidget".

**Other parameter ops [S].** All are CHammerPolyMesh ops, with channel 0/1/3:
- RotateFaceTextureParmeters 0x1808e58d0 (RotateTexture90CW/CCW);
- ScaleFaceTextureParmeters 0x1808e5cb0;
- FlipFaceTextureParmeters 0x1808d6010 (FlipTextureHorizontal/Vertical);
- FlipFaceUVs 0x1808d6420 (FlipUVsHorizontal/Vertical);
- WrapFaceTextureParameters 0x1808ebe00;
- SetFaceTextureParameters 0x1808e6c50;
- ComputeEdgePeelTextureCoordinates 0x1808c0910 (fast texture unwrap);
- AverageEdgeUVs / AverageVertexUVs (WeldUVs).

**Texture lock [S].**
- Session commands: ToggleTextureLock, ToggleTextureLockScale and ToggleTextureLockComponent,
  registered at 0x180121598.
- Status messages: "Scale texture locking on/off" (0x180123f70).
- Events: EventTextureLockChange_t, EventTextureLockScaleChange_t and EventTextureLockComponentChange_t.
- Options: "Locking Textures", "Scale Locking Textures" and "Component Locking Textures"
  (0x180848e20).
- **Settings [D].** In `g_HammerSettings` 0x1824c9470: +0x35 lock (getter 0x180848040, toggled by
  ToggleTextureLock 0x180123f10), +0x34 scale lock (0x180848070), +0x36 component lock
  (0x180848010). A byte at +0xdf0 (0x180848030) gates the mask.
- **The mask [D]** is built the same way at every site:

  ```
  mask = lock | (scaleLock ? 2 : 0) | (componentLock ? 4 : 0)    // only if settings+0xdf0
  ```

  Sites: CMapMesh vf17 0x1809a23c0 (SetOrigin), vf18 0x1809a2510, CMapMesh::AssignMaterialToFaces
  0x1809a8550 and the tool-side transforms 0x18011c9d4, 0x1801417e2, 0x1801c4ea0, 0x18033dbdc,
  0x18085d173, 0x18088ad20, 0x180938cb6.
- **Where the mask goes [D].** It is passed to the node's transform-scope interface (CMapMesh
  sub-object +0xe0, vtable 0x18176f208):
  - slot 0 `BeginScope(mode, mask)` 0x1809a1600 stores the mask at CMapMesh+0x3ba8, clears
    polymesh+0x3510 (0x1808cbcd0), and forwards to CMapNode::vf0 0x180850ae0. That stores the
    mode at node+0x3c8 and forwards (mode, mask) to the child nodes;
  - slot 1 `EndScope` 0x1809a1650: when the mode is 2 or `mask & 0x30`, it calls 0x1809b8c70
    (the post-change refresh). When 0x1808ccfc0 rebuilds the polymesh's cached structure, it
    calls vf 0x758.

  A byte-pattern scan of every `[reg+0x3ba8]` / `[reg+0x3ac8]` access finds no other reader:
  only the `& 0x30` test and two stores (0x1808ff624, 0x1809a1615).
- **ApplyTransformToFaces / ApplyTransformToVertices [D] do not apply texture lock.**
  - Both call only `CHammerPolyMesh::TransformPositions` 0x1808e97f0.
  - The faces variant first takes GetVerticesOfFaces (0x180cbef80).
  - The CMapMesh wrappers 0x1809a83d0 / 0x1809a8430 first convert the world matrix to mesh space
    (0x1808f3a30).
  - TransformPositions writes positions only and marks the vertices dirty (0x180ccf9d0 flag 4).
    No texture axis or UV is touched.
- **TransformPositions' 4th argument is a vertex-slide constraint map, not a lock flag [D].**
  It is the per-mesh record from 0x1808dc3c0, looked up by the selection sets' transforms
  0x18090d330 / 0x18091c2a8. Per vertex, keyed by murmur3 fmix32 of the handle, the record holds
  `{origin, n targets}`:
  1. `p' = M·p`;
  2. pick the target whose direction from origin has the largest `dot` with
     `normalize(p' - origin)`, starting at -2;
  3. if that dot > 0: project `p' - origin` onto that direction, clamped at the target point;
  4. otherwise the position is left unchanged.

  With no map (null), every vertex gets `p' = M·p`. With a map, a vertex that has no record is
  **not written**: the lookup falls through without a store.
- **Object transforms, following the mask [D].**
  1. CObjectSelectionSet vf64 0x180938c70 builds the mask and calls its own vf 0x1d0
     (`Transform(M, mask, 0)`).
  2. vf58 0x1809336c0 calls 0x1809eb7f0 per node, which is `node->vf25(M, mask)` then `vf 0x80(3)`.
  3. For a mesh, vf25 is CMapMesh::DoTransform 0x1809a2700. It tests only the bits 8, 0x10,
     0x40 and 0x50:
     - with none of them (the mask is 1 | 2 | 4), it calls `CMapNode::Transform(M, mask | 0x100)`
       0x180856ba0;
     - that runs CMapPoint::vf25 0x1809eb370, which **only moves the origin** (`origin = M·origin`),
       then the listeners (vf 0x58/0x60/0x68 with the flags).
  4. The bake branch (`flags & 0x10` → ApplyTransform) is not taken for a mask.
  5. Neither CMapNode::Transform nor CMapPoint::vf25 tests bits 1/2/4, and the scan above finds
     no reader of the stored copy.
- **Result for this build [D].** The texture-lock bits change nothing in mesh data: no texture
  axis, offset, scale or UV is written on any of these paths. Face texture axes live in mesh
  space (§6 InitializeFaceTextureParameters goes through the node frame), so a mesh object's
  textures **always move with the object**. A component move (TransformPositions) leaves every
  corner UV unchanged.
  - The only mask-dependent mesh behaviour is the EndScope refresh condition (`mode == 2 ||
    mask & 0x30`, §6 above), and 0x30 is never set by the lock builders.
- **End-of-operation consumers [D].** No UV re-projection happens at the end of an operation.
  - Flag 4 (and 0x10 "new", 8 "smoothing", 1/2) are **per-operation change flags**. They are
    recorded in the current operation's face hash (0x180ccfa70 writes into mesh+0x3478, keyed
    by murmur3 of the face handle; 0x180ccf9d0 marks the faces of a vertex list).
  - **CPolygonMesh::EndOperation** 0x180caa250: if the operation carries displacement data
    (op+200), the faces flagged `& 3` are re-adapted (0x180d07140, then AdaptFacesToDisplacement
    0x180cf4470). Then the virtual hook vf10 runs.
  - **CHammerPolyMesh::vf10** 0x1808e2c20:
    1. faces flagged `& 0xd` get their corner normals recomputed (0x1808c8e10 → 0x1808c8be0 →
       0x180ca27e0);
    2. with subdivision present (0x180d04a20), faces flagged `& 5` go to 0x1808d5800 and the
       cached bounds are reset;
    3. stream bookkeeping (0x1808eaab0);
    4. the attached listener (+0x3538) gets vf1(op).
  - Corner UVs are written only by explicit ops: InitializeTextureUVs 0x1808de750 (callers:
    the hotspot/texture tools 0x180a6a950 / 0x180a6acc1 through 0x1809b4ee0), BevelEdges'
    projection keep, edge peel, Fast Texture and Justify/Wrap.
  - So a moved vertex keeps its UVs and the texture stretches with the geometry.

**Lightmap and material [S].**
- SetLightmapScaleBias 0x1808e77f0 writes face attr 22.
- SetFaceMaterialIndex 0x1808e6240 and AssignMaterialToFaces 0x1808bb590 write face attr 6.
  Material strings are the mesh's `materials` list.
- SetWholeMeshOverrideMaterial 0x1808e7db0 and BakeWholeMeshOverrideMaterial 0x1808bd390
  apply an entity's auto material.

**Fast texture tool.**
- CToolFastTexture: commands MappingUnwrapSquare, MappingUnwrapConforming, MappingUnwrapQuads,
  MappingPlanar and MappingUseExisting, plus a UV widget (CQUVWidget, context
  ToolFastTexture_UVWidget).
- Its op scope is "FastTextureTool" (0x180331d00).
- Edge peel (ComputeEdgePeelTextureCoordinates), the square and conforming unwrap (an LSCM
  solve with a boundary-to-rectangle refinement) and the quads grid layout are all in §4.16
  [D].

## 7. Selection model

- **Component sets.** Each component kind has its own set:

| set | vtable | element type |
|---|---|---|
| `CPolyVertexSelectionSet` | 0x181774c50 | `CMeshVertex` |
| `CPolyEdgeSelectionSet` | 0x1817750d8 | `CMeshEdge` |
| `CPolyFaceSelectionSet` | 0x181775568 | `CMeshFace` |

  All three derive from `CSelectionSet<T> : ISelectionSet, ITransformable` (97 slots).
- **Component identity [D].** An element is 0x18 bytes: `{CMapMesh* mesh, 16-byte handle}`
  (SelectRings copies three qwords per element). Handles carry serials, so a stale component
  fails to resolve after topology changes.
- **Per-mesh grouping [D].** `GetSelected{Vertices,Edges,Faces}ByMesh` returns parallel
  vectors: per mesh, a CUtlVector of handles (0x18-byte vector headers) and a vector of
  `CMapMesh*`. Ops run once per mesh.
- **Where the tools hold the set:** the edge tool at +0x4b0 (`param_1[0x96]`), the face tool
  at +0x4e0 (`param_1[0x9c]`).
- **Undoable state [I]:** `CVertexSelectionData`, `CEdgeSelectionData` and `CFaceSelectionData`
  (ISelectionState, 0x181774f78 / 0x1817753e8 / 0x181775878).
- **Named selection sets:** CVertex/CEdge/CFaceSelectionSetDataElement (`CSelectionSetDataElement :
  CDmElement`, 0x181774bb8 / 0x181774fe0 / 0x1817754e0), saved in the map and edited by
  CQSelectionSetEditor.
- **Loop / ring / ribs / contiguous:**
  - SelectLoop is a CBaseMeshSelectionTool command ("Select loop" undo, 0x1800b4b70/0x1800b4c78);
  - SelectRing and SelectRibs are in §4.9;
  - SelectContiguous uses "SelectContiguousNormalThreshold" (an option) for the face tool's
    filtered variant;
  - Grow/shrink and loop sit on the base class [D]. `Cmd_GrowSelection` 0x1800b4990 opens the
    undo "Grow/shrink Selection" and calls the tool's selection set (tool+0x230) at vtable
    +0x130. `Cmd_SelectLoop` 0x1800b4b70 opens "Select loop" and calls set vtable
    +0x150(0, 2 = add). Shrink is 0x1800b4a80, which calls set +0x138 [D].
- **Grow / shrink / loop per kind [D].** All three run per mesh (GetSelected*ByMesh). Selection
  modes: 2 = add, 3 = remove.

  | set (vtable) | Grow, slot 38 (+0x130) | Shrink, slot 39 (+0x138) | SelectLoop, slot 42 (+0x150) |
  |---|---|---|---|
  | vertex (0x181774c50) | 0x1809100f0: per selected vertex, its edge neighbours (GetVerticesConnectedToVertex 0x1808b2130), mode 2 | 0x1809124c0: drop each selected vertex with at least one neighbour not selected, mode 3 | 0x1809114c0 (§4.15) |
  | edge (0x1817750d8) | 0x1809181f0: every edge touching a vertex of a selected edge (GetEdgesConnectedToVertices 0x180cb3e10), mode 2 | 0x18091a140: for each selected edge, for each endpoint (v0 then v1), if any edge round that vertex (0x180323770) is not selected, the edge is dropped (deduplicated), mode 3 | 0x1809194a0 → FindEdgeLoops (§4.15) |
  | face (0x181775568) | 0x18091f0a0: every face touching a **vertex** of a selected face (GetVerticesOfFaces → GetFacesConnectedToVertices), mode 2 | 0x180923de0: for each selected face, for each of its edges, the face across (an open side counts as unselected); any unselected neighbour drops the face, mode 3 | 0x180921f20 (quad-strip walk) |

  Grow uses vertex adjacency for faces, shrink uses edge adjacency, so face grow and face shrink
  are **not inverses**. Each op brackets its changes with set vf 0x220 / 0x228.

## 8. CBaseMeshSelectionTool / CGizmoBasedTool vtable slots

- **The vtables:**

| vtable | address | slots |
|---|---|---|
| CBaseMeshSelectionTool primary | 0x181ddf5e8 | 74 |
| CGizmoBasedTool\<CBaseTool\> primary | 0x181ddf278 | 59, the CBaseTool set |
| CToolPolyEdgeSelection | 0x181e3b598 | |
| CToolPolyFaceSelection | 0x181e3d018 | |
| CToolPolyVertexSelection | 0x181e3da80 | |

- **Slots 59-73 are added by CBaseMeshSelectionTool.** Slots 61, 62, 63, 64 and 66 are
  `_purecall` in the base.

| slot (byte off) | base | edge impl | meaning | tag |
|---|---|---|---|---|
| 4 | 0x1800b2390 | same | CBaseMeshSelectionTool override of a CBaseTool slot | |
| 21 (0xa8) | 0x1800b1d60 | same (face overrides 0x18037bb70) | activate: hooks the selection set's callbacks, clears hover, slot 0x248 | D |
| 44 (0x160) | 0x1800b2190 | same | mouse move: unless dragging, UpdateHoverComponent(slot 0x1f0) | D |
| 47, 54 | 0x1800b23e0, 0x1800b2330 | same | base overrides | |
| 59 (0x1d8) | 0x18009db60 | 0x1803673c0 returns `+0x48c` | flag (show bounds) | I |
| 60 (0x1e0) | 0x1800b5fc0 | 0x18036a860 | ClearHoverComponent | D |
| 61 (0x1e8) | pure | 0x18036af80 | ClearHoverIfSet | D |
| 62 (0x1f0) | pure | 0x18036afc0 | UpdateHoverComponent(mode, pt, ray, filter) | D |
| 63 (0x1f8) | pure | 0x18036b0b0 | SelectComponentAtCursor(selMode 1 replace / 2 add / 5 toggle, …) | D |
| 64 (0x200) | pure | 0x18036a8b0 | SelectComponentsInRect (box/lasso) | I |
| 66 (0x210) | pure | 0x18036b220 → set 0x1809161c0 | validate or prune the selection | I |
| 67, 68 | — | vertex only (0x180392ea0, 0x180392f00) | vertex extras | |
| 69 (0x228) | — | 0x18036c060 / face 0x180380e40 / vertex 0x180396040 | SetupForExtrude | S |
| 70 (0x230) | — | 0x18036c530 | FinishExtrude (edge pairs → faces) | I |
| 71 (0x238) | — | 0x18036c700 | ClearExtrudeState | D |
| 72 (0x240) | 0x1800b0f30 | 0x1803673d0 | GetComponentTypeName ("Edges") | D |
| 73 (0x248) | 0x1800b2120 | same (face 0x18037f330) | UpdateSelectionModeFromModifiers → mode 1..4 at +0x148 | D |

Tool fields: +0x238 hover mesh, +0x490 hover component, +0x148 (int, `param_1[0x29]`)
selection mode, +0x4c0…+0x500 extrude pair vectors (edge tool).

## 9. Names settled in this pass, and what is still open

**Names fixed [D]** (`manual_mesh.json`):
- **0x1808d68d0** is not a second BridgeEdges. It is BridgeEdgesInterpolated's segment builder,
  called between 0x1808bdc60 (plan) and 0x1808bb310; named
  `CHammerPolyMesh::BridgeEdgesInterpolated_BuildSegments`.
  - Input: the plan, a vector of 0x138-byte records, with `steps` at record+0x120.
  - It repeats `steps-2` times: extend the current edges (0x180cacd60), map each old edge to its
    extension, and store, per record and step, the open-side vertex pair (0x180ccb3e0 →
    +0xf8 / +0x110) and the edge (+0x128).
  - It then bridges each record's last edge to its target edge (+0x60) with an **inlined copy**
    of CHammerPolyMesh::BridgeEdges 0x1808bd650: the op label "BridgeEdges", the face of edge A,
    the core BridgeEdges 0x180c9a130 and SetFaceMaterialIndex. That copy is where the label came
    from.
- **0x1808e73e0** is not AssignSmoothingModeToEdges. It is the hard-edges-on-UV-seams pass that
  ConstructFromDmeMesh runs when its import mode is 1 (after setting the smoothing angle to
  180°, 0x180cdc9b0). Named `CHammerPolyMesh::SetHardEdgesOnUVIslandBoundaries`; the exact Valve
  name is not recoverable, as no string exists, but the address sits between SetFlagsOnAllFaces
  and SetLightmapScaleBias, so it begins "SetH…".
  - For each present UV channel (0x180ccae00), the UV islands come from 0x180d29950 → 0x180d288a0.
  - For each island, the boundary edges (FindBoundaryEdgesOfFaces) get an **inlined**
    AssignSmoothingModeToEdges op: edge flags `|= 1, &= ~2`. Their vertices are then marked
    dirty (0x180ccf9d0 flag 8).

**Closed in the second pass** (details in the sections named):
- MergeVerticesWithinDistance, the full cluster and survivor rule (§4.8a).
- Bevel: the shape curve, the profile subdivision, the segment count (§4.10 "Profile
  construction").
- The per-face plane clipper and Clipper mode 1 (§4.14).
- The texture-lock mask, followed to its end, has no mesh consumer (§6).
- Edge-peel rail math (§4.16).
- The chain classifier (§4.15).
- SplitEdge interpolation, AddEdge and RemoveFace bodies (topology table).

**Closed in the third pass:**
- the quad-slice primitive's creation order (§4.7);
- bevel inset placement and the UV keep (§4.10);
- the end-of-operation consumers (§6): no UV re-projection;
- the face ring walk (§4.15).

**Closed in the fourth pass:**
- bevel corner sectors and the strip join at vertices where several bevelled edges meet, plus
  the Phase-3 walk outline (§4.10);
- the face-loop trim rule and the opposite-edge rule (§4.15);
- the Fast Texture command-to-mode mapping, the per-mode calls, the solver driver, the
  iterative solve parameters and the align math (§4.16).

**Closed in the fifth pass:**
- **the unwrap energy** (§4.16 "Square / Conforming solver"), covering:
  - the LSCM rows built by 0x180d38350 (per-triangle local frame, conformal or right-isosceles
    target, 1/sqrt(2A) weights);
  - the unknown numbering, pins, normal equations and their float summation order;
  - the CG loop, with dot-product lane order;
  - the Square refinement 0x180d37230: outer boundary 0x180d34c20/0x180d33e80, corner
    detection 0x180d33b40/0x180d316c0, rectangle pinning 0x180d37680/0x180d39870, triangle
    diagonal flags 0x180d32550 with the right-angle pick 0x180d35100, and the snap-and-resolve
    0x180d391a0;
- **the Quads layout** 0x180d2b0b0 (BFS over quads, column/row mean sizes, W-based V flip), and
  **the edge-peel rail walk** 0x180cb1c50 (it crosses quads only, two rails per path edge end)
  (§4.16);
- **the bevel cut walk** 0x180d0e5a0: the exact rotation and walk-along rules, the single
  exit `g == S = FindHalfEdge(V0→A)`, and the corner merges `MergeVertices(V0, A, 0)` /
  `(V1, B, 0)` (§4.10 Phase 3).

**Closed in the sixth pass:**
- **the edge-split handle assignment** (§4.17). CHalfEdgeMesh::SplitEdge 0x180c91080 keeps h
  as P→A and the twin as A→P. The new pair is n0 = A→Q (allocated first) and n1 = Q→A. Q's
  outgoing half-edge moves to n1. The new edge copies the old edge's data row. This makes Bevel
  Phase 3 step 4's `head(p) == A` [D].

**Still open** (small, none blocks a port):
1. **The mode-2 compare branch of the unwrap** (0x180d32190, 0x180d30900). No tool command
   reaches it, so it was not read.
2. **Tie order of `V_qsort`.** It only matters with more than 4 boundary-corner candidates of
   exactly equal score, after the 10° margin test has passed.
3. **The Quads V-flip constant.** Whether W (not H) survives the Finish bounds remap: the
   offset should cancel [I] (0x1803315d0 was not re-read).

Everything else on the original §9 list is settled at the level the doc states.

## Browser port notes

**Must match exactly for parity.** These decide the .vmap that Hammer would write and every
later op's result:
1. **Containers.** The handle/dense container rules: a FIFO free list, swap-with-last
   removal, serials in the top 10 bits. The dense order decides the face iteration order,
   which the export, triangulation and later ops all follow.
2. **Element order of each op.** The order of new vertices, half-edges and faces in
   BevelFaces (§4.12: new vertices first, caps in input order, originals removed, then sides),
   CollapseEdges (the merge into a set average), DissolveEdges (vertex removal after the loop),
   BridgeEdges, ConnectEdges (midpoints in edge order, pairs i<j) and CutEdgeByPlane (one split
   per edge in order).
3. **Attribute inheritance.**
   - New extruded faces copy materialindex and flags;
   - corner data follows the source corner;
   - a bridge face takes edge A's face material;
   - FlipNormals keeps corner data on the same corner;
   - FlipNormals flips whole meshes.
4. **Thresholds:**
   - 1e-6 weld (Thicken) and 0.001 weld (primitive build);
   - 0.99 coplanar dot and 5° colinear (Dissolve);
   - t = 0.5 for collapse and ConnectEdges midpoints;
   - bevel inset cap 0.99999976 and 1e-6 minimum edge length;
   - CutEdgeByPlane accepts 0.001 < t < 0.999; clip and classify eps 0.001;
   - the texture default scale and the Justify formulas;
   - the world-align tables and their tie-breaking (§6).
   Further rules to match:
   - Grow/shrink adjacency (face grow by vertex, face shrink by edge).
   - The loop step "straight across an even-valence vertex".
5. **Primitives.**
   - The point order and winding of polyMake and AddPolygon's negative count;
   - the face order block → top, bottom, -x, +x, +y, -y;
   - side clamps 3..512 (cylinder), 3..64 (spike, sphere);
   - the box field order dx, dz, dy.
   The primitive build is now decompiled (§5). Every polygon gets fresh vertices in point
   order, then a 0.001 MergeVerticesWithinDistance pass over the vertices in dense order. Each
   cluster merges pairwise into fresh vertices (§4.8a), so exact indices follow from the
   container rules in item 1.

**Interactive, client-side (main thread, every frame):**
- hover and pick (slots 60-63), box select, selection-set bookkeeping;
- gizmo drags of components;
- SetupForExtrude with a zero-distance extrude, then moving the cap vertices;
- the modal tools' preview loop: RemoveModifiedFaces, then re-run Update*Parameters. It must
  re-run in well under a frame for small selections.
- All of these touch a few hundred elements and need the topology resident in JS/WASM memory
  on the client.

**Heavy, fit for a WASM worker (or server):**
- BevelEdges with many steps; ThickenFaces on large islands;
- MergeVerticesWithinDistance and MergeMesh (KD-tree);
- QuadSlice with high cut counts;
- subdivision bake (BakeSubdivisionForFaces, see source2-compiler SubdivisionBake.cs);
- UV unwrap (Fast Texture: edge peel and conforming);
- ConvertMeshForBuilder;
- triangulation (meshutils triangulatepolygon.cpp) and remesh.
- These are pure functions of (mesh, params) and suit a worker: snapshot in, mesh diff out,
  applied inside one undo bracket.

**Recommended shape:** one WASM CPolygonMesh shared by the worker and the UI. Each op runs
inside a `BeginOperation`/`EndOperation` bracket that records the changed elements, the
counterpart of the modification counters Hammer snapshots. The undo diff falls out of that
bracket, and the renderer only re-uploads the dirty faces.

**Face texture tools in the port (2026-12-01).** What the browser implements of §6 and UI.md's face-tool texture
widget, and where:
- **Data.** `PolyMesh.tex` holds each face's channel-0 parameters `{u, v, scale}` (faceData `textureAxisU:0`,
  `textureAxisV:0`, `textureScale:0`) in the same display space as `verts` (`U' = R·S⁻¹·U` from the node's
  angles/scales on load, back on save); `PolyMesh.lightmapBias` holds `lightmapScaleBias:0`. Both are read by
  `lib/vmap/load.ts`, written by `lib/vmap/polygon-mesh-writer.ts` (new topology) or `lib/vmap/texture-writer.ts`
  (same topology, only when the arrays were replaced), copied by `cloneMesh` (undo snapshots).
- **UVs.** A parameter edit recomputes only the edited faces' corner UVs from the §6 formula with world positions
  (`lib/mesh/texture-params.ts` `setFaceTex`); Align Cylinder and Flip UVs write corner UVs directly (`setFaceUVs`).
  Checked on base-CS2 maps: parameter-driven faces match the formula to whole tiles, rotated/scaled nodes included.
- **Ops.** `lib/mesh/texture-params.ts` (Texture State functors, display rules), `lib/mesh/texture-align.ts`
  (extremes, Justify/Fit, Align World/Face/View, Cylinder, Flips); `features/face-texture/` holds the widget cache
  and slots (`face-texture-ops.ts`, `texture-slots.ts`), the commands (`face-texture-align.ts`,
  `face-texture-commands.ts`), the lightmap slider (`face-texture-lightmap.ts`, `components/LightmapResolution.tsx`),
  the spin boxes (`components/TextureSpinBox.tsx`) and the Texture Rescale popup (`components/texture-scale-dialog.tsx`).
  `features/tools/components/ToolPanel.tsx` lays out tool_panels.json `grid` sections and binds those slots.
- **Assumptions [I] / open.**
  - Corner UVs follow the parameters after SetFaceTextureParameters (Hammer's own UV writer was not decompiled);
    a face whose UVs were unwrapped by hand snaps to its parameter mapping when its parameters are edited.
  - Align View: which camera basis vectors `0x1814223c0` / `0x1814223f0` return is not settled; the port uses
    screen right / screen down (upright, unmirrored).
  - Align Cylinder's texture size is the mesh's first material's in Hammer; the port uses the first selected face's.
  - The work plane is the identity (no work plane in the port), so Align World offsets and the cylinder axis use
    world space.
  - After the Scale dialog Hammer does not refresh the spin boxes; the port's spin boxes show the new values.
