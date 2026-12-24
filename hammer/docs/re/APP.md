# Hammer app framework: bootstrap, sessions, tools, views, input, undo

Build: hammer.dll 20261124 (see `docs/REVERSING.md`). Static analysis only: Ghidra/ReVa decompiles plus PE scripts.
Names are in `tools/re/names/manual_app.json`.

Tags: **[D]** / **[decompiled]** = read in a decompile or disassembly of that code. **[I]** / **[inferred]** = deduced from call context, override patterns or strings.

## 1. Module entry and app-system bootstrap

### Exposed interfaces [D]

- `CreateInterface` (export, 0x1814014c0) is the standard tier0 walker. It goes through the `InterfaceReg` list at `g_pInterfaceRegs` (0x182738740), matching by `strcmp`.
- hammer.dll registers exactly **one** interface. The only caller of `InterfaceReg::InterfaceReg` (0x1814014a0) is the static init at 0x18004a6b0: `"ToolSystem2_001"` → factory `0x180122f50`.
- The factory constructs a function-static `CHammerApp` at 0x18677f400 and returns it. It also stores the pointer in `g_pHammerApp` (0x18677b2e0), which has hundreds of users, for example `g_pHammerApp+0x230` (the main window).
- `VTOOLDICTIONARY003` is not exported through `CreateInterface`. Toolframework2 gets the `IToolSystem2*` from `ToolSystem2_001` and then calls `QueryInterface("VTOOLDICTIONARY003")` (`CBaseToolSystem2::QueryInterface` 0x1814856c0, which returns `this`). So the tool *is* its own tool dictionary.
- `CDmElementFramework` (vtable 0x1816cb008) also answers `VDmElementFrameworkVersion001`, but it is a statically linked internal system, not an exported interface.

Class chain (RTTI): `CHammerApp : CBaseEditorSharedWindowApp : CBaseEditorApp : CBaseToolSystem2 : CTier3AppSystem<IToolSystem2> … IAppSystem`. The other bases are `IBindTarget`, `IAssetMenuCustomCommandContext`, `IEntityReportListener` and `IMapDocExternalToolReferenceProvider`. Vtables: +0 (0x181df3e50, 50 slots), +0x30 (9), +0x1e8 (3), +0x1f0 (1), +0x1f8 (2). A `CBindTargetProxy` is embedded at +0x238 **[D factory]**.

### Dependencies and global interface pointers [D]

`CHammerApp::GetDependencies` (slot 6, 0x180123380) returns `AppSystemInfo_t[]` at 0x18227e650:

| module | interface |
|---|---|
| tier0 | VProcessUtils002 |
| filesystem_stdio | VFileSystem017 |
| assetsystem | AssetSystem001 |
| scenesystem | SceneSystem_002, SceneUtils_001 |
| meshsystem | MeshSystem001 |
| materialsystem2 | VMaterialSystem2_001 |
| resourcesystem | ResourceSystem013 |
| worldrenderer | WorldRendererMgr001 |
| modeldoc_utils | ModelDocUtils001 |
| vrad3 | Vrad3_001 |
| smartprops | SmartPropsSystem_001 |

**How the global pointers are obtained.** `CBaseToolSystem2::Connect` (0x1814855b0) calls the tier-library `ConnectInterfaces(factories, n)` (0x1813e31e0). It walks a fixed 0x73-entry table `{const char* version, void** global}` at 0x181a3bb60 and fills each global that a factory resolves. All `g_pXxx` live in the block 0x182737b70–0x182737f10. Connect succeeds only if `g_pCVar`, `g_pFullFileSystem` and `g_pP4` are all non-null. The most relevant pointers:

| global | interface | global | interface |
|---|---|---|---|
| 0x182737b70 g_pApplication | VApplication001 | 0x182737d30 g_pSceneSystem | SceneSystem_002 |
| 0x182737b78 g_pCVar | VEngineCvar007 | 0x182737d40 g_pSceneUtils | SceneUtils_001 |
| 0x182737c18 g_pFullFileSystem | VFileSystem017 | 0x182737d20 g_pMeshSystem | MeshSystem001 |
| 0x182737c28 g_pAssetSystem | AssetSystem001 | 0x182737d70 g_pWorldRendererMgr | WorldRendererMgr001 |
| 0x182737c40 g_pSchemaSystem | SchemaSystem_001 | 0x182737da8 g_pToolFramework2 | ToolFramework2_002 |
| 0x182737c50 g_pResourceSystem | ResourceSystem013 | 0x182737b98 g_pToolSceneNodeFactory | ToolSceneNodeFactory_001 |
| 0x182737c68 g_pMaterialSystem2 | VMaterialSystem2_001 | 0x182737c38 g_pPropertyEditorSystem | PropertyEditorSystem_001 |
| 0x182737c78 g_pInputSystem | InputSystemVersion001 | 0x182737e90 g_pToolService | ToolService_001 |
| 0x182737ce0 g_pRenderDevice | RenderDevice003 | 0x182737db0 g_pHammerMapLoader | HammerMapLoader001 |
| 0x182737c88 g_pP4 | VP4003 | 0x182737cd0 g_pSmartPropsSystem | SmartPropsSystem_001 |

The full 115-entry table, which includes Source2Client/Server, Panorama, network services and so on, can be re-dumped from 0x181a3bb60.

**Statically linked app systems.** `CHammerApp::Connect` (0x180126200) also calls `ConnectStaticSystems` (0x1805c4f90), once, guarded by 0x1824bc091. It connects three in-DLL app systems through pointers:

