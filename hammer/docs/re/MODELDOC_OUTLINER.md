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
- [D 2026-12-24] dropEvent 0x1800f7770: no row under the mouse, an indicator on the viewport (3), a read-only document or a drag from
  another session's tree is refused; pos is QAbstractItemView::dropIndicatorPosition as it is. No allowed-parent check: a node under a wrong
  parent is the error list's "Bad parent node". FUN_1800f7e80 orders the nodes by parent, each parent's in child order. FUN_1805f22a0
  refuses a parent that is the node or below it; the same parent moves the node to the end. In step 2 the first list type goes before /
  after the target's in session +0xf18 (0x1800f8720), each other one after the one before it; no undo step, the settings are marked.
  With a list node as the target of pos 1 / 2 and only other nodes dragged, those go under the target's parent (step 5).
  Port: `outliner-drop.ts`, `outliner-order.ts`, `hooks/use-outliner-drop.ts`; test `outliner-drop.test.ts`.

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
4. Pick the type with FUN_18025e3e0(editor, list, &name): the rich-choice dialog FUN_180a85510(dlg, 1, 0, 0) titled "Replacement Node Type", one row per type (name desc+8, description desc+0x50, icon FUN_1807517b0); nothing picked → status 4 "No choice picked". Port: `replace-node-dialog.ts`.
5. Open undo "Replace nodes with %s".
6. Batch: FUN_1805e1440(doc) → FUN_1805e6d00(batch, 1).
7. For each node, FUN_1805e47a0(doc, node, typeToken) makes the replacement (port `modeldoc-replace.ts`): null for a
   singleton (vf 0x110 == 1), a node of another document or one with no parent; else FUN_1805de1b0(doc, type, "", parent, 0),
   the old name saved and cleared, new vf 0x228(new, old), FUN_1805f73b0 moves the new node to the old index, every child
   (IsA "Node", FUN_1805f51b0) appended with FUN_1805f25f0, the old node deleted (FUN_1805dee20), the name set on the new one.
   Base vf 0x228 FUN_1805f8260: old saved (vf 0x1a0), node_name set to new's name, "children" removed, loaded into new
   (vf 0x1a8). Overrides (each calls the base first; port `replace-overrides.ts`, float32):
   - Hitbox 0x180809cb0: from HitboxCapsule (FUN_180809650) mins/maxs = min/max(p0, p1) ∓ 0.75 r; from HitboxSphere
     (FUN_1808099c0) centre ∓ 0.75 r.
   - HitboxCapsule 0x180809ed0 / HitboxSphere 0x18080a1c0, from Hitbox (FUN_180809430): d = maxs − mins, centre = (mins +
     maxs)·0.5, long axis (y when |x| <= |y| and |z| < |y|; x when |x| > |y| and |z| < |x|; else z); radius =
     (|d without the axis|·0.5 + min|d|·0.5)·0.5 (sphere: the full |d|); points = centre ± axis·max(|d_axis| − r, 0.1)·0.5.
   - PhysicsDetailLayer 0x18079dc20 / PhysicsDetailLayerOverride 0x18079dcd0, from PhysicsDetailLayerBase (FUN_18079d6f0):
     vf 0x290 (detail_layer when set / included_detail_layers) and vf 0x298 (none / missing_detail_layers); the override
     takes both lists only when its own are empty.
   - PhysicsHullFromPoints 0x180724840 from PhysicsHullFile (FUN_1807fab90): one "Point_%i" PhysicsHullPoint per point of
     the imported hull (FUN_1807faf40). Ported: `mesh-source/md-hull-file.ts` (2026-12-24).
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
7. A non-empty subtype is applied with FUN_18025d160(node): IsA GenericGameData → FUN_1805d98e0, else IsA AnimEvent →
   FUN_1807c0270 (port `node-subtype.ts`).

