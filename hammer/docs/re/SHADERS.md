# CS2 material shaders in the browser (whole-program translation)

Sources: CS2's compiled shaders in `game/csgo/shaders_vulkan_dir.vpk` (`*_vulkan_*_features.vcs` + `_vs` /
`_ps`), decompiled with VRF 20.1 (`ShaderSpirvReflection.ReflectSpirv`, SPIRV-Cross GLSL backend) by
`tools/thumbsrv --shader-src` (ShaderDump.cs), and the SPIR-V itself. Tags as in the other files: [D] read
from the binaries, [I] inferred, [O] open.

## 1. Approach

The editor draws a model material with CS2's own vertex and pixel programs, translated **whole** to GLSL ES
3.00 by `web/src/lib/cs2-shader/` (translate.ts): every statement runs, the lighting and the engine's per-view
work included. Only the bindings change. ZE Browser's generator (`D:\ze browser\tools\cs2mat`) cut out the
material half and handed it to three's lighting; that is not done here.

- `thumbsrv /shaderinfo?name=` (combo arrays, the .vfx combo / rule lines, the variable table) and
  `/shader?name=&combo=[&vcombo=]` (the programs of one combo: GLSL + SPIR-V base64) serve the programs;
  `/material?path=` serves every parameter of a material (ShaderService.cs, MaterialData.cs). The vite dev
  server proxies the three.

## 2. Buffer layouts [D]

- VRF names unnamed struct types `_<SPIR-V id>` and members `_m<index>`. The compiler **strips members a
  program does not read and renumbers the rest**, in top-level buffers and in nested record structs alike
  (csgo_complex PS s5120: the envmap record `_1753` skips one member between `_m5` and `_m6`). So `_m3` of
  PerViewConstantBuffer_t is a different value per program.
- The SPIR-V keeps each member's `Offset`, `RowMajor` and the arrays' `ArrayStride` decorations
  (spirv-layout.ts). The GLSL text loses RowMajor: the `mat4x3` members of the envmap / probe / light records
  are row-major (48 bytes), `mat4` members of the barn light record and PerViewConstantBufferCsgo_t too.
- Every engine buffer seen is std140 at those offsets; std140.ts inserts float / vec4 pad members so the
  WebGL2 block's std140 layout lands each member on its SPIR-V offset, and pads a record's tail to its array
  stride. One byte image per engine buffer then serves every program.
- `_Globals_` (the material's constants) is **not** std140: csgo_complex VS has `g_vTexCoordXform0` (vec4) at
  offset 156. It becomes plain uniforms by member name (they are named).
- Sizes in csgo_complex PS s5120 d2: PerViewLightingConstantBufferGpu_t 31,952 bytes (envmap records
  128 × 144, probe-volume refs 128 × 96), PerViewLightProbeVolumeConstantBuffer_t 57,600 (400 × 144),
  FireConstantBufferCsgo_t 5,776, PerViewConstantBufferCsgo_t 576, PerViewConstantBuffer_t 432 (PS) / 400 (VS).
  All fit WebGL2's MAX_UNIFORM_BLOCK_SIZE 65,536 (ANGLE D3D11).
- Storage buffers (`g_BarnLights` 480-byte records, `g_CullBits` uint words, `g_instanceBuffer` 32-byte
  records, `g_transformBuffer` mat3x4) become fixed-size uniform blocks (buffers.ts STORAGE_COUNTS; more than 136 barn lights: three blocks, LIGHTS.md §1).
- Instance record (VS) [D]: `_m0` RGBA8 colour (decoded sRGB -> linear per channel in the VS: the entity's
  rendercolor, alpha = renderamt), `_m1` transform index, `_m5` flags (bits 16-19: 1 = skinned by
  vBlendIndices), `_m7` an alpha scale. **`_m7` is the LOD cross-fade factor** [D, scenesystem 20261124, 2026-12-23]: the
  record writer 0x18007eb00 copies it from the draw primitive's +0x54 (its colour from +0x50, `_m6` = the object's
  +0x90); GeneratePrimitives 0x180078170 fills +0x54 from its context's +0x3c, or 1.0 for a mesh part with flag bit 11;
  the gather loop 0x1800f3e28 sets the context's +0x3c to 1.0 (0x1800f4181) and only while an object fades between two LODs
  (0x1804aff30 gives both LODs and the fraction, the object not fading out itself) draws the second LOD with −f
  (0x1800f432c) and the first with +f (0x1800f433d). The viewport writes 1.
