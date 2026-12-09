# Hammer (CS2's map editor)

Reverse engineering of CS2 Hammer, `hammer.dll` (`game/bin/win64/tools`) and the tool DLLs under it
(toolframework2, toolscenenodes, meshsystem, propertyeditor, assetbrowser, assetsystem, smartprops,
worldrenderer, scenesystem), and the Particle Editor `tools/pet.dll` with `particles.dll` (`docs/re/PARTICLES.md`, builds 20261124). It started in cs2-hammer-browser (a browser Hammer held to 1:1 parity with
Valve's editor) and was carried over at its commit `f61cc82` on 2026-11-28. New Hammer RE work goes here.

The folder is laid out as its own root (`docs/`, `tools/re/`), so the scripts run unchanged:
`tools/re/paths.py` takes `REPO` as this folder, and `address_doc.py`, `verify_names.py` and `update_build.py`
write into `hammer/docs/`, never into the repo's top-level `docs/`.

- Build: hammer.dll **20261124**, SHA-256 `32c72c7a62b6719e646e6ec7aa29d630c58ec2db1b03f49179cad33c2acdbe40`
  (previous: 20261112, kept in `tools/re/names/archive/20261112/` and `docs/updates/`)
- 2,062 hand-kept addresses, 0 errors against 20261124 (`docs/VERIFY.md`); about 20k harvested, RTTI
  and binding names in `tools/re/names/hammer_20261124.merged.json`
- The 20261112 → 20261124 update: 120,623 hammer functions matched; 14,343 vtables and 361,421 slots agree
  (`docs/updates/20261112_to_20261124.md`)

| Path | What |
|---|---|
| [docs/ADDRESSES.md](docs/ADDRESSES.md) | every hand-established address per area (generated from `tools/re/names/manual_*.json` by `tools/re/address_doc.py`) |
| [docs/VERIFY.md](docs/VERIFY.md) | each of those checked against the DLL: function start, data, vtable, evidence string reached (`tools/re/verify_names.py`) |
| [docs/UPDATING.md](docs/UPDATING.md) | carrying every address over to a new CS2 build: `tools/re/update_build.py` (`pe_image.py` chunks with masked fingerprints, `fnmap.py` matching by bytes / refs / strings / order / RTTI anchors, vtable slot check, `builds.json` manifest) |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | modules, libraries, class families and commands of hammer.dll |
| [docs/REVERSING.md](docs/REVERSING.md) | tools, the Ghidra "hammer" project and its ReVa server (port 8081), conventions, how names are kept |
| [docs/re/](docs/re/) | per subsystem: `APP` (shell, input binding manager, MurmurHash2 command ids), `DOCUMENT` (.vmap / DMX), `MESH` (the mesh ops and the modal mesh tools, among them §4.2 ThickenFaces / Thicken Faces, §4.31 the Thicken tool, §4.33–4.35 Smooth / Connect Smooth, Radial Align, Snap Edge To Edge / Snap Edges To Corner / Extend and §4.36 the Arc tool), `CLIPPER` (the Clipping Tool: CBaseToolPlane's line, picking and plane snap, SplitByPlane / ClipFacesByPlane, apply, render), `BLOCK_TOOL` (the Block Tool: drag, drag plane, stock solids, box gizmo, render, cursor, CQToolBlockUI and CQStatusWidget), `CUT_TOOL` (the Cut tool, C: the hover pick with and without snapping, the snap candidates, cut direction and AutoCutEnd, the loop-cut preview, ApplyCut's walk through CutToPoint / EdgePointToVertex, SelectResult, render, CQToolEdgeCutUI, the undo state), `HOTSPOT` (Apply Material By Hotspot, Alt+H: the .rect format, rect scoring and the randomization / tiling statics, face groups, the reference edge, the unwrap and its Conforming / Square / Automatic solver, orient / fit / mirror, the UVSet<n>FastTextureOp = 2 world-align branch, the Shift+Alt toggles and panel controls, Next / Previous / Random Tile), `FAST_TEXTURE` (the Fast Texture tool, Ctrl+G: activation checks, the undo state, Compute per mapping mode with the conformal / square / follow-quads solvers and pins, the post-process and Apply, PickRectangle on hotspot rects, the popup CQToolFastTexturePopup and its command buttons, the UV widget CQUVWidget's hit test, drags, nudges, Pick Edge, paint, and its C2DCanvasCamera), `POLYGON_TOOL` (the Polygon Tool: point picking and its auto work plane, CMapView::GetWorkPlaneAxesForView, the undoable polygon data, triangulation and flip, the one-face mesh, render, double-click input), `TEXTURE_PROJECTION` (the Texture Projection Tool: face set, projection frame, Plane / Cylinder UV ops bit-exact under unicorn, the gizmo, the commands, CQToolTextureProjectionUI with CQVector3Editor / CQSmartLineEdit's scrub, render), `REPEAT_COMMAND` (Repeat Command, Shift+G: the session's Command History, its five IHammerCommand kinds, the bindable-command listener, bind-target replay, the gizmo transform record with typed-value merge and replay), `COMMAND_HISTORY` (the Command History pane: widget, slots, context menu, Hammer's Qt font / palette / style, and the Qt 5.15.2 behaviour it relies on), `ENTITIES` (FGD, properties, I/O, brush entities, Entity Report, Map Properties), `ENTITY_UI` (the Object Properties page and popup, Outputs / Inputs / Markup tabs), `ENTITY_RUNTIME` (server.dll's I/O core and the trigger/func/point/logic classes), `BUILD_RENDER`, `UI` (layout, toolbars, panes, the Hammer Options dialog, Tool Properties panels with the face tool's texture widget), `SELECTION` (with the translate, rotate and scale gizmos, their snapping and the selection transform), `TOOLBAR` (the Editing and View toolbars: every toggle's setting, default, reader and port status), `WORKPLANE`, `TRANSFORM_PINS`, `HELPERS_LIGHTS`, `LIGHTS` (map lights in the lit views: barn lights, sun, shadow atlas, cookies, and the fog: env_gradient_fog / env_cubemap_fog through Hammer's attributes and client.dll's PerViewConstantBufferCsgo_t fills), `SKYBOX` (env_sky's CSkyboxHelper: keyvalues, scene objects, sky.vfx, scenesystem's scenesysBox, the Sky layer's order, its own near 1 / far 1000 camera and depth), `MAP_PARTICLES_ANIMATION`, `DISPLACEMENT_TERRAIN` (the Displacement tool: modes and ops, the sculptor's dab, flood fill, falloff LUT, smooth kernel, AdaptFacesToDisplacement, the mesh-only pick, render, panel; the Terrain tool is absent in CS2), `PAINT` (the Paint tool: targets and paint elements, strokes, the bit-exact brush noise, pen pressure, Bake Ambient Occlusion's raytrace environment and solver), `CONTEXT_MENU` (every context menu, its items and their tests), `COLLISION_SUBDIV_UV`, `INSTANCES_OVERLAYS`, `OVERLAYS_NAV_DETAIL`, `DECALS` (env_decal's COverlayHelper, csgo_projected_decals with exact Mod2X / Liquid blends, the decal / overlay material drop, dragging models / particles / smart props onto a view), `WIRE_OVERLAY` (F8's Opaque / Translucent / Reflective layers: the scene-object flag filters, the reflection bit from the materials, csgo_tools_wireframe's colour path), `BUILD_TONEMAP_MISC`, `MAP_CHECK` (the systems those toggles drive), `ASSETBROWSER` (with the material thumbnail pipeline), `SHADERS` (CS2 material programs in the browser, the lit forward path, baked light, envmaps, the full thumbnail pass), `LIT_THUMBNAILS` (the whole material-thumbnail record: RE sites, RenderDoc captures through cubehost, chronology, open items), `THUMBNAIL_RE_SITES` (ClearColor, the envmap normalization, the background-map loader, the `time()` clock), `THUMBNAIL_LIGHTING` (the Asset Browser model thumbnails' light: toolscene_thumbnail's baked probe volume and cubemap, the csgo_complex probe / envmap records, cluster bits, the stored radiance SH, csgo_vertexlitgeneric's quality-0 reflection, every inferred value and the dead-end searches; scan scripts in `tools/re/thumbnail_lighting/`), `PARTICLES` (the Particle Editor, pet.dll + particles.dll schema, and propertyeditor.dll's editor host), `PARTICLE_SIM` (particles.dll's simulation: random table, float inputs, emitters, initializers, operators), `PARTICLE_RENDER` (C_OP_RenderSprites → spritecard: vertex streams, the two control buffers, flag word, render state, rendersystemdx11's sprite-sheet atlas and sequence remap, PET's preview scene; C_OP_RenderTrails and C_OP_RenderRopes through the trail combo and the `spritecardparticlesfasttrail` layout with its tessellation buffers; C_OP_RenderStandardLight's barn-light records), `PET_LIGHTING` (PET's preview lighting: the light rig's background map through toolscenenodes.dll into scenesystem.dll's lighting buffer, barn lights and sky ambient; ClearColor from assetpreview.dll; the vpost tonemap as materialsystem2.dll builds the post-processing constants, and PET's exposure; the light rigs and the headlight; client.dll's PerViewConstantBufferCsgo_t and bloom chain; the sky, ground grid / plane and control-point axes) |
| [docs/data/](docs/data/) | extracts from the DLLs: commands, key bindings and bind targets, UI layout and buttons, tool panels, selection rules, asset browser, element types, classes, Qt widgets |
| [docs/updates/](docs/updates/) | what each build update changed |
| [tools/re/](tools/re/) | the scripts (update tool, verifier, extractors for bindings / keybindings / UI buttons, xref and RTTI helpers, `emu_call.py`: one function of an archived DLL run under unicorn for bit-exact reference values; `kv3_text_emu.py`: tier0's KV3 text loader run under unicorn on a text, printing each member's KV3 type) and `names/` (per-build name tables, `manual_*.json`) |
| [tools/thumbcap/](tools/thumbcap/) | qrenderdoc scripts and RMS comparisons for the material-thumbnail captures (docs/re/LIT_THUMBNAILS.md) |
| [tools/vmap/](tools/vmap/) | binary DMX reader and the write-order check (byte-exact on real maps) |
| [tools/trace/](tools/trace/) | Frida command tracer (Workshop Tools only; run only with consent) |
| [tools/ghidra_scripts/](tools/ghidra_scripts/) | Ghidra helpers |

## Setup

Python 3.10+ with `pefile capstone` (`unicorn` for the schema scripts); the Ghidra side needs Ghidra 12 with pyghidra and ReVa. The installs are
found from environment variables (`tools/re/paths.py`): `HAMMER_BINARIES` (default `tools/re/binaries/`,
archived `<dll>_<yyyymmdd>.dll` copies, never committed), `HAMMER_GHIDRA_ROOT`, `GHIDRA_INSTALL_DIR`,
`HAMMER_REVA_PORT` (8081, so it can run beside the compiler's project on 8080) and `CS2_GAME` (the install's `game/`).

After a CS2 update:

```
cd hammer/tools/re
python update_build.py --new <yyyymmdd>    # see docs/UPDATING.md
python verify_names.py --report ../../docs/VERIFY.md
python address_doc.py
```

`docs/ARCHITECTURE.md` mentions cs2-hammer-browser's `docs/BROWSER_PORT.md` (the port's split of work
between browser and server); that file stays in that repo.
