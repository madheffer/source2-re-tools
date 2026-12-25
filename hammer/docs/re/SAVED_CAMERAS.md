# Saved cameras and camera navigation

hammer.dll, reversed in Ghidra on build 20261112 (ReVa); addresses below are **20261112** with the 20261124 one
after a slash where it differs (`tools/re/fnmap.py`: Hammer core keeps its addresses; CMapSavedCamera 0x180a6…,
CBindableCamera 0x1814a…, 0x18089f…, 0x1807d6… and 0x1813175… are 0x10 lower in 20261124). Names:
`tools/re/names/manual_cameras.json` (20261124 addresses).

Tags: [D] read in the decompile; [I] inferred or a browser substitute, with the reason; [O] open. Open items: none
of the saved camera / camera command behaviour; where the browser itself differs is listed in §9.

## 1. Commands and keys

| context | command | key | handler |
| --- | --- | --- | --- |
| HammerEditorSession | CreateSavedCamera | Ctrl+Alt+K | 0x18014ac60 |
| HammerEditorSession | JumpToSavedCamera1..9 | Shift+F1..F9 | 0x18014ad70 (arg = slot) |
| HammerEditorSession | CycleAllSavedCameras | Shift+F12 | 0x18014b2c0 |
| HammerEditorSession | Center2DViews | Ctrl+E | 0x18013f0b0 → 0x1801472f0 |
| HammerEditorSession | CycleViews / CycleAndFrameViews | Ctrl+Space / Ctrl+Shift+Space | 0x18013fd90 (arg 0 / 1) |
| HammerEditorSession | ActivateViewUnderCursor | Alt+LMouse | 0x180070df0 (empty) |
| HammerEditorSession | GotoCoords | — | 0x18013f310 |
| HammerEditorSession | AlignCameraToSelection / AlignSelectionToCamera | — | 0x18014c150 / 0x18014c3e0 |
| HammerEditorSession | AttachViewToObject / AttachObjectToView / DetachObjectFromView | — | 0x18013e700 / 0x18013e580 / 0x18013e680 |
| MapView | SnapCameraToTargetUnderMouse | Shift+Alt+A | 0x180172e60 |
| MapView | DetachViewFromObject | Ctrl+Backspace (required flags 4) | 0x180179d10 |
| Camera | IncreaseMoveSpeed / DecreaseMoveSpeed | MWheelUp / MWheelDn (required 4) | 0x1814a5380 / 0x1814a5370 |
| Camera | ResetMoveSpeed | MMouse (press, required 4) | 0x1814a6f30 / 0x1814a6f20 |
| Camera | ZoomCameraIn / Out (required 8), ZoomAllCamerasIn / Out | MWheel / Ctrl+MWheel | 0x1814a61c0 / 0x1814a61b0 |
| Camera | ToggleLockCameraHeight | Ctrl+L | 0x1814a4790 / 0x1814a4780 |
| Camera | MouseControlCamera3D_Toggle | Z (required 2) | 0x1814a5610 / 0x1814a5600 |
| Camera | CameraLookAtSelection | Ctrl+Alt+A | 0x1814a5470 / 0x1814a5460 |
| Camera | HorizontalStrafeCamera / VerticalStrafeCamera / MouseLook3D | Shift / LMouse / Shift | modifiers 0 / 1 / 2 of the camera's commands |

[D] bindings.json / keybindings.json.

## 2. CMapSavedCamera

Factory 0x180a61ba0 / 0x180a61b90, alloc 0x4c0, vtable 0x1817af698, base CMapTransform. [D]

| offset | attribute | type | default |
| --- | --- | --- | --- |
| +0x498 | cameraName ("Name", "Optional label shown in the Saved Cameras panel.") | string | "" |
| +0x4b8 | view type ("Viewport Type", ESavedCameraViewType 0 3D, 1 2D Top (X/Y), 2 2D Front (Y/Z), 3 2D Side (X/Z)) | enum | 0 |
| +0x4a0 | fov ("Field of View", 1..179; setter calls vf 0x760(1)) | float | 75 |
| +0x4bc | zoom 2d ("2D Zoom", hidden for 3D, 0x180a668e0) | float | 1 |
| +0x4ac | use for thumbnail ("Use for Asset Browser thumbnail", setter 0x180a66b30) | bool | false |
| +0x4ad | show_editor_objects ("Show editor objects in thumbnail", hidden unless thumbnail) | bool | true |
| +0x4b0 | hotkey ("Hotkey": "No hotkey", "Camera 1".."Camera 9" from 0x180a66370; setter 0x180a669d0) | int | 0 |
| +0x4b4 | jump order (0..99, setter clamps ≥ 0, hidden with no hotkey) | int | 0 |
| +0x4ae | visible across prefabs | bool | false |
| +0x4a4 / +0x4a8 | frustum near / far (no attribute) | float | 8 / 512 |

- Embedded properties (vf29 0x180a638e0 / 0x180a638d0, `hammer_embedded_properties`) in the order above (name, view
  type, fov, zoom, thumbnail, show editor objects, hotkey, jump order, across prefabs), after CMapNode's block. [D]
  The enum is written as an int [D 2026-12-11: the same `hammer_embedded_properties` path writes CMapSmartProp's enum
  properties (disableShadows, bakedLigthtingMode, lightmapScaleBias, collisionMode, each with its choice list in
  AddToolAttrs 0x1809ce390) as `int` in all 1219 v40 corpus elements].
- Setters: hotkey clamps 0..9; a new non-zero slot that other cameras of the world share gets jump order =
  max(theirs) + 1. Thumbnail on turns it off (with an undo mark) on every other camera of the world. [D]
- vf123 CopyFrom copies all fields; vf187 0x180a62020 display name = cameraName or "Saved Camera"; vf188 bounds ±8;
  vf92 → +0x4ae; vf130 PassesCameraFilter false (filter bit 10); vf136 always editor-only; vf250 attaches the
  helper "savedcamera_frustum". [D]

