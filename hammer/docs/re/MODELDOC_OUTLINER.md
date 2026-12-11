# ModelDoc editor: Outliner, node menus, Add Node, property attributes (RE notes)

Binary: `game/bin/win64/tools/modeldoc_editor.dll`, build 20261124, image base 0x180000000.
Method: Ghidra decompiles through ReVa :8081 (tools/re/reva_call.py over HTTP; the MCP link was down), plus a
Capstone pass over every .pdata function with rip-relative operands resolved (a session scratchpad file, not kept). Every rule
below names the function it comes from. Items marked [open] were not recovered; each says what was tried.

## 1. Type descriptor (0x140 bytes)

Built by FUN_1807511e0(out, name, base, kind, nameScope, factory); copied by FUN_1805ce5c0.
Registry: a linked list of {getter, next} at DAT_1819552a0 → array DAT_1819552b0, count DAT_1819552a8,
built by FUN_1805e1930 (called from InitModelDocLib FUN_1805e14b0). Lookup by name token: a linear scan
comparing `*desc` (token) (seen in FUN_18025f130, FUN_1800e3690).

| off | meaning | writer / reader |
|---|---|---|
| +0x00 | class name: CUtlStringToken + const char* (16 bytes); +0x08 = the name string | FUN_1807511e0 |
| +0x10 | base class name (token + char*) | FUN_1807511e0 |
| +0x20 | base descriptor pointer, resolved at registry build | FUN_1805e1930; FUN_1807521a0 ORs base+0x4c into desc+0x4c |
| +0x28 | member set up by FUN_180aded50(+0x28,1,8); raw value 0x2405 in every class | [open] no reader found (scanned xrefs and vtable+0xf8 dataflow) |
| +0x38 | byte: root type marker; the registry build picks the desc with it set | FUN_1805e1930 |
| +0x40 | factory function | FUN_1807511e0 |
| +0x48 | name-scope id (inherited from the base). FUN_1805f4860 / FUN_1805f4960 build "Scope:name" from the table at 0x1816da790. Values: 1 Anim, 2 AnimProxy, 3 Bone, 4 MorphControl, 5 RenderMesh, 6 PhysicsShape, 7 HitboxSet, 8 BodyGroup, 9 IKChain, 10 LookAtChain, 11 Attachment, 12 WeightList, 13 SkeletalInput, 14 Feet, 15 Configs, 16 ClothNode, 17 ClothEffect, 18 ClothVertexMap, 19 ScaleSet, 20 MaterialGroup, 21 AnimGraph2List, 22 NmSkeletonList, 23 or more = "INVALID", 0 = no prefix, -1 = BodyGroupChoice | |
| +0x4c | required feature bits. The type is dropped from the registry when `+0x4c != 0 && !(mask & +0x4c)` | FUN_1807521c0, called in FUN_1805e1930 |
| +0x50 | description: action status tip, FUN_1805f2b60 | FUN_1800e1f40 |
| +0x58 | Add-menu category (submenu name) | FUN_1800e1f40 |
| +0x60 | category icon | FUN_1800e1f40 |
| +0x68 | "Add %1" format; +0x70 "Add %1..." format | FUN_1800e1f40 |
| +0x78 | CUtlVector<const char*>: replacement-group tags (Anim: "AnimReplacements"). FUN_18025cf00(doc, desc, out) lists the types that share a tag, are not +0x94 and pass FUN_180751400 | |
| +0x90 | int name rule: 1 = name required (validator FUN_1801fcfd0 reports "Node requires a name"); 2 = name field hidden (FUN_1800dd7e0); 0 = optional | |
| +0x94 | byte: hidden from add / replace lists | FUN_18025f780, FUN_18025cf00, FUN_18025f410, FUN_18025e7a0 (`piVar[0x25]`), node-menu registry loop |
| +0x95 | byte: icon multiplied by the node colour (AnimEvent, ActivityModifier, PoseParam) | FUN_18025c910 |
| +0x96 | byte: grey icon pixels recoloured with the node colour node+0x360 (parametric mesh ops, e.g. AssignFaceColor) | FUN_18025cc80 |
| +0x97 | byte: accepts any child (Prefab, ScratchArea). FUN_1805f5d10(node, childDesc) walks up proxies (vf 0x188, parent at +0x50) and returns allowedParent \|\| +0x97 | |
| +0x98 | byte: offered in the preview/bone-context section of the node menu; FUN_1805f5c80 walks the base chain for it. Set on BasePhysicsShape, ClothNode, JiggleBone, DistanceField, BoneMarkup, PhysicsBodyMarkup, RenderPrimitive, ClothFollowBone, ClothJointLock, ClothStiffHinge, ClothRigidCloudCluster, ClothChainAlignment | |
| +0x99 | byte: viewport flag 0x200 when editor+0xde8 is set and FUN_1805f5ba0 is false (RenderMeshFile, RenderPrimitiveBox/Sphere) | FUN_18022f980 |
| +0xa0 | vector of 16-byte entries: allowed parents | setters FUN_1805cf230 / FUN_1800d5f50 |
| +0xb8 | vector: preferred parents when auto-placing a new node (ClothEffectFolder → "Softbody"); gathered through the base chain by FUN_180751830 | used in FUN_18025d760 |
| +0xd0 | vector: inherited parents to remove. FUN_180751c40 builds the allowed set as the union of +0xa0 over the base chain, derived first and de-duplicated; +0xd0 entries go only into the de-dup set, so they suppress the base's entries | |
| +0xe8 | static outliner icon path | FUN_1807517b0 fallback |
| +0xf0..+0x127 | std::function storage; +0x128 its impl pointer: dynamic icon callback (desc, node) | FUN_1807517b0 |
| +0x130[docKind] | bytes: allowed in document kind. Default [0] = 1; FUN_1807522c0 sets [0] = 1. Doc kind = doc+0x3e8 (ctor FUN_1805db420 param_2, always 0 from FUN_1805db3e0) | reader FUN_180751400(desc, doc) = `+0x134 == 0 && +0x130[doc+0x3e8]`; FUN_1807521b0 variant |
| +0x134 | kind: 0 creatable; 1 list/container (44 classes: RootNode, Skeleton, Softbody, *List, IKData, ScratchArea, SpawnConfig, PrimarySelectionSet…; FUN_1807522d0 IsList); 2 abstract (AnimMarkupCurveBase, BreakPiece, BaseParametricMeshOp, BasePhysicsShape, BaseTextureGenerator, PhysicsFromRender, Primitive) | also FUN_180238260 "Create One of Every Node" (debug) |