Change Subtype (FUN_18025f940(editor, node), both the Node Editor button and OnChangeNodeSubtype): FUN_18025e7a0(editor,
node vf 0xf8, 0, out) (the "Type" dialog with only that type's subtype rows); on a pick, undo "Change node subtype to %s"
(the subtype name), the writer as above, FUN_1805e9580 (selection refresh) and FUN_1805ea3b0(selection, node, 1).
Writers: GenericGameData (and BreakCommand) FUN_1805d98e0 stores game_class (+0xb8) when it differs (case-sensitive)
and calls FUN_180bc1710(game_keys +0xc0, FindClass(old), FindClass(new)); AnimEvent FUN_1807c0270 stores event_class
(+0xc0) and calls it on event_keys (+0xc8) only when the new class exists. FUN_180bc1710: with both classes, each key
(last first) the new class has no variable for (FUN_1804ac710, case-blind) whose old variable's FUN_180ed0b10 compare
finds it at the default is removed; then FUN_180ed06d0(table, new, 0) adds each missing variable's default (+0x68 set:
FUN_180ed14a0 of the default text, else the KV3 default +0x48).
Subtype lists: GenericGameData FUN_1805d8e00 (GD type 0xf), AnimEvent FUN_1807bfa50 (0x11; a class with a helper named
"deprecated" is left out), BreakCommand FUN_18064e980 (0x10); entry name +0x18, display FUN_1804a9f40 (+0x20 else the
name; the FGD reader FUN_1804aa020 / FUN_1804abb90 stores `: "text"` at +0x28 and never writes +0x20), description +0x28
else the name.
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
- Note QTextEdit: background (248,239,175), height 0x34, plain text; saved by OnNoteEdited on every focus-out, in a step "Edit note" even when
  the text is the same (0x180a47050, 0x18003eec0 case 1, 0x1805f8a80).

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

Port: `web/src/features/modeldoc/wizards/` (registry, applies-to, runs, hooks).

- Registry DAT_181d19f60: 73 entries (not 77), added by static constructors in address order (.CRT$XCU 0x1810012a8). Base
  constructor FUN_180256fd0: +0x08 label "Unnamed", +0x10 internal name (lookup key, V_stricmp_fast; FUN_180256780),
  +0x18 icon `tools/images/modeldoc_editor/wizard_sm.png`, +0x20 description, +0x28 listed in Add Node (FUN_180256c50),
  +0x29 caller opens no undo step, +0x30/+0x38 table of 0x18-byte (class token, match mode) entries, +0x48/+0x50 class
  list (FUN_180256a50). `wizard-registry.ts` holds every entry.
- Vtable: vf 0 Add Node run (wizard, editor, doc, editor+0xbd8, ctx); vf 8 run (wizard, editor, doc, nodes, KV3
  params) for the node menu and the hooks; vf 0x10 (FUN_180256df0 from 0x180049380); vf 0x18 applies-to (base
  FUN_180257420: count > 0 and every node passes vf 0x20); vf 0x20 node match (base FUN_180257490: IsA class; mode 1
  a descendant, 2 an ancestor, 3 a Folder with such an ancestor). 0x1801261b0 = `return 1`, 0x18004ff40 = `return 0`.
- Node menu (FUN_1800df630 step d): FUN_180256860 → one FUN_1800e2530 item per wizard: "%1..." (+0x08), icon +0x18,
  enabled when not read-only, status tip +0x20. OnRunWizard (FUN_180042900 case 2): undo "%s" unless +0x29, vf 8 with
  the menu nodes and an empty table, FUN_1805e3ae0 (drops an empty step). OnRunTopLevelWizard (FUN_1800407a0 case 2)
  and Add Node (FUN_18025f130 step 3) call vf 0 the same way.
- Post-create hooks (FUN_18025d200(editor, node, parent, mode)): node vf 0x268 lists (wizard name, KV3 params), built
  with FUN_180818c70 (wizard_prompt), FUN_180818b60 (attribute_picker), FUN_180818880 (file_browse), FUN_180818980
  (frame_range), FUN_180818ac0 (parent_picker); `wizard-hooks.ts` has all 54 overriding classes. Per hook: the wizard
  by name; a Bone parent adds `preselected_bone`; vf 8 on [node]; a result of 1 asks "Cancel creation?" /
  "Abandon and delete newly created node?" Delete (FUN_1805dee20, nothing selected) / Keep (remaining hooks skipped).
  Then FUN_1805ea3b0(selection, node, mode) when mode != 0. OnAddChild passes the menu node as the parent even when
  the new node went under the default parent.
- Ported runs: name_prompt 0x1802965a0; Sort Nodes In Folder 0x180291750 / 0x180291840 (std::sort by V_stricmp_fast,
  then FUN_1805f7470 / FUN_1805f73b0 each after sorted[0]: Hammer leaves s0, s(n-1), ..., s1); cloth / physics capsule
  Mirror Position Vectors (0x18027c670 / 0x180289d00) and Copy Values From To (0x18027c7d0 / 0x180289e60, physics
  radius clamp FUN_18075a650); Create ladder 0x180296230; Add 'Leaf Only' BoneMarkupList 0x180296450 → 0x1802964f0.
