# Tools Visualization view mode (render mode 7)

Coordinator pass 2026-12-01. Addresses hammer.dll 20261112 unless noted. [D] decompiled, [I] inferred.

## RE

- **The mode list** [D]: the view menu's "Tools Visualization Mode" submenu (CQHammerPaneContainer, slot
  `OnToolsVisModeSelected( int )`, menu builder 0x1801e9d40) is filled at run time from the game file
  `toolscenevismodes.txt`, read by 0x18144d2d0 with `LoadKV3FromKV1File(…, "GAME", "toolscenevismodes.txt")`
  ("Cannot load toolscenevismodes: %s"). The GPU preview list is `gpupreviewlightingvismodes.txt` (0x18144d0c0).
  In CS2 the file is in game/csgo/pak01: 23 entries, each a name and `toolsVisMode` (plus
  `toolsVisMaxLightingComplexity`, `toolsVisMaxHeightRange`, `toolsVisHeightTint`, or `showShadingComplexity` for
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
  choosing one switches the view to render mode 7 [I: the switch]. Overdraw draws through
  `features/tools-vis/overdraw-material.ts` (§ Overdraw below).
- `features/tools-vis/`: `ToolsVisContext` (Scene provides the attributes in render mode 7), `mesh-streams.ts`
  (a map mesh as CS2 vertex streams: position, face normal, texcoord 0, texcoord 1 from UV2, tangent U with the V
  sign from the face texture axes; test), `components/MeshCs2Parts.tsx` (MeshNode draws these instead of its
  batch in render mode 7; picking and outline keep the pick meshes).
- `features/materials`: `materialValues` / `cs2Material` / `useCs2Materials` take the view attributes over
  VIEW_ATTRIBUTES (part of the material key). EditorModel and the cordon helper model draw through their CS2
  programs in render mode 7 with the same attributes.
- Fixed on the way: an EditorModel switching from batched to own draws reused the batch's pick-layer meshes, so
  the models vanished (distinct keys now).
- Checked in headless Edge: Albedo, Normal (meshes and character models coloured by world normal) and None.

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
- Not found: the g_vShadingComplexity value. Neither the attribute hash (0x30ebfb15 for "shadingcomplexity")
  nor the string is set from code in client, scenesystem or hammer (byte scan of all three).

Port: every map mesh part and model part draws one shared material with a constant colour
(SHADING_COMPLEXITY_COLOR, [I] 0.1 / 0.06 / 0.02 per layer), additive blending [I], depth test on, no depth
write, polygon offset factor -0.5 / units -250 (the vfx's slope-scale and constant bias; the clamp has no
WebGL equivalent). No CS2 program is built in this mode. Test: `overdraw-material.test.ts`. Checked in
headless Edge on cs_office_d: covered layers add up (stacked boxes and models brighter than the floor).

## Not ported / open

- Overdraw: the colour value and blend (above), the stencil state, the D_QUAD_OVERDRAW quad-coverage
  variant.
- What the view passes besides the mode attributes for modes that read lighting buffers (Diffuse / Specular
  Lighting, complexity): the engine buffers the browser fills are Hammer's unlit-view ones (SHADERS.md §7), so
  those modes show what those buffers hold.
- Static overlays still draw through their own batches in render mode 7.
