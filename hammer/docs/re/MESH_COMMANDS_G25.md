# Mesh commands behind dead menu items (2026-12-23)

Commands the component tools' context menus and hotkey tables listed but the port did not run: Select Ring, Select Ribs,
Connect Vertices, Move To Furthest on edges and vertices, Remove Bad Faces, Screen Reflect, Find / Replace Textures.
Addresses: hammer.dll build 20261112 (the open Ghidra project); `AB:` = assetbrowser.dll. Every function named here was read. [D]

## 1. Select Ring / Select Ribs (edge tool)

- **ToolEdgeSelection/SelectRing** 0x18036f0b0: nothing with an empty edge selection. Undo **"Select edge rings"**.
  SelectRings 0x180919290: the selected edges are copied, the set is cleared, then per copied edge, in order, unless a ring
  added before it holds it, its FindEdgeRing 0x180cb2f40 is added (mode 2).
- **ToolEdgeSelection/SelectRibs** 0x18036f130: same gate, undo **"Select edge ribs"**. SelectRibs 0x180919050: the edges by
  mesh, the set cleared; per mesh its edge chains (0x180cb0da0) and per chain 0x180cb1c60 → two lists A and B, twice as
  long as the chain; then per index i the edges A[i] and B[i] are added. The selected edges themselves are not kept.
- Port: `features/mesh/edge-ring-commands.ts`, `lib/mesh/edge-rings.ts`, `lib/mesh/chain-walk.ts`.

### 1.1 The ribs 0x180cb1c60

Lists (2) and loops (3) only (§1.2). Per walked half h at index i, side A starts at cur = h: the face of cur must have
exactly four edges, else the walk stops; the edge before cur goes to A[2i], the one after it to A[2i + 1]; the walk goes on
from the twin of the edge opposite, and stops at an open side or back at h. Side B starts at twin(h), with the edge after
cur in B[2i] and the one before it in B[2i + 1]. Each slot is a list in walk order.

### 1.2 The chain walk 0x180c9b450 with its output list

- The walk set holds each edge's first half (the faceless half of an open edge, else the lower handle) and its twin.
- One edge: a list of its first half.
- A list is walked from the half the classifier's first walk (from the first edge's first half, through both ends) turned
  onto at a dead end; the later turn wins unless the earlier one gave the first edge's own halves.
- A loop is walked from the first edge's first half. Then the distinct faces on the walked halves' side and on their twins'
  side are counted (an open side counts as one face); with fewer on the twins' side the list becomes the twins, reversed.
- The Split port used the loop without that last step; it now shares this walk (`lib/mesh/split-edges.ts`).

## 2. Connect Vertices (vertex tool, `ToolVertexSelection/CreateNewEdge` 0x180393450)

First pass over every mesh: per selected vertex v (selection order), per face f round it (0x180323100): from the half-edge of
f into v along next, the first half whose head is a selected vertex other than v gives the record (v, that vertex). A
neighbour along f counts, so the two ends of an edge give a record that connects nothing. No record on any mesh: nothing, no
undo step. Else undo **"Connect Vertices"**, per mesh MarkElement and op "ConnectVertices": per record 0x180ca4cb0(v, other):
the faces round v that are also round the other (0x180cb8620), the first one the cut check 0x180cce8d0 allows, split by
AddEdgeToFace 0x180c8d5e0. Later records see the faces already split; a pair that has an edge is refused. The selection
stays. Port: `features/mesh/mesh-repair.ts`, `lib/mesh/connect-vertices.ts`.

## 3. Move To Furthest on edges and vertices

`ToolEdgeSelection/MoveToFurthestEdge` 0x1803706e0 (`_Lcl` 0x180370b50) and `ToolVertexSelection/MoveToFurthestVertex`
0x1803949a0 (`_Lcl` 0x180394e10): the face tool's menu and operation (MISC_COMMANDS.md §8.4) with these differences.

| | edges | vertices |
| --- | --- | --- |
| gate (level 3 message) | "At least one edge must be selected." | at least two: "At least two vertices must be selected." |
| undo | "Move to Furthest ( Edge )" | "Move to Furthest ( Vertex )" |
| points | 0x180cbe4a0 → 0x180cbefa0: per edge the tail, then the head of its canonical half (0x180ccb7f0), each once | the selected vertices |
| local groups | the edge chains 0x180cb0da0 | the vertex islands 0x180cbdd50 |

Islands 0x180cbdd50: element 0 of a worklist copy is taken (the last element moves into its slot) and starts a group; for every
member of the growing group in turn, each vertex round it (0x1808b2140, ring order) still in the worklist joins and leaves the
worklist the same way. Port: `features/mesh/move-to-furthest.ts`, `move-to-furthest-commands.ts`, `lib/mesh/vertex-groups.ts`.

Every form works in the node's vf 0xa0 frame (angles and origin, no scale): world points are that matrix times the local vertices,
so a mesh with scales counts with its unscaled size, and is flattened in its local space.

## 4. Remove Bad Faces (face tool, `ToolFaceSelection/RemoveBadFaces` 0x180385440)

Undo **"Remove bad faces"** whatever is selected. The meshes with selected faces (0x1809161d0, in order) and the hover mesh
(tool +0x238); per mesh MarkElement and CMapMesh::RemoveBadFaces → 0x1808e3f20: every face in handle order that does not
triangulate into size − 2 triangles (0x180cce610) is removed with the vertices it leaves free (0x180cd79c0(face, 1)). Then
ClearHoverComponent (vf 0x1e0). A removed face that was selected leaves a dead handle in Hammer's set; the port drops it.
A quick-hidden face keeps its flag (face flag bit 0, 0x18091f650) at its new number.
Port: `features/mesh/mesh-repair.ts`, `lib/mesh/remove-bad-faces.ts`, `features/mesh-display/hover-mesh.ts`.