### 2.1 Drawing (vf2 0x180a62060 / 0x180a62050, on the +0xd0 sub-object)

Only in a 3D view (0x18141e1e0) and while visible. First the pick shape, a ±8 box (0x181418eb0) in mode 0x1f under the
node's pick target; that mode and the target end before the model, which picks nothing [D 2026-12-24]. Then primitive
id 1 of the render context's model table (models/editor/camera.vmdl), tint white also when selected (the selection
shows through the stencil 0x18085f5a0 gives), bounds
±8, under the node matrix, unscaled. Alpha = (1 − clamp(16 − max(d − 16, 0), 0, 16) / 16) · 255 · (normal pass ? 1 :
0.25) with d the view camera's distance to the origin; nothing at alpha 0. Outside the normal pass it draws only with
+0x3de. [D]

### 2.2 CSavedCameraFrustumHelper (factory 0x180a63850 / 0x180a63840, vtable 0x1817b0108)

CFrustumHelperBase (vf2 0x1807d66e0 / 0x1807d66d0) with vf70 fov → +0x4a0, vf71 near → +0x4a4, vf72 far → +0x4a8, base
aspect 1.0 (0x18017ce40), colour 0x80808080 (0x1807d64d0), not wire. Near and far rectangles and the 4 sides, each
filled at alpha × 0.5 with a white outline, then a white line origin → near; skipped in the view attached to it
(scene vf 0x88); drawn only while selected (vf47). at_a0 vf4 0x180a66e70: IViewAttachTarget::GetViewTransform =
origin +0xa0, angles +0xac, fov when ≠ 0; vf3 the display name. [D]

## 3. The camera list (FUN_180a655e0)

Every CMapSavedCamera of the active world (FUN_1803cc970(world, list, 5)) plus, from the document's prefab worlds
(doc+0x88 type 2), cameras with +0x4ae whose world is a parent or child of the active one (FUN_1808667c0), each entry
with its instance path. Sorted (FUN_180a66c80, comparator FUN_18023ecb0): hotkey with 0 as 10, jump order, display
name (V_stricmp_fast), original index. [D]

The cameras are first collected into a set (unique), then each one is listed once per instance path
(FUN_180861040(camera, paths, 0), the 0x58-byte path records that walk up every target and its referrers): a camera
inside a closed instance target is listed once per instance (placed through it, FUN_180a66800 with the path) and not
in place; a prefab map's camera once per prefab reference. The panel starts the suffix of a camera listed more than
once with "i/n ". [D] Port: `saved-camera-rows.ts` takes the port's instance copies (the same paths,
INSTANCES_OVERLAYS.md) for those entries: the cameras outside closed targets, then the camera copies; a copy whose
source is a prefab map's node needs "visible across prefabs". A prefab map is the document's child world; the
parent case (the active world is an open prefab) is the session document itself, whose cameras are already
listed.

## 4. Going to a camera

- CreateSavedCamera 0x18014ac60: view = view manager +0x48[0] (MRU head) when +0x40 ≠ 0, else FUN_180182440 (first
  visible 3D view, render mode ≠ 9 preferred); FUN_180a637a0 new camera; FUN_18017a7b0(view, cam): view type
  0→1, 1→2, 2→3, 3D→0; zoom = camera zoom; origin = the 2D view's centre unprojected (FUN_180170f00 at w/2, h/2) or
  the 3D camera origin; angles = camera angles (FUN_181421e30); FUN_180a1f9e0 sets the transform; undo "Create Saved
  Camera", added (0x1808794d0), marked new, selected. [D]
- JumpToSavedCamera<n> 0x18014ad70: the sorted list filtered to hotkey n; view = the first in mgr+0x58 whose vf 0x18
  is true, else +0x48[0]. vf 0x18 is CMapView 0x18016b360, `+0x80 != 0`; +0x80 is written only by
  CMapViewMgr::SetActiveView 0x180182270 (every view's +0x80 = it == view, and the view moves to the front of
  +0x40/+0x48), so it is the most recently activated map view (TOOLBAR.md App. G). [D] CycleAllSavedCameras 0x18014b2c0: the whole list → FUN_180182a40. [D]
- FUN_180182a40(mgr, list): with more than one entry, the view's point (3D origin; 2D unprojected centre), the nearest
  entry by squared distance (strictly less replaces), and when that is ≤ 1.0 the next one, (i + 1) % n. [D]
- FUN_180182910(mgr, view, cam, path) (also ActivateObject and the panel): target view type 1→Top 0, 2→Front 1,
  3→Side 2, 0→3D 3; a view of another type is switched (pane container Cmd_2D_Top_etc(pane, 0, t, −1), else
  SetViewType(view, t, −1)); FUN_180a66800 world origin / angles; 3D FUN_1814a70f0 (origin, pitch, yaw; roll
  dropped); 2D FUN_180171540 centre + FUN_1814a6f90 zoom (clamped [min(w, h) / 56755.84, +0xd90]). No animation. [D]
