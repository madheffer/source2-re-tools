# Tools Visualization view mode (render mode 7)

Coordinator pass 2026-12-01. Addresses hammer.dll 20261112 unless noted. [D] decompiled, [I] inferred.

## RE

- **The mode list** [D]: the view menu's "Tools Visualization Mode" submenu (CQHammerPaneContainer, slot
  `OnToolsVisModeSelected( int )`, menu builder 0x1801e9d40) is filled at run time from the game file
  `toolscenevismodes.txt`, read by 0x18144d2d0 with `LoadKV3FromKV1File(…, "GAME", "toolscenevismodes.txt")`
  ("Cannot load toolscenevismodes: %s"). The GPU preview list is `gpupreviewlightingvismodes.txt` (0x18144d0c0).
  In CS2 the file is in game/csgo/pak01: 23 entries, each a name and `toolsVisMode` (plus
  `toolsVisMaxLightingComplexity`, `toolsVisMaxHeightRange`, `toolsVisHeightTint` (set as view attributes that no
  shader variable reads, SHADERS.md §7.5 [D] 2026-12-16), or `showShadingComplexity` for
  "Overdraw"). Values: None (no mode), Diffuse Lighting 2, Specular Lighting 3, Texture Density 6, Albedo 10,
  Reflectivity 11, Roughness 12, AO Diffuse 14, AO Specular 15, Shader ID 16, Cubemap Reflections 17, Normal TS 20,
  Normal 21, Geometric Normal 24, TangentU 22, TangentV 23, Geometric Roughness 30, Material Layers 80, Material
  Layers Height 81, Lighting Complexity 5, Reflection Complexity 8, Overdraw (shading complexity), CSM Cascades 65.
- The value is the materials' `g_nToolsVisMode` attribute (`ToolsVisMode` 0xc6767b23, SHADERS.md §7.5): every
  CS2 material program has the ToolsVis mode (S_MODE_TOOLS_VIS=1) that branches on it.
- **No lightmap-UV mode in CS2**: the baked-light modes 40-49 that read texcoord 1 are in client.dll's table but
  not in CS2's toolscenevismodes.txt, so CS2 Hammer never draws the second UV channel. Its absence from the
  browser's pictures is parity (COLLISION_SUBDIV_UV.md §3).

## Port

- `web/src/config/tools-vis-modes.ts`: the table (copied from the game file) and `toolsVisAttributes`.
- View state: `ViewState.toolsVis` (index); the submenu in `viewport/components/ViewHeader.tsx` lists the modes,
  choosing another entry switches the view to 3D render mode 7 [D], the current entry does nothing [D]
  (`features/tools-vis/tools-vis-select.ts` + test): OnToolsVisModeSelected(int) = moc method 4 of
  CQHammerPaneContainer (moc strings from 0x182273058 "CQHammerPaneContainer": UpdatePaneTypeMenu, Update2DDrawModeMenu,
  UpdateWireframeOverlayMenu, On2DDrawModeSelected, OnToolsVisModeSelected, ...), qt_static_metacall 0x180079ba0
  case 4: `if (k != pane+0x198) { +0x198 = k; Cmd_2D_Top_etc(pane, 0, 3, 7); 0x1801ec110(pane); }`; 0x1801ec110
  hands entry k's attributes (list +0x170, 0x3c0 bytes each, +0x20) to the view (FUN_1801e5c40) only when its
  render mode (+0x88) is 7. The list is the file's members in order, `_root_keyname` skipped (0x18144d450 →
  0x18144abf0). The pane constructor 0x1801e7ff0 sets +0x198 = **1** (Diffuse Lighting), so a view switched to
  "Tools Visualization" by the render menu shows entry 1 until another is chosen; the pane settings
  (0x1801ee2a0 save / 0x1801ee5a0 load) keep it by name. Cost: none (same selector, same per-mode material key).
  Overdraw draws through
  `features/tools-vis/overdraw-material.ts` (§ Overdraw below).
- `features/tools-vis/`: the view's attributes in render mode 7 (`materials/view-mode.ts` `ViewMode`, set by Scene), `mesh-streams.ts`
  (a map mesh as CS2 vertex streams: position, face normal, texcoord 0, texcoord 1 from UV2, tangent U with the V
  sign from the face texture axes; test), `components/MeshCs2Parts.tsx` (MeshNode draws these instead of its
  batch in render mode 7; picking and outline keep the pick meshes).
- `features/materials`: `materialValues` / `cs2Material` / `useCs2Materials` take the view attributes over
  VIEW_ATTRIBUTES (part of the material key). EditorModel and the cordon helper model draw through their CS2
  programs in render mode 7 with the same attributes.