- **LOD selection** [D 2026-12-24, scenesystem 20261124, hammer 20261112; ported 2026-12-24]. The gather 0x1800f3e28 asks per
  scene object and view, for a model with a mesh whose LOD mask (+0x6e) is not 0xff, and draws the meshes with bit 1 << lod:
  - a forced LOD first: the convar sc_force_lod_level (0x180922c80, -1; no config of the game sets it), the view's vf 0x270
    (sbyte +0x5734: the ctor 0x18011d2fb writes -1; the setter vf 0x268 is not called on a map view, see "The view's forced LOD"
    below), then the object's extra data +0x44b;
  - else by size. Centre = the middle of the scene object's own world box ("The scene object's box" below). **Radius = 0.5 x the largest axis scale of its transform**
    (0x180499ed0), so the size is that of a one-unit object there, never the model's own bounds. px = view +0xc8c (the
    viewport's width in device pixels) x 0x18004c390 x view +0x3738 (1.0; sc_screen_size_lod_scale_override -1). 0x18004c390:
    orthographic clamp01(2r / width in units), perspective clamp01(r K rsqrtss(d^2)), 1 when r^2 > d^2, K = 1 / tan(horizontal
    fov / 2). 0x1804afed0: d = 50 / px (0 for px <= 0); from the last LOD down to 1 the first with 0 < its switch distance
    (m_lodGroupSwitchDistances, CModel +0xc0) < d, else 0. So in perspective LOD k starts at distance[k] x width x K x scale / 100
    units, in a 2D view at distance[k] x width x scale / 50 units of view width.
  - No cross-fade in Hammer: 0x1804aff30 runs only when the view's +0x5735 is set; RenderView 0x180184810 sets it to gameinfo
    OpaqueFade && DitheredLOD, and no gameinfo of CS2 has DitheredLOD. `_m7` stays 1.
  - Shadow views take the map view's LOD: the view context (0x1800f4d01) holds the root of the parent chain (+0x5740) for a view
    with flag 0x20, and the LOD code reads that.
  - **Entities**: CModelHelper vf15 0x1807eb300 sets the instance's forced LOD (+0x3f4, 0x1814397a0) from the key `lodlevel`:
    min(value, the model's last LOD 0x1810a9bd0: the highest bit of the largest m_refLODGroupMasks entry, -1 when all are 0xff);
    0x181430420 passes 0..7 on to +0x44b. In csgo.fgd only prop_static has the key, default "0", and Hammer stores FGD
    defaults: **a prop_static draws LOD 0 at any distance** unless its LOD Level says Auto (-1) or another. prop_dynamic,
    prop_physics, editor models and smart prop parts without a `lodLevel` choose by size.
  - **The scene object's box** [D]. 0x180800280, on every new transform: the union of the render mesh boxes (scene object record
    +0x20, else +0x18) of all LODs in the mesh-group mask, each turned by the matrix (0x180bfc8d0), with the model's own box
    (0x1810aba70: view box, or hull box when that is zero); no mesh in the mask: the origin. CSceneSystem vf 0xe0 (0x1800d5410)
    rounds it outwards to whole units and keeps it at record +0 / +0x10, which the gather reads. An active deformer: 0x181439010
    reads that rounded box back (vf 0xf0, 0x1800d5750), puts it through the lattice (0x180c1f750) and keeps it rounded again. A model with bones, playing or not: 0x181439cc0 adds every bone's place +-
    its m_boneSphere (0x1810ad510, not scaled) to the box; an animation tick (0x18142f390) only lets it grow, a new transform
    (0x18143c320) or a new object starts it again. Body groups count through the mask. It is **not** the model helper's box (0x1807eeb40,
    0x18142e520: posed-box.ts, ModelPose.cs), which the hit test and the selection use.
  - **A deformed model's box after an edit** [D 2026-12-25]: 0x181439010 has two callers, both where the object is made (0x181437600, 0x181437b00 from
    0x1814379f0), and every edit makes the object again. Move / turn / scale: CMapNode SetOrigin, SetAngles, SetScales and vf106 call the
    helper's vf12 / vf13 / vf14 (0x1807ebc50, 0x1807eb1e0, 0x1807ebd00), which end in vf 0x200 (0x180820220). A deformer edit: its vf256
    (0x180a2f4d0 for Simple) -> 0x180867560 walks its nodes and calls vf87 (0x180850940) on those of deformation mode 2 or 3: the helper's vf20
    (0x1807eb2a0), then vf236 (0x180855ec0), which calls the same vf 0x200. That marks the render cache (0x181420500 -> 0x181447670 flag 1);
    the update 0x181444220 sees the flag, destroys the cached objects (0x181447280) and calls the renderable, so CModelHelper vf2
    (0x1807ed8b0) -> 0x1814379f0 makes a new object with the lattice. 0x18143c320, the new transform without the lattice, is called only for the attached children of an
    animation tick (0x18142def0) and by a virtual of a tool scene's model object (0x181468bb0, table entry 0x181a428c8; the class CParticlesLibHost_ToolScene casts to). The lattice always applies.
  - **`lodlevel` and a new model** [D 2026-12-25]: a changed model key makes the helpers again (CMapEntity vf267 0x180898bc0 -> 0x1808991e0) and every key
    is sent to the new one, so the value is clamped against the new model. Text that is no whole number: 0x18084f120 hands V_StringToInt32 the
    caller's variable as the default and answers "found"; vf15 0x1807eb300 never sets that variable ([rbp+0x98]), so Hammer
    uses what the stack holds. There is no defined value; the port takes 0, as for empty text.
  - **+0x9a & 0x10**, with which 0x180800280 leaves the box alone [D 2026-12-25]: no object of Hammer's has it. Of every byte store, `or` and `bts` at +0x9a,
    and every dword `or` / `bts` at +0x98, in the code of all modules in tools/re/binaries, one sets the bit: client 0x180abf20f, on an object
    the client makes itself in that function (0x180abf1cb). Hammer's own store (0x18142ee54) changes the bits 0x0c only.
  - **Clicks** [D]. CModelHelper's hit test is slot 0 of its IHitTestable table 0x181751e90 = 0x1807ee5c0 -> 0x18143af40: a model with no
    animation controller, own pose or deformer is traced by 0x181446400 on the meshes of LOD bit 0 (0x1814367a0), a forced `lodlevel`
    or not; one with any of them by 0x1814491a0 with the mask 1 << vf 0x20 (the forced LOD, else 0). Never the LOD a view chose.
    Both also trace a mesh in no LOD (an entry of 0, 0x1810ab300), which the gather never draws: `NoLodHits.tsx`, thumbsrv `lod=8`. None of the
    14,062 models of the csgo and core paks has one (every m_refLODGroupMasks read 2026-12-25; csgo_lv, map and workshop paks not).
  - **Outline, wireframe views, F8 overlay** [D]: they draw the LOD the view shows. 0x1800f3b10 (the gather 0x1800f3e28 is its body) runs once per
    **layer** of a view: its third argument is the layer, whose flags +0x480 (all needed) and +0x488 (none) it tests on each scene object
    (jobs 0x18010dea0 / 0x18010df90, queued by 0x1800f4ce0 at 0x1800f58d3 and 0x1800f5b1b). Every layer walks the same visible list of the view
    (context +0x258 / +0x260, made once by 0x1800ef980), and the LOD comes from the object's box and the root view (context
    +8), nothing of the layer: all layers of a view get the same LOD. Hammer's SelectionStencil layers and the F8 layers are
    layers of the map view itself (CMapView::SetupRenderLayers 0x180173d60 through view vf 8, WIRE_OVERLAY.md §1), and a wireframe view (render mode 0)
    goes through the same function.
  - **The view's forced LOD** [D]. Searched in hammer 20261112, toolscenenodes and toolframework2 20261124, inside every function of the exception table: `call` / `jmp
    [reg+0x268]` (25), and `mov reg, [reg+0x268]` followed by `call reg` (17). One passes a lone int to a view: hammer
    0x18145c55c in 0x18145c390, CToolScene's render for the preview widgets (CQToolSceneWidget vf48 0x18144d670; 0x181453e50), with the
    camera's +0xb4 (0x181463b80). The map views are made by 0x180184810 (CSceneSystem vf 0xa8, then SetupRenderLayers), which has no such
    call: they keep -1. The other 41, by what the arguments and the object show:
    - pointer to member at object +0x268 / +0x270, no vtable (13): hammer 0x180867771, 0x1810946c1, 0x1800ebab6, 0x180824f16, 0x1809afc72, 0x180d842d6,
      0x180dc2672; toolscenenodes 0x1801d1971, 0x1801c8eb6, 0x18029fae2; toolframework2 0x18046fae1, 0x1801439f6, 0x180154ca2;
    - vertex buffer call of a render context (slot, buffer, offset, stride) (9): hammer 0x18144055b, 0x1814508d6, 0x1814e196d, 0x18164c0e2, 0x18164c102;
      toolscenenodes 0x1807c52db, 0x18098caf2, 0x18098cb12; toolframework2 0x1805bd84d;
    - map elements, three pointer arguments (6): hammer 0x18085048c, 0x18087d36a, 0x18087d3d9; toolscenenodes 0x1801b199c, 0x180200dea, 0x180200e59;
    - callback field of a context at object +0x100 (4): hammer 0x1813d4cf7, 0x1813db895; toolscenenodes 0x180771097, 0x180777c35;
    - (pointer, n, bool, 0) on a map object (3): hammer 0x180a257d7, 0x180a2589d, 0x180a25ca4;
    - Qt widgets (3): hammer 0x18133aa0f, 0x181341149, 0x18134f43b; a model instance pointer as argument (2): hammer 0x180805a29, toolscenenodes
      0x18024bb89; g_pToolFramework2 (1): hammer 0x1814e9146.
    Not covered: a vtable pointer in rsp / r12 (another encoding), and other dlls.
  - **Clutter (a smart prop's detail parts) draws LOD 0** [D]. The compute shader cull_instanced_meshes chooses no LOD: it adds each kept
    instance only to the first draws of the mesh, as many as the low 4 bits of MeshData +0x94 say. 0x180064dd0 writes that word with one
    nibble per LOD, LOD 0 lowest, and 0x180068380 lays the indirect draws out LOD by LOD, so those are LOD 0's; the switch distances
    (MeshData +0x20) are read by none of the ten combos opened (none, and each of the ten alone). 0x180068380 does set a LOD scale (view +0x3738 / sc_instanced_mesh_lod_bias
    1.25, shadow 1.75), the viewport width and the forced LOD (attribute hashes 0x20913434, 0x6e996b2f, 0xef0ec6db), but neither the Vulkan nor the DX11
    program's variable table (all combos) has an attribute with those hashes. The mesh shader path (scene system +0x821a3) needs gameinfo
    SceneSystem/RenderMeshlets, which CS2 does not have.
  - 0x1800450f0 (the same formula without the "> 0" test) is for aggregates (CAggregateSceneObject: 0x18003d380, 0x18003c5a0, 0x180040750, 0x1800457a0), the merged
    static meshes of a compiled map: no Hammer map object uses it.
  - Port: `lib/vmdl/lod-select.ts` (checked against 0x180499ed0, 0x18004c390 and 0x1804afed0 run under unicorn),
    `features/models/lod-picker.ts`, `entity-lod.ts`, `components/LodLevels.tsx`, `smart-props/wire-levels.ts`; thumbsrv `/model`
    `lodDistances` / `lodMasks` (an older server: LOD 0). The box: thumbsrv `ModelSceneBox.cs` (`sceneBox`),
    `features/models/scene-box.ts`. Hits: LodLevels.tsx `hit`.

## 3. Textures [D]

Every texture is read through bindless arrays indexed by a constant. Material textures are `_Globals_.g_t*`;
engine textures are indices held in engine buffers (csgo_complex PS: PerViewConstantBufferCsgo_t +68 2D array,
+72 cube, +76/+80/+84/+88/+132/+136 2D; PerViewLightingConstantBufferGpu_t +476 cube array (envmaps),
+31936 shadow depth (compare sampler), +31940 3D; probe volume record +76/+108 3D). textures.ts names them by
buffer and byte offset. Some shaders (generic, csgo_eyeball, csgo_black_unlit) bind named textures instead
(`g_tSsao`, `g_tBRDFLookup`, `g_tLPV_Irradiance`, `g_tEnvironmentMap`, ...).

## 4. Combos [D]

- Static combos map 1:1 to features (`StaticCombo( S_X, F_X )`) except S_SHADER_QUALITY and S_MODE_TOOLS_VIS
  (0..1, the engine's). All 19 model shaders' StaticCombo lines are of these two forms.
- csgo_vertexlitgeneric VS: `StaticComboRule( Requires( S_SHADER_QUALITY, S_MODE_TOOLS_VIS ) )`, PS:
  `Requires( S_MODE_TOOLS_VIS, S_SHADER_QUALITY )`: the quality-1 vertex program exists only with the tools
  visualisation combo. With `S_MODE_TOOLS_VIS=1,S_SHADER_QUALITY=1` every model shader has a vertex program.
  Hammer draws unlit maps with S_MODE_TOOLS_VIS=1 (ToolsVis mode, ToolsVisMode 1 = fullbright), §7.5.
- Census (`thumbsrv --material-census`, 23,967 materials): the 19 shaders model materials use come to 353
  static combos; under materials/models/: vertexlitgeneric 1,865, customweapon 1,082, complex 554,
  environment 335, unlitgeneric 264, environment_blend 131, foliage 88, character 63, weapon 41,
  composite_inputs 36, glass 33, generic 23, simple 10, effects 6, static_overlay 6, simple_liquid 4.

## 5. WebGL2 checks (ANGLE D3D11, RTX 4070) [D]

With `S_MODE_TOOLS_VIS=1,S_SHADER_QUALITY=1,D_BAKED_LIGHTING_FROM_PROBE=1`:
- link: csgo_complex, csgo_simple, csgo_foliage, csgo_glass (csgo_complex: 11 blocks, 16 samplers, first link
  7.3 s: FXC, X3595 "gradient instruction in a loop" warnings);
- over MAX_TEXTURE_IMAGE_UNITS 16: csgo_character, csgo_environment, csgo_environment_blend,
  csgo_simple_2way_blend, csgo_vertexlitgeneric (17-18 samplers);
- not yet: csgo_customweapon and csgo_composite_inputs (screen-space programs, `vPositionSs`: a compositing
  pass, not a model draw), csgo_effects and csgo_static_overlay (the vertex program of the same dynamic
  combo does not feed every pixel input), csgo_simple_liquid and csgo_unlitgeneric (no pixel program for the
  probe combo), csgo_weapon (`layout(early_fragment_tests)`: no WebGL2 equivalent; a discard there keeps
  the depth write).

### 5.0 The 16 shader resource registers of a D3D11 stage (2026-12-24)

ANGLE's D3D11 backend declares a std140 block whose only member is an array of 50 or more elements as a structured buffer
(`RecordUniformBlocksWithLargeArrayMember.cpp`, `kMinArraySizeUseStructuredBuffer`). That buffer takes a shader resource register
after the program's samplers, and nothing checks that both fit in 16. `g_BarnLights_1` had 64 elements (136 since the 315-light change, LIGHTS.md §1), so a lit pixel program
with 16 samplers asked for register 16 of 0..15: Edge's GPU process trapped at the first draw (0xC000001D, msedge.dll
159.0.4402.78 +0x3a4c8ad) and every WebGL context of the page was lost. Of 717 program pairs in the cache, 378 could go over.

`sampler-plan.ts` counts such blocks (`structuredBlocks`, `lib/cs2-shader/buffers.ts`); where samplers and blocks together are
over 16, `plainBlocks` gives each block a second member that nothing reads, which keeps it a constant buffer.
Checked on cache_zoo in one queue job, CS2 closed: the build with the fix kept its context, master 4bee292d without it lost it twice.
Cost: ANGLE logs "Uniform block 'g_BarnLights_1_ps' will be slow to compile" for these programs (about 9 in a load of cache_zoo);
how much longer they link is not measured.

With the three light blocks of a map with many lights (`barn-blocks.ts`: 136, 136 and 43 records) two are structured, the third is under
50 elements. Counted over the 857 cached program pairs that translate (24 do not): at most 10 uniform blocks a stage and 14 in both, blocks of at most
65,296 bytes, 7 registers in a vertex stage; `plainBlocks` leaves no structured buffer in any of them. The particle programs do not go through
`sampler-plan.ts`: the 40 cached ones have at most 6 samplers and no structured block. Tests: `sampler-plan.test.ts`.

**The image under a draw** (2026-12-25) [browser]. A draw whose blend the context cannot do reads the image under it through a sampler of its own (`destination-blend.ts` `cs2DecalDst`),
which its material's program gets after the sampler plan. The plan keeps that unit free (`overlay-draw.ts` `blendUnits`, `samplerPlan` `reserved`), so the light blocks stay
constant buffers where they would have taken the last register. Before something is given up (particle shadows, fog cube) the slots the material never reads go (`planLive`, `gaveUp`).
A material constant without a name that the program does not read is left out (`buffers.ts`): it threw, and the moment passes of such a material did not draw.

**More textures than units, in a map view** (2026-12-25, `fit-textures.ts`) [browser]. The plan without arrays comes first and stays, text and all, when it keeps every
engine texture the view binds. Only when it would leave one out (particle shadows, cubemap fog, environment maps) or has no solution are same-shaped material textures read as
layers of one array: same width, height, mip count, block format, colour space, address modes and anisotropy (`blockKey`, `sampler-plan.ts` `packLayers`; point-sampled slots and slots whose address mode the program works
out stay alone). The array holds the stored blocks themselves (`cs2-compressed.ts` `compressedArray`), so a read of a layer has the texels, the mip chain and the derivatives of the
texture alone. Counted outside a browser over the shipped materials, in a view with fog, environment maps, probes and particle shadows:
- csgo_customglove (73): no program before, now every one with all engine textures. csgo_customglove_preview without pattern paint (16): a program each; 2 keep all, the others lose 1 to 3.
- csgo_environment_blend: 87 that lost 1 to 4 engine textures or had no program lose none, 27 lose fewer. The six de_cache blends that dropped the cubemap fog in a view with
  fog alone keep it. csgo_character: 37 heads and uniforms lose one fewer.
- not packed: csgo_weapon (28 souvenir crates; the browser's compiler) and the glove previews with pattern paint (one drew black) (`cs2-view.ts` `packs`).

### 5.1 Added with the smart props (2026-12-22)

- `nInstanceIdx` is `gl_InstanceID`: equal draws go out as one, their transforms and tints in the instance and transform buffers
  (`lib/cs2-shader/translate.ts`, docs/PERFORMANCE.md "Instanced CS2 draws").
- The vfx expression MatrixColorTint2 is ported (`lib/vfx/color-matrix.ts`), as are the pivot and foliage vertex streams.
- An expression's matrix is transposed before it goes into the constant buffer [D 2026-12-23: materialsystem2 20261124 0x18002cb00
  evaluates types 0x11..0x13 with 0x18009ca80 (four slots), then 0x18002d845 -> 0x180082d00 swaps rows and columns, then copies].
  Without it (2026-12-22 to 12-23) every material with a Saturation other than 1 had a green cast. Port: `material-values.ts stored`.
- csgo_water_fancy draws, with its refraction and reflection (§7.10); alpha-tested csgo_environment casters draw in the shadow
  views with their shader's own Depth programs (§7.1).

## 6. What the engine adds

What Hammer's view puts in the engine buffers is §7 and LIGHTS.md; the view's post-processing (tonemap, exposure, gamma) is
BUILD_TONEMAP_MISC.md §2, LIGHTS.md §6 and §7.8 here.

## 7. What the engine puts in the buffers (tracing, 2026-11-29)

Tools: the source2-compiler Ghidra project (ReVa) holds `scenesystem_20261015.dll` and `client_20261015.dll`
analysed; addresses below are those builds unless marked live (the installed client.dll, copied to
`tools/re/binaries/staging/client_live.dll`, and `scenesystem_20261124.dll`). Hashed names are
MurmurHash2, seed 0x31415926 (checked: `CsgoForward` in client 0x1801285e0 hashes with that seed).

### 7.1 Material modes [D]

- The Depth mode differs per shader (tools/re/shader_attrs, `depth` in data/shader_attributes.json; 47 shaders): csgo_complex,
  csgo_simple, csgo_vertexlitgeneric, csgo_lightmappedgeneric, csgo_static_overlay … name `csgo_depth_only.vfx`, csgo_black_unlit
  and simple_water `depth_only.vfx`; csgo_environment, _blend, csgo_foliage, csgo_glass, csgo_character, csgo_weapon,
  csgo_unlitgeneric and the csgo waters have `Depth( S_MODE_DEPTH )`: their own programs with S_MODE_DEPTH 1. The combo's rules
  then drop what the mode does not allow (`Allow1( S_MODE_DEPTH, S_SHADER_QUALITY )`, `Requires( S_STICKERS, S_MODE_DEPTH==0 )`;
  materialsystem2 FUN_1800a59f0, `lib/vfx/combos.ts resolveStatics`, with the rule records
  of the compiled program: a Requires with several conditions keeps its subject when its stored threshold of them hold, 1 for most,
  which the .vfx text does not say). An opaque csgo_environment has no pixel program there
  (depth alone); the alpha-tested one discards by its own g_tColor. The rules can drop S_MODE_DEPTH itself: an Allow (method 3)
  keeps the conditions that hold in the order of its record, up to its threshold, and clears the later ones [D, read again
  2026-12-24: 0x1800a59f0; the mode's S_MODE_DEPTH 1 is an ordinary static value by then, 0x180013cb0]. csgo_character's pixel
  program ends with `Allow1( S_PATCHES, S_MODE_DEPTH )` and `Allow1( S_SUPPORTS_DECALS, S_MODE_DEPTH )`, so with F_PATCHES or
  F_SUPPORTS_DECALS 1 (the player models) its Depth pixel program is the whole forward one, S_MODE_DEPTH 0; its vertex program
  has `Allow1( S_MODE_DEPTH, S_SUPPORTS_DECALS )` and keeps the mode. Of the shaders with `Depth( S_MODE_DEPTH )` only
  visualize_physics (S_TRANSLUCENT first) has the same order against a feature; the others name S_MODE_DEPTH first, or after
  another mode's combo (0 here), or in a Requires.
  That forward program declares the shadow atlas, which is the depth target of a shadow view. D3D11 unbinds a texture that is
  also the depth target (it reads 0) and draws; WebGL2 refuses the draw (INVALID_OPERATION, a feedback loop), so player models
  cast no shadow until 2026-12-24. A shadow view's materials now have a 1 x 1 depth texture in that slot
  (`engine-textures.ts dynamicEngineTexture`): only the colour depends on it (the program's
  discard reads the object's fade and the blue noise), and a shadow view writes none. Sample map, headless Edge, 51 draws a
  redraw of the sun's cascades: 120 of 256 checked draws refused before, 0 now; GPU per redraw median 0.62 → 1.19 ms, p95
  1.01 → 3.32 (~160 redraws each, CPU 91 % busy with other work), CPU 0.90 ms both. Paid only when a shadow view redraws.
  A shader without the mode, or a material with
  DoNotCastShadows (0xe0be7b6e; scenesystem 0x1800d40f0 / 0x1800d5de0), casts nothing.
- csgo_complex's `MODES` block: `CsgoForward(); RayTrace(); Depth("csgo_depth_only.vfx");
  ToolsVis(S_MODE_TOOLS_VIS); ToolsWireframe("csgo_tools_wireframe.vfx");
  ToolsShadingComplexity("csgo_tools_shading_complexity.vfx");`. So `S_MODE_TOOLS_VIS=1` is the
  **ToolsVis mode**. The game's lit draw is the `CsgoForward` mode (S_MODE_TOOLS_VIS=0); a tool view's is ToolsVis with
  g_nToolsVisMode 0 (corrected 2026-12-25, TOOLS_VIS.md "Lit views": what differs, and which of the two the port draws).
  This corrects §4's [I].
- client.dll registers the mode tokens as statics: `CsgoForward` (live 0x1801285e0, hash stored at live
  0x182252690), `ToolsVis` (live 0x180128fb0, hash at 0x1822526c0). The ToolsVis pipeline node
  ("Engine2/RenderingPipeline/ToolsVisModes", 20261015 FUN_181200d80 / live 0x181204b40) returns early
  unless the engine's tools interface (DAT_18279cd50 vf 0xb0 or vf 0xc8) says so; its layer reads view
  attributes 0x7014d059 (showShadingComplexity), 0x9c913d36 (showQuadOverdraw).
- materialsystem2 sets the system combos itself (string table beside `__SET_BY_FEATURE__`):
  `S_TOOLS_ENABLED`, `S_SHADER_QUALITY`, `S_VR`, `S_MOLTEN_VK`, `S_REVERSE_DEPTH_BUFFER`,
  `S_SUPPORTS_CLIP_DISTANCE`, `S_SUBGROUP_WAVE_OPS`, `S_EXECUTION_REORDERING`, `S_SUPPORTS_DX_11_1`,
  `S_GPU_VENDOR_ID`, `S_GPU_DEVICE_ID`. S_SHADER_QUALITY is the video setting `setting.shaderquality`, clamped to 0..1, 1 without
  one [D 2026-12-24, 20261124 0x18002a844]: the user's CS2 setting, for Hammer too; the browser takes 1. A combo
  the program's static rules forbid is changed by the rules themselves (materialsystem2 20261124 0x1800a59f0, `lib/vfx/combos.ts`
  resolveStatics): csgo_vertexlitgeneric's vertex program has Requires( S_SHADER_QUALITY, S_MODE_TOOLS_VIS ), which clears
  S_SHADER_QUALITY outside the ToolsVis mode.

### 7.2 PerViewLightingConstantBufferGpu_t [D] (scenesystem 20261015 FUN_1801af7b0)

The function builds the buffer on its stack (`auStack_17a68`, 0x7de0 bytes per view, 2 views, 3 with
the VR flag at `[param_1+0xf3e8]+0x66`) and uploads it with `param_2` vf 0xf8 (`count, blocks, 0x7de0`).
A member at buffer offset o is Ghidra's stack variable at -(0x17a68 - o). Offsets are the SPIR-V ones of
§2 (csgo_complex PS ToolsVis combo naming in brackets).

| offset | member | value |
|---|---|---|
| 0x00 / 0x10 | [_m0] [_m1] | constants (0.003746, 0.026217, 0.014984, 0.074905), (0.123596, 0.205992, 0, 0) |
| 0x20 / 0x30 | [_m2] [_m3] | shadow atlas texel offsets: (-2u, -u, u, 2u), (-2v, -v, v, 2v), u/v = 1 / the atlas (`[param_1+0xef80]` +0x98 / +0x9c) size, 0 without one |
| 0x40 | (stripped) | 1.0, or 0 when cvar DAT_180923c48 is set |
| 0x50 | (stripped) | RandomFloat(), RandomFloat() per frame |
| 0x58 | (stripped) | 1 / BlueNoise size (view attribute `BlueNoise` = 0x88243422; 256 without one), cvar DAT_1809236c0 / 255 |
| 0x60 | [_m4].xy | cubemap normalisation: (max - 1) / (1 - begin), max - that (lb_cubemap_normalization_max 32, _roughness_begin 0.1) |
| 0x70-0xa0 | [_m5] | sun object (`[param_1+0xebd8]`) attributes 0xe3e2f785, 0xa9844f8b, 0xbf7a0f9a summed (+ a debug flash when cvar DAT_180923c88), then their Rec.709 lumas at 0xa0 (min(a, 0.95 b)). Zero without the object |
| 0xb0-0x120 | [_m6] [_m7] [_m8] | FUN_180050830(view): the AO proxy defaults, §7.4 |
| 0x120 | [_m9] | attribute 0x8310aef1 (16 bytes) = view attribute 0xff90c40e, else 0 (PET_LIGHTING.md §4) |
| 0x130-0x15c | [_m10]-[_m12] | light binning: words per tile `[param_1+0xf398]` (= _m12.z), tile / slice word bases (`*0xf380`, `0xf38c`, `0xf390`, `0xf394`) |
| 0x160 | [_m13] | tile shift and tiles per row (`param_1+0xf374..0xf37c`) |
| 0x170 | [_m14] | depth slice scale 1 / (FUN_1801b5410 / slices), slices - 1 |
| 0x180 | [_m15] | envmap count (FUN_18019c5d0), log2(size) - 3, log2(size) |
| 0x190 | [_m16] | envmap records, 144 bytes, one per bit of the two envmap bitsets `param_1+0xe498` / `+0xe4b0` (FUN_1801b0fb0: THUMBNAIL_LIGHTING.md §4) |
| 0x4990 | [_m17] | light probe volume boxes (≤ 128, `param_1+0xe520`): world-to-box mat4x3, min - 0.1, max + 0.1, 1 / fade edges, the volume's index into PerViewLightProbeVolumeConstantBuffer_t |
| 0x7990 | [_m18] | sun (`[param_1+0xebd0]`): direction +0xa8..0xb0, max(0.04, +0x210); without a sun **(0, 0, -1, 0.04)** |
| 0x79a0 | [_m19] | sun +0xcc..+0xd4, +0x1c4 (colour; w = +0x1c4, 0 unless the light has attribute 0x1776771, [D] 2026-12-16); 0 without one |
| 0x79b0 | [_m20] | 16 bytes from table 0x1805fe770 by the sun's +0x1ea |
| 0x7cc0 | [_m30] | bindless index: shadow atlas depth (`[param_1+0xef80]+0x10`, else default texture 0xb) |
| 0x7cc4 | [_m31] | bindless index: a 3D texture (DAT_180925ba8, else default texture 2) |
| 0x7cc8-0x7cd8 | | `[param_1+0xefa0]` (else default 8), `[param_1+0xef88]` (else default 0xb), `param_1+0xe3a8`, FUN_1801c5cf0(envmaps), probe volume count |

So in a map with no light_environment, no light probe volumes and no envmaps the lighting buffer has no
sun (direction (0,0,-1), zero colour), no probes and no envmaps; what light a model then gets is the
barn lights (g_BarnLights, LIGHTS.md) and the AO proxy defaults at 0xb0-0x120 (§7.4).

### 7.3 Textures and attributes [D unless marked]

- Engine-bound variables are named by attribute strings in the shader (VRF `StringData`): for csgo_character
  `BarnLights`, `CullBits`, `InstanceBuffer`, `TransformBuffer`, `PerViewConstantBuffer_t`,
  `PerViewConstantBufferCsgo_t`, `PerViewLightingConstantBufferGpu_t`,
  `PerViewLightProbeVolumeConstantBuffer_t`, `BakedLightingConstantBuffer_t`, and object attributes the
  game sets on players (`BloodDefaultColor`, `LastDecalTime`, `FrostState`, `RainExposureToSkyWetness`,
  `SpawnInvulnerability`, `HighlightTimePatch0-2`, `WeaponOcclusion*`, `PlayerOcclusion*`, ...). In Hammer
  nothing sets those, so they keep the variable table's defaults [D 2026-12-23: their tokens (e.g. BloodDefaultColor
  0x33d19ae8) occur only in client.dll, in game entity code (0x180358310, 0x18082879c, 0x180c99ddf, 0x180c99f70,
  0x180d43450, 0x180e6d061, 0x180e6de9d); no tool DLL holds a token or a name].
- `BlueNoise` (0x88243422) is a view attribute (read by scenesystem 0x1801afec9 live). client.dll's
  precache table pairs `textures/dev/blue_noise_256.vtex` (0x181d2b608) with the handle 0x1825efa80
  (0x1811ce180..0x1811ce195), and 0x1811ca379..0x1811ca3ac sets that handle as the attribute [D 2026-12-23].

### 7.4 AO proxy defaults: lighting buffer 0xb0-0x114 [D] (scenesystem 20261015 FUN_180050830)

Called from FUN_1801af7b0 with the stack slots for 0xb0 (4 × vec4), 0xf0, 0x100, 0x110. Each value is a
convar (value at handle + 0x58), then replaced by a view attribute when the view has it:

| offset | convar (init fn) | default | view attribute |
|---|---|---|---|
| 0xb0 | r_aoproxy_default_light_position_0 (0x180002d40) | normalize(0.816497, 0, 0.57735), w 0 | 0x88efe6bf |
| 0xc0 | _position_1 (0x180002e20) | normalize(-0.408248, 0.707107, 0.57735) | 0xa27ce389 |
| 0xd0 | _position_2 (0x180002f00) | normalize(-0.408248, -0.707107, 0.57735) | 0x6f6213fd |
| 0xe0 | _position_3 (0x180002fe0) | (0, 0, 1) | 0xd5ecef27 |
| 0xf0 | r_aoproxy_default_light_cone_angles (0x1800030c0) | (0.3, 0.3, 0.3, 1.0) | 0x80b6e6a5 |
| 0x100 | r_aoproxy_default_light_cone_strengths (0x180003180) | (3, 8, 1, 4) | 0x0ae9489c |
| 0x110 | r_aoproxy_default_ambient_strength (0x180003240) | 1.0, max(0.01, ·) | 0x4c9f9d2f |

The positions are normalised (a zero vector stays zero). No Hammer view has these attributes
[D 2026-12-23]: hammer.dll holds none of the tokens, and their one writer, client 0x1801df000 (from AddLayersToView at
0x1811ddef1), runs only while the entity handle 0x1821bb590 is valid (0x1803728d0). A game entity component writes that
handle (0x1801bee85 in 0x1801bec60; cleared at 0x1801e3a48), and a tool has no game entities.

### 7.4.1 AO proxies: only game entities have them, Hammer's views draw none [D 2026-12-25] (20261124; scan of the installed build of 2026-12-17)

400 of the 14,062 shipped models have `ao_proxy_capsule_list` (242) or `ao_proxy_box_list` (159). The lists alone make nothing:

- **Making a proxy** takes three CSceneSystem calls (vtable 0x1805f17c0): vf 0x4f0 = 0x180051ba0 reads a model's two lists, vf 0x4e8 =
  0x180051b70 makes the scene object (desc 0x180675648), vf 0x4f8 = 0x1800524d0 places it by the bones. Inside scenesystem nothing calls
  them: 0x180051ba0 and 0x1800524d0 occur only in the vtable, the desc only in 0x180051b70 and in its registration by name (0x1800e6804).
- **Who calls them**: client.dll's C_BaseModelEntity code (create 0x180957ae1, place 0x180957eb0, read 0x18096b4b0 from the entity
  classes' vtable slots 0x78 and 0x610) and sfm.dll (Source Filmmaker, installed build: 0x180255c00, 0x180255c2f, 0x180255eda).
- **Who does not**: hammer, toolscenenodes, modeldoc_editor, modeldoc_utils, pet, assetpreview, assetbrowser, worldrenderer, meshsystem,
  animationsystem, particles. Read two ways: every use of the SceneSystem_002 global in all installed DLLs that have the interface,
  followed for 500 bytes; and every call through the three offsets in the 20261124 DLLs. The hits at 0x4e8 / 0x4f0 in hammer
  (0x180852e80, 0x180852f50, 0x18082aa8c) and toolscenenodes (0x1801b43a0, 0x1801b4470, 0x180194c2c) are virtual calls with three
  arguments on other objects (the first two pairs on map nodes). The key names and the class name occur in no installed DLL but scenesystem.
- **No game entity in a tool's world**: hammer, pet and assetpreview use Source2Client002 only for vf 0x358-0x370, which make (scene system vf 0x128 / 0x130), fill or delete
  one scene object the tool holds (client 0x180b7f5c0, 0x180b61900, 0x180b7edf0, 0x180b618b0); modeldoc_editor also for vf 0x590 / 0x598, which are
  empty functions. The other game interface they use, Source2ModTools001, is modtools.dll, which has none of the three calls.

So a crate or an agent darkens nothing around it in the map views, in ModelDoc, in the Particle Editor or in a thumbnail; the same model does in the
game. The pass itself still runs (client 0x1811d3e50): it reduces the depth (`materials/dev/downsample_depth.vmat`) and clears the
target DynamicAmbientOcclusion to (1, 1, 1, 1) (0x1811d4465-0x1811d4492). The programs read it as (a + dot(w, ao)) / (a + dot(w, 1)) with
a = the ambient strength (≥ 0.01) and ao a point sample; its depth only picks which texel. Over a white target that is 1 at any depth, so
the constants for +76 and +80 give what Hammer draws, without a sampler.

For the record, the game's proxies: a capsule is a unit sphere's frame with half axes (length / 2 + radius, radius, radius) at its middle; a box is
offset_origin / offset_angles with half its dimensions; the bone (the last transform when the name has no bone) places both, scaled.
Bounds reach r_aoproxy_min_dist 3 half axes for a capsule and r_aoproxy_min_dist_box 1 × the largest half dimension around a box, rounded
out to 4 units; the fade ends at r_aoproxy_cull_dist 12 × the largest side and starts at 0.75 of that. 0x180051380 draws instanced cubes,
at most 20 objects and 106 shapes a draw (constant buffer 0x1fd0 bytes), with `materials/dev/aoproxy_splat.vmat`. Its programs were not read.

### 7.5 What Hammer's 3D view draws [D] (hammer 20261112, ReVa :8081)

- **Unlit maps are drawn fullbright through the ToolsVis mode.** CMapView `0x1801773f0` (called from
  SetupRenderLayers `0x180173d60`) takes, for render mode `+0x88` not in {1, 2, 5, 7, 8} (so the default
  "3d All Lighting", 6), the fullbright path when the General option **"Render unlit maps as fullbright"**
  (`bRenderFullyUnlitAsFullbright`, g_HammerSettings+0x17 = `0x1824c9487`; loader `0x180848e30` gives it
  the default **true**) is set and the document's and its external maps' direct-light worlds (`0x180886560`, `doc+0x6b8`) hold no
  scene light (BUILD_TONEMAP_MISC.md §2.4). With the worklight off (view `+0xc5` == 0) it sets view attributes `0xff90c40e` = (1,1,1,1),
  **`ToolsVisMode` (0xc6767b23) = 1**, `0xce9ccc93` = view `+0xc0` && convar `0x18677ac48`,
  `ToolsVisSSAORadiusScale` (0x399352ff) = settings `0x1824c9578` ×4, `ToolsVisSSAOPowerScale`
  (0xe270fa24) = settings `0x1824c957c` ×4. With the worklight on: `0xff90c40e` = 0 and the lit path.
  `0x18016e5f0` is the same test as a predicate.
- client.dll's mode table (live 0x182251c80, name / value pairs): `TOOLS_VIS_MODE_FULLBRIGHT` **1**,
  DIFFUSE_LIGHTING 2, SPECULAR_LIGHTING 3, TRANSMISSIVE_LIGHTING 4, LIGHTING_COMPLEXITY 5, SHOW_UVS 6,
  REFLECTION_COMPLEXITY 8, ALBEDO 10, REFLECTIVITY 11, ROUGHNESS 12, REFLECTANCE 13, DIFFUSE_AO 14,
  SPECULAR_AO 15, SHADER_ID_COLOR 16, CUBEMAP_REFLECTIONS 17, METALNESS 18, ALBEDO_NAN_INF_NEGATIVE 19,
  NORMAL_TS 20, NORMAL_WS 21, TANGENT_U_WS 22, TANGENT_V_WS 23, GEOMETRIC_NORMAL_WS 24,
  GEOMETRIC_ROUGHNESS 30, CURVATURE 31, BAKED_LIGHT_* 40-49, FLAT_OVERLAY_COLOR 60 (Hammer's asset tag
  view, render mode 8, sets ToolsVisMode 0x3c), CSM_CASCADE 65, CSM_SHADOWS 66, TEXTURE_MIP_USAGE 70,
  MATERIAL_LAYERS 80, _HEIGHT 81, VERTEX_COLOR 82, VERTEX_BLEND 83.
- In the ToolsVis pixel programs `g_nToolsVisMode` is a `_Globals_` member bound by attribute; mode 1
  (csgo_complex PS s5121 d2) writes `albedo * (dot((0.6,0.4,1), sat(N)²) + dot((0.6,0.4,0.2), sat(-N)²)) *
  mix(0.3, 1, sat(dot(N, V))) + 0.05 * pow(sat(dot(V, reflect(-V, N))), 4)`, after every non-zero mode set
  the colour to 0.1 first. So Hammer's default picture of an unlit map is the material's own ToolsVis
  program, `S_MODE_TOOLS_VIS=1`. The port runs that program with the engine's lighting buffers bound
  (`engine-buffers.ts`), so whether a branch before mode 1 reads them changes nothing.
- The same function sets, every frame, `HighlightDeprecated` (0x3a2b6e77) = view `+0xce`,
  `EnvironmentMaps` (0xae401481), `ClearColor` (0x3bd56002) and further unresolved flags.
- [D] 2026-12-16, **how view attributes reach material variables**: a variable binds to the token of its own
  `m_pSourceString` (materialsystem2 0x1800b0310: +0xc8 = MurmurHash2-lowercase(m_pSourceString); the lookup
  0x18002b224 uses it), and csgo_complex's (vulkan and pc vcs alike) are the full names (`g_nToolsVisMode` 0x50e7f81d,
  `g_bHighlightDeprecated` 0x1aafb06b). The CS2 pipeline copies them (client 0x18120508e .. 0x1812053d5, when gameinfo
  Engine2/RenderingPipeline/ToolsVisModes is 1, as in CS2): g_nToolsVisMode = ToolsVisMode (0xc6767b23, default 0);
  g_bHighlightDeprecated = (ToolsVisMode <= 1 and HighlightDeprecated != 0). HighlightDeprecated is
  g_HammerSettings +0x102 "HighlightDeprecated", default 1 (0x180848e30), through view +0xce (ctor 0x18016d3b0). Views
  that do not set it (ModelDoc, PET) get 0. The toolscenevismodes extra keys (0x18144abf0: attributes under
  MurmurHash2-lowercase(key)) bind no variable: g_fToolsVisMaxLightingComplexity / g_fToolsVisMaxHeightRange /
  g_fToolsVisHeightTint (0x740d2c5b / 0x34fef503 / 0xe2362faf) are written by no binary, so they keep 8 / 1 / 0.9.
- **Worklight** (CMapView `0x180176c20`, called from SetupRenderLayers for 3D views): a scenesystem light
  (type 3; g_pSceneSystem vf 0x130 creates it, vf 0xe0 moves it) 128 units behind the camera, aimed along
  the view direction, colour = `hammer_worklight_brightness` (default **1000**) in all channels, range
  `hammer_worklight_range` (default **32000**), cone 60° / 60°, 5.0 at +0x20. Hidden (object flag
  0x1000000000000000) unless view `+0xc5` (Show Worklight, toggled by `0x1801ee0a0`) is set.

### 7.6 PerViewConstantBuffer_t, clip space, engine textures

- **PerViewConstantBuffer_t** [D names and offsets]: scenesystem's view dump (20261015 `FUN_1800c8490`)
  prints `m_viewConstantBufferData.<member>` from the view at +0x8c0 + offset: `g_vInvProjLowerRight2x2`
  0x100, `g_vClipPlane0` 0x110, `g_flToneMapScalarLinear` 0x120, `g_flRealTime` 0x128, `g_flGameTime` 0x12c,
  `g_flViewportMinZ` 0x170, `_MaxZ` 0x174, `g_flNearPlane` 0x178, `g_flFarPlane` 0x17c, `g_vCameraPositionWs`
  0x1a0, `g_vCameraUpDirWs` 0x1b0, `g_vCameraDirWs` 0x1c0, `g_vFogColor` 0x1f0, `g_flNegFogStartOverFogRange`
  0x1fc, `g_flInvFogRange` 0x200, `g_flFogMaxDensity` 0x204, `g_flFogExponent` 0x208. The base 0x8c0 is the
  argument the writer gets [D]. **The writer** is scenesystem 20261124 0x1800e8e40 (called by 0x1800e9750 with view
  +0x8c0) [D, read to its end 2026-12-23]:
  0x100 = the inverse projection's [2][2], [2][3], [3][2], [3][3]; 0x130 = viewport size / target size; 0x138 =
  1 / (MaxZ − MinZ), −MinZ / (MaxZ − MinZ); 0x140 = the viewport's corner; 0x148 = its size; 0x150 = 1 / its size; 0x158 = the
  target's size; 0x160 = 1 / that; 0x1d0 = near · far, far − near, −far (view z of a depth d = x / (y · d + z)); 0x124 =
  1 / 0x120; 0x1cc = 1 / samples, 0x1dc = samples (int); 0x180 and 0x220 =
  minus the camera's position (0x1800e8c90, xyz) with the matrices at 0 and 0x230 made without their translation, or zero with
  whole matrices (byte +0x2a4f or the convar 0x180922d30 set): the programs add 0x180 to the position first, so both give the
  same point and differ in float precision only; the port writes the second form. 0x190 = the view angles in
  radians; 0x1e0 = the size of the composite morph texture atlas (`CMTatlastexture_`, 0x180053cb0), 0x1e8 its index: 0x1800c0954
  takes gameinfo SceneSystem/CMTAtlasWidth (doubled) and Height, but in tools mode (application vf 0xb0, engine2's flag +0xf9)
  2 x 1024 by 2048; 0x110 = the clip plane (view +0x3468, zero from the constructor), w negated; 0x230 = the previous camera's
  world-to-projection (view +0x850, which 0x1800eae80 fills with the same camera when it makes the view; only the shadow pass
  0x1801a5c00 sets another).
  Its caller 0x1800e9750 adds 0x210 = `g_vFrameBufferCopyInvSizeAndUvScale`: 1 / the size of the full-size shared target (scene
  system vf 0x1c0(5, 2), as large as the largest view: 0x1800c3c70, 0x1800e8500) and the view's size (or attribute 0xb9cc4ba) over it;
  and 0x270 = `g_vWireframeColor`, view attribute 0xd8f8986e "wireframecolor", else (1, 1, 1, 1). The port writes them all
  except the texture index 0x1e8 (no texture heap here) [D 2026-12-24]. Of the 448 program pairs the shipped materials' thumbnails use, four vertex
  programs read 0x110 and none 0x190, 0x1e0, 0x210 or 0x230.
  The matrix at 0xc0 is copied as it is, the other three are transposed, so a program reads
  `M * p` there and `p * M` elsewhere. The four matrices before 0x100 are
  `g_matWorldToProjection`, `g_matProjectionToWorld`, `g_matWorldToView`, `g_matViewToProjection` in
  materialsystem2's reflection table order (live 0x103a33), at 0, 0x40, 0x80 and 0xc0 [D: the writer's stores
  param_2[0..7], [8..0xf], [0x10..0x17], [0x18..0x1f]]. The programs read 0x140 as the viewport offset (light tile =
  fragcoord - it), 0x148 for a clamp to size - 1 and 0x160 for screen texture UVs. VS 0x180, added to the world
  position before the projection, is zero.
- **Clip space** [D]: every vertex program ends with `gl_Position.y = -gl_Position.y` (Vulkan's NDC is
  y-down). The browser runs the program unchanged and turns the clip position back after it (WebGL is
  y-up): the same picture. The projection the browser writes is three's (GL clip z −1..1, window depth 0..1). Hammer's
  is 0..1 in both and not reversed [D 2026-12-23: rendersystemdx11 0x18003d047, SKYBOX.md §4 "No reversed depth"], so a surface's
  depth value is the same number, f·(z − n) / (z·(f − n)); a program that turns a depth back into clip space reads the scale and
  bias at 0x138 (Hammer 1, 0; here 2, −1), and 0x100 / 0x1d0 take the depth itself.
- **Well-known textures** [D]: the engine's fallback textures (`[DAT_180897be0] vf
  0x198(index)`: 2, 8 and 0xb in the lighting buffer, §7.2) are scenesystem's `wellknown_*` set created by
  20261015 `FUN_1800c07e0` (`wellknown_grey_1x1`, `_black_1x1`, `_white_1x1`, `_white_array_1x1x1`,
  `_transparent_black_1x1(x1)`, `_grey_1x1x1`, `_one_16bit_1x1`, `_opaque_black_2x2x2`, `_black_cube_1x1`,
  `_black_2x2x2`, `_transparent_black_array_1x1`, `_black_cube_array_1x1x1`, `_white_1x1x1`,
  `_one_array_16bit_1x1x1`, `_depth_d32_white`, `_depth_d32_black`, `_checker_2x2`, `_zero_1x1_uint`). Which
  index is which: §7.9. The browser binds the engine textures the programs declare (`engine-textures.ts`).

### 7.7 The browser runtime (web/src/features/materials/)

- `shader-programs.ts`: /shaderinfo + the combo (lib/vfx/combos.ts: `StaticCombo(S_X, F_X)` from the
  material's features, `S_MODE_TOOLS_VIS=1`, `S_SHADER_QUALITY=1` (§3), dynamic combos 0) + /shader +
  translate.
- `material-values.ts`: each material constant from the variable table (artist value, the shader's or the
  material's expression via lib/vfx/vfx-expr.ts, attribute: `g_nToolsVisMode` 1, `g_bHighlightDeprecated`
  0 for a view without HighlightDeprecated; map views pass `mapViewToolsVis(mode)`, config/tools-vis-modes.ts). Features the compiled material does not list are 0.
- `cs2-textures.ts` + thumbsrv `/texture` (TextureData.cs): every authored mip, raw texels
  (TextureCodec.None), an sRGB view where the variable says `srgb`.
- `engine-buffers.ts`: the byte images (§7.2, §7.4, §7.6 values; instance tint RGBA8 from rendercolor /
  renderamt; transform = the entity's pose).
- `cs2-material.ts`: RawShaderMaterial (GLSL3), blocks bound by hand at binding 12+ with each block's
  driver size (UNIFORM_BLOCK_DATA_SIZE), the Vulkan clip fix above, and the output through the pipeline's post
  step (LIGHTS.md §6: one program for every view; ToolsVis modes 1 and 5 up take no exposure) [D].
- `cs2-geometry.ts` + /model `tan` / `uv1` / `col`: the streams the vertex program declares
  (D_COMPRESSED_NORMALS_AND_TANGENTS=0: the normal and tangent VRF decodes, equal to the D_...=1 vertex program's own
  unpacking within 8e-7 over every packed normal, 2^21 frames, no sign differs [D, 2026-12-23]); a missing stream is zeros.
- EditorModel uses it in render modes Direct / Indirect / All Lighting when the map has no light entity
  (§7.5); otherwise, and for a part whose material cannot be drawn exactly (logged), the colour-texture
  look stays.
- Checked in the browser (cs_office_d sample, lights removed): csgo_vertexlitgeneric
  (chair_office, nuke_office_desk) draws through the ToolsVis program. Refused, logged: csgo_character (17-19
  samplers; `TextureAverageColor` not ported), csgo_weapon (43 samplers), bare_arm (stream
  `flSSSCurvature`). Not compared with a Hammer screenshot yet.

### 7.7.1 Sampler states [D 2026-12-24]

Each static combo stores its samplers' states (the `SamplerState` variables of its index array, `Field2` / `Dest` the sampler):

| sampler | address U, V | filter |
| --- | --- | --- |
| `g_sUserConfig`, `g_sUserConfigAllowGlobalMipBias` | the expressions `g_nTextureAddressModeU` / `V`, the material's ints | 255, MaxAniso −1 |
| `g_sTrilinearWrap` / `g_sTrilinearClamp` | 0 / 2 | 21 |
| `g_sBilinearClamp`, `g_sPointClamp`, `g_sPoint` | 2, 2, 0 | 20, 0, 0 |
| `g_sCookieSampler` | 3, border colour 0 | 20 |
| `g_sAniso`, `g_sAnisoClampV`, `g_sAnisoClampPatchSampler`, `g_sEyeMirrorAniso` | 0,0 / 0,2 / 2,2 / 1,1 | 85, MaxAniso 8 |

- rendersystemdx11 0x1800482a0: address 0 wrap, 1 mirror, 2 clamp, 3 border, 4 mirror once; filter 255 is the convar
  `r_texturefilteringquality` (registered at 0x1800069a0, default 1 = trilinear; 0..5 = 20, 21, 85 with 2, 4, 8, 16). The port
  draws the default; a user's own video setting changes what Hammer draws.
- Port: `lib/cs2-shader/textures.ts` keeps each texture's modes and anisotropy, `materials/texture-address.ts` sets them on a clone
  of the texture. Border and mirror once have no WebGL2 state: `lib/cs2-shader/address.ts` works them out per level in the
  program (the level by the derivatives' isotropic formula). 35 of the 24,009 shipped materials set a mode: 29 clamp or mirror,
  6 take the program text (3 on V: `awning_long`, `dome001_color`; 3 on U: `urban_trees_branches03_animated`; 3 on both:
  `bulb_01_glow_white_100`; 4 on U: the two tropical foliage 03). A material without one keeps its program and texture.
- **A sampler without a stored state** (`DefaultSamplerState`: `sky`'s cube, `csgo_water_fancy`'s waves height and debris, the decals'
  occlusion) [D 2026-12-24]: materialsystem2 fills one default draw state at start-up (0x180032ae0, at 0x180163260). Its 32 sampler descs
  (+0x4c, 12 bytes each) are FUN_180008730(255, 0, 0, 0, 0.0, -1, 1): filter 255 and MaxAniso −1, both the user's setting, wrap on all
  axes, no bias. Each material's state starts as a copy (FUN_18000a250), then every stored variable changes its own field (0x18002e2e0,
  0x180031e90: 0 Filter, 1..3 AddressU / V / W, 4 border colour, 5 bias, 6 / 9 max / min lod, 7 MaxAniso, 8 the global mip bias,
  10 compare); 0xb, the default state, changes none. So those textures, and a state with address modes alone ("AddressU 2, AddressV 2"),
  are read as `g_sUserConfig` reads a material without address modes: trilinear by default, as drawn.
- The BRDF table (+0x44) is read through `g_sBilinearClamp` and the fog cube (+0x48) through `g_sTrilinearClamp` (csgo_character's
  pixel program).
- csgo_weapon's sticker slots read three textures through `g_sPoint` too (glitter normal, effect mask, holo spectrum: 15 reads, whose
  other reads filter): the nearest texel of the nearest level. WebGL2 has one sampler state per texture, so `address.ts` `pointReads`
  works them out in the program with `texelFetch` (the level by the derivatives' isotropic formula).

### 7.9 Engine textures, TextureAverageColor, characters (2026-11-29, third pass)

- **Well-known textures** [D] (scenesystem 20261015): `CSceneSystem` (`SceneSystem_002`, the global the
  lighting fill calls) vf 0x198 = `0x1800c3ab0`, `*out = this[0x19e8 + index * 8]`; FUN_1800c07e0 fills the
  slots: 0 `wellknown_white_1x1` (1,1,1,1), 1 `_black_1x1` (RGBA8 0xff000000 = 0,0,0,1), 2
  `_transparent_black_1x1` (0), 3 `_transparent_black_1x1x1`, 4 `_white_array_1x1x1`, 5 `_checker_2x2`,
  6 `_black_2x2x2` (0), 7 `_black_cube_1x1` (0), 8 `_black_cube_array_1x1x1` (0), 9
  `_transparent_black_array_1x1`, 10 `_opaque_black_2x2x2` (0,0,0,1), 11 `_one_16bit_1x1` (one 16-bit
  channel = value * 65535, FUN_1800bff60: image format 40 = D16 by rendersystemdx11's table 0x18042d470, so depth
  1.0; its reader, the DynamicAmbientOcclusionDepth slot +80, is gathered for red only, [D] 2026-12-16), 12 `_one_array_16bit_1x1x1`, 13 `_white_1x1x1`, 14
  `_zero_1x1_uint`, 16 `_depth_d32_black`, 20 `_grey_1x1` (0xff7f7f7f), 21 `_grey_1x1x1`.
- **PerViewConstantBufferCsgo_t texture slots** [D] (client 20261015 FUN_1811fef80, word index * 4): +64
  BlueNoise, +68 BRDFLookup, +104 LowShaderQualityFallbackCubemap, +112 WetnessDroplets, +116 / +120 /
  +124 / +128 (0x8c245200 / 0xe0c148f2 / 0xa140598b / 0x10a32789): client globals loaded by FUN_1811cba30
  from `textures/dev/blue_noise_256.vtex`, `textures/dev/brdf_lut.vtex` (64x64x3 RGBA16F array),
  `materials/dev/custom_cubemap_001.vtex` (BC6H cube), `materials/dev/water_droplets.vtex`,
  `water_waves.vtex`, `water_flowing.vtex`, `snow_sparkle.vtex`, `rain_ripples.vtex` ([D 2026-12-24] client 20261124 0x181202c70, table 0x1811ce0f0:
  +124 is Frost 0x526af005 `materials/dev/frost.vtex`, +128 rain_ripples, +132 Fire 0x35aca00 `materials/dev/fire.vtex`, +136 the
  attribute InfernoInfluence 0x40573800, else well-known 1). +72 a view cube, else
  well-known 7. +76 / +80 / +84 / +88 the view attributes DynamicAmbientOcclusion / ...Depth /
  SsaoOcclusionFactor / ParticleShadowBuffer, defaults well-known 0 / 11 / 0 / 0 (FUN_1811c9aa0 sets the
  same defaults). **DynamicAmbientOcclusion is the AO proxy pass** [D, 2026-12-23], not an SSAO: AddLayersToView
  0x1811dd410 runs 0x1811d3e50 ("Ambient Occlusion Proxies Downsample Depth", then the proxies' splats) when the view attribute
  0x89b86670 is on, its default being gameinfo `Engine2/RenderingPipeline/AmbientOcclusionProxies` (csgo: 1), r_aoproxy_enable,
  and a view that sets neither 0x09fa9a71 nor 0xbad93cb2; hammer.dll writes none of the three, so its views run it, **but over no
  proxy: Hammer never makes one** (§7.4.1), so the target keeps its clear colour, white, and the browser's constant is right. +92..+100 well-known 2 unless set, +108 well-known 1.
- The browser (features/materials/engine-textures.ts) folds every slot that holds a well-known 1x1 texture
  into its texel (lib/cs2-shader/fold.ts: any filtered or fetched read of a one-texel texture is that texel,
  its size 1), binds the file textures, and binds the shadow atlas to the shadow compare (+31936).
  Records read only inside the envmap / probe-volume loops (0 iterations without them) fold to 0. That
  brings csgo_character's ToolsVis programs from 17-19 samplers to at most 12.
- **TextureAverageColor** [D] (materialsystem2 20261015 expression table 0x1800fa100: name, arg count,
  function): `0x18009bb70` asks RenderDevice003 vf 0x2d8 for the texture's colour, w = 1, and gives 0 for a
  non-texture argument. rendersystemvulkan (live) vf 0x2d8 `0x18008b090` -> `0x180101870` reads a
  per-texture 16-byte value that texture creation copies from the description at +0x3c (`0x1800f523e`).
  [D 2026-12-23, rendersystemdx11 20261124] It is the vtex's stored reflectivity: the vtex loader 0x18006bf90 fills the
  description from the DATA block with 0x18006a7b0, which copies the header's four floats at +4 to +0x3c (0x18006a8f9),
  and passes it to texture creation 0x180067c00 (stored at 0x180068171..0x180068199; read by vf 0x2d8 0x180030750 ->
  0x180074ab0, (1, 1, 1) for a handle that is not loaded). VRF `Texture.Reflectivity`, thumbsrv `reflectivity`.
- **SrgbGammaToLinear** [D] (`0x18009b580` -> `0x180082e60`): x, y, z each clamped to 0..1, then
  c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055)^2.4; w unchanged.
- **Vertex streams by semantic** [D] (the .vfx inputs): csgo_character `flSSSCurvature : TEXCOORD2`
  (Semantic Curvature), `vBlendColorTint : COLOR0` (VertexPaintTintColor; the program skips an all-zero
  tint, so a model without the stream reads zeros). /model exports TEXCOORD2+ as `tcN`.
- Checked in the browser (cs_office_d, lights removed): the CT and T player models (ctm_sas body, legs,
  gasmask, lenses, gloves, bare arms; tm_phoenix) draw through csgo_character's ToolsVis program.
  Weapons (csgo_weapon) still need 36 samplers after folding.

- **Weapons** (csgo_weapon, 43 samplers): the material binds one file to several slots (the five sticker
  slots all take the default sticker, holo spectrum, SFX mask, glitter normal and normal-roughness
  textures). Bindless, that is one texture read through several indices; the browser reads such slots
  through one sampler (lib/cs2-shader/fold.ts aliasTexture; same file, colour space and kind). With the
  engine folds the AK-47 / M4A1-S programs need 11 material + 5 engine = 16 units.
- **Linking**: the weapon pixel program (~11,500 lines) lost the WebGL context twice at its first draw in
  the browser pane (ANGLE D3D11). Materials are now
  linked with three's compileAsync (KHR_parallel_shader_compile) before any part uses them
  (features/materials/hooks/use-cs2-materials.ts); what stalled was measured afterwards, §7.9.1.

#### 7.9.1 The weapon stall (measured 2026-11-29; ANGLE D3D11, RTX 4070, Edge/Chrome)

- In the user's Chrome the CT model and its M4A1-S drew through the CS2 programs with no errors and no
  context loss for about a minute. Then all of Chrome froze (every tab and the window) [D: observed].
- **D3D compile cost** [D: measured; scratchpad tools cdp-hlsl.mjs, fxc-time.mjs]: ANGLE's pre-link HLSL
  was taken from headless Edge (WEBGL_debug_shaders, with linkProgram stubbed). Its link-time
  placeholders were filled with plain TEXCOORD inputs, and it was compiled with fxc 10.0.26100 ps_5_0
  `/O1 /Gis /D ANGLE_ENABLE_LOOP_FLATTEN`. That is the translator's own `#ifdef` for `LOOP [loop]` and
  its `ANGLE_REQUIRES_IEEE_STRICT_COMPILING`; the same X3595 warnings as Chrome's info log appear.
  - csgo_weapon pixel program: 88 s, about 400 MB peak.
  - csgo_character: 12-16 s each.
  - the other model programs: 5-16 s.
  - Without the macro, every program fails with X3511 ("unable to unroll loop") after 5-12 s. ANGLE's
    HLSLCompiler retries without the macros only for X3531, X4014 and X3504.
  - ANGLE's own level is /O2: `Renderer11::compileToExecutable` starts from D3DCOMPILE_OPTIMIZATION_LEVEL2 [D: ANGLE
    source, main, read 2026-12-23]. The times above were taken with /O1.