- 0x1821b6968 → a .bss object at 0x1824bbdc0, the datamodel **[D]** (2026-12-11: the pointer's file value is 0x1824bbdc0, whose vtable 0x1816c4648 is RTTI `CDataModel` (bases IDataModel, IAppSystem); TOOLBAR.md §undo);
- 0x1821b6ec8 → `CDmElementFramework`;
- 0x1821b71a0 → `CDmSerializers`.

`AppInit` calls their `Init` (`InitStaticSystems` 0x1805c5040). `CFbxSystem` (0x1821b9720) is added through `g_pApplication->vf 0x70(…, "FBXSystem001")`. **datamodel, DmElementFramework and the serializers are linked into hammer.dll; they are not imported.**

### CHammerApp vtable (0x181df3e50) [D bodies, names D/I]

| slot | addr | name | evidence |
|---|---|---|---|
| 0 | 0x180126200 | Connect | base Connect + static systems [D] |
| 1 | 0x180127030 | Disconnect | [D] |
| 2 | 0x1814856c0 | QueryInterface | strcmp VTOOLDICTIONARY003 [D] |
| 3 | 0x181485680 | Init (IAppSystem) | returns 1 [D] |
| 4 | 0x181484860 | Shutdown | sets +0x71; calls slot 26 (AppShutdown), then 27 [D] |
| 5 | 0x181483160 | PreShutdown | layout save; +0x70 = 1 [D] |
| 6 | 0x180123380 | GetDependencies | [D] |
| 7 | 0x1800c60b0 | GetTier → 3 | [D] |
| 8 | 0x18012c750 | Reconnect | [D] |
| 9 | 0x18009db60 | IsSingleton → false | [D body, I name] |
| 10 | 0x1800a0dd0 | GetBuildType → 2 | [D body, I name] |
| 11 | 0x1814810c0 | IToolSystem2 init (ToolInit) → calls slot 24 | [D] |
| 13 | 0x181484900 | per-frame (ToolRunFrame) → calls slot 25 | [D] |
| 16 | 0x180123a50 | HandleToolMessage (KV `reveal_hammer_id`, `map_name`) | [D] |
| 17 | 0x181481320 | NewDocument | FileNew calls `vf 0x88` [D] |
| 18 | 0x181482060 | OpenFile(path, flags) | FileOpen calls `vf 0x90` [D] |
| 19 | 0x18012c6f0 | GetMainWindow | [D] (2026-12-11, both builds; was [I] "cast to the main-window meta-object"): `jmp [vtable+0x188]`, a tail call to this class's slot 49 0x180123590 = `return this+0x230` (the CQHammerMainWnd, field table below); no cast |
| 20 | 0x180127270 | CanProcessEngineInput (`!activeTool->vf39`) | [D body, I name] |
| 24 | 0x180126230 | **AppInit** | [D] |
| 25 | 0x180127050 | **AppRunFrame** | VProf string [D] |
| 26 | 0x180126ec0 | **AppShutdown** | [D] |
| 28 | 0x180125db0 | CreateEditorSession (new 0x268) | [D] |
| 29 | 0x180125df0 | DestroyEditorSession | [D] |
| 30 | 0x180126000 | OnActiveEditorSessionChanged(old, new) | called by SetActiveEditorSession `vf 0xf0` [D] |
| 42 / 43 | 0x180125c90 / 0x180125d40 | Restore/SaveToolSettings ("Editor Session Layouts") | strings [D] |

### Init / frame / shutdown sequence

```
toolframework2: CreateInterface("ToolSystem2_001") -> CHammerApp singleton            [D]
  Connect(factory)        -> ConnectInterfaces table, ConnectStaticSystems            [D]
  Init()                  -> CBaseToolSystem2::Init returns 1                         [D]
  IToolSystem2 slot 11    -> CBaseEditorApp::ToolInit -> CHammerApp::AppInit (24)     [D]
     AppInit:
       register EventMapFileClosed_t listener on g_HammerSettings (0x1824c9470)
       InitStaticSystems (datamodel, DmElementFramework, DmSerializers)
       g_pApplication->AddSystem(CFbxSystem, "FBXSystem001")
       load settings (QMessageBox critical/warning "Hammer" on error)
       new CQHammerMainWnd (0x618) -> app+0x230; 0x18148ca40(wnd, app)
       LoadKeyBindings 0x180126c30 (see Input)
       g_pToolFramework2->vf 0x2d8(register), open-file filters at +0x48 / +0x80:
         "Valve Map Files (*.vmap);;Valve Map Files Autosave (*.vmap_autosave);;Source 1.0 Map Files (*.vmf);;All Files (*)"
       g_pAssetSystem->vf 0xc0(...); attribute-editor factories (guarded statics 0x18227e720..7f8)
       asset custom commands PulseCreateAndLinkAsset / PulseLinkAsset / InteractionCreateAndLinkAsset
  slot 13 per frame -> AppRunFrame:
       fps (+0x29c..+0x2a8, recomputed every 1000 ms); main-window frame 0x1801d63d0
       for each session in app+0x58: CHammerEditorSession::Think 0x180149490
       active session (+0x50): FrameUpdate 0x180137d10 (camera Think + view render)
       flush deferred prefab list +0x250/+0x258
  PreShutdown (5) -> Shutdown (4) -> AppShutdown (26):
       unregister from toolframework (vf 0x2e0), g_pSceneSystem->vf 0xd0, delete main window
  Disconnect (1)
```

### CHammerApp / CBaseEditorApp layout (offsets from app base) [D unless noted]

| off | field | evidence |
|---|---|---|
| +0x20 | tier connect counter | Connect/Disconnect |
| +0x28 | byte set by IToolSystem2 slot 11's helper 0x1814856b0 | [D] |
| +0x48 / +0x80 | CUtlString open / save file filters | AppInit |
| +0x50 | **active CBaseEditorSession*** | GetActiveEditorSession 0x18071b3c0 |
| +0x58 / +0x60 | CUtlVector<session*> open sessions | NewDocument, AppRunFrame, SetActiveEditorSession |
| +0x70 / +0x71 | pre-shutdown / shutdown flags | slots 5 / 4 |
| +0x98 | recent files and autosaves: "Filename %i", "ClosedCorrectly %i", "Autosaved %i", "DisplayInList %i" (load 0x1814972d7, save 0x181498770); ToolInit 0x1814810c0 → 0x181496d50 gives it the app, vf 0x170 and max(10, vf 0x178) = 100 entries | [D 2026-12-23] |
| +0xe8 | the base editor's settings: "Autosaves Enabled", "Time Between Saves", "Max Saves Per Map", "Max Autosave Space 2", "Load Autosave On Crash", "Perforce Integration", "Custom Changelist", "Closed Correctly" (load 0x1814e3790, save 0x1814e3900); ToolInit → 0x1809f4610 stores the app | [D 2026-12-23] |
| +0x19c | float last layout-save time | slots 4/5 |
| +0x1a2 | byte: skip file dialog (FileOpen) | [D] |
| +0x1a3 | byte: "opening file in progress" guard | OpenFile |
| +0x1b0..+0x1c8 | session activation history vector + index | SetActiveEditorSession |
| +0x230 | CQHammerMainWnd* | AppInit / AppShutdown |
| +0x238 | CBindTargetProxy, retargeted to the active session (+0x58) | slot 30 |
| +0x250 / +0x258 | deferred prefab-save list | AppRunFrame |
| +0x290 | object released in AppShutdown | [D] |
| +0x29c / +0x2a0 / +0x2a4 / +0x2a8 | fps, frame counter, last count, last ms | AppRunFrame |
| +0x2b0 | session pending a forced frame update | AppRunFrame |
| +0x2c0 | undo-disabled toggle | Cmd_ToggleDisableUndoRedo |
| +0x2d8 / +0x2e0 | MRU-ordered session list | slots 29 / 30 |

## 2. Editor sessions (one per open map)

### Creation and switching [D]

```
FileNew  (Cmd 0x181481450): override cursor; app->NewDocument() (vf 0x88)
  CBaseEditorApp::NewDocument 0x181481320:
     name = default; s = app->CreateEditorSession() (vf 0xe0, new 0x268, ctor 0x180132a90)
     if !s->InitNew(name) (vf3 0x1801332a0): app->DestroyEditorSession(s) (vf 0xe8)
     else app.sessions(+0x58).add(s); s->vf8(); s+0x19 = 1; SetActiveEditorSession(app, s, 0, 1)
  InitNew: CMapDocSession (0xf20) ctor 0x180163120; doc name "%s.vmap";
     AttachDocument 0x1801354e0; main window adds the session 0x1801d5b20; s->vf12(1)

FileOpen (Cmd 0x1814814a0): QFileDialog::getOpenFileName("Open", filters +0x48) unless +0x1a2;
  app->OpenFile(path, 1) (vf 0x90) -> guard +0x1a3 -> OpenFileInternal 0x181482130 -> session->OpenFile (vf6 0x180133ca0):
     "Begin loading file: %s" ; .vmf -> importer path ("Importing %s"); else CMapDocSession load 0x180164810
     AttachDocument; vf12(1); "Completed loading file: %s (%0.1fs)"; post-load hooks
  then app vf41 (0x180127ac0, the "previously hidden objects" notice)

Switch: SetActiveEditorSession(app, s, bNoHistory, bRaise) 0x181484160
     bRaise: show/raise/activate the session's top widget (s->vf 0xb0)
     assert s in app+0x58 ("Calling CBaseEditorApp::SetActiveSession on an unknown session")
     app+0x50 = s; push history (+0x1b0); app->OnActiveEditorSessionChanged(old, s) (vf 0xf0)
  OnActiveEditorSessionChanged 0x180126000: old->Deactivate 0x180137890; app proxy(+0x238) -> s+0x58;
     s->Activate 0x180137350; move s to the front of the MRU list (+0x2d8)
NextSession / PreviousSession (shared CmdArg handler 0x181480650): open the session-switcher popup (0x18148b480)
     seeded with the active session and the direction argument
```

### CHammerEditorSession layout (0x268 bytes) [D unless noted]

| off | field | evidence |
|---|---|---|
| +0x00 | vtbl CHammerEditorSession (27 slots, 0x181df85a8) | ctor |
| +0x08 | CBaseEditorApp* | CBaseEditorSession ctor |
| +0x10..+0x19 | flag bytes (+0x19 = "registered/opened") | NewDocument |
| +0x58 | IBindTarget subobject vtbl (9 slots) — the session's bind target; the app proxy points here | ctor, slot 30 |
| +0x68 | IToolsResourceListener (registered with g_pResourceSystem vf 0x1c0) | ctor |
| +0x70 | IBindableCommandListener | ctor |
| +0x78 | IAssetFileListener (registered with g_pAssetSystem vf 0x148) | ctor |
| +0xb0 / +0xb8 | event dispatch targets for tool events | tools section |
| +0x120 | **CToolManager*** (0x178) | AttachDocument |
| +0x128 | **CManipulatorManager*** (0x58, ctor 0x180162850): one prototype of each manipulator type and the active manipulator / target pair (below) | AttachDocument 0x180135c0a, RTTI of its vtable |
| +0x130 | **CMapViewMgr*** (0x170): the views | AttachDocument |
| +0x138 | **CMapDocSession*** (0xf20); the embedded **CMapDoc** is at +0x10 (selection, undo histories, worlds) | AttachDocument, many `+0x138)+0x10` sites |
| +0x140 | CBindTargetProxy → the active tool (keyboard context) | ctor, SetActiveTool |
| +0x188 | byte: temporary tool active (PivotPicker) | tools section |
| +0x198..+0x1ac | CUtlVector of 0x70-byte asset-pane entries ("Materials", "Recent: ") | AttachDocument |
| +0x1b8 | CQSessionOptionsMenuObject* | ctor |

There is also a back pointer: `CMapDocSession+0xce0 = session`.

**CManipulatorManager** (`session+0x128`, 0x58 bytes) [D ctor 0x180162850 unless noted]:

| off | field |
|---|---|
| +0x00 | vtbl `CToolEventMapRegistrationHelper<CManipulatorManager>` (0x181dfb698) |
| +0x08 | self (registration helper back pointer) |
| +0x18 | event source it registered with: `(session+0x138)+0x10` = CMapDoc, `+0x20` when the doc's +0x18 is set (0x180ba0710 adds the listener) |
| +0x30 | active manipulator (CBaseManipulator*) |
| +0x38 | the helper it is attached to |
| +0x40 / +0x48 / +0x50 | CUtlVector<CBaseManipulator*> (count, data, capacity); `AddManipulator` 0x180162ee0 appends |

The constructor builds one instance of each manipulator class, each constructed by `CBaseManipulator` 0x181305c40
with `+0x10 = session`, in this order: CSphereManipulator, CEditBoxManipulator, CRectangleManipulator,
CGizmoManipulator, CPointManipulator, CPointOnLineManipulator, CStaticPointManipulator, CBarnLightManipulator,
CAxisRotatorManipulator, CPathPointManipulator (vtables 0x181e2f678, 0x181dee358, 0x181e2e728, 0x181df1ae8,
0x181e02a18, 0x181e02c88, 0x181e2f7f8, 0x181ddebb8, 0x181dddb18, 0x181e01290). It subscribes
`OnHelperRemovedFromDocument` (0x180162e90) to `EventHelperRemovedFromDocument_t` (event type 0x18677b6b8): when the
removed helper is the one in +0x38, the active manipulator gets `vf10(nullptr)` and +0x30/+0x38 are cleared.
Manipulator vf10 is `SetTarget(helper)`: CPoint/CGizmo/CEditBox `vf10` dynamic_cast the argument to their helper
type and rebind (0x18019ea40, 0x18011e6f0, 0x1801069a0); CBaseManipulator's slot is pure (0x1815938b4). 

Readers [D] (scan for every `mov r, [r+0x128]` whose result is then used at +0x30..+0x50; three hits, all
reached as `view+0x58 -> +0x20 = session -> +0x128`):
- `CMapView_UpdateHoverManipulator` (0x180178db0, from the mouse-move path): takes the helper of the hit under the
  cursor (`hit+0x10`). Unless the current manipulator is mid-drag (0x1813069f0 true) or the helper is already the
  target (+0x38), it asks the helper which manipulator it wants (`CBaseHelper` vf0, e.g. 0x18081ff30) and picks
  the pool entry whose name (`CBaseManipulator` vf11, e.g. CPointManipulator 0x1800a0dc0) matches it with
  V_stricmp_fast. The old manipulator gets `vf10(0, 0)` (SetTarget), +0x30/+0x38 are set to the new pair, the
  new one gets `vf10(helper, flag)`, then the active one gets `vf13(view, pos, flag)` (hover update).
  Its only caller is the mouse-move handler 0x180178f90 (call at 0x1801790dd; the other references are exception
  data), so a press never changes the hover: with no move since a gizmo appeared under the cursor (an edge
  double-click's second press after the first selected the edge), the press reaches the tool. Port: every gizmo and
  helper handle presses the handle its last `pointermove` made hot (TranslateGizmo, RotateGizmo, ScaleGizmo,
  BoxGizmo, EditBoxHandles, PointHandles, SphereRadiusHandles) [D] (2026-12-06).
- The mouse-move handler 0x180178f90 (at 0x18017911b): when +0x30 differs from the view's current bind target
  (+0x158) and is not dragging, it takes the old manipulator off the pane's targets (0x181311ea0) and registers the new
  one (0x18130be80), which puts it in front. The pane's other targets stay: the tool proxy, Camera and MapView, in that
  order (0x1801d6b40: MapView and Camera from 0x18017a680, then session+0x140, each put in front). So the tool is still a
  target behind a hovered manipulator [D 2026-12-23]: a press begins the manipulator's Drag as the one drag command and the
  tool's plain command (Select), which a drag drops. A click on a gizmo then runs SelectObjectsAtPoint 0x18016fd50, whose
  first hit is the gizmo, so nothing changes. Port: `viewportChain()` in `features/commands/bind.ts`.
- `CQMapView::vf6` (0x18022b2b0, the cursor): the active manipulator's `vf12` cursor wins; only without one does
  the active tool's slot 51 GetCursor run.

So the role is settled: **one shared instance per manipulator type, attached on hover to whichever helper asks
for that type**, which then owns the cursor and the view bindings until another helper is hovered or the helper
is removed. Parity: helpers do not own manipulators; there is at most one live manipulator per session.

### Session vtable (0x181df85a8)

| slot | addr | name | tag |
|---|---|---|---|
| 0 | 0x180132d60 | scalar deleting dtor | D |
| 3 | 0x1801332a0 | InitNew(name) | D |
| 6 | 0x180133ca0 | OpenFile(path, errString) | D |
| 7 | 0x180148a40 | Reload (deactivate, reload, reactivate) | D body / I name |
| 10 | 0x18013ed90 | SetFileName(path) | I |
| 11 | 0x180148b10 | IsModified (doc 0x180886840) | I |
| 12 | 0x180148b30 | OnDocumentReady(bool) (doc 0x180891190) | I |
| 13 | 0x180148ad0 | GetFileName (doc+0x6b0) | D |
| 16 | 0x180148b50 | HasUnsavedChanges (doc 0x180887800) | I |
| 18 | 0x180148bb0 | SaveAs(old, new, bAuto, …) | I |
| 20 / 21 | 0x18149aa70 / 0x18149b430 | CBaseEditorSession defaults | — |
| 24 | 0x180134930 | QueryClose (save prompt, QMessageBox) | I |
| 26 | 0x18013ed10 | GetFileNameString | D |

Per-frame work: `Think` (0x180149490) runs for every session, `FrameUpdate` (0x180137d10) only for the active one.

**What a session owns:** the document (CMapDocSession/CMapDoc, which holds the selection and the undo histories); the tool manager; the view manager (the views and their cameras); the keyboard bind proxy; and the asset/resource listeners. The app owns the main window, the session list and the app-level bind proxy.


---

## 3. Tool manager (CToolManager)

Static analysis only. Each claim is tagged **[decompiled]** (I read the decompile or disassembly of that exact code) or **[inferred]** (worked out from call context or override patterns).

### Ownership and construction

- `CHammerEditorSession+0x120` holds the `CToolManager*` **[decompiled]**. `0x1801354e0` (session map init) allocates 0x178 bytes inline, stores the pointer at `session+0x120`, then calls `CToolManager::CreateTools(mgr, session)`.
- The manager has no RTTI of its own. At `+0x00` it carries the vtable `CToolEventMapRegistrationHelper<CToolManager>` (0x181e37308). The manager's tool event handlers (for example `OnSelectionModeChanged`) are registered through that helper **[decompiled ctor / inferred role]**.
- `CMapViewMgr` (`session+0x130`) keeps a copy of the manager pointer at `+0x18`. CMapView reaches the manager through `this+0x50`, which is `+0x48` in its IBindTarget subobject **[decompiled]**.

### CToolManager layout

| off | type | field | evidence |
|---|---|---|---|
| +0x00 | vtbl | `CToolEventMapRegistrationHelper<CToolManager>` | ctor 0x180135b6d [decompiled] |
| +0x30 | int | tool count (CUtlVector) | CreateTools/DestroyTools [decompiled] |
| +0x38 | CBaseTool** | tools, indexed by tool id | every dispatch site `tools[+0x60]` [decompiled] |
| +0x48 | CHammerEditorSession* | owning session | RegisterTool passes it to `tool->Init` [decompiled] |
| +0x50 | CToolManagerUndoableState (embedded, 0x20 bytes) | undo snapshot of the active tool | ctor stores the vtbl 0x181e37318 at +0x50 and `this` at +0x58 [decompiled] |
| +0x58 | CToolManager* | `state.m_pMgr`, a back-pointer to the manager | [decompiled] |
| +0x60 | int | **active tool id** (-1 = none) | SetActiveTool [decompiled] |
| +0x64 | int | **manipulation mode** (sub-mode), sent with EventManipulationModeChange_t | 0x18033a660 [decompiled] |
| +0x68 | int | previous / return tool id (used by temporary tools) | CmdCb4_ToolPivotPicker [decompiled] |
| +0x6c | int | previous manipulation mode | [decompiled] |
| +0x70 | bool | re-entrancy guard while switching tools | SetActiveTool [decompiled] |
| +0x78 | QCursor[32] | tool cursors | ctor loop of 0x20 QCursor() calls; LoadCursors uses `selection_tool_base*.png` [decompiled] |

The fields at +0x60..+0x6c are the payload of the embedded `CToolManagerUndoableState`: `{vtbl, mgr, tool, mode, prevTool, prevMode}`. So an undo snapshot of tool state is just a copy of these four ints **[decompiled]**.

### Tool id table (from CreateTools 0x180337900) [decompiled]

At each `RegisterTool(mgr, tool, id)` call I read the tool's ctor or vtable lea and the immediate passed in `r8d`.

| id | class | id | class |
|---|---|---|---|
| 0 | CToolSelection | 18 | CToolEdgeArc |
| 1 | CToolPolyFaceSelection | 19 | CToolBridge |
| 2 | CToolPolyEdgeSelection | 20 | CToolBevel |
| 3 | CToolPolyVertexSelection | 21 | CToolFaceBevel |
| 5 | CToolBlock | 22 | CToolNavMeshPolyclip |
| 6 | CToolEntity | 23 | CToolNavPlaceWalkable |
| 8 | CToolClipper | 24 | CToolPivotPicker |
| 9 | CToolTextureProjection | 25 | CToolDotaTileEditor |
| 10 | CToolPickEntity | 26 | CToolPolygon |
| 11 | CToolPainting | 27 | CToolFastTexture |
| 12 | CToolWorkPlane | 28 | CToolPhysics |
| 13 | CToolMeshDisplacement | 29 | CToolPath |
| 14 | CToolAssetSpray | 30 | CToolVertexNormalPaint |
| 16 | CToolMirror | 31 | CToolTerrain |
| 17 | CToolEdgeCut | 32 | CToolStaticOverlay |
| | | 33 | CToolThicken |
| | | 34 | CToolMeshProjection |
| | | 35 | CToolLocator |

- Ids 4, 7 and 15 are unused. Ids at or above 0x24 (36) are not deleted by DestroyTools **[decompiled]**.
- For ids 11, 13, 25, 27 and 32 the class comes from the ctor's registration helper or state class, not from a vtable lea **[inferred]**.
- **Selection-family tools** are {0,1,2,3,22}. SetActiveTool and `CToolManagerUndoableState::CopyFrom` special-case these ids: they re-derive the tool from the current selection mode **[decompiled]**.
- **Selection mode → tool id** table at `0x181e37980`, an int[8]: `{0,0,0,3,2,1,22,25}` **[decompiled data]**. The selection mode comes from `selModeObj+0x10`, read by `0x180089690`, where `selModeObj = session+0x138 → +0x130`.

### Functions

| address | name | what | evidence |
|---|---|---|---|
| 0x180337900 | CToolManager::CreateTools | loads cursors, clears tools, sets active/prev to -1, creates and registers the 33 tools | [decompiled] |
| 0x18033a8d0 | CToolManager::LoadCursors | builds the QCursors from `game:tools/images/hammer/selection_tool_base*.png` | strings [decompiled] |
| 0x18033a5b0 | CToolManager::RegisterTool(tool,id) | `tool->Init(session)` (slot 9); `tool+0x20 = id`; `tools[id] = tool` | [decompiled] |
| 0x18033a0f0 | CToolManager::DestroyTools | for each tool: `Shutdown(session)` (slot 10), then if id<36 the deleting dtor; clears session | [decompiled] |
| 0x18033a210 | CToolManager::SetActiveTool(id, mode, bForce, bClearPrev) | the core switch (flow below) | [decompiled] |
| 0x18033a660 | CToolManager::SetManipulationMode(mode) | sets +0x64, calls `tool->OnManipulationModeChanged(old)` (slot 32), fires EventManipulationModeChange_t | [decompiled] |
| 0x18033a510 | CToolManager::PushSelectionToolForMode(mode) | stores current tool and mode as previous, then switches to the selection-mode tool with the given manipulation mode | [decompiled] |
| 0x18033a600 | CToolManager::ActivateSelectionTool | `SetActiveTool(modeTable[selMode], 0, bForce=0, bClearPrev=1)` | [decompiled] |
| 0x18033a700 | CToolManager::OnSelectionModeChanged(evt) | if the event's doc is ours and the mapped tool differs, SetActiveTool; then `tool->OnSelectionModeChanged(newMode)` (slot 33) | [decompiled] |
| 0x18033a7d0 | CToolManager::ForwardToActiveTool_vf35 | tail-calls the active tool's slot 35 (0x118) | [decompiled; purpose inferred] |
| 0x18033a800 | CToolManager::FireActiveToolChange | builds `{mgr, toolId}` and dispatches it to `session+0xb8`, then to `(session+0xb0)+8`, unless `session+0x100 > 0` | [decompiled] |
| 0x18033b8e0 | DispatchEvent<EventActiveToolChange_t> | event-dispatch template that references the "EventActiveToolChange_t" string | strwho [decompiled] |
| 0x18033ba70 | DispatchEvent<EventManipulationModeChange_t> | the same dispatch for `{mgr, oldMode, newMode}` | string [decompiled] |
| 0x180137fb0 | CHammerEditorSession::CmdCb6_ToolEntity_etc | `SetActiveTool(boundArg, curMode, 0, bClearPrev=1)`. It is the shared handler (binding slot 0x1c0) for ToolEntity, ToolBlock, ToolClipper, ToolPath and the rest; the tool id is the bound argument | [decompiled] |
| 0x180138410 | CHammerEditorSession::CmdCb4_ToolPivotPicker | temporary tool: `prev->vf26()`, `prev = current`, then `SetActiveTool(24, mode, 0, 0)`; sets `session+0x188 = 1` | [decompiled] |

### SetActiveTool flow (0x18033a210) [decompiled]

```
mgr.busy(+0x70)=1
if id == active:
    if active in {0,1,2,3,22} and mode != curMode:
        curMode=mode; tool->OnManipulationModeChanged(old) [slot32]; fire EventManipulationModeChange_t
    tool->OnReselected() [slot25]; busy=0; return
old = tools[active]
if old && !bForce && !old->CanDeactivate() [slot13]: return
new = tools[id]
if !bForce && !new->CanActivate() [slot12]: FireActiveToolChange(active); return     // veto -> re-announce old
new->PreActivate(bForce) [slot22]; old->Deactivate(bForce) [slot24]
active=id; session->bindProxy(+0x140).SetTarget(new)     // keyboard bind target follows the tool
CBaseTool::DeactivateCommon(old)   (0x1800cf720: old->vf23, invalidate views, clear +0x98 manipulators, +0x94=0, renderable(+0x28).Enable(0))
new+0x3c |= 0x10; renderable(new+0x28).Enable(1); new->Invalidate() [slot47]; new->Activate() [slot21]
if new.session: viewMgr->Invalidate(0)
new+0x94 = 1 (m_bActive); FireEvent EventActiveToolChange_t
SetManipulationMode(id in selection family ? mode : -1)
viewMgr->Invalidate(0x10)
if bClearPrev and prev != active: tools[prev]->vf26(); prev=-1,-1
busy=0
```

Parity notes:
- Switching tools moves the keyboard bind target, so tool-context keybindings change with the tool.
- Non-selection tools force the manipulation mode to -1.
- Pressing a tool's key while it is already active does not switch away from it. It calls `OnReselected` instead.

## 3b. CBaseTool vtable (0x181ddf8c8, 59 slots)

Object layout: `+0x00` IBindTarget vtbl, `+0x10` IToolRenderCallbacks vtbl (0x181ddfaa8, 6 slots), `+0x18` IHitTestable-like vtbl (0x181ddf880, 8 slots).

Base slot bodies:
- `0x180070df0` is a void `ret` (nullsub).
- `0x180070e00` and `0x18009db60` return 0/false.
- `0x180089680` returns true.
- `0x1800969c0` returns `this`.

| slot | off | base impl | name | evidence |
|---|---|---|---|---|
| 0 | 0x00 | 0x1800b0d90 (ctor body is folded here) | scalar deleting dtor | DestroyTools calls `[vtbl+0](1)` [decompiled] |
| 1-3 | 0x08-0x18 | nullsub | IBindTarget hooks | IBindTarget vtbl 0x181a23520 [decompiled] |
| 4 | 0x20 | ret 0 | IBindTarget slot 4 (overridden by CToolSelection) | [inferred] |
| 5 | 0x28 | ret 0 | IBindTarget::GetBindTargetDescriptor (each tool returns its static descriptor) | Locator/PivotPicker vf5 are static-init getters [decompiled] |
| 6,7 | 0x30,0x38 | return this | IBindTarget::GetObject / GetBindTargetBase | [decompiled] |
| 8 | 0x40 | 0x181306400 | IBindTarget::GetBindTargetId (lazy registration into +8) | [decompiled] |
| 9 | 0x48 | 0x1800cf650 | Init(session): `+0xf0 = session`, `+0x94 = 0` | RegisterTool [decompiled] |
| 10 | 0x50 | 0x1800cf6e0 | Shutdown(session): renderable(+0x28) cleanup | DestroyTools [decompiled] |
| 11 | 0x58 | ret false | HitTestToolTargets(ctx) -> bool | only CToolSelection overrides (0x1803a86a0): it takes the document's current selection set (`session+0x138 -> +0x130`, 0x18089dc30, vf 0x70 enumerate), keeps the CMapMeshLocator entries, de-duplicates their parent meshes (0x180b28b80 = parent's vf39 GetMapMesh, hash set), runs each mesh's IHitTestable (node+0xd8) slot 0 with ctx (CMapMeshBase 0x1808edf40: bounds grown by 1 unit, ray/box test 0x18142a010, then the mesh hit test 0x18142ab90) and returns true if it hit-tested any. So the selection tool can pick the meshes its selected mesh locators sit on. [D body; no caller found by the active-tool and tools[k] scans] |
| 12 | 0x60 | ret true | CanActivate | SetActiveTool veto [decompiled] |
| 13 | 0x68 | ret true | CanDeactivate | [decompiled] |
| 14 | 0x70 | nullsub | CreateToolPropertiesPanel(QWidget* parent) | Block/WorkPlane build a QVBoxLayout, QGroupBox "Workplane Tool" [decompiled] |
| 15 | 0x78 | nullsub | DestroyToolPropertiesPanel(QWidget* parent) | setParent(0)/hide [decompiled] |
| 16 | 0x80 | ret 0 | IsCreating / HasPendingObject (Block/Clipper/Entity return `+0x140`) | [inferred] |
| 17 | 0x88 | `+0x95` | IsSelectionEmpty | CToolSelection forwards to selection set [inferred] |
| 18 | 0x90 | 0x1800b0d50 | ClearSelection (base: Invalidate, `+0x95 = 1`) | CBaseSelectionTool pushes undo "Clear Selection" [decompiled] |
| 19 | 0x98 | nullsub | (unused hook) | not overridden by any of the 39 CBaseTool-derived classes (cross-class matrix); no resolved caller [D bytes] |
| 20 | 0xa0 | nullsub | GetStatusText(CUtlString*) | statusbar fn 0x1801f4f30 [decompiled] |
| 21 | 0xa8 | nullsub | Activate | SetActiveTool [decompiled] |
| 22 | 0xb0 | nullsub | PreActivate(bool bForce) | [decompiled] |
| 23 | 0xb8 | nullsub | EndCurrentOperation / Cancel (first call of DeactivateCommon) | [decompiled call; name inferred] |
| 24 | 0xc0 | nullsub | Deactivate(bool bForce) | [decompiled] |
| 25 | 0xc8 | nullsub | OnReselected (same tool chosen again) | [decompiled] |
| 26 | 0xd0 | nullsub | OnReleasedAsReturnTool (called on the stored previous tool) | [decompiled call; name inferred] |
| 27 | 0xd8 | nullsub | OnUndoRedo | Undo/Redo post handler 0x18013eec0 [decompiled] |
| 28 | 0xe0 | nullsub | (unused hook) | not overridden by any tool class; no resolved caller [D bytes] |
| 29 | 0xe8 | nullsub | OnFrame / Think | session frame 0x180137d10 [decompiled] |
| 30 | 0xf0 | `+0x90 = edx` | SetToolFlags/Mode(int) | [decompiled body; name inferred] |
| 31 | 0xf8 | `return +0x90` | GetToolFlags/Mode | [decompiled body] |
| 32 | 0x100 | nullsub | OnManipulationModeChanged(int oldMode) | SetManipulationMode [decompiled] |
| 33 | 0x108 | nullsub | OnSelectionModeChanged(int newMode) | 0x18033a700 [decompiled] |
| 34 | 0x110 | nullsub | FinishCurrentOperation (commit the pending edit) | 11 overrides, all the tool's own finish/apply path: CToolBevel/Bridge/FaceBevel/Thicken `Cmd_Finish` (0x1802cf2e0, then SetActiveTool), CToolEdgeArc `Cmd_Finish` (0x18030ffe0), CToolEdgeCut 0x1803163b0, CToolFastTexture `Cmd_Finish` (0x18032fba0, undo "Fast Texture"), CToolClipper/Mirror/TextureProjection `apply(1)` (0x1802e0ed0, 0x180340c50, 0x1803bc3d0), CToolPolygon `apply(0)`, CToolBlock 0x1802d60b0 (tests its own vf17 first), CToolPath clears +0x3b8, CToolMeshProjection drop-tool [D overrides]. Caller [D 2026-12-11; was I]: only CMapDocSession vf3 0x180163590, from 0x180887990, from the edit scope stack apply 0x180931ee0 when entries drop, also from Undo / Redo through CEditScopeStack vf1 CopyFrom 0x180932950 (POLYGON_TOOL.md port notes; port `features/tools/finish-operation.ts`, all 11 overrides registered, `features/edit/undo-redo.ts`; [D 2026-12-11] was stand-in: 3 of 11 registered) |
| 35 | 0x118 | nullsub | (forwarded by 0x18033a7d0) | |
| 36 | 0x120 | ret false | (unused query) | not overridden by any tool class [D bytes] |
| 37 | 0x128 | ret false | WantsSelectionStencil (draw the selection outline) | CMapView render 0x180173d60 "selection_stencil" [decompiled] |
| 38 | 0x130 | ret false | GetSelectionOutlineColor(Color*) → bool | same function [decompiled] |
| 39 | 0x138 | ret false | IsInModalOperation (CHammerApp::vf20 returns `!tool->vf39()`) | [decompiled call; name inferred] |
| 40-43 | 0x140-0x158 | ret 0 | creation-tool queries (overridden by Block and Entity alike) | [inferred] |
| 44 | 0x160 | nullsub | OnMouseMove(view, pos, hitResults) | CMapView 0x180178f90 [decompiled] |
| 45 | 0x168 | nullsub | OnMouseEnterView | [decompiled] |
| 46 | 0x170 | nullsub | OnMouseLeaveView(view, pos) | [decompiled] |
| 47 | 0x178 | 0x1800baee0 | Invalidate (marks renderable +0x28 dirty: `0x1814204f0(r,0,0xff,1)`) | [decompiled body] |
| 48 | 0x180 | nullsub | OnViewCameraUpdate (gizmo tools: `vf58()->vf7`) | IBindableCameraScene vf2 0x180172960 [decompiled call; name inferred] |
| 49 | 0x188 | nullsub | RefreshGizmoTransform | CBaseMeshSelectionTool and the three poly-selection tools: 0x1800b2310 = `0x1800b6020(this, 0)` (rebuilds the gizmo frame from the sub-object selection, 794 bytes); CToolSelection 0x1803a8e70: `gizmo = vf58(); 0x1803a9f80(this, gizmo->vf4())` [D bodies; name I] |
| 50 | 0x190 | nullsub | (unused hook) | not overridden by any tool class [D bytes] |
| 51 | 0x198 | ret 0 | GetCursor() → QCursor* | 0x18022b2b0 setCursor [decompiled] |
| 52 | 0x1a0 | nullsub | ShowContextMenu(view) | CMapView::Cmd_ShowContextMenu [decompiled] |
| 53 | 0x1a8 | nullsub | BuildContextMenu(hit, menu) | CToolDotaTileEditor 0x1802f7750 appends the command item "Show Tile In Set" to the menu list (0x1800f9be0); CToolSelection 0x18039caf0 (13.9 KB) and the poly face/edge/vertex selection tools take the same (hit, menu) pair [D overrides; that slot 52 ShowContextMenu is the caller is I] |
| 54 | 0x1b0 | 0x1800cf930 | GetEffectiveSelectThrough (a global option XOR a held-modifier check) | [inferred] |
| 55 | 0x1b8 | → slot 54 | wrapper of 54 | [decompiled] |
| 56 | 0x1c0 | nullsub | SetGizmoEnabled(bool) | CGizmoBasedTool 0x1800babe0: `+0x110 = b`; if the tool is the manager's active one (`session+0x120 -> +0x60 == this+0x20`) and active (+0x94), `gizmo(+0x108)->vf42(b)`; CToolBlock 0x1802d7200, CToolSelection 0x1803aa2b0 the same on their gizmos [D] |
| 57 | 0x1c8 | ret 0 | GetGizmoManipulator | returns the tool's CGizmoManipulator: CGizmoBasedTool +0x108 (0x1800ba760), CToolBlock +0x170, CToolPath +0x4e0, CToolPhysics +0x520, CToolSelection +0x3d0 [D] |
| 58 | 0x1d0 | ret 0 | GetGizmo / GetManipulator | CGizmoBasedTool::vf48 [decompiled] |

All 59 slots now have a row. Slots 19, 28, 36 and 50 are stubs that none of the 39 tool classes override (matrix over every RTTI class deriving from CBaseTool), so a port can leave them out. CToolSelection (62 slots) and CToolBlock (63 slots) append class-specific slots after 58.

CBaseTool fields **[decompiled unless noted]**:

| off | field |
|---|---|
| +0x20 | tool id |
| +0x28 | renderable / hit-test registration object (`Enable(bool)` at 0x181420990) |
| +0x3c | flags (bit 0x10 set on activate) |
| +0x90 | int (slots 30/31) |
| +0x94 | m_bActive |
| +0x95 | selection-cleared flag |
| +0x98 | manipulator / gizmo set (cleared on deactivate) |
| +0xf0 | CHammerEditorSession* |

### IToolRenderCallbacks (0x18175a358, 6 slots)

| slot | name | evidence |
|---|---|---|
| 0 | PrepareRender / ClearRenderLists(list) (default resets an array of 0xa0-byte entries) | [decompiled body] |
| 1 | PrepareForView(ctx) (a per-view-pass hook before Render) | the only tool override, CToolBlock 0x1802d4eb0: when `ctx+0x40` (view type) is 5 it forwards ctx to the pending block node (handle +0x1b8) through that node's own IToolRenderCallbacks (node+0xd0) slot 1. Map nodes use the slot too: CMapMeshBase 0x1808eda30 sets +0x391c = max(0x1808faf10(), 0). [D bodies; the render-loop caller was not found, so the name is I] |
| 2 | **Render(CToolRenderContext*)** | CLightOverlapRenderable::vf2 holds the `Render@CLightOverlapRenderable` lambdas (RTTI); the CBaseTool impl 0x1800cf7a0 renders the manipulator set at +0x98; CToolLocator::vf2 reads `ctx+0x40` (view type, 4 = skip) [decompiled] |
| 3-5 | nullsub hooks | |

The IHitTestable-like subobject at +0x18 (0x181ddf880, 8 slots) has these defaults: slot 0 forwards to renderable(+0x28) `0x181420b90`; the rest return 0/false. No tool overrides them, except CToolSelection and CToolBlock at slot 0 **[decompiled defaults]**.

### Input path summary

- Mouse button and key actions reach tools as bind-target commands. CBaseTool is an IBindTarget, and SetActiveTool repoints the session's CBindTargetProxy (`session+0x140`) at the active tool **[decompiled]**.
- Mouse motion arrives through `CMapView 0x180178f90`, which runs a hit test (`view->vf13`, 0xd0-byte results) and calls `tool->OnMouseMove(view, pos, hits)` **[decompiled]**.

## 6. Undo / redo framework

### Classes

- **IUndoable**: interface only, no RTTI.
- **CBaseUndoable** (0x181778f98, 13 slots).
- Subclasses: CToolManagerUndoableState, CSelectionSetUndoState, CDataBlockUndoable, CToolDotaTileEditorUndoableState. CUndoablePolygonData (12 slots) derives IUndoable directly.
- **CUndoHistory** (0x181a5b450, 4 slots, 0x4b0 bytes) is the undo stack / manager.
- **CMapDocHistory** (0x181766e00) derives CUndoHistory and chains a fallback history at `+0x4b0`.
- The datamodel-side classes are IUndoElement and CUndoElement (0x1816c45f8, 9 slots) with their Create/Destroy/AttributeAddRemove subclasses. This is the separate DmElement undo path. Hammer switches it off in `CHammerApp::AppInit` (`g_pDataModel->SetUndoEnabled(false)` at 0x180126515) and records map edits only as IUndoable node snapshots (clone + `CopyFrom`); see DOCUMENT §7a for the CDataModel undo slots and the node IUndoable subobject.

### IUndoable / CBaseUndoable slot map

| slot | off | CBaseUndoable | name | evidence |
|---|---|---|---|---|
| 0 | 0x00 | pure | Clone() → IUndoable* | CToolManagerUndoableState::vf0 allocates 0x20 bytes then calls CopyFrom; history entries call `vf0` to snapshot [decompiled] |
| 1 | 0x08 | pure | CopyFrom/Restore(const IUndoable* src) | apply-entry calls `live->vf1(clone)`; ToolMgr state restores via SetActiveTool(force) [decompiled] |
| 2 | 0x10 | 0x1800d28b0 | DeleteThis (→ slot 12 with 1) | [decompiled] |
| 3 | 0x18 | nullsub | AddRef (called when an entry stores the object) | entry ctor 0x18152a0e0 [decompiled call; name inferred] |
| 4 | 0x20 | nullsub | Release (CDataBlockUndoable deletes itself unless it is held by history) | [decompiled] |
| 5 | 0x28 | nullsub | SetHeldByUndoHistory(bool) (CDataBlock `+8 = b`) | [decompiled] |
| 6 | 0x30 | nullsub | OnUndoApplied (called per type-0 entry after the restore) | CUndoHistory::vf2 [decompiled] |
| 7 | 0x38 | ret true | ShouldRecord / IsValid (gates recording) | 0x18152ab90 [decompiled] |
| 8 | 0x40 | ret 0 | GetParent/Owner (saved in the entry; restored through slot 9 if it changed) | [decompiled] |
| 9 | 0x48 | nullsub | SetParent(owner) | [decompiled] |
| 10 | 0x50 | ret -1 | GetIndexInParent | [decompiled] |
| 11 | 0x58 | nullsub | OnNotRecorded / MarkDirty (CDataBlock: `node+0x498 = 1`; the doc refreshes) | CMapDocHistory::vf1 calls it when recording is off [decompiled] |
| 12 | 0x60 | 0x1800d0740 | scalar deleting dtor | [decompiled] |

CToolManagerUndoableState layout: `+8 CToolManager*`, `+0x10 tool`, `+0x14 manipulation mode`, `+0x18 prev tool`, `+0x1c prev mode` **[decompiled]**.

`CopyFrom` (0x18033ae80) recomputes the tool from the selection mode for selection-family ids, then calls `SetActiveTool(tool, mode, bForce=1, bClearPrev=1)` **[decompiled]**.

### CUndoHistory layout [decompiled from ctor 0x18152a1f0 and its uses]

| off | field |
|---|---|
| +0x08/+0x10 | CUtlVector<UndoGroup*> (the top group is the last element) |
| +0x70 | max depth: the ctor's argument, clamped to 1..10000 (maps use 100; the global default uses 50) |
| +0x78 | listener: object with vf0 OnRemoved(obj) and vf1 OnAdded(obj, parent, idx) |
| +0x80 | CUndoHistory* opposite (the paired redo/undo history) |
| +0x88 | bool: clear the opposite history when a new group opens (true on the undo side) |
| +0x8c | int state: 0 = recording allowed, 1 = applying an undo; the type passed to the ctor (the global default uses 2, which means never record) |
| +0x90 | bool enabled (SetEnabled 0x18152b750; disabling deletes every stored group) |
| +0x91 | re-entrancy guard |
| +0x94 | open-group nesting depth |

Undo entry (0x50 bytes) **[decompiled]**:

| off | field |
|---|---|
| +4 | type: 0 = state change, 1 = object removed, 2 = object created [D 2026-12-23, 0x18152bb50: undoing 1 gives the object its parent and index back, undoing 2 calls SetParent(0)] |
| +8 | type 0: live object |
| +0x10 | type 0: clone |
| +0x18 | type 0: saved parent |
| +0x20 | type 0: index |
| +0x28/+0x30/+0x38 | type 1: object / parent / index |
| +0x40 | type 2: object |
| +0x48 | applied flag |

The undo group is 0xc0 bytes: an entries vector at +8/+0x10, `+0x18` owning history, the description at `+0xa8`, and flags `+0xa4/+0xa5`.

### Functions

| address | name | what | evidence |
|---|---|---|---|
| 0x18152a1f0 | CUndoHistory::CUndoHistory(type, maxDepth) | ctor | [decompiled] |
| 0x18152a630 | CUndoHistory::vf0 (scalar deleting dtor, size 0x4b0) | | [decompiled] |
| 0x18152ace0 | CUndoHistory::vf1 (named RecordCreated; it records a removal) | appends a type-1 entry (object, parent, index) to the top group | [decompiled] |
| 0x18152bca0 | CUndoHistory::vf2 PopAndApply (Undo, or Redo when called on the redo history) | pops the top group; opens a same-named group in the opposite history; applies the entries in reverse; calls slot 6 on each; frees the group; notifies | [decompiled] |
| 0x18152ab60 | CUndoHistory::vf3 CanUndo | there is a top group and the history is enabled | [decompiled] |
| 0x18152ab30 | CUndoHistory::IsRecording | `g_bUndoEnabled && state == 0 && enabled` | [decompiled] |
| 0x18152ab90 | CUndoHistory::RecordState(IUndoable*) | type-0 snapshot; opens an anonymous group if none is open; skips duplicates (0x18152b8b0) | [decompiled] |
| 0x18152aed0 | CUndoHistory (named RecordRemoved; it records a creation) | type-2 entry (0x18086e270 after a node is added; also when a type-1 entry is undone) | [decompiled, 2026-12-23] |
| 0x18152b0b0 | CUndoHistory::OpenGroup(desc, bReplay, descPtr) | clears the opposite history on a new user action; merges same-description groups | [decompiled header] |
| 0x18152b060 | CUndoHistory::BeginGroupIfIdle(desc) | opens a group only at depth 0 | [decompiled] |
| 0x18152b520 | CUndoHistory::NotifyListeners(int kind) | kind 0 = before undo, 1 = after undo, 2 = group opened | [inferred] |
| 0x18152b750 | CUndoHistory::SetEnabled(bool) | disabling destroys every stored group | [decompiled] |
| 0x18152b8a0 | CUndoHistory::SetOpposite(bClearOnNew, other) | | [decompiled call] |
| 0x18152a0e0 | UndoEntry::UndoEntry(type, IUndoable*) | | [decompiled] |
| 0x18152bb40 | UndoEntry::Apply(oppositeHistory) | records the inverse into the opposite history, then restores | [decompiled] |
| 0x18152a670 | UndoGroup::AddEntry | | [inferred] |
| 0x18086dca0 | GetActiveUndoHistory() | returns `g_pActiveUndoHistory` (0x1824cc978), or the global default `g_DefaultMapDocHistory` (0x1824cc4c0); 1171 call sites | [decompiled] |
| 0x180052c40 | static init of g_DefaultMapDocHistory | `CUndoHistory(2, 50)`, then the vtbl is replaced with CMapDocHistory | [decompiled] |
| 0x18086e4f0 | UndoRecordStateWithDesc(history, IUndoable*, desc, …) | if recording: open a group if idle, then RecordState(obj). Used by CBaseSelectionTool::ClearSelection with "Clear Selection" | [decompiled] |
| 0x18086e0a0 | CMapDocHistory::vf1 RecordCreated | only for map nodes whose owning world's +0x240/+0x248 is this history; else calls slot 11 | [decompiled] |
| 0x18086e600 | CMapDocHistory::vf2 PopAndApply | if this history is empty, defers to the chained +0x4b0 history; otherwise applies here and possibly in the active history's partner | [decompiled] |
| 0x18086dcc0 | CMapDocHistory::vf3 CanUndo | own stack, or the chained history | [decompiled] |
| 0x1808922c0 | CMapDoc::DoUndoRedo(bool bUndo) | bumps the busy counters (+0x684, +0xb14); `world = activePrefab(+0x98) or +0x80`; `(bUndo ? world+0x240 : world+0x248)->PopAndApply()`; post-update; fires EventUndoRedo_t (via 0x180870df0) | [decompiled] |
| 0x180891bc0 | CMapDoc::SetUndoDisabled(bool) | for every prefab node and the root world: `SetEnabled` on histories +0x240 and +0x248 | [decompiled] |
| 0x18013eec0 | CHammerEditorSession::CmdCb6_Undo_etc (Undo/Redo handler, binding slot 0x1c0) | `doc->DoUndoRedo(arg)`; `tools[0]->Invalidate`; `active->OnUndoRedo` (27); `active->Invalidate` (47); `viewMgr->Invalidate(1)` | [decompiled] |
| 0x1801235a0 | CHammerApp::Cmd_ToggleDisableUndoRedo | toggles `app+0x2c0`, then `CMapDoc::SetUndoDisabled(activeSession.doc, flag)` | [decompiled] |
| 0x18033adf0 | CToolManagerUndoableState::Clone | | [decompiled] |
| 0x18033ae80 | CToolManagerUndoableState::CopyFrom | | [decompiled] |
| 0x180b4cac0 / 0x180b4c970 | CDataBlockUndoable::Clone / CopyFrom | | [decompiled] |
| 0x180b4cba0 / 0x180b4cb90 / 0x180b4cb50 | CDataBlockUndoable::Release / SetHeldByUndoHistory / OnNotRecorded | | [decompiled] |

### CMapDoc interfaces [decompiled bodies, names inferred]

- `IUndoDoc` (CMapDoc+8, 0x1817671c8):
  - vf0 (0x180892570) dynamic-casts its argument to a map node and calls `0x18088efa0(node, 0x10)`. This is a node-changed / dirty notification.
  - vf1 (0x1808924c0) does the same cast, then calls `0x1808794c0(node, parent)`. This is node re-parented / added.
  - vf2 (0x180892550) is `RecordState(obj)` into `doc+0x118`'s history.
- `IUndoListener` (CMapDoc+0x10, 0x1817671e8): vf0 (0x18088a680) is OnUndoEvent(kind): 0 = before, 1 = after. It runs the selection save/restore.

### Undo call flow

```
key Ctrl+Z -> binding HammerEditorSession/Undo (slot 0x1c0, bound arg)
 -> 0x18013eec0 -> CMapDoc::DoUndoRedo(bUndo)
    -> world->undoHistory(+0x240).PopAndApply()   [CMapDocHistory::vf2 -> CUndoHistory::vf2]
       NotifyListeners(0); OpenGroup(opposite=redo, same desc, replay)
       for entry in reversed(group): entry.Apply(redo)  -> redo.RecordState(live); live->CopyFrom(clone); clone->Release/Delete
       for entry: live->OnUndoApplied(); free group; NotifyListeners(1)
    -> EventUndoRedo_t
 -> tools refresh, views invalidate
```

Recording a change follows the pattern `UndoRecordStateWithDesc(GetActiveUndoHistory(), obj, "Desc")`. It runs **before** the mutation: the history clones the object's current state.

Parity-critical behaviours:
- Maximum depth is 100 groups per map world (50 for the global default).
- Opening a new user group clears the redo stack.
- Groups with the same description merge.
- Disabling undo destroys the stored history.
- Tool-manager state is undoable, so undo restores the active tool and manipulation mode, with force=1.

---

## 4. Views, cameras and picking

Tags: **[D]** = read in a decompile or disassembly; **[I]** = inferred from context.

### Object graph

```
CHammerEditorSession (0x268)
  +0x130 CMapViewMgr*            views live here (AppRunFrame and paintEvent go through it)  [D]
  +0x138 -> +0x10 CMapDoc        doc+0x88 = map world/scene for picking; doc+0xda8 = work plane  [D]
CMapViewMgr
  +0x20  CHammerEditorSession*   [D]  (view->+0x58->+0x20)
  +0x38  hot CMapView*           set and cleared by CMapView IBindTarget slots 2/3  [D]
  +0x40/+0x48 CUtlVector<CMapView*>, +0x58/+0x60 CUtlVector<CMapView*>  [D]
  +0x90  tag-visualisation block ('tagvis' property)  [D]
CQMapView (QWidget, IMapViewWindow at +0x30)
  +0x40  CMapView*   [D]
CMapView (0x1ac0)
  +0x00 IToolRenderableViewHost vtbl, +0x08 IBindTarget (CBindTargetProxy-style), +0x18 IBindableCameraScene, +0x20 event listener  [D]
  +0x50 tool manager (active tool index at +0x60, tool array at +0x38, read by HitTest)  [D 2026-12-23: the ctor 0x18016d3b0 stores its 2nd argument, CMapViewMgr+0x18 (0x180182005), which AttachDocument fills with session+0x120, the CToolManager (0x180135c5f)]
  +0x58 CMapViewMgr*, +0x60 IMapViewWindow* (the CQMapView)  [D]
  +0x84 view type, +0x88 render mode, +0x8c last 3D render mode  [D]
  +0x498 CMapViewHUD*, +0x4b0 renderable set (slot 0), +0x4f8 scene-system view object  [D]
  +0x500 CBindableCamera (0xda0 bytes); +0xdb0 = camera+0x8b0 = the CToolCamera (projection, viewport w/h at +0xdec/+0xdf0)  [D]
  +0x16c0 + type*0x28  saved camera state for each view type  [D]
  +0x17b8 CMapViewDropTarget*  [D]
```

### View types (CMapView::SetViewType 0x18016e650) [D]

| +0x84 | meaning | projection | render mode (+0x88) |
|---|---|---|---|
| 0, 1, 2 | 2D axis views (top/front/side order not proven) | orthographic, default scale 0.25 (`FUN_181422890(cam,0.25,…)`) | 0 (wireframe), or the passed mode |
| 3 | 3D view | perspective; FOV option `DAT_1824c9538` clamped to [5,170] | param, else +0x8c, else 6 |
| 4 | special (uses `g_pToolService->vf 0x208` scene; no drop target) | — | -1 |
| 5 | special (no HUD, no drop target) | — | 6 |

Switching type saves the camera state of the outgoing type at +0x16c0+type*0x28 and restores the state of the incoming type. Show-grid toggles are separate for 2D (`settings+0x96`) and 3D (`settings+0x104`). Each toggle sets bit `0x1000000000000000` on the scene object and calls `g_pSceneSystem` vf 0x458.

### CMapView vtables [D slot bodies, I names]

Primary IToolRenderableViewHost, `0x181dfd638` (18 slots):

| slot | addr | name | evidence |
|---|---|---|---|
| 0, 1 | 0x18016b350 | GetRenderableSet | returns this+0x4b0 |
| 2 | 0x18016e4d0 | GetRenderFlags | `+0x88==0 ? 3 : 0x1b` |
| 3 | 0x18016b360 | IsActive? | `+0x80 != 0` |
| 4 | 0x18016b370 | IsWireframe2D | `+0x88 == 0` |
| 5, 6 | 0x18016b340 | GetToolCamera | this+0xdb0 |
| 7 | 0x18016b380 | camera op on +0xdb0 | — |
| 8 | 0x18016b390 | camera op on +0x500 | — |
| 9 | 0x18016b3a0 | GetViewportRect | {0,w,0,h} |
| 10 | 0x1801797e0 | forwards to window +0x60 vf 0x28 | — |
| 11 | 0x180171300 | camera +0xdb0 op | — |
| 12 | 0x180171310 | window vf 0x20 (point map) | — |
| 13 | 0x18016f600 | **HitTest** | below |
| 14 | 0x18016fc20 | HitTestFirst | calls slot 13 |
| 15 | 0x18016e4f0 | GetViewProperty('tagvis'/'viewopt') | tag constants |
| 16 | 0x18016e5d0 | mgr+0x148 | — |
| 17 | 0x180172630 | finds a scene object by RTTI cast | — |

IBindTarget at +8, `0x181dfd6d0`: slot 4 `0x180179a90` GetBindFlags (1 = 2D, 2 = 3D, |4 when +0xa0 is set); slot 5 `0x18016b2d0` descriptor (context "MapView", 8 commands); slots 2/3 activate/deactivate (they set mgr+0x38); slot 8 GetBindTargetId.

IBindableCameraScene at +0x18, `0x181dfd720` (default implementation `0x181a3fb08`): slot 1 refresh HUD/drop target; 2 camera moved (large); 3 propagate to all 2D views of the mgr; 4/5 point/trace queries for the camera (orbit target); 6 option bool `0x1824c9509`; 8 sensitivity pair (default 2,2); 9 multiplier (default 1.0); 10 max speed (default 1000); 11 acceleration time in ms (default 1000); 12 zoom step (default 2); 13 96.0; 14 200.0; 15 16384.0 (far Z?); 16 returns this+0x1930; 17 returns this-0x18 (the CMapView). The defaults come from the stubs at `0x18017ce00..0x18017ce50`; `CBindableCamera::RefreshSceneSettings` consumes them.

CQMapView `0x181e18220` overrides only: timerEvent (6), mouseMoveEvent (19), paintEvent (27), resizeEvent (29), drag/drop (34–37), show/hide (38/39). Mouse press, release and wheel are **not** overridden: clicks and wheel reach Hammer only through the CQInputBindManager event filter and the key-binding commands. [D]

### Render path [D]

`CQMapView::paintEvent 0x180229ce0` → `g_pSceneSystem->vf 0x250(0)` → session frame update `FUN_180137d10` (also called from `CHammerApp::AppRunFrame`) → `CMapViewMgr::PaintView 0x180183990`. PaintView takes a reentrancy flag at app+0x2b8 and calls `CMapViewMgr::RenderView 0x180184810`. RenderView creates the scene-system views "hammer %llx" (world) and "Hammer Screen Space View %p" (overlay), uses font "HammerViewportFont%i" (Courier New), adds tool layers (`FUN_180173d60`) and an "MSAA Resolve" pass. `g_pRenderDevice->vf 0x80` then presents the swap chain of the window. The HUD and drop target are IToolRenderCallbacks registered through `FUN_181420470` with the view's scene. The globals used are `g_pSceneSystem 0x182737d30` and `g_pRenderDevice 0x182737ce0`, from the ConnectInterfaces table.

### Picking path: mouse → selected object [D, except where noted]

1. Qt mouse press → `CQInputBindManager::eventFilter` → bind command (for example ToolSelection "SelectObject"). The tool's command handler then calls the view's `HitTest` (vtable slot 13). [the handler-to-view link is I]
2. `CMapView::HitTest(this, float2 px, results, flags, radius, extraTestables)`:
   - It requires session → doc (+0x138+0x10) → doc+0x88 world; otherwise it returns 0.
   - Rays: one through `px`. For radius N > 1 it adds rays at (±k,0) and (0,±k) for k = 1..N-1, so 4(N-1)+1 rays (`AddPickRay 0x18016efb0` uses camera BuildRay `FUN_181420e60`).
   - `CHitTestContext` (`0x181429db0`) holds the rays, the view and the flags.
   - When `(flags & 8) == 0`, the active tool's IHitTestable (tool+0x18, vf0) runs first. If it returns hits, those are used. Otherwise `CMapView::HitTestMapObjects 0x18016f1e0` runs.
   - Flag 0x8000 calls tool vf 0x58.
   - Otherwise the world/doc hit test runs (`FUN_18092f920(world, ctx)`).
   - Extra IHitTestables passed by the caller are tested, the context is finalised (`FUN_18142a280/170`), and the 0xd0-byte results are sorted with comparator `FUN_18017ecf0`: IHitTestable vf 0x38 (vf7) priority descending, then the class int +0x10 ascending, then the distance +0x14 ascending [D 2026-12-11; SELECTION.md §4.1].
3. The selection tool turns the top result into a selection change. That change belongs to the tool/selection area and is not traced here.

### Grid snapping [D]

| address | name | what | evidence |
|---|---|---|---|
| 0x1824c9470 | g_HammerSettings | global options object | used by every grid/snap toggle |
| 0x1808478b0 / 0x180885d20 | GetGridSize | returns settings+0x6c | 92 callers |
| 0x180847570 | GridLower | g*0.5, clamped [0.125, 512]; fires EventGridSizeChanged_t | decompile |
| 0x180847b80 | GridHigher | g*2, same clamp | decompile |
| 0x180847b20 | GetSnapFlags | `(+0x69 ? 2 : 0) \| (+0x6a ? 4 : 0)` (2 = grid, 4 = vertices) | disasm |
| 0x180924ff0 | CWorkPlane::SnapPointToGrid | `p_local = Minv·p; p_local = floor(p_local/g + 0.5)·g; p = M·p_local` (work plane holds a 3x4 to-world and a 3x4 to-local) | decompile |
| 0x1808ae600 | CSnapContext ctor | {grid, angleSnap, work plane copy, owner} | decompile |
| 0x1808af060 | CSnapContext::SnapPoint | `flags & 2` → grid snap; else vertex/other | decompile |
| 0x18090b5e0 | tool snap helper (tool+0x98) | grid = GetGridSize(), angle = `FUN_180886290()`, plane = doc+0xda8, flags = tool vf 0x1d0 | decompile |
| 0x1808aedb0 | RayNextGridCrossing | nearest grid-plane crossing along a segment | decompile |

**Vertex snapping** (flag 4 = `+0x6a`, ToggleSnapToVertices `0x18013efe0` -> `0x180889560`; addresses
build 20261112) [D]:

- Drag start: CToolSelection (`0x18039b670`, also `0x1800b24d0`, `0x180101b20`, CToolBlock vf0) calls the
  snap helper `0x18090b570(helper, mask 9, onlyIfVertex 1, doc, view)`, which collects candidates only
  while flag 4 is on, walking the world with `0x180929510` (visible nodes only, vf `0x4b0`; the selection
  is not skipped). Mask bit 1 takes CMapMesh: vf151 `0x1809a1ac0` -> `0x1808dbed0` adds the mesh data's
  per-vertex float3 position stream (12-byte stride); bit 2 (face points via `0x1808c1be0`) is not in 9.
  Bit 8 takes every CMapLocator class (shared vf151 `0x180b65f10`): one point, the node's origin (CMapPoint
  `+0xa0`). Bit 4 (entity bbox corners, flags 1 = never occluded) is not in 9. Points then go through the
  node's instance transforms (`0x180861040`). CToolPivotPicker passes mask 0xf, CToolClipper 1.