- FUN_180182790 (panel's view): the vf 0x18 view, else the first visible view (+0xd8, non-zero size) of the camera's
  type, else of its 2D / 3D kind, else the first visible, else FUN_180182440. [D]
- FUN_180182440: of the 3D views (+0x84 > 2), the first visible one (+0xd8, the tool camera's viewport non-zero)
  whose render mode (+0x88) is not 9 (GPU Path Tracing / Preview Lighting / Ray Tracing Visualization); else the
  first visible mode-9 one; else the first 3D view at all. [D]
- CMapView::SetViewType 0x18016e650(view, type, mode): 3D with mode −1 takes the view's last 3D mode +0x8c (−1 →
  6, All Lighting) and stores the mode it uses there; a 2D type with −1 takes 0; type 5 → 6, type 4 → −1. The
  first visit of a 2D type sets scale 0.25 (FUN_181422890); later visits restore the per-type state
  (+0x16c0 + type · 0x28: origin, angles, scale, …). [D]
- FUN_180171540(view, p): 2D only; p null → world bounds centre; origin = p − f · (dot(p, f) + 56755.84 · 0.5). [D]
- ToolSelection/ActivateObject 0x1803a6d50: the first hit's root; a CMapSavedCamera → FUN_180182910 on the view the
  double-click came from with an empty path. [D]

## 5. CBindableCamera

- Move speed (+0x20): ×1.2 max 10 / ×0.8 min 0.001, +0x1d = 1; reset → 1, +0x1d = 0. HUD FUN_1814a75e0: "Movement
  Speed: %0.*fx   [%s] to reset", precision clamp(1 − (int)log10(m), 0, 3), only while active and changed. [D]
- Cmd_ZoomCamera 0x1814a61c0: 3D dolly clamp(+0xd54, 1, 1e5) · 0.1 · dir · +0xd80 along forward (FUN_181422460),
  +0xd50 −= it (±1e5). 2D factor +0xd80 / 10 + 1, about the cursor point when scene vf 0x20 has one, clamped; ZoomAll
  then scene vf 0x18 → CMapView::vf3 0x1801799a0 sets it on every 2D view. [D]
- MouseControlCamera3D phase 2 0x1814a58a0: no modifier → FUN_1814a5060(cam, 1): yaw += −RotationScale · 0.4 · dx,
  pitch += RotationScale · 0.4 · dy (× −1 with Reverse Y). A modifier: sens (+0x14 / +0x18 from 0x1814a53d0: PanSpeed
  ≤ 8, or FUN_1814a4960) × multiplier: FUN_181422500 (column 1, left) by −sensX · dx; without the vertical modifier
  FUN_1814225a0 (the frame's up +0x238) by −sensY · dy, with it FUN_181422460 (forward) by that and +0xd50 −= it;
  lock height (+0xd7d) restores z. [D]
- 0x1814a53d0 (the pan sensitivity): when scene vf 0x38 is true it takes FUN_1814a4960 (the world distance one pixel
  covers at the depth under the cursor: a trace (vf 0x70), else the ray's hit on z = 0, then the ray through the
  cursor + (1, 1) on the plane through that point facing the camera, the offset along right / up), clamped to 8;
  otherwise scene vf 0x40 (PanSpeed for both). CMapView's vf 0x38 is 0x18009db60 (`return 0`), so map views always
  use PanSpeed ≤ 8. (The CMapView scene vtable is 0x181dfd700: vf 0x40 0x180179a50 PanSpeed pair, 0x48 0x180179a70
  RotationScale, 0x50 0x18016dca0 ForwardSpeedMax, 0x58 0x18016dcb0 TimeToMaxSpeed, 0x88 GetMapViewFromScene.) [D]
- Every CMapView owns its CBindableCamera (+0x500, built by the ctor 0x18016d3b0): the multiplier +0x20 and its
  changed flag +0x1d, lock height +0xd7d, fly +0x2a and the target distances are per view; the bind manager sends
  the camera commands to the active view's camera. [D]
- MouseControlCamera2D 0x1814a5830: pan (−dx / zoom, dy / zoom). [D]
- RotateAboutTarget3D 0x1814a5ae0: FUN_1814a5060(cam, MouseLook3D held): forward by |+0xd50|, turn as the mouse look
  does, back by |+0xd50|; with MouseLook3D it turns in place. The point is the camera's own, never the selection's. [D]
- PanCamera3D 0x1814a5c80: left by dx · sensX, the frame's up by dy · sensY; no multiplier, no lock height. [D]
- ZoomForwardBack3D 0x1814a6550: d = the larger of dx and dy (dy when equal) · +0xd80 along forward, +0xd50 −= it.
  ZoomForwardBack2D 0x1814a6480: k = +0xd80 · 0.005 · d, the scale × (1 + k), or ÷ (1 − k) for d < 0 (FUN_1814a6f90). [D]
- +0xd54 is written with +0xd50 by RefreshSceneSettings and the LookAt paths only: a dolly changes +0xd50 and leaves the
  wheel step as it was. Pitch is held to ±90 (0x181422730). [D] Port: `viewport/camera-drag.ts`.
- MouseControlCamera3D_Toggle 0x1814a5610: +0x2a toggles (turning on only while g_pToolFramework2 vf 0x198 is
  true or the interface absent: 0x1814a5634 returns on false; it is the setting allow_fly_mode_2, default 0, "Allow camera
  fly mode" in the Asset Browser); on begins the command 0xad4656 (= MouseControlCamera3D) through the bind manager (0x18130db90),
  off ends it (EndCommandsByHash); HUD Show(icon, "Fly [Toggle: %s]", 2, 3, 0) with
  common/bindable_camera_fly_toggle.png, removed on off. [D]
- The speed line FUN_1814a75e0 runs from Think 0x1814a67e0 every 3D frame (and from the speed commands): while the
  camera is active (bind flags & 4) and +0x1d is set it shows Show(0, text, 1, 4, 0) (bottom centre, at once, kept)
  when the value differs from the one shown (+0x24); not active, it removes the line. So it shows while a camera
  drag is held with a changed speed. [D]
- ToggleLockCameraHeight 0x1814a4790: +0xd7d, HUD "Lock Height [Toggle: %s]"; Think and the 3D drag keep z. [D]
- CameraLookAtSelection 0x1814a5470: scene vf 0x28 (CMapView::vf5 0x180172cd0: selection centre FUN_18089f310 and
  bounds; fails empty). 3D: LookAt, +0xd50 = +0xd54 = min(dist, 1e5), zoom 1; 2D: centre (FUN_1814a45e0). [D]
- SnapCameraToSelection 0x1814a5d00: 3D dist = |max − min| / tan(fov(+0x918) · π / 360), else +0xd88 when ≤ 0.001;
  origin = centre − f · dist, LookAt, targets = min(|origin − centre|, 1e5). 2D zoom = min(max(w · 0.9, 1) /
  |right · size|, max(h · 0.9, 1) / |up · size|) (≥ 1e−6 each), then centre. [D]
- FUN_1814a7130(cam, p): +0xd50 = +0xd54 = min(|origin − p|, 1e5), zoom 1 (3D only). [D]
- RefreshSceneSettings 0x1814a5b20: forward max = scene vf 0x50 (ForwardSpeedMax 2000), strafe / vertical 0.75 ×,
  accel = max / (TimeToMaxSpeed / 1000) (vf 0x58, 250); +0xd80 = vf 0x60 (ZoomSensitivityMouseWheel 2), +0xd84 96,
  +0xd88 200 (→ +0xd50 / +0xd54), +0xd8c 56755.84 (vf 0x78, 0x180179a80: DAT_1824d7460; 16384 without a scene). Think: dt ≤ 0.3, pitch / yaw ±180 · dt. [D]
- The 2D scale: FUN_181422890(camera, scale) sets the ortho extents to the viewport (+0x3c / +0x40) / scale, and the
  viewport is the widget size × devicePixelRatioF (CQToolSceneWidget vf45 → 0x181422e20, SELECTION.md §8), so the
  scale is device pixels per unit; FUN_1814a6f90 clamps it to [min(w, h) / 56755.84, +0xd90], +0xd90 = 256 from
  FUN_1814a7060(camera, 256.0) in the CMapView ctor (no other writer). Port: three's ortho zoom is CSS pixels per
  unit, zoom = scale / devicePixelRatio (camera-place.ts `zoomOfScale`); the old ×2 convention is gone. [D]

### 5.1 The view HUD (CToolHud, CMapView +0x1948, scene vf 0x80)

- Ctor 0x1814a7830, vtable 0x181a49578 (IToolHud) / 0x181a495a8 (IProceduralLayerRenderer). Lines of 0x80 bytes:
  position from / to (+0x00), its start time / duration (+0x10 / +0x14), box size from / to (+0x18), its time /
  duration (+0x28 / +0x2c), alpha from / to / time / duration (+0x30..+0x3c), visible +0x40, expiry +0x44 (−1
  none), fade +0x48, align h / v (+0x4c / +0x50), icon +0x58, text +0x60, handle generation +0x70, key +0x74. [D]
- vf0 Show 0x1814a7d70(icon, text, pos, life, key) → handle (generation << 16 | index). FUN_1814a8660 first
  retires the line holding a non-zero `key`. pos 2: joins the stack (list +0x28), box 0.08, align (−1, 1); pos 1:
  (0.5, 1.0), align (1, 1), box 0.04 (from 0.02 over 0.3 s unless life 4); else the centre (0.5, 0.5), align (0, 0),
  box 0.25 (from 0.125 over 0.3 s unless life 4). life 4: alpha 1 at once; else alpha 0 → 1 over 0.3 s. life 3 / 4
  never expire; 0 / 1 / 2 expire after 0.5 / 1 / 3 s; any other value at once; the last 0.1 s fade out. [D]
- vf2 Remove 0x1814a7cd0: expiry −1 and the generation negated: gone at once. vf1 SetVisible, vf4 SetIcon. [D]
- FUN_1814a8dd0 lays out the stack: slot k (list order, dead handles dropped) moves from where it is to x 0.05,
  y 1 − 0.08 · k − 0.05 over 0.2 s when its slot changed. [D]
- Draw 0x1814a8850: box sizes scaled by min(w, h) / h and min(w, h) / w (fractions of the smaller side), alpha ×
  remaining / fade in the last fade seconds, icon (FUN_1814a9c60), text at height / 480 (FUN_1814a8220, the
  box's attach point by the line's text alignment +0x68 / +0x6c; the stack's is 1 = right of the box). [D] The
  text alignment is read [D]: Show (vf0 0x1814a7d70) sets +0x68 / +0x6c to (0x182217d78 = 1, 0x182763e20) for pos 2,
  (0x182763e24, 0x182763e28) for pos 1, (0x182763e2c, 0x182217d7c = 1) otherwise; the four .bss words have no writer
  (every rip-relative reference is a read; 0x182763e10 is the 0x10-byte `toolhud_enable` handle of 0x1813fa870 /
  FUN_1813faf20, 0x182763e30 an 8-byte pointer), so they are 0. AttachPos FUN_1814a8220: hAlign −1 / 0 / 1 = the box's
  left / centre / right edge (text flag 2 / 1 / 0), vAlign −1 / 0 / 1 = top − h/2 / centre / bottom + h/2, h = view
  height / 480 (the Draw call at 0x1814a8c0f); other values Plat_FatalError. So the stack's text is right of the box,
  pos 1's on the box's centre, pos 0's centred under the box. Port `view-notice.ts` `noticeAlign`, `ViewNotice.tsx`,
  test `view-notice.test.ts`. The text's font is the outline debug font
  (Courier New 14, materialsystem2 0x1800603d0 / 0x180063d20, `ViewNotice.tsx`) [D 2026-12-16].

## 6. Saved Cameras dock (CQSavedCameraDockWidget, panel CQSavedCameraPanel)

- Ctor 0x18023f040: add button (common/add_sm.png, tooltip "Add a saved camera framed on the active viewport", no
  focus) → CreateSavedCamera; tree of 5 columns, header hidden, no root decoration, ExtendedSelection, rows; col 2
  name delegate CSavedCameraNameDelegate; edit trigger 8 (EditKeyPressed) and CQSavedCameraTreeWidget vf61 0x18023efc0
  sends any edit to column 2; custom context menu; itemDoubleClicked FUN_1802408e0 (= FUN_180182790 +
  FUN_180182910); focus changes FUN_1802420f0 (view manager +0x168 counter and a redraw). [D]
- Refresh 0x18023fb30: rows from FUN_180a655e0 sorted again with FUN_18023ecb0; suffix "i/n " for a camera shown
  more than once, then "(%s)" with JumpToSavedCamera<n>'s key, "(hotkey %d)" without one, or "(no hotkey)"; item
  flag editable only in scope (0x180881d60); col 1 icon "3D"/"XY"/"YZ"/"XZ" (FUN_18023ea80, 16 px bold) with tooltip;
  col 3 assetbrowser/appicon.ico "Used to render this map's asset browser thumbnail" for the world's thumbnail
  camera; col 0 hotkey combo FUN_180240fc0; col 4 buttons FUN_1802409e0; rows selected for selected cameras. [D]
- Hotkey combo: items "", 1..9 (text icons), tooltip with the slot 1 / 9 keys or the generic one, disabled out of
  scope ("This camera lives in another edit scope. Enter that scope to change its hotkey."); activated →
  FUN_180242af0 "Set Saved Camera Hotkey". [D]
- Buttons: saved_camera_look.png "Move the view to this camera" (enabled with a view not attached, FUN_180242a00),
  delete_sm.png "Delete this camera" / "This camera lives in another edit scope; enter that scope to delete it"
  (FUN_180242c30 "Delete Saved Camera"). [D]
- Rename FUN_180240660: column 2 only, "Rename Saved Camera" when the text changed. Selection FUN_180241c10:
  "Modify Selection", the selected rows' cameras become the selection. [D]
- Context menu 0x1802413d0 on a camera row: "Move View To Camera" (look icon); in scope: "Move Camera To View"
  (attach_object_to_view.png, FUN_1802428a0 "Move Saved Camera To View"), "Lock View To Camera" (lock.png) or "Stop
  Looking Through Camera" (unlock.png) enabled with a view and a 3D camera (FUN_1802427b0 → FUN_180172490 or detach),
  separator, checkable "Use For Asset Browser Thumbnail" / "Stop Using For Asset Browser Thumbnail" (FUN_1802426e0
  "Set Thumbnail Camera"). [D]

## 7. Session view commands

### 7.1 CycleViews / CycleAndFrameViews 0x18013fd90

Active view = first in mgr+0x58 with vf 0x18, its pane; alone = FUN_181317530(frame) (frame+0xa4 ≠ −1 or +0x50 == 0)
when FUN_1813173a0(frame, pane) < 4. Types 0 → 2 → 1 → (alone: 3 with render −1 → 0; else 0); a 3D pane stays
unless alone. Cmd_2D_Top_etc(pane, 0, type, 0 / −1). Arg 1: SnapCameraToSelection on the new view. [D]

### 7.2 GotoCoords 0x18013f310

Dialog FUN_1801ca840: "Go to coordinates", label "Coordinates to go to (x y z)\nEx: 200 -4096 1154\nEx: setpos -1 2
3;setang 4 5 6", line edit with FUN_18013f150's "setpos %g %g %g; setang %g %g %g" (first 3D view's origin, pitch,
yaw, 0) all selected, "&Ok", "&Cancel", "&SetPos Game " (slot GoInClientClicked()). Parse: "%f %f %f", "%f, %f,
%f", then lowercased " %s %f %f %f" (V_stricmp "setpos_exact" → z + 64); with ';' " %s %f %f %f" after it must
give 4 or the parse fails. Success: every 2D view FUN_180171540 + redraw; FUN_180182520(mgr, p, CameraTargetDistance)
(every 3D view to p − f · dist, LookAt p, FUN_1814a7130); with setang every 3D view's tool camera (+0xdb0) origin p,
LookAt p + AngleVectors(setang). Failure: FUN_18089c2c0("Please enter 3 coordinates, space-delimited or
use\nsetpos x y z;setang u v w format.", 0x30), the dialog again. [D]

### 7.3 Others

- Center2DViews: with a selection, every 2D view FUN_180171540(selection centre). [D]
- AlignCameraToSelection 0x18014c150: active 3D view and a first selected node (FUN_18089f410): FUN_1814a70f0(origin,
  angles); a CMapGameDataNode copies "aspectRatio" to DAT_1824c9540 and sets the view fov (+0xdc) from "fov", else
  "FOV", else "VerticalFOV" converted by the aspect (FUN_180c34470); else beep. [D]
- AlignSelectionToCamera 0x18014c3e0: "Align Selection To Camera", vf 0x88 SetOrigin / vf 0x90 SetAngles from the
  camera on each selected node; VerticalFOV entities get the view fov (FUN_180c33b90) and aspectRatio. [D]
- SnapCameraToTargetUnderMouse 0x180172e60: HitTest (vf 0x70, flags 0, radius 1); 2D centre; 3D origin = hit − f ·
  CameraTargetDistance, LookAt, FUN_1814a7130. [D]
- View attach: FUN_180172490(view, node) 3D only, the node's first IViewAttachTarget helper, +0xa0 node, +0xa8 = target vf0 (start time),
  scene vf 0x38, vf 0x760 redraws; DetachViewFromObject clears it. AttachViewToObject 0x18013e700 messages "Only 3D
  views can be attached to an object.", "Attach view to object requires a single object to be selected.", "Selected
  object is not a valid view attachment target.", "Attached view to object.". AttachObjectToView (FUN_1801720f0):
  +0x98 node placed at the camera less "view_attach_offset", HUD " Object attached to view: %s Press %s to
  detach\n". [D]

### 7.3a The attach bar and its targets [D] (hammer.dll 20261112)

- State per view: +0xa8 time, +0xac playing, +0xad follow hierarchy. 0x180172490 sets time = vf0 and clears the two others,
  detaches an object the view carries (0x1801720f0(view, 0)) and tells the window (+0x60 vf 0x38). DetachViewFromObject
  0x180179d10 → 0x180178cc0 also calls 0x1801720f0(view, 0). SetViewType to another type clears all four. GetBindFlags
  0x180179a90: 1 a 2D view, 2 a 3D one, | 4 while +0xa0 is set; both commands need 4.
- Follow 0x180178160 per render: playing → time = clamp(time + frame time (≥ 0), vf1, vf2), +0xac off at vf2; vf 0x38; vf4.
- IViewAttachTarget: vf0 start, vf1 min, vf2 max, vf3 name, vf4 GetViewTransform(time, follow, origin, angles, fov, aspect),
  vf6 can follow.
  - CFrustumHelper, CCameraPathNodeHelper: 0, 0, 0; name 0x1807d6ad0 = targetname, else class name; vf6 true; vf4
    0x1807d6990: fov = the first helper key (`FOV` for a path node) as a float, VerticalFOV through 0x180c34470 with the
    view's aspect (0x1807d6970), written when ≠ 0; follow: 0x1808338c0 = the parent frame 0x180836d30(parentname,
    parentAttachmentName) · (local.angles, local.origin) when `useLocalOffset` is on, else the frame alone; no parent: the
    node's own transform.
  - CSavedCameraFrustumHelper 0x1817b0608: 0, 0, 0; the node's display name; vf6 false.
- The bar (pane ctor 0x1801d6b40, a QGroupBox below the view; filled by 0x1801d7af0): "View attached to object: '%s'" /
  "View attached to object"; " Detach" (common/remove.png); a checkable "Follow Entity Hierarchy"
  (hammer/attach_follow_hierarchy.png, shown by vf6); a checkable play button (control_play off, control_pause on); a
  CQSliderLineEditFloat over vf1..vf2, exponent 1; a stretch. Play and slider only while vf1 < vf2. Slots (0x180079320):
  0 the slider's valueChanged → time, playing = 0; 1 play toggled: on at the end starts from vf1, then +0xac.
- Port: `viewport/view-attach.ts`, `view-attach-bar.ts` (a store of its own), `components/ViewAttachBar.tsx`,
  `helpers/frustum-target.ts`, `selection-tool/hierarchy-transform.ts`; a session keeps its views' attachments
  (`session-switch/session-frame.ts`). Following a hierarchy works the pose out again only when something other than a mesh
  changed.

### 7.4 AttachObjectToView / DetachObjectFromView

- AttachObjectToView 0x18013e580: the vf 0x18 view and the first selected node (FUN_18089f410); undo "Attach Object
  To View" with the node marked (CUndoManager_MarkElement); FUN_1801720f0(view, node); the selection is cleared
  (0x1808a0a50). DetachObjectFromView 0x18013e680: FUN_1801720f0(vf 0x18 view, 0). [D]
- FUN_1801720f0(view, node): a different non-null node first detaches the view from what it looks through
  (FUN_180172490(view, 0)); offset = the node's game data (CMapGameDataNode +0x550, the entity class) key
  "view_attach_offset" (a vector, else 0; lights2 has −10 0 0); the camera goes to origin − rotate(node matrix,
  offset) (0x180bfcfa0) with the node's angles (FUN_1814a70f0); +0x98 = node. With a node and no line (+0x1a08) the
  HUD shows Show(attach_object_to_view.png, " Object attached to view: %s Press %s to detach\n", 2, 3,
  DAT_18227e8d0 = −273225329) with the entity's name (vf 0x7e0) or "<unnamed>" and the key of hash 0xeaf50d3b (HammerEditorSession ClearSelection, Esc: Cmd_ClearSelection 0x180139120 detaches every map view, FUN_1801720f0(view, 0), after clearing the selection);
  without a node the line is removed. [D]
- CMapView vf2 0x180172960 (IBindableCameraScene "camera moved"): the attached node's origin = camera origin +
  forward · offset.x + left · offset.y + up · offset.z (FUN_1814223c0 / 0x1814223d0 / 0x181422400: matrix
  columns), its angles = the camera's (vf 0x88 / vf 0x90); then the active tool's vf 0x180, and 2D views refresh
  their grid. [D]
- CFrustumHelperBase vf2 0x1807d66e0 skips the view whose scene vf 0x88 returns the helper's target: a saved
  camera's frustum is not drawn in the view looking through it. [D]

## 8. Port map (web/)

| Hammer | browser |
| --- | --- |
| CMapSavedCamera attributes, load/save | `src/lib/vmap/saved-camera.ts` (+ test), hunks in `load.ts`, `save.ts`, `types/document.ts` (`savedCamera`) |
| FUN_180a655e0, comparator, nearest/next, hotkey / thumbnail setters, fade | `features/saved-cameras/saved-camera-list.ts` (+ test) |
| the list cached per document | `features/saved-cameras/saved-camera-index.ts` (+ test) |
| FUN_180182910, FUN_18017a7b0 | `features/saved-cameras/saved-camera-view.ts` |
| create / rename / hotkey / move / thumbnail / delete | `features/saved-cameras/saved-camera-edit.ts` |
| CreateSavedCamera, JumpToSavedCamera1..9, CycleAllSavedCameras | `features/saved-cameras/saved-camera-commands.ts` |
| vf2, CSavedCameraFrustumHelper | `components/SavedCameraNode.tsx`, `components/SavedCameraFrustum.tsx`, `glyph-parts.ts`, `frustum-materials.ts`, NodeObject hunk; program prewarm `saved-camera-prewarm.ts`, `components/SavedCameraPrewarm.tsx` (Scene.tsx hunk) |
| Saved Cameras dock | `components/SavedCamerasDock.tsx`, `components/SavedCameraRow.tsx`, Workspace hunk |
| ActivateObject on a camera | `features/instances/instance-commands.ts` hunk |
| FUN_1814a70f0, LookAt, FUN_180171540, FUN_1814a6f90, angles | `features/viewport/camera-place.ts` |
| move speed, lock height, fly, scene settings | `features/viewport/camera-speed.ts` (+ test), `camera-motion.ts` |
| 3D drag modifiers, mouse look, Cmd_ZoomCamera | `features/viewport/camera-drag.ts`, `commands/camera-commands.ts` |
| speed / lock / fly / look-at / snap / detach commands | `features/viewport/commands/camera-nav-commands.ts` |
| selection box, LookAt / Snap / target under mouse, FUN_180182520 | `features/viewport/camera-frame.ts` |
| CToolHud (scene vf 0x80) | `features/viewport/view-notice.ts` (+ test), `components/ViewNotice.tsx`, Viewport hunk |
| view attach | `features/viewport/view-attach.ts` |
| object attached to a view (FUN_1801720f0, vf2) | `features/viewport/object-attach.ts`, `object-attach-place.ts` (+ test), ViewController hunk |
| vf 0x18 view, FUN_180182790, FUN_180182440, +0x8c | `features/viewport/view-target.ts` |
| the speed line (FUN_1814a75e0) | `features/viewport/camera-hud.ts` |
| list entries per instance path | `features/saved-cameras/saved-camera-rows.ts` |
| BeginCommand by hash with no input | `lib/keybind/bind-manager.ts` `beginCommand` |
| node children cached per document (selection box) | `features/helpers/node-children.ts` (+ test) |
| Center2DViews, CycleViews, GotoCoords, Align*, AttachViewToObject, ActivateViewUnderCursor | `features/viewport/commands/view-session-commands.ts`, `view-cycle.ts` (+ test), `goto-coords.ts` (+ test), `components/GotoCoordsDialog.tsx` |

## 9. Browser substitutes

Settled from the binaries since the first pass: the pan sensitivity (PanSpeed: CMapView's vf 0x38 is false), the
HUD (CToolHud), the target views (vf 0x18 = the most recently activated map view, FUN_180182790, FUN_180182440),
cameras through instance paths and prefab maps, SetViewType's −1 render mode (+0x8c), the 2D scale (device px per
unit, upper bound +0xd90 = 256), per-view camera state, the frustum hidden in the view looking through it,
AttachObjectToView / DetachObjectFromView, fly mode through the bind manager. The [D] items below are ported; the others
are where the browser itself differs (no Qt widget, game client, tool framework or cursor warp to call):

- [D 2026-12-11] The view attach (FUN_180172490) follows its target every rendered frame: FUN_180178160, called by
  CMapViewMgr::CreateViewRenderPipeline 0x180184810 per view render, takes the target from CMapView vf17
  0x180172630 (+0xa0), its vf4 GetViewTransform, and sets the camera (FUN_1814a70f0) and, when the target's fov
  is not 0 (CSavedCameraFrustumHelper vf4 0x180a66e70), the fov (FUN_1814229b0); a node that is gone detaches
  (0x180178bc0). So a camera move in an attached view lasts one frame. Port: `viewport/view-attach.ts`
  `followViewAttach` from ViewController's frame (pose cached per node version and aspect, no allocation per
  frame), test `view-attach.test.ts`. Cost (cache_zoo, own :5194, 30 runs): steady follow p95 0 ms; target move +
  follow own p50 0.9 / p95 1.7 / max 2.2 ms, to frame p95 47.7 / max 49.1 (idle frame 33.3). (was [I]: the per-frame
  read of +0xa0 was not found; the port followed a store subscription.) [D 2026-12-11] The fov: SetPerspective
  0x1814229b0's fov (+0x68) is horizontal (0x180c33240: half width tan(fov/2)·near, half height that / aspect) and the
  resize 0x181422e20 keeps it; the port keeps it as `ViewCtl.hfov` and derives three's vertical fov per aspect
  (`viewport/view-perspective.ts`). Detaching (FUN_180172490(view, 0)) leaves the camera alone; 0x18016dcc0 sets fov =
  view +0xdc, else the FOV setting (+0xc8 0x1824c9538, loader default 90) clamped to [5, 170], called for every view
  by SetActiveView 0x180182270 (port `viewport/activate-view.ts`), by SetViewType (0x180171b90), by Undo / Redo
  (0x1801831a0(mgr, 1), `edit/undo-redo.ts`), the settings-changed path, AlignCameraToSelection (after +0xdc),
  GotoCoords, FUN_180182520 and SnapCameraToTargetUnderMouse. The +0xa8 time clamp: CSavedCameraFrustumHelper vf0 /
  vf1 / vf2 = 0x1800c60c0 (return 0.0) and vf4 never reads the time, so it has no effect for saved cameras. Test `view-attach.test.ts`; cost (cache_zoo, own :5196, 26 runs): SetActiveView with
  a fov to reset own p95 0.6 / max 0.6 ms, to frame p95 50 / max 50.1 (idle frame 33.3); detach + SetActiveView to
  frame p95 34.5 / max 36.5; steady follow 0. (was stand-in: three's vertical fov 70 at mount, detach gave the
  previous fov back.) The window's attach bar: §7.3a. The 0x100 flag that zeroes +0xdc [D 2026-12-24]: the settings
  events of 0x18012d0e0 pass it (3D grid, grid size, angle snap, view distance, selection / instance overlay, entity far
  Z, force lights on, collision models, light overlap), port `viewport/view-settings-events.ts`.
- The fly toggle's g_pToolFramework2 vf 0x198 gate (turning on refused while the setting allow_fly_mode_2 is off, its
  default) has no browser counterpart: on always works. The mouse moves while flying reach the bind manager from a window listener under
  the pointer lock every camera capture takes (the browser's way to hide and warp the cursor).
- CycleViews' "pane shows alone" (+0x50 of the frame) is the browser's single-pane layout.
- HUD: the text's font size [D 2026-12-16]: one size in every view, the outline debug font of materialsystem2
  (Courier New, debug_font_size 14, weight 400, flags 0x200; tall 14 + 2), laid out without a screen rect (scale 1).
  Chain and constants in ViewNotice.tsx and I_CLOSED_G22_CORE.md item 11.
- SnapCameraToSelection and the scale bounds use window.devicePixelRatio for Hammer's device pixels.
- [D 2026-12-11] The panel's focus counter (view manager +0x168): writers FUN_1802420f0 (+1 when the panel gains
  focus and its flag +0x8b was clear, −1 when it loses it; from the focusChanged lambda FUN_180242d00 connected in
  the panel ctor at 0x18023f72f), 0x18023f940 (the panel detaching: −1 if +0x8b) and 0x18023e15d. Its one reader
  is the CMapViewHUD screen step 0x18016b520 (`cmp [r13+0x168], ebx` at 0x18016b5c5): while it is non-zero the
  manager's designated view (first map pane of the MRU list +0x40) also gets the red active frame (0x18016b694,
  UI.md "Active view frame"). Port: `saved-cameras/camera-panel-focus.ts` (document focusin / focusout on the
  dock), `view-slice.ts` camPanelFocus / stepCamPanelFocus / frameView, `viewport/active-frame.ts` drawsFrame,
  session switch detaches; test `active-frame.test.ts`. Cost (cache_zoo, 30 runs): own p95 1.1 / max 1.4 ms, to
  frame p95 37.1 / max 39. (was [I]: no reader found; not ported.)
