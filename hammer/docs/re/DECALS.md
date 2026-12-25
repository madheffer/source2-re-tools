# Decals: env_decal (projected decals) and decal / overlay material drops

Sources: hammer.dll 20261112 in Ghidra (ReVa :8081), addresses below given as **20261124** (mapped through
`tools/re/out/update_20261124/map_hammer.json`; names in `tools/re/names/manual_decals.json`); client.dll 20261124;
csgo_projected_decals programs and variable table through thumbsrv (`/shaderinfo`, `/shader`, `--shader-src`).
Tags: [D] read from the binary, [I] inferred, [O] open.

Browser: `web/src/features/decals/` (env_decal), `web/src/features/static-overlays/overlay-drop.ts` and `web/src/features/asset-drop/` (drop),
`web/src/lib/cs2-shader/translate.ts` (`sceneDepth: 'surface'`, dual-source outputs).

## 1. What a decal is in CS2 Hammer [D]

- The Asset Browser's **Decals** tab lists `decal=1` vmats (ASSETBROWSER.md). In base CS2 these are 240
  `csgo_projected_decals.vfx` materials (decal only) and 26 `csgo_decalmodulate.vfx` ones (decal and overlay).
- A projected decal is placed as an **env_decal** entity (FGD: helpers `overlay()` and
  `editormodel("models/editor/axis_helper_thick.vmdl", "nobounds")`; keys material, width / height / depth
  (FGD default 256), sequence, RenderOrder, projectonworld / characters / water). The FGD helper `overlay` is
  **COverlayHelper** (HelperFactory_overlay 0x1807f0480, tier 1), a CBaseOrthoVolumeHelper.
- The view drop (§4) never turns a decal-only material into anything: hammer.dll has no `env_decal` string.

## 2. COverlayHelper [D]

- **vf70 0x1807f0300, local bounds**: `x ∈ [−w·cu, w − w·cu]`, `y ∈ [−h·cv, h − h·cv]`, `z ∈ [−d/2, d/2]`
  (width / height / depth read as floats, default 0; centeru / centerv default 0.5). These are the entity's helper
  bounds (the axis model is `nobounds`).
- **vf2 0x1807f1420, render pass 5**: CreateProjectedDecal (below), then, when `(selected && host vf 0x10 != 3) ||
  host vf 0x20` (the view's IToolRenderableViewHost: vf 0x10 = render mode +0x88 == 0 ? 3 : 0x1b, vf 0x20 =
  +0x88 == 0), i.e. **always in a wireframe view (render mode 0: 3d Wire, 2D Wireframe shading), otherwise while
  selected**, the box: vf70's 8 corners through the entity transform (0x180b67dc0), two quads and four edges
  (0x180b68170), colour 0xff00ff00 (green), render mode 3, width 0. The box is **lines only and never picked**:
  line builders get no pick batch, so the helper's hit test never sees them; the entity picks through its
  editormodel. [D 2026-12-11, corrected; was "view kind != 3 || pick pass" and "the box edges pick it"; see
  [I_CLOSED_G21_BACKUPS.md](I_CLOSED_G21_BACKUPS.md) §2]
- **CreateProjectedDecal 0x1807f0570** builds the decal description (ProjectedDecalDesc_Init 0x1807f0170) and hands
  it to `g_pMeshSystem` vf 0x80, one decal per scene world (map at helper +0xb0; vf10 0x1807f13f0 / 0x1807f0da0 and
  0x1807f0ff0 destroy them through vf 0x88):
  - width / height / depth = the keys, **64 when the key is missing**; RenderOrder (int, 0); sequence (string → index
    via mesh system vf 0x140); colour = `rendercolor` "%f %f %f" / 255 (white without it), alpha 1;
  - transform (3x4): columns `X·w`, `Y·h`, `(X × Y)·d` (X, Y the axes of the entity's vf 0xa0 transform, angles and
    origin only: `scales` do not size a decal [D 2026-12-23, 0x1807f0757; the port applied them]) and the centre
    `E · (w·(0.5 − cu), h·(0.5 − cv), 0)`; the program maps the unit box [−0.5, 0.5]³ through it.