- Candidate = 0x14 bytes `{int type (bit index into the snap flags; 2 = vertex), flags, float3}`.
- Each tick, `CSnapContext::SnapPoint 0x1808af070` grid-snaps first (flag 2), then for flag 4:
  `0x18090b160` keeps candidates with depth in [0, 1] whose NDC distance to the cursor's NDC point is
  under `(R + 28)/H + (R + 28)/W`; `0x1808ae7f0` traces (`0x1809305a0`, the world's raytrace environment
  at world+0x2bd0, filtered like the views) from the near-plane point under the cursor (view vf 0x58 =
  `0x1814211f0`: NDC (x, y, 0) through the inverse view-projection, so in every view type) to each point,
  keeps flags&1 or fraction < 0 (no hit) or >= 0.99, and takes the nearest to the cursor in squared
  pixels (first wins a tie). If it is under R px it replaces the grid result: `0x1808ae6f0` = unsnapped
  point + the constraint (axis / plane) applied to (vertex - point).
- Only meshes occlude: CMapMeshBase fills its IRaytraceEnvironmentOwner slots (`0x1808f0820`,
  `0x1808f0830`); CMapEntity's are `ret 0` / empty.
- R = `VertexSnapRadius` = settings `+0x28` (DAT `0x1824c9498`), loader `0x180848e30`, default 8.0; the
  Options dialog edits it (`0x1801e4e50`).
