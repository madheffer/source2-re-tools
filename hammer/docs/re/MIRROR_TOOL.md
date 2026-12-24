# Mirror tool (CToolMirror, tool 16, Shift+F)

hammer.dll 20261112 addresses (Ghidra/ReVa build; the 20261124 ones are +0x10 for the tool's functions, see
ADDRESSES.md `manual_mirror`). [D] = read from the decompile or disassembly.
toolmirror.cpp. Vtable 0x181e38aa0 (20261124: 0x181e38ac0).

## 1. Bindings [D]

ToolMirror bind descriptor, vf5 0x18033f2e0, init 0x18033f3d9. Keys come from docs/data/keybindings.json.

| command | key | handler |
|---|---|---|
| HammerEditorSession/ToolMirror | Shift+F | SetActiveTool(16) |
| DragPlane | LMouse | press 0x1803413f0 (slot 0x40), drag 0x1803414e0 (0xc0), end 0x180341590 (0x1c0); capture flags 1 |
| Apply | Space | 0x180341690, arg 0 → 0x1803416a0(this, 0) |
| Finish | Enter, NumEnter | 0x180341690, arg 1 |
| Cancel | Esc | 0x1803415a0 (entry 0x180341980) |
| ToggleSnapping | TOGGLE_SNAPPING_KEY | modifier read by vf54 0x1802e1080 (shared with the clipper) |

There is no tool-properties panel: vf14/vf15 are the base nullsubs, and docs/data/tool_panels.json has no sections.

## 2. Layout [D]

CreateTools 0x180337900 allocates 0x1c0 bytes (at 0x1803382a4, id 0x10).
- +0xf8: the CBaseToolPlane state (CLIPPER.md; port `features/clipper/tool-plane.ts`).
- +0x150 / +0x158: the copies' saved states, 0x10-byte records {state, interface}.
- +0x168 / +0x170: the preview copies.
- +0x180: CToolMirrorState (vtable 0x181e38950; vf0 clone 0x1803402f0, vf1 copy 0x180340390, vf12 0x1803401d0).
  - +0x188: the owner.
  - +0x190 / +0x198: the captured objects.
  - +0x1a8: per mesh, the selected-face lists (0x18 bytes each).

## 3. Vtable overrides [D]

| slot | address | what it does |
|---|---|---|
| vf0 | 0x180340960 | dtor |
| vf5 | 0x18033f2e0 | bind descriptor |
| vf22 PreActivate | 0x180340aa0 | see below |
| vf23 EndCurrentOperation | 0x180340bc0 | ClearPreview, then the plane reset (as the base 0x1800d0e10) |
| vf34 FinishCurrentOperation | 0x180340c50 | Apply(1) |
| vf54 | 0x1802e1080 | snapping, the ToggleSnapping modifier (shared with the clipper) |
| vf59 | 0x180340c60 | MarkElement on tool+0x180 and on tool+0xf8 |
| vf60 | 0x180340cb0 | UpdatePreview |
| render vf2 | 0x180340cc0 | IToolRenderCallbacks vtable 0x181e38a68 |

vf21 Activate, vf24 Deactivate and vf25 OnReselected are not overridden. So:
- there is no "End" record;
- pressing Shift+F again does nothing;
- DeactivateCommon's vf23 clears the preview and the plane on every switch away, forced (undo) or not.

PreActivate 0x180340aa0 does nothing when forced. Otherwise:
1. Undo "Begin Mirror": MarkElement on the tool manager's state, then vf59.
2. Capture 0x180340450 from the current selection set (0x18089dc40):
   - face set (class 0x18091ece0): GetSelectedFacesByMesh, meshes into +0x10, face lists into +0x28;
   - object set (0x180935470): the set's vf 0x70 selected objects;
   - any other set: nothing.
3. Clear the current set: `0x1808a2f10(sel, 0, 1, 0)`.

