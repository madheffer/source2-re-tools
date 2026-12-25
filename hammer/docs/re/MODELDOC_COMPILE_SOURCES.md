# What a .vmdl makes the compiler open

Read for the rule of `POST /api/model-compile` (`web/server/src/services/model-sources.mjs`, docs/BACKEND.md "ModelDoc
compile"). Nothing here was run: it is read from the binaries. `rc` = resourcecompiler (stamp 0x6b208e16, the installed one),
`utils` = modeldoc_utils 20261124 (the same modeldoc_lib code; its addresses stand for the loaders), `ed` = modeldoc_editor,
`t0` = tier0, `fs` = filesystem_stdio.

## 1. Fields that name a file
From `docs/data/modeldoc_nodes.json` (`edit` = the atom's editor kind).

| kind | fields |
| --- | --- |
| 43 mesh source | `filename` of RenderMeshFile, PhysicsFile (hull / mesh), ClothProxyMeshFile, ClothShapeSDF, DistanceFieldFromFile, BreakPieceSimpleParticles, MeshModifier_TransferMorphs, PrecomputedTransmissionFromFile, SkeletonFile, VSNAPFile; `VSNAPFile.bind_pose_reference`; `TestStruct.MeshName` |
| 44 animation source | `source_filename` of AnimFile, 2DBlendFromAnimation, AnimGesture, AnimPosture, AnimTurn; `AdditionalAnimFile.filename` |
| 45 document | `Prefab.target_file` |
| 46 geometry cache | `GeoCacheAnimFile.source_filename`, `GeoCacheMeshFile.filename`, `GroomMeshFile.filename` |
| 53, 55 | `BaseAnimGraph2Reference.filename` (.vnmgraph), `NmSkeletonReference.filename` (.vnmskel) |
| 9 resource | .vmdl: `AnimIncludeModel.model`, `BreakPieceExternal.model`, `AttachmentPreviewModel` / `ConfigElement_AttachedModel.model_name`; .vpcf: `particle_system`, `particle_system_contents`, `particle_system_packing_material`; .vmat: `GroomMeshFile.material` / `sim_material`, `MeshDrawOrder.draw_order[]`, `material_name` of the mesh ops and primitives; images: `texture_map`, `ao_map`, `normal_map` |
| 51 material | `tool_material`, `attach_material`, `additional_materials[]`, `exclude_materials[]` |
| 8 | `scripts/collision_detail_layers.vdata` |
| other | material remaps `from` / `to`; `RenderMeshMarkup.material_search_path` (a folder) |
| written | `output_vsnap` (40; default `particles/models/%model_name%/%vsnap_node_name%.vsnap`), `BaseTextureGenerator.filename` (utils 0x1803f0f60: `$modelname$` replaced, extension set, joined with the .vmdl's own folder, so `..` climbs), `ContentExportFBX` (`<model><suffix>.nocompile.fbx`; rc 0x180177417) |

Taken when a document names nothing: `materials/error.vmat` (rc 0x1802ef740, 0x180d5d3ca, 0x1812e2518),
`materials/tools/modeldoc_default_mesh.vmat` (rc 0x1816332b0 ff.), `dev/helper/testgrid.vmat` (rc 0x1815c9290 ff.),
`materials/dev/groom_default.vmat` / `groom_physics_defaults.vmat` (rc 0x181624200), `materials/dev/texture_generators/*.vmat`
(rc 0x1800b0120), `particles/dev/default_break_particles.vpcf` / `_contents.vpcf` (rc 0x181715230, 0x18171a9af).

## 2. Documents that pull in documents
- **Prefab** (builder ed 0x18074fda0; `target_file` +0xc0): setter utils 0x18025adb0 (FullPathToRelativePath, leading `/`
  dropped) → 0x180333560; key 0x180333700 (RelativePathToFullPath "CONTENT", FixupPathName, lower case); loader 0x1803338b0
  opens the document and the ones it names. Errors rc 0x1817082d0, 0x181708380.
- **Resources** (kind 9) become resource references; with `-f` and no `-fshallow` the compiler compiles those with a source too.
- **A .vmdl that is not a modeldoc document**: utils 0x18006edf0 follows `m_sFileName` to any KV3 file (fs vf 0xc8,
  "CONTENT"), 0x180070fd0 reads `m_meshList` / `m_meshFile` / `m_materialSearchPath`, 0x180076ae0 `m_collision`.

## 3. How a name is resolved
- **Source meshes**, utils 0x180015640 (same in 0x180060f00, 0x180120940): V_IsAbsolutePath → used as it is, **so any file of
  the machine can be named**; else one leading slash dropped, RelativePathToFullPath (fs vf 0x148) over "CONTENT",
  FixupPathName. The type is taken from the extension: FBX, DMX, SMD, OBJ (0x180015380).
- **V_IsAbsolutePath** t0 0x180014830: letter + `:`; two leading slashes of either kind (UNC); `vpk:` or `ugc:` in front.
- **`{PATHID}/rest`** fs 0x1800584a0: replaces the path ID the caller gave (`{EXECUTABLE_PATH}/…`; `{*}` = any).
- **`file://*{name}/rest`** rc 0x1800f2530: a named path of the compile's settings ("NamedPaths").
- **Search**: fs 0x18005f260 walks the search paths in order, the first hit wins; 0x18005efa0 joins path and name with no test
  that the result stays inside: **`..` climbs out**. FixupPathName (t0 0x180054d30 → 0x1800137f0) turns mixed slashes, folds
  double ones and `.` / `..`.
- `a:b` streams, dots and spaces at a name's end, 8.3 names, devices, junctions and links: no test in the code; Windows takes
  them as it does.
- **Order of "CONTENT"**: rc 0x180186740 (MountAddonSearchPaths) adds `content/csgo_addons/<addon>` by fs vf 0xf8 with type 0
  (0x18018718f–0x1801871bd), from the last listed to the first; the game's own come from gameinfo (rc 0x1801d8fc0): csgo, then
  core. [I: type 0 is "add to head", so addon → csgo → core. Read from the backward loop and PATH_ADD_TO_HEAD = 0 of the
  public Source SDK; vf 0xf8 itself was not read. The rule does not depend on it: an addon file refuses the name anyway.]
- Other addons are in no search path: only `..`, absolute names and path IDs reach them.

## 4. What a named file makes it open next
- **.dmx**: DmeMaterial `mtlName` (utils 0x1805c8980; 0x1805bc760 sets `.vmat`).
- **.fbx**: per material `vmatPath` / `FBX_vmatPath`, else `<material name>.vmat`, else a .vmat beside the diffuse texture's
  name (utils 0x18018a1b0, 0x180189b10, 0x18018a8f0; only tests that files exist). A mesh without a material takes its own name.
  Texture file names are stored as text and logged, the image is not opened (0x180189350).
- **.smd**: `materials/<path>.vmat` or `<path>_color.vmat` (utils 0x18001b9d0). **.abc**: `vmat` / `fbx_vmatPath` (0x18002ed60).
- **.vmat**: its images over "CONTENT" (rc 0x1800f5de1), and its shader's defaults.
- **Images of nodes**: BakeTextureToVertexData utils 0x180456830; texture generators 0x1803ec659, 0x1803edb4b.
- **Log**: "Ignoring missing CONTENT: %s (resolved as %s)", "TextureGenerator cannot load %s" and others print full paths.

## 5. The rule against this
Every text but the ones of §6 is looked at, keys too, by its shape: a slash, a drive, `{`, or a known file extension makes it a file name, as does
one of the fields of §1. The reader takes only the KV3 text the editor writes and refuses anything else, so §2's old format and
binary documents are out. A name has to be plain (§3's special forms are refused) and to be found in content/csgo,
content/core, their packages, or the account's folder, with nothing of the name in the server's addon. .vmdl, .vmdl_prefab, .dmx
and .fbx files are followed (§4); .smd, .obj, .abc and others are refused.

The base game has two ModelDoc documents here (`agents/models/apple/vector/vector.vmdl`,
`workshop/content_examples/breakable_glass/breakable_glass_01.vmdl`): both pass. As a test of the readers, documents of ported
addons were run with their addon taken as base content: the ones refused name files that are not there, or .smd files.

## 6. Texts that are no file names
`web/server/src/lib/modeldoc-texts.mjs` lists, by node class and key together, the texts that are not judged. It holds only for a
document of the node table's own format (modeldoc41: the compiler converts an older one first, so its texts may move), for
objects reached through `rootNode` / `children`, and for texts without a flag (`resource:"…"` stays judged).

**What was read.** The functions of `rc` that use its file system (global 0x183b650c8) or make a file name (path helpers, format
strings with an extension) were listed and followed back over direct calls, from the model compiler (0x180312ed0, 0x180313280,
0x180312db0) and from the node classes' own compile methods (vtable slots 54–69 and 82 up). Every one found, with what it takes:

| function (rc) | takes |
| --- | --- |
| 0x18031edf0 meshes | `<model>/<mesh name>.vmesh`, `_vmorf.vtex`; refuses only an `@` in the name |
| 0x18157dde0 / 0x18157e020 pieces, child documents | `<model>/<node name>.vmdl`; empties only a name with `@` |
| 0x1816a9520 VSNAPFile, VSNAPEmpty | `particles/<model>/<node name>.vsnap` when `output_vsnap` is empty |
| 0x1803242b0 groom | the compiled mesh's own path with `.vgcxdata` |
| 0x18032a060 | `NmSkeletonReference.filename` |
| 0x1815fc0c0, 0x1816586b0, 0x181659b70 | the images of §1 (`texture_map`, `ao_map`, `normal_map`) |
| 0x18165d170 | a texture generator's `filename` |
| 0x1816e7460 GenerateDecalUVs | the material of the mesh |
| 0x1817069a0, 0x181707bc0 Prefab | `target_file` |
| 0x1816c1b00 AnimTurn | its source file; makes animation names `@<name>_lookFrame_0…2`, no files |
| 0x180346e80, 0x1803456d0 | material and mesh names of the meshes |
| 0x1801c3dc0 animations | `<path of the compile context, vf 0x168>_anim_compile_stats.txt` |
| 0x1815ff760 convex hull (0x1813dddf0) | `hullIvr-0.obj` … `-2.obj`, fixed debug names |
| 0x1802f78f0, 0x1802faa40, 0x180314bc0 | the shader's input signature, compiled parts of the model itself |

[I: calls through vtables are followed only for the node classes, so this list is of the direct calls. Tried: the callers of
every user of the file system by RTTI. A field is exempt only when the node table's editor kind says as well that it picks a
name of the model.]

- **Plain, not judged:** the node `note` of every class (+0xb0); the node `name` of the classes no function above takes one from;
  the fields whose editor picks a bone (13), joint (14), attachment (15), body group (16), morph channel or shape (19, 20), physics
  body (25, 27, 38), effect (28), vertex map (29), animation (31), weight list (32), pose parameter (33), IK chain (34), foot (35),
  physics shape (37), cloth node (47–49) or scale set (50); and the free texts next to them (`tags`, `aliases`, `expression`, the
  new names of the rename nodes …).
- **End of a file name, kept below the model:** `name` of RenderMeshFile, RenderPrimitiveBox / Sphere and BreakPieceEmbedded, and the
  fields that pick a mesh node (39). `L/R` gives `<model>/l/r.vmesh` and passes; with `..`, a backslash climb or a `:` it is refused.
  A name of dots only and one with a slash in front (`.`, `..`, `/x/y`) are refused too, because a piece is a model of its own:
  - `BreakPieceEmbedded` (0x1817103d0, from its slot 65, 0x181710f50) makes a child document from the node's own children and gives
    it the path `<model without extension>/<name>.vmdl` (0x18157dde0). It asks of those children whether one is a break piece
    (0x181694140, 0x1817176a0, 0x18171dca0, by vf 0x118), so a piece inside a piece is foreseen.
  - `CompileChildModels` (0x180321b50) makes the same path again (0x18157e020) from the path of the running compile (context vf 0x170)
    and the child document's name, opens a compile for it (context vf 0xf0), hands the document over as `_InMemoryModelDocPtr` and
    runs it. `CResourceCompilerModel` slot 0 (0x180312ed0) takes that document and runs 0x18032f2e0, which expands the pieces and
    calls `CompileChildModels` (0x18032f62c) with the child's own path.
  - Neither format function looks at the name beyond `@`. `CUtlString::StripExtension` (tier0 0x1801a4400) cuts at the last `.` after
    the last slash. So a piece `..` is `<model>/...vmdl`, whose stripped path is `<model>/..`, and a piece `b` inside it is
    `<model>/../b.vmdl`: beside the model, not below it.
  - [I: two steps are calls through vtables and were not read: how the expansion (vf 0x68 of the global 0x183b65178, called at
    0x18032f593 with the path of vf 0x170 as its first field) hands the path to slot 65, and whether the context of vf 0xf0 or the
    writer of the output shortens or refuses a path with `..`. Tried: the direct callers and the vtable slots by RTTI.]
- **Judged as before:** every other class and key: the names of VSNAP, texture generator, groom, geometry cache, cloth proxy mesh,
  child document, impostor and FBX export nodes, `content_export_fbx_suffix`, `output_directory`, `material_filter`, streams, game keys.
- **`ReplaceResourceReferenceSubstring` is refused.** Its method (utils 0x1802eb920, slot 82) puts `replace_str` for `find_str` in
  every resource name (kind 9) of the document at compile time, so a base file's name could become another file's after the
  check, with texts that look like no file. This was open before.
- `PrecomputedTransmission.output_directory` / `output_name_prefix`: the bake is only in `ed` (0x18029acc0, 0x18058cd00); `rc` has the
  fields' builder (0x181742740) and none of the bake's strings.
