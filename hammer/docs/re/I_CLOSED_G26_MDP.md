# [I] items closed, G26 batch MDP (ModelDoc preview), 2026-12-23

Branch `i-items-g26-mdp`. Lines are those at c34be689; paths are under `web/src/features/modeldoc/`. Addresses are
modeldoc_editor.dll 20261124 unless a module is named.

## Closed

| marker | what was read | answer | port change |
|---|---|---|---|
| (closed, see the third part) preview/compiled-cloth.ts:50, writer of CModel +0xd8 | meshsystem FUN_18001d0d0, FUN_18001de10, FUN_1800d2040, FUN_1800d2610, FUN_1800d0170, FUN_1800cef30, FUN_1800cedc0, FUN_1800d1cd0, FUN_1800d08a0, FUN_1800cf0c0, FUN_1800cf930; constraints FUN_18001d270, FUN_1800c8710, FUN_1800c9700, FUN_1800c9920, FUN_1800c88d0, FUN_1800c8c70, FUN_1800c8ef0, FUN_1800c91f0, FUN_1800c9b10, FUN_1800c9be0, FUN_1800c4000, name table 0x18017e330; vphysics2 FUN_1801334f0, FUN_18011e230, FUN_18011d570; rows FUN_18018e090, FUN_180192a20, 0x18016ba20, FUN_1809470a0 | meshsystem makes the binding at the end of the model's load | the three groups, their items' attributes; thumbsrv `/modelparts` sends each mesh's `constraints` and `bones` |
| (meshlets open, see the third part) preview-tools/vertex-attach-search.ts:18, per-draw CPU vertex records | FUN_18091d8f0; meshsystem CMeshSystem vf 0xf0 0x1800119a0, FUN_180022720, FUN_180029ff0, FUN_18002af80 (whole), FUN_18002d740 (index loop); all 18548 LOD 0 draws of csgo's models | a draw has the vertices its indices use, once, first use first; not the range m_nBaseVertex / m_nVertexCount | `vertsOf`; meshlet-only vertices are not served (no csgo model has meshlets) |
| preview-tools/vertex-attach-skin.ts:13, the mesh's inverse bind poses | FUN_180b34c40, FUN_18091d5b0, FUN_18091d800; mesh DATA m_skeleton.m_bones; remap table against bone names in all 14867 LOD 0 meshes | CRenderSkeleton m_invBindPose, per mesh | `/modelparts` refMeshes[].bones {name, bone, invBind}; matrices per mesh. The tool finds no vertex until the shared thumbsrv runs this code |
| components/ModelDocPrimHelpers.tsx:9 | tools_sprite pixel program with D_BORDER 1, every static combination (s10, s18, s22: textured with alpha test; s0: plain), its defaults and states (thumbsrv --shader-src); marker pipelines FUN_180b27580 / 0x180b278f0; b0 b1 b2 at all 31 call sites of 0x180b117b0 / 0x180b11480; the 18 compiled handle materials | The border colour is written first, the alpha test runs after it. Border colour and width are never set (tokens 0x1f66a944, 0x2fe78cbe absent from the dll): 1 px, alpha 0. So a textured handle loses its outermost pixel ring and has no black frame; only the untextured square has one | md-handle-sprite.ts: `border` parameter (`withBorder`), used by the prim helpers and the hovered bone marker (b1 was missing there); handle_square drew nothing (it has no texture) and now draws; blending follows F_TRANSLUCENT (handle_cross_translucent has none). Test md-handle-sprite.test.ts. Not looked at in a browser |
| (equal names open, see the third part) components/ModelDocBounds.tsx:10 | 0x18020f960, 0x18091df20, 0x18091eb60; animationsystem: vf 0xc0 of every sequence class (0x1800828f0 → 0x180079bd0, 0x18007ca00, 0x18007d9c0, empty), vf 0xc8 (0x180082910, 0x18007ea20, 0x1800790f0), 0x180074090, 0x1804ad3c0; meshsystem 0x18004a350 | The active slot name finds the sequence without case; none found (also a capture, a sound slot, no slot) → sequence 0. An animation: over every bone of every mesh, bone world min − r / max + r (r = the mesh bone sphere radius); no such data → the union of all meshes, all LODs. An S1 sequence: the union over the animations of its m_fetch | thumbsrv ModelSequenceBounds.cs (`sequences[].bounds`, `meshBounds` in /modelanim); md-bounds-box.ts `activeSequenceBounds`; tests. The loop of a sequence that fetches itself through another one never ends in the engine; the port stops there. In 102 animated csgo models (301 sequences, a sample) every bounds is the meshes union, so the per-bone branch ran on no real data |
| preview/md-neutral-pose.ts:15 | 0x180920bf0, 0x180921930; animationsystem 0x180075f80 (which class a sequence gets), 0x1800781a0, 0x180082930 / 0x180082950 / 0x1800829b0 / 0x1800829f0, 0x18007ef70, 0x180067030 / 40 | An animation without a sequence answers its own CAnimDesc m_activityArray; so does an S1 sequence backed by an animation of its name; any other S1 sequence its own array; a bind-pose sequence none | thumbsrv ModelSequences.cs `Activities`, used by ModelAnim.cs. Compared with the old answer (ValveResourceFormat) on the same 301 sequences: no difference, so the old note was wrong for these: the data was already served. Hammer map views read the same field |
| (closed, see the third part) clip-preview-model.ts:23 | FUN_180a40cf0; assetsystem 0x180053860, FUN_18005c430, FUN_18005eb80, mask 0x18048c09c (one entry, 0x18), its writers 0x180053080 / 0x18006b540 (info +0xc8, the third list the info reader 0x180064d10 fills: ExternalReferences), 0x180052f00 / 0x18006ac50 (+0: input dependencies), 0x180089480, 0x18008a290; game/bin/assettypes_common.txt; the shipped asset info files | The related assets are those with an external reference to the skeleton, recursively (the flag 1), kept when their type is vnmclip. Base CS2 registers no vnmclip or vnmskel asset type and its info files hold none of its 2,841 clips, so Hammer lists nothing there | `clipsFor` works on assets with their references and follows them back; the empty catalogue is now documented as what base CS2 gives. Test |
| (confirmed, see Audit) preview/compiled-materials-load.ts:7 and MODELDOC_PREVIEW_TOOLS.md §14.19 | materialsystem2 0x18000c720, 0x18000b8d0, 0x180014800, 0x180013cb0, 0x18002a7b0 and its table 0x180129cd0; the vertex dynamic rules of all 237 csgo and core shaders | The static values belong to the material mode Hammer takes first (S_MODE_* from the mode, S_TOOLS_ENABLED, S_SHADER_QUALITY … from 0x18002a7b0). No rule naming D_BLEND_WEIGHT_COUNT, D_CS_VERTEX_ANIMATION or D_MORPH reads any of them, so the two flags are the same whatever they are | No code change; the marker and the note ("layer" is a mode) are replaced. The rules were read from the Vulkan shader files; the pc ones Hammer runs have the same dynamic combos and rules (second check) |
| (closed, see the third part) node-checks.ts:165, the GroomGroup half | FUN_180784960 (its FUN_180779ff0 call disassembled: mode 2, flags 2), FUN_18077a010, 0x180782db0, FUN_180783340, FUN_180585700, FUN_180ad0b40, FUN_180ad3420, FUN_180ad34d0, FUN_180ad3be0 (+0xc0 = m_SearchableUserData), FUN_180ae4680, FUN_1800ede90; assetsystem asset vf 0xc0 0x180052850 | The check compiles nothing. It reads two keys, `translucent` and `HairShader`, of the compiled material's searchable user data | New `node-checks-groom.ts`, `groom-materials.ts`, thumbsrv `SearchableData.cs` (`/matinfo?userdata=1`). 6000 csgo materials read: 1245 have `translucent`, none has `HairShader`. The Prefab half of the marker stays |
| (confirmed, see Audit) props/prop-choices.ts:14, the hit group list of a later server.dll | client.dll 20261124, its HitGroup_t binding 0x181afaaf0 (0x20 bytes per enumerator) | Same 14 names and values, INVALID −1 to COUNT 12 | No code change; the marker goes, also in MODELDOC.md. The installed server.dll binds the same list (0x1817eb7b0) |
| preview/compiled-attrs.ts:16 and :136, the Sequence and PoseParameter classes | registrars 0x1801a7cf0 and 0x1801b3150 with every getter and slot 18 callback (0x1801b9de0, 0x1801b9e40 → 0x180527f30, 0x1801b9ed0); 0x1801ba090, 0x1801ba130, 0x18091e8c0, 0x18091b550; animationsystem 0x180075f80, 0x1800781a0, ctors 0x180082550 and 0x18007da30, vf 0x1e8 0x18007dbf0, 0x180079400, 0x18007f330, 0x180067e30, 0x1800769a0, controller vf 0x18 0x180021c40 with its writer 0x18006d500 | a Sequence has 19 attributes, all read from its sequence object; five kinds of them hide when empty or identity. A PoseParameter has min and max from the container's merged table | thumbsrv ModelSequenceInfo.cs (new), ModelSequences.cs, ModelPreviewLists.cs `poseRanges`; compiled-attrs-sequence.ts (new, with test). Bugs found on the way: thumbsrv read the keys under wrong names (`m_keyValues`, `m_Data`), so no bind_pose sequence was recognised and /modelanim never sent `animated`; the S1 bind-pose sequences are now in the list |
| preview/compiled-attrs.ts:16 and :136, PhysicsBody and the five physics shape classes | registrars 0x1801ace10, 0x1801e2fb0, 0x1801ad440, 0x1801adae0, 0x1801ae220, 0x1801af010, 0x1801af760, 0x1801afeb0 with every getter; FUN_1801f1b10 and FUN_1801f4850 (the row fields' writers); vphysics2 body vf 0xf0 0x1800117d0 → 0x1801b1da0 with the shape boxes 0x18024bb80, 0x18024d9f0, 0x180250460, 0x1802420e0, 0x18025ad20 and the start box 0x180001120; shape vf 0xb0 0x1800404d0 → 0x1802564a0 → 0x180291c70, vf 0x40 0x18003f4d0; surface manager vf 8 0x1800729f0, vf 0x38 0x180072c70 | a body has mass, centre, HitGroup (always "", nothing writes it) and its box in body space; a shape has its mass and centre, the body's name, its surface's name, and its own geometry values | compiled-attrs-physics.ts, compiled-physics-box.ts (new, with tests); /modelrn sends each surface's name and gives an unknown hash the "default" surface. Bug found on the way: m_bindPose is 12 flat numbers in the shipped files and was read as empty, so bone models' body centres were NaN (lib/navgen/input/model-aggregate.ts; the nav gatherer reads the same field) |

## Confirmed

| marker | what was read | answer |
|---|---|---|
| preview/compiled-cloth-fe.ts:149, compiled-cloth-more.ts:231, FE +0x440 | vphysics2 ctor FUN_180114c80, loader FUN_1801334f0, post-load FUN_18011e230; every store to +0x440 in the 16 modules that could hold the class; meshsystem FUN_1800d2040 | always null: only the ctor and the destructors write it. m_MorphSetData goes to +0x428, which nothing reads |

## Not closed

| props/prop-choices.ts:65, half | 0x1805d0970 whole; 0x180744a10 compared with it instruction by instruction (268, only the field differs, +0xc0 for +0xb8); FUN_18091c110; meshsystem 0x18001b620, 0x18001bcf0 | Done: the two attachment lists (`model-attachments.ts`, `/modelparts`). The table takes the attachments of every mesh of every LOD, the port read LOD 0 only: fixed (no csgo model differs, 14006 looked at). Left: stream_name, from_name and select_meshids need the source mesh as ModelDoc imports it (FUN_1808295e0, 0x1806c9770). Also not read: which node's list Hammer shows with several nodes selected (the port takes the first, as for every row) |
| preview/compiled-attrs.ts:16 and :136, the Mesh class and the cloth classes with attributes | Mesh: registrar 0x1801b11d0, FUN_1809310d0, FUN_1801b91b0, the structs' registrars 0x1801b7430 and 0x1801b6790, choice lists 0x1801b88a0 and 0x1801b7150; meshsystem 0x18004a960, 0x1800361c0. Cloth: the vf 0x38 of all 41 classes | Mesh: every value but one kind is readable from the file. A draw call's input layout fields (and with them "Has Skinning" and "Blend Weights Per Vertex") are the runtime layout, which meshsystem makes per material: the material's vertex shader inputs matched against the stored fields, then some stored fields added. That needs each vertex shader's input signature, which thumbsrv does not serve. Cloth: 14 classes register nothing and now show an empty list; the other 26 with a registrar (Particle 0x18016c400 … Rod 0x180171070) read fields of vphysics2's runtime FE model; their keys and getters are listed by the registrars but the getters were not all read or ported. See I_CLOSED_G41_MODELDOC_NOTES.md |
| preview/md-ground.ts:49, the ground's scroll velocity | 0x1801ef6d0 and its caller the animation tick 0x1801ef040 (FUN_18052c6d0, FUN_18052e970), 0x1802277f0 | the velocity is the root motion of the tick. The browser preview plays no animation, so there is no tick to take it from. Port the playback first |
| components/popups/StreamVisualizerPopup.tsx:4 and modeldoc-view-toggles.ts:15 | FUN_1802362c0 (whole), FUN_180b393d0 (its walk), the popup's build 0x18011f840 and refresh 0x1801205e0 (only in part) | when it turns on, the stored stream name (session +0xeb8) is kept if the model's provider (FUN_1802324c0, vf 0) lists it, else the first name is stored. Left: the provider's list of streams, FUN_180b1a040 (called per scene object), the "Scale:" row FUN_1801260e0 and the stream draw. Nothing was ported |
| components/popups/UvMapPopup.tsx:3 | only the popup's build 0x180121db0 and refresh 0x1801237d0, in part | left: the UV view's own draw (the port has none), the two combos' fill, and the snapshot copy, which renders that draw |
| components/PreviewToolbar.tsx:20 | 0x180b8f7e0 and 0x180ba3aa0 (whole), 0x180b8c3a0 (its call list) | the popup is a frame (style 0x12, line width 1, margins 3) around the config widget, placed under the button. Re-roll draws a new random state per model config, then evaluates every config again (FUN_180955760). Left: the widget's rows (0x180b8fd60), FUN_180ba3cc0, FUN_180955760 (the config evaluation) and the random stream FUN_180ae8700. The browser also never fills the compiled preview state these buttons read, so they are always disabled |
| components/TimelinePane.tsx:20 | FUN_180634f10 (returns the AnimFile's +0xec), the vf 0x290 list already in timeline-model.ts | +0xec is the node's own start_frame attribute, not an importer's value: ported (third part). Left: the timeline item widget FUN_180a5e0c0 |
| components/NodeWidgets.tsx:6, BreakPiecePreview | ctor FUN_18014e140, vtable 0x18139b448, metacall 0x18004b1a0, vf 0xe0 0x1801bc0d0; toolframework2 0x1800481f0, 0x1800483f0 (call list) | the marker was wrong: it is one button, "Show Compiled\nBreakpiece Model", not a 3D view. The button and its "Cannot Find Model" box are ported (BreakPiecePreview.tsx). Left, marked there: opening a model that exists. That is ModelDoc on the piece's .vmdl, whose source the browser cannot read |
| modeldoc-layout.ts:51 | nothing new read | the default dock sizes follow from the size hints of every child widget through Qt's dock layout. They were not computed |
| hooks/use-entity-placeholder.ts:7 | nothing new read | a browser limit: a file the user picks has a name and no folder, so its asset is unknown |
| hooks/use-issue-blocks.ts:17 | nothing new read | left: whether resourcesystem's reload of the compiled model finishes before the rebuild a compile starts |
| props/sound-event-picker-dialog.tsx:17, Duplicate | nothing new read | a browser limit: it writes the addon's soundevents_from_tools.vsndevts and the manifest |
| props/sound-events-data.ts:15 | nothing new read | the rule is known (path index 0). Left: the generated list has no addon, so the port cannot say which events are the addon's |

## Stale notes

- docs/re/MAP_PARTICLES_ANIMATION.md §16.4 said the bind-pose test reads `m_keyValues`. The key is `m_SequenceKeys` and its value is read as a bool. Fixed in the doc and in thumbsrv.
- The comment in ModelAnim.cs that VRF's animation list is the engine's sequence list was wrong: VRF has no entry for a CBindPoseSequence. Fixed.
- docs/re/I_CLOSED_G24_MD2.md and components/NodeWidgets.tsx called BreakPiecePreview a 3D view. It is a button. Both corrected.

## Second check (2026-12-23)

Each row read again from the binaries by another agent. "Holds" = the named code says what the row says and the port does
it. Counts are over csgo's pak01 (14,007 models).

| row | verdict | what was read, and what is left |
|---|---|---|
| cloth binding (compiled-cloth.ts:50) | holds | all of the row's meshsystem functions, vphysics2 0x18011e230 / 0x18011d570, rows 0x18018e090, 0x180192a20, 0x1809470a0, 0x180932bb0. The engine also wants the RBF object built (+0xb8); the port goes by the counts in the file |
| FE +0x440 (confirmed row) | holds | the stores the first pass left: server 0x180c99340 and 0x1813c9a00 (unrelated classes), vphysics2 0x18013e236 (schema registration), 0x18027bbb0 (floats of another struct), 0x18009b49e (a free storing 0). None writes an FE morph set |
| vertex records (vertex-attach-search.ts:18) | holds, one fix | 0x18002af80 whole and 0x18002d740 whole: they differ in index width only. The record uses the stored indices without m_nBaseVertex, `/model` serves them with it: `vertsOf` takes it off (0 of 18,548 draws have one). Meshlet-only vertices stay unserved |
| inverse bind poses (vertex-attach-skin.ts:13) | holds | 0x18029eb70, 0x180b34c40, 0x180b34bb0, 0x18091d5b0, 0x18091d800. In 14,867 LOD 0 meshes no two mesh bones share a model bone, so keying by model bone is the same. Not read again: weight 1 for a mesh without blend weights. §14's [I] on entry check 2 (preview +0x288, bit 1 of +0x18) stays open |
| D_BORDER (ModelDocPrimHelpers.tsx:9) | holds | pixel programs s0, s10, s22 with D_BORDER 1: strict comparisons, border before the alpha test. Defaults 1 px and 0 from the shader's own source. The 31 sites are 27 calls of 0x180b117b0 and 4 other calls of 0x180b11480; the one inside 0x180b117b0 is not counted, so none is missing |
| sequence bounds (ModelDocBounds.tsx:10) | holds, three fixes | 0x18020f960, 0x18091df20, 0x180079bd0, 0x18007ca00, 0x18007ea20, 0x1800790f0, 0x18004a350, 0x180070d30, 0x180075f80. (1) A mesh with no scene objects has the box (0,0,0)-(0,0,0), which joins the union; it added nothing. (2) An S1 sequence is backed only by an animation of its own or an earlier group; the port took any. (3) see the attributes row. No csgo model has a case of any of the three (79 have include models). Still never run on real data: the per-bone branch. Not checked: the name of a sound slot |
| neutral pose (md-neutral-pose.ts:15) | holds | 0x180920bf0, 0x180921930, 0x180082930 / 950 / 9b0 / 9f0, 0x18007eeb0 / eed0 / ef30 / ef70. Shares fix (2) |
| clip browser (clip-preview-model.ts:23) | holds | 0x180a40cf0, 0x180a411c0, 0x18005c430, 0x18005eb80, 0x180053080, 0x18006b540. 0x180092250 (whole but for one branch, a name with no extension) rejects no asset type: it packs a path into an id from string tables, and in find-only mode a folder, name or extension not in the tables means "unknown path". So the row rests on the missing vnmclip type and the info files, not on this function. `graphSkeletons` is still filled by nothing, so a document with only a default graph reference starts with an empty filter |
| Materials combos (compiled-materials-load.ts:7) | holds | 0x18000c720, 0x1800a59f0, 0x1800a5bd0, 0x1800ac5e0, 0x180011550. pc against Vulkan, all 208 vertex programs: 1 (slang_syntax_test) has no pc file, 4 differ, only in S_TOOLS_ENABLED's range (0..1 on pc). 15 rules name one of the three combos; depth_only's alone reads a static (wrong, see the third part) |
| GroomGroup (node-checks.ts:165) | holds | 0x180784960, 0x18077a010, 0x180783340, 0x180585700, 0x180ad3420, 0x180ad34d0, 0x180ad1210, 0x180ae4680, 0x1800ede90, assetsystem 0x180052850. Not read: the writer of the asset's cached data. Both sources go through the same parser, so it matters only if the cache is older than the file |
| hit groups (prop-choices.ts:14) | holds | client.dll 0x181afaaf0 and the installed server.dll 0x1817eb7b0: 14 names and values, no metadata on any |
| Sequence and PoseParameter attributes | holds, one fix | 0x1801a7cf0 and its getters, 0x18007f330, 0x180067e30, 0x1804aea80: a fetched name the model lacks has index -1, which answers sequence 0; the port answered 0 frames, 0 fps (no csgo model has one). Not read: registrar 0x1801b3150, and "Is Snapped" of an animation without m_sequenceParams |
| PhysicsBody and shapes attributes | holds | the 8 registrars with their getters, the box functions and the surface manager calls |

Known difference, not fixed: two S1 sequences of one name in one group are two sequences in the engine (0x180075f80 adds the
group's names after its loop); thumbsrv's list is keyed by name and keeps the first. No csgo model has such a pair.

Outside the area: `model-aggregate.ts` reads both forms of m_bindPose, and its readers (agg-start-pose.ts, model-agg-body.ts,
model-body.ts) take 12 numbers. The bind-pose sequences now in `/modelanim` match the engine's list; its readers go by name
or index and skip `delta` only, as Hammer's 0x1810a9e20 does.

## Audit (2026-12-23)

**5 closed:** inverse bind poses, D_BORDER, neutral pose, the Sequence and PoseParameter attributes, the physics attributes.

Read now, and settled:
- **PoseParameter:** registrar 0x1801b3150 makes "Min" (getter 0x1801ba090) and "Max" (0x1801ba130) and nothing else.
- **"Is Snapped" without m_sequenceParams:** the ctor 0x180082550 copies CAnimDesc +0x1c8 / +0x1cc (the fade times) to +0x3c / +0x40; vf
  0x88 (0x180082840) is "both are 0" for every sequence of an animation. A missing block leaves them 0: true, as thumbsrv answers.
- **Weight 1 without blend weights:** meshsystem 0x18002c916 writes 1.0 to the first weight of each record when the layout has no
  weights.

Confirmed instead of closed, because the port did not change: Materials combos, hit groups.

Narrowed:
- **cloth binding:** the engine asks for the built RBF object (+0xb8); the port goes by the counts in the file.
- **vertex records:** vertices that only meshlets use are not served.
- **sequence bounds:** of two S1 sequences of one name in one group the port keeps the first; the per-bone branch has run on no real
  model. The slot name is read: 0x18020f960 passes it only when the slot's +0x540 object is null or empty.
- **clip browser:** `graphSkeletons` is filled by nothing, and one branch of 0x180092250 is unread.
- **GroomGroup:** the writer of the asset's cached user data is unread.

## Independent check (2026-12-24, branch `bugcheck-modeldoc`)

Read again: the neutral pose (0x180920bf0) and the PoseParameter getters (0x1801ba090, 0x1801ba130, 0x18091e8c0, 0x18091b550). They hold;
for a parameter the model lacks the getters answer 0 and 1. The other rows: the port's code only, no bug seen, the functions were not read again.

## Independent check, second part (2026-12-24, branch `bugcheck-modeldoc2`)

Read again in the binary, all hold: the Sequence attributes (0x1801a7cf0, getters 0x1801b9ad0 to 0x1801b9ed0), the inverse bind poses (0x18091d5b0,
0x18091d800, 0x180b34c40), D_BORDER's dll side (0x180b117b0, 0x180b11480), the physics attributes (0x1801ace10, 0x1801e2fb0, 0x1801ad440 to
0x1801afeb0, 0x1801f4850), the rest of the neutral pose (0x180921930) and the hit groups (client 0x181afaaf0).
Read in part: FE +0x440 (vphysics2 only: a constructor's zeroing and a reader, 0x180132cb7, 0x180133f66; the other modules' stores not again) and
the Materials combos (materialsystem2 0x18000c720, 0x18002a7b0; the shader files' rules not again).
Not read again: 0x18029eb70, tools_sprite's pixel program, 0x1801f1b10, vphysics2's box and mass functions.

## Third part (2026-12-24, branch `modeldoc-rest`)

The functions the independent checks had read only in part, read whole:
- **Materials combos:** materialsystem2 0x18000c720, 0x18002a7b0, 0x180035770 (the order the modes are tried in) and the rules of all shader
  files again. The sentence "no rule reads any of them" was wrong: rules naming S_MORPH_SUPPORTED (depth_only, generic, solidcolor) and
  S_TRANSLUCENT (generic) exist. The two flags still come out as ported (comment in `compiled-materials-load.ts`).
- **FE +0x440:** the other modules' stores looked at again; none writes a morph set. **0x18029eb70**, the **tools_sprite** pixel program and
  vphysics2's box and mass functions hold.
- **0x1801f1b10** (the compiled tree) whole: joints, lists and LODs hold. Two differences, both fixed: an attachment without 1 to 3
  influences ends the whole fill (0x1801f3553), and an IK joint with an empty name reads `<unknown>`.

The narrowed rows:
- **Cloth binding: closed.** The object at +0xb8 is made by the constructor 0x1800c2d30 for every binding, and the loader 0x1800cb710 fills it
  through 0x180104090 from the counts in the file and uses it without a test. The test in 0x1800c91f0 can fail only when memory runs out, so
  the counts are the whole rule.
- **Clip browser: closed.** The unread branch of assetsystem 0x180092250 takes a name without an extension: it is interned whole, with no
  extension id, and no type is refused. An AnimGraph2's skeleton is CNmGraphDefinition's m_skeleton (+8, 0x1800fbc70): ported
  (`clip-graph-skeleton.ts`, thumbsrv `/vdata` of a .vnmgraph). All 232 graphs of csgo have one.
- **GroomGroup: closed.** The asset's cached user data (vf 0xc0, 0x180052850: info +0x20 when bit 0 is set) has one writer, 0x1800524e0 ("Assigning
  replacement buffer to '%s' with parent '%s'", called at 0x1800cebef), and 0x180051c30 clears it: the compile in memory of a material that
  is open, unsaved, in the Material Editor. Without one the file on disk is read, as the port does; the browser has no such editor.
- **Sequence bounds: open for equal names only.** animationsystem 0x180079bd0 whole: the per-bone branch is what ModelSequenceBounds.cs does.
  0x180075f80 adds the S1 sequences, then m_localMultiSeqDescArray (+0x58) and m_localCmdSeqDescArray (+0x88), and only then enters the
  names, so two sequences of one name in one group are both in the list. Scan of all 14,007 csgo models (946 with an ASEQ block, 1,756 S1
  sequences): no multi, command or synth sequence and no equal names. The change belongs in ModelSequences.cs, which other branches hold: one
  list entry per descriptor (a name loses only to an earlier group), the multi and command entries after the S1 ones.
- **Vertex records: open for meshlets only.** meshsystem 0x18002af80, the meshlet half: with meshlet data and a draw whose meshlet count
  (+0x18) is not 0, a meshlet (0x18 bytes: +0xc vertex base, +0x10 offset in the packed u32 array, +0x14 vertex count, +0x15 triangle
  count) is taken whole when one of its vertices ((packed >> 18) + base) lies above the draw's largest index; its vertices are appended,
  first use first, then its triangles (three 6-bit local indices, bits 0-5, 6-11, 12-17). No csgo model has meshlets, and `/model` does not
  serve them (CompiledModels.cs, ModelExport.cs, held by other branches).

From "Not closed":
- **TimelinePane, the Absolute Frames offset: closed.** 0x18010b602 to 0x18010b679 look the active animation's name up in the session's document
  (0x1805e0b10 in the AnimFile's scope, IsA 0x180636410) and take +0xec, 0 unless positive. +0xec is the node's start_frame attribute (GetFrames
  0x180632090 tests it against end_frame +0xf0: "Invalid Start Frame %d > End Frame %d"). The port passed 0 always: `activeStartFrame`.

(select_meshids is done since: see I_CLOSED_G29_MODELDOC.md.)
The three lists of props/prop-choices.ts:65, read, still open:
- **select_meshids** (0x1806c9770, element rows through 0x180618fa0): one choice per entry of the op's own mesh (node +0xc0, entries +0x1e0 / +0x1e8), in entry
  order, repeats kept, text and value the entry's meshID (0x18054f7f0). The port has that mesh (`mesh-source/md-mesh-pick.ts` `evaluatedMesh(...).entries`).
  The change that closes it: `components/MdTreeRow.tsx` and `components/ModelDocPropertyEditor.tsx` (both changed on another branch) pass the row's node to
  `choicesOf` and read the version of a cache that evaluates the file (its read is asynchronous here), as they do for `model-attachments.ts`.
- **stream_name, from_name** (0x1808295e0): the node's own list +0xb8 / +0xc0, each name once (case-sensitive), then the value itself when it is not in the list.
  The list is filled when it is empty by 0x180822a40: from the first ancestor with a source holder (vf 0x278, its vf 0x20 loads the mesh; names by 0x1808226a0), else
  from the vf 0x38 names of the attributes of the siblings of one type (0x1805f51b0). Left: 0x1808226a0, which streams it names, and the sibling type; the browser's source
  mesh keeps no stream names (`md-mesh.ts`).