- **vf15 0x1807f12a0, key changed**: `material` / `texture` → MaterialFindOrBlockingLoad; if `width` then reads −1,
  width and height become the material's world mapping size (Material_GetWorldMappingWidth / Height 0x1809eaf20 /
  0x1809eadf0: the material's world mapping width, else texture width × GetDefaultTextureScale (0.125 in CS2), at
  least the fallback size and 1), written with SetKeyValue "%f". centeru / centerv only mark the helper dirty.

## 3. csgo_projected_decals [D]

The engine draws the decal box; the pixel program reads the scene depth under the pixel and decides everything:

- `P` = the depth-buffer position: `vec4(ndc.xy, fma(depth, PerView[0x138], PerView[0x13c]), 1) ·
  g_matProjectionToWorld`, ndc.xy from `fragcoord · PerView[0x150] · 2 − 1` (0x150 = 1 / viewport size);
- box space `((P − T) · axis / |axis|²) + 0.5`, v flipped; **box growth** `g_flDecalBoxGrowth` (material, default 1;
  67 base decals use 2, 20 use 1.5): with growth > 1, `t = sat((|cam − P| / Csgo[0x248] − 256) / 1280)` and the uv
  scales about 0.5 by `growth / mix(1, growth, t)` (up close the texture fills 1/growth of the box), plus a darkening
  `1 − 0.6·t·(1 − smoothstep(...))` near the centre; Csgo +0x248 is 1.0 outside the game (client writer 0x181202c70,
  word 0x92; a view ratio only in game);
- discard outside [0, 1]³; the surface normal from the depth of the four neighbour pixels (the smaller-z pair);
  **cutoff**: `c = (dot(N, normalize(Z)) − bias) · scale` with `g_vCutoffBiasScale = (cos(min(180, a + s)),
  1 / (cos(a) − cos(min(180, a + s))))` (`g_flCutoffAngle` 60, softness 5 by default): the decal draws on surfaces
  facing its +Z within the angle, fading over the softness; discard when c < 0;
- colour `textureGrad(g_tColor, uv)` (U mirrored when vertex flag bit 0), alpha `tint.a · tex.a · min(c, 1)`,
  discard under 1/255; tint = the instance colour (rendercolor); then the normal map, parallax, lighting and fog.
- RenderStates: DepthWriteEnable false, DepthFunc GreaterEqual (the box's own test), stencil ref 2 / mask 2 /
  NotEqual. Blend per F_BLEND_MODE, read from the shader's PixelShaderRenderState program (S_BLEND_MODE 0..3) [D,
  2026-12-23; was from the outputs]; the write mask is RGB in all four. VRF names mode 3's DestBlend (index 12)
  InvBlendFactor; the engine's own table (rendersystemdx11 0x1803f3820) maps 12 to D3D11_BLEND_SRC1_COLOR:
  0 Translucent `(rgb, a)` → SrcAlpha / InvSrcAlpha (206 base decals); 1 Mod2X `(mix(0.5, c, a), 1)` → DstColor /
  SrcColor (23); 2 Emissive `(c·a, mix(1 − a, 1, g_flAdditiveAmount))` → One / SrcAlpha (6); 3 Liquid, dual source
  `(0, c·a + 1 − a)` → dst · source 1 (5). No base decal uses sheets.

### Browser

- The program runs whole (translate.ts) on the **target surfaces clipped to the box** (decal-clip.ts; targets =
  meshes meeting the box, model entities within reach: decal-targets.ts). Each fragment is then the surface the
  engine would rebuild from depth, so the program's depth reads take that surface's depth plane
  (`sceneDepth: 'surface'`: `cs2SurfaceDepth(pixel) = z + Δx·dz/dx + Δy·dz/dy`) and every per-pixel test above stays
  the program's. Draw state: no depth write, LessEqual with polygon offset toward the camera, the blend above
  (decal-material.ts, materials/destination-blend.ts). Mod2X and Liquid are blended **in linear space**, as the engine does in its HDR target
  before the tonemap: before each such decal draws, the (multisampled) canvas is resolved into a single-sample
  RGBA8 target (`blitFramebuffer`, materials/destination-copy.ts, only inside the scissor; WebGL2 has no framebuffer fetch); the decal's program
  reads its pixel, decodes it with the inverse of the view's own encode (unlit: exact sRGB decode; CsgoForward:
  sRGB decode, / k8, the tonemap curve solved as a quadratic, / scalar*k0*2.8), multiplies by `2*src` (Mod2X) or
  source 1 (Liquid), encodes again and writes with blending off, keeping the destination alpha. Checked in
  headless Edge against the linear reference: exact to the byte in both encodes. Limits [browser]: the destination is the
  8-bit display colour, and a pixel the tonemap clipped at its white point decodes to the white point. PerView 0x138/0x13c
  are filled `2, −1` (three's z; Hammer's 1 / (MaxZ − MinZ), −MinZ / (MaxZ − MinZ)) and 0x150 `1 / viewport` [D: the writer
  0x1800e8e40, SHADERS.md §7.6]; Csgo 0x248 = 1 [D].