- **Where it stalls** [D: measured; scratchpad cdp-stall.mjs, headless Edge with its own profile, real
  links]:
  - The links themselves run in parallel off the GPU process's main thread. All 11 programs link with
    no stall: GPU round trips from a second canvas stay at 1-10 ms, and the page's thread shows no gap.
    The weapon link took 133-158 s, alongside the others.
  - The stall comes at the weapon program's **first use, right after its link completes**.
    - In one run the page stopped answering for good.
    - In another the GPU process was lost within 3 s (two `webglcontextlost`; the page's thread was
      blocked only 2.2 s).
  - After the context restore, three relinks everything one program at a time and reaches the weapon
    again: a crash loop.
  - So the freeze is synchronous work in the GPU process at the first draw. That process draws every
    tab and Chrome's own window, so all of Chrome freezes.
- What that work is was not measured further, since the fix below ends it (a matter of ANGLE and the driver, not of Hammer). Candidates:
  - ANGLE D3D11 building a new shader variant at draw time, because the input layout or output signature
    differs from the one assumed at link.
  - The driver's own compile of the 88 s program when the D3D shader object is created or first bound.
- Not a cause [D: code read]: textures and translated programs are cached per file / shader, and three
  shares one program between materials with the same source.
- **Fix (exact): material constants are program constants** (lib/cs2-shader/fold.ts `foldUniform`,
  cs2-material.ts).
  - Each non-array material uniform is written into the program as `const T name = value;`, stored the
    way glUniform* stores it: float32, ints truncated, uints wrapped.
  - CS2 keeps these in the material's buffer, unchanged for the material's life, so every read returns the
    same value. The D3D compiler can then delete what the constants switch off: the lit path under
    `g_nToolsVisMode = 1`, the feature switches, the sticker slots left unused.
  - Each material now has its own program: 17 in the sample map, up from 11.
  - fxc times: csgo_weapon 88 s → 5 s; csgo_character 12-16 s → 4 s; every program 2-5 s.
  - Headless Edge with real links: all 17 link in about 13 s, in parallel. The first draw no longer stalls:
    no context loss, and no GPU round trip over 120 ms.
