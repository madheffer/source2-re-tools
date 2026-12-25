# Commands audit (hammer.dll 20261112, 2026-12-23)

Every bind-target context's command table against the port's registry (`web/src/app/register-commands.ts`).
Left out: ModelDoc, particle, smart prop, Dota, Steam Audio, RTX and version-control commands.
Decided earlier: MISC_COMMANDS.md, APP.md, TOOLBAR.md.

## 1. Ported in this pass

| context / command | address | port (`web/src/features/`) |
| --- | --- | --- |
| HammerEditorSession/GroupSelection | 0x1808895c0 | hierarchy/group-selection.ts |
| HammerEditorSession/CreateWorldLayerFromSelection | 0x180143b40 → 0x1808895c0 kind 2 | hierarchy/world-layer.ts, lib/vmap/world-layer.ts |
| HammerEditorSession/SelectSimilar | 0x18013ebb0, 0x1809378b0 | edit/select-similar.ts |
| HammerEditorSession/CreateBoundingMesh | 0x18013c810 | block/bounding-mesh.ts |
| HammerEditorSession/SeperatePathSegments, SeperatePathNodes, MergePaths, ReversePaths | 0x18013d6a0, 0x18013d8f0, 0x18013dd00, 0x18013de60 | paths/path-edit-commands.ts |
| ToolSelection/ClearPivot, CenterPivotInView, SetPivotToWorldOrigin, EndPivotManipulation | 0x1803a1f80, 0x1803a2240, 0x1803a23b0, 0x1803a2dc0 | selection-tool/object-pivot-commands.ts |
| ToolSelection/SetOriginToPivot, SetOriginToCenter | 0x1803a2520, 0x1803a26a0 | selection-tool/set-origin-commands.ts |
| ToolSelection/MergeSelectedMeshes, SeparateMeshComponents | 0x180b1bf00, 0x1803a1700 | selection-tool/merge-separate.ts |
| HammerEditorSession/RandomizeChoices (Alt+G) | 0x180140be0 | map-variables/randomize-choices.ts (MAP_VARIABLES.md §5) |
| ToolSelection/UpdateLocalOffset, RepositionToMatchLocalOffset | 0x1803aab30, 0x1803aae40 (0x1803aa920) | selection-tool/local-offset-commands.ts; the parent frame 0x180836d30 parent-frame.ts, bones and attachments 0x181431c40 / 0x181431e80 parent-attachment.ts. A missing `parentname` is a null name: every shown entity matches it, "(null)" in the message |
| ToolFaceSelection/SelectContiguousFiltered, LiftMaterialFromSelection | 0x180384350 (arg 1), 0x180382810 | viewport/commands/face-contiguous.ts |
| ToolFaceSelection/Mirror (M) | 0x180385670 | mirror/mirror-commands.ts |
| ToolEdgeSelection/Bevel (Alt+F) | 0x18036e920, 0x1809aa280 | edge-bevel/bevel-command.ts |
| component tools/GizmoNumKey0–9, Decimal, Comma, Minus, GizmoClearValue, GizmoApplyValue | 0x1800cfda0, 0x1800cfdf0, 0x1800cfe30 | viewport/commands/gizmo-commands.ts |
| Camera/SnapCameraToSelection (Shift+A) | 0x1814a5d00 | viewport/commands/camera-nav-commands.ts |
| HammerEditorSession/ConvertToStaticOverlay | 0x180141610, 0x180902370 | static-overlays/overlay-convert-commands.ts |
| HammerEditorSession/ConvertToStaticCables | 0x18013cf20, 0x180a0ce10, 0x180a06740 | paths/cable-convert.ts, cable-convert-commands.ts |
| HammerEditorSession/ConvertCablesToMesh | 0x18013d2a0, 0x18013ad10, 0x180a0d110, 0x180817da0 | paths/cable-mesh.ts, cable-convert-commands.ts |
| PaneContainer/ToggleMeshEdges (F11) | 0x1801edf40 | mesh-display/mesh-edges-commands.ts |
| HammerApp/EntityGallery | 0x180124b10 (0x1808893a0) | entity-tool/entity-gallery-commands.ts |
| HammerApp/ShowMapManifestWidget (Ctrl+Alt+M), MapManifestWidget/RefreshView (F5) | 0x180126bc0, 0x18021b390; window 0x18021b0c0, rows 0x18021d490, 0x18021d7f0, 0x18021b860, cells 0x18021bc00, marks 0x18021d070, menu 0x18021e0b0 | features/map-manifest; §1.1 |
| HammerApp/MapInformation | 0x1801248f0, 0x180217bb0, 0x180217850, 0x180218490, 0x180217dd0, 0x1802188b0 | features/map-info: every row; models from thumbsrv `/modelstats` (ModelStats.cs), textures from data/shader_texture_attributes.json and `/texture?info=1` |
| HammerEditorSession/ConvertToBarnDoorLights | 0x180145a50, 0x1807dcac0, 0x180c2ba30, 0x180c313e0 | map-lights/barn-door-convert.ts, lib/lights/legacy-light.ts (bit-equal to the dll run in unicorn on 45 lights; differs from the load upgrade 0x18064a100, `lib/vmap/upgrade-legacy-lights.ts`, ENTITIES.md §8.1: near plane fixed at 1, range ≥ 1 and cut where the light falls to 0.001, cone default 45) |
| MapView/ModelTraceLift | 0x180179ab0 | ported 2026-12-23 with 0x180179fa0 (ASSETBROWSER.md §2.6) |
| HammerEditorSession/RemovePaintData | 0x18013e320 (list 0x180193120, remove 0x180192e90, menu 0x180192ca0) | paint/paint-records.ts, paint/remove-paint-data.ts: meshes, model entities (`extra_vertex_data`, 0x1807ec4e0), smart prop parts (`elementVertexData`, 0x1809d5660); the paint tool's Remove uses the same records |
| PaneContainer/ToggleShadows (F10), ToggleParticles, ToggleWorklight, ToggleShadowAtlas, ToggleCachedFogAtlas, ToggleHighlightDeprecated, ToggleSSAO, ToggleHair, ToggleResolutionGate, ToggleGridOfThirds | 0x1801edeb0..0x1801ee270 | viewport/display-options.ts, commands/display-option-commands.ts; the reader of each view byte is in UI.md "What each Display Option does" |
| HammerApp/ToggleFog | 0x1801237d0 | config/hammer-settings: flips FogEnabled (+0xf9), which nothing else reads |
| HammerEditorSession/RemovePoseData | 0x18013e430 (0x18085efb0, menu 0x180863f20) | model-animation/bone-pose-edit.ts; the pose object +0x438: lib/vmap/bone-pose.ts (load 0x18086cdf0, save 0x180869eb0), drawn by model-animation/fixed-pose.ts (0x18143b770), set by the Physics tool (0x180363510) |