- [I] The other 65 entries' runs are not ported, so the menu, the Add Node dialog and the hooks leave them out (no
  stub rows). Most need what the port lacks: the pick dialogs of props (attribute_picker 0x180277ce0 through vf 0x198
  0x180276280 and the compiled-name lists FUN_180252070; multi_attribute_picker 0x180279340; parent_picker
  0x1802796d0; cloth_chain_picker 0x18027b090; set_array_attr_from_pick_type; set_initial_value), compiled model data
  (hitboxes / snapshot particles 0x180285250, distance fields 0x18028c3f0, ragdoll, motion analysis, AO proxies,
  transmission bake), source-file imports (Add Meshes / Animations / Gestures / Postures, import skeleton, legacy
  cloth, cloth-as-nodes), file dialogs (file_browse, export anim) and cloth tooling (Add Cloth * 0x180268ee0 ...
  0x180272ae0, bake / explode / stop cloth). Rigid-cloud / self-collision cluster (0x18026ab00 / 0x18026abf0) needs the
  skeleton list FUN_1805e88c0 and node vf 0xb0(0x17); Flatten All Prefabs 0x180291730 needs FUN_18074edd0.

## 3a. Outliner port, round 2 (branch md-outliner, 2026-12-13)

Read and ported (addresses in the code comments):
- Row labels: vf 0x238 of every class that overrides it (~100 classes, `node-row-label*.ts`), the member each one
  reads taken from its attribute getter (`[rcx+off]` of the attribute's get function, scratchpad `olv/offsets2.json`).
  FUN_1800f3ef0 fallback: vf 0x238 false → a list (+0x134 kind 1) shows "%s (%d)", an empty label the class name; a
  true return keeps its text, even "". The overrides dispatch by the C++ class (descriptor `cpp`), not the KV3
  `_class` (133 classes differ: PhysicsShape_Box is "PhysicsShapeBox", MeshModifier_MeshOpDelete "Delete Selection").
  The label cache is per document root, view mode and game-data version.
- vf 0x148 (the bone a node hangs on: FUN_18007d510 parent_bone family, FUN_1807aab40, FUN_180297170, …),
  `node-bone-attach.ts`.
- Skeleton view (OnSetViewMode 1, tree+0x1c1): the input skeleton (FUN_18020e380 / FUN_1805f0930), bones mapped to the
  document's by FUN_1805e0b10, nodes under their vf 0x148 bone, bone pens 'cur' / 'other' (FUN_1800f4940), the
  input-skeleton selection (FUN_1800f5ea0 → FUN_18020ef20, `outliner-skeleton-selection.ts`), node menu ctx 1
  (+0x30 = 1: no Enable / Disable on bones, no folder / prefab items, group e = the bone child types).
- Node Type Filter (OnNodeClassFilterToggled FUN_1800f1490, dialog FUN_18012dd30): `node-type-filter*.ts`.
- OnFilterChanged / OnFilterTextChanged: role texts "%s:%s", name, label, 0x103; QRegExp RegExp / Wildcard ported
  from Qt 5.15.2 (`lib/qt/qregexp*.ts`).
- Icons: FUN_18025c910 per-subtype tint, FUN_18025cc80 recolour (+0x360 `color`), the dynamic icon callback +0x128;
  DebugRefreshOutliner FUN_1800f0f70 (Shift+F5) clears the icon cache (vf 0x28, FUN_180a48970) and rebuilds.
- Archetype / Default Entity / Graph rows (ctor lines 95-352, refresh FUN_1800f0a30, slots FUN_1800407a0 cases 7 / 8,
  OnGraphPickerChanged FUN_1800f1790): `model-archetypes.ts`, `components/OutlinerArchetype.tsx`. The list:
  FUN_18020a280 loads tools/model_archetypes.txt (GAME path; `sync-game.mjs` copies it to public/game/tools); an
  entry with a base is added only when the base id is already listed (FUN_18020a630 takes its default_entity as the
  default and its wizards first); "default"/"DEFAULT" is added when missing. FUN_180209e80 falls back to "default".
  Entities: FUN_180209f50 (model-kind classes, types 4/6/7/8/9/0xd/0xe, whose metadata model_archetypes names the id,
  sorted case-blind), else FUN_1800d7700 (every model-kind class with a "model" variable). Archetype change: one undo
  step "Change Archetype: %s" sets model_archetype (FUN_1800352a0, +0xb8) and primary_associated_entity (FUN_180604610,
  +0xc0) to the archetype's default_entity. Edit / New... are the actions ShowAnimGraphEditor (0x70c22e5a) and
  CreateNewAnimGraph (0xd868199c) (MurmurHash2 seed 0x31415926 of the lowercased name).
- Favourites menu (OnAddFavoritesAboutToShow FUN_1800f1bb0): "%1..." per archetype wizard (registry DAT_181d19f60,
  constructors FUN_180005160 / FUN_180004700 / FUN_1800048c0).
- Browser-only: the rows are windowed to the scroll box (`hooks/use-row-window.ts`), memoized and keyed by node.

Left open (with reasons):
- [D 2026-12-16] AnimConstraintPoseSpaceBone label 0x18089b810: the list is CBaseConstraint::m_slaves (+0xb8 +0x38,
  CUtlLeanVector<CConstraintSlave>, 0x50 bytes, m_sName +0x28), saved as the node's own `m_slaves` key (save vf 52
  0x18089c8c0 → constraint vf +8 FUN_180963b70 → FUN_180963ee0; load 0x18089c890 → FUN_180961610 → FUN_18095e030 →
  FUN_180962780 reads `m_sName`); "PoseSpaceBone :: a, b"; no slave → the fallback.
