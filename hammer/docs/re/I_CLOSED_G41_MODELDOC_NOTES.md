# G41: the ModelDoc editor's open notes

Read a second time. The rows on the compiled Mesh, the Bone Merge Tool, the surface text, `archetype-checks.ts`, needsCompile, Copy/Rename and
sound events are changed: see I_CLOSED_G42_NOTES_RECHECK.md.

Branch `close-modeldoc-notes`. Addresses are modeldoc_editor.dll 20261124 unless another file is named. One row per note.

## Closed

| Note | Read | Answer | Change |
| --- | --- | --- | --- |
| `components/BoneMergeTool.tsx`: the tool's key context | 0x1800baff0, 0x1800bdb00, 0x1800bdb40, 0x1800bccb0, 0x1800bbcc0, 0x1800bd950, 0x1800bd400, 0x1800bd980, 0x1800bc180, 0x1800bc630, 0x18003d400, 0x1805dd120, 0x1802090a0 (the event's senders); modeldoc_editor_key_bindings.txt | Undo, Redo and Delete work on the private document while focus is in the tool. Steps: "Add" (Load too), "Merge", "Remove", "Clear". Another document in the session drops both lists and clears the models, which is itself one unlabelled step | `bone-merge-history.ts`, `useContextKeys` in `use-modeldoc-keys.ts`, `BoneMergeTool.tsx` |
| (found on the way) the attachment type in the tool's prefabs | 0x180745890, 0x1800bc630 | The attribute's text is `bonemerge`; `MODEL_CONFIG_ATTACHMENT_BONEMERGE` (0x18122d0b8) belongs to the compiled model. Load and Merge found nothing in a prefab Hammer wrote, and Hammer nothing in ours. They also copy every attribute of a found node (vf 0x220), not only the model, and skip one without a model | `bone-merge-model.ts` |
| `node-widgets/ImportFilterEditor.tsx`: the hovered mesh in the view | 0x180159c60, 0x180158110, 0x180158180, 0x180159de0, 0x18008b4e0, 0x180b791a0, 0x180b751c0, 0x180b77c00, 0x181374408 | The helper marks every draw group of that mesh name with a yellow wire box (twice: 0x1e00ffff over everything, 0xc800ffff depth-tested) and its name at the centre. Leaving the widget, not the row, takes it away | `source-views/mesh-name-highlight.ts`, `use-mesh-highlight.ts`, `ModelDocMeshBoxes.tsx` |
| `preview/compiled-attrs.ts`: the compiled Mesh's attributes | 0x1801b11d0, 0x1801b7430, 0x1801b6790, 0x1801b88a0, 0x1801b7150, 0x1801da730, 0x1809310d0, 0x1801b91b0, 0x18019a7b0, 0x1801b2160, 0x1801b11b0; meshsystem.dll 0x18004a960, 0x1800361c0, 0x180174d50, 0x180078b90, 0x180049520; rendersystemdx11.dll 0x18004ac30, 0x18004c4d0, 0x18004b0e0, 0x180047100 | The missing piece was the material's vertex shader inputs, which `/material` has served since. The layout is the stored fields, matched to those inputs only when the draw call carries MESH_DRAW_INPUT_LAYOUT_IS_NOT_MATCHED_TO_MATERIAL; names lower-case, sorted, all buffers joined. The Color Format list stops at 46 of 90 formats because the code looks for the end in steps of two | `compiled-mesh-attrs.ts`, `compiled-mesh-layout.ts`, `compiled-mesh-structs.ts`; thumbsrv `ModelDrawCalls.cs` (`/modelparts` `refMeshes[].draws`). The rows need the new thumbsrv; with an older one the item keeps its empty list |
| `node-widgets/PhysicsShapeEditor.tsx`: the surface text (one half of the note) | 0x180165790 lines 551-596; vphysics2.dll 0x1800729f0, 0x180072d10, 0x18044bb00 (schema) | Lookup by the hash of the lower-case name, own density / thickness / description; no answer of the manager for an unknown name (`found` 0), so the text is red "Unknown surface property" | `node-widgets/surface-info.ts`; thumbsrv `/surfaces?info=1`. Until the new thumbsrv runs the text stays empty; before, every surface was called unknown |
| `node-widgets/BreakPiecePreview.tsx`: what the button opens (narrowed: the case without a source file stays) | 0x18004b1a0, 0x180ba0fe0, 0x180b9ff60, 0x180ba0360, 0x1802001e0, 0x180225970, 0x180223e50, 0x1805db3e0 | The asset's content file is opened in ModelDoc like any file. The old note was wrong that the browser cannot read it: the server's content route serves the install's content tree, which ships 1,975 `.vmdl` files. Without a source ModelDoc opens the `.vmdl_c`: an empty read-only document with only the compiled preview | `open-model-asset.ts`; `/api/content` reads `.vmdl` and `.vmdl_prefab`, read-only |
| `node-widgets/mesh-op-buttons.ts`: Select by Lasso's "Return to Lasso viewpoint" (this button only) | 0x1806f2300, 0x18052a330, 0x18052b940, 0x1806a3850, 0x180236d00, 0x180b49dd0, 0x180b1b980, 0x180b1b960 | The preview's camera takes the lasso's position and angles without the roll; orbit distance and fov stay. No undo step. It needs no mesh op, so it did not have to wait | `lassoViewpoint`, `GenericButtons.tsx` |