Feature mask _DAT_1818e1b04, parsed from gameinfo `ModelDoc/features` in FUN_1805e14b0:
- animgraph 1, modelconfig 2, econitems 4, editorconfig 8, acl 0x10, gamepreview 0x20
- animgraph_compatibility_check 0x40, animgraph_compatibility_force 0xc0, wireframe_backfaces 0x100
- dota 0x200 (also set when the game path contains "dota"), default_lod_0 0x400, distancefield 0x800
- precomputed_transmission 0x1000, groom 0x2000, cs2 0x4000, body_collection 0x8000, root_motion 0x10000
- SceneSystem/ComputeShaderSkinning 0x20000
- "animturn" matches but sets nothing.

CS2 gameinfo: `cs2;modelconfig;animgraph;animgraph_compatibility_force;editorconfig;gamepreview`.
That gives mask 0x40EB.

Class bits:
- AclParameters 0x10.
- AnimOrder, AnimTurn and MeshDrawOrder 0x200 (dota only).
- DistanceField* and Groom* 0x800.
- Precomputed* 0x1000.
- Keychain and Sticker* 0x4000.
- Config* 8.
- Many anim and IK nodes 1.
- The per-class bits are the `features` field of docs/data/modeldoc_nodes.json (own bits; the registry ORs in the bases').

Helpers:
- FUN_1807521e0(parentDesc, childDesc): true when the parent or any of its bases is in the child's allowed-parent list.
- FUN_18025f780(doc, parentDesc, out): the child-type list. It keeps types that are allowed under the parent, pass FUN_180751400 and are not +0x94, then sorts them.
- FUN_1805f51b0 returns the "Node" descriptor, which has +0x94 set.
- FUN_1806029a0 returns the PrefabList descriptor; FUN_180750100 returns the Prefab descriptor.
- FUN_1805f5e20(node) = IsList(node->vf 0xf8 desc).

## 2. Attribute objects (the property editor's metadata)

Attributes are static objects built in each class's attribute-registration function. The template for
CModelDocNode is FUN_1805f4b20. It pushes each attr pointer into the class's attr vector (param_2).

| off | meaning | source |
|---|---|---|
| +0x00 | vtable. Node Name uses 0x1810562b8; Disabled uses 0x1810568a0 | FUN_1805f4b20 |
| +0x08 | attribute key ("node_name", "disabled") | CUtlString::Set in FUN_1805f4b20 |
| +0x10 | owning class name ("CModelDocNode") | same |
| +0x18 | library ("modeldoc_editor") | same |
| +0x20 | full id, formatted "modeldocattr.%s.%s" (class, key) | same |
| +0x28 | editor/value-type id; +0x48 is its string argument | FUN_180b03040(attr, id, arg) = `{+0x28 = id; +0x48 = arg}` |
| +0x30 | string, returned by vtable slot 21 (0xa8) | FUN_1801a6280. [open] meaning not tied to a UI reader |
| +0x38 | display name ("Node Name", "Disabled"). A leading '+' names a group: the IK chain attrs are registered next to "+Chain Settings" and "+Default Solver Settings" (sampled at 0x18060e8ff…) | FUN_1805f4b20 |
| +0x48 | editor argument string, returned by slot 7 (0x38) | FUN_1801a62f0 |
| +0x50 | int, slot 20 (0xa0) | FUN_1801a6360 |
| +0x54 | byte: forces slot 18 to its static result | FUN_1801941c0 |
| +0x56 | byte, slot 28 (0xe0) | FUN_1801a6250 |
| +0x57 | byte, set to 1 by slot 47 (0x178) | FUN_1801a6240 |
| +0x58 | int, slot 25 (0xc8) | FUN_1801a6270 |
| +0x5c | byte, slot 26 (0xd0) | FUN_1801a6260 |
| +0x60 | sub-object; slot 8 (0x40) returns its address | FUN_1801a62a0 |
| +0x78 | string, copied out by slot 41 (0x148) when non-empty (likely the help text / tooltip) | FUN_1801a6310 |
| +0x80 | flag bits, ORed in by FUN_180b02c40(attr, bits) | |
| +0xe0 / +0xe8, +0xf0 | dynamic callbacks (fn plus this-adjust) used by slot 18 | FUN_1801941c0 |
| +0x1f0 | byte: dev-only; slot 18 counts it only when Plat_IsRunningOnCustomerMachine() | FUN_1801941c0 |

Vtable slot 18 (0x90), FUN_1801941c0(attr, atomRef):
- If `+0x54 == 0`, `(+0x80 & 1) == 0`, and not (+0x1f0 set on a customer machine), it returns the dynamic callback at +0xe0 (or +0xf0) on the atom.
- Otherwise it returns the static result.
- Flag bit 1 is therefore the static "hidden from the property grid" bit.
- The evidence fits: Node Name is registered with flags 7 and Disabled with flags 9 (FUN_1805f4b20). Both are edited outside the grid, by the name editor and the Enable/Disable menu.
- [open] I named the slot from this evidence. I did not decompile its caller in the property domain.

Flag values passed to FUN_180b02c40 across the DLL:

| Value | Calls | Sampled properties |
|---|---|---|
| 6 | 30 | IK chain / solver settings |
| 1 | 19 | Start Frame, End Frame, Event Class, cloth_* scale |
| 8 | 9 | Allow Compounds, Hit Group, Use Block Solver, Random Choice Weight, Do Not Discard Skeleton Bones |
| 7 | 2 | Node Name |
| 2 | 1 | Target Name |
| 9 | 1 | Disabled |

- [open] Bits 2, 4 and 8 have no reader inside this DLL. A scan for `test [reg+0x80], imm` found only bit 1, and only in attr template code.
- These bits are probably read by the shared toolattr property domain, CToolAttrPropertyDomain, in another tools DLL.

Editor-type ids passed to FUN_180b03040:

| Id | Calls | Argument / meaning |
|---|---|---|
| 3 | 87 | |
| 0xd | 72 | |
| 9 | many | resource picker. Argument is the extension: "vmat" (0x18139ee98), "vmdl" (0x181384440), "vpcf" (0x181027b84) |
| 8 | 3 | vdata/file path: "scripts/collision_detail_layers.vdata" (0x1811351b8) |
| 0x2b..0x37, 0x1f, 0x27, ... | | many others |

The atom-type switch in FUN_1800e10a0 treats 0x2b, 0x2c, 0x2d, 0x2e, 0x35 and 0x37 as asset paths:
- For 0x2b and 0x2c it asks the asset system (DAT_181aacfa8 vf 0x58 → vf 0x10) for asset-type class 1 and 2 respectively.
- It then adds "open"/file items for the asset and its children through FUN_1800e1450 (outliner_icon_file.png).

- [open] The full id → widget table. The ids are run-time Atom types (vf 0x30 on the atom, CModelDocAtom hash 0x5801818e). The widget factory lives in CModelDocEditorPropertyDomain (vtable 0x1813ee918), which was not decompiled.
- Known custom editors (RTTI): Activity, ModelDocAssetBrowse, ModelDocBodyGroupChoice, ModelDocPicker, MultiFloat, MultiInt, SoundPicker, SurfaceProp, VDataChoice, VSNAP_Output.
- CModelDocRenderMeshFile vtable slot 77 = 0x18061cbb0 (file filter). Not followed further.

## 3. Outliner (CQModelDocEditorOutliner, ctor FUN_1800eee50)

Dock objectName "CQModelDocEditorOutliner_DockWidget"; window title "Outliner".

Top grid:
- "Archetype" combo (OnArchetypeChanged; items from DAT_181ce4108).
- "Default Entity" combo plus an icon_info tooltip (OnAssociatedEntityChanged).
- "Graph" row, only when feature bit 1 (animgraph) is set: resource picker "vanmgrph", plus "Edit" (editor_sm.png) and "New..." buttons.

Add buttons:
- "Add" QPushButton: add_sm.png; slot OnAddNode; stylesheet `background rgb(49,69,80); border 2px rgb(143,171,187); radius 5`.
- Favourites button: favorite_sm.png; its menu calls OnAddFavoritesAboutToShow.

Filter row:
- Clear button: generic_filter_clear.png, 21x21 with a 14 px icon, tooltip "Clear Filter Text".
- Line edit with placeholder "(Outliner Filter)"; textEdited → OnFilterChanged.

Toolbar (24 px icons), in order:
1. Node View / Skeleton View, an exclusive group (OnSetViewMode(int) with 0 or 1).
2. Regexp Filter (OnRegexpToggled).
3. Wildcard Filter (OnWildcardToggled).
4. Node Type Filter (OnNodeClassFilterToggled; dialog CQNodeTypeFilterDlg).
5. Stretch.
6. Show Empty Categories (emptyset icon; OnShowEmptyCategoriesChanged).
7. "Display only matched nodes, without parents" (flatlist icon → tree SetFlatView).
8. Collapse All.
9. Expand All.

Tree (CQOutlinerTreeWidget, vtable 0x18138b840):
- FUN_180a59ee0 sets roles 0x164/0x165/0x166. Filter roles 0x101/0x102/0x103 (FUN_180a5a600). CNodeTypeFilter vtable 0x18138b830.
- editTriggers 10; CustomContextMenu; ExtendedSelection; drag enabled; accept drops; drop indicator shown; InternalMove.

Tree setup (FUN_1800f2aa0):
- Slots: OnItemEdited, OnTreeSelectionChanged, OnTreeMenuRequested, OnItemExpanded, OnItemCollapsed, OnItemActivated.
- Header hidden; autoExpandDelay 500; CQOutlinerDelegate (vtable 0x18138b770) on column 0.
- One column.

Item setup (FUN_1800f3ef0):
- Icon: FUN_18025c910 GetNodeIcon plus FUN_18025cc80 recolour. Event colour comes from FUN_180059930 / FUN_18007d510.
- Filter text = class display name (vf 0x100, +8) + separator + node name.
- Flags: 0x29, or 0x2d when the node's doc is the current doc. A read-only doc clears 0xc.
- The selected state comes from the selection sets.
- Role 0x104 holds the issue list (FUN_1801fdf10). The tooltip is one of two things:
  - The issues: up to 20 lines of `<b><font color='#ff0000'|'#ffff00'>[!]</font></b> msg<br>`, then "... Truncated %d more warnings & errors ...".
  - Otherwise the suppressed / disabled / "This animation will not be present..." texts.
- Role 0x103 = issues HTML; 0x105 = has-error.
- Role 0x102 = vf 0x238 text. For list nodes it is "%s (%d)" (class name + child count FUN_18054ffb0); otherwise the class display name.
- Role 0x101 = node name (vf 0xd0).
- Background is rgb(48,48,96) when node+0x60 != 0 (a prefab-derived row); otherwise none.

Delegate paint (FUN_1800f4940):
- Draw order:
  1. Icon, then advance 20 px.
  2. "[!]": bold, 1 pt smaller; red on error, otherwise yellow.
  3. Name: bold, 1 pt smaller, pen1.
  4. Secondary text (role 0x102): normal font, pen2.
- Right-aligned pixmaps: outliner_node_note.png (has note), outliner_disabled_node.png (node+0xa8 disabled), outliner_suppressed_node.png.
- Italic when the doc is read-only, the row does not match the search, or the node (or an ancestor) is disabled or suppressed.

Colours (pen1 / pen2):

| State | pen1 | pen2 |
|---|---|---|
| Default | white | gray |
| Skeleton view, current doc | (179,197,207) | (99,105,109) |
| Skeleton view, other doc | (87,143,173) | (67,87,97) |
| Excluded anim | (130,130,130) | (100,100,100) |
| Hover | (248,219,84) | |
| Highlight set | cyan | |
| Disabled or suppressed (self or ancestor) | (100,100,100) | (90,90,90) |
| Search match | green (current doc) / darkGreen | |
| Search non-match | gray | darkGray |

Selection: FUN_1800f5ea0 opens undo "Select From Outliner".
- [open] Body not read; only its undo string and address are known.

Drag and drop (FUN_1800f8c90(outliner, dropEvent, targetNode, pos); pos 0 = onto, 1 = before, 2 = after):
1. Gather the dragged nodes (FUN_1800f7cc0, FUN_1805f3c00). List nodes (FUN_1805f5e20) are pulled out into a separate array.
2. If pos is 1 or 2, the target is a list node, and list nodes were dragged, call FUN_1800f8880 (reorder lists) and stop.
3. Otherwise FUN_1800f7e80 filters the set.
4. Skeleton view (outliner+0x1c1):
   - The target must pass vf 0x118 with the bone type (FUN_18063bca0).
   - pos 0: undo "Outliner Reparent". Per dragged node:
     - a bone (FUN_18063bca0) or a bone-attached type (FUN_18063c990) re-parents in the skeleton (FUN_18063d120 with target vf 0xd0, the name);
     - a non-bone node takes the target's name through vf 0x150 (its parent-bone field);
     - a bone in the same doc reparents with FUN_1805e4290.
   - pos 1 or 2: nodes that are not bones of the same doc are dropped from the set.
5. Then, if any nodes remain, the undo name follows pos:
   - pos 0, "Outliner Reparent": FUN_1805e4290(doc, node, target).
   - pos 1, "Outliner Drag Before": reparent to the target's parent (FUN_1805f4b10), then FUN_1805f7470(parent, node, target), which inserts before.
   - pos 2, "Outliner Drag After": reparent, then FUN_1805f73b0(parent, node, prev). Here prev is the target for the first node and the previous dragged node after that, so the order is kept.
- [open] Where pos comes from (Qt dropIndicatorPosition mapping in the tree's dropEvent) and the allowed-parent check at drag time were not read.

Keyboard: keybindings come from game/core/tools/keybindings/modeldoc_editor_key_bindings.txt.

| Context | Command | Key |
|---|---|---|
| ModelDocOutliner | RenameSelectedNode | F2 |
| ModelDocOutliner | DebugRefreshOutliner | Shift+F5 |
| ModelDocEditorSession | DeleteSelectedNodes | Del |
| ModelDocEditorSession | CopySelectedNodes | Ctrl+C |
| ModelDocEditorSession | PasteNodes | Ctrl+V |
| ModelDocEditorSession | CutSelectedNodes | Ctrl+X |
| ModelDocEditorSession | DuplicateSelectedNodes | Ctrl+D |
| ModelDocEditorSession | FindAndReplaceStringAttrVals | Ctrl+F |
| ModelDocEditorSession | ShowAddNodeDialog | Ctrl+Shift+A |

- The rename handler is FUN_1800f0fa0. Its messages are "Cannot rename multiple nodes" and "No node selected to rename".
- ShowAddNodeDialog is registered in FUN_180220490 (string use at 0x180221ba6).
- The edit menu (FUN_18012a4d0) has "&Copy", "&Paste", "&Delete Selected" and "Find And Replace".

## 4. Node menu (CQModelDocEditor_NodeMenu, vtable 0x181389560; built by FUN_1800df630)

Fields:
- +0x30: context (0 = outliner, 1 = preview/bone).
- +0x38: doc. +0x40: editor. +0x48: node count. +0x50: nodes.

Openers:
- Outliner: OnTreeMenuRequested = FUN_1800f60f0. It calls FUN_1800fa0b0(this, 0), sets context = (outliner+0x1c1 != 0), so skeleton view gives context 1, then builds the menu when a doc exists and runs `QMenu::exec(QCursor::pos())`.
- Other openers: FUN_180102200 and FUN_18010d590 (preview).

Separators go between groups (a counter keeps them from appearing first). Item order:
1. "Enable" (outliner_enabled_node.png, OnEnable) / "Disable" (outliner_disabled_node.png, OnDisable). Each shows by state.
2. "Select Nodes In Set" (OnSelectSet), when a SelectionSetList node is selected (FUN_1805e8bc0).
3. "Rename" (one node; disabled when read-only), "Duplicate", "Mirrored Duplicate", "Delete" (delete_node.png), "Delete All Children" (delete_children.png).
   - Undo names: duplicate at 0x1800e2a54, mirrored at 0x1800e2cbd, "Delete Child Nodes" at 0x1800e28e7.
4. "Replace With..." (replace_node.png, OnReplaceNode()), enabled unless read-only.
   - Shown when the intersection of FUN_18025cf00 over every selected node's descriptor (FUN_18025f5f0 collects them) is non-empty.
5. "Change Subtype..." (change_node_subtype.png, OnChangeNodeSubtype()), when exactly one descriptor is selected and it is CommandCall, GenericGameData, AnimEvent or BreakCommand. Enabled unless read-only.
6. Wizard items (when not read-only). FUN_180256860(nodes) lists the wizards that apply; FUN_1800e2530 adds each as follows:
   - text "%1..." with the wizard name (+0x08);
   - icon +0x18; status tip +0x20; enabled = !readOnly;
   - triggered() → a mapper (vtable 0x1813852c0) → mapped(void*) → the menu slot at 0x81389130.
   - These are the CModelDocWizard_* entries.
7. "Add...":
   - Shown with OnAddNode() when there is no single parent descriptor, or the parent is "Node" (FUN_1805f51b0).
   - Otherwise: separator "child_node_types", then the child-type list FUN_18025f780, one FUN_1800e1f40 item each.
8. For a Prefab: "Flatten Prefab" (prefab_collapse.png) and "Open In New Session" (prefab_open_new_session.png), made through FUN_180a4ba30 with command hashes.
9. "Add Folder..." or "Group Into Folder..." (outliner_icon_folder.png). Handler FUN_1800e3690:
   1. Asks for a name: FUN_180a59990 "Folder Name:" / "Add Folder".
   2. An empty name logs "No folder created (no name)".
   3. Undo "Add %s" with "Folder".
   4. For each selected node: if the folder may be its child (FUN_1805f5d10), the folder is created under that node; otherwise under the default parent. FUN_1805de1b0 creates it, then FUN_18025d200(editor, folder, node, first ? 1 : 2) selects or moves.
10. "Add Attribute" submenu, from the node+0x90 attribute map through FUN_1805f55f0.
11. Context 0 only: "Add Prefab Reference" (outliner_icon_prefab.png; enabled for one node) and "Move Into Prefab" (prefab_move_into.png).
12. Context 1 with nodes: a registry section. It lists types that are allowed, not +0x94, and have +0x98 in their base chain, qsort'ed, each added through FUN_1800e1f40.
13. FUN_1800e10a0 (first node): asset items. It iterates the node's atoms (FUN_1805f5680 over type 0xb). For path atoms (0x2b..0x2e, 0x35, 0x37) with a non-empty value it resolves the asset and adds FUN_1800e1450 items for the asset and its other files (outliner_icon_file.png).

Add-child item (FUN_1800e1f40(menu, editor, desc, disabled)):
- Prefab is skipped. The icon comes from FUN_1807517b0.
- CommandCall, GenericGameData, AnimEvent and BreakCommand: "Add %1..." (+0x70), wired to OnAddChildWithSubtype(QString) through a mapper.
- Other types: "Add %1" (+0x68), wired to OnAddChild(QString).
- A non-empty category (+0x58) goes into a submenu named after it (objectName = category; icon +0x60), inserted before "child_node_types". The separator "submenu_folders" is made once.
- Status tip is +0x50.

Replace (FUN_1800e2fe0, OnReplaceNode):
1. Collect the distinct descriptors of the selection.
2. Intersect their FUN_18025cf00 candidate lists.
3. Narrow further with FUN_18025fae0(nodes, candidates, out). When that result is non-empty it is used instead.
4. Pick the type with FUN_18025e3e0(editor, list, &name). [open] The dialog body was not read; it is probably the same picker as Add Node.
5. Open undo "Replace nodes with %s".
6. Batch: FUN_1805e1440(doc) → FUN_1805e6d00(batch, 1).
7. For each node, FUN_1805e47a0(doc, node, typeToken) makes the replacement.
8. Select the new nodes: thunk_FUN_180144530(selection, newNodes, n, 1).
9. FUN_1805e81d0 ends the batch.

## 5. Add Node dialog (ShowAddNodeDialog, Ctrl+Shift+A, toolbar "Add", menu "Add...")

FUN_18025f130(editor):
1. Returns at once if there is no doc (editor+0x120, else +0x118) or the doc is read-only (FUN_1805e21c0).
2. Calls FUN_18025e7a0(editor, filterToken = 0, includeWizards = 1, &result). A cancel stops here.
3. If a wizard was picked (result+0x18 != null): undo "%s" with the wizard name, unless the wizard's +0x29 byte is set. Then wizard vf 0 (wizard, editor, doc, editor+0xbd8, ctx), then FUN_1805e3ae0(doc).
4. Otherwise the type is looked up in the registry by name.
5. For CommandCall, GenericGameData, AnimEvent and BreakCommand with no subtype picked yet, the dialog is shown again, filtered to that type (filterToken = that type, includeWizards = 0).
6. Undo "Add Node". FUN_18025d6c0(editor, doc, desc) creates the node under the auto-placed parent (preferred parents +0xb8 / FUN_18025d760).
7. A non-empty subtype is applied with FUN_18025d160(node).
8. FUN_18025d200(editor, node, parent, 1) selects it.

Dialog (FUN_18025e7a0):
- Generic searchable list dialog FUN_180a85510(dlg, 1, 0, 0), titled "Type".
- One row per registry descriptor that passes FUN_180751400(desc, doc), is not +0x94, and matches the filter token when one is given:
  - Normal types: text = class name; second column = description +0x50; icon from FUN_1807517b0. Rows are added by FUN_180a85d70(dlg, text, desc) and carry a 0x28-byte user value, a registered metatype, with {className, subtype}.
  - The four subtype classes: one row per subtype instead, "%s: %s" (class, subtype display name or name). Lists: GenericGameData FUN_1805d8e00, AnimEvent FUN_1807bfa50, BreakCommand FUN_18064e980; CommandCall list [open], no list call seen. Description = entry+0x18; icon = FUN_18025c910(desc, subtype).
- With includeWizards: one row per wizard (FUN_180256c50), text "%s..." with the wizard name, description wizard+0x20, icon wizard+0x18.
- FUN_180a87b00 then exec (FUN_180a87580). A cancel logs "No choice picked".
- [open] The dialog layout inside FUN_180a85510 (search box, sorting, columns, size) was only skimmed: four connects and a resize. Not mapped.

## 6. Property editor / node editor

CQModelDocEditorNodeEditor (vtable 0x181388958) hosts the name editor and CQModelDocEditorPropertyEditor (0x18138d400).

Name editor CQModelDocEditorNameEditor, ctor FUN_1800dcd20:
- Row 1:
  - Class label: bold, 12 pt.
  - Name QLineEdit: editingFinished → OnNameChanged.
  - "Replace With..." (replace_node.png), "Add Note..." (add_note.png), "Add Child..." (add_child.png, OnAddChildButton).
- Row 2: node_subtype.png, subtype label, stretch, "Change Subtype...".
- Note QTextEdit: background (248,239,175), height 0x34, plain text; saved by OnNoteEdited on focus-out.

Name editor update, FUN_1800dd7e0:
- Several nodes: everything is hidden, the name is read-only, placeholder "(Multiple)".
- One node:
  - Class label = vf 0xd8.
  - Subtype row only for the four subtype classes.
  - "Add Child..." shown when the child list is non-empty.
  - Name hidden when desc+0x90 == 2.
  - Placeholder "(Anonymous)"; read-only from vf 0xc8.
  - The note box shows when the note (FUN_1805f4ac0) is non-empty; otherwise the "Add Note..." button shows.

Grid: CModelDocEditorPropertyDomain (0x1813ee918; bases CBaseModelDocPropertyDomain and CToolAttrPropertyDomain).
- Groups come from the '+'-prefixed display names. Hidden attributes have flag bit 1 / slot 18.
- Undo element classes exist: CUndoArrayAttributeSet*.
- [open] Widget-per-type table, multi-node editing and the undo naming for attribute edits. I did not reach the property domain's create-widget and set-value virtuals within budget. Next step: decompile vtable 0x1813ee918 slots and the CToolAttrPropertyDomain base.

Not the outliner: FUN_1800e4080 is CQModelDocEditorNodeWorksheetEditor.
- Toolbar: Track Selection, Track with children, Node Type Filter, Only Show Floating-point Attributes (checked), Hide Selected Rows, Hide Selected Node Types, Show All Rows, Hide Selected Columns, Show All Columns, "Set Selected Cells to Default Value" (OnSetToDefault).
- QTableWidget with a movable header and alternating row colours.

## 7. Wizards (CModelDocWizard_*)

About 70 RTTI classes, AddAnimations … StopClothEffect.
- Triggers: node menu step 6 (FUN_180256860 filters by selection, FUN_1800e2530 adds the item) and the Add Node dialog (FUN_180256c50 lists all, picked rows run wizard vf 0).
- Wizard fields used: +0x08 name, +0x18 icon, +0x20 description, +0x29 "no auto undo" byte, vf 0 = run(editor, doc, ctx).
- [open] The per-wizard applicability test (FUN_180256860's per-class predicate) and each wizard's effect are not mapped.

## Other open items
- FUN_1800f5ea0 (outliner selection → doc selection), FUN_180129b30 ("Node Outliner", the Copy/Rename items of the extra outliner widget), FUN_1800cc2b0 (Find & Replace UI), FUN_18012dd30 (OnFilterTextChanged) and the regexp/wildcard matching rules: addresses known, bodies not read.
- Descriptor +0x28 has no reader.