- Snap settings on a fresh install (loader `0x180848e30`): GridSpacing +0x6c = 64, SnappingEnabled +0x68,
  GridSnappingEnabled +0x69, VertexSnappingEnabled +0x6a, RotationSnappingEnabled +0x6b all 1,
  RotationSnapAngle +0x70 = 15. The saver `0x18084c2c6` writes all of them (and VertexSnapRadius). The
  map root's `gridspacing` is read only by the v13 -> v14 upgrade (`0x180645040`).

- The translate gizmo's handles (CTranslateGizmoHelper, 20261112): ids 3-5 / 9-11 are axes
  (`0x1806b7240`), 6-8 / 12-20 planes (`0x1806b7260`, normal = the frame axis), anything else is the
  centre handle. Drag start `0x1806be5e0` gives the centre handle a plane through the pivot whose normal
  is the reverse view direction when the view camera's FOV (+0x68) is -1 (the orthographic flag that
  CMapView::SetViewType `0x18016e650` stores), else the gizmo frame's third axis (`0x1806b81e0`, the work
  plane normal). The update vf53 treats it as a plane drag (constraint type 2), so in the 3D view the
  centre handle moves over the work plane at the pivot's height, in a 2D view in the screen plane, and
  a grid or vertex snap keeps the plane's normal coordinate.