## Confirmed

| Note | Read | What holds |
| --- | --- | --- |
| `props/sound-event-picker-dialog.tsx`, the double click's box | 0x180bb1820 | Duplicate / Reference / Cancel and their order as ported |
| `modeldoc-files.ts`, OpenFile | 0x180ba0360, 0x180225970 | the order of the checks and what a failed load leaves |
| `components/GroomInfo.tsx`, a node without data | 0x180156830, 0x18077d1e0 | the constructor sets +0x170 to 0, and without it the job never starts, so the label and table stay as they are |

## Not closed

| Note | Why |
| --- | --- |
| `components/BoneMergeTool.tsx`: the listed models on the preview's model (p+0x410 = 1) | the preview draws no attached models; that is posed-model.ts and render-state.ts, off limits here |
| `node-widgets/BreakPiecePreview.tsx` → `open-model-asset.ts`: a model without a source | read (0x180225970, 0x180223e50): an empty read-only document with the game model as compiled preview. The port's preview draws only what a compile of the session wrote (use-live-build.ts, off limits) |
| `props/sound-play.ts` and the second note of `sound-event-picker-dialog.tsx`: events with several files | soundsystem.dll's start 0x1801d23a0 → 0x1801dac20 runs the event's operator stack. It was not read; it is not in the Ghidra project |
| `props/sound-event-picker-dialog.tsx`: Duplicate | 0x180bafe30 is read. It writes the event into the addon's content folder and `soundevents/soundevents_manifest_devonly.vrman`, adds both to Perforce and changes the running sound system. The server writes only maps, and CS2 ships no such manifest (Hammer then shows "Unable to fine manifest …" and goes on) |
| `components/SoundEventPreview.tsx`: the selected row plays in the sequence slot | needs the preview's animation playback, off limits here |
| `archetype-checks.ts`: eleven checks | each runs only when model_archetypes.txt names it, and CS2's names none. Five are read ("has" 0x180038ba0, activity 0x180032110, animation 0x1800321d0, attachment 0x1800323b0, bone 0x180032ab0), the other ones are not |
| `model-archetypes.ts`: the other wizards of the registry | 65 dialogs, each its own port; CS2's file names none of them |
| `modeldoc-error-list.ts`: a prefab's children | the rules are read (0x180750f00): a child must be a clone of a source node, and its place is checked against the prefab's parent, or inside the source for the Global Prefab List. The port does not instance prefab sources, so it has no clones to ask |
| `modeldoc-compile.ts`: needsCompile | assetsystem 0x18006f6f0 compares the fingerprints of the compiled file's inputs with the content files. No route serves the asset info or those fingerprints |
| `modeldoc-layout.ts`: dock sizes | Qt's layout pass over the size hints of every child widget; the port's widgets have other sizes |
| `hooks/use-issue-blocks.ts` | when a resource reload lands is the timing of Hammer's threads |
| `components/ModelDocMenuBar.tsx`: Debug Compile Steps | it steps the compiler inside the process (0x1800c2260); the server's compiler runs apart |
| `components/ModelDocMenuBar.tsx`: Copy/Rename | assetrename.dll (AssetRenameSystem_001 vf 0x68) was not read. It renames files in the content folder, which the server does not write |
| `components/PreviewToolbar.tsx`: the config widget | 0x180b8fd60 and its rows need the model config system on the drawn model (render-state.ts and posed-model.ts, off limits), and the re-roll 0x180ba3aa0 its random stream |
| `node-widgets/ChildDocumentViewer.tsx` | ChildDocument nodes are made by the finalize (0x18076a400 through IModelDocLoaderUtils vf 0x60), which is not ported |
| `node-widgets/GroomInfo.tsx`: the statistics | needs an Alembic reader ("AlembicLoader_GroomMeshFile", 0x1807807d0) and the decimation job. What writes +0x170 is still not found; the statistics have no input without it. CS2's content has no `.abc` file |
| `node-widgets/ImpostorEditor.tsx` | needs the finalize (vf 0x60) and the capture render (0x18078c410, 0x18078ac60), then writes textures into the content folder |
| `node-widgets/PhysicsShapeEditor.tsx`: mass and shape lines | needs the compile of one node's physics (resourcecompiler 0x1802c5920); physics is off limits here |
| `node-widgets/PrecomputedTransmissionEditor.tsx` | needs the source mesh loader (vf 0x58) and the spherical harmonics bake (0x18029acc0), then writes textures into the content folder |
| `preview/compiled-attrs.ts`: 26 cloth classes | cloth is off limits here |

