# CToolEdgeCut, the Cut tool (C) — full reverse (hammer.dll 20261112, read 2026-12-06)

Tool id 17, bind context `ToolEdgeCut`, class `CToolEdgeCut` (`tools/hammer/tooledgecut.cpp`). Entered with **C**
(`CutTool`, 0x18036cac0) from the vertex, edge or face tool. Not the Clipping Tool (Shift+X, CLIPPER.md): the Cut
tool draws a knife path of points across faces (path mode), cuts an edge loop through a quad ring (loop mode, V), or
runs straight across one face from the hover (Place Cut, B).

Markers: **[D]** read from the decompile or disassembly; **[I]** inferred, with the reason; **[O]** open. ReVa went
down partway through this pass; the rest was read with `tools/re/disasm.py` against `tools/re/binaries/hammer_20261112.dll`.
The decompiles named below (`cut/*.c`, `cut2/*.c`) were kept in the session scratchpad only.

The summary, with the port's file for each part, is MESH.md §4.32. This file holds the four port-grade specs:

- Part A: the hover pick without snapping, the loop preview, the toggles.
- Part B: the snap candidates (corners, edge points, face points) and the winner.
- Part C: the apply (ApplyCut, CutToPoint, EdgePointToVertex, AutoCutEnd, SelectResult).
- Part D: the render, the Qt panel, the undo state, the descriptor and vtable.

## Port status (web/src/features/edge-cut, lib/mesh/cut-tree.ts, lib/mesh/cut-walk.ts)

Every [D] item below is ported. Choices made where Hammer is undefined or not reproducible:

| item | Hammer | port |
|---|---|---|
| listA mesh order (Part C §9) | CMapMesh heap address: depends on the heap's state, not reproducible | first appearance in the point list |
| failed three-plane intersection in 0x18031cdd0 (Part B §4) | stale / uninitialised stack points | no candidate |
| AddEdgeToFace spur branch (Part C §2.2) | settled 2026-12-06 [D] | as Hammer (`lib/mesh/cut-walk.ts` addEdgeToFace) |
| subdivided edges, level > 0 (0x180cc1d20, Part D §5.1) | settled 2026-12-06 [D] | as Hammer (`cut-edge-line.ts`) |
| point marker size (Part D §0.3) | settled 2026-12-06 [D]: a square 2·size px wide | 2·size px (`gizmo-screen.ts` markerPx) |
| 0x180317760 vertex branch outputs (Part D §1.6) | settled from the disassembly: true with zero outputs on a straight corner (dot ≤ −0.99), false otherwise | as Hammer |
| face handle liveness in 0x180317760 | the face handle must be live | null when not live |
| snap rings (Part D §1.1) | the snap helper is drawn, but 0x1808af460 only feeds it grid / work-plane results the cut tool never asks for | not drawn |
| loop preview contents (Part C §9 first bullet) | settled by Part A §2 | as Part A §2 |

The component hover of the mesh selection tools (CBaseMeshSelectionTool +0x238) does not run while the Cut tool is
active (the cut tool is not a selection tool); `Viewport.tsx` skips it for tool 17 and Activate clears it.


---

# Part A

## CToolEdgeCut: hover pick (snapping off), loop-cut preview, option toggles

