# Instances, opening an instance for editing, and the view overlay layers (hammer.dll 20261112)

All addresses are build 20261112 (Ghidra "/hammer.dll"). [D] = read in the decompile, [I] = inferred.
Builds on TOOLBAR.md Appendix B §5 (COverlayRenderable, SetupRenderLayers) and DOCUMENT.md §6.

## 1. CMapInstance and how it draws

- Layout [D]: ctor 0x18098d880 sets the vtable 0x18177cf50 and the embedded instance interface at
  **+0x528** (vtable 0x18177d9e8, returned by node vf230 GetReferenceOwner 0x18098cdc0). `target`
  element attr +0x538, resolved target **+0x550**, target handle +0x558, flags +0x55c (bytes 55c/55d/55e
  = 1, **+0x55f = active**, +0x560), visexclude +0x561.
- Interface vtable 0x18177d9e8 [D]: vf0 0x18098cde0 → the instance (this−0x528); vf1 0x1807570a0 →
  +0x28 = the target (+0x550); vf3 0x18098cdf0 CanActivate = instance vf267 != 1; vf5 0x18098ce10 /
  vf6 0x18098ce20 → **0x18098f980(instance, 1 / 0)** (OnActivate / OnDeactivate); vf7 0x18098ce30
  (its activation changed: node vf166 on the target and what is under it, from 0x180931ee0); vf8 0x18098cea0 GetName = "Instance" (or "Instance %i" of +0x300); vf9 0x18098ced0 icon
  `instance_path_instance.png`; vf10 0x18098cee0 Contains(node, recurse) → 0x18085e9b0.
