# Miscellaneous selection / session commands

hammer.dll 20261112 (Ghidra/ReVa) and 20261124 (bindings.json). Every handler address below is **the same in
both builds** (bindings extracted from both). [D] = read in the decompile/disassembly, [I] = inferred,
[O] = open. Names in `tools/re/names/manual_commands_misc.json`.

## 0. Already ported under the same name (skipped)

| command | where |
| --- | --- |
| ToolFaceSelection/SetSubdivisionLevel0..5 | features/subdivision/subdivision-commands.ts |
| ToolSelection/NudgeRotateUp/Down/Left/Right (0x1803a52e0) | features/viewport/commands/nudge-commands.ts |
| ToolFaceSelection/LiftMaterialFromSelection (0x180382810) | ASSETBROWSER.md; features/viewport/commands/face-contiguous.ts (ported 2026-12-23) |
| SelectContiguous / SelectContiguousFiltered (0x180384350, arg 0/1) | SELECTION.md §3.6; features/viewport/commands/face-contiguous.ts (arg 1 ported 2026-12-23) |
| CancelSelectOperation | SELECTION.md §2.4 |

## 1. ToolSelection

### 1.1 Gizmo gate [D]
tool+0x3b1 (active; cleared by vf23 0x18039b470), the CGizmo's current helper (+0x3d0) shown (+0x9c). +0x3b2 =
MoveSelected drag (set 0x18039b670, cleared 0x18039b840). Port: `selection-tool/object-gizmo.ts`.

### 1.2 ShrinkGizmo 0x1803a1ee0 / EnlargeGizmo 0x1803a1f30 [D]
Gate 1.1 → CGizmo vf 0x100 / 0x108 → outer (+8) vf1 0x18011d2f0 → 0x1806b8e50: L = max(L·0.6, 10); vf2
0x18011d320 → 0x1806b7610: L = min(L·1.4, 400). ConVar `hammer_gizmo_axis_length` (0x1824c2040, default 80, flags 0)
set via 0x1806b8b80; helper vf 0x200(1) redraw. No undo. Port: `gizmo-size.ts`, `gizmo-pivot-commands.ts`,
`viewport/gizmo-screen.ts setAxisLengthPx` (live binding read by every gizmo each frame).

### 1.3 NextPivotTap / NextPivotCycle 0x1803a2000, PrevPivotCycle 0x1803a2120 [D]
Return in manipulation mode 0 (tool manager +0x64); gate 1.1 and !+0x3b2; undo **"Cycle Pivot Next"** /
**"Cycle Pivot Previous"** (UndoRecordStateWithDesc on the selection); point = gizmo vf14/vf15 → helper vf3
0x1806b83c0 / vf4 0x1806b8710 over the list of 0x1806b7a90; SetPivot (vf 0x240) only if it differs from vf 0x178.
List: local space (+0x130 == 1) the 8 corners of box 2 (+0x214) through +0x178; otherwise [centre, 8 corners] of
box 1 (+0x1fc) of which only the first 8 go through +0x148 — the last corner stays untransformed (quirk, kept).
Corner order (x0y0z0)(x1y0z0)(x1y1z0)(x0y1z0)(x0y0z1)(x1y0z1)(x1y1z1)(x0y1z1). vf3: exact float match, next or
first; vf4: previous, or last when first/absent. Port: `pivot-cycle.ts` (+ tests).

### 1.4 SetPivotToSelectionCenter 0x1803a2480 [D]
Return in mode 0; undo **"Set Pivot To Center"**; SetPivot((vf 0x158 min + max)·0.5) (0x18086d700). No gizmo test.