hammer.dll build 20261112. Markers: [D] read from the decompile or disassembly; [I] inferred from the evidence given;
[O] open, with what is unknown. All screen distances are pixels from the view's WorldToScreen (view vf 0x38).
"pm" = CMapMesh::GetPolygonMesh(mesh). "M" = the mesh node's world matrix (mesh vf 0xa0, 3x4). "Mi" = MatrixInvertTR(M)
(0x180bfa9b0; ported in features/edit/paste-place.ts and texture-projection/projection-math.ts). xform(M, p) =
0x180bfde00 (forwards to 0x180bfcfe0 with M's rows), which transforms a point.

### 0. Data

#### 0.1 Cut point (0x60 bytes) [D]
| off | field | filled by the hover as |
|---|---|---|
| +0x00 | int type | -1 none, 0 vertex, 2 edge, 3 face. Nothing in the tool's code (0x180314000 .. 0x180323000) writes or tests type 1 |
| +0x04 | vec3 W | world position |
| +0x10 | vec3 L | mesh-local position = xform(Mi, W) |
| +0x1c | vec3 S | local position *on the element*, recomputed by **UpdateCutPointLocal 0x180315af0** (below) |
| +0x28 | CMapMesh* | |
| +0x30 | vertex handle (16 B: u32 index/generation, pad, ptr) | 0x3fffff = none |
| +0x40 | edge (half-edge) handle | |
| +0x50 | face handle | |

Init (0x180318f20 entry): type -1, all vec3 = 0 (DAT_181dced00 = {0,0,0}), mesh 0, all three handles 0x3fffff/0.

**UpdateCutPointLocal 0x180315af0** [D]: mesh == 0 → S = 0. Else:
- type 0: S = 0x180ccb060(pm, vertex, I) (the vertex's local position; DAT_181dcecd0 is the 3x4 identity).
- type 2: (A, B) = 0x180ccb3d0(pm, edge) (the edge's two vertices, out1 = A, out2 = B);
  t = 0x180ca13f0(pm, A, B, L, …, outParam = &t) (§1.6); S = (P(B) − P(A))·t + P(A), P = 0x180ccb060(pm, v, I).
- any other type: S = L.
0x180315780 (snap path only, called from 0x18031ab60) = "make vertex point": type 0, vertex = arg, edge = none,
then the same S rule. 0x180315720 = plain 0x60-byte copy.

#### 0.2 Face ref (0x18 bytes) [D]
{CMapMesh*, u32 face handle, pad, ptr = pm+0x88}. 0x180925370 make, 0x180925380 clear, 0x1809253a0 copy,
0x1809253c0 equal (mesh pointer equal AND handle index bits 0-21 equal AND generation bits 22-31 equal),
0x180925520 face valid, 0x180925780 vertex valid, 0x1809256a0 edge valid, 0x1809253f0 "invalid" (mesh 0 or index
0x3fffff), 0x180925500 mesh under an active deformer (ported 2026-12-10: `cut-view.ts` pickFace through `features/deformers/deformer-counts.ts` underActiveDeformer, DEFORMERS.md).

#### 0.3 View hit test (view vf 0x68) [D]
`HitTest(view, cursorPos, &results, flags, radius, 0)`. Result record stride 0xd0: +0 node pointer (dynamic-cast
0x181595064 to CMapMesh), +8 u32 face handle, +0x14 float distance, +0x18 vec3 world hit point. Flag bits as in
SELECTION.md §3.3 (8 skip the active tool's testables; 0x20 per mesh stop at the first ray, rays centre then
(0,+k),(+k,0),(0,−k),(−k,0), k = 1..radius−1; 0x40 meshes/instances only; 1 / 2 cull mode; neither = back faces
culled). 0x4000 is set whenever a non-empty face filter list exists. [D, 2026-12-06] It changes nothing for meshes:
the mesh tracer 0x1808e8c30 (from CMapMeshBase IHitTestable vf0 0x1808edf50) turns the context flags (+0x14) into
the raytrace options `(0x200 → 1) | (0x400 → 2) | (0x2000 → 4) | (0x4000 → 8)` for 0x180d3c670, which reads only
bits 0–1 (`(opts & 3) << 8`) and bit 2 (skip the 0x29f8 lookup); bit 3 is never read. So the filter acts only after
the hit test, in the loop below, as the port does.
Results are taken in list order, nearest first (HitTest, `viewport/hit-test.ts`).

#### 0.4 Tool fields used [D]
+0xf0 session; **+0xf8 int pick radius = 8** (ctor 0x180337900 at 0x180338748: `mov [rsi+0xf8], 8`; never
written elsewhere in the dumped code); +0x110 hover cut point; +0x170 loop preview vector; +0x188 CEdgeCutToolState
(IUndoable); +0x198/+0x1a0 placed points (count/data); +0x1b0 mode; +0x1b4 even; +0x1b5 flip; +0x1b6 selection only;
+0x1b8 freeze. Ctor zeroes +0x198, +0x1b0, +0x1b4/5 (word), +0x1b6, +0x1b8; +0x110 = -1.

### 1. Hover pick, snapping off: 0x180318f20(tool, out, view, cursorPos) [D]

#### 1.1 Face filter list F (CUtlVector<face ref>) [D]
```
F = empty; edgeSet = null
if tool.selectionOnly (+0x1b6):
    set = 0x18089dc40(session+0x138→+0x130)        // current selection set: set[+0x50 + 8*idx], idx = +0x10 < 8, else null
    if set:
        if set.vf0x250() type == face-set type (DAT_1821df4d8, 0x18091ece0):
            F = copy of the selected faces (0x18091ec10)
        elif type == edge-set type (DAT_1821df4a8, 0x180917f80):
            0x180916630(set, &F): edges grouped per mesh (0x180917a70); per mesh, per edge:
                (A, B) = GetFacesConnectedToEdge 0x180cc3bd0; push A, push B   // both pushed, even an invalid B
            edgeSet = set; if set.vf0xd8() returns true: edgeSet = null    // vf 0xd8 = IsEmpty [D, below]
        // any other set type (vertex, object): F stays empty = no filter
        // vf 0xd8 [D 2026-12-10]: the set is a CPolyEdgeSelectionSet (vtable 0x1817750d8; slot 0x250 = 0x180917f80,
        // the edge-set type). Its slot 0xd8 is CSelectionSet<CMeshEdge>'s 0x1800ba420 `return *(int*)(set+8) == 0`;
        // set+8 is the count of the set's element vector (data at +0x10, 0x18 per entry: 0x180917fd0 walks it), and
        // slot 0xe0 0x1800ba410 returns the same count. So: no selected edges → no edge filter. [D], port already
        // matched (`cut-view.ts` faceFilter: `edges: edges.size ? edges : null`).
else if placedCount (+0x198) > 0:
    0x180318d30(lastPlacedPoint, &F):  (mesh 0 → nothing)
        type 3: push its face if index valid
        type 2: (A, B) = GetFacesConnectedToEdge(edge); push A if valid; push B if valid
        type 0: push every face of GetFacesConnectedToVertex 0x180323100(vertex) (MESH.md order)
        other: nothing
```

#### 1.2 Face under the cursor [D]
(inline copy of PickMeshFace 0x1800b6340 with radius 8, filter 2, onlyMeshes 1, keepDeformed 0, list F)
```
flags = F.count ? 0x4068 : 0x68          // 0x40 | 0x20 | 8 (+0x4000); no 1/2 bit → back faces culled, both 2D and 3D
hits = view.HitTest(cursorPos, flags, radius = 8)
face = none; hi = -1
if F.count == 0:
    if hits.count > 0 and hits[0].node is CMapMesh and (hits[0].face & 0x3fffff) != 0x3fffff:
        face = {hits[0].node, hits[0].face}; hi = 0       // ONLY hits[0] is tried
else:
    for i in 0..hits.count-1 (in order):
        if hits[i].node is CMapMesh and face index valid and {mesh, face} ∈ F (0x1809253c0): face = it; hi = i; break
if face mesh under active deformer: face = none; H = (0,0,0)
else H = hi >= 0 ? hits[hi].pos(+0x18) : (0,0,0)
if !faceValid(face) (0x180925520): return out (type -1)
```
Note: an empty F disables the list loop entirely (first hit only). A non-empty F skips non-listed faces (later hits).

#### 1.3 Vertex (mode 0 only) [D]
```
if tool.mode (+0x1b0) == 0:
    vref = PickMeshVertex 0x1800b78c0(view, cursorPos, r = 8, filter = 2, onlyMeshes = 1, keepDeformed = 0, list = &F)
    if vertexValid(vref) (0x180925780):
        out = {type 0, mesh = face.mesh, vertex = vref.handle, edge none, face = face.handle}
        out.W = 0x1808f7f20(vref.mesh, vref.handle)       // = 0x180ccb060(pm, v, M of vref.mesh): world position
        out.L = xform(Mi(face.mesh), W); out.S = vertex local position (0x180ccb060 with I)
```
**PickMeshVertex 0x1800b78c0** [D] (SELECTION.md §3.3 "Vertex", not ported 1:1 in web/src: ViewController.pickComp
does a whole-scene nearest-in-screen search instead):
1. `PickMeshFace(r, filter, onlyMeshes, keepDeformed, list)` → face F0, hit point H0, distance d0.
2. **0x1800b7660**: over F0's vertices (0x1800bf5a0, face loop order), world position via 0x180ccb060(pm, v, M);
   d = sqrt((sx−hx)²+(sy−hy)²) between view.WorldToScreen(v) and WorldToScreen(H0); best starts at **r + 1.0 = 9.0**;
   `d < best` (strict, first minimum wins). Returns {F0.mesh, vertex} (none if no d < 9).
3. Fallback only if F0 valid and no vertex: `HitTest(flags 0, radius r)` (all testables, back faces culled); each hit
   that is a mesh face with a valid index is kept **only if `list == null` or it is in the list** — the cut tool always
   passes a non-null list, so **with an empty F the fallback finds nothing** [D]. For each kept face i in order: step 2
   with its own hit point and threshold 9; accepted when a vertex is found and `dist_i < bestDist` (strict; bestDist
   starts at d0 and becomes dist_i).
Mesh mismatch [D]: the cut point takes mesh = face.mesh (1.2) but the vertex handle from vref; if the fallback picked a
vertex on another mesh, the handle is validated against face.mesh at 1.5 (and usually fails → 1.4/1.6).

#### 1.4 Edge [D]
Reached at 0x180319910 when `out.type == -1` (no vertex, or mode 1), or when the vertex/face of `out` fail the validity
check (face handle in face.mesh's face table +0x90/+0xa0/+0xa8, vertex in +0x20/+0x30/+0x38, generation equal).
```
eref = PickMeshEdge 0x1800b6e50(view, cursorPos, r = 8, filter = 2, onlyMeshes = 1, keepDeformed = 0, list = &F, outPt = &E)
if edgeValid(eref) (0x1809256a0):
    if edgeSet != null and FindInSet 0x1800c0a40(edgeSet+0x20, eref) == -1: goto 1.5 (rejected; out unchanged)
    out = {type 2, mesh = face.mesh, vertex none, edge = eref.handle, face = face.handle}
    out.W = E; out.L = xform(Mi(face.mesh), E); out.S = UpdateCutPointLocal (closest point on the edge, local)
```
**PickMeshEdge 0x1800b6e50** [D] (SELECTION.md §3.3 "Edge"; ported here and, without a list, in `viewport/component-pick.ts`):
1. PickMeshFace(r, filter, onlyMeshes, keepDeformed, list) → F0, H0, d0.
2. F0 valid: **FindNearestFaceEdgeOnScreen 0x1800b6aa0**(F0, H0, view, maxPx = **(float)r = 8.0**, openOnly 0, edgeSet 0).
3. F0 valid and no edge: `0x1800b66b0(view, pos, r, filter, list)` = HitTest(flags = filter 0→1, 1→2, 2→**0**,
   radius r) keeping mesh faces with valid index that are in the list (**non-null empty list keeps nothing**); per kept
   face in order: 0x1800b6aa0(face, its hit, maxPx **r + 1 = 9.0**, openOnly 0); accepted if an edge is found and
   `dist < best` (strict; best starts at d0) — replaces the edge and the face.
4. filter == 2 (always here): HitTest(flags **2**, radius r) [cull mode 1, I: front faces culled], same list rule;
   per face: 0x1800b6aa0(…, maxPx 9.0, **openOnly 1**); accepted if found and (`dist < best` or no face yet).
5. outPt = the world closest point of the winning edge.
With an empty F (no placed point, not selection-only, or an empty selection) steps 3-4 never find anything [D].

**FindNearestFaceEdgeOnScreen 0x1800b6aa0(face, H, view, maxPx, openOnly, edgeSet, outPt)** [D]:
```
Mi = MatrixInvertTR(M); Hs = WorldToScreen(H); Hl = xform(Mi, H)
best = maxPx; win = none
for e in 0x1800bf220(pm, face)         // the face's edges in loop order, each as its full edge (MESH.md §314)
    if openOnly and !IsEdgeOpen 0x180cce330(e): continue
    if edgeSet and 0x1800c0a40(edgeSet+0x20, {mesh, e}) == -1: continue
    f = 0x180cc28d0(pm, e)              // e's face, else its twin's [D, below]
    (a, b) = 0x180ccb3f0(pm, e, f)      // tail, head of e's half in f
    C = 0x180ca13f0(pm, a, b, Hl, outClosest)   // closest point on the edge polyline, local
    Cw = xform(M, C); d = |WorldToScreen(Cw) − Hs| (2D Euclid)
    if d < best: best = d; win = e; outPt = Cw            // strict, first minimum wins
return {mesh, win}
```
0x180cc28d0(pm, out, e) [D 2026-12-10] copies e and calls 0x180cc29e0(pm+8, out, e) on the topology: the half-edge
record of e (store +0x50 / +0x60 / +0x68, 0x50 bytes per record, handle checked by index and generation) gives its
face handle +0x30 when that is valid; when it is invalid (an open side) the record's twin (+0x10, checked the same
way) gives its face +0x30. An invalid e returns the static invalid handle (0x3fffff). [D], port already matched
(`cut-pick.ts` nearestEdge: `T.face[e] >= 0 ? T.face[e] : T.face[T.twin[e]]`).

#### 1.5 Keep check (0x180319f51) [D]
If out.type != -1 and mesh != 0 and the face handle is valid in mesh and (type 0: vertex valid / type 2: edge valid /
other: no check) → **done**. Otherwise → 1.6.

#### 1.6 Fallback (0x18031a0c4) [D]
```
if placedCount < 1 or modifier StartNewCut held (0x1813069d0(tool, 1)):
    eref = 0x1800b6aa0(face, H, view, maxPx = FLT_MAX (0x7f7fffff, DAT_181e51e54), openOnly 0, edgeSet, &E)
    if edgeValid(eref): out = type-2 point exactly as in 1.4 (mesh/face = face, W = E)   // nearest face edge, no px limit
    else: done (type -1)
else:
    if mode != 0: done (type -1)
    if !faceValid(face): done
    if GetFaceSubdivisionLevel 0x1809254c0→0x180d03b60(face) != 0: done (type -1)
    out = {type 3, mesh = face.mesh, vertex none, edge none, face = face.handle, W = H, L = xform(Mi, H)}; S = L
```
So the first point of a cut (no placed points) is always a vertex or an edge: away from vertices/edges it is the
face's nearest edge (screen distance to the projected closest point). A face point only exists once points are placed,
in path mode, on a level-0 face, without StartNewCut.

#### 1.7 Ordering summary
face (first hit / first listed hit) → [mode 0] vertex < 9 px of H → edge < 8 px (fallbacks only with a non-empty F)
→ no placed point or StartNewCut: nearest edge of the face, any distance → else face point (mode 0, level 0).
vec3 meanings: W world, L local, S local on element (§0.1). Constants: radius 8 (int, tool+0xf8), edge threshold 8.0,
vertex / fallback threshold 9.0 (r + 1.0, 1.0 = DAT_181e51bb4), FLT_MAX 0x7f7fffff. All comparisons strict `<`.

#### 1.8 After the pick, in Hover 0x1803172f0 [D] (for context)
- Returns at once when +0x1b8 (freeze) is set. Snapping on (tool vf 0x1b0) → 0x18031a520 instead (not covered).
- The result is copied to +0x110. If points are placed and the last one is valid: unless (StartNewCut held and hover
  type != 3), the hover must share a face with the last point: 0x180320590 = first face of 0x180315ca0(last) (vertex:
  0x180323100 faces; edge: GetFacesConnectedToEdge A, B; face: itself) that is also in 0x180315ca0(hover), same mesh
  required; none → hover cleared to the init state.
- Hover mesh change: old mesh 0x1808facd0(old, 0), new 0x1808facd0(new, 0x13); tool+0x108 = new.
- mode == 1 → 0x180316940(&hover, even, flip, tool+0x170) (§2). Then tool vf 0x178 (redraw).

#### 1.9 Not called here
0x180318430 and 0x180317760 are not callees of 0x180318f20 or 0x180316940 (callee lists + disassembly); 0x180317760
is used by 0x180318430 / 0x18031b750 / 0x18031cdd0 / 0x180320800, 0x180318430 by 0x18031ed70 / 0x180320dc0 /
0x180320ea0 (commit / path-cut side: Part B §1, Part C). 0x180315780 is snap-path only (§0.1).

#### 1.10 Port status before this pass (web/src grep; all now ported in features/edge-cut, see the top)
Not ported then: 0x180318f20, 0x1800b78c0, 0x1800b7660, 0x1800b6e50, 0x1800b6aa0, 0x1800b66b0, 0x180ca13f0, 0x180ccb060,
0x1800c0a40, 0x180cc1d20. Ported helpers: 0x180cc3bd0 facesOfEdge (lib/mesh/half-edge-order.ts), 0x1800bf220 edge
order (half-edge-order.ts hammerEdges), 0x180ccb3f0 (bridge-plan.ts, subdivision-quad-fix.ts, comp-frame.ts),
0x180ccb3d0 (clip-mesh.ts), 0x1800bf5a0 (quad-slice-faces.ts), 0x180323100 (edit-mesh*.ts), 0x180cce330
(corner-normals.ts, extrude-edges.ts), 0x180d03b60 (combine-faces.ts etc.), 0x180bfa9b0 / 0x180bfde00 (see top),
0x1808f7f20 (features/mesh/vertex-commands.ts), 0x180bf6520 (lib/mesh/wrap-face-textures.ts), 0x180cbca00
oppositeEdge (lib/mesh/subdivision-quad-fix.ts), 0x180ca3af0 (texture-projection/selection-faces.ts).

**0x180ca13f0(pm, a, b, P, outClosest, outArcT, outParamT, outSegA, outSegB, outSegT)** [D]: h = 0x180cba260(a→b);
canonical half = the lower index of h / twin(h); none → return 0. pts = 0x180cc1d20(pm, a, b, buf, 0, 0x22) (the
edge's sample polyline from a to b, n points; n < 2 → return 0). For each segment i (in order) closest point by
0x180bf5f00 with segment param u; squared distance `< best` (strict, from FLT_MAX) wins. outParamT = (i + u)/(n − 1)
(UpdateCutPointLocal uses this one), outArcT = (u·len_i + Σlen_<i)/Σlen (0x1808f3480, the hover text, uses this
one), outClosest = the point (FindNearestFaceEdgeOnScreen); a failed call leaves every output alone. [D, decompiled
2026-12-06: outParamT = lerp(i/(n − 1), (i + 1)/(n − 1), u); n = 2 on an unsubdivided edge (§4), so u there.]

### 2. Loop-cut preview 0x180316940(hover, even, flip, out = tool+0x170) [D]

**out** = CUtlVector<cut point 0x60>: +0x170 int count, +0x178 data ptr, +0x180 int capacity, +0x184 flags.
Append = 0x1803223c0; prepend = grow 0x1800ccc60 + memmove 0x181660e10 of all elements by 0x60, write at [0].
Positions P(v) = 0x180ccb060(pm, v, I) (mesh-local). Hash set "visited" of face handles (key hash
h = (x ^ x>>16)·0x85ebca6b; h = (h ^ h>>13)·0xc2b2ae35; h ^= h>>16; match = index and generation; insert 0x180323420).

```
out.count = 0
if !CutPointValid 0x180315950(hover) or hover.type != 2 or hover.mesh == 0: return 0
     // 0x180315950: type != -1, mesh, face valid, and type 0 → vertex valid / type 2 → edge valid / other → true
E0 = hover.edge; if (E0 & 0x3fffff) == 0x3fffff: return 0
(Fs[0], Fs[1]) = GetFacesConnectedToEdge 0x180cc3bd0(pm, E0)    // face of canonical half, face of its twin
append(out, hover)
P = hover.L (+0x10)
for side in 0, 1:
    face = Fs[side]; if face invalid: continue
    (T0, H0) = 0x180ccb3f0(pm, E0, face)               // tail, head of E0's half in face
    t = 0x180bf6520(P, P(H0), P(T0)) param             // t = (d·P − d·P(H0))/|d|², d = P(T0) − P(H0); 0 if |d|² < 1e-5; NOT clamped
    base = flip ? P(T0) : P(H0)
    dist = |base − P|
    edge = E0
    loop:
        if face ∈ visited: break                        // ends this side
        next = vertexCount 0x180ca3af0(face) == 4 ? EdgeAcross 0x180cbca00(pm, face, edge) : none
        if next invalid: break                          // non-quad (any count != 4) or no opposite edge
        if next == E0 (index and generation): 
            side == 0 ? append(out, hover) : prepend(out, hover)
            goto finish                                 // ring closed
        (a, b) = 0x180ccb3f0(pm, next, face)            // tail, head of next's half in face
        s = t
        if even:
            s = dist / |P(a) − P(b)|
            if s <= 0: s = 0
            if 1 <= s: s = 1
            if flip: s = 1 − s
        p = {type 2, mesh = hover.mesh, vertex none, edge = next, face = face, W/L/S = 0}
        UpdateCutPointLocal(p)                          // (with L = 0; result overwritten below)
        p.L = P(a)·(1 − s) + P(b)·s                     // computed per component as a·(1−s) + b·s
        p.W = xform(M, p.L)
        UpdateCutPointLocal(p)                          // S = closest point on `next` to L (= L on a straight edge)
        side == 0 ? append(out, p) : prepend(out, p)
        visited.insert(face)
        (A, B) = GetFacesConnectedToEdge(pm, next)
        face = (A == face) ? B : A                      // equality: index and generation
        edge = next
        if face invalid: break                          // open boundary
finish: free the set; return 1
```
Facts that follow [D]:
- EdgeAcross 0x180cbca00 (ported as oppositeEdge): the half-edge n/2 steps on in an even face; the cut tool calls it
  only when the count is exactly 4.
- In a quad (T0→H0→v2→v3), the opposite half is v2→v3: a = v2 is H0's neighbour, so the cut keeps the same relative
  position along the ring; t is computed once per side (from the hovered edge) and reused for every ring edge.
- Side 1's half of E0 is the twin, so its (T0, H0) are side 0's (H0, T0) swapped. Even, flip off: each side uses
  dist = |P(H0 of that side) − P| and puts the cut that far from `a` (the vertex on H0's rail). So side 0 keeps the
  distance to one end of the hovered edge and side 1 the distance to the other end; both equal the hover's position
  only while ring edges keep the same length. Flip on: dist = |P(T0) − P| and s = 1 − dist/len, i.e. that distance
  measured from `b` (T0's rail). Without even, flip has no effect. Lengths are mesh-local (identity matrix), so a
  scaled node changes "even" distances in world units.
- Order in out: open ring = [side-1 points, farthest first … , hover, side-0 points nearest first …]; closed ring
  (found on side 0) = [hover, side-0 points…, hover] and side 1 is never walked.
- Each generated point's face is the quad being crossed (the face holding both `edge` and `next`), not the next face.
- A face is marked visited only after its point is added; a revisit (checked before the quad test) ends that side.
- Return 1 whenever the walk started (even with only the hover in out); 0 (count 0) when the hover is not an edge.
- 0x180316940 resets out.count at entry; in mode 0 nothing clears tool+0x170 except 0x18031e2d0 (§3).

### 3. Toggle handlers [D]

All four: `if (arg == current) return;` then
```
UndoRecordStateWithDesc(GetActiveUndoHistory(), doc = tool+0xf0 ? (session+0x138 ? [session+0x138]+0x130 : 0) : 0, DESC, 0)
CUndoManager_MarkElement(GetActiveUndoHistory(), tool+0x188 /*CEdgeCutToolState*/, 1)
[mode only] 0x18031e2d0(tool)          // reset, below
field = arg
if session: view = first of session+0x130 views (+0x58 count, +0x60 array) whose vf 0x18() is true
            if view: Hover 0x1803172f0(tool, view, view.vf0x50(&tmp))   // cursor position in that view
tool.vf0x178()                         // redraw
if tool+0x100 (UI panel): 0x18027bb20(panel, tool+0x188)   // UI sync from the state
```
| handler | field | DESC (exact) | command wrapper (arg) | Qt slot (CQToolEdgeCutUI vf2 0x180084420) |
|---|---|---|---|---|
| 0x180316440 | +0x1b0 int mode | "Toggle cut mode" | 0x180322000: arg = (mode == 0) | — |
| 0x180316580 | +0x1b4 even | "Toggle uniform offset" | 0x180322020: arg = !even | slot 0 (checkbox bool) |
| 0x1803166c0 | +0x1b5 flip | "Toggle uniform offset flip" | 0x180322030: arg = !flip | slot 1 |
| 0x180316800 | +0x1b6 selection | "Toggle selection only" | 0x180322010: arg = !selection | slot 2 |

**0x18031e2d0** (mode toggle; also Cancel 0x180321f19, FinishCurrentOperation 0x180321dd0, vf21, vf23) [D]: hover
→ init (type -1, vecs 0, mesh 0, handles 0x3fffff/0); +0x170 count = 0; +0x198 count = 0 (placed points dropped);
+0x1b8 = 0; tool vf 0x178; UI sync 0x18027bb20(tool+0x100, tool+0x188) if the panel exists.

**CEdgeCutToolState** (tool+0x188, vtable 0x181e35ba8, 0x30 bytes) [D]: +8 owner tool, +0x10 copy of the placed-point
vector (0x180322180), +0x28 mode, +0x2c even, +0x2d flip, +0x2e selection. Restore vf1 0x180315df0 copies the
vector, +0x28, +0x2c, +0x2d, then UI sync — **it does not copy +0x2e** [D], so undoing "Toggle selection only" leaves
+0x1b6 unchanged. Nothing else restores it: the state's +0x2e is the tool's +0x1b6 (0x188 + 0x2e), its only writers are the ctor
0x180315d60 and the setter 0x180316800, and the panel's sync shows the value that is there.

### 4. Settled in this pass: 0x180cc1d20(pm, a, b, outPts, outNormals, max) [D]
- h = FindHalfEdge(a, b) (0x180cba260), canonical = lower index of h / twin; none or max < 2 → 0.
- Needs the position stream (slot word +0x688 type 2, index <= 5, +0x8cc flag) else 0.
- level = max(0x180d03b60(face of canonical), 0x180d03b60(face of twin)) (one face if the other side is open).
- level > 0 [D, decompiled 2026-12-06]: F = the face with the larger level (canonical face invalid → the twin's;
  twin's invalid → the canonical's; both → the twin's unless its level is lower). hA = IntoV(F, a), hB = IntoV(F, b)
  (0x180cafdd0). next(hA) == hB (0x180cc73e0; F runs a → b): X = hA, Y = hB; else X = hB, Y = hA and the result is
  reversed at the end. Points = 0x180d04070(X, side 0, index 0, …, max 17) (row 0: X's vertex to the edge midpoint)
  then 0x180d04070(Y, side 1, index 0) from its second-to-last point down to its first (column 0 back from the
  midpoint, the midpoint not repeated); nothing when n0 − 1 + n1 > max. Normals from 0x180cfc3b0 the same way.
  0x180d04070 builds the line at the face's level (COLLISION_SUBDIV_UV.md §2.6). Port: `cut-edge-line.ts` edgeLine,
  `subdivision-frame.ts` faceLine.
- level 0: exactly 2 points {P(a), P(b)} from the position stream (vertex-data rows +0x10); normals = the
  normalised sum of the two faces' normals (0x180ca2550), both entries. Returns 2.
So for an unsubdivided edge outParamT = u (segment param) [D].

---

# Part B

## CToolEdgeCut snapping candidates: port spec (hammer.dll 20261112)

Markers: [D] read from the decompile or the disassembly; [I] inferred, with the reason given; [O] open, with what
is unknown. Addresses are 20261112. The ReVa server went down part way through this pass, so the helpers after
0x1808aedc0 were read from disassembly (`tools/re/disasm.py`). Float constants were read from the binary.

Shared notation:
- `g` = grid size: GetGridSize(), or 1.0 when `doc == null` (session+0x138 == -0x10). [D]
- `WP` = the current work plane, doc+0xda8 (CWorkPlane, 0xb4 bytes; TOOLBAR.md §3.2). `toLocal(p)` =
  0x180925290 (rows at WP+0x64 = doc+0xe0c), `toWorld(p)` = 0x1809251c0 (rows at WP+0x24 = doc+0xdcc). Both are
  3x4 row-major: `out.x = ((p.y*m01 + p.x*m00) + p.z*m02) + tx`, and the same for y and z. [D] When there is no
  doc, the code uses the static DAT_18677c960 (0x180924b90 zeroes only +0xc..+0x24; the rest is BSS) [D 2026-12-11: zero
  matrices: the static lies past .data's raw end (zero-filled); its 36 references (aligned scan) are the thread-safe
  guarded constructor call 0x180320cfb (+ atexit) and read-only `doc ? doc+X : static+X` fallbacks (e.g. 0x1803ca238,
  0x18035babd, IsDefault 0x180924f50 reads)]. The tools only run with a document, so the fallback is not reached.
- `rotL(v)` = 0x180925340 = 0x180c01720(WP+0x64, v): v times the to-local rows, no translation [D] (2026-12-11; the
  no-translation part was [I]): the disassembly 0x180c01720–0x180c017ba reads [rcx+0/4/8], [rcx+0x10/0x14/0x18] and
  [rcx+0x20/0x24/0x28] only, never +0xc / +0x1c / +0x2c. x = (v.y·m01 + v.x·m00) + v.z·m02, likewise y and z. Port:
  `dirToLocal` (work-plane.ts), used by cut-snap-face.ts; test work-plane.test.ts (a translated plane).
- `normalize(v)` (inlined everywhere): `len = sqrt(x²+y²+z²)`; when 1e-17 (0x233877aa) <= len <= 1e17 (0x5bb1a2bc),
  `v * (1/len)`; len == 0 gives (0,0,0); any other len goes to 0x180bfcdf0 (the double-precision normalize, ported in
  `lib/mesh/f32.ts`). VectorNormalize 0x18009f970 behaves the same way (`work-plane.ts`). [D]
- Sqrt of a negative number goes to 0x1815b1000 = sqrtf with errno (NaN); this never happens for sums of squares. [D]
- Candidate (0x38 bytes, CUtlVector, appended with 0x180322960 = AddToTail): `+0 int type`, `+4 int aligned`,
  `+8 vec3 pos (WORLD)`, `+0x14 pad`, `+0x18 vertex handle (16 bytes)`, `+0x28 edge handle (16 bytes; the full
  edge, i.e. the lower-index half)`. Unused handles are invalid (index 0x3fffff, rest 0). [D]

### 0. Candidate types and the aligned flag [D]

| type | made by | meaning | handle filled |
|---|---|---|---|
| 0 | 0x18031b480 (mode 0 only) | a vertex of the face | vertex (+0x18) |
| 2 | 0x18031b750 | a point on an edge of the face | edge (+0x28) |
| 3 | 0x18031cdd0 (mode 0, points > 0, no StartNewCut, face subdivision level 0) | a point inside the face | none |
| 1 | nothing in this pipeline | in 0x18031ab60, type 1 (or anything that is not 0, 2 or 3) gives an invalid point | – |

aligned (+4): 0 = plain snap (midpoint, grid crossing, a corner of the grid cell on the face); 1 = axis-aligned with
the last placed point (a work-plane axis plane through it); 2 = aligned with the last point's "cut direction" from
0x180317760 (perpendicular to the edge the last point lies on, or along the line from the second-to-last point to
the last point). With AlignedSnap (Shift) held and points > 0, 0x18031b010 keeps only candidates whose aligned
flag is not 0 (1 or 2).

Order in the list before the de-dup in 0x18031b010: b480 (face vertices), then b750 (§2), then cdd0 (§4).
0x18031b010 then walks the list in that order and drops a candidate when `type != 0` and
`(dx²+dy²)+dz² < snap²` for any candidate already kept (the comparison is strict), where `snap = max(g*0.125, 0.03125)`.

### 1. 0x180317760(cur, prev, useWorld, outN, outB): the "cut direction" of a point [D]

`cur` and `prev` are 0x60-byte cut points; `outN` and `outB` are vec3s (may be null). It returns a bool.

```
outN = outB = (0,0,0)                       // constant 0x181dced00 = (0,0,0)
face = cur+0x50, mesh = cur+0x28
if face.index == 0x3fffff or mesh == null: return 0
M = useWorld==1 ? mesh.vf0xa0() (world 3x4) : identity
pm = GetPolygonMesh(mesh)
N = rot(M, FaceNormal(pm, face))            // 0x180ca2550 (local normal), then 0x180bfcfa0 = the rotation
                                            // part of M; not renormalised
switch cur.type:
 case 2 (edge):                             // he = cur+0x40
   if he.index == 0x3fffff: return 0
   (v0, v1) = 0x180ccb3f0(pm, he, face)     // GetEdgeVerticesOnFaceSide: tail/head of the half whose face == face
   p0 = 0x180ccb060(pm, v0, M); p1 = 0x180ccb060(pm, v1, M)   // world vertex positions
   d  = normalize(p1 - p0)
   c  = normalize(N × d)                    // (N.y d.z - N.z d.y, N.z d.x - N.x d.z, N.x d.y - N.y d.x)
   outN = d;  outB = c;  return 1
 case 0 (vertex):                           // v = cur+0x30
   if v.index == 0x3fffff: return 1         // outputs stay zero
   he = 0x180cb5ba0(pm, v, face)            // the half-edge into v in this face
   a  = head(prev(he))  (0x180cbd980, 0x180ccae80);  b = head(next(he))  (0x180cc73e0, 0x180ccae80)
   P = pos(v), A = pos(a), B = pos(b)       // 0x180ccb060 with M
   d1 = normalize(A - P); d2 = normalize(B - P)
   if dot(d2, d1) > -0.99 (0xbf7d70a4): return 0      // comiss + ja at 0x180317f68
   // straight corner: it computes normalize(N × normalize(d2 - d1)) and DISCARDS it:
   return 1                                 // jumps to the epilogue at 0x1803183b1, past the output writes
 case 3 (face):
   if !0x180315950(prev): return 0          // prev valid: type != -1, mesh, face valid, vertex/half-edge valid
   d = normalize(M·cur+0x10 - M·prev+0x10)  // the LOCAL positions, both through THIS point's mesh matrix
                                            // (0x180bfde00 = M·p) [D: disasm 0x180318151..0x180318196]
   c = normalize(N × d)
   outN = c;  outB = d;  return 1
 default: return 0
```

So outN is the normal of the "aligned" plane through the point: type 2 means the plane perpendicular to the edge,
type 3 means the plane that holds the prev→cur line and the face normal. outB is the matching in-face line
direction. The sign of d does not matter to any caller. Vertex points always give outN = 0, so they produce no
aligned-2 candidates (§2 needs |…| >= 0.0625, and in §4 see the [O] note).

### 2. 0x18031b750(tool, faceRef, hit, out): edge candidates (all type 2) [D]

```
mesh = faceRef.mesh; if null or the face is invalid: return
pm = GetPolygonMesh(mesh)
gi = min(g, 1.0)                            // "if (1.0 <= g) g = 1.0": the inset along each edge
n = tool.points.count (+0x198)
last  = n >= 1 ? points[n-1] : invalid point (type -1, handles invalid, mesh null)
prev2 = n >= 2 ? points[n-2] : invalid point
lastF = last with +0x50 (face) := faceRef.face          // the mesh (+0x28) stays last's
haveN = n > 0 ? 0x180317760(&lastF, &prev2, 1, &Nl, null) : 0      // Nl = outN in world space
L  = last+4  (world position of the last point);  lastMesh = last+0x28
edges = 0x1800bf220(pm, face)               // face loop from its first half-edge, each pushed as its full edge
                                            // (the twin when twin.index <= own index); cleared on a broken loop
for e in edges (in order):
  if tool+0x1b6 (selection cut):
    set = selection manager (doc+0x130).sets[mode] (0x18089dc40: +0x50 + mode*8 when mode (+0x10) < 8)
    if set and set.vf0x250() == EdgeSetType (0x180917f80 → DAT_1821df4a8) and !set.vf0xd8() /*IsEmpty*/:
      if 0x1800c0a40(set+0x20, {mesh, e}) == -1: continue        // RB-tree find: unselected edges are skipped
  (T, H) = 0x180ccb3d0(pm, e)               // tail, head of the full-edge half (0x180ccb7f0)
  pts = 0x1808f7ae0(mesh, T, H)             // the edge polyline in WORLD space, §5.1
  if pts.count <= 1: continue
  if 0x1808f3880(mesh, T, H, 0.5, &mid):   // §5.2: arc-length midpoint, world
    add {type 2, aligned 0, pos mid, edge e}
  for i in 0 .. pts.count-2:
    A = pts[i]; B = pts[i+1]
    d = normalize(B - A)                    // len² summed x, y, z
    A' = A + d*gi;  B' = B - d*gi           // per component: A'.x = d.x*gi + A.x, B'.x = B.x - d.x*gi
                                            // (no length check: an edge shorter than 2*gi gives A', B' crossed)
    if lastMesh == mesh:                    // the aligned candidates need the last point on this mesh
      if haveN:
        if |(A' - B') ∘ Nl| >= 0.0625:      // ∘ = per-component product (literally sqrt((dz*Nz)²+(dy*Ny)²+(dx*Nx)²))
          crossing(A', B', Nl, Nl·L) → add {type 2, aligned 2, pos P (world), edge e}
      Ll = toLocal(L); Al = toLocal(A'); Bl = toLocal(B')     // (toLocal(hit) is computed too, unused)
      for k in x, y, z:                     // work-plane axes, in this order
        if |Al[k] - Bl[k]| >= 0.0625:       // the same ∘ test with the unit axis
          crossing(Al, Bl, e_k, Ll[k]) → add {type 2, aligned 1, pos toWorld(P), edge e}
    if 0x1808af460(ctx, hit, A', B', FLT_MAX, 1, &G, null):    // §3, ctx built here every segment
      add {type 2, aligned 0, pos G, edge e}
```

with `ctx = CSnapContext(g, angleSnap (0x180886290 = g_HammerSettings+0x70 RotationSnapAngle, or 1.0 without a
doc), copy of doc+0xda8..+0xe5c, tool+0x98)`. Of these, 0x1808af460 uses only the grid size (+0) and the work
plane copy (+8).

`crossing(A, B, n, dL)` (inlined five times):
```
d0 = n·A - dL;  d1 = n·B - dL               // n·A summed (n.y A.y + n.z A.z) + n.x A.x for the world plane;
                                            // for the axis planes just A[k] - L[k]
if |d0 - d1| >= 0.001 (0x3a83126f):
   t = -d0 / (d1 - d0)
   if 0 <= t && t <= 1:  P = (B - A)*t + A  // per component
   else: no candidate
else if |d0| < 0.001: P = A
else: no candidate
```

In this one segment the aligned-2 candidate comes first, then x, y, z, then the grid crossing. The midpoint comes
once per edge, before that edge's segments.

### 3. 0x1808af460(ctx, P, A, B, maxDist, gridFlag, outPos, outT): grid crossing on a segment [D]

The routine is already ported for the box helper: `features/box-helper/grid-crossing.ts` (`nextGridCrossing`,
with the same tie rule). It runs in work-plane local space:
```
p = toLocal(P); a = toLocal(A); b = toLocal(B)
(q, t) = 0x180bf5f00(p, a, b)               // closest point on the segment, t clamped to [0,1]
                                            // (polygon-contains.ts segDist)
maxSq = maxDist < FLT_MAX ? maxDist² : FLT_MAX          // FLT_MAX here, so the test never fails
if maxSq <= |q - p|²: fail
if !gridFlag: best = q, ok
else:
  c1 = RayNextGridCrossing(ctx, q, a)       // 0x1808aedc0 [D, disasm]: planes floor(q[k]/g)*g (x,y,z), then
                                            //   floor*g + g (x,y,z), segment parameter t accepted if 0 < t <= best
                                            //   (best starts at 1.0); g = ctx+0 = the grid size (not gi)
  if c1 and |c1 - p|² < maxSq: best = c1, ok
  c2 = RayNextGridCrossing(ctx, q, b)
  if c2 and |c2 - p|² < maxSq and |q - best|² > |q - c2|²: best = c2, ok
                                            // a tie keeps c1; with no c1, best = (FLT_MAX,…) so c2 wins
outPos = ok ? toWorld(best) : (0,0,0)
return ok
```
So the grid candidate is the grid-plane crossing nearest to the projection of the hit, looked for only inside the
inset segment A'B' (t in (0,1]). Grid planes are at multiples of g from the work-plane origin, along the work-plane
axes.

### 4. 0x18031cdd0(tool, faceRef, hit, out): face candidates (all type 3) [D]

It is called only in mode 0 with points > 0, StartNewCut not held, and 0x1809254c0(face) == 0. 0x1809254c0 →
0x180d03b60 = CPolygonMesh::GetFaceSubdivisionLevel: the level byte at pm+0x1b38 for the corner of the face's first
half-edge (ported, e.g. `lib/mesh/extrude-faces.ts`). So a subdivided face gets no face candidates.

```
face valid else return; M = mesh.vf0xa0()
m = FaceVertexCount(pm, face)               // 0x180ca3af0
V = 0x180cc3290(pm, face, M)                // world corner positions: head of each half-edge from the face's
                                            // first, i.e. loop[1] … loop[0] (MESH.md); ported in bridge-plan.ts
Vl = toLocal(V[i]) for all i                // the WP is 0x1800cf7b0(tool) = doc+0xda8 (or the static default)
h  = toLocal(hit)
g  = grid size (1.0 also when the session is null)
lo = (floor(h.x/g)*g, floor(h.y/g)*g, floor(h.z/g)*g);  hi = the same with ceil
poly = 0x180d1c750(Vl, m)                   // triangulates the loop (0x180d221a0 → 0x180d22840 + triangulator
                                            // 0x180d25020; ported as polygon-contains.ts triangulatePolygon);
                                            // poly+4 = the polygon normal [D, 2026-12-06: 0x180d221a0 copies the
                                            // points and calls 0x180d22840, which writes the bounds at +0x10 and
                                            // 0x180bfb320(points, n, poly+4) = the Newell normal / (|n| + FLT_EPS)]
// ---- aligned face points (points > 0, which always holds here) ----
last' = points[n-1] with face := faceRef.face;  prev2 = points[n-2] or invalid
Ll = toLocal(last+4)
R  = sqrt((hi.z-lo.z)² + (hi.y-lo.y)² + (hi.x-lo.x)²) + 1.0
for k = 3, 2, 1, 0:
  if k < 3: a = e_k; B = (0,0,0)
  else: if !0x180317760(&last', &prev2, 1, &Nl, &Bl): continue
        a = rotL(Nl); B = rotL(Bl)
  if |poly.normal · a| > 0.99 (0x3f7d70a4): continue        // test is "<= 0.99 → go"
  n1 = VectorNormalize(a); P1 = (n1, n1·Ll)
  for j = 0, 1, 2 (j != k; for k == 3 all three):
    e = VectorNormalize(e_j)
    c = a × e                               // (a.y e.z - a.z e.y, a.z e.x - a.x e.z, a.x e.y - a.y e.x), a not normalized
    cd = c·h                                // summed (c.z h.z + c.y h.y) + c.x h.x
    for side in (lo, hi):
      P2 = (e, e·side)
      X1 = 0x180c010b0(P1, P2, (c, cd + R)) // three-plane intersection; output left UNTOUCHED when
      X2 = 0x180c010b0(P1, P2, (c, cd - R)) //   |det| < FLT_EPSILON (1.1920929e-07)
      if 0x180d22fe0(poly, X1, X2, &Q):     // §5.4
        aligned = 1
        if k == 3:
          Lw = toLocal(last+4)
          Q  = 0x180bf5cd0(Q, Lw, Lw + B)   // projection on the infinite line (start when |d|² < 1e-5)
          aligned = 2
        add {type 3, aligned, pos toWorld(Q)}
// ---- the 12 lines of the grid cell around the hit, each 1.0 (absolute, not g) past the cell ----
for s in S[0..11]:
  if 0x180d22fe0(poly, s.a, s.b, &Q): add {type 3, aligned 0, pos toWorld(Q)}
```

S, in this order (x lines, then y lines, then z lines):
```
 0 (lo.x-1, lo.y, lo.z) → (hi.x+1, lo.y, lo.z)     6 (hi.x, lo.y-1, lo.z) → (hi.x, hi.y+1, lo.z)
 1 (lo.x-1, lo.y, hi.z) → (hi.x+1, lo.y, hi.z)     7 (hi.x, lo.y-1, hi.z) → (hi.x, hi.y+1, hi.z)
 2 (lo.x-1, hi.y, lo.z) → (hi.x+1, hi.y, lo.z)     8 (lo.x, lo.y, lo.z-1) → (lo.x, lo.y, hi.z+1)
 3 (lo.x-1, hi.y, hi.z) → (hi.x+1, hi.y, hi.z)     9 (lo.x, hi.y, lo.z-1) → (lo.x, hi.y, hi.z+1)
 4 (lo.x, lo.y-1, lo.z) → (lo.x, hi.y+1, lo.z)    10 (hi.x, lo.y, lo.z-1) → (hi.x, lo.y, hi.z+1)
 5 (lo.x, lo.y-1, hi.z) → (lo.x, hi.y+1, hi.z)    11 (hi.x, hi.y, lo.z-1) → (hi.x, hi.y, hi.z+1)
```
These give the points where the grid lines of the hit's cell pierce the face (in work-plane space). For k < 3 the
aligned-1 points lie on the line {x_k = L_k, x_j = lo_j or hi_j}: the face point that is axis-aligned with the
last point on a grid line of the cell. For k == 3 the aligned-2 points lie where the plane P1 (§1) meets the grid
planes of the cell, pulled onto the in-face line through L along B.

With k == 3 and outN == 0 (the last point is a vertex on a straight corner, 0x180317760 returns 1), a = 0 and
c = 0, so 0x180c010b0 fails and X1/X2 are uninitialized stack (k == 3 is the first pass). The same happens
whenever a ∥ e_j. Hammer reads what the stack held there, so it has no fixed answer; the port makes no candidate.

### 5. Mesh helpers

#### 5.1 0x1808f7ae0(mesh, T, H, out) → 0x180cc1d20: edge polyline [D, disasm]
`n = 0x180cc1d20(pm, &T, &H, buf, null, 34)`, then each point goes through `mesh.vf0xa0()` (0x180bfde00 = M·p)
into `out` (vec3, stride 0xc). 0x180cc1d20 finds the half-edge T→H (0x180cba260 FindHalfEdge) and its full edge,
and needs the position stream (pm+0x688 type 2, slot < 6, enabled at pm+0x8cc[slot]; stream pm+0x8d8+slot*0x18).
Level = max of the subdivision levels (0x180d03b60) of the faces on both sides (one side when the other is open).
- **Level 0**: returns 2 points, `[P(T), P(H)]` from the position stream (vertex record +0x10 = data index). Normals,
  when asked for (null here), = the normalized sum of the two face normals.
- **Level > 0** [D]: row 0 of one corner and column 0 of the other (0x180d04070), joined at the edge midpoint, a → b
  (§4); up to 34 points. The edge candidates then follow the displaced border: the arc midpoint (0x180ca3b10) and
  per-segment crossings on every sample segment.
- Returns 0 when there is no position stream or the handles are invalid.

#### 5.2 0x1808f3880(mesh, T, H, t=0.5, out) → 0x180ca3b10: point at arc-length t [D, disasm]
```
out = (0,0,0); fail unless the edge T→H exists and 0 <= t <= 1
pts = 0x180cc1d20(pm, T, H, …, 34) (local); n <= 1 → fail
Ltot = Σ |pts[i] - pts[i-1]|   (each sqrt((dy² + dz²) + dx²)… component order as in the asm); target = t*Ltot
acc = 0; for i = 1 .. n-1: s = |pts[i]-pts[i-1]|; if acc + s >= target: u = (target-acc)/s;
          out = pts[i-1] + (pts[i]-pts[i-1])*u; return true; acc += s
fail
```
The wrapper then writes `M·out` even on failure; b750 adds the midpoint only when it returns true. With 2 points:
`mid = P0 + (P1-P0)*0.5` (local, then world). [D] (A zero-length edge gives 0/0 = NaN, which is not handled.)

#### 5.3 0x180ccb3d0(pm, e, &T, &H) [D]
`0x180ccb7f0(pm+8, e)`: tail and head of half-edge e. Ported in `lib/mesh/clip-mesh.ts`.

#### 5.4 0x180d22fe0(poly, a, b, out): segment through the triangulated polygon [D, disasm]
```
out = (0,0,0)
for each triangle (A, B, C) in poly's index list (+0x3d0, count +0x3c8, in order):
  n  = normalize(cross(B - A, C - A));  n2 = VectorNormalize(n)
  dA = n2·A;  d0 = n2·a - dA;  d1 = n2·b - dA
  if |d0 - d1| < 0.001:  if |d0| < 0.001: P = a  else next
  else: t = -d0/(d1 - d0); if t < 0 or t > 1: next;  P = a + (b - a)*t
  if 0x180d22c20(A, B, C, P, n): out = P; return true      // polygon-contains.ts inTriangleN (−1e-7 edge
                                                           // tests along n, or within 1e-14² of an edge)
return false
```

#### 5.5 Other helpers
| addr | what | web/src |
|---|---|---|
| 0x1809254c0 | `mesh ? 0x180d03b60(pm, face) : 0`: the face's subdivision level | 0x180d03b60 ported (combine-faces.ts, extrude-faces.ts) |
| 0x180d03b60 | level byte pm+0x1b38 of the corner of the face's first half-edge (0x180cc4210, 0x180cc1130) | yes |
| 0x1809251c0 / 0x180925290 | WP to-world / to-local, formulas above | 0x180925290 in screen-to-workplane.ts; work-plane.ts toLocal/toWorld |
| 0x180924b90 | constructor of the static fallback WP (zeroes +0xc..+0x24) | no (not needed) |
| 0x1808ae610 CSnapContext | `{+0 grid, +4 angle, +8 WP copy 0xb4, +0x30 owner}` | concept in grid-crossing.ts |
| 0x180886290 | `g_HammerSettings+0x70` (0x1808479c0: `movss xmm0,[rcx+0x70]`) = RotationSnapAngle; not used by 0x1808af460 | store `angleSnap` |
| 0x1800c0a40 | RB-tree find of {node ptr, handle} in a selection set (+0x20), ordered by pointer then index; returns -1 when absent | no |
| 0x18089dc40 | selection manager: the set of the current mode (+0x10 < 8 → +0x50 + mode*8) | no |
| 0x180917f80 | the edge-set type id (DAT_1821df4a8); vf 0x250 = set type, vf 0xd8 = IsEmpty (SELECTION.md QuickHide) | no |
| 0x180bfcdf0 | double-precision normalize, returns the length clamped to FLT_MAX | f32.ts normDouble |
| 0x1815b1000 | sqrtf with errno | – |
| 0x180c010b0 | three-plane intersection, false (output untouched) when abs(det) < FLT_EPSILON; uses all three d | wrap-face-textures.ts meetPlanes (only the d3 = 0 case there) |
| 0x180bf5cd0 | projection on the line a→b (a when abs(d)² < 1e-5) | snap-grid-mesh.ts, bridge-drag.ts |
| 0x180bf5f00 | closest point on segment, t clamped to [0,1] | polygon-contains.ts segDist |
| 0x180ca2550 | face normal (local) | corner-normals.ts |
| 0x180bfcfa0 | rotation part of a 3x4 times a vector (no renormalize) | DISPLACEMENT_TERRAIN.md mapping |
| 0x180ccb060 | vertex position through a matrix | MESH.md |
| 0x180ccb3f0 | edge vertices on a given face's side | MESH.md |
| 0x180cb5ba0 / 0x180cbd980 / 0x180cc73e0 / 0x180ccae80 | half-edge into v in a face / prev / next / head | PatchMesh / HalfEdgeMesh |
| 0x1800bf220 | the face's edges (full edges) in loop order | half-edge-order.ts, extrude-edges.ts |
| 0x180322960 | CUtlVector<candidate 0x38>::AddToTail | – |

### 6. 0x18031ab60(tool, out, faceRef, hit, candidates): pick the winner and fill the cut point [D]

```
best = none; bestD = FLT_MAX
for c in candidates (index order; the 4x unroll keeps the order):
  d = (hit.y-c.y)² + (hit.x-c.x)² + (hit.z-c.z)²      // WORLD 3D squared distance to the trace hit
  if d < bestD: best = c; bestD = d                    // strict: the first of equal distances wins
out = {type 3, +4 0, +0x10 0, +0x1c 0, mesh faceRef.mesh, vertex invalid, half-edge invalid, face faceRef.face}
if mesh != null:
  out+4    = best ? best.pos : (0,0,0)                // WORLD position
  out+0x10 = MatrixInvertTR(mesh.vf0xa0()) · out+4    // 0x180bfa9b0 + 0x180bfde00: MESH-LOCAL position
  0x180315af0(out)                                    // anchor +0x1c, below
switch best.type (none counts as -1):
  0: 0x180315780(out, best.vertex)   // type 0, vertex := handle, half-edge invalid, then anchor again
  2: out.type = 2; vertex invalid; half-edge (+0x40) := best.edge; 0x180315af0(out)
  3: stays type 3 (face point)
  else (-1, 1): out := the invalid point (type -1, every handle invalid, mesh null)
```
So in snapping mode the cut point is always a candidate's position. A face hit with no candidate gives no point;
the raw hit is never a candidate.

0x180315af0 / the end of 0x180315780: the local anchor `+0x1c` (vec3), recomputed from topology [D]:
- mesh null → (0,0,0) (constant 0x181dced00).
- type 0: `0x180ccb060(pm, vertex, identity 0x181dcecd0)` = the vertex's local position.
- type 2: (T, H) = 0x180ccb3d0(edge); `t = 0x180ca13f0(pm, T, H, out+0x10, …)`; `+0x1c = (P(H)-P(T))*t + P(T)`
  (local, straight lerp). 0x180ca13f0 walks the 0x180cc1d20 polyline, finds the closest point per segment
  (0x180bf5f00, a squared distance strictly below the best wins: the first segment on a tie) and returns
  outParamT = (i + u)/(n − 1) [D, 2026-12-06]. On a subdivided edge the anchor is then the straight lerp at that
  parameter, off the curve, as Hammer.
- type 3 (or anything else): `+0x1c = +0x10`.

Cut point fields, settled: `+4` = world position, `+0x10` = mesh-local position (inverse world matrix · +4),
`+0x1c` = local position snapped to the element (vertex position, point on the straight edge, or +0x10 for a face).
0x180317760 reads +0x10 (through M) for face points, so a face point's direction uses its local position.

### 7. Settled questions (summary)

- **Grid snapping on the face** is in work-plane space (doc+0xda8), with grid planes at multiples of g from the WP
  origin along the WP axes, not in the face plane. On edges (§3) it gives the nearest grid-plane crossing to the
  projected hit inside the inset edge. Inside the face (§4) it gives the points where the 12 lines of the hit's
  grid cell pierce the face polygon. Only non-subdivided faces get face points.
- **Edges** give the arc-length midpoint (t = 0.5, type 2, aligned 0, once per edge), grid crossings, and the
  aligned crossings. There are no other fixed t values. Each segment is inset by min(g, 1) at both ends before the
  crossing and grid tests (the midpoint is not inset).
- **Aligned**: 1 = on a work-plane axis plane through the last point (x, y, z planes; edges in b750, face grid lines
  in cdd0); 2 = on the plane from 0x180317760 through the last point: perpendicular to the last point's edge (last
  point on an edge), or along the prev→last line (last point on a face; second-to-last point needed). A last point
  on a vertex gives no aligned-2. b750 needs the last point on the same CMapMesh. cdd0 does not check the mesh, but
  0x180317760 then reads the hover's face handle on the last point's mesh, whatever mesh that is; the port does the same
  (`cut-snap-face.ts`: the last point with the hover's face).
- **Strictness**: the de-dup uses `<` (snap²); the winner uses `<` (first wins); crossings need `|d0-d1| >= 0.001`
  and `0 <= t <= 1`, or parallel with `|d0| < 0.001`; the non-parallel test needs `>= 0.0625` (0x3d800000); face
  tilt goes ahead when `<= 0.99`; 0x180317760's straight-corner test is `<= -0.99`; RayNextGridCrossing needs
  `0 < t <= best`; segment/triangle needs `0 <= t <= 1`.
- **Constants**: 0.125 (0x3e000000) and 0.03125 (0x3d000000) for the snap radius; 0.0625; 0.001; 0.99; -0.99;
  1e-17 and 1e17 (normalize window); 0.5 (midpoint, 0x3f000000); FLT_MAX (0x7f7fffff); 1.0 (cell overhang and the
  R pad); FLT_EPSILON 1.1920929e-07 (three planes); 1e-5 (line projection); -1e-7 and 1e-14 (in triangle).

### 8. Open items
- Settled 2026-12-06: 0x180cc1d20 / 0x180ca3b10 / 0x180ca13f0 on subdivided edges (§4, §5.1); poly+4 is the Newell
  normal written by 0x180d22840 (§4).
- After a failed 0x180c010b0 X1/X2 are what the stack held (§4): the port makes no candidate.
- Settled 2026-12-24: the float order. 0x180d22fe0 gives the port's bits on the dll's own outputs (`cut-snap-face-float.test.ts`);
  0x180ca3b10's lengths sum y², z², x² (0x180ca3e9a, 0x180ca3f19) and its point is (b − a)·t + a (0x180ca3fbf .. 0x180ca3fec), as
  `cut-edge-line.ts`.

---

# Part C

## CToolEdgeCut apply path (hammer.dll 20261112): port-grade spec

Markers: **[D]** read from decompile (and disassembly where noted), **[I]** inferred from context, **[O]** open.
All addresses are build 20261112 (Ghidra). MESH.md often cites 20261124 addresses, which sit 0x10 lower for the
CPolygonMesh band (e.g. SplitEdge 0x180c916a0 here = 0x180c91690 there, AddEdgeToFace 0x180c8d5e0 = 0x180c8d5d0,
FindEdge 0x180cb0450 = 0x180cb0440, cut check 0x180cce8d0 = 0x180cce8c0, RemoveColinearVertex 0x1808e40f0 =
0x1808e4100).

Positions: everything below is **mesh-local**. Cut point +0x1c is computed by 0x180315af0 with the identity matrix
(DAT_181dcecd0); the walk reads the position stream directly. Cut point +4 is the world position (node matrix vf 0xa0).

Handles: a "full edge" / canonical half = the lower-index half of a pair (GetFullEdge 0x1800c50a0).
**FindEdge(a, b) 0x180cb0450 [D] = GetFullEdge(FindHalfEdge(a→b) 0x180cba260)**: it returns the canonical half, not
the directed half. GetEdgeVertices 0x180ccb3d0 → 0x180ccb7f0(h) [D] returns (tail(h) = head(twin h), head(h)) of the
half it is given. So "(a, b) = verts(FindEdge(x, y))" gives the canonical half's direction, which may be y→x.

---------------------------------------------------------------------------------------------------------------

### 0. Entry: Apply 0x180321dd0(tool, b) [D]

```
listA = []   // CUtlVector<{CMapMesh*, VertexHandle}>  (0x18 per entry)   = vertices
listB = []   // CUtlVector<{CMapMesh*, HalfEdgeHandle}>                   = edges
if (ApplyCut 0x18031ed70(tool, b, &listA, &listB))
    SelectResult 0x18031e3c0(tool, &listA, &listB)
Reset 0x18031e2d0(tool)
```

Reset 0x18031e2d0 [D]: hover point tool+0x110 := empty (type −1, vectors 0, mesh 0, handles invalid); loop-preview
vector +0x170 count := 0; placed points +0x198 count := 0; press-freeze +0x1b8 := 0; tool vf 0x178 (refresh); if
tool+0x100 != 0: 0x18027bb20(tool+0x100, tool+0x188) (the panel's refresh from the state, §2.3).
**No tool switch** happens in the apply path (Finish's switch back is in 0x180321eb0, outside this spec).

---------------------------------------------------------------------------------------------------------------

### 1. ApplyCut 0x18031ed70(tool, bool b, listA*, listB*) → bool [D] (main loop checked against disassembly
0x18031f390–0x18031f806)

#### 1.1 Point list

```
if tool.mode (+0x1b0) == 1:  pts = copy(tool+0x170)           // loop preview output (0x180322180 copies 0x60 each)
else:
    pts = copy(tool+0x198)                                     // placed points
    if b && pts.count == 0:                                    // B / Ctrl+B with nothing placed
        q = emptyPoint()   // type −1, mesh 0, vertex/he/face = 0x3fffff
        if AutoCutEnd 0x180318430(&tool.hover(+0x110), &q /*as "previous", empty*/, &far, &edge):
            q.type = 3
            q.mesh = tool.hover.mesh (+0x138)
            q.face = tool.hover.face (+0x160..+0x16c)
            q.+0x10 = far                                       // mesh-local
            if q.mesh: q.+4 = Transform(nodeMatrix(vf 0xa0), far)  [0x180bfde00 = M·(far,1); D, §9]
                       RecomputePos 0x180315af0(q)              // type 3: +0x1c = +0x10
            if edge valid:                                      // the far point lies on an edge
                q.type = 2; q.he(+0x40) = edge; q.vertex(+0x30) = invalid
                RecomputePos 0x180315af0(q)                     // type 2: +0x1c = closest point on the edge
            pts.append(tool.hover)                              // 0x1803223c0, copy
            pts.append(q)
if pts.count == 0: return false
```

So **b only matters in path mode with zero placed points**: it synthesizes a two-point straight cut from the hover point
across the hovered face. Loop-release passes 0, PlaceCut passes 1 (with points placed, b has no effect).
Consequence [D]: a type-3 (face-interior) hover point can never start a cut (§1.4 skips it), so B over a face
interior with no snap yields at most the far point alone → no cut. The hover leaves such a
point in path mode on a level-0 face, once a point is placed (Part A §1, `cut-pick.ts` 5).

RecomputePos 0x180315af0 [D]: mesh 0 → +0x1c = 0. type 0: +0x1c = pos(vertex). type 2: (v0, v1) = verts(he);
t = closest-point parameter of +0x10 on the edge (0x180ca13f0(mesh, &v0? , &v1?, +0x10, …, &t) [args partly lost]);
+0x1c = lerp(pos(v0), pos(v1), t) with v0 = first output of 0x180ccb3d0 (tail), v1 = head. Other types: +0x1c = +0x10.

#### 1.2 Undo, meshes, operations

```
undo = GetActiveUndoHistory(); doc = tool.session(+0xf0) ? session+0x138 → +0x130 : 0
UndoRecordStateWithDesc 0x18086e500(undo, doc, "Apply Cut", 0)

meshes  = []  // CMapMesh*, unique by polymesh, in order of first appearance in pts; points with mesh 0 skipped
for p in pts: if p.mesh && polymesh(p.mesh) not in polys:
    polys.append(polymesh(p.mesh)); meshes.append(p.mesh)
    CUndoManager_MarkElement(undo, p.mesh + 200)

trees[i] = empty CUtlRBTree<HalfEdgeHandle> per mesh   // 0x1803241e0(vec, 0, count): "new edges" set
ops[i]   = CPolygonMeshOperation("unknown", 0, 0); name := "ApplyCut" (0x180cdc7f0);
           +0xc0 := 1 (0x180cdca90, displacement-capture flag); +0x40 := 1 (0x180cdc090, bRecord)
           → equivalent to op("ApplyCut", flag 1, record 1)
for i in order: BeginOperation 0x180c96d80(polys[i], &ops[i])
```

The RB tree (node 0x18 bytes: +0 left u16, +2 right u16, +4 parent, +6 colour, +8 16-byte handle) is keyed by
**handle index only** (`h & 0x3fffff`, serial ignored) [D: 0x180322e90 Find, 0x1808df250 Insert-if-absent,
0x180322330 Remove, 0x180324390 unlink]. Node allocation (0x1808b0b50) [D]: take the free-list head (+0x14, LIFO,
linked through the right field) if any, else append (index = allocated count +0). Freeing pushes the node on the free
list head. Node indices matter only for the bug-faithful flag in §2.4.

#### 1.3 The per-point loop [D, disasm]

State: `cur = {mesh, vertex}` (invalid), `pend = {mesh, edge}` (invalid, the dangling edge of a face-interior
target), `i = 0`, `n = pts.count`.

```
while i < n:
    if !VertexValid(cur):                                 // 0x180925780: mesh != 0 and vertex handle live
        // find a start point from i on
        while i < n:
            p = pts[i]
            if PointValid(p) (0x180315950):
                if p.type == 2:
                    mi = index of p.mesh in meshes
                    v  = EdgePointToVertex 0x180320080({p.mesh, p.he}, p.pos(+0x1c), trees[mi])   // §3
                    cur = {p.mesh, v}; break
                if p.type == 0:
                    cur = {p.mesh, p.vertex(+0x30)}; break
            i++                                            // invalid points and type 3 are skipped here
            if VertexValid(cur): break                     // never true inside this loop [D, as compiled]
    next = invalid
    i++
    if i < n and pts[i].mesh == cur.mesh:
        T   = pts[i]
        pm  = polymesh(cur.mesh); mi = index of cur.mesh in meshes; tree = trees[mi]
        edges = []; flag = 0
        nv  = CutToPoint 0x1808ca9f0(pm, start = cur.vertex, target = T.pos(+0x1c), &edges, &flag, tree)  // §2
        if EdgeValid(pend) (0x1809256a0: half-edge live) and pend.edge not in edges (index AND serial):
            (e0, e1) = verts(pend.edge)                          // polymesh(pend.mesh); tail, head
            DissolveEdge 0x180ca9610(pm, pend.edge, null)        // op "DissolveEdge" (scope, 1, 1)
            if (k = tree.Find(pend.edge)) != none: tree.Remove(k)
            RemoveColinearVertex 0x1808e40f0(pm, e0, tree, 5.0)  // §4
            RemoveColinearVertex 0x1808e40f0(pm, e1, tree, 5.0)
        if T.type == 3 and edges.count > 1 and flag:
            pend = {cur.mesh, edges[edges.count − 1]}
        next = {cur.mesh, nv}
    cur = next
```

Notes [D]:
- PointValid 0x180315950: type ≠ −1, mesh ≠ 0, face handle (+0x50) live; type 0 also needs the vertex (+0x30)
  live, type 2 the half-edge (+0x40) live; type 3 only the face.
- The target point i is **not** validity-checked; only its mesh pointer, type and +0x1c are used.
- When the target is on another mesh, or CutToPoint returns invalid, `cur` becomes invalid and the search restarts
  **at i** (the failed target can itself become the next start if it is type 0/2).
- `pend` is never cleared; once dissolved its serial no longer resolves, so 0x1809256a0 fails afterwards.
- DissolveEdge runs on the current mesh's polymesh even if pend.mesh differs (vertices fetched from pend.mesh's
  polymesh) — cross-mesh case is degenerate, port literally or ignore.
- The 5.0 is xmm6 = [0x181e51d1c] = 0x40a00000 (degrees).
- Why `pend`: a face-interior target (§2) makes the walk cross to the far side of the face and split the new
  connecting edge at the target, leaving `[v→A, A→far]` with A the interior vertex. The A→far tail is remembered and
  dissolved once the next segment leaves A by another edge; then the far vertex (now a 2-edge vertex on the original
  border) and A (if v–A–next are within 5°) are removed by RemoveColinearVertex. If the cut ends at a face-interior
  point (or the next segment reuses A→far), the tail stays.

#### 1.4 Output lists [D]

Built only when listA or listB is non-null (always, in Apply).

```
listB.count = 0; reserve(listB, Σ tree.count)
setA = RBTree<{CMapMesh*, VertexHandle}> ordered by (mesh pointer as u64, then vertex index & 0x3fffff)  // 0x180322f90
for i in 0..meshes.count-1:                         // mesh order of §1.2
    pm = polymesh(meshes[i])
    for node in trees[i] in-order (ascending half-edge index):     // leftmost, then successor 0x180322b90
        h = node.handle
        if !HalfEdgeLive(pm, h): continue           // index < count, check word, serial, dense ≠ −1
        listB.append({meshes[i], h})
        (t, hd) = verts(h)                          // 0x180ccb3d0: tail, head
        setA.insertIfAbsent({meshes[i], t})         // 0x180322f90 find + 0x1803235f0 insert
        setA.insertIfAbsent({meshes[i], hd})
listA.count = 0; reserve(listA, setA.count)
for e in setA in-order: listA.append(e)             // leftmost, successor 0x180322d10
```

- listB: per mesh, the surviving "new" edges sorted by **half-edge index** (every tree entry is a canonical half, see
  §2, §4), meshes in §1.2 order.
- listA: the end vertices of those edges, unique, sorted by **(CMapMesh pointer, vertex index)**. Across meshes the
  order is by heap address: it depends on the allocator's state when the meshes were created, so no port can
  reproduce it; within one mesh it is vertex-index order. The port orders meshes by first appearance.
- Then: EndOperation 0x180caa260(polys[i], &ops[i]) for i = count−1 down to 0, op destructors, trees freed.
- Return **true** whenever pts.count > 0 (even if nothing was cut).

---------------------------------------------------------------------------------------------------------------

### 2. CutToPoint 0x1808ca9f0(pm, &out, &start, &target, edges*, flag*, tree) → out vertex [D, disasm
0x1808caa80–0x1808caf60]

(CHammerPolyMesh band; not labelled; no own operation.)

```
edges.count = 0; *flag = 0; out = invalid
v = start
loop:
    // 1. find where the straight line v→target leaves v's faces
    ok = FindCrossing 0x1808cf200(pm, v, target, &xe, &face, &X)          // §2.1
    if !ok: return out                                                     // (out invalid)
    (a, b) = verts(xe)                    // xe = FindEdge(...) = canonical half: a = its tail, b = its head
    t = ClosestOnSegment 0x180bf5f00(X, pos(a), pos(b))                   // clamped to [0,1] (§5)
    if   t < 0.001: nv = a
    elif t > 0.999: nv = b
    else:           SplitEdgeTracked 0x1808b7000(pm, a, b, t, &nv, tree)   // §2.3; failure → nv invalid
    if nv invalid: return out

    // 2. connect v to nv through the face
    e  = FindEdge(v, nv)
    e2 = invalid
    if e invalid:
        if CanCut 0x180cce8d0(pm, face, v, nv):                            // ported: connect-edges.ts canConnect
            AddEdgeToFace 0x180c8d5e0(pm, face, v, nv, &e)                 // e = GetFullEdge(new pair)
        if tree and e valid: tree.insertIfAbsent(e)                        // only newly made edges
    if e valid:
        s = ProjectParam 0x180bf5cd0(target, pos(v), pos(nv))              // unclamped
        if -0.001 < s < 1.001:
            if   s < 0.001: out = v
            elif s > 0.999: out = nv
            else:
                if !SplitEdgeTracked(pm, v, nv, s, &out, tree): return out // (out stays invalid)
                e  = FindEdge(v, out)
                e2 = FindEdge(out, nv)
                if tree and tree.Find(e2) != 0 /* node index! see 2.4 */ and flag: *flag = 1
    // 3. record
    if e  valid: edges.append(e)
    if e2 valid: edges.append(e2)
    // 4. continue or stop
    if nv == start: break                 // full handle compare (index + serial); returns out
    if v  == nv:    return out
    v = nv
    if out valid: return out
return out
```

- Crossing positions read the vertex position stream (slot word polymesh+0x688, type 2, stream ≤ 5,
  base polymesh+0x8d8+idx·0x18), row = vertex-data row (0x180cc11b0). Equivalent to `pos(vertex)`.
- If CanCut refuses, nothing is connected/recorded but the walk **continues from nv** (the split vertex stays).
- Epsilons: 0.001 = 0x3a83126f, 0.999 = 0x3f7fbe77, −0.001, 1.001 = 0x3f8020c5 (xmm10/9/12/11 from
  [0x181e51ad4]/[0x181e51bac]/[0x181e51e5c]/[0x181e51bb8]; values as Ghidra prints them).

#### 2.1 FindCrossing 0x1808cf200(pm, v, T, &edge, &face, &X) → bool [D]

```
P = pos(v)                                   // 0x180ccb060, identity matrix
d = normalize(T − P)                         // |·| < 1e-17 or > 1e17 → 0 (or 0x180bfcdf0 when ≠ 0)
faces = GetFacesConnectedToVertex 0x180323100(v)          // ported: half-edge-order.ts
bestDist = FLT_MAX (0x7f7fffff); best = none
for f in faces (in that order):
    n = FaceNormal 0x180ca2550(f)            // Newell normal (port: dissolve-edges.ts faceNormalOf)
    if |n·d| > 0.5: continue
    m  = normalize(normalize(n × d))         // 0x18009f970 renormalizes
    dm = m·P
    dd = normalize(d)·P                      // d renormalized by 0x18009f970
    h0 = IntoV(f, v) 0x180cb5ba0             // the half-edge of f whose head is v
    e  = next(h0); e2 = next(e)
    sBest = FLT_MAX; cand = none; Xc = (0,0,0)
    while e2 != h0:                          // sides e2 = next(next(h0)) … prev(h0)
        A = head(e) (0x180ccae80); B = head(e2)            // side A→B is half-edge e2
        if A != v and B != v:
            pa = pos(A); pb = pos(B)
            fa = m·pa − dm; fb = m·pb − dm
            if |fa − fb| >= 0.001:
                u = −fa / (fb − fa); if !(0 <= u <= 1): goto next
                Xs = pa + (pb − pa)·u
            elif |fa| < 0.001: Xs = pa
            else: goto next
            s = d·Xs − dd
            if 0 <= s <= sBest:
                if n · (d × (pb − pa)) <= 0:  // side faces the wrong way: occluder
                    if s < sBest: cand = none, Xc = 0
                    sBest = s
                else:
                    cand = (A, B); Xc = Xs; sBest = s
      next:
        e = e2; e2 = next(e2)
    if cand and |Xc − T| < bestDist: bestDist = |Xc − T|; best = (f, cand, Xc)
if !best: return false
edge = FindEdge(cand.A, cand.B)   // canonical half
face = best.f; X = best.Xc; return true
```

(The orientation term in the decompile is `(d.x·Δy − Δx·d.y)·n.z + (Δx·d.z − d.x·Δz)·n.y + (Δz·d.y − Δy·d.z)·n.x`
= n·(d × Δ), Δ = pb − pa.)

#### 2.2 AddEdgeToFace 0x180c8d5e0(pm, face, a, b, &out) [D, decompiled 2026-12-06]
Op scope "AddEdgeToFace" inside. a, b must be live and different, else 0.

```
hA = IntoV(face, a); hB = IntoV(face, b)                  // 0x180cafdd0: twin(h) of the first outgoing h round
                                                          //   the vertex whose face is `face`
pos = position stream (+0x688 type 2, slot <= 5, +0x8cc[slot]) or none
sA = 0x180ccf5e0(a, face); sB = 0x180ccf5e0(b, face)      // a spur end: an outgoing h (from out(v), next(twin))
                                                          //   with face(h) == face(twin(h)) == face
if sA and sB: return 0
if sA or sB:
    s = the spur end, o = the other
    if no position stream: return 0
    D = unit(P(o) − P(s)); N = 0x180ca2550(face)          // the face's Newell normal
    best = invalid; bestScore = −FLT_MAX
    for k in 0x1808b19a0(s):                              // the half-edges into s: twin(h) for h round s from out(s)
        if face(k) != face: continue
        x = head(prev(k))                                 // 0x180cbd530 = prev; record +0 = head, so x = tail(k)
        E = unit(P(s) − P(x))
        score = D·(N × E)                                 // (N.x·E.y − N.y·E.x)·D.z + (N.z·E.x − N.x·E.z)·D.y
                                                          //   + (N.y·E.z − N.z·E.y)·D.x
        if score > bestScore: bestScore = score; best = k // strict: the first maximum wins
    if best valid: (s == a ? hA : hB) = best
return SplitFace 0x180c8ce70(hA, hB, &out)
```

The unit vectors use the 1e-17 / 1e17 window (0x180bfcdf0 outside it, 0 for a zero vector). The score measures how far
D points to the left of the arriving half-edge; it does not check that D lies inside the corner, so with a spur
inside a convex corner Hammer can pick the half-edge on the far side of the spur (the port keeps that; test in
`lib/mesh/cut-walk.test.ts`). SplitFace: h0 = a→b, h1 = b→a (allocated h0 then h1), the old face keeps h0's side
with h0 first, the new face takes h1 (MESH.md §2 table / half-edge-split.ts splitFace). **out = GetFullEdge(new
pair)** [D, 0x180c8ce70 tail]. Port: `lib/mesh/cut-walk.ts` addEdgeToFace → `EditMesh.splitFaceAt` (loop positions,
since a spur vertex appears twice in the loop).

#### 2.3 SplitEdgeTracked 0x1808b7000(pm, a, b, t, &out, tree) → bool [D, disasm 0x1808b7000–0x1808b7360]

```
out = invalid
inTree = tree && tree.Find(FindEdge(a, b)) != none          // by index
if !CPolygonMesh::SplitEdge 0x180c916a0(a, b, t, &A): return false   // ported: EditMesh.splitEdge(a, b, u)
if inTree:
    ring = GetEdgesConnectedToVertex 0x1808b1460(A, 2)      // full edges round A from out(A) = n0, next(twin)
    if ring.count == 2:
        k = tree.Find(index 0x3fffff)   // [D] the key is the constant 0x3fffff (cmp ecx,0x3fffff at 0x1808b7282):
        if k != none: tree.Remove(k)    //     never matches a live entry → effectively nothing is removed
        tree.insertIfAbsent(ring[0])    // canonical A–b pair (n0/n1)
        tree.insertIfAbsent(ring[1])    // canonical a–A pair (h/t) — usually already present (same index)
out = A; return true
```

SplitEdge(a, b): h = FindHalfEdge(a→b) keeps a→A, new n0 = A→b, n1 = b→A, twin keeps A→a, new vertex A
(MESH.md §4.17). Allocation order: n0, n1, corner rows, edge row, vertex A.
For the crossing split (§2 step 1) a/b are the tail/head of the **canonical** half of the crossed edge.
For the target split (§2 step 2) a = v, b = nv.

#### 2.4 The flag (bug-faithful) [D, disasm 0x1808caf2b–0x1808caf3a]
`test ax,ax; je` after 0x180322e90: the flag is set when tree.Find(e2) returns a node index **≠ 0**, i.e. also when
e2 is absent (0xffff). In practice SplitEdgeTracked has just inserted e2 (A–nv) at a node ≥ 1, so the flag is 1
whenever a target splits the new connecting edge; it stays 0 only if A–nv sits in node 0 of that mesh's tree (node 0
recycled through the LIFO free list). A faithful port keeps node numbering (§1.2).

---------------------------------------------------------------------------------------------------------------

### 3. EdgePointToVertex 0x180320080({mesh, he}, P, tree) → vertex [D]

Turns a stored edge point into a vertex, following a colinear chain if earlier segments split the edge.

```
if mesh == 0: return invalid
pm = polymesh(mesh); visited = []          // CUtlVector<handle>, capacity 0x20
e = he
while e index != 0x3fffff:
    (a, b) = verts(e)                       // tail, head of e (first round: the stored half; later: canonical halves)
    t = ProjectParam 0x180bf5cd0(P, pos(a), pos(b))     // unclamped
    if -0.001 <= t <= 1.001:
        if t <= 0.001: return a
        if t >= 0.999: return b
        SplitEdgeTracked 0x1808b7000(pm, a, b, t, &r, tree); return r   // r invalid on failure
    x = (t > 1.001) ? b : a
    if x invalid: break
    visited.append(e)
    ring = GetEdgesConnectedToVertex 0x180323770(x, 2)   // full edges round x
    nextE = invalid
    for e' in ring:
        if e' in visited (index and serial): continue
        if AreEdgesColinear 0x1808baff0(pm, e', e, 1.0): nextE = e'; break
    e = nextE
return invalid
```

---------------------------------------------------------------------------------------------------------------

### 4. Mesh helpers

**RemoveColinearVertex 0x1808e40f0(pm, v, tree, deg) → bool** [D]. Own op "RemoveColinearVertex" (flag 0, record 1;
nested under ApplyCut so it does not record separately).
```
ring = GetEdgesConnectedToVertex 0x180323770(v, 2)       // full edges, ring order from out(v)
if ring.count != 2 or !AreEdgesColinear(pm, ring[0], ring[1], deg): return false
inTree = tree && (tree.Find(ring[0]) != none || tree.Find(ring[1]) != none)
o0 = the end of ring[0] that is not v   (verts → (tail, head); tail == v ? head : tail)
o1 = the end of ring[1] that is not v
if !RemoveVertex 0x180cd9580(pm, v, 1): return false      // ported: dissolve-edges.ts removeVertex
if inTree:
    tree.Remove(ring[0]); tree.Remove(ring[1])              // 0x180322330, by index
    e = FindEdge(o0, o1); if e valid: tree.insertIfAbsent(e)
return true
```
Port: dissolve-edges.ts removeColinearVertex has no tree; the cut needs this tracked variant.

**AreEdgesColinear 0x1808baff0(pm, e0, e1, deg)** [D]: deg = min(deg, 180); c = cos(deg·0.017453292);
invalid handle → false; d_k = normalize(p1 − p0) of each edge's two end positions (0x1808d8de0, identity);
return |d0·d1| > c. Ported: dissolve-edges.ts areEdgesColinear.

**DissolveEdge 0x180ca9610(pm, h, out*)** [D]: scope "DissolveEdge"; levels l0/l1 of face(h)/face(twin h);
CHalfEdgeMesh::RemoveEdge 0x180ca9060(h) (face of h survives); level := (l0 && l1) ? max : 0 (0x180d08150).
Ported: dissolve-edges.ts removeEdge(em, tail(h), head(h)).

**GetEdgesConnectedToVertex 0x1808b1460 / 0x180323770(v, 2)** [D]: from out(v), h → next(twin(h)) until back;
each as GetFullEdge (min index of the pair). Ported (half-edge-order.ts, edge-chain-loops.ts).

**Operation bracket** 0x180c898f0 ctor (name strncpy 0x40, +0x40 bRecord, +0xc0 flag, +0xc1 = 1), BeginOperation
0x180c96d80, EndOperation 0x180caa260 (MESH.md §1; COLLISION_SUBDIV_UV.md "Recording"): only the outermost op records.

---------------------------------------------------------------------------------------------------------------

### 5. Small math helpers [D]

- **ProjectParam 0x180bf5cd0(P, A, B, &Q, &t)**: D = B − A; |D|² < 1e-5 → t = 0, else t = (D·P − D·A)/|D|²;
  Q = A + D·t (unclamped).
- **ClosestOnSegment 0x180bf5f00(P, A, B, &Q, &t)**: same t, then clamped to [0, 1]; Q = A + D·t.
- normalize: length < 1e-17 or > 1e17 → zero vector when length == 0, else 0x180bfcdf0 (safe normalize).

---------------------------------------------------------------------------------------------------------------

### 6. AutoCutEnd 0x180318430(hover, prev, &far, &edge) → bool [D] (used only for b with no points)

```
if hover.face invalid or hover.mesh == 0: return false
if !CutDirection 0x180317760(hover, prev /*empty*/, 0 /*no node matrix*/, null, &dir): return false
pm = polymesh(hover.mesh)
C  = face corner vertices from its first half-edge (0x1800bf5a0); pc = their positions
O  = hover.pos(+0x1c)
maxP = max(0, max_k dir·(pc_k − O))
F  = O + dir·maxP
n  = FaceNormal 0x180ca2550(hover.face)
best = maxP; edge = invalid
for k = 0..|C|−1, prev = k−1 (cyclic; first side is last → first):
    s  = normalize(normalize(n × (pc_k − pc_prev)));  ds = s·pc_prev
    if s·dir >= 0: continue
    f0 = s·O − ds; f1 = s·F − ds
    if |f0 − f1| >= 0.001: u = −f0/(f1 − f0); if !(0 <= u <= 1): continue; X = O + (F − O)·u
    elif |f0| < 0.001: X = O
    else: continue
    dist = dir·(X − O); if dist <= 0: continue
    w = ProjectParam(X, pc_prev, pc_k); if w < 0 or w > 1 or best < dist: continue
    edge = FindEdge(C_prev, C_k); best = dist
far = O + dir·best          // the nearest side crossed along dir, else the far extent of the face
return true
```

CutDirection 0x180317760 is shared with the hover preview. [D] for a type-2 point: e = unit(p(v1) − p(v0)) with
(v0, v1) = the edge's vertices in the face's order (0x180ccb3f0), dir = normalize(n × e), n = face normal (with
param 3 = 0 the matrix is identity). The type-0 and type-3 branches and the role of `prev` are in
the geometry part's "0x180317760" section (port: `cut-direction.ts`); with an empty `prev` the type-3 branch takes its "no previous
point" path.

---------------------------------------------------------------------------------------------------------------

### 7. SelectResult 0x18031e3c0(tool, listA, listB) [D]

```
doc = tool.session(+0xf0) ? session+0x138 → +0x130 : 0
set = GetSelectionSet 0x18089dc40(doc); if !set: return
meshes = unique CMapMesh* (non-null): first from listA in order, then from listB      // linear search
vertsByMesh[i] = listA entries of meshes[i], in listA order                           // 0x1800c1060 n empty vectors
edgesByMesh[i] = listB entries of meshes[i], in listB order
type = set.vf_0x250()            // set type hash
if type == VertexSetType (0x18090fe90 → 0x1821df478):
    for i: SelectVertices 0x1809119d0(set, meshes[i], vertsByMesh[i], 1)
if type == EdgeSetType (0x180917f80):
    for i: SelectEdges 0x180919910(set, meshes[i], edgesByMesh[i], 1)
if type == FaceSetType (0x18091ece0):
    for i: faces = FindFacesConnectedToEdges 0x180cb62c0 → 0x180cb7150(polymesh, edgesByMesh[i], 0)
           SelectFaces 0x180922b70(set, meshes[i], faces, 1, 0)
```

- Mode 1 in all three [D]: "if the set is not empty (vf 0xd8 false) RemoveAll (vf 0xb8), then add (mode 2)". It is
  called **per mesh**, so with several meshes **only the last mesh's elements stay selected** (last = highest
  CMapMesh address among listA's meshes, §1.4) [D, bug-faithful].
- SelectVertices / SelectEdges filter handles to live ones; SelectFaces with last arg 0 also requires 0x1808dfac0(face,
  3, 1) (the selectable-face filter, MESH.md "Element numbering"). Ported in features/edit/selection.ts and callers.
- FindFacesConnectedToEdges 0x180cb7150: per edge, face(h) then face(twin h), invalid skipped, each face once,
  first-met order. Ported privately as bridge-edges.ts facesOfEdges.
- Object mode (no component set type) → nothing selected. **No tool switch, no mode switch.**

---------------------------------------------------------------------------------------------------------------

### 8. Port status of every op used (before the port; see the top for what the port did)

| Hammer | role | port |
|---|---|---|
| 0x18031ed70 ApplyCut, 0x18031e3c0 SelectResult, 0x180321dd0, 0x18031e2d0 | tool level | not ported |
| 0x1808ca9f0 CutToPoint, 0x1808cf200 FindCrossing, 0x1808b7000 SplitEdgeTracked, 0x180320080 EdgePointToVertex, 0x180318430 AutoCutEnd | cut core | not ported |
| 0x180c916a0 CPolygonMesh::SplitEdge (core 0x180c91080) | split | `lib/mesh/edit-mesh.ts` EditMesh.splitEdge(a, b, u); `half-edge-split.ts` |
| 0x180c8d5e0 AddEdgeToFace → 0x180c8ce70 SplitFace | connect | `lib/mesh/cut-walk.ts` addEdgeToFace (spur branch §2.2) → EditMesh.splitFaceAt |
| 0x180cce8d0 CanCut | connect check | `lib/mesh/connect-edges.ts` canConnect |
| 0x180ca9610 DissolveEdge → 0x180ca9060 | dissolve tail | `lib/mesh/dissolve-edges.ts` removeEdge |
| 0x1808e40f0 RemoveColinearVertex | cleanup | `dissolve-edges.ts` removeColinearVertex, **without tree** — needs the tracked variant (§4) |
| 0x180cd9580 RemoveVertex(v, 1) | cleanup | `dissolve-edges.ts` removeVertex |
| 0x1808baff0 AreEdgesColinear | test | `dissolve-edges.ts` areEdgesColinear (also edge-measure.ts copy) |
| 0x180323770 / 0x1808b1460 edges round vertex; 0x180323100 faces round vertex | rings | `half-edge-order.ts`, `edge-chain-loops.ts`, `dissolve-command.ts` |
| 0x180ca2550 face normal | normal | `dissolve-edges.ts` faceNormalOf (Newell) |
| 0x180cb5ba0 IntoV, 0x180ccae80 head, 0x180cc73e0 next | topology | EditMesh table helpers (`half-edge-mesh.ts`) |
| 0x180cb0450 FindEdge (canonical) | lookup | EditMesh.canonical / table `he()` + full |
| 0x1809119d0 / 0x180919910 / 0x180922b70 Select*, 0x180cb7150 | selection | `features/edit/selection.ts`, `bridge-edges.ts` facesOfEdges |
| 0x180c898f0 / 0x180c96d80 / 0x180caa260 op bracket | ops | `lib/mesh/op-face-flags.ts` operation() |

### 9. Open items
- The loop-cut preview vector tool+0x170 is filled by 0x180316940 with edge points (Part A §2). Apply treats it exactly like
  placed points (§1.3), with b ignored.
- Settled 2026-12-06: AddEdgeToFace spur branch (§2.2).
- CutDirection 0x180317760's type-0 and type-3 branches: Part D §1.6.
- listA mesh order across several meshes = heap address order: not reproducible (§1.4); the port uses first
  appearance.
- 0x180bfde00 in §1.1 [D 2026-12-10, disassembly]: `0x18031eee1 call [mesh vtable + 0xa0](mesh, &M at rbp+0x110)`
  (the node matrix, 3x4), then `0x18031eefd call 0x180bfde00` with rcx = &M and xmm0..2 = far.x, far.y, far.z (q.+0x10
  at rbp+0x30..0x38); the result xmm0..2 is stored to q.+4..+0xc (0x18031ef06..0x18031ef10). 0x180bfde00 builds
  (x, y, z, 0) and calls 0x180bfcfe0 with the rows M+0, M+0x10, M+0x20; 0x180bfcfe0 sets lane 3 to 1.0 (blendps
  with the constant (1,1,1,1)) and returns the three row dot products: q.+4 = M · (far, 1). [D], port already matched
  (`cut-apply.ts`: `q.W = toWorld(c, r.end)`; the browser's node frame is the origin translation).
- 0x180320800 (named in the brief) is **not** on the apply path: it is called by the hover update 0x180320ea0 and
  classifies grid/axis alignment of a segment (returns 0/1/2); 0x180322040 is the undo-element destructor and
  0x18031e090 a container clear used elsewhere — neither is called by Apply.

---

# Part D

## CToolEdgeCut (Cut tool, tooledgecut.cpp): render, panel, undo state, descriptor

hammer.dll build 20261112. [D] = read from the decompile or disassembly. [I] = inferred. [O] = open.
Colour words are RGBA bytes, byte 0 = R (`0xAABBGGRR` read as a little-endian uint32).

Sources: decompiles in `scratchpad/cut/*.c` and `scratchpad/cut2/*.c`. Disassembly of 0x18027b290, 0x18027bb20,
0x180918640, 0x181415920, 0x181415c20 and 0x180322000..0x180322030, plus the tool vtable bytes, came from
`tools/re/hdis.py`, `tools/re/disasm.py` and pefile reads of `tools/re/binaries/hammer_20261112.dll`. ReVa (:8081)
went down partway through, so everything after that was read from disassembly.

Cut-point record (0x60 bytes, shared by the hover point at tool+0x110, the placed points and the loop preview):
+0 type (0 vertex, 2 edge, 3 face, -1 none), +4 world position, +0x10 a second vec3 (used by 0x180317760 for face
points, see §1.6), +0x1c **mesh-local** position, +0x28 CMapMesh*, +0x30 vertex handle, +0x40 edge (half-edge)
handle, +0x50 face handle. A handle is invalid when `(h & 0x3fffff) == 0x3fffff`.

**IsValid(p)** 0x180315950 [D]: type != -1, mesh != null, the face handle (+0x50) is live in the polymesh. For type 0
the vertex handle (+0x30) must also be live, and for type 2 the edge handle (+0x40). Type 3 needs only the face.

---------------------------------------------------------------------------------------------------------------

### 0. Shared tables

#### 0.1 Colour settings used (g_HammerSettings colour table at 0x1824c9590 = settings+0x120) [D]

Defaults come from `HammerSettings_SetDefaultColors` 0x180847d60. Key names come from the Custom2DColors loader
0x180848450, where the key order matches the table index order. `0x180847530(settings, out, c)` copies RGB and
forces A = 255. `0x180847550(settings, out, c, a)` writes A = (int)ROUND(a·255).

| global | idx | key | default RGB |
|---|---|---|---|
| DAT_1824c95cc | 0x0f | SelectionWireframe | (80,200,255) |
| DAT_1824c95e0 | 0x14 | EdgeCutEdge | (64,255,64) |
| DAT_1824c95e4 | 0x15 | EdgeCutNewEdge | (255,255,0) |
| DAT_1824c95e8 | 0x16 | EdgeCutAlignedEdge | (255,183,45) |
| DAT_1824c95ec | 0x17 | EdgeCutAddedVerts | (255,255,0) |
| DAT_1824c95f0 | 0x18 | EdgeCutNewVert | (255,255,0) |
| DAT_1824c95f4 | 0x19 | EdgeCutExistingVert | (64,255,64) |
| DAT_1824c95f8 | 0x1a | EdgeCutMidpoint | (255,183,45) |

Custom2DColors/UseCustom can override each of these (SELECTION.md §6).

#### 0.2 Render modes (PushRenderMode 0x18141e850 / PopRenderMode 0x18141e5c0; table 0x181a3e230) [D]

Flag meanings are from BLOCK_TOOL.md §5.1: 1 wire material, 2 translucent, 0x10 D_NO_ZTEST, 0x20 D_DEPTH_BIAS,
0x80 PatternType (16 px dash / 16 px gap), and 0x100 D_THICK_LINES, which is added only when bit 1 is set and the
line width is not 0.

| mode | flags | meaning for this tool |
|---|---|---|
| 4 | 0x11 | wire lines, no z-test, solid |
| 5 | 0x21 | wire lines, depth-tested with depth bias, solid |
| 10 (0xa) | 0x91 | wire lines, no z-test, **dashed 16/16 px** (port: `viewport/components/PatternLines.tsx`) |
| 0x14 | 0x12 | non-wire material, translucent, no z-test (line width cannot apply, since bit 1 is clear) |

Other context calls:
- `SetLineWidth` 0x18141ff20 (ctx+0xc0). 2.0 = 0x40000000; 0 resets the width.
- `SetColor` 0x18141fdb0 (ctx+0xc4).
- `SetRenderLayer` 0x1812194d0 (ctx+0xa0 = layer).
- `PushTransform` 0x18141e940 → 0x18141e950; `PopTransform` 0x18141e6c0 ("matrix stack underflow").
- Line 0x181415c20(ctx, a, b): both ends take the current colour ctx+0xc4 (disasm: `r9 = ctx+0xc4` → 0x181415c40).

Layer 0xc is the overlay layer that markers and text use. [D, 2026-12-10] It is only a sort layer:
0x18141cf60 takes ctx+0xb8 when set, else ctx+0xa0 when set, else the descriptor's layer (pass 4: 0xf), and hashes
it (ToolsRenderLayer_GetHash). The depth state comes from the pipeline (§0.3: the markers' D_NO_ZTEST), not from the
layer. Every tool render callback gets a fresh CToolRenderContext: 0x18140e900 (called at 0x1814443df) sets line
width +0xc0 = 0, layer +0xa0 = 0, +0xb8 = 0, colour +0xc4 = 0xffffffff, and an empty render-mode stack. So
DrawPoints' mode-10 and mode-5 lines, which set no width, are 1 px (DrawCut always leaves width 0 behind,
0x180320ea0 line 389). The port already matched: `EdgeCutOverlay.tsx` draws them 1 px.

#### 0.3 Point marker 0x181415920(ctx, size, shape, colour, pos*, b0, b1, b2) [D args]

- It fills a descriptor and calls 0x181415550. The sprite vertex gets 2·size. In pass 4 it skips the pick-sprite
  pass (mode 0x1f).
- b0, b1 and b2 choose the pipeline through 0x181440c40: `b0 ? b2+8 : (b2 ? 6 : 4)`, then material
  `[b2 + shape·2]` and pipeline `0x182755ac0 + (b1 + b0·2)·0x3a0`.
- Every call in this tool uses shape 1.
- **Material [D, 2026-12-06]**: 0x181440c40's table 0x182756950 is filled by 0x181440eb0 from the names that
  0x18143dd40 sets: index 2 = `materials/tools/handle_square.vmat`, 3 = `handle_square_translucent.vmat` (shape 1,
  b2 = 0 / 1). handle_square is `tools_sprite.vfx` with `F_PER_POINT_SIZE 1` (thumbsrv /material).
- **Size [D, 2026-12-06]**: with S_PER_POINT_SIZE 1 the vertex program passes the vertex's `vUv_flPointSize.z`
  (= 2·size from 0x181415550) to the geometry program, which (S_WORLD_SPACE_SIZE 0) emits the corners at
  `clip.xy ± invViewportSize·s·clip.w` (PerView `_m1`, the same value the GS divides by to get pixel coordinates).
  In NDC that is ±s/W, i.e. ±s/2 px: the square is s = **2·size px wide**. A size-4 marker is 8 px, size 6 is 12.
  Port: `features/viewport/gizmo-screen.ts` markerPx (Cut tool, Clipper, sphere handles, paint hover points).
- **b0 / b1 [D, 2026-12-10]**: 0x181440eb0 builds the four marker pipelines (0x182755ac0, stride 0x3a0) in a loop
  at 0x182755e48 that sets two tools_sprite dynamic combos by token (MurmurHash2, seed 0x31415926): 0xdc45dbb1
  `D_NO_ZTEST` = b0 and 0x958d783d `D_BORDER` = b1. b2 picks the translucent material and the descriptor layer
  (b0 ? 8 + b2 : b2 ? 6 : 4). tools_sprite's compiled states (thumbsrv `--shader-src tools_sprite --states`): with
  D_NO_ZTEST, depth test and depth write are off; without it, LessEqual with depth write. With D_BORDER, the pixel
  program paints fragments within `g_flBorderWidthPx` of the sprite's pixel rectangle (the GS passes it as
  TEXCOORD2) in `g_vBorderColor`, and everything else in the vertex colour, alpha 1. Both are render attributes
  (BorderWidthPx 0x2fe78cbe, BorderColor 0x1f66a944) that the marker pipelines never set, so the defaults apply:
  1 px, (0, 0, 0). The cut tool calls 0x181415920 with (b0, b1, b2) = **(1, 1, 0)**, not (1, 0, 0) (disasm
  0x180321a0f..0x180321a2a: bytes [rsp+0x28] = 1, [rsp+0x30] = 1, [rsp+0x38] = 0; DrawCut line 406 likewise). So
  its markers draw over the scene, opaque, with a **1 px black frame**. **Port changed**: the frame was missing.
  `features/viewport/marker-material.ts` (shared, for every 0x181415920 port) and `EdgeCutOverlay.tsx` Markers.
  Cost: same draw count as before (one THREE.Points per marker list), one cached material per colour/size/flags,
  and one uniform write per draw (onBeforeRender) with no allocation.
- **Materials by shape [D, 2026-12-10]**: table 0x182756950 (filled by 0x181440eb0 from 0x18143dd40's names), index
  b2 + 2·shape: shape 1 handle_square, 2 handle_circle, 3 handle_cross, 4 handle_ring, 5 handle_square_ring,
  6 handle_edged_circle, 7 handle_diamond, 8 handle_edged_diamond, each followed by its `_translucent` variant
  (b2 = 1). handle_circle is tools_sprite with F_TEXTURED, F_ALPHA_TEST 2 (reference 0.3) and a 32×32 disc texture.
- **b2 = translucent [D, 2026-12-10]** (tools_sprite S_TRANSLUCENT 1, thumbsrv `--states`, blend words read with
  ShaderDump's per-target print): blend on, SrcAlpha / InvSrcAlpha, add; depth writes off; the pixel program outputs
  the vertex colour with its alpha, and with D_BORDER the frame gets g_vBorderColor = (0, 0, 0, 0), which blends to
  nothing. Opaque (S_TRANSLUCENT 0): blend off, depth writes on (unless D_NO_ZTEST), alpha forced to 1.
  `marker-material.ts` takes b2 (`translucent`) and per-vertex colours (`markerVertexMaterial`).
- **Every caller [D, 2026-12-10]** (99 call sites in 46 functions, read from the call-site disassembly; b = b0, b1,
  b2; `r` = a register, read at the call):

  | caller | what | shape, size | b | port |
  |---|---|---|---|---|
  | 0x180320ea0 / 0x180321930 | cut tool points | 1, 4 / var | 1,1,0 | `EdgeCutOverlay.tsx` (already) |
  | 0x1802e2d50 (0x1802e3001) | clipper new vertices, 0xff0000ff | 1, 4 | 1,1,0 | `ClipperOverlay.tsx` **changed** |
  | CBaseToolPlane::vf2 0x1800d10d0 (0x1800d1830/64) | clipper handles, 0xffffff00 | 1, handle radius | 1,1,0 | `ClipperOverlay.tsx` **changed** |
  | CToolEdgeArc::vf2 0x18030fff0 | arc handles, 0xffffff80 | 1, 4 | 1,1,0 | `EdgeArcOverlay.tsx` **changed** |
  | 0x1802d9de0 (bridge) | control points, 0xffffff80 | 1, 4 | 0,1,1 | `BridgeOverlay.tsx` **changed** (was 4 px, opaque) |
  | CSphereHelper::vf71 0x1807f8290 | radius handles, white | 1, 4 | 1,1,0 | `SphereRadiusHandles.tsx` **changed** |
  | CToolPainting 0x18034c4c0 (0x18034d558) | Show Verts, per vertex | 1, 3 | 1,1,0 | `PaintOverlay.tsx` **changed** |
  | CPaintTargetBase::vf2 0x180194280 | Debug Mode points | 1, 3 | 1,1,0 | `PaintOverlay.tsx` **changed** (was 4 px, z-tested) |
  | 0x1808fa230 (← 0x1808edc36 / 0x1808eded5) | mesh points (draw flag 2), wireframe colour | 1, 3 | 0,0,0 | `MeshDisplay.tsx` **changed** (was 3 px) |
  | 0x180393050 (vertex tool) | hovered, then the other selected vertices | 1, 6 | 1,1,0 | `MeshNode.tsx` **changed** (was 6 px, no frame; hovered now excluded from the selected list) |
  | 0x180910860 (← CToolPainting) | selected vertices in the paint tool | 1, 6 | 1,1,0 | no such overlay in the port |
  | 0x18090b430 snap helper | rings | 2, 4 / 4, R | 1,0,1 | `SnapRing.tsx` SVG rings (shape not square: not markerMaterial) |
  | CPointHelper::vf2 0x18019e360 | point helper | 2, 10 | r,0,1 | `point-handle.ts` (circle; not markerMaterial) |
  | 0x1806ba270 / 0x1806c54e0 / 0x1806c560b / 0x1806c7370 / 0x1806ca020 | gizmo centre / box / scale handles | 2 | 0,0,0 (0x1806c587b: 1,0,1) | `TranslateHandles`, `BoxGizmo`, `ScaleGizmo` draw squares / meshes: **open**, Hammer's are handle_circle |
  | CToolPivotPicker::vf2 0x180366df0 | pivot points | 2, 4 | 1,0,0 | open (circle) |
  | 0x180826d40, 0x1802cf320, 0x18032b070, CMapLatticeControlPointLocator 0x180a26df0, 0x180a27007, CMapPhysicsPin 0x180b38f00 | edged circles | 6 | various | no such overlay |
  | 0x1800a1090, 0x18019c570, CProxySelectionHelper 0x1801a06f0, CRangerTrapCableHelper 0x1802b52d0, CSmartPropConfigurationHelper 0x1802bcd50, CSweptPlayerHullHelper 0x1802c0ec0, CTileHeightHelper 0x1802c45c0, CTileToggleHelper 0x1802c6320, CToolDotaTileEditor 0x1802f8410, 0x1802f8f20, 0x1802f9630, 0x1802fa310, 0x1802fa6f0, CBarnLightHelper::vf77 0x180805a60, 0x1808088f0, 0x18080b250, CMapTerrainLayerWorldHeight 0x180b54b30, CMapIsoSurface 0x180b77070, 0x180b7b510, CMapTerrainDetail 0x180beb110 | other helpers and Dota / terrain tools | various | various | not ported |

  Cost of the changed overlays: no per-frame allocation or material change (one cached material per colour, size and
  flags, the size uniform written in onBeforeRender); lookups p95 0.77 ms per 1000 (30 runs, max 1.12 ms); the vertex
  tool's selected-point list now rebuilds when the hover moves: 10k selected vertices p50 0.35 ms, p95 0.90 ms,
  max 1.26 ms (30 runs).

---------------------------------------------------------------------------------------------------------------

### 1. Rendering

#### 1.1 Entry: IToolRenderCallbacks vf2 0x1803207b0 (vtable 0x181e35e20 slot 2; this = tool+0x10) [D]

```
SnapHelper_Draw 0x18090b430(tool+0x98)            // every pass; it returns in pass 4 by itself (CLIPPER.md §7)
if (ctx->pass(+0x40) == 5) {
    DrawCut   0x180320ea0(tool, ctx)              // hover-driven parts, §1.2
    DrawPoints 0x180321930(tool, ctx)             // placed points and committed segments, §1.3
}
```

The snap helper draws exactly as described in CLIPPER.md §7 (rings in layer 0xb: result 0xff28ffff / 0xff50ff28,
candidate (255,40,40) with alpha 255 − 239·t). The port's `ClipperSnapRing.tsx` can be reused.

The hovered mesh also changes its own draw flags. On a hover-mesh change in 0x1803172f0 the old mesh (tool+0x108)
gets `0x1808facd0(mesh, 0)` and the new one gets `0x1808facd0(mesh, 0x13)`, and tool+0x108 is set to the new mesh.
0x13 means wireframe in SelectionWireframe (bit 1), vertex points (bit 2) and the subdivision wireframe (0x10); see
COLLISION_SUBDIV_UV.md "The draw flags". When the hover mesh becomes null, the old mesh stays highlighted. Only
vf23 (Deactivate/EndCurrentOperation 0x180316360) clears it. [D]

#### 1.2 DrawCut 0x180320ea0 [D]

Locals loaded at the top: c_edge = EdgeCutEdge, c_newVert = EdgeCutNewVert, c_existing = EdgeCutExistingVert,
c_mid = EdgeCutMidpoint. EdgeCutAddedVerts and SelectionWireframe are also loaded but never used here (dead stores).
n = point count (tool+0x198), P = points (tool+0x1a0), H = hover (tool+0x110).

**Step 0.** If !IsValid(H), return. Nothing in this function is drawn without a valid hover, including the loop
preview and the segment preview.

T = the hover mesh's local-to-world (mesh vf 0xa0), M = its polymesh.

**Step 1: hovered element and text.**

*H.type == 2 and the edge handle H+0x40 is valid:*
1. (tail, head) = 0x180ccb3d0(M, edge), the edge handle's half-edge vertices (MESH.md: tail, head).
2. t = 0x1808f3480(mesh, tail, head, H.world, null, &t). It brings H.world into local space (inverse T,
   0x180bfa9b0) and calls 0x180ca13f0 for the closest point. t starts at 0 and stays 0 if the call fails.
   [D, 2026-12-06] t is 0x180ca13f0's **outArcT** (0x1808f3480 passes its &t as param 6), the arc-length fraction
   from tail (0) to head (1): 0x180ccb3d0 → 0x180ccb7f0 returns (tail, head) and 0x180cc1d20's list runs from its
   first vertex argument.
3. midpoint = (0.499 ≤ t ≤ 0.501).
4. SetColor(c_edge) and draw the edge with 0x1800b91c0(ctx, M, edge, T). In pass 5 that calls 0x180918640:
   - the edge polyline (0x180cc1d20, flags 0x22) transformed by T;
   - PushRenderMode 4, SetLineWidth 3.0, polyline 0x1814170f0 (open), SetLineWidth 0;
   - then two point markers, size **2.0**, shape 1, flags (1,0,0), colour = current colour, at the first and the
     last polyline point;
   - PopRenderMode.
   - So the hovered edge is a 3 px green line, not depth-tested, with 2-size end dots.
5. L = 0x1808f35f0(mesh, edge): the summed segment lengths of the same polyline (tail → head), each point through
   the node matrix (0x180bfde00) first [D, 2026-12-06]; map meshes carry a translation only, so the local length.
6. Text `"(%0.f : %.0f)"` of ((1 − t)·L, t·L).

*Else, H.type == 3 and n > 0:* text `"%.0f"` (string 0x181e35930) of |P[n−1].world − H.world|, the world distance.

*Both cases:* the text is drawn by 0x180320d20. With view = ctx+0x30 (skipped when null), s = view vf 0x38
(world → screen) of H.world. Then SetRenderLayer 0xc, DrawScreenText 0x181418ca0(text, (s.x + 8, s.y + 8),
0xffffffff), SetRenderLayer 0. The text's left edge sits at that pixel, vertically centred (BLOCK_TOOL.md §5.2). No
frustum check.

Vertex hovers (type 0), and face hovers with n == 0, get no element highlight and no text.

**Step 2a: path mode (tool+0x1b0 == 0).**

*Guide line (the aligned-direction ray).* It is drawn in every case below, including when StartNewCut is held.
- n == 0: 0x180320dc0(ctx, H, empty), with empty = type −1 and all handles invalid. So the guide starts at the hover
  point.
- n ≥ 1: build Q = P[n−1] with its **face handle replaced by H's face handle** (H+0x50). Q keeps P[n−1]'s type,
  positions, mesh, vertex and edge handles. prev = P[n−2] (or empty when n == 1). The guide starts at the last
  point, inside the hovered face. [D] Quirk: Q's mesh is P[n−1]'s mesh while its face index comes from the hover,
  which may be on another mesh. Port it as is.
- The guide body (inline for n ≥ 1, in 0x180320dc0 for n == 0) only draws when the point's mesh is not null and
  `0x180318430(Q, prev, &end, null)` returns true:
  - colour = EdgeCutAlignedEdge with **A = 0x80**;
  - PushRenderMode 0x14, PushTransform(mesh local-to-world), SetColor, line(Q.local (+0x1c), end), PopTransform,
    PopRenderMode;
  - the line is in mesh-local space, translucent, not z-tested, at the default width.
- 0x180318430 [D summary]: it returns 0 when Q's face handle is invalid or the mesh is null.
  - dir = 0x180317760(Q, prev, 0 (local frame, identity), null, &dir), the "aligned direction" (§1.6). It returns
    0 when there is no direction.
  - The face's vertices come from 0x1800bf5a0 and their positions from 0x180ccb060 with identity. far = max(0,
    max over vertices of dot(v − Q.local, dir)), and end = Q.local + dir·far.
  - Then each face edge (v[i−1] → v[i], with face normal n from 0x180ca2550) is tested. The edge normal is
    normalize(n × (v[i] − v[i−1])); edges whose normal satisfies dot(edgeNormal, dir) ≥ 0 are skipped. The ray is
    intersected with the others (0.001 tolerances, segment parameter in [0, 1], 0x180bf5cd0), keeping the nearest
    hit distance ≤ far. That also yields the hit edge (param 4, unused here).
  - end = Q.local + dir·best. Exact float order: follow the decompile in `cut2/180318430.c`.

*Segment preview (last point → hover).* Every condition below must hold, otherwise skip to Step 3:
- StartNewCut is **not** held (0x1813069d0(tool, 1), modifier index 1) and n ≥ 1;
- IsValid(H), IsValid(P[n−1]), and H.mesh == P[n−1].mesh;
- if H's edge handle is valid, it is not equal to P[n−1]'s edge handle (same index and generation);
- common face F = 0x180320590(H, P[n−1]) exists. That function lists H's faces with 0x180315ca0 (vertex: the faces
  around it, 0x180323100; edge: its two faces; face: itself) and takes the first one that is also among P[n−1]'s
  faces.

Then:
- a = 0x180320800(tool, P[n−1], prevOfLast = P[n−2] or empty, {mesh, F}, H.world, P[n−1].world):
  - **1, aligned to the workplane axes.** W = the document's current workplane to-local matrix (session+0x138 →
    doc+0xe0c; with no document, the static CWorkPlane DAT_18677c9c4). N = the world face normal of F through
    0x180cc2c40 with W·meshTransform (0x180bf88a0). For any k in 0..2, it returns 1 when the k-th workplane
    coordinate of H.world and P[n−1].world differ by ≤ 0.001 **and** |N[k]| < 0.999.
  - **2, aligned to the last point's direction.** Otherwise 0x180317760(P[n−1], prevOfLast, 1 (world), null, &d)
    succeeds and |dot(normalize(H.world − P[n−1].world), d)| ≥ 0.9999.
  - **0** otherwise.
- PushRenderMode 4, SetColor(a ≠ 0 ? EdgeCutAlignedEdge : EdgeCutNewEdge, A = 255), SetLineWidth 2.0,
  line(H.world, P[n−1].world).
- Then the common tail: SetLineWidth 0, PopRenderMode.

So the rubber band is 2 px, not depth-tested, and solid: orange (255,183,45) when aligned, yellow (255,255,0)
otherwise.

**Step 2b: loop mode (tool+0x1b0 == 1).** The preview list is count tool+0x170, data tool+0x178, 0x60-byte
cut-point records, built by 0x180316940 on each hover update.
1. PushRenderMode 10, colour EdgeCutNewEdge with A = round(0.376471·255) = **96** (0x180847550, float 0x3ec0c0c1).
   Lines preview[i].world → preview[i+1].world for i = 0 .. count−2. Dashed, no z-test, default width.
   PopRenderMode.
2. PushRenderMode 5, SetLineWidth 2.0, colour EdgeCutNewEdge with A = 255, the same lines again. Solid,
   depth-tested with depth bias.
3. Common tail: SetLineWidth 0, PopRenderMode.

No closing segment is added; whether the preview list repeats its first point is up to 0x180316940: it
does for a closed ring. There is no validity test per preview point.

Other modes: nothing (goto Step 3).

**Step 3: hover marker** (always reached once the hover is valid):
- SetRenderLayer 0xc;
- if H's vertex handle (H+0x30, tool+0x140) is valid → size 6.0, EdgeCutExistingVert (64,255,64);
- else if midpoint (step 1, edge hovers only) → size 6.0, EdgeCutMidpoint (255,183,45);
- else size 4.0, EdgeCutNewVert (255,255,0);
- point marker 0x181415920(ctx, size, 1, colour, H.world, 1, 1, 0);
- SetRenderLayer 0.

#### 1.3 DrawPoints 0x180321930 [D]

This runs even when the hover is invalid.
1. SetRenderLayer 0xc. For each i in 0..n−1 with IsValid(P[i]), skip the point when P[i]'s vertex handle is valid,
   P[i].mesh == H.mesh and that handle equals H's vertex handle (index and generation), because the hover marker
   draws it. Otherwise draw the point marker (size **4.0**, shape 1, EdgeCutAddedVerts (255,255,0), P[i].world,
   1, 1, 0). Then SetRenderLayer 0.
2. SetColor(SelectionWireframe (80,200,255), A = 255).
   - PushRenderMode 10. For i = 1..n−1 with IsValid(P[i−1]) and IsValid(P[i]): line(P[i−1].world, P[i].world).
     These are dashed and see-through. PopRenderMode.
   - PushRenderMode 5, the same lines again, solid and depth-biased. PopRenderMode.
   - With n < 2 the pushes and pops still happen but no lines are drawn.
   - The width is not set here, so it is whatever ctx+0xc0 holds: 0 after DrawCut's tail, so thin lines [D 2026-12-11:
     every callback's context is fresh, and 0x18140e900 stores 0 at +0xc0 (0x18140e9c5); see §1342 / line 1850].
   - There is no same-face or same-mesh test between consecutive points.

#### 1.4 Summary of what the user sees (pass 5, in order)

| # | what | colour | style |
|---|---|---|---|
| 1 | snap rings | CLIPPER.md §7 | layer 0xb |
| 2 | hovered edge (edge hover) | EdgeCutEdge (64,255,64) | 3 px, no z-test; 2-size end dots |
| 3 | "(a : b)" or "dist" text | white | screen +8,+8, layer 0xc |
| 4a | guide ray (path mode) | EdgeCutAlignedEdge, A 128 | translucent, no z-test, mesh-local |
| 4b | rubber band last → hover (path mode) | AlignedEdge or NewEdge | 2 px solid, no z-test |
| 4c | loop preview (loop mode) | NewEdge A 96 dashed, then A 255, 2 px depth-biased | |
| 5 | hover marker | ExistingVert 6 / Midpoint 6 / NewVert 4 | layer 0xc |
| 6 | placed points | EdgeCutAddedVerts, size 4 | layer 0xc |
| 7 | committed segments | SelectionWireframe | dashed see-through, then solid depth-biased |

Plus the hover mesh's own wireframe and vertex points (draw flags 0x13).

What a valid vs invalid hover changes:
- With an invalid hover, rows 2–5 are absent, rows 6–7 still draw, and the mesh highlight stays on the last
  hovered mesh.
- With a valid hover, the rubber band additionally needs the extra conditions of Step 2a.
- The loop preview is drawn only while the hover is valid.

#### 1.5 Port notes
- Draw everything as an overlay that is rebuilt from tool state. Its cost is O(points + preview + one edge), never
  per map.
- Dashed lines: `PatternLines` (16 px dash / gap, each segment starting with a dash at its first point; the first
  point is the first argument: P[i−1] for committed lines, preview[i] for the loop preview).
- Mode 5 lines: depthTest on with a depth bias (as ClipperOverlay mode 5).
- Modes 4 and 0x14: depthTest off.

#### 1.6 Aligned direction 0x180317760(p, prev, worldFlag, outA, outB) [D: summary, in full in the geometry part]

The frame is p's mesh transform when worldFlag == 1, else identity. n = the transformed face normal of p's face
(0x180ca2550 → 0x180bfcfa0). It returns 0 when p's face handle is invalid or the mesh is null.
- **Type 2 (edge):** e = normalize(head − tail) of the edge's half-edge in p's face (0x180ccb3f0, positions
  0x180ccb060). outA = e and outB = normalize(n × e), the in-face perpendicular. Returns 1.
- **Type 3 (face):** only when IsValid(prev): d = normalize(p.+0x10 − prev.+0x10). outA = normalize(n × d) and
  outB = d. Returns 1; with prev invalid it returns 0 and the outputs stay 0.
- **Type 0 (vertex):** returns 1 immediately when the vertex handle is invalid. Otherwise it uses the corner's two
  in-face edges (0x180cb5ba0, 0x180cbd980, 0x180cc73e0, 0x180ccae80) and returns 1 only when those directions are
  nearly opposite (dot ≤ −0.99); the outputs stay zero (0x180317f68, `cut-direction.ts`).

Callers use outB: the guide (0x180318430, local frame) and the aligned test (0x180320800, world frame).

---------------------------------------------------------------------------------------------------------------

### 2. Qt panel CQToolEdgeCutUI

#### 2.1 Creation [D]
- vf9 Init 0x1803160d0 allocates 0x78 bytes and constructs `QGroupBox("Edge Cut", parent 0)` with vtable 0x181e25348.
  It stores panel+0x30 = tool, zeroes +0x38..+0x70, calls the build 0x18027b290 and sets tool+0x100 = panel.
- vf14 0x180316250 creates a QVBoxLayout on the host widget, then setParent(host), show() and addWidget.
- vf15 0x1803162f0 calls setParent(0) and hide().
- vf10 0x180316210 calls panel vf 0x18(1) (deleting dtor), sets tool+0x100 = 0 and releases the renderable
  (0x181420ac0(tool+0x28)).

#### 2.2 Build 0x18027b290 [D, disassembly]

Panel fields: +0x30 tool, +0x38 "Loop cut mode" group, +0x40 "Selection mode" group, +0x48 Uniform Offset checkbox,
+0x50 Selection only checkbox, +0x58 Flip checkbox, +0x60 hotkey table, +0x68 the "Apply" row's text item, +0x70 the
"Finish" row's text item.

The outer layout is a QVBoxLayout on the panel. In order:

1. **CQHotkeyTable** (ctor 0x18133dcc0, 0x30 bytes, parent 0), addWidget, setFixedHeight(**240**), key column
   **120** (0x18133e1f0). Rows are added through 0x18133de60(table, context = tool, command, text). The key is the
   first binding of (ToolEdgeCut, command) in file order (UI.md "Clipping Tool"), and a command with no binding
   gets no row. In order:

   | # | command | text |
   |---|---|---|
   | 1 | CutEdge | `Add cut` |
   | 2 | ToggleLoopCut | `Toggle loop cut mode` |
   | 3 | AlignedSnap | `Aligned snap` |
   | 4 | ToggleSnapping | `Toggle snapping` |
   | 5 | Cancel | `Cancel and close tool` |
   | 6 | PlaceCut | `Place cut` |
   | 7 | Apply | `Apply current cut` (item kept at +0x68) |
   | 8 | Finish | `Apply and close tool` (item kept at +0x70) |

   With the default bindings the keys read: [LMouse], [V], [Shift], [Ctrl], [Esc], [B], [Space], [Enter].
   **Key text [D, 2026-12-10]**: 0x18133de60 hashes the command (lower case, MurmurHash2 seed 0x31415926) and asks
   0x18130ea60(mgr, out, target, hash), which walks the manager's binding list (+0x38 count, +0x40 array) and takes
   the **first** entry whose context hash (+0x38) and command hash (+0x48) match; no match gives "" and no row.
   0x1813436e0(binding, out) joins the binding's button codes, in their order, with "+", each named from table
   0x1822024a0 (117 names: "<NONE>", "0".."9", "A".."Z", …, "Tab", "Esc", "Shift", "Alt", "Ctrl", …, "LMouse", …;
   "???" outside 0..0x74). The list order is the files' order: ParseBindingsKV3 0x18130ff50 appends each binding
   (FUN_1800ad590(mgr+0x38)) after FindMacro (same file only), ParseInputChordString 0x1813437f0 (split on "+",
   KeepEmptyParts; each part trimmed and matched case-blind with V_stricmp_fast; an unknown or empty part fails and
   the binding is dropped) and FindBinding 0x18130df60 (the same context, command and chord again is dropped); the
   two passes after the load (0x181312d10, 0x181312960) only refresh actions and menus, nothing re-sorts. PlaceCut is
   `B` (hammer_key_bindings.txt line 542) then `Ctrl+B` (543), so its row reads **[B]**. **Port already matched** for
   every cut-tool row; the shared code did not match the formatter in four default bindings: "TAB" (shown "Tab"),
   "ctrl+alt+F11" ("Ctrl+Alt+F11"), the KV3 escape `"\\"` (one backslash) and the two GraphSceneView
   `SELECTION_*_KEY` bindings of shared_tool_key_bindings.txt, which has no such macros (Hammer drops them).
   **Port changed**: `features/commands/hammer-bindings.ts` builds the manager's list and texts this way
   (`config/key-names.ts` = table 0x1822024a0); `bind.ts` and the Key Bindings page use it, so every hotkey table,
   tooltip and the Options page print 0x1813436e0's text. Tests: `hammer-bindings.test.ts`. Cost: once at start-up,
   p50 0.78 ms, p95 1.14 ms, max 1.26 ms over 30 runs (934 bindings).
2. The key texts for ToggleLoopCutEven and ToggleLoopCutFlip, through GetInputBindManager 0x18130e640 → 0x18130ea60
   (mgr, &CUtlString, context = tool, MurmurHash2("…", 0x31415926)). An unbound command gives "" (r8 = "" when the
   string is null).
3. **QGroupBox "Loop cut mode"** (+0x38), added to the outer layout. Inside it, a QVBoxLayout with:
   - **QCheckBox `"Uniform Offset [%s]"`** (+0x48), %s = the ToggleLoopCutEven key (default **E**).
     - Tooltip: `Offset the edge a constant distance from one of the neighboring edges`.
     - setFocusPolicy(Qt::NoFocus).
     - `toggled(bool)` → slot `OnToggleEdgeLoopEven( bool )`.
   - **QCheckBox `"Flip Uniform Offset [%s]"`** (+0x58), %s = the ToggleLoopCutFlip key (default **F**).
     - Tooltip: `If using Uniform Offset, change which neighboring edge to base the offset on`.
     - NoFocus.
     - `toggled(bool)` → `OnToggleEdgeLoopFlip( bool )`.
4. The ToggleSelectionCut key (default **G**).
5. **QGroupBox "Selection mode"** (+0x40), added to the outer layout. Inside it, a QVBoxLayout with:
   - **QCheckBox `"Selection only [%s]"`** (+0x50).
     - Tooltip: `Only allow edge cuts on selected faces`.
     - NoFocus.
     - `toggled(bool)` → `OnToggleSelectionMode( bool )`.
6. `addStretch(0)` on the outer layout.

No initial checked or enabled state is set here; the refresh sets it, and Activate (vf21) calls the refresh.

#### 2.3 Refresh 0x18027bb20(panel, state = tool+0x188) [D, disassembly]

State fields (CEdgeCutToolState, §3): +0x10 point count, +0x28 mode, +0x2c even, +0x2d flip, +0x2e selection.
1. blockSignals(true) on the Uniform Offset (+0x48) and Flip (+0x58) checkboxes. The previous values are restored
   at the end. The Selection only checkbox is **not** blocked.
2. "Loop cut mode" group: setEnabled(mode == 1).
3. Uniform Offset: setChecked(even). Flip: setChecked(flip), then setEnabled(even).
4. Selection only: setChecked(selection). This can emit toggled, but the slot returns early because the value is
   unchanged.
5. Apply row text (+0x68): `"Close tool"` if mode == 1 or count == 0, else `"Apply current cut"`.
6. Finish row text (+0x70): `"Close tool"` if mode == 1 or count == 0, else `"Apply cut and close tool"`.

The build-time Finish text "Apply and close tool" is therefore only seen before the first refresh.

#### 2.4 Slots: CQToolEdgeCutUI vf2 qt_metacall 0x180084420 [D]

InvokeMetaMethod (call 0) with ids 0–2 calls the tool function with the bool argument. RegisterMethodArgumentMetaType
(call 0xc) with ids below 3 writes −1.

| id | slot | tool function | flag | undo text |
|---|---|---|---|---|
| 0 | OnToggleEdgeLoopEven(bool) | 0x180316580 | tool+0x1b4 even | `Toggle uniform offset` |
| 1 | OnToggleEdgeLoopFlip(bool) | 0x1803166c0 | tool+0x1b5 flip | `Toggle uniform offset flip` |
| 2 | OnToggleSelectionMode(bool) | 0x180316800 | tool+0x1b6 selection | `Toggle selection only` |

All three set-flag functions (and 0x180316440 for the mode) share one body. If v == the current value, nothing
happens. Otherwise:
1. `UndoRecordStateWithDesc(GetActiveUndoHistory(), doc(session+0x138 → +0x130 or 0), desc, 0)`.
2. `CUndoManager_MarkElement(history, tool+0x188 (the state), 1)`.
3. [mode only: Reset 0x18031e2d0, §3.3]
4. Set the field.
5. Find the first active view in session+0x130's view list (+0x58 count, +0x60 array, view vf 0x18 is-active).
   If one exists, recompute the hover with 0x1803172f0(tool, view, view vf 0x50 cursor). That rebuilds the loop
   preview when mode == 1.
6. tool vf47 Invalidate.
7. Panel refresh 0x18027bb20(panel, tool+0x188).

Keyboard toggles are thin wrappers that pass the negated flag [D]:
- ToggleLoopCut 0x180322000 → 0x180316440(mode == 0 ? 1 : 0);
- ToggleSelectionCut 0x180322010 → 0x180316800(!sel);
- ToggleLoopCutEven 0x180322020 → 0x180316580(!even);
- ToggleLoopCutFlip 0x180322030 → 0x1803166c0(!flip).

The keys work whatever the panel's enabled state: F toggles flip while even is off, and E/F work in path mode.

---------------------------------------------------------------------------------------------------------------

### 3. Undo state CEdgeCutToolState (tool+0x188, vtable 0x181e35ba8) [D]

#### 3.1 Layout (0x30 bytes)
- +0x00 vtable.
- +0x08 owning tool* (the live state has it; clones have 0).
- +0x10 CUtlVector<cut point 0x60>: count +0x10, data +0x18, alloc +0x20, flags +0x24. These are the tool's
  +0x198 / +0x1a0.
- +0x28 mode (tool+0x1b0).
- +0x2c even (tool+0x1b4), +0x2d flip (tool+0x1b5), +0x2e selection (tool+0x1b6).

#### 3.2 IUndoable slots
- **vf0 Clone 0x180315d60:** allocates 0x30 bytes, zeroes everything **including the tool pointer (+8 = 0)**, then
  vf1(clone, this).
- **vf1 Restore/CopyFrom 0x180315df0(this, src):** when src is not null:
  - copy the point vector (0x180322180: element-wise copy of 0x60-byte records; a grown count first fills new
    slots with type −1);
  - copy mode (+0x28), even (+0x2c) and flip (+0x2d). **The selection flag (+0x2e) is not copied** [D];
  - then, if this+8 (tool) is not null and tool+0x100 (panel) is not null, refresh the panel 0x18027bb20(panel,
    tool+0x188).
  - It does **not** recompute the hover, rebuild the loop preview or call Invalidate. The tool's slot 27
    OnUndoRedo is the base nullsub, so nothing else reacts.
- **vf2 Delete 0x180315e60:** count = 0, frees the vector, frees the object.

#### 3.3 What each undoable action captures

MarkElement is always called before the change, so the clone holds the pre-change state.

| desc | function | changes after marking |
|---|---|---|
| `Add Point To Cut` | 0x180321bc0 | appends H to the points (0x1803223c0), clears H, Invalidate, refresh. Recorded only when IsValid(H), StartNewCut is not held, and (n == 0 or H shares a face with P[n−1] (0x180320590 → 0x180925520)). Also sets +0x1b8 = 0. [D] |
| `Start New Cut` | 0x180321bc0 (StartNewCut held) | clears the points (0x180322530), then appends H. [D] |
| `Toggle cut mode` | 0x180316440 | Reset 0x18031e2d0, then mode = v; hover recompute, Invalidate, refresh |
| `Toggle uniform offset` / `… flip` / `Toggle selection only` | §2.4 | the flag, hover recompute, Invalidate, refresh |
| `Apply Cut` | 0x18031ed70 | marks each affected mesh (node+0xc8), **not** the tool state. The wrapper 0x180321dd0 then always runs Reset 0x18031e2d0, so an undo of Apply Cut restores the meshes but leaves the cut empty. [D] |

Reset 0x18031e2d0 [D]:
- hover cleared (type −1, positions 0, handles 0x3fffff, mesh 0);
- loop preview count (tool+0x170) = 0;
- point count = 0;
- +0x1b8 = 0;
- vf47 Invalidate;
- panel refresh.

Mode, even, flip and selection are left as they are.

Port consequences:
- An undo restores the points, mode, even and flip. The selection-only flag is **not** restored by undoing
  "Toggle selection only". That is Hammer's behaviour; keep it.
- After an undo the panel is refreshed, but the hover and loop preview are stale until the next mouse move. The next
  hover update rebuilds them.
- **Undo manager flow [D, 2026-12-10]**:
  - CUndoManager_MarkElement 0x18086dd10(history, tool+0x188, 1): not recording → the element's vf 0x58 (a nullsub
    here); else CUndoHistory::RecordState 0x18152aba0(history, element). The dynamic_cast to a map node fails for a
    tool state, so nothing else is marked.
  - RecordState: the element's vf7 (0x180089680, returns 1) and 0x18152b8c0 (once per element per open group: a
    second MarkElement in the same record keeps the first, pre-change clone), then a type-0 CUndoEntry 0x18152a0f0:
    live = element, clone = **vf0** (Clone 0x180315d60), parent = vf8 (0x180070e00, returns 0), index = vf10.
  - Undo / redo apply CUndoEntry::Apply 0x18152bb50 to each entry: RecordState(**opposite history**, live) clones
    the current state for redo (or undo), then **vf1(live, clone)** (0x180315df0), the parent check (unchanged: 0),
    vf5(0) (nullsub), and the clone is deleted (vf2 0x180315e60).
  - **Port already matched**: `edge-cut-tool.ts` records `recordAux(desc, stateAux(saved()))`; the store's undo /
    redo (`document-slice.ts`) take `aux.capture()` for the opposite stack, then `aux.apply()` (vf1: points, mode,
    even, flip; not the selection flag); two records in one group apply the older last (`bothAux`), as the
    once-per-group mark does.

---------------------------------------------------------------------------------------------------------------

### 4. Descriptor, vtable, status text, cursor

#### 4.1 Bind-target descriptor (vf5 0x180314440 → 0x1803144b0, static at DAT_186783d20) [D]
- Context `ToolEdgeCut`, class `CToolEdgeCut`, hash 0x4cbe905c, file `…\tools\hammer\tooledgecut.cpp`, line 0x23.
- Commands (CBaseBindableCommand, 0x240 bytes, std::function phase slots of 0x40 bytes from +0x40). The command
  flag word +0x28 stays 0 for all of them, so there is no mouse capture or pointer lock.
  - CutEdge: press 0x180321b70, drag 0x180070df0 (a bare `ret`), release 0x180321ba0. (0x180321f10, which Ghidra shows among the
    merged registrations, is Cancel's.) Port: `edge-cut-commands.ts`.
  - Finish, Apply, Cancel.
  - PlaceCut 0x180321dc0; ToggleLoopCut 0x180322000; ToggleSelectionCut 0x180322010; ToggleLoopCutEven 0x180322020;
    ToggleLoopCutFlip 0x180322030.
  - Modifiers (+0x24 = modifier index): **ToggleSnapping 0** (no handlers), **StartNewCut 1** and **AlignedSnap 2**.
    Both have press (+0x40) and release (+0x1c0) = 0x180321f50, which recomputes the hover (0x1803172f0) so the
    previews update when the modifier changes.

#### 4.2 vtable 0x181e35c10 overrides (bytes read) [D]

| slot | impl | note |
|---|---|---|
| 0 | 0x180315ef0 | dtor → 0x180315f30: frees the points vector (+0x198..), the loop preview (+0x170..), then the CBaseTool vectors, renderable 0x181420040(+0x28), base 0x181305d30 |
| 5 | 0x180314440 | descriptor |
| 9 | 0x1803160d0 | Init. Base Init (session, renderable flag 0x10 at +0x3c, +0x94 = 0) is inlined, then the panel |
| 10 | 0x180316210 | Shutdown: panel delete, renderable release |
| 14 / 15 | 0x180316250 / 0x1803162f0 | panel create / destroy |
| 21 | 0x180316320 | Activate: Reset, panel refresh |
| 23 | 0x180316360 | EndCurrentOperation: unhighlights tool+0x108 (0x1808facd0(m, 0)); **if mode == 0, applies (0x180321dd0(tool, 0))**; then Reset |
| 34 | 0x1803163b0 | FinishCurrentOperation: if n ≠ 0, apply (0x180321dd0(tool, 0)); then return to the manager's previous tool (+0x68 / +0x6c, SetActiveTool(id, sub, 0, 1)) when it is not −1 |
| 44 | 0x180316400 | OnMouseMove |
| 54 | 0x1802e1080 | GetEffectiveSelectThrough / snapping (shared with the clipper) |
| 59 | 0x18200a9b8 | not a slot [D] (2026-12-11, 20261112 bytes; was [I] "RTTI or next-table data"): the RTTI Complete Object Locator of the next vtable (signature 1, offset 0, cdOffset 0, type descriptor RVA 0x23b0c80 = `CBindableTargetDescriptorInstance` local to `CToolEdgeCut::StaticBindableTargetDescriptor`, hierarchy RVA 0x200a8a0, self RVA 0x200a9b8), whose vtable starts at 0x181e35df0 (slot 60). CToolEdgeCut's vtable has 59 slots, 0–58 |

Base slots that are **not** overridden:
- 20 GetStatusText = nullsub 0x180070df0: **no status-bar text**;
- 51 GetCursor = 0x180070e00 (ret 0): **no tool cursor**, the view keeps its default;
- 24 Deactivate, 25 OnReselected, 27 OnUndoRedo, 29 OnFrame: nullsub;
- 37/38 selection stencil: false;
- 47 Invalidate = base 0x1800baee0.

Render-callback vtable 0x181e35e20: slot 0 = 0x1800c4df0 (base), slot 2 = 0x1803207b0, the others nullsub.

---------------------------------------------------------------------------------------------------------------

### 5. Open items
- Settled 2026-12-06: t = 0 is the tail (§2 step 2), so "(a : b)" = (distance to the head : distance from the tail).
- 0x180317760's vertex branch leaves its outputs zero (§1.6).
- Settled 2026-12-06: point-marker size = 2·size px (§0.3, also ENTITIES.md §10.4).
- The loop preview list of a closed ring repeats its first point, the hover (Part A §2, `cut-loop.ts`).
- Settled 2026-12-10 [D]: layer 0xc is a sort layer; the markers skip the depth test because of D_NO_ZTEST
  (b0) and get a 1 px black frame from D_BORDER (b1) (§0.2, §0.3; port changed: viewport/marker-material.ts). The
  line width is 0 at the start of every callback (fresh context, 0x18140e900); port already matched.
