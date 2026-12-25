# Editing and View toolbars

The two top bars after the Select bar: `CQHammerGlobalModeBar` ("Editing:", built at 0x1801c4720 in
20261124) and `CQHammerGlobalViewBar` ("View:", 0x1801c7560). Their button tables are in
`docs/data/ui_layout.json` (`toolbars[1]`, `toolbars[2]`); this file covers what each button **does**.
Addresses are build **20261112** (the Ghidra project) unless marked otherwise.

Tags: [D] decompiled, [I] inferred, [S] from strings/tables.

## 1. How a toggle works [D]

Almost every button is a bindable command whose handler:

1. reads one `CHammerSettings` field of `g_HammerSettings` (0x1824c9470) with its getter;
2. writes the flipped value with its setter (which also raises the field's change event);
3. for some, calls 0x181481320(g_pHammerApp) (refreshes the bars' checked states) and/or
   0x180140590 on every open session (re-evaluates what the session shows);
4. for some, posts a **status-bar prompt** with 0x18089c2e0(text, 0). That function packs
   `{CUtlString text, int}` and broadcasts `EventStatusBarPrompt_t` (dispatch 0x18089bf70); the
   status bar (`CQHammerStatusBar`, ctor 0x1801f30d0) listens and shows it in its prompt field.

The browser keeps these fields in the store's `toggles` (keyed by command) with the table in
`web/src/config/hammer-settings.ts`; `flipSetting` (features/toolbar/toolbar-commands.ts) does steps
2 and 4.

## 2. Handler table [D]

| button | command | handler | state | prompt (on / off) |
|---|---|---|---|---|
| Use world / local space axes for gizmo | HammerApp/ToggleTransformSpace | 0x180123600 | int +0x38 (get 0x1802c3810, set 0x18084b790): `set(get != 1)` | — |
| Pick workplane from objects and surfaces | HammerEditorSession/ToolWorkPlane | 0x180137fb0 (shared Tool* handler: `SetActiveTool(id, curMode, 0, 1)`) | active tool | — |
| Reset the workplane | HammerEditorSession/ResetWorkPlaneAndCamera | 0x180141f70 | `0x1801635d0(doc, doc+0xe5c, 0,0,0)`; with camera: 0x18014c6a0(session) | — |
| Lock the workplane | HammerEditorSession/LockWorkplane | 0x180141fc0 (Ghidra mislabels it) | bool +0x48, key `LockWorkplane` (saved, default 0) | — |
| Enable Transform Pins | HammerApp/ToggleTransformPins | 0x180127900 | bool +0x49 (0x180847b60 / 0x18084c160), then 0x180140590 per session | — |
| Texture lock | HammerApp/ToggleTextureLock | 0x180123f10 | +0x35 (0x180848050 / 0x18084b930) | Texture locking on / off |
| Texture lock scale | HammerApp/ToggleTextureLockScale | 0x180123f70 | +0x34 (0x180848080 / 0x18084baf0) | Scale texture locking on / off |
| Texture lock component manipulations | HammerApp/ToggleTextureLockComponent | 0x180123fd0 | +0x36 (0x180848020 / 0x18084b3c0) | Component texture locking on / off |
| Enable lasso select through | HammerApp/ToggleSelectThrough | 0x180124030 | +0x3c (0x1808478e0 / 0x18084b8b0) | Select through enabled / disabled |
| Enable lasso select partial intersection | HammerApp/ToggleSelectIntersecting | 0x180124090 | +0x3d (0x1808478d0 / 0x18084b870) | Select intersecting enabled / disabled |
| Enable backface selection | HammerApp/ToggleSelectBackfacing | 0x1801240f0 | +0x3e (0x1808479d0 / 0x18084bb40), then refreshes each session's view | Select backfacing enabled / disabled |
| Run map | HammerApp/BuildMap | 0x180124b50 | `CQBuildMapDialog::ShowSingleton(mainWindow)` when a session is active | — |
| Show helpers | HammerApp/ToggleShowHelpers | 0x180123640 | +0x37 (0x180847a60 / 0x18084bda0), then per session refresh | — |
| Show editor only objects | HammerApp/ToggleShowGameObjectsOnly | 0x1801244f0 | +0x2d (0x180847a30 / 0x18084bc80), then 0x180140590 per session | — |
| Show tools materials | HammerApp/ToggleToolsMaterials | 0x1801245d0 | +0x30 (0x1802a3010 / 0x18084c0b0), then 0x180140590 | — |
| Force all lights on | HammerApp/ToggleForceLightsOn | 0x180123780 | +0x40 (0x180847890 / 0x18084b750) | Enabled / Disabled forcing all lights on |
| Vis preview | HammerApp/ToggleShowVisContributorsOnly | 0x180124560 | +0x2e (0x180847b10 / 0x18084bf70), then 0x180140590 | — |
| Show collision models | HammerEditorSession/ToggleCollisionModels | 0x18013ff10 | doc: 0x1808920b0(doc+0x10) | — |
| Toggle selection overlay | HammerApp/ToggleSelectionOverlay | 0x180124350 | +0xe8 (0x180847b00 / 0x18084c070) | Enable / Disable selection overlay |
| Gray out objects outside instance | HammerApp/ToggleInstanceOverlay | 0x180124430 | +0xe9 (0x180847a70 / 0x18084bde0) | Enable / Disable gray out of objects outside active instance |
| Toggle mesh subdivision | HammerApp/ToggleMeshSubdivision | 0x1801241d0 | +0x33 (0x180847aa0 / 0x18084be70) | Showing / Hiding mesh subdivision |
| Toggle model animation | HammerApp/ToggleModelAnimation | 0x180123720 | global byte 0x18273899c (not a setting); off: 0x181438ae0, 0x18142e3e0(0,0); broadcasts the new value | — |
| Restart particles | HammerEditorSession/RestartParticleEffects | 0x1801400d0 | | — |
| Toggle particles | HammerApp/ToggleShowParticles | 0x180124640 | +0x42 (0x180847af0 / 0x18084c030); on: 0x180140590 + RestartParticleEffects per session; off: 0x180140590 | Show / Hide Particles |
| Toggle grass / detail props | HammerApp/ToggleShowGrass | 0x180123820 | +0x41 (0x180847a00 / 0x18084bcc0) | Show / Hide Grass |
| Toggle LPV sample grid | HammerApp/ToggleShowLPVSampleGrid | 0x180123870 | +0x43 (0x180847a80 / 0x18084be20), then refreshes the active session's view | Show / Hide LPV Sample Grid |
| Toggle Light Overlap | HammerEditorSession/ToggleShowLightOverlap | 0x18013ff30 | doc: 0x180892170(doc+0x10) | — |
| Toggle Overlay Shapes | HammerEditorSession/ToggleOverlayShapes | 0x18014bf10 | +0x46 (0x180847ad0 / 0x18084bfb0) | — |
| Toggle Nav Always Visible | HammerEditorSession/ToggleNavAlwaysVisible | 0x18014beb0 | 0x180891300(doc, !doc[+0xa5b]) | — |
| Toggle Nav Markup | HammerEditorSession/ToggleNavMarkupVisibility | 0x18014bee0 | 0x180891360(doc, !doc[+0xa5c]) | — |
| Toggle Cordoning | HammerEditorSession/ToggleCordoning | 0x18014bf70 | cordon manager doc+0x6e0: toggle 0x180a6e530; on with 0 cordons → QMessageBox::warning "No Cordons" | — |
| Set Cordons Visible | HammerEditorSession/ToggleCordonsVisible | 0x18014c020 | cordon manager: 0x180a6e2d0 / 0x180a6e310 (root `m_bCordonsVisible`) | — |
| Create New Cordon | HammerEditorSession/NewCordon | 0x18014c060 | name prompt ("Name:", title "New Cordon", default "cordon"), then creates | — |
| Cycle View Distance | HammerApp/CycleViewDistance | 0x180123910 | int +0xa4 (0x180847620 / 0x18084b290): next entry of the table 0x1803cdfc0 above the current value, else the first | — |

The transform-space toggle's prompt comes from the setter's event, not from the handler. The session
listener 0x180148060 on `EventGizmoTransformSpaceChange_t` posts "Using selection's local space for gizmo
axes." (value 1) or "Using mapdoc world space for gizmo axes." (value 0). TAB (`ToolPivotPicker`) also
toggles the space when tapped (release handler 0x180138490); held, it is the pivot picker.

## 3. Settings: defaults and persistence [D]

The `CHammerSettings` loader is 0x180848e30 and the saver 0x18084c2a0. Other docs cite 0x180848e20,
the 20261124 address. "Saved" means the saver writes the key; the loader resets every unsaved setting on
each start.

| setting | offset | key (section) | default | saved |
|---|---|---|---|---|
| transform space | +0x38 int | — | 0 (world) | no |
| LockWorkplane | +0x48 | LockWorkplane (General) | 0 | yes |
| transform pins | +0x49 | — | 1 | no |
| texture lock | +0x35 | Locking Textures | 1 | yes |
| scale texture lock | +0x34 | Scale Locking Textures | 0 | yes |
| component texture lock | +0x36 | Component Locking Textures | 0 | yes |
| UV set | +0x74 int | — | 3 (All) | no |
| lasso select through | +0x3c | Lasso select through | 0 | yes |
| lasso select intersecting | +0x3d | Lasso select intersecting | 0 | yes |
| select backfacing | +0x3e | Select Backfacing | 0 | yes |
| show helpers | +0x37 | Show Helpers | 1 | yes |
| show game objects only | +0x2d | Show Game Objects Only | 0 | yes |
| vis contributors only | +0x2e | — | 0 | no |
| tools materials | +0x30 | — | 1 | no |
| show collision models | +0x31 | Show Collision Models | 0 | the saver always writes 0 |
| mesh subdivision | +0x33 | — | 1 | no |
| force lights on | +0x40 | — | 0 | no |
| show grass | +0x41 | ShowGrass | 1 | yes |
| show particles | +0x42 | — | 1 | no |
| LPV sample grid | +0x43 | — | 0 | no |
| light overlap | +0x44 | — | 0 | no |
| overlay shapes | +0x46 | — | 0 | no |
| BackPlane (view distance) | +0xa4 int | BackPlane (3D Views) | 25000 | yes |
| NearPlane | +0xa8 float | NearPlane (3D Views) | 10 | yes |
| DrawSelectionOverlay | +0xe8 | DrawSelectionOverlay (3D Views) | 1 | yes |
| DrawInstanceOverlay | +0xe9 | DrawInstanceOverlay (3D Views) | 1 | yes |
| model animation | global 0x18273899c | — | — | no |
| cordoning / cordons visible | root `m_bIsCordoning` +0x120 / `m_bCordonsVisible` +0x130 | stored in the .vmap | 0 / 0 | with the map |
| nav always visible / nav markup | doc +0xa5b / +0xa5c | — | — | — |

The toolbar's "Show editor only objects" button is checked while **ShowGameObjectsOnly is off**.

## 4. Port status (browser)

Updated 2026-12-01 after the gap pass. Each area has its own RE document (addresses build 20261112, every
claim [D]/[I]); this table says what the browser does now.

| area / buttons | browser now | RE doc | code |
|---|---|---|---|
| **Settings layer** (all toggles) | Each setting has Hammer's default, saved key and status prompt; the saved ones persist (local storage) | §1-3 here | `config/hammer-settings.ts`, `features/toolbar/toolbar-commands.ts`, `utils/saved-settings.ts` |
| **World / local gizmo axes**, TAB | Ported: int setting, both buttons, prompts, TAB tap (and hold → pivot picker, 0.2 s), local axes and local snapping; world = the work plane's axes | Appendix A, WORKPLANE.md | `viewport/commands/transform-space-commands.ts`, `gizmo-frame.ts`, `gizmo-snap.ts` |
| **Pick workplane / Reset / Lock**, pivot picker | Ported: CToolWorkPlane (surface / object / plane picks, gizmo, Esc), work plane grid in 2D and 3D, plane snapping, 2D cameras rebuilt from the plane, ReorientCameraToWorkplane, LockWorkplane (instance enter/leave rule), CMapWorkplaneMarker (Ctrl+D, double-click, drawing), " Local Workplane" button, pivot picker with vertex / face / box-corner snapping, occlusion and preview, Ctrl snapping toggle | WORKPLANE.md | `features/workplane/` |
| **Transform pins** | Ported: load/save, follow (translate, rotate, typed values, nudge, align, Object Properties origin/angles), two-way pins, the four commands with undo texts and prompts, helper lines, Pinned To rows | TRANSFORM_PINS.md | `features/transform-pins/`, `lib/vmap/transform-pin.ts` |
| **Texture lock ×3** | Ported: object scope (lock / scale lock, rotate keeps) and component scope (component lock) for the gizmos, the nudge and Object Properties origin and angles (with entity children); mode 0 (op+0xd0, face flags) after every mesh op; material assignment (whole mesh: mode 1; faces: 0x80); Paste Special and Snap Selected To Grid keep the UVs (no scope); Paste's placement under the cursor keeps them and refits the parameters (scope mask | 0x40). The UVs are rewritten from the face parameters, or the parameters are refitted to the UVs (CMapMesh vf259 / vf1). Mesh Projection is not ported; its pass is named in Appendix E §6 | Appendix E §8 | `lib/mesh/texture-lock.ts`, `features/texture-lock/` |
| **Paste placement** (Ctrl+V, Ctrl+Shift+V) | Ported: the point under the cursor (active view; 2D work plane + grid; 3D surface hit with the box resting on it; fallback to the most recent 2D view's centre keeping the grid offset), work-plane change, Paste Special's start-at-centre and workplane options, texture lock, pins, one undo record | Appendix G | `features/edit/paste-target.ts`, `paste-place.ts`, `paste-command.ts` |
| **Snap Selected To Grid** (Ctrl+B, Ctrl+Shift+B) | Ported: objects (first element's offset / each object, groups by child), vertices, edges and faces in the work plane's grid, undo texts, Tools menu, pins, texture lock | Appendix F, MESH.md §4.30 | `features/snap-to-grid/` |
| **UV Set** | Ported: state, label, menu, cycle; texture ops honour the set (SetFaceTextureParameters / justify / align / flip / Weld UVs edge and vertex); UV2 loads and saves | Appendix C, COLLISION_SUBDIV_UV.md | `features/uv-sets/`, `lib/mesh/uv-channels.ts` |
| **Lasso through / intersecting / backface** | Ported | SELECTION.md §7 | `viewport/pick-sides.ts` |
| **Run map** | Ported: CQBuildMapDialog (presets, settings, command line byte for byte, actions, console preview, log, status), map check before build, compile through the server (`/api/build` → source2-compiler `s2c compile-map`, off unless HAMMER_S2C) | BUILD_TONEMAP_MISC.md, MAP_CHECK.md | `features/build-map/`, `features/map-check/`, `web/server/src/services/map-build.mjs` |
| **Show helpers / editor only objects** | Ported: every FGD helper class Hammer draws (sphere, angles, line, vecline, boxes, frustum, capsule, rectangle, arc range, text, lightcone, oriented width/height, icon sprites with selection border, light shapes), vf43/45/46/47 rules, editor-only filter, model helper vf46 | HELPERS_LIGHTS.md | `features/helpers/`, `viewport/view-filter.ts` |
| **Show tools materials / Vis preview** | Ported: per-material face hiding from the asset index's material attributes, node filter for vis contributors | Appendix B | `viewport/material-filter.ts`, `viewport/view-filter.ts` |
| **Force all lights on** + map lighting | Ported: map lights (omni2 / barn / rect / environment) in the lit modes with Hammer's unit conversion, enabled / directlight rules, force override | HELPERS_LIGHTS.md §4 | `features/map-lights/` |
| **Light overlap** | Ported: baked shadow channel assignment (DSatur), overlap volumes and colours, 0.5 s update | HELPERS_LIGHTS.md §6 | `features/map-lights/light-overlap.ts`, `shadow-assignment.ts` |
| **Show collision models** | Ported: mesh collision by physics type (hulls / soup), prop physics shapes (thumbsrv `/modelphys`), the three debug lists | COLLISION_SUBDIV_UV.md | `features/collision/` |
| **Selection overlay** | Ported: selected objects tinted through the stencil, face-mode fill gate, yellow face edges | Appendix B §5, INSTANCES_OVERLAYS.md §5 | `models/selection-outline.ts` |
| **Gray out outside instance** + instances / prefabs | Ported: CMapInstance drawing and editing scope, activate / deactivate, create / bake / replace / collapse, gray-out, prefab overlay colour, prefab maps (`/api/content`), prefab editing in place with its own undo, every prefab command, TogglePrefabVisibility | INSTANCES_OVERLAYS.md | `features/instances/` |
| **Mesh subdivision** | Ported: subdivision data load/save, the patch surface (with paint and normals), set level / bake / update UVs, levels kept through mesh ops | COLLISION_SUBDIV_UV.md §2 | `lib/mesh/subdivision*.ts`, `features/subdivision/` |
| **Model animation** | Ported: sequence choice (StartingAnim / IdleAnim / activity with weights), the clock rule, CPU skinning, frame-0 reset (thumbsrv `/modelanim`) | MAP_PARTICLES_ANIMATION.md | `features/model-animation/` |
| **Particles / Restart** | Ported: info_particle_system / env_particle_glow / path_particle_rope_clientside in the 3D views with control points (orientation, data / tint CPs), snapshots (thumbsrv `/vsnap`), rope constraint and cable renderer, restart rules | MAP_PARTICLES_ANIMATION.md | `features/map-particles/`, `features/paths/` |
| **Grass / detail props** | Settings only — exact parity: CS2 content has no detail props or terrain grass | OVERLAYS_NAV_DETAIL.md §3 | — |
| **LPV sample grid** | Setting only: the grid needs compiled light-probe data (one shipped map has it) | OVERLAYS_NAV_DETAIL.md §4 | — |
| **Overlay shapes** + static overlays | Ported: CMapStaticOverlay load/save (byte-identical), projection onto meshes and models, batching, box handles, Overlay Shapes, the overlay tool (CToolStaticOverlay) | OVERLAYS_NAV_DETAIL.md §1, §6 | `features/static-overlays/` |
| **Nav always visible / markup** | Ported: doc flags, filter bits 0x80 / 0x100, nav mesh drawing from the map's .nav (thumbsrv `/nav`), CMapNavLink drawing | OVERLAYS_NAV_DETAIL.md §2 | `features/nav/` |
| **Cordons** (toggle, visible, new) | Ported: root flags saved, CMapCordon load/save, oriented overlap hiding, drawing with the helper model and pick pass, New Cordon via ScreenToWorkplane | Appendix C, BUILD_TONEMAP_MISC.md | `features/cordons/` |
| **Cycle view distance** | Ported: table, far plane, icon; ViewDistanceNext/Prev with MouseWheelControlsFarPlane; ShowEntityFarZ | Appendix C, BUILD_TONEMAP_MISC.md | `viewport/commands/view-distance-commands.ts`, `viewport/view-far-plane.ts` |
| **Tools Visualization** (view menu, found on the way) | Ported: the game's 23-mode list, per-view selection, map meshes and models drawn through their CS2 programs with the mode | TOOLS_VIS.md | `features/tools-vis/`, `config/tools-vis-modes.ts` |
| **Tonemap Scale** | Ported: popup, modes, override, saved settings, CTonemapSystem auto exposure (measured only when the range allows), scale applied to the lights | BUILD_TONEMAP_MISC.md §2 | `features/tonemap/` |
| **Paths** (found on the way) | Ported: CMapPath / CMapPathNode drawing (Bézier lines, node spheres), the Path tool core | MAP_PARTICLES_ANIMATION.md §11-12, HELPERS_LIGHTS.md §2.8 | `features/paths/` |

Also fixed during the pass: RMouse camera look (bind-manager drag-kind rule), DMX writer string table
(`m_nFieldDataStates`), entity angles precision on save, overlay paste class, vertex paint never loaded or
saved, instance copies collapsing without a `scales` prop.

## 5. Remaining gaps

Each RE document ends with its own open list; the ones that are still gaps in behaviour:

- **Anim graphs** (MAP_PARTICLES_ANIMATION.md §13): Hammer runs AnimGraph2 in the map views; the two base
  CS2 map props that use graphs (chicken, egg) need 21 / 11 node types (state machines, conditions,
  selectors, Blend1D, layers, look-at). Not ported.
- **Particles**: drawing in 2D views (the vis-mode pipeline that reads FullBright / HighContrast was not
  found), snapshot_mesh, skinned / generator snapshot functions, constraint types other than the rope
  spring, the engine's cable shader (approximated).
- **Tools Visualization**: ported (TOOLS_VIS.md): the game's mode list, per-view mode, meshes and models through
  their CS2 programs, Overdraw (TOOLS_VIS.md "Overdraw"), static overlays, particles and the sky too. UV2: CS2's mode list has no
  lightmap-UV mode, so it is never drawn in CS2 Hammer either (parity).
- **Static overlays**: how MaterialAdjustmentParams change the overlay's shading (per-instance data, not among the
  overlay shader's material variables; the values themselves are edited and saved). (Hotspot cycling and the tool
  panel are ported.)
- **Collision**: Valve's mesh simplifier, the collision-group filter (physics group table), exact patch
  normals for subdivision.
- **Nav**: hull choice, extra edge sets; nav link model preview; the Nav Links map check (needs nav link type
  vdata). (Nav link handle picking is ported.)
- **Map check**: Nav Links (no nav link type vdata); Missing reference uses approximated per-class reference
  lists. (Proxy Target Cycle is ported; the progress dialog cannot trigger in the browser.)
- **Tonemap**: the GPU luminance histogram (a mean-luminance stand-in measures instead).
- **LPV grid**: needs compiled light-probe data.
- **Lights**: sky / indirect light of unbaked maps (inferred), shadows, cookies.
- **Path tool**: complete (PathPointManipulator, ported, only serves the `path_position` helper, which no CS2 class
  uses).
- **RE only** (behaviour ported, a detail unsettled): see each document's open list.

**Corrections to other docs:** ENTITIES.md / BUILD_RENDER.md said selected objects get no tint (corrected
there); TOOLBAR.md D §7 said collision replaces the normal draw — it does not (COLLISION_SUBDIV_UV.md);
ADDRESSES.md names 0x18080c900 `CMapNode::GetParent`, in 20261112 it returns node+0x370.

## Appendix A: Gizmo transform space, transform pins, workplane (hammer.dll build 20261112)

Tags: **[D]** read in a decompile, **[I]** inferred. All addresses are 20261112 (Ghidra "/hammer.dll").
`S` = `g_HammerSettings` (0x1824c9470). `doc` = `CMapDoc` (session+0x138). Decompile dumps used for this
note: `scratchpad/re/gw/*.c`.

---------------------------------------------------------------------------------------------------

### 1. Transform space (world / local gizmo axes)

#### 1.1 Storage, values, default, persistence

| item | value | tag |
|---|---|---|
| field | `S+0x38`, int. Getter 0x1802c3810 (generic `return this+0x38`, shared with other classes), setter 0x18084b790 | D |
| values | **0 = world**, **1 = local** (selection's local space). Every reader tests `== 1` for local | D |
| default | 0 (world). Loader 0x180848e30 writes `param_1[0xe] = 0` (int index 0xe = +0x38) unconditionally on every load | D |
| saved key | **none**. Neither the loader nor the saver 0x18084c2a0 reads/writes +0x38; it resets to world every launch | D |
| change event | setter fires `EventGizmoTransformSpaceChange_t {int newValue}` (0x1808438d0) only when the value changes | D |

Setter 0x18084b790 [D]:
```
void SetTransformSpace(S, int v) { if (v != S->space) { S->space = v; fire EventGizmoTransformSpaceChange_t(v); } }
```

#### 1.2 Commands that change it

- `HammerApp/ToggleTransformSpace` 0x180123600 [D]: `S.SetTransformSpace(S.GetTransformSpace() != 1); FUN_181481320(g_pHammerApp)`.
  So 0→1, 1→0, any other value →1. `FUN_181481320` = `g_pHammerApp+0x198 = 1` (a "refresh bars" dirty flag) [D body, I purpose].
  This command has **no key** in hammer_key_bindings.txt; it is the two toolbar buttons only.
- `HammerEditorSession/ToolPivotPicker` (key **TAB**) [D]:
  - press 0x180138400: `session+0x188 = 0`;
  - hold callback (slot 0x140) 0x180138410: temporary tool: remember current tool/mode, `SetActiveTool(24 = CToolPivotPicker, mode, 0, 0)`, `session+0x188 = 1`;
  - release 0x180138490: if `session+0x188` (was held → pivot picker active) restore the remembered tool;
    **else (a tap) do exactly ToggleTransformSpace** (`set(get != 1)` + `FUN_181481320`). Then `+0x188 = 0`.
  So **tapping TAB toggles world/local**, holding TAB is the pivot picker.

#### 1.3 Status bar message [D]

The session registers (0x18012d0e0) `FUN_180148060` on `EventGizmoTransformSpaceChange_t`:
```
FUN_1808a0260(doc ? doc+0x130 : 0);           // redraw the selection [D 2026-12-11]: the selection manager's current-mode set (+0x50 + mode·8, mode +0x10 < 8) vf 0x70 lists its nodes; each gets vf 0x760(1) (redraw) and its attached dependents (+0x180 / +0x188) vf 0x200(1) (invalidate render). Browser: the views re-render from the store write, nothing to port
FUN_18089c2e0(v == 1 ? "Using selection's local space for gizmo axes."
                     : "Using mapdoc world space for gizmo axes.", 0);
```
Fires for every actual change (toolbar button or TAB tap).

#### 1.4 Toolbar buttons [D]

Editing-bar table at 0x18227eb00 (0x30-byte rows: id, active icon, icon, label, cmd hash +0x20, target +0x24
(0 app, 1 session), checkable +0x28):

| id | label | cmd hash | target | checkable |
|---|---|---|---|---|
| 0 | Use world space axes for gizmo | 0xa9fceeb0 (ToggleTransformSpace) | app | 1 |
| 1 | Use selection's local space axes for gizmo | 0xa9fceeb0 (same) | app | 1 |
| 2 | Pick workplane from objects and surfaces | 0xc2cca3a0 (ToolWorkPlane) | session | 1 |
| 3 | Reset the workplane | 0xd29fabc4 (ResetWorkPlaneAndCamera per TOOLBAR.md) | session | 0 |
| 4 | Lock the workplane | 0x4ccae4b3 (LockWorkPlane; same hash as the settings key "LockWorkplane") | session | 1 |
| 5 | Enable Transform Pins | 0x4f2fda76 (ToggleTransformPins) | app | 1 |

Icons: `hammer/coordinate_frame_world[_activated].png`, `coordinate_frame_local…`, `workplane_tool_icon…`,
`workplane_reset_icon…`, `workplane_lock_icon…`, `toggle_transform_pin…`.

Checked state, refresh 0x1801c4ea0 (all) and 0x1801c5390 (space only):
```
btn[0].checked = (S.space == 0);   btn[1].checked = (S.space == 1);
btn[4].checked = S.lockWorkplane (+0x48);   btn[5].checked = S.transformPins (+0x49);
```
Ids 0/1 are in an exclusive QActionGroup (0x1801c57a0, per SELECTION.md). Clicking either one runs the
toggle, so clicking the already-checked button still flips the space [D 2026-12-11: the builder 0x1801c4720 makes
one command action per row (FUN_18130af90, `connect(triggered())` to its command, hash 0xa9fceeb0 for both) and puts
ids 0/1 in a default (exclusive) QActionGroup; CS2's Qt5Widgets 5.15.2 QAction::activate (+0x5d00) emits
triggered(true) for the checked action of an exclusive group (+0x5da4 `mov dl, 1; call +0xbbd0`) and returns
without unchecking, so the command runs; the refresh 0x1801c4ea0 re-checks by the space. Port `toolbar-buttons.ts`
press() runs the command whatever the checked state: matched].

#### 1.5 How the gizmo frame is built (readers of +0x38)

**Gizmo setup call** (every tool): `gizmo = tool->vf 0x1d0()`; `CGizmo::vf9` 0x1806b6ea0
`(type, entityKind, space, refPoint, pivot, boundsMin, boundsMax, objectMatrix, workplaneMatrix)`.
Gizmo types (helper chosen by CGizmo::vf9): 0 translate (+0x60), 1 pivot (+0x2e0), 2 rotate (+0xd68),
3 scale (+0x578, CScaleGizmoHelper), 4 select-mode box scale (+0x810, CBoxScaleGizmoHelper) [D: offsets,
and the helpers by the vtables their constructors 0x1806c0540 / 0x1806bb3a0 write (SELECTION.md §8.1b); the
mode map Select→4, Translate→0, Rotate→2, Scale→3, Pivot→1 is the mesh tool's, 0x1800b6020]. The two box
arguments of vf9 are boxes (min, max) each: +0x1fc (world / work plane) and +0x214 (local).

`CBaseGizmoHelper::vf1` 0x1806b89d0 stores them and picks the **axes matrix** (helper+0x148) [D]:
```
helper.entityKind(+0x1f8) = entityKind; helper.space(+0x130) = space;
helper.pivotMoved(+0x134) |= (refPoint != pivot);
helper.refPoint(+0x1d8) = refPoint; helper.pivot(+0x1e4) = pivot;
helper.boundsMin(+0x1fc) = boundsMin; helper.boundsMax(+0x214) = boundsMax;
helper.objectMatrix(+0x178) = objectMatrix;  helper.workplaneMatrix(+0x1a8) = workplaneMatrix;
helper.axes(+0x148) = (space == 1) ? objectMatrix : workplaneMatrix;     // full 3x4 copy
```
So **world mode = the workplane's to-world matrix** (identity for the default workplane, so true world axes);
**local mode = the object matrix** the tool supplies.

**Objects (CToolSelection), 0x1803a9f80** [D] (also 0x1803a8fc0 for re-centering):
```
set = tool+0xf8 (CObjectSelectionSet); n = set.vf28()  (count, +8);  first = set.vf13() (list[0] or null)
entityKind = n>=2 ? 1 : (n==1 && first is CMapEntity && FUN_1800cf2d0(first) /*has model*/ ? 2 : 0)
refPoint = set.vf47 (0x1809353d0);   pivot = set.vf 0x238
objectMatrix = FUN_1800cefd0:
    multiLocal = (n >= 2 && S.space == 1)
    gt = gizmo ? gizmo.vf4() (current type) : 5
    if (first) {
        if (first.vf 0x5c0(set, &m)) -> m                        // node-specific override (classes not checked)
        else if ((multiLocal && gt == 0) || n == 1) -> first.vf 0xa0()   // node world matrix (rotation+origin)
    }
    else identity
bounds: if (S.space == 1 && n == 1 && first) (min,max) = first+0x14c / first+0x158   // node's own (local) bounds [D 2026-12-11: GetBounds vf 0x2d8 and the bounds update 0x18085eb10 → vf188(+0x134, +0x14c) use +0x14c/+0x158 as the local box]
        else FUN_1800cf0e0:
            if workplane is default (FUN_180924f50: rotation part == identity)
                 (min,max) = set+0x60 / set+0x6c (cached world AABB)  [D 2026-12-11: vf43 0x1800ccbb0 = &set+0x60; vf44 0x1801df3c0 refills it from vf 0x2e8 = CObjectSelectionSet::vf93 0x1809338b0, the union of each node's +0x134/+0x140 world box (0x180865690), and sets +0x79 when it moved > 0.01]
            else set.vf45(doc+0xe0c /*workplane to-local*/, &min, &max)  // union of node bounds in workplane space
workplaneMatrix = doc+0xdcc (workplane to-world)
gizmo.vf9(gt, entityKind, S.space, refPoint, pivot, min, max, objectMatrix, workplaneMatrix)
```
Consequences [D]:
- single selection, local: axes = the node's own rotation [D 2026-12-11: `vf 0xa0` is CMapPoint::GetLocalTransform 0x1809eb280
  (no override in CMapNode / CMapMesh / CMapEntity / CMapGroup): the matrix of origin +0xa0 and angles +0xac alone
  (0x180bf51f0), so a parent group's rotation is **not** included; port `gizmo-frame.ts` already uses `angles`];
- multi-selection, local, **translate**: axes = the **first selected node's** world matrix (`list[0]`);
- multi-selection, local, rotate/scale/other: objectMatrix = identity, and since space==1 the axes are
  identity = **world axes, not the workplane**;
- world mode (any count): axes = workplane (identity by default).

**Mesh components (CBaseMeshSelectionTool), 0x1800b6020** [D]:
```
cs = tool+0x230 (component set: CPolyVertex/Edge/FaceSelectionSet)
refPoint = cs.vf47
if (S.space == 1) { frame = cs.vf46(); pivotLocal = frame.origin; inv = inverse(frame) }
else              { frame = identity; inv = identity; pivotLocal = cs.vf 0x238() }
if workplane default: (wmin,wmax) = cs.vf43 (cached AABB) else cs.vf45(workplane to-local)  // bounds in workplane
(lmin,lmax) = cs.vf45(inv)                                // bounds in the component frame
type = map(toolMgr+0x64 manipulation mode): 0→4, 1→0, 2→2, 3→3, 4→1, else 0
if (S.space == 1 && gizmo.type == 4) refPoint = frame.origin
gizmo.vf9(type, cs.count > 1, S.space, refPoint, pivotLocal, wmin, wmax /*see note*/, frame, workplane to-world)
```
(the decompile passes `&local_d8, local_c0` = the workplane bounds and the frame-space bounds [D 2026-12-11: the call
0x1800b62da passes each pair as **one pointer to a contiguous {min, max} box**: stack +0x30 = &rsp+0x70 (work-plane
box: cs vf 0x158 or vf 0x168(work plane to-local) write min at +0x70 and max at +0x7c), +0x38 = &rbp−0x78 (frame box,
vf 0x168(inverse frame) → −0x78 / −0x6c), +0x40 = the frame, +0x48 = the work plane to-world]). The gizmo undo command also gets flag `|= 8` when local
(`CBaseMeshSelectionTool::vf2` 0x1800b3640) [D].

Component frame `cs.vf46` [D outline, details I]:
- `CPolyFaceSelectionSet::vf46` 0x18091eaf0: takes the **first face island of one mesh** (0x18091e4c0:
  `FindFaceIslands`, first island), then 0x1808c45d0(polymesh, faces, meshWorldMatrix):
  normal = normalized sum of the faces' world normals (0x180cc2c40), tangent = sum of each face's texture
  axis (texture channel 0 face data), origin = average face centre (0x1808c1be0). If the normal sum or tangent
  sum has length < 1 (they cancel), uses the **first face's** normal and tangent instead. If the mesh sits under a
  CMapDeformer, the frame is passed through the deformer (0x1809dcac0 / 0x180c1ef50).
- `CPolyEdgeSelectionSet::vf46` 0x1809169d0 → 0x1808c3d20: from the edges' connected faces
  (`GetFacesConnectedToEdge`); finds a face shared by the edges, edge direction from its two vertices
  (0x180ccb3f0 / 0x180ccb060), normalized.
- `CPolyVertexSelectionSet::vf46` 0x18090f500 → 0x1808c4eb0: via the faces/edges around the vertices.
- All three write a 4x4 with last row (0,0,0,1); identity when nothing qualifies.
  The axis construction of the three is settled in SELECTION.md ("Faces, CPolyFaceSelectionSet vf46" and after).

**Workplane tool gizmo** 0x1803cba40 [D]: passes the workplane to-world matrix as **both** objectMatrix and
workplaneMatrix, pivot = workplane origin, so its gizmo is on the workplane axes in either space.
Texture-projection tool 0x1803bcb60 also forwards `S.space` to its gizmo [D].

**Snapping in local mode** 0x1800cf970 [D]: when the tool builds its CSnapContext for a gizmo drag with
`param_3 == 1` and `S.space == 1`, the snap work plane is replaced by the gizmo's frame
(`gizmo.vf 0x50` → `CWorkPlane::FromMatrix` 0x180924be0); otherwise it uses `doc` workplane. So in local mode the
grid snap happens in the gizmo's local axes. (The gizmo snap providers' slots 4 and 5 pass 1: WORKPLANE.md §3.3.) `CSnapContext(grid,
angleSnap, workplane, owner)`.

---------------------------------------------------------------------------------------------------

### 2. Transform pins

#### 2.1 What a pin is [D]

`CMapNodeTransformPin` (embedded element, attribute `transformPin` on CMapNode, attr table 0x180b44240,
vtable 0x18175a600). Property help text: a node may be pinned to another node so that its transform is
computed relative to the target (moves and rotates with it, with a relative offset); "transform pins can be
globally toggled on the toolbar".

| field | attr name / label | offset | notes |
|---|---|---|---|
| target node | (handle) | +0x28 (`FUN_1807570a0`) | the node pinned to |
| owner node | — | via `GetClassName()` (misnamed; returns the owning node) | |
| `m_vOffsetOrigin` | `offsetOrigin` "Offset Origin" | +0x30 vec3 | "relative position offset of this node from the target" |
| `m_vOffsetAngles` | `offsetAngles` "Offset Angles" | +0x3c QAngle | "relative rotation offset" |
| `m_bTwoWay` | `twoWay` "Two way pin" | +0x48 bool | "transforming this node will transform the target… Normally when disabled, moving this object will not affect the target and will instead update the pin offset values." |
| `m_bPinAngles` | `pinAngles` "Pin Angles" | +0x49 bool | "If disabled this node will only translate with the target node" |
| re-entrancy guard | — | +0x4a | |

Node's pin: `node+0x1a0` holder, `+0x28` target (0x180865590). "Unpin Selected" exists (UI.md).
Terrain classes don't support pins (DOCUMENT.md vf53).

#### 2.2 Setting [D]

| item | value |
|---|---|
| field | `S+0x49` bool, getter 0x180847b60, setter 0x18084c160 (fires `EventTransformPinsEnabledChange_t`) |
| default | **1 (enabled)**, written unconditionally by the loader 0x180848e30 (`+0x49 = 1`) |
| saved key | **none** (not loaded, not saved) |
| command | `HammerApp/ToggleTransformPins` 0x180127900, key **Shift+Alt+P**: `set(!get)`; then `FUN_180140590(session)` for every open session (`app+0x58/+0x60` list) |
| status message | none |

#### 2.3 What the setting changes [D]

- **Pin update when the target moves**, `CMapNodeTransformPin::vf4` 0x180b45ec0:
  ```
  owner = pin.owner; if (!owner || owner+0x3c8 != 0) return;
  for (p = parent(owner); p; p = parent(p)) { t = p.pin.target; if (t && t+0x3c8 != 0) return; }
  if (!S.transformPins && !FUN_180866be0(owner)) RebaseOffset(pin)   // 0x180b46fd0
  else                                          ApplyPin(pin)       // 0x180b470d0
  ```
  - `ApplyPin` 0x180b470d0: `W = target.world(vf 0xa0) * Matrix(offsetAngles, offsetOrigin)`; if `pinAngles`
    `owner.SetOriginAndAngles(vf 0x350)(W.origin, MatrixAngles(W))` else `owner.SetOrigin(vf 0x88)(W.origin)`.
  - `RebaseOffset` 0x180b46fd0: `M = target.worldInverse(vf 0xa8) * owner.world(vf 0xa0)`;
    `offsetOrigin = M.origin`; `offsetAngles = pinAngles ? MatrixAngles(M) : 0`; then `owner.vf 0x760(1)` (dirty).
  - So with pins **off**, moving a target does not move pinned nodes; their offsets are re-based to keep them
    where they are. `owner+0x3c8` is the node's transform-scope mode [D] (2026-12-11; was [I] "likely being
    transformed"; 20261112): the scope interface at node+0xe0 (vtable 0x18175bb98) slot 0 BeginScope 0x180850af0
    stores the mode at +0xe0+0x2e8 = node+0x3c8 and calls BeginScope on every child (the +0x1f8 / +0x200 handle list,
    `children`, DOCUMENT.md; each IsA-checked against DAT_1824ca300), slot 1 EndScope 0x180850bc0 walks the same list.
    A gesture opens it through CObjectSelectionSet vf57 0x180933760 (each selected node's +0xe0 vf0(1, kind)) and closes
    it through vf62 0x180934600 (vf1, which runs the pins again: `pin-scope-end.ts`, TRANSFORM_PINS.md), the
    component tools with mode 2, and CMapMesh's own setters (vf17 / vf18) and a group's child transforms open mode 1
    around one store. So inside a gesture every selected node and every descendant has +0x3c8 != 0. Port: pin-edit.ts
    passes the gesture's node set as `moving`, and the object gizmo's set is withChildren(selection) (gizmo-target.ts:
    the selection and all descendants), the same nodes; test pin-scope.test.ts (a group scaled by 2: its child pinned
    to a sibling keeps the gesture's place instead of being put back at the pin offset). Not modelled: the one-store
    scopes a mesh or a group child gets when a pin cascade (ApplyPin → vf 0x88) moves it, which matter only for a
    follower whose ancestor is pinned to that same cascaded node.
    `FUN_180866be0` walks parents for a node with vf 0x100 true and then tests `FUN_18092e0c0`: it is true while an
    ancestor world is in a load pass [D] (2026-12-11; was [I]: "inside an evaluated prefab/instance"). vf 0x100 is
    IsWorld (CMapNode 0x18009db60 `xor al, al`; CMapWorld 0x180089680 `mov al, 1`); 0x18092e0c0 is `world+0x2e10 > 0`.
    That counter is raised only for the duration of CMapWorld::vf127 0x180926840 (the per-node vf127 pass with
    progress phase 4, restored at 0x18092692e) and 0x18092e1a0 (world setup, "worldspawn", restored at 0x18092e3d7);
    both run from the document's post-load setup 0x18088bf20 ("defaultcamera", "mapVariables", "visbility") and
    0x18088c530. No edit runs inside them, so for every move the browser makes the test is false: pin-follow.ts
    (already matched; test pin-follow.test.ts "pins disabled: the target moves alone and the offset is re-based").
- **Two-way**, 0x180b45d30 (owner moved): only if `S.transformPins && pin.twoWay`, moves the target so the offset
  holds (`target = owner.world * inverse(target*offset) * target`, origin only unless pinAngles); otherwise
  `RebaseOffset`.
- **Drawing**, 0x180b46250: pin helpers drawn only if `!S+0x2d (ShowGameObjectsOnly) && S+0x37 (ShowHelpers) &&
  S.transformPins && renderMode != 4`, both nodes visible (`+0x370`), and owner or target selected (`+0x1f0`):
  a line between the two origins when they are > 4 apart (colours 0xc080ffff / 0xc0ff8080), an arrow in the
  middle when > 8 apart (0xffa0e0e0; a second reverse arrow 0xffe0a0a0 when twoWay), a marker at the owner
  (0xfff81010, size 16, 2) and, if > 1 apart, at the target (0xff00e0e0, 16, 1.8).

#### 2.4 `FUN_180140590(session)` [D]

Generic "re-evaluate what the session shows" (also used by ShowGameObjectsOnly, ToolsMaterials, VisPreview,
ShowParticles): pushes `S+0x2e` / `S+0x30,+0x2d` / `S+0x2d` into the doc's render filter (0x180893650,
0x180891fa0), refreshes the scene (0x181443780), runs the visibility pass (0x180894aa0(doc, 0): every node of the world through 0x180894ca0, which re-evaluates IsNodeVisible 0x180891cd0 with the new filter, then the bounds update 0x18085eb20), redraws views (0x1801831a0(viewMgr,1)), and calls 0x18097a840 on each CMapDotaTileGrid of `doc+0x98` (0x1800e3e10 collects by that class; vf 0x608 on its +0x9a0 children), which CS2 maps never hold [D 2026-12-11]. So for pins, as for the other toggles, the effect is the visibility pass and a redraw; the port's view filter reads the toggle, which does the same.

---------------------------------------------------------------------------------------------------

### 3. Workplane

#### 3.1 CWorkPlane struct (0xb4 bytes) [D]

From `CWorkPlane::FromOriginAxes` 0x180924ce0 (wp, origin, xAxis, yAxis) and `FromMatrix` 0x180924be0:

| off | content |
|---|---|
| +0x00 | origin (vec3) |
| +0x0c | X axis |
| +0x18 | Y axis |
| +0x24 | to-world 4x4 (rows: `[x.x y.x z.x o.x] [x.y y.y z.y o.y] [x.z y.z z.z o.z] [0 0 0 1]`), Z = X × Y |
| +0x64 | to-local 4x4 = inverse(to-world) (0x180c00620) |
| +0xa4 | normal (= Z axis) |
| +0xb0 | plane distance = dot(normal, origin) |

`CWorkPlane::Init` 0x180924b90 only zeroes the X/Y axes (a member-init helper). `IsDefault` test
0x180924f50 = origin (0,0,0), X (1,0,0) and Y (0,1,0), exactly [D 2026-12-24].

#### 3.2 Where state lives [D]

| where | what |
|---|---|
| `doc+0xda8` .. +0xe5c | **current workplane** (CWorkPlane): origin +0xda8, X +0xdb4, Y +0xdc0, to-world +0xdcc, to-local +0xe0c, normal +0xe4c, dist +0xe58 |
| `doc+0xe5c` .. +0xf10 | **default workplane** (the reset target; its to-world at +0xe80). Identity [D 2026-12-11: CMapDocSession::CMapDocSession 0x180163120 runs CWorkPlane::Init 0x180924b90 on it (0x1801631c7), clears +0xf10, then FromOriginAxes 0x180924ce0(+0xe5c, (0,0,0), (1,0,0), (0,1,0)) (0x180163219); "doc" in this table is the session object] |
| `doc+0xd80` byte | `current.toWorld == default.toWorld` (recomputed on every set, 0x180bff4e0 matrix compare). BUILD_RENDER's "session+0xd80" is this doc field |
| `doc+0xd98` | active CMapWorkplaneMarker (or null), linked into the marker's list (`doc+0xd88/+0xd90`, marker `+0x100`) |
| marker `+0x4a9` byte | marker "active" flag (0x180a96d00, marks node dirty) |
| `S+0x48` bool | **LockWorkplane** (settings key `"LockWorkplane"`, section "General", default 0, saved) |

#### 3.3 Setting the workplane: `CMapDoc::SetWorkPlane` 0x1801635d0(doc, wp, mode, instanceArg, marker) [D]

```
if (doc.current.toWorld == wp.toWorld && mode != 2) return;      // no change unless forced (mode 2)
doc.current = *wp;                                               // 0xb4 bytes
doc+0xd80 = (doc.current.toWorld == doc.default.toWorld);
for each view in viewMgr (doc+0x130) for each renderable at view+0x188: renderable.vf 0xf8()   // invalidate
if (doc.activeMarker && doc.activeMarker != marker) doc.activeMarker.SetActive(false);
unlink doc.activeMarker; if (marker) { link marker; marker.SetActive(true); }
fire EventWorkPlaneChange_t (0x180164a50) on doc listeners (doc+0x30 and doc+0x28 owner +8)
FUN_180182dd0(doc.session.viewMgr, mode == 1, instanceArg)       // re-orient 2D views
```
`FUN_180182dd0` [D]: for every **2D** view (type 0/1/2) — except the active one when `mode == 1` — rebuilds
its camera basis from the workplane (X = +0xdb4, Y = +0xdc0, N = +0xe4c) via 0x181422b40(cam, a, b, c):
type 0: (−N, −X, Y); type 1: (X, Y, N); type 2: (Y, −X, N); 3D views: 0x181422ab0/0x181422f40/0x181422af0
(reset). With `instanceArg == 0` it then re-centres each of them (0x180171540): when the active selection set (doc+0x120, slot = selection mode) is not empty (vf 0xd8), on its world bounds' centre (0x18089f310 = set vf 0x158 → FUN_18086d750, (min + max) · 0.5), else on the plane origin (+0xda8); with an instance, on its +0xa0 [D 2026-12-11]. Port `workplane/selection-centre.ts` (component modes included, through activeSetBounds).
The argument semantics of 0x181422b40 are settled in WORKPLANE.md §4.

#### 3.4 Reset [D]

- `HammerEditorSession/ResetWorkPlane` and `ResetWorkPlaneAndCamera` (**Shift+Alt+Q**) 0x180141f70:
  `SetWorkPlane(doc, doc+0xe5c /*default*/, 0, 0, 0)`; with camera: `FUN_18014c6a0(session)`.
- `FUN_18014c6a0`: finds the first view whose vf 0x18 is true (the active view) and returns unless it is 3D
  (`+0x84 >= 3`); then `FUN_1801726c0(view, doc+0xdcc /*current to-world 3x4*/)` — re-orients the 3D camera to
  the workplane (camera axes expressed through the workplane matrix, 0x181422830 / 0x180bfa9b0 / MatrixAngles
  0x180bfc760 / set angles 0x181422780). The camera math: WORKPLANE.md §4.3.
- `ReorientCameraToWorkplane` (Shift+Alt+W) 0x18014c760: same `FUN_18014c6a0`, but **beeps** (QApplication::beep)
  if the active view isn't 3D or there is none.
- Workplane tool: `ResetWorkPlane` 0x1803caf10 (same reset); `ResetWorkPlaneAndDropTool` (**Esc**) 0x1803caf50:
  reset, then `SetActiveTool(g_SelectionModeToToolId[current selection mode], 0, 0, 1)`.
- No status message for any of these.

#### 3.5 Lock [D]

- `HammerEditorSession/LockWorkPlane` 0x180141fc0 (Ghidra mislabels it "Cmd_ResetWorkPlaneAndCamera"):
  `S.SetLockWorkplane(!S.GetLockWorkplane())` (getter 0x1808478f0 = `+0x48`, setter 0x18084b8f0 fires
  `EventWorkplaneLockChange_t`; no listener for that event was found). No status message, no key binding.
- Only reader besides the toolbar: `FUN_180138a20`, the session's **EventActiveInstanceChanged_t** handler
  (registered in 0x18012d0e0):
  ```
  if (!S.lockWorkplane) {
      wp = newInstance ? CWorkPlane::FromMatrix(newInstance.vf 0xa0() /*world*/) : doc+0xe5c /*default*/;
      SetWorkPlane(doc, wp, 0, newInstance ? newInstance : evt[0], 0);
  }
  ```
  So by default, **entering an instance for editing snaps the workplane to the instance's transform** and leaving
  restores the default; **Lock** keeps the current workplane. (Instance bar has a " Local Workplane" button with
  `workplane_instance_reset.png`, 0x1801cbbd0 — not decompiled.)

#### 3.6 CToolWorkPlane (tool 12, Shift+Q) [D]

Bindings (context ToolWorkPlane): LMouse = PickWorkPlaneFromSurface, Shift+LMouse = PickWorkPlaneFromObject,
Shift+T = WorkPlaneModeTranslate, Shift+R = WorkPlaneModeRotate, Esc = ResetWorkPlaneAndDropTool,
Space/Enter = DropTool, Ctrl+D = CreateWorkplaneMarker, ToggleSnapping. Cursor
`workplane_tool_cursor.png`. DragWorkPlane (0x1803cae10 / 0x1803cae70) has no binding.

**PickWorkPlaneFromSurface** 0x1803cb450:
```
view = active view; ctx = view.vf 0x50()
hit = (view is 3D) && TraceFirstAccepted(view, ctx, mask 0x98)        // 0x1803cac80: view.vf 0x68, first hit whose vf8 accepts
if (hit && FrameFromHit(hit, &origin = hit.point(+0x18), &X = (1,0,0), &Y = (0,1,0), &node)) // 0x1803ca930
     wp = FromOriginAxes(origin, X, Y)
else if (!FallbackPick(view, ctx, &wp)) return                         // 0x1803c9fa0
if (node is CMapWorkplaneMarker) wp = FromMatrix(node.world), SetWorkPlane(doc, wp, 0, 0, node)
else SetWorkPlane(doc, wp, 0, 0, null)
```
`FrameFromHit` 0x1803ca930 (node = dynamic_cast<CMapNode>(hit.object)):
- **CMapMesh**: 0x1803ca550 — frame from the hit face of the polygon mesh (nearest face to the hit point among
  the hit candidates; WORKPLANE.md §3.2) → returns true;
- **CMapEntity**: AngleVectors(entity angles) → F, L, U (0x180bfb8e0 returns forward, *left* (matrix column 1),
  up). n = hit normal (+0x24). Pick the axis by `|axis·n|`: F most aligned → use L; L most aligned → use U;
  U most aligned → use F. Then `Y = normalize(n × chosen)`, `X = normalize(Y × n)`; origin stays the hit point.
  So the plane lies on the hit surface (normal = hit normal) with X from the entity's rotation;
- **CMapLocator**: origin = locator origin (+0xa0), X = F, Y = L of its angles (+0xac); hit ignored;
- else false.

`FallbackPick` 0x1803c9fa0 (2D views, misses, other node types):
- ray = view.vf 0x40(ctx) → segment start/end;
- 2D view: plane through the **current workplane origin** with normal = the 2D camera's view direction;
- 3D view: the **current workplane plane** (normal +0xe4c, dist +0xe58);
- segment/plane intersection (|t| in [0,1], 0.001 epsilon); hit point snapped with a CSnapContext
  (grid size, angle snap, current workplane; 0x1808af860);
- result: **same axes as the current workplane**, origin moved to the snapped point. Returns false if no hit.

**PickWorkPlaneFromObject** 0x1803cb690: same trace; for CMapMesh / CMapEntity / CMapLocator:
`origin = node+0xa0 (origin)`, `(F, L, U) = AngleVectors(node+0xac angles)`, `wp = FromOriginAxes(origin, F, L)`
(Z = F × L = U). So the workplane takes the object's origin and rotation. Markers as above. Otherwise the
fallback.

**Modes**: Translate 0x1803cbc00 = 0x1803cba40(tool, 0); Rotate 0x1803cbc10 = 0x1803cba40(tool, 2): sets up the
tool gizmo (type 0 translate / 2 rotate) on the workplane (origin, axes), `gizmo.vf 0x60(1)`, `tool.vf 0x1c0(1)`.
How a gizmo drag writes back into the workplane is **not decompiled** (gizmo callbacks of CToolWorkPlane).

**CreateWorkplaneMarker** 0x1803cb000: undo "Create Workplane Marker"; creates a CMapWorkplaneMarker (0x180a95f80)
with the current workplane's transform (0x180924bb0 → 0x180a1f9e0), active, adds it to the doc and selects it,
then `SetWorkPlane(doc, FromMatrix(marker.world), 0, 0, marker)`.

Other: `ToolSelection/AlignWorkplaneToObject` (Alt+Q) 0x1803a4160: `SetWorkPlane(doc, FromMatrix(first selected
.world), 0, 0, 0)`. `AlignObjectsToWorkplane` (Alt+E) 0x1803a41f0 prints "Must select one or more objects to
align to the workplane." / "Aligned %i objects to the workplane." (not decompiled here). CMapWorkplaneMarker has
`m_bReorientCamera` ("double clicking on the marker will re-orient the camera in addition to setting the
workplane").

#### 3.7 What the workplane affects [D unless noted]

- **Gizmo axes in world mode** = workplane to-world (§1.5); object/component bounds are measured in workplane
  space when it isn't default.
- **Grid snapping**: `CWorkPlane::SnapPointToGrid` 0x180924ff0 (`p_local = toLocal·p; round to grid;
  p = toWorld·p_local`); every tool snap context copies `doc+0xda8` (tool snap helper 0x18090b5e0, 0x1800cf970)
  (APP.md).
- **Grid drawing**: 3D grid quad on the workplane (origin/axes doc+0xda8/+0xdb4/+0xdc0); 2D colours keyed on
  `doc+0xd80` (BUILD_RENDER.md). 2D view cameras re-oriented by `SetWorkPlane` (§3.3).
- **Texture align**: Align World/Face use workplane to-local (doc+0xe0c), cylinder uses to-world (UI.md).
- **Creation/drops**: tools snap and place through the snap context (workplane); the physics tool has
  "Workplane defines gravity" (tool+0x3b9) [from UI.md]. Per-tool creation planes not re-checked here.

---------------------------------------------------------------------------------------------------

### 4. Status-bar messages (`FUN_18089c2e0(text, 0)`)

| trigger | text |
|---|---|
| transform space becomes 1 | `Using selection's local space for gizmo axes.` |
| transform space becomes anything else | `Using mapdoc world space for gizmo axes.` |
| ToggleTransformPins, Lock, Reset, ToolWorkPlane, picks | none |
| AlignObjectsToWorkplane | `Must select one or more objects to align to the workplane.` / `Aligned %i objects to the workplane.` (strings, handler not decompiled) |
| ReorientCameraToWorkplane without a 3D active view | no text, `QApplication::beep()` |

---------------------------------------------------------------------------------------------------

### 5. Once not settled (all read since, 2026-12-24)

1. Settled (SELECTION.md): the axis construction of the component frames (0x1808c45d0 face, 0x1808c3d20 edge, 0x1808c4eb0 vertex).
2. Which node classes override `vf 0x5c0` (custom gizmo matrix) in CToolSelection. [G21: only CMapLatticeControlPointLocator::vf184 0x180a27310 (DOCUMENT.md slot 184); ported 1:1 (lib/deform/control-point-frame.ts, [I_CLOSED_G21_VIEWS_PINS.md](I_CLOSED_G21_VIEWS_PINS.md) §6b). The local snap frame is gizmo+0x18 = this object matrix, frozen during a drag (tool +0x3b2): [I_CLOSED_G21_VIEWS_PINS.md](I_CLOSED_G21_VIEWS_PINS.md) §6]
3. Node `+0x14c/+0x158` is the node's local box, built by the bounds update FUN_18085eb20 (WORKPLANE.md §7); the object
   set's `+0x60/+0x6c`: SELECTION.md §8.
4. The mesh-face branch of FrameFromHit (0x1803ca550): WORKPLANE.md §3.2.
5. CToolWorkPlane's gizmo drag: WORKPLANE.md §3.3. DragWorkPlane has no binding and only looks up the active view.
6. Settled (WORKPLANE.md §4): 3D camera math in 0x1801726c0 and argument order of 0x181422b40 (2D camera basis).
7. The default workplane at doc+0xe5c is the identity (CMapDocSession ctor 0x180163120, §3.1's table).
8. `owner+0x3c8` and `FUN_180866be0` in the pin update: §2.3.
9. 0x1800cf970 has one caller, 0x1800cfaf0 (0x1800cfc61), the gizmo snap provider's slot 5, and gets 1 there
   (WORKPLANE.md §3.3).

## Appendix B: View filter toggles (hammer.dll 20261112)

All addresses are build 20261112 (Ghidra "/hammer.dll"). [D] = read in the decompile, [I] = inferred.
`g_HammerSettings` = 0x1824c9470. Settings loader = **0x180848e30** (20261124 docs: 0x180848e20), saver
0x18084c2a0. Loader reads KeyValues sections "General", "2D Views", "3D Views", ... [D]

### 1. Summary table

| command (handler) | settings off | getter / setter | saved key (section) | default | status message | refresh after toggle |
|---|---|---|---|---|---|---|
| ToggleShowHelpers 0x180123640 | +0x37 | 0x180847a60 / 0x18084bda0 | `Show Helpers` (General) | **1** | none | app UI dirty; per session: doc+0x678=1 (0x180894a90), 0x1801831a0(session+0x130,1), render refresh 0x181443780 |
| ToggleShowGameObjectsOnly 0x1801244f0 | +0x2d | 0x180847a30 / 0x18084bc80 | `Show Game Objects Only` (General) | **0** | none | FUN_180140590(session) for every session |
| ToggleShowVisContributorsOnly 0x180124560 | +0x2e | 0x180847b10 / 0x18084bf70 | **not saved**: loader forces 0 | **0** | none | FUN_180140590 |
| ToggleToolsMaterials 0x1801245d0 | +0x30 | 0x1802a3010 / 0x18084c0b0 | **not saved**: loader forces 1 | **1** | none | FUN_180140590 |
| ToggleSelectionOverlay 0x180124350 | +0xe8 | 0x180847b00 / 0x18084c070 | `DrawSelectionOverlay` (3D Views) | **1** | "Enable selection overlay" / "Disable selection overlay" | UI dirty + render refresh per session |
| ToggleInstanceOverlay 0x180124430 | +0xe9 | 0x180847a70 / 0x18084bde0 | `DrawInstanceOverlay` (3D Views) | **1** | "Enable gray out of objects outside active instance" / "Disable gray out of objects outside active instance" | UI dirty only |
| ToggleMeshSubdivision 0x1801241d0 | +0x33 | 0x180847aa0 / 0x18084be70 | **not saved**: loader forces 1 | **1** | "Showing mesh subdivision" / "Hiding mesh subdivision" | UI dirty only (event `EventShowMeshSubdivisionChange_t`) |
| ToggleSelectBackfacing 0x1801240f0 | +0x3e | 0x1808479d0 / 0x18084bb40 | `Select Backfacing` (General) | **0** | "Select backfacing enabled" / "Select backfacing disabled" | UI dirty + render refresh |

[D] all of the table. Status text is picked from the **new** value (`getter() ? "Enable…" : "Disable…"`) and
posted with `FUN_18089c2e0(text, 0)`. The first four handlers post **no** status message.
The loader writes the unsaved ones unconditionally after the General section (0x180848e30 lines
`*(param_1+0xc)=1` → byte +0x30, `+0x33 = 1`, `+0x2e = 0`; param_1 is `undefined4*`). [D]

Setters (e.g. 0x18084bf70): store the byte, then if the settings-listener object (0x180885d40) exists and
is not in a batch (`plVar1[10] < 1`), fire the event: Tools materials → `EventShowToolsMaterialsChange_t`
(0x180845fe0), vis contributors → `EventShowVisContributorsOnlyChange_t` (0x180846170), helpers 0x180845360,
game objects 0x180845040, subdivision `EventShowMeshSubdivisionChange_t` (0x180845810). The helpers setter
only fires when the value changes. [D]

`FUN_181481320(g_pHammerApp)` only sets `app+0x198 = 1` (UI/toolbar refresh flag). [D]

Toolbar check state (0x1801c78e0): every action is `setChecked(getter())` except **"Show editor only
objects" = `!ShowGameObjectsOnly`** (`setChecked(bVar3 ^ 1)`). [D]

### 2. FUN_180140590(session): the visibility re-evaluation [D]

```
doc  = session+0x138; if !doc return
mgr  = doc+0x10                                  // document object that owns world (+0x88)
SetMaterialFilter(mgr, hideTools = HideToolsMaterials(), visOnly = VisContributorsOnly)  // 0x180893650
SetGameObjectsOnly(mgr, ShowGameObjectsOnly)     // 0x180891fa0: mgr+0xb00 = v; listener(mgr+0x78)->vf0(0x140)
render refresh (0x1808861f0 → 0x181443780)
RecomputeVisibility(mgr, 0)                      // 0x180894aa0: walk world with 0x180894b60 → 0x180894ca0 per node
0x1801831a0(session+0x130, 1); if doc+0x130: 0x1808a2020(); for nodes in doc+0x98 list: 0x18097a840()
```

`HideToolsMaterials()` = **0x180847480**: `return !(ToolsMaterials && !ShowGameObjectsOnly)` — i.e. tools
materials are hidden when the toggle is off **or** "editor only objects" are hidden. [D]

#### 2.1 Per-node visibility (0x180894ca0 → 0x180891cd0 → node vf107)

`0x180894ca0(mgr, node)`: `vis = 0x180891cd0(mgr, node, 0)`; node->vf(0x608)(vis) (set visible),
0x18086bbf0(node, inActiveInstance), 0x18086d1a0; if visibility changed → 0x180894b90. [D]

`0x180891cd0(mgr, node, mode)` (recursive: a node is hidden if its parent is hidden; also visgroup /
layer checks at mgr+0x730, world 0x18092da70) builds a filter mask and calls node vf107 (0x358) [D]:

| bit | set when |
|---|---|
| 0x1 | node selected (node+0x1f0 != 0) |
| 0x2 | mgr+0x67c bit 3 |
| 0x4 | mgr+0x67c bit 0 |
| 0x8 | mode 0 and **VisContributorsOnly** |
| 0x10 | **ShowGameObjectsOnly** |
| 0x20 | **!ShowHelpers** |
| 0x40 | !mgr+0xac8 |
| 0x80 | !mgr+0xa5c |
| 0x100 | game setting 0xd8 off, or (!mgr+0xa5a && !mgr+0xa5b) |
| mode 1: |=0x30; mode 2: 0x400; mode 3: 0x430 | (other callers) |

In mode 0, a node in the mgr+0x120 hidden set (0x1808a01b0) is invisible first. After vf107 passes, the
node must also pass 0x180a6e940(mgr+0x6e0) or be the world itself.

`CMapNode::vf107` **0x180851880** (base, 75 classes) [D]:

```
gameOnlyUnsel = (F & 0x10) && !(F & 1)          // selected nodes are never hidden by this filter
if node.force_hidden (+0x366)                         return false
if vf129() (0x408, IsEditorHelperNode) && ((F&0x20) || gameOnlyUnsel || (F&2))   return false
editorOnly = vf136() (0x440, IsAlwaysEditorOnly) || node.editorOnly (+0x365)
if editorOnly && (gameOnlyUnsel || (F&4) || (F&2))   return false
if (F&0x400) && !vf130() (0x410)                      return false   // saved cameras
if vf42() (0x150) && (F&0x200)                        return false   // world layer
if (F&8) && !vf135() (0x438, IsIncludedInVis)         return false
if !vf128() (0x400): any ancestor-or-self with 0x180864c00(n,0) > 0 → false
return true
```

So:
- **"Show editor only objects" off** (ShowGameObjectsOnly=1): every *unselected* node with `editorOnly` set
  or whose class is always editor-only (vf136 true: Locator, MeshLocator, ChoreoAnchorLocator,
  GameDataNodeLocator, LatticeControlPointLocator, CImagePlaneNode … — DOCUMENT.md row 136) is hidden,
  and so are vf129 nodes (LatticeControlPointLocator, PhysicsPin). Selected ones stay. [D]
- **Show helpers off**: vf129 nodes are hidden (even when selected) [D]; helpers inside entities are
  filtered in §4.
- **Vis preview** (VisContributorsOnly=1): only nodes whose vf135 is true stay [D]:
  - base CMapNode/CMapWorld: true (0x180089680).
  - **CMapEntity 0x180896890**: true iff (class is `prop_static` and keyvalue `visoccluder` != 0) or the
    entity's GameData class (+0x550, `param_1[0xaa]`) has the tag string `VisPreview` in its tag list
    (+0xa8 count / +0xb0 strings, case-insensitive, 0x1806a6a80). Otherwise hidden. [D]
  - **CMapMesh 0x1808f0760**: `!(mesh+0x3b6a)` [D]; +0x3b6a is the mesh's `visexclude` [D, 2026-12-10]: its getter
    0x1808f82a0 (`movzx eax, byte [rcx+0x3b6a]`) is registered in CMapMeshBase::AddToolAttrs at 0x1808f6322 with
    the name string `visexclude` at 0x18176d358 (lea rdx at 0x1808f6338, call 0x1808f2170); the setter is
    CMapMeshBase::vf134 0x1808ecf00 (writes +0x3b6a when it changes; vtables 0x18176a3d0 and 0x18176e8e0 …); the copy
    at 0x1808f0087 carries it. It loads from the vmap's `visexclude` attribute through that tool attribute.
    Port already matched (`lib/vmap/load.ts` reads `visexclude`, `viewport/view-filter.ts` tests it).
  - **CMapInstance / CMapPrefab 0x18098c4f0**: `!(+0x561)` (visexclude) [D].
  - locators: false (DOCUMENT.md) [D there].
  - plus the per-material face hiding in §3 for meshes that stay.

### 3. Tools materials and vis preview on meshes: per-material hiding [D]

`SetMaterialFilter` **0x180893650(mgr, hideTools, visOnly)**: `mgr+0xa60 = hideTools; mgr+0xa61 = visOnly`;
for every node under the world (iterator 0x180864a30/0x180864f00) whose vf39 (0x138) returns a mesh
(base 0x180070e00 returns 0; CMapMesh's slot 39 in vtable 0x18176e8e0 is **0x1800969c0 = `mov rax, rcx; ret`**:
it returns the node itself, a CMapMeshBase [D, 2026-12-10]; CMapMeshBase's vtable 0x18176a3d0 has 0x180070e00):

```
world = node's parent world (or root world)
f  = (hideTools || (world+0x2e15 && !visOnly)) ? 1 : 0
f |= visOnly ? 2 : 0
mesh+0x39e4 = f;  UpdateMaterialVisibility(mesh)   // 0x1808fabd0 → 0x1808fad80
```

The same mask is computed in **CMapMeshBase::vf69 (OnAddedToWorld) 0x1808ed8ca** for new meshes, and in
0x18088ce80 for pasted/added subtrees. `world+0x2e15` (getter 0x18092e0d0) is a CMapWorld flag; the node
iterators use it to decide which child worlds to descend into (flag 2 of 0x18085fce0 / 0x180864f00).
Its only writer is 0x18092f900, called once, from CMapTileObject::vf6 (0x180b41730) on the tile object's
world [D, 20261124]: it marks tile-editor worlds, **not prefabs** (an earlier guess here). Tools materials in
prefabs follow the toggle like everything else.

`UpdateMaterialVisibility` **0x1808fad80**: for each material slot i of the polygon mesh (mesh+0x498,
count mesh+0x38e0; material = 0x1808da9c0(mesh+0x498, i)):

```
hide = false
if !mesh.selected (+0x1f0 == 0):                        // a selected mesh shows all faces;
                                                        // so does a mesh under a selected node (0x18086bf80)
    if (f & 1) && material attr "tools.toolsmaterial" != 0      hide = true   // 0xed93bc73
    if (f & 2) && (MaterialFlags(mat) & 0x801) != 0             hide = true   // 0x1808dbde0
bit = material attr "mapbuilder.blocklight" != 0 ? 4 : 1                      // 0xaacfcf0b
set or clear `bit` in the slot's flag word (mesh+0x498 table +0x3450, entry*0x10 + 8;
    0x180c8ffe0 set / 0x180cd7b20 clear / 0x180cc67a0 get); +0x3460 change counter
```

Material attributes are read by `mat->vf(0x50)(&out, MurmurHash2Lower(name, 0x31415926))` (int != 0).
Hashes resolved by brute force against strings from the CS2 install [D for the hash values; names are
MurmurHash2 matches]:

| hash | attribute |
|---|---|
| 0xed93bc73 | `tools.toolsmaterial` |
| 0xaacfcf0b | `mapbuilder.blocklight` |
| 0x906b8955 | `mapbuilder.nodraw` |
| 0x5ab9dabb | `mapbuilder.acceptvis` |
| 0x5265495a | `mapbuilder.visblocker` |
| 0x3b7a60ad | `mapbuilder.sky` |
| 0x16903b | `mapbuilder.detail` |
| 0xf25a4e33 | `alphatest` |
| 0x4adb6806 | `translucent` |
| 0x596afd3c | `bShaderBlended` |
| 0x9aaf2527 | `renderbackfaces` |
| 0x1aeb09a | `NeedsDynamicShadows` |
| 0x39d2c674 | `decal` |
| (computed) | `tools.reference_notrace` |

`MaterialFlags` (0x1808dbb20 + 0x1808dbde0) [D]:

```
0x1    alphatest || translucent || bShaderBlended
0x2    renderbackfaces
0x8    NeedsDynamicShadows
0x10   mapbuilder.visblocker
0x20   mapbuilder.nodraw
0x40   mapbuilder.blocklight
0x100  tools.toolsmaterial
0x200  tools.reference_notrace
0x800  mapbuilder.detail
0x1000 mapbuilder.sky
then 0x1808dbde0 adds 0x800 when: nodraw && !acceptvis && !visblocker && !sky
```

So **a face is a non-vis-contributor** (hidden in vis preview) when its material is alpha-tested,
translucent or blended, is `mapbuilder.detail`, or is a nodraw material that is not acceptvis, visblocker
or sky. **A tools material** = material attribute `tools.toolsmaterial` = 1 (the materials/tools/*.vmat
set). [D]

**What the slot flags do:**
- Render: `0x1808faf20` (builds the render-mesh material list, cached at mesh+0x39ec) passes a **null
  material** for slots with flag bit 1, so those faces are not drawn; the flag words also go to the mesh
  builder 0x180b994d0. [D] Slots with bit 4 (blocklight tools materials, e.g. toolsblocklight) keep their
  material. FUN_1808faf20 passes the flag words (local_a0) to FUN_180b994d0, FUN_180b92110 stores each slot's word
  at the builder's material entry +8 (line 67). **What bit 4 does [D] (2026-12-10, 20261112):** the only reader of
  entry+8 & 4 is FUN_180b96d40 (`test` at 0x180b96e0e), called through FUN_180b96d20 (which zeroes its three
  outputs) from FUN_180b9a300 (0x180b9a3f3), reached from FUN_1808f94c0 (0x1808f95f2) → FUN_180b9ac90. FUN_180b96d40
  (builder, slot, &nodraw, &blocklight, &bit4) reads the slot material's attributes 0xaacfcf0b
  `mapbuilder.blocklight` → blocklight, 0x906b8955 `mapbuilder.nodraw` and 0x203bc99d `mapbuilder.occluder` (the
  name matched by murmur2 seed 0x31415926 from resourcecompiler.dll's strings) → nodraw, and entry+8 & 4 → bit4.
  FUN_180b9a300 then gives the scene object: bit4 → flags 0x5000000000 (STATIC_OBJECT | CAST_SHADOWS_ENABLED, no
  IS_OPAQUE) and clears 0x280000 (HAMMER_PREFAB, ENABLED_STENCIL_LAYER) from the flags OR'd into object +0x80;
  otherwise nodraw && !blocklight → 0x1100000001, else 0x5100000001. Its draw mask is 0x100000 when blocklight, and
  g_pMeshSystem vf 0xd0 = meshsystem 0x180012150 (via vf 0xb0 0x180028850, 0x1800288d6) returns the flags unchanged
  for that mask (`bt r8, 0x14` at 0x180012156 → 0x1800122c5), so no IS_OPAQUE is added. The Opaque layer requires
  IS_OPAQUE (WIRE_OVERLAY.md §2), so a hidden blocklight slot is not drawn in colour. **Port changed:**
  `material-filter.ts slotShown` hides bit-4 slots like bit-1 slots (before: kept drawn); test
  `material-filter.test.ts`. **Shadow / depth views [D] (2026-12-11), port changed.** Every DrawDepth layer requires
  MATERIAL_SUPPORTS_SHADOWS (1 << 39; flag names from scenesystem's printer 0x1800c7c30: 1<<36 STATIC_OBJECT,
  1<<38 CAST_SHADOWS_ENABLED, 1<<39 MATERIAL_SUPPORTS_SHADOWS, 1<<42 NO_Z_PREPASS; layer +0x480 required, +0x488
  "Excluded obj flags" as the layer dump 0x1800c86ef names it, string 0x1805ed368):
  - scenesystem 20261124 CSceneUtils vf61 0x18018a470 (vtable `.?AVCSceneUtils@@` slot 0x1e8, entry 0x1805f99c8):
    for each of DrawDepth{Opaque, NeedsDynamic (if caller +0x35), AlphaTest (if +0x33), Translucent (if +0x34)}
    +0x498 |= 0x1000 and **+0x480 |= 0x8000000000 unconditionally** (0x18018a709, line 141); Opaque +0x480 |= 1,
    +0x488 |= NO_Z_PREPASS; AlphaTest +0x480 |= 0x40000000001; NeedsDynamic +0x480 |= 0x2000000000 | STATIC_OBJECT
    and STATIC_OBJECT cleared from the caller's excluded word; Translucent +0x480 |= 2; then every layer ORs the
    caller's extra required ([param_3+0x20]) and excluded ([param_3+0x28]) words, which only add constraints.
    (Its caller was not found: no reference to the singleton 0x180676760 but the vtable store, and no `call
    [rax+0x1e8]` after a load of g_pSceneUtils in hammer 20261112 (0x182737d40) or client 20261124 (0x182796c60);
    it does not matter for this question.)
  - client 20261124, the CS2 shadow pipeline's own copy (strings "DrawDepth%s" 0x181d2e338 / "DrawDepth Fade",
    code 0x1811f07df..): `or [layer+0x480], 0x8000000000` at 0x1811f0956, unconditional.
  - scenesystem's light binner FUN_1801a3980 sets each light's shadow required flags through FUN_1801aed30:
    0xc000000000 (MATERIAL_SUPPORTS_SHADOWS | CAST_SHADOWS_ENABLED), or 0x8000000000 when the light has attribute
    0xa39368d5 — bit 39 always.
  The object never gets bit 39: FUN_180b96d40 (verified) sets its blocklight output from attribute 0xaacfcf0b
  `mapbuilder.blocklight` alone, FUN_180b9a300 passes draw mask 0x100000 whenever that output is set (0x180b9a43a,
  for bit-4 slots and for shown blocklight slots alike), and meshsystem vf 0xd0 0x180012150 returns the flags
  unchanged for that mask (`bt r8, 0x14`; identical bytes in meshsystem 20261112 and 20261124). Without the mask it
  would set bit 39 from the draws' union & 0x20 (0x180012150 lines 33-45). vf 0xb0 0x180028850 applies vf 0xd0
  again with the same mask and adds only IS_LOADED (1<<61). The flags OR'd into +0x80 come from FUN_18085f5a0 (via
  CMapMeshBase::vf2 0x1808eda80 → FUN_1808f94c0 → FUN_180b9ac90): 0, 0x80000, 0x100000 or 0x200000, | STATIC_OBJECT
  when vf 0x3a0 is true; no bit 39. **So Hammer draws no mapbuilder.blocklight slot (hidden with bit 4, or shown)
  in any shadow / depth view.** Port: `material-filter.ts slotCastsShadow`, used by `MeshCs2Parts.tsx` for the
  shadow casters (before: a shown blocklight slot cast the sun's shadow; a hidden one already cast none). Test
  `material-filter.test.ts` "a blocklight slot casts no shadow".
- Picking/trace: 0x180d3c670 skips faces whose slot flags `& 5`. [D] The object pick 0x1808ae7f0 builds its
  trace mask as `0x3000000 | hideTools<<8 | visOnly<<11` (0x800 = the same vis bit). [D mask, I meaning]
- A slot whose material has a nonzero int attribute `decal` gets another material in the render list 0x1808faf20,
  whatever the toggles and the selection: resourcesystem vf 0x128 (0x1800133b0) returns the vmat type's error resource
  (type entry + 0x20, what a material that fails to load gets too, 0x180008332), which materialsystem2 0x1800022f0 names
  `materials/error.vmat`. Its shader error.vfx has the `Default` mode alone (csgo's copy and core's), and
  CMaterial2::GetMode 0x18000b8d0 gives null for a mode the shader lacks, so the CsgoForward, ToolsVis, Depth and
  ToolsWireframe layers skip the draw (scenesystem 0x180076720): **such a face is not drawn**, though the trace hits it.
  In the install 267 materials have the attribute (materials/decals/**, materials/dev/aoproxy_splat.vmat). Port:
  `material-filter.ts slotShown` (2026-12-24; before, the face was drawn with the decal's own program). [D]

Only meshes are affected (nodes whose vf39 returns a mesh; CMapMeshBase/CMapStaticOverlay return 0 there,
though CMapMeshBase::vf69 sets the mask on add). Models/props with tools materials are **not** filtered
by this path. [D for the vf39 table read; I that nothing else filters models]

### 4. Show helpers / game objects only in helper and entity drawing [D]

`CBaseHelper::vf43` **0x180820c00** (IsHelperVisible, 92 classes; entity = node from handle helper+0x98):

```
if helper.vf45() (0x168):  if !ShowHelpers → hidden;  if helper+0x9d → hidden
if helper.vf46() (0x170):  if ShowGameObjectsOnly && !entity.selected → hidden;  if helper+0x9d → hidden
if entity+0x370 (visible):  vf47 (0x178) && 0x180865560(ent)==0 → hidden;  vf48 (0x180) && 0x180864bf0(ent)==0 → hidden
                            return entity->vf(0x738)(helper)
```

Classes whose vf45 / vf46 are the shared `return true` stub (found by vtable scan of helper vtables that
keep the base vf43; classes with their own non-stub override are not in this list — incomplete) [D]:
- vf45 (hidden by **Show helpers off**): CPointHelper, CCapsuleHelper, CFrustumHelperBase,
  CLightConeHelper, CSphereHelper, CAnglesHelper, CPointDeformerHelper, CSavedCameraFrustumHelper.
- vf46 (hidden by **editor-only objects off** unless the entity is selected): CRectangleHelper,
  CAlignedBoxHelper, CIconHelper, CAnglesHelper, CAreaFootprintHelper.
- vf47: CFrustumHelperBase, CSavedCameraFrustumHelper, CBaseTileHelper.

Other direct readers (draw extras only when `ShowHelpers && !ShowGameObjectsOnly`, or when selected):
CBarnLightHelper vf77 0x180805c56 (and the sibling light helpers' vf77/vf78 at 0x180806918, 0x180808209,
0x1808095b6, 0x18080abeb, 0x18080c1a5, vf278 0x1808106be); CArcRangeHelper vf2 0x18009feb2 (needs
ShowHelpers; with GameObjectsOnly only when selected); CMapPath vf2 0x18080e1dc and 0x18081d4f0
(path/connection helper lines drawn if the path or a node is selected, else only if ShowHelpers &&
!GameObjectsOnly); 0x180b46250 (lines between two nodes, needs !GameObjectsOnly && ShowHelpers &&
settings 0x180847b60 and one end selected); light-cone drawing 0x1807fa540 (ShowHelpers); CMapNavLink
vf2 0x180bcb33d (link geometry only when !GameObjectsOnly, extra parts with ShowHelpers);
CMapDeformerLattice vf2 0x180a28a94 (nothing in vis preview; lattice cage colour 0x20c0c0c0 only with
ShowHelpers && !GameObjectsOnly); CMapStaticOverlay vf2 0x1808fd195 (skips its projection box when in a
+0x2e15 world or GameObjectsOnly or setting 0x180847ae0 off).

### 5. Selection overlay and instance overlay (full-screen stencil tints) [D]

`COverlayRenderable` (vtable 0x181767350, IToolRenderCallbacks) is created per document in
0x180876760 and attached to the document's scene world [D]:

```
+0x70 mode = 0
+0x74 = RGBA(settings+0x150 SelectionOverlay (255,183,45), a = round(SelectionOverlayAlpha_2·255))   // 0x180847550 rounds
+0x78 = (255,64,45) with a = round(SelectionOverlayAlpha_2·255)
```

With the default alpha 0.18 → a = round(45.9) = **46**.

`COverlayRenderable::vf2` **0x18089009a** (render): each block draws one full-viewport rectangle
(0x181411360, two triangles, vertex colour, size = view +0x3c/+0x40) into a named render layer set by
`ctx+0xb8 = token` (0x18141fda0):

```
if mode == 1 || (mode == 0 && DrawSelectionOverlay):
    layer PrefabOverlayLayer   (0x0c90a1b8): colour +0x78  (255,64,45,46)
    layer SelectionOverlayLayer(0xa0e318a6): colour +0x74  (255,183,45,46)
layer HighlightOverlayLayer (0xb1829bde): colour = settings+0x154 (SelectionAdd, default (64,255,64)), a = round(alpha·255)   // always
if DrawInstanceOverlay:
    layer HammerEnabledOverlayLayer (0x2f75182d = MurmurHash2("HammerEnabledOverlayLayer")):
        colour (255,255,255), a = clamp(int(SelectionOverlayAlpha_2·255), 0, 255) = 45   // truncation here
```

The layers are set up in `CMapView::SetupRenderLayers` **0x180173d60** (stencil set by 0x180173260(layer,
ref, func); func = low 4 bits of a RenderComparison value, depth funcs in the same function use 3 =
LESS_EQUAL and 7 = ALWAYS) [D]:

| overlay layer | stencil ref | func | filled by stencil layer |
|---|---|---|---|
| PrefabOverlayLayer | 3 | 2 (EQUAL) | `PrefabSelectionStencil` ref 3, scene-object flag 0x80000, depth LESS_EQUAL |
| SelectionOverlayLayer | 5 | 2 (EQUAL) | `SelectionStencil` ref 5, flag 0x100000, depth LESS_EQUAL |
| HighlightOverlayLayer | 7 | 2 (EQUAL) | `HighlightStencil` ref 7, depth ALWAYS (0x1d001cd8) |
| ActiveInstanceOverlayLayer (token = HammerEnabledOverlayLayer hash) | 2 | 4 (GREATER) | `ActiveInstanceStencil` ref 2, flag 0x200000, depth LESS_EQUAL |

ActiveInstanceStencil/Overlay exist only when the document has an active (opened) instance
(`0x180931a60(doc…) != 0`, bVar6) and the view render mode `view+0x84 > 2`; the nodes of the active
instance are tagged for it by 0x1801730f0(node, 2, 3, 1). [D] With D3D stencil semantics
`ref FUNC stored`, GREATER passes where stored ∈ {0,1}: every pixel **not** covered by the active
instance's objects (nor by selection/prefab/highlight stencils, nor… background stencil 0 included) gets
white at 45/255 → "gray out". [D 2026-12-11: the direction is the APIs' own, not Hammer's: Vulkan and D3D11 both define the stencil test as `(ref & readMask) FUNC (stored & readMask)` (VkCompareOp "R > S" for GREATER; D3D11_COMPARISON_GREATER "source data greater than destination", source = ref); CS2's render devices pass the func through]

Port, per 3D view (lit/textured modes):
1. Selected objects (depth-tested coverage) get `(255,183,45)` at alpha 46/255 alpha-blended on top when
   DrawSelectionOverlay is on; prefab-selected ones `(255,64,45)` at 46/255. This **contradicts**
   ENTITIES.md / BUILD_RENDER.md "selected models get no tint, only the outline" — those notes missed this
   full-screen pass. [D for the draw; I that the stencil layers are populated whenever something is
   selected — they are created unconditionally in SetupRenderLayers]
2. Hover-highlighted objects (HighlightStencil) always get SelectionAdd at 46/255.
3. With an active instance open and DrawInstanceOverlay on, everything outside it is lightened with white
   at 45/255.

Other SelectionOverlay readers [D]:
- **CToolPolyFaceSelection::vf2 0x1803805c0** (pass 5): face-set draw flags = `0x22 + DrawSelectionOverlay`
  (`|8` with SelectBackfacing) → 0x18091f690 → 0x1808fa040: bit 1 draws the selected faces filled with
  SelectionOverlay at alpha round(0.18·255) (render mode `(flags&8|0xe0)>>3` = 0x1c, or 0x1d two-sided);
  bit 2 always draws their edges in Selection (+0x14c, yellow) (mode 4, depth state 0xb). So with the
  overlay off, selected faces show only the yellow edges.
- **CToolFastTexture::vf2 0x1803302de**: same flags `0x22 + overlay` for its face highlight (0x1808fa040).
- **CEditBoxHelper::vf2 0x180104d03**: when helper+0xb6 is set the box's face fill is drawn only if
  DrawSelectionOverlay is on.
- (corrected 2026-12-24) CHammerObjectPropertyDomain::vf7 0x18015840c builds property rows; the others listed here before
  are vf7 of ModelDoc nodes (CModelDoc1DBlend 0x180e12cdc, CModelDocAnimFile 0x180e67911, CModelDocClothEffectWind
  0x181070f12): they register attributes and read no Hammer setting.

DrawInstanceOverlay has no other reader: 0x1810711f6 is inside CModelDocClothEffectWind::vf7. [D]

### 6. Mesh subdivision [D]

Only reader in rendering: `0x1808faf20` (CMapMesh render-mesh build). It calls
`0x180b994d0(cache, polymesh, materials, flags, count, …, subdivParam = ShowMeshSubdivision − 1, …)`
→ cache+0x50; a change forces a rebuild. In the builder **0x180b934c0**:

```
subdivData = (polymesh has subdivision (0x180d04a30) && cache+0x50 != -1) ? polymesh+0x1b30 : null
```

So **on** (param 0): meshes that carry subdivision data render their subdivided surface; **off** (−1):
they render the base cage. These are the only two modes: ShowMeshSubdivision is a bool (settings+0x33, getter
0x180847aa0, setter 0x18084be70) and `!= −1` is the only use of cache+0x50 (COLLISION_SUBDIV_UV.md §2.11). The
toggle handler only marks the UI dirty; the setter's `EventShowMeshSubdivisionChange_t` has two listeners (register 0x18014ff90) [D 2026-12-11]: the document's 0x1801480b0 walks the world tree (0x180867270 with class CMapMesh) and calls vf 0x760(1) on every mesh, which rebuilds its render mesh; the menu's 0x1801c5550 sets action 7 checked. Port: MeshNode selects the toggle, so every mesh re-renders on the change. The mesh tools' "Subdivision Wireframe" (`ToggleDrawSubdivisionWireframe`, tool+0x258 & 0x10) is a
separate, per-tool draw flag: it adds the render mesh's subdivision wireframe (cache+0x78, built only while
ShowMeshSubdivision is on) to the mesh wireframe draw 0x1808fa900 (COLLISION_SUBDIV_UV.md §2.11).

### 7. Select backfacing (confirm) [D]

`Select Backfacing` (General) +0x3e, default 0, getter 0x1808479d0, setter 0x18084bb40; handler posts
"Select backfacing enabled"/"Select backfacing disabled", refreshes UI and render. Matches SELECTION.md §7.
It also adds `|8` to the face-set draw flags (§5) → selected faces filled on both sides.

### 8. Open items

- (settled 2026-12-11; was [I]) `world+0x2e15` = tile-editor world. In 20261112 its writers are the CMapWorld
  constructor vf10 0x180925a50 (= 0) and the leaf setter 0x18092f910 (`mov [rcx+0x2e15], dl`, no .pdata entry, so
  unwind-table scans miss it; found by a sweep of the gaps), whose one caller is CMapTileObject::vf6 0x180b41740 at
  0x180b4178c. No store of 0x2e08–0x2e14 reaches the byte. No vmap of the 393-map corpus holds a CMapTileObject
  (generated by the tile editor), so in CS2 the flag is always 0; the port treats it as 0.
- (settled 2026-12-10) Flag bit 4 (blocklight tools materials): the draw loses IS_OPAQUE, not drawn in colour [D] (§4.3);
  shadow views [D] 2026-12-11: no blocklight slot (bit 4 or shown) gets MATERIAL_SUPPORTS_SHADOWS, which every
  DrawDepth layer requires (§4.3).
- (settled 2026-12-10) CMapMesh vf39 is 0x1800969c0 (`mov rax, rcx; ret`, returns the node itself); 0x1809969c0
  was a wrong address. mesh +0x3b6a = visexclude [D] (§2).
- Full list of helper classes whose vf45/vf46 return true (only stub-returning classes with the base vf43
  were scanned).
- (settled) The filter bits: 0x2 (mgr+0x67c bit 3) hides editor helpers and editor-only nodes (HELPERS_LIGHTS.md §1); 0x40
  (!mgr+0xac8) CMapPrefab::vf107 0x180992f60 (INSTANCES_OVERLAYS.md); 0x80 and 0x100 CMapEntity::vf107 0x180896930 and
  CMapNavData::vf107 0x180b29f80, and 0x4 (bit 0) lifts 0x80 (OVERLAYS_NAV_DETAIL.md §2.2, `nav/nav-visibility.ts`).
- COverlayRenderable mode +0x70 = 1 (forced overlay): written by CToolPhysics::Activate (vf21 0x18035e1e0, through FUN_180891ba0; prefab colour +0x78 = (128,255,128,64) DAT_181e3a8c8 through FUN_180891b10), reset by its Deactivate [D] (PHYSICS_TOOL.md §2.1).
- (settled 2026-12-24) 0x1801831a0(view manager, mask) walks the session's views (+0x58 / +0x60): mask 0x20 skips the 2D ones,
  0x40 the views below type 3, 0x100 reloads the scene settings and the grid's hidden flag; every view left gets its fov /
  near / far (0x1814229b0; the fog's far clip when fog shows) and a redraw (0x181442480). 0x1808a2020 calls vf 0xa0 of the
  document's eight listeners (+0x50..+0x88). The browser draws from the store, so neither has a counterpart to port.
- (settled 2026-12-11; was [I]) ShowHelpers' doc+0x678 dirty flag does trigger a full visibility pass on the next document
  frame: the consumer is the document frame update 0x180883e70 → 0x18088db30 [D] (2026-12-11): with doc+0x678 set it walks the whole world (0x180860620(doc+0x88, 0x180894b60)), refreshes its bounds (0x18085eb20(world, 1)) and clears the flag; without it only the queued nodes (doc+0x660 list) are re-evaluated. The browser derives visibility from the store on every render, so the toggle shows on the next frame
  as in Hammer (already matched).

## Appendix C: Cordons, view distance, UV set, tonemap, Build Map (hammer.dll 20261112)

All addresses are build 20261112 (Ghidra/ReVa :8081). [D] = read in the decompile, [I] = inferred.
`g_HammerSettings` = 0x1824c9470 (so `+0xa4` = 0x1824c9514). Settings are loaded by 0x180848e30
(KV sections "General", "3D Views", ...), written to the options dialog by 0x1801e5690 and read back by
0x1801e4e50 (`CQOptionsDialog_ApplyGeneral`).

---------------------------------------------------------------------------------------------------

### 1. Cordons

#### 1.1 Data model

- **Flags live on the root element** (`doc+0x80` = CMapRootElement) [D]:
  - `root+0x120` bool `m_bIsCordoning` (DmAttribute handle at `root+0x128`)
  - `root+0x130` bool `m_bCordonsVisible` (DmAttribute handle at `root+0x138`)
  Both are DmAttributes registered by `CMapRootElement_InitAttributes`, so they are written to and read
  from the .vmap with the root element (`m_bIsCordoning`, `m_bCordonsVisible`; new-file default false,
  already in `web/src/lib/vmap/new-file.ts`) [D: attribute names/strings; save path I: standard Dm
  serialisation of root attributes].
- **CCordonMgr** = `doc+0x6e0` (session+0x138 → +0x10 → +0x6e0) [D]:
  - `mgr+0x30` = owning CMapDoc; `mgr+0x38` int count; `mgr+0x40` CMapCordon* array; `mgr+0x48`
    capacity [D: 0x180a6e5d0 add, 0x180a6eb70 remove].
  - `IsCordoning` 0x180a6e2f0 = `*(*(mgr+0x30)+0x80)+0x120` [D].
  - `AreCordonsVisible` 0x180a6e2d0 = root `+0x130` [D: callers Cmd_ToggleCordonsVisible, cordon
    editor 0x1801b5620, view bar 0x1801c8170, CMapCordon render vf2].
  - `Count` 0x1802c3810 = `*(int*)(mgr+0x38)` (identical-code-folded getter, used by many classes) [D].
  - `GetCordon(i)` 0x180a6e2c0 [D: used by the Cordon editor].
  - `AddCordon` 0x180a6e5d0(mgr, cordon): appends if not present; if the cordon is live in a world
    (`node+0x364 == 0` and `CMapNode_GetParentWorld` != 0) fires `EventCordonChange_t{cordon, 0}`
    (0x180a6d950) and sets `doc+0x678 = 1` (0x180894a90) [D].
  - `RemoveCordon` 0x180a6eb70: erase, fire `EventCordonChange_t{cordon, 1}`, `doc+0x678 = 1` [D].
  - `NotifyCordonChanged` 0x180a6e3f0(mgr, cordon, type): fires `EventCordonChange_t{cordon,type}` when
    the cordon is in a world (or type == 1), then `doc+0x678 = 1` [D]. Type 3 is used after a resize
    (0x180aa8640) [D]; 0 = added, 1 = removed [D]. All callers [D, 2026-12-10]: type 3 from SetBounds 0x180aa8640
    (`mov r8d, 3` at 0x180aa869a) and CMapCordon::vf25 Transform 0x180aa76a0 (0x180aa7710); type 2 from
    CMapCordon::vf193 SetVisibilityState 0x180aa7a00 (0x180aa7a2f); type 0 from CMapCordon::vf63 SetParent 0x180aa7a50
    (`xor r8d, r8d` at 0x180aa7a88). So 3 = the box changed (resize or transform), 2 = visibility changed. The
    listeners were not traced. Port: nothing to change (no EventCordonChange_t is modelled; the cordon box is
    re-read from the node).
- **CMapCordon** (class string 0x1816cfee8, vtable 0x1817c1d40 for the render interface at +0xd0) is a
  map node like CMapBox [D: DOCUMENT.md vtable rows: UsesScale false like Box, IsLeafObject false].
  Its box is stored as the node's **origin = box centre** and **scales = box size** [D: 0x180aa8640
  SetBounds = `vf 0x88 SetOrigin((mins+maxs)/2)` (0x18086d750), `vf 0x98 SetScales(maxs-mins)`
  (0x18086d7a0), then `NotifyCordonChanged(mgr, this, 3)`]. Its only tool attribute is the embedded
  property **"Cordon Name"** (`EmbeddedProperty.CMapCordon.Cordon Name`, group
  `hammer_embedded_properties`, 0x180aa7f30), a CUtlString = the node name [D 2026-12-11: getter 0x1800ccc00 returns element +0x18 (the name), setter 0x180aa86c0 calls vf 0xf8 SetName; port `cordons/cordon-properties.ts` + `CordonProperties.tsx` (was missing), test].
  It can have children (DmElement schema has `children`; the Cordon editor walks parents up to a
  CMapGroup) [D].
- vmap element (DOCUMENT.md): `CMapCordon` with the base node attributes (`origin`, `angles`, `scales`,
  `children`, `force_hidden`, `editorOnly`, ...). No separate mins/maxs [D: schema dump].

#### 1.2 Commands

**ToggleCordoning** `CHammerEditorSession::Cmd_ToggleCordoning` 0x18014bf70 → `CCordonMgr::ToggleCordoning`
0x180a6e530 [D]:
```
doc  = mgr+0x30 ... root = *(doc'+0x710)+0x80        // doc'+0x710 = CMapDoc
new  = !root.m_bIsCordoning
DmAttr_SetValue(root+0x128, new)                     // 0x1805d0250
doc+0x678 = 1                                         // 0x180894a90 (visibility/refresh dirty)
0x1808911a0(doc, doc)                                 // doc changed: +0x6a8=1, listener vf0(1), redraw
fire EventCordoningEnabledChange_t{new}               // 0x180a6dae0
// back in the command:
if IsCordoning(mgr) && Count(mgr) == 0:
    QMessageBox::warning("No Cordons",
      "Warning: Cordoning was enabled with no cordons. Cordoning will happen when cordons are present.")
```
No `UndoRecordState…` around it [D] → not undoable [D 2026-12-10/11: the attribute set 0x1805d0250 records only when g_pDataModel vf 0x208 says undo is enabled, which AppInit turns off and nothing turns on; see Open items below].

**ToggleCordonsVisible** 0x18014c020 → `SetCordonsVisible(mgr, !AreCordonsVisible(mgr))` 0x180a6e310 [D]:
```
if root.m_bCordonsVisible == v: return false
DmAttr_SetValue(root+0x138, v)
0x1808911a0(doc, doc)
for each cordon c in mgr: 0x180894800(doc, c); c->vf 0x760 InvalidateRender(1)
fire EventCordonsVisibleChange_t{v}                   // 0x180a6dc70
return true
```

**NewCordon** `CHammerEditorSession::Cmd_NewCordon` 0x18014c060 [D]:
```
name = "cordon"
if !InputDialog(&name, "Name:", "New Cordon", 0): return      // 0x1813198d0
box = {+FLT_MAX x3, -FLT_MAX x3}                               // 0x18086d600
GetDefaultNewBoxBounds(session, &box.mins, &box.maxs)          // 0x1801474f0
c = CCordonMgr::CreateCordon(mgr, name, &box)                  // 0x180a6e0b0
if c: SelectNode(doc, c, 1, 0)                                 // 0x180890cb0 → 0x1808a2f10(doc+0x120 selection, [c], 1, 0)
```

`GetDefaultNewBoxBounds` 0x1801474f0(session, mins, maxs) [D]:
```
views = *(session+0x130)+0x48 (count +0x40)
v = first view with type (+0x84) < 3 (a 2D view), else views[0]
if v:
    w,h = camera(v+0x1b6*8).viewport (+0x3c, +0x40); w*=0.5; h*=0.5
    if v is 2D: centre = ScreenToWorkplane(v, screen(w,h))          // 0x180170f00: ray through the
                     // screen point vs the doc workplane plane (doc+0xdb4/+0xdc0/+0xe4c, +0xda8/+0xdb0);
                     // falls back to v->vf 0x58 (screen→world) when the ray is parallel or t ∉ [0,1]
    else:            centre = v->vf 0x58(screen(w,h))              // 3D: screen centre → world
zoom = camera(first 2D view)->+0x44 (default 1.0 if no 2D view)
half = 128 / min(zoom, 128)
mins = centre - half, maxs = centre + half                          // all three axes
for each axis: if maxs > 4096: maxs = 4096; mins = max(mins - (oldmax-4096), -4096)
               if mins < -4096: mins = -4096; maxs = min(maxs + (-4096-oldmin), 4096)
```
Constants `DAT_1821dfdc0` = 4096.0, `DAT_1821dfdc4` = -4096.0 [D]. So a 2D view at zoom 1 gives a
256-unit cube centred on the 2D view's centre on the workplane [D]. (Note ±4096, not ±16384.) [D]

`CCordonMgr::CreateCordon` 0x180a6e0b0(mgr, name, box) [D]:
```
name = name ? name : "cordon"
c = CreateElement<CMapCordon>(fileId = 0x180885d20(doc), cordonmgr.cpp:0xa7)   // 0x180aa7e80
UndoRecordStateWithDesc(GetActiveUndoHistory(), 0, "Create Cordon '%s'" % name, 0)
AddNodeToWorld(doc, c, 0)                                       // 0x1808794d0
c->SetName(name)                                                // vf 0xf8
UndoMarkNewElement(GetActiveUndoHistory(), c+0xc8, 1)           // 0x18086e270
c->SetBounds(box)                                               // 0x180aa8640 (origin=centre, scales=size)
if !root.m_bCordonsVisible:                                     // creating a cordon turns visibility on
    DmAttr_SetValue(root+0x138, true); 0x1808911a0(doc, doc)
    for each cordon: 0x180894800(doc, c); c->InvalidateRender(1)
    fire EventCordonsVisibleChange_t{true}
return c
```
So: one undo step "Create Cordon '<name>'" [D], the new cordon becomes the selection [D: selection set
vf 0x38 with mode 1 = replace I], cordons become visible [D]. The active tool is not changed [D: no
tool call in the command].

#### 1.3 Drawing (when visible)

`CMapCordon::vf2` 0x180aa7300 (render callback, `this` = node+0xd0) [D]:
```
if node has a map doc && !AreCordonsVisible(mgr) && !node.IsSelected() (0x180866d90): return
if helper model (this+0x3c8; "models/editor/cordon_helper.vmdl", set in vf71): draw it at the node
    transform (0x180983ae0, 0x1814379f0)
ctx.SetTransform(local transform vf 0xa0); ctx mode 0xb
colour = IsSelected ? FF FF 00 FF (yellow) : FF 00 00 FF (red)      // 0x1817c1f24 / 0x1817c1f20 RGBA
ctx.DrawBox(mins=0x180bae590, maxs=0x180bae550, width 3.0, 1, 1)    // 0x181413630
ctx.SetPickTarget(node+8, 0, 0) (0x18140eba0; not a label, BUILD_TONEMAP_MISC.md §cordon) [D]
ctx mode 0x1f; second box from the helper model bounds (0x181432780) re-centred on the transform
    translation (0x181418eb0), then DrawBox(same node bounds, width 8.0)
```
Line widths 3.0 (0x40400000) and 8.0 (0x41000000) [D]. Modes [D 2026-12-11, table 0x181a3e230, `config/render-modes.ts`]:
0xb = flags 0 (opaque, depth tested); 0x1f = flags 0x10 (no Z test) and FUN_18141cf60's pick flag (`mode == 0x1f`), so the
second pass (solid box + width-8 box, after the pick target is set) is the cordon's pick geometry, not a visible outline
(whether scenesystem draws pick batches in a colour view: BUILD_TONEMAP_MISC.md, open).

#### 1.4 What cordoning does in the editor: hides what lies outside every cordon

Cordoning is a **node visibility filter**. It is not a clip plane. Objects outside all cordons get
visibility state false, the same state used by hide/visgroups, so they disappear from every view (2D and 3D)
[D for the chain, I for "every view": the visibility state is per node, not per view].

`CCordonMgr::IsNodeInsideCordons` 0x180a6e940(mgr, node) [D]:
```
if !root.m_bIsCordoning || mgr.count == 0 || !node->vf 0x418 IsLeafObject(): return true
for each cordon c in mgr:
    if c->+0x370 (visibility state: hidden cordons don't count) && CordonContains(c, node): return true
return false
```
IsLeafObject is false for CMapCordon, CMapGroup and the group family (DOCUMENT.md row 131), so groups and
cordons themselves are never filtered. Their leaf children are tested one by one [D: base 0x180089680 returns 1].

`CMapCordon::Intersects` 0x180aa84c0(cordon, node) [D]:
```
lmins = -scales/2 (0x180bae590), lmaxs = +scales/2 (0x180bae550)    // local box around the origin
if !HasInstanceTransforms(node) (0x18085e960):
    return node->vf 0x420(cordon.origin (+0xa0), cordon.angles (+0xac), lmins, lmaxs)
else: for each instance transform of node (0x180861040): compose with the cordon transform,
      return true if any node->vf 0x420(...) hits
```
Base `CMapNode::vf132` (vf 0x420) 0x180852720 →
`0x180c38f30(zero origin, zero angles, node mins +0x134, node maxs +0x140, cordon origin, angles, lmins, lmaxs, 0)`.
That is a box-vs-oriented-box overlap test of the node's bounds against the cordon box [D args, I semantics: an object
that only partly overlaps a cordon stays visible]. Seven classes override it (entity, cable, path, …).

Callers [D]: `CMapDoc::IsNodeVisible` 0x180891cd0(doc, node, mode) ends with
```
if node->vf 0x358(filterFlags):                           // helpers / editor-only / tools-material filters
    if IsNodeInsideCordons(doc+0x6e0, node): return true
    return node == doc+0x88                               // the root world is always kept [D] (see the doc+0x88 note)
return false
```
`CMapDoc::UpdateNodeVisibility` 0x180894ca0 → `node->vf 0x608 SetVisibilityState(IsNodeVisible(...))`.
It is applied recursively by 0x180894e00 / 0x180894b60. Toggling cordoning, adding, removing or resizing a cordon
sets `doc+0x678 = 1` (0x180894a90), which marks visibility dirty for a full refresh on the next document frame:
the consumer is the document frame update 0x180883e70 → 0x18088db30 [D] (2026-12-11): with doc+0x678 set it walks the whole world (0x180860620(doc+0x88, 0x180894b60)), refreshes its bounds (0x18085eb20(world, 1)) and clears the flag; without it only the queued nodes (doc+0x660 list) are re-evaluated. Port: cordon-visibility.ts recomputes from the document and cordons each render (already matched; test
cordon-visibility.test.ts). If cordoning is on and there are no cordons, nothing is hidden. That is the message
"Cordoning will happen when cordons are present" [D].

Build: only the editor visibility filter was traced. Whether the compile is limited to the cordons is not
traced [gap].

---------------------------------------------------------------------------------------------------

### 2. View distance (Cycle View Distance)

- Setting: `g_HammerSettings+0xa4` int, KV **"BackPlane"** in section **"3D Views"**, default
  **25000** [D: 0x180848e30]. Getter 0x180847620 / setter 0x18084b290 (the getter is a folded
  "return +0xa4" also used by other classes, so its xrefs are not all view distance) [D].
  Setter: if changed, store and fire the settings-changed event (0x180885d40 → 0x180842de0) [D].
- Neighbours in the same section [D]: `NearPlane` float default 10.0 (+0xa8), `ShadowFarPlane` float
  5000.0 (+0xac), `MouseWheelControlsFarPlane` bool default false (+0xb0), `ModelDistance` 400,
  `DetailDistance` 1200, FOV at +0xc8 (0x1824c9538).
- Table `GetViewDistanceTable` 0x1803cdfc0 (static CUtlVector at 0x1867847e0 of {int dist; const char*
  icon}, built once) [D]:

| distance | icon |
|---|---|
| 1000 | game:tools/images/hammer/view_distance_short.png |
| 2500 | game:tools/images/hammer/view_distance_med_short.png |
| 5000 | game:tools/images/hammer/view_distance_med.png |
| 10000 | game:tools/images/hammer/view_distance_med_long.png |
| 25000 | game:tools/images/hammer/view_distance_long.png |
| GameDefaultFarZ (only if > 25000) | game:tools/images/hammer/view_distance_maximum.png |

  The sixth row is appended when the game settings' `+0x9e4` (getter 0x18097c340, game settings =
  `g_HammerSettings+0x3b8`; loaded from gameinfo as **"GameDefaultFarZ"** by
  `HammerGameSettings_LoadFromGameInfo`: `GetInt("GameDefaultFarZ", -1)` → +0x9e4; 0x18097c340 is
  `mov eax, [rcx+0x9e4]`) is greater than the last entry (25000) [D, 2026-12-04]. Base CS2's gameinfo.gi
  has no GameDefaultFarZ, so the field is -1 and CS2 shows five rows.
- `Cmd_CycleViewDistance` 0x180123910 [D]: `v = first table entry > current; if none v = table[0]`;
  `SetBackPlane(v)`.
- `Cmd_ViewDistanceNext` (0x180123dd0..) / `Cmd_ViewDistancePrev` [D]: only when
  `MouseWheelControlsFarPlane` (+0xb0, 0x180107080) is true. Next = first entry > current, else the
  last entry (clamps, no wrap). Prev = last entry < current (scan from the end), else table[0].
  (Bindings: docs/data/bindings.json; keybindings.json has ViewDistanceNext/Prev.)
- **Effect on the 3D view** [D: 0x18016dcc0 (per view) and 0x1801831a0 (all views), both on the
  settings-changed path; SetViewType 0x18016e8dc]:
```
if view type (+0x84) > 2:                      // 3D views only
    far = (float)BackPlane
    if ShowEntityFarZ (g_HammerSettings+0x103, getter 0x180847a20):
        e = FindEntityByClass(doc, "gradient_fog")  (0x1808862e0)
        if !(e && e.GetFloat("farz", -1) > -1): e = FindEntityByClass(doc, "fog")
        if e && e.GetFloat("farz", -1) > -1: far = e.GetFloat("farz", far)
    fov = view+0xdc; if fov == 0: fov = clamp(settings FOV +0xc8, 5, 170)
    camera(view+0xdb0).SetPerspective(fov, near = NearPlane (+0xa8), far)    // 0x1814229b0
```
  So BackPlane is the 3D camera's far clip plane; there is no separate culling distance in this path [D].
  `ToggleShowEntityFarZ` = 0x180124740 (flips +0x103 via 0x18084bc40, event
  `EventShowEntityFarZChange_t`) — the "Show fog entity far Z" view-bar button [D].
- **Toolbar** [D]: the Cycle View Distance action (view bar `+0x78`) is icon-only (text mode 3). Its
  icon is refreshed by 0x1801c9e90 / 0x1801c9cc0 / 0x1801c9da0 (metacall slot 2 of the view bar,
  0x180078320): `icon = table row whose distance == BackPlane, else
  "game:tools/images/hammer/view_distance_other.png"`. The label/tooltip text does not change [D: only
  setIcon]. 0x1801c9da0 also updates the tonemap popup's post-processing checkbox from
  `PostProcessingEnabled` (+0xf8) [D].

---------------------------------------------------------------------------------------------------

### 3. "UV Set:" toolbar menu

- State: `g_HammerSettings+0x74` int `PolygonMeshUVSet_t`, **not saved**: the loader writes the
  constant 3 [D: 0x180848e30 line `param_1[0x1d] = 3`]. Values [D from labels/args]:
  **0 = UV1, 1 = UV2, 3 = All**.
- Commands (HammerApp) [D: bindings.json + 0x180127890]: `SetEditUVSet_ALL` (arg 3), `SetEditUVSet_UV1`
  (arg 0), `SetEditUVSet_UV2` (arg 1) → `SetEditUVSet` 0x18084b6d0: if changed, store and fire
  `EventEditUVSetChanged_t{value}` (0x180843290). `CycleEditUVSet` 0x1801278a0: 0→1, 1→3, 3→0,
  anything else → 3 (UV1 → UV2 → All → UV1) [D].
- UI [D]: button text from 0x1801c56e0: "UV Set: UV1" / "UV Set: UV2" / "UV Set: All" (other values:
  unchanged). Menu check state from 0x1801c52e0: All checked when 3, UV1 when 0, UV2 when 1 (all
  checkable). The text runs on `EventEditUVSetChanged_t`: the bar's bind 0x1801c3ea0
  registers 0x1801c56e0 through 0x1801c5880 and takes it off through 0x1801c57f0. The check marks do not: the bar's
  constructor 0x1801c4720 connects 0x1801c52e0 to the menu's `QMenu::aboutToShow` (20261124) [D 2026-12-23].
- Readers (getter 0x180847870 on `&g_HammerSettings`) [D]: the value is passed straight into mesh UV
  operations as the UV-set argument:
  - `CMapMesh::SetFaceTextureParameters(..., uvSet, ...)` in face texture apply 0x180256e50; with
    `param_5` it also calls a second op with `uvSet < 3 ? uvSet : 0`.
  - 0x1802567e0: `uvSet < 2 ? uvSet : <default>` into 0x1808b9330 (per-face UV op).
  - `CToolPolyEdgeSelection::Cmd_WeldUVs` → `CHammerPolyMesh::AverageEdgeUVs(mesh, edges, uvSet)`.
  - Fast Texture tool (`CToolFastTexture::vf22` 0x18032f651, 0x180331d00): 0x180cc4160(mesh, …, uvSet)
    and 0x1809eac40(uvSet) for the material/UV preview.
  - Hotspot / apply-material (`Cmd_ApplyMaterialByHotspot_etc` 0x1803820ca), texture ops 0x180382c40
    (0x180a671d0), 0x180a6a960 (0x1809b4ef0), 0x180a6d300 (0x1809bad30), 0x180a6ac50, 0x180a66f70,
    0x180a69a90, 0x180383620/9c0/d60, 0x18091fec0.
  So "All" (3) writes every texture channel the mesh has, UV1/UV2 only that one if present [D 2026-12-11:
  SetFaceTextureParameters 0x1808e6c60 takes 0x180ccae10 for 3 (channels 0 and 1 whose stream handle +0x10e0 / +0x10e2
  is not the invalid DAT_1821e4d78) and 0x180ccc220 for 0/1 (that stream present, else nothing); reads take one
  channel, `uvSet < 2 ? uvSet : 0` (0x1802567e0). Port `lib/mesh/uv-channels.ts` editChannels / readChannel, tested].

---------------------------------------------------------------------------------------------------

### 4. "Tonemap Scale" dropdown

- Created in the view bar ctor 0x1801c6760 only if `g_pApplication->vf 0x90()` (app config KV) is null
  or `KeyValues::GetInt("tonemapping", 1) != 0` [D]. QPushButton "Tonemap Scale: Auto" with icon
  `game:tools/images/valve_style/arrow_down.png`, right-to-left layout, no focus, max height 30,
  `clicked()` → `OnClickedTonemapButton()` (view bar `+0xa8`) [D].
- Popup `CQHammerGlobalTonemapSetting` 0x1801c9960 (QFrame, view bar `+0xb0`, event filter installed)
  [D]: group box "Tonemapping Scale" holding `CQTonemappingControlsWidget` (0x181324230, fixed width
  800) built with (mode = settings +0xf0, postProcessing = settings +0xf8, min 0.03125, max 32.0); its
  signals `TonemapModeChanged(TonemapSetting_t)`, `TonemapScaleOverrideChanged(float)`,
  `TonemapFStopOverrideChanged(float)` → `UpdateToneMapSettings()`;
  `PostProcessingEnabledChanged(bool)` → `SetPostProcessingEnabled(bool)`; a QTimer every 250 ms →
  `TimerReadAutoTonemapValue()`. The popup emits `TonemapSettingChanged(TonemapMode_t, float)` →
  view bar `OnTonemapSettingChanged`.
- View bar metacall 0x180078320 [D]: slot 0 `OnClickedTonemapButton`: toggles the popup (only if the
  elapsed timer is invalid or > 200 ms since the last hide), shows it centred horizontally under the
  button; slot 1 `OnTonemapSettingChanged(mode, value)` → label 0x1801c9820; slot 2 = view distance
  icon refresh.
- Label 0x1801c9820 [D]: mode 0 → "Tonemap Scale: OFF"; 1 → "Tonemap Scale: AUTO"; otherwise
  "Tonemap Scale: %1" with `QString::number(value, 'g')`. At construction it is set from the saved
  settings (mode +0xf0, value 0x1807e8920 = +0xf4).
- Settings [D: 0x180848e30]: `TonemapMode` int default **1** (+0xf0; 0 = Off, 1 = Auto, 2 = Override),
  `TonemapScaleOverride` float default **1.0** (+0xf4), `PostProcessingEnabled` bool default true
  (+0xf8). Saved by 0x18084c2a0 [D: string refs].
- Effect, `CMapView::SetupRenderLayers` 0x180174668 [D]:
```
scale = 1.0
if view+0x4a0 (CToneMappingHelper*):
    helper.Init({-1,-1,1,-1,-1,100}); helper.vf0(doc+0xac4 float)
    scale = helper.vf8()              // auto exposure scale
    if view type > 2:                 // 3D
        alt = helper.vf0x30()
        mode = view render mode (+0x88)
        if (mode is lit: (mode<3 || mode==5) or fullbright-unlit path 0x18016e5f0) and
           (view type == 4 || mode in {3,5,6,7,9}):
            scale = view+0x17c4 (per-view override) if > 0
            else switch settings.TonemapMode: 1 → auto scale; 2 → TonemapScaleOverride; 0 → alt
        else scale = alt
renderContext->vf 0xd8(&scale)        // tonemap scale for the view
```
  [D for the control flow; I for helper vf names].

---------------------------------------------------------------------------------------------------

### 5. Build Map dialog

Already documented in `docs/re/BUILD_RENDER.md` (CQBuildMapDialog 0x1800d9050 / ctor 0x1800d9110,
presets, UpdateCommandLine 0x1800dc450, Build 0x1800dda10 …). Not re-traced here.

---------------------------------------------------------------------------------------------------

### Open items

- Undo of ToggleCordoning / ToggleCordonsVisible [D 2026-12-10]: not undoable. Neither opens a CUndoHistory record
  (Hammer's Ctrl+Z, CMapDocHistory::Undo 0x18086e610 → CUndoHistory::Undo 0x18152bcb0, replays only CUndoEntry
  records). The DmAttribute set 0x1805d0250 makes a `CUndoAttributeSetValueElement` only when
  g_pDataModel (0x1821b6968 → CDataModel 0x1824bbdc0, vtable 0x1816c4648) vf 0x208 UndoEnabledForElement
  (0x1805c3530: vf 0x200 IsUndoEnabled 0x1805c0660 = CUndoManager +0x84 bit 3, element file id +0x58 != -1) is true,
  then hands it to vf 0x290 AddUndoElement (0x1805bb070 → 0x18060ee60, no nesting check). CHammerApp::AppInit
  0x180126230 calls SetUndoEnabled(false) at 0x180126515 (`xor edx, edx; call [rax + 0x1f8]`); every other
  SetUndoEnabled call through g_pDataModel in hammer.dll (123 sites found by scanning for a load of 0x1821b6968
  followed within 12 instructions by `call [reg + 0x1f8]`) passes 0 or a value saved from IsUndoEnabled (scope
  guards), none a constant 1; and no `call [reg + 0x258]` (CDataModel::Undo, vf75 0x1805c34c0) follows a load of
  the pointer. So the set records nothing and nothing would replay it. Port already matched
  (`features/cordons/cordon-commands.ts`: plain store writes, no undo record).
- (settled 2026-12-11) Who consumes `doc+0x678`: the document frame update 0x180883e70 → 0x18088db30 (§1.4).
- `doc+0x88`: the node `IsNodeVisible` always keeps when it fails the cordon test: the document's root CMapWorld [D]
  (2026-12-11; was [I]). The post-load setup 0x18088bf20 calls 0x18092e1a0(doc+0x88), a CMapWorld method: it raises
  the world's load counter +0x2e10 (param_1[0x5c2]), the field 0x18092e0c0 reads on IsWorld nodes (CMapWorld vf 0x100
  0x180089680), and names it "worldspawn" (vf 0x860); AddNodeToWorld 0x1808794d0 falls back to doc+0x88 as the parent
  when no scope is open. The browser document has no world node (top-level nodes have parent null), so nothing needs
  the exception: cordon-visibility.ts, already matched (test cordon-visibility.test.ts).
- Exact semantics of 0x180c38f30 (the overlap test, and whether touching counts) and of the seven vf 0x420
  overrides.
- Cordon draw passes: what render modes 0xb / 0x1f mean, the helper model's role (vf71), and the label call
  0x18140eba0.
- Whether the Build Map compile honours cordons (BUILD_RENDER.md does not mention them).
- Tonemap: who writes `TonemapMode` (+0xf0) and `TonemapScaleOverride` (+0xf4). There is no direct xref.
  The popup slot `UpdateToneMapSettings` / `TimerReadAutoTonemapValue` bodies (CQHammerGlobalTonemapSetting
  metacall) were not decompiled. The meaning of TonemapSetting_t value 2 (override scale vs f-stop) and of
  CToneMappingHelper vf8 / vf0x30 is inferred.
- How each mesh op handles UV set 3 ("All"). The value is passed through to the mesh library.
- Note: in this build 0x18080c900 returns `node+0x370` (the visibility state). ADDRESSES.md calls it
  `CMapNode::GetParent`, which looks wrong (identical-code folding).

## Appendix D: View toggles: lights, grass, particles, model animation, LPV grid, light overlap, collision, overlays, nav

hammer.dll build **20261112** (Ghidra/ReVa). [D] = read in the decompile, [I] = inferred.
`g_HammerSettings` = 0x1824c9470. Settings loader `FUN_180848e30`, saver `FUN_18084c2a0` (section "3D Views"
and others). Status text goes through `FUN_18089c2e0(text, 0)`.

### 0. Settings table (defaults, persistence)

| setting | byte | getter / setter | saved key | default on load | notes |
|---|---|---|---|---|---|
| Force all lights on | +0x40 | 0x180847890 / 0x18084b750 | **not saved** | 0 (loader writes u16 0 at +0x3f) [D] | setter broadcasts an event only on change [D] |
| Show Grass | +0x41 | 0x180847a00 / 0x18084bcc0 | `ShowGrass` | **1** [D] | setter broadcasts (handler 0x1808435b0) |
| Show Particles | +0x42 | 0x180847af0 / 0x18084c030 | not saved | **1** (u16 1 at +0x42, so +0x43 = 0) [D] | event `EventShowParticlesChange_t` (0x180845cc0) |
| Show LPV Sample Grid | +0x43 | 0x180847a80 / 0x18084be20 | not saved | 0 [D] | menu label "Show LPV Sample Vis" (command name `ToggleLPVSampleVis` in the menu builder 0x1801d1ae0) |
| Show Light Overlap | +0x44 | 0x180847a90 / 0x18084be30 | not saved | 0 (`param_1[0x11]=0` → byte +0x44) [D] | |
| Show Water Planes | +0x45 | (n/a) | `ShowWaterPlanes` | 0 | context only |
| Overlay shapes | +0x46 | 0x180847ad0 / 0x18084bfb0 | not saved | 0 (u16 0x100 at +0x46 → +0x46=0, +0x47=1) [D] | |
| Show Collision Models | +0x31 | 0x1808479f0 / 0x18084bbc0 | `Show Collision Models` | 0 | **the saver always writes 0**, so it is effectively session-only [D] |
| Collision "Enclosed Mesh Debug" | +0x32 | 0x1808479e0 | `Show Collision Model Enclosed Mesh Debug` | 1 | the saver always writes 1 [D] |
| Model animation | global byte `DAT_18273899c` | — | not saved | 0 [D 2026-12-11: 0x18273899c is past .data's raw end 0x1823c0600 (zero-filled); the one writer is the toggle 0x180123745] | not part of the settings struct |
| Nav always visible | doc+0x10 +0xa5b | setter 0x180891300 | per document [D] | 0 [D 2026-12-11: CMapDoc ctor 0x180876760 stores dword 0x10000 at +0xa5a; the setters are the only other writers] | |
| Nav markup visibility | doc+0x10 +0xa5c | setter 0x180891360 | per document [D] | 1 [D, same store] | |

Colour setting names in the saver (`FUN_18084b2d0(kv, name, dword)`): `CollisionWireframe` = settings dword
index 0x6a, `CollisionWireframeDisabled` = 0x6b [D]. In this build that is byte +0x1a8/+0x1ac of the struct
the saver is given. The task's +0x244/+0x248 values are from a different base or build; check this before you
use them. The mesh collision drawer below does **not** read these colours.

Every menu item's checked state is refreshed by `FUN_1801c78e0` (toolbar) and `FUN_1801d2d10` (View menu) [D].

---

### 1. Force all lights on (+0x40)

`Cmd_ToggleForceLightsOn` 0x180123780 [D]: `set(!get)`; status "Enabled forcing all lights on" /
"Disabled forcing all lights on". There is no per-session refresh in the command. The light helpers read the
flag when they build their scene object.

Meaning: **it overrides only the entity's `enabled` keyvalue**. Lights whose direct mode is 0 stay off. Baked
modes are already always on in the editor.

#### 1a. CBarnLightHelper / CRectLightHelper / COmniLightHelper (the new CS2 lights)
Keyvalue parse `CBarnLightHelper::vf15` 0x1808051a0 [D]. Field offsets in the helper:
`enabled` +0xec, `directlight` +0x114 (byte), `bouncelight` +0x115 (byte), `bouncescale` +0x118 (float),
`fog_lighting` +0x124 (byte; string DAT_181df7110), `fogstrength` +0x128, `castshadows` +0x11c,
`fogshadows` +0x12c, `rendertocubemaps` +0xd4, fade_size_start/end +0x144/+0x148, shadowfade +0x14c/+0x150.

Here `on(h)` = `h.enabled || ForceLightsOn`. Readers [D]:
```
directScale(h)   0x180802fa0: directlight==1 -> 1.0 ; ==0 -> 0 ; else (2) -> on(h) ? 1.0 : 0
bounceScale(h)   0x180802d20: bouncelight==0 -> 0 ; on(h) ? bouncescale : 0
fogScale(h)      0x1808046c0: fog_lighting==1 -> fogstrength ; ==0 -> 0 ; else -> on(h) ? fogstrength : 0
```
In `CBarnLightHelper::vf78` 0x1808065f9 (the same pattern at 0x180808e11 and 0x18080b78a for the other two
classes), the scene light object is created only when one of the three is non-zero [D].
`FUN_180806a60` writes them as shader constants: 0x266c41fb = bounce, 0x89af0fd4 = direct, 0xe615a6e8 = fog.
It also sets 0x1776771 = (fog_lighting != 0) ? 2 : 0, 0xdee74b50 = castshadows, 0x230dbc02 = +0x130 [D].
The scene object flag 0x400000 is set when directlight==1 (baked) or rendertocubemaps [D].

#### 1b. CLightHelper (legacy `light` helper: light_omni / light_capsule / light_spot / light_directional /
light_environment / light_ortho)
`CLightHelper::vf15` 0x1807ddc35: `enabled` → +0xe4, `rendertocubemaps` → +0xe5, fademin/max +0xd0/+0xd4,
shadowfade +0xd8/+0xdc, `style` +0xe0, `minroughness` +0xe8 [D].
The bake description (`FUN_1807dc3b0`): `directlight` (default 2), `bouncelight` (default -1), `bouncescale` 1.0,
`castshadows` 0, `bakedshadowindex` -1, `shadowpriority` -1 [D].
In `FUN_1807de190` (render/update), directlight 1 or 3 (baked) is **rewritten to 2** for the editor preview.
The shadow map becomes 256 when type==1, otherwise 512, clamped to ≤512 [D].
Then `FUN_1807dace0` 0x1807dace0 [D]:
```
on = helper.enabled(+0xe4) || ForceLightsOn
create scene light only if (desc.directlight == 2 && on && helper+0x9c && lightDesc+0x28)
bouncelight == -1 resolves to: directlight 1/3 -> 1, 2 -> 0
```
So a disabled legacy light has **no scene light at all** unless Force is on.

Port: one global flag. Light visibility/intensity = the rules above. Re-evaluate every light helper when the
flag changes. [D 2026-12-11] The setter 0x18084b750 broadcasts `EventForceLightsOnChange_t` (0x180843740) on
the global event source DAT_1824cc980. Two listeners register it (0x180150bf0): the document's handler 0x18013ea50
(from 0x18012d179) calls 0x180886e90 (collect every entity of the world, 0x180871850 filter 3, and call vf 0x200(obj, 1)
on each: re-evaluate its helpers) then 0x1801831a0(views, 0x900) (bit 8: RefreshSceneSettings per view); and the
menu's 0x1801c5640 (from 0x1801c59b7), which sets the action with id 0xc checked. Port: MapLights, use-light-list and
EntityHelpers select the toggle, so every light helper re-evaluates and the views redraw on the change; the menu
check reads the same toggle.

---

### 2. Show Grass (+0x41)

`Cmd_ToggleShowGrass` 0x180123820 [D]: status "Show Grass" / "Hide Grass". Readers:
- **CDetailPropObjectManager** (detail props: the material-driven detail/grass sprites and models).
  The constructor 0x180b7e720 copies the flag into mgr+0x10. Per update `FUN_180b7f1e0` [D]: on a change,
  store it and call `FUN_1814b3380(mgr+0x78, flag)` (the scene-side detail system). When turning off it clears
  the dirty hash set and calls `FUN_1814b2e40` (removes everything); when turning on, `FUN_180b7f3b0` (rebuilds
  all). While on, `UpdateDirtyObjects` runs each update.
- **Terrain grass tiles** (`CMapGrassTile`, `CMapGrassTileCollection`; manager in mapdoclib/grasstilemgr.cpp).
  On creation and on the broadcast (`FUN_180ba2b40`), every tile gets `vf 0x608(showGrass)` (set visible) [D].
- `CTerrainGrassTileRenderable::Render` vf2 0x180b5b800 draws nothing unless `ShowGrass` is set [D].

Grass = detail props + terrain grass tiles (CMapTerrainGrass layers). Ordinary prop models are not affected [D].

---

### 3. Show Particles (+0x42)

`Cmd_ToggleShowParticles` 0x180124640 [D]: status "Show Particles" / "Hide Particles". For every session:
- on: `FUN_180140590(s)` then `RestartParticleEffects FUN_1801400d0(s)`
- off: `FUN_180140590(s)` only.

`FUN_180140590` (refresh document display filters) [D]: pushes the game-objects-only and vis-contributors
settings into the doc (`FUN_180893650(doc, …)`, `FUN_180891fa0(doc, +0x2d)`) and pokes the scene. It calls
`FUN_180894aa0(doc,0)`, which visits every node with `FUN_180894b60` (an update or visibility refresh of every
node), then repaints the views and calls `FUN_18097a840` per entry of session+0x138+0x98.

Visibility: **`CParticleHelper::vf43` 0x1807f5b74** = `CBaseHelper::vf43() && ShowParticles` [D]. vf43 is the
helper's should-draw test, held by 3 classes [D 2026-12-11, RTTI of the vtables holding 0x1807f5b60 at slot 43]:
CParticleHelper 0x1817530b8, CEnvParticleGlowHelper 0x181def9d0, CParticleRopeHelper 0x181e00d18. The port's
MapParticles drops all three (glow and rope included) while the toggle is off. Hidden particles are not drawn. Their simulation is not stopped by the toggle; turning the flag
back on restarts them.

**RestartParticleEffects** `FUN_1801400d0` [D]:
```
doc = session+0x138; list = []
if doc+0x130 (selection set):
    for node in selected nodes (FUN_18089fca0(sel, out, 1)):
        for helper in node.helpers (count +0x180, array +0x188):
            if dynamic_cast<CParticleHelper>(helper): list.add(helper)
if list empty:      # nothing selected, or no particles in the selection
    worlds = [doc+0x10] + FUN_180a261c0(doc+0x6c8)   # main world + the other loaded worlds
    for w in worlds: if w+0x88: FUN_180151fb0(w+0x88, tmp, list, 7)   # all particle helpers
for h in list: FUN_1807f4f80(h)  # restart
```
So with particle helpers selected, only those restart; otherwise every particle in the map restarts [D].

`FUN_1807f4f80` restart [D]: `FUN_1807f2bc0` stops and destroys every instance (`FUN_181257800(…,0,0,0,0)`,
release, then frees the 64 CP entity handles at +0xd8). Then, if the effect resource (helper+0xb8) is valid,
for each system slot (count +0xc0, array +0xc8):
- set seed slot+0xae0 = helper+0x2f8;
- create the instance `FUN_181258fd0(slot+0x68, def, seed)`;
- for 64 control points, type at slot+0xd8+i*0x28: 0 → CP at the helper origin (+0xb0) for CP0, default
  otherwise; 1 → CP from a target entity; 2 → fixed position.
Finally vf 0x238 (refresh render) [D].

---

### 4. Model animation (global `DAT_18273899c`)

`Cmd_ToggleModelAnimation` 0x180123720 [D]:
```
new = !flag
if flag (turning off): FUN_181438ae0()   # for every animated model: cycle +0x3f0 = 0, reset anim graph
                                           # (+0x3e0 vf 0x270, set cycle), reset pose params (+0x2b0)
                       FUN_18142e3e0(0,0) # one last update with dt 0 while still "on" -> pose at frame 0
flag = new; broadcast (FUN_18012ba70)
```
`FUN_18142e3e0(dt, b)` [D] walks the global list `DAT_182215a60[DAT_182215a58]` (every tools model instance):
- off: each instance with +0x301 set → +0x301=0, vf 0x108 (stop); counter `DAT_1827389a0`=0.
- on: `if dt > 1.0: dt = 0.1`; each instance: if +0x301 is clear, set it and call vf 0x100 (start);
  `FUN_18142def0(inst, dt, b)` advances it by `dt * inst.playbackRate(+0x2c0)` through the anim graph or
  sequence (+0x2b0 graph, +0x56 controller).
Time source: `FUN_180883e70(doc, time, …, doAnim)`: `dt = time - doc+0xac4` (doc clock), then
`FUN_18142e3e0(dt, 1)` [D].
While on, `AppRunFrame` passes the flag to `FUN_180183720(viewMgr, flag)`, which repaints **all** views every
frame instead of only dirty ones [D]. The view constant 0x19f627ca = flag goes to the shaders (via 0x1801773f0) [D].
Which sequence plays is traced in MAP_PARTICLES_ANIMATION.md "Model animation" [D]: CModelHelper::vf15 0x1807eb300 (preview-animation keys, `defaultanim`, `use_animgraph`), SetAnimation 0x181439910 (sequence name, else activity, else the helper's `defaultAnimation`, else flags 0x400 / 0x800 / the default sequence). Port `model-animation/sequence-choice.ts`, tested.

---

### 5. Show LPV Sample Grid (+0x43)

`FUN_180123870` (ToggleShowLPVSampleGrid) [D]: status "Show LPV Sample Grid" / "Hide LPV Sample Grid". Then, on
the active session's active view's document, `FUN_181443780(FUN_1808861f0())` (marks the scene or render
world dirty).
Readers:
- `CBakeResourceHelper::vf2` 0x1807d4cc0 [D]: builds a KV3 from the entity keyvalues plus
  `show_lpv_sample_grid` = flag, `is_selected_in_hammer`, `hammer_preview_lighting`, `force_cubemap_array`,
  `handshake`. For `func_combined_light_probe_volume` it adds `box_mins`/`box_maxs`. The KV3 goes to a
  game-side bake-resource renderable (`FUN_18143f1a0`). **The grid is drawn by the game client, not by Hammer** [D 2026-12-11: client.dll 20261124
  0x1802823a0, the light-probe-volume KV parse that also reads light_probe_size_*/atlas_*, voxel_size and the
  lightprobetexture* keys, stores `show_lpv_sample_grid` at byte +0x6a; toolscenenodes 0x18023ac97 only writes the
  key, like Hammer's vf2]. Traced and ported: LIGHTS.md §15.4. Helper `bakeresource` is used by env_light_probe_volume,
  env_cubemap, env_cubemap_box and env_combined_light_probe_volume [D 2026-12-11: game/core/lights.fgd lines 70, 85,
  107, 130-131; no CS2 FGD declares func_combined_light_probe_volume, so its box_mins/box_maxs branch never runs in CS2].
- `SetupRenderLayers` (0x180174e05): view constant 0xc929ca8d = flag [D].
- `CEditBoxHelper::vf2` (0x180104ce2): when edit-box flag +0xb5 is set, the box is hidden while the LPV grid is
  shown (`draw = !b5 || !LPV`). With flag +0xb6, it also needs setting +0xe8 [D].
Port: `features/light-probes/` (LIGHTS.md §15).

---

### 6. Show Light Overlap (+0x44)

`Cmd_ToggleShowLightOverlap` (session) 0x18013ff30 → `FUN_180892170(doc)` [D]:
collects nodes `FUN_180871850(root, …, list, 3)`, calls `vf 0x200(1)` on each (invalidate render), then
`set(!get)` on +0x44. No status text.

Per-view update `FUN_1801834b0` [D]:
```
active = LightOverlap || any view with (+0x88 == 9 && +0x90 == 2)   # render mode 9 = GPU modes, +0x90 = 2 = Rtx_PreviewLighting [D 2026-12-11: Cmd_Rtx_Path_Tracing_etc 0x1801ec3a0 binds Path_Tracing 0 / Visualization 1 / PreviewLighting 2 (registration 0x1801e740b..0x1801e7527), switches to mode 9, and 0x180177f10 stores the index at view+0x90 (0x180177f30)]
if active and none exists: create CComputeBakedShadowAssignment (0x68 bytes, FUN_180a376b0)
on inactive: destroy the renderable and the assignment
every 0.5 s (doc clock +0xac4 > last + 0.5): IncrementalUpdate(); on a change, refresh the renderable
if LightOverlap && !renderable: renderable = new CLightOverlapRenderable(assign, doc)  # 0xb0 bytes, 0x180a9e640
```
The renderable listens to `EventSelectionChange_t`. `CLightOverlapRenderable::vf2` 0x180a9f640 [D]:
- With a selection: keep only selected entities whose classname starts with `light_`, gather their light
  volumes (`FUN_180861040`), and mark the lights overlapping them as state 1 (selected) or 2 (overlap).
  Without a selection a lambda draws every light (0x1817c06c0).
- Draw call `FUN_180a9ecf0(this, ctx, light, focus, fill, outline, 1)` in layer 0x13:
  - **fill** = `shadowChannelColour[bakedShadowIndex]`; table 0x1817c0618 (RGBA bytes):
    0 = (0,255,255) cyan, 1 = (152,251,152) pale green, 2 = (128,0,128) purple, 3 = (255,192,203) pink.
    When the index is -1 (not assigned, i.e. more than 4 shadowed lights overlap): **red** (255,0,0).
  - **outline** = (138,43,226) blue-violet for state 1, (69,21,113) for state 2.
  - When `focus` is 0, the fill is lightened halfway to white: `c + (255-c)*0.5` per channel, alpha too.
  - Shape: the light's influence volume from the assignment (`FUN_180a3de10`; the meshes are FUN_180a3d3c0's
    builders, HELPERS_LIGHTS.md §5 "Volume builders" [D]). With no volume (directional
    light) it draws a small cross: lines of 480 and ±12 offsets around the light.
The threshold is 4 shadow channels: CComputeBakedShadowAssignment gives each shadowed baked light one of 4
channels, and lights that can't get one draw red [D 2026-12-11: FUN_180a3ccd0 starts each light's free mask at 0x01010101 (4 bytes), takes the first free slot while `slot < 4`, else leaves +0x328 = −1; the first three +0x20c directional lights pre-take 0..2. Port `map-lights/shadow-assignment.ts`, CHANNELS = 4].

---

### 7. Show Collision Models (+0x31)

`Cmd_ToggleCollisionModels` (session) 0x18013ff10 → `FUN_1808920b0(doc)` [D]: `set(!get)` on +0x31, then
`FUN_180886fd0(doc)` (collect nodes, call `vf 0x200(1)` on each to invalidate render, …). No status text.

Readers (each node's vf2 draw) [D]: `CMapMeshBase::vf2` 0x1808edabc (layer pass 5), `CMapPath::vf2`,
`CMapCable::vf2`, a model or physics vf2 (0x180a26e7b), vf44 0x18035ecdf, and others.
Pattern: `if ShowCollision (&& node vf 0x8a0 "has collision") { drawCollision(node); if !picking return; }`.
That is, with the flag on, the normal draw is **replaced** by the collision draw.

Mesh collision `FUN_1808f8940` [D]:
- Build the collision geometry: `FUN_180ab09f0(mesh, 0x20, …, gameSettings collision cfg FUN_180847b70,
  enclosedDebug = mesh has phys data && setting +0x32, …)`.
- Triangles get vertex colour **0x80ffc080 → RGBA (128,192,255,128)** (light blue, half alpha). They are
  drawn twice, in render modes 5 and 0x1a [D 2026-12-11: PushRenderMode 0x18141e850, not layers; table 0x181a3e230: 5 = 0x21 wire, depth-biased; 0x1a = 0x26 translucent D_SHADED, depth-biased (COLLISION_SUBDIV_UV.md §1.3)]. The debug lines' "layers" below are modes too: cyan in mode 5, the enclosed-mesh lists in mode 4 (0x11, no depth test); `CollisionModels.tsx` now matches (the red / magenta lines were depth tested, the cyan ones unbiased)
- Debug lines when present: (64,255,255) width 2.0 in mode 5; then, only with setting +0x32,
  (255,64,64) width 4.0 and (255,64,255) triangle edges width 3.0 in mode 4.
- In the pick pass, for node type 4: `FUN_1808f94c0` with colour 0x80ffc080, and (64,96,127) for a second
  set (`FUN_180d04a30(mesh+0x93)`).
`CollisionWireframe` / `CollisionWireframeDisabled` (the colour settings) are read elsewhere, probably by
model physics hulls. Not traced.

---

### 8. Overlay shapes (+0x46)

`Cmd_ToggleOverlayShapes` (session) 0x18014bf10 [D]: `set(!get)` only, no status, no refresh.
Readers: **CMapStaticOverlay** (mesh-based static overlays) [D]:
- `vf0` 0x1808fd4e7 (scene-object build): calls `CMapMeshBase::vf0` (builds the source mesh render) only when
  the flag is on.
- `vf2` 0x1808fd09a (draw, layer pass 5, not picking): when on, it draws the overlay's source mesh shape
  (`CMapMeshBase::vf2`). Then in layer 0x1b it draws its projection mesh (`FUN_1808f9be0` → wire with
  colour 0xffffffff, width 1.0). When off, the base mesh is drawn only when selected or in a selection pass.
  The projection box gizmo (size from game settings `FUN_18097c370` × 0.5) is drawn independently.

---

### 9. Nav visibility (doc flags)

`Cmd_ToggleNavAlwaysVisible` 0x18014beb0 → `FUN_180891300(doc, !doc[+0xa5b])`;
`Cmd_ToggleNavMarkupVisibility` 0x18014bee0 → `FUN_180891360(doc, !doc[+0xa5c])` [D].
The setters, on a change: store the flag, set doc+0x678 = 1 (the visibility-dirty flag: the next document frame 0x180883e70 → 0x18088db30 re-runs
visibility over the whole world [D] 2026-12-11), and broadcast
`EventNavAlwaysVisibleChange_t` / `EventNavMarkupVisibilityChange_t` to the doc's listeners and doc+0x18's [D].
Menu text: "Toggle Nav Always Visible". The nav markup class comes from gameinfo `NavMarkupEntity` (read in
HammerGameSettings_LoadFromGameInfo 0x18097cb80; CS2: func_nav_markup [D 2026-12-11: game/csgo/gameinfo.gi line 748 `"NavMarkupEntity" "func_nav_markup"`]).
Readers [D 2026-12-11, binary scan]: CMapDoc::IsNodeVisible 0x180891cd0 adds filter bit 0x80 when +0xa5c is off (func_nav_markup entities hide) and 0x100 when the game has no nav or neither +0xa5a (nav tool active) nor +0xa5b is on (CMapNavData hides); 0x1801c8170 reads both for the menu. CToolNavMeshPolyclip vf21 0x1803431c0 keeps +0xa5c in tool+0x138, forces it on and sets +0xa5a; vf26 0x180343957 restores +0xa5c and clears +0xa5a. Port `nav/nav-visibility.ts` (filter) and `nav/nav-doc-flags.ts` navToolChanged (the tool's hold on Markup, added 2026-12-11), tested. Nav mesh colours are settings
`NavMeshSolid` / `NavMeshWireframe` (loader 0x180848450).

---

### Open items
- (settled 2026-12-11) ForceLightsOn listeners: see §Force all lights on (EventForceLightsOnChange_t).
- (settled) The model animation sequence choice: MAP_PARTICLES_ANIMATION.md, `model-animation/sequence-choice.ts`.
- (not portable) The LPV grid visuals: OVERLAYS_NAV_DETAIL.md §4.
- (settled 2026-12-10) The geometry of light-overlap volumes: HELPERS_LIGHTS.md §5 "Volume builders" [D] (legacy
  light_spot FUN_180a3f2c0 too, no port consumer).
- (settled) The nav flags' readers, and that no file keeps them: OVERLAYS_NAV_DETAIL.md §2.
- (settled) The `CollisionWireframe(Disabled)` colours: COLLISION_SUBDIV_UV.md §1.5.
- (settled) The shadow assignment runs in the view mode +0x88 == 9 with +0x90 == 2 too: HELPERS_LIGHTS.md §5; the browser has
  no GPU modes.

## Appendix E: Texture lock / scale lock / component lock: RE pass (hammer.dll 20261112, Ghidra/ReVa)

All addresses are **build 20261112** (the Ghidra program). [D] = decompiled/disassembled, [I] = inferred.

### Verdict [D] (rewritten 2026-12-05)

**The three locks decide, at the end of every polymesh operation on a mesh, whether its corner UVs stay or are
rewritten from the face texture parameters.** An earlier pass of this appendix said nothing reads bits 1 / 2 / 4; it
missed the reader, because the mask that BeginScope stores at mesh+0x3ba8 is the flag word of the CMapMesh op listener
(listener at mesh+0x3ba0, flags at +8). That listener's op-end handler vf1 0x1809a48d0 hands it to vf259 0x1809a4eb0.
The full pass is §8. With Hammer's defaults (lock on, scale lock off, component lock off):
- **moving vertices / edges / faces**: the faces round the moved vertices get their UVs rewritten from their
  (unchanged) parameters, so the texture stays put in the world and does not stretch. With component lock on the UVs
  stay and the parameters are refitted to them (the texture stretches with the geometry).
- **moving an object**: the UVs stay (the texture moves with the object) and every face's parameters are refitted.
  With texture lock off every face's UVs are rewritten from the parameters, so the texture stays in the world.
- **rotating an object**: always as texture lock on.
- **scaling an object**: every face's UVs are rewritten from the parameters (the texture keeps its world size). With
  scale lock on the UVs stay and the texture stretches.
- **other mesh ops** (no scope, mode 0): op+0xd0 decides; 0 (most ops) follows component lock.

### 1. Settings [D]

| setting | g_HammerSettings (0x1824c9470) | getter | setter (fires event) | KV key (load 0x180848e30 / save 0x18084c2a0) | default |
|---|---|---|---|---|---|
| texture lock | +0x35 | 0x180848050 | 0x18084b930 → EventTextureLockChange_t | `"Locking Textures"` (hash 0x132387e3) | **true** (1) |
| scale lock | +0x34 | 0x180848080 | 0x18084baf0 → EventTextureLockScaleChange_t | `"Scale Locking Textures"` (0x4934a11d) | **false** |
| component lock | +0x36 | 0x180848020 | 0x18084b3c0 → EventTextureLockComponentChange_t | `"Component Locking Textures"` (0xac4538e4) | **false** |

- Load: `*(+0x35) = ReadBool("Locking Textures", 1)`, `*(+0x34) = ReadBool("Scale Locking Textures", 0)`,
  `*(+0x36) = ReadBool("Component Locking Textures", 0)` (0x180848e30). Save writes the same three keys (0x18084c2a0).
- Commands [D]:
  - Cmd_ToggleTextureLock 0x180123f10: `set(!get)`, then status "Texture locking on/off".
  - Cmd_ToggleTextureLockScale 0x180123f70: "Scale texture locking on/off".
  - Cmd_ToggleTextureLockComponent 0x180123fd0: "Component texture locking on/off".
  - Each one also calls 0x181481320(g_pHammerApp) (UI refresh).
- Toolbar/menu state: 0x1801c4ea0 sets the QAction checks (ids 6, 7, … from the three getters). The Qt property
  accessor is 0x181341c70 (case 4 = scale lock, 5 = lock).
- **+0xdf0 = "settings initialised" byte** [D]:
  - the ctor 0x180846f80 clears it;
  - Init 0x180847c40 sets it to 1, after `HammerGameSettings_LoadFromGameInfo` and the KV load (0x180848e30). The
    getter is 0x180848040.
  - The mask is 0 until settings are loaded, so in practice it is always the user's settings.

### 2. Mask builder [D]

```
mask = 0
if (settings+0xdf0) {                       // initialised
    mask = lock(+0x35)                       // bit 1
    if (scaleLock(+0x34)) mask |= 2
    if (componentLock(+0x36)) mask |= 4
}
```
Sites (20261112):
- CGizmoHelper::vf0 0x18011c9c0 (`GetTransformFlags` of the gizmo client interface, vtable 0x181df1358 slot 0).
- CMapMesh vf17 SetOrigin 0x1809a23d0: `BeginScope(1, mask)`, an op "SetAngles" around CMapNode::SetOrigin, EndScope.
- CMapMesh vf18 SetAngles 0x1809a2520: `BeginScope(1, mask | 0x40)`.
- 0x1809a8560 (CMapMesh AssignMaterialToFaces wrapper): `BeginScope(1, mask)`.
- 0x18085d0e0, called from CMapEntity vf17/vf18/vf106 and vf143: an entity origin/angle change runs `BeginScope(1, mask)`
  on its children.
- 0x18033dab0 (a tool, 6 callers 0x1802916d0…): `BeginScope(2, mask)`.
- CObjectSelectionSet vf64 0x180938c80 (snap selection to grid): `Transform(M, mask, 0)` via vf 0x1d0.
- 0x1801416e0 (per-node snap): `node->vf25(T, mask)` via 0x1809eb780.
- 0x18088ad30 (paste with transform): `node->vf25(M, mask | 0x40)` via 0x1809eb800.
- 0x18089dfd0 (one-shot selection transform): `set->vf57(flags)`, `vf58(M, flags, 0)`, `vf62(flags)`. The same word
  serves as the scope "kind" and as the transform flags, so lock bits and gizmo bits share one namespace.

**Flag namespace** (from the consumers) [D]:
- 1 / 2 / 4: lock / scale lock / component lock. Read by CMapMesh vf259 (§8).
- 8: local frame. FUN_1809eb630 swaps the multiplication order. DoTransform skips the origin move for local
  rotate/scale and zeroes the bake translation.
- 0x10: bake scale (mesh: ApplyTransform; entity/box: scales).
- 0x40: rotate (angles via 0x1809eb630).
- 0x100: CMapNode::Transform does not recurse children.
- 0x20: only appears in the EndScope test `mask & 0x30`.

### 3. Where the mask goes [D] (the "no other reader" result below holds for the scope field; the reader is the op listener, §8)

- **Scope interface** (node+0xe0):
  - CMapMesh::vf0 0x1809a1610: `*(node+0x3ba8) = mask; polymesh(+0x498)+0x3510 = 0; CMapNode::vf0(mode, mask)`.
  - CMapNode::vf0 0x180850af0: `node+0x3c8 = mode`, forward (mode, mask) to the children's scope, then vf 0x758.
  - CMapMesh::vf1 0x1809a1660:
    ```
    refresh = (mode == 2) || (mask & 0x30)
    CMapNode::vf1
    mask = 0
    if (polymesh changed (0x1808ccfd0))
        vf 0x758
    if (refresh)
        0x1809b8c80
    ```
  - polymesh+0x3510 is unrelated: it is the "render mesh built" flag, set and tested by 0x1808ccfd0, 0x1808dba50,
    0x1808eb330, SetWholeMeshOverrideMaterial and TransformPositions' helpers. It is not a lock.
- **Disassembly scan** (capstone over all .pdata functions) for memory operands with disp 0x3ba8 / 0x3ac8:
  - store 0x1808ff634 (ctor, zero);
  - store 0x1809a1625;
  - `test [rbp+0x3ac8], 0x30` at 0x1809a1688;
  - clear 0x1809a16a8;
  - 0x1809fc935 is CMapTileMesh's own +0x3ba8 pointer, an unrelated field.
  - No other reader of the field. +0x3ba8 is the op listener's own flag word (listener at +0x3ba0), which vf1
    0x1809a48d0 reads as `*(listener + 8)` (§8).
- **Inlined settings reads**: no RIP-relative access to g_HammerSettings+0x34..0x36 exists. The getters are the only
  path, and every getter caller is listed in §2.
- **Node Transform (vf25, slot 0xc8)** for every CMap* class (RTTI scan): only bits 8 / 0x10 / 0x40 / 0x100 are tested.
  - CMapMesh / CMapStaticOverlay DoTransform 0x1809a2710: see §4.
  - CMapTileMesh 0x1809fc7d0 = DoTransform plus a tile update.
  - CMapEntity (and Cable, ChoreoAnchor, NavLink, Path) 0x180895c10.
  - CMapBox 0x180bae1b0, CMapGroup family 0x1809ebcb0, CMapInstance/Prefab 0x18098b200, CMapPathNode 0x180821f20,
    CMapTileGrid 0x18093e550, CMapTerrain 0x180ade470, CMapTransform/locators 0x180a1fb70, CMapCordon 0x180aa76a0.
  - CMapNode::Transform 0x180856bb0 and CMapPoint::vf25 0x1809eb380 (origin = M·origin).
- **Selection sets**:
  - CObjectSelectionSet vf57 0x180933760 (begin, kind → each node's BeginScope(1, kind)).
  - vf58 0x1809336d0 → 0x1809eb800 per node, then vf 0x1e0 (pivot) unless `& 0x50`.
  - CPolyVertexSelectionSet vf58 0x18090d780 and CPolyFaceSelectionSet vf58 0x18091c490: per mesh,
    ApplyTransformToVertices / ApplyTransformToFaces with an optional slide-constraint map. The flags reach only the
    pivot update vf 0x1e0 (0x1800bcfd0).
  - Edge set 0x180914560 calls ApplyTransformToEdges [D] (2026-12-11; was [I] "same shape, not read line by line"):
    line by line the vertex set's shape, with GetSelectedEdgesByMesh 0x180917a70(set, 0) and 0x1809a8380 (frame
    0x1808f3a40, then CHammerPolyMesh::ApplyTransformToEdges(mesh+0x498, edges, M, slide map, 0)); vf 0x1e0 unless
    `& 0x50`, then vf 0x160.
  - The callers are each set's vf61 (vertex 0x18090d340, edge 0x180914120, face 0x18091bed0) with the gizmo record
    (flags at +0x108) [D]: with flag 8 every component moves in its own frame (0x180bfa9b0 / 0x180bf88a0 per entry
    of set+0xf0, stride 0x50) straight through 0x1809a8440 / 0x1809a8380, and vf58 is **not** called, so the pivot
    stays; otherwise vf61 builds M (0x10 scale: 0x180b1dbc0; 0x40 rotate: 0x180b1dd20; else the record's matrix) and
    calls vf58(M, flags), which carries the pivot (vf60 0x1800bcfd0 = SetPivot(M · pivot)) only without 0x50. So a
    component pivot follows a world translation and stays put for rotate, scale and local-space moves. Port:
    gizmo-target.ts compTarget `carriesPivot` (it used to carry the pivot through every matrix); test
    comp-pivot-carry.test.ts.

### 4. What each operation does to texture data [D]

**Object translate / rotate (mesh)**: CMapMesh::DoTransform 0x1809a2710 (op "DoTransform"):
```
if (!(f & 8) || !(f & 0x50))  CMapNode::Transform(M, f | 0x100)   // origin = M·origin
if (f & 0x40)  angles = FUN_1809eb630(angles, M, f & 8); SetAngles  // vf 0x90
if (f & 0x10) {                                       // bake
    L = inv(frameAfter) · M · frameBefore; if (f & 8) L.translation = 0
    CHammerPolyMesh::ApplyTransform(L)
}
vf 0x760(1)
```
- Translate and rotate change only origin/angles. Polymesh vertices, the face attributes textureAxisU/V (15–18) and
  textureScale (19/20), and the per-corner texcoord (attr 4) are all mesh-local and untouched.
- DoTransform itself writes no texture data; the op-end pass (§8) then keeps or rewrites the UVs per the locks.

**Object scale (bake)**: CHammerPolyMesh::ApplyTransform 0x1808b9f70 (op "ApplyTransform"):
1. position stream (stream index at +0x688 into the table at +0xd0): `p = M·p` (0x180bfde00 → 0x180bfcfe0);
2. per face, the displacement-like data from 0x180d03d80 (flags 0x121): `(x - base)·|column| + base`, with the
   matrix column lengths, written back by 0x180d082f0;
3. bounds reset (+0x351c..+0x3530); dirty flag 4 (0x180ccf9c0); stream bookkeeping 0x180333b40.

- **No texture axis, offset, scale or texcoord is written.** Corner UVs keep their values, so the texture stretches
  with the mesh. Face params keep their old local values: `textureScale` is not multiplied, with scale lock on or off.
- CMapMesh::SetScales 0x1809a2670 and BakeTransform 0x1809a2280 use the same ApplyTransform.

**Component move**: ApplyTransformToVertices 0x1808bad70 / Faces 0x1808bac30 / Edges 0x1808baaa0 →
TransformPositions 0x1808e9800.
- The CMapMesh wrappers 0x1809a8440 / 0x1809a83e0 / 0x1809a8380 convert the matrix to mesh space with 0x1808f3a40.
- TransformPositions writes positions only (MESH.md: dirty flag 4, slide map).
- No mask parameter exists on this path; it flags the faces round the moved vertices with 4, and the op-end pass
  (§8, mode 2) rewrites their UVs unless component lock is on.

### 5. Entities / models [D]

- CMapEntity::vf25 0x180895c10 tests only 8 / 0x10 / 0x40.
  - 0x40: angles via 0x1809eb630 + SetAngles.
  - 0x10 without 0x40: new scales = old scales × the column lengths of M (or of M·frame when not local).
  - Then CMapNode::Transform and SetOrigin.
- Entities and models have no face texture data. Brush-entity child meshes are handled as in §4.
- An entity has no faces, so the scope mask that 0x18085d0e0 opens does nothing on the entity itself. It matters for
  the meshes among its children (§6, Object Properties).

### 6. Port [D] (finished 2026-12-05)

- `lib/mesh/texture-lock.ts`: vf259 (`keepsTexcoords`), the writers 0x1808c1e90 / 0x1808c2770 and vf1's texture
  pass (`opEndTexture`).
- `features/texture-lock/texture-lock-scope.ts`: the object (mode 1) and component (mode 2) scopes. The selection
  gizmos (translate / rotate / scale / box, typed values and repeats through the same targets) and the object nudge
  call them with the gizmo record's flags (`helperFlags`: lock bits plus 0x10 / 0x40). A rewrite runs every tick; a
  refit of the parameters (invisible) runs once at the drag's end.
- **Mode 0 after every mesh op** (`lib/mesh/op-texture.ts`, `op-face-flags.ts`): `operation(fn, texMode)` takes op+0xd0
  (§8 list: BevelEdges / BevelFaces / MergeMesh / BakeSubdivisionForFaces / CreateFaceLocalFromPoints /
  AdaptFacesToDisplacement = 1; CombineFaces = 2; the rest 0). The outermost op ends with vf10's refresh, then the
  texture pass, but only when the feature layer runs it inside a node context (`onNode` / `onMesh`, which carry the
  node origin, the face texture sizes and the live component lock). A bare polymesh has no listener and gets no pass,
  as in Hammer. Every mesh command that edits a node goes through `onNode`. Ops that run in another space (displacement
  strokes, overlay creation) call `opEndOnNode` with their flags. The face flags each writer records (§8 "Flag
  writers") are recorded in the port's writers too.
- **The other mask sites of §2:**
  - SetOrigin / SetAngles from Object Properties (vf17 / vf18) and the entity children 0x18085d0e0:
    `features/entities/property-transform.ts`.
    - A mesh origin edit ends in mode 1 with the lock mask.
    - A mesh angle edit turns the display-space vertices and ends in mode 1 with mask | 0x40, so the UVs always stay.
    - An entity origin or angle edit carries every descendant by new frame · old frame⁻¹. Each mesh among them ends in
      mode 1 with the lock mask.
  - AssignMaterialToFaces: `features/materials/assign-material.ts`.
    - 0x1809a8560 (whole mesh: ApplyMaterial outside face mode, a drop onto a mesh): mode 1.
    - 0x1809a8540 and the face drop or paint: mode 0, with the faces flagged 0x80.
  - Paste with transform 0x18088ad30 (Paste Special, `features/edit/paste-special.ts` `pasteMove`): vf25 runs with no
    scope open, so the node stays in mode 0. DoTransform's op flags no face, so the pass has nothing to do and the UVs
    stay. Mesh copies now turn with the rotation; before, only their yaw key changed.
  - The one-shot transform 0x18089dfd0, whose only caller is Paste's placement under the cursor (Cmd_Paste_etc, flags
    CGizmoHelper::vf0() | 0x40), ported 2026-12-06 (Appendix G, `features/edit/paste-command.ts`): an object scope
    with 0x40 keeps the UVs and refits the parameters (`pasteMoveLocked`: keepBaseTexcoords + objectTexturePass).
  - Snap Selected To Grid (Ctrl+B) and Snap Selected To Grid Individually (Ctrl+Shift+B), ported
    (`features/snap-to-grid/`, Appendix F):
    - Objects: CObjectSelectionSet vf64 0x180938c80 and the per-node 0x1801416e0 pass the lock mask to
      `Transform(M, mask, 0)` / vf25 but open no scope. Mode 0 with no face flagged leaves the UVs as they are, so no
      texture pass runs (mesh copies keep their UVs through `keepBaseTexcoords`).
    - Components (MESH.md §4.30): SetVertexPositions / TransformPositions and MergeVertices ops, each in `onNode`.
      Mode 0, op+0xd0 = 0: component lock decides.
  - Mesh Projection (0x18033dab0 = CToolMeshProjection::UpdateProjection, tool 34, BeginScope(2, mask)): ported in
    `features/mesh-projection/projection-apply.ts`, each run's moved vertices through `componentTexturePass` (or
    `keepBaseTexcoords` with component lock), docs/re/MESH_PROJECTION.md §3.3.

### 7. Settled checks (2026-12-05)

1. **Listeners in CMapNode::Transform** (node+0x180 count / +0x188 list; vf 0x58 gets (M, flags)) are attached
   helpers. The texture pass reads only the op listener (polymesh+0x3538, item 4) and the scope mode. A Transform
   listener that changed the mesh would do it through a polymesh op, which ends in the same pass. [D 2026-12-23] None
   does: `CBaseHelper` and every class derived from it (RTTI, 20261112) has one of eight bodies in slot 0x58, and none
   reaches a mesh. 0x18011d270 (CBaseHelper) marks the scene object (vf 0x200); 0x1800c5850, 0x1800c7c00, 0x1802b4c80,
   0x1803d2b50, 0x1807efe30 and 0x1807f8db0 also move their own scene objects. The eighth, CBaseOrthoVolumeHelper's
   0x180b68040 (`overlay`, `lodhint`), changes the entity: its scale goes into `width` / `height` / `depth` and the
   scales become 1; this was missing (`ortho-volume-scale.ts`).
2. **Build 20261124:** the readers and the scope sites are identical instruction for instruction (call targets and
   RIP displacements masked), each 0x10 lower: vf259 0x1809a4ea0, vf1 0x1809a48c0, SetOrigin 0x1809a23c0,
   SetAngles 0x1809a2510, 0x18085d0d0 and 0x1809a8550. [D]
3. **CPolyEdgeSelectionSet vf57 0x180914750:** read. It is the same shape as the vertex and face sets: per mesh,
   CUndoManager_MarkElement (0x18086dcb0 / 0x18086dd10), then `node+0xe0->vf0(2, flags)`. [D]
4. **The callers of CMapMesh::vf1:** it sits only in the listener vtable 0x18176f310 (slot 1, the pointer at
   0x18176f318). A scan of every function for loads of the listener pointer polymesh+0x3538 finds two:
   - vf10 0x1808e2c30 calls `[rax + 8]` (vf1) last;
   - 0x1808eaac0 calls `[rax + 0x10]` (vf2).

   The early-out at the top of vf1 calls vf 0x158 = HasContent (DOCUMENT.md: a mesh with vertices and faces). When the
   mesh is empty, vf1 runs the render refresh vf 0x760(1) if op+0xa8 > 0 (getter 0x1806abd80) and returns with no
   texture pass. An empty port mesh has no faces to pass over, so it behaves the same. [D]

### 8. The op-end texture pass [D]

**vf259 0x1809a4eb0(op, mode, mask)** returns keep:
```
mode 2: mask & 4
mode 1: mask & 0x40 ? true : mask & 0x10 ? mask & 2 : mask & 1
mode 0: op+0xd0 == 0 ? CGizmoHelper::vf0() & 4 : op+0xd0 == 1
```
mode = node+0x3c8 (0x180861950), written by CMapNode::vf0 0x180850af0 from BeginScope. Scopes: CObjectSelectionSet vf57
0x180933760 → BeginScope(1, kind); CPolyVertexSelectionSet vf57 0x18090d8f0 and CPolyFaceSelectionSet vf57 0x18091c600
→ BeginScope(2, flags) on each mesh (after CUndoManager_MarkElement); SetOrigin 0x1809a23d0 (1, mask), SetAngles
0x1809a2520 (1, mask | 0x40), 0x1809a8560 AssignMaterialToFaces (1, mask), 0x18085d0e0 entity children (1, mask),
0x18033dab0 (2, mask; a tool driven by 0x1802916d0 on a float parameter +0x13c).

**op+0xd0** (CPolygonMeshOperation; ctor 0x180c898f0 zeroes it; setter 0x180cdcaa0 = `mov [rcx+0xd0], edx`, called
right after BeginOperation 0x180c96d80; getter 0x180b8e410, a folded `mov eax, [rcx+0xd0]`):
- 1: UpdateBevelParameters (0x1802d1690, 0x18032cdd0), ApplyTransform tool 0x1803b4590, UpdateThickenParameters
  0x1803c0830, BakeSubdivisionForFaces 0x1808bd070, MergeMesh 0x1808e0750 / 0x1809a18b0, CreateFaceLocalFromPoints
  0x180902150 / 0x1809022a0, SetPivotPosition 0x1809a2170, BakeTransform 0x1809a2280, BevelEdges 0x1809aa280,
  ApplyMaterialByHotspot 0x180a67350, MergeOpenEdgesAndMeshes 0x180b1b950, AdaptFacesToDisplacement 0x180cf4480,
  and 0x18153410d (not named);
- 2: UpdateArcParameters 0x180313140 (twice), SetWholeMeshOverrideMaterial 0x1808e7dc0, CombineFaces 0x1809ab690;
- every other op: 0.

**vf1 0x1809a48d0** (keep = vf259(op, mode, listener+8)):
```
if mode == 1:
    faces = every face (0x1802ca760; Ghidra drops its list argument, rdx = &list at 0x1809a499c)
    T = node frame (vf 0xa0)
    keep ? 0x1808c2770(faces, T)                        // refit the parameters
         : 0x1808c1e90(faces, channel 3, T, DefaultTextureScale); 0x1808c7d50; refresh
else:
    faces = op faces with any (keep ? 0x94 : 0x10), none 0x60 (0x180cc6d60) → 0x1808c2770
    for each channel c the mesh has (0x180ccae10):
        faces = any ((keep ? 0 : 0x84) | 0x180cc7ec0(c)), none 0x10 → 0x1808c1e90(faces, c); 0x1808c7d50; refresh
    faces & 0x73 → 0x1808c7d50
faces & 0x7d → 0x1808c8ef0; then the render refresh (vf 0x760) or 0x1809b8c80
```

**0x1808c1e90(mesh, faces, channel, T, defaultScale)**, per channel, per face corner: p = T · position,
`u = (dot(p, U.xyz)/su + U.w)/w`, `v = (dot(p, V.xyz)/sv + V.w)/h`; su / sv: the face's textureScale, the default
when 0 or not finite; w / h: GetMaterialTextureSizes, 1 when ≤ 1; a corner with a non-finite u or v gets (0, 0).

**0x1808c2770(mesh, faces, T)**, per channel, per face: the world corner positions and UVs → corner triangle
0x180d22690 → gradients 0x180d1de50 → record 0x180d212f0 with the texture size (w, h): U = gU/|gU|,
textureScale.x = 1/(|gU|·w), U.w = wrap(frac(u0) − frac(dot(p0, gU)))·w, less w when ≥ w (V alike). Failed gradients:
U = (1, 0, 0, 0), V = (0, 1, 0, 0), scale (1, 1). The UVs are not written. (BevelEdges' capture, MESH.md §4.10,
is the same fit with size (1, 1).) Both functions work in float32: dots sum z + y + x, U.w's d = dot(p0, U)·|gU|
[D 2026-12-23]; the record is checked bit for bit against 0x180d212f0 (`tools/re/meshutils/uv_record_emu.py`,
`face-uv-fit.test.ts`), 0x1808c1e90's formula is ported from the decompile (`faceUVs`).

**Flag writers** (the face flags the pass reads; ported in the same writers) [D]:
- InitializeFaceTextureParameters 0x1808de040 (its own op): every listed face gets 0x180cc7ec0(channel), 0x60 for
  channel 3.
- WrapFaceTextureParameters 0x1808ebe10: the destination faces get 0x60. The weld FUN_1808eb3f0 sets 0x10 on the face
  it moves (anchored) or on both faces (averaged).
- ComputeUVsForFacesFromNeighbors 0x1808c8860 (the edge bevel's UpdateBevelParameters): the destination faces get 0x60.
- AssignMaterialToFaces 0x1808bb5a0 (its own op): every face gets 0x80 when the material index is ≥ 0.
- 0x80 on the new face:
  - SetFaceMaterialIndex 0x1808e6250 (CHammerPolyMesh::BridgeEdges);
  - CopyFaceMaterialIndex 0x180ca7c10, from the ClipFacesByPlane caps and from CreateFaceInEdgeLoop (fill hole). The
    port's clip caps lacked this copy and were left without a material. Fixed: they take the clipped face's material.
- 0x1809bad30 (FinishExtrude, CMapMesh::BridgeEdges, CreateFaceInEdgeLoop, ExtendEdges, 0x180a6d300): the wrap, plus
  0x1808c1e90 and the welds when flags & 1.
- CMapMesh::MergeMesh copies the topology without AddFace. TransformPositions on the merged-in vertices flags the
  faces round them with 4.

**Port gaps.** None: mode 0 runs after every mesh op that edits a node (§6).


## Appendix F: Snap Selected To Grid (hammer.dll 20261112, Ghidra/ReVa, read 2026-12-05)

All addresses are **build 20261112**. [D] = decompiled/disassembled.

### 1. Commands [D]

| command | key | Tools menu label (0x1801d4260) | handler (table 0x18012df80) | undo text |
|---|---|---|---|---|
| HammerEditorSession/SnapToGrid | Ctrl+B | Snap Selected To Grid | Cmd_SnapToGrid 0x1801419a0 | `Snap To Grid` |
| HammerEditorSession/SnapToGridIndividually | Ctrl+Shift+B | Snap Selected To Grid Individually | 0x180141ad0 | `Snap Objects Individually` |

- Both sit in the Tools menu between Untie From Entity and Flip Selection Horizontally.
- Neither command posts a status line on success.
- Both use the same snap context: `CSnapContext(GetGridSize(), angle snap 0x180886290, work plane doc+0xda8, 0)`. With
  no document the grid and the angle are 1. The grid is used whether snapping is on or off.
- A point snaps with 0x1808af860 → CWorkPlane::SnapPointToGrid: it is rounded in the work plane's frame.

### 2. SnapToGrid (Cmd_SnapToGrid 0x1801419a0) [D]

1. Needs a session, a document, its selection manager (doc+0x130) and doc+0x90.
2. Nothing happens when the current mode's set is empty: 0x1808a0120 calls vf27 0x1800ba420 (`count == 0`).
3. `UndoRecordStateWithDesc(history, CSelection, "Snap To Grid")`.
4. The set's vf64 (0x1808a3880, slot 0x200) runs with the snap context:
   - **CObjectSelectionSet vf64 0x180938c80** (Objects, Meshes, Groups, any object mode):
     - n = vf13 0x180935150, the set's first element (null when empty);
     - the nodes (vf14) are marked for undo with their children (0x18086deb0(…, 1));
     - d = SnapPointToGrid(n.origin) − n.origin;
     - `Transform(T(d), lock mask, 0)` through vf58 (slot 0x1d0, 0x1809336d0): every node and its children move by
       d (CMapNode::Transform), and the set's pivot moves with them (vf60, a translation);
     - the lock mask is §2's builder (bits 1 / 2 / 4).
   - **Vertex, edge and face sets:** MESH.md §4.30.

### 3. SnapToGridIndividually (0x180141ad0) [D]

1. Nothing happens without a document, or when the set is empty (vf27).
2. The set's objects come from vf14. The component sets' vf14 (0x1800ba430) returns none, so in Vertices, Edges or
   Faces with a selection the command stops with `0x18089c2e0("No objects selected to snap", 3)`.
3. `UndoRecordStateWithDesc(…, "Snap Objects Individually")`, and the nodes are marked (0x18086deb0(…, 1)).
4. Per node, in set order, 0x1801416e0(session, node):
   - a group (vf 0x118 IsGroup: CMapGroup and its subclasses) does not move: each child (node+0x1f8 count / +0x200
     ids, CMapNode-typed) goes through 0x1801416e0 again, and the group returns offset 0;
   - any other node: d = SnapPointToGrid(node origin +0xa0) − origin, then 0x1809eb780 = `vf25(T(d), lock mask)`
     followed by `vf 0x80(3)` (OnTransformChanged) and vf 0x760(1) (render refresh). The node's children move with
     it.
5. The current set's vf60 (SetPivot(T · pivot)) runs with the **last** node's offset (0 when that node was a group),
   then vf44 refreshes the bounds.

### 4. Texture lock [D]

Both commands pass the lock mask to the transform, but neither opens a scope (no vf57 / BeginScope). The nodes stay
in mode 0. DoTransform's op flags no face, so the op-end pass (Appendix E §8) has no face to touch: the corner UVs and
the face parameters stay as they are, whatever the locks say. In practice the texture moves with the object.

The component snaps (MESH.md §4.30) write positions through polymesh ops. Each op ends in mode 0 with op+0xd0 = 0: the
faces round the moved vertices keep their UVs with component lock on, and get them rewritten from their parameters
with it off.

### 5. Port

- `features/snap-to-grid/snap-to-grid.ts` holds both commands. `snap-grid-commands.ts` registers them from
  `app/register-commands.ts`. The Tools menu items come from the DLL's menu layout.
- **Object moves** go through `editNodesPinned`, so transform pins follow. A mesh keeps the UVs it shows
  (`keepBaseTexcoords`), and no texture pass runs.
- **SnapToGridIndividually** reads each origin as the earlier snaps left it. It then sets the object pivot to the old
  pivot plus the last offset.
- **Component snaps** go through `snap-grid-mesh.ts`, with each op in `onNode`.
- **Selection and pivot afterwards:**
  - vertices: the merge outputs are selected and the pivot is re-derived;
  - edges: the selection follows the merge and the pivot stays where it was;
  - faces: invalid faces leave the selection and the pivot is reset.
- **Tests:** `snap-to-grid.test.ts` and `snap-grid-mesh.test.ts`.
- **Live check:** in the browser editor (own vite port) Ctrl+B and Tools > Snap Selected To Grid (Individually) snap
  objects, vertices, edges and faces, each with one undo record.
- Open items: none.

## Appendix G: Paste placement under the cursor (hammer.dll 20261112, Ghidra/ReVa, read 2026-12-06)

All addresses are **build 20261112**. [D] = decompiled/disassembled.

### 1. Commands [D]

| command | key | handler | undo | placement |
| --- | --- | --- | --- | --- |
| HammerEditorSession/Paste | Ctrl+V | Cmd_Paste_etc 0x180139550 (param 0) → CMapDoc::Paste 0x1808888b0 → 0x18088a790 | `Paste` | under the cursor when clipboard +0x38 is set (§3) |
| HammerEditorSession/PasteSpecial | Ctrl+Shift+V | Cmd_Paste_etc (param 1) → 0x180139c00 (dialog) → CPasteSpecialCommand vf1 0x1801399d0 → CMapDoc::PasteSpecial 0x18088b7b0 | `Paste Special` | under the cursor when "Start at center of original" is off (§4) |

Both first offer the system clipboard text to the property editor (g_pPropertyEditorSystem vf 0xa8: object
properties go to the dockable property widget, "Cannot paste object properties if the dockable property widget is not
visible. (TODO: Fix!)") and then to the active tool (vf 0x120), as before. The Repeat Command (Shift+G) re-runs
CPasteSpecialCommand vf1, so a repeated Paste Special measures the cursor again.

### 2. What Copy keeps (CHammerClipboard::SetData 0x1809f1e10, clipboard at 0x1821e0460) [D]

- +8..+0x34: the third argument of SetData. Copy (0x180139420 → 0x18087e490) passes `doc+0xdcc`, the current work
  plane's to-world 3x4 (rows, translation included). The doc's "bounds" reading of these bytes was wrong.
- +0x38 = 1 on every copy; 0 when the selection mode (0x180089690) is 5 (Faces).
- The clipboard world's bounds come from 0x1809f1be0: the union of the top-level nodes' +0x134 (instances through
  their target), plus the same boxes in the clipboard plane's frame.

### 3. Paste (Cmd_Paste_etc after CMapDoc::Paste) [D]

1. CMapDoc_PasteFromClipboard 0x18088a790: `UndoRecordStateWithDesc("Paste")`, the selection cleared
   (0x1808a2f10), the nodes pasted and selected (0x18088ad30). The state was recorded first, so what follows joins
   the `Paste` record.
2. If clipboard +0x38 and a selection exist:
   - box = the selection set's bounds (0x18089f2b0 → set vf 0x158), centre c (0x18086d700);
   - W = identity when doc+0xd80 is set (current plane == default), else `doc+0xdcc · inverse(clipboard +8)`
     (0x180bfa9b0, 0x180bf88a0), translations included;
   - t = FUN_1801477e0(session, box) (§5);
   - M = T(t) · W · T(−c);
   - 0x18089dfd0(set, M, CGizmoHelper::vf0() | 0x40): set vf57 (BeginScope on each node), vf58 (Transform), vf62
     (EndScope); then 0x18089e1e0 (set vf 0x248). With 0x40 in the scope mask the mode-1 pass keeps the UVs and refits
     the face parameters (Appendix E §8).

### 4. Paste Special [D]

CPasteSpecialCommand (0x50 bytes) copies the dialog settings: +0x10 copies, +0x14 group, +0x18 offset, +0x24 rotation
(dialog X → +0x2c roll, Y → +0x24 pitch, Z → +0x28 yaw: the QAngle order), +0x30 start at centre, +0x34 extra
offset, +0x40 unique names, +0x41, +0x42 use the clipboard plane, +0x43 use the current plane, +0x48 prefix.
The radio buttons (dialog +0xe0 / +0xf0 / +0xe8) give: "Ignore workplanes, preserve alignment" → 0 / 0; "Rotate from
world to current workplane" → +0x42 = 0, +0x43 = 1; "Rotate from clipboard workplane to current workplane" → 1 / 1.

vf1: box = clipboard world bounds (0x1809f1be0), c = its centre; extra = FUN_1801477e0(session, box) − c when
"Start at center of original" is off, else 0. CMapDoc::PasteSpecial(params, clipboard +8, doc+0xdcc, c):
`UndoRecordStateWithDesc("Paste Special")`, the selection cleared, one group made first when grouping (0x1809ec5f0,
0x1808794d0), then for k = 1..copies (offset and angles summed each pass):
M = T(c + extra) · Rcur · T(k·offset) · AngleMatrix(k·rotation) · Wclip⁻¹ · T(−c), where Rcur is doc+0xdcc's
rotation (translation zeroed) with +0x43, else I, and Wclip is the whole clipboard plane (translation included) with
+0x42, else I. Each copy is CMapDoc_PasteFromClipboard(M, group, unique, prefix): per node vf25(M, mask | 0x40)
with no scope (Appendix E §6), so the UVs stay and nothing is refitted.

Grouping: the one group is made before the loop. 0x1809ec5f0 constructs a CMapGroup; FUN_18086a910 only stores the
creating file / line (+0x390 / +0x398), so its transform stays the identity (origin 0, angles 0). AddNodeToWorld
0x1808794d0(doc, group, 0) puts it in the open instance's target, else the world. Each copy's top-level nodes are
parented to it (worker 0x18088ad30, param_6); every pasted node gets an undo new-element record and joins the
selection with op 2 (add, appended). After the loop: UndoMarkNewElement(group+0xc8, 0), then the group joins the
selection with op 2. CObjectSelectionSet vf89 (CanSelect 0x1809369b0) refuses an item only when one of its ancestors
is already selected, and the group goes in last, so the selection ends as every copy's roots in paste order, then
the group. Without grouping the roots go where new nodes go and are selected the same way.

### 5. The target point: FUN_1801477e0(session, out, box) [D]

1. out = FLT_MAX. The view: the first of CMapViewMgr +0x58/+0x60 whose vf 0x18 (view+0x80) is true, else
   mgr+0x30. view+0x80 is written only by **CMapViewMgr::SetActiveView 0x180182270**(mgr, view, on): every view's
   +0x80 = (view == it) ? on : 0 (the red frame, +0xb8), and with `on` the view moves to the front of +0x40/+0x48.
   So +0x40/+0x48 is the views in most-recently-activated order (correcting UI.md, which had "nothing reorders it").
2. The cursor (vf 0x50) must lie in [0, w) × [0, h) of that view (FUN_181422410). Then:
   - 2D (+0x84 < 3): ScreenToWorkplane 0x180170f00 at the cursor, then FUN_180147f90: CSnapContext(GetGridSize,
     0x180886290, doc+0xda8) → CWorkPlane::SnapPointToGrid (no snapping toggle).
   - 3D: HitTestFirst (vf 0x70, flags 0x80 = every node, the pasted copies included; mode 1). A hit whose
     IHitTestable casts to CMapNode (0x181595064) gives n = normalize(hit normal); the 8 corners of
     [−size/2, size/2] (0x180bfb530) are turned by doc+0xdcc's rotation (translation zeroed, 0x180bfde00); depth =
     max(0, maxᵢ −(cᵢ·n)); out = hit + n·depth: the box rests on the surface. No grid snap.
3. Still FLT_MAX (no view, cursor outside, 3D miss): FUN_180147420: the first 2D view of +0x40/+0x48, else its first
   view; its screen centre through ScreenToWorkplane (2D) or vf 0x58 (3D: the camera's unprojection at NDC depth 0,
   the near plane, FUN_1814211f0). Then out = snap(out) + (c − snap(c)) with the same snap context: the box keeps its
   offset from the grid. (With no view at all out stays FLT_MAX.)

### 6. Port

- `features/edit/paste-target.ts`: FUN_1801477e0 (`surfaceTarget`, `snapKeepingOffset`, `pasteTarget`; the cursor
  from a window pointermove listener, as GetCursorPos). The active view is the store's `activeView`
  (`setActiveView` = SetActiveView); `viewMru` in `stores/editor/view-slice.ts` is +0x40/+0x48. With no view at all
  the port keeps the box where it is instead of FLT_MAX.
- `features/edit/paste-place.ts`: the Paste and Paste Special matrices, `planeToWorld` (doc+0xdcc), clipboard / selection
  bounds through `selectionBounds` (+0x134).
- `features/edit/paste-command.ts`: Paste. The paste and the move share one undo record (`edit` and
  `editNodesPinned` with one chain), so transform pins answer the move as for every transform. The paste runs inside
  `flushSceneSync` (the R3F reconciler's flushSync) so the trace sees the copies, as Hammer's does (after a Cut the
  copies are the only thing there). The texture pass: `pasteMoveLocked` (keepBaseTexcoords + objectTexturePass with
  lockMask() | 0x40).
- `features/edit/paste-special.ts`: "Start at center of original" and the three workplane options are now applied
  (before, both settings were ignored). `features/edit/clipboard.ts`: Copy keeps the work plane and +0x38.
- `runPasteSpecial` grouping (2026-12-06): one CMapGroup before the copies (origin 0, where new nodes go), every
  copy's roots under it, the selection = all roots in order, then the group (§4). Before, the port made a group per
  copy, placed at that copy's centre, and selected only the groups.
- Tests: `paste-target.test.ts`, `paste-place.test.ts`, `paste-special.test.ts` (grouping). Live check (2026-12-06, own vite :5373): 3D floor hit
  (centre = hit + 32 for a 64 cube), wall hit, Cut then Paste over the old place (hits the fresh copy), 2D view
  (grid snap), the fallback (2D view centre + grid offset), Paste Special with start-at-centre off, UVs kept,
  Undo / Redo; Paste Special with Group, 3 copies of 2 meshes: one group at 0, six children, selection = six roots +
  group, one undo step.