Port: `web/src/features/viewport/vertex-snap.ts`, `hooks/use-vertex-snap.ts`, `hooks/use-view-cursor.ts`,
used by `Gizmo.tsx` (translate) and `CompGizmo.tsx`; the centre handle's plane in `gizmo-snap.ts`
(`centreNormal`, `planeConstrain`); settings, VertexSnapRadius included, in
`web/src/stores/editor/snap-slice.ts` (saved through `utils/saved-settings.ts`); Options > General
"Radius to use when snapping to vertex" edits VertexSnapRadius (`web/src/features/options`, UI.md
"Hammer Options").

The ToggleSnapping/ToggleSnapToGrid/ToggleSnapToVertices/ToggleSnapRotation session commands jump to doc methods (`0x180889580/530/560/500`). Those methods flip `g_HammerSettings` booleans, so snap state is global, not per document. [D]

### CBindableCamera (`toolutils2/bindablecamera.cpp`)

| address | name | what | evidence |
|---|---|---|---|
| 0x1814a19a0 | ctor | vftable 0x181a49030; yaw/pitch sensitivity +0x14/+0x18 = 2.0; multiplier +0x20 = 1.0; CToolCamera at +0x8b0; scene iface +0xd20; +0xd90 = 256.0; loads shared_tool_key_bindings.txt | [D] |
| 0x1814a1a90 | descriptor init | context "Camera" (hash 0x4127cac3), parent "SharedToolCommands", 31 commands | [D] |
| 0x1814a4f80 | vf5 GetBindTargetDescriptor | static at 0x182763da0 | [D] |
| 0x1814a5010 | vf4 GetBindFlags | 2D (+0x918 == -1, ortho) → 9; 3D → 10, or 6 while active (a drag command runs, +0x12, or the last Think moved the camera, +0x28: 0x1814a6ebb / 0x1814a6ec8). The active test sits inside the 3D branch, so the 5 constant is dead and a 2D view never reports 4. Bits: 1 = 2D, 2 = 3D, 4 = active, 8 = not active: the descriptor 0x1814a1aa0 requires 4 for Increase / Decrease / ResetMoveSpeed, 8 for ZoomCameraIn / Out, 2 / 1 for the 3D / 2D drags (cmd+0x20). Port `viewport/views.ts` cameraBindFlags, test `camera-bind-flags.test.ts`; call < 0.01 ms (cache_zoo) | [D 2026-12-11] (was [I]: bit meaning; the port ignored +0x28 and made 2D drags active) |
| 0x1814a67d0 | Think | 3D only; dt = min(elapsed, 0.3 s); integrates movement | [D] |
| 0x1814a7250 | OnProjectionChanged | ends the 3D drag commands when the camera becomes ortho, and the 2D ones otherwise | [D] (hashes checked: MouseControlCamera3D 0xad4656 etc.) |
| 0x1814a5890 | MouseControlCamera3D phase 2 | yaw −dx·sx·m, pitch −dy·sy·m; with orbit, distance +0xd50 clamped ±1e5 | [D] |
| 0x1814a5820 | MouseControlCamera2D phase 2 | pan by (−dx/orthoScale, dy/orthoScale) | [D] |
| 0x1814a61b0 | ZoomCamera* | 3D: dolly 0.1·clamp(+0xd54, 1, 1e5)·±1·steps(+0xd80). 2D: scale by steps/10+1 | [D] |
| 0x1814a55d0 | phase 6 for all drag commands | clears active (+0x12), notifies scene | [D] |