- **Load screen** (features/materials/warmup-store.ts, components/LoadScreen.tsx).
  - Counts every model fetch and every CS2 material (fetch, translation, link) started while a map loads.
  - Each model draws once with frustum culling off when its CS2 materials arrive, so its first draw also
    happens behind the screen.
  - Closes 1.5 s after the last piece of work; Skip closes it early.
  - Sample map unlit, measured from navigation: the editor boots and loads its models in 3 s; the screen
    closes at about 24.5 s (21-24 s with thumbsrv freshly started).
- **Texture transfer** (thumbsrv TextureData.cs). The materials asked for 692 `/texture` requests, one per
  mip plus a repeated info request, queued 6 at a time by the browser.
  - `mip=all` returns every mip in one response (uint32 count, then length + PNG per mip): 159 requests.
  - Its PNGs use zlib level 1. That is still lossless (pixel-identical to the float decode) and encodes
    about 2.5x faster; encoding was about 80% of a request's cost.

### 7.10 The water layer [D] (client 20261124; Hammer's "Tools" pipeline shares the CSGO one, 0x1811dd410) (2026-12-22)

Order in the frame: opaque layers, "Sky" (0x1811d63e0), then 0x1811d94f0: the dynamic and character layers, the decals
(0x1811d7300), and, with view attribute 0x7cc6c504 (default: on) and r_csgo_water_refraction, "water_refract_color_resolve" and
"water_refract_depth_resolve": copies of the finished opaque colour and depth. Then WriteWaterDepth (0x1811f5b40), the
translucent layers as moment-based transparency (MBOIT), and **Water Forward** (0x1811f5d80, layer id 0x596e5326): the objects
whose material has bCsgoWater (0x181204770), no blending, LessEqual, depth written. The tool layers come later.