- Drawn wherever the engine's `renderdecals` is on, through the view's programs (§5); the box: DecalBox.tsx; the
  wireframe overlay's decal layer: DecalWireframes.tsx.
- The stencil test always passes in the editor [D]: no CS2 shader writes bit 2 (every shader's tables:
  only csgo/solidcolor writes, Replace 1; WIRE_OVERLAY.md §3), so the browser draws without it; `sequence` (no CS2 decal material uses
  sheets); `projectonworld / characters / water` (game only).

## 4. Dropping a material on a 3D view [D]

- CMapViewDropTarget::CreateDragObjects 0x180180170: vmat → CreateStaticOverlayFromMaterial 0x1801813c0; vmdl →
  a prop entity; vpcf → `info_particle_system` with `effect_name`; vsmart → a smart prop.
- The material drop 0x180180b60 (face / mesh) refuses materials with `decal` (Material_IsDecal 0x1809eb0d0, hash
  0x39d2c674) or `overlay` (Material_IsOverlay 0x1809eb130, 0xbae2eddf).
- **CreateStaticOverlayFromMaterial**, overlay materials only: the trace under the cursor gives point and normal
  (no hit: DropPointOnWorkPlane 0x1801817b0); the point snaps to the grid in the work plane (CSnapContext +
  0x1808af860); angles = MatrixAngles(Rot(Z′, 90°) · AngleMatrix(VectorAngles(n) − VectorAngles((0,0,1)))) with Z′
  the third column (VectorAngles 0x180bfb7e0, MatrixBuildRotationAboutAxis 0x180c01370); a new CMapStaticOverlay
  (factory defaults 0x1808fbc30: projectionFar **128**, mode 0, backFacingAngle 90) gets one quad
  (0x180902140, "CreateFaceLocalFromPoints") at `(∓w/2, ∓h/2, 16)` local, texcoords (0,1)(1,1)(1,0)(0,0), w × h the
  material's world mapping size; undo "Drag and Drop Object" (0x18017faa0).
- Browser: overlay-drop.ts (the overlay node); the drag itself is features/asset-drop (§6).

## 5. Which views draw decals, Fullbright, the wireframe overlay [D]

hammer.dll 20261112 (Ghidra): CMapView::SetupRenderLayers (20261124 0x180173d60) and the view attribute writer
0x1801773f0, called from it for every view.

- **renderdecals** (view attribute 0xa2fc1ab8 = murmur2("renderdecals")): 0x1801773f0 writes **0 in draw mode 0**
  (3d Wire, and the 2D views' Wireframe shading) together with renderopaque-style flags (rendersky 0x987b4595,
  rendertranslucent 0xf820ab6c from a convar), **1 in every other mode**. So no projected decal is drawn in 3d Wire.
