# Camera paths (hammer.dll 20261112)

`map_preview_camera_path` (CMapPath, FGD helper `camera_path`) and `map_preview_camera_path_node` (CMapPathNode,
`camera_path_node`). Port: `web/src/features/camera-path/`, `helpers/camera-path-node-helper.ts`. All [D] unless marked.

## 1. CCameraPathHelper (vtable 0x181de70b0, factory 0x1800e7c90, a CThinkableHelper)

| offset | what |
| --- | --- |
| +0x108 / +0x10c / +0x110 | ZNear, ZFar, aspectRatio |
| +0x114 | the frustum's colour: rendercolor through V_StringToColor (white without the key) |
| +0x118 | the arrow's colour: gizmo table entry 3 (the hot handle's yellow) |
| +0x11c / +0x120 / +0x124 | constant_speed, duration (at least 0), relative_fov |
| +0x125 / +0x128 | the preview: playing, time |
| +0x12c / +0x130 / +0x13c / +0x148 | the previewed fov, position, direction, angles |
| +0x158 | the curve: constant flag, length +4, time +8, segment +0xc, records (0x90 bytes) |

Keys: vf24 0x1800e85e0 at spawn (switches by 0x1808374c0: "true" or V_atoi != 0), vf15 0x1800e8150 per change (switches by
V_StringToBool). A change of a frustum key makes the corners again (0x1800e7f60), one of the others the curve (0x1800e8d20).

## 2. The curve (`camera-curve.ts`)

- 0x1800e8d20 makes one record per node: origin, tangents (0x180824930), AngleQuaternion, FOV, speed (at least 0), ease_in /
  ease_out (0..100). Without nodes the length and time stay as they were.
- 0x1800e4c60: segment lengths and start distances, then with constant speed times by length, else each segment's ease-out
  from the node before, cruise at the segment's speed, ease-in to the next: cosine ramps between the speeds.
- 0x1800e4f50 at a time: the segment, the distance along it, position (Bezier), angles (slerp of the nodes' quaternions),
  the two fovs with the blend, the direction (the derivative, normalized). 0x1800e94f0: the speed at a time.
- `camera-curve.vectors.json` holds 14 paths run through the dll's own functions under unicorn; the port gives the same bits.
  unicorn 2.1.4 adds a `dpps`'s four products in order where the CPU adds them in pairs (Intel SDM), so the generator
  replaces those two instructions.

D, the path's length in time: the duration with constant speed, else the curve's time.

## 3. Pose, preview

- 0x1800e9900(time): fov = the FOV setting; with nodes the two nodes' values blended, a value of 0 or less being the setting,
  or with relative_fov the blend added to the setting. With one node and a duration nothing is sampled and Hammer stores
  an uninitialised stack position (local_18, rsp+0x40, which 0x1800e4f50 does not write then); the port leaves the place as it was.
- 0x1800e9740 sets the time (any value). 0x1800e9840 / 0x1800e9880: the share of D, 0..1.
- 0x1800e96f0: switching the play on at or past the end starts from 0. 0x1800e8ca0 (from 0x180981ff0, every app frame, every
  open map): time += dt; at D the play stops.
- A rebuilt curve keeps the time's share of the length before. With constant speed the new duration is stored first, so a
  longer one leaves the time and a shorter one clamps it.
- The preview is the helper's: not saved, not undone, kept per session (`session-switch/session-frame.ts`).

## 4. Drawing, vf2 0x1800e87f0 (`camera-path-body.ts`)

3D views, while the path or one of its nodes is selected, not in the view looking along the path. The frustum (mode 0x13 fills
in the colour's own alpha, 2 px white edges in mode 3, a white line to (ZFar, 0, 0)) and the direction: a line of the gizmo
length and a cone, in the hot yellow. The line's width is hammer_gizmo_line_thickness * 4 * length / pixels, so it widens
with the distance.

## 5. Look along the path

IViewAttachTarget: start = the preview time, range [0, D], "Camera path <targetname>", no follow button, vf4 = §3's pose. The
view then has its own time (SAVED_CAMERAS.md §7).

## 6. Object Properties (0x1800e6090)

Speed, Path Length, Duration (Actual), Play Preview, Path Parameter, Time, FOV, Position; no group, before the keys. Speed can
be edited with constant speed only: 0x1800e9640 writes duration = length / speed ("%g") as "Change: Speed". The others take
no part in undo.

## 7. CCameraPathNodeHelper (0x1800e5cf0)

A CFrustumHelper, drawn while the node is the only selected object (vf43 0x1800e5c30). vf15 0x1800e5ef0: relative_fov of the
path (V_atoi) adds FOV to the setting; else FOV when above 0, else the setting. Hammer reads relative_fov when the node's
FOV key comes (a new helper gets every key from AddHelpers 0x180856ee0; an edit hands over the changed key), not when the path's
changes: the node's frustum keeps the old angle until its FOV is edited or it comes back through undo. Port
`helpers/camera-path-node-fov.ts` [D 2026-12-24].