Known differences:
- CreateBoundingMesh with nothing selected makes a block of ±FLT_MAX in Hammer; the port makes nothing.
- A path gathered twice (itself and its selected group) is read once by the first three path commands.
- SeperatePathNodes walks a hash map keyed by the CMapPath pointer (0x180826050, 0x1801557a0), so Hammer's own path
  order changes from run to run; the port takes the paths in selection order.
- Placing the pivot on one min/max-box entity (0x180938270) moves its origin without marking it, so Hammer's undo leaves
  the origin moved; the port's undo moves it back.

### 1.1 Map Manifest (CQMapManifestWidget)

- Rows: every open session, under it once per file the maps its prefabs load, and so on down (0x18021d7f0); a prefab inside a
  prefab counts only with loadIfNested, as LoadTargetMap 0x18099a1f0 loads it.
- **A new tree** (0x18021d490, nothing selected): a session loaded, closed or activated, F5, every 300 s, after Edit In New
  Session, and EventMapTopologyChanged_t (0x180994440). A prefab posts that event when it enters (vf69 0x180992480) or leaves
  (vf70 0x180992610) the map (not while a map loads, 0x180866be0, nor for another parent in the same map), or gets another path (0x18099c070) or loadAtRuntime (0x18099bf10, vf123). Other edits refresh
  nothing, so Objects can be behind until the next one.
- **States only** (0x18021baf0, the counts stay): the edit scope changed (0x18021dcb0), a prefab's visibility changed
  (0x18021d660), the context menu closed.
