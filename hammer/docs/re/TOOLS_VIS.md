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
  choosing one switches the view to render mode 7 [I: the switch]. Overdraw is disabled (needs the shading
  complexity program).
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

## Not ported / open

- "Overdraw" (ToolsShadingComplexity, csgo_tools_shading_complexity.vfx).
- What the view passes besides the mode attributes for modes that read lighting buffers (Diffuse / Specular
  Lighting, complexity): the engine buffers the browser fills are Hammer's unlit-view ones (SHADERS.md §7), so
  those modes show what those buffers hold.
- Static overlays still draw through their own batches in render mode 7.
