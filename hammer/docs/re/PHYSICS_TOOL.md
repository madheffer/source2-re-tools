# Physics tool (CToolPhysics, tool 28, Shift+C)

hammer.dll 20261112 addresses (Ghidra / ReVa build). In 20261124 the tool's own functions (0x18029f…–0x180362…)
sit at the **same addresses**; CMapDoc, selection and physics-doc functions from 0x18086… up are **−0x10**; the
vtables are **+0x20**. Both columns are given in the tables. Source file in the binary: `toolphysics.cpp`
(registration block 0x18035c477). Names: `tools/re/names/manual_physics_tool.json`.

Tags: **[D]** read from the decompile; **[I]** a deliberate difference from Hammer, with its reason; **[O]** open.
Open points: **0** (§12).

Port: `web/src/features/physics/` (tool, commands, simulation driver, hover, pins, overlay, panel) and
`web/src/lib/physics/` (the engine). The pin node's file format is in `web/src/lib/vmap/physics-pin-data.ts`.

## 1. Class, state, vtables

| | 20261112 | 20261124 |
| --- | --- | --- |
| CToolPhysics vtable (CTool) | 0x181e37a90 | 0x181e37ab0 |
| IToolRenderCallbacks-side vtable | 0x181e379c8 | 0x181e379e8 |
| second interface vtable | 0x181e37a10 | 0x181e37a30 |
| CQToolPhysicsUI vtable | 0x181e2a0a0 | 0x181e2a0c0 |
| CMapPhysicsPin vtable | 0x1817dc708 | 0x1817dc718 |

Tool state [D]:

- +0x3b0 is the mode: 0 idle, 1 grabbing, 2 placing a pin. The port keeps it in `usePhysics.mode`.
- +0x3b4 is the pin gizmo mode (translate / rotate).
- +0x3b8 is simulating; +0x3b9 is "Workplane defines gravity".
- The hover is +0x3bc (point), +0x3c8 (anchor in the body frame), +0x3e8 (the body) and +0x3a0 (the hover node).
- +0x410 is the pin gizmo set.

The store (`physics-store.ts`) holds only what the UI reads, written on change: mode, simulating, the hover node id,
workplaneGravity, the pin gizmo mode, the snapshot flash and busy.

| slot | 20261112 = 20261124 | role |
| --- | --- | --- |
| vf0 | 0x180339c20 | dtor [D] |
| vf4 | 0x18035fe10 | input flags (§4) [D] |
| vf5 | 0x180337670 | bind descriptor "ToolPhysics" [D] |
| vf9 | 0x18035db10 | attach to the doc: keeps doc +0xf0, subscribes the doc-change callback 0x180360eb0 (pin gizmo refresh) [D] |
| vf10 | 0x18035ddc0 | detach: unsubscribes the callback [D] |
| vf14 / vf15 | 0x18035df30 / 0x18035e0b0 | tool-manager notifications (no physics state) [D] |
| vf21 | 0x18035e1e0 | Activate (§2) [D] |
| vf23 | 0x18035e5b0 | EndCurrentOperation / Deactivate (§2) [D] |
| vf29 | 0x180360080 | per frame: grabbing → the held body's angular velocity ×0.98 (§4.2) [D] |
| vf39 | 0x18035fea0 | "is busy": the doc simulation's active list is not empty [D] |
| vf44 | 0x18035e860 | OnMouseMove: hover (§4.1), grab target [D] |
| vf51 | 0x18035fb30 | view cursor [D] |
| vf60 | 0x18035fee0 | `CanSimulate(node) == 1` [D] |

The cursor (vf51) [D]:

- grabbing → ClosedHand (0x12);
- placing a pin → Cross (2);
- an Add or Remove modifier held → the tool manager's selection cursor: FUN_1813069d0 bindings 1 (Shift) and 2 (Ctrl)
  give kind 2 add, 3 remove, 4 both, and FUN_18033a860(manager, kind) returns +0x80 / +0x88 / +0x90 + 0x20 · the
  selection mode;
- a selected hover node with a physics object → OpenHand (0x11);
- otherwise Arrow.

The port is `physics-cursor.ts`. The selection cursors [D] (2026-12-16, `selection-cursors.ts`): CToolManager::LoadCursors
0x18033a8d0 composes, per selection mode with its overlay from the table 0x181e37980 (groups, objects, solids, vertices,
edges, faces, then two null entries), [selection_tool_base, overlay] → +0x78 and the same plus _add / _sub / _toggle →
+0x80 / +0x88 / +0x90. The composite 0x1813431f0 draws the layers at (0, 0) on a transparent ARGB32 image the size of
the largest layer; 0x1813434a0 makes the cursor (magenta → white, cyan → black, yellow → transparent, first such
pixel the hotspot).

## 2. Activate and Deactivate

**Activate**, vf21 0x18035e1e0 [D]:

1. Wait cursor.
2. The doc simulation `FUN_180881f00` (20261124 0x180881ef0).
3. The overlay (§2.1).
4. The pins are flagged into the overlay's prefab layer (`FUN_18035e0f0`).
5. The selection mode becomes Objects (`0x1808a3620(sel, 1, 0)`), then the selection is filtered by CanSimulate (§2.3): only status-1 nodes stay. One status-line message gives the
   reason: "… cannot be simulated (no physics)", "(static physics)", "(multiple bodies)", or "(multiple reasons)".
   Messages go through `0x18089c2e0` (20261124 0x18089c2d0).