PreActivate does not set up a snap helper. CToolSnapHelper::Snap 0x18090b5f0 skips everything while helper+0x48
(the document) is null: it returns 0 and hands back the input point unchanged. The helper is tool+0x98, built by
0x18090af00 from the CBaseToolPlane constructor 0x1800d0b60 (called by the CToolMirror constructor in 0x180337900),
and that constructor zeroes +0x48. The only writer of +0x48 is the set-up 0x18090b570. Its six callers are
0x1800b24d0, 0x180101b20, CToolBlock vf0 0x1802d5690, CToolClipper vf22 0x1802e0c22, CToolPivotPicker vf21
0x18036693d and 0x18039b670. None of them is in the CToolMirror vtable 0x181e38aa0, nor called from the mirror's
functions or CBaseToolPlane. So the mirror's helper stays empty for its whole life: the pick has no vertex snap and
no snap ring, only the grid snap on the plane (port: `pickPlanePoint` with `snapPts: null`). The originals are not
hidden.

Apply 0x1803416a0(finish):
1. Undo "Apply Mirror", or "End Mirror" when finish.
2. With copies, ApplyPreview 0x180341200.
3. vf59.
4. When finish: MarkElement on the tool manager, the plane reset, `SetActiveTool(g_SelectionModeToToolId[mode], 0, 0, 1)`.

Apply does not touch the selection: it stays empty from PreActivate. After Space the preview is gone until the next
drag tick rebuilds it from the captured objects.

Cancel 0x1803415a0: ClearPreview, the plane reset, SetActiveTool to the selection tool. It writes no undo record.

DragPlane:
- Press: in the active view (doc+0x130 view list, vf 0x18), undo "Adjust Mirror Plane", vf59, then
  `0x1800d2120(this, view, 0)`. The 0 is the pick's extra trace list (0x1800d1ac0, sixth argument). The press does not
  rebuild the preview.
- Drag: while dragging (vf16), 0x1800d2240 then UpdatePreview.
- End: only `+0x140 = 0`. Unlike the clipper's end, it does not rebuild.

## 4. Preview [D]

ClearPreview 0x180341110:
- each saved state released (vf1);
- each copy deleted from the document (`0x18088efb0(doc, node, 0)`);
- the counts set to 0;
- vf 0x178.

UpdatePreview 0x180340f70:
1. No plane (0x1800d18e0 fails): ClearPreview, and stop.
2. No copies yet: ClearPreview, then CreateCopies. For each copy, node+0xe0 vf0(1, 1), then 0x1800cd250 saves its
   state (snapshot vf 0x10, interface) with undo recording suspended.
3. Copies already there: each one restored from its saved state (`iface->vf 0x18`).
4. Each copy's vf174 MirrorByPlane with {n, d}, then vf 0x178.

CreateCopies 0x180340620. Face mode is face-list count == object count != 0.
- Face mode, per CMapMesh: CreateCopy `0x18085f930(obj, 0)`, then the copy's faces walked in handle order, each one not
  in the selected list removed with `RemoveFace 0x180cd79c0(mesh, f, 1)`. This is not inside a DeleteFaces op.
- Object mode: deep copy `0x18085ff20(obj, 0, 0, 0, 0)`, which takes the node and every child that is a CMapNode and
  not a generated node (vf 0x188), recursively.
- Each copy is added under the original's parent (0x1808794d0) as a real document node.

## 5. Apply 0x180341200 [D]

It runs only when the captured count equals the copy count. For each copy:
1. copy+0xe0 vf1.
2. Face mode with both sides meshes: MarkElement(original), then `original->vf 0x808 MergeMesh(copy, 0, …)`
   (MESH.md §4.23).
3. Otherwise: MarkCreated `0x18086e270(undo, copy+0xc8, 1)` and the slot set to 0, so the copy stays as a new object.

Then the saved states are released, the copies still listed (the face-mode ones) are deleted, and vf 0x178.

So:
- **object mode always copies**: the originals stay, and the mirrored copies become new objects.
- **face mode is in place**: the mirrored faces are merged into the same mesh.

## 6. MirrorByPlane, map node vf174 (slot 0x570) [D]

DOCUMENT.md called this slot "ComputeBounds"; that is corrected there.

