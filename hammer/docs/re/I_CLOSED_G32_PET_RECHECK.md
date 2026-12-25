# G32: the Particle Editor's named points, clips, configurations and tool windows read again (2026-12-25)

A second reading of what I_CLOSED_G28_PET_LEFTOVERS.md and PARTICLES.md say, from pet_20261124.dll, particles_20261124.dll and
animationsystem_20261124.dll. Addresses are pet's unless a module is named.

## Wrong, now fixed

| Claim or port | Read | What Hammer does | Port |
| --- | --- | --- | --- |
| Gravity and wind of the session act on the effect | 0x1803eb4c0, 0x1803ebf60, 0x180017797, 0x180017866, 0x180062bf0, 0x180063386, 0x180063431, 0x180346a30 | the effect reads two convars; only the dock's fields write them, at every Return or blur; another session or a configuration changes only what the fields show | `pet-store.ts` `world`, `editWorld`, `WorldVector.tsx` |
| Water is a setting of the session | 0x1803ebcd0, 0x180064670, 0x180016eb0 case 0x14 | the convar alone; a click updates nothing else | `setWater` |
| A clip's time goes by the playback speed once | 0x1803bc890, 0x180058690; animationsystem 0x18006e1f0, 0x18006f3f0 | twice: the node's speed and the controller's | `pet-clip-pose.ts` clipTime |
| The clip shown again is found by its exact name | 0x1800173a7 | compared without case | `pet-clip-choice.ts` |
| Only an edit of the previewed file resets its named values | 0x1800240c0, 0x1800f86f0, 0x1800f84a0, 0x1800f8710; particles 0x1800aad90, 0x1800bbee0 | a reload of any .vpcf resets those of every open session | `pet-cp-manager.ts` followTable, `pet-store.ts` `reloads` |
| The body part chosen in the dock stays | 0x180061c20 | the list is made again, on its first part, with another model, configuration or previewed session | `pet-store.ts` `bodyPart` |
| The profiler's and visualizer's windows start anew when shown | 0x1800831e0, 0x18007c940, 0x18007ea50 | made once and hidden: place, "Include Child Times" and closed rows stay | `useProfiler`, `Frame.tsx` onMoved |
| They follow the previewed file | 0x18007d310, 0x18007ee40, 0x18041f900, 0x180084440 | the active one: the bold row and the attribute names; the names are not refreshed by an edit | the two window components |
| "Visualize Attribute" enables the fields beside it | 0x180019e80 case 0, 0x18007eb00 | it does not; they follow when an attribute is picked, the window shows or another file is active | `PetVisualizerWindow.tsx` |
| An empty "Simulated Trace Cost" is 0 | 0x18007bee0 (QDoubleValidator), 0x180019bb0 case 2 | the field sends nothing [Qt 5: editingFinished needs acceptable input] | `traceCostTyped` |
| "CS2 declares none", because the .dlls lack the class name | 0x1800869d0, 0x180117a20, 0x1801359b0, 0x180135b70, 0x180136440 | right, for another reason: the tool makes the declarations itself, from Pulse hooks with "particle_domain_internal_name" in the modules' "pulse_bindings". Only pet.dll, resourcecompiler.dll and source1import.exe hold that key; pulse_system, client and server do not | none needed |

## Confirmed

**Named points**
- Every edit puts the values back to their defaults: 0x1800240c0 → 0x180033a20 → 0x1800f90d0 → 0x180029fc0, with no mark for "edited". A reload always has a new
  serial (particles 0x1800aad90, 0x1800bbee0).
- Configurations never save them: Commit 0x1800325b0 and 0x180032a50 do not read the entry's +0x30, Apply 0x180032bc0 does not write it, a new one
  (0x18002f130) has constructor values.
- After a live edit the running effect reads the new and the old value in turn: 0x180059790 → particles 0x180051180 → 0x180383510 writes one store (+0x980), the
  frame's end swaps it with +0x998 (particles 0x1800485f1), and nothing writes again until the effect starts (0x18002a3f0).
- The order of the list 0x180038030, the editor 0x18003d970, 0x18003e1e0, 0x18003ee40, the merges (particles 0x18038bc80, 0x18038cc10, 0x18038cf20, 0x1800aa960).
- The gizmo moves a vector or a transform's place only: 0x1800581a0, 0x180029a30, 0x18005a360, 0x18005ac70, 0x18005a630.

**Open Clip**
- The dialog 0x1803edd10 (`*.vnmclip`, the last folder, a file outside the content folders is refused), the slot 0x18001734b (no undo step, not modified), the combo's
  text 0x180061f10, the order of the update 0x180058690.
- The pose: animationsystem 0x18007c3b0 with 0x18039a890, 0x180399090, 0x18007bc70 and 0x18038eee0 ran in unicorn on 1,500 made-up cases (additive, sampling
  chains, root motion, Loop, 1 to 7 frames). The port's worst relative difference is 4.2e-5. 32 of them are `pet-clip-pose.vectors.json`. The decoder and the
  skeleton getters were hooked.
- A clip of another skeleton leaves the pose as it was (animationsystem 0x1804ac9e0).

**Configurations and the lock**
- Fields, names, order and defaults: 0x180121e40, 0x180122ec0, 0x180123680, 0x18011e600, 0x180125050. Only Add, Remove, Rename and Commit mark the file changed
  (0x18011a730); the dock does not.
- The lock: 0x1800241d0, 0x180026500, 0x180021360, 0x1800615e0, 0x180034280, 0x18002e240, 0x18002f4e0, 0x1800641f0, 0x180032260, 0x180031fb0.