- Fixed on the way: an EditorModel switching from batched to own draws reused the batch's pick-layer meshes, so
  the models vanished (distinct keys now).
- Checked in headless Edge: Albedo, Normal (meshes and character models coloured by world normal) and None.

### New face materials while their program links (fixed 2026-12-02)

Bug: in the lit views (All Lighting …) Shift+T (ApplyMaterial / ApplyMaterialToSelection) left the face
see-through for seconds, sometimes for good as far as the user could tell; switching to Fullbright and back
sometimes "fixed" it. Causes, measured in headless Edge with a timing log in `useCs2Materials`:
- A CS2 material is handed out only once `gl.compileAsync` has linked its program. A material no part of the
  map used yet means a new program: ~3.5 s in headless Edge, much longer on the user's ANGLE/D3D11 (the console
  fills with FXC `X3595 gradient instruction used in a loop` warnings while it compiles). The face was undrawn
  for that whole time.
- `useCs2Materials` was keyed on the whole path list: adding one face material disposed and rebuilt every
  material of the mesh, so the other faces dropped out until they re-linked too.
- Not the cause (checked): the raw CS2 programs are keyed by shader source only, so the program warmed outside
  the frame is the one the HDR tool-scene pass uses; no program is compiled twice.

Fix:
- `useCs2Materials` keeps one entry per path: paths that stay keep their linked materials and show at once,
  only new paths are built, dropped ones are disposed (all of them on a view-mode or context change, and on
  unmount).
- `MeshCs2Parts` reports the parts still loading or linking (`onPending`); `MeshNode` draws those parts through
  its view batch, unlit, with the colour texture, until the program links. [I] browser-only: Hammer's shader
  combos are precompiled, so a new face material shows at once there. A material that fails to build is still
  left undrawn (no stand-in for failures).
- Checked in headless Edge on cs_office_d (All Lighting): two never-used materials on two wall faces show
  textured ~300 ms after the apply and switch to the lit CS2 look once linked; the rest of the mesh stays drawn.
- Not reproduced: a face that never shows. With the batch stand-in a slow or stuck link still shows the face; a
  face that stays see-through now means a build error, logged as `CS2 material <path>: …`.

## Overdraw (ToolsShadingComplexity)

RE (game shaders and client_20261124.dll; [D] unless marked):
- The entry sets `showShadingComplexity`; the shader is csgo_tools_shading_complexity.vfx. Its pixel program is
  `output_0 = _Globals_.g_vShadingComplexity;`, the variable sourced from the engine attribute
  "ShadingComplexity" (default 0). Render state: DepthWriteEnable 0, DepthBias -250, DepthBiasClamp -0.0005,
  SlopeScaleDepthBias -0.5, StencilEnable 1, StencilFunc 5, StencilRef 1. Combos S_OVERLAY, S_ALPHA_TEST,
  D_QUAD_OVERDRAW. The vfx does not expose a blend state.
- client: the layer name token "ToolsShadingComplexity" is built at 0x180128e90 (MurmurHash2 into
  0x1822526a8); 0x181204b40 picks it for a view and, for the quad-overdraw variant, creates the quad_coverage.vtex
  / quad_coverage_lock.vtex UAVs at half resolution and binds them (attribute hashes 0x9a98be31, 0x38b9e21e);
  materials/dev/visualize_quad_overdraw.vmat and CClearQuadOverdrawVisualizationTextures resolve them;
  convars mat_overdraw and mat_shading_complexity.
- **Colour [D 2026-12-10, port changed]** (materialsystem2_20261124 in Ghidra; the attribute is filled there, not
  in client / scenesystem / hammer, which is why the earlier byte scan found nothing): the variable-source name
  table has the record {id 0xe, "ShadingComplexity"} at 0x1800fab50 (between TextureSheetData 0xd and
  ShaderIDColor 0xf). SetVariableValue 0x18002cb00 case 0xe calls 0x18002c850 and copies its float4 out
  (0x18002dcd3); its caller 0x18002eb70 writes it straight into the constant buffer (no gamma conversion on that
  path). 0x18002c850: when the bool convar `mat_shading_complexity` (ref 0x180163498, default 0, 0x180001e20) is
  off it returns (`mat_overdraw_color`.xyz, 1.0); `mat_overdraw_color` (ref 0x1801634a8, Vector, 0x1800021e0)
  defaults to **(0.075, 0.15, 0.3)** (0x180130c5c / 0x180130c68 / 0x180130c74). When on, it needs -shaderstats
  (the change callback 0x18002a740 logs "Must run with -shaderstats to use mat_shading_complexity!" and turns it
  back off) and returns (`mat_shading_complexity_color` default (1, 0.5, 0.25), min(1, registers /
  `mat_shading_complexity_max_register_count` 128) or instructions / `_max_instruction_count` 1024) per material
  for the "MaterialSystem2/ToolsShadingComplexity/TargetRenderMode" mode. Hammer runs without -shaderstats, so the
  first branch applies.