## 5. Screen Reflect (face tool)

Ported twice, independently (branches `i-items-g24` and this one); one version is left. The handler, the operation, its float
order and its operations per primitive: MISC_COMMANDS.md §8.5. Kept from this branch:
- **Marker** (the tool's 2D pass 0x180380370): +0x4c0 is a view pixel, so every view paints it at the same place in itself.
- **State**: +0x4b8 (cached) and +0x4c8 (hovered) are the tool's: they stay through tool changes and undo, and each open map
  has its own (`reflect-store.ts`).
- **Mesh space** is vf 0xa0's (angles and origin, no scale): a node with angles or scales reflects in its unscaled frame, step by step
  (`reflect-frame.ts`, `StepFrame` in `lib/mesh/stepped-mesh.ts`).

Port: `features/mesh/reflect-pie.ts`, `reflect-pie-commands.ts`, `reflect-frame.ts`, `reflect-store.ts`,
`components/ReflectMarker.tsx`, `lib/mesh/reflect-faces.ts`, `clip-plane.ts`.

## 6. Find / Replace Textures (face tool, `ReplaceTextures`)

**Window** (CQTextureReplaceWidget, made in 0x180382630, UI 0x1802596a0): modeless, asked to be 600×250; two equal columns "Find:" /
"Replace:", each with an embedded asset picker (AB:0x18006e4c0, size policy Maximum × Fixed) and a line edit; groups **Act On**
(Selection, Everything, Everything + Hidden) and **Match** (Exact match, Partial match, Partial match + Substitution); **Rescale
textures during replace**; **Mark** and **Replace**. A picker writes its asset's name into its edit; the edits do not change the pickers.
The face tool keeps one window (panel +0x1a0) with its values while closed. The picker's preview has no size hint
(assetpreview.dll 0x180020bb0), so with a Fixed policy it gets no height.

**Mark** 0x18025a6b0 → 0x180a6c9d0: undo **"Find Texture '%s'"**. The selected faces by mesh are kept for the Selection scope, the
set is cleared, the edit root's meshes are walked (0x180860620 flags 9) and the faces found (0x180a6c540) are added. **Replace**
0x18025a8d0 → 0x180a6b320: undo **"Replace Texture '%s' with '%s'"**, the walk with flags 1, 0x180a6ade0 per mesh, then the message
box "Replace Texture" with the counts.

- Walk flags: bit 8 set = IsA CMapMesh (vf 0x770); clear = exactly CMapMesh (vf 0x3c0). **Mark finds faces of static overlays,
  Replace never changes them.** Nested worlds are skipped.
- Per mesh the selectable flag +0x371 (0x180866ba0) must be set; a mesh without the visible flag +0x370 only in Everything +
  Hidden. +0x371 is never set without +0x370, so **Everything + Hidden reaches no hidden mesh in Hammer either**.
- Every material slot whose name matches: Exact V_stricmp, else V_stristr_fast (tier0
  0x180008e50: an empty text is found nowhere, so the partial modes then match nothing). Mark takes the slot's faces (0x1808d9ca0, handle order):
  outside Everything + Hidden 0x1808dfac0(face, 7, 1) must pass; in Selection the face must have been selected.
- Replace copies the slot names first and reads each matching slot's faces by number from the live table.
  AssignMaterialToFaces 0x1809a8540 compacts it (0x1808eaac0 → 0x1808e4960: the last slot takes a freed place), so a slot moved
  under the loop index is missed, and a face moved to a later matching slot is replaced and counted again.
- Substitution keeps the text before and after the first match round the replacement.
- **The Rescale checkbox is read by nothing.**

Port: `features/texture-replace/*`, `lib/mesh/material-slots.ts`, `features/assets/components/EmbeddedAssetPicker.tsx`.

## 7. Cost

cache_zoo (models drawn), production build, headless Edge, 24 runs per operation, the largest meshes first; the call plus the frame that
shows it, ms. 2026-12-23, after the audit's fixes, on the branch with G24 and the other two features.

| operation | p50 | p95 | max | undo / redo p95 |
| --- | --- | --- | --- | --- |
| Select Ring | 2.0 | 8.2 | 9.1 | - |
| Select Ribs | 1.4 | 3.1 | 3.7 | - |
| Connect Vertices | 5.3 | 12.9 | 19.7 | 4.9 |
| Remove Bad Faces (1 face) | 1.3 | 4.4 | 5.1 | 1.8 |
| Move To Furthest, vertices | 5.0 | 7.6 | 8.1 | 4.7 |
| Move To Furthest, edges | 4.6 | 10.7 | 11.5 | 5.6 |
| Reflect, all faces (up to 1,818) | 7.9 | 26.9 | 41.5 | 10.2 |
| Reflect with Slice, all faces (up to 936) | 8.1 | 27.7 | 34.2 | 7.6 |
| Cache Position | 1.3 | 1.7 | 2.5 | - |
| Mark, Everything (4,321 faces in 153 meshes) | 13.7 | 16.3 | 21.9 | 13.3 |
| Replace, Selection | 5.2 | 11.1 | 13.9 | 6.0 |
| Replace, Everything (153 meshes) | 11.8 | 15.7 | 18.2 | 13.9 |

The one run over 40 ms is the first Reflect after the load, on the mesh of 1,818 faces.