| attribute | variable | bound | browser |
| --- | --- | --- | --- |
| FramebufferColorTexture 0x2de612b9 | g_tRefractionMap | the colour copy with the translucents' sum over it (below), else well-known 1 (black) | `scene-copy.ts` |
| FramebufferDepthTexture 0x16d441c0 | g_tSceneDepth | the depth copy, else well-known 0 (white) | `scene-copy.ts` |
| WaterEffectsTexture 0x8f87c249 | g_tWaterEffectsMap | a target cleared to (0.5, 0.5, 0.5, 0) that particles of the game draw into | that constant |
| zeroth_moment 0x8c3871a3, MoitFinalTex 0x75966d29 | g_tZerothMoment, g_tMoitFinal | the MBOIT targets, else well-known 2 (0x1811ca270) | constant 0: full transmittance; where translucents drew, theirs (`mboit/water-draws.ts`) |
| ViewportExtents 0x1b0404d7 | g_vViewportExtentsTs | the viewport in the target, half a pixel in | per draw |
| ForceMixResolutionScale 0xc71a9efc | g_flForceMixResolutionScale | 1 (0.5 with r_csgo_mboit_force_mixed_resolution) | 1 |
| BlueNoise | g_tBlueNoise | blue_noise_256; PerViewConstantBufferCsgo_t +0xb0 / +0xb4 = its size − 1 (0x181202c70) | same |

