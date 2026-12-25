# Document model, .vmap format, serialization, undo, prefabs, clipboard

Build: hammer.dll 20261124 (see `docs/REVERSING.md`). Names are in `tools/re/names/manual_document.json`.
Tags: **[D]** decompile-verified in this build, **[F]** measured on real .vmap files, **[I]** inferred
(call shape or usage, not read line by line), **[RC]** cross-checked against resourcecompiler.dll (which
statically links the same mapdoclib; sibling repo `source2-compiler`, names in its `docs/ADDRESSES.md`).

The file corpus: 393 .vmap under `content/csgo*` (330 binary, 61 keyvalues2 text; 346 are `format vmap 40`,
4 are 37, 41 are 35). Every binary file parses with the reader in section 3; the per-type schema in
section 2 comes from all 391 files.

## 1. Class hierarchy and the CMapNode vtable

Every map object is a datamodel element: `CDmElement -> CMapAtom -> CMapPoint -> CMapNode -> ...`
(with interfaces `IUndoable, IToolRenderCallbacks, IHitTestable, ITransformable, IMapNodeToolAttrRoot,
IToolAttr_Table, IToolAttrNotifyRoot, IRaytraceEnvironmentOwner` as secondary vtables).
`CMapNode -> CMapEntityIONode -> CMapGameDataNode -> CMapEntity -> CMapPath/CMapPathNode/...`;
`CMapWorld : CMapGameDataNode`; `CMapInstance : CMapEntityIONode`; `CMapPrefab : CMapInstance`;
`CMapGroup, CMapMesh (via CMapMeshBase)` directly on CMapNode. `CMapRootElement`, `CMapSelectionSet`,
`CVisibilityMgr`, `CMapVariableSet` are plain `CDmElement`s. `CMapDoc` is NOT an element (bases
`IMapFileReference, IUndoDoc, IUndoListener`, vtable `181767188`).

vtables: CMapAtom `18175b150` (17), CMapPoint `18175b1e0` (28), CMapNode `18175b2c8` (252), CMapGroup
`18178e4a8`, CMapEntity `18175bd00` (274), CMapWorld `181775920` (273), CMapInstance `18177cf50` (276),
CMapPrefab `18177e800` (276), CMapMesh `18176e8e0` (263), CMapRootElement `181767058`.

Shared stubs (read as bytes): `18009db60` = `return false`, `180089680` = `return true`,
`180070e00` = `return 0`, `18009db80` = `return -1`, `180070df0` = `ret` (empty). Note the merged name list
labels `180070df0` `CHammerEditorSession::Cmd_ActivateViewUnderCursor_etc`; it is a folded empty function.

### CMapNode slot map (primary vtable 18175b2c8)