- **CMapNode 0x1808542a0** (entities, groups, instances, transforms, locators, smart props and the rest):
  1. Children first (+0x1f8 / +0x200): each that is a CMapNode, is not the world (vf 0x100) and has
     `0x180864c00(child, 0) < 1` (no referrers, so instance targets are skipped).
  2. M = AngleMatrix(origin, angles): vf 0xa0 → 0x1809eb280 → 0x180bf51f0, no scale.
  3. origin' = o − 2(n·o − d)n.
  4. forward' = Refl(col 0) and up' = Refl(col 2), with Refl(v) = v − 2(n·v)n; left' = up' × forward'.
  5. angles' = MatrixAngles (0x180bfa720 → 0x180bfc760, the 0.001 branch).
  6. Stored with CMapPoint::SetOrigin 0x1809eb1a0 and vf18, which normalises: |x| < 0.001 → 0, negative yaw + 360.
     Listeners (+0x180) get vf 0x60 / 0x68, then vf 0x80(3). Scales are unchanged.
- **CMapPath 0x18080ea70**: CMapNode's, then vf 0x8b8 (path refresh).
- **CMapMesh 0x1809a1700** (all float):
  1. M = vf 0xa0 = CMapPoint::GetLocalTransform 0x1809eb280 = AngleMatrix(angles) + origin, **no scale**;
     Minv = MatrixInvertTR 0x180bfa9b0.
  2. n' = Minv·n (0x180c01720: x' = (ny·m01 + nx·m00) + nz·m02, y' = (nx·m10 + ny·m11) + nz·m12,
     z' = (nx·m20 + ny·m21) + nz·m22); d' = ((|n'|²·d + m23·n'z) + m13·n'y) + m03·n'x, |n'|² = (n'y² + n'z²) + n'x².
  3. MirrorAcrossPlane 0x180cd3ef0 on polymesh+0x498.
  4. origin' reflected (dot z, y, x), then vf 0x460 SetPivotPosition 0x1809a2170(origin'): op "SetPivotPosition"
     (0x180157490(…, 0, 1)), M0 = vf 0xa0, SetOrigin (vf 0x88), M1 = vf 0xa0, T = MatrixInvertTR(M1) · M0
     (0x180bf88a0), CHammerPolyMesh::ApplyTransform 0x1808b9f70(T).

  Its angles are kept. **Its children are not visited**: there is no call to the CMapNode one, so a mesh's child
  entity stays where it was. The polymesh space is the node's unscaled frame; the node scale never enters vf174.
