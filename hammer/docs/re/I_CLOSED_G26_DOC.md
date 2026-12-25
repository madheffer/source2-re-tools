# G26: the [I] slots of the map node vtable (DOCUMENT.md)

Hammer 20261112. 30 rows closed. They are **notes, not port features**: each says what a virtual function of Hammer's map
node classes is for, read from its body and from the code that calls it. One row (75) led to a port change; the
others needed none, because the port either already did what the caller does or has no counterpart.

How: a typed pass over every function follows which register holds a map node and lists the calls through its vtable;
the callers were then decompiled. An address in the last column is a caller or a body that was read.

| slot | purpose now [D] | name before | read |
|---|---|---|---|
| 0 | OnAttributeChanged(attr) | same | 0x1805ea180 0x1805c6220 0x1805cea20 |
| 1 | OnAttributeArrayElementAdded(attr, first, last) | PreAttributeChanged | 0x1805e5510 0x1805e9f50 0x1805e9fc0 |
| 2 | OnAttributeArrayElementsBeingRemoved(attr, first, last) | ...Added | 0x1805ea070 0x1805ea0e0 0x1805c0f10 |
| 3 | Resolve() | ...Removed | 0x1806197d0 0x1805c8440 0x1805c7800 |
| 7 | Called on an element as it enters a serializer's element list | Resolve | 0x180615960 0x180614b40 0x18061a710 |
| 15 | Name of the first entity_properties attribute (CMapAtom) | GetEntityPropertiesName | 0x180894f80 0x180837230 0x180836850 0x180ad5010 |
| 16 | OnTransformChanged(reason) | same | 0x180851510 0x180887380 0x180b45d30 0x1808670d0 0x180867640 0x180851660 0x1808516e0 0x180851760 0x1809eb700 0x180850bc0 0x18084f760 |
| 25 | Transform(matrix, flags) | same | 0x180856de0 0x18098b360 |
| 26 | Transform by a transform record, with the children | same | 0x180856de0 0x1809eb700 0x1808960cc |
| 49 | IsGeneratedNode | same | 0x18085fce0 0x18085ff20 0x180860300 0x180860620 |
| 50 | IsShownInOutliner | IsSerializedToFile | 0x18022ccc0 0x18022cff0 0x18092e0d0 |
| 51 | IsSavedAsChild; also the base of IsSelectable | IsSelectableInViews | 0x180851dd0 0x180b74770 0x180aa10f0 0x180b418f0 |
| 53 | IsInTransformationBaseline | SupportsTransformPin | 0x180850db0 0x180869ce0 |
| 54 | GetGroupContents(out) | GetChildLatticeBounds | 0x180863f50 0x180a28c70 0x180a28ea0 0x18087bd01 |
| 69 | OnAddedToWorld(world) | same | 0x1809292e0 0x18084f68c 0x18092e313 0x180992390 |
| 70 | OnRemovedFromWorld(world) | same | 0x18092f420 0x18084f760 0x180b76280 0x180a24f30 |
| 73 | OnDocumentLoaded(doc) | OnAttachedToDocument (post) | 0x1808869a0 0x18088c530 0x18088d107 |
| 74 | OnUpdate() -> bits | OnPostLoadUpdate | 0x180880f30 0x180883e70 |
| 75 | IsClonedByCloneObjects | CanBeInstanceTarget | 0x18087cf50 0x18087d012 |
| 88 | OnInstanceChanged(instance, bool) | OnMaterialsChanged | 0x18098bd70 0x18098be70 0x18098a6f0 0x18098b570 0x18098f640 0x180850c80 0x180887380 0x1809bcd90 |
| 89 | OnInstanceVisibilityChanged(instance) | OnResourceChanged | 0x18098b620 0x18098b6c0 0x180850d20 0x1809bce60 |
| 92 | ContributesToParentBounds | IsBoundsSelectable | 0x18085eb20 0x180864c00 0x18098e630 0x180a62480 |
| 165 | OnInstancePathsChanged(doc, paths, bAdded) | CollectMaterials | 0x18084fb00 0x180861040 0x180853670 0x18098cbb0 0x1808ed780 0x1808f8300 |
| 171 | CollectNodesWithPaths(nodes, paths, path, bNoProxies) | same | 0x180853990 0x180864c00 0x1808607c0 0x18010ea80 0x180136990 0x180940d20 0x180af5900 0x18098c650 |
| 172 | BuildIdPathTable(path, table, nodes) | same | 0x180864a70 0x18085f160 0x180853c70 |
| 166 | OnInstanceActivationChanged (second check) | RebuildRenderData | 0x18098ce30 0x180931ee0 |
| 178 | OnMarkupAttributesChanged | RefreshResources | 0x18086bc80 0x18021710a 0x1809bd010 |
| 181 | OnSelectionStateChanged(state) | OnParentChanged | 0x18086bf80 0x180936db0 0x180937dba 0x180a05c40 0x1808fad80 |
| 199 | SetToolSelectionActive(value) | SetChildrenEditorFlag | 0x180854ba0 0x1809381a0 0x180936db0 0x1809fc8d0 |
| 240 | HasDetailProps | HasCollision | 0x1809a36d0 0x1814af270 0x182217f80 0x1808969b0 0x1807eaef0 0x1806a6e60 0x18084ffc0 0x180b7ea70 0x180b7f8b0 |