### 1.5 BakeTransform 0x1803a29b0, SetOrientationToWorld 0x1803a2b50, ClearRotationAndScale 0x1803a2e80 [D]
Bake: undo **"BakeTransform"**; nodes with vf142 (0x470) → mark, vf143 (0x478)(0, 0, 1 1 1). SetOrientationToWorld:
same undo name, vf143(own origin, work-plane angles 0x180924bb0(doc+0xda8), own scales). vf143: CMapMesh::
BakeTransform 0x1809a2280 (operation "BakeTransform": vertices through new⁻¹·old, then the stores); CMapGroup 0x1809ebd10
(CMapNode stores only); CMapEntity 0x180896350 (stores, and when +0x1f8 == 1 forwards to a linked object's vf143);
prefab 0x1809909c0, lattice 0x180a28e90 (§1.6). Clear: undo **"Clear Rotation and Scale"**; vf 0x98 SetScales(1 1 1)
(CMapMesh 0x1809a2670 = ApplyTransform(scale), identity here; CMapNode 0x180851760 store + helpers vf 0x70/0x80),
then vf 0x90 SetAngles(0). Port: `transform-reset-commands.ts`.

### 1.7 Bake on prefabs [D]
CMapPrefab::vf143 0x1809909c0 (vf142 0x180089680 = true): doc = vf 0x4f8 GetMapDoc (CMapNode 0x180852f90, the parent's;
none → nothing). Old origin +0xa0 / angles +0xac kept; vf 0x350 SetOriginAndAngles(new) (scales unread). dO = new − old
origin, dA = new − old angles. 0x18097e8c0(registry, this +0x568) = every other member of the map's referrer group
(itself skipped by `*entry != this`); each whose vf 0x20(doc) holds is cast to CMapPrefab, marked, and gets vf 0x350(its
angles + dA, its origin + R·dO) with R = 0x180b1d320(its angles + dA) and 0x180bfcfa0 the row dot products. Then
0x18088dfa0 Activate (prefab opened), 0x18098f1f0(this, 0) = `[this+0x550]` (`ret` with rax unless param 1 asks for a
load), and with a world (vf 0x100): undo "Transform Contents" (the prefab map's history, now the active one), marked,
0x18085d0e0(world, new o, new a, old o, old a): unless all six equal, M = 0x180b1d6a0 = T(old)·T(new)⁻¹ (0x180bfa9b0
invert, 0x180bf88a0 out = a·b, row-major) and each child (+0x1f8 / +0x200 handles) whose 0x180864c00(child, 0) (the
"target" referrers with vf 0x858 == 0: CMapInstance) is 0 gets 0x1809eb800(child, M, 0x41) inside the texture-lock
scope of the settings (vtable +0xe0 begin(1, flags) / end) unless +0x3c8 is set. Then 0x18088bc60 Deactivate
("Deactivate %s", "Exit Prefab" in the prefab's history). Port: `instances/prefab-bake.ts` + `prefab-bake-math.ts` (+ test);
the prefab and the other prefabs go into the "BakeTransform" record, the content into the prefab map (prefab-maps.ts,
outside the session's undo, as the prefab history is in Hammer); a prefab map that is not loaded only moves the nodes.

### 1.6 Bake on meshes and lattices [D]
- Mesh: CPolygonMeshOperation ctor 0x180c898f0 is (this, name, flag → +0xc0, bRecord → +0x40) and zeroes +0xd0;
  BakeTransform builds ("BakeTransform", 0, 1) and calls 0x180cdcaa0(op, 1) = `mov [rcx+0xd0], edx`, so op+0xd0 = 1
  (TOOLBAR.md App. E: the list already names BakeTransform 0x1809a2280). ApplyTransform flags every face 4; the op's
  end in mode 0 keeps the UVs (vf259 mode 0: op+0xd0 == 1) and refits the face parameters to them. Port: `bakeMesh`
  runs new⁻¹·old (0x180bfa9b0, 0x180bf88a0) and SetScales' second ApplyTransform over the mesh-space vertices inside `onNode`.
  (It took new⁻¹·old for the identity, which left out the origin: Freeze Transform moved a mesh by its own origin.)
  0x180bfa9b0 inverts uniform scales only, so Freeze Rotation (own scales +0xb8) takes each axis by s²/s.x² when a file gives a
  mesh uneven ones.
- Lattice vf143 0x180a28e90 → 0x180a2e4d0(this, origin, angles): 0x180a2d410 lists the direct
  CMapLatticeControlPointLocator children, their origins (+0xa0..+0xa8) are copied, CMapTransform::SetOriginAndAngles
  0x180a1f9e0 moves the lattice (descendants follow), then each control point gets its copied origin back through
  SetOrigin 0x180a1f980. No scales. Port: `bakeLattice`; `canBake` accepts CMapDeformerLattice (vf142 0x180089680).

## 2. SetManipulationMode{Selection,Translate,Rotate,Scale,Pivot} 0x180137fe0 [D]
Argument 0..4 → CToolManager::SetActiveTool(g_SelectionModeToToolId[mode], arg, 0, 1). No undo.
Port: `commands/set-manip-mode-commands.ts` (store `setManip`).

## 3. ToggleShow2DGrid 0x18013f040, ToggleShow3DGrid 0x18013f070, ToggleEntityNames 0x18013fef0 [D]
Settings +0x96 ("2D Views/ShowGrid2D") / +0x104 ("3D Views/ShowGrid3D") through 0x18084bd00 / 0x18084bd50 (store
on change, settings event). Entity names: 0x1808920f0 (20261124 0x1808920e0) flips byte 0x1824c9504, then every
entity vf 0x760(1). No undo. Port: `view-toggles/` (grids read `useViewToggles`).

## 4. CycleSelectionModes / CycleSelectionTopLevelModes 0x1801390e0 → 0x18089e420 [D]
See `edit/selection-mode-cycle.ts`: session +0x18c (component, default 3) / +0x190 (object, default 2); families
[2,1,0] / [3,4,5]; a mode in neither → 0. No undo, no command history.

## 5. MirrorHorizontal / MirrorVertical 0x180141cf0 [D]
Active view camera left (0) / up (1) → dominant unit axis (y wins x ties, z wins ≥); d = n·centre (0x18089f310);
active set vf 0x70 (component sets 0x1800ba430 return none → nothing in component modes); undo **"Flip Horizontal"**
/ **"Flip Vertical"**; each node vf174 MirrorByPlane. Port: `mirror/flip-plane.ts`, `mirror/flip-commands.ts`.

## 6. Hierarchy: ReparentSelection 0x180139e70, UnparentSelection 0x180139f50 [D]

### 6.1 Child rules
- vf59 CanHaveChildren (vf 0x1d8), from every CMap vtable: true for CMapWorld, the group family (Group, SpawnGroup,
  Tile, TileMeshGroup, TileObject, TileSet, WeightedGroup, WorldLayer), Instance / ProxyInstance / PrefabSubInstance,
  Prefab, the four deformers, IsoSurface; false for meshes, transforms, CMapPath, plain nodes. Entity family (Entity,
  PathNode, NavLink, ChoreoAnchor, GameDataNode, CManifestInstance) 0x18082ab80: class set and one of its child lists
  (+0x1790 types / +0x17a8 classes / +0x17c0 class types) non-empty.
- The lists (SetClass → 0x180842a00): GD type 5 (SolidClass) adds the types CMapMesh (0x1821e00a0), CMapSmartProp
  (0x1821e01b0), CMapDeformer (0x1821e0238), CMapGroup (0x1821e02f8) through 0x1808327f0 and the class `prop_static`
  through 0x180832530; then metadata `valid_children` (';'-separated; `@Type` → class type list, else a class). No CS2
  FGD sets `valid_children` (fgd.json).
- vf60 (vf 0x1e0, on the parent): CMapNode 0x18084f850 = parent vf59 && !0x1808667c0(parent, child) (no cycle) && the
  same world (climb +0x198 to vf32 IsWorld). Entity family 0x18082abb0: that, then child IsA a listed type (vf 0x770),
  or a game-data child (IsA 0x1821ded40) whose class type is listed or whose class derives (0x1806a6dc0, recursive over
  the class bases +0xd0/+0xd8) from a listed class; accepted → every grandchild g with child vf61 (vf 0x1e8; false for
  the entity family) true must pass parent vf60 too.
- vf55 IsEmptyDeformTarget (0x1809db8f0, groups and deformers): children (+0x1f8) == 0.
- AddChild (CMapNode 0x18084f650): null / cycle / already the parent → nothing; world move; SetParent (vf63), vf82 auto
  material (game-data parents only). Group AddChild 0x1809eba50 also files the child with a deformer target (vf 0x4f8)
  (+0x4f8, its
  member list +0x20 and the target's own +8, unless +0x68 > 0) [D 2026-12-24]. Port: nothing to file; `activeDeformer` (deformers/
  active-deformer.ts, 0x1809dcac0) reads the parents, so a child added to a deformer or its groups is deformed at once.

### 6.3 UngroupSelection / UngroupSelectionRecursive [D]
Cmd_GroupSelection_etc 0x18013a0f0(session, arg): 0 → GroupSelection 0x1808895c0 (`hierarchy/group-selection.ts`), 1 / 2 →
0x180889e20(doc, recursive = arg == 2). Bound Ctrl+U / Ctrl+Alt+U (HammerEditorSession).
- Selection mode (0x180089690) > 2 → "The selection mode must be groups, objects, or meshes in order to un-group" (4).
- Gather 0x18087bbd0(sel, pass, keys, sets): per item (0x18089fca0) its vf54 (vf 0x1b0) list keyed by the item; an item
  with an empty list, on pass 0 only, keyed by its parent unless the parent's vf 0x100 (IsWorld: CMapWorld only) is
  true, with itself as the one child. A key needs GetParent ≠ null. Each key's children are a hash set (each once); keys
  leave in hash-slot order (pointer hash: arbitrary) — the port keeps first-met order.
- vf54: 0x1809db8e0 → 0x180863f50 (every child, in +0x1f8 order) for CMapGroup, SpawnGroup, Tile, TileMeshGroup, TileSet,
  WeightedGroup, WorldLayer, CMapDeformer, DeformerPath, DeformerSimple; CMapDeformerLattice 0x180a28c70 (children that
  are no CMapLatticeControlPointLocator); 0x180070df0 (nothing) for every other class. vf55 (vf 0x1b8): the group family
  0x1809db8f0 (+0x1f8 == 0), the lattice 0x180a28ea0 (vf54 empty), others false (0x18009db60). So `emptiesAway` in
  hierarchy-rules.ts is right for the group family; for the lattice the test is "no non-control-point child".
- None → "There are no objects selected to un-group" (4). Else undo **"Ungroup"** (UndoRecordStateWithDesc on the
  selection), selection change opened (0x18089e070) and cleared (0x1808a2f10(sel, null, 1): set vf 0x38(list, 1) =
  replace with nothing). Per key: marked; per child: added to a temporary CObjectSelectionSet (0x180933040 is only its
  ctor), key's parent vf 0x1c8 AddChild(child). Then 0x1808a2f10(sel, key, 3) removes the key, 0x1808a3060(sel,
  children, 2, 1) adds the children (op 2 / 4 also drops the parent of an item whose vf 0x310 is true: only
  CMapLatticeControlPointLocator). Selection sets: key vf 0x500 → the world's vf160 0x180925dc0 (the manager element
  "world"), 0x180a24350(mgr+0x250, key, out) = every set (0x180a24210 post-order) whose data vf 0x50 Contains(key);
  each gets 0x180ad3990(set, temp set, 2 = add). (MISC §8's "deformer refresh" was this.)
- Recursive: gather(sel, 1) on the selection as it now is; repeat until no key. Then 0x18089f180 (selection change
  closed) and every key with vf55 → 0x18088efb0(doc, key, 3) (RemoveNode).
Port: `features/hierarchy/ungroup-rules.ts` (vf54 / vf55 / gather), `ungroup.ts` (+ test), registered in
`hierarchy-commands.ts`. Group's AddChild 0x1809eba50 deformer filing stays with the deformer port (§6.1).

### 6.2 Commands
- Reparent: items (0x18089fd20) > 1 → 0x180890230(doc, items, n−1, last). Messages (0x18089c2e0, level 4) "Selected
  object does not allow children", "None of the selected objects are valid children for the selected parent"; undo
  **"Parent %d Objects"** (n−1); parent and children marked; AddChild in order; then "%i of the selected objects could
  not be added because they are not valid children for the selected parent".
- Unparent: undo **"Un-parent"**; per item AddChild into its world (0x180865260) unless the item is the world; old
  parent deleted (0x180880d70) when vf55.
Port: `features/hierarchy/` (hierarchy-rules.ts + test, hierarchy-edit.ts, hierarchy-commands.ts). Messages go to the
log line (`st.log`). Child order, read 2026-12-11 (20261112): AddChild 0x18084f650 → SetParent (vf63, CMapNode
0x18084f8e0) removes the handle from the old parent's `children` (+0x1f8) and inserts it at the new parent's vf62
GetChildInsertIndex, appending when that is < 0 (0x1805db370). vf62 is 0x18009db80 (`mov eax, -1`) in every
CMapNode vtable holding CMapNode::SetParent (57) and in CMapGroup / Entity / World / Instance / Prefab / Deformer /
Mesh; only CMapPath overrides it (0x18080e620). So a reparented node becomes its new parent's last child [D] (2026-12-11; was [I]
"the port appends nothing"). Port: the child order is the node array's, so hierarchy-edit.ts appendMoved moves each
moved node with its subtree to the end of the array in AddChild order, under one record sharing the document as it
was (Reparent and Un-parent); test features/hierarchy/hierarchy-order.test.ts.

## 7. Face / component commands

### 7.1 RotateTexture90CW / CCW 0x180383620 [D]
Float bound by the setter 0x18038c380 at registration 0x18037a638: CW −90 (0x181e51ed0), CCW +90 (0x181e51dc0). Faces
by mesh, else the hovered face (+0x488); undo **"Rotate face textures"**; CMapMesh 0x1809b7860 →
CHammerPolyMesh::RotateFaceTextureParmeters 0x1808e58e0(faces, settings +0x74 UV set, angle): per channel
RotateTextureParameters 0x180ae4ae0 on U and V, then the face UVs (0x180ccfa80). Port: `face-texture/rotate-texture-90.ts`.

### 7.2 RemoveFromSelection / RemoveFromSelectionOldest 0x1800b4e30 [D]
Closures at 0x180368400: {newest 1 / 0, press 1 on slot +0x40, 0 on the key-repeat slot +0x100}. Count (data vf 0xe0)
> 0; press → undo **"Extend selection"** (merge key "CBaseMeshSelectionTool:extend selection"); newest → vf32 0x1800bc450
(drop the last item) else vf33 0x1800bc7a0 (drop the first); tool vf 0x178. Port: `mesh/remove-from-selection*.ts`.

### 7.3 WrapTexture 0x180382960 / WrapTextureToSelection 0x180382ad0 [D, partly]
Wrap: last selected face L and the hovered face H both valid → undo **"Wrap Texture"**, 0x180a6d300(doc, L, H).
ToSelection: H valid → undo **"Wrap Texture to Selection"**, 0x180a6d300(doc, H, each selected face). 0x180a6d300:
mark the target mesh, AssignMaterialToFaces(target face, source material 0x180925480 → 0x1808d9490); same mesh →
0x1809bad30(mesh, [S], edit UV set 0x180847870, [T], flags 0): WrapFaceTextureParameters, parameters only. Another mesh
[D]: per channel of the set that T's mesh has (3 → 0x180ccae10 every present one), S's stored U / V / scale on that
channel (0x180925410 → 0x1808d9af0; the source lacking the channel leaves them unset), both nodes' vf 0xa0 frames,
0x1808d8540(meshS, S, frameS, meshT, T, frameT, &pS, &pT): one mesh → the shared edge (0x180cb0410) first; otherwise
(always here) 0x1808daa00 near-parallel edge pair → 0x1808d9530 edge planes, else 0x180cc2c40 face planes; then
0x180ae5020(pS, pT, U, V, scale) and CMapMesh::SetFaceTextureParameters(T's mesh, [T], channel, U, V, scale). Selected
faces 0x18091ec10 in selection order; validity 0x1809253f0 (mesh and index ≠ 0x3fffff). Port:
`face-texture/wrap-texture.ts`; `lib/mesh/wrap-face-textures.ts` gained `planesAcross` (two meshes), `parallelPair`
across meshes and the channel argument.

### 7.4 Nudge / NudgeRotate on components 0x1800b5350 [D]
Bound on ToolVertexSelection / ToolEdgeSelection / ToolFaceSelection with args [dir 0..3, mode 0 / 2, 0] (setter
0x180376540, press + repeat). Gates: active view, setting byte 0x1824c94f2, tool not busy (vf 0x88). Merge key
"CBaseMeshSelectionTool:nudge vert" (dir 0/1) or "…:nudge horiz" (dir 2/3); undo text "Nudge %s up/down" /
"Nudge %s left/right" with %s = tool vf 0x240 (Face 0x180377af0, Vertex 0x18038eda0, Edge 0x1803673d0: the
component type name). Then gizmo vf 0x140(view, mode, dir) (the object nudge's step / 45 degrees), 0x1800b6020(tool,
0), and in a 2D view (+0x84 < 3) whose bounds (data vf 0x158) were visible (0x1801706e0) and still fit, both corners
panned 25 px inside (0x180171330). Port: `features/mesh/component-nudge.ts` (compTarget begin / tick / end about the
set's pivot), `component-nudge-commands.ts`. The release handler 0x1800b5860 is a 9-line stub (nothing to port).

## 3.1 Entity names (2D) [D]
CMapEntity tool-render vf2 0x1808956e0, orthographic only: byte 0x1824c9504 set → text targetname (vf 0x7e0) + " " +
class name (the space stands also when one of them is empty, and counts in the centring; lights are CMapEntity too); render mode 0xc; 0x18141c810(ctx, text, origin, offset (0, 12), colour vf 0x628,
scale 1.0) → a scene text object at the origin (context matrix), the context font, unbounded. Port:
`view-toggles/components/EntityNames.tsx` (mounted in Scene.tsx for 2D views). The offset is screen px, y down [D]:
0x18141c810 copies it into the scene object's text descriptor (+0xd8: offset, 0, align 3 / 3, font, colour, scale 1.0);
CTextListSceneObjectDescriptor vf1 0x18143c7d0 culls with TextLayout_001 vf 0x90 and draws with vf 0x78 / 0x80 at (0, 0).
materialsystem2 (20261124) CTextLayout, vtable 0x18012f0b0: vf 0x90 0x180060200 gives min = (x, y − 0.5·font height),
max = min + size (the line centred on y); the glyph builder 0x180060830 starts the pen at the descriptor's y
(0x180060a1b) and adds the line height at each '\n' (0x1800610e1), so y grows down the screen: +12 is below the anchor.

## 8.1 MoveObjectDownByTrace / MoveObjectDownByTraceLocal [D]
Bindings (Ctrl+Num2 / Ctrl+Num1): ToolSelection 0x1803a43f0 through setter 0x1803ab760; the mesh tools 0x1800b4f50
(Face setter 0x18038c500, Vertex 0x1803764b0, Edge direct args [−1.0, null, local]). The setters store (local, axis 2,
dist = the registration's float: `movss xmm6, [0x181e51e80]` = −1.0 at 0x180399bf7). Handlers: the first view whose vf3
(vf 0x18) is true (the hot view, as SelectAtCursor) or nothing.
- Objects: undo **"Move Objects by Trace"**, the set's items marked (0x18086deb0), core on the object set, 0x1803a9d80.
- Components: a temporary CPolyVertexSelectionSet (0x18090c120; vf29(set, tool selection, 1) = the components'
  vertices); with any vertex: undo **"Move Mesh Components by Trace"**, meshes marked (tool vf 0x210), core, tool vf 0x178.
- Core 0x1803a45a0(view, set, local, axis, dist): items = set vf 0xe0 (+8: objects / vertices). Lists: vf 0x1c0 frames
  (vf55: node vf 0xa0; a vertex its mesh's), vf51 world boxes (vf50: node 0x180865680 world box; vertex
  0x1808f7f20 world position as min = max), vf 0x1a8 local boxes (vf52), vf54 nodes (a vertex's mesh). World mode:
  dir = work plane rotation (0x180925260 → 0x180c01720(plane+0x24)) of dist·e[axis]; c = box centre, r = |min − c|,
  S = c − (r·dir + r·dir); slabs with divisors −0 → +0 (ucomiss), near / far by sign, tFar = minss(minss(fx, fy), fz),
  tNear = maxss(maxss(maxss(nx, ny), nz), 0) (SSE minss / maxss: the second operand when unordered; disassembly
  0x1803a4c8f–0x1803a4ccf); comiss tFar, tNear unordered or ≤ → start = 0x18086d750 centre with [axis] = max when
  dist < 0 (min otherwise), anchor = centre with [axis] = min when dist ≤ 0; else start = S + tNear·dir, anchor =
  S + tFar·dir. Local mode: dir = dist·frame column[axis]; local box centre with [axis] = max / min (same rule) for
  start / anchor, both through the frame (with the w divide). Trace: CTraceRay 0x181429cb0(view, start, start +
  (dir·g_flConfigMaxCoord + start − start), flags 0x880), run by 0x18092f920 (the pick's raytrace, PickObjectsAtPoint's);
  0x18142a280 then drops, for flag 0x800, every hit whose IHitTestable vf3 (0x180855400: node +0x1f0, the selection state,
  set down a selected node's subtree) is true;
  hits of 0xd0 bytes, +0x14 distance, +0x18 point; skip hits whose node (RTDynamicCast of +0) is the item's vf54 node;
  the nearest moves the item: matrix translation = hit − anchor. Apply: vf59 (CObjectSelectionSet 0x180933580 → per
  node 0x1809eb800 = vf25 Transform(M, 0) + vf 0x80(3) OnTransformChanged; CMapMesh::DoTransform with flags 0 only moves
  the node frame (no 0x10 ApplyTransform), children recursively; vertex set 0x18090d0e0 → 0x1809a8490 →
  ApplyTransformsToVertices, face flag 4), vf60 the pivot through item 0's matrix (the vertex set is a temporary one).
Port: `selection-tool/trace-down.ts` (+ test), `trace-down-commands.ts`; `ViewCtl.traceRay` (map meshes through
`nodeMeshHits`). The selected objects and what is under them stop no trace (corrected 2026-12-23: it skipped only the
item's own node); in the mesh tools no object is selected, so only the vertex's mesh is skipped.

## 8.2 MergeMeshesByEdge 0x1803a13b0 [D]
The tool panel's "Merge Meshes by Edge" (ToolSelection, flags 1, execute). Undo **"Merge Meshes by Edge"**
(UndoRecordStateWithDesc on CSelection: the record also holds the quick-hide sets). The selected items that are
CMapMesh, in selection order, each marked; then 0x180b1b950(doc, meshes, null):
- Open edges 0x180b198e0(meshes, n, out): per mesh in order, its full edges in **handle order** (0x18011b370: live
  half-edge slots ascending, h < twin(h)) that IsEdgeOpen; a 0x40-byte entry: start (+0x00) / end (+0x0c) = the world
  positions (0x1808f7f20) of tail / head of the edge's half in its face (0x180cc28d0 → 0x180cc29e0: the half's face,
  else its twin's; 0x180ccb3f0), dir (+0x18) = normalize(end − start) (zero outside [1e-17, 1e17]), mesh (+0x28), the
  edge handle with its generation (+0x30).
- Match: dir_i·dir_j < −0.9, |start_i − end_j|² < 0.01, |end_i − start_j|² < 0.01.
- Grouping 0x180b1b1f0: one group per mesh; for every (i, j) of the whole list (both loops from 0) of different meshes
  that match, gi / gj = the first group holding each mesh; gi ≠ gj → gj's meshes are appended to gi and gj emptied.
  Each group goes through 0x180b1aab0(doc, group, flags 0, out): for i in order, A = list[i] (then nulled);
  0x1808cbce0 (defer A's deformed-copy rebuild, polymesh +0x3510); for j > i: A vf 0x808 MergeMesh(list[j], flags 0)
  (lib/mesh/merge-mesh.ts; fails only on the dynamic-reflection check) → node j deleted (0x180880d70, with its
  subtree), A's quick-hidden faces (face flag bit 0, 0x1809b3ad0 → 0x1808d9f50 mask 1) added (vf 0xf8 mode 2) to the
  selection manager's face quick-hide set (0x18089dc60: found by vf 0x250 type, else created with vf 0x28(1, mgr)),
  list[j] = null; 0x1808ccfd0 (rebuild once); A appended to out.
- Per output mesh: op **"MergeOpenEdgesAndMeshes"** (record 1, op+0xd0 = 1); its open edges listed once; for i < j
  that match, CMapMesh::MergeOpenEdges 0x1809b5b60(mesh, h_i, h_j, 0.5, 0, 0) = op "MergeEdges" → 0x180cd09a0
  (merge-edges.ts mergeEdgePair); a handle an earlier merge freed or reused no longer resolves (generation) and the
  pair is refused, its message going to a null log.
Port: `lib/mesh/merge-open-edges.ts` (+ test; the pair search hashes the edge ends in 0.1 cells and keeps the double
loop's order), `features/selection-tool/merge-by-edge.ts` (+ test), registered in `selection-tool-commands.ts`. The
merged-in faces' quick-hide keys move to the kept node (B face i → A face fOff + i, then through the edge merge's face
remap); the record's aux restores the quick-hide sets with the selection sets.

## 8.3 MoveSelected 0x1803a6820 / SelectAndMove2D 0x1803a6740 [D]
LMouse / Alt+LMouse on ToolSelection, phases press / drag 0x1803a68e0 / release 0x1803a6af0. Every handler first needs
a hot view (the first view with vf 0x18) and **bMoveSelectedEnabled** (DAT_1824c948e, Options, default off).
- Bind flags (vf4 0x1803a0150): 2 if (+0x110 > 0 && +0x100 && option) else 1; | 8 when the hot view is 3D (+0x84 > 2)
  else 4; | 0x20 in state 2 (box / lasso: TranslateLasso, not bound on ToolSelection in the browser); | 0x10 in
  manipulation mode 4. Masks: BoxSelect, LassoSelect 1; MoveSelected 2; SelectAndMove2D 4; EndPivotManipulation 0x10;
  TranslateLasso 0x20. So with the option on, a press over the selection moves it instead of box-selecting.
- Hover CBaseSelectionTool vf44 0x1800ce0f0 (state 0, set not empty): per hit, the selection root (vf 0x2f0) if the set
  holds it is listed (+0x110 count); hit 0 being one sets +0x100; with any listed in a 2D view (view vf 0x20) +0x100 = 1.
  The browser reads it at the press from the view under the cursor (pickAll: roots front to back).
- Press: if the set's vf24 (0x180936b30: not empty, every item selectable +0x371) the cursor (+0x3c4).
  SelectAndMove2D: in a 2D hot view only, +0x3ba = 1, +0x3bc = +0x3c4 = cursor, then the MoveSelected press.
- Drag: with +0x3ba, SelectObjectsAtPoint 0x18016fd50(view, +0x3bc, Add ? (Remove ? 4 : 2) : (Remove ? 3 : 1)) and
  +0x3ba = 0. Then with vf24 and vf26(1) (translation allowed): in state 0, start = 0x1803a0790(tool, view, +0x3c4,
  delta 0); every component within (−0.01, 0.01) → return; else CGizmo vf25 0x1806b7160(view, +0x3c4, start), state 3.
  Each drag call: CGizmo vf26 0x1806b7200(view, cursor) → 0x1806c0500 → the translate helper's vf53 with handle −1.
- Release: in state 3 CGizmo vf27 0x1806b6950 (the helper's end 0x1806be580: the record to the listener, as a gizmo
  drag's), 0x1803a9d80, tool vf 0x178; state 0.
- Start 0x1803a0790: start = delta; with delta 0, the set's bounds (vf 0x158) centre, or for one item (vf 0xe0) that is
  a CMapEntity with FUN_180107820 (GD class (+0x550) type (+0xc) − 4 < 0xb and not 1, 6, 7, 8: types 4, 6..9, 13, 14,
  the point-like group of ENTITY_UI.md §2.1) its origin (+0xa0). In a 2D view: box = 0x1800cf0e0 (world bounds when the
  work plane is the default one, IsDefault 0x180924f50, origin included; else the set's bounds through the
  plane's world → local matrix, vf 0x168); the cursor's view segment (vf 0x40) to plane-local (0x180925290, with the
  origin); t = 0x180939810(min, max, a, b) (bounding-sphere early-out; six faces as parallelograms from the corner table
  0x1821df674 = 0,4,2 / 4,5,6 / 5,1,7 / 1,0,3 / 2,6,3 / 5,4,1; [e1 e2 −d]·(u, v, t) = a − c0 by a 3×3 inverse
  0x180c00210; u, v, t in [0, 1], smallest t from 999999; returns t·|b − a|, **−1.0 on a miss**, constant 0x181e51e80 [corrected
  2026-12-23: an earlier note read 0.0]); on a miss (t < 0) the start above is kept, else p = a + normalize(b − a)·t; the box corner nearest p (0x1803a0390: (minx, miny, minz), (minx, miny, maxz),
  (minx, maxy, minz), …, strictly nearer); back to world (0x1809251c0).
- Helper (CTranslateGizmoHelper, CGizmo +0x60; the gizmo's current helper is hidden for the drag, CGizmo +0x10):
  begin 0x1806c04b0: vf 0x28(start) = pivot; 0x1806bf1d0 the plane normal: an orthographic camera (+0x68 = −1) the
  reverse forward (0x1814223c0), else the dominant axis of the reverse forward, ±1 (x unless |x| ≤ |y|; then y unless
  |y| ≤ |z|; ties go on toward z); d = n·pivot; grab = 0x1806b8e80 under the press; +0x268 = 1. vf53, handle −1:
  D = P − grab minus its normal part; with vf 0x178 (snapping) the snapper (+0x18 vf 0x20, type 2, the normal) snaps
  pivot + D and D = snapped − pivot minus its normal part (+0x26c keeps the snap offset); the translation is D.
Port: `features/selection-tool/move-selected.ts` (bind flags, handlers, the free drag through objectsTarget and
endGizmoDrag, vertex snap from the gathered snap points), `move-selected-start.ts` (+ test), `lib/geometry/
segment-box.ts` (+ test), `move-selected-state.ts` (NodeTargetScope draws no gizmo during the drag). BoxSelect /
LassoSelect carry mask 1. The option is the existing Options field `bMoveSelectedEnabled`.

## 8.4 MoveToFurthestFace 0x180389010 / MoveToFurthestFace_Lcl 0x180389480 [D]
The edge and vertex tools' versions: MESH_COMMANDS_G25.md §3.
Alt+W (_Lcl unbound; the menu's "Local" item). No face (set vf 0xe0) → **"At least one face must be selected."**
(level 3). Else a CQRadialWidget with items in slot order: Right 'r', Vertically 'v', Down 'd', Horizontally 'h',
Left 'l', an empty slot (type 3), Up 'u', and in the non-local menu the command item **"Local"** (hash 0x61210957 =
ToolFaceSelection/MoveToFurthestFace_Lcl, target the tool). _Lcl: the same items with the key short | 0x100
(+0x18 key byte, +0x19 local) and no Local. Each item is a CMoveToFurthestFaceOperation {tool, face set, key}.
- CQRadialWidget: ctor 0x180237c30 (400×400, centre = QCursor::pos, WA_DeleteOnClose, Popup | Frameless, mouse
  tracking); 0x180237d30 moves it centred on the cursor, shows, raises, activates, focuses. AddItem 0x180237da0: at most
  8; type 0 a command button, 1 an operation button, else an empty slot; checkable, minimum width 92, centred at
  (200, 200) + 112·normalize(1.35·cos(i·π/4), sin(i·π/4)). vf19 mouse move 0x180238180: d = QCursor::pos − centre;
  |d|² > 49: uncheck all, slot = argmax cos(θ)·dx + sin(θ)·dy over the slots with a button, θ = i·2π/item count;
  |d|² < 12544 checks it, else hide, click, close; |d|² ≤ 49 unchecks all. vf21 keys 0x180238360: Escape closes; with
  the keypad modifier hide, then Num8, 9, 6, 3, 2, 1, 4, 7 emit slot 0 … 7's clicked. vf16 press 0x180238460: not left
  → close; left → hide. vf4 0x180238150: WindowDeactivate (0x19) closes.
- Operation vf1 0x180388360: nothing when the set is empty or there is no view (the view manager's +0x48[0], the MRU
  head). Undo **"Move to Furthest ( Vertex )"** (sic) on CSelection. CSnapContext(grid, angle, work plane); its plane
  angles (0x180924bb0 → MatrixAngles) back to a matrix (0x180bf5070 AngleMatrix): the work plane's axes as columns.
  keepOther = key 'h' or 'v'. dir = 0x181421e50(view camera, matrix, key): forward = 0x180156ea0 (−row +0x1f8), left =
  0x180156fc0 (−row +0x1d8), up = row +0x1e8 normalized; 'f' forward, 'b' −forward, 'u' / 'h' up, 'd' −up, 'l' / 'v'
  left, 'r' −left (other: the raw up row); then the matrix column with the largest |dot| (x first, later only when
  strictly larger), signed by the dot. GetSelectedFacesByMesh. Not local: per mesh, its faces' vertices (0x180cbef90)
  at world positions (0x180ccb220, node matrix vf 0xa0); 0x1808c35b0(positions, dir): n = normalize(dir), c = mean, the
  first position replaced by each whose n·p − n·c is strictly above the best (from 0); the overall point = mesh 0's,
  then a later mesh's when dir·normalize(p − best) > 0; the sum and count of all positions. Per mesh: marked; dir by
  the transposed rotation (0x180bfb2d0, 0x180bfcbe0); not local: the furthest point (keepOther: the mean) through the
  inverse node matrix (0x180bfa9b0), plane = (normalize(dir), its dot), 0x1808e0ff0(poly, the faces' vertices, plane):
  each p − (p·n − d)·n, written by SetVertexPositions 0x180cdcbf0; local: per island (CPolygonMesh::FindFaceIslands),
  0x1808e0b40(poly, island vertices, dir, keepOther): the same search over the island; the plane point is the furthest
  vertex, or with keepOther rsp+0x40, the loop's last vertex: its x, y only (the z at rsp+0x48 is never written in
  that frame, so it is stack residue; equal to the port whenever dir has no z part, as in the top view's
  Horizontally / Vertically); every vertex projected onto it and written. Then tool vf 0x178. The selection stays.
Port: `lib/mesh/move-to-furthest.ts` (+ test), `features/mesh/move-to-furthest.ts`, `move-to-furthest-commands.ts`,
`components/RadialMenu.tsx`, `radial-layout.ts` (+ test). The radial menu opens through DialogHost (modeless) with the
app's Btn (checked). A click straight on a button closes the menu after running it (Qt's widget would stay open).

## 8.5 ReflectPie 0x18038a930 and Reflect_CachePosition 0x18038b160 [D 2026-12-23]
Ctrl+Alt+W. One handler (tool, cached, slice, origin), registered from 0x180379695 through 0x18038bff0 as ReflectPie
(0,0,0), ReflectPie_Slice (1,1,0), ReflectPie_Reflect (1,0,0), ReflectPie_Origin (1,1,1). No face → "At least one face
must be selected." (level 3).
- cached = 0: tool +0x4c8 (the marked corner) is freed. With the cursor in a view (0x1800cf850) and no cached position
  (+0x4b8): 0x1800b6340(view, cursor, radius 1, filter 2, all objects, no list), hit flags 0x28; no mesh face → return, no
  menu. The face's corners (0x1800bf5a0, 0x180ccb060 with the node matrix): the one nearest the hit point (strict, from
  99999.9) goes through vf 0x38 to +0x4c0; within 12.0 px of the cursor: +0x4d0 = 1, vf 0x178, 0x180183720(view manager, 1)
  paints, and +0x4c8 = a copy of the corner. The items' point stays null.
- cached = 1: the items' point is vec3_origin (0x181dced00) with origin, else +0x4b8 (null when nothing is cached).
- Slots: Right 'r'; **Origin** (0xd678b956 = ReflectPie_Origin; empty with origin); Down 'd'; **Reflect** (0x1a76d7d1 =
  ReflectPie_Reflect; empty with slice); Left 'l'; **Cache Position**, or **Clear Position** while +0x4b8 is set
  (0xee6472d2); Up 'u'; **Slice** (0xf326fb36 = ReflectPie_Slice; empty with slice). Then +0x4d0 = 0.
- Reflect_CachePosition: +0x4b8 set → freed; else a copy of +0x4c8; else the mean of the selected faces' vertices, per
  mesh in world space, float sums times 1/n. Nothing but the destructor touches either field otherwise.
- CReflectFaceOperation {tool, set, key +0x18, point* +0x20, slice +0x28}, vf1 0x1803898b0: nothing when the set is empty
  or there is no view. Undo **"Reflect ( Face )"** on CSelection. dir as in §8.4 (0x181421e50). No point: the furthest
  vertices of §8.4 (0x1808c35b0 per mesh, a later mesh's when dir·normalize(p − best) > 0). Per mesh: marked; point and
  dir into mesh space; plane n = normalize(−dir), d = p·n; slice: 0x1808bed20(faces, plane, 1, faces) → 0x180c9d600 with
  eps 0.001, the list replaced by the faces kept; clone 0x18085f930; op "RemoveUnmodifiedFaces": its faces in handle order
  not in the list removed; MirrorAcrossPlane 0x180cd3ef0 on it; vf 0x808 MergeMesh(clone, 0, …, faces) into the mesh (its
  dynamic-reflection test 0x1808dd1d0 walks the material table +0x34a0, which the clone shares); 0x180922b70(set, mesh,
  new faces, 2, 0) adds them to the selection, hidden ones left out; the clone destroyed; slice: op "MergeFaces",
  0x180cd2640(list + new faces, 0.001) = MergeVerticesWithinDistance(their vertices, 0.001, 0, average 1).
Port: `lib/mesh/reflect-faces.ts` (+ test), `features/mesh/reflect-pie.ts` (+ test), `reflect-pie-commands.ts`,
`components/ReflectMarker.tsx`, `reflect-frame.ts` (scaled nodes), `reflect-store.ts`. The marker goes with the menu (Hammer's stays until the view's next paint). The slice has
no operation of its own: each SplitEdge ("AddVertexToEdge" 0,1), SplitFace ("AddEdgeToFace" 1,1) and RemoveFace
("RemoveFace" 0,1) records and ends one, so the displacement refresh runs on every mesh in between, which changes the
samples (`stepped-mesh.ts`). A mesh with no subdivision and current open rows ends alike either way but for its
stored normals, which are dropped per primitive (`stepped-normals.ts`); it (`endsAlike`, compared on random meshes in
`stepped-mesh.test.ts`) is cut in one operation.
Float and order [D 2026-12-23]: the vertex lists of 0x180cbef90 and 0x1800bf5a0 start at the head of a face's first
half-edge (PolyMesh loop[1] … loop[0]), which settles ties of the furthest vertex and of the nearest corner; every
sum is float (0x1808c35b0: value (z·nz + y·ny) + x·nx, mean (y + z) + x; plane d (y + z) + x), the merge's average is
(1 / count)·sum (0x180cd3795) and its candidates are the first 64 of a tier0 CVertexKDTree's box query.

## 8. Open

None. Closed this round: §8.2, §8.3, §8.4, and the component nudge undo (§9).

## 9. Browser check and p95 (cache_zoo, 1542 nodes, headless Edge 1600×1000, own vite, 2026-12-11)

Checked in the browser (store-driven, `misc-check.mjs` in the agent scratchpad): Ungroup (children to the parent,
selection = children, undo restores; mode > 2 logs the message), Ungroup Recursive (nested group: both keys gone, undo
restores), Wrap Texture same mesh (target refitted, undo) and across meshes, Wrap Texture to Selection, Move Objects by
Trace (moves to the floor; an object sunk into the floor goes up to it, as the trace starts at the box top; UVs kept;
undo), Local, Move Mesh Components by Trace (a top face to the next surface below, −169), P / Ctrl+P ("Parent 1 Objects",
"Un-parent"), RemoveFromSelection / Oldest in the three mesh tools (3 → the middle one), Alt+A / Alt+Q (selected and
hovered face, "Rotate face textures"), component nudge (3 nudges = 1 record), Shrink / Enlarge gizmo, NextPivotTap,
SetPivotToSelectionCenter, Flip Horizontal, CycleSelectionModes (1 → 0), SetSubdivisionLevel undo, ToggleEntityNames,
ToggleShow2DGrid / 3DGrid (written to `hammer.settings`), Freeze Transform keeps UVs. Not exercised (no such nodes in
cache_zoo): prefab bake, Freeze Transform on a solid entity / lattice.

25 runs each, command + undo, ms (own = synchronous time, frame = to the second rAF after it; the views render at 30 fps
headless, so ~33 ms is one frame):

| command | own p50 | own p95 | own max | frame p95 | frame max |
| --- | --- | --- | --- | --- | --- |
| Ungroup + undo | 31.3 | 38.8 | 48.7 | 52.8 | 65.5 |
| Wrap Texture + undo | 16.5 | 19.8 | 20.2 | 33.9 | 40.1 |
| Move Objects by Trace + undo | 15.0 | 18.0 | 18.0 | 33.7 | 33.9 |
| Move Objects by Trace Local + undo | 16.0 | 18.4 | 19.2 | 33.8 | 33.8 |
| Move Mesh Components by Trace + undo | 13.2 | 17.6 | 19.1 | 33.7 | 33.8 |
| Freeze Transform + undo | 13.2 | 20.7 | 22.3 | 33.5 | 33.9 |
| Rotate Texture 90 + undo | 11.9 | 16.8 | 18.2 | 35.1 | 35.7 |
| Reparent + undo | 15.8 | 24.2 | 25.7 | 52.5 | 67.9 |
| Toggle Entity Names | 0.4 | 0.6 | 0.6 | 33.4 | 33.4 |
| idle | 0 | 0 | 0.1 | 33.5 | 34.3 |
| Merge Meshes by Edge, 3 plates (2 merged) + undo | 38.7 | 59.3 | 63.5 | 70.7 | 84 |
| Merge Meshes by Edge, real pair (30 + 21 faces) + undo | 18.2 | 37.3 | 37.3 | 50.2 | 50.2 |
| MoveSelected drag tick (CDP mouse round trip, 2D) | 97.6 | 172.4 | 289.0 | 216.9 | 333.6 |
| Move to Furthest, Right + undo | 12.7 | 18.4 | 19.0 | 33.7 | 35.8 |
| Move to Furthest Local, Horizontally + undo | 13.4 | 17.3 | 17.4 | 33.8 | 34.0 |
| NudgeRotateLeft/Up (Alt+arrow, face tool) + undo | 10.7 | 14.1 | 16.0 | 33.5 | 35.2 |
| Nudge Faces + undo, before (record copied the document): nudge | 14.2 | 18.9 | 20.2 | | |
| … undo, before | 68.6 | 91.2 | 98.4 | 2495.7 | 2509.9 |
| Nudge Faces + undo, after (shared record): nudge | 1.6 | 3.1 | 5.8 | | |
| … undo, after | 0.6 | 1.1 | 1.3 | 36.5 | 135.1 |
| idle (m2 run) | 0 | 0 | 0 | 34.1 | 35 |
| MoveSelected drag tick, in-page (pointer move to rAF, 75 ticks), before | | 3.2 | | 71.5 | 146 |
| MoveSelected drag tick, in-page, after (overlay jobs, OverlayProjection split) | 2.4 | 3.0 | 13.1 | 52.3 | 59.9 |
| gizmo translate tick, same object (reference) | 2.0 | 2.6 | 3.1 | 52.6 | 62.7 |
| Constrain (Alt) drag tick, vertex / edge / face tool | | | | | 36.7 / 36.9 / 35.9 |
| AddToSelection (Ctrl+Up), face tool | 0.4 | 1.4 | 1.4 | 345.3 | 380.8 |
| plain component select, face tool (reference) | 0.3 | 0.5 | 0.5 | 314.1 | 346.5 |

MoveSelected (2026-12-11, round 2): one store write per tick (nodes + undo). The CPU profile of a tick was ~37%
StaticOverlayNode: every overlay re-projected (clipToPrism) inside the commit when its target moved. Hammer queues
CStaticOverlayInstanceUpdateJob and projects outside the edit; the port now queues projections
(static-overlays/overlay-jobs.ts, latest job per overlay, idle slices) and the projection half of StaticOverlayNode is
its own null component (OverlayProjection.tsx), so a target move no longer re-renders the overlay mesh. An empty redo
stack keeps its array in editNodes, and the drag tick no longer re-checks setMovable / selectionAllows after the
start. Frame p95 146 -> 59.9 ms, level with the gizmo drag (62.7), about two headless frames (idle 35 ms).
AddToSelection's own work is 0.4 ms; the frame after it costs what any component selection change costs (plain
select 346 ms p95): the selection write re-renders NodeObject / MeshNode across the map (profile: NodeObject 10.8%,
MeshNode 7%, StaticNode 3.4%). That cost is shared and open (PERFORMANCE.md "Known costs still open").
Browser checks (round 2): AddToSelection in the vertex / edge / face tools adds 16 / 53 / 5 elements, one
"Extend selection" record each; Constrain in all three tools (records "Constrain Vertices / Edges / Faces", the
vertex stays on its edge, undo restores; without Alt only "Transform %s"). Entity names framed on a prop_static
in the Top view: m2-entity-names-2d-framed2.png (labels drawn on the entities).

Fixed (2026-12-11): the component nudge record was not shared, so each undo copied the document (cloneNodes) and
gave every node a new identity. Its record is the CSelection state record (selection-undo.ts recordSelectionState
and document-slice recordSelection), which now passes the document as `before` (`shared: true`); every caller of
that path (gizmo-target.ts: component nudge and component gizmo begin; gizmo-replay, the pivot commands and
PivotGizmo, snap to grid, edge snap / vertex commands, Merge Meshes, edge merge, plain bridge, Move to Furthest,
selection commands, vis groups, the entity picker / report and I/O edit, file commands, the arc tool; 19 files)
records no copy. The bridge's commitMerged went from edit() to recordAux with the document. cache_zoo, 25 runs:
undo p95 91.2 → 1.1 ms, undo to frame p95 2496 → 36.5 ms, nudge p95 18.9 → 3.1 ms. The "before" rows run the old
record path emulated in the page (an unshared recordAux).

Browser checks (m2, own vite :5199, headless Edge): Merge Meshes by Edge through the bind (3 plates: two meet edge to
edge and merge into one 6-vertex, 2-face mesh, the third stays; undo restores all three); MoveSelected with
bMoveSelectedEnabled on, real CDP mouse in the top view (bind flags 10 = 2 | 8 over the selection from the 3D hot
view, 6 = 2 | 4 in 2D; the press moves the object instead of box-selecting, one "Translate selection" record, the
gizmo hidden during the drag, undo restores); Alt+drag (SelectAndMove2D) on an unselected object selects and moves it;
with the option off the flags are 5 and the drag box-selects; Move to Furthest radial menu (screenshot
m2-furthest-radial.png), Num8 picks Right, a mouse move 150 px down picks Down, each one "Move to Furthest ( Vertex )"
record; Alt+arrow rotate nudge in the face tool; entity names toggled on (state checked; framed screenshot in round 2 below); the
2D grid toggle survives a page reload (stored in hammer.settings). The MoveSelected tick figure is the CDP
round trip of a dispatched mouse move (it waits for the page's input handling and the next frame), not script time.