- F_REFLECTION_TYPE 2 marches the reflection through the depth copy (g_nSSRMaxForwardSteps) and reads the colour copy where it hits;
  under it are the map's environment maps, as for every other shader (LIGHTS.md §14).
- ToolsVis mode 1 (3d Fullbright) of this shader is 0.5 × a hemisphere term with no albedo: the water is plain grey there.
- Browser-only, `layer-order.ts`: decals and water draw in three's opaque list, after the world and the sky and before the
  tool layers. Helper boxes drawn with the world show in the refraction.
- **Translucents in front of the water** (2026-12-25). After the final pass (0x1811e5280, over the scene) Hammer runs its shader once
  more, "Water Translucent Combine" (0x1811e6020), when a water depth layer exists: the same sum over the refraction's colour copy (its
  target is view +0xd0, the value 0x1811e0606 passes to Water Forward for 0x2de612b9; the depth copy stays as it is). Water Forward then
  writes over what the final pass put there. So csgo_water, which reads no moments, shows them only through its refraction:
  moved, tinted, fogged, and not at all with F_DISABLE_REFRACTION. csgo_water_fancy has them in its refraction and reflection and lays the sum over
  itself too.
  Port: the water draws in its place (depth, and the picture without translucents). When the passes have run,
  `mboit/water-draws.ts` does the same two steps: the sum over the copy, then the water again over that same copy, the
  fancy one with the passes' textures. It costs a second water draw, and only in a frame that shows translucents.
- **Tool scenes** (Particle Editor, ModelDoc, the asset thumbnails; 2026-12-25, second reader) have the copies too: they draw through the same pipeline,
  attribute 0x7cc6c504 defaults to 1 while +0x1c8 (0x9fa9a71) is 0 (0x1811da48b), and of all the DLLs only client.dll names either. The port gave
  them the well-known black; now `scene-copy.ts` copies from the tool scene's own target (`linear-view.ts` `drawToolScene`).
- The views hold display-encoded 8-bit colour, so the copy is decoded; a value past the tonemap's white point is lost.
- An expression's scalar result fills a vector variable (`.x` is xxxx): g_vRoughness (Float2) = `max(.01,1-g_flGlossiness).x`.
  One value failed the uniform's upload, and the roughness stayed 0, in every shader with such a variable.

### 7.11 Material volume textures; the foliage noise [D] (2026-12-23)

csgo_foliage's g_tNoiseMap is a Texture3D (perlin_a_z000: 64 x 64 x 256, RGBA8888, 9 mips), read in the vertex program only,
always `textureLod(…, 0.0)` with g_sTrilinearWrap (45 reads over the animation, depth and ToolsVis combos).
`materials/volume-texture.ts` uploads its top level as a WebGL 3D texture. Before, it went up as a flat texture, which WebGL
refuses for a sampler3D (~250 errors per train_zoo session).

**The wind [D]** (2026-12-23; the DLLs installed 2026-12-17, whose addresses differ from the archived 20261124 build's). Every
sway and flutter term is multiplied by PerViewConstantBufferCsgo_t +0x120.x and uses the direction at +0x110.
- **Source.** worldrenderer.dll `CWorldRendererMgr` (interface WorldRendererMgr001, vtable 0x1801a6178), vf 0x198 0x180028660
  GetWind(world, strengthFreq, offset, dir). A world has a wind of its own only as a record of the manager's (count +0x200, array
  +0x208, 0x40 bytes: +0x08 target direction, +0x14 target strength, +0x20 / +0x2c the current ones, +0x30 offset), made by
  vf 0x188 0x1800284f0 SetWind and moved by vf 0x150 0x18002a960 (r_world_wind_smooth_time 2). With no record: strength
  r_world_wind_strength 40 / 100, frequencies r_world_wind_frequency_grass 0.03 and _trees 0.003, direction r_world_wind_dir
  (0.707, 0.707, 0) normalised (0x18002c6d0), offset r_world_wind_offset_speed (0.25, 0.3, 0.2) x time.
  Convar constructors: 0x180001a50, 0x180001be0, 0x180001c90, 0x180001d40, 0x180001b00, 0x180001e20. No .gi or .cfg of the game sets them.
- **Hammer never calls SetWind**: its uses of the interface are vf 0x198 (0x1801733a0) and vf 0x160 (grass, 0x180b5b7f0,
  0x180be3520). So every Hammer view has the default wind, constant, with no gusts, **with or without a wind_controller**.
