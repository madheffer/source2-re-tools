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

Writer, checked on the 1,741 `.vmdl` files under `content/`: CRLF, no final newline, non-empty string arrays one per
line, bare dotted keys, `-0.0` kept, floats as the shortest float32 decimal rounded ties-to-even
(`vmdl-document.ts` VMDL_WRITE, `kv3-write.ts` formatFloat32). 1,737 of the 1,738 modeldoc41 files re-save byte for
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

## 7. Browser port (web/src/features/modeldoc)

| piece | file | state |
| --- | --- | --- |
| catalog: classes, attributes, descriptor fields, allowed parents, Add-menu child list, key bindings | `modeldoc-catalog.ts`, `modeldoc-data.ts` | done (§3) |
| .vmdl read / write | `vmdl-document.ts`, `lib/kv3/kv3-write.ts` | done (§4) |
| sessions, selection, undo | `modeldoc-store.ts`, `modeldoc-edit.ts` | basis; [I] Valve's undo labels and merge keys |
| window, menus, docks, keys, status bar | `ModelDocEditor.tsx`, `ModelDocMenuBar.tsx`, `ModelDocDocks.tsx`, `modeldoc-layout.ts`, `hooks/use-modeldoc-keys.ts`, `modeldoc-status.ts` | done as reversed; unported commands show disabled |
| commands | `modeldoc-actions.ts` | File New/Open/Save/Save As/Close, Undo/Redo, Copy (0x180230090), Cut, Delete, view modes, F6/F7/F8, lighting modes, Default/Toggle Layout |
| Source Content Outliner, Node Editor, Undo History | `OutlinerPane.tsx`, `NodePropertiesPane.tsx`, `AttrEditor.tsx`, `UndoHistoryPane.tsx` | basis; property widgets per type [I] (§5 open) |
| preview | `PreviewPane.tsx`, `ViewControlsStrip.tsx`, `ModelDocAxisOrigin.tsx`, `modeldoc-view-settings.ts` | ground, axis origin, light rigs, post, perspective camera rules, strip buttons |
| the other 9 docks | `NotPortedPane.tsx` | placeholders in their reversed places |

## 8. Open items

- [O] The compiled model is not drawn: the editor shows the resource compiler's output (session +0xbd8); the
  browser has no model compiler. Source Content View (F7) would draw the document meshes before compile.
- [O] Paste (0x1802306b0), Duplicate (0x180230260), Add Node dialog, rename, node context menu: reversed in
  MODELDOC_OUTLINER.md / MODELDOC_WINDOW.md, not ported.
- [I] Delete's undo text, the copy list's handling of nested selected nodes (0x18022c430), the initial camera
  direction before the first frame, Qt dock sizes.
- [I] FileNew shows the Open dialog with one "Generic Model Document" file type; the dialog is not built, a new
  document is created directly, holding a bare RootNode (the new-document contents are in MODELDOC_DOCUMENT.md).
- [I] Singletons: 0x1805ddf80 creates every missing singleton list node (+0x134 == 1: the *List nodes, ScratchArea,
  Skeleton, Softbody, IKData, PrimarySelectionSet …) after a load and for a new document, and the save skips them
  while empty (MODELDOC_DOCUMENT.md §3–4). The port does not create them yet: its order (registry walk 0x1805de370)
  and which parent each goes under are to be read before coding.
- [I] The Asset menu (base CQBaseEditorWnd::UpdateAssetMenu) was not decompiled.
- [O] View-controls popups, ortho view modes, helpers, timeline, animation docks, compile, game preview.