- Browser: file times come from `/api/content?stat=1` (the game tree's .vpk beside it), the account, or the picked file; the
  package of an account map or a picked file is the server's own last build (`/api/build/vpk`). Copy ... File Path copies the content path.
  The P4 columns are what Hammer shows without Perforce.
- Not ported: the Revision, Other Users and P4 columns' values (0x18021f050, 0x18021a710: they need Perforce).

## 2. Not registered

"g25" = ported on branch claude/g25-with-g24, not merged when this was written.

| context / command | address | status |
| --- | --- | --- |
| HammerApp/ClosePaneDockWidgets | 0x1801233e0 | ported 2026-12-24, `features/workspace/pane-windows.ts` (UI.md "Pane windows") |
| HammerApp/ReloadKeyBindings | 0x1801233a0 | nothing to reload: it reads the key binding files again (ClearBindings, LoadKeyBindings), which the browser has only as generated data; no menu item and no key |
| HammerApp/PauseGame, UnpauseGame | 0x180127670 | needs the running game |
| HammerEditorSession/ConvertObjectsToModel | 0x18013be00 | missing (writes a .vmdl) |
| HammerEditorSession/RemapBlendData, ShowRemapVertexDataDialog | 0x180148200, 0x180148270 | missing |
| HammerEditorSession/CreateWeightedGroup, ConvertToWeightedGroup | 0x1801438f0, 0x180143910 | off in CS2: the enable function 0x180848160 (0x18097c9f0) is true for game id 1 only, CS2 is 7 |
| HammerEditorSession/UpdateToCurrentVersion | 0x180141050 | ported 2026-12-24, `features/smart-props/update-version.ts`: "Update Version"; smart props of an older definition version (vf 0x5c8 / 0x5d0, only CMapSmartProp) are replaced by copies that evaluate again |
| HammerEditorSession/ToggleShowWaterPlanes | 0x18013ff50 | off in CS2: its menu item has the game mask 0x8 (Half-Life), and it has no key |
| HammerEditorSession/CreateTestNode, CreateIsoSurface, UpdateAllIsoSurfaces | 0x18014ab70, 0x18014ab20, 0x18014b320 | off in CS2: their feature test 0x18097d790(…, 2) is true for game id 1 only |
| HammerEditorSession/Bake*, Clear*, CleanupUnusedBakeResources, ToolBakeAmbientOcclusion | 0x180144a40, 0x180144be0, 0x180144c60, 0x180137fb0 | needs the light baker |
| HammerEditorSession/SendSelectedToModo, ShowScreenshotDialog, Load / ReloadMapInEngine | 0x18013e800, 0x1801470a0, 0x1801496c0 | needs another program |
| HammerEditorSession/OpenAssetPaneDockWidget, OpenMapViewPaneDockWidget | 0x180137c60 | ported 2026-12-24, `features/workspace/pane-windows.ts` |
| HammerEditorSession/tile mesh commands, ToolTerrain, ToolConvex/*, ToolTerrain/* | 0x1801438b0–0x180143b40, 0x180137fb0 | feature gated off for CS2, or no way in found |
| HammerEditorSession/SelectionConvert, SelectionConnected, SelectionBoundry | 0x180138990 | read as held chords, not registered |
| HammerEditorSession/Load / Clear Compiled Vis Data | 0x180149950 | g25 |
| MapView/ToggleFollowHierarchy | 0x180179df0 | ported 2026-12-24: `viewport/view-attach.ts` (SAVED_CAMERAS.md §7.3a) |
| PaneContainer/ToggleLightingOnly | 0x1801edee0 | not in CS2's menu, and no csgo or core shader has `g_bLightingOnly`, what client 0x181204b40 makes of it: no effect to port (UI.md "What each Display Option does") |
| PaneContainer/Toggle3DSkybox | 0x1801ee040 (+0xcc) | needs the 3D skybox layer, which the port does not draw: what to build is in SKYBOX.md §6 |
| PaneContainer/ToggleReflections | 0x1801ee070 (+0xcd) | ported: env-maps/reflections-commands.ts; it switches the environment maps, Hammer draws no planar reflections (LIGHTS.md §14) |
| PaneContainer/CreateFloatingCopy | 0x1801ec2a0 | ported 2026-12-24, `features/workspace/pane-windows.ts` |
| PaneContainer/EngineView | 0x1801ecb30 (type 4) | the pane "Game": needs the running game; its menu row is disabled |
| PaneContainer/3D_HighContrastLighting | 0x1801ecb30 (3, 2) | no menu row in CS2, and its pipeline name "HighContrast" has no reader in any CS2 DLL (DECALS.md) |
| ToolSelection/CancelSelectOperation | 0x1803a6b60 | SELECTION.md §2.4 |
| ToolSelection/GrowSelection, ShrinkSelection | 0x1800ce5c0, 0x1800ce6b0 | g25 |
| ToolEdgeSelection/SelectRing, SelectRibs, MoveToFurthestEdge | 0x18036f0b0, 0x18036f130, 0x1803706e0 | g25 |
| ToolFaceSelection/ReplaceTextures, RemoveBadFaces | 0x180382630, 0x180385440 | g25 |
| ToolVertexSelection/CreateNewEdge, MoveToFurthestVertex | 0x180393450, 0x1803949a0 | g25 |
| ToolWorkPlane/DragWorkPlane, ToolPickEntity/* | 0x1803cae10, 0x180365960 | not in the registry; ToolPickEntity is handled in entities/entity-pick.ts |
| gizmo contexts, */ToggleSnapping | 0x18011ec70 | pointer code and held chords |

Registered, but only a notice: MovePropsToWorld (edit/objects.ts), the dmx / fbx exports (sessions/import-export.ts).

## 3. Registered commands: phases, flags, enable predicates

Compared from the tables: callback slots, repeat, small drag, capture word, required flags, modifier, enable predicate.
Press / drag / release slots are equal for HammerEditorSession, HammerApp and the selection contexts. The enable
predicates there are only game-feature gates (0x180848100–0x180848160, 0x1808480a0).

Fixed: ToolPath/AdjustRadiusScale (0x180358e0e) and Camera/MouseControlCamera2D (0x1814a3a5e) have capture word 1, a
plain grab. The port took the pointer lock; the radius drag reads the cursor's x, so it did nothing.

Left as they are:
- ToolBevel, ToolFaceBevel, ToolThicken Adjust* (word 1): Hammer warps the cursor itself, the browser needs the lock.
- ToolMeshDisplacement/AdjustRadius (word 11) and 2DCanvasCamera/MouseZoom (word 7): the cursor stays visible.

## 4. Command bodies compared (2026-12-24)

Order, enabled state, undo record and selection afterwards of commands the port already had.

Fixed:

| command | address | what was different |
| --- | --- | --- |
| Delete / Cut / Copy in a component mode | 0x1801392f0, 0x180139360, 0x180139420, 0x1808a0570, 0x1809f1e10 | did nothing. The current mode's set deletes its components (set vf 0x80: vertices 0x18090eb50, edges 0x180915a90, faces 0x18091dac0), a mesh left empty goes; a face copy holds the meshes with the chosen faces (0x18091d3e0), a vertex / edge copy is empty (0x1800ba430). "Delete Selection" / "Cut Selection" is recorded with nothing selected too |
| Paste in a component mode | 0x1808a2f10, 0x18089f2b0, 0x18089dfd0 | selected objects the mode does not use. The pasted meshes' components are selected, and the move under the cursor moves their vertices, not the nodes |
| records on CSelection | 0x18086e500, 0x1808a38c0, 0x18089fdd0 | Clear / Select All / Invert / Select Parent / Select Similar / quick hide / Delete / Cut did not give the component sets and pivots back on undo |
| SelectParent | 0x1808a31b0 | tests node +0x371 (selectable: scope, sets, quick hide), and never the world |
| FindEntities | 0x180140720 | class and key names without case; selects through the current mode's set |
| ReloadFGDFiles | 0x180124b80 | refreshed the active map only. Every open map and loaded prefab map is refreshed, every view lets go of its object, also after a failed load |
| InsertNewImagePlane | 0x18014b340 | placed at the map origin; it is the active view's centre |
| SaveActivePrefab, SavePrefabs | 0x1801ced40, 0x18097f8f0 | menu items were always grey although the commands work |
| Cut / Copy / Delete, Show quick hidden, view toggles (menus) | 0x1801d0d30, 0x1801d2d10 | enabled by the object selection, now by the current mode's set, the quick-hide sets, a session |

Equal: FileNew, FileSave, FileSaveAs, FileReload, SaveAsText, ToggleDisableUndoRedo, EditReplace, SelectAll, InvertSelection
(but for the record above), ViewDistanceNext / Previous, MapGridLower / Higher, ToggleSnapping, ToggleSnapToGrid /
Vertices / Rotation, QuickHideUnselected, ToggleSingleView, ShowMapVariables / Properties / RelaysPopup, the Prefabs menu
state.

An image plane still draws as a box: its picture (0x1809f0c20 reads the file, 0x1809f0b50 makes the quad) is not ported.
