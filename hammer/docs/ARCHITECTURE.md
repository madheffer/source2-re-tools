# Hammer (CS2) — architecture from the binaries

Build 20261124. Everything here is read from the PE and the Ghidra project; per-subsystem
detail lives in `docs/re/` (APP, DOCUMENT, MESH, ENTITIES, BUILD_RENDER).

## Modules

Hammer is one DLL loaded by the tools framework inside `cs2.exe -tools`. It talks to every
other system through Source 2 interfaces (`CreateInterface` / app-system connection).

| module | exposes | role for Hammer |
|---|---|---|
| `bin/win64/tools/hammer.dll` (38 MB, 47,624 functions) | `VTOOLDICTIONARY003`-style tool dictionary via `CreateInterface` | the editor: app, sessions, views, all tools, **mapdoclib statically linked**, Qt UI |
| `toolframework2.dll` | `ToolFramework2_002`, `ToolServices_002`, `ToolSystem2_001` | tool host: tool dictionary, docking, shared tool services |
| `toolscenenodes.dll` | `ToolSceneNodeFactory_001` | editor scene nodes (grid, helpers, model previews) |
| `scenesystem.dll` | `SceneSystem_002`, `RenderingPipelines_001`, `PostProcessingSystem_001`, `SceneUtils_001` | rendering |
| `worldrenderer.dll` | `WorldRendererMgr001` | compiled-world rendering (preview of built maps) |
| `meshsystem.dll` | `MeshSystem001`, `MeshUtils001` | mesh utilities |
| `propertyeditor.dll` | `PropertyEditorSystem_001` | Qt property grid used by the object properties UI |
| `assetsystem.dll` | `AssetSystem001` | asset database / compile requests |
| `assetbrowser.dll` | `AssetBrowserSystem_001` | asset browser panel |
| `smartprops.dll` | `SmartPropsSystem_001` | smart prop evaluation |

hammer.dll imports: Qt5 Core/Gui/Widgets (≈3,000 symbols — the whole UI is Qt), tier0 (529),
**embree3** (in-editor ray tracing: picking/preview lighting), **libfbxsdk 2020.3.1** (import/export),
WS2_32 (sockets), USER32/GDI32 (clipboard, cursor).

### Libraries compiled into hammer.dll (from assert/log source paths)

| library | files seen | what |
|---|---|---|
| `src/tools/hammer` | 72 | app, editor session, map view, every tool, manipulators, Qt widgets |
| `src/mapdoclib` | 27 | **the document model**: mapdoc, mapworld, mapnodefactory, dmxserialize, mapfilemanager, mapmesh, mapinstance, mapprefab, mappath, mapstaticoverlay, cordonmgr, hammerclipboard, tile grids, nav/vis data, steam audio probes, grass, detail props |
| `src/datamodel` | — | DmElement framework (`CDmElementFactory<T>` ×242, undo templates) |
| `src/movieobjects` | 2 | Dme* types (CDmePolygonMesh, CDmeMesh, rig/anim Dme types) |
| `src/vmf_to_vmap` | 3 | Source 1 VMF import (`vmftovmap`, `source1_bsplib`, terrain) |
| `src/animlib`, `src/particleslib` | 9, 2 | model/particle preview |
| `src/meshutils` | 2 | remesh, triangulate polygon |
| `src/navlib` | 1 | nav mesh (Hammer nav tools) |
| `src/qcontrols` | 2 | shared Qt controls (2D canvas, global hotkeys) |
| `src/modeldoc_lib` | 1 | model modifiers (≈395 ModelDoc RTTI classes are linked in) |
| tier0/tier2/mathlib/bitmap/texturelib/vpklib/zip/protobuf/openssl | — | support |

## Object model (RTTI: 6,995 classes)

- **Document**: `CMapDoc`, `CMapRootElement` → `CMapWorld` → `CMapNode` tree. 134 `CMap*` classes
  (`docs/data/map_nodes.json`); 209 datamodel element types are creatable (`docs/data/dm_element_types.json`):
  `CMapEntity, CMapMesh, CMapInstance, CMapPrefab, CMapGroup, CMapPath(Node), CMapCable, CMapSmartProp,
  CMapStaticOverlay, CMapTerrain*, CMapTile*, CMapVariable*, CMapSelectionSet, CMapVisData, CMapNavData,
  CSteamAudio*` … plus `CDmePolygonMesh*` for mesh storage. The .vmap is a DMX document of these.
- **Reflection**: `CToolAttr` templates (`CBaseConcreteToolAttr` ×954, `CConcreteToolAttrGetSet` ×852,
  `CConcreteToolAttrSaveLoadHelper` ×700, …) over 328 owner classes — this drives the property editor
  and save/load of tool state.
- **Tools**: 84 `CTool*` classes. Every editor tool is
  `CBaseTool : IBindTarget, IToolRenderCallbacks, IHitTestable` (59-slot vtable); variants
  `CBaseTool3D`, `CBaseToolPlane`, `CBaseToolSlider`, `CBaseSelectionTool`, `CBaseMeshSelectionTool`,
  `CGizmoBasedTool<T>` (+`IGizmoListener, IGizmoSnapRules`). Each undoable tool has a
  `C<Tool>State : CBaseUndoable` (13 slots).
