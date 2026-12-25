# G26 [I] items: engine buffers, light, materials (2026-12-23)

Markers at master c34be689. Addresses are the 20261124 build unless one is dated. Rules as in I_CLOSED_G24.md: an item is
closed when its question is answered by code or data that was read, the port does exactly that and nothing of the
question is left. "Confirmed" = read, and the port already did it.

## Closed, code changed

| # | marker | answer | port |
|---|---|---|---|
| E1 | LIGHTS.md §10 cookie sampler | the programs' own sampler states | border and wrap addressing, `lib/lights/cookie-layer.ts` |
| E2 (narrowed, see Audit) | `engine-buffers.ts` 112 / 114 / 116, SHADERS.md §7.4 PerView fields | writer 0x1800e8e40: viewport / target, target size, sample count and its inverse | `ViewState.samples`, target sizes |
| E3 | `thumb-view.ts:16` envmap tint | the tool object's colour, (1, 1, 1) (client 0x1801e5e40); record writer scenesystem 0x1801b0fb0 | value the same; the record's position, FLT_MAX fade and 0.1 box growth added |
| E4 | `thumb-view.ts:19` `_m7` | client 0x180230d50: signs of L11 / L1-1, luma weights, entity rotation, 0.99 w scaling were all missing | `envmapNormalization` |
| E5 | `thumb-view.ts:22` `_m15.y` = last mip (6) | log2(face size) - 3 = 5, in every view (0x1801af7b0) | `engine-buffers.ts` |
| E6 | THUMBNAIL_LIGHTING.md §6 fades as 1 / max(d, 1e-6) | FLT_MAX for 0; the tool volume reads no edge_fade_dists | `thumb-view.ts` |
| E7 | THUMBNAIL_LIGHTING.md §6 envmap box source | the tool object's box_mins / box_maxs (default 72), grown by 0.1 | `thumb-view.ts`, `thumb-probe-volume.ts` |
| E8 | `engine-buffers.ts:57` lighting 0x5c [O] | volume_fog_dither_scale (1) / 255 | same file |
| E9 | `view-encode.ts:8`, SHADERS.md §7.8 post step of the unlit views | the same post_process as the lit views; ToolsVis modes 1 and 5 up only lose the exposure (0x181205b60, 0x1811ec5fc) | `view-encode.ts` `viewExposure`, sky, water copy, decals, overlays: the plain sRGB encode is gone |

## Closed, code changed (second pass)

