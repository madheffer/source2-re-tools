# ModelDoc editor: 3D preview viewport, camera, lighting, display, manipulation, timeline (RE)

modeldoc_editor.dll build 20261124 (Ghidra `/modeldoc_editor_20261124.dll`, ReVa :8081). Every address below is
in that binary. [D] = decompiled, [S] = read from strings / data only, [I] = inferred or not recovered (says what
was tried).

## 0. Classes and where they live

- **CQModelDocEditorSceneWidget** (vt 0x18138dc60, QWidget + IBindTarget, bind context `ModelDocSceneWidget`,
  commands registered in 0x180101b70) is the **container**: it holds the 3D view (a
  **CQModelDocToolSceneWidget**, main QWidget vt 0x18138da28) and the view-controls strip. It is not itself a
  tool scene.
- **CQModelDocToolSceneWidget** → **CQModelDocToolSceneWidgetBase** (vt 0x18138d718) → **CQToolSceneWidget**
  (shared toolscene code, `tools/toolscene/qtoolscenewidget.cpp`, ctor 0x180b45d70). So the 3D view **is the same
  CQToolSceneWidget the Particle Editor uses** (docs/re/PET_LIGHTING.md): the ctor builds the CBindableCamera
  (widget +0xf0, camera object +0x9a0, camera desc at +0x58 with fov +0xa0 / near +0xa8 / far +0xac / ortho flag
  +0xb0) and a **CLightingControlRig at widget +0xfc0** (0x180b56a80(widget+0xfc0, **rig type 0 = DEFAULT**)).
  All 28 `CToolScene*` RTTI classes (CToolScene, CToolSceneCamera, CToolSceneGrid(+Object), CToolSceneAxis(+Object),
  CToolSceneSky, CToolSceneLight, CToolSceneLightRigTypeSystem, CToolSceneSkeleton, CToolSceneJointNames,
  CToolSceneJointAxes, CToolSceneJointRotations, CToolSceneHitBox(es), CToolSceneAttachments,
  CToolSceneAttachmentNames, CToolSceneModel(+Instance), CToolSceneParticleSystem, CToolSceneText, …) are the shared
  toolscene library compiled in; PET's port of the rig list / sky / tonemap / bloom applies as is (see §3).
- **CQModelDocEditorPreviewToolSceneWidget** (vt 0x18138d320, context `ModelDocPreviewToolSceneWidget`, commands
  0x1800fea70) is the second, small view inside **CQModelDocEditorPreviewWindow** ("Preview Window",
  "Attachment Camera: %1", 0x1800ff5b0 / 0x1800ffac0) — the first-person / attachment-camera window (§2.5).
- Session = CModelDocEditorSession (commands 0x180220490). Session +0xd60 = the **viewport settings struct**
  (`ModelDocEditorSettings`, ctor/defaults 0x1802440b0, load 0x1802498d0, save 0x180247e59). The 3D view is
  reached as `session+0x110 → +0x1e0 → +0x90`. Session +0xbd8 = the compiled-model preview object.
- Settings changes go through setters 0x18024xxxx that write the field, push to the widget, then
  `FUN_180b9f470(DAT_181d19ea0)` (mark the shared settings file dirty).

## 1. What the viewport shows; toolbars

### 1.1 Model source
- The view draws the **compiled model** (session +0xbd8 preview object; "Compiled Preview Outliner",
  0x18013a940: "Needs Compiling" / "Compiled and Up-To-Date" / "Auto Compiling", 0x18013b5f0). Recompile on save
  (Ctrl+Alt+S SaveAndCompileIfNeeded, F9 SaveAndForceCompile).
- **ToggleDocumentPreview (F7)** = view-controls button "Source Content View" (icon `view_controls_source`, no
  popup). Handler 0x180239f80 → 0x18024caa0(settings, !settings[+0x88]): flips settings +0x88 (**default 0**,
  not persisted), then on the preview object: 0x1801f0100(prev,0,0,1,1) (clears the compiled-preview selection set,
  not a rebuild; corrected in gap pass 2), and if the preview was
  simulating physics (+0x4a8) stops it (0x1801ea7a0(prev,0), clears +0x4a8, fires PhysicsSimulationState event);
  fires ModelDocEvent_DocumentPreviewToggled_t. "Source content" is the scene without the
  compiled model: 0x1801ebc40(preview, 0), called at 0x18024caf1, makes the model's mesh group mask 0 while session +0xde8 is set
  (0x1801ebf33; port `modelVisible`), and the document's own helpers stay. The helpers' states are made again (0x180233400).

### 1.2 View-controls strip (inside the scene widget), 0x180110040 → per button 0x180110fe0 [D]
Horizontal layout, spacing 0. Each button: 32×32 flat QPushButton, icons
`tools/images/modeldoc_editor/<name>.png`, `_hover`, and when it has a toggle command `_enabled`,
`_enabled_hover`; container width 0x30 (+8 when it has a toggle). Buttons with a popup open a frameless popup
(window flags 9, autofill). Buttons with a toggle command also get a 20×20 "vis toggle" sub-button at (0x1c,−3)
(icon `view_controls_vis_toggle[_hover|_enabled|_enabled_hover].png`, icon size 20×16) bound to that command.
In order (id, tooltip, icon, toggle command):

| id | tooltip | icon | toggle | popup (build fn / refresh fn) |
|---|---|---|---|---|
| 1 | View Settings | view_controls_camera | – | 0x180111ec0 / 0x180113920 |
| 2 | Lighting Mode | view_controls_lighting | – | 0x1801149a0 / 0x180114d60 |
| 3 | Visualization Mode | view_controls_vismode | – | 0x1801152d0 / 0x180115640 |
| 4 | Hud Settings | view_controls_hud | – | 0x180118830 / 0x180118c50 |
| 6 | Mesh Display | view_controls_mesh | – | 0x180118ee0 / 0x1801196f0 |
| 7 | Component Display | view_controls_components | – | 0x180119d90 / 0x18011b3d0 |
| 11 | Source Content View | view_controls_source | ToggleDocumentPreview | none |
| 9 | Cloth Settings | view_controls_cloth | ToggleClothDisplay ("Toggle Cloth Display") | 0x18011d8a0 / 0x18011f320 |
| 5 | Ground Settings | view_controls_grid | ToggleGroundAndAxis ("Toggle Ground") | 0x180116990 / 0x180117b20 |
| 8 | Skeleton Settings | view_controls_skeleton | ToggleSkeletonDisplay ("Toggle Skeleton") | 0x18011bc90 / 0x18011ccf0 |
| 12 | UV Map View | view_controls_uvmap | ToggleUVMapView ("Toggle UV Map View") | 0x180121db0 / 0x1801237d0 |
| 10 | Stream Visualizer | view_controls_streams | ToggleStreamVisualization | 0x18011f840 / 0x1801205e0 |

Popup layouts: QVBoxLayout, spacing 1, align top, margins 8; section headers are QLabels with font size 12,
margin 2; separators are QFrame style 4, height 20. All widget texts below are verbatim from the build functions.