- [I] Role 0x103 (per-node compile messages) is empty: the compile output is not split per node.
- [I] Suppressed nodes (FUN_1805e1f10) never show: the port has no prefab proxies.
- [D 2026-12-23] Go-to states 1 / 2 (node vf 0xb0 while a pick runs) show; the green item is the one under the mouse
  (tree +0x30, written by the base tree's mouseMoveEvent 0x180a5d000 only: it stays after the mouse leaves).
- [D 2026-12-23] The Compiled Preview Outliner's rows: FUN_18013c6f0 (roles), CQPreviewOutlinerDelegate paint FUN_18013ca70:
  name, then vf 0x100's text in gray ("%i shapes" / "{ EMPTY }", "%.2f" pose value, a sequence's first activity).
- [I] FBX / DMX input skeletons are not built (only document Bone nodes and `vnmskel`-less documents). The loader now gives a file's
  bones (`mesh-source/md-source-bones.ts`); the skeleton Hammer shows is the one after the file's mesh ops (0x18061f4d0), whose bone
  part is on branch convert-export-next (`mesh-source/md-skeleton.ts`).
- [D 2026-12-23] The entity combo's placeholder (FUN_180b8b8d0, set by the refresh FUN_1800f0a30 while the session has an
  asset, +0xbf8): a "model_key" subasset reference named "prop_data" and any "anim" subasset definition give prop_static /
  dynamic / physics / ragdoll. The asset system takes both lists from the compiled file's RED2 block (vf 0x2a8
  0x180059d40, vf 0x2a0 0x180059b80); the port reads the .vmdl_c its compile wrote (`asset-default-entity.ts`), so a
  document not compiled in the browser yet has no asset and no placeholder. Hammer sets +0xbf8 whenever the path changes
  (0x18022aa50: the path relative to CONTENT or GAME, extension vmdl, FindAsset); a null asset leaves the placeholder alone. A
  file picked in the browser has no folder, so its path is unknown. Refreshes: Outliner ctor FUN_1800ee760,
  active document changed FUN_1800f1a20, nodes modified with the root among them FUN_1800f1b00; not a compile.
- [I] Favourites menu items are disabled: running a wizard needs the wizard registry (add-node.ts). [D 2026-12-16] A
  wizard's tooltip (+0x20) goes to QAction::setToolTip, which a QMenu shows only with toolTipsVisible; nothing sets
  it (no import of QMenu::setToolTipsVisible, no stylesheet property), so Hammer shows no tooltip either.
- The clip browser filter FUN_180a41370 (clip-preview-model.ts, not this branch's file): it returns when the skeleton
  is unchanged, else rebuilds FUN_180a40cf0 and expands all. The rebuild lists, for a non-empty skeleton, the
  `vnmclip` assets among the asset system's dependents of the skeleton asset (vf 0xb8 FindAsset, then asset vf 0xf8
  (list, 1)); for an empty one, only when the browser flag +0x1d9 is set, every asset (vf 0x98 → vf 0x48). Each item:
  folder = ExtractFilePath, name = the unqualified file name without extension, +0xe8 = asset vf 0x98. The port's
  case-blind skeleton string compare differs (dependents, not a stored skeleton field; empty → nothing without
  +0x1d9, whose writer was not read).

## Other open items
- Descriptor +0x28 has no reader.