- "&SetPos Game " (GoInClientClicked) needs a running game client: shown disabled.
- QApplication::beep is silent.
- An attached object follows the camera from the view's frame (a camera moved since the last write); Hammer runs
  the same code from the camera-moved callback.

## 10. Cost (cache_zoo, headless Edge, 2026-12-10)

Own dev server (:5199), cache_zoo (1542 nodes), 1600x1000 at dpr 1, layout 6, Saved Cameras dock open. The idle
frame interval there is 33.3 ms (p95 34 ms): the app-wide idle frame cost that is being worked on elsewhere sits in
every "to frame" number. "Own" is the op's synchronous time; "to frame" runs from the op to the second rAF after
it (the frame that shows the change). 20 to 40 repeats each; ms.

| op | n | own p50 | own p95 | own max | to frame p50 | to frame p95 | to frame max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| idle (nothing) | 30 | 0 | 0 | 0 | 33.4 | 34.1 | 34.9 |
| CreateSavedCamera | 25 | 2.4 | 4.0 | 5.0 | 71.1 | 132 | 555 (first only, before the prewarm) |
| rename (camera selected) | 25 | 1.5 | 1.8 | 1.8 | 53.5 | 65 | 66 |
| rename (nothing selected) | 25 | 1.4 | 1.6 | 1.6 | 33.5 | 50.2 | 50.3 |
| delete | 25 | 4.9 | 6.2 | 6.3 | 49.6 | 64 | 66.4 |
| JumpToSavedCamera1..9 | 27 | 0.1 | 0.2 | 0.4 | 33.1 | 38 | 38.3 |
| CycleAllSavedCameras | 25 | 0.1 | 0.2 | 0.2 | 33.3 | 34.4 | 38.4 |
| dock look button | 25 | 0.3 | 0.5 | 1.0 | 33.1 | 38.7 | 39 |
| dock row double-click | 25 | 0.3 | 0.4 | 0.7 | 33.2 | 33.9 | 38.3 |
| GotoCoords (dialog open, Enter, placed) | 20 | 21.7 | 23.7 | 23.7 | 49.8 | 77.9 | 77.9 |
| Center2DViews | 25 | 0.1 | 0.3 | 0.3 | 33.3 | 36.5 | 39.9 |
| CameraLookAtSelection | 25 | 0.1 | 0.2 | 0.2 | 32.6 | 34.8 | 261 (one) |
| AlignCameraToSelection | 25 | 0.1 | 0.2 | 0.4 | 33.2 | 34.3 | 34.6 |
| AlignSelectionToCamera | 25 | 2.0 | 2.3 | 3.1 | 41 | 73.3 | 75 |
| AttachObjectToView | 1 | 1.2 | | | | | |
| attach follow tick (camera moved + follow write) | 30 | 1.7 | 2.2 | 2.2 | 33.3 | 50.2 | 68 |
| mouse-look tick (RMB held, one move) | 40 | 0.1 | 0.2 | 0.2 | 33.2 | 33.6 | 35 |
| fly tick (Z, W held, one pointermove) | 40 | 0.2 | 0.3 | 0.5 | 33.3 | 34.3 | 35.7 |