- **Manipulators** (gizmos): Gizmo, AxisRotator, EditBox, BarnLight, Point, PointOnLine, PathPoint,
  Rectangle, Sphere, StaticPoint.
- **UI**: 417 Qt classes (`CQHammer*`, `CQMap*`, `CQTool*`, …); docking via qtadvanceddocking.

## Commands

`core/tools/keybindings/hammer_key_bindings.txt` (KV3): 869 bindings, 562 commands, 55 contexts
(`docs/data/hammer_commands.json`). In code, each context is a bind target with a
`CBindTargetDescriptor<T>` (static, or built by a constructor for the toolutils2/qcontrols targets).
`tools/re/bindings.py` finds 68 descriptors with 1,194 commands and 1,452 callback registrations
(`docs/data/bindings.json`). Every command is accounted for:

- 1,141 have callbacks, in 827 distinct functions;
- 38 are modifiers with no callback, which the tool polls (`IsModifierActive`);
- 10 are camera keys polled by hash (`GetCommandValue`);
- 5 `CToolDotaTileEditor` commands are declared only: the entry carries flags and runs no code.

All 55 keybinding contexts match a descriptor (context names compare case-insensitively, as the
hash does). All 869 bindings resolve: 835 to a handler and 34 to a modifier.

A registration has two steps. The entry lookup is an inline find-or-create or a FindOrAdd helper.
The callback store is a std::function swap, an inlined move, `operator=`, a phase-indexed setter or
a fixed-slot setter with bound arguments. Handlers are named `Class::Cmd_<Command>` and
similar in Ghidra via `make_names.py`. The mechanism is described in `docs/REVERSING.md`; the
phase machine is in `docs/re/APP.md`.

| context | class | commands | with callbacks | modifier / polled / declared | distinct handlers |
|---|---|---|---|---|---|
| HammerEditorSession | `CHammerEditorSession` | 218 | 218 | 0 / 0 / 0 | 155 |
| ToolFaceSelection | `CToolPolyFaceSelection` | 123 | 121 | 2 / 0 / 0 | 78 |
| ToolDotaTileEditor | `CToolDotaTileEditor` | 106 | 99 | 2 / 0 / 5 | 61 |
| ToolSelection | `CToolSelection` | 89 | 88 | 1 / 0 / 0 | 63 |
| HammerApp | `CHammerApp` | 76 | 76 | 0 / 0 / 0 | 71 |
| ToolEdgeSelection | `CToolPolyEdgeSelection` | 74 | 71 | 3 / 0 / 0 | 51 |
| ToolVertexSelection | `CToolPolyVertexSelection` | 55 | 52 | 3 / 0 / 0 | 35 |
| PaneContainer | `CQHammerPaneContainer` | 42 | 42 | 0 / 0 / 0 | 24 |
| Camera | `CBindableCamera` | 31 | 18 | 3 / 10 / 0 | 16 |
| (59 more) | | | | | |

"Commands" counts unique entries. One command is often looked up several times, once per
callback or flag, and those lookups are merged. Many handlers are shared through bound arguments,
for example `PauseGame`/`UnpauseGame` → one handler with 1/0, and the `Tool*` session commands →
`SelectToolById(id)`.

## Subsystems (detail in docs/re)

- **App** (`docs/re/APP.md`): hammer.dll registers one interface, `ToolSystem2_001`, returning a static
  `CHammerApp` (0x18677f400); globals filled from a 115-entry ConnectInterfaces table (0x181a3bb60);
  datamodel/DmElementFramework/serializers/FBX are linked in. One `CHammerEditorSession` per map
  (tool manager +0x120, view manager +0x130, document +0x138). 33 tools by id; `SetActiveTool` 0x18033a210.
- **Document** (`docs/re/DOCUMENT.md`): .vmap = DMX binary 9 / keyvalues2 4, format vmap 40; a 39-step
  upgrade table (0x1821b73f0); byte-exact write order established; 41 element schemas.
- **Mesh** (`docs/re/MESH.md`): meshsystem.dll is not used; three layers in hammer.dll
  (CMapMesh → CHammerPolyMesh → core CPolygonMesh shared with resourcecompiler).
- **Entities** (`docs/re/ENTITIES.md`): FGD parser (0x1806ad0b0), 110 helper factories, keyvalues on an
  `entity_properties` element, I/O in `connectionsData`.
- **Build/render** (`docs/re/BUILD_RENDER.md`): compile = child resourcecompiler with an exact command
  line; bakes = in-process vrad3 GPU + Embree + resourcecompiler runs; display = compiled `_c` assets.

The client/server split for the browser port is in `docs/BROWSER_PORT.md`.

## Configuration surface

- ~120 `hammer_*` convars (gizmo sizes, bake-light settings, isosurface, gridnav, debug draws);
  `tools_*` convars; Dota-only features (tile editor, gridnav) share the binary.
- File types referenced: vmap, vmap_autosave, vmf (import), vmdl, vmat, vtex, vpcf, vsnd/vsndevts,
  vsmart, vdata, vpulse, vpost, vrman, vsky, vrad3, vvis, vpk.
