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
  Overdraw: `features/materials/shading-complexity.ts` (§ Overdraw below).
- `features/tools-vis/`: the view's attributes in render mode 7 (`materials/view-mode.ts` `ViewMode`, set by Scene), `mesh-streams.ts`
  (a map mesh as CS2 vertex streams: position, face normal, texcoord 0, texcoord 1 from UV2, tangent U with the V
  sign from the face texture axes; test), `components/MeshCs2Parts.tsx` (MeshNode draws these instead of its
  batch in render mode 7; picking and outline keep the pick meshes).
- **The light of a mode** [D 2026-12-25]: render mode 7 has the direct and the indirect lights (hammer 0x180184810, 0x1801773f0; LIGHTS.md §4),
  and client.dll's light binner layer 0x18121d4c0 then drops what the row of g_nToolsVisMode in its table 0x182251c80 does not take. Of CS2's
  list: None (no row), Diffuse and Specular Lighting, Lighting and Reflection Complexity take both, Cubemap Reflections the indirect ones
  (environment maps, probe volumes; no light, so no sky ambient), CSM Cascades the direct ones, the others none. Port:
  `tools-vis/view-lights.ts`, `config/tools-vis-modes.ts` `TOOLS_VIS_LIGHT`; such a mode is a lit view of the ToolsVis programs
  (`materials/lit-programs.ts` `litToolsVis`). A row without direct drops the worklight and the effects' lights too (`binsDirect`): their objects have the same flags 0x41000. A mode with no row takes both (the static row 0x1825f12e0, 0x101); every mode of CS2's list has one. Before, no view in mode 7 filled the lighting buffers: it showed the light of whichever
  view had filled them last.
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
  its view batch, unlit, with the colour texture, until the program links. [browser] Hammer's shader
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
  "ShadingComplexity" (default 0). Combos S_OVERLAY (F_OVERLAY), S_ALPHA_TEST (F_ALPHA_TEST), D_QUAD_OVERDRAW.
- **Render state [D 2026-12-25: the vfx's variables and the raw state blocks of every static combo]**: CullMode F_RENDER_BACKFACES ?
  None : Back; DepthEnable !F_DISABLE_Z_BUFFERING; DepthFunc F_ALPHA_TEST ? Equal : LessEqual; DepthWriteEnable !(F_TRANSLUCENT ||
  F_DISABLE_Z_BUFFERING), and 0 with S_ALPHA_TEST 1; DepthBias -250, SlopeScaleDepthBias -0.5, DepthBiasClamp -0.0005 with
  S_OVERLAY 1 only; StencilEnable 1, StencilFunc NotEqual, StencilRef 1. So opaque surfaces do write depth, and a pixel counts the
  surfaces that passed the test when they were drawn, not all that cover it. Nothing in the view writes the stencil: the one CS2
  shader that does, csgo/solidcolor, has no such mode.
- **Which program**: the material's own ToolsShadingComplexity mode. Most shaders name csgo_tools_shading_complexity.vfx; csgo_foliage,
  cables, sky and spritecard have a program of their own (S_MODE_TOOLS_SHADING_COMPLEXITY 1), and a shader without the mode is not
  drawn (`web/src/data/shader_attributes.json` `toolsShadingComplexity`, from `tools/re/shader_attrs`). csgo_foliage's own has
  blending off and its forward state, so it replaces what is behind it instead of adding; sky's adds, without fog.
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
  (The dump prints the whole part of a literal state value, so -0.0005 and -0.5 show as 0; the raw block has them.)
- **Quad variant**: D_QUAD_OVERDRAW follows the view attribute showQuadOverdraw 0x9c913d36, which no entry of toolscenevismodes.txt
  sets and hammer.dll never names: never drawn in Hammer.
- **Order**: the opaque layer sorts its draws by the addresses of the object's class and data (scenesystem 20261124 0x1800ed4c0 →
  0x18010c950 → 0x1801112a0), so how many hidden surfaces a pixel counts is no property of the map.

Port (2026-12-25, `features/materials/shading-complexity.ts` + test): Overdraw is a mode of the CS2 materials like the others:
each material draws its shader's program with g_vShadingComplexity and the state above; an alpha-tested one behind its depth
prepass, a translucent one in the translucent layer; a decal draws its projection box; the map's sky and particles draw their own
programs' mode (`SkyboxSky.tsx`, `map-particles/hooks/use-layer-looks.ts`). The view draws into the linear target of the post chain
(`map-post/view-post.ts`), so the surfaces add up in linear light and the sum takes the exposure and the curve, as in Hammer
(g_nToolsVisMode is 0 there: BUILD_TONEMAP_MISC.md §2.8).

## Tool scenes (the Particle Editor's preview) [D 2026-12-23]

A tool scene view runs the client's CS2 pipeline (PET_LIGHTING.md §9b), so its "ToolsVis Modes" entry works as in Hammer's map
views. PET's tick (pet 20261124 0x1803e3490 → 0x1803e2a60) puts the entry's attributes on the view; client 20261124 0x181204b40
picks the material mode of the draws:

| view attribute | mode | g_nToolsVisMode |
| --- | --- | --- |
| 0x7014d059 (showShadingComplexity) ≠ 0 | ToolsShadingComplexity | 0 |
| ToolsVisMode 0xc6767b23 ≠ 0 | ToolsVis | the mode |
| neither | ToolsVis | 0 |

Corrected 2026-12-25: the last row said CsgoForward. 0x181204b40 also tests bit 1 of the view flags (0x18120515e), which every tool view has
(PARTICLE_RENDER.md §5.3), so the mode stays ToolsVis with g_nToolsVisMode 0. Read in csgo_glass, csgo_complex, csgo_unlitgeneric and csgo_beachfoam: each branch on
the mode is skipped at 0. Corrected again the same day: the colour is still not the forward program's under a Static or an area light ("Lit views").