### 1.3 Session settings toolbar (CQModelDocEditorSessionSettingsToolbar, 0x180105f00) [S]
Checkable buttons (icon / active icon in tools/images/modeldoc_editor unless noted), tooltip:
- Manipulation mode group: "Selection" (manipulation_none), "Translate" (manipulation_translate), "Rotate"
  (manipulation_rotate), "Scale" (manipulation_scale) → SetManipulationMode_* (Q/T/R/E).
- Space: "Manipulate in world space" (manipulation_space_world, SetManipulationSpace_World), "Manipulate in local
  space" (manipulation_space_local, SetManipulationSpace_Local).
- "Enable lasso select partial intersection" (common/toggle_select_intersecting[_activated]) –
  ToggleLassoSelectIntersecting; "Select SubObject" (common/toggle_select_subobjects[_activated]) –
  ToggleSelectSubobjects.
- Frame numbers (frame_numbers_relative / frame_numbers_absolute; status "Showing Absolute/Relative Frame
  Numbers", 0x180106770) – ToggleAbsoluteFrameNumbers.
- "Animation Event Preview" (preview_anim_events) – TogglePreviewAnimEvents.
- "Limit Anim Playback to Timeline Viewport" (limit_playback) – ToggleLimitPlayback.
- "Show/Hide Model Modifier Warnings" (show_modifier_warnings) – ToggleShowModifierWarnings.
- "Force updates during gizmo manipulation [WARNING: SLOW]" (force_updates_during_manipulation) –
  ToggleForceUpdatesDuringManipulation.

### 1.4 Preview toolbar (CQModelDocEditorPreviewToolbar, 0x1800fd190) [S]
"LOD:" combo "Preview LOD" (items "Auto LOD", "LOD %d", 0x1800fd69b) → OnSelectLOD, "MatGrp:" (0x180b91420): both work since I_CLOSED_G39_PLAYBACK_RECHECK.md; "Econ Preview" button
(`econitem_preview.png`) with menu "Include Item Particles", "Enable Item Cloth", "No Set", bundle sets
(0x1800fd9dd / 0x1800fdb66).

### 1.5 Scene-widget mouse binds (context ModelDocSceneWidget, 0x180101b70) [D]
ShowContextMenu RMouse (0x180102550); PropertyManipulation MMouse (Shift fast = 0, Ctrl slow = 1; begin
0x1801025a0, drag 0x1801025d0, end 0x180102660); RotateModel Ctrl+RMouse / L+RMouse (drag 0x180102690);
ResetModelRotation Ctrl+RMouseDoubleClick (0x1801027d0); FocusCameraOnCursor F (0x180102810). Camera binds come
from shared_tool_key_bindings "Camera" context (CBindableCamera): Alt+LMouse orbit (RotateAboutTarget3D),
Alt+MMouse pan, Alt+RMouse / wheel zoom, RMouse mouse-look + WASD, Shift+A SnapCameraToSelection, Ctrl+L lock
height, Z toggle mouse-look; LightingControl: L+LMouse RotateLights, Ctrl+Shift+L ToggleLights, Alt+L reload rigs.

- **RotateModel** (0x180102690): yaw += min(pow(|mouse dx|, `modeldoc_rotate_power` 1.25) × `modeldoc_rotate_scale`
  0.075, `modeldoc_rotate_max` 30) with the sign of dx, wrapped to [−180, 180], stored at settings +0x20 ("Model
  Rotation" slider); status "Rotation: %f" (port: preview/md-rotate-model.ts). ResetModelRotation 0x1801027d0 writes 0,
  status only when it changed.
- **FocusCameraOnCursor** (0x180102810): if the cursor is inside the view, trace the scene at the cursor
  (0x180b4ae10, mask 0x10000) or the physics preview (when simulating; ray length 2·maxcoord·√3) and move the
  orbit target to the hit. [D 2026-12-23] The tail: SetPosition(position) + LookAt(hit) 0x180b97e40, then the distances
  0x180b98100; a miss uses (0, 0, 0) (port: preview/md-camera-focus.ts).

## 2. Camera

### 2.1 View modes [D]
Table at 0x181721550, stride 0x20 {int id; name-enum; short name; label}: 0 Invalid, **1 Perspective**,
2 Top ("2D Top"), 3 Bottom, 4 Front, 5 Back, 6 Right, 7 Left, 8 Attachment, 9 UVMap ("UV Map")
(`ModelDocViewMode_t::PERSPECTIVE / ORTHO_TOP …`). Commands ViewMode_Perspective F5, _Top F2, _Bottom Shift+F2,
_Front F3, _Back Shift+F3, _Right F4, _Left Shift+F4 (session handler 0x180239fa0 → 0x18024b9e0(settings, mode):
writes settings +0x2c, calls view vf 0x1b8; leaving / entering mode 9 also rebuilds the preview (0x180233400 …)).
ToggleUVMapView (0x180239fb0): if mode ≠ 9 remember mode at session +0xc10 and set 9, else restore.
**Default mode 1** (settings +0x2c = 1).

**SetViewMode** = CQModelDocToolSceneWidgetBase vf 0x1b8 = 0x1801033d0:
- Before switching, the current mode's camera is saved per mode (widget +0x24·(0x127+mode): valid flag,
  position, angles, orbit distance +0xe40, ortho scale cam+0xa4) and restored when the mode is entered again.
- **Perspective / Attachment (1, 8)**: fov = settings cameraFOV (int, session +0xdc8); camera
  0x180b1bae0(cam, fov, near 1, far 10000); if no saved state → **frame the model** 0x180b96ae0 (§2.2); then
  far = max(10000, 2·orbitDistance), **near = far × 0.0001**, ortho off.
- **Ortho (2–7, 9)**: ortho on (desc +0xb0 = 1), **maximum ortho scale** +0xd90 = 100000 (0x180b97df0; ctor default
  256; it also lowers the current scale; ortho scale = pixels per world unit), scale 1, near 1 far 20000
  (0x180b1b9c0), basis from table 0x181723ee0 + mode·0x24 = {forward, left, up} (runtime init in the same fn):

  | mode | forward | 2nd axis | up |
  |---|---|---|---|
  | Top | (0,0,−1) | (0,−1,0) | (−1,0,0) |
  | Bottom | (0,0,1) | (0,−1,0) | (1,0,0) |
  | Front | (−1,0,0) | (0,−1,0) | (0,0,1) |
  | Back | (1,0,0) | (0,1,0) | (0,0,1) |
  | Right | (0,−1,0) | (1,0,0) | (0,0,1) |
  | Left | (0,1,0) | (−1,0,0) | (0,0,1) |
  | UVMap | (0,0,1) | (−1,0,0) | (0,−1,0) |

  position = −forward × 10000. No saved state → frame (0x180b96ae0), UVMap → 0x180103850 (fit 0..1).
- 2D views list in the Camera menu (§2.4) without UVMap.

### 2.2 Default framing = SnapCameraToSelection (Shift+A) 0x180b96ae0 [D]
0x180b96ae0 is the **SnapCameraToSelection** command handler (descriptor 0x180b922d0), reused as the default framing.
Bounds from the scene provider (camera +0xd20 vf 0x28 → centre, mins, maxs; ModelDoc's is 0x180103270: the selection
bounds 0x18022acf0, else the compiled model's 0x1801f0b00), **or ±100 when there is no provider**; vf 0x28 false →
no change.
If fov ≠ −1: d = |maxs − mins| (box diagonal); dist = d / tan(fov·π/360) (fallback: int at +0xd88 when d ≤ 0.001
or inf); position = centre − forward·dist (keeps the current view direction), look-at = centre; orbit distance
(+0xd50 / +0xd54) = min(|pos − centre|, 100000); ortho scale = 1.
**Ortho fit** (fov = −1): sx = max(1, 0.9·w) / max(|L·ext|, 1e‑6), sy = max(1, 0.9·h) / max(|U·ext|, 1e‑6), ext =
max − min; scale = min(sx, sy) written raw (0x180b1c0c0, not clamped); then recentre on the centre (0x180b94df0).
Port: preview/md-camera.ts (camera, SetViewMode, frame, UV fit), md-camera-drag.ts (drags, wheel).

### 2.3 View Settings popup (0x180111ec0 build, 0x180113920 refresh, slots 0x180043460) [D]
- "View": one QCheckBox per view mode 1..7 in an exclusive group (labels from the table, right column shows the
  key as "[ %s ]" from `ViewMode_%s`); clicking → OnViewModeChanged.
- "Tone Mapping" section only when the app KeyValues has `tonemapping` = 1: radio None / Auto / Override
  (settings +0x60 = 0/1/2), slider −3..6 (settings +0x64 tonemappingScale), Auto refreshes every 250 ms.
- "Field Of View": slider **20..120**, **default 60** (settings +0x68 int; "Reset" = 0x1801144e0 → the default
  struct's 60); applied to the camera desc +0xa0 (0x180b49e20).
- "Lock Camera To Selection" (settings +0x6c, default off; on → 0x180b95fa0 frame selection).
- "First-Person Camera Preview" (settings +0x6d, default off; tooltip "Activate a small window with a view from
  an attachment"; on → 0x180b97e80, off → 0x180b96ae0) + "Preview Camera" combo / "Selection" option: "Only
  activate preview camera if an AttachmentCamera or its parent Attachment is selected."
- "Background": "Show Skybox" (settings +0x32 drawSkybox, **default on**; the sky draws when on and mode ≠ 9,
  0x180b49f70), "Pick Global Background Color" (global colour via DAT_181aacee0 vf 0xd8/0xe0; fallback
  0xffc0c0c0 when no service).
- "Camera Motion": "Smooth Camera" (+0x33 smoothToolCamera, default off → camera +0xead),
  "SpaceWalk Camera" (+0x34, default off; "Unlock camera and allow perspective to roll upside down" → +0xeaf).

### 2.4 Camera menu (CQModelDocEditorCameraMenu 0x1800fe2d0, Preview Window) [D]
QMenu "Camera", exclusive checkable actions from the view-mode table excluding Invalid and UVMap: Perspective,
2D Top, 2D Bottom, 2D Front, 2D Back, 2D Right, 2D Left, separator, submenu **"Attachment Camera"** (filled on
aboutToShow 0x1800fe760 with the model's attachments).

### 2.5 Saved cameras (EditorCamera node, CModelDocEditorCamera) [D]
Node fields: +0xb8 position, +0xc4 angles, +0xd4 bool (frame the model from these angles).
- SetViewportFromEditorCamera 0x18022e4d0 → 0x18022e270: flag off → camera = (pos, angles); flag on → frame the
  preview bounds at those angles for the viewport size (0x180b4cd50), then set (0x180b49dd0).
- SetEditorCameraFromViewport 0x18022e3e0 (undo "Set EditorCamera from Viewport"): copies camera pos/angles.
- SetEditorCameraPreset_n1n1 / p1n1 / p1p1 / n1p1 (0x18022e500/5b0/660/710, undo "Set EditorCamera Preset"):
  angles = VectorAngles((−1,−1,−1) / (1,−1,−1) / (1,1,−1) / (−1,1,−1)), then apply as above. Need exactly one
  EditorCamera selected ("%s - Please select one EditorCamera").
- SetCameraDistanceBasedOnLODSwitchThreshold 0x18022dca0 / SetLODSwitchThresholdFromCameraDistance 0x18022df20
  (one LODGroup selected; undo "Set LOD Threshold From Camera (%.2f)").

## 3. Lighting, background, ground, axis

### 3.1 Lighting modes [D]
Same CLightingControlRig code as PET (`lightingcontrolrig.cpp`): list = static per-type table DAT_1816f2878
[type·0x18] (count 0x180b58480, name 0x180b584a0), current index rig +0x1904 (0x180b583f0), ctor 0x180b56a80
sets index 0 and type = 0 (**DEFAULT rigs of toolscenelightrigs.vdata, file order**, i.e. PET's list "Dark",
"Dark + Headlight", "Light", …). Popup (0x1801149a0 / 0x180114d60): title "Lighting Mode", one exclusive
checkbox per rig, current checked, hint "[%s] / [%s] to cycle modes" (L+Up / L+Down), disabled label.
- DefaultLightingMode (L+Home, 0x18023b0b0): rig index 0 (name "Default" if the list is empty).
- Next/PrevLightingMode (0x18023b240): (index ± 1) mod count.
- Both store the name in settings `lightRig` (+0x50, default empty), apply via 0x180b49da0, status
  "Lighting mode '%s' selected".
- Tools vis modes: M+Up/Down/Home (0x18023b510 / 0x18023b3d0), popup "Visualization Mode" (0x1801152d0),
  settings `toolsVisMode` (+0x58) — same ToolsVis system as Hammer (docs/re/TOOLS_VIS.md).

**What the rig lights** [D 2026-12-25] (PET_LIGHTING.md §9c has the scene system's side, the same for both tools):
- The model: 0x180b44bb0 hands its maker 0x180b2d940 the constant 0x180621d50 = FLT_MAX x 3, so it has no lighting origin. It
  reads the rig map's light probe volume (D_BAKED_LIGHTING_FROM_PROBE 1) and the binned cubemap (D_SPECULAR_CUBE_MAP_STATIC 0), on top of
  the map's suns and the rig's own.
- The ground plane 0x180b37640 is a CVertexListSceneObject as PET's: generic.vfx's lit program without the volume.
- The rig is turned off (0x180b58b60, called by 0x180103fe0) while the object at session +0xc00 supplies a scene: not ported, the browser
  has no such scene.
- `toolsVisMode`: the entry's attributes go to the view through the shared tool scene widget code, as PET's do
  (PET_LIGHTING.md §9b); every material of the model and the ground takes that mode's program, and the post step follows it.
- Browser: `preview/md-lighting.ts` (each window its own rig lighting and engine buffers), `hooks/use-rig-materials.ts` (the materials in
  the window's view; linear, into the preview's own post), `ModelDocModel.tsx`, `ModelDocGround.tsx`. Until 2026-12-25 the model was
  drawn with the map viewport's materials: the open map's lights, not the rig's, tone-mapped twice.
- The sun's cascaded shadows: the model and the ground plane cast and take them (PET_LIGHTING.md §9d). `drawShadows` (+0x31) does not stop them: it only
  reaches the reflection views and the rig's own lights, which cast in no shipped rig. The preview here shows no particles, so it has none of theirs.

### 3.2 Ground and axis (Ground Settings popup 0x180116990, refresh 0x180117b20) [D]
Settings group `GroundPlane`, defaults from 0x1802440b0:

| key | offset | default | widget |
|---|---|---|---|
| drawGroundAndAxis | +0x08 | **1** | ToggleGroundAndAxis F8 (handler 0x180239da0) |
| groundPlaneEnabled | +0x09 | 1 | "Show Ground Plane" |
| groundPlaneWireframe | +0x0a | 0 | "Wireframe Ground Plane" |
| treadmillEnabled | +0x0b | 1 | "Treadmill" |
| initialOffsetEnabled | +0x0c | 1 | "Initial Offset" |
| axisOriginEnabled | +0x0d | 1 | "Show Axis Origin" |
| groundSize | +0x10 | 200 | "Ground Size:" + reset |
| groundGridScale | +0x14 | 10 | "Grid Scale:" + reset |
| groundHeight | +0x18 | 0 | "Ground Height:" + reset |
| axisOriginSize | +0x1c | 10 | "Axis Size:" + reset |
| (model rotation) | +0x20 | 0 | "Model Rotation" slider, "[%s] to rotate model", "[%s] to reset rotation" |

Ground material `materials/tools/hlmv_ground.vmat` (string in 0x18001f650). The ground draw is
0x180b37640 / 0x180b37130, ported in `preview/md-ground.ts` (gap pass 2, §3.2).
[D 2026-12-16] Ortho pass grid transform (0x180b37640, FUN_180b18890 true): the camera's angles (camera desc +0x5c,
read by FUN_180b1b3d0; FUN_180543150 builds the view from them) negated, AngleMatrix 0x1805282b0 (scale 1, origin 0;
0x180528020 = lib/vmap/angles-f32.ts angleMatrixF), ConcatTransforms 0x180529d10 with DAT_1816f20a8 = rows (0,0,−1),
(0,−1,0), (−1,0,0); PushTransform 0x180b18fa0 with mode 0 stores it as the stack top (absolute). Port:
`md-ground.ts` orthoGridMatrix.

**Axis origin** (CModelDocEditorAxisOrigin render 0x18020b9a0) [D]: axis length = axisOriginSize; drawn twice:
depth-tested opaque (alpha 0xff, depth mode `(uVar1&0xff ^1)*2+3`) then pass mode 7 with **alpha 0x60** (shows
through the model). Colours X 0xff0000ff, Y 0xff00ff00, Z 0xffff0000 (R,G,B,A byte order → red, green, blue).
If the model has a non-identity root transform (+0x7c, 3×4) an extra axis at that transform uses X 0xff6666cd,
Y 0xff66cd54, Z 0xffcd1e66 and the plain one is drawn at half length.

## 4. Display toggles (settings struct; key = persisted name) [D]

Rendering: renderWireframe +0x30 = 0; drawShadows +0x31 = **1**; drawSkybox +0x32 = **1**; smoothToolCamera
+0x33 = 0; spaceWalkCamera +0x34 = 0.
HUD popup (0x180118830, "HUD Display"): showFPS "Framerate" +0x38 = 0, showRenderingInfo "Rendering Info"
+0x39 = 0, showPhysicsInfo "Physics Info" +0x3a = 0, "Animation Info" = showAnimationHUD +0x26 = 0.
Mesh Display (0x180118ee0): "Show Wireframe" (+0x30), "Show Wireframe Backfaces" wireframeBackfaces +0x44 = 0,
"Show Normals" +0x3b = 0, "Show Tangents" +0x3c = 0, "Show Bent Normals (if present)" +0x3d = 0, "Normal Size:"
normalSize +0x40 = 1.0, "Pick Wireframe Color" wireframeColor +0x48 = 0xff00ff00 (green). Commands
ToggleRenderNormals/Tangents/BentNormals 0x1802399e0.
Component Display (0x180119d90): "Show Model" Default/Always/Never; showModelConfig "Show Config" +0x90 = **1**;
showAllAttachments +0x91, showAllHitboxes +0x92, showAllConstraints +0x93, showAllJiggleBones +0x94,
showAllClothShapes +0x95, showAllPhysicsJoints +0x96, showAllPhysicsShapes +0x97 = 0 each (when off only the
selected node's helper draws); "Lock Visibility"; Physics Shapes: hilightSilhouette "Highlight Silhouette" +0x98,
hideSourceMesh +0x99 = 0; Bounding Volumes: "Show Active Sequence Bounds", "Show Hull Bounds", "Show View Bounds"
(CModelDocEditorModelBounds render 0x18020f960 [D 2026-12-23]: hull 0xff6496ff, view 0xffff6464, sequence white as the
AABB (0x18052e4f0) of the box through the root-motion transform +0x340 / +0x350, not the Model Rotation; each then its RGB dimensions 0x180b0e970; ModelDocBounds.tsx, BoundsDimensions.tsx); Behavior: autoRecompileOnExternalChange
+0x150, autoPropertyEditorLabelColumnSize +0x151, showModelModifierWarnings +0x152,
deltaAnimPreviewOverBindPose +0x153.
Skeleton (0x18011bc90, group `Skeleton`): showSkeleton +0xf0 = **0** (F6, 0x18023b090 → 0x18024c2d0),
showBoneLines +0xf1 = **1**, showBoneNames +0xf2 = 0, showClothBones +0xf3 = 0, showBonePositionsLabels +0xf4,
showBoneOrientationLabels +0xf5, boneLabelsParentSpace +0xf6, showBoneEnds +0xf7, showAxisOnAllBones +0xf8 = 0;
boneAxisSize +0xfc = 1.0; boneEndSize +0x100 = 0.3; boneLineThickness +0x104 = 1.0; "Bone Name Filter:" text.
Cloth (0x18011d8a0, ToggleClothDisplay): showCloth +0x9b = 0 … (the refresh 0x18011f320 sets it to 1 when the popup
opens). clothColor +0xc0 0xffdcdcc8 is the cloth colour; +0xc4 0xff508ce6 / +0xc8 0xff2864aa are clothCollider0Color /
clothCollider1Color, the range a cloth-collider shape's hashed colour is picked from (not "cloth colours").
Widget → setting (from the build's slots): Self Collision +0x9a, Simulated Cloth +0x9c + combo +0xa0 ("-----------------",
"Enabled", "Goal Strength v2", "Goal Damping v2", "Vertex Set"), Particle Collision Spheres +0xa4, Stray Radii +0xa5,
Animated Goal +0xa6, Trajectory Trails +0xa7, Goal Tween: +0xb4 (0..1), Secondary Constraints +0xa8, Surface Normals
+0xb8, Volumetric Clusters +0xb9, Wireframe +0xa9, Reset Sim on Loop +0xba, Sim on Pause +0xbb, Hide Cloth Render
Tris +0xbc, Ignore Treadmill Motion +0xcc, Collide with Ground +0xcd, "∇SDF" +0xce (same row as "...Debug" =
OnClothOtherDebugViz, no setting found), Wobble Preview +0xd0, Preview Pane Realtime Update +0xd1, Restore Sim State
After Reload +0xd2, X-Ray: +0xac (0..1), Pressure: +0xb0 (0..1), colours Cloth +0xc0, Color 0 / Color 1 (Collider)
+0xc4 / +0xc8.
UV map (0x180121db0, group `UVMap`): drawGrid 1, drawTileGuides 1, drawTextureBackdrop 1, textureTiling 0,
textureOnUVs 0, shadeReversedFaces 1, gridSubdivisions 16, wireframeOpacity 255, snapshotImageSize 1024,
interiorLineColor 0xffdcdcdc, borderLineColor 0xff00ff00, reversedFaceColor 0xff00dcdc.
Selection/Animation: lassoSelectIntersecting +0x24 = **1**, showAbsoluteFrameNumbers +0x25 = 0,
previewAnimationEvents +0x27 = **1**, limitPlayback +0x28 = **1**.

### 4.1 Helpers (CModelDocHelperManager, one CModelDocHelper_* per node type) [D/S]
Render entry for every helper = IToolRenderCallbacks slot 2 = 0x180050230: skipped in UV-map mode (9) unless the
pass belongs to the preview; pass type 4 → helper vf 0x90, else vf 0x88.
- **Attachment** (vf 0x88 = 0x180054320): size = world size of **24 px** (60 px when selected, state bit 2) at the
  attachment (0x180b1af50); matrix scaled by +0x20c; three axis arrows along X/Y/Z of that length, head radius
  size·0.25 (0x180b10630, tint 0xffffffff); name label, font 12, colour 0xffc8c8c8 normal / 0xffe0e0e0 hover
  (bit 0x20) / white selected. [D 2026-12-16] The arrows are white 3-sided capped tubes (0x180b10630(ctx, 0, axis·len,
  len·0.25, 3, caps 1, 0xffffffff, shaded 1, mode 0)), built and shaded in the attachment's matrix space, drawn after
  the axes and the influence lines in mode 0x1f = flags 0x10: fill_vertex_color.vmat (0x180b23c30), opaque,
  D_NO_ZTEST, back faces culled, no D_SHADED; the pick target 0x180b0c250 / 0x180b170b0 around them only tags them for
  picking. Port: `md-helper-geometry.ts` attachmentPrisms, `ModelDocHelpers.tsx`. Influence lines 0x180055280: colour
  +0xfc = 0x806060ff from the ctor 0x1800540f0 with red (int)(weight·191) + 0x40; [D 2026-12-23] the influences
  (0x180055460 → 0x18091ed90, identity object transform), the lines to the influence bones (mode 7 at 0x40, mode 6 at
  0x80, the 5 px circle at 0x60) and the matrix scale +0x20c are ported: `md-attachment-helper.ts`.
- Bone vf 0x88 = 0x1800562a0: MODELDOC_PREVIEW_TOOLS.md §14.3. Box 0x180051440 — not decompiled.
- Types (CModelDocHelperType_*): Anim, AnimFileReference, Attachment, BodyLocations, Bone, Box,
  BreakPieceExternal, Capsule, Cloth{Chain, ChainHinge, EffectWind, Element, MorphLayer, NodeBase, NodeDynamics,
  NodeStatics, NodeTrajectory, Particle, Plane, ShapeSDF, SimdRod, VertexMap}, Cylinder, FoliageVertexNormals,
  Foot, FootCycleOverride, HandPose, IKChain, IKChainJoint, IKJointConstraint_Hinge/Plane, JiggleBone,
  KeychainMarkup, Line, LocatorAxis, LocatorPhysicsHullPoint, Mesh, MeshFileReference, MeshOpSelectByLasso,
  MeshOpSelectFaceByTrace, MeshOpSelection, MeshOpVertexTransform, MeshStreams, MirrorPlane, NPCPhysicsHull,
  NodeName, PhysicsJoint{Conical, Null, Prismatic, Revolute, Spherical, Weld, Wheel}, PhysicsPreview,
  PhysicsPreviewRenderMesh, PrimitiveList, SkeletonFileReference, Slice, Sphere, StickerMarkup, TextureGenerator,
  UVMapCylinder, UnitQueryCapsule, WeightList. Transform-carrying ones derive from
  CBaseModelDocHelperWithTransform (IToolManipulatorTarget → gizmo); shapes from CBaseModelDocHelperShape.
  The ported ones and the ones that are not: MODELDOC_PREVIEW_TOOLS.md §14 and §14.23 (one vf 0x88 each; each
  CModelDocHelper_X has a 23/25-slot main vtable in inv_modeldoc_editor.json RTTI; render = its slot +0x88).

## 4c. The UV Map View and the Stream Visualizer (2026-12-24, modeldoc_editor.dll 20261124) [D]

Both read the document's **source meshes** (the DMX / FBX / OBJ / SMD files after import filter, scale, rigid skin and mesh
ops), never the compiled model. So body groups, hidden pieces and LODs play no part. The mesh a node's
MeshFileReference helper holds, per class: `mesh-source/md-node-mesh.ts`; its streams: `md-dme-streams.ts`, `md-mesh-streams.ts`,
`md-meshopt-tangents.ts`. Neither view has been seen in a browser yet.

**UV Map View** (view mode 9; settings session +0xee8 .. +0xf14). Renderable draw 0x180263440.
- Meshes 0x18023a000: every RenderMeshFile's mesh with faces; when one of them is selected or above the selection, only those.
- Layout 0x1802620e0 / 0x1802612b0, per mesh: the channel's stream (corner set first; else the first type-10 stream), the faces of
  the chosen material (0x180260e50: the entry's name through the DefaultMaterialGroup 0x18023a690 / 0x180791600), each
  triangulated (0x180572460), so a quad's diagonal is a line too. An edge met twice with the same vertices and UVs is interior,
  else border; −0 is 0. Reversed: 0 < (v2 − v0)(u1 − u0) − (u2 − u0)(v1 − v0). z: lines 0, reversed faces 1, texture 2.
- Order: texture, grid, reversed faces, interior lines, border lines. Grid 0x180262bf0: checker cells of 0..1 (gridSubdivisions a
  side, none for 1) 0x0affffff, 32 x 32 tiles from (−16, −15) 0x03ffffff, axis lines at v = 1 and u = 0 0x32ffffff.
  Alpha 0x180262350: lines = opacity, reversed = opacity / 3.
- Texture 0x180262480: only with one chosen material. The material's lit picture on its preview plane, made by assetpreview.dll
  0x1800262f0 at the representative texture's size (≤ 4096): over 0..1, tiled over the 32 x 32 tiles, or on the faces only.
  A material previewed on a model, or a sky, has none. Port: `features/models/material-plane-*.ts`, in a worker.
- Mode 9 draws no scene object: 0x180103fe0 clears the attribute 0xfc61280c, read by 0x180b4fd00.
- Combos 0x1801231a0, 0x180123540; the two texture settings exclude each other 0x180124040, 0x1801242d0. A kept filter that leaves
  the list becomes "all", a single material is always chosen (0x180235610).
- Snapshot 0x180124b80 / 0x180263030: black, antialiased; each segment moved into the tile its middle lies in, unless an end leaves it.
- Valve's own exports often have v in −1..0: such a layout sits one tile above the 0..1 square.
- Port: `source-views/uv-*.ts`, `components/ModelDocUvView.tsx`, `hooks/use-uv-*.ts`.

**Stream Visualizer** (settings session +0xeb8, not saved; `source-views/stream-settings.ts`).
- Provider 0x1802324c0: the selected node's helper with a mesh, else the one above the selection; two of a kind: none. The popup
  lists its streams (0x180b7bd40: corner streams by kind, then vertex streams, the position one included) and bones 0x180b7bcd0.
- Drawn 0x180b7da80 by **every** mesh-file helper whose state has a bit of 0x217 (0x18008b4e0), not by the provider only; not a
  ClothProxyMeshFile, nor a physics file while Hide Source Mesh is on, nor in the UV view.
- Colours 0x180b7a7e0 take the low byte of trunc(v · 255), unclamped; Component: grey; a colour stream has no components: black.
  Relative Vector 0x180b7ca70: lines 0xff808080 → 0xffffffff of v · scale. Bone weight 0x180b7a540: R = ~b, G = b, black for 0.
- Triangles 0x180b7c5b0 (opaque, back faces culled), or points 0x180b7bec0 (circle, 4 px, no depth test). Texts 0x180b7d450,
  0x180b7d850; "*** No stream '%s' to visualize on mesh." at (200, 200).
- Popup 0x18011f840 / 0x1801205e0, rules 0x1801215f0, change 0x180121410 (stores the mode and both names, the bone combo's
  placeholder text included). Port: `source-views/stream-*.ts`, `components/ModelDocStreams.tsx`, `StreamTexts.tsx`.

**Particle snapshots** (CModelDocHelper_MeshStreams, vtable 0x181378d10; built by 0x18069d290 for VSNAPFile and VSNAP).
- Update 0x18008dc30: a VSNAPFile's file after its modifiers, extracted by 0x1806a33a0 → 0x1808668a0 with the bones of the compiled
  preview's model. No text for a file that fails to load or has no positions: "Unknown Snapshot Extraction Error". `disabled` is not read.
- Extraction: corner streams become vertex streams 0x1805717d0; streams by name 0x180866790 (Maya's names too); keep and skin
  0x180867bd0; local_space_bone 0x180563850; degrees to radians 0x1808662d0; sort 0x180868420; bone names sorted 0x180868f80.
  `angle_streams_are_radians` and `cull_unskinned_verts` are read by none of these functions.
- Draw 0x18008c810 (any state but 0, not in the UV view): the error in red at (80, 80), or the stream list at (160, 50) and
  0x18008ca50: circles of size 3, normals 5 units long, rope 2 px, row numbers, range preview_start_index .. preview_end_index (not
  included). With the Stream Visualizer on they draw only where 0x180b7da80 answers 1. No pick, bounds or lasso.
- VSNAPEmpty (0x1808f3210) and VSNAPParticle (0x18069d650) make a snapshot in the compile only; a particle shows its locator.
- Port: `mesh-source/md-vsnap-*.ts`, `source-views/snapshot-draw.ts`, `hooks/use-snapshot-draws.ts`,
  `components/ModelDocSnapshots.tsx`. Checked against the dll: `tools/re/meshutils/snapshot_extract_emu.py`.

**Not closed**
- Snapshots: a changed source file is read again only
  after an edit of the node; the emptied VSNAP node's own mesh is not in a .vmdl's text.
- The values UV Map Planar, UV Map Planar Custom and Assign Vertex Pivot Data write: the stream they name is left out.
- A mesh op whose result is not ported, and GroomMeshFile: the node has no mesh, so it is missing from both views.
- The Mesh, RenderPrimitive and VSNAP (not VSNAPFile) helpers' meshes: the Stream Visualizer lists "No Streams" for them.
- 0x18008b4e0 draws the source mesh itself (0x180b78ea0) without the visualizer and after relative vectors, and its normals /
  tangents / bent normals: not drawn here.
- md-meshopt-tangents.ts is checked by its properties, not against vectors taken from the dll.
- The backdrop is drawn in 256-pixel parts: a program that reads screen positions (ui, decals) may differ at their edges.
- 0x18023a000 walks the helper list (+0xb68); here the document order stands for it.

## 5. Manipulation [D]
- Mode session +0xba8: **0 Selection, 1 Translate, 2 Rotate, 3 Scale** (0x180232680, bound values from
  0x180220490); a mode ≠ 4 also ends a mesh-op mode (+0xcb0). Fires ModelDocEvent_ManipulationModeChanged_t.
- Space session +0xbac: 0 world / 1 local (0x180232830); ToggleManipulationSpace Tab (0x1802327b0) flips.
- Gizmo size: Shrink Ctrl+NumSub (0x180232710 → 0x1804b36e0): `hammer_gizmo_axis_length` = max(v·0.6, 10);
  Enlarge Ctrl+NumAdd (0x1804b1e00): min(v·1.4, 400); then refresh the active gizmo.
- Gizmo helpers: CTranslate/CRotate/CScale/CBoxScale/CPivotTranslateGizmoHelper (shared with Hammer; cvars
  hammer_gizmo_axis_scale, hammer_gizmo_line_thickness, hammer_gizmo_2dscale, gizmo_rot_max_dist,
  toolscene_gizmo_algorithm, hammer_gizmo_rot_inflate). Other manipulators: CToolManipulatorDegrees / Direction /
  Radius / VectorMove / Weight / PoseParam (MMouse "PropertyManipulation", Shift fast, Ctrl slow).
- Tool_Selection (0x180253070): LMouse Select / BoxSelect / MoveManipulator, MMouse LassoSelect, Shift add,
  Ctrl remove (and Ctrl = MoveManipulatorModifier), Esc DeselectAll; cursors `cursor_lasso_box.png`,
  `cursor_lasso.png`, `cursor_crosshair.png` (0x180251420). Tool_Picker: LMouse Pick / LassoPick, Esc cancel,
  cursors `cursor_picker.png` / `cursor_picker_invalid.png`. Tool_VertexAttachment: LMouse CreateAtVertex.
  Pick ranking / helper hit tests: MODELDOC_PREVIEW_TOOLS.md §3 and §8.2 (port: preview-tools/scene-trace.ts, helper-pick.ts).

## 6. Timeline and animation preview [S/D]
- Animation Controls dock (CQModelDocPreviewAnimControls, 0x180130140): buttons Jump To Start
  (common/control_first_sm), Step Back (control_step_rev_sm), Play/Pause (control_play_sm / control_pause_sm),
  Step Forward (control_step_fwd_sm), Jump To End (control_last_sm), Loop (common/control_loop,
  ToggleLoopAnimation), Force Bind Pose (bind_pose), Simulate All Physics (physics_simulation, Shift+P),
  Simulate Selected Physics (physics_simulation_selected, Ctrl+Shift+P), Toggle Cloth Sim (cloth_simulation,
  Shift+C), Delta-anim-over-bind-pose (delta_anim_over_bind_pose); "Pose Parameters" with "Reset Pose Params"
  ([D 2026-12-16] OnResetParams, metacall 0x180047f20 slot 0: each row whose pose value +0x68 is not 0.0 gets
  FUN_1801b9f60(node, 0.0, 1): the value, ModelDocEvent_PreviewPartsModified_t (rows refreshed by 0x1801315b0), the
  model's pose parameter FUN_18091b590);
  animation rows with radio "controls which animation is active on the timeline", "Show on timeline",
  "Current frame", weight.
  [D 2026-12-23] row 0x180132500: radio, combo, weight slider 0..100 (value / 100.0f), weight edit ("%.3f",
  unclamped), "Current frame" label floorf(last · cycle + 0.1f); a named slot at weight 0 is Qt::red; refresh
  0x180133170, writes 0x1800481c0 → 0x1801ee230 / 0x1801ed4b0 → 0x1801eda00 (preview/sequence-slot-model.ts).
- Keys: Space toggle, Shift+Left/Right step (handlers 0x180237620 / 0x180237740, registered for two input
  phases), Ctrl+Shift+Left/Home start, Ctrl+Shift+Right/End end; Playback_Play 0x180237460, Pause 0x1802374f0,
  Toggle 0x180237570, Restart 0x180237940, Faster/Slower (no handler in this build: `_guard_check_icall`).
  [D 2026-12-23] StepBack: x = cycle · last; x − floorf(x) > 0.1f → floorf(x), else (floorf(x) + last) % (last + 1).
  StepForward (not with last = 0): (floorf(x + 0.1f) + 1) % (last + 1). Both seek to clamp(frame, 0, last) / last and set
  session +0xcb8 = 1. Play and Toggle do nothing while +0xcb0 ≠ 0 or +0xcb8 > 0. `preview/playback-commands.ts`.
- **Speed** (CQModelDocPreviewAnimSpeedControl 0x180133d50): label "Speed ", editable combo **.1, .25, .5, 1.0
  (default index 3), 1.5, 2.0**, QDoubleValidator 0..100, 2 decimals; slider range [0, 2].
- Timeline dock (CQModelDocEditorTimeline 0x18010c0f0, QMultiTimeline): zoom_in/zoom_out buttons; Left/Right
  scrub one frame, Home/End; MultiTimeline LMouse drag, RMouse pan / context menu, Ctrl+wheel zoom, Shift
  multi-select, Ctrl toggle, header LMouse scrub; "Animation: %1"/"(None)"; add AnimEvent / LocalHierarchy /
  IKLock. Items, drags, keys and the pose player behind it [D 2026-12-25]: I_CLOSED_G38_MODELDOC_PLAYBACK.md,
  read again in I_CLOSED_G39_PLAYBACK_RECHECK.md.
- [D 2026-12-16] Rows (0x18010b230 → FUN_18010eda0(child, list, 2) → FUN_18010edc0, row text 0x18010b930): the
  AnimMarkupBase nodes below each target in pre-order; an item only when vf 0x290 ≠ 0 (12 classes, the rest
  0x180032100); text = the parent's name under a Folder (vf 0x188: only CModelDocFolder), else the type name (vf
  0x100 +8) [":" + game_class / event_class], + " (disabled)" when the node or an ancestor is disabled (FUN_1805f5ba0);
  one row per exact text (FUN_180a5fe00), colour FUN_180b98e20 (MurmurHash2 seed 0x3501a674) or grey (100,100,100).
  Port: `timeline-model.ts` timelineRows / stringColor; item frames (vf 0x290) and the widget 0x180a5e0c0:
  `timeline/`.
- Clip browser ("Clip Preview", "Filter on Skeleton"), Morph Explorer ("Enable Manual Slider Control",
  Random / Zero / One, "Show Advanced Options", morph rules, 0x180136990).

## 7. Game preview tools (brief) [S]
CQModelDocEditorGameControls (0x1800d7db0): "Preview Map:" from presets `game_preview_maps`
(editor/toolscene_lighting_de_dust_day), "Entity:" from `game_preview_entities` (prop_physics, prop_dynamic,
prop_ragdoll, npc_furniture, generic_actor), Launch / Stop Game Preview, Quicksave / Quickload; tools Grab
(LMouse, Shift rigid), Shoot (weapons from `available_weapons`, "Custom:"), Spawn (refuses prop_static). It runs
the real game with map `modeldoc_editor_preview_model` (0x180257bf8) — no browser counterpart.

## Open gaps
(Closed in the preview-drawing pass, see "Preview drawing pass" below: helper shapes and colours, Smooth camera,
CameraLookAtSelection, the bounds with no model, the model-bounds colours.)
- Bone / skeleton lines: ModelDoc's preview makes no CToolSceneSkeleton (MODELDOC_PREVIEW_TOOLS.md §8.6); bones are drawn by the
  Bone helper (§14.3 there).
- Ground plane draw: closed in gap pass 2 (CToolRenderableGroundPlane 0x180b37640 / grid 0x180b37130 / treadmill
  0x180b37f40; port preview/md-ground.ts). The treadmill velocity [D 2026-12-23]: 0 at the start of
  each think 0x180228410, then the anim tick 0x1802277f0's root motion (`preview/preview-player.ts` `ground`).
- "Source Content View": closed, §1.1.
- FocusCameraOnCursor tail; CameraLookAtSelection 0x180b95fa0; Smooth camera 0x180b4b5e0; selection pick ranking.
- The model instance's bounds with no compiled model (0x1801f0b00 → vf 0x18 0x180b431e0 → 0x180b300b0: the scene
  object's +0x18 / +0x24, writer for a null model not found).
- Model bounds colours (0x18020f960 / 0x18020fcc0), SceneHUD text layout (0x18025ad10 / 0x18025a820: §8, ModelDocStateHud.tsx).

## Helper table (gap pass 2, builders calling 0x1805eb980 with a KeyValues block) [D]
Helper ctors default draw_surface = 1, draw_wireframe = 1, is_cloth_collider = 0. Per class (builder): CModelDocHitbox
(0x180806a90, box hitbox_mins / hitbox_maxs), HitboxCapsule, HitboxSphere, PhysicsShape_Sphere / Capsule / Box /
Cylinder, ClothShapeBox / Capsule / Sphere, RenderPrimitiveBox / Sphere, BoundsView / Hull, Attachment (0x1805d0180).
The full key table is in web/src/features/modeldoc/preview/md-helper-table.ts. Shape colours 0x180051520 (bytes R,G,B,A):
hovered fill 0x4080ff80 / wireB 0xc080ff80 / wireA 0x6080ff80; selected 0x4040e0e0 / 0xc040ffff / 0x6040ffff; default
white fill at α·16/255, wireB (ff,ff,ff,0x80), wireA (ff,ff,ff,0x18). Passes: wireA mode 7 (shows through), wireB
mode 8 / 0x16, fill mode 0x13; attachment axes 24 px (60 px selected), pass 1 mode 7 α 0x30, pass 2 mode 3 α 0xff.

## Preview drawing pass (branch md-preview-draw, 2026-12-13) [D]
Ported 1:1 in web/src/features/modeldoc (address next to each piece in the code):
- **Compiled model**: the preview draws the compile's `.vmdl_c` through thumbsrv `compiled=` (the compile writes the
  document's materials and textures loose into `game/csgo`, served by CompiledModels.cs's loose fallback) and
  `/modelparts` (skeleton bind pose, bone spheres, PermModelInfo_t, LOD 0 attachments / hitbox sets). Bone-parented
  helpers (parent_bone, translation_only) are placed from the bind pose through the instance matrix (Model Rotation).
- **Framing bounds 0x1801f0b00**: bone spheres, else the render meshes' union through the instance; no model → a
  point at the origin (the scene object's +0x18 / +0x24 stay zero: rebuild 0x180b311e0, ctor 0x180b29500).
- **Helper tessellation**: wire sphere 0x180b15330, solid sphere 0x180b14ce0, capsule frame 0x180b0dad0, wire capsule
  0x180b15790, solid capsule 0x180b0cfc0 (hemispheres 0x180b0c790 / 0x180b0cc30), rings / wire cylinder 0x180b167c0,
  shaded tube 0x180b10630 mode 0, wire box 0x180b0eef0, solid box 0x180b14940 (preview/md-debug-primitives.ts).
- **Helper state 0x18022f980** (md-helper-state.ts): bit 1 visible (Show All class keys +0xc18, Lock Visibility set,
  not disabled), 2 selected, 4 parent selected, 8 ancestor selected, 0x10 a descendant selected, 0x200 Source Content
  View class (info +0x99). Show All toggles: Attachment, HitboxBase, the three constraint keys, JiggleBone, ClothShape,
  BasePhysicsJoint, BasePhysicsShape. Lock Visibility 0x18022d9a0.
- **Attachments**: width 2 when selected or hovered, else 1 (pixel-wide lines); 60 / 24 px through 0x180b1af50;
  labels " name" 12 px, colours c8c8c8 / e0e0e0 hovered / white selected.
- **Bounding Volumes** (CModelDocEditorModelBounds render 0x18020f960): hull m_vHullMin/Max 0xff6496ff, view
  m_vViewMin/Max 0xffff6464 (untransformed), active sequence white (0x18091df20: the active slot's sequence, else
  sequence 0, its vf 0xc0: per bone the animation's m_vecBoneWorldMin/Max grown by the mesh bones' sphere radius,
  animationsystem 0x180079bd0; the meshes' union without those; thumbsrv ModelSequenceBounds.cs), through
  the root-motion transform); wire box in mode 0x14; drawn when set and the mode is not 9.
- **Smooth Camera** 0x180b4b5e0: per-frame quaternion blend with the polynomial weight, pivot lerp at the orbit
  distance scaled by 0x180528d00, t = clamp(avgDt·5, 0.05, 0.5) (0x180b47b90, last ≤ 10 paint times); a view-mode
  change snaps (+0xeae); off in view kind 9.
- **Tone Mapping** (gameinfo `tonemapping` 1): None / Auto / Override → +0x60, slider −3..6 → +0x64 = powf(2, v);
  exposure 0x180b47bc0 on the tool scene view's CTonemapSystem with {0.25, 4, 1, −1, −1, 100} (ctor 0x180b4d7f0);
  the popup's 250 ms timer follows Auto. Settings ctor 0x1802440b0 zeroes +0x60 / +0x64; the save 0x180247e30
  writes both.
- **Background**: AssetPreviewSystem `background_color` (default 60, 60, 60, 0; vf 0xd8 / 0xe0) → SetClearColor
  0x180b542f0 each paint; "Pick Global Background Color" keeps the alpha; Show Skybox (+0x32 → widget +0x296a) is the
  render attribute 0x987b4595 (off in the inset). SetClearColor stores bytes / 255, not decoded, so a background of 60 shows as about 132
  after the tonemap (`toolscene-post/clear-color.ts`) [D 2026-12-24].
- **Attachment camera inset**: pick 0x1801043f0 (selection: an Attachment's first camera child (0x180105650 flags 2),
  or a selected camera and its Attachment parent; else combo mode 1's handle), 0x180b4a010 (fov +0xb8, aspect
  max(w,1)/max(h,1), preview_scale +0xc4, background_color +0xc8), paint 0x180b493c0 (w = W·scale, h = w/aspect, at the
  bottom-left, only when both > 10 px). Preview Camera combo 0x1801141e0; +0x70 / +0x78 are not saved.
- **First-Person Camera Preview** (+0x6d): the tick 0x180103c30 puts the camera at the origin facing +X each frame
  (0x180b97e80) and sets 16:9 content margins (0x180102b90); turning it off frames (0x180b96ae0).
- **+0xd50 / +0xd48** (0x1802349f0): the selected node's vf 0xb8 or an ancestor's vf 0xc0 asks for a source-content
  view (RenderMeshFile, RenderMeshList, RenderPrimitive*, Physics*File / *FromRender, SkeletonFile, Anim, texture
  generators, break pieces, sticker / keychain markup, PrecomputedTransmission*, DistanceFieldFromFile …; table in
  preview/md-selection-view.ts). With showModel 0 the model hides (0x1801ebc40). The HUD shows +0xd48, and only
  otherwise "ScaleSet %s Active For Preview" (0x18025ad10). [D 2026-12-23] The state frame 0x18025a820 (five 1 px outlines at insets 32..36, the
  text at (w / 2, h − 34)) and the order of its texts: `md-state-text.ts`, `ModelDocStateHud.tsx`. +0xd51 is set only by the legacy VMDL import 0x180229c90.
- **Cloth popup**: "...Debug" is a checkbox on +0xcf; the colour row is one HBox "Cloth" [Color] "Collider" [Color 0]
  [Color 1].
- **TogglePhysics / TogglePhysicsSelected** (0x1802379d0) and ToggleCloth are simulation toggles, not drawing toggles
  (no browser simulation); ToggleClothDisplay is the +0x9b flag (ported earlier).

Still open (exact reasons):
- Skeleton draw: closed. The preview holds no CToolSceneSkeleton node (MODELDOC_PREVIEW_TOOLS.md §8.6). [D 2026-12-16] The Skeleton popup's
  "IK Display" section has no widgets: build 0x18011bc90 ends with an HLine frame (height 20) and the label; the
  layout is a local; the popup vtable 0x181394180 has only the build (+0x48) and refresh 0x18011ccf0 (+0x50).
- [D 2026-12-24] Stream Visualizer / UV Map combos, their draws and Copy UV Snapshot: §4c. They read the source meshes, not
  the compiled ones (the earlier note here was wrong).
- [D 2026-12-23] Auto exposure's luminance: the pipeline's histogram pass over the finished scene colour
  (BUILD_TONEMAP_MISC.md §2.6; gameinfo maps "Tools" to "CSGO"), `tonemap/luminance-histogram.ts`.
- [D] Pan trace 0x180b95160: the scene trace 0x180b4ae10 with mask 0x10000 (MODELDOC_PREVIEW_TOOLS.md §8.2), ported in
  preview-tools/scene-trace.ts and used by PreviewPane.tsx cursorTrace.
- [D 2026-12-23] The attachment's prism tubes (mode 0x1f) and the influence lines 0x180055280 are both drawn (§4.1).