## Port change
- **75:** `cloneObjects` (`viewport/gizmo-shift.ts`) drops the listed nodes whose vf75 is false (`NOT_CLONED` in
  `config/map-node-classes.ts`). Changed by the second check, below.

## Left behind, answered earlier (not counted)
- **131, 132:** read for the cordon port on 2026-12-16; only the tags and the names were wrong.
- HELPERS_LIGHTS.md "+0x380 not traced: taken as 0": resolved on 2026-12-22 (SMART_PROPS_HAMMER.md).

## Narrowed, still [I]
- **124:** its only reader is CObjectSelectionSet::vf25 0x180936ac0; that slot has no caller that was found.

## Not closed
- **14, 28, 65, 133, 205:** no call with a map node as its object was found anywhere in hammer.dll.

## Second check (2026-12-23)

Every row was read again from the binary, starting from "wrong": 29 rows, **15 hold, 14 fixed, 0 moved back to [I]**. "Fixed" means the
row or its table entry said something the code does not do; the slot stays [D] with the corrected text in DOCUMENT.md. One more row
(166) is settled. Still [I]: 14, 28, 65, 124, 133, 205.

| slot | verdict | deciding address |
|---|---|---|
| 0 | holds | 0x1805ea180 |
| 1 | fixed: "no slot is called before a change" was wrong, slot 2 is | 0x1805e9f50, 0x1805dbb72 |
| 2 | fixed: runs before the elements go, not after | 0x1805dbb72: 0x1805ea070, write 0x1805ea370, vf1, vf0 |
| 3 | holds | 0x1806197d0 |
| 7 | holds for the binary serializer; the class behind the second walker is not identified (narrowed in the row) | 0x180615960; 0x18061a710 |
| 15 | fixed: the string is the name of the element's first attribute; name changed | 0x1805c78f0, 0x180ad5070 |
| 16 | fixed: the interface slot is 0x180850bc0 (0x180850c70 is its tail); reason 5 was missing, reason 2 only when it notifies, 0 has more callers; no caller with the constant 1 | 0x180850bc0, 0x1809b9e60, 0x18084f80f |
| 25, 26 | hold | 0x180856de0 |
| 49 | fixed: 0x18085ff20 always skips these nodes, it has no flag for it | 0x18085ff20 |
| 50 | fixed: the name stands, the evidence was wrong: 0x180233070 is the visibility listener; the row filter decides | 0x18022d010 |
| 51 | fixed, two details were missing: the child's file id must be its parent's; the class list lacked the SteamAudio names | 0x180851dd0, 0x180b74770 |
| 53 | holds (what for: each drag tick starts from the baseline) | 0x180869ce0, 0x180850e10 |
| 54 | fixed: ungroup uses it too, so the name was too narrow | 0x18087bd01 |
| 69, 70 | hold | 0x1809292e0, 0x18092f420 |
| 73 | fixed: a second caller; the function starts at 0x18088c530 | 0x18088d107 |
| 74 | fixed: no argument; only while the document's +0x698 is 0 | 0x180880f30, 0x180883e70 |
| 75 | fixed: the filter stands; the port's "goes on with the set as it was" was wrong | 0x18087d012, 0x1808a3060 |
| 88 | fixed: not "its children change" but the end of a transform scope; 0x18098f640 is the prefab's copy | 0x18098b570, 0x1809922c2 |
| 89 | holds | 0x18098b620 |
| 92 | fixed: not all locators; the saved camera's byte is always 0 | 0x180a61c73, 0x180a61fd4 (its only writes) |
| 165 | holds (helpers and document added) | 0x180853670 |
| 171, 172, 178 | hold | 0x180853990, 0x180853c70, 0x18086bc80 |
| 181 | fixed: the entry is 0x18086bf10; only the document's current set | 0x18086bf10, 0x18089dc40 |
| 199, 240 | hold | 0x180854ba0, 0x1809a36d0 |
| 131, 132 | hold | 0x180a6e981, 0x180aa85d1, 0x180aa8625 |
| **166** | **settled**: an instance over the node was opened or closed | 0x180931ee0 (0x1809325c6), 0x18098ce30 |