6. The pin gizmo set is refreshed (`0x1803605f0`); +0x3b0 = 0.

The port is `physics-tool.ts` `activate()`. It waits up to 8 s for model physics still loading (`whenLoaded`), so
the filter sees final statuses; that wait is the `busy` flag.

**Deactivate**, vf23 0x18035e5b0 [D]:

1. The simulation stops (commit, §7).
2. The overlay colour and mode go back, the pins are unflagged, and the doc simulation is released.
3. The selection's pins are collected (`0x1803608a0`). They leave the selection (`FUN_1808a3060(sel, pins, 3, 1)`,
   remove) and their parents join it (mode 2, add).
4. The pin gizmo set is cleared (`0x1803621f0`); state 0.

The port is `deactivate()`.

### 2.1 Overlay

Activate writes two COverlayRenderable fields [D]:

- prefab colour +0x78 = (128,255,128,64), DAT_181e3a8c8, through `FUN_180891b10`;
- mode +0x70 = 1, through `FUN_180891ba0`.

Mode 1 draws both tints whatever DrawSelectionOverlay says. This closes TOOLBAR.md's "mode 1 writer" point. Pins
draw in that green. The hover node, when not selected, gets the highlight: `FUN_18086bc60(node, !selected)`
(20261124 0x18086bc50).

The port:

- `physics-overlay.ts` `physicsLayers()`: prefab layer = pins, colour override, hover highlight. It is memoized on
  its inputs.
- `selection-outline.ts`: an `OverlayLayers.prefabColor` field.
- `SelectionOutlinePass.tsx`: tool 28 forces the tint.

### 2.3 CanSimulate

`FUN_18035ff00` [D] returns:

- 0: outside the scope being edited: with an instance open, not inside its target (`0x18085e9b0`); with none open,
  inside some instance's target (`0x18085e960`). Visibility is not asked about. Activate's message for it is the
  "(multiple reasons)" one;
- 1: can simulate;
- 2: no physics;
- 3: static physics (a mesh shape);
- 4: more than one body.

The node's physics comes from `FUN_180b3d1f0` (20261124 0x180b3d1e0):

- **Model entity**: the model's physics parts.
  - Shape counts summed over every part (aggregate +0x78 count, +0x80 array; per part spheres +0x08, capsules
    +0x18, hulls +0x28, meshes +0x38, +0x48). Any count at +0x38 / +0x48 → static.
  - Otherwise hulls, spheres or capsules → dynamic.
  - No shapes → none, unless aggregate +0x98 (`FUN_181435d90`) is set → dynamic.
  - CanSimulate `FUN_18035ff00` tests first: part count (`FUN_181433b20`: model +0x38 → [0] → +0xd0 → +0x78) > 1
    and `FUN_18143af30(model) == 0` → status 4. `FUN_18143af30` is `(model+0x40 >> 4) & 1`; +0x40 is
    PermModelInfo_t `m_nFlags` (`FUN_181433b60` tests 0x1000 = FLAG_FORCE_PHONEME_CROSSFADE there), so bit 4 is
    FLAG_MODEL_PART_CHILD (0x10) [D].
- **Mesh**:
  - none under an entity whose class metadata gives `collision_group` "trigger";
  - otherwise by physics type (CMapMesh vf208): convex_single / convex_multi → dynamic, mesh → static, else none.
- **Pins**: 1.

The port is `physics-shapes.ts` (`nodePhys`, `canSimulate`).

- The model data comes from thumbsrv's `/modelphys` (ModelPhys.cs). Its `parts` are the aggregate's bodies, each
  with `shapes` = `[kind, firstIndex, indexCount, surface]` (kind 0 hull, 1 sphere, 2 capsule, 3 mesh, as VRF
  reads them from PHYS), the part's VPhysXBodyPart_t `mass`, `linearDamping`, `angularDamping`, `inertiaScale`.
  The model adds `bodies` (part count), `flags` (`m_modelInfo.m_nFlags`) and `surfaces` (§6.2).
- Status 4 is `bodies > 1 && !(flags & 0x10)`, as CanSimulate reads it. Every shipped multi-part prop has the flag
  clear, so they stay status 4.
- **Scale** [D]: `FUN_180ab7580` takes the largest |scale| for all three axes, unless the entity class's metadata sets
  `static_prop` (`FUN_1806a6e60`, class +0xc0), which keeps them apart; a largest scale of 0 makes no object. Port:
  `physics-model.ts` `modelScales`.
- **Deformers** [D]: an object under an active deformer (`FUN_1809dcac0`) is built from deformed points (0x180c1fde0): a
  mesh's (0x180ab7110) and a one-body model's (0x180ab7580). Port: `physics-deform.ts`, with the nav gather's functions.