| # | marker | answer | port |
|---|---|---|---|
| E10 | `decal-targets.ts:14` MODEL_REACH | a model is a target once loaded, with the box of its shown meshes | `static-overlays/model-triangles.ts` `modelWorldBox`, `decalTargets(…, models)` |
| E11 (narrowed, see Audit) | `toolscene-lighting/lighting-images.ts:91` first 32 lights | the engine uploads every record (scenesystem 0x1801b2450) and has one bit per record | `map-lights/light-binning.ts`, shared with the map views: a word per 32 records, up to the browser block's 64 |
| E12 | BUILD_TONEMAP_MISC.md §2.4 0x180886560 | "a scene light exists" (hammer 0x181442440 AllViewsDirectLight, scenesystem 0x180148e80), not "baked lighting" | `map-lights/unlit-map.ts`. The port had taken every map as unlit for the tonemap (a post_processing_volume never widened the exposure in All Lighting, the Scale was skipped in mode 4), counted hidden and disabled lights as light, and ignored the option |
| E13 | `tonemap/components/TonemapExposure.tsx:13`, BUILD_TONEMAP_MISC.md §2.6 luminance pass | client 0x181215e80 + histogram_cs.vfx (all three modes read), call site 0x1811ec4d8-0x1811ec7e3, read-back 0x18120c060 | `tonemap/luminance-histogram.ts`, `tonemap/view-meter.ts`, `materials/linear-view.ts`. The port metered the display-encoded colour of a 32 × 32 draw (arithmetic mean, never above 1). Checked in headless Edge on cache_zoo: the GPU's average equals the bins counted on the CPU from the same image to the last bit (1.3183149), image maximum 6.1 |
| E14 | `ModelDocScenePost.tsx:10`, MODELDOC_PREVIEW.md auto exposure luminance | the same pass ("Tools" pipeline = "CSGO") on the preview's own HDR target, sky included | the histogram of `ToolScenePipeline.color`; not tried in a browser |
| E15 | `toolscene-post/tool-scene-pipeline.ts:127`, PET_LIGHTING.md §9 UnlitPostPass depth test | it tests against the scene: the pipeline renders into scratchDepth itself unless the multisample types differ, and they cannot in a tool view (client 0x1811dd635, 0x18120abe9) | the pipeline copies the scene's depth to the canvas first; the axes and ModelDoc's depth-tested helpers were drawn over everything. Checked in headless Edge with the pipeline alone (a bar behind and in front of a box, two sizes); not in PET or ModelDoc themselves |
| E16 (narrowed, see Audit) | `mesh/subdivision-node.ts:8`, MESH.md §0x1809b5fc0 "a scaled node's no-scale M is unconfirmed" (two markers) | CMapMesh's frame vf 0xa0 0x1809eb280 has no scales, the draw pushes that matrix (0x1808f8cb6, 0x180b9ac90), SetScales 0x1809a2670 stores nothing, and only the collision build 0x180ab2510 reads +0xb8; csgo_complex's vertex shader takes the normal through the same matrix | `vmap/mesh-node-scales.ts`: a file mesh with scales draws unscaled and collides scaled (it drew scaled); its value is kept for copies and saves |
| E17 | HELPERS_LIGHTS.md §2 `breakList` "the field name" | model +0x60 is the parsed m_keyValueText; FUN_1810aa0c0 finds a top-level member by the hash of its name with A-Z folded (0x18009d960, 0x1813ed540) | thumbsrv `ModelKeyValues.HasMember` (was: the text contains the word; the same answer on all 14,007 base models, 200 with one), and `gather/model-keyvalues.ts` `kvFind`: nav_data lookups were case-sensitive |
| E18 | `SkyboxSky.tsx:8`, SKYBOX.md "The Sky layer's camera" (depth range) | the note described scenesystem's Forward pipeline, which no Hammer view runs. The CSGO one's sky layers (client 0x1811d63e0) have the view's camera and a viewport of depth 1..1 | `view-sky.ts` `SKY_DEPTH_RANGE`, `SkyboxSky.tsx`: the sky no longer cuts off the world past ~7150 units |
| E19 | SKYBOX.md "Several skies" [O] (which one shows) | a selected sky draws in "HammerSelectedSky" after "Sky"; within a layer the object made last (creation counter, Fullsort 0x18010c730), and every helper rebuild makes a new one | `sky-order.ts` |
| E20 | PET_LIGHTING.md §4, THUMBNAIL_LIGHTING.md lighting 0x120 (tagged [D], wrong) | view attribute 0xff90c40e or 0 (client 0x18121a310), not the linear ClearColor | `toolscene-lighting/lighting-images.ts` (PET, model thumbnails: was + 0.045 of flat light), `map-lights/lighting-images.ts` |
| E21 (narrowed, see Audit) | `model-thumbnail-render.ts:19` the bounds query (and the [O] editor_camera) | assetpreview 0x180025a50, 0x1806cb700 -> 0x1806a06d0, meshsystem 0x180029ff0, 0x1806da5a0: the vertices of all render meshes, authored cameras, the push out from the world origin (which was missing) | thumbsrv `ModelFrame.cs`, `models/thumb-camera.ts`, `lib/geometry/fit-bounds.ts` |
| E22 | ASSETBROWSER.md §1.1 +0x50 "it is the tool-context chip" (wrong: the chip is +0x10) | assetbrowser 0x18004e8a0, 0x18006ffa0, 0x180045fb0, 0x180048d30, 0x18013c010, 0x18004d240, page builder 0x180042870 | `AssetPane.tsx`: Materials, Decals and Prefabs have the toggle, on at first; Models starts with "props" typed in its filter line; each tab has its own line and toggle |
| E23 | ASSETBROWSER.md §2.2 the picker's flag byte (vf10) | assetbrowser 0x18006f020, OnBrowse 0x18006f3b0, 0x18003e160, 0x18003e270, 0x18013bfd0 | with E24 |
| E24 | ASSETBROWSER.md §2.3 the accept plumbing | assetbrowser 0x180043574, 0x18004da70, 0x180011d18, 0x18006f560: the listener also gets the window's filter text, which the next Browse shows, all selected | `workspace-api.ts` browseMaterials, `AssetBrowser.tsx`, `ActiveMaterial.tsx` |
| E25 | PAINT.md §3 "0x220..0x223 are the base tool's highlight flags" (wrong) | every store and read of tool+0x220..0x223 (0x1803529f0, 0x18034be20, 0x18029b240; read at 0x18034c7e8..0x18034c939 in the paint tool's own view drawing 0x18034c4c0), 0x18091f690, 0x1809188e0, 0x180910860, 0x180865690, 0x181412b60 | `paint/target-boxes.ts`, `TargetBoxes.tsx`: Paint On "Selected Objects" draws each target's world box in white (missing before) |
| E26 (narrowed, see Audit) | UI.md "Viewport text" TextLayout's glyph loop | materialsystem2 20261124 0x180060830, 0x180061580, 0x18004aba0, 0x18006b850: every corner is floor(origin + position + corner + 0.5) as one sum, '\n' starts a line, control characters advance 0 | `viewport-font.ts` textTopLeft, `gdi-font.ts`, `ScreenText.tsx`, `EntityNames.tsx` (the port rounded the parts apart: 1 px off on odd font heights) |
| E27 | DEFORMERS.md "the view of a mesh under a flipped lattice keeps its winding" (wrong) | 0x1808faf20 (0x1808fb591), 0x180b994d0 +0x18, 0x180b94f48; models 0x181430420, 0x1814309e0; what reads the ctx's deformer: every call of 0x18141d1f0 / 0x18141d250 | `deformed-streams.ts`, `deformed-copies.ts` reversedIndex, `mesh-view-parts.ts`, `mesh-stream-cache.ts`, `MeshNode.tsx`, `MeshDisplay.tsx`: faces turn round, UVs / normals / tangents are the undeformed mesh's through the skinning, plain lines and points stay undeformed |
| E28 | PARTICLE_RENDER.md §10, `rope-vertices.ts` the rope's size measure (box diagonal / distance) | particles 0x1802d9a50, 0x18001e530, 0x1800c2460: √(screen fraction of the padded box's diagonal) · 1024 / count; the maximum is applied before the minimum | `rope-size.ts` ropeMeasure, `rope-vertices.ts` ropeLevel, `cable-tess.ts` screenFraction |
| E29 | PARTICLE_RENDER.md §10, `rope-vertices.ts` the carried V offset | 0x1802d9a50 (0x1802dac58), state +0x4 / +0x8 / +0xc (0x1802d7be0), writers 0x180333300 / 0x18032e030 | `rope-size.ts` carryV, `rope-state.ts` |
| E30 | PARTICLE_RENDER.md §10 the scale-by-CP-distance terms | 0x1802d8940, 0x1802d9a50 (0x3504, 0x34f0..0x3500) | `rope-size.ts` ropeV |
| E31 | PARTICLE_RENDER.md §10 the split bookkeeping beyond "alpha 0 across a change" | writers above, recount 0x1802d7da0, vf 0x180 / 0x198 0x1802d88e0 / 0x1802d88b0, step 0x1800474a0, emission 0x180044630, streams 0x18003c690 / 0x18003d9c0 and vf 0xf0 of every function class | `rope-state.ts`, `rope-vertices.ts` fillRopes, `attribute-writes.ts` + `data/particle_attribute_writes.json` (`tools/re/particles/attribute_writes.py`), `event-flags.ts` (ropes listen too) |
| E32 | `cloth-ha-nodes.ts` "the port takes 1/√x rounded to float … the last bit can differ" | modeldoc_editor 0x1809be911..0x1809be931 | the CPU's rsqrtps (`lib/tier0/rsqrtps.ts`), the Newton step as c²·(r·r) |
| E33 | `lighting-images.ts` "rsqrtss's approximate reciprocal square root is the hardware's" | scenesystem 0x18004c390, every instruction | `screenSize` in float32 in its order with rsqrtss |
| E34 | `trace-lanes.ts`, SMART_PROPS_HAMMER.md "modelled as QEMU executes them" | the smart prop world trace 0x1809e5d20 and its environment builder run in unicorn with the CPU's own rcpps / rsqrtps | `trace-lanes.ts`; `trace_emu.py` runs the estimates natively, both vector files made again (300 + 320 rays, bit-exact) |
| E35 | `ao-raytrace.ts` "whose last bit depends on the CPU; correctly rounded here" | 0x18139e280, 0x181391fa0, 0x18139cd80, 0x180d3a7c0, 0x1803583e0, 0x180358780 | Bake Ambient Occlusion: the estimate, the sums' order, a hit at exactly the length counts, V_sincosf / V_powf, float32 strength; **partly closed**, [O]: rays go four to a packet, whose shared walk can test triangles a lone ray's would not, and Hammer traces each mesh in its local space (0x181395140), the port in world space |
| E36 | DECALS.md §5 "barycentric edges ≈ the rasterizer's one-pixel lines [I]" (also `wire-material.ts` "≈ the rasteriser's lines" and its [O] on DepthBiasClamp) | rendersystemdx11 0x180047420 (device vf 0xb0; tables 0x1803f3870 / 0x1803f3860), the default description materialsystem2 0x18000a250, csgo_tools_wireframe's RenderState vars | the decal layer and the wireframe overlay draw with the rasterizer's wireframe fill and the clamped slope bias (`materials/line-fill.ts`: WEBGL_polygon_mode, EXT_polygon_offset_clamp); the fragment test stays as a labelled browser fallback; `line-fill.test.ts`. Not seen in a browser |
| E37 | TOOLBAR.md App. E §7 item 1 "A Transform listener that changed the mesh … [I] Nothing to port" | CMapNode::Transform 0x180856bb0; slot 0x58 of every class with CBaseHelper in its RTTI hierarchy (8 bodies: 0x18011d270, 0x180b68040, 0x1807efe30, 0x1807f8db0, 0x1800c5850, 0x1800c7c00, 0x1802b4c80, 0x1803d2b50), 0x180bffda0, 0x18083e7b0 | none changes a mesh, but 0x180b68040 (`overlay`, `lodhint`) changes the entity: scaling an env_decal multiplies width / height / depth and sets the scales back to 1. The port left the scale in `scales`; `ortho-volume-scale.ts`, `ortho-volume-scale.test.ts` |
| E38 | `wire-layers.ts:59` "A material whose parameters are not known (yet): an opaque one-sided csgo draw [I]" | materialsystem2 0x1800022f0 ("VMatError" = materials/error.vmat), resourcesystem 0x180008220, error.vfx's MODES (Default only, csgo and core) | a missing material draws no wireframe lines (it drew as an opaque csgo one); one still being fetched draws none until it is known; a server that is down is asked again. Parts are found by material, their triangles kept: `wire-class-cache.test.ts` |
| E39 | `translate.ts:91` "the pass draws depth alone [I: no known combo is such a pair …]" | every Depth mode program of the csgo and core shaders (`tools/re/shader_interface`: 583 interface pairs, 18 without a match, each in a shader with a geometry program) | no such pair exists for a draw without a geometry program: the fallback is gone, a pair without a match is an error; test in `named-textures.test.ts`; SHADERS.md §"Depth mode pairs" |
| E40 | PARTICLES.md 670 and `pet-scene-settings.ts:26` "what draws them": PET's Render Wireframe layers and ToolsVis modes (one question, two markers) | particles 20261124 0x18001d250 / 0x18001c440 / 0x180042060 and the renderers' vf 0x120 (0x1802c9e70, 0x1802c23e0, 0x1802d7b60); pet 20261124 0x1803e3490 / 0x1803e2a60 / 0x1803f1660 / 0x1803b7ba0; client 20261124 0x181204b40 / 0x1811ec180; the stored states and rules of spritecard_vulkan_50_{vs,ps}.vcs | ported: `spritecard-looks.ts`, `use-particle-looks.ts`, `pet-view-mode.ts`, `PetCs2Part.tsx`, `PetWirePart.tsx`, `tool-scene-pipeline.ts`; F_REVERSE_DEPTH's Greater state added (with depth write for an opaque rope, second check); TOOLS_VIS.md "Tool scenes". Not run in a browser |
| E41 | untagged: `combos.ts applyModeRules` parsed the .vfx rule text and asked all but one condition of a Requires | the ExtraRuleData thresholds of every csgo shader's static rules (most 1; csgo_lightmappedgeneric 2 of 3, post_process 3 of 4) | `resolveStatics` runs the compiled rules (thumbsrv `/shaderinfo` staticRules); over every csgo shader × 5 modes × feature pairs 17,328 combos unchanged, 214 that had no program now resolve. Needs thumbsrv restarted with this code (AnswerVersion 4: the disk cache would keep the old answers) |