## 5. Input / key bindings

### Loading [D]

```
CHammerApp::vf24 (init)  ─┐
Cmd_ReloadKeyBindings ────┴─(ClearBindings 0x181311aa0 first)─> CHammerApp::LoadKeyBindings 0x180126c30
   g_pHelpSystem->vf58("hammer_embedded_properties"), ("hammer_commands")
   GetInputBindManager()->LoadBindingsFile("tools/keybindings/hammer_key_bindings.txt", 0, 0)
   if RenderDoc attached (g_pRenderDevice vf 0x790): RemoveBindingsForButtons({KEY_F11=0x62})
GetInputBindManager 0x18130e630: g_pToolFramework2->vf 0x1d8 (shared manager) or local 0x182732af0;
   the first local build loads tools/keybindings/global_key_bindings.txt with context "GlobalTopLevel"
CBindableCamera ctor -> LoadSharedToolKeyBindings 0x1814e36c0 -> tools/keybindings/shared_tool_key_bindings.txt (once)
LoadBindingsFile 0x1813103f0 -> g_pFullFileSystem->ReadFile -> ParseBindingsKV3 0x18130ff40
   LoadKV3(generic) -> Deserialize { m_InputMacros[ {name, text} ], m_Bindings[ {m_Input, m_Context, m_Command} ] }
   per binding: input = macro(m_Input) ?? m_Input; ParseInputChordString; FindBinding dup -> log, skip;
                new CInputBinding(chord, context, command) -> manager+0x38
   then rebuild (FUN_181312d10, FUN_181312960)
```