- Every op's own time is under one frame. GotoCoords' 22 ms is not work: it includes the frames the dialog takes
  to mount before Enter can be pressed; its placement is the same few camera writes as a jump.
- No p95 is over 200 ms. The later CreateSavedCamera calls are ~70 ms to frame: the new node's mount, the dock
  row and the Object Properties page of the new selection. Rename and delete cost ~20 ms over idle while the
  camera is selected (Object Properties re-renders); with nothing selected, a rename is at idle.
  AlignSelectionToCamera is a node edit (one editNodes record) and costs the same.
- First create of a session. The first CMapSavedCamera used to link five programs synchronously in its frame
  (a linkProgram log): the glyph's look material, the frustum fill on two canvases, and drei's LineMaterial
  (the translate gizmo's lines, on two canvases). Measured on a fresh page each time, once the post-load prewarm
  had settled (6 s with no long task), that came to 229, 257 and 287 ms to frame (555 ms when it lands on the
  mode prewarm right after the load screen). The saved camera programs are now linked ahead of time:
  `SavedCameraPrewarm` (one per view canvas, in Scene.tsx) runs `saved-camera-prewarm.ts` on mount, on a render
  mode swap and after each load (holding the load screen with warmTask while it runs). It compileAsyncs stand-ins
  of the frustum's shared fill and outline (`frustum-materials.ts`) and of the glyph keeper (`glyph-parts.ts`, one
  never-disposed set per model, built the same way as a node's parts). It then reads their uniform tables and
  uploads the glyph texture in an idle period (program-keep.ts whenIdle / readTables).
  With only that, five fresh-page runs gave 287, 216, 157, 173 and 218 ms: no saved camera program linked, but
  the translate gizmo's LineMaterial still linked on two canvases. That one is now held too
  (`viewport/gizmo-line-prewarm.ts`, docs/PERFORMANCE.md "Programs of objects that come and go"). The first
  create then links nothing: 120, 118, 175 and 136 ms to frame (a fifth run, 1882 ms with no link, was a busy
  machine). The second create was 54-90 ms.
- The camera moves (jump, cycle, look, mouse-look, fly) write nothing to the store and stay at the idle frame.
  The CameraLookAtSelection 261 ms outlier is a single first frame looking at a new part of the map (the frame,
  not the op: own 0.2 ms).
- The attach follow writes the node every frame the camera moved (editNodes on the attach chain, so one undo
  record), ~12 ms over idle at p50 on cache_zoo.