**Helpers and camera drags**
- 0x1803db870, 0x1803dd4b0, 0x1804063c0, 0x1804066e0, 0x180407ae0, 0x180405d90, 0x1803e7160, 0x1803e7420, 0x1803fa080, 0x1803fa3e0, 0x1803f9990, 0x1803f9d10, 0x18042f550.
- The trace 0x1803f6dc0, 0x1803de6c0, 0x1803df5a0, 0x180407010: shown axes, shown hit boxes, the model. Names are not hit.
- The update also has further models (session +0x1a8). They come from the "Item:" loadout (0x180030c30), which is empty in CS2.

**Toolbar, lists, windows**
- Another model 0x180030000, skins 0x180061940, sequences 0x1803ef1f0, hit box sets 0x180062150, body part values 0x180031690, 0x180031900.
- The sequence that starts the effect 0x180059880. The toolbar's slots 0x1800168d0, the menu's 0x18001a710, closing 0x18007ea90 and 0x18007c980.
- The colour map's Min and Max both go to the bottom (0x18001e948, 0x18001e965). The profiler's numbers 0x18001b510, 0x18001b370, 0x18007cca0.

## Second pass (2026-12-25): what the first left open

**1. The sequence combo is typed in.** It is a CQSmartComboBox (0x1803ed170, ctor 0x180331ec0): editable, NoInsert, no case, no validator, a pop-up
completer over the rows that hold every typed word (0x180332970, 0x180332ad0).
- Return (0x180332f40) and losing the focus (0x180332e90) do the same (0x180332790 → 0x1803324f0): the item of that name; else the completer's current row,
  the first kept row that starts with the text; else the first kept row; else the text goes back to the current item. No item is ever added.
- Qt keeps the last completion prefix when the edit is emptied, and an empty prefix stands on the first row: asked of the game's own Qt 5.15.2.
- After a clip the edit holds the clip's path, which is no item. So a focus that comes and goes takes an item and ends the clip when it is another than the
  current one. Kept as it is.
- The first pass was wrong on one point: a clip that a configuration brings, or that another model keeps, plays under the combo's **first item**, not an empty one.
- Port: `smart-combo-commit.ts`, `components/SmartCombo.tsx`, `PetAnimationControls.tsx`.

**2. The sequence from before a clip.** Its index does not change, so nothing is sent: the item is shown again and the clip plays on. Port: `comboPicked`.

**3. The frames of the root motion.** animationsystem +0x188 is the root motion's own m_nNumFrames. All 2,841 shipped clips were read: the transform list has
another length in 2,632, always a list of **one** transform, whose frame does not matter. A longer list always has m_nNumFrames entries. The server now sends
the number (`rootFrames`, `ModelClip.cs`) and `pet-clip-pose.ts` uses it.

**4. An edit in memory ends in the resource system's ordinary reload.** assetsystem_20261124.dll: CResourceAsset (vtable 0x1804987f0) vf 0xb0 0x1800d0170 →
0x180051a80 (keeps the text as the asset's content) → 0x1800ced90 (compiles it) → 0x1800ceb30 (the compiled bytes replace the file's, 0x1800524e0; the
resource joins a queue). The next update of the asset system (0x18008f2b0 → 0x18009b040) has the resource system reload the queue and its children, and waits
for it. A failed compile reloads nothing. The port does this already; nothing changed.

**5. The windows' drawing.** Read again: the window 0x18007bee0, its rows 0x18007d310, 0x18007d200, 0x18007cca0, 0x18007ca00, 0x18007cb50, the history
0x18007d850, 0x18007d5e0; the visualizer 0x18007de30, 0x18007dab0, 0x18007ee40, 0x18007eb00, 0x18001eb80, 0x18001f0c0 and every kind it draws. Different and fixed:

| Part | Hammer | Port before |
| --- | --- | --- |
| the effect's row | always there under Total, also without an effect | hidden without a name |
| the columns | can be sized; all but the first can be moved; a double click on an edge fits one (Qt 5.15.2) | fixed |
| both windows | Qt::Tool: sized by their edges, and the size stays | fixed size |
| the history cell | the picture from (1, 1) to 2 short of the right and bottom, unsmoothed | 16 pixels high, smoothed |
| Count and its (Max) | the tree's own text colour | the grey of the names |
| an unfinished trace cost | stays in the edit, unsent | put back |
| the attribute's combo | the same CQSmartComboBox as the sequences | another combo: an unknown name did nothing |
| the colour map's list | a picture before each name | one picture beside the list |

Equal: column names and widths, 1546 × 250 at (400, 400), numbers (two decimals for microseconds, whole ones else), colours and budgets, the refresh every
0.2 s or at a new tree, no sorting and no selection, and all the visualizer draws in the view: kinds, colours, sizes, offsets and texts.

**6. The clip decoder.** animationsystem 0x180398e90 ran itself in unicorn on 71 other clips (6,333 frames, 473,910 bones). ValveResourceFormat's ReadFrame had
places and scales equal to the bit and turns off by up to 1.8e-7. The server now decodes with a port of the function (`ModelClipPose.cs`); its arithmetic,
in numpy, gave the same bits as the emulator on 12 clips (2,840 frames). The C# itself is checked by a queued job (9 clips).

## Not settled

- The narrowest a profiler column drags to: Qt takes it from the header's font and style. 34 pixels here is Qt's own value with its default font (51 at 150 %),
  not Hammer's.
- The visualizer's smallest width: Hammer asks for 300 × 150 and its layout makes that wider. 560 here is what the port's rows need.

Not looked at in a browser, nor timed.
