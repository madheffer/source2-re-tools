# Deformers (CMapDeformerSimple, CMapDeformerLattice, CMapDeformerPath) — reverse and port

hammer.dll 20261112 addresses (Ghidra/ReVa build). The 20261124 column comes from `tools/re/fnmap.py` (§11). Names
are in `tools/re/names/manual_deformers.json`. Read 2026-12-10.

Tags: [D] = read from the decompile or disassembly; [I] = the port's choice where the binary gives no answer, or a
browser difference, with the reason; [O] = still open.

A deformer is a group-like map node (`kind: 'group'` in the port) that bends what is under it. Every deformer holds a
CLatticeDeformer at node+0x4c0: a grid of control points over a box of `size`, framed by the node's origin and angles.
Each mesh vertex (and each model vertex) under the deformer goes into the lattice frame, through the lattice
interpolation, and back. The three classes differ only in how the lattice points are made:
- **CMapDeformerSimple**: the points come from a bend (axis, angle, point, radius), §3;
- **CMapDeformerLattice**: the points are stored and edited by hand through CMapLatticeControlPointLocator children, §5;
- **CMapDeformerPath**: the points come from a curve fit to a CMapPath, §6 (ported in float, bit-exact).

## 1. Lattice evaluation (CLatticeDeformer) [D]

- Counts: nx = numSegments (1..12), ny = numDivisionsY (1..3), nz = numDivisionsZ (1..3). Points: (nx+1)(ny+1)(nz+1).
- Rest grid, index i = ix·(ny+1)(nz+1) + iz·(ny+1) + iy, point = (ix/nx·sx, iy/ny·sy, iz/nz·sz).
- interpolationMode: 0 LINEAR, 1 B_SPLINE, 2 CATMUL_ROM, 3 BEZIER (BEZIER keeps two handles per x segment; the rest
  handles use Hammer's float constants 0.6666666 / 0.33333334 / 0.3333333 / 0.6666667, so an identity lattice
  reproduces positions to ~1e-6, not exactly).
- x: a power-basis cubic per segment (0x180c20520), segments −1..nx so a point outside 0..sx keeps the end curve.
- GetControlPoint 0x180c23e60: an index outside 0..nx extrapolates along the end tangent, normalised to sx/nx when
  the normalise flag is set.
- y and z (0x180c231f0): linear between rows, or a Bezier over the 3 or 4 rows when ny / nz is 2 or 3.
- SetPoint 0x180c285c0 writes one point; Resize 0x180c286f0 takes a new size and, with flag 1, scales the points.

### 1.1 A drawn model through the lattice [D] (2026-12-22)