- **wind_controller** is another system: scenesystem's volumetric wind (compute programs wind_update_cs, wind_noise_cs, written at
  0x1801754e0), gated by the gameinfo key `WindController`, which no CS2 .gi has; the entity is not in CS2's FGDs. No foliage program
  reads it.
- **Who writes the constants.** client.dll `CRenderingPipelineCsgo::AddLayersToView` 0x1811de870 -> 0x18120bee0 -> 0x18121c9f0 sets the
  view attributes WindStrengthFreq (0xeb0d997e: strength, grass, trees, max(strength, 0.25)), WindDir (0x0bb9ee08, w 0) and WindOffset
  (0xcde54581); 0x1812040d0 copies WindDir to +0x110 (0x18120482e) and WindStrengthFreq to +0x120 (0x181204865). The views of the
  Particle Editor take the same pipeline (PET_LIGHTING.md §10); with no world they get the same defaults. hammer.dll 0x1801733a0
  sets them for its selection stencil layers only (six calls from SetupRenderLayers 0x180173d60).
- **Shadow views too.** `CRenderingPipelineCS2Shadows` 0x1811f23f0 chains the shadow view's attributes to its parent view's before
  it fills the buffer. csgo_foliage's Depth programs sway the same with S_ANIMATED_SHADOWS 0 and 1 (the texts are equal for both
  S_VERTEX_ANIMATION values), so foliage shadows move whatever F_ANIMATED_SHADOWS says. That switch also sets the attribute
  DoNotRenderIntoSST, a name found in none of the game's win64 DLLs, client.dll or hammer.dll.
- **Readers.** +0x110 and +0x120 are read by the vertex programs of `csgo_foliage` (all 22 animated static combos: S_VERTEX_ANIMATION
  1 / 2, S_FOLIAGE_ANIMATION 1; forward, Depth and ToolsVis) and `grasstile`. csgo_foliage reads +0x110.xyz and +0x120.x only.
  WindOffset is read by `grasstile` alone, as its variable g_vWindOffset, not from the buffer. All vertex and compute programs were
  scanned; of the pixel programs 16 static combos a shader, with no reader among them. The browser draws no grass tiles.

Port: `materials/view-wind.ts` (the values), `engine-buffers.ts` fillPerView. A still view and its shadow views draw what sways in
ticks: PERFORMANCE.md "Foliage in the wind" [browser-only: Hammer repaints every frame].

**Model thumbnails** take the same wind, in Hammer and in the port: a plant's thumbnail holds the wind-bent pose of the moment it
was drawn [D] (20261124; client.dll as installed 2026-12-17). Not compared with a picture of Valve's thumbnail cache.
- assetpreview's render (0x180025f20) draws its CToolScene (0x1806c4810): 0x1806c2b00 makes the view "ScenePreview", and 0x1806c1980 adds
  the layers of the pipeline "tools" (0x785be7a7), the client's CSGO one that Hammer's views use.
- That pipeline sets the wind of the view's first world without a condition (0x1811de870 → 0x18120bee0 → 0x18121c9f0). A world has
  a wind of its own only after SetWind (vf 0x188): assetpreview, assetbrowser and assetsystem never use WorldRendererMgr001, and
  toolscene_thumbnail.vmap holds lights, a probe volume, a post-processing volume and a sky. So it is the convars' defaults.
- Time: scenesystem 0x1800e8e40 writes +0x128 RealTime and +0x12c GameTime (what csgo_foliage reads). RealTime is CSceneSystem +0x1364,
  set by FinishRenderingViews 0x1800fc550 to Plat_FloatTime() when its argument is FLT_MAX, which the tool scene passes
  (0x1806c4afd). GameTime is set by the pipeline (client 0x18120af45), for a world without client entities to the same +0x1364
  (scenesystem vf 0x468 0x1800fbf90). The tool scene's own two 0.1 s steps (0x1806c6420) move its simulation clock, not this one.

#### 7.11.0 Expressions that call time() or random() [D] (materialsystem2_20261124.dll, read 2026-12-25)

A material's dynamic parameter, or a shader's variable expression, may call time() or random(a, b).
- time() is 0x18009b630: scenesystem vf 0x468 (0x1800fbf90), the +0x1364 of the paragraph above; Plat_FloatTime() without a scene
  system. The field is one for all scenes and views. In Hammer it is real time: 0x1800fc550 writes Plat_FloatTime() into it once a frame, and it never stops.
  All draws of a frame read the same value. random() is 0x18009b7a0: tier0's RandomFloat of the two first components, from the process' one stream.
- What is folded: when a material loads, each expression is run with a flag that says whether all it read was constant
  (0x18009cab0, last argument). A constant one goes into a static constant buffer (0x18001a980). If one is not, the whole
  buffer is dynamic (0x18000a790 "Shader expression for constant %s is dynamic.", 0x1800118a0 "nonbatchable in mode ... because of dynamic CB").
- When it is run again: 0x1800188c0 writes the pass' command buffer. For a dynamic buffer it holds command 0x21 (0x27 with bindless data) and its
  kind is 0. A bind of the same data may be skipped (kind 2) or patched (kind 1), but not kind 0 (0x180016950). So at every
  draw 0x1800264a0 takes a new buffer, copies the static values and evaluates the others (0x180017b80, 0x18002cb00). There is no dirty flag.
- Batches: such a material is "nonbatchable" and the scene system draws its objects one by one (0x180078170, 0x18007d7c0), but for one case:
  sc_allow_dynamic_constant_batching (default 1) lets draws with the flag 0x20 (`m_bCanBatchWithDynamicShaderConstants`) join, and those would share one
  random(). Only a compiled model's draw call can carry that flag; none of 7,533 shipped models read (weapons, props, vertigo, all with a random() material) does.
- Two draws of one material in a frame: the same time(), but each its own random(). Within one draw a parameter that calls random() is
  drawn anew by every constant that reads it: the evaluator runs the parameter's expression at each read (0x18009dd6e, 0x18002c070).
  The two rows of a texture transform (g_vTexCoordXform0 / 1) so get different rotations.
- Render states and textures work the same way: a render state whose expression is not constant is command 0x2e, run at the draw
  (0x1800304f0), a dynamic texture command 0x2c. A feature value (F_) is a number of the compiled material, never an expression.
- An expression that asks for an attribute nobody set fails, and the stored value stays (0x18009ddce), whatever else it reads.
- Shipped materials: 114 of 24,009 (core 578, csgo 23,431) call them: 98 csgo_unlitgeneric (84 of them the music kits' `mp3_detail`),
  7 csgo_vertexlitgeneric, 2 each csgo_water, csgo_weapon and tools_generic, 1 each csgo_effects, csgo_complex, csgo_lightmappedgeneric.
  Only material constants: texture offsets (nearly all), rotation, scale, self-illumination, tint, colour boost. 3 call random(). No
  render state and none of the 27 dynamic textures does. None of these eight shaders' own expressions does.

- The vertex and the pixel program have a buffer each. Command 1 names the stage (0x1800264a0: its record from the program's
  +0x1442 table), and the 0x21 after it takes a new buffer and fills it for that stage alone. So a constant in both has two random() values.

Port: `materials/moving-values.ts` finds the constants that move and gives them to the one shared material before its draws.
- `frame-clock.ts` is the clock, the one g_flRealTime has: the document timeline's time, which the browser sets once per animation frame, before
  the frame's callbacks. All views, render calls and passes of a frame read the same number. (The shadow views of the
  particles, `features/particle-shadows`, still read a clock of their own.)
- A material with random() values draws one object at a time in views, depth prepass and shadow views (`draw-runs.ts` `drawsAlone`),
  and evaluates before each. A map mesh that shows one keeps out of the merged world cells (`random-materials.ts`): in Hammer it is a scene object of its own.
- A constant with random() that both programs have gets a uniform of its own in the vertex program (`splitStages`). None of the three
  shipped materials has one.
- Before, such a material failed in a live view ("function time is not ported") and a stand-in was drawn.

#### 7.11.1 The depth prepass of alpha-tested materials [D] (client, scenesystem 20261124)

The forward programs of csgo_foliage, csgo_complex, csgo_environment, csgo_environment_blend and csgo_vertexlitgeneric have no
alpha test in S_ALPHA_TEST 1 (0 discards, CsgoForward and ToolsVis). csgo_lightmappedgeneric's has the prepass's own test. A
depth prepass cuts the shape out, and the forward draw keeps the pixels of equal depth. Before the port these materials drew whole quads in every CS2 view; only their shadows were cut out.