## Lit views [D 2026-12-25]

client, scenesystem, materialsystem2 20261124; hammer 20261112. The table per shader and what was compared: I_CLOSED_G32_TOOLSVIS_LIT.md.

Hammer's lit views draw the mode ToolsVis with g_nToolsVisMode 0. Against the CsgoForward mode:

- **Area lights.** The ToolsVis pixel programs evaluate a barn light's luminaire (record +0xcc, LIGHTS.md §2 "Luminaires"); the CsgoForward ones have no such code.
  Every light_omni2 (shape 0..2) and light_rect has one, a light_barn with `luminaire_shape` 1 or 2.
- **Static lights.** hammer 0x180806a60 gives a light with directlight 1 the attribute 0x13f3a172, the gather 0x18019fe30 puts it at +0x206, the writer 0x1801b14b0 in bit 0 of
  +0x108. ToolsVis then gives the light no specular and adds its diffuse to the indirect light (so ambient occlusion applies to it). CsgoForward does not read the bit.
- **Tool scenes.** Their rigs have no such light; an effect's own lights can be one (I_CLOSED_G32_TOOLSVIS_LIT.md), and then its scene draws the ToolsVis programs.
- **Vertex programs.** ToolsVis transforms the tangent by the inverse transpose of the object's matrix, CsgoForward by the matrix: they differ for an unevenly scaled object.
  ToolsVis also scales the UV by the object's size along an axis (`if (g_bTexCoordScaleByModel != 0)`, from the material ints g_nScaleTexCoordU/VByModelScaleAxis), which the CsgoForward
  program lacks; 171 of the csgo materials read set one of the two, on csgo_environment(_blend) most. The port draws the ToolsVis vertex program always, so it has both on every map.
- **View attributes** that 0x181204b40 writes for ToolsVis only: g_bCubemapNormalization = r_csgo_cubemap_normalization (default 1; the shaders' own default is 0) and 0x81482b5e =
  r_csgo_multiscattering (default 1), which 0x181202c70 puts in PerViewConstantBufferCsgo_t +0x24.
- csgo_projected_decals with S_BLOOD_AGING and no g_flDecalAgeTimer (122 shipped materials): the blood is always 1 second old in ToolsVis, time minus the decal's birth in CsgoForward.
- csgo_simple_liquid with S_FOAM and csgo_environment_blend with S_SHARED_COLOR_OVERLAY (the overlay's
  strength follows the second layer's blend of the height map at mip g_flDetailPropMaskBias2; 139 of the 1,040 shipped materials) differ with no light.
- A blended csgo_static_overlay drops an alpha under 0.001 in ToolsVis: nothing to see in any of its blend modes, so the port keeps the CsgoForward program.
- With D_BAKED_LIGHTING_FROM_LIGHTMAP the programs differ too; no Hammer or tool view draws them (I_CLOSED_G34_LIT_RECHECK.md: the lightmap data comes from a compiled world alone).

Port (`materials/lit-programs.ts`): a map with a Static or area light draws the ToolsVis programs with mode 0 folded in; another map draws the ToolsVis vertex program with the
CsgoForward pixel program. The blood decals, the foam and the overlay always take ToolsVis.

**Deprecated materials** (`materials/deprecated.ts`). client 0x181204770, registered at 0x18120a82a through scenesystem vf 0x368, looks at each object with primitives of its own: a material
with the int attribute "Deprecated" (0xa01de040) not 0 sets the object attribute bIsDeprecated (0xb5438c5e) to 1, for the whole object. The programs end in
`mix(rgb, (1, 0, 0), abs(fract(t / 2) * 1.6 - 0.8))`: red, one pulse in two seconds. The view's switch is ToolsVisMode ≤ 1 && HighlightDeprecated (0x3a2b6e77), which only Hammer's map views set.
None of the 23,431 csgo and 578 core materials has the attribute.

**Shaders without a layer** (`config/shader-layers.ts`, `materials/no-layer.ts`). Of the shipped shaders with a vertex and a pixel program 60 have ToolsVis, 12 ToolsUtil alone and 110 neither. Three of the 60 have ToolsUtil as well (tools_grid, tools_wireframe,
visualize_cloth): their translucent objects draw in the moment passes and again in "ToolsUtil Translucent". A layer skips
a material without its mode (materialsystem2 0x18000b8d0, 0x180037400; scenesystem 0x180080d00). error.vfx is the exception: 0x180010122 fills all its modes. "ToolsUtil Opaque" (0x1811dea8b) draws right after
"Opaque" into the same targets, so in the port those are ordinary opaque draws. Of the ones with neither:

- translucent, sky and overlay materials draw nothing;
- opaque and alpha-tested ones draw nothing in colour, but the depth prepass (0x181205430, layers 0x1811d80a0, mode "Depth") takes every opaque object: a shader with a Depth mode (solidcolor, visualize_nav,
  simple_water, the depth-only shaders) leaves its depth, and the clear colour, black, shows there instead of what is behind, the sky too. The others leave nothing.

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

- Cables (C_OP_RenderCables) take the view's mode like the particle models: cables.vfx has S_MODE_TOOLS_VIS and
  S_MODE_TOOLS_SHADING_COMPLEXITY programs of its own (`particle-render/cable-renderer.ts`).

The modes that read the lighting buffers (Diffuse / Specular Lighting) read the map's lights (LIGHTS.md); static overlays follow the
view's mode through `static-overlays/overlay-looks.ts`; a map's particles draw spritecard's ToolsVis program with the view's
g_nToolsVisMode, 3D Fullbright (mode 1) included.