- **Several bodies or a joint** [D] (2026-12-24): `FUN_180ab7580` makes an aggregate instance (world vf 0x418, vphysics2
  20261124 0x1800614f0, joints 0x180047600). Body i stands at node · the model-space transform of the bone
  m_boneNames[i] (the rest pose; a PosableSkeleton's pose object on top; the bind pose without such a bone), positions
  × the scale. Each frame `FUN_180ab32d0` puts the node at body 0 · (bind pose 0)⁻¹ and `FUN_180ab6470` writes the bodies'
  bones into the node's pose object: the bones below follow, every bone the old object named keeps an entry
  (0x18086a7c0, 0x18086a820). Port: `physics-ragdoll.ts`, `physics-node-bodies.ts`, `lib/physics/pair-joint.ts` (the joints'
  solver, part of the stand-in of §6; joint friction, elasticity and plasticity have no row). A body without a shape is
  not made. Of the 14,061 .vmdl files CS2 ships, 85 have more than one body and none of them has
  FLAG_MODEL_PART_CHILD, so only addon models get here.
- The aggregate's +0x98 is its cloth [D 2026-12-24]: vphysics2's loader 0x180074070 builds it at 0x180074179 from the
  resource's `m_pFeModel` (VPhysXAggregateData_t +0xe0), and only when there is one. A model with a cloth and no shapes
  is dynamic; it has no body, so its node stays where it is. Exported as `cloth`; the port's CanSimulate says yes to it
  and nothing moves (the cloth itself only deforms the drawn model; its solver belongs to Rubikon, §6).

## 3. The simulation

- **StartSimulation** `FUN_180360170` [D]:
  1. Takes the selection, with pins replaced by their parents.
  2. Records UndoRecordStateWithDesc "Simulate Objects".
  3. In a scoped "Mark start asleep", sets `phys_start_asleep "1"` (`FUN_18089b7c0(entity, 1)`) on entities whose
     class has that key.
  4. Sets gravity to (0,0,−1), or the −work plane normal with "Workplane defines gravity", times the doc world's
     gravity length (world vf 0x98 / 0x90).
  5. `FUN_18087bb70` (20261124 0x18087bb60) turns motion on for the selected nodes' physics objects
     (`FUN_180ab1c30`; parts by `FUN_180ab7580`).
- **Per frame**, from `CMapDoc::FrameUpdate` 0x180883e70 (20261124 0x180883e60) [D]:
  - `FUN_180b3d0c0(real dt)` (20261124 0x180b3d0b0) steps the world.
  - `FUN_180ab4ae0` writes every active object's transform to its node. The objects under it are paused meanwhile (0x180b3ab60), so a simulated child has its own body's pose only.
- **Stepping** in `FUN_180b3d0c0` [D]:
  - accumulator += dt, clamped to 1/30;
  - n = floor(acc · 60) steps of 1/60, and the remainder is kept.
- **StopSimulation** `FUN_180891f80` (20261124 0x180891f70) [D]: motion off. The nodes stay where they are.
- **Pins in the world** `FUN_180ab95e0` (20261124 0x180ab95d0): §5.

The port is `physics-sim.ts` (`startSimulation`, the rAF `frame()`, `stopSimulation`) with `lib/physics/world.ts`
`World.advance` (the same clock: `STEP` 1/60, `MAX_ACC` 1/30).

## 4. Commands

Bind context ToolPhysics. The required flags are matched against vf4.

vf4 returns [D]:

- 0 while grabbing;
- 0x10 while placing a pin;
- 10 when the hover node is selected;
- 12 otherwise.

| command | default | flags | handler 20261112 = 20261124 | what it does [D] |
| --- | --- | --- | --- | --- |
| Select | LMouse, LMouseDoubleClick | 8 | 0x180361010 | Picks the hover node in the modifier mode (`FUN_1813069d0`, 20261124 0x1813069c0): none = set, Shift = add, Ctrl = remove, both = toggle. |
| Grab | LMouse | 10 | press 0x1803610f0, release 0x1803613b0, cb 0x1803616b0 | §4.2 |
| BoxSelect / LassoSelect | LMouse / MMouse | 12 | CTool's 0x1800cead0 / 0x1800ceba0 / 0x1800cecf0 | The selection tool's region drag. |
| TranslateLasso | Space | 32 | — | Never matches here: vf4 never returns 32. |
| AddObjectToSelection / RemoveObjectFromSelection | Shift / Ctrl | polled | — | Modifiers. |
| ToggleSimulation | Space | — | 0x180361770 | Start or stop. With nothing selected and not simulating: "Must select one or more objects to simulate." |
| SnapshotSimulation | G | — | 0x180361840 | While simulating: commit (§7). Status "Simulation state saved for undo." flashed for 250 ms. |
| ClearSelection | Esc | 8 | 0x180361990 | Selection not empty: cleared through the set's vf 0xb8 (`FUN_1808a0a50`), no record of its own. Empty: back to the selection tool. |
| ResetToBindPose | — | — | 0x180361c40 | Stops the simulation, "Reset to bind pose" record, then the bind pose (`0x180361b00`). |
| BeginPinPlacement | F | — | → 0x180361d00 | While grabbing: a pin at the grab point now (§5). Otherwise mode 2. |
| AbortPinPlacement | Esc | 16 | — | Mode 0. |
| PlacePin | LMouse | 16 | 0x180361f40 → 0x180361d00 | A pin at the hover point. |
| TranslateMode / RotateMode / ScaleMode | T / R / E | — | 0x180362130 | With pins selected: the pin gizmo mode (+0x3b4, translate or rotate only; `0x1803621f0` rebuilds it). Otherwise the selection tool's. |
| ToggleSnapping | Ctrl | — | 0x180362090 | The shared snapping toggle. |

The port is `physics-commands.ts` (`registerPhysicsCommands`, called from `app/register-commands.ts`).

- Reset To Bind Pose: `0x180361b00` walks the selection and, for each entity with a pose object (+0x438,
  `FUN_180863f30`), marks it for undo and clears it (`FUN_18085efb0`: frees +0x438, zeroes +0x440, refreshes its
  helpers through vf 0x98, vf 0x760 / 0x768) [D]. A multi-body simulation (0x180ab677f → 0x18086a7c0), Set Initial Pose or the
  file's bone attributes give an entity that object. Port: `model-animation/bone-pose-edit.ts resetToBind`, also
  HammerEditorSession/RemovePoseData 0x18013e430.
- The gizmo is for the selected pins only (§4.3).

### 4.1 Hover

OnMouseMove vf44 0x18035e860 [D]:

1. Nothing happens while grabbing.
2. The view's hits are walked nearest first (HitTest flags 0x10, which only the tile classes 0x18093e1e0 / 0x1809fcc20
   read; radius 1; no limit on the count). Without flag 8, a selected object's helper under the cursor is the only record
   (SELECTION.md §3.1): no node, so nothing is hovered. The first that is no face whose material sets `mapbuilder.nodraw` ends
   the walk (0x18035ed25): its node becomes the hover node when it CanSimulate, and nothing behind it is asked.