- Where the target lives [D]: CreateInstanceFromSelection (0x18087f830, "Create instance from %d
  objects") makes a CMapGroup at the selection centre (or the single object's transform), adds it to
  the active world (0x1808794d0 with the world as parent), makes the CMapInstance with the same origin
  and angles, SetTarget 0x18098fc40, adds it with parent 0 (= the active instance's target, else the
  world, §2), reparents the selection into the group and selects the instance. So targets are ordinary
  world children; errors: "No objects are selected.", "Cannot create an instance which only contains
  another single instance", "The selection mode must be groups, objects, or meshes in order to create
  an instance".
- Drawing [D]: CMapInstance::vf227 0x18098b080 (only with a target, visible +0x370, +0x55c) pushes
  itself on the instance path and calls the target's vf227 with the path matrix. 0x1808a4400: for each
  path entry, innermost first, `M = inst.vf0xa0 (transform) · target.vf0xa8 (inverse)`, accumulated
  `acc = M · acc`. Nested instances extend the path.
- Closed targets [D]: 0x18098f980(inst, 0) sets the target's origin and angles to zero (vf 0x350) with
  undo recording off (0x180890d90(doc, 0)); so a closed target sits at the world origin.
- **Why a target never draws in place** [D]: CMapNode::vf227 0x180855520 (CollectRenderables), recursing
  into its children, skips every child with target referrers (`0x180864c00(child, 0) >= 1`), open or not.
  So a target's content is only drawn through instances: closed, through each referrer's path; open,
  through the active instance, whose path matrix is then the identity because activation moved the
  target onto it. (vf107's target test only covers CMapProxy nodes; CMapNode::vf2's debug bounds skip
  targets too.) Real data: train_zoo.vmap has 8 CMapInstance nodes sharing one CMapGroup target, parked
  at the origin with no rotation, as 0x18098f980(inst, 0) leaves it.

- What a copy needs to be drawn [D 2026-12-25]: CMapInstance::vf227 tests the instance's own +0x370, then CMapNode::vf227
  0x180855520 tests +0x370 of the target and of every node below it. So a node hidden inside a target (quick hide, a selection
  set, the View bar's filters, a hidden parent) is in none of its copies, and a closed prefab's content follows the document's
  filters. Port: `features/viewport/drawn-hidden.ts` (views, lights, the unlit test); until then only the outermost instance was
  asked, and lights only knew quick hide and selection sets.

**Port** (`web/src/lib/vmap/load.ts` [shared], `features/instances/instance-copies.ts`): the loader keeps
the target's node id in `props.target` and the instance's `scales` in `props.scales` (DMX stays the
source of truth; load → save is byte-identical, checked on cache_zoo). Nodes inside a target no open
instance references are not drawn in place (vf227 above); each drawn instance draws copies of its
target's descendants transformed by the path matrix (stable negative ids, nested paths, cached per
source node and matrix). A pick on a copy picks the outermost instance. The instance node itself still
draws the browser's group box. Mesh copies keep their source's texture coordinates: stored UVs, or for
meshes without them the UVs computed at the source's own place once /matinfo has the texture sizes
(`known-texture-size.ts`) — Hammer draws the target's render mesh through the matrix, it never
re-projects. Saving: a new CMapInstance is written in the schema's attribute order and its `target`
reference set once every node has its element (`lib/vmap/instance-target.ts`, `save.ts` [shared]).
Cost on train_zoo (12 486 nodes, 8 instances): ~6.5 ms per document change for index and copies.

### 1.1 Scene objects and helpers per instance path (pass 2026-12-02) [D]

- **Lights.** `CBarnLightHelper::vf2` 0x180805960 calls its vf78 0x1808063d0 with the render context. vf78
  reads the context's path record (`ctx+0x80`: visible byte +4, the instance id list at +0x10 / vector +0x50),
  creates the scene light and registers it in a `CLightSceneObjectContainer` keyed by that id list
  (FUN_180a344f0); its transform (FUN_180806e10, object +0x30) is the top of the context's matrix stack
  (`ctx+0xcc + (ctx+0xc8 − 1)·0x30`) = path matrix × entity transform. The two other light helper classes
  (vtables 0x1817598c8 / 0x181759e08, vf78 0x180808c80 / 0x18080b5f0) and CLightHelper (FUN_1807dace0) do the
  same; lookups go by (helper, path ids) (FUN_180a34730, e.g. 0x180176a00). So **every light inside a target
  lights once per instance, at the instance**, and not at all in place.
- **Particles.** CParticleHelper keeps one particle instance per path: FUN_1807f5f80 enumerates the entity's
  paths with 0x180861040(entity, out, 2), which walks up every target and its referrers (0x58-byte path
  records).
- **Helpers.** Helper renders take their stencil flags from the same path record (CIconHelper::vf2
  0x1807d7c40 → 0x18085f5a0), so icons and helper lines draw once per path. Only the model helpers implement
  helper vf62 (path renderables: CModelHelper 0x1807e91a0 and 6 others); every other helper's vf62 is the
  empty 0x180070df0.
- **Path tint.** FUN_1808a4020 multiplies the `tintColor` (vf195, CMapInstance +0x564) of every instance on
  the path, per channel `(a·b + 127) / 255`. CMapMeshBase render data per path (0x180901920) and
  CMapStaticOverlay::vf1 0x1808fcde0 draw with RGB = own tint × path tint and alpha = renderAmt
  (FUN_1809b3bf0, +0x3bb8). A mesh's own tint is CMapMesh::vf195 0x1809a1b70: its parent's tint when the parent
  IsA CMapEntity (a brush entity's `rendercolor`), else its `tintColor` (+0x3bb4). Models take no path tint.

**Port**: `features/instances/drawn-nodes.ts` (`drawnNodes` = nodes outside closed targets + copies;
`copyTransform` = path matrix × source transform, scales kept), used by `map-lights/components/MapLights.tsx`
(scene lights), and by `Scene.tsx` for MapParticles, EntityHelpers and CollisionModels (copies of shown
owners). A copy's parent is its parent's copy (ropes / path nodes resolve). `instance-copies.ts` gives mesh
copies `props.drawTint` and overlay copies their multiplied `overlay.tint`; `MeshNode.tsx` draws with
`drawTint` or `lib/vmap/entity-color.ts meshTint` (BatchedMesh instance colour in `mesh-batches.ts`, the CS2
programs' instance tint in `MeshCs2Parts.tsx`). Mesh `tintColor` / `renderAmt` load and save (`load.ts`,
`save.ts`). Tests: `drawn-nodes.test.ts`, `instance-tint.test.ts`.

## 2. Opening (activating) and closing an instance

The document's active-instance stack is **doc+0x98** (+0x10 count, +0x18 data): 0x180931a60 = top,
0x180931b80 = empty, 0x1809319f0 clear, **0x180931cc0 push** (no-op if present), **0x180931b90 pop**
(then selects the popped instance, 0x180890cb0(doc, inst, 1, 0)), 0x180932710 set path; all go through
**0x180931ee0** (apply a new stack: vf6 on removed entries, vf5 on added ones, then
**0x180887820(doc, oldTop, newTop)**: selection cleared (0x1808a2f10(sel, 0, 1, 0)), the world walked
with 0x180894b60 (visibility/selectable re-evaluation), **EventActiveInstanceChanged_t** posted
(0x18086f1e0) when the top changed). [D]

- **Activate** 0x18088dfa0(doc, iface) [D]: CanActivate; undo "Activate %s" (name "Instance") on the
  selection; CUndoManager_MarkElement(doc+0x98) — the stack is undoable; prefab: "Enter Prefab" in the
  prefab map's history; push.
- **0x18098f980(inst, 1)** [D]: if +0x55f already equals the request, return. With a target: deactivate
  every other instance referencing the same target (0x180861500), then 0x1809903b0: undo off, target
  vf 0x350(inst origin +0xa0, inst angles +0xac) — **the target moves onto the instance** (scales not
  touched); +0x55f/+0x560 = 1; posts an instance event; vf236(1).
- **Deactivate** 0x18088bc60 = **HammerEditorSession::ExitActiveEditScope 0x180143e00** (Ctrl+Backspace)
  [D]: if the stack is non-empty: undo "Deactivate %s", MarkElement(doc+0x98), doc+0x684++, pop,
  0x180881e10(doc), prefab: "Exit Prefab".
- **ToolSelection/ActivateObject** (LMouseDoubleClick) Cmd_ActivateObject 0x1803a6d50 [D]: hit test
  (flags 8, radius 1); **nothing hit → Deactivate**; else root = vf94(selection mode, Groups→Objects);
  OnActivate list (vf93); a workplane marker / saved camera are handled; otherwise
  **ActivateNode 0x180138b20**: needs IsEditable 0x180881d60; lattice control point → parent; mesh
  (vf39) → nothing; CMapDotaTileGrid → tool 25; vf230 null → ShowObjectProperties 0x1800ce7a0; else if
  the active tool is 0 → 0x180138c40 (CMapPrefab: file path / version control checks, "Map '%s' is
  currently opened by: %s") → Activate.
- **New nodes** [D]: 0x1808794d0(doc, node, parent 0) puts new nodes into the active instance's target
  (interface vf1), else the world. Port: `newNodeParentOf()` in the create paths the browser has: New
  Entity (`entities/create-entity.ts`), Paste (`edit/clipboard.ts`), Paste Special
  (`edit/paste-special.ts`), Insert Image Plane (`edit/objects.ts`) [shared, one-line edits]. There is no
  block / mesh creation tool in the browser yet. Also through 0x1808794d0 with parent 0 [D]: New Cordon
  (CCordonMgr::CreateCordon 0x180a6e0b0), Tie to Entity's new entity (0x180888dbc), Import (ConvertFile
  0x1815315b9); ported in `cordons/cordon-commands.ts`, `entities/tie-to-entity.ts`, `sessions/import-export.ts`.
- **Other open referrers of the same target** [D]: 0x18098f980(inst, 1) first runs 0x18098f980(other, 0)
  on every other referrer. In the editor this cannot be reached: only an editable node can be
  activated, i.e. one inside the open instance's target, and an instance of target T inside T is a cycle
  (CMapDoc_PasteNodes refuses it: "Cannot paste an instance inside of itself.", §2.1). Not ported.
- Work plane [D, WORKPLANE.md §6]: the session's EventActiveInstanceChanged_t handler 0x180138a20.

**Port** (`features/instances/active-instance.ts`, `stack-edit.ts`, `instance-commands.ts`): the stack
is kept on the instance nodes (`MapNode.instanceActive`, 1-based position, `types/document.ts`
[shared]) so the undo snapshot carries it. Activate = one `editNodes` group "Activate Instance": the
target subtree is moved onto the instance (origin + angles), the instance pushed, the selection cleared,
then `workplane/instance-lock.ts onActiveInstanceChanged(instance)`. Deactivate = "Deactivate
Instance": the target parked at the origin, the instance popped and selected, `onActiveInstanceChanged
(below | null, closed)`. Undo restores both (Hammer re-runs vf5/vf6 on the restored stack). Commands:
ToolSelection/ActivateObject (double-click: empty pick → close; instance with the Selection tool →
open; mesh → nothing; other nodes → Object Properties) and HammerEditorSession/ExitActiveEditScope
(`app/register-commands.ts` [shared]).

### 2.2 The instance path bar (CQHammerInstancePathToolbar) [D, 20261112]

- Place: the frame ctor 0x1801f1690 makes it (0x78 bytes, fixed height 28, hidden) and adds it to the frame's upper box
  layout (+0x40), which 0x181316dc0 fills with the "Layout:" bar (fixed height 22) and puts above the views. The Object
  Properties style "Map Properties" window owns a second one (0x1801f6e00, 0x1801f7b30).
- Filled by 0x1801cbbd0 from 0x180138510, which runs for EventActiveEditScopeChanged_t (0x180138ad0), a save, a reload,
  and in the frame after EventMapDocumentModified_t (0x180147d90 → 0x1801272c0 → AppRunFrame). Flags of this one: +0x70
  Local Workplane button on, +0x71 only-nodes-with-vf33 off, +0x72 show-with-an-empty-stack off.
- Empty scope stack: hidden. Else: a button for the map's file name (index -1), then per scope the arrow
  `instance_path_next.png` and a button (vf9 icon, vf8 text with flag 1, colour ButtonText = style colour 32). The last
  scope is no button: 0x1801cba20 draws `instance_path_prefab.png` (20 wide, whatever the scope's own icon) and the text
  in colour 47, then a 6 px gap, two separators, a 6 px gap and the " Local Workplane" button.
- Texts: "Instance %i" / "Deformer %i" of the node id (+0x300), "Prefab: %s" of the map's file name.
- A click: OnInstancePathButtonClicked → 0x180890e70(doc, i): scopes close (0x18088bc60, a record each) while more than
  i + 1 are open.
- A deformer last (0x1801cb2b0): a checkable button (checked = the deformer is selected, 0x1801cc650 on selection
  changes; a click selects it alone), "Enable Deformation" (0x1801cc4f0: SetShowDeformation 0x1809ddab0, then selects it)
  and for a lattice "Show Lattice Cage" (0x1801cc5c0 → 0x180a2e670, +0x5e0; the box reads 0x180a2e090). No Local
  Workplane button. +0x5e0 is 1 from the ctor and set again on close (vf6 0x180a29d50); while it is 0 and the lattice is
  open, vf2 0x180a28850 draws nothing and the control points are off (vf107 0x180a271b0, vf150 0x180a27230).
- Port: `instance-path.ts`, `components/InstancePathBar.tsx`, `deformers/components/DeformerPathTools.tsx`,
  `closeScopesAbove` (`scope-stack.ts`), `setShowCage` (`deformers/deformer-scope.ts`).

### 2.1 Pasting an instance inside of itself

[D, build 20261112, reached through tools/re/reva_call.py] CMapDoc_PasteFromClipboard 0x18088a9f3's callee
**CMapDoc_PasteNodes 0x18088ad30** (0x18088ad20 in 20261124; string xref 0x18088b0ff). Callers: Paste
(CMapDoc::Paste) and Paste Special (once per copy; with grouping every copy's parent is the one group made before the loop and added by 0x1808794d0,
TOOLBAR.md App. G §4).
- Parent = the caller's node, else the active instance's target (stack top 0x180931a60(doc+0x98), vf1), else the
  world (doc+0x88).
- For each clipboard root: if it IsA CMapInstance (vf 0x770 "CMapInstance", so CMapPrefab too), target =
  0x18098f1f0(node, 1) (+0x550, resolved from the handle +0x558 when null); when **0x1808667c0(parent, target)**
  is true the root is left out. Every other root is pasted (0x18085ff20 copies it).
- 0x1808667c0(node, target) (also CMapNode::AddChild's ancestor guard): walk node → parent (+0x198); at each node,
  if it has `target` attribute referrers (0x180864c00(node, 3)), recurse from each referrer first; then node ==
  target → true. Past the root → false. So a cycle through any chain of nested instances is caught.
- Pasted count < clipboard count → 0x18089c2e0("Cannot paste an instance inside of itself.", 3) (status line),
  and the paste goes on with what is left. The "Paste" undo record and the selection clear (0x1808a2f10) were
  already done by the caller, so a paste that leaves everything out still records "Paste".
- Only clipboard roots are checked: an instance inside a pasted group is not.
- Prefabs: a CMapPrefab's target is its map's world, one CMapFileManager::OpenReference per file, so prefabs of the
  same file share it and that world's referrers are every prefab of the file in every loaded map.

**Port** (`features/instances/paste-cycle.ts`, called by `edit/clipboard.ts` Paste and `edit/paste-special.ts` per
copy [shared]): instance targets by node id; prefab targets by file (`prefabKey`); an open prefab's edit root
stands for its map's world (the walk stops there and continues through the prefabs of that file); prefab maps
loaded but not open are walked in their own node lists (`prefab-maps.ts loadedPrefabMaps`). Tests:
`paste-cycle.test.ts`. Hammer's OpenReference also shares the file of an open session map, so a
prefab of the session's own map file targets that session's world: the port compares the account map's content path
(`maps/<name>.vmap`). A map outside the account has no content path in the browser, so no prefab can name it.

### 2.2 References of pasted and cloned nodes

[D, build 20261112] **0x1808686b0(root, clear, by node id, by referenceID)** walks a copied subtree and calls vf66
RemapReferences (0x210) on every node. The tables come from the cloner 0x18085ff20. Callers: the clipboard's copy
0x1809f1e10 and CloneObjects 0x18087cf50 (clear 0), CMapDoc_PasteNodes 0x18088ad30 (clear = the clipboard's source world
is not the destination's), collapse / bake 0x18087a230 and the tile mesh bakes (calls at 0x18087a0bc and 0x1802c914a) (clear 0).
- CMapNode 0x18084fbc0: each CMapNodeReference (+0x2d8: transform pin, shape list) whose referenceID was copied gets the
  copy's; others are left as they are, the clear flag is not read.
- CMapGameDataNode 0x18082a000: `node_id` keys (GDIV 0x1f, V_atoi, "%d"): the copy's nodeID, else -1 with clear (a
  missing key too); `node_id_list` keys (0x29, " " joined): copied ids replaced, others dropped with clear.
- CMapStaticOverlay 0x1808fc520: projectionTargets, others -1 with clear.
- CMapInstance has no override: its `target` handle is copied as it is (CopyFrom 0x18098a6f0). In one map a pasted
  instance keeps the original target, also when the target was copied with it.
- **Targets of another world [D 2026-12-23].** PasteNodes 0x18088ad30 makes one table for the whole paste and calls
  0x18087ec60 with it for every pasted root, before it adds any of them: an instance whose target sits in another world
  (another map, an open prefab's map, the clipboard's own) is pointed at a clone of it (0x18085ff20 with no reference
  tables), **one clone per target and paste**; the instances inside a clone do the same first. 0x1808794d0 adds each
  clone where new nodes go (the open instance's target, else the world). So the clones come before the pasted nodes, an
  inner one before the one it is in, and take the lower ids. (An earlier reading, one clone per pasted instance behind
  its root, was wrong: it followed 0x18098fc40, which runs when an instance enters a world and by then finds its target
  there.)
- 0x18098fc40 (vf71 0x18098c150) is what other ways into a world meet: it moves a target with fewer than two referrers
  (0x180864c00) and clones any other.
- The clipboard's world is new per copy (0x1809f1a40 drops the old one, 0x18092ae40 makes it in the file "hammerClipboard"),
  so 0x1808658a0 numbers the copied nodes from 2 on: the selected ones in selection order (0x180934200), each before its
  children. SetData's remap keeps an id that was not copied; the paste's remap then finds it among those numbers, if it is
  one of them, and the copy names that unrelated copied node (instead of the old node, or -1 in another map).

**Port**: `features/instances/remap-references.ts` (used by `instantiate`, bake, collapse, prefab enter / leave) and
`features/edit/foreign-targets.ts`; `Clipboard.source` is the source session. A source map that was closed or reloaded
gives no targets (the clone source is gone with its session); those of a prefab closed since the copy are kept in `Clipboard.left`. Tests: `features/edit/foreign-targets.test.ts`, `paste-references.test.ts`,
`paste-worlds.test.ts`. A prefab closed and opened again between copy and paste, also through another prefab of its file,
is the same world: the session gives its nodes other ids each time, and `features/edit/clipboard-worlds.ts` gives the
clipboard the new ones, so the pasted objects name the prefab's own nodes and nothing is cloned.

## 3. Editing scope (selectable flag)

[D] 0x180894ca0(mgr, node) per node after a visibility change:
`node+0x371 = visible && (activeCMapInstance(node) || (inActiveWorld && (top ? top.Contains(node, 0)
: !0x18085e960(node))))`; 0x180881d60 IsEditable is the same test without the visibility.
- 0x18085e960: node or an ancestor has `target` referrers (0x180864c00 counts referrers whose vf267 is
  0 / 1, cached at +0x388/+0x38c).
- 0x18085e9b0(node, inst, recurse): walk up; reaching inst's target → true; reaching another target →
  false, or (recurse 1) true if any of its referrers is contained; vf32 world → false.
- Hit tests skip nodes with +0x371 clear (SELECTION.md §3.2).

**Port** (`features/instances/instance-index.ts`, `scoped-pick.ts`; `ViewController.tsx` [shared]):
`editable()`; clicks skip out-of-scope hits and map copies to their instance; Groups-mode climbing
stops at the scope; box/lasso skip out-of-scope nodes. With no instance in the map nothing changes.

### 3.1 The instance's own properties [D]

CMapInstance::AddToolAttrs 0x18098e970 (after CMapNode::AddBaseToolAttrs): `tintColor` (Color, display
**"Tint Color"**, no group, sort priority 0; get/set vf195 / vf196, +0x564, set → vf236(1)) and `visexclude`
(bool, display **"Not a Vis Contributor"**, priority −1, description "If set, the contents of the prefab will
not be included in visibility calculations."; vf135 IsIncludedInVis = !+0x561). Help ids
`EmbeddedProperty.CMapInstance.<name>`, context `hammer_embedded_properties`. CMapPrefab inherits both.

**Port**: `features/instances/instance-properties.ts`, `components/InstanceProperties.tsx` (rows after the
Transform group, undo "Change: Tint Color" / "Change: Not a Vis Contributor", help pane text through
`INSTANCE_ATTRS`); `load.ts` / `save.ts` keep `tintColor` (white = no prop) and `visexclude`;
`viewport/view-filter.ts` Vis preview hides an excluded instance and what it draws.

## 4. Gray out objects outside the instance

[D] 0x18086d1a0(node, top): `node+0x374 = (top && !top.Contains(node, 1)) | (an ancestor's interface
contains it ... ) << 1`. SetupRenderLayers (TOOLBAR App. B §5): with a top (bVar6) and view render
mode > 2, layer **ActiveInstanceStencil** (ref 2, scene-object flag 0x200000, depth LESS_EQUAL) and the
overlay HammerEnabledOverlayLayer (white, a = trunc(0.18·255) = 45, stencil 2 GREATER stored) when
DrawInstanceOverlay (ToggleInstanceOverlay, +0xe9, default on).

**Port** (`features/instances/overlay-layers.ts`, `models/selection-outline.ts` [shared],
`SelectionOutlinePass.tsx` [shared], `Scene.tsx` [shared]): 3D views in Direct / Indirect / Direct + /
All Lighting / Tools Visualization / Asset Tag View; the contained nodes (real nodes and copies of
contained instances) go into a depth-tested stencil bit; white at 45/255 where the replayed stencil
value is below 2.

## 5. The overlay pass: stencil replay, prefab and highlight layers

Layer order in SetupRenderLayers 0x180173d60 [D]: PrefabSelectionStencilNoDepth (ref 4, flag 0x80000,
ALWAYS) → copy to B; SelectionStencilNoDepth (6, 0x100000) → R; PrefabSelectionStencil (3, depth) → A;
SelectionStencil (5, depth) → G; ActiveInstanceStencil (2); HighlightStencil (7, no scene-object flag,
tool-render layer token **0x1d001cd8**, depth ALWAYS). Overlays: PrefabOverlayLayer (EQUAL 3,
(255,64,45,46)), SelectionOverlayLayer (EQUAL 5, (255,183,45,46)), HighlightOverlayLayer (EQUAL 7,
SelectionAdd (64,255,64) at 46, always), instance overlay (2 GREATER). The draw order is the creation order
[D 2026-12-23, scenesystem 20261124]: every layer-creating view method (0x1801207b0, 0x180120db0, 0x180121070,
0x180121150, 0x180121220, 0x1801212b0) links the new layer at the tail of the view's list +0x3480 (0x180123800, before =
0xffff), and the view's submit 0x1800f6539 walks that list from its head +0x3490 along `next`, appending each layer's
command lists to the frame's one array (+0xe0 / +0xe8). SetupRenderLayers makes the stencils in the order above, the
overlays as Prefab, Selection, Highlight, ActiveInstance.

**Port**: the overlay pass draws stencil bits (1/2 selection, 4/8 prefab, 16 instance, 32 highlight),
copies them into two masks and replays the final stencil value in the composite shader, then tints by
that value as above; the ring shader is unchanged (its B/A ring = prefab).
- **Which stencil a node's objects go into** [D]: `0x18085f5a0(node, renderCtx, noSelection)` returns the
  scene-object flags a node draws with (CMapSmartProp::vf2 0x1809bbbb0 passes them to the render context,
  0x18141fdc0; tool renderables set them the same way, e.g. CToolLocator vf2 0x180336e30 draws with
  0x100000). With `sel` = node+0x1f0 != 0 (selected, unless noSelection), `edit` = node+0x371 (in scope),
  `path` = ctx+0x80 (a 3-byte record while drawn through an instance path; p[0], p[1], p[2]):
  ```
  inScope = path ? p[2] : edit;   prefabPath = path ? ((p[2] && node+0x385) || p[0]) : node+0x385
  scoped  = !(node+0x374 & 1) ? inScope : 0                    // not outside the active instance
  if (path ? p[1] : 0) || node+0x384:            0x100000      // SelectionStencil
  else if prefabPath:                            0x80000       // PrefabSelectionStencil
  else if !(sel && node+0x380 & 1):              scoped ? 0x200000 : 0   // ActiveInstanceStencil
  else if (!path || scoped) && !(node+0x374 & 2): 0x100000
  else:                                          0x80000
  | 0x1000000000 when node vf116 (IsStaticGeometry)
  ```
  So 0x80000 is "selected, but seen through a reference": a selected node drawn through a path that is
  not in scope, or a node inside a non-active reference owner (node+0x374 bit 1), or any node of a path
  through a selected instance (p[0]) / with node+0x385.
- **The path record** (0x1808a4610(pathObj, node, rec, activePath, …), pass 2026-12-02) [D]: ids at +0x10
  (0x1808a4290: each path instance's vf 0x890, then the node's nodeID +0x300); `p[2]` = the open instance's
  path is a prefix of this path; byte 3 = equal paths; byte 4 / 5 / 6 visible (cleared by an instance that is
  hidden: 0x18098f5c0 = +0x370 && +0x55c, +0x55d, +0x55e); +8 the path tint (§1.1); +0xc the outermost group
  colour; then per path instance: **p[0] = it is selected (+0x1f0) with +0x380 bit 0**, **p[1] = its +0x384**.
- **+0x380** is set by CObjectSelectionSet::vf94 0x180936db0 (selection changed: removed → 0, added → set
  +0xcc) and vf82 0x1809381a0 (sets +0xcc and re-applies it), which object tools call with 1 on activate and
  0 on deactivate (e.g. 0x1800cd4f0, 0x1803a9892): "drawn as selected by the active tool". **+0x384** is
  written only by Dota's tileinstanceset.cpp (0x180947f60) and **+0x385** by CToolPhysics (0x18035e5b0 / vf44);
  neither exists in CS2's browser editor. **node+0x374 bit 1** (0x18086d1a0): some ancestor's reference owner
  (vf230) is not active and contains the node, i.e. content of a closed instance / prefab, which the browser
  only has as copies.
- So: a selected instance or prefab node itself → SelectionStencil; **everything drawn through it →
  PrefabSelectionStencil**. Port: `overlay-layers.ts` (the earlier [I] "copies in the selection layer" was
  wrong and is fixed).
- **Highlight**: ported for smart props (SMART_PROPS_HAMMER.md §3.5: the draw description's +0xc puts a part's scene
  object on this layer, 0x181437b00 → g_pSceneSystem vf 0x450). Object-mode hover (CToolSelection::vf44
  0x1803a0270) calls node vf154 (0x4d0) / vf155 (0x4d8), which only CMapDeformerLattice / CMapSmartProp /
  CMapLatticeControlPointLocator implement. The token 0x1d001cd8 is the render-layer id that
  **toolscenenodes.dll** FUN_1804b5c40 (a tool-scene model node's draw, "detailObject" /
  "detailFadeStartSize") puts on its draws when its 5th argument (a highlight flag) is set
  (`local_1fc = 0x1d001cd8`); it is a constant, not a hashed string (no string in hammer, scenesystem,
  toolscenenodes or materialsystem2 hashes to it, nor to the overlay layer ids 0x0c90a1b8 / 0xa0e318a6 /
  0xb1829bde; only HammerEnabledOverlayLayer is a CUtlStringToken). Who passes the flag (a vtable call at
  toolscenenodes 0x180ae0360) was not traced; ordinary meshes and entities get no hover tint.

## 6. Creating, replacing, baking and collapsing

Commands (bindings.json): HammerEditorSession **CreateInstanceFromSelection** 0x180143e20 → CMapDoc
0x18087f830, **BakeSelectedInstances** 0x180143e50, **CollapseSelectedPrefabs** 0x180142280,
**CollapseAllPrefabs** 0x180142300; ToolSelection **ReplaceSelectionWithInstance** 0x1803a57d0; prefab
files: CreatePrefabFromSelection(Centered) 0x1801428d0, ConvertInstanceToPrefab 0x180142a00,
ReplaceInstanceWithPrefab 0x180142b30, EditSelectedPrefab 0x180142d50, OpenPrefabs 0x180142e20,
ReloadPrefabs 0x180142fa0, SavePrefabs 0x180143330, SaveActivePrefab (HammerApp 0x180125470),
TogglePrefabVisibility 0x180142cf0, ImportPrefab 0x180141ff0.

- Create [D]: messages "No objects are selected." / "The selection mode must be groups, objects, or
  meshes in order to create an instance" / "Cannot create an instance which only contains another single
  instance"; undo "Create instance from %d objects"; transform: one object → its origin and angles,
  several → the selection set's pivot (FUN_18089fc40 → set vf 0x238 = +0xc0: the placed pivot, else what
  FUN_1801e06e0 re-derives on a selection change when +0x78 is set (document sets): vf47 0x1809353d0 = one
  non-group object's origin, else vf48 0x1809350e0(set, 0) = **the first selected object's origin**, never a
  bounds centre) and the work plane's angles (FUN_180924bb0 = MatrixAngles(workPlane +0x24);
  CreateInstanceFromSelection 0x180143e20 passes the session's work plane doc+0xda8); no parking of the
  target; a CMapGroup in the world (the open prefab's world when one is open), a CMapInstance with the same
  transform targeting it added with parent 0 (the open instance's target); the selection moved into the
  group (vf57); the instance selected.
- Bake [D]: undo "Bake Instances", selection cleared; per selected instance 0x18087a230: hidden (+0x370
  clear) → deleted; else CMapInstance::vf268 0x18098a670 → 0x18098dfe0: CloneObjects (mode 4) of the target
  under the instance's parent, the clone moved to the instance's origin/angles (vf 0x350; scales unused),
  a non-group clone wrapped in a new CMapGroup, the clone's **CMapProxy** nodes deleted (0x180942480
  collects class CMapProxy with flags 8), the instance's own children moved into the clone; the instance
  deleted (vf 0x868 false); the results added to the selection (op 2). The target stays.
- ReplaceSelectionWithInstance [D]: the first selected object is selected alone (0x1801e15e0) and made
  into an instance (0x18087f830, angles from the tool 0x1800cf7b0); the instance is cloned (CloneObjects
  mode 4, same target) onto every other selected object's origin and angles (vf 0x88 / 0x90) and **each of
  those objects is deleted** (0x180880d70 → 0x18088efb0(doc, node, 3)); the instance and its clones are
  selected. One undo group (the create's).
- Collapse prefabs [D]: undo "Collapse Selected Prefabs" (0x18087b070 over the selected prefabs) / "Collapse
  All Prefabs" (0x18087aa30 over every prefab); each goes through 0x18087a230 → **CMapPrefab::vf268
  0x180990db0**: a CMapGroup at the prefab's origin / angles in its parent (its runtime source id +0x35c from
  the prefab, deformationMode 0); the entity name fixup (prefix: targetName; with fixupEntityNames
  "<targetName>_" when useTargetNameAsPrefix and a name, else "<targetName><nodeID>_" — the last entry of the
  id path +0x310, 0x180865760); FUN_18092e520 applies it to the prefab map's world with the world's names:
  CMapGameDataNode::vf157 0x1808296f0 (`_entname_fixup_prefix` for entity_name_fixup_persist classes; keys of
  GDIV 1/2/0x11/0x17 = target_destination, target_name_or_class, filterclass, pointentityclass; nested KV3
  strings) and CMapEntityIONode::ApplyNameFixup 0x180984ea0 (targetname, connection targets unless
  fromGlobalRelay, params naming a listed entity — which resets paramMap — and paramMap `value` strings);
  "fixupable" = not empty, not `! * ? @`, not an FGD class name; format "%s%s". Port:
  `prefab-name-fixup.ts` (+ test); the browser keeps no typed KV3 entity keys, so nested KV3 keys have nothing
  to fix.

**Port**: `features/instances/instance-build.ts` (pure, tested): create, replace, bake, collapse, with
the messages and undo texts; registered in `instance-commands.ts`. Collapse uses the loaded prefab map
(§7) and skips a prefab whose map is not loaded.

## 7. Prefabs

- [D] CMapPrefab : CMapInstance with `targetMapPath`, `loadIfNested`. LoadTargetMap (Step_LoadingPrefab
  0x18099a1f0, DOCUMENT.md §6): one shared CMapFileManager::OpenReference per file, `maps/error.vmap`
  fallback, deeper than one level only with loadIfNested. Drawn by the instance vf227 with the prefab
  map's world (at the origin) as the target.
- Opening a prefab [D]: 0x180138c40 checks the file (version control: "Map '%s' is currently opened by:
  %s"), then the same Activate 0x18088dfa0, with "Enter Prefab" / "Exit Prefab" recorded in the **prefab
  map's own undo history** (+0x240); edits go to that map (the stack's vf0x10 is the prefab map; the
  undo history is picked by walking the path for the second CMapPrefab with a loaded map, 0x18088bc60)
  and are saved by SaveActivePrefab / SavePrefabs.
- **Files on this install**: base CS2 ships **no prefab sources**. game/csgo/maps/prefabs holds 45
  compiled .vpk (skyboxes etc.); content/csgo/maps has 16 .vmap (editor scenes, zoos, templates), none
  with a CMapPrefab (train_zoo has the only CMapInstance nodes, 8). Prefab .vmap sources exist only in
  addon content (content/csgo_addons/<addon>/maps/...).
- **Port**: server route `GET /api/content?path=&addon=` (`web/server/src/api/routes/content.mjs`; off
  unless HAMMER_CONTENT_DIR names the install's `content` folder; HAMMER_ADDON = default addon; .vmap
  under maps/ only; search content/csgo_addons/<addon>, then content/csgo; `server/test/content.test.mjs`;
  `create-api.mjs`, `config.mjs` [shared]). Client `features/instances/prefab-maps.ts` loads each target
  map once and redraws the views; a prefab draws its map (its own instances resolved inside it) through
  its transform as copies owned by the prefab, also when the prefab sits inside an instance target;
  nested prefabs only with loadIfNested; a selected prefab and its copies use the prefab stencil. No
  error.vmap fallback (none in base content). The browser does not know a session's addon (files are
  opened by name), hence HAMMER_ADDON.
- **Prefab editing [ported; coordinator pass 2026-12-01].** Handlers [D]: EditSelectedPrefab 0x180142d50
  (exactly one selected node → 0x180138c40: version-control "Map '%s' is currently opened by: %s" check, not
  modelled, then the shared Activate 0x18088dfa0); ExitActiveEditScope 0x180143e00 (0x18088bc60 walks the
  instance path for the prefab whose map owns the undo history); SaveActivePrefab 0x180125470 (the active
  instance must be a CMapPrefab; its map is saved, status `Saved "<name>"`, else QApplication::beep);
  SavePrefabs 0x180143330 (the selected prefabs' maps).
  Port (`features/instances/prefab-content.ts`, `prefab-edit.ts`): instead of a second live document, Enter
  brings the prefab map's content into the session document under a hidden **edit root** (a CMapGroup child
  of the prefab, standing in for the prefab map's world), moved into world space by the prefab transform; the
  prefab gets `instanceActive` and `props.target` = the edit root, so the instance scope, gray-out and
  new-node rules (§2-4) apply unchanged (`targetOf` accepts an open CMapPrefab). The root's own `hidden` flag only keeps
  the browser from drawing the root: it is no hidden parent for the content (`viewport/view-filter.ts`, `selectable-nodes.ts`;
  until 2026-12-24 everything in an open prefab counted as hidden). The `force_hidden` / `editorOnly` of the prefab map's
  world element hide its content (0x180891cd0 climbs to that world): on the open prefab's root `props.worldHidden` / `editorOnly`,
  for a closed one `map-variables/prefab-values.ts` `visibleContent`. The session's undo / redo
  are swapped for the prefab's own history while it is open and restored on Exit (Hammer's per-map
  CMapDocHistory). Exit sends the root's subtree back through the inverse transform (`invertAffine`, the
  general 3×3 inverse, scales included); nodes not edited go back as the original objects, so an unedited
  prefab map saves byte-identically; new nodes get fresh ids at the map's top level. The session's own save
  drops the edit root's subtree and the prefab's `target` / `instanceActive` (`withoutPrefabEdits`).
  **A session's save and its modified state take in the prefab maps [D 2026-12-24, `prefab-save.ts`].** Session vf11
  0x180148b10 → 0x180886850(doc, 0): the map, or any map it references (0x18097ec40), is modified: so QueryClose asks.
  Save / Save As 0x1801363a0 → 0x180163990: the map, then its references (0x18097f510), through Hammer_SaveMapFiles,
  which skips what is not modified and fails when one file fails (then the session does not close). A session that
  closes with No lets go of its references, and their edits with them. File > Save Active Prefab is enabled while the
  active instance is a prefab (0x1801ced40, vf33). The titles' " *" (0x18149a810, 0x18148f380) ask the
  same vf11 (`prefab-modified.ts`). The autosave tick 0x181497950 (sessions whose doc +0x6a8 is set, vf16; cleared by vf 0x78
  after) makes the same save with bAuto: each modified map of them goes into its own `<name>NNN.vmap_autosave` (0x180163b80 →
  0x1814950c0) and stays modified; the port: one account slot per prefab map (`prefab-autosave.ts`).
  Saving goes through **PUT /api/content** (`web/server/src/api/routes/content.mjs`): off unless
  HAMMER_CONTENT_WRITE=1, signed in, `x-hammer-request`, same origin, DMX header checked; overwrites the file
  the search finds, `create=1` makes a missing one in the first search location (tests:
  `server/test/content.test.mjs`).
- **The other prefab commands [D handlers; ported, `prefab-commands.ts`]:**
  - CreatePrefabFromSelection(_Centered) 0x1801428d0: "No objects are selected." / "The selection mode must
    be groups, objects, or meshes in order to create a prefab" (status 4); save dialog 0x1801423c0(&path, 1);
    undo "Create prefab from selection"; 0x180880290: a CMapPrefab added where new nodes go
    (CMapDoc_CreatePrefabMapFromNodes 0x18087f610 → 0x1808794d0) on a new map file; origin (0,0,0) or, centred, the
    single node's origin / the centre of the selection's bounds (0x18089f310), floorf(x + 0.5) per axis; angles
    from the work plane (0x180924bb0). The content [D 2026-12-23; was [I]]: the selected nodes cloned into the
    prefab map's world (CloneObjects 0x18087cf50, flags 4), each transformed by the prefab's vf21 0x1809eb2a0 (the
    inverse of its origin / angles matrix, 0x180bfa9b0; Transform 0x1809eb800 with flags 0x41), so it keeps its
    place. The target of a cloned instance is copied along, once per target and unmoved (0x18087e550, reached because
    the prefab's world is not the document's), and joins the prefab's world with the first instance that names it
    (0x18098c050 → 0x18098fc40). The nodes take new nodeIDs as they are added, from 2, a node before its children and an
    instance's target between the two (0x1809292e0 → 0x1808658a0, 0x180925a91). The clones' references are remapped
    (0x1808686b0, clear 0, §2.2), those of the targets' copies are not. Port `prefab-create-content.ts`.
    **An instance inside a copied target [D 2026-12-23; was [I]].** It still names the session's node T2. 0x18098fc40, as it
    joins the prefab's world, counts the instances of a world whose `target` attribute is T2 (0x180864c00; not itself, vf70
    0x18098c0b0 cleared it; the clones 0x18087e550 still has in the session count): fewer than two → AddChild(T2), so **T2
    itself leaves the session's map**; two or more → a new clone per instance. The same goes for what is inside T2. The
    history does not record the move; an undo brings T2 back only when it adds T1 again (T1's inner instance joins the session
    and moves T2 there) or restores an older state of T2 (0x18152bb50). An instance that stays in the session (the copied
    target T1 lives on through another instance) goes on drawing T2 from the prefab's world (+0x550) and is saved with an
    external reference (0x180617e00: -2 and the GUID); the saved map no longer holds T2. This loses content in Hammer.
    **The port does not do that (user decision, 2026-12-24):** the prefab's map gets the same nodes and ids
    (`prefab-target-moves.ts`), and the session's map keeps its own T2; it goes only when its last instance does, and undo
    brings it back.
    The clones of 0x18087e550 also lose their referenceIDs in the session (0x1808658a0: the originals hold them), so pins
    and shape lists inside such a clone name nothing afterwards; those in a T2 that moved or was cloned straight in hold.
    The originals go through RemoveNode (0x18088efb0, flags 3), which also takes a group or brush entity
    it empties and the target of a last instance (`edit/remove-node.ts`); the prefab is selected and its map saved. 0x1801427d0 only asks whether to
    add the file to Perforce.
  - ConvertInstanceToPrefab 0x180142a00 ("The selection must be a single instance.", undo "Convert instance
    to prefab", 0x18087e1b0), ReplaceInstanceWithPrefab 0x180142b30 (open dialog, undo "Replace instance with
    prefab", the prefab at the instance transform, selected; both through 0x180890580: every instance of the target is
    replaced, not only the picked one, all the prefabs are selected, and the target goes with the last instance [D
    2026-12-23]. The referrers are listed over every loaded map (0x180861500), so prefabs of the file inside other loaded
    prefab maps and open sessions give way too, in one undo record (`prefab-replace.ts`) [D 2026-12-24]. Convert clones the target group itself and moves nothing: a closed target sits at the origin (above), and
    the clone hooks vf77 / vf76, AddChild 0x180925f70 and 0x1808686b0 write no transform [D, G26 audit]. The hooks do run:
    a single path entity's clone gets a new name (`clone-fixups.ts`)), ImportPrefab 0x180141ff0 ("Import Prefab",
    "Map file(*.vmap)", undo "Import Prefab", 0x180880210: a new CMapPrefab added where new nodes go, default
    transform), OpenPrefabs 0x180142e20 (each selected prefab's map opens as a session), ReloadPrefabs
    0x180142fa0 (asks "All prefabs referencing maps used by the selected prefabs will be reloaded from disk.
    Any unsaved changes will be lost. Are you sure?", then reloads), TogglePrefabVisibility 0x180142cf0
    (doc+0xac8 via 0x180891b40 → mask bit 0x40 → **CMapPrefab::vf107 0x180992f60 returns false when bit 0x40
    is set**, so the prefab and everything drawn through it is hidden; `viewport/view-filter.ts`
    `prefabsHidden`). AddPrefabsToVersionControl / CheckoutPrefabs (Perforce) post "Version control is not
    available in the browser editor".
  - **The file dialogs** [D, build 20261124]: ImportPrefab 0x180141ff0 beeps (QApplication::beep) without a
    document, opens QFileDialog::getOpenFileName("Import Prefab", start = session+0x1e0, the folder last
    imported from, else 0x181480da0's default, "Map file(*.vmap)"), beeps on cancel, stores the chosen folder
    (V_ExtractFilePath → session+0x1e0), then undo "Import Prefab" and 0x180880200 (alloc CMapPrefab, path
    setter 0x18099bfe0 → 0x18099c060 makes it relative to CONTENT and fixes slashes, Step_LoadingPrefab,
    0x1808794c0 adds it). 0x1801423c0(&path, save): save = getSaveFileName("Create Prefab Map", start
    `<maps dir>\prefabs`, "Map File (*.vmap)"), re-asked with "A new location must be selected in order to
    save the file." when 0x18147f8e0 refuses the name; open = getOpenFileName("Open Prefab Map", same filter).
  - **Browser form** [browser]: `features/instances/prefab-files.ts` + `prefab-pick.ts` +
    `components/prefab-file-dialog.tsx`. The browser user's files are the signed-in account's maps; an account
    map "door" is the content path `maps/door.vmap` (what Hammer writes for a map in the addon's maps folder,
    so a downloaded map plus its prefabs opens in Hammer). Reads and writes go to the account map of that
    name (case-insensitive, newest of equal names), else /api/content. The dialogs keep the Qt titles and
    filter, list the account's maps like a folder, and keep "File name:" (a bare name, or a content path
    such as maps/prefabs/door.vmap for the install's content tree). Open dialogs add "Browse Local File..."
    (uploaded into the account, asking before replacing a map of that name; kept for the browser session
    when signed out). Save asks before replacing. Not modelled: the remembered import folder (the account
    has no folders) and 0x18147f8e0's name check.
- **The save dialog refuses a file in use** (0x1801423c0 → 0x18097fa50: the file's reference count in CMapFileManager is above 0): "The file %s is currently in use and cannot be replaced, a different file name must be selected.", and it asks again. In use are the open sessions' maps and every prefab's target map, nested ones too. Port `instances/prefab-in-use.ts`; before 2026-12-24 the port wrote the prefab over the open map's file.
- Bug found and fixed on the way: `instance-copies.ts` read a missing `scales` prop as 0 (Number('') = 0),
  collapsing any node without that prop; now the default.

## 8. Not ported / open

- Version control (Perforce) checks of 0x180138c40 and AddPrefabsToVersionControl / CheckoutPrefabs: the
  browser has no version control; the commands say so.
- Highlight stencil producers (CToolSelection hover → node vf154 / vf155) belong to deformer lattices and
  smart props, which the browser does not model; not an instance feature.
- Checked visually 2026-12-02 in headless Edge (dev server with thumbsrv): three light_omni2 → Replace Objects
  With Instances → three lit pools at the instances; opening one instance and changing the shared light's
  colour temperature re-coloured all three; a red Tint Color on a mesh instance tints its copy.

## 9. Performance

The index (`instance-index.ts`) and the copies (`instance-copies.ts`) are cached per node array and,
after an editNodes change, carried over to the new array when no changed node is (or was) an instance or
a prefab, changed parent, or sits inside a target: `stores/editor/edit-trail.ts` [shared, new] records each
editNodes call (the array it replaced, the new array, the changed nodes; consecutive calls chain, so a
reader that skipped intermediate arrays still finds its base), `document-slice.ts` [shared] records it.
The carried-over index is the same object, patched with the changed nodes, so every cache keyed on it
(copies, active-instance contents, overlay layers) stays valid: a drag of an unrelated node costs
O(dragged nodes), and a map without instances or prefabs does no instance work per edit
(`incremental.test.ts`). A change that touches instances (or `edit()`, undo, a session switch) rebuilds
in one pass (~6.5 ms on train_zoo, 12 486 nodes).