The view deforms a model's vertices on the GPU: `skinning_cs`, D_LATTICE_DEFORMER 1 (read from the compiled program with
`ThumbSrv --shader-src`). scenesystem 20261124 0x180054400 fills its transforms: object → lattice (0x1804a1150), lattice → world
(0x1804a0fc0), size and sign (−1 when the lattice is flipped, 0x1804a1330), then the segments' cubics (0x1804a0860).
Per vertex, D0 = def(p), D1 = def(p + T), D2 = def(p + cross(N, T)·w), one unit along the model's own tangent frame:
position D0, T' = norm(D1 − D0), N' = norm(cross(T', norm(D2 − D0))·w)·sign, V sign −1 when sign·w < 0. Port:
`lib/deform/lattice-skin.ts`, shared by models under a deformer node and by smart prop parts. (Before, a Jacobian by finite
differences stood in for it and tangents stayed undeformed.)

A map compile and Bake use the CPU routine instead, 0x180c21270: def(p + u) and def(p + v) with u, v = VectorVectors
0x180bfd030 of the normal, one unit in the model's space. The two differ where segments meet: median 0.03°, p99 1.0°, at most 3.1° over
the 18,455 deformed vertices of the test map.

### 1.2 Compared with Valve's compiler (2026-12-22)

`tools/re/smartprops/deform_map/`: `make.ts` writes a map of 24 smart props (Bend, Midpoint, spline and nested deformers, rigid
parts, turned / scaled props, props under map deformers, an instance, Valve's pipe kits); Valve's resourcecompiler (the
same map code as hammer.dll) compiles it; `world_dump` reads the compiled geometry; `compare.ts` compares vertex by vertex.
All 91 of our meshes match Valve's 50, both ways: positions within 0.0008 units, normals within 0.22° (the compiled normals'
packing). This found the swapped bend axis (§3) and parts drawn at the map's origin. The Hammer window was compared later (SMART_PROPS_HAMMER.md §8.4).

## 2. Frame, scope and the active deformer [D]

- Frame (CMapDeformer vf16 0x1809db660): rotation from the node angles; position = node origin, less R·size/2 when
  the lattice is centred (Path only). Lattice and Simple put the box's min corner at the origin.
- GetActiveDeformer 0x1809dcac0 (the node passed is the deformed one):
  - the node's GetDeformationMode (vf148) must be 3: meshes and smart props 3; CMapEntity 0x180896980 returns 3 when
    its GD class metadata has `static_prop` or `deformable` (0x1806a9e40), else 0; the group family reads
    `deformationMode` (+0x49c);
  - walking up, every intermediate ancestor needs (mode & ~2) != 0;
  - the first CMapDeformer reached must be shown (+0x4b1) and its lattice valid.
- Edit scope (IMapEditScope): vf5 0x1809dbc70 opens (deformation hidden while the deformer is open), vf6 0x1809dbcb0
  closes and sets show = 1. The lattice's vf5 0x180a29d30 then queues its control points for the visibility pass (0x180a2ecb0 → 0x180894820, doc+0x660).
- ToolSelection/ToggleDeformation 0x1803a1e40: show / hide the deformation of the open deformer (the doc+0x98 scope
  top) through SetShowDeformation 0x1809ddab0. Hiding works only while open; there is no undo record. The context menu
  row is present only when that top is a CMapDeformer.
- Activate / Deactivate (CMapDoc 0x18088dfa0 / 0x18088bc60) record "Activate %s" / "Deactivate %s" with the scope's
  name. The deformer scope's GetName is 0x1809dbd80 ("Deformer"; "Deformer %i" with the flag), so the records are
  "Activate Deformer" / "Deactivate Deformer". CanActivate is 0x180089680 (true).
- The open deformer is the edit scope:
  - IsEditable 0x180881d60 asks the stack top (0x180931a60) vf10. CMapDeformer vf10 0x1809dbdc0: walking up from the
    node, the deformer must be reached before any node holding a scope of its own (vf 0x730: an instance, a prefab or
    another deformer) or the world. With recurse (the overlay's inside test) it is a plain descendant test
    (0x1808667c0).
  - New nodes go into the scope's vf1, which for a deformer is the deformer itself (0x1809dbc60).
  - Port: `instances/instance-index.ts` (activeInstance is the plain top, contains / newNodeParent per scope kind).
- Gate 0x18097c350 = game settings +0x9e0. HammerGameSettings_LoadFromGameInfo 0x18097cb80 sets it from
  `Hammer.LatticeDeformerEnabled` && `SceneSystem.ComputeShaderSkinning`. Base CS2's gameinfo.gi has both at 1, so
  GetActiveDeformer, the Deformation Mode row, the menus and Replace Selection With Instance all see it on.
- `deformationMode` defaults to 1 (Deform Children): every factory of the classes whose vf148 is 0x1809ebd90 sets it
  (CMapGroup 0x1809ebe40, CMapWorldLayer 0x180b7b8d0, CMapWeightedGroup, CMapSpawnGroup, CMapTileSet, CMapTile,
  CMapTileMeshGroup). An explicit 0 in a file blocks.

## 3. Bend (CMapDeformerSimple) 0x180c24c20 [D]

- Attributes: `size`, `bendAxis` "Y" (0) / "Z" (1) (the rows at 0x1821e0cd0 are {value, name, label, description}; read the other way round until 2026-12-22, Valve's compile of a bend settled it), `bendAngle`, `bendPoint`, `bendRadius`.
- Axis tables: Y → a = (0,0,1), b = (1,0,0), c = (0,1,0); Z → a = (0,1,0), b = (1,0,0), c = (0,0,1).
- seg = max(1, ceil(|angle| / 90)); the lattice is rebuilt with nx = seg.
- Auto radius (bendRadius 0): R = sx / rad(|angle|); a negative angle adds |size·a|.
- Centre C = bendPoint·sx·X − s·R·a. Each segment's arc is a Bezier with the 4/3·tan(θ/4) rule, turned to the
  segment's middle angle; point = B + ρ(X·a + Y·b), times the node scales.
- Under 0.1° the points and the handles get the rest grid [D] (2026-12-11; the earlier reading had the handles
  untouched): 0x180c28240 writes the rest points and ends with `jmp 0x180c248e0` (0x180c285b8), which in BEZIER mode
  resizes the handle array (+0x58) to seg·(ny+1)(nz+1)·2 and fills it with the 2/3·P + 1/3·P' / 1/3·P + 2/3·P'
  handles. 0x180c24c20 calls it once more after a count change (lines 112–114). Test lib/deform/lattice.test.ts.
- Setters: bendAngle 0x180a31170 clamps to [−360, 360], bendPoint 0x180a312b0 to [0, 1], bendRadius 0x180a31360 to
  ≥ 0. Each rebuilds the lattice (0x180c24c20).

## 4. Size and divisions [D]

- SetSize 0x1809ddb50 → Resize with scale flag 1: the points scale with the box.
- SetDivisions 0x180a2e1a0: x clamped to 1..12, y and z to 1..3; the new rest grid is pushed through the old lattice
  (re-deformed), so the shape survives a change of divisions.
- The lattice factory ends at 1×1×1, B_SPLINE.

## 5. Control points (CMapDeformerLattice) [D]

- 0x180a2e810: one CMapLatticeControlPointLocator child per lattice point, at frame · point.
- vf100 0x180a28740: a moved control point writes its point back (SetPoint).
- vf98 of the control point is true: the pick candidate apply (0x1808a3060) removes its parent from the selection for
  op 2 / 4 (`viewport/pick-candidates.ts`).
- Pick (vf2 0x180a26df0): the pick target is set to the point (0x18140eba0) and a 5 × 5 sphere (0x181419250) of
  radius FUN_1814219b0(view, point, 15) is drawn, the world length of 15 pixels at the point. The locator hit test
  0x180b65bc0 adds no sphere (vf 0x808 = 0x1800c60c0, 0). Port: `ControlPointHandle.tsx`, 15 px through the view's
  camera and canvas.
- The point's drawing [D 2026-12-24] (vf107 0x180a271b0: the deformation shown, the cage not hidden while open, and the
  lattice selected, open or with a selected point; vf2 0x180a26df0): nothing in a wireframe view with Show Collision Models.
  Selected on an unselected lattice, or hovered: one marker (0x181415920, shape 6 handle_edged_circle, translucent) of
  size 7 in the screen pass, in SelectionRemove (hover op 3), SelectionAdd (another op) or Selection. Else size 5 in
  (224,224,224), Selection when the lattice is selected; the same at alpha 0x20 without a depth test; size 4 black, opaque,
  depth biased. The first two go to layer 0xb in a 2D wireframe view.
- The cage (0x180a2bb40 / 0x180a2bc40): straight lines between neighbouring control points (0x180c23d20). The hovered edge
  is (0,255,0) and an edge with both ends selected (0x180a2dda0, the lattice itself not) is Selection, 3 px. With the
  deformation shown each edge is a pick target too: the lattice, data neighbour << 16 | point, a 4-sided tube
  (0x18141b690) of 5 px at each end. Port: `LatticeCage.tsx`, `lattice-pick.ts`.
- Hover [D 2026-12-24]: lattice vf154 0x180a29cb0 keeps the hovered edge (+0x5e8 / +0x5ec) from the first hit's data, vf155
  0x180a29d10 an op nothing reads (+0x5e4); the control point's vf155 0x180a27290 keeps its op (+0x4ac). Port:
  `lattice-hover.ts`.
- Clicks on the cage [D 2026-12-24], vf93 0x180a296ca: no data → the lattice; a click (level 0) → the edge's two points; a
  double-click (level 1) on the hovered edge → 0x180c24260: with the edge along one axis and the point strictly inside
  the lattice on exactly one of the two others, the slice through the edge and the axis it is not inside on; otherwise
  the line of points along the edge, or, when the edge is that whole line, the slice with fewer points (the second axis
  on a tie). A slice moves the selection's pivot to its points' mean. Port: `lib/deform/lattice-select.ts`,
  `selection-tool/node-activate.ts`, `activate-list.ts`.
- Drawing [D]: CMapDeformer::vf2 0x1809daf10 draws only while selected or open and with Vis Preview off, in the selection
  colour (255,255,0) else 0xffc0c0c0, 2 px, mode 5: the box 0..size with the deformation hidden and the node not selected,
  else the deformed rest grid (vf257; a lattice draws none). CMapDeformerLattice::vf2 runs it first, then
  0x180a28850: closed, unselected and no control point selected → the cage in 0x20c0c0c0 (Show Helpers on, Game
  Objects Only off); otherwise the cage in 0xffe0e0e0 or the selection colour (mode 5), and with the deformation shown 2 px
  wide and again at alpha 0x20 without a depth test (mode 7). Vis Preview hides it.
- Save (vf245/246): nodeData `controlPoints`, a vector3 array; the control point nodes themselves are not written.
  CMapDeformer vf245 writes a "deformer" element only when vf 0x7f0 is true; the zoo files have none.
- Plain CMapDeformer (factory 0x1809dd030, made by Collapse Smart Props) [D]: vf 0x7f0 true (0x180089680), so its
  lattice travels in nodeData `deformer` (writer 0x180c26ee0, reader 0x180c26920: `n_bFlipFaces` written,
  `m_bFlipFaces` read); it draws through vf2 0x1809daf10 like Simple / Path and deforms through its saved lattice in
  the node frame (vf16 resets the transform on every transform setter). Port `lib/vmap/deformer-base.ts`,
  SMART_PROPS_HAMMER.md §5.

## 6. Path (CMapDeformerPath) [D]

- Attributes: `targetPath` is an embedded CMapNodeReference (attribute table 0x180b6e7e0: `referenceName`,
  `targetReferenceID` = the target's `referenceID`), the same element shape as `transformPin`. Then `start`, `end` and
  `maxError` (+0x578 / +0x57c / +0x580). Setters: start 0x180a33c90 clamps to [0, end − 0.01], end 0x180a33c00 to
  [start + 0.01, 1], maxError 0x180a33c50 has no clamp. Each setter refits (0x180a34290, 0x180a33ce0).
- The update 0x180a33ce0 needs a CMapPath target of the same root (0x1808651b0) whose curve (0x1808138a0, world, the
  loop record included; mode 1, path space) has more than one record. It first resets the lattice to its rest grid
  (0x180c28240), so without a target the lattice is the rest box. The curve becomes a Bézier polygon P0, out0 + P0,
  in1 + P1, P1 …, each point p' = rotate(q⁻¹, p)·s⁻¹ + pos⁻¹ with the inverse of the lattice transform (0x180c045f0;
  the Path transform is centred: vf16 0x1809db660 pos = origin − rotate(q, size·½)). Then 0x180c25ac0(lattice, polygon, start, end, maxError) runs.
- 0x180c25ac0:
  - Sets BEZIER mode (0x180c248e0).
  - Calls 0x180c27300(&startNormal, polygon, 100, start, end, maxError, &fit):
    - 0x180c1b520 mode 2 turns the polygon into curve records (the first in and the last out tangent are zero).
      0x180c1d7a0 sets knots as cumulative segment length / total (0x180823a10, tolerance 1).
    - 0x180c1a780 mode 2 samples 100 points per segment, ends shared, each with the parameter
      t_i + (t_{i+1} − t_i)·u.
    - 0x180c19cd0 computes frames: tangents are the unit edge directions, normals come from up (0, 0, 1)
      (DAT_181ddc938), the last copies the one before.
    - The run between the parameters start and end: the first point, its tangent and its normal are interpolated
      where start falls; the end point and tangent are interpolated where end falls.
    - Segments: s = 1 − segmentOf(start) + segmentOf(end) (0x180c1cf50); the cap is 2 when s < 1, else min(2s, 16).
    - 0x180c1d060 fits the run with k = 1 … cap equal index spans until the worst span error ≤ maxError. A span
      boundary is round(j·last/k), at least one past the previous. Inner tangents (0x180c1b1d0) are the unit mean of
      the unit edge directions. The output records are {P0, 0, P1 − P0}, …, {P3, P2 − P3, 0}.
    - 0x180c1d4a0 fits one Bézier (Schneider):
      - Chord-length parameters (0x180c18650).
      - Least squares for the two handle lengths (0x180c18a10); α below |P3 − P0|·FLT_EPSILON gives both a third.
      - The worst squared distance (0x180c18f50).
      - Up to 10 rounds, a Newton reparameterization (0x180c1dab0) from the second round on. A worse Newton step
        falls back to a search of up to 10 steps of a tenth of the gap to the previous parameter, at least 0.001.
      - It loops while the error ≥ (chord length·0.001)² and returns clamp(√err / length, 0, 1)·100.
      - Two points give the straight thirds.
  - Lattice counts become (max(1, fitted segments), 1, 1) with the rest grid (0x180c28240).
  - The fitted curve is sampled again: 100 points per segment at u = i/99 (0x180c1b460 / 0x180c17680). Each sample
    has its unit derivative; a later segment overwrites the shared point.
  - The frames are carried from the start normal (0x180c19690): turn by acos(Tprev·T) round Tprev × T when
    |cos| ≤ 0.999, then make perpendicular again. The first normal fallback is 0x180bfcec0.
  - For the four (y, z) rows (−½, −½), (½, −½), (−½, ½), (½, ½) of DAT_181815eb4, each sample is offset by
    (N × T)·sy·y + N·sz·z. Each segment's 100 offset samples get one Bézier (0x180c1d4a0, end tangents T and −T): the
    lattice's point k·4 + row, its two handles, and point (k + 1)·4 + row.
- Port, all in float and bit-exact in unicorn (`tools/re/navgen/path_lattice_emu.py`, 160 lattices, 7015 V_acosd):
  `lib/deform/bezier-fit-f32.ts` (fit, spline), `lib/deform/path-frames-f32.ts` (frames, 0x180c042c0),
  `lib/deform/path-lattice-f32.ts` (0x180c27300 / 0x180c25ac0), `lib/uv-unwrap/crt-acosd.ts` (V_acosd),
  `features/deformers/path-follow.ts` (0x180a33ce0). The nav world uses the same fit (NAV_TOOL.md).
  - The fitted lattice is derived data on the node (`deformer.fitted`, keyed by its inputs, not saved).
  - Inside editNodes it refits in the same store write (an edit follower, `stores/editor/edit-followers.ts`).
  - Other document steps (a load, an edit(), an undo) refit with an edit trail and no record.
  - `targetPath` loads and saves by referenceID (`lib/vmap/deformer-data.ts` readPathTargets / writePathTargets).
- No base CS2 map has a CMapDeformerPath (a search of every .vmap under content/csgo found none). The browser check
  uses a created one (§13).

## 7. Creation [D]

- Create{Lattice,Simple,Path}Deformer → 0x1809dd200. Component selection modes fail with an error; an empty selection
  fails. The ±32 stored first are dead (vf45 starts from ±FLT_MAX, FUN_18086d600, and always writes back; [G21 §7](I_CLOSED_G21_MISC.md)), then the selection set's bounds in the creation frame (0x18089e3f0 → CObjectSelectionSet
  vf45 0x180933950: the union of each node's vf91). CMapNode::vf91 0x180850ec0 (79 classes) turns the node's box into
  the frame; CMapMesh vf91 0x1808ed9c0 uses its vertices.
  - Port [D, 2026-12-11; was [I] world box]: mesh vertices; every other node its local box (+0x14c) through its frame
    (`helpers/node-local-box.ts`, `deformer-bounds.ts`). The bounds update FUN_18085eb20 builds +0x14c: the class's vf188
    (empty for entities and groups), each shown child (+0x370) that is no instance target in this node's frame (vf91
    with vf 0xa8), then each helper's vf 0x1e8 local box; empty → the point 0. vf91 0x180850ec0: M = frame · vf 0xa0,
    then centre M·c, half-extent |M|·e (0x180bfc8d0), the box round the transformed corners. The selection set's
    vf45 unions the selected nodes only (children are in their parents' boxes).
  - Float port [D, G21 round 2; [§7b](I_CLOSED_G21_MISC.md)]: the frame, the bounds, size, origin and angles are
    computed in float op for op (`helpers/node-bounds-f32.ts`, `deformer-create.ts`): the work plane's +0x24 (Z = X × Y
    in float), vf a0, MatrixInvertTR 0x180bfa9b0, ConcatTransforms 0x180bf88a0, 0x180bfc8d0, the mesh vf91
    (FUN_1808f3140 / 0x1808bfb10: tight points, or the subdivided box first, then each axis widened to ±0.0005 round
    its centre), FUN_18086d920 unions, maxss(size, 1), MatrixAngles 0x180bfc760 and the CMapPoint::vf18 store; the
    angles text is the stored float's shortest exact text (was `toFixed(6)`).
- Size per axis = max(extent, 1); an extent of 1 or less becomes 1.
- SetDeformerCreationAxis_{Auto, WorldX/Y/Z, LocalX/Y/Z} chooses the frame (Auto picks from the selection).
- The selection becomes the deformer's children; the deformer is selected. A selected CMapPath becomes a Path
  deformer's targetPath.
- Path with no selected path (0x180a32760):
  - A CMapPath "path_generic" is made in the world (vf 0x860, 0x1808794d0).
  - It gets three nodes (vf 0x898, SetOrigin vf 0x88) at origin − x·w/2, origin and origin + x·w/2, where x is the
    deformer's x axis and w its bounds' x extent (at least 1). [D 2026-12-18] w = +0x14c after FUN_18085eb20: the Path
    factory leaves the lattice with no points (SetDivisions is only called by the Lattice factory 0x180a2b910; BuildLattice
    0x180a33ce0 only re-rests existing points), so +0x14c is the shown children's vf91 in the deformer's frame, not the
    size (`deformer-create.ts`, test `deformer-bounds.test.ts`).
  - The deformer targets it (0x180b707a0), and the new path gets its own new-node record (0x18086e270).

## 8. Bake (Cmd_BakeMeshDeformers 0x1803a1be0) [D]

- Takes the selected meshes that have an active deformer. With none: error "Baking mesh deformers requires a selecting
  one or more meshes with deformers applied." (level 4).
- Undo "Bake Mesh Deformers". Each mesh is reparented to the deformer's parent and runs 0x1809a8330 →
  CHammerPolyMesh::ApplyDeformer 0x1808b9670:
  - Positions, normals and tangents go through the lattice (0x180c1fe90; normals 0x180c21270, tangents
    norm(D(p + t) − D(p)); port `deformers/lattice-vectors.ts`, bit for bit against the function run in unicorn,
    `tools/re/navgen/lattice_vectors_emu.py`). The rows are every face-vertex row, open half-edges' too.
  - With the lattice's flip flag (+0x70, the `flipFaces` attribute: setter 0x180a2e100 → 0x180c285f0), tangent w is
    negated and every face is flipped (CPolygonMesh::FlipAllFaces). A mirrored lattice alone flips nothing.
  - A subdivided corner's displaced grid goes through the lattice too (0x1808db0b0 lists it, 0x1808e7990 writes it back),
    then AdaptFacesToDisplacement (0x180cf4480) runs over every face.
  - UVs and texture parameters are not touched, whatever the texture locks say [D 2026-12-23]: the op is made with
    record 0 (`xor r9d, r9d` 0x1808b96a0 → op+0x40), so EndOperation 0x180caa260 drops it at `cmp op+0x40, 0` without
    vf10, and the ops inside it are nested and end nothing. No listener pass 0x1809a48d0, no subdivision refresh and no
    new normals either: the deformed normal and tangent rows stay. Port: `deformer-bake.ts` (`unrecordedOperation`).
  - The same ApplyDeformer serves the compile (CMapMeshBase::ConvertMeshForBuilder 0x1808ef640) and two mesh copies
    (0x180a1e800, 0x1809f7df0).
- A deformer left empty is removed: vf 0x1b8 is CMapDeformerLattice vf55 0x180a28ea0, the children but its control
  points (vf54 0x180a28c70); Simple / Path use 0x1809db8f0 (child count 0).

## 9. Cut tool

0x180925500: a face of a mesh under an active deformer is no face for the Cut tool's pick (CUT_TOOL.md Part A).

## 10. Port map

| RE | port |
|---|---|
| §1 lattice | `lib/deform/lattice.ts` |
| §3 bend | `lib/deform/bend.ts` |
| §2 frame, deformPositions | `lib/deform/deform-frame.ts` |
| §5 cage / grid lines | `lib/deform/lattice-lines.ts` |
| attributes, nodeData, save filter | `lib/vmap/deformer-data.ts` (load.ts / save.ts hooks), `types/document.ts` |
| §2 active deformer, deformation mode | `features/deformers/active-deformer.ts` |
| per-deformer evaluator cache | `features/deformers/deformer-lattice.ts` |
| deformed meshes and models | `features/deformers/deformed-geometry.ts`, `hooks/use-deformed.ts`, `viewport/components/MeshNode.tsx`, `models/components/EditorModel.tsx` |
| §5 control points, follow | `features/deformers/control-points.ts`, `deformer-follow.ts` |
| §7 creation, axis | `deformer-create.ts`, `deformer-axis.ts` |
| §2 scope, toggle | `deformer-scope.ts`, `instances/instance-commands.ts`, `instances/instance-index.ts` |
| §8 bake | `deformer-bake.ts`, `paint/corner-positions-write.ts` |
| commands | `deformer-commands.ts` (registered from `app/register-commands.ts`) |
| properties and ranges | `deformer-properties.ts`, `components/DeformerProperties.tsx`, `entities/components/PropertyTree.tsx`, `PropertiesPage.tsx` |
| menus, tool panel conditions | `deformer-counts.ts`, `menus/menu-state.ts`, `tools/components/ToolPanel.tsx`, `context-menu/selection-counts.ts` |
| drawing | `components/DeformerHelper.tsx`, `components/ControlPointHandle.tsx`, `viewport/components/NodeObject.tsx` |
| §9 cut tool | `edge-cut/cut-view.ts` pickFace |
| undo records | `deformer-record.ts` (shared document records) |

Costs by construction:
- a deformed mesh or model is recomputed only when its deformer node, its own mesh or its pose changes (caches keyed
  by object identity);
- a control point move patches the lattice through the edit trail and the cached id index, with no scan of the map;
- evaluation uses static scratch buffers.

## 11. Addresses

20261124 from `tools/re/fnmap.py hammer_20261112.dll hammer_20261124.dll --addr …`: every function below is
`fn-same` (byte-identical modulo addresses); all are 0x10 lower except Cmd_BakeMeshDeformers.

| name | 20261112 | 20261124 |
|---|---|---|
| CMapNode::GetActiveDeformer | 0x1809dcac0 | 0x1809dcab0 |
| CMapDeformer::GetLatticeFrame | 0x1809db660 | 0x1809db650 |
| CMapDeformer::BeginEditScope | 0x1809dbc70 | 0x1809dbc60 |
| CMapDeformer::EndEditScope | 0x1809dbcb0 | 0x1809dbca0 |
| CMapDeformer::SetSize | 0x1809ddb50 | 0x1809ddb40 |
| CMapDeformer::CreateFromSelection | 0x1809dd200 | 0x1809dd1f0 |
| CSelectionSet_GetBoundsInFrame | 0x18089e3f0 | 0x18089e3e0 |
| CMapDeformerLattice::SetDivisions | 0x180a2e1a0 | 0x180a2e190 |
| CMapDeformerLattice::BeginEditScope | 0x180a29d30 | 0x180a29d20 |
| CMapDeformerLattice::SelectControlPoints | 0x180a2ecb0 | 0x180a2eca0 |
| CMapDeformerLattice::OnChildTransformed | 0x180a28740 | 0x180a28730 |
| CMapDeformerLattice::SyncControlPoints | 0x180a2e810 | 0x180a2e800 |
| CMapDeformerLattice::DrawCage | 0x180a2bb40 | 0x180a2bb30 |
| CMapDeformerLattice::DrawCageSegment | 0x180a2bc40 | 0x180a2bc30 |
| CMapDeformerPath::BuildLattice | 0x180a33ce0 | 0x180a33cd0 |
| CLatticeDeformer::FitToCurve | 0x180c25ac0 | 0x180c25ab0 |
| CLatticeDeformer::GetControlPoint | 0x180c23e60 | 0x180c23e50 |
| CLatticeDeformer::GetNeighbour | 0x180c23d20 | 0x180c23d10 |
| CLatticeDeformer::SegmentBezier | 0x180c20520 | 0x180c20510 |
| CLatticeDeformer::CombineYZ | 0x180c231f0 | 0x180c231e0 |
| CLatticeDeformer::BuildBend | 0x180c24c20 | 0x180c24c10 |
| CLatticeDeformer::SetPoint | 0x180c285c0 | 0x180c285b0 |
| CLatticeDeformer::Resize | 0x180c286f0 | 0x180c286e0 |
| CMapEntity::GetDeformationMode | 0x180896980 | 0x180896970 |
| GDclass_HasMetadataKey | 0x1806a9e40 | 0x1806a9e30 |
| CToolSelection::Cmd_BakeMeshDeformers | 0x1803a1be0 | 0x1803a1be0 |
| CMapMesh_IsUnderActiveDeformer | 0x180925500 | 0x1809254f0 |
| CLatticeDeformer_FitCurveRun | 0x180c27300 | 0x180c272f0 |
| FitSplineToPolyline | 0x180c1d060 | 0x180c1d050 |
| FitBezierToPoints | 0x180c1d4a0 | 0x180c1d490 |
| ChordLengthParameterize | 0x180c18650 | 0x180c18640 |
| BezierLeastSquares | 0x180c18a10 | 0x180c18a00 |
| BezierMaxSquaredError | 0x180c18f50 | 0x180c18f40 |
| BezierReparameterize | 0x180c1dab0 | 0x180c1daa0 |
| PolylineTransportFrames | 0x180c19cd0 | 0x180c19cc0 |
| TransportFrames | 0x180c19690 | 0x180c19680 |
| CurveFromBezierPolygon | 0x180c1b520 | 0x180c1b510 |
| CurveComputeKnots | 0x180c1d7a0 | 0x180c1d790 |
| CurveTessellate | 0x180c1a780 | 0x180c1a770 |
| PolylineInnerTangent | 0x180c1b1d0 | 0x180c1b1c0 |
| CurveSegmentBezier | 0x180c1b460 | 0x180c1b450 |
| BezierEvaluate | 0x180c17680 | 0x180c17670 |
| TransformInvert | 0x180c045f0 | 0x180c045e0 |
| VectorPerpendicular | 0x180bfcec0 | 0x180bfceb0 |
| AxisAngleQuaternion | 0x180c042c0 | 0x180c042b0 |
| CMapDeformerSimple::SetBendAngle | 0x180a31170 | 0x180a31160 |
| CMapDeformerSimple::SetBendPoint | 0x180a312b0 | 0x180a312a0 |
| CMapDeformerSimple::SetBendRadius | 0x180a31360 | 0x180a31350 |
| CMapDeformerPath::SetStart | 0x180a33c90 | 0x180a33c80 |
| CMapDeformerPath::SetEnd | 0x180a33c00 | 0x180a33bf0 |
| CMapDeformerPath::SetMaxError | 0x180a33c50 | 0x180a33c40 |
| CMapDeformer_EditScope_GetName | 0x1809dbd80 | 0x1809dbd70 |
| CMapDeformer_EditScope_IsEditable | 0x1809dbdc0 | 0x1809dbdb0 |
| CMapDeformer_EditScope_GetNode | 0x1809dbc60 | 0x1809dbc50 |
| CMapDeformerLattice::IsEmpty | 0x180a28ea0 | 0x180a28e90 |
| CMapDeformerLattice::GetContentChildren | 0x180a28c70 | 0x180a28c60 |
| CMapLatticeControlPointLocator::Draw | 0x180a26df0 | 0x180a26de0 |
| HammerGameSettings_DeformersEnabled | 0x18097c350 | 0x18097c340 |
| CHammerPolyMesh::ApplyDeformer | 0x1808b9670 | 0x1808b9660 |
| CMapDeformerPath_CreateFromSelection | 0x180a32760 | 0x180a32750 |
| CObjectSelectionSet::GetBoundsInFrame | 0x180933950 | 0x180933940 |
| CMapNode::GetBoundsInFrame | 0x180850ec0 | 0x180850eb0 |
| CMapGroup_Factory | 0x1809ebe40 | 0x1809ebe30 |
| CMapDeformerLattice::SetFlipFaces | 0x180a2e100 | 0x180a2e0f0 |
| CMapDeformer::SetShowDeformation | 0x1809ddab0 | 0x1809ddaa0 |

## 12. Tests

- `node --test src/lib/deform/lattice.test.ts` (8): rest order, identity in every mode, LINEAR moved point, B_SPLINE
  weights, SetSize, bend 90° / 200° / −90° / Y / under 0.1°, deformPositions with a centred frame.
- `node --test src/lib/deform/path-lattice.test.ts` (4): 0x180c1d4a0 fits points of a cubic back to it and two
  points to the thirds; 0x180c1d060 needs one segment on a line; transport frames; a straight path gives the rest box;
  a quarter-circle path bends the centre line onto the arc; start / end take part of the path.
- `node --test src/lib/vmap/deformer-data.test.ts` (4): train_zoo attributes, controlPoints nodeData, save filter,
  targetPath by referenceID.
- `node --test src/features/deformers/deformer-follow.test.ts` (7): control point creation at frame · point and the
  write-back (vf100), the follower's one write per tick, creation errors / frame / reparenting, the active-deformer
  chain (deformationMode 0 blocks, absent = 1), SetDivisions keeps the shape, a node without `scales` bends at scale
  1, the open deformer as the edit scope.
- `node --test src/features/deformers/path-follow.test.ts` (2): Create Path Deformer makes path_generic and fits the
  rest box; a moved path node refits, an unrelated change does not.

## 13. Browser check (train_zoo, 2026-12-10)

Own vite on :5196 (HAMMER_CONTENT_DIR = the CS2 content folder), one headless Edge from `tools/edge/edge-slot.mjs`
(ANGLE D3D11 on the RTX 4070), 1600 × 1000, `maps/editor/zoo/train_zoo.vmap` (12918 nodes: 2 Simple, 18 Lattice
deformers, 432 control points made on load). Harness: session scratchpad `verify-deformers.mjs`; screenshots
`deformer-simple-16.png`, `deformer-simple-96.png`, `deformer-lattice-open.png`, `deformer-lattice-dragged.png`.

- Simple deformer (512 × 88 × 16, 16 nodes under it): the track piece and the orange grid bend along x at 16° and
  curl into the floor at 96°; the property panel shows Base Size, Deformation Axis, Bend Angle / Point / Radius.
- The check found a bug, fixed: a node without a `scales` key read as scale (0, 1, 1) and flattened every bend in x
  (`deformer-lattice.ts` num3; test added).
- Lattice: opening selects its 24 control points; dragging one moves its lattice point (point 5 z 6 → 12) and the
  deformed children; undo restores.

### 13.1 Costs (2026-12-10, second pass)

Each operation runs 20 times (drag ticks 80), timed in the page:
- **sync** is the operation's own work: the call itself, with the store write, the follow and the subscribers.
- **1st frame** is from the call to the first requestAnimationFrame after it.
- **2nd frame** is from the call to the second one, so the render of the change is included.
- Reference rows: **idle** is two frames with no change; **baseline** is a chained move of a plain entity no
  deformer reaches. The first sample is the cold one.
- The path rows run on a Path deformer created from the largest free mesh (1925 vertices): its path_generic end node
  is moved, and its End property is edited.
- The run shares the machine with other agents' work, and the baseline is 1.6× the first pass (64 against 39 ms
  sync). Compare rows within one run.

| operation | n | first (sync / 1st frame / 2nd frame) | sync p95 | sync max | 1st frame p95 | 1st frame max | 2nd frame median | 2nd frame p95 | 2nd frame max |
|---|---|---|---|---|---|---|---|---|---|
| idle (no change, 2 frames) | 20 | 0 / 48 / 103 | 0 | 0 | 62 | 64 | 109 | 114 | 130 |
| baseline move tick | 20 | 73 / 350 / 421 | 64 | 73 | 373 | 904 | 278 | 522 | 974 |
| property edit (Simple bendAngle) | 20 | 70 / 326 / 354 | 71 | 73 | 395 | 398 | 303 | 429 | 451 |
| undo | 20 | 31 / 265 / 285 | 38 | 40 | 274 | 373 | 261 | 380 | 394 |
| redo | 20 | 32 / 252 / 268 | 42 | 42 | 261 | 284 | 264 | 284 | 302 |
| ToggleDeformation | 20 | 54 / 344 / 386 | 54 | 55 | 262 | 344 | 227 | 280 | 386 |
| property edit (Lattice numSegments) | 20 | 111 / 353 / 375 | 99 | 111 | 353 | 354 | 331 | 431 | 455 |
| activate lattice (open) | 20 | 11 / 233 / 260 | 0.1 | 11 | 148 | 233 | 34 | 164 | 260 |
| lattice point drag begin | 20 | 9 / 211 / 236 | 10 | 12 | 206 | 211 | 179 | 227 | 236 |
| lattice point drag tick | 80 | 11 / 209 / 228 | 11 | 11 | 211 | 872 | 178 | 239 | 907 |
| lattice point drag end | 20 | 4 / 257 / 281 | 4 | 7 | 198 | 257 | 170 | 212 | 281 |
| create Lattice | 20 | 75 / 292 / 309 | 63 | 75 | 391 | 570 | 283 | 410 | 670 |
| create Simple | 20 | 13 / 196 / 209 | 14 | 14 | 250 | 270 | 209 | 267 | 286 |
| create Path | 20 | 64 / 315 / 332 | 46 | 64 | 246 | 315 | 220 | 256 | 332 |
| path node drag begin (refit in the same write) | 20 | 16 / 201 / 209 | 22 | 25 | 212 | 214 | 201 | 223 | 224 |
| path node drag tick | 80 | 12 / 140 / 147 | 17 | 240 | 168 | 404 | 148 | 180 | 419 |
| property edit (Path end) | 20 | 20 / 224 / 233 | 80 | 82 | 302 | 302 | 279 | 311 | 313 |

Reading the table:
- The control point tick fell from 41 to 11 ms p95 sync, under one frame. The lattice now moves in the same editNodes
  write as its control point (`controlPointFollower`, `stores/editor/edit-followers.ts`), so the second store pass
  is gone.
- A path node tick refits the path deformer in the same write: 17 ms p95 sync. Its 240 ms sync max is one sample of
  80 (a GC); the p95 holds.
- Every operation's own work is ≤ 99 ms p95 and under the 200 ms limit. Property edits run 71–99 ms: on a
  12918-node document most of that is the store's subscriber pass, as the baseline (64 ms) shows with no deformer.
- The frame columns follow idle, which costs 62 ms to the first frame and 115 ms to the second (p95) with nothing
  changed. That is the app's per-frame cost on train_zoo, which the coordinator owns, not the deformers' work.
- The first-frame and frame maxima over 400 ms (drag tick 872, create Lattice 570, baseline 904) are single samples.
- Check of the result: the created path deformer has a fitted lattice (`deformerEval` valid). Moving the path's end
  node moves the mesh's first vertex by 5.65 units in `deformedMesh`. Screenshots are deformer-path-straight /
  -bent / -end. The page logged no errors.

## 14. Open items

All [O] items are closed: the Path deformer (§6) and the single store write per control point tick (§13.1). These
were settled from the binaries on 2026-12-10:
- bend clamps (§3);
- the `deformationMode` default 1 (§2);
- the control point pick, 15 px (§5);
- the Activate / Deactivate Deformer records and the toggle without a record (§2);
- the deformer gate, on for CS2 (§2);
- bake's flip, which follows `flipFaces` only, and its control-point-free emptiness test (§8);
- the open deformer as the edit scope, replacing the old activeInstance skip (§2).

Closed since, with what was read:
- §3 the bend under 0.1° [D] (2026-12-11; was [I] "keeps the session's previous handles"): 0x180c28240 tail-jumps to
  0x180c248e0, so the handles are reset to the rest grid too; no session state, and the port (rest lattice) matches.
- §7 non-mesh creation bounds [D] (2026-12-11; was [I] "world box +0x134"): local box +0x14c through the node frame, §7.
- [D 2026-12-24] (was [O]) a closed lattice's control points are drawn and picked while the lattice or one of its points is
  selected and its deformation is shown; the cage's edges are picked too (§5).
- [D 2026-12-23] (was "[I] the view of a mesh under a lattice with `flipFaces` keeps its winding": wrong.) hammer.dll turns
  the triangles round itself, before the GPU skins them:
  - a map mesh: the render-mesh build 0x1808faf20 reads the active deformer's +0x70 (0x1808fb587..0x1808fb597) and hands it
    to 0x180b994d0 as argument 8, kept at the render cache's +0x18 (a change rebuilds it). With it set, the face loop
    writes the face's triangle indices from the last to the first (0x180b94f48, both index lists); the outline and the
    subdivision wire are not touched;
  - a model: 0x181430420 gives the scene object's draws the instance's reversed index buffers
    (`CBaseToolsModelInstance::CreateReversedIBs` 0x1814309e0: each triangle (a, b, c) as (c, b, a));
  - the skinning program turns the normal (sign −1, §1.1).
  Port: `deformed-streams.ts` reverseFaces, `deformed-copies.ts` reversedIndex.
- [D 2026-12-23] What of a mesh goes through the lattice: the render mesh is built from the **undeformed** polymesh, so the
  texture coordinates, normals and tangents are the undeformed ones carried through the skinning program (the port
  recomputed the normals and default UVs from the deformed positions). The descriptor is asked for as
  "AnimatableSceneObjectDesc" when the ctx has a deformer (0x180b9ac90 → 0x180b93370, 0x180b96540 for the wireframe).
  Face fills and face outlines of the tools push the deformer too (0x1808fa040). Plain lines and points (0x181415c40,
  0x181415920) never read it: the tool's points, normals, hard / soft edges (0x1808fa230, 0x1808f9c50, 0x1808f9880), the vertex
  tool's marks (0x180393050), the edge tool's edges and measures (0x1800b91c0, 0x18036ba10) show at the undeformed
  positions. Port: `MeshNode.tsx` (`m0`), `MeshDisplay.tsx` (`shown`), `mesh-view-parts.ts`.
- §6 the Path target's same-root test [D] (2026-12-11; was [I] "not made: the browser document has a single root",
  which was wrong: instance targets are roots too). 0x180a33ce0 lines 51–59 keep the target only when it is a CMapPath
  (vf 0x770) and 0x1808651b0(path) == 0x1808651b0(deformer); 0x1808651b0 walks from the node's parent (+0x198) up to
  the first node that is the world (vf 0x100) or has instance referrers (0x180864c00(p, 0) > 0). Port: path-follow.ts
  nodeRoot, checked in fitPathDeformer (referrers from instanceIndex); test path-follow.test.ts. A root change by an
  ancestor alone (gaining or losing referrers) refits on the next path or deformer edit, not at once, as in Hammer [D
  2026-12-24]: 0x180a33ce0 is called only by the deformer's vf16 (transform), vf123 (copy), vf232 and the Start / End /
  MaxError / target setters.