3. A pin (`CMapPhysicsPin`) is hovered as it is, without a raycast. Else a physics raycast finds the point and the body:
   - Without Show Collision Models (settings +0x31): `FUN_18035f2b0`, from the segment's start, as long as the node's
     bounds diagonal plus the distance to their centre, against the node's physics object (`FUN_180b3cd40`,
     20261124 0x180b3cd30). When it misses, the node stays hovered (it can be selected, not grabbed; the cursor is the
     arrow, vf51 asks for +0x3e0).
   - With them: `FUN_18035f630`, up to the **last** view hit record (no +1), else half of g_flConfigMaxCoord (8192),
     against the whole doc world; the first hit whose node passes tool vf 0x1e0 becomes the hover node.
4. The ray gives the hover point (+0x3bc), the body (+0x3e8) and the anchor in the body frame (+0x3c8).

The hit order [D 2026-12-24, vphysics2 20261124]: world vf 0x520 (0x180064f80) fills its list in 0x1801f42f0, which sorts it
by fraction, an entry before an exit (0x1801e7370, bytes +0xc and +0x32). `FUN_18035f2b0` drops the exits and fractions
≤ 0, so a shape the segment starts in is no hit. A hidden node has no object: the doc makes one per placement of
`0x180861040(node, out, 2)`, which gives a node without +0x370 none.

The port is `physics-hover.ts` (`hoverAt`) with `physics-hover-world.ts` and `lib/physics/ray.ts`. Only a node that can
simulate can be the answer, so only those are cast, and only where the segment meets their box. A node has one object, at
its own place; Hammer has one more for every other placement of an open instance's contents.
- Half max coord: tier0 g_flConfigMaxCoord is 16384 in CS2 (gameinfo has no Engine2/MapMaxCoord), so 8192
  ([G21 §2](I_CLOSED_G21_MISC.md)).

### 4.2 Grab

Press 0x1803610f0 [D]:

- With a hover body, mode 1.
- A kinematic body is made at the hover point, joined to the hover body by a Rubikon type 6 joint at the anchor:
  - frequency 15 Hz, damping ratio 1;
  - max force = mass · 100 · |g|;
  - angular axes free.
- The held body's gravity is off.

While held [D]:

- vf44 moves the kinematic target on the plane through the grab point facing the camera.
- vf29 multiplies the held body's angular velocity by 0.98 each frame.

Release 0x1803613b0: the joint and the kinematic body go, gravity comes back, mode 0 [D].

The port is `physics-sim.ts` (`beginGrab` / `moveGrab` / `endGrab`) and `physics-hover.ts` `grabPoint`, with
`lib/physics/joint.ts` `PointJoint`: a soft constraint (Box2D soft step, the same frequency and damping parametrization).

### 4.3 The pin gizmo [D] (2026-12-23; was [I])

- **Set**: tool +0x410 holds the selected pins, in selection order (0x1803605f0 → 0x180364370), refreshed on Activate and
  on every EventSelectionChange_t; a pin deleted from the document leaves it (0x180360fb0).
- **Setup** 0x1803621f0: hidden without pins. Else CGizmo vf9 with type 2 when +0x3b4 is 2, else 0; entity kind 1 for
  several pins; transform space **0 always**, whatever the session's space is; the first pin's origin (vf47 0x1809353d0)
  as reference point and pivot; the set's box; an identity object matrix; the document's work plane as the axes. No
  capability or transform-lock test.