Not touched, off limits: the markers of `AnimationControls.tsx`, `use-model-level.ts`, `ClothChainTable.tsx`, `md-cloth-chain-helper.ts`,
`md-transform-block.ts`, `selection-tool.ts`, `posed-model.ts`, `render-state.ts`.

## Not closed: waits for the convert-export branches

Read on convert-export-check4 (0461092b) and convert-export-close. The markers stay as they are until one commit holds them all.

| Note | What answers it there | Left to connect here |
| --- | --- | --- |
| `outliner-skeleton.ts` | check4 `mesh-source/md-op-input.ts` walkFile (`mesh.bones` after the ops), `md-skeleton.ts`, `model-convert/source-skeleton.ts` fileSkeleton (0x180264808), mergeSkeleton (0x18033ab60) | one more 0x1805f0930 per input file into `inputSkeletonDoc`, which has to wait for the files |
| `hooks/picker-go-to.ts` | the same bones | nothing of its own once `inputSkeletonDoc` has them |
| `node-widgets/pick-names.ts` | the same bones | nothing of its own |
| `pick-nodes-dialog.tsx` | the same bones | mode 1 reads `inputSkeletonDoc` instead of the compiled model's bones |
| `props/pick-lists.ts` | the same bones | the "Skeleton" tree takes them |
| `node-widgets/widget-inputs-load.ts` | md-op-input.ts evaluateMesh, the final mesh of a file | 0x18020d3b0 / 0x18020bf30: the materials of each file's mesh into `defaultGroupMaterials` |
| `node-rename-refs.ts` | check4 (e31faa79): the order of RenameBone 0x1802eb550, 0x180216570; `source-vsnap.ts` renameSnap (0x1802fe710) | count a node as updated when its loaded file has the bone |
| `node-widgets/mesh-op-buttons.ts`, the four buttons left | md-op-input.ts evaluateMesh with `kept` (each op's selection) and `md-op-select-table.ts` | the bounds formulas of I_CLOSED_G29_MODELDOC.md "Not closed" over that mesh and selection |
| `components/node-widgets/GenericButtons.tsx` | the same | passes the evaluated mesh to `meshOpClick` |
| `node-widgets/material-group.ts` | md-op-input.ts: every op has its Apply | the names of Replace Materials after the ops before it |
| `replace-node-dialog.ts` | the same | the hull file's mesh after its ops, instead of null |