`CInputBinding` (0x50): +0x00 CUtlVector<ButtonCode_t> chord (+0 count, +8 data), +0x30 CUtlString context, +0x38 ctx hash, +0x40 CUtlString command, +0x48 cmd hash. [D]

**Hashing** [D]: every hash (`MurmurHash2_Bind 0x180098160`, the inline copies in `CInputBinding` ctor and `FindBinding`) runs MurmurHash2 with seed 0x31415926 over the **lowercased** string. Context and command matching is therefore case-insensitive. Check: `hash("Camera") == 0x4127cac3 ==` the descriptor's +8.

### Bind-target side [D]

`CBaseBindTargetDescriptor` layout: +0 vtbl, +8 context hash, +0x10 context name, +0x18 class name, +0x20 source file, +0x28 line, +0x30 CUtlString parent context, +0x40 command count, +0x48 command array. Duplicate commands are rejected by comparing cmd+0x10 hashes.

Descriptor vtable: 0 GetContextName, 1 GetClassName, 2 GetContextHash, 3 GetCommandCount, 4 GetCommand(i).

`CBindableCommand<T>` (0x240): +8 name, +0x10 hash, +0x20 required bind-flags mask, +0x24 modifier id (-1 = none), +0x28 flags (bit0 = mouse capture), +0x30 small-drag-threshold flag, +0x38 optional enable predicate. It holds eight `std::function` slots at +0x40+phase·0x40 (impl at +0x38 inside each slot).