E32–E35 were notes of a known difference without the [I] tag.

Wrong or missing in the port, found with E28–E31 and fixed (no marker, not counted): kills go when the killing function
is done, in the DLL's slot order, or in order (+0x8c0 bit 8, `particle-order.ts`); the operators stop at 0 particles; +0x918
grows only for functions that ran and not for initializers; the start-up runs the pre-emission operators once and
`m_bRunOnce` only there; the load drops disabled (version ≥ 5), version-gated and non-GPU functions (`loadKeeps`; the note
"a disabled function still counts" in `cp-used-mask.ts` was wrong); attributes 32, 41, 42, 43, 48 are vectors; a rope's
alpha takes `m_nAlpha2Field`, its V is 0 with a texture sheet and closes at 0 at particle 0.

## Confirmed, no change of behaviour

| # | marker | what was read |
|---|---|---|
| C1 | `decal-material.ts:7`, DECALS.md §3 blend states | the shader files' state blocks |
| C2 | shadow compare sampler | LessEqual, filter 149, clamp |
| C3 | SHADERS.md instance record `_m7` | the LOD cross-fade factor (0x18007eb00, 0x180078170, 0x1800f3e28); 1 without a cross-fade |
| C4 | `thumb-view.ts:11` dynamic combos | 0x180079ec0, 0x1800d41a9: probe 1 (NeedsLightProbe), static cube 0 (no lighting origin) |
| C5 | `thumb-probe-volume.ts:11` atlas scale / bias and clamp | client 0x1802813c0 |
| C6 | `shader-programs.ts:26` dynamic combos of the lit views | Hammer's are 1; without a probe volume both programs give the same sum |
| C7 | `cs2-geometry.ts:3`, SHADERS.md §7.8 normal / tangent decode | the D_COMPRESSED_NORMALS_AND_TANGENTS 1 program's unpacking, run against VRF's over every packed normal (2^21 frames): 8e-7 at most, no sign differs |
| C8 | PARTICLE_RENDER.md §3 procedural path | particles 0x1800b14e6: gameinfo `Particles/EnableParticleShaderFeatureBranching`, "1" in CS2 |
| C9 | `toolscene-lighting/lighting-images.ts:50`, PET_LIGHTING.md §6 binning | the kernels only clear bits of records a cluster cannot reach (LIGHTS.md §1): one cluster gives the same sum |
| C10 | BUILD_TONEMAP_MISC.md §2.7 emissive and environment terms | the resolve multiplies the whole image by g_flToneMapScalarLinear; the lit csgo_* programs do not read it |
| C11 | BUILD_TONEMAP_MISC.md §2.7 PostProcessingEnabled | 0x180174d82-0x180174dd4 gates attribute 0xdeff7e36; the volume's own pass stays [O] |
| C12 | SHADERS.md §7.3 object attributes keep their defaults | the tokens occur only in client.dll's game entity code |
| C13 | SHADERS.md §7.3 BlueNoise's texture | client 0x1811ce180, 0x1811ca379 |
| C14 | SHADERS.md §7.4 AO proxy light attributes | one writer, client 0x1801df000, behind a game entity handle; position_2's attribute is 0x6f6213fd |
| C15 | `fog-cube.ts:63` a texture that does not decode | the engine has no such failure (only a resource that fails to load gives the error texture, rendersystemdx11 0x180071680); the branch is browser-only |
| C16 | SHADERS.md §7.8 TextureAverageColor | the vtex header's reflectivity (rendersystemdx11 0x18006bf90, 0x18006a7b0) |
| C17 | PET_LIGHTING.md §3 the key's CSM allocation | scenesystem 0x1801a3980, 0x1801a5c00, 0x18019eea0; and "Draw Shadows" reaches only reflection views |
| C18 | `csm-pass.ts:99` the culler of small casters | 0x1800f0460, already ported from (LIGHTS.md §8) |
| C19 | BUILD_RENDER.md CopyOutCompiledMap's ResourceSystem vf 0x70 | CResourceSystem::FrameUpdate 0x18001ba40 through 0x18001b970 |
| C20 | BUILD_RENDER.md CToolTextureCache vf0 | 0x181449f10 → 0x181449a60 removes the entry of each changed asset |
| C21 | SKYBOX.md selection stencil layers' camera | 0x180173970, 0x1801733a0, 0x1801730f0, 0x180173d60: no frustum override, the view's camera, as the port draws |
| C22 | SHADERS.md §7.6 CS2's depth convention | not reversed (rendersystemdx11 0x18003d047, no gameinfo key): the window depth is the same number in both |
| C23 | DECALS.md §3 PerView 0x138 / 0x13c / 0x150 "from use" | the writer scenesystem 0x1800e8e40 |
| C24 | ASSETBROWSER.md §4.2 "whether a UI control also calls vf 0x178" | yes: the Asset Browser settings' check box (assetbrowser 0x18004153c, 0x180041f38); interactive previews only |
| C25 | ASSETBROWSER.md §1.1 +0x58's role | the context asset (the map), whose mod masks the mods: assetbrowser 0x180028590 |
| C26 | ASSETBROWSER.md §1.1 +0x62's meaning | shows the mod hidden by default ("core" with HideCoreMod, which CS2 does not set): assetbrowser 0x180028795 |
| C27 | ASSETBROWSER.md §1.1 +0x68's role | the asset menu's custom command context, not an accept listener: assetbrowser 0x180048530 |
| C28 | ASSETBROWSER.md §1.2 the columns | six fixed titles: assetbrowser 0x180077720, 0x1802d74e8 |
| C29 | ASSETBROWSER.md §3 `tools.hide_in_hammer` | resourcecompiler (installed) 0x18010f602: every int, float and string attribute of a vmat is a searchable key |
| C30 | ASSETBROWSER.md §4 the "Open in" item's tool | assetbrowser 0x1800698be, toolframework2 0x18004c5f0, 0x18004c810 |
| C31 | ENTITIES.md §17 which world the Map Properties window edits | 0x1801f7b30, 0x180885640, 0x180931a90 (the port shows the root world only: open, MapPropertiesWindow.tsx) |
| C32 | ENTITIES.md §10.8 `door_helper`'s drawing | 0x1800f9f10; no CS2 class has it, nothing to port |
| C33 | APP.md §2 CHammerApp +0x98 / +0xe8 (the guess "layout / session manager" was wrong) | 0x1814810c0, 0x181496d50, 0x1809f4610, 0x1814972d7, 0x181498770, 0x1814e3790, 0x1814e3900: recent files + autosaves; base editor settings |
| C34 | APP.md §5 the bind phases 1 / 3 / 4 / 7 | all 6 calls of 0x18130d840 and all 13 of its thunk 0x1813061f0 |
| C35 | ENTITIES.md §6 `show_map_variables` | 0x1801593b9 = 0x1801277a0 |
| C36 | COLLISION_SUBDIV_UV.md §1.5 whether a table copy hands out the CollisionWireframe colours | none: byte scan of every reference to both tables, the 124 callees taking the settings object, 0x180846f80, 0x180848220 |
| C37 | COLLISION_SUBDIV_UV.md the hash's capacity against the allocator's rounding | tier0 20261112 / 20261124 run in-process: alloc, realloc, GetSize 0x1801342f0 exact at every size the hash asks for |
| C38 | ENTITY_UI.md SetParameterByEntity writes the targetname (not ported: the typed widget it sits in needs an input with `pulse_inparams`, which no installed .fgd has) | 0x18007b3c0, 0x180213350, 0x180ad0360, 0x180ad2200 |
| C39 | PARTICLE_RENDER.md §10, `trail-vertices.ts`, `rope-vertices.ts` zero-length segments not submitted | ropes: alpha 0 at both ends (0x180333300, `& 0xffffff`); trails that did not move: all four corners on one point (the radius is not 0): nothing drawn; the browser part is labelled |
| C40 | TOOLBAR.md UV Set "[I for the wiring]" | 0x1801c3ea0 (bind / unbind, 0x1801c5880 / 0x1801c57f0 with 0x1801c56e0), 0x1801c4720 (connect of `QMenu::aboutToShow` to 0x1801c52e0), 20261124 | the button text follows the event; the check marks are set when the menu opens, not by the event (note corrected). The port shows the same |