Port changes, each with a test (`saved-children`, `outliner-rows`, `clone-sources`, `gizmo-shift`; the mirror, prefab, bake and bounds uses
of the same tables have none of their own):
- **51:** the saver wrote smart prop locators as children and gave them visibility rows. Neither is written now; a pin to one keeps its
  `targetReferenceID` (`lib/vmap/saved-children.ts`).
- **50:** the outliner listed lattice control points, proxy instances and tile objects (`OUTLINER_UNLISTED`).
- **75 and CloneObjects' children:** a Shift+drag whose nodes all have vf75 false leaves the selection empty; generated children (vf49)
  are not copied, also by Mirror (whose table had wrong SteamAudio class names), prefab creation and baking instances.
- **92:** `CMapTileObject` stays out of its parent's box.
- vf118: a smart prop locator can be the target of an input shape (its own vf118 is true); the port refused it.

Fixed after the check: ConvertInstanceToPrefab 0x18087e1b0 clones the target itself (flags 4) and moves nothing, unlike Create
Prefab 0x180880290, which moves its clones by the prefab's inverse. The port wrote the target's children relative to it
(`prefab-create-content.ts`, with a test).

Seen, not changed:
- The outliner's refusal of nodes under an instance target outside the active stack (0x18085e960) has no counterpart in the port's outliner.
- A pin to a smart prop locator resolves only after the first sync, not at load.

## Audit (2026-12-23)

**30 rows stand.** The two reservations are settled:
- **7:** the second walker 0x18061a710 is reached through 0x18061a700 from 0x1806112e0, which is slot 5 of `CDmSerializerKeyValues2`: the
  text serializer.
- **16:** reason 1 has a branch in the body and no caller. Every call through +0x80 with the constant 1 was searched: one, 0x18164c073, in
  runtime-library code. In the map code no vf16 call passes a reason that is not a constant.
- Convert Instance To Prefab ("Fixed after the check") also runs the clone hooks now (0x18087cf50); see INSTANCES_OVERLAYS.md.

## Recheck of the open slots (2026-12-24, branch recheck-g26)

Read on hammer.dll 20261112. "Whole module" = every executable section, functions without unwind data included, for both forms
`call/jmp [reg+off]` and `mov r,[reg+off] … call r`. The earlier "no caller found" searches missed both the leaf functions and the second form.
The other 33 rows (30 closed, plus 131, 132 and 166) have a second reader's verdict above and were not read again here.