Who sets D_ALPHA_TEST_PREPASS (token 0xf23adf41, in client.dll only):
- `AddLayersToView` 0x1811dd410 (Hammer's "Tools" pipeline shares it, §7.10) calls the prepass builder 0x181205430 at 0x1811de504
  (world) and 0x1811de71d (view model). Gate 0x1811de4d0: convar `r_csgo_depth_prepass` (0x180122620, default 1), byte +0x1c7 of the
  pipeline struct 0 (0x18120aa80 copies view attribute 0xbad93cb2 there) and view attribute 0x72d3f5e0 0. Neither attribute's
  token occurs in hammer.dll, toolscenenodes, toolframework2 or scenesystem, so Hammer's views have the prepass. No text in any
  shipped module or shader pack has either token (1,357,282 strings hashed, 2026-12-25): their names are not in the game's files.
- The builder makes three layers through 0x1811d80a0: material mode "Depth", no colour target, the forward layers' depth
  target, layer attribute D_DISABLE_DEPTH_BIAS (0x6432a6a2) 1. "Depth Prepass Large" and "Depth Prepass Small" exclude object
  flag bit 29. "Depth Prepass AlphaTested" requires it and sets D_ALPHA_TEST_PREPASS 1.
- Bit 29 is ALPHA_TEST_ZPREPASS (names: 0x1800c7c30). scenesystem 0x1800d40f0 sets it for a material with the attributes NoZPrepass
  (0xf9f526f8) and AlphaTestZPrepass (0x42e422cc): F_ALPHA_TEST 1 of the five shaders above and csgo_lightmappedgeneric. NoZPrepass
  alone sets bit 42, NO_Z_PREPASS (csgo_weapon, csgo_character, cables): the "Alpha Test" forward layers (0x1811d3830) take those, and
  their forward programs discard by themselves.

Render state (each shader's _psrs program, D_OPAQUE_FADE 0):

| | DepthFunc | depth write | alpha to coverage | bias |
| --- | --- | --- | --- | --- |
| prepass (S_MODE_DEPTH 1 or csgo_depth_only, S_ALPHA_TEST 1, D_DISABLE_DEPTH_BIAS 1) | LessEqual | yes | on | none (slope 5 without the attribute) |
| forward, S_ALPHA_TEST 1 | Equal | no | on (the program's alpha is 1) | |
| forward, csgo_lightmappedgeneric S_OVERLAY 1 | LessEqual | no | on | -64, slope -2, clamp -0.0005 |

Depth bias [D] (each _psrs program's render state variables per static and dynamic combo; all csgo and core shaders read). Every bias
below is DepthBias -64, SlopeScaleDepthBias -2, DepthBiasClamp -0.0005, and D_DISABLE_DEPTH_BIAS changes none of them:

| shader | combos |
| --- | --- |
| csgo_lightmappedgeneric | S_OVERLAY 1, alpha-tested or translucent (literals) |
| generic (csgo) | S_OVERLAY 1 (literals) |
| csgo_static_overlay, csgo_decalmodulate | all (literals) |
| csgo_complex, csgo_vertexlitgeneric, csgo_environment_blend | all, `F_DEPTH_BIAS ? … : 0`; environment_blend's S_MODE_DEPTH 1 too |
| csgo_depth_only | S_ALPHA_TEST 1, `F_DEPTH_BIAS ? … : 0` |

The features these expressions (and the stencil's, the attributes', the variables') read are the mode's bytes, not the material's
numbers [D 2026-12-24]: 0x180014330 fills and clamps them, 0x180014800 then runs the features' own rules over them (0x1800a5bd0), and the evaluator 0x18009cae0 takes them for a feature opcode (0x1a,
context + 0x20), from the render state 0x18002cb00 and the attributes 0x18000e690 alike. Port: `featureValues` feeds the
render state, `shader-attributes.ts comboValue` clamps for the attributes; a bare F_ name inside an attribute expression
still reads the material's number (all are used as true / false).

So the prepass of an alpha-tested F_DEPTH_BIAS material is biased like its forward draw (which tests Equal), and the prepass of a
csgo_lightmappedgeneric overlay is not: that shader has no F_DEPTH_BIAS. Users in the base game: 542 csgo_lightmappedgeneric
materials with F_OVERLAY (5 of them alpha-tested), 20 csgo_complex and 1 csgo_vertexlitgeneric with F_DEPTH_BIAS (on 56 model
references: the dust_kasbah trims, vertigo's sign_number).

Port: `materials/depth-bias.ts`, on every material built from a recipe but the shadow views' (their bias is the view's). The numbers go
to polygonOffset as they are: Hammer's depth is D24S8 (rendersystemdx11 0x18003eb80: R24G8_TYPELESS unless gameinfo sets
RenderSystem/Use32BitDepthBuffer, which CS2's does not), not reversed, as the views' canvas; measured in Edge (D3D11): units -64 =
-64 / 2^24 at any depth, factor -2 = -2 × the depth slope per pixel, and with EXT_polygon_offset_clamp never past -0.0005.
The scene view's own target has the same format [D 2026-12-24]: SetupRenderLayers (hammer 0x180173d60) makes "scratchcolor" and
"scratchdepth" with the view's samples, the depth in image format 0x2a unless the render device's vf 0x540 (0x180039400, reverse depth: off in
CS2's gameinfo, LIGHTS.md §3) says 0x30; format n is entry n + 1 of rendersystemdx11's table 0x18042d470, so 0x2a is D24S8. It hands
the target to the pipeline as view attribute 0x7052a413.
Map overlays (CMapStaticOverlay) [D 2026-12-23]: vf1 0x1808fcde0 -> FUN_180b9e9c0 adds a render order (FUN_180b9bc70, attribute
0x4b753e21), the tint (FUN_180b9b590), object flags and a lighting origin to each draw, and no depth bias, so an overlay has its
material's: `materials/material-depth-bias.ts`, read by `static-overlays/overlay-batches.ts` (a batch draws once it is read). All 62
overlay materials of train_zoo, cache_zoo and ancient_zoo (csgo_static_overlay, two csgo_lightmappedgeneric with F_OVERLAY) have
-64 / -2 / -0.0005; the browser's own (-1, -4) is gone.

#### 7.11.3 Blend and depth state of the forward programs [D 2026-12-25]

materialsystem2 20261124 starts each combo from a default state (0x18000a250: blending off, SrcAlpha / InvSrcAlpha for colour and
alpha, depth test and write, LessEqual), takes the raw blocks stored in the combo of the shader's _psrs program, then runs the
combo's render state variables over it (0x18002eb70 -> raster 0x1800c3c10, depth 0x1800c3a60, blend 0x1800c3590).
`tools/re/shader_attrs` dumps the result per static combo for all shaders -> `data/shader_attributes.json` `draw` (a shader or a key
that is not there has the default). Checked over 23,994 shipped materials: every one whose shader has a pixel program evaluates.

| what draws | state |
| --- | --- |
| csgo_glass | One, SrcAlpha: its own light plus what shows through; depth Less |
| csgo_effects | SrcAlpha, One or InvSrcAlpha |
| csgo_unlitgeneric | by F_BLEND_MODE: Zero / SrcColor, SrcAlpha / One, SrcAlpha / InvSrcAlpha, ...; F_DISABLE_Z_BUFFERING: no depth test |
| csgo_complex, _character, _weapon, _vertexlitgeneric with F_TRANSLUCENT | SrcAlpha, InvSrcAlpha, with F_ADDITIVE_BLEND One |
| csgo_weapon, csgo_character with F_ALPHA_TEST | no prepass: LessEqual, depth write, alpha to coverage |

csgo_complex's state writes depth for a blended material too, and nothing comes of it: the translucent layers bind the depth buffer
read-only (client 20261124 0x1811f2e40: layer +0x48 |= 0x424001 while `r_csgo_readonly_depth_stencil_enable`, registered with default 1
at 0x180125330; bit 0x11 of it is LAYERFLAGS_DOESNT_MODIFY_DEPTH_STENCIL_BUFFER, scenesystem 0x18014a1f0).

Port: `materials/forward-state.ts`. [browser] A map view's canvas holds display-encoded colour, so a blend other than SrcAlpha with
InvSrcAlpha or One reads the image under it, blends in linear light and encodes (`destination-blend.ts`); neighbouring panes that do
not cover each other share one copy of the image (`destination-copy.ts copyUnder`). The two SrcAlpha blends run on the encoded
colours. The projected decals and the overlays keep their own (§7.11.2, DECALS.md §3).

### 7.11.2 Map overlays: blend modes [D 2026-12-23]

BlendStateDesc and render states of the _psrs programs (static combos and expressions on the features), D_OPAQUE_FADE 0. All: no
depth write, the bias above, stencil NotEqual 3, cull off only with F_RENDER_BACKFACES.

| csgo_static_overlay S_BLEND_MODE | source, destination | the program writes |
|---|---|---|
| 0 Opaque | no blending | rgb |
| 1 Translucent | SrcAlpha, InvSrcAlpha | rgb, a |
| 2 Alpha Test | no blending, alpha to coverage | rgb, a |
| 3 Mod2x | DestColor, SrcColor | mix(0.5, rgb, a) |
| 4 Additive | SrcAlpha, InvSrcAlpha | rgb, a |
| 5 Multiply | Zero, SrcColor | mix(1, rgb, a) |
| 6 ModThenAdd | DestColor, InvSrcAlpha | mix(0, rgb, a), a |

"Additive" draws as Translucent: its DstBlend is `F_BLEND_MODE == 3 ? One : InvSrcAlpha`, and 3 is Mod2x. csgo_decalmodulate is always
DestColor, SrcColor. csgo_lightmappedgeneric with S_OVERLAY: SrcAlpha, InvSrcAlpha when translucent; alpha to coverage and LessEqual,
with a test of its own, when alpha-tested.

Port: `materials/overlay-draw.ts` (state, and a vertex program that reads the tint from the batch's vertices), `static-overlays/`
(`overlay-looks.ts` materials per view mode, `overlay-batches.ts`). Mod2x, Multiply and ModThenAdd are multiplied in linear space
through a copy of the image (`materials/destination-blend.ts`, as env_decal's Mod2X); Translucent and Additive blend the encoded
colours, as every translucent CS2 surface of the views does (browser-only: the views have no linear target).
A model's part or a mesh face with an overlay material [D 2026-12-24]: scenesystem 0x1800d40f0 gives the scene object of a material
with the integer attribute `overlay` the match id "StaticOverlayLayer" (object +0xc4, 0x1800d4ac5..0x1800d4b03); a layer takes the
objects of its own m_nObjectMatchID (+0x6dc; gather 0x1800f3b10), and "Static World Overlays" (client 0x1811f27c0, id 0xab7ec0e9) asks
for neither opaque nor translucent draws (0x1800d2620). So it draws with the map's overlays, at Render Order 0.
Overlays with the same Render Order [D 2026-12-24]: the layer "Static World Overlays" (scenesystem 0x1800babc0) has flag bit 0, so
FUN_1800ed4c0 runs the full sort 0x18010c730 over 0x70-byte draw records; its callback (+0xb48, 0x1800bc700) puts the overlay's render
order (attribute 0x4b753e21) in the record's key +0x58. The compare (0x18010f4e0) takes the key, then the scene object class, two flag
bits, a flag of the draw, and then plain pointers as numbers: record +0x28, +0x48 and the material (+0x20). So overlays of two
materials with one Render Order lie in the order of two heap addresses, which changes with every run; nothing in the map decides it.
The browser keeps the order their batches were made in, which is one of the orders Hammer can show.

The stencil state is the same in both. The prepass program: with a multisampled target c = saturate(0.5 + (alpha - g_flAlphaTestReference) /
max(fwidth(alpha), 1e-6)), else c = alpha - reference; it discards for c < 0.001 and writes c (or 1) as its alpha, which becomes the
coverage. "Multisampled" is PerViewConstantBufferCsgo_t +0x18 (word 6), param_8 of the writer 0x181202c70; 0x1811d3830 passes whether the
pipeline's sample type (+0x198) is not 0.

csgo_environment and csgo_environment_blend compile one Depth pixel program for both values of the combo: dynamic combos share compiled
files. thumbsrv took a combo's index for its file's, and so called these missing (fixed in ShaderService.cs). The same fault served
csgo_depth_only's opaque combo (static 0, dynamic 0: ShaderFileId -1, no pixel program) the D_OPAQUE_FADE program: LIGHTS.md §8's
"Depth-only programs" note was read from that wrong pair.

**Depth mode pairs [D 2026-12-23].** `tools/re/shader_interface` compares the stages of every Depth mode program of the csgo and
core shaders: each vertex program with each pixel program that has the same value for every combo both have. Of 583 pairs of
interfaces, 565 give every pixel input a vertex output of the same location and type. The other 18 are in tools_wireframe,
lpv_debug_grid, visualize_physics, visualize_cloth, tools_sprite and test, whose shaders have a geometry program between the two.
So a draw without one never lacks an input, and `translate.ts` treats a pair that does as an error (it used to draw depth alone).

Port: `materials/alpha-prepass.ts`. The prepass is drawn right before each forward draw of the same objects instead of in a layer of
its own (browser-only: the nearest surface wins at each sample either way). The Large and Small layers are not drawn: they change no image.
Checked on train_zoo (RTX 4070, D3D11): drawing the prepass in colour changes no pixel by more than 8/255 among ~920,000 covered ones in
30 views, for all five program pairs of the map (15 pixels differ at all; 121 do between two equal draws), so the two programs' depths
are equal. Cost: docs/PERFORMANCE.md "Alpha-tested prepass".

### 7.8 Brightness, and what else the views' buffers take

**Fullbright brightness [D, 2026-12-24]** (was [O]). Hammer's 3D Fullbright view, measured 2026-12-23 (build 2026-12-17), was
brighter than ours: 44 / 64 / 84 / 104 / 124 / 144 / 224 of 255 are 115 / 136 / 152 / 167 / 184 / 194 / 239 there. It is not a
second sRGB encode but CS2's Brightness setting, **`r_fullscreen_gamma`**, which was 1 on the PC measured:

- `post_process.vfx` ends, after the sRGB encode, with `pow(rgb, g_flFullScreenGamma · 0.45454544)`. The variable reads the
  attribute FullScreenGamma, token 0x24470a87, which the pipeline's post pass (client 20261124 0x1811ec180) writes from the
  convar at 0x1811edf1f..0x1811edf48 with no condition. AddLayersToView 0x1811dd410 calls that pass for every view
  (0x1811e323a), so **every render mode, 2D and 3D, takes it**, and PET's and ModelDoc's scenes, which run the same pipeline.
- The convar (rendersystemdx11 20261124 0x180006a50): default 2.2 (the identity), 1..4, archived in the user's
  `cs2_machine_convars.vcfg`. gameinfo.gi has `UseHardwareGammaRamp 0`, so the pass is the only place it acts. Hammer has no
  control for it: it takes what the game's video settings saved.
- pow(1 / 2.2) of our values is 115 / 136 / 154 / 170 / 184 / 197 / 240: mean error 1.3 against 2.3 for an sRGB encode.
- The rest of the chain adds no encode: SetupRenderLayers (hammer 20261112 0x180173d60) renders into `scratchcolor` (image
  format 9) and BackBufferBlit (0x180176760) copies it to the swap chain with sRGB write off (0x1801767d2).
- **What takes it**: what is drawn before the post chain (world, models, overlays, sky). The grid, helpers, gizmos, tools, F8
  wireframe, selection outline and HUD are drawn after it and take neither it nor the tonemap (BUILD_TONEMAP_MISC.md §2.7).

Port: `features/materials/fullscreen-gamma.ts`, used by `view-encode.ts`, `destination-blend.ts` (its inverse too),
`view-tonemapping.ts` and `toolscene-post/tonemap.ts`. The value is the saved setting `r_fullscreen_gamma` (local storage
`hammer.settings`), read at start-up, 2.2 when unsaved; Options > Custom > Brightness sets it (ours: a slider, and an import
from a picked `cs2_machine_convars.vcfg`; `features/options/brightness.ts`) and offers the reload it needs. At 2.2 the CS2 and sky programs' text is what it was. To compare with a running
Hammer, give both the same value. Limits: the programs encode before they blend, so a translucent draw blends in encoded
colour where Hammer blends in linear light first (as with the sRGB encode itself) in the frames before the moment-based passes
(PARTICLE_RENDER.md §5.3) have linked; after that a view with translucent draws blends them there, in linear light. Thumbnails are drawn in a worker, which has no saved settings: 2.2.

The barn light record writer and the CsgoForward lit path (maps with lights, the worklight), envmap records
(FUN_1801b0fb0), PerViewConstantBufferCsgo_t +132 / +136, the shadow compare state, `MatrixColorCorrect2` /
`MatrixColorTint2` / `MatrixMultiply` (materialsystem2 0x18009c090 / 0x18009c3c0 / 0x18009bf90;
environment and foliage expressions), what the GPU process does at the weapon program's first draw (§7.9.1), the default of view `+0xc5` (worklight), render modes 1, 2, 5
(the `FullBright` / `HighContrast` layer string at SetupRenderLayers), Hammer's post-processing after the
forward pass, the 16-unit limit (character, weapon, environment), and
D_COMPRESSED_NORMALS_AND_TANGENTS=1 with the raw packed stream. Material thumbnails draw with the material's program since 2026-12-24 (ASSETBROWSER.md §4.1).