`IBindTarget` vtable (9 slots): 0 dtor, 4 GetBindFlags (mask tested against cmd+0x20), 5 GetBindTargetDescriptor, 7 cast-to-T (passed into callbacks), 8 GetBindTargetId (lazy). `CBindTargetProxy` forwards 4/5/8 to +0x10.

### Dispatch [D]

1. `CQInputBindManager::eventFilter 0x1813134f0` (installed on the QApplication) converts Qt events to ButtonCodes and actions: press 0, key autorepeat 1, double-click 2, release 3. Wheel sends a press then a release. Held-button state is kept at +0x1d8[btn].
   Which presses Qt makes double-clicks [D 2026-12-16, qtbase v5.15.2 qguiapplication.cpp processMouseEvent]: same
   button as the recorded press and under the double-click interval of it; a double-click clears the recorded button
   (Qt::NoButton), so a third quick press is a plain press; a move farther than the distance on either axis clears it
   too. Port: `lib/keybind/double-click.ts` (I_CLOSED_G22_CORE.md §5).
2. Before handling an event, `ShouldHandleWidgetEvent` requires the widget to carry the `CQInputBindManager_BindableWidgetInfo` property. `UpdateActiveBindTargets 0x181311690` walks from `QApplication::focusWidget()` up the parent chain and collects each widget's `CQBindableWidgetInfo` bind targets (innermost first). `ResolveBindings 0x18130c320` then keeps the loaded bindings whose (ctxHash, cmdHash) match some target's descriptor command.
3. `HandleInputCode 0x18130f050` (recursion limit 16) calls `FindMatchingBindings 0x1813106b0`:
   - **Chord match** (`MatchChord 0x181306dc0`): the binding's last button must be the event button and every earlier button must be held. Extra held keys do not block a match.
   - The target's flags must contain cmd+0x20.
   - **The longest chord wins**: a longer match clears the list, an equal-length match is appended.
   - Modifier commands (+0x24 != -1) begin immediately, each one that matches, at any chord length; they take no part in
     "one plain and one drag command" [D 2026-12-23]. Port: `lib/keybind/modifiers.ts`.
4. For each winner, `BeginCommand 0x18130c810` creates a `CActiveCommand` (0x50, list at +0xa0), logs `EXEC-BEGIN: %s`, and invokes phase 0. Non-held commands also get phase 5 (execute) at once. Mouse-capture commands start capture ("Begin mouse capture [%i]").
5. Mouse moves go to `CActiveCommand::OnMouseMove 0x181306560`. It adds `(int)|Δ|` per move; a waiting drag (state 1) starts at ≥ 5 px. That move fires phase 1 and then phase 2, later ones phase 2 only. A command with cmd+0x30 == 1 (`small_drag`) starts in state 5 (ctor `0x181305ad0`): it drags from its first move, with no threshold. Port: `lib/keybind/drag-start.ts`.
6. Release goes to `ReleaseActiveCommand 0x18130d2f0`: phase 5 (click) for a held command unless it or another active command is dragging (`0x181306990`: has a phase-2 callback and state > 4; a command without one still clicks after a long press-move); then the command ends (phase 6). FocusIn / FocusOut / WindowActivate / WindowDeactivate (`0x181313829`), and `SetActiveTool 0x18033a210` re-pointing the session's proxy (`0x181307140` → `0x1813106b0`), mark the chain dirty (+0xb8); the next update runs `EndInvalidCommands 0x18130d090` (`EXEC-INVALID-END`): a command whose target left the chain goes through `ReleaseActiveCommand` too, so an undragged click runs phase 5, then phase 6. Port: `BindManager.endInvalid` / `reset`. Phases 3, 4 and 7: see the table below.

Phase table (std::function offset = 0x40 + 0x40·phase): 0 begin (+0x40), 1 drag start (+0x80), 2 drag move (+0xc0), 3 key repeat (+0x100), 4 held for 200 ms (+0x140), 5 execute (+0x180), 6 end (+0x1c0), 7 removed (+0x200). All [D 2026-12-23]: every phase goes through InvokeCommand 0x18130d840, whose call sites pass 0 / 5 / 6 at begin and release, 1 on the first drag move and 2 on each (0x181306625, 0x181306644), 3 when a held chord is matched again (match result 2, 0x181310790), 4 once from the hold timer (0x181310f05, SELECTION.md §0) and 7 when another command's active drag takes the binding away (0x18131249d, "Binding removed due to active drag"). It is not a per-frame tick and not a general cancel.

## Browser port notes (views/input)

- **Client-side, parity-critical:**
  - Case-insensitive MurmurHash2 command lookup (seed 0x31415926, lowercase first).
  - Chord rule: last key triggers, earlier keys must be held, longest chord wins.
  - Focus-chain scoping: innermost widget's targets first, then parents, ending at "GlobalTopLevel".
  - Drag threshold of 5 px (none for cmd+0x30 commands) separating click (phase 5) from drag (phases 1/2).
  - Wheel handled as press+release; F11 removed only under RenderDoc (ignore).
- Mouse input reaches tools **only** through bindings (CQMapView does not handle press/release itself). The browser should route pointer events through one binding manager rather than per-tool listeners.
- Camera: 2D ortho default scale 0.25; FOV clamp 5–170; flying dt clamp 0.3 s; zoom step and sensitivities come from the scene interface (defaults sensitivity 2/2, multiplier 1, speed 1000, accel 1000 ms, zoom step 2). Camera state is saved per view type.
- Grid: sizes are powers of two in [0.125, 512] changed by halving/doubling. Snapping happens in work-plane space with round-half-up, `floor(x/g + 0.5)`. Snap settings are global, not per document.
- Picking can run client-side (ray from the camera plus scene BVH). Keep the order: active tool hit-testables first, then world objects, then extras; sort by distance; radius adds cross-pattern rays.
- Server-side candidates: loading and parsing the KV3 binding files (ship pre-parsed JSON), and the per-view saved state.

## Browser port notes

### Must run client-side (latency-bound, per frame or per input event)

- **Input binding manager.** One global event filter and focus-chain bind targets (innermost first, up to "GlobalTopLevel"). Matching uses the chord rule (last key triggers, earlier keys held, longest chord wins), case-insensitive MurmurHash2 (seed 0x31415926), and the per-command phase machine (begin 0 / drag-start 1 / drag 2 / execute 5 / end 6, with a 5 px drag threshold, or none for cmd+0x30 commands). Tools must receive clicks *only* through bindings. Mouse motion is the one direct call (`tool->OnMouseMove`, slot 44).
- **Tool manager.** Implement `SetActiveTool` exactly: the CanDeactivate/CanActivate vetoes, then PreActivate → Deactivate → Activate. Re-choosing the active tool calls OnReselected. The keyboard bind proxy follows the active tool. Non-selection tools force the manipulation mode to -1. A temporary tool (PivotPicker) stores the tool to return to.
- **Views and cameras.** One CMapView per viewport, with view types 0–2 (2D ortho, default scale 0.25) and 3 (3D perspective, FOV clamped 5–170). Camera state is saved per view type. Camera Think runs only in 3D, with dt clamped to 0.3 s. View rendering, selection-outline stencil and tool render callbacks (IToolRenderCallbacks::Render) run in WebGL/WebGPU.
- **Picking.** Ray from the camera, plus cross-pattern extra rays when a radius is given. Test in this order: active tool hit-testables, then map objects, then world, then extras. Sort by distance.
- **Grid snapping.** Sizes double/halve within [0.125, 512]. Snapping is done in work-plane space with `floor(x/g + 0.5)*g`. Snap flags are global (2 = grid, 4 = vertices).
- **Undo/redo.** A pair of CUndoHistory per map world (depth 100). Record before mutating (the history clones state). A new group clears redo. Groups with the same description merge. Undo replays in reverse and records the inverse into the opposite stack. Disabling undo destroys the history. Tool-manager state is itself undoable (restored with force = 1).

### Can be server-side / build-time

- Parse KV3 keybinding files (`hammer_key_bindings.txt`, `global_key_bindings.txt`, `shared_tool_key_bindings.txt`, including `m_InputMacros` expansion) into JSON at build time. The client only needs the resolved `{chord, contextHash, commandHash}` list.
- The app-system bootstrap (ConnectInterfaces, the dependency table, static datamodel systems) has no browser equivalent. Its only parity-relevant parts are the order of AppInit (settings → main window → key bindings) and the session model.
- File I/O for vmap load/save (session `OpenFile` / `SaveAs`), VMF import, asset and resource listeners, and the engine link (`HandleToolMessage` `reveal_hammer_id`/`map_name`, `g_pToolService`). These can be backend services; the session just awaits them.
- Settings persistence (`Editor Session Layouts`, tool settings).

### Parity-critical behaviours from the app and session layers

- One CHammerEditorSession per open map. The app keeps an active session (+0x50), an open list (+0x58) and an MRU list (+0x2d8). Next/PreviousSession opens a switcher popup; it does not switch immediately.
- OpenFile refuses re-entrant opens ("Ignoring request to open file … currently in the process of opening another file").
- On a session switch: Deactivate the old session, retarget the app bind proxy to the new session's bind target, Activate the new session, and move it to the front of the MRU list. Views and tools are per session; settings (grid, snap) are global.
- Only the active session gets FrameUpdate (view render and camera); every session gets Think.
