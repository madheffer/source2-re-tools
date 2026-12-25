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

### Undo bracket at the tool level [D 2026-12-23]

This shape repeats in every Cmd handler (Cmd_FlipNormals 0x180384100, Cmd_Collapse 0x18036ee40):

```
if (selectionSet->vf_0xd8()) return;                     // empty selection: no-op
undo = GetUndoManager();                                 // 0x18086dca0
CUndoManager_BeginUndo(undo, doc, "Flip faces", 0);      // 0x18086e4f0
selectionSet->GetSelectedFacesByMesh(&lists, &meshes);   // 0x18091ecc0 / 0x180917a50 / 0x18090f660
for each mesh: CUndoManager_MarkElement(undo, mesh+200, 1); CMapMesh::Op(mesh, list)
tool->vf_0x178();                                        // refresh the selection display
```

BeginUndo (20261112: 0x18086e500) opens a group only at depth 0 (0x18152b070), records the selection's state (0x18152aba0)
and posts the label as the status bar prompt (0x18089c2e0). MarkElement (0x18086dd10) records the mesh when its document
owns this history; flag 1 takes the children too, then the parents while vf 0x788 holds. The entries of a group are applied
last to first (0x18152bcb0), so one command is one undo step: the port's `edit` / `editNodes` record.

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
| +0x40 | int edge-data row (shared by both halves of the edge); +0x44 int face-vertex (corner) row: its UV, normal, tangent and paint row. [D] OnEdgeAdded 0x180ce1330, InterpolateFaceVertexData 0x180ccdcc0. The corner sits at the head vertex [D]: 0x180cafdd0(face, v) (Ghidra; build 20261112) walks v's outgoing half-edges h and returns `twin(h)` whose face is the given face, i.e. the half-edge of the face whose head is v (§4.17) |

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

### Half-edge state [D] (build 20261112; port `lib/mesh/half-edge-mesh.ts`, `he-store.ts`, `half-edge-remove.ts`, `half-edge-split.ts`)

The port keeps CHalfEdgeMesh's state on every PolyMesh (`PolyMesh.he`): the three stores (dense handles, handle →
dense, FIFO free list) and the records by handle (head, twin, next, face; per vertex the outgoing half-edge; per face
the first half-edge). PolyMesh vertex / face index i is the element at dense position i. Facepunch's s&box
`HalfEdgeMesh.cs` (engine/Sandbox.Engine/Scene/Components/Mesh/HalfEdgeMesh) is a C# port of the same Valve code and
was the map for reading the decompile; where it differs from hammer.dll (its container has no free list; it frees a
pair twin first) hammer.dll wins.

- **Store** (0x180c8c480 alloc, 0x180cc0790 face free, 0x180cd7320 half-edge free): alloc appends the record at the
  dense end and takes the free list's head (+0x30) or a new table entry; free swaps the last record into the freed
  slot and appends the handle at the tail (+0x34; the table entry's low 22 bits link the list, the serial is bumped
  +0x400000). Loops "for each" in dense order (GetAllElements 0x1802ca760) or in handle order (0x180d02ed0,
  0x180cd88d0 walk the table skipping free entries).
- **Load** (CDmePolygonMesh → CPolygonMesh 0x1815e1250 → 0x180cd5d20 → 0x180cd5590): array index i = handle i = dense
  i, free lists empty, records copied as stored (a −1 entry becomes an invalid handle; the element stays live), every
  data index kept as the element's row. PostLoadFromFile 0x1809a2aa0 then repairs (`half-edge-repair.ts`):
  - RemoveInvalidComponents 0x180cd8220, repeated until a pass changes nothing: every face (dense order) failing
    CheckFaceIntegrity 0x180c9b270 (the loop from the first half-edge returns to it, all on the face) is removed,
    RemoveFace(f, 1) (call-site r8b = 1); then every live half-edge (dense order) failing CheckEdgeIntegrity 0x180c9ab70
    (valid twin pointing back, distinct end vertices matching the twin's, not faceless on both sides, a face that
    holds it in its loop, a next on the same face that is not the twin, a live head vertex whose ring holds the twin,
    no overlapping edge) is merged with its overlapping edge (FindOverlappingEdge 0x180cbd240) when the two form a
    two-sided loop — (twin h, p) when next(twin h) = p and next(p) = twin h, else (h, twin p) when next(h) = twin p and
    next(twin p) = h — by MergeOverlappingEdges 0x180cd0d00 (r9 = 0), else (or when that refuses)
    RemoveHalfEdgePair(lower half, 1) (r8b = 1). A face reference counts only while it names a live face (the handle's
    serial), so a face freed for a missing first half-edge leaves its half-edges failing the check, and the cascade can
    take neighbouring faces with it.
  - RemoveIsolatedVertices 0x180cd88d0: handle order, RemoveVertex(v, 1) on every vertex with no edge (0x180ca3750).
  Valid files have nothing to remove (every base-CS2 vmap checked: no −1 entry, twins at 2k / 2k+1).
- **Save** (CMapMesh vf125 0x1809a2f20 → 0x1815e0a60 → 0x180ce3ad0 → 0x180ce3550): every store written in dense
  order, every handle reference as the referenced element's dense index, every data index as the element's row
  (record +0x10 / +0x40 / +0x44 copied raw); the data arrays are written in row order (0x1815dc010, 0x1815dcab0). A
  loaded mesh saved without topology changes writes all ten index arrays unchanged (tested on template_defuse and
  every mesh of ancient_zoo; ancient_zoo has 1238 meshes whose corner rows are not in half-edge order).
- **Data rows** (`he-rows.ts`). The vertex, face, edge and face-vertex (corner) data stores are dense row arrays with
  an owner back-pointer per row (edge rows +0x25a0, corner rows +0x1118). The listener (CPolygonMesh, vtable
  0x181769ed8) appends rows: OnVertexAdded vf0 0x180ce2ab0, OnEdgeAdded vf2 0x180ce1340 (corner row of h0, corner row
  of h1, then one edge row owned by the lower half), OnFaceAdded vf4 0x180ce2410; and frees them by swap-delete
  (0x180cd61e0 / 0x180cd64d0: the last row moves into the slot and its owner, for an edge row both halves, takes the
  index): OnVertexRemoved vf1 0x180ce2d80, OnEdgeRemoved vf3 0x180ce1940 (called by FreeHalfEdgePair on the lower
  half before the records go: its edge row, then the corner rows of the lower half and of its twin), OnFaceRemoved
  vf5 0x180ce2750. Vertex, face and edge rows therefore stay in step with the dense stores; corner rows drift:
  FlipAllFaces (0x180cc03b0) gives every half-edge its new next's corner row and rewrites the back-pointers.
