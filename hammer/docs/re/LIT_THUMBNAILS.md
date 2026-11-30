# Lit material thumbnails: the whole record (2026-11-29 … 2026-12-01)

This is the master log of the lit material thumbnail port: every reversing finding, the capture method, how each rule
reached the browser, where things stand, and what is left. The detailed rules live in their topic docs:

- ASSETBROWSER.md §4.1: the thumbnail pipeline, the scene, the camera, the cache, the RMS tables.
- SHADERS.md §7.10–7.12: the lit forward path, baked light, envmaps, combos, the full thumbnail pass.
- THUMBNAIL_RE_SITES.md: the three decompiled code sites (ClearColor, the envmap normalization, the background map
  loader) and the `time()` clock, with disassembly.

Tags as everywhere in docs/re: [D] read in decompiled or disassembled code, [C] measured in a RenderDoc capture of
Hammer's own render, [I] inferred.

Goal: the browser's thumbnail of a material equals the one Hammer stores in `tools_thumbnail_cache.sqlite3`, pixel for
pixel. "No gaps": every item ends implemented and verified, or proven impossible with evidence.

---

## 1. How Hammer makes a material thumbnail (summary of the RE)

The full text is in ASSETBROWSER.md §4.1. In short:

| step | code [D] | finding |
|---|---|---|
| per asset type | assetpreview `FUN_180706490` | vcompmat: the stored PNG; econ item: its `asset_thumbnail`; vmat and vmdl are rendered |
| render | `FUN_180025f20(gen, asset, 256, 256, RGB888)` | CToolScene, node and rig, two ticks of 0.1 s, camera fit, one frame with readback (`FUN_1806c4810`) |
| vmat scene | `FUN_18001b230` → CToolSceneMaterialPreview `FUN_1806d04a0` | rig type 2 MATERIAL_THUMBNAIL; `Sky` → sky node; `PreviewModel` .vmdl → shape 3 on the model; Decal / UI / layer-blend modes |
| plane | `FUN_1806d3b80` → `FUN_1806d2590` / `FUN_1806d1590` | 21 × 21 grid, (0,0)–(32, 32·h/w), z = 1 at draw time [C]; `MaterialEditorPreviewRectangle*` overrides |
| camera | `FUN_1806da5a0` fit mode 2 | FOV 30° horizontal, near 5, far 20000, down −Z; eye (16, 16, 60.7128) [C] |
| light rig | csgo/pak01 `toolscenelightrigs.vdata` (overrides core's) | MaterialThumbnail has **no** lights, background (57,57,57), exposure off, `m_BackgroundMap = maps/editor/toolscene_thumbnail.vmap` |
| background map loader | `CLightingControlRig::UpdateBackgroundMap` 0x1806e05b0 ← ApplyRig 0x1806df1c0 ← ReloadLightRigConfig 0x1806e0270 | node from `g_pToolSceneNodeFactory` (0x182f9a148) vf 0x58, map loaded with vf 1, kept at this+0x18f0 |
| clear | assetpreview `FUN_1806c51d0` (c/255), `FUN_1806c1980` (ClearColor 0x3bd56002); client `FUN_1811fc6c0` (layer setup `FUN_1811d9d30`) | HDR clear = SrgbGammaToLinear(57/255) = 0.0409152; the hash is matched by SIMD compare, so plain constant searches missed it |
| envmap term | client `FUN_180230d50` (writes envmap object +0x2d0), `FUN_180224750` (length) | (−k·l3, −k·l1, k·l2, 0.282095·l0), k = 0.325735 = Y1·2/3, then xyz × 0.99·w / ‖v‖₄; matches the capture to every digit |
| clock | materialsystem2 VfxEval `time` 0x18009b630 → scenesystem vtbl slot 0x468 (+0x1364); writer slot 0xc8 `FUN_1800fc550`; assetpreview passes FLT_MAX at 0x1806c4afd | `time()` and g_flRealTime are `Plat_FloatTime()`, the process uptime; g_flGameTime is the previous render's real time [C] |
| post | client CRenderingPipelineCsgo; materialsystem2 0x180056df0 | resolve → histogram → bloom → post_process (Hable filmic defaults), sRGB in shader math, B8G8R8A8 target |
| readback | interactive path `FUN_180706490` | cache byte = round(255·(b/255)^(1/2.2)) of the post byte b; the batch path (`AssetPreviewSystem_001` GenerateThumbnails, vtable 0x1b8, `FUN_180024890`) stores b itself |

Binaries: assetpreview.dll 20261124 (scratch Ghidra), scenesystem 20261015 (ReVa) / 20261124, client 20261015 (ReVa)
and live 20261124, materialsystem2 live 20261124, hammer.dll 20261112 in ReVa :8081 (map 20261124 addresses through
`tools/re/out/update_20261124/map_hammer.json`).

## 2. What the captures settled (the rules)

All in SHADERS.md §7.11–7.12. The list, with the capture that settled each:

- **Lighting**: sun 1.6 from the map's light_environment; the 0.4 fill light shines because scenesystem writes the barn
  edge mask 0.9999998, never 1; baked probe volume `env_light_probe_volume_47.vtex` (40×40×240 BC6H, six slabs) through
  `D_BAKED_LIGHTING_FROM_PROBE = 1`. Pixel debugger at reflectivity_30: 1.226178 + 0.028519 + 0.126221 = 1.380918 ×
  0.296875 = 0.40996 = the target.
- **Target**: R16G16B16A16F, 4× MSAA, alpha to coverage on prepass and lit draws, resolve = mean of 4 samples [foliage].
- **Row order**: D3D coarse derivatives come from the quad's top-left pixel; the browser draws in Vulkan row order
  (`Cs2Scene.flipY`) [foliage event 360].
- **View constants**: wind, MSAA count, the bools of PerViewConstantBufferCsgo_t [captured words, thumbnail-view.ts].
- **Plane vertices**: COLOR 255, tangent (1,0,0,−1), TEXCOORD4 blend weights in 5 bands along y [ancient wall ev 464].
- **Prepass**: the shader's MODES `Depth(...)` (csgo_depth_only for csgo_complex / static_overlay), D_ALPHA_TEST_PREPASS.
- **What draws**: no CsgoForward mode → nothing (pano_alpha); composites = `BoolAttribute(ui, true)` shaders, drawn
  after post into the 8-bit target; any material with `PreviewModel` draws on that model.
- **Variables**: each static combo has its own variable entries (VRF `VariablesFromStaticCombo`); duplicate names take
  the last; Float4x4 constants are stored transposed; VfxEval `||` / `&&`; an expression on a `$attribute` the scene
  lacks keeps the static value [chicken].
- **Translucency**: MBOIT; with one layer the resolve equals pass 2 premultiplied over the clear [glass]; overlays
  never take OIT; translucent draws take no prepass; dynamic `Requires` = any of its conditions [mp3_detail].
- **Water**: named bindings (refraction = the clear, scene depth = far, effects 32767/65535, empty OIT targets, blue
  noise, g_tEnvironmentMap); D3D depth-conversion fields in PerView; the translator declares bare texelFetch textures.
- **Composites**: authored mips; Filter-21 samplers anisotropic at 4; position map RGBA16F read as half floats.
- **Foliage**: amplitude from the 3D noise volume g_tNoiseMap; phase from g_flGameTime.

## 3. Capture method (how to make a new one)

Never attach anything to cs2.exe (VAC). Captures run only in cubehost, CS2's engine in our own process:

1. Check that cs2.exe, steam.exe and steamwebhelper.exe are not running (`tasklist`); the user must confirm CS2 and
   Steam are closed. cubehost refuses to start otherwise. Keep a watchdog: if any of them appears, kill cubehost and
   qrenderdoc and restore the caches.
2. Back up every `tools_thumbnail_cache.sqlite3` cubehost may write (game/csgo, the addon's) and `console.log`, with
   SHA-256 hashes.
3. Run `cs2-map-compiler/tools/cubehost` with `--thumbnail-batch <list>` (renders the listed materials through
   assetpreview's batch path on the main thread) and `--renderdoc-thumbnails` (sets the development convar
   `r_renderdoc_capture_thumbnail_rendering`, assetpreview 20261124 global RVA 0x3023ce0, value at +0x58, and re-arms
   RenderDoc for every item). Addon s2c_cubeprobe: overrides no material, so the output is base CS2.
4. Restore the backups byte for byte and check the hashes.
5. Read the .rdc files with qrenderdoc's Python (`tools/thumbcap/rdc_*.py`). Each script ends with `os._exit(0)`,
   otherwise qrenderdoc hangs until the timeout; run one qrenderdoc at a time (`serial.sh`).

The cubehost switches (`--thumbnail-batch`, main-thread dispatch, per-item RenderDoc re-arm) are **uncommitted** in
cs2-map-compiler `tools/cubehost/Program.cs`.

Captures taken (all with CS2 and Steam closed, all caches and console.log restored and hash checked):

| run | materials |
|---|---|
| 2026-11-29 | reflectivity_30 |
| 11-30 09.05 | aa_fade, default_composite_inputs, urban_trees_branches03, metal_door (+ a start-up frame) |
| 11-30 14.33 | routeboard, star_style brick, pano_alpha, motorcycle glove, glass_lvl1, overpass_fountain, ancient blend wall, decals/89, aa_vertigo, crystal_internal |
| 11-30 19.34 | hr_aztec / hr_ancient tropical foliage, bronze, mp3_detail, overpass_fountain, chicken_silkie_purple, mach_negev composite inputs, interior_bed_pillow |

Where the data is (not in git, 400 MB): the session notes folder
`side-session-notes/local_f49b2f2b-5fe0-4f95-886c-ccef04515dfa/thumb-data/`:
`captures/` (26 .rdc), `finals/` (each capture's final 8-bit frame `*.bgra` and its clocks), `cache_base/` (the base
references: the batch cache of 59 materials, `batch_paths.txt`, and game/csgo's interactive cache for the 21 weapons).

## 4. Verification harness (tools/thumbcap)

- thumbsrv (`tools/thumbsrv`, run on its own port, e.g. 5179) serves shaders, variable tables (`/shader` `vars`,
  `/shaderinfo` `attributes`, `modes`, `rules`), materials and textures (`/texture f32` decodes half-float, 16-bit and
  8-bit bitmaps itself).
- The vite dev server on a free port, headless Edge driven over CDP (`cdp.mjs`, `cdp2.mjs`; never the user's Chrome).
- `rcapall2.js` + `capjobs.json`: renders every captured material at that capture's clocks
  (`setThumbnailClock(real, game)`) and posts the frames to a local save server; composites are prefixed `C:`.
  Import the renderer's own `?t=` module instance after HMR, or the clock is set on a different module copy.
- `cmpfin.mjs <frames.json> <path> <final.bgra>`: RMS against a captured final frame (post bytes; our readback byte
  mapped back; composites compared byte for byte).
- `rmsbase.mjs <frames.json> <thumb-data>`: RMS of the whole set against the base references.
- Other scripts: `rdc_dbg*.py` (pixel debugger), `rdc_bufs.py` / `cmpbuf.py` (constant buffers), `rdc_samp.py`
  (samplers), `rdc_tex3d.py`, `rdc_hdr*.py` / `cmphdr.mjs` (HDR target values), `rdc_clock.py` (the clocks),
  `sbs*.mjs` (side-by-side images), `spvoff.py` (SPIR-V offsets).

The scripts keep the scratch paths of the session that wrote them; set `S` / the paths before reuse.

## 5. Chronology (branch claude/affectionate-hofstadter-8996b3)

| commit | change | effect |
|---|---|---|
| dd13f61, d8c3325 | first lit render, then a render from Hammer's own capture | the scene, camera, post chain |
| 7f93b2a | baked probe from toolscene_thumbnail, fill light, readback gamma | reflectivity_30 exact |
| acf637f | envmap and bindless probe slots, per-program combo rules, thumbsrv `--addon` | |
| ad32731 | docs: base-CS2 references (dkr_remix is a port, not parity data) | |
| 1f37882 | composite paints, sampler address modes, dynamic combo rules | aa_fade family 0.25–0.43 |
| 9547093 | VfxEval `||` `&&`, last duplicate variable, envmap SH formula, the three traced sites | |
| 8b4d6a1 | texture arrays past 16 units, depth-only prepass, more VfxEval | gloves draw |
| 6f3031a | composite_inputs on its PreviewModel, uptime clock | |
| 47b690d | `LIT_THUMBNAILS = true`: shared programs, load-screen warm-up | performance item |
| f37abf5 | translucent materials against the HDR clear | |
| 991f3b1 | plane tangent V sign −1 | |
| 685496b | 4× MSAA, alpha to coverage, alpha-tested prepass combo, Vulkan row order | foliage |
| 8a73ecd | captured view constants, white vertex colour | |
| 1ebeedb | prepass draws the shader's Depth mode | |
| 17f0c47 | a combo's own variable entries | routeboard 53 → 0.99 |
| 1f211a3 | no draw without CsgoForward; composites are the ui layer | pano_alpha 50 → 0 |
| bb686f3 | PreviewModel for lit materials | chicken on its model |
| 9c5dd27 | blend-weight bands; Float4x4 in buffer order | terracotta 22 → 0.7, ancient wall 49 → 4.4 |
| b0e2b42, a07718d | MBOIT pass 2; overlays without OIT; no prepass for translucent | glass 58 → 0.2 |
| 1c3d53d, a3b8be0 | water inputs, bare texelFetch, PerView depth fields, envmap by name | fountain draws |
| 01b35f2 | half-float textures, anisotropic pattern sampler | vertigo 18.6 → 0.13 |
| 71e8c94 | foliage noise volume, 8-bit float decode, game and real clocks | tropical 2.3 / 2.7 at capture clocks |
| 2f8d45b | dynamic Requires = any condition | mp3_detail through OIT |
| 95d990a | missing `$attribute` keeps the static value | chicken 4.48 |
| 752ae06, 01573e5 | composites with authored mips; typings for `tsc -b` | |
| 71c6b7f | docs: captures, rules, RMS | |

## 6. Where it stands (RMS in levels over RGB)

**Against the 22 captures, each at its own clocks:**
vertigo 0.13, aa_fade 0.16, negev 0.20, glass 0.20, crystal 0.27, decals/89 0.38, pano_alpha 0.00, routeboard 0.99,
metal_door 1.21, bronze 1.41, tropical 2.26 / 2.72, star brick 2.30, mp3_detail 2.36, motorcycle glove 2.65,
urban_trees 2.81, default_composite_inputs 3.08, ancient wall 4.40, chicken 4.48, pillow 6.76, overpass_fountain
17.3 / 17.6.

**Whole set** (80 base references, the page's own clock): 76 drawn; ≤ 1: 50, ≤ 3: 66, ≤ 6: 70, ≤ 12: 73, > 12: 3;
median 0.70 (was 5.05 before packing and expressions, 2.01 before the night's pass). Above 12: the two tropical
foliages (61.7 / 48.6, clock-dependent) and overpass_fountain (22.4).

Original items of the task: baked indirect light ✔ (exact), foliage ✔ (at a capture's clocks; a cached thumbnail
without a capture cannot be reproduced, its clock is not stored), customweapon paints ✔, composite_inputs on its
PreviewModel ✔, the HDR clear ✔ (exact, decompiled), the toolscene_thumbnail loader ✔ (decompiled), performance ✔
(LIT_THUMBNAILS on, warm-up behind the load screen).

## 7. What is left

1. **overpass_fountain colour** (csgo_water_fancy). Layout, bands, debris and foam are right; the colour is 0.62 ×
   Hammer's in HDR at the traced pixel (60, 200) (0.0117 against 0.0188), uniform over stone and water. Lead: pixel
   debug capture 19.34 `capture_6`, event 709, and diff every input against ours: the envmap record (+0x80 term and
   colour for this draw), g_tRefractionMap's value, the water's fog / absorption constants, and whether the water
   reads the resolved HDR scaled (the resolve's c/(max+1) is undone later in Hammer).
2. **Four materials not drawn:**
   - crate_cph2024_promo_de_vertigo, sig_lekro_gold: a sticker texture slot read another way (the sampler passed to a
     function), which the texture-array packer refuses. Next: fold unset sticker slots to a constant, or teach the
     packer to rewrite function parameters.
   - sig_kyousuke_gold: 20 samplers, 17 after packing, over WebGL2's 16 units. Next: pack one more group or fold a
     constant slot.
   - kc_sticker_display_case: the render times out. Next: profile (model size, program count).
3. **Residuals 3–7, not traced:** pillow 6.76 (csgo_complex detail + specular cube), chicken 4.48 (csgo_character),
   ancient wall 4.40 (environment_blend), default_composite_inputs 3.08. Each has a capture; pixel-debug the worst
   pixel against ours (`rdc_dbg3.py`, `dbgview.py`).
4. **Smaller residuals 1–3** (metal_door, bronze, star brick, mp3_detail, glove, urban_trees, foliage): not traced;
   likely filtering and MSAA edge differences.
5. **cubehost** changes in cs2-map-compiler are uncommitted: the owner decides.
6. **thumbsrv** must be rebuilt and restarted wherever it runs for the f32 decode, `/shader vars` and
   `/shaderinfo attributes` changes (the 5179 instance runs the new build).
7. SHADERS.md §7.8 lists the wider open RE (barn writer, MatrixColorCorrect2, sampler states per use, …).
