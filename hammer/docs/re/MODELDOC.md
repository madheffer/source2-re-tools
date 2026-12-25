# ModelDoc editor (modeldoc_editor)

Valve's ModelDoc is the model editor of the Source 2 tools: a separate engine tool, not part of Hammer, opened from
Hammer's Tools menu ("ModelDoc Editor"). It edits `.vmdl` documents (KV3 text, a tree of typed nodes) that the
resource compiler turns into models. This document is the reverse of the editor, phase 0 of the browser port: where
it lives, the node catalog it edits, the file format, the window, the outliner and property editor, the preview.
Every address is build 20261124 (`tools/re/binaries/modeldoc_editor_20261124.dll`).

| file | size | role |
| --- | --- | --- |
| `game/bin/win64/tools/modeldoc_editor.dll` | 27,280,024 | the editor: app, sessions, Qt windows, every node class and its attributes, helpers, wizards |
| `game/bin/win64/modeldoc_utils.dll` | 16,949,400 | ModelDocUtils001 (shared with the resource compiler; not read yet) |

Ghidra: `/modeldoc_editor_20261124.dll` in the `hammer` project (full auto-analysis, 2026-12-11), served by
`tools/re/reva_serve.py` on :8081. PE-level extracts: `tools/re/out/inv_modeldoc_editor.json` (inventory.py: 6,873
RTTI classes, 17,076 strings), `out/modeldoc_attrs.json` (modeldoc_attrs.py, §3), `out/schema_modeldoc_editor.json`
(schema_dump.py: the four schema libs it installs, modellib / animdoclib / pulse_runtime_lib / modeldoc_editor; the
ModelDoc nodes are not schema classes).

## 1. Enabling and launching

`game/bin/sdkenginetools.txt`:

    m_Name = "modeldoc_editor"  m_FriendlyName = "ModelDoc Editor"  m_Library = "tools/modeldoc_editor.dll"
    m_ToolIcon = "game:tools/images/modeldoc_editor/appicon.ico"  m_InterfaceName = "ToolSystem2_ModelDoc"
    m_AssetTypes = [ "model_asset", "modeldoc_template_asset", "modeldoc_prefab_asset" ]

No `m_ExcludeFromMods`, so CS2 lists it. Hammer's Tools menu (hammer.dll 0x1814e87a0, `app/layout/ToolsMenu.tsx`)
has one "Open the %1 tool" entry per engine tool; in the browser the ModelDoc entry opens the editor as a floating,
dockable panel of the main window, like the Particle Editor (`workspace-api.ts` openModelDocEditor).

Game data the tool reads:

| file | what |
| --- | --- |
| `core/tools/keybindings/modeldoc_editor_key_bindings.txt` | default keys, contexts ModelDocEditorApp / ModelDocEditorSession (§2) |
| `core/tools/layout/modeldoc_editor/open_dialog.vqlayout` | the Open dialog's layout |
| `core/tools/images/modeldoc_editor/` | 528 images: app icon, outliner icons per node class, toolbar icons |
| `csgo/tools/modeldoc_editor_presets.txt` | game preview maps, entities and weapons (§8) |
| `core/models_base.fgd`, `csgo/models_gamedata.fgd` | GenericGameData classes ("models_gamedata" FGD named in gameinfo.gi's ModelDoc section) |
| `scripts/tools/modeldoc_motion_analysis.vdata`, `clothchain_presets.txt` | wizard data |
| `_toolsettings/modeldoc_editor/settings.txt` | saved tool settings |

## 2. Window, menus and commands

Detail: [MODELDOC_WINDOW.md](MODELDOC_WINDOW.md). In short:

- One top-level `CQModelDocEditorWnd` (init 0x1801278c0) per document; no document tabs (Ctrl+Tab = session-cycle
  popup). With no file, only the "Open ModelDoc File" dialog (0x180201e00, `open_dialog.vqlayout`) shows. Title
  `"ModelDoc :: <file>"` + read-only / version-control tags + `" *"` (0x18012ab40).
- Menus (0x180129b30): File, Edit, Asset, Tools, View; no Help. Edit's Undo/Redo read `"&Undo: %s"` from the
  undo stack (0x18012a690).
- 13 docks (CreateWidgets 0x180127ee0) and the default layout (0x18012a910): Source Content Outliner | Node Editor
  + Undo History on the left, Compiled Preview Outliner on the right, Timeline | Animation Controls (+7 tabs) at the
  bottom, the scene widget in the centre. Animation Controls and Animation Details share one objectName (Valve's).
- Commands: ModelDocEditorApp (26), ModelDocEditorSession (~84), ModelDocEditorWnd (5), keys from
  `modeldoc_editor_key_bindings.txt` (118 bindings, in `modeldoc_nodes.json` `bindings`).
- Status bar: message area cleared after 10 s, an always-empty 200 px label, the selection-bounds label.
- No options dialog: settings are `EditorSettings` in `_toolsettings/modeldoc_editor/settings.txt` (defaults ctor
  0x1802440b0).

## 3. Node catalog

A document is a tree of nodes. Every node is a C++ class derived from `CModelDocNode` (vtable 0x181055ac0, 82 slots;
bases CModelDocAtom, IToolAttrNotifyRoot, IToolAttr_Table, IUndoable). RTTI lists 387 such classes. Each class
carries two static tables, both read by running the dll's own code (`tools/re/modeldoc_attrs.py`, unicorn; tier0's
CUtlString / CUtlVector / thread-safe-static imports stubbed) and compacted by `tools/re/modeldoc_nodes.py` into
`docs/data/modeldoc_nodes.json` (copied to `web/src/data` by `scripts/gen-data.mjs`):

### 3.1 Attribute list (vtable slot 7)

`GetStaticAttributes(CUtlVector<IBaseToolAttr*>*)` (CModelDocNode 0x1805f4b20, CModelDocRenderMeshFile 0x18061de00)
calls its base class's builder first, then appends pointers to function-local static attribute objects, each built
once behind a thread-safe static guard. An attribute object is a `CAttr_<member>` local struct derived from
`CConcreteToolAttrGetSet<T, Owner>` (1,269) or `CConcreteToolAttrGetForModify<T, Owner>` (38, the CUtlVector members):

| offset | field |
| --- | --- |
| +0x00 | vtable (its RTTI gives the template, so the C++ value type T) |
| +0x08 | key (CUtlString), e.g. `import_scale` |
| +0x10 | owner class, e.g. `CModelDocRenderMeshFileBase` |
| +0x18 | library `modeldoc_editor` |
| +0x20 | help key `"%s.%s.%s" % ("modeldocattr", owner, key)` |
| +0x38 | display name, e.g. "Import Scale" (24 attributes have none) |
| +0x28 … +0x2e0 | metadata, accessors (§7) |

1,307 distinct attributes. Value types: bool 339, float 281, CUtlString 268, int 181, Vec3D 89, QAngle 29,
CUtlVector<CUtlString> 21, Color 8, unsigned int 3, Vec2D 2, DegreeEuler 2, CPiecewiseCurve 1, and about 60 enums.

### 3.2 Type descriptor (vtable slot 31)

Slot 31 returns the class's static descriptor (CModelDocRenderMeshFile: 0x18061ce10 → 0x18061e8a0 → 0x1818efda0),
0x140 bytes. A getter builds it once behind a thread-safe static guard: `FUN_1807511e0(tmp, name, base, kind, scope,
factory)` on the stack, the setters below, then `FUN_1805ce5c0(static, tmp)` copies it into the static. Abstract
bases (GameDataNode, AnimMarkupBase, BaseMeshModifier …) have a getter of their own and no C++ class: 38 of them,
found by running every function that calls the ctor (`tools/re/modeldoc_attrs.py`, `getter_fns`).

| offset | field | writer / reader |
| --- | --- | --- |
| +0x00 / +0x08 | name token, KV3 `_class` name ("RenderMeshFile", or a friendly name "Cap Holes") | ctor |
| +0x10 / +0x18 | base's token and name ("RenderMeshFileBase", "Node") | ctor |
| +0x20 | base descriptor pointer, null in the static; resolved by name at registry build | FUN_1805e1930 |
| +0x28 | CUtlVector (FUN_180aded50(+0x28, 1, 8)) | ctor |
| +0x38 | root marker | ctor |
| +0x40 | factory (null: abstract) | ctor param 6 |
| +0x48 | name scope (1 Anim … 22 NmSkeletonList) | ctor param 5 |
| +0x4c | required feature bits; the registry ORs the base's bits in (FUN_1807521a0) | setter |
| +0x50 | description | setter |
| +0x58 / +0x60 | Add-menu category and its icon ("Geometry Tools", …) | setter |
| +0x68 / +0x70 | "Add %1" / "Add %1..." | ctor |
| +0x78 | replacement tags, CUtlVector<const char*> ("AnimReplacements") | setter; FUN_18025cf00 |
| +0x90 | name rule: 1 required, 2 hidden | setter |
| +0x94 | hidden from add / replace lists ("Node" has it) | FUN_18025f780, FUN_18025cf00 |
| +0x95 / +0x96 | icon tint / icon recolour | outliner |
| +0x97 | accepts any child (Prefab, ScratchArea) | FUN_1805f5d10 |
| +0x98 | bone context (node-menu section 12) | node menu |
| +0x99 | viewport flag | |
| +0xa0 | allowed parents, CUtlVector of {token, name} (FUN_1805cf230 appends) | FUN_180751c40 |
| +0xb8 | auto / preferred parents | FUN_180751830 |
| +0xd0 | parents removed from the base's list | FUN_180751c40 |
| +0xe8 | static outliner icon | FUN_1807517b0 |
| +0xf0..+0x128 | std::function: dynamic icon callback (desc, node) | FUN_1807517b0 |
| +0x130[docKind] | allowed in document kind (default [0] = 1; FUN_1807522c0) | FUN_180751400 |
| +0x134 | kind: 0 creatable, 1 list / container (44 classes), 2 abstract | ctor param 4; FUN_1807522d0 IsList |

**Registry.** InitModelDocLib FUN_1805e14b0 parses gameinfo `ModelDoc/features` into the mask _DAT_1818e1b04
(animgraph 1, modelconfig 2, econitems 4, editorconfig 8, acl 0x10, gamepreview 0x20, animgraph_compatibility_check
0x40, animgraph_compatibility_force 0xc0, wireframe_backfaces 0x100, dota 0x200, default_lod_0 0x400, distancefield
0x800, precomputed_transmission 0x1000, groom 0x2000, cs2 0x4000, body_collection 0x8000, root_motion 0x10000).
CS2's gameinfo gives `cs2;modelconfig;animgraph;animgraph_compatibility_force;editorconfig;gamepreview` = 0x40EB.
FUN_1805e1930 links the descriptors into the list at DAT_1819552a0 and drops a type whose bits (its own ORed with
its bases', FUN_1807521a0) are set and none is in the mask (FUN_1807521c0): AclParameters, AnimOrder, AnimTurn,
DistanceField*, GroomGroup, GroomMeshFile, MeshDrawOrder, PrecomputedTransmission* are not in CS2's registry.

**Allowed parents.**
- FUN_180751c40(desc): walks the base chain, derived first, into a de-duplicated list. A +0xd0 entry only enters
  the "seen" set, so a derived class removes its base's entry of that name.
- FUN_1807521e0(parentDesc, childDesc): true when the parent or any of the parent's bases is in that list.
- FUN_1805f5d10(node, childDesc) walks up proxies (vf 0x188, parent at +0x50): allowed, or the parent has +0x97.
- FUN_18025f780(doc, parentDesc, out), the child-type list of the Add menus: registry types that pass
  FUN_1807521e0, FUN_180751400 (`+0x134 == 0 && +0x130[doc+0x3e8]`) and are not +0x94, V_qsort'ed by name with
  V_stricmp_fast (comparator 0x18025f760).

Check: every parent > child pair in the 1,741 `.vmdl` files under `content/` (81 pairs) passes FUN_1807521e0
with the inherited lists; with the classes' own lists only, 26 pairs failed.

The 61 classes whose `_class` is a friendly name with spaces are the parametric mesh operations and a few markup
nodes (Add-menu categories Geometry Tools 19, Selection Modification 16, Modify Skeleton 12, Modify Stream Data 7,
Skeleton/Hierarchy 6, Materials/VertexData 6, UV Mapping 6, Modify Markup 4, Morphs 2, Modify Materials 1,
Modify Mesh 1).

Check against content: every `_class` in the 1,741 `.vmdl` files under `content/` (75 classes used) is in the catalog.

## 4. Document and file format

Detail: [MODELDOC_DOCUMENT.md](MODELDOC_DOCUMENT.md): load path (an unknown or abstract `_class` fails the whole
load; unknown keys are ignored; a missing key resets the attribute to its own default), tier0's format upgrades
modeldoc28 → 41, save order (`_class`, `name`, `note`, `dynamic_attributes`, `children`, attributes in list order,
class-written keys; `document_sub_type` last in rootNode), attribute flags (bit 4 not saved as attribute, bit 8
omitted at default), the ~40 classes with their own save/load keys, undo (CUndoHistory, 100 steps per document).

Deliberate difference: a .vmdl with a `_class` the catalog does not know opens here and keeps that node and its keys as they are,
although Valve's whole load fails (0x1805db020 finds no descriptor, or an abstract one, and every caller gives up). The class can be
one that Valve's format upgrades rename or drop before the load, so refusing it could block an older file that ModelDoc opens.

Writer, checked on the 1,741 `.vmdl` files under `content/`: CRLF, no final newline, non-empty string arrays one per
line, bare dotted keys, `-0.0` kept, floats as the shortest float32 decimal rounded ties-to-even
(`vmdl-document.ts`, `kv3-text.ts`: tier0's FUN_1800d7b10). 1,737 of the 1,738 modeldoc41 files re-save byte for
byte.

## 5. Outliner, node menu, Add Node, property editor

Detail: [MODELDOC_OUTLINER.md](MODELDOC_OUTLINER.md): the attribute object layout, the outliner rows and icons, the
node context menu sections, the Add Node dialog (FUN_18025f130 / FUN_18025e7a0), the name editor, wizard triggers.
Open there: the property widget table (CModelDocEditorPropertyDomain vtable 0x1813ee918) and multi-edit.

## 6. Preview

Detail: [MODELDOC_PREVIEW.md](MODELDOC_PREVIEW.md). The 3D view is a CQToolSceneWidget, the same as the Particle
Editor's (camera, light rigs, sky, tone mapping), so the PET ports apply. View modes (table 0x181721550), camera rules
(SetViewMode 0x1801033d0, framing 0x180b96ae0), the view-controls strip (0x180110040), ground and axis, every display
setting with its default, helpers, manipulation, timeline. Game preview launches the real game: not portable.

Preview perf (2026-12-13, vector.vmdl compiled, headless Edge against the worktree's own vite, dev build, cs_office_d
open behind; 25 runs each after 3 warm-ups; main-thread time of the change, its queued tasks and the next frame's
animation callbacks, without the idle wait for vsync):

| operation | p50 ms | p95 ms |
| --- | --- | --- |
| popup open (View Settings) | 12.1 | 14.4 |
| popup open (Cloth Settings) | 14.3 | 16.3 |
| toggle Show All Hitboxes | 8.1 | 9.8 |
| view mode change (Perspective / Front) | 8.9 | 10.4 |
| tone mapping Override scale change | 2.4 | 3.2 |
| a frame while orbiting | 3.8 | 4.5 |
| selection change (attachment) | 17.0 | 52.4 |
| append 12 capsule copies, selected (Mirrored Duplicate's append path) | 28.6 | 59.4 |

The preview's own share of the last two (profiled, 10 runs): selection change ~3 ms, append ~6 ms (tessellating the
12 new helpers; the rest of the doc keeps its resolved helpers and tessellation by identity). The rest is the outliner
(OutlinerPane / OutlinerRow / greyedIds ~25 ms on an append), the menu bar and property editor re-renders, and the
background map's sliced program linking (program-keep.ts) landing in the window; those are outside the preview.

## 7. Browser port (web/src/features/modeldoc)

| piece | file | state |
| --- | --- | --- |
| catalog: classes, attributes, descriptor fields, allowed parents, Add-menu child list, key bindings | `modeldoc-catalog.ts`, `modeldoc-data.ts` | done (§3) |
| .vmdl read / write | `vmdl-document.ts`, `lib/kv3/kv3-text-write.ts` | done (§4) |
| sessions, selection, undo | `modeldoc-store.ts`, `modeldoc-edit.ts` | basis; [D 2026-12-23] Valve's undo labels listed and compared, merge keys never used (MODELDOC_DOCUMENT.md §6) |
| window, menus, docks, keys, status bar | `ModelDocEditor.tsx`, `ModelDocMenuBar.tsx`, `ModelDocDocks.tsx`, `modeldoc-layout.ts`, `hooks/use-modeldoc-keys.ts`, `modeldoc-status.ts` | done as reversed; unported commands show disabled |
| commands | `modeldoc-actions.ts` | File New/Open/Save/Save As/Close, Undo/Redo, Copy (0x180230090), Cut, Delete, view modes, F6/F7/F8, lighting modes, Default/Toggle Layout |
| Source Content Outliner, Undo History | `OutlinerPane.tsx`, `UndoHistoryPane.tsx` | see the rows below |
| Node Editor dock (re2_props §3) | `NodeEditorDock.tsx`, `NodeNameEditor.tsx`, `props/node-editor-model.ts`, `props/node-editor-lock.ts`, `modeldoc-dock-base.ts` (`nodeEditor` instance) | toolbar only while floating (dock actions + Lock Selection, FUN_1800dbd70), FUN_1800dbf30 node list, name editor FUN_1800dd7e0 (class label, (Multiple) / (Anonymous), subtype row, Add Note / note box "Edit note", Add Child menu "Add %1" mode 2, Replace With... visibility FUN_18025cf00, Open New Editor...), Make New Instance FUN_18012b560 ("Node Editor N", locked, Prevent Docking); Replace With FUN_180260120 (`replace-node-dialog.ts`, `modeldoc-replace.ts`, `replace-overrides.ts`); Change Subtype FUN_18025f940 (`change-subtype.ts`, writers `node-subtype.ts`), the 25 custom node widgets (names only, `nodeWidgetNames`), the issues box; compiled preview items (`hooks/use-editor-items.ts`, `props/compiled-roots.ts`, `preview/compiled-attrs.ts`; the classes without rows are listed there) |
| property editor (re2_props §1, §2, §4–§7) | `ModelDocPropertyEditor.tsx`, `MdValueEditor.tsx`, `MdTreeRow.tsx`, `props/prop-values.ts`, `props/prop-rows.ts`, `props/prop-widget.ts`, `props/prop-choices.ts`, `props/prop-edit.ts`, `props/prop-tree.ts`, `props/prop-array.ts`, `props/prop-row-menu.ts`; catalog ranges and choices from `tools/re/modeldoc_enums.py` / `modeldoc_nodes.py`, struct tables, member choices and new array elements from `tools/re/modeldoc_structs.py` | flags 6 (filter, help panel); value strings per type (tier0 parsers in `lib/strtools`), dynamic attributes, array rows (CPropItem_Array: `[i]` element rows when every path's count agrees, Add to Array / Remove Item buttons, menu Add / Remove / Move Up / Move Down / Insert Before / After / Expand All / Collapse All / Default, slot 14 ops with the dll's new elements) and struct rows (the struct table's members, slot 18 callbacks, flattened members), suppressed / hidden rows, sort priority, groups (`+` expanded), union over the selection with mixed values, one "Set %s" step, Reset to Default, sliders with step, enum combos, edit-kind widgets (0x180aa3bc0), hit groups, cloth shape / proxy / LOD group lists, Activity "", VSNAP Output; what this pass left is taken up in §7.3 and its "Left" list; model-derived lists (attachments, streams and mesh IDs: closed, `props/model-attachments.ts`, `stream-choices.ts`, `mesh-id-choices.ts`), framerate source rate, help-system text |
| Source Content Outliner (re2 §1) | `OutlinerPane.tsx`, `OutlinerRow.tsx`, `OutlinerToolbar.tsx`, `outliner-tree.ts`, `outliner-filter.ts`, `outliner-view.ts` | no RootNode row, empty-list skip (vf 0x248 overrides), singletonOrder / expandedTypes defaults, flat list, Show Empty Categories, plain / regexp / wildcard filter with flag 1, expand / restore, highlight, delegate pens, Shift+expand, ExtendedSelection, inline edit; what is left: MODELDOC_OUTLINER.md §3a |
| F2 rename (re2 §1.5) | `node-rename.ts`, `node-rename-dialog.ts`, `RenameNodeDialog.tsx`, `node-names.ts` | dialog, [0-9A-Za-z@_] sanitiser (UTF-8 bytes), scope uniquing, undo "Rename node %s", messages; reference updates (`node-rename-refs.ts`): the Bone fixup through vf 0x138 (base 0x1805f2930: scalar attributes of edit kind 13 / 14, lowercased lookup FUN_1805f78d0; AggregateRenderMesh 0x18004ff40 none) and the renamed class's vf 0x140 kind (`refKind`, extracted by `tools/re/modeldoc_nodes.py`) over every node's scalar string atoms (V_stricmp_fast); [I] the vf 0x138 overrides that rewrite private members (`UNPORTED_138`: mesh skin bone lists, cloth "joint_name" tables, VSNAP bone arrays, game-data atoms, anim / weight-list / scale-set tables), FUN_1805dc220 name-table update taken as succeeding |
| node context menu (re2 §2) | `node-menu-model.ts`, `node-menu-actions.ts`, `node-ops.ts`, `NodeContextMenu.tsx` | every item, icon, show / enable rule; Enable, Disable, Select Nodes In Set, Rename, Duplicate (FUN_1805e0180; vf 0x220 copy: every key but `name` and the uncopied flag-2 attributes of classes without a copying override, `modeldoc-copy.ts` copyFields), Delete (FUN_1805defa0: kind-1 nodes skipped), Delete All Children, Add..., Add %1, Add Folder, Group Into Folder; Replace With (OnReplaceNode FUN_1800e2fe0); Add Attribute (vf 0x260 lists as `addAttrs`, slot 16 → vf 0x258 writes `dynamic_attributes`); Mirrored Duplicate FUN_1800e2c10 (`mirror-duplicate.ts`, `mirror-shapes.ts`, `mirror-xform.ts`: name / bone-reference / hit-group mirror tables 0x1816dae00 and 0x1816daec0, per-class vf 0x128 for Attachment(Influence), Hitbox, HitboxCapsule / Sphere, PhysicsShapeBox / Capsule / Cylinder / Sphere, float32 SIMD maths from the disassembly: 0x180526cd0, 0x180526f40, 0x180532b80, 0x180532590, 0x180532980, bone transforms 0x18063b4a0); PhysicsShapeHull / PhysicsShapeMesh through the offset frame FUN_180693d10 (`mirror-hull.ts`: 0x180528270, 0x180532360, 0x180529d10, 0x18052aab0, 0x18052ea30 / 0x18052c710; the mesh +0x160 is not saved); wizards (`wizards/`, MODELDOC_OUTLINER.md §7); file submenus with Copy Path To Clipboard (`node-widgets/node-files.ts`, `NodeFileMenus.tsx`; Open and Open Containing Folder disabled); [I] prefab commands (reported through runModelDoc) |
| Add Node dialog (re2 §3) | `add-node.ts`, `add-node-rows.ts`, `node-create.ts`, `node-placement.ts`, `pick-parent-dialog.tsx`; picker options in `components/dialogs/browse-choices.tsx` | rows, unnamed_%s, FUN_1805de370 create, FUN_18025d760 placement, "Pick parent for %s" with "(New %1)" rows, post-create selection; [I] subtype rows (model FGD classes not in fgd.json), wizards and their hooks |
| preview | `PreviewPane.tsx`, `ViewControlsStrip.tsx`, `ModelDocAxisOrigin.tsx`, `modeldoc-view-settings.ts` | ground, axis origin, light rigs, post, perspective camera rules, strip buttons |
| the other 9 docks | `NotPortedPane.tsx` | placeholders in their reversed places |

### 7.1 Custom node widgets, batch A (branch md-widgets-a, 2026-12-13)

Shown in registry order (`NodeWidgets.tsx` `WIDGET_ORDER`, the 28 `_initterm` stubs 0x180003720..0x1800038e0).
Components in `components/node-widgets/`, logic in `node-widgets/`.

| widget | files | ported / open |
| --- | --- | --- |
| AnimFileReferenceEditor (FUN_18014c850) | `AnimFileReferenceEditor.tsx`, `TimelineSliceEditor.tsx`, `MiniTimelineSlice.tsx`, `TimeHoldRow.tsx`, `anim-file-ref.ts` | slice editor, mini timeline (hit test, drag clamp, paint), holds, the four undo labels, "Adjust Event Timing?" with FUN_18062f290 over the edit-kind-10 attributes; the source file's frame count and rate: `mesh-source/md-source-anim.ts` (I_CLOSED_G29_MODELDOC.md, second and third pass) |
| AnimOrder (FUN_1807683a0 buttons) | `AnimOrder.tsx`, `ButtonStrip.tsx`, `anim-order.ts` | Clear, Populate (compiled sequences, else pick type 8 names) |
| ChildDocumentViewer (0x18014e340) | `ChildDocumentViewer.tsx` | button text per class; [I] ChildDocument nodes exist only in a finalized document and the finalize is not ported: button disabled |
| ClothChainAttrEditor (0x18014eec0) | `ClothChainAttrEditor.tsx`, `ClothChainTable.tsx`, `cloth-chain.ts`, `cloth-chain-attrs.ts`, `pick-nodes-dialog.tsx` | row editors per class, columns / cells / edit rules, Remove Joint, Clear edited data, version update, Add Joint ("Pick nodes", "Duplicate Joint"); Settings dialog, Replace text, presets, Extract sub-ClothChain, column widths and shared UI settings ([D 2026-12-23], I_CLOSED_G26_MDW.md); presses, F2 / typing, Tab and focus loss (`chain-cell-press.ts`, `TextCellEdit.tsx`; locked cells open no editor, 0x180ab48e0; an edit goes to every selected cell, 0x180ab2680); [I] cell messages. The struct's load (0x1809c6dd0, 0x1809c7440, 0x1809c72a0, spring migrations 0x1809c8da0) and constructor values: `cloth-chain-load.ts`; ClothRigidCloudCluster's chain.parent_node and its parent_node attribute are one string (node +0x118: getter 0x18064a530, setter 0x18064f1d0; the struct loads last). Rows and definitions are read by the member hash, case-blind (0x180ae29e0) |
| ClothNodeListEditor (0x180150e20) | `ClothNodeListEditor.tsx`, `cloth-node-list.ts` | combo (pick type 23, never cleared), Add / Remove / rename / Track Selection, unknown names light red; the outliner drop "Add Nodes to list" ([D 2026-12-23] FUN_180152e20, drag source `outliner-drag.ts`); [D 2026-12-16] Track Selection's lookup FUN_1805e0b10(doc, 0x10, text): the scope-16 table keyed by the lower-case Murmur name hash, first node of a name |
| ExtractMotionEditor (FUN_180153ac0) | `ExtractMotionEditor.tsx`, `extract-motion.ts` | Specified Motion Frames grid, Change / Remove / Add Motion Frame, timeline frame, "already exists" box |
| GenericButtons (MeshOpAddBone) | `GenericButtons.tsx`, `generic-buttons.ts` | strip and fit rule; [I] the preview's mesh-op vertex selection (node+0x2e0) is not ported, so the click writes nothing; the other mesh ops' entries not read |
| PhysicsShapeEditor (FUN_180164a00) | `PhysicsShapeEditor.tsx`, `physics-shape.ts` | messages, Collision Info, surface text, shape lines, summary, budgets; [I] the one-node physics compile (resourcecompiler vf 0x68) → status-2 branch; surface data from `surface-info.ts`|
| PhysicsDetailLayerEditor wizards | `detail-layer-wizards.ts`, `detail-layer-dialogs.tsx`, `detail-layers.ts` | Add / Remove / Copy-Paste Run, the three pick dialogs, apply rules, layer label ([D 2026-12-16] +0xd0 is PhysicsDetailLayer's empty_detail_layer_allowed, always 0 on an override; the outliner's copy used the inverted prefix rule, fixed); [D 2026-12-23] the collision dictionary's detail layers come from scripts/collision_detail_layers.vdata (vphysics2 0x180297f70), whose base CS2 copy (core pak01) lists none |

Perf on vector.vmdl (headless Edge, dev build, own vite, 20 runs; cs2.exe was running on the machine). "widget" is
the React Profiler's actualDuration summed over the widget's own subtree; "total" is select → widget text in the DOM
(host Node Editor, property grid, outliner and views included), and click → return for edits.

| widget (node) | mount widget p50 / p95 ms | mount total p50 / p95 | edit widget p50 / p95 | edit total p50 / p95 |
| --- | --- | --- | --- | --- |
| AnimOrder | 0.2 / 0.5 | 19.0 / 43.8 | 0.1 / 0.3 (Populate) | 0.6 / 0.8 |
| ExtractMotionEditor | 0.1 / 0.4 | 22.7 / 54.5 | 0.0 / 0.4 (remove) | 0.2 / 0.9 |
| GenericButtons (Bindpose Bone) | 0.2 / 0.4 | 33.9 / 66.6 | 0 / 0 (no-op click) | 0.3 / 0.6 |
| ChildDocumentViewer (BreakPieceEmbedded) | 0.1 / 0.3 | 34.8 / 77.8 | – | – |
| ClothChainAttrEditor (30 joints) | 3.3 / 10.9 | 26.8 / 57.2 | 1.6 / 10.1 (check box) | 15.0 / 45.8 |
| ClothNodeListEditor (30 names) | 1.0 / 2.7 | 23.0 / 49.1 | 0 / 0 (Add, empty text) | 0.4 / 0.7 |
| PhysicsShapeEditor (capsule) | 0.6 / 1.8 | 34.5 / 72.8 | – | – |
| AnimFileReferenceEditor | 0.2 / 0.3 | 31.8 / 60.3 | 0.0 / 0.2 (add hold) | 0.5 / 0.7 |
| PhysicsDetailLayerEditor | 0.1 / 0.4 | 20.8 / 48.2 | – | – |

Every widget's own render is under 11 ms p95. The total mount is over 40 ms at p95 for every node, including the
one-button ChildDocumentViewer, so the excess is the host's selection change (Node Editor, property grid, outliner,
preview), not a widget: open in §8.

### 7.1b Custom node widgets, batch B (branch md-widgets-b, 2026-12-13)

| widget | files | ported / open |
| --- | --- | --- |
| GenericButtons: DuplicateFaces (FUN_1806c9150), VertexTranslate (FUN_1806c9550), UVMapBox (FUN_1806c9320), VertexTransform (FUN_1806c9420), SelectByLasso (FUN_1806c9230, only with > 2 lasso points); MeshDrawOrder → AnimOrder's strip (vf 0x168 FUN_1807683a0) | `generic-buttons.ts`, `mesh-op-buttons.ts`, `GenericButtons.tsx` | entries, icons, tooltips; VertexTransform with a VertexTransform ancestor copies angle / position / box_dimensions under "Fit Vertex Transform Bounds to Parent" (FUN_1806f2a20 / FUN_1806c7390); [I] the other clicks (Duplicate Faces / Vertex Translate "… Reset Pivot", UV Map Box "Fit bounds to selection", Vertex Transform "… to Model", Lasso camera FUN_1806f2300) read the preview's op input mesh (+0xc0) and vertex selection (+0x2e0), not ported: no change |
| MeshDrawOrder (ctor FUN_180793a40) | `MeshDrawOrder.tsx`, `mesh-draw-order.ts` | Clear (FUN_1807940e0), Populate (pick type 13 names = CModelPreviewMaterial vf 0xb0: every material group's materials, de-duplicated, from the compiled model `previewMaterials`) |
| GenericPicker (FUN_1800fadc0, pick 0x1a) / LassoPicker (pick 0x1b) | `GenericPicker.tsx`, `LassoPicker.tsx`, `mesh-op-picks.ts` | the pick buttons; the node side of a finished pick: SelectByLasso vf 0x178 FUN_1806f2ce0 (`applyLassoPick`), SelectByMeshID FUN_1806f3060 ("Pick MeshID '%s'", `pickMeshId`); the pick tool (BeginPick FUN_180250df0): `preview-tools/picker-tool.ts`, MODELDOC_PREVIEW_TOOLS.md §14.16 |
| GroomInfo | `GroomInfo.tsx` | "Groom Stats" header, table; [I] the node's groom data (+0x170) writer was not found and there is no alembic reader: empty table |
| ImpostorEditor | `ImpostorEditor.tsx` | "Generate Impostor"; [I] FUN_18078a990 needs IModelDocLoaderUtils (vf 0x60 finalize) and a render: disabled |
| PrecomputedTransmissionEditor | `PrecomputedTransmissionEditor.tsx` | "Bake Textures"; [I] wizard Run FUN_18029acc0 (loader + SH bake): disabled |
| TextureGenerator | `TextureGenerator.tsx` | "Open output file..."; [I] OnClickedBrowse FUN_18016a3a0 opens the content file in the shell: disabled; snooper/reopenfile.png is not in the CS2 install |
| ScaleSetEditor (FUN_1801681a0, metacall 0x18004f800) | `ScaleSetEditor.tsx`, `ScaleBoneRow.tsx`, `scale-row-style.ts`, `LiteEdit.tsx`, `scale-set.ts` | filter (FUN_1805ef950 mask), Root Offset row ("Modify Root Offset"), bone tree (FUN_180169480), inherited scale (FUN_1807a1f50), look (FUN_180169180), "Modify Scale (%s)" (SetScale FUN_1807a2bb0 clamps ≥ 0), Clear Scale / "Clear Scales"; `scales` saved sorted by strcmp (FUN_1807a2890). OnItemChanged ("Modify Scale List") is unreachable (items not editable) |
| MovementSettingsEditor (FUN_180161090, metacall 0x18004e190) | `MovementSettingsEditor.tsx`, `MovementSpeedRow.tsx`, `CapabilitiesField.tsx`, `movement-settings.ts`, `movement-settings-read.ts`, `movement-settings-edits.ts`, `movement-settings-step.ts` | the struct as the load FUN_18093c7e0 fills it from the ctor FUN_18093bbe0 (gait table DAT_1816de3b0: 75 / 75 / 150 / 150) and the save FUN_18093d4a0 / FUN_18093d000 writes it (ranges FUN_180afe2c0: equal → one float); enums SharedMovementGait_t / MovementCapability_t from the static schema (DAT_1816de550 / DAT_1816de4b0); rows (FUN_180162dc0), slots 0..23 with their compare / clamp rules and labels; [D 2026-12-16] the load runs over the struct's bytes (`movement-settings-read.ts`): the range reader FUN_180afe510 writes one float per array element and fills a short array from the float before, so long arrays write into the next members and entries (I_CLOSED_G22_MODELDOC.md §11); a missing `<Gait>_crouch` with crouch speeds on copies the gait; [D 2026-12-23] the capabilities list fires FlagsChanged per check (FUN_180a77160), its Clear once per item and once more, and closes with the table rebuild; the number edit commits on Return always and on focus loss after typing, unclamped (FUN_180a63970, `qt-double-edit.ts`) |

Perf on vector.vmdl (headless Edge, dev build, own vite :5438, 20 runs, cs2.exe running; widget inputs from
models/chicken/chicken.vmdl as a stand-in compiled model: 117 bones, 13 materials, because vector.vmdl has no compiled
model in the game). Columns as in §7.1.

| widget (node) | mount widget p50 / p95 ms | mount total p50 / p95 | edit widget p50 / p95 | edit total p50 / p95 |
| --- | --- | --- | --- | --- |
| ScaleSetEditor (117 bones) | 10.9 / 33.3 | 41.5 / 93.8 | 4.8 / 18.5 (Modify Scale) | 2.5 / 2.9 |
| MovementSettingsEditor (vector's 4 gait rows) | 2.6 / 8.1 | 23.9 / 58.4 | 0.2 / 1.4 (Smooth Paths) | 8.9 / 34.1 |
| MeshDrawOrder | 0.2 / 0.5 | 20.5 / 49.6 | 0.1 / 0.3 (Populate) | 0.5 / 0.9 |
| GenericButtons (Duplicate Faces) | 0.1 / 0.4 | 20.7 / 50.1 | – | – |
| LassoPicker + GenericButtons (Select by Lasso) | 0.2 / 0.5 | 20.9 / 50.5 | – | – |
| GenericPicker (Select by MeshID) | 0.1 / 0.2 | 21.6 / 47.8 | – | – |
| GroomInfo | 0.1 / 0.3 | 21.9 / 54.2 | – | – |
| ImpostorEditor | 0.1 / 0.2 | 22.3 / 48.5 | – | – |
| PrecomputedTransmissionEditor | 0.1 / 0.3 | 17.2 / 40.7 | – | – |
| TextureGenerator (CavityMap) | 0.1 / 0.1 | 19.2 / 40.8 | – | – |

Every widget's own mount and edit is under 40 ms at p95; the total over 40 ms at p95 is the host's selection change, as
in §7.1. Open: with 24 movement rows (Add Speed ×20 during the run) the movement widget's own mount was 10.7 / 44.9 ms,
over 40 ms at p95 (rows memoized on `rowSig`, cells `LiteEdit`); a table that size needs a cheaper row.

### 7.2 Property editor pass (branch md-props, 2026-12-13)

Ported 1:1:
- SoundPicker (edit kind 7, FGD type 0xd): ctor FUN_180bae0a0, Set 0x180bb35b0, PickSound 0x180bb22a0, the second line
  FUN_180bb3820 ("vo." + "%u_%u"), SoundSelected 0x180bb2180 (`SoundPicker.tsx`). The Sound Event Picker dialog
  FUN_180bae380 with rows FUN_180bb2590, filter FUN_180bb38f0, Select FUN_180bb1df0 / Reference FUN_180bb3420 (the
  not-in-mod note), double click FUN_180bb1820, Cancel FUN_180bafc20 (`props/sound-event-picker-dialog.tsx`,
  `sound-picker-model.ts`). Data from the game files: thumbsrv `--modeldoc-data` writes
  `public/game/modeldoc/modeldoc_soundevents.json` (21,261 events, 186 files), the toolhelp files and VData
  (`web/scripts/sync-modeldoc-data.mjs`, run by sync-game).
- Gradient (edit 5) and VDataChoice (edit 8) are unreachable in CS2 ModelDoc: no catalog attribute has those edit kinds,
  FGD type → edit kind maps nothing to 5, and no CS2 model FGD var is `vdata_choice`.
- FindAndReplaceStringAttrVals 0x180230620 (Ctrl+F): show + raise the Find & Replace dock, focus its Find combo.
- Help panel: helpsystem.dll vf 0xd8 register / vf 0xd0 lookup / page 0x180009a20, toolhelp loader FUN_180005530
  (`lib/helpsystem/toolhelp-file.ts`, `props/help-system.ts`).
- KV3 text FUN_180ae3040 flags 0 (blob / array / table ""), dynamic 0xb GetString FUN_180ae2ed0, cvttsd2si of
  non-finite doubles, the colour compare FUN_180ae5020 / FUN_180ae5670 with DAT_1816f0cc0, FUN_180aea190's array /
  table / double branches, "%g" inf / -inf / nan (tier0's CRT).
- invisible_func / writable_func: the function registry FUN_180b86330 is never registered into, so FUN_180b86550 gives
  the empty entry: such a row is not suppressed and not editable.
- Dynamic attributes FUN_1805f39f0 are named "$<key>" (display = the key, no help id). The domain's +0x11 is 1
  (FUN_180b86fa0), so 0x180b875a0 asks vf 0xe8 first: dynamic rows (0x1805f5bc0) and variable-less FGD rows
  (0x180bc54e0) are spurious: colour 0xff3c3cff, sort -10000, no Reset, "remove_attr" (0x180b88fe0 → vf 0xf0: FGD
  0x180bc61d0 removes the key, dynamic 0x18004ff40 does nothing).

Perf on vector.vmdl (dev server, headless Edge, 25 runs after 3 warm-up, after the start-up warm work went quiet;
cs2.exe was running on the machine). "flush" = until React committed, "paint" = until the next frame.

| op | flush p50 / p95 ms | paint p50 / p95 ms |
| --- | --- | --- |
| select node → property editor fills | 35.9 / 43.5 | 39.2 / 51.6 |
| focus a row → help page | 6.6 / 9.5 | 18.3 / 20.2 |
| value edit commit (Enter) | 31.8 / 36.0 | 36.7 / 42.8 |
| open the Sound Event Picker (21,261 events) | 15.1 / 18.7 | 22.0 / 25.3 |
| type in the picker filter | 10.4 / 14.0 | 22.1 / 27.0 |
| Ctrl+F → Find field focused | 0.3 / 1.6 | 2.7 / 17.2 |

The property editor itself takes about 0.5 ms of a select (CPU profile); the rest is the other docks re-rendering on
every selection (ModelDocMenuBar ~3.2 ms, every OutlinerRow ~2.7 ms, NodeNameEditor, ViewControlsStrip,
AnimationControls, FindReplacePane) and React's dev-mode cost. On a commit the main map's views and Object
Properties also render (SelectionOutlinePass, entities PropertyRow).

Left [I] in this pass: sound playback (soundsystem.dll), the Duplicate path (a vsndevts write), the soundevent mod test
(soundsystem vf 0x38), the help crumb list, the FGD help context per class (sync-model-fgd.mjs keeps no file per
class), typed KV3 arrays' text, a spurious FGD row's display text, the remove_attr undo name, and the older [I] items
in `props/*.ts` (row-merge key FUN_180020830, IsEditable callbacks, required drawing, indent, value types 6 / 8,
pick lists vf 0xb0). Pass 2 (§7.3) closed all of them but sound (partly) and typed arrays, and has the second
perf table.

### 7.3 Property editor pass 2 (branch md-props2, 2026-12-13)

Closed, 1:1 (the addresses sit next to the code):
- Row merge (PE:0x180013000 key = case-blind name + item kind; FUN_1800106d0 info merge: sort max unless 0, important
  OR, read-only OR, required differing → off, required-and-empty differing → dropped, help id / context differing →
  ""); rows sort important, priority, order. Struct members over several paths keep only the paths that have them
  (FUN_180020830). `props/prop-rows.ts`, `prop-tree.ts`.
- IsEditable (attr vf 0x80): the setter-less attributes and the conditional rules (AnimBaseParams, AnimAlign,
  AnimMarkupCurveBase, AnimFrame / Subtract, BreakPieceEmbedded, AttachedModel 0x18074c2a0 / 0x18074c220);
  `props/attr-editable.ts`. Required-and-empty drawing (FUN_180032140: red label, the tooltip line), info +0x60.
- Help: label from the help file (FUN_180015ec0 / FUN_180015bc0, `helpLabel`), crumbs (FUN_1800095e0 mode 0), the FGD
  help context per class (FUN_1804a5fd0: the defining .fgd's path, `override_help_context_name`, slot 22 0x180bc3690);
  `sync-model-fgd.mjs` writes `helpContext` per class.
- Spurious FGD row display (slot 19 writes nothing → the name), value types 6 / 8 unreachable (0x180b886e0).
- Pick lists (picker vf 0xb0 per class, table 0x181721180, sort FUN_1800b1ad0) and the picker colour (FUN_180251af0 /
  FUN_1800fb780: red "Invalid pick", yellow "Picked node is disabled"); `props/pick-lists.ts`.
- remove_attr / Reset undo name: PE FUN_1800186e0 → FUN_180037790 → FUN_1800397b0 → FUN_1800365c0 mode 0 → domain
  vf 0x38 0x180b88930 → listener 0x180aa5750 "Set %s" (a spurious row: "Set ").
- Enum fallbacks: every enum's string setter starts from a fallback before its V_stricmp_fast walk; all 53 setters
  and tables read (values 0..n-1 in the catalog's order), `props/enum-fallbacks.ts`; parseValue and IsEditable's
  enum reads use them.
- Sound play: SoundPicker PlayOrStopSound 0x180bb2480 / UpdatePlayStopButton 0x180bb3d00 (100 ms poll, stop icon),
  the picker dialog's press FUN_180bb1c40; SoundOp vf 0x68 / 0x178 / 0x98 as `props/sound-play.ts`, the file decoded
  by thumbsrv `GET /sound` (`SoundData.cs`: ValveResourceFormat's sound stream, WAV or MP3).

Left [I]:
- Pick roots 1 and 2, the extra names and Pick / Browse / Go To: closed (`props/pick-lists.ts`, `hooks/picker-go-to.ts`), but for the
  bones of source files.
- Typed KV3 arrays print "": tier0's KV3 text reader decides which arrays come back typed, and tier0 is not in the
  Ghidra project.
- Sound: only one-file events play, at full volume (soundsystem.dll's operator stack, vf 0x68 0x1801d23a0, its operators not read);
  the Mod column's test vf 0x38 0x1801dad30 asks for the event file's asset at search-path index 0 ([D 2026-12-23]
  ResourceSystem vf 0x118, AssetSystem vf 0xc0, mod table 0x18008a350), taken as csgo: an addon is not known; Duplicate writes the addon's vsndevts (no browser counterpart).
- Tree rows [D 2026-12-23, propertyeditor.dll 20261112 unless noted; `MdTreeRow.tsx`, `TreeIndent.tsx`, `ArrayDragHandle.tsx`,
  `props/prop-default.ts`]: 11 px of indent per level (0x18003ce40) with the tree lines (0x18003dd80; first / last child flags
  0x180015bc0); box, drag handle and text positions 0x180032d30 / 0x180032dd0 / 0x1800326e0; flattened members without gaps, the
  label before its editor (0x18003c880); an array's element shows its plain index in the darkened text colour (0x180032140).
  An element is dragged by its handle, by swaps with its neighbour in one undo step (0x180033ae0). Element and member rows have
  the accent colour and "Reset to Default" (modeldoc_editor 0x180b875a0). Reset is an entry of the row's context menu
  (FUN_180017400: the buttons with +0x30 set, a separator, FUN_180016180's actions), not a button: its position +0x40 is
  2 only with `reset_to_default_icon` (0x180b88087), which nothing in the dll or the game's FGDs sets, and the row draws
  positions 1 to 3 (0x18003cece, 0x18003cf2a, 0x18003cfc6). A step is named by the row's own attribute: "Set " for an
  element (its attribute has no display), the member's display for a member. A group's label has the accent colour when a
  row under it does (0x180022dd0). Labels are elided in the middle (0x1800325ad;
  Qt 5.15.2's QTextEngine::elidedText, `lib/qt/elide-middle.ts`); rows never scroll sideways
  (0x18003bf00). No attribute, element or member has an always-default flag, a default / IsDefault / Reset callback or a
  label colour, and no struct names its elements (read out of the dll's objects). A struct is at its default when every member is
  (FUN_180b01ed0), an array when the count and every element are (FUN_180b01ca0). The members' defaults are what the
  registration leaves in them (`tools/re/modeldoc_structs.py`): CModelDocTransformStruct has the editor camera's angles
  (35.264389, 225, 0), so a new RBF pose shows as changed. [D 2026-12-24] A double click on the label or a click on the box toggles the row, with Shift its children too
  (0x180032fa0, 0x180014790), and the menu ends with "Copy" (0x180017880) and "Paste" (0x180017b50, enabled when the clipboard holds
  a non-empty KV3 table and the editor is not read-only): `props/row-clip.ts`; groups have the menu too (`props/group-open.ts`).
  A click selects rows (0x180038240). The middle button dragged beside the rows changes the selected value rows
  (PropertyManipulation 0x1800395f0 / 0x180039650, `props/row-scrub.ts`), one undo step from the press on. A middle double click on
  a label switches the debug mode (0x180032fa0, editor +0x100): the help panel then names the row under the pointer
  (0x180035cc0, `props/row-debug.ts`); it does not show raw names in the rows.
- FGD `suppress_expr` (5 vars in the model FGDs) is not evaluated (FUN_180bcee80).
- Colour (value type 9) has no alpha in Hammer; the port's color255alpha widget shows one.

Perf (vector.vmdl, own vite :5439, one headless Edge, 24 runs after 3 warm-up, dev build; cs2.exe running, CPU
67–76 % busy before the runs, empty frame p50 / p95 16.7 / 17.2 ms). flush = until the rows are in the DOM, paint =
until the next frame. Unprofiled run:

| op | flush p50 / p95 ms | paint p50 / p95 ms | property editor's own JS per op (profiled run) |
| --- | --- | --- | --- |
| select an Attachment (picker rows, pick list) | 16.5 / 37.3 | 26.9 / 44.2 | 4.0 ms of 51 |
| select a GenericGameData (FGD rows, help labels) | 21.9 / 36.7 | 29.6 / 45.6 | 3.3 ms of 67 |
| select 17 Attachments (row merge) | 15.1 / 38.7 | 27.3 / 47.2 | 3.3 ms of 54 |
| select 12 PhysicsShapeCapsules (row merge) | 38.7 / 44.2 | 60.2 / 68.5 | 3.9 ms of 68 |
| value commit (Enter, parent_bone) | 28.2 / 37.3 | 35.8 / 43.5 | 3.3 ms of 42 |

The property editor's share (inclusive CPU samples under `props/`, the editor components, PropertyRow / GroupRow and
the ui editors; 100 µs sampling) is 3–4 ms per op. The rest of a selection is the host: the other docks and the
preview (capsules draw helper geometry), which is over the 40 ms p95 to paint on this busy machine and belongs to the
outliner / preview work (§8 "Node Editor selection change").

## 8. Open items

Status 2026-12-14. Branch modeldoc-editor was merged into master on 2026-12-14 at the user's request, with the items
below still open (the earlier rule was "no merge until open items = 0"; the user chose to merge the basis now). Each
open item is marked [O] (portable, not done yet) or [I] (cannot be recovered or has no browser counterpart, with the
reason). Later ModelDoc work continues on its own branches from master.

Summary of what is open (details in the lines below and in the sub-documents):
- Wizards: 65 of 73 wizard runs (they need attribute_picker 0x180277ce0, multi_attribute_picker, parent_picker,
  cloth_chain_picker, compiled data, source-file imports and the cloth tools); Flatten All Prefabs FUN_18074edd0; the
  three favourites wizards (Add Meshes, Add Simple Animations, Add Break Pieces From Mesh) need source-file imports, so
  their menu items stay disabled.
- File submenus (modeldoc_utils resolver; source loaders FUN_1800621e0 / FUN_180062620; Open / Open Containing Folder /
  Checkout).
- Preview: the scene trace, hover, Tool_Selection select / box / lasso / Esc, F and Ctrl+Alt+A are ported
  (MODELDOC_PREVIEW_TOOLS.md §14, branch claude/md-preview-tools-70a5e8); the attachment gizmo drag, the manipulation
  mode / space / gizmo size commands, the fly keys and Z, every helper target, the scale gizmo, the Settings Toolbar,
  the deferred update, Tool_Picker / BeginPick with its consumers (§14.1–§14.16, branch claude/md-preview-p3-p5-9747d9).
  Left: vertex selection +0x2e0 and op mesh +0xc0 (P5; SelectByMeshID's trace), VertexAttachment / Create Attachment
  From Vertex (§6.3a), physics grab, the picker row's Browse / Go To; skeleton draw and
  IK display, auto exposure, prism tubes, sequence bounds,
  Source Content View bones, the Default Entity placeholder.
- Animation: AnimationControls Playback_* commands, TimelinePane / MultiTimeline, SequenceSlot, BoneMergeTool,
  SoundEventPreview (its list is done, playing a row is left: I_CLOSED_G29_MODELDOC.md), the Animation Details and Morph Explorer docks, the clip filter FUN_180a41370.
- Widgets and props: §7.1 / §7.1b / §7.2 / §7.3 left items (GroomInfo, Impostor / Transmission / TextureGenerator,
  movement ranges, ClothChain tools, typed KV3 arrays, pick-list roots 1 / 2, FGD
  suppress_expr, colour alpha …).
- Error list: the vf 0x120 node class checks (31 overrides) as the error list runs them (mode 0): `node-checks.ts`, `node-checks-anim.ts` ("Node class checks" below); archetype checks and Fix buttons ("Error list archetype checks" below); compiler messages; `needsCompile` CRC route.
- Seven vf 0x138 rename overrides. The document node array order after edits is in (`node-order.ts`, 2026-12-23).
- Perf: Mirrored Duplicate of 12 capsules p95 43.9–48.5 ms (goal < 40); the MovementSettings 24-row mount p95 44.9 ms.

Done:
- Singletons (0x1805ddf80): registry order, default parent (FUN_1805e0540: the first allowed-parent entry over the base chain that is a registered singleton type, looked up as that singleton's node by FUN_1805e0f40, one made earlier in the pass included; none → the root; a parent type with no node → FUN_1805de370 registers the node unattached, so the tree and the save never see it; [D 2026-12-16] for createNode that case is unreachable in every document kind (`node-create.test.ts`) and makes nothing). Every CS2 singleton's parent is RootNode; the other cases are tested on a made-up catalog (`modeldoc-singletons.test.ts`). Empty singletons are left out on save (vf74 +0x250: AnimationList 0x180604690, BoneMarkupList 0x1806046d0, PhysicsShapeList 0x180604700, Softbody 0x180604740, SoundeventList 0x18091b080 → base 0x1805f8b10; `savedChild`).
- Attribute defaults: every one of the 1,307 distinct attributes carries its captured `default` (`modeldoc_defaults.py --per-class`: no class constructor differs); `makeNode` uses them.
- Copy (0x180230090), Cut, Paste (0x1802306b0), Duplicate (0x180230260).
- Recent Files (app +0x98): 100 kept (init 0x180bb69a0: max(app vf 0x178 0x180209bd0 = 100, 10)); Add FUN_180bb4210 (case-blind match FUN_180bb4800, `*_autosave` skipped); the submenu (wnd vf 0x1b0 0x180b9bd10) lists the first 10 as "&N - path", then "Clear Recent File List" only when the list is not empty, else one disabled "<No recent files>".
- Menus: File (ModelDoc's override 0x180129690 at vf 0x1b8; the File menu has no Asset submenu: wnd vf 0x1c0 is the base 0x18004ff40 → 0), Edit (UpdateEditMenu 0x18012a690: "Undo"/"Redo", "&Undo: %s"/"&Redo: %s" with mnemonics), Asset (UpdateAssetMenu FUN_180b9d4c0), Tools slots (moc FUN_180046fe0: 9 ShowRenameDialog, 10 ShowErrorList FUN_18012ad00, 0xb ShowCompileDebugger), View > New / Toolbars.
- Error list (session sink +0xf98, vtable 0x1813ec8a0; popup wnd +0x208): `modeldoc-error-list.ts`, `ErrorListPopup.tsx`. Flat list +0x1010 (Add FUN_1801fd980, deduplicated); the compile (FUN_1802268a0) empties it and adds "Compile Failed" (FUN_1800911a0) on failure; every document event (ActiveDocumentChanged, NodeRenamed, NodesModified, NodeAddedToDocument, NodeRemovedFromDocument, NodesChildListChanged; listeners in FUN_180224160 → 0x1801fde70) marks it dirty, and session think FUN_180228410 rebuilds (FUN_1801fcbe0): validation FUN_1801fcfd0 (warnings "Bad parent node: %s" from vf 0x180 base 0x1805f91f0 — "Parent node type is not a valid node type for this node", "Child cannot be an ancestor of its parent", "Folders must be the child of another node" — and "Node requires a name" for name rule 1), then the flat list (FUN_1801fe0a0), blocks sorted by document index + 1 (FUN_1801fcb20). FUN_1801fdcb0: type byte 1 (FUN_1801fdbd0) = Error, 0 (FUN_1801fdc40) = Warning. The popup (UI FUN_1800c8030, refresh FUN_1800c82f0): "Error List: <base name>", Category / Message / Node / Go To (FUN_18022af70: "Go To Node: %s"). ShowErrors 0x180238840 and the Compiled Preview Outliner's errors button (hash 0xa02dc382) open it; the button counts the blocks. Before the node class checks no vmdl in the base content gave an issue; with them see "Node class checks".
- Node class checks (FUN_1801fcfd0 per node, after the parent and name checks: vf 0x120(node, &collection, 0); the collection, vtable 0x1810541f0, keeps errors (vf 0x10 FUN_180624610, +0x20/+0x28) and warnings (vf 0x18 FUN_180624770, +0x38/+0x40), each deduplicated on node + case-blind text, a null node standing for the last context node (FUN_1806244b0); then every error goes to the sink (FUN_1801fdbd0) before every warning (FUN_1801fdc40); FUN_180145170 / FUN_180145200 format an error / warning): `node-checks.ts`, `node-checks-anim.ts`, `node-check-context.ts`, called from `modeldoc-error-list.ts`. Overrides of the empty 0x1800320f0, by class:
  - CModelDocAnim / AnimBindPose / AnimCrossfade FUN_180756a60 (base of the anim overrides): "Delta & WorldSpace are mutually exclusive, only check one of them" (+0xd9 && +0xdd, error); when FUN_18075d0b0 (feature bit 1 and bit 0x80, or bit 0x40 with a root anim_graph_name; CS2 mask 0x40EB) and not FUN_18075d190 (ModelDocUtils001 DAT_181aacfa8 vf 0xa8 0x18006c260(model_archetype, "animgraph_attribute"); no CS2 archetype has it), every attribute tagged animgraph_incompatible (token 0xa783c0f5: AnimBaseParams activity_name (ACT_IDLE exempt), activity_weight, weight_list_name, delta, worldSpace; 1DBlend blend_anim_events, fixed_blend, fixed_blend_val; 2DBlend blend_anim_events, fixed_blend, row/col_fixed_blend_val) away from its default warns `"<display name>" attribute should not be used when using AnimGraph, reset value to default if possible.` (display name: attribute vf 0x98 0x180196bb0).
  - AnimFile / AnimFileReverse / GeoCacheAnimFile FUN_180638c70: base; Import Bone Scales (+0xe8) on a source that is not .fbx/.dmx warns. AnimFrame FUN_1808c6530: base; source animation equal to its own name (error); frame_type index 0 with frame < 0 (error, %d). 1DBlend FUN_180762a00: base, AnimGraph "Blend 1D" warning, blendList entry naming itself (error); the pose-parameter checks are mode 1. 2DBlend FUN_180766500 / EmptyAnim FUN_18087aba0 / PoseParam FUN_180614580: `ModelDoc "<class>" node incompatible with AnimGraph, use <X> instead` ("Blend 2D" node, "Zero Pose" node, graph parameters). AnimAddLayer (0x18087bfa0) and the other layer markups FUN_180758a70: an ancestor anim warns "…incompatible with AnimGraph due to child markup nodes", then the node itself. AnimConstraintBoneInput FUN_180896430: "Constraint missing parent bone" (warning). AnimConstraintRbf FUN_1808acb20, AnimForceBoneScaleSet FUN_1808c46d0: mode 1 only.
  - BodyGroupChoice FUN_18061b260, LODGroup / LODGroupImpostor FUN_1807b9b20 (+FUN_1807b9c00; render mesh scope, names starting "unnamed_" skipped): `<class> references unknown mesh: '<name>'`. BoneMarkupList FUN_1806043a0: primary root bone not a root bone (error). DefineBone FUN_18063ce60: "No parent bone specified" (warning), a cycle through parent_bone (FUN_18063cd00) "Cannot specify self or any child as parent" (error); the "could not be found" text is mode 1. DistanceField FUN_18080fd30: body group missing / choice out of range (errors, FUN_18054ffb0). MorphIncrementalControl FUN_1807d4570: shapes sorted by peak (FUN_1807c2150), peak range and equal-peak pairs (%.2g, `printfG(x, 2)`). PhysicsHullFromPoints_Point FUN_180724b10: parent import_mode not SingleHull (warning). BaseBreakPiece / BreakPieceEmbedded / BreakPieceExternal FUN_18064ec20: modification type 2 needs a PhysicsBodyMarkup with that tag. GenericGameData / BreakCommand FUN_1805d9560: CDestructiblePart m_PartsData piece names must name a BreakPiece or BreakCommand (FUN_1805d79a0). AnimEvent FUN_1807bfe20: AE_DESTRUCTIBLE_PART_DESTROY hit group needs a CDestructiblePart GenericGameData (FUN_1807c08c0). VSNAPFile FUN_1806a3180: no output and no name (error).
  - Mode 1 only (never from the error list): Attachment family FUN_1805eaeb0 ("Unknown bone '%s'"), IKChainJoint FUN_180612eb0. FootCycle 0x180632f70 is empty.
  - [D 2026-12-23] GroomGroup FUN_180784960: every GroomMeshFile below it (FUN_180779ff0 with 2, 2: any depth, disabled ones too), its material's RED2 / REDI searchable user data (FUN_180783340 → FUN_180585700, FUN_180ad3420; `translucent`, `HairShader`, FUN_180ae4680): `Material "%s" failed to load.`, `Material "%s" is not using a proper hair shader.` on the mesh, the opaque / translucent mix on the group. `node-checks-groom.ts`, `groom-materials.ts`, thumbsrv `SearchableData.cs`.
  - Prefab 0x180750a20: "Prefab target file '%s' not found", an error, a warning on a disabled node, when the document's cache entry for the target (+0xc8) is not loaded: state 2 when the file is found in CONTENT and reads, else 0 (0x1807a8eb0, 0x1807a9490). The browser asks the content route (`check-files.ts`).
  - [D 2026-12-23] GenericGameData / BreakCommand hit group FUN_1805d7160 (ToolService_001 DAT_181aad170 vf 0x1e8, names case-sensitive; HitboxBase group_id, BasePhysicsShape hitgroupname); AnimEvent AE_FOOTSTEP "Override sound is invalid." FUN_1807bfe20 (class by FUN_1805d7fe0 → FUN_1804a4940, class metadata verify_override_sound_foot_choice): node-checks-gamedata.ts. The hit group list read from the installed server.dll is the one the 20261124 client.dll binds (0x181afaaf0).
  - [D 2026-12-16] MorphIncrementalControl with more than 32 shapes: FUN_1807c2150 (MSVC std::sort: insertion ≤ 32, median guess FUN_1807c1a60, heap FUN_1807c1d70 / FUN_1807c1f90) with `a.peak < b.peak`, ported as `msvcSort`; checked against the binary run in unicorn (`node-checks-sort.vectors.json`).
  - IKChain 0x1806118e0 (joints per solver: 3, 3, 1, 4, 1; empty default target bone), DynamicConfig / EditorDynamicConfig 0x18074cde0 and SpawnConfig 0x18074ce20 → 0x1807414b0 over the config elements' vf 0x298 (0x180741770, 0x1807417e0, 0x180741820, 0x1807418f0, 0x180741970; every other element 0x180741760 → 0x1807414b0; the first that answers 1 ends the walk): `node-checks-config.ts`. VSNAPFile's set output_vsnap 0x1806a3180 → 0x180ad0d70 → 0x180ad0940: "Output override '%s' is not a valid vsnap name". A config loop, which Hammer follows until its stack ends, is walked once.
  - Base content (1,742 .vmdl under content/): no crash, p95 0.05 ms per file for the whole validation (node scan); 887 warnings, all AnimGraph ones except 2 BodyGroupChoice unknown-mesh warnings, no errors.
- OpenFile FUN_180ba0290 → FUN_180ba0360: an unreadable file → "Error opening file" / "Cannot open '%1':\nThe file does not exist!"; session Load (vf 0x30 0x180225970) 2 = ok (recents), a failed read → the session becomes a new untitled document (vf 0x18 0x1802257e0), returns 1 → "Error opening file" / "Failed to load '%1':\nError while loading the file:\n%2", session kept. Save As FUN_180ba13c0: default name without its extension.
- SessionCycleWidget KeepActive read from the binding table ("Ctrl"), as 0x180b990d0 looks it up.
- ModelDocOutliner DebugRefreshOutliner FUN_1800f0f70 (Shift+F5): the image cache cleared and the tree rebuilt from the document (FUN_1800f2d50). The browser's tree is drawn from the store, so the action clears the outliner's icon cache (`clearNodeIconCache`, `hooks/use-node-icon.ts`) and the store redraw does the rest.
- Favourites menu (FUN_1800f1bb0): each item is a wizard registry entry (+8 label, +0x10 name, +0x18 icon, +0x20 tooltip); its mapped(void*) runs OnRunTopLevelWizard (FUN_1800407a0 case 2 → FUN_18025f130 step 3): one undo step "%s" unless entry +0x29, vf 0 run with the top-level flag, commit (`add-node.ts` runTopLevelWizard). An item is enabled only when its wizard's run is ported.
- Compiled Preview Outliner filter: FUN_18013bad0 → FUN_180a5b5d0(tree, roles 0x101/0x102/0x103, flags 0): the CQFilteredTreeWidget walk of `outliner-filter.ts` without keep-children; texts from FUN_18013c6f0 (0x101 name, 0x102 vf 0x100 text or prefix).
- EditorSettings +0x218 (= session +0xf78, "editor +0xf78"): NodeEditor.weightListEditorShowValues (writer 0x180247e30, enum table 0x181721808 None / Always / Slider / Editable, default 0 from the ctor 0x1802440b0; setter 0x18016ad90 marks the app tool settings dirty when the session is active). [D 2026-12-23] The save: 0x180b9f470 sets app +0x198; the frame function vf 0x68 0x180ba29f0 calls 0x180ba1dd0 once the flag is set and 0.5 s have passed since the last save (+0x19c); also closeEvent 0x18012aca0 (always, before the query-close) and PreShutdown 0x180ba1360 / Shutdown 0x180ba2950, which find no session (CanQuit vf 0x70 0x180b9e4a0 → 0x180b9e4c0 closed them; toolframework2 0x180049ea0 asks every tool; its caller was not traced). The save takes the settings of the session active at that moment into app +0x1f8 (0x180201ce0) and writes the file; ToolInit 0x180b9f220 → 0x180ba1130 reads it once; a new session copies app +0x1f8 (0x180201140). Ported: `modeldoc-tool-settings.ts`, `node-widgets/weight-show-values.ts`. An unknown or empty text is read as 0 (0x18024b3d5).
- [D 2026-12-23] What marks the settings, checked against the callers of 0x180b9f470: File > Exit is the window's own `close()` (0x180b9b8fd), so it runs closeEvent once and closes that window's session only (0x180b9e5d0 on wnd +0x130; the base closeEvent 0x180b9db30, all sessions, is overridden). OpenFile 0x180ba0360 on an open path only activates it (0x180b9e800 → 0x180ba2340): no Recent Files entry, no mark. A failed load marks too (0x180ba0d64 adds the untitled path). The outliners' expandedTypes (0x180040d80) and expandedCategories (0x18013b460) and the Stream Visualizer's fields (0x180046220) mark on a change. The port marks for these but does not save the fields.
- [D 2026-12-23] OpenFile loads into the last session for which app vf 0x118 0x1802011d0 holds (+0x19 new flag, document not modified); it keeps its EditorSettings. A new document is not modified: 0x1805ddf80 clears doc +0x3bc after the singletons (0x1805de0cf). Ported: `modeldoc-store.ts` `untouched`; test `modeldoc-open-close.test.ts`.
- [D 2026-12-24] The modified state is a flag, not a comparison with the saved state: every notify sets doc +0x3bc (0x1805e2910), undo and redo too, and only a save (0x1805dce20) clears it. Undoing back to the saved state leaves the document modified. Ported: `modeldoc-history.ts`.
- [I: not ported, each marks the settings in Valve: the autosave 0x180bb75a0; the Export dialog's options (0x180203590); Import's Recent Files entry (0x1802025b0). The outliner filter's own expansion marks nothing: 0x180a5b770 and 0x180a5b5d0 block the tree's signals around it [D 2026-12-24]. After a window closes no session is active until the window manager activates another window (0x180b9e5d0 sets vf 0x168 = 0); the port activates the last session at once.]
- Delete and Cut's delete (0x180230f60).
- Undo depth 100.
- Open and Save As filters, and the Save As path clash warning.
- The Open dialog and the MRU list.
- One window per document, the Ctrl+Tab cycle, query-close, the status widget, Undo History.
- Compile (FUN_1802268a0): runs the installed resourcecompiler.exe on the server, and thumbsrv serves the output (`docs/BACKEND.md`).
- Open dialog's "Model" row: FUN_180ba8860 reads +0x18, which FUN_180201e00 never writes. Valve's result is heap-dependent (3 = new document, 2 = nothing); the port takes 3.

Open:
- [O] Outliner, rename, node menu, Add Node: ported (§7 rows; the outliner pass, MODELDOC_OUTLINER.md §3a "Outliner port, round 2", closed the skeleton view, Node Type Filter dialog, per-subtype icon tint FUN_18025c910, labels, archetype rows and favourites; its own left items are listed there); PhysicsHullFromPoints replace from a hull file: `mesh-source/md-hull-file.ts`. Wizards (MODELDOC_OUTLINER.md §7): registry (73), applies-to, menu items, Add Node rows, OnRunWizard and all node vf 0x268 hooks ported with 8 runs; [I] the other 65 runs. File submenus (ported 2026-12-24): FUN_1800e10a0 → ModelDocUtils001 (modeldoc_utils.dll, imported into the Ghidra project: interface 0x1800010b0 → factory FUN_180069690, object vtable 0x180c49c58, vf 0x58 0x180069800 = this+0x28, the resolver made in FUN_1800696a0, vtable 0x180c49868: load FUN_180061ad0 (kind 1 mesh FUN_1800621e0, 2 anim FUN_180062620; "Absolute paths forbidden: %s", "Bad content path: %s", ".nocompile."), release FUN_180060cb0, full path FUN_180060d10, dependency count / name FUN_1800613c0 / FUN_1800613e0); the submenu FUN_1800e1450 (title, header "<b>%1</b>" or the yellow mod :: path form, Open, Open Containing Folder, Checkout, Copy Path To Clipboard) is ported; Open / Open Containing Folder are shell actions a browser does not have and stay disabled, Checkout shows only under revision control.
- [O] Rename fixups (node vf 0x138; `node-rename-refs.ts`, `node-rename-members.ts`): base 0x1805f2930; ported overrides ClothRigidCloudCluster / ClothSelfCollisionCluster 0x180651790 (chain.joints joint_name), WeightList 0x180615c10 / ScaleSet 0x1807a1430 (bone tables rebuilt, saved sorted by strcmp), GenericGameData / BreakCommand 0x1805d5710 (game-data atoms of edit kind 0xd, written back); AggregateRenderMesh 0x18004ff40 none; IKJointConstraint_Plane 0x180683340 (+0xb8, not saved). [I] Mesh / RenderMesh / ClothProxyMorphLayer 0x180785db0, Anim / AnimCrossfade 0x180629520, ClothProxyMesh 0x1807ea180, VSNAPFile 0x18069f6e0: members loaded from source files, not in the .vmdl. FUN_1805dc220 (name table) succeeds for scope-unique names. The doc node array (+0x68/+0x70) is registration order (FUN_1805dc550 appends, FUN_1805dbca0 then registers the children): the port numbers them the same way (`node-order.ts`).
- Mirrored Duplicate note (0x180627220 `test r15d, r15d; jle`): the first suffix pair "_l" / "_r" is never swapped, so lowercase `_l` / `_r` names and bone references stay as they are (vector.vmdl: `leg_upper_r` stays). The mirror parameters are FUN_180532340(p, 1.0, 1, 1, 1, 0): all three axes flip (a point reflection), as the call at 0x1800e2c82 passes them.
- Node-op timings (2026-12-13, vector.vmdl, 233 nodes, headless Edge, dev build, op + React commit to the next macrotask, 25 runs, p50 / p95 ms): node menu build 2.9 / 4.1; Duplicate 14.4 / 35.7; Mirrored Duplicate of 17 Attachments 14.3 / 35.8; of 12 PhysicsShapeCapsules 31.1 / 65.9 (the op itself ~4 ms in node; the rest is the preview's helper geometry (`preview/md-helper-geometry.ts`) and outliner re-render, over the 40 ms goal: open); Add Attribute 10.2 / 12.6; Bone rename with fixup 11.1 / 31.2.
- Wizard timings (2026-12-13, vector.vmdl, headless Edge, dev build, op + commit to the next macrotask, 22 runs, p50 / p95 ms; cs2.exe was running, machine busy): node menu with wizard items (12 capsules) 1.4 / 2.5; Mirror Position Vectors (12 capsules) 26.9 / 50.7; Copy Values From To (12 capsules) 33.0 / 77.0; Sort Nodes In Folder (17 children) 15.3 / 43.1; Add Bone + post-create hooks (name_prompt answered) 16.9 / 41.6; Add 'Leaf Only' BoneMarkupList 0.0 / 0.1 (no change: vector's list is None); Mirrored Duplicate of a 256-vertex PhysicsShapeHull 10.3 / 13.5. The wizard runs alone take 0.7-0.9 / 1.2-1.6; a one-field commit alone is 11.9 / 31.6, so the p95s over 40 ms are the shared commit / re-render path (preview, outliner), as for Mirrored Duplicate of capsules above.
- Outliner timings (2026-12-13, branch md-outliner, vector.vmdl, 233 nodes, headless Edge, dev build, action to the
  next animation frame + macrotask, ≥24 runs, p50 / p95 ms; cs2.exe was running on the machine): filter keystroke
  16.2 / 22.2 (regexp 16.4 / 21.2); Expand All 16.7 / 19.5 (was 47.6 / 91.9 before the rows were windowed);
  Collapse All 15.4 / 16.6; view mode switch to Skeleton View 14.0 / 15.5, back 17.7 / 18.4; select from the outliner
  16.5 / 32.8; Mirrored Duplicate of 12 capsules (op + every dock) 41.9 / 63.2, of which the Outliner is ~3.5 ms per
  run (profile); the rest is native style / layout and `ModelDocHelpers` rebuilding capsule geometry (~9.6 ms,
  preview/md-helper-geometry.ts).
- FUN_1805defa0's skipped nodes are those whose vf 0x110 is 1: vf 0x110 returns descriptor +0x134 (e.g. 0x180761250, 0x180896640), so singletons are never deleted by it (`node-ops.ts` deleteNodes, `modeldoc-delete.ts`).
- [O] Property editor: edit kinds, pickers, custom widgets, enum lists. Batch A widgets: §7.1 (their [I] items there); pass 2: §7.3 (closed and left items there).
- [x] Node Editor selection change (host pass, 2026-12-13): docks read only the session fields they draw
  (`useWindowSessionPick`: AnimationControls, BoneMergeTool, ClipPreview, CompiledPreviewOutliner, TimelinePane, Undo
  History), the Edit menu subscribes on its own (the bar no longer re-renders per edit), helper tessellation is kept per
  resolved helper and a state change only recolours (`StatedHelper.base`), and `findNode` indexes a root on its second
  lookup. vector.vmdl, dev build, own vite, headless Edge, 25 runs, action to the next frame, p50 / p95 ms (cs2.exe
  running): select from the outliner 21.5 / 29.6 (was 18.8 / 42.8, agents saw up to 78); select 12 capsules 21.1 / 30.2;
  commit one field 19.7 / 28.4; Copy Values From To on 12 capsules 14.1 / 29.0 (was 33.0 / 77.0); Mirrored Duplicate of
  12 capsules 27.7–29.0 / 43.9–48.5 (was 39.4 / 74). What is left in the duplicate: tessellating the 12 new capsules
  (~3.5 ms), the outliner append (~2 ms), dockview scrollbar layout and React dev-mode element cost.
- [O] Secondary docks: Animation Details and Morph Explorer (preview).
- [O] Preview (drawing pass: `MODELDOC_PREVIEW.md` "Preview drawing pass"): closed since: the skeleton draw (no CToolSceneSkeleton in this scene), the IK Display section (no widgets), auto exposure's luminance, the pan trace 0x180b95160, the attachment prisms (pick geometry), the helper lists (MODELDOC_PREVIEW_TOOLS.md §14); sequence bounds 0x18091df20 (I_CLOSED_G26_MDP.md) and Source Content View's bones (MODELDOC_PREVIEW_TOOLS.md §14.3); open is the treadmill velocity, which needs animation playback (not ported). Session +0xd50 is "the selection asks for a source-content view" (+0xd48 its text from node vf 0xb8 / 0xc0, written by FUN_1802349f0); the HUD FUN_18025ad10 shows +0xd48 when set and only otherwise "ScaleSet %s Active For Preview"; with showModel 0 it hides the model (0x1801ebc40). Session +0xd51 is set only by the legacy import FUN_180229c90 and cleared by a successful compile.
- Create Attachment From Vertex tool (Tools menu, moc slots 0xc / 0xd): ported, MODELDOC_PREVIEW_TOOLS.md §6 and §6.7.
- [I] Error list: [D 2026-12-23] of the compiled preview's 81 classes only CModelPreviewMaterial overrides vf 0x1b0 (0x1801bb7e0, the skinning warning; `compiledIssues`), open is only whether a compile's rebuild already sees the reloaded resource; Prefab's vf 0x180 override 0x180750f00 (clone rules, node +0x60) is not checked (the browser does not instance prefab sources); the compiler's own messages (asset vf 0x88 writing into the sink in-process) never reach the browser, whose resourcecompiler runs out of process; [D 2026-12-23] +0xba4 is the manipulator drag's state (0x180255860 / 0x180255a50 / 0x180255e10), and the list is not rebuilt while it is not 0 (FUN_180228410; `sessionBlocks`); FUN_1801fcdd0's Prefab mod check never fires (one game). Node class checks: see the [I] / [O] list under "Node class checks".
- Error list archetype checks (end of 0x1801fcfd0): `archetype-checks.ts`. The archetype named by the root's model_archetype (case-blind, no fallback) runs its list, built by 0x18020a630: the base's entries, its own registered ones, then the checks with the default flag, which only check_mesh_filter has; no such archetype runs that one alone. check_consistent_materials is empty in this build (vf 8 = 0x1800320f0); check_prop_data 0x18003aa40 compares the compiled Model KeyValues with should_have_prop_data; check_mesh_filter 0x180038080 warns about an exclude-by-default filter that keeps none of the source file's meshes. All are warnings. check_has_pose_param 0x1800360a0, check_consistent_eyes 0x180031b10 and check_no_scale 0x180039430 are ported with their fixes. [I] Read but not ported (CS2's model_archetypes.txt names none; not all of their fixes are read): check_has_activity / animation / bone / weightlist share 0x180038ba0, check_has_attachment 0x1800323b0, foot 0x180033620, game_data 0x180034210, ikchain 0x180035810, check_mesh_in_bodygroup 0x180036d70 (I_CLOSED_G42_NOTES_RECHECK.md).
- Fix buttons (0x1800c8e50, message record 0x38 bytes: +0 type, +8 text, +0x10 check, +0x18 / +0x20 fix, +0x28 its data, +0x30 CRC): only the archetype checks give one (the vf 0x120 collection, vtable 0x1810541f0, has no fix slot): Fix: Add prop_data 0x18003ab90, Remove prop_data 0x18003ac30 (with its "Failed to remove prop_data" box), Reset Mesh Filter 0x180038870. A fix that worked strikes its message through (0x1800c8cc0) and asks "Re-Apply Fix?" before it runs again.
- [I] Debug Compile Steps... (CQModelDocEditorCompileDebugger FUN_1800c2260, bind context ModelDocEditorDebugger FUN_1800c1ce0: ToggleDebugging Ctrl+Shift+F11, StepForward F11, StepBack Shift+F11, StartDebugging, EndDebugging): steps through the in-process CModelDocCompileDebugger; the browser compiles with resourcecompiler.exe out of process, so there is nothing to step. Not portable.
- [I] Copy/Rename... (ShowRenameDialog): AssetRenameSystem_001 (assetrename.dll) is not reversed or ported; with no asset the item beeps (silent), with one it does nothing.
- [I] `needsCompile`: asset vf 0x98 is CResourceAsset (vtable 0x1804987f0, assetsystem 20261124) 0x180052b30 → FUN_18006f6f0(asset, 1, 0), the compiled-state check (type IgnoreCompiledState, "Resource Compile Failed" bit 0x20, the compiled file's dependencies against the content files' CRCs, "No Game File", missing special dependencies). Needs the .vmdl_c dependency table and the content CRCs from the server; the browser's stand-in is "no successful compile of the document as it is now".
- [I] Qt dock sizes: DefaultLayout resizes the window to 1920 x 1200; CreateWidgets sizes only setMinimumSize(10,10) on dock contents and resize(500,400) on the animation docks; QDockAreaLayout splits the rest by every child widget's sizeHint, not computed. 300 px sides and a 28 % bottom stand in.
- [I] Save dialogs: "Save Session" caption, the outside-content-folder questions ("Save File", "Open File") and Save's allowed-path check (FUN_180bb9580) have no browser counterpart; the vmodel warning "Old .VMODEL File Loaded" never fires (the Open filter has no .vmodel).
- Other files (reported): the Bone Merge Tool's prefab load box is QMessageBox::warning (FUN_1800bd400, "Load Failed", "Failed to load ModelDoc prefab\n\n%s\n\n%s", Ok): the icon in `BoneMergeTool.tsx`'s [I] is the warning icon ([D 2026-12-16] closed). [D 2026-12-16] Save As Editor Config 0x1800bcf40: getSaveFileName(tr("Open"), dir +0x508, the load's filter); the private document copied, its "@bonemerge" (EditorDynamicConfig scope) renamed to QFileInfo::baseName through FUN_1805e5500 (no unique name; FUN_1805f6c10 / FUN_1805dc220 failures keep it), saved by FUN_1805e51c0; failure QMessageBox::warning "Save Failed" / "Failed to save ModelDoc prefab\n\n%s\n\n%s". `node-widgets/weight-show-values.ts`'s [I] closes with the EditorSettings +0x218 line above. DebugRefreshOutliner (Shift+F5) is routed from `OutlinerPane.tsx` through `modeldoc-actions.ts`.

Perf (2026-12-13, vector.vmdl, two sessions open, headless Edge on an own vite, 25 runs per op, dev build, p95 to the next painted frame). cs2.exe, Fusion 360 and other agents' Edges were running (CPU ~87 %), so the empty-frame floor moved between runs (p95 16–196 ms) and no run was quiet. The sync part of opening File / Edit / Tools / View is 0.7 / 0.6 / 0.6 / 0.6 ms (p95 ≤ 1.7 ms). Run A (empty frame p95 15.9 ms): File 53.9, Edit 36.2, Tools 34.0, View 29.3, undo 57.9, redo 39.0, Show Error List 22.9, edit with the list open 28.5, redo with the list open 31.9, Go To 50.0, session switch 23.5. Run B (empty frame p95 39.6 ms): File 29.7, Edit 19.3, Tools 22.0, View 23.9, File > Recent Files (submenu alone) 22.3, undo 33.0, redo 34.0, Show Error List 29.9, session switch 36.2. Over 40 ms in one run but not the other: File menu, undo, Go To; Go To is a selection change, whose cost is the docks' selection path (outliner rows), not the list. Profiled per redo with the list open: ErrorListPopup ~3 ms before its rows were memoized, the menu bar ~2 ms before it subscribed field by field (both fixed). issueBlocks on vector.vmdl (263 nodes): p50 0.16, p95 0.79 ms (node). To re-measure on a quiet machine. Save serialisation unchanged.