- **Fullbright** (draw mode 1, and the 2D views' Fullbright shading, which run the same world pipeline): 0x1801773f0
  sets view attribute 0xff90c40e = (1,1,1,1) and **ToolsVisMode (0xc6767b23) = 1** when the worklight is off (view
  +0xc5), with the SSAO radius / power scales — the program's TOOLS_VIS_MODE_FULLBRIGHT, as for an unlit map. High
  Contrast (mode 2) takes the same path. SetupRenderLayers also clears GlobalLight (0x4351aa6e) and
  GlobalLightOverride (0x667006ab) for modes < 3 and 5, and sets the string attribute 0xe3bf15cd to "FullBright" /
  "HighContrast": a render-pipeline variant name (pet.dll sets "HeroViewer" there); no CS2 DLL reads it (no constant
  or string anywhere in client / scenesystem / materialsystem2 / engine2), so the CSGO pipeline draws no variant.
- **Wireframe overlay**: `ToggleWireframeOverlay` (PaneContainer, F8; 0x1801ede70) cycles view +0xbc 0 → 1 → 2. In
  every draw mode but 0, a non-zero +0xbc adds four ToolsWireframe layers (attribute "wireframecolor" 0xd8f8986e,
  "shadervar_wireframedepthenable" 0xe75c960c): Wireframe Opaque (white, depth test = (+0xbc == 1)), Wireframe
  Translucent (white, no depth test), **Wireframe Decal** (white, no depth test; object filter bits +0x92 0x8000,
  +0x93 0x10000) and Wireframe Reflective ((0,1,0,1)). 0x1801773f0 also sets 0xc15ca90d = (+0xbc != 0).
- The decal layer draws each decal's engine mesh with its material's ToolsWireframe mode, csgo_tools_wireframe.vfx:
  FillMode wireframe, CullMode back, DepthEnable = shadervar_wireframedepthenable, no depth write, no blend; colour
  = shadervar_wireframeoverridecolor if set, else the instance colour (rendercolor). The mesh is
  CProjectedDecalSceneObjectDesc's (scenesystem 20261124 OnAddedToSceneSystem 0x180076980): the unit box's 8 corners
  and 36 uint16 indices at 0x18066f4d0, wound outward, so the camera-facing faces show with their diagonals.
- Browser: Scene.tsx gives Fullbright views the ToolsVisMode 1 attributes (models and meshes take their CS2
  programs there too, 2D Fullbright included); DecalHelper draws the decal unless the view is a wire view;
  `wireOverlay` on the view state, `features/viewport/commands/wire-overlay-commands.ts` (PaneContainer added to the
  viewport's bind chain after the camera [D] (2026-12-11, 20261112; was [I]): CollectFocusChainTargets 0x18130c5f0
  walks QObject parents from the focus widget, one bind-info per widget, the global hotkeys (manager+0xc0) last; the
  CQHammerMapViewPane (FUN_1801d6b40) registers MapView (view+8) and Camera (view+0x500, FUN_18017a680) and then the
  session's tool proxy (+0x140) through FUN_18130be80, and Cmd_2D_Top_etc 0x1801ecb30 creates that pane with the
  CQHammerPaneContainer as its parent, so PaneContainer follows the pane's three targets and precedes the main
  window's; `features/commands/bind.ts` viewportChain already had that order, comment updated); DecalWireframes.tsx + decal-wire.ts draw the decal layer (instanced,
  the rasterizer's own wireframe fill [D], WIRE_OVERLAY.md §3 "Rasterizer state"). The overlay's Opaque / Translucent / Reflective
  layers (object filter bits, colours, the program's colour path) are docs/re/WIRE_OVERLAY.md and
  features/wire-overlay. The wireframe program's stencil test (StencilFunc 5 NotEqual, ref 1) is ported (wire-programs.ts).

## 6. Dragging assets onto a map view: models, particles, smart props, overlays [D]

hammer.dll 20261112 read in Ghidra; addresses 20261124 (names in `tools/re/names/manual_asset_drop.json`).

- **Events.** CQMapView vf34..vf37 (dragEnter 0x18022ac90, dragMove 0x18022ae50, dragLeave 0x18022b090, drop
  0x18022b120) hand the cursor (x device ratio) to the session's CMapViewDropTarget (+0x17b8). No view-type test.
- **DragEnter 0x18017f770.** Undo history suspended (+0x8c = 1); selection mode saved (+0x160) and, for modes < 3,
  the selection (+0xf0); CreateDragObjects 0x180180170; on success BeginDropDrag 0x1801793f0.
- **CreateDragObjects 0x180180170.** A vmat goes to CreateStaticOverlayFromMaterial (§4; the overlay is put in the
  created list +0xb8 and dragged like the rest). Otherwise one point for all dropped assets: the view's HitTestFirst
  (flags 1), no hit: DropPointOnWorkPlane 0x1801817b0; snapped to the grid in the work plane (CSnapContext). Per asset:
  - **vmdl**: CreateEntity 0x18089a910: origin, angles = DropAnglesFromNormal 0x1809392a0(n, wpX, wpNormal),
    SetClassname(class), key `model`. Class = Model_GetDefaultEntityClass 0x1814aafc0 (`model_primary_associated_entity`,
    else 0x1814ab040: a `model_key` reference named `prop_data` and an `anim` subasset give prop_ragdoll /
    prop_physics / prop_dynamic / prop_static), replaced by `prop_static` when **ForceStaticPropsForModelDrags**
    (settings +0x2c, 0x180847890, default off) is on.
  - **vpcf** (resource loaded): CreateEntity: `effect_name` first, origin, SetClassname("info_particle_system"); no
    angles.
  - **vsmart**: CMapSmartProp (0x1809d3120 / 0x18099cf70), into the world, origin + angles (0x180a1f9d0, the same
    angles), SetSmartPropFilename 0x1809d6490.
  - each joins the world where new nodes go (0x1808794d0) and the created list.
- **DropAnglesFromNormal 0x1809392a0.** Z = n; v = -(work plane X) (+0xdb4), or the work plane normal (+0xe4c) when
  |dot(n, v)| > 0.99; Y = normalize(n x v); X = normalize(Y x n); MatrixAngles. A floor drop with the default work
  plane faces yaw 180.
- **BeginDropDrag 0x1801793f0.** Manipulation-mode slot cleared (CmdCb6 0x1801382a0 with 0), selection mode Objects
  (0x180138f70 with 1), the object tool in Translate (SetActiveTool(g_SelectionModeToToolId[mode], 1)), the list
  selected (0x180890cc0), the gizmo's translate flag +0x27a cleared (0x1806b7060), tool +0x3b5 = 1, then the
  gizmo's external drag begins at the cursor (CGizmo vf19, CBaseGizmoHelper vf12 0x1806b74b0, vf43 0x1806beeb0:
  the centre handle; in 3D its plane is the gizmo frame's Z, the work plane normal, through the pivot).
- **DragMove.** With objects: gizmo vf20, vf13 0x1806b75c0, CTranslateGizmoHelper vf44 0x1806bf3d0, **vf52
  0x1806bf6b0**: with snapping, a vertex the snapper finds (vf 0x20, 0x1800cfcb0, returning > 1) is the position;
  otherwise the view HitTest under the cursor with flags **0x8888** (0x8 tool test off, 0x80 all nodes, 0x800 drop
  hits whose IHitTestable vf3 0x1808553f0 is true = **selected nodes**, i.e. the dragged ones; 0x8000 tool vf 0x58)
  gives the position in a perspective view, snapped through the snapper's vf 0x28 (0x1800cfaf0) in the hit plane;
  without a hit (or in a 2D view) the cursor's point on the drag plane [D] (2026-12-10, 20261112: vf52 0x1806bf6c0
  sets +0x144 = dot(+0x138, translation of helper +0x1a8); CBaseGizmoHelper vf1 0x1806b89d0 stores CGizmo vf9's last
  argument there, the work plane's to-world matrix (TOOLBAR.md §1.5), so the plane is the begin normal through the
  **work plane origin**, not the dragged pivot; the begin vf43 0x1806beec0 had set it through the pivot +0x1e4). The
  point is 0x1806b8e80's: the cursor segment from 0x181420e60 (perspective: camera → camera + dir·FarZ;
  orthographic: near point ∓ dir·FarZ; FarZ = tier0 g_flToolsDefaultFarZ = g_flConfigMaxCoord 16384 × 4 = 65536,
  0x18018ccc2, unless the config has Hammer/GameDefaultFarZ, absent in base CS2's gameinfo.gi), t by 0x180c37c60
  (0 when parallel), t < 0 → 1, and a point farther than the view's far distance from the camera moved to camera +
  0.95·far along the ray; it never fails. Port: `drop-place.ts` `cursorSegment`, `gizmoPlanePoint`; used by
  `drop-session.ts` and `TranslateGizmo.tsx` (the object tool's centre drag, the same vf52). The port had the plane
  through the pivot, returned no point when parallel or behind, and clamped at 0.95·far instead of past far. Cost: a
  few float operations per tick.
  snapped in that plane. Without objects: the material preview 0x180180b60(mode 0): `materials/material-drag.ts`. Alt held sets
  tool +0x3b8 (the CQMapView drag timer 0x18022b510); 0x18039bb00 reads it: every drop tick is Align To Surface mode 1,
  angles = DropAnglesFromNormal(hit normal when +0x3b7 XOR +0x3b8 and a hit, else the work plane normal) (SELECTION.md §8.2a).
- **SnapPointInPlane 0x1808afd20** (via 0x1800cfaf0: the plane distance rounded to 0.01; grid flag = snap flags & 2):
  grid off: the point projected onto the plane. Grid on: in work plane space, the 12 grid lines of the grid cell
  around the point (through the cell's floor / ceil coordinates, each running 1 unit past the cell), cut with the
  plane (|f0 - f1| < 0.001: parallel, its start counts only when on the plane; else t in [0, 1]); the nearest cut
  wins, else the point itself. On a floor this is the nearest grid corner.
- **DragLeave 0x18017fd30.** Drag ended, created nodes deleted (0x18088efb0), selection mode restored, for modes <= 2
  the selection restored, undo resumes.
- **Drop 0x18017faa0.** Gizmo vf21 / vf14 ends the drag; the flag +0x27a back from g_HammerSettings +0x260; the
  material drop 0x180180b60(mode 1) (a vmat only: refuses decal / overlay materials); with objects one undo record
  **"Drag and Drop Object"** (UndoRecordStateWithDesc) and the list stays selected: it was selected at drag start
  (FUN_1801793f0 → FUN_180890cc0 → 0x1808a3060 mode 1: clear, then add the list), and 0x18086e390(history, list, 1)
  only hands each created node and its descendants to the open record (no selection change) [D 2026-12-16].
- Browser: `web/src/features/asset-drop/` (drop-session.ts lifecycle, drop-place.ts angles / snap / vf52,
  drop-nodes.ts the nodes, drop-snap.ts vertex snapping, drop-view.ts the view events); the dragged path is kept by
  `features/assets/drag-asset.ts` (HTML drag data is hidden until the drop); the trace's skip set is
  `ViewCtl.trace(x, y, skip)`. The `anim` test [D] (2026-12-10, 20261112 FUN_1814ab050): g_pAssetSystem vf 0x2e8
  gives the subasset types "model_key" and "anim" (DAT_1816c080c); prop_data = a subasset *reference* (asset vf 0x2a8)
  of type model_key named "prop_data" (V_stricmp_fast); animated = any subasset *definition* (asset vf 0x2a0) of type
  anim, whatever its name ("anim" is one of the 8 subasset types in base CS2's readonly_tools_asset_info.bin). Port:
  thumbsrv `AssetIndex.cs` writes definitions as `def:<type>` keys, `drop-nodes.ts` tests `def:anim` (it used
  `model_has_embedded_animation`, a different key). Checked on the base install 2026-12-10: 948 models define an anim
  subasset, 97 had the old key, 857 change class (e.g. agents/models/*: prop_dynamic / prop_ragdoll). The index is
  rebuilt by `web/scripts/sync-asset-index.mjs` when AssetIndex.cs is newer (no thumbsrv restart); the
  CMapSmartProp element is written with only its base attributes, smartPropFilename and the transform.

## 7. Decals on translucent surfaces [D] (client 20261124; 2026-12-25)

The decal pass 0x1811d7300 runs twice: on the opaque scene's depth before the translucents (0x1811d94f0), and after the water on the depth of the translucent static
objects ("Decals Translucent Depth" 0x1811d1510) with D_MBOIT_PASS2, which weighs the decal by what the moment-based passes let through to it. A translucent surface that is
not static takes none. Nor does an object with a material whose attribute "AcceptsDecals" (0x934b97e4) is false: 0x181204770 gives it the flag 0x200000000, which 0x1811d1510 leaves out
(csgo_effects among the shipped shaders). The first run does not ask for the flag. PARTICLE_RENDER.md §5.3; port `decals/translucent-faces.ts`, `decals/translucent-decal.ts`.