- **ApplyTransform 0x1808b9f70**: positions p = T·p (0x180bfde00 → 0x180bfcfe0: x' = (m03 + m01·y) + (m02·z + m00·x));
  then per face the subdivided corners' grids against the moved cage (0x180d03d80, flags 0x121: displaced g, base b):
  g' = (g − b)·|col j| + b per axis j, |col j| = sqrtf(m0j² + (m2j² + m1j²)), written back by 0x180d082f0; faces
  flagged 4. For SetPivotPosition T is a pure translation (the angles do not change), so the column lengths are 1.
- **CMapDeformerLattice 0x180a28ff0**:
  1. its CMapLatticeControlPointLocator children (0x180a2d410: direct children of that class) reflected first, dot
     summed y, z, x;
  2. its own origin reflected (dot z, y, x) and set through CMapTransform::SetOrigin 0x180a1f980: every descendant
     follows by the delta;
  3. each control point set to its reflected position (the same SetOrigin);
  4. refresh 0x180a2eda0, then `+0x540 = !+0x540` with notify (0x180c285f0 on +0x98, 0x180867560(this, 0)).

  +0x540 is the embedded property "flipFaces" (`hammer_embedded_properties`, label "Flip Faces"). The element factory
  0x180a26410 stores 0 there (`mov byte ptr [rbx+0x540], cl`, ecx = 0), so a vmap without it reads false and the
  first mirror makes it true. No angles change.
- **MirrorAcrossPlane 0x180cd3ef0**:
  1. Op "MirrorAcrossPlane" (0x180157490(…, 0, 1)).
  2. The subdivided corners' displaced grids (0x180d03920) and every vertex position (stream +0x688, count +0x6c0)
     are reflected p − 2(n·p − d)n in float, the plane used as given, not normalised. The grid loop sums the dot
     z, y, x; the position loop y, z, x: `(n1·y + z·n2) + x·n0`.
  3. FlipAllFaces 0x180cc03b0(mesh, grids). The loop [v0..vn−1] becomes [v1, v0, vn−1..v2] and corner data follows
     its corner. The grids are written back against the new cage (0x180d031c0 → 0x180d082f0).
  4. `0x180ccfa80(every face, 0x14)`: EndOperation recomputes the normals (flag 4) and refreshes the subdivision; the
     node's texture pass refits the face parameters to the corner UVs (flag 0x10).

  The UVs keep their values, so the texture is mirrored with the geometry.
- **Float math of CMapNode vf174** (0x1808542a0): origin k = ((oz·n2 + oy·n1) + ox·n0) − d, k += k, o' = o − k·n;
  forward / up k = (z·n2 + y·n1) + x·n0, k += k; left: m01 = fz·uy − fy·uz, m11 = fx·uz − fz·ux, m21 = fy·ux − fx·uy.
  AngleMatrix 0x180bf5070: V_sincosf(angle·0.017453292) (tier0 CRT sinf / cosf, FMA path), m00 = cy·cp, m10 = sy·cp,
  m20 = −sp, m01 = (sr·sp)·cy − cr·sy, m11 = (sr·sp)·sy + cr·cy, m21 = sr·cp, m02 = (cr·sp)·cy − (−sy·sr),
  m12 = (cr·sp)·sy − sr·cy, m22 = cr·cp. MatrixAngles 0x180bfc760: xy = sqrtf(m10² + m00²); xy > 0.001: yaw =
  atan2f(m10, m00), pitch = atan2f(−m20, xy), roll = atan2f(m21, m22), else yaw = atan2f(−m01, m11), roll 0; each
  × 57.295776. vf18 0x1809eb1c0: |x| < 0.001 → 0, yaw += 360 while negative. The angles are a QAngle float
  attribute in the vmap, so the port's property text is each float's shortest round-trip decimal (exact bits).

## 7. Render vf2 0x180340cc0 [D]

In pass 5, when the current selection set is a face set, each captured mesh's selected faces are drawn
(0x1808fa040, flags 0x23):
- fill: render mode 0x1c, Custom2DColors +0x30 selection overlay, alpha round(0.752941·255) = 192 (0x180847550 with
  0x3f40c0c1);
- edges: layer 0xb, mode 4, width 2.0 (const 0x181e51c70), +0x2c selection colour, opaque (0x180847530).

Then CBaseToolPlane::vf2, the same plane drawing as the clipper (CLIPPER.md). There is no snap-helper drawing.

## 8. Port notes

| rule | file |
|---|---|
| state layout, face-mode rule, preview ids | `web/src/features/mirror/mirror-store.ts` |
| PreActivate, vf23, Apply / Finish, Cancel, undo records and aux, activation subscription | `web/src/features/mirror/mirror-tool.ts` |
| bindings, DragPlane phases, hover cursor (vf51) | `web/src/features/mirror/mirror-commands.ts` |
| UpdatePreview, ClearPreview, ApplyPreview | `web/src/features/mirror/mirror-preview.ts` |
| vf174: CMapNode, lattice; entity angle math | `web/src/features/mirror/mirror-node.ts`, `web/src/lib/vmap/angles-f32.ts` |
| CMapMesh vf174, SetPivotPosition, tick form | `web/src/features/mirror/mirror-mesh-node.ts` |
| ApplyTransform | `web/src/lib/mesh/apply-transform.ts` |
| CreateCopies, document writes / deletes without a record | `web/src/features/mirror/mirror-copies.ts` |
| MirrorAcrossPlane | `web/src/lib/mesh/mirror-mesh.ts` |
| the pick 0x1800d1ac0 with a tool's plane, context and snap helper (shared) | `web/src/features/clipper/clipper-pick.ts` `pickPlanePoint` |
| CBaseToolPlane::vf2 (shared) | `web/src/features/clipper/components/ToolPlaneOverlay.tsx`, `ToolLines.tsx` |
| render vf2 (face highlight, then the plane) | `web/src/features/mirror/components/MirrorOverlay.tsx` |
| the drag tick's copies drawn in 2D and 3D | `web/src/features/mirror/components/MirrorPieces.tsx` |
| tests | `mirror-node.test.ts`, `mirror-tool.test.ts` |

Rules the port keeps exactly [D]:
- **Copies in the document.** CreateCopies puts them into the document as real nodes (fresh ids, `mirrorCopy` set)
  with no undo record, at activation (first preview), after an undo restore and at drag end; they are traced, picked
  and listed. ClearPreview (Cancel, leaving the tool, End) deletes them with no record. The tool's own undo records
  leave the copies out of the snapshot, as they are outside Hammer's history: the snapshot is the document's own
  nodes without the copies (`docWithoutCopies`, `recordAux(…, before)`, no store write and no node copy).
- **Reuse, not change.** The full vf174 result is cached per plane for the current copies, so an undo restore to a
  plane already shown and Apply reuse the same nodes. An Apply stashes its copies with the source nodes they were
  made from; when an undo of the Apply brings the same sources back, the restored state's CreateCopies takes them
  again (same nodes and ids, which are free again). A later redo that brings back the applied objects with those
  ids gives the preview's copies new ids. The document after each step is what fresh copies would give.
- **Drag ticks.** UpdatePreview runs per tick in Hammer; the browser draws the tick result through `MirrorPieces`
  with the document copies hidden (`useMirror.hidden`), so a tick writes no editor-store node. Copies made on a drag
  tick join the document in their tick form (hidden, listed); drag end writes the full vf174 result over them once
  (replace of the copy nodes only, edit trail, no record). For scale 1 without subdivision the tick form is the
  flipped mesh (flipped once) with every vertex put through the full op's own position arithmetic (into polymesh
  space, MirrorAcrossPlane's float reflection, ApplyTransform, back), so its positions are the full op's bit for bit
  and it draws identically: the views draw the kept corner UVs and derive normals from positions, and the lit CS2
  view's tangents come from the face texture axes, which the tick form carries as the base copy's axes fitted to its
  UVs once (on the flipped loops, as the full op fits them) and reflected per tick (the fit's gradients reflect with
  the face; a failed fit keeps the fixed record). The offsets and scales, which nothing draws, are the full op's after
  the drag end. Other meshes run the full op per tick. A copy whose full
  result draws exactly as its last tick picture takes that picture's render parts (`mesh-parts-share.ts`), so the
  drag end builds no geometry.
- **Work ahead and dead passes.** CreateCopies does not depend on the plane: after activation it runs in idle time
  with each copy's flip (`prepareCopies`), taken by the first tick when the sources are still the same objects. The
  MirrorAcrossPlane op's texture pass is skipped when every edited UV channel has stored corner UVs: it fits every
  face (flags 0x14) and SetPivotPosition's op (every face flagged 4, op+0xd0 = 1: keep) fits every face on the same
  channels again from the same UVs, overwriting it whole; the result is the same bit for bit (test). For a copy
  with angles 0, scales 1 and no subdivision the first op's whole end (open-row normals at every vertex, the fit) is
  redone by SetPivotPosition's end from the final positions, so the two ops run as one ending once; the flip comes
  from the tick base (FlipAllFaces reads no position; its vf6 flags 6 are recorded). Same result bit for bit (tests).
- **Non-unit scale** never enters vf174 (above): the port maps display vertices to its local (polymesh) space, runs
  MirrorAcrossPlane and ApplyTransform there with the scale-free matrices, and maps back.
- **Angles** in float (lib/vmap/angles-f32.ts, crt-sincosf.ts), written as shortest float32 text.
- **Lattice flipFaces** loaded from / saved to the vmap attribute (lib/vmap/load.ts, save.ts), default false,
  always inverted.
- **Undo restore** (CToolMirrorState vf1 0x180340390, CToolPlaneState vf1 0x1800d0850; vf12 0x1803401d0 is the
  deleting destructor, same address in 20261112): copy the state, then the owner's vf60 UpdatePreview: copies kept
  and re-mirrored with the restored plane, or created, or cleared when the plane is gone.