All 252 slots, one row each. Built from a cross-class slot matrix (every one of the 87 RTTI classes that
derive from CMapNode, slot by slot: `tools/re` PE dump + capstone, then the CMapNode body and up to two
override bodies decompiled through ReVa 8081). "overridden by" counts the classes whose slot differs from
CMapNode's (C prefix and `CMap` dropped, `SA` = CSteamAudio). Slots 0-14 are CDmElement's (CDmElement has
15 slots), 15-16 CMapAtom's, 17-27 CMapPoint's, 28-251 CMapNode's. Tags as above; **[RC]** = the same slot
offset documented in resourcecompiler (source2-compiler `docs/ADDRESSES.md` / `GROUND_TRUTH.md`, whose CMapNode
vtable has the same layout: its vf216 at 0x6c0, vf66 at 0x210, vf107 at 0x358 match the bodies here). A name
tagged [I] describes what the bodies do; no caller pins the exact intent. Helper calls go through the helper
list at +0x180/+0x188 (`CBaseHelper` vtable 18175f148, 70 slots; e.g. helper vf39/40/41 are CEditBoxHelper's
box-edit hooks, vf37/38 CParticleRopeHelper's snapshot hooks).

The 10 slots that are an empty stub in all 87 classes: 0-3, 7, 12, 13 (CDmElement hooks only Dme operator
classes fill), 24 (CMapPoint), 64, 104 (CMapNode). They are kept as rows below.

| slot | off | CMapNode impl | name | overridden by | evidence |
|---|---|---|---|---|---|
| 0 | 0x0 | ret (empty) | OnAttributeChanged(attr) | no override (all 87) | [D 20261112, G26] CDmAttribute::OnChanged 0x1805ea180 calls it on the attribute's owner when the attribute has flag bit 9 and 0x1805c6220(owner) holds; reached after every SetValue (0x1805cea20: undo element, write, OnChanged) and after the array edits. Empty in all 87 map classes; CDmeChannel / CDmeExpressionOperator override it |
| 1 | 0x8 | ret (empty) | OnAttributeArrayElementAdded(attr, first, last) | no override (all 87) | [D 20261112, G26] (was "PreAttributeChanged") called after an array insert, before vf0: 0x1805e5510 with (attr, first, first + count - 1), and 0x1805e9f50 / 0x1805e9fc0 under the same two tests as vf0. The slot called before a change is the next one. Empty in all map classes |
| 2 | 0x10 | ret (empty) | OnAttributeArrayElementsBeingRemoved(attr, first, last) | no override (all 87) | [D 20261112, G26] (was "...Added") called while the elements are still in the array: 0x1805dbb72 calls 0x1805ea070, then writes (0x1805ea370), then vf1 through 0x1805e9f50, then vf0; the element-array form 0x1805ea0e0 calls it, then drops the references first..last through 0x1805c0f10. Same two tests as vf0. Empty in all map classes |
| 3 | 0x18 | ret (empty) | Resolve() | no override (all 87) | [D 20261112, G26] (was "...Removed") CDmElementFramework 0x1806197d0 walks its list of dirty elements (+0x80 / +0x88): vf3, then 0x1805c8440 (clears the dirty flags); 0x1805c7800 (the end of an element's unserialize) calls vf6, then vf3. Empty in all map classes |
| 4 | 0x20 | 18080d8d0 | IsA(CUtlSymbol) | per-class (87 impls) | [D] compares 4 type symbols; per class (Group 1809eb820, World 180925960, Instance 18098a260, Prefab 1809906f0, Mesh 1808fb9f0) |
| 5 | 0x28 | 18080d910 | GetInheritanceDepth(sym) | per-class (87 impls) | [D] 0..3, else -1 |
| 6 | 0x30 | 180851db0 | OnElementUnserialized | 7 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, WeightedGroup +1 | [D] base thunk 180869370 rebuilds the children list keeping only same-file CMapNode children (+0x58 file id); CMapWeightedGroup converts an old int 'selectionWeight' to float; CVisibilityMgr re-validates nodes/hiddenFlags |
| 7 | 0x38 | ret (empty) | Called on an element as it enters a serializer's element list | no override (all 87) | [D 20261112, G26] (was "Resolve", which is vf3) 0x180615960 (from CDmSerializerBinary::vf5 0x180614b40) and 0x18061a710 (the same walk of CDmSerializerKeyValues2: its slot 5 0x1806112e0 → 0x18061a700) put the element in their dictionary, call vf7, and only then read its attributes and recurse into the elements they hold. So it is the hook before an element is written. Empty in all map classes |
| 8 | 0x40 | 18080da20 (`mov eax, 0x498`) | GetAllocSize | per-class (53 impls) | [D] 0x498 for CMapNode (also slot 30); 53 distinct sizes |
| 9 | 0x48 | 18080d340 | deleting destructor | per-class (81 impls) | [D] frees 0x498 for CMapNode |
| 10 | 0x50 | 18080d960 | OnConstruction | per-class (61 impls) | [D] attribute registration, base classes first |
| 11 | 0x58 | 18080d990 | OnDestruction | 70 cls: Box, Cordon, Deformer, DotaTileGrid, GroupProxy, Proxy +64 | [D] |
| 12 | 0x60 | ret (empty) | OnRestoredByUndo | no override (all 87) | [D/I] CDmElement slot; called last by CUndoCreateElement::Redo / CUndoDestroyElement::Undo (1805c1570, vtbl 1816c5598/5620); empty in all map classes |
| 13 | 0x68 | ret (empty) | OnRemovedByUndo | no override (all 87) | [D/I] CDmElement slot; called by CUndoCreateElement::Undo / CUndoDestroyElement::Redo (1805c1600); empty in all map classes |
| 14 | 0x70 | ret (empty) | OnBeingDestroyed (pre-unload hook) | 2 cls: Prefab, TileObject | [D 2026-12-24] the last step of a CDmElement's destruction: vf11's leaf 0x1805c9320 jumps to it, called by CDataModel's element removal 0x1805bc1b0, so when an element is really destroyed, not on a delete with undo. CMapPrefab/CMapTileObject 0x1809926a0: if a target map is loaded (+0x5c8) CMapFileManager::CloseReference(prefab+0x568) (0x180980110: drops the reference record, unloads the file at refcount 0) |
| 15 | 0x78 | ret (empty) | Name of the first entity_properties attribute (CMapAtom) | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D 20261112, G26] first CMapAtom slot. (was "GetEntityPropertiesName") CMapEntity family 0x180894f80: 0x180837230(0x180836850()) = the string at +0x20 (the name) of the entity_properties element's **first attribute** (0x1805c78f0: element +0x48; "ELEM_NAME__ENT_ATTR_TYPES" is skipped), "" without one; empty elsewhere. Reader: 0x180ad5010 / 0x180ad5070, a record of a selection set's data tree: the string goes to its +0xa8, the children (+0xc8 / +0xd0) follow, then the element of its handle (+0x100) is destroyed (`g_pDataModel` vf 0xa0) |
| 16 | 0x80 | 180851500 | OnTransformChanged(reason) | 19 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +13 | [D 20261112, G26] body 0x180851510: reason != 1: vf236(1) and the document's 0x180887380(node); reason 0 or 3 also 0x180b45d30(+0x1a0) and vf237(1); always 0x1808670d0(node, reason == 2) (bounds), vf235, the parent's vf100(node, reason), 0x180867640. Callers: SetOrigin 0x180851660, SetAngles 0x1808516e0, SetScales 0x180851760, 0x1809eb780 / 0x1809eb800 and 0x1809eb700 (after vf26) with 3; slot 1 of the interface at +0xe0 (0x180850bc0, the end of a transform scope, after the same slot of every child; 0x180850c70 is its tail) with 3; RemoveChild 0x18084f80f with 2, only when it notifies; the undo 0x180856220, SetHeldByUndoHistory 0x1808507c0 and the key setters with 0; the mesh data edits 0x1809b9e60 with 5. For reason 1 the body has its own branch; no call passes it: the only +0x80 call with 1 is runtime-library code, 0x18164c073 (the document's 0x180887bd0 runs the bounds pass 0x180860170 itself) |
| 17 | 0x88 | 180851650 | SetOrigin | 60 cls: ChoreoAnchorLocator, Deformer, DeformerLattice, DeformerPath, DeformerSimple, GameDataNodeLocator +54 | [D] |
| 18 | 0x90 | 1808516d0 | SetAngles | 60 cls: ChoreoAnchorLocator, Deformer, DeformerLattice, DeformerPath, DeformerSimple, GameDataNodeLocator +54 | [D][RC 180f77090] |
| 19 | 0x98 | 180851750 | SetScales | 44 cls: ChoreoAnchorLocator, Deformer, DeformerLattice, DeformerPath, DeformerSimple, GameDataNodeLocator +38 | [D] |
| 20 | 0xa0 | 1809eb270 | GetLocalTransform(matrix3x4) | 15 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +9 | [D] CMapPoint |
| 21 | 0xa8 | 1809eb290 | GetLocalTransform variants | 15 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +9 | [D] CMapPoint (with scale when vf27) |
| 22 | 0xb0 | 1809eb2c0 | (transform variant) | 15 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +9 | [D] |
| 23 | 0xb8 | 1809eb310 | (transform variant) | 15 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +9 | [D] |
| 24 | 0xc0 | ret (empty) | (CMapPoint hook) | no override (all 87) | [D] empty in all 87 classes; no override |
| 25 | 0xc8 | 180856ba0 | Transform(matrix, flags) | 66 cls: ChoreoAnchorLocator, Deformer, DeformerLattice, DeformerPath, DeformerSimple, GameDataNodeLocator +60 | [D 20261112, G26] vf26 0x180856de0 calls it with the record's matrix (record +4..+0x33, last row 0 0 0 1) and the record's flags (+0x108) \| 0x100: flag 0x100 = do not go into the children (the caller does). Also CMapEntity::vf26 and CMapInstance (0x18098b360) |
| 26 | 0xd0 | 180856dd0 | Transform by a transform record, with the children | 38 cls: ChoreoAnchorLocator, Deformer, DeformerLattice, DeformerPath, DeformerSimple, GameDataNodeLocator +32 | [D 20261112, G26] base 0x180856de0: vf25(matrix, flags \| 0x100) on itself, then vf26 on each child. 0x1809eb700 is what a transform operation calls: vf26(record), then vf16(3). CMapEntity 0x1808960cc rebuilds the matrix from the record's rotation / pivot fields per flag (0x10, 0x40, 8) |
| 27 | 0xd8 | ret true | UsesScale | 5 cls: CImagePlaneNode, Box, Cordon, SmartProp, Terrain | [D] CMapPoint vf23 tests it before applying scales; false for CMapBox/CMapCordon/CMapTerrain/CImagePlaneNode/CMapSmartProp |
| 28 | 0xe0 | 180810370 | GetEmbeddedPropertyTable | 64 cls: Group, SpawnGroup, TileMeshGroup, Instance, PrefabSubInstance, ProxyInstance +58 | [D 2026-12-24] returns the class's static `CDefaultToolAttrTableForStruct<class>` (CMapNode 0x1821dec68); nothing in the 14 tool dlls calls it on a map node (I_CLOSED_G26_DOC.md "Recheck") |
| 29 | 0xe8 | 180810380 | RegisterEmbeddedProperties | 63 cls: Group, SpawnGroup, TileMeshGroup, Instance, PrefabSubInstance, ProxyInstance +57 | [D] -> 180861b20 |
| 30 | 0xf0 | 18080da20 (`mov eax, 0x498`) | GetAllocSize (second) | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D] same body as vf8 (0x498); only the CMapEntity family overrides (0x1858 = its vf8), other classes keep 0x498 |
| 31 | 0xf8 | 18084f500 | SetName | no override (all 87) | [D] |
| 32 | 0x100 | ret false | IsWorld | 1 cls: World | [D] true only in CMapWorld |
| 33 | 0x108 | ret false | IsPrefab | 2 cls: Prefab, TileObject | [D] true only in CMapPrefab (and CMapTileObject) |
| 34 | 0x110 | ret false | IsInstance | 5 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject | [D] true in CMapInstance and its subclasses |
| 35 | 0x118 | ret false | IsGroup | 6 cls: Group, SpawnGroup, TileMeshGroup, TileSet, WeightedGroup, WorldLayer | [D] true in CMapGroup and its subclasses |
| 36 | 0x120 | ret false | IsPath | 2 cls: Cable, Path | [D] true only CMapPath, CMapCable |
| 37 | 0x128 | ret false | IsPathNode | 1 cls: PathNode | [D] true only CMapPathNode |
| 38 | 0x130 | ret 0 | GetMapMesh (mesh or null) | 3 cls: Mesh, StaticOverlay, TileMesh | [D/RC] returns this for CMapMesh/CMapStaticOverlay/CMapTileMesh, else 0; [RC 'a mesh's vf 0x130 returns this'] |
| 39 | 0x138 | ret 0 | GetMapMesh (second accessor) | 3 cls: Mesh, StaticOverlay, TileMesh | [D/RC] same overriders as vf38; [RC ladder search 'a mesh (vfn 0x138)'] |
| 40 | 0x140 | 18084f620 | GetEntityLumpName(CUtlString*) -> bool | 11 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +5 | [D] base clears, false; CMapGameDataNode uses the class's create_entity_template_lumps; CMapSpawnGroup 'map_sg_%s'; CMapWorldLayer 'world_layer_%s' |
| 41 | 0x148 | 18084f620 | GetWorldLayerLumpName(CUtlString*) -> bool | 1 cls: WorldLayer | [D] base clears, false; only CMapWorldLayer ('world_layer_%s') |
| 42 | 0x150 | ret false | IsHiddenByLayerFilter | 1 cls: WorldLayer | [D] base false; CMapWorldLayer returns byte +0x4a0; CMapNode::vf107 hides it under filter bit 9 |
| 43 | 0x158 | ret true | HasContent | 13 cls: Group, SpawnGroup, TileSet, WeightedGroup, WorldLayer, Mesh +7 | [D] base true; groups: children > 0; meshes: vertex/face/+0x38e0 counts > 0; instances: target resolvable and in the same world |
| 44 | 0x160 | ret true | CanLassoSelect | 16 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, Mesh, MeshBase +10 | [D] base true; CMapEntity false for classes with 'no_lasso_select'; mesh/path variants test content |
| 45 | 0x168 | ret true | flag45: false for point-entity-like nodes | 6 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, PathNode, SmartProp | [D 2026-12-22] base true; false for entity-like nodes (Entity, NavLink, ChoreoAnchor, ManifestInstance, PathNode) and SmartProp; read by the lasso test 0x18015e160 (true: a node with shown children passes when all of them do) |
| 46 | 0x170 | ret true | IsUserDeletable | 10 cls: ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, NavLinkLocator, PrefabVariableLocator, ProceduralLocator +4 | [D 2026-12-22] base true; read by the delete 0x1808a0570: a selected node with it false, or targeted by instances (0x180866bc0), stays. False: ChoreoAnchor, GameDataNode, LatticeControlPoint, NavLink, PrefabVariable, Procedural and SmartProp locators, SteamAudioData, imported probe (box) nodes |
| 47 | 0x178 | ret true | IsCloneable | 10 cls: ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, NavLinkLocator, PrefabVariableLocator, ProceduralLocator +4 | [D 2026-12-22] same overriders / values as vf46; read by CToolSelection's gizmo listener 0x1803a7430 (Shift+drag clones only such nodes; none: no clone) and CMapDoc_PasteFromClipboard 0x18088a7e0 (roots with it false are left out; none left: "Clipboard does not contain any objects that can be pasted into the map.") |
| 48 | 0x180 | ret false | IsProceduralLocator | 7 cls: ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, NavLinkLocator, PrefabVariableLocator, ProceduralLocator +1 | [D] true only for the CMapProceduralLocator family |
| 49 | 0x188 | ret false | IsGeneratedNode | 4 cls: ProxyInstance, TileObject, SAImportedProbeBoxNode, SAImportedProbeNode | [D 20261112, G26] true for CMapProxyInstance, CMapTileObject and the two SteamAudio imported probe nodes: nodes made by their parent. Read by four tree walks: 0x18085fce0 (count), 0x180860300 (collect) and 0x180860620 leave such a node out with their flag 0x10; 0x18085ff20 (the children MapNode_Clone copies) always does |
| 50 | 0x190 | ret true | IsShownInOutliner | 3 cls: LatticeControlPointLocator, ProxyInstance, TileObject | [D 20261112, G26] (was "IsSerializedToFile") the outliner's row filter CQOutlinerSortFilterProxyModel::filterAcceptsRow 0x18022ccc0 → 0x18022cff0 (0x18022d010) refuses a node with vf50 false, a prefab's own world (0x18092e0d0) and a node under an instance's target that is not in the active instance stack (0x18085e960 / 0x18085e9b0); then the text and visibility filters, with a row kept for any accepted child. 0x180233070 (visibility listener: font, icon) only updates rows that exist. False: LatticeControlPointLocator, ProxyInstance, TileObject. What is written to the file is decided by vf51, not by this |
| 51 | 0x198 | ret true | IsSavedAsChild; also the base of IsSelectable | 12 cls: GameDataNodeLocator, LatticeControlPointLocator, PrefabVariableLocator, ProceduralLocator, SmartPropLocator, VisCluster +6 | [D 20261112, G26] (was "IsSelectableInViews") two uses. (1) Saving: CMapNode::vf125 PreSave 0x180851dd0 copies the children to +0x288, empties the children array and puts back only the children with vf51 true and the parent's file id (+0x58), calling vf125 on each; vf126 restores the array. CVisibilityMgr::vf125 0x180b74770 filters its nodes the same way. (2) vf117 / vf118 (selectable) return it unless overridden. False: VisData, VisCluster, the procedural locators, LatticeControlPointLocator, CSteamAudioData and the two imported SteamAudio probe nodes; CMapProxyInstance asks its source (0x180aa10f0), CMapTileObject 0x180b418f0 = !+0x5f8. The smart prop keeps the base's true and has no vf125 of its own, so its locators are not written. Port: `lib/vmap/saved-children.ts` |
| 52 | 0x1a0 | ret true | KeptOnPrefabCollapse | 6 cls: NavData, SAData, SAImportedProbeBoxNode, SAImportedProbeNode, Prefab, TileObject | [D] CMapPrefab::vf268 collapse (0x180990da0) remaps every copied node whose vf52 is true and sets the rest aside: NavData and the SteamAudio data nodes are dropped, a nested CMapPrefab only when loadIfNested (+0x582) is set |
| 53 | 0x1a8 | ret true | IsInTransformationBaseline | 15 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +9 | [D 20261112, G26] (was "SupportsTransformPin") slot 2 of the interface at +0xe0 (0x180850db0) makes a CMapNodeTransformationBaseline (0x20 bytes) and fills it with 0x180869ce0: for a node with vf53 true, a new node of its class (vf121 token), CopyFrom(node, 4), the pair (node, copy) appended, then the same for each child. Slot 3 of that interface (0x180850e10) copies the state back: each tick of a drag starts from the baseline. A node with vf53 false is left out together with what is under it: the terrain element classes |
| 54 | 0x1b0 | ret (empty) | GetGroupContents(out) | 11 cls: Deformer, DeformerPath, DeformerSimple, Group, SpawnGroup, Tile +5 | [D 20261112, G26] (was "GetChildLatticeBounds") the group family and CMapDeformer: 0x180863f50 = every child node; CMapDeformerLattice 0x180a28c70: every child except its CMapLatticeControlPointLocators. CMapDeformerLattice::vf55 0x180a28ea0 (IsEmptyDeformTarget) calls it and tests count == 0. Second caller: ungroup (0x180889e20 → 0x18087bbd0, call at 0x18087bd01), which moves these nodes out of the group. Base empty |
| 55 | 0x1b8 | ret false | IsEmptyDeformTarget | 11 cls: Deformer, DeformerPath, DeformerSimple, Group, SpawnGroup, Tile +5 | [D] base false; deformer/group family: children == 0 |
| 56 | 0x1c0 | ret false | HasParentableEntity | 1 cls: SmartProp | [D 2026-12-22; was "HasSmartPropChoices"] base false; CMapSmartProp 0x1809bde60: some instance (+0x720) holds a part 0x1809e4440 that makes an entity (0x1813abbd0) of a class that is not solid (0x1806a6e60) and has a `parentname` variable of type 1. No reader: of the 73 calls through slot 0x1c0 in hammer.dll that use the result, none is on a map node (source control, Qt windows), so nothing to port |
| 57 | 0x1c8 | 18084f640 | AddChild(child) | 14 cls: Group, SpawnGroup, Tile, TileMeshGroup, TileSet, WeightedGroup +8 | [D][RC: CMapInstance_Collapse adds the copy through vf 0x1c8] |
| 58 | 0x1d0 | 18084f750 | RemoveChild(child, notify) | 8 cls: Group, SpawnGroup, Tile, TileMeshGroup, TileSet, WeightedGroup +2 | [D] |
| 59 | 0x1d8 | ret false | CanHaveChildren | 24 cls: Deformer, DeformerLattice, DeformerPath, DeformerSimple, Group, Instance +18 | [D] base false; true for groups/deformers/instances/meshes; entity: GD class with child slots (+0x1790/+0x17a8/+0x17c0) |
| 60 | 0x1e0 | 18084f840 | CanReparentTo(newParent) | 9 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +3 | [D] the outliner drop handler 0x18022c3e0 checks it before re-parenting under undo; CMapGameDataNode::vf60 asks the new parent's vf61 child by child |
| 61 | 0x1e8 | ret true | CanAcceptChild(child) | 9 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +3 | [D] called on the new parent by CMapGameDataNode::vf60 (0x18082ad1f) for each child; base true; entities false; CMapDeformerLattice refuses CMapLatticeControlPointLocator |
| 62 | 0x1f0 | ret -1 | GetChildInsertIndex(child) | 2 cls: Cable, Path | [D] base -1; CMapPath/CMapCable compute the index for a path node child |
| 63 | 0x1f8 | 18084f8d0 | SetParent | 30 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +24 | [D] |
| 64 | 0x200 | ret (empty) | (empty hook) | no override (all 87) | [D] empty in all 87 classes |
| 65 | 0x208 | 18084fb00 | RenameReferences(oldName, newName) | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D 2026-12-24] (was "BroadcastKeyValue") the base passes it to the CMapNode children; CMapEntity 0x180894fa0 rewrites its values and connections. Callers: the paste's name fixup 0x18088f670 and the naming of a new block 0x1808821c0 |
| 66 | 0x210 | 18084fbb0 | RemapReferences(remap) | 12 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +6 | [D/RC] each node reference (+0x2d8) whose id the remap table holds gets the new referenceID; RC CMapNode_RemapReferences vf 0x210 |
| 67 | 0x218 | ret false | IsTile | 1 cls: Tile | [D] true only CMapTile |
| 68 | 0x220 | ret (empty) | SetTileFlag(bool) | 1 cls: Tile | [D] CMapTile: +0x6a9 then vf236(1) |
| 69 | 0x228 | 18084fd40 | OnAddedToWorld(world) | 37 cls: TerrainElement, TerrainFeature, TerrainGrass, TerrainGroup, TerrainGroupBase, TerrainGroupInputs +31 | [D 20261112, G26] CMapWorld's 0x1809292e0(world, node) (callers: AddChild 0x18084f68c, 0x18092e313): when the node's parent world is this one, it enters the world's registries and vf69(world) is called, then the same for each child; a nested world only gets vf69. CMapPrefab::vf71 0x180992390 calls it for the target's world it has just attached |
| 70 | 0x230 | 18084fec0 | OnRemovedFromWorld(world) | 24 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, Path, PathNode +18 | [D 20261112, G26] the inverse, 0x18092f420(world, node) (from RemoveChild 0x18084f760): the children first, then the world's registries (visibility 0x180b76280, selection sets 0x180a24f30), last vf70(world) |
| 71 | 0x238 | 18084ffb0 | OnAddedToDocument(doc) | 50 cls: CManifestInstance, ChoreoAnchor, DeformerLattice, Entity, EntityIONode, GameDataNode +44 | [D] CMapDoc_AttachLoadedNodes 0x18088c520 adds the node to doc +0x160, calls vf71(doc), then doc+0x730 and 180894c90; base attaches the scene objects (+0x220) |
| 72 | 0x240 | 1808500b0 | OnRemovedFromDocument(doc) | 29 cls: ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, Locator, MeshLocator, NavLinkLocator +23 | [D] CMapDoc_DetachNode 0x180887ee0 removes it from doc +0x160, calls vf72(doc), then the selection manager and doc+0x730; base detaches scene objects (+0x220) |
| 73 | 0x248 | ret (empty) | OnDocumentLoaded(doc) | 20 cls: CManifestInstance, ChoreoAnchor, Entity, EntityIONode, GameDataNode, Instance +14 | [D 20261112, G26] (was "OnAttachedToDocument (post)") 0x1808869a0: with undo off, vf73(doc) on every node of the document's list +0x598 / +0x5a0, with load progress stage 0xb, then the list is emptied. Called at the end of CMapDoc_AttachLoadedNodes 0x18088c530 (0x18088c852), after every node had vf71, and by a second load path (0x18088d107). The entity classes link their connections, proxies find their sources |
| 74 | 0x250 | ret 0 | OnUpdate() -> bits | 4 cls: Cable, Path, Terrain, SAImportedProbeBoxNode | [D 20261112, G26] (was "OnPostLoadUpdate"; no argument is passed) 0x180880f30 calls it on every node in the document's hash +0x5b0: bit 0 = finished, the node leaves the hash; bit 1 = something changed, the function returns true and the document updates bounds and visibility again. Called each document update while the document's +0x698 is 0 (0x180883e70) and once at the end of the load (0x18088ca55). Path and cable 0x18080fac0 return 1, the probe box 0x180a15c40 0, the terrain 0x180ade8d0 2 |
| 75 | 0x258 | ret true | IsClonedByCloneObjects | 5 cls: DotaTileGrid, TileGrid, SAData, SAImportedProbeBoxNode, SAImportedProbeNode | [D 20261112, G26] (was "CanBeInstanceTarget") CMapDoc_CloneObjects 0x18087cf50 starts by keeping only the listed nodes with vf75 true (0x18087d012). False: TileGrid, DotaTileGrid and the SteamAudio data / imported probe nodes. With flag 1 the copies then become the selection (0x1808a3060 clears it first), so a list with none left empties it. Port: `features/edit/clone-sources.ts` |
| 76 | 0x260 | 1808500e0 | CloneFixupPass2(clone, clones, ctx) (receiver = the source, ENTITIES.md §13.3) | 14 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +8 | [D] CMapDoc_CloneObjects 0x18087cf40 ('CloneObjects' undo bracket) calls it after the copies exist; base recurses child by child with the old->new node map; entity re-targets path_corner/path_track/info_blob_spit_path |
| 77 | 0x268 | 1808502d0 | CloneFixupPass1(clone, parent, &ctx) (receiver = the source, ENTITIES.md §12.3) | 8 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +2 | [D] CMapDoc_CloneObjects calls it on every clone with its source and the target world; base recurses with the node map; DotaTileGrid copies its grid |
| 78 | 0x270 | 1808504c0 | OnPastedFrom(src, ctx) | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D] CMapDoc_PasteNodes 0x18088ad20 ('Cannot paste an instance inside of itself.') calls it per pasted node with its clipboard source; base pairs children by index and recurses; entity checks 'info_node' |
| 79 | 0x278 | 1808505e0 | OnPastedFromPass2(src, ctx) | 15 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +9 | [D] the same paste worker calls it after vf78, then records undo; base pairs children by index; entity checks 'info_node' |
| 80 | 0x280 | 180850730 | ForEachHelper_vf26(a,b) | no override (all 87) | [D] base: every helper (+0x180/+0x188) gets helper vf26 (0xd0); no override |
| 81 | 0x288 | 1808507b0 | SetHeldByUndoHistory(bool) | no override (all 87) | [D] +0x37a = flag, recursively into children; called by IUndoable::SetHeldByUndoHistory (180856170) |
| 82 | 0x290 | ret (empty) | ApplyEntityMaterialOverride | 3 cls: Mesh, StaticOverlay, TileMesh | [D] CMapMesh: parent CMapGameDataNode's material (180836390) -> SetWholeMeshOverrideMaterial, vf237(2) |
| 83 | 0x298 | 1808508e0 | OnChildAdded(child) | 13 cls: Deformer, DeformerLattice, DeformerPath, DeformerSimple, TerrainGroup, TerrainGroupBase +7 | [D] CMapNode::SetParent (0x18084fa83) calls newParent->vf83(child) after the add; base tells helpers (vf21); deformers child->vf87(0); terrain groups flag CMapTerrainGroupInputs children |
| 84 | 0x2a0 | 1808508e0 | OnChildRemoved(child) | 13 cls: Deformer, DeformerLattice, DeformerPath, DeformerSimple, TerrainGroup, TerrainGroupBase +7 | [D] CMapNode::SetParent (0x18084f940) calls oldParent->vf84(child) after removing it from `children`; path refresh vf 0x8b8 |
| 85 | 0x2a8 | ret (empty) | OnTileObjectChanged(obj, mode) | 1 cls: DotaTileGrid | [D] CMapDotaTileGrid only |
| 86 | 0x2b0 | ret (empty) | RefreshEntityInDocument | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D] CMapEntity: doc (vf159) -> 18086d140(this, doc) |
| 87 | 0x2b8 | 180850930 | InvalidateGeometry(int) | 5 cls: Mesh, MeshBase, TileMesh, SmartProp, StaticOverlay | [D] helpers vf20 (0xa0); +0x118 state = 1, parent chain and instance referrers marked (1808670c0); mesh: polymesh invalidate when arg 0; SmartProp re-evaluates |
| 88 | 0x2c0 | 180850c70 | OnInstanceChanged(instance, bool) | 3 cls: SmartProp, TerrainDetail, TileMesh | [D 20261112, G26] (was "OnMaterialsChanged") CMapInstance calls it on its target and every node under it when the instance moves (vf17 0x18098bd70, vf18 0x18098be70), is copied with another transform (vf123 0x18098a6f0), a transform scope on it ends (0x18098b570, slot 1 of its +0xe0 interface), or a prefab is copied (0x18098f640 from CMapPrefab::vf123 0x18099226b); the second argument is the instance's +0x3c8 != 0. Base 0x180850c80: helpers vf28 (0xe0) and the document's detail props of the node (0x180887380). CMapSmartProp 0x1809bcd90: the instances through it dirty, +0x818 \|= 1 (SMART_PROPS_HAMMER.md §3.8) |
| 89 | 0x2c8 | 180850d10 | OnInstanceVisibilityChanged(instance) | 8 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, SmartProp +2 | [D 20261112, G26] (was "OnResourceChanged") CMapInstance::vf193 0x18098b620 (SetVisible) calls it on what the target holds when the instance's +0x370 changes; CMapInstance::vf89 0x18098b6c0 passes it on into nested targets. Base 0x180850d20: helpers vf29 (0xe8), then the detail props. CMapSmartProp 0x1809bce60 sets +0x818 \|= 1 and queues it |
| 90 | 0x2d0 | ret true | CanAutoCenterOrigin | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D] base true; CMapEntity walks children |
| 91 | 0x2d8 | 180850eb0 | GetBounds(xform, mins*, maxs*) -> bool | 8 cls: Deformer, DeformerLattice, DeformerPath, DeformerSimple, Mesh, MeshBase +2 | [D] base: if local bounds (+0x14c/+0x158) valid, transform them by xform*local (180bf8890, 180bfc8c0); mesh/deformer compute their own |
| 92 | 0x2e0 | ret true | ContributesToParentBounds | 8 cls: ChoreoAnchorLocator, GameDataNodeLocator, NavLinkLocator, PhysicsPin, PrefabVariableLocator, SmartPropLocator +2 | [D 20261112, G26] (was "IsBoundsSelectable") the bounds update 0x18085eb20: every visible child that is not an instance's target (0x180864c00) enters the parent's +0x11c box; only a child with vf92 true also enters +0x134, +0x164 and (through vf91) the local box +0x14c. 0x18098e630 does the same for an instance's target (there also vf128(0x400) and !0x180866bc0). False: the prefab variable, game data node, smart prop, nav link and choreo anchor locators, PhysicsPin, TileObject (the other locators keep true); CMapSavedCamera 0x180a62480 its byte +0x4ae, which only its ctor (0) and CopyFrom write, so false. Port: `helpers/class-bounds.ts` inParentBox |
| 93 | 0x2e8 | 180850f50 | OnActivate(..., selectList) | 1 cls: DeformerLattice | [D] CToolSelection Cmd_ActivateObject (0x1803a6d50) and the view (0x18016fd50) call it; the list it fills becomes the selection; base adds the node itself, CMapDeformerLattice adds its control points |
| 94 | 0x2f0 | 180851050 | GetSelectionRoot(mode) -> node | 3 cls: MeshLocator, ProxyInstance, TileObject | [D] null unless selectable (+0x371); walks up the parent chain (+0x198) to the node the click selects; MeshLocator returns this, TileObject 0, ProxyInstance climbs proxy chains |
| 95 | 0x2f8 | ret false | IsSelectionBlocked(?, mode) | 17 cls: Group, SpawnGroup, Tile, TileMeshGroup, WeightedGroup, WorldLayer +11 | [D] base false; groups: mode 0 and no instance referrers; entities by class type 5 |
| 96 | 0x300 | ret false | IsPathLike (curve) | 4 cls: Cable, DeformerLattice, DeformerPath, Path | [D] true Path, Cable, DeformerLattice, DeformerPath |
| 97 | 0x308 | ret false | IsPathNodeLike | 1 cls: PathNode | [D] true only CMapPathNode |
| 98 | 0x310 | ret false | IsLatticeControlPoint | 1 cls: LatticeControlPointLocator | [D] true only CMapLatticeControlPointLocator |
| 99 | 0x318 | ret false | IsLatticeOrVariableLocator | 2 cls: LatticeControlPointLocator, PrefabVariableLocator | [D] LatticeControlPointLocator true; PrefabVariableLocator: +0x4a8 == 1 |
| 100 | 0x320 | 1808515b0 | OnDescendantChanged(child, reason) | 9 cls: Prefab, TileObject, ChoreoAnchor, DeformerLattice, IsoSurface, NavLink +3 | [D] base forwards to helpers (vf34); called by vf16 OnTransformChanged on the parent; prefab reacts to CMapPrefabVariableLocator children, ChoreoAnchor to its locators ('TargetEntry') |
| 101 | 0x328 | 180851620 | HasIsoSurfaceAncestor | 1 cls: IsoSurface | [D] base asks the parent (+0x198) recursively; CMapIsoSurface true |
| 102 | 0x330 | ret -1 | GetSpecialRenderType -> int | 4 cls: Cable, SmartProp, StaticOverlay, TerrainLayerWorldHeight | [D] base -1; Cable 1, SmartProp 2, StaticOverlay 3, TerrainLayerWorldHeight 0 |
| 103 | 0x338 | ret (empty) | QueueDeferredUpdate(list) | 4 cls: Cable, SmartProp, StaticOverlay, TerrainLayerWorldHeight | [D] Cable/SmartProp/StaticOverlay push a 0x18-byte {vtbl, node} task into the list |
| 104 | 0x340 | ret (empty) | (empty hook) | no override (all 87) | [D] empty in all 87 classes |
| 105 | 0x348 | ret true | IsSpatiallyIndexed | 3 cls: DotaTileGrid, StaticOverlay, TileGrid | [D/I] the bounds update 0x18085eb10 hands the node's bounds (+0x134) to the document (180878f40) only when the state is 1, vf105 is true and the node is no instance target; false for TileGrid/DotaTileGrid/StaticOverlay; what 180878f40 builds is not read |
| 106 | 0x350 | 1808517d0 | SetOriginAndAngles(origin, angles) | 36 cls: ChoreoAnchorLocator, Deformer, DeformerLattice, DeformerPath, DeformerSimple, GameDataNodeLocator +30 | [D/RC] CMapPoint origin + angles, helpers vf12/vf13, then vf16(3); RC 'collapse group's origin and angles through vf 0x350' |
| 107 | 0x358 | 180851870 | PassesVisibilityFilter(flags) | 12 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +6 | [D/RC] force_hidden (+0x366) fails; vf129 under bits 1/5/(4 w/o 0); editorOnly (vf136 or +0x365) under bits 1/2/(4 w/o 0); bit 10 needs vf130, bit 9 fails on vf42, bit 3 needs vf135; then, unless vf128, any ancestor that is an instance target fails. RC CMapNode_PassesFilter |
| 108 | 0x360 | ret false | IsPathLocator | 1 cls: PathLocator | [D] true only CMapPathLocator |
| 109 | 0x368 | ret false | HidesTransformRows | 17 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +11 | [D] true for the 15 terrain classes; SmartPropLocator: +0x50c & 0xe == 0; read by the Object Properties hide callbacks 0x18086ca00 / c910 / ca40 / c8d0 (Origin / Angles / uniformScale / scales); CMapSmartProp has the base's false in 109 / 110 / 111 [D 20261112] |
| 110 | 0x370 | ret false | SmartPropLocatorFlag1 | 3 cls: SAData, SAImportedProbeBoxNode, SmartPropLocator | [D] SteamAudio data/box nodes true; SmartPropLocator !(+0x50c bit1) |
| 111 | 0x378 | ret false | SmartPropLocatorFlag2 | 3 cls: SAData, SAImportedProbeBoxNode, SmartPropLocator | [D] same overriders; SmartPropLocator !(+0x50c bit2) |
| 112 | 0x380 | ret true | HidesUniformScale | 18 cls: ChoreoAnchorLocator, Deformer, DeformerLattice, DeformerPath, DeformerSimple, GameDataNodeLocator +12 | [D] base true (no Scale row, 0x18086ca40); CMapTransform family: vf147 != 1; SmartPropLocator !(+0x50c bit3); CMapSmartProp has CMapTransform's 0x180a1fc10, and its vf147 is 1, so false: the row shows [D 20261112] |
| 113 | 0x388 | ret false | HidesScales | 21 cls: ChoreoAnchorLocator, Deformer, DeformerLattice, DeformerPath, DeformerSimple, GameDataNodeLocator +15 | [D] base false (0x18086c8d0); CMapTransform family: vf147 != 2; NavLink, SteamAudio data true |
| 114 | 0x390 | ret false | IsSurfaceLocator | 2 cls: MeshLocator, PathLocator | [D] true MeshLocator, PathLocator |
| 115 | 0x398 | 18080c8c0 | IsNotSelectable | no override (all 87) | [D] !vf117(); no override |
| 116 | 0x3a0 | ret false | IsStaticGeometry | 11 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, Path, PathNode +5 | [D/RC] entity: GD class has_static_mesh (1806a6a30/1806a6e50); mesh under a non-type-5 entity; SmartProp/StaticOverlay true; RC 'CMapEntity::vf116', 'CMapCable_IsCableStatic' |
| 117 | 0x3a8 | 18080c8e0 | IsSelectable | 3 cls: MeshLocator, PathLocator, ChoreoAnchorLocator | [D] base = vf51; MeshLocator/PathLocator false; ChoreoAnchorLocator also needs its anchor |
| 118 | 0x3b0 | 18080c8e0 | IsClickSelectable | 1 cls: SmartPropLocator | [D] base = vf51; SmartPropLocator true (its vf51 is false); base 0x18080c8f0 is a tail call of vf51 [D 20261112] |
| 119 | 0x3b8 | 1808519d0 | GetClassName | per-class (87 impls) | [D] base 'MAPCLASS_ERROR'; each class returns its class-name string (e.g. CMapBox) |
| 120 | 0x3c0 | ret false | IsExactClass(interned name) | per-class (87 impls) | [D] pointer-compares against the class's own name only |
| 121 | 0x3c8 | 1808519e0 | GetClassToken | per-class (87 impls) | [D] lazy static MakeLowercaseStringToken(class name) object (CMapNodeFactory token); vf122 shares the body in every class |
| 122 | 0x3d0 | 1808519e0 | GetClassToken (second) | per-class (87 impls) | [D] same impl as vf121 in all 87 classes |
| 123 | 0x3d8 | 180851a80 | CopyFrom(src, flags) | 74 cls: TerrainElement, TerrainFeature, TerrainGroup, TerrainGroupBase, TerrainPrefab, Locator +68 | [D/RC] copies transform (+0xa0..+0xc0), properties and children per flags; IUndoable::CopyFrom (180855fa0) calls it with 1; RC CMapMesh_CopyFrom vf 0x3d8 |
| 124 | 0x3e0 | ret true | CanCopy | 2 cls: CManifestInstance, DotaTileGrid | [D 2026-12-24] (was "CanConvertModelState") base true; false CManifestInstance, DotaTileGrid. CObjectSelectionSet::vf25 0x180936ac0 (all selected nodes) ← 0x1808a00f0 ← Copy 0x18087e490, which fails and keeps the clipboard, and the Edit menu 0x1801d0fba, which greys Cut, Copy and Delete Selected |
| 125 | 0x3e8 | 180851dc0 | PreSave (write embedded props to DM attributes) | 27 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +21 | [D] walks vf29 property list into the element's attributes; GameDataNode writes KV3 'nestedKeys'; instances skip unless vf271 |
| 126 | 0x3f0 | 180852130 | PostSave (drop transient attributes) | 27 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +21 | [D] recurses children; GameDataNode removes 'nestedKeys' (180868d80) |
| 127 | 0x3f8 | 180852420 | PostLoad (read embedded props from DM attributes) | 49 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGround, TerrainGroup, TerrainGroupBase +43 | [D/RC] sets +0x39c, applies vf29's list, 'nodeData', 'Stack depth limit hit (%d)'; entity parses 'origin'/'angles' keys; RC CMapNode_LoadEmbeddedProperties |
| 128 | 0x400 | ret true | SkipsInstanceTargetHiding | 3 cls: GroupProxy, Proxy, TileProxy | [D] base true; false for CMapProxy family, which vf107 then hides inside instance targets |
| 129 | 0x408 | ret false | IsEditorHelperNode | 2 cls: LatticeControlPointLocator, PhysicsPin | [D] true LatticeControlPointLocator, PhysicsPin (+0x498 == 0); hidden by vf107 under filter bits 1/4/5 |
| 130 | 0x410 | ret true | PassesCameraFilter | 1 cls: SavedCamera | [D] base true; false CMapSavedCamera (filter bit 10) |
| 131 | 0x418 | ret true | IsTestedAgainstCordons | 8 cls: Cordon, Group, SpawnGroup, Tile, TileMeshGroup, TileSet +2 | [D 20261112, G26] (was "IsLeafObject") [read 2026-12-16, tag left behind] CCordonMgr::IsNodeInsideCordons 0x180a6e940: a node with vf131 false (cordons, groups, the group family) passes without a test. Port: `cordons/cordon-visibility.ts` `leaf` |
| 132 | 0x420 | 180852710 | IntersectsBox(origin, angles, mins, maxs) | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D 20261112, G26] (was "IntersectRay") [read 2026-12-16, tag left behind] CMapCordon::Intersects 0x180aa84c0, once per instance placement. Base 0x180852720: the world box +0x134 / +0x140 against the oriented box; entities 0x180895370: helpers, then the origin for the point-like class types. Port: `cordons/cordon-visibility.ts` |
| 133 | 0x428 | ret false | IsSolidEntityClass | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D 2026-12-24] entity 0x1808959a0: a game data class is set (+0x550) and its byte +0x10 is not 0; nothing in the dll calls the slot |
| 134 | 0x430 | ret (empty) | SetVisExclude(bool) | 16 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, Path, PathNode +10 | [D] entity sets 'visoccluder' key; instance +0x561 then doc notify; mesh likewise |
| 135 | 0x438 | ret true | IsIncludedInVis | 28 cls: ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, Locator, MeshLocator, NavLinkLocator +22 | [D] base true; locators false; instance !+0x561; entity: prop_static/'visoccluder'/'VisPreview'; filter bit 3 |
| 136 | 0x440 | ret false | IsAlwaysEditorOnly | 14 cls: CImagePlaneNode, ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, Locator, MeshLocator +8 | [D/RC] true for locators, CImagePlaneNode; vf107 ORs it with editorOnly +0x365 (RC 'vfn 0x440 or +0x365') |
| 137 | 0x448 | 180852780 | CanScale | 1 cls: WorkplaneMarker | [D] base false if any helper's vf53 (CEditBoxHelper/CRectangleHelper); WorkplaneMarker false |
| 138 | 0x450 | 180852800 | HasEditableBounds | 34 cls: DeformerLattice, Group, Instance, Mesh, PrefabSubInstance, ProxyInstance +28 | [D] any helper vf39 (CEditBoxHelper); groups/meshes/instances true; locators false; entity: children or helpers |
| 139 | 0x458 | 180852880 | AutoUpdateOriginFromPivot | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D] any helper vf40; entity class flag 'auto_update_origin_from_pivot' |
| 140 | 0x460 | 180852900 | UpdateOriginFromHelpers(arg) | 23 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +17 | [D] each helper with vf39 && vf40 gets vf41(arg); entity re-centres via SetOrigin; groups jmp SetOrigin |
| 141 | 0x468 | 1808529a0 | GetPivotPoint(out) (1/8 snapped) | 1 cls: DeformerLattice | [D] first helper vf54 point, floor(x*8+0.5)/8; DeformerLattice bounds centre |
| 142 | 0x470 | ret false | CanBakeTransform | 20 cls: DeformerLattice, Group, Mesh, Prefab, SpawnGroup, StaticOverlay +14 | [D] Cmd_BakeTransform (0x1803a29b0, undo 'BakeTransform') and Cmd_SetOrientationToWorld (0x1803a2b50) skip nodes without it; 0x1802a2cf0 uses it with vf138 for menu state; true groups/meshes/prefabs; entity: exactly one child |
| 143 | 0x478 | ret (empty) | SetTransformComponents(origin, angles, scales) | 20 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +14 | [D] entities/groups SetOrigin+SetAngles+SetScales; meshes BakeTransform ('BakeTransform' op) |
| 144 | 0x480 | 180852af0 | GetTransformLockFlags | 44 cls: ProxyInstance, TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround +38 | [D] walks to the world (vf32) and reads lock state; 0 for terrain/ProxyInstance; physics pin/instances &3 |
| 145 | 0x488 | ret true | CanSnapToGrid | 2 cls: MeshLocator, PathLocator | [D] base true; MeshLocator/PathLocator false |
| 146 | 0x490 | ret false | SnapsToSurface | 2 cls: MeshLocator, PathLocator | [D] MeshLocator/PathLocator true |
| 147 | 0x498 | 1800a0dd0 (`mov eax, 2`) | GetLocatorKind | 14 cls: ChoreoAnchorLocator, GameDataNodeLocator, Locator, MeshLocator, NavLinkLocator, PathLocator +8 | [D] base 2; locators +0x4a0; lattice/path deformers 0; SmartProp 1; read by vf112/113 |
| 148 | 0x4a0 | ret 0 | GetDeformationMode | 18 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +12 | [D] base 0; CMapGroup family +0x49c (deformationMode); mesh/SmartProp 3; entity 3 when the GD class allows |
| 149 | 0x4a8 | ret false | IsEquivalent(other, mode) | 25 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +19 | [D] entity: same class, mode 1 compares targetnames (vf252); group: same child count then pairwise |
| 150 | 0x4b0 | 18080c8f0 | IsVisible | 1 cls: LatticeControlPointLocator | [D] returns visibility state +0x370; LatticeControlPointLocator asks its lattice |
| 151 | 0x4b8 | ret (empty) | GetSnapPoints(type, list) | 14 cls: ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, Locator, MeshLocator, NavLinkLocator +8 | [D] locators append points; mesh 1808dbec0 with its transform |
| 152 | 0x4c0 | 18022e5a0 | GetMaterialAtHit(out, hit) | 11 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +5 | [D] base *out = 0; mesh by face; entity 1807e7ff0; SmartProp |
| 153 | 0x4c8 | ret (empty) | GetHitSurfaceInfo(...) | 5 cls: Mesh, StaticOverlay, TileMesh, SmartProp, TerrainGround | [D] mesh/SmartProp: vf152 then build the record |
| 154 | 0x4d0 | ret (empty) | SetSubSelection(bool, item) | 2 cls: DeformerLattice, SmartProp | [D] CMapDeformerLattice, CMapSmartProp only |
| 155 | 0x4d8 | ret (empty) | SetActiveSubElement(int) | 2 cls: DeformerLattice, LatticeControlPointLocator | [D] DeformerLattice +0x5e4, LatticeControlPointLocator +0x4ac, then vf236(1) |
| 156 | 0x4e0 | 180852d10 | FindNodeByKeyValue(key, value) | 8 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +2 | [D] depth-first over CMapNode children; entity compares its key; CMapWorld answers 'targetname' from its name buckets |
| 157 | 0x4e8 | 180852de0 | ApplyNameFixup(prefix, ...) | 19 cls: CManifestInstance, ChoreoAnchor, Entity, GameDataNode, NavLink, Path +13 | [D] recurses children except worlds; CMapGameDataNode: entity_name_fixup_persist/_entname_fixup_prefix; CMapEntityIONode::ApplyNameFixup |
| 158 | 0x4f0 | 180852eb0 | RenameTargetReferences(old, new) | 9 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +3 | [D] CMapGameDataNode::vf244 (a 'targetname' change) calls it on every referrer; base recurses into non-world children; CMapGameDataNode rewrites its target-typed class variables (+0x550 +0x30) |
| 159 | 0x4f8 | 180852f80 | GetMapDoc(bool) | 2 cls: SmartProp, World | [D] World 180925d60 returns world +0x2e08 |
| 160 | 0x500 | 180852fa0 | GetWorldVf160 | 2 cls: World, CVisibilityMgr | [D] forwards to the world's vf160; IUndoable::OnNotRecorded passes it to 180891220 |
| 161 | 0x508 | 180852ff0 | GetNodeIdPath(sep, out) | 3 cls: DotaTileGrid, TileMesh, PrefabSubInstance | [D/RC] id path from +0x358 up the tree; PrefabSubInstance prepends its source; RC 'vf 0x508 id path' |
| 162 | 0x510 | ret (empty) | OnNodeIDAssigned(id) | 4 cls: Mesh, MeshBase, StaticOverlay, TileMesh | [D/I] 0x180865890 gives a node with nodeID (+0x300) < 2 the world's next id (+0x2b88) and then calls vf162; mesh family; TileMesh forwards to +0x3c78 (0x180af0320) |
| 163 | 0x518 | 1808535d0 | ForEachHelper_vf35(a, b) | 4 cls: Mesh, MeshBase, StaticOverlay, TileMesh | [D] helpers vf35 (0x118); mesh override |
| 164 | 0x520 | ret (empty) | ApplySmartPropPartSet | 1 cls: SmartProp | [D] CMapSmartProp only ('smartPropPartSet') |
| 165 | 0x528 | 180853660 | OnInstancePathsChanged(doc, paths, bAdded) | 12 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, Mesh +6 | [D 20261112, G26] (was "CollectMaterials") SetParent 0x18084fb00 gets the instance paths of the old parent (0x180861040) and calls vf165(its doc, paths, 0) when there are any, then vf165(doc, paths, 1) for the new parent. Base 0x180853670 passes it to the children, to the helpers (vf 0xf0) and to the document's +0xa08 (0x180acad00); CMapInstance 0x18098cbb0 adds itself to each path and passes it to its target; CMapMeshBase 0x1808ed780 drops its per-path scene data for each path on removal (0x1808f8300) |
| 166 | 0x530 | ret (empty) | OnInstanceActivationChanged | 4 cls: Mesh, StaticOverlay, TileMesh, SmartProp | [D 20261112, G26 second check] (was "RebuildRenderData") an instance over the node was opened or closed: applying a new instance stack 0x180931ee0 ends (0x1809325c6) with interface vf7 on each entry that left and each that became active. Mesh 0x1809a30e0 sets the byte +0x3518 of the mesh data (+0x498); CMapSmartProp 0x1809bccd0: its boxes (0x1809d6620), then helpers vf 0xb0 [D 20261112]. Only caller: that slot, CMapInstance's 0x18098ce30: the target and every node under it |
| 167 | 0x538 | 180853780 | EnumerateResources(IResourceRegistration*) | 19 cls: CManifestInstance, ChoreoAnchor, Entity, GameDataNode, NavLink, Path +13 | [D] 0x180865520 calls it with a CMapResourceRegistrationProxy; base asks the helpers (vf52); mesh/cable add triangulated geometry and materials; GameDataNode adds class assets; TileMesh forwards to its instances |
| 168 | 0x540 | ret (empty) | SmartPropUpdate(arg) | 1 cls: SmartProp | [D] CMapSmartProp only (+0x720 choices) |
| 169 | 0x548 | ret false | AssignAsset(asset) | 11 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +5 | [D] the 'Assign asset' handler 0x180127cb0 marks each selected node for undo, then calls vf169(asset); CMapGameDataNode reads the asset's name (vf0) and type (vf 0x50) into its keys; CMapPrefab override |
| 170 | 0x550 | ret false | GetLightmapResolution(out) -> bool | 11 cls: Group, SpawnGroup, Tile, TileMeshGroup, TileSet, WeightedGroup +5 | [D/I] 0x180865590 asks the node and then each ancestor, the first answer wins, else a default (+0xc of its argument); group returns +0x498 under a global switch, mesh a global default |
| 171 | 0x558 | 180853980 | CollectNodesWithPaths(nodes, paths, path, bNoProxies) | 5 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject | [D 20261112, G26] base 0x180853990: each child that is not an instance's target (0x180864c00) is appended to the node list with its instance path, recursively; the flag skips CMapProxyInstance. 0x1808607c0 is the entry (nothing when the node or a parent is an instance's target) used by 0x18010ea80 (list of all nodes), 0x180136990 (export) and the tile grid 0x180940d20; 0x180af5900 for a tile's nodes. Instances go on into their target (0x18098c650) |
| 172 | 0x560 | 180853c60 | BuildIdPathTable(path, table, nodes) | 6 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileMesh, TileObject | [D 20261112, G26] 0x180864a70 is the entry: the node's own id path (0x18085f160) is stored in the table, then vf172(path, table, nodes). Base 0x180853c70 appends each child's id (+0x300; not an instance's target, 0x180864c00) to the path (0x16 ints inline, then the heap list), stores it and recurses; vf173 finds a node back from such a path |
| 173 | 0x568 | 180854180 | FindNodeByIdPath(path, index) | 6 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, TileMesh | [D] walks the inline-0x16-int id path (+0x60 depth, +0x68 heap); instances follow the target |
| 174 | 0x570 | 180854290 | MirrorByPlane(plane) | 6 cls: Mesh, StaticOverlay, TileMesh, Cable, Path, DeformerLattice | [D] (corrected 2026-12-10, was "ComputeBounds") CToolMirror's UpdatePreview calls it on each copy with {n, d}: base reflects children then origin/angles; mesh MirrorAcrossPlane + SetPivotPosition; path refresh vf 0x8b8 (MIRROR_TOOL.md §6) |
| 175 | 0x578 | ret (empty) | VisClusterHook | 1 cls: VisCluster | [D] CMapVisCluster only |
| 176 | 0x580 | 1808546b0 | CanSaveParticleSnapshot | 6 cls: Cable, Mesh, Path, StaticOverlay, TileMesh, PathNode | [D/RC] helpers vf37; true Cable/Mesh/Path; PathNode asks its CMapPath |
| 177 | 0x588 | 180854730 | FillParticleSnapshot(snapshot) | 6 cls: Mesh, StaticOverlay, TileMesh, Cable, Path, PathNode | [D/RC] helpers vf38; RC CMapMesh/CMapPath_FillParticleSnapshot vf 0x588 |
| 178 | 0x590 | 180854820 | OnMarkupAttributesChanged | 6 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, SmartProp | [D 20261112, G26] (was "RefreshResources") 0x18086bc80 (CQMapDocObjectMarkupWidget's listener 0x18021710a) copies the edited markup attributes into node +0x460 when they differ and calls it. Base passes it to the children, instances to their target; CMapSmartProp 0x1809bd010 sets +0x818 bit 2 and, when it is visible and placed, updates with vf236 |
| 179 | 0x598 | ret 0 | GetSmartPropFlags | 2 cls: SmartProp, SmartPropLocator | [D] base 0; SmartProp 0x1f, SmartPropLocator 1 |
| 180 | 0x5a0 | ret (empty) | SmartPropEvaluate(mode) | 2 cls: SmartProp, SmartPropLocator | [D] CMapSmartProp / SmartPropLocator only |
| 181 | 0x5a8 | ret (empty) | OnSelectionStateChanged(state) | 28 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +22 | [D 20261112, G26] (was "OnParentChanged") 0x18086bf10(node, state) runs 0x18086bf80, then the parent's vf182 (0x5b0) and the document's 0x180894800; 0x18086bf80 stores the state at +0x1f0 when it differs, calls vf181(state), vf236(1), the helpers' vf 0x80(state) and the listeners, then goes into the children. CObjectSelectionSet passes 0 to what leaves the set and its own +0xd8 to what enters (0x180936db0, 0x180937dba), only while it is the document's current set (0x18089dc40). Path node: every node of its path updates; terrain element: its terrain updates; CMapVisCluster tells its CMapVisData (0x180a05c40); the tile grid, the mesh family (0x1808fad80) and the smart prop have their own |
| 182 | 0x5b0 | ret (empty) | MarkDeformDirty | 7 cls: ChoreoAnchor, Deformer, DeformerPath, DeformerSimple, NavLink, DeformerLattice +1 | [D] deformers: vf236(1); lattice also 180a2eca0; SteamAudio box +0x49c=1 |
| 183 | 0x5b8 | ret false | GetSmartPropChoice(..) | 1 cls: SmartProp | [D] CMapSmartProp only |
| 184 | 0x5c0 | ret false | GetLatticeIndex(..) | 1 cls: LatticeControlPointLocator | [D] CMapLatticeControlPointLocator only |
| 185 | 0x5c8 | ret false | IsSmartPropUpToDate | 1 cls: SmartProp | [D] CMapSmartProp only (+0x580) |
| 186 | 0x5d0 | ret 0 | GetSmartPropRoot | 1 cls: SmartProp | [D] CMapSmartProp: +0x6a0 then 18085f920 |
| 187 | 0x5d8 | 180854920 | GetDisplayName(CUtlString*) | 73 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGround, TerrainGroup, TerrainGroupBase +67 | [D] base: class token name or vf122; entity 'Entity: %s' / ' <%s>' / 'Entity: Unknown'; locators 'Locator'; terrain '%s: %s' |
| 188 | 0x5e0 | ret (empty) | ComputeLocalBounds(boundsA, boundsB) | 56 cls: TerrainDetail, TerrainElement, TerrainFeature, TerrainGrass, TerrainGround, TerrainGroup +50 | [D] the node bounds update 0x18085eb10 clears +0x11c/+0x134/+0x14c/+0x164, then vf188(+0x134, +0x14c); locators/instances/terrain/deformers/box override |
| 189 | 0x5e8 | ret (empty) | ComputeExtraBounds(bounds) | 7 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, SmartProp +1 | [D] same update, vf189(+0x11c) right after vf188; instances, SmartProp, WorkplaneMarker override |
| 190 | 0x5f0 | ret (empty) | GetBoundsDependencies(list) | 7 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, DotaTileGrid +1 | [D] same update fills a list through vf190 and updates each entry first (recursive 0x18085eb10); instances push their target (+0x550), tile grids their tiles |
| 191 | 0x5f8 | ret (empty) | BuildMeshRenderables(...) | 3 cls: Mesh, MeshBase, TileMesh | [D] CMapNode::vf227 CollectRenderables calls it (0x1808558bf); CMapMeshBase's 0x155c-byte body builds the mesh's render data |
| 192 | 0x600 | 18080c900 | GetParent (logical) | 7 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, GrassTile +1 | [D]/[RC \"up the parents (vf 0x600)\"]; Instance 18098ccd0 overrides |
| 193 | 0x608 | 180854980 | SetVisibilityState(bool) | 13 cls: GroupProxy, Proxy, TileProxy, Instance, PrefabSubInstance, ProxyInstance +7 | [D/RC] +0x370; renderables +0x220 enable; vf236(1), parent marked, vf235, vf237(3); RC 'stored through vf 0x608 at +0x370' |
| 194 | 0x610 | ret true | CanBeTileParent | 1 cls: Tile | [D] base true; CMapTile asks its world |
| 195 | 0x618 | 180854b20 | GetTintColor(out) | 17 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, Path, Instance +11 | [D/RC] base 0xffffffff; entity +0x1828 flag; instance +0x564; RC CMapPathNode::vf195 color_tint |
| 196 | 0x620 | ret (empty) | SetTintColor(color) | 17 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, Path, PathNode +11 | [D] entity: +0x1824 then 'rendercolor' key; instance +0x564 then vf236(1); mesh |
| 197 | 0x628 | 180854b30 | GetDisplayColor(out) | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D] base 0xffdcdcdc; entity 0xff000000 / class colour |
| 198 | 0x630 | 180854b40 | ForEachHelper_vf18 | no override (all 87) | [D] helpers vf18 (0x90); no override |
| 199 | 0x638 | 180854b90 | SetToolSelectionActive(value) | 1 cls: TileMesh | [D 20261112, G26] (was "SetChildrenEditorFlag") base 0x180854ba0: children first, then +0x380 = value, vf236(1), helpers vf 0x88(value). Then vf 0x630 on all members. CObjectSelectionSet: vf82 0x1809381a0 stores the value at its +0xcc and sets it on every member; it is called with 1 / 0 when a selection tool gets / loses this set (activate, deactivate, mode change: SMART_PROPS_HAMMER.md "+0x380 resolved"); vf94 0x180936db0 gives 0 to nodes that leave and +0xcc to nodes that enter. CMapTileMesh 0x1809fc8d0 also tells its scene object. Port of the reader: `helpers/highlight-enabled.ts` |
| 200 | 0x640 | ret false | ExportForBuilder(...) | 6 cls: Mesh, MeshBase, TileMesh, Cable, Path, TerrainGround | [RC] base false; CMapMeshBase::ConvertMeshForBuilder; cable/path tubes; RC vf200 |
| 201 | 0x648 | 180854c90 | ExportChildrenForBuilder(...) | no override (all 87) | [RC] visible children's vf200 records; RC MapNode_ExportChildren |
| 202 | 0x650 | ret false | GetOverlayProjection(out) | 1 cls: StaticOverlay | [D] CMapStaticOverlay only (+0x3cb8 == 1) |
| 203 | 0x658 | ret false | GetTerrainData(..) | 2 cls: GrassTile, Terrain | [D] CMapGrassTile, CMapTerrain only |
| 204 | 0x660 | ret false | GetTileGridMaps(..) | 1 cls: GlobalTileGridMaps | [D] CMapGlobalTileGridMaps only (game setting 0xc4) |
| 205 | 0x668 | 180855060 | SerializeAuxiliaryDataFiles(..) | 1 cls: OpaqueDataBlob | [D 2026-12-24] the base adds the snapshot of vf 0x588 as the key "snapshot_file" under the path at +0x448, or warns that it is empty; CMapOpaqueDataBlob writes its blob (+0x498). Its caller is the map compiler's CMapNodeDataProvider slot 58 (0x180b036e0): not run while editing |
| 206 | 0x670 | 18080cad0 | GetLightingOrigin(out) | 12 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +6 | [D] base FLT_MAX; entity/mesh/SmartProp look up the vf207 entity in the world |
| 207 | 0x678 | 18009f710 | GetLightingOriginName | 12 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, Path, PathNode +6 | [RC] base ''; entity 'lightingorigin' key; mesh +0x3b48; cable +0x1870 (RC CMapCable_LightingOriginName) |
| 208 | 0x680 | ret 0 | GetCollisionType | 5 cls: Cable, Path, Mesh, TileMesh, TerrainGround | [RC] base 0; path 4 when collision on; mesh PhysicsTypeOverride_*; TerrainGround 4 (RC CollisionType vf680) |
| 209 | 0x688 | 18009f710 | GetPhysicsCollisionProperty | 3 cls: Mesh, StaticOverlay, TileMesh | [RC] mesh +0x3bc0; base '' |
| 210 | 0x690 | 18009f710 | GetPhysicsGroup | 3 cls: Mesh, StaticOverlay, TileMesh | [RC] mesh +0x3bc8 (RC: vf 0x690..0x6a8 group, as, with, exclude) |
| 211 | 0x698 | 18009f710 | GetPhysicsInteractsAs | 3 cls: Mesh, StaticOverlay, TileMesh | [RC] mesh +0x3bd0 |
| 212 | 0x6a0 | 18009f710 | GetPhysicsInteractsWith | 3 cls: Mesh, StaticOverlay, TileMesh | [RC] mesh +0x3bd8 |
| 213 | 0x6a8 | 18009f710 | GetPhysicsInteractsExclude | 3 cls: Mesh, StaticOverlay, TileMesh | [RC] mesh +0x3be0 |
| 214 | 0x6b0 | ret (empty) | GetPhysicsDetailLayers(incl, missing) | 3 cls: Mesh, StaticOverlay, TileMesh | [D/RC] mesh copies +0x3be8 / +0x3c00 lists |
| 215 | 0x6b8 | 1800c60c0 | GetRawPhysicsSimplificationError | 4 cls: Mesh, StaticOverlay, TileMesh, Cable | [D] base 0.0; mesh +0x3c1c; cable +0x18a4 |
| 216 | 0x6c0 | 1800c60c0 | GetPhysicsSimplificationError | 3 cls: Mesh, StaticOverlay, TileMesh | [RC] mesh: override ? error^2 : default^2 (RC CMapMesh_PhysicsSimplificationError) |
| 217 | 0x6c8 | 180855320 | ExportEntityKeys(kv) | 11 cls: CManifestInstance, Entity, Cable, ChoreoAnchor, GameDataNode, NavLink +5 | [D/RC] base 180b6cbe0(kv, this, 0) then helpers vf36; entity adds 'editor_only'..; cable 'rendercolor' '%i %i %i' (RC CMapCable::vf217) |
| 218 | 0x6d0 | ret (empty) | SmartPropHook218 | 1 cls: SmartProp | [D] CMapSmartProp only |
| 219 | 0x6d8 | ret 0 | GetExportKind | 7 cls: CManifestInstance, ChoreoAnchor, Entity, NavLink, Path, PathNode +1 | [RC] base 0; entity 'render_as_world_but_physics_as_entity'; cable dynamic/water/deformable (RC CMapCable_ExportKind) |
| 220 | 0x6e0 | 1808553a0 | FreeExportStrings(list) | 1 cls: Cable | [D] frees a CUtlString vector; cable override |
| 221 | 0x6e8 | ret (empty) | GetTransformComponents(out) | 8 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +2 | [RC] entity copies origin/angles/scales (RC CMapEntity::vf221); SmartProp per choice |
| 222 | 0x6f0 | ret (empty) | WorldDocHook | 1 cls: World | [D] CMapWorld only: doc +0x2e08 -> 180885740 |
| 223 | 0x6f8 | ret (empty) | GetModelScale(..) | 8 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +2 | [RC] entity: longest rotation column (RC CMapEntity::vf223) |
| 224 | 0x700 | ret false | UsesResource(resource) | 10 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +4 | [D] the session's resource listener (CHammerEditorSession secondary vtable 181df8580 slot 1, 0x18014bcd0) walks the world and refreshes nodes whose vf224 is true; mesh: polygon mesh uses the material (1808dfc90); entity: its model (180838480) |
| 225 | 0x708 | 180855470 | SetRenderAttribute(a,b,c) | 7 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, SmartProp +1 | [D] scene object set +0x220 (181420c60) and helpers vf57 |
| 226 | 0x710 | 180855500 | GetHelperIconScale | 1 cls: PathNode | [D] base 16.0f; CMapPathNode its own constant |
| 227 | 0x718 | 180855510 | CollectRenderables(ctx, flags, list) | 9 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, DotaTileGrid +3 | [D] visible (+0x370) and not vf42; instance/tile/SmartProp variants |
| 228 | 0x720 | 180855c20 | IsRenderEnabled | 1 cls: StaticOverlay | [D] +0x378 then doc +0x67c bits; StaticOverlay false |
| 229 | 0x728 | ret 0 | AsMapEntity | 7 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +1 | [D] returns this for the CMapEntity family, else 0 |
| 230 | 0x730 | ret 0 | GetReferenceOwner | 10 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, Deformer +4 | [D] instances +0x528, deformers +0x498, TerrainPrefab +0x4f8 (embedded interface), else 0 |
| 231 | 0x738 | ret true | AcceptsReferenceTarget(node) | 4 cls: Deformer, DeformerLattice, DeformerSimple, DeformerPath | [D] base true; deformers refuse themselves/own references |
| 232 | 0x740 | ret (empty) | OnReferenceChanged(ref) | 2 cls: DeformerPath, SmartProp | [RC] DeformerPath targetPath (+0x548) recentre (RC 0x740/0x748); SmartProp 1809da340 |
| 233 | 0x748 | ret (empty) | OnReferenceResolved(ref) | 2 cls: DeformerPath, SmartProp | [RC] same impls as vf232 |
| 234 | 0x750 | 180855d80 | ForEachHelper_vf25 | 1 cls: ChoreoAnchor | [D] helpers vf25 (0xc8); ChoreoAnchor also its children |
| 235 | 0x758 | 180855de0 | UpdateRenderState | 6 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, SmartProp | [D] if vf228: finds the world ancestor and refreshes; instance/SmartProp extend |
| 236 | 0x760 | 180855eb0 | InvalidateRender(flags) | 16 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject, Mesh +10 | [D] scene objects +0x220 dirty (1814204f0(...,0,0xff,flags)), helpers vf64 |
| 237 | 0x768 | 180855f30 | NotifyDocumentChanged(flags) | 5 cls: Instance, Prefab, PrefabSubInstance, ProxyInstance, TileObject | [D] doc (vf159) -> 180887380(doc, this, flags); instances also their copies |
| 238 | 0x770 | ret false | IsClassName(interned) | per-class (87 impls) | [D] Group 1809eb9e0, Entity 18080d740, World 180925cb0, Instance 18098a470 |
| 239 | 0x778 | ret false | IsClassNameStr(const char*) | per-class (87 impls) | [D] V_stricmp_fast over the class and its bases |
| 240 | 0x780 | ret false | HasDetailProps | 10 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +4 | [D 20261112, G26] (was "HasCollision") CMapMesh 0x1809a36d0: a face material with 0x1814af270 true = one of the attributes `DetailPropType_1..4` (table 0x182217f80) is set; the entity classes 0x1808969b0: the same over their model's materials (0x1807eaef0) when their game data class passes 0x1806a6e60. CMapNode::vf71 0x18084ffc0 (added to a document): true: the node is queued in the document's detail props (+0x658, 0x180b7ea70), false: taken out (0x180b7f8b0) |
| 241 | 0x788 | ret false | IsLocatorFamily | 7 cls: ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, NavLinkLocator, PrefabVariableLocator, ProceduralLocator +1 | [D] true for the 7 CMapProceduralLocator subclasses |
| 242 | 0x790 | ret true | IsNotLocatorFamily | 7 cls: ChoreoAnchorLocator, GameDataNodeLocator, LatticeControlPointLocator, NavLinkLocator, PrefabVariableLocator, ProceduralLocator +1 | [D] exact inverse of vf241 |
| 243 | 0x798 | ret (empty) | LoadDeferredTarget | 2 cls: Prefab, TileObject | [D] CMapPrefab: once (+0x5e0) loads/refreshes the target map |
| 244 | 0x7a0 | ret (empty) | OnKeyRenamed(..) | 9 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +3 | [D] CMapGameDataNode: 'targetname' handling |
| 245 | 0x7a8 | 1808568a0 | SaveMarkupAttributes(kv3) | 7 cls: Deformer, DeformerPath, DeformerSimple, ChoreoAnchorLocator, DeformerLattice, NavLinkLocator +1 | [D] 'markupAttributes' KV3 block; deformers/ChoreoAnchorLocator add their fields |
| 246 | 0x7b0 | 180856a40 | LoadMarkupAttributes(kv3) | 7 cls: Deformer, DeformerPath, DeformerSimple, ChoreoAnchorLocator, DeformerLattice, NavLinkLocator +1 | [D] reads 'markupAttributes', 'Stack depth limit hit (%d)' |
| 247 | 0x7b8 | ret (empty) | BuildToolAttrs(list) | 16 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +10 | [D] CMapGameDataNode::BuildGameDataToolAttrs; proxy/prefab/tile variants |
| 248 | 0x7c0 | ret 0 | FindToolAttr(key) | 16 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, GameDataNode, NavLink +10 | [D] GameDataNode/proxy/prefab look up an attribute record |
| 249 | 0x7c8 | 180856b90 | GetClassStaticData | per-class (87 impls) | [D] per-class static block right after the class-name pointer (e.g. 1821e3118 for CMapBox) |
| 250 | 0x7d0 | ret (empty) | RefreshAfterUndo(int) | 24 cls: CManifestInstance, Cable, ChoreoAnchor, Entity, NavLink, Path +18 | [D] called with 1 by IUndoable::OnUndoApplied (180856190); deformers rebuild 'box_size'/'size'/'draw_unselected_box' attrs; entities 1808991d0; CMapSmartProp 0x1809bba50 creates its configuration helper (SMART_PROPS_HAMMER.md §5.2) |
| 251 | 0x7d8 | 180856ed0 | ApplyPropertyEdit(nodes, count, ..) | no override (all 87) | [D] vf29 property list + vf247 tool attrs over a node list |


**Caller pass over the [I] rows.** Every indirect call at each [I] slot's offset was listed from a capstone index of
all 97,781 `.pdata` functions, filtered to functions that also make a CMapNode-only call (IsClassName 0x770,
GetParent 0x600, GetMapDoc 0x4f8, ...) or to offsets past the last non-node vtable; the containing functions were
decompiled through ReVa (106 call sites, `+ 0xOFF` and its decimal form). 24 rows moved to [D] or [D/I] on a
caller: 52, 60, 61, 71, 72, 76-79, 83, 84, 93, 105, 142, 158, 162, 167, 169, 170, 188-191, 224 (the evidence
column names the caller).

**Second caller pass (2026-12-23, G26).** The first pass filtered callers by hand and named 41 rows no caller settles. A typed pass over
the machine code settled 29 of them: it follows, per function, which register holds a CMapNode (`this` of the 1,858 functions in the 87 map
vtables, the parent +0x198, `GetElement` results tested against the CMapNode type, the tree iterators 0x180864a30 / 0x180864f00) and lists the
indirect calls through its vtable. The datamodel library is linked into hammer.dll (0x1805b9000-0x180620000), so slots 0-3 and 7 have their
callers there. 19 of the 29 old names were wrong and are corrected in the rows ("was ..."). Two more rows (131, 132) had been read for the
cordon port already. The last six rows (14, 28, 65, 124, 133, 205) were settled on 2026-12-24 (I_CLOSED_G26_DOC.md "Recheck of the open
slots"); a second check settled **166** and corrected 14 rows (I_CLOSED_G26_DOC.md "Second check"). Rows 45-47 and 56 were closed on 2026-12-22.

Non-virtual: `CMapNode_GetParent` 1808651f0 (+0x198), `CMapNode_GetParentWorld` 180865200 (first ancestor with
IsWorld). `MapNode_Clone` 18085f920 (node, flags) creates a node of the same class through vf121's factory token
and CopyFrom (vf123); the IUndoable snapshot uses flags 3.

The IUndoable subobject sits at node+0xc8 (secondary vtable 18175bab0, 13 slots) [D]: 0 Clone = MapNode_Clone(node,3);
1 CopyFrom(src) = node->vf123(src, 1); 2 DeleteThis (releases the held handle +0x3c0, `g_pDataModel->DestroyElement`
vf 0xa0); 3 AddRef = hold a DM handle to the node (+0x3c0, count +0x3c4); 4 Release; 5 SetHeldByUndoHistory -> vf81;
6 OnUndoApplied: doc attach (180869060), helpers vf24, vf250(1), vf16(0); 7 ShouldRecord = !byte +0x364;
8 GetParent = parent's IUndoable; 9 SetParent(owner) = dynamic_cast to CMapNode then owner->AddChild(node);
10 GetIndexInParent = -1; 11 OnNotRecorded = 180891220(vf160()) (marks the document modified).

### CMapNode layout (sizeof 0x498) [D] unless noted

| off | field | evidence |
|---|---|---|
| +0x18 | element name (CUtlString) | SetName |
| +0x28 | DmElementHandle_t | `CDmElement::GetHandle` 1800897a0 |
| +0x58 | DmFileId_t | used as file id on create (root +0x58) |
| +0xa0 / +0xac / +0xb8 | origin vec3 / angles QAngle / scales vec3 | CMapPoint_InitTransform |
| +0x180 / +0x188 | CUtlVector of attached listeners (transform dependents) | SetOrigin & co. |
| +0x198 | parent CMapNode* | SetParent |
| +0x1f8 (+0x200 data, +0x218 attr*) | `children` CDmaElementArray (handles) | InitAttributes |
| +0x220 | scene object set | vf71/72/236 |
| +0x300 (+0x308 attr*) | `nodeID` int | InitAttributes |
| +0x310 | instance id path (6 inline ints then heap) | [RC NodeIdPath_Format] |
| +0x348 (+0x350 attr*) | `referenceID` uint64 | InitAttributes |
| +0x360 | randomSeed (RandomInt(0,0x7fffffff) at construction) | InitAttributes |
| +0x365 | editorOnly byte | [RC CMapNode_GetEditorOnly] |
| +0x370 | visibility state (u16 init 0x101) | InitAttributes, [RC +0x370] |
| +0x388 | cached referrer counts (-1) | InitAttributes, [RC MapNode_ReferrerCount] |
| +0x3d0 | self pointer | InitAttributes |
| +0x3f8 / +0x418 | `variableTargetKeys` / `variableNames` string arrays | InitAttributes |

CMapEntityIONode (+0x498..): +0x498 entity-list slot (-1), +0x4d0 `relayPlugData` (DmePlugList), +0x4e8
`connectionsData`. CMapInstance: +0x538 `target` handle, +0x550 resolved target, +0x55c flags 0x10101.
CMapPrefab: +0x568 `IMapFileReference` subobject (the prefab is a file reference of the file manager), +0x570
`targetMapPath`, +0x582 `loadIfNested`, +0x588 / +0x5a8 variable override names / values, +0x5c8 loaded map.
CMapWorld: +0x2e08 owning CMapDoc*, [RC] entity list +0x1828/+0x1830, name buckets +0x1840.
CMapRootElement: +0xf0 editorversion, +0x100 editorbuild, +0x110 isprefab, +0x120 m_bIsCordoning, +0x130
m_bCordonsVisible, +0x140 itemFile, +0x150 defaultcamera, +0x168 3dcameras, +0x180 world, +0x198 visbility,
+0x1b8 mapVariables, +0x1d0 rootSelectionSet, +0x1e8 m_ReferencedMeshSnapshots, +0x210 nodeInstanceData,
+0x240 / +0x248 two linked `CMapDocHistory` (0x4b8 bytes each) - the undo histories live on the root element.
CMapDoc: +0x10 IMapFileReference, +0x80 CMapRootElement*, +0x120 selection manager, +0x698 "loading" flag
(Step_LoadingMap), [RC] +0x6a0 path, +0x6b8 loaded prefab documents.

## 2. Element model: attributes per class

A map node IS a CDmElement; its serialized attributes come from two sources, in this order:

1. **DM attributes registered in `OnConstruction` (vf10)** with `CDmElement::AddExternalAttribute(name, type,
   &field)` (1805c5f50), base classes first. [D] CMapNode_InitAttributes: `nodeID`(int) `referenceID`(uint64)
   `children`(element_array, flag 0x2000) `variableTargetKeys` `variableNames`; CMapEntityIONode: `relayPlugData`
   `connectionsData`; CMapGameDataNode: `entity_properties` (EditGameClassProps), `hitNormal`,
   `isProceduralEntity`; CMapInstance: `target`; CMapPrefab: `variableOverrideNames/Values`.
2. **Embedded properties** (`hammer_embedded_properties`, a reflection table registered by vf29, e.g.
   CMapNode_RegisterEmbeddedProperties 180861b20): `origin, angles, scales, uniformScale
   (serialization_disabled), transformLocked (serialization_name of "transform locked"), transformPin,
   force_hidden, editorOnly, customVisGroup, randomSeed`, then the class's own (CMapPrefab: `targetMapPath,
   targetName, fixupEntityNames, useTargetNameAsPrefix, loadIfNested, prefabRuntimeEntity, loadAtRuntime`;
   table at 180998460). [D] for the CMapNode table, [F] for the resulting order.

Strings are C strings, whatever their bytes: a name in Latin-1 from an old map, or one that starts with a byte order mark,
is read and written back unchanged (`lib/text/utf8-bytes.ts`, 2026-12-24; before, a byte that is not UTF-8 was saved as
U+FFFD).

Type ids (in-memory and on disk, the same): 1 element, 2 int, 3 float, 4 bool, 5 string, 6 binary, 7 time,
8 color, 9 vector2, 10 vector3, 11 vector4, 12 qangle, 13 quaternion, 14 matrix, 15 uint64, 16 uint8;
arrays = base + 0x20 (`children` registers 0x21). [D] (registration) + [F] (all 330 binary files parse).

Root of a file: `CMapRootElement` (attrs [D] above plus runtime-added `show3dgrid, gridspacing,
snaprotationangle, showgrid` [F]); its `world` is a `CMapWorld` whose `children` hold the node tree.
Element types in the corpus, with attribute order as written (`(vN)` = only seen in files of those
versions; types joined with `/` when the attribute varies by file, e.g. inline element vs reference):

| element type | count | attributes in order (name type) |
|---|---|---|
| `$prefix_element$` | 261 | `asset_preview_thumbnail` binary (v40); `asset_preview_thumbnail_format` string (v40); `map_asset_references` string_array (v40); `map_subasset_reference_types` string_array (v40); `map_subasset_reference_names` string_array (v40); `map_subasset_reference_counts` int_array (v40) |
| `CDmExtraVertexData` | 7985 | `m_ExtraStreams` element_array (v40) |
| `CDmExtraVertexStream` | 7982 | `m_nDrawCallIndex` int (v40); `m_nMeshIndex` int (v40); `m_pVertexData` element (v40) |
| `CDmeDrawCallSnapshot` | 1704 | `m_Positions` vector3_array (v40); `m_Normals` vector3_array (v40); `m_Texcoords` vector2_array (v40); `m_nHash` int (v40); `m_Material` string (v40) |
| `CDmeNavData` | 137 | `settingsUseProjectDefaults` bool; `settingsTileSize` float; `settingsCellSize` float; `settingsCellHeight` float; `settingsRegionMinSize` int; `settingsRegionMergeSize` int; `settingsDetailSampleDist` float; `settingsDetailSampleMaxError` float; `settingsVertsPerPoly` int; `settingsEdgeMaxLen` int; `settingsEdgeMaxError` float; `settingsSmallAreaOnEdgeRemovalSize` float; `settingsAgentHullPreset` string; `settingsAgentHullsVDataOverride` string; `settingsAgentNumHulls` int; `settingsAgentEnabled` bool_array; `settingsAgentRadius` float_array; `settingsAgentHeight` float_array; `settingsAgentShortHeightEnabled` bool_array; `settingsAgentShortHeight` float_array; `settingsAgentCrawlEnabled` bool_array (v40); `settingsAgentCrawlHeight` float_array (v40); `settingsAgentMaxClimb` float_array; `settingsAgentMaxSlope` int_array; `settingsAgentMaxJumpDownDist` float_array; `settingsAgentMaxJumpHorizDistBase` float_array; `settingsAgentMaxJumpUpDist` float_array; `settingsAgentBorderErosion` int_array; `settingsVertexAttributeVertexNormal` bool (v35,40) |
| `CDmeNodeInstanceData` | 24345 | `vertexLightingData` color_array; `vertexLightingPositions` vector3_array; `vertexLightingNormals` vector3_array; `genericData` element (v37,40) |
| `CDmePolygonMesh` | 150645 | `vertexEdgeIndices` int_array; `vertexDataIndices` int_array; `edgeVertexIndices` int_array; `edgeOppositeIndices` int_array; `edgeNextIndices` int_array; `edgeFaceIndices` int_array; `edgeDataIndices` int_array; `edgeVertexDataIndices` int_array; `faceEdgeIndices` int_array; `faceDataIndices` int_array; `materials` string_array; `vertexData` elem:CDmePolygonMeshDataArray/element; `faceVertexData` elem:CDmePolygonMeshDataArray/element; `edgeData` elem:CDmePolygonMeshDataArray/element; `faceData` elem:CDmePolygonMeshDataArray/element; `subdivisionData` elem:CDmePolygonMeshSubdivisionData/element; `name` string |
| `CDmePolygonMeshDataArray` | 602580 | `size` int; `streams` element_array |
| `CDmePolygonMeshDataStream` | 1723087 | `standardAttributeName` string; `semanticName` string; `semanticIndex` int; `vertexBufferLocation` int; `dataStateFlags` int; `subdivisionBinding` element; `data` float_array/int_array/vector2_array/vector3_array/vector4_array; `name` string |
| `CDmePolygonMeshSubdivisionData` | 150645 | `subdivisionLevels` int_array; `streams` element_array |
| `CDmePolygonMeshSubdivisiondataBinding` | 9258 | `targetDataType` int (v37,40); `targetStreamIndex` int (v37,40); `streamSourceType` int (v37,40) |
| `CDmeReferencedMeshSnapshot` | 1421 | `m_MeshResourceName` string (v40); `m_DrawCalls` element_array (v40) |
| `CMapCable` | 161 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `relayPlugData` element (v40); `connectionsData` element_array (v40); `entity_properties` element (v40); `hitNormal` vector3 (v40); `isProceduralEntity` bool (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `transformPin` element (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `customVisGroup` string (v40); `randomSeed` int (v40); `interpolationType` int (v40); `closedLoop` bool (v40); `particleSnapshotSpacing` float (v40); `materialName` string (v40); `tintColor` color (v40); `lightingOriginName` string (v40); `numSides` int (v40); `tessellationSpacing` float (v40); `radius` float (v40); `flipFaces` bool (v40); `textureOrientation` int (v40); `textureScale` float (v40); `textureRepeatsCircumference` float (v40); `textureOffsetAlongPath` float (v40); `textureOffsetCircumference` float (v40); `collisionEnabled` bool (v40); `physicsSimplificationError` float (v40); `visOccluder` bool (v40) |
| `CMapCordon` | 1 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `transformPin` element (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `customVisGroup` string (v40); `randomSeed` int (v40) |
| `CMapDeformerLattice` | 37 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `customVisGroup` string (v40); `randomSeed` int (v40); `size` vector3 (v40); `numSegments` int (v40); `numDivisionsY` int (v40); `numDivisionsZ` int (v40); `interpolationMode` string (v40); `nodeData` element (v40) |
| `CMapDeformerPath` | 45 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `customVisGroup` string (v40); `randomSeed` int (v40); `size` vector3 (v40); `targetPath` element (v40); `start` float (v40); `end` float (v40); `maxError` float (v40) |
| `CMapDeformerSimple` | 26 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `customVisGroup` string (v40); `randomSeed` int (v40); `size` vector3 (v40); `bendAxis` string (v40); `bendAngle` float (v40); `bendPoint` float (v40); `bendRadius` float (v40) |
| `CMapEntity` | 157713 | `nodeID` int; `referenceID` uint64; `children` element_array; `variableTargetKeys` string_array; `variableNames` string_array; `relayPlugData` elem:DmePlugList/element; `connectionsData` element_array; `entity_properties` elem:EditGameClassProps/element; `hitNormal` vector3; `isProceduralEntity` bool; `origin` vector3; `angles` qangle; `scales` vector3; `transformLocked` bool; `force_hidden` bool; `editorOnly` bool; `extra_vertex_data` element (v40); `customVisGroup` string (v40); `randomSeed` int (v40); `transformPin` elem:DmElement/element (v40) |
| `CMapGroup` | 20883 | `nodeID` int (v37,40); `referenceID` uint64 (v37,40); `children` element_array (v37,40); `variableTargetKeys` string_array (v37,40); `variableNames` string_array (v37,40); `origin` vector3 (v37,40); `angles` qangle (v37,40); `scales` vector3 (v37,40); `transformLocked` bool (v37,40); `force_hidden` bool (v37,40); `editorOnly` bool (v37,40); `customVisGroup` string (v40); `randomSeed` int (v40); `deformationMode` int (v37,40); `transformPin` element (v40); `relayPlugData` element (v40); `connectionsData` element_array (v40) |
| `CMapInstance` | 2506 | `nodeID` int (v37,40); `referenceID` uint64 (v37,40); `children` element_array (v37,40); `variableTargetKeys` string_array (v37,40); `variableNames` string_array (v37,40); `relayPlugData` element (v37,40); `connectionsData` element_array (v37,40); `target` element (v37,40); `origin` vector3 (v37,40); `angles` qangle (v37,40); `scales` vector3 (v37,40); `transformLocked` bool (v37,40); `force_hidden` bool (v37,40); `editorOnly` bool (v37,40); `customVisGroup` string (v40); `randomSeed` int (v40); `tintColor` color (v37,40); `visexclude` bool (v40); `transformPin` element (v40) |
| `CMapMesh` | 144478 | `nodeID` int; `referenceID` uint64; `children` element_array; `variableTargetKeys` string_array; `variableNames` string_array; `cubeMapName` string; `lightGroup` string; `visexclude` bool; `disablemerging` bool; `renderwithdynamic` bool; `disableHeightDisplacement` bool; `fademindist` float; `fademaxdist` float; `bakelighting` bool; `precomputelightprobes` bool; `renderToCubemaps` bool; `emissiveLightingEnabled` bool; `emissiveLightingBoost` float; `disableShadows` int; `smoothingAngle` float; `tintColor` color; `renderAmt` int; `physicsType` string; `physicsGroup` string; `physicsInteractsAs` string; `physicsInteractsWith` string; `physicsInteractsExclude` string; `meshData` elem:CDmePolygonMesh/element; `physicsSimplificationOverride` bool; `physicsSimplificationError` float; `origin` vector3; `angles` qangle; `scales` vector3; `transformLocked` bool; `force_hidden` bool; `editorOnly` bool; `useAsOccluder` bool (v37,40); `lightingDummy` bool; `customVisGroup` string (v40); `randomSeed` int (v40); `keep_vertices` bool (v40); `physicsCollisionProperty` string (v40); `physicsIncludedDetailLayers` element_array (v40); `physicsMissingDetailLayers` element_array (v40); `transformPin` elem:DmElement/element (v40); `bakeLightDoubleSided` bool (v40); `rtproxyErrorScale` float (v40); `rtproxyRegularization` int (v40); `emissiveLightingMode` int (v40); `raytraceMode` int (v40); `steamaudioGeometryMode` int (v40); `rtDynamicMaterials` bool (v40) |
| `CMapNavData` | 137 | `nodeID` int; `referenceID` uint64; `children` element_array; `variableTargetKeys` string_array; `variableNames` string_array; `navData` element; `origin` vector3; `angles` qangle; `scales` vector3; `transformLocked` bool; `force_hidden` bool; `editorOnly` bool; `customVisGroup` string (v40); `randomSeed` int (v40); `transformPin` element (v40) |
| `CMapNavLink` | 30 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `relayPlugData` element (v40); `connectionsData` element_array (v40); `entity_properties` element (v40); `hitNormal` vector3 (v40); `isProceduralEntity` bool (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `locatoroffset` vector3 (v40); `navlink_type` string (v40); `width` float (v40); `locatorangles` qangle (v40); `nav_link_movement` string (v40); `nav_link_movement_reverse` string (v40); `nav_link_preview` string (v40); `nav_link_preview_reverse` string (v40) |
| `CMapOpaqueDataBlob` | 1 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `data` uint8_array (v40); `path` string (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `customVisGroup` string (v40); `randomSeed` int (v40) |
| `CMapPath` | 195 | `nodeID` int (v37,40); `referenceID` uint64 (v37,40); `children` element_array (v37,40); `variableTargetKeys` string_array (v37,40); `variableNames` string_array (v37,40); `relayPlugData` element (v37,40); `connectionsData` element_array (v37,40); `entity_properties` element (v37,40); `hitNormal` vector3 (v37,40); `isProceduralEntity` bool (v37,40); `origin` vector3 (v37,40); `angles` qangle (v37,40); `scales` vector3 (v37,40); `transformLocked` bool (v37,40); `transformPin` element (v40); `force_hidden` bool (v37,40); `editorOnly` bool (v37,40); `customVisGroup` string (v40); `randomSeed` int (v40); `interpolationType` int (v37,40); `closedLoop` bool (v37,40); `particleSnapshotSpacing` float (v37,40) |
| `CMapPathNode` | 1592 | `nodeID` int (v37,40); `referenceID` uint64 (v37,40); `children` element_array (v37,40); `variableTargetKeys` string_array (v37,40); `variableNames` string_array (v37,40); `relayPlugData` element (v37,40); `connectionsData` element_array (v37,40); `entity_properties` element (v37,40); `hitNormal` vector3 (v37,40); `isProceduralEntity` bool (v37,40); `pathNodeName` string (v37,40); `origin` vector3 (v37,40); `angles` qangle (v37,40); `scales` vector3 (v37,40); `transformLocked` bool (v37,40); `transformPin` element (v40); `force_hidden` bool (v37,40); `editorOnly` bool (v37,40); `customVisGroup` string (v40); `randomSeed` int (v40); `inTangent` vector3 (v37,40); `outTangent` vector3 (v37,40); `inTangentType` int (v37,40); `outTangentType` int (v37,40) |
| `CMapPrefab` | 250 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `relayPlugData` elem:DmePlugList/element (v40); `connectionsData` element_array (v40); `target` element (v40); `variableOverrideNames` string_array (v40); `variableOverrideValues` string_array (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `customVisGroup` string (v40); `randomSeed` int (v40); `tintColor` color (v40); `visexclude` bool (v40); `targetMapPath` string (v40); `targetName` string (v40); `fixupEntityNames` bool (v40); `useTargetNameAsPrefix` bool (v40); `loadIfNested` bool (v40); `prefabRuntimeEntity` bool (v40); `loadAtRuntime` bool (v40); `transformPin` elem:DmElement/element (v40) |
| `CMapRootElement` | 391 | `isprefab` bool; `editorbuild` int; `editorversion` int; `itemFile` string; `defaultcamera` elem:CStoredCamera/element; `3dcameras` elem:CStoredCameras/element; `world` elem:CMapWorld/element; `visbility` elem:CVisibilityMgr/element; `mapVariables` elem:CMapVariableSet/element; `rootSelectionSet` elem:CMapSelectionSet/element; `m_ReferencedMeshSnapshots` element_array; `m_bIsCordoning` bool; `m_bCordonsVisible` bool; `nodeInstanceData` element_array; `showgrid` bool (v37,40); `snaprotationangle` int (v37,40); `gridspacing` float (v37,40); `show3dgrid` bool (v37,40); `TweakedHoldAnimation` int (v40) |
| `CMapSelectionSet` | 485 | `children` element_array; `selectionSetName` string; `selectionSetData` element; `setType` int (v40) |
| `CMapSmartProp` | 1221 | `nodeID` int (v37,40); `referenceID` uint64 (v37,40); `children` element_array (v37,40); `variableTargetKeys` string_array (v37,40); `variableNames` string_array (v37,40); `shapeReferences` element_array (v37,40); `collsiionPropertyOverride` string (v40); `origin` vector3 (v37,40); `angles` qangle (v37,40); `scales` vector3 (v37,40); `transformLocked` bool (v37,40); `transformPin` element (v40); `force_hidden` bool (v37,40); `editorOnly` bool (v37,40); `customVisGroup` string (v40); `randomSeed` int (v40); `smartPropFilename` string (v37,40); `tintColor` color (v37,40); `evaluationLocked` bool (v37,40); `constrainToPrefab` bool (v37,40); `alpha` int (v37,40); `cullDistance` float (v37,40); `fadeStartDistance` float (v37,40); `lightingOriginName` string (v37,40); `disableShadows` int (v37,40); `bakedLigthtingMode` int (v37,40); `lightmapScaleBias` int (v37,40); `bakeLightingDoubleSided` bool (v37,40); `emissiveLightingEnabled` bool (v40); `emissiveLightingBoost` float (v40); `collisionMode` int (v37,40); `collisionPropertyOverride` string (v40); `isVisOccluder` bool (v37,40); `renderToCubeMaps` bool (v37,40); `disabledInLowQuality` bool (v37,40); `bakeToWorld` bool (v37,40); `disableMerging` bool (v37,40); `renderWithDynamic` bool (v37,40); `nodeData` element (v37,40); `lightingGroup` string (v40); `precomputeLightProbes` bool (v40); `detailGeometry` bool (v40); `emissiveLightingMode` int (v40) |

CMapSmartProp in this build [D 2026-12-11]: vf10 0x1809bb530 = the CMapNode set only; vf29 0x1809bb700 = the CMapNode
embedded set, then CMapSmartProp::AddToolAttrs 0x1809ce390 (smartPropFilename, tintColor, evaluationLocked, constrainToPrefab,
shapeReferences, alpha, cullDistance, fadeStartDistance, lightingOriginName, disableShadows, bakedLigthtingMode,
lightmapScaleBias, bakeLightingDoubleSided, emissiveLightingEnabled, emissiveLightingBoost, collisionMode,
collisionPropertyOverride, isVisOccluder, renderToCubeMaps, disabledInLowQuality, bakeToWorld, disableMerging,
renderWithDynamic), then nodeData. 20261112 has no emissiveLightingMode / lightingGroup / precomputeLightProbes /
detailGeometry / collsiionPropertyOverride strings: those corpus variants come from other builds. Constructor 0x1809c2ad0
defaults match every unedited corpus value. Port: `lib/vmap/smart-prop-element.ts` (with nodeData, `smart-prop-node-data.ts`); test `smart-prop-element.test.ts`.
CMapPhysicsPin [D 2026-12-16]: vf10 0x180b38a60 = CMapNode_InitAttributes, then AddExternalAttribute targetBodyName
(string), targetOffset (vector3), constrainRotation (bool), rigidConstraint (bool); vf29 0x180b38bd0 = the CMapNode
embedded set, then 0x180b39e90, whose three embedded properties ("Offset", "Constrain Rotation", "Rigid Constraint")
carry `serialization_disabled`. So a pin is written node set, the four pin attributes, then the transform block.
Port: `lib/vmap/physics-pin-data.ts`; test `physics-pin-data.test.ts` (I_CLOSED_G22_CORE.md §3).
| `CMapStaticOverlay` | 6167 | `nodeID` int (v37,40); `referenceID` uint64 (v37,40); `children` element_array (v37,40); `variableTargetKeys` string_array (v37,40); `variableNames` string_array (v37,40); `cubeMapName` string (v37,40); `lightGroup` string (v40); `visexclude` bool (v37,40); `disablemerging` bool (v37,40); `renderwithdynamic` bool (v37,40); `disableHeightDisplacement` bool (v37,40); `fademindist` float (v37,40); `fademaxdist` float (v37,40); `bakelighting` bool (v37,40); `precomputelightprobes` bool (v40); `renderToCubemaps` bool (v37,40); `emissiveLightingEnabled` bool (v37,40); `emissiveLightingBoost` float (v37,40); `disableShadows` int (v37,40); `smoothingAngle` float (v37,40); `tintColor` color (v37,40); `renderAmt` int (v37,40); `physicsType` string (v37,40); `physicsGroup` string (v37,40); `physicsInteractsAs` string (v37,40); `physicsInteractsWith` string (v37,40); `physicsInteractsExclude` string (v37,40); `meshData` elem:CDmePolygonMesh/element (v37,40); `physicsSimplificationOverride` bool (v37,40); `physicsSimplificationError` float (v37,40); `projectionTargets` int_array (v37,40); `useAsOccluder` bool (v40); `origin` vector3 (v37,40); `angles` qangle (v37,40); `scales` vector3 (v37,40); `transformLocked` bool (v37,40); `force_hidden` bool (v37,40); `editorOnly` bool (v37,40); `renderOrder` int (v37,40); `disabledInLowQuality` bool (v37,40); `projectionFar` float (v37,40); `projectOnBackFaces` bool (v37,40); `backFacingAngle` float (v37,40); `projectionMode` int (v37,40); `customVisGroup` string (v40); `randomSeed` int (v40); `lightingDummy` bool (v37,40); `keep_vertices` bool (v40); `physicsCollisionProperty` string (v40); `useBaseNormals` bool (v40); `MaterialAdjustmentParamsStruct` elem:DmElement/element (v37,40); `physicsIncludedDetailLayers` element_array (v40); `physicsMissingDetailLayers` element_array (v40); `transformPin` elem:DmElement/element (v40); `bakeLightDoubleSided` bool (v40) |
| `CMapVariableSet` | 391 | `variableNames` string_array; `variableValues` string_array; `variableTypeNames` string_array; `variableTypeParameters` string_array; `m_ChoiceGroups` element_array; `variableEditorOverrides` string_array (v40); `variableGroupNames` string_array (v40); `variableAndChoiceOrder` int_array (v40); `variableLocatorScales` float_array (v40) |
| `CMapWorld` | 391 | `nodeID` int; `referenceID` uint64; `children` element_array; `variableTargetKeys` string_array; `variableNames` string_array; `relayPlugData` elem:DmePlugList/element; `connectionsData` element_array; `entity_properties` elem:EditGameClassProps/element; `nextDecalID` int; `fixupEntityNames` bool; `mapUsageType` string; `origin` vector3; `angles` qangle; `scales` vector3; `transformLocked` bool; `force_hidden` bool; `editorOnly` bool; `customVisGroup` string (v40); `randomSeed` int (v40); `transformPin` elem:DmElement/element (v40) |
| `CMapWorldLayer` | 4 | `nodeID` int (v40); `referenceID` uint64 (v40); `children` element_array (v40); `variableTargetKeys` string_array (v40); `variableNames` string_array (v40); `worldLayerName` string (v40); `origin` vector3 (v40); `angles` qangle (v40); `scales` vector3 (v40); `transformLocked` bool (v40); `transformPin` element (v40); `force_hidden` bool (v40); `editorOnly` bool (v40); `customVisGroup` string (v40); `randomSeed` int (v40); `deformationMode` int (v40) |
| `CObjectSelectionSetDataElement` | 94 | `selectedObjects` element_array (v37,40) |
| `CStoredCamera` | 832 | `position` vector3; `lookat` vector3 |
| `CStoredCameras` | 391 | `activecamera` int; `cameras` element_array |
| `CVisibilityMgr` | 385 | `nodeID` int; `referenceID` uint64; `children` element_array; `variableTargetKeys` string_array; `variableNames` string_array; `nodes` element_array; `hiddenFlags` int_array; `origin` vector3; `angles` qangle; `scales` vector3; `transformLocked` bool; `force_hidden` bool; `editorOnly` bool; `customVisGroup` string (v40); `randomSeed` int (v40); `transformPin` elem:DmElement/element (v40) |
| `DmeConnectionData` | 33035 | `outputName` string (v37,40); `targetType` int (v37,40); `targetName` string (v37,40); `inputName` string (v37,40); `overrideParam` string (v37,40); `delay` float (v37,40); `timesToFire` int (v37,40) |
| `DmePlugList` | 162845 | `names` string_array; `dataTypes` int_array; `plugTypes` int_array; `descriptions` string_array |
| `DmeVertexData` | 7982 | `vertexFormat` string_array (v40); `jointCount` int (v40); `flipVCoordinates` bool (v40); `VertexPaintBlendParams` vector4_array (v40); `VertexPaintBlendParamsIndices` int_array (v40); `PerVertexLighting` vector4_array (v40); `PerVertexLightingIndices` int_array (v40); `VertexPaintTintColor` vector4_array (v40); `VertexPaintTintColorIndices` int_array (v40) |

Also: generic `DmElement` (74 attribute names: transformPin records `name, referenceName,
targetReferenceID, offsetOrigin, offsetAngles, pinAngles, twoWay`; smart-prop parameter blocks; material
override tables), `EditGameClassProps` (entity keyvalues: 1631 distinct key names, all `string`, except
element-valued keys) - its attribute names are the FGD keys, `classname` first. [F]

## 3. .vmap files: DMX encodings

Header line (ASCII, `\n` then NUL in binary): `<!-- dmx encoding binary 9 format vmap 40 -->` or
`<!-- dmx encoding keyvalues2 4 format vmap 40 -->`. Writer: `CMapFileManager::WriteDmxFile` 180981ac0
picks `"keyvalues2"` when encoding == 1 else `"binary"`, format `"vmap"` [D]. The serializers are the
datamodel's `CDmSerializerBinary` (vtable 1816ca8b0) and `CDmSerializerKeyValues2` (1816ca218).

**Binary 9** [F, every corpus file parses with `tools/vmap/dmx_read.py`; the ordering rules below are
checked by `tools/vmap/check_order.py`]:
1. header string + NUL;
2. `int32 prefixElementCount` (1); per prefix element `int32 attrCount`, attributes with inline names
   (`cstring name, u8 type, value`; strings inline). The prefix element carries
   `asset_preview_thumbnail` (binary JPEG), `asset_preview_thumbnail_format` ("jpg"),
   `map_asset_references`, `map_subasset_reference_types/_names/_counts` [F; RC MapDoc_BuildSubassetReferences];
3. string table: `int32 n`, n cstrings;
4. `int32 elementCount`; per element `int32 typeStr, int32 nameStr, 16-byte GUID`;
5. per element, in the same order: `int32 attrCount`, then `int32 nameStr, u8 type, value`. Scalars little
   endian raw (bool/uint8 1 byte, int/float/time/color 4, vec2 8, vec3/qangle 12, vec4/quat 16, matrix 64,
   uint64 8); `string` = int32 string-table index; `binary` = int32 len + bytes; `element` = int32 element
   index (-1 null, -2 followed by a GUID string for an external reference); arrays = int32 count then
   values, where string arrays hold INLINE cstrings.

Ordering rules (needed for byte parity, [F] verified exactly on 5 files incl. a 40,726-element map):
- **Element order** = preorder DFS from the root, following each element's attributes in REVERSE creation
  order, element arrays in index order, each element once. The prefix element is reached as if it were the
  root's last attribute `$prefix_attribute$` (it is element #1).
- **String table** = for each element in element order: type name, element name, then its attribute names in
  reverse creation order with each `string` value right after its attribute name; first occurrence only.
  `name` (attribute 0 of every element, written in the header not the body) and `$prefix_attribute$` appear
  in it.
- **Body attribute order** = creation order (forward), `name` omitted.

**keyvalues2 4** [F]: CRLF line ends, tab indents; top level is `"$prefix_element$"` then the root
`"CMapRootElement"` blocks; each block `{` with `"id" "elementid" "<guid>"` first, then
`"name" "type" "value"` lines in creation order; inline sub-elements as `"attr" "Type"` + block + blank line;
arrays as `"attr" "type_array" ` (trailing space) then `[` items `,`-separated `]`; empty element refs
`"element" ""`; uint64 as `0x..` hex; bool `"0"/"1"`; vectors space-separated. `SaveAsText`
(`CHammerApp::Cmd_SaveAsText` 180125220) offers `*.vmap.txt` and calls `CMapDoc_SaveReferenceAs(ref, 1, path)`.
Which elements are top-level [D 2026-12-16]: CDmSerializerKeyValues2 vf5 0x1806112e0 builds a dictionary
(0x18061a710) from the root: first visit = root flag (flat mode or the root) and count 1, then the element / element
array attributes in attribute-list order (newest first; flag bits 7 / 17 skipped; other file ids not entered); a repeat
visit sets the root flag and counts. Roots are written top level in first-visit order; an element attribute whose
target is a dictionary non-root is written inline (0x18061dd90 / 0x1806132f0), any other as `"element" "<guid>"`; the
`"id"` line is written unless keyvalues2_noids (+0xa0 == 2) and count ≤ 1. Port: `lib/dmx/keyvalues2.ts` `writeKv2`
(I_CLOSED_G22_CORE.md §4).

## 4. Load and save flow

| address | name | what | ev |
|---|---|---|---|
| 180133ca0 | CHammerEditorSession::OpenDocument | session vf6: 'Begin loading file', VMF goes to CVMFtoVMAP | [D] strings |
| 180886c40 | Step_LoadingMap | "Hammer Map File Load", sets doc +0x698, `CMapFileManager::OpenReference(mgr, doc, path)` | [D] |
| 18097fa90 | CMapFileManager::OpenReference | find/add file entry (18097e680 / 18097e2b0), LoadFile, drop entry on failure | [D] |
| 18097fbf0 | CMapFileManager::LoadFile | reuses an already loaded copy (`CopyMapDataFromReference` 18097e0d0); else `.vmf` refused; `g_pDataModel->RestoreFromFile` (vf 0x190); root must IsA CMapRootElement with a world (+0x180); header format != "vmap" -> warning "upconverted from an unspecified format" | [D] |
| 180628dc0 | CDmFormatUpdater_vmap::Update | datamodel calls it during unserialize with the header version; current version 40 (180628db0) | [D] |
| 180980ce0 | CMapFileManager::ReloadFile | "Updating references to file", destroy copies, LoadFile | [D] |
| 180163b80 | Hammer_SaveMapFiles | modified references (18097f990), autosave bookkeeping, P4 checkout prompt, then SaveFile | [D] strings |
| 1809809f0 | CMapFileManager::SaveFile | (ref, encoding, path) -> WriteDmxFile; saved serial = load serial | [D] |
| 180981ac0 | CMapFileManager::WriteDmxFile | `IMapFileReference` vf0 pre-save, mkdir, `g_pDataModel->SaveToFile(path, 0, enc, "vmap", root)` (vf 0x188), vf1 post-save; result 0 ok, 1 fail, 2 file >= 2 GiB | [D] |
| 180890c80 | CMapDoc_SaveReferenceAs | used by SaveAsText (encoding 1) | [D] |
| 180128600 | CHammerApp_AutosaveTick | toolframework autosave manager; files `<name>.vmap_autosave` in the autosave dir (`_autosave`, `recovered_autosave`, '*.*_autosave' strings at 181a47918..) | [D] |

File manager entry (0x38 bytes) [D]: `+0 CUtlString path, +8 int refCount, +0x10 refs (0x20 each: {IMapFileReference*
owner, root handle, uint64 loadSerial, bool}), +0x20 load serial, +0x28 saved serial`.

### Format versions and upgrade steps (g_VmapUpdateSteps 1821b73f0) [D]

`Update(root, v)` runs steps `[v-1 .. 38]`; step i turns version i+1 into i+2. A v35 file runs the last five.
Generic steps call `DmxUpdate_VisitAllElements(visitor, root, set)` (180640fc0).

| step | fn | what (strings in the visitor) |
|---|---|---|
| v1->v2 | 180089680 | no-op (return true) |
| v2->v3 | 180643ab0 | rename element type MapClass -> MapNode |
| v3->v4 | 180644330 | CMapMesh `baseStates` |
| v4->v5 | 18062a6a0 (visitor 18064c490) | CVisibilityMgr, hiddenFlags, nodes |
| v5->v6 | 18062a760 (visitor 18064c900) | CHammerMesh, CMapMesh, CMapSolid, baseStates, dmemesh, flipVCoordinates |
| v6->v7 | 18062a820 (visitor 18064cc30) | CMapRootElement, CMapSelectionSet, RootSelectionSet, children, rootSelectionSet, world |
| v7->v8 | 18062a8e0 (visitor 18064d090) | CDmExtraVertexStream, CDmePolygonMeshDataStream, VertexPaintBlendParams, m_pVertexData, semanticName |
| v8->v9 | 18062a9a0 (visitor 18064d410) | CImagePlaneNode, CManifestInstance, CMapCordon, CMapEntity, CMapGameDataNode, CMapGroup, CMapMesh, CMapPrefab, CMapTerrain, CMapTerrainCell |
| v9->v10 | 18062aa60 (visitor 18064d800) | CMapEntity, CMapPrefab, CMapWorld, connections, connectionsData, entity_properties, variableOverrideKeys, variableOverrideNames, variableOverrideValues |
| v10->v11 | 18062ab20 (visitor 1806445f0) | %d %d %d %d, CMapEntity, bouncescale, classname, entity_properties, light, light_directional, light_omni, light_sun |
| v11->v12 | 18062abe0 (visitor 180644a00) | .vmat, CMapEntity, classname, entity_properties, env_sky, skyname |
| v12->v13 | 18062aca0 (visitor 180644c30) | %d %d %d, %d %d %d %d, CMapEntity, _light, brightness, classname, color, entity_properties, light_directional, light_omni |
| v13->v14 | 18062ad60 (visitor 180645030) | CMapEntity, CMapRootElement, entity_properties, gridspacing, spawnFlags |
| v14->v15 | 18062ae20 (visitor 180645270) | CDmeDotaTileGrid, cellConfiguration, cellsNodeID |
| v15->v16 | 18062aee0 (visitor 180645700) | CMapGroupProxy, CMapTileProxy, nodeID, targetGroup, targetGroupNodeID, targetTileSet, targetTileSetNodeID |
| v16->v17 | 18062afa0 (visitor 1806459f0) | CDmeDotaTileGrid, CDmePolygonMeshDataStream, VertexPaintTintColor, baseLayer, blendColor, defaultLayer, semanticName |
| v17->v18 | 18062b060 (visitor 180645e90) | CDmeDotaTileGrid, blendMaxPathOpacity, blendTransition, blendTransitionAndPath |
| v18->v19 | 180642a90 | root `world` children |
| v19->v20 | 18062b120 (visitor 1806460c0) | CMapEntity, box_maxs, box_mins, boxproject_maxs, boxproject_mins, classname, entity_properties, env_cubemap_box |
| v20->v21 | 180642f40 | CMapProxyInstance, hiddenFlags, nodes, visbility |
| v21->v22 | 180643160 | children, world |
| v22->v23 | 18062b1e0 (visitor 180646290) | %s:%s, CMapVariableSet, variableSubTypes, variableTypeNames, variableTypes (ported on load: `lib/vmap/upgrade-variable-types.ts`) |
| v23->v24 | 18062b2a0 (visitor 180646620) | CMapEntity, castshadows, classname, entity_properties, fog_lighting, light_environment, light_omni, light_ortho, light_spot, volumefogenabled |
| v24->v25 | 18062b360 (visitor 180646980) | CMapEntity, classname, entity_properties, info_particle_system, snapshot_file, vsnap |
| v25->v26 | 18062b420 (visitor 180646ba0) | CMapEntity, CMapPrefab, CMapWorld, connectionsData, targetType |
| v26->v27 | 18062b4e0 (visitor 180646e60) | CMapEntity, ambientcolor2, ambientcolor3, classname, ent_dota_lightinfo, entity_properties, env_global_light, shadow_color_day, shadow_color_night, shadow_secondary_color_day |
| v27->v28 | 180643550 | CMapWorld / CMapDotaTileGrid restructuring |
| v28->v29 | 18062b5a0 (visitor 1806470b0) | CMapMesh, physicsSimplificationError, physicsSimplificationOverride |
| v29->v30 | 18062b660 (visitor 180647270) | CMapCable, CMapPath, CMapPathNode, CTrajectoryPath, CTrajectoryPathNode, autoTime, auto_time, cable_static, classname, constrainVelocity |
| v30->v31 | 18062b720 (visitor 180648620) | CMapMesh, CMapMeshBase, CMapStaticOverlay, CMapTileMesh, disableShadows, disableShadows2 |
| v31->v32 | 18062b7e0 (visitor 1806488e0) | CMapEntity, cannotgravitygrab, cannotgravitypunt, classname, enablemotionongravitygrab, enableuseoutput, entity_properties, func_physbox, spawnflags |
| v32->v33 | 18062b8a0 (visitor 180648c80) | CMapEntity, cannotgravitygrab, classname, disablemultiplegravitygrab, enablemotionongravitygrab, enableuseoutput, entity_properties, gravity_grab_priority, gravitygrabignoremassandsize, spawnflags |
| v33->v34 | 18062b960 (visitor 180649270) | CMapEntity, cannotgravitygrab, classname, disablemultiplegravitygrab, enablemotionongravitygrab, enableuseoutput, entity_properties, gravity_grab_priority, gravitygrabignoremassandsize, spawnflags |
| v34->v35 | 18062ba20 (visitor 180649710) | CMapEntity, disableinlowquality, entity_properties |
| v35->v36 | 18062bae0 (visitor 1806498d0) | CMapEntity, can_override_npc_state, classname, continue_on_death, entity_properties, hide_debug_complaints, high_priority, no_interrupts, no_teleport_at_end, repeatable |
| v36->v37 | 18062bba0 (visitor 180649ee0) | CMapEntity, classname, eFast, eMoveWithGait, eSlow, eTeleport, eWait, eWaitFacing, entity_properties, m_fMoveTo |
| v37->v38 | 18062bc60 (visitor 18064a0f0) | %d %d %d %d, attenuation0, attenuation1, attenuation2, brightness, brightnessscale, classname, color, entity_properties, light_spot |
| v38->v39 | 180643ae0 | worldspawn targetname `prefab_root`, `prefab_has_runtime_entity_by_default`, targetName fixups on CMapWorld / DmeConnectionData |
| v39->v40 | 18062bd20 (visitor 18064c2f0) | CMapPathNode, classname, entity_properties, node_name, pathNodeName, path_node_particle_rope |

The step names are `VmapUpdate_v<from>_to_v<to>` in the JSON.

**prefab_root threshold, settled for this build** [D]: `CDmFormatUpdater_vmap::Update` (180628dc0) fails when
the file version is above GetCurrentVersion (180628db0, `mov eax, 0x28` = 40), then starts at table index
`max(v-1, 0)` and calls entries until the null at index 39 (1821b7528), stopping on the first false. The
`prefab_root` / `prefab_has_runtime_entity_by_default` / `targetName` strings (1816d0ea8, used at 180643e45 and
180644041) all sit in the function at table index 37 (1821b7518 -> 180643ae0). Index 37 runs when `v-1 <= 37`,
so **every file of version 38 or lower gets the prefab_root step, and 39 and 40 do not**: it is the v38->v39
upgrade. source2-compiler's "older than 38" (`MapDoc_UpgradeTo38`) is one version low for this build. The `v` handed to Update is the header's
version, unchanged [D]: `CDataModel::Unserialize` (1805c39d0) reads the header through 1805c1370 into a contiguous
record {encoding name[64], encoding version, format name[64] (`local_5e4`), format version (`local_5a4`)}, refuses a
format newer than the updater's current version ("Unserialize: File format newer than executable's!"), then calls
the serializer's vf6 with (buffer, encoding, encodingVersion, formatName, formatVersion, fileId, conflict, &root).
`CDmSerializerBinary::Unserialize` (vtable 1816ca8b0 slot 6 = 180614fa0) ends in
`g_pDataModel` vf44 (0x160) with (formatName, formatVersion, fileId, conflict, ...). `CDataModel::UpdateUnserializedElements`
(vf44, 1805c4e90) sends encoding-style names (`binary_v`, `sfm_v`, `keyvalues2_v`, `keyvalues2_flat_v`) to the
legacy updater (vf 0x178); for "vmap" it calls `FindFormatUpdater` (vf 0x180) and then the updater's slot at +0x28,
which is `CDmFormatUpdater_vmap::Update` (180628dc0 sits at 1816cda50; the vtable starts at 1816cda28, so
GetCurrentVersion 180628db0 is at +0x18, the slot Update itself calls), with (ppRoot, formatVersion).
Corpus effect: the 41 v35 files and the 4 v37 files
all get it.

## 5. Node factory (mapnodefactory.cpp)

Element types are created by the datamodel's `CDmElementFactory<T>` (209 types, `docs/data/dm_element_types.json`):
the DMX type name IS the C++ class name (`CMapEntity`, `CMapMesh`, ...), so unserialize needs no mapping.
`mapnodefactory` is the editor-side registry for creating nodes from the UI [D]:
static initialisers push `{descFn, next}` onto `g_pMapNodeFactoryList` (1824d9538, 173 refs);
`CMapNodeFactory::BuildRegistry` (0x18099d070 in 20261112) resolves parents. A descriptor (`CMapNodeFactoryDesc::Init`
18099ce60) holds `+0 type token, +0x10 parent type token, +0x20 parent desc*, +0x38 bool, +0x40 createFn,
+0x50 display name, +0x58/+0x5c tags`. Example `MapNodeFactoryDesc_CMapPath` (18081a750): CMapPath under
CMapEntity, display "Path", create `CMapPath_FactoryCreate` (1808186c0 = `g_pDataModel->CreateElement(sym,
name, fileId)` + node init).

## 6. Prefabs and instances

- `CMapInstance.target` references a `CMapGroup` elsewhere in the same map (element ref). `CMapPrefab` is a
  `CMapInstance` whose content is another .vmap: `targetMapPath`. [D][F]
- `CMapPrefab::LoadTargetMap` (Step_LoadingPrefab 18099a1f0) [D]: skipped if loaded (+0x5c8), no path,
  or nested deeper than one level without `loadIfNested`; else `CMapFileManager::OpenReference(prefab+0x568,
  path)`, falling back to `maps/error.vmap`. The prefab map is loaded as its own root/world through the same
  file manager, so one prefab file loaded by several placements is shared (CopyMapDataFromReference).
- Variables: a node's `variableTargetKeys/variableNames` bind its keys to map variables (`CMapVariableSet` on
  the root: `variableNames, variableValues, variableTypeNames, variableTypeParameters, m_ChoiceGroups, ...`);
  a prefab placement overrides them with `variableOverrideNames/Values`. [F]
- Collapse / bake [RC, same source]: `MapDoc_BakeInstances` rounds collapse every instance-typed node until
  none is left; a collapse clones the target subtree (`MapNode_Clone`) and adds it under the instance's parent
  via vf57 AddChild; `fixupEntityNames` prefixes with `targetName`; `loadAtRuntime` prefabs are skipped.
  See source2-compiler `docs/ENTITIES.md` "Instances" / "Prefabs" (exact on Valve compiles).

## 7. Undo

Two layers [D]:
- **Datamodel** `CUndoManager` (switched off by Hammer at start-up, see 7a): every attribute write made while undo is enabled creates an `IUndoElement`
  (`CUndoAttributeSetValueElement<T>`, `CUndoArrayAttribute*`, `CUndoAttributeArrayInsertBefore/RemoveElement/
  CopyAll`, `CUndoAttributeAddRemove`, `CUndoCreateElement`, `CUndoDestroyElement`, `CUndoAttributeRenameElement`),
  instantiated per type (`E` element handles, `H` int, `M` float, Vec2/3/4, QAngle, Quaternion, VMatrix,
  Color, DmeTime, CUtlSymbolLarge strings, CUtlBinaryBlock, `_K` uint64, `_N` bool). An element stores the
  element handle (+0x30), attribute name (+0x28), old (+0x34) and new (+0x38) values; Undo writes old, Redo
  new, skipping read-only (flag 0x40) attributes. `PushUndo(desc, redoDesc, chain)` / `PopUndo` nest (depth +0x54);
  the outermost push sets a start flag, and `AddUndoElement` marks the FIRST element of the stream with
  `SetEndOfStream(1)` (the boundary seen when undoing backwards). When the outermost pop finds the same
  nonzero chain id as the previous stream (+0x88 == +0x8c), it clears that boundary marker so the two streams
  undo as one - this is how drags coalesce.
- **Editor** `CUndoHistory` / `CMapDocHistory` (vtables 181a5b450 / 181766e00): groups of IUndoElements per
  document. The root element owns two linked histories (+0x240/+0x248); `CMapDocHistory::AddUndoElement`
  routes an element to the history of the document owning the changed node, so prefab edits undo in their
  own file.
- `CDependencyGraph` (datamodel/dependencygraph.cpp: Reset 18061f6c0, Cleanup 18061e350, FindAttrNode
  18061e940) orders operator re-evaluation after attribute changes; not needed for file parity.

### 7a. The datamodel's own undo path, and why Hammer does not use it [D unless noted]

The `CUndoManager` lives inside `CDataModel` at +0xf0. The undo slots of `CDataModel` (vtable 1816c4648, 141 slots)
are thin wrappers over it:

| CDataModel slot | off | impl | what |
|---|---|---|---|
| 63 | 0x1f8 | 1805c3270 | SetUndoEnabled(bool): mgr+0x84 bit 3 set (18060ef50) / cleared (18060eef0) |
| 64 | 0x200 | 1805c0660 | IsUndoEnabled: byte +0x174 (= mgr+0x84) bit 3 |
| 65 | 0x208 | 1805c3520 | UndoEnabledForElement(elem): IsUndoEnabled and elem and elem fileId (+0x58) != -1 |
| 66, 67 | 0x210, 0x218 | 1805bb640 | CanUndo (18060f280) |
| 68 | 0x220 | 1805bb630 | CanRedo (18060f270) |
| 69 | 0x228 | 1805c3430 | StartUndo(desc, redoDesc, chain) = PushUndo 18060f6c0 |
| 70 | 0x230 | 1805be8e0 | FinishUndo = PopUndo 18060f5d0 (notifies when it closed a stream) |
| 71 | 0x238 | 1805ba430 | AbortUndoableOperation (inlined Undo of the open stream, 18060ebf0) |
| 75 / 76 | 0x258 / 0x260 | 1805c34b0 / 1805c1530 | Undo / Redo (gated on CanUndo / CanRedo) |
| 78 | 0x270 | 1805bbaa0 | ClearRedo: WipeRedo 18060ff30, then 18060fdc0, dirty flag +0x188 \|= 0x10 |
| 4 | 0x20 | 1805c3290 | IAppSystem::Shutdown [D] (2026-12-11, 20261112 0x1805c32a0; was [I] "reads and sets the enabled flag around the wipe"): WipeRedo(+0xf0); saves IsUndoEnabled (vf64) and calls SetUndoEnabled(false) (vf63) around the flush 0x1805bd970 of elements marked for deletion, which runs only when +0x188 bit 0x10 is set and then clears it; restores the saved flag; warns "CDataModel:  %i elements left in memory!!!" when vf 0x1d8 (element count) > 0; clears the element table (+0x58, 0x1805c1100) and frees +0x10 unless externally owned (+0x1c & 0xc0000000); WipeUndo last. No browser counterpart (app shutdown) |
| 82 | 0x290 | 1805bb070 | AddUndoElement = 18060ee50 |

Attribute writers ask it per write: every `CDmAttribute::SetValue_*` (e.g. 1805cea86 in SetValue_float) calls
vf65 UndoEnabledForElement, and only then builds a `CUndoAttributeSetValueElement<T>` and calls vf82. Element
creation and destruction are `CUndoCreateElement` / `CUndoDestroyElement` (vtables 1816c5590 / 1816c5620; slot 0
Undo, 1 Redo): re-creating an element calls the element's CDmElement vf12 (1805c1570), destroying it vf13
(1805c1600). Every map class leaves vf12/vf13 empty.

**Hammer turns it off at start-up and never turns it on for map edits.** `CHammerApp::AppInit` calls
`g_pDataModel->SetUndoEnabled(false)` (180126515, `xor edx, edx`). The other Hammer-side callers only save and
restore the flag around internal work: 180b672b2 reads IsUndoEnabled, forces it off while it builds the
`$prefix_attribute$` element, and restores it at 180b67589; 1808937a0 (read at 180893829, restore at 1808943bb)
and 1806968e9 (restore at 1806969ce) also put back a saved value.
`StartUndo("CloneObjects")` / `FinishUndo` brackets the clone routine (18087cf8e / 18087df3f), but with undo
disabled no element is added, so the bracket only nests. No attribute undo element is ever recorded for a map
node.

What Hammer records instead is a snapshot of the whole node through its **IUndoable** subobject (node+0xc8,
section 1): `CUndoHistory::RecordState(node)` clones it (`MapNode_Clone(node, 3)`, a real CMapNode element of the
same class), holds a DM handle to the clone (IUndoable AddRef), and on undo the live node takes the clone's state
through `vf123 CopyFrom(clone, 1)`, then IUndoable OnUndoApplied runs (doc re-attach, helpers, vf250(1),
vf16(0)). Creation and removal are history entry types 1/2 (APP §6), which re-parent through IUndoable
SetParent = AddChild. `CUndoHistory`'s own gate is `g_bUndoEnabled` (18221e248, `.data`, initialised to 1, read
by six CUndoHistory functions, no direct writer found), separate from the datamodel flag.

So for parity the datamodel undo needs no port: an edit is "snapshot the node (clone), mutate, restore by
CopyFrom", grouped and chained by CUndoHistory (APP §6), with the per-document routing of CMapDocHistory above.

## 8. Clipboard, paste, VMF import

- `CHammerClipboard` (vtable 181791dd8, 0x50 bytes) [D]: `SetData` (vf2) keeps the copy-time work plane to-world (+8..+0x34, doc+0xdcc; not bounds: TOOLBAR.md Appendix G §2), the paste-under-cursor flag (+0x38),
  the source world handle (+0x40) and copies the selection into a private `CMapWorld` (+0x3c) created in its
  own DmFileId (+0x44); `CHammerClipboard_AddNode` (1809f1920) = clipboard world AddChild. Hammer does not
  put map data on the OS clipboard ("TODO: Hammer clipboard data on the system clipboard").
- Paste: `CMapDoc::Paste` 1808888a0 -> 18088a780 ("Paste" undo scope; "Clipboard does not contain any objects
  that can be pasted into the map."), `CMapDoc::PasteSpecial` 18088b7a0. The placement under the cursor that
  follows: TOOLBAR.md Appendix G (20261112 addresses).
- VMF: `CVMFtoVMAP::ConvertFile` 181531340 (entry from OpenDocument), `CVMFtoVMAP::ConvertTopLevel` 181531720
  (needs versioninfo, viewsettings, cameras, visgroups, world). The file manager itself refuses .vmf.

## 9. Datamodel helpers used above

`CDmElement::AddExternalAttribute` 1805c5f50, `CDmaStringArray::Init` 1805e2350,
`CDmAttribute::SetElementTypeSymbol` 1805fd080, `CDmElement::FindAttribute` 1805c74c0,
`CDataModel::CreateElement` 1805bbb50. `g_pDataModel` (PTR 1821b6968) slots seen: 0x98 CreateElement,
0xa8 GetElement(handle) 1805befb0, 0x188 SaveToFile, 0x190 RestoreFromFile, 0x1a8 GetSymbol(string) 1805bf950, 0x300 FindFile,
0x3f8 symbol->string 1805bfa00 (the symbol's text, "" for none) [D 2026-12-24, vtable 1816c4648 of build 20261112].

## Browser port notes

What must be reproduced exactly to write a .vmap Hammer reads back identically (and to diff byte-for-byte):
1. **Both encodings.** Read binary 9 and keyvalues2 4; write binary 9 by default (what Hammer saves) and
   keyvalues2 for "Save as text". Header strings exactly as in section 3; binary header ends `-->\n\0`.
2. **Element/string ordering** (section 3): DFS over attributes in reverse creation order, string table
   built the same way, body attributes forward. So the port must keep, per element, the attribute
   creation order - not just a dict. Attributes added later at runtime (root `show3dgrid` ...) go at the end.
3. **Per-class attribute order and defaults** = vf10 registration order then embedded properties (section 2
   table). A freshly created node must get the same attribute set: e.g. CMapNode `nodeID, referenceID,
   children, variableTargetKeys, variableNames`, then class DM attrs, then `origin angles scales
   transformLocked transformPin force_hidden editorOnly customVisGroup randomSeed` then class embedded
   properties. `randomSeed` is RandomInt(0, 0x7fffffff) at creation; `referenceID` a random uint64; element
   GUIDs fresh (keep loaded GUIDs untouched).
4. **Unknown attributes survive**: datamodel keeps every attribute it reads, so a port must carry unknown
   attributes/types through untouched (including attribute type, since `transformPin` is sometimes inline
   `DmElement` and sometimes a reference).
5. **Upgrades**: files older than 40 must be upgraded with the 39 steps (section 4) before editing, or kept
   at their version and refused for editing; Hammer always saves version 40.
6. **Prefix element**: regenerate `map_asset_references` and subasset reference lists on save
   (RC `MapDoc_BuildSubassetReferences` gives the sort: strcmp on type then name) and the JPEG thumbnail
   (binary attr) - or preserve the loaded one.
7. **Text format details**: CRLF, tabs, trailing space after array type, blank line after inline element
   blocks, hex uint64, float formatting (matches Valve's `%g`-style output in the corpus; verify per type).
8. **Undo** need not be byte-compatible, but chain-merging semantics (same chain id merges) and per-document
   histories (prefab files separate) should be mirrored for behavioural parity.

Server-side candidates: DMX binary encode/decode of huge maps (40k+ elements, 1.7M mesh data streams) is fine in
a Worker/WASM, but thumbnail generation, VMF import (CVMFtoVMAP needs Source 1 content), prefab-tree
resolution across the content tree, P4 checkout, and compiling (resourcecompiler) belong on a server.
