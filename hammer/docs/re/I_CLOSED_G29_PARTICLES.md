# G29: particle simulation notes (2026-12-24)

particles_20261124.dll. "Uses" counts the game's 2,676 `.vpcf` files. The renderers' notes are in
`I_CLOSED_G29_PARTICLE_RENDER.md`.

## Closed

| Note | Read | Answer | Port |
| --- | --- | --- | --- |
| system-group: when delayed and endcap children run | 0x180038bc0, 0x1800474a0, 0x18004c500, 0x18004c480 | a child starts at −m_flDelay, an endcap child at −FLT_MAX until the stop that plays the endcap puts it at 0 | was right |
| same function: m_nDetailLevel of a child | 0x180038bc0 (record +0x10), 0x180001c60 | skipped above r_particle_max_detail_level, a video setting, default 3 = ULTRA | none is skipped at the default; note added (51 child records have a level) |
| particle events: what a child's emitter waits for | 0x1800372f0, 0x180037210, 0x1801ec550, 0x1801ecc00, 0x1801ed550, 0x1801d4d10, 0x1800fbc80, 0x1800fe0e0, 0x18020a0b0 | culls raise 0x400; world collisions 4 or 0x20, 8, 0x10; the user event removes the killed before it raises | ported |
| velocity-matching: m_bUseAABB | 0x1801eee36, 0x18004b9a0, 0x180053470 | the pairs come from the box tree, in its order | ported (`near-pairs.ts`) |
| sequence-remap: an empty name | tier0 0x18000c4d0 | an empty text counts as all digits | ported |
| constant-defaults: the attributes left alone | 0x18003cd85 | the block is cleared when it is made | 0, was right |
| float inputs: eight open types, m_nRandomSeed | 0x18005c9b0, 0x18006f4b0, 0x180039238 | see PARTICLE_SIM.md §3; the seed is read by nothing | ported (`float-camera.ts`, `live-collections.ts`, `float-input-value.ts`) |
| effects nobody sees | 0x18125b820, 0x180048680, 0x180048ee0 | they sleep after m_flNoDrawTimeToGoToSleep | ported (`dormancy.ts`) |
| the closest camera in the Particle Editor | 0x180042780 | each draw notes it | ported |
| C_OP_SnapshotRigidSkinToBones | 0x1801eaef0 | whole points by one bone | ported (`snapshot-rigid-skin.ts`), 178 cases of the dll's code |
| the sign of a NaN in a named value | 0x180398b80, 0x180398ca0 | SSE's NaN is negative: −0 | ported |
| the three snapshot set names | their hashes | water, on_fire, electrified | names added |
| where an attached point goes in the Particle Editor | pet 0x1803e9700, 0x1800ba660, 0x1800ba520 | attachment, box top or middle, or left alone | ported (`particles/pet-attach-place.ts`, `particle-render/model-physics.ts`) |
| "Allocated" and Stop Sim in the Particle Editor | pet 0x180059880, 0x180024470, 0x1800244a0, 0x180113f70 | see PARTICLE_SIM.md §9; the overlay had one line and other numbers, a second Stop did nothing | ported (`particles/preview-stats.ts`) |
| the most particles of a system | 0x18003c690, 0x18003d290 | 20,000, a GPU system 100,000 | ported |
| point-vector: a lone particle | 0x1801c7a09, 0x1801c7a35 | lane 3 of its block, with m_bPrevious lane 1 | ported for a place a removed particle left; see "Not closed" |

## Proven undefined in Valve's code

The value is one nothing sets, or it changes from run to run. The port's choice stands in the file.

| Note | Read | What is read there | Uses |
| --- | --- | --- | --- |
| near-pairs, more than 1024 particles | 0x180120f00 | the runs' pairs go to threads (ParallelForSharedCode): no fixed order | 2 |
| random-color, color-lit: blend mode outside the enum | 0x180143510 | a local that is not written | 0 |
| count-to-scalar, emitters: point 64 | 0x180039ef0, 0x18014bac1 | past the point map, which ends at the highest point used | 0 |
| count-and-life: LazyCullCompareFloat's second half | 0x1801d56c0 | past the values, in the thread's stack allocator | 0 |
| attribute-expressions: an unknown expression in blocks | 0x180169c60 | a register's leftover | 0 |
| endcap-remaps: component above 2 | 0x1801f4670 | the stack beside the vector | 0 |
| float-from-vectors-init: inputs past the last particle | 0x18016ada0, 0x18016baee | the thread's stack allocator | 0 |
| segment-glyphs: characters outside ' ' .. '~' | 0x180518c80, 0x180519940, 0x180518740 | function addresses, which move with the DLL | – |
| vector-field-snapshot: m_nLocalSpaceCP −1 | 0x18015f77a | twelve stack numbers | 0 |
| vector-field-operator: attribute −1 with m_bSetVelocity | 0x180200e40 | a mask taken for an address: a crash unless it is 0. Not ported | 0 |

points-from-measures: C_OP_DriveCPFromGlobalSoundFloat (hammer.dll 0x18146e290) asks the sound system for a value a running
sound event stack sets, and answers 0 without one. No sound event runs in the browser, so it is always 0. Uses: 0.

## Not closed

- **distance-to-transform**: with m_bAdditive and m_bActiveRange together, the lanes past the count in the last block count for
  "one of the four is in range". They hold what removed particles left, changed since by every operator that writes whole blocks;
  following that would mean carrying those lanes through every operator. Uses of the two together: 0 of 45.
- **point-vector**: the same for the lane a lone particle copies, when an operator that writes whole blocks changed it. Uses of the class: 7.
