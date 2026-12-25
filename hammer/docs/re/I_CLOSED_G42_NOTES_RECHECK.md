# G42: second reading of G40, G41 and the light of the Tools Visualization modes

Branch `recheck-notes`. The functions were read again and compared with the port line by line. Binaries are the 20261124 builds; hammer.dll
addresses are 20261112. Where an address has no file, it is modeldoc_editor.dll. Code paths are under `web/src/features/`.

## Wrong, fixed

| Claim | Read | What Hammer does | Change |
| --- | --- | --- | --- |
| C: Show Worklight and the lights of particle effects stay on in every mode | client 0x18121d4c0, table 0x182251c80 | They are direct lights: a mode whose row has no direct light drops them too. Sprites have no ToolsVis program but the one of spritecard.vfx, so the light pass does not run for them in the other modes | `tools-vis/view-lights.ts` `binsDirect`, `map-lights/components/MapLights.tsx`; `ViewLights.tsx` is gone |
| B: "names lower-case, sorted" (draw call layouts) | rendersystemdx11 0x18004ac30 (0x18004aecd), 0x18004d250, 0x18004e200, 0x180047100, 0x180044be0 | The lower-case, sorted copy is only the key. The layout keeps the fields as given, and a second request with the same fields gets the first layout back | `modeldoc/preview/compiled-mesh-layout.ts` `InputLayouts` |
| B: the stored semantic names | the game's models: "POSITION", "COLOR", but also "color", "texcoord", "blendweight" | Hammer shows them as stored. ValveResourceFormat makes them upper-case, and the server passed those on | thumbsrv `ModelDrawCalls.cs` reads the stored names |
| B: alias row 27 is the semantic "none" | meshsystem 0x180174d50, tier0 0x180009060 | Its name pointer is null, and V_stricmp_fast finds null unequal to everything | the row is out |
| B: Bone Merge Tool, Add | 0x1800bd980 | Nothing is added when the session has no compiled preview any more once the picker closes | `modeldoc/components/BoneMergeTool.tsx` |
| B: a surface's "own density / thickness" | vphysics2 0x1800729f0, 0x180072d10 | The code took a missing value from the base entry. The manager only notes the base's index. No entry of CS2's file differs by it | thumbsrv `SurfaceList.cs` |
| D: "0x1801d23a0 → 0x1801dac20" starts a sound event | soundsystem 0x1801d23a0, 0x1801c1fc0, 0x180179010, 0x1801dc6e0, 0x1801dac20 | 0x1801dac20 releases a sound event. The start is 0x1801c1fc0, and it chooses no file | note in `modeldoc/props/sound-play.ts` |

## Newly ported

| Item | Read | Port |
| --- | --- | --- |
| check_has_pose_param | 0x1800360a0, fix 0x180036230 | `modeldoc/archetype-checks.ts` |
| check_consistent_eyes | 0x180031b10, fixes 0x180031e70, 0x180031d60, 0x180031cb0 | the same |
| check_no_scale | 0x180039430, 0x18003a7a0, 0x1800378a0, 0x18003a410, 0x180b02090; fix 0x180039da0, 0x18003a5d0 | the same |

CS2's `model_archetypes.txt` names none of the three; they run for an addon's own file.

## Confirmed