- **Blend [D 2026-12-10, port already matched]**: the earlier "all unset" was the null `Item` lines; the raw words
  ShaderDump prints for the same dump (`--combo S_OVERLAY=0 --states`, both D_QUAD_OVERDRAW programs) are
  BlendEnable word 0xff (one bit per target, all on), SrcBlend 0x44444444 (nibble 4 = SrcAlpha), DestBlend
  0x11111111 (1 = One), BlendOp 0 (Add), write mask 0xffffffff. Checked against tools_wireframe: S_TRANSLUCENT 0 has
  BlendEnable 0 and S_TRANSLUCENT 1 has 0xff with DestBlend 0x55555555 (InvSrcAlpha), as their vfx say. So the layer
  blends src·SrcAlpha + dst·One with alpha 1: additive. Client 0x180128e90 (the layer name token) and 0x181204b40
  (view attributes / combos) set no blend; none is needed.
  (The same dump prints DepthBiasClamp 0 and SlopeScaleDepthBias 0 where the note above has -0.0005 / -0.5: VRF's
  text for these two values was not checked against the raw state block, so the port keeps -0.5.)

Port: every map mesh part and model part draws one shared material with a constant colour
(SHADING_COMPLEXITY_COLOR = mat_overdraw_color's default (0.075, 0.15, 0.3), [D]), three's AdditiveBlending
(SrcAlpha, One, Add) at opacity 1 [D], depth test on, no depth write, polygon offset factor -0.5 / units -250 (the
vfx's slope-scale and constant bias; the clamp has no WebGL equivalent). No CS2 program is built in this mode. Test: `overdraw-material.test.ts`. Checked in
headless Edge on cs_office_d: covered layers add up (stacked boxes and models brighter than the floor).

## Tool scenes (the Particle Editor's preview) [D 2026-12-23]

A tool scene view runs the client's CS2 pipeline (PET_LIGHTING.md §9b), so its "ToolsVis Modes" entry works as in Hammer's map
views. PET's tick (pet 20261124 0x1803e3490 → 0x1803e2a60) puts the entry's attributes on the view; client 20261124 0x181204b40
picks the material mode of the draws:

| view attribute | mode | g_nToolsVisMode |
| --- | --- | --- |
| 0x7014d059 (showShadingComplexity) ≠ 0 | ToolsShadingComplexity | 0 |
| ToolsVisMode 0xc6767b23 ≠ 0 | ToolsVis | the mode |
| neither | CsgoForward | 0 |

- **Particles** (spritecard.vfx): S_MODE_TOOLS_VIS with the uniform g_nToolsVisMode, the material's blend and depth; with four
  extra texture layers the vertex program is the forward one (its Requires allows 0..3). S_MODE_TOOLS_SHADING_COMPLEXITY:
  g_vShadingComplexity = (mat_overdraw_color, 1), blend SrcAlpha / One, alpha SrcAlpha / InvSrcAlpha, no depth write.
  `particle-render/spritecard-looks.ts`, `render-state.ts`.
- **Ground plane and preview model**: their material's ToolsVis program, csgo_tools_shading_complexity in Overdraw
  (`pet-view-mode.ts`, `PetCs2Part.tsx`). g_bHighlightDeprecated is 0: PET never sets the attribute.
- **Sky**: sky.vfx's ToolsVis mode is its forward program; in Overdraw it adds g_vShadingComplexity over the clear colour.
- **Grid**: tools_wireframe.vfx has the ToolsVis mode (the same program) and neither ToolsShadingComplexity nor ToolsWireframe:
  unchanged in ToolsVis, not drawn in Overdraw, no wire of its own.
- **Post**: PET_LIGHTING.md §10 (modes 1 and ≥ 5: no exposure, no colour correction, additive bloom).
- **Render Wireframe**: which renderer draws in which layer, `wire-overlay/pet-wire-layers.ts`; spritecard's
  S_MODE_TOOLS_WIREFRAME writes the particle colour × (g_vWireframeColor, 1) with FillMode Wireframe, no culling, slope bias
  −0.5, clamp −0.0005.

## Not ported / open

- Overdraw: the stencil state, the D_QUAD_OVERDRAW quad-coverage variant, the -shaderstats branch of the colour
  (the colour and blend are read, above).
- What the view passes besides the mode attributes for modes that read lighting buffers (Diffuse / Specular
  Lighting, complexity): the engine buffers the browser fills are Hammer's unlit-view ones (SHADERS.md §7), so
  those modes show what those buffers hold.
- Static overlays still draw through their own batches in render mode 7.
