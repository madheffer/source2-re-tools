# Repeat Command (Shift+G) and the Command History

Reversed from hammer.dll **20261112** (the Ghidra / ReVa build). Addresses in the text are for that build. §9 maps
them to 20261124. Tags: [D] decompiled and ported as read; [I] inferred, with the reason given; [N] read but not
ported (§8 lists every hookup).

Port:
- `web/src/features/edit/command-history.ts` (history, listener, label, repeat, typed merge);
- `edit/selection-mode-command.ts`, `edit/paste-special-command.ts`;
- `viewport/gizmo-record.ts` (the transform record), `viewport/gizmo-history.ts` (the listeners' drag end),
  `viewport/gizmo-replay.ts` (the gizmo commands' Execute);
- `lib/keybind/bind-manager.ts` (the listener list, `hasCallback`) and `features/commands/bind.ts` (`bindTargetId`);
- `scripts/gen-data.mjs`, which writes each descriptor command's callback `phases` into `src/data/hammer.json`.

- `features/command-history/` (the pane, COMMAND_HISTORY.md).

Tests: `edit/command-history.test.ts`, `edit/command-history-ops.test.ts`, `lib/keybind/bind-manager.test.ts`.

## 1. The history [D]

`CHammerEditorSession` +0x170 count / +0x178 items: a CUtlVector of `IHammerCommand*`, one per session.

`AddCommand` 0x18014a700:
1. At 100 entries, the oldest is destroyed (vf0(1)) and removed.
2. The new command is appended.
3. If session +0xb0 is set and +0x100 < 1, FUN_1801552e0 dispatches an event to session +0xb8 and to (+0xb0)+8.
   These are the session's event targets (APP.md: the same dispatch as FireActiveToolChange 0x18033a800).
   The Command History pane subscribes to it (0x1801b3800, EventCommandHistoryChanged_t) and refills
   (COMMAND_HISTORY.md §1); the browser counts it in `cmdHistoryRev`.

`IHammerCommand` vtable:

| slot | meaning |
|---|---|
| vf0 | destructor |
| vf1 | Execute |
| vf2 | GetName |
| vf3 | IsNotRepeatable |
| vf4 | AsGizmoCommand: non-null for the two gizmo commands |
| vf5 | (gizmo commands only) GetRecord, returns this+0x10 |

The classes:

| class | vtable | vf1 Execute | vf2 name | vf3 | vf4 |
|---|---|---|---|---|---|
| CHammerBindableCommand (0x20 bytes) | 0x181df4100 | 0x18012ce90 | +0x10 command name | 0x18012cf00: (flags >> 1) & 1 | 0 |
| CPasteSpecialCommand | 0x181df8060 | 0x1801399d0 CMapDoc::PasteSpecial | "Paste Special" | 0 | 0 |
| CHammerSelectionModeCommand (0x20) | 0x181df8090 | 0x180138ec0 | +0x18 text | 0x180089680: 1 (never) | 0 |
| CMeshSelectionGizmoCommand | 0x181ddf590 | 0x1800b0fa0 | +0x120 undo text | 0 | this |
| CObjectSelectionGizmoCommand (0x130) | 0x181e3f4e0 | 0x180396fe0 | +0x128 undo text | 0 | this |

CHammerBindableCommand fields: +8 bind target id, +0x10 command name, +0x18 descriptor flags (+0x2c of the bind
descriptor's command entry).

## 2. RepeatCommand and the Edit menu [D]

`HammerEditorSession/RepeatCommand` 0x180148c80 (Shift+G):
1. Walk the history from newest to oldest.
2. Skip null entries and entries whose vf3 is true.
3. Run the first entry left with session +0x168 set to 1 around its vf1, then return.

`UpdateEditMenu` 0x1801d0d30 walks the same way and **stops** at the first entry whose vf3 is false. The item
then reads `Repeat command: %s` with that entry's vf2, enabled. With no such entry it reads "Repeat Command",
disabled. So the label names the command Shift+G will run.

(UI.md said the walk does not stop and names the oldest entry. That was wrong, and the browser had copied it.
Both are fixed.)

## 3. What gets recorded

### 3.1 Bound commands: the session's listener [D]

- `CHammerEditorSession::Activate` 0x180137350 registers the session's `IBindableCommandListener` (session +0x70)
  with the bind manager through FUN_181311950. The list sits at manager +0x3e0 / +0x3e8.
- `InvokeCommand` 0x18130d840 calls the command's vf0(target, phase), i.e. `CBindableCommand::Execute`
  0x1800a5ec0. That returns false when the std::function slot at +0x78 + phase·0x40 is empty.
- Only when it returned true are the listeners told (target, command, phase). There is no enable predicate and
  no bind-flag test on this path.
- Listener vf0 0x18014aa60 records when session +0x168 is 0, the phase is 0 or 5, and descriptor flags +0x2c
  have bit 0. It allocates a CHammerBindableCommand with the target's id, the name and the flags, and calls
  AddCommand.
- A command with callbacks in both phase 0 and phase 5 is recorded twice. In the bindings no flagged command has
  both: flagged commands are phase 5 only, or phases 0 and 3 (Add/RemoveFromSelection*), so they are recorded at
  phase 0.
- Menu items and toolbar buttons (CQBindableCommandAction) go through the same InvokeCommand, so they record
  like keys.

The port:
- `BindManager.call` runs the handler, then the listeners when `hasCallback(context, command, phase)` is true.
- `hasCallback` reads `phases` from hammer.json (gen-data.mjs: (slot − 0x40) / 0x40 of every bindings.json
  callback).
- Every phase goes through `call`: press, held / repeat, drag, release, cancel, and `invoke` for menus and the
  palette. `registry.reg` runs commands through `bind.invoke`, so a palette run is recorded as Hammer records an
  action.

Flags bit 0 (and bit 1, "not repeatable") per command come from bindings.json `flags_2c`:
- 3 (recorded, not repeatable): ClearSelection, SelectAll, InvertSelection, SelectParent and the mesh tools'
  selection-growing commands (SelectLoop, Grow/ShrinkSelection, ...).
- 1 (recorded and repeatable): DeleteSelection, Paste and most mesh and selection-tool operations.

180 commands in all (§8.6 lists those the browser has no handler for).

### 3.2 Paste Special [D]

HammerEditorSession/PasteSpecial 0x180139c00:
1. Show the dialog.
2. On OK, create a CPasteSpecialCommand holding the dialog's settings.
3. Execute it (vf1).
4. AddCommand.

The command is repeatable, so Shift+G pastes again with the same settings. vf1 measures the point under the cursor
again each time when "Start at center of original" is off (TOOLBAR.md Appendix G §4).

### 3.3 Selection mode changes [D]

`Cmd_SelectionModeGroups_etc` 0x180138f70 handles the SelectionMode* commands:
1. Mode 6 returns unless FUN_18097d790(game settings, 0xd8) passes. This is the GameFeatureSet test
   (OVERLAYS_NAV_DETAIL.md §2.2). CS2 is CounterStrike, bit 7, which is in 0xd8, so it always passes here.
2. Pick the conversion kind from the session's modifier tags (0x1813069d0 on the session's bind target +0x58):
   - tag 0 SelectionConvert (Alt) → 1 "Convert selection";
   - else tag 2 SelectionBoundry (Ctrl) → 3 "Convert selection boundary";
   - else tag 1 SelectionConnected (Shift) → 2 "Convert selection connected";
   - else 0 "Change selection mode".
3. Call `CmdCb6_ManipulationModeSelection_etc(session, 0)` (0x1801382a0). This is the ManipulationMode* keys'
   release. At key state 0 it does nothing. At 2 it restores the pushed tool and mode. Otherwise it empties the
   manager's slot +0x68.
4. Call the selection manager's SetSelectionMode(mode, kind) (FUN_1808a3620).
5. AddCommand(CHammerSelectionModeCommand{session, mode, kind, text}).

The command is never repeatable. Its Execute (0x180138ec0) repeats steps 3 and 4 with the kept mode and kind.
Port: `selectionModeCommand`, which reads the modifiers with `bind.chordHeld`. [N] The store's mode change
converts as kind 0 does. ConvertFrom's kinds 1–3 (SELECTION.md §5 table) are not in it (§8.4).

### 3.4 Gizmo drags, typed values and nudges [D]

Each helper hands its listener a transform record (§4) at begin, every tick and at the end.

**CToolSelection** (the object tool; listener at tool+0x370, vtable 0x181e3f1f8):
- vf0 0x1803a7190 is the begin. It sets +0x42 when it begins, and +0x43 when modifier 3 (CloneSelection,
  Shift) is held.
- vf1 0x1803a7430 runs every tick. On the first tick of an armed drag, +0x44 = 1 whether or not Shift is still
  held; the clone itself only happens when it is.
- vf2 0x1803a7cb0 is the end, run only when +0x42 is set:
  1. Call the end FUN_18039b840.
  2. If the manipulation mode is not 4 (Pivot, CToolManager +0x64) and FUN_1803a7f90 did not merge the record
     (§4.2), push a CObjectSelectionGizmoCommand with:
     - a copy of the record;
     - the clone byte from +0x44;
     - the newest undo group's description (GetActiveUndoHistory → FUN_18152aad0: CUndoHistory +0x24, "" when
       empty).

**CBaseMeshSelectionTool** (vertex, edge and face tools), vf2 0x1800b3640:
1. Copy the record. When the tool's gizmo (vf 0x1d0 → vf 0x20) is type 4, clear flag 8.
2. Run the final update FUN_1800b2630.
3. Unless the manipulation mode is 4:
   - set flag 8 when the transform space is local (g_HammerSettings +0x38, getter 0x1802c3810);
   - set 0x80 when the drag extruded (+0x14f, which is then cleared);
   - push a CMeshSelectionGizmoCommand unless the record merged.

Typed values (the helpers' vf34) end through vf51 with 0x200. Nudges (ToolSelection/Nudge*, helper vf38 →
translate 0x1806bea10 / rotate 0x1806c2be0) run a whole begin / update / end and end with vf51(0), so they are
recorded like drags.

Port:
- `TargetDrag.record` is kept per tick by `gizmo-target.ts`.
- `endGizmoDrag(td, typed)` replaces `td.end()` in the four gizmos and the four typed paths.
- `nudge.ts` calls `recordGizmo`.
- The block tool's box target has no record, and records nothing: CToolBlock has its own listener.

## 4. The transform record (0x110 bytes) [D]

| offset | field |
|---|---|
| +0x00 | helper type: 0 translate, 2 rotate, 3 scale, 4 box. 5 is tested in CPolyFaceSelectionSet vf61 (§8.2) |
| +0x04 | 3x4 world matrix M, the whole transform |
| +0x34 | angle in degrees |
| +0x38 | pivot |
| +0x44 | 3x4 gizmo frame |
| +0x74 | scale handle offset |
| +0x80 | that offset scaled |
| +0x8c | scale, in the frame |
| +0x98 | translation |
| +0xa4 | rotation axis, in the frame |
| +0xb0 | second frame (FUN_1800cefd0 refills it on object replay) |
| +0x108 | flags |

Flags:

| bit | meaning |
|---|---|
| 1 / 2 / 4 | texture lock, scale lock, component lock (0x18011c9c0 from g_HammerSettings +0x35 / +0x34 / +0x36, gated on +0xdf0). Nothing reads them back from a record |
| 8 | each node (component) in its own frame |
| 0x10 | scale |
| 0x20 | the uniform scale handle |
| 0x40 | rotation |
| 0x80 | extrude (mesh tools) |
| 0x200 | a typed value |

### 4.1 Flags per helper (vf46)

| helper | address | flags |
|---|---|---|
| translate | 0x1806be940 | base \| 8·local |
| rotate | 0x1806c2b40 | base \| 0x40 \| 8·local |
| scale | 0x1806c1620 | base \| (0x30 for handle 1, the uniform one, else 0x10) \| 8·(local and helper +0x1f8 == 1, i.e. several objects) |
| box | 0x1806bcd20 | base \| (0x18 when local with several objects, else 0x10) |

Port: `helperFlags`, `lockMask` (`gizmo-record.ts`).

### 4.2 Typed-value merge, FUN_1803a7f90 [D]

When the record has 0x200 and the newest history entry's vf4 is non-null, it folds in and nothing is pushed:
- translation is added;
- scale and the scaled offset are multiplied per component by the typed scale;
- angle is added;
- M = ConcatTransforms(typed M, entry M) (FUN_180bf88a0).

The entry's flags, frame, axis and pivot stay. The merge does not look at the entry's kind or tool, so a typed
scale can fold into a translate entry. Its M then carries both, and a flagless entry replays through M (§5.1).

Port: `mergeTyped`, `mergeTypedRecord`.

## 5. Replaying a gizmo command [D]

### 5.1 Objects, vf1 0x180396fe0

1. `UndoRecordStateWithDesc(desc)` on the document's selection manager. This always happens.
2. Continue only when the tool's object set +0xf8 is set. `CBaseSelectionTool::vf21` 0x1800cd4f0 assigns it (the
   selection manager's current object set) when the tool activates, and CToolSelection vf23 0x18039b470 clears
   it when it deactivates. So nothing moves unless the selection tool is active.
3. record.pivot = the set's pivot (vf 0x238). FUN_1800cefd0 refills +0xb0.
4. When the clone byte is set: CloneObjects(set, flags 1: select the copies) (0x18087cf50), with the set's pivot
   read before it (vf 0x238) and put back after it (vf 0x240).
5. Apply: the begin FUN_18039b670(tool, 1, flags), the apply FUN_18039b9c0 (set vf61 → node vf26), the end
   FUN_18039b840, then FUN_1803a9d80.

Node vf26 by flag:
- **CMapMesh** 0x1809a28e0:
  - 0x10: FUN_180b1dbc0(scale, frame, pivot) builds A·diag(s)·A⁻¹ about the pivot. With flag 8 it is
    FUN_180b1d240 in the node's own frame.
  - 0x40: the axis (+0xa4), turned by the frame unless flag 8, and the angle (FUN_180bfa7d0), re-centred on the
    pivot unless flag 8.
  - Otherwise M as it is.
  - Every branch ends in DoTransform (vf25, vtable +200) with the record's flags.
- **CMapEntity** vf26 0x180895df0 / vf25 0x180895c10: a flagless M moves only the origin (CMapNode::Transform).

Port (`replayObjectGizmo`):
- 0x40 → `rotateNode` / `rotateNodeLocal`;
- 0x10 → `scaleNode` / `scaleNodeLocal`;
- flagless → `affineNode`. That moves the origin by M. A mesh also turns with the node when M's linear part is a
  rotation (`rotateNode` about 0, the same path a rotate tick takes), and otherwise has the linear part baked into
  its vertices (`scaleNode`'s path). Those are the two DoTransform cases the browser's mesh representation
  already models.
- The node edits share the undo chain of step 1, so the whole repeat is one undo group carrying the command's
  text.

### 5.2 Mesh components, vf1 0x1800b0fa0

1. `UndoRecordStateWithDesc(desc)`.
2. Use the command's tool's component set (tool +0x230), which is kept whether or not the tool is active. There
   is no active-tool test.
3. Pivot = the set's vf 0x238, or with flag 8 the translation of the set's frame (vf 0x170).
4. When the tool's gizmo is type 4, clear flag 8.
5. FUN_1800b24d0 arms +0x14e.
6. FUN_1800b2630(record, 0) skips an identity record:
   - translation < 0.001;
   - M's translation column < 0.001;
   - unit scale;
   - angle < 0.001.
   On the first real tick it runs SetupForExtrude (vf 0x228) when 0x80 is set and sets +0x14f. The poly set's
   vf61 applies the record. In local space it also sets the pivot.
7. The end: vf 0x1f0(flags), FUN_18090b150, ResetPivot when the manipulation mode is 0, FUN_1800b6020, vf 0x238.

Port (`replayMeshGizmo`):
- Builds the `compTarget` of `S().comp[kind]`.
- Begins it with the command's undo text and `extrude` = flag 0x80.
- Then rotate / scale / `affine` by flags.
- The tool's gizmo is the box in the Select manipulation mode (Scene.tsx), so flag 8 is cleared there.
- [N] With flag 8, CPolySelectionSet's per-component local application (FUN_18091c240) is not ported. The
  browser's component drag uses the one component frame, and so does the replay (§8.2).

## 6. Bind targets and replaying a bound command [D]

- `CHammerBindableCommand::vf1` → FUN_18130f800(manager, target id, MurmurHash2(name, 0x31415926)) walks the live
  target list (manager +0x68 / +0x70) for the first target whose vf8 (GetBindTargetId) equals the id.
- FUN_18130f890 then finds the command in that target's descriptor by hash and invokes phases 0, 5 and 6
  (InvokeCommand each). With no such target nothing happens.
- Targets are added by FUN_18130be80 (RegisterBindTarget(widget, target)) and removed when they are destroyed
  (FUN_181311d70).
- Ids come from AllocBindTargetId, a counter at manager +0x164, the first time a target is asked.
- The session's tool proxy (CBindTargetProxy, session +0x140) forwards slots 4, 5 and 8 to the active tool (+0x10).
  Activate registers it against the main widget.
- The 33 tools are created once per session (CreateTools), so each keeps its id. A tool command recorded with
  tool A's id therefore replays only while tool A is active again; otherwise no target answers.

Port: `bindTargetId(context)` returns `tool:<id>` for a tool context while that tool is active (else null), and
the lower-cased context for every other target. The repeat replays a bound entry when its context's id now equals
the recorded one.

Browser-only case: the browser's menus and palette can run a tool command while its tool is not active. That
command has no target in hammer.dll, so the listener records nothing for it.

## 7. Session flags

- +0x168: repeating (`repeating` in session-slice.ts).
- +0x170 / +0x178: the history (`cmdHistory`, saved per session in sessions.ts).

## 8. Not ported: what can hook up later

### 8.1 Command History pane: ported

Ported 1:1 in `web/src/features/command-history/`; reversed in COMMAND_HISTORY.md. It lists `cmdHistory` by
`commandName`, refreshes on AddCommand's event (`cmdHistoryRev`), and repeats the selected rows in one undo group
"Repeat commands" through the same `execute` path as `repeatCommand`, **without** the vf3 test (slots 0 / 1 run
vf1 of every selected entry). Delete Selected Commands 0x18014a7b0 and Clear All 0x18014a610 fire the same event.
What the pane shows grows with §8.2–8.9.

### 8.2 Local per-component application and helper type 5

FUN_18091c240, CPolySelectionSet's flag-8 path, applies a record to each component in its own frame.
CPolyFaceSelectionSet vf61 tests type 5, which offsets along the local normal. Neither the drags nor the replay
have it. When ported, `replayMeshGizmo` should hand the record to that path instead of the single
`compTarget` frame.

### 8.3 Surface-snap translate drag

FUN_18039bb00 replaces FUN_18039b9c0 when FUN_1803aa330 says so: manipulation mode 1, gizmo type 0, and
tool +0x3b6 or a drop (Alt alone does nothing). Ported for drags 2026-12-07 (SELECTION.md §8.2a, surface-align.ts).
The replay always uses FUN_18039b9c0, so it needs nothing.

### 8.4 Selection conversion

ConvertFrom kinds 1–3 are not in the store's `setSelectionMode`. `selectionModeCommand` already reads the kind
and records it, so pass `convert` through when the conversions land.

### 8.5 Texture lock bits and the second frame

Records carry flags 1 / 2 / 4 (`lockMask`) and leave +0xb0 out. Nothing in hammer.dll reads the lock bits from a
record. +0xb0's reader was not traced. Add it when a consumer of FUN_1800cefd0's frame is ported.

### 8.6 Flagged commands with no browser handler yet

Each of these records itself (or will repeat) as soon as it is registered through `reg` / `bind.register`;
nothing else is needed. Flags in brackets.

- **HammerEditorSession**: none missing.
- **ToolSelection**:
  - GrowSelection, ShrinkSelection [1];
  - SetOriginToPivot, SetOriginToCenter, SetOrientationToWorld, BakeTransform;
  - ClearRotationAndScale;
  - MoveObjectDownByTrace(/Local);
  - MergeSelectedMeshes, MergeMeshesByEdge, SeparateMeshComponents;
  - Randomize/Reset/ReevaluateConfiguration, Next/PreviousVariation;
  - HideElement.
- **ToolEdgeSelection**:
  - SelectRing, SelectRibs [3];
  - Add/RemoveFromSelection(Oldest) [1, phase 0];
  - CutTool, ArcTool, CreatePolygonFromEdges, Dissolve, DissolveAgressive;
  - Merge, Split, SnapEdgeToEdge, ConnectSmooth, Smooth, SnapEdgesToCorner, Extend, Bevel, Collapse;
  - RadialAlign, MoveObjectDownByTrace(/Local), MoveToFurthestEdge(_Lcl).
- **ToolFaceSelection**:
  - SelectContiguousFiltered [3];
  - Add/RemoveFromSelection(Oldest) [1, phase 0];
  - LiftMaterialFromSelection, ReplaceTextures;
  - QuadSlice, RemoveBadFaces, Detach, Extract, Mirror, Collapse, CutTool, RadialAlign;
  - MoveToFurthestFace(_Lcl), ReflectPie(_Slice/_Reflect/_Origin), Reflect_CachePosition;
  - Thicken, ThickenTool, FastTextureTool;
  - ApplyMaterialByHotspot(PerFace), WrapTexture(ToSelection), RotateTexture90CW/CCW;
  - Next/Previous/RandomTile, CollapseTiles;
  - SetPropertiesToDefault/Unspecified, SelectFacesMatchingTileSet/Properties;
  - MoveObjectDownByTrace(/Local).
- **ToolVertexSelection**:
  - Add/RemoveFromSelection(Oldest) [1, phase 0];
  - CreateNewEdge, Bevel, Merge, MergeTarget, MergeFixed;
  - MoveToFurthestVertex(_Lcl), SnapToVertex, CutTool, MoveObjectDownByTrace(/Local).

### 8.7 Other commands that call AddCommand

Only the five classes in §1 are pushed. AddCommand's call sites in 20261112 (Ghidra cross-references) are:
- listener vf0 0x18014aaf3;
- PasteSpecial 0x180139e17;
- Cmd_SelectionModeGroups_etc 0x1801390bd;
- CToolSelection vf2 0x1803a7e2e;
- CBaseMeshSelectionTool vf2 0x1800b3906.

There is also one data reference, 0x18679ea08. Nothing else adds to the history.

### 8.8 Nudge with Shift

The browser's nudge does not run listener vf0's CloneSelection arming. A nudge with modifier 3 held would arm
+0x43 in hammer.dll and clone on its first tick. `nudge.ts` records clone = false, matching what it did.

### 8.9 One listener

Each session registers its own listener on Activate. The browser keeps one listener for the page and records into
the active session's `cmdHistory`, which is the same thing while one session is active at a time.

## 9. Addresses, 20261112 → 20261124

Same address in both builds: 0x18014a700, 0x180148c80, 0x18014aa60, 0x18012ce90, 0x18012cf00, 0x1801399d0,
0x180138ec0, 0x1800b0fa0, 0x180396fe0, 0x1803a7190, 0x1803a7430, 0x1803a7cb0, 0x1800b3260, 0x1800b3640,
0x1803a7f90, 0x1801d0d30, 0x180138f70, 0x180139c00, 0x1801382a0, 0x18011c9c0, 0x1800cefd0, 0x1800b2630,
0x1800b24d0, 0x1800cd4f0, 0x1800cd600, 0x18039b470, 0x180137350, 0x1800a5ec0, 0x18039b670, 0x18039b9c0,
0x18039b840, 0x1803a9d80, 0x18039bb00, 0x1803aa330, 0x1801b4500, 0x18014a7b0, 0x18014a610, 0x1801552e0 (the pane's
own: COMMAND_HISTORY.md §10).

Moved:

| 20261112 | 20261124 | what |
|---|---|---|
| 0x18130f800 | 0x18130f7f0 | invoke by target id |
| 0x18130f890 | 0x18130f880 | invoke phases 0/5/6 |
| 0x18130d840 | 0x18130d830 | InvokeCommand |
| 0x18130be80 | 0x18130be70 | RegisterBindTarget |
| 0x181311d70 | 0x181311d60 | target removal |
| 0x181311950 | 0x181311940 | register listener |
| 0x18152aad0 | 0x18152aac0 | undo description |
| 0x1806be940 / 0x1806c2b40 / 0x1806c1620 / 0x1806bcd20 | −0x10 | helper vf46 |
| 0x1806bea10 / 0x1806c2be0 | 0x1806bea00 / 0x1806c2bd0 | nudge |
| 0x1809a28e0 | 0x1809a28d0 | CMapMesh vf26 |
| 0x180895df0 / 0x180895c10 | 0x180895de0 / 0x180895c00 | CMapEntity vf26 / vf25 |
| 0x180b1dbc0 / 0x180b1d240 | 0x180b1dbb0 / 0x180b1d230 | scale matrices |
| 0x180bfa7d0 | 0x180bfa7c0 | axis-angle |
| 0x180bf88a0 | 0x180bf8890 | ConcatTransforms |
| 0x1808a3620 | 0x1808a3610 | SetSelectionMode |
| 0x18097d790 | 0x18097d780 | game-feature test |
| 0x18091c240 | 0x18091c230 | per-component local |
| 0x181df4100 / 0x181df8060 / 0x181df8090 / 0x181ddf590 / 0x181e3f4e0 / 0x181e3f1f8 | +0x20 | vtables |
