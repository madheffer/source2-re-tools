# Decals: env_decal (projected decals) and decal / overlay material drops

Sources: hammer.dll 20261112 in Ghidra (ReVa :8081), addresses below given as **20261124** (mapped through
`tools/re/out/update_20261124/map_hammer.json`; names in `tools/re/names/manual_decals.json`); client.dll 20261124;
csgo_projected_decals programs and variable table through thumbsrv (`/shaderinfo`, `/shader`, `--shader-src`).
Tags: [D] read from the binary, [I] inferred, [O] open.

Browser: `web/src/features/decals/` (env_decal), `web/src/features/static-overlays/overlay-drop*.ts` (drop),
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
- **vf2 0x1807f1420, render pass 5**: CreateProjectedDecal (below), then, when `(selected && view kind != 3) ||
  pick pass`, the box: vf70's 8 corners through the entity transform (0x180b67dc0), two quads and four edges
  (0x180b68170), colour 0xff00ff00 (green), render mode 3. So a selected decal shows its box in the 2D views, and the
  box edges are what picks it (radius 1, SELECTION.md).
- **CreateProjectedDecal 0x1807f0570** builds the decal description (ProjectedDecalDesc_Init 0x1807f0170) and hands
  it to `g_pMeshSystem` vf 0x80, one decal per scene world (map at helper +0xb0; vf10 0x1807f13f0 / 0x1807f0da0 and
  0x1807f0ff0 destroy them through vf 0x88):
  - width / height / depth = the keys, **64 when the key is missing**; RenderOrder (int, 0); sequence (string → index
    via mesh system vf 0x140); colour = `rendercolor` "%f %f %f" / 255 (white without it), alpha 1;
  - transform (3x4): columns `X·w`, `Y·h`, `(X × Y)·d` (X, Y the entity transform's axes) and the centre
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
  NotEqual. Blend per F_BLEND_MODE, from the combos' outputs [I: VRF cannot read those combos' blend state]:
  0 Translucent `(rgb, a)` → SrcAlpha / InvSrcAlpha (206 base decals); 1 Mod2X `(mix(0.5, c, a), 1)` → DstColor /
  SrcColor (23); 2 Emissive `(c·a, mix(1 − a, 1, g_flAdditiveAmount))` → One / SrcAlpha (6); 3 Liquid, dual source
  `(0, c·a + 1 − a)` → dst · source 1 (5). No base decal uses sheets.

### Browser

- The program runs whole (translate.ts) on the **target surfaces clipped to the box** (decal-clip.ts; targets =
  meshes meeting the box, model entities within reach: decal-targets.ts). Each fragment is then the surface the
  engine would rebuild from depth, so the program's depth reads take that surface's depth plane
  (`sceneDepth: 'surface'`: `cs2SurfaceDepth(pixel) = z + Δx·dz/dx + Δy·dz/dy`) and every per-pixel test above stays
  the program's. Draw state: no depth write, LessEqual with polygon offset toward the camera, the blend above
  (decal-material.ts); Mod2X and Liquid scale the display-encoded colour by `factor^(1/2.2)` [I]. PerView 0x138/0x13c
  are filled `2, −1` (three's z) and 0x150 `1 / viewport` [I from use]; Csgo 0x248 = 1 [D].
- Drawn in every shaded 3D mode through the view's programs (CsgoForward, Tools Visualization; ToolsVisMode 1 in an
  unlit map and in "3d Fullbright" [I]); not in wireframe [O: the "Wireframe Decal" layer]. The box: DecalBox.tsx.
- Not done [O]: the stencil test (no surface in the editor writes bit 2); `sequence` (no CS2 decal material uses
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
- Browser: overlay-drop.ts / overlay-drop-view.ts; the model / particle / smart prop drops are not ported yet [O].