## Stale notes removed (the code they described had been replaced; not counted as closures)

- PET_LIGHTING.md §6 and PARTICLE_RENDER.md §8 barn m0: the records come from `scene-light-desc.ts` since 2026-12-18.
- HELPERS_LIGHTS.md §4: the three.js light rig's approximations ([I] × 3).
- PET_LIGHTING.md §9 ground plane: generic.vfx's own program runs since 2026-12-19.
- SHADERS.md §7.5 lighting buffers in ToolsVis mode 1, §7.6 unbound engine textures: both are bound now.
- SHADERS.md §7.9 the weapon stall's cause (measured in §7.9.1) and ANGLE's optimisation level (read in its source): browser
  facts, no Hammer behaviour.
- MESH.md §4 normals on scaled meshes: a CMapMesh's frame has no scales (E16).
- BUILD_RENDER.md: whether a vf82 caller sets bit 2 or 4 of node +0x380 (COLLISION_SUBDIV_UV.md had the answer).

## Narrowed, not closed

- ASSETBROWSER.md §4.1 / `thumbnail-look.ts` "the tint multiplies the albedo": read in the programs. A plain multiply in
  csgo_complex, _simple, _lightmappedgeneric (also × g_vLayer1Tint), _unlitgeneric, _static_overlay, _foliage, _weapon and
  _character; csgo_vertexlitgeneric weighs it by saturate(albedo alpha + g_flInverseBlendTint), csgo_environment and
  csgo_environment_blend by their masks. The material thumbnail does not weigh it.

- PET_LIGHTING.md §8 sprite layer: a renderer without `m_bUseMixedResolutionRendering` draws in the main layer
  (particles 0x1802be8d0) [D]; one with it also draws in client 0x1811e8fb0's layers, not ported [O].

- DynamicAmbientOcclusion is the AO proxy pass (client 0x1811d3e50, gameinfo AmbientOcclusionProxies); no tool but SFM makes a proxy, so it stays white in Hammer (SHADERS.md §7.4.1).
- A map's own baked light probe volumes and cubemaps are drawn by Hammer (client tool objects): ported 2026-12-24 / 25, LIGHTS.md §14 and §15.

## Second check (2026-12-23)

Each row read again from the binaries. "Holds" = the named code says what the row says and the port does it.