- **Begin** (listener vf0 0x180362440): keeps whether a simulation runs (+0x48); "Move Pin" records the pins and their
  parents; motion on for the parents (0x18087bb70), without Start's gravity and "start asleep" steps; the set's vf57.
  So a prop follows its pin while the pin is dragged.
- **Tick** (vf1 0x1803626a0): the pins as they were at the press, then the set's vf61 with the record.
- **End** (vf2 0x1803627e0): motion off unless the simulation ran before; the setup and the tool panel refreshed.
- vf3 (stamp) is empty; no clone, no Command History entry, no Align To Surface.
- **Snapper** (tool +0x378): the document's snapping with this tool's ToggleSnapping (vf54 0x1800ce470).
- **Events**: EventSelectionChange_t (0x180360eb0) stops the simulation, also when the same nodes are selected again
  (0x1801e0540 op 1 clears and adds, 0x1801e0930 sends the event when anything was added; `write-hooks.ts`
  `onReselected`); EventWorkPlaneChange_t (0x180360540) stops a
  running one and starts it again (a new "Simulate Objects" record).

- **Records while it runs**: the nodes hold the pose of the last frame (0x180ab4ae0), so the port writes it before any
  record, undo or redo (`onLiveNodes`). A node whose pose changed in the document sets its body's pose (0x180ab7580 →
  CPhysicsBody vf 0x1b8, vphysics2 20261124 0x1801bcf70): the velocities stay, a sleeping body wakes.
- **Activate** also puts the selection in Objects mode (0x1808a3620(selection, 1, 0)) before it filters it.

The port is `pin-gizmo.ts`, `components/PinGizmo.tsx`, `physics-sim.ts` `beginPinDrag`, `physics-tool.ts`
(the events). The selection's own gizmo has no nodes while the tool is active (`use-physics-gizmo-nodes.ts`).

## 5. Pins

**CMapPhysicsPin** (vtable above; attribute table vf10 0x180b38a60 / 20261124 0x180b38a50) [D]:

- A CMapNode with the node set: origin, angles, scales and so on.
- Four class attributes:
  - `targetBodyName` (string);
  - `targetOffset` (vector3, "Offset");
  - `constrainRotation` (bool);
  - `rigidConstraint` (bool).
- GetDisplayName: "Physics Pin" ("Physics Pin: %s" with a name).
- Drawn with the axis model (the locator helper).

The port is `lib/vmap/physics-pin-data.ts` (read, element, write; load.ts and locator-data.ts route through it),
`types/document.ts` `physicsPin`, and `NodeObject.tsx`, which draws it as the locator.
A new pin is written with the node set, the four attributes, then the transform block [D] (2026-12-16, 0x180b38a60 /
0x180b38bd0 / 0x180851dd0; `physics-pin-data.ts` has the reading).

**Create** `FUN_180361d00` [D]:

1. UndoRecordStateWithDesc "Create Pin".
2. A CMapPhysicsPin is made a child of the hover node.
3. Its origin is the body's current world anchor (body vf 0x1e8 of the local anchor +0x3c8). Its angles are the
   body's rotation.
4. `targetBodyName` = the body's name, `targetOffset` = the anchor, `constrainRotation` false.
5. While the tool is active it is flagged into the green layer.

The port is `physics-pin.ts` `createPin` (one record, append and edit trail).

**In the simulation** `FUN_180ab95e0` [D], for each pin on a simulated node:

- A kinematic body at the pin's origin and angles.
- A type 6 joint to the target body (by name, else the first body), anchored at `targetOffset`.
- Soft 15 Hz / 1.0, or rigid with Rigid Constraint.
- The angular part is free unless Constrain Rotation is set.

Pins stay put when their parent moves: they are the anchors, left out of the commit's moves.
The port is `pinJoint` / `placePinJoint` / `refreshPins`. A pin edited during the simulation (gizmo) moves its joint
target on the next frame.

## 6. The engine

Rubikon (vphysics2) is not in hammer.dll: the tool only calls into the physics-doc world. What the binary fixes
(clock, gravity direction, joint type and parameters, damping of the held body, pins, writing back) is ported as
read. The solver itself is a stand-in.

**Choice**: a dependency-free engine in `lib/physics/` (about 1250 lines) [I]. It follows the methods Rubikon's
author (D. Gregorius) published:

- SAT with Gauss-map pruning, and contact manifolds by face clipping;
- sequential impulses with warm starting and soft constraints.

So the behaviour family matches Rubikon's. Rejected options:

- **`@dimforge/rapier3d-compat`**: only a transitive dependency of `@types/three` in node_modules. Using it would
  mean an undeclared dependency and ~2 MB of WASM loaded on activation. A new package was not allowed for this port.
- **cannon-es / oimo**: not installed, so the same objection, and they model convex-vs-mesh worse.
- **A generic GJK/EPA engine**: gives one contact point per step, so stacks jitter. SAT manifolds of up to 4 points
  keep resting props still, as Rubikon does.

The engine is framework-free (no three.js), allocation-free per step, and node-testable.

### 6.1 Shapes