| Claim | Read again |
| --- | --- |
| A: decals of particles on translucents | client 0x180b7f300, 0x180b1e660, 0x1811d1510, 0x1811d7300 (called at 0x1811e06b4); who sets the flags 0x1000000000 and 0x2000000000000 |
| A: the meter after the passes | client 0x1811dd410, 0x1811ec180: the histogram comes after the translucents and before the bloom |
| A: the 2D view's camera | hammer 0x180171540, 0x180054150, 0x18016e650, 0x181422890; all users in the port take the same depth range |
| A: texture arrays | Port code only (browser-only). Two textures share an array with the same width, height, mips and block format, sRGB flag, address modes and anisotropy, and no point sampling. Layers stream together to the largest need. A program that fits without arrays keeps its plan and its text |
| B: Bone Merge Tool, steps and prefabs | 0x1800baff0, 0x1800bdb00, 0x1800bdb40, 0x1800bccb0, 0x1800bbcc0, 0x1800bd950, 0x1800bd400, 0x1800bc180, 0x1800bc630, 0x18003d400, 0x1805dd120 |
| B: the hovered source mesh | 0x180159c60, 0x180158110, 0x180158180, 0x180159de0, 0x18008b4e0, 0x180b791a0, 0x180b751c0, 0x180b77c00 |
| B: counts, draw calls, matching, flags | 0x1809310d0, 0x1801b91b0; meshsystem 0x18004a960, 0x1800361c0, 0x180078b90; rendersystemdx11 0x18004b0e0 |
| B: names, texts and the format list of the compiled Mesh's structs | 0x1801b7430, 0x1801b6790, 0x1801bc550, 0x1801b7150 (46 names equal to table 0x18104d220), 0x1801b2160, 0x1801b11b0; the choices 0x1801da730 (0x181721700) and 0x1801b88a0 (0x18122c610) |
| B: the surface text | 0x180165790 |
| B: a model without a source opens as an empty read-only document | 0x180225970, 0x180223e50 |
| B: an asset opened from inside ModelDoc | 0x180b9ff60; the server route reads only, below the content folders |
| B: Return to Lasso viewpoint | 0x1806f2300, 0x18052a330, 0x18052b940, 0x180236d00, 0x180b49dd0, 0x180b1b980, 0x180b1b960 |
| B: the box Duplicate / Reference / Cancel | 0x180bb1820 |
| C: the rows, Draw Shadows, Draw Reflections, and what takes the view's light (cables, model particles, overlays, decals, world text, shadow views) | hammer 0x180184810, 0x1801773f0; client 0x18121d4c0, 0x182251c80, default row 0x1825f12e0 |

## Not checked

| Claim | Why |
| --- | --- |
| A: the notes of commit 85918445 (simple_water's unset texture, attribute 0x98bed7f6, the lanes past the count) | their counts over the game's files were not repeated |
| B: `bonemerge` as the attribute's text (0x180745890) | the enum's strings were not dumped again |
| B: OpenFile's order (0x180ba0360), 0x1802001e0, 0x1805db3e0, a groom node without data (0x180156830, 0x18077d1e0) | not compared line by line |
| C: mode 17 has no sky ambient | rests on PET_LIGHTING.md §3 (0x1801a5c00), not read again |

## Not closed

| Item | What is missing |
| --- | --- |
| Draw call layouts: which one was first | Hammer's device keeps layouts for the whole process. A model loaded earlier can have made the same fields in another order or case; the port knows one mesh at a time |
| The hovered mesh: a mesh with the attribute "IsCurveMesh" | 0x180b77520 gives it draw groups without a triangle; the port has no such case |
| Copy/Rename | assetrename.dll vf 0x68 0x1800cd520 → CQRenameDialog 0x1800b2410, read by its strings and imports, not its code. Per file it keeps, copies or moves (Perforce or the file system), can overwrite, fixes the references in other files (vmap, vmdl, vmat, vpcf, vsmart, vdata, vtex, dmx, fbx, mks, kv1) and compiles the results. It would take a server that writes, deletes and compiles files in the content folder, a list of what refers to what over all assets, and a writer for each of those formats |
| Sound events with several files | The start is read. The choice is made by the operators of the event's stack when it is updated ("forward", "random", "backward", "random_weighted", "random_exclusive", soundsystem 0x18049f9f0 on). It would take the operator machine and the stack files |
| needsCompile | assetsystem 0x18006f6f0 and most of 0x18006e960 are read; the order is in `modeldoc-compile.ts`. Missing: a route with the compiled file's dependency lists, the CRC of the content files (the file system's vf 0x38), and the fingerprints ResourceCompilerSystem001 gives (0x180586058, vf 0x68 to 0x88), not read |
| `archetype-checks.ts`: "has" 0x180038ba0 with its lookups (foot 0x180033620, ikchain 0x180035810, weightlist 0x180036330 and the four read before), game data 0x180034210, mesh in body group 0x180036d70 | read, not ported: the checks, and the fixes 0x180034710, 0x1800347b0 (game data) and 0x180036fe0 (body group, with 0x1800369f0). Not read: the fixes 0x180038fa0 and 0x1800331f0, 0x180039230, 0x180036420, 0x180035e90. CS2's file names none |

## Checks

Run: the tests of the changed files, the layout check, oxlint. The tsc and dotnet results are in the hand-over. Not run: the full test suite, the
browser, timings.