| slot | verdict | what it is | read |
|---|---|---|---|
| 14 | holds; caller found | OnDestruction's last step. CDmElement vf11 is the leaf 0x1805c9320 `jmp [rax+0x70]`; the classes' own vf11 end in it (prefab family 0x1809908a6). CDataModel's element removal 0x1805bc1b0 calls vf11, then 0x1805c9330, then the factory's destroy. So slot 14 runs when an element is really destroyed, not when a node is only deleted with undo. CMapPrefab / CMapTileObject 0x1809926a0 then drops the prefab's file reference 0x180980110 | 0x1805c9320, 0x1805bc1b0, 0x18080d9b0, 0x18080d2ee, 0x1809908a6, 0x1809926a0 |
| 28 | **settled: no caller found** | returns the class's static `CDefaultToolAttrTableForStruct<class>` (RTTI of the table's vtable 0x18175bca0; CMapNode 0x1821dec68, CMapPath 0x1821dec60, CMapWorld 0x1821df510, CMapGroup 0x1821e0300, CMapSmartProp 0x1821e01a8). How it was searched: below | 0x180810380, 0x18080dbc0, 0x180821110, 0x180925d40 |
| 65 | **note wrong**, settled | `RenameReferences(oldName, newName)`, not a key broadcast. Base 0x18084fb10 passes it to the CMapNode children; CMapEntity 0x180894fa0 rewrites its values and connections. Callers: the paste's name fixup 0x18088f670, and 0x1808821c0 (naming of a new block, from 0x1802d4cee) | 0x18084fb10, 0x180894fa0, 0x18088f670, 0x1808821c0 |
| 124 | **note wrong**, settled | "may be copied". CObjectSelectionSet vf25 0x180936ac0 (all selected nodes) ← 0x1808a00f0 (the active mode's set) ← Copy 0x18087e490, which fails and leaves the clipboard as it was, and the Edit menu 0x1801d0fba, which greys Cut, Copy and Delete Selected. Cut 0x180139360 deletes only when the copy succeeded. False for CMapDotaTileGrid and CManifestInstance | 0x180936ac0, 0x1808a00f0, 0x18087e490, 0x180139360, 0x180139420, 0x1801392f0, 0x180880df0, 0x1808a0570, 0x1801d03a0 |
| 133 | settled: no caller | nothing in hammer.dll calls +0x428 on anything, in either form; resourcecompiler_inst.dll has no direct indirect call at it either. 0x1808959a0 returns "game data class (+0x550) is set and its byte +0x10 is not 0" | 0x1808959a0 |
| 205 | settled in hammer.dll | SerializeAuxiliaryDataFiles (its own strings). Its caller is slot 58 of CMapNodeDataProvider (vtable 0x18175a3e0), leaf 0x180b036e0: the interface the map compiler reads nodes through; resourcecompiler_inst.dll has the same slot (0x180f76df0). Which compiler function calls provider slot 58 was not found | 0x180855070, 0x180b036e0 |

Slot 28, the search (round two): every `call/jmp [reg+0xe0]` and every load of `[reg+0xe0]` that is then called, over all executable sections of
hammer, propertyeditor, toolframework2, toolscenenodes, pet, modeldoc_editor, smartprops, assetbrowser, assetsystem, modeldoc_utils, assetpreview,
helpsystem, navsystem and meshsystem. Slot 28 takes no argument and returns a pointer, so a call was left out when it passes arguments or its result is not read as a
pointer; the rest was looked at in the listing. In hammer.dll the receivers left are the scene system (0x18143c9a0, 0x18143da80, four arguments), the
editor app (0x181481330, 0x181482140), the FGD reader (0x1814dc450) and runtime-library code (0x181654999, 0x181654bd6). 0x1800bd490, 0x1801df900, 0x180b23170 and
0x180b848b0 decompile to hash table searches without a virtual call (misread bytes). None has a map node. Not covered: a call whose offset is computed at run time.

Rows for DOCUMENT.md (other branches change that file, so they are written here). Replace name and note:
- 14: `OnDestroyed (after OnDestruction)`; `[D 20261112] tail of CDmElement::vf11 0x1805c9320, from the element removal 0x1805bc1b0`, then the CMapPrefab text as it is.
- 28: `GetToolAttrTable`; `[D 20261112] no caller found; the class's static CDefaultToolAttrTableForStruct<T>`.
- 65: `RenameReferences(oldName, newName)`; `[D 20261112] see ENTITIES.md §12.2`.
- 124: `CanCopyToClipboard`; `[D 20261112] false for CManifestInstance, DotaTileGrid: Copy fails, Cut deletes nothing, the Edit menu greys Cut / Copy / Delete Selected`.
- 133: `game data class flag +0x10`; `[D 20261112] never called`.
- 205: `SerializeAuxiliaryDataFiles`; `[D 20261112] through CMapNodeDataProvider slot 58`.

### Port changes these need

1. **Paste Special, "Make pasted entity names unique"** (slot 65): done 2026-12-24, `runPasteSpecial` calls `features/edit/paste-names.ts`
   (0x18088f670): `door7` → `door8`, and the references inside the copy follow; before, `door7_1` and the old references.
2. **Copy and Cut of a Dota tile grid** (slot 124): done 2026-12-24. `NOT_COPIED` in `config/map-node-classes.ts`, asked by `edit/current-set.ts`
   `currentSetCopies`: Copy leaves the clipboard (the placeholder text is still written), Cut deletes nothing, the Edit menu greys Cut, Copy and
   Delete Selected; the Delete key still deletes.