- Hulls are built from the export's points (`lib/mesh` convexHull), with coplanar faces merged and edge→face
  adjacency for the Gauss map (`hull.ts`).
- Mass properties come from the hull triangles (volume, centre of mass, inertia tensor; `mass.ts`).
- Static triangles (mesh shapes, world meshes, static props) are flat two-faced polytopes (`triangle.ts`). Rubikon
  collides convex shapes against its polysoup per triangle the same way.
- A mesh node's hulls come from `connectedGroups` (collision-geometry.ts, the `FUN_180aaf7c0` grouping).

### 6.2 Material and world settings

From the data the body is built from [D]:

- Mass: the parts' VPhysXBodyPart_t `m_flMass` (summed when every part has one; the doll is 3 kg), else density ×
  hull volume. Damping: the part's `m_flLinearDamping` / `m_flAngularDamping` (0 / 0 on the props checked).
- Friction, elasticity, density: the first shape's surface property. ModelPhys.cs maps RnShapeDesc_t
  `m_nSurfacePropertyIndex` through the aggregate's `m_surfacePropertyHashes` to `surfaceproperties.vsurf`
  (CPhysSurfacePropertiesPhysics `m_friction`, `m_elasticity`, `m_density`), each value taken from the entry or
  its nearest base (`m_baseNameHash`). Example: doll_baby_01 → porcelain (0.8, 0.25, 2000); trash_can →
  plastic_barrel (0.8, 0.01, 500).
- A value the data lacks, and every mesh node, takes the "default" entry: density 2000, elasticity 0.25,
  friction 0.8, damping 0 (`MATERIAL`).
- Gravity: 360 in/s². CRnWorld's ctor (vphysics2 20261124 `FUN_1801e7df0`, settings reset `FUN_1801f5fb0`) sets
  +0x190 to (−0, −0, −360). Hammer's doc world (`FUN_180b3b2f0`: CreateWorld vf 0x60 at 0x18006dd90, vf 0x1e8,
  0x630, 0x718, 0x788) never sets gravity, and the tool reads the length through world vf 0x98 (0x180063f30,
  returns +0x190).

CRnWorld settings from the same ctor, with the CVPhys2World accessors (vtable 0x1803f9b38, all `[this+0x30]` =
the CRnWorld):

| offset | default | accessor | meaning |
| --- | --- | --- | --- |
| +0x190 | (−0, −0, −360) | vf 0x90 / 0x98 | gravity [D] |
| +0x1a0 | 1.2 | vf 0xa0 / 0xa8 | air density, kg/m³ (drag) |
| +0x1a4 | 1 | vf 0xb0 / 0xb8 | no reader [D] |
| +0x1a8 | 4 | vf 0x158 / 0x160 | no reader [D] |
| +0x1ac | thread count | vf 0x118–0x128 | solver threads (Solve 0x1801ff820) [D] |
| +0x1b8 | 2 | vf 0xc0 / 0xc8 | no reader [D] |
| +0x1bc | 8 | vf 0xd0 / 0xd8 | no reader [D] |
| +0x1c0 | 4 | vf 0xe0–0xf0, clamped 0..4 | TOI passes (SolveTOIBodies `FUN_1802001b0` loops it) [D] |
| +0x1c4 | 1 | vf 0x178 / 0x180 | no reader [D] |
| +0x1c8 | 1 | vf 0x168 / 0x170 | no reader [D] |
| +0x210 | 100 | vf 0x230 / 0x238 | float, no reader [D] |

The fields marked "no reader" are settings the solver of this build does not use [D 2026-12-24]: a scan of vphysics2
20261124 for their displacements, over every function with unwind data and over the leaf functions between them, finds
the ctor 0x1801e7df0, the reset 0x1801f5fb0 and the get / set pairs 0x180063f50…0x180064050 (+0x210: 0x1800663b0 /
0x1800663c0), and nothing else on a CRnWorld. They are not the iteration counts the port's own solver could take.

**The surface mix** [D 2026-12-24], 0x1801d17c0, called by the contact set-up 0x1801d3360 once per pair and once per
point of a mesh shape: with the two surface properties a, b (+4 friction, +8 elasticity), friction =
clamp(sqrt(a.f · sa · b.f · sb), 0, 1), sa / sb the bodies' own friction scales (+0xb0, 1), and restitution =
clamp(a.e · b.e · scale, 0, 1). A static object's surface counts as a body's does. Port `lib/physics/contact.ts`
`ContactRow.set`; until then the restitution was the larger of the two and the static world's surface was left out.

### 6.3 Narrow phase [I]

`collide.ts` works in this order:

1. Face queries both ways, then edge pairs pruned by the Minkowski-face test.
2. Edge contact only when it beats the best face by 0.95 · s + 0.05 **and** both closest points lie inside their
   segments. Without the second condition, a far static triangle edge whose line passes under a hull gave a contact
   point hundreds of units away, and the body sank.