- **Open-side corner rows.** A half-edge with no face still owns a corner row, and its values survive: the loader
  keeps them, the table carries them with the row (`DataRows.data`, moved by the swap-delete), and the writer emits
  them (stream defaults 0 only for a row that never had values). Where Hammer copies rows the table does too:
  OnEdgeAdded's sources (SplitEdge h, t; SplitFace hB, hA; ReplaceFaceEdges out, twin(in); MergeOverlappingEdges
  the old twins), AddFace's reuse of a free half-edge (vf 0x38 from its twin, done in the first pass, so even a refused
  face leaves it), ReplaceFaceEdges' vf 0x38 (an existing connecting half-edge ← out) and vf 0x40 (a kept incoming or
  outgoing half cleared to the defaults); SplitEdge's wrapper lerps open sides like faced ones (h ← lerp(prev h, n0, u),
  n1 ← lerp(t, prev t, u)); a face taken away (RemoveFace, RemoveVertex's triangles, a collapse's two-sided loops)
  leaves its half-edges its corner values (EditMesh writes the faces' corners onto their rows first). Tested: every
  open row of ancient_zoo round-trips (texcoord, normal, tangent), and survives a Connect (`open-rows.test.ts`).
  Normals: Hammer recomputes the normals of the faces an operation or transform changed when it ends
  (ComputeNormalsForFaces 0x1808c8e10, §4.19), so when an op starts every corner's normal:0 row holds the corner normal
  of the mesh as it stands. EditMesh seeds every corner with that (`edit-mesh-table.ts` seedNormals, the node's
  smoothing cosine carried as PolyMesh.smoothCos), copies and lerps carry it like the other streams, and a removed
  face leaves it on its open rows (tested in `open-rows.test.ts`). A loaded file's own normal rows can differ only where
  the file holds stale normals (§4.19: 7 of 248 391 corners on train_zoo).
- **AddEdge** 0x180c92190: h0 then h1, twins, next = twin, no face. **AddFace** 0x180c8e7c0(v0..vn-1): half-edge i is
  v_i→v_{i+1}, the existing one when it is free (one with a face refuses), else checks (a vertex with edges needs an open
  fan, two open fans need the next edge to exist; adjacent existing edges must be linked) and AddEdge; then the face
  (0x180c8c480) and AttachEdgesToFace 0x180c95e70: per edge, an open twin is spliced into its vertex's open fan
  (0x180cbcda0 FindOppositeEdgeWithNextEdgeInVertexLoop, else 0x180cbc760 FindOpenOppositeEdgeInVertexLoop), a vertex
  without an outgoing half-edge takes the next edge, and the face's first half-edge is the LAST (v_{n-1}→v_0): the
  face reads [v_{n-1}, v_0, …].
- **RemoveFace** 0x180cd7550(f, bRemoveFreeVerts): the loop from the first; each half-edge loses the face and a pair
  left with no face goes (RemoveHalfEdgePair on the twin); the face is freed. **RemoveHalfEdgePair** 0x180cd7cf0: a
  non-loose edge (0x180ccf260) with faces removes both faces; else a loose edge's face steps its first past it, both
  halves are detached (0x180ca8b10, h then twin) and the pair freed **h first, then the twin** (0x180cc0990).
  **DetachEdgeFromVertex** 0x180ca8b10: with other edges round the origin, the half-edge before h round it is relinked,
  out(origin) = twin(h).next, twin(h).next = h; the last edge leaves the origin with none (freed when asked).
- **RemoveVertex** 0x180cd8f60(v, bRemoveFreeVerts): (incoming, outgoing) pairs per face in ring order; triangles go;
  each other face has its pair replaced by one edge A→B (0x180cd9610 ReplaceFaceEdges: a new pair unless A→B exists,
  the new pair is spliced in: prev(inc).next = new, new.next = next(out), new.twin.next = inc or, when it went,
  next(twin(inc)), and out or, when it went, prev(twin(out)) leads to new.twin; out(A) = new, out(B) = its twin, the
  face's first = new; the other half-edges keep their links; loose edges then removed); the vertex freed.
- **DissolveEdge** = CHalfEdgeMesh::RemoveEdge 0x180ca9060(h): faces differ on both sides; twin's face's half-edges
  join h's face, whose first becomes next(h); the pair goes (free vertices removed), loose edges in the face go, the
  twin's face is freed.
- **SplitEdge** 0x180c91080 (§4.17), **SplitFace** 0x180c8ce70 (topology table above).
- **CollapseEdge** core 0x180c9e450, called by 0x180c9f8e0 with the edge's lower half: the link test round A; a new
  vertex (AddVertex) takes every half-edge into A, then into B (its outgoing half-edge the last one circled); the
  faces of the pair start at the halves' next; A and B freed; the pair freed (h first); each former triangle is a
  two-sided loop whose face goes and whose edges merge into a new pair (MergeOverlappingEdges: AddEdge, the four old
  halves freed p, p', q, q'); loose edges then removed.
- **Ring walks**: GetNextHalfEdgeAroundVertex 0x180cc70b0 = next(twin(h)) from the vertex's outgoing half-edge.
  GetFacesConnectedToVertex 0x180323100 (h's face unless open or equal to its twin's; none → out(v)'s face),
  GetVerticesConnectedToVertex 0x1808b2140 (head(h)), GetEdgesConnectedToVertex 0x180323770(v, type: 2 every edge,
  0 open, 1 closed; each as GetFullEdge 0x1800c50a0 = the lower handle of the pair), GetFacesConnectedToEdge
  0x180cc3bd0 (face(full), face(twin(full))), FindEdgesConnectingVertices 0x180cb9a40 (per listed vertex its ring
  edges, each once in first-met order, with a count of listed ends; 0x180cb3e20 is its CPolygonMesh wrapper).
- **Port**: every EditMesh primitive (lib/mesh/edit-mesh.ts) runs its CHalfEdgeMesh primitive on the table
  (edit-mesh-table.ts) and the face loops are rotated to the table's face starts; ops built without EditMesh run the
  primitives directly (extrude-faces.ts BevelFaces, extrude-along-edges.ts, mesh-flip.ts). EditMesh.toPolyMesh lists
  vertices and faces in dense order (edit-mesh-output.ts). A mesh without a table that fits (made in the browser from
  a vertex / face list) gets the one AddVertices + AddFace per face in order makes (`half-edge-order.ts` topology).
  Overlays are built as Hammer builds them: CHammerPolyMesh::CreateFace 0x1808cb1f0 from CreateFaceLocalFromPoints
  (0x180902150 for a dropped overlay material, 0x1809022a0 for the Overlay tool's brush, which every new overlay
  copies): AddVertices(4) + AddFace(0, 1, 2, 3), so the quad reads [3, 0, 1, 2] (`create-face.ts`).

### Which corner a vertex means [D] (build 20261112, read 2026-12-24)
A corner row belongs to a half-edge and sits at its head (0x180cc1130 returns the row of a half-edge handle). A face may
pass one vertex several times: two lobes that meet in a point, a hole joined to the outline by an edge used both ways.
- Code that holds a half-edge takes that half-edge's row, so every pass has its own corner.
- Code that has a face and a vertex asks 0x180cb5ba0 → 0x180cafdd0: from out(v), h = next(twin(h)), the first twin(h) whose
  face is the asked one. That is the order round the vertex, not the order of the face's loop.
- An edge in a face is 0x180ccb3f0: the full edge's own half when its face is the asked one, else the twin.
- Port: `lib/mesh/face-corner.ts` (EditMesh: `cornerRound`, `edgeAt` in `edit-mesh-rows.ts`). Never `loop.indexOf(vertex)`.
- AttachEdgesToFace 0x180c95e70 itself loses the hole when AddFace gets a joined hole whose list starts with the joining
  edge; the port does the same. Hammer makes these faces by dissolving edges (0x180ca9060), not by AddFace.
- Hammer's bake (0x180d08df0) names every cut by its vertices, so a displaced face that passes a vertex twice bakes
  into partly wrong cells in Hammer too.

### Element numbering after edits [D] (build 20261112, read 2026-12-03)

What index Hammer gives each vertex, edge and face, and which handle an edge op is handed. Every topology op keeps the
half-edge table above with Hammer's allocation (handles from the FIFO free list, records swap-deleted), so these
follow from the table alone:
- **Vertices**: dense order of the vertex store. The vertex set's Select All (vf34 0x180910f30 → 0x180911dd0) lists
  them through GetAllElements 0x1802ca760 (dense walk); the writer writes them in dense order. PolyMesh vertex i =
  dense i.
- **Faces**: dense order of the face store for the index (PolyMesh face i = dense i, what the writer writes), but the
  face set's Select All (vf34 0x18091f9f0 → 0x180922ee0) walks the **face handle table**: 0x18011b950 gives the first
  live handle, then handle + 1 onwards skipping free entries (table entry's dense index −1), each face kept when
  0x1808dfac0(face, 3, 1) allows it. So Select All adds faces in **handle order**, which differs from the dense order
  once a face was freed and its handle reused (an extrude: the cap moves into the removed face's dense slot, a side
  takes its handle). Port: `facesByHandle` (lib/mesh/half-edge-order.ts), used by Select All / Invert.
- **Edges**: an edge's handle is its **full edge**, the pair's lower-handle half (GetFullEdge 0x1800c50a0). The edge
  set's "all edges" walk 0x180913570 (Select All, vf34 0x180918f60 → 0x180919cf0) goes through the half-edge records in
  **dense order** and keeps each half whose handle index is below its twin's. Edge picking lists the hit face's edges
  through 0x1800bf220, which pushes each half-edge's full edge (the twin when the twin's index is lower), so the edge
  selection only ever holds full edges and every edge op (BevelEdges' `H = [e0, twin(e0), …]`, ExtrudeEdges,
  CutEdgeByPlane's 0x180ccb3d0 (tail, head) then SplitEdge, ConnectEdges' 0x180ccb7f0) starts from that half.
  Port: `meshEdges` = `hammerEdges` (dense half-edges, lower half, as [tail, head]), so edge component index i is
  Hammer's i-th edge in that walk; BevelEdges, ExtrudeEdges and CutEdgeByPlane canonicalize their input pairs,
  as ConnectEdges and ExtrudeAlongEdges (0x180cc44a0) already did. Faces a table cannot hold (non-manifold input:
  AddFace refuses) keep the old first-appearance walk.
- **Invert** (vf35: 0x1809105d0 / 0x180918450 / 0x18091f320) copies the set, runs Select All, then removes the copy
  (op 3, which compacts in order), so it keeps Select All's order.
- **After a reload** handles are dense indices again (the loader), so the lower half of a pair, the edge order and the
  face handle order can all change across save → load in Hammer too; the port does the same.
- Not ported here: the selection-mode conversions (Alt / Shift / Ctrl + mode key) and box select keep their own walks
  (not read in this pass).

## 3. Operation catalogue (command → handler → op)

Handler addresses are the bound functions from `docs/data/bindings.json` (`Class::Cmd_*`).
A missing handler means the command has no direct callback (routed through the base class
or UI).

**Edge tool (`CToolPolyEdgeSelection`)**

| command | handler | CMapMesh op | polymesh op | tag |
|---|---|---|---|---|
| Collapse | 0x18036ee40 | CollapseEdges 0x1809ab3f0 | CPolygonMesh::CollapseEdges 0x180ca04b0 (§4.4, §4.28; port `lib/mesh/collapse-edges.ts`) | D |
| Split | 0x18036d3f0 (20261112) | 0x180cdea20 after ClassifyEdgeChain 0x180c9c830 (§4.28) | port `lib/mesh/split-edges.ts` | D |
| Dissolve / DissolveAgressive | 0x18036c7f0 (cond 2 / 3) | DissolveEdges 0x1809af970 | CHammerPolyMesh::DissolveEdges 0x1808cbce0; §4.26, port `lib/mesh/dissolve-command.ts` | D |
| Bevel | 0x18036e920 | BevelEdges 0x1809aa270 (1112 0x1809aa280) | CPolygonMesh::BevelEdges 0x180d0d7f0 (§4.10); port `features/edge-bevel/bevel-command.ts` | D |
| BevelTool | 0x18036edb0 | → CToolBevel (UpdateBevelParameters 0x1802d1690 → 0x180d0d7f0) | | D |
| Bridge | 0x18036cbe0 | BridgeEdges 0x1809aad60 / BridgeEdgeLists 0x1809aa8e0 | CHammerPolyMesh::BridgeEdges 0x1808bd650 | S/D |
| BridgeTool | 0x18036cfb0 | → CToolBridge (UpdateBridgeParameters 0x1802dd8e0, §4.21) | BridgeEdgesInterpolated 0x1808bd830 (§4.21) | D |
| Merge | 0x18036d040 | 0x180b1bd60 → driver 0x180b18a70 mode 1 → MergeEdges 0x1809b5580 (20261112); vertex-merge fallback | pairing 0x180cbaa20, pair 0x180cd09a0, zip 0x180cd0210 (§4.25); port `lib/mesh/merge-edges.ts`, `features/mesh/edge-merge-command.ts` | D |
| Connect / ConnectSmooth | 0x18036dcc0 (smooth 0 / 1) | ConnectEdges 0x1809acba0 (1112 0x1809acbb0); smooth → SmoothEdges on the new edges | CPolygonMesh::ConnectEdges 0x180ca4380 (§4.13, §4.33); port `features/mesh/topology-commands.ts` | D |
| Smooth | 0x18036dff0 | SmoothEdges 0x1809b8d40 (1112 0x1809b8d50) | planes 0x1809ac280, sample 0x1809ac830 (§4.33); port `lib/mesh/smooth-edges.ts` | D |
| SnapEdgeToEdge (I) | 0x18036d820 | SetVertexPositions 0x1809b8be0 | §4.35; port `lib/mesh/snap-edges.ts`, `features/mesh/edge-snap-commands.ts` | D |
| SnapEdgesToCorner (Alt+L) | 0x180374710 | SetVertexPositions ×2, then the edge Merge driver 0x180b1bd60 (one mesh) | invert check 0x180375900 (§4.35) | D |
| RadialAlign (Alt+S) | 0x18036f6f0 | 0x1809b7240(edges, work-plane frame) | 0x1809b6350 (§4.34); port `lib/mesh/radial-align.ts` | D |
| CreatePolygonFromEdges | 0x18036bda0 | CreateFaceInEdgeLoop 0x1809af1e0 (20261112) | §4.26; port `lib/mesh/fill-hole.ts` | D |
| SetNormalsDefault / Hard / Soft | 0x18036f1b0 | AssignSmoothingModeToEdges 0x1809a86b0 | 0x1808bb750 (§4.19) | D |
| WeldUVs | 0x18036f4a0 | | AverageEdgeUVs 0x1808bb9e0 | D |
| Extrude (drag) | gizmo | vf69 SetupForExtrude 0x18036c060, vf70 FinishExtrude 0x18036c530 | ExtrudeEdges 0x1808ce0b0 (§4.11); all-open selections → ExtendEdges; port `lib/mesh/extrude-edges.ts` | D |
| ExtrudeAlongEdges | | "ExtrudeEdgeLoopsAlongEdges" 0x180373eb0 ("The profile edge loop(s) must only contain open edges.") | | S |
| Extend (N) | 0x18036e5a0 | ExtendEdges 0x1809afe40 (1112 0x1809afe50), distance = grid | 0x1808cd420 (§4.11b, §4.35.3); port `lib/mesh/extend-edges.ts`, `features/mesh/edge-snap-commands.ts` | D |
| CutTool / ArcTool (Y) | / 0x18036cb50 | → CToolEdgeCut (§4.32) / CToolEdgeArc tool 18 (UpdateArcParameters 0x180313140, §4.36) | subdivide 0x180312660, place 0x180312d60; port `lib/mesh/edge-arc.ts`, `features/edge-arc/` | D |
| SelectRing / SelectRibs | 0x18036f0b0 / 0x18036f130 | CPolyEdgeSelectionSet::SelectRings 0x180919280 / SelectRibs 0x180919040 | | D |

**Face tool (`CToolPolyFaceSelection`)**

| command | handler | CMapMesh op | polymesh op | tag |
|---|---|---|---|---|
| FlipNormals | 0x180384100 | FlipAllFaces 0x1809b1420 | CPolygonMesh::FlipAllFaces 0x180cc03a0 | D |
| Collapse | 0x1803830b0 | CollapseFaces 0x1809ab480 (20261112) | §4.26; port `lib/mesh/collapse-faces.ts` | D |
| Combine | 0x180382e00 | CombineFaces 0x1809ab680 | DissolveEdges (CombineFaces calls 0x1808cbce0) | D |
| QuadSlice | 0x1803817f0 | QuadSliceFaces 0x1809b6330 | 0x1808e2da0; §4.27, port `lib/mesh/quad-slice-faces.ts` | D |
| RemoveBadFaces | 0x180385440 | RemoveBadFaces 0x1809b75e0 | 0x1808e3f10 (MESH_COMMANDS_G25.md §4) | D |
| RadialAlign (Alt+S) | 0x180388010 | 0x1809b7530(faces, frame): the faces' boundary edges (0x180caeba0) → 0x1809b7240 | §4.34; port `features/mesh/radial-align-commands.ts` | D |
| Thicken / ThickenTool | 0x180387d40 / 0x18038b500 | ThickenFaces 0x1809ba640 (1112 0x1809ba650); CToolThicken §4.31 | 0x1808e85c0 (1112 0x1808e85d0), §4.2 | D |
| FaceBevelTool | 0x18038b590 | → CToolFaceBevel, tool 21 (§4.18; UpdateBevelParameters 0x18032cdd0 → ExtrudeFaces 0x1808ce7e0 in 20261112) | OffsetFacesAlongNormal §4.1a | D |
| Extrude (drag) | gizmo, Shift held at the press (SELECTION.md §8.2) | vf69 SetupForExtrude 0x180380e40 → CMapMesh::ExtrudeFaces 0x1809b11d0 (distance 0) | CHammerPolyMesh::ExtrudeFaces 0x1808ce7e0 → BevelFaces 0x180c981a0 mode 1; port `lib/mesh/extrude-faces.ts` | D |
| Bridge | 0x180381c40 | (face bridge) | | |
| MergeMeshes | 0x180384e80 | MergeMesh 0x1809a18a0 (§4.23) | | D |
| Detach / Extract | 0x1803849f0 / 0x180384de0 (20261112) | BevelFaces without sides / node copy + DeleteFaces (§4.27) | port `lib/mesh/detach-faces.ts` | D |
| Mirror | 0x180385670 | | | |
| ApplyMaterialToSelection / PaintMaterial | 0x180381d20 / 0x1803824c0 | | AssignMaterialToFaces 0x1808bb590 | S |
| ApplyMaterialByHotspot(PerFace) | 0x180381e40 (20261112) | "ApplyMaterialByHotspot" 0x180a67350, "Apply Hotspot UVs" 0x180a683f0 (20261112), op+0xd0 = 1; docs/re/HOTSPOT.md | AssignMaterialToFaces 0x1809a8540; port `lib/hotspot/`, `features/hotspot/` | D |
| WrapTexture / WrapTextureToSelection | 0x180382960 / 0x180382ad0 | | WrapFaceTextureParameters 0x1808ebe00 | S |
| Justify* / Align* / Nudge* / Rotate* / Flip* | via the UI | | Justify 0x1808dfeb0, Rotate 0x1808e58d0, Scale 0x1808e5cb0, Flip 0x1808d6010, FlipFaceUVs 0x1808d6420 | S |
| BakeSubdivision | 0x180387700 | BakeSubdivisionForFaces 0x1809aa240 | 0x1808bd060 | D |
| Inc/DecreaseSubdivisionLevel, SetSubdivisionLevel0-5 | "Set Subdivision Level" 0x1803b4d24 | | | S |
| UpdateSubdivisionUVs | "Recompute subdivision texture coordinates" 0x180383581 | | | S |

**Vertex tool (`CToolPolyVertexSelection`)**

| command | handler | CMapMesh op | polymesh op | tag |
|---|---|---|---|---|
| Merge / MergeTarget / MergeFixed | 0x180393d60 | 0x180b1c2b0 → MergeVertices 0x1809b5d40 (§4.8b) | MergeVerticesWithinDistance 0x180cd26e0; port `features/mesh/vertex-commands.ts`, `vertex-merge.ts` | D |
| SnapToVertex (B) | 0x180395930 (20261112) | sets every selected vertex to the last one's world position (§4.8b) | | D |
| CreateNewEdge (Connect Vertices) | 0x180393450 (20261112) | "ConnectVertices" | 0x180ca4cb0 per record; MESH_COMMANDS_G25.md §2 | D |
| WeldUVs | 0x180395d70 | | AverageVertexUVs 0x1808bc600 | D |
| Bevel (F) | 0x1803952a0 (20261112) | BevelVertices 0x1809aa460 (20261112) → BevelVertex(v, remove 1, grid) (§4.24) | port `lib/mesh/bevel-vertices.ts` | D |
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
   [D 2026-12-23] The write-back covers the caps only (vertices, corners, edges, face row). A side
   keeps what AddFace 0x180c8e7c0 left: the face row's defaults, and at the head of the half-edge
   o[j]→o[i], which AddFace reuses when a face is across it, that face's corner at o[j] (twin row,
   0x180ce1220); its other corners are the defaults, as the caps' rows still are at that point.
4. **Face attributes.** Every side copies **materialindex** and **flags** from its source: the face
   across the boundary edge, else the cap (`pair.second ← pair.first`). Nothing else is copied.
5. **Caps (optional).** When the caller asks for outCaps, each cap is resolved through
   0x180cb0400/0x180cbc9f0 (the face across the paired half-edge).
6. **Offset.** `OffsetFacesAlongNormal(faces, dist, inset, 0)` 0x1808e12e0 runs **only if
   dist ≠ 0 or inset ≠ 0**. A zero-distance extrude (the drag start) leaves coincident
   geometry.

Face-tool drag extrude calls SetupForExtrude, which runs ExtrudeFaces with 0 distance and
then moves the caps with the gizmo. CToolFaceBevel's UpdateBevelParameters calls ExtrudeFaces once
over the selection, or once per face with "Each Face" (§4.18).

**Arguments [D]** (build 20261112, 0x1808ce7e0): `ExtrudeFaces(mesh, faces, dist, inset, outNew,
outSides, outCaps)`. `outNew` (sized to the face count) receives BevelFaces' new faces, which are the
caps: new faces (AddFace, §4.12; the originals are removed, so a cap usually lands in its original's dense slot by the
swap-delete) and what OffsetFacesAlongNormal moves. `outSides` receives the
side faces, which copy material and flags. `outCaps` is optional and is resolved through
0x180cb0410 / 0x180cbca00.

### 4.1a OffsetFacesAlongNormal [D] (CHammerPolyMesh 0x1808e12f0 in 20261112, 0x1808e12e0 in 20261124)

`OffsetFacesAlongNormal(faces, dist, inset, outVerts)` runs inside op "OffsetFacesAlongNormal".
Half-edge record (0x50 bytes): +0x00 vertex (the head), +0x10 opposite, +0x20 next, +0x30 face.
The helpers are 0x180ccae80 (vertex), 0x180cc73e0 (next), 0x180cc7630 (opposite), 0x180cc2900 (face),
0x180cc4210 (the face's first half-edge) and 0x180cbd980 (prev).

1. **Planes.** For each face in list order: `plane = 0x180cc2c40(face)` (normal and d from the loop,
   0x180bfb320), then `plane.d += dist`.
2. **Buffers.** `P` = the position stream (attribute +0x688), `Q` = a copy of `P`, `off[v]` = 0.
3. **Per face, per half-edge h** (from the first half-edge, through next). `v = head(h)`, `p = P[v]`,
   `N` = the face's normal.
   - If `inset == 0`, or the face across h (`face(opposite(h))`) is in the list: `Q[v] += dist·N`.
   - Otherwise, if `off[v] == 0`:
     1. `eIn = normalize(p - P[head(prev(h))])`.
     2. Walk round v: `c = h`; repeat `n = next(c)`, `c' = opposite(n)`, until `face(c')` is not in
        the list (an open edge counts as not in the list), or `c' == h`. On the second exit nothing
        is done.
     3. `eOut = normalize(P[head(n)] - p)`. `Ng` = the normal of `face(n)`.
     4. `dIn = normalize(dist·N + inset·(N × eIn))`, `dOut = normalize(dist·Ng + inset·(Ng × eOut))`.
     5. `n1 = normalize(eIn × dIn)`, `n2 = normalize(eOut × dOut)` (two planes through p).
     6. `b = normalize(dIn + dOut)`.
     7. If the planes meet (0x1808df560: `1 - |n1·n2| > 1e-5`):
        `dir = normalize(-(n1 × n2))`, flipped when `dir·b < 0`, and `off[v] = |inset|·dir`.
     8. If they are parallel and `1 - dIn·dOut > 1e-4`:
        `θ = acos(eOut·b)` and `off[v] = b·|inset| / sin(2π - (θ + π))`.
     9. If they are parallel otherwise: `off[v] = b·|inset|`.
4. **Per face, per half-edge again.** Each vertex is put on the shifted plane:
   - `off[v] ≠ 0` and `|dist| ≥ 1e-4`: the segment `P[v] → P[v] + g_flConfigMaxCoord (16384)·off[v]`
     is cut with the plane;
   - `off[v] ≠ 0` and `|dist| < 1e-4`: `Q[v] = P[v] + off[v]`;
   - `off[v] == 0`: the segment `P[v] → Q[v]` is cut with the plane.

   The cut is `d0 = n·a - d`, `d1 = n·b - d`. If `|d0 - d1| ≥ 0.001` and `t = -d0/(d1 - d0)` is in
   [0, 1], then `Q = a + t(b - a)`. Else, if `|d0| < 0.001`, then `Q = a`. Otherwise Q is left as it is.
   For a flat region the accumulated `k·dist·N` comes back to `dist·N`. The faces are cut one after
   another, so the result depends on face order only where the region is not flat.
5. **Write.** `P[v] = Q[v]` for the vertices of the faces (0x180cbef90). The stream is marked dirty
   (0x180ccf9e0, 4). `outVerts` gets that vertex list.

Result: with `dist = 0`, boundary vertices move `inset` in from each boundary edge, and a corner
lands on both inset lines. With both values set, the cap lands on the plane `dist` out, inset from
the old boundary by `inset` at the cap. Port: `web/src/lib/mesh/offset-faces.ts`. The plane d is taken
through the loop's centroid, as 0x180bfb320 builds it [D]: the Newell normal over |n| + FLT_EPSILON and
d = −n·centroid (the same plane routine §4.11d's Absolute placement uses).

### 4.2 ThickenFaces [D] (20261124 0x1808e85c0 = 20261112 0x1808e85d0; re-read 2026-12-06)

`CHammerPolyMesh::ThickenFaces(faces, thickness, bFromCenter, outNewFaces)`, op "ThickenFaces" (no 0x180cdcaa0, so
op+0xd0 = 0). Faces in and out are handles.
1. **Islands.** `FindFaceIslands` (1112 0x180cb5390) splits the faces into connected islands.
2. **Open-boundary check.** Per island, `FindBoundaryEdgesOfFaces` (1112 0x180caeba0). The island is skipped when it
   has no boundary edge or when one of them is **not open** (`IsEdgeOpen`: one side has no face).
3. **From centre.** If bFromCenter: `OffsetFacesAlongNormal(island, thickness*0.5, 0)`.
4. **The other side**, in a temporary `CHammerPolyMesh` on the stack (0x3480 bytes, no node: no texture pass, each op
   on it is its own outermost op):
   1. CopyFaces 0x1808ca450: a full copy (handles kept), then `RemoveFace(f, 1)` (free vertices too) for every face not
      in the island, walked in handle order (0x180cd7a50);
   2. FlipAllFaces(null: every face);
   3. ExtrudeFaces(temp, island, thickness, inset 0, caps null, sides → outNewFaces, edges). edges[i] is, per side
      face, the full edge opposite the edge it shares with its cap (0x180cb0150, then 0x180cbd050 with -1:
      valence/2 `next` steps), i.e. the side's base edge on the island's old boundary;
   4. MergeMesh 0x1808e0750(this ← temp, identity, 0, 0, edges, outNewFaces): both lists come back mapped (edges as
      the lower-handle half, faces as the merged handles).
5. **Weld.** `GetVerticesOfEdges(island boundary edges, then the mapped edges)`, then
   `MergeVerticesWithinDistance(verts, 1e-6 (0x358637bd), connect 0, average 1)`.
6. outNewFaces is reset by every island's ExtrudeFaces (CHalfEdgeMesh::BevelFaces zeroes its side list): it ends
   with the **last thickened island's** side faces. Returns true when any island was thickened.

`CMapMesh::ThickenFaces` (1112 0x1809ba650): the above with bFromCenter 0; when it succeeded and thickness ≠ 0, the
new faces get the world-aligned init 0x1808ddfd0(faces, channel 3, node frame, identity, align 1, flags 0xf) (§6).

**Cmd_Thicken** (0x180387d40, the face menu's "Thicken Faces"): thickness = GetGridSize() (1 without a document);
GetSelectedFacesByMesh; with at least one mesh: `UndoRecordStateWithDesc(selection set, "Thicken Faces")`, then per
mesh MarkElement(mesh+200) and CMapMesh::ThickenFaces. When no mesh succeeded: log (0x18089c2e0, level 4) "Thicken
requires a selection of faces containing only open edges at the boundary of the selection". The selection set is not
touched (it holds handles).

Port: `lib/mesh/thicken-faces.ts` (`scratchOperation` in op-face-flags.ts runs the temp mesh's ops as their own
outermost ops with no texture pass); the command in `features/thicken/thicken-commands.ts`; the tool in §4.31.

### 4.3 FlipAllFaces [D] (CPolygonMesh 0x180cc03a0; Cmd_FlipNormals)

- **Whole mesh.** The CMapMesh wrapper passes a **null list**, so FlipNormals reverses
  **every face of each mesh that has a selected face**, not only the selected faces (wrapper
  0x1809b1420: `xor edx,edx`).
- With a null list, all faces are collected (0x180d03910).
- For every half-edge, the face-vertex data index of `next` (+0x44 of the next record) is
  saved and written back onto the half-edge. Corner data therefore stays on the same corner
  after reversal.
- **Displaced corners [D 2026-12-23]** (0x180d031c0, 20261112; it notifies nothing): the displaced grids (param_2, the
  mirror's reflected ones, else 0x180d03920's from before the flip) are transposed, as a corner's two sides trade places
  in the reversed loop, and written back against the new cage (0x180d082f0); the blocks of the other bound subdivision
  streams are transposed in place. The surface does not move.
- **Topology [D]** (0x180cbfb50, called first, on polymesh+8): every vertex (dense order) takes its outgoing
  half-edge's twin; each edge's two halves swap heads (one half per edge); every loop, faced or open, is reversed
  (next(h) = the old previous half-edge, visited in dense half-edge order). Faces keep their first half-edge, so a
  face [v0, v1, …, vn-1] reads [v1, v0, vn-1, …, v2] afterwards. Port: `lib/mesh/mesh-flip.ts`,
  `half-edge-split.ts` flipAll.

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
   5. Queued vertices are removed afterwards (RemoveVertex 0x180cd9580); then every snapshot vertex that lost an edge
      gets RemoveColinearVertex (5°), and every merged face CollapseZeroLengthEdges 0x1808bed90 (0.001): its edges are
      listed first and measured one by one as they stand, so a run of short edges goes entirely.
   AreEdgesColinear is 0x1808baff0 (20261112), all in float.

The same conditions appear in the s&box/VRF PolygonMesh port (`DissolveRemoveVertexCondition`),
which agrees with this read. Cmd_Dissolve passes 2, DissolveAgressive 3 (§4.26).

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
- **0x180cd1860 in detail [D]:** each vertex needs exactly one open half-edge (0x180ca3920 count = 1, then
  0x180cb8ba0); with N = head(open A), an open half-edge N→B means a triangle AddFace([A, N, B]) then the collapse
  core (RemoveFace(triangle, 0) only in the test run, 0x180cd1cd1: a real run whose collapse is refused leaves the
  triangle in the mesh), likewise M = head(open B) with M→A; otherwise refused when the
  closed sides share a face or a neighbour of A joins B (0x180c95b60), else AddVertex, redirect A then B
  (0x180cd5e70), splice the boundary loops (prev(open A) → open B, prev(open B) → open A), RemoveVertex(A, 0),
  RemoveVertex(B, 0). Port: `FullEditMesh.mergeVertices`, `half-edge-split.ts` spliceVertices.
- **Rounds [D]** (0x180cd26f0): a round tries every pending member of **every** cluster (clusters in seed order,
  members in member order); rounds repeat while a round both merged and failed (at most |V|). This matters for the
  block: a corner whose first merge left two open fans succeeds once the neighbouring corners' merges have zipped
  the shared edges. Port: `lib/mesh/mesh-merge.ts`.

**Primitive consequence.** A block is welded 24 → 8 by 16 pairwise merges, in cluster order
(seeds in vertex dense order). Each merge allocates one vertex and frees two, so the final
vertex handles and dense order are those of the FIFO free list and swap-last removal (§2)
replayed over this sequence. A port that keeps those container rules reproduces the indices
exactly.

### 4.8b The vertex tool's Merge, Snap and the selection-level merge [D] (build 20261112, read 2026-12-04)

- **Bind args** (from the init disassembly): Merge → handler 0x180393d60 reads the panel; MergeTarget (Ctrl+M) =
  (mode 0, average false); MergeFixed (Shift+M) = (mode 2, average true). Merge reads tool+0x4b8 (Range: 0 Infinite,
  1 Grid, 2 Fixed) and tool+0x4bc (Distance); its average = !"Merge to Target". Constructor defaults: range 0,
  distance 0.1, "Merge to Target" checked. The Distance field clamps to 0.01–10000.
- **Distance per mode:** 1 → the grid size (1 with no view); 2 → the field; otherwise −1 (one cluster round the first
  vertex). Without averaging t = 1, so the merged vertex ends on the last selected vertex.
- **Undo** "Merge Vertices" (on the selection), then **0x180b1c2b0(doc, set, distance, average)**:
  GetSelectedVerticesByMesh (meshes in first-appearance order); every other mesh is merged into the first
  (vf 0x808 = MergeMesh §4.23, flags 0) and its node deleted, its vertices appended; a mesh that fails keeps its node
  and its vertices drop out. Then CMapMesh::MergeVertices (§4.8) → MergeVerticesWithinDistance(list, distance,
  bConnect 1, average, out). On success the vertex selection is replaced by `out` (0x1809119d0 mode 1).
- **`out`** (§4.8a): each pass pushes its live cluster representative, then the vertices left unmerged.
- **SnapToVertex (B) 0x180395930:** needs more than one selected vertex. The last selection entry gives the target
  (its world position, the node matrix applied); every selected vertex is set to it through its own node's inverse
  matrix. Undo "Snap Vertices". No merge.
- Port: `features/mesh/vertex-commands.ts`, `vertex-merge.ts`, `vertex-merge-panel.ts`; `lib/mesh/mesh-merge.ts`
  (`out`).

### 4.9 Ring and ribs selection [D]

- **SelectRings** (0x180919280) walks a copy of the selected edges. For each edge not yet in
  the visited set (+0x20), it calls `FindEdgeRing` 0x180cb3de0 and adds the ring with
  `SelectEdges(mode 2)`.
- **SelectRibs** (0x180919040):
  1. Group the edges per mesh into chains (0x180cb0d90).
  2. For each chain, get the ribs on both sides (0x180cb2950 → two lists).
  3. Add both with mode 2.
- The walks in full, and the port: MESH_COMMANDS_G25.md §1.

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
| 0x180c8e7b0 | AddFace(verts, n, &face, src) | for i = 0..n-1: reuse FindHalfEdge(v_i→v_{i+1}) when it exists and is free, else AddEdge; then the face (0x180c8c470) and the links (0x180c95e60). Fails (returns 0) on a non-manifold request (a reused half-edge already has a face: error 2). CPolygonMesh::AddFace 0x180c8f8a0 wraps it in an op scope. **Data [D]** (Ghidra 0x180c8e7c0): a reused free half-edge gets its twin's corner row (listener vf 0x38 0x180ce1220 (dst = h, src = twin(h)) → 0x180ca6590); a new half-edge pair gets fresh corner rows with every face-vertex stream's default (AddEdge passes invalid sources to OnEdgeAdded 0x180ce1340); the face row gets every face stream's default (OnFaceAdded vf 0x20 0x180ce2410 with an invalid source: 0x180c905d0 / 0x180c90870 / 0x180c909c0 / 0x180c90b30 append each slot's default, 0x180ca6850… copy only from a valid source). See "Stream defaults" below |
| 0x180c8ce60 | SplitFace(hA, hB) | [D] (Ghidra 0x180c8ce70) A = head(hA), B = head(hB), same face, A ≠ B, refused when FindHalfEdge(A→B) exists. AddEdge(h0, h1, src0 = hB, src1 = hA): h0 = A→B, h1 = B→A, and OnEdgeAdded copies h0's corner (at B) from hB and h1's (at A) from hA, so both sides keep the old corner values. Links: next(h0) = old next(hB), next(h1) = old next(hA), next(hA) = h0, next(hB) = h1. **The old face keeps h0's side** (B … A) and h0 becomes its first half-edge, so read from it the loop is [A, B, …]; the new face (0x180c91fa0(&new, old) — source face = the old one) gets h1 (first half-edge) and the loop A … B, read as [B, A, …] |
| 0x180c91690 | SplitEdge(a, b, t, &v) | [D] `CHalfEdgeMesh::SplitEdge` 0x180c91080 inserts v. Vertex data: `InterpolateVertexData(v, a, b, t)` 0x180ccdf30 over the five vertex streams, each `d[a] + (d[b]-d[a])·t` (float streams 0x180cccb60; integer streams take the nearer end). Both corner pairs are interpolated with 0x180ccdcc0. Handle reuse and allocation order: §4.17 (h stays P→A, new n0 = A→Q, new n1 = Q→A, twin stays A→P) |
| 0x180cd7540 | RemoveFace(face, bFreeEdges) | [D] walks the face's half-edges (0x180cd7ce0 per half-edge, freeing edges left with no face when bFreeEdges), then frees the face (0x180cc0780) |
| 0x180cd2390 | CPolygonMesh::MergeVertices(a, b, t, &v) | op "MergeVertices". a–b joined by an edge: collapse it (0x180c9f8d0, t). Otherwise merge the two (0x180cd1850) with data blended at t. **Collapse data [D]** (Ghidra 0x180c9f8e0, h = a→b): blends are taken before the topology change: vertex data `blend(a, b, t)` (0x180ccc550), and per face of the edge one corner blend, `blend(prev(h), h, t)` in face(h) and `blend(twin, prev(twin), t)` in face(twin) (0x180ccc740), i.e. a's corner → b's corner. The core 0x180c9e450 then **allocates a new vertex** (AddVertex 0x180c92610) and frees both a and b (0x180cd8a90 ×2); the blends are written to the new vertex and to its corners in those two faces (0x180cafdd0). So with t = 0 the survivor carries a's position, vertex data and a's corners in the edge's two faces; the corners of every other face round a or b are untouched |

**Stream defaults [D]** (build 20261112). CPolygonMesh keeps four data groups (vertex +0xd0,
face-vertex +0xb20, edge +0x1fa8, face +0x29f8; ctor 0x180c89520 → group ctor 0x1809a7270), each with
typed containers of six stream slots; a slot holds a presence byte and a **default value**, and a new
element (vertex, corner row, edge row, face row) is appended with each slot's default unless the
listener copies a source row. The group ctor zeroes every default. The generic AddStream 0x1808b4140
stores a default only when it is given one: the vmap loader's seven call sites (0x1815de114,
0x1815de5c4, 0x1815dea74, 0x1815df6c6, 0x1815df9b6, 0x1815dfca6, 0x1815dff96; all `[rsp+0x38] = 0`)
pass none, and the stream check 0x1808b5eb0 sets the face stream 0x16 (lightmapScaleBias) default to 0
explicitly. So on a mesh read from a vmap, a face made without a template has material index 0 (the
mesh's first material), texture axes U = V = (0,0,0,0), texture scale (0,0), lightmap bias 0 and
flags 0, and a new corner row has texcoords (0,0) and zero in every other stream. Only
CHammerPolyMesh::AddExtraAttributeStream (0x1808b49a0; the paint tool, and 0x1808b6ab0 for meshes with
subdivision displacement) writes non-zero defaults, from its table at 0x181769da0:
VertexPaintTintColor (1,1,1,1), VertexPaintBlendParams/1 0, PerVertexLighting (1,1,1,0),
VertexPaintDetailWeight 1. The browser port uses the zero defaults (`EditMesh.defaultCorner`, face
data of `src −1` in lib/mesh/edit-mesh.ts); PolyMesh keeps no material list, so material index 0 is
represented by face 0's material.

### 4.10 BevelEdges [D driver, topology, shape curve, inset placement, UV fit; profile corner patches partial] (CPolygonMesh 0x180d0d7f0)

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
   - So the cut runs between B and A inside h's face. With SplitFace's sides (table above: hA
     → B, hB → A), **h's face keeps the strip** [B, A, V0, V1] and the rest of the face, from B round
     to A, is the new face.
5. If p ∈ H: `A2 = IVAD(A, B)` (on the new cut, `width` from A), then
   `V0 = MergeVertices(V0, A, 0)` (A collapses onto V0 and keeps V0's data: position, vertex
   data and V0's corners in the two faces of the edge; corners of other faces stay — see
   MergeVertices in the table; the survivor is a new vertex handle), then `A = A2`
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
1. Strip faces = 0x180d026b0(strip half-edges). Each gets 0x180d08140(face, 0), which drops the
   corners' level and blocks (ported: `clearFaceLevels`, COLLISION_SUBDIV_UV.md §2.7).
2. 0x180d18f30(mesh, Hcopy, normal, maxInset, width) re-places the inset vertices ("Inset
   placement" below). Hcopy is a copy of the full H taken before the walk (Ghidra local_750 ←
   local_910), so it still holds every selected half-edge in input order, not what the walk left.
3. UVs: on the canonical edges (`min(h, twin)`) of the strip list, `while (0x180d1b040(...)) {}`,
   then 0x180d1b720 writes every captured face's UVs from its fitted projection.

**Phase 5 — profile.**
- **mode 0** (extrude): outFaces = the faces of the **strip half-edge list** (Phase 3 step 10;
  0x180d026b0 on that list) [D]: the two strips of each edge and the end pieces, not the faces of
  H. No profile is built.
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
first returns false, i.e. there is no position stream; Ghidra 20261112: 0x180d18f40 → 0x180d18290,
fallback 0x180d17ba0):
1. **Partner.** For each H[i] that has a face and whose face is a quad after the cut
   (`next⁴(h) == h`), `q = next(twin(next(h_i)))`; partner j is the first index of q in H, taken
   only when `q ≠ twin(h_i)` and q has a face [D]: the selected half-edge continuing round the
   corner in the neighbouring strip. All partners are found before any vertex moves.
2. For each i with a partner:
   - `w_i = min(width, maxInset[i])` and `d_i = normalize(cross(normal_i, a1-a0))` with
     `(a0, a1) = GetEdgeVertices(h_i)` = (tail, head) [D from the decompile: d.x = e.z·n.y −
     e.y·n.z]. On faces wound counter-clockwise seen from outside that is the inward side. Offset
     segment i is the edge moved by `d_i·w_i`; the same for j.
   - If `dot(normal_i, normal_j) >= cos(1°)` (0.99985), the corner vertex `head(next(h_i))` is
     placed:
     - at the offset **head** of edge i, `a1 + d_i·w_i`, when the two offset directions are
       within 5° of parallel (`|dot| >= cos 5°` = 0.99619), or when the closest-point solve
       (0x180bf67f0, Ghidra 0x180bf6800) fails [D]. The solver [D] (lines p0–p1, q0–q1): a line whose
       direction has every component under 1e-6 in magnitude counts as a point and **succeeds** with
       that point and its projection on the other line (0x180bf5cd0: `t = (x·d − a·d)/|d|²`, 0 when
       `|d|² < 1e-5`); otherwise with d1 = p1−p0, d2 = q1−q0, r = q0−p0,
       `den = (d1·d2)² − |d2|²·|d1|²` and it fails when `|den| < 1e-6` (an absolute threshold; it
       then returns a clamped midpoint, which this caller ignores), else
       `s = ((r·d2)(d1·d2) − (r·d1)|d2|²)/den`, `t = ((r·d2)|d1|² − (r·d1)(d1·d2))/den`;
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
- **The fit [D]** (0x180d22680 → 0x180d212e0; Ghidra 0x180d22690, 0x180d212f0, 0x180d1de50,
  0x180d21a10):
  1. Corner choice: the loop corner k with the largest
     `(1 − |cos∠(prev−cur, next−cur)|)·|prev−cur|²·|next−cur|²` (strictly greater wins, so ties
     keep the earlier corner; faces under 3 corners get a zero record). The triangle is
     (cur, prev, next) with its UVs.
  2. Gradients (0x180d1de50): `e1 = prev−cur`, `e2 = next−cur`, UV deltas (du1,dv1), (du2,dv2).
     It fails (returns false, nothing written) when both UV deltas have squared length < 1e-6.
     `det = du1·dv2 − du2·dv1`, set to **+1e-6** when `|det| < 1e-6`; `T = (e1·dv2 − e2·dv1)/det`,
     `B = (e2·du1 − e1·du2)/det`; the matrix with columns T, B, T×B is inverted (0x180c00210) and
     its first two rows are the u and v gradients gU, gV.
  3. Record: `U.xyz = gU/|gU|`, `scale.x = 1/|gU|` (the texture size is (1,1) here), the same for
     V; `U.w = frac(frac(u0) − frac(dot(p0, gU)))` wrapped into [0, 1), likewise V.w. So the
     write-back gives `u = dot(p, gU) + U.w`: **the face's UVs come back shifted by whole tiles so
     that the offset lies in [0, 1)**. The offset is computed as `w = frac(u0) − frac(dot(p0, gU))`
     (frac = x − trunc x), `w −= trunc(w)`, `+1` when negative, `−size` when ≥ size (size 1 here).
  4. **A failed fit [D]** writes nothing (0x180d212f0 returns false before touching the outputs), so
     the record stays as 0x180d143a0 zero-filled it (all 0x50 bytes) and still goes into the face map.
     The write-back 0x180d1bbb0 only writes a face whose record has `scale.x ≠ 0`, `scale.y ≠ 0` and
     finite U, V and scale components; the zero record fails that, so the face keeps its corner UVs,
     and so does every piece cut from it (0x180d1b050 hands the pieces the same record). Corner choice
     ties: 0x180d22690 keeps the earlier corner only while `score <= best` (best starts at −1), so a
     NaN score takes over.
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

**Phase 3 handle details [D]** (Ghidra 0x180d0e7bb…0x180d0e9d1): in the walk, the rotation target
`next(twin(g))` (0x180cc70b0) and `IntoV(g, C.last)` (0x180cbd9b0) are both taken **before** the
IVAD split of g, so the split does not disturb the rotation. Port: `lib/mesh/bevel-edges-cut.ts`
(Phase 3), `bevel-inset.ts` (Phase 2 and inset placement), `face-uv-fit.ts` (the fit),
`edit-mesh.ts` (SplitEdge / SplitFace / MergeVertices on the face-loop mesh).

**Phase 3 walk [D]:** the exact walk after the first corner, including its stop condition
(`g == S` only), is step 8 of Phase 3 above. It replaces the earlier outline, whose "stops at
a half-edge that is not selected and has no partner" was wrong. Hammer has no step budget. The
port (`bevel-edges-cut.ts`) keeps only a guard of `4 × (half-edges with a face) + 64` steps per walk,
recomputed as the mesh grows: on manifold input every outer step moves to the next outline half-edge
and every inner step to the next half-edge out of v, so a walk visits each half-edge at most twice and
there are at most twice as many half-edges as faced ones. The guard therefore cannot trigger on
valid input; it only keeps non-manifold input (on which Hammer would loop forever) from hanging the
editor.

**Port notes [D]:** MergeVertices' survivor is the collapse core's new vertex handle (EditMesh.merge runs 0x180c9e450 on
the table and `keep` names the new vertex), so vertex numbering after a bevel is Hammer's: dense order, with the freed
handles reused FIFO ("Element numbering" in §2).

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
afterwards. Build 20261112 (Ghidra) address: 0x1808ce0c0; it calls BevelEdges 0x180d0d800 with
`mode 0, segments 1, width, shape 0` and outFaces at stack +0x48 [D].

**CMapMesh::ExtrudeEdges [D]** (0x1809b02f0, build 20261112) `(mesh, edges, dist, width,
outEdges, outFaces2, outFaces, out8)`:
1. For each input edge in order, `IsEdgeOpen` (0x180cce330). At the **first edge that is not
   open** it runs op "ExtrudeEdges": CHammerPolyMesh::ExtrudeEdges(edges, dist, width,
   outFaces or a local), and on success, only when `dist ≠ 0`, the world-align texture init
   0x1808ddfd0(faces, 3, …, align 1, flags 0xf). Then **outEdges and outFaces2 both receive a
   copy of the input edge list** (memcpy of `n·16` bytes from `edges`), out8 = 0, and it returns.
2. If **every** edge is open, it calls CMapMesh::ExtendEdges (0x1809afe50 →
   CHammerPolyMesh::ExtendEdges 0x1808cd430) instead. That op (core 0x180cacd70) adds a face on
   each open edge and returns the new outer edges (outEdges) and the old edges (outFaces2); with
   dist 0 the new vertices stay on the old ones (§4.11b).

**SetupForExtrude, edge tool [D]** (vf69 0x18036c060):
1. `width = gridSize·0.25`; gridSize is 1 when the tool has no view (`this[0x1e] == 0`) or the
   view's +0x138 is −0x10.
2. GetSelectedEdgesByMesh; selection-set vf 0xb8 runs before the loop: it is the clear [D].
   CPolyEdgeSelectionSet's and CPolyVertexSelectionSet's slot 0xb8 are both 0x1800bc190
   (CSelectionSet::RemoveAll, folded): pre-change notify (vf 0x220), per selected element vf 0x300
   and an undo/delta record when recording (+0xb0), count (+8) = 0, both hash maps emptied, bounds
   recomputed (vf 0x2e8, dirty flag +0x89 when they moved by more than 0.01), post-change notify
   (vf 0x228).
3. Per mesh, inside op "SetupForExtrude": CMapMesh::ExtrudeEdges(mesh, edges, 0, width,
   &outEdges, &outFaces2, tool+0x9c[i], tool+0x9f[i]); `SelectEdges(mesh, outEdges, 2)`;
   0x180918aa0(selection, mesh, outFaces2, outEdges).
4. So on the extrude path the selection afterwards is **the input edges**, which keep their
   handles and vertices and now sit in the middle of the strips; the gizmo moves them.

Port: `web/src/lib/mesh/extrude-edges.ts` (`extrudeEdges` = CHammerPolyMesh::ExtrudeEdges, the dist
path included (§4.11f); `extrudeEdgesExtends` reports the all-open case; `extrudeEdgesForDrag(m, edges, grid)` is
SetupForExtrude's per-mesh call with the routing and width = grid·0.25).

### 4.11a ExtrudeVertices / ExtrudeVertex [D] (CMapMesh 0x1809b0640, CHammerPolyMesh 0x1808cee30; build 20261112)

The addresses in this section are build 20261112. In 20261124 the two entry points are 0x10 lower
(0x1809b0630, 0x1808cee20); the helpers were not re-checked in that build.

The vertex tool's drag extrude, `CToolPolyVertexSelection::SetupForExtrude` (vf69 0x180396040),
uses `grid = GetGridSize()`, or 1.0 when the tool has no grid view. In order [D]: it sizes
tool+0x98 / tool+0x9b to the mesh count, saves the selection set's pivot (vf 0x238 returns &set+0xd0, a
Vec3), clears the hover component (tool vf 0x1e0, ClearHoverComponent), **clears the selection**
(set vf 0xb8 = CSelectionSet::RemoveAll 0x1800bc190, §4.11). Then, for each mesh, it marks the mesh
for undo and calls `ExtrudeVertices(mesh, selVerts, 0, grid, &out, &outSrc, &tool+0x9c[i])`. It selects
`out` (0x1809119d0 mode 2) and remaps the stored drag list, replacing `outSrc[k]` with `out[k]`
(0x180910bb0(set, mesh, outSrc, out); it never sees the fourth output). After the loop it restores the
pivot (set vf 0x240). The drag then moves `out`.

`ExtrudeVertices(verts, …, grid, out, outSrc, extra)`:
1. Classify each vertex by its edges (0x180323770 mode 2: every edge round the vertex) and count
   them with `IsEdgeOpen` (0x180cce330). A vertex with **exactly 2** open edges goes to an extend
   list. Any other count (0 inside a closed surface, a non-manifold count) goes to an extrude list.
2. Extend list, inside op "ExtendVertices" (0x180cae4c0 → topology 0x180cad6a0):
   1. For each vertex v, `L(v)` is its one faceless incoming half-edge `a→v` (0x1808b19a0 lists
      the incoming half-edges). If v has no such half-edge, or more than one, v is dropped.
   2. Pairing: for each i in list order, take the first j ≠ i whose v_j is the tail of `L(v_i)`.
      Push the edge of `L(v_i)` and mark i and j used. This collects every open edge whose two
      ends are both in the list.
   3. When edges were collected, call the ExtendEdges core 0x180cab610(edges, 0, 0, out, outSrc):
      - Take each edge's faceless half-edge. Group them into boundary chains: from the first
        remaining one, walk `GetPreviousHalfEdge` back while the previous one is in the set (and
        is not the start), then follow `next` forward.
      - For each chain half-edge p→q, in order: q' = AddVertex(copy of q), or the chain's first
        p' when q is the chain's first p (a closed loop). On the first half-edge only, p' =
        AddVertex(copy of p), created **after** q'. Every copy is pushed to `out`, and its
        source to `outSrc`.
      - `AddFace([p, q, q', p'])` (0x180c8e7c0). The new face's corners at p and q are copied from
        the face across p→q (listener vf 0x38). Corners and face data otherwise as §4.11b.
   4. For each vertex left unused: `a = tail(L)`, `b = head(next(L))` (the open half-edge out of
      v), and `w = AddVertex(copy of v)` (0x180c92610). Then `AddFace([a, v, b, w], 4, 0, 0)`, with no
      face template and no corner copy by 0x180cad6a0. Push w to `out` and v to `outSrc`. The data
      [D] follows from AddFace (topology table): the face row is the stream defaults (the wrapper
      0x180cae4c0 is only an op scope and nothing copies a material index, so the face has material
      index 0). a→v and v→b already exist as free half-edges, so AddFace reuses them and gives each its
      twin's corner: the corner at v becomes the corner at a of the face across a–v, and the corner
      at b becomes the corner at v of the face across v–b. b→w and w→a are new: the corners at w and
      at a are the stream defaults.
3. Extrude list, inside op "ExtrudeVertices": `ExtrudeVertex(v, dist 0, grid)` per vertex, in list
   order. That runs `BevelVertex(v, removeVertex 0, grid)` (0x180c99830, op "BevelVertex"):
   1. `ns = GetVerticesConnectedToVertex(v)` (0x1808b2140; `head(h)`, then `h = next(twin(h))`).
      `f_i = face(FindHalfEdge(v→n_i))` is taken before any change. That face holds n_{i−1}→v→n_i.
   2. For each i, `len = |n_i − v|` (0x180ca9830 on the position stream). If len ≤ 1e‑6, or
      `t = min(grid/len, 1)` is 1, then `s_i = n_i`. Otherwise
      `s_i = SplitEdge(n_i, v, 1 − t)` (0x180c916a0, §4.17), which puts s_i `grid` from v.
   3. For each i, with `prev = i−1` (wrapping, so the first i pairs with the last), call
      `AddEdgeToFace(f_i, s_i, s_prev)` (0x180c8d5e0). That is
      `SplitFace(IntoV(f_i, s_i), IntoV(f_i, s_prev))` (0x180c8ce70). The split is refused when
      f_i is invalid (an open side), when s_i = s_prev, or when an edge s_i–s_prev already exists
      (a triangle with both edges shorter than grid).
   4. SplitFace(hA→A, hB→B) allocates h0 = A→B and h1 = B→A. **The old face keeps h0's side,
      [B, …, A]**, here the corner triangle [s_prev, v, s_i]. The other side, [A, …, B], becomes
      the remainder [s_i, n_i, …, n_{i−1}, s_prev]. That is a new face (0x180c91fa0, which takes
      the old face as its source). Corners [D]: h0 (into s_prev) copies hB's corner and h1 (into
      s_i) copies hA's (OnEdgeAdded with sources hB, hA; topology table), so both pieces keep the
      split face's corner values at s_i and s_prev; the new face copies all face data from the old.
   5. With dist = 0, ExtrudeVertex does not move v. With a non-zero dist it would move v along the
      normalised sum of the face normals round v.
   Each extruded vertex itself is appended to `out` and to `outSrc`. Dragging it raises a pyramid.
4. `out` = extend copies (chains first, then the lone vertices), then the extruded vertices.
   `extra` [D] = 0x180cb8610(mesh, out, n, extra, 0) → 0x180cb7dd0(topology, …):
   **GetFacesConnectedToVertices**. Per vertex, 0x180323100 walks the half-edges h out of it from its
   outgoing half-edge (`h = next(twin(h))`) and collects `face(h)` when it is valid and differs from
   `face(twin(h))` (only the outgoing half-edge's face when that finds none); the faces go through a
   set (0x20-byte nodes in insertion order), so the list is every face round `out`, unique, in
   first-seen order. SetupForExtrude only stores it (tool+0x9c[i]); 0x180910bb0 does not use it. The
   tool's **FinishExtrude** (vf70 0x1803964c0) passes it per mesh to CMapMesh 0x1809b4a60 →
   0x1808ddfd0(faces, channel 3, node bounds (mesh vf 0xa0), identity 0x181dcecd0, align 1, flags
   0xf): the texture init that world-aligns every face touching the moved vertices once the drag
   ends. vf71 0x180396530 clears the per-mesh lists.

Corner and face data [D]: chain quads as §4.11b; lone quads as step 2.4; SplitFace pieces as step
3.4. The neighbours are GetVerticesConnectedToVertex's ring from the vertex's stored outgoing half-edge, which
the half-edge table keeps through every op (§2 "Half-edge state"; SplitEdge sets out(Q) = n1, §4.17).
Port: `web/src/lib/mesh/extrude-vertices.ts` (on `edit-mesh.ts`, the chain quads through
`extend-edges.ts` extendCore, the one shared core). It returns `faces` (the fourth output) for the
caller's FinishExtrude texture init.

### 4.11b ExtendEdges [D] (CMapMesh 0x1809afe50, CHammerPolyMesh 0x1808cd430; build 20261112)

The route CMapMesh::ExtrudeEdges takes when every selected edge is open (§4.11). In 20261124 the two
entry points are 0x10 lower (0x1809afe40, 0x1808cd420).

**Call chain.** CMapMesh::ExtendEdges(mesh, edges, dist, outEdges, outFaces, out7, out8) opens op
"ExtendEdges" and calls CHammerPolyMesh::ExtendEdges (0x1808cd430), which calls the CPolygonMesh
wrapper 0x180cacd70(edges, n, &newEdges, &oldEdges). That runs the topology core
**0x180cab610(edges, n, newEdges, oldEdges, 0, 0)**, the same core ExtendVertices calls with the
last two (vertex) outputs instead (§4.11a).

**Core 0x180cab610 [D]:**
1. Per input edge: its half-edge if that has no face, else its twin if that has no face; an edge
   with faces on both sides adds nothing.
2. Chains: start at the first remaining half-edge; walk `GetPreviousHalfEdge` (0x180cbd530) back
   while the previous one is in the set and is not the start; then collect forward along `next`
   while the half-edge is in the set and is not the chain's first again.
3. Per chain half-edge p→q, in order: `q' = first p'` when q is the chain's first p (a closed loop),
   else `q' = AddVertex(copy of q)` (0x180c92610); on the first half-edge only,
   `p' = AddVertex(copy of p)`, created after q' (later half-edges reuse the previous q' as p').
   `AddFace([p, q, q', p'], 4, no template)` (0x180c8e7c0). The new face's corners at p and at q
   are copied from the corners of the face across p→q (0x180cafdd0 pairs, listener vf 0x38 with
   dst = the new face's corner, src = the old one; disassembly 0x180cac71f…0x180cac7ed).
   Outputs: newEdges += canonical half of `FindHalfEdge(q'→p')` (0x180cba260), oldEdges += the
   canonical half of p→q. The half-edge leaves the set (overwrite with the last entry, count − 1),
   and the outer loop restarts while the set is not empty.
4. **Hand-off and removal [D]** (read in full, Ghidra 0x180cab610…0x180cacd6b, no truncation): the
   chain is collected into a scratch list first (the forward walk only tests membership); its
   half-edges stay in the set and leave it one by one as they are processed, each by a linear search
   of the set and swap-with-last. The carried p' (initially invalid) is set to q' at the end of every
   step, so a later half-edge makes no p' copy and its face is `[p, q, q', previous q']`; "first p"
   and "first p'" are reset per chain. After the chain, if the set is not empty the next chain starts
   at the new set[0], which the swaps have reordered.
5. **Corners of q' and p' [D]**: not copied by the core. q→q' and q'→p' are new half-edges (fresh
   corner rows, stream defaults); p'→p of a later step is the free twin of the previous face's p→p',
   which AddFace reuses and fills with its twin's corner before the core overwrites it with the old
   corner at p. The closing step of a loop is the exception: q→q' (q' = first p') is the free twin of
   the first face's p'→p, so the closing face's corner at q' is the first face's corner at p (copied
   by AddFace, not overwritten). **Face data [D]**: the face stream defaults (topology table, "Stream
   defaults"); CHammerPolyMesh::ExtendEdges then copies only the material index.

**Wrapper 0x180cacd70 [D]:** per output pair, the new face (0x180cb40f0 between the two edges)
gets the old face's corner subdivision byte (0x180d08150), and the old edge's edge-data row
(0x180cc1230 index into the edge stream) is copied to **every edge of the new face**. Both lists are
returned.

**CHammerPolyMesh::ExtendEdges [D]**, per pair i (new edge, old edge):
1. new face = the face of the new edge; old face = the face across the old edge (the side that is
   not the new face). With the old edge oriented along the new face (p→q):
   `o = cross(n_old, normalize(q − p))` (n_old = old face normal, 0x180cc2c40), which points out of
   the old face within its plane.
2. Each new vertex x' with its reference x (p' with p, q' with q; the new edge's vertices are
   swapped when needed to match): `x' = x' − o·dot(x' − x, o) + o·dist`. Shared copies are
   processed once per pair, in order.
3. The new face copies **materialindex** (+0x2fbc) from the old face. No other face data is
   copied; AddFace had no template.
4. 0x180d04e90(old edge, new edge), the subdivision quad fix: returns at once unless the new face has a level
   (the wrapper gave it the old face's) and is a quad; it then rebuilds the quad's displacement from the old face's
   boundary lines (COLLISION_SUBDIV_UV.md §2.9; ported in `subdivision-quad-fix.ts`, run per pair by
   extend-edges.ts).
5. outEdges = newEdges, outFaces = oldEdges.

**SetupForExtrude** (§4.11) passes dist 0 and selects outEdges: **the new outer edges q'–p'**, one
per input edge, in chain order. The gizmo then drags them out of the zero-width faces.

CMapMesh::ExtendEdges [D]: CHammerPolyMesh::ExtendEdges(mesh, edges, dist, outEdges, outOldEdges,
newFaces, oldFaces); only when `dist ≠ 0` it then wraps the new faces' textures from the old ones,
0x1809bad30(mesh, oldFaces, channel 3, newFaces, 1). With dist 0 (SetupForExtrude) the new faces keep
the zero texture parameters until the edge tool's FinishExtrude (vf70 0x18036c530) deals with them.
Port: `web/src/lib/mesh/extend-edges.ts` (on `edit-mesh.ts`): `extendCore` is the one core, used by
`extendEdges` and by `extrude-vertices.ts`.

### 4.11c Wrap face textures [D] (CMapMesh 0x1809bad30; build 20261112)

`0x1809bad30(mesh, refFaces, channel, faces, flags)`; ExtendEdges (dist ≠ 0) and the edge tool's FinishExtrude
0x18036c530 call it as `(…, oldFaces, 3, newFaces, 1)`. It does nothing unless the two lists have the same length.
Port: `lib/mesh/wrap-face-textures.ts` `wrapFaceTextures(m, origin, refFaces, faces, texSize)`, `lib/mesh/wrap-face-uvs.ts`.

1. **CHammerPolyMesh::WrapFaceTextureParameters 0x1808ebe10** (op "WrapFaceTextureParameters"; arguments refFaces,
   channel, faces, node frame from mesh vf 0xa0) [D]. Per channel (3 = every present channel, 0x180ccae10),
   GetMaterialTextureSizes 0x1808c6200, per pair (r, f) in order:
   - a. Read r's U, V and scale. If r and f share an edge (0x180cb0410 → 0x180cb0150: the first half-edge of r, from
     its first, whose twin's face is f), and the channel, positions, material index and texcoords exist, **refit r's
     parameters from r's own corner UVs**:
     - 0x180ccb3f0(edge, r) gives r's half-edge a→b (0x180ccb7f0: tail, head).
     - Walk h = next(a→b) (0x180cc73e0) until h is the half-edge into a. The candidate is the head c of each h, scored
       0x180d21a10(a, b, c) = `(1 − |cos∠(a−b, c−b)|)·|a−b|²·|c−b|²` (the second argument is the corner). Strictly
       greater wins, starting from 0.
     - If there is a c, fit 0x180d212f0(tri (a, b, c), their UVs, texSize[materialIndex(r)]) into U, V, scale. With
       size (W, H): `U = gU/|gU|`, `scale.x = 1/(|gU|·W)`, `U.w = frac(frac(u_a) − frac(dot(a, U)·|gU|))` wrapped
       into [0,1), times W, minus W when ≥ W. Likewise V. A failed fit (0x180d1de50) keeps the stored values.
     - Only f is written; r keeps its stored parameters.
   - b. **Planes** 0x1808d9530(face, edge, frame) for r and for f:
     - s→e is the shared edge in that face's direction (0x180ccb3f0); positions are frame-transformed (0x180ccb060).
     - C is the face vertex farthest from the line s–e (0x180bf6520: `t = (d·p − d·s)/|d|²`, 0 when |d|² < 1e-5;
       returns the distance). Strictly greater wins, starting from 0; with none, C = s.
     - `n = normalize(normalize(e−s) × normalize(C−s))` (normalized again by 0x18009f970), `d = n·s`.
     - Without a shared edge: 0x1808daa00 (the closest edge pair with |cos| ≥ 0.95, then 0x1808d9530 on those edges);
       if that fails, the face planes 0x180cc2c40. Not ported: the port uses the face planes.
   - c. **0x180ae5020(planeR, planeF, &U, &V, &scale, debug = null):**
     - `axis = normalize(nR × nF)`.
     - The hinge point x solves `nR·x = dR`, `nF·x = dF`, `axis·x = 0` (0x180c010b0, three-plane intersection). It
       fails when `|det| < 1.1920929e-07`, which leaves U, V and scale unchanged (U.w comes back as `(su·U.w)/su`).
     - Otherwise both normals are made perpendicular to the axis and normalized; `cos = clamp(dot, −1, 1)`,
       `angle = acos(cos)·57.295776`, and **`angle = 180 − angle` when cos < 0** (0x180ae5537).
     - U and V turn by that angle about the axis: 0x180c01380, right-handed (rows `x²k+c, xyk−zs, xzk+ys`, …).
     - `U.w' = ((U·x + su·U.w)/su − U'·x/su)·su / su`, likewise V, so x keeps its texel coordinate. Scale is kept. A
       zero scale gives NaN offsets.
   - d. Write f's U, V and scale. At the end the faces are marked dirty (0x180cc7ec0 → 0x180ccfa80).
2. **flags & 1** [D], in this order:
   - **0x1808c1e90(faces, channel, frame, GetDefaultTextureScale 0x18097c320):** per channel, every corner of the faces
     gets `u = (dot(p, U.xyz)/su + U.w)/W`, `v = (dot(p, V.xyz)/sv + V.w)/H`. p is the frame-transformed position. A
     scale component that is 0 or not finite takes the default. W and H come from GetMaterialTextureSizes, raised to
     1 when ≤ 1. A non-finite u or v writes (0, 0).
   - **0x1808c7d50(faces):** subdivision UVs (0x1808c7020 per corner).
   - **Per channel**, on its texcoord stream:
     - per pair: **FUN_1808eb3f0(shared edge, anchor = r)**;
     - then over 0x180cb40a0(faces) → 0x180cb3e30, the edges **both of whose sides are in `faces`** (count 2 in
       0x180cb8da0). For each: the two vertices (0x180ccb3d0) and the two faces (GetFacesConnectedToEdge 0x180cc3bd0:
       `face(h)`, `face(twin)`). If the two faces' corner UVs at the first vertex satisfy `|Δ|² < 5.9604645e-08`, or
       failing that at the second vertex, call FUN_1808eb3f0(edge, no anchor).
3. **FUN_1808eb3f0(edge, anchor, stream)** [D]:
   - A, B = the faces of the canonical half and its twin; when anchor = B they swap, so the anchor is A.
   - aX/aY, bX/bY = corners via 0x180cb5ba0 → 0x180cafdd0(face, v).
   - `d = mid(aX,aY) − mid(bX,bY)`, each component `(int)(x ± 0.5)`; all of B's corners move by d (0x1808b9dc0).
   - Anchored: `bX = aX`, `bY = aY`, and only B is flagged 0x10. Unanchored: as AverageEdgeUVs
     (COLLISION_SUBDIV_UV.md §3.4).

Helpers named in this pass: 0x180cb0410 / 0x180cb0150 edge shared by two faces; 0x180ccb3f0 half-edge of an edge in a
given face → (tail, head); 0x180ccb7f0 (tail, head) of a half-edge; 0x180ccb3d0 vertices of an edge; 0x180cb5ba0 corner
of a face at a vertex; 0x180cc1130 corner (face-vertex) row (+0x44), −1 when invalid; 0x180cc11b0 vertex-data row;
0x180ccb060 world position of a vertex; 0x180bf6520 point-to-line distance; 0x180c010b0 three-plane intersection;
0x180c01380 rotation matrix about an axis, in degrees; 0x18009f970 normalize in place; 0x180cb3e30 edges with count 2
over a face list; 0x18097c320 returns settings +0x150, the default texture scale; 0x18097c300 returns `C / that` (the
fallback texture size).

No shared edge (no refit then): 0x1808daa00(meshR, r, frame, meshF, f, frame, &edgeR, &edgeF) [D] takes every
half-edge of r (loop order, 0x1800bf220) against every half-edge of f, world endpoints by 0x1808d8de0; a pair whose
unit directions have |dot| >= 0.95 gets the lines' closest points from 0x180bf6800, whose outputs are used even when it
reports the parallel case (|den| < 1e-6: s = midpoint of [c, c + (d1·d2)/|d1|²] clamped to [0, 1], c = (q0−p0)·d1/|d1|²,
the second point the projection of the first); the smallest squared distance between them wins (strictly less, from
FLT_MAX), and both planes come from 0x1808d9530 with each face's edge of the pair. No pair → face planes (0x180cc2c40).
Port: `closestLines` in closest-lines.ts, the planes in wrap-planes.ts.

All of the wrap is float32 in Hammer and in the port, checked bit for bit against 120 cases run through 0x180ae5020 and
0x180c01380 in the dll (`tools/re/meshutils/mesh_float_emu.py`, `mesh-float-vectors.test.ts`). A reference with a texture
scale of 0 (a new face's zero-filled data) makes Hammer store NaN offsets (0/0; the callers 0x1808ebe10 and 0x180a6d300
don't guard), which its next UV write 0x1808c1e90 turns into (0, 0). The port stores zero parameters instead: the same
UVs, no NaN in the document (`wrap-zero-scale.test.ts`).

The edge-pass A is the face of the edge's canonical (lower-handle) half and B its twin's (GetFacesConnectedToEdge,
from the half-edge table); a pair without a shared edge is skipped in the weld: Hammer passes the invalid edge on and
its corner lookups resolve to row −1 (0x180cb5ba0 → 0x180cc1130 returns 0xffffffff), reading and writing outside the
UV stream [D]. Port notes [D] (2026-12-11, were [I]): the vertex order of 0x180cc3290 is the head of each half-edge
from the face's first (loop[1] … loop[0], §4.21's reading of 0x180cc3290 / 0x180cc3780), which the farthest-vertex scan
walks; the fit's frame is inverted by 0x180c00210 (Gauss-Jordan, partial pivoting, a pivot must exceed 1e-6, else the
fit fails and 0x180d1de50 returns 0), ported in float as `uv-gradients.ts` and used by the wrap fit and `face-uv-fit.ts`; texSize is GetMaterialTextureSizes as ported in `viewport/material-texture.ts` textureSize (settled
2026-12-04: per side the world mapping size / DefaultTextureScale; the world size is the material's
WorldMappingWidth / Height (CMaterial2 vf 0xb0, materialsystem2 0x18000b700), else trunc(scale · the colour
texture's size, vf 0xa8 0x18000b660 with the default int(128 / scale)), below 1 max(1, int(128 / scale));
an empty material slot gives max(1, int(128 / scale)) undivided, 1024 in CS2); Hammer runs each stage over all channels before the next, the port runs
per channel (the channels are independent).

### 4.11d ExtrudeAlongEdges [D] (Alt+X; handler 0x180374260, core 0x180373eb0; build 20261112)

**Handler** (CToolPolyEdgeSelection, needs the active document's mesh context):
1. Loops = 0x180914900 over the edge selection (tool+0x4b0) [D]: GetSelectedEdgesByMesh 0x180917a70 (meshes in order
   of first appearance in the selection, edges in selection order), then per mesh 0x180cb0da0 → 0x180cb04b0 groups the
   edges into connected sets: a pending list starts as the selection, each set takes pending[0] (swap-remove), then
   for every edge in the set, the edges round its tail and then its head vertex (0x180323770) still pending are
   appended and swap-removed. Each set becomes a 0x58-byte loop record {mesh, ordered half-edges (ClassifyEdgeChain
   0x180c9c830), type +0x50, node frame (0x1808f3790)}.
2. Fewer than 2 loops → status bar (0x18089c2e0, level 3) "Must have two edge loops selected. First loop is the path,
   second is the profile." Any loop of type ≠ 2 (open) / 3 (closed) → "All connected edges must form list or loop".
   Any loop after the first with an edge that is not open (0x1809146d0: IsEdgeOpen on every edge) → "The profile edge
   loop(s) must only contain open edges." No undo entry on failure.
3. UndoRecordStateWithDesc "Extrude Along Edges". A NEW CMapMesh is created (mapnodefactory, the document's type id
   doc+0x80+0x58), its streams initialised (0x1808b5eb0), SetSmoothingAngle(node+0x3bb0, 1) (0x180cdc9c0).
4. Core 0x180373eb0(new mesh, loops[0] = path, loops[1..], count − 1, mode = tool+0x4a8, &faces).
5. Texture init: CMapMesh 0x1809b4a60(faces, channel 3, align 1, flags 0xf) → 0x1808ddfd0
   InitializeFaceTextureParameters (node frame, identity): world alignment on every channel (§6).
6. 0x1808794d0 adds the node to the world; undo records its creation (0x18086e270). The edge selection is cleared (set
   vf 0xb8 RemoveAll); nothing new is selected.
7. If tool+0x4ac ("Delete Profile Object") is set: each distinct mesh of loops[1..] is deleted (0x180880d80 →
   0x18088efb0(doc, node, 3)), the path's mesh too when it holds a profile.

UI (CQToolEdgeSelectionUI 0x18027c2c0, synced by 0x18027e790): group "Extrude Along Edges", radios "Absolute"
(tool+0x4a8 = 0, tooltip "Extrudes the profile shape along the path from the current location of the profile shape.")
and "Object Local" (= 1, "…using the local space of the object, such that the origin of the object will be placed on
the path."), checkbox "Delete Profile Object" (tool+0x4ac). Both start at 0 (CreateTools 0x18033852b).

**Chain order** [D] (0x180c9b450, points 0x180916c40): each edge's first half is its faceless half when it is open
(0x180cc44a0 otherwise keeps the canonical half). Closed (3): walked from the first edge's first half, points start at
its tail. Open (2): the walk turns at both ends; output starts at the last turn-around that is not on the first edge,
so the chain runs in the first half's direction, but towards the first edge when that edge's tail is a chain end. One
edge: [tail, head] of the canonical half (0x180ccb7f0). A closed loop is turned over before it is returned (twins, last
first; same start point) when the faces across its halves are fewer than the faces on them, no face counting as one
(two sets of face handles, 0x180c9bbf0 on); Split, Extrude Along Edges and Radial Align read that order. Points: open → edges + 1, closed → one per edge. Path points
are world (node frame, vf 0xa0); Absolute profile points world, Object Local profile points object-local (identity).

**Path frames** 0x180371340 [D]: up₀ = +z. Per point i: t = outgoing segment direction (last point of an open path:
incoming; closed: towards point 0) (0x180371000).
- i = 0: up = normalize(up − t·(up·t)) (|·| < FLT_EPSILON → perpendicular 0x180bfcec0); bisector b = t, or
  normalize(normalize(p0 − p[N−1]) + t) when closed.
- i > 0: s = normalize(p[i] − p[i−1]); b = normalize(s + t); c = clamp(t·s); if |c| ≤ 0.999, up is rotated by the
  quaternion about normalize(s × t) by acos(c) (0x180c042c0) and renormalised.
- Miter frame A[i] = columns (b, normalize(up × b), normalize(b × that), p[i]); tangent frame B[i] = (t, s′ =
  normalize(up × t), normalize(t × s′), p[i]).

**Profile placement**:
- Absolute 0x180371ff0: Newell plane (0x180bfb320: n /(|n|+FLT_EPSILON), d = −n·centroid). c = centroid projected on
  the plane. For each path segment k (a = p[k], b = p[k+1 mod N]): da, db = signed distances; u = −da/(db − da) if
  |da − db| ≥ 0.001, else 0 if |da| ≤ 0.001, else skip; the crossing nearest c (distance measured at clamp(u, 0, 1))
  wins: frame = B[k] with origin a + (b − a)·u (unclamped), flip = n·normalize(b − a) < 0. No crossing: identity frame
  at c, no flip. local = frameᵀ·(p − origin).
- Object Local 0x180372b20: Newell n, dominant axis (ties to the later axis); canonical sign x: n.x ≥ 0, y: n.y ≥ 0,
  z: n.z ≤ 0 (flip = it was negated); r = (0,1,0) for x else (−1,0,0); b1 = normalize(n × r), b2 = normalize(b1 × n);
  local = (p·n, p·b2, p·b1), no translation.

**Sweep** 0x1803733f0 (per profile, N ≥ 2 and K ≥ 2 points): N rings of K vertices (AddVertices 0x180c91f20 per ring,
all rings first); vertex (i, j) = q = B[i]·local[j], moved along t_i onto the plane through p[i] with normal
normalize(A[i].x): q − t·((q − p[i])·n̂)/(t·n̂), or q when |t·n̂| < FLT_EPSILON. Faces: for k < (N closed ? N : N − 1),
for j < (K closed ? K : K − 1): AddFace (0x180c8f8b0 → 0x180c8e7c0, no template: face data defaults, default corners)
[R[a][j], R[a][j+1 mod K], R[b][j+1 mod K], R[b][j]], a = k, b = k+1 mod N, swapped when flip; a refused face is
skipped. Faces collect per profile edge j; the core gives strip j the material of the face on profile edge j
(0x180916ad0: 0x180cc28d0 face, 0x1808d9490 material → AssignMaterialToFaces 0x1808bb5a0) and appends the strips, in
order, to the output list.

Port: `web/src/lib/mesh/extrude-along-edges.ts` (+ `extrude-along-frames.ts`, `edge-chain-loops.ts`). The edges round
a vertex in grouping are GetEdgesConnectedToVertex's ring order and an edge's first half its canonical (lower-handle)
half, both from the half-edge table; the new mesh is built AddVertices + AddFace per strip face on a fresh table (each
face reads from its last vertex). Object Local reads the object-local positions: the display vertices with the node's angles and
scales undone (`fromDisplay`, the inverse of the loader's `toDisplay`; the loader keeps both on the mesh node). The new
node is placed at the world origin, as Hammer does (no transform on it).

Command port: `features/mesh/edge-extrude-commands.ts` (`extrudeAlongOptions` holds Profile Origin and Delete
Profile Object; errors go to the session log, the browser's status-bar prompt). The new node's smoothing
angle: the handler hands the node's +0x3bb0 (0x1809b3c00) to the polygon mesh (0x180cdc9c0); a new node has
the CMapMeshBase constructor's 40.0 (0x1808ff430 writes it), which is the port's default when a mesh has no
`smoothingAngle` [D].

### 4.11e FinishExtrude: the end of a Shift-drag extrude [D] (build 20261112)

The mesh tools' slot 70 runs when the extrude drag ends, on what SetupForExtrude (slot 69) kept per
mesh; slot 71 clears those lists. Every branch ends in the world-align texture init **0x1809b4a60(mesh,
faces, channel 3, align 1, flags 0xf)**: the node frame (mesh vf 0xa0), then 0x1808ddfd0, which builds
`CInitializeUsingComputeTextureAxes {vtbl 0x18176a148, alignMode, flags, matrix = arg (identity
0x181dcecd0)}` on the stack and calls InitializeFaceTextureParameters 0x1808de040 (§6). With flags 0xf:
world axes from the tables, offsets 0 (flag 4, and the flag-2 offset from the identity's zero
translation), default scale (flag 8), on every present channel; these are Align World's parameters.

- **Face tool** vf70 0x1803814b0, lists tool+0x568 (the side faces: CMapMesh::ExtrudeFaces' fifth argument,
  which CHammerPolyMesh::ExtrudeFaces 0x1808ce7e0 fills with BevelFaces' new faces; the same list it
  world-aligns itself when dist ≠ 0) and tool+0x580 (per side face its base edge: 0x180cbca00 across the side from
  the edge it shares with its cap, 0x180cb0410): it removes entries whose face handle is no longer valid (both
  lists, from the back), runs 0x180d04e90(0x180cbca00(side, base edge), base edge) per pair (the subdivision quad
  fix, COLLISION_SUBDIV_UV.md §2.9), then **world-aligns the side faces**.
- **Vertex tool** vf70 0x1803964c0: **world-aligns tool+0x9c[i]**, ExtrudeVertices' fourth output (the
  faces round the returned vertices, §4.11a).
- **Edge tool** vf70 0x18036c530, lists tool+0x9c (CMapMesh::ExtrudeEdges' seventh argument) and tool+0x9f
  (eighth). On the ExtendEdges route those are ExtendEdges' newFaces and oldFaces (0x1809b02f0 forwards
  them, §4.11b), so the counts match: per pair 0x180cb0410 (shared edge) / 0x180cbca00 / 0x180d04e90, then
  **0x1809bad30(mesh, oldFaces, 3, newFaces, 1)** (§4.11c): the new faces' textures wrapped from the faces
  they were extended from. On the extrude route tool+0x9c holds BevelEdges' mode-0 outFaces (the faces of
  the strip half-edges, 0x180d026c0) and tool+0x9f is empty, so the counts differ and the strip faces are
  **world-aligned**.

Port: `features/viewport/comp-extrude.ts` (`extrudeForDrag` keeps the lists and returns `finish`, which
`CompGizmo.tsx` calls on mouse up in the drag's undo chain), `lib/mesh/texture-init.ts`
(`worldAlignFaces`), `lib/mesh/wrap-face-textures.ts`; the quad fix 0x180d04e90 in both FinishExtrudes:
`lib/mesh/subdivision-quad-fix.ts` (`sideBaseEdges` at SetupForExtrude, `finishSideFaces`, `finishExtendedFaces`).

### 4.11f ToolEdgeSelection/Extrude (X) [D] (handler 0x18036e2b0; build 20261112)

1. Returns when the edge selection is empty: selection-set vf 0xd8 is IsEmpty (0x1800ba420:
   `count (+8) == 0`).
2. `g = GetGridSize()`, 1 when the tool has no view (`this[0x1e] == 0` or its +0x138 is −0x10).
3. UndoRecordStateWithDesc "Extrude edges"; GetSelectedEdgesByMesh; per mesh CUndoManager_MarkElement and
   **CMapMesh::ExtrudeEdges2 0x1809b1020(mesh, edges, dist g, width g·0.25, outFaces null)**: op
   "ExtrudeEdges" → CHammerPolyMesh::ExtrudeEdges 0x1808ce0c0 directly (no IsEdgeOpen routing, so open
   edges are bevelled too), then for dist ≠ 0 the texture init 0x1808ddfd0(outFaces, 3, node frame,
   identity, 1, 0xf) on BevelEdges' mode-0 outFaces.
4. Tool vf 0x178 (refresh). The selection is not changed: the input edges keep their handles through the
   bevel (§4.11), so they stay selected, now pulled out by g.

**CHammerPolyMesh::ExtrudeEdges dist path [D]** (0x1808ce0c0): after BevelEdges, `GetVerticesOfEdges(edges)`;
for every vertex first (all normals before any move): the edges round it (0x180323770) that are in the input
list, each adding the normals (0x180cc2c40) of its faces on both sides (GetFacesConnectedToEdge, an invalid
side skipped); normalized (`|n| < 1e-17` → 0); then each vertex moves `+= n·dist` in the position stream.

Port: `lib/mesh/extrude-edges.ts` (`extrudeEdges(m, edges, width, dist)` returns `faces`; the strip
half-edge list comes from `bevel-edges-cut.ts`), `features/mesh/edge-extrude-commands.ts` (registered from
`mesh-commands.ts`); the port re-keys the selected edges to their new edge indices.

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
   result, only when ConnectEdges connected at least one pair (§4.33).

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
- **mode 1**: 0x1802e1350, and the rest of the tool (plane, picking, snapping, apply, render): docs/re/CLIPPER.md.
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
   [D 2026-12-23, 20261112 addresses] The vertex list of 0x1800bf5a0 starts at the **head** of the first half-edge
   (a PolyMesh loop starts at its tail), so the corner order, and with it the order of the new vertices, is
   `loop[1] … loop[n−1], loop[0]`. A crossing is reused (0x180d708b0) only when SplitEdge refuses: the first crossing
   so far with an edge to both ends; with none there is no crossing. The first key is stored as 0. V_qsort is the
   CRT's qsort (a selection sort up to 8 elements), not stable. Everything is float, summed y, z, x (d_i, keys) or
   z, y, x (`dot(fn, n)`); the SplitEdge blends are `(b − a)·u + a` per component (0x180ccd200, 0x180ccd850). The new
   cut edge's row is copied from the edge into crossing k+1, then from the edge into crossing k (0x180ce1340), so it
   keeps the latter's flags. Port: `clip-plane.ts`, `cut-check.ts` (0x180cce8d0), on a FullEditMesh.
4. **Split** (0x180d6fc20), for consecutive crossings (k, k+1):
   1. find the face of the working list containing both (0x180cb4b80);
   2. if 0x180cce8c0 allows, `SplitFaceBetweenVertices` (0x180c8d5d0) cuts it. The other face
      of the new edge (GetFacesConnectedToEdge) is appended to the list. The face that was split
      is flagged keep and the appended face remove [D] (2026-12-11, was [I]): SplitFace 0x180c8ce70 gives
      the old face h0 = k→k+1 (CUT_TOOL.md §2.2); k→k+1 runs along +L = n × fn, so the old face's interior
      (left of h0 about fn) lies along fn × L = n − (fn·n)·fn, the kept side d > 0; the new face is the d < 0 side.
      Port: `clip-plane.ts` clipFace (`em.splitFace(g, a, b)`, half-edge-split.ts's SplitFace convention);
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

**FindEdgeLoops(selected, out)** 0x1808cfe20 [D] (20261124, 2026-12-06; port `lib/mesh/edge-loops-find.ts`).
It keeps a visited tree keyed by edge (its nodes are read back in insertion order) and an output list:
1. Group the selection into chains (0x180cb0d90). Every edge of a chain that 0x180c9c820 classifies as 3
   is marked visited (not output).

   **Chain classifier [D]** 0x180c9c820 → 0x180c9b440(edges, n, &ordered). Starting from each
   edge in turn, it walks successors inside the set (0x180caefe0) until it returns to the
   start, counting steps, and outputs the edges in walk order. Codes:

   | code | condition |
   |---|---|
   | 0 | empty |
   | 2 | n < 2; or the first start's walk took 2n steps (both sides: an open chain) |
   | 3 | the walk took n steps, never through the start edge's twin: a closed loop |
   | 4 | as 2, but at some step h whose successor s is not twin(h), the successor of twin(s) was not twin(h): the walk is not reversible there, so a vertex has more than two set edges (a branch) [D 2026-12-11, 0x180c9b450 build 20261112, bVar3; was [I]] |
   | 1 | anything else |

   When a walk is ≤ 2 steps long, the next start is tried; with none left the code is 0 (so separate single edges
   give 0). [D] (20261124, 2026-12-06; port `classifyEdgeChain` in `lib/mesh/edge-loops-find.ts`): only start 0's
   walk can give 2, 3 or 4; a walk of > 2 steps from a later start gives 1. Each edge's first half is its faceless
   half when open, else the full edge; the set holds both halves of every edge. The successor 0x180caefe0(h) is the
   first outgoing half round head(h), from next(h) on (next(twin)), that is in the set: a dead end gives twin(h).
   The walk notes passing twin(start) (no code 3) and, for a step that is not a dead end, whether
   successor(twin(next)) ≠ twin(cur) (code 4 instead of 2).
2. Every selected edge e not yet visited, in order, gets
   - FindEdgeLoop(e, -1) if e is not open,
   - otherwise the open-boundary walk 0x180cbc240 (the edge's faceless half 0x180cc42f0, then next until back at
     it, as full edges).

   A result with > 1 edges goes through **TrimEdgeLoopToSelection** 0x1808d2010(mesh, loop, selected, out = loop).
   It is appended to the output only when that returns false (trimmed); its edges (trimmed or not) are visited.
3. The selected edges not visited, then every visited edge, are grouped into chains again; a chain holding a
   visited edge is skipped. The rest fall back to a face boundary: for a 1-edge chain, of its two faces
   (GetFacesConnectedToEdge) the second when the first has fewer edges (face valence 0x180ca3ae0 → 0x1808c66f0,
   0 for none), else the first; for longer chains, the face the first edge shares with the second (0x180cb40a0 →
   0x180cb40e0: face of A's half, else of its twin, that B also has), which every later edge must also share with
   the first, else none. No face: skipped. That face's edges (0x1800bf220), rotated to start at the chain's first
   edge, go through 0x1808d2010 the same way (output when trimmed, visited either way).
4. With any output, the result is the output without repeats, in order. With none, it is every visited edge
   (closed chains, rejected loops, face fallbacks): so a lone selected edge gives its whole loop.

**TrimEdgeLoopToSelection** 0x1808d2010 [D]: I = the selected edges in the loop, in selection order. If I
classifies (0x180c9c820) as 2, 3 or 4 (one piece: a single edge, an open chain, the closed loop, a branch), out =
loop and it returns **true** (rejected). Otherwise (0 or 1: several pieces) the loop is classified: 2 (open) → the
span from the first to the last loop index in I; 3 (closed) → the loop without one run of unselected edges between
selected ones; anything else → empty. Returns false. The run (ConVar `hammer_use_minimum_element_count_for_loop`,
default 0): the one with the largest sum of edge lengths (0x1808d8b50: the distance between the two vertices). The
sum starts with loop[0]'s length; each edge's length is added before it is tested, so a selected edge counts
towards the run it ends; it resets only when a run ends (a selected edge right after another keeps it running); the
run after the last selected edge adds loop[0]'s length again; a tie keeps the earlier run. With the ConVar on, the
run with the most edges.
4. Edge "SelectLoop" (set vf42 0x1809194a0) selects the result with the requested mode (SELECTION.md §3.6: arg 0
   every mesh, arg 1 only the last edge's mesh, filtered to FindEdgeLoops([last edge])). Vertex
   SelectLoop 0x1809114c0 turns selected vertex pairs into their connecting edges (0x180cb0440),
   runs FindEdgeLoops, and selects the loops' vertices.
5. **Face SelectLoop** 0x180921f20, per mesh [D]:
   1. The selected faces are a list; the first selected is taken out of it, then the next one left. An odd-sided face is
      skipped. Its edge whose neighbour is in the list, the earliest selected one winning, gives the strip direction;
      with no such neighbour, the edge whose ring (step 2) holds the earliest selected face still listed. No edge
      either way: the face adds nothing, so a **lone** selected face has no loop. The ring, trimmed (step 3), is
      collected and its faces leave the list.
   2. **Ring walk [D]** 0x18091de70(mesh, faceA, edge, out), from faceA across `edge`:
      1. take the face on the other side (GetFacesConnectedToEdge);
      2. step to the edge **opposite** the entry edge in that face (0x180cbc9f0 →
         0x180cbd040(h, -1), the face counterpart of the loop step);
      3. repeat, in both directions from the start, until an open edge or the start face
         comes back.
   3. **Trim to the selection [D]** (0x1808d2b50(mesh, ring, selected, out)). It is skipped
      when the selected faces in the ring form one island (FindFaceIslands == 1) or the **ring** has
      fewer than 2 faces; the whole ring is then returned and the call returns true (false when trimmed).
      The closed-ring branch is chosen by the ConVar `hammer_use_minimum_element_count_for_loop` (default 0,
      registered at 0x180053529; set: drop the run with the most faces instead). A selected face right after
      another keeps the distance sum running [D].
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
   5. Trimmed rings are selected with the requested mode; the untrimmed ones only when no ring was trimmed (0x180922b60).
   Port: `faceSelectLoop` in `lib/mesh/face-ring-between.ts`.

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

**Fast Texture apply [D outline]** (0x180331d00, op "FastTextureTool"; the whole tool is docs/re/FAST_TEXTURE.md):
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
   same in disassembly). A port must keep W. The constant cancels in Finish's remap of the UV
   bounds (§9 item 3) [D].

**Align [D]** (0x180d30200(n, uvs, pinA, pinB, axis); only when axis ≠ 0 and both pins are
valid). With `d = uv[B] - uv[A]`, `L = |d|`, `c = d.x/L`, `s = d.y/L`, and A moved to the
origin:
- axis 1: `uv' = (x·c + y·s, y·c − x·s)`, putting A→B along +U;
- axis 2: `uv' = (x·s − y·c, x·c + y·s)`, putting A→B along +V.

**Finish (0x1803315d0).**
- With pins valid, align by axis.
- In UseExisting with +0x178 = 1, rotate 90° with 0x180d3a160: `(u,v) → (−v, u)`.
- Then remap the UV bounds [D, re-read 2026-12-04]. `+0x17c == 1, +0x180 == 0`: `(u − min)/w + off`
  with the material's world mapping size (FUN_1809eaf30 / FUN_1809eae00) and offset +0x158/+0x15c;
  `+0x17c == 1` otherwise: the bounds (0x180d320a0) fitted to size +0x184 at the offset; any other +0x17c:
  FUN_180d37f00(bounds → rect, mode, aspect). Then FUN_180d36690 with the flip flags +0x170 / +0x171.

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

A half-edge's corner is the corner at its **head** vertex [D] (0x180cafdd0 returns the half-edge of a face whose head is the vertex; ExtendEdges' corner copies go through it, §4.11b). It is also the only reading under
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

### 4.18 CToolFaceBevel, the Face Bevel tool [D] (toolfacebevel.cpp; build 20261112 addresses)

Tool 21, context ToolFaceBevel, vtable 0x181e36598. The parameter element (CToolFaceBevelState,
vtable 0x181e367a8, undo-marked as tool+0x128) holds:

| field | meaning |
|---|---|
| +0x138 | extrude |
| +0x13c | grid: the grid size at activation, or 1.0 with no document; the grid-change signal (0x18032b6e0) updates it and redraws the panel |
| +0x140 | inset |
| +0x144 | Each Face; kept across activations |

The records are at +0x188, with the count at +0x180. The selected faces by mesh are at +0x148/+0x160.
The panel (CQToolFaceBevelUI) is at +0x178.

**Entering.** ToolFaceSelection/FaceBevelTool (Ctrl+F, and the face panel's "Bevel Faces") runs
0x18038b590:
1. it calls vf 0xd0 on the previous remembered tool;
2. it remembers the current tool and mode (manager +0x68 / +0x6c);
3. it calls `SetActiveTool(21, mode, 0, 0)`.

SetActiveTool 0x18033a210 then runs these slots:
- **vf12 CanActivate (0x18032aa30).** It vetoes with "Bevel: No faces selected, one or more faces
  must be selected to bevel." (0x18089c2e0, level 4) when the face selection is empty (set vf 0xd8).
- **vf22 PreActivate (0x18032ac20)**, unless forced. It records undo "Activate Bevel Tool" with
  the tool manager (+0x50) marked, clears the face lists, sets `extrude = inset = 0`, and sets
  `grid = GetGridSize()`.
- **vf21 Activate (0x18032aac0).** It calls 0x18032bda0, refreshes the panel, calls selection-set
  vf 0xb8, and connects the grid-change and snapping-change signals. 0x18032bda0 runs
  `GetSelectedFacesByMesh`, then builds one 0x6ad0-byte record per mesh (0x18032c500), then runs
  the preview (0x18032c1a0 with 0).

**Records (0x18032c500).** Each record holds:
- `[0]` the mesh, hidden while the tool runs (vf 0x608(0));
- `+0x18` a snapshot of its polymesh;
- `[1]` a clone of the mesh with the unselected faces removed ("RemoveUnmodifiedFaces"), snapshotted
  at +0x3558;
- `[2]` a clone of the mesh with the selected faces removed ("RemoveModifiedFaces");
- `+0x6a98` the face list;
- `+0x6ab0` the caps;
- `+0x6ac8` the length of the selected faces' bounds size (64 until it is set; no reader found).

**Update (0x18032c1a0(tool, commit)).** For each record:
1. Restore the polymesh: the preview clone `[1]` from +0x3558, or, when committing, the real mesh
   from +0x18 (undo-marked).
2. Run `UpdateBevelParameters` (0x18032cdd0, op "UpdateBevelParameters"). It does nothing when
   extrude and inset are both 0. Otherwise it runs `ExtrudeFaces(faces, extrude, inset, caps, sides)`
   once, or, with Each Face, once per face in list order with the caps and sides collected. The caps
   are stored at +0x6ab0.
3. If extrude ≠ 0 or inset ≠ 0, run `InitializeFaceTextureParameters(sides, channel 3, frame, frame,
   align 1, flags 0xf)` (0x1808ddfd0, world alignment on every channel). The node's frame (vf 0xa0) goes in twice
   (0x18032c2be / 0x18032c2c6); every other caller but the hotspot pass 0x1809b4b50 gives the identity as the matrix.
   So the offsets are the node's translation modulo the material's world mapping size (HOTSPOT.md, 0x1808c8570).

**Bindings** (handlers from tools/re/out/b_old.json; slot 0x40 = phase 0, 0xc0 = phase 2 drag-move,
0x180 = phase 5, 0x1c0 = phase 6):

| command | key | handler | effect |
|---|---|---|---|
| AdjustExtrude / AdjustInset | F / V | press 0x18032b880 (arg 1 / 2), drag 0x18032b730, end 0x1802d01a0; capture_flags 1, small_drag 1 | the mouse slider below |
| ToggleEachFace | X | 0x18032bc40 | flip +0x144, set the checkbox (signals blocked), update; no undo record |
| Finish | Enter, NumEnter, LMouse | 0x1802cf2e0 (shared with ToolBevel/Bridge/Thicken) | `SetActiveTool(previous tool, previous mode, 0, 1)` |
| Apply | Space | 0x1802cf2e0 | same as Finish |
| Cancel | Esc | 0x18032bc00 | free the records (0x18032c0c0), then the same SetActiveTool |
| ToggleSnapping | Ctrl (TOGGLE_SNAPPING_KEY) | 0x18032b710 on press and on end | redraw the panel |

**Mouse slider.** `R = panel+0x60 (16) × grid` (+0x13c).
- **Press (0x18032b880).**
  1. It takes the first view whose vf 0x18 returns true.
  2. It records undo "Adjust Extrude" / "Adjust Inset" with +0x128 marked.
  3. `t = (R + value) / 2R`.
  4. It reads `x` from the view's cursor (vf 0x50) and `W` from the view's +0x3c (vf 0x30): the view's
     width [D] (0x181422410 returns +0x3c / +0x40 as width / height; the 2D pan 0x180171330 bounds the
     screen with them).
  5. `span = clamp(W/2, 100, 400)`.
  6. If `span ≤ W`: `min = x - t·span`, `max = x + (1-t)·span`.
     - If `min < 16`, then `min = 16` and `max = span`.
     - Else, if `max > W - 16`, then `max = W - 16` and `min = max - span`.
  7. If `span > W`: the span is centred on `W/2`.
  8. The cursor moves to `round(min + t·(max-min))` (QCursor::setPos) when that is at least 1 px away.
- **Drag-move (0x18032b730).**
  1. `t = clamp((x - min)/(max - min), 0, 1)`.
  2. `value = lerp(-R, R, t)` (0x18032b670), snapped while vf54 says so.
  3. On a change it updates the preview.
  4. It redraws the panel.
- **The first move.** Phase 1 has no callback.
- **End (0x1802d01a0).** It clears the drag state (+0x198..+0x1b0).

**Snapping.**
- **vf54 (0x1802cf940).** Snapping is on when the document has snapping on and grid snapping on
  (settings flags & 2). Holding ToggleSnapping (modifier 0, 0x1813069d0) flips it.
- **Snap (0x18032b580)**, with `g = GetGridSize()` (1 with no document):
  - `|v| ≥ g`: `g·round(|v|/g)`;
  - otherwise: `2^round(log2|v|)`;
  - the sign is kept, and V_roundf rounds halves away from zero.

**Deactivate (vf24 0x18032ad80, not forced).**
1. Undo "Drop Bevel Tool".
2. If records exist, commit (0x18032c1a0 with 1).
3. Show the meshes again (vf 0x608(1)).
4. Clear the face selection (vf 0xb8) and select each record's caps (0x180922b70, mode 2). With extrude and inset
   both 0, 0x18032cdd0 never fills +0x6ab0 (0x18032ce55 skips it), so nothing is selected afterwards.
5. Clear the face lists.

vf23 (0x18032afd0) disconnects the signals and frees the records.

**Panel: CQToolFaceBevelUI.**
- **Construction.** vf9 0x18032a900 creates a QGroupBox "Bevel" with `+0x30` = the tool and
  `+0x60` = 16. The build function is 0x180281840. vf14 (0x1802cf870) puts it in a QVBoxLayout.
- **Rows.** There is one "Extrude:" row and one "Inset:" row. Each has:
  - a right-aligned label;
  - a horizontal slider with stretch 1, range `-8..8` (`±(+0x60)/2`) and tick interval 1;
  - a 60 px QLineEdit starting at "0";
  - a 24 px spacer.
- **Slider.**
  - `valueChanged` runs OnExtrudeChangedBySlider 0x1802829f0 (inset 0x180282fa0). It sets
    `value = step × grid`, snapped while snapping is on, then updates and redraws. It records no
    undo.
  - `sliderPressed` (OnExtrude/InsetStartSliderDrag, moc 0x1800849c0) records undo
    "Adjust extrude" / "Adjust inset".
- **Line edit** (0x1802826d0 extrude, 0x180282c80 inset; the second argument is "finished").
  - `textEdited`: undo "Set extrude" / "Set inset", then the value is set from `toFloat`.
  - `editingFinished`: the same, but the value is snapped first while snapping is on, and the
    panel is redrawn.
- **Each Face checkbox.** It comes after 8 px of spacing, has NoFocus, and is followed by 8 px of
  spacing. `toggled` (OnToggleEachFace) records undo "Toggle Each Face", sets +0x144 and updates.
- **Hotkey table.** A CQHotkeyTable (180 px, Key column 140) with these rows:

  | command | modifier | description |
  |---|---|---|
  | AdjustExtrude | "Mouse Drag" | "Adjust extrude dist" |
  | AdjustInset | "Mouse Drag" | "Adjust inset dist" |
  | Finish | none | "Apply and close tool" |
  | Cancel | none | "Cancel" |
  | ToggleSnapping | none | "Toggle snapping" |

- **Redraw (0x1802822e0).**
  - slider = `trunc(value / grid)`;
  - ticks below (TickPosition 2) while snapping is on, none otherwise;
  - text = `QString::number(value, 'f', p)`, signed. With snapping on, `p` is 4 when |v| ≤ 0.125,
    3 when |v| < 0.5, 2 when |v| < 1, otherwise 1. With snapping off, `p` is 4 when |v| < 1,
    otherwise 1.

**Port.**
- Files:
  - `web/src/lib/mesh/offset-faces.ts` (§4.1a);
  - `web/src/lib/mesh/face-bevel.ts` (ExtrudeFaces with dist and inset, UpdateBevelParameters);
  - `web/src/features/face-bevel/` (the slider and snap math in `bevel-slider.ts`, the lifecycle in
    `face-bevel-tool.ts`, the commands in `face-bevel-commands.ts`, the panel in
    `components/FaceBevelToolPanel.tsx`).
- **Preview.** Kept outside the document (`useFaceBevel.preview`: node id → the node as the bevel would
  leave it), drawn by the views in place of the real node, as Hammer shows the clone and hides the real
  mesh; the document changes only at Drop. The caps keep the selected faces' indices, so the face
  selection stays as it is (Hammer's clear + select caps leaves the same set).
- **Undo records.** Undo entries can carry state outside the document (`UndoAux`, the counterpart of
  CUndoManager_MarkElement on an IUndoable that is not a map node). "Activate Bevel Tool" and "Drop Bevel
  Tool" snapshot the selection sets (CSelection, session+0x130), the tool manager's state (active tool, the tool to
  return to) and the parameter block, which holds the kept faces by mesh (+0x148 / +0x160, copied by the element's vf1
  0x1803293f0; cleared by PreActivate and Deactivate): undoing the drop shows the same bevel again;
  "Adjust Extrude" / "Adjust Inset", the panel's "Adjust extrude" / "Adjust inset", "Toggle Each Face" and
  "Set extrude" / "Set inset" (merged by their keys) snapshot the parameter block; the X key records
  nothing. Undo and redo restore the tool with force, so the switch runs neither PreActivate's record and
  reset nor Deactivate's record and apply (CToolManagerUndoableState). Cancel leaves "Activate…" and
  "Drop…" and applies nothing.
- **Cursor.** The browser cannot move the cursor, so the press starts a virtual cursor where Hammer
  would put it, and the mouse movement moves it. F and V are keys, so the feature feeds the bind
  manager the moves made with no button down while one of them is active.

### 4.19 Edge smoothing modes and corner normals [D] (build 20261124, read from hammer_20261124.dll)

**Commands.** ToolEdgeSelection SetNormalsDefault (K), SetNormalsHard (H), SetNormalsSoft (J) share one
handler, CToolPolyEdgeSelection 0x18036f1b0, bound with the mode (0 / 1 / 2; same address in 20261112).
- An empty edge selection (set vf 0xd8) does nothing.
- Undo record (0x18086e4f0): "Set edge normals default" / "Set edge normals hard" / "Set edge normals soft".
- GetSelectedEdgesByMesh 0x180917a50. For each mesh: MarkElement(mesh+0xc8, 1), then
  CMapMesh::AssignSmoothingModeToEdges 0x1809a86b0 (`add rcx, 0x498; jmp 0x1808bb750`).
- No tool refresh (vf 0x178) and no selection change follow.
- In edge mode H is this command, not HammerEditorSession/QuickHideSelection: the tool's bind target comes
  first.

**CHammerPolyMesh::AssignSmoothingModeToEdges 0x1808bb750** (op "AssignSmoothingModeToEdges").
- Each listed edge's data row (0x180cc1220; an edge with no row is skipped) changes in the edge flag stream
  (polymesh+0x1fa8 attr, data at +0x9c8):
  - mode 2: `flags = flags & ~1 | 2`;
  - mode 1: `flags = flags & ~2 | 1`;
  - mode 0: `flags &= ~3`.
- The edges' vertices (0x180cbe490) get the operation change flag 8 (0x180ccf9d0). EndOperation's vf10
  (0x1808e2c20) then recomputes the corner normals of the faces round them (0x1808c8e10 → 0x1808c8be0 →
  0x180ca27e0, below).

**IsEdgeSmooth 0x180cce420** (edge, flag stream or null):
- invalid edge, or open (0x180cce320: either half has no face, record +0x30) → false;
- flags bit 0 → false; bit 1 → true;
- with c = the smoothing cosine (polymesh+0x3470): `c > 0.99999` → false, `c < 1e-5` → true;
- otherwise `dot(n0, n1) > c + 1e-5`, n0 and n1 being the face normals (0x180ca2540) of the edge's two
  faces (GetFacesConnectedToEdge 0x180cc3bc0).

**Corner normal 0x180ca27e0** (corner half-edge h0, the face's half-edge whose head is the corner vertex v):
1. Walk the half-edges into v: `h = opposite(next(h))` (record +0x20 next, +0x10 opposite), starting at h0
   and ending when h is h0 again. Each step tests the edge of the new h with IsEdgeSmooth.
   - `end` takes each new h until the first non-smooth edge is met (if none, it ends as h0).
   - `start` takes every h whose edge is not smooth (if none, it stays h0).
2. From `start`, while h is not `end` (a do-while), the face of h, when it has one, adds its normal
   (0x180ca2540 = ComputePolygonNewellPlane 0x180bfb310: Newell normal / (|N| + FLT_EPSILON)). Then
   `h = opposite(next(h))`.
3. Normalise the sum: a length within 1e-17..1e17 is scaled by 1/len, zero stays zero, other lengths take
   the safe path 0x180bfcde0.

So the corner sums the unit normals of the faces between the last and the first non-smooth edge round v,
the sector that holds the corner's face. When every edge is smooth it sums the whole ring. The faces are
not weighted.

**Fan walk on the half-edge table [D]** (re-read 2026-12-02 in build 20261112: ComputeNormalsForFaces
0x1808c8e20 → 0x1808c8bf0 → 0x180ca27f0; IsEdgeSmooth 0x180cce430, open test 0x180cce330, face normal
0x180ca2550, Newell plane 0x180bfb320).
- 0x1808c8e20 lists the vertices of the faces (0x180cbef90 → GetVerticesOfFaces 0x180cbe4b0). 0x1808c8bf0
  then, per vertex v, walks every half-edge into v (from twin(out(v)) 0x180cc3fb0, stepping twin(next(h))
  0x180cc7220 until it comes round) and writes 0x180ca27f0(h) into the corner row of h (0x180cc1130). So a
  face corner's h0 is the face's half-edge into the corner vertex (in a PolyMesh face loop, corner k is the
  head of half-edge k − 1), every corner at a touched vertex is recomputed (also those of faces outside the
  list), and so are the rows of open half-edges into v: their walk starts on their own open (non-smooth)
  edge, so an open row takes the fan that follows it round v.
- The step `opposite(next(h))` reads the table's own records (0x50-byte half-edge records: +0x10 opposite,
  +0x20 next, +0x30 face). An open half-edge's `next` is whatever AttachEdgesToFace 0x180c95e70 spliced
  (§2), so at a vertex with two or more open sides the walk crosses each gap to the open fan the table links
  it to. Each edge is tested as GetFullEdge (the pair's lower handle). Open edges are never smooth, so the
  sector is always the corner's own fan between its open sides.
- Port: `corner-normals.ts` now walks the mesh's half-edge table (`half-edge-order.ts` topology: the file's
  own table, or AddVertices + AddFace per face for a mesh made in the browser). The old port rebuilt a
  boundary loop of its own ("the first open half-edge out of v"), which at a vertex with two open sides could
  cross to the wrong fan and sum another fan's faces. Regression test: `corner-normals.test.ts` "a vertex
  with two open sides".
- Open half-edges' rows [port]: face corners are read live (`cornerNormals`); the rows of open half-edges into the
  vertices of the faces vf10 recomputes (flags & 0xd: an operation's added/changed faces, a move's faces (4),
  AssignSmoothingModeToEdges' faces (8)) are written with 0x180ca27f0's walk on the table (`normalWalker`) by
  `lib/mesh/open-row-normals.ts`, called from `op-face-flags.ts` endOperation, `subdivision-refresh.ts`
  refreshAfterMove and `edge-smoothing.ts`. Test: `open-rows.test.ts` "vf10 writes the walked normal…".

**Check against Hammer's files.** The rule was run on every mesh of the Valve maps in content/csgo/maps and
compared with each corner's stored faceVertexData "normal:0":
- train_zoo: 2231 meshes, 1673 of them with edge flags; 7 of 248 391 corners differ;
- cache_zoo: 34 of 66 289 corners differ;
- template_defuse: 0 of 448 differ.
The corners that differ hold stale or zero normals in the file (faces moved after Hammer last recomputed
them), not cases where the rule is wrong.

Port: `lib/mesh/edge-smoothing.ts`, `lib/mesh/corner-normals.ts`, `lib/vmap/edge-flags.ts` (read / write),
`features/mesh/edge-normals.ts`. The views light with these normals and the writer stores them.
- PolyMesh keeps the flags as `edgeFlags`, nonzero values keyed by the sorted vertex pair, and the whole flag
  value is kept so other bits round-trip. A save rewrites flags and normal:0 when the flags or the
  positions changed.
- In edge mode H runs this command, ahead of HammerEditorSession/QuickHideSelection. Checked in the app,
  and by the test `features/mesh/edge-normals.test.ts`.
- [D, 2026-12-11, was "Open [port]"] Topology ops keep `edgeFlags`: EditMesh loads them into `edgeData`
  (edit-mesh-full.ts), SplitEdge gives both halves the edge's row and SplitFace the row of the edge entering a
  (§4.17), and the output writes them back (edit-mesh-output.ts). The subdivided-surface normals
  (`lib/mesh/subdivision-normals.ts` step 5) skip hard edges (bit 0) and treat soft ones (bit 1) as smooth. Normals use
  display space, which is Hammer's mesh-local one turned: a CMapMesh's frame has no scales (vf 0xa0 0x1809eb280, origin and
  angles only; COLLISION_SUBDIV_UV.md) [D 2026-12-23].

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
  5. An overlay material takes the overlay path (0x180902090, then ApplyTransform with a translation of (0, 0, 16),
     not a scale; BLOCK_TOOL.md §3).

**Helpers [D]:**

```
PolygonList_AddPolygon(list, pts, n)   // 0x180ba91b0: n>0 copy in order, n<0 copy |n| points reversed
polyMake(x1,y1,x2,y2,n,startDeg,out)   // 0x180939dc0
  rx=(x2-x1)*0.5, cx=rx+x1, ry=(y2-y1)*0.5, cy=ry+y1; a=startDeg   // float32
  for i<n: if a>360: a-=360; out[i].x = sin(a*0.017453292)*rx + cx
                             out[i].y = cos(a*0.017453292)*ry + cy;  a += 360/(float)n
  out[n].xy = out[0].xy                // z is left for the caller; n ≤ 0 writes nothing ([G21 §6](I_CLOSED_G21_MISC.md))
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
1. For band j < n: a1 = step + a0, and the next band's a0 is this a1 (accumulated in float32, not j·step;
   20261112 0x1809ed740, BLOCK_TOOL.md §3).
   - Ring A = `polyMake(cx - sin(a0)hx, cy - sin(a0)hy, cx + sin(a0)hx, cy + sin(a0)hy, n, 0)` at
     `zA = cos(a0)·hz + cz`.
   - Ring B is the same with a1, at zB.
2. Band 0: `-3 [(A_i,zA),(B_i,zB),(B_{i+1},zB)]`.
3. Other bands: `[(A_{i+1},zA),(A_i,zA),(B_i,zB),(B_{i+1},zB)]` with count `-4`. The last band
   (j = n-1) uses count `-3`, which drops the 4th (pole) point.

Note that n is both the ring count and the band count. Sides = 8 gives 8 bands of 22.5°.

**Quad** (0x1809ed5a0): one quad in the centre plane of the first axis without extent: x, then y, else
the z-centre plane (20261112 0x1809ed5b0, BLOCK_TOOL.md §3).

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
to 8. Port: `lib/mesh/block-mesh.ts` (the sample map's boxes); its half-edge arrays equal those of every untouched
box in the base maps (all 5 in template_defuse, 56 of the 91 six-face meshes of ancient_zoo).

**Mesh import [D].** File > Import and CMapMesh::ConstructFromDmeMesh → 0x1815d83a0 are ported 1:1: see
[MESH_IMPORT.md](MESH_IMPORT.md) (`lib/mesh-import/`, `features/sessions/model-import.ts`). The converter does not
weld: every position data value is a vertex, and vertices no face uses are freed. No input vertex survives: every corner ends as a vertex allocated by the last merge of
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
  - CShiftTexturesByWorldDistanceAlgorithm (0x1817b3130; 0x1817b3120 in 20261112, slot 0x180a68fb0, see
    "Nudge Texture" below);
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

**Justify [D]** (20261112: 0x180ae48a0, bounds 0x180ae4460; float32, checked bit for bit by tools/re/meshutils/texture_align_emu.py) (`JustifyTextureParameters` 0x180ae4890, called per face by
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

**Nudge Texture [D]** (build 20261112). ToolFaceSelection/NudgeTextureRight / Left / Up / Down (Mouse5, Mouse4,
Shift+Mouse5, Shift+Mouse4) are one handler 0x1803856b0(tool, dir), dir 0 Right, 1 Left, 2 Up, 3 Down (the setter
0x18038c300 passes the bound argument):
1. `g = GetGridSize()`, or 1 when the tool has no active map document (doc+0x138 holder null);
2. `UndoRecordStateWithDesc("Nudge Texture %s %d", name[dir], (int)g)`: one record per press, made even when no
   face is selected (there is no beep / empty-set check);
3. shift `Right (-g, 0)`, `Left (+g, 0)`, `Up (0, +g)`, `Down (0, -g)`;
4. 0x180a6ce50(doc, faceSelection, shift) builds `CShiftTexturesByWorldDistanceAlgorithm{vtbl 0x1817b3120, Vec2
   shift @+8}` on the stack, takes `CPolyFaceSelectionSet::GetSelectedFacesByMesh` and, per mesh,
   `CUndoManager_MarkElement(mesh+200)` then 0x1809b4ae0(mesh, faces, uvSet = 0x180847870 (settings +0x74), &alg,
   …). That gets the node frame (mesh vf 0xa0) and calls InitializeFaceTextureParameters (0x1808de040 in 20261112)
   with the generator;
5. 0x180287290(tool+0x4d8, …) refreshes the face tool widget.

The generator's only slot 0x180a68fb0 is `offsets.x += shift.x / scale.x; offsets.y += shift.y / scale.y`, with
`offsets = (U.w, V.w)` and `scale` the face's raw stored values (InitializeFaceTextureParameters passes them
untransformed; only U.xyz / V.xyz go through the frame, and the generator does not touch them). No zero-scale
default is applied. Per the channel list rule (uvSet 3 = every present channel), each channel shifts its own
parameters, unlike the widget's DoShift, which reads one channel. A shift of g therefore moves the texture by g
world units along U / V. The faces are then marked dirty with the channel flag (0x180cc7ec0 → 0x180ccfa80).
Port: `lib/mesh/texture-params.ts` (`nudgeTextureShift`, `shiftTexByWorldDistance`),
`features/face-texture/face-texture-nudge.ts`; the port recomputes the faces' corner UVs from the new parameters
as for SetFaceTextureParameters. The viewport keeps the browser's back / forward off Mouse4 / Mouse5 (mouseup
preventDefault).

**Other parameter ops [S].** All are CHammerPolyMesh ops, with channel 0/1/3:
- RotateFaceTextureParmeters 0x1808e58d0 (RotateTexture90CW/CCW);
- ScaleFaceTextureParmeters 0x1808e5cb0;
- FlipFaceTextureParmeters 0x1808d6010 (FlipTextureHorizontal/Vertical);
- FlipFaceUVs 0x1808d6420 (FlipUVsHorizontal/Vertical);
- WrapFaceTextureParameters 0x1808ebe00;
- SetFaceTextureParameters 0x1808e6c50;
- ComputeEdgePeelTextureCoordinates 0x1808c0910 (fast texture unwrap);
- AverageEdgeUVs / AverageVertexUVs (WeldUVs).

**Texture lock [D].**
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
- **The reader [D] (2026-12-05, build 20261112).** +0x3ba8 is the flag word of the CMapMesh op listener (+0x3ba0);
  its op-end handler vf1 0x1809a48d0 passes it with the scope mode to vf259 0x1809a4eb0, which decides whether the
  corner UVs stay (the parameters are refitted, 0x1808c2770) or are rewritten from the parameters (0x1808c1e90).
  The statements below that the transforms "do not apply texture lock" are true of the transforms themselves; the
  lock is applied when their op ends. Full pass: TOOLBAR.md Appendix E §8; port: `lib/mesh/texture-lock.ts`.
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
    2. with subdivision present (0x180d04a20), faces flagged `& 5` go to 0x1808d5800 (the displacement
       refresh, COLLISION_SUBDIV_UV.md §2.6; 20261112 0x1808d5810; which faces carry & 5: §2.10 there) and the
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
- **Undoable state [D 2026-12-23]:** `CVertexSelectionData`, `CEdgeSelectionData` and `CFaceSelectionData`
  (ISelectionState, 0x181774f78 / 0x1817753e8 / 0x181775878): set vf66 (0x180910ea0 / 0x180918ed0 / 0x18091f960) copies the
  items (+8) and the pivot (vf 0x238 → +0x28); vf67 (0x180910d00) replaces the set's items (0x1800be360, mode 1) and
  sets the pivot (vf 0x240). Used by CSelection's backup and CopyFrom (WORKPLANE.md).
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
- **Rules missing above [D 2026-12-23]** (20261112: grow 0x180910100 / 0x180918200 / 0x18091f0b0, shrink 0x1809124d0 /
  0x18091a150 / 0x180923df0, loop 0x1809114d0 / 0x1809194b0 / 0x180921f30; the table's are 0x10 lower):
  - a shrink that would drop **every** selected component of a mesh drops none (`if (dropped < selected)`);
  - SelectFaces 0x180922b70 skips faces failing 0x1808dfac0(face, 3, 1); SelectVertices 0x1809119d0 and SelectEdges skip
    nothing but dead handles;
  - the set 0x1800bfcf0 (flags 0 from every component caller): add appends, removing **one** item puts the last one in
    its slot, removing several compacts in order;
  - grow and shrink share one merge descriptor ("CBaseMeshSelectionTool:grow/shrink selection"), so consecutive ones are
    one undo step.
  Port: `lib/mesh/grow-selection.ts`, `features/mesh/component-select-ops.ts`.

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
3. ~~The Quads V-flip constant~~ settled 2026-12-04: every Finish path (0x1803315d0) remaps from the UVs'
   own minimum (`+0x17c == 1`: `(u − min)/tex + off` or the fit to +0x184; otherwise FUN_180d37f00, an
   affine fit from the bounds), so the constant cancels up to float rounding; a port keeps W [D].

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
  (`lib/mesh/texture-params.ts` `setFaceTex`); Align Cylinder and Flip UVs write corner UVs directly (`setFaceUVs`). Align Cylinder's texture size is the material of the first face in the list, as InitializeTextureUVs reads it [D] (TEXTURE_PROJECTION.md §4).
  Checked on base-CS2 maps: parameter-driven faces match the formula to whole tiles, rotated/scaled nodes included.
- **Ops.** `lib/mesh/texture-params.ts` (Texture State functors, display rules), `lib/mesh/texture-align.ts`
  (extremes, Justify/Fit, Align World/Face/View, Cylinder, Flips); `features/face-texture/` holds the widget cache
  and slots (`face-texture-ops.ts`, `texture-slots.ts`), the commands (`face-texture-align.ts`,
  `face-texture-commands.ts`), the lightmap slider (`face-texture-lightmap.ts`, `components/LightmapResolution.tsx`),
  the spin boxes (`components/TextureSpinBox.tsx`) and the Texture Rescale popup (`components/texture-scale-dialog.tsx`).
  `features/tools/components/ToolPanel.tsx` lays out tool_panels.json `grid` sections and binds those slots.
- **Settled since.**
  - [D] (2026-12-05) Corner UVs follow the parameters after SetFaceTextureParameters: the CMapMesh op-end listener
    rewrites them (UI.md "UVs after an edit"); a hand-unwrapped face snaps to its parameter mapping.
  - Align View [D] (2026-12-05, settled; was [I]): UI.md "Align View" — U = view right, V = view **up**.
  - Align World, Align Face and Align Cylinder use the document's work plane (`face-texture-align.ts`; UI.md, doc+0xe0c / +0xdcc) [D].
  - [D] (2026-12-11, port fixed; was a port difference) After the Scale dialog Hammer does not refresh the spin
    boxes (DoScaleDialog writes back without 0x180256660, so 0x180256a10 does not redisplay); the port matches: the boxes
    show what the last refresh put there, or the value last set in the box itself (`face-texture-ops.ts` shown,
    `TextureSpinBox.tsx` own). Checked in the app: the dialog ×2 leaves 0.1250 shown, the next Scale Up shows 0.5.

### 4.20 Combine Faces, Connect Edges and the edge Bevel tool [D] (build 20261112, read 2026-12-02)

**Combine Faces** (ToolFaceSelection/Combine, Backspace, 0x180382e10): more than one selected face; undo "Combine Faces";
per mesh CMapMesh::CombineFaces 0x1809ab690(faces, preserveMaterials, preserveUVs, skipSubdivided), the face panel's
"Combine Faces" checkboxes (globals 0x1824c96ed/ee/ef in BSS, so off; ToggleCombineFaces* 0x180084bc0 cases 9-11);
then set vf19 (drop invalid): the surviving faces stay selected.
- faces (skipSubdivided: level 0 only, 0x180d03b60); one group; Preserve Materials splits by material (0x1809b3f30);
  Preserve UVs splits into channel-0 UV islands (0x1809b4750 → 0x180d288b0, breadth first, wrap test without tangents).
- per group: edges of the faces with counts (0x180cb8da0, first-seen order); from the last down, an edge on fewer than 2
  faces is swap-removed; with Preserve UVs, per channel, an edge whose UVs differ (0x180d28120: each face's pair
  shifted by whole tiles, |Δ|² ≤ 1e-6, tangent w equal) or whose faces' texture scales differ by more than 0.001 too.
- CHammerPolyMesh::DissolveEdges 0x1808cbcf0(edges, coplanar 1, removeVertexCondition 1) (§4.5): DissolveEdge
  0x180ca9610 → RemoveEdge 0x180ca9060 (the face of h survives, its loop restarts at head(h); subdivision levels
  max-or-0, 0x180d08150); RemoveVertex 0x180cd8f60 (each face A→v→B gets A→B carrying v→B's row as its first
  half-edge; triangles go); RemoveColinearVertex 0x1808e4100; CollapseZeroLengthEdges 0x1808bed90 (0.001, t 0.5).
- Tangents (faceVertexData tangent:0) are corner data Hammer carries and never recomputes; base CS2 vmaps hold
  w = 1, −1 and 0. PolyMesh.tangents carries them.
Port: `lib/mesh/combine-faces.ts`, `dissolve-edges.ts`, `edit-mesh-full.ts`; `features/mesh/topology-commands.ts`,
`combine-panel.ts`.

**Connect** (ToolEdgeSelection/Connect, V, 0x18036dcc0): undo "Connect edges", ClearHoverComponent, RemoveAll, per
mesh CMapMesh::ConnectEdges 0x1809acbb0 → CPolygonMesh::ConnectEdges 0x180ca4390 (§4.13), SelectEdges(new, 2).
ConnectVertices 0x180ca4880: per pair, the first shared face (0x180cb8620) the cut check 0x180cce8d0 allows is split
by AddEdgeToFace 0x180c8d5e0, which is SplitFace(IntoV(a), IntoV(b)) unless a vertex ends a spur inside the face
(0x180ccf5e0). The cut check: sides crossing the a–b line strictly inside (0.01) refuse; then the 1/3 or 2/3 point must
be in the polygon (0x180d23980: bounds widened by a process-lifetime static 0.01·extent of the first polygon tested,
then point-in-triangle 0x180d22c20 with −1e-7 and on-edge 1e-14). Split rules for edge data: SplitEdge copies the row to
both halves; SplitFace's new edge ends with the row of the edge entering a. Port: `lib/mesh/connect-edges.ts`,
`polygon-contains.ts`.

**CToolBevel** (tool 20, ToolBevel; ToolEdgeSelection/BevelTool F 0x18036edb0): parameter block tool+0x128
{width +0x138 (0 → grid at PreActivate), shape +0x13c (1), steps +0x140 (1), smooth normals +0x144}; CanActivate
0x1802cec00 (closed edges, filter 2); the element also keeps the edges by mesh (+0x148 / +0x160, vf1 0x1802cd410;
cleared by PreActivate and Deactivate, gathered by Activate 0x1802d0210 when empty), so undoing the drop shows the same
bevel; Activate clears the edge selection; UpdateBevelParameters 0x1802d1690 =
BevelEdges(mode 2, max(1, 2·steps), width, shape), AssignSmoothingModeToEdges(inner, smooth ? 2 : 0),
ComputeUVsForFacesFromNeighbors 0x1808c8860 (rounds of 0x1808d3910: best neighbour by max(unit cross) + 100·dot;
then WrapFaceTextureParameters, §4.11c step 1); Drop selects the new faces and inner+outer edges. Keys C/F/V adjust
steps/width/shape (press 0x1802cfd80, drag 0x1802cfb30), panel CQToolBevelUI 0x18026bc10 / redraw 0x18026c7f0 / slots
0x180081ac0. BevelEdges Phase 5 (mode ≠ 0) is the Valve routine s&box ships as BevelEdgesRemoveOriginalEdges +
CreateSegmentedBevelFaces (0x180d101c0, 0x180d14f10), with two UV channels per vertex record, CS2's shape curve
(§4.10 step 3; a bevel end where both strips meet in one vertex gives triangle edge patches, tri 1, cut by
0x180d0b940, and with an odd count that vertex goes with the centre vertices), cleanup 0x180d13170 (0x180d132f0 merge 0.01 + IsFaceShapeValid 0x180cce610, then the CS2-only
boundary weld 0x180d12500: nearest neighbour under 0.0001² merged at 0.5 inside, else 1). Port: `lib/mesh/bevel-edges.ts`,
`bevel-profile-faces.ts`, `bevel-profile-segments.ts`, `quad-slice.ts`, `mesh-merge.ts`, `face-uvs-from-neighbors.ts`;
`features/edge-bevel/`.

Canonical halves and ring orders come from the half-edge table (§2 "Half-edge state"): the edge's lower-handle half
(GetFullEdge 0x1800c50a0) and the faces round a vertex in GetFacesConnectedToVertex 0x180323100 order (the shared faces
of 0x180cb8620 are m_i's in that order). Port [D] (2026-12-11; was [I] "ear clipping in place of meshutils'
triangulator"): IsFaceShapeValid 0x180cce610 is `triangulate(points, Newell 0x180bfb320) returns (n − 2)·3 indices`, and
the port runs that triangulator, 0x180d25020 (its best-scored ear clipping, quad path 0x180d21700), in Hammer's float
arithmetic: `polygon-contains.ts` triangulatePolygon / loopNormal now call `mesh-import/polygon-triangulate.ts`. The
double-precision copy they replace chose different ears on 723 of 400k near-degenerate map-scale faces (regression test).
Perf: PointInTriangle is allocation-free, 88–94 ms per 20k faces against 83–90 for the double copy (was 124–132).

### 4.21 CToolBridge, the interpolated Bridge tool [D] (toolbridge.cpp; build 20261112 addresses, read 2026-12-03)

**Entry.** ToolEdgeSelection/BridgeTool and ToolFaceSelection/BridgeTool (Alt+B; the context menus' Bridge Edges /
Bridge Faces) 0x18036cfb0: the remembered tool's vf 0xd0, the current tool and mode kept to return to,
SetActiveTool(19). CreateTools 0x180337900 builds the tool with its parameter element at tool+0x128 (CToolBridgeState
0x181e330c8): twist +0x138 = 0, steps +0x13c = 16, control points +0x140 / +0x14c = 0, mapping +0x158 = 0, repeats
+0x15c / +0x160 = 1.0. Bind target 0x1802d7770 (no capture flags on AdjustParameters): AdjustParameters LMouse
(press 0x1802da5f0, drag 0x1802da870, end 0x1802da9a0), IncreaseNumSteps F / DecreaseNumSteps V (0x1802da9c0 /
0x1802daa90, bound argument 1), Finish Enter / NumEnter and Apply Space (0x1802cf2e0), Cancel Esc (0x1802dab60),
FreeDrag Shift (modifier 0) and LockPoints Ctrl (modifier 1), both press / release → 0x1802dabf0 (the point drag when
state 3).

**CanActivate** vf12 0x1802d9000 (status level 4): the active component set (FUN_18089dc40) by mesh. None → "Bridge:
No edges or faces selected."; > 2 meshes → "Bridge: Selection must be from no more than two meshes.". Edges: two
meshes each one chain of 0x180cbb560 ("Bridge: Each of the two meshes must have a single connected set of open edges
selected."), one mesh exactly two ("Bridge: There must be exactly two connected sets of open edges selected"). Faces:
two meshes each one island (FindFaceIslands 0x180cb5390 → 0x180cb4bc0, "…single connected set of faces selected."),
one mesh exactly two ("Bridge: There must be exactly two connected sets of faces selected."), each island's
FindBoundaryEdgesOfFaces. The two groups must be the same size ("Bridge: Both groups must have the same number of
edges.").

**PreActivate** vf22 0x1802d9a70: "Activate Bridge Tool" (selection sets, tool manager marked), the kept selection by
mesh (+0x168 / +0x180 / +0x198, part of the element: vf1 0x1802d8b90) cleared, twist = 0.
**Activate** vf21 0x1802d99a0 → 0x1802dac00: a 0x6ae0-byte state (tool+0x1c8) with two CHammerPolyMesh copies (+0x10,
+0x3550), the working node handle +0x6a90, the preview node +0x6a94, lists A +0x6a98, B +0x6ab0, out edges +0x6ac8.
- edges (0x1802dca20, 1 or 2 meshes): state[0] = the first mesh, the working node = CreateCopy (0x18085f930) of it;
  two meshes: the second (state[1]) merged in (CMapMesh::MergeMesh 0x1809a18b0, vf 0x808) and its edges remapped.
- faces (0x1802dc3c0): as above (vf 0x808 with face remap), then the faces' boundary edges (0x180cae930) and the
  faces with no open edge (0x180caebb0) deleted from the working node (CMapMesh::DeleteFaces 0x1809af800:
  RemoveFace(f, 1) in order).
- 0x1802dcf00(edges): 0x180cbb560 must give exactly two chains of equal size; 0x180ca7f70(chain 0, chain 1) gives A,
  B. Then the originals are hidden (vf193(0)), the working mesh copied to +0x10; for the display, a second copy (the
  preview node) loses the faces round the bridge's vertices ("RemoveModifiedFaces", 0x180cb8610 faces of vertices)
  and the working node keeps only those ("RemoveUnmodifiedFaces", copied to +0x3550). Each update restores the
  working node from +0x3550; the commit runs on the original from +0x10, so the split is display only.
- frames: per side the centre 0x1802ddbc0 (closed: the mean of the edge midpoints ((head + tail)·0.5 summed, ·1/n);
  open: (q2 + q1 + p1 + p2)·0.25 of edges n/2 and (n−1)/2), the normal 0x1802ddf80 (closed: 0x1808c6380's plane
  normal; open: the unit 0x1808c6840 of edge n/2, rotated by the node matrix), and 0x1808c3750(own centre, other
  centre, normal) → normal +0x1e4 / +0x21c, tangent +0x1f0 / +0x228, side plane +0x200 / +0x238, valid +0x1fc / +0x234.
- with a fresh selection, the control points 0x1802db230: each centre + its normal (negated if the other centre lies
  ≤ −0.01 behind it) · (|cA − cB| / 1.4142135) · ((1.4142135 − 1)·4/3). Then one update.

**Update** 0x1802db840 → UpdateBridgeParameters 0x1802dd8e0(state, block, twist, commit): L = |cA − cB|; nothing when
L ≤ 0. Block = {steps, wA_n, wA_t, wB_n, wB_t, repeatU, repeatV, mapping} with w = (control − centre)/L · normal /
tangent of its side. B rotated: t < 0 → n − (−t mod n); B'[i] = B[(t + i) mod n]. Op "UpdateBridgeParameters" →
CHammerPolyMesh::BridgeEdgesInterpolated 0x1808bd840(A, B', block, out). Commit: the original instead of the working
node, the second mesh deleted (0x180880d70).

**BridgeEdgesInterpolated** (op "BridgeEdgesInterpolated"; false when |A| ≠ |B|):
1. Plan 0x1808bdc70: per pair a 0x138-byte record: A, its faceless half (0x180ccb3f0 with no face) tail a1 / head a2,
   its face FA (0x180cc29e0: face(h), else face(twin)), halves into a1 / a2 in FA (0x180cafdd0); the same for B. Rows of
   steps + 1: v1 +0xf8, v2 +0x110, edges +0x128 (row 0 = A, row steps = B). A side classified closed (0x180c9b450 = 3)
   uses the loop centre / plane normal (0x1808c6380) for every record, else the record's edge midpoint
   ((P[a2] + P[a1])·0.5) and edge normal 0x1808c6840 (face normal × unit(P[v1] − P[v2]) of the edge's half in its face).
   (N, T) = 0x1808c3750(own, other, normal): N negated when the other centre lies ≤ −0.01 behind; with |N·d| ≤ 0.999,
   side = unit(d × N), T = unit(side × N) (pointing away from the other side), plane (unit side, side·own). tanA =
   TA·wA_t + NA·wA_n, tanB = TB·wB_t + NB·wB_n. Rails (0x180313770: a·t³ + b·t² + c·t + P0, steps + 1 samples,
   t += 1/steps): c1 = Bézier(P[a1], P[a1] + tanA·L1, P[b1] + tanB·L1, P[b1]), L1 = |P[a1] − P[b1]|; c2 likewise from
   a2 to b2.
2. BuildSegments 0x1808d68e0: steps − 1 times CPolygonMesh::ExtendEdges 0x180cacd70 (core 0x180cab610) on the
   records' current edges; each new face gets the old face's subdivision level (0x180d08150), its face source and the
   old edge's edge row on all its edges — no face data (the face stream defaults: material index 0). Each record's edge
   becomes its new edge; row k = that edge's faceless half (tail, head). Then per record, op "BridgeEdges"
   (the inlined CHammerPolyMesh::BridgeEdges 0x1808bd660): F = the first valid of GetFacesConnectedToEdge(current);
   CPolygonMesh::BridgeEdges 0x180c9a140(current, B); the new face's material index := F's (SetFaceMaterialIndex).
3. 0x1808bb320: per record, rows 0 … steps − 1: P[v1[k]] = c1[k], then P[v2[k]] = c2[k] (shared vertices take the
   later record's value).
4. mapping 0 → Automatic 0x1808d6ea0, else 0x1808d7df0 (U Axis 1 / V Axis 2), on every texture channel (0x180ccae10).
5. Per record the faces of its row edges (0x180cb62c0 → 0x180cb7150: first-met order, h's face then its twin's) get
   face flag 0x10 (0x180ccfa80). Out: rows 1 … steps − 1, record by record.

**CPolygonMesh::BridgeEdges** 0x180c9a140 (op "BridgeEdges"): faceless halves hA = a1→a2, hB = b1→b2 (0x180cc74c0);
no shared vertex → AddFace [a1, a2, b1, b2]. Otherwise (or refused): the shared vertex s of the edges as given
(0x180ccb7f0 tail / head) → AddFace [other A, s, other B], refused → the reverse. A new face: level = max(level of
the face across A, across B) (0x180cc7750 + 0x180d03b60), SetFaceSubdivisionLevel, > 0 → quad fix 0x180d04e90(A, B);
with an edge stream (+0x258a), A's edge row on every edge of the face; SetFaceSource(op, face, the face across A).
AddFace takes a reused faceless half's corner row from its twin.

**Automatic** 0x1808d6ea0, per channel: S0 = 0x1808c0120 = (Σ rail polyline lengths / 2n)·(Σ |uv(FA,a2) − uv(FA,a1)| /
|P[a1] − P[a2]| / n). Per record: P1, P2 = a1, a2 and P3 = head(next(into(FA, a1))); u1, u2, u3 their FA UVs;
d = unit(dv, −du) of u2 − u1 (zero when zero); s = d·(u3 − u1); with nF·((P3 − P1) × (P2 − P1)) ≤ 0 keep d when s > 0,
else keep d when s < 0; otherwise (s ≠ 0) negate. Both ends start with d; then for i in order, an end shared with
record i − 1 / i + 1 (a1 == a2 of the previous, a2 == a1 of the next) whose directions agree (dot > 0.5) takes their
unit sum on both. On record 0, S is fixed: target u1 + d·S; each coordinate moved to the next value (from zero away)
with the fractional part |x − (int)x| of B's UV at b1; S = |(snapped − u1)/d| along d's larger component (y when
|dx| ≤ |dy|), + 1 when < 0.1. Row k (t = k/steps): u1 + d1·S·t at v1[k], u2 + d2·S·t at v2[k], in both faces of edge k;
the last face (0x180cb40f0 of edges steps − 1 and steps) gets t = 1 at row steps.

**U / V Axis** 0x1808d7df0, per channel, record i (u0 = i/n, u1 = (i + 1)/n): the first face (shared by edges 0 and 1)
row 0: U (0, repV·u0) / (0, repV·u1), V (repU·u0, 0) / (repU·u1, 0); rows 1 … steps − 1 (t = k/steps), both faces:
U (repU·t, repV·u0) / (repU·t, repV·u1), V (repU·u0, repV·t) / (repU·u1, repV·t); the last face row steps: U (repU,
repV·u0) / (repU, repV·u1), V (repU·u0, repV) / (repU·u1, repV).

**Chains** 0x180cbb560: faceless halves (edges with exactly one open side); from P[0] walk next until re-entering P
after a gap (or back at P[0]); collect along next while in P, swap-removing. 0x180c9b450: first half = twin when the
twin has no face, else canonical; set (first, twin); successor 0x180caeff0 = the first set half round head(h) from
next(h) (c → next(twin(c))); per start: steps until back; first start with > 2 steps: n without the start's twin → 3,
2n → 2 (4 with a broken reverse step), else 1. 0x180ca7f70(A, B, n): one chain of n each ("Must have exactly two
islands of selected edges" / "Could not build two edge islands containing all of the selected edges"), kinds 2 or 3
("Selected edge set must form a line or loop, the selection cannot contain branching edges"); B's halves reversed; not
both open → for k < n the closed side rotated by k (B unless only A is closed), worst pair metric 0x180ca1be0 minimal
(first kept): 1 − n1·n2 of the meshutils triangulation (0x180d25020, Newell normal) of [tail A, head A, tail B, head B]
(0x180d220d0 unit (b − a) × (c − a)), 2 when it is not two triangles. Outputs: canonical halves.

**Faces path helpers.** FindFaceIslands 0x180cb4bc0: pending copy, each island from pending[0] (swap-removed), faces
across each half-edge appended and swap-removed. FindBoundaryEdgesOfFaces 0x180cae930 → 0x180cb8da0: canonical edges
face by face from the first half-edge, kept in a tree whose nodes stay in insertion order, with use counts; the edges
not met twice. 0x180caebb0: the faces none of whose half-edges has an open twin.

**Control points.** Press 0x1802da5f0: a point within ±4 px (handle 0 first) → "Adjust control point", state 3; else
"Adjust number of steps", state 2, press x and steps kept. Drag 0x1802da870: state 2 → steps = (int)((x − x0) /
hammer_bridge_drag_pixels_per_step (16, ConVar 0x18677adf8)) + steps0 clamped 1 … 128; state 3 → 0x1802dbb70: the
cursor's view segment against the plane through the point with the unit camera forward (|a − b| ≥ 0.001: t ∈ [0, 1]
else no move; parallel: on-plane start only); without FreeDrag or a valid frame the hit goes onto the line centre →
centre + normal (0x180bf5cd0: t = (d·P − d·A)/|d|², 0 below 1e-5) and back to the centre when behind it; FreeDrag:
projected into the side plane; LockPoints: (a, b) = offsets along that side's normal / tangent put on both sides
(0x1802dbac0). Either modifier latches for the drag. Then the update (also when the point did not move). End
0x1802da9a0: state and latches 0. Steps commands: "Increase steps" / "Decrease steps", 1 << (log2(steps) ± 1)
(argument 1; ± 2 without), clamped 1 … 128. Cursor (vf51 0x1802da330): Qt::ClosedHandCursor while a point is held,
Qt::OpenHandCursor within 4 px of one.

**Drop** vf24 0x1802d9bd0: "Drop Bridge Tool" (tool manager and parameter element marked), 0x1802db660: the update
with commit, the original shown, the faces of the out edges (0x180cb62c0) into the face set and the out edges into the
edge set (SelectEdges 0x180919910 mode 1: RemoveAll when not empty, then add), twist = 0. Cancel 0x1802dab60: the state
freed (originals shown, copies deleted), SetActiveTool(previous, its mode, 0, 1); nothing reaches the original.

**Panel** CQToolBridgeUI (vf9 0x1802d8e80, build 0x18026df20, redraw 0x18026ea50, slots 0x1800821d0): group
"Interpolated Bridge"; "Steps:" slider 1 … 128 (slot 0 slide, 1 edit "Set bridge steps", 2 press "Adjust bridge
steps"), "-" / "+" running Decrease / IncreaseNumSteps; "Twist:" spin −100 … 100 (slot 3 "Set bridge twist"); group
"Texture Mapping": Automatic / U Axis / V Axis (slot 4 "Set bridge uv mode"), "Repeats U:" / "Repeats V:" 0.015625 …
100 step 0.0625, 3 decimals, enabled unless Automatic (slot 5 "Change bridge uvs"). Every slot records first and
updates only on a change. **Render** vf2 0x1802da1a0 → 0x1802d9de0: the control points (4 px, 0xffffff80), layer 0xc
width 2 centre → point lines, white centre → normal·s, valid frame: red tangent, green side normal, s = ½ of
hammer_gizmo_axis_length px at the centre (0x1806b79f0).

Port: `lib/mesh/bridge-chains.ts`, `bridge-plan.ts`, `bridge-edges.ts`, `bridge-uvs.ts`, `bridge-faces.ts`,
`bridge-math.ts`; `features/bridge/`. Two meshes (§4.23): `setupBridge` merges the second into a copy of the
first (lib/mesh/merge-mesh.ts), appends its edges (as lower halves of the merged pairs, vf 0x808 param 8) to the
first's, or its faces (+ the face offset, param 9) for one boundary / closed-face pass over all of them
(0x1802dc3c0); the second node is hidden while the tool holds it (vf 0x608(0) on both originals, the preview draws it
empty) and deleted on the drop in the drop's undo group (0x180880d70; `features/bridge/bridge-merge.ts`). The direct
Bridge command (B) is §4.22. The preview runs the op on the whole working mesh (the modified /
unmodified split is display only). A mesh holding face parameters but no corner UVs gets them written out first
(Hammer always keeps corner UVs). All of the tool's arithmetic is float32 in the decompile's operation order (`lib/mesh/f32.ts`:
Math.fround after every +, −, ×, ÷, √, which is bit-exact for single operations on floats; MSVC emits scalar SSE and
no FMA), including 0x180bfb320's Newell plane (sums in loop order, N · 1/(|N| + FLT_EPSILON)), the face point order of
0x180cc3290 / 0x180cc3780 (the head of each half-edge from the face's first: loop[1] … loop[0]), the quad path of the
meshutils triangulator (0x180d21700 crosses, |·|² y, x, z; 0x180bf6790 segment distances; the split test against
float 1.01, mulss) and every inlined dot / length order (noted per function in the code). Render layer 0xc is drawn
without the depth test [D 2026-12-11: 0x1802d9de0 pushes mode 4 (0x18141e850) then sets layer
0xc (0x1812194d0: ctx+0xa0, only the layer hash in FUN_18141cf60); mode 4's flags in the table 0x181a3e230 are 0x11, and
0x10 is D_NO_ZTEST. Port `BridgeOverlay.tsx` depthTest false matched; the table is `config/render-modes.ts`, test].

### 4.22 The Bridge command (B) [D] (build 20261112 addresses, read 2026-12-03)

**Edges** ToolEdgeSelection/Bridge 0x18036cbe0: fewer than two selected edges → "Must select at least two edges to
bridge"; a selected edge not open (0x180925660) → "All selected edges must be open in order to bridge edges" (status
level 3, no undo). UndoRecordStateWithDesc 0x18086e500(history, CSelection (doc+0x130), "Bridge Edges", no merge
descriptor): BeginGroupIfIdle 0x18152b070 → OpenGroup 0x18152b0c0, which merges with the previous group only when a
descriptor is passed (it compares the descriptions then), so this always opens a new group and clears redo; the group
records the selection sets (CSelection::Clone), and 0x180b18a70 marks the mesh into it. A failed bridge therefore still
leaves an undo step "Bridge Edges", whose undo gives back the edge selection the failure cleared. Then 0x180b19370 → GetSelectedEdgesByMesh →
0x180b18a70(doc, mode 0 bridge / 1 merge, meshes, edges by mesh, &out, errors):
- more than two meshes → "All selected edges must belong to at most two different meshes";
- two meshes: the second merged into a copy of the first (0x180b1af90; failure → "Selected edges are from two
  different meshes that could not be merged (%s)"), the second node deleted after;
- one mesh: 0x180cb0da0 → 0x180cb04b0 connected sets; two sets → A = the set holding the selection's first edge, B the
  other; otherwise exactly two selected edges → A = [e0], B = [e1]; else "Selection must contain exactly two sets of
  connected edges";
- CMapMesh::BridgeEdgeLists 0x1809aa8f0 (op "BridgeEdges"): |A| ≠ |B| → "The two sets of selected edges do not contain
  the same number of edges: %i != %i"; 0x180ca7f70(A, B) with its messages (§4.21 "Chains"); per pair
  CMapMesh::BridgeEdges 0x1809aad70 (op "BridgeEdges"): CHammerPolyMesh::BridgeEdges 0x1808bd660 (F = the first valid
  of GetFacesConnectedToEdge(A); none → nothing; CPolygonMesh::BridgeEdges 0x180c9a140; the new face's material index
  := F's when in [0, material count +0x34a0), else −1), then 0x1809bad30(mesh, [face across A from the new face
  (0x180cc7710)], 3, [new face], flags 0): the texture parameters wrapped from the A side, the corner UVs left as
  AddFace made them (§4.11c without step 2). Out: A[i], B[i] per bridged pair.
A message → "Could Not Bridge Edges: %s". Then the edge set: vf 0x220, IsEmpty (vf 0xd8) false → RemoveAll (vf
0xb8), the out edges added (0x1803766b0 mode 2), the pivot refreshed.

**Faces** ToolFaceSelection/Bridge 0x180381c40: undo "Bridge Faces" on CSelection the same way (a step even on
failure, when it changes nothing visible), 0x180b19460: GetSelectedFacesByMesh, one or two
meshes; per mesh a backup copy, FindBoundaryEdgesOfFaces of its faces, the faces with no open edge (0x180caebb0)
deleted (DeleteFaces); 0x180b18a70(mode 0, the boundary edges, no out, no messages). Failure → every mesh restored
from its backup and "Bridge: The selection must contain exactly two sets of connected faces with an equal number of
boundry edges." (level 4); success → the face set emptied (vf 0xb8).

Port: `lib/mesh/bridge-command.ts`, `features/bridge/bridge-plain-commands.ts`; `wrapFaceTextures(…, flags)` gained
the flags argument; `features/bridge/bridge-plain.ts` records the step with `recordSelectionState` (selection sets and
pivots) and puts the mesh edit on the same chain. Two meshes (0x180b18a70, read 2026-12-03): a backup of the first
mesh (0x1808b23f0 / 0x1808b4080), then 0x180b1af90(doc, first, second, flags 0, no delete, no vertex / half-edge / face
remap lists, the second's selected edges as param 8, message) → vf 0x808 CMapMesh::MergeMesh (§4.23; "Null mesh" when
a mesh is missing; failure → "Selected edges are from two different meshes that could not be merged (%s)"). A = the
first mesh's selected edges as they are, B = the second's mapped to the lower halves of their merged pairs — no
connected-set split, no first-edge rule. BridgeEdgeLists (mode 0) or MergeEdges(…, 1.0) (mode 1, Merge Edges); a
failure → the first mesh restored from the backup (0x1808fac20: copy + vf 0x760(1)) and the second node kept; success
→ the second node deleted (0x180880d70 → 0x18088efb0(doc, node, 3)). The face command runs the same with each mesh's
boundary edges after its closed faces are deleted. Port: `bridgeTwoMeshes` / `bridgeFacesTwoMeshes` /
`mergeForBridge` (bridge-command.ts), `features/bridge/bridge-merge.ts` (one `edit` that replaces the first node's
mesh and drops the second node and everything under it, on the command's undo chain).

### 4.23 MergeMesh: one map mesh into another [D] (build 20261112 addresses, read 2026-12-03)

**CMapMesh::MergeMesh** 0x1809a18b0 (20261124 0x1809a18a0; vf 0x808, op "MergeMesh" on this+0x498): both meshes
must agree on whether any material has bNeedsDynamicReflectionMap = 1 (string token 0xb63029bd = MurmurHash2 of the
lower-case name, seed 0x31415926; 0x1808dd1d0 over the material list +0x34a0, material vf 0x50 GetIntAttribute), else
"Cannot merge meshes with inconstent dynamic reflection maps". The attribute is a shader attribute: the CS2 shaders'
reconstructed .vfx (VRF ShaderExtract over shaders_vulkan_dir.vpk) declare BoolAttribute(bNeedsDynamicReflectionMap,
true) in simple_water and false in csgo_water / csgo_water_fancy, and no other shader names it; no compiled material in
csgo / core carries it in m_intAttributes (shader attributes are not baked into vmat_c). The same token sits beside
0xe00077ef = flWaterDepth (csgo_water) in 0x1809515b0 / 0x18096aa10, which group the dynamic-reflection meshes by
water height. The transform is
inverse(this node matrix) · other node matrix (vf 0xa0, 0x180bfa9b0 invert, 0x180bf88a0 concat). Then
CHammerPolyMesh::MergeMesh; flag 1 welds the whole mesh at 0.001 (0x1808e0690: MergeVerticesWithinDistance(all
vertices, 0.001, 0, 1)).

**CHammerPolyMesh::MergeMesh** 0x1808e0750 (op "MergeMesh"): 0x180c93c60(this, other, &newVerts, &newFaces, the four
remap lists); then op "ApplyTransformToVertices": TransformPositions 0x1808e9800(newVerts, M, no constraint) — the
positions only (p' = M·p, 0x180bfde00), so the texture axes (face data), corner UVs, normals and tangents come over
untouched. Then per material of the other mesh (+0x3448 names at +0x3450) its index in this mesh's list by name
(0x180cba990, V_stricmp), and each new face's material index (the face stream 0x2fbc) mapped through that table; the
material list refreshed (0x1808eaac0).

**0x180c93c60** (CPolygonMesh merge): 0x180ccbef0 per data group (vertex +0xe0, face-vertex +0xb30, +0x1570, edge
+0x1fb8, face +0x2a08) checks every stream of the other mesh against this mesh's stream of the same name: "Mismatched
stream types", "Conflicting data state flags", "Conflicting vertex buffer location", "Conflicting subdivision info";
an unknown name needs a free slot of its type (six per type, "Too many streans of this type"). Then the topology
0x180c92db0, the data rows (0x180c927f0 per group, 0x180c92a80 for the face-vertex group: missing streams added with
their defaults, then the other mesh's rows appended in its row order), the new elements' row indices offset by this
mesh's row counts (vertex +0x10, half-edge +0x40 edge row / +0x44 corner row, face +0x10), the edge-row owner array
(+0x25a0) given the lower-handle half of each new pair and the corner-row owner array (+0x1118) each new half-edge;
the other mesh's material names added when missing (0x180c90010); the new vertex and face lists copied out.

**0x180c92db0** (CHalfEdgeMesh merge): for each store (vertices +0x10, half-edges +0x48, faces +0x80) the other's
count of new elements is allocated (0x180c904b0 / 0x180c90380 / 0x180c90260 → 0x180c8cb20, the store alloc: FIFO free
list first, the record appended at the dense end); new element i is the other's dense element i. Each record is copied
with its handles mapped: other handle → other dense index (handle table) → this mesh's new handle (vertex: outgoing
half-edge; half-edge: head vertex +0x00, twin +0x10, next +0x20, face +0x30; face: first half-edge); the row ints are
copied (then offset above). The optional lists params 6 / 7 / 9 (vertices, half-edges, faces of the other mesh) are
mapped the same way (0x180ce3280 / 0x180ce30d0 / 0x180ce2f20); param 8 (half-edges) comes back as the lower half of
each merged pair.

**Callers.** Bridge tool (§4.21, merged into the working copy), Bridge command (§4.22, 0x180b1af90), Merge Meshes
(Cmd_MergeMeshes 0x180385126 → 0x180b1af90(…, flags 1, delete 1)), ThickenFaces, the mirror tool. 0x180b1af90 after
a merge, when the document has a selection manager (+0x120), fills a selection set from the merged mesh (0x1809b3ad0(mesh,
1) → 0x180922b70) and hands it over (0x18089dc60). Read 2026-12-11 (20261112): 0x1809b3ad0(mesh, 1, list) =
0x1808d9f50(pm, mask 1): the faces whose face-flag word (face data type 4 at pm+0x2fda, the stream 0x1808dfac0 tests)
has bit 0, i.e. the **quick-hidden** faces; the set is built with ctor 0x18091b830(set, 0, 0) and filled by
0x180922b70(set, mesh, faces, 1, 1); 0x18089dc60 is the quick-hide add (SELECTION.md "QuickHideSelection": find the
manager's quick-hide set of that type at +0x90/+0x98, else clone one with vf 0x28(1, mgr), then vf 0xf8(set, 2, 0),
then EventSelectionQuickHide_t). So after every merge the merged mesh's quick-hidden faces (the second mesh's
included) are registered in the face quick-hide set and stay hidden. [D] (2026-12-11) Port: bridge-merge.ts —
`mergeSide` / `withQuickHidden` put bit 0 (FACE_QUICK_HIDDEN) on each side's quick-hidden faces (the quickHide.f
keys), the merge and every EditMesh op after it carry face flags (the face map), and `commitMerged` turns the bit
back into `keep:face` keys, drops the old keys of the kept and deleted nodes, strips the bit and joins the quick-hide
change to the step's undo record (CSelectionStateBackup 0x18089fdd0 holds the quick-hide sets). Callers: Merge
Meshes, Bridge (B, both kinds), the Bridge tool (two meshes), the edge merge and the vertex merge; the mirror preview
passes `mergeSide(n, false)` (its merge never commits through commitMerged). Tests: merge-meshes.test.ts,
bridge-merge.test.ts. (Also read in MISC_COMMANDS.md §8.2. The integrate-s7 port, which re-ran the merge to find face handles, was
replaced by this one at the merge into master; the mirror merge commits nothing, so its copy's bit 0 never reaches the
quick-hide set.)

Port: `lib/mesh/merge-mesh.ts` (`mergeTables` = 0x180c92db0 + rows, `mergeMeshes` = CMapMesh::MergeMesh flags 0 on
display meshes: node rotation / scale are baked into display vertices, so M is the float translation p + (oB − oA)).
PolyMesh keeps per-face material paths, so the name remap is the second node's faces keeping their path (its node
material where they name none) through the two lists (`lib/mesh/material-list.ts` [D 2026-12-23]): the second's names
missing by **bytes** are appended (0x180c90010, operator==), its faces take the entry 0x180cba990 finds (V_stricmp, first
match), then the refresh 0x1808eaac0 → 0x1808e4960 drops the unused names: collected in list order, each removed at
the entry its name finds by FastRemove (0x180cd8d80, the last takes the slot), every face re-pointed by its name; it ends with
the streams the materials ask for (0x1808ea6c0, PAINT.md; `material-refresh.ts`) [D 2026-12-23], before the weld. So with
'Mat/A' in the first mesh and 'mat/a' in the second, all faces end up spelled 'mat/a'. A per-corner / per-face array one mesh lacks gets the stream
default on that side, except channel-0 face parameters, which Hammer always stores (the side without gets its default
mapping).

**Streams of the two meshes [D]** (read 2026-12-23, 20261112; port `lib/mesh/stream-table.ts`). 0x180c93c60 first runs
0x180ccbef0(this table, other table, message) on the vertex (+0xe0), corner (+0xb30), subdivision (+0x1570), edge
(+0x1fb8) and face (+0x2a08) tables; any failure returns 0 before anything changes. Per stream of the other table (type
group 0..4, slot 0..5), found in this one by channel and name (V_stricmp, any group):
- not there and none of the group's six slots free: `Too many streans of this type (%s:%d)`;
- another group: `Mismatched stream types (%s:%d)`; other flags (+0x1c): `Conflicting data state flags (%s:%d)`; other
  location (+0x18): `Conflicting vertex buffer location (%s:%d)`; both bound to subdivision streams of another source or
  group (+0x10, +0x14): `Conflicting subdivision info (%s:%d)`. %s:%d = the other stream's name and channel.

Standard and paint streams never differ: the .vmap loader (0x1815df520 and siblings) takes a standard stream's flags
from the table 0x18181a4f0, and PostLoadFromFile 0x1809a2aa0 runs EnsureStandardStreams 0x1808b5eb0, which gives the five
paint streams flags 1 at location 1. So a conflict needs streams of an imported mesh (`PolyMesh.cornerLayout`, which
`lib/vmap/corner-layout-reader.ts` also reads back from a file; before, such a stream was lost on the first rebuild after
a load). The loader drops a stream whose row count is not the array's.

A stream only the other mesh has is added with **its** default (0x180ccfc70), filled into this mesh's rows (0x180c8c100);
one only this mesh has fills the merged-in rows (0x180c943d0). Defaults: the extra attribute table 0x181769da0 (Tint
1,1,1,1, BlendParams and BlendParams1 0, DetailWeight 1 when painting made it), 0 for a stream that came from a file or an
import. On a mesh with a subdivision level the table's defaults hold for all five table streams, PerVertexLighting
(1,1,1,0) and DetailWeight 1 included: 0x1808b5eb0 (load) and the level setters 0x1808e67f0 / 0x1808e6460 run
0x1808b6ab0, which passes each one there through AddExtraAttributeStream (`withTableDefaults`; it outlives the level).

The rows are matched by CUtlString::operator== (0x180c943d0 and siblings), not V_stricmp: the other mesh's 'Speed' shares the
slot of 'speed' without a conflict, and its values are lost to this mesh's default (`mergeSlot`).

Subdivision samples: a stream bound on this side only leaves the other's corners without a block (0x180c958a0 appends
null: drawn as the corners' lerp, saved as zeros); one bound on the other side only is added, and this side's corners
with a level get default blocks (0x1808b5a80, before the other's rows are appended). One bound on neither (this mesh
subdivided, the other painted) is bound by the material refresh for Tint / BlendParams / BlendParams1 only, with default
blocks on both sides. Not ported: the refresh also removes those three when no material of the merged mesh asks for them.

New corner rows of every other mesh op take the same defaults (OnEdgeAdded 0x180ce1340 → the containers' own default;
`EditMesh.defaultCorner`; it gave 0 for Tint before). Tests: stream-table.test.ts, material-list.test.ts,
corner-layout-reader.test.ts.

`mergeMesh(first, second, flags, needs)` is CMapMesh::MergeMesh:
the dynamic-reflection check through `needs` (features/materials/dynamic-reflection.ts: the material's own int
attribute, else the shader's value above, from thumbsrv /material; a material the browser cannot fetch reads as
absent = 0), the merge, flag 1 `weldAllVertices` (MergeVerticesWithinDistance over every vertex in dense order — the
vertex store's GetAllElements 0x1802ca760 walks the dense records — 0.001, no connect, average). The commands wait for
the materials' shaders before merging; the Bridge tool finishes its set-up when they arrive. The tool ignores vf
0x808's result [D]: 0x1802dca20 (edges) / 0x1802dc3c0 (faces) append the list after the call
whether it was remapped or not, so a refused merge leaves the working copy unmerged and the second mesh's handles as
they were, read in the first mesh: one that resolves there (index < table size, live, same serial) names one of the
first mesh's elements, one that does not is skipped (0x180cbb560 swaps it for the invalid handle; FindBoundaryEdgesOfFaces
likewise). state[1] stays set, so the commit (0x1802dd8e0, param 4) still deletes the second node. The browser does
the same (`setupBridge`; `edgeHandle` / `edgeOfHandle` / `faceHandle` / `faceOfHandle` / `resolveHandle` in
lib/mesh/half-edge-order.ts).

**Merge Meshes** (ToolFaceSelection/MergeMeshes, CToolPolyFaceSelection::Cmd_MergeMeshes 0x180384e80): undo "Merge
Meshes" on CSelection (no merge descriptor); GetSelectedFacesByMesh; fewer than two meshes → "Nothing to merge, all faces
belong to a single mesh" (level 4); the first mesh marked; for each other mesh in order 0x180b1af90(doc, first, it,
flags 1, delete 1, no lists but its selected faces as param 9, no message); each success appends those (mapped) faces
to the first mesh's; 0x180922b70(face set, first mesh, faces, 1, 0) makes them the face selection; every mesh merged →
"Successfully Merged %i meshes" (r8d = the mesh count, level 5), else "Failed to merge one or more of the meshes
containing the selected faces" (level 4). Port: `features/mesh/merge-meshes.ts`: the faces are carried as handles, as
Hammer does (the first mesh's own, then each merge's param 9 list as handles of the merged mesh, taken before the
weld; the merge copies the first mesh's table and the weld edits it in place), and resolved in the final mesh for
0x180922b70, so a face a weld removes drops out (its serial was bumped, so not even a reused slot resolves it).

### 4.24 BevelVertices, the vertex tool's Bevel (F) [D] (build 20261112 addresses, read 2026-12-04)

- **Handler 0x1803952a0:** distance = the grid size. Undo "Bevel edges" (sic). ClearHoverComponent, then the vertex
  selection RemoveAll. Per mesh (GetSelectedVerticesByMesh): CMapMesh::BevelVertices 0x1809aa460 → for each vertex
  BevelVertex(v, removeVertex 1, distance). The out vertices are the cuts; the faces round them are world-aligned
  (0x1808ddfd0) and the cuts selected (mode 2, add).
- **BevelVertex with remove = 1:** each edge at v is split `distance` from v (clamped to the edge), each face at v is
  split between its two cuts, then RemoveVertex(v, 1) and AddFace(the cuts, reversed) with no template face. A reused
  free half-edge takes its twin's corner row. AddFace refuses fewer than 3 vertices, so an open corner (two cuts) gets
  no cap: an open quad's four corners give an octagon; a box corner gives three pentagons and a triangle cap.
- The drag extrude (§4.11a) runs the same BevelVertex with remove = 0, which keeps v.
- Port: `lib/mesh/bevel-vertices.ts` (shared with `extrude-vertices.ts`), `features/mesh/vertex-commands.ts`.

### 4.25 Merge Edges, the edge tool's Merge (M) [D] (build 20261112 addresses, read 2026-12-04)

- **Handler 0x18036d040:** fewer than 2 selected edges → "Must select at least two edges to merge". Undo "Merge
  Edges". 0x180b1bd60 → the driver 0x180b18a70 in mode 1, shared with the Bridge command (§4.22): more than two
  meshes → "All selected edges must belong to at most two different meshes"; two meshes → mergeForBridge (MergeMesh
  §4.23) and A/B = each mesh's edges; one mesh → the Bridge split into two connected sets. Then
  CMapMesh::MergeEdges(A, B, 1.0).
- **Fallback** when that fails: the selected edges' vertices go through 0x180b1c2b0 (§4.8b) at 0.1 without averaging,
  into a set of their own; the result is the edges with both ends among the out vertices, and the driver's message
  is dropped. Final failure → "Could Not Merge Edges: %s". Success: the edge selection becomes the merged edges.
- **MergeEdges 0x1809b5580:** |A| ≠ |B| → "The two sets of selected edges do not contain the same number of edges:
  %i != %i". Pairing 0x180cbaa20: every edge open → orderBridgeChains 0x180ca7f70; otherwise each A edge takes the
  first remaining B edge sharing a face whose matched vertex pairs are each one vertex or joined by an edge
  (0x180cce1a0), swap-removed. Missing pairs → "Closed edges must belong to the same face and their vertices must be
  connected by other edges". A refused pair whose edges share a face → "Cannot merge open edges from the same face".
- **Per pair 0x180cd09a0:** matchVertices 0x180cc1a20: hA, hB = the faceless halves (0x180cc74c0), else the halves in a
  shared face; P = (head hA, tail hB), Q = (tail hA, head hB). Blend at t = 1 (B's positions). Zip 0x180cd0210: open
  edges sharing the opposite face, or a common head or tail, are refused; then P with (next hA, hB) and Q with
  (hA, next hB) are tested and run through 0x180cd1860(vA, vB, openA, openB, out, test), whose test flag skips the
  splice and removes the temporary triangle again.
- Port: `lib/mesh/merge-edges.ts`, `features/mesh/edge-merge-command.ts`; `FullEditMesh.mergeVerticesAt` (test mode),
  `half-edge-split.ts` `collapseAllowed` / `spliceVertices(test)`.

### 4.26 Dissolve, Fill Hole and face Collapse [D] (build 20261112 addresses, read 2026-12-05)

Port: `lib/mesh/dissolve-command.ts`, `lib/mesh/fill-hole.ts`, `lib/mesh/collapse-faces.ts`; commands in
`features/mesh/edge-op-commands.ts` and `features/mesh/face-op-commands.ts`.

#### Edge Dissolve / DissolveAgressive [D] (handler 0x18036c7f0)
- Bound to ToolEdgeSelection/Dissolve and /DissolveAgressive; the argument is DissolveEdges' remove-vertex condition: 2 / 3.
- Empty edge set (set vf 0xd8) → nothing. Undo "Dissolve edge". Per mesh: MarkElement, CMapMesh::DissolveEdges 0x1809af980
  (= `add rcx,0x498; jmp 0x1808cbcf0`, no CMapMesh op) with coplanar 0.
- Then if the polygon mesh's face count (+0x88) is 0: node vf 0x4f8 = GetMapDoc(false); non-null → 0x180880d70 →
  0x18088efb0(doc, node, 3): the mesh node is deleted (same delete as instance replace / bridge two meshes).
- After all meshes: tool vf 0x1e0 (ClearHoverComponent), set vf 0xb8 (CSelectionSet::RemoveAll 0x1800bc190): selection cleared.
- cond 2 / 3 in 0x1808cbcf0 (closes "not traced" in §4.5): per end vertex with exactly 2 edges, 0x1808b1460(v, 2) gives
  both edges; IsEdgeOpen(first edge); AreEdgesColinear(e0, e1, 5°). cond 1: colinear; cond 2: colinear OR first edge
  not open; cond 3: always. dissolve-edges.ts already matched; unchanged.

#### Edge Fill Hole = CreatePolygonFromEdges [D] (handler 0x18036bda0)
- Empty set → nothing. Undo "Create face". Per mesh MarkElement; per selected edge in order
  CMapMesh::CreateFaceInEdgeLoop 0x1809af1e0 (own op "CreateFaceInEdgeLoop" per edge). Then tool vf 0x178 (refresh).
  Selection untouched (no half-edges are added, edges keep handles); new faces not selected. No messages.
- 0x1809af1e0: 0x180ca8910(h, &face); success → 0x180cc7710 → 0x180cc7750(h, face) = the face across h from the new face,
  then 0x1809bad30(mesh, [that face], 3, [new face], 0): texture params wrapped on every channel, corner UVs not recomputed.
- 0x180ca8910 (scope "CreateFaceInEdgeLoop"): F = face(h) else face(twin h); none → false. 0x180c8fbf0(h, &face, 0);
  then CopyFaceMaterialIndex 0x180ca7c10(F, face) (op scope "CopyFaceMaterialIndex"; copies the material index when both
  are ≥ 0, flags the new face 0x80).
- 0x180c8fbf0: h' = 0x180cc4300(face invalid, h) = h if face(h) invalid, else twin if its face invalid, else invalid →
  false. Vertices = heads of h', next(h'), … until h' again; CPolygonMesh::AddFace 0x180c8f8b0 → 0x180c8e7c0(verts, n,
  &face, 0). First half-edge of the new face = h' (last added = tail(h')→head(h')). Corner rows: reused free half-edges
  copy their twin's row → new corner at head(x→y) = neighbour's corner at x. Face row = stream defaults.
- Enable rule [D] (2026-12-23, 20261112): the command entry (0x1803686b2..0x180368735: execute slot +0x180 and flag +0x2c
  bit 0, nothing at the predicate +0x38) has no enable callback, so the key always reaches the handler. The panel button
  (UpdateFromSelection 0x18027e280) and the context menu item (vf53 0x18036b500) are enabled when at least one selected
  edge is open (0x180916ba0 → 0x180cce330). Port: `tools/panel-enable.ts`, `context-menu/mesh-menus.ts`.
- Former port difference, since fixed: clip-plane.ts caps now go through fill-hole.ts createFaceInEdgeLoop (0x180c8fbf0),
  so the cap's first half-edge is h' (test `clip-mesh.test.ts` "SplitByPlane caps start at the open half").

#### Face Collapse [D] (handler 0x1803830b0)
- GetSelectedFacesByMesh; no mesh → nothing (no vf 0xd8 test). Undo "Collapse face". Per mesh MarkElement,
  CMapMesh::CollapseFaces 0x1809ab480(faces, out null). Then face set vf 0x98 = vf19 0x1800bb570 (drop invalid handles;
  surviving selected faces stay selected) and tool vf 0x178. No node delete, no message.
- 0x1809ab480 op "CollapseFaces": per face in list order CollapseFace 0x180ca0f50 (one face at a time, not connected sets;
  no CollapseEdges / CollapseEdge). Valid survivors appended to out.
- 0x180ca0f50 scope "CollapseFace": invalid face → false. Vertex list = heads from the first half-edge (loop[1..], loop[0]).
  0x180c962d0 → 0x180c96400: every vertex stream averaged in float32, w = (float)1/n, s += x·w in list order
  (float, float2 0x180c96740, float3 0x180c968d0, …). 0x180ca0b40 collapses; success → 0x180cdcab0 writes the averages.
- 0x180ca0b40: cur = first; per later v: FindHalfEdge(cur→v) 0x180cba260 (none → skip), lower-handle half,
  core 0x180c9e450 → cur = new vertex; invalid result → break. Returns cur.
- Adjacent selected faces: the later face, now through the earlier survivor, takes it along (one point for both).
- Corner rows after the core: in each face of the collapsed edge x→y the merged vertex keeps x's row (the half-edge into x
  survives, the pair is freed) [D 2026-12-16: the core writes no row itself; its triangle merge 0x180cd0d00(a = next h,
  b = next next h) adds the new pair with AddEdge(src twin(a), twin(b)): corners copied from the halves it replaces,
  edge row from twin(a) then twin(b), so the merged edge keeps b's row, the edge from x to the triangle's third vertex].
  The same rule holds for every caller of the core (CollapseEdge 0x180c9f8e0, MergeVertices, CollapseFace):
  FullEditMesh.collapse / moveEdgeRows (edit-mesh-full.ts) port it once. EditMesh.merge keeps `keep`'s
  corner in both faces (right for MergeVertices t=0, which rewrites both); collapse-faces.ts restores the twin face's row.

### 4.27 Detach, Extract and Quad Slice [D] (build 20261112 addresses, read 2026-12-05)

Commands in `features/mesh/face-op-commands.ts`; the panel spin boxes and preview flag in
`features/mesh/quad-slice-panel.ts`; the preview in `features/mesh/components/QuadSlicePreview.tsx`. The result
selection filter 0x1808dfac0 and the follow-up reads (Extract parent and world-bounds pivot, preview, BevelFaces
subdivision order) are in §4.29.

#### Detach (N), handler 0x1803849f0 [D]
- Guard: GetSelectedFacesByMesh gives >= 1 mesh. Undo "Detach Faces". Clears the face selection (set vf 0xb8).
- Per mesh: CUndoManager_MarkElement; CPolygonMesh::BevelFaces 0x180c981a0(faces, n, bSides 0, outCaps (n slots), 0, 0, 0).
  This is §4.12 without step 5 (sides). Caps keep face data, corners and edge data. Originals RemoveFace(f, 0), then the U and N
  vertices left without edges are removed. Faces of the selection that share an edge stay joined. Faces that touch only at a
  vertex each get a fresh copy of that vertex.
- Subdivision levels (BevelFaces, after the topology): per cap in input order, l = 0x180d03b60(cap), then round the cap's
  half-edges from the first, the face across each edge (0x180cc7750) gets 0x180d08150(l). For Detach those faces are the
  neighbouring caps. For Extrude the same loop covers sides AND caps across internal edges. `extrude-faces.ts` orders the
  sets the same way (§4.29 "BevelFaces subdivision-level order").
- 0x180922b70(face set, mesh, outCaps, mode 2 = add, 0): only handles that resolve and pass 0x1808dfac0(face, 3, 1) are
  added: face flags & 3 == 0 and the face's material is visible (0x180ccf5b0). Then tool vf 0x178.
- Panel enable: >= 1 face.

#### Extract (Alt+N), Cmd_Extract 0x180384de0 [D]
- Guard: the tool has a view with a document (tool+0xf0 → +0x138, +0x10). The handler does no face-count check (the button
  needs >= 1 face). Undo "Extract Faces". Calls 0x180b1a920(doc, face set, null):
  1. 0x180b19f90: per mesh with selected faces: clone = 0x18085f930(node, 0), a factory node of the same class plus
     vf 0x3d8 CopyFrom (all properties, transform and the mesh with its handles). When vf 0x770 IsKindOf("CMapMesh") holds,
     the clone's faces in handle order (from handle 0, free entries skipped) that are NOT selected go to
     CMapMesh::DeleteFaces 0x1809af800 (op "DeleteFaces", RemoveFace(f, 1) in order). Then 0x1809b5fc0 puts the pivot at
     the centre of the world bounds (vf 0xa0 matrix, 0x1808bfb10, vf 0x460), then 0x1808670d0(0). The clone joins the list.
  2. 0x180b1a6c0: per source mesh: if every face is selected → node deleted (0x180880d70 → 0x18088efb0(doc, node, 3)).
     Otherwise MarkElement, DeleteFaces(selected), and the node is deleted only if no vertex is left (polymesh+0x18 == 0).
     Then the set is cleared (vf 0xb8).
  3. Set vf 0x220 (begin), vf 0xb8 (clear). Per clone: 0x1808794d0(doc, node, null). That adds it under
     0x180931a60(doc+0x98)'s node (vf 8) or else the world (doc+0x88) [D] (2026-12-11; was [I]: what doc+0x98 is):
     doc+0x98 is the document's active stack of edit scopes (instances, prefabs, deformers): 0x180931b80 tests it empty,
     0x180931a60 returns its top, 0x18088bc60 / Cmd_ExitActiveEditScope 0x180143e00 pop it with "Deactivate %s".
     Port: face-ops.ts extract → newNodeParentOf (instance-index.ts), already matched (test instance-index.test.ts
     newNodeParent). It assigns an id if it has none
     and joins the document. Then 0x18086e270(undo, node+200, 1): the undo creation record [D 2026-12-23]: a type-2
     entry, whose undo is SetParent(0) (0x18152bb50), so the Ghidra name RecordRemoved is wrong. Then, after the set's
     clear (vf 0xb8), set vf 6(node) with mode 2 = add (r8d at 0x180b1a9a0..0x180b1a9e2) → vf 7 0x180923280: all the clone's faces
     in handle order that pass 0x1808dfac0(face, 3, 1). Then vf 0x228.
- So after Extract the selection is every face of the new node(s). The new node is a full copy: same name, properties,
  material list and visgroups, with its origin moved to the bounds centre.

#### Quad Slice (Ctrl+D, panel "Slice"), Cmd_QuadSlice 0x1803817f0 [D]
- Parameters: cutsU = tool+0x4a0, cutsV = tool+0x4a4, cornerAngle = 60.0f (0x42700000, a constant).
- The cuts come from the face panel's "Quad Slice" group: spin boxes X (UI+0x68) and Y (UI+0x70), range 0..64, default 1
  (BuildUI 0x180283900). Slot UpdateSubdivisionPreview (static metacall 0x180084bc0, case 0):
  - the Slice button (UI+0x78) is enabled only when X >= 1 or Y >= 1;
  - when (X, Y) != (1, 1), tool+0x4a8 = 1 (the preview flag). The slot never clears it;
  - when either value changed, the tool cuts = (X, Y) and tool vf 0x178 runs.
  - [D] (2026-12-05) The ctor (inlined in CreateTools 0x180337900, at 0x1803383d2) writes +0x4a0 = 1 and the qword
    +0x4a4 = 1, so cuts start (1, 1) and the preview flag +0x4a8 = 0. Deactivate (vf23 0x18037bb90) does the same as
    the end of Cmd_QuadSlice: cuts (1, 1), both spin boxes setValue(1) (and the panel's tool, vf 0x178 if changed),
    +0x4a8 = 0. The port already matched (quad-slice-panel.ts).
- Guard: face set present and (cutsU > 0 or cutsV > 0). There is no face-count check. Undo "Quad Slice".
  GetSelectedFacesByMesh, clear the selection (vf 0xb8), tool vf 0x1e0 [D] (2026-12-10; decompile lines 46–48 of
  0x1803817f0): slot 60 of the face tool's vtable 0x181e3cff8 is `CToolPolyFaceSelection::ClearHoverComponent`
  0x18037f130: when a hover mesh is held (+0x488) it calls 0x1809b6080(mesh, hover face +0x490, 0) (mesh vf 0x828
  when mesh+0x3bac is set), resets the hover handle (0x180925380 / 0x1809253a0), +0x238 = 0, then vf 0x178. Port
  changed: `quadSlice` (features/mesh/face-ops.ts, split out of face-op-commands.ts) now clears the store hover
  before the op, as Dissolve / Connect / Bevel already did; test in face-ops.test.ts.
- Per mesh with > 0 faces: MarkElement; CMapMesh::QuadSliceFaces 0x1809b6340 → CHammerPolyMesh 0x1808e2db0(faces, U, V,
  60, out); 0x180922b70(set, mesh, out, 2, 0) adds the filtered results.
- Afterwards: cuts reset to (1, 1) (vf 0x178 if they changed), both panel spin boxes setValue(1) (the panel's tool too),
  tool+0x4a8 = 0, vf 0x178.
- 0x1808e2db0: op "QuadSliceFaces". Per face, the vertex list 0x1800bf5a0. With 4 vertices they are the corners. Otherwise
  the corners come from 0x180caf320(face, angle), and the face is sliced only if that gives 4. Slicer:
  0x180cd4840(face, corners, U, V, out, 0, 0, 0, 0, 0). On success it appends its new faces, then the face itself
  (0x18017d180). Then 0x180ccfa80(out, n, 0x10) ORs 0x10 into the op face flags.
- 0x180caf320(face, angle, out): needs a position stream; angle clamped to [0, 180] (maxss 0 / minss 180, so NaN → 0);
  c = V_cosf(angle · 0.017453292) [D 2026-12-16: tier0 V_cosf 0x180007f50 → cosf 0x1802e0ea0, ported bit-exact as
  `crtCosf`, `quad-slice-faces.ts` `cornerCos`; I_CLOSED_G22_CORE.md §1].
  Walk the face's half-edges h from the first one, with prev p and next n: A = head(p), B = head(h), C = head(n).
  d1 = norm(B − A), d2 = norm(C − B): float, len² x+z+y, 0x180bfcdf0 outside [1e-17, 1e17], zero for length 0.
  B is a corner when dot(d2, d1) (x, z, y order) <= c. The walk stops when next == first.
- [D] (2026-12-10) Failure part-way: 0x1808e2db0 passes its own out list to 0x180cd4840 (param_6) and ignores the
  result. 0x180cd4840: 0x180cb5db0 maps the corners to the face's half-edges in loop order (fails → return 0, nothing
  done); the four side chains are built (0x180d6d970) BEFORE any pass; scope "QuadSliceFace"; pass 1
  0x180c8e070([Y1, Y2], cutsU, &crossChains, out), pass 2 0x180c8e070([X1, cross…, X2], cutsV, null, out), each
  appending its split faces straight into out; only after pass 2 succeeds 0x18017d180(out, face). 0x180c8e070
  returns 0 only at its guard (fewer than 2 chains, or a chain whose mesh pointer is 0 / differs: a chain
  0x180d6dc80 could not fill); a failed split inside a pass breaks that cross line only and the pass still returns
  1. So a failed pass 2 leaves pass 1's faces in out, without the face. Port changed: quadSliceFace (quad-slice.ts)
  appends into the caller's out (quad-slice-faces.ts passes its list), X chains checked only before pass 2. With
  the port's chains, pass 2's guard cannot fail once pass 1 ran (X1 / X2 share their corners with Y1 / Y2).
  Perf (2026-12-10, node micro-bench, 25 runs, quad grid; p95 / max): 2 500 faces: QS 1 face 4x4 14.4 / 18.7 ms, QS 100
  faces 2x2 24.0 / 26.3; 10 000 faces: 51.8 / 67.1, 66.9 / 67.2. At 40 000 faces in one node every mesh op is 200+ ms:
  the cost is the shared FullEditMesh build / toPolyMesh / op-face-flags finish (O(mesh)), not the slicer.
  2026-12-10 lazy EditMesh (PERFORMANCE.md "Mesh ops"), mapped grid p95: QS 1 face 5.9 / 42.4 / 84.1 ms and QS 100
  faces 35.2 / 190.2 (noisy) / 131.8 ms at 2 500 / 10 000 / 40 000 faces (before: 26.1 / 101.6 / 389.7, 42.7 / 140.2 / 592.7).

#### Port
- web/src/lib/mesh/detach-faces.ts: detachFaces, extractFaces.
- web/src/lib/mesh/quad-slice-faces.ts: quadSliceFaces, faceCorners, QUAD_SLICE_CORNER_ANGLE.
- Extract reuses deleteFaces (bridge-faces.ts) and recenter (clip-mesh.ts). recenter uses local bounds, while
  0x1809b5fc0 uses world bounds; they differ only for rotated nodes.

### 4.28 Split and Collapse edges [D] (build 20261112 addresses, read 2026-12-05)

Port: `lib/mesh/split-edges.ts`, `half-edge-rip.ts`, `rip-edit-mesh.ts`, `lib/mesh/collapse-edges.ts`; commands in
`features/mesh/edge-op-commands.ts`. §4.4 lists CollapseEdges at its 20261124 address; in 20261112 it is 0x180ca04c0.

#### Split [D] (ToolEdgeSelection/Split, handler 0x18036d3f0)

- Handler: GetSelectedEdgesByMesh. Per mesh ClassifyEdgeChain 0x180c9c830(all selected edges, out = null)
  → 0x180c9b450; result must be 2 (list) or 3 (loop), else status (0x18089c2e0, level 4)
  "Split: Edge selection must contain only edge lists or loops" and return (no undo). No edges → nothing.
  Then UndoRecordStateWithDesc "Split Edges", set vf 0x220 (bracket), vf 0xb8 (clear); per mesh MarkElement,
  0x180cdea20(polymesh, edges, n, outA, outB), SelectEdges(outA, 2), SelectEdges(outB, 2); vf 0x228.
  No enable rule in the handler; no node deletion.
- 0x180cdea20: CPolygonMeshOperationScope "SplitEdges" round 0x180cddfa0(topology = polymesh+8, ...).
- 0x180cddfa0: outA/outB = n invalid handles. Sets = 0x180cb04b0 (connected sets). Per set:
  code = 0x180c9b450(set, &ordered); ordered half-edges → their full edges (lower handle, taken BEFORE the split).
  code 2 → 0x180cdd0e0(ordered, A, B); code 3 → 0x180cddd60(ordered, A); else skipped. On success, per ordered k:
  j = first input index with input[j] == full(ordered[k]); outA[j] = full(A[k]); outB[j] = (code 3) ? input[j] :
  full(B[k]). Returns true if any set split.
- 0x180c9b450 output walk: start = set[0] (loop) or the half the classifier's first walk turned onto at a dead end
  (list; later turn wins unless the tracked half is already set[0]/set[1]); push h, h = successor (0x180caeff0) until
  successor == twin(h) or back at start.
  A loop is then turned over when its other side touches fewer faces (§4.11d Chain order).
- 0x180cdd0e0 (list H0..Hn-1): A = [prev(H0) (0x180cbd530), H0..Hn-1, next(Hn-1)]; B = [prev(twin Hn-1),
  twin Hn-1 .. twin H0, next(twin H0)], both built first. Rip 0x180cdf030 on each consecutive pair of A, then B,
  slots written back. A[k] = slot k+1, B[k] = slot n-k. Returns 1.
- 0x180cddd60 (loop): C = H; rip (C[i], C[(i+1)%n]) for i = 0..n-1, slots written back; out = C. Returns 1.
- Rip 0x180cdf030(topo, &ret, a, b, &slotA, &slotB), v = head(a) = tail(b):
  1. face(a) or face(b) invalid, or head(a) != tail(b) → invalid, nothing. next(twin b) == twin a with both twins
     faceless → invalid, nothing.
  2. listener +0xc0 vf 0x30 (faceChanging) on face(h) for h round v (out(v) 0x180cc3ed0, next 0x180cc70b0).
  3. nb = next(b), pb = prev(b), na = next(a), pa = prev(a), u = head(pa), w = head(b).
  4. n = AddVertex(src v) 0x180c92610 (listener copies vertex data).
  5. 0x180ca4eb0 = AddEdge 0x180c92190(src0, src1) + heads: e1 = u→n (src a, twin src twin a);
     e2 = n→w (src b, twin src twin b).
  6. out(v)=b, out(n)=e2, out(w)=nb, out(u)=e1; first(fa)=e1, first(fb)=e2; face(e1)=fa, face(e2)=fb;
     next(pa)=e1, next(e2)=nb; na==b ? next(e1)=e2 : (next(e1)=na, next(pb)=e2).
  7. face(a)=face(b)=face(twin e2)=face(twin e1)=invalid; next: a→b→twin e2→twin e1→a.
  8. x = e1; while x != twin e2: head(x) = n; x = twin(next(x)).
  9. face(twin a) invalid → 0x180cd7cf0(GetFullEdge(a), 1); same for b.
  10. slotA = e1, slotB = e2, ret = n.
  Helpers: 0x180cc27d0 head, 0x180cc7bd0 twin, 0x180cc2b60 face, 0x180cc3ed0 vertex out, 0x1803d1b20 invalid.
- Result: list → both sides get new vertices/edges, old chain edges and interior vertices removed; at each end the
  two end faces' corners tear off too (end vertex keeps the faces beyond; prev(H0)/next(Hn-1) and their twin-side
  counterparts are doubled). Loop → only the face side is torn off; old edges stay (= outB). Positions unchanged.
- Port: lib/mesh/half-edge-rip.ts (ripVertex), rip-edit-mesh.ts, split-edges.ts (walkChain, splitRefusal,
  splitEdges).
- [D] (2026-12-10) CPolyEdgeSelectionSet::SelectEdges 0x180919910(set, mesh, list, mode): invalid / freed handles are
  dropped (0x180925370 makes the element records); mode 5 = test only; else set bracket vf 0x220, mode 1 = clear then
  2; then 0x1803766b0(set, elems, n, mode, 0), bracket end vf 0x228. 0x1803766b0 mode 2, flags 0, per element in
  order: vf89 0x1809185e0 (element valid 0x1809256a0, node has a parent, node vf 0x7f0) must pass; an element
  already in the set (RB-tree 0x1800c0a40) is skipped (moved to the front only with flags & 2 and n == 1); else
  appended at the tail and added to the tree. Port already matched (add in order, no repeats); the repeat test now
  uses a Set instead of a linear scan.
  Perf (p95 / max, 25 runs): list of 100 edges, 2 500 faces 13.5 / 15.8 ms; 10 000 faces 68.2 / 70.9 ms.
  2026-12-10 lazy EditMesh, mapped grid p95: 7.7 / 92.1 (noisy) / 113.9 ms at 2 500 / 10 000 / 40 000 faces (before 27.0 /
  107.5 / 2 102.8).

#### Collapse [D] (ToolEdgeSelection/Collapse, handler 0x18036ee40)

- Handler: set vf 0xd8 (IsEmpty) → return. Undo "Collapse edges"; GetSelectedEdgesByMesh; vf 0xb8 (clear) BEFORE the
  loop; per mesh MarkElement + CMapMesh::CollapseEdges 0x1809ab400 (op "CollapseEdges" → CPolygonMesh::CollapseEdges
  0x180ca04c0). Then tool vf 0x178. Selection ends empty; no message; node never deleted.
- 0x180ca04c0 (the §4.4 address 0x180ca04b0 is 20261124):
  1. sets = 0x180cb04b0(edges).
  2. For every set first: verts = 0x180cbefa0(set) (per edge tail/head of its full edge 0x180ccb7f0, unique, first
     appearance); accumulator 0x180c962d0 → 0x180c96400 (float32: w = 1/n, s += x·w in order) over all 5 vertex streams.
  3. Per set, per edge in list order: 0x180c9f8e0(edge, 0.5, &newV, &renames) (CollapseEdge: vertex blend tail→head
     at t (0x180ccc550), corner blends in the edge's two faces (0x180ccc740 ×2), core 0x180c9e450). On success each
     rename (old +0x0 → new +0x10, stride 0x20) replaces the FIRST equal entry of the set list; valid newV → survivor.
  4. Survivor valid → its vertex row (vertex rec +0x10) gets the averages: 0x180cdbb70/bc70/bda0/bf40/ba60.
  So one edge → midpoint; a connected set → mean of its distinct vertices; corners = the chain of 0.5 blends.
- [D] (2026-12-10) The core's rename list 0x180c9e450 param_5 (entries {old +0x0, new +0x10}, 0x180baffb0 at
  0x180c9f5eb / f606 then f680 / f69b): for collapsed half-edge h, when next³(h) == h (a triangle) a = full(next h),
  b = full(next next h) (GetFullEdge 0x1800c50a0), likewise on twin(h); 0x180cd0d00(a, b, &new) merges each pair
  after the collapse and, on success, (a → new), (b → new) are appended, face side first. new = full edge of the
  surviving half, or invalid when 0x180cd0d00 removes the merged edge (faceless both sides, 0x180cd7cf0(e, 1)).
  No other entries: every other edge keeps its handle (its end moves to the survivor). Port already matched:
  naming edges by vertices turns a and b into (survivor, x) = the merged edge, kept edges likewise, and a removed
  edge no longer exists (like the invalid handle, its collapse fails and is skipped). collapse-edges.ts now keeps
  the renames as a vertex alias resolved when an entry is reached (was: rewrite the whole list per collapse,
  O(n²) per set) and setVertices uses a Set.
  Perf (p95 / max, 25 runs): 2 500 faces: 1 edge 10.4 / 13.1 ms, chain of 100 18.9 / 19.0, 100 separate 11.3 /
  14.6; 10 000 faces: 48.1 / 54.5, 84.4 / 89.3, 55.6 / 71.3.
  2026-12-10 lazy EditMesh, mapped grid p95 at 2 500 / 10 000 / 40 000 faces: 1 edge 4.9 / 57.3 / 56.0 ms (before 21.7 /
  94.1 / 1 924), chain of 100 26.3 / 65.3 / 130.9 (25.3 / 136.9 / 948), 100 separate 11.7 / 32.7 / 49.1 (17.8 / 88.3 / 475).
- Port: lib/mesh/collapse-edges.ts.

### 4.29 Follow-ups: face visibility test, clipper caps, BevelFaces levels, Extract parent, Quad Slice preview [D] (build 20261112, read 2026-12-05)

#### Fix: clip-plane.ts cap = shared createFaceInEdgeLoop (fill-hole.ts)
capLoop removed; ClipFacesByPlane caps call fill-hole.ts createFaceInEdgeLoop (0x180c8fbf0): AddFace of the heads from
the open half h', so the cap's first half-edge is h' (was prev(h')); corners unchanged (twin rows).

#### Face visibility test 0x1808dfac0(polymesh, face, flagMask, bTestMaterial) [D]
Returns false (face fails) when:
1. the face handle is invalid / freed;
2. faceData "flags:0" (slot +0x2fda, int stream, only when that slot is type 4 and present) & flagMask != 0. Callers pass
   flagMask 3: bit 0 (1) = quick-hidden, bit 1 (2) = hidden by a face selection set (Hide on a saved set: CPolyFaceSelectionSet
   vf77 0x180923780 → CMapMesh::SetFaceFlags(face, 2, !show)). Bit 0 writer: CPolyFaceSelectionSet::vf94 0x18091f650, only for
   a set with +0x60 == 1, → 0x180923ce0(added, 1) / (removed, 0) → CHammerPolyMesh::SetFaceFlags 0x1808e6030(faces, 1, on)
   [D]; +0x60 == 1 marks a quick-hide set [D] (2026-12-11; was [I]): the ctor 0x18091b830 stores its second
   argument at +0x60; every direct ctor call passes 0 (edx = 0 at 0x1802e9f81, 0x180337f2a, 0x180384534, 0x180384706,
   0x18089c62d, 0x18089d53a, 0x18091b6b5, 0x18091f343, 0x180b1ac8b, 0x180b1b072, 0x180b1c0bd, 0x180b1c4e0, 0x180b1c86b,
   0x180b1cfbd); the only other path is the clone vf5 0x18091da60, which passes its argument, and the clones made with
   1 are the ones put in the manager's quick-hide list +0x90/+0x98 (0x18089dc60 line 34, 0x1808a2a50 line 118). So
   bit 0 is written exactly for faces added to / removed from the face quick-hide set. Port: quick-hidden faces are
   quickHide.f keys (docHiddenComp); test select-all.test.ts (a quick-hidden face is skipped).
   Bit 2 (4) is written by 0x180af39a0 and is not tested (mask 3).
3. bTestMaterial (arg 1): the face's material index (faceData slot +0x2fbc, type 4; invalid or ≥ material count
   +0x34a0 → −1) goes to 0x180ccf5b0(mesh, i): false unless i < slot count (+0x3448) and the slot flag word
   (+0x3450 table, entry i·0x10 + 8) & 5 == 0. So an invalid index fails too.
"Hidden materials" = those per-mesh material-slot flag bits 1 / 4, kept in the polymesh's material table (not a document
list, not ToolsVis). Written only by UpdateMaterialVisibility 0x1808fad80 (TOOLBAR.md §3): for an unselected mesh
(+0x1f0 == 0), hide when (mask & 1 and material attr tools.toolsmaterial) or (mask & 2 and MaterialFlags & 0x801);
bit = 4 for mapbuilder.blocklight materials, else 1; a selected mesh clears them. mask = mesh+0x39e4, set by
SetMaterialFilter 0x180893650 (and OnAddedToWorld): bit 0 = HideToolsMaterials() (0x180847480: !(ToolsMaterials &&
!ShowGameObjectsOnly)) or (world+0x2e15 tile-editor world && !visOnly); bit 1 = VisContributorsOnly.
Commands: HammerApp/ToggleToolsMaterials (Ctrl+Shift+F2), ToggleShowVisContributorsOnly, and ToggleShowGameObjectsOnly
(Shift+O; via HideToolsMaterials). Quick hide: HammerEditorSession/QuickHideSelection (H), QuickHideUnselected (Ctrl+H),
ShowQuickHide (U).

#### Follow-up (2026-12-05)

### BevelFaces subdivision-level order [D] (0x180c981a0, both Extrude and Detach)
Per cap k in input order:
1. The snapshot is written back onto cap k: per corner the face-vertex streams, the corner level (0x180cdad50(+0xb20,
   row, snapshot level)) and the subdivision blocks (0x180ca7220…0x180ca6f80), then the face data.
2. l = 0x180d03b60(cap k).
3. Round the cap's half-edges from the first: for the full edge (min(h, twin)), the face across (0x180cc7750) gets
   0x180d08150(l).
The faces across are sides and neighbouring caps. A later cap's step 1 restores its own snapshot, which undoes what
earlier caps gave it. So a cap ends with the level of the last later cap it shares an edge with (else its own), and a
side ends with its cap's level at that cap's turn.
Port: `extrude-faces.ts bevelFaces(m, faces, bSides)` is the one implementation. It applies the sets in that order and
skips sets onto later caps. Extrude = bSides true; `detach-faces.ts detachFaces` = bevelFaces(…, false).

### Extract: the new node's parent [D]
0x1808794d0(doc, clone, null). CopyFrom (vf 0x3d8, flags 0) copies no parent link, so the clone always goes to the
new-node parent: the top of the active-instance stack (0x180931a60(doc+0x98), vf 8; INSTANCES_OVERLAYS.md §2,
`newNodeParentOf`), else the world (doc+0x88). It never goes under the source's parent.

### 0x1809b5fc0 re-pivot [D]
- M = vf 0xa0 = CMapPoint::GetLocalTransform 0x1809eb280: angles +0xac and origin +0xa0 through 0x180bf51f0, no scale.
- 0x1808bfb10(mesh, …, &min, &max, M): every position-stream entry transformed by 0x180bfde00(M). The box starts from
  the first point transformed, or [D] (2026-12-10) from 0x1808d86e0's bounds transformed by 0x180bfc8d0 when they
  are valid; every point then widens it.
- 0x1808d86e0(polymesh, &min, &max) [D]: min = FLT_MAX, max = −FLT_MAX; only with subdivision data (+0x1b18 high
  byte != −1 and 0x180d04a30: +0x1b28 > 0): the cached box +0x351c / +0x3528, recomputed while invalid (min > max on
  an axis): per corner row i < +0x1110 whose level byte (+0x1b38)[i] is set, its displaced grid 0x180d03d80(corner
  +0x1118[i], …, max 0x121 points) widens the box. No leveled corner → stays invalid → start from the first point.
- 0x180bfc8d0(M, min, max, &outMin, &outMax): c = (min + max)·0.5, e = max − c, C = M·c (+ translation),
  E_i = |e.y·M[i][1]| + |e.x·M[i][0]| + |e.z·M[i][2]|, out = C ∓ E (float).
  Port changed: subdivision-frame.ts subdivisionBounds (computed fresh, not cached), detach-faces.ts repivot starts
  from transformBox(subdivisionBounds). Found while measuring: cornerDisplacedGrid recomputed cornerOffsets per
  call (O(faces) per corner); it now takes `off` (subdivisionBounds and raytrace-triangles.ts pass it): 10 000
  level-2 faces 2 004 → 7 ms.
  Perf (p95 / max, 25 runs): Extract 1 000 faces of 2 500: 20.0 / 22.0 ms, subdivided 38.1 / 38.4; of 10 000: 149.6 /
  161.1, subdivided 174.6 / 206.0 (bounds alone 7.4 ms; the rest is the two deleteFaces FullEditMesh passes).
  2026-12-10 lazy EditMesh + table-based refreshSubdivision, mapped grid p95 at 2 500 / 10 000 / 40 000 faces: Extract
  1 000 faces 23.7 / 44.9 / 151.3 ms (before 43.4 / 217.2 / 1 106), subdivided 91.7 (noisy) / 88.3 / 179.6 (62.4 / 344 /
  1 171), 1 subdivided face 45.4 / 41.3 / 150.6 (51.9 / 229 / 1 109). At 40 000 the rest is the two deleteFaces passes'
  table copies and recenter.
- c = (min + max) · 0.5.
- vf 0x460 CMapMesh::SetPivotPosition 0x1809a2170: op "SetPivotPosition"; M0 = transform; SetOrigin(c) (vf 0x88);
  M1 = transform; ApplyTransform(inverse(M1) · M0).
Port: `repivot(mesh, origin, angles)`; `extractFaces(m, origin, faces, angles = [0,0,0])`.
Browser meshes are in display space (angles applied, no scales, as vf 0xa0; lib/vmap/mesh-node-scales.ts):
- with the display verts, pass angles [0,0,0] (the transformed vertices are the display verts);
- with node-local verts, pass the node's angles;
- a node's own scales are in none of it: M has none, and the field is read by the collision build alone.

### Quad Slice preview [D] (render callback vf2 0x180380370 → 0x180380900)
- **When it draws:** in render pass `ctx+0x40 == 5`, after the face set's draw (0x18091f690), when tool+0x4a8 is set
  and cutsU > 0 or cutsV > 0.
- **Colour:** 0xfffafafa via 0x18141fdb0; RGBA bytes (250, 250, 250, 255).
- **Render state [D, 2026-12-10]:** 0x180380900 sets only the colour; its lines go through 0x1803807a0 →
  0x181415c20 in the current state. What runs before it in pass 5 leaves the context as the callback got it: the
  face-set draw 0x18091f690 calls 0x1808fa040 per mesh, and the hovered face (when 0x180925520(tool+0x478)) is one
  more 0x1808fa040; each pushes a render mode (0x18141e850) and pops it (0x18141e5c0), sets width 2 and back to 0
  (0x18141ff20), the layer and back to 0 (0x1812194d0), pushes and pops its transform; the debug draw 0x1808f91b0
  pushes and pops too. So the preview draws in the fresh CToolRenderContext (0x18140e900): width 0, layer 0, and
  the stack's base mode ctx+0x264 = the view's IToolRenderableViewHost vf2 0x18016e4d0 (CMapView vtable 0x181dfd618):
  **3 when view+0x88 is 0, else 0x1b** (1 with no view). Table 0x181a3e230: mode 3 flags 1 (wire material), 0x1b
  flags 0; both opaque, depth-tested, depth-writing, no depth bias, and with width 0 no D_THICK_LINES: 1 px lines.
  **Port changed**: `QuadSlicePreview.tsx` no longer turns depth writes off (1 px, depth-tested, opaque, as before).
  No new per-frame work.
- **Geometry, per selected face of each mesh:**
  - Corners as the slicer takes them: 4 vertices (0x1800bf5a0), else 0x180caf320 at 60 degrees, which must give 4.
  - P = 0x180ccb220(corners, node matrix vf 0xa0): the corner positions in the parent frame.
  - N = 0x180cc2c40(face, matrix): the Newell normal (0x180bfb320) of the transformed face positions.
  - Each P += 0.5·N.
  - 0x1803807a0(p0, p1, p3, p2, cutsU) and 0x1803807a0(p0, p3, p1, p2, cutsV): for i = 1..n, t = float(i)/float(n+1),
    DrawLine (0x181415c20) from a + (b − a)·t to c + (d − c)·t.
  - These are straight lines between the corners, not arc-length points along side chains as the slicer uses.
- **Set and cleared:** the flag is set by the spin-box slot when (X, Y) ≠ (1, 1). It is cleared by Cmd_QuadSlice and by
  the tool's vf23 Deactivate 0x18037bb90, which also resets the cuts and both spin boxes to 1. A selection change
  does not clear it.
Port: `quad-slice-faces.ts quadSlicePreviewLines(m, faces, cutsU, cutsV)` → segments in the mesh frame.

### 4.30 Snap Selected To Grid on components [D] (build 20261112 addresses, read 2026-12-05)

The session command Cmd_SnapToGrid 0x1801419a0 (TOOLBAR.md Appendix F) hands the current mode's selection set a
CSnapContext (GetGridSize(), angle snap, the work plane doc+0xda8) through vf64 (0x1808a3880, slot 0x200). A point
snaps with 0x1808af860 = CWorkPlane::SnapPointToGrid (to-local at plane+0x64, `floor(x/g + 0.5)·g`, to-world at
+0x24), so the grid is the work plane's. No transform scope is opened: each write is a polymesh op ending in mode 0
(TOOLBAR.md Appendix E §8, op+0xd0 = 0), so component lock decides whether the faces round the moved vertices keep
their UVs (refit) or get them rewritten from their parameters.

- **Shared pieces.**
  - SetVertexPositions 0x180cdcbf0 (via the CMapMesh wrapper 0x1809b8be0, which applies the inverse node matrix):
    its own op "SetVertexPositions"; writes the listed positions; then 0x180cb7dd0 + 0x180ccfa80(faces, 4).
  - 0x1809a8440 (ApplyTransformToVertices wrapper) → TransformPositions: the same flags.
  - CMapMesh::MergeVertices 0x1809b5d50(list, 0.001 = 0x3a83126f, bAverage 0, out): MergeVerticesWithinDistance
    with connect 1 (§4.8b); fewer than two vertices do nothing.
  - Every mesh is marked for undo first (CUndoManager_MarkElement(mesh+0xc8, 1)).
- **CPolyVertexSelectionSet vf64 0x1809129d0.**
  1. GetSelectedVerticesByMesh (meshes in order of first appearance); vf 0x220 (begin), vf 0xb8 (RemoveAll).
  2. Per mesh: each vertex's world position (0x180ccb060 with the node matrix vf 0xa0) snapped; one
     SetVertexPositions of the list; MergeVertices(list, out); 0x1809119d0(set, mesh, out, 2) adds `out` to the
     selection (mode 2 = add; the set's pivot is re-derived from the new selection when +0x88 is set).
  3. vf 0x228 (end).
- **CPolyEdgeSelectionSet vf64 0x18091a960.** Edges by mesh (0x180917a70). Per mesh:
  1. Passes over its selected edges: a pass visits every edge in selection order; passes repeat while a pass moved
     an edge, at most as many passes as the mesh has selected edges.
  2. Per edge, with the current positions: (a, b) = 0x180ccb3d0 (tail, head), p0 / p1 = their world positions
     (0x1808d8de0). s = p0 snapped. In work-plane space (0x180925290): the major axis of p1 − p0 is x when
     |dx| > |dy|, else y, and then z when that component is ≤ |dz| (ties go to the later axis).
  3. 0x180bf5cd0(p, s, s + axis) projects p0 and p1 on the line through s along that axis
     (`t = (dot(d, p) − dot(d, s)) / |d|²`, t = 0 when |d|² < 1e-5); back to world (0x1809251c0).
  4. The edge then lies on a grid line and keeps its extent along the axis: the tail is snapped on the other two
     axes only.
  5. When either end moved more than 0.001: SetVertexPositions([a, b], [q0, q1]) and the pass counts a move.
  6. After the passes: GetVerticesOfEdges(edges) and MergeVertices of those (no output list).
  7. The set's selection and pivot are not touched.
- **CPolyFaceSelectionSet vf64 0x1809243e0.** Faces by mesh (0x18091ecf0). Per mesh, per island
  (CPolygonMesh::FindFaceIslands):
  1. The island's vertices (0x180cbef90); each one's snap offset (snapped − world).
  2. The smallest offset by squared length; the running best starts at FLT_MAX per component and a later vertex
     must be strictly smaller, so the first wins a tie.
  3. When its length is > 0: 0x1809a8440 with the translation (every island vertex moves by it), then MergeVertices
     of the island's vertices.
  4. After every mesh: vf19 0x1800bb570 removes the items that are no longer valid (SelectItems mode 3), and vf73
     0x1800bd110 ResetPivot.

Port: `features/snap-to-grid/snap-grid-mesh.ts` (`snapVertices`, `snapEdges` with `edgeTarget` / `majorAxis` /
`snapFaces`; the projection is `onLine` in lib/mesh/closest-lines.ts) and `lib/mesh/set-vertex-positions.ts`. Each op runs inside `onNode`, so mode 0 ends it
with the live component lock.

The port numbers components by index where Hammer keeps handles, so a merge renumbers them:
- edge keys follow their two ends through the merge's vertex remap;
- face islands and face keys follow the face remap;
- an edge or face that the merge removed leaves the selection, as vf19 drops invalid handles.

### 4.31 CToolThicken, the Thicken tool (G) [D] (build 20261112 addresses, read 2026-12-06)

Tool 33, context ToolThicken, vtable 0x181e404d8. Entered by ToolFaceSelection/ThickenTool (G) 0x18038b500: the
remembered tool (vf 0xd0) and mode kept, SetActiveTool(0x21).

**State.** CToolThickenState (vtable 0x181e403b8) at tool+0x128 is the undoable parameter element: +0x138 thickness
(float), +0x13c bFromCenter, +0x140 the mesh list and +0x158 its face lists (GetSelectedFacesByMesh output). Records:
tool+0x178 count / +0x180 pointer. Drag: +0x190 view, +0x198 mode, +0x19c anchor (float2), +0x1b4 accumulator. Panel
pointer +0x170. vf1 0x1803bd7b0 (restore) puts back thickness, bFromCenter and the lists, reruns the preview of the
existing records, Invalidate, panel refresh.

**Lifecycle.**
- vf12 CanActivate 0x1803bed20: the face selection set must be non-empty, else log "Thicken: No face selected, one or
  more face must be selected to thicken.".
- vf22 PreActivate 0x1803bef10 (skipped when forced): `UndoRecordStateWithDesc(selection set, "Activate Thicken
  Tool")`, mark toolmgr+0x50; lists cleared; thickness = vf54 snapping ? GetGridSize() (1 without a document) : 0.25.
  bFromCenter is kept. The parameter element is **not** marked.
- vf21 Activate 0x1803bedb0: panel refresh; 0x1803bf710 builds the records (lists filled from GetSelectedFacesByMesh
  only when empty, so an activation by undo uses the restored lists); the face selection set is cleared (vf 0xb8);
  the snapping-change callbacks are registered.
- record 0x1803bff60 (0x6ad0 bytes): rec[0] the real mesh, hidden (vf 0x608(0)); rec+0x6a98 the face handles still
  valid; rec+0x18 a copy of the real polymesh; rec[1] a clone of the mesh (vf 0x1f8(0), +0x364 = 1) with op
  "RemoveUnmodifiedFaces" removing every non-selected face (0x180cd79c0(face, 1), handle order); rec[2] a clone with
  op "RemoveModifiedFaces" removing the selected faces; rec+0x6ac8 = length of rec[1]'s world bounding-box size, its own scales included (vf 0xb0)
  (1.0 when it has no vertices); rec+0x3558 a copy of rec[1]'s polymesh. Then per record: rec[1] = copy of +0x3558,
  UpdateThickenParameters, Invalidate.
- UpdateThickenParameters 0x1803c0830: op "UpdateThickenParameters" with 0x180cdcaa0(op, 1) (op+0xd0 = 1, UVs kept);
  t' = sign(t)·max(0.01, |t|); CHammerPolyMesh::ThickenFaces(poly, rec+0x6a98, t', bFromCenter, rec+0x6ab0). No
  texture init on this path.
- vf2 Render 0x1803bf260 (pass ≠ 4): rec[1] with SetToolDrawFlags(1) (its wireframe), rec[2] drawn as is.
- vf24 Deactivate 0x1803bf080 (skipped when forced): `UndoRecordStateWithDesc(selection set, "Drop Thicken Tool")`,
  mark toolmgr+0x50 and tool+0x128; 0x1803bfb90: per record MarkElement(real), real polymesh = copy of rec+0x18,
  UpdateThickenParameters on it, Invalidate, vf 0x608(1) (shown); the face selection set: begin, Clear, select each
  record's rec+0x6ab0 (0x180922b70 mode 2, filtered by 0x1808dfac0(face, 3, 1): the visibility test), end; lists
  cleared. vf23 0x1803bf1c0 unregisters the callbacks and frees the records (0x1803bfab0).
- Cancel 0x1803bf6c0: records freed, SetActiveTool(previous tool, previous mode, 0, 1) (so the deactivation records
  "Drop Thicken Tool" and applies nothing). Finish / Apply 0x1802cf2e0: SetActiveTool(previous).

**Commands** (descriptor: AdjustThickness F, ToggleFromCenter X, Finish Enter/NumEnter/LMouse, Apply Space, Cancel
Esc, ToggleSnapping Ctrl):
- ToggleFromCenter 0x1803bf700 → 0x1803bfe70(!bFromCenter): when it changed, set, rerun the preview, Invalidate, panel
  refresh. No undo record.
- setThickness 0x1803bfd80: when it changed, set, rerun the preview, Invalidate (no panel refresh).
- ToggleSnapping press and end 0x1803bf370: panel refresh. vf54 0x1802cf940: (snapping && grid snapping) XOR the
  ToggleSnapping chord held.
- AdjustThickness (capture_flags 1, small_drag 1). Press 0x1803bf550: the first view with vf18 true; mode 1;
  `UndoRecordStateWithDesc(history, 0, "Adjust thickness")` + mark tool+0x128; anchor = the view's cursor; step
  s = 0.125 doubled while s < |records[0]+0x6ac8|; acc = thickness / s. Drag-move 0x1803bf390: acc += (cursor.x −
  anchor.x) / view width (view vf30 +0x3c); mode 1: t = acc·s, snapped by 0x18032b580 (§4.18's snapBevel, with
  GetGridSize) while vf54; setThickness; panel refresh; QCursor::setPos(anchor), so the drag is relative. Phase 1
  has no callback: its movement counts in the next move. End 0x1803bf690 resets view, mode, anchor and acc.

**Panel** CQToolThickenUI (QGroupBox "Thicken", build 0x1802b0ba0):
- one row: QLabel "Thickness:" (fixed width 36, right | vcenter), QSlider horizontal 0..64 value 32 (ticks below, no
  focus, stretch 1), QLineEdit (width 60, "0"), spacer (0, 24);
- spacing 8, QCheckBox "From Center" (no focus), spacing 8;
- CQHotkeyTable (fixed height 180, column 140): AdjustThickness "Mouse Drag" "Adjust thickenss" (sic),
  ToggleFromCenter "Toggle FromCenter", Finish "Apply and close tool", Cancel "Cancel", ToggleSnapping "Toggle
  snapping"; then a stretch.
- Refresh 0x1802b1130 (signals blocked): R (ui+0x58) = 0.125; when |t| > 0.125, r doubles from 0.125 until ≥ |t| and
  R = 2r. Slider max 64, value trunc((t + R) / 2R · 64); ticks below while vf54, else none; text QString::number(t,
  'f', p) with §4.18's precision (snapping: ≤ 0.125 → 4, < 0.5 → 3, < 1 → 2, else 1; not: < 1 → 4, else 1); the
  checkbox = bFromCenter.
- Slots (qt_static_metacall 0x180088bd0): 0 OnThicknessChangedByEdit 0x1802b14a0 (t = toFloat(text); snapped and
  the text rewritten while vf54; record "Set thickness" + mark; setThickness; redraw the active view); 1
  OnThicknessChangedBySlider 0x1802b1730 (t = −R + 2R·v·0.015625; snapped while vf54; setText; setThickness; no
  record); 2 OnThicknessStartSliderDrag (record "Adjust thickness" + mark); 3 OnToggleFromCenter (record "Toggle
  thicken from center" + mark; setFromCenter).

Port: `features/thicken/` (`thicken-store.ts`, `thicken-tool.ts` lifecycle / records / undo, `thicken-panel.ts`
numbers, `thicken-commands.ts`, `components/ThickenToolPanel.tsx`). The preview draws rec[2] in the node's place and
rec[1] as an extra object with `MapNode.toolDrawFlags = 1` (Scene.tsx, MeshNode.tsx). Undo: "Activate Thicken Tool"
holds the face selection and the tool manager's state; "Drop Thicken Tool" those plus the parameter element, chained
with the apply's node edit. The browser cannot warp the cursor, so the drag adds each move's movement / width, which
is what the warp-back makes Hammer do.

### 4.32 CToolEdgeCut, the Cut tool (C) [D] (build 20261112 addresses, read 2026-12-06)

Tool 17, context `ToolEdgeCut`. The full specs (pick, snap, apply, render and panel) are in **CUT_TOOL.md**; this is
the map from Hammer to the port (`web/src/features/edge-cut/`, `lib/mesh/cut-tree.ts`, `lib/mesh/cut-walk.ts`).

#### 4.32.1 The cut point (`cut-point.ts`)
0x60-byte record shared by the hover (tool+0x110), the placed points (+0x198) and the loop preview (+0x170): type
(−1, 0 vertex, 2 edge, 3 face), world, mesh-local, element-local, mesh, vertex / half-edge / face handles. IsValid
0x180315950: the face live, plus the vertex (type 0) or edge (type 2). UpdateCutPointLocal 0x180315af0 (an edge point's S = the straight
lerp at 0x180ca13f0's outParamT along the edge polyline, `cut-edge-line.ts`). The faces of
a point 0x180315ca0 and the shared face 0x180320590 (both valid, one mesh, first of a's faces that b has).

#### 4.32.2 The hover pick, snapping off (`cut-view.ts`, `cut-pick.ts`, `viewport/hit-test.ts`)
0x180318f20 (CUT_TOOL.md Part A §1). The face filter: Selection only → the selected faces (face set) or both faces
of each selected edge (edge set); else with points placed, the last point's faces. The face: view HitTest radius 8,
flags 0x68 (0x4068 with a filter list; 0x4000 has no effect, §4.32.10), the first hit in the list. Then a corner within 9 px (path mode), else an
edge within the radius (open edges always tried with flags 2), else the face point. `hit-test.ts` is the view's
radius hit test (vf 0x68): centre then ±k rays, flag 0x20 first ray per mesh, cull modes, near-plane drop.

#### 4.32.3 The hover pick, snapping on (`cut-snap.ts`, `cut-snap-edges.ts`, `cut-snap-face.ts`)
0x18031a520 → candidates 0x18031b010 → winner 0x18031ab60 (Part B). Order: the face's corners (path mode), edge
points (grid crossings 0x1808af460 and midpoints, aligned flags 1 / 2), face points 0x18031cdd0 (path mode, points
placed, StartNewCut up, level-0 face: aligned lines k = 3..0, then the 12 lines of the hit's grid cell). AlignedSnap
held with points placed keeps only aligned ones; a non-vertex candidate within max(g/8, 1/32) of a kept one is
dropped. The nearest to the hit wins. All in float32 (`cut-snap-face-float.test.ts`). When 0x180c010b0 finds no point (only
for k = 3 with e_j along the cut direction) Hammer goes on with the points of the pass before, whose candidate it has
already looked at; the port skips the pass. Snapping = SnappingEnabled XOR the ToggleSnapping modifier (Ctrl).

#### 4.32.4 Cut direction, AutoCutEnd, band alignment (`cut-direction.ts`)
CutDirection 0x180317760: edge point → N = edge direction in the face, B = n × N; face point → B = unit(L − prev.L),
N = n × B (prev must be valid); vertex point → true with zero outputs on a straight corner (dot ≤ −0.99), else
false. AutoCutEnd 0x180318430: from the point along B to the nearest face side facing against B (Place Cut's far
point and the guide line). 0x180320800: the rubber band is aligned (1) when it runs along a work-plane axis the face
is not normal to, (2) when it runs along the last point's B (|dot| ≥ 0.9999).

#### 4.32.5 The loop preview (`cut-loop.ts`)
0x180316940 (Part A §2): only an edge hover; the ring walks across quads both ways (EdgeAcross), one point per quad,
stopping at a repeat, a non-quad, the boundary, or a closed ring (hover added again). Uniform Offset keeps the
distance from the side's base end (Flip: the other end); without it the parameter carries over.

#### 4.32.6 Apply (`cut-apply.ts`, `cut-select.ts`, `lib/mesh/cut-walk.ts`, `lib/mesh/cut-tree.ts`)
Apply 0x180321dd0(b) → ApplyCut 0x18031ed70 (Part C): points = loop preview (loop mode), the placed points, or with
Place Cut and none placed the hover plus its AutoCutEnd point. One undo record "Apply Cut" marking the meshes (not
the tool state). The walk: EdgePointToVertex 0x180320080 for edge starts, CutToPoint 0x1808ca9f0 to the next point on
the same mesh (SplitEdge / AddEdgeToFace with its spur branch, new edges in a CUtlRBTree keyed by handle index), face-point targets leave
a pending tail dissolved with RemoveColinearVertex at 5° once the next segment leaves by another edge. The ops end
last mesh first. SelectResult 0x18031e3c0: only the last mesh's new vertices / edges / faces round the new edges
stay selected (by the selection mode); no tool switch. Apply always Resets afterwards.

#### 4.32.7 Commands, handlers, undo state (`edge-cut-commands.ts`, `edge-cut-tool.ts`, `edge-cut-store.ts`)
CutEdge (LMouse) press freezes a valid hover, release adds the point ("Add Point To Cut"; "Start New Cut" with
StartNewCut held) or, in loop mode, applies. Finish (Enter) / Apply (Space) 0x180321eb0, Cancel (Esc) 0x180321f10,
PlaceCut (B, Ctrl+B), toggles V / G / E / F ("Toggle cut mode" also resets). AlignedSnap (Shift) and StartNewCut
recompute the hover on press and release. CEdgeCutToolState restores the points, mode, even and flip, but not the
selection flag. Activate: Reset. Deactivate: the highlight off, path mode applies, Reset. No status text, no cursor.
The hovered mesh draws with flags 0x13 (`useCutDrawFlags`) until the tool deactivates; the mesh tools' component hover
does not run while the tool is active.

#### 4.32.8 Render (`cut-overlay.ts`, `components/EdgeCutOverlay.tsx`)
Pass 5, Part D §1: the hovered edge (its polyline, EdgeCutEdge, 3 px, no z-test, end dots), "(a : b)" (arc
lengths from the tail) or the distance at the hover
+ (8, 8), the guide (EdgeCutAlignedEdge A 128), the rubber band (2 px; aligned or EdgeCutNewEdge), the loop preview
(dashed A 96, then 2 px depth-biased), the hover marker (6 ExistingVert / 6 Midpoint / 4 NewVert), the placed points
(4, AddedVerts; a marker is 2·size px) and the committed segments (SelectionWireframe, dashed then depth-biased). Colours: table slots
0x14..0x1a (`config/hammer-colors.ts`). PatternLines takes an alpha byte for the A 96 dashes.

#### 4.32.9 The panel (`components/EdgeCutToolPanel.tsx`)
CQToolEdgeCutUI, Part D §2: hotkey table (240 high, key column 120), "Loop cut mode" (Uniform Offset [E], Flip
Uniform Offset [F]) enabled in loop mode with Flip enabled only with Uniform Offset, "Selection mode" (Selection only
[G]); the Apply / Finish rows read "Close tool" in loop mode or with no points.

#### 4.32.10 Settled items (2026-12-06; CUT_TOOL.md has the specs)
- [D] AddEdgeToFace's spur branch 0x180c8d5e0: both ends spurs (0x180ccf5e0) → refused; one spur end s: D = unit(P(o)
  − P(s)), N = the face's Newell normal; of the half-edges into s in the face (0x1808b19a0) the one with the largest
  D·(N × unit(P(s) − P(tail))) (strict) takes s's corner, then SplitFace. Port: `addEdgeToFace` in `cut-walk.ts`,
  `EditMesh.splitFaceAt` (loop positions, so a vertex the loop passes twice splits at the chosen corner).
- [D] Subdivided edges: 0x180cc1d20 builds the polyline from the higher-level face (row 0 of the a-side corner +
  column 0 of the b-side reversed, at most 34 points); 0x180ca13f0 gives outParamT (by sample index: the cut point
  S), outArcT (by length: the "(a : b)" text and the midpoint snap) and outClosest (the screen edge pick);
  0x1808f35f0 the length, 0x180ca3b10 the arc point. Port: `cut-edge-line.ts`, `faceLine` in `subdivision-frame.ts`.
- [D] Point-marker size: handle_square.vmat (tools_sprite, F_PER_POINT_SIZE) gets 2·size in the vertex and the GS
  emits ±invViewportSize·s·w, so a marker is 2·size px across (`markerPx` in `gizmo-screen.ts`, used by every
  point overlay); b2 picks handle_square / _translucent. [D, 2026-12-10] b0 / b1 pick the pipeline
  0x182755ac0 + (b1 + 2·b0)·0x3a0, built by 0x181440eb0 with D_NO_ZTEST = b0 and D_BORDER = b1 (a 1 px frame in
  g_vBorderColor (0,0,0,0): black when opaque, blended away when translucent); b2 picks the translucent material
  (SrcAlpha / InvSrcAlpha, no depth writes) and the layer. Every caller's (shape, b0, b1, b2) and the port overlay
  that draws it: CUT_TOOL.md §0.3 "Every caller". The shape-1 overlays (clipper, edge arc, bridge, sphere handles,
  paint points, mesh points, vertex selection) now draw through `viewport/marker-material.ts`; the shape-2 gizmo
  handles (handle_circle) stay an open item.
- [D] listA mesh order is Hammer's heap order (allocation dependent, not reproducible); the port keeps first
  appearance, which only orders the undo record's mesh list.
- [D] HitTest flag 0x4000: the mesh tracer 0x1808e8c30 maps it to raytrace option 8, which 0x180d3c670 never reads;
  it has no effect, so filtering after the hit test is exact.
- [D] poly+4 is 0x180bfb320's Newell / (|n| + eps), written by 0x180d22840: the port's loop normal.
- [D] "(a : b)": t = 0 is the edge's tail (0x180ccb3d0 → 0x180ccb7f0 returns (tail, head)).

### 4.33 SmoothEdges: the edge tool's Smooth (Ctrl+D) and Connect Smooth (Alt+V) [D] (build 20261112 addresses, read 2026-12-07)
Port: `lib/mesh/smooth-edges.ts`, shared queries in `lib/mesh/he-queries.ts`, commands in
`features/mesh/topology-commands.ts`, tests in `lib/mesh/edge-align.test.ts`.

**Commands.**
- **Smooth** 0x18036dff0. An empty selection does nothing. Otherwise:
  1. Undo "Smooth edges"; GetSelectedEdgesByMesh; RemoveAll.
  2. Per mesh: MarkElement, `CMapMesh::SmoothEdges(edges)` 0x1809b8d50, then SelectEdges(edges, 2). The same edges stay selected.
  3. The refresh.
- **ConnectSmooth** is the Connect handler 0x18036dcc0 bound with argument 1. `CMapMesh::ConnectEdges` 0x1809acbb0 calls SmoothEdges on its new edges when ConnectEdges succeeded, meaning at least one pair connected.

**SmoothEdges** 0x1809b8d50:
1. Take the edges' vertices (GetVerticesOfEdges) and their local positions. These are the working positions.
2. For each edge, in order, get its planes from 0x1809ac280; an edge without planes is skipped. Project its tail and then its head (the canonical half, 0x180ccb3d0) onto P0, in the working positions, so later edges see the earlier projections.
3. For each edge again, starting from the projected positions, give tail and head one sample each (0x1809ac830).
4. A vertex with samples moves to their mean, Σ s·(1/n). SetVertexPositions runs over every vertex from step 1.

**Planes** 0x1809ac280(e) read the mesh as it stands, not the working positions:
- f0 and f1 are the edge's faces (GetFacesConnectedToEdge 0x180cc3bd0).
- a0 = EdgeAcross(f0, e) and a1 = EdgeAcross(f1, e) (0x180cbca00: e's half in f, n/2 steps on in an even face of more than 2 corners). Both are needed.
- p0, p1 are a0's ends on f0; p2, p3 are a1's ends on f1.
- n = the Newell normal of p0..p3 (0x180bfb320). P0 = (normalize(n), the d through p0).
- P1: if there is a face across a0 from f0 (0x180cc7750), its normal (0x180ca2550) is added to n. The sum is normalized and the plane passes through p0.
- P2 is built the same way for a1 and passes through p2.
- normalize is 0x18009f970: 1/len when 1e-17 ≤ len ≤ 1e17, and a zero vector stays zero.

**Sample** 0x1809ac830(p):
- a = n0·(proj_P1(p) − p) and b = n0·(proj_P2(p) − p).
- The sample is (p + n0·a + p + n0·b + p)/3: p moves along the quad's normal by a third of the two neighbour planes' offsets.

### 4.34 Radial Align (Alt+S, edge and face tools) [D] (build 20261112 addresses, read 2026-12-07)
Port: `lib/mesh/radial-align.ts`, commands in `features/mesh/radial-align-commands.ts`.

**Float32.** The function and what it calls compute in float32 (V_acosf, V_sincosf): the port does the same, checked
bit for bit against 80 loops run through the dll (`tools/re/meshutils/radial_float_emu.py`, `radial-align.test.ts`). The
turn is q × t + (w·t + v) with t = 2·(q × v).

**Commands.** The edge handler is 0x18036f6f0 and the face handler 0x180388010:
1. GetSelected*ByMesh. Nothing happens without a mesh.
2. Undo "Radial Align".
3. The frame is the document's current work plane to-world (doc+0xdcc); only its three axis columns are read.
4. Per mesh with selected elements: MarkElement, then 0x1809b7240(edges, frame). The face tool calls 0x1809b7530(faces, frame), which runs on FindBoundaryEdgesOfFaces 0x180caeba0 of the mesh's selected faces.
5. Set vf 0x160 and the refresh. The selection stays; only positions change.

**0x1809b7240** splits the edges into connected sets (0x180cb0da0 → 0x180cb04b0). Only a set that ClassifyEdgeChain 0x180c9c830 calls closed (3) is aligned; every other set is skipped.

The ordered edges come from 0x180c9b450:
- It walks the halves from the first edge's first half: its faceless half when open, else the canonical half.
- For a closed set, it counts the distinct faces of the walked halves and of their twins. When the twins have fewer, the list becomes the twins in reverse order.

Vertex i is the vertex shared by edge i−1 (cyclic) and edge i (0x180cbdc40).

**Alignment** 0x1809b6350(verts, frame) works on local positions:
1. Corners and reference edge:
   - Start with prev = unit(p0 − p(n−1)), or (1,0,0) when that is zero. The last corner is c = n−1 and the reference edge is (a = 1, b = 0, dir 0).
   - For each i, d = unit(p(i+1) − p(i)). When acos(d·prev) ≥ 0.1°, vertex i counts as a corner:
     - N += prev × d and C += p(i).
     - w = unit(−prev × N).
     - For each frame axis X, Y, Z in turn, |w·axis| ≥ best makes it the new best, and the reference edge becomes (a = i, b = c, dir = unit(p(c) − p(i))).
   - Then prev = d and c = i.
2. N = unit(N), or (1,0,0) when zero. C /= corners. r = the mean |p − C| over all n points.
3. Place the points:
   - q = rotation about N by 360°/n; it is the identity when N is zero or the angle is 0.
   - u = unit(p0 − C) and p0 = C + u·r.
   - Then, for k = 1 … n−1: u = q·u and p(k) = C + u·r.
4. Turn the reference edge back:
   - e = unit(p(b) − p(a)) of the new points, and t = unit(N × dir).
   - θ = acos(e·dir), negated when t·e < 0.
   - Every point is rotated about C by −θ round N. The angle goes through a degrees round trip.
5. SetVertexPositions 0x180cdcbf0 with the identity.

### 4.35 Snap Edge To Edge (I), Snap Edges To Corner (Alt+L), Extend (N) [D] (build 20261112 addresses, read 2026-12-07)
Port: `lib/mesh/snap-edges.ts`, `features/mesh/edge-snap-commands.ts`.

Both snaps read the first two entries of the edge selection set, A then B. Each is taken as its mesh and its canonical half (0x180ccb3d0 gives tail, head). Positions are world positions (node origin + local); map meshes carry no rotation or scale.

#### 4.35.1 Snap Edge To Edge 0x18036d820
- It runs only with exactly two selected edges (set vf 0xe0), both valid (0x1809256a0) and on a mesh. A refusal shows no message.
- Undo "Snap Edges"; the first edge's mesh gets MarkElement.
- A's two vertices go to B's ends. B's ends are swapped first when (B1 − B0)·(A1 − A0) < 0.
- The move goes through SetVertexPositions 0x1809b8be0 with the inverse node matrix, then the refresh. The selection is not touched.

#### 4.35.2 Snap Edges To Corner 0x180374710
These refusals come before any undo record, all at status level 3:
- "Must select exactly two edges to form a corner."
- "One or both selected edges are invalid."
- "Both selected edges must be open boundaries (connected to exactly 1 face)."
- "Cannot snap to corner: Result would invert the face(s)."

Placement:
1. fA is the face of A's half, or of its twin when A's half has none (0x180cc29e0). nA is fA's world Newell normal (0x180cc2c40). fB and nB are found the same way.
2. B's ends (and vertices) swap when |A0 − B1|² < |A0 − B0|².
3. sA = unit(nA × (A1 − A0)) and sB = unit(nB × (B1 − B0)).
4. For each end k = 0, 1:
   - dA = unit(A_k − q), where q is the corner of fA next to A_k: the following one in fA's corner list (0x1800bf5a0), or the preceding one when the following one is A's other end.
   - When fA has 2 corners or fewer, dA = sA.
   - dB is found the same way.
5. The corner c_k is the midpoint of the closest points of the lines A_k + s·dA and B_k + t·dB:
   - c = dA·dB and w = A_k − B_k.
   - s = ((dB·w)c − dA·w)/(1 − c²) and t = (dB·w − (dA·w)c)/(1 − c²).
   - When |1 − c²| ≤ 0.0001, c_k = (A_k + B_k)/2.

**Inversion check** 0x180375900. It is run for A (fA, A0, A1) and then for B:
- m = (E0 + E1)/2 and δ = (c0 + c1)/2 − m. The check applies only when |δ|² > 0.0001.
- The face centre (0x1808c1be0, the mean corner) gives u = the unit of (centre − m), with its part along unit(E1 − E0) removed. |·| > 0.0001 is needed.
- The snap is refused when max(0, max over fA's corners of (v − m)·u) < δ·u.

Then:
1. Undo "Snap Edges To Corner". Both meshes get MarkElement, or one when they are the same mesh.
2. SetVertexPositions runs on the first edge's mesh and then on the second's, both to the two corner points.
3. When both edges are on one mesh, the edge Merge driver 0x180b1bd60 runs on the selection (§4.25):
   - Success selects the merged edges (0x180375f20 mode 1: emptied, then added).
   - Failure with a message logs "Snapped to corner, but could not auto-merge edges: %s".
4. The refresh.

#### 4.35.3 Extend 0x18036e5a0
1. An empty edge selection does nothing. d = GetGridSize(), or 1 without a view. Undo "Extend edges".
2. Per mesh (GetSelectedEdgesByMesh): ClearHoverComponent and RemoveAll first, then MarkElement.
3. `CMapMesh::ExtendEdges(edges, d)` 0x1809afe50 runs as one "ExtendEdges" operation:
   - CHammerPolyMesh::ExtendEdges (§4.11b).
   - Then, when d ≠ 0, the new faces' textures are wrapped from the old ones: 0x1809bad30(…, 3, …, 1).
4. SelectEdges(out, 2): the new outer edges become the selection.

Edges with faces on both sides are skipped by ExtendEdges.

### 4.36 CToolEdgeArc, the Arc tool (Y, tool 18) [D] (build 20261112 addresses, read 2026-12-07)
Port:
- Geometry: `lib/mesh/edge-arc.ts`.
- Tool: `features/edge-arc/` (`edge-arc-tool.ts`, `edge-arc-commands.ts`, `edge-arc-slider.ts`, `edge-arc-store.ts`, `components/EdgeArcToolPanel.tsx`, `components/EdgeArcOverlay.tsx`).
- Preview: Scene.tsx draws it.
- Tests: `lib/mesh/edge-arc.test.ts`, `features/edge-arc/edge-arc-tool.test.ts`.

Class details:
- The vtable is at 0x181e35558. The bases are CBaseToolSlider and CBaseTool. The bind context is ToolEdgeArc (descriptor 0x18030e7f1).
- State: +0x108 width, +0x10c height. The slider block starts at +0xf8. The tool state at +0x178 holds the steps, default 16 (state ctor). Steps persist between activations.

#### 4.36.1 Life cycle
- **ArcTool (Y)** 0x18036cb50: the remembered tool's vf 0xd0 runs, the current tool and mode are kept to return to, then SetActiveTool(18).
- **vf12 CanActivate** 0x18030fb90: the edge set's open edges (0x180916ba0) must be all of the set. Otherwise it shows "All edges must be open to use the edge arc tool." (level 4). An empty selection passes.
- **vf21 Activate** 0x18030fbf0:
  1. Height and width are zeroed and the slider ranges are recomputed.
  2. The panel is set: the steps text, the grid range and both sliders.
  3. FUN_180310b80 builds one 0x60-byte record per mesh of GetSelectedEdgesByMesh. In FUN_180311c40 the original is hidden (vf 0x608(0)), and copies hold the edges' faces and the rest of the mesh.
  4. UpdateArcParameters runs on each record. The result is the preview.

  The edge selection is kept. FUN_1803105e0 is connected to the document's change signal and rebuilds the records.
- **vf23 Deactivate** 0x18030fe60: FUN_180311a60 drops the records; the original is shown again and the copies are deleted. Nothing is recorded.
- **Finish / Apply** 0x18030ffe0 → FUN_180310a10:
  1. Undo "Apply edge arc", with the selection marked.
  2. UpdateArcParameters on every original (MarkElement).
  3. The edge selection is emptied and the new segments are selected (SelectEdges mode 2).
  4. SetActiveTool(previous tool, its mode, 0, 1).
- **Cancel** (Esc) 0x1802cf2e0 only leaves.
- **vf60** 0x18030ff70: UndoRecordStateWithDesc(desc) with the slider block and the state marked. Undo inside the tool therefore restores width, height and steps.
- **vf59** 0x180311780, after a parameter change: recompute the ranges, update every record, and set both panel sliders.
- **Steps setter** FUN_180311940: sets the steps, updates every record and the panel's steps text.

#### 4.36.2 UpdateArcParameters 0x180313140
It runs one "UpdateArcParameters" operation with op+0xd0 = 2, so the UVs are rewritten from the face parameters.

1. **Subdivide** FUN_180312660, per selected open edge:
   - The half on its face (0x180cc28d0 → 0x180cc29e0: the half's face, else its twin's) gives (tail, head) through 0x180ccb3f0.
   - AddVertexToEdge 0x180c916a0(cur, tail, 0.5) runs steps − 1 times, starting with cur = head; each time cur becomes the new vertex.
   - The chain is [head, v1, …, v(steps−1), tail], and its edges are the new segments in order.
2. **Place** FUN_180312d60, with one SetVertexPositions 0x180cdcbf0 per edge, in edge order:
   - FUN_18030dd20(head, tail): P0 = head and P1 = tail. n is the Newell normal of the face both share (0x180cb5b60, 0x180cc2c40). dir = unit(P1 − P0) and perp = unit(n × dir).
   - FUN_18030e0b0(h, w): h' = 4/3·h and w' = 4/3·w, but w' = −|P1 − P0| when w' ≤ −|P1 − P0|. The curve is the cubic Bézier P0, P0 + perp·h' − dir·w', P1 + perp·h' + dir·w', P1.
   - FUN_180313770(curve, steps + 1) gives the points at t = 0, 1/steps, …, with t summed in float.

#### 4.36.3 Arc handles and AdjustParameters
- **Handles** FUN_18030e2d0 are drawn and hit-tested at P0 + ¾(c1 − P0) and P1 + ¾(c2 − P1). Without the clamp these are P0 + perp·h − dir·w and P1 + perp·h + dir·w.
- **Hit test** FUN_180310fe0 accepts within 4 px. It goes through the selected edges in order, handle 0 first.
- **Press** 0x180310600:
  - On a handle: "Adjust arc point", state 2.
  - Else, on a screen slider (FUN_1800d2da0): the cursor, the accumulators and the press values are kept, the ranges are recomputed, "Adjust arc parameters", state 1.
- **Drag** 0x1803107d0:
  - In state 2, FUN_1803111b0 intersects the view segment with the face plane (0.001 rules). When snapping, the point is rounded to the grid as floor(x/g + 0.5)·g. Then w = dir·(p − base), negated for handle 0, and h = perp·(p − base), where base is P0 or P1.
  - In state 1, FUN_1800d3250 runs (§4.36.4).
- **End** 0x180310910: state 0. After state 1 the slider axis is cleared.
- **Snapping** vf54 0x180311890: grid snapping, flipped while ToggleSnapping (Ctrl) is held.
- **IncreaseNumSteps (F) / DecreaseNumSteps (V)**, bound argument 1: the next / previous power of two, 1 << (log2(steps) ± 1). Records "Set number of steps" and clamps to 2 … 128.
- **Bindings:**

  | command | keys |
  |---|---|
  | AdjustParameters | LMouse |
  | Finish | Enter, NumEnter |
  | Apply | Space |
  | Cancel | Esc |
  | LockToAxis | Shift (modifier 0) |
  | IncreaseNumSteps | F |
  | DecreaseNumSteps | V |
  | ToggleSnapping | Ctrl (modifier 1) |

- **Cursor** vf51 0x1803102e0:
  - ClosedHand while a handle is held.
  - SizeHor / SizeVer while slider 1 / slider 2 is dragged or hovered.
  - OpenHand over a handle.
  - Otherwise the default.

#### 4.36.4 CBaseToolSlider (port `edge-arc-slider.ts`)
The view rect (vf 0x48) is (left, right, top, bottom) in view pixels.

| slider | value | runs from | to |
|---|---|---|---|
| 1 | width | (left + 80, top + 48) | (right − 112, top + 48) |
| 2 | height | (left + 48, bottom − 80) | (left + 48, top + 80) |

- **Hit test** FUN_1800d2da0:
  - Slider 1 when left + 80 ≤ x ≤ right − 112 and |y − (top + 48)| ≤ 10.
  - Slider 2 when top + 80 ≤ y ≤ bottom − 80 and |x − (left + 48)| ≤ 10.
- **Span** FUN_1800d2ec0:
  - In a 2D view, the world length between the slider's ends (0x180170f00) over the grid.
  - In the 3D view, the pixel length over 20.
  - The result is max(2, trunc)·grid.
- **Ranges** FUN_1800d3080:
  - Start at [−span/2, span/2].
  - While max < value: max += 2·(max − min).
  - While value < min: min = max − 2·(max − min).
- **Drag** FUN_1800d3250:
  - The accumulators (+0x118, +0x11c) move by (max − min) / (the slider's signed pixel length) per pixel of cursor motion since the last tick.
  - With snapping on, both are truncated to the grid.
  - Width and height take the accumulator values. Then slider 2 keeps the press's width and slider 1 the press's height.

#### 4.36.5 Render (vf2 0x18030fff0)
- **World pass**, per selected edge:
  - The lines P0 → handle 0 and handle 1 → P1, in render mode 4 (no z-test), line width 2.
  - The handles as point markers of size 4, shape 1, colour 0xffffff80 (RGBA bytes 128, 255, 255).
  - The preview meshes, with the new edges in the selection colour (settings +0x2c).
- **2D pass** FUN_1800d2990, per slider:
  - A line in 0xffc8c8c8.
  - Ticks 10 px off its left normal at both ends and the middle, with "%g" labels for min, max and their mean 16 px off.
  - The value's tick and label on the opposite side at t = clamp((v − min)/(max − min), 0, 1).

#### 4.36.6 Panel (CQToolEdgeArcUI, vf9 0x18030f9f0 → 0x18027ac70, slots 0x180083fd0)
The panel is a QVBoxLayout with these rows:
- **"Arc Height" and "Arc Width"**: a 60 px right-aligned label and a float slider-edit (0x1801f89c0 → 0x181326170), ranged ±min(grid·50, g_flConfigMaxCoord 16384).
  - Pressing a slider records "Adjust arc height" / "Adjust arc width".
  - Moving a slider sets the value, truncated to the grid while snapping.
  - The edit sets the typed value and records nothing.
  - Each change then runs vf59.
- **"Steps"**: a line edit. editingFinished converts with toInt, records "Set number of steps" and clamps.
- **"-" / "+"** tool buttons run decreasenumsteps / increasenumsteps (MurmurHash 0x93514520 / 0xccde028e verified).

Quirk, kept in the port: the grid setter 0x18027b1a0 sets the width slider to the height slider's value (`widthShown`). The next vf59 shows the real width again.

#### 4.36.7 Port notes
- Hammer hides the original mesh and shows a copy. The port leaves the node alone and draws `useEdgeArc.preview` in its place. Apply edits only the changed nodes, with one undo chain for the selection and the meshes.
- Verified in headless Edge (2026-12-07, own dev server :5397):
  - 16 → 32 / 8 / 2 / 128 steps.
  - Width slider drag 24 → 320, snapped; height 64 → 192.
  - Handle drag h 32 → 64, w 0 → −64.
  - Each drag records one undo step.