| # | verdict | what was read, and what is left |
|---|---|---|
| E1 | holds | csgo_complex's sampler variables; the slot numbers' states were taken from the first pass |
| E2 | incomplete, fixed | 0x1800e8e40 and its caller 0x1800e9750: PerView 0x270 `g_vWireframeColor` (1, 1, 1, 1) was missing, and the spritecard fill passed no sample count. Not written by the port: 0x110, 0x190, 0x1e0, 0x210, 0x230 (SHADERS.md §7.6) |
| E3 | holds | client 0x1801e5e40, scenesystem 0x1801b0fb0. The record's +0x6c flags (client 0x180231420) are not written; csgo_complex does not read them |
| E4 | holds | client 0x180230d50, 0x180224750, 0x1801849d0 |
| E5 | holds | 0x1801af7b0, 0x18019c5d0 |
| E6 | holds | 0x1801b0fb0, 0x1801af7b0, 0x18023a740, 0x1802823a0 |
| E7 | holds | 0x1802813c0, 0x180274fc0 |
| E8 | holds | 0x1801af7b0 |
| E9 | holds | client 0x1811ec5fc, 0x1811fa6fc, 0x1811ec8a7, 0x18120ad13 |
| E10 | holds | browser-only; `entityModel` reads the `model` key only |
| E11 | holds | 0x1801b2450 |
| E12 | holds | hammer 0x180886560, 0x181442440, 0x18016e5f0, 0x180177b60, 0x1801773f0, 0x180173d60, scenesystem 0x180148e80, vf78 of barn 0x1808063d0 and environment 0x1807dace0 lights; rect 0x180808c80, omni 0x18080b5f0 and external maps 0x180a26320 not read again |
| E13 | holds | client 0x181215e80, 0x1811ec180, 0x18120c060, histogram_cs in its three modes |
| E14 | holds | the same pass; still not tried in a browser |
| E15 | holds | client 0x1811dd535-0x1811dd6b0; 0x4cf0d039 occurs in no tool DLL |
| E16 | holds | CMapMesh vtables, 0x1809a2670, 0x1809eb280, 0x1808f8cb6, 0x180ab2510; "only reader of +0xb8" not searched again |
| E17 | holds | 0x1810aa0c0, 0x18009d960, 0x1813ed540 |
| E18 | holds | client 0x1811d63e0 |
| E19 | holds | client 0x1811dee8e, 0x1811def2e, scenesystem 0x18010c730, 0x18010f4e0, 0x1800f3b10, counter 0x180923edc. Skies made in one update have no fixed order |
| E20 | holds | client 0x18121a310; hammer 0x1801773f0 writes 0 only with the worklight on and else leaves it unset (0): comment fixed |
| E21 | holds | assetpreview 0x180025a50, 0x1806da5a0, 0x1806cb700, 0x1806a06d0. Cloth models stay [O] |
| E22 | incomplete, fixed | assetbrowser 0x18004e8a0, 0x18006ffa0: the two filters are parsed apart; the port joined them, so "a \| b" in the line escaped the tab's filter |
| E23 | holds | assetbrowser 0x18006f020, 0x18006f3b0, 0x18003e160, 0x18003e270, 0x18013bfd0 |
| E24 | incomplete, fixed | assetbrowser 0x18006f560, 0x18004da70, 0x180011d18: the picker's text came back on every later open of the browser, not only after Browse |
| E25 | incomplete, fixed | hammer 0x18034c4c0, 0x18034ae00, 0x180865690, 0x181412b60, the view's base render mode 0x18016e4d0: targets, world box, colour, depth and 2D views are right; with no paint mode (tool+0x258 = -1) Hammer draws neither the boxes nor the face / edge / vertex sets, the port did |
| E26 | holds for the question; two gaps beside it | materialsystem2 0x180060830, 0x180061580, 0x18004aba0, 0x18006b850. Every map-view text is left-aligned; the centred / right offsets (0x180061760) are not ported. Not ported either (UI.md "Viewport text") [O]: characters 0x7f and 0x80-0x9f, and 0x18143c7d0's culling |
| E27 | holds | 0x1808fb591, 0x180b94f48, 0x1814309e0; UVs, normals, tangents, plain lines and points undeformed |
| E28 | holds | 0x1802d9a50, 0x18001e530, 0x1800c2460 |
| E29 | holds | 0x1802dac58, 0x1802d7be0, the two writers |
| E30 | holds | 0x1802d8940, the schema offsets 0x34e8-0x3500 |
| E31 | incomplete, fixed | the bookkeeping matches (recount, step, emission, vf 0xf0 of some 33 classes; 0x180208070 and 0x1800ed480 not compared). The writers beside it did not: the alpha scale counts twice (0x180334153, 0x180334350) and colours round to nearest (cvtps2dq), in the trail writer 0x18032b180 too; the trail's minimum length wins over the maximum and its ε is FLT_EPSILON (0x18034bd9b-0x18034bdc1) |
| E32 | holds | 0x1809be73c-0x1809be955 whole |
| E33 | holds | scenesystem 0x18004c390, every instruction |
| E34 | holds | `trace-lanes.ts` against 0x18139e280 / 0x181395140; `trace_emu.py` runs the estimates natively; both vector tests pass. The vectors were not made again; the estimate tables are the one CPU's they were taken from |
| E35 | **downgraded: partly closed** | solver 0x180d3a7c0, 0x1803583e0, 0x180358780, 0x18139cd80 and the leaf test match. Fixed: the float32 limits 1e-10 / 1e-17 / 1e17 and the double normalise 0x180bfcdf0 for tiny normals. Left [O]: Hammer traces each mesh as an instance in its local space (mode 1, 0x181395140), the port in world space; and the packets' shared walk. So a grazing ray is not bit-exact |
| E36 | code holds, not seen in a browser | rendersystemdx11 0x180047420 and its tables, materialsystem2 0x18000a250; the RenderState values were taken from WIRE_OVERLAY.md §3 |
| E37 | holds, one detail fixed | the 8 bodies found again over the RTTI (each read; none touches a mesh), 0x180856bb0, 0x180895c10, 0x18083e7b0. 0x180bffda0 tests the matrix's rows, the port tested its columns: no difference for the scale gizmos' matrices, which are symmetric |
| E38 | holds | materialsystem2 0x1800022f0, resourcesystem 0x180008220 (a failed resource takes its type's error data, +0x20); error.vfx (csgo and core, features file read) has the Default mode only |
| E39 | holds | the tool read and run again: 583 pairs, 18 without a match, all in shaders with a geometry program |
| E40 | layers and modes hold, one state fixed | read again: 0x1803f1660 (four layers, their bits, depth 1 / 0 / 0 / 0), 0x18001d250 and 0x180042060 (0x80, 0x1000 and the required bits), the three vf 0x120 bodies, client 0x181204b40 (order: complexity, then ToolsVisMode) and 0x1811ec180 (post in modes 0, 2, 3, 4), the stored states of every spritecard and sky pixel combo. Fixed: S_REVERSE_DEPTH with S_OPAQUE stores depth write **on**; the row had "no write" for every combo, so an opaque rope with reversed z did not write depth (`render-state.ts`). Not run in a browser |
| E41 | evaluation holds, delivery fixed | materialsystem2 0x1800a59f0, line by line: methods 1 / 2 / 3, −1 = nonzero, the clears, 100 passes; 0x180013cb0 (feature values, clamp to the range), no csgo or core shader uses its source types 8 / 9 (feature == / != a value). `ShaderService.cs Rules` passes the fields 0x1800a59f0 reads. Fixed: the answer's shape changed without a bump of `AnswerVersion`, so a restarted thumbsrv would have served cached answers without `staticRules` and no rule would have run. The 17,328 / 214 sweep was not repeated |
| C1 | holds | csgo_projected_decals' state variables, D3D blend table 0x1803f3820 (12 = SRC1_COLOR); the stored render states of all 256 combinations decoded again on 2026-12-24: source / destination 4 / 5, 8 / 2, 1 / 4, 1 / 12 for S_BLEND_MODE 0..3 (SrcAlpha / InvSrcAlpha, DestColor / SrcColor, One / SrcAlpha, One / Src1Color), alpha 4 / 5, operation Add, write mask 7 (RGB): DECALS.md §3 |
| C2 | not repeated | the sampler's variable was seen, its state (LessEqual, 149) not decoded again |
| C3 | holds | 0x180078170 (+0x3c, +0x54 = 1.0), 0x1800784ae |
| C4 | holds | 0x180078b29 (bit 41 -> 0x40); the static cube half not read again |
| C5 | holds | client 0x1802813c0 |
| C6 | holds | csgo_complex's two lit programs (D_BAKED_LIGHTING_FROM_PROBE 0 / 1, static 5120) read side by side: with no probe volume the loops leave weight 0, irradiance 0 and occlusion 0, so the sky rows count whole (× (1 − 0)) and the sun's factor is 1 − 0 |
| C7 | holds | the comparison run again on 2026-12-24 over 2,097,152 packed values: largest difference 4.9e-7 (normal) and 7.8e-7 (tangent), no sign differs |
| C8 | holds | particles 0x1800b14c5, csgo/gameinfo.gi line 681 |
| C9 | not repeated | an argument from LIGHTS.md §1 |
| C10 | conclusion holds, reason wrong, fixed | the lit csgo_* pixel programs do not read PerView 0x120; the resolve applies it to the whole image (BUILD_TONEMAP_MISC.md §2.7) |
| C11 | holds | the address was wrong: 0x180174d82-0x180174dd4, 0x180174df5 |
| C12 | holds | ten tokens and names searched in all DLLs: client.dll only |
| C13 | holds | client 0x1811ce180, 0x1811ca379 |
| C14 | holds | all seven tokens in client and scenesystem only; one call of 0x1801df000 (0x1811ddef1); handle 0x1821bb590's references |
| C15 | holds | rendersystemdx11 0x180071680: a resource that fails to load is the one failure; row reworded |
| C16 | holds | 0x18006a7b0; the copy at 0x18006a8f9 not read again |
| C17 | holds | 0x1801a3980 calls 0x1801a5c00 before the barn list; drawshadows 0x958fd22c is read at 0x1800ec0a5 and 0x1800ecbf0 (one function), client only writes it |
| C18 | holds | 0x1800f0460 in part |
| C19 | holds | resourcesystem 0x18001b970 (budget 10,000,000) |
| C20 | holds | 0x181449f10 is the one caller of 0x181449a60 |
| C21 | holds | 0x180173970, 0x1801733a0 (wind attributes), 0x1801730f0 (depth-stencil state) |
| C22 | holds | "RenderSystem/UseReverseDepth" default 0 at 0x18003d03a; no gameinfo of core, csgo or csgo_lv has the key; scenesystem 0x1800e5ec3 only copies the device's answer |
| C23 | holds | with E2 |
| C24 | holds | assetbrowser 0x18004153c, 0x180041f38 |
| C25 | holds | assetbrowser 0x180028590 |
| C26 | holds | the name occurs in assetbrowser only and in no gameinfo |
| C27 | holds | the page's +0x328: written at 0x18004228f and 0x18004ea4a, read at 0x1800485fa |
| C28 | holds | six titles at 0x1802d74e8; the stale gap line is gone |
| C29 | conclusion holds, reason wrong, fixed | the named loop is the `ToolAttributes` group's; the other groups go through the compiled lists (0x1801106df, 0x180111ba0, 0x180111ca4, 0x180111fd6), vectors make no key |
| C30 | holds | assetbrowser 0x1800698be, toolframework2 0x18004c5f0 |
| C31 | holds | 0x1801f7b30, 0x180885640, 0x180931a90 |
| C32 | holds | 0x1800f9f10 whole; no installed .fgd names door_helper |
| C33 | holds | 0x1814810e2, 0x181496d50, 0x1809f4610 and the key strings |
| C34 | holds | all 6 + 13 call sites found again with a byte scan, each phase argument read |
| C35 | holds | 0x1801593b9 = 0x1801277a0 |
| C36 | holds | every rip-relative reference to 0x1824c9590-0x1824c96c8: none to the two entries, no `lea` or 16-byte move inside the tables |
| C37 | holds | hammer 0x180834a70, 0x1800bf810; tier0 20261124 measured again in-process: alloc and realloc give exactly the asked size for both slot sizes, 32 to 524,288 slots |
| C38 | holds, reason corrected | the picker shows when 0x180ad0360 finds kind 1: a type 0x18128e010 does not list, or targets whose types differ. The whole typed widget needs an **input** with `pulse_inparams` (0x180ad0620), which no installed .fgd has; `point_pulse` graphs are the other source and no .fgd declares that class. ENTITY_UI.md corrected |
| C39 | conclusion holds, reason wrong for trails, fixed | ropes: alpha 0. Trails: the radius is not 0 (minimum length, ε); the four corners fall on one point. The port's guard let such trails through |
| C40 | holds | 20261124: 0x1801c454e / 0x1801c456c register 0x1801c56e0, 0x1801c420a / 0x1801c4228 take it off; 0x1801c52e0's one reference is 0x1801c4bf3, in the constructor's connect |

## Audit (2026-12-23)

A third reader went over the second check's reservations. Read again and **settled**:

| # | what was read |
|---|---|
| E1, C2 | the slot numbers too: `g_sCookieSampler` is slot 3, `g_sTrilinearWrap` 8, `g_tShadowDepthBufferCmpSampler` 11. In csgo_complex, csgo_environment and csgo_simple (101 static combos, every dynamic one) slot 3 gets AddressU / V / W 3, BorderColor 0, Filter 20; slot 8 AddressU / V 0, Filter 21; slot 11 AddressU / V 2, ComparisonFunc 3, Filter 149 |
| E3, E6, E7 | client 0x1801e5e40 and 0x18023a740 (both objects' colour is 1, 1, 1 at +0x70), 0x1802823a0: box_mins / box_maxs default -72 / 72, and no fade key among its strings |
| E12 | the rect (0x180808c80) and omni (0x18080b5f0) helpers make a light when the node is visible, enabled (+0x9c) and one of the three shares 0x180802d20 / 0x180802fa0 / 0x1808046c0 is not 0, as `hasSceneLight` has it. External maps: 0x180a26320 → 0x180a9cda0 takes a loaded map (+0x16b0) with a shown reference and leaves out type 1 (the 3D skybox) for this world |
| E31 | 0x180208070 and 0x1800ed480 agree with `attribute-writes.ts` |
| E36 | csgo_tools_wireframe's own state variables: FillMode 1, CullMode by F_RENDER_BACKFACES, SlopeScaleDepthBias -0.5, DepthBiasClamp -0.0005, stencil on, func 5, ref 1 |

**Moved to narrowed** (no longer counted):

| # | what is left |
|---|---|
| E2 | PerView 0x110, 0x190, 0x1e0, 0x210, 0x230 are not written; programs read 0x1e0 (generic) and 0x210 (spritecard's refraction); see I_CLOSED_G28_VIEW.md |
| E11 | the engine uploads every record; the port's uniform block stops at 64 barn lights; see I_CLOSED_G28_VIEW.md |
| E16 | the answer for the draw holds. "Only the collision build reads +0xb8" does **not**: CMapPoint vf 0xb0 (0x1809eb2d0) multiplies the frame by the scales when vf 0xd8 is true, and both are the same bodies in CMapMesh. Its 84 call sites in Hammer's own code were not followed, so which of them get a mesh is unknown |
| E21 | a cloth model's bounds in a thumbnail [O]; see I_CLOSED_G28_VIEW.md |
| E26 | the glyph quads of 0x7f and 0x80-0x9f, characters outside 32..126 ('?' in the port), and the culling 0x18143c7d0; see I_CLOSED_G28_VIEW.md |

Still true of E9, E10, E14, E15, E25, E27, E36, E38 and E40: read and ported, not looked at in a browser. E41's sweep was not repeated (it is
not counted).
## Narrowed rows, continued (2026-12-23)
This section replaces what the rows above say about these items.

| # | result | decided by | port |
| --- | --- | --- | --- |
| E35 | closed [D] here, **narrowed** by the second check below (not counted) | solver 0x180d3a7c0; stream 0x18139cd80 / 0x18139d3a0, packet 0x18139de80, walks 0x181390c10, 0x181394130, 0x181385cb0, 0x181398910; environment 0x180351f00, 0x181396d50, 0x1813982d0; mesh flags 0x1808f08c0; smart prop instances 0x1809ea2a0, 0x1809e7ee0, 0x1809e7d40 | `smart-props/rt-packet.ts` (the walk), `paint/ao-environment.ts` (meshes as instances in their own space; the document world with its models, cables, prefab worlds and smart prop parts), `smart-props/instance-trace-env.ts`. The solver job's floats are the dll's bit for bit (`ao_emu.py`, 800 corners) |

Found on the way, both fixed: with trace mode "world" only meshes occluded, hidden ones too (Hammer: every raytrace provider,
nothing that does not show); a mesh with `disableShadows` 1 occluded (Hammer: its environment's 0x8000 is in the mask).
Named limits [browser]: the bake's world lists its providers in document order, as a freshly loaded map has them. Hammer's list
after a session's edits can be in another order, which shapes the instance tree; only a ray on a triangle's very edge can tell
(2 of 24,266 rays aimed at edges and corners differed between a packet and a ray alone). A model or a prefab map still
loading is waited for.

## E35, checked again (2026-12-24)

Holds for trace mode 0 and for a map as loaded: 258 more corners of the solver job, on map-like worlds the first run did not have
(`tools/re/smartprops/ao_map_emu.py`; `ao-solver.map.vectors.json` keeps 42), equal the dll's floats. V_sincosf is answered from the port's own
table in both runs, so its bits rest on `crt-sincosf.test.ts`. **Narrowed part**: trace mode 1 on an edited map, where Hammer's order of
instances with equal box centres depends on the edits' history and on heap addresses (world-order.ts); the port builds the world in
document order.

## Bug check (2026-12-24, branch bugcheck-render)

Two gaps in the port beside rows whose reversing holds:
- E12: an entity whose class became `light_*` kept the kind `entity`, so it was no scene light until the map was loaded again
  (`entities/set-class.ts` now sets the kind); one that stopped being a light left its sun in the lighting
  (`map-lights/light-changes.ts`, `unlit-map.ts`, `scene-lights.ts`).
- E18 / E19: an edit of the shown sky's tint, angles or fog only wrote uniforms, which a still view's partial redraw does not
  see; `SkyboxSky.tsx` now asks for a whole redraw.

## Bug check, second reader (2026-12-24, branch bugcheck-render2)

- E12: the omni helper makes no scene light for a colour x units within 0.01 of black in every channel (0x18080b5f0; barn and rect
  have no such test), so a map with only such a light is unlit (`light-params.ts` darkOmni). Beside it: `brightnessscale` changed an
  omni or rect light in the views; only a barn's description reads it (`light-entity.ts` barnLightDescs, HELPERS_LIGHTS.md §4.1).
- E12: a node's `kind` was `light` only for a class typed in lower case, and the smart prop bake and entity creation had their own
  rule. `lib/vmap/entity-kind.ts` is the one rule now, case-blind as CGameData::FindClass (0x1806ab1f0 -> 0x1806aa420).
- E13: right as it is. The client (0x181215e80) divides the dispatch by 3 on vendor 0x8086 and by 1 on any other; the shader
  loops over 3 x 3 pixels, so both count each pixel once. A page needs no vendor.
- E18 / E19: the whole redraw above came for any edit that gave the sky new objects; it now follows the values that draw
  (`view-sky.ts` skyLook).
- E41: the engine clamps each feature to its range before the combo rules (materialsystem2 0x180014330: the low byte, unsigned, to
  the bytes +0x86 / +0x87); ported (`lib/vfx/combos.ts` featureValues). 38 of 24,009 materials have a value out of range
  (23 of them csgo_environment_blend with F_BLEND_BY_FACING_DIRECTION_2 2), none gets another program by it. The features' **own
  rules** (0x180014800 -> 0x1800a5bd0: the records at shader +0x450, over the clamped bytes in place, before any program's rules) are
  ported too since branch bugcheck-g24: `featureValues(features, ints, featureRules)`; thumbsrv's /shaderinfo sends `featureRules`
  (shader answer version 5; an older server sends none and nothing changes). 7 shipped materials break one. The render state,
  the attributes and the variable expressions read the resulting values (0x18009cae0 opcode 0x1a, context +0x20; SHADERS.md §7.11.1).
  The attributes read them too (`shader-attributes.ts` modeInts): `data/shader_attributes.json` holds each shader's `features` (ranges and
  rules) since 2026-12-24, made by tools/re/shader_attrs' "X" lines; everything else in the file came out as before.
- Overlays, no row: deleting the overlay a view mode swap waited for left the others in the old mode (`overlay-looks.ts` release).

## Bug check, third reader (2026-12-24, branch bugcheck-g24)

Read again, nothing to change: C12 (the tokens are in client.dll only; `BloodDefaultColor` 0x33d19ae8, `LastDecalTime` 0x38f5d591,
`FrostState` 0xc7f65bac, `RainExposureToSkyWetness` 0x0f592812, `SpawnInvulnerability` 0x244ec9b0), C14 (all seven tokens: client and
scenesystem only), C29 (resourcecompiler 0x1801103ff-0x18011054b, 0x1801106df, 0x180111ba0, 0x180111ca4, 0x180111fd6), C30 (the first part
of assetbrowser 0x1800698be, toolframework2 0x18004c5f0 and 0x18004c810), C39 (0x180333300: `& 0xffffff` on both colours), E31's stream
set-up 0x18003d9c0 (a stream nobody writes points at the constant block with step 0), E40 (pet 0x1803e3490: the mode of +0x2940 is laid over the view's attributes
by 0x1803e2a60, a plain merge of attribute lists). C10: the forward programs of csgo_complex, csgo_environment, csgo_foliage and
csgo_vertexlitgeneric, one static combo each, read one PerView float, environment's time.

Not repeated: C1's blend blocks, C6, C7, E39 (they need shader dumps, which waited in the job queue); C9 is the argument of LIGHTS.md §1.

## Recheck of E16 and E35 (2026-12-24, branch recheck-g26)

**E16: closed in round two; two readers of the scaled frame do get a mesh.** CMapPoint slot 22 0x1809eb2d0 (vf 0xb0) and its inverse, slot 23
0x1809eb320, use the scales when slot 27 is true. It is false only for CMapSmartProp, CMapBox, CImagePlaneNode, CMapCordon and
CMapTerrain, so a mesh is scaled there. The call sites followed:
- CMapNode::vf227 0x180855520 hands the scaled matrix to the triangle gather vf191 0x1808ee080, used by static overlays (0x180b9f61f, 0x180b9fe7e)
  and detail props (0x180b7fcaf). Its test of the node's box uses the frame without scales (vf 0xa0).
- The Thicken record 0x1803bff60: +0x6ac8 is the length of the clone's scaled world box, which the drag step reads (MESH.md).
- The Face Bevel record 0x18032c500 stores the same length; no reader of it was found.
- Not a mesh: 0x18015aac0, 0x18015dd80, 0x1808a45b0.

Port change: **made on g27-all**, by `overlay-triangles.ts` `targetMatrix` and `thicken/record-size.ts`; the note in `mesh-node-scales.ts` names the sites
(2026-12-24, 0x180855520 read again: vf 0xa0 for the box test, vf 0xb0 handed to vf191 0x1808ee080). As it was asked for: it matters only for a mesh whose file has scales
other than 1: `overlay-projection.ts` gathers the target's triangles from `collisionMesh(mesh, props)` and keeps the node box test unscaled;
`thicken-tool.ts` takes `diag` from the bounds of `collisionMesh(base, props)`; the [O] note in `mesh-node-scales.ts` then names these sites.
Before it, an overlay on such a mesh was projected on the unscaled faces.
Left: the node behind 0x180b8e140, 0x180b65934 and 0x180b65bec, and every call site of slot 23. Answered in round two below.

**E35, trace mode 1: stays narrowed, and the reason is right.** Read 0x180b69520, 0x18139a630, 0x18139a7e0 and 0x1809312e0.
`smart-props/world-order.ts` does what they do: missing placements appended, surplus ones removed from the last down, each slot rewritten in place, a
removal swaps the list's last instance into the hole, prefab worlds after their parent. 0x1809312e0 walks the pending providers by hash
slot, and the key is the provider's address, so the order of providers flushed together differs from run to run of Hammer itself. No reading
of the binary can give one answer. The bake's own world is built in document order, as a freshly loaded map has it.

Still without a second reading: C1's blend blocks, C6 and C7 (C2, C9 and E39: round two below; C2 also in I_CLOSED_G29_CODE.md).

## Recheck, round two: E16 and C9 (2026-12-24, branch recheck-g26)

**E16: closed; the port change above is on g27-all.**
- 0x180b8e140 is the frame of a baked lighting target: CBakedLightingTargetMesh vf3 0x180befc5c and vf4 0x180befe53, ...Model 0x180bf095f and 0x180bf0cc0,
  ...StaticOverlay 0x180bf19f0 and 0x180bf1a90, and 0x1808aac53 for env_light_probe_volume. So the light bake takes a mesh with its scales. The port bakes no light.
- 0x180b65934 and 0x180b65bec are CMapLocator vf2 and vf0: never a mesh.
- Slot 23: the 192 indirect calls at +0xb8 and the 27 places that load it and call later were listed; there is no direct call. Those with a matrix to fill are 0x18015ad06 and
  0x18015b0b6 (prop_dynamic's parent, not a mesh) and 0x180855a7d in CMapNode::vf227 under flag 0x40, the inverse that belongs to the scaled frame named
  above. The others take no argument or have a global interface as receiver.

**C9: holds, now read instead of argued.** Both kernels were dumped from CS2's shaders (`--shader-src compute_tile_cullbits`, `compute_depthbin_cullbits`), and the CPU half was read in
scenesystem 20261124: 0x1801b2850, 0x1801ad810, 0x1801aa3f0, 0x1801abf30, the end of 0x1801aac90, 0x1801acd50, the start of 0x1801ace50, 0x1801aa270, 0x1804a3ca0,
0x1804a4ed0, 0x1804a4ee0.
- The tile kernel tests a tile at its centre only, against the rect, an ellipse and two sets of silhouette planes. That is safe because the silhouette is grown first: 0x1801aac90 adds the
  tile's rectangle (+-tile / width, +-tile / height, tile = view +0xf370 from lb_tile_pixels, default 8) to the projected outline, 0x1801ad810 adds a quarter of a pixel's
  half diagonal, the rect is widened by the same tile, and the ellipse test adds its slope times half a tile.
- The outline is that of the light's own clip volume (the eight corners at 0x1805fe380 through the record's inverse matrix), with the clip box as the second set. A light flagged
  +0xed bit 0 gets a sphere with radius -m3.x / m3.y, exactly where the range fade reaches 0. A directional light without bounds gets no planes and the whole depth range.
- The depth kernel keeps a record when its depth range, widened by 0.001, meets the slice (lb_bin_slices, default 0x2000).
- So a cleared bit always belongs to a light that adds nothing there, and one cluster gives the same sum.
For LIGHTS.md §1 (other branches' file): replace the last sentence, "[W: the kernels' bytecode ...]", by "[D 2026-12-24: both kernels read, I_CLOSED_G26_ENGINE.md, round two]".
One limit outside the row: Hammer keeps at most 0x13b (315) barn lights a view (0x1801a9410); the port's 64 are E11.

## Recheck, round two: C2 and E39 (2026-12-25, branch recheck-g26)

**C2: closed, holds.** Read from csgo_complex's pixel program (shaders_vulkan, static combo 5120), this time with the link between the name and the
state. A SamplerIndex variable stores its state slot in the field VRF calls `ExtConstantBufferId`: `g_tShadowDepthBufferCmpSampler` 11. The static
combo writes slot 11's states (`Dest` 11): AddressU and AddressV 2 (clamp), ComparisonFunc 3 (LessEqual), Filter 149 (comparison, linear); AddressW
is not written. The first dynamic combo's list has the same four. In the decompiled program every shadow compare reads through this sampler and
no other. The other seven agree with SHADERS.md §7.7.1: `g_sBilinearClamp` 1, `g_sCookieSampler` 3, `g_sPointClamp` 4, `g_sTrilinearClamp` 7,
`g_sTrilinearWrap` 8, `g_sUserConfig` 9, `g_sUserConfigAllowGlobalMipBias` 10. (Their own `Dest`, 15 to 25, is the place in `_Globals_`, not the slot.)

**E39: closed, holds.** `tools/re/shader_interface` run again over the csgo and core shaders: 583 interface pairs, 18 without a match, in
lpv_debug_grid, tools_wireframe, visualize_physics (csgo and core), test, tools_sprite and visualize_cloth (core). Each has a geometry program.