3. Otherwise face clipping (Sutherland–Hodgman against the reference face's side planes). The incident hull's deepest
   vertex is added when it lies over the face, because on rounded hulls the most anti-parallel face often misses it.
4. Reduction to 4 points: the deepest, the farthest, then the widest pair.

Rubikon's own narrow phase is not reversed (not in hammer.dll).

### 6.4 Solver [I]

`contact.ts` and `world.ts`:

- 10 velocity iterations; Baumgarte 0.2 with slop 0.1 in; speculative contacts within a 1 in margin. The port's own
  constants: Rubikon's counts are not among the world settings (§6.2).
- Restitution only above 40 in/s.
- Warm start by contact key, with the nearest point within 1 in inherited.
- Broadphase: sort-and-sweep over the bodies. The statics are a BVH per part, queried per hull box.
- Sleep: per body when v² < 16 and w² < 0.0064 for 0.5 s, woken by contact. Rubikon sleeps by island.

Rubikon's iteration counts and thresholds are in vphysics2.dll, not hammer.dll; §6.2 lists what is settled.

### 6.5 Static world

Hammer's doc world holds a physics object for every node with physics, and the unsimulated ones stay static. The
port builds triangles only near the simulated bodies, so the cost doesn't scale with the map
(`physics-static.ts`, `lib/physics/static-index.ts`):

- The bodies' bounds grown by 512 are indexed when first needed and grown when a body leaves them.
- Node bounds are measured once per simulation. A hidden node has no object (§4.1).
- Models whose shapes are still loading join when they arrive.

## 7. Commit, snapshot, undo

In Hammer the nodes move every frame (`FUN_180ab4ae0`) and the undo history holds the records opened at Start
("Simulate Objects") and at each Snapshot ("Snapshot simulation"). Undo walks those states.

The port moves only what is drawn while simulating (§7.2) and writes the document at a commit: Snapshot, Stop and
Deactivate.

- The records are made where Hammer makes them: "Simulate Objects" at Start, "Snapshot simulation" at a snapshot,
  "Move Pin" at a pin drag's begin (§4.3), each `recordAux(desc, NO_AUX, …)` on the document of that moment.
- A commit itself records nothing: `setState({ nodes })` and `recordEditTrail` with the moved nodes. Snapshot, a pin
  drag's begin, Select, Stop and Deactivate commit.
- Start writes `phys_start_asleep "1"` (§3).
- A node with a body in motion that changes in the document (an undo) seats its body again (`reseat`).

- The document is also brought to the pose of that moment before a command runs, before the map is saved and before
  anything opens a record or undoes (`stores/editor/write-hooks.ts`), and Object Properties' Origin and Angles rows follow
  the bodies each frame (`live-pose.ts`). So nothing that reads the document finds an older pose than in Hammer.

Undo walks the same states as Hammer's.

The undo names are "Simulate Objects", "Snapshot simulation", "Move Pin", "Create Pin" and "Reset to bind pose".

The commit moves each body's node by the body's motion since the last commit:

- origin;
- angles (model) or vertices (mesh);
- children, through `rotateNode` around the old origin plus the translation.

Pins are left out.

### 7.2 Transient rendering

`physics-view.ts`. Each view registers `{scene, invalidate}` (`usePhysicsView`, from SelectionOutlinePass).

- A simulated node's StaticNode group gets matrix = its move since the last commit.
- Its batched instances (`liveModelBatches` / `liveMeshBatches`, `instancesOf(node)`) get delta × base.

Neither touches the store or the node. After a commit the next re-render resets the groups, and the transient
matrices are rebased over 3 frames.

## 8. Tool Properties (CQToolPhysicsUI)

The panel is built by 0x18029fa60 and refreshed by 0x1802a0c50 (same in 20261124) [D]. It is a QGroupBox
"Physics Simulation" holding:

- The status widget:
  - "Select objects to simulate." (level 3);
  - "Press [%s] to start simulation." (2);
  - "Simulating, press [%s] to stop." (4);
  - %s is the ToggleSimulation key.
- "Start Simulation" / "Stop Simulation": enabled while simulating or with a selection.
- "Snapshot Simulation State": enabled while simulating.
- "Reset To Bind Pose": enabled with a selection.
- "Set Initial Pose": "Animation:" combo ("<bind-pose>" plus the model's animations), "Frame:" slider, and "Reapply".
- "Place Pin".
- "Workplane defines gravity" (+0x3b9).

The port is `components/PhysicsToolPanel.tsx`, built from the app's widgets (Btn, CheckField), and for the pose box
`components/InitialPose.tsx` with `initial-pose.ts`:

- The list 0x180362d00 → 0x1803628e0 → 0x1807fd240: sequences that are not hidden (vf 0x78), not delta (vf 0x70) and have
  no '@' name, in CUtlHashtable slot order; with several models the ones all have with the same frame count.
- Refresh 0x1802a0c50: with "<bind-pose>" chosen, the animation all selected models play now (0x1802a08b0).
- Apply 0x1802a0460 → 0x180363510: cycle = frame / last frame, every bone's model-space transform into +0x438
  (0x18086a820). Undo names "Select Pose Animation" 0x1802a07a0, "Setting Pose" 0x1802a0860, "Re-apply Pose" 0x1802a0800.

The pose object +0x438 (`lib/vmap/bone-pose.ts`): load 0x18086cdf0, save 0x180869eb0 (`boneNames`, `bonePositions`,
`boneRotations`), copy 0x180851a90. A PosableSkeleton entity's model draws with it instead of its animation (0x18143b770;
`model-animation/fixed-pose.ts`).

## 9. Port map

| Hammer | port |
| --- | --- |
| CToolPhysics state +0x3b0…+0x3b9 | `features/physics/physics-store.ts` |
| vf21 / vf23 Activate, Deactivate | `features/physics/physics-tool.ts` |
| vf4 flags, command handlers | `features/physics/physics-commands.ts`, `physics-region.ts` |
| vf51 cursor | `features/physics/physics-cursor.ts` |
| vf44 hover, 0x18035f2b0 / 0x18035f630 raycasts | `features/physics/physics-hover.ts`, `lib/physics/ray.ts` |
| 0x180360170 Start, 0x180891f80 Stop, 0x180b3d0c0 step, 0x180ab4ae0 write-back | `features/physics/physics-sim.ts`, `lib/physics/world.ts` |
| 0x180b3d1f0 node physics, 0x18035ff00 CanSimulate | `features/physics/physics-shapes.ts`, `lib/physics/shapes.ts` |
| doc world static objects | `features/physics/physics-static.ts`, `lib/physics/static-index.ts`, `triangle.ts` |
| vphysics2 bodies, contacts, joints [I] | `lib/physics/body.ts`, `hull.ts`, `mass.ts`, `collide.ts`, `contact.ts`, `joint.ts` |
| 0x180361d00 pins, 0x180ab95e0 pin joints | `features/physics/physics-pin.ts` |
| CMapPhysicsPin | `lib/vmap/physics-pin-data.ts`, `types/document.ts` |
| overlay +0x70 / +0x78, 0x18035e0f0, 0x18086bc60 | `features/physics/physics-overlay.ts`, `features/models/selection-outline.ts` |
| node transforms each frame | `features/physics/physics-view.ts` (transient) |
| CQToolPhysicsUI | `features/physics/components/PhysicsToolPanel.tsx` |

## 10. Op cost (cache_zoo, headless Edge, 2026-12-11)

Each row is ≥20 repeats (the first 2 dropped). "Own" is the call itself. "Frame" is to the second rAF after it (the
frame showing the change). Step is `World.advance` per frame over 220 frames. The props are `doll_baby_01` (one 84-point
hull), dropped 96 units onto the zoo floor.

| op | own p50 | own p95 | frame p50 | frame p95 |
| --- | --- | --- | --- | --- |
| Activate (10 props selected) | 12.8 ms | 24.4 ms | 32.9 ms | 49.5 ms |
| Step, 1 body (42 static parts) | 0.0 ms | 0.2 ms | 16.7 ms | 19.2 ms |
| Step, 10 bodies (91 static parts) | 1.2 ms | 2.3 ms | 16.7 ms | 19.1 ms |
| Step, 50 bodies (51 static parts) | 8.1 ms | 17.9 ms | 17.6 ms | 28.0 ms |
| Hover (physics raycast) | 0.5 ms | 0.9 ms | | |
| Grab tick | 0.0 ms | 0.1 ms | | |
| Snapshot (10 bodies) | 2.2 ms | 2.5 ms | 49.2 ms | 52.4 ms |
| Undo of a snapshot | 1.4 ms | 1.8 ms | 33.4 ms | 50.3 ms |
| Stop (commit), 1 / 10 / 50 bodies | 2.6 / 2.5 / 5.5 ms | | | |

All runs had no store writes per frame. Results:

- Every drop landed (93–102 units fallen).
- A grab lifted the held body 186 units.
- A pin placed while grabbing kept its body's anchor 0.09 units from the pin after 150 frames.
- Undo names seen: "Simulate Objects", "Snapshot simulation", "Create Pin".

Script: scratchpad `physics-verify.mjs`.

## 11. Differences [I]

1. The engine is a stand-in for Rubikon (§6). Its methods follow Rubikon's author's. Gravity, mass, damping and
   surfaces are Rubikon's (§6.2); the iteration, slop and sleep constants are its own: Rubikon's are in vphysics2.dll, not in hammer.dll. A cloth (aggregate +0x98) is
   Rubikon's too: Hammer also writes its bones into the pose object, here it stands still.
2. (closed 2026-12-24) A model of several bodies is an aggregate instance with its joints (§2.3).
3. (closed) Shape kinds come from the export (§2.3).
4. (closed 2026-12-24) The document is written when something reads it, not per frame (§7): no reader sees a difference. A
   model of several bodies is written each frame, as its bones move too.
5. Set Initial Pose, the entity pose object (+0x438) and its file form are ported (§8), and the multi-body
   simulation writes the object (0x180ab677f, §2.3).
6. (closed 2026-12-23) The gizmo is on the selected pins only (§4.3).
7. (closed 2026-12-16) The Add / Remove modifier cursor is the tool manager's selection cursor (§1).
8. (closed 2026-12-24) With collision models shown, the hover cast is against the whole world (§4.1).
9. (closed) A new pin's attribute order is Hammer's (§5).

## 12. Open points [O]

None. (closed 2026-12-24: the world settings no code reads and the surface mix, §6.2; the aggregate's +0x98, §2.3)
